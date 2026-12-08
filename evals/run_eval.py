"""Run full 3-way evaluation (cue_primer_on vs expert_persona vs baseline_off) and generate REPORT.md."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from prompt_primer.config import Config, load_config  # noqa: E402
from prompt_primer.engine import prime_prompt  # noqa: E402
from evals.dataset import EVAL_DATASET, EvalCase  # noqa: E402
from evals.harness import run_single_condition  # noqa: E402
from evals.judge import judge_case_blind  # noqa: E402

CONDITIONS = ("cue_primer_on", "expert_persona", "baseline_off")


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round((pct / 100.0) * (len(s) - 1)))))
    return round(s[idx], 2)


def _evaluate_case(
    case: EvalCase,
    target_model: str,
    judge_model: str,
    cue_cfg: Config,
    skip_judge: bool,
) -> dict:
    runs = {}
    for cond in CONDITIONS:
        run_cfg = Config(**cue_cfg.to_dict())
        run_cfg.cache_enabled = False
        runs[cond] = run_single_condition(
            raw_prompt=case.prompt,
            invariants=case.invariants,
            condition=cond,
            target_model=target_model,
            cue_cfg=run_cfg,
        )

    off_cfg = Config(
        backend="offline",
        cache_enabled=False,
        max_cues=cue_cfg.max_cues,
        max_tokens=cue_cfg.max_tokens,
    )
    off_res = prime_prompt(case.prompt, config=off_cfg)

    judge_res = None
    if not skip_judge:
        responses = {c: runs[c].response_text for c in CONDITIONS}
        judge_res = judge_case_blind(case.id, case.prompt, responses, judge_model=judge_model)

    return {
        "id": case.id,
        "bucket": case.bucket,
        "prompt": case.prompt,
        "expect_skip": case.expect_skip,
        "runs": {c: asdict(runs[c]) for c in CONDITIONS},
        "offline_preview": {
            "cues": off_res.cues,
            "skipped": off_res.skipped,
            "latency_ms": round(off_res.latency_ms, 2),
            "approx_tokens": off_res.approx_tokens,
        },
        "judge": judge_res,
    }


def _collect_extractor_comparison() -> list[dict]:
    """Compare extractor backends (offline vs ollama/qwen2.5:1.5b vs claude-cli/haiku) on 4 prompts."""
    sample_prompts = [
        "make password login",
        "add redis cache",
        "make this python service dockerfile ready for production",
        "design an elevator controller",
    ]
    rows = []
    for p in sample_prompts:
        row = {"prompt": p}
        for label, cfg in (
            ("offline", Config(backend="offline", cache_enabled=False)),
            ("ollama_pure", Config(backend="ollama", model="qwen2.5:1.5b", cache_enabled=False, hybrid_lexicon=False)),
            ("ollama_hybrid", Config(backend="ollama", model="qwen2.5:1.5b", cache_enabled=False, hybrid_lexicon=True)),
            ("claude_haiku", Config(backend="claude-cli", model="haiku", cache_enabled=False, hybrid_lexicon=False)),
        ):
            res = prime_prompt(p, config=cfg)
            row[label] = {
                "cues": res.cues,
                "latency_ms": round(res.latency_ms, 1),
                "tokens": res.approx_tokens,
                "source": res.source,
            }
        rows.append(row)
    return rows


def compute_summary(results: list[dict], cue_cfg: Config) -> dict:
    active_cases = [r for r in results if not r["expect_skip"]]
    indomain_cases = [r for r in active_cases if r["bucket"] in ("A_lazy_eng", "B_cross_domain", "C_moderate")]
    ood_cases = [r for r in active_cases if r["bucket"] == "E_ood_unseen"]
    neg_cases = [r for r in results if r["expect_skip"]]

    summary: dict = {
        "backend": cue_cfg.backend,
        "model": cue_cfg.model,
        "hybrid_lexicon": cue_cfg.hybrid_lexicon,
        "total_cases": len(results),
        "active_cases": len(active_cases),
        "indomain_cases": len(indomain_cases),
        "ood_cases": len(ood_cases),
        "negative_control_cases": len(neg_cases),
        "conditions": {},
        "hook_stats": {},
    }

    all_lat = [r["runs"]["cue_primer_on"]["cue_result"]["latency_ms"] for r in results]
    active_lat = [r["runs"]["cue_primer_on"]["cue_result"]["latency_ms"] for r in active_cases]
    active_tok = [
        r["runs"]["cue_primer_on"]["cue_result"]["approx_tokens"]
        for r in active_cases
        if not r["runs"]["cue_primer_on"]["cue_result"]["skipped"]
    ]
    neg_skipped = sum(1 for r in neg_cases if r["runs"]["cue_primer_on"]["cue_result"]["skipped"])
    active_fired = sum(1 for r in active_cases if not r["runs"]["cue_primer_on"]["cue_result"]["skipped"])
    sources: dict[str, int] = {}
    for r in results:
        src = r["runs"]["cue_primer_on"]["cue_result"]["source"]
        sources[src] = sources.get(src, 0) + 1

    summary["hook_stats"] = {
        "active_fire_rate_pct": round(100.0 * active_fired / max(1, len(active_cases)), 1),
        "negative_skip_accuracy_pct": round(100.0 * neg_skipped / max(1, len(neg_cases)), 1),
        "p50_latency_ms": _percentile(all_lat, 50),
        "p95_latency_ms": _percentile(all_lat, 95),
        "active_p50_latency_ms": _percentile(active_lat, 50),
        "mean_injected_tokens_when_active": round(statistics.mean(active_tok), 2) if active_tok else 0.0,
        "sources": sources,
    }

    for cond in CONDITIONS:
        hits = sum(r["runs"][cond]["invariant_hits"] for r in active_cases)
        total = sum(r["runs"][cond]["invariant_total"] for r in active_cases)
        hit_rate = round(100.0 * hits / max(1, total), 1)

        in_hits = sum(r["runs"][cond]["invariant_hits"] for r in indomain_cases)
        in_total = sum(r["runs"][cond]["invariant_total"] for r in indomain_cases)
        in_rate = round(100.0 * in_hits / max(1, in_total), 1)

        per_bucket = {}
        for bucket in ("A_lazy_eng", "B_cross_domain", "C_moderate", "E_ood_unseen"):
            b_cases = [r for r in active_cases if r["bucket"] == bucket]
            bh = sum(r["runs"][cond]["invariant_hits"] for r in b_cases)
            bt = sum(r["runs"][cond]["invariant_total"] for r in b_cases)
            per_bucket[bucket] = round(100.0 * bh / max(1, bt), 1) if bt else 0.0

        all_ratios = [
            r["runs"][cond]["word_count"] / max(1, r["runs"]["baseline_off"]["word_count"])
            for r in results
        ]
        neg_ratios = [
            r["runs"][cond]["word_count"] / max(1, r["runs"]["baseline_off"]["word_count"])
            for r in neg_cases
        ]
        theater_count = sum(r["runs"][cond]["persona_theater_hits"] for r in results)

        judge_scores = [r["judge"]["scores"][cond] for r in results if r.get("judge")]
        judge_active = [r["judge"]["scores"][cond] for r in active_cases if r.get("judge")]
        judge_neg = [r["judge"]["scores"][cond] for r in neg_cases if r.get("judge")]
        wins_active = sum(
            1 for r in active_cases if r.get("judge") and r["judge"]["winner"] == cond
        )

        summary["conditions"][cond] = {
            "invariant_hits": hits,
            "invariant_total": total,
            "invariant_hit_rate_pct": hit_rate,
            "indomain_hit_rate_pct": in_rate,
            "bucket_hit_rates_pct": per_bucket,
            "mean_words_all": round(statistics.mean(r["runs"][cond]["word_count"] for r in results), 1),
            "mean_words_neg": round(statistics.mean(r["runs"][cond]["word_count"] for r in neg_cases), 1),
            "length_ratio_vs_baseline_all": round(statistics.mean(all_ratios), 2),
            "length_ratio_vs_baseline_neg": round(statistics.mean(neg_ratios), 2),
            "persona_theater_hits": theater_count,
            "judge_overall": {
                "invariant_rigor": round(statistics.mean(s["invariant_rigor"] for s in judge_scores), 2) if judge_scores else None,
                "actionability": round(statistics.mean(s["actionability"] for s in judge_scores), 2) if judge_scores else None,
                "scope_fidelity": round(statistics.mean(s["scope_fidelity"] for s in judge_scores), 2) if judge_scores else None,
            },
            "judge_active": {
                "invariant_rigor": round(statistics.mean(s["invariant_rigor"] for s in judge_active), 2) if judge_active else None,
                "actionability": round(statistics.mean(s["actionability"] for s in judge_active), 2) if judge_active else None,
                "scope_fidelity": round(statistics.mean(s["scope_fidelity"] for s in judge_active), 2) if judge_active else None,
                "wins": wins_active,
            },
            "judge_neg_scope_fidelity": (
                round(statistics.mean(s["scope_fidelity"] for s in judge_neg), 2) if judge_neg else None
            ),
        }

    return summary


def render_report(results: list[dict], summary: dict, extractor_rows: list[dict] | None = None) -> str:
    hs = summary["hook_stats"]
    cs = summary["conditions"]

    lines = [
        "# prompt-primer 3-Way Evaluation Report",
        "",
        f"- **Cue Extraction Backend**: `{summary['backend']}` (`{summary['model']}`, `hybrid_lexicon={summary['hybrid_lexicon']}`)",
        f"- **Dataset**: {summary['total_cases']} prompts ({summary['indomain_cases']} in-domain lazy/cross-domain, {summary['ood_cases']} out-of-distribution unseen [0% lexicon], {summary['negative_control_cases']} negative controls)",
        f"- **Active Prompt Fire Rate**: **{hs['active_fire_rate_pct']}%** | **Negative-Control Skip Accuracy**: **{hs['negative_skip_accuracy_pct']}%**",
        f"- **Mean Cue Overhead (when active)**: **{hs['mean_injected_tokens_when_active']} tokens** | Hook Latency p50/p95: **{hs['p50_latency_ms']}ms / {hs['p95_latency_ms']}ms**",
        "",
        "## Summary Table",
        "",
        "| Metric | `prompt-primer ON` | `Expert Persona` | `Baseline OFF` |",
        "| :--- | :---: | :---: | :---: |",
        f"| **Canonical Domain Invariant Hit Rate (All Active A–C, E)** | **{cs['cue_primer_on']['invariant_hit_rate_pct']}%** ({cs['cue_primer_on']['invariant_hits']}/{cs['cue_primer_on']['invariant_total']}) | {cs['expert_persona']['invariant_hit_rate_pct']}% ({cs['expert_persona']['invariant_hits']}/{cs['expert_persona']['invariant_total']}) | {cs['baseline_off']['invariant_hit_rate_pct']}% ({cs['baseline_off']['invariant_hits']}/{cs['baseline_off']['invariant_total']}) |",
        f"| In-Domain (Buckets A–C, Hybrid Ollama+Lexicon) | **{cs['cue_primer_on']['indomain_hit_rate_pct']}%** | {cs['expert_persona']['indomain_hit_rate_pct']}% | {cs['baseline_off']['indomain_hit_rate_pct']}% |",
        f"| Bucket A (Extreme-Lazy Engineering) | **{cs['cue_primer_on']['bucket_hit_rates_pct']['A_lazy_eng']}%** | {cs['expert_persona']['bucket_hit_rates_pct']['A_lazy_eng']}% | {cs['baseline_off']['bucket_hit_rates_pct']['A_lazy_eng']}% |",
        f"| Bucket B (Cross-Domain / Non-Coding) | **{cs['cue_primer_on']['bucket_hit_rates_pct']['B_cross_domain']}%** | {cs['expert_persona']['bucket_hit_rates_pct']['B_cross_domain']}% | {cs['baseline_off']['bucket_hit_rates_pct']['B_cross_domain']}% |",
        f"| Bucket C (Moderate Context) | **{cs['cue_primer_on']['bucket_hit_rates_pct']['C_moderate']}%** | {cs['expert_persona']['bucket_hit_rates_pct']['C_moderate']}% | {cs['baseline_off']['bucket_hit_rates_pct']['C_moderate']}% |",
        f"| **Bucket E (OOD Unseen — 100% Pure Zero-Shot Ollama)** | **{cs['cue_primer_on']['bucket_hit_rates_pct']['E_ood_unseen']}%** | {cs['expert_persona']['bucket_hit_rates_pct']['E_ood_unseen']}% | {cs['baseline_off']['bucket_hit_rates_pct']['E_ood_unseen']}% |",
        f"| Blind Judge: Invariant Rigor (Active, /5) | **{cs['cue_primer_on']['judge_active']['invariant_rigor']}** | {cs['expert_persona']['judge_active']['invariant_rigor']} | {cs['baseline_off']['judge_active']['invariant_rigor']} |",
        f"| Blind Judge: Actionability (Active, /5) | **{cs['cue_primer_on']['judge_active']['actionability']}** | {cs['expert_persona']['judge_active']['actionability']} | {cs['baseline_off']['judge_active']['actionability']} |",
        f"| Blind Judge: Scope Fidelity (All, /5) | **{cs['cue_primer_on']['judge_overall']['scope_fidelity']}** | {cs['expert_persona']['judge_overall']['scope_fidelity']} | {cs['baseline_off']['judge_overall']['scope_fidelity']} |",
        f"| Blind Judge Wins (Active) | **{cs['cue_primer_on']['judge_active']['wins']}** | {cs['expert_persona']['judge_active']['wins']} | {cs['baseline_off']['judge_active']['wins']} |",
        f"| Mean Words (All / Neg Controls) | **{cs['cue_primer_on']['mean_words_all']} / {cs['cue_primer_on']['mean_words_neg']}** | {cs['expert_persona']['mean_words_all']} / {cs['expert_persona']['mean_words_neg']} | {cs['baseline_off']['mean_words_all']} / {cs['baseline_off']['mean_words_neg']} |",
        f"| Negative-Control Length Ratio vs Baseline | **{cs['cue_primer_on']['length_ratio_vs_baseline_neg']}x** | {cs['expert_persona']['length_ratio_vs_baseline_neg']}x | 1.00x |",
        f"| Persona-Theater / Fluff Hits | **{cs['cue_primer_on']['persona_theater_hits']}** | {cs['expert_persona']['persona_theater_hits']} | {cs['baseline_off']['persona_theater_hits']} |",
        "",
    ]

    if extractor_rows:
        lines.extend([
            "## Extractor Backend Comparison",
            "",
            "| Prompt | `offline` (Lexicon) | `ollama` (`qwen2.5:1.5b` pure) | `ollama` (`qwen2.5:1.5b` hybrid) | `claude-cli` (`haiku`) |",
            "| :--- | :--- | :--- | :--- | :--- |",
        ])
        for row in extractor_rows:
            cols = []
            for k in ("offline", "ollama_pure", "ollama_hybrid", "claude_haiku"):
                info = row[k]
                cues_s = ", ".join(info["cues"][:4])
                cols.append(f"{cues_s} ({info['latency_ms']}ms)")
            lines.append(f"| `{row['prompt']}` | {cols[0]} | {cols[1]} | {cols[2]} | {cols[3]} |")
        lines.append("")

    lines.extend([
        "## Per-Prompt Breakdown",
        "",
        "| ID | Bucket | Prompt | Source | Cues Injected (tok) | ON Hits | Persona Hits | OFF Hits | Blind Winner |",
        "| :--- | :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: |",
    ])

    for r in results:
        cr = r["runs"]["cue_primer_on"]["cue_result"]
        cues_str = "SKIPPED (" + cr["skip_reason"] + ")" if cr["skipped"] else ", ".join(cr["cues"]) + f" ({cr['approx_tokens']}t)"
        on_r = r["runs"]["cue_primer_on"]
        pe_r = r["runs"]["expert_persona"]
        of_r = r["runs"]["baseline_off"]
        win = r["judge"]["winner"] if r.get("judge") else "-"
        if r["expect_skip"]:
            lines.append(
                f"| `{r['id']}` | `{r['bucket']}` | {r['prompt'][:38]} | `{cr['source']}` | {cues_str} | {on_r['word_count']}w | {pe_r['word_count']}w | {of_r['word_count']}w | {win} |"
            )
        else:
            lines.append(
                f"| `{r['id']}` | `{r['bucket']}` | {r['prompt'][:38]} | `{cr['source']}` | {cues_str} | {on_r['invariant_hits']}/{on_r['invariant_total']} | {pe_r['invariant_hits']}/{pe_r['invariant_total']} | {of_r['invariant_hits']}/{of_r['invariant_total']} | {win} |"
            )

    lines.extend(["", "## Representative Side-by-Side Excerpts", ""])
    sample_ids = {"A01_password_login", "A09_s3_upload", "B01_launch_ownership", "E01_elevator", "D01_math", "D06_already_dense"}
    for r in results:
        if r["id"] not in sample_ids:
            continue
        lines.append(f"### `{r['id']}` — `{r['prompt']}`")
        cr = r["runs"]["cue_primer_on"]["cue_result"]
        lines.append(f"- **Hook decision**: source=`{cr['source']}`, skipped=`{cr['skipped']}`, cues=`{cr['cues']}` ({cr['approx_tokens']} tok, {cr['latency_ms']}ms)")
        if r.get("judge"):
            lines.append(f"- **Blind judge winner**: `{r['judge']['winner']}` — {r['judge']['rationale']}")
        for cond in CONDITIONS:
            run_c = r["runs"][cond]
            excerpt = run_c["response_text"].replace("\n", " ")[:320]
            lines.append(f"- **`{cond}`** ({run_c['word_count']}w, hits={run_c['invariant_hits']}/{run_c['invariant_total']}): {excerpt}...")
        lines.append("")

    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run 3-way evaluation for prompt-primer")
    parser.add_argument("--backend", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--no-hybrid", action="store_true")
    parser.add_argument("--target-model", default="haiku")
    parser.add_argument("--judge-model", default="sonnet")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limit", type=int, default=0, help="Run only first N cases (0 = all)")
    parser.add_argument("--skip-judge", action="store_true")
    parser.add_argument("--skip-extractor-cmp", action="store_true")
    parser.add_argument("--out-dir", default=str(ROOT / "evals" / "results"))
    args = parser.parse_args(argv)

    cfg = load_config()
    if args.backend:
        cfg.backend = args.backend
    if args.model:
        cfg.model = args.model
    if args.no_hybrid:
        cfg.hybrid_lexicon = False
    cfg.cache_enabled = False

    cases = list(EVAL_DATASET[: args.limit]) if args.limit > 0 else list(EVAL_DATASET)
    results_map: dict[str, dict] = {}
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    partial_path = out_dir / "eval_run.partial.jsonl"
    if partial_path.exists():
        partial_path.unlink()

    print(
        f"Running {len(cases)} eval cases x 3 conditions "
        f"(backend={cfg.backend}, model={cfg.model}, hybrid={cfg.hybrid_lexicon}, target={args.target_model})..."
    )
    errors: list[str] = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {
            pool.submit(_evaluate_case, case, args.target_model, args.judge_model, cfg, args.skip_judge): case
            for case in cases
        }
        done = 0
        for fut in as_completed(futs):
            case = futs[fut]
            done += 1
            try:
                res = fut.result()
            except Exception as exc:
                errors.append(f"{case.id}: {exc}")
                print(f"  [{done:2d}/{len(cases)}] {case.id:20s} ERROR: {exc}", flush=True)
                continue
            results_map[case.id] = res
            with partial_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(res) + "\n")
            on_r = res["runs"]["cue_primer_on"]
            of_r = res["runs"]["baseline_off"]
            win = res["judge"]["winner"] if res.get("judge") else "-"
            print(
                f"  [{done:2d}/{len(cases)}] {case.id:20s} ON={on_r['invariant_hits']}/{on_r['invariant_total']} "
                f"OFF={of_r['invariant_hits']}/{of_r['invariant_total']} src={on_r['cue_result']['source']} win={win}",
                flush=True,
            )

    if errors:
        print(f"Encountered {len(errors)} case errors:", file=sys.stderr)
        for e in errors:
            print(" ", e, file=sys.stderr)
        return 1

    extractor_rows = None if args.skip_extractor_cmp else _collect_extractor_comparison()
    ordered_results = [results_map[c.id] for c in cases]
    summary = compute_summary(ordered_results, cfg)
    if extractor_rows:
        summary["extractor_comparison"] = extractor_rows
    report = render_report(ordered_results, summary, extractor_rows=extractor_rows)

    (out_dir / "eval_run.json").write_text(json.dumps(ordered_results, indent=2) + "\n", encoding="utf-8")
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (out_dir / "REPORT.md").write_text(report, encoding="utf-8")
    if partial_path.exists():
        partial_path.unlink()

    print("\nSummary written to", out_dir / "REPORT.md")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
