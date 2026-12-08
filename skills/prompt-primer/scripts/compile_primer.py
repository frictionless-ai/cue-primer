#!/usr/bin/env python3
"""Helper script for /prompt-primer skill: parses optional custom primer instructions and compiles dynamic primer."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Resolve prompt_primer package whether invoked from repo checkout or symlinked/copied skill folder
_HERE = Path(__file__).resolve()
for candidate in (_HERE.parents[3], _HERE.parents[2]):
    if (candidate / "prompt_primer" / "__init__.py").is_file():
        if str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))
        break

from prompt_primer.config import load_config  # noqa: E402
from prompt_primer.engine import prime_skill_invocation  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile dynamic /prompt-primer operational primer")
    parser.add_argument("raw_args", nargs="?", default=None, help="Raw `/prompt-primer` arguments (reads stdin if omitted)")
    parser.add_argument("--cwd", default=None)
    parser.add_argument("--backend", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    raw_text = args.raw_args if args.raw_args is not None else sys.stdin.read()
    cfg = load_config(cwd=args.cwd)
    if args.backend:
        cfg.backend = args.backend
    if args.model:
        cfg.model = args.model
    if args.no_cache:
        cfg.cache_enabled = False

    if cfg.backend == "agent":
        if args.json:
            print(json.dumps({"delegate_to_agent": True, "reason": "backend=agent"}, indent=2))
        else:
            print("DELEGATE_TO_AGENT")
        return 0

    try:
        inv, res = prime_skill_invocation(raw_text, cwd=args.cwd, config=cfg)
    except Exception as exc:
        if args.json:
            print(json.dumps({"delegate_to_agent": True, "error": str(exc)}, indent=2))
            return 0
        print(f"Error compiling primer ({exc}); fall back to agent-native synthesis per references/mod-ofp-spec.md", file=sys.stderr)
        return 2

    if args.json:
        print(
            json.dumps(
                {
                    "delegate_to_agent": False,
                    "mode": res.mode,
                    "custom_instructions": res.custom_instructions,
                    "target_prompt": inv.prompt,
                    "primer_only": inv.primer_only,
                    "quiet": inv.quiet,
                    "archetype": res.archetype,
                    "tier": res.tier,
                    "domain": res.domain,
                    "role_prefix": res.role_prefix,
                    "source": res.source,
                    "latency_ms": round(res.latency_ms, 2),
                    "approx_tokens": res.approx_tokens,
                    "cues": res.cues,
                    "injected_text": res.injected_text,
                    "recap_text": res.recap_text,
                    "primed_prompt": (f"{res.injected_text}\n\n{inv.prompt}" + (f"\n\n{res.recap_text}" if res.recap_text else "")) if res.injected_text else inv.prompt,
                },
                indent=2,
            )
        )
    else:
        print(res.injected_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
