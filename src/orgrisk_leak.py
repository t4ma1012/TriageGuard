"""What the three excluded triage-side fields would add: the same new-organisation arm with and without them.

Not in the locked protocol (exploratory). Grid from the fit rows in both settings, so they differ only in the features.
"""
import json
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.metrics import roc_auc_score

from src import orgrisk as o

SPLITS = 5


def with_fields(d, leak):
    """Append 0/1 columns; rows with identical features (old and new) share a text code again."""
    v, code = np.unique(leak, axis=0, return_inverse=True)
    pair = d.text.astype("int64") * len(v) + code.ravel()
    u, d.text = np.unique(pair, return_inverse=True)
    d.x = sparse.hstack([d.x[u // len(v)], sparse.csr_matrix(v[u % len(v)].astype(np.float32))]).tocsr()
    return d


def job(tag):
    inc = pd.read_parquet(o.WORK / "inc_1h.parquet", columns=["org", "incident"])
    leak = pd.read_parquet(o.WORK / "leak_1h.parquet")
    key = inc.org.to_numpy("int64") * 10 ** 8 + inc.incident.to_numpy("int64")
    d = o.Data()
    d.gx = None
    rows = np.searchsorted(key, d.key)
    assert (np.diff(key) > 0).all() and (key[rows] == d.key).all()
    if tag != "excluded":
        cols = [c for c in leak if tag == "all three" or c.startswith(tag)]
        d = with_fields(d, leak[cols].to_numpy()[rows])
    out = []
    for seed in range(SPLITS):
        fit, cal, test = o.arms(d, seed)["new_org"]
        for name in ("lr", "xgb"):
            lev, g = o.fit_scores(d, name, fit)
            cm, cn, _, _ = o.counts(d, lev, g, cal)
            k = o.calibrate(cm, cn, .05, 30)["rcps_inc"]
            r = o.risks(*o.counts(d, lev, g, test), k, 30, .05)
            out.append(dict(fields=tag, model=name, seed=seed, auc=roc_auc_score(d.y[test], lev[test]), inc=r["inc"], coverage=r["coverage"]))
    print(tag, flush=True)
    return out


def main():
    with Pool(2) as p:
        out = sum(p.map(job, ("excluded", "EvidenceRole", "SuspicionLevel", "LastVerdict", "all three"), chunksize=1), [])
    leak = pd.read_parquet(o.WORK / "leak_1h.parquet")
    t = pd.DataFrame(out)
    s = t.groupby(["fields", "model"])[["auc", "inc", "coverage"]].agg(["mean", "std"])
    s.columns = ["_".join(c) for c in s.columns]
    y = pd.read_parquet(o.WORK / "inc_1h.parquet", columns=["grade"]).grade.eq(o.TP).to_numpy()
    values = [dict(value=c, share=float(leak[c].mean()), tp_rate=float(y[leak[c]].mean())) for c in leak if leak[c].sum() >= 1000]
    (o.OUT / "leak.json").write_text(json.dumps(dict(splits=SPLITS, base_tp_rate=float(y.mean()), models=s.round(5).reset_index().to_dict("records"), values=values), indent=1) + "\n")
    print(s.round(4).to_string())
    print(pd.DataFrame(values).round(3).to_string())


if __name__ == "__main__":
    main()
