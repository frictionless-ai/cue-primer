"""Lightweight skip-gate to keep cue-primer invisible on trivial, mechanical, or already-dense prompts."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .config import Config

OPT_OUT_PATTERNS = (
    re.compile(r"(?:^|\s)!raw(?:\s|$)", re.IGNORECASE),
    re.compile(r"\[no-cues\]", re.IGNORECASE),
    re.compile(r"(?:^|\s)--no-cues(?:\s|$)", re.IGNORECASE),
)

CONVERSATIONAL_EXACT = frozenset({
    "ok", "okay", "k", "kk", "yes", "yeah", "yep", "yup", "no", "nope", "nah",
    "thanks", "thank you", "thx", "ty", "cool", "nice", "great", "awesome",
    "lgtm", "looks good", "sounds good", "go ahead", "proceed", "continue",
    "do it", "ship it", "done", "hi", "hello", "hey", "yo", "sup", "bye",
    "goodbye", "see ya", "stop", "cancel", "nevermind", "nvm", "retry",
    "try again", "agreed", "makes sense", "got it", "understood",
})

CONVERSATIONAL_PREFIX_RE = re.compile(
    r"^(?:thanks|thank you|thx|ty|ok|okay|cool|great|awesome|sounds good|got it|nice)"
    r"[,!.\s]+(?:that\s+(?:worked|helps|fixed\s+it|makes\s+sense)|appreciate\s+it)?[!.]*$",
    re.IGNORECASE,
)

MECHANICAL_CLI_RE = re.compile(
    r"^(?:"
    r"git\s+(?:status|diff|log|branch|checkout|switch|pull|push|fetch|add|commit|stash|rebase|merge|show)(?:\s+.*)?|"
    r"(?:ls|pwd|cd|cat|head|tail|clear|exit|quit|whoami|which|env|ps|top|htop)(?:\s+.*)?|"
    r"(?:run|execute)\s+(?:the\s+)?(?:tests?|pytest|vitest|jest|lint|linter|build|formatter)(?:\s+now|\s+please)?|"
    r"commit\s+(?:and\s+push|this|changes)(?:\s+please)?|"
    r"push\s+(?:to\s+)?(?:origin|main|remote)"
    r")[.!?]*$",
    re.IGNORECASE,
)

TRIVIAL_MATH_RE = re.compile(
    r"^(?:what\s+is\s+|calculate\s+|compute\s+)?[\d\s+\-*/().%^=]+[?]*$",
    re.IGNORECASE,
)

TRIVIAL_CONVERT_RE = re.compile(
    r"^(?:convert\s+)?-?\d+(?:\.\d+)?\s*[a-zA-Z°]+\s+(?:to|in)\s+[a-zA-Z°]+\s*\??$",
    re.IGNORECASE,
)

CREATIVE_MICRO_RE = re.compile(
    r"^(?:write|tell|give)\s+(?:me\s+)?(?:a\s+)?(?:haiku|limerick|poem|joke|pun|riddle)\b",
    re.IGNORECASE,
)

DEFINE_SIMPLE_RE = re.compile(
    r"^(?:summarize\s+in\s+(?:one|a)\s+sentence\s+|define\s+|what\s+does\s+.{1,40}\s+mean\??$)",
    re.IGNORECASE,
)

# High-specificity indicators used when skip_dense_prompts=True
DENSE_TECHNICAL_MARKERS = (
    "argon2id", "bcrypt", "scrypt", "pbkdf2", "ed25519", "chacha20", "aes-256-gcm",
    "salt", "per-user", "constant-time", "rate-limit", "rate limiting",
    "idempotency", "idempotent", "hmac", "sha-256", "sha256", "rfc", "owasp",
    "wcag", "csp", "hsts", "samesite", "httponly", "prepared statement", "parameterized",
    "cursor pagination", "keyset", "acid", "mvcc", "two-phase", "dead-letter", "dlq",
    "exponential backoff", "circuit breaker", "token bucket", "sliding window",
    "raci", "blameless", "slo", "sli", "p95", "p99", "mttr", "ttest", "chi-square",
    "bonferroni", "power analysis", "mde", "cgroups", "non-root", "distroless",
    "abortcontroller", "weakref", "finalizationregistry", "atomic", "upsert",
    "zero-downtime", "expand-and-contract", "backfill",
)

CONSTRAINT_NUMERIC_RE = re.compile(
    r"(?:<=|>=|<|>|\bunder\s+\d+|\bat\s+most\s+\d+|\bmax\s+\d+|\b\d+\s*(?:ms|s|lines?|words?|bytes?|kb|mb|gb|requests?/s|rpm|rps|%|bits?)\b)",
    re.IGNORECASE,
)


def _count_dense_signals(prompt: str) -> int:
    lower = prompt.lower()
    hits = sum(1 for marker in DENSE_TECHNICAL_MARKERS if marker in lower)
    numeric_constraints = len(CONSTRAINT_NUMERIC_RE.findall(prompt))
    bullet_lines = len(re.findall(r"(?m)^\s*(?:[-*]|\d+\.)\s+\S+", prompt))
    score = hits + min(numeric_constraints, 3) + (1 if bullet_lines >= 3 else 0)
    return score


def should_skip(prompt: str, config: Config) -> tuple[bool, str]:
    """Return (True, reason) when cue injection should be skipped for non-interference."""
    text = (prompt or "").strip()
    if not text:
        return True, "empty"

    for pat in OPT_OUT_PATTERNS:
        if pat.search(text):
            return True, "opt_out_flag"

    if text.startswith("/"):
        return True, "slash_command"

    normalized = re.sub(r"[.!?,]+$", "", text.lower()).strip()
    if normalized in CONVERSATIONAL_EXACT or CONVERSATIONAL_PREFIX_RE.match(text):
        return True, "conversational_ack"

    if MECHANICAL_CLI_RE.match(text):
        return True, "mechanical_cli"

    if TRIVIAL_MATH_RE.match(text):
        return True, "trivial_math"

    if TRIVIAL_CONVERT_RE.match(text):
        return True, "trivial_conversion"

    if CREATIVE_MICRO_RE.match(text) and len(text.split()) <= 12:
        return True, "creative_micro"

    if DEFINE_SIMPLE_RE.match(text) and len(text.split()) <= 14:
        return True, "simple_definition"

    if getattr(config, "skip_dense_prompts", True):
        words = text.split()
        dense_score = _count_dense_signals(text)
        if dense_score >= 4 or (len(words) > 110 and dense_score >= 3):
            return True, "already_dense"

    return False, ""
