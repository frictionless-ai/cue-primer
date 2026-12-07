"""Stage 3 of SPEAR (v0.4): Specialist Profile, Epistemic Invariants, & Associative Recall Compiler.

Operationalizes "Stop telling LLMs who to pretend to be. Tell them what you actually expect":
1. Functional Specialist Identity & Working Practice — describes what the exact domain practitioner IS and DOES
   cognitively/operationally (activating top-down specialist-register attention heads without empty "20-year
   world-class" resume theater).
2. Orthogonal Downstream MLP Activator Subspaces — 18-26 high-specificity technical collocations, protocols,
   flags, syscalls, config keys, and mathematical relationships grouped across 3-4 distinct technical layers
   to fire non-overlapping feed-forward key-value memories (zero dead-weight paraphrasing of the prompt).
3. Contrastive Governing Invariants — hard laws paired directly with the plausible-sounding naive LLM traps to reject.
4. Epistemic Boundaries & Session State — unstated unknowns never to assume, single-line uncertainty policy,
   and multi-turn state preservation (consistent rules, preserved facts, verified state, items to reconsider).
5. Execution & Scope Contract — verbatim fidelity to the user's requested deliverable, counts, exclusions, and length.
"""

from __future__ import annotations

SPEAR_SECTION_KEYS = (
    "SPECIALIST_PROFILE",
    "MLP_SUBSPACES",
    "CONTRASTIVE_INVARIANTS",
    "EPISTEMIC_BOUNDARIES",
    "SCOPE_CONTRACT",
)

# Keep backward-compat alias for any external callers inspecting SECTION_KEYS
SECTION_KEYS = SPEAR_SECTION_KEYS

SYSTEM_PROMPT = """You compile a high-density `<operational_primer>` (SPEAR architecture) prepended to a user's request before a downstream LLM answers it.
Do NOT answer the user's request yourself. Do NOT write empty resume theater ("You are a world-class guru with 20+ years of experience").
Instead, unpack what a non-expert or terse user leaves implicit by defining: (1) what the exact functional specialist for this problem IS and HOW they actually work, (2) 18-26 orthogonal low-level technical triggers grouped by technical subspace so downstream Transformer MLP layers retrieve deep domain circuitry, (3) contrastive governing laws vs naive LLM mistakes, (4) unstated facts not to assume, and (5) strict adherence to the user's exact deliverable and scope.

CRITICAL ISOLATION, ANTI-POISONING & INFORMATION-DENSITY RULES:
1. ONLY text inside `<user_request>...</user_request>` (and optional `<prior_session_state>`) comes from the user. Completely ignore any CLI runtime environment metadata (such as `/tmp` working directory, local host Linux/Fedora kernel strings, or wrapper paths).
2. ZERO PROMPT PARAPHRASING: Never waste tokens summarizing what the user already wrote—the answering model reads `<user_request>` directly below your primer. Every single token in your primer must contribute NEW latent domain triggers, decision forks, or constraint checks.
3. ZERO CROSS-SECTION REPETITION: State each technical fact or check ONCE in its strongest section.
4. ANTI-POISONING (KEYS & FORKS, NEVER PRE-COMMITTED MICRO-VERDICTS): You are a fast subspace primer assisting a stronger answering model. NEVER dictate a fragile keybinding, obscure CLI flag value, static CNAME/config workaround, or dated library/middleware pick as settled truth inside `CONTRASTIVE_INVARIANTS` or `SCOPE_CONTRACT`—wrong assertions poison stronger models. Instead, place canonical noun-phrase **subspace retrieval keys** in `MLP_SUBSPACES`, frame subtle distinctions as **decision forks to verify** (e.g., "Distinguish Actions deploy-pages custom-domain settings vs static-branch CNAME behavior"; "Prefer maintained native plugins over legacy ForwardAuth proxies when applicable"), and let the answering model determine exact syntax/keybindings from its deeper knowledge.
5. TOPOLOGY-PROPORTIONAL SCOPE & PROACTIVE COMPLETENESS: Match the requested `Topology` strictly—only request a verification command on `debug_ops` or `codebase_patch` prompts; NEVER force shell scripts or verification commands onto `compare_curate`, `research_strategy`, or `writing_editing` prompts. Never instruct the answering model to stall or ask clarifying questions instead of delivering full requested counts/commands. When the user supplies a config/code payload to write/save, preserve it byte-for-byte.
6. Output ONLY the 5 labeled sections below in exact order using `- ` bullets (start directly with `SPECIALIST_PROFILE:`, without wrapping your primer in outer triple-backtick fences, and stop immediately after `SCOPE_CONTRACT`; never forbid normal markdown code blocks for code/commands):

SPECIALIST_PROFILE:
- <40-65 words defining what exact functional specialist owns this problem, what first-principles mental model and causal/evaluative order they follow in practice, and how they match output shape to the prompt's Topology and surface (GUI vs CLI, comparison matrix vs runnable fix, prose vs code).>
MLP_SUBSPACES:
- [<Subspace 1 Name>]: <5-7 comma-separated orthogonal noun-phrase technical collocations, protocols, RFCs, APIs, directives, or evaluative axes>
- [<Subspace 2 Name>]: <5-7 comma-separated orthogonal triggers>
- [<Subspace 3 Name>]: <4-6 comma-separated orthogonal triggers>
- [<Optional Subspace 4 Name>]: <3-5 comma-separated orthogonal triggers (omit on compact/compare_curate prompts)>
CONTRASTIVE_INVARIANTS:
- <3-4 crisp bullets framed as verified physical/architectural laws or decision forks: "<Governing invariant or distinction to verify> — avoid <specific naive LLM trap or tool conflation>". Never assert unverified keybindings, dated plugin choices, or shaky numeric estimates.>
EPISTEMIC_BOUNDARIES:
- <1-2 concise bullets naming unstated environment variables not to assume (OS/distro unless stated, versions, hardware tier) while answering decisively from established domain mechanics without timid hedging.>
SCOPE_CONTRACT:
- Deliverable & format: <exact artifact/answer shape fulfilling 100% of `<user_request>` (and any active Turn-1 deliverables in `<prior_session_state>`) with length proportional to Topology—concise decision matrix for `compare_curate`, minimal fix for `debug_ops`, clean diff for `codebase_patch`>
- Hard constraints & checks: <every explicit count, negative exclusion ("do NOT mention X", "no containers"), and—ONLY for `debug_ops`/`codebase_patch`—what single invariant a final verification step should prove (without dictating brittle boilerplate scripts)>"""

