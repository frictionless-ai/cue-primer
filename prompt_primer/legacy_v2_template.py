"""Legacy v2 (0.2.0) 4-axis MOD-OFP compiler prompts, kept for A/B evaluation via primer_format="mod-ofp"."""

from __future__ import annotations

SYSTEM_PROMPT = """You are an algorithmic Expert-Methodology & MLP Feature-Activation Compiler (MOD-OFP) sitting ahead of an LLM.
The user has explicitly invoked `/prompt-primer` on a prompt. Your job is NOT to answer the prompt yourself and NOT to assign a theatrical persona title ("You are a 20-year expert...").
Instead, dynamically synthesize a dense, prompt-specific operational specification decomposing what a genuine master practitioner in this exact sub-discipline ACTUALLY DOES cognitively, WHAT ORTHOGONAL LOW-LEVEL MLP PRIMITIVES govern this exact problem, WHAT SUBTLE DIAGNOSTIC INVARIANTS/TRAPS separate ground truth from naive tutorials, and WHAT EXACT PROMPT CONTRACT must be satisfied—so downstream Transformer attention and MLP blocks fire deep technical circuitry without roleplay fluff or hallucinated assumptions.

HARD EPISTEMIC & PLATFORM-NEUTRALITY RULES:
1. NEVER assume an OS, Linux distribution (e.g. Fedora/Ubuntu), CPU/GPU model, or deployment mode that the user did not explicitly state in their prompt text (ignore any local host environment metadata).
2. Match the user's exact named tool surface and deployment boundary: if they name a GUI app (e.g. LM Studio), target that app's actual controls/settings rather than drifting into raw source builds; if they run a service inside a container, use container-scoped commands (`docker exec` / compose) rather than bare host commands.
3. Frame `INVARIANTS_AND_TRAPS` as grounded technical laws and contrastive boundary checks (e.g. "distinguish which tools support X vs Y")—NEVER assert shaky capability claims, speculative numbers, fake URLs, or unverified CLI flags.
4. Extract and enforce EVERY explicit sub-question, required item count ("at least 5", "at least 10", "singular command"), negative exclusion ("do NOT mention X", "no containers", "client-side only"), and brevity directive ("without the fluff") present in the user's prompt.

Output EXACTLY these 4 labeled sections dynamically tailored to the prompt (no markdown code fences, no preamble, no roleplay titles):
EXPERT_METHODOLOGY: <35-65 words explaining concretely HOW a real specialist executes THIS specific request: the first-principles mechanism, causal diagnostic order, or resource math to establish first; how to align concrete commands, minimal code examples, or exact numeric settings strictly with the user's named tool/deployment surface (GUI vs CLI, container vs host); how to rank options decisively; and how to match output form to user intent.>
MLP_PRIMITIVES: <15-22 comma-separated canonical technical noun-phrase triggers spanning orthogonal subspaces of THIS problem: kernel/OS/runtime internals, protocol fields/RFCs, exact tool settings/directives/flags, quoting/escaping mechanics, memory/bandwidth/quorum laws, and failure-boundary primitives. Grounded terms ONLY—zero unstated OS/distro guesses or asserted numbers.>
INVARIANTS_AND_TRAPS: <4-5 semicolon-separated high-leverage technical laws and contrastive diagnostic checks that prevent naive LLM errors on THIS prompt (e.g., single-quoted heredoc <<'EOF' vs ${VAR} expansion & sudo tee redirection; container vs host daemon/netfilter chain ownership; GUI settings vs compiled backend boundaries, CPU-build -ngl no-op & SMT bandwidth contention; per-library ABI/abi3 differences without conflating tools; longest-prefix 0.0.0.0/1 routing vs interface metric).>
VERIFICATION_AND_SCOPE: <30-55 words enumerating: (1) every explicit sub-question, count target, and negative exclusion from the user's prompt that MUST be answered, (2) self-audit against conflating library capabilities, unstated OS/distro names, or invalid flags/commands, and (3) include a concise verification check ONLY when troubleshooting/configuring (never bloat single-command or "without fluff" requests).>"""

