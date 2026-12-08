"""Stage 4 of SPEAR (v0.4): Parse, sanitize, deduplicate, and budget the compiled primer (plus legacy/custom compat)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .precision import extract_hard_constraints, gate_subspaces, is_well_formed_cue
from .prompt_template import SPEAR_SECTION_KEYS
from .semantic_graph import expand_prompt_semantic_graph

ALL_KNOWN_KEYS = (
    *SPEAR_SECTION_KEYS,
    # Backward-compatible v3 section names for cached/test payloads
    "DISCIPLINES",
    "SITUATION",
    "STANDARDS_AND_MECHANISMS",
    "EXPERT_METHOD",
    "INVARIANTS",
    "FAILURE_CONDITIONS",
    "DELIVERABLES",
    "VERIFICATION",
    "UNCERTAINTY",
)

THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
CODE_FENCE_RE = re.compile(r"^```[a-zA-Z0-9_-]*\s*$", re.MULTILINE)
LEADING_LABEL_RE = re.compile(
    r"^(?:here\s+(?:is|are)\s+[^:\n]*:|compiled\s+primer:|operational\s+primer:|expert\s+brief:|"
    r"primer:|domain\s+cues?:|cues?:|tags?:|keywords?:|output:)\s*",
    re.IGNORECASE,
)
BULLET_PREFIX_RE = re.compile(r"^\s*(?:[-*•]+\s+|\d+[.)]\s+)")
NON_WORD_RE = re.compile(r"[^a-z0-9]+")
SUBSPACE_LINE_RE = re.compile(r"^\s*\[([^\]]{1,48})\]\s*:\s*(.+)$")

SECTION_HEADER_RE = re.compile(
    r"(?m)^\s*(?:\*\*)?(" + "|".join(ALL_KNOWN_KEYS) + r")(?:\*\*)?\s*:\s*(.*)$"
)

ANSWER_LEAK_RE = re.compile(
    r"(?i)^\s*(?:-{3,}|real answer|here(?:'s| is) (?:the|my) answer|final answer:|solution:|step 1:)"
)

# Guard against CLI wrapper <env> leaks (e.g. "Working directory: /tmp", host kernel tags, or local home paths)
_TMP_LEAK_RE = re.compile(r"""(?i)\bworking\s+directory:?\s+[`"']?/?tmp(?![a-z0-9_-])""")
_HOST_LEAK_RE = re.compile(r"(?i)(?:\bfc4[0-9]\.x86_64\b|(?<!\w)/(?:home|Users)/[a-z0-9._-]+)")
CLI_ENV_LEAK_RE = re.compile(
    r"""(?i)(?:\bworking\s+directory:?\s+[`"']?/?tmp(?![a-z0-9_-])|\bfc4[0-9]\.x86_64\b|(?<!\w)/(?:home|Users)/[a-z0-9._-]+)"""
)


def _has_cli_env_leak(line: str, user_prompt: str) -> bool:
    prompt_low = (user_prompt or "").lower()
    if _TMP_LEAK_RE.search(line) and not re.search(r"(?<!\w)/tmp(?![a-z0-9_-])", prompt_low):
        return True
    for m in _HOST_LEAK_RE.finditer(line):
        tok = m.group(0).rstrip(".,;:)'\"`").lower()
        if not re.search(rf"(?<!\w){re.escape(tok)}(?![a-z0-9._-])", prompt_low):
            return True
    return False


# Theatrical resume-fluff stripper (strips generic "20+ years world-class expert" filler while preserving rich character/persona traits!)
PERSONA_SENTENCE_RE = re.compile(
    r"\b(?:you\s+are\s+a\s+world[- ]class\s+(?:(?:senior|principal|staff)\s+)?[^.;,\n]+|"
    r"with\s+\d+\+?\s+years\s+of\s+(?:deep\s+)?industry\s+experience)\b",
    re.IGNORECASE,
)

