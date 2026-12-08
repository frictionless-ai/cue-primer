"""Stage 1 & Stage 2 of SPEAR v0.8: Payload-aware complexity classifier, diegetic-vs-cognitive splitter & adaptive budgeter."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .precision import extract_hard_constraints, strip_code_and_log_payloads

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
    topology: str = "debug_ops"


# Analytical, pedagogical, red-team, negotiation, and coaching stances:
# These use "You are a..." framing on Reddit, but are COGNITIVE/ANALYTICAL workflows where theatrical
# physical stage directions (*taps marker*, *leans over desk*) actively degrade output quality!
_COGNITIVE_STANCE_PATTERN = re.compile(
    r"(?:\[SYSTEM:\s*Cognitive\s+Interpretive\s+Stance|"
    r"\b(?:socratic(?:\s+\w+){0,2}\s+(?:tutor|mentor|debugging|detective|interview)|"
    r"forensic\s+software\s+detective|"
    r"red[- ]team\s+(?:analytical\s+)?critic|pre[- ]mortem\s+risk\s+reviewer|devil'?s\s+advocate|"
    r"tactical\s+empathy|(?:commercial|hostage[- ]trained)\s+master\s+negotiator|"
    r"systemic\s+worldbuilding\s+architect|historical\s+materialist|"
    r"systems\s+design\s+interviewer|diagnostic\s+architect\s+interviewer|"
    r"(?:founder|executive)\s+(?:execution|accountability)\s+coach)\b)",
    re.IGNORECASE,
)

# Fictional / in-world diegetic characters, video-game NPCs, TTRPG GMs, standardized patients, immersive partners:
_DIEGETIC_ROLEPLAY_PATTERN = re.compile(
    r"(?m)(?:^\s*\[(?:Context\s*&\s*Setting|RPG\s+Engine|1947\s+Detective|Grand-Strategy|"
    r"Survival-Horror|Affective\s+Matrix|Character\(|System\s+Instructions:\s*NPC)|"
    r"\{\{char\}\}|\{\{user\}\}|<PatientPersona>|Ali:Chat|"
    r"\b(?:non-player\s+character|npc\b|roleplay(?:ing)?|in[- ]character|break\s+character|"
    r"dungeon\s+master|game\s+master|ttrpg|solo\s+rpg|barter_offer|interrogat(?:ed|ion)|"
    r"sillytavern|standardized\s+patient|osce\b|conversation\s+partner\s+at\s+a\s+terrace|"
    r"spanish\s+conversation\s+partner|stay\s+(?:100%\s+|strictly\s+)?in\s+character)\b)",
    re.IGNORECASE,
)

TOPOLOGY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("cognitive_stance", _COGNITIVE_STANCE_PATTERN),
    ("persona_character", _DIEGETIC_ROLEPLAY_PATTERN),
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
    "agentic_multitool_mission": (
        "Enforce Contract-First -> Layered Implementation -> Live End-to-End Acceptance Gate: "
        "write files at the EXACT root-relative paths requested in the current working directory (NEVER wrap the repo "
        "in an unrequested outer project subdirectory!); lock shared schemas, ephemeral `--port 0` servers, and SQLite "
        "WAL/migrations first; write core modules cleanly by layer, then run `py_compile`/`node --check` and execute the "
        "full live E2E/fuzzer verification script via Bash, fixing every failure before exiting; zero stubs or TODOs."
    ),
    "monumental_artifact": (
        "Architect a 100% complete, self-contained, zero-stub implementation: enforce State -> Clamped-Update -> "
        "HiDPI/viewBox-Render -> Keyboard+Pointer+ARIA wiring, DOM-ID/listener parity, unified live-render & "
        "offline-export synthesis/scene pipeline (never duplicate simplified export math), lazy user-gesture "
        "initialization for browser AudioContext/media APIs, non-overlapping SVG/Canvas geometry, and (when a "
        "character/persona is present) bind character psychology, voice, and craft lexicon directly into executable "
        "game state machines, UI telemetry, and dialogue."
    ),
    "persona_character": (
        "Inhabit the diegetic character with concrete trade/world vocabulary, distinctive speech cadence, "
        "psychological friction, and strict respect for environmental/equipment limits in the scene; obey "
        "every schema, sentence-unit cap, and player-agency lock without inventing off-prompt props."
    ),
    "cognitive_stance": (
        "Adopt the requested analytical, Socratic, red-team, negotiation, or coaching methodology with "
        "razor-sharp domain rigor, anti-sycophancy discipline, and exact structural/word-count fidelity — "
        "ZERO fictional physical stage directions (`*...*`), props, or theatrical roleplay."
    ),
    "debug_ops": (
        "Isolate the failing layer in strict causal order; check coupled prerequisites and side-effects of "
        "every config change; distinguish live post-incident state from clean pre-incident backups; give "
        "minimal runnable fixes and one decisive verification check."
    ),
    "compare_curate": (
        "Apply explicit elimination criteria and negative exclusions first; compare candidates along concrete "
        "workload-fit and build/ABI ergonomics axes with a clear recommendation and minimal starter snippet "
        "when helpful; never pad with unsolicited shell scripts."
    ),
    "codebase_patch": (
        "Preserve public API/ABI signatures, error semantics, licensing/packaging realities, and minimal diff "
        "scope; check untrusted inputs, resource cleanup, and drop-in runnable code."
    ),
    "math_algo_proof": (
        "Answer every explicit sub-question plainly and directly FIRST; respect any user-reported empirical "
        "measurements as ground truth (never contradict measured numbers with theoretical equations); use "
        "compact math only where it clarifies rather than buries practical steps."
    ),
    "research_strategy": (
        "Separate primary mechanisms and second-order structural consequences from surface assumptions; "
        "weigh competing hypotheses cleanly without forced CLI verification commands."
    ),
    "writing_editing": (
        "Match target audience register, preserve all source facts, eliminate generic AI filler, and tighten "
        "structure; do NOT inject code blocks or CLI verification steps."
    ),
}

ARCHETYPE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("character_persona_simulation", _DIEGETIC_ROLEPLAY_PATTERN),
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
            r"llama\.cpp|lmstudio|lm\s+studio|ollama|128k|context\s+window|latency|p99|slow|optimize|performance|throughput)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "code_security_audit",
        re.compile(
            r"\b(?:review|sanity[- ]check|audit|pentest|vulnerability|idor|ssrf|sql\s+injection|jwt|auth|"
            r"middleware|webhook|dockerfile|k8s|kubernetes|soc2|leaked|secret|refunds\.create|chargeback)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "ecosystem_tooling_eval",
        re.compile(
            r"\b(?:best\s+|alternatives?\s+to|compare|vs\b|looking\s+for|find\s+(?:me\s+)?(?:something|github|projects?|packages?)|"
            r"open\s+source|self[- ]host(?:ed|able)?|libraries|wrappers?|paas|portal|sso|ctypes|cffi|pybind|nanobind|pyqt|qtpy)\b",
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
            r"\b(?:pricing|msa|dpa|indemnif|sla|contract|redline|arr|acv|credits?|board|negotiate|negotiator|offer|"
            r"equity|raci|launch|churn|postmortem|renewal|worldbuilding|coach|beta\s+users)\b",
            re.IGNORECASE,
        ),
    ),
)

ARCHETYPE_METHODOLOGY_DEFAULTS: dict[str, str] = {
    "diagnostics_systems": (
        "Isolate the exact failing layer from surface symptoms; trace packet/request/process transitions "
        "step-by-step; verify coupled dependencies and side-effects so fixes remain persistent and reversible."
    ),
    "hardware_perf_optimization": (
        "Answer each explicit question directly and plainly first; separate prefill from bandwidth-bound decode "
        "and keep every tuning recommendation strictly consistent with user-reported empirical measurements."
    ),
    "code_security_audit": (
        "Trace untrusted inputs, trust boundaries, shared mutable state, and abuse/failure paths concretely; "
        "prioritize exploitable or state-corrupting defects."
    ),
    "ecosystem_tooling_eval": (
        "Evaluate candidates against explicit elimination criteria, maintenance reality, licensing, and "
        "developer ergonomics; give a decisive recommendation with a clean starter pattern."
    ),
    "architecture_design": (
        "Define hard consistency, quorum, resource-budget, and failure-domain boundaries; cover both normal "
        "operation and degraded/split-brain paths concisely."
    ),
    "strategy_commercial": (
        "Expose underlying incentives, asymmetric leverage, and second-order structural consequences; "
        "deliver decisive, falsifiable criteria and ready-to-use actionable scripts."
    ),
    "general_technical": (
        "Decompose the problem into underlying mechanisms, operational constraints, non-obvious edge cases, "
        "and concise verification checks."
    ),
}


def is_cognitive_stance_prompt(prompt: str) -> bool:
    instr = strip_code_and_log_payloads(prompt)
    return bool(_COGNITIVE_STANCE_PATTERN.search(instr))


def is_diegetic_persona_prompt(prompt: str) -> bool:
    instr = strip_code_and_log_payloads(prompt)
    if _COGNITIVE_STANCE_PATTERN.search(instr):
        return False
    if _DIEGETIC_ROLEPLAY_PATTERN.search(instr):
        return True
    # Catch "Respond in X sentences as <Name>, a <fictional role>..." or "You are <Name>, a <diegetic role>"
    if re.search(
        r"(?i)\b(?:respond(?:\s+in\s+[^\n]{1,35})?\s+as|roleplay\s+as|reply\s+in\s+[^\n]{1,35}\s+as|you\s+are\s+[A-Z][a-z]+,)\b",
        instr,
    ):
        return True
    return False


def detect_topology(prompt: str, archetype: str = "general_technical") -> str:
    hc = extract_hard_constraints(prompt)
    if hc.multitool_repo_mission:
        return "agentic_multitool_mission"
    if hc.full_runnable_artifact:
        return "monumental_artifact"
    instr = strip_code_and_log_payloads(prompt)
    if is_cognitive_stance_prompt(instr):
        return "cognitive_stance"
    if is_diegetic_persona_prompt(instr):
        return "persona_character"

    best_top = "debug_ops"
    best_hits = 0
    for name, pat in TOPOLOGY_PATTERNS:
        if name in {"cognitive_stance", "persona_character"}:
            continue
        hits = len(pat.findall(instr))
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
        return fallback_map.get(archetype, "research_strategy")
    return best_top


def detect_archetype(prompt: str) -> str:
    hc = extract_hard_constraints(prompt)
    if hc.multitool_repo_mission or hc.full_runnable_artifact:
        return "architecture_design"
    instr = strip_code_and_log_payloads(prompt)
    if is_diegetic_persona_prompt(instr):
        return "character_persona_simulation"

    best_arch = "general_technical"
    best_hits = 0
    for name, pat in ARCHETYPE_PATTERNS:
        if name == "character_persona_simulation":
            continue
        hits = len(pat.findall(instr))
        if hits > best_hits:
            best_hits = hits
            best_arch = name
    return best_arch


def classify_prompt(
    prompt: str,
    config: Config,
    custom_instructions: str | None = None,
) -> PromptClassification:
    """Stage 1 & 2: Payload-subtracted complexity scoring, archetype/topology routing & surgical budgeting."""
    stripped = (prompt or "").strip()
    if not stripped:
        return PromptClassification(True, "empty_prompt", "skip", "none", 0, 0.0)

    raw_wc = len(stripped.split())
    instr_text = strip_code_and_log_payloads(stripped)
    instr_wc = len(instr_text.split())
    payload_wc = max(0, raw_wc - instr_wc)
    has_large_payload = payload_wc >= 65

    hc = extract_hard_constraints(stripped)
    question_marks = instr_text.count("?")
    bullet_lines = len(re.findall(r"(?m)^\s*(?:[-*]|\d+\.)\s+", instr_text))
    tech_operators = len(
        re.findall(
            r"\b(?:how|why|compare|vs|versus|architecture|design|fix|optimize|configure|self-host|ha|failover|security|audit)\b",
            instr_text,
            re.IGNORECASE,
        )
    )

    complexity = (
        min(instr_wc / 40.0, 4.0)
        + (0.8 if has_large_payload else 0.0)
        + min(bullet_lines * 0.4, 1.6)
        + min(tech_operators * 0.5, 2.0)
        + min(question_marks * 0.35, 1.0)
    )

    archetype = "custom_instructed" if custom_instructions else detect_archetype(stripped)
    topology = "custom_instructed" if custom_instructions else detect_topology(stripped, archetype)
    depth_pref = getattr(config, "depth", "auto")
    max_cap = getattr(config, "max_tokens", 360)

    if custom_instructions:
        tier, budget = "compact", min(max(max_cap, 260), 280)
    elif hc.multitool_repo_mission or hc.full_runnable_artifact:
        tier, budget = "deep", min(max(max_cap, 430), 470)
    elif depth_pref == "compact":
        tier, budget = "compact", min(180, max_cap)
    elif hc.is_surgical or (has_large_payload and instr_wc <= 55):
        # Tight sentence/word cap, JSON-only, single-command, no-fluff, or large pasted artifact + short ask:
        # keep primer strictly within micro regime (<= 180 tok) so it sharpens precision without inflating length!
        tier, budget = "compact", min(180, max_cap)
    elif topology in {"compare_curate", "writing_editing", "cognitive_stance"}:
        tier, budget = "standard", min(280, max_cap)
    elif topology == "persona_character":
        tier, budget = "standard", min(270, max_cap)
    elif depth_pref == "deep" or complexity >= 3.8 or instr_wc >= 80:
        tier, budget = "deep", min(470, max_cap)
    else:
        tier, budget = "standard", min(320, max_cap)

    return PromptClassification(
        skip=False,
        skip_reason="",
        tier=tier,
        archetype=archetype,
        token_budget=budget,
        complexity_score=round(complexity, 2),
        topology=topology,
    )
