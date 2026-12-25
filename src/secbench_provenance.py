"""Field provenance audit of the pinned SecAlertBench artifact: key names, line numbers and counts only.

Never prints or stores payload values. -> results/secbench_alert5/provenance.json
"""
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src import secbench as s

RAW = Path("data/external/secalertbench_provenance/42a84889")
FIELDS = ["rule_name", "attack_type", "kill_chain_all", "proto", "method", "dport", "rsp_status"]
# nearest raw key by name; enterprise B/C equivalence is our reading, the artifact publishes no mapping
CANDIDATES = {"rule_name": ["threat_name", "event_name"], "attack_type": ["secondary_alert_type", "security_type"],
              "kill_chain_all": ["attack_stage"], "proto": [], "method": ["response_method"],
              "dport": ["destination_port"], "rsp_status": []}
ANNOTATION = re.compile(r"label|analyst|verdict|disposition|annotat|triage|review|status_by|handler", re.I)
CODED = re.compile(r"[^:|]+:0x[0-9a-fA-F]{8}(\|[^:|]+:0x[0-9a-fA-F]{8})*")


def key_lines(text):
    out = defaultdict(list)
    for i, line in enumerate(text.splitlines(), 1):
        m = re.match(r'\s*"([^"]+)"\s*:', line)
        if m:
            out[m[1]].append(i)
    return out


def single_valued(rows, a, b):
    seen = defaultdict(set)
    for r in rows:
        seen[r[a]].add(r[b])
    return dict(values=len(seen), mapping_to_one_value=sum(len(v) == 1 for v in seen.values()))


def main():
    raw, names = {}, {}
    for e in "abc":
        path = RAW / f"enterprise_{e}_examples.json"
        text = path.read_text()
        lines, examples = key_lines(text), json.loads(text)["examples"]
        raw[e] = dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(), examples=len(examples),
                      same_name={f: lines.get(f, []) for f in FIELDS},
                      candidate={f: {k: lines[k] for k in c if k in lines} for f, c in CANDIDATES.items()},
                      annotation_like_keys=[k for k in lines if ANNOTATION.search(k)])
        names[e] = {x.get(k) for x in examples for k in ("rule_name", "threat_name", "event_name")} - {None}
        if e == "a":  # +08:00 is assumed; the artifact states no time zone
            cst = timezone(timedelta(hours=8))
            raw[e]["seconds_from_write_date_to_timestamp"] = [
                (datetime.strptime(x["@timestamp"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=cst)
                 - datetime.fromtimestamp(x["write_date"], cst)).total_seconds() for x in examples]
            raw[e]["attack_type_equals_vuln_type"] = sum(x["attack_type"] == x["vuln_type"] for x in examples)
            raw[e]["kill_chain_code_is_last_code_of_kill_chain_all"] = sum(
                x["kill_chain_all"].endswith(x["kill_chain"]) for x in examples)
    _, _, rows = s.load()  # Label is already removed
    result = dict(
        revision=s.COMMIT, processed_sha256=s.SHA256, raw_examples=raw,
        processed=dict(
            rows=len(rows), nonempty={f: sum(str(r.get(f) if r.get(f) is not None else "").strip() not in ("", "nan")
                                             for r in rows) for f in FIELDS},
            kill_chain_in_enterprise_a_coded_format=sum(bool(CODED.fullmatch(str(r["kill_chain_all"]))) for r in rows),
            enterprise_or_time_keys=[k for k in rows[0] if re.search("enterprise|time|date", k)],
            rows_with_a_raw_example_rule_name={e: sum(r["rule_name"] in n for r in rows) for e, n in names.items()},
            rule_names_with_HTTP_prefix_as_in_enterprise_c=sum(str(r["rule_name"]).startswith("HTTP_") for r in rows),
            attack_type_values=len({r["attack_type"] for r in rows}),
            kill_chain_values=len({r["kill_chain_all"] for r in rows}),
            rule_name_to_attack_type=single_valued(rows, "rule_name", "attack_type"),
            rule_name_to_kill_chain=single_valued(rows, "rule_name", "kill_chain_all"),
            attack_type_to_kill_chain=single_valued(rows, "attack_type", "kill_chain_all")))
    s.Path("results/secbench_alert5").mkdir(parents=True, exist_ok=True)
    s.Path("results/secbench_alert5/provenance.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
