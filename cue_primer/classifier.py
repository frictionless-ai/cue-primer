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


ARCHETYPE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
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


def detect_archetype(prompt: str) -> str:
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
    depth_pref = getattr(config, "depth", "auto")
    max_cap = getattr(config, "max_tokens", 600)
    if custom_instructions:
        max_cap = max(max_cap, 560)

    if depth_pref == "compact":
        tier, budget = "compact", min(320, max_cap)
    elif depth_pref == "standard":
        tier, budget = "standard", min(480, max_cap)
    elif depth_pref == "deep" or custom_instructions:
        tier, budget = "deep", max_cap
    else:
        if complexity < 2.2 and wc < 18:
            tier, budget = "standard", min(480, max_cap)
        elif complexity >= 3.5 or wc >= 50 or has_code_or_log:
            tier, budget = "deep", max_cap
        else:
            tier, budget = "standard", min(500, max_cap)

    return PromptClassification(
        skip=False,
        skip_reason="",
        tier=tier,
        archetype=archetype,
        token_budget=budget,
        complexity_score=round(complexity, 2),
    )
