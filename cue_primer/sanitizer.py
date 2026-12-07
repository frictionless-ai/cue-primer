"""Stage 4: parse, sanitize, de-duplicate and budget the compiled Expert Brief (or a custom primer)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .prompt_template import SECTION_KEYS

THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
CODE_FENCE_RE = re.compile(r"^```[a-zA-Z0-9_-]*\s*$", re.MULTILINE)
LEADING_LABEL_RE = re.compile(
    r"^(?:here\s+(?:is|are)\s+[^:\n]*:|compiled\s+primer:|operational\s+primer:|expert\s+brief:|primer:|domain\s+cues?:|cues?:|tags?:|keywords?:|output:)\s*",
    re.IGNORECASE,
)
BULLET_PREFIX_RE = re.compile(r"^\s*(?:[-*•]+|\d+[.)])\s*")
NON_WORD_RE = re.compile(r"[^a-z0-9]+")

SECTION_HEADER_RE = re.compile(
    r"(?m)^\s*(?:\*\*)?(" + "|".join(SECTION_KEYS) + r")(?:\*\*)?\s*:\s*(.*)$"
)

# Lines that indicate the compiler started answering the request instead of briefing it.
ANSWER_LEAK_RE = re.compile(
    r"(?i)^\s*(?:-{3,}|#{1,6}\s|\*\*[^*]+\*\*\s*$|real answer|here(?:'s| is) (?:the|my) answer|answer:|solution:|step \d+:)"
)

PERSONA_SENTENCE_RE = re.compile(
    r"\b(?:you\s+are\s+(?:a|an)\s+[^.;,\n]+|act\s+as\s+(?:a|an)\s+[^.;,\n]+|"
    r"pretend\s+to\s+be\s+[^.;,\n]+|with\s+\d+\+?\s+years\s+of\s+experience)\b",
    re.IGNORECASE,
)
PERSONA_BANNED_RE = re.compile(
    r"\b(?:"
    r"you\s+are|act\s+as|pretend(?:\s+to\s+be)?|roleplay|persona|"
    r"years\s+of\s+experience|world[- ]class|veteran|"
    r"(?:senior|principal|staff|seasoned)\s+(?:engineer|architect|developer|specialist|expert|consultant)|"
    r"domain\s+expert|as\s+an?\s+(?:ai|expert|specialist)|"
    r"best\s+practices|high[- ]quality|production[- ]grade|"
    r"ensure\s+that|make\s+sure|be\s+thorough|carefully|remember\s+to|"
    r"step[- ]by[- ]step|rigorous|synergistic"
    r")\b",
    re.IGNORECASE,
)
SOLE_ROLE_NOUN_RE = re.compile(r"^(?:expert|specialist|senior|principal|veteran)s?$", re.IGNORECASE)

# Per-section caps (max bullets). SITUATION and DELIVERABLES are never trimmed below these.
SECTION_CAPS = {
    "DISCIPLINES": 6,
    "SITUATION": 8,
    "EXPERT_METHOD": 4,
    "INVARIANTS": 4,
    "FAILURE_CONDITIONS": 4,
    "DELIVERABLES": 4,
    "VERIFICATION": 2,
    "UNCERTAINTY": 2,
}
# Order in which bullets are dropped when over budget (last bullet of the first section with >min left).
TRIM_ORDER = (
    ("UNCERTAINTY", 1),
    ("VERIFICATION", 2),
    ("FAILURE_CONDITIONS", 3),
    ("INVARIANTS", 3),
    ("EXPERT_METHOD", 3),
    ("DISCIPLINES", 3),
    ("VERIFICATION", 1),
    ("FAILURE_CONDITIONS", 2),
    ("INVARIANTS", 2),
)
MAX_BULLET_WORDS = 70


@dataclass
class OperationalSpec:
    mode: str = "default"  # "default" | "custom"
    custom_instructions: str = ""
    custom_body: str = ""
    sections: dict[str, list[str]] = field(default_factory=dict)
    primitives: list[str] = field(default_factory=list)
    density_score: float = 0.0
    leak_lines_removed: int = 0

    def is_empty(self) -> bool:
        if self.mode == "custom":
            return not bool(self.custom_body.strip())
        filled = sum(1 for k in SECTION_KEYS if self.sections.get(k))
        return filled < 3 and len(self.primitives) < 3

    def to_dict(self) -> dict:
        return {
            "mode": self.mode,
            "custom_instructions": self.custom_instructions,
            "custom_body": self.custom_body,
            "sections": self.sections,
            "primitives": self.primitives,
            "density_score": round(self.density_score, 3),
            "leak_lines_removed": self.leak_lines_removed,
        }

    @classmethod
    def from_dict(cls, data: dict) -> OperationalSpec:
        return cls(
            mode=str(data.get("mode", "default")),
            custom_instructions=str(data.get("custom_instructions", "")),
            custom_body=str(data.get("custom_body", "")),
            sections={str(k): [str(x) for x in v] for k, v in (data.get("sections") or {}).items()},
            primitives=[str(x) for x in data.get("primitives", [])],
            density_score=float(data.get("density_score", 0.0)),
            leak_lines_removed=int(data.get("leak_lines_removed", 0)),
        )


def estimate_tokens(text: str) -> int:
    """Conservative token estimate without external tokenizers."""
    words = len(text.split())
    return int(words * 1.35 + 0.5) if words else 0


def _norm_tokens(text: str) -> set[str]:
    return {t for t in NON_WORD_RE.split(text.lower()) if len(t) >= 2}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _strip_persona_phrases(text: str) -> str:
    cleaned = PERSONA_SENTENCE_RE.sub("", text)
    return re.sub(r"\s{2,}", " ", cleaned).strip(" ,;:-")


def _clean_raw(raw_text: str) -> str:
    cleaned = THINK_BLOCK_RE.sub("", raw_text or "").strip()
    cleaned = CODE_FENCE_RE.sub("", cleaned).strip()
    cleaned = re.sub(r"^<operational_primer[^>]*>\s*|\s*</operational_primer>\s*$", "", cleaned, flags=re.IGNORECASE)
    return LEADING_LABEL_RE.sub("", cleaned).strip()


def sanitize_cues(
    raw_text: str,
    user_prompt: str,
    max_cues: int = 22,
    max_tokens: int = 170,
) -> list[str]:
    """Clean a comma/semicolon list into concise, persona-free, de-duplicated technical terms."""
    cleaned = _clean_raw(raw_text)
    if not cleaned or re.fullmatch(r"none\.?|n/a\.?|null\.?|skip\.?", cleaned, re.IGNORECASE):
        return []

    prompt_lower = user_prompt.lower()
    result: list[str] = []
    seen: set[str] = set()
    used = 0
    # Split on commas/semicolons/newlines that are not inside parentheses.
    parts = re.split(r"[;\n|]+|,(?![^()]*\))", cleaned)
    for part in parts:
        cand = BULLET_PREFIX_RE.sub("", part).strip().strip("*_`\"'.").strip()
        if not cand:
            continue
        lower = cand.lower()
        if lower in {"none", "n/a", "null", "etc", "and more"}:
            continue
        if SOLE_ROLE_NOUN_RE.fullmatch(lower) or PERSONA_BANNED_RE.search(lower):
            continue
        if len(cand.split()) > 10 or len(cand) > 90:
            continue
        toks = _norm_tokens(cand)
        if not toks:
            continue
        if len(toks) <= 2 and lower in prompt_lower:
            continue  # already in the prompt; adds no new key
        key = " ".join(sorted(toks))
        if lower in seen or key in seen:
            continue
        est = max(1, estimate_tokens(cand))
        if used + est > max_tokens and result:
            break
        seen.update({lower, key})
        result.append(cand)
        used += est
        if len(result) >= max_cues:
            break
    return result


def _clean_bullet(text: str) -> str:
    b = BULLET_PREFIX_RE.sub("", _strip_persona_phrases(text)).strip()
    b = b.strip("*_ ").rstrip()
    words = b.split()
    if len(words) > MAX_BULLET_WORDS:
        # Cut at the last sentence/clause boundary inside the limit rather than mid-phrase.
        head = " ".join(words[:MAX_BULLET_WORDS])
        cut = max(head.rfind(". "), head.rfind("; "), head.rfind(", "))
        b = head[: cut + 1].rstrip(",; ") if cut > len(head) // 2 else head
    return b


def _compute_density_from_text(blob: str) -> float:
    words = [w for w in NON_WORD_RE.split(blob.lower()) if len(w) >= 3]
    return len(set(words)) / len(words) if words else 0.0


def serialize_brief(spec: OperationalSpec) -> str:
    """Render the brief body handed to the answering model."""
    if spec.mode == "custom":
        return spec.custom_body.strip()
    s = spec.sections
    out: list[str] = []
    if s.get("DISCIPLINES"):
        out.append("Disciplines: " + "; ".join(s["DISCIPLINES"]))
    if s.get("SITUATION"):
        out.append("Situation (as stated by the user):")
        out.extend(f"- {b}" for b in s["SITUATION"])
    if spec.primitives:
        out.append("Standards & mechanisms: " + ", ".join(spec.primitives))
    if s.get("EXPERT_METHOD"):
        out.append("Expert method:")
        out.extend(f"{i}. {b}" for i, b in enumerate(s["EXPERT_METHOD"], 1))
    for key, label in (
        ("INVARIANTS", "Invariants"),
        ("FAILURE_CONDITIONS", "Failure conditions to avoid"),
        ("DELIVERABLES", "Deliverables"),
        ("VERIFICATION", "Verification"),
        ("UNCERTAINTY", "Uncertainty"),
    ):
        if s.get(key):
            out.append(f"{label}:")
            out.extend(f"- {b}" for b in s[key])
    return "\n".join(out)


# Backward-compatible alias used elsewhere.
_serialize_spec_lines = serialize_brief


def parse_and_sanitize_custom_spec(
    raw_text: str,
    user_prompt: str,
    custom_instructions: str,
    max_cues: int = 18,
    token_budget: int = 560,
) -> OperationalSpec:
    """Sanitize a custom-instructed primer, preserving the user's chosen structure."""
    cleaned = _clean_raw(raw_text)
    spec = OperationalSpec(mode="custom", custom_instructions=custom_instructions.strip())
    if not cleaned:
        return spec
    max_words = max(90, int(token_budget / 1.35))
    lines = cleaned.splitlines()
    kept: list[str] = []
    running = 0
    for ln in lines:
        lw = len(ln.split())
        if running + lw > max_words and kept:
            break
        kept.append(ln)
        running += lw
    spec.custom_body = "\n".join(kept).strip()
    terms = re.findall(r"`([^`]{2,60})`", spec.custom_body)
    spec.primitives = sanitize_cues(", ".join(terms) if terms else spec.custom_body, user_prompt, max_cues=max_cues, max_tokens=130)
    spec.density_score = _compute_density_from_text(spec.custom_body)
    return spec


