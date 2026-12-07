"""Các mô hình baseline cổ điển (TF-IDF + metadata) cho UC1."""
import time

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, MinMaxScaler, OneHotEncoder
from sklearn.svm import LinearSVC
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

from src.features.text import alert_texts

# CPU lai 14 nhân: để dành 8 luồng cho LLM (Ollama num_thread=8) khi chạy song song
N_JOBS = 4

TASKS = {
    "tp": "label_tp",
    "triage_priority": "triage_priority",
    "rule_priority": "rule_priority",
}

PARAM_GRIDS = {
    "logreg": {"clf__C": [0.1, 1.0, 10.0]},
    "linsvm": {"clf__estimator__C": [0.1, 1.0, 10.0]},
    "rf": {"clf__max_depth": [None, 30]},
    "xgb": {"clf__max_depth": [4, 8]},
}


def make_pipeline(model: str, seed: int, show_level: bool) -> Pipeline:
    """Tạo Pipeline tiền xử lý (TF-IDF + OneHot + MinMax) và bộ phân loại."""
    transformers = [
        (
            "text",
            TfidfVectorizer(
                ngram_range=(1, 2),
                min_df=2,
                max_features=20000,
                sublinear_tf=True,
                token_pattern=r"(?u)\b[\w\.\-/]+\b",
            ),
            "text",
        ),
        ("source", OneHotEncoder(handle_unknown="ignore"), ["source"]),
    ]
    if show_level:
        transformers.append(("level", MinMaxScaler(), ["rule_level"]))
    prep = ColumnTransformer(transformers)

    if model == "logreg":
        clf = LogisticRegression(class_weight="balanced", max_iter=2000, C=1.0, random_state=seed)
    elif model == "linsvm":
        clf = CalibratedClassifierCV(
            LinearSVC(class_weight="balanced", C=1.0, random_state=seed),
            cv=3,
            method="sigmoid",
        )
    elif model == "rf":
        clf = RandomForestClassifier(
            n_estimators=300,
            class_weight="balanced_subsample",
            n_jobs=N_JOBS,
            random_state=seed,
        )
    elif model == "xgb":
        clf = XGBClassifier(
            n_estimators=300,
            max_depth=6,
            learning_rate=0.1,
            tree_method="hist",
            n_jobs=N_JOBS,
            random_state=seed,
        )
    else:
        raise ValueError(f"Mô hình không hợp lệ: {model}")

    return Pipeline([("prep", prep), ("clf", clf)])


def _build_features(df: pd.DataFrame, show_level: bool, drop_groups) -> pd.DataFrame:
    data = {
        "text": alert_texts(df, show_level=show_level, drop_groups=drop_groups),
        "source": df["source"].to_numpy(),
    }
    if show_level:
        data["rule_level"] = df["rule_level"].to_numpy()
    return pd.DataFrame(data, index=df.index)


def _configure_cv_and_tune(pipe: Pipeline, model: str, y_fit, tune: bool):
    min_cnt = int(pd.Series(y_fit).value_counts().min())
    do_tune = tune and min_cnt >= 2
    n_folds = min(3, min_cnt)

    if model == "linsvm":
        if min_cnt < 2:  # lớp hiếm 1 mẫu: không hiệu chỉnh được -> SVC thường + softmax, không tuning
            pipe.set_params(clf=SoftmaxLinearSVC(class_weight="balanced", C=1.0,
                                                 random_state=pipe.named_steps["clf"].estimator.random_state))
            return False, n_folds
        if do_tune and min_cnt < 3:
            # Với 2 mẫu ở lớp nhỏ nhất, fold huấn luyện bên trong chỉ còn 1 mẫu -> bỏ tuning.
            do_tune = False
        if do_tune:
            min_inner = min_cnt - (min_cnt + n_folds - 1) // n_folds
            pipe.named_steps["clf"].set_params(cv=min(3, max(2, min_inner)))
        else:
            pipe.named_steps["clf"].set_params(cv=max(2, min(3, min_cnt)))

    return do_tune, n_folds


