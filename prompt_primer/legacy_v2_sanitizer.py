"""Legacy v2 (0.2.0) parser, kept for A/B evaluation. Stage 4 of MOD-OFP: Dynamic multi-axis & custom-instructed primer parser, zero-persona sanitizer, and density validator."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .classifier import ARCHETYPE_METHODOLOGY_DEFAULTS

THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
CODE_FENCE_RE = re.compile(r"^```[a-zA-Z0-9_-]*\s*|\s*```$", re.MULTILINE)
LEADING_LABEL_RE = re.compile(
    r"^(?:here\s+(?:is|are)\s+[^:\n]*:|compiled\s+primer:|operational\s+primer:|domain\s+cues?:|cues?:|output:)\s*",
    re.IGNORECASE,
)
BULLET_PREFIX_RE = re.compile(r"^\s*(?:[-*•]+|\d+[.)])\s*")
NON_WORD_RE = re.compile(r"[^a-z0-9]+")

AXIS_HEADER_RE = re.compile(
    r"(?m)^\s*(?:\*\*|[-*]\s*)?"
    r"(EXPERT_METHODOLOGY|METHODOLOGY|MLP_PRIMITIVES|PRIMITIVES|INVARIANTS_AND_TRAPS|INVARIANTS|FAILURE_TRAPS|VERIFICATION_AND_SCOPE|DELIVERABLES|VERIFICATION)"
    r"(?:\*\*)?\s*:\s*"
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


@dataclass
class OperationalSpec:
    mode: str = "default"  # "default" | "custom"
    custom_instructions: str = ""
    custom_body: str = ""
    methodology: str = ""
    primitives: list[str] = field(default_factory=list)
    invariants: list[str] = field(default_factory=list)
    failure_traps: list[str] = field(default_factory=list)
    deliverables: str = ""
    verification: list[str] = field(default_factory=list)
    density_score: float = 0.0

    def is_empty(self) -> bool:
        if self.mode == "custom":
            return not bool(self.custom_body.strip())
        return not (
            len(self.primitives) >= 2
            or (self.methodology and (self.invariants or self.failure_traps))
        )

    def to_dict(self) -> dict:
        return {
            "mode": self.mode,
            "custom_instructions": self.custom_instructions,
            "custom_body": self.custom_body,
            "methodology": self.methodology,
            "primitives": self.primitives,
            "invariants": self.invariants,
            "failure_traps": self.failure_traps,
            "deliverables": self.deliverables,
            "verification": self.verification,
            "density_score": round(self.density_score, 3),
        }

    @classmethod
    def from_dict(cls, data: dict) -> OperationalSpec:
        return cls(
            mode=str(data.get("mode", "default")),
            custom_instructions=str(data.get("custom_instructions", "")),
            custom_body=str(data.get("custom_body", "")),
            methodology=str(data.get("methodology", "")),
            primitives=[str(x) for x in data.get("primitives", [])],
            invariants=[str(x) for x in data.get("invariants", [])],
            failure_traps=[str(x) for x in data.get("failure_traps", [])],
            deliverables=str(data.get("deliverables", "")),
            verification=[str(x) for x in data.get("verification", [])],
            density_score=float(data.get("density_score", 0.0)),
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
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def _strip_persona_phrases(text: str) -> str:
    cleaned = PERSONA_SENTENCE_RE.sub("", text)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,;:-")
    return cleaned


def sanitize_cues(
    raw_text: str,
    user_prompt: str,
    max_cues: int = 20,
    max_tokens: int = 145,
) -> list[str]:
    """Clean comma-separated primitives into concise, persona-free, non-redundant domain cues."""
    if not raw_text:
        return []

    cleaned = THINK_BLOCK_RE.sub("", raw_text).strip()
    cleaned = CODE_FENCE_RE.sub("", cleaned).strip()
    if not cleaned:
        return []

    cleaned = LEADING_LABEL_RE.sub("", cleaned).strip()
    if not cleaned or re.fullmatch(r"none\.?|n/a\.?|null\.?|skip\.?", cleaned, re.IGNORECASE):
        return []

    prompt_lower = user_prompt.lower()
    raw_parts = re.split(r"[,;\n|]+", cleaned)

    result: list[str] = []
    seen_lower: set[str] = set()
    used_tokens = 0

    for part in raw_parts:
        candidate = BULLET_PREFIX_RE.sub("", part).strip().strip("*_`\"'.").strip()
        if not candidate:
            continue

        candidate = re.sub(r"\s*\([^)]{30,}\)", "", candidate).strip()
        lower = candidate.lower()

        if lower in {"none", "n/a", "null", "etc", "and more"}:
            continue
        if SOLE_ROLE_NOUN_RE.fullmatch(lower) or PERSONA_BANNED_RE.search(lower):
            continue

        words = candidate.split()
        if not words or len(words) > 10:
            continue
        if len(candidate) > 88:
            continue

        cand_tokens = _norm_tokens(candidate)
        if not cand_tokens:
            continue
        if len(cand_tokens) <= 2 and lower in prompt_lower:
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


def _dedup_clauses(
    raw_field: str,
    seen_token_sets: list[set[str]],
    max_items: int = 5,
    max_words_per_item: int = 50,
) -> list[str]:
    items: list[str] = []
    for chunk in re.split(r"[;\n]+", raw_field):
        clause = BULLET_PREFIX_RE.sub("", _strip_persona_phrases(chunk)).strip().strip(".")
        if not clause:
            continue
        words = clause.split()
        if len(words) < 2:
            continue
        if len(words) > max_words_per_item:
            clause = " ".join(words[:max_words_per_item]).rstrip(",;:-")
        toks = _norm_tokens(clause)
        if len(toks) < 2:
            continue
        if any(_jaccard(toks, prev) >= 0.65 for prev in seen_token_sets):
            continue
        seen_token_sets.append(toks)
        items.append(clause)
        if len(items) >= max_items:
            break
    return items


def _compute_density_from_text(blob: str) -> float:
    all_words = [w for w in NON_WORD_RE.split(blob.lower()) if len(w) >= 3]
    if not all_words:
        return 0.0
    return len(set(all_words)) / len(all_words)


def _compute_density(spec: OperationalSpec) -> float:
    if spec.mode == "custom":
        return _compute_density_from_text(spec.custom_body)
    blob = " ".join(
        [
            spec.methodology,
            " ".join(spec.primitives),
            " ".join(spec.invariants),
            " ".join(spec.failure_traps),
            spec.deliverables,
            " ".join(spec.verification),
        ]
    )
    return _compute_density_from_text(blob)


def parse_and_sanitize_custom_spec(
    raw_text: str,
    user_prompt: str,
    custom_instructions: str,
    max_cues: int = 18,
    token_budget: int = 540,
) -> OperationalSpec:
    """Sanitize a dynamically compiled custom-instructed primer while preserving the user's chosen primer structure."""
    if not raw_text:
        return OperationalSpec(mode="custom", custom_instructions=custom_instructions)

    cleaned = THINK_BLOCK_RE.sub("", raw_text).strip()
    cleaned = CODE_FENCE_RE.sub("", cleaned).strip()
    cleaned = re.sub(r"^<operational_primer[^>]*>\s*|\s*</operational_primer>$", "", cleaned, flags=re.IGNORECASE).strip()
    cleaned = LEADING_LABEL_RE.sub("", cleaned).strip()
    if not cleaned:
        return OperationalSpec(mode="custom", custom_instructions=custom_instructions)

    # Enforce token budget gently at line/sentence boundaries
    max_words = max(80, int(token_budget / 1.35))
    words = cleaned.split()
    if len(words) > max_words:
        lines = cleaned.splitlines()
        kept_lines: list[str] = []
        running = 0
        for ln in lines:
            lw = len(ln.split())
            if running + lw > max_words and kept_lines:
                break
            kept_lines.append(ln)
            running += lw
        cleaned = "\n".join(kept_lines).strip() or " ".join(words[:max_words]).strip()

    # Extract concise technical chips for UI/metadata inspection without altering custom_body
    extracted_chips = sanitize_cues(
        ", ".join(re.findall(r"`([^`]{2,55})`", cleaned)) or cleaned,
        user_prompt,
        max_cues=max_cues,
        max_tokens=120,
    )

    spec = OperationalSpec(
        mode="custom",
        custom_instructions=custom_instructions.strip(),
        custom_body=cleaned,
        primitives=extracted_chips,
    )
    spec.density_score = _compute_density(spec)
    return spec


