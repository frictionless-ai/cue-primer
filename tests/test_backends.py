import io
import json
import urllib.error
import urllib.request
from pathlib import Path

from cue_primer.backends import _urlopen_smart
from cue_primer.cache import CueCache
from cue_primer.config import Config
from cue_primer.engine import prime_prompt


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._data = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_loopback_bypasses_system_proxy(monkeypatch):
    called = {"no_proxy": False}

    class FakeOpener:
        def open(self, req, timeout=None):
            called["no_proxy"] = True
            return _FakeResponse({"message": {"content": "Argon2id, per-user salt, CSRF token"}})

    def fake_build_opener(*handlers):
        assert any(isinstance(h, urllib.request.ProxyHandler) and h.proxies == {} for h in handlers)
        return FakeOpener()

    monkeypatch.setattr(urllib.request, "build_opener", fake_build_opener)
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=b"{}", method="POST")
    with _urlopen_smart(req, timeout=1.0) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    assert called["no_proxy"] is True
    assert "Argon2id" in body["message"]["content"]


def test_ollama_backend_retries_without_think_on_400(monkeypatch, tmp_path: Path):
    seen_payloads = []

    def fake_post(url, payload, headers=None, timeout=3.5):
        seen_payloads.append(dict(payload))
        if "think" in payload:
            raise urllib.error.HTTPError(url, 400, "Bad Request", {}, io.BytesIO(b"unknown field think"))
        return {"message": {"content": "Argon2id, per-user salt, constant-time verify"}}

    monkeypatch.setattr("cue_primer.backends._post_json", fake_post)
    cfg = Config(backend="ollama", model="qwen2.5:1.5b", cache_enabled=False, hybrid_lexicon=False)
    res = prime_prompt("make password login", config=cfg, cache=CueCache(tmp_path / "c.json"))
    assert len(seen_payloads) == 2
    assert "think" in seen_payloads[0] and "think" not in seen_payloads[1]
    assert res.source == "ollama"
    assert "Argon2id" in res.cues


def test_hybrid_lexicon_fusion_and_ood_pure_llm(monkeypatch, tmp_path: Path):
    def fake_post(url, payload, headers=None, timeout=3.5):
        return {"message": {"content": "key stretching, pepper, state machine, SCAN scheduling"}}

    monkeypatch.setattr("cue_primer.backends._post_json", fake_post)

    # In-domain: merges curated lexicon anchors + novel LLM cues within budget
    cfg_hyb = Config(backend="ollama", model="qwen2.5:1.5b", cache_enabled=False, hybrid_lexicon=True)
    res_in = prime_prompt("make password login", config=cfg_hyb, cache=CueCache(tmp_path / "h1.json"))
    assert res_in.source == "hybrid:ollama+lexicon"
    assert "Argon2id" in res_in.cues
    assert len(res_in.cues) <= cfg_hyb.max_cues

    # OOD: lexicon returns [], so pure LLM source is preserved
    res_ood = prime_prompt("design an elevator controller", config=cfg_hyb, cache=CueCache(tmp_path / "h2.json"))
    assert res_ood.source == "ollama"
    assert "state machine" in res_ood.cues


def test_openai_compat_anthropic_and_gemini_backends(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("TEST_API_KEY", "secret-token")

    def fake_post(url, payload, headers=None, timeout=3.5):
        if "chat/completions" in url:
            return {"choices": [{"message": {"content": "token bucket, sliding window, Retry-After header"}}]}
        if "v1/messages" in url:
            return {"content": [{"type": "text", "text": "HMAC signature verify, idempotency key, fast 2xx ack"}]}
        if "generateContent" in url:
            return {"candidates": [{"content": {"parts": [{"text": "RACI matrix, single DRI, sign-off gates"}]}}]}
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr("cue_primer.backends._post_json", fake_post)

    res_oai = prime_prompt(
        "add rate limit",
        config=Config(backend="openai-compat", base_url="http://localhost:8080/v1", cache_enabled=False, hybrid_lexicon=False),
    )
    assert res_oai.cues == ["token bucket", "sliding window", "Retry-After header"]

    res_ant = prime_prompt(
        "add payment webhook",
        config=Config(backend="anthropic", api_key_env="TEST_API_KEY", cache_enabled=False, hybrid_lexicon=False),
    )
    assert "idempotency key" in res_ant.cues

    res_gem = prime_prompt(
        "who owns what on the launch",
        config=Config(backend="gemini", api_key_env="TEST_API_KEY", cache_enabled=False, hybrid_lexicon=False),
    )
    assert "RACI matrix" in res_gem.cues


def test_backend_failure_falls_back_to_offline(monkeypatch, tmp_path: Path):
    def boom(*args, **kwargs):
        raise TimeoutError("timed out")

    monkeypatch.setattr("cue_primer.backends._post_json", boom)
    cfg = Config(backend="ollama", fallback="offline", cache_enabled=True)
    res = prime_prompt("add payment webhook", config=cfg, cache=CueCache(tmp_path / "cache.json"))
    assert res.source == "fallback:offline"
    assert not res.skipped
    assert any("HMAC" in c for c in res.cues)
