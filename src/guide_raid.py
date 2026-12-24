"""RAID auto-close policies under organisation shift. Policy and targets: configs/raid_policy.json.

retro      RETROSPECTIVE risk/coverage on the already-opened GUIDE 1,200 (saved predictions; no new inference)
handoff    60 blinded cases for analysts (opened sample only)
calibrate  freeze one threshold per policy on calibration organisations (future independent data)
evaluate   score the frozen policies ONCE on disjoint test organisations

calibrate/evaluate input: CSV with org, incident, label_tp (0/1), weight, svm_score, llm_is_tp (0/1), llm_confidence.
Empty svm_score or llm fields = miss/fallback: never auto-closed, counted.
"""
import argparse
import contextlib
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binom

from src.eval.metrics import clopper_pearson

OUT = Path("results/guide_raid")
CFG = json.loads((Path(__file__).parents[1] / "configs/raid_policy.json").read_text())
NEVER = -np.inf


def upper(k, n, alpha):
    """One-sided (1-alpha) Clopper-Pearson upper bound; 1 when n == 0."""
    return clopper_pearson(k, n, 2 * alpha)[2]


def sample_size(target, alpha, true_risk=None, power=.8):
    """TP-bearing organisations needed: zero-miss minimum, or for `power` when the true risk is `true_risk`."""
    if true_risk is None:
        return int(np.ceil(np.log(alpha) / np.log1p(-target)))
    n = sample_size(target, alpha)
    while True:
        k = int(binom.ppf(alpha, n, target))  # largest k with P(X<=k | target) <= alpha
        if binom.cdf(k, n, target) > alpha:
            k -= 1
        if k >= 0 and binom.cdf(k, n, true_risk) >= power:
            return n
        n += 1


def closability(df):
    """Per policy, higher = more willing to close; NEVER = always to a human."""
    svm = df.svm_score.to_numpy(float)
    conf = df.llm_confidence.to_numpy(float)
    svm_ok = np.isfinite(svm) & (svm < 0)
    llm_ok = (df.llm_is_tp.to_numpy(float) == 0) & ~np.isnan(conf)
    return {"svm": np.where(svm_ok, -svm, NEVER), "qwen3": np.where(llm_ok, conf, NEVER),
            "agreement": np.where(svm_ok & llm_ok, conf, NEVER)}


def summary(df, closed, alpha):
    y, w = df.label_tp.to_numpy(bool), df.weight.to_numpy(float)
    by_org = pd.DataFrame(dict(org=df.org.to_numpy()[y], c=closed[y])).groupby("org").c
    k, n, orgs_hit = int(closed[y].sum()), int(y.sum()), int(by_org.any().sum())
    norg = by_org.ngroups
    return dict(closed=int(closed.sum()), n=len(df), coverage_weighted=float(w[closed].sum() / w.sum()),
                tp_closed=k, tp=n, miss_rate=k / n if n else None, miss_rate_org_mean=float(by_org.mean().mean()) if n else None,
                tp_orgs_with_miss=orgs_hit, tp_orgs=norg, upper_org=upper(orgs_hit, norg, alpha),
                upper_incident_if_iid=upper(k, n, alpha))


def paired_bootstrap(df, decisions, ref):
    """Organisation-cluster bootstrap of coverage and miss rate, and their paired difference from `ref`."""
    codes, names = pd.factorize(df.org, sort=True)
    y, w = df.label_tp.to_numpy(bool), df.weight.to_numpy(float)
    rng = np.random.default_rng(CFG["seed"])
    stats = {p: [] for p in decisions}
    for _ in range(CFG["bootstrap_draws"]):
        m = np.bincount(rng.integers(len(names), size=len(names)), minlength=len(names))[codes]
        for p, c in decisions.items():
            stats[p].append(((m * w)[c].sum() / (m * w).sum(), m[c & y].sum() / m[y].sum() if m[y].sum() else np.nan))
    pct = lambda a: np.nanpercentile(a, [2.5, 97.5], axis=0).T.tolist()  # noqa: E731
    return {p: dict(zip(("coverage_ci95", "miss_ci95"), pct(s)),
                    **dict(zip(("coverage_minus_ref_ci95", "miss_minus_ref_ci95"),
                               pct(np.array(s) - np.array(stats[ref]))))) for p, s in stats.items()}


def pick_threshold(df, score, target, alpha):
    """Fixed-sequence search from the strictest threshold; returns None when nothing may be closed."""
    # A data-derived grid is valid: closures are nested in t, so passing any t beyond the true limit t* implies
    # t* itself passed calibration, which happens with probability <= alpha.
    best = None
    for t in np.unique(score[np.isfinite(score)])[::-1]:
        if summary(df, score >= t, alpha)["upper_org"] > target:
            break
        best = float(t)
    return best


