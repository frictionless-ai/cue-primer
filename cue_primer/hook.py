"""Multi-harness lifecycle hook adapter (Claude Code, Gemini CLI, Antigravity, Codex, Cursor)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys

from .cache import CueCache
from .engine import prime_prompt

VALID_HOSTS = ("claude", "gemini", "antigravity", "codex", "cursor")


def _extract_prompt_and_cwd(payload: dict, host: str) -> tuple[str, str | None]:
    cwd = payload.get("cwd")
    if not cwd and isinstance(payload.get("workspacePaths"), list) and payload["workspacePaths"]:
        cwd = payload["workspacePaths"][0]

    if host == "antigravity":
        prompt = str(payload.get("lastUserInput") or payload.get("prompt") or "")
    else:
        prompt = str(payload.get("prompt") or payload.get("user_prompt") or payload.get("lastUserInput") or "")

    return prompt, str(cwd) if cwd else None


def _should_skip_antigravity_repeat(payload: dict, prompt: str, cache: CueCache) -> bool:
    """In Antigravity PreInvocation fires before every model step in a turn; inject only once per user prompt."""
    inv_num = payload.get("invocationNum")
    conv_id = str(payload.get("conversationId") or "")
    prompt_hash = hashlib.sha256(prompt.strip().encode("utf-8")).hexdigest()[:16]

    if conv_id:
        last_hash = cache.get_turn_hash(conv_id)
        if last_hash == prompt_hash and isinstance(inv_num, int) and inv_num > 1:
            return True
        cache.set_turn_hash(conv_id, prompt_hash)
    elif isinstance(inv_num, int) and inv_num > 1:
        return True
    return False


def format_hook_response(host: str, injected_text: str) -> dict:
    """Build host-specific stdout JSON contract."""
    if not injected_text:
        return {"continue": True} if host == "cursor" else {}

    if host == "claude":
        return {
            "hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": injected_text,
            }
        }
    if host == "gemini":
        return {
            "hookSpecificOutput": {
                "hookEventName": "BeforeAgent",
                "additionalContext": injected_text,
            }
        }
    if host == "codex":
        return {
            "hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": injected_text,
            }
        }
    if host == "antigravity":
        return {
            "injectSteps": [
                {
                    "systemMessage": {
                        "systemMessage": injected_text,
                    }
                }
            ]
        }
    if host == "cursor":
        return {
            "continue": True,
            "additionalContext": injected_text,
        }
    return {}


def handle_hook_payload(raw_stdin: str, host: str) -> dict:
    """Parse stdin JSON, run cue-primer, and return host response dict (fail-open)."""
    try:
        payload = json.loads(raw_stdin) if raw_stdin.strip() else {}
    except Exception:
        return {"continue": True} if host == "cursor" else {}

    if not isinstance(payload, dict):
        return {"continue": True} if host == "cursor" else {}

    prompt, cwd = _extract_prompt_and_cwd(payload, host)
    if not prompt.strip():
        return format_hook_response(host, "")

    if host == "antigravity":
        turn_cache = CueCache()
        if _should_skip_antigravity_repeat(payload, prompt, turn_cache):
            return {}

    result = prime_prompt(prompt, cwd=cwd)
    return format_hook_response(host, result.injected_text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="cue-primer lifecycle hook")
    parser.add_argument("--host", choices=VALID_HOSTS, default="claude")
    args = parser.parse_args(argv)

    try:
        raw_stdin = sys.stdin.read()
        resp = handle_hook_payload(raw_stdin, args.host)
        sys.stdout.write(json.dumps(resp) + "\n")
    except Exception:
        fallback = {"continue": True} if args.host == "cursor" else {}
        sys.stdout.write(json.dumps(fallback) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
