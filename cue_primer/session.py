"""Multi-Turn Drift-Resistant Session State Manager (Operationalizing Section 3 of the Reddit Thesis).

Maintains explicit conversation state across turns so critical invariants, environment facts, verified results,
and invalidated assumptions never wash out as tool outputs, stack traces, and follow-up turns accumulate:
  1. consistent_rules : what the model should consistently do (standing constraints & exclusions)
  2. preserved_facts  : what information must be preserved (architecture, hardware, stack, versions)
  3. verified_facts   : what has already been verified (tested outcomes, ruled-in/out layers)
  4. reconsider_items : what needs to be reconsidered (contradictions, new errors, pivoted goals)
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

SESSION_ID_CLEAN_RE = re.compile(r"[^a-zA-Z0-9_.-]+")

EXCLUSION_EXTRACT_RE = re.compile(
    r"(?i)\b(?:"
    r"(?:do\s+not|don't|never|under\s+(?:zero|no)\s+circumstances)\s+[^.!?\n]{4,110}"
    r"|without\s+(?:the\s+)?fluff"
    r"|must\s+be\s+(?:a\s+)?(?:singular|single|written\s+in)[^.!?\n]{3,90}"
    r"|no\s+(?:containers?|containerized|placeholders?|examples?|cli\b)[^.!?\n]{0,60}"
    r"|exclude\s+[^.!?\n]{4,90}"
    r")"
)
FACT_EXTRACT_RE = re.compile(
    r"(?i)\b(?:"
    r"\d+\s*(?:GB|MB|TB|v?CPU|cores?|threads?|nodes?|VPS)[^.!?\n]{0,80}"
    r"|(?:running|using|on)\s+(?:fedora|ubuntu|debian|windows\s*1[01]|linux\s+mint|wsl2|kde|k3s|nomad|traefik|cloudflare|pyqt6|lmstudio|llama\.cpp)[^.!?\n]{0,80}"
    r")"
)
VERIFIED_EXTRACT_RE = re.compile(
    r"(?i)\b(?:"
    r"(?:confirmed|verified|tested|checked\s+everywhere|already\s+tried|ran\s+that\s+and)[^.!?\n]{4,120}"
    r")"
)
RECONSIDER_EXTRACT_RE = re.compile(
    r"(?i)\b(?:"
    r"(?:actually|wait[,\s]|scratch\s+that|that\s+(?:failed|broke|threw|still)|new\s+error|correction:)[^.!?\n]{4,120}"
    r")"
)


def get_sessions_dir() -> Path:
    return Path(
        os.environ.get("CUE_PRIMER_SESSIONS_DIR", "~/.cache/cue-primer/sessions")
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
                "- Prior user turns (preserve every active deliverable, domain/host name, and diagnostic finding — never drop Turn-1 requirements): "
                + " || ".join(earlier[-5:])
            )
        if self.consistent_rules:
            lines.append("- Consistent rules (enforce every turn): " + "; ".join(self.consistent_rules[-6:]))
        if self.preserved_facts:
            lines.append("- Preserved setup facts: " + "; ".join(self.preserved_facts[-6:]))
        if self.verified_facts:
            lines.append("- Already verified (do not re-litigate): " + "; ".join(self.verified_facts[-5:]))
        if self.reconsider_items:
            lines.append("- Reconsider / newly invalidated this turn: " + "; ".join(self.reconsider_items[-4:]))
        return "\n".join(lines)

    def format_injected_state_banner(self) -> str:
        """Render `<session_state>` block embedded inside `<operational_primer>` on Turn >= 2."""
        if self.turn_count <= 1 and not (self.verified_facts or self.reconsider_items):
            return ""
        lines = [f"Session State Ledger (Turn {self.turn_count} — counteracts multi-turn context drift):"]
        if len(self.prior_turns) > 1:
            lines.append("  * Anchor Turn-1 goal: " + self.prior_turns[0])
        if self.consistent_rules:
            lines.append("  * Consistently enforce: " + " | ".join(self.consistent_rules[-6:]))
        if self.preserved_facts:
            lines.append("  * Preserved architecture/setup: " + " | ".join(self.preserved_facts[-6:]))
        if self.verified_facts:
            lines.append("  * Verified so far: " + " | ".join(self.verified_facts[-5:]))
        if self.reconsider_items:
            lines.append("  * Reconsider now: " + " | ".join(self.reconsider_items[-3:]))
        if self.failed_hypotheses:
            lines.append("  * Already ruled out (do not retry): " + " | ".join(self.failed_hypotheses[-4:]))
        return "\n".join(lines)

    def format_checkpoint(self) -> str:
        """Compact ~60-token mid-turn anti-drift re-anchor for autonomous tool loops."""
        parts = [f'<drift_checkpoint session="{self.session_id}" turn="{self.turn_count}">']
        if self.prior_turns:
            parts.append(f"Anchor Goal: {self.prior_turns[0]}")
        if self.consistent_rules:
            parts.append("Hard Exclusions: " + " | ".join(self.consistent_rules[-5:]))
        if self.preserved_facts:
            parts.append("Preserved Setup: " + " | ".join(self.preserved_facts[-5:]))
        if self.verified_facts:
            parts.append("Verified: " + " | ".join(self.verified_facts[-4:]))
        if self.failed_hypotheses:
            parts.append("Ruled Out (do not repeat): " + " | ".join(self.failed_hypotheses[-4:]))
        if self.reconsider_items:
            parts.append("Reconsider Now: " + " | ".join(self.reconsider_items[-3:]))
        parts.append("</drift_checkpoint>")
        return "\n".join(parts)


def _append_unique(target: list[str], items: list[str], cap: int = 8) -> None:
    seen = {x.lower() for x in target}
    for raw in items:
        val = " ".join(raw.strip().strip(".,;:-").split())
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

    # Keep only fresh reconsiderations per turn unless explicitly provided
    if auto_rec or reconsider:
        state.reconsider_items = []
        _append_unique(state.reconsider_items, [*(reconsider or []), *auto_rec], cap=4)

    _append_unique(state.consistent_rules, [*(consistent or []), *auto_rules], cap=8)
    _append_unique(state.preserved_facts, [*(preserve or []), *auto_facts], cap=8)
    _append_unique(state.verified_facts, [*(verified or []), *auto_ver], cap=6)
    digest = " ".join((prompt or "").strip().split())[:260]
    if digest:
        state.prior_turns.append(f"[T{state.turn_count}] {digest}")
        if len(state.prior_turns) > 6:
            del state.prior_turns[:-6]
    return state
