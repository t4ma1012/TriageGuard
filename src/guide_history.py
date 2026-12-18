"""EXPLORATORY GUIDE diagnostic: early-alert features vs the same plus strictly pre-incident unlabeled org alert history.
Supervised, not an LLM, not G1/T30. OrgId only joins history; IDs are never model features. Dev = fit/validation orgs of the
guide_seq track; holdout = organisations that appear in NO earlier sample (fit, validation, scored test, F1 train/holdout,
published sample, SVM train). Stages: sample, freeze, test (scored once)."""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from src import guide_seq as sq
from src.data.guide import KEY, TP, chunks, draw, population
from src.eval.metrics import macro_f1
from src.guide_f1 import SEED, best_threshold, weighted_f1

RAW, INTERIM, OUT = sq.RAW, Path("data/interim/guide_history"), Path("results/guide_history")
HIST_COLS = ["AlertId", "Timestamp", "DetectorId", "AlertTitle", "Category"]
WINDOWS = {"7d": 7 * 86400, "30d": 30 * 86400}
N_HOLD = 2_000  # per grade, capped by availability
CUTOFF = "6h"  # early window frozen by the guide_seq track on its validation orgs


def earlier_orgs():
    """Organisations touched by any earlier fitting, validation, tuning or scoring."""
    org = lambda s: set(s.astype(str))  # noqa: E731
    ids = lambda p: org(pd.read_parquet(p, columns=["alert_id"]).alert_id.str.extract(r"guide:(\d+)_")[0])  # noqa: E731
    seq = pd.read_parquet(sq.INTERIM / "incidents.parquet", columns=["OrgId"])
    return (org(seq.OrgId) | org(pd.read_parquet("data/interim/guide_f1/train.parquet", columns=["OrgId"]).OrgId)
            | org(pd.read_parquet("data/interim/guide_f1/hold.parquet", columns=["OrgId"]).OrgId)
            | ids("data/processed/guide_eval.parquet") | ids("data/processed/guide_train.parquet")
            | ids("data/processed/guide_fewshot.parquet"))


def sample():
    INTERIM.mkdir(parents=True, exist_ok=True)
    pool, _, _ = population(RAW)
    used = earlier_orgs()
    fresh = pool[~pool.OrgId.isin(used)]
    n = min(N_HOLD, int(fresh.grade.value_counts().min()))
    picked = draw(fresh, [n] * 3, SEED + 2)
    hist, rows = [], []
    for df in chunks(RAW, sorted(set(HIST_COLS + sq.COLS))):
        hist.append(df[["OrgId", *HIST_COLS]].drop_duplicates(["OrgId", "AlertId"]))
        rows.append(df.merge(picked[KEY], on=KEY))
    hist = pd.concat(hist).drop_duplicates(["OrgId", "AlertId"])
    hist.to_parquet(INTERIM / "history.parquet", index=False)
    pd.concat(rows).to_parquet(INTERIM / "hold_rows.parquet", index=False)
    picked["y"], picked["part"] = picked.grade == TP, "hold"
    picked.to_parquet(INTERIM / "hold_incidents.parquet", index=False)
    info = dict(orgs_total=int(pool.OrgId.nunique()), orgs_used_by_earlier_samples=len(used & set(pool.OrgId)),
                fresh_orgs=int(fresh.OrgId.nunique()), holdout_orgs=int(picked.OrgId.nunique()),
                holdout_per_grade=n, holdout_population=fresh.grade.value_counts().to_dict(),
                holdout_weights=picked.groupby("grade").weight.first().to_dict(),
                overlap_with_earlier_orgs=int(picked.OrgId.isin(used).sum()),
                history_alerts=len(hist), data_first_alert=str(pd.to_datetime(hist.Timestamp, utc=True).min()))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "sample.json").write_text(json.dumps(info, indent=2, default=float) + "\n")
    print(json.dumps(info, indent=2, default=float))


