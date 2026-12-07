"""Core cue-primer orchestration pipeline."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

from .backends import generate_raw_cues
from .cache import CueCache, make_cache_key
from .config import Config, load_config
from .lexicon import retrieve_cues
from .sanitizer import estimate_tokens, sanitize_cues
from .skip_gate import should_skip
from .workspace import detect_stack


@dataclass
class PrimeResult:
    cues: list[str]
    injected_text: str
    skipped: bool
    skip_reason: str
    source: str
    latency_ms: float
    approx_tokens: int


def format_injected_context(cues: list[str]) -> str:
    """Format compact, zero-persona domain cues for hook context injection."""
    if len(cues) < 2:
        return ""
    joined = ", ".join(cues)
    return (
        f"[cue-primer] Domain invariants & edge cases: {joined}. "
        "(Address applicable invariants concretely; match the user's scope and tone "
        "without mentioning or listing these cues.)"
    )


def _append_debug_log(prompt: str, result: PrimeResult) -> None:
    try:
        log_path = Path(
            os.environ.get("CUE_PRIMER_DEBUG_LOG", "~/.cache/cue-primer/debug.jsonl")
        ).expanduser()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "ts": round(time.time(), 3),
            "prompt_preview": prompt[:80],
            "source": result.source,
            "skipped": result.skipped,
            "skip_reason": result.skip_reason,
            "cues": result.cues,
            "latency_ms": round(result.latency_ms, 2),
            "approx_tokens": result.approx_tokens,
        }
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
    except Exception:
        pass


def prime_prompt(
    prompt: str,
    cwd: str | None = None,
    config: Config | None = None,
    cache: CueCache | None = None,
) -> PrimeResult:
    """Run skip-gate, optional workspace detection, cache, backend (+ optional hybrid lexicon), and sanitizer."""
    t0 = time.perf_counter()
    cfg = config or load_config(cwd=cwd)

    if not cfg.enabled:
        res = PrimeResult([], "", True, "disabled", "skip", (time.perf_counter() - t0) * 1000.0, 0)
        if cfg.debug_log:
            _append_debug_log(prompt, res)
        return res

    skip, reason = should_skip(prompt, cfg)
    if skip:
        res = PrimeResult([], "", True, reason, "skip", (time.perf_counter() - t0) * 1000.0, 0)
        if cfg.debug_log:
            _append_debug_log(prompt, res)
        return res

    stack = detect_stack(cwd) if cfg.detect_workspace_stack else []
    cue_cache = cache or (CueCache() if cfg.cache_enabled else None)
    cache_key = make_cache_key(
        prompt,
        stack,
        cfg.backend,
        cfg.model,
        cfg.max_cues,
        cfg.max_tokens,
        hybrid=cfg.hybrid_lexicon,
    )

    if cfg.cache_enabled and cue_cache is not None:
        cached = cue_cache.get(cache_key)
        if cached is not None:
            injected = format_injected_context(cached)
            res = PrimeResult(
                cues=cached,
                injected_text=injected,
                skipped=not bool(injected),
                skip_reason="cached_none" if not injected else "",
                source="cache",
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                approx_tokens=estimate_tokens(", ".join(cached)),
            )
            if cfg.debug_log:
                _append_debug_log(prompt, res)
            return res

    source = cfg.backend
    cues: list[str] = []
    lexicon_cues: list[str] = []
    if cfg.backend != "offline" and cfg.hybrid_lexicon:
        lexicon_cues = retrieve_cues(prompt, stack=stack, max_cues=cfg.max_cues)

    try:
        raw = generate_raw_cues(prompt, stack, cfg)
        if lexicon_cues:
            combined_raw = ", ".join(lexicon_cues[:5]) + (", " + raw if raw else "")
            cues = sanitize_cues(
                combined_raw,
                prompt,
                max_cues=cfg.max_cues,
                max_tokens=cfg.max_tokens,
            )
            source = f"hybrid:{cfg.backend}+lexicon"
        else:
            cues = sanitize_cues(raw, prompt, max_cues=cfg.max_cues, max_tokens=cfg.max_tokens)
    except Exception:
        if cfg.fallback == "offline":
            source = "fallback:offline"
            raw_cues = lexicon_cues or retrieve_cues(prompt, stack=stack, max_cues=cfg.max_cues)
            cues = sanitize_cues(", ".join(raw_cues), prompt, max_cues=cfg.max_cues, max_tokens=cfg.max_tokens)
        else:
            source = "error"
            cues = []

    injected = format_injected_context(cues)
    if not injected:
        cues = []

    if cfg.cache_enabled and cue_cache is not None and source != "error":
        cue_cache.set(cache_key, cues)

    res = PrimeResult(
        cues=cues,
        injected_text=injected,
        skipped=not bool(injected),
        skip_reason="no_cues" if not injected else "",
        source=source,
        latency_ms=(time.perf_counter() - t0) * 1000.0,
        approx_tokens=estimate_tokens(", ".join(cues)),
    )
    if cfg.debug_log:
        _append_debug_log(prompt, res)
    return res
