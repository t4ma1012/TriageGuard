"""EXPLORATORY GUIDE early-window sequence experiment (supervised, not an LLM, not G1/T30).
Organisations are split into fit / validation / test (disjoint OrgId, all from GUIDE_Train.csv, so no incident of the
published sample or of the earlier f1 holdout, both from GUIDE_Test.csv, is reused). Features use only alerts whose
Timestamp is within CUTOFF after the incident's first alert. Stages: sample, inspect, freeze, test (scored once)."""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

from src.data.guide import KEY, TP, chunks, draw, incident_text, population
from src.eval.metrics import macro_f1
from src.guide_f1 import SEED, best_threshold, booster, fit_vec, matrix, weighted_f1

RAW, INTERIM, OUT = Path("data/raw/guide/GUIDE_Train.csv"), Path("data/interim/guide_seq"), Path("results/guide_seq")
COLS = ["AlertId", "Timestamp", "DetectorId", "AlertTitle", "Category", "MitreTechniques", "EntityType"]
SIZES = dict(fit=15_000, val=4_000, test=4_000)  # per grade
SHARE = dict(fit=.60, val=.15, test=.25)  # of organisations
CUTOFFS = {"1h": 3600, "6h": 21600}
CFG = dict(max_depth=6, n_estimators=300, learning_rate=.08)


def sample():
    INTERIM.mkdir(parents=True, exist_ok=True)
    pool, _, _ = population(RAW)
    orgs = np.random.default_rng(SEED).permutation(np.sort(pool.OrgId.unique()))
    edges = np.cumsum([int(len(orgs) * s) for s in SHARE.values()])[:-1]
    part_of = {o: p for p, grp in zip(SHARE, np.split(orgs, edges), strict=True) for o in grp}
    pool["part"] = pool.OrgId.map(part_of)
    blocks, info = [], {}
    for part, n in SIZES.items():
        sub = pool[pool.part == part]
        picked = draw(sub, [n] * 3, SEED)
        picked["part"] = part
        blocks.append(picked)
        info[part] = dict(orgs=int(sub.OrgId.nunique()), population=sub.grade.value_counts().to_dict(),
                          weights=picked.groupby("grade").weight.first().to_dict())
    inc = pd.concat(blocks)
    rows = pd.concat([df.merge(inc[KEY], on=KEY) for df in chunks(RAW, COLS)])
    rows.to_parquet(INTERIM / "rows.parquet", index=False)
    inc["y"] = inc.grade == TP
    inc.to_parquet(INTERIM / "incidents.parquet", index=False)
    old = set(pd.read_parquet("data/processed/guide_eval.parquet", columns=["alert_id"]).alert_id.str.extract(r"guide:(\d+)_")[0])
    f1h = set(pd.read_parquet("data/interim/guide_f1/hold.parquet", columns=["OrgId"]).OrgId)
    test_orgs = set(inc[inc.part == "test"].OrgId)
    info["overlap"] = dict(test_orgs=len(test_orgs), also_in_published_eval_orgs=len(test_orgs & old),
                           also_in_f1_holdout_orgs=len(test_orgs & f1h), incident_overlap_with_scored_test_files=0,
                           note="scored incidents come from GUIDE_Test.csv; this track uses GUIDE_Train.csv only")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "sample.json").write_text(json.dumps(info, indent=2, default=int) + "\n")
    print(json.dumps(info, indent=2, default=int))


def load_rows():
    rows = pd.read_parquet(INTERIM / "rows.parquet")
    rows["ts"] = pd.to_datetime(rows.Timestamp, utc=True, errors="coerce")
    return rows


