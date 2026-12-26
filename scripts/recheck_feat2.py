"""Second implementation of the numbers of src/feat2*.py, from the raw rows of GUIDE. Shares only the hash draws with the first one.
Usage: recheck_feat2.py PART STAGE..., stages: fits (every subset, seed and model), group G (the same with
organisation group G deleted), later, base (its two controls), rest, more (inside organisations, shuffles, own-history features
together, signs of the values, the three incidents, all other intervals), post (the check added after the lock; confirm only), labs. All stages of one part give every number the paper takes from them.
Exit 1 on any mismatch."""
import json
import math
import re
import sys
from collections import Counter
from hashlib import blake2b
from itertools import permutations
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import xgboost as xgb
from scipy import sparse
from scipy.stats import t as student
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.svm import LinearSVC

PART = sys.argv[1]
OLD, NEW, ORG = Path("data/interim/feat"), Path("data/interim/feat2"), Path("data/interim/orgrisk")
COLS = {"t": "AlertTitle", "d": "DetectorId", "c": "Category", "m": "MitreTechniques", "e": "EntityType"}
bad = n_checks = 0
worst = {}


def check(kind, name, got, want, tol):
    global bad, n_checks
    n_checks += 1
    gap = abs(float(got) - float(want))
    worst[kind] = max(worst.get(kind, 0), gap)
    if not gap <= tol:
        bad += 1
        print("FAIL", kind, name, round(float(got), 6), round(float(want), 6))


def h(s):
    return int.from_bytes(blake2b(s.encode(), digest_size=8).digest(), "big")


def org_draw(tag, codes):
    return codes.map({c: h(f"{tag}|{c}") / 2 ** 64 for c in codes.unique()}).to_numpy()


def key_draw(tag, key):
    z = key.astype("uint64") + np.uint64(int(h(f"{tag}|rows") / 2 ** 64 * 2 ** 63))
    z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
    z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    return (z ^ (z >> np.uint64(31))) / 2 ** 64


def incidents():
    """Graded incidents of this part with their first alert time, from the raw rows; the order is by organisation and incident."""
    r = pq.read_table(OLD / "wide.parquet", columns=["OrgId", "IncidentId", "AlertId", "Timestamp", "IncidentGrade", *COLS.values()],
                      read_dictionary=["Timestamp", "IncidentGrade", "Category", "MitreTechniques", "EntityType"]).to_pandas()
    r["key"] = r.OrgId.astype("int64") * 10 ** 8 + r.IncidentId
    clock = (pd.to_datetime(r.Timestamp.cat.categories, utc=True, format="ISO8601") - pd.Timestamp("2020-01-01", tz="utc")) // pd.Timedelta("1s")
    r["s"] = clock.to_numpy()[r.pop("Timestamp").cat.codes.to_numpy()]
    g = r.groupby("key", sort=True)
    inc = pd.DataFrame(dict(t0=g.s.min(), org=g.OrgId.first()))
    grade = r.dropna(subset=["IncidentGrade"]).drop_duplicates("key").set_index("key").IncidentGrade.astype(str)
    inc = inc.join(grade[grade != ""], how="inner")
    inc["o"] = inc.org.rank(method="dense").astype(int) - 1  # code among all graded organisations
    inc["dev"] = org_draw("orgrisk-dev", inc.org) < .3
    return r, inc


def prepare():
    r, whole = incidents()
    inc = whole[whole.dev == (PART == "dev")].copy()
    inc["tp"], inc["group"] = inc.IncidentGrade == "TruePositive", np.load(OLD / f"group_{PART}.npy")
    inc["jack"] = (org_draw("orgrisk-jack", inc.org) * 20).astype(int)
    r = r[r.key.isin(inc.index)]
    r = r[r.s - r.key.map(inc.t0) <= 3600]
    r["i"] = inc.index.get_indexer(r.key)
    a = r.drop_duplicates(["i", "AlertId"])
    n = len(inc)

    def counts(i, v):
        """incidents x values, log(1 + times seen)"""
        c = pd.DataFrame(dict(i=np.asarray(i), v=np.asarray(v))).dropna()
        c = c[c.v != ""].groupby(["i", "v"], observed=True).size().reset_index(name="k")
        names = np.sort(c.v.unique())
        return sparse.csr_matrix((np.log1p(c.k.to_numpy(np.float32)), (c.i, np.searchsorted(names, c.v))), (n, len(names)), dtype=np.float32), names
    te = a[["i", "MitreTechniques"]].astype({"MitreTechniques": object}).dropna()
    te = te.assign(v=te.MitreTechniques.str.split(";")).explode("v")
    m = {"t": counts(a.i, a.AlertTitle), "d": counts(a.i, a.DetectorId), "c": counts(a.i, a.Category.astype(object)), "m": counts(te.i, te.v), "e": counts(r.i, r.EntityType.astype(object)),
         "dt": counts(a.i, a.DetectorId.astype("int64") * 10 ** 7 + a.AlertTitle)}
    return inc, {k: v[0] for k, v in m.items()}, {k: v[1] for k, v in m.items()}


