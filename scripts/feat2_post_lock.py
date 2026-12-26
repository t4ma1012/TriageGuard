"""Added after the lock, prompted by a review: how many incidents the crossover of src/feat2.py scores, and what changes when organisations
without any earlier alert get the bin of their own that the protocol promises for `past_alerts` (the locked run left them in the lowest decile).
-> results/feat2/post_lock.json"""
import json
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy import sparse

from src import feat2 as f
from src import orgrisk as o
from src.feat import M, SEEDS, auc, encode

bins = json.loads((f.OUT / "own_bins.json").read_text())


def job(a):
    s, seed = a
    return [(s, r["who"], r["auc"]) for r in f.job((-1, seed, s, "fits")) if not r["shuffled"]]


if __name__ == "__main__":
    d = f.D = f.Part("confirm")
    title = np.load(f.OLD / "col_own_title_share.npz")["v"][d.rows]
    none = title == len(bins["title_share"]["edges"]) + 1  # first of its two extra bins: no past at all
    i, v, k = d.column("own_past_alerts")
    v = np.where(none[i], k, v)
    out = dict(no_past_incidents=int(none.sum()), no_past_share=float(none.mean()), sizes=[], past_alerts={}, sets={})
    acc = {"known": [], "new": []}
    for seed in range(SEEDS):
        side, train, test = f.split(d, seed, -1)
        for h in (side, ~side):
            s = encode(i, v, k + 1, d.n, d.y, train & h, M)[0]
            for who, q in (("known", test & h), ("new", test & ~h)):
                acc[who].append(auc(s[q], d.y[q]))
        if seed < 5:
            out["sizes"].append(dict(seed=seed, scored=int(test.sum()), tp=int(d.y[test].sum()), orgs=len(np.unique(d.org[test])), train=[int((train & h).sum()) for h in (side, ~side)]))
    out["past_alerts"] = {w: float(np.mean(x)) for w, x in acc.items()}
    extra = sparse.csr_matrix(none[:, None].astype(np.float32))
    d.b["o"] = sparse.hstack([d.b["o"], extra], format="csr")
    d.h["o"] = d.h["o"] + extra @ np.random.default_rng(5).random((1, 2))
    with Pool(3) as p:
        r = pd.DataFrame([x for y in p.imap_unordered(job, [(s, k) for s in f.EXTRA for k in range(5)]) for x in y], columns=["set", "who", "auc"])
    out["sets"] = {s: g.groupby("who").auc.mean().to_dict() for s, g in r.groupby("set")}
    (f.OUT / "post_lock.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
