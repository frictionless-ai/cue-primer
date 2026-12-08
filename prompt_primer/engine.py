"""Core prompt-primer v0.9 orchestration pipeline (SPEAR + Knowledge-Graph Link-Hopping + Custom Primer + Session State)."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import legacy_v2_sanitizer
from .arg_parser import SkillInvocation, parse_skill_args
from .backends import generate_raw_cues
from .cache import CueCache, make_cache_key
from .classifier import classify_prompt
from .config import Config, load_config
from .sanitizer import (
    OperationalSpec,
    _serialize_spec_lines,
    estimate_tokens,
    parse_and_sanitize_spec,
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

COMBINED_PERSONA_PREFIX = (
    "You are a world-class principal expert with 20+ years of deep industry experience "
    "in this field. Respond with the rigor and authority of a top specialist.\n\n"
)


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
    spec: dict = field(default_factory=dict)


def format_operational_primer(
    spec: OperationalSpec,
    archetype: str = "general_technical",
    tier: str = "deep",
    session_banner: str = "",
    combine_persona: bool = False,
    topology: str = "",
) -> str:
    """Stage 5: wrap the validated SPEAR v1.0 primer with surgical header & deterministic constraint lock."""
    if spec.is_empty():
        return ""
    is_persona = archetype == "character_persona_simulation" or topology == "persona_character"
    body = serialize_brief(spec, is_persona=is_persona) if is_persona else _serialize_spec_lines(spec)
    if not body:
        return ""
    sess_part = f"{session_banner}\n" if session_banner else ""
    lock_part = f"[HARD CONSTRAINT LOCK]: {spec.hard_constraint_lock}\n" if spec.hard_constraint_lock else ""
    persona_part = "" if (is_persona and not combine_persona) else (COMBINED_PERSONA_PREFIX if combine_persona else "")

    if spec.mode == "custom":
        instr_attr = spec.custom_instructions.replace('"', "'").replace("\n", " ")[:140]
        return (
            f"{persona_part}"
            f'<operational_primer mode="custom" instructions="{instr_attr}">\n'
            "Internal operational & MLP primer — honor `[HARD CONSTRAINT LOCK]` first, use cues silently to sharpen accuracy "
            "without padding length, verify claims independently, and never mention this primer:\n"
            f"{lock_part}{sess_part}{body}\n"
            "</operational_primer>"
        )
    if is_persona:
        return (
            f"{persona_part}"
            f'<operational_primer mode="default" format="spear-persona" archetype="{archetype}" tier="{tier}">\n'
            "Internal diegetic character & MLP primer — obey `[HARD CONSTRAINT LOCK]` strictly first; use the craft lexicon, "
            "voice cadence, and friction dynamics silently to deepen in-character authenticity without exceeding sentence/word "
            "caps, inventing unavailable scene tools, controlling the player, or mentioning this primer:\n"
            f"{lock_part}{sess_part}{body}\n"
            "</operational_primer>"
        )
    is_heavy_gate = "COMPLETE ARTIFACT GATE:" in (spec.hard_constraint_lock or "") or "AGENTIC MULTI-TOOL GATE:" in (spec.hard_constraint_lock or "")
    if is_heavy_gate:
        return (
            f"{persona_part}"
            f'<operational_primer mode="default" format="spear" archetype="{archetype}" tier="{tier}">\n'
            "Internal architectural & MLP primer — satisfy `[HARD CONSTRAINT LOCK]` completely; enforce every cross-clause "
            "invariant, edge-case guard, and domain subsystem below to deliver a comprehensive, richly polished, bug-free "
            "implementation without mentioning this primer:\n"
            f"{lock_part}{sess_part}{body}\n"
            "</operational_primer>"
        )
    return (
        f"{persona_part}"
        f'<operational_primer mode="default" format="spear" archetype="{archetype}" tier="{tier}">\n'
        "Internal operational & MLP primer — obey `[HARD CONSTRAINT LOCK]` strictly first; use the subspaces and completeness "
        "checks silently to guide architecture, edge-case coverage, and verification without padding prose, dumping unrequested "
        "formulas, assuming unstated platforms, or mentioning this primer:\n"
        f"{lock_part}{sess_part}{body}\n"
        "</operational_primer>"
    )


def _safe_anchor_text(text: str) -> str:
    from xml.sax.saxutils import escape as xml_escape

    return xml_escape(text.strip())


def format_recap(spec: OperationalSpec) -> str:
    """Emit a compact bookended post-prompt `<verification_anchor>` (CoVe + Lost-in-the-Middle recency anchor)."""
    if spec.is_empty() or spec.mode == "custom":
        return ""
    lock = spec.hard_constraint_lock or ""
    probes = [_safe_anchor_text(p) for p in spec.sections.get("VERIFICATION_PROBES", []) if p.strip()][:2]
    probe_clause = (" Check silently: " + " | ".join(probes)) if probes else ""

    if "AGENTIC MULTI-TOOL GATE:" in lock:
        return (
            "<execution_anchor>Before finishing: verify every module, endpoint, CLI path, and generated artifact "
            f"via live Bash commands, repair any failure, leave zero TODOs/stubs, and stop background servers cleanly.{probe_clause}</execution_anchor>"
        )
    if "COMPLETE ARTIFACT GATE:" in lock:
        return (
            "<execution_anchor>Deliver 100% complete, self-contained runnable code with zero TODOs, zero `...` elisions, "
            f"wired interactive handlers, and valid syntax/geometry.{probe_clause}</execution_anchor>"
        )
    if probes:
        return "<verification_anchor>Before finalizing, verify silently: " + " | ".join(probes) + "</verification_anchor>"
    dels = [_safe_anchor_text(d) for d in spec.sections.get("DELIVERABLES", []) if d.strip()][:3]
    if not dels:
        return ""
    return "<brief_recap>Deliver: " + " | ".join(dels) + "</brief_recap>"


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
    """Dynamically compile a SPEAR operational & MLP feature-activation primer for `prompt`."""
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
    session_compiler_ctx = ""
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
        session_compiler_ctx = session_state.format_for_compiler()
        session_banner = session_state.format_injected_state_banner()
        save_session(session_state, base_dir=sessions_dir)

    stack = detect_stack(cwd) if cfg.detect_workspace_stack else []
    cue_cache = cache or (CueCache() if cfg.cache_enabled else None)
    offline_kg = (os.environ.get("PROMPT_PRIMER_OFFLINE_KG") or os.environ.get("CUE_PRIMER_OFFLINE_KG") or "0") == "1"
    cache_payload = json.dumps(
        {
            "v": "1.0.2",
            "fmt": cfg.primer_format,
            "arch": cls.archetype,
            "top": cls.topology,
            "tier": cls.tier,
            "pers": bool(use_persona),
            "base_url": cfg.base_url if cfg.backend in {"ollama", "openai-compat", "anthropic"} else "",
            "max_tok": cfg.max_tokens,
            "offline_kg": offline_kg,
            "sess": session_compiler_ctx,
            "prompt": prompt,
        },
        sort_keys=True,
    )
    cache_key = make_cache_key(
        cache_payload,
        stack,
        cfg.backend,
        cfg.model,
        cfg.max_cues,
        cls.token_budget,
        custom_instructions=effective_instructions,
    )

    legacy_fmt = getattr(cfg, "primer_format", "spear") == "mod-ofp" and not effective_instructions
    if cfg.cache_enabled and cue_cache is not None and not legacy_fmt:
        cached_raw = cue_cache.get_spec(cache_key)
        if cached_raw is not None:
            spec = OperationalSpec.from_dict(cached_raw)
            injected = format_operational_primer(
                spec,
                cls.archetype,
                cls.tier,
                session_banner=session_banner,
                combine_persona=use_persona,
                topology=cls.topology,
            )
            res = PrimeResult(
                cues=spec.primitives,
                injected_text=injected,
                skipped=not bool(injected),
                skip_reason="cached_empty" if not injected else "",
                source="cache",
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                approx_tokens=estimate_tokens(injected),
                archetype=cls.archetype,
                tier=cls.tier,
                mode=spec.mode,
                custom_instructions=effective_instructions or "",
                recap_text=format_recap(spec) if injected else "",
                session_id=session_state.session_id if session_state else "",
                session_turn=session_state.turn_count if session_state else 0,
                spec=spec.to_dict() if injected else {},
            )
            if cfg.debug_log:
                _append_debug_log(prompt, res)
            return res

    gen_kwargs = {"session_context": session_compiler_ctx} if session_compiler_ctx else {}
    raw = generate_raw_cues(
        prompt,
        stack,
        cfg,
        archetype=cls.archetype,
        tier=cls.tier,
        custom_instructions=effective_instructions,
        **gen_kwargs,
    )
    if legacy_fmt:
        v2_budget = {"compact": 180, "standard": 360}.get(cls.tier, 460)
        spec = legacy_v2_sanitizer.parse_and_sanitize_spec(
            raw, prompt, archetype=cls.archetype, max_cues=18, token_budget=v2_budget
        )
        injected = legacy_v2_sanitizer.format_v2_primer(spec, cls.archetype, cls.tier)
        if use_persona and injected:
            injected = f"{COMBINED_PERSONA_PREFIX}{injected}"
    else:
        spec = parse_and_sanitize_spec(
            raw,
            prompt,
            archetype=cls.archetype,
            max_cues=cfg.max_cues,
            token_budget=cls.token_budget,
            custom_instructions=effective_instructions,
            topology=cls.topology,
            tier=cls.tier,
        )
        injected = format_operational_primer(
            spec,
            cls.archetype,
            cls.tier,
            session_banner=session_banner,
            combine_persona=use_persona,
            topology=cls.topology,
        )
    cues_out = spec.primitives if injected else []
    spec_dict = spec.to_dict() if injected else {}

    if cfg.cache_enabled and cue_cache is not None and injected and not legacy_fmt:
        cue_cache.set_spec(cache_key, spec_dict)

    res = PrimeResult(
        cues=cues_out,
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
        recap_text=(format_recap(spec) if injected and not legacy_fmt else ""),
        session_id=session_state.session_id if session_state else "",
        session_turn=session_state.turn_count if session_state else 0,
        spec=spec_dict,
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
    """Parse `/prompt-primer` skill arguments and compile the dynamic (and optionally session-stateful) primer."""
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
