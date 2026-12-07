import json

import pytest

from src.llm.cache import JsonlCache
from src.llm.parse import OUTPUT_SCHEMA, ParseError, parse_output
from src.llm.runner import run_items

GOOD = '{"is_true_positive": true, "priority": "High", "confidence": 0.8, "rationale": "x"}'


def test_parse_ok_and_normalizes_priority():
    out = parse_output(GOOD)
    assert out == {"is_true_positive": True, "priority": "high", "confidence": 0.8, "rationale": "x"}


@pytest.mark.parametrize("bad", ["not json", '{"is_true_positive": true}',
                                 '{"is_true_positive": true, "priority": "urgent", "confidence": 0.5, "rationale": ""}',
                                 '{"is_true_positive": true, "priority": "low", "confidence": 1.5, "rationale": ""}'])
def test_parse_rejects(bad):
    with pytest.raises(ParseError):
        parse_output(bad)


def test_schema_shape():
    assert set(OUTPUT_SCHEMA["required"]) == {"is_true_positive", "priority", "confidence", "rationale"}


class SeqClient:
    """Trả lần lượt các content; ghi lại options để kiểm tra seed khi retry."""

    def __init__(self, contents):
        self.contents, self.opts = list(contents), []

    def chat(self, model, messages, schema, options, keep_alive="30m"):
        self.opts.append(dict(options))
        return {"content": self.contents.pop(0), "prompt_tokens": 10, "completion_tokens": 5,
                "prompt_eval_s": 1.0, "eval_s": 0.5, "total_s": 1.5, "load_s": 0.0, "wall_s": 1.6, "model": model}


def msgs(item):
    return [{"role": "user", "content": item["text"]}]


def fallback(item):
    return {"is_true_positive": True, "priority": "medium", "confidence": 0.6}


def test_runner_retry_fallback_and_resume(tmp_path):
    items = [{"alert_id": "a", "text": "A"}, {"alert_id": "b", "text": "B"}]
    client = SeqClient(["oops", GOOD, "bad", "bad", "bad"])
    out = tmp_path / "pred.jsonl"
    rows = run_items(items, msgs, client, JsonlCache(tmp_path / "c.jsonl"), "m", {"seed": 7, "temperature": 0},
                     OUTPUT_SCHEMA, fallback, out, retries=2)
    a, b = rows
    assert a["source"] == "llm" and a["valid_first"] is False and a["n_attempts"] == 2 and a["priority"] == "high"
    assert a["needs_review"] is False
    assert b["source"] == "fallback" and b["needs_review"] is True and b["n_attempts"] == 3
    assert b["is_true_positive"] is True and b["priority"] == "medium" and b["rationale"] == ""
    assert [o["seed"] for o in client.opts] == [7, 8, 7, 8, 9]  # retry đổi seed -> khoá cache khác
    assert a["prompt_tokens"] == 20 and a["total_s"] == 3.0     # cộng dồn qua các lần thử
    lines = [json.loads(x) for x in out.read_text().splitlines()]
    assert [r["alert_id"] for r in lines] == ["a", "b"]
    # chạy lại: đã có trong out -> bỏ qua, không gọi client
    client2 = SeqClient([])
    rows2 = run_items(items, msgs, client2, JsonlCache(tmp_path / "c.jsonl"), "m", {"seed": 7, "temperature": 0},
                      OUTPUT_SCHEMA, fallback, out, retries=2)
    assert client2.opts == [] and [r["alert_id"] for r in rows2] == ["a", "b"]
    assert len(out.read_text().splitlines()) == 2


def test_runner_offline_uses_cache_only(tmp_path):
    items = [{"alert_id": "a", "text": "A"}]
    cache = JsonlCache(tmp_path / "c.jsonl")
    run_items(items, msgs, SeqClient([GOOD]), cache, "m", {"seed": 1}, OUTPUT_SCHEMA, fallback, tmp_path / "p1.jsonl")
    rows = run_items(items, msgs, None, JsonlCache(tmp_path / "c.jsonl"), "m", {"seed": 1}, OUTPUT_SCHEMA, fallback,
                     tmp_path / "p2.jsonl")
    assert rows[0]["source"] == "llm" and rows[0]["from_cache"] is True
