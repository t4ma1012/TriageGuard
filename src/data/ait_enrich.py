"""Bước 1 của gán nhãn AIT-ADS: đo mức 'giàu' (enrichment) của IP và rule trong khung tấn công.

labels.csv chỉ có khung thời gian từng pha tấn công, không có IP attacker. Ta tính, cho mỗi kịch bản,
tần suất (alert/giây) của mỗi IP và rule trong khung tấn công so với ngoài khung. IP attacker được
chọn từ bảng này (xem configs/ait_attackers.yaml, có ghi bằng chứng) — không chọn tự động mù.
Kết quả: results/data_audit/ait_ip_enrichment.csv, ait_rule_enrichment.csv
"""
import collections
import csv
import json
import os
import zipfile
from datetime import datetime

from src.data.schema import CFG, get

IP_FIELDS = ["data.srcip", "data.src_ip", "data.dstip", "data.dest_ip"]


def load_windows(path=None):
    w = collections.defaultdict(list)
    for r in csv.DictReader(open(path or CFG["ait"]["labels"])):
        w[r["scenario"]].append((float(r["start"]), float(r["end"]), r["attack"]))
    return {k: sorted(v) for k, v in w.items()}


def ts_of(alert) -> float:
    return datetime.fromisoformat(alert["@timestamp"].replace("Z", "+00:00")).timestamp()


def window_of(t, windows):
    for s, e, name in windows:
        if s <= t <= e:
            return name
    return None


def ips_of(alert) -> set:
    out = set()
    for k in IP_FIELDS:
        v = get(alert, k)
        if v:
            out.add(str(v).rsplit(":", 1)[0] if str(v).count(":") == 1 else str(v))  # bỏ ":port"
    return out


def iter_alerts(scenario, zpath=None):
    with zipfile.ZipFile(zpath or CFG["ait"]["zip"]) as z, z.open(f"{scenario}_wazuh.json") as f:
        for line in f:
            yield json.loads(line)


def enrich(scenario, windows):
    ip_in, ip_out, ru_in, ru_out = (collections.Counter() for _ in range(4))
    tmin, tmax, n = float("inf"), 0.0, 0
    for a in iter_alerts(scenario):
        t = ts_of(a)
        tmin, tmax, n = min(tmin, t), max(tmax, t), n + 1
        w = window_of(t, windows)
        (ip_in if w else ip_out).update(ips_of(a))
        (ru_in if w else ru_out)[(get(a, "rule.id"), get(a, "rule.description"))] += 1
    dur_in = sum(e - s for s, e, _ in windows)
    dur_out = max(tmax - tmin - dur_in, 1.0)
    ratio = lambda ci, co: (ci / dur_in) / ((co + 1) / dur_out)
    ips = [(scenario, ip, ip_in[ip], ip_out[ip], round(ratio(ip_in[ip], ip_out[ip]), 1)) for ip in ip_in]
    rules = [(scenario, rid, desc, ru_in[(rid, desc)], ru_out[(rid, desc)], round(ratio(ru_in[(rid, desc)], ru_out[(rid, desc)]), 1))
             for rid, desc in ru_in]
    print(f"{scenario}: {n} alerts, {tmin:.0f}-{tmax:.0f}, windows {windows[0][0]:.0f}-{windows[-1][1]:.0f}", flush=True)
    return ips, rules


def main():
    os.makedirs("results/data_audit", exist_ok=True)
    windows = load_windows()
    all_ips, all_rules = [], []
    for sc in sorted(windows):
        ips, rules = enrich(sc, windows[sc])
        all_ips += ips
        all_rules += rules
    with open("results/data_audit/ait_ip_enrichment.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "ip", "n_in", "n_out", "rate_ratio"])
        w.writerows(sorted(all_ips, key=lambda r: (r[0], -r[2])))
    with open("results/data_audit/ait_rule_enrichment.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "rule_id", "rule_desc", "n_in", "n_out", "rate_ratio"])
        w.writerows(sorted(all_rules, key=lambda r: (r[0], -r[3])))


if __name__ == "__main__":
    main()
