"""Do the weaknesses named by the code review (docs/critiques/feat-code-sol.md) occur in the confirm data?
Also recomputes the four threshold contrasts and their intervals once the runs exist. Exit 1 on any failure."""
import json
import math
import sys
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.compute as pc
import pyarrow.parquet as pq
from scipy.stats import t

W, bad = Path("data/interim/feat"), 0
PLAN = json.load(open("configs/feat_protocol.json"))


def check(name, ok, note=""):
    global bad
    bad += not ok
    print("ok  " if ok else "FAIL", name, note)


# 2. fractions of a second would let evidence slip into the one-hour window
raw = pq.read_table(W / "wide.parquet", columns=["OrgId", "IncidentId", "AlertId", "Timestamp"])
ts = raw["Timestamp"]
frac = pc.sum(pc.invert(pc.match_substring_regex(ts.cast("string"), r"(\.0+)?(Z|\+00:00)?$"))).as_py()
some = pc.sum(pc.match_substring_regex(ts.cast("string"), r"\.\d*[1-9]\d*(Z|\+00:00)?$")).as_py()
check("no timestamp has a fraction of a second", some == 0 and frac == 0, f"{some} of {len(raw):,}")

# 5. groups are matched by position: every alert must lie in one group of the matching organisation
inc = pd.read_parquet("data/interim/orgrisk/inc_1h.parquet", columns=["org", "incident", "grade"])
from src.feat import Incidents  # noqa: E402  only for the list of confirm rows
d = Incidents("confirm")
inc = inc.iloc[d.part_rows].reset_index(drop=True).assign(g=np.load(W / "group_confirm.npy"))
rows = raw.select(["OrgId", "IncidentId", "AlertId"]).to_pandas().drop_duplicates()
m = rows.merge(inc, left_on=["OrgId", "IncidentId"], right_on=["org", "incident"])
check("rows found for every confirm incident", m[["org", "incident"]].drop_duplicates().shape[0] == len(inc), f"{len(inc):,}")
split = (m.groupby(["OrgId", "AlertId"]).g.nunique() > 1).sum()
check("no alert lies in two groups", split == 0, f"{split}")
check("no group spans two organisations", (inc.groupby("g").org.nunique() == 1).all())
del raw, rows, m

# 3, 4, 8. exact set of runs, no undefined value
DIR = ["column", "seed", "arm", "who", "tag", "direction"]
cols = sorted(set(json.load(open("results/feat/card.json"))["columns"][i]["column"] for i in range(45)) - {"IncidentGrade", "Id"})
want = set(product(cols, range(10), ["split", "time"], ["known", "new"], ["group", "incident"], [0, 1]))
s = pd.read_parquet(W / "scan_confirm.parquet")
check("scan holds exactly the planned runs", set(s[DIR].itertuples(index=False, name=None)) == want and len(s) == len(want), len(s))
check("scan scores are all finite", np.isfinite(s[["auc", "blank_auc", "within", "within_orgs"]]).all().all())
check("every scan run has filled incidents", (s.filled > 0).all(), f"smallest share {s.filled.min():.5f}")
want = set(product(cols, range(10), ["split"], ["known", "new"], ["jack"], [0, 1]))
for g in range(20):
    j = pd.read_parquet(W / f"jack_confirm_{g}.parquet")
    if not (set(j[DIR].itertuples(index=False, name=None)) == want and len(j) == len(want) and np.isfinite(j[["auc", "blank_auc", "within"]]).all().all()):
        check(f"jackknife {g}", False)
print("ok   jackknife of columns looked at: 20 groups")

SETS, MODELS = ["full", PLAN["chosen_set"]["name"]], ["svm", "lr", "xgb"]
KEY = ["set", "seed", "model", "arm"]
files = sorted(W.glob("sets_confirm_*.parquet"))
for f in files:
    x = pd.read_parquet(f)
    want = set(product([x["set"].iloc[0]], range(60), MODELS, ["same", "group", "new", "shuffled", "random"]))
    check(f.stem, set(x[KEY].itertuples(index=False, name=None)) == want and len(x) == len(want) and np.isfinite(x.select_dtypes("number")).all().all())
jack = sorted(W.glob("setsjack_confirm_*.parquet"))
print(len(files), "column sets,", len(jack), "jackknife groups present")


def contrasts(x):
    a = {(s, r): x[(x["set"] == s) & (x["arm"] == r)] for s in SETS for r in ("new", "same")}
    n = {k: v[["exceed", "closed", "auc"]].mean() for k, v in a.items()}
    f, c = SETS
    return np.array([n[c, "new"].exceed - n[f, "new"].exceed, (n[c, "new"].exceed - n[c, "same"].exceed) - (n[f, "new"].exceed - n[f, "same"].exceed), n[c, "new"].closed - n[f, "new"].closed, n[c, "new"].auc - n[f, "new"].auc])


if len(jack) == 20 and Path("results/feat/results.json").exists():
    want = set(product(SETS, range(60), MODELS, ["same", "group", "new", "shuffled"]))
    J = []
    for f in jack:
        x = pd.read_parquet(f)
        check(f.stem, set(x[KEY].itertuples(index=False, name=None)) == want and len(x) == len(want) and np.isfinite(x.select_dtypes("number")).all().all())
        J.append(contrasts(x))
    J = np.array(J)
    est = contrasts(pd.concat([pd.read_parquet(W / f"sets_confirm_{s.replace(' ', '_')}.parquet") for s in SETS]))
    half = t.ppf(1 - .025 / 8, 19) * np.sqrt(.95 * ((J - J.mean(0)) ** 2).sum(0))
    res = {r["quantity"]: r for r in json.load(open("results/feat/results.json"))["threshold"]}
    for i, q in enumerate(("over", "gap", "closed", "auc")):
        got = (est[i], est[i] - half[i], est[i] + half[i])
        check(f"contrast {q}", all(math.isclose(a, res[q][k], abs_tol=1e-9) for a, k in zip(got, ("estimate", "lo", "hi"))), np.round(got, 4))
print("failures:", bad)
sys.exit(bad > 0)
