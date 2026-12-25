"""Runs of src/feat.py and src/feat_sets.py on the confirm organisations -> results/feat/results.json with the locked verdicts. Fits nothing."""
import json
import sys

import numpy as np
import pandas as pd
from scipy import stats

from src.feat import COLS, GROUPS, SEEDS, fingerprint
from src.feat_data import OUT, WORK
from src.feat_sets import SETS

P = json.load(open("configs/feat_protocol.json"))
FAM, THR = P["family_columns"], P["family_threshold"]


def read(name, part, rows, key):
    d = pd.read_parquet(WORK / f"{name}.parquet")
    now = fingerprint()
    assert set(d.lock) == {now} or part == "dev" and {x[:12] for x in d.lock} == {now[:12]}, f"{name}: made with other code or protocol"
    assert len(d) == rows and not d.duplicated(key).any(), (name, len(d), rows)
    return d


def columns(d):
    """value, loss and excess over chance of every column, averaged over directions and seeds."""
    a = d[(d.arm == "split") & (d.tag != "incident")].groupby(["column", "who"])[["auc", "blank_auc", "within"]].mean().unstack()
    return pd.DataFrame({"value": a["auc"]["new"] - a["blank_auc"]["new"], "loss": a["auc"]["known"] - a["auc"]["new"], "new": a["auc"]["new"] - .5, "within": a["within"]["new"] - .5})


def contrasts(d, name):
    a = d.groupby(["set", "model", "arm"])[["auc", "exceed", "closed"]].mean().groupby(["set", "arm"]).mean()
    f = lambda s: pd.Series(dict(over=a.exceed[s, "new"], gap=a.exceed[s, "new"] - a.exceed[s, "same"], closed=a.closed[s, "new"], auc=a.auc[s, "new"]))  # noqa: E731
    return f(name) - f("full")


def interval(base, jack, size):
    """Delete-a-group jackknife; `size` quantities share the error of one family (half of 5%); size 0: pointwise 95%."""
    x = np.stack([j.reindex(base.index).to_numpy() for j in jack])
    se = np.sqrt((GROUPS - 1) / GROUPS * ((x - x.mean(0)) ** 2).sum(0))
    q = stats.t.ppf(1 - (.025 / size if size else .05) / 2, GROUPS - 1)
    return se, base.to_numpy() - q * se, base.to_numpy() + q * se, np.abs(x - base.to_numpy()).max(0)


def verdict(lo, hi):
    return "above" if lo > 0 else "below" if hi < 0 else "inconclusive"


def main(part):
    n, fits, name = len(COLS), P["fits"] if part == "confirm" else 40, P["chosen_set"]["name"]
    key = ["column", "seed", "arm", "who", "tag", "direction"]
    scan = read(f"scan_{part}", part, n * SEEDS * 16, key)
    jack = [columns(read(f"jack_{part}_{g}", part, n * SEEDS * 4, key)) for g in range(GROUPS)]
    base = columns(scan)
    out = dict(fingerprint=fingerprint(), part=part, columns=[], family=[], sets=[], threshold=[])
    split, late, inc = (scan[(scan.arm == a) & (scan.tag == t)] for a, t in (("split", "group"), ("time", "group"), ("split", "incident")))
    m, tm, gm = (z.groupby(["column", "who"])[["auc", "blank_auc", "within", "within_orgs", "unseen", "filled"]].mean().unstack() for z in (split, late, inc))
    iv = {k: interval(base[k], [j[k] for j in jack], 0) for k in base}
    for i, c in enumerate(base.index):
        out["columns"].append(dict(column=c, known=m["auc"]["known"][c], known_incident=gm["auc"]["known"][c], within_orgs=m["within_orgs"]["new"][c], new=m["auc"]["new"][c], filled_only=m["blank_auc"]["new"][c], known_later=tm["auc"]["known"][c], new_later=tm["auc"]["new"][c],
                                   within_known=m["within"]["known"][c], within_new=m["within"]["new"][c], unseen_known=m["unseen"]["known"][c], unseen_new=m["unseen"]["new"][c], filled=m["filled"]["new"][c],
                                   **{f"{k}_{e}": v[i] for k in ("value", "loss", "new", "within") for e, v in zip(("est", "se", "lo", "hi"), (base[k].to_numpy(), *iv[k][:3]), strict=True)}))
    for k in ("value", "loss"):
        b = base.loc[FAM["columns"], k]
        se, lo, hi, jump = interval(b, [j.loc[FAM["columns"], k] for j in jack], FAM["size"])
        out["family"] += [dict(quantity=k, column=c, estimate=b.iloc[i], se=se[i], lo=lo[i], hi=hi[i], max_jump=jump[i], verdict=verdict(lo[i], hi[i])) for i, c in enumerate(b.index)]
    allsets = {}
    for s in SETS:
        f = WORK / f"sets_{part}_{s.replace(' ', '_')}.parquet"
        allsets[s] = d = read(f.stem, part, fits * 3 * 5, ["seed", "model", "arm"])
        g = d.groupby(["arm", "model"])[["auc", "miss10", "missed", "exceed", "sd", "closed"]].mean()
        out["sets"] += [dict(set=s, arm=a, model="mean", **g.loc[a].mean()) for a in ("same", "group", "new", "shuffled", "random")] + [dict(set=s, arm=a, model=mo, **r) for (a, mo), r in g.iterrows()]
    b = contrasts(pd.concat([allsets["full"], allsets[name]]), name)
    jj = [contrasts(read(f"setsjack_{part}_{g}", part, 2 * fits * 3 * 4, ["set", "seed", "model", "arm"]), name) for g in range(GROUPS)]
    se, lo, hi, jump = interval(b, jj, THR["size"])
    out["threshold"] = [dict(quantity=k, estimate=b.iloc[i], se=se[i], lo=lo[i], hi=hi[i], max_jump=jump[i], verdict=verdict(lo[i], hi[i]), within_margin=bool(max(-lo[i], hi[i]) <= THR["margins"][k])) for i, k in enumerate(b.index)]
    who = json.loads((WORK / f"who_{part}.json").read_text())
    assert who["lock"][:12 if part == "dev" else None] == fingerprint()[:12 if part == "dev" else None]
    out["organisation_guess"] = pd.DataFrame(who["guess"]).groupby("columns")[["top1", "top1_org", "largest"]].mean().reset_index().to_dict("records")
    out["conflicts"] = who["conflicts"]
    (OUT / ("results.json" if part == "confirm" else f"{part}.json")).write_text(json.dumps(out, indent=1, default=float) + "\n")
    print(pd.DataFrame(out["family"]).round(3).to_string(), pd.DataFrame(out["threshold"]).round(4).to_string(), sep="\n")


if __name__ == "__main__":
    main(sys.argv[1])
