"""Model inference backends for cue extraction (Ollama, OpenAI-compat, Anthropic, Gemini, Claude CLI, Offline)."""

from __future__ import annotations

import json
import os
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from typing import TYPE_CHECKING

from .lexicon import retrieve_cues
from .prompt_template import build_flat_prompt, build_messages

if TYPE_CHECKING:
    from .config import Config

LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def _urlopen_smart(req: urllib.request.Request, timeout: float):
    """Bypass HTTP(S) proxy env vars for loopback hosts so local Ollama/llama.cpp always works."""
    host = (urllib.parse.urlparse(req.full_url).hostname or "").lower()
    if host in LOOPBACK_HOSTS:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        return opener.open(req, timeout=timeout)
    return urllib.request.urlopen(req, timeout=timeout)


def _post_json(
    url: str,
    payload: dict,
    headers: dict[str, str] | None = None,
    timeout: float = 3.5,
) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req_headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=body, headers=req_headers, method="POST")
    with _urlopen_smart(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_json(url: str, timeout: float = 1.5) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
    with _urlopen_smart(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def list_ollama_models(base_url: str = "http://localhost:11434") -> list[str]:
    """Return installed Ollama model tags, or [] if unreachable."""
    try:
        data = _get_json(f"{base_url.rstrip('/')}/api/tags", timeout=1.5)
        models = data.get("models", [])
        return [str(m.get("name", "")) for m in models if m.get("name")]
    except Exception:
        return []


def check_openai_compat(base_url: str = "http://localhost:8080/v1") -> bool:
    """Return True if an OpenAI-compatible server answers /models."""
    try:
        _get_json(f"{base_url.rstrip('/')}/models", timeout=1.5)
        return True
    except Exception:
        return False


def _call_ollama(prompt: str, stack: list[str], cfg: Config) -> str:
    url = f"{cfg.base_url.rstrip('/')}/api/chat"
    messages = build_messages(prompt, stack)
    payload = {
        "model": cfg.model,
        "messages": messages,
        "stream": False,
        "keep_alive": "10m",
        "think": False,
        "options": {"temperature": 0.1, "num_predict": 48},
    }
    try:
        data = _post_json(url, payload, timeout=cfg.timeout_seconds)
    except urllib.error.HTTPError as err:
        # Older Ollama versions reject unknown "think" field with HTTP 400
        if err.code == 400:
            payload.pop("think", None)
            data = _post_json(url, payload, timeout=cfg.timeout_seconds)
        else:
            raise
    return str(data.get("message", {}).get("content", ""))


def _call_openai_compat(prompt: str, stack: list[str], cfg: Config) -> str:
    base = cfg.base_url.rstrip("/")
    url = f"{base}/chat/completions" if base.endswith("/v1") else f"{base}/v1/chat/completions"
    headers: dict[str, str] = {}
    if cfg.api_key_env:
        token = os.environ.get(cfg.api_key_env, "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"
    payload = {
        "model": cfg.model,
        "messages": build_messages(prompt, stack),
        "temperature": 0.1,
        "max_tokens": 48,
    }
    data = _post_json(url, payload, headers=headers, timeout=cfg.timeout_seconds)
    choices = data.get("choices") or []
    if not choices:
        return ""
    return str(choices[0].get("message", {}).get("content", ""))


def _call_anthropic(prompt: str, stack: list[str], cfg: Config) -> str:
    env_name = cfg.api_key_env or "ANTHROPIC_API_KEY"
    api_key = os.environ.get(env_name, "").strip()
    if not api_key:
        raise RuntimeError(f"Missing environment variable {env_name}")
    messages = build_messages(prompt, stack)
    system_text = messages[0]["content"]
    chat_msgs = messages[1:]
    payload = {
        "model": cfg.model,
        "system": system_text,
        "messages": chat_msgs,
        "max_tokens": 48,
        "temperature": 0.1,
    }
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
    }
    base = cfg.base_url.rstrip("/") if cfg.base_url and "anthropic.com" in cfg.base_url else "https://api.anthropic.com"
    data = _post_json(f"{base}/v1/messages", payload, headers=headers, timeout=cfg.timeout_seconds)
    blocks = data.get("content") or []
    texts = [b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text"]
    return " ".join(texts).strip()


def _call_gemini(prompt: str, stack: list[str], cfg: Config) -> str:
    env_name = cfg.api_key_env or "GEMINI_API_KEY"
    api_key = os.environ.get(env_name, "").strip() or os.environ.get("GOOGLE_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(f"Missing environment variable {env_name}")
    model = cfg.model or "gemini-2.5-flash-lite"
    base = "https://generativelanguage.googleapis.com"
    url = f"{base}/v1beta/models/{urllib.parse.quote(model)}:generateContent?key={urllib.parse.quote(api_key)}"
    payload = {
        "contents": [{"parts": [{"text": build_flat_prompt(prompt, stack)}]}],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 48},
    }
    data = _post_json(url, payload, timeout=cfg.timeout_seconds)
    candidates = data.get("candidates") or []
    if not candidates:
        return ""
    parts = candidates[0].get("content", {}).get("parts", [])
    return " ".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()


def _call_claude_cli(prompt: str, stack: list[str], cfg: Config) -> str:
    import tempfile
    from .prompt_template import SYSTEM_PROMPT

    user_line = f"Request: {prompt.strip()}"
    if stack:
        user_line += f"\nWorkspace stack: {', '.join(stack)}"
    cmd = [
        "claude",
        "-p",
        user_line,
        "--model",
        cfg.model or "haiku",
        "--tools",
        "",
        "--disable-slash-commands",
        "--exclude-dynamic-system-prompt-sections",
        "--system-prompt",
        SYSTEM_PROMPT,
        "--strict-mcp-config",
        "--mcp-config",
        '{"mcpServers":{}}',
        "--setting-sources",
        "",
        "--no-session-persistence",
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        cwd=tempfile.gettempdir(),
        timeout=max(cfg.timeout_seconds, 15.0),
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"claude exited {proc.returncode}")
    return proc.stdout.strip()


def _call_offline(prompt: str, stack: list[str], cfg: Config) -> str:
    cues = retrieve_cues(prompt, stack=stack, max_cues=cfg.max_cues)
    return ", ".join(cues) if cues else "NONE"


BACKEND_DISPATCH = {
    "ollama": _call_ollama,
    "openai-compat": _call_openai_compat,
    "anthropic": _call_anthropic,
    "gemini": _call_gemini,
    "claude-cli": _call_claude_cli,
    "offline": _call_offline,
}


def generate_raw_cues(prompt: str, stack: list[str], cfg: Config) -> str:
    """Invoke the configured backend and return raw model text."""
    fn = BACKEND_DISPATCH.get(cfg.backend)
    if fn is None:
        raise ValueError(f"Unsupported backend: {cfg.backend}")
    return fn(prompt, stack, cfg)
