"""Compile-time MLP Precision, Dynamic Corpus-IC/PageRank Gate & Hard-Constraint Lock (v0.9).

Zero hardcoded stopword or umbrella-word tables:
1. Empirical Corpus Information Content (`semantic_graph.phrase_information_content` via `wordfreq` Zipf):
   Automatically filters closed-class function words, dangling trailing-function-word fragments,
   and high-Zipf low-information umbrella nouns continuously from real corpus statistics.
2. Personalized PageRank Knowledge-Graph Resonance (`kg_score_map`):
   Boosts candidate cues that align with 2-hop Wikipedia/WordNet bridge concepts discovered
   by `semantic_graph.expand_prompt_semantic_graph`.
3. Payload-Safe Verbatim Hard-Constraint Lock & Heavy-Build Mode:
   Extracts explicit length/schema/agency constraints from non-fenced instructions, and scales
   subspace budgets appropriately for `surgical` tasks vs `monumental_artifact` / `agentic_multitool_mission` builds.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field

from .semantic_graph import content_tokens, is_function_word, phrase_information_content

_CLAUSE_SPLIT_RE = re.compile(r"[.!?\n;]+")
_FENCED_BLOCK_RE = re.compile(r"```[\s\S]*?```|(?m:^```[^\n]*\n[\s\S]*$)")
_INDENTED_PAYLOAD_RE = re.compile(r"(?m)(?:^(?:[ \t]{6,}\S.*)\n?){4,}")
_STRUCTURAL_MARKER_RE = re.compile(
    r"(?:--?[a-zA-Z0-9][a-zA-Z0-9_-]*|"
    r"[a-zA-Z0-9]+_[a-zA-Z0-9_]+|"
    r"[a-z]+[A-Z][a-zA-Z0-9]*|"
    r"[a-zA-Z0-9]+\.[a-zA-Z0-9_.-]+|"
    r"[a-zA-Z0-9]+::[a-zA-Z0-9_]+|"
    r"/[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)+|"
    r"\bRFC\s*\d{3,5}\b|"
    r"\b[A-Z]{2,}[0-9-]+[A-Z0-9-]*\b)"
)


def strip_code_and_log_payloads(prompt: str) -> str:
    """Remove fenced/indented data payloads so complexity & constraint checks inspect ONLY instructions."""
    s = _FENCED_BLOCK_RE.sub(" ", prompt or "")
    s = _INDENTED_PAYLOAD_RE.sub(" ", s)
    return re.sub(r"\s{2,}", " ", s).strip()


@dataclass
class HardConstraints:
    max_sentences: int | None = None
    min_sentences: int | None = None
    max_words: int | None = None
    max_paragraphs: int | None = None
    spoken_only_no_asterisks: bool = False
    json_only: bool = False
    single_command_only: bool = False
    preserve_payload_verbatim: bool = False
    no_fluff: bool = False
    no_player_control: bool = False
    hard_stop_wait_roll: bool = False
    binary_ending_question: bool = False
    full_runnable_artifact: bool = False
    multitool_repo_mission: bool = False
    required_literals: list[str] = field(default_factory=list)

    @property
    def is_surgical(self) -> bool:
        if self.full_runnable_artifact or self.multitool_repo_mission:
            return False
        return bool(
            (self.max_sentences is not None and self.max_sentences <= 6)
            or (self.max_words is not None and self.max_words <= 200)
            or self.json_only
            or self.single_command_only
            or self.preserve_payload_verbatim
            or self.no_fluff
        )

    def format_lock_line(self) -> str:
        rules: list[str] = []
        if self.multitool_repo_mission:
            rules.append(
                "AGENTIC MULTI-TOOL GATE: Place files at exact requested root-relative paths (no extra wrapper subdir) -> lock shared schemas/ports (`--port 0`) first -> implement layers cleanly -> run full live E2E/fuzzer Bash verification and repair all errors before finishing; zero stubs/TODOs"
            )
        elif self.full_runnable_artifact:
            rules.append(
                "COMPLETE ARTIFACT GATE: Deliver 100% working, self-contained implementation (ZERO `TODO`s, `...` elisions, stubbed handlers, or unwired UI controls; valid DOM/JS/SVG/Canvas geometry + keyboard/pointer support)"
            )
        if self.json_only:
            rules.append("Output ONLY raw valid JSON matching the exact schema (zero markdown fences or extra prose)")
        if self.single_command_only:
            rules.append("Deliver the requested singular terminal command cleanly without rewriting supplied content")
        if self.preserve_payload_verbatim and not self.single_command_only:
            rules.append("Preserve user-supplied config/code/artifact text verbatim unless explicitly asked to edit it")
        if self.max_sentences is not None:
            rng = f"{self.min_sentences}-{self.max_sentences}" if self.min_sentences else f"<={self.max_sentences}"
            if self.spoken_only_no_asterisks:
                rules.append(f"HARD CAP: {rng} spoken sentences MAX — spoken dialogue ONLY (ZERO `*action*` beats)")
            else:
                rules.append(
                    f"HARD CAP: {rng} total sentence units MAX (every `*action*`, `[TAG]`, and spoken sentence counts toward <= {self.max_sentences})"
                )
        elif self.spoken_only_no_asterisks:
            rules.append("Spoken dialogue ONLY (zero `*asterisk*` action beats)")
        if self.max_words is not None:
            safe_target = max(40, self.max_words - 15)
            rules.append(f"HARD WORD CEILING: strictly under {self.max_words} words (target ~{safe_target} words)")
        if self.max_paragraphs is not None:
            rules.append(f"Keep output to 1-{self.max_paragraphs} short paragraphs max")
        if self.hard_stop_wait_roll:
            rules.append("State explicit named skill check + numeric `DC <N>` and HARD STOP before resolving outcome")
        if self.binary_ending_question:
            rules.append("End with ONE explicit binary commitment question")
        if self.required_literals:
            rules.append("Include exact required marker(s): " + ", ".join(self.required_literals[:4]))
        if self.no_player_control:
            rules.append("NEVER write dialogue, thoughts, rolls, or actions for the player/user")
        if self.no_fluff:
            rules.append("Zero intro fluff or filler — answer every sub-question directly")
        return " | ".join(rules)


def extract_hard_constraints(user_prompt: str) -> HardConstraints:
    """Extract verbatim structural, brevity, and heavy-build gates from non-fenced prompt instructions."""
    raw = user_prompt or ""
    instr = strip_code_and_log_payloads(raw)
    hc = HardConstraints()
    if not instr:
        return hc

    # Detect multi-file / multi-tool workspace engineering missions
    if re.search(
        r"(?i)\b(?:multi[- ]file|scaffold|in\s+(?:the\s+|this\s+)?(?:current\s+)?(?:workspace|directory|repo)|"
        r"verify_e2e|run\s+(?:the\s+)?tests?\s+and\s+fix|audit\s+and\s+repair|boot\s+the\s+server\s+and\s+verify|"
        r"write\s+files?\s+to\s+disk|sqlite[\s\S]{0,80}(?:api|server|cli)|fuzzer)\b",
        instr,
    ):
        hc.multitool_repo_mission = True
    # Detect monumental single-shot web app / HTML5 game / standalone SVG builds
    elif re.search(
        r"(?i)\b(?:single[- ]file\s+(?:html5?|web\s*app|browser|playable|interactive)|"
        r"complete,?\s+(?:playable|interactive|self[- ]contained)[\s\S]{0,40}(?:html5?|browser|web|svg|canvas)|"
        r"standalone\s+(?:vector\s+)?(?:svg|<svg>|html5?)|<!doctype\s+html>|raw,?\s+(?:strict\s+xml[- ]valid\s+)?<svg)\b",
        instr,
    ):
        hc.full_runnable_artifact = True

    if not (hc.multitool_repo_mission or hc.full_runnable_artifact):
        m_sent_range = re.search(
            r"\b(\d)\s*(?:-|to|–)\s*(\d)\s+(?:tight,?\s+|natural\s+|spoken\s+|in-character\s+)*sentences?\b",
            instr,
            re.IGNORECASE,
        )
        if m_sent_range:
            hc.min_sentences = int(m_sent_range.group(1))
            hc.max_sentences = int(m_sent_range.group(2))
        else:
            m_sent_max = re.search(
                r"\b(?:under|max(?:imum)?|at\s+most|no\s+more\s+than|in)\s+(\d)\s+sentences?\b|\b(\d)\s+sentences?\s+max",
                instr,
                re.IGNORECASE,
            )
            if m_sent_max:
                hc.max_sentences = int(m_sent_max.group(1) or m_sent_max.group(2))

        m_words = re.search(
            r"\b(?:under|max(?:imum)?|at\s+most|fewer\s+than|less\s+than|<=?)\s+(\d{2,3})\s+words?\b|\b(\d{2,3})\s+words?\s+max",
            instr,
            re.IGNORECASE,
        )
        if m_words:
            hc.max_words = int(m_words.group(1) or m_words.group(2))

        m_para = re.search(r"\b1\s*(?:-|to)\s*(\d)\s+(?:short\s+)?paragraphs?\b", instr, re.IGNORECASE)
        if m_para:
            hc.max_paragraphs = int(m_para.group(1))

    if re.search(
        r"\b(?:spoken\s+dialogue\s+only|spoken\s+sentences\s+maximum|no\s+asterisk|text-to-speech|tts\s+brevity)\b",
        instr,
        re.IGNORECASE,
    ):
        hc.spoken_only_no_asterisks = True

    if re.search(
        r"\b(?:only\s+(?:with\s+)?a?\s*valid\s+json|no\s+raw\s+text\s+outside\s+the\s+json|never\s+output\s+text\s+outside\s+the\s+json)\b",
        instr,
        re.IGNORECASE,
    ):
        hc.json_only = True

    if re.search(
        r"\b(?:singular|single|one)\s+(?:terminal\s+|shell\s+|bash\s+|curl\s+|cli\s+)?command\b",
        instr,
        re.IGNORECASE,
    ):
        hc.single_command_only = True
        hc.preserve_payload_verbatim = True

    if ("```" in raw or len(raw.split()) - len(instr.split()) >= 75) and re.search(
        r"\b(?:saves?\s+the\s+following|write\s+this|without\s+modifying|verbatim)\b",
        instr,
        re.IGNORECASE,
    ):
        hc.preserve_payload_verbatim = True

    if re.search(
        r"\b(?:without\s+(?:the\s+|any\s+|extra\s+)?fluff|no\s+(?:extra\s+)?fluff|zero\s+fluff|real\s+accurate\s+answers\s+only)\b",
        instr,
        re.IGNORECASE,
    ):
        hc.no_fluff = True

    if re.search(
        r"\b(?:never\s+(?:write|control|speak|make\s+decisions|narrate)|do\s+not\s+write\s+(?:actions|lines|dialogue)\s+for|no\s+(?:godmode|player\s+control|user\s+control))\b",
        instr,
        re.IGNORECASE,
    ):
        hc.no_player_control = True

    if re.search(
        r"\b(?:difficulty\s+class|\bDC\s+\d+|\bwith\s+a\s+DC\b)[\s\S]{0,160}\b(?:wait\s+for|stop\s+and\s+wait|before\s+(?:narrating|resolving))",
        instr,
        re.IGNORECASE,
    ):
        hc.hard_stop_wait_roll = True

    if re.search(r"\bbinary\b[^\n]{0,65}\bquestion\b", instr, re.IGNORECASE):
        hc.binary_ending_question = True

    for pat, label in (
        (r"\[DIAGNOSTIC:\s*\.\.\.\]", "`[DIAGNOSTIC: ...]`"),
        (r"\[Correction:\s*\.\.\.\]", "`[Correction: ...]`"),
        (r"\[STATIC(?:/SQUELCH)?\]", "`[STATIC]`"),
        (r"ending\s+(?:cleanly\s+)?with\s+`?Over\.`?", "end with `Over.`"),
    ):
        if re.search(pat, instr, re.IGNORECASE):
            hc.required_literals.append(label)

    return hc


def is_well_formed_cue(cand: str) -> bool:
    """Grammatical & balanced-delimiter check powered dynamically by `wordfreq` Zipf frequency."""
    c = cand.strip()
    if len(c) < 3 or c.endswith("::"):
        return False
    if c.count("(") != c.count(")") or c.count("[") != c.count("]") or c.count('"') % 2 != 0:
        return False
    words = [w.strip(".,;:!?\"'`()[]{}") for w in c.split()]
    words = [w for w in words if w]
    if not words:
        return False
    # Reject single function words or phrases dangling on a trailing/leading lowercase function word
    if len(words) == 1 and is_function_word(words[0]):
        return False
    if words[-1].islower() and is_function_word(words[-1]):
        return False
    if len(words) >= 2 and words[0].islower() and is_function_word(words[0]):
        return False
    return bool(content_tokens(c))


@dataclass
class PrecisionStats:
    candidates_in: int = 0
    cues_kept: int = 0
    pruned_broad: int = 0
    pruned_warm: int = 0
    pruned_redundant: int = 0
    warm_subspaces_compressed: int = 0
    kg_boosted: int = 0
    mean_specificity: float = 0.0
    prompt_density_mode: str = "standard"

    def to_dict(self) -> dict:
        return {
            "candidates_in": self.candidates_in,
            "cues_kept": self.cues_kept,
            "pruned_broad": self.pruned_broad,
            "pruned_warm": self.pruned_warm,
            "pruned_redundant": self.pruned_redundant,
            "warm_subspaces_compressed": self.warm_subspaces_compressed,
            "kg_boosted": self.kg_boosted,
            "mean_specificity": round(self.mean_specificity, 3),
            "prompt_density_mode": self.prompt_density_mode,
        }


def _char_trigrams(text: str) -> Counter[str]:
    norm = re.sub(r"\s+", " ", text.lower()).strip()
    if len(norm) < 3:
        return Counter({norm: 1}) if norm else Counter()
    return Counter(norm[i : i + 3] for i in range(len(norm) - 2))


def _cosine_counter(a: Counter[str], b: Counter[str]) -> float:
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    dot = sum(v * b[k] for k, v in a.items() if k in b)
    if not dot:
        return 0.0
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def hybrid_similarity(a: str, b: str) -> float:
    ta, tb = set(content_tokens(a)), set(content_tokens(b))
    tok_jacc = (len(ta & tb) / len(ta | tb)) if (ta and tb) else 0.0
    tri_cos = _cosine_counter(_char_trigrams(a), _char_trigrams(b))
    return 0.45 * tok_jacc + 0.55 * tri_cos


def prompt_overlap_score(cue: str, user_prompt: str, prompt_clauses: list[str] | None = None) -> float:
    cue_low = cue.lower().strip()
    prompt_low = user_prompt.lower()
    if not cue_low or not prompt_low:
        return 0.0
    if cue_low in prompt_low:
        return 1.0

    cue_toks = set(content_tokens(cue_low))
    prompt_toks = set(content_tokens(prompt_low))
    if not cue_toks:
        return 0.0

    containment = len(cue_toks & prompt_toks) / len(cue_toks)
    clauses = prompt_clauses if prompt_clauses is not None else [
        c.strip() for c in _CLAUSE_SPLIT_RE.split(prompt_low) if len(c.strip()) >= 6
    ]
    cue_tri = _char_trigrams(cue_low)
    max_clause_cos = max((_cosine_counter(cue_tri, _char_trigrams(cl)) for cl in clauses[:32]), default=0.0)
    return max(containment, 0.75 * containment + 0.25 * max_clause_cos, max_clause_cos * 0.92)


def cue_specificity_score(cue: str, is_persona: bool = False) -> float:
    """Dynamic corpus-grounded specificity score in [0, 1] using `wordfreq` Zipf self-information."""
    if not is_well_formed_cue(cue):
        return 0.0
    ic = phrase_information_content(cue)
    if is_persona and 2 <= len(cue.split()) <= 6 and ic >= 0.32:
        ic = min(1.0, ic + 0.08)
    return ic


def _kg_resonance(cue: str, kg_score_map: dict[str, float] | None) -> float:
    """Return Personalized PageRank resonance in [0, 1] against 2-hop Wikipedia/WordNet bridge concepts."""
    if not kg_score_map:
        return 0.0
    best = 0.0
    for kg_term, ppr_norm in kg_score_map.items():
        sim = hybrid_similarity(cue, kg_term)
        if sim > 0.30:
            best = max(best, sim * ppr_norm)
    return min(1.0, best)


def _is_dense_technical_prompt(user_prompt: str, is_persona: bool) -> bool:
    if is_persona:
        return False
    instr = strip_code_and_log_payloads(user_prompt)
    words = instr.split()
    if len(words) >= 65:
        return True
    struct_hits = len(_STRUCTURAL_MARKER_RE.findall(instr))
    return len(words) >= 35 and struct_hits >= 4


def gate_subspaces(
    subspaces: list[tuple[str, list[str]]],
    user_prompt: str,
    is_persona: bool = False,
    max_total_cues: int | None = None,
    surgical: bool = False,
    heavy_build: bool = False,
    kg_score_map: dict[str, float] | None = None,
) -> tuple[list[tuple[str, list[str]]], PrecisionStats]:
    """Apply dynamic Corpus-IC + PageRank Graph-Resonance + Prompt-Deficit + Submodular MMR gating."""
    dense_tech = _is_dense_technical_prompt(user_prompt, is_persona)
    if heavy_build:
        # Huge single-shot apps/games/SVGs and 30+ tool-call missions benefit from complete subsystem coverage
        mode = "heavy_build"
        default_total_cap = 16
        max_subspaces = 4
        per_sub_cold = 4
        per_sub_warm = 3
        warm_cue_thresh = 0.82
        min_spec_thresh = 0.34
        mmr_dup_thresh = 0.54
    elif surgical:
        mode = "surgical"
        default_total_cap = 6 if is_persona else 5
        max_subspaces = 2
        per_sub_cold = 3
        per_sub_warm = 2
        warm_cue_thresh = 0.78 if is_persona else 0.68
        min_spec_thresh = 0.38
        mmr_dup_thresh = 0.48
    elif is_persona:
        mode = "persona"
        default_total_cap = 8
        max_subspaces = 2
        per_sub_cold = 4
        per_sub_warm = 3
        warm_cue_thresh = 0.80
        min_spec_thresh = 0.36
        mmr_dup_thresh = 0.52
    elif dense_tech:
        mode = "dense_tech"
        default_total_cap = 7
        max_subspaces = 2
        per_sub_cold = 4
        per_sub_warm = 2
        warm_cue_thresh = 0.68
        min_spec_thresh = 0.40
        mmr_dup_thresh = 0.48
    else:
        mode = "standard_tech"
        default_total_cap = 9
        max_subspaces = 3
        per_sub_cold = 3
        per_sub_warm = 2
        warm_cue_thresh = 0.72
        min_spec_thresh = 0.38
        mmr_dup_thresh = 0.50

    total_cap = min(max_total_cues, default_total_cap) if max_total_cues else default_total_cap
    stats = PrecisionStats(prompt_density_mode=mode)
    prompt_clauses = [
        c.strip() for c in _CLAUSE_SPLIT_RE.split(user_prompt.lower()) if len(c.strip()) >= 6
    ]

    evaluated_subspaces: list[tuple[float, str, list[tuple[float, float, str]]]] = []
    for sub_name, cands in subspaces:
        if not cands:
            continue
        stats.candidates_in += len(cands)
        warm_hits = 0
        scored_cands: list[tuple[float, float, str]] = []
        sub_blob = f"{sub_name} " + " ".join(cands)

        for cue in cands:
            spec = cue_specificity_score(cue, is_persona=is_persona)
            if spec < min_spec_thresh:
                stats.pruned_broad += 1
                continue

            p_ov = prompt_overlap_score(cue, user_prompt, prompt_clauses=prompt_clauses)
            if p_ov >= warm_cue_thresh:
                warm_hits += 1
                stats.pruned_warm += 1
                continue

            kg_res = _kg_resonance(cue, kg_score_map)
            if kg_res >= 0.15:
                stats.kg_boosted += 1
            sub_coh = hybrid_similarity(cue, sub_blob)
            anchor_fit = min(0.45, p_ov)
            utility = (
                0.56 * spec
                + 0.22 * sub_coh
                + 0.18 * kg_res
                + 0.12 * anchor_fit
                - 0.35 * max(0.0, p_ov - 0.42)
            )
            scored_cands.append((utility, spec, cue))

        sub_warmth = (warm_hits / len(cands)) if cands else 0.0
        if sub_name:
            sub_warmth = max(sub_warmth, 0.85 * prompt_overlap_score(sub_name, user_prompt, prompt_clauses))
        if scored_cands:
            evaluated_subspaces.append((sub_warmth, sub_name, scored_cands))

    evaluated_subspaces.sort(key=lambda item: item[0])

    kept_subspaces: list[tuple[str, list[str]]] = []
    global_selected: list[str] = []
    kept_specs: list[float] = []

    for sub_warmth, sub_name, scored_cands in evaluated_subspaces:
        if len(kept_subspaces) >= max_subspaces or len(global_selected) >= total_cap:
            break
        is_warm_sub = (not is_persona and not heavy_build) and sub_warmth >= 0.55
        if is_warm_sub:
            stats.warm_subspaces_compressed += 1
        sub_cap = per_sub_warm if is_warm_sub else per_sub_cold
        remaining_global = total_cap - len(global_selected)
        target_k = min(sub_cap, remaining_global)

        pool = list(scored_cands)
        chosen: list[str] = []
        while pool and len(chosen) < target_k:
            best_idx = -1
            best_mmr = -1e9
            best_spec = 0.0
            for idx, (util, spec, cue) in enumerate(pool):
                max_sim = max(
                    (hybrid_similarity(cue, prev) for prev in global_selected),
                    default=0.0,
                )
                if max_sim >= mmr_dup_thresh:
                    continue
                mmr = util - 0.45 * max_sim
                if mmr > best_mmr:
                    best_mmr = mmr
                    best_idx = idx
                    best_spec = spec
            if best_idx < 0:
                stats.pruned_redundant += len(pool)
                break
            _, _, best_cue = pool.pop(best_idx)
            chosen.append(best_cue)
            global_selected.append(best_cue)
            kept_specs.append(best_spec)

        if pool:
            stats.pruned_redundant += len(pool)
        if chosen:
            kept_subspaces.append((sub_name, chosen))

    stats.cues_kept = len(global_selected)
    stats.mean_specificity = (sum(kept_specs) / len(kept_specs)) if kept_specs else 0.0
    return kept_subspaces, stats
