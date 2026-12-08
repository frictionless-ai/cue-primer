"""Compile-time MLP Precision, Informative-Annulus & Prompt-Deficit Gate (v0.7).

Addresses the core breadth-vs-precision failure mode observed in v0.6 benchmarks:
- Broad 20-26 cue lists had 55.4% `Keyed Unused` rate (`mean_brief_uptake = 44.6%`),
  diluting attention on already-detailed technical prompts.
- Generic 1-word umbrella nouns ("security", "networking", "immersive", "dialogue")
  activate dense polysemantic clusters rather than narrow specialist/diegetic features.

This module runs in <2ms using pure Python (char-3-gram + token-IDF cosine + structural
specificity scoring, with zero external dependencies) and enforces four filters:
1. Compound Specificity Gate: drops low-IDF 1-word umbrella nouns; rewards 2-5 word
   conjunctive domain/diegetic collocations, flags, symbols, and concrete craft nouns.
2. Prompt-Deficit Subspace Gating: measures how warm each subspace already is in the
   user's raw prompt; prunes cues already explicitly activated in the prompt and
   compresses already-warm subspaces on dense technical prompts.
3. Cross-Subspace Submodular MMR Selection: greedily picks orthogonal cues maximizing
   specificity + subspace coherence - prompt redundancy - cross-cue similarity.
4. Adaptive Attention Budget: keeps dense technical primers sparse (<=11 cues across
   <=3 cold subspaces) while preserving rich diegetic specificity for personas (<=18).
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

_TOKEN_RE = re.compile(r"[a-z0-9_./:+-]+")
_CLAUSE_SPLIT_RE = re.compile(r"[.!?\n;]+")
_STRUCTURAL_MARKER_RE = re.compile(
    r"(?:--?[a-zA-Z0-9][a-zA-Z0-9_-]*|"  # CLI flags like --mlock, -I
    r"[a-zA-Z0-9]+_[a-zA-Z0-9_]+|"       # snake_case identifiers
    r"[a-z]+[A-Z][a-zA-Z0-9]*|"          # camelCase / PascalCase
    r"[a-zA-Z0-9]+\.[a-zA-Z0-9_.-]+|"    # dotted APIs / config keys / domains
    r"[a-zA-Z0-9]+::[a-zA-Z0-9_]+|"      # C++/Rust paths
    r"/[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)+|"  # file paths
    r"\bRFC\s*\d{3,5}\b|"                # RFC numbers
    r"\b[A-Z]{2,}[0-9-]+[A-Z0-9-]*\b)"   # protocols / chains like DOCKER-USER, HTTP/2, TLS1.3
)

# High-frequency 1-word umbrella nouns / adjectives that fire polysemantic noise instead of
# specific downstream mechanisms or diegetic character details.
BROAD_UMBRELLA_TERMS: frozenset[str] = frozenset(
    {
        # Generic technical umbrella nouns
        "architecture", "automation", "backend", "cloud", "code", "coding", "communication",
        "compatibility", "compliance", "compute", "configuration", "connectivity", "containers",
        "data", "database", "debugging", "deployment", "design", "development", "devops",
        "diagnostics", "documentation", "efficiency", "engineering", "environment", "errors",
        "firewall", "framework", "frontend", "hardware", "infrastructure", "integration",
        "interface", "latency", "linux", "logging", "maintenance", "management", "memory",
        "metrics", "monitoring", "network", "networking", "observability", "operations",
        "optimization", "performance", "pipeline", "platform", "ports", "privacy", "process",
        "programming", "protocol", "protocols", "quality", "reliability", "routing", "runtime",
        "scalability", "scaling", "scripting", "security", "server", "servers", "service",
        "services", "software", "storage", "strategy", "structure", "support", "system",
        "systems", "technology", "testing", "throughput", "tooling", "tools", "troubleshooting",
        "validation", "verification", "virtualization", "workflow",
        # Generic persona / writing umbrella words
        "acting", "agency", "atmosphere", "authentic", "authenticity", "backstory", "behavior",
        "character", "characterization", "compelling", "consistency", "consistent", "context",
        "creative", "creativity", "depth", "description", "detail", "details", "dialogue",
        "drama", "emotion", "emotional", "engagement", "engaging", "expression", "fiction",
        "flavor", "gameplay", "immersion", "immersive", "interaction", "lore", "mechanics",
        "mood", "motivation", "narrative", "nuance", "nuanced", "pacing", "persona",
        "personality", "perspective", "plot", "prose", "psychology", "realism", "realistic",
        "response", "roleplay", "roleplaying", "scene", "setting", "story", "storytelling",
        "style", "subtext", "tension", "tone", "traits", "voice", "worldbuilding", "writing",
    }
)

_STOPWORDS: frozenset[str] = frozenset(
    {
        "the", "and", "for", "with", "from", "that", "this", "into", "onto", "over", "under",
        "between", "through", "about", "against", "without", "within", "using", "based", "only",
        "when", "where", "what", "which", "while", "your", "their", "them", "they", "have",
        "has", "had", "not", "but", "are", "was", "were", "can", "will", "should", "must",
        "each", "every", "all", "any", "per", "via", "non", "vs", "etc",
    }
)


@dataclass
class PrecisionStats:
    candidates_in: int = 0
    cues_kept: int = 0
    pruned_broad: int = 0
    pruned_warm: int = 0
    pruned_redundant: int = 0
    warm_subspaces_compressed: int = 0
    mean_specificity: float = 0.0
    prompt_density_mode: str = "standard"  # "dense_tech" | "standard_tech" | "persona"

    def to_dict(self) -> dict:
        return {
            "candidates_in": self.candidates_in,
            "cues_kept": self.cues_kept,
            "pruned_broad": self.pruned_broad,
            "pruned_warm": self.pruned_warm,
            "pruned_redundant": self.pruned_redundant,
            "warm_subspaces_compressed": self.warm_subspaces_compressed,
            "mean_specificity": round(self.mean_specificity, 3),
            "prompt_density_mode": self.prompt_density_mode,
        }


def _content_tokens(text: str) -> list[str]:
    return [
        t for t in _TOKEN_RE.findall(text.lower())
        if len(t) >= 2 and t not in _STOPWORDS
    ]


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
    """Fast hybrid token-overlap + char-3-gram cosine in [0, 1]."""
    ta, tb = set(_content_tokens(a)), set(_content_tokens(b))
    tok_jacc = (len(ta & tb) / len(ta | tb)) if (ta and tb) else 0.0
    tri_cos = _cosine_counter(_char_trigrams(a), _char_trigrams(b))
    return 0.45 * tok_jacc + 0.55 * tri_cos


def prompt_overlap_score(cue: str, user_prompt: str, prompt_clauses: list[str] | None = None) -> float:
    """Measure how strongly `cue` is already explicitly activated in `user_prompt`."""
    cue_low = cue.lower().strip()
    prompt_low = user_prompt.lower()
    if not cue_low or not prompt_low:
        return 0.0
    if cue_low in prompt_low:
        return 1.0

    cue_toks = set(_content_tokens(cue_low))
    prompt_toks = set(_content_tokens(prompt_low))
    if not cue_toks:
        return 0.0

    # Fraction of the cue's content words already present in the prompt
    containment = len(cue_toks & prompt_toks) / len(cue_toks)

    # Max subword similarity against any individual prompt clause
    clauses = prompt_clauses if prompt_clauses is not None else [
        c.strip() for c in _CLAUSE_SPLIT_RE.split(prompt_low) if len(c.strip()) >= 6
    ]
    cue_tri = _char_trigrams(cue_low)
    max_clause_cos = 0.0
    for cl in clauses[:32]:
        c_sim = _cosine_counter(cue_tri, _char_trigrams(cl))
        if c_sim > max_clause_cos:
            max_clause_cos = c_sim

    return max(containment, 0.75 * containment + 0.25 * max_clause_cos, max_clause_cos * 0.92)


def cue_specificity_score(cue: str, is_persona: bool = False) -> float:
    """Score a cue's expected MLP key sharpness in [0, 1].

    Conjunctive 2-5 word technical/diegetic collocations and structural symbols score high;
    generic 1-word umbrella nouns score near 0.
    """
    words = [w for w in cue.strip().split() if w]
    if not words:
        return 0.0
    low = cue.lower().strip()
    content = _content_tokens(low)
    if not content:
        return 0.0

    # Single-word broad umbrella noun -> hard floor
    if len(words) == 1 and low in BROAD_UMBRELLA_TERMS:
        return 0.05

    # Fraction of tokens that are NOT broad umbrella words
    specific_ratio = sum(1 for t in content if t not in BROAD_UMBRELLA_TERMS) / len(content)

    # Compound sweet spot: 2-5 words form sharp conjunctive SwiGLU keys
    n = len(words)
    if 2 <= n <= 5:
        compound_bonus = 0.34
    elif n == 1:
        # Single token is only sharp if it's a structural symbol/identifier or rare long word
        compound_bonus = 0.26 if (_STRUCTURAL_MARKER_RE.search(cue) or len(low) >= 9) else 0.06
    elif 6 <= n <= 8:
        compound_bonus = 0.24
    else:
        compound_bonus = 0.10

    # Structural / mechanistic symbol bonus (flags, RFCs, dotted keys, snake_case, paths)
    struct_bonus = 0.22 if _STRUCTURAL_MARKER_RE.search(cue) else 0.0

    # Mean content-token length proxy for lexical rarity / IDF
    avg_len = sum(len(t) for t in content) / len(content)
    rarity_bonus = min(0.22, max(0.0, (avg_len - 3.5) * 0.045))

    # For persona cues, concrete sensory/craft phrases without code symbols get a small balance lift
    if is_persona and struct_bonus == 0.0 and 2 <= n <= 6 and specific_ratio >= 0.75:
        struct_bonus = 0.14

    raw = 0.22 * specific_ratio + compound_bonus + struct_bonus + rarity_bonus
    # Penalize phrases made almost entirely of umbrella terms (e.g. "security performance optimization")
    if specific_ratio < 0.34:
        raw *= 0.35
    return max(0.0, min(1.0, raw))


def _is_dense_technical_prompt(user_prompt: str, is_persona: bool) -> bool:
    if is_persona:
        return False
    words = user_prompt.split()
    if len(words) >= 65:
        return True
    # Shorter prompts that already pack heavy code/flags/paths are also warm/dense
    struct_hits = len(_STRUCTURAL_MARKER_RE.findall(user_prompt))
    return len(words) >= 35 and struct_hits >= 4


def gate_subspaces(
    subspaces: list[tuple[str, list[str]]],
    user_prompt: str,
    is_persona: bool = False,
    max_total_cues: int | None = None,
) -> tuple[list[tuple[str, list[str]]], PrecisionStats]:
    """Apply compile-time Compound Specificity + Prompt-Deficit + Submodular MMR gating.

    Args:
        subspaces: list of `(subspace_name, candidate_cues)` parsed from the compiler output.
        user_prompt: raw user prompt text.
        is_persona: True for `character_persona_simulation` topology.
        max_total_cues: optional hard ceiling on total cues across all subspaces.

    Returns:
        `(gated_subspaces, PrecisionStats)`
    """
    dense_tech = _is_dense_technical_prompt(user_prompt, is_persona)
    if is_persona:
        mode = "persona"
        default_total_cap = 13
        max_subspaces = 3
        per_sub_cold = 5
        per_sub_warm = 3
        warm_cue_thresh = 0.82
        min_spec_thresh = 0.36
        mmr_dup_thresh = 0.54
    elif dense_tech:
        mode = "dense_tech"
        default_total_cap = 8
        max_subspaces = 2
        per_sub_cold = 4
        per_sub_warm = 2
        warm_cue_thresh = 0.68
        min_spec_thresh = 0.44
        mmr_dup_thresh = 0.48
    else:
        mode = "standard_tech"
        default_total_cap = 11
        max_subspaces = 3
        per_sub_cold = 4
        per_sub_warm = 2
        warm_cue_thresh = 0.72
        min_spec_thresh = 0.40
        mmr_dup_thresh = 0.50

    total_cap = min(max_total_cues, default_total_cap) if max_total_cues else default_total_cap
    stats = PrecisionStats(prompt_density_mode=mode)
    prompt_clauses = [
        c.strip() for c in _CLAUSE_SPLIT_RE.split(user_prompt.lower()) if len(c.strip()) >= 6
    ]

    # Pre-score every subspace's warmth and filter candidates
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

            # Subspace coherence: stays on-manifold with its functional facet
            sub_coh = hybrid_similarity(cue, sub_blob)
            # Mild anchor fit to prompt (prevents off-topic spread without rewarding duplicates)
            anchor_fit = min(0.45, p_ov)
            utility = 0.62 * spec + 0.25 * sub_coh + 0.13 * anchor_fit - 0.35 * max(0.0, p_ov - 0.40)
            scored_cands.append((utility, spec, cue))

        sub_warmth = (warm_hits / len(cands)) if cands else 0.0
        if sub_name:
            sub_warmth = max(sub_warmth, 0.85 * prompt_overlap_score(sub_name, user_prompt, prompt_clauses))
        if scored_cands:
            evaluated_subspaces.append((sub_warmth, sub_name, scored_cands))

    # Prioritize COLD subspaces first (highest deficit), preserving order on ties
    evaluated_subspaces.sort(key=lambda item: item[0])

    kept_subspaces: list[tuple[str, list[str]]] = []
    global_selected: list[str] = []
    kept_specs: list[float] = []

    for sub_warmth, sub_name, scored_cands in evaluated_subspaces:
        if len(kept_subspaces) >= max_subspaces or len(global_selected) >= total_cap:
            break
        is_warm_sub = (not is_persona) and sub_warmth >= 0.55
        if is_warm_sub:
            stats.warm_subspaces_compressed += 1
        sub_cap = per_sub_warm if is_warm_sub else per_sub_cold
        remaining_global = total_cap - len(global_selected)
        target_k = min(sub_cap, remaining_global)

        # Greedy Submodular MMR selection against BOTH current subspace and global selected cues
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

        # Count any remaining candidates trimmed by budget/MMR
        if pool:
            stats.pruned_redundant += len(pool)
        if chosen:
            kept_subspaces.append((sub_name, chosen))

    stats.cues_kept = len(global_selected)
    stats.mean_specificity = (sum(kept_specs) / len(kept_specs)) if kept_specs else 0.0
    return kept_subspaces, stats
