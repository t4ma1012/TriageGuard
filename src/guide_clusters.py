"""Exploratory GUIDE sensitivity to within-organization or within-text dependence."""
import argparse

import numpy as np
import pandas as pd

from src.guide_eval import OUT, load, save


def organizations(ids):
    org = ids.str.extract(r"\Aguide:([0-9]+)_[0-9]+\Z", expand=False)
    if org.isna().any() or ids.duplicated().any():
        raise ValueError("Invalid or duplicate GUIDE incident ID")
    return org


def attach(frame, pred, column):
    if (pred[column].dtype != bool or len(frame) != len(pred)
            or not frame.alert_id.isin(pred.alert_id).all()):
        raise ValueError(f"Invalid or incomplete {column} predictions")
    return frame.merge(pred[["alert_id", column]], on="alert_id", validate="1:1")


def _f1(y, pred, weights):
    # Equivalent to weighted binary macro-F1 with both labels explicit.
    tn = weights[~y & ~pred].sum()
    tp = weights[y & pred].sum()
    errors = weights[y != pred].sum()
    return float(tp / (2 * tp + errors) + tn / (2 * tn + errors))


def sensitivity(frame, group, n_boot=2000, seed=42, scores_fn=None):
    """Draw whole clusters jointly across grades, preserving weighted grade mass.
    scores_fn(weights) -> {name: value} replaces the default SVM/LLM scores (same resample for every name)."""
    if frame[group].isna().any() or frame.grade.isna().any():
        raise ValueError("Missing cluster or grade")
    clusters, names = pd.factorize(frame[group], sort=True)
    g = len(names)
    grades, _ = pd.factorize(frame.grade)
    y = frame.label_tp.to_numpy()
    w = frame.weight.to_numpy(dtype=float)
    if (g < 2 or not np.isfinite(w).all() or (w <= 0).any() or y.dtype != bool
            or len(np.unique(y)) < 2 or frame.groupby("grade").label_tp.nunique().max() != 1):
        raise ValueError("Need multiple clusters, positive weights and binary labels by grade")
    mass = np.bincount(grades, weights=w)
    svm = frame.svm.to_numpy()
    llm = frame.is_true_positive.to_numpy() if "is_true_positive" in frame else None

    def scores(weights):
        base = _f1(y, svm, weights)
        result = {"svm": base}
        if llm is not None:
            other = _f1(y, llm, weights)
            result.update(llm=other, llm_minus_svm=other - base)
        return result

    scores = scores_fn or scores
    rng = np.random.default_rng(seed)
    stats = []
    for _ in range(n_boot):
        multiplicities = np.bincount(rng.integers(g, size=g), minlength=g)
        weights = w * multiplicities[clusters]
        sampled = np.bincount(grades, weights=weights)
        if np.all(sampled > 0):
            stats.append(scores(weights * (mass / sampled)[grades]))
    if not stats:
        raise ValueError("No bootstrap draws cover all grades")
    counts = np.bincount(clusters)
    mixed = frame.groupby(group).label_tp.transform("nunique") > 1
    return dict(
        groups=g, largest_n=int(counts.max()), largest_share=float(counts.max() / len(w)),
        largest_weighted_share=float(np.bincount(clusters, weights=w).max() / w.sum()),
        mixed_label_groups=int(frame.loc[mixed, group].nunique()),
        incidents_in_mixed_label_groups=int(mixed.sum()),
        skipped_missing_grade=n_boot - len(stats),
        estimate=scores(w),
        percentile95={k: np.percentile([s[k] for s in stats], [2.5, 97.5]).tolist()
                      for k in stats[0]},
        **(dict(draws=len(stats), share_positive={k: float(np.mean([s[k] > 0 for s in stats]))
                                                  for k in stats[0]}) if scores_fn else {}),
    )


def main(path=None):
    test = load("eval")
    if len(test) != 1200:
        raise ValueError("Expected full 1200-incident GUIDE sample")
    test["organization"] = organizations(test.alert_id)
    df = attach(test, pd.read_csv(OUT / "svm.csv"), "svm")
    if path:
        from src.guide_bundle import requests_for_eval
        from src.llm.guide import MODEL, request_key

        pred = pd.read_json(path, lines=True, dtype=False)
        expected = {r["alert_id"]: request_key(r) for r in requests_for_eval()}
        if (dict(zip(pred.alert_id, pred.cache_key, strict=True)) != expected
                or not pred.model.eq(MODEL).all()):
            raise ValueError("Mismatched GUIDE model or request hashes")
        df = attach(df, pred, "is_true_positive")

    train_org = organizations(load("train").alert_id)
    save("clusters.json", dict(
        exploratory=True, n=len(df), seed=42, bootstrap_draws=2000,
        calibration="fixed total weight by IncidentGrade",
        organizations_in_svm_train=int(df.organization[df.organization.isin(train_org)].nunique()),
        incidents_from_svm_train_organizations=int(df.organization.isin(train_org).sum()),
        organization=sensitivity(df, "organization"),
        exact_text=sensitivity(df, "text"),
    ))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", help="Optional complete GUIDE JSONL for paired estimates")
    main(parser.parse_args().predictions)
