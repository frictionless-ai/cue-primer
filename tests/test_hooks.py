import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK_SCRIPT = str(ROOT / "scripts" / "hook.py")


def _run_hook(host: str, payload: dict, env_extra: dict[str, str]) -> tuple[int, dict]:
    env = os.environ.copy()
    env.update(env_extra)
    proc = subprocess.run(
        [sys.executable, HOOK_SCRIPT, "--host", host],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    return proc.returncode, json.loads(proc.stdout.strip())


def test_hook_contracts_across_all_harnesses(tmp_path: Path):
    cfg_path = tmp_path / "config.json"
    cfg_path.write_text(json.dumps({"backend": "offline", "cache_enabled": True}), encoding="utf-8")
    env = {
        "CUE_PRIMER_CONFIG": str(cfg_path),
        "CUE_PRIMER_CACHE": str(tmp_path / "cache.json"),
    }

    # Claude Code
    rc, out = _run_hook("claude", {"prompt": "make password login", "cwd": str(ROOT)}, env)
    assert rc == 0
    assert out["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    assert "[cue-primer]" in out["hookSpecificOutput"]["additionalContext"]

    # Gemini CLI
    rc, out = _run_hook("gemini", {"prompt": "add payment webhook", "cwd": str(ROOT)}, env)
    assert rc == 0
    assert out["hookSpecificOutput"]["hookEventName"] == "BeforeAgent"
    assert "idempotency" in out["hookSpecificOutput"]["additionalContext"].lower()

    # Codex CLI
    rc, out = _run_hook("codex", {"prompt": "fix slow postgres query", "cwd": str(ROOT)}, env)
    assert rc == 0
    assert out["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    assert "EXPLAIN ANALYZE" in out["hookSpecificOutput"]["additionalContext"]

    # Cursor
    rc, out = _run_hook("cursor", {"prompt": "add rate limit", "cwd": str(ROOT)}, env)
    assert rc == 0
    assert out["continue"] is True
    assert "token bucket" in out["additionalContext"]

    # Antigravity first invocation vs second invocation in same turn
    ag_payload_1 = {
        "conversationId": "conv-123",
        "lastUserInput": "make password login",
        "invocationNum": 1,
        "cwd": str(ROOT),
    }
    rc, out = _run_hook("antigravity", ag_payload_1, env)
    assert rc == 0
    assert "[cue-primer]" in out["injectSteps"][0]["systemMessage"]["systemMessage"]

    ag_payload_2 = dict(ag_payload_1, invocationNum=2)
    rc, out2 = _run_hook("antigravity", ag_payload_2, env)
    assert rc == 0
    assert out2 == {}


def test_hook_negative_control_and_malformed_json_fail_open(tmp_path: Path):
    cfg_path = tmp_path / "config.json"
    cfg_path.write_text(json.dumps({"backend": "offline"}), encoding="utf-8")
    env = {"CUE_PRIMER_CONFIG": str(cfg_path), "CUE_PRIMER_CACHE": str(tmp_path / "cache.json")}

    rc, out = _run_hook("claude", {"prompt": "what is 17 * 24?"}, env)
    assert rc == 0 and out == {}

    rc, out_cur = _run_hook("cursor", {"prompt": "thanks"}, env)
    assert rc == 0 and out_cur == {"continue": True}

    env_full = os.environ.copy()
    env_full.update(env)
    proc = subprocess.run(
        [sys.executable, HOOK_SCRIPT, "--host", "claude"],
        input="{not valid json",
        text=True,
        capture_output=True,
        env=env_full,
        check=False,
    )
    assert proc.returncode == 0
    assert json.loads(proc.stdout.strip()) == {}
