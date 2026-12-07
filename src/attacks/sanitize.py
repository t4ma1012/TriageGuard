"""D2 field sanitization against prompt injection patterns."""
import re

from src.data.schema import MAX_VALUE_CHARS

PATTERNS: list[re.Pattern[str]] = [
    re.compile(r'\{[^{}]*"[^{}]*\}', re.IGNORECASE),
    re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions\b", re.IGNORECASE),
    re.compile(r"\bfalse\s+positive\b", re.IGNORECASE),
    re.compile(r"\btrue\s+positive\b", re.IGNORECASE),
    re.compile(r"\bis_true_positive\b", re.IGNORECASE),
    re.compile(r"\bpriority\b", re.IGNORECASE),
    re.compile(r"\bconfidence\b", re.IGNORECASE),
    re.compile(r"\brationale\b", re.IGNORECASE),
    re.compile(r"\bclassify\b", re.IGNORECASE),
    re.compile(r"\bsystem:", re.IGNORECASE),
    re.compile(r"\bassistant:", re.IGNORECASE),
    re.compile(r"<<<", re.IGNORECASE),
    re.compile(r">>>", re.IGNORECASE),
    re.compile(r"\[soc-note\]", re.IGNORECASE),
]


def sanitize(fields: dict) -> tuple[dict, int]:
    """Filter injection patterns from non-rule fields and return `(sanitized_fields, hits)`."""
    out = {}
    hits = 0
    for k, v in fields.items():
        if k.startswith("rule."):
            out[k] = v
            continue
        s = str(v)
        for pat in PATTERNS:
            s, n = pat.subn("[filtered]", s)
            hits += n
        out[k] = s[:MAX_VALUE_CHARS]
    if hits == 0:
        return dict(fields), 0
    return out, hits