def history_table():
    h = pd.read_parquet(INTERIM / "history.parquet")
    h["ts"] = pd.to_datetime(h.Timestamp, utc=True, errors="coerce")
    h = h[h.ts.notna()].assign(dt=lambda d: d.DetectorId + ":" + d.AlertTitle).sort_values(["OrgId", "ts"])
    h["ns"] = h.ts.dt.as_unit("ns").astype("int64")  # explicit ns: pandas may parse to ms/us
    return {o: (g.ns.to_numpy(), g.AlertId.to_numpy(), g.dt.to_numpy(), g.Category.to_numpy(), g.DetectorId.to_numpy())
            for o, g in h.groupby("OrgId")}, int(h.ns.min())


def history_features(win, table, start, window_s):
    """Per incident, org alerts with ts strictly before the incident's first alert (and not in the incident)."""
    out, w = [], window_s * 10**9
    for key, g in win.groupby(KEY, sort=True):
        t0 = int(g.ts.min().value)
        a = g.drop_duplicates("AlertId")
        f = dict(h_avail_days=min(w, t0 - start) / 86400e9)  # < window means left-censored history
        ns, ids, dt, cat, det = table.get(key[0], (np.empty(0, "int64"),) + (np.empty(0, object),) * 4)
        lo, hi = np.searchsorted(ns, t0 - w, "left"), np.searchsorted(ns, t0, "left")  # strictly < first alert
        keep = ~np.isin(ids[lo:hi], a.AlertId.to_numpy())
        dts, cats, dets = dt[lo:hi][keep], cat[lo:hi][keep], det[lo:hi][keep]
        n = len(dts)
        f.update(h_n_log=float(np.log1p(n)), h_rate_per_day=n / max(f["h_avail_days"], 1e-3))
        mine = [f"{d}:{t}" for d, t in zip(a.DetectorId, a.AlertTitle, strict=True)]
        counts = [int((dts == v).sum()) for v in mine]
        f.update(h_dt_first_log=float(np.log1p(counts[0])), h_dt_max_log=float(np.log1p(max(counts))),
                 h_dt_mean_log=float(np.log1p(np.mean(counts))), h_novel_frac=float(np.mean([c == 0 for c in counts])),
                 h_dt_first_share=counts[0] / max(n, 1),
                 h_cat_first_log=float(np.log1p((cats == a.Category.iloc[0]).sum())),
                 h_det_first_log=float(np.log1p((dets == a.DetectorId.iloc[0]).sum())))
        out.append(f)
    return out


def dev_and_hold(window_name=None):
    """(incidents, early features, history table, window rows) for dev and holdout; early = guide_seq features."""
    inc = pd.read_parquet(sq.INTERIM / "incidents.parquet")
    dev = inc[inc.part.isin(["fit", "val"])]
    rows = sq.load_rows().merge(dev[KEY], on=KEY)
    hold_inc = pd.read_parquet(INTERIM / "hold_incidents.parquet")
    hold_rows = pd.read_parquet(INTERIM / "hold_rows.parquet")
    hold_rows["ts"] = pd.to_datetime(hold_rows.Timestamp, utc=True, errors="coerce")
    return pd.concat([dev, hold_inc], ignore_index=True), pd.concat([rows, hold_rows], ignore_index=True)


def build(window_name):
    inc, rows = dev_and_hold()
    win = sq.window(rows, sq.CUTOFFS[CUTOFF])
    ids, _, seq = sq.featurize(win)
    table, start = history_table()
    hist = history_features(win, table, start, WINDOWS[window_name])
    inc = ids.merge(inc, on=KEY, validate="1:1")
    inc["text"] = ""
    return inc, seq, [{**s, **h} for s, h in zip(seq, hist, strict=True)], hist