def parse_and_sanitize_spec(
    raw_text: str,
    user_prompt: str,
    archetype: str = "general_technical",
    max_cues: int = 22,
    token_budget: int = 620,
    custom_instructions: str | None = None,
) -> OperationalSpec:
    """Parse the 9-section Expert Brief (or delegate to the custom parser)."""
    if custom_instructions and custom_instructions.strip():
        return parse_and_sanitize_custom_spec(
            raw_text, user_prompt, custom_instructions, max_cues=max_cues, token_budget=max(token_budget, 560)
        )

    cleaned = _clean_raw(raw_text)
    if not cleaned or re.fullmatch(r"none\.?|n/a\.?|null\.?|skip\.?", cleaned, re.IGNORECASE):
        return OperationalSpec()

    matches = list(SECTION_HEADER_RE.finditer(cleaned))
    if not matches:
        prims = sanitize_cues(cleaned, user_prompt, max_cues=max_cues)
        return OperationalSpec(primitives=prims, density_score=_compute_density_from_text(" ".join(prims)))

    raw_sections: dict[str, list[str]] = {}
    leaks = 0
    for idx, m in enumerate(matches):
        key = m.group(1).upper()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(cleaned)
        body_lines = [m.group(2)] + cleaned[m.end():end].splitlines()
        bullets: list[str] = []
        stop = False
        for ln in body_lines:
            if not ln.strip():
                continue
            if ANSWER_LEAK_RE.search(ln):
                leaks += 1
                stop = True  # everything after a leak marker is the compiler answering; discard
                continue
            if stop:
                leaks += 1
                continue
            bullets.append(ln)
        raw_sections.setdefault(key, []).extend(bullets)

    spec = OperationalSpec(leak_lines_removed=leaks)
    seen: list[set[str]] = []

    std_raw = ", ".join(raw_sections.get("STANDARDS_AND_MECHANISMS", []))
    spec.primitives = sanitize_cues(std_raw, user_prompt, max_cues=max_cues, max_tokens=180)

    for key in SECTION_KEYS:
        if key == "STANDARDS_AND_MECHANISMS":
            continue
        items: list[str] = []
        for ln in raw_sections.get(key, []):
            b = _clean_bullet(ln)
            if len(b.split()) < 2 and key != "DISCIPLINES":
                continue
            if not b:
                continue
            if key == "DISCIPLINES" and PERSONA_BANNED_RE.search(b):
                continue
            toks = _norm_tokens(b)
            # SITUATION / DELIVERABLES restate the prompt by design, so only dedup them within themselves.
            pool = seen if key not in {"SITUATION", "DELIVERABLES"} else []
            if any(_jaccard(toks, p) >= 0.65 for p in pool + [_norm_tokens(x) for x in items]):
                continue
            items.append(b)
            if len(items) >= SECTION_CAPS.get(key, 5):
                break
        if key not in {"SITUATION", "DELIVERABLES"}:
            seen.extend(_norm_tokens(x) for x in items)
        if items:
            spec.sections[key] = items

    # Budget: drop whole bullets (never truncate mid-sentence); SITUATION and DELIVERABLES are protected.
    guard = 0
    while estimate_tokens(serialize_brief(spec)) > token_budget and guard < 60:
        guard += 1
        dropped = False
        for key, floor in TRIM_ORDER:
            if len(spec.sections.get(key, [])) > floor:
                spec.sections[key].pop()
                dropped = True
                break
        if not dropped:
            if len(spec.primitives) > 12:
                spec.primitives.pop()
            else:
                break

    spec.density_score = _compute_density_from_text(serialize_brief(spec))
    return spec
