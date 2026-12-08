"""Core prompt-primer v2.0 pipeline: Blind Two-Stage Domain Context Primer + Multi-Turn Session State."""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import legacy_v2_sanitizer
from .arg_parser import SkillInvocation, parse_skill_args
from .backends import extract_domain_raw, generate_blind_primer_raw, generate_raw_cues
from .cache import CueCache, make_cache_key
from .classifier import classify_prompt
from .config import Config, load_config
from .sanitizer import (
    DomainDescriptor,
    OperationalSpec,
    estimate_tokens,
    normalize_plain_prose,
    parse_and_sanitize_spec,
    sanitize_domain_descriptor,
    serialize_brief,
)
from .session import (
    SessionState,
    clear_session,
    load_session,
    save_session,
    update_session_from_turn,
)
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
    archetype: str = "none"
    tier: str = "skip"
    mode: str = "default"
    custom_instructions: str = ""
    recap_text: str = ""
    session_id: str = ""
    session_turn: int = 0
    role_prefix: str = ""
    domain: str = ""
    spec: dict = field(default_factory=dict)


def _has_explicit_stack_context(prompt: str, unstated: str) -> bool:
    if not unstated:
        return True
    if "```" in (prompt or "") and any(k in unstated.lower() for k in ("language", "syntax", "snippet")):
        return True
    return False


def format_context_primer(
    spec: OperationalSpec,
    session_banner: str = "",
    combine_persona: bool = False,
    prompt: str = "",
) -> str:
    """Format the sanitized declarative context block cleanly inside `<context_primer>`."""
    if spec.is_empty():
        return ""

    role_part = f"{spec.role_prefix}\n\n" if (combine_persona and spec.role_prefix) else ""
    sess_part = f"\n{session_banner}" if session_banner else ""

    if spec.mode == "custom":
        body = normalize_plain_prose(spec.custom_body) if "\n" not in spec.custom_body else spec.custom_body.strip()
        if not body:
            return ""
        dom_line = f"Context: {spec.domain}.\n" if spec.domain else ""
        return (
            f"{role_part}"
            "<context_primer>\n"
            f"{dom_line}{body}{sess_part}\n"
            "</context_primer>"
        )

    lines: list[str] = []
    if spec.domain:
        lines.append(f"Context: {spec.domain}.")
    elif spec.sections.get("DOMAIN"):
        lines.append(f"Context: {' '.join(spec.sections['DOMAIN'])}.")

    prose_sents: list[str] = []
    for k in ("STANDARDS", "PITFALLS", "VERIFICATION"):
        if spec.sections.get(k):
            prose_sents.append(normalize_plain_prose(" ".join(spec.sections[k])))
    if prose_sents:
        lines.append(" ".join(prose_sents))

    if not lines:
        fallback = serialize_brief(spec)
        if not fallback:
            return ""
        lines.append(fallback)

    body = "\n".join(lines)
    # Final safety sweep for em dashes or accidental imperative boilerplate
    body = body.replace("\u2014", ", ").replace("\u2013", ", ")
    body = re.sub(r"\[\s*HARD\s+CONSTRAINT\s+LOCK\s*\]:?", "", body, flags=re.IGNORECASE)
    return (
        f"{role_part}"
        "<context_primer>\n"
        f"{body}{sess_part}\n"
        "</context_primer>"
    )


# Backward-compatible alias
format_operational_primer = format_context_primer


def format_recap(spec: OperationalSpec) -> str:
    """No trailing imperative verification anchors in v2.0."""
    return ""


