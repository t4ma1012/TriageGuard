"""Runs of src/feat2*.py -> results/feat2/{dev,results}.json. Fits nothing.

report PART            tables, intervals, rank ranges and verdicts
width                  chance of a conclusive interval on the confirm part, from the development jackknife -> results/feat2/width.json
labs                   Rieger-178 and AIT-ADS -> results/feat2/labs.json
"""
import json
import sys
from itertools import combinations
from math import factorial

import numpy as np
import pandas as pd
from scipy import stats

from src.feat import GROUPS, MODEL, SEEDS
from src.feat2 import EXTRA, LETTER, OUT, OWN, SHUFFLED, SUBSETS, WORK, fingerprint
from src.feat2_values import STATES, additive, name
from src.orgrisk import MODELS

ALL = "tdcme"
FAMILY = 10  # five shares at new organisations and five differences known minus new


def shapley(v, players):
    """Shapley values of `v` (index: subsets written in the order of ALL; the empty set is worth 0.5). A player may hold several columns."""
    look = lambda s: v["".join(c for c in ALL if any(c in p for p in s))] if s else .5  # noqa: E731
    n, out = len(players), {}
    for p in players:
        rest = [q for q in players if q != p]
        out[p] = sum(factorial(k) * factorial(n - k - 1) / factorial(n) * (look((*s, p)) - look(s)) for k in range(n) for s in combinations(rest, k))
    return pd.Series(out)


def interval(est, jack, size=1):
    """Delete-a-group jackknife with t(19); `size` quantities share a 5% error (Bonferroni)."""
    x = np.array(jack, float)
    se = est * 0 + np.sqrt((GROUPS - 1) / GROUPS * ((x - x.mean(0)) ** 2).sum(0))  # keeps the labels of est
    q = stats.t.ppf(1 - .025 / size, GROUPS - 1)
    return se, est - q * se, est + q * se


def rank_range(lo):
    """Ranks not ruled out: `lo` holds simultaneous lower limits of row minus column."""
    n = len(lo)
    return {c: (1 + int(sum(lo.loc[k, c] > 0 for k in lo if k != c)), n - int(sum(lo.loc[c, k] > 0 for k in lo if k != c))) for c in lo}


def read(name, rows, key):
    d = pd.read_parquet(WORK / f"{name}.parquet")
    now = fingerprint()
    assert set(d.lock) == {now} or "_dev" in name and {x[:12] for x in d.lock} == {now[:12]}, f"{name}: made with other code or protocol"
    assert len(d) == rows and not d.duplicated(key).any(), (name, len(d), rows)
    return d


KEY = ["drop", "seed", "subset", "direction", "model", "who", "shuffled"]


def quantities(d):
    """Every number that gets a jackknife interval, as one flat Series: (scope, who, quantity, item)."""
    out = {}
    plain = d[d.shuffled == ""]
    for scope, names in (("mean", MODELS), *((m, (m,)) for m in MODELS)):
        a = plain[plain.model.isin(names)].groupby(["who", "subset"])[["auc", "within"]].mean()
        s = d[d.model.isin(names) & (d.shuffled != "")].groupby(["who", "shuffled"]).auc.mean()
        for who in ("known", "new"):
            v = a.auc[who]
            out |= {(scope, who, "auc", k): x for k, x in v.items()}
            out |= {(scope, who, "shapley", k): x for k, x in shapley(v, list(ALL)).items()}
            out |= {(scope, who, "grouped", k): x for k, x in shapley(v, ["td", "c", "m", "e"]).items()}
            out |= {(scope, who, "within", k): x for k, x in shapley(a.within[who], list(ALL)).items()}
            out |= {(scope, who, "within_auc", k): x for k, x in a.within[who].items()}
            out |= {(scope, who, "left_out", k): v[ALL] - v["".join(c for c in ALL if c not in k)] for k in SHUFFLED}
            if len(s):
                out |= {(scope, who, "shuffled", k): v[ALL] - s[who][k] for k in SHUFFLED}
            if EXTRA[1] in v:
                out[scope, who, "own_added", "o"] = v[EXTRA[1]] - v[ALL]
        for q in ("shapley", "grouped", "within", "left_out", "shuffled"):
            out |= {(scope, "loss", q, i): out[scope, "known", q, i] - out[scope, "new", q, i] for (s_, w, q_, i) in list(out) if (s_, w, q_) == (scope, "known", q)}
        for who in ("known", "new"):
            out |= {(scope, who, "shapley_diff", a_ + b): out[scope, who, "shapley", a_] - out[scope, who, "shapley", b] for a_, b in combinations(ALL, 2)}
    return pd.Series(out).sort_index()


