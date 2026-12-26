"""Runs of src/feat4.py -> results/feat4/{dev,results}.json. Fits nothing. `python -m src.feat4_report PART`; dev also evaluates the stopping gate."""
import json
import sys

import numpy as np
import pandas as pd
from scipy import stats

from src.feat2_report import shapley as shares
from src.feat4 import ALL, GROUPS, OUT, SUBSETS, WORK

FAMILY, CONFIRM_QUEUES, RULE = 3, 345, "rarity dm"
P = ["p5", "p10", "p20", "tenth"]


def shapley(v, chance):
    """Shares add up to the value of all five columns minus the level of a random order."""
    return shares(v - chance + .5, list(ALL))


def mean_ci(x, train=0., size=1):
    """Mean over queues; variance = spread between queues / number + part from the choice of training organisations; t(19)."""
    se = float(np.sqrt(np.var(x, ddof=1) / len(x) + train))
    q = stats.t.ppf(1 - .025 / size, GROUPS - 1)
    return dict(estimate=float(np.mean(x)), se=se, se_queues=float(np.std(x, ddof=1) / len(x) ** .5), se_training=float(train ** .5), lo=float(np.mean(x) - q * se), hi=float(np.mean(x) + q * se))


def report(part):
    d, d1 = (pd.read_parquet(WORK / f"scores_{part}{w}.parquet") for w in ("", "_1h"))
    r, r1 = (pd.read_parquet(WORK / f"rules_{part}_{w}.parquet").set_index(["rule", "org"]) for w in ("all", "1h"))
    assert len({*d.lock, *d1.lock, *r.lock, *r1.lock}) == 1
    full, cut = d[d["drop"] < 0], d[d["drop"] >= 0]
    q = full.groupby(["teacher", "subset", "org"])[P].mean()  # one number per queue: mean over models (and development fold seeds)
    one = lambda t, s, m="p10": q[m][t, s]  # noqa: E731
    jack = cut.groupby(["teacher", "subset", "drop"]).p10.mean()
    var = lambda x: float((GROUPS - 1) / GROUPS * ((x - x.mean()) ** 2).sum())  # noqa: E731
    main = {"expert-taught: five minus three columns": (one("expert10", ALL) - one("expert10", "cme"), var(jack["expert10", ALL] - jack["expert10", "cme"])),
            "grade-taught five columns minus random order": (one("grade", ALL) - r.p10["random"], var(jack["grade", ALL])),
            "rarity rule minus expert-taught five columns": (r.p10[RULE] - one("expert10", ALL), var(jack["expert10", ALL]))}
    out = dict(part=part, queues=int(full.org.nunique()), family=[])
    for k, (x, v) in main.items():
        c = mean_ci(x, v, FAMILY)
        out["family"].append(dict(quantity=k, **c, verdict="above" if c["lo"] > 0 else "below" if c["hi"] < 0 else "inconclusive", queues_up=float((x > 1e-9).mean()), queues_down=float((x < -1e-9).mean())))
    if part == "dev":
        half = {}
        for k, (x, v) in main.items():
            half[k] = float(stats.t.ppf(1 - .025 / FAMILY, GROUPS - 1) * np.sqrt(np.var(x, ddof=1) / CONFIRM_QUEUES + v))
        first = next(iter(main))
        out["gate"] = dict(limit=.05, expected_half_width=half, passed=half[first] <= .05)
    table = {f"rule: {k}": r.loc[k][P].mean() for k in ("random", "alert count", "rarest detector", "rarest title", "rarity d", "rarity t", "rarity dm", "rarity cme", "rarity tdcme", "customer grade itself")}
    table |= {f"{t}: {s}": q.loc[t, s].mean() for t in ("expert10", "grade") for s in ("e", "cme", ALL)} | {f"gradeq: {s}": q.loc["gradeq", s].mean() for s in ("cme", ALL)}
    out["table"] = {k: v.to_dict() for k, v in table.items()}
    q1 = d1.groupby(["teacher", "subset", "org"])[P].mean()
    out["first_hour"] = {f"{t}: {s}": q1.loc[t, s].mean().to_dict() for t in ("expert10", "grade") for s in ("cme", ALL)} | {f"rule: {k}": r1.loc[k][P].mean().to_dict() for k in ("random", RULE)}
    chance = r.p10["random"]
    ways = {t: q.p10[t].unstack("subset") for t in ("expert10", "grade")} | {"rarity": pd.DataFrame({s: r.p10[f"rarity {s}"] for s in SUBSETS})}
    out["shapley_p10"] = {}
    for t, v in ways.items():
        each = pd.DataFrame({g: shapley(v.loc[g], chance[g]) for g in v.index}).T  # the share is linear, so it exists per queue
        out["shapley_p10"][t] = {c: mean_ci(each[c]) for c in ALL} | dict(five_minus_three=mean_ci(v[ALL] - v["cme"]))
    out["five_minus_three_other_k"] = {t: {m: mean_ci(one(t, ALL, m) - one(t, "cme", m)) for m in P} for t in ("expert10", "grade")}
    by = full.groupby(["teacher", "model", "subset"]).p10.mean()
    out["by_model"] = {t: {m: dict(five=by[t, m, ALL], three=by[t, m, "cme"]) for m in ("svm", "lr", "xgb")} for t in ("expert10", "grade")}
    size = r.loc["random"].n
    third = pd.qcut(size, 3, labels=["small", "middle", "large"])
    out["by_queue_size"] = {str(k): dict(queues=len(g), n_min=int(size[g].min()), n_max=int(size[g].max()), random=chance[g].mean(), rule=r.p10[RULE][g].mean(), **{f"{t} {s}": one(t, s)[g].mean() for t in ("expert10", "grade") for s in ("cme", ALL)}) for k, g in size.groupby(third, observed=True).groups.items()}
    u = pd.read_parquet(WORK / f"queue_{part}.parquet").assign(top=lambda x: x["rank"] <= 10)
    by = u.groupby(["org", "top"])[["tp", "new"]].mean().unstack()
    out["picks"] = {f"{c} among {'picks' if t else 'the rest'}": float(by[c][t].mean()) for c in ("tp", "new") for t in (True, False)}
    OUT.mkdir(exist_ok=True)
    (OUT / ("dev.json" if part == "dev" else "results.json")).write_text(json.dumps(out, indent=1) + "\n")
    return out


if __name__ == "__main__":
    x = report(sys.argv[1])
    print(pd.DataFrame(x["family"]).round(4).to_string(), x.get("gate"), pd.DataFrame(x["table"]).T.round(3).to_string(), pd.DataFrame(x["first_hour"]).T.round(3).to_string(), sep="\n")
    print(pd.DataFrame({t: {k: f"{v['estimate']:.3f} [{v['lo']:.3f}, {v['hi']:.3f}]" for k, v in s.items()} for t, s in x["shapley_p10"].items()}).to_string())
    print(json.dumps({k: x[k] for k in ("by_model", "by_queue_size", "picks")}, default=float))
