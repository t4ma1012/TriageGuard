"""Post-hoc GUIDE checks for exact rendered text. Run after the SVM baseline."""

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.eval.metrics import macro_f1
from src.guide_bundle import requests_for_eval
from src.guide_clusters import attach, organizations
from src.guide_eval import OUT, load, save


def text_diagnostics(train, test):
    # A tie or a previously unseen text receives the training majority class.
    default = bool(train.label_tp.mean() > .5)
    votes = train.groupby("text").label_tp.mean()
    match = test.text.map(votes)
    prediction = match.gt(.5).where(match.notna() & match.ne(.5), default)

    by_label = test.groupby(["text", "label_tp"]).weight.agg(["size", "sum"]).unstack(fill_value=0)
    conflicts = by_label["size"].gt(0).all(axis=1)
    return {
        "distinct_test_texts": len(by_label),
        "conflicting_text_groups": int(conflicts.sum()),
        "incidents_in_conflicting_groups": int(by_label.loc[conflicts, "size"].sum().sum()),
        "minimum_errors_on_this_sample": int(by_label["size"].min(axis=1).sum()),
        "minimum_weighted_error_on_this_sample": float(by_label["sum"].min(axis=1).sum() / test.weight.sum()),
        "text_lookup_macro_f1_weighted": macro_f1(test.label_tp, prediction, test.weight),
        "text_lookup_default_tp": default,
        "text_lookup_hits": int(match.notna().sum()),
    }


def main():
    train = load("train")
    test = attach(load("eval"), pd.read_csv(OUT / "svm.csv"), "svm")
    request = requests_for_eval()[0]["messages"]
    examples = {msg["content"] for msg in request[:-1] if msg["role"] == "user"}
    seen_org = organizations(test.alert_id).isin(organizations(train.alert_id))
    result = text_diagnostics(train, test)
    result["test_rows_matching_actual_few_shot_text"] = int(("Alert:\n" + test.text).isin(examples).sum())
    result["organization_subgroups"] = {
        name: {"n": len(df), "svm_macro_f1_weighted": macro_f1(df.label_tp, df.svm, df.weight)}
        for name, df in (("seen", test[seen_org]), ("unseen", test[~seen_org]))
    }
    save("text_diagnostics.json", result)

    baseline = json.loads((OUT / "baseline.json").read_text())
    clusters = json.loads((OUT / "clusters.json").read_text())
    estimate, lo, hi = baseline["svm_ci95"]
    intervals = [(lo, hi)] + [clusters[g]["percentile95"]["svm"] for g in ("organization", "exact_text")]
    fig, ax = plt.subplots(figsize=(6.5, 2.6), layout="constrained")
    for i, (lo, hi) in enumerate(intervals):
        ax.errorbar(estimate, i, xerr=[[estimate - lo], [hi - estimate]], fmt="o", color="#15536a", capsize=4)
    ax.set(yticks=range(3), yticklabels=["Incident", "Organisation", "Exact text"],
           ylim=(2.6, -.6), xlabel="Weighted macro-F1 (95% bootstrap interval)",
           title="GUIDE linear SVM by bootstrap resampling unit")
    ax.grid(axis="x", alpha=.25)
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"bootstrap_sensitivity.{ext}", dpi=250)
    plt.close(fig)


if __name__ == "__main__":
    main()
