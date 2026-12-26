"""Second way to the main numbers of round 7. No code of src/feat4.py, src/feat2.py or scripts/feat2_added.py.
rule     the rarity rule rebuilt from the raw evidence rows, P@10 by explicit averaging over tied orders
models   expert-taught and grade-taught P@10 on development queues: own folds, dense loops, so only averages can agree
added    averages A to D on the confirm part for five and three columns, scikit-learn AUC per organisation, one process per seed
gate     half-width written out by hand from the stored scores"""
import json
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import sparse
from sklearn.metrics import roc_auc_score

from src import orgrisk as o

W = "data/interim/orgrisk/"
RANKS = "/home/t4ma/projects/PPHM/data/raw/guide/GUIDE_Test_Queue_Rankings.csv"
bad = []


def check(name, mine, theirs, tol):
    print(f"{name}: {mine:.4f} {theirs:.4f}", "" if abs(mine - theirs) <= tol else "DIFFERS", flush=True)
    if abs(mine - theirs) > tol:
        bad.append(name)


def dev_ranks():
    r = pd.read_csv(RANKS)
    return r[[o.unit("orgrisk-dev", [g])[0] < .3 for g in r.OrgId]]


def p10(t, draws=200):
    """Queues sorted `draws` times with random numbers breaking ties; t: org, s, hit."""
    rng, out = np.random.default_rng(3), []
    for _, q in t.groupby("org"):
        s, h = q.s.to_numpy(), q.hit.to_numpy()
        out.append(np.mean([h[np.lexsort((rng.random(len(s)), -s))[:10]].mean() for _ in range(draws)]))
    return float(np.mean(out))