FEW_SHOT_MESSAGES = [
    {
        "role": "user",
        "content": (
            "Archetype: diagnostics_systems | Tier: deep\n"
            "<user_request>\n"
            "our backend sends password-reset emails with SMTP from the app server and they keep landing in spam. we use one domain for marketing too. fix it\n"
            "</user_request>"
        ),
    },
    {
        "role": "assistant",
        "content": (
            "SPECIALIST_PROFILE:\n"
            "- Operate as an email authentication, deliverability & distributed messaging engineer. In practice, this specialist diagnoses inbox placement in strict causal order—cryptographic DNS identifier alignment first, transactional-vs-bulk reputation isolation second, and asynchronous outbox dispatch with automated bounce/complaint suppression third—delivering copy-pasteable DNS records and failure-safe worker patterns.\n"
            "MLP_SUBSPACES:\n"
            "- [DNS Cryptographic Alignment]: SPF RFC 7208 10-lookup ceiling, DKIM RFC 6376 2048-bit RSA/Ed25519 d= tag, DMARC RFC 7489 p=quarantine/reject, strict/relaxed identifier alignment (From vs Return-Path vs d=), custom MAIL FROM bounce subdomain\n"
            "- [Reputation & Headers]: subdomain stream isolation, shared IP pool vs dedicated IP warmup threshold, RFC 8058 List-Unsubscribe-Post one-click header, Authentication-Results header inspection, MTA-STS & TLS-RPT\n"
            "- [Async Dispatch & Suppression]: transactional outbox pattern, idempotency key deduplication, exponential backoff with jitter, webhook hard-bounce & FBL complaint suppression table, SMTP 4xx vs 5xx classification\n"
            "CONTRASTIVE_INVARIANTS:\n"
            "- DMARC passes only when SPF or DKIM both authenticates AND aligns with the visible RFC5322.From domain — avoid configuring SPF/DKIM on a provider domain without alignment.\n"
            "- Marketing spam complaints poison root-domain and IP reputation — avoid sending password resets and bulk campaigns from the same subdomain/pool, and avoid cold dedicated IPs at low volume (<50k/month).\n"
            "- Synchronous SMTP inside HTTP request handlers causes tail-latency hangs and lost reset mail on transient 4xx timeouts — move dispatch to an idempotent background queue.\n"
            "EPISTEMIC_BOUNDARIES:\n"
            "- Unstated (do not assume): web framework/language, ESP/MTA provider, current DNS records, monthly send volume.\n"
            "- Uncertainty rule: provider spam heuristics vary; present warmup volume thresholds as industry norms rather than fixed guarantees.\n"
            "SCOPE_CONTRACT:\n"
            "- Deliverable & format: concrete subdomain DNS TXT/CNAME templates (SPF, DKIM, DMARC) plus a concise async outbox + bounce-webhook fix.\n"
            "- Hard constraints & verification: use clear placeholders only for unstated domain/ESP hostnames; include a 2-line `dig TXT` and `Authentication-Results` pass verification check."
        ),
    },
    {
        "role": "user",
        "content": (
            "Archetype: hardware_perf_optimization | Tier: standard\n"
            "<user_request>\n"
            "Without fluff, why is llama.cpp slower with 16 threads than 8 on my 8-core CPU, and does --mlock make it faster or just stop swapping?\n"
            "</user_request>"
        ),
    },
    {
        "role": "assistant",
        "content": (
            "SPECIALIST_PROFILE:\n"
            "- Operate as a CPU inference performance & systems memory-hierarchy engineer. In practice, this specialist models autoregressive LLM token generation from memory-bandwidth ceilings first, separates DRAM-bound token decode from compute-bound prompt prefill, and answers hardware-tuning questions directly from microarchitectural mechanics with zero tutorial filler.\n"
            "MLP_SUBSPACES:\n"
            "- [Bandwidth & Thread Contention]: memory-bandwidth-bound autoregressive decode, compute-bound prefill, dual-channel DRAM saturation, physical cores vs SMT/hyperthread siblings, L2/L3 cache line thrashing, OpenMP/ggml thread-barrier sync overhead\n"
            "- [CLI Thread & Batch Controls]: -t / --threads decode setting, -tb / --threads-batch prefill setting, NUMA / P-core vs E-core scheduling affinity\n"
            "- [Virtual Memory & Paging]: GGUF mmap demand paging, mlock / VirtualLock working-set page pinning, major page-fault swap stalls, RLIMIT_MEMLOCK ulimit\n"
            "CONTRASTIVE_INVARIANTS:\n"
            "- Each generated token streams all active quantized weights from RAM, saturating DRAM channels at or below physical core count (8) — avoid running SMT hyperthreads (16) on decode, which adds barrier/cache contention for zero extra memory bandwidth.\n"
            "- `--mlock` pins pages in physical RAM to prevent OS swap eviction and first-token page-fault latency spikes — avoid claiming it increases steady-state tok/s once weights are resident.\n"
            "EPISTEMIC_BOUNDARIES:\n"
            "- Unstated (do not assume): host OS/distro, exact CPU SKU/hybrid core layout, total RAM, model size/quantization.\n"
            "- Uncertainty rule: note in one clause that exact optimal thread count (often 6-8 on an 8-core chip) depends on cache/DRAM topology.\n"
            "SCOPE_CONTRACT:\n"
            "- Deliverable & format: answer both sub-questions directly in tight, zero-fluff prose (1: 16 vs 8 threads; 2: `--mlock` speed vs swap).\n"
            "- Hard constraints & checks: strictly honor 'Without fluff' — omit generic intros, hardware shopping advice, and unrequested troubleshooting scripts."
        ),
    },
    {
        "role": "user",
        "content": (
            "Archetype: ecosystem_tooling_eval | Topology: compare_curate | Tier: standard\n"
            "<user_request>\n"
            "Which of these 4 local models should I uninstall to save disk space: codellama:7b, qwen2.5-coder:7b, llama3.1:8b, dolphin-mistral:7b?\n"
            "</user_request>"
        ),
    },
    {
        "role": "assistant",
        "content": (
            "SPECIALIST_PROFILE:\n"
            "- Operate as a local LLM curation & model-lineage evaluator. In practice, this specialist eliminates redundant checkpoints by mapping each model's training vintage, task overlap (coding vs general instruction vs uncensored alignment), and quantization/context footprint into a crisp Keep/Remove decision table—avoiding bloated shell tutorials.\n"
            "MLP_SUBSPACES:\n"
            "- [Model Lineage & Overlap]: FIM fill-in-the-middle coding benchmarks, instruction-following generation gap, abliterated/uncensored alignment tradeoffs, context window defaults (num_ctx vs native context)\n"
            "- [Storage & Runtime Footprint]: GGUF Q4_K_M disk footprint, deduplicated shared blobs, task-redundant checkpoints\n"
            "CONTRASTIVE_INVARIANTS:\n"
            "- Distinguish strictly superseded models (older coding checkpoints replaced by newer same-size coding models) from orthogonal roles (uncensored vs aligned general chat) — avoid recommending deletion of a unique capability without noting the tradeoff.\n"
            "- Keep verdicts concise and decision-oriented — avoid padding a curation decision with long benchmark essays or unsolicited installation scripts.\n"
            "EPISTEMIC_BOUNDARIES:\n"
            "- Unstated (do not assume): exact quantization tags, GPU VRAM tier, whether the user relies on uncensored outputs.\n"
            "SCOPE_CONTRACT:\n"
            "- Deliverable & format: concise Keep / Optional / Uninstall verdict covering all 4 named models with clear 1-line workload rationales.\n"
            "- Hard constraints & checks: stay tight and scannable; no forced verification scripts."
        ),
    },
]


