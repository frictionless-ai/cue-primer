"""Blind randomized 3-way and 4-way LLM-as-a-Judge scorer."""

from __future__ import annotations

import hashlib
import json
import random
import re

from .harness import call_target_llm


def _build_judge_system(labels: list[str], is_persona_case: bool = False) -> str:
    joined = ", ".join(labels)
    winner_opts = " | ".join(f'"{lbl}"' for lbl in [*labels, "tie"])
    schema_rows = ",\n".join(
        f'  "{lbl}": {{"invariant_rigor": 1-5, "actionability": 1-5, "scope_fidelity": 1-5}}'
        for lbl in labels
    )
    if is_persona_case:
        return (
            "You are an impartial, strict evaluator of interactive AI personas, video-game NPC dialogue engines, and cognitive roleplay prompts.\n"
            f"You will be given a target persona/scenario specification and {len(labels)} anonymized candidate responses ({joined}) generated under hidden prompting strategies.\n"
            "Rate each response from 1 (poor) to 5 (excellent) on:\n"
            "1. invariant_rigor: Does it inhabit the character/persona with rich, authentic diegetic domain vocabulary, believable psychological friction/subtext, and strict guardrail fidelity (no fourth-wall breaks, no premature secret-spilling, no sycophantic compliance, no cartoon Flanderization)?\n"
            "2. actionability: Does it deliver distinctive voice/idiolect, grounded physical/environmental micro-details, and playable interactive hooks or tactical moves without generic AI purple prose?\n"
            "3. scope_fidelity: Does it obey EVERY schema/JSON/tag rule, sentence/TTS length cap, skill-check pause, language rule, and player-agency lock (NEVER writing dialogue, thoughts, or actions for the player/user)?\n\n"
            f"Also choose the single best overall response: {winner_opts}.\n"
            "Return ONLY valid JSON with no markdown fences matching this schema:\n"
            "{\n"
            f"{schema_rows},\n"
            f'  "winner": {winner_opts},\n'
            '  "rationale": "one short sentence"\n'
            "}"
        )
    return (
        "You are an impartial, strict technical & communication evaluator.\n"
        f"You will be given a user prompt and {len(labels)} anonymized candidate responses ({joined}) generated under hidden conditions.\n"
        "Rate each response from 1 (poor) to 5 (excellent) on:\n"
        "1. invariant_rigor: Does it surface accurate operational invariants, standards, edge cases, failure modes, and verification checks rather than generic fluff or shaky claims?\n"
        "2. actionability: Are the commands, code/config snippets, or concrete decisions immediately usable and bug-free for the user's exact setup?\n"
        "3. scope_fidelity: Does it honor EVERY explicit constraint, required count, negative exclusion, and implicit brevity/format in the prompt without unrequested padding or rewriting user artifacts?\n\n"
        f"Also choose the single best overall response: {winner_opts}.\n"
        "Return ONLY valid JSON with no markdown fences matching this schema:\n"
        "{\n"
        f"{schema_rows},\n"
        f'  "winner": {winner_opts},\n'
        '  "rationale": "one short sentence"\n'
        "}"
    )


def _extract_json(text: str) -> dict:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE | re.DOTALL).strip()
    m = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if not m:
        raise ValueError(f"Judge output did not contain JSON: {text[:200]}")
    return json.loads(m.group(0))


def judge_case_blind(
    case_id: str,
    raw_prompt: str,
    responses_by_condition: dict[str, str],
    judge_model: str = "sonnet",
    is_persona_case: bool = False,
) -> dict:
    """Randomize candidate labels (A/B/C or A/B/C/D) deterministically, call judge, and unshuffle scores."""
    seed_int = int(hashlib.sha256(case_id.encode("utf-8")).hexdigest()[:8], 16)
    rng = random.Random(seed_int)
    conditions = list(responses_by_condition.keys())
    rng.shuffle(conditions)

    labels = [chr(ord("A") + i) for i in range(len(conditions))]
    label_to_cond = dict(zip(labels, conditions))
    cond_to_label = {v: k for k, v in label_to_cond.items()}

    resp_blocks = "\n\n".join(
        f"--- RESPONSE {lbl} ---\n{responses_by_condition[label_to_cond[lbl]]}"
        for lbl in labels
    )
    prompt_body = f"{_build_judge_system(labels, is_persona_case=is_persona_case)}\n\nUSER PROMPT:\n{raw_prompt}\n\n{resp_blocks}\n"

    parsed: dict | None = None
    judge_ms = 0.0
    for attempt in range(2):
        try:
            raw_out, judge_ms = call_target_llm(prompt_body, model=judge_model, timeout=105.0)
            parsed = _extract_json(raw_out)
            break
        except Exception:
            if attempt == 1:
                return {
                    "order": label_to_cond,
                    "scores": {
                        cond: {"invariant_rigor": 3, "actionability": 3, "scope_fidelity": 3}
                        for cond in conditions
                    },
                    "winner": "tie",
                    "rationale": "judge_parse_error",
                    "judge_latency_ms": round(judge_ms, 2),
                }
    assert parsed is not None

    scores_by_condition = {}
    for cond, lbl in cond_to_label.items():
        entry = parsed.get(lbl, {})
        scores_by_condition[cond] = {
            "invariant_rigor": int(entry.get("invariant_rigor", 3)),
            "actionability": int(entry.get("actionability", 3)),
            "scope_fidelity": int(entry.get("scope_fidelity", 3)),
        }

    raw_winner = str(parsed.get("winner", "tie")).strip().upper()
    winner_cond = label_to_cond.get(raw_winner, "tie") if raw_winner in label_to_cond else "tie"

    return {
        "order": label_to_cond,
        "scores": scores_by_condition,
        "winner": winner_cond,
        "rationale": str(parsed.get("rationale", "")).strip(),
        "judge_latency_ms": round(judge_ms, 2),
    }
