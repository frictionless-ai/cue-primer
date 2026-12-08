"""Run exhaustive 35-prompt 3-way evaluation and write full verbatim EXHAUSTIVE35_TRANSCRIPTS.md + EXHAUSTIVE35_REPORT.md."""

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
from evals.exhaustive35_dataset import EXHAUSTIVE_35_DATASET  # noqa: E402
from evals.harness import run_single_condition  # noqa: E402
from evals.judge import judge_case_blind  # noqa: E402

CONDITIONS = ("cue_primer_on", "expert_persona", "baseline_off")


def _eval_one(case, target_model: str, judge_model: str, cue_cfg: Config) -> dict:
    runs = {}
    for cond in CONDITIONS:
        run_cfg = Config(**cue_cfg.to_dict())
        run_cfg.cache_enabled = False
        run_cfg.skip_dense_prompts = False  # Only skip trivial/mechanical/ack; evaluate all 30 real tasks fairly
        runs[cond] = run_single_condition(
            raw_prompt=case.prompt,
            invariants=case.invariants,
            condition=cond,
            target_model=target_model,
            cue_cfg=run_cfg,
        )
    responses = {c: runs[c].response_text for c in CONDITIONS}
    judge_res = judge_case_blind(case.id, case.prompt, responses, judge_model=judge_model)
    return {
        "id": case.id,
        "bucket": case.bucket,
        "prompt": case.prompt,
        "expect_skip": case.expect_skip,
        "runs": {c: asdict(runs[c]) for c in CONDITIONS},
        "judge": judge_res,
    }


def _build_summary(results: list[dict], cfg: Config) -> dict:
    scored = [r for r in results if r["runs"]["baseline_off"]["invariant_total"] > 0]
    controls = [r for r in results if r["runs"]["baseline_off"]["invariant_total"] == 0]
    buckets = sorted({r["bucket"] for r in scored})

    out: dict = {
        "backend": cfg.backend,
        "model": cfg.model,
        "hybrid_lexicon": cfg.hybrid_lexicon,
        "total_cases": len(results),
        "scored_cases": len(scored),
        "control_cases": len(controls),
        "conditions": {},
    }

    for cond in CONDITIONS:
        hits = sum(r["runs"][cond]["invariant_hits"] for r in scored)
        total = sum(r["runs"][cond]["invariant_total"] for r in scored)
        per_bucket = {}
        for b in buckets:
            bc = [r for r in scored if r["bucket"] == b]
            bh = sum(r["runs"][cond]["invariant_hits"] for r in bc)
            bt = sum(r["runs"][cond]["invariant_total"] for r in bc)
            per_bucket[b] = round(100.0 * bh / max(1, bt), 1)

        j_scored = [r["judge"]["scores"][cond] for r in scored]
        j_all = [r["judge"]["scores"][cond] for r in results]
        wins_scored = sum(1 for r in scored if r["judge"]["winner"] == cond)
        wins_all = sum(1 for r in results if r["judge"]["winner"] == cond)
        ratios = [
            r["runs"][cond]["word_count"] / max(1, r["runs"]["baseline_off"]["word_count"])
            for r in results
        ]
        out["conditions"][cond] = {
            "invariant_hits": hits,
            "invariant_total": total,
            "invariant_hit_rate_pct": round(100.0 * hits / max(1, total), 1),
            "per_bucket_hit_rate_pct": per_bucket,
            "mean_words_all": round(statistics.mean(r["runs"][cond]["word_count"] for r in results), 1),
            "length_ratio_vs_baseline": round(statistics.mean(ratios), 2),
            "judge_scored": {
                "invariant_rigor": round(statistics.mean(s["invariant_rigor"] for s in j_scored), 2),
                "actionability": round(statistics.mean(s["actionability"] for s in j_scored), 2),
                "scope_fidelity": round(statistics.mean(s["scope_fidelity"] for s in j_scored), 2),
                "wins": wins_scored,
            },
            "judge_all": {
                "invariant_rigor": round(statistics.mean(s["invariant_rigor"] for s in j_all), 2),
                "actionability": round(statistics.mean(s["actionability"] for s in j_all), 2),
                "scope_fidelity": round(statistics.mean(s["scope_fidelity"] for s in j_all), 2),
                "wins": wins_all,
            },
        }
    return out


