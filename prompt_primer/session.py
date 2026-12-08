"""Multi-Turn Drift-Resistant Session State Manager (Operationalizing Section 3 of the Reddit Thesis).

Maintains explicit conversation state across turns so critical invariants, environment facts, verified results,
empirical measurements, and invalidated assumptions never wash out as stack traces and follow-ups accumulate:
  1. consistent_rules : what the model should consistently do (standing constraints & exclusions)
  2. preserved_facts  : what information must be preserved (architecture, hardware, FQDNs, versions, counts)
  3. verified_facts   : what has already been verified (tested outcomes, measured benchmarks, ruled-in/out layers)
  4. reconsider_items : what needs to be reconsidered (contradictions, new errors, pivoted goals)
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

SESSION_ID_CLEAN_RE = re.compile(r"[^a-zA-Z0-9_.-]+")

# Decimal-, version-, IP-, and hostname-safe clause terminator: stops at newline, !, ?, ;,
# or a sentence-ending period (followed by whitespace or end-of-string, never mid-decimal or mid-FQDN).
_CLAUSE_BODY = r"(?:[^.!?\n;]|(?<=\d)\.(?=\d)|(?<=[a-zA-Z0-9-])\.(?=[a-zA-Z0-9_-]))"

EXCLUSION_EXTRACT_RE = re.compile(
    rf"(?i)\b(?:"
    rf"(?:do\s+not|don't|never|under\s+(?:zero|no)\s+circumstances)\s+{_CLAUSE_BODY}{{4,320}}"
    rf"|without\s+(?:the\s+)?fluff"
    rf"|stick\s+strictly\s+to\s+{_CLAUSE_BODY}{{4,320}}"
    rf"|keep\s+all\s+{_CLAUSE_BODY}{{4,320}}"
    rf"|must\s+be\s+(?:a\s+)?(?:singular|single|written\s+in){_CLAUSE_BODY}{{3,320}}"
    rf"|no\s+(?:containers?|containerized|placeholders?|examples?|cli\b|linux\s+builds?|buying\s+new){_CLAUSE_BODY}{{0,320}}"
    rf"|exclude\s+{_CLAUSE_BODY}{{4,320}}"
    rf")"
)
FACT_EXTRACT_RE = re.compile(
    rf"(?i)\b(?:"
    rf"\d+(?:\.\d+)?\s*(?:GB|MB|TB|v?CPU|cores?|threads?|nodes?|VPS|tok/s|tokens?/s|ms\b){_CLAUSE_BODY}{{0,320}}"
    rf"|\d+\s+(?:internal\s+)?[a-zA-Z0-9_-]+\s+services?{_CLAUSE_BODY}{{0,320}}"
    rf"|(?:running|using|on|setup:)\s+(?:fedora|ubuntu|debian|windows\s*1[01]|linux\s+mint|wsl2|kde|k3s|nomad|traefik|cloudflare|pyqt6|lm\s*studio|llama\.cpp){_CLAUSE_BODY}{{0,320}}"
    rf"|[a-z0-9-]+(?:\.[a-z0-9-]+)+\.(?:org|com|net|io|dev|local)\b{_CLAUSE_BODY}{{0,320}}"
    rf")"
)
VERIFIED_EXTRACT_RE = re.compile(
    rf"(?i)\b(?:"
    rf"(?:confirmed|verified|tested|checked\s+everywhere|already\s+tried|ran\s+that\s+and|switched\s+to)\s+{_CLAUSE_BODY}{{4,320}}"
    rf")"
)
RECONSIDER_EXTRACT_RE = re.compile(
    rf"(?i)\b(?:"
    rf"(?:actually|wait(?:\s*[—,-]|\s+)|scratch\s+(?:that|pure)|that\s+(?:failed|broke|threw|still)|new\s+error|correction:)\s*{_CLAUSE_BODY}{{4,320}}"
    rf")"
)


def get_sessions_dir() -> Path:
    return Path(
        os.environ.get("PROMPT_PRIMER_SESSIONS_DIR")
        or os.environ.get("CUE_PRIMER_SESSIONS_DIR")
        or "~/.cache/prompt-primer/sessions"
    ).expanduser()


def _sanitize_session_id(session_id: str) -> str:
    cleaned = SESSION_ID_CLEAN_RE.sub("_", session_id.strip())[:64]
    return cleaned or "default"


@dataclass
class SessionState:
    session_id: str
    turn_count: int = 0
    consistent_rules: list[str] = field(default_factory=list)
    preserved_facts: list[str] = field(default_factory=list)
    verified_facts: list[str] = field(default_factory=list)
    reconsider_items: list[str] = field(default_factory=list)
    failed_hypotheses: list[str] = field(default_factory=list)
    prior_turns: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> SessionState:
        return cls(
            session_id=str(data.get("session_id", "default")),
            turn_count=int(data.get("turn_count", 0)),
            consistent_rules=[str(x) for x in data.get("consistent_rules", [])],
            preserved_facts=[str(x) for x in data.get("preserved_facts", [])],
            verified_facts=[str(x) for x in data.get("verified_facts", [])],
            reconsider_items=[str(x) for x in data.get("reconsider_items", [])],
            failed_hypotheses=[str(x) for x in data.get("failed_hypotheses", [])],
            prior_turns=[str(x) for x in data.get("prior_turns", [])],
        )

    def has_prior_context(self) -> bool:
        return bool(
            self.consistent_rules
            or self.preserved_facts
            or self.verified_facts
            or self.reconsider_items
            or len(self.prior_turns) > 1
        )

    def format_for_compiler(self) -> str:
        """Compact state block passed to Stage-3 compiler so Turn-N primers retain Turn-1..N-1 facts & deliverables."""
        if not self.has_prior_context():
            return ""
        lines = [f"Turn {self.turn_count} of active multi-turn session '{self.session_id}':"]
        earlier = self.prior_turns[:-1] if len(self.prior_turns) > 1 else []
        if earlier:
            lines.append(
                "- Prior user turns (preserve every active Turn-1..N-1 deliverable, domain/FQDN, service count, and measured benchmark — never contradict verified measurements): "
                + " || ".join(earlier[-5:])
            )
        if self.consistent_rules:
            lines.append("- Standing hard exclusions & rules (enforce every turn): " + "; ".join(self.consistent_rules[-6:]))
        if self.preserved_facts:
            lines.append("- Preserved setup, hosts & measurements: " + "; ".join(self.preserved_facts[-8:]))
        if self.verified_facts:
            lines.append("- Empirically verified so far (treat as ground truth; do not contradict): " + "; ".join(self.verified_facts[-6:]))
        if self.reconsider_items:
            lines.append("- Newly discovered / pivoted in latest turn: " + "; ".join(self.reconsider_items[-4:]))
        return "\n".join(lines)

    def format_injected_state_banner(self) -> str:
        """Render plain Session notes block embedded inside `<context_primer>` on Turn >= 2."""
        if self.turn_count <= 1 and not (self.verified_facts or self.reconsider_items or self.failed_hypotheses):
            return ""
        lines = [f"Session notes (turn {self.turn_count}):"]
        if self.consistent_rules:
            lines.append("- Standing constraints: " + "; ".join(self.consistent_rules[-6:]))
        if self.preserved_facts:
            lines.append("- Setup facts: " + "; ".join(self.preserved_facts[-7:]))
        if self.verified_facts:
            lines.append("- Verified so far: " + "; ".join(self.verified_facts[-5:]))
        if self.reconsider_items:
            lines.append("- Needs reconsideration: " + "; ".join(self.reconsider_items[-3:]))
        if self.failed_hypotheses:
            lines.append("- Ruled out: " + "; ".join(self.failed_hypotheses[-4:]))
        if len(lines) == 1 and len(self.prior_turns) > 1:
            lines.append("- Initial goal: " + self.prior_turns[0])
        return "\n".join(lines) if len(lines) > 1 else ""

    def format_checkpoint(self) -> str:
        """Compact ~60-token mid-turn re-anchor for multi-step loops."""
        parts = [f'<session_checkpoint session="{self.session_id}" turn="{self.turn_count}">']
        if self.prior_turns:
            parts.append(f"Initial goal: {self.prior_turns[0]}")
        if self.consistent_rules:
            parts.append("Standing constraints: " + "; ".join(self.consistent_rules[-5:]))
        if self.preserved_facts:
            parts.append("Setup facts: " + "; ".join(self.preserved_facts[-6:]))
        if self.verified_facts:
            parts.append("Verified: " + "; ".join(self.verified_facts[-4:]))
        if self.failed_hypotheses:
            parts.append("Ruled out: " + "; ".join(self.failed_hypotheses[-4:]))
        if self.reconsider_items:
            parts.append("Needs reconsideration: " + "; ".join(self.reconsider_items[-3:]))
        parts.append("</session_checkpoint>")
        return "\n".join(parts)


def _clean_note_item(raw: str, max_chars: int = 220) -> str:
    val = " ".join((raw or "").replace("\u2014", ", ").replace("\u2013", ", ").strip().split())
    val = val.strip(".,;:-")
    # Remove stray unmatched closing/opening parens from partial numeric captures like "14GB) GGUF"
    if val.count(")") > val.count("("):
        parts = []
        depth = 0
        for ch in val:
            if ch == "(":
                depth += 1
                parts.append(ch)
            elif ch == ")":
                if depth > 0:
                    depth -= 1
                    parts.append(ch)
            else:
                parts.append(ch)
        val = "".join(parts)
    if len(val) > max_chars:
        cut = val[:max_chars].rsplit(" ", 1)[0]
        val = (cut if len(cut) >= max_chars // 2 else val[:max_chars]).rstrip(",;:-")
    if val.count("`") % 2 == 1:
        idx = val.rfind("`")
        val = (val[:idx] + val[idx + 1 :]).strip()
    if val.count('"') % 2 == 1:
        idx = val.rfind('"')
        val = (val[:idx] + val[idx + 1 :]).strip()
    while val.count("(") > val.count(")"):
        idx = val.rfind("(")
        val = (val[:idx] + val[idx + 1 :]).strip()
    return val.strip(".,;:- ")


def _append_unique(target: list[str], items: list[str], cap: int = 8) -> None:
    seen = {x.lower() for x in target}
    for raw in items:
        val = _clean_note_item(raw)
        if len(val) < 4:
            continue
        if val.lower() not in seen:
            seen.add(val.lower())
            target.append(val)
    if len(target) > cap:
        del target[:-cap]


def load_session(session_id: str, base_dir: Path | None = None) -> SessionState:
    sid = _sanitize_session_id(session_id)
    path = (base_dir or get_sessions_dir()) / f"{sid}.json"
    if path.is_file():
        try:
            return SessionState.from_dict(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            pass
    return SessionState(session_id=sid)


def save_session(state: SessionState, base_dir: Path | None = None) -> Path:
    root = base_dir or get_sessions_dir()
    root.mkdir(parents=True, exist_ok=True)
    path = root / f"{_sanitize_session_id(state.session_id)}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state.to_dict(), indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def clear_session(session_id: str, base_dir: Path | None = None) -> bool:
    path = (base_dir or get_sessions_dir()) / f"{_sanitize_session_id(session_id)}.json"
    if path.is_file():
        path.unlink()
        return True
    return False


def update_session_from_turn(
    state: SessionState,
    prompt: str,
    consistent: list[str] | None = None,
    preserve: list[str] | None = None,
    verified: list[str] | None = None,
    reconsider: list[str] | None = None,
) -> SessionState:
    """Advance turn counter and fold both explicit flags and auto-detected prompt state into the ledger."""
    state.turn_count += 1
    auto_rules = [m.group(0) for m in EXCLUSION_EXTRACT_RE.finditer(prompt)]
    auto_facts = [m.group(0) for m in FACT_EXTRACT_RE.finditer(prompt)]
    auto_ver = [m.group(0) for m in VERIFIED_EXTRACT_RE.finditer(prompt)]
    auto_rec = [m.group(0) for m in RECONSIDER_EXTRACT_RE.finditer(prompt)]

    if auto_rec or reconsider:
        state.reconsider_items = []
        _append_unique(state.reconsider_items, [*(reconsider or []), *auto_rec], cap=4)

    _append_unique(state.consistent_rules, [*(consistent or []), *auto_rules], cap=8)
    _append_unique(state.preserved_facts, [*(preserve or []), *auto_facts], cap=10)
    _append_unique(state.verified_facts, [*(verified or []), *auto_ver], cap=8)
    digest = " ".join((prompt or "").strip().split())[:340]
    if digest:
        state.prior_turns.append(f"[T{state.turn_count}] {digest}")
        if len(state.prior_turns) > 6:
            del state.prior_turns[:-6]
    return state
