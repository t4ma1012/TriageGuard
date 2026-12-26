"""Do the numbers of src/feat3.py depend on two choices of the design? Point estimates, nothing deleted -> results/feat3/checks_PART.json

day      only test incidents that start more than a day after the 50th incident: grades need time, and close incidents may be repeats
smaller  organisations with more than 20 instead of 50 incidents, k up to 20: the main set leans towards large organisations
ceiling  no model: each organisation scored by the TP rate of its own test incidents, the most that a rate per organisation can give
"""
import json
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

from src import feat3 as f


def init(part, variant):
    f.D = d = f.Newcomers(part, 20 if variant == "smaller" else f.KMAX)
    if variant == "smaller":
        f.KS = (5, 10, 20)
    if variant == "day":
        i = np.flatnonzero(f.first_and_later(d.org, d.t0, d.key, d.group, f.KMAX)[1])
        at = np.unique(d.org[i].astype("int64") * d.n + d.subset(f.ALL)[1][i], return_inverse=True)[1]
        late = d.t0[i] > d.t0[d.first[np.searchsorted(d.tested, d.org[i]), -1]] + 86400
        d.pos, d.neg = np.bincount(at, d.y[i] & late, len(d.pos)), np.bincount(at, ~d.y[i] & late, len(d.neg))


def ceiling(d):
    p, n = np.bincount(d.at, d.pos), np.bincount(d.at, d.neg)
    out = []
    for seed in range(5):
        for direction in (0, 1):
            g = f.setup(d, seed, direction, -1)[1]
            out.append(f.areas((p / (p + n))[g], p[g].astype(int), n[g].astype(int), np.arange(len(g)))["auc"])
    return float(np.mean(out))


if __name__ == "__main__":
    part, out = sys.argv[1], dict(lock=f.fingerprint())
    for variant in ("day", "smaller"):
        with Pool(3, init, (part, variant)) as p:
            t = pd.DataFrame([r for x in p.imap_unordered(f.job, [(-1, s, c) for s in range(5) for c in (f.ALL, "")]) for r in x])
        init(part, variant)
        t = t.assign(arm=t.arm.where(t.model != "", "rule_" + t.arm)).groupby(["arm", "k"])[["auc", "within"]].mean()
        out[variant] = dict(test_incidents=int(f.D.pos.sum() + f.D.neg.sum()), test_tp=int(f.D.pos.sum()), organisations=len(np.unique(f.D.at[f.D.pos + f.D.neg > 0])),
                            rows=t.reset_index().to_dict("records"))
        print(variant, {k: v for k, v in out[variant].items() if k != "rows"}, t.unstack().round(3).to_string(), sep="\n")
    out["ceiling"] = ceiling(f.Newcomers(part))
    print("ceiling", out["ceiling"])
    (f.OUT / f"checks_{part}.json").write_text(json.dumps(out, indent=1) + "\n")
