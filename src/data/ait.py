"""AIT-ADS -> schema thống nhất (đọc stream từ zip, gán nhãn, dedup).

Quy tắc nhãn (chi tiết + lý do: data/DATA_CARD.md, configs/ait_attackers.yaml):
  TP  nếu  (1) thời điểm nằm trong một khung tấn công của labels.csv
       và (2) rule có tần suất trong khung ≥ rule_ratio_min × ngoài khung (cùng kịch bản)
       và (3) alert có IP thuộc danh sách attacker của kịch bản, HOẶC alert không có IP nào (alert trên host).
  FP  trong mọi trường hợp còn lại.
triage_priority: FP -> low; TP -> theo pha tấn công (ait_phase_priority), vì rule.level của AIT không vượt mức medium.
Dedup: cùng (rule.id, host, tập IP, signature) trong dedup_window_s giây -> giữ alert đầu, cộng dup_count.
"""
import csv
import os

import pandas as pd
import yaml

from src.data.ait_enrich import ips_of, iter_alerts, load_windows, ts_of, window_of
from src.data.schema import CFG, extract_fields, get, make_record


def load_attackers(path="configs/ait_attackers.yaml"):
    with open(path) as f:
        cfg = yaml.safe_load(f)
    ratio_min = cfg.pop("rule_ratio_min")
    return {k: set(v) for k, v in cfg.items()}, ratio_min


def load_rule_ratios(path="results/data_audit/ait_rule_enrichment.csv"):
    """{(scenario, rule_id, rule_desc): rate_ratio} — sinh bởi src/data/ait_enrich.py.
    Phải gồm rule_desc: mọi alert Suricata dùng chung rule.id 86601, signature chỉ phân biệt được qua mô tả."""
    return {(r["scenario"], r["rule_id"], r["rule_desc"]): float(r["rate_ratio"]) for r in csv.DictReader(open(path))}


def label(t, ips, rule_ratio, windows, attacker_ips, ratio_min):
    """-> (label_tp, attack_phase, label_strength)."""
    phase = window_of(t, windows)
    if phase is None:
        return False, None, "outside_window"
    if rule_ratio < ratio_min:
        return False, phase, "window_common_rule"
    if not ips:
        return True, phase, "window+rule(host)"
    if ips & attacker_ips:
        return True, phase, "window+rule+ip"
    return False, phase, "window_rule_other_ip"


def is_protocol_noise(a) -> bool:
    """Suricata 'Generic Protocol Command Decode' (TLS/SMTP lỗi định dạng): không phản ánh hành vi attacker."""
    return get(a, "data.alert.category") == "Generic Protocol Command Decode" or \
        "Classification: Generic Protocol Command Decode" in str(a.get("full_log", ""))


def build_scenario(sc, windows, attacker_ips, ratio_min, rule_ratios, dedup_s):
    last = {}
    recs = []
    for a in iter_alerts(sc):
        t = ts_of(a)
        ips = ips_of(a)
        rid = str(get(a, "rule.id"))
        host = get(a, "predecoder.hostname") or get(a, "agent.name")
        sig = get(a, "data.alert.signature")
        key = (rid, host, frozenset(ips), sig)
        prev = last.get(key)
        if prev is not None and t - prev[0] < dedup_s:
            prev[1]["dup_count"] += 1
            continue
        tp, phase, strength = label(t, ips, rule_ratios.get((sc, rid, get(a, "rule.description")), 0.0), windows, attacker_ips, ratio_min)
        if tp and is_protocol_noise(a):  # audit T6b: lỗi TLS nền tới IP cổng/NAT bị gán nhầm TP
            tp, strength = False, "protocol_anomaly"
        fields = extract_fields(a)
        rec = make_record(
            alert_id=f"{sc}:{a.get('id')}", dataset="ait", scenario=sc, ts=t,
            source="suricata" if isinstance(get(a, "data.alert"), dict) else "wazuh",
            host=fields.get("predecoder.hostname") or fields.get("agent.name"),
            rule_id=rid, rule_level=int(get(a, "rule.level")), rule_desc=get(a, "rule.description"),
            signature=sig, fields=fields, label_tp=tp, attack=phase, label_strength=strength)
        if tp:  # AIT: ưu tiên của TP theo pha tấn công (configs/data.yaml: ait_phase_priority)
            rec["triage_priority"] = CFG["ait_phase_priority"][phase]
        rec["dup_count"] = 1
        last[key] = (t, rec)
        recs.append(rec)
    return recs


def main():
    windows = load_windows()
    attackers, ratio_min = load_attackers()
    ratios = load_rule_ratios()
    dfs = []
    for sc in sorted(windows):
        recs = build_scenario(sc, windows[sc], attackers[sc], ratio_min, ratios, CFG["ait"]["dedup_window_s"])
        df = pd.DataFrame(recs)
        print(f"{sc}: {len(df)} alert sau dedup, TP={int(df.label_tp.sum())}", flush=True)
        dfs.append(df)
    df = pd.concat(dfs, ignore_index=True)
    os.makedirs(os.path.dirname(CFG["ait"]["out"]), exist_ok=True)
    df.to_parquet(CFG["ait"]["out"], index=False)
    summ = df.groupby(["scenario", "label_tp", "triage_priority"]).size().rename("n").reset_index()
    summ.to_csv("results/data_audit/ait_label_summary.csv", index=False)
    df.groupby(["scenario", "label_strength"]).size().rename("n").reset_index().to_csv(
        "results/data_audit/ait_label_strength.csv", index=False)
    print(f"Tổng {len(df)} alert, TP={int(df.label_tp.sum())} -> {CFG['ait']['out']}")


if __name__ == "__main__":
    main()
