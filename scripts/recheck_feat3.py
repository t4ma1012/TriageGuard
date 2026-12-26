"""Second implementation of src/feat3*.py, from the raw rows of GUIDE: other tables, one organisation at a time, the correction solved in
the space of the columns instead of the incidents, AUCs by scikit-learn. Shares the hash draws and the chosen prior variances.
Usage: recheck_feat3.py PART [GROUP | jack]. Without GROUP: all runs with nothing deleted, every number of the report, all intervals from
the stored deletions. With GROUP: the same fits with that organisation group deleted. jack: the runs with all five columns for each of the
20 deletions, and from them the intervals and verdicts of the tested family. Exit 1 on any mismatch."""
import json
import sys
from collections import Counter
from itertools import permutations
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.special import expit
from scipy.stats import t as student
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

sys.path.insert(0, "scripts")
import recheck_feat2 as r2  # noqa: E402  the tables and models of the second implementation of round 4

PART, JACK = sys.argv[1], sys.argv[-1] == "jack"
DROP = int(sys.argv[2]) if len(sys.argv) > 2 and not JACK else -1
KS, NEW = (5, 10, 20, 50), Path("data/interim/feat3")
PRIOR = json.load(open("results/feat3/tune.json"))["chosen"]
MODELS = ("svm", "lr", "xgb")


def start():
    global INC, B, Y, ORG, FIRST, TEST
    INC, B, _ = r2.prepare()
    INC, Y, ORG = INC.reset_index(), INC.tp.to_numpy(float), INC.org.to_numpy()
    FIRST, TEST = {}, {}
    for g, d in INC.groupby("org"):
        if len(d) <= 50:
            continue
        d = d.sort_values(["t0", "key"])
        head, tail = d.iloc[:50], d.iloc[50:]
        tail = tail[(tail.t0 > head.t0.iloc[-1] + 3600) & ~tail.group.isin(set(head.group))]
        if len(tail):
            FIRST[g], TEST[g] = head.index.to_numpy(), tail.index.to_numpy()


def groups_again():
    """The alert-sharing groups, rebuilt from the raw rows by spreading the smallest key, and the gap between first and test incidents."""
    r = r2.pq.read_table(r2.OLD / "wide.parquet", columns=["OrgId", "IncidentId", "AlertId"]).to_pandas()
    r["key"] = r.OrgId.astype("int64") * 10 ** 8 + r.IncidentId
    r = r[r.key.isin(INC.key)].drop_duplicates()
    alert = r.OrgId.astype("int64") * 10 ** 10 + r.AlertId
    label = r.key.copy()
    while True:
        new = label.groupby(alert).transform("min").groupby(r.key).transform("min")
        if (new == label).all():
            break
        label = new
    mine = label.groupby(r.key).first().reindex(INC.key).to_numpy()
    pairs = pd.DataFrame(dict(a=mine, b=INC.group)).drop_duplicates()
    r2.check("alert groups: same partition", "a to b", pairs.a.duplicated().sum(), 0, 0), r2.check("alert groups: same partition", "b to a", pairs.b.duplicated().sum(), 0, 0)
    seen = alert.groupby(r.key).agg(set)
    for g in FIRST:
        head, tail = (set().union(*seen[INC.key[rows[g]]]) for rows in (FIRST, TEST))
        r2.check("alerts on both sides", g, len(head & tail), 0, 0)


def mode(z, off, y):
    """Penalised logistic coefficients (unit prior) by Newton's method in the space of the columns."""
    b, step = np.zeros(z.shape[1]), 1.
    loss = lambda b: np.logaddexp(0, off + z @ b).sum() - y @ (off + z @ b) + b @ b / 2  # noqa: E731
    now = loss(b)
    for _ in range(500):
        p = expit(off + z @ b)
        grad = z.T @ (p - y) + b
        if np.abs(grad).max() < 1e-9:
            break
        move = np.linalg.solve((z.T * (p * (1 - p))) @ z + np.eye(len(b)), grad)
        while step > 1e-9 and loss(b - step * move) > now + 1e-12:
            step /= 2
        b, step = b - step * move, min(1, 2 * step)
        now = loss(b)
    assert np.abs(z.T @ (expit(off + z @ b) - y) + b).max() < 1e-6, "a correction did not converge"
    return b


def design(x, rows, v0, v1):
    return np.c_[np.full(len(rows), v0 ** .5), x[rows].toarray().astype(float) * v1 ** .5]


