"""Proxy metrics for downstream feature activation.

We cannot observe a closed model's MLP neurons, so we measure their observable footprint: how many distinct,
specific technical terms (standards, flags, APIs, config keys, acronyms, versioned names) a response uses that
were NOT already in the user's prompt. More distinct grounded domain terms = more domain knowledge retrieved.
"Uptake" measures how many of the brief's standards/mechanisms terms the answer actually used.
"""

from __future__ import annotations

import re

_BACKTICK_RE = re.compile(r"`([^`\n]{2,60})`")
_TOKEN_RE = re.compile(
    r"(?<![\w/.-])("
    r"RFC\s?\d{3,5}"                      # RFC 7208
    r"|PEP\s?\d{2,4}"                     # PEP 723
    r"|--?[a-zA-Z][\w-]{1,30}"            # --index-url, -ngl
    r"|[A-Z]{2,}[A-Z0-9]*(?:-[A-Z0-9]+)*" # SNI, DMARC, TLS-ALPN-01
    r"|[a-z]+[A-Z][A-Za-z0-9]+"           # camelCase / CamelCase-ish (passHostHeader)
    r"|[A-Z][a-z]+[A-Z][A-Za-z0-9]+"      # PascalCase (QDockWidget)
    r"|[a-zA-Z][\w]*_[\w]+"               # snake_case keys (bootstrap_expect)
    r"|[a-zA-Z][\w-]*\.[a-zA-Z][\w.-]*"   # dotted names (llama.cpp, files.pythonhosted.org)
    r"|[a-zA-Z]+\d+[a-zA-Z\d]*"           # versioned names (Argon2id, gfx803, nftables? no)
    r")(?![\w/-])"
)
_STOP = {
    "I", "A", "OK", "AI", "LLM", "LLMS", "TL", "DR", "TLDR", "FAQ", "IMO", "ETC", "NOTE", "TODO", "YES", "NO",
    "e.g", "i.e", "vs", "etc.",
}


def technical_terms(text: str) -> set[str]:
    terms: set[str] = set()
    for m in _BACKTICK_RE.finditer(text or ""):
        t = m.group(1).strip()
        if 2 <= len(t) <= 60:
            terms.add(t.lower())
    for m in _TOKEN_RE.finditer(text or ""):
        t = m.group(1).strip().rstrip(".")
        if t in _STOP or t.lower() in _STOP or len(t) < 2:
            continue
        terms.add(t.lower())
    return terms


def novel_term_count(response: str, prompt: str) -> int:
    """Distinct technical terms in the response that the user's prompt did not already contain."""
    return len(technical_terms(response) - technical_terms(prompt))


def brief_uptake(response: str, brief_terms: list[str]) -> float:
    """Fraction of the brief's standards/mechanisms terms whose head words appear in the response."""
    if not brief_terms:
        return 0.0
    low = (response or "").lower()
    hits = 0
    for term in brief_terms:
        words = [w for w in re.split(r"[^a-z0-9_.+-]+", term.lower()) if len(w) >= 3]
        if words and sum(1 for w in words if w in low) >= max(1, (len(words) + 1) // 2):
            hits += 1
    return hits / len(brief_terms)