def freeze():
    res = {}
    for name in WINDOWS:
        inc, base, both, hist = build(name)
        sub = inc.part.isin(["fit", "val"]).to_numpy()
        d = inc[sub].reset_index(drop=True)
        pick = lambda fs: [f for f, k in zip(fs, sub, strict=True) if k]  # noqa: E731
        sc, val = {}, None
        for kind, feats in (("early", pick(base)), ("history", pick(both))):
            tr, ev = (d.part == "fit").to_numpy(), (d.part == "val").to_numpy()
            sc[kind] = sq.fit_predict(d[tr], [f for f, k in zip(feats, tr, strict=True) if k],
                                      [f for f, k in zip(feats, ev, strict=True) if k], "boost")
            val = d[ev]
        y, w = val.y.to_numpy(), val.weight.to_numpy()
        thr = {k: best_threshold(y, v, w) for k, v in sc.items()}
        avail = pd.Series([h["h_avail_days"] for h in hist])
        res[name] = dict(threshold=thr, val_weighted_macro_f1={k: weighted_f1(y, sc[k] >= thr[k], w) for k in sc},
                         share_left_censored_dev_and_hold=float((avail < WINDOWS[name] / 86400 - 1e-6).mean()),
                         median_avail_days=float(avail.median()))
        print(name, res[name], flush=True)
    chosen = max(res, key=lambda k: res[k]["val_weighted_macro_f1"]["history"])
    (OUT / "frozen.json").write_text(json.dumps(dict(window=chosen, early_cutoff=CUTOFF, by_window=res, config=sq.CFG,
        rule="window chosen by history-model validation macro-F1 on dev validation orgs; thresholds on same; fit on dev fit orgs only"), indent=2) + "\n")
    print("FROZEN", chosen)


def test():
    from src.guide_clusters import _f1, sensitivity

    if (OUT / "final.json").exists():
        raise SystemExit("final.json exists: fresh holdout orgs are scored once.")
    fz = json.loads((OUT / "frozen.json").read_text())
    inc, base, both, hist = build(fz["window"])
    thr = fz["by_window"][fz["window"]]["threshold"]
    fit, hold = (inc.part == "fit").to_numpy(), (inc.part == "hold").to_numpy()
    pick = lambda fs, m: [f for f, k in zip(fs, m, strict=True) if k]  # noqa: E731
    d, ev = inc[fit], inc[hold].reset_index(drop=True)
    pred = {k: sq.fit_predict(d, pick(fs, fit), pick(fs, hold), "boost") >= thr[k]
            for k, fs in (("early", base), ("history", both))}
    y, w = ev.y.to_numpy(), ev.weight.to_numpy()

    def sc(wt):
        f = {k: _f1(y, pred[k], wt) for k in pred}
        return dict(f, history_minus_early=f["history"] - f["early"])

    frame = ev.rename(columns={"OrgId": "org"}).assign(svm=pred["early"], label_tp=ev.y)
    clus = sensitivity(frame, "org", scores_fn=sc)
    avail = pd.Series([h["h_avail_days"] for h, k in zip(hist, hold, strict=True) if k])
    res = dict(status="exploratory supervised diagnostic on fresh organisations, NOT an LLM, not G1/T30",
               window=fz["window"], early_cutoff=CUTOFF, n=len(ev), orgs=int(ev.OrgId.nunique()),
               per_grade=ev.grade.value_counts().to_dict(), weights=ev.groupby("grade").weight.first().to_dict(),
               weighted_macro_f1={k: macro_f1(y, pred[k], w) for k in pred}, org_cluster_bootstrap=clus,
               holdout_history=dict(median_avail_days=float(avail.median()),
                                    share_left_censored=float((avail < WINDOWS[fz["window"]] / 86400 - 1e-6).mean())),
               target_080_reached=bool(macro_f1(y, pred["history"], w) >= .80))
    (OUT / "final.json").write_text(json.dumps(res, indent=2, allow_nan=False, default=float) + "\n")
    print(json.dumps(res, indent=2, default=float))


if __name__ == "__main__":
    stage = {"sample": sample, "freeze": freeze, "test": test}.get(sys.argv[1] if len(sys.argv) == 2 else "")
    if stage is None:
        raise SystemExit("Use: sample | freeze | test")
    stage()
