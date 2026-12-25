"""Per-split rows of src/linked.py -> results/linked/results.json with the locked contrasts and verdicts. Fits nothing."""
import hashlib
import json
from itertools import product

import numpy as np
import pandas as pd
from scipy import stats

from src.linked import fingerprint
from src.linked_data import OUT, WORK

P = json.load(open("configs/linked_protocol.json"))
G = P["jackknife_groups"]
CONTRASTS = {"link": ("same_group", "same_split"), "org": ("new_org", "same_group"), "total": ("new_org", "same_split")}  # total: not locked, added after the results
SOURCES = ("cred", "h1")


def domain(kind, fits):
    m = ("svm", "lr", "xgb")
    if kind == "scramble":
        return range(fits), m, range(P["scrambles"] + 1)
    return range(fits), range(P["described_resplits"]), m, ("same_split", "same_group", "new_org"), P["alphas"], ("rcps_inc", "crc_inc", "crc_org")


def load(source, name, fits):
    d = pd.read_parquet(WORK / f"{name}.parquet")
    assert set(d.lock) == {fingerprint(source)}, f"{name}: made with other code, protocol or data"
    if "kind" in d:
        p = d[d.kind == "primary"]
        assert len(p) == 9 * fits and len(p[["seed", "model", "arm"]].drop_duplicates()) == len(p) and set(p.seed) == set(range(fits)), name
        for kind, key, n in (("detail", ["seed", "resplit", "model", "arm", "alpha", "method"], 9 * len(P["alphas"]) * 3 * P["described_resplits"]), ("scramble", ["seed", "model", "scramble"], 3 * (P["scrambles"] + 1))):
            q = d[d.kind == kind]
            assert len(q) == (n * fits if name.startswith("main_") else 0) and not q.duplicated(key).any(), (name, kind)
            assert not len(q) or set(map(tuple, q[key].to_numpy())) == set(product(*domain(kind, fits))), (name, kind)  # exactly the planned keys
    else:
        assert len(d) == 9 * P["audit_fits"] and not d.duplicated(["seed", "model", "unit"]).any(), name
    return d


def shares(d):
    """{(arm, model or 'mean'): share of splits over budget} at the primary level."""
    d = d[d.kind == "primary"]
    s = d.groupby(["arm", "model"]).exceed.mean()
    return {**s.to_dict(), **{(a, "mean"): v for a, v in s.groupby("arm").mean().items()}}


def verdict(lo, hi, margin):
    """Direction first, then whether half of GUIDE's effect is excluded."""
    if lo > 0:
        return "replicated" if hi >= margin else "increase, smaller than half of GUIDE's"
    if hi < 0:
        return "reversed"
    return "not replicated" if hi < margin else "inconclusive"


def contrasts(source, full):
    jack = [shares(load(source, f"jack_{source}_{g}", P["fits"])) for g in range(G)]
    base, rows = shares(full), []
    for c, (a, b) in CONTRASTS.items():
        for m in ("mean", "svm", "lr", "xgb"):
            v = base[a, m] - base[b, m]
            x = np.array([j[a, m] - j[b, m] for j in jack])
            se = float(np.sqrt((G - 1) / G * ((x - x.mean()) ** 2).sum()))
            q = stats.t.ppf(1 - (.05 / P["family"] if m == "mean" and c != "total" else .05) / 2, G - 1)  # single models: and total: pointwise 95%
            rows.append(dict(source=source, contrast=c, model=m, estimate=v, se=se, lo=v - q * se, hi=v + q * se, max_jump=float(np.abs(x - v).max()),
                             **(dict(verdict=verdict(v - q * se, v + q * se, P["margin"][c])) if m == "mean" and c != "total" else {})))
    return rows


def permutation(full):
    """One-sided: does the true linking give more over-budget splits than linkings permuted within organisations?"""
    t = full[full.kind == "scramble"].groupby(["scramble", "model"]).exceed.mean().groupby("scramble").mean().sort_index().to_numpy()
    return dict(true=t[0], permuted_mean=t[1:].mean(), permuted_max=t[1:].max(), p=float((t >= t[0] - 1e-12).mean()))


def main():
    res = dict(fingerprint={}, primary_arms=[], contrasts=[], permutation={}, arms=[], sensitivity=[], audit=[])
    for s in SOURCES:
        d = load(s, f"main_{s}", P["fits"])
        res["fingerprint"][s] = fingerprint(s)
        if s == "cred":  # input of the no_scope runs; not in their fingerprint, recorded afterwards
            res["scope_file"] = hashlib.sha256((WORK / "scope_cred.npy").read_bytes()).hexdigest()[:16]
        res["primary_arms"] += d[d.kind == "primary"].groupby(["arm", "model"]).exceed.mean().reset_index().assign(source=s).to_dict("records")
        res["contrasts"] += contrasts(s, d)
        res["permutation"][s] = permutation(d)
        g = d[d.kind == "detail"].groupby(["arm", "model", "alpha", "method"])
        t = g[["inc", "org", "coverage", "exceed", "nothing", "cal_pos", "test_pos", "shared_org", "shared_group"]].mean().join(g.inc.quantile([.1, .9]).unstack().set_axis(["inc_q10", "inc_q90"], axis=1))
        res["arms"] += t.assign(source=s).reset_index().to_dict("records")
        for tag in P["sensitivity"][s]:
            e = load(s, f"sens_{s}_{tag}", P["sensitivity_fits"]).groupby("arm")[["exceed"]].mean()
            res["sensitivity"] += e.assign(source=s, setting=tag).reset_index().to_dict("records")
        a = load(s, f"audit_{s}", None).groupby(["unit", "model"])[["mean", "exceed", "sd", "units", "effective"]].mean()
        res["audit"] += a.assign(source=s).reset_index().to_dict("records")
    p = sorted((v["p"], s) for s, v in res["permutation"].items())  # Holm over the two sources
    adj = 0.
    for i, (v, s) in enumerate(p):
        adj = max(adj, min(1., v * (len(p) - i)))
        res["permutation"][s]["p_holm"] = adj
    (OUT / "results.json").write_text(json.dumps(res, indent=0, default=float) + "\n")
    print(pd.DataFrame(res["contrasts"]).round(3).to_string(), json.dumps(res["permutation"], indent=1, default=float))


if __name__ == "__main__":
    main()
