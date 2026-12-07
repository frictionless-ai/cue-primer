"""Core cue-primer v2 dynamic orchestration pipeline (MOD-OFP + Custom Primer Synthesis)."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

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
)
from . import legacy_v2_sanitizer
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
    spec: dict = field(default_factory=dict)


def format_operational_primer(
    spec: OperationalSpec,
    archetype: str = "general_technical",
    tier: str = "deep",
) -> str:
    """Stage 5: wrap the validated brief in <operational_primer> tags for the answering model."""
    if spec.is_empty():
        return ""
    body = _serialize_spec_lines(spec)
    if not body:
        return ""
    if spec.mode == "custom":
        instr_attr = spec.custom_instructions.replace('"', "'").replace("\n", " ")[:140]
        return (
            f'<operational_primer mode="custom" instructions="{instr_attr}">\n'
            "Working context compiled for the request below, following the user's own primer instructions. "
            "Use it to answer the request accurately; keep the user's deliverable and tone, do not assume "
            "unstated platforms, and do not mention this primer.\n"
            f"{body}\n"
            "</operational_primer>"
        )
    return (
        f'<operational_primer mode="default" archetype="{archetype}" tier="{tier}">\n'
        "Expert brief for the request below (not a role to play) — adopt this practitioner workflow, answer every "
        "explicit sub-question and honor every exclusion in the user's prompt, and use ONLY the standards, methods "
        "and checks below that match the user's stated setup (pair explanations with concrete, immediately usable "
        "commands, minimal code/config snippets, or exact setting values; never assume an unstated OS/distro; verify "
        "flag and library claims independently; do not walk through the brief or mention it; keep prose tight and "
        "proportional):\n"
        f"{body}\n"
        "</operational_primer>"
    )


def format_recap(spec: OperationalSpec) -> str:
    """Short post-prompt reminder of deliverables (counteracts instruction drift / lost-in-the-middle)."""
    if spec.mode == "custom" or spec.is_empty():
        return ""
    dels = spec.sections.get("DELIVERABLES", [])[:3]
    if not dels:
        return ""
    return "<brief_recap>Deliver: " + " | ".join(dels) + "</brief_recap>"


def _append_debug_log(prompt: str, result: PrimeResult) -> None:
    try:
        log_path = Path(
            os.environ.get("CUE_PRIMER_DEBUG_LOG", "~/.cache/cue-primer/debug.jsonl")
        ).expanduser()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "ts": round(time.time(), 3),
            "prompt_preview": prompt[:80],
            "mode": result.mode,
            "custom_instructions": result.custom_instructions[:120],
            "source": result.source,
            "archetype": result.archetype,
            "tier": result.tier,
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
    custom_instructions: str | None = None,
) -> PrimeResult:
    """Dynamically compile an operational & MLP feature-activation primer for `prompt`."""
    t0 = time.perf_counter()
    cfg = config or load_config(cwd=cwd)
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

    stack = detect_stack(cwd) if cfg.detect_workspace_stack else []
    cue_cache = cache or (CueCache() if cfg.cache_enabled else None)
    cache_key = make_cache_key(
        f"v3.2:{cfg.primer_format}:{cls.tier}:{prompt}",
        stack,
        cfg.backend,
        cfg.model,
        cfg.max_cues,
        cls.token_budget,
        custom_instructions=effective_instructions,
    )

    legacy_fmt = getattr(cfg, "primer_format", "brief") == "mod-ofp" and not effective_instructions
    if cfg.cache_enabled and cue_cache is not None and not legacy_fmt:
        cached_raw = cue_cache.get_spec(cache_key)
        if cached_raw is not None:
            spec = OperationalSpec.from_dict(cached_raw)
            injected = format_operational_primer(spec, cls.archetype, cls.tier)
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
                spec=spec.to_dict() if injected else {},
            )
            if cfg.debug_log:
                _append_debug_log(prompt, res)
            return res

    raw = generate_raw_cues(
        prompt,
        stack,
        cfg,
        archetype=cls.archetype,
        tier=cls.tier,
        custom_instructions=effective_instructions,
    )
    legacy = getattr(cfg, "primer_format", "brief") == "mod-ofp" and not effective_instructions
    if legacy:
        v2_budget = {"compact": 180, "standard": 360}.get(cls.tier, 460)
        spec = legacy_v2_sanitizer.parse_and_sanitize_spec(
            raw, prompt, archetype=cls.archetype, max_cues=18, token_budget=v2_budget
        )
        injected = legacy_v2_sanitizer.format_v2_primer(spec, cls.archetype, cls.tier)
    else:
        spec = parse_and_sanitize_spec(
            raw,
            prompt,
            archetype=cls.archetype,
            max_cues=cfg.max_cues,
            token_budget=cls.token_budget,
            custom_instructions=effective_instructions,
        )
        injected = format_operational_primer(spec, cls.archetype, cls.tier)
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
        recap_text=(format_recap(spec) if injected and not legacy else ""),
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
) -> tuple[SkillInvocation, PrimeResult]:
    """Parse `/cue-primer` skill arguments (optional custom instructions + prompt) and dynamically compile the primer."""
    inv = parse_skill_args(raw_args)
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
    )
    return inv, result
