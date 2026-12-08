"""Evaluation execution harness for 4-way comparison: Context Primer vs Industry Role vs Role+Primer vs Raw Prompt."""

from __future__ import annotations

import re
import subprocess
import time
from dataclasses import dataclass

from prompt_primer.config import Config
from prompt_primer.engine import PrimeResult, prime_prompt

EXPERT_PERSONA_PREFIX = (
    "You are a software engineer specializing in software architecture and debugging.\n\n"
)

PERSONA_THEATER_RE = re.compile(
    r"\b(?:as a (?:principal|senior|world[- ]class|veteran|seasoned|software|backend|database|security)|"
    r"synergistic|paradigm|best[- ]in[- ]class|industry[- ]leading|"
    r"certainly!?\s+as an?\s+|great question!)\b",
    re.IGNORECASE,
)


def resolve_claude_model_name(model: str) -> str:
    m = (model or "haiku").strip()
    if m in {"", "haiku", "claude-haiku-5-5"}:
        return "claude-haiku-5-5"
    if m in {"sonnet", "claude-sonnet-5-5"}:
        return "claude-sonnet-5-5"
    return m


@dataclass
class ConditionRun:
    condition: str  # "cue_primer_on" | "expert_persona" | "baseline_off"
    prompt_sent: str
    response_text: str
    model_latency_ms: float
    word_count: int
    invariant_hits: int
    invariant_total: int
    invariant_hit_rate: float
    matched_invariants: list[str]
    missed_invariants: list[str]
    persona_theater_hits: int
    cue_result: dict | None = None


def call_target_llm(prompt_text: str, model: str = "claude-haiku-5-5", timeout: float = 180.0) -> tuple[str, float]:
    """Call isolated Claude CLI without tools/plugins/MCP/hooks so only the test condition is evaluated."""
    import tempfile

    cmd = [
        "claude",
        "-p",
        "--model",
        resolve_claude_model_name(model),
        "--tools",
        "",
        "--disable-slash-commands",
        "--exclude-dynamic-system-prompt-sections",
        "--system-prompt",
        "Answer the user's request directly.",
        "--strict-mcp-config",
        "--mcp-config",
        '{"mcpServers":{}}',
        "--setting-sources",
        "",
        "--no-session-persistence",
    ]
    last_err: Exception | None = None
    for attempt in range(3):
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                input=prompt_text,
                capture_output=True,
                text=True,
                cwd=tempfile.gettempdir(),
                timeout=timeout,
                check=False,
            )
            latency_ms = (time.perf_counter() - t0) * 1000.0
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip(), latency_ms
            last_err = RuntimeError(f"claude -p failed ({proc.returncode}): {proc.stderr.strip()}")
        except subprocess.TimeoutExpired as exc:
            last_err = exc
        if attempt < 2:
            time.sleep(2.5 * (attempt + 1))
    raise RuntimeError(f"claude -p failed after retry: {last_err}")