def summary(score, orgs):
    """score: organisation -> scores of its test incidents"""
    y = np.concatenate([Y[TEST[g]] for g in orgs])
    s = np.round(np.concatenate([score[g] for g in orgs]), 9)
    inside = [roc_auc_score(Y[TEST[g]], np.round(score[g], 9)) for g in orgs if 5 <= Y[TEST[g]].sum() <= len(TEST[g]) - 5]
    return dict(auc=roc_auc_score(y, s), within=np.mean(inside), within_orgs=len(inside))


def last(c, g, k):
    """Grade of the latest of the first k incidents that shares a title (detector); otherwise the TP rate."""
    seen = {}
    for i in FIRST[g][:k]:
        seen |= dict.fromkeys(B[c][[i]].indices.tolist(), i)  # incidents come in time order
    order = {i: n for n, i in enumerate(FIRST[g][:k])}
    rate, out, x = (Y[FIRST[g][:k]].sum() + .5) / (k + 1), [], B[c][TEST[g]]
    for r in range(x.shape[0]):
        hit = [seen[v] for v in x.indices[x.indptr[r]:x.indptr[r + 1]].tolist() if v in seen]
        out.append(Y[max(hit, key=order.get)] if hit else rate)
    return np.array(out)


def one(a):
    seed, s, drop = a
    side, out = r2.org_draw(f"feat-org{seed}", INC.o) < .5, []
    keep = (INC.jack != drop).to_numpy()
    x = sparse.hstack([B[k] for k in (s or "tdcme")] + ([B["dt"]] if not s or {"t", "d"} <= set(s) else []), format="csr")
    bits = np.random.default_rng(99).random((x.shape[1], 3))
    _, at, code = np.unique(np.round(x @ bits, 8), axis=0, return_index=True, return_inverse=True)
    code = code.ravel()
    for direction, hf in enumerate((side, ~side)):
        tr, orgs = np.flatnonzero(hf & keep), [g for g in FIRST if not hf[FIRST[g][0]] and keep[FIRST[g][0]]]
        local = {}
        for g in orgs:
            m = x[FIRST[g]]
            c = np.unique(m.indices)
            local[g] = m[:, c], x[TEST[g]][:, c]
        put = lambda model, k, arm, score, orgs=orgs, direction=direction: out.append(dict(drop=drop, seed=seed, direction=direction, subset=s, model=model, k=k, arm=arm, **summary(score, orgs)))  # noqa: E731

        def adapted(f, k, arm, grades=None, local=local, orgs=orgs):
            v0, v1 = PRIOR[arm if arm in PRIOR else "full"]
            res = {}
            for g in orgs:
                y = Y[FIRST[g][:k]] if grades is None else grades[g]
                a_, b_ = (np.full((k, 1), v0 ** .5), np.full((len(TEST[g]), 1), v0 ** .5)) if arm == "level" else (design(local[g][0], np.arange(k), v0, v1), None)
                w = mode(a_, f[FIRST[g][:k]], y)
                res[g] = f[TEST[g]] + (b_ @ w if b_ is not None else v0 ** .5 * w[0] + local[g][1] @ (w[1:] * v1 ** .5))
            return res
        if not s:
            f, nothing = np.full(len(INC), np.log(Y[tr].mean() / (1 - Y[tr].mean()))), np.zeros(len(INC))
            for k in KS:
                put("", k, "level", adapted(f, k, "level")), put("", k, "local", adapted(nothing, k, "local"))
                for c in "td":
                    put("", k, f"last_{c}", {g: last(c, g, k) for g in orgs})
            continue
        col = np.asarray((x[tr] > 0).sum(0)).ravel() >= 20
        n = Counter(zip(code[tr].tolist(), Y[tr].tolist(), strict=True))
        cell = sorted(n)
        y, w, rows = np.array([v for _, v in cell]).astype(int), np.array([n[c] for c in cell], float), np.array([c for c, _ in cell])
        for model in MODELS:
            raw = r2.score(model, x[at[rows]][:, col], y, w, x[at][:, col]).astype(float)
            if model == "svm":
                m = LogisticRegression(C=1e6).fit(raw[rows][:, None], y, sample_weight=w)
                raw = m.decision_function(raw[:, None])
            f = raw[code]
            put(model, 0, "full", {g: f[TEST[g]] for g in orgs})
            for k in KS:
                put(model, k, "full", adapted(f, k, "full"))
                put(model, k, "level", adapted(f, k, "level"))
                if s == "tdcme":
                    put(model, k, "rate", adapted(f, k, "rate", {g: np.full(k, Y[FIRST[g][:k]].mean()) for g in orgs}))
                    draw = dict(zip(sorted(FIRST), np.random.default_rng([seed, k, 13]).random((len(FIRST), 50)), strict=True))  # the draws are shared
                    put(model, k, "shuffled", adapted(f, k, "shuffled", {g: Y[FIRST[g][np.argsort(draw[g][:k])]] for g in orgs}))
    return out


