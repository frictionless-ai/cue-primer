"""Dynamic Multi-Hop Semantic Link-Hopping & Corpus Information-Content Engine (v0.8).

Replaces hardcoded stopword/umbrella wordlists with empirical corpus information theory and
context-disambiguated Wikipedia + WordNet multi-hop graph traversal scored via Personalized
PageRank (HippoRAG / TAGME-style entity coherence):

1. Empirical Information Content (`wordfreq`):
   Computes Shannon self-information from multi-billion-word corpora via `zipf_frequency`:
   - Function words (`zipf >= 5.92`) and broad umbrella words (`4.86 <= zipf < 5.92`) are
     scored continuously with zero hardcoded word tables.
2. Context-Disambiguated 2-Hop Hyperlink & Definitional-Sentence Graph:
   - Validates multi-word and single-word noun concepts against real Wikipedia articles and
     WordNet noun synsets (`oewn:2024`), skipping disambiguation pages, character proper names,
     and polysemous off-domain senses (`fedora` hat vs `Fedora Linux`) via lead-definition
     coherence against the full prompt vocabulary.
3. Personalized PageRank (`networkx`):
   Propagates activation from validated prompt seeds across 2 hops of inline lead-paragraph
   `[[Hyperlinks]]` so converging methodological and craft concepts surface dynamically.
"""

from __future__ import annotations

import json
import math
import os
import re
import sqlite3
import threading
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

try:
    import wordfreq as _wordfreq
except ImportError:  # pragma: no cover
    _wordfreq = None

try:
    import networkx as _nx
except ImportError:  # pragma: no cover
    _nx = None

try:
    import wn as _wn
except ImportError:  # pragma: no cover
    _wn = None

_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]{1,32}")
_TOKEN_RE = re.compile(r"[a-z0-9_./:+-]+")
_WIKILINK_RE = re.compile(r"\[\[([^|\]:#]+)(?:\|([^\]]+))?\]\]")
_BOLD_QUOTE_RE = re.compile(r"'{2,5}")
_HTML_TAG_RE = re.compile(r"<ref[^>]*>[\s\S]*?</ref>|<ref[^/>]*/\s*>|<[^>]+>")
_DISAMBIG_WIKI_RE = re.compile(
    r"(?i)(?:\{\{\s*(?:disambig|disambiguation|hndis|geodis|sia|set\s+index)|may\s+refer\s+to\s*:)"
)
_CHARACTER_NAME_INTRO_RE = re.compile(
    r"(?:\b(?:you\s+are|simulate|simulating|as|named|name\s*:)\s+([A-Z][a-z]{2,18})(?:\s+[A-Z][a-z]{2,18})?\s*(?:,|\(|—|-|\n))"
)
_STRUCTURAL_SYMBOL_RE = re.compile(
    r"(?:--?[a-zA-Z0-9][a-zA-Z0-9_-]*|"
    r"[a-zA-Z0-9]+_[a-zA-Z0-9_]+|"
    r"[a-z]+[A-Z][a-zA-Z0-9]*|"
    r"[a-zA-Z0-9]+\.[a-zA-Z0-9_.-]+|"
    r"[a-zA-Z0-9]+::[a-zA-Z0-9_]+|"
    r"/[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)+|"
    r"\bRFC\s*\d{3,5}\b|"
    r"\b[A-Z]{2,}[0-9-]*[A-Z0-9-]*\b)"
)

_WIKI_API_URL = "https://en.wikipedia.org/w/api.php"
_USER_AGENT = "prompt-primer/0.9 (https://github.com/frictionless-ai/prompt-primer)"
_WN_READY: bool | None = None
_WN_LOCK = threading.RLock()


def token_zipf(word: str, lang: str = "en") -> float:
    """Return empirical Zipf frequency in [0.0, 8.0] using `wordfreq`."""
    clean = word.strip().lower().strip("_./:+-")
    if not clean:
        return 8.0
    if _wordfreq is not None:
        return float(_wordfreq.zipf_frequency(clean, lang))
    if len(clean) <= 2:
        return 6.8
    if len(clean) <= 4:
        return 5.4
    return max(2.0, 6.2 - 0.35 * len(clean))


