"""Post-hoc checks asked for by the review (not in the locked protocol) -> results/orgrisk/checks.json

shared   GUIDE incidents of one organisation can contain the same alert. The same_org and random arms are repeated with whole
         groups of alert-sharing incidents on one side. new_org is unaffected: such groups never cross organisations.
size     calibration TPs and share of splits that close nothing, per arm
"""
import json
from multiprocessing import Pool

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from src import orgrisk as o

SPLITS = 100
D = None


def groups(d):
    """Key of the alert-sharing group of every incident of d."""
    r = pq.read_table(o.WORK / "rows.parquet", columns=["OrgId", "IncidentId", "AlertId"]).to_pandas().drop_duplicates()
    key = r.OrgId.to_numpy("int64") * 10 ** 8 + r.IncidentId.to_numpy("int64")
    order = np.argsort(d.key)
    i = np.minimum(np.searchsorted(d.key[order], key), len(key) - 1).clip(max=len(order) - 1)
    ok = d.key[order][i] == key
    inc, alert = order[i[ok]], pd.factorize(r.OrgId.to_numpy("int64")[ok] * 10 ** 10 + r.AlertId.to_numpy("int64")[ok])[0]
    n, m = len(d.key), alert.max() + 1
    _, lab = connected_components(coo_matrix((np.ones(len(inc)), (inc, n + alert)), (n + m, n + m)), directed=False)
    first = np.full(lab.max() + 1, -1, "int64")
    first[lab[:n][::-1]] = d.key[::-1]
    return first[lab[:n]]


def init(g):
    global D
    D = o.Data()
    D.group = g


def job(seed):
    own, out = D.key, []
    for tag, key in (("incident", own), ("alert group", D.group)):
        D.key = key
        a = o.arms(D, seed)
        D.key = own
        for arm in ("same_org", "new_org", "random") if seed < 40 else ("same_org", "new_org"):
            if arm == "new_org" and tag != "incident":
                continue
            fit, cal, test = a[arm]
            for name in o.MODELS:
                lev, g = o.fit_scores(D, name, fit)
                cm, cn, _, _ = o.counts(D, lev, g, cal)
                k = o.calibrate(cm, cn, .05, 30)["rcps_inc"]
                r = o.risks(*o.counts(D, lev, g, test), k, 30, .05)
                shared = np.isin(D.group[test], D.group[cal | fit]).mean()
                out.append(dict(arm=arm, unit=tag, inc=r["inc"], exceed=r["inc"] > .05 + o.EPS, coverage=r["coverage"], shared=shared, cal_tp=int(cn.sum()), closes_nothing=k < 0))
    return out


if __name__ == "__main__":
    d = o.Data()
    g = groups(d)
    assert (g // 10 ** 8 == d.key // 10 ** 8).all()  # groups stay inside one organisation
    size = np.unique(g, return_counts=True)[1]
    info = dict(incidents=len(g), groups=len(size), in_shared=float(size[size > 1].sum() / len(g)), largest=int(size.max()), splits=SPLITS)
    print(info, flush=True)
    with Pool(3, init, (g,)) as p:
        t = pd.DataFrame(sum(p.imap_unordered(job, range(SPLITS)), []))
    b = t.groupby(["arm", "unit"])
    s = b[["inc", "exceed", "coverage", "shared", "closes_nothing"]].mean().join(b.cal_tp.quantile([.1, .5, .9]).unstack().rename(columns={.1: "tp_q10", .5: "tp_q50", .9: "tp_q90"}))
    (o.OUT / "checks.json").write_text(json.dumps(dict(info=info, rows=s.round(5).reset_index().to_dict("records")), indent=1) + "\n")
    print(s.round(3).to_string())