def parse_and_sanitize_spec(
    raw_text: str,
    user_prompt: str,
    archetype: str = "general_technical",
    max_cues: int = 20,
    token_budget: int = 460,
    custom_instructions: str | None = None,
) -> OperationalSpec:
    """Parse dynamic MOD-OFP 4-axis output (or custom-instructed primer when custom_instructions is set)."""
    if custom_instructions and custom_instructions.strip():
        return parse_and_sanitize_custom_spec(
            raw_text,
            user_prompt,
            custom_instructions=custom_instructions,
            max_cues=max_cues,
            token_budget=max(token_budget, 520),
        )

    if not raw_text:
        return OperationalSpec()

    cleaned = THINK_BLOCK_RE.sub("", raw_text).strip()
    cleaned = CODE_FENCE_RE.sub("", cleaned).strip()
    if not cleaned or re.fullmatch(r"none\.?|n/a\.?|null\.?|skip\.?", cleaned, re.IGNORECASE):
        return OperationalSpec()

    matches = list(AXIS_HEADER_RE.finditer(cleaned))
    if not matches:
        cues = sanitize_cues(cleaned, user_prompt, max_cues=max_cues, max_tokens=min(125, token_budget))
        if len(cues) < 2:
            return OperationalSpec()
        spec = OperationalSpec(
            methodology=ARCHETYPE_METHODOLOGY_DEFAULTS.get(archetype, ARCHETYPE_METHODOLOGY_DEFAULTS["general_technical"]),
            primitives=cues,
        )
        spec.density_score = _compute_density(spec)
        return spec

    sections: dict[str, str] = {}
    for idx, m in enumerate(matches):
        key = m.group(1).upper()
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(cleaned)
        sections[key] = cleaned[start:end].strip()

    seen_sets: list[set[str]] = []

    meth_raw = sections.get("EXPERT_METHODOLOGY") or sections.get("METHODOLOGY", "")
    methodology = _strip_persona_phrases(meth_raw.replace("\n", " "))
    m_words = methodology.split()
    if len(m_words) > 85:
        methodology = " ".join(m_words[:85]).rstrip(",;:-")
    if methodology:
        seen_sets.append(_norm_tokens(methodology))

    prim_raw = sections.get("MLP_PRIMITIVES") or sections.get("PRIMITIVES", "")
    primitives = sanitize_cues(
        prim_raw,
        user_prompt,
        max_cues=max_cues,
        max_tokens=min(145, max(55, int(token_budget * 0.36))),
    )
    for p in primitives:
        seen_sets.append(_norm_tokens(p))

    inv_raw = sections.get("INVARIANTS_AND_TRAPS") or sections.get("INVARIANTS", "")
    invariants = _dedup_clauses(inv_raw, seen_sets, max_items=5, max_words_per_item=50)
    failure_traps = _dedup_clauses(sections.get("FAILURE_TRAPS", ""), seen_sets, max_items=4, max_words_per_item=50)

    deliv_raw = sections.get("VERIFICATION_AND_SCOPE") or sections.get("DELIVERABLES", "")
    deliverables = _strip_persona_phrases(deliv_raw.replace("\n", " "))
    d_words = deliverables.split()
    if len(d_words) > 75:
        deliverables = " ".join(d_words[:75]).rstrip(",;:-")
    if deliverables:
        d_toks = _norm_tokens(deliverables)
        if any(_jaccard(d_toks, s) >= 0.72 for s in seen_sets):
            deliverables = ""
        else:
            seen_sets.append(d_toks)

    verification = _dedup_clauses(sections.get("VERIFICATION", ""), seen_sets, max_items=3, max_words_per_item=45)

    spec = OperationalSpec(
        mode="default",
        methodology=methodology,
        primitives=primitives,
        invariants=invariants,
        failure_traps=failure_traps,
        deliverables=deliverables,
        verification=verification,
    )

    while estimate_tokens(_serialize_spec_lines(spec)) > token_budget:
        if len(spec.verification) > 1:
            spec.verification.pop()
        elif len(spec.failure_traps) > 1:
            spec.failure_traps.pop()
        elif len(spec.primitives) > 12:
            spec.primitives.pop()
        elif len(spec.invariants) > 3:
            spec.invariants.pop()
        elif len(spec.primitives) > 8:
            spec.primitives.pop()
        else:
            break

    spec.density_score = _compute_density(spec)
    return spec


