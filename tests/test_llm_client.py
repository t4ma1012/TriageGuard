import json

from src.llm.cache import JsonlCache, cache_key, cached_chat
from src.llm.client import OllamaClient


class FakeResp:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self):
        self.calls = []

    def post(self, url, json=None, timeout=None):
        self.calls.append((url, json))
        return FakeResp({"message": {"role": "assistant", "content": '{"is_true_positive": true}'},
                         "prompt_eval_count": 120, "eval_count": 30,
                         "prompt_eval_duration": 2_000_000_000, "eval_duration": 500_000_000,
                         "total_duration": 2_600_000_000, "load_duration": 100_000_000})


MSGS = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
SCHEMA = {"type": "object"}


def test_client_request_and_parse():
    sess = FakeSession()
    c = OllamaClient(base_url="http://h:1", session=sess)
    r = c.chat("m1", MSGS, SCHEMA, {"seed": 1, "temperature": 0}, keep_alive="30m")
    url, body = sess.calls[0]
    assert url == "http://h:1/api/chat"
    assert body["model"] == "m1" and body["messages"] == MSGS and body["format"] == SCHEMA
    assert body["stream"] is False and body["options"] == {"seed": 1, "temperature": 0} and body["keep_alive"] == "30m"
    assert r["content"] == '{"is_true_positive": true}'
    assert (r["prompt_tokens"], r["completion_tokens"]) == (120, 30)
    assert abs(r["prompt_eval_s"] - 2.0) < 1e-9 and abs(r["eval_s"] - 0.5) < 1e-9 and abs(r["total_s"] - 2.6) < 1e-9
    assert r["wall_s"] >= 0


def test_cache_key_stable_and_sensitive():
    k1 = cache_key("m", MSGS, SCHEMA, {"seed": 1, "temperature": 0})
    k2 = cache_key("m", MSGS, SCHEMA, {"temperature": 0, "seed": 1})  # thứ tự khoá không ảnh hưởng
    assert k1 == k2 and len(k1) == 64
    assert k1 != cache_key("m", MSGS, SCHEMA, {"seed": 2, "temperature": 0})
    assert k1 != cache_key("m2", MSGS, SCHEMA, {"seed": 1, "temperature": 0})


def test_cached_chat_hits_cache_and_persists(tmp_path):
    p = tmp_path / "c.jsonl"
    sess = FakeSession()
    c = OllamaClient(session=sess)
    cache = JsonlCache(p)
    r1, hit1 = cached_chat(c, cache, "m", MSGS, SCHEMA, {"seed": 1})
    r2, hit2 = cached_chat(c, cache, "m", MSGS, SCHEMA, {"seed": 1})
    assert (hit1, hit2) == (False, True) and r1 == r2 and len(sess.calls) == 1
    # mở lại từ đĩa: vẫn trúng cache, không gọi model
    r3, hit3 = cached_chat(OllamaClient(session=FakeSession()), JsonlCache(p), "m", MSGS, SCHEMA, {"seed": 1})
    assert hit3 and r3 == r1
    line = json.loads(p.read_text().splitlines()[0])
    assert line["key"] == cache_key("m", MSGS, SCHEMA, {"seed": 1}) and line["model"] == "m"


def test_cached_chat_offline_miss_raises(tmp_path):
    cache = JsonlCache(tmp_path / "c.jsonl")
    try:
        cached_chat(None, cache, "m", MSGS, SCHEMA, {})
    except KeyError:
        pass
    else:
        raise AssertionError("offline (client=None) + cache miss phải raise KeyError")