def read(path):
    df = pd.read_csv(path, dtype={"org": str, "incident": str})
    need = ["org", "incident", "label_tp", "weight", "svm_score", "llm_is_tp", "llm_confidence"]
    if (set(need) - set(df.columns) or df[["org", "incident", "label_tp", "weight"]].isna().any().any()
            or df.duplicated(["org", "incident"]).any() or not df.label_tp.isin([0, 1]).all()
            or np.isinf(df[["svm_score", "weight"]].to_numpy(float)).any() or not (df.weight > 0).all() or not df.llm_is_tp.dropna().isin([0, 1]).all()
            or not df.llm_confidence.dropna().between(0, 1).all()):
        raise ValueError(f"Invalid input {path}: need columns {need}, unique incidents, binary labels, positive weights")
    return df


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def org_hash(o):
    return hashlib.sha256(o.encode()).hexdigest()[:16]


def missing(df):
    return dict(svm=int(df.svm_score.isna().sum()), qwen3=int(df[["llm_is_tp", "llm_confidence"]].isna().any(axis=1).sum()))


def calibrate(data, frozen):
    if Path(frozen).exists():
        raise SystemExit(f"{frozen} exists: policies are frozen.")
    df = read(data)
    scores = closability(df)
    res = dict(input_sha256=sha(data), code_sha256=sha(__file__), config=CFG, missing=missing(df),
               calibration_org_hashes=sorted({org_hash(o) for o in df.org}),
               thresholds={str(r): {p: pick_threshold(df, s, r, CFG["alpha"]) for p, s in scores.items()}
                           for r in (CFG["primary_target"], CFG["sensitivity_target"])})
    Path(frozen).write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res["thresholds"], indent=2))


def evaluate(data, frozen, out):
    if Path(out).exists():
        raise SystemExit(f"{out} exists: the test organisations are scored once.")
    fz, df = json.loads(Path(frozen).read_text()), read(data)
    if fz["code_sha256"] != sha(__file__) or fz["config"] != CFG:
        raise SystemExit("Code or policy changed since calibration.")
    if {org_hash(o) for o in df.org} & set(fz["calibration_org_hashes"]):
        raise SystemExit("Test organisations overlap calibration organisations.")
    alpha, scores, res = CFG["alpha"] / 3, closability(df), {}
    for target, ts in fz["thresholds"].items():
        dec = {"always_review": np.zeros(len(df), bool)}
        dec.update({p: scores[p] >= (np.inf if t is None else t) for p, t in ts.items()})
        boot = paired_bootstrap(df, dec, "svm")
        res[target] = {p: dict(summary(df, c, alpha), **boot[p], threshold=ts.get(p)) for p, c in dec.items()}
        for p in ts:
            met = bool(res[target][p]["upper_org"] <= float(target))
            res[target][p].update(risk_target_met=met, claimed_coverage=res[target][p]["coverage_weighted"] if met else 0.0)
    Path(out).write_text(json.dumps(dict(input_sha256=sha(data), missing=missing(df), alpha_per_policy=alpha,
                                         by_target=res), indent=2) + "\n")
    print(Path(out).read_text())


