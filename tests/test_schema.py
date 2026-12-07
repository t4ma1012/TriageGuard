import json

from src.data import schema as S


def test_level_to_priority_matches_rieger_mapping():
    assert [S.level_to_priority(x) for x in (3, 6, 7, 11, 12, 14, 15)] == [
        "low", "low", "medium", "medium", "high", "high", "critical"]


def test_triage_priority_fp_is_low():
    assert S.triage_priority(False, "critical") == "low"
    assert S.triage_priority(True, "high") == "high"


def test_anon_ip_stable_and_keeps_private_flag():
    a, b = S.anon_ip("10.0.0.1"), S.anon_ip("10.0.0.1")
    assert a == b and a.startswith("ip-priv-") and "10.0.0.1" not in a
    assert S.anon_ip("8.8.8.8").startswith("ip-pub-")


def test_extract_fields_drops_level_and_anonymizes():
    alert = {"rule": {"level": 12, "description": "SSH brute force from 192.168.1.5"},
             "agent": {"name": "WebSrv", "ip": "10.1.1.1"},
             "data": {"srcip": "203.0.113.9", "srcuser": "alice"},
             "full_log": "x" * 1000}
    f = S.extract_fields(alert)
    blob = json.dumps(f)
    assert "rule.level" not in f and "12" not in f.get("rule.description", "")
    assert "192.168.1.5" not in blob and "203.0.113.9" not in blob and "alice" not in blob and "WebSrv" not in blob
    assert len(f["full_log"]) == S.MAX_VALUE_CHARS


def test_render_level_toggle_budget_and_ablation():
    f = {"rule.description": "a", "data.http.url": "b" * 50, "full_log": "c" * 5000}
    assert "rule.level" not in S.render(f)
    assert S.render(f, rule_level=7).startswith("rule.level: 7")
    assert len(S.render(f, max_chars=100)) <= 100
    assert "data.http.url" not in S.render(f, drop_groups=("data.http",))


def test_make_record_sets_both_priorities():
    r = S.make_record(alert_id="1", rule_level=15, label_tp=False, fields={"rule.description": "x"})
    assert r["rule_priority"] == "critical" and r["triage_priority"] == "low"
    assert set(r) == set(S.RECORD_COLUMNS)
