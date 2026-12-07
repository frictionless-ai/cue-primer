"""Prompt template for compact, zero-persona domain cue extraction."""

from __future__ import annotations

SYSTEM_PROMPT = (
    "You extract ultra-compact domain cues for another LLM. "
    "Given a user request, output ONLY a single comma-separated line of 5 to 8 terse "
    "named technical standards, security/reliability/accountability invariants, protocols, "
    "failure modes, edge cases, or frameworks (1-3 words each) that prevent shallow answers.\n"
    "Rules:\n"
    "- Prefer concrete named mechanisms, standards, and failure modes (e.g., 'idempotency key, circuit breaker, TLS pinning').\n"
    "- NEVER write roles, personas, greetings, explanations, numbers, or full sentences.\n"
    "- NEVER repeat words already in the user's prompt.\n"
    "- If the prompt is casual chat, trivial arithmetic/conversion, creative writing, or "
    "already specifies exact invariants, output literally: NONE\n"
    "- Max 24 words total."
)

# Examples intentionally disjoint from evals/dataset.py
FEW_SHOT_MESSAGES = [
    {"role": "user", "content": "Request: send transactional emails"},
    {
        "role": "assistant",
        "content": "SPF/DKIM/DMARC, idempotent send queue, bounce webhook, suppression list, unsubscribe header, template escaping",
    },
    {"role": "user", "content": "Request: add websocket chat"},
    {
        "role": "assistant",
        "content": "heartbeat ping-pong, jittered reconnect, handshake auth, sequence ID, backpressure drop, payload size limit",
    },
    {"role": "user", "content": "Request: plan disaster recovery"},
    {
        "role": "assistant",
        "content": "RPO/RTO targets, automated restore drill, immutable off-region copy, encryption at rest, checksum verify",
    },
    {"role": "user", "content": "Request: plan quarterly roadmap"},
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
