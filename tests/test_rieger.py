import collections
import json
import os

import pytest

from src.data import rieger
from src.data.schema import RECORD_COLUMNS


@pytest.mark.skipif(not os.path.isdir("data/raw/rieger178"), reason="cần dữ liệu gốc (data/DATA_CARD.md)")
def test_build_rieger():
    recs = rieger.build()
    assert len(recs) == 178
    assert all(set(r) == set(RECORD_COLUMNS) for r in recs)
    assert collections.Counter(r["label_tp"] for r in recs) == {True: 104, False: 74}
    assert collections.Counter(r["rule_priority"] for r in recs) == {"low": 136, "high": 25, "medium": 12, "critical": 5}
    assert all(r["dataset"] == "rieger" and r["scenario"] is None for r in recs)
    assert {r["source"] for r in recs} == {"wazuh", "suricata"}
    assert sum(r["source"] == "suricata" for r in recs) == 10
    assert len({r["alert_id"] for r in recs}) == 178
    for r in recs:
        f = json.loads(r["fields"])
        assert "rule.level" not in f
        assert isinstance(r["ts"], float) and isinstance(r["rule_level"], int)
    # description "MISSING" của file gốc không được đưa vào fields
    assert sum("rule.description" in json.loads(r["fields"]) for r in recs) == 177
