"""Post-hoc, suggested by the scrambled control of configs/linked_protocol.json: the same control on GUIDE. Alert-sharing labels of
the TPs are permuted within organisations (sizes kept) and the grouped same-organisation arm is recomputed over the first splits.
-> results/orgrisk/scramble.json"""
import json
from multiprocessing import Pool

import numpy as np
import pandas as pd

from src import linked as k
from src import orgrisk as o
from src import orgrisk_checks as c

SPLITS, SCRAMBLES = 100, 19
SCR = LIM = None


def init(g):
    global SCR, LIM
    o.MIN_DF, o.THREADS = 20, 1  # src.linked changes both for its own sources
    assert k.P["alpha"] == .05 and o.DELTA == .10  # the GUIDE protocol's levels, reused through src.linked
    c.init(g)
    SCR, LIM = k.scrambles(c.D, SCRAMBLES), k.limits(int(c.D.y.sum()))


def job(seed):
    d, out = c.D, []
    fit = o.unit(f"split{seed}", d.orgs)[d.org] < .4
    pool = ~fit[d.y]
    for name in o.MODELS:
        lev, g = o.fit_scores(d, name, fit)
        for b, key in enumerate([d.key[d.y], *SCR]):
            v = o.unit_rows(f"half{seed}", key)
            out.append(dict(seed=seed, model=name, arm=("single", "true", "scrambled")[min(b, 2)], b=b, exceed=bool(k.exceeds(lev[d.y], pool & (v < .5), pool & (v >= .5), g, LIM))))
    return out


if __name__ == "__main__":
    with Pool(3, init, (c.groups(o.Data()),)) as p:
        t = pd.DataFrame(sum(p.imap_unordered(job, range(SPLITS)), []))
    r = t.groupby(["arm", "b"]).exceed.mean()
    s = r["scrambled"].to_numpy()
    res = dict(splits=SPLITS, scrambles=SCRAMBLES, single=float(r["single"].iloc[0]), true=float(r["true"].iloc[0]), scrambled_mean=float(np.mean(s)), scrambled_min=float(s.min()), scrambled_max=float(s.max()))
    (o.OUT / "scramble.json").write_text(json.dumps(res, indent=1) + "\n")
    print(res)