def _render_report(results: list[dict], summary: dict) -> str:
    cs = summary["conditions"]
    lines = [
        "# Exhaustive 35-Prompt Real-World 3-Way Evaluation Report",
        "",
        f"- **Cue Extractor:** `{summary['backend']}` (`{summary['model']}`, `hybrid_lexicon={summary['hybrid_lexicon']}` — zero keyword-lexicon misfires)",
        "- **Dataset:** 35 substantial real-world prompts across 7 domains (Code & Security Audits, Databases & Distributed Systems, Debugging & Incident Forensics, AI/LLM & Data Pipelines, Architecture & Tech Strategy, Business/Legal/Product/Comms, and Everyday Controls).",
        "- **Full verbatim prompts & responses (all 35 cases, untruncated):** [EXHAUSTIVE35_TRANSCRIPTS.md](EXHAUSTIVE35_TRANSCRIPTS.md)",
        "",
        "## Head-to-Head Summary",
        "",
        "| Metric | `prompt-primer ON` | `Expert Persona` | `Baseline OFF` |",
        "| :--- | :---: | :---: | :---: |",
        f"| **Canonical Invariant Hit Rate (30 High-Stakes Tasks)** | **{cs['cue_primer_on']['invariant_hit_rate_pct']}%** ({cs['cue_primer_on']['invariant_hits']}/{cs['cue_primer_on']['invariant_total']}) | {cs['expert_persona']['invariant_hit_rate_pct']}% ({cs['expert_persona']['invariant_hits']}/{cs['expert_persona']['invariant_total']}) | {cs['baseline_off']['invariant_hit_rate_pct']}% ({cs['baseline_off']['invariant_hits']}/{cs['baseline_off']['invariant_total']}) |",
        f"| **Blind Sonnet Judge: Wins (30 Tasks / All 35)** | **{cs['cue_primer_on']['judge_scored']['wins']} / {cs['cue_primer_on']['judge_all']['wins']}** | {cs['expert_persona']['judge_scored']['wins']} / {cs['expert_persona']['judge_all']['wins']} | {cs['baseline_off']['judge_scored']['wins']} / {cs['baseline_off']['judge_all']['wins']} |",
        f"| Blind Judge: Invariant Rigor (30 Tasks, /5) | **{cs['cue_primer_on']['judge_scored']['invariant_rigor']}** | {cs['expert_persona']['judge_scored']['invariant_rigor']} | {cs['baseline_off']['judge_scored']['invariant_rigor']} |",
        f"| Blind Judge: Actionability (30 Tasks, /5) | **{cs['cue_primer_on']['judge_scored']['actionability']}** | {cs['expert_persona']['judge_scored']['actionability']} | {cs['baseline_off']['judge_scored']['actionability']} |",
        f"| Blind Judge: Scope Fidelity (All 35, /5) | **{cs['cue_primer_on']['judge_all']['scope_fidelity']}** | {cs['expert_persona']['judge_all']['scope_fidelity']} | {cs['baseline_off']['judge_all']['scope_fidelity']} |",
        f"| Mean Words (Length Ratio vs Baseline) | **{cs['cue_primer_on']['mean_words_all']} ({cs['cue_primer_on']['length_ratio_vs_baseline']}x)** | {cs['expert_persona']['mean_words_all']} ({cs['expert_persona']['length_ratio_vs_baseline']}x) | {cs['baseline_off']['mean_words_all']} (1.00x) |",
        "",
        "## Per-Domain Invariant Hit Rate",
        "",
        "| Domain | `prompt-primer ON` | `Expert Persona` | `Baseline OFF` |",
        "| :--- | :---: | :---: | :---: |",
    ]
    for b in sorted(cs["cue_primer_on"]["per_bucket_hit_rate_pct"].keys()):
        lines.append(
            f"| `{b}` | **{cs['cue_primer_on']['per_bucket_hit_rate_pct'][b]}%** | "
            f"{cs['expert_persona']['per_bucket_hit_rate_pct'][b]}% | "
            f"{cs['baseline_off']['per_bucket_hit_rate_pct'][b]}% |"
        )

    lines.extend([
        "",
        "## All 35 Prompts — Exact Cues, Invariant Hits & Blind Judge Winner",
        "",
        "| ID | Domain | Cues Injected (tok) | ON | Persona | OFF | Blind Winner | Judge Rationale |",
        "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |",
    ])
    for r in results:
        cr = r["runs"]["cue_primer_on"]["cue_result"]
        cues_s = f"SKIPPED ({cr['skip_reason']})" if cr["skipped"] else ", ".join(cr["cues"]) + f" ({cr['approx_tokens']}t)"
        on_r, pe_r, of_r = r["runs"]["cue_primer_on"], r["runs"]["expert_persona"], r["runs"]["baseline_off"]
        rat = r["judge"]["rationale"].replace("|", "/")
        if on_r["invariant_total"] > 0:
            lines.append(
                f"| `{r['id']}` | `{r['bucket']}` | {cues_s} | {on_r['invariant_hits']}/{on_r['invariant_total']} | "
                f"{pe_r['invariant_hits']}/{pe_r['invariant_total']} | {of_r['invariant_hits']}/{of_r['invariant_total']} | "
                f"`{r['judge']['winner']}` | {rat} |"
            )
        else:
            lines.append(
                f"| `{r['id']}` | `{r['bucket']}` | {cues_s} | {on_r['word_count']}w | {pe_r['word_count']}w | {of_r['word_count']}w | "
                f"`{r['judge']['winner']}` | {rat} |"
            )
    return "\n".join(lines) + "\n"


