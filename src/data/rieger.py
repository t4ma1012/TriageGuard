"""Nạp và chuẩn hoá bộ dữ liệu Rieger-178 từ JSONL sang schema thống nhất."""
import copy
import json
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.data.schema import CFG, extract_fields, make_record


def build() -> list[dict]:
    """Đọc 178 alert Rieger từ tệp raw JSONL và chuyển sang danh sách record chuẩn."""
    raw_path = Path(CFG["rieger"]["raw"])
    records: list[dict] = []

    with raw_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            src = row["alert"]["_source"]
            desc = row.get("description")
            rule_desc = None if desc == "MISSING" else desc

            alert_copy = copy.deepcopy(src)
            if rule_desc is not None:
                alert_copy.setdefault("rule", {})["description"] = rule_desc

            fields = extract_fields(alert_copy)
            data = src.get("data") or {}
            is_suricata = isinstance(data, dict) and "alert" in data
            signature = (data.get("alert") or {}).get("signature") if is_suricata else None
            ts = datetime.fromisoformat(src["timestamp"]).timestamp()

            records.append(
                make_record(
                    alert_id=row["id"],
                    dataset="rieger",
                    scenario=None,
                    ts=ts,
                    source="suricata" if is_suricata else "wazuh",
                    host=fields.get("agent.name"),
                    rule_id=str(src["rule"].get("id")),
                    rule_level=int(row["rule_level"]),
                    rule_desc=rule_desc,
                    signature=signature,
                    fields=fields,
                    label_tp=(row["label"] == "TP"),
                    attack=None,
                    label_strength="manual",
                )
            )

    return records


def main() -> None:
    """Chạy build() và ghi kết quả ra tệp parquet cấu hình trong CFG['rieger']['out']."""
    records = build()
    df = pd.DataFrame(records)
    out_path = Path(CFG["rieger"]["out"])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_path, index=False)

    label_dist = df["label_tp"].value_counts().to_dict() if not df.empty else {}
    print(f"Đã ghi {len(df)} dòng ra {out_path}; phân bố nhãn (label_tp): {label_dist}")


if __name__ == "__main__":
    main()
