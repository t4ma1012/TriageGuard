import json

import pandas as pd

from src.app import data as D
from src.app import demo


def fake_root(tmp_path):
    (tmp_path / "llm" / "ait").mkdir(parents=True)
    rows = [{"alert_id": f"a{i}", "is_true_positive": i % 2 == 0, "priority": "high" if i % 2 == 0 else "low",
             "confidence": 0.6 + i / 100, "rationale": f"r{i}", "source": "llm", "needs_review": False,
             "wall_s": 10.0 + i, "prompt_tokens": 500, "completion_tokens": 40} for i in range(10)]
    (tmp_path / "llm" / "ait" / "test_main.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    items = pd.DataFrame({"alert_id": [f"a{i}" for i in range(10)], "label_tp": [i % 3 == 0 for i in range(10)],
                          "triage_priority": ["critical" if i % 3 == 0 else "low" for i in range(10)],
                          "scenario": ["s1"] * 5 + ["s2"] * 5,
                          "ts": pd.date_range("2022-01-01", periods=10, freq="6h"), "rule_level": [5] * 10,
                          "rule_desc": ["d"] * 10, "fields": [json.dumps({"rule.description": "d"})] * 10,
                          "weight": [1.0] * 10})
    (tmp_path / "SUMMARY.md").write_text("# T\n\n## UC1 — Triage\nabc\n## UC2 — Tự đóng\nxyz\n## UC7 — Tấn công\nq\n")
    (tmp_path / "uc2").mkdir()
    pd.DataFrame({"tau": [0.5, 0.9], "workload_reduction": [0.6, 0.3], "miss_hc_wilson_hi": [0.2, 0.05]}).to_csv(
        tmp_path / "uc2" / "sweep_llm.csv", index=False)
    return items


def test_section_extraction(tmp_path):
    fake_root(tmp_path)
    assert "xyz" in D.summary_section(2, root=tmp_path) and "abc" not in D.summary_section(2, root=tmp_path)
    assert D.summary_section(5, root=tmp_path) == ""


def test_predictions_frame_and_dashboard(tmp_path):
    items = fake_root(tmp_path)
    f = D.predictions(items, root=tmp_path)
    assert len(f) == 10 and {"pred_tp", "pred_prio", "conf", "y_tp", "override"} <= set(f.columns)
    assert f.override.sum() == (f.pred_tp != f.y_tp).sum()  # override mô phỏng = analyst sửa khi LLM sai
    d = D.daily(f)
    assert {"day", "n", "mean_conf", "cpu_hours", "override_rate"} <= set(d.columns) and d.n.sum() == 10
    alerts = D.drift_alerts(d, z=1.0)
    assert set(alerts.columns) >= {"day", "reason"}


def test_demo_cli_text(tmp_path):
    items = fake_root(tmp_path)
    for uc in range(1, 9):
        txt = demo.render(uc, items=items, root=tmp_path, n=3)
        assert txt.startswith(f"UC{uc}") and len(txt) > 20


def test_try_alert_to_item_anonymises():
    from src.app.try_alert import to_item
    it = to_item(json.dumps({"rule": {"level": 12, "description": "x"}, "data": {"srcip": "10.1.2.3"}}))
    assert it["rule_level"] == 12 and "10.1.2.3" not in it["fields"] and "ip-priv-" in it["fields"]
