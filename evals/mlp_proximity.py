#!/usr/bin/env python3
"""Downstream MLP Feature Subspace & Word-Proximity Analyzer for prompt-primer.

Why this exists
---------------
In modern SwiGLU / GeLU Transformer FFNs (Geva et al., 2021 "Transformer Feed-Forward Layers
Are Key-Value Memories"; Anthropic SAE Monosemanticity 2023-2024), downstream MLP value vectors
fire when the contextual residual stream aligns (high inner-product / cosine) with specific
mechanistic feature directions, whereas generic persona labels ("You are a world-class expert")
primarily steer broad stylistic register directions.

When evaluating black-box or API-served models where internal layer tensors are inaccessible, we
measure observable feature activation across three complementary signals:
1. Unbiased Target Feature Atlas per prompt (combining independent Ground-Truth engineering
   mechanisms, Cross-Condition Consensus technical identifiers, and Specialist Subspace anchors).
2. Continuous Word-to-Activator Proximity P(response, target) in [0, 1] combining:
   - Exact canonical identifier / ground-truth mechanism hit (1.00),
   - Subword / character-3-gram BPE morphological overlap (Layer-0 token-embedding sharing),
   - 384-D Transformer neural cosine similarity (`BAAI/bge-small-en-v1.5` via offline ONNX
     `fastembed`, with a pure-Python subword TF-IDF fallback on hosts without ONNX/fastembed),
   plus the exact closest words/span in each response and Input-Prefix Keying -> Output Firing state.
3. 2D SVD Subspace Constellation coordinates projecting the raw prompt, target MLP activators,
   and all 4 conditions' response representations into a shared 2D semantic plane.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

EVALS_DIR = Path(__file__).resolve().parent
ROOT = EVALS_DIR.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evals.activation import technical_terms  # noqa: E402
from evals.ground_truth35 import GROUND_TRUTH_CHECKS, score_ground_truth  # noqa: E402

LOCAL_FASTEMBED_VENV_PY = Path("/run/media/brunner56/MyBook/semantic-index/.venv/bin/python")
LOCAL_FASTEMBED_CACHE = Path("/run/media/brunner56/MyBook/semantic-index/cache/fastembed")
EMBED_MODEL_NAME = "BAAI/bge-small-en-v1.5"

COND_ORDER = ("cue_primer_on", "persona_plus_primer", "expert_persona", "baseline_off")

_SUBSPACE_LINE_RE = re.compile(r"^\s*-\s*\[([^\]]{2,50})\]\s*:\s*(.+)$")
_PRIMER_BLOCK_RE = re.compile(
    r"<(?:context|operational)_primer[^>]*>([\s\S]*?)</(?:context|operational)_primer>",
    re.IGNORECASE,
)
_CODE_FENCE_RE = re.compile(r"```[\w+-]*\n([\s\S]*?)```")
_NON_WORD_RE = re.compile(r"[^a-z0-9_./:+-]+")


def _humanize_check_name(check_name: str) -> tuple[str, str]:
    """Turn a ground-truth check slug into (subspace_label, descriptive_target_phrase)."""
    clean = check_name.replace("_", " ").strip()
    low = clean.lower()
    if any(k in low for k in ("sudo", "selinux", "init t", "security", "auth", "sso", "av ", "audit2allow")):
        sub = "Security & Privilege"
    elif any(k in low for k in ("dns", "cloudflare", "traefik", "route", "metric", "vip", "proxy", "docker", "tls", "nxdomain", "vhost", "sni")):
        sub = "Networking & Routing"
    elif any(k in low for k in ("vram", "vulkan", "moe", "kv cache", "prefill", "threads", "ram", "llamacpp", "ngl", "model")):
        sub = "Compute & Inference"
    elif any(k in low for k in ("no ", "excludes", "respects", "honors", "does not", "avoids", "verbatim", "at least")):
        sub = "Invariants & Boundaries"
    else:
        sub = "Core Mechanism"
    return sub, clean


def _parse_primer_subspaces(prompt_sent: str) -> list[tuple[str, str]]:
    """Extract (subspace_name, primitive_term) pairs from an <operational_primer> block."""
    m = _PRIMER_BLOCK_RE.search(prompt_sent or "")
    if not m:
        return []
    body = m.group(1)
    pairs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for line in body.splitlines():
        sm = _SUBSPACE_LINE_RE.match(line)
        if not sm:
            continue
        sub_name = sm.group(1).strip()
        for raw_item in re.split(r"[,;]", sm.group(2)):
            term = raw_item.strip().strip("`").strip()
            if len(term) < 3 or len(term) > 68:
                continue
            key = term.lower()
            if key not in seen:
                seen.add(key)
                pairs.append((sub_name, term))
    return pairs


def _extract_input_prefix(cond_key: str, prompt_sent: str, raw_prompt: str) -> str:
    """Return ONLY the added priming/persona prefix (excluding the user's raw prompt)."""
    s = prompt_sent or ""
    if raw_prompt and raw_prompt in s:
        s = s.replace(raw_prompt, " ")
    return s.strip()


def extract_target_activators(row: dict[str, Any], max_targets: int = 12) -> list[dict[str, Any]]:
    """Build an unbiased, multi-source Target Downstream MLP Activator list for a case."""
    case_id = str(row.get("id", ""))
    base_id = case_id.replace("_custom", "")
    raw_prompt = str(row.get("prompt", ""))
    prompt_low = raw_prompt.lower()
    prompt_terms = technical_terms(raw_prompt)
    runs = row.get("runs", {}) or {}

    targets: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    def _add_target(label: str, query_text: str, subspace: str, source: str, gt_slug: str = "") -> None:
        norm = re.sub(r"\s+", " ", label.strip())
        key = norm.lower()
        if not norm or key in seen_keys:
            return
        seen_keys.add(key)
        targets.append(
            {
                "id": f"T{len(targets) + 1:02d}",
                "label": norm,
                "query": query_text.strip(),
                "subspace": subspace,
                "source": source,  # "ground_truth" | "consensus" | "subspace"
                "gt_slug": gt_slug,
            }
        )

    # 1. Objective Ground-Truth Engineering Mechanisms (4 per Archive-35 case, or multi-turn checks)
    if base_id in GROUND_TRUTH_CHECKS:
        for slug, _ in GROUND_TRUTH_CHECKS[base_id]:
            sub, phrase = _humanize_check_name(slug)
            _add_target(
                label=slug.replace("_", " "),
                query_text=f"{phrase} technical mechanism and exact command or setting",
                subspace=sub,
                source="ground_truth",
                gt_slug=slug,
            )
    else:
        # Multi-turn or custom rows that already carry matched/missed invariant names
        sample_run = next(iter(runs.values()), {}) if runs else {}
        for slug in list(sample_run.get("matched_invariants", [])) + list(sample_run.get("missed_invariants", [])):
            sub, phrase = _humanize_check_name(str(slug))
            _add_target(
                label=str(slug).replace("_", " "),
                query_text=phrase,
                subspace=sub,
                source="ground_truth",
                gt_slug=str(slug),
            )

    # 2. Cross-Condition Consensus / Blind-Winner Novel Technical Identifiers (two-sided, non-circular!)
    # Prioritize novel technical terms used by >=2 conditions (incl. Expert Persona & Baseline)
    term_cond_freq: Counter[str] = Counter()
    pretty_form: dict[str, str] = {}
    primer_cues_low = {
        c.lower() for c in (runs.get("cue_primer_on", {}).get("cue_result", {}).get("cues", []) or [])
    }
    winner_key = (row.get("judge") or {}).get("winner", "")

    for ck, rc in runs.items():
        resp = str((rc or {}).get("response_text", ""))
        novel = technical_terms(resp) - prompt_terms
        for t in novel:
            if len(t) < 3 or t in prompt_low or t.isdigit():
                continue
            term_cond_freq[t] += 1
            if ck == winner_key:
                term_cond_freq[t] += 1  # slight tie-break toward blind-judge winner
            pretty_form.setdefault(t, t)

    # Sort consensus candidates: prefer high specificity (flags, snake_case, dotted, uppercase acronyms)
    def _specificity(term: str, score: int) -> tuple[int, int, int]:
        has_struct = int(bool(re.search(r"[-_./:]|[0-9]", term)))
        non_primer_bonus = int(term not in primer_cues_low)
        return (score, has_struct + non_primer_bonus, min(len(term), 28))

    ranked_consensus = sorted(
        ((t, sc) for t, sc in term_cond_freq.items() if sc >= 2),
        key=lambda x: _specificity(x[0], x[1]),
        reverse=True,
    )
    for t, _ in ranked_consensus[:4]:
        _add_target(
            label=pretty_form[t],
            query_text=f"{pretty_form[t]} technical parameter mechanism usage",
            subspace="Consensus Domain Primitives",
            source="consensus",
        )

    # 3. Domain Subspace Anchors (from structured `[Subspace]: ...`, `cue_result.cues`, or `<context_primer>` text)
    on_run = runs.get("cue_primer_on") or runs.get("persona_plus_primer") or {}
    sub_pairs = _parse_primer_subspaces(str(on_run.get("prompt_sent", "")))
    if not sub_pairs:
        for c in (on_run.get("cue_result", {}) or {}).get("cues", []) or []:
            sub_pairs.append(("Domain Concepts", str(c)))
    if not sub_pairs:
        pm = _PRIMER_BLOCK_RE.search(str(on_run.get("prompt_sent", "")))
        if pm:
            for t in sorted(technical_terms(pm.group(1)) - prompt_terms)[:8]:
                sub_pairs.append(("Domain Concepts", t))

    # Pick evenly across distinct subspaces so every subspace is represented on the radar
    by_sub: dict[str, list[str]] = {}
    for sname, term in sub_pairs:
        if term.lower() in prompt_low:
            continue
        by_sub.setdefault(sname, []).append(term)

    round_idx = 0
    while len(targets) < max_targets and by_sub:
        added_any = False
        for sname in list(by_sub.keys()):
            items = by_sub[sname]
            if round_idx < len(items) and len(targets) < max_targets:
                term = items[round_idx]
                _add_target(
                    label=term,
                    query_text=f"{sname}: {term}",
                    subspace=sname,
                    source="subspace",
                )
                added_any = True
        if not added_any:
            break
        round_idx += 1

    return targets[:max_targets]


def split_into_spans(text: str, max_spans: int = 80) -> list[str]:
    """Split markdown/code text into compact mechanistic clauses/lines for span-level alignment."""
    if not text or not text.strip():
        return []
    raw_lines: list[str] = []
    # Keep code lines as high-signal spans
    for m in _CODE_FENCE_RE.finditer(text):
        for cl in m.group(1).splitlines():
            s = cl.strip()
            if 4 <= len(s) <= 180 and not s.startswith("#!"):
                raw_lines.append(s)

    # Strip huge code fences from prose pass to avoid duplicating
    prose = _CODE_FENCE_RE.sub("\n", text)
    for line in prose.splitlines():
        s = re.sub(r"^[#>*\-\d.)\s]+", "", line).strip()
        if len(s) < 6:
            continue
        if len(s) <= 170:
            raw_lines.append(s)
        else:
            # Split long paragraphs on sentence boundaries
            for sent in re.split(r"(?<=[.!?;])\s+", s):
                sent = sent.strip()
                if 6 <= len(sent) <= 200:
                    raw_lines.append(sent)
                elif len(sent) > 200:
                    words = sent.split()
                    for i in range(0, len(words), 18):
                        chunk = " ".join(words[i : i + 22])
                        if len(chunk) >= 10:
                            raw_lines.append(chunk)

    deduped: list[str] = []
    seen: set[str] = set()
    for sp in raw_lines:
        k = sp.lower()
        if k not in seen:
            seen.add(k)
            deduped.append(sp)
        if len(deduped) >= max_spans:
            break
    return deduped


def _char_ngrams(s: str, n: int = 3) -> Counter[str]:
    norm = re.sub(r"\s+", " ", s.lower()).strip()
    if len(norm) < n:
        return Counter({norm: 1}) if norm else Counter()
    return Counter(norm[i : i + n] for i in range(len(norm) - n + 1))


def subword_similarity(span: str, target_label: str) -> float:
    """Morphological / BPE-like sub-token + character-3-gram similarity in [0, 1]."""
    sp_low = span.lower()
    tg_low = target_label.lower().strip("`")
    if not sp_low or not tg_low:
        return 0.0
    if tg_low in sp_low:
        # Exact substring match (with word-boundary check for short tokens)
        if len(tg_low) >= 5 or re.search(rf"(?<![\w-]){re.escape(tg_low)}(?![\w-])", sp_low):
            return 1.0

    t_toks = [w for w in _NON_WORD_RE.split(tg_low) if len(w) >= 2]
    s_toks = set(w for w in _NON_WORD_RE.split(sp_low) if len(w) >= 2)
    tok_recall = (sum(1 for w in t_toks if w in s_toks) / len(t_toks)) if t_toks else 0.0

    g_t = _char_ngrams(tg_low, 3)
    g_s = _char_ngrams(sp_low, 3)
    if not g_t or not g_s:
        return tok_recall
    overlap = sum(min(cnt, g_s[g]) for g, cnt in g_t.items())
    # Asymmetric containment weighted toward target coverage so a 15-word sentence isn't penalized for length
    gram_cov = overlap / max(1, sum(g_t.values()))
    return min(0.96, 0.55 * tok_recall + 0.45 * gram_cov)


class EmbeddingEngine:
    """Offline 384-D BAAI/bge-small-en-v1.5 ONNX embedder with pure-Python fallback."""

    def __init__(self) -> None:
        self.mode = "subword_tfidf_fallback"
        self._model = None
        self._np = None
        self._try_load_inprocess()

    def _try_load_inprocess(self) -> None:
        try:
            if LOCAL_FASTEMBED_CACHE.exists():
                os.environ.setdefault("FASTEMBED_CACHE_PATH", str(LOCAL_FASTEMBED_CACHE))
                os.environ.setdefault("HF_HUB_OFFLINE", "1")
            import numpy as np  # type: ignore
            from fastembed import TextEmbedding  # type: ignore

            kwargs: dict[str, Any] = {"threads": 3}
            if LOCAL_FASTEMBED_CACHE.exists():
                kwargs["cache_dir"] = str(LOCAL_FASTEMBED_CACHE)
                kwargs["local_files_only"] = True
            self._model = TextEmbedding(EMBED_MODEL_NAME, **kwargs)
            self._np = np
            self.mode = f"neural_onnx ({EMBED_MODEL_NAME}, 384-D)"
        except Exception:
            self._model = None

    def embed_texts(self, texts: list[str]) -> tuple[list[list[float]], str]:
        if not texts:
            return [], self.mode
        if self._model is not None:
            vecs = [v.tolist() for v in self._model.embed(texts, batch_size=128)]
            return vecs, self.mode

        # If called from homebrew python3 while local semantic-index venv exists, delegate batch once!
        if LOCAL_FASTEMBED_VENV_PY.exists() and Path(sys.executable).resolve() != LOCAL_FASTEMBED_VENV_PY.resolve():
            try:
                helper = (
                    "import os,sys,json\n"
                    f"os.environ['FASTEMBED_CACHE_PATH']={str(LOCAL_FASTEMBED_CACHE)!r}\n"
                    "os.environ['HF_HUB_OFFLINE']='1'\n"
                    "from fastembed import TextEmbedding\n"
                    "txts=json.loads(sys.stdin.read())\n"
                    f"m=TextEmbedding({EMBED_MODEL_NAME!r}, cache_dir=os.environ['FASTEMBED_CACHE_PATH'], local_files_only=True)\n"
                    "print(json.dumps([[round(float(x),5) for x in v] for v in m.embed(txts)]))\n"
                )
                proc = subprocess.run(
                    [str(LOCAL_FASTEMBED_VENV_PY), "-c", helper],
                    input=json.dumps(texts),
                    text=True,
                    capture_output=True,
                    timeout=60,
                    check=True,
                )
                vecs = json.loads(proc.stdout)
                return vecs, f"neural_onnx ({EMBED_MODEL_NAME}, 384-D)"
            except Exception:
                pass

        # Pure-Python deterministic hashed 256-D character-3-gram + word L2-normalized vectors
        dim = 256
        out: list[list[float]] = []
        for txt in texts:
            v = [0.0] * dim
            for tok in _NON_WORD_RE.split(txt.lower()):
                if len(tok) >= 2:
                    h = hash(("w", tok))
                    v[h % dim] += 1.6
            for ng, cnt in _char_ngrams(txt, 3).items():
                h = hash(("g", ng))
                v[h % dim] += 0.5 * cnt
            norm = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / norm for x in v])
        return out, "subword_hashed_256d_fallback"


