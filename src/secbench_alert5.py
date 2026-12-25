"""5% missed-Attack budget per ALERT and a 2x2 field ablation on SecAlertBench (exploratory, sanitised metadata only).

freeze    write configs/secbench_alert5_protocol.json; nothing is scored
llm       local Qwen3 on calibration and test for four arms, resumable, no deadline
evaluate  -> results/secbench_alert5/results.json (aggregates) and data/interim/secbench_alert5/*.csv (row level, local)
"""
import argparse
import json
import tempfile
import time
from statistics import NormalDist

import numpy as np
import pandas as pd
import requests

from src import secbench as s
from src import secbench_followup as f
from src.llm.cache import JsonlCache, cache_key
from src.llm.client import OllamaClient
from src.llm.parse import OUTPUT_SCHEMA
from src.llm.runner import run_items

WORK = s.Path("data/interim/secbench_alert5")  # gitignored
PROTOCOL = s.Path("configs/secbench_alert5_protocol.json")
OUT = s.Path("results/secbench_alert5")
AT, KC = f.DROP  # attack_type line, kill_chain_all line
ARMS = {"full": (), "no_attack_type": (AT,), "no_kill_chain": (KC,), "no_both": (AT, KC)}
EFFECTS = {"remove_attack_type": (-1, 1, 0, 0), "remove_kill_chain": (-1, 0, 1, 0), "remove_both": (-1, 0, 0, 1),
           "interaction": (1, -1, -1, 1)}  # weights over ARMS
MODELS, RULES, METRICS = ("svm", "qwen3"), ("default", "calibrated"), ("coverage", "attack_closure_share")
FAMILY = len(EFFECTS) * len(MODELS) * len(RULES) * len(METRICS)
DRAWS, REPLAY = 50000, 12
Z_DETECT = NormalDist().inv_cdf(1 - .025 / FAMILY) + NormalDist().inv_cdf(.8)


def frame():
    df, y, _ = s.load()
    for arm, drop in ARMS.items():
        df[arm] = ["\n".join(line for line in t.split("\n") if not line.startswith(drop or "\0")) for t in df.text]
    df["y"] = y
    return df


def shares_tuple(d, *others):
    """Rows whose metadata tuple, in any arm, also occurs in another part."""
    return np.any([d[a].isin(pd.concat([o[a] for o in others])) for a in ARMS], axis=0)


def parts(df):
    """Same 400 test ids and the same fit/calibration templates as the earlier follow-up; every eligible row kept."""
    test = df.set_index("alert_id").loc[s.sample_ids(df)].reset_index()
    ranked = sorted(df.group[df.dev].unique(), key=s.order)
    cal_all, fit_all = (df[df.group.isin(ranked[i::2])] for i in (1, 0))
    cal = cal_all[~shares_tuple(cal_all, test)].reset_index(drop=True)
    fit = fit_all[~shares_tuple(fit_all, test, cal)].reset_index(drop=True)
    excluded = dict(cal=len(cal_all) - len(cal), fit=len(fit_all) - len(fit))
    return dict(test=test, cal=cal, fit=fit), excluded


def key(text):
    return cache_key(s.MODEL, s.messages({"text": text}), OUTPUT_SCHEMA, s.OPTIONS)


def describe(d):
    sizes = d.group[d.y].value_counts()
    return dict(rows=len(d), attack=int(d.y.sum()), ids_sha256=s.digest(sorted(d.alert_id)),
                templates=int(d.group.nunique()), attack_templates=len(sizes),
                unique_tuples={a: int(d[a].nunique()) for a in ARMS},
                rows_repeating_an_earlier_tuple=int(d.text.duplicated().sum()),
                attack_rows_repeating_an_earlier_tuple=int(d.text[d.y].duplicated().sum()),
                all_alerts=s.effective(d.group), attack_alerts=s.effective(d.group[d.y]),
                attack_template_sizes=[int(v) for v in sizes])


