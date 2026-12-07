from src.data import ait

W = [(100.0, 200.0, "scan"), (300.0, 310.0, "webshell")]
ATT = {"10.0.0.9"}


def lab(t, ips, ratio):
    return ait.label(t, set(ips), ratio, W, ATT, ratio_min=10)


def test_outside_window_is_fp():
    assert lab(50, ["10.0.0.9"], 1000)[:2] == (False, None)


def test_common_rule_in_window_is_fp():
    assert lab(150, ["10.0.0.9"], 2.0) == (False, "scan", "window_common_rule")


def test_enriched_rule_attacker_ip_is_tp():
    assert lab(305, ["10.0.0.9", "10.0.0.1"], 50) == (True, "webshell", "window+rule+ip")


def test_enriched_rule_other_ip_is_fp():
    assert lab(150, ["10.0.0.1"], 50)[0] is False


def test_host_alert_without_ip_is_tp_when_rule_enriched():
    assert lab(150, [], 50) == (True, "scan", "window+rule(host)")


def test_window_edges_inclusive():
    assert lab(100, [], 50)[0] and lab(200, [], 50)[0]


def test_protocol_noise_is_fp():
    from src.data.ait import is_protocol_noise
    assert is_protocol_noise({"data": {"alert": {"category": "Generic Protocol Command Decode"}}})
    assert is_protocol_noise({"full_log": "[**] SURICATA TLS [Classification: Generic Protocol Command Decode] x"})
    assert not is_protocol_noise({"full_log": "GET /wp-admin 404"})


def test_rule_ratio_key_includes_description(tmp_path):
    p = tmp_path / "r.csv"
    p.write_text("scenario,rule_id,rule_desc,n_in,n_out,rate_ratio\nfox,86601,Nmap,24,0,1265.2\nfox,86601,TLS,1,31,1.6\n")
    r = ait.load_rule_ratios(str(p))
    assert r[("fox", "86601", "Nmap")] == 1265.2 and r[("fox", "86601", "TLS")] == 1.6