def ranks(est, lo, hi, who, scope="mean"):
    t = pd.DataFrame(0., list(ALL), list(ALL))
    for a, b in combinations(ALL, 2):
        t.loc[a, b], t.loc[b, a] = lo[scope, who, "shapley_diff", a + b], -hi[scope, who, "shapley_diff", a + b]
    order = est[scope, who, "shapley"].rank(ascending=False).astype(int)
    return {LETTER[c]: dict(rank=int(order[c]), lowest=r[0], highest=r[1]) for c, r in rank_range(t).items()}


def report(part):
    seeds = json.load(open("configs/feat2_protocol.json"))["seeds"] if part == "confirm" else 5
    n = seeds * 2 * 3 * 2 * (len(SUBSETS) + len(EXTRA) + len(SHUFFLED))
    runs = {g: quantities(read(f"fits_{part}_{g}", n, KEY)) for g in range(-1, GROUPS)}
    est, jack = runs[-1], [runs[g].reindex(runs[-1].index) for g in range(GROUPS)]
    se, lo, hi = interval(est, jack)
    out = dict(fingerprint=fingerprint(), part=part, seeds=seeds, family=[], ranks={}, quantities=[])
    for q in ("new", "loss"):
        s_, l_, h_ = interval(est["mean", q, "shapley"], [j["mean", q, "shapley"] for j in jack], FAMILY)
        for c in ALL:
            x = [j["mean", q, "shapley", c] for j in jack]
            out["family"].append(dict(quantity=q, column=LETTER[c], estimate=est["mean", q, "shapley", c], se=s_[c], lo=l_[c], hi=h_[c], max_jump=max(abs(v - est["mean", q, "shapley", c]) for v in x),
                                      verdict="above" if l_[c] > 0 else "below" if h_[c] < 0 else "inconclusive"))
    _, l20, h20 = interval(est, jack, 20)  # ten pairs of columns, known and new together
    out["ranks"] = {who: ranks(est, l20, h20, who) for who in ("known", "new")}
    out["quantities"] = [dict(scope=k[0], who=k[1], quantity=k[2], item=k[3], estimate=est[k], se=se[k], lo=lo[k], hi=hi[k]) for k in est.index]
    for stage in ("base", "later"):
        b = read(f"{stage}_{part}", seeds * 2 * 3 * 2 * len(SUBSETS), KEY)
        q, each = quantities(b), [quantities(x) for _, x in b.groupby("seed")]
        out[stage] = {who: {LETTER[c]: q["mean", who, "shapley", c] for c in ALL} | {"all": q["mean", who, "auc", ALL], "all_range": [min(e["mean", who, "auc", ALL] for e in each), max(e["mean", who, "auc", ALL] for e in each)]} for who in ("known", "new")}
    # single columns and own-history features, one at a time
    p = read(f"parts_{part}", (GROUPS + 1) * SEEDS * 5 * 2, ["column", "seed", "drop", "direction"])
    p = p.groupby(["drop", "column"])[[*map(name, STATES), "level_only"]].mean()
    p = pd.DataFrame({k: dict(known=a[name(STATES[0])], new=a[name(STATES[-1])], loss=a[name(STATES[0])] - a[name(STATES[-1])], level_only=a.level_only, **additive({z: a[name(z)] for z in STATES})) for k, a in p.iterrows()}).T
    s_, l_, h_ = interval(p.loc[-1], [p.loc[g] for g in range(GROUPS)])
    out["loss_parts"] = [dict(column=c, **p.loc[-1].loc[c], **{f"{k}_ci": [l_.loc[c, k], h_.loc[c, k]] for k in ("unseen", "level", "grading", "loss")}) for c in MODEL]
    w = read(f"single_{part}", (GROUPS + 1) * SEEDS * 4 * (len(OWN) + 5), ["drop", "column", "seed", "direction", "who"])
    a = w.groupby(["drop", "who", "column"])[["auc", "blank_auc", "within"]].mean()
    single = lambda g: pd.DataFrame({"known": a.auc[g, "known"], "new": a.auc[g, "new"], "within_new": a.within[g, "new"]})  # noqa: E731
    s_, l_, h_ = interval(single(-1), [single(g) for g in range(GROUPS)])
    out["single"] = [dict(column=c, **single(-1).loc[c], **{f"{k}_ci": [l_.loc[c, k], h_.loc[c, k]] for k in l_}) for c in single(-1).sort_values("new", ascending=False).index]
    out |= {k: v for k, v in json.loads((WORK / f"values_{part}.json").read_text()).items() if k != "lock"}
    (OUT / ("results.json" if part == "confirm" else "dev.json")).write_text(json.dumps(out, indent=1, default=float) + "\n")
    print(pd.DataFrame(out["family"]).round(3).to_string())
    print(json.dumps(out["ranks"]))
    print(est["mean"].unstack().loc[lambda t: t.index.get_level_values(1).isin(["shapley", "grouped", "within", "left_out", "shuffled", "own_added"])].round(3).dropna(axis=1, how="all").to_string())
    print(pd.DataFrame(out["loss_parts"]).round(3).to_string(), pd.DataFrame(out["single"]).round(3).to_string(), json.dumps([out["base"], out["later"]], default=float), sep="\n")