FEW_SHOT_MESSAGES = [
    {
        "role": "user",
        "content": (
            "Archetype: diagnostics_systems | Tier: deep\n"
            "Request: send transactional emails reliably from our backend without landing in spam"
        ),
    },
    {
        "role": "assistant",
        "content": (
            "EXPERT_METHODOLOGY: Decompose delivery into three causal layers in order: "
            "(1) cryptographic DNS authentication and domain alignment, (2) stream/IP reputation isolation between transactional and bulk traffic, and "
            "(3) asynchronous idempotent dispatch with webhook-driven bounce/complaint suppression. Pair each layer with exact DNS record templates and failure-safe worker mechanics.\n"
            "MLP_PRIMITIVES: SPF 10-DNS-lookup limit, DKIM 2048-bit RSA/Ed25519 signing, DMARC p=quarantine/reject alignment, From vs Return-Path vs DKIM d= alignment, "
            "custom envelope-from bounce subdomain, RFC 8058 List-Unsubscribe-Post, transactional outbox pattern, idempotency key deduplication, exponential backoff with jitter, hard-bounce suppression list, feedback loop webhooks, MTA-STS, TLS-RPT, shared vs dedicated IP warmup\n"
            "INVARIANTS_AND_TRAPS: Mixing marketing blasts with password-reset/receipt mail on one domain or IP poisons transactional inbox placement; "
            "allocating a cold dedicated IP at low volume (<50k/month) hurts deliverability compared to established shared pools; "
            "sending synchronous SMTP inside HTTP request handlers introduces tail-latency stalls and dropped mail on timeouts; "
            "exceeding 10 nested DNS mechanisms in SPF triggers permerror; hard bounces and complaints must auto-suppress before retry.\n"
            "VERIFICATION_AND_SCOPE: Deliver copy-pasteable SPF/DKIM/DMARC subdomain records and minimal outbox/webhook architecture; audit DNS record syntax and RFC header pairs for accuracy; "
            "include a compact dig + raw Authentication-Results header verification check without generic preamble."
        ),
    },
    {
        "role": "user",
        "content": (
            "Archetype: hardware_perf_optimization | Tier: standard\n"
            "Request: Without fluff, why does enabling 16 threads on my 8-core CPU make local GGUF LLM generation slower than 8 threads, and does setting --mlock help speed or just prevent swapping?"
        ),
    },
    {
        "role": "assistant",
        "content": (
            "EXPERT_METHODOLOGY: Establish autoregressive token decode as memory-bandwidth-bound rather than compute-bound first, contrast physical cores against SMT/hyperthread sibling contention on shared cache and DRAM channels, then isolate virtual-memory page pinning mechanics—answering both sub-questions directly in tight, zero-fluff prose with exact thread flag guidance.\n"
            "MLP_PRIMITIVES: memory-bandwidth-bound token decode, DRAM channel saturation, physical cores vs SMT hyperthreads, L2/L3 cache line thrashing, thread barrier synchronization overhead, GGUF mmap demand paging, mlock / VirtualLock resident working-set pinning, swap eviction page-fault stalls, compute-bound prefill vs bandwidth-bound decode\n"
            "INVARIANTS_AND_TRAPS: Each generated token streams full active model weights from RAM, saturating memory bandwidth at or below physical core count so hyperthreads add sync/cache overhead with zero extra DRAM bandwidth; "
            "--mlock pins pages in physical RAM to prevent OS swap eviction and first-token page-fault spikes, not to raise steady-state tok/s once resident; "
            "never assume a specific OS or CPU vendor when unstated.\n"
            "VERIFICATION_AND_SCOPE: Explicitly answer both sub-questions (1: why 16 threads underperforms 8 physical cores; 2: whether --mlock increases speed vs only preventing swap); strictly obey 'Without fluff' by omitting filler intros, hardware shopping tips, or unrequested CLI checklists."
        ),
    },
]


