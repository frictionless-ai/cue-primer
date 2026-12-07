#!/usr/bin/env python3
"""Configure cue-primer and install/uninstall lifecycle hooks across supported agent harnesses."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cue_primer.cli import run_configure_wizard  # noqa: E402
from cue_primer.config import VALID_BACKENDS  # noqa: E402

HOOK_SCRIPT = str(ROOT / "scripts" / "hook.py")

HOST_TARGETS = {
    "claude": Path("~/.claude/hooks.json").expanduser(),
    "gemini": Path("~/.gemini/hooks.json").expanduser(),
    "antigravity": Path("~/.gemini/config/hooks.json").expanduser(),
    "codex": Path("~/.codex/hooks.json").expanduser(),
    "cursor": Path("~/.cursor/hooks.json").expanduser(),
}


def _hook_command(host: str) -> str:
    py = sys.executable or "python3"
    return f'"{py}" "{HOOK_SCRIPT}" --host {host}'


def _load_json_dict(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_json_dict(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _is_cue_primer_entry(entry: object) -> bool:
    if not isinstance(entry, dict):
        return False
    cmd = str(entry.get("command", ""))
    if "cue_primer" in cmd or "cue-primer" in cmd or HOOK_SCRIPT in cmd:
        return True
    nested = entry.get("hooks")
    if isinstance(nested, list):
        return any(_is_cue_primer_entry(sub) for sub in nested)
    return False


def install_host(host: str, target_path: Path | None = None) -> Path:
    """Safely merge cue-primer's hook into the target harness configuration."""
    path = target_path or HOST_TARGETS[host]
    data = _load_json_dict(path)
    cmd = _hook_command(host)

    if host == "antigravity":
        data["cue-primer"] = {
            "enabled": True,
            "PreInvocation": [
                {
                    "type": "command",
                    "command": cmd,
                    "timeout": 10,
                }
            ],
        }
        _save_json_dict(path, data)
        return path

    if host == "cursor":
        if "version" not in data:
            data["version"] = 1
        hooks = data.setdefault("hooks", {})
        arr = [e for e in hooks.get("beforeSubmitPrompt", []) if not _is_cue_primer_entry(e)]
        arr.append({"type": "command", "command": cmd})
        hooks["beforeSubmitPrompt"] = arr
        _save_json_dict(path, data)
        return path

    event_name = "BeforeAgent" if host == "gemini" else "UserPromptSubmit"
    hooks = data.setdefault("hooks", {})
    arr = [e for e in hooks.get(event_name, []) if not _is_cue_primer_entry(e)]
    arr.append(
        {
            "hooks": [
                {
                    "type": "command",
                    "command": cmd,
                    "timeout": 10,
                }
            ]
        }
    )
    hooks[event_name] = arr
    _save_json_dict(path, data)
    return path


def uninstall_host(host: str, target_path: Path | None = None) -> bool:
    """Remove cue-primer entries from the target harness configuration without disturbing other hooks."""
    path = target_path or HOST_TARGETS[host]
    if not path.is_file():
        return False
    data = _load_json_dict(path)
    changed = False

    if host == "antigravity":
        if "cue-primer" in data:
            del data["cue-primer"]
            changed = True
    elif host == "cursor":
        hooks = data.get("hooks", {})
        if isinstance(hooks, dict) and isinstance(hooks.get("beforeSubmitPrompt"), list):
            orig = hooks["beforeSubmitPrompt"]
            filtered = [e for e in orig if not _is_cue_primer_entry(e)]
            if len(filtered) != len(orig):
                hooks["beforeSubmitPrompt"] = filtered
                changed = True
    else:
        event_name = "BeforeAgent" if host == "gemini" else "UserPromptSubmit"
        hooks = data.get("hooks", {})
        if isinstance(hooks, dict) and isinstance(hooks.get(event_name), list):
            orig = hooks[event_name]
            filtered = [e for e in orig if not _is_cue_primer_entry(e)]
            if len(filtered) != len(orig):
                hooks[event_name] = filtered
                changed = True

    if changed:
        _save_json_dict(path, data)
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install and configure cue-primer hooks")
    parser.add_argument(
        "--host",
        action="append",
        choices=(*HOST_TARGETS.keys(), "all"),
        help="Target harness(es) to install/uninstall",
    )
    parser.add_argument("--uninstall", action="store_true", help="Remove cue-primer hooks")
    parser.add_argument("--skip-configure", action="store_true", help="Skip backend configuration step")
    parser.add_argument("--non-interactive", action="store_true")
    parser.add_argument("--backend", choices=VALID_BACKENDS, default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--api-key-env", default=None)
    parser.add_argument("--fallback", choices=("offline", "none"), default=None)
    parser.add_argument("--max-tokens", type=int, default=None)
    parser.add_argument("--target-dir", default=None, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    selected_hosts = args.host or ["claude"]
    if "all" in selected_hosts:
        hosts = list(HOST_TARGETS.keys())
    else:
        hosts = list(dict.fromkeys(selected_hosts))

    def _resolve_target(host: str) -> Path:
        if args.target_dir:
            return Path(args.target_dir) / f"{host}.hooks.json"
        return HOST_TARGETS[host]

    if args.uninstall:
        for h in hosts:
            removed = uninstall_host(h, _resolve_target(h))
            status = "removed" if removed else "not present"
            print(f"[{h}] {status} ({_resolve_target(h)})")
        return 0

    if not args.skip_configure:
        run_configure_wizard(args)

    for h in hosts:
        out = install_host(h, _resolve_target(h))
        print(f"[{h}] installed cue-primer hook -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
