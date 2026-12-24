"""Three exploratory follow-ups on the already opened SecAlertBench test split (sanitised metadata only).

freeze    write configs/secbench_followup_protocol.json (samples, arms, rules); no outcome is scored
llm       local Qwen3 for the frozen arms, resumable; no new call is launched after DEADLINE
evaluate  -> results/secbench_followup/results.json (aggregates only)
"""
import argparse
import json
import time
from collections import Counter
from datetime import datetime

import numpy as np
import pandas as pd
import requests
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

from src import secbench as s
from src.eval.metrics import macro_f1
from src.guide_raid import upper
from src.llm.cache import JsonlCache, cache_key
from src.llm.client import OllamaClient
from src.llm.parse import OUTPUT_SCHEMA
from src.llm.runner import run_items

WORK = s.Path("data/interim/secbench_followup")  # gitignored
PROTOCOL = s.Path("configs/secbench_followup_protocol.json")
OUT = s.Path("results/secbench_followup")
MODEL_DIGEST = "500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41"
DEADLINE = datetime.fromisoformat("2026-12-24T18:35:00+07:00").timestamp()
N_CAL, BUDGET = 200, 0.05
DROP = ("data.alert.category:", "rule.groups:")  # attack_type and kill_chain_all
ARMS = [("test_ablated", "test", "abl"), ("cal_full", "cal", "text"), ("cal_ablated", "cal", "abl")]


def ablate(text):
    return "\n".join(line for line in text.split("\n") if not line.startswith(DROP))


def frame():
    df, y, _ = s.load()
    df["abl"] = df.text.map(ablate)
    df["y"] = y
    return df


def round_robin(d, n):
    """One alert per distinct metadata tuple, cycling over templates in hash order."""
    d = d.assign(h=d.alert_id.map(s.order)).sort_values("h").drop_duplicates("text")
    d = d.assign(turn=d.groupby("group").cumcount(), g=d.group.map(s.order))
    return d.sort_values(["turn", "g"]).head(n)


def parts(df):
    """test = the earlier 400; dev templates alternate (hash rank) between SVM fit and calibration."""
    test = df.set_index("alert_id").loc[s.sample_ids(df)].reset_index()
    ranked = sorted(df.group[df.dev].unique(), key=s.order)
    cal = df[df.group.isin(ranked[1::2]) & ~df.abl.isin(test.abl)]
    cal = round_robin(cal, N_CAL).reset_index(drop=True)
    seen_keys = set(test.abl) | set(cal.abl)
    fit = df[df.group.isin(ranked[0::2]) & ~df.abl.isin(seen_keys)]
    return dict(test=test, cal=cal, fit=fit)