def protocol(df):
    p, excluded = parts(df)
    n_attack, k = int(p["cal"].y.sum()), int(p["cal"].group[p["cal"].y].nunique())
    return dict(
        status="Exploratory: the benchmark and this 400-alert test were opened before; test outcomes of `full` and "
               "`no_both` (default) were already seen. Frozen before scoring this calibration set or the arms "
               "no_attack_type and no_kill_chain.",
        source=dict(commit=s.COMMIT, sha256=s.SHA256),
        base_protocols={str(q): s.hashlib.sha256(q.read_bytes()).hexdigest() for q in (s.PROTOCOL, f.PROTOCOL)},
        seeds=dict(split_and_svm=s.SEED, qwen=s.OPTIONS["seed"], bootstrap=s.SEED),
        model=dict(name=s.MODEL, digest=f.MODEL_DIGEST, options=s.OPTIONS, system_prompt=str(s.SYSTEM),
                   system_sha256=s.hashlib.sha256(s.SYSTEM.read_bytes()).hexdigest(),
                   schema_sha256=s.digest(OUTPUT_SCHEMA)),
        svm="TF-IDF(1,2) min_df=2 sublinear + LinearSVC C=1 balanced; refit per arm on fit templates of the target",
        arms={a: dict(removed_lines=list(d)) for a, d in ARMS.items()},
        representation="src.secbench.features allowlist, line order unchanged; an arm only deletes lines",
        parts={name: describe(d) for name, d in p.items()},
        excluded_rows_sharing_a_tuple_with_another_part=excluded,
        requests_sha256={f"{part}_{a}": s.digest([key(t) for t in p[part][a]]) for part in ("test", "cal") for a in ARMS},
        calibration=dict(
            rows="all eligible rows of the calibration templates, original multiplicities; equal prompts share one "
                 "cached computation but each alert counts once",
            risk="closed Attack alerts / all Attack alerts", budget=f.BUDGET,
            max_closed_attacks=int(np.floor(f.BUDGET * n_attack + 1e-9)),
            rule="per arm and model: largest threshold whose empirical calibration risk <= budget; else always "
                 "review. The budget is never relaxed",
            scores="SVM: close if margin < t. Qwen3: close only a valid not-attack answer with confidence >= t",
            meaning="empirical target on calibration alerts, NOT a guarantee for new alerts or templates"),
        guarantee_feasibility=dict(
            unit="Attack-bearing template (alerts in a template are dependent); templates assumed independent and "
                 "exchangeable, which the data cannot verify",
            method="fixed sequence from strictest threshold, one-sided 5% exact binomial test of 'share of "
                   "Attack-bearing templates with any closed Attack > 5%'; stops at first non-rejection",
            attack_templates=k, templates_needed_with_zero_miss=59, best_possible_p_value=float((1 - f.BUDGET) ** k),
            outcome="No step can reject even with zero misses, so no certified threshold exists and none is searched. "
                    "An alert-weighted guarantee would additionally need a bound on template size"),
        failure="invalid or missing Qwen3 answer goes to review and is counted",
        estimands=dict(
            per_arm=["coverage = closed/400", "closed Attack / 209"], effects={k: list(v) for k, v in EFFECTS.items()},
            effect_weights_over=list(ARMS), scale="additive difference of proportions, same 400 ids",
            rules=dict(default="SVM margin < 0; Qwen3 valid not-attack", calibrated="own threshold of each arm")),
        intervals=dict(
            unit="rule template, paired", draws=DRAWS, pointwise="95% percentile",
            family=f"Bonferroni over {FAMILY} contrasts = 4 effects x 2 models x 2 rules x 2 metrics",
            power="report adjusted-interval width and approximate 80%-power detectable effect; an interval "
                  "containing 0 is not evidence of no effect",
            conditional_on="SVM fit and thresholds; not on organisations"),
        sensitivity="leave one calibration template out, re-select the threshold, count test closures",
        replay=f"{REPLAY} previously cached prompts are sent again to check that the cache matches the model now",
        code_sha256=code_hash())


def code_hash():
    return {str(q): s.hashlib.sha256(q.read_bytes()).hexdigest()
            for q in map(s.Path, ("src/secbench_alert5.py", "src/secbench_followup.py", "src/secbench.py"))}


def check_frozen(df):
    if json.loads(PROTOCOL.read_text()) != json.loads(json.dumps(protocol(df))):
        raise SystemExit("Protocol, sample, prompt or code changed since freeze")


def fallback(_):
    return dict(is_true_positive=True, priority="medium", confidence=0.5)


def items(d, arm):
    return [dict(alert_id=i, text=t) for i, t in zip(d.alert_id, d[arm])]


def infer(d, arm, client, cache, path):
    return run_items(items(d, arm), s.messages, client, cache, s.MODEL, s.OPTIONS, OUTPUT_SCHEMA, fallback, path)