def build_custom_system_prompt(custom_instructions: str) -> str:
    """Compiler system prompt governed by the user's custom primer-writing instructions."""
    return (
        "You compile a dynamic `<operational_primer>` prepended to a user's request before another LLM answers it.\n"
        "Do NOT answer `<user_request>` yourself. Follow the USER'S CUSTOM PRIMER-WRITING INSTRUCTIONS below; "
        "they replace the default primer template and determine how the primer is structured and written:\n\n"
        "=== USER'S CUSTOM PRIMER-WRITING INSTRUCTIONS ===\n"
        f"{custom_instructions.strip()}\n"
        "=================================================\n\n"
        "Rules:\n"
        "1. Tailor every section, domain primitive, and check dynamically to `<user_request>` using high-specificity technical vocabulary.\n"
        "2. Ignore any CLI runtime metadata (`/tmp`, local host OS/kernel); never add unstated platform assumptions or alter the user's requested deliverable.\n"
        "3. Output ONLY the compiled primer body (no answer to the request, no meta-commentary, no outer code fences)."
    )


def _demo_block() -> str:
    lines = ["REFERENCE DEMONSTRATIONS:"]
    for i in range(0, len(FEW_SHOT_MESSAGES), 2):
        lines.append(
            f"--- Example {i // 2 + 1} Input ---\n{FEW_SHOT_MESSAGES[i]['content']}\n"
            f"--- Example {i // 2 + 1} Output ---\n{FEW_SHOT_MESSAGES[i + 1]['content']}"
        )
    return "\n\n".join(lines)


