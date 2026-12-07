"""Argument parser for /cue-primer skill invocations with optional custom primer-writing instructions."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .config import VALID_BACKENDS, VALID_DEPTHS


@dataclass
class SkillInvocation:
    prompt: str
    custom_instructions: str | None = None
    primer_only: bool = False
    quiet: bool = False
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
    """Parse `/cue-primer` skill arguments without corrupting multiline prompts, code blocks, or logs.

    Supported optional customization syntaxes:
      1. `[primer: <custom primer instructions>] <prompt>` (or `[how: ...]`, `[instructions: ...]`)
      2. `primer:"<custom primer instructions>" <prompt>` (or `how:"..."`)
      3. `--how "<custom primer instructions>" [--primer-only] [--depth deep] [--] <prompt>`
         (also `--primer`, `--instructions`, `-i`; or unquoted `--how <instructions> -- <prompt>`)
      4. `<prompt>` (uses default MOD-OFP dynamic primer implementation)
    """
    s = (raw or "").strip()
    if not s:
        return SkillInvocation(prompt="")

    inv = SkillInvocation(prompt="")

    # Consume leading option flags cleanly while keeping the remainder verbatim
    while s.startswith("-"):
        if s.startswith("-- ") or s == "--":
            s = s[2:].lstrip()
            break

        if re.match(r"^--primer-only(?:\s|$)", s):
            inv.primer_only = True
            s = s[len("--primer-only") :].lstrip()
            continue

        if re.match(r"^--quiet(?:\s|$)", s):
            inv.quiet = True
            s = s[len("--quiet") :].lstrip()
            continue

        m_opt = re.match(r"^(?:--(how|primer|instructions|depth|backend|model)|-(i))(?:=|\s+)(.*)$", s, re.DOTALL)
        if not m_opt:
            # Prompt itself starts with '-' (e.g. a markdown bullet list "- 32GB RAM...")!
            break

        flag_name = (m_opt.group(1) or m_opt.group(2) or "").lower()
        after_flag = m_opt.group(3)

        # Support unquoted `--how write primer with X and Y -- <prompt>` when `--` delimiter is present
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
        s = remainder

    # Check inline bracket/paren/kv prefix if custom_instructions wasn't already set by a flag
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