def _append_debug_log(prompt: str, result: PrimeResult) -> None:
    try:
        log_path = Path(
            os.environ.get("PROMPT_PRIMER_DEBUG_LOG")
            or os.environ.get("CUE_PRIMER_DEBUG_LOG")
            or "~/.cache/prompt-primer/debug.jsonl"
        ).expanduser()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "ts": round(time.time(), 3),
            "prompt_preview": prompt[:80],
            "mode": result.mode,
            "domain": result.domain,
            "role_prefix": result.role_prefix,
            "session_id": result.session_id,
            "session_turn": result.session_turn,
            "source": result.source,
            "archetype": result.archetype,
            "tier": result.tier,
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
    custom_instructions: str | None = None,
    session_id: str | None = None,
    session_updates: dict[str, list[str]] | None = None,
    sessions_dir: Path | None = None,
    combine_persona: bool | None = None,
) -> PrimeResult:
    """Compile a blind two-stage domain context primer (Stage 1 domain extraction -> Stage 2 blind primer)."""
    t0 = time.perf_counter()
    cfg = config or load_config(cwd=cwd)
    use_persona = cfg.combine_persona if combine_persona is None else combine_persona
    effective_instructions = (
        custom_instructions.strip()
        if custom_instructions and custom_instructions.strip()
        else (cfg.default_instructions.strip() or None)
    )
    mode = "custom" if effective_instructions else "default"

    cls = classify_prompt(prompt, cfg, custom_instructions=effective_instructions)
    if cls.skip:
        res = PrimeResult(
            [],
            "",
            True,
            cls.skip_reason,
            "skip",
            (time.perf_counter() - t0) * 1000.0,
            0,
            mode=mode,
            custom_instructions=effective_instructions or "",
        )
        if cfg.debug_log:
            _append_debug_log(prompt, res)
        return res

    session_state: SessionState | None = None
    session_banner = ""
    if session_id and session_id.strip():
        session_state = load_session(session_id, base_dir=sessions_dir)
        upd = session_updates or {}
        update_session_from_turn(
            session_state,
            prompt,
            consistent=upd.get("consistent"),
            preserve=upd.get("preserve"),
            verified=upd.get("verified"),
            reconsider=upd.get("reconsider"),
        )
        session_banner = session_state.format_injected_state_banner()
        save_session(session_state, base_dir=sessions_dir)

    stack = detect_stack(cwd) if cfg.detect_workspace_stack else []
    cue_cache = cache or (CueCache() if cfg.cache_enabled else None)
    legacy_fmt = getattr(cfg, "primer_format", "spear") == "mod-ofp" and not effective_instructions

    if legacy_fmt:
        raw = generate_raw_cues(
            prompt,
            stack,
            cfg,
            archetype=cls.archetype,
            tier=cls.tier,
            custom_instructions=effective_instructions,
        )
        v2_budget = {"compact": 180, "standard": 360}.get(cls.tier, 460)
        spec = legacy_v2_sanitizer.parse_and_sanitize_spec(
            raw, prompt, archetype=cls.archetype, max_cues=18, token_budget=v2_budget
        )
        injected = legacy_v2_sanitizer.format_v2_primer(spec, cls.archetype, cls.tier)
        res = PrimeResult(
            cues=spec.primitives if injected else [],
            injected_text=injected,
            skipped=not bool(injected),
            skip_reason="empty_compiler_output" if not injected else "",
            source=cfg.backend,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            approx_tokens=estimate_tokens(injected) if injected else 0,
            archetype=cls.archetype,
            tier=cls.tier,
            mode=mode,
            custom_instructions=effective_instructions or "",
            recap_text="",
            session_id=session_state.session_id if session_state else "",
            session_turn=session_state.turn_count if session_state else 0,
            spec=spec.to_dict() if injected else {},
        )
        if cfg.debug_log:
            _append_debug_log(prompt, res)
        return res

    # --- Stage 1: Extract (ROLE, DOMAIN) with fenced code stripped ---
    dom_cache_payload = json.dumps(
        {
            "v": "2.2.0-dom",
            "stack": stack,
            "base_url": cfg.base_url if cfg.backend in {"ollama", "openai-compat", "anthropic"} else "",
            "prompt": prompt,
        },
        sort_keys=True,
    )
    dom_cache_key = make_cache_key(dom_cache_payload, stack, cfg.backend, cfg.model, cfg.max_cues, 120)
    descriptor: DomainDescriptor | None = None
    dom_cached = False
    if cfg.cache_enabled and cue_cache is not None:
        cached_dom = cue_cache.get_spec(dom_cache_key)
        if isinstance(cached_dom, dict) and cached_dom.get("domain"):
            descriptor = DomainDescriptor(
                role=str(cached_dom.get("role", "software engineer")),
                domain=str(cached_dom.get("domain", "")),
                unstated=str(cached_dom.get("unstated", "")),
                role_prefix=str(cached_dom.get("role_prefix", "")),
            )
            dom_cached = True

    if descriptor is None:
        raw_dom = extract_domain_raw(prompt, stack, cfg)
        descriptor = sanitize_domain_descriptor(raw_dom, prompt)
        if cfg.cache_enabled and cue_cache is not None and descriptor.domain:
            cue_cache.set_spec(
                dom_cache_key,
                {
                    "role": descriptor.role,
                    "domain": descriptor.domain,
                    "unstated": descriptor.unstated,
                    "role_prefix": descriptor.role_prefix,
                },
            )

    # --- Stage 2: Strictly blind primer from (domain, role, tier, custom_instructions) ---
    primer_cache_payload = json.dumps(
        {
            "v": "2.2.0-primer",
            "domain": descriptor.domain,
            "role": descriptor.role,
            "tier": cls.tier,
            "base_url": cfg.base_url if cfg.backend in {"ollama", "openai-compat", "anthropic"} else "",
        },
        sort_keys=True,
    )
    primer_cache_key = make_cache_key(
        primer_cache_payload,
        [],
        cfg.backend,
        cfg.model,
        cfg.max_cues,
        cls.token_budget,
        custom_instructions=effective_instructions,
    )
    spec: OperationalSpec | None = None
    primer_cached = False
    if cfg.cache_enabled and cue_cache is not None:
        cached_raw = cue_cache.get_spec(primer_cache_key)
        if cached_raw is not None:
            spec = OperationalSpec.from_dict(cached_raw)
            # Re-bind prompt-specific unstated note and role_prefix from Stage 1 descriptor
            spec.role = descriptor.role
            spec.domain = descriptor.domain
            spec.unstated = descriptor.unstated
            spec.role_prefix = descriptor.role_prefix
            primer_cached = True

    if spec is None:
        raw_primer = generate_blind_primer_raw(
            domain=descriptor.domain,
            role=descriptor.role,
            cfg=cfg,
            tier=cls.tier,
            custom_instructions=effective_instructions,
        )
        spec = parse_and_sanitize_spec(
            raw_primer,
            user_prompt=prompt,
            archetype=cls.archetype,
            max_cues=cfg.max_cues,
            token_budget=cls.token_budget,
            custom_instructions=effective_instructions,
            topology=cls.topology,
            tier=cls.tier,
            descriptor=descriptor,
        )
        if cfg.cache_enabled and cue_cache is not None and not spec.is_empty():
            cue_cache.set_spec(primer_cache_key, spec.to_dict())

    injected = format_context_primer(
        spec,
        session_banner=session_banner,
        combine_persona=use_persona,
        prompt=prompt,
    )
    source = "cache" if (dom_cached and primer_cached) else cfg.backend
    res = PrimeResult(
        cues=spec.primitives if injected else [],
        injected_text=injected,
        skipped=not bool(injected),
        skip_reason="empty_compiler_output" if not injected else "",
        source=source,
        latency_ms=(time.perf_counter() - t0) * 1000.0,
        approx_tokens=estimate_tokens(injected) if injected else 0,
        archetype=cls.archetype,
        tier=cls.tier,
        mode=mode,
        custom_instructions=effective_instructions or "",
        recap_text="",
        session_id=session_state.session_id if session_state else "",
        session_turn=session_state.turn_count if session_state else 0,
        role_prefix=descriptor.role_prefix,
        domain=descriptor.domain,
        spec=spec.to_dict() if injected else {},
    )
    if cfg.debug_log:
        _append_debug_log(prompt, res)
    return res


def prime_skill_invocation(
    raw_args: str,
    cwd: str | None = None,
    config: Config | None = None,
    cache: CueCache | None = None,
    sessions_dir: Path | None = None,
) -> tuple[SkillInvocation, PrimeResult]:
    """Parse `/prompt-primer` skill arguments and compile the blind domain context primer."""
    inv = parse_skill_args(raw_args)
    if inv.reset_session and inv.session_id:
        clear_session(inv.session_id, base_dir=sessions_dir)
    base_cfg = config or load_config(cwd=cwd)
    cfg = Config(**base_cfg.to_dict())
    if inv.depth:
        cfg.depth = inv.depth
    if inv.backend:
        cfg.backend = inv.backend
    if inv.model:
        cfg.model = inv.model
    result = prime_prompt(
        inv.prompt,
        cwd=cwd,
        config=cfg,
        cache=cache,
        custom_instructions=inv.custom_instructions,
        session_id=inv.session_id,
        session_updates={
            "preserve": inv.preserve,
            "verified": inv.verified,
            "reconsider": inv.reconsider,
        },
        sessions_dir=sessions_dir,
        combine_persona=True if inv.with_persona else None,
    )
    return inv, result
