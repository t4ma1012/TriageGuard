import json

import numpy as np
import pandas as pd

from src.baselines import models
from src.features import text as F

MODELS = ["logreg", "linsvm", "rf", "xgb"]


def fake(n=120, seed=0):
    rng = np.random.default_rng(seed)
    tp = rng.random(n) < 0.4
    words = np.where(tp, "attack nmap scan", "update clamav login")
    lvl = np.where(tp, rng.choice([7, 12, 15], n), rng.choice([3, 5], n))
    pr = np.select([lvl >= 15, lvl >= 12, lvl >= 7], ["critical", "high", "medium"], "low")
    return pd.DataFrame({
        "alert_id": [f"a{i}" for i in range(n)], "source": rng.choice(["wazuh", "suricata"], n),
        "rule_level": lvl, "label_tp": tp, "rule_priority": pr, "triage_priority": np.where(tp, pr, "low"),
        "fields": [json.dumps({"rule.description": f"{w} {i % 7}"}) for i, w in enumerate(words)]})


def test_text_level_toggle():
    df = fake(4)
    assert all("rule.level" in t for t in F.alert_texts(df, show_level=True))
    assert not any("rule.level" in t for t in F.alert_texts(df, show_level=False))


def test_fit_predict_all_models_and_tasks():
    df = fake()
    tr, te = df.iloc[:90], df.iloc[90:]
    for task in ["tp", "triage_priority", "rule_priority"]:
        for m in MODELS:
            out = models.fit_predict(tr, te, model=m, task=task, seed=0, show_level=(task != "rule_priority"), tune=False)
            assert list(out.alert_id) == list(te.alert_id)
            assert {"y_true", "y_pred", "conf"} <= set(out.columns)
            assert out.conf.between(0, 1).all()
            if task == "tp":
                assert "proba_tp" in out and out.proba_tp.between(0, 1).all()
                assert set(out.y_pred) <= {True, False}
            else:
                assert set(out.y_pred) <= {"low", "medium", "high", "critical"}
    # dữ liệu tách bạch rõ -> logreg phải học được
    out = models.fit_predict(tr, te, model="logreg", task="tp", seed=0, show_level=True, tune=False)
    assert (out.y_pred == out.y_true).mean() > 0.9


def test_tuning_runs():
    df = fake()
    out = models.fit_predict(df.iloc[:90], df.iloc[90:], model="linsvm", task="tp", seed=0, show_level=True, tune=True)
    assert len(out) == 30


def test_singleton_class_does_not_crash():
    df = fake()
    tr = df.iloc[:90].copy()
    tr.loc[tr.index[0], "triage_priority"] = "critical"
    tr.loc[tr.triage_priority.eq("critical") & (tr.index != tr.index[0]), "triage_priority"] = "high"
    for m in ["logreg", "linsvm", "rf", "xgb"]:
        out = models.fit_predict(tr, df.iloc[90:], model=m, task="triage_priority", seed=0, tune=True)
        assert out.conf.between(0, 1).all()