def compare(mine, first):
    m = mine.merge(first, on=["drop", "seed", "direction", "subset", "model", "k", "arm"], suffixes=("", "_"))
    assert len(m) == len(first) == len(mine)
    print(m.assign(gap=(m.auc - m.auc_).abs(), inside=(m.within - m.within_).abs()).groupby(["arm", "model"])[["gap", "inside"]].max().round(5).to_string())
    for r in m.itertuples():
        key, tol = (r.drop, r.seed, r.direction, r.subset, r.model, r.k, r.arm), 1e-9 if r.arm.startswith("last") else 1e-4 if r.model in ("", "xgb") else 2e-2  # linear solvers stop early: the order of the columns moves one SVM fit by up to .013
        r2.check(f"one fit, AUC: {r.arm}", key, r.auc, r.auc_, tol), r2.check(f"one fit, inside: {r.arm}", key, r.within, r.within_, 2 * tol), r2.check("organisations inside", key, r.within_orgs, r.within_orgs_, 0)


def family(d):
    """The four tested numbers from the runs with all five columns."""
    v = d[d.model.ne("") & d.subset.eq("tdcme")].groupby(["arm", "k"])[["auc", "within"]].mean()
    k = R["main_k"]
    return pd.Series({("auc", "level"): v.auc["level", k] - v.auc["full", 0], ("auc", "values"): v.auc["full", k] - v.auc["level", k],
                      ("auc", "over_rate"): v.auc["full", k] - v.auc["rate", k], ("within", "values"): v.within["full", k] - v.within["full", 0]})


def by_orders(v, empty):
    out = Counter()
    for p in permutations("tdcme"):
        before = empty
        for k in range(5):
            now = v["".join(c for c in "tdcme" if c in p[:k + 1])]
            out[p[k]] += (now - before) / 120
            before = now
    return out


def numbers(d):
    """Every number of the report, computed anew from a table of runs."""
    out, every = {}, "tdcme"
    for scope in ("", *MODELS):
        for m in ("auc", "within"):
            q = m + ("_" + scope if scope else "")
            z = d[d.model.eq(scope) if scope else d.model.ne("")]
            v = {k: g[m].mean() for k, g in z.groupby(["arm", "k", "subset"])}
            own = {k: g[m].mean() for k, g in d[d.model.eq("")].groupby(["arm", "k"])}
            for k in (0, *KS):
                full = {s: v["full", k, s] for a, j, s in v if a == "full" and j == k}
                empty = own["level", k] if k else .5
                now = by_orders(full, empty)
                out |= {(q, k, "value", s): a for s, a in full.items()} | {(q, k, "share", "rate alone"): empty - .5}
                for c in every:
                    out[q, k, "share", c] = now[c]
                if k:
                    add = by_orders({s: full[s] - v["level", k, s] for s in full}, 0.)
                    out |= {(q, k, "values_by", c): add[c] for c in every} | {(q, k, "values_diff", a + b): add[a] - add[b] for i, a in enumerate(every) for b in every[i + 1:]}
                    out |= {(q, k, "arm", "rate"): v["rate", k, every], (q, k, "gain", "over_rate"): full[every] - v["rate", k, every]}
                    top, base, lev, mix = full[every], v["full", 0, every], v["level", k, every], v["shuffled", k, every]
                    out |= {(q, k, "arm", "level"): lev, (q, k, "arm", "shuffled"): mix, (q, k, "gain", "total"): top - base, (q, k, "gain", "level"): lev - base, (q, k, "gain", "values"): top - lev, (q, k, "gain", "over_shuffled"): top - mix}
                    for a in ("local", "last_t", "last_d"):
                        out[q, k, "arm", a], out[q, k, "gain", f"over_{a}"] = own[a, k], top - own[a, k]
    return out


