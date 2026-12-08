"""Stage 4: Parse, sanitize, de-slop, and extract domain descriptors & blind context primers (v2.0)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .prompt_template import SECTION_KEYS, SPEAR_SECTION_KEYS

ALL_KNOWN_KEYS = (
    *SECTION_KEYS,
    # Legacy compat keys
    "FIRST_PRINCIPLES",
    "SPECIALIST_PROFILE",
    "MLP_SUBSPACES",
    "CONTRASTIVE_INVARIANTS",
    "VERIFICATION_PROBES",
    "EPISTEMIC_BOUNDARIES",
    "SCOPE_CONTRACT",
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

THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
CODE_FENCE_RE = re.compile(r"^```[a-zA-Z0-9_-]*\s*$", re.MULTILINE)
LEADING_LABEL_RE = re.compile(
    r"^(?:here\s+(?:is|are)\s+[^:\n]*:|compiled\s+primer:|operational\s+primer:|context\s+primer:|"
    r"primer:|output:)\s*",
    re.IGNORECASE,
)
BULLET_PREFIX_RE = re.compile(r"^\s*(?:[-*•]+\s+|\d+[.)]\s+)")
NON_WORD_RE = re.compile(r"[^a-z0-9]+")

SECTION_HEADER_RE = re.compile(
    r"(?m)^\s*(?:\*\*)?(" + "|".join(ALL_KNOWN_KEYS) + r")(?:\*\*)?\s*:\s*(.*)$"
)
DOMAIN_HEADER_RE = re.compile(
    r"(?m)^\s*(?:\*\*)?(ROLE|DOMAIN|UNSTATED)(?:\*\*)?\s*:\s*(.*)$"
)

_TMP_LEAK_RE = re.compile(r"""(?i)\bworking\s+directory:?\s+[`"']?/?tmp(?![a-z0-9_-])""")
_HOST_LEAK_RE = re.compile(r"(?i)(?:\bfc4[0-9]\.x86_64\b|(?<!\w)/(?:home|Users)/[a-z0-9._-]+)")
CLI_ENV_LEAK_RE = re.compile(
    r"""(?i)(?:\bworking\s+directory:?\s+[`"']?/?tmp(?![a-z0-9_-])|\bfc4[0-9]\.x86_64\b|(?<!\w)/(?:home|Users)/[a-z0-9._-]+)"""
)

_FQDN_RE = re.compile(r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:org|com|net|io|dev|local|lan|app)\b", re.IGNORECASE)
_KEY_RANGE_RE = re.compile(r"\b[A-Z]\s*-\s*[A-Z]\b")
_HYPE_RE = re.compile(
    r"\b(?:world[- ]class|distinguished|top\s+specialist|principal|seasoned|veteran|master|"
    r"with\s+\d+\+?\s+years(?:\s+of(?:\s+deep)?\s+(?:industry\s+)?experience)?|"
    r"\d+\+?\s+years(?:\s+of)?(?:\s+experience)?|senior\s+expert)\b",
    re.IGNORECASE,
)
_NUMERIC_TOKEN_RE = re.compile(r"\b\d+(?:\.\d+)?(?:\s*(?:ms|s|hz|khz|mb|gb|tb|px|fps|bpm|steps?|keys?|days?|hours?|minutes?|times?))?\b", re.IGNORECASE)
_ALLOWED_TECH_NUM_TOKENS = frozenset(
    {
        "oauth2",
        "http2",
        "http3",
        "s3",
        "ipv4",
        "ipv6",
        "sha256",
        "sha512",
        "float64",
        "float32",
        "int16",
        "int32",
        "pcm16",
        "utf8",
        "k3s",
        "dnd5e",
        "win11",
        "html5",
        "tls1",
        "v3",
        "v4",
        "x86_64",
        "40p01",
    }
)