def is_function_word(word: str) -> bool:
    """Dynamically identify closed-class function words / stopwords via corpus Zipf frequency."""
    clean = word.strip()
    if not clean:
        return True
    if _STRUCTURAL_SYMBOL_RE.fullmatch(clean):
        return False
    low = clean.lower()
    if low.isdigit():
        return True
    return token_zipf(low) >= 5.92


def is_umbrella_word(word: str) -> bool:
    """Dynamically identify broad, low-specificity umbrella words via corpus Zipf frequency."""
    clean = word.strip()
    if not clean or _STRUCTURAL_SYMBOL_RE.search(clean):
        return False
    z = token_zipf(clean.lower())
    return 4.86 <= z < 5.92


def token_information_content(word: str) -> float:
    """Normalized Shannon self-information proxy in [0.0, 1.0] derived from Zipf frequency."""
    clean = word.strip()
    if not clean:
        return 0.0
    if _STRUCTURAL_SYMBOL_RE.search(clean):
        return 0.92
    z = token_zipf(clean.lower())
    if z >= 5.95:
        return 0.0
    return max(0.0, min(1.0, (5.95 - z) / 3.75))


def phrase_information_content(phrase: str) -> float:
    """Continuous specificity score in [0.0, 1.0] for any 1..N word phrase — zero hardcoded lists."""
    raw = phrase.strip()
    if not raw:
        return 0.0
    raw_words = [w.strip(".,;:!?\"'`()[]{}") for w in raw.split()]
    raw_words = [w for w in raw_words if w]
    if not raw_words:
        return 0.0

    if len(raw_words) == 1 and is_function_word(raw_words[0]):
        return 0.0
    if is_function_word(raw_words[-1]) and raw_words[-1].islower():
        return 0.0
    if len(raw_words) >= 2 and is_function_word(raw_words[0]) and raw_words[0].islower():
        return 0.0

    content = [w for w in raw_words if not is_function_word(w)]
    if not content:
        return 0.0

    ics = [token_information_content(w) for w in content]
    mean_ic = sum(ics) / len(ics)
    max_ic = max(ics)

    if len(raw_words) == 1 and is_umbrella_word(raw_words[0]):
        return min(0.22, mean_ic * 0.5)

    n = len(raw_words)
    compound_lift = 0.24 if 2 <= n <= 5 else (0.14 if 6 <= n <= 8 else 0.04)
    struct_lift = 0.16 if _STRUCTURAL_SYMBOL_RE.search(raw) else 0.0
    score = 0.48 * mean_ic + 0.28 * max_ic + compound_lift + struct_lift
    return max(0.0, min(1.0, score))


def content_tokens(text: str) -> list[str]:
    """Extract non-function content tokens dynamically using corpus Zipf threshold."""
    out: list[str] = []
    for tok in _TOKEN_RE.findall((text or "").lower()):
        if len(tok) >= 2 and not is_function_word(tok):
            out.append(tok)
    return out


def _char_trigram_vec(text: str) -> Counter[str]:
    low = " ".join(content_tokens(text))
    if len(low) < 3:
        return Counter({low: 1}) if low else Counter()
    return Counter(low[i : i + 4] for i in range(len(low) - 3))


def _context_coherence(candidate_text: str, prompt_vec: Counter[str], prompt_roots: set[str]) -> float:
    """Measure topical coherence in [0, 1] between an article/synset definition and the full prompt."""
    if not candidate_text or not prompt_vec:
        return 0.0
    c_toks = content_tokens(candidate_text)
    c_roots = {t[:5] for t in c_toks if len(t) >= 4}
    root_hits = len(c_roots & prompt_roots)
    root_score = min(1.0, root_hits / 2.5)

    c_vec = _char_trigram_vec(candidate_text)
    if not c_vec:
        return root_score
    if len(c_vec) > len(prompt_vec):
        a, b = prompt_vec, c_vec
    else:
        a, b = c_vec, prompt_vec
    dot = sum(v * b[k] for k, v in a.items() if k in b)
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    cos = (dot / (na * nb)) if (na and nb) else 0.0
    return max(root_score, 0.55 * root_score + 0.45 * min(1.0, cos * 2.4))


# ---------------------------------------------------------------------------
# SQLite Cache & MediaWiki Lead-Sentence + Inline-Hyperlink Fetcher
# ---------------------------------------------------------------------------