def rule():
    r = dev_ranks()
    d = pq.read_table(W + "rows.parquet", columns=["OrgId", "IncidentId", "AlertId", "DetectorId", "MitreTechniques", "test_file"], read_dictionary=["MitreTechniques"]).to_pandas().drop_duplicates(["OrgId", "IncidentId", "AlertId"])
    d["k"] = d.OrgId.astype("int64") * 10 ** 8 + d.IncidentId
    tech = d[["k", "test_file"]].assign(c=d.MitreTechniques.astype(object).fillna("").str.split(";")).explode("c")
    c = pd.concat([d[["k", "test_file"]].assign(c="d" + d.DetectorId.astype(str)), tech[tech.c != ""]])
    old = c[~c.test_file]
    n = d.k[~d.test_file].nunique()
    idf = np.log((n + 1) / (old.drop_duplicates(["k", "c"]).c.value_counts() + 1))
    q = c[c.test_file & (c.k // 10 ** 8).isin(set(r.OrgId))]
    f = q.groupby(["k", "c"]).size().rename("f").reset_index()
    length = f.groupby("k").f.transform("sum") / (len(old) / n)
    f["s"] = f.c.map(idf).fillna(0) * f.f * 3 / (f.f + 2 * (.5 + .5 * length))
    s = f.groupby("k").s.sum().round(9)
    first = set((r.OrgId.astype("int64") * 10 ** 8 + r.IncidentId)[r.QueueRank <= 10])
    t = pd.DataFrame(dict(org=s.index // 10 ** 8, s=s.to_numpy(), hit=s.index.isin(first)))
    return p10(t)


def load(window, test_only):
    inc = pd.read_parquet(W + f"inc_{window}.parquet")
    dev = inc.org.map({g: u < .3 for g, u in zip(inc.org.unique(), o.unit("orgrisk-dev", inc.org.unique()), strict=True)}).to_numpy()
    k = np.array([v.split("=")[0] for v in json.load(open(W + f"vocab_{window}.json"))])
    return inc, dev, sparse.load_npz(W + f"X_{window}.npz").tocsr(), k


def one_model(a):
    who, cols, m = a
    inc, dev, x, k = load("all", True)
    r = dev_ranks()
    key = inc.org.astype("int64") * 10 ** 8 + inc.incident
    first = key.isin((r.OrgId.astype("int64") * 10 ** 8 + r.IncidentId)[r.QueueRank <= 10]).to_numpy()
    queue = (inc.org.isin(r.OrgId) & inc.test_file).to_numpy()
    use = queue if who == "expert10" else dev
    y = first if who == "expert10" else (inc.grade == "TruePositive").to_numpy()
    x = x[:, np.isin(k, list(cols) + (["dt"] if "t" in cols else []))]
    rng = np.random.default_rng(8)
    orgs = np.unique(inc.org[dev])
    part = dict(zip(orgs, rng.permutation(len(orgs)) % 5, strict=True))
    f = inc.org.map(part).fillna(-1).to_numpy()
    s = np.full(len(inc), np.nan)
    for i in range(5):
        tr, te = np.flatnonzero(use & (f != i)), np.flatnonzero(queue & (f == i))
        col = np.asarray((x[tr] > 0).sum(0)).ravel() >= 20
        s[te] = np.round(o.train(m, x[tr][:, col], y[tr], np.ones(len(tr)))(x[te][:, col]), 9)
    return who, cols, m, p10(pd.DataFrame(dict(org=inc.org[queue], s=s[queue], hit=first[queue])), 20)


def seed_job(seed):
    from scripts import recheck_feat2 as r2
    side, train, test = r2.draws(r2.INC, seed, -1)
    y, org = r2.INC.tp.to_numpy(), r2.INC.org.to_numpy()
    out = []
    for name in ("tdcme", "cme"):
        x = sparse.hstack([r2.B[k] for k in list(name) + (["dt"] if "t" in name else [])], format="csr")
        for half in (side, ~side):
            tr = train & half
            col = np.asarray((x[tr] > 0).sum(0)).ravel() >= 20
            for m in ("svm", "lr", "xgb"):
                s = np.round(r2.score(m, x[tr][:, col], y[tr], np.ones(tr.sum()), x[:, col]).astype(float), 9)
                for who, q in (("known", test & half), ("new", test & ~half)):
                    t = pd.DataFrame(dict(org=org[q], y=y[q], s=s[q]))
                    n = t.groupby("org").y.agg(["sum", "size"])
                    keep = n[(n["sum"] >= 5) & (n["size"] - n["sum"] >= 5)]
                    a = np.array([roc_auc_score(g.y, g.s) for _, g in t[t.org.isin(keep.index)].groupby("org")])
                    pairs = (keep["sum"] * (keep["size"] - keep["sum"])).to_numpy(float)
                    k = t.org.isin(keep.index)
                    out.append((name, who, roc_auc_score(t.y, t.s), roc_auc_score(t.y[k], t.s[k]), (a * pairs).sum() / pairs.sum(), a.mean(), keep["sum"].sum(), n["sum"].sum()))
    return out


if __name__ == "__main__":
    what = sys.argv[1]
    stored = json.load(open("results/feat4/dev.json"))
    if what == "rule":
        check("rarity rule P@10", rule(), stored["table"]["rule: rarity dm"]["p10"], .003)
    elif what == "models":
        jobs = [(w, c, m) for w in ("grade", "expert10") for c in ("tdcme", "cme") for m in ("svm", "lr", "xgb")]
        with Pool(3) as p:
            t = pd.DataFrame(p.map(one_model, jobs, chunksize=1), columns=["who", "cols", "m", "p"]).groupby(["who", "cols"]).p.mean()
        for (w, c), v in t.items():
            check(f"{w} {c} P@10, other folds", v, stored["table"][f"{w}: {c}"]["p10"], .025)
    elif what == "added":
        sys.argv = [sys.argv[0], "confirm"]
        from scripts import recheck_feat2 as r2
        r2.start()
        with Pool(3) as p:
            t = pd.DataFrame([(*r, k) for k, x in enumerate(p.map(seed_job, range(5), chunksize=1)) for r in x], columns=["cols", "who", "pooled", "eligible", "pairs", "within", "tp", "all_tp", "seed"])
        share = t[(t.cols == "cme") & (t.who == "new")].groupby("seed")[["tp", "all_tp"]].sum()  # both organisation halves of a seed together
        t = t.groupby(["cols", "who"]).mean()
        a = json.load(open("results/feat2/added.json"))["confirm"]
        for (c, w), v in t.iterrows():
            for m in ("pooled", "eligible", "pairs", "within"):
                check(f"{w} {c} {m}", v[m], a["b_averages"][w][m]["auc"][c], .002)
        check("TPs in eligible organisations", (share.tp / share.all_tp).mean(), a["a_share"]["tp"], 1e-6)
    elif what == "gate":
        d = pd.read_parquet("data/interim/feat4/scores_dev.parquet").query("teacher == 'expert10' and subset in ['tdcme', 'cme']")
        x = d[d["drop"] < 0].pivot_table(index="org", columns="subset", values="p10")
        x = x.tdcme - x.cme
        j = [(lambda g: g.p10[g.subset == "tdcme"].mean() - g.p10[g.subset == "cme"].mean())(d[d["drop"] == i]) for i in range(20)]
        v = 19 / 20 * sum((z - sum(j) / 20) ** 2 for z in j)
        check("half-width on 345 queues", 2.6251 * (x.var() / 345 + v) ** .5, stored["gate"]["expected_half_width"]["expert-taught: five minus three columns"], 2e-4)
        check("half-width without the training part", 2.6251 * (x.var() / 345) ** .5, 0, 1)
        for c, w in (("known", "known"), ("new", "new")):
            f = [pd.read_parquet(f"data/interim/feat2/fits_confirm_{g}.parquet").query(f"shuffled == '' and who == '{w}'") for g in range(-1, 20)]
            z = [t.within[t.subset == "tdcme"].mean() - t.within[t.subset == "cme"].mean() for t in f]
            se = (19 / 20 * sum((q - np.mean(z[1:])) ** 2 for q in z[1:])) ** .5
            a = json.load(open("results/feat2/added.json"))["confirm"]["c_five_minus_three"][c]
            check(f"(c) {c} lower limit", z[0] - 2.093 * se, a["lo"], 1e-4)
    print("beyond tolerance:", len(bad), bad)
    sys.exit(bool(bad))