PERSONA_BANNED_RE = re.compile(
    r"\b(?:"
    r"years\s+of\s+industry\s+experience|world[- ]class|"
    r"(?:senior|principal|staff|seasoned)\s+(?:engineer|architect|developer|specialist|expert|consultant)|"
    r"domain\s+expert|as\s+an?\s+(?:ai|language\s+model)|"
    r"best\s+practices|high[- ]quality|production[- ]grade|"
    r"ensure\s+that|make\s+sure|be\s+thorough|carefully|remember\s+to|"
    r"synergistic"
    r")\b",
    re.IGNORECASE,
)
SOLE_ROLE_NOUN_RE = re.compile(r"^(?:expert|specialist|senior|principal|veteran)s?$", re.IGNORECASE)

SECTION_CAPS = {
    "FIRST_PRINCIPLES": 2,
    "SPECIALIST_PROFILE": 2,
    "MLP_SUBSPACES": 5,
    "CONTRASTIVE_INVARIANTS": 5,
    "VERIFICATION_PROBES": 3,
    "EPISTEMIC_BOUNDARIES": 3,
    "SCOPE_CONTRACT": 3,
    # v3 compat caps
    "DISCIPLINES": 6,
    "SITUATION": 8,
    "EXPERT_METHOD": 5,
    "INVARIANTS": 5,
    "FAILURE_CONDITIONS": 5,
    "DELIVERABLES": 5,
    "VERIFICATION": 3,
    "UNCERTAINTY": 2,
}

TRIM_ORDER = (
    ("EPISTEMIC_BOUNDARIES", 1),
    ("VERIFICATION_PROBES", 1),
    ("FIRST_PRINCIPLES", 1),
    ("CONTRASTIVE_INVARIANTS", 3),
    ("MLP_SUBSPACES", 3),
    ("CONTRASTIVE_INVARIANTS", 2),
    # v3 compat trim order
    ("UNCERTAINTY", 1),
    ("VERIFICATION", 1),
    ("FAILURE_CONDITIONS", 2),
    ("INVARIANTS", 2),
    ("EXPERT_METHOD", 2),
    ("DISCIPLINES", 2),
)
MAX_BULLET_WORDS = 82


@dataclass
class OperationalSpec:
    mode: str = "default"  # "default" | "custom"
    custom_instructions: str = ""
    custom_body: str = ""
    sections: dict[str, list[str]] = field(default_factory=dict)
    primitives: list[str] = field(default_factory=list)
    density_score: float = 0.0
    leak_lines_removed: int = 0
    precision_stats: dict = field(default_factory=dict)
    hard_constraint_lock: str = ""

    def is_empty(self) -> bool:
        if self.mode == "custom":
            return not bool(self.custom_body.strip())
        filled = sum(1 for v in self.sections.values() if v)
        return filled < 2 and len(self.primitives) < 3

    def to_dict(self) -> dict:
        out = {
            "mode": self.mode,
            "custom_instructions": self.custom_instructions,
            "custom_body": self.custom_body,
            "sections": self.sections,
            "primitives": self.primitives,
            "density_score": round(self.density_score, 3),
            "leak_lines_removed": self.leak_lines_removed,
        }
        if self.precision_stats:
            out["precision_stats"] = self.precision_stats
        if self.hard_constraint_lock:
            out["hard_constraint_lock"] = self.hard_constraint_lock
        return out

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
            precision_stats=dict(data.get("precision_stats") or {}),
            hard_constraint_lock=str(data.get("hard_constraint_lock", "")),
        )


def estimate_tokens(text: str) -> int:
    words = len(text.split())
    return int(words * 1.35 + 0.5) if words else 0


