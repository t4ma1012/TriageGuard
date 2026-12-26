"""Second way to the numbers that round 6 added to the paper: written without pandas helpers of scripts/raid_tables_inside.py.
1. shares inside organisations and pooled shares: averaged over all 120 orders of joining, from the stored subset AUCs;
2. every macro and table cell of the shortened paper must be the rounding of a number found in the results files;
3. development counts, from the incident table with another split of the work;
4. `control` as argument: the shuffled-grade control inside development organisations, refitted with the code of scripts/recheck_feat2.py
   and other shuffles, so only averages can agree (about a minute with three processes)."""
import itertools
import json
import re
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

R, P = Path("results"), Path("paper/raid")
res, inside = json.loads((R / "feat2/results.json").read_text()), json.loads((R / "feat2/inside.json").read_text())
val = {(q["scope"], q["who"], q["quantity"], "".join(sorted(q["item"]))): q for q in res["quantities"]}
checks = bad = 0


def check(name, a, b, tol):
    global checks, bad
    checks += 1
    if not abs(a - b) <= tol:
        bad += 1
        print("DIFFERS", name, a, b)


share = {}
for scope, who, (auc, sh) in itertools.product(("mean", "svm", "lr", "xgb"), ("known", "new"), (("within_auc", "within"), ("auc", "shapley"))):
    v = lambda s: val[scope, who, auc, "".join(sorted(s))]["estimate"] if s else .5  # noqa: E731, B023
    gain = dict.fromkeys("tdcme", 0.)
    for o in itertools.permutations("tdcme"):
        for i, c in enumerate(o):
            gain[c] += (v(o[:i + 1]) - v(o[:i])) / 120
    for c, g in gain.items():
        share[scope, who, sh, c] = g
        check(f"{scope} {who} {sh} {c}", g, val[scope, who, sh, c]["estimate"], 1e-9)
for sh, c in itertools.product(("within", "shapley"), "tdcme"):
    check(f"loss {sh} {c}", share["mean", "known", sh, c] - share["mean", "new", sh, c], val["mean", "loss", sh, c]["estimate"], 1e-9)
excluded = [(f["quantity"], f["column"]) for f in res["family"] if f["lo"] > 0 or f["hi"] < 0]
assert len(res["family"]) == 10 and sorted(excluded) == [("loss", "AlertTitle"), ("new", "EntityType")], excluded

# every number of the paper comes from a results file
numbers = []


def walk(o):
    if isinstance(o, dict):
        for x in o.values():
            walk(x)
    elif isinstance(o, list):
        for x in o:
            walk(x)
    elif isinstance(o, (int, float)) and not isinstance(o, bool):
        numbers.append(float(o))


for f in ("feat2/results", "feat2/inside", "feat2/post_lock"):
    walk(json.loads((R / f"{f}.json").read_text()))
numbers = np.array(numbers)
numbers = numbers[np.isfinite(numbers)]
base = {w: res["base"][w]["all"] - .5 for w in ("known", "new")}
a = {(w, m): val["mean", w, m, "cdemt"]["estimate"] for w in ("known", "new") for m in ("auc", "within_auc")}
derived = [a["known", "auc"] - .5, a["new", "auc"] - .5, a["known", "within_auc"] - .5, a["new", "within_auc"] - .5, a["known", "auc"] - a["new", "auc"], a["known", "within_auc"] - a["new", "within_auc"], base["known"]]
pool = np.concatenate([numbers, derived])
text = {n: (P / f"tables/{n}.tex").read_text() for n in ("inside_shares", "inside_sets", "inside_models", "pooled_shares")}
for name, t in text.items():
    body = t[t.index("\\midrule"):]
    for s in re.findall(r"-?\.\d+", body):
        d = len(s.split(".")[1])
        check(f"{name}: {s}", 0, np.abs(pool - float(s)).min(), .5 * 10 ** -d + 1e-9)
