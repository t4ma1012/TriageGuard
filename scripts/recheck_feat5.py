"""Second way to the numbers of round 8. No code of src/feat5.py, src/feat4.py or scripts/feat5_gap.py.
gap      Shapley through all 120 orders and the jackknife written out, from the stored runs
models   rarity rebuilt from the raw evidence rows with table joins, then the rule and all four taught arms, fold seeds 0 to 2
gate for the confirm ranks: they are filtered out right after reading, as everywhere"""
import json
import sys
from itertools import permutations
from multiprocessing import Pool

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import sparse

from scripts.recheck_feat4 import bad, check, dev_ranks
from src import orgrisk as o

W = "data/interim/orgrisk/"
COLS = dict(t="AlertTitle", d="DetectorId", c="Category", m="MitreTechniques", e="EntityType")


def gap():
    stored = json.load(open("results/feat5/gap.json"))
    orders = list(permutations("tdcme"))

    def numbers(part, g):
        d = pd.read_parquet(f"data/interim/feat2/fits_{part}_{g}.parquet")
        d = d[(d.shuffled == "") & ~d.subset.str.contains("o")]
        out = {}
        for (who, m), v in ((k, d[d.who == k[0]].groupby("subset")[k[1]].mean().to_dict()) for k in ((w, m) for w in ("new", "known") for m in ("auc", "within"))):
            v[""] = .5
            w = lambda s: v["".join(c for c in "tdcme" if c in s)]  # noqa: B023,E731
            sh = {c: np.mean([w(p[:p.index(c) + 1]) - w(p[:p.index(c)]) for p in orders]) for c in "td"}
            out[who, m] = np.array([sh["t"], sh["d"], sh["t"] + sh["d"], v["tdcme"] - v["cme"]])
        return out
    worst, n = 0, 0
    for part, a in stored.items():
        r = [numbers(part, g) for g in range(-1, 20)]
        for who, b in a.items():
            x = np.array([z[who, "within"] - z[who, "auc"] for z in r])
            se = (19 / 20 * ((x[1:] - x[1:].mean(0)) ** 2).sum(0)) ** .5
            mine = dict(inside=r[0][who, "within"], pooled=r[0][who, "auc"], difference=x[0], lo=x[0] - 2.0930240544 * se, hi=x[0] + 2.0930240544 * se, lo4=x[0] - 2.7585859 * se, hi4=x[0] + 2.7585859 * se)  # t(19) at .975 and .99375
            for i, item in enumerate(b.values()):
                for k, v in mine.items():
                    worst, n = max(worst, abs(v[i] - item[k])), n + 1
    check(f"gap: largest of {n} differences", worst, 0, 1e-5)


def raw():
    """Table org, k (incident), c (column), v (value), f (count) for development incidents, and their grade-free list."""
    inc = pd.read_parquet(W + "inc_all.parquet", columns=["org", "incident", "test_file"])
    orgs = inc.org.unique()
    inc["row"] = np.arange(len(inc))
    inc = inc[inc.org.isin(orgs[o.unit("orgrisk-dev", orgs) < .3])]
    inc["k"] = inc.org.astype("int64") * 10 ** 8 + inc.incident
    names = list(COLS.values())
    d = pq.read_table(W + "rows.parquet", columns=["OrgId", "IncidentId", "AlertId", *names], read_dictionary=["Category", "MitreTechniques", "EntityType"], filters=[("OrgId", "in", inc.org.unique().tolist())]).to_pandas()
    d["k"] = d.OrgId.astype("int64") * 10 ** 8 + d.IncidentId
    d = d[d.k.isin(inc.k)]
    a = d.drop_duplicates(["k", "AlertId"])
    tech = a[["k"]].assign(v=a.MitreTechniques.astype(object).fillna("").str.split(";")).explode("v")
    parts = [a[["k"]].assign(c=c, v=a[COLS[c]].astype(str)) for c in "tdc"] + [tech[tech.v != ""].assign(c="m"), d.loc[d.EntityType.notna(), ["k"]].assign(c="e", v=d.EntityType.astype(str))]
    f = pd.concat([p.groupby(["c", "k", "v"], observed=True).size().rename("f").reset_index() for p in parts], ignore_index=True)
    f["v"] = pd.factorize(f.c + f.v)[0]
    return inc, f.merge(inc[["k", "org", "test_file"]], on="k")


