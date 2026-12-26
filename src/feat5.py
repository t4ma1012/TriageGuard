"""Does it help models taught by expert ranks to know how rare the codes of an incident are? Design: configs/feat5_rarity_design.json.
Development queues only; everything but the five rarity numbers comes from src/feat4.py.

run      all fits, about an hour on three processes -> data/interim/feat5/{check,scores,rule}.parquet
report   -> results/feat5/rarity.json
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
from scipy import sparse

from src import feat4 as f
from src import orgrisk as o
from src.feat4_report import mean_ci

WORK, OUT = Path("data/interim/feat5"), Path("results/feat5")
INFO = ("others", "own")
P = ["p5", "p10", "p20", "tenth"]
D = None


def load():
    d = f.Queues("dev", "all")
    inc = pd.read_parquet(o.WORK / "inc_all.parquet", columns=["org", "test_file"])
    u = np.unique(inc.org)
    inc = inc[f.is_dev(u)[np.searchsorted(u, inc.org)]]  # the rows of d
    assert (inc.org.to_numpy() == d.org).all()
    d.orgs, d.code = np.unique(d.org, return_inverse=True)
    d.counts = count(d.b, d.code, ~inc.test_file.to_numpy(), len(d.orgs))
    return d


def count(b, code, old, n):
    """Per organisation, over its GUIDE_Train incidents: how many, how many hold each value, total size per column."""
    i = np.flatnonzero(old)
    m = sparse.csr_matrix((np.ones(len(i)), (code[i], np.arange(len(i)))), (n, len(i)))
    return SimpleNamespace(n=np.bincount(code[i], minlength=n), has={k: (m @ (b[k][i] > 0).astype(float)).tocsr() for k in f.ALL},
                           size={k: m @ np.asarray(b[k][i].expm1().sum(1)).ravel() for k in f.ALL})


def rarity(b, code, counts, train, rows, info, sets):
    """src.feat4.bm25 for `rows` and every column set, with frequencies from the organisations `train` (mask) without the incident's own
    organisation (others) or with it (own). A value that the reference lacks has count 0, so it counts as rarest."""
    total = {k: train.astype(float) @ counts.has[k] for k in f.ALL}
    out = np.zeros((len(rows), len(sets)))
    for g in np.unique(code[rows]):
        sign = int(info == "own") - int(train[g])  # adds the own organisation if it is missing, takes it out if it must not count
        at = code[rows] == g
        n = counts.n[train].sum() + sign * counts.n[g]
        ref = SimpleNamespace(b={k: b[k][rows[at]] for k in f.ALL}, idf={k: np.log((n + 1) / (total[k] + sign * counts.has[k][g].toarray().ravel() + 1)) for k in f.ALL},
                              length={k: (counts.size[k][train].sum() + sign * counts.size[k][g]) / n for k in f.ALL})
        out[at] = np.column_stack([f.bm25(ref, s) for s in sets])
    return out


def fit_score(d, model, train, test, r, columns=True):
    """Scores of the rows `test`; r: rarity numbers of all rows or None. Equal training rows are fitted once with their count as weight."""
    x, code = d.subset(f.ALL)
    key = code[train] if r is None else code[train].astype("int64") * len(d.orgs) + d.code[train]  # rarity differs between organisations
    g = pd.DataFrame(dict(key=key, y=d.rank[train] <= 10, row=train)).groupby(["key", "y"]).row.agg(["first", "size"]).reset_index()
    col = np.flatnonzero((x > 0).T @ np.bincount(code[train], minlength=x.shape[0]) >= o.MIN_DF)
    sd = None if r is None else r[train].std(0)

    def matrix(rows):
        return sparse.hstack(([x[code[rows]][:, col]] if columns else []) + ([sparse.csr_matrix(r[rows] / sd)] if r is not None else []), format="csr")
    return np.round(o.train(model, matrix(g["first"].to_numpy()), g.y.to_numpy(), g["size"].to_numpy(float))(matrix(test)), 9)


def job(a):
    info, seed, drop = a
    d, out, rule = D, [], []
    part = f.fold(d.orgs, seed)
    kept = (o.unit("orgrisk-jack", d.orgs) * f.GROUPS).astype(int) != drop
    rows = np.flatnonzero(d.queue)
    for k in range(f.FOLDS):
        orgs = kept & (part != k)
        train, test = rows[orgs[d.code[rows]]], rows[part[d.code[rows]] == k]
        r = None
        use = np.zeros(d.n, bool)
        use[test] = True
        if info != "none":
            both = np.r_[train, test]
            z = rarity(d.b, d.code, d.counts, orgs, both, info, [*f.ALL, "dm"])
            r = np.zeros((d.n, 5))
            r[both] = z[:, :5]
            s = np.zeros(d.n)
            s[both] = z[:, 5]
            rule += [dict(info=info, seed=seed, drop=drop, **q) for q in f.per_queue(d, s, use)]
        for model in o.MODELS:
            for arm, columns in (("five", True),) if r is None else (("five + rarity", True), ("rarity only", False)):
                s = np.zeros(d.n)
                s[test] = fit_score(d, model, train, test, r, columns)
                out += [dict(arm=arm, info=info, model=model, seed=seed, drop=drop, **q) for q in f.per_queue(d, s, use)]
    return out, rule


def init():
    global D
    D = load()


def stored():
    d = pd.read_parquet(f.WORK / "scores_dev.parquet")
    return d[(d.teacher == "expert10") & (d.subset == f.ALL)]


def run():
    WORK.mkdir(exist_ok=True)
    with Pool(3, init) as p:
        c = pd.DataFrame(p.apply(job, (("none", 0, -1),))[0]).set_index(["model", "org"]).p10
        old = stored().query("seed == 0 and drop == -1").set_index(["model", "org"]).p10
        assert len(c) == len(old) == 3 * 154 and set(c.index) == set(old.index)
        gap = float((c - old).abs().max())
        print("without rarity, largest difference from the stored run:", gap, len(c), flush=True)
        assert gap <= 1e-9
        c.reset_index().to_parquet(WORK / "check.parquet")
        rows, rule = [], []
        for k, (x, y) in enumerate(p.imap_unordered(job, [(i, s, -1) for i in INFO for s in range(3)] + [(i, 0, g) for i in INFO for g in range(f.GROUPS)])):
            rows, rule = rows + x, rule + y
            print(k, end=" ", flush=True)
    pd.DataFrame(rows).to_parquet(WORK / "scores.parquet")
    pd.DataFrame(rule).to_parquet(WORK / "rule.parquet")


def report():
    s = pd.concat([pd.read_parquet(WORK / "scores.parquet"), stored().assign(arm="five", info="none")])
    s["arm"] = s.arm + s["info"].map(dict(none="", others=" (others)", own=" (own)"))
    full, cut = s[s["drop"] < 0], s[s["drop"] >= 0]
    assert (full.groupby("arm").size() == 154 * 9).all() and (cut.groupby("arm").size() == 154 * 60).all() and full.arm.nunique() == 5
    q, jack = full.groupby(["arm", "org"])[P].mean(), cut.groupby(["arm", "drop"]).p10.mean()
    rule = pd.read_parquet(WORK / "rule.parquet").query("drop == -1").groupby("info")[P].mean()
    out = dict(queues=154, arms=q.groupby("arm").mean().T.to_dict() | {f"rule dm ({i})": rule.loc[i].to_dict() for i in INFO},
               by_model=full.groupby(["arm", "model"]).p10.mean().unstack().T.to_dict(), differences={})
    for a, b in [(f"{x} ({i})", "five") for x in ("five + rarity", "rarity only") for i in INFO] + [("five + rarity (own)", "five + rarity (others)")]:
        x, j = q.p10[a] - q.p10[b], jack[a] - jack[b]
        v = float((f.GROUPS - 1) / f.GROUPS * ((j - j.mean()) ** 2).sum())
        r, wide = mean_ci(x, v), mean_ci(x, v, 5)
        out["differences"][f"{a} minus {b}"] = r | dict(lo5=wide["lo"], hi5=wide["hi"], queues_up=float((x > 1e-9).mean()), queues_down=float((x < -1e-9).mean()))
    OUT.mkdir(exist_ok=True)
    (OUT / "rarity.json").write_text(json.dumps(out, indent=1) + "\n")
    print(pd.DataFrame(out["arms"]).T.round(3), pd.DataFrame(out["by_model"]).T.round(3), pd.DataFrame(out["differences"]).T.round(3).to_string(), sep="\n")


if __name__ == "__main__":
    dict(run=run, report=report)[sys.argv[1]]()
