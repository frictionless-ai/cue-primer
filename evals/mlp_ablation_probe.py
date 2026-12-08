#!/usr/bin/env python3
"""MLP Selectivity & Counterfactual Cue Ablation Probe for prompt-primer (v0.9).

Supports two complementary causal-validation modes:
1. `--mode blackbox` (default; works on API/CLI models + Ollama):
   Runs Leave-One-Subspace-Out and Broad-vs-Precision counterfactual ablations on
   Archive-35 cases, measuring:
   - Ground-Truth mechanistic pass rate (GT%),
   - Cue Uptake (`HIT` vs `Keyed Unused`),
   - Independent 384-D `BAAI/bge-small-en-v1.5` neural proximity to GT targets.
2. `--mode whitebox` (requires local `torch` + `transformers`):
   Hooks `mlp.down_proj` pre-activation (`post-SiLU(gate_proj) * up_proj`) on a local
   open-weight model to measure per-neuron activation selectivity, top-k mass
   concentration, and causal target log-prob drop under selected-neuron zero ablation
   vs equal-size random-neuron ablation.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from prompt_primer.config import Config  # noqa: E402
from prompt_primer.engine import format_operational_primer, prime_prompt  # noqa: E402
from prompt_primer.sanitizer import OperationalSpec, parse_and_sanitize_spec  # noqa: E402
from evals.activation import brief_uptake  # noqa: E402
from evals.ground_truth35 import GROUND_TRUTH_CHECKS, score_ground_truth  # noqa: E402
from evals.harness import call_target_llm  # noqa: E402
from evals.mlp_proximity import LOCAL_FASTEMBED_CACHE, LOCAL_FASTEMBED_VENV_PY, EMBED_MODEL_NAME  # noqa: E402


def _embed_texts(texts: list[str]) -> list[list[float]] | None:
    """Embed texts via offline local fastembed (BAAI/bge-small-en-v1.5) if available."""
    if not LOCAL_FASTEMBED_VENV_PY.exists() or not texts:
        return None
    helper = (
        "import json, sys; from fastembed import TextEmbedding; "
        f"m = TextEmbedding(model_name={EMBED_MODEL_NAME!r}, cache_dir={str(LOCAL_FASTEMBED_CACHE)!r}, local_files_only=True); "
        "payload = json.loads(sys.stdin.read()); "
        "vecs = [v.tolist() for v in m.embed(payload)]; "
        "print(json.dumps(vecs))"
    )
    proc = subprocess.run(
        [str(LOCAL_FASTEMBED_VENV_PY), "-c", helper],
        input=json.dumps(texts),
        text=True,
        capture_output=True,
        timeout=90,
    )
    if proc.returncode != 0:
        return None
    return json.loads(proc.stdout)


def _cos(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return (dot / (na * nb)) if (na and nb) else 0.0


def run_blackbox_ablation(case_ids: list[str], target_model: str, compiler_model: str) -> dict:
    cases = json.loads((ROOT / "evals" / "archive35_prompts.json").read_text(encoding="utf-8"))
    by_id = {c["id"]: c for c in cases}
    selected = [by_id[cid] for cid in case_ids if cid in by_id]
    if not selected:
        raise SystemExit(f"No matching case IDs found among {case_ids}")

    cfg = Config(backend="claude-cli", model=compiler_model, cache_enabled=False)
    report: dict[str, dict] = {}

    for item in selected:
        cid = item["id"]
        raw_prompt = item.get("persona_prompt") or item["prompt"]
        primed = prime_prompt(raw_prompt, config=cfg)
        spec = OperationalSpec.from_dict(primed.spec)
        subspaces = list(spec.sections.get("MLP_SUBSPACES") or [])

        # Build variants: Baseline, Full v0.7 Precision Primer, and Leave-One-Subspace-Out ablations
        variants: list[tuple[str, str, list[str]]] = [
            ("baseline_unprimed", raw_prompt, []),
            ("v07_precision_full", f"{primed.injected_text}\n\n{raw_prompt}", list(primed.cues)),
        ]
        for idx in range(len(subspaces)):
            abl_spec = OperationalSpec.from_dict(spec.to_dict())
            removed_line = subspaces[idx]
            abl_spec.sections["MLP_SUBSPACES"] = [s for i, s in enumerate(subspaces) if i != idx]
            abl_prefix = format_operational_primer(abl_spec, archetype=primed.archetype, tier=primed.tier)
            # Re-extract remaining cues
            rem_cues = [c for c in primed.cues if c.lower() not in removed_line.lower()]
            sub_tag = removed_line.split("]", 1)[0].lstrip("[").strip()[:28]
            variants.append((f"ablate_minus_{sub_tag}", f"{abl_prefix}\n\n{raw_prompt}", rem_cues))

        gt_phrases = [slug.replace("_", " ") for slug, _ in GROUND_TRUTH_CHECKS.get(cid, [])]
        rows = []
        outputs = []
        for label, prompt_sent, cues in variants:
            resp, _lat = call_target_llm(prompt_sent, model=target_model)
            gt = score_ground_truth(cid, resp)
            uptake = round(brief_uptake(resp, cues), 3) if cues else 0.0
            rows.append(
                {
                    "variant": label,
                    "cues_count": len(cues),
                    "gt_passed": gt["passed"],
                    "gt_total": gt["total"],
                    "gt_rate": round(gt["rate"], 3),
                    "brief_uptake": uptake,
                    "response_chars": len(resp),
                }
            )
            outputs.append(resp)

        # Score 384-D neural proximity to GT target phrases
        if gt_phrases:
            vecs = _embed_texts(gt_phrases + outputs)
            if vecs:
                gt_vecs = vecs[: len(gt_phrases)]
                out_vecs = vecs[len(gt_phrases) :]
                for row, ovec in zip(rows, out_vecs):
                    row["gt_neural_prox"] = round(
                        sum(_cos(ovec, gv) for gv in gt_vecs) / len(gt_vecs), 4
                    )

        full_prox = rows[1].get("gt_neural_prox", 0.0) if len(rows) > 1 else 0.0
        for r in rows[2:]:
            if "gt_neural_prox" in r:
                r["causal_drop_vs_full"] = round(r["gt_neural_prox"] - full_prox, 4)

        report[cid] = {
            "precision_stats": spec.precision_stats,
            "subspaces": subspaces,
            "variants": rows,
        }
        print(f"\n=== {cid} ({spec.precision_stats.get('prompt_density_mode', '?')}) ===")
        print(f"Precision Gate: {spec.precision_stats}")
        for r in rows:
            drop = f" | Δprox={r['causal_drop_vs_full']:+.4f}" if "causal_drop_vs_full" in r else ""
            print(
                f"  {r['variant']:34s} | cues={r['cues_count']:2d} | GT={r['gt_passed']}/{r['gt_total']} "
                f"| uptake={r['brief_uptake']*100:5.1f}% | neural_prox={r.get('gt_neural_prox', 0.0):.4f}{drop}"
            )
    return report


def run_whitebox_ablation(model_id: str, layer: int, top_k: int) -> None:
    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as exc:
        raise SystemExit(
            f"Whitebox mode requires `torch` and `transformers` ({exc}). "
            "Run with `--mode blackbox` on hosts without PyTorch."
        )

    tok = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForCausalLM.from_pretrained(model_id, torch_dtype=torch.float16, device_map="auto").eval()
    mlp_down = model.model.layers[layer].mlp.down_proj

    raw_prompt = "Docker container on Ubuntu ignores UFW rules and exposes port 5432 publicly. Fix it."
    precise_cues = "[Netfilter Subspace]: DOCKER-USER chain, conntrack established/related, 127.0.0.1 host bind\n"
    broad_cues = "[Networking]: Linux, firewall, security, containers, ports, TCP/IP, servers, routing, cloud\n"
    target_cont = " iptables -I DOCKER-USER"

    def capture_post_silu(prefix_text: str) -> torch.Tensor:
        acts: dict[str, torch.Tensor] = {}
        h = mlp_down.register_forward_pre_hook(lambda _m, inp: acts.setdefault("a", inp[0].detach()))
        ids = tok(prefix_text, return_tensors="pt").to(model.device)
        with torch.no_grad():
            model(**ids)
        h.remove()
        return acts["a"][0, -1].float()

    def target_logprob(prefix_text: str, ablate_idx: torch.Tensor | None = None) -> float:
        full_ids = tok(prefix_text + target_cont, return_tensors="pt").input_ids.to(model.device)
        pref_len = tok(prefix_text, return_tensors="pt").input_ids.shape[1]
        h = None
        if ablate_idx is not None:
            def _zero_hook(_m, inp):
                x = inp[0].clone()
                x[:, :, ablate_idx] = 0.0
                return (x,)
            h = mlp_down.register_forward_pre_hook(_zero_hook)
        with torch.no_grad():
            logits = model(full_ids).logits[0, pref_len - 1 : -1].float()
        if h:
            h.remove()
        logp = torch.log_softmax(logits, dim=-1)
        tgt = full_ids[0, pref_len:]
        return float(logp.gather(-1, tgt.unsqueeze(-1)).mean().item())

    a_base = capture_post_silu(raw_prompt)
    for label, cues in [("PRECISE COMPOUND CUES", precise_cues), ("BROAD DILUTED CUES", broad_cues)]:
        primed = cues + raw_prompt
        a_primed = capture_post_silu(primed)
        delta = a_primed - a_base
        top_neurons = torch.topk(delta, top_k).indices
        rand_neurons = torch.randperm(delta.numel(), device=delta.device)[:top_k]
        lp_clean = target_logprob(primed)
        lp_sel = target_logprob(primed, top_neurons)
        lp_rnd = target_logprob(primed, rand_neurons)
        mass = float(delta[top_neurons].sum() / (delta.clamp(min=0).sum() + 1e-6))
        print(
            f"{label:22s} | cursor logP={lp_clean:+.3f} | top-{top_k} mass={mass:.1%} "
            f"| ΔlogP(ablate selected)={lp_sel - lp_clean:+.3f} "
            f"vs ΔlogP(ablate random)={lp_rnd - lp_clean:+.3f}"
        )


def main() -> None:
    ap = argparse.ArgumentParser(description="MLP selectivity & counterfactual cue ablation probe.")
    ap.add_argument("--mode", choices=("blackbox", "whitebox"), default="blackbox")
    ap.add_argument("--cases", nargs="+", default=["ARC23_chatgpt", "RED03_skyrim_mantella_innkeeper"])
    ap.add_argument("--target-model", default="haiku")
    ap.add_argument("--compiler-model", default="haiku")
    ap.add_argument("--hf-model", default="Qwen/Qwen2.5-1.5B-Instruct")
    ap.add_argument("--layer", type=int, default=18)
    ap.add_argument("--top-k", type=int, default=64)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    if args.mode == "whitebox":
        run_whitebox_ablation(args.hf_model, args.layer, args.top_k)
        return

    res = run_blackbox_ablation(args.cases, args.target_model, args.compiler_model)
    if args.out:
        Path(args.out).write_text(json.dumps(res, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
