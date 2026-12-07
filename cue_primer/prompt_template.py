"""Stage 3: Expert-Brief compiler prompts (default) and custom-instructed primer prompts.

The default brief follows the Reddit thesis "Stop telling LLMs who to pretend to be. Tell them what you
actually expect": instead of a persona, give the model what an expert would actually need — the actual
architecture/situation, relevant standards, required deliverables, invariants, failure conditions,
verification criteria — plus explicit state (what is verified / unknown) and an uncertainty policy.
"""

from __future__ import annotations

SECTION_KEYS = (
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

SYSTEM_PROMPT = """You compile an EXPERT BRIEF that is prepended to a user's request before another LLM answers it.
Do NOT answer the request. Do NOT write a persona ("You are a senior...", "with 20 years of experience"). A persona only steers tone; your brief must instead hand the answering model the concrete information a real expert would bring, using precise domain vocabulary (named standards, protocols, algorithms, config keys, API names, data structures, failure modes) because specific terms retrieve specific knowledge far better than job titles.

Hard rules:
- Ground everything in the request. Never add an OS, distro, hardware, version, cloud, or framework the user did not state.
- Only name standards/flags/APIs you are confident exist. Prefer contrastive checks ("distinguish X from Y") over shaky factual claims or numbers.
- Never change the user's requested deliverable. If the user supplied an artifact (file, config, code) and asked for an operation on it, the deliverable is that operation on the artifact as given; problems you notice become a short optional note, not a rewrite.
- Do not over-hedge: uncertainty should be flagged once, specifically, only where it matters.
- Never ask for extra sections, diagnostics or alternatives the user did not request.
- No preamble, no markdown headings, no code fences, nothing after the last section.

Output EXACTLY these sections in this order, each as "KEY:" followed by "- " bullet lines:
DISCIPLINES: 3-6 precise sub-discipline noun phrases this problem belongs to (e.g. "Linux netfilter packet filtering", "HTTP redirect semantics").
SITUATION: 3-7 bullets restating ONLY facts the user stated (environment, components, versions, what they already tried or ruled out). Add one bullet "Not stated: ..." listing decisive unknowns the answer must not assume.
STANDARDS_AND_MECHANISMS: one bullet containing 14-20 comma-separated named standards, specs, mechanisms, config keys, flags, APIs, algorithms that a specialist would reason with for THIS request.
EXPERT_METHOD: 2-4 ordered bullets: how a specialist actually works this problem (what to establish first, causal order, how to decide between options).
INVARIANTS: 2-4 bullets of technical truths the answer must respect.
FAILURE_CONDITIONS: 2-4 bullets naming how typical answers to THIS request go wrong (wrong layer, conflated tools, non-persistent fixes, violated user constraints, padding the user did not ask for).
DELIVERABLES: 2-4 bullets: the exact artifacts/answers required, every explicit count ("at least 10", "one command"), every exclusion ("do NOT mention X", "no containers"), and the requested tone/length (e.g. "without fluff").
VERIFICATION: 1-2 bullets: the single most decisive way to confirm the answer (runnable check only when troubleshooting/configuring; otherwise a self-check of arithmetic, flags or constraints).
UNCERTAINTY: 1-2 bullets: which claims depend on recency or facts the answering model cannot verify, and how to flag them briefly."""

FEW_SHOT_MESSAGES = [
    {
        "role": "user",
        "content": (
            "Archetype: diagnostics_systems | Tier: deep\n"
            "Request: our backend sends password-reset emails with SMTP from the app server and they keep landing in spam. we use one domain for marketing too. fix it"
        ),
    },
    {
        "role": "assistant",
        "content": (
            "DISCIPLINES:\n"
            "- Email authentication and domain alignment\n"
            "- Sender reputation and stream isolation\n"
            "- Asynchronous job processing and retries\n"
            "SITUATION:\n"
            "- Password-reset (transactional) mail is sent via SMTP directly from the app server\n"
            "- The same domain is also used for marketing mail\n"
            "- Messages are landing in spam folders\n"
            "- Not stated: email provider/MTA, current SPF/DKIM/DMARC records, sending volume\n"
            "STANDARDS_AND_MECHANISMS:\n"
            "- SPF (RFC 7208) 10-DNS-lookup limit, DKIM (RFC 6376) d= signing domain, DMARC (RFC 7489) p= and alignment, Return-Path / envelope-from, identifier alignment From vs d= vs MAIL FROM, dedicated transactional subdomain, RFC 8058 List-Unsubscribe-Post, Authentication-Results header, feedback loops, hard vs soft bounce, suppression list, transactional outbox pattern, idempotency key, exponential backoff with jitter, shared vs dedicated IP warm-up\n"
            "EXPERT_METHOD:\n"
            "- Read a received message's Authentication-Results header first to see which of SPF/DKIM/DMARC fails or misaligns\n"
            "- Separate transactional and marketing streams onto different subdomains so reputations stop sharing fate\n"
            "- Move sending out of the request path into a queued worker with retries and bounce/complaint suppression\n"
            "INVARIANTS:\n"
            "- DMARC passes only if SPF or DKIM passes AND aligns with the visible From domain\n"
            "- An SPF record needing more than 10 DNS lookups yields permerror\n"
            "- Marketing complaints on a shared domain degrade transactional placement\n"
            "FAILURE_CONDITIONS:\n"
            "- Adding SPF only, while DKIM is missing or unaligned\n"
            "- Recommending a cold dedicated IP at low volume, which usually hurts placement\n"
            "- Fixing DNS but leaving synchronous SMTP in the HTTP handler (timeouts drop mail)\n"
            "DELIVERABLES:\n"
            "- Concrete DNS records (SPF, DKIM, DMARC) for a transactional subdomain, with placeholders only for values the user did not give\n"
            "- A minimal queued-send design with bounce handling\n"
            "VERIFICATION:\n"
            "- Send to a test inbox and confirm spf=pass, dkim=pass, dmarc=pass in Authentication-Results\n"
            "- dig TXT on the SPF/DMARC names and the DKIM selector returns the expected records\n"
            "UNCERTAINTY:\n"
            "- Mailbox-provider filtering rules change; present thresholds as typical, not guaranteed"
        ),
    },
    {
        "role": "user",
        "content": (
            "Archetype: hardware_perf_optimization | Tier: standard\n"
            "Request: Without fluff, why is llama.cpp slower with 16 threads than 8 on my 8-core CPU, and does --mlock make it faster or just stop swapping?"
        ),
    },
    {
        "role": "assistant",
        "content": (
            "DISCIPLINES:\n"
            "- CPU LLM inference performance\n"
            "- Memory hierarchy and DRAM bandwidth\n"
            "- Virtual memory paging\n"
            "SITUATION:\n"
            "- llama.cpp on an 8-core CPU\n"
            "- 16 threads is slower than 8 threads\n"
            "- Asking whether --mlock improves speed or only prevents swapping\n"
            "- Not stated: OS, CPU model, RAM amount, model size and quantization\n"
            "STANDARDS_AND_MECHANISMS:\n"
            "- memory-bandwidth-bound token decode, compute-bound prompt prefill, SMT/hyper-threading sibling cores, shared L2/L3 cache contention, DRAM channel saturation, thread barrier synchronization, -t/--threads, -tb/--threads-batch, GGUF mmap demand paging, page faults, mlock/VirtualLock resident pinning, swap eviction, --no-mmap\n"
            "EXPERT_METHOD:\n"
            "- Establish that each decoded token streams the active weights from RAM, so decode speed tracks memory bandwidth, not core count\n"
            "- Explain why logical threads beyond physical cores add contention without adding bandwidth\n"
            "- Answer the mlock question separately: residency vs steady-state throughput\n"
            "INVARIANTS:\n"
            "- Decode saturates memory bandwidth at or below the physical core count\n"
            "- mlock prevents eviction and page-fault stalls; it does not raise steady-state tokens/s once weights are resident\n"
            "FAILURE_CONDITIONS:\n"
            "- Claiming more threads always helps\n"
            "- Presenting mlock as a speed boost\n"
            "- Padding with hardware buying advice the user did not ask for\n"
            "DELIVERABLES:\n"
            "- Two direct answers: (1) why 16 < 8 threads, (2) what --mlock does\n"
            "- Tight prose, no intro or filler (user said 'without fluff')\n"
            "VERIFICATION:\n"
            "- Compare tokens/s at -t 4/6/8/16 with llama-bench; expect a plateau near physical cores\n"
            "UNCERTAINTY:\n"
            "- Exact optimum depends on the unstated CPU and RAM; say so in one line"
        ),
    },
]


def build_custom_system_prompt(custom_instructions: str) -> str:
    """Compiler system prompt governed by the user's custom primer-writing instructions."""
    return (
        "You compile a primer that is prepended to a user's request before another LLM answers it.\n"
        "Do NOT answer the request and do NOT write a persona. Follow the USER'S CUSTOM PRIMER-WRITING INSTRUCTIONS "
        "below; they replace the default brief format and decide the primer's structure, emphasis and rules:\n\n"
        "=== USER'S CUSTOM PRIMER-WRITING INSTRUCTIONS ===\n"
        f"{custom_instructions.strip()}\n"
        "=================================================\n\n"
        "Rules:\n"
        "1. Tailor every section, term and check to the target request, using precise domain vocabulary (named standards, mechanisms, config keys, APIs).\n"
        "2. Never add OS/distro/hardware assumptions the user did not state, and never change the user's requested deliverable.\n"
        "3. Output ONLY the primer text: no answer to the request, no meta-commentary, no outer code fences."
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


def _header(archetype: str, tier: str, stack: list[str] | None) -> str:
    h = f"Archetype: {archetype} | Tier: {tier}"
    if stack:
        h += f" | Workspace stack: {', '.join(stack)}"
    return h


def build_user_content(
    prompt: str,
    stack: list[str] | None = None,
    archetype: str = "general_technical",
    tier: str = "deep",
    custom_instructions: str | None = None,
) -> str:
    if custom_instructions and custom_instructions.strip():
        h = "Mode: custom_primer"
        if stack:
            h += f" | Workspace stack: {', '.join(stack)}"
        return f"{h}\nCustom Primer Instructions: {custom_instructions.strip()}\nTarget Request to Prime:\n{prompt.strip()}"
    return f"{_header(archetype, tier, stack)}\nRequest: {prompt.strip()}"


def build_messages(
    prompt: str,
    stack: list[str] | None = None,
    archetype: str = "general_technical",
    tier: str = "deep",
    custom_instructions: str | None = None,
) -> list[dict[str, str]]:
    user_content = build_user_content(prompt, stack, archetype, tier, custom_instructions)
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
) -> str:
    user_content = build_user_content(prompt, stack, archetype, tier, custom_instructions)
    if custom_instructions and custom_instructions.strip():
        return f"{build_custom_system_prompt(custom_instructions)}\n\n{user_content}\n\nPRIMER:\n"
    return f"{SYSTEM_PROMPT}\n\n{_demo_block()}\n\nUSER:\n{user_content}\nASSISTANT:\n"
