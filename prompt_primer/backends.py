"""Model inference backends for Two-Stage Blind Domain Context Primer compilation (v2.0)."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import TYPE_CHECKING

from . import legacy_v2_template, prompt_template

if TYPE_CHECKING:
    from .config import Config

LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def _urlopen_smart(req: urllib.request.Request, timeout: float):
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
    try:
        data = _get_json(f"{base_url.rstrip('/')}/api/tags", timeout=1.5)
        models = data.get("models", [])
        return [str(m.get("name", "")) for m in models if m.get("name")]
    except Exception:
        return []


def check_openai_compat(base_url: str = "http://localhost:8080/v1") -> bool:
    try:
        _get_json(f"{base_url.rstrip('/')}/models", timeout=1.5)
        return True
    except Exception:
        return False


def _gen_budget(cfg: Config, custom_instructions: str | None = None) -> int:
    base = int(getattr(cfg, "max_tokens", 320))
    if custom_instructions:
        base = max(base, 360)
    return min(max(base, 180), 600)


def _messages_to_claude_cli_pair(messages: list[dict[str, str]]) -> tuple[str, str]:
    """Fold system + few-shot examples into --system-prompt and pass final user turn on stdin."""
    sys_parts = [messages[0]["content"]]
    if len(messages) > 2:
        examples: list[str] = ["EXAMPLES:"]
        for i in range(1, len(messages) - 1, 2):
            examples.append(f"USER:\n{messages[i]['content']}\nASSISTANT:\n{messages[i + 1]['content']}")
        sys_parts.append("\n\n".join(examples))
    return "\n\n".join(sys_parts), messages[-1]["content"]


def _resolve_claude_model(model: str | None) -> str:
    m = (model or "haiku").strip()
    if m in {"", "haiku", "claude-haiku-5-5"}:
        return "claude-haiku-5-5"
    return m


def _messages_to_flat_prompt(messages: list[dict[str, str]]) -> str:
    sys_prompt, user_input = _messages_to_claude_cli_pair(messages)
    return f"{sys_prompt}\n\nUSER:\n{user_input}\nASSISTANT:"


def _run_chat_messages(
    messages: list[dict[str, str]],
    cfg: Config,
    max_tokens: int,
    flat_prompt_override: str | None = None,
) -> str:
    if cfg.backend == "ollama":
        url = f"{cfg.base_url.rstrip('/')}/api/chat"
        payload = {
            "model": cfg.model,
            "messages": messages,
            "stream": False,
            "keep_alive": "10m",
            "think": False,
            "options": {"temperature": 0.1, "num_predict": max_tokens},
        }
        try:
            data = _post_json(url, payload, timeout=cfg.timeout_seconds)
        except urllib.error.HTTPError as err:
            if err.code == 400:
                payload.pop("think", None)
                data = _post_json(url, payload, timeout=cfg.timeout_seconds)
            else:
                raise
        return str(data.get("message", {}).get("content", "")).strip()

    if cfg.backend == "openai-compat":
        base = cfg.base_url.rstrip("/")
        url = f"{base}/chat/completions" if base.endswith("/v1") else f"{base}/v1/chat/completions"
        headers: dict[str, str] = {}
        if cfg.api_key_env:
            token = os.environ.get(cfg.api_key_env, "").strip()
            if token:
                headers["Authorization"] = f"Bearer {token}"
        payload = {
            "model": cfg.model,
            "messages": messages,
            "temperature": 0.1,
            "max_tokens": max_tokens,
        }
        data = _post_json(url, payload, headers=headers, timeout=cfg.timeout_seconds)
        choices = data.get("choices") or []
        return str(choices[0].get("message", {}).get("content", "")).strip() if choices else ""

    if cfg.backend == "anthropic":
        env_name = cfg.api_key_env or "ANTHROPIC_API_KEY"
        api_key = os.environ.get(env_name, "").strip()
        if not api_key:
            raise RuntimeError(f"Missing environment variable {env_name}")
        payload = {
            "model": cfg.model,
            "system": messages[0]["content"],
            "messages": messages[1:],
            "max_tokens": max_tokens,
            "temperature": 0.1,
        }
        headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01"}
        base = cfg.base_url.rstrip("/") if cfg.base_url and "anthropic.com" in cfg.base_url else "https://api.anthropic.com"
        data = _post_json(f"{base}/v1/messages", payload, headers=headers, timeout=cfg.timeout_seconds)
        blocks = data.get("content") or []
        return "\n".join(b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text").strip()

    if cfg.backend == "gemini":
        env_name = cfg.api_key_env or "GEMINI_API_KEY"
        api_key = os.environ.get(env_name, "").strip() or os.environ.get("GOOGLE_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError(f"Missing environment variable {env_name}")
        model = cfg.model or "gemini-2.5-flash-lite"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(model)}:generateContent?key={urllib.parse.quote(api_key)}"
        flat = flat_prompt_override or _messages_to_flat_prompt(messages)
        payload = {
            "contents": [{"parts": [{"text": flat}]}],
            "generationConfig": {"temperature": 0.1, "maxOutputTokens": max_tokens},
        }
        data = _post_json(url, payload, timeout=cfg.timeout_seconds)
        candidates = data.get("candidates") or []
        if not candidates:
            return ""
        parts = candidates[0].get("content", {}).get("parts", [])
        return "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()

    if cfg.backend == "claude-cli":
        sys_prompt, user_input = _messages_to_claude_cli_pair(messages)
        cmd = [
            "claude",
            "-p",
            "--model",
            _resolve_claude_model(cfg.model),
            "--tools",
            "",
            "--disable-slash-commands",
            "--exclude-dynamic-system-prompt-sections",
            "--system-prompt",
            sys_prompt,
            "--strict-mcp-config",
            "--mcp-config",
            '{"mcpServers":{}}',
            "--setting-sources",
            "",
            "--no-session-persistence",
        ]
        last_err: Exception | None = None
        for attempt in range(3):
            try:
                proc = subprocess.run(
                    cmd,
                    input=user_input,
                    capture_output=True,
                    text=True,
                    cwd=tempfile.gettempdir(),
                    timeout=max(cfg.timeout_seconds, 120.0),
                    check=False,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    return proc.stdout.strip()
                last_err = RuntimeError(proc.stderr.strip() or f"claude exited {proc.returncode}")
            except subprocess.TimeoutExpired as exc:
                last_err = exc
            if attempt < 2:
                time.sleep(2.0 * (attempt + 1))
        raise RuntimeError(f"claude-cli compilation failed after retry: {last_err}")

    raise ValueError(f"Unsupported backend: {cfg.backend}")


def extract_domain_raw(
    prompt: str,
    stack: list[str],
    cfg: Config,
) -> str:
    """Stage 1 backend call: extract ONLY ROLE, DOMAIN, and UNSTATED from redacted user prompt."""
    if cfg.backend == "agent":
        raise RuntimeError(
            "backend='agent' delegates dynamic primer synthesis directly to the host LLM via SKILL.md; "
            "pass --backend ollama|claude-cli|openai-compat|anthropic|gemini for standalone CLI compilation."
        )
    msgs = prompt_template.build_domain_descriptor_messages(prompt, stack=stack)
    flat = prompt_template.build_domain_descriptor_flat_prompt(prompt, stack=stack)
    return _run_chat_messages(msgs, cfg, max_tokens=120, flat_prompt_override=flat)


def generate_blind_primer_raw(
    domain: str,
    role: str,
    cfg: Config,
    tier: str = "standard",
    custom_instructions: str | None = None,
) -> str:
    """Stage 2 backend call: strictly blind to the user prompt, sees ONLY `(domain, role)`."""
    if cfg.backend == "agent":
        raise RuntimeError(
            "backend='agent' delegates dynamic primer synthesis directly to the host LLM via SKILL.md; "
            "pass --backend ollama|claude-cli|openai-compat|anthropic|gemini for standalone CLI compilation."
        )
    msgs = prompt_template.build_blind_primer_messages(
        domain=domain,
        role=role,
        tier=tier,
        custom_instructions=custom_instructions,
    )
    flat = prompt_template.build_blind_primer_flat_prompt(
        domain=domain,
        role=role,
        tier=tier,
        custom_instructions=custom_instructions,
    )
    return _run_chat_messages(msgs, cfg, max_tokens=_gen_budget(cfg, custom_instructions), flat_prompt_override=flat)


def generate_raw_cues(
    prompt: str,
    stack: list[str],
    cfg: Config,
    archetype: str = "general_technical",
    tier: str = "standard",
    custom_instructions: str | None = None,
    session_context: str | None = None,
) -> str:
    """Legacy wrapper maintained for `mod-ofp` format or direct callers."""
    if cfg.backend == "agent":
        raise RuntimeError(
            "backend='agent' delegates dynamic primer synthesis directly to the host LLM via SKILL.md; "
            "pass --backend ollama|claude-cli|openai-compat|anthropic|gemini for standalone CLI compilation."
        )
    if getattr(cfg, "primer_format", "spear") == "mod-ofp":
        msgs = legacy_v2_template.build_messages(
            prompt, stack, archetype=archetype, tier=tier, custom_instructions=custom_instructions
        )
        flat = legacy_v2_template.build_flat_prompt(
            prompt, stack, archetype=archetype, tier=tier, custom_instructions=custom_instructions
        )
        return _run_chat_messages(msgs, cfg, max_tokens=_gen_budget(cfg, custom_instructions), flat_prompt_override=flat)

    # Default path routes through blind two-stage extraction if invoked via legacy helper
    from .sanitizer import sanitize_domain_descriptor

    raw_dom = extract_domain_raw(prompt, stack, cfg)
    desc = sanitize_domain_descriptor(raw_dom, prompt)
    return generate_blind_primer_raw(desc.domain, desc.role, cfg, tier=tier, custom_instructions=custom_instructions)
