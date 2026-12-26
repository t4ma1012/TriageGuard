"""Second way to the numbers that round 6 added to the paper: written without pandas helpers of scripts/raid_tables_inside.py.
1. shares inside organisations and pooled shares: averaged over all 120 orders of joining, from the stored subset AUCs;
2. every macro and table cell of the shortened paper must be the rounding of a number found in the results files;
3. development counts and the development control, from the incident table with another split of the work."""
import itertools
import json
import re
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
print(f"{checks} checks, {bad} beyond tolerance; {len(used)} generated numbers used in the main text")
raise SystemExit(bool(bad))
