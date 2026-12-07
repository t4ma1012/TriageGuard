from __future__ import annotations

import json
import math
from typing import Any

import jsonschema

OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["is_true_positive", "priority", "confidence", "rationale"],
    "properties": {
        "is_true_positive": {"type": "boolean"},
        "priority": {
            "type": "string",
            "enum": ["low", "medium", "high", "critical"],
        },
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "rationale": {"type": "string"},
    },
    "additionalProperties": False,
}


class ParseError(ValueError):
    """Raised when LLM output cannot be parsed or fails schema validation."""


def parse_output(content: str, schema: dict[str, Any] | None = None) -> dict[str, Any]:
    """Parse JSON LLM output, normalize priority to lowercase, and validate against OUTPUT_SCHEMA."""
    try:
        data = json.loads(content)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ParseError(f"Invalid JSON: {exc}") from exc

    if isinstance(data, dict) and isinstance(data.get("priority"), str):
        data = {**data, "priority": data["priority"].lower()}

    try:
        jsonschema.validate(instance=data, schema=schema or OUTPUT_SCHEMA)
    except jsonschema.ValidationError as exc:
        raise ParseError(f"Schema validation failed: {exc.message}") from exc

    if not math.isfinite(float(data["confidence"])):
        raise ParseError("confidence must be finite")

    extra = {k: data[k] for k in ("evidence_fields", "next_steps") if k in data}  # schema UC4
    return {
        **extra,
        "is_true_positive": bool(data["is_true_positive"]),
        "priority": str(data["priority"]),
        "confidence": float(data["confidence"]),
        "rationale": str(data["rationale"]),
    }
