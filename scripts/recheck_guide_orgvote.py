"""Independent recomputation of results/guide_orgvote from the local row-level files; standard library only, no src import."""
import collections
import csv
import hashlib
import json
import random

R = json.load(open("results/guide_orgvote/results.json"))
P = json.load(open("configs/guide_orgvote_protocol.json"))
INC = {r["alert_id"]: r for r in csv.DictReader(open("data/interim/guide_orgvote/incidents.csv"))}
G = collections.defaultdict(list)
for r in csv.DictReader(open("data/interim/guide_orgvote/decisions.csv")):
    G[r["arm"], r["scheme"]].append(r)
assert len(G) == 10 and len(INC) == 1200
assert hashlib.sha256(json.dumps(sorted(INC)).encode()).hexdigest() == P["data"]["ids_sha256"]
n = 0

# fold assignment from the published rule
bearing = {r["org"] for r in INC.values() if r["label_tp"] == "True"}
fold = {}
for group in (bearing, {r["org"] for r in INC.values()} - bearing):
    for i, o in enumerate(sorted(group, key=lambda o: hashlib.sha256(f"42|{o}".encode()).hexdigest())):
        fold[o] = i % 5
assert hashlib.sha256(json.dumps(sorted(fold.items())).encode()).hexdigest() == P["allocation"]["assignment_sha256"]


def risks(rows):
    """rows: (org, tp, weight, closed)"""
    by = collections.defaultdict(list)
    for o, tp, _, c in rows:
        if tp:
            by[o].append(c)
    tp = [c for v in by.values() for c in v]
    return (sum(tp) / len(tp), sum(sum(v) / len(v) for v in by.values()) / len(by),
            sum(w for _, _, w, c in rows if c) / sum(w for _, _, w, _ in rows)), len(tp), len(by), sum(tp)


D = {}
for (arm, scheme), rows in G.items():
    assert [r["alert_id"] for r in rows] == list(INC)
    data = []
    for r in rows:
        i = INC[r["alert_id"]]
        assert r["org"] == i["org"] == r["alert_id"].split(":")[1].split("_")[0] and int(r["fold"]) == fold[r["org"]]
        assert int(r["tp"]) == (i["label_tp"] == "True") == (i["grade"] == "TruePositive")
        data.append((r["org"], int(r["tp"]), float(r["weight"]), float(r["score"]), float(r["threshold"]), int(r["closed"])))
    for f in range(5):
        cal = [d for d in data if fold[d[0]] != f]
        best = float("inf")
        for t in sorted({d[3] for d in cal if d[3] > float("-inf")}, reverse=True):
            (ri, ro, _), ntp, norg, _ = risks([(o, tp, w, s >= t) for o, tp, w, s, _, _ in cal])
            if (ri if scheme == "incident" else ro) > .05 + 1e-12:
                break
            assert (ntp if scheme == "incident" else norg) >= 20
            best = t
        assert all(d[4] == best for d in data if fold[d[0]] == f)
        n += 1
    assert all(d[5] == (d[3] >= d[4]) for d in data)
    D[arm, scheme] = [(o, tp, w, c) for o, tp, w, _, _, c in data]
    got, ntp, norg, k = risks(D[arm, scheme])
    want = R["table"][f"{arm}_{scheme}"]
    assert (ntp, norg, k, sum(d[3] for d in D[arm, scheme])) == (want["tp"], want["tp_orgs"], want["tp_closed"], want["closed"])
    assert all(abs(a - want[m]) < 1e-9 for a, m in zip(got, ("risk_incident", "risk_org", "coverage_weighted")))
    n += 1

# fixed-threshold paired organisation bootstrap with another generator
rng, worst = random.Random(7), 0
orgs = sorted(fold)
for arm in P["arms"]["primary"]:
    T = {o: [0.] * 8 for o in orgs}  # tp closed, share, weight closed for each scheme; then tp, weight
    size = collections.Counter(d[0] for d in D[arm, "incident"] if d[1])
    for j, scheme in enumerate(("incident", "org")):
        for o, tp, w, c in D[arm, scheme]:
            T[o][j * 3] += c * tp
            T[o][j * 3 + 1] += c * tp / size[o] if tp else 0
            T[o][j * 3 + 2] += c * w
            if not j:
                T[o][6] += tp
                T[o][7] += w
    L, B = list(T.values()), []
    for _ in range(4000):
        pick = rng.choices(L, k=len(L))
        s = [sum(c) for c in zip(*pick)]
        s.append(sum(v[6] > 0 for v in pick))
        B.append([(s[3 + i] - s[i]) / s[q] for i, q in enumerate((6, 8, 7))])
    for i, m in enumerate(("risk_incident", "risk_org", "coverage_weighted")):
        v = sorted(b[i] for b in B)
        worst = max(worst, *(abs(a - b) for a, b in zip((v[99], v[3899]), R["org_minus_incident"][arm][m]["ci95_fixed_thresholds"])))
        n += 1
assert worst < .006, worst
print("independent checks passed", n, "largest interval difference", round(worst, 4))
