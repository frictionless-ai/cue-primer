"""Sanitizer and hard token-budget enforcer for extracted domain cues."""

from __future__ import annotations

import re

THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
LEADING_LABEL_RE = re.compile(
    r"^(?:here\s+are\s+[^:]*:|domain\s+cues?:|cues?:|tags?:|keywords?:|output:)\s*",
    re.IGNORECASE,
)
BULLET_PREFIX_RE = re.compile(r"^\s*(?:[-*•]+|\d+[.)])\s*")
NON_WORD_RE = re.compile(r"[^a-z0-9]+")

PERSONA_BANLIST = (
    "you are",
    "act as",
    "pretend",
    "roleplay",
    "persona",
    "expert",
    "senior",
    "principal",
    "staff engineer",
    "years of experience",
    "world-class",
    "world class",
    "veteran",
    "specialist",
    "best practices",
    "high quality",
    "production-grade",
    "production grade",
    "ensure that",
    "make sure",
    "be thorough",
    "carefully",
    "remember to",
    "step by step",
    "step-by-step",
    "as an ai",
    "rigorous",
    "synergistic",
)


def estimate_tokens(text: str) -> int:
    """Rough conservative token estimate without external tokenizers."""
    words = len(text.split())
    return int(words * 1.35 + 0.5) if words else 0


def _norm_tokens(text: str) -> set[str]:
    return {t for t in NON_WORD_RE.split(text.lower()) if len(t) >= 2}


def sanitize_cues(
    raw_text: str,
    user_prompt: str,
    max_cues: int = 8,
    max_tokens: int = 28,
) -> list[str]:
    """Clean model output into concise, persona-free, non-redundant domain cues."""
    if not raw_text:
        return []

    cleaned = THINK_BLOCK_RE.sub("", raw_text).strip()
    if not cleaned:
        return []

    # Take first substantive paragraph/line block if model added trailing chatter
    cleaned = cleaned.splitlines()[0].strip() if "\n" not in cleaned else cleaned
    cleaned = LEADING_LABEL_RE.sub("", cleaned).strip()

    if not cleaned or re.fullmatch(r"none\.?|n/a\.?|null\.?|skip\.?", cleaned, re.IGNORECASE):
        return []

    prompt_tokens = _norm_tokens(user_prompt)
    raw_parts = re.split(r"[,;\n|]+", cleaned)

    result: list[str] = []
    seen_lower: set[str] = set()
    used_tokens = 0

    for part in raw_parts:
        candidate = BULLET_PREFIX_RE.sub("", part).strip().strip("*_`\"'.").strip()
        if not candidate:
            continue

        # Strip inline explanatory parentheticals if long
        candidate = re.sub(r"\s*\([^)]{20,}\)", "", candidate).strip()
        lower = candidate.lower()

        if lower in {"none", "n/a", "null", "etc", "and more"}:
            continue
        if any(banned in lower for banned in PERSONA_BANLIST):
            continue

        words = candidate.split()
        if not words or len(words) > 4:
            continue
        if len(candidate) > 42:
            continue

        cand_tokens = _norm_tokens(candidate)
        if not cand_tokens:
            continue
        # Drop if every token in cue is already present verbatim in the user's prompt
        if cand_tokens.issubset(prompt_tokens):
            continue

        norm_key = " ".join(sorted(cand_tokens))
        if lower in seen_lower or norm_key in seen_lower:
            continue

        cand_est = max(1, estimate_tokens(candidate))
        if used_tokens + cand_est > max_tokens and result:
            break

        seen_lower.add(lower)
        seen_lower.add(norm_key)
        result.append(candidate)
        used_tokens += cand_est

        if len(result) >= max_cues:
            break

    return result
