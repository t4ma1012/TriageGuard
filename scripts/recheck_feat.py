"""Second implementation of the main numbers of src/feat*.py from the raw rows. Shares only hash draws and the stored feature matrix.
Exit 1 on any mismatch. Usage: recheck_feat.py [confirm|dev]"""
import json
import math
import sys
from hashlib import blake2b
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import sparse
from scipy.stats import binom, t
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

PART = sys.argv[1] if len(sys.argv) > 1 else "confirm"
W, O = Path("data/interim/feat"), Path("data/interim/orgrisk")
R = json.load(open("results/feat/results.json" if PART == "confirm" else "results/feat/dev.json"))
P, CARD = json.load(open("configs/feat_protocol.json")), {c["column"]: c for c in json.load(open("results/feat/card.json"))["columns"]}
FIVE = P["family_columns"]["columns"]
bad = 0


def check(name, got, want, tol=1e-9):
    global bad
    ok = abs(got - want) <= tol
    bad += not ok
    print("ok  " if ok else "FAIL", name, round(float(got), 6), round(float(want), 6))


def h(s):
    return int.from_bytes(blake2b(s.encode(), digest_size=8).digest(), "big")


def org_draw(tag, codes):
    return {c: h(f"{tag}|{c}") / 2 ** 64 for c in set(codes.tolist())}


def key_draw(tag, key):
    z = key.astype("uint64") + np.uint64(int(h(f"{tag}|rows") / 2 ** 64 * 2 ** 63))
    z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
    z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    return (z ^ (z >> np.uint64(31))) / 2 ** 64


# card, from the raw columns
for c in ("AlertTitle", "DetectorId", "IpAddress", "AccountUpn", "City"):
    d = pq.read_table(W / "wide.parquet", columns=["OrgId", c]).to_pandas()
    n = len(d)
    if c in ("IpAddress", "AccountUpn", "City"):
        d = d[d[c] != d[c].max()]  # the largest code stands for blank
    k = d.groupby(c).OrgId.nunique()
    check(f"card {c} filled", len(d) / n, CARD[c]["filled"])
    check(f"card {c} values in one organisation", (k == 1).mean(), CARD[c]["one_org_values"])
    check(f"card {c} rows of such values", d[c].isin(k.index[k == 1]).mean(), CARD[c]["one_org_rows"])

inc = pd.read_parquet(O / "inc_1h.parquet", columns=["org", "incident", "t0", "grade", "text"])
inc["o"] = inc.org.rank(method="dense").astype(int) - 1
u = org_draw("orgrisk-dev", np.unique(inc.org))
inc = inc[(inc.org.map(u) < .3) == (PART == "dev")].reset_index()
inc["tp"], inc["key"], inc["group"] = inc.grade == "TruePositive", inc.org.astype("int64") * 10 ** 8 + inc.incident, np.load(W / f"group_{PART}.npy")
print(len(inc), "incidents", inc.org.nunique(), "organisations")

# the five tested columns: values straight from the rows
rows = pq.read_table(W / "wide.parquet", columns=["OrgId", "IncidentId", "Timestamp", *FIVE]).to_pandas()
rows["key"] = rows.OrgId.astype("int64") * 10 ** 8 + rows.IncidentId
rows = rows[rows.key.isin(inc.key)]
ts = pd.to_datetime(rows.Timestamp, utc=True, format="ISO8601")
rows = rows[(ts - ts.groupby(rows.key).transform("min")).dt.total_seconds() <= 3600]
est = {}
for c in FIVE:
    e = rows[["key", c]].drop_duplicates().dropna()
    if c == "MitreTechniques":
        e = e.assign(**{c: e[c].astype(str).str.split(";")}).explode(c)
        e = e[e[c] != ""].drop_duplicates()
    e = e.merge(inc[["key", "tp"]], on="key").rename(columns={c: "v"})
    has = inc.key.isin(e.key)
    q = {k: [] for k in ("known", "new", "flat")}
    for seed in range(10):
        side = inc.o.map(org_draw(f"feat-org{seed}", inc.o.unique())) < .5
        half = pd.Series(key_draw(f"feat-half{seed}", inc.group.to_numpy()) < .5)
        test = ~half & inc.org.isin(inc.org[half])
        for a in (side, ~side):
            tr = inc[half & a]
            f, base = has[half & a], tr.tp.mean()
            r1, r0 = (tr.tp[f].sum() + base) / (f.sum() + 1), (tr.tp[~f].sum() + base) / ((~f).sum() + 1)
            g = e[e.key.isin(tr.key)].groupby("v").tp.agg(["sum", "size"])
            score = e.v.astype(object).map((g["sum"] + 10 * r1) / (g["size"] + 10)).astype(float).fillna(r1).groupby(e.key).mean().round(11)
            s = inc.key.map(score).fillna(r0).round(11)
            flat = pd.Series(np.where(has, r1, r0))
            for k, z, who in (("known", s, a), ("new", s, ~a), ("flat", flat, ~a)):
                q[k].append(roc_auc_score(inc.tp[test & who], z[test & who]))
    est[c] = {k: np.mean(v) for k, v in q.items()}
