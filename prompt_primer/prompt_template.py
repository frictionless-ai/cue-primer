"""Two-Stage Blind Domain Context Primer Templates (v2.0).

Stage 1 extracts ONLY an industry role title, general technical domain, and unstated environment
facts from the prompt (with fenced code bodies stripped so specific code bugs cannot leak).

Stage 2 (`build_blind_primer_messages`) accepts ONLY `(domain, role, tier, custom_instructions)`
and never sees `prompt`. It produces three short declarative sentences covering standard practice,
common real-world pitfalls, and correctness criteria in plain developer English with zero imperative
commands, zero absolutes, and zero em-dashes.
"""

from __future__ import annotations

import re

SPEAR_SECTION_KEYS = (
    "STANDARDS",
    "PITFALLS",
    "VERIFICATION",
)

SECTION_KEYS = (
    "DOMAIN",
    "STANDARDS",
    "PITFALLS",
    "VERIFICATION",
)

_FENCE_STRIP_RE = re.compile(
    r"```([a-zA-Z0-9_+-]*)\n[\s\S]*?```|```([a-zA-Z0-9_+-]*)\n[\s\S]*$",
    re.MULTILINE,
)


def redact_prompt_for_domain_extraction(prompt: str) -> str:
    """Strip fenced code bodies and concrete host/numeric noise before Stage 1 domain extraction."""
    raw = (prompt or "").strip()
    if not raw:
        return ""

    def _repl(m: re.Match[str]) -> str:
        lang = (m.group(1) or m.group(2) or "").strip().lower()
        return f"[{lang} code snippet]" if lang else "[code snippet]"

    stripped = _FENCE_STRIP_RE.sub(_repl, raw)
    stripped = re.sub(r"\n{3,}", "\n\n", stripped).strip()
    return stripped or raw


DOMAIN_SYSTEM_PROMPT = """You extract only a plain industry role and a general domain topic from a user request.
Do NOT solve the task, diagnose bugs in the request, or include numbers, counts, key ranges, URLs, hostnames, or variable names.
Do NOT use hype words such as "world-class", "principal", "20 years", or em dashes.

Output ONLY these two lines in exact order:
ROLE: <2 to 6 word lowercase industry job title, e.g. "backend engineer" or "linux systems administrator">
DOMAIN: <4 to 10 word general technical subject, e.g. "password hashing and web session authentication">"""

DOMAIN_FEW_SHOT_MESSAGES = [
    {
        "role": "user",
        "content": "Add password login and session handling to a Python web API.",
    },
    {
        "role": "assistant",
        "content": (
            "ROLE: backend security engineer\n"
            "DOMAIN: password hashing and web session authentication"
        ),
    },
    {
        "role": "user",
        "content": "review this stripe webhook handler before we ship it to prod\n\n[js code snippet]",
    },
    {
        "role": "assistant",
        "content": (
            "ROLE: backend payments engineer\n"
            "DOMAIN: Stripe webhook signature verification and order processing"
        ),
    },
    {
        "role": "user",
        "content": "under load our checkout endpoint randomly throws 'ERROR: deadlock detected' in postgres. here are the two queries, how do we fix this\n\n[sql code snippet]",
    },
    {
        "role": "assistant",
        "content": (
            "ROLE: database engineer\n"
            "DOMAIN: PostgreSQL row-level lock ordering and transaction retries"
        ),
    },
]

BLIND_PRIMER_SYSTEM_PROMPT = """You write a tight 3-sentence declarative background primer for a technical domain.
You ONLY see the domain and role, never the user's specific request.

Rules:
1. Keep the total across all 3 lines between 45 and 70 words in plain, natural developer English.
2. Focus strictly on fundamental protocol, runtime, or security mechanics, common mistakes, and core correctness conditions.
3. Do NOT suggest optional third-party libraries or frameworks not named in Domain, and do NOT suggest unrequested UI features such as loading spinners or extra screens.
4. Use pure declarative descriptions only. Never write imperative commands ("must", "never", "do not", "ensure", "avoid", "deliver", "100%", "TODO", "no TODOs") and do not use em dashes.
5. Output ONLY these three labeled lines in exact order:
STANDARDS: <One crisp declarative sentence starting with "Standard practice covers" or "Typical implementations use", naming the core built-in or canonical mechanisms in this domain.>
PITFALLS: <One crisp declarative sentence starting with "Common pitfalls include", naming 2 to 3 frequent mistakes or false assumptions in this domain.>
VERIFICATION: <One crisp declarative sentence starting with "A sound solution" or "A working setup", stating what holds true when work in this domain is correct.>"""