_ENGINE_SINGLETON: EmbeddingEngine | None = None


def get_embedder() -> EmbeddingEngine:
    global _ENGINE_SINGLETON
    if _ENGINE_SINGLETON is None:
        _ENGINE_SINGLETON = EmbeddingEngine()
    return _ENGINE_SINGLETON


def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _calibrate_cosine(raw_cos: float, is_neural: bool) -> float:
    """Calibrate BGE-small cosine (baseline unrelated tech prose ~0.50, strong match ~0.88) to [0, 0.96]."""
    if not is_neural:
        return max(0.0, min(0.95, raw_cos))
    # Empirical BGE-small anchor calibration: 0.50 -> 0.05, 0.67 -> 0.62 (NEAR), 0.82 -> 0.86 (HIT), 0.90 -> 0.96
    if raw_cos <= 0.48:
        return max(0.0, (raw_cos - 0.35) * 0.38)
    if raw_cos <= 0.70:
        return 0.05 + (raw_cos - 0.48) / (0.70 - 0.48) * 0.62  # 0.48->0.05, 0.67->0.585, 0.70->0.67
    return min(0.97, 0.67 + (raw_cos - 0.70) / (0.90 - 0.70) * 0.30)


def _svd_2d(vectors: list[list[float]]) -> list[tuple[float, float]]:
    """Project L2-normalized vectors onto their top-2 principal axes in [-1, 1]^2."""
    n = len(vectors)
    if n == 0:
        return []
    if n == 1:
        return [(0.0, 0.0)]
    dim = len(vectors[0])
    mean = [sum(v[d] for v in vectors) / n for d in range(dim)]
    centered = [[v[d] - mean[d] for d in range(dim)] for v in vectors]

    try:
        import numpy as np  # type: ignore

        mat = np.asarray(centered, dtype=np.float64)
        u, s, _ = np.linalg.svd(mat, full_matrices=False)
        coords_x = (u[:, 0] * (s[0] if len(s) > 0 else 1.0)).tolist()
        coords_y = (u[:, 1] * (s[1] if len(s) > 1 else 0.0)).tolist() if u.shape[1] > 1 else [0.0] * n
    except Exception:
        # Pure-Python power iteration for top-2 right singular vectors
        def _power_axis(mat_rows: list[list[float]]) -> list[float]:
            vec = [math.sin(i + 1.0) for i in range(dim)]
            for _ in range(25):
                # v_new = X^T (X vec)
                proj = [sum(row[d] * vec[d] for d in range(dim)) for row in mat_rows]
                nxt = [sum(mat_rows[r][d] * proj[r] for r in range(n)) for d in range(dim)]
                norm = math.sqrt(sum(x * x for x in nxt)) or 1.0
                vec = [x / norm for x in nxt]
            return vec

        ax1 = _power_axis(centered)
        coords_x = [sum(row[d] * ax1[d] for d in range(dim)) for row in centered]
        deflated = [[centered[r][d] - coords_x[r] * ax1[d] for d in range(dim)] for r in range(n)]
        ax2 = _power_axis(deflated)
        coords_y = [sum(row[d] * ax2[d] for d in range(dim)) for row in deflated]

    max_abs_x = max(abs(x) for x in coords_x) or 1.0
    max_abs_y = max(abs(y) for y in coords_y) or 1.0
    return [(round(x / max_abs_x, 4), round(y / max_abs_y, 4)) for x, y in zip(coords_x, coords_y)]