def build_condition_prompt(
    raw_prompt: str,
    condition: str,
    cfg: Config | None = None,
    custom_instructions: str | None = None,
    prebuilt_primer: PrimeResult | None = None,
    persona_prompt: str | None = None,
    bare_prompt: str | None = None,
    role_prefix: str | None = None,
) -> tuple[str, PrimeResult | None]:
    """Assemble the exact prompt sent for each of the 4 experimental conditions."""
    if persona_prompt:
        eff_bare = bare_prompt or raw_prompt
        if condition == "baseline_off":
            return eff_bare, None
        if condition == "expert_persona":
            return persona_prompt, None
        if condition in {"cue_primer_on", "persona_plus_primer"}:
            res = prebuilt_primer or prime_prompt(persona_prompt, config=cfg, custom_instructions=custom_instructions)
            if res.injected_text:
                target_body = persona_prompt if condition == "persona_plus_primer" else eff_bare
                return f"{res.injected_text}\n\n{target_body}", res
            return (persona_prompt if condition == "persona_plus_primer" else eff_bare), res
        raise ValueError(f"Unknown condition: {condition}")

    eff_role = (role_prefix.strip() + "\n\n") if (role_prefix and role_prefix.strip()) else None

    if condition == "baseline_off":
        return raw_prompt, None
    if condition == "expert_persona":
        pref = eff_role or (prebuilt_primer.role_prefix + "\n\n" if (prebuilt_primer and prebuilt_primer.role_prefix) else EXPERT_PERSONA_PREFIX)
        return f"{pref}{raw_prompt}", None
    if condition in {"cue_primer_on", "persona_plus_primer"}:
        res = prebuilt_primer or prime_prompt(raw_prompt, config=cfg, custom_instructions=custom_instructions)
        pref = eff_role or ((res.role_prefix + "\n\n") if res.role_prefix else EXPERT_PERSONA_PREFIX)
        if res.injected_text:
            prefix = pref if condition == "persona_plus_primer" else ""
            return f"{prefix}{res.injected_text}\n\n{raw_prompt}", res
        return (f"{pref}{raw_prompt}" if condition == "persona_plus_primer" else raw_prompt), res
    raise ValueError(f"Unknown condition: {condition}")


def score_deterministic(
    response_text: str,
    invariants: tuple[tuple[str, str], ...],
) -> tuple[int, int, float, list[str], list[str], int]:
    matched: list[str] = []
    missed: list[str] = []
    for label, pattern in invariants:
        if re.search(pattern, response_text, re.IGNORECASE):
            matched.append(label)
        else:
            missed.append(label)
    total = len(invariants)
    hits = len(matched)
    rate = (hits / total) if total else 1.0
    theater_hits = len(PERSONA_THEATER_RE.findall(response_text))
    return hits, total, rate, matched, missed, theater_hits


def run_single_condition(
    raw_prompt: str,
    invariants: tuple[tuple[str, str], ...],
    condition: str,
    target_model: str = "claude-haiku-5-5",
    cue_cfg: Config | None = None,
    custom_instructions: str | None = None,
    prebuilt_primer: PrimeResult | None = None,
    persona_prompt: str | None = None,
    bare_prompt: str | None = None,
    role_prefix: str | None = None,
) -> ConditionRun:
    prompt_sent, cue_res = build_condition_prompt(
        raw_prompt,
        condition,
        cfg=cue_cfg,
        custom_instructions=custom_instructions,
        prebuilt_primer=prebuilt_primer,
        persona_prompt=persona_prompt,
        bare_prompt=bare_prompt,
        role_prefix=role_prefix,
    )
    resp_text, model_ms = call_target_llm(prompt_sent, model=target_model)
    hits, total, rate, matched, missed, theater = score_deterministic(resp_text, invariants)
    cue_meta = None
    if cue_res is not None:
        cue_meta = {
            "mode": cue_res.mode,
            "custom_instructions": cue_res.custom_instructions,
            "domain": cue_res.domain,
            "role_prefix": cue_res.role_prefix,
            "cues": cue_res.cues,
            "skipped": cue_res.skipped,
            "skip_reason": cue_res.skip_reason,
            "source": cue_res.source,
            "latency_ms": round(cue_res.latency_ms, 2),
            "approx_tokens": cue_res.approx_tokens,
            "archetype": cue_res.archetype,
            "tier": cue_res.tier,
            "density_score": cue_res.spec.get("density_score", 0.0) if cue_res.spec else 0.0,
        }
    return ConditionRun(
        condition=condition,
        prompt_sent=prompt_sent,
        response_text=resp_text,
        model_latency_ms=round(model_ms, 2),
        word_count=len(resp_text.split()),
        invariant_hits=hits,
        invariant_total=total,
        invariant_hit_rate=round(rate, 4),
        matched_invariants=matched,
        missed_invariants=missed,
        persona_theater_hits=theater,
        cue_result=cue_meta,
    )