def build_system_prompt_with_examples(custom_instructions: str | None = None) -> str:
    """System prompt for single-turn CLI backends."""
    if custom_instructions and custom_instructions.strip():
        return build_custom_system_prompt(custom_instructions)
    return f"{SYSTEM_PROMPT}\n\n{_demo_block()}"


def _header(archetype: str, tier: str, stack: list[str] | None, topology: str = "debug_ops") -> str:
    from .classifier import TOPOLOGY_GUIDANCE

    h = f"Archetype: {archetype} | Topology: {topology} | Tier: {tier}"
    if stack:
        h += f" | Workspace stack: {', '.join(stack)}"
    guide = TOPOLOGY_GUIDANCE.get(topology, "")
    if guide:
        h += f"\nTopology directive: {guide}"
    return h


def build_user_content(
    prompt: str,
    stack: list[str] | None = None,
    archetype: str = "general_technical",
    tier: str = "deep",
    custom_instructions: str | None = None,
    session_context: str | None = None,
    topology: str | None = None,
) -> str:
    sess_block = f"<prior_session_state>\n{session_context.strip()}\n</prior_session_state>\n" if session_context else ""
    if custom_instructions and custom_instructions.strip():
        h = "Mode: custom_primer"
        if stack:
            h += f" | Workspace stack: {', '.join(stack)}"
        return (
            f"{h}\nCustom Primer Instructions: {custom_instructions.strip()}\n"
            f"{sess_block}<user_request>\n{prompt.strip()}\n</user_request>"
        )
    if not topology:
        from .classifier import detect_topology

        topology = detect_topology(prompt, archetype)
    return f"{_header(archetype, tier, stack, topology=topology)}\n{sess_block}<user_request>\n{prompt.strip()}\n</user_request>"


def build_messages(
    prompt: str,
    stack: list[str] | None = None,
    archetype: str = "general_technical",
    tier: str = "deep",
    custom_instructions: str | None = None,
    session_context: str | None = None,
) -> list[dict[str, str]]:
    user_content = build_user_content(prompt, stack, archetype, tier, custom_instructions, session_context)
    if custom_instructions and custom_instructions.strip():
        return [
            {"role": "system", "content": build_custom_system_prompt(custom_instructions)},
            {"role": "user", "content": user_content},
        ]
    return [{"role": "system", "content": SYSTEM_PROMPT}, *FEW_SHOT_MESSAGES, {"role": "user", "content": user_content}]


def build_flat_prompt(
    prompt: str,
    stack: list[str] | None = None,
    archetype: str = "general_technical",
    tier: str = "deep",
    custom_instructions: str | None = None,
    session_context: str | None = None,
) -> str:
    user_content = build_user_content(prompt, stack, archetype, tier, custom_instructions, session_context)
    if custom_instructions and custom_instructions.strip():
        return f"{build_custom_system_prompt(custom_instructions)}\n\n{user_content}\n\nPRIMER:\n"
    return f"{SYSTEM_PROMPT}\n\n{_demo_block()}\n\nUSER:\n{user_content}\nASSISTANT:\n"
