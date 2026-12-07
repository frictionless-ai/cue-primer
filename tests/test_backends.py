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
        return {"message": {"content": "STANDARDS_AND_MECHANISMS:\n- Argon2id, per-user salt, constant-time verify\nDISCIPLINES:\n- Auth\nSITUATION:\n- password login wanted\nDELIVERABLES:\n- login flow"}}

    monkeypatch.setattr("cue_primer.backends._post_json", fake_post)
    cfg = Config(backend="ollama", model="qwen2.5:1.5b", cache_enabled=False)
    res = prime_prompt("make password login", config=cfg, cache=CueCache(tmp_path / "c.json"))
    assert len(seen_payloads) == 2
    assert "think" in seen_payloads[0] and "think" not in seen_payloads[1]
    assert res.source == "ollama"
    assert "Argon2id" in res.cues


def test_openai_compat_anthropic_and_gemini_backends_default_and_custom(monkeypatch):
    monkeypatch.setenv("TEST_API_KEY", "secret-token")

    def fake_post(url, payload, headers=None, timeout=3.5):
        if "chat/completions" in url:
            return {"choices": [{"message": {"content": "token bucket, sliding window, Retry-After header"}}]}
        if "v1/messages" in url:
            return {"content": [{"type": "text", "text": "HMAC signature verify, idempotency key, fast 2xx ack"}]}
        if "generateContent" in url:
            return {"candidates": [{"content": {"parts": [{"text": "1. Custom RACI Audit\n2. `DRI ownership`, `rollback gate`"}]}}]}
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr("cue_primer.backends._post_json", fake_post)

    res_oai = prime_prompt(
        "add rate limit",
        config=Config(backend="openai-compat", base_url="http://localhost:8080/v1", cache_enabled=False),
    )
    assert res_oai.cues == ["token bucket", "sliding window", "Retry-After header"]
    assert res_oai.mode == "default"

    res_ant = prime_prompt(
        "add payment webhook",
        config=Config(backend="anthropic", api_key_env="TEST_API_KEY", cache_enabled=False),
    )
    assert "idempotency key" in res_ant.cues

    res_gem_custom = prime_prompt(
        "who owns what on the launch",
        config=Config(backend="gemini", api_key_env="TEST_API_KEY", cache_enabled=False),
        custom_instructions="Write a 2-point custom launch governance primer",
    )
    assert res_gem_custom.mode == "custom"
    assert 'mode="custom"' in res_gem_custom.injected_text
    assert "Custom RACI Audit" in res_gem_custom.injected_text
