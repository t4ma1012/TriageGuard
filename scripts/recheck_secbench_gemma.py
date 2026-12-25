"""Independent recomputation of results/secbench_gemma from raw labels and stored answers; standard library only, no src import.

Usage: python scripts/recheck_secbench_gemma.py [work_dir results_json]
"""
import collections
import csv
import json
import random
import sys

W, RES = sys.argv[1:] or ("data/interim/secbench_gemma", "results/secbench_gemma/results.json")
R = json.load(open(RES))
LAB = [r["Label"] == "Attack" for r in json.load(open("data/external/secalertbench/42a84889/secalertbench.json"))]
ARMS = ("full", "no_attack_type", "no_kill_chain", "no_both")
EFFECTS = dict(remove_attack_type=(-1, 1, 0, 0), remove_kill_chain=(-1, 0, 1, 0), remove_both=(-1, 0, 0, 1), interaction=(1, -1, -1, 1))
n, closed, order, tmpl = 0, {}, {}, {}


def answers(folder, part, arm):
    out = {}
    for j in map(json.loads, open(f"{folder}/{part}_{arm}.jsonl")):
        assert j["alert_id"] not in out
        out[j["alert_id"]] = -j["confidence"] if j["source"] == "llm" and not j["is_true_positive"] else float("inf")
    return out


D = collections.defaultdict(dict)
for r in csv.DictReader(open(f"{W}/decisions.csv")):
    D[r["part"], r["arm"]][r["alert_id"]] = r
for r in csv.DictReader(open("data/interim/secbench_alert5/ids.csv")):  # manifest of the Qwen3 study
    order.setdefault(r["part"], []).append(r["alert_id"])
    tmpl[r["alert_id"]] = r["template_id"]
for model, folder in (("gemma3", W), ("qwen3", "data/interim/secbench_alert5")):
    for arm in ARMS:
        cal, test = (answers(folder, part, arm) for part in ("cal", "test"))
        assert list(cal) == order["cal"] and list(test) == order["test"] and (len(cal), len(test)) == (704, 400)
        attacks = [s for i, s in cal.items() if LAB[int(i[4:])]]
        keep = [t for t in sorted({s for s in cal.values() if s < float("inf")})
                if sum(s <= t for s in attacks) <= .05 * len(attacks)]
        cut = keep[-1] if keep else float("-inf")
        for rule, limit in (("default", 0), ("calibrated", cut)):
            c = {i: s <= limit for i, s in test.items()}
            e = R["test_arms"][f"{model}_{rule}_{arm}"]
            assert (sum(c.values()), sum(v and LAB[int(i[4:])] for i, v in c.items())) == (e["closed"], e["attacks_closed"])
            assert e["attacks"] == 209 and e["n"] == 400
            closed[model, rule, arm] = c
            n += 1
        if model == "gemma3":
            for part, ans in (("cal", cal), ("test", test)):
                rows = D[part, arm]
                assert set(rows) == set(ans)
                for i, s in ans.items():
                    r = rows[i]
                    assert (float(r["score"]) == s or abs(float(r["score"]) - s) < 1e-9) and r["template_id"] == tmpl[i] and int(r["attack"]) == LAB[int(i[4:])]
                    assert int(r["closed_default"]) == (s < float("inf")) and int(r["closed_calibrated"]) == (s <= cut)
                n += 1

SIGNED = {}
for rule in ("default", "calibrated"):
    for e, w in EFFECTS.items():
        SIGNED[f"{rule} {e}"] = ({i: sum(k * closed["gemma3", rule, a][i] for k, a in zip(w, ARMS)) for i in order["test"]},
                                 R["effects"][f"gemma3_{rule}_{e}"])
    for a in ARMS:
        SIGNED[f"{rule} {a} gemma-qwen"] = ({i: closed["gemma3", rule, a][i] - closed["qwen3", rule, a][i] for i in order["test"]},
                                            R["gemma3_minus_qwen3"][f"{rule}_{a}"])
rng, worst = random.Random(7), 0
names = sorted({tmpl[i] for i in order["test"]})
picks = [rng.choices(range(len(names)), k=len(names)) for _ in range(3000)]
for label, (row, want) in SIGNED.items():
    T = {t: [0, 0, 0, 0] for t in names}
    for i, d in row.items():
        y = LAB[int(i[4:])]
        T[tmpl[i]] = [a + b for a, b in zip(T[tmpl[i]], (d, 1, d * y, y))]
    L = [T[t] for t in names]
    for j, m in ((0, "coverage"), (2, "attack_closure_share")):
        assert abs(sum(v[j] for v in L) / sum(v[j + 1] for v in L) - want[m]["diff"]) < 1e-9, label
        b = sorted(sum(L[k][j] for k in p) / sum(L[k][j + 1] for k in p) for p in picks)
        worst = max(worst, abs(b[74] - want[m]["ci95"][0]), abs(b[2924] - want[m]["ci95"][1]))
        n += 1
assert worst < .03, worst
print("independent checks passed", n, "largest interval difference", round(worst, 4))