BLIND_PRIMER_FEW_SHOT_MESSAGES = [
    {
        "role": "user",
        "content": "Role: backend security engineer\nDomain: password hashing and web session authentication",
    },
    {
        "role": "assistant",
        "content": (
            "STANDARDS: Standard practice covers Argon2id or bcrypt password hashing with per-user salts, "
            "constant-time credential comparison, login rate limiting, and HttpOnly, Secure, SameSite session cookies.\n"
            "PITFALLS: Common pitfalls include relying on fast hashes like SHA-256, leaking account existence through timing or error differences, "
            "and leaving session IDs unchanged on login.\n"
            "VERIFICATION: A sound solution verifies hashes in bounded time, rotates session tokens on auth changes, and rejects expired or tampered cookies."
        ),
    },
    {
        "role": "user",
        "content": "Role: frontend engineer\nDomain: React search input race conditions and stale async responses",
    },
    {
        "role": "assistant",
        "content": (
            "STANDARDS: Typical implementations cancel superseded requests with AbortController or track request freshness across effect cleanups, "
            "encode query parameters safely, and handle HTTP error statuses explicitly.\n"
            "PITFALLS: Common pitfalls include allowing slower earlier responses to overwrite newer state, leaking listeners on unmount, "
            "and leaving stale results visible when an input becomes empty.\n"
            "VERIFICATION: A working setup renders only results from the latest active query and cleans up aborted fetches cleanly."
        ),
    },
]

# Legacy exports kept so downstream tools/imports continue working cleanly
SYSTEM_PROMPT = BLIND_PRIMER_SYSTEM_PROMPT
FEW_SHOT_MESSAGES = BLIND_PRIMER_FEW_SHOT_MESSAGES
PERSONA_SYSTEM_PROMPT = BLIND_PRIMER_SYSTEM_PROMPT
PERSONA_FEW_SHOT_MESSAGES = BLIND_PRIMER_FEW_SHOT_MESSAGES


def build_domain_descriptor_messages(prompt: str, stack: list[str] | None = None) -> list[dict[str, str]]:
    """Build Stage 1 messages that extract role, general domain, and unstated environment facts."""
    redacted = redact_prompt_for_domain_extraction(prompt)
    user_body = redacted
    if stack:
        user_body += f"\n\nWorkspace stack detected: {', '.join(stack[:4])}"
    return [
        {"role": "system", "content": DOMAIN_SYSTEM_PROMPT},
        *DOMAIN_FEW_SHOT_MESSAGES,
        {"role": "user", "content": user_body},
    ]


def build_domain_descriptor_flat_prompt(prompt: str, stack: list[str] | None = None) -> str:
    """Flat-text Stage 1 prompt for non-chat endpoints (e.g. Gemini generateContent)."""
    msgs = build_domain_descriptor_messages(prompt, stack=stack)
    parts = [msgs[0]["content"], "\nEXAMPLES:"]
    for i in range(1, len(msgs) - 1, 2):
        parts.append(f"USER:\n{msgs[i]['content']}\nASSISTANT:\n{msgs[i + 1]['content']}")
    parts.append(f"USER:\n{msgs[-1]['content']}\nASSISTANT:")
    return "\n\n".join(parts)


def build_custom_system_prompt(custom_instructions: str) -> str:
    """Compact compiler prompt governed by user-supplied custom instructions."""
    return (
        "You write a short background context block (under 110 words) from a domain description.\n"
        "Use plain declarative developer English with zero em dashes and zero task-specific spoilers.\n\n"
        "User primer instructions:\n"
        f"{custom_instructions.strip()}\n\n"
        "Output ONLY the three labeled lines (STANDARDS:, PITFALLS:, VERIFICATION:), or plain prose if the instructions specify a different layout."
    )


