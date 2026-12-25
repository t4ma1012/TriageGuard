"""Second implementation of the headline RAID numbers. Shares only the feature matrix, the split hash and the fitted-model
settings with src/orgrisk*.py; counting, thresholding and aggregation are written again with loops. Exit 1 on any mismatch."""
import json
import math
import sys
from hashlib import blake2b
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import binom, t
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, ".")
from src import orgrisk as o  # noqa: E402  only Data (feature rows) and unit_rows

W, R = Path("data/interim/orgrisk"), json.load(open("results/orgrisk/results.json"))
bad = 0


def check(name, got, want, tol=1e-9):
    global bad
    ok = abs(got - want) <= tol
    bad += not ok
    print("ok  " if ok else "FAIL", name, got, want)


def h(seed, i):
    return int.from_bytes(blake2b(f"{seed}|{i}".encode(), digest_size=8).digest(), "big") / 2 ** 64


# 1. counts straight from the evidence rows
raw = pq.read_table(W / "rows.parquet", columns=["OrgId", "IncidentId", "IncidentGrade"]).group_by(["OrgId", "IncidentId", "IncidentGrade"]).aggregate([]).to_pandas()
raw = raw[raw.IncidentGrade.astype(str).isin(["TruePositive", "BenignPositive", "FalsePositive"])]
info = json.load(open("results/orgrisk/data_1h.json"))
tp = raw[raw.IncidentGrade.astype(str) == "TruePositive"].OrgId.value_counts()
check("incidents", len(raw), info["incidents"])
check("TP", int(tp.sum()), info["tp"])
check("organisations with TP", len(tp), info["tp_orgs"])
check("effective organisations", tp.sum() ** 2 / (tp ** 2).sum(), info["effective_orgs"], 1e-6)

# 2. one split refitted and thresholded from scratch
main = pd.read_parquet(W / "main.parquet")
D = o.Data()
for seed in (0,):
    u = np.array([h(f"split{seed}", i) for i in D.orgs])[D.org]
    half = o.unit_rows(f"half{seed}", D.key)
    fit = u < .4
    tab = pd.DataFrame(dict(t=D.text[fit], y=D.y[fit])).value_counts().rename("w").reset_index().sort_values(["t", "y"])
    seen = np.bincount(D.text[fit], minlength=D.x.shape[0])
    cols = np.flatnonzero(np.asarray((D.x > 0).multiply(seen[:, None]).sum(0)).ravel() >= 20)
    clf = LogisticRegression(C=1., solver="liblinear").fit(D.x[tab.t.to_numpy()][:, cols], tab.y.to_numpy(), sample_weight=tab.w.to_numpy(float))
    s = clf.decision_function(D.x[:, cols])[D.text]
    gs = np.repeat(clf.decision_function(D.gx[:, cols]), D.gw)
    gs.sort()
    qs = np.r_[np.linspace(0, .1, 200, endpoint=False), np.linspace(.1, 1, 300)]
    grid = np.unique([gs[min(max(math.ceil(q * len(gs) - 1e-6) - 1, 0), len(gs) - 1)] for q in qs])
    for arm, cal, test in (("new_org", ~fit & (u < .7), u >= .7), ("same_org", ~fit & (half < .5), ~fit & (half >= .5))):
        c, best = np.sort(s[cal & D.y]), None
        for thr in grid:
            k = np.searchsorted(c, thr, side="right")
            if binom.cdf(k, len(c), .05) > .1:
                break
            best = thr
        want = main[(main.seed == seed) & (main.arm == arm) & (main.model == "lr") & (main.alpha == .05) & (main.method == "rcps_inc")].iloc[0]
        check(f"split {seed} {arm} TP risk", float((s[test & D.y] <= best).mean()), want.inc, 1e-3)
        check(f"split {seed} {arm} coverage", float((s[test] <= best).mean()), want.coverage, 1e-3)

# 3. primary estimates and jackknife intervals from the per-split rows
runs = [main] + [pd.read_parquet(W / f"jack_{g}.parquet") for g in range(20)]


def p(d, q, m):
    d = d[(d.alpha == .05) & (d.model == m)]
    if q == "P1":
        d = d[d.method == "rcps_inc"]
        return d[d.arm == "new_org"].inc.sum() / 200 - d[d.arm == "same_org"].inc.sum() / 200
    d = d[(d.arm == "shadow") & (d.days == 3) & (d.method == "crc_org")]
    f, b = d[(d["mode"] == "replace") & (d.balanced == .5)], d[(d["mode"] == "none") & (d.balanced == 0)]
    assert len(f) == len(b) == 200
    return {"P3": f.inc.sum() - b.inc.sum(), "P4": f.coverage.sum() - b.coverage.sum(), "P5": f.inc.sum()}[q] / 200


for r in R["primary"]:
    if r["quantity"] in ("P1", "P3", "P4", "P5"):
        v = [p(d, r["quantity"], r["model"]) for d in runs]
        se = math.sqrt(19 / 20 * sum((x - sum(v[1:]) / 20) ** 2 for x in v[1:]))
        check(f"{r['quantity']} {r['model']}", v[0], r["estimate"])
        check(f"{r['quantity']} {r['model']} simultaneous upper", v[0] + t.ppf(1 - .05 / 24, 19) * se, r["hi_sim"], 1e-8)
print("mismatches:", bad)
sys.exit(bad > 0)