def inspect():
    rows = load_rows()
    a = rows.drop_duplicates(KEY + ["AlertId"])
    g = a.groupby(KEY).ts
    span, n = (g.max() - g.min()).dt.total_seconds(), g.size()
    q = lambda s: {str(p): float(s.quantile(p)) for p in (.1, .25, .5, .75, .9)}  # noqa: E731
    res = dict(rows=len(rows), alerts=len(a), incidents=len(n), missing_timestamp_alerts=int(a.ts.isna().sum()),
               span_seconds=q(span), alerts_per_incident=q(n.astype(float)), share_single_alert=float((n == 1).mean()),
               first_alert_range=[str(a.ts.min()), str(a.ts.max())],
               share_span_within={k: float((span <= v).mean()) for k, v in CUTOFFS.items()},
               provenance=("Timestamp is the per-alert time in GUIDE; there is no incident creation or analyst decision time, "
                           "so the cutoff is an early-window PROXY and does not establish observed analyst-time availability."))
    (OUT / "timestamps.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))


def window(rows, cutoff):
    """Per incident: alerts sorted by time within `cutoff` seconds of the first alert, plus their entity rows."""
    r = rows[rows.ts.notna()]
    t0 = r.groupby(KEY).ts.transform("min")
    return r[(r.ts - t0).dt.total_seconds() <= cutoff].assign(sec=lambda d: (d.ts - t0.loc[d.index]).dt.total_seconds())


def featurize(win):
    keys, base, seq = [], [], []
    for key, g in win.groupby(KEY, sort=True):
        a = g.drop_duplicates("AlertId").sort_values(["sec", "AlertId"])
        det, tit, cat = a.DetectorId.tolist(), a.AlertTitle.tolist(), a.Category.tolist()
        dt = [f"{d}:{t}" for d, t in zip(det, tit, strict=True)]
        f = Counter(n_alerts=len(a), n_detectors=len(set(det)), n_titles=len(set(tit)), n_categories=len(set(cat)),
                    n_entity_types=g.EntityType.nunique())
        f.update({f"d={v}": n for v, n in Counter(det).items()})
        f.update({f"t={v}": n for v, n in Counter(tit).items()})
        f.update({f"c={v}": n for v, n in Counter(cat).items()})
        f.update({f"dt={v}": n for v, n in Counter(dt).items()})
        f.update(Counter(f"m={m}" for s in a.MitreTechniques for m in s.split(";") if m))
        f.update({f"e={v}": n for v, n in g.EntityType.value_counts().items()})
        s = Counter()
        sec = a.sec.to_numpy()
        for i in range(min(3, len(a))):
            s[f"p{i}c={cat[i]}"] = 1
            s[f"p{i}dt={dt[i]}"] = 1
        for i in range(len(a) - 1):
            if cat[i] != cat[i + 1]:
                s[f"tc={cat[i]}>{cat[i + 1]}"] += 1
            if dt[i] != dt[i + 1]:
                s[f"tt={dt[i]}>{dt[i + 1]}"] += 1
        gaps = np.diff(sec)
        for i, v in enumerate(gaps[:4]):
            s[f"gap{i}"] = float(np.log1p(v))
        s["gap_median"] = float(np.log1p(np.median(gaps))) if len(gaps) else 0.
        s["span_log"] = float(np.log1p(sec[-1])) if len(sec) else 0.
        for lo, hi in ((0, 60), (60, 300), (300, 1800), (1800, 1e9)):
            m = (sec >= lo) & (sec < hi)
            s[f"bin{lo}_alerts"] = int(m.sum())
            s[f"bin{lo}_newdet"] = len({det[i] for i in np.flatnonzero(m)} - set(det[:int(np.argmax(sec >= lo))] if lo else []))
        s["n_cat_changes"] = sum(c1 != c2 for c1, c2 in zip(cat, cat[1:], strict=False))
        second = next((sec[i] for i in range(1, len(cat)) if cat[i] != cat[0]), None)
        if second is not None:
            s["t_second_category_log"] = float(np.log1p(second))
        keys.append(key)
        base.append(dict(f))
        seq.append({**f, **s})
    return pd.DataFrame(keys, columns=KEY), base, seq


def build(cutoff):
    inc = pd.read_parquet(INTERIM / "incidents.parquet")
    win = window(load_rows(), CUTOFFS[cutoff])
    ids, base, seq = featurize(win)
    texts = {k: incident_text(g) for k, g in win.groupby(KEY)}
    inc = ids.merge(inc, on=KEY, validate="1:1")
    inc["text"] = [texts[k] for k in inc[KEY].itertuples(index=False, name=None)]
    return inc, base, seq


def fit_predict(train, ftr, fte, kind):
    if kind == "svm":
        m = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                                          token_pattern=r"(?u)\b[\w.\-/]+\b", max_features=20000),
                          LinearSVC(C=1.0, class_weight="balanced", random_state=SEED)).fit(train.text, train.y)
        return m.decision_function(fte)
    vec = fit_vec(ftr)
    w = train.weight.to_numpy()
    m = booster(CFG).fit(matrix(vec, ftr), train.y.to_numpy(), sample_weight=w / w.mean())
    return m.predict_proba(matrix(vec, fte))[:, 1]