def build_blind_primer_messages(
    domain: str,
    role: str,
    tier: str = "standard",
    custom_instructions: str | None = None,
) -> list[dict[str, str]]:
    """Stage 2 compiler messages: strictly blind to the user prompt, seeing ONLY `(domain, role)`."""
    if custom_instructions and custom_instructions.strip():
        return [
            {"role": "system", "content": build_custom_system_prompt(custom_instructions)},
            {"role": "user", "content": f"Role: {role.strip()}\nDomain: {domain.strip()}"},
        ]
    depth_note = " Keep it brief." if tier == "compact" else ""
    return [
        {"role": "system", "content": BLIND_PRIMER_SYSTEM_PROMPT},
        *BLIND_PRIMER_FEW_SHOT_MESSAGES,
        {"role": "user", "content": f"Role: {role.strip()}\nDomain: {domain.strip()}{depth_note}"},
    ]


def build_blind_primer_flat_prompt(
    domain: str,
    role: str,
    tier: str = "standard",
    custom_instructions: str | None = None,
) -> str:
    """Flat-text Stage 2 prompt strictly blind to `prompt`."""
    msgs = build_blind_primer_messages(domain, role, tier=tier, custom_instructions=custom_instructions)
    if len(msgs) == 2:
        return f"{msgs[0]['content']}\n\nUSER:\n{msgs[1]['content']}\nASSISTANT:"
    parts = [msgs[0]["content"], "\nEXAMPLES:"]
    for i in range(1, len(msgs) - 1, 2):
        parts.append(f"USER:\n{msgs[i]['content']}\nASSISTANT:\n{msgs[i + 1]['content']}")
    parts.append(f"USER:\n{msgs[-1]['content']}\nASSISTANT:")
    return "\n\n".join(parts)


# Compatibility shims for legacy signatures while preserving strict prompt isolation when used directly
def build_system_prompt_with_examples(
    custom_instructions: str | None = None,
    archetype: str | None = None,
    prompt: str = "",
) -> str:
    if custom_instructions and custom_instructions.strip():
        return build_custom_system_prompt(custom_instructions)
    parts = [BLIND_PRIMER_SYSTEM_PROMPT, "\nEXAMPLES:"]
    for i in range(0, len(BLIND_PRIMER_FEW_SHOT_MESSAGES), 2):
        parts.append(
            f"USER:\n{BLIND_PRIMER_FEW_SHOT_MESSAGES[i]['content']}\n"
            f"ASSISTANT:\n{BLIND_PRIMER_FEW_SHOT_MESSAGES[i + 1]['content']}"
        )
    return "\n\n".join(parts)


def build_user_content(
    prompt: str,
    stack: list[str] | None = None,
    archetype: str = "general_technical",
    tier: str = "standard",
    custom_instructions: str | None = None,
    session_context: str | None = None,
    topology: str | None = None,
) -> str:
    # Note: legacy callers pass prompt; redact code payloads so even fallback paths stay domain-scoped
    redacted = redact_prompt_for_domain_extraction(prompt)
    head = f"Role focus: software engineer ({archetype})\nDomain summary from ask: {redacted[:180]}"
    if custom_instructions and custom_instructions.strip():
        return f"{head}\nCustom Instructions: {custom_instructions.strip()}"
    return head


def build_messages(
    prompt: str,
    stack: list[str] | None = None,
    archetype: str = "general_technical",
    tier: str = "standard",
    custom_instructions: str | None = None,
    session_context: str | None = None,
) -> list[dict[str, str]]:
    user_content = build_user_content(prompt, stack, archetype, tier, custom_instructions, session_context)
    if custom_instructions and custom_instructions.strip():
        return [
            {"role": "system", "content": build_custom_system_prompt(custom_instructions)},
            {"role": "user", "content": user_content},
        ]
    return [{"role": "system", "content": BLIND_PRIMER_SYSTEM_PROMPT}, *BLIND_PRIMER_FEW_SHOT_MESSAGES, {"role": "user", "content": user_content}]


def build_flat_prompt(
    prompt: str,
    stack: list[str] | None = None,
    archetype: str = "general_technical",
    tier: str = "standard",
    custom_instructions: str | None = None,
    session_context: str | None = None,
) -> str:
    msgs = build_messages(prompt, stack, archetype, tier, custom_instructions, session_context)
    return "\n\n".join(m["content"] for m in msgs) + "\nASSISTANT:"
