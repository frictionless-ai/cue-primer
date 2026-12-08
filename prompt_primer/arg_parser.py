"""Argument parser for /prompt-primer skill invocations (custom instructions, persona combo, and multi-turn sessions)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .config import VALID_BACKENDS, VALID_DEPTHS


@dataclass
class SkillInvocation:
    prompt: str
    custom_instructions: str | None = None
    primer_only: bool = False
    quiet: bool = False
    with_persona: bool = False
    session_id: str | None = None
    reset_session: bool = False
    verified: list[str] = field(default_factory=list)
    preserve: list[str] = field(default_factory=list)
    reconsider: list[str] = field(default_factory=list)
    depth: str | None = None
    backend: str | None = None
    model: str | None = None


_BRACKET_PREFIX_RE = re.compile(
    r"^\s*\[\s*(?:primer|how|instructions?)\s*:\s*(.+?)\s*\]\s*(.*)$",
    re.IGNORECASE | re.DOTALL,
)
_PAREN_PREFIX_RE = re.compile(
    r"^\s*\(\s*(?:primer|how|instructions?)\s*:\s*(.+?)\s*\)\s*(.*)$",
    re.IGNORECASE | re.DOTALL,
)
_KV_QUOTED_PREFIX_RE = re.compile(
    r"""^\s*(?:primer|how|instructions?)\s*[:=]\s*(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')\s*(.*)$""",
    re.IGNORECASE | re.DOTALL,
)


def _unescape_quotes(text: str) -> str:
    return text.replace('\\"', '"').replace("\\'", "'").strip()


def _consume_token_or_quoted(rest: str) -> tuple[str, str]:
    s = rest.lstrip()
    if not s:
        return "", ""
    if s[0] in {'"', "'"}:
        q = s[0]
        i = 1
        buf: list[str] = []
        while i < len(s):
            ch = s[i]
            if ch == "\\" and i + 1 < len(s):
                buf.append(s[i + 1])
                i += 2
                continue
            if ch == q:
                return "".join(buf).strip(), s[i + 1 :].lstrip()
            buf.append(ch)
            i += 1
        return "".join(buf).strip(), ""
    parts = s.split(None, 1)
    return parts[0], (parts[1] if len(parts) > 1 else "")


def parse_skill_args(raw: str) -> SkillInvocation:
    """Parse `/prompt-primer` skill arguments without corrupting multiline prompts, code blocks, or logs."""
    s = (raw or "").strip()
    if not s:
        return SkillInvocation(prompt="")

    inv = SkillInvocation(prompt="")

    while s.startswith("-"):
        if s.startswith("-- ") or s == "--":
            s = s[2:].lstrip()
            break

        for bool_flag, attr in (
            ("--primer-only", "primer_only"),
            ("--quiet", "quiet"),
            ("--with-persona", "with_persona"),
            ("--with-role", "with_persona"),
            ("--reset-session", "reset_session"),
        ):
            if re.match(rf"^{re.escape(bool_flag)}(?:\s|$)", s):
                setattr(inv, attr, True)
                s = s[len(bool_flag) :].lstrip()
                break
        else:
            m_opt = re.match(
                r"^(?:--(how|primer|instructions|depth|backend|model|session|verified|preserve|reconsider)|-(i))(?:=|\s+)(.*)$",
                s,
                re.DOTALL,
            )
            if not m_opt:
                break

            flag_name = (m_opt.group(1) or m_opt.group(2) or "").lower()
            after_flag = m_opt.group(3)

            if flag_name in {"how", "primer", "instructions", "i"} and after_flag and after_flag[0] not in {'"', "'"}:
                delim = re.search(r"\s+--(?:\s+|$)", after_flag)
                if delim:
                    inv.custom_instructions = after_flag[: delim.start()].strip()
                    s = after_flag[delim.end() :].lstrip()
                    break

            val, remainder = _consume_token_or_quoted(after_flag)
            if flag_name in {"how", "primer", "instructions", "i"}:
                inv.custom_instructions = val or None
            elif flag_name == "depth" and val in VALID_DEPTHS:
                inv.depth = val
            elif flag_name == "backend" and val in VALID_BACKENDS:
                inv.backend = val
            elif flag_name == "model" and val:
                inv.model = val
            elif flag_name == "session" and val:
                inv.session_id = val
            elif flag_name == "verified" and val:
                inv.verified.append(val)
            elif flag_name == "preserve" and val:
                inv.preserve.append(val)
            elif flag_name == "reconsider" and val:
                inv.reconsider.append(val)
            s = remainder

    if inv.custom_instructions is None and s:
        m_br = _BRACKET_PREFIX_RE.match(s) or _PAREN_PREFIX_RE.match(s)
        if m_br:
            inv.custom_instructions = m_br.group(1).strip() or None
            s = m_br.group(2).strip()
        else:
            m_kv = _KV_QUOTED_PREFIX_RE.match(s)
            if m_kv:
                raw_q = m_kv.group(1) if m_kv.group(1) is not None else (m_kv.group(2) or "")
                inv.custom_instructions = _unescape_quotes(raw_q) or None
                s = m_kv.group(3).strip()

    inv.prompt = s.strip()
    return inv