def analyze_dataset_mlp_proximity(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute target MLP activators, continuous word proximity, and 2D constellation for a dataset."""
    embedder = get_embedder()

    # Collect every string across all rows in ONE batched embedding pass so 35 prompts finish in ~3-5s!
    prepared: list[dict[str, Any]] = []
    unique_texts: list[str] = []
    text_to_idx: dict[str, int] = {}

    def _reg(txt: str) -> int:
        t = (txt or "").strip() or "(empty)"
        idx = text_to_idx.get(t)
        if idx is None:
            idx = len(unique_texts)
            text_to_idx[t] = idx
            unique_texts.append(t)
        return idx

    for row in rows:
        targets = extract_target_activators(row)
        raw_prompt = str(row.get("prompt", ""))
        runs = row.get("runs", {}) or {}
        active_conds = [c for c in COND_ORDER if c in runs]

        t_q_idxs = [_reg(t["query"]) for t in targets]
        raw_idx = _reg(raw_prompt[:600])

        cond_spans: dict[str, list[str]] = {}
        cond_span_idxs: dict[str, list[int]] = {}
        cond_pref_spans: dict[str, list[str]] = {}
        cond_pref_idxs: dict[str, list[int]] = {}
        cond_gt: dict[str, dict[str, bool]] = {}

        base_id = str(row.get("id", "")).replace("_custom", "")
        for ck in active_conds:
            rc = runs[ck] or {}
            resp = str(rc.get("response_text", ""))
            spans = split_into_spans(resp, max_spans=38)
            cond_spans[ck] = spans
            cond_span_idxs[ck] = [_reg(sp) for sp in spans]

            prefix_only = _extract_input_prefix(ck, str(rc.get("prompt_sent", "")), raw_prompt)
            pspans = split_into_spans(prefix_only, max_spans=18) if prefix_only else []
            cond_pref_spans[ck] = pspans
            cond_pref_idxs[ck] = [_reg(sp) for sp in pspans]

            # Map ground-truth boolean hits
            gt_map: dict[str, bool] = {}
            if base_id in GROUND_TRUTH_CHECKS:
                gt_res = score_ground_truth(base_id, resp)
                for m in gt_res["matched"]:
                    gt_map[m] = True
                for m in gt_res["missed"]:
                    gt_map[m] = False
            else:
                for m in rc.get("matched_invariants", []) or []:
                    gt_map[str(m)] = True
                for m in rc.get("missed_invariants", []) or []:
                    gt_map[str(m)] = False
            cond_gt[ck] = gt_map

        prepared.append(
            {
                "row": row,
                "targets": targets,
                "t_q_idxs": t_q_idxs,
                "raw_idx": raw_idx,
                "active_conds": active_conds,
                "cond_spans": cond_spans,
                "cond_span_idxs": cond_span_idxs,
                "cond_pref_spans": cond_pref_spans,
                "cond_pref_idxs": cond_pref_idxs,
                "cond_gt": cond_gt,
            }
        )

    all_vecs, engine_label = embedder.embed_texts(unique_texts)
    is_neural = engine_label.startswith("neural_onnx")

    cases_out: dict[str, Any] = {}
    agg_totals: dict[str, dict[str, float]] = {}

    for item in prepared:
        row = item["row"]
        cid = str(row.get("id", ""))
        targets = item["targets"]
        active_conds = item["active_conds"]
        if not targets:
            continue

        matrix: list[dict[str, Any]] = []
        subspace_buckets: dict[str, dict[str, list[float]]] = {}
        cond_best_vec_accum: dict[str, list[list[float]]] = {ck: [] for ck in active_conds}
        cond_summary: dict[str, dict[str, Any]] = {
            ck: {
                "mean_proximity": 0.0,
                "independent_proximity": 0.0,
                "hits": 0,
                "near_misses": 0,
                "cold_misses": 0,
                "primed_hits": 0,
                "inferred_hits": 0,
                "total_targets": len(targets),
            }
            for ck in active_conds
        }

        indep_counts: dict[str, list[float]] = {ck: [] for ck in active_conds}

        for ti, tgt in enumerate(targets):
            t_vec = all_vecs[item["t_q_idxs"][ti]]
            sub = tgt["subspace"]
            subspace_buckets.setdefault(sub, {ck: [] for ck in active_conds})
            cells: dict[str, Any] = {}

            for ck in active_conds:
                spans = item["cond_spans"][ck]
                s_idxs = item["cond_span_idxs"][ck]
                gt_slug = tgt.get("gt_slug", "")
                gt_exact = bool(gt_slug and item["cond_gt"][ck].get(gt_slug, False))

                best_cos = 0.0
                best_sub = 0.0
                best_score = 0.0
                best_span = ""
                best_vec: list[float] | None = None

                for sp, sidx in zip(spans, s_idxs):
                    sv = all_vecs[sidx]
                    rcos = _dot(t_vec, sv)
                    cal = _calibrate_cosine(rcos, is_neural)
                    sw = subword_similarity(sp, tgt["label"])
                    sc = 1.0 if sw >= 0.99 else max(cal, 0.90 * sw)
                    if sc > best_score:
                        best_score = sc
                        best_cos = rcos
                        best_sub = sw
                        best_span = sp
                        best_vec = sv

                if gt_exact:
                    best_score = max(best_score, 0.96 if best_sub < 0.99 else 1.0)

                # Input prefix keying score (did the prompt prefix prime near this activator?)
                in_score = 0.0
                for psp, pidx in zip(item["cond_pref_spans"][ck], item["cond_pref_idxs"][ck]):
                    pv = all_vecs[pidx]
                    pcal = _calibrate_cosine(_dot(t_vec, pv), is_neural)
                    psw = subword_similarity(psp, tgt["label"])
                    in_score = max(in_score, 1.0 if psw >= 0.99 else max(pcal, 0.90 * psw))

                keyed = in_score >= 0.68
                if best_score >= 0.80:
                    state = "HIT"
                    causal = "primed_hit" if keyed else "inferred_hit"
                    cond_summary[ck]["hits"] += 1
                    if keyed:
                        cond_summary[ck]["primed_hits"] += 1
                    else:
                        cond_summary[ck]["inferred_hits"] += 1
                elif best_score >= 0.58:
                    state = "NEAR"
                    causal = "near_miss"
                    cond_summary[ck]["near_misses"] += 1
                else:
                    state = "COLD"
                    causal = "keyed_unused" if keyed else "cold_miss"
                    cond_summary[ck]["cold_misses"] += 1

                if best_vec is not None:
                    cond_best_vec_accum[ck].append(best_vec)

                prox_rounded = round(best_score, 4)
                subspace_buckets[sub][ck].append(prox_rounded)
                if tgt["source"] in ("ground_truth", "consensus"):
                    indep_counts[ck].append(prox_rounded)

                cells[ck] = {
                    "proximity": prox_rounded,
                    "raw_cosine": round(best_cos, 4),
                    "subword": round(best_sub, 4),
                    "input_proximity": round(in_score, 4),
                    "input_keyed": keyed,
                    "state": state,
                    "causal": causal,
                    "closest_words": best_span[:125],
                }

            matrix.append({**tgt, "cells": cells})

        # Compute per-condition means & global aggregation
        for ck in active_conds:
            vals = [m["cells"][ck]["proximity"] for m in matrix]
            mean_p = sum(vals) / len(vals) if vals else 0.0
            ind_p = sum(indep_counts[ck]) / len(indep_counts[ck]) if indep_counts[ck] else mean_p
            cond_summary[ck]["mean_proximity"] = round(mean_p, 4)
            cond_summary[ck]["independent_proximity"] = round(ind_p, 4)

            ag = agg_totals.setdefault(
                ck,
                {"cases": 0, "prox_sum": 0.0, "indep_sum": 0.0, "hits": 0, "near": 0, "cold": 0, "targets": 0},
            )
            ag["cases"] += 1
            ag["prox_sum"] += mean_p
            ag["indep_sum"] += ind_p
            ag["hits"] += cond_summary[ck]["hits"]
            ag["near"] += cond_summary[ck]["near_misses"]
            ag["cold"] += cond_summary[ck]["cold_misses"]
            ag["targets"] += len(targets)

        # Subspace radar summary
        subspaces_radar = [
            {
                "subspace": sname,
                "count": len(next(iter(cdict.values()), [])),
                "scores": {
                    ck: round(sum(cdict[ck]) / max(1, len(cdict[ck])), 4) for ck in active_conds
                },
            }
            for sname, cdict in subspace_buckets.items()
        ]

        # 2D SVD Constellation: project targets + raw prompt + each condition's response centroid
        proj_vecs: list[list[float]] = [all_vecs[idx] for idx in item["t_q_idxs"]]
        proj_meta: list[dict[str, Any]] = [
            {"kind": "target", "id": t["id"], "label": t["label"], "subspace": t["subspace"], "source": t["source"]}
            for t in targets
        ]

        # Target centroid for distance metric
        dim = len(proj_vecs[0])
        tgt_centroid = [sum(v[d] for v in proj_vecs) / len(proj_vecs) for d in range(dim)]
        tc_norm = math.sqrt(sum(x * x for x in tgt_centroid)) or 1.0
        tgt_centroid = [x / tc_norm for x in tgt_centroid]

        proj_vecs.append(all_vecs[item["raw_idx"]])
        proj_meta.append({"kind": "raw_prompt", "id": "RAW", "label": "Raw User Prompt"})

        for ck in active_conds:
            bvecs = cond_best_vec_accum[ck]
            if bvecs:
                cvec = [sum(v[d] for v in bvecs) / len(bvecs) for d in range(dim)]
                cn = math.sqrt(sum(x * x for x in cvec)) or 1.0
                cvec = [x / cn for x in cvec]
            else:
                cvec = all_vecs[item["raw_idx"]]
            centroid_align = round(_dot(cvec, tgt_centroid), 4)
            cond_summary[ck]["centroid_cosine"] = centroid_align
            proj_vecs.append(cvec)
            proj_meta.append({"kind": "condition", "id": ck, "label": ck, "centroid_cosine": centroid_align})

        coords = _svd_2d(proj_vecs)
        constellation = [{**meta, "x": xy[0], "y": xy[1]} for meta, xy in zip(proj_meta, coords)]

        cases_out[cid] = {
            "id": cid,
            "conditions": active_conds,
            "summary": cond_summary,
            "subspaces": subspaces_radar,
            "targets": matrix,
            "constellation": constellation,
        }

    dataset_summary = {
        ck: {
            "cases": int(ag["cases"]),
            "mean_proximity": round(ag["prox_sum"] / max(1.0, ag["cases"]), 4),
            "independent_proximity": round(ag["indep_sum"] / max(1.0, ag["cases"]), 4),
            "hit_rate": round(ag["hits"] / max(1.0, ag["targets"]), 4),
            "near_rate": round(ag["near"] / max(1.0, ag["targets"]), 4),
            "cold_rate": round(ag["cold"] / max(1.0, ag["targets"]), 4),
            "total_hits": int(ag["hits"]),
            "total_near": int(ag["near"]),
            "total_cold": int(ag["cold"]),
            "total_targets": int(ag["targets"]),
        }
        for ck, ag in agg_totals.items()
    }

    return {
        "engine": engine_label,
        "thresholds": {"hit": 0.80, "near": 0.58},
        "dataset_summary": dataset_summary,
        "cases": cases_out,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Compute downstream MLP activator proximity maps for an eval JSON")
    ap.add_argument("--input", default=str(EVALS_DIR / "results" / "archive35_eval.json"))
    ap.add_argument("--output", default=str(EVALS_DIR / "results" / "mlp_archive35_map.json"))
    args = ap.parse_args()

    in_path = Path(args.input)
    rows = json.loads(in_path.read_text(encoding="utf-8"))
    result = analyze_dataset_mlp_proximity(rows)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Engine: {result['engine']}")
    for ck, st in result["dataset_summary"].items():
        print(
            f"  {ck:22s}: mean_prox={100*st['mean_proximity']:.1f}% | indep_prox={100*st['independent_proximity']:.1f}% "
            f"| HIT={st['total_hits']}/{st['total_targets']} ({100*st['hit_rate']:.1f}%) "
            f"| NEAR={st['total_near']} ({100*st['near_rate']:.1f}%) | COLD={st['total_cold']} ({100*st['cold_rate']:.1f}%)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