def _get_kg_db_path() -> Path:
    base = Path(
        os.environ.get("PROMPT_PRIMER_CACHE_DIR")
        or os.environ.get("CUE_PRIMER_CACHE_DIR")
        or "~/.cache/prompt-primer"
    ).expanduser()
    base.mkdir(parents=True, exist_ok=True)
    return base / "semantic_kg_v2.sqlite"


def _init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS wiki_nodes (
            lookup_key TEXT PRIMARY KEY,
            canonical_title TEXT NOT NULL,
            lead_sentence TEXT NOT NULL,
            links_json TEXT NOT NULL
        )
        """
    )


def _strip_wiki_templates_and_files(wikitext: str) -> tuple[str, list[str]]:
    """Strip nested `{{...}}` templates and `[[File:...]]` blocks; reject disambiguation pages."""
    if not wikitext or _DISAMBIG_WIKI_RE.search(wikitext[:600]):
        return "", []
    s = _HTML_TAG_RE.sub(" ", wikitext)
    out_chars: list[str] = []
    depth = 0
    i = 0
    n = len(s)
    while i < n:
        if s[i : i + 2] == "{{":
            depth += 1
            i += 2
        elif s[i : i + 2] == "}}" and depth > 0:
            depth -= 1
            i += 2
        else:
            if depth == 0:
                out_chars.append(s[i])
            i += 1
    body = "".join(out_chars)

    cleaned_chars: list[str] = []
    i = 0
    nb = len(body)
    while i < nb:
        if body[i : i + 2] == "[[" and re.match(r"(?i)\[\[\s*(?:File|Image|Category):", body[i : i + 20]):
            b_depth = 1
            i += 2
            while i < nb and b_depth > 0:
                if body[i : i + 2] == "[[":
                    b_depth += 1
                    i += 2
                elif body[i : i + 2] == "]]":
                    b_depth -= 1
                    i += 2
                else:
                    i += 1
        else:
            cleaned_chars.append(body[i])
            i += 1
    prose_wt = "".join(cleaned_chars)

    plain = _WIKILINK_RE.sub(lambda m: (m.group(2) or m.group(1)).strip(), prose_wt)
    plain = _BOLD_QUOTE_RE.sub("", plain)
    plain = re.sub(r"\(\s*[;,:\s]*\)", "", plain)
    plain = re.sub(r"\s+", " ", plain).strip()
    if _DISAMBIG_WIKI_RE.search(plain[:220]):
        return "", []

    links: list[str] = []
    seen: set[str] = set()
    for m in _WIKILINK_RE.finditer(prose_wt):
        target = m.group(1).strip()
        if not target or ":" in target or target.startswith("#"):
            continue
        t_norm = target[0].upper() + target[1:] if len(target) > 1 else target.upper()
        low = t_norm.lower()
        if low in seen or low.isdigit():
            continue
        if len(t_norm.split()) == 1 and token_zipf(low) >= 5.25:
            continue
        seen.add(low)
        links.append(t_norm)
        if len(links) >= 24:
            break

    sents = [seg.strip() for seg in re.split(r"(?<=[.!?])\s+", plain) if len(seg.strip()) >= 30]
    lead = " ".join(sents[:2])[:320]
    return lead, links


def _wiki_api_get(params: dict[str, str | int], timeout: float = 1.8) -> dict | None:
    if (os.environ.get("PROMPT_PRIMER_OFFLINE_KG") or os.environ.get("CUE_PRIMER_OFFLINE_KG")) == "1":
        return None
    qs = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"{_WIKI_API_URL}?{qs}", headers={"User-Agent": _USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def _resolve_and_fetch_wiki_nodes(titles: list[str], timeout: float = 1.8) -> dict[str, tuple[str, str, list[str]]]:
    """Fetch `(canonical_title, lead_sentence, inline_links)` for candidate titles with SQLite cache."""
    clean_titles: list[str] = []
    seen_k: set[str] = set()
    for t in titles:
        t_str = t.strip()
        k = t_str.lower()
        if t_str and k not in seen_k:
            seen_k.add(k)
            clean_titles.append(t_str)
    if not clean_titles:
        return {}

    out: dict[str, tuple[str, str, list[str]]] = {}
    missing: list[str] = []
    db_path = _get_kg_db_path()

    with sqlite3.connect(db_path, timeout=5.0) as conn:
        _init_db(conn)
        for t in clean_titles:
            k = t.lower()
            row = conn.execute(
                "SELECT canonical_title, lead_sentence, links_json FROM wiki_nodes WHERE lookup_key = ?",
                (k,),
            ).fetchone()
            if row:
                if row[0]:
                    out[k] = (row[0], row[1], json.loads(row[2]))
            else:
                missing.append(t)

        if not missing:
            return out

        for start in range(0, min(len(missing), 16), 8):
            batch = missing[start : start + 8]
            formatted_batch = [b[0].upper() + b[1:] if len(b) > 1 else b.upper() for b in batch]
            data = _wiki_api_get(
                {
                    "action": "query",
                    "format": "json",
                    "redirects": 1,
                    "titles": "|".join(formatted_batch),
                    "prop": "revisions",
                    "rvprop": "content",
                    "rvslots": "main",
                    "rvsection": 0,
                },
                timeout=timeout,
            )
            if not data or "query" not in data:
                continue

            q = data["query"]
            alias_to_canon: dict[str, str] = {}
            for item in q.get("normalized", []):
                alias_to_canon[item["from"].lower()] = item["to"]
            for item in q.get("redirects", []):
                src_low = item["from"].lower()
                alias_to_canon[src_low] = item["to"]
                for k_prev, v_prev in list(alias_to_canon.items()):
                    if v_prev.lower() == src_low:
                        alias_to_canon[k_prev] = item["to"]

            pages_by_title: dict[str, tuple[str, str, list[str]]] = {}
            for page in (q.get("pages") or {}).values():
                if "missing" in page:
                    continue
                c_title = page.get("title", "")
                revs = page.get("revisions") or []
                if not c_title or not revs:
                    continue
                wt = ((revs[0].get("slots") or {}).get("main") or {}).get("*", "")
                if not wt or "#REDIRECT" in wt[:40].upper():
                    continue
                lead, links = _strip_wiki_templates_and_files(wt)
                if lead and links:
                    pages_by_title[c_title.lower()] = (c_title, lead, links)

            for orig in batch:
                ok = orig.lower()
                resolved = alias_to_canon.get(ok, orig).lower()
                hit = pages_by_title.get(resolved) or pages_by_title.get(ok)
                if hit:
                    out[ok] = hit
                    conn.execute(
                        "INSERT OR REPLACE INTO wiki_nodes (lookup_key, canonical_title, lead_sentence, links_json) VALUES (?, ?, ?, ?)",
                        (ok, hit[0], hit[1], json.dumps(hit[2])),
                    )
                    conn.execute(
                        "INSERT OR REPLACE INTO wiki_nodes (lookup_key, canonical_title, lead_sentence, links_json) VALUES (?, ?, ?, ?)",
                        (hit[0].lower(), hit[0], hit[1], json.dumps(hit[2])),
                    )
                else:
                    conn.execute(
                        "INSERT OR REPLACE INTO wiki_nodes (lookup_key, canonical_title, lead_sentence, links_json) VALUES (?, '', '', '[]')",
                        (ok,),
                    )
        conn.commit()
    return out


# ---------------------------------------------------------------------------
# Offline WordNet (`wn` oewn:2024) Context-Verified Noun Synset Link-Hopper
# ---------------------------------------------------------------------------


def _ensure_wn() -> bool:
    global _WN_READY
    with _WN_LOCK:
        if _WN_READY is not None:
            return _WN_READY
        if _wn is None:
            _WN_READY = False
            return False
        try:
            _wn.config.allow_multithreading = True
            _WN_READY = bool(_wn.lexicons())
        except Exception:
            _WN_READY = False
        return _WN_READY


def _wn_has_noun(word_low: str) -> bool:
    if not _ensure_wn():
        return True
    with _WN_LOCK:
        try:
            return bool(_wn.synsets(word_low, pos="n"))
        except Exception:
            return False


def _wordnet_verified_hops(
    seed: str,
    prompt_vec: Counter[str],
    prompt_roots: set[str],
) -> tuple[str, list[str]]:
    """Query ONLY exact noun synsets (`pos='n'`) whose gloss aligns with the prompt's context."""
    if not _ensure_wn():
        return "", []
    with _WN_LOCK:
        return _wordnet_verified_hops_locked(seed, prompt_vec, prompt_roots)