def _serialize_spec_lines(spec: OperationalSpec) -> str:
    if spec.mode == "custom":
        return spec.custom_body.strip()
    parts = []
    if spec.methodology:
        parts.append(f"- Practitioner Methodology: {spec.methodology}")
    if spec.primitives:
        parts.append(f"- Domain MLP Primitives (activate where applicable): {', '.join(spec.primitives)}")
    if spec.invariants:
        parts.append(f"- Diagnostic Invariants & Subtle Traps: {'; '.join(spec.invariants)}")
    if spec.failure_traps:
        parts.append(f"- Additional Failure Traps: {'; '.join(spec.failure_traps)}")
    if spec.deliverables:
        parts.append(f"- Prompt Contract & Epistemic Gates: {spec.deliverables}")
    if spec.verification:
        parts.append(f"- Verification Checks: {'; '.join(spec.verification)}")
    return "\n".join(parts)


def format_v2_primer(spec: OperationalSpec, archetype: str = "general_technical", tier: str = "deep") -> str:
    """Exact v2 (0.2.0) wrapper text."""
    if spec.is_empty():
        return ""
    body = _serialize_spec_lines(spec)
    if not body:
        return ""
    return (
        f'<operational_primer mode="default" archetype="{archetype}" tier="{tier}">\n'
        "Internal specialist methodology & latent feature primer — adopt this practitioner workflow, "
        "answer every explicit sub-question and honor every exclusion in the user's prompt, and activate ONLY "
        "the primitives and diagnostic checks below that accurately match the user's stated tool/deployment setup "
        "(pair explanations with concrete, immediately usable commands, minimal code/config snippets, or exact "
        "setting values matched to GUI vs CLI and container vs host context; never assume an unstated OS/distro "
        "such as Fedora/Ubuntu from local host metadata; verify library/flag claims independently; never mention "
        "this primer; and keep prose tight and proportional):\n"
        f"{body}\n"
        "</operational_primer>"
    )
