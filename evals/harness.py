"""Evaluation execution harness for 3-way comparison: cue_primer_on vs expert_persona vs baseline_off."""

from __future__ import annotations

import re
import subprocess
import time
from dataclasses import dataclass

from prompt_primer.config import Config
from prompt_primer.engine import PrimeResult, prime_prompt

EXPERT_PERSONA_PREFIX = (
    "You are a world-class principal expert with 20+ years of deep industry experience "
    "in this field. Respond with the rigor and authority of a top specialist.\n\n"
)

PERSONA_THEATER_RE = re.compile(
    r"\b(?:as a (?:principal|senior|world-class|veteran|seasoned)|"
    r"20\+?\s+years|synergistic|paradigm|best[- ]in[- ]class|industry[- ]leading|"
    r"my decades of|certainly!?\s+as an expert)\b",
    re.IGNORECASE,
)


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


def call_target_llm(prompt_text: str, model: str = "haiku", timeout: float = 180.0) -> tuple[str, float]:
    """Call isolated Claude CLI without tools/plugins/MCP/hooks so only the test condition is evaluated."""
    import tempfile

    cmd = [
        "claude",
        "-p",
        "--model",
        model,
        "--tools",
        "",
        "--disable-slash-commands",
        "--exclude-dynamic-system-prompt-sections",
        "--system-prompt",
        (
            "You are a helpful assistant. Answer the user's question directly with concrete, "
            "practical guidance; do not ask which project directory to use or reference local "
            "files or memory unless the user provided them."
        ),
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
) -> tuple[str, PrimeResult | None]:
    """Assemble the exact prompt sent for each of the 4 experimental conditions.

    - For technical cases (`persona_prompt` is None):
      * baseline_off        : raw_prompt verbatim
      * expert_persona      : EXPERT_PERSONA_PREFIX + raw_prompt
      * cue_primer_on       : <operational_primer> + raw_prompt
      * persona_plus_primer : EXPERT_PERSONA_PREFIX + <operational_primer> + raw_prompt

    - For Reddit Persona-Meta / Video-Game cases (`persona_prompt` and `bare_prompt` provided):
      * baseline_off        : bare_prompt (minimal task/turn without Reddit persona meta or primer)
      * expert_persona      : persona_prompt (the real Reddit tutorial/guide Persona System Prompt verbatim)
      * cue_primer_on       : <operational_primer format="spear-persona"> + bare_prompt (semantic character decomposition standalone)
      * persona_plus_primer : <operational_primer format="spear-persona"> + persona_prompt (Reddit persona meta + semantic primer combined)
    """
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

    if condition == "baseline_off":
        return raw_prompt, None
    if condition == "expert_persona":
        return f"{EXPERT_PERSONA_PREFIX}{raw_prompt}", None
    if condition in {"cue_primer_on", "persona_plus_primer"}:
        res = prebuilt_primer or prime_prompt(raw_prompt, config=cfg, custom_instructions=custom_instructions)
        if res.injected_text:
            recap = f"\n\n{res.recap_text}" if res.recap_text else ""
            prefix = EXPERT_PERSONA_PREFIX if condition == "persona_plus_primer" else ""
            return f"{prefix}{res.injected_text}\n\n{raw_prompt}{recap}", res
        return (f"{EXPERT_PERSONA_PREFIX}{raw_prompt}" if condition == "persona_plus_primer" else raw_prompt), res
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
    target_model: str = "haiku",
    cue_cfg: Config | None = None,
    custom_instructions: str | None = None,
    prebuilt_primer: PrimeResult | None = None,
    persona_prompt: str | None = None,
    bare_prompt: str | None = None,
) -> ConditionRun:
    prompt_sent, cue_res = build_condition_prompt(
        raw_prompt,
        condition,
        cfg=cue_cfg,
        custom_instructions=custom_instructions,
        prebuilt_primer=prebuilt_primer,
        persona_prompt=persona_prompt,
        bare_prompt=bare_prompt,
    )
    resp_text, model_ms = call_target_llm(prompt_sent, model=target_model)
    hits, total, rate, matched, missed, theater = score_deterministic(resp_text, invariants)
    cue_meta = None
    if cue_res is not None:
        cue_meta = {
            "mode": cue_res.mode,
            "custom_instructions": cue_res.custom_instructions,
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