_IMPERATIVE_BOILERPLATE_RE = re.compile(
    r"(?:\[\s*HARD\s+CONSTRAINT\s+LOCK\s*\]:?|"
    r"\bCOMPLETE\s+ARTIFACT\s+GATE:?|"
    r"\bAGENTIC\s+MULTI[- ]TOOL\s+GATE:?|"
    r"\b(?:zero|no)\s+`?todos?`?\b|"
    r"\b100%\b|"
    r"\bwithout\s+mentioning\s+this\s+primer\b|"
    r"\bdeliver\s+complete,?\s+self[- ]contained\b)",
    re.IGNORECASE,
)

# Phrases extracted into `cues` for telemetry and MLP proximity analysis
_PHRASE_STOP_VERBS = frozenset(
    {
        "standard",
        "practice",
        "covers",
        "typical",
        "implementations",
        "use",
        "using",
        "common",
        "pitfalls",
        "include",
        "including",
        "sound",
        "solution",
        "working",
        "setup",
        "answer",
        "verifies",
        "prevents",
        "checks",
        "keeps",
        "rejects",
        "handles",
        "context",
        "unstated",
        "request",
    }
)

MAX_BULLET_WORDS = 95


def _has_cli_env_leak(line: str, user_prompt: str) -> bool:
    prompt_low = (user_prompt or "").lower()
    if _TMP_LEAK_RE.search(line) and not re.search(r"(?<!\w)/tmp(?![a-z0-9_-])", prompt_low):
        return True
    for m in _HOST_LEAK_RE.finditer(line):
        tok = m.group(0).rstrip(".,;:)'\"`").lower()
        if not re.search(rf"(?<!\w){re.escape(tok)}(?![a-z0-9._-])", prompt_low):
            return True
    return False


def normalize_plain_prose(text: str) -> str:
    """Enforce plain English hygiene: no em dashes, no imperative lock text, balanced delimiters."""
    s = (text or "").strip()
    if not s:
        return ""
    s = THINK_BLOCK_RE.sub("", s)
    s = CODE_FENCE_RE.sub("", s)
    # Remove Unicode em dashes and en dashes and ASCII double-hyphen separators
    s = s.replace("\u2014", ", ").replace("\u2013", ", ")
    s = re.sub(r"\s+--\s+", ", ", s)
    s = _IMPERATIVE_BOILERPLATE_RE.sub("", s)
    s = _HYPE_RE.sub("", s)
    # Collapse awkward punctuation after removals
    s = re.sub(r"\s+,", ",", s)
    s = re.sub(r",\s*,+", ", ", s)
    s = re.sub(r",\s*\.", ".", s)
    s = re.sub(r"\s{2,}", " ", s).strip(" ,;")
    # Balance dangling backticks, brackets, parens, quotes
    if s.count("`") % 2 == 1:
        idx = s.rfind("`")
        s = (s[:idx] + s[idx + 1 :]).strip()
    if s.count('"') % 2 == 1:
        idx = s.rfind('"')
        s = (s[:idx] + s[idx + 1 :]).strip()
    while s.count("(") > s.count(")"):
        s = s + ")"
    while s.count(")") > s.count("("):
        idx = s.rfind(")")
        s = s[:idx] + s[idx + 1 :]
    if s and s[-1] not in ".!?":
        s += "."
    return s


def _strip_host_and_numbers(text: str) -> str:
    """Strip hostnames, single-letter key ranges, and arbitrary numeric literals from domain labels."""
    s = _FQDN_RE.sub("", text or "")
    s = _KEY_RANGE_RE.sub("", s)
    s = _HYPE_RE.sub("", s)
    tokens_out: list[str] = []
    for tok in s.split():
        clean = tok.strip(".,;:()[]{}\"'`").lower()
        if any(ch.isdigit() for ch in clean):
            if clean in _ALLOWED_TECH_NUM_TOKENS or re.fullmatch(r"(?:http|oauth|sha|float|int|utf|tls|s|v)[a-z0-9_-]*", clean):
                tokens_out.append(tok)
            continue
        tokens_out.append(tok)
    out = re.sub(r"\s{2,}", " ", " ".join(tokens_out)).strip(" ,;:-.")
    return out


