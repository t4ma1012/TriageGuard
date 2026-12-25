"""One vote per TP incident vs one vote per TP-bearing organisation when calibrating a 5% closure budget (GUIDE).

EXPLORATORY, on the 1,200 already-opened incidents and their saved predictions only. Never opens the raw GUIDE CSVs.
freeze    write configs/guide_orgvote_protocol.json (folds, rules, estimands, comparisons); no closure is scored
evaluate  -> results/guide_orgvote/results.json (aggregates) and data/interim/guide_orgvote/*.csv (row level, local)
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.guide_raid import closability, load_saved, sha

PROTOCOL = Path("configs/guide_orgvote_protocol.json")
OUT = Path("results/guide_orgvote")
WORK = Path("data/interim/guide_orgvote")  # gitignored
SEED, FOLDS, BUDGET, MIN_UNITS, DRAWS, ALLOCATIONS = 42, 5, .05, 20, 10_000, 200
ARMS = ("svm", "qwen3", "gemma3", "qwen3_guide_prompt", "gemma3_guide_prompt")
PRIMARY = ARMS[:3]
SCHEMES = ("incident", "org")
METRICS = ("risk_incident", "risk_org", "coverage_weighted")
FAMILY = len(PRIMARY) * len(METRICS)
EPS = 1e-12


def allocate(org, y, seed=SEED, k=FOLDS):
    """org -> fold: hash order, dealt round-robin separately to TP-bearing and zero-TP organisations."""
    order = lambda o: hashlib.sha256(f"{seed}|{o}".encode()).hexdigest()  # noqa: E731
    bearing = set(org[y])
    return {o: i % k for group in (bearing, set(org) - bearing) for i, o in enumerate(sorted(group, key=order))}


class Arm:
    """Per-organisation counts at every distinct closing level (strictest first); a level closes all its ties."""

    def __init__(self, score, y, w, codes, n_org):
        self.levels = np.unique(score[np.isfinite(score)])[::-1]
        at = np.zeros((n_org, len(self.levels), 3))
        rows = np.isfinite(score)
        lev = np.searchsorted(-self.levels, -score[rows])
        for j, v in enumerate((np.ones(len(y)), y.astype(float), w)):
            np.add.at(at[:, :, j], (codes[rows], lev), v[rows])
        self.here = at[:, :, 0]
        self.closed, self.tp, self.weight = np.moveaxis(at.cumsum(1), 2, 0)


def pick(arm, m, n_tp, scheme):
    """m: draws x organisations (0 = not in calibration). Deepest calibration level within budget; -1 = always review."""
    bearing = (n_tp > 0).astype(float)
    if scheme == "incident":
        units, hit = m @ n_tp, m @ arm.tp
    else:
        units, hit = m @ bearing, m @ (arm.tp / np.maximum(n_tp, 1)[:, None])
    ok = (hit <= BUDGET * units[:, None] + EPS) & (m @ arm.here > 0) & (units[:, None] >= MIN_UNITS)
    last = ok.shape[1] - 1 - ok[:, ::-1].argmax(1)
    return np.where(ok.any(1), last, -1)


def crossfit(arm, m, fold, n_tp, w_org, scheme, fixed=None):
    """Every organisation is scored with the threshold calibrated on the other folds. Returns metrics and levels."""
    d, share = np.arange(len(m)), arm.tp / np.maximum(n_tp, 1)[:, None]
    total, levels = np.zeros((len(m), 3)), []
    for f in range(fold.max() + 1):
        inside = m * (fold == f)
        lev = pick(arm, m * (fold != f), n_tp, scheme) if fixed is None else np.full(len(m), fixed[f])
        levels.append(lev)
        for j, a in enumerate((arm.tp, share, arm.weight)):
            total[:, j] += np.where(lev < 0, 0, (inside @ a)[d, np.maximum(lev, 0)])
    den = np.stack([m @ n_tp, m @ (n_tp > 0), m @ w_org], 1)
    return total / den, np.array(levels)


def ci(x, alpha=.05):
    return np.nanpercentile(x, [50 * alpha, 100 - 50 * alpha], axis=0).T.round(4).tolist()


def load(primary):
    runs, seen_org, provenance = load_saved(primary)
    base = runs["qwen3"].reset_index(drop=True)
    if len(base) != 1200 or base.alert_id.duplicated().any() or base.groupby("grade").weight.nunique().max() != 1:
        raise ValueError("Unexpected evaluation manifest")
    for name, r in runs.items():
        if r.alert_id.tolist() != base.alert_id.tolist():
            raise ValueError(f"{name}: incidents differ between arms")
    score = {n: closability(r)["qwen3"] for n, r in runs.items()} | {"svm": closability(base)["svm"]}
    train, pool = (pd.read_parquet(primary / f"data/processed/guide_{n}.parquet") for n in ("train", "fewshot"))
    shots = pd.concat(pool[pool.label_tp == v].sample(2, random_state=42) for v in (True, False))  # as in guide_bundle
    org_of = lambda d: set(d.alert_id.str.extract(r"guide:(\d+)_")[0])  # noqa: E731
    if set(base.alert_id) & (set(train.alert_id) | set(pool.alert_id)):
        raise ValueError("An evaluation incident was used for training or few-shot")
    base = base.assign(org_in_svm_train=seen_org, text_in_svm_train=base.text.isin(train.text),
                       org_in_fewshot_pool=base.org.isin(org_of(pool)), org_in_prompt_examples=base.org.isin(org_of(shots)),
                       text_in_prompt_examples=base.text.isin(shots.text))
    return base, score, provenance


def overlap(b):
    out = {}
    for c in ("org_in_svm_train", "text_in_svm_train", "org_in_fewshot_pool", "org_in_prompt_examples",
              "text_in_prompt_examples"):
        d = b[b[c]]
        out[c] = dict(incidents=len(d), tp=int(d.label_tp.sum()), orgs=int(d.org.nunique()),
                      tp_bearing_orgs=int(d.org[d.label_tp].nunique()))
    return out


def concentration(n):
    n = np.sort(np.asarray(n, float)[np.asarray(n) > 0])[::-1]
    if not len(n):
        return dict(orgs=0, total=0)
    return dict(orgs=len(n), total=int(n.sum()), largest=int(n[0]), orgs_with_one=int((n == 1).sum()),
                top1_share=n[0] / n.sum(), top5_share=n[:5].sum() / n.sum(), top10_share=n[:10].sum() / n.sum(),
                effective_orgs=n.sum() ** 2 / (n ** 2).sum())


def protocol(b, provenance, primary):
    y, org = b.label_tp.to_numpy(bool), b.org.to_numpy()
    fold = allocate(org, y)
    b = b.assign(fold=b.org.map(fold))
    digest = lambda x: hashlib.sha256(json.dumps(x).encode()).hexdigest()  # noqa: E731
    return dict(
        status="EXPLORATORY re-use of the opened 1,200. Known before this freeze: all labels, every arm's pooled "
               "risk/coverage curve and default decisions (results/guide_raid/retro.json: no LLM confidence level closes "
               "anything with an organisation upper bound <= 5%), and TP counts per organisation. Not known: any "
               "organisation-disjoint calibrated result or any comparison of the two voting schemes. This is not an "
               "independent test and supports no deployment or generalisation claim.",
        data=dict(incidents=len(b), tp=int(y.sum()), orgs=len(fold), ids_sha256=digest(sorted(b.alert_id)),
                  manifest_files={n: sha(primary / f"data/processed/guide_{n}.parquet") for n in ("eval", "train", "fewshot")},
                  never_opened="raw GUIDE CSVs, hence also the 81 unused TP and their holdout",
                  predictions=provenance, overlap_with_fitting=overlap(b), tp_per_org=concentration(b[y].org.value_counts())),
        arms=dict(primary=list(PRIMARY), secondary=list(ARMS[3:]),
                  scores="higher = close first. SVM: -margin, only if margin < 0. LLM: confidence, only if a valid not-TP answer"),
        allocation=dict(design=f"{FOLDS}-fold cross-fitting; an organisation is in one fold; threshold for a fold is chosen on "
                               "the other folds, so calibration and evaluation organisations are always disjoint",
                        rule=f"SHA-256('{SEED}|org') order, round-robin, separately for TP-bearing and zero-TP organisations",
                        assignment_sha256=digest(sorted(fold.items())),
                        folds=[dict(incidents=len(d), tp=int(d.label_tp.sum()), orgs=int(d.org.nunique()),
                                    tp_bearing_orgs=int(d.org[d.label_tp].nunique())) for _, d in b.groupby("fold")],
                        not_removed="SVM fit overlap (see overlap_with_fitting) and texts shared by different organisations"),
        schemes=dict(incident="calibration risk = closed TP / TP; one vote per TP incident",
                     org="calibration risk = mean over TP-bearing organisations of closed TP / TP; one vote per organisation, "
                         "split equally over its TP"),
        rule=dict(budget=BUDGET, threshold="deepest score observed in calibration whose empirical risk <= budget; "
                                           "close if score >= threshold",
                  ties="incidents with the same score are closed or reviewed together; never split",
                  sparse=f"fewer than {MIN_UNITS} voting units in calibration: always review",
                  none="no level within budget: always review; the budget is never relaxed",
                  missing="missing or fallback prediction: review, counted",
                  zero_tp_orgs="cast no calibration vote under either scheme and are not in any risk denominator; they "
                               "count in coverage and as bootstrap clusters",
                  meaning="empirical target, not a guarantee"),
        estimands=dict(
            risk_incident="closed TP / 400 TP. All TP share one sampling weight (156.35), so this equal-incident risk is "
                          "also the design-weighted risk for labelled TP incidents of GUIDE Test",
            risk_org="mean over the sampled TP-bearing organisations. NOT design-weighted: incidents, not organisations, were "
                     "sampled, so large organisations are over-represented relative to all TP-bearing organisations; "
                     "correcting that needs population counts per organisation, which are deliberately not read",
            coverage_weighted="closed / all incidents with grade sampling weights (population mix of TP/FP/BP)",
            coverage_sample="closed / 1200, unweighted, descriptive"),
        comparisons=dict(primary="org scheme minus incident scheme, same incidents and predictions: "
                                 f"{len(PRIMARY)} arms x {list(METRICS)}", family=FAMILY, adjustment="Bonferroni intervals",
                         vacuous="flagged when both schemes close nothing"),
        intervals=dict(unit="organisation, all organisations resampled, paired across schemes and arms", draws=DRAWS, seed=SEED,
                       primary="threshold choice repeated in every draw (fold membership kept, copies stay together)",
                       secondary="thresholds held fixed", method="percentile"),
        sensitivity=[f"{ALLOCATIONS} other hash allocations (seeds 1..{ALLOCATIONS}), {FOLDS} and 2 folds",
                     "leave one TP-bearing organisation out, full procedure",
                     "same decisions on subsets: organisations absent from SVM training, texts absent from SVM training, "
                     "texts absent from the calibration folds, organisations absent from the few-shot pool"],
        code_sha256={p: sha(p) for p in ("src/guide_orgvote.py", "src/guide_raid.py")})


def evaluate(b, score):
    y, w = b.label_tp.to_numpy(bool), b.weight.to_numpy(float)
    codes, names = pd.factorize(b.org, sort=True)
    g = len(names)
    n_tp, w_org = np.bincount(codes, y, g), np.bincount(codes, w, g)
    fold_of = allocate(b.org.to_numpy(), y)
    fold = np.array([fold_of[o] for o in names])
    row_fold, one = fold[codes], np.ones((1, g))
    draws = np.random.default_rng(SEED).multinomial(g, np.full(g, 1 / g), size=DRAWS).astype(float)
    text_in_cal = np.array([b.text[row_fold != f].isin([t]).any() for f, t in zip(row_fold, b.text)])
    subsets = dict(org_not_in_svm_train=~b.org_in_svm_train, text_not_in_svm_train=~b.text_in_svm_train,
                   text_not_in_calibration=~text_in_cal, org_not_in_fewshot_pool=~b.org_in_fewshot_pool)
    bearing = np.flatnonzero(n_tp)
    drop = np.ones((len(bearing), g))
    drop[np.arange(len(bearing)), bearing] = 0
    biggest = int(n_tp[bearing].argmax())
    table, diffs, sens, rows = {}, {}, {}, []

    def risks(closed, mask):
        k, n = np.bincount(codes, closed & y & mask, g), np.bincount(codes, y & mask, g)
        some = n > 0
        return dict(tp_closed=int(k.sum()), tp=int(n.sum()), risk_incident=float(k.sum() / n.sum()) if some.any() else None,
                    org_share_sum=float((k[some] / n[some]).sum()), tp_orgs=int(some.sum()),
                    risk_org=float((k[some] / n[some]).mean()) if some.any() else None, tp_orgs_with_miss=int((k > 0).sum()),
                    closed=int((closed & mask).sum()), incidents=int(mask.sum()),
                    weight_closed=float(w[closed & mask].sum()), weight_total=float(w[mask].sum()),
                    coverage_weighted=float(w[closed & mask].sum() / w[mask].sum()),
                    coverage_sample=float((closed & mask).sum() / mask.sum()))

    for name in ARMS:
        s = score[name]
        arm, boot, fixed, loo, alloc = Arm(s, y, w, codes, g), {}, {}, {}, {}
        for scheme in SCHEMES:
            point, lev = crossfit(arm, one, fold, n_tp, w_org, scheme)
            lev = lev[:, 0]
            t = np.where(lev < 0, np.inf, arm.levels[np.maximum(lev, 0)])
            closed = s >= t[row_fold]
            res = risks(closed, np.ones(len(b), bool))
            assert np.allclose(point[0], [res[k] for k in METRICS])  # matrix and row-level paths agree
            boot[scheme] = crossfit(arm, draws, fold, n_tp, w_org, scheme)[0]
            fixed[scheme] = crossfit(arm, draws, fold, n_tp, w_org, scheme, lev)[0]
            loo[scheme] = crossfit(arm, drop, fold, n_tp, w_org, scheme)[0]
            res["ci95"] = dict(zip(METRICS, ci(boot[scheme])))
            res["ci95_fixed_thresholds"] = dict(zip(METRICS, ci(fixed[scheme])))
            res["closed_tp_concentration"] = concentration(np.bincount(codes, closed & y, g))
            res["folds"] = []
            for f in range(FOLDS):
                cal, ev = row_fold != f, row_fold == f
                c = risks(s >= t[f], cal)
                res["folds"].append(dict(
                    threshold=float(t[f]) if np.isfinite(t[f]) else None, always_review=not np.isfinite(t[f]),
                    calibration={k: c[k] for k in ("tp_closed", "tp", "risk_incident", "tp_orgs", "risk_org", "closed")},
                    test={k: v for k, v in risks(closed, ev).items() if k in (
                        "tp_closed", "tp", "risk_incident", "tp_orgs", "risk_org", "closed", "incidents")}))
            res["subsets"] = {k: risks(closed, m.to_numpy() if hasattr(m, "to_numpy") else m) for k, m in subsets.items()}
            table[f"{name}_{scheme}"] = res
            rows.append(pd.DataFrame(dict(alert_id=b.alert_id, org=b.org, fold=row_fold, tp=y.astype(int), weight=w, arm=name,
                                          scheme=scheme, score=s, threshold=t[row_fold], closed=closed.astype(int))))
        a, c = (table[f"{name}_{x}"] for x in SCHEMES)
        d, dfix = boot["org"] - boot["incident"], fixed["org"] - fixed["incident"]
        diffs[name] = dict(primary=name in PRIMARY, vacuous=a["closed"] == c["closed"] == 0) | {
            k: dict(diff=c[k] - a[k], ci95=ci(d[:, j]), ci_family=ci(d[:, j], .05 / FAMILY),
                    ci95_fixed_thresholds=ci(dfix[:, j])) for j, k in enumerate(METRICS)}
        for k in (FOLDS, 2):
            vals = []
            for seed in range(1, ALLOCATIONS + 1):
                m = allocate(b.org.to_numpy(), y, seed, k)
                f2 = np.array([m[o] for o in names])
                vals.append([crossfit(arm, one, f2, n_tp, w_org, x)[0][0] for x in SCHEMES])
            alloc[k] = np.array(vals)
        spread = lambda v: dict(zip(METRICS, np.percentile(v, [2.5, 50, 97.5], axis=0).T.round(4).tolist()))  # noqa: E731
        sens[name] = dict(
            allocations={f"{k}_folds": dict(incident=spread(v[:, 0]), org=spread(v[:, 1]), org_minus_incident=spread(v[:, 1] - v[:, 0]),
                                            share_of_allocations_risk_above_budget={
                                                f"{x}_scheme_{q}": float((v[:, i, j] > BUDGET).mean())
                                                for i, x in enumerate(SCHEMES) for j, q in enumerate(METRICS[:2])})
                         for k, v in alloc.items()},
            leave_one_org_out={x: dict(min_max=dict(zip(METRICS, np.stack([v.min(0), v.max(0)], 1).round(4).tolist())),
                                       without_largest_tp_org=dict(zip(METRICS, v[biggest].round(4).tolist())))
                               for x, v in loo.items()})
    return dict(table=table, org_minus_incident=diffs, sensitivity=sens,
                structure=dict(orgs=g, tp_bearing_orgs=len(bearing), zero_tp_orgs=g - len(bearing),
                               incidents_in_zero_tp_orgs=int((n_tp[codes] == 0).sum()),
                               incidents_with_text_in_calibration_folds=int(text_in_cal.sum()),
                               tp_with_text_in_calibration_folds=int((text_in_cal & y).sum()))), pd.concat(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["freeze", "evaluate"])
    ap.add_argument("--primary", type=Path, required=True, help="checkout holding the saved predictions (read only)")
    a = ap.parse_args()
    b, score, provenance = load(a.primary)
    proto = json.loads(json.dumps(protocol(b, provenance, a.primary)))
    if a.cmd == "freeze":
        if PROTOCOL.exists():
            raise SystemExit(f"{PROTOCOL} already frozen")
        PROTOCOL.write_text(json.dumps(proto, indent=2) + "\n")
        print(PROTOCOL.read_text())
        return
    if json.loads(PROTOCOL.read_text()) != proto:
        raise SystemExit("Protocol, data, predictions or code changed since freeze")
    res, rows = evaluate(b, score)
    WORK.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    rows.to_csv(WORK / "decisions.csv", index=False)
    b.drop(columns=["text", "svm_score", "llm_is_tp", "llm_confidence"]).to_csv(WORK / "incidents.csv", index=False)
    res = dict(status="EXPLORATORY; opened data; no independent-test claim", protocol_sha256=sha(PROTOCOL),
               local_files_sha256={p.name: sha(p) for p in sorted(WORK.glob("*.csv"))}, **res)
    (OUT / "results.json").write_text(json.dumps(res, indent=2) + "\n")
    print(pd.DataFrame(res["table"]).T[["tp_closed", "risk_incident", "risk_org", "tp_orgs_with_miss", "closed",
                                        "coverage_weighted"]].to_string())
    print(json.dumps(res["org_minus_incident"], indent=1))


if __name__ == "__main__":
    main()
