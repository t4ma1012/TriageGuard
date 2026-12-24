import numpy as np
import pandas as pd

from src import secbench as s


def test_features_drop_payload_and_never_impute():
    f = s.features(dict(rule_name="Demo rule", attack_type="x", proto="http", method="weird", dport=80,
                        rsp_status=0.0, req_body="SECRET", uri="SECRET", Label="Attack"))
    assert f == {"rule.description": "Demo rule", "data.alert.category": "x", "data.proto": "http",
                 "data.dstport": "80"}
    assert s.features(dict(rule_name="a ${x}"))["rule.description"] == "unlisted"


def test_split_keeps_templates_whole():
    assert s.template("Demo (CVE-2021-1234) 2") == s.template("demo CVE-2020-1")
    groups = [g for g in "abcdefgh" for _ in range(3)]
    dev = s.split_groups(groups)
    assert all(len(set(dev[np.array(groups) == g])) == 1 for g in groups) and 0 < dev.sum() < len(groups)


def test_failures_reviewed_and_false_closures_counted():
    pred = pd.DataFrame(dict(source=["llm", "fallback", "llm"], is_true_positive=[False, False, True],
                             confidence=[0.95, 0.99, 0.99]))
    closed = s.policies(np.array([-1.0, -1.0, 1.0]), {}, pred)
    assert closed["qwen3_default"].tolist() == [True, False, False]
    out = s.measure(np.array([True, True, False]), closed, np.array(["a", "b", "c"]))["qwen3_0.95"]
    assert (out["closed"], out["attacks_closed"], out["false_closure_rate"]) == (1, 1, 0.5)


def test_recall_threshold():
    scores, y = np.arange(10.0), np.ones(10, bool)
    t = s.recall_threshold(scores, y, 0.9)
    assert (scores >= t).mean() == 0.9