def draws(inc, seed, drop):
    side = org_draw(f"feat-org{seed}", inc.o) < .5
    if drop == "later":
        cut = inc.t0.median()
        train, test = (inc.t0 + 3600 < cut).to_numpy(), (inc.t0 >= cut).to_numpy()
    else:
        half, keep = key_draw(f"feat-half{seed}", inc.group.to_numpy()) < .5, (inc.jack != drop).to_numpy()
        train, test = half & keep, ~half & keep
    return side, train, test & inc.org.isin(inc.org[train]).to_numpy()


def score(model, x, y, w, z):
    if model == "xgb":
        return xgb.XGBClassifier(n_estimators=300, max_depth=8, learning_rate=.1, tree_method="hist", n_jobs=1, random_state=0).fit(x, y, sample_weight=w).predict(z, output_margin=True)
    f = LinearSVC(C=.1) if model == "svm" else LogisticRegression(C=1., solver="liblinear")
    return f.fit(x, y, sample_weight=w).decision_function(z)


def start():
    global INC, B, NAMES
    INC, B, NAMES = prepare()


def one(a):
    drop, seed, s = a
    side, train, test = draws(INC, seed, drop)
    x = sparse.hstack([B[k] for k in s] + ([B["dt"]] if {"t", "d"} <= set(s) else []), format="csr")
    y, out = INC.tp.to_numpy(), []
    truth = y
    if drop == "base":  # another shuffle than the first implementation's, so only averages can agree
        y = INC.assign(z=y).groupby([INC.org, train]).z.transform(lambda v: np.random.default_rng([seed, len(v)]).permutation(v.to_numpy())).to_numpy()
    bits = np.random.default_rng(99).random((x.shape[1], 3))  # identical rows are fitted once with their count
    _, first, code = np.unique(np.round(x @ bits, 8), axis=0, return_index=True, return_inverse=True)
    code = code.ravel()
    for direction, hf in enumerate((side, ~side)):
        tr = train & hf
        col = np.asarray((x[tr] > 0).sum(0)).ravel() >= 20
        g = Counter(zip(code[tr].tolist(), y[tr].tolist(), strict=True))
        k = sorted(g)
        for model in ("svm", "lr", "xgb"):
            z = np.round(score(model, x[first[[c for c, _ in k]]][:, col], np.array([v for _, v in k]), np.array([g[c] for c in k], float), x[first][:, col]).astype(float), 9)[code]
            out += [dict(drop=drop, seed=seed, subset=s, direction=direction, model=model, who=w, mine=roc_auc_score(truth[q], z[q])) for w, q in (("known", test & hf), ("new", test & ~hf))]
    return out


def inside(y, z, org):
    """Mean over organisations with five of each class of the rank-sum AUC."""
    t = pd.DataFrame(dict(org=org, y=y, r=pd.Series(z).groupby(org).rank().to_numpy()))
    g = t.groupby("org").y.agg(["sum", "size"])
    p, n = g["sum"], g["size"] - g["sum"]
    a = (t[t.y].groupby("org").r.sum().reindex(g.index).fillna(0) - p * (p + 1) / 2) / (p * n).where((p >= 5) & (n >= 5))
    return a.mean()


