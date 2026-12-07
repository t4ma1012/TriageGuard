import json

import pandas as pd

from src import eda


def fake(ds, n=40):
    return pd.DataFrame({
        "alert_id": [f"{ds}{i}" for i in range(n)], "dataset": ds, "scenario": ["s1", "s2"] * (n // 2),
        "ts": pd.date_range("2022-01-01", periods=n, freq="h"), "source": ["wazuh", "suricata"] * (n // 2),
        "rule_id": [str(i % 5) for i in range(n)], "rule_level": [3, 7, 12, 15] * (n // 4),
        "rule_desc": [f"rule {i % 5}" for i in range(n)], "label_tp": [i % 4 == 0 for i in range(n)],
        "rule_priority": ["low", "medium", "high", "critical"] * (n // 4),
        "triage_priority": [("critical" if i % 4 == 0 else "low") for i in range(n)],
        "fields": [json.dumps({"rule.description": "x"})] * n})


def test_eda_writes_outputs(tmp_path):
    files = eda.run(fake("rieger"), fake("ait"), tmp_path)
    assert len(files) >= 4 and all((tmp_path / f).exists() and (tmp_path / f).stat().st_size > 0 for f in files)
    s = json.loads((tmp_path / "summary.json").read_text())
    assert s["rieger"]["n"] == 40 and s["ait"]["n_tp"] == 10