macro = {k: v for f in P.glob("numbers*.tex") for k, v in re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", f.read_text())}
main = "".join((P / f"sections/{s}.tex").read_text() for s in re.findall(r"sections/(\w+)", (P / "main.tex").read_text()))
used = sorted(set(re.findall(r"\\((?:In|Gs|Ft|Lc|Conf|All|Exc)[A-Z]\w*)", main)))
assert all(u in macro for u in used), [u for u in used if u not in macro]
spot = {"GsBaseShare": 100 * base["known"] / (a["known", "auc"] - .5), "GsAway": sum(v["direction"] == "away from TP" for v in res["values"]), "GsTowards": sum(v["direction"] == "towards TP" for v in res["values"]), "GsValuesJudged": sum(v["compared_orgs"] >= 20 for v in res["values"]), "GsValues": len(res["values"]),
        "GsWithinKnown": a["known", "within_auc"], "GsWithinNew": a["new", "within_auc"], "GsAucKnown": a["known", "auc"], "GsAucNew": a["new", "auc"], "InLoss": a["known", "within_auc"] - a["new", "within_auc"]}
for k, v in spot.items():
    s = macro[k]
    check(k, float(s), v, .5 * 10 ** -(len(s.split(".")[1]) if "." in s else 0) + 1e-9)

# development counts: groups of the incident table instead of bincounts; scored incidents rebuilt from the hashes of the split
from src import orgrisk as o  # noqa: E402

inc = pd.read_parquet(o.WORK / "inc_1h.parquet", columns=["org", "incident", "grade"])
org = np.unique(inc.org)
inc = inc[inc.org.isin(org[o.unit("orgrisk-dev", org) < o.DEV_SHARE])].reset_index(drop=True)
group = np.load("data/interim/feat/group_dev.npy")
for r in inside["dev"]["reach"]:
    first = o.unit_rows(f"feat-half{r['seed']}", group) < .5
    test = inc[~first & inc.org.isin(inc.org[first])]
    n = test.assign(tp=test.grade.eq(o.TP)).groupby("org").tp.agg(["sum", "size"])
    k = n[(n["sum"] >= 5) & (n["size"] - n["sum"] >= 5)]
    for name, x in dict(orgs=len(n), tp_orgs=(n["sum"] > 0).sum(), inside_orgs=len(k), tp=n["sum"].sum(), inside_tp=k["sum"].sum(), incidents=len(test), inside_incidents=k["size"].sum()).items():
        check(f"seed {r['seed']} {name}", r[name], x, 0)


def control(seed):
    """Five columns, known and new: mean AUC inside organisations after another shuffle of the training grades; with the real grades, the
    pooled AUC over all scored incidents and over those in organisations with five of each class."""
    x = sparse.hstack([r2.B[k] for k in ("t", "d", "c", "m", "e", "dt")], format="csr")
    side, train, test = r2.draws(r2.INC, seed, -1)
    y, org = r2.INC.tp.to_numpy(), r2.INC.org.to_numpy()
    z = r2.INC.assign(z=y).groupby([r2.INC.org, train]).z.transform(lambda v: np.random.default_rng([seed, len(v), 6]).permutation(v.to_numpy())).to_numpy()
    out = []
    for half in (side, ~side):
        tr = train & half
        col = np.asarray((x[tr] > 0).sum(0)).ravel() >= 20
        for m in ("svm", "lr", "xgb"):
            a, b = (np.round(r2.score(m, x[tr][:, col], g[tr], np.ones(tr.sum()), x[:, col]).astype(float), 9) for g in (z, y))
            row = []
            for q in (test & half, test & ~half):
                n = pd.DataFrame(dict(org=org[q], y=y[q])).groupby("org").y.transform("sum").to_numpy(), pd.DataFrame(dict(org=org[q], y=~y[q])).groupby("org").y.transform("sum").to_numpy()
                k = (n[0] >= 5) & (n[1] >= 5)
                row.append([r2.inside(y[q], a[q], org[q]), r2.roc_auc_score(y[q], b[q]), r2.roc_auc_score(y[q][k], b[q][k])])
            out.append(row)
    return np.mean(out, 0)


if "control" in sys.argv:
    from scipy import sparse
    sys.argv = [sys.argv[0], "dev"]
    from scripts import recheck_feat2 as r2
    r2.start()
    with Pool(3) as p:
        mine = np.mean(p.map(control, range(5), chunksize=1), 0)
    same = inside["dev"]["same_orgs"]
    for w, m in zip(("known", "new"), mine, strict=True):
        for name, got, want, tol in zip(("shuffled grades, inside", "pooled, all", "pooled, same organisations"), m, (inside["dev"]["within_auc_shuffled_grades"][w], same[f"{w} all"]["auc"]["tdcme"], same[f"{w} eligible"]["auc"]["tdcme"]), (.01, .002, .002), strict=True):
            print(w, name, round(got, 4), round(want, 4))
            check(f"{w} {name}", got, want, tol)

# differences between column sets inside new development organisations: jackknife written out by hand, t(19) quantile 2.093
fit = [pd.read_parquet(f"data/interim/feat2/fits_dev_{g}.parquet").query("shuffled == '' and who == 'new'") for g in range(-1, 20)]
for s, c in inside["dev"]["all_five_minus"].items():
    d = [f.within[f.subset == "tdcme"].mean() - f.within[f.subset == s].mean() for f in fit]
    se = (19 / 20 * sum((x - np.mean(d[1:])) ** 2 for x in d[1:])) ** .5
    for name, got in (("estimate", d[0]), ("lo", d[0] - 2.093 * se), ("hi", d[0] + 2.093 * se)):
        check(f"all five minus {s} {name}", got, c[name], 1e-4)
for k, s in (("InTitleOut", "dcme"), ("InDetectorOut", "tcme"), ("InCodesOut", "cme")):
    check(k, float(macro[k]), a["new", "within_auc"] - val["mean", "new", "within_auc", "".join(sorted(s))]["estimate"], .0005 + 1e-9)
print(f"{checks} checks, {bad} beyond tolerance; {len(used)} generated numbers used in the main text")
raise SystemExit(bool(bad))
