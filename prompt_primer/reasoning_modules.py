"""Universal Self-Discover Reasoning Modules & Adaptive Priming Regime Estimator (v1.0).

Grounded in peer-reviewed arXiv & Hugging Face research:
- Self-Discover (Zhou et al., NeurIPS 2024, arXiv:2402.03620): dynamically SELECT, ADAPT,
  and COMPOSE atomic domain-agnostic reasoning modules into a task-specific reasoning structure.
- Step-Back Prompting (Zheng et al., ICLR 2024, arXiv:2310.06117): abstract governing first
  principles before concrete execution.
- Chain-of-Verification / CoVe (Dhuliawala et al., ACL 2024, arXiv:2309.11495): synthesize
  falsifiable pre-flight verification probes to catch hallucinations and silent omissions.
- Implicit MLP In-Context Weight Updates (2025/2026) & Revisiting LLMs as Context Engineers (2026):
  calibrate priming density (`micro` | `standard` | `deep`) by task entropy and interaction
  complexity to maximize implicit ΔW_MLP signal-to-noise without bloating simple tasks.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .precision import HardConstraints, extract_hard_constraints, strip_code_and_log_payloads
from .semantic_graph import phrase_information_content as phrase_ic


@dataclass(frozen=True)
class ReasoningModule:
    key: str
    title: str
    directive: str


# 18 domain-agnostic atomic reasoning modules spanning engineering, science, math,
# medicine, law, finance, strategy, writing, persona simulation, and multi-tool agents.
REASONING_MODULES: dict[str, ReasoningModule] = {
    "first_principles_abstraction": ReasoningModule(
        key="first_principles_abstraction",
        title="First-Principles Abstraction (Step-Back)",
        directive="Abstract the governing domain law, conservation law, or structural mechanism before concrete tactics.",
    ),
    "causal_isolation": ReasoningModule(
        key="causal_isolation",
        title="Causal Chain Isolation",
        directive="Trace symptoms backward to the earliest causal layer before proposing fixes or mitigations.",
    ),
    "state_invariant_modeling": ReasoningModule(
        key="state_invariant_modeling",
        title="State & Invariant Modeling",
        directive="Enforce legal state transitions and core invariants independently of surface UI or phrasing.",
    ),
    "boundary_edge_enumeration": ReasoningModule(
        key="boundary_edge_enumeration",
        title="Boundary & Edge-Case Stress-Test",
        directive="Audit zero, empty, extreme, off-by-one, half-open [start, end), and concurrent boundary conditions.",
    ),
    "adversarial_critique": ReasoningModule(
        key="adversarial_critique",
        title="Adversarial Failure-Mode Critique",
        directive="Identify the most plausible subtle flaw a rushed response would introduce and block it upfront.",
    ),
    "counterfactual_falsification": ReasoningModule(
        key="counterfactual_falsification",
        title="Counterfactual Verification (CoVe)",
        directive="Formulate falsifiable yes/no verification questions that expose hidden contradictions before finalizing.",
    ),
    "dependency_decomposition": ReasoningModule(
        key="dependency_decomposition",
        title="Layered Dependency Decomposition",
        directive="Lock shared schemas, definitions, and interfaces first; build and verify dependent layers in order.",
    ),
    "tradeoff_decision_matrix": ReasoningModule(
        key="tradeoff_decision_matrix",
        title="Constraint-Weighted Tradeoff Ranking",
        directive="Evaluate alternatives against explicit constraints, failure modes, and reversibility; recommend decisively.",
    ),
    "uncertainty_epistemic_calibration": ReasoningModule(
        key="uncertainty_epistemic_calibration",
        title="Epistemic & Assumption Calibration",
        directive="Separate verified facts, unstated platform/jurisdiction unknowns, and version-dependent claims explicitly.",
    ),
    "quantitative_dimensional_check": ReasoningModule(
        key="quantitative_dimensional_check",
        title="Quantitative & Dimensional Sanity Check",
        directive="Verify units, scaling bounds, headroom/capacity math, and order-of-magnitude consistency.",
    ),
    "formal_proof_rigor": ReasoningModule(
        key="formal_proof_rigor",
        title="Formal Proof & Counterexample Rigor",
        directive="State exact hypotheses, quantifiers, logical steps, and boundary counterexamples without hand-waving.",
    ),
    "diegetic_voice_subtext": ReasoningModule(
        key="diegetic_voice_subtext",
        title="Diegetic Voice, Subtext & Knowledge Horizon",
        directive="Ground speech in lived craft lexicon, psychological friction, and strict in-world knowledge limits.",
    ),
    "stakeholder_incentive_analysis": ReasoningModule(
        key="stakeholder_incentive_analysis",
        title="Incentive & Second-Order Modeling",
        directive="Model stakeholder incentives, leverage/BATNA, asymmetric information, and second-order consequences.",
    ),
    "regulatory_risk_compliance": ReasoningModule(
        key="regulatory_risk_compliance",
        title="Risk, Liability & Exclusion Audit",
        directive="Surface high-impact exclusions, compliance boundaries, and missing disclosures without fabricating citations.",
    ),
    "empirical_verification_design": ReasoningModule(
        key="empirical_verification_design",
        title="Minimal Empirical Verification",
        directive="Design the sharpest reproducible check, probe, or measurement that proves the output actually works.",
    ),
    "schema_contract_alignment": ReasoningModule(
        key="schema_contract_alignment",
        title="Strict Schema & Contract Alignment",
        directive="Honor exact output syntax, counts, escaping, and negative exclusions verbatim.",
    ),
    "lifecycle_resource_hygiene": ReasoningModule(
        key="lifecycle_resource_hygiene",
        title="Lifecycle, Cancellation & Cleanup Hygiene",
        directive="Guard async cancellation, resource teardown, timeouts, and idempotent retries across restarts.",
    ),
    "audience_clarity_compression": ReasoningModule(
        key="audience_clarity_compression",
        title="Clarity & Proportional Compression",
        directive="Match depth and register strictly to the user's scope so domain rigor never sacrifices clarity.",
    ),
}

# Structural domain-agnostic signal detectors (no static stopword tables; safe word boundaries)
_QUANT_RE = re.compile(
    r"(?:(?<!\w)\d+(?:\.\d+)?\s*(?:%|ms|hz|khz|mb|gb|tb|usd|mg|ml|kg|db|fps|px|bps)(?=\s|$|[,.;:)?!\"'`/])|"
    r"\$\s*\d+(?:\.\d+)?|"
    r"\b(?:budget|roi|latency|throughput|capacity|probability|variance|derivative|integral|matrix|rate|ratio)\b)",
    re.I,
)
_PROOF_RE = re.compile(
    r"\b(?:prove|proof|theorem|lemma|induction|contradiction|bijection|asymptotic|big-o|time\s+complexity|convergence|upper\s+bound|lower\s+bound|iff|eigenvalue\w*|graph\s+theory)\b",
    re.I,
)
_RISK_LEGAL_MED_RE = re.compile(
    r"\b(?:contract|clause|liability|indemnif\w*|gdpr|hipaa|compliance|statute|jurisdiction|diagnosis|triage|differential|contraindicat\w*|dosage|clinical|patient|osce|symptom\w*|fiduciary|audit|tax|regulatory|malpractice)\b",
    re.I,
)
_STRATEGY_NEG_RE = re.compile(
    r"\b(?:negotiat\w*|stakeholder\w*|pricing|market|strategy|roadmap|compete|positioning|incentive\w*|trade-?off\w*|recommend\w*|compare|versus|decision|migrate|evaluate)\b|\bvs\.?(?=\s|$)",
    re.I,
)
_CAUSAL_DEBUG_RE = re.compile(
    r"\b(?:bug|error|fail\w*|crash\w*|hang\w*|timeout|memory\s+leak|fd\s+leak|resource\s+leak|broken|fix|debug\w*|diagnos\w*|investigat\w*|root\s+cause|forensic|stack\s*trace|flaky\s+test|race\s+condition|deadlock)\b",
    re.I,
)
_BUILD_ARCH_RE = re.compile(
    r"\b(?:scaffold|architect\w*|web\s*app|html5|canvas|sqlite|http\s+server|cli\s+tool|codebase|microservice|data\s+pipeline|compiler|game\s+engine|svg|rest\s+api)\b",
    re.I,
)
_ASYNC_LIFECYCLE_RE = re.compile(
    r"(?:\b(?:async(?:io)?|websocket|worker\s+(?:pool|queue|thread|process)|job\s+queue|message\s+queue|async\s+cancel\w*|cancellation\s+token|concurrent|thread\s*(?:safe|pool)|mutex|busy_timeout|flock|wal\s+mode|graceful\s+shutdown|idempoten\w*|ephemeral\s+port)\b|(?<!\w)--port\s+0\b)",
    re.I,
)


@dataclass
class PrimingRegime:
    regime: str  # "micro" | "standard" | "deep"
    token_budget: int
    subspace_cap: int
    invariant_cap: int
    probe_cap: int
    underspec_score: float
    selected_modules: list[ReasoningModule]

    def format_for_compiler(self) -> str:
        lines = [
            f"Priming regime: {self.regime} (target <= {self.token_budget} tok; "
            f"{self.subspace_cap} subspaces, {self.invariant_cap} invariants, {self.probe_cap} CoVe probes)"
        ]
        lines.append("<self_discover_modules>")
        for mod in self.selected_modules:
            lines.append(f"- {mod.title}: {mod.directive}")
        lines.append("</self_discover_modules>")
        return "\n".join(lines)


def select_reasoning_modules(
    prompt: str | None,
    topology: str,
    archetype: str,
    hc: HardConstraints | None,
) -> list[ReasoningModule]:
    """Dynamically SELECT 3-4 atomic Self-Discover reasoning modules for ANY scenario."""
    raw = str(prompt or "")
    instr = strip_code_and_log_payloads(raw)
    hc = hc or extract_hard_constraints(raw)
    scores: dict[str, float] = {k: 0.0 for k in REASONING_MODULES}

    is_persona = topology == "persona_character" or archetype == "character_persona_simulation"

    # Universal baseline: Step-Back + CoVe + Adversarial Critique
    scores["first_principles_abstraction"] += 2.2
    scores["counterfactual_falsification"] += 2.0
    scores["adversarial_critique"] += 1.6

    # Topology-driven selection
    if is_persona:
        scores["diegetic_voice_subtext"] += 5.0
        scores["state_invariant_modeling"] += 2.6
        scores["schema_contract_alignment"] += 2.4
        scores["uncertainty_epistemic_calibration"] += 1.5
    elif topology == "monumental_artifact" or hc.full_runnable_artifact:
        scores["state_invariant_modeling"] += 4.2
        scores["boundary_edge_enumeration"] += 3.6
        scores["lifecycle_resource_hygiene"] += 3.2
        scores["schema_contract_alignment"] += 2.8
    elif topology == "agentic_multitool_mission" or hc.multitool_repo_mission:
        scores["dependency_decomposition"] += 4.5
        scores["empirical_verification_design"] += 4.2
        scores["boundary_edge_enumeration"] += 3.0
        scores["lifecycle_resource_hygiene"] += 2.8
    elif topology == "debug_ops":
        scores["causal_isolation"] += 4.5
        scores["empirical_verification_design"] += 3.8
        scores["uncertainty_epistemic_calibration"] += 2.8
    elif topology == "compare_curate":
        scores["tradeoff_decision_matrix"] += 4.5
        scores["uncertainty_epistemic_calibration"] += 2.6
        scores["audience_clarity_compression"] += 2.4
    elif topology == "math_algo_proof":
        scores["formal_proof_rigor"] += 4.8
        scores["boundary_edge_enumeration"] += 3.4
        scores["quantitative_dimensional_check"] += 3.0
    elif topology == "cognitive_stance":
        scores["adversarial_critique"] += 3.8
        scores["stakeholder_incentive_analysis"] += 3.2
        scores["audience_clarity_compression"] += 2.6
    elif topology == "writing_editing":
        scores["audience_clarity_compression"] += 4.5
        scores["schema_contract_alignment"] += 3.0
    elif topology == "research_strategy":
        scores["stakeholder_incentive_analysis"] += 3.6
        scores["tradeoff_decision_matrix"] += 3.4
        scores["uncertainty_epistemic_calibration"] += 3.0

    # Cross-domain content signals (fires even on unseen / non-software domains)
    if _QUANT_RE.search(instr):
        scores["quantitative_dimensional_check"] += 2.8
    if _PROOF_RE.search(instr):
        scores["formal_proof_rigor"] += 3.0
    if _RISK_LEGAL_MED_RE.search(instr):
        scores["regulatory_risk_compliance"] += 3.8
        scores["uncertainty_epistemic_calibration"] += 2.4
    if _STRATEGY_NEG_RE.search(instr):
        scores["tradeoff_decision_matrix"] += 2.5
        scores["stakeholder_incentive_analysis"] += 2.5
    if _CAUSAL_DEBUG_RE.search(instr):
        scores["causal_isolation"] += 2.8
        scores["empirical_verification_design"] += 2.2
    if _BUILD_ARCH_RE.search(instr):
        scores["state_invariant_modeling"] += 2.2
        scores["boundary_edge_enumeration"] += 2.0
    if _ASYNC_LIFECYCLE_RE.search(instr):
        scores["lifecycle_resource_hygiene"] += 2.6
    if hc.is_surgical or hc.required_literals or hc.json_only or hc.max_sentences or hc.single_command_only:
        scores["schema_contract_alignment"] += 2.6
        scores["audience_clarity_compression"] += 2.2

    ranked = [k for k, _ in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))]
    top_n = 3 if hc.is_surgical else 4
    chosen: list[str] = []

    # Guarantee universal Step-Back + CoVe anchors are never starved in non-persona mode
    if not is_persona:
        chosen.append("first_principles_abstraction")
        chosen.append("counterfactual_falsification")

    for k in ranked:
        if k not in chosen:
            chosen.append(k)
        if len(chosen) >= top_n:
            break

    return [REASONING_MODULES[k] for k in chosen[:top_n]]


def estimate_priming_regime(
    prompt: str | None,
    topology: str,
    archetype: str,
    hc: HardConstraints | None,
    tier: str = "standard",
    kg_concept_count: int = 0,
) -> PrimingRegime:
    """Calibrate priming density (`micro` | `persona` | `standard` | `deep`) for high implicit-MLP SNR."""
    raw = str(prompt or "")
    instr = strip_code_and_log_payloads(raw)
    hc = hc or extract_hard_constraints(raw)
    words = instr.split()
    n_words = len(words)
    clause_breaks = len(re.findall(r"(?:[;\n]|(?:\b(?:and|but|while|without|except|must|never|only)\b))", instr, re.I))
    info_ic = phrase_ic(" ".join(words[:40])) if words else 0.0

    is_persona = topology == "persona_character" or archetype == "character_persona_simulation"
    complexity = 0.0
    if hc.full_runnable_artifact or hc.multitool_repo_mission or topology in {"monumental_artifact", "agentic_multitool_mission"}:
        complexity += 0.55
    if is_persona:
        complexity += 0.35
    complexity += min(0.25, clause_breaks * 0.03)
    complexity += min(0.15, kg_concept_count * 0.015)
    if 0 < n_words <= 14 and info_ic < 0.45:
        complexity += 0.25
    if hc.is_surgical and not (hc.full_runnable_artifact or hc.multitool_repo_mission):
        complexity = min(complexity, 0.28)
    complexity = min(1.0, max(0.0, complexity))

    mods = select_reasoning_modules(instr, topology, archetype, hc)

    if is_persona:
        return PrimingRegime(
            regime="micro" if (tier == "compact" or hc.is_surgical) else "persona",
            token_budget=180 if (tier == "compact" or hc.is_surgical) else 220,
            subspace_cap=2,
            invariant_cap=2 if (tier == "compact" or hc.is_surgical) else 3,
            probe_cap=1 if (tier == "compact" or hc.is_surgical) else 2,
            underspec_score=round(complexity, 3),
            selected_modules=mods[:3],
        )
    if tier == "compact" or hc.is_surgical:
        return PrimingRegime(
            regime="micro",
            token_budget=180,
            subspace_cap=2,
            invariant_cap=2,
            probe_cap=1,
            underspec_score=round(complexity, 3),
            selected_modules=mods[:3],
        )
    if tier == "deep" or complexity >= 0.52:
        return PrimingRegime(
            regime="deep",
            token_budget=470,
            subspace_cap=3,
            invariant_cap=4,
            probe_cap=3,
            underspec_score=round(complexity, 3),
            selected_modules=mods[:4],
        )
    return PrimingRegime(
        regime="standard",
        token_budget=320,
        subspace_cap=3,
        invariant_cap=3,
        probe_cap=2,
        underspec_score=round(complexity, 3),
        selected_modules=mods[:4],
    )