def _wordnet_verified_hops_locked(
    seed: str,
    prompt_vec: Counter[str],
    prompt_roots: set[str],
) -> tuple[str, list[str]]:
    lemma = seed.strip().lower().replace("_", " ")
    try:
        # Noun synsets only; NEVER split missing multi-word phrases onto `split()[-1]`!
        syns = _wn.synsets(lemma, pos="n")
    except Exception:
        return "", []
    if not syns:
        return "", []

    # Pick the noun sense whose definition + related lemmas best cohere with the prompt context
    best_syn = None
    best_coh = -1.0
    for syn in syns[:4]:
        defn = (syn.definition() or "").strip()
        rel_words = [
            lem
            for rel_list in (syn.relations() or {}).values()
            for t_syn in rel_list[:4]
            for lem in t_syn.lemmas()[:2]
        ]
        probe_blob = f"{defn} " + " ".join(rel_words)
        coh = _context_coherence(probe_blob, prompt_vec, prompt_roots)
        # Monosemantic domain nouns (1-2 noun senses, e.g. "blacksmith", "alchemist", "innkeeper") need lower context proof than polysemous words ("fedora", "calibration")
        min_req = 0.08 if len(syns) <= 2 else 0.26
        if coh >= min_req and coh > best_coh:
            best_coh = coh
            best_syn = syn

    if best_syn is None:
        return "", []

    defn = (best_syn.definition() or "").strip()
    neighbors: list[str] = []
    seen: set[str] = {lemma}
    for rel_type, rel_list in (best_syn.relations() or {}).items():
        # Skip antonyms; focus on meronyms (tools/parts), hyponyms, hypernyms, domain_topics
        if "antonym" in str(rel_type):
            continue
        for target_syn in rel_list[:6]:
            if getattr(target_syn, "pos", "n") != "n":
                continue
            for lem in target_syn.lemmas()[:2]:
                low = lem.lower()
                if low not in seen and phrase_information_content(lem) >= 0.44:
                    seen.add(low)
                    neighbors.append(lem)

    for w in _WORD_RE.findall(defn):
        low = w.lower()
        if low not in seen and len(low) >= 4 and token_information_content(low) >= 0.48:
            # Ensure definition word is also a noun, not a stray adjective like "creased" or "dull"
            if _wn.synsets(low, pos="n"):
                seen.add(low)
                neighbors.append(low)

    return (f"{seed}: {defn}" if defn else ""), neighbors[:12]