for r in R["family"]:
    e = est[r["column"]]
    check(f"{r['quantity']} {r['column']}", e["new"] - e["flat"] if r["quantity"] == "value" else e["known"] - e["new"], r["estimate"], 1e-5)

# jackknife of one tested quantity per column, from the stored per-group runs
for r in R["family"]:
    x = []
    for g in range(20):
        d = pd.read_parquet(W / f"jack_{PART}_{g}.parquet").query("column == @r['column']").groupby("who")[["auc", "blank_auc"]].mean()
        x.append(d.auc["new"] - d.blank_auc["new"] if r["quantity"] == "value" else d.auc["known"] - d.auc["new"])
    m = sum(x) / 20
    se = math.sqrt(.95 * sum((v - m) ** 2 for v in x))
    check(f"interval {r['quantity']} {r['column']}", r["estimate"] - t.ppf(1 - .025 / 20, 19) * se, r["lo"], 1e-9)

# identical inputs with other grades
g = inc.groupby("text").tp.agg(["sum", "size"])
io, ii = inc.join(g, on="text"), inc.groupby(["text", "org"]).tp.agg(["sum", "size"])
io = io.join(ii, on=["text", "org"], rsuffix="_in")
n_in, n_out = io["size_in"] - 1, io["size"] - io["size_in"]
ok = (n_in > 0) & (n_out > 0)
p_in, p_out = (io["sum_in"] - io.tp) / n_in, (io["sum"] - io["sum_in"]) / n_out
check("grade clash, same organisation", np.where(io.tp, 1 - p_in, p_in)[ok].mean(), R["conflicts"]["clash_same_org"])
check("grade clash, other organisation", np.where(io.tp, 1 - p_out, p_out)[ok].mean(), R["conflicts"]["clash_other_org"])

# threshold study: logistic regression on the paper's columns and on the chosen set, first fits, everything after the matrix rewritten
if PART == "confirm":
    names = np.array([v.split("=")[0] for v in json.loads((O / "vocab_1h.json").read_text())])
    X = sparse.load_npz(O / "X_1h.npz").tocsr()
    chosen = P["chosen_set"]["name"]
    blocks = {"full": ["d", "t", "dt", "c", "m", "e"], "no detector": ["t", "c", "m", "e"], "no rule codes": ["c", "m", "e"], "only title": ["t"], "title, technique, entity type": ["t", "m", "e"]}
    everyone = pd.read_parquet(O / "inc_1h.parquet", columns=["org"]).org
    outside = np.flatnonzero(everyone.map(u).to_numpy() < .3)
    for s in ["full"] + [chosen] * (chosen in blocks):
        kept = pd.read_parquet(W / f"sets_confirm_{s.replace(' ', '_')}.parquet").query("model == 'lr'").set_index(["seed", "arm"])
        Z = X[:, np.isin(names, blocks[s])]
        A, G = Z[inc["index"].to_numpy()], Z[outside]
        for seed in range(2):
            fit = (inc.o.map(org_draw(f"split{seed}", inc.o.unique())) < .4).to_numpy()
            col = np.asarray((A[fit] > 0).sum(0)).ravel() >= 20
            # identical rows are grouped before fitting, as the stored runs did; the optimum does not depend on it, the solver path does slightly
            rw = np.round(A @ np.random.default_rng(0).random((A.shape[1], 2)), 9)
            _, first, code = np.unique(rw, axis=0, return_index=True, return_inverse=True)
            w = pd.DataFrame(dict(c=code.ravel()[fit], y=inc.tp[fit].to_numpy())).value_counts().sort_index().reset_index()
            m = LogisticRegression(C=1., solver="liblinear").fit(A[first[w.c]][:, col], w.y, sample_weight=w["count"].astype(float))
            sc, gs = m.decision_function(A[:, col]), np.sort(m.decision_function(G[:, col]))
            y = inc.tp.to_numpy()
            check(f"{s} seed {seed} AUC", roc_auc_score(y[~fit], np.round(sc[~fit], 9)), kept.loc[(seed, "new")].auc, 1e-4)
            ladder = np.unique(gs[np.minimum(np.ceil(np.r_[np.linspace(0, .1, 200, endpoint=False), np.linspace(.1, 1, 300)] * len(gs) - 1e-6).astype(int) - 1, len(gs) - 1).clip(0)])
            for arm, key in (("same", inc.key), ("new", inc.org.astype("int64") + 1)):
                over, miss = [], []
                for k in range(10):
                    cal = key_draw(f"half{seed}-{k}", key.to_numpy()) < .5
                    c, v = sc[~fit & cal & y], sc[~fit & ~cal & y]
                    level = None
                    for z in ladder:
                        if binom.cdf((c <= z).sum(), len(c), .05) > .1:
                            break
                        level = z
                    miss.append(0. if level is None else (v <= level).mean())
                    over.append(miss[-1] > .05 + 1e-9)
                check(f"{s} seed {seed} {arm} missed", np.mean(miss), kept.loc[(seed, arm)].missed, 2e-3)
                check(f"{s} seed {seed} {arm} over budget", np.mean(over), kept.loc[(seed, arm)].exceed, .1 + 1e-9)
print("mismatches:", bad)
sys.exit(bad > 0)
