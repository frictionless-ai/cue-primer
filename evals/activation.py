"""Proxy metrics for downstream MLP feature activation (Technical + Diegetic/Character Domains).

Measures observable downstream knowledge & semantic subspace retrieval across two layers:
1. Structured technical identifiers (RFCs, CLI flags, camelCase/PascalCase/snake_case symbols, dotted/versioned tokens).
2. High-specificity domain & diegetic content activators (distinct specific nouns, trade/craft/lore terms, clinical/tactical
   vocabulary >= 5 chars outside common English conversational/function words) that were NOT already in the user's prompt.
"""

from __future__ import annotations

import re

_BACKTICK_RE = re.compile(r"`([^`\n]{2,60})`")
_TOKEN_RE = re.compile(
    r"(?<![\w/.-])("
    r"RFC\s?\d{3,5}"
    r"|PEP\s?\d{2,4}"
    r"|--?[a-zA-Z][\w-]{1,30}"
    r"|[A-Z]{2,}[A-Z0-9]*(?:-[A-Z0-9]+)*"
    r"|[a-z]+[A-Z][A-Za-z0-9]+"
    r"|[A-Z][a-z]+[A-Z][A-Za-z0-9]+"
    r"|[a-zA-Z][\w]*_[\w]+"
    r"|[a-zA-Z][\w-]*\.[a-zA-Z][\w.-]*"
    r"|[a-zA-Z]+\d+[a-zA-Z\d]*"
    r")(?![\w/-])"
)
_CONTENT_WORD_RE = re.compile(r"\b[a-zA-Z][a-zA-Z-]{4,28}\b")

_STOP = {
    "I", "A", "OK", "AI", "LLM", "LLMS", "TL", "DR", "TLDR", "FAQ", "IMO", "ETC", "NOTE", "TODO", "YES", "NO",
    "e.g", "i.e", "vs", "etc.",
}

# Common conversational / generic English words excluded from domain/diegetic activator counts
_COMMON_GENERIC = {
    "about", "above", "across", "act", "acting", "action", "actions", "actually", "added", "adding", "after", "again",
    "against", "ahead", "almost", "alone", "along", "already", "also", "although", "always", "among", "amount",
    "another", "answer", "answers", "anyone", "anything", "anywhere", "appear", "appears", "around", "asked", "asking",
    "avoid", "away", "back", "based", "basic", "because", "become", "becomes", "before", "begin", "begins", "behind",
    "being", "believe", "below", "better", "between", "beyond", "black", "both", "bring", "brings", "build", "built",
    "called", "calls", "cannot", "cases", "cause", "causes", "certain", "change", "changes", "check", "checks",
    "choice", "clear", "clearly", "close", "closer", "comes", "coming", "common", "complete", "completely", "consider",
    "could", "course", "create", "created", "current", "currently", "decide", "decided", "different", "direct",
    "directly", "does", "doesn", "doing", "done", "down", "during", "early", "easily", "either", "else", "empty",
    "ended", "enough", "entire", "especially", "even", "every", "everyone", "everything", "exact", "exactly",
    "example", "examples", "extra", "facing", "facts", "false", "feels", "feeling", "field", "final", "finally",
    "finds", "first", "focus", "follow", "following", "force", "found", "frame", "front", "fully", "further",
    "general", "getting", "given", "gives", "giving", "going", "great", "group", "hands", "happen", "happens",
    "having", "heads", "heard", "heavy", "helps", "hence", "here", "herself", "higher", "himself", "holds", "hours",
    "house", "however", "human", "ideas", "ignore", "image", "important", "include", "includes", "including", "inside",
    "instead", "issue", "issues", "items", "itself", "keeps", "keeping", "known", "knows", "large", "larger", "later",
    "least", "leave", "leaves", "leaving", "level", "levels", "light", "likely", "limit", "limits", "lines", "little",
    "local", "longer", "looks", "looking", "looked", "lower", "makes", "making", "matter", "maybe", "means", "meant",
    "might", "minor", "minutes", "model", "models", "moment", "money", "month", "months", "mostly", "moved", "moves",
    "moving", "needs", "needed", "never", "night", "normal", "notes", "nothing", "notice", "number", "numbers",
    "often", "older", "order", "other", "others", "outside", "overall", "owner", "parts", "party", "passed", "people",
    "perhaps", "person", "place", "places", "plain", "plans", "player", "please", "point", "points", "possible",
    "power", "present", "pretty", "price", "prior", "problem", "problems", "process", "provide", "provides", "public",
    "put", "puts", "question", "questions", "quick", "quickly", "quiet", "quietly", "quite", "rather", "reach",
    "reached", "ready", "really", "reason", "reasons", "recent", "recently", "remain", "remains", "remember", "reply",
    "response", "result", "results", "return", "returns", "right", "rooms", "round", "rules", "running", "saying",
    "scene", "second", "section", "seems", "seemed", "sense", "setup", "several", "shall", "share", "short", "should",
    "shouldn", "shows", "shown", "sides", "simple", "simply", "since", "single", "slightly", "small", "smaller",
    "solid", "someone", "something", "sometimes", "sound", "sounds", "space", "speak", "speaks", "speaking", "special",
    "specific", "stand", "stands", "standing", "start", "started", "starting", "starts", "state", "states", "stays",
    "steps", "still", "stood", "stops", "story", "straight", "strong", "stuff", "style", "system", "table", "taken",
    "takes", "taking", "talks", "talking", "tells", "telling", "terms", "thank", "thanks", "their", "theirs", "there",
    "therefore", "these", "thing", "things", "think", "thinking", "third", "those", "though", "thought", "thoughts",
    "three", "through", "times", "today", "together", "total", "toward", "towards", "tried", "tries", "truly",
    "truth", "trying", "turns", "turned", "under", "understand", "unless", "until", "upper", "using", "usual",
    "usually", "valid", "value", "values", "various", "version", "voice", "waits", "waiting", "walks", "walked",
    "wants", "wanted", "watch", "watching", "water", "where", "whether", "which", "while", "white", "whole", "whose",
    "within", "without", "woman", "women", "words", "works", "worked", "working", "world", "would", "wouldn", "write",
    "writes", "writing", "written", "wrong", "years", "young",
}


def technical_terms(text: str) -> set[str]:
    """Extract distinct domain, technical, and diegetic content activators."""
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
    for m in _CONTENT_WORD_RE.finditer(text or ""):
        w = m.group(0).lower().strip("-")
        if len(w) >= 5 and w not in _COMMON_GENERIC and not w.endswith("ingly"):
            terms.add(w)
    return terms


def novel_term_count(response: str, prompt: str) -> int:
    """Distinct domain, technical, and diegetic lexical activators in the response NOT present in the user's prompt."""
    return len(technical_terms(response) - technical_terms(prompt))


def brief_uptake(response: str, brief_terms: list[str]) -> float:
    """Fraction of the primer's subspace activator cues whose stem/head words appear in the response."""
    if not brief_terms:
        return 0.0
    low = (response or "").lower()
    hits = 0
    for term in brief_terms:
        words = [w for w in re.split(r"[^a-z0-9_.+-]+", term.lower()) if len(w) >= 3]
        if words and sum(1 for w in words if w[:5] in low or w in low) >= max(1, (len(words) + 1) // 2):
            hits += 1
    return hits / len(brief_terms)