# ---------------------------------------------------------------------------
# Dynamic Candidate Generation + Context-Verified 2-Hop Personalized PageRank
# ---------------------------------------------------------------------------


def extract_candidate_concepts(prompt: str, max_candidates: int = 12) -> list[str]:
    """Extract candidate 1-2 word domain/role noun phrases, excluding character first names."""
    prose = re.sub(r"```[\s\S]*?```", " ", prompt or "")
    char_names = {m.group(1).lower() for m in _CHARACTER_NAME_INTRO_RE.finditer(prose)}

    candidates: dict[str, float] = {}
    tokens = re.findall(r"[A-Za-z][a-zA-Z0-9.+-]{2,22}", prose)

    # 1. Adjacent 2-word domain/role compounds where neither word is a function word or character name
    for i in range(len(tokens) - 1):
        w1, w2 = tokens[i].strip(".,;:"), tokens[i + 1].strip(".,;:")
        if len(w1) < 3 or len(w2) < 3:
            continue
        if is_function_word(w1) or is_function_word(w2):
            continue
        if w1.lower() in char_names or w2.lower() in char_names:
            continue
        ic1, ic2 = token_information_content(w1), token_information_content(w2)
        if ic1 >= 0.34 and ic2 >= 0.34:
            bg = f"{w1} {w2}"
            ic = phrase_information_content(bg)
            if ic >= 0.56:
                candidates[bg] = max(candidates.get(bg, 0.0), ic + 0.08)

    # 2. High-information single concepts / protocols / professions (must be technical symbols/proper nouns OR verified WordNet nouns, skipping verb inflections like "executing")
    wn_ok = _ensure_wn()
    for raw_w in tokens:
        w = raw_w.strip(".,;:")
        low = w.lower()
        if len(w) < 4 or low in char_names or is_function_word(w) or is_umbrella_word(w):
            continue
        is_tech_sym = any(c.isupper() for c in w[1:]) or w.isupper() or any(c.isdigit() for c in w)
        if not is_tech_sym:
            if low.endswith(("ing", "ed", "ly")) and not _wn_has_noun(low):
                continue
            if wn_ok and not _wn_has_noun(low):
                continue
        ic = token_information_content(w)
        if ic >= 0.46:
            tech_boost = 0.16 if is_tech_sym else 0.0
            candidates[w] = max(candidates.get(w, 0.0), ic + tech_boost)

    ranked = sorted(candidates.items(), key=lambda kv: kv[1], reverse=True)
    out: list[str] = []
    seen_low: set[str] = set()
    for term, _sc in ranked:
        low = term.lower()
        if low not in seen_low:
            seen_low.add(low)
            out.append(term)
        if len(out) >= max_candidates:
            break
    return out


