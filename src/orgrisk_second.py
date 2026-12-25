"""The same transfer question on two other sources, with the engine of src/orgrisk.py.

secbench  SecAlertBench, human Attack / Non-Attack labels; cluster = detection rule (no enterprise id is released)
ait       AIT-ADS, labels inferred by this repository from attack windows; cluster = scenario (8)
Aggregates only -> results/orgrisk/second.json. SecAlertBench has no licence: nothing row-level is written.
"""
import itertools
import json
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from src import orgrisk as o
from src.orgrisk_data import PRIMARY
from src.secbench import DATA, features, text

CAP, SPLITS = 30, 200
D = None


class Clusters:
    """Same fields as orgrisk.Data; the score grid comes from the fit rows because there is no separate dev part."""

    def __init__(self, texts, cluster, y):
        self.orgs, self.org = np.unique(cluster, return_inverse=True)
        u, self.text = np.unique(texts, return_inverse=True)
        self.x = TfidfVectorizer(token_pattern=r"[^\s]+", sublinear_tf=True).fit_transform(u).tocsr()
        self.y, self.n_org, self.gx = np.asarray(y, bool), len(self.orgs), None
        self.key = self.pair = np.arange(len(self.y))


def init(source):
    global D
    o.MIN_DF = 3
    if source == "secbench":
        raw = json.load(open(DATA))
        D = Clusters([text(features(r)) for r in raw], [r["rule_name"] for r in raw], [r["Label"] == "Attack" for r in raw])
    else:
        a = pd.read_parquet(PRIMARY / "data/processed/ait.parquet", columns=["scenario", "rule_desc", "rule_level", "signature", "label_tp"])
        D = Clusters((a.rule_desc.astype(object).fillna("").astype(str) + " level_" + a.rule_level.astype(str) + " " + a.signature.astype(object).fillna("").astype(str)).to_numpy(),
                     a.scenario.to_numpy(), a.label_tp.to_numpy())


def job(args):
    source, seed = args
    v = o.unit_rows(f"half{seed}", D.key)
    if source == "secbench":
        u = o.unit(f"split{seed}", D.orgs)
        side = np.where(u < .4, 0, np.where(u < .7, 1, 2))
    else:  # every 3 / 3 / 2 division of the eight scenarios
        combos = [(f, c) for f in itertools.combinations(range(8), 3) for c in itertools.combinations(sorted(set(range(8)) - set(f)), 3)]
        f, c = combos[seed]
        side = np.array([0 if i in f else 1 if i in c else 2 for i in range(8)])
    side = side[D.org]
    fit, out = side == 0, []
    arms = {"new_cluster": (side == 1, side == 2), "same_cluster": (~fit & (v < .5), ~fit & (v >= .5))}
    for name in o.MODELS:
        lev, g = o.fit_scores(D, name, fit)
        for arm, (cal, test) in arms.items():
            cm, cn, _, _ = o.counts(D, lev, g, cal)
            tm, tn, tc, tt = o.counts(D, lev, g, test)
            for a in (.05, .10):
                for m, k in o.calibrate(cm, cn, a, CAP, rng=np.random.default_rng([seed, 3])).items():
                    out.append(dict(source=source, seed=seed, model=name, arm=arm, alpha=a, method=m, cal_clusters=int((cn > 0).sum()),
                                    **o.risks(tm, tn, tc, tt, k, CAP, a)))
    return out


if __name__ == "__main__":
    res, info = [], {}
    for source, n in (("secbench", SPLITS), ("ait", 560)):
        init(source)
        t = np.bincount(D.org[D.y], minlength=D.n_org)
        t = t[t > 0]
        info[source] = dict(rows=len(D.y), tp=int(t.sum()), clusters=D.n_org, tp_clusters=len(t), largest=float(t.max() / t.sum()),
                            effective=float(t.sum() ** 2 / (t ** 2).sum()), splits=n)
        with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 6, init, (source,)) as p:
            res += [r for part in p.imap_unordered(job, [(source, s) for s in range(n)], chunksize=5) for r in part]
    d = pd.DataFrame(res)
    d["exceed"] = d.inc > d.alpha + o.EPS
    g = d.groupby(["source", "alpha", "model", "arm", "method"])
    s = g[["inc", "org", "cap", "coverage", "exceed", "cal_clusters"]].mean().join(g.inc.quantile([.1, .9]).unstack().rename(columns={.1: "inc_q10", .9: "inc_q90"}))
    (o.OUT / "second.json").write_text(json.dumps(dict(info=info, rows=s.round(5).reset_index().to_dict("records")), indent=1) + "\n")
    print(json.dumps(info))
    print(s.reset_index().query("alpha == .05").round(3).to_string())
