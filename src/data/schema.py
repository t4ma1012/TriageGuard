"""Schema thống nhất cho alert Wazuh/Suricata (Rieger-178 và AIT-ADS).

Mỗi alert -> 1 dict phẳng (xem RECORD_COLUMNS). Trường `fields` là JSON của các trường
đã lọc theo whitelist + ẩn danh; `render()` biến nó thành văn bản ngắn cho prompt/TF-IDF.
"""
import hashlib
import hmac
import ipaddress
import json
import os
import re

import yaml

with open("configs/data.yaml") as _f:
    CFG = yaml.safe_load(_f)

PRIORITIES = ["low", "medium", "high", "critical"]

RECORD_COLUMNS = [
    "alert_id", "dataset", "scenario", "ts", "source", "host", "rule_id", "rule_level",
    "rule_desc", "signature", "fields", "label_tp", "rule_priority", "triage_priority",
    "attack", "label_strength",
]

# Trường giữ lại cho prompt (đường dẫn đã làm phẳng, theo thứ tự ưu tiên khi cắt bớt).
WHITELIST = [
    "rule.description", "rule.groups", "rule.mitre.tactic", "rule.mitre.technique",
    "data.alert.signature", "data.alert.category", "data.alert.severity",
    "agent.name", "predecoder.hostname", "predecoder.program_name", "decoder.name", "location",
    "data.srcip", "data.src_ip", "data.srcport", "data.src_port",
    "data.dstip", "data.dest_ip", "data.dstport", "data.dest_port", "data.proto", "data.app_proto",
    "data.srcuser", "data.dstuser", "data.command",
    "data.http.http_method", "data.http.url", "data.http.status", "data.http.http_user_agent", "data.http.hostname",
    "data.url", "data.id",
    "data.win.system.eventID", "data.win.eventdata.image", "data.win.eventdata.parentImage",
    "data.win.eventdata.commandLine", "data.win.eventdata.parentCommandLine",
    "data.win.eventdata.targetFilename", "data.win.eventdata.user", "data.win.eventdata.targetUserName",
    "full_log", "data.win.system.message",
]
IP_KEYS = {"data.srcip", "data.src_ip", "data.dstip", "data.dest_ip", "agent.ip"}
USER_KEYS = {"data.srcuser", "data.dstuser", "data.win.eventdata.user", "data.win.eventdata.targetUserName"}
HOST_KEYS = {"agent.name", "predecoder.hostname", "data.http.hostname"}
MAX_VALUE_CHARS = 300
IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def _salt() -> bytes:
    a = CFG["anonymize"]
    return os.environ.get(a["salt_env"], a["default_salt"]).encode()


def _tok(kind: str, value: str) -> str:
    h = hmac.new(_salt(), value.encode(), hashlib.sha256).hexdigest()[:8]
    return f"{kind}-{h}"


def anon_ip(ip: str) -> str:
    """IP -> token giữ thông tin private/public (giúp suy luận) nhưng ẩn giá trị."""
    try:
        priv = ipaddress.ip_address(ip).is_private
    except ValueError:
        return _tok("ip", ip)
    return _tok("ip-priv" if priv else "ip-pub", ip)


def anon_text(s: str) -> str:
    return IPV4_RE.sub(lambda m: anon_ip(m.group(0)), s)


def flatten(d, prefix=""):
    for k, v in d.items():
        if isinstance(v, dict):
            yield from flatten(v, prefix + k + ".")
        else:
            yield prefix + k, v


def get(d, path):
    for p in path.split("."):
        d = d.get(p) if isinstance(d, dict) else None
    return d


def level_to_priority(level) -> str:
    for name, (lo, hi) in CFG["level_to_priority"].items():
        if lo <= int(level) <= hi:
            return name
    raise ValueError(f"rule level ngoài khoảng: {level}")


def triage_priority(label_tp: bool, rule_priority: str) -> str:
    """D3 trong PLAN: FP -> low; TP -> giữ mức của rule."""
    return rule_priority if label_tp else "low"


def extract_fields(alert: dict) -> dict:
    """Lọc whitelist + ẩn danh + cắt giá trị dài. Không bao giờ chứa rule.level hay nhãn."""
    flat = dict(flatten(alert))
    out = {}
    for k in WHITELIST:
        v = flat.get(k)
        if v in (None, "", []):
            continue
        if isinstance(v, list):
            v = ", ".join(map(str, v))
        v = str(v)
        if k in IP_KEYS:
            v = anon_ip(v)
        elif k in USER_KEYS:
            v = _tok("user", v.lower())
        elif k in HOST_KEYS:
            v = _tok("host", v.lower())
        else:
            v = anon_text(v)
        out[k] = v[:MAX_VALUE_CHARS]
    return out


def render(fields: dict, rule_level=None, max_chars=None, drop_groups=()) -> str:
    """Văn bản `key: value` cho prompt. rule_level=None -> giấu mức rule (cấu hình đối chiếu Rieger).
    drop_groups: tiền tố trường bỏ đi cho ablation (vd 'rule.', 'data.http')."""
    if max_chars is None:
        max_chars = CFG["prompt"]["max_alert_tokens"] * 4  # ước lượng 1 token ≈ 4 ký tự
    lines = [] if rule_level is None else [f"rule.level: {rule_level}"]
    for k, v in fields.items():
        if any(k.startswith(g) for g in drop_groups):
            continue
        lines.append(f"{k}: {v}")
    text, n = [], 0
    for ln in lines:
        if n + len(ln) + 1 > max_chars:
            break
        text.append(ln)
        n += len(ln) + 1
    return "\n".join(text)


def make_record(**kw) -> dict:
    rec = {c: kw.get(c) for c in RECORD_COLUMNS}
    rec["fields"] = json.dumps(kw["fields"], ensure_ascii=False)
    rec["rule_priority"] = level_to_priority(kw["rule_level"])
    rec["triage_priority"] = triage_priority(kw["label_tp"], rec["rule_priority"])
    return rec