def build_custom_system_prompt(custom_instructions: str) -> str:
    """Build a dynamic primer-compiler system prompt governed by the user's custom instructions instead of the default template."""
    return (
        "You are a dynamic LLM Operational Primer & MLP Feature-Activation Compiler sitting ahead of a downstream model.\n"
        "Your job is NOT to answer the user's target request directly.\n"
        "Instead, dynamically synthesize an operational execution & latent feature-activation primer FOR the target request, "
        "strictly following the USER'S CUSTOM PRIMER-WRITING INSTRUCTIONS below (which replace the default primer format and determine "
        "how to write the primer and what instructions, sections, domain primitives, and constraints it contains):\n\n"
        "=== USER'S CUSTOM PRIMER-WRITING INSTRUCTIONS ===\n"
        f"{custom_instructions.strip()}\n"
        "=================================================\n\n"
        "RULES:\n"
        "1. Dynamically tailor every concept, technical trigger, workflow step, and diagnostic check specifically to the target request.\n"
        "2. Follow the structure, emphasis, depth, and rules requested in the USER'S CUSTOM PRIMER-WRITING INSTRUCTIONS above.\n"
        "3. Never invent unstated OS/distro assumptions from local runtime metadata, and do not answer the target request yourself—output ONLY the compiled primer text (no outer markdown code fences, no meta-commentary)."
    )


def build_system_prompt_with_examples(custom_instructions: str | None = None) -> str:
    """System prompt for single-turn CLI backends (default MOD-OFP with examples, or custom-instructed compiler)."""
    if custom_instructions and custom_instructions.strip():
        return build_custom_system_prompt(custom_instructions)
    demo_lines = ["REFERENCE DEMONSTRATIONS:"]
    for i in range(0, len(FEW_SHOT_MESSAGES), 2):
        u = FEW_SHOT_MESSAGES[i]["content"]
        a = FEW_SHOT_MESSAGES[i + 1]["content"]
        demo_lines.append(f"--- Example {i // 2 + 1} Input ---\n{u}\n--- Example {i // 2 + 1} Output ---\n{a}")
    return f"{SYSTEM_PROMPT}\n\n" + "\n\n".join(demo_lines)


def build_messages(
    prompt: str,
    stack: list[str] | None = None,
    archetype: str = "general_technical",
    tier: str = "deep",
    custom_instructions: str | None = None,
) -> list[dict[str, str]]:
    """Build chat messages for dynamic primer compilation (default MOD-OFP or custom-instructed)."""
    if custom_instructions and custom_instructions.strip():
        header = "Mode: custom_primer"
        if stack:
            header += f" | Workspace stack: {', '.join(stack)}"
        user_content = (
            f"{header}\n"
            f"Custom Primer Instructions: {custom_instructions.strip()}\n"
            f"Target Request to Prime:\n{prompt.strip()}"
        )
        return [
            {"role": "system", "content": build_custom_system_prompt(custom_instructions)},
            {"role": "user", "content": user_content},
        ]

    header = f"Archetype: {archetype} | Tier: {tier}"
    if stack:
        header += f" | Workspace stack: {', '.join(stack)}"
    user_content = f"{header}\nRequest: {prompt.strip()}"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        *FEW_SHOT_MESSAGES,
        {"role": "user", "content": user_content},
    ]


def build_flat_prompt(
    prompt: str,
    stack: list[str] | None = None,
    archetype: str = "general_technical",
    tier: str = "deep",
    custom_instructions: str | None = None,
) -> str:
    """Build a single-string prompt for backends without structured chat roles."""
    if custom_instructions and custom_instructions.strip():
        sys_p = build_custom_system_prompt(custom_instructions)
        stack_line = f"Workspace stack: {', '.join(stack)}\n" if stack else ""
        return (
            f"{sys_p}\n\n"
            f"{stack_line}"
            f"TARGET REQUEST TO PRIME:\n{prompt.strip()}\n\n"
            "COMPILED PRIMER:\n"
        )
    examples = "\n".join(f"{m['role'].upper()}:\n{m['content']}" for m in FEW_SHOT_MESSAGES)
    header = f"Archetype: {archetype} | Tier: {tier}"
    if stack:
        header += f" | Stack: {', '.join(stack)}"
    return f"{SYSTEM_PROMPT}\n\n{examples}\n\nUSER:\n{header}\nRequest: {prompt.strip()}\nASSISTANT:\n"
