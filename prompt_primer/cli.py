"""CLI for dynamically compiling primers (default MOD-OFP or custom-instructed) and configuring models."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

from .arg_parser import parse_skill_args
from .backends import check_openai_compat, list_ollama_models
from .config import (
    DEFAULT_MODELS,
    VALID_BACKENDS,
    VALID_DEPTHS,
    Config,
    get_default_config_path,
    load_config,
    save_config,
)
from .engine import prime_prompt


def _prompt_choice(label: str, options: list[str], default_idx: int = 0) -> str:
    for i, opt in enumerate(options, 1):
        marker = " (default)" if i - 1 == default_idx else ""
        print(f"  {i}. {opt}{marker}")
    raw = input(f"{label} [{default_idx + 1}]: ").strip()
    if not raw:
        return options[default_idx]
    if raw.isdigit() and 1 <= int(raw) <= len(options):
        return options[int(raw) - 1]
    return raw


def cmd_prime(args: argparse.Namespace) -> int:
    raw_input = args.prompt if args.prompt is not None else sys.stdin.read()
    inv = parse_skill_args(raw_input)

    cfg = load_config(cwd=args.cwd)
    if inv.backend:
        cfg.backend = inv.backend
    if args.backend:
        cfg.backend = args.backend
    if inv.model:
        cfg.model = inv.model
    if args.model:
        cfg.model = args.model
    if inv.depth:
        cfg.depth = inv.depth
    if args.depth:
        cfg.depth = args.depth
    if args.no_cache:
        cfg.cache_enabled = False

    custom_instructions = args.how or inv.custom_instructions
    target_prompt = inv.prompt
    session_id = args.session or inv.session_id
    if (args.reset_session or inv.reset_session) and session_id:
        from .session import clear_session

        clear_session(session_id)

    res = prime_prompt(
        target_prompt,
        cwd=args.cwd,
        config=cfg,
        custom_instructions=custom_instructions,
        session_id=session_id,
        session_updates={
            "preserve": [*(args.preserve or []), *inv.preserve],
            "verified": [*(args.verified or []), *inv.verified],
            "reconsider": [*(args.reconsider or []), *inv.reconsider],
        },
        combine_persona=True if (args.with_persona or inv.with_persona) else None,
    )
    if args.json:
        print(
            json.dumps(
                {
                    "mode": res.mode,
                    "custom_instructions": res.custom_instructions,
                    "target_prompt": target_prompt,
                    "primer_only": bool(args.primer_only or inv.primer_only),
                    "quiet": bool(inv.quiet),
                    "domain": res.domain,
                    "role_prefix": res.role_prefix,
                    "cues": res.cues,
                    "injected_text": res.injected_text,
                    "recap_text": res.recap_text,
                    "primed_prompt": (f"{res.injected_text}\n\n{target_prompt}" + (f"\n\n{res.recap_text}" if res.recap_text else "")) if res.injected_text else target_prompt,
                    "skipped": res.skipped,
                    "skip_reason": res.skip_reason,
                    "source": res.source,
                    "latency_ms": round(res.latency_ms, 2),
                    "approx_tokens": res.approx_tokens,
                    "archetype": res.archetype,
                    "tier": res.tier,
                    "spec": res.spec,
                },
                indent=2,
            )
        )
    elif args.emit_primed_prompt:
        print((f"{res.injected_text}\n\n{target_prompt}" + (f"\n\n{res.recap_text}" if res.recap_text else "")) if res.injected_text else target_prompt)
    else:
        print(
            f"mode: {res.mode} | source: {res.source} | archetype: {res.archetype} ({res.tier}) | "
            f"{res.latency_ms:.1f}ms | ~{res.approx_tokens} tok"
        )
        if res.domain:
            print(f"domain: {res.domain}")
        if res.role_prefix:
            print(f"role_prefix: {res.role_prefix}")
        if res.custom_instructions:
            print(f"custom_instructions: {res.custom_instructions}")
        if res.injected_text:
            print(res.injected_text)
    return 0


def run_configure_wizard(args: argparse.Namespace) -> Config:
    cfg = load_config()
    non_interactive = getattr(args, "non_interactive", False)

    if non_interactive:
        if getattr(args, "backend", None):
            cfg.backend = args.backend
        if getattr(args, "model", None):
            cfg.model = args.model
        elif getattr(args, "backend", None):
            cfg.model = DEFAULT_MODELS.get(cfg.backend, cfg.model)
        if getattr(args, "base_url", None):
            cfg.base_url = args.base_url
        elif cfg.backend == "openai-compat" and cfg.base_url == "http://localhost:11434":
            cfg.base_url = "http://localhost:8080/v1"
        if getattr(args, "api_key_env", None) is not None:
            cfg.api_key_env = args.api_key_env
        if getattr(args, "max_tokens", None):
            cfg.max_tokens = args.max_tokens
        if getattr(args, "depth", None) in VALID_DEPTHS:
            cfg.depth = args.depth
        if getattr(args, "default_instructions", None) is not None:
            cfg.default_instructions = args.default_instructions
        save_config(cfg)
        return cfg

    print("prompt-primer skill compiler configuration")
    print("=" * 42)
    ollama_models = list_ollama_models(cfg.base_url if "11434" in cfg.base_url else "http://localhost:11434")
    has_llama_compat = check_openai_compat("http://localhost:8080/v1")
    detected = []
    if ollama_models or shutil.which("ollama"):
        detected.append(f"Ollama detected ({len(ollama_models)} models installed)")
    if has_llama_compat:
        detected.append("OpenAI-compatible server detected on :8080")
    if shutil.which("claude"):
        detected.append("Claude CLI detected")
    for env_key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
        if os.environ.get(env_key):
            detected.append(f"{env_key} present")
    if detected:
        print("Detected environment:")
        for item in detected:
            print(f"  - {item}")
    print()

    print("Choose dynamic primer compiler backend:")
    backend = _prompt_choice("Backend", list(VALID_BACKENDS), default_idx=0)
    cfg.backend = backend if backend in VALID_BACKENDS else "ollama"

    if cfg.backend == "ollama":
        base_in = input(f"Ollama URL [{cfg.base_url or 'http://localhost:11434'}]: ").strip()
        cfg.base_url = base_in or (cfg.base_url if "11434" in cfg.base_url else "http://localhost:11434")
        installed = list_ollama_models(cfg.base_url)
        default_model = DEFAULT_MODELS["ollama"]
        if installed:
            print("Installed Ollama models:")
            choices = installed if default_model in installed else [default_model, *installed]
            cfg.model = _prompt_choice("Model", choices, default_idx=0)
        else:
            m_in = input(f"Ollama model [{default_model}]: ").strip()
            cfg.model = m_in or default_model
        if shutil.which("ollama") and cfg.model not in installed:
            ans = input(f"Model '{cfg.model}' is not pulled yet. Run `ollama pull {cfg.model}` now? [Y/n]: ").strip().lower()
            if ans in {"", "y", "yes"}:
                pull_env = os.environ.copy()
                existing_np = pull_env.get("NO_PROXY") or pull_env.get("no_proxy") or ""
                extra = "localhost,127.0.0.1,::1"
                merged_np = f"{existing_np},{extra}" if existing_np else extra
                pull_env["NO_PROXY"] = merged_np
                pull_env["no_proxy"] = merged_np
                subprocess.run(["ollama", "pull", cfg.model], env=pull_env, check=False)
        cfg.api_key_env = ""

    elif cfg.backend == "openai-compat":
        default_url = "http://localhost:8080/v1"
        cfg.base_url = input(f"OpenAI-compatible base URL [{default_url}]: ").strip() or default_url
        cfg.model = input(f"Model name [{DEFAULT_MODELS['openai-compat']}]: ").strip() or DEFAULT_MODELS["openai-compat"]
        cfg.api_key_env = input("API key env var (blank for local servers) []: ").strip()

    elif cfg.backend == "anthropic":
        cfg.model = input(f"Anthropic model [{DEFAULT_MODELS['anthropic']}]: ").strip() or DEFAULT_MODELS["anthropic"]
        cfg.api_key_env = input("API key env var [ANTHROPIC_API_KEY]: ").strip() or "ANTHROPIC_API_KEY"

    elif cfg.backend == "gemini":
        cfg.model = input(f"Gemini model [{DEFAULT_MODELS['gemini']}]: ").strip() or DEFAULT_MODELS["gemini"]
        cfg.api_key_env = input("API key env var [GEMINI_API_KEY]: ").strip() or "GEMINI_API_KEY"

    elif cfg.backend == "claude-cli":
        cfg.model = input(f"Claude CLI model [{DEFAULT_MODELS['claude-cli']}]: ").strip() or DEFAULT_MODELS["claude-cli"]
        cfg.api_key_env = ""

    elif cfg.backend == "agent":
        cfg.model = "host-agent"
        cfg.api_key_env = ""

    dp = input(f"Operational depth (auto|compact|standard|deep) [{cfg.depth}]: ").strip().lower()
    if dp in VALID_DEPTHS:
        cfg.depth = dp

    mt = input(f"Max primer token budget [{cfg.max_tokens}]: ").strip()
    if mt.isdigit() and 80 <= int(mt) <= 650:
        cfg.max_tokens = int(mt)

    di = input("Optional default custom primer instructions (blank for MOD-OFP default) []: ").strip()
    if di:
        cfg.default_instructions = di

    out_path = save_config(cfg)
    print(f"Saved configuration to {out_path}")
    return cfg


def cmd_configure(args: argparse.Namespace) -> int:
    cfg = run_configure_wizard(args)
    if getattr(args, "non_interactive", False):
        print(f"Saved configuration to {get_default_config_path()}: backend={cfg.backend}, model={cfg.model}")
    return 0


def cmd_checkpoint(args: argparse.Namespace) -> int:
    """Emit a compact ~60-token `<drift_checkpoint>` for mid-turn agentic tool loops."""
    from .session import _append_unique, load_session, save_session

    state = load_session(args.session)
    if args.failed:
        _append_unique(state.failed_hypotheses, args.failed, cap=6)
    if args.verified:
        _append_unique(state.verified_facts, args.verified, cap=6)
    if args.reconsider:
        state.reconsider_items = []
        _append_unique(state.reconsider_items, args.reconsider, cap=4)
    if args.preserve:
        _append_unique(state.preserved_facts, args.preserve, cap=8)
    save_session(state)
    out = state.format_checkpoint()
    if args.json:
        print(json.dumps({"session_id": state.session_id, "turn": state.turn_count, "checkpoint": out}, indent=2))
    else:
        print(out)
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    cfg = load_config()
    cfg_path = get_default_config_path()
    print("prompt-primer skill doctor")
    print("=" * 42)
    print(f"Config path : {cfg_path} ({'exists' if cfg_path.exists() else 'defaults'})")
    print(f"Backend     : {cfg.backend} (model={cfg.model}, depth={cfg.depth}, max_tokens={cfg.max_tokens})")
    if cfg.backend == "ollama":
        models = list_ollama_models(cfg.base_url)
        print(f"Ollama URL  : {cfg.base_url} (installed models: {', '.join(models) or 'none/unreachable'})")
    elif cfg.backend == "openai-compat":
        ok = check_openai_compat(cfg.base_url)
        print(f"Endpoint    : {cfg.base_url} ({'reachable' if ok else 'unreachable'})")
    elif cfg.backend == "agent":
        print("Mode        : Host agent synthesizes dynamic primer inline via SKILL.md (zero external daemon required)")
        return 0

    print("\nDynamic compilation smoke check (default vs custom primer instructions):")
    cfg.cache_enabled = False
    r_def = prime_prompt("make password login", config=cfg)
    print(f"  [default] mode={r_def.mode} src={r_def.source} {r_def.latency_ms:.0f}ms tok={r_def.approx_tokens} cues={r_def.cues[:6]}")
    r_cus = prime_prompt(
        "make password login",
        config=cfg,
        custom_instructions="Write a 2-part red-team security primer: (1) Timing/enumeration attack vectors, (2) 10 exact cryptographic & session primitives.",
    )
    print(f"  [custom ] mode={r_cus.mode} src={r_cus.source} {r_cus.latency_ms:.0f}ms tok={r_cus.approx_tokens}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="prompt-primer",
        description="Dynamic prompt-engineering, knowledge-graph operational methodology & MLP feature-activation primer CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_prime = sub.add_parser("prime", help="Dynamically compile an operational primer for a prompt")
    p_prime.add_argument("prompt", nargs="?", default=None, help="Prompt or raw `/prompt-primer` skill arguments (reads stdin if omitted)")
    p_prime.add_argument("--how", "--primer", "--instructions", "-i", dest="how", default=None, help="Optional custom instructions determining how to write the primer")
    p_prime.add_argument("--session", default=None, help="Multi-turn session ID to preserve invariants, verified state, and reconsiderations across turns")
    p_prime.add_argument("--preserve", action="append", default=None, help="Pin an architecture/setup fact into session state")
    p_prime.add_argument("--verified", action="append", default=None, help="Record a verified outcome into session state")
    p_prime.add_argument("--reconsider", action="append", default=None, help="Record a newly invalidated assumption to reconsider")
    p_prime.add_argument("--reset-session", action="store_true", help="Reset the given --session state before priming")
    p_prime.add_argument("--with-persona", "--with-role", dest="with_persona", action="store_true", help="Combine synthesized industry role prefix with the compiled primer")
    p_prime.add_argument("--cwd", default=None, help="Workspace path for stack detection")
    p_prime.add_argument("--backend", choices=VALID_BACKENDS, default=None)
    p_prime.add_argument("--model", default=None)
    p_prime.add_argument("--depth", choices=VALID_DEPTHS, default=None)
    p_prime.add_argument("--primer-only", action="store_true")
    p_prime.add_argument("--emit-primed-prompt", action="store_true", help="Output `<operational_primer>\\n\\n<prompt>`")
    p_prime.add_argument("--no-cache", action="store_true")
    p_prime.add_argument("--json", action="store_true")
    p_prime.set_defaults(func=cmd_prime)

    p_cfg = sub.add_parser("configure", help="Configure dynamic compiler backend and model")
    p_cfg.add_argument("--non-interactive", action="store_true")
    p_cfg.add_argument("--backend", choices=VALID_BACKENDS, default=None)
    p_cfg.add_argument("--model", default=None)
    p_cfg.add_argument("--base-url", default=None)
    p_cfg.add_argument("--api-key-env", default=None)
    p_cfg.add_argument("--depth", choices=VALID_DEPTHS, default=None)
    p_cfg.add_argument("--max-tokens", type=int, default=None)
    p_cfg.add_argument("--default-instructions", default=None)
    p_cfg.set_defaults(func=cmd_configure)

    p_chk = sub.add_parser("checkpoint", help="Emit a compact ~60-token mid-turn anti-drift checkpoint for a session")
    p_chk.add_argument("--session", required=True, help="Session ID to re-anchor")
    p_chk.add_argument("--failed", action="append", default=None, help="Record a ruled-out hypothesis / failed fix not to repeat")
    p_chk.add_argument("--verified", action="append", default=None, help="Record a newly verified finding")
    p_chk.add_argument("--reconsider", action="append", default=None, help="Record an assumption to reconsider now")
    p_chk.add_argument("--preserve", action="append", default=None, help="Pin an architecture/setup fact")
    p_chk.add_argument("--json", action="store_true")
    p_chk.set_defaults(func=cmd_checkpoint)

    p_doc = sub.add_parser("doctor", help="Verify backend connectivity and test default + custom dynamic primers")
    p_doc.set_defaults(func=cmd_doctor)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