def full(a):
    """All models on one input: AUCs, and for the five columns also shuffles, signs of the values and the incidents of Table 'cases'."""
    seed, s = a
    side, train, test = draws(INC, seed, -1)
    y, org = INC.tp.to_numpy(), INC.org.to_numpy()
    parts = {k: OWN_BINS if k == "o" else B[k] for k in [*s, *(["dt"] if {"t", "d"} <= set(s) else [])]}
    x, block = sparse.hstack(list(parts.values()), format="csr"), np.repeat(list(parts), [m.shape[1] for m in parts.values()])
    out, signs, story = [], [], {}
    rng = np.random.default_rng([7, seed])
    for direction, hf in enumerate((side, ~side)):
        tr, new = np.flatnonzero(train & hf), np.flatnonzero(test & ~hf)
        col = np.flatnonzero(np.asarray((x[tr] > 0).sum(0)).ravel() >= 20)
        bits = x @ np.random.default_rng(98).random((x.shape[1], 3))
        _, first, code = np.unique(np.round(bits, 8), axis=0, return_index=True, return_inverse=True)
        code = code.ravel()
        g = Counter(zip(code[tr].tolist(), y[tr].tolist(), strict=True))
        k = sorted(g)
        X, Y, W = x[first[[c for c, _ in k]]][:, col], np.array([v for _, v in k]), np.array([g[c] for c in k], float)
        for model in ("svm", "lr", "xgb"):
            f = {"svm": LinearSVC(C=.1), "lr": LogisticRegression(C=1., solver="liblinear"), "xgb": xgb.XGBClassifier(n_estimators=300, max_depth=8, learning_rate=.1, tree_method="hist", n_jobs=1, random_state=0)}[model].fit(X, Y, sample_weight=W)
            raw = (lambda m, f=f, model=model: np.round((f.predict(m, output_margin=True) if model == "xgb" else f.decision_function(m)).astype(float), 9))
            z = raw(x[first][:, col])[code]
            for who, q in (("known", np.flatnonzero(test & hf)), ("new", new)):
                key = dict(seed=seed, subset=s, direction=direction, model=model, who=who)
                out.append(dict(key, shuffled="", auc=roc_auc_score(y[q], z[q]), within=inside(y[q], z[q], org[q])))
                if s == "tdcme":
                    for c in ("t", "d", "c", "m", "e", "td"):
                        other = rng.permutation(q)
                        move = np.isin(block, [*c, *(["dt"] if {*c} & {"t", "d"} else [])])
                        keep = sparse.diags_array((~move).astype(np.float32))
                        out.append(dict(key, shuffled=c, auc=roc_auc_score(y[q], raw((x[q] @ keep + x[other] @ sparse.diags_array(move.astype(np.float32))).tocsr()[:, col])), within=np.nan))
            if s != "tdcme":
                continue
            label = np.concatenate([[f"{b}={v}" for v in NAMES[b]] for b in parts])[col]
            readable = np.flatnonzero(np.isin(block[col], ["c", "m", "e"]))
            if model != "xgb":
                effect = dict(zip(label[readable], f.coef_.ravel()[readable], strict=True))
            else:
                u, at, n = np.unique(code[new], return_index=True, return_counts=True)
                h, tot, cnt = np.zeros((2, len(col))), np.zeros(len(col)), np.zeros(len(col))
                for part in np.array_split(np.arange(len(u)), max(len(u) // 1500, 1)):
                    m = x[new[at[part]]][:, col]
                    c, on, w = f.get_booster().predict(xgb.DMatrix(m), pred_contribs=True)[:, :-1], (m > 0).toarray(), n[part][:, None]
                    h[0] += (c * on * w).sum(0)
                    tot += (c * w).sum(0)
                    cnt += (on * w).sum(0)
                ok = [j for j in readable if 0 < cnt[j] < len(new)]
                effect = {label[j]: h[0, j] / cnt[j] - (tot[j] - h[0, j]) / (len(new) - cnt[j]) for j in ok}
            signs += [dict(value=v, model=model, seed=seed, direction=direction, sign=float(np.sign(e))) for v, e in effect.items()]
            if seed == 0:
                story[direction, model] = f, col, z
    if seed == 0 and s == "tdcme":
        q = np.flatnonzero(test & ~side)
        new = pd.Series(story[0, "xgb"][2][q], q)
        pick = [new[y[q]].idxmax(), new[~y[q]].idxmax(), new[y[q]].idxmin()]
        story = [dict(case=j, who=who, model=model, rank=(new.rank() if d == 0 else pd.Series(story[d, "xgb"][2][q], q).rank())[i] / len(q), score=story[d, model][2][i],
                      parts=pd.Series(story[d, model][0].get_booster().predict(xgb.DMatrix(x[[i]][:, story[d, model][1]]), pred_contribs=True)[0, :-1] if model == "xgb" else x[[i]].toarray().ravel()[story[d, model][1]] * story[d, model][0].coef_.ravel()).groupby(block[story[d, model][1]]).sum().to_dict())
                 for j, i in enumerate(pick) for d, who in ((0, "new"), (1, "known")) for model in ("svm", "lr", "xgb")]
    return out, signs, story if isinstance(story, list) else []


def more():
    global OWN_BINS
    R = results()
    start()
    whole = pd.read_parquet(ORG / "inc_1h.parquet", columns=["org", "incident"])
    at = pd.Index(whole.org.astype("int64") * 10 ** 8 + whole.incident).get_indexer(INC.index)
    OWN_BINS = sparse.hstack([sparse.csr_matrix(pd.get_dummies(np.load(OLD / f"col_own_{n}.npz")["v"][at]).to_numpy(np.float32)) for n in json.load(open("results/feat2/own_bins.json"))], format="csr")
    subsets = ["".join(c for k, c in enumerate("tdcme") if b >> k & 1) for b in range(1, 32)]
    with Pool(3) as p:
        got = p.map(full, [(k, s) for s in ("tdcmeo", "tdcme", "o", *sorted(subsets[:-1], key=len, reverse=True)) for k in range(R["seeds"])], chunksize=1)
    mine = pd.DataFrame([r for g in got for r in g[0]])
    d = {g: pd.read_parquet(NEW / f"fits_{PART}_{g}.parquet") for g in range(-1, 20)}

    def every(t):
        out, order = {}, "tdcme"
        for scope, ms in (("mean", ("svm", "lr", "xgb")), ("svm", ("svm",)), ("lr", ("lr",)), ("xgb", ("xgb",))):
            m = t[t.model.isin(ms)]
            for w in ("known", "new"):
                p = m[(m.who == w) & (m.shuffled == "")].groupby("subset")[["auc", "within"]].mean()
                h = m[(m.who == w) & (m.shuffled != "")].groupby("shuffled").auc.mean()
                v = p.auc
                out |= {(scope, w, "auc", k): a for k, a in v.items()} | {(scope, w, "within_auc", k): a for k, a in p.within.items()}
                out |= {(scope, w, "shapley", c): a for c, a in by_orders(v).items()} | {(scope, w, "within", c): a for c, a in by_orders(p.within).items()}
                pair = Counter()
                for o in permutations(("td", "c", "m", "e")):  # the pair joins as one
                    for k in range(4):
                        have = ["".join(c for c in order if c in "".join(o[:n])) for n in (k, k + 1)]
                        pair[o[k]] += (v[have[1]] - (v[have[0]] if have[0] else .5)) / 24
                out |= {(scope, w, "grouped", c): a for c, a in pair.items()}
                for c in ("t", "d", "c", "m", "e", "td"):
                    out[scope, w, "left_out", c], out[scope, w, "shuffled", c] = v[order] - v["".join(k for k in order if k not in c)], v[order] - h[c]
                out[scope, w, "own_added", "o"] = v["tdcmeo"] - v[order]
        return pd.Series(out)
    first, again = every(d[-1]), every(mine)
    jack = pd.DataFrame({g: every(d[g]) for g in range(20)})
    half = student.ppf(.975, 19) * np.sqrt(.95 * ((jack.sub(jack.mean(axis=1), axis=0)) ** 2).sum(axis=1))
    for q in R["quantities"]:
        k = q["scope"], q["who"], q["quantity"], q["item"]
        if k in first.index:
            check("quantity from the stored runs", k, first[k], q["estimate"], 1e-9)
            check("its interval", k, first[k] - half[k], q["lo"], 1e-9)
            check("its interval", k, first[k] + half[k], q["hi"], 1e-9)
            check(f"new fits: {k[2]}", k, again[k], q["estimate"], 5e-3 if k[2] == "shuffled" else 2e-3)
    for w in ("known", "new"):  # ranks from the ten pairs at known and ten at new organisations
        s = {c: first["mean", w, "shapley", c] for c in "tdcme"}
        for c in s:
            below = above = 0
            for o in set(s) - {c}:
                x = jack.loc[("mean", w, "shapley", c)] - jack.loc[("mean", w, "shapley", o)]
                h_ = student.ppf(1 - .05 / 40, 19) * math.sqrt(.95 * ((x - x.mean()) ** 2).sum())
                above += s[c] - s[o] + h_ < 0
                below += s[c] - s[o] - h_ > 0
            z = R["ranks"][w][COLS[c]]
            for name, v in (("rank", 1 + sum(a > s[c] for a in s.values())), ("lowest", 1 + above), ("highest", 5 - below)):
                check("rank", (w, c, name), v, z[name], 0)
    t = pd.DataFrame([r for g in got for r in g[1]]).pivot(index=["value", "seed", "direction"], columns="model", values="sign").dropna().groupby("value")
    share, n = {"up": t.agg(lambda z: (z > 0).mean()), "down": t.agg(lambda z: (z < 0).mean())}, t.size()
    for q in R["values"]:
        if q.get("fits"):
            check("value: fits", q["value"], n[q["value"]], q["fits"], 0)
            for m in ("svm", "lr", "xgb"):
                for k in share:
                    check(f"value: share of fits {k}", (q["value"], m), share[k][m][q["value"]], q[f"{m}_{k}"], 1 / q["fits"] + 1e-9 if m != "xgb" else 1e-9)  # a linear weight near zero may flip in one fit
    for r in [r for g in got for r in g[2]]:
        q = R["cases"][r["case"]][r["who"]]
        z = q if r["model"] == "xgb" else q[r["model"]]
        check("incident: score", (r["case"], r["who"], r["model"]), r["score"], z["score"], 1e-4 if r["model"] == "xgb" else 5e-2)
        if r["model"] == "xgb":
            check("incident: rank", (r["case"], r["who"]), r["rank"], z["rank"], 1e-6)
        for b in ("t", "d", "dt", "c", "m", "e"):
            check("incident: part", (r["case"], r["who"], r["model"], b), r["parts"].get(b, 0), z[b], 1e-3 if r["model"] == "xgb" else 5e-2)


def by_orders(v):
    """Shapley values as the mean gain over all 120 orders of adding the columns."""
    out = Counter()
    for p in permutations("tdcme"):
        before = .5
        for k in range(5):
            now = v["".join(c for c in "tdcme" if c in p[:k + 1])]
            out[p[k]] += (now - before) / 120
            before = now
    return out


def fits(drop):
    subsets = ["".join(c for k, c in enumerate("tdcme") if b >> k & 1) for b in range(1, 32)]
    first = pd.read_parquet(NEW / (f"{drop}_{PART}.parquet" if isinstance(drop, str) else f"fits_{PART}_{drop}.parquet")).query("shuffled == '' and subset in @subsets")
    seeds = range(first.seed.max() + 1)
    start()  # before the fork: the workers share one copy of the tables
    with Pool(3) as p:
        mine = pd.DataFrame([r for x in p.imap_unordered(one, [(drop, k, s) for s in sorted(subsets, key=len, reverse=True) for k in seeds]) for r in x])
    m = mine.drop(columns="drop").merge(first, on=["seed", "subset", "direction", "model", "who"])
    assert len(m) == len(first) == len(mine)
    print(m.assign(gap=(m.mine - m.auc).abs()).groupby("model").gap.describe().round(6).to_string())
    for r in m.itertuples() if drop != "base" else ():
        check("AUC of one fit", (r.seed, r.subset, r.direction, r.model, r.who), r.mine, r.auc, 1e-2)  # one linear fit moves by up to .007 with the order of its columns: the solver stops early
    mine.to_parquet(NEW / f"recheck_{PART}_{drop}.parquet")
    R = results()
    if isinstance(drop, str):
        v = {w: mine[mine.who == w].groupby("subset").mine.mean() for w in ("known", "new")}
        for w in v:
            check(f"control {drop}: AUC", w, v[w]["tdcme"], R[drop][w]["all"], 1e-2 if drop == "base" else 1e-3)
            for c, z in by_orders(v[w]).items():
                check(f"control {drop}: Shapley", (w, c), z, R[drop][w][COLS[c]], 1e-2 if drop == "base" else 1e-3)
    elif drop < 0:
        want = {(q["scope"], q["who"], q["quantity"], q["item"]): q["estimate"] for q in R["quantities"]}
        for scope, ms in (("mean", ("svm", "lr", "xgb")), ("svm", ("svm",)), ("lr", ("lr",)), ("xgb", ("xgb",))):
            v = {w: mine[mine.model.isin(ms) & (mine.who == w)].groupby("subset").mine.mean() for w in ("known", "new")}
            s = {w: by_orders(v[w]) for w in v}
            for c in "tdcme":
                for w in v:
                    check("Shapley", (scope, w, c), s[w][c], want[scope, w, "shapley", c], 1e-3)
                    check("left out", (scope, w, c), v[w]["tdcme"] - v[w]["tdcme".replace(c, "")], want[scope, w, "left_out", c], 2e-3)
                check("Shapley loss", (scope, c), s["known"][c] - s["new"][c], want[scope, "loss", "shapley", c], 1e-3)


def results():
    return json.load(open("results/feat2/" + ("results.json" if PART == "confirm" else "dev.json")))


def rest():
    R = results()
    # intervals of the tested family, from the stored runs
    est = {}
    for g in range(-1, 20):
        d = pd.read_parquet(NEW / f"fits_{PART}_{g}.parquet").query("shuffled == '' and subset not in ['o', 'tdcmeo']")
        s = {w: by_orders(d[d.who == w].groupby("subset").auc.mean()) for w in ("known", "new")}
        for c in "tdcme":
            est[g, "new", COLS[c]], est[g, "loss", COLS[c]] = s["new"][c], s["known"][c] - s["new"][c]
    for r in R["family"]:
        x = [est[g, r["quantity"], r["column"]] for g in range(20)]
        half = student.ppf(1 - .05 / 20, 19) * math.sqrt(.95 * sum((v - sum(x) / 20) ** 2 for v in x))
        e = est[-1, r["quantity"], r["column"]]
        for k, v in (("estimate", e), ("lo", e - half), ("hi", e + half)):
            check("tested family", (r["quantity"], r["column"], k), v, r[k], 1e-9)

    # own-history features, straight from sorted lists of past alerts, for a sample of organisations
    r, whole = incidents()
    pick = whole.org.drop_duplicates().sample(150, random_state=1)
    r = r[r.OrgId.isin(pick)]
    a = r.sort_values("s", kind="stable").drop_duplicates(["OrgId", "AlertId"])
    edges = json.load(open("results/feat2/own_bins.json"))
    stored = {n: np.load(OLD / f"col_own_{n}.npz")["v"] for n in edges}
    near = r[r.s - r.key.map(whole.t0) <= 3600]
    for org, mine in whole[whole.org.isin(pick)].groupby("org"):
        past = a[a.OrgId == org]
        rows = {k: v for k, v in near[near.OrgId == org].groupby("key")}
        for key, x in mine.sample(min(len(mine), 20), random_state=0).iterrows():
            e, before = rows[key], past[past.s < x.t0]
            tech = {z for s in e.MitreTechniques.dropna().astype(str) for z in s.split(";") if z}
            f = dict(alerts=e.AlertId.nunique(), evidence=len(e), entity_types=e.EntityType.dropna().nunique(), techniques=len(tech), detectors=e.drop_duplicates("AlertId").DetectorId.nunique(), past_alerts=len(before))
            u = e.drop_duplicates("AlertId")
            f["title_share"] = min((before.AlertTitle == v).mean() for v in u.AlertTitle) if len(before) else -1
            f["detector_share"] = min((before.DetectorId == v).mean() for v in u.DetectorId) if len(before) else -1
            f["title_gap"] = max(x.t0 - before.s[before.AlertTitle == v].max() if (before.AlertTitle == v).any() else 1e12 for v in u.AlertTitle) if len(before) else -1
            for name, v in f.items():
                e_ = edges[name]
                special = {float(z): len(e_["edges"]) + 1 + k for k, z in enumerate(e_["apart"])}
                v = math.inf if v == 1e12 else v
                check("own-history bin", (key, name), special.get(v, sum(v > z + 1e-12 for z in e_["edges"])), stored[name][whole.index.get_loc(key)], 0)

    # parts of the loss, one column after the other, with plain tables
    inc, mats, names = prepare()
    y = inc.tp.to_numpy()
    for q in R["loss_parts"]:
        L = next(k for k, v in COLS.items() if v == q["column"])
        has = mats[L] > 0
        i, v = has.nonzero()
        blank = np.flatnonzero(np.asarray(has.sum(1)).ravel() == 0)
        tok = pd.DataFrame(dict(i=np.r_[i, blank], v=np.r_[v, np.full(len(blank), -1)]))
        tok["org"], tok["y"] = inc.org.to_numpy()[tok.i], y[tok.i]
        acc = []
        for seed in range(10):
            side, train, test = draws(inc, seed, -1)
            enc = []
            for hf in (side, ~side):
                tr = train & hf
                rate = pd.Series(y[tr]).groupby(inc.org.to_numpy()[tr]).mean()
                k = tok[tr[tok.i]].assign(p=lambda z: z.org.map(rate))
                b = k.groupby("v").agg(n=("y", "size"), y=("y", "sum"), p=("p", "sum"))
                base, filled = y[tr].mean(), k[k.v >= 0].drop_duplicates("i")
                r1 = (filled.y.sum() + base) / (len(filled) + 1)
                soft = np.where(b.index < 0, 1, 10)
                prior = np.where(b.index < 0, base, r1)
                flat = np.where(b.index < 0, base, (filled.p.sum() + base) / (len(filled) + 1))
                enc.append(((b.y + soft * prior) / (b.n + soft), (b.p + soft * flat) / (b.n + soft), r1))
            for e, hf in enumerate((side, ~side)):
                own, other = enc[e], enc[1 - e]
                sub = tok[(test & hf)[tok.i]]
                V = [sub.v.map(z[0]) for z in (own, other)]
                P = [sub.v.map(z[1]) for z in (own, other)]
                both = V[0].notna() & V[1].notna()
                auc = {}
                for s in np.ndindex(2, 2, 2):
                    alone = V[s[0]].fillna((own, other)[s[0]][2])
                    z = np.where(both, P[s[1]] + V[s[2]] - P[s[2]], alone)
                    m = pd.Series(z).groupby(sub.i.to_numpy()).mean().round(11)
                    auc[s] = roc_auc_score(y[m.index], m)
                part = np.zeros(3)
                for p in permutations(range(3)):
                    s = [0, 0, 0]
                    for k in p:
                        was = auc[tuple(s)]
                        s[k] = 1
                        part[k] += (was - auc[tuple(s)]) / 6
                acc.append([*part, auc[0, 0, 0], auc[1, 1, 1]])
        for name, got in zip(("unseen", "level", "grading", "known", "new"), np.mean(acc, 0), strict=True):
            check("part of the loss", (q["column"], name), got, q[name], 2e-5)

    # own-history features one at a time: smoothed TP rate per bin
    at = whole.index.get_indexer(inc.index)
    for q in R["single"]:
        if not q["column"].startswith("own_"):
            continue
        v, acc = pd.Series(stored[q["column"][4:]][at]), {"known": [], "new": []}
        for seed in range(10):
            side, train, test = draws(inc, seed, -1)
            for hf in (side, ~side):
                tr = train & hf
                g, base = pd.Series(y[tr]).groupby(v[tr].to_numpy()).agg(["sum", "size"]), y[tr].mean()
                r1 = (y[tr].sum() + base) / (tr.sum() + 1)
                z = v.map((g["sum"] + 10 * r1) / (g["size"] + 10)).fillna(r1).round(11).to_numpy()
                for w, k in (("known", test & hf), ("new", test & ~hf)):
                    acc[w].append(roc_auc_score(y[k], z[k]))
        for w in acc:
            check("own-history feature alone", (q["column"], w), np.mean(acc[w]), q[w], 2e-5)

    # direction of values inside organisations
    size, tp = inc.groupby("org").tp.size(), inc.groupby("org").tp.sum()
    for q in R["values"]:
        L, value = q["value"].split("=", 1)
        i = np.flatnonzero(np.asarray((mats[L][:, np.flatnonzero(names[L] == value)[0]] > 0).todense()).ravel())
        w = inc.iloc[i].groupby("org").tp.agg(["size", "sum"])
        check("value: incidents and TP share", q["value"], len(i) + inc.tp.iloc[i].mean(), q["incidents"] + q["rate"], 1e-9)
        n0, t0 = size[w.index] - w["size"], tp[w.index] - w["sum"]
        ok = (w["size"] >= 5) & (n0 >= 5) & (tp[w.index] > 0) & (tp[w.index] < size[w.index])
        check("value: organisations", q["value"], ok.sum(), q["compared_orgs"], 0)
        if ok.sum() >= 10:
            d = (w["sum"] / w["size"] - t0 / n0)[ok]
            check("value: difference", q["value"], d.mean(), q["diff"], 1e-9)
            check("value: share of organisations up", q["value"], (d > 0).mean(), q["up"], 1e-9)
    # sign of the linear models' weights and of the change in the boosted score when the value is present, new fits of seed 0 to 4
    for q in R["values"]:
        rule = q.get("compared_orgs", 0) >= 20 and q.get("fits") and q["fits"] >= 6
        for word, s, share in (("towards TP", 1, "up"), ("away from TP", -1, "down")):
            ok = rule and min(s * q["lo"], s * q["hi"]) > 0 and q[share] >= 2 / 3 and all(q[f"{m}_{share}"] >= 2 / 3 for m in ("svm", "lr", "xgb"))
            check("value: direction rule", (q["value"], word), bool(ok), q["direction"] == word, 0)
    z = mats["dt"].copy()
    z.data = np.expm1(z.data)
    pair = pd.DataFrame(dict(d=names["dt"] // 10 ** 7, t=names["dt"] % 10 ** 7, n=np.asarray(z.sum(0)).ravel()))
    check("overlap", "detector guessed from title", pair.groupby("t").n.max().sum() / pair.n.sum(), R["overlap"]["detector_guessed_from_title"], 1e-5)
    check("overlap", "title guessed from detector", pair.groupby("d").n.max().sum() / pair.n.sum(), R["overlap"]["title_guessed_from_detector"], 1e-5)


def lab_words(row, order):
    """Tokens per field group, written again from the description in the paper."""
    f = json.loads(row.fields)
    when = pd.to_datetime(row.ts, unit="s")
    out = {g: [] for g in order}
    out["time"] += [f"h{when.hour}", f"d{when.weekday()}"]
    out["rule"].append(f"level{row.rule_level}")
    whole_fields = {"data.id", "data.win.system.eventID", "location", "decoder.name", "predecoder.program_name", "data.http.status", "data.http.http_method"}
    for k, v in f.items():
        if k.startswith(("rule.", "data.alert.")):
            g = "rule"
        elif k.startswith("data.http.") or k in ("data.url", "data.id"):
            g = "web"
        elif k == "data.command" or k.startswith("data.win.eventdata.") and not k.lower().endswith("user") and not k.endswith("targetUserName"):
            g = "process"
        elif k in ("data.src_ip", "data.src_port", "data.dest_ip", "data.dest_port", "data.srcip", "data.dstip", "data.srcport", "data.dstport", "data.proto", "data.app_proto"):
            g = "network"
        elif k in ("agent.name", "predecoder.hostname", "data.srcuser", "data.dstuser", "data.win.eventdata.user", "data.win.eventdata.targetUserName"):
            g = "account and host"
        else:
            g = "raw message"
        tag = k.rsplit(".", 1)[-1]
        if g in ("rule", "network", "account and host") or k in whole_fields:
            out[g] += [f"{tag}|{p.strip()}" for p in (v.split(",") if k in ("rule.groups", "rule.mitre.tactic", "rule.mitre.technique") else [v])]
        else:
            v = re.sub(r"\d+:\d+(:\d+)?(\.\d+)?|\d{4}-\d\d-\d\d|\b(Jan|Feb|Mon|Tue|Wed|Thu|Fri|Sat|Sun)\w*\b", " ", v)
            out[g] += [f"{tag}|{w.lower()}" for w in re.findall(r"[A-Za-z][\w\-]{2,}|\d{2,}", v)]
    return out


def lab_start(name):
    global LAB
    from sklearn.feature_extraction.text import CountVectorizer
    from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold
    d = pd.read_parquet(f"/home/t4ma/projects/PPHM/data/processed/{name}.parquet")
    if name == "ait":
        u = pd.Series([h(f"feat2-ait|{i}") / 2 ** 64 for i in d.alert_id], d.index)
        pick = [i for _, g in d[~d.label_tp].groupby("scenario") for i in u[g.index].nsmallest(2000).index]
        d = d.loc[sorted([*pick, *d.index[d.label_tp]])]
    d = d.sort_values(["scenario", "ts", "alert_id"] if name == "ait" else ["ts", "alert_id"]).reset_index(drop=True)
    order = list(json.load(open("results/feat2/labs.json"))[name]["tokens"])
    t = [lab_words(r, order) for r in d.itertuples()]
    x = [CountVectorizer(analyzer=lambda i, g=g: t[i][g], binary=True, dtype=np.float32).fit_transform(range(len(t))).tocsr() for g in order]
    y, plan = d.label_tp.to_numpy(), []
    if name == "rieger":
        rule = d.rule_desc.fillna("none").to_numpy()
        for r in range(5):
            plan += [("known", r, a, b) for a, b in StratifiedKFold(5, shuffle=True, random_state=r).split(y, y)]
            plan += [("new", r, a, b) for a, b in StratifiedGroupKFold(5, shuffle=True, random_state=r).split(y, y, rule)]
    else:
        half = np.array([h(f"feat2-half|{i}") / 2 ** 64 < .5 for i in d.alert_id])
        for sc in sorted(d.scenario.unique()):
            here = (d.scenario == sc).to_numpy()
            for m in (half, ~half):
                plan += [("known", sc, np.flatnonzero(~here | m), np.flatnonzero(here & ~m)), ("new", sc, np.flatnonzero(~here), np.flatnonzero(here & ~m))]
    LAB = x, y, plan


def lab_one(a):
    s, model = a
    x, y, plan = LAB
    z, out = sparse.hstack([x[j] for j in s], format="csr"), []
    for arm, unit, tr, te in plan:
        col = np.asarray(z[tr].sum(0)).ravel() >= 3
        pairs = y[te].sum() * (~y[te]).sum()
        if pairs:
            v = score(model, z[tr][:, col], y[tr], np.ones(len(tr)), z[te][:, col]) if col.any() else np.zeros(len(te))
            out.append((arm, unit, s, model, pairs, roc_auc_score(y[te], np.round(v.astype(float), 5))))
    return out


def labs():
    from itertools import combinations
    want = json.load(open("results/feat2/labs.json"))
    for name in ("rieger", "ait"):
        k = len(want[name]["tokens"])
        sets = [s for n in range(1, k + 1) for s in combinations(range(k), n)]
        with Pool(3, lab_start, (name,)) as p:
            d = pd.DataFrame([r for x in p.imap_unordered(lab_one, [(s, m) for s in reversed(sets) for m in ("svm", "lr", "xgb")]) for r in x], columns=["arm", "unit", "s", "model", "pairs", "auc"])
        d["w"] = d.auc * d.pairs
        g = d.groupby(["arm", "unit", "s", "model"])[["w", "pairs"]].sum()
        a = (g.w / g.pairs).groupby(["arm", "s"]).mean()
        for arm in ("known", "new"):
            v = a[arm]
            check(f"{name} AUC", arm, v[tuple(range(k))], want[name]["arms"][arm]["auc"], 5e-3)
            for j, g_ in enumerate(want[name]["tokens"]):
                check(f"{name} alone", (arm, g_), v[(j,)], want[name]["arms"][arm]["alone"][g_], 5e-3)
                rest_ = [i for i in range(k) if i != j]
                total = sum((v[tuple(sorted((*c, j)))] - (v[c] if c else .5)) / math.comb(k - 1, len(c)) / k for n in range(k) for c in combinations(rest_, n))
                check(f"{name} Shapley", (arm, g_), total, want[name]["arms"][arm]["shapley"][g_], 5e-3)


def post():
    """The check added after the lock (scripts/feat2_post_lock.py): sizes, incidents without a past, their own bin, and an indicator for them."""
    global INC, B, OWN_BINS
    R = json.load(open("results/feat2/post_lock.json"))
    start()
    r, whole = incidents()
    first = r.groupby("OrgId").s.min()
    none = (whole.t0 <= whole.org.map(first)).reindex(INC.index).to_numpy()
    check("no past: incidents", "", none.sum(), R["no_past_incidents"], 0)
    check("no past: share", "", none.mean(), R["no_past_share"], 1e-12)
    y = INC.tp.to_numpy()
    for q in R["sizes"]:
        side, train, test = draws(INC, q["seed"], -1)
        for k, v in (("scored", test.sum()), ("tp", y[test].sum()), ("orgs", INC.org[test].nunique())):
            check("size", (q["seed"], k), v, q[k], 0)
        for k, hf in enumerate((side, ~side)):
            check("size", (q["seed"], "train", k), (train & hf).sum(), q["train"][k], 0)
    at = whole.index.get_indexer(INC.index)
    v = np.where(none, 99, np.load(OLD / "col_own_past_alerts.npz")["v"][at])
    got = {"known": [], "new": []}
    for seed in range(10):
        side, train, test = draws(INC, seed, -1)
        for hf in (side, ~side):
            tr = train & hf
            g = pd.Series(y[tr]).groupby(v[tr]).agg(["sum", "size"])
            base = (y[tr].sum() + y[tr].mean()) / (tr.sum() + 1)
            z = pd.Series(v).map((g["sum"] + 10 * base) / (g["size"] + 10)).fillna(base).round(11).to_numpy()
            for who, q in (("known", test & hf), ("new", test & ~hf)):
                got[who].append(roc_auc_score(y[q], z[q]))
    for who, x in got.items():
        check("past alerts with a bin of its own", who, np.mean(x), R["past_alerts"][who], 2e-5)
    OWN_BINS = sparse.hstack([*(sparse.csr_matrix(pd.get_dummies(np.load(OLD / f"col_own_{n}.npz")["v"][at]).to_numpy(np.float32)) for n in json.load(open("results/feat2/own_bins.json"))), sparse.csr_matrix(none[:, None].astype(np.float32))], format="csr")
    with Pool(3) as p:
        runs = pd.DataFrame([x for g in p.map(full, [(k, s) for s in ("tdcmeo", "o") for k in range(5)], chunksize=1) for x in g[0]])
    for (s, who), a in runs.groupby(["subset", "who"]).auc.mean().items():
        check("indicator added: auc", (s, who), a, R["sets"][s][who], 1e-3)


if __name__ == "__main__":
    stage = sys.argv[2]
    if stage == "fits":
        fits(-1)
    elif stage == "group":
        fits(int(sys.argv[3]))
    elif stage in ("later", "base"):
        fits(stage)
    else:
        dict(rest=rest, more=more, labs=labs, post=post)[stage]()
    print({k: float(f"{v:.2g}") for k, v in worst.items()})
    print("checks:", n_checks, "mismatches:", bad)
    sys.exit(bad > 0)
