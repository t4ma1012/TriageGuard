from __future__ import annotations

import os
import time
from typing import Any

import requests


class OllamaClient:
    """HTTP client for the Ollama ``/api/chat`` endpoint."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout: float = 900,
        session: requests.Session | None = None,
    ) -> None:
        raw_url = (
            base_url
            if base_url is not None
            else (os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434")
        )
        if not raw_url.startswith(("http://", "https://")):
            raw_url = f"http://{raw_url}"
        self.base_url = raw_url.rstrip("/")
        self.timeout = timeout
        self.session = session if session is not None else requests.Session()

    def chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        schema: dict[str, Any] | None,
        options: dict[str, Any] | None,
        keep_alive: str = "30m",
    ) -> dict[str, Any]:
        """Send a non-streaming chat request and return normalized response metrics."""
        options = dict(options or {})
        think = options.pop("think", None)  # "think" là trường cấp cao của Ollama, không thuộc options
        body = {
            "model": model,
            "messages": messages,
            "format": schema,
            "stream": False,
            "options": options,
            "keep_alive": keep_alive,
        }
        if think is not None:
            body["think"] = think
        t0 = time.perf_counter()
        resp = self.session.post(
            f"{self.base_url}/api/chat",
            json=body,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        wall_s = time.perf_counter() - t0

        message = data.get("message") or {}
        return {
            "content": message.get("content", ""),
            "prompt_tokens": data.get("prompt_eval_count") or 0,
            "completion_tokens": data.get("eval_count") or 0,
            "prompt_eval_s": (data.get("prompt_eval_duration") or 0) / 1e9,
            "eval_s": (data.get("eval_duration") or 0) / 1e9,
            "total_s": (data.get("total_duration") or 0) / 1e9,
            "load_s": (data.get("load_duration") or 0) / 1e9,
            "wall_s": wall_s,
            "model": data.get("model") or model,
        }