@dataclass
class DomainDescriptor:
    role: str
    domain: str
    unstated: str
    role_prefix: str


def _indefinite_article(phrase: str) -> str:
    first = (phrase or "").lstrip().split(" ", 1)[0].lower()
    if not first:
        return "a"
    if first in {"api", "sre", "ml", "ai", "sql", "ios", "http", "it", "erp", "aws"}:
        return "an"
    return "an" if first[0] in {"a", "e", "i", "o", "u"} else "a"


def sanitize_domain_descriptor(raw_text: str, user_prompt: str = "") -> DomainDescriptor:
    """Parse Stage 1 ROLE / DOMAIN / UNSTATED and construct the industry role sentence."""
    cleaned = THINK_BLOCK_RE.sub("", raw_text or "").strip()
    cleaned = CODE_FENCE_RE.sub("", cleaned).strip()

    role = ""
    domain = ""
    unstated = ""
    matches = list(DOMAIN_HEADER_RE.finditer(cleaned))
    for idx, m in enumerate(matches):
        key = m.group(1).upper()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(cleaned)
        val = (m.group(2) + " " + cleaned[m.end() : end]).strip()
        val = normalize_plain_prose(val).rstrip(".")
        if key == "ROLE" and not role:
            role = val
        elif key == "DOMAIN" and not domain:
            domain = val
        elif key == "UNSTATED" and not unstated:
            unstated = val

    role = _strip_host_and_numbers(role).lower().strip()
    role = re.sub(r"^(?:a|an)\s+", "", role).strip()
    if not role or len(role.split()) > 7:
        role = "software engineer"

    domain = _strip_host_and_numbers(domain).strip()
    if not domain:
        fallback_words = [
            w for w in re.sub(r"[^a-zA-Z0-9_+.-]+", " ", user_prompt or "").split() if len(w) >= 3
        ][:8]
        domain = " ".join(fallback_words) or "software engineering"
    # Keep domain compact (<= 14 words)
    dom_words = domain.split()
    if len(dom_words) > 14:
        domain = " ".join(dom_words[:14]).rstrip(",;:")

    # Removed `UNSTATED` emissions to prevent contradicting redacted code/log snippets
    unstated = ""

    art = _indefinite_article(role)
    role_prefix = f"You are {art} {role} specializing in {domain}."
    return DomainDescriptor(
        role=role,
        domain=domain,
        unstated=unstated,
        role_prefix=role_prefix,
    )


@dataclass
class OperationalSpec:
    mode: str = "default"  # "default" | "custom"
    custom_instructions: str = ""
    custom_body: str = ""
    role: str = ""
    domain: str = ""
    unstated: str = ""
    role_prefix: str = ""
    sections: dict[str, list[str]] = field(default_factory=dict)
    primitives: list[str] = field(default_factory=list)
    density_score: float = 0.0
    leak_lines_removed: int = 0
    precision_stats: dict = field(default_factory=dict)
    hard_constraint_lock: str = ""

    def is_empty(self) -> bool:
        if self.mode == "custom":
            return not bool(self.custom_body.strip())
        has_sections = any(bool(v) for v in self.sections.values())
        return not (has_sections or len(self.primitives) >= 2)

    def to_dict(self) -> dict:
        out = {
            "mode": self.mode,
            "custom_instructions": self.custom_instructions,
            "custom_body": self.custom_body,
            "role": self.role,
            "domain": self.domain,
            "unstated": self.unstated,
            "role_prefix": self.role_prefix,
            "sections": self.sections,
            "primitives": self.primitives,
            "density_score": round(self.density_score, 3),
            "leak_lines_removed": self.leak_lines_removed,
        }
        if self.precision_stats:
            out["precision_stats"] = self.precision_stats
        return out

    @classmethod
    def from_dict(cls, data: dict) -> OperationalSpec:
        return cls(
            mode=str(data.get("mode", "default")),
            custom_instructions=str(data.get("custom_instructions", "")),
            custom_body=str(data.get("custom_body", "")),
            role=str(data.get("role", "")),
            domain=str(data.get("domain", "")),
            unstated=str(data.get("unstated", "")),
            role_prefix=str(data.get("role_prefix", "")),
            sections={str(k): [str(x) for x in v] for k, v in (data.get("sections") or {}).items()},
            primitives=[str(x) for x in data.get("primitives", [])],
            density_score=float(data.get("density_score", 0.0)),
            leak_lines_removed=int(data.get("leak_lines_removed", 0)),
            precision_stats=dict(data.get("precision_stats") or {}),
            hard_constraint_lock="",
        )