def llm(df):
    tags = requests.get("http://127.0.0.1:11434/api/tags", timeout=10).json()["models"]
    if {m["name"]: m["digest"] for m in tags}.get(s.MODEL) != f.MODEL_DIGEST:
        raise SystemExit("Model digest differs from the frozen one")
    WORK.mkdir(parents=True, exist_ok=True)
    path, client, (p, _) = WORK / "cache.jsonl", OllamaClient(), parts(df)
    if not path.exists():  # the earlier cache is copied, never written
        path.write_bytes((f.WORK / "cache.jsonl").read_bytes())
    cache, old = JsonlCache(path), JsonlCache(f.WORK / "cache.jsonl")
    if not (WORK / "replay.json").exists():
        texts = [t for a in ("full", "no_both") for t in sorted(p["test"][a].unique(), key=s.order)[:REPLAY // 2]]
        rows = []
        for t in texts:
            now = client.chat(s.MODEL, s.messages({"text": t}), OUTPUT_SCHEMA, s.OPTIONS)["content"]
            was = old.get(key(t))["content"]
            pick = [(v["is_true_positive"], v["confidence"]) for v in map(json.loads, (was, now))]
            rows.append(dict(key=key(t), same_text=now == was, same_decision=pick[0] == pick[1]))
        version = requests.get("http://127.0.0.1:11434/api/version", timeout=10).json()["version"]
        (WORK / "replay.json").write_text(json.dumps(dict(ollama=version, rows=rows), indent=1))
        print("replay", sum(r["same_text"] for r in rows), sum(r["same_decision"] for r in rows), len(rows), flush=True)
    for part in ("test", "cal"):
        for arm in ARMS:
            d = p[part]
            for i in range(0, len(d), 25):
                infer(d.iloc[i:i + 25], arm, client, cache, WORK / f"{part}_{arm}.jsonl")
                print(part, arm, min(i + 25, len(d)), len(d), time.strftime("%H:%M:%S"), flush=True)


def provenance(p):
    """Rebuild every answer offline from the cache, compare with the stored rows, and count where answers came from."""
    base, follow, new = (JsonlCache(w / "cache.jsonl") for w in (s.WORK, f.WORK, WORK))
    for old in (base, follow):
        if any(new.get(k) != v for k, v in old._entries.items()):
            raise ValueError("Copied cache differs from the earlier cache")
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        for part in ("test", "cal"):
            for arm in ARMS:
                d, name = p[part], f"{part}_{arm}"
                got = pd.DataFrame(map(json.loads, open(WORK / f"{name}.jsonl")))  # read_json rounds floats
                if got.alert_id.tolist() != d.alert_id.tolist() or got.cache_key.tolist() != [key(t) for t in d[arm]]:
                    raise ValueError(f"{name}: rows incomplete, reordered or from another prompt")
                again = pd.DataFrame(infer(d, arm, None, new, s.Path(tmp) / name))
                cols = ["is_true_positive", "confidence", "source"]
                if not (again[cols].to_numpy() == got[cols].to_numpy()).all():
                    raise ValueError(f"{name}: stored rows differ from the cached answers")
                keys = set(got.cache_key)
                out[name] = dict(rows=len(got), unique_prompts=len(keys), valid=int((got.source == "llm").sum()),
                                 failed_to_review=int((got.source != "llm").sum()),
                                 valid_first=int(got.valid_first.sum()),
                                 prompts_from_first_study=sum(base.get(k) is not None for k in keys),
                                 prompts_from_follow_up=sum(base.get(k) is None and follow.get(k) is not None for k in keys),
                                 prompts_new=sum(follow.get(k) is None for k in keys),
                                 answers={f"{'attack' if a else 'not_attack'}_{c}": int(n) for (a, c), n in
                                          got.groupby(["is_true_positive", "confidence"]).size().items()})
    return out


def contrasts(y, closed, groups):
    """closed: (model, rule, arm) -> mask. Paired template bootstrap of every effect; Bonferroni over FAMILY."""
    codes, names = pd.factorize(groups, sort=True)
    g = len(names)
    w = np.random.default_rng(s.SEED).multinomial(g, np.full(g, 1 / g), size=DRAWS)
    per = lambda v: np.bincount(codes, weights=v, minlength=g)  # noqa: E731
    out = {}
    for m in MODELS:
        for rule in RULES:
            masks = np.array([closed[m, rule, a] for a in ARMS], float)
            for effect, weights in EFFECTS.items():
                row = np.array(weights) @ masks
                res = dict(vacuous=not masks[np.array(weights) != 0].any())
                for metric, unit in zip(METRICS, (np.ones(len(y)), y.astype(float))):
                    num, den = per(row * unit), per(unit)
                    with np.errstate(invalid="ignore", divide="ignore"):
                        boot = (w @ num) / (w @ den)
                    ci = lambda alpha: np.nanpercentile(  # noqa: E731
                        boot, [50 * alpha, 100 - 50 * alpha]).round(4).tolist()
                    se = float(np.nanstd(boot))
                    res[metric] = dict(diff=float(num.sum() / den.sum()), alerts=int(round(num.sum())),
                                       ci95=ci(.05), ci_family=ci(.05 / FAMILY), se=round(se, 4),
                                       detectable_80=round(se * Z_DETECT, 4),
                                       templates_nonzero=int((num != 0).sum()))
                out[f"{m}_{rule}_{effect}"] = res
    return out


def leave_one_out(score_cal, cal, score_test, y):
    g, yc = cal.group.to_numpy(), cal.y.to_numpy(bool)
    biggest, full, rows = cal.group[cal.y].value_counts().index[0], f.choose(score_cal, yc, g, False), {}
    for name in sorted(set(g)):
        keep = g != name
        t = f.choose(score_cal[keep], yc[keep], g[keep], False)
        c = score_test < t
        rows[name] = (int(c.sum()), int((c & y).sum()))
    base = score_test < full
    v = np.array(list(rows.values()))
    return dict(templates=len(rows), changed_test_closures=int((v[:, 0] != base.sum()).sum()),
                closed_min_max=[int(v[:, 0].min()), int(v[:, 0].max())],
                attacks_closed_min_max=[int(v[:, 1].min()), int(v[:, 1].max())],
                without_largest_attack_template=dict(zip(("closed", "attacks_closed"), rows[biggest])))


def evaluate(df):
    p, _ = parts(df)
    test, cal, fit = p["test"], p["cal"], p["fit"]
    y, g = test.y.to_numpy(bool), test.group.to_numpy()
    result = dict(protocol_sha256=s.hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
                  replay=json.loads((WORK / "replay.json").read_text()), llm=provenance(p))
    closed, closed_cal, calib, loo, rows = {}, {}, {}, {}, []
    for arm in ARMS:
        svm = f.fit_scores(fit, arm, cal, test)
        qwen = [f.llm_scores(WORK / f"{part}_{arm}.jsonl", p[part].alert_id)[0] for part in ("cal", "test")]
        for m, (sc, st), cut in (("svm", svm, 0), ("qwen3", qwen, np.inf)):
            closed[m, "default", arm] = st < cut
            closed[m, "calibrated", arm], info = f.calibrate(sc, cal, st, False)
            t = -np.inf if info["always_review"] else info["threshold"]
            closed_cal[f"{m}_calibrated_{arm}"], closed_cal[f"{m}_default_{arm}"] = sc < t, sc < cut
            calib[f"{m}_{arm}"], loo[f"{m}_{arm}"] = info, leave_one_out(sc, cal, st, y)
            for part, d, score in (("cal", cal, sc), ("test", test, st)):
                rows.append(pd.DataFrame(dict(
                    part=part, alert_id=d.alert_id, template_id=[s.order(x)[:16] for x in d.group],
                    attack=d.y.astype(int), arm=arm, model=m, score=score, threshold=t,
                    closed_default=(score < cut).astype(int), closed_calibrated=(score < t).astype(int))))
    result["calibration"] = calib
    result["calibration_arms"] = s.measure(cal.y.to_numpy(bool), closed_cal, cal.group.to_numpy())
    result["test_arms"] = s.measure(y, {"_".join(k): v for k, v in closed.items()}, g)
    result["effects"] = contrasts(y, closed, g)
    result["leave_one_calibration_template_out"] = loo
    pd.concat(rows).to_csv(WORK / "decisions.csv", index=False)
    pd.concat([d.assign(part=n, template_id=[s.order(x)[:16] for x in d.group])[
        ["part", "alert_id", "template_id", "y"]] for n, d in p.items()]).to_csv(WORK / "ids.csv", index=False)
    result["local_files_sha256"] = {q.name: s.hashlib.sha256(q.read_bytes()).hexdigest()
                                    for q in sorted(WORK.glob("*.csv")) + sorted(WORK.glob("*_*.jsonl"))}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ("llm", "calibration", "leave_one_calibration_template_out")}))
    print(pd.DataFrame(result["test_arms"]).T[["closed", "coverage_ci95", "attacks_closed", "attacks",
                                               "attack_recall_ci95", "attack_templates_with_miss"]].to_string())
    for k, v in result["effects"].items():
        print(k, v["vacuous"], *[(round(v[q]["diff"], 4), v[q]["ci95"], v[q]["ci_family"], v[q]["detectable_80"])
                                 for q in METRICS])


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