@dataclass
class SemanticGraphContext:
    seeds: list[str] = field(default_factory=list)
    ppr_concepts: list[tuple[str, float]] = field(default_factory=list)
    definitional_sentences: list[str] = field(default_factory=list)

    def concept_score_map(self) -> dict[str, float]:
        if not self.ppr_concepts:
            return {}
        top = max(sc for _, sc in self.ppr_concepts) or 1.0
        return {name.lower(): (sc / top) for name, sc in self.ppr_concepts}

    def format_for_compiler(self, max_concepts: int = 10, max_defs: int = 2) -> str:
        if not self.ppr_concepts and not self.definitional_sentences:
            return ""
        lines = ["<semantic_knowledge_graph_hops>"]
        if self.ppr_concepts:
            top_names = [name for name, _ in self.ppr_concepts[:max_concepts]]
            lines.append("Multi-hop linked concepts (Personalized PageRank): " + ", ".join(top_names))
        if self.definitional_sentences:
            lines.append("Definitional & methodological anchors:")
            for sent in self.definitional_sentences[:max_defs]:
                lines.append(f"- {sent}")
        lines.append("</semantic_knowledge_graph_hops>")
        return "\n".join(lines)


def expand_prompt_semantic_graph(
    prompt: str,
    max_seeds: int = 5,
    max_hop2_queries: int = 4,
    wiki_timeout: float = 1.6,
) -> SemanticGraphContext:
    """Build a context-disambiguated 2-hop Wikipedia + WordNet graph and score via Personalized PageRank."""
    candidates = extract_candidate_concepts(prompt, max_candidates=12)
    if not candidates:
        return SemanticGraphContext()

    prompt_low = (prompt or "").lower()
    prompt_vec = _char_trigram_vec(prompt)
    prompt_roots = {t[:5] for t in content_tokens(prompt) if len(t) >= 4}

    # Batch-query all candidate phrases against Wikipedia at once: ONLY real, non-disambiguation
    # articles whose lead paragraph coheres topically with the prompt survive!
    wiki_hop1 = _resolve_and_fetch_wiki_nodes(candidates, timeout=wiki_timeout)

    verified_seeds: list[str] = []
    seed_norm: dict[str, str] = {}
    defs: list[str] = []
    edges: list[tuple[str, str, float]] = []
    node_labels: dict[str, str] = {}
    hop1_candidates: dict[str, float] = {}

    for cand in candidates:
        ck = cand.lower()
        accepted = False

        if ck in wiki_hop1:
            c_title, lead, links = wiki_hop1[ck]
            coh = _context_coherence(f"{c_title} {lead} " + " ".join(links[:8]), prompt_vec, prompt_roots)
            # Multi-word exact Wikipedia title match or context-coherent single-word article
            if (len(cand.split()) >= 2 and coh >= 0.10) or coh >= 0.24:
                accepted = True
                node_labels[ck] = c_title
                if lead and lead not in defs:
                    defs.append(lead)
                for idx, lnk in enumerate(links):
                    lk = lnk.lower()
                    ic = phrase_information_content(lnk)
                    if ic < 0.36:
                        continue
                    w = (0.65 * ic + 0.35 * max(0.2, coh)) / (1.0 + 0.08 * idx)
                    node_labels.setdefault(lk, lnk)
                    edges.append((ck, lk, w))
                    hop1_candidates[lk] = hop1_candidates.get(lk, 0.0) + w

        wn_def, wn_links = _wordnet_verified_hops(cand, prompt_vec, prompt_roots)
        if wn_links:
            accepted = True
            node_labels.setdefault(ck, cand)
            if wn_def and len(defs) < 3 and ck not in wiki_hop1:
                defs.append(wn_def)
            for idx, wlnk in enumerate(wn_links):
                lk = wlnk.lower()
                ic = phrase_information_content(wlnk)
                if ic < 0.38:
                    continue
                w = 0.80 * ic / (1.0 + 0.1 * idx)
                node_labels.setdefault(lk, wlnk)
                edges.append((ck, lk, w))
                hop1_candidates[lk] = hop1_candidates.get(lk, 0.0) + w

        if accepted:
            verified_seeds.append(node_labels.get(ck, cand))
            seed_norm[ck] = node_labels.get(ck, cand)
            if len(verified_seeds) >= max_seeds:
                break

    # Remove seeds from hop1 expansion queue
    for sk in seed_norm:
        hop1_candidates.pop(sk, None)

    # Hop 2: Follow the highest-weighted Hop-1 inline hyperlinks one hop deeper
    top_hop1 = [
        node_labels[lk]
        for lk, _ in sorted(hop1_candidates.items(), key=lambda kv: kv[1], reverse=True)[:max_hop2_queries]
    ]
    if top_hop1:
        wiki_hop2 = _resolve_and_fetch_wiki_nodes(top_hop1, timeout=wiki_timeout)
        for h1_title in top_hop1:
            h1k = h1_title.lower()
            if h1k in wiki_hop2:
                c2, lead2, links2 = wiki_hop2[h1k]
                coh2 = _context_coherence(f"{c2} {lead2}", prompt_vec, prompt_roots)
                if coh2 < 0.10:
                    continue
                if lead2 and len(defs) < 3 and lead2 not in defs:
                    defs.append(lead2)
                for idx, lnk2 in enumerate(links2[:14]):
                    l2k = lnk2.lower()
                    ic2 = phrase_information_content(lnk2)
                    if ic2 < 0.40:
                        continue
                    w2 = 0.72 * ic2 * max(0.25, coh2) / (1.0 + 0.1 * idx)
                    node_labels.setdefault(l2k, lnk2)
                    edges.append((h1k, l2k, w2))

    if not edges:
        return SemanticGraphContext(seeds=verified_seeds, definitional_sentences=defs[:2])

    ppr_scores: dict[str, float] = {}
    if _nx is not None:
        G = _nx.DiGraph()
        for u, v, w in edges:
            if G.has_edge(u, v):
                G[u][v]["weight"] += w
            else:
                G.add_edge(u, v, weight=w)
            rev_w = 0.25 * w
            if G.has_edge(v, u):
                G[v][u]["weight"] += rev_w
            else:
                G.add_edge(v, u, weight=rev_w)

        personalization = {
            n: (phrase_information_content(node_labels.get(n, n)) + 0.5 if n in seed_norm else 0.0)
            for n in G.nodes()
        }
        if sum(personalization.values()) > 0:
            try:
                ppr_scores = _nx.pagerank(G, alpha=0.82, personalization=personalization, weight="weight")
            except ImportError:
                from networkx.algorithms.link_analysis.pagerank_alg import _pagerank_python

                ppr_scores = _pagerank_python(G, alpha=0.82, personalization=personalization, weight="weight")
    else:
        for _u, v, w in edges:
            ppr_scores[v] = ppr_scores.get(v, 0.0) + w

    ranked_concepts: list[tuple[str, float]] = []
    for nk, sc in sorted(ppr_scores.items(), key=lambda kv: kv[1], reverse=True):
        if nk in seed_norm or nk in prompt_low:
            continue
        label = node_labels.get(nk, nk)
        clean_label = re.sub(
            r"\s*\((?:programming language|operating system|computer science|disambiguation)\)",
            "",
            label,
            flags=re.IGNORECASE,
        ).strip()
        if phrase_information_content(clean_label) < 0.38:
            continue
        ranked_concepts.append((clean_label, round(sc, 5)))
        if len(ranked_concepts) >= 14:
            break

    return SemanticGraphContext(
        seeds=verified_seeds,
        ppr_concepts=ranked_concepts,
        definitional_sentences=defs[:2],
    )
