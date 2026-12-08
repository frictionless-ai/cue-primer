#!/usr/bin/env python3
"""Configure prompt-primer and install/uninstall the opt-in `/prompt-primer` skill across agent harnesses."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from prompt_primer.cli import run_configure_wizard  # noqa: E402
from prompt_primer.config import VALID_BACKENDS, VALID_DEPTHS  # noqa: E402

SKILL_SOURCE = ROOT / "skills" / "prompt-primer"

SKILL_TARGETS = {
    "agents": Path("~/.agents/skills/prompt-primer").expanduser(),
    "claude": Path("~/.claude/skills/prompt-primer").expanduser(),
    "gemini": Path("~/.gemini/skills/prompt-primer").expanduser(),
    "antigravity": Path("~/.gemini/config/skills/prompt-primer").expanduser(),
    "codex": Path("~/.codex/skills/prompt-primer").expanduser(),
    "cursor": Path("~/.cursor/skills/prompt-primer").expanduser(),
}

LEGACY_SKILL_TARGETS = {
    "agents": Path("~/.agents/skills/cue-primer").expanduser(),
    "claude": Path("~/.claude/skills/cue-primer").expanduser(),
    "gemini": Path("~/.gemini/skills/cue-primer").expanduser(),
    "antigravity": Path("~/.gemini/config/skills/cue-primer").expanduser(),
    "codex": Path("~/.codex/skills/cue-primer").expanduser(),
    "cursor": Path("~/.cursor/skills/cue-primer").expanduser(),
}

LEGACY_HOOK_FILES = {
    "claude": Path("~/.claude/hooks.json").expanduser(),
    "gemini": Path("~/.gemini/hooks.json").expanduser(),
    "antigravity": Path("~/.gemini/config/hooks.json").expanduser(),
    "codex": Path("~/.codex/hooks.json").expanduser(),
    "cursor": Path("~/.cursor/hooks.json").expanduser(),
}


def _is_primer_hook_entry(entry: object) -> bool:
    if not isinstance(entry, dict):
        return False
    cmd = str(entry.get("command", ""))
    if any(tok in cmd for tok in ("prompt_primer", "prompt-primer", "cue_primer", "cue-primer")):
        return True
    nested = entry.get("hooks")
    if isinstance(nested, list):
        return any(_is_primer_hook_entry(sub) for sub in nested)
    return False


def cleanup_legacy_hook(hook_path: Path) -> bool:
    """Remove any legacy hook entry so prompt-primer operates strictly as an opt-in skill."""
    if not hook_path.is_file():
        return False
    try:
        data = json.loads(hook_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return False
    except Exception:
        return False

    changed = False
    for key in ("prompt-primer", "cue-primer"):
        if key in data:
            del data[key]
            changed = True
    hooks = data.get("hooks")
    if isinstance(hooks, dict):
        for event_name in ("UserPromptSubmit", "BeforeAgent", "beforeSubmitPrompt"):
            arr = hooks.get(event_name)
            if isinstance(arr, list):
                filtered = [e for e in arr if not _is_primer_hook_entry(e)]
                if len(filtered) != len(arr):
                    hooks[event_name] = filtered
                    changed = True

    if changed:
        tmp = hook_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, hook_path)
    return changed


def install_skill(dest: Path, copy: bool = False) -> Path:
    """Symlink (default) or copy `skills/prompt-primer` into `dest`."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_symlink() or dest.is_file():
        dest.unlink()
    elif dest.is_dir():
        shutil.rmtree(dest)

    if copy:
        shutil.copytree(SKILL_SOURCE, dest)
    else:
        dest.symlink_to(SKILL_SOURCE, target_is_directory=True)
    return dest


def uninstall_skill(dest: Path) -> bool:
    """Remove `prompt-primer` skill from `dest`."""
    if dest.is_symlink() or dest.is_file():
        dest.unlink()
        return True
    if dest.is_dir():
        shutil.rmtree(dest)
        return True
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install and configure the opt-in `/prompt-primer` skill")
    parser.add_argument(
        "--host",
        action="append",
        choices=(*SKILL_TARGETS.keys(), "all"),
        help="Target skill root(s) to install/uninstall (defaults to shared `agents` root `~/.agents/skills`)",
    )
    parser.add_argument("--copy", action="store_true", help="Copy skill files instead of symlinking")
    parser.add_argument("--uninstall", action="store_true", help="Remove prompt-primer skill (and any legacy hooks)")
    parser.add_argument("--skip-configure", action="store_true", help="Skip compiler backend configuration step")
    parser.add_argument("--non-interactive", action="store_true")
    parser.add_argument("--backend", choices=VALID_BACKENDS, default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--api-key-env", default=None)
    parser.add_argument("--depth", choices=VALID_DEPTHS, default=None)
    parser.add_argument("--max-tokens", type=int, default=None)
    parser.add_argument("--default-instructions", default=None)
    parser.add_argument("--target-dir", default=None, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    selected_hosts = args.host or ["agents"]
    if "all" in selected_hosts:
        hosts = list(SKILL_TARGETS.keys())
    else:
        hosts = list(dict.fromkeys(selected_hosts))

    def _resolve_target(host: str) -> Path:
        if args.target_dir:
            return Path(args.target_dir) / host / "prompt-primer"
        return SKILL_TARGETS[host]

    # Always clean up any legacy v1 hook entries and legacy `cue-primer` skill links if present
    if not args.target_dir:
        for h_name, h_path in LEGACY_HOOK_FILES.items():
            if cleanup_legacy_hook(h_path):
                print(f"[{h_name}] cleaned up legacy v1 hook entry in {h_path}")
        for h in hosts:
            legacy_dest = LEGACY_SKILL_TARGETS.get(h)
            if legacy_dest and uninstall_skill(legacy_dest):
                print(f"[{h}] removed legacy `cue-primer` skill at {legacy_dest}")

    if args.uninstall:
        for h in hosts:
            removed = uninstall_skill(_resolve_target(h))
            status = "removed" if removed else "not present"
            print(f"[{h}] {status} ({_resolve_target(h)})")
        return 0

    if not args.skip_configure:
        run_configure_wizard(args)

    for h in hosts:
        out = install_skill(_resolve_target(h), copy=args.copy)
        mode_s = "copied" if args.copy else f"linked -> {SKILL_SOURCE}"
        print(f"[{h}] installed `/prompt-primer` skill at {out} ({mode_s})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
