"""Dynamic model inference backends for default MOD-OFP and custom-instructed primer compilation."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from typing import TYPE_CHECKING

from . import legacy_v2_template, prompt_template


def _tpl(cfg):
    """Select the compiler template module for the configured primer format."""
    return legacy_v2_template if getattr(cfg, "primer_format", "brief") == "mod-ofp" else prompt_template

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
    timeout: float = 15.0,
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


def _gen_budget(cfg: Config, custom_instructions: str | None = None) -> int:
    base = int(getattr(cfg, "max_tokens", 640))
    if custom_instructions:
        base = max(base, 560)
    if cfg.backend == "ollama":
        return min(max(base + 120, 200), 800)
    return min(max(base + 200, 200), 900)


def _call_ollama(
    prompt: str,
    stack: list[str],
    cfg: Config,
    archetype: str,
    tier: str,
    custom_instructions: str | None = None,
) -> str:
    url = f"{cfg.base_url.rstrip('/')}/api/chat"
    messages = _tpl(cfg).build_messages(
        prompt, stack, archetype=archetype, tier=tier, custom_instructions=custom_instructions
    )
    payload = {
        "model": cfg.model,
        "messages": messages,
        "stream": False,
        "keep_alive": "10m",
        "think": False,
        "options": {"temperature": 0.1, "num_predict": _gen_budget(cfg, custom_instructions)},
    }
    try:
        data = _post_json(url, payload, timeout=cfg.timeout_seconds)
    except urllib.error.HTTPError as err:
        if err.code == 400:
            payload.pop("think", None)
            data = _post_json(url, payload, timeout=cfg.timeout_seconds)
        else:
            raise
    return str(data.get("message", {}).get("content", ""))


def _call_openai_compat(
    prompt: str,
    stack: list[str],
    cfg: Config,
    archetype: str,
    tier: str,
    custom_instructions: str | None = None,
) -> str:
    base = cfg.base_url.rstrip("/")
    url = f"{base}/chat/completions" if base.endswith("/v1") else f"{base}/v1/chat/completions"
    headers: dict[str, str] = {}
    if cfg.api_key_env:
        token = os.environ.get(cfg.api_key_env, "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"
    payload = {
        "model": cfg.model,
        "messages": _tpl(cfg).build_messages(
            prompt, stack, archetype=archetype, tier=tier, custom_instructions=custom_instructions
        ),
        "temperature": 0.1,
        "max_tokens": _gen_budget(cfg, custom_instructions),
    }
    data = _post_json(url, payload, headers=headers, timeout=cfg.timeout_seconds)
    choices = data.get("choices") or []
    if not choices:
        return ""
    return str(choices[0].get("message", {}).get("content", ""))


def _call_anthropic(
    prompt: str,
    stack: list[str],
    cfg: Config,
    archetype: str,
    tier: str,
    custom_instructions: str | None = None,
) -> str:
    env_name = cfg.api_key_env or "ANTHROPIC_API_KEY"
    api_key = os.environ.get(env_name, "").strip()
    if not api_key:
        raise RuntimeError(f"Missing environment variable {env_name}")
    messages = _tpl(cfg).build_messages(
        prompt, stack, archetype=archetype, tier=tier, custom_instructions=custom_instructions
    )
    system_text = messages[0]["content"]
    chat_msgs = messages[1:]
    payload = {
        "model": cfg.model,
        "system": system_text,
        "messages": chat_msgs,
        "max_tokens": _gen_budget(cfg, custom_instructions),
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
    return "\n".join(texts).strip()


def _call_gemini(
    prompt: str,
    stack: list[str],
    cfg: Config,
    archetype: str,
    tier: str,
    custom_instructions: str | None = None,
) -> str:
    env_name = cfg.api_key_env or "GEMINI_API_KEY"
    api_key = os.environ.get(env_name, "").strip() or os.environ.get("GOOGLE_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(f"Missing environment variable {env_name}")
    model = cfg.model or "gemini-2.5-flash-lite"
    base = "https://generativelanguage.googleapis.com"
    url = f"{base}/v1beta/models/{urllib.parse.quote(model)}:generateContent?key={urllib.parse.quote(api_key)}"
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": _tpl(cfg).build_flat_prompt(
                            prompt,
                            stack,
                            archetype=archetype,
                            tier=tier,
                            custom_instructions=custom_instructions,
                        )
                    }
                ]
            }
        ],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": _gen_budget(cfg, custom_instructions)},
    }
    data = _post_json(url, payload, timeout=cfg.timeout_seconds)
    candidates = data.get("candidates") or []
    if not candidates:
        return ""
    parts = candidates[0].get("content", {}).get("parts", [])
    return "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()


def _call_claude_cli(
    prompt: str,
    stack: list[str],
    cfg: Config,
    archetype: str,
    tier: str,
    custom_instructions: str | None = None,
) -> str:
    if custom_instructions and custom_instructions.strip():
        header = "Mode: custom_primer"
        if stack:
            header += f" | Workspace stack: {', '.join(stack)}"
        user_input = (
            f"{header}\n"
            f"Custom Primer Instructions: {custom_instructions.strip()}\n"
            f"Target Request to Prime:\n{prompt.strip()}"
        )
    else:
        header = f"Archetype: {archetype} | Tier: {tier}"
        if stack:
            header += f" | Workspace stack: {', '.join(stack)}"
        user_input = f"{header}\nRequest: {prompt.strip()}"

    cmd = [
        "claude",
        "-p",
        "--model",
        cfg.model or "haiku",
        "--tools",
        "",
        "--disable-slash-commands",
        "--exclude-dynamic-system-prompt-sections",
        "--system-prompt",
        _tpl(cfg).build_system_prompt_with_examples(custom_instructions),
        "--strict-mcp-config",
        "--mcp-config",
        '{"mcpServers":{}}',
        "--setting-sources",
        "",
        "--no-session-persistence",
    ]
    import time

    last_err: Exception | None = None
    for attempt in range(2):
        try:
            proc = subprocess.run(
                cmd,
                input=user_input,
                capture_output=True,
                text=True,
                cwd=tempfile.gettempdir(),
                timeout=max(cfg.timeout_seconds, 75.0),
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip()
            last_err = RuntimeError(proc.stderr.strip() or f"claude exited {proc.returncode}")
        except subprocess.TimeoutExpired as exc:
            last_err = exc
        if attempt == 0:
            time.sleep(2.0)
    raise RuntimeError(f"claude-cli primer compilation failed after retry: {last_err}")


BACKEND_DISPATCH = {
    "ollama": _call_ollama,
    "openai-compat": _call_openai_compat,
    "anthropic": _call_anthropic,
    "gemini": _call_gemini,
    "claude-cli": _call_claude_cli,
}


def generate_raw_cues(
    prompt: str,
    stack: list[str],
    cfg: Config,
    archetype: str = "general_technical",
    tier: str = "deep",
    custom_instructions: str | None = None,
) -> str:
    """Invoke the configured dynamic LLM compiler backend."""
    if cfg.backend == "agent":
        raise RuntimeError(
            "backend='agent' delegates dynamic primer synthesis directly to the host LLM via SKILL.md; "
            "pass --backend ollama|claude-cli|openai-compat|anthropic|gemini for standalone CLI compilation."
        )
    fn = BACKEND_DISPATCH.get(cfg.backend)
    if fn is None:
        raise ValueError(f"Unsupported backend: {cfg.backend}")
    return fn(prompt, stack, cfg, archetype, tier, custom_instructions)