def run_part(inc, base, seq, fit_part, eval_part):
    tr, ev = (inc.part == fit_part).to_numpy(), (inc.part == eval_part).to_numpy()
    pick = lambda fs, m: [f for f, k in zip(fs, m, strict=True) if k]  # noqa: E731
    return {"seq": fit_predict(inc[tr], pick(seq, tr), pick(seq, ev), "boost"),
            "nonseq": fit_predict(inc[tr], pick(base, tr), pick(base, ev), "boost"),
            "svm": fit_predict(inc[tr], None, inc[ev].text, "svm")}, inc[ev]


def freeze():
    res = {}
    for cutoff in CUTOFFS:
        inc, base, seq = build(cutoff)
        scores, val = run_part(inc, base, seq, "fit", "val")
        y, w = val.y.to_numpy(), val.weight.to_numpy()
        thr = {k: (0. if k == "svm" else best_threshold(y, scores[k], w)) for k in scores}
        res[cutoff] = dict(threshold=thr, val_weighted_macro_f1={k: weighted_f1(y, scores[k] >= thr[k], w) for k in scores},
                           n_incidents=len(inc))
        print(cutoff, res[cutoff], flush=True)
    chosen = max(res, key=lambda c: res[c]["val_weighted_macro_f1"]["seq"])
    frozen = dict(cutoff=chosen, by_cutoff=res, config=CFG, svm_C=1.0, fit_orgs="fit partition",
                  rule="cutoff chosen by sequence-model validation macro-F1; thresholds tuned on validation orgs; "
                       "models fitted on fit orgs only; test orgs untouched until `test`")
    (OUT / "frozen.json").write_text(json.dumps(frozen, indent=2) + "\n")
    print("FROZEN", chosen)


def test():
    from src.guide_clusters import sensitivity

    if (OUT / "final.json").exists():
        raise SystemExit("final.json exists: test organisations are scored once.")
    fz = json.loads((OUT / "frozen.json").read_text())
    inc, base, seq = build(fz["cutoff"])
    scores, ev = run_part(inc, base, seq, "fit", "test")
    thr = fz["by_cutoff"][fz["cutoff"]]["threshold"]
    ev = ev.reset_index(drop=True).assign(label_tp=lambda d: d.y)
    pred = {k: scores[k] >= thr[k] for k in scores}
    y, w = ev.y.to_numpy(), ev.weight.to_numpy()

    def sc(wt):
        f = {k: macro_f1(y, pred[k], wt) for k in pred}
        return dict(f, seq_minus_nonseq=f["seq"] - f["nonseq"], seq_minus_svm=f["seq"] - f["svm"],
                    nonseq_minus_svm=f["nonseq"] - f["svm"])

    clus = sensitivity(ev.rename(columns={"OrgId": "org"}).assign(svm=pred["svm"]), "org", scores_fn=sc)
    res = dict(status="exploratory early-window PROXY, supervised, NOT an LLM, not G1/T30; test orgs disjoint from fit/val",
               cutoff=fz["cutoff"], cutoff_seconds=CUTOFFS[fz["cutoff"]], n=len(ev), orgs=int(ev.OrgId.nunique()),
               per_grade=ev.grade.value_counts().to_dict(), weights=ev.groupby("grade").weight.first().to_dict(),
               weighted_macro_f1={k: macro_f1(y, pred[k], w) for k in pred}, org_cluster_bootstrap=clus,
               recall_by_grade={k: {g: float(pred[k][ev.grade.to_numpy() == g].mean()) for g in ev.grade.unique()} for k in pred},
               target_080_reached=bool(macro_f1(y, pred["seq"], w) >= .80))
    (OUT / "final.json").write_text(json.dumps(res, indent=2, allow_nan=False, default=float) + "\n")
    print(json.dumps(res, indent=2, default=float))


if __name__ == "__main__":
    stage = {"sample": sample, "inspect": inspect, "freeze": freeze, "test": test}.get(sys.argv[1] if len(sys.argv) == 2 else "")
    if stage is None:
        raise SystemExit("Use: sample | inspect | freeze | test")
    stage()
