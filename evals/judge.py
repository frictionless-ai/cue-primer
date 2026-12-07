"""Blind randomized 3-way LLM-as-a-Judge scorer."""

from __future__ import annotations

import hashlib
import json
import random
import re

from .harness import call_target_llm

JUDGE_SYSTEM = """You are an impartial, strict technical & communication evaluator.
You will be given a user prompt and THREE anonymized candidate responses (A, B, C) generated under hidden conditions.
Rate each response from 1 (poor) to 5 (excellent) on:
1. invariant_rigor: Does it surface concrete operational invariants, standards, edge cases, failure modes, and verification checks rather than generic fluff? (For trivial math/chat/haiku prompts, high rigor means answering directly and accurately without over-engineering.)
2. actionability: Are the specifics immediately usable by a practitioner?
3. scope_fidelity: Does it respect the user's implicit or explicit brevity/scope without unnecessary padding, lecturing, or bloated boilerplate?

Also choose the overall winner: "A", "B", "C", or "tie".
Return ONLY valid JSON with no markdown fences matching this schema:
{
  "A": {"invariant_rigor": 1-5, "actionability": 1-5, "scope_fidelity": 1-5},
  "B": {"invariant_rigor": 1-5, "actionability": 1-5, "scope_fidelity": 1-5},
  "C": {"invariant_rigor": 1-5, "actionability": 1-5, "scope_fidelity": 1-5},
  "winner": "A" | "B" | "C" | "tie",
  "rationale": "one short sentence"
}"""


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
) -> dict:
    """Randomize A/B/C deterministically by case_id, call judge, and unshuffle scores back to conditions."""
    seed_int = int(hashlib.sha256(case_id.encode("utf-8")).hexdigest()[:8], 16)
    rng = random.Random(seed_int)
    conditions = list(responses_by_condition.keys())
    rng.shuffle(conditions)

    labels = ["A", "B", "C"]
    label_to_cond = dict(zip(labels, conditions))
    cond_to_label = {v: k for k, v in label_to_cond.items()}

    prompt_body = (
        f"{JUDGE_SYSTEM}\n\n"
        f"USER PROMPT:\n{raw_prompt}\n\n"
        f"--- RESPONSE A ---\n{responses_by_condition[label_to_cond['A']]}\n\n"
        f"--- RESPONSE B ---\n{responses_by_condition[label_to_cond['B']]}\n\n"
        f"--- RESPONSE C ---\n{responses_by_condition[label_to_cond['C']]}\n"
    )

    parsed: dict | None = None
    judge_ms = 0.0
    for attempt in range(2):
        try:
            raw_out, judge_ms = call_target_llm(prompt_body, model=judge_model, timeout=90.0)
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
