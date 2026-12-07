"""Tạo bộ audit nhãn AIT (T6b): 50 TP + 25 FP trong khung tấn công + 25 FP ngoài khung, seed cố định.

Người chấm thấy: alert đã ẩn danh + ngữ cảnh kịch bản (pha tấn công đang diễn ra hoặc khoảng cách tới pha gần nhất,
token IP attacker). KHÔNG thấy nhãn. Đáp án lưu riêng ở audit_key.csv để tính precision nhãn sau khi chấm.
"""
import json
import os

import pandas as pd

from src.data.ait import load_attackers
from src.data.ait_enrich import load_windows
from src.data.schema import CFG, anon_ip, render

OUT = "results/data_audit"


def context(row, windows, attackers):
    t = row.ts
    w = windows[row.scenario]
    if isinstance(row.attack, str):
        where = f"ĐANG trong pha tấn công '{row.attack}'"
    else:
        d = min(min(abs(t - s), abs(t - e)) for s, e, _ in w)
        where = f"KHÔNG trong pha tấn công nào (cách pha gần nhất {d / 3600:.1f} giờ)"
    att = ", ".join(anon_ip(ip) for ip in sorted(attackers[row.scenario]))
    return f"Kịch bản: {row.scenario} | Thời điểm: {where}\nIP liên quan attacker (đã ẩn danh): {att}"


def main(seed=CFG["seed"], tag=""):
    df = pd.read_parquet(CFG["ait"]["out"])
    windows = load_windows()
    attackers, _ = load_attackers()
    parts = [
        df[df.label_tp].sample(50, random_state=seed).assign(stratum="TP"),
        df[~df.label_tp & df.attack.notna()].sample(25, random_state=seed).assign(stratum="FP_in_window"),
        df[~df.label_tp & df.attack.isna()].sample(25, random_state=seed).assign(stratum="FP_outside"),
    ]
    s = pd.concat(parts).sample(frac=1, random_state=seed).reset_index(drop=True)
    s["item_id"] = [f"A{i:03d}" for i in range(len(s))]
    s["text"] = [context(r, windows, attackers) + "\n---\n" + render(json.loads(r.fields), rule_level=r.rule_level)
                 for r in s.itertuples()]
    os.makedirs(OUT, exist_ok=True)
    s[["item_id", "text"]].to_csv(f"{OUT}/audit_input{tag}.csv", index=False)
    s[["item_id", "alert_id", "scenario", "stratum", "label_tp", "label_strength", "attack"]].to_csv(
        f"{OUT}/audit_key{tag}.csv", index=False)
    print(s.stratum.value_counts().to_string())


if __name__ == "__main__":
    main()