def support_split(df):
    """Study 1: per test template with >=2 distinct tuples, half the tuples are support, the rest evaluation."""
    test = df[~df.dev]
    support, held = set(), set()
    for _, d in test.groupby("group"):
        keys = sorted(d.text.unique(), key=s.order)
        if len(keys) >= 2:
            support |= set(keys[:len(keys) // 2])
            held |= set(keys[len(keys) // 2:])
    support -= held
    pool = test[test.text.isin(support)].assign(h=lambda d: d.alert_id.map(s.order)).sort_values("h")
    return pool.drop_duplicates("text"), test[test.text.isin(held)]


def protocol(df):
    p = parts(df)
    pool, ev = support_split(df)
    ids = lambda d: s.digest(sorted(d.alert_id))  # noqa: E731
    keys = lambda d, col: s.digest([cache_key(s.MODEL, s.messages({"text": t}), OUTPUT_SCHEMA, s.OPTIONS)  # noqa: E731
                                    for t in d[col]])
    size = lambda d: dict(n=len(d), ids_sha256=ids(d), templates=int(d.group.nunique()),  # noqa: E731
                          attack=int(d.y.sum()), unique_full=int(d.text.nunique()), unique_ablated=int(d.abl.nunique()))
    return dict(
        status="Exploratory: the benchmark test split was already opened and its results seen. Frozen before any "
               "follow-up outcome comparison. Sample sizes chosen from time budget and label-blind counts.",
        base_protocol_sha256=s.hashlib.sha256(s.PROTOCOL.read_bytes()).hexdigest(),
        model=dict(name=s.MODEL, digest=MODEL_DIGEST, options=s.OPTIONS, system_prompt=str(s.SYSTEM)),
        representation="src.secbench.features only; ablated arm removes data.alert.category and rule.groups lines",
        time_budget=dict(no_new_call_after="2026-12-24T18:35+07:00", order=[a[0] for a in ARMS],
                         planning_seconds_per_unique_prompt=11.4),
        provenance={k: size(v) for k, v in p.items()},
        requests_sha256={name: keys(p[part], col) for name, part, col in ARMS},
        study1=dict(
            eligible="test templates with >=2 distinct metadata tuples; tuples split by hash into support/eval",
            conditions="SVM on all dev rows + k support rows of the evaluated template (seen) or + k support rows "
                       "of other templates with the same class counts (unseen); no eval tuple in any training",
            decision="close if margin < 0", support=size(pool), evaluation=size(ev)),
        study2=dict(
            fit="SVM (TF-IDF(1,2)+LinearSVC C=1 balanced) on fit templates only",
            calibration="round-robin distinct tuples over calibration templates; independent of fit and test",
            risk="share of Attack alerts closed (unit: alert; calibration alerts are one per distinct tuple)",
            point_rule=f"largest closing set on calibration with share <= {BUDGET}; no uncertainty guarantee",
            certified_rule="same search but require one-sided 95% Clopper-Pearson upper bound on the share of "
                           f"Attack-bearing calibration TEMPLATES with any closed Attack <= {BUDGET}; "
                           "if none qualifies, always review. Needs >=59 Attack-bearing templates with zero miss",
            scores="SVM: close if margin < t. Qwen3: close only predicted not-attack with confidence >= t; "
                   "thresholds are native to each model and not comparable"),
        study3=dict(
            estimand="ablated minus full on the same 400 ids, (a) each arm recalibrated by the point rule on its "
                     "own calibration representation, (b) default decision without threshold"),
        interval=f"{s.DRAWS} paired bootstrap draws of rule templates, percentile 95%; templates are not "
                 "organisations; no multiplicity correction",
    )


def check_frozen(df):
    if json.loads(PROTOCOL.read_text()) != json.loads(json.dumps(protocol(df))):
        raise SystemExit("Protocol, sample or prompt changed since freeze")


def llm(df):
    tags = requests.get("http://127.0.0.1:11434/api/tags", timeout=10).json()["models"]
    if {m["name"]: m["digest"] for m in tags}.get(s.MODEL) != MODEL_DIGEST:
        raise SystemExit("Model digest differs from the frozen one")
    WORK.mkdir(parents=True, exist_ok=True)
    path = WORK / "cache.jsonl"
    if not path.exists():  # earlier cache is copied, never written
        path.write_bytes((s.WORK / "cache.jsonl").read_bytes())
    cache, client, p = JsonlCache(path), OllamaClient(), parts(df)
    fallback = lambda _: dict(is_true_positive=True, priority="medium", confidence=0.5)  # noqa: E731
    for name, part, col in ARMS:
        items = [dict(alert_id=a, text=t) for a, t in zip(p[part].alert_id, p[part][col])]
        out = WORK / f"{name}.jsonl"
        done = set(pd.read_json(out, lines=True).alert_id) if out.exists() else set()
        for i, item in enumerate(items):
            if item["alert_id"] in done:
                continue
            cached = cache.get(cache_key(s.MODEL, s.messages(item), OUTPUT_SCHEMA, s.OPTIONS))
            if cached is None and time.time() >= DEADLINE:
                raise SystemExit(f"Deadline: stopped in {name} at {i}/{len(items)}; rerun `llm` to resume")
            run_items([item], s.messages, client, cache, s.MODEL, s.OPTIONS, OUTPUT_SCHEMA, fallback, out)
            if i % 25 == 0:
                print(name, i, len(items), time.strftime("%H:%M:%S"), flush=True)
        print(name, "complete", len(items), flush=True)


def fit_scores(fit, col, *frames):
    model = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True),
                          LinearSVC(C=1.0, class_weight="balanced", random_state=s.SEED))
    model.fit(fit[col], fit.y)
    return [model.decision_function(f[col]) for f in frames]


def llm_scores(path, ids):
    """Score to close on (lower closes first): -confidence for predicted not-attack, +inf otherwise."""
    pred = pd.read_json(path, lines=True).set_index("alert_id").reindex(ids)
    if pred.source.isna().any():
        raise FileNotFoundError(f"{path}: {int(pred.source.isna().sum())} alerts missing")
    no = (pred.source == "llm") & (pred.is_true_positive == False)  # noqa: E712
    return np.where(no, -pred.confidence.astype(float), np.inf), pred


def choose(score, y, groups, certified):
    """Largest threshold t (close if score < t) meeting the frozen rule on calibration; -inf = always review."""
    finite = np.unique(score[np.isfinite(score)])
    cuts = np.append((finite[1:] + finite[:-1]) / 2, finite[-1] + 1e-9) if len(finite) else []
    best = -np.inf
    for t in cuts:
        closed = score < t
        if certified:
            hit = pd.Series(closed[y]).groupby(groups[y]).any()
            risk = upper(int(hit.sum()), len(hit), 0.05)
        else:
            risk = closed[y].mean()
        if risk <= BUDGET:
            best = t
    return float(best)


def calibrate(score_cal, cal, score_test, certified):
    y, g = cal.y.to_numpy(bool), cal.group.to_numpy()
    t = choose(score_cal, y, g, certified)
    closed = score_cal < t
    hit = pd.Series(closed[y]).groupby(g[y]).any()
    info = dict(threshold=t if np.isfinite(t) else None, always_review=not np.isfinite(t), n=len(y),
                closed=int(closed.sum()), attacks=int(y.sum()), attacks_closed=int((closed & y).sum()),
                attack_templates=len(hit), attack_templates_with_miss=int(hit.sum()),
                upper95_template_any_miss=upper(int(hit.sum()), len(hit), 0.05))
    return score_test < t, info


def paired(y, a, b, groups):
    """b minus a: coverage, Attack-closure share, macro-F1, with template-cluster percentile intervals."""
    codes, names = pd.factorize(groups, sort=True)
    rng = np.random.default_rng(s.SEED)

    def stats(m):
        return np.array([(m @ b - m @ a) / m.sum(), (m @ (b & y) - m @ (a & y)) / (m @ y),
                         macro_f1(y, ~b, w=m, labels=[False, True]) - macro_f1(y, ~a, w=m, labels=[False, True])])

    with np.errstate(invalid="ignore", divide="ignore"):
        boot = [stats(np.bincount(rng.integers(len(names), size=len(names)), minlength=len(names))[codes]
                      .astype(float)) for _ in range(s.DRAWS)]
    ci = np.nanpercentile(boot, [2.5, 97.5], axis=0).T
    point = stats(np.ones(len(y)))
    out = {k: dict(diff=float(v), ci95=c.round(4).tolist())
           for k, v, c in zip(("coverage", "attack_closure_share", "macro_f1"), point, ci)}
    out |= dict(closed_only_first=int((a & ~b).sum()), closed_only_second=int((b & ~a).sum()), n=len(y))
    return out


def by_template(y, unseen, seen, groups, support):
    """Post hoc: seen minus unseen inside each rule template, every template weighted equally."""
    d = pd.DataFrame(dict(g=groups, acc=(seen != y).astype(float) - (unseen != y), miss=np.where(
        y, seen.astype(float) - unseen, np.nan), cover=seen.astype(float) - unseen)).groupby("g").mean()
    k, rng = d.index.map(support).to_numpy(), np.random.default_rng(s.SEED)
    out = {}
    for name, part in (("all", d), ("support_ge_5", d[k >= 5])):
        out[name] = dict(templates=len(part), better=int((part.acc > 0).sum()), worse=int((part.acc < 0).sum()),
                         same=int((part.acc == 0).sum()))
        for col, label in (("acc", "accuracy"), ("miss", "attack_closure_share"), ("cover", "coverage")):
            v = part[col].dropna().to_numpy()
            boot = v[rng.integers(len(v), size=(s.DRAWS, len(v)))].mean(axis=1)
            out[name][label] = dict(mean_diff=float(v.mean()), templates=len(v),
                                    ci95=np.percentile(boot, [2.5, 97.5]).round(4).tolist())
    return out


def study1(df):
    pool, ev = support_split(df)
    base = df[df.dev & ~df.text.isin(ev.text)]
    seen_c, unseen_c = np.zeros(len(ev), bool), np.zeros(len(ev), bool)
    used, dropped, no_support = [], 0, 0
    for g in sorted(ev.group.unique()):
        own, donors = pool[pool.group == g], pool[pool.group != g]
        a_rows, b_rows = [], []
        for label in (False, True):
            mine, other = own[own.y == label], donors[donors.y == label]
            k = min(len(mine), len(other))
            dropped += len(mine) - k
            a_rows.append(mine.head(k))
            b_rows.append(other.sort_values("alert_id", key=lambda c: c.map(lambda i: s.order(g + i))).head(k))
        at = (ev.group == g).to_numpy()
        k = sum(map(len, a_rows))
        no_support += k == 0
        used.append(k)
        seen_c[at] = fit_scores(pd.concat([base, *a_rows]), "text", ev[at])[0] < 0
        unseen_c[at] = fit_scores(pd.concat([base, *b_rows]), "text", ev[at])[0] < 0
    y, g = ev.y.to_numpy(bool), ev.group.to_numpy()
    n_test_templates = int(df.group[~df.dev].nunique())
    return dict(
        support=dict(eval_rows=len(ev), eval_attack=int(y.sum()), eval_templates=int(ev.group.nunique()),
                     excluded_templates_single_tuple=n_test_templates - int(ev.group.nunique()),
                     excluded_test_rows=int((~df.dev).sum()) - len(ev), base_rows=len(base),
                     support_tuples_pool=len(pool), support_per_template_median=float(np.median(used)),
                     support_per_template_max=int(max(used)), support_rows_dropped_no_donor=int(dropped),
                     templates_without_support=int(no_support), **{"eval_cluster_" + k: v for k, v in s.effective(g).items()}),
        arms=s.measure(y, dict(unseen=unseen_c, seen=seen_c), g),
        seen_minus_unseen=paired(y, unseen_c, seen_c, g),
        per_template_post_hoc=by_template(y, unseen_c, seen_c, g, dict(zip(sorted(ev.group.unique()), used))))


def evaluate(df):
    p = parts(df)
    test, cal, fit = p["test"], p["cal"], p["fit"]
    y, g = test.y.to_numpy(bool), test.group.to_numpy()
    paths = {("test", "text"): s.WORK / "test.jsonl"} | {(part, col): WORK / f"{name}.jsonl"
                                                         for name, part, col in ARMS}
    result = dict(protocol_sha256=s.hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(), study1=study1(df))

    completeness, preds = {}, {}
    for (part, col), path in paths.items():
        name = f"{part}_{'full' if col == 'text' else 'ablated'}"
        n = len(p[part])
        try:
            preds[part, col], pred = llm_scores(path, p[part].alert_id)
        except FileNotFoundError:
            have = len(pd.read_json(path, lines=True)) if path.exists() else 0
            completeness[name] = dict(n=n, done=have, complete=False)
            continue
        fresh = pred[~pred.from_cache.astype(bool)] if part == "cal" or col == "abl" else pred.iloc[:0]
        completeness[name] = dict(n=n, done=n, complete=True, valid=int((pred.source == "llm").sum()),
                                  fresh_calls=len(fresh), fresh_wall_s=round(float(fresh.wall_s.sum()), 1),
                                  confidence_counts={str(k): int(v) for k, v in
                                                     pred.confidence.value_counts().sort_index().items()})
    result["completeness"] = completeness

    closed, calib = {}, {}
    for col, arm in (("text", "full"), ("abl", "ablated")):
        svm_cal, svm_test = fit_scores(fit, col, cal, test)
        models = {"svm": (svm_cal, svm_test, svm_test < 0)}
        if ("test", col) in preds:
            models["qwen3"] = (preds.get(("cal", col)), preds["test", col], np.isfinite(preds["test", col]))
        for m, (sc, st, default) in models.items():
            closed[m, arm, "default"] = default
            if sc is None:
                continue
            for rule in ("point", "certified"):
                closed[m, arm, rule], calib[f"{m}_{arm}_{rule}"] = calibrate(sc, cal, st, rule == "certified")
    named = {"_".join(k): v for k, v in closed.items()}
    result["calibration"] = calib
    result["test_arms"] = s.measure(y, named | {"always_review": np.zeros(len(y), bool)}, g)
    result["study2_qwen_minus_svm"] = {
        rule: paired(y, closed["svm", "full", rule], closed["qwen3", "full", rule], g)
        for rule in ("point", "certified") if ("qwen3", "full", rule) in closed}
    result["study3_ablated_minus_full"] = {
        f"{m}_{rule}": paired(y, closed[m, "full", rule], closed[m, "ablated", rule], g)
        for m in ("svm", "qwen3") for rule in ("default", "point", "certified")
        if (m, "full", rule) in closed and (m, "ablated", rule) in closed}

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "test_arms"}, indent=1))
    print(pd.DataFrame(result["test_arms"]).T[["n", "closed", "attacks_closed", "attacks", "macro_f1",
                                               "attack_templates_with_miss"]])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cmd", choices=["freeze", "llm", "evaluate"])
    cmd = ap.parse_args().cmd
    df = frame()
    if cmd == "freeze":
        if PROTOCOL.exists():
            raise SystemExit(f"{PROTOCOL} already frozen")
        PROTOCOL.write_text(json.dumps(protocol(df), indent=2) + "\n")
        print(PROTOCOL.read_text())
    else:
        check_frozen(df)
        llm(df) if cmd == "llm" else evaluate(df)


if __name__ == "__main__":
    main()
