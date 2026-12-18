"""External evaluation on GUIDE. Run baseline before importing machine 2 predictions."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

from src.data.guide import BP
from src.eval.metrics import bootstrap_ci, macro_f1, wilson

OUT = Path("results/guide")


def load(name):
    return pd.read_parquet(f"data/processed/guide_{name}.parquet")


def save(name, result):
    data = json.dumps(result, indent=2, allow_nan=False)
    (OUT / name).write_text(data + "\n")
    print(data)


def baseline():
    train, test = load("train"), load("eval")
    cv = StratifiedKFold(5, shuffle=True, random_state=42)
    model = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                        token_pattern=r"(?u)\b[\w.\-/]+\b", max_features=20000),
        LinearSVC(class_weight="balanced", random_state=42),
    )
    search = GridSearchCV(model, {"linearsvc__C": [0.1, 1., 10.]}, cv=cv,
                          scoring="f1_macro", error_score="raise")
    search.fit(train.text, train.label_tp)
    test["svm"] = search.predict(test.text)
    test[["alert_id", "svm"]].to_csv(OUT / "svm.csv", index=False)
    seen = test.text.isin(train.text)
    y, p, w = (test[c].to_numpy() for c in ["label_tp", "svm", "weight"])
    save("baseline.json", {
        "svm_ci95": bootstrap_ci(lambda i: macro_f1(y[i], p[i], w[i]), len(y),
                                 strata=test.grade, seed=42),
        "exploratory_seen_text": score_svm(test[seen]),
        "exploratory_new_text": score_svm(test[~seen]),
        "distinct_test_texts": int(test.text.nunique()),
        "C": search.best_params_["linearsvc__C"], "cv_macro_f1": search.best_score_,
        "weighted_macro_f1": macro_f1(test.label_tp, test.svm, test.weight),
        "without_bp": score_svm(test[test.grade != BP]),
        "exact_text_overlap_test_train": int(seen.sum()),
        "exact_text_overlap_test_fewshot_pool": int(test.text.isin(load("fewshot").text).sum()),
    })


def score_svm(df):
    return macro_f1(df.label_tp, df.svm, df.weight)


def compare(df):
    y, w, svm, llm = (df[c].to_numpy() for c in ["label_tp", "weight", "svm", "is_true_positive"])
    closed = ~llm & (df.confidence.to_numpy() >= .95)
    diff = bootstrap_ci(lambda i: macro_f1(y[i], llm[i], w[i]) - macro_f1(y[i], svm[i], w[i]),
                        len(y), strata=df.grade, seed=42)
    return dict(n=len(df), svm=score_svm(df), llm=macro_f1(y, llm, w),
                delta_ci95=diff, workload_reduction=np.average(closed, weights=w),
                missed_tp=int(closed[y].sum()), tp=int(y.sum()),
                miss_wilson95=wilson(int(closed[y].sum()), int(y.sum())))


def analyze(path):
    from src.guide_bundle import requests_for_eval
    from src.llm.guide import request_key

    test = load("eval")
    pred = pd.read_json(path, lines=True)
    expected = {row["alert_id"]: request_key(row) for row in requests_for_eval()}
    if len(pred) != len(test) or dict(zip(pred.alert_id, pred.cache_key, strict=True)) != expected:
        raise ValueError("Incomplete or mismatched GUIDE predictions")
    if pred.is_true_positive.dtype != bool or not pred.confidence.between(0, 1).all():
        raise ValueError("Invalid prediction")
    df = test.merge(pd.read_csv(OUT / "svm.csv"), on="alert_id", validate="1:1").merge(
        pred[["alert_id", "is_true_positive", "confidence"]], on="alert_id", validate="1:1")
    if len(df) != 1200:
        raise ValueError("Expected 1200 matched incidents")
    main = compare(df)
    seen = df.text.isin(load("train").text)
    save("comparison.json", {"primary": main, "G1_lower_bound_ge_minus_0.05": main["delta_ci95"][1] >= -.05,
                             "exploratory_seen_text": compare(df[seen]),
                             "exploratory_new_text": compare(df[~seen]),
                             "without_bp": compare(df[df.grade != BP]),
                             "fallback": int((pred.source == "fallback").sum())})


if __name__ == "__main__":
    if sys.argv[1:] == ["baseline"]:
        baseline()
    elif len(sys.argv) == 3 and sys.argv[1] == "analyze":
        analyze(sys.argv[2])
    else:
        raise SystemExit("Use baseline or analyze PATH_TO_JSONL")