class SoftmaxLinearSVC(LinearSVC):
    """LinearSVC có predict_proba = softmax(decision_function). Dùng khi lớp hiếm có < 2 mẫu,
    lúc đó CalibratedClassifierCV không chia được fold. Xác suất này KHÔNG được hiệu chỉnh."""

    def predict_proba(self, X):
        d = self.decision_function(X)
        if d.ndim == 1:
            d = np.column_stack([-d, d])
        e = np.exp(d - d.max(axis=1, keepdims=True))
        return e / e.sum(axis=1, keepdims=True)


def fit_model(
    train_df: pd.DataFrame,
    model: str,
    task: str,
    seed: int,
    show_level: bool = True,
    tune: bool = True,
    drop_groups=(),
) -> pd.DataFrame:
    """Huấn luyện trên train_df và dự đoán trên test_df, trả DataFrame kết quả."""
    if task not in TASKS:
        raise ValueError(f"Task không hợp lệ: {task}")

    col = TASKS[task]
    X_train = _build_features(train_df, show_level=show_level, drop_groups=drop_groups)

    y_train_raw = train_df[col].astype(bool).to_numpy() if task == "tp" else train_df[col].to_numpy()

    pipe = make_pipeline(model, seed=seed, show_level=show_level)
    le = None
    fit_kwargs = {}

    if model == "xgb":
        le = LabelEncoder()
        y_fit = le.fit_transform(y_train_raw)
        if task == "tp":
            n_neg = int((~y_train_raw).sum())
            n_pos = int(y_train_raw.sum())
            pipe.named_steps["clf"].set_params(scale_pos_weight=(n_neg / n_pos) if n_pos > 0 else 1.0)
        else:
            fit_kwargs["clf__sample_weight"] = compute_sample_weight("balanced", y_fit)
    else:
        y_fit = y_train_raw

    do_tune, n_folds = _configure_cv_and_tune(pipe, model, y_fit, tune)

    t0 = time.perf_counter()
    if do_tune:
        cv = StratifiedKFold(n_splits=n_folds, shuffle=True, random_state=seed)
        search = GridSearchCV(pipe, PARAM_GRIDS[model], cv=cv, scoring="f1_macro", n_jobs=1)
        search.fit(X_train, y_fit, **fit_kwargs)
        est = search.best_estimator_
    else:
        pipe.fit(X_train, y_fit, **fit_kwargs)
        est = pipe
    fit_s = time.perf_counter() - t0

    return est, le, fit_s, task, show_level, drop_groups


def predict_model(fitted, test_df: pd.DataFrame) -> pd.DataFrame:
    est, le, fit_s, task, show_level, drop_groups = fitted
    X_test = _build_features(test_df, show_level=show_level, drop_groups=drop_groups)
    col = TASKS[task]
    y_test_raw = test_df[col].astype(bool).to_numpy() if task == "tp" else test_df[col].to_numpy()
    t1 = time.perf_counter()
    proba = np.clip(est.predict_proba(X_test), 0.0, 1.0)
    y_pred_raw = est.predict(X_test)
    pred_s = time.perf_counter() - t1

    if le is not None:
        y_pred = le.inverse_transform(y_pred_raw)
        classes = list(le.inverse_transform(est.classes_))
    else:
        y_pred = y_pred_raw
        classes = list(est.classes_)

    if task == "tp":
        y_pred = np.asarray(y_pred, dtype=bool)

    out = pd.DataFrame({
        "alert_id": test_df["alert_id"].to_numpy(),
        "y_true": y_test_raw,
        "y_pred": y_pred,
        "conf": proba.max(axis=1),
    })
    if task == "tp":
        out["proba_tp"] = proba[:, classes.index(True)] if True in classes else np.zeros(len(test_df), dtype=float)
    out["fit_s"] = fit_s
    out["pred_s_per_alert"] = pred_s / max(1, len(test_df))
    return out


def fit_predict(train_df, test_df, model, task, seed, show_level=True, tune=True, drop_groups=()):
    fitted = fit_model(train_df, model, task, seed, show_level, tune, drop_groups)
    return predict_model(fitted, test_df)