if __name__ == "__main__":
    results = Path(f"results/feat3/{'results' if PART == 'confirm' else 'dev'}.json")
    R = json.loads(results.read_text()) if results.exists() else None
    start()
    drops, subsets = (range(20), ["tdcme", ""]) if JACK else ([DROP], ["".join(c for k, c in enumerate("tdcme") if b >> k & 1) for b in range(32)])
    first = pd.concat([pd.read_parquet(NEW / f"fits_{PART}_{g}.parquet") for g in drops])
    first = first[first.subset.isin(subsets)]
    with Pool(3) as p:
        mine = pd.DataFrame([r for x in p.imap_unordered(one, [(k, s, g) for g in drops for s in sorted(subsets, key=len, reverse=True) for k in range(first.seed.max() + 1)]) for r in x])
    mine.to_parquet(NEW / f"recheck_{PART}_{'jack' if JACK else DROP}.parquet")
    compare(mine, first)
    if not JACK:
        groups_again()
    if JACK:
        whole = family(pd.read_parquet(NEW / f"recheck_{PART}_-1.parquet"))
        each = pd.DataFrame([family(mine[mine["drop"] == g]) for g in range(20)])
        half = student.ppf(1 - .025 / len(whole), 19) * np.sqrt(.95 * ((each - each.mean()) ** 2).sum())
        assert len(whole) == len(R["family"])
        for q in R["family"]:
            k = q["measure"], q["contrast"]
            for name, x in (("estimate", whole[k]), ("lo", whole[k] - half[k]), ("hi", whole[k] + half[k])):
                r2.check(f"family from new fits and new deletions: {name}", k, x, q[name], 1e-3)
            r2.check("verdict from new deletions", k, ("above" if whole[k] > half[k] else "below" if whole[k] < -half[k] else "inconclusive") == q["verdict"], 1, 0)
    elif DROP < 0:
        again, stored = numbers(mine), numbers(first)
        jack = pd.DataFrame([numbers(pd.read_parquet(NEW / f"fits_{PART}_{g}.parquet")) for g in range(20)])
        se = np.sqrt(.95 * ((jack - jack.mean()) ** 2).sum())
        for q in R["quantities"]:
            k = q["measure"], q["k"], q["quantity"], q["item"]
            r2.check("number from the stored runs", k, stored[k], q["estimate"], 1e-9)
            r2.check(f"number from new fits: {k[2]}", k, again[k], q["estimate"], 2e-3)
            for side, sign in (("lo", -1), ("hi", 1)):
                r2.check("interval", k, stored[k] + sign * student.ppf(.975, 19) * se[k], q[side], 1e-9)
        z = student.ppf(1 - .025 / len(R["family"]), 19)
        for q in R["family"]:
            k = q["measure"], q["k"], "gain", q["contrast"]
            r2.check("family", k, stored[k], q["estimate"], 1e-9)
            for side, sign in (("lo", -1), ("hi", 1)):
                r2.check("family interval", k, stored[k] + sign * z * se[k], q[side], 1e-9)
            verdict = "above" if stored[k] - z * se[k] > 0 else "below" if stored[k] + z * se[k] < 0 else "inconclusive"
            r2.check("verdict", k, verdict == q["verdict"], 1, 0)
        z = student.ppf(1 - .025 / 20, 19)
        for m, want in R["order_of_gains"].items():  # how many columns certainly gain more, or less
            for c, name in r2.COLS.items():
                gap = {}
                for o in set("tdcme") - {c}:
                    k = (m, R["main_k"], "values_diff", c + o if "tdcme".index(c) < "tdcme".index(o) else o + c)
                    sign = 1 if k[3][0] == c else -1
                    gap[o] = sign * stored[k], z * se[k]
                r2.check("order of gains", (m, name), 1 + sum(a + b < 0 for a, b in gap.values()), want[name]["lowest"], 0)
                r2.check("order of gains", (m, name), 5 - sum(a - b > 0 for a, b in gap.values()), want[name]["highest"], 0)
                r2.check("order of gains", (m, name), 1 + sum(a < 0 for a, b in gap.values()), want[name]["rank"], 0)
        assert len(again) == len(R["quantities"])
    print({k: float(f"{v:.2g}") for k, v in r2.worst.items()})
    print(r2.n_checks, "checks,", r2.bad, "beyond tolerance")
    sys.exit(r2.bad > 0)
