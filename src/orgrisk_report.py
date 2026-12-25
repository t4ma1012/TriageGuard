"""Aggregate the confirmatory runs -> results/orgrisk/results.json. No model is fitted here."""
import json

import numpy as np
import pandas as pd
from scipy import stats

from src import orgrisk as o

P = json.load(open("configs/orgrisk_protocol.json"))
G, FIX = P["jackknife_groups"], P["fix"]
METRICS = ["inc", "org", "cap", "coverage", "over5", "p95", "worst"]


def primary(d):
    """{(quantity, model): value} from one run (full data or one group deleted)."""
    out = {}
    a = d[(d.alpha == .05)]
    arm = a[(a.method == "rcps_inc") & a.arm.isin(["same_org", "new_org"])]
    s = a[(a.arm == "shadow") & (a.days == FIX["days"]) & (a.method == FIX["method"])]
    fix, base = s[(s["mode"] == FIX["mode"]) & (s.balanced == FIX["org_balanced"])], s[(s["mode"] == "none") & (s.balanced == 0)]
    for m in o.MODELS:
        x = {k: g for k, g in arm[arm.model == m].groupby("arm")}
        f, b = fix[fix.model == m], base[base.model == m]
        out["P1", m] = x["new_org"].inc.mean() - x["same_org"].inc.mean()
        out["P3", m] = f.inc.mean() - b.inc.mean()
        out["P4", m] = f.coverage.mean() - b.coverage.mean()
        out["P5", m] = f.inc.mean()
        for k in ("same_org", "new_org"):
            out[f"mean_{k}", m] = x[k].inc.mean()
            out[f"exceed_{k}", m] = (x[k].inc > .05 + o.EPS).mean()
        out["exceed_diff", m] = out["exceed_new_org", m] - out["exceed_same_org", m]
        out["fix_org", m], out["fix_cap", m] = f.org.mean(), f.cap.mean()
        out["fix_coverage", m], out["base_coverage", m], out["base_inc", m] = f.coverage.mean(), b.coverage.mean(), b.inc.mean()
        out["total_vs_day0", m] = f.coverage_total.mean() - b.coverage_day0.mean()
        out["fix_total", m], out["base_day0", m] = f.coverage_total.mean(), b.coverage_day0.mean()
        out["fix_over5", m], out["base_over5", m] = f.over5.mean(), b.over5.mean()
    return out


def bound():
    """Proposition 1 at the scale of the new_org calibration sets (30% of the confirm organisations, the largest admitted)."""
    d = o.Data()
    n = np.bincount(d.org[d.y], minlength=d.n_org)
    n = n[n > 0]
    j, mu = round(.3 * len(n)), float(n.mean())
    out = dict(j=j, mean_tp=mu, tp_orgs=len(n), tp=int(n.sum()), incidents=len(d.y), organisations=d.n_org, largest=int(n.max()),
               top10=float(np.sort(n)[-10:].sum() / n.sum()), effective=float(n.sum() ** 2 / (n ** 2).sum()))
    out["rows"] = [dict(alpha=a, biggest=int(b), bound=o.closing_bound(j, mu, b, a, o.DELTA),
                        j_needed=float(np.log(1 / o.DELTA) / np.log1p(a * mu / ((1 - a) * b))))
                   for a in o.ALPHAS for b in (500, 1000, 2000, 5000, n.max())]
    return out


def records(g):
    return json.loads(g.round(5).reset_index().to_json(orient="records"))


def main():
    d = pd.read_parquet(o.WORK / "main.parquet")
    full = primary(d)
    jack = [primary(pd.read_parquet(o.WORK / f"jack_{g}.parquet")) for g in range(G)]
    sim = 1 - .05 / (2 * 12)
    est = []
    for k, v in full.items():
        x = np.array([j[k] for j in jack])
        se = float(np.sqrt((G - 1) / G * ((x - x.mean()) ** 2).sum()))
        t95, tsim = stats.t.ppf(.975, G - 1), stats.t.ppf(sim, G - 1)
        est.append(dict(quantity=k[0], model=k[1], estimate=float(v), se=se, lo95=v - t95 * se, hi95=v + t95 * se,
                        lo_sim=v - tsim * se, hi_sim=v + tsim * se, max_jump=float(np.abs(x - v).max()), jump_group=int(np.abs(x - v).argmax())))
    m = d[d.arm != "shadow"].copy()
    m["exceed_inc"], m["exceed_org"] = m.inc > m.alpha + o.EPS, m.org > m.alpha + o.EPS
    g = m.groupby(["arm", "alpha", "model", "method"])
    table = g[METRICS + ["exceed_inc", "exceed_org"]].mean().join(
        g.inc.quantile([.1, .5, .9]).unstack().rename(columns={.1: "inc_q10", .5: "inc_q50", .9: "inc_q90"}))
    s = d[d.arm == "shadow"].copy()
    s["exceed_inc"] = s.inc > s.alpha + o.EPS
    sh = s.groupby(["alpha", "days", "balanced", "method", "mode", "model"])[
        METRICS + ["coverage_total", "coverage_day0", "able", "able_tp", "exceed_inc"]].mean()
    a = pd.read_parquet(o.WORK / "audit.parquet")
    au = a.groupby(["pop", "design", "alpha", "model", "method", "target"])[["mean", "exceed", "n_tp", "n_org", "effective", "largest"]].mean()
    n = pd.read_parquet(o.WORK / "novel.parquet")
    n["exceed_inc"] = n.inc > .05 + o.EPS
    no = n.groupby(["tag", "model"]).mean(numeric_only=True).drop(columns="seed")
    se = []
    for tag in ("base", "bp_positive", "window_0", "window_all"):
        x = pd.read_parquet(o.WORK / f"sens_{tag}.parquet")
        x["exceed_inc"], x["setting"] = x.inc > .05 + o.EPS, tag
        se.append(x)
    se = pd.concat(se).groupby(["setting", "noise", "arm", "model", "method"])[["inc", "org", "cap", "coverage", "exceed_inc"]].mean()
    res = dict(primary=est, main=records(table), shadow=records(sh), audit=records(au), causes=records(no), sensitivity=records(se), bound=bound())
    (o.OUT / "results.json").write_text(json.dumps(res, indent=0) + "\n")
    print(pd.DataFrame(est).round(4).to_string())


if __name__ == "__main__":
    main()