def load_saved(primary):
    """The opened 1,200 incidents with SVM scores (deterministic refit, verified) and saved LLM predictions."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.pipeline import make_pipeline
    from sklearn.svm import LinearSVC

    from src.guide_bundle import requests_for_eval
    from src.guide_prompt import swap
    from src.llm import guide, guide_gemma

    with contextlib.chdir(primary):  # loaders use relative paths; nothing is written
        reqs = requests_for_eval()
    proc, results = primary / "data/processed", primary / "results"
    train, ev = (pd.read_parquet(proc / f"guide_{n}.parquet") for n in ("train", "eval"))
    C = json.loads((results / "guide/baseline.json").read_text())["C"]
    svm = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                                        token_pattern=r"(?u)\b[\w.\-/]+\b", max_features=20000),
                        LinearSVC(C=C, class_weight="balanced", random_state=42)).fit(train.text, train.label_tp)
    saved = pd.read_csv(results / "guide/svm.csv")
    ev["svm_score"] = svm.decision_function(ev.text)
    mismatch = int((ev.alert_id.map(dict(zip(saved.alert_id, saved.svm))) != (ev.svm_score > 0)).sum())
    if mismatch:
        raise ValueError(f"SVM refit differs from saved predictions on {mismatch} incidents")
    org = ev.alert_id.str.extract(r"guide:(\d+)_(\d+)")
    ev["org"], ev["incident"] = org[0], org[1]

    runs, provenance = {}, {}
    for name, mod, prompts, rel in (
            ("qwen3", guide, reqs, "guide/guide"), ("qwen3_guide_prompt", guide, swap(reqs), "guide_prompt/guide_prompt_qwen"),
            ("gemma3", guide_gemma, reqs, "guide_gemma/guide_gemma"),
            ("gemma3_guide_prompt", guide_gemma, swap(reqs), "guide_prompt/guide_prompt_gemma")):
        path = results / f"{rel}_predictions.jsonl"
        pred = pd.read_json(path, lines=True).set_index("alert_id")
        expected = {r["alert_id"]: mod.request_key(r) for r in prompts}
        cache = {json.loads(s)["key"] for s in (results / f"{rel}_cache.jsonl").read_text().splitlines() if s}
        bad = sum(pred.cache_key.get(a) != k for a, k in expected.items())
        if len(pred) != len(expected) or not pred.index.is_unique or bad:
            raise ValueError(f"Incomplete or mismatched predictions: {path} ({bad} key mismatches)")
        fallback = pred.source != "llm"
        provenance[name] = dict(model=mod.MODEL, predictions=len(pred), key_mismatches=bad,
                                keys_in_cache=int(pred.cache_key.isin(cache).sum()), distinct_keys=int(pred.cache_key.nunique()),
                                fallback=int(fallback.sum()), sha256=sha(path))
        is_tp = pred.is_true_positive.astype(float).mask(fallback)
        runs[name] = ev.assign(llm_is_tp=ev.alert_id.map(is_tp), llm_confidence=ev.alert_id.map(pred.confidence.mask(fallback)))
    seen = set(train.alert_id.str.extract(r"guide:(\d+)_")[0])
    provenance.update(svm_refit_mismatches=mismatch, incidents_with_text_in_svm_train=int(ev.text.isin(train.text).sum()),
                      incidents_from_svm_train_orgs=int(ev.org.isin(seen).sum()))
    return runs, ev.org.isin(seen).to_numpy(), provenance


def handoff(primary, per_grade=20):
    """Blinded analyst sheet from the already-opened sample: distinct texts, no label or prediction; key kept apart."""
    out = Path("data/interim/guide_raid")
    if (out / "analyst_cases.csv").exists():
        raise SystemExit("analyst sheet exists; do not redraw.")
    ev = pd.read_parquet(primary / "data/processed/guide_eval.parquet").drop_duplicates("text")
    pick = pd.concat(g.sample(per_grade, random_state=CFG["seed"]) for _, g in ev.groupby("grade"))
    pick = pick.sample(frac=1, random_state=CFG["seed"]).reset_index(drop=True)
    pick["case"] = [f"C{i:03d}" for i in range(1, len(pick) + 1)]
    out.mkdir(parents=True, exist_ok=True)
    pick[["case", "text"]].assign(verdict_tp_nontp_insufficient="", enough_to_auto_close_yes_no="",
                                  must_go_to_human_yes_no="", fields_only_known_after_triage="", note="").to_csv(
        out / "analyst_cases.csv", index=False)
    pick[["case", "alert_id", "grade"]].to_csv(out / "analyst_key.csv", index=False)
    print(len(pick), "cases ->", out / "analyst_cases.csv")


def retro(primary):
    start = time.time()
    runs, seen, provenance = load_saved(primary)
    alpha, base = CFG["alpha"], runs["qwen3"]
    s = closability(base)
    dec = {"always_review": np.zeros(len(base), bool), "svm": s["svm"] > NEVER}
    for name, df in runs.items():
        c = closability(df)
        for t in (.90, .95):
            dec[f"{name}@{t}"] = c["qwen3"] >= t
            dec[f"agreement_svm_{name}@{t}"] = c["agreement"] >= t
    boot = paired_bootstrap(base, dec, "svm")
    policies = {p: dict(summary(base, c, alpha), **boot[p]) for p, c in dec.items()}
    new = {p: summary(base[~seen], c[~seen], alpha) for p, c in dec.items()}

    curves = {}
    for name, df in runs.items():
        for kind, score in (("llm", closability(df)["qwen3"]), ("agreement", closability(df)["agreement"])):
            curves[f"{kind}:{name}"] = [dict(threshold=float(t), **summary(base, score >= t, alpha))
                                        for t in np.unique(score[np.isfinite(score)])[::-1]]
    svm_t = np.unique(s["svm"][s["svm"] > NEVER])[::-1]
    curves["svm"] = [dict(threshold=float(t), **summary(base, s["svm"] >= t, alpha)) for t in svm_t]
    best = {name: {str(r): max((p["coverage_weighted"] for p in c if p["upper_org"] <= r), default=0.0)
                   for r in (CFG["primary_target"], CFG["sensitivity_target"])} for name, c in curves.items()}

    need = [dict(target=r, alpha=round(a, 4), zero_miss_min=sample_size(r, a), power80_if_true_half_target=sample_size(r, a, r / 2))
            for r in (.01, .05) for a in (alpha, alpha / 3)]
    res = dict(status="RETROSPECTIVE: holdout already opened; thresholds not calibrated on independent data; "
                      "no confirmatory or deployment claim",
               provenance=provenance, orgs=int(base.org.nunique()), per_grade=base.grade.value_counts().to_dict(),
               policies=policies, policies_orgs_unseen_by_svm_train=new,
               best_in_sample_coverage_within_upper_bound=best, required_tp_orgs=need, curves=curves,
               seconds=round(time.time() - start, 1))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "retro.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k != "curves"}, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd in ("retro", "handoff"):
        sub.add_parser(cmd).add_argument("--primary", type=Path, required=True)
    for cmd in ("calibrate", "evaluate"):
        p = sub.add_parser(cmd)
        p.add_argument("--data", required=True)
        p.add_argument("--frozen", required=True)
        if cmd == "evaluate":
            p.add_argument("--out", required=True)
    a = vars(ap.parse_args())
    {"retro": retro, "handoff": handoff, "calibrate": calibrate, "evaluate": evaluate}[a.pop("cmd")](**a)
