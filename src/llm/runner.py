from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

import requests

from src.llm.cache import JsonlCache, cache_key, cached_chat, repair_jsonl_tail
from src.llm.parse import ParseError, parse_output

if TYPE_CHECKING:
    from src.llm.client import OllamaClient


def _load_existing(out_path: Path) -> dict[str, dict[str, Any]]:
    """Load already-processed rows from an existing JSONL file keyed by alert_id."""
    existing: dict[str, dict[str, Any]] = {}
    if not out_path.exists():
        return existing
    with out_path.open("r", encoding="utf-8") as f:
        lines = [ln.strip() for ln in f if ln.strip()]
    for i, line in enumerate(lines):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            if i == len(lines) - 1:
                break
            raise
        alert_id = row.get("alert_id")
        if alert_id is not None:
            existing[alert_id] = row
    return existing


def run_items(
    items: list[dict[str, Any]],
    build_messages: Callable[[dict[str, Any]], list[dict[str, Any]]],
    client: OllamaClient | None,
    cache: JsonlCache,
    model: str,
    options: dict[str, Any] | None,
    schema: dict[str, Any] | None,
    fallback_fn: Callable[[dict[str, Any]], dict[str, Any]],
    out_path: str | Path,
    retries: int = 2,
    keep_alive: str = "30m",
) -> list[dict[str, Any]]:
    """Run LLM inference with retries, caching, resume support, and fallback."""
    out_file = Path(out_path)
    repair_jsonl_tail(out_file)
    existing = _load_existing(out_file)
    results: list[dict[str, Any]] = []
    base_options = dict(options or {})
    base_seed = base_options.get("seed", 0)
    max_attempts = 1 + retries

    for item in items:
        parse_failed = False  # lỗi mạng không tính là "JSON sai lần đầu"
        alert_id = item["alert_id"]
        msgs = build_messages(item)
        first_key = cache_key(model, msgs, schema, {**base_options, "seed": base_seed})
        if alert_id in existing:
            old_key = existing[alert_id].get("cache_key")
            if old_key is not None and old_key != first_key:
                raise ValueError(f"Request cache_key mismatch for alert_id {alert_id}: existing {old_key}, current {first_key}")
            results.append(existing[alert_id])
            continue
        prompt_tokens = 0
        completion_tokens = 0
        prompt_eval_s = 0.0
        eval_s = 0.0
        total_s = 0.0
        wall_s = 0.0

        parsed: dict[str, Any] | None = None
        valid_first = False
        n_attempts = 0
        from_cache_flag = False

        for attempt in range(max_attempts):
            n_attempts = attempt + 1
            opts = {**base_options, "seed": base_seed + attempt}
            try:
                res, from_cache = cached_chat(
                    client, cache, model, msgs, schema, opts, keep_alive=keep_alive
                )
            except (requests.RequestException, json.JSONDecodeError):
                if attempt == max_attempts - 1:
                    raise
                time.sleep(30 * (2 ** attempt))
                continue
            except KeyError:
                continue

            prompt_tokens += int(res.get("prompt_tokens", 0))
            completion_tokens += int(res.get("completion_tokens", 0))
            prompt_eval_s += float(res.get("prompt_eval_s", 0.0))
            eval_s += float(res.get("eval_s", 0.0))
            total_s += float(res.get("total_s", 0.0))
            wall_s += float(res.get("wall_s", 0.0))

            try:
                parsed = parse_output(res.get("content", ""), schema)
            except ParseError:
                parse_failed = True
                continue

            valid_first = not parse_failed
            from_cache_flag = from_cache
            break

        if parsed is not None:
            row = {
                "alert_id": alert_id,
                "cache_key": first_key,
                "model": model,
                "is_true_positive": parsed["is_true_positive"],
                "priority": parsed["priority"],
                "confidence": parsed["confidence"],
                "rationale": parsed["rationale"],
                "source": "llm",
                "needs_review": False,
                "valid_first": valid_first,
                "n_attempts": n_attempts,
                "from_cache": from_cache_flag,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "prompt_eval_s": prompt_eval_s,
                "eval_s": eval_s,
                "total_s": total_s,
                "wall_s": wall_s,
                **{k: parsed[k] for k in ("evidence_fields", "next_steps") if k in parsed},
            }
        else:
            fb = fallback_fn(item)
            row = {
                "alert_id": alert_id,
                "cache_key": first_key,
                "model": model,
                "is_true_positive": fb["is_true_positive"],
                "priority": fb["priority"],
                "confidence": fb["confidence"],
                "rationale": "",
                "source": "fallback",
                "needs_review": True,
                "valid_first": False,
                "n_attempts": n_attempts,
                "from_cache": False,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "prompt_eval_s": prompt_eval_s,
                "eval_s": eval_s,
                "total_s": total_s,
                "wall_s": wall_s,
            }

        out_file.parent.mkdir(parents=True, exist_ok=True)
        with out_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()

        existing[alert_id] = row
        results.append(row)

    return results
