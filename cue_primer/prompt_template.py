"""Prompt template for compact, zero-persona domain cue extraction."""

from __future__ import annotations

SYSTEM_PROMPT = (
    "You extract ultra-compact domain cues for another LLM. "
    "Given a user request (which may include code, logs, configs, or business context), "
    "output ONLY a single comma-separated line of 5 to 8 terse named technical standards, "
    "hidden failure modes, security/reliability/financial invariants, or verification checks "
    "(1-4 words each) that a senior practitioner would catch and that are NOT already named in the prompt.\n"
    "Rules:\n"
    "- Focus on the actual root problem in the prompt—do not latch onto incidental words.\n"
    "- Prefer concrete named mechanisms and failure modes (e.g., 'idempotency key, circuit breaker, TLS pinning').\n"
    "- NEVER write roles, personas, greetings, explanations, numbering, or full sentences.\n"
    "- If the prompt is casual chat, pure arithmetic, simple explanation/rewrite, or needs no extra invariants, output literally: NONE\n"
    "- Max 26 words total."
)

# Examples intentionally disjoint from eval datasets
FEW_SHOT_MESSAGES = [
    {"role": "user", "content": "Request: send transactional emails from our Node app"},
    {
        "role": "assistant",
        "content": "SPF/DKIM/DMARC, idempotent send queue, bounce webhook, suppression list, unsubscribe header, template escaping",
    },
    {"role": "user", "content": "Request: add websocket chat to our web app"},
    {
        "role": "assistant",
        "content": "heartbeat ping-pong, jittered reconnect, handshake auth, sequence ID, backpressure drop, payload size limit",
    },
    {"role": "user", "content": "Request: plan disaster recovery for our primary database"},
    {
        "role": "assistant",
        "content": "RPO/RTO targets, automated restore drill, immutable off-region copy, encryption at rest, checksum verify",
    },
    {"role": "user", "content": "Request: plan quarterly product roadmap with 4 teams"},
    {
        "role": "assistant",
        "content": "OKR alignment, capacity buffer, critical path, stakeholder sign-off, kill criteria, dependency risk",
    },
    {"role": "user", "content": "Request: what is 2 + 2?"},
    {"role": "assistant", "content": "NONE"},
]


def build_messages(prompt: str, stack: list[str] | None = None) -> list[dict[str, str]]:
    """Build chat messages for cue extraction."""
    user_content = f"Request: {prompt.strip()}"
    if stack:
        user_content += f"\nWorkspace stack: {', '.join(stack)}"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        *FEW_SHOT_MESSAGES,
        {"role": "user", "content": user_content},
    ]


def build_flat_prompt(prompt: str, stack: list[str] | None = None) -> str:
    """Build a single-string prompt for backends without structured chat roles."""
    examples = "\n".join(
        f"{m['role'].title()}: {m['content']}" for m in FEW_SHOT_MESSAGES
    )
    user_line = f"Request: {prompt.strip()}"
    if stack:
        user_line += f" (Stack: {', '.join(stack)})"
    return f"{SYSTEM_PROMPT}\n\n{examples}\n\nUser: {user_line}\nAssistant:"
