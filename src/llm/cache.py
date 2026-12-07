from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from src.llm.client import OllamaClient


def cache_key(
    model: str,
    messages: list[dict[str, Any]],
    schema: dict[str, Any] | None,
    options: dict[str, Any] | None,
) -> str:
    """Compute a deterministic SHA-256 hex digest for a chat request."""
    payload = json.dumps(
        {
            "model": model,
            "messages": messages,
            "schema": schema,
            "options": options,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def repair_jsonl_tail(path: Path) -> None:
    """Remove an incomplete trailing record, preserving complete JSON without a newline."""
    if not path.exists() or path.stat().st_size == 0:
        return
    with path.open("rb+") as f:
        f.seek(0, 2)
        end = f.tell()
        f.seek(end - 1)
        if f.read(1) == b"\n":
            return
        pos = end
        while pos:
            pos -= 1
            f.seek(pos)
            if f.read(1) == b"\n":
                pos += 1
                break
        f.seek(pos)
        try:
            json.loads(f.read().decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            f.truncate(pos)
        else:
            f.seek(0, 2)
            f.write(b"\n")


class JsonlCache:
    """Append-only JSONL cache storing LLM chat responses keyed by request hash."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._entries: dict[str, dict[str, Any]] = {}
        repair_jsonl_tail(self.path)
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        with self.path.open("r", encoding="utf-8") as f:
            lines = [ln.strip() for ln in f if ln.strip()]
        for i, line in enumerate(lines):
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                # Ignore a truncated/corrupted trailing line from an interrupted write.
                if i == len(lines) - 1:
                    break
                raise
            key = record.get("key")
            if key is not None and "result" in record:
                self._entries[key] = record["result"]

    def get(self, key: str) -> dict[str, Any] | None:
        """Return the cached result dict for ``key``, or ``None`` on a miss."""
        return self._entries.get(key)

    def put(self, key: str, model: str, result: dict[str, Any]) -> None:
        """Persist a single cache entry by appending and flushing to disk."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        record = {"key": key, "model": model, "result": result}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            f.flush()
        self._entries[key] = result


def cached_chat(
    client: OllamaClient | None,
    cache: JsonlCache,
    model: str,
    messages: list[dict[str, Any]],
    schema: dict[str, Any] | None,
    options: dict[str, Any] | None,
    keep_alive: str = "30m",
) -> tuple[dict[str, Any], bool]:
    """Return ``(result, from_cache)``, querying ``client`` on miss or raising ``KeyError`` offline."""
    key = cache_key(model, messages, schema, options)
    cached = cache.get(key)
    if cached is not None:
        return cached, True
    if client is None:
        raise KeyError(key)
    result = client.chat(model, messages, schema, options, keep_alive=keep_alive)
    cache.put(key, model, result)
    return result, False
