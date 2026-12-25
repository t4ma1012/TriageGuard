"""Second implementation of the locked contrasts of src/linked.py. Shares only the stored feature matrix and items; splits, model fit
(LR), thresholds, exceedance, jackknife and permutation p-value are written again. Exit 1 on any mismatch."""
import json
import math
import sys
from hashlib import blake2b
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.stats import binom, t
from sklearn.linear_model import LogisticRegression

W, R = Path("data/interim/linked"), json.load(open("results/linked/results.json"))
bad = 0


def check(name, got, want, tol=1e-9):
    global bad
    ok = abs(got - want) <= tol
    bad += not ok
    print("ok  " if ok else "FAIL", name, got, want)


def h(s):
    return int.from_bytes(blake2b(s.encode(), digest_size=8).digest(), "big")


def draw(tag, key):
    """splitmix64 with Python integers"""
    m, z = 2 ** 64 - 1, (int(key) + int(h(f"{tag}|rows") / 2 ** 64 * 2 ** 63)) & (2 ** 64 - 1)
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & m
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & m
    return (z ^ (z >> 31)) / 2 ** 64


for src in ("cred", "h1"):
    d = pd.read_parquet(W / f"items_{src}.parquet")
    x = sparse.load_npz(W / f"X_{src}.npz").tocsr()
    main = pd.read_parquet(W / f"main_{src}.parquet")
    prim = main[main.kind == "primary"]
    # 1. one fit, all 20 re-splits, from the raw rows (no merging of identical rows)
    seed = 1
    fit = np.array([h(f"split{seed}|{i}") / 2 ** 64 < .4 for i in d.org])
    cols = np.flatnonzero(np.asarray((x[fit] > 0).sum(0)).ravel() >= 10)
    f = LogisticRegression(C=1., solver="liblinear").fit(x[fit][:, cols], d.y[fit]).decision_function
    s = f(x[:, cols])
    gs = np.sort(s[fit])
    grid = np.unique([gs[min(max(math.ceil(q * len(gs) - 1e-6) - 1, 0), len(gs) - 1)] for q in np.r_[np.linspace(0, .1, 200, endpoint=False), np.linspace(.1, 1, 300)]])
    p = d[~fit & d.y].assign(s=s[(~fit & d.y).to_numpy()])
    low = d.groupby("group").key.min()
    for arm, key in (("same_split", p.key), ("same_group", p.group.map(low)), ("new_org", p.org.map(lambda i: h(i) >> 1))):
        hits = 0
        for r in range(20):
            cal = np.array([draw(f"half{seed}-{r}", k) < .5 for k in key])
            c, best = np.sort(p.s[cal]), -np.inf
            for thr in grid:
                if binom.cdf(np.searchsorted(c, thr, side="right"), len(c), .05) > .1:
                    break
                best = thr
            hits += (p.s[~cal] <= best).mean() > .05 + 1e-9
        check(f"{src} fit {seed} {arm} over-budget share", hits / 20, prim[(prim.seed == seed) & (prim.arm == arm) & (prim.model == "lr")].exceed.item(), .0501)
    # 2. contrasts and intervals from the per-fit rows
    def value(q, a, b):
        q = q[q.kind == "primary"]
        assert len(q) == 200 * 9
        return (q.exceed[q.arm == a].sum() - q.exceed[q.arm == b].sum()) / 600
    runs = [main] + [pd.read_parquet(W / f"jack_{src}_{g}.parquet") for g in range(20)]
    for name, a, b in (("link", "same_group", "same_split"), ("org", "new_org", "same_group")):
        v = [value(q, a, b) for q in runs]
        m = sum(v[1:]) / 20
        half = t.ppf(1 - .05 / 8, 19) * math.sqrt(19 / 20 * sum((z - m) ** 2 for z in v[1:]))
        row = next(z for z in R["contrasts"] if (z["source"], z["contrast"], z["model"]) == (src, name, "mean"))
        check(f"{src} {name}", v[0], row["estimate"]), check(f"{src} {name} lower", v[0] - half, row["lo"]), check(f"{src} {name} upper", v[0] + half, row["hi"])
    # 3. permutation p-value
    e = main[main.kind == "scramble"].pivot_table(index="scramble", values="exceed", aggfunc="sum").exceed
    check(f"{src} permutation p", (1 + (e[1:] >= e[0] - 1e-9).sum()) / 200, R["permutation"][src]["p"])
print("mismatches:", bad)
sys.exit(bad > 0)
