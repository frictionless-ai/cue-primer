"""Stage 1 & Stage 2 of MOD-OFP: Dynamic complexity classifier, archetype detector, and adaptive budgeter."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .config import Config


@dataclass(frozen=True)
class PromptClassification:
    skip: bool
    skip_reason: str
    tier: str  # "skip" | "compact" | "standard" | "deep"
    archetype: str
    token_budget: int
    complexity_score: float
    topology: str = "debug_ops"  # debug_ops | compare_curate | codebase_patch | math_algo_proof | research_strategy | writing_editing


_PERSONA_META_PATTERN = re.compile(
    r"(?m)(?:^\s*(?:you\s+are\s+(?:an?\s+|simulating\s+)?[A-Za-z][^\n]{4,90}|"
    r"\[(?:SYSTEM|GLOBAL\s+SYSTEM|System\s+Instructions|Context\s*&\s*Setting|RPG\s+Engine|"
    r"1947\s+Detective|Grand-Strategy|Survival-Horror|Affective\s+Matrix|Character\()|"
    r"<SystemInstructions>|<system_instructions>|#\s*SYSTEM\s+ROLE)|"
    r"\{\{char\}\}|\{\{user\}\}|<PatientPersona>|Ali:Chat|"
    r"\b(?:non-player\s+character|npc\b|roleplay(?:ing)?|in[- ]character|break\s+character|"
    r"dungeon\s+master|game\s+master|ttrpg|solo\s+rpg|barter_offer|interrogat(?:ed|ion)|"
    r"sillytavern|standardized\s+patient|osce\b|socratic(?:\s+\w+){0,2}\s+(?:tutor|mentor|detective|interview)|"
    r"conversation\s+partner|devil'?s\s+advocate|master\s+negotiator|worldbuilding\s+architect|"
    r"execution\s+coach)\b)",
    re.IGNORECASE,
)

TOPOLOGY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("persona_character", _PERSONA_META_PATTERN),
    (
        "compare_curate",
        re.compile(
            r"\b(?:best\s+|alternatives?\s+to|compare|vs\b|versus|which\s+(?:of\s+these|should\s+i|one)|"
            r"uninstall|keep\s+vs|looking\s+for|find\s+(?:me\s+)?(?:something|github|projects?|packages?|repos?)|"
            r"open[- ]source|self[- ]host(?:ed|able)?|libraries|wrappers?|free\s+domain|top\s+\d+|at\s+least\s+\d+)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "writing_editing",
        re.compile(
            r"\b(?:rewrite|edit\s+this|draft\s+(?:an?|the)|copywriting|blog\s+post|announcement|email\s+to|"
            r"tone|executive\s+summary|press\s+release|linkedin|readme\s+copy|polish\s+this\s+prose)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "math_algo_proof",
        re.compile(
            r"\b(?:prove|theorem|big[- ]?o|time\s+complexity|asymptotic|dynamic\s+programming|probability|"
            r"closed[- ]form|memory\s+bandwidth|kv\s+cache|tokens?\s+per\s+second|tok/s|128k|prefill|decode|"
            r"quantiz|offload|vram|threads?\s+vs|hyperthreading)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "codebase_patch",
        re.compile(
            r"\b(?:refactor|patch|unit\s+test|pull\s+request|code\s+review|audit\s+this|webhook|middleware|"
            r"pyqt|qtpy|ctypes|cffi|pybind|nanobind|bindings?|single\s+file\s+\.py|package\s+a\s+python|"
            r"equivalent\s+of|across\s+(?:these\s+)?languages|mcp\s+server|function\s+that|class\s+that)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "research_strategy",
        re.compile(
            r"\b(?:why\s+does|how\s+does|explain\s+(?:the\s+)?architecture|tradeoffs?|worth\s+it|future\s+of|"
            r"pricing|contract|msa|sla|strategy|roadmap|analyze\s+my\s+chat|portfolio|philosophy|industry\s+actually)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "debug_ops",
        re.compile(
            r"\b(?:error|err\b|fail(?:ed|ing|s)?|crash(?:ed|es)?|freeze[sd]?|hangs?|fix\s+this|selinux|systemd|"
            r"systemctl|iptables|nftables|docker|traefik|acme|dns|redirect|vpn|routing|adapter|wsl2|dual[- ]boot|"
            r"nomad|k3s|kubernetes|bash\s+command|pip\s+install|github\s+actions|pages\s+url|ghidra\s+server)\b",
            re.IGNORECASE,
        ),
    ),
)

TOPOLOGY_GUIDANCE: dict[str, str] = {
    "persona_character": (
        "Decompose the character/persona with maximum semantic density across psychology, lived trade/lore lexicon, "
        "idiolect/prosody/physical tells, hidden drives/friction, diegetic epistemic limits, and strict player-agency/schema rules."
    ),
    "debug_ops": (
        "Isolate the failing layer in strict causal order; provide discriminating diagnostic forks and minimal runnable fixes; "
        "include one decisive verification check only when diagnosing/configuring live systems."
    ),
    "compare_curate": (
        "Apply explicit elimination criteria and negative exclusions first; compare candidates along concrete workload-fit axes "
        "and rank a clear recommendation; stay concise and NEVER pad with unsolicited shell scripts or forced verification commands."
    ),
    "codebase_patch": (
        "Preserve public API/ABI signatures, error semantics, and minimal diff scope; check untrusted inputs, edge cases, "
        "and drop-in runnable code without rewriting unrelated components."
    ),
    "math_algo_proof": (
        "Ground conclusions in explicit formulas, hardware/asymptotic bounds, and degenerate boundary checks; "
        "separate compute-bound from bandwidth-bound or worst-case from amortized behavior cleanly."
    ),
    "research_strategy": (
        "Separate primary mechanisms and hard constraints from hearsay; weigh second-order tradeoffs and competing hypotheses; "
        "flag unverified/post-cutoff claims in one clean line without forced CLI verification commands."
    ),
    "writing_editing": (
        "Match target audience register, preserve all source facts, eliminate generic AI filler, and tighten structure; "
        "do NOT inject code blocks or CLI verification steps."
    ),
}


ARCHETYPE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("character_persona_simulation", _PERSONA_META_PATTERN),
    (
        "diagnostics_systems",
        re.compile(
            r"\b(?:error|err\b|fail(?:ed|ing|s)?|crash(?:ed|es)?|freeze[sd]?|hangs?|selinux|systemd|systemctl|"
            r"iptables|nftables|docker|traefik|acme|dns|redirect|vpn|routing|adapter|wsl2|dual[- ]boot|alt[- ]tab|"
            r"oom|502|deadlock|nullpointer|race\s+condition)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "hardware_perf_optimization",
        re.compile(
            r"\b(?:ram|gb\b|vram|cpu|gpu|cores?|hyperthreading|tokens?\s+per\s+second|tok/s|gguf|quantiz|"
            r"llama\.cpp|lmstudio|ollama|128k|context\s+window|latency|p99|slow|optimize|performance|throughput)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "code_security_audit",
        re.compile(
            r"\b(?:review|sanity[- ]check|audit|pentest|vulnerability|idor|ssrf|sql\s+injection|jwt|auth|"
            r"middleware|webhook|dockerfile|k8s|kubernetes|soc2|leaked|secret)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "ecosystem_tooling_eval",
        re.compile(
            r"\b(?:best\s+|alternatives?\s+to|compare|vs\b|looking\s+for|find\s+(?:me\s+)?(?:something|github|projects?|packages?)|"
            r"open\s+source|self[- ]host(?:ed|able)?|libraries|wrappers?|paas|portal|sso)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "architecture_design",
        re.compile(
            r"\b(?:architect(?:ure)?|design|ha\b|high\s+availability|failover|quorum|etcd|control[- ]plane|"
            r"multi[- ]node|nomad|cluster|monolith|extract|microservice|crdt|mcp|protocol|specification|"
            r"kernel|syscall|wine|allocat)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "strategy_commercial",
        re.compile(
            r"\b(?:pricing|msa|dpa|indemnif|sla|contract|redline|arr|acv|credits?|board|negotiate|offer|"
            r"equity|raci|launch|churn|postmortem)\b",
            re.IGNORECASE,
        ),
    ),
)

ARCHETYPE_METHODOLOGY_DEFAULTS: dict[str, str] = {
    "diagnostics_systems": (
        "Isolate the exact failing layer (kernel/netfilter/DNS/TLS/daemon/IPC) from surface symptoms; "
        "trace request or packet flow step-by-step; explain why naive workarounds break persistence or conflict with host daemons."
    ),
    "hardware_perf_optimization": (
        "Compute hard memory-bandwidth, KV-cache footprint, and PCIe/CPU bottleneck math first; "
        "separate prefill (compute-bound) from token decode (bandwidth-bound); give exact thread/quantization/offload thresholds."
    ),
    "code_security_audit": (
        "Trace untrusted inputs, trust boundaries, concurrency/TOCTOU windows, and partial-failure states line-by-line; "
        "prioritize exploitable or data-corrupting defects and ship drop-in corrected code."
    ),
    "ecosystem_tooling_eval": (
        "Evaluate candidates against explicit elimination criteria (maintenance velocity, architecture fit, operational overhead, hidden caveats); "
        "rank the clear winner for the user's exact constraints rather than dumping an unopinionated list."
    ),
    "architecture_design": (
        "Define hard consistency/quorum/failure-domain boundaries first; walk through normal path and split-brain/degraded path; "
        "surface operational footguns and concrete configuration primitives."
    ),
    "strategy_commercial": (
        "Quantify unit economics, downside risk exposure, and second-order incentives explicitly; "
        "provide concrete fallback clauses, numeric thresholds, and ready-to-use decision artifacts."
    ),
    "general_technical": (
        "Decompose the problem into underlying mechanisms, operational constraints, non-obvious edge cases, and concrete verification steps."
    ),
}


def detect_topology(prompt: str, archetype: str = "general_technical") -> str:
    if len(_PERSONA_META_PATTERN.findall(prompt)) >= 2 or re.search(
        r"(?m)^\s*(?:you\s+are\s+|\[(?:SYSTEM|GLOBAL\s+SYSTEM|System\s+Instructions|Context\s*&\s*Setting|RPG\s+Engine|1947\s+Detective|Grand-Strategy|Survival-Horror|Affective\s+Matrix|Character\()|<SystemInstructions>|<system_instructions>|#\s*SYSTEM\s+ROLE)",
        prompt,
        re.IGNORECASE,
    ):
        return "persona_character"
    best_top = "debug_ops"
    best_hits = 0
    for name, pat in TOPOLOGY_PATTERNS:
        hits = len(pat.findall(prompt))
        if hits > best_hits:
            best_hits = hits
            best_top = name
    if best_hits == 0:
        fallback_map = {
            "ecosystem_tooling_eval": "compare_curate",
            "hardware_perf_optimization": "math_algo_proof",
            "code_security_audit": "codebase_patch",
            "strategy_commercial": "research_strategy",
            "architecture_design": "research_strategy",
        }
        return fallback_map.get(archetype, "debug_ops")
    return best_top


def detect_archetype(prompt: str) -> str:
    if len(_PERSONA_META_PATTERN.findall(prompt)) >= 2 or re.search(
        r"(?m)^\s*(?:you\s+are\s+|\[(?:SYSTEM|GLOBAL\s+SYSTEM|System\s+Instructions|Context\s*&\s*Setting|RPG\s+Engine|1947\s+Detective|Grand-Strategy|Survival-Horror|Affective\s+Matrix|Character\()|<SystemInstructions>|<system_instructions>|#\s*SYSTEM\s+ROLE)",
        prompt,
        re.IGNORECASE,
    ):
        return "character_persona_simulation"
    best_arch = "general_technical"
    best_hits = 0
    for name, pat in ARCHETYPE_PATTERNS:
        hits = len(pat.findall(prompt))
        if hits > best_hits:
            best_hits = hits
            best_arch = name
    return best_arch


def classify_prompt(
    prompt: str,
    config: Config,
    custom_instructions: str | None = None,
) -> PromptClassification:
    """Stage 1 & 2: Score prompt complexity, detect operational archetype, and allocate dynamic token budget."""
    stripped = (prompt or "").strip()
    if not stripped:
        return PromptClassification(True, "empty_prompt", "skip", "none", 0, 0.0)

    words = stripped.split()
    wc = len(words)
    has_code_or_log = "```" in stripped or bool(re.search(r"(?m)^\s{4,}\S+", stripped))
    question_marks = stripped.count("?")
    bullet_lines = len(re.findall(r"(?m)^\s*(?:[-*]|\d+\.)\s+", stripped))
    tech_operators = len(
        re.findall(
            r"\b(?:how|why|compare|vs|versus|architecture|design|fix|optimize|configure|self-host|ha|failover|security|audit)\b",
            stripped,
            re.IGNORECASE,
        )
    )

    complexity = (
        min(wc / 35.0, 5.0)
        + (2.2 if has_code_or_log else 0.0)
        + min(bullet_lines * 0.5, 2.0)
        + min(tech_operators * 0.6, 2.4)
        + min(question_marks * 0.4, 1.2)
    )

    archetype = "custom_instructed" if custom_instructions else detect_archetype(stripped)
    topology = "custom_instructed" if custom_instructions else detect_topology(stripped, archetype)
    depth_pref = getattr(config, "depth", "auto")
    max_cap = getattr(config, "max_tokens", 500)
    if custom_instructions:
        max_cap = max(max_cap, 560)
    elif topology == "persona_character":
        max_cap = max(max_cap, 520)
    elif topology in {"compare_curate", "writing_editing"}:
        max_cap = min(max_cap, 340)

    if depth_pref == "compact":
        tier, budget = "compact", min(260, max_cap)
    elif depth_pref == "standard":
        tier, budget = "standard", min(400, max_cap)
    elif depth_pref == "deep" or custom_instructions or topology == "persona_character":
        tier, budget = "deep", max_cap
    else:
        if complexity < 2.2 and wc < 18:
            tier, budget = "standard", min(340, max_cap)
        elif complexity >= 3.5 or wc >= 50 or has_code_or_log:
            tier, budget = "deep", max_cap
        else:
            tier, budget = "standard", min(380, max_cap)

    return PromptClassification(
        skip=False,
        skip_reason="",
        tier=tier,
        archetype=archetype,
        token_budget=budget,
        complexity_score=round(complexity, 2),
        topology=topology,
    )