def _render_transcripts(results: list[dict]) -> str:
    lines = ["# Exhaustive 35-Prompt Full Verbatim 3-Way Transcripts", ""]
    for r in results:
        cr = r["runs"]["cue_primer_on"]["cue_result"]
        lines.append(f"## `{r['id']}` (`{r['bucket']}`)")
        lines.append(f"- **Hook:** `source={cr['source']}`, `skipped={cr['skipped']}`, `cues={cr['cues']}` ({cr['approx_tokens']} tok, {cr['latency_ms']} ms)")
        lines.append(f"- **Blind Sonnet Judge Winner:** `{r['judge']['winner']}` — {r['judge']['rationale']}")
        lines.append(f"- **Blind Scores:** `{json.dumps(r['judge']['scores'])}`")
        lines.append("")
        for cond in CONDITIONS:
            rc = r["runs"][cond]
            lines.append(
                f"### `{cond}` ({rc['word_count']} words, invariants={rc['invariant_hits']}/{rc['invariant_total']}, missed={rc['missed_invariants']})"
            )
            lines.append("**EXACT PROMPT SENT:**")
            lines.append("```text")
            lines.append(rc["prompt_sent"])
            lines.append("```")
            lines.append("**EXACT RESPONSE RECEIVED:**")
            lines.append(rc["response_text"])
            lines.append("")
        lines.append("---")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", default="claude-cli")
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--target-model", default="haiku")
    parser.add_argument("--judge-model", default="sonnet")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)

    cfg = load_config()
    cfg.backend = args.backend
    cfg.model = args.model
    cfg.hybrid_lexicon = False
    cfg.cache_enabled = False

    out_dir = ROOT / "evals" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    partial = out_dir / "exhaustive35.partial.jsonl"
    if partial.exists():
        partial.unlink()

    results_map: dict[str, dict] = {}
    errors: list[str] = []
    print(f"Running {len(EXHAUSTIVE_35_DATASET)} exhaustive prompts x 3 conditions (extractor={cfg.backend}/{cfg.model}, target={args.target_model}, judge={args.judge_model})...", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {
            pool.submit(_eval_one, c, args.target_model, args.judge_model, cfg): c
            for c in EXHAUSTIVE_35_DATASET
        }
        done = 0
        for fut in as_completed(futs):
            c = futs[fut]
            done += 1
            try:
                res = fut.result()
            except Exception as exc:
                errors.append(f"{c.id}: {exc}")
                print(f"  [{done:2d}/{len(EXHAUSTIVE_35_DATASET)}] {c.id:28s} ERROR: {exc}", flush=True)
                continue
            results_map[c.id] = res
            with partial.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(res) + "\n")
            on_r = res["runs"]["cue_primer_on"]
            pe_r = res["runs"]["expert_persona"]
            of_r = res["runs"]["baseline_off"]
            print(
                f"  [{done:2d}/{len(EXHAUSTIVE_35_DATASET)}] {c.id:28s} ON={on_r['invariant_hits']}/{on_r['invariant_total']} "
                f"PE={pe_r['invariant_hits']}/{pe_r['invariant_total']} OFF={of_r['invariant_hits']}/{of_r['invariant_total']} "
                f"win={res['judge']['winner']}",
                flush=True,
            )

    if errors:
        print(f"Errors: {errors}", file=sys.stderr)
        return 1

    ordered = [results_map[c.id] for c in EXHAUSTIVE_35_DATASET]
    summary = _build_summary(ordered, cfg)
    (out_dir / "exhaustive35_eval.json").write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")
    (out_dir / "exhaustive35_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (out_dir / "EXHAUSTIVE35_REPORT.md").write_text(_render_report(ordered, summary), encoding="utf-8")
    (out_dir / "EXHAUSTIVE35_TRANSCRIPTS.md").write_text(_render_transcripts(ordered), encoding="utf-8")
    if partial.exists():
        partial.unlink()

    print("\nWrote EXHAUSTIVE35_REPORT.md and EXHAUSTIVE35_TRANSCRIPTS.md")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