def width(draws=20000):
    """If the truth were the development estimate and the standard error the development one times 0.5, 0.65 or 1: chance that the interval excludes 0."""
    d, rng, out = json.load(open(OUT / "dev.json")), np.random.default_rng(0), []
    q = stats.t.ppf(1 - .025 / FAMILY, GROUPS - 1)
    for r in d["family"]:
        for shrink in (.5, .65, 1.):
            se = r["se"] * shrink
            e, s = r["estimate"] + se * rng.standard_normal(draws), se * np.sqrt(rng.chisquare(GROUPS - 1, draws) / (GROUPS - 1))
            out.append(dict(quantity=r["quantity"], column=r["column"], development=r["estimate"], shrink=shrink, half_width=q * se, excludes_zero=float((np.abs(e) > q * s).mean())))
    (OUT / "width.json").write_text(json.dumps(out, indent=1) + "\n")
    print(pd.DataFrame(out).round(3).to_string())


def labs():
    from src.feat2_labs import NAMES
    n = len(NAMES)
    key = lambda s: "".join(map(str, sorted(s)))  # noqa: E731

    def shap(v):
        return {NAMES[j]: float(sum(factorial(k) * factorial(n - k - 1) / factorial(n) * (v[key((*s, j))] - (v[key(s)] if s else .5)) for k in range(n) for s in combinations([i for i in range(n) if i != j], k))) for j in range(n)}
    out = {}
    for name in ("rieger", "ait"):
        d = pd.read_parquet(WORK / f"labs_{name}.parquet")
        about = json.loads((WORK / f"labs_{name}_words.json").read_text())
        r = {k: about[k] for k in ("alerts", "tp", "tokens", "words")} | dict(arms={})
        full = key(range(n))
        for arm, g in d.groupby("arm"):
            v = g.groupby("subset").auc.mean()
            unit = "unit" if name == "ait" else "repeat"
            each = {u: shap(x.groupby("subset").auc.mean()) for u, x in g.groupby(unit)}
            by = {m: shap(x.groupby("subset").auc.mean()) for m, x in g.groupby("model")}
            r["arms"][arm] = dict(auc=v[full], shapley=shap(v), alone={NAMES[j]: v[str(j)] for j in range(n)}, left_out={NAMES[j]: v[full] - v[key(set(range(n)) - {j})] for j in range(n)}, by_model=by, by_unit={str(k): x for k, x in each.items()},
                                  range={g_: [min(x[g_] for x in each.values()), max(x[g_] for x in each.values())] for g_ in NAMES})
        out[name] = r
        print(name, r["alerts"], r["tp"], pd.DataFrame({(a, q): r["arms"][a][q] for a in ("known", "new") for q in ("shapley", "alone", "left_out")}).round(3).to_string(), {a: round(r["arms"][a]["auc"], 3) for a in r["arms"]}, sep="\n")
    (OUT / "labs.json").write_text(json.dumps(out, indent=1, default=float) + "\n")


if __name__ == "__main__":
    dict(report=lambda: report(sys.argv[2]), width=width, labs=labs)[sys.argv[1]]()