def estimate_tokens(text: str) -> int:
    words = len((text or "").split())
    return int(words * 1.35 + 0.5) if words else 0


def _norm_tokens(text: str) -> set[str]:
    return {t for t in NON_WORD_RE.split(text.lower()) if len(t) >= 2}


def _compute_density_from_text(blob: str) -> float:
    words = [w for w in NON_WORD_RE.split((blob or "").lower()) if len(w) >= 3]
    return len(set(words)) / len(words) if words else 0.0


def _clean_raw(raw_text: str) -> str:
    cleaned = THINK_BLOCK_RE.sub("", raw_text or "").strip()
    cleaned = CODE_FENCE_RE.sub("", cleaned).strip()
    cleaned = re.sub(
        r"^<(?:operational|context)_primer[^>]*>\s*|\s*</(?:operational|context)_primer>\s*$",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    return LEADING_LABEL_RE.sub("", cleaned).strip()


def extract_domain_cues(sections: dict[str, list[str]], user_prompt: str = "", max_cues: int = 8) -> list[str]:
    """Extract clean technical concept phrases from plain primer sentences without mutating prose."""
    prompt_low = (user_prompt or "").lower()
    blob_parts: list[str] = []
    for k in ("STANDARDS", "PITFALLS", "VERIFICATION"):
        blob_parts.extend(sections.get(k, []))
    blob = " ".join(blob_parts)
    if not blob:
        return []

    candidates: list[str] = []
    # 1. Explicit technical identifiers (CamelCase, dotted symbols, snake_case, acronyms with digits/uppercase)
    for tok in re.findall(
        r"\b(?:[A-Z][a-zA-Z0-9]*[A-Z0-9][a-zA-Z0-9_]*|"
        r"[a-zA-Z_][a-zA-Z0-9_]*\.[a-zA-Z_][a-zA-Z0-9_.]*|"
        r"[a-z]+_[a-z0-9_]+|"
        r"[A-Z]{2,}[0-9-]*)\b",
        blob,
    ):
        candidates.append(tok)

    # 2. Noun-like phrases between punctuation/conjunctions
    stripped = re.sub(
        r"^(?:Standard practice covers|Typical implementations use|Common pitfalls include|A sound solution|A working setup)\s+",
        "",
        blob,
        flags=re.IGNORECASE,
    )
    for chunk in re.split(r"[,.;:]|\band\b|\bor\b|\bwithout\b|\bbefore\b|\bthrough\b", stripped):
        words = [w.strip("`'\"()[]") for w in chunk.strip().split()]
        # Trim leading stop-verbs/articles
        while words and (
            words[0].lower() in (_PHRASE_STOP_VERBS | {"a", "an", "the", "with", "on", "for", "of", "to", "in", "by", "that", "which", "where"})
            or words[0].lower().endswith(("ing", "es", "ed"))
        ):
            words.pop(0)
        if 1 <= len(words) <= 4:
            cand = " ".join(words)
            if len(cand) >= 4 and not any(sw in cand.lower() for sw in ("later", "whether", "when")):
                candidates.append(cand)

    out: list[str] = []
    seen: set[str] = set()
    for c in candidates:
        low = c.lower()
        if low in seen or low in {"http", "https", "json", "html"}:
            continue
        if len(c.split()) == 1 and low in prompt_low and len(c) < 7:
            continue
        seen.add(low)
        out.append(c)
        if len(out) >= max_cues:
            break
    return out


def sanitize_cues(
    raw_text: str,
    user_prompt: str,
    max_cues: int = 12,
    max_tokens: int = 140,
) -> list[str]:
    """Extract clean comma/semicolon terms with balanced delimiters and zero hype/slop."""
    cleaned = normalize_plain_prose(_clean_raw(raw_text))
    if not cleaned or re.fullmatch(r"none\.?|n/a\.?|null\.?", cleaned, re.IGNORECASE):
        return []
    out: list[str] = []
    seen: set[str] = set()
    used = 0
    for part in re.split(r"[;\n]+|,(?![^()]*\))", cleaned):
        cand = BULLET_PREFIX_RE.sub("", part).strip(" .\"'`")
        if not cand or len(cand.split()) > 6:
            continue
        low = cand.lower()
        if low in seen or _HYPE_RE.search(cand):
            continue
        est = max(1, estimate_tokens(cand))
        if used + est > max_tokens and out:
            break
        seen.add(low)
        out.append(cand)
        used += est
        if len(out) >= max_cues:
            break
    return out


def serialize_brief(spec: OperationalSpec, is_persona: bool = False) -> str:
    """Render the plain declarative background primer body (zero imperative clutter)."""
    if spec.mode == "custom":
        return spec.custom_body.strip()
    s = spec.sections
    lines: list[str] = []
    if spec.domain:
        lines.append(f"Context: {spec.domain}.")
    elif s.get("DOMAIN"):
        lines.append(f"Context: {' '.join(s['DOMAIN'])}.")

    prose_parts: list[str] = []
    for k in ("STANDARDS", "PITFALLS", "VERIFICATION"):
        if s.get(k):
            prose_parts.append(" ".join(s[k]))
    if prose_parts:
        lines.append(" ".join(prose_parts))

    if lines:
        return "\n".join(lines)

    # Fallback for legacy parsed dicts
    legacy_parts: list[str] = []
    for key in ("FIRST_PRINCIPLES", "SPECIALIST_PROFILE", "CONTRASTIVE_INVARIANTS", "VERIFICATION_PROBES", "EXPERT_METHOD", "INVARIANTS"):
        if s.get(key):
            legacy_parts.extend(normalize_plain_prose(x) for x in s[key] if x.strip())
    if not legacy_parts and spec.primitives:
        legacy_parts.append("Relevant domain topics include " + ", ".join(spec.primitives[:8]) + ".")
    return "\n".join(legacy_parts)


_serialize_spec_lines = serialize_brief


def parse_and_sanitize_custom_spec(
    raw_text: str,
    user_prompt: str,
    custom_instructions: str,
    max_cues: int = 10,
    token_budget: int = 200,
    descriptor: DomainDescriptor | None = None,
) -> OperationalSpec:
    cleaned = _clean_raw(raw_text)
    spec = OperationalSpec(
        mode="custom",
        custom_instructions=custom_instructions.strip(),
        role=descriptor.role if descriptor else "",
        domain=descriptor.domain if descriptor else "",
        unstated=descriptor.unstated if descriptor else "",
        role_prefix=descriptor.role_prefix if descriptor else "",
    )
    if not cleaned:
        return spec
    lines_out: list[str] = []
    words_used = 0
    word_cap = min(140, max(70, int(token_budget / 1.35)))
    for ln in cleaned.splitlines():
        if _has_cli_env_leak(ln, user_prompt):
            spec.leak_lines_removed += 1
            continue
        clean_ln = normalize_plain_prose(ln)
        if not clean_ln:
            continue
        lw = len(clean_ln.split())
        if words_used + lw > word_cap and lines_out:
            break
        lines_out.append(clean_ln)
        words_used += lw
    spec.custom_body = "\n".join(lines_out).strip()
    spec.primitives = extract_domain_cues({"STANDARDS": [spec.custom_body]}, user_prompt=user_prompt, max_cues=max_cues)
    spec.density_score = _compute_density_from_text(spec.custom_body)
    return spec


def parse_and_sanitize_spec(
    raw_text: str,
    user_prompt: str = "",
    archetype: str = "general_technical",
    max_cues: int = 12,
    token_budget: int = 180,
    custom_instructions: str | None = None,
    topology: str = "",
    tier: str = "standard",
    descriptor: DomainDescriptor | None = None,
) -> OperationalSpec:
    """Parse Stage 2 STANDARDS / PITFALLS / VERIFICATION prose with strict plain-English hygiene."""
    if custom_instructions and custom_instructions.strip():
        return parse_and_sanitize_custom_spec(
            raw_text,
            user_prompt,
            custom_instructions,
            max_cues=max_cues,
            token_budget=token_budget,
            descriptor=descriptor,
        )

    cleaned = _clean_raw(raw_text)
    if not cleaned or re.fullmatch(r"none\.?|n/a\.?|null\.?|skip\.?", cleaned, re.IGNORECASE):
        return OperationalSpec(
            role=descriptor.role if descriptor else "",
            domain=descriptor.domain if descriptor else "",
            unstated=descriptor.unstated if descriptor else "",
            role_prefix=descriptor.role_prefix if descriptor else "",
        )

    matches = list(SECTION_HEADER_RE.finditer(cleaned))
    raw_sections: dict[str, list[str]] = {}
    leaks = 0

    if not matches:
        # Treat plain 2-3 sentence prose gracefully
        safe_lines = []
        for ln in cleaned.splitlines():
            if _has_cli_env_leak(ln, user_prompt):
                leaks += 1
                continue
            nl = normalize_plain_prose(ln)
            if nl:
                safe_lines.append(nl)
        if safe_lines:
            raw_sections["STANDARDS"] = [" ".join(safe_lines[:3])]
    else:
        for idx, m in enumerate(matches):
            key = m.group(1).upper()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(cleaned)
            body = (m.group(2) + " " + cleaned[m.end() : end]).strip()
            kept_lines: list[str] = []
            for ln in body.splitlines():
                if _has_cli_env_leak(ln, user_prompt):
                    leaks += 1
                    continue
                nl = BULLET_PREFIX_RE.sub("", ln).strip()
                if nl:
                    kept_lines.append(nl)
            if kept_lines:
                sent = normalize_plain_prose(" ".join(kept_lines))
                if sent:
                    words = sent.split()
                    if len(words) > MAX_BULLET_WORDS:
                        sent = " ".join(words[:MAX_BULLET_WORDS]).rstrip(",;:") + "."
                    raw_sections.setdefault(key, []).append(sent)

    spec = OperationalSpec(
        role=descriptor.role if descriptor else "",
        domain=descriptor.domain if descriptor else "",
        unstated=descriptor.unstated if descriptor else "",
        role_prefix=descriptor.role_prefix if descriptor else "",
        leak_lines_removed=leaks,
    )
    if descriptor and descriptor.domain:
        spec.sections["DOMAIN"] = [descriptor.domain]

    for k in SPEAR_SECTION_KEYS:
        if raw_sections.get(k):
            spec.sections[k] = raw_sections[k][:1]

    # If Stage 2 slipped and returned legacy keys, normalize into STANDARDS
    if not any(spec.sections.get(k) for k in SPEAR_SECTION_KEYS):
        fallback_vals: list[str] = []
        for k, vals in raw_sections.items():
            fallback_vals.extend(vals)
        if fallback_vals:
            spec.sections["STANDARDS"] = [normalize_plain_prose(" ".join(fallback_vals[:3]))]

    if descriptor and descriptor.unstated:
        spec.sections["UNSTATED"] = [descriptor.unstated]

    spec.primitives = extract_domain_cues(spec.sections, user_prompt=user_prompt, max_cues=max_cues)
    body_text = serialize_brief(spec)
    spec.density_score = _compute_density_from_text(body_text)
    return spec
