"""CLI for inspecting cues, configuring local/cloud models, and verifying hook health."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

from .backends import check_openai_compat, list_ollama_models
from .config import (
    DEFAULT_MODELS,
    VALID_BACKENDS,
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
    cfg = load_config(cwd=args.cwd)
    if args.backend:
        cfg.backend = args.backend
    if args.model:
        cfg.model = args.model
    if args.no_cache:
        cfg.cache_enabled = False
    res = prime_prompt(args.prompt, cwd=args.cwd, config=cfg)
    if args.json:
        print(
            json.dumps(
                {
                    "cues": res.cues,
                    "injected_text": res.injected_text,
                    "skipped": res.skipped,
                    "skip_reason": res.skip_reason,
                    "source": res.source,
                    "latency_ms": round(res.latency_ms, 2),
                    "approx_tokens": res.approx_tokens,
                },
                indent=2,
            )
        )
    else:
        print(f"source: {res.source} | skipped: {res.skipped} ({res.skip_reason or '-'}) | {res.latency_ms:.1f}ms | ~{res.approx_tokens} tok")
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
        if getattr(args, "fallback", None):
            cfg.fallback = args.fallback
        if getattr(args, "max_tokens", None):
            cfg.max_tokens = args.max_tokens
        save_config(cfg)
        return cfg

    print("cue-primer configuration wizard")
    print("=" * 40)
    ollama_models = list_ollama_models(cfg.base_url if "11434" in cfg.base_url else "http://localhost:11434")
    has_llama_compat = check_openai_compat("http://localhost:8080/v1")
    detected = []
    if ollama_models or shutil.which("ollama"):
        detected.append(f"Ollama detected ({len(ollama_models)} models installed)")
    if has_llama_compat:
        detected.append("OpenAI-compatible server detected on :8080")
    for env_key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
        if os.environ.get(env_key):
            detected.append(f"{env_key} present")
    if detected:
        print("Detected environment:")
        for item in detected:
            print(f"  - {item}")
    print()

    print("Choose inference backend:")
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

    elif cfg.backend == "offline":
        cfg.model = DEFAULT_MODELS["offline"]
        cfg.api_key_env = ""

    fb = input(f"Fallback on backend error/timeout (offline|none) [{cfg.fallback}]: ").strip().lower()
    if fb in {"offline", "none"}:
        cfg.fallback = fb

    mt = input(f"Max cue token budget [{cfg.max_tokens}]: ").strip()
    if mt.isdigit() and 8 <= int(mt) <= 80:
        cfg.max_tokens = int(mt)

    out_path = save_config(cfg)
    print(f"Saved configuration to {out_path}")
    return cfg


def cmd_configure(args: argparse.Namespace) -> int:
    cfg = run_configure_wizard(args)
    if getattr(args, "non_interactive", False):
        print(f"Saved configuration to {get_default_config_path()}: backend={cfg.backend}, model={cfg.model}")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    cfg = load_config()
    cfg_path = get_default_config_path()
    print("cue-primer doctor")
    print("=" * 40)
    print(f"Config path : {cfg_path} ({'exists' if cfg_path.exists() else 'defaults'})")
    print(f"Backend     : {cfg.backend} (model={cfg.model}, fallback={cfg.fallback})")
    if cfg.backend == "ollama":
        models = list_ollama_models(cfg.base_url)
        print(f"Ollama URL  : {cfg.base_url} (installed models: {', '.join(models) or 'none/unreachable'})")
    elif cfg.backend == "openai-compat":
        ok = check_openai_compat(cfg.base_url)
        print(f"Endpoint    : {cfg.base_url} ({'reachable' if ok else 'unreachable'})")

    smoke_prompts = [
        ("lazy_auth", "make password login"),
        ("lazy_webhook", "add payment webhook"),
        ("lazy_org", "who owns what on the launch"),
        ("lazy_sql", "fix slow postgres query"),
        ("negative_ctrl", "what is 17 * 24?"),
    ]
    print("\nSmoke check:")
    cfg.cache_enabled = False
    for label, p in smoke_prompts:
        res = prime_prompt(p, config=cfg)
        print(f"  [{label:13s}] src={res.source:16s} {res.latency_ms:6.1f}ms tok={res.approx_tokens:2d} cues={res.cues}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cue-primer", description="Zero-persona domain cue-priming tool")
    sub = parser.add_subparsers(dest="command", required=True)

    p_prime = sub.add_parser("prime", help="Extract domain cues for a prompt")
    p_prime.add_argument("prompt", help="Prompt text to inspect")
    p_prime.add_argument("--cwd", default=None, help="Workspace path for stack detection")
    p_prime.add_argument("--backend", choices=VALID_BACKENDS, default=None)
    p_prime.add_argument("--model", default=None)
    p_prime.add_argument("--no-cache", action="store_true")
    p_prime.add_argument("--json", action="store_true")
    p_prime.set_defaults(func=cmd_prime)

    p_cfg = sub.add_parser("configure", help="Configure inference backend and model")
    p_cfg.add_argument("--non-interactive", action="store_true")
    p_cfg.add_argument("--backend", choices=VALID_BACKENDS, default=None)
    p_cfg.add_argument("--model", default=None)
    p_cfg.add_argument("--base-url", default=None)
    p_cfg.add_argument("--api-key-env", default=None)
    p_cfg.add_argument("--fallback", choices=("offline", "none"), default=None)
    p_cfg.add_argument("--max-tokens", type=int, default=None)
    p_cfg.set_defaults(func=cmd_configure)

    p_doc = sub.add_parser("doctor", help="Verify backend connectivity and run smoke prompts")
    p_doc.set_defaults(func=cmd_doctor)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