def rarity(inc, f, qorgs, fold, k):
    """For every queue incident: score per column and of the rule, both references, when fold k is scored."""
    old, q = f[~f.test_file], f[f.test_file & f.org.isin(qorgs)]
    ref = old[old.org.map(fold) != k]
    n_org = inc[~inc.test_file].groupby("org").size()
    base = n_org[n_org.index.map(fold) != k].sum()
    q = q.merge(ref.groupby("v").size().rename("n"), on="v", how="left").merge(old.groupby(["org", "v"]).size().rename("mine"), on=["org", "v"], how="left").fillna({"n": 0, "mine": 0})
    inside = (q.org.map(fold) != k).to_numpy()
    own_n = q.org.map(n_org).fillna(0).to_numpy()
    size, own_size = ref.groupby("c").f.sum(), old.groupby(["c", "org"]).f.sum()
    out = {}
    for info in ("others", "own"):
        s = np.where(inside, -1, 0) if info == "others" else np.where(inside, 0, 1)
        n = base + s * own_n
        q["idf"] = np.log((n + 1) / (q.n + s * q.mine + 1))
        for name in ("t", "d", "c", "m", "e", "dm"):
            z = q[q.c.isin(list(name))]
            i = z.index.to_numpy()
            total = sum(size[c] + s[i] * z.org.map(own_size[c]).fillna(0).to_numpy() for c in name)
            length = z.groupby("k").f.transform("sum") / (total / n[i])
            out[info, name] = (z.idf * z.f * 3 / (z.f + 2 * (.5 + .5 * length))).groupby(z.k).sum().round(9)
    return pd.DataFrame(out)


def expected(t):
    """P@10 per queue: places inside a tie are shared."""
    out = []
    for _, q in t.groupby("org"):
        g = q.groupby("s").hit.agg(["sum", "size"]).iloc[::-1]
        room = np.minimum(g["size"], (10 - g["size"].cumsum().shift(fill_value=0)).clip(lower=0))
        out.append((g["sum"] * room / g["size"]).sum() / 10)
    return float(np.mean(out))


def fits(a):
    seed, model = a
    t, x, r, fold = G
    s = {}
    for k in range(5):
        f = t.org.map(fold[seed]).to_numpy()
        tr, te = np.flatnonzero(f != k), np.flatnonzero(f == k)
        col = np.asarray((x[tr] > 0).sum(0)).ravel() >= 20
        for info in ("others", "own"):
            z = r[seed, k][info][list("tdcme")].to_numpy()
            z = sparse.csr_matrix(z / z[tr].std(0))
            for arm, m in ((f"five + rarity ({info})", sparse.hstack([x[:, col], z], format="csr")), (f"rarity only ({info})", z)):
                s.setdefault(arm, np.zeros(len(t)))[te] = np.round(o.train(model, m[tr], t.hit.to_numpy()[tr], np.ones(len(tr)))(m[te]), 9)
    return [(arm, expected(t.assign(s=v))) for arm, v in s.items()]


if __name__ == "__main__":
    if sys.argv[1] == "gap":
        gap()
    else:
        ranks, stored = dev_ranks(), json.load(open("results/feat5/rarity.json"))["arms"]
        inc, f = raw()
        fold = [{g: int(o.unit(f"feat4-fold{s}", [g])[0] * 5) for g in inc.org.unique()} for s in range(3)]
        t = inc[inc.test_file & inc.org.isin(ranks.OrgId)].reset_index(drop=True)
        t["hit"] = t.k.isin((ranks.OrgId.astype("int64") * 10 ** 8 + ranks.IncidentId)[ranks.QueueRank <= 10])
        assert t.hit.sum() == 1540
        r = {(s, k): rarity(inc, f, set(ranks.OrgId), fold[s], k).reindex(t.k).fillna(0) for s in range(3) for k in range(5)}
        for info in ("others", "own"):
            p = []
            for s in range(3):
                y = np.select([(t.org.map(fold[s]) == k).to_numpy() for k in range(5)], [r[s, k][info, "dm"].to_numpy() for k in range(5)])
                p.append(expected(t.assign(s=y)))
            check(f"rule, {info}", np.mean(p), stored[f"rule dm ({info})"]["p10"], 1e-6)
        G = t, sparse.load_npz(W + "X_all.npz").tocsr()[t.row.to_numpy()], r, fold
        del f, inc
        with Pool(3) as p:
            m = pd.DataFrame([z for y in p.imap_unordered(fits, [(s, m) for m in ("xgb", "lr", "svm") for s in range(3)]) for z in y], columns=["arm", "p"]).groupby("arm").p.mean()
        for arm, v in m.items():
            check(arm, v, stored[arm]["p10"], .01)
    print("beyond tolerance:", len(bad), bad)
    sys.exit(bool(bad))