def _norm_tokens(text: str) -> set[str]:
    return {t for t in NON_WORD_RE.split(text.lower()) if len(t) >= 2}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _strip_theatrical_phrases(text: str) -> str:
    cleaned = PERSONA_SENTENCE_RE.sub("", text)
    cleaned = re.sub(r"\b(?:world[- ]class|with\s+\d+\+?\s+years\s+of\s+experience)\b", "", cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", cleaned).strip(" ,;:")


def _clean_raw(raw_text: str) -> str:
    cleaned = THINK_BLOCK_RE.sub("", raw_text or "").strip()
    cleaned = CODE_FENCE_RE.sub("", cleaned).strip()
    cleaned = re.sub(r"^<operational_primer[^>]*>\s*|\s*</operational_primer>\s*$", "", cleaned, flags=re.IGNORECASE)
    return LEADING_LABEL_RE.sub("", cleaned).strip()


def _trigram_set(text: str) -> set[str]:
    norm = re.sub(r"\s+", " ", text.lower()).strip()
    if len(norm) < 3:
        return {norm} if norm else set()
    return {norm[i : i + 3] for i in range(len(norm) - 2)}


def _is_near_duplicate_cue(cand: str, existing: list[str], threshold: float = 0.72) -> bool:
    """Fast character-3-gram Jaccard orthogonality filter: prune redundant cues so every token hits a fresh subspace."""
    g_cand = _trigram_set(cand)
    if not g_cand:
        return False
    for prev in existing:
        g_prev = _trigram_set(prev)
        if not g_prev:
            continue
        inter = len(g_cand & g_prev)
        union = len(g_cand | g_prev)
        if union and (inter / union) >= threshold:
            return True
    return False


def sanitize_cues(
    raw_text: str,
    user_prompt: str,
    max_cues: int = 26,
    max_tokens: int = 195,
) -> list[str]:
    """Clean comma/semicolon lists into concise, persona-free, non-redundant technical activators."""
    cleaned = _clean_raw(raw_text)
    if not cleaned or re.fullmatch(r"none\.?|n/a\.?|null\.?|skip\.?", cleaned, re.IGNORECASE):
        return []

    prompt_lower = user_prompt.lower()
    result: list[str] = []
    seen: set[str] = set()
    used = 0
    parts = re.split(r"[;\n]+|,(?![^()]*\))", cleaned)
    for part in parts:
        cand = BULLET_PREFIX_RE.sub("", part).strip()
        m_sub = SUBSPACE_LINE_RE.match(cand)
        if m_sub:
            # Recurse into subspace list items
            for sub_part in re.split(r",(?![^()]*\))", m_sub.group(2)):
                parts.append(sub_part)
            continue
        # Preserve leading `.`, `_`, `*` in valid identifiers (`.svg`, `__init__`, `*.py`); strip wrapping quotes/single-span backticks/trailing periods
        cand = cand.strip().strip("\"'")
        if cand.startswith("`") and cand.endswith("`") and cand.count("`") == 2 and len(cand) >= 2:
            cand = cand[1:-1].strip()
        elif cand.count("`") % 2 == 1:
            idx = cand.rfind("`")
            cand = (cand[:idx] + cand[idx + 1 :]).strip()
        cand = cand.rstrip(".").strip()
        if not cand:
            continue
        lower = cand.lower()
        if lower in {"none", "n/a", "null", "etc", "and more"}:
            continue
        if SOLE_ROLE_NOUN_RE.fullmatch(lower) or PERSONA_BANNED_RE.search(lower):
            continue
        if len(cand.split()) > 9 or len(cand) > 84 or not is_well_formed_cue(cand):
            continue
        toks = _norm_tokens(cand)
        if not toks:
            continue
        if len(toks) <= 2 and lower in prompt_lower:
            continue
        key = " ".join(sorted(toks))
        if lower in seen or key in seen or _is_near_duplicate_cue(cand, result):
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
    b = _strip_theatrical_phrases(BULLET_PREFIX_RE.sub("", text).strip())
    if b.startswith("**") and b.endswith("**") and b.count("**") == 2 and len(b) > 4:
        b = b[2:-2].strip()
    words = b.split()
    if len(words) > MAX_BULLET_WORDS:
        head = " ".join(words[:MAX_BULLET_WORDS])
        cut = max(head.rfind(". "), head.rfind("; "), head.rfind(", "))
        b = head[: cut + 1].rstrip(",; ") if cut > len(head) // 2 else head
    if b.count("`") % 2 == 1:
        idx = b.rfind("`")
        b = b[:idx] + b[idx + 1 :]
    return b.rstrip()


def _compute_density_from_text(blob: str) -> float:
    words = [w for w in NON_WORD_RE.split(blob.lower()) if len(w) >= 3]
    return len(set(words)) / len(words) if words else 0.0


def serialize_brief(spec: OperationalSpec, is_persona: bool = False) -> str:
    """Render the SPEAR operational primer body (technical or semantic character/persona mode)."""
    if spec.mode == "custom":
        return spec.custom_body.strip()
    s = spec.sections
    out: list[str] = []

    if any(s.get(k) for k in SPEAR_SECTION_KEYS):
        if is_persona:
            if s.get("FIRST_PRINCIPLES"):
                out.append("Diegetic First Principles:")
                out.extend(f"- {b}" for b in s["FIRST_PRINCIPLES"])
            if s.get("SPECIALIST_PROFILE"):
                out.append("Character Ontology, Psychology & Diegetic Identity: " + " ".join(s["SPECIALIST_PROFILE"]))
            if s.get("MLP_SUBSPACES"):
                out.append("Semantic Character & Diegetic MLP Subspaces:")
                out.extend(f"- {b}" for b in s["MLP_SUBSPACES"])
            elif spec.primitives:
                out.append("Semantic Character & Diegetic Activators: " + ", ".join(spec.primitives))
            if s.get("CONTRASTIVE_INVARIANTS"):
                out.append("Behavioral Invariants & Anti-Cliché Guardrails:")
                out.extend(f"- {b}" for b in s["CONTRASTIVE_INVARIANTS"])
            if s.get("VERIFICATION_PROBES"):
                out.append("Pre-Flight Diegetic Checks (CoVe):")
                out.extend(f"- {b}" for b in s["VERIFICATION_PROBES"])
            if s.get("EPISTEMIC_BOUNDARIES"):
                out.append("Diegetic Knowledge Horizon & Fourth-Wall Lock:")
                out.extend(f"- {b}" for b in s["EPISTEMIC_BOUNDARIES"])
            if s.get("SCOPE_CONTRACT"):
                out.append("Scene Pacing, Format & Interaction Contract:")
                out.extend(f"- {b}" for b in s["SCOPE_CONTRACT"])
            return "\n".join(out)

        if s.get("FIRST_PRINCIPLES"):
            out.append("Step-Back First Principles:")
            out.extend(f"- {b}" for b in s["FIRST_PRINCIPLES"])
        if s.get("SPECIALIST_PROFILE"):
            out.append("Adapted Reasoning Blueprint: " + " ".join(s["SPECIALIST_PROFILE"]))
        if s.get("MLP_SUBSPACES"):
            out.append("Downstream Domain Subspaces & Activators:")
            out.extend(f"- {b}" for b in s["MLP_SUBSPACES"])
        elif spec.primitives:
            out.append("Downstream Domain Activators: " + ", ".join(spec.primitives))
        if s.get("CONTRASTIVE_INVARIANTS"):
            out.append("Governing Invariants & Contrastive Traps:")
            out.extend(f"- {b}" for b in s["CONTRASTIVE_INVARIANTS"])
        if s.get("VERIFICATION_PROBES"):
            out.append("Pre-Flight Verification Probes (CoVe):")
            out.extend(f"- {b}" for b in s["VERIFICATION_PROBES"])
        if s.get("EPISTEMIC_BOUNDARIES"):
            out.append("Epistemic Boundaries:")
            out.extend(f"- {b}" for b in s["EPISTEMIC_BOUNDARIES"])
        if s.get("SCOPE_CONTRACT"):
            out.append("Execution & Scope Contract:")
            out.extend(f"- {b}" for b in s["SCOPE_CONTRACT"])
        return "\n".join(out)

    # Backward-compatible rendering for v3 section keys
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


_serialize_spec_lines = serialize_brief


def parse_and_sanitize_custom_spec(
    raw_text: str,
    user_prompt: str,
    custom_instructions: str,
    max_cues: int = 12,
    token_budget: int = 270,
) -> OperationalSpec:
    cleaned = _clean_raw(raw_text)
    hc = extract_hard_constraints(user_prompt)
    spec = OperationalSpec(
        mode="custom",
        custom_instructions=custom_instructions.strip(),
        hard_constraint_lock=hc.format_lock_line(),
    )
    if not cleaned:
        return spec
    max_words = min(185, max(85, int(token_budget / 1.35)))
    lines = cleaned.splitlines()
    kept: list[str] = []
    running = 0
    for ln in lines:
        if _has_cli_env_leak(ln, user_prompt):
            spec.leak_lines_removed += 1
            continue
        lw = len(ln.split())
        if running + lw > max_words and kept:
            break
        kept.append(ln)
        running += lw
    spec.custom_body = "\n".join(kept).strip()
    terms = re.findall(r"`([^`]{3,56})`", spec.custom_body)
    valid_terms = [t for t in terms if is_well_formed_cue(t)]
    spec.primitives = sanitize_cues(
        ", ".join(valid_terms) if valid_terms else "",
        user_prompt,
        max_cues=min(max_cues, 12),
        max_tokens=95,
    )
    spec.density_score = _compute_density_from_text(spec.custom_body)
    return spec


def parse_and_sanitize_spec(
    raw_text: str,
    user_prompt: str,
    archetype: str = "general_technical",
    max_cues: int = 26,
    token_budget: int = 520,
    custom_instructions: str | None = None,
    topology: str = "",
    tier: str = "standard",
) -> OperationalSpec:
    """Parse SPEAR v1.0 7-block output (or v3 / custom output) with leak protection, regime caps & Jaccard dedup."""
    if custom_instructions and custom_instructions.strip():
        return parse_and_sanitize_custom_spec(
            raw_text, user_prompt, custom_instructions, max_cues=min(max_cues, 12), token_budget=min(token_budget, 280)
        )

    hc = extract_hard_constraints(user_prompt)
    lock_line = hc.format_lock_line()
    cleaned = _clean_raw(raw_text)
    if not cleaned or re.fullmatch(r"none\.?|n/a\.?|null\.?|skip\.?", cleaned, re.IGNORECASE):
        return OperationalSpec(hard_constraint_lock=lock_line)

    matches = list(SECTION_HEADER_RE.finditer(cleaned))
    if not matches:
        raw_lines = cleaned.splitlines()
        safe_lines = [ln for ln in raw_lines if not _has_cli_env_leak(ln, user_prompt)]
        prims = sanitize_cues("\n".join(safe_lines), user_prompt, max_cues=max_cues)
        return OperationalSpec(
            primitives=prims,
            density_score=_compute_density_from_text(" ".join(prims)),
            leak_lines_removed=len(raw_lines) - len(safe_lines),
            hard_constraint_lock=lock_line,
        )

    raw_sections: dict[str, list[str]] = {}
    leaks = 0
    for idx, m in enumerate(matches):
        key = m.group(1).upper()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(cleaned)
        body_lines = [m.group(2)] + cleaned[m.end() : end].splitlines()
        bullets: list[str] = []
        stop = False
        for ln in body_lines:
            if not ln.strip():
                continue
            if ANSWER_LEAK_RE.search(ln):
                leaks += 1
                stop = True
                continue
            if stop:
                leaks += 1
                continue
            if _has_cli_env_leak(ln, user_prompt):
                leaks += 1
                continue
            bullets.append(ln)
        raw_sections.setdefault(key, []).extend(bullets)

    spec = OperationalSpec(leak_lines_removed=leaks, hard_constraint_lock=lock_line)
    seen: list[set[str]] = []

    resolved_topology = topology
    if not resolved_topology:
        from .classifier import detect_topology

        resolved_topology = detect_topology(user_prompt, archetype)
    is_persona = archetype == "character_persona_simulation" or resolved_topology == "persona_character"
    kg_ctx = expand_prompt_semantic_graph(user_prompt)
    from .reasoning_modules import estimate_priming_regime

    regime = estimate_priming_regime(
        user_prompt,
        topology=resolved_topology,
        archetype=archetype,
        hc=hc,
        tier=tier,
        kg_concept_count=len(kg_ctx.ppr_concepts),
    )
    token_budget = min(token_budget, regime.token_budget)
    effective_caps = dict(SECTION_CAPS)
    effective_caps["MLP_SUBSPACES"] = min(effective_caps["MLP_SUBSPACES"], regime.subspace_cap)
    effective_caps["CONTRASTIVE_INVARIANTS"] = min(effective_caps["CONTRASTIVE_INVARIANTS"], regime.invariant_cap)
    effective_caps["VERIFICATION_PROBES"] = min(effective_caps["VERIFICATION_PROBES"], regime.probe_cap)

    if raw_sections.get("MLP_SUBSPACES"):
        parsed_subspaces: list[tuple[str, list[str]]] = []
        for ln in raw_sections["MLP_SUBSPACES"]:
            b = BULLET_PREFIX_RE.sub("", ln).strip()
            m_sub = SUBSPACE_LINE_RE.match(b)
            if m_sub:
                sub_name = m_sub.group(1).strip()
                cues = sanitize_cues(m_sub.group(2), user_prompt, max_cues=8, max_tokens=80)
                if cues:
                    parsed_subspaces.append((sub_name, cues))
            else:
                cues = sanitize_cues(b, user_prompt, max_cues=8, max_tokens=80)
                if cues:
                    parsed_subspaces.append(("", cues))
            if len(parsed_subspaces) >= SECTION_CAPS["MLP_SUBSPACES"]:
                break

        # v1.0 Dynamic Corpus-IC + PageRank Graph-Resonance + Prompt-Deficit + Surgical/Heavy MMR Gate
        is_heavy = hc.full_runnable_artifact or hc.multitool_repo_mission
        gated_subspaces, p_stats = gate_subspaces(
            parsed_subspaces,
            user_prompt=user_prompt,
            is_persona=is_persona,
            max_total_cues=max_cues,
            surgical=hc.is_surgical,
            heavy_build=is_heavy,
            kg_score_map=kg_ctx.concept_score_map(),
        )
        gated_subspaces = gated_subspaces[: effective_caps["MLP_SUBSPACES"]]
        spec.precision_stats = p_stats.to_dict()

        clean_sub_lines: list[str] = []
        sub_terms: list[str] = []
        for sub_name, cues in gated_subspaces:
            if sub_name:
                clean_sub_lines.append(f"[{sub_name}]: {', '.join(cues)}")
            else:
                clean_sub_lines.append(", ".join(cues))
            sub_terms.extend(cues)

        if clean_sub_lines:
            spec.sections["MLP_SUBSPACES"] = clean_sub_lines
        dedup_prims: list[str] = []
        seen_p: set[str] = set()
        for t in sub_terms:
            tl = t.lower()
            if tl not in seen_p:
                seen_p.add(tl)
                dedup_prims.append(t)
                seen.append(_norm_tokens(t))
        spec.primitives = dedup_prims[:max_cues]

        if p_stats.prompt_density_mode == "surgical":
            token_budget = min(token_budget, 180)
        elif p_stats.prompt_density_mode == "dense_tech" and regime.regime != "deep":
            token_budget = min(token_budget, 260)
    elif raw_sections.get("STANDARDS_AND_MECHANISMS"):
        std_raw = ", ".join(raw_sections["STANDARDS_AND_MECHANISMS"])
        spec.primitives = sanitize_cues(std_raw, user_prompt, max_cues=max_cues, max_tokens=180)

    for key in ALL_KNOWN_KEYS:
        if key in {"MLP_SUBSPACES", "STANDARDS_AND_MECHANISMS"} or key not in raw_sections:
            continue
        items: list[str] = []
        for ln in raw_sections.get(key, []):
            b = _clean_bullet(ln)
            if not b or (len(b.split()) < 2 and key != "DISCIPLINES"):
                continue
            if key == "DISCIPLINES" and PERSONA_BANNED_RE.search(b):
                continue
            toks = _norm_tokens(b)
            exempt = key in {"SCOPE_CONTRACT", "SITUATION", "DELIVERABLES"}
            pool = seen if not exempt else []
            if any(_jaccard(toks, p) >= 0.65 for p in pool + [_norm_tokens(x) for x in items]):
                continue
            items.append(b)
            if len(items) >= effective_caps.get(key, 5):
                break
        if key not in {"SCOPE_CONTRACT", "SITUATION", "DELIVERABLES"}:
            seen.extend(_norm_tokens(x) for x in items)
        if items:
            spec.sections[key] = items

    # Enforce strict adaptive regime budget accounting for actual `<operational_primer>` wrapper + constraint lock
    base_wrap = 72 if is_persona else 65
    lock_overhead = (4 + estimate_tokens(spec.hard_constraint_lock)) if spec.hard_constraint_lock else 0
    wrapper_overhead = base_wrap + lock_overhead
    body_budget = max(55, token_budget - wrapper_overhead)
    is_micro = regime.regime == "micro"

    def _sync_primitives_from_subspaces() -> None:
        subs = spec.sections.get("MLP_SUBSPACES")
        if not subs:
            return
        rebuilt: list[str] = []
        seen_r: set[str] = set()
        for line in subs:
            m_s = SUBSPACE_LINE_RE.match(line)
            body_s = m_s.group(2) if m_s else line
            for part in re.split(r",(?![^()]*\))", body_s):
                c = part.strip()
                if c and c.lower() not in seen_r:
                    seen_r.add(c.lower())
                    rebuilt.append(c)
        spec.primitives = rebuilt[:max_cues]

    trim_ladder = (
        ("EPISTEMIC_BOUNDARIES", 1),
        ("VERIFICATION_PROBES", 1),
        ("FIRST_PRINCIPLES", 1),
        ("CONTRASTIVE_INVARIANTS", 3),
        ("MLP_SUBSPACES", 3),
        ("CONTRASTIVE_INVARIANTS", 2),
        ("MLP_SUBSPACES", 2),
        ("EPISTEMIC_BOUNDARIES", 0),
        ("SCOPE_CONTRACT", 1),
        ("FIRST_PRINCIPLES", 0 if is_micro else 1),
        ("CONTRASTIVE_INVARIANTS", 1),
        ("MLP_SUBSPACES", 1),
        ("SPECIALIST_PROFILE", 0 if is_micro else 1),
        # v3 compat floors
        ("UNCERTAINTY", 1),
        ("VERIFICATION", 1),
        ("FAILURE_CONDITIONS", 2),
        ("INVARIANTS", 2),
        ("EXPERT_METHOD", 2),
        ("DISCIPLINES", 2),
    )
    guard = 0
    while estimate_tokens(serialize_brief(spec, is_persona=is_persona)) > body_budget and guard < 80:
        guard += 1
        dropped = False
        for key, floor in trim_ladder:
            if len(spec.sections.get(key, [])) > floor:
                spec.sections[key].pop()
                if key == "MLP_SUBSPACES":
                    _sync_primitives_from_subspaces()
                dropped = True
                break
        if not dropped:
            subs = spec.sections.get("MLP_SUBSPACES")
            if subs:
                # Trim last cue inside last subspace line while keeping >= 2 cues
                m_last = SUBSPACE_LINE_RE.match(subs[-1])
                head_s = f"[{m_last.group(1)}]: " if m_last else ""
                items_s = [x.strip() for x in re.split(r",(?![^()]*\))", m_last.group(2) if m_last else subs[-1]) if x.strip()]
                if len(items_s) > 2:
                    items_s.pop()
                    subs[-1] = head_s + ", ".join(items_s)
                    _sync_primitives_from_subspaces()
                    continue
                break
            elif len(spec.primitives) > 4:
                spec.primitives.pop()
            else:
                break

    spec.density_score = _compute_density_from_text(serialize_brief(spec, is_persona=is_persona))
    return spec
