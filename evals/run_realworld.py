"""Run 3-way live evaluation on REALWORLD_DATASET and write full verbatim REALWORLD_TRANSCRIPTS.md + REALWORLD_REPORT.md."""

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
from evals.harness import run_single_condition  # noqa: E402
from evals.judge import judge_case_blind  # noqa: E402
from evals.realworld_dataset import REALWORLD_DATASET  # noqa: E402

CONDITIONS = ("cue_primer_on", "expert_persona", "baseline_off")


def _eval_one(case, target_model: str, judge_model: str, cue_cfg: Config) -> dict:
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
    neg = [r for r in results if r["runs"]["baseline_off"]["invariant_total"] == 0]
    out: dict = {
        "backend": cfg.backend,
        "model": cfg.model,
        "hybrid_lexicon": cfg.hybrid_lexicon,
        "total_cases": len(results),
        "scored_cases": len(scored),
        "control_cases": len(neg),
        "conditions": {},
    }
    for cond in CONDITIONS:
        hits = sum(r["runs"][cond]["invariant_hits"] for r in scored)
        total = sum(r["runs"][cond]["invariant_total"] for r in scored)
        j_all = [r["judge"]["scores"][cond] for r in results]
        j_scored = [r["judge"]["scores"][cond] for r in scored]
        wins_all = sum(1 for r in results if r["judge"]["winner"] == cond)
        wins_scored = sum(1 for r in scored if r["judge"]["winner"] == cond)
        ratios = [
            r["runs"][cond]["word_count"] / max(1, r["runs"]["baseline_off"]["word_count"])
            for r in results
        ]
        out["conditions"][cond] = {
            "invariant_hits": hits,
            "invariant_total": total,
            "invariant_hit_rate_pct": round(100.0 * hits / max(1, total), 1),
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
        "# Real-World 16-Prompt 3-Way Evaluation Report",
        "",
        f"- **Extractor:** `{summary['backend']}` (`{summary['model']}`, `hybrid_lexicon={summary['hybrid_lexicon']}`)",
        "- **Prompts:** 16 real-world developer/founder/everyday prompts (pasted buggy Java/TS/SQL/Python/JS/Dockerfile code, architecture tradeoffs, RAG debugging, SaaS pricing, client email, blameless postmortem, plus 3 everyday controls).",
        "- **Full verbatim prompts & responses:** see [REALWORLD_TRANSCRIPTS.md](REALWORLD_TRANSCRIPTS.md).",
        "",
        "## Summary Table",
        "",
        "| Metric | `prompt-primer ON` | `Expert Persona` | `Baseline OFF` |",
        "| :--- | :---: | :---: | :---: |",
        f"| **Canonical Invariant Hit Rate (13 Real-World Tasks)** | **{cs['cue_primer_on']['invariant_hit_rate_pct']}%** ({cs['cue_primer_on']['invariant_hits']}/{cs['cue_primer_on']['invariant_total']}) | {cs['expert_persona']['invariant_hit_rate_pct']}% ({cs['expert_persona']['invariant_hits']}/{cs['expert_persona']['invariant_total']}) | {cs['baseline_off']['invariant_hit_rate_pct']}% ({cs['baseline_off']['invariant_hits']}/{cs['baseline_off']['invariant_total']}) |",
        f"| Blind Judge: Invariant Rigor (13 Tasks, /5) | **{cs['cue_primer_on']['judge_scored']['invariant_rigor']}** | {cs['expert_persona']['judge_scored']['invariant_rigor']} | {cs['baseline_off']['judge_scored']['invariant_rigor']} |",
        f"| Blind Judge: Actionability (13 Tasks, /5) | **{cs['cue_primer_on']['judge_scored']['actionability']}** | {cs['expert_persona']['judge_scored']['actionability']} | {cs['baseline_off']['judge_scored']['actionability']} |",
        f"| Blind Judge: Scope Fidelity (All 16, /5) | **{cs['cue_primer_on']['judge_all']['scope_fidelity']}** | {cs['expert_persona']['judge_all']['scope_fidelity']} | {cs['baseline_off']['judge_all']['scope_fidelity']} |",
        f"| Blind Judge Wins (13 Tasks / All 16) | **{cs['cue_primer_on']['judge_scored']['wins']} / {cs['cue_primer_on']['judge_all']['wins']}** | {cs['expert_persona']['judge_scored']['wins']} / {cs['expert_persona']['judge_all']['wins']} | {cs['baseline_off']['judge_scored']['wins']} / {cs['baseline_off']['judge_all']['wins']} |",
        f"| Mean Words (Length Ratio vs Baseline) | **{cs['cue_primer_on']['mean_words_all']} ({cs['cue_primer_on']['length_ratio_vs_baseline']}x)** | {cs['expert_persona']['mean_words_all']} ({cs['expert_persona']['length_ratio_vs_baseline']}x) | {cs['baseline_off']['mean_words_all']} (1.00x) |",
        "",
        "## Per-Prompt Breakdown",
        "",
        "| ID | Category | Source | Cues Injected (tok) | ON Hits | Persona Hits | OFF Hits | Blind Winner |",
        "| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: |",
    ]
    for r in results:
        cr = r["runs"]["cue_primer_on"]["cue_result"]
        cues_s = f"SKIPPED ({cr['skip_reason']})" if cr["skipped"] else ", ".join(cr["cues"]) + f" ({cr['approx_tokens']}t)"
        on_r, pe_r, of_r = r["runs"]["cue_primer_on"], r["runs"]["expert_persona"], r["runs"]["baseline_off"]
        if on_r["invariant_total"] > 0:
            lines.append(
                f"| `{r['id']}` | `{r['bucket']}` | `{cr['source']}` | {cues_s} | "
                f"{on_r['invariant_hits']}/{on_r['invariant_total']} | {pe_r['invariant_hits']}/{pe_r['invariant_total']} | "
                f"{of_r['invariant_hits']}/{of_r['invariant_total']} | `{r['judge']['winner']}` |"
            )
        else:
            lines.append(
                f"| `{r['id']}` | `{r['bucket']}` | `{cr['source']}` | {cues_s} | "
                f"{on_r['word_count']}w | {pe_r['word_count']}w | {of_r['word_count']}w | `{r['judge']['winner']}` |"
            )
    return "\n".join(lines) + "\n"


def _render_transcripts(results: list[dict]) -> str:
    lines = ["# Full Verbatim 3-Way Real-World Transcripts (All 16 Prompts)", ""]
    for r in results:
        cr = r["runs"]["cue_primer_on"]["cue_result"]
        lines.append(f"## `{r['id']}` ({r['bucket']})")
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
    parser.add_argument("--backend", default="ollama")
    parser.add_argument("--model", default="qwen2.5:1.5b")
    parser.add_argument("--target-model", default="haiku")
    parser.add_argument("--judge-model", default="sonnet")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)

    cfg = load_config()
    cfg.backend = args.backend
    cfg.model = args.model
    cfg.cache_enabled = False

    out_dir = ROOT / "evals" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    results_map: dict[str, dict] = {}

    print(f"Running {len(REALWORLD_DATASET)} real-world prompts x 3 conditions...", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {
            pool.submit(_eval_one, c, args.target_model, args.judge_model, cfg): c
            for c in REALWORLD_DATASET
        }
        done = 0
        for fut in as_completed(futs):
            c = futs[fut]
            res = fut.result()
            results_map[c.id] = res
            done += 1
            on_r = res["runs"]["cue_primer_on"]
            of_r = res["runs"]["baseline_off"]
            print(
                f"  [{done:2d}/{len(REALWORLD_DATASET)}] {c.id:28s} ON={on_r['invariant_hits']}/{on_r['invariant_total']} "
                f"OFF={of_r['invariant_hits']}/{of_r['invariant_total']} src={on_r['cue_result']['source']} win={res['judge']['winner']}",
                flush=True,
            )

    ordered = [results_map[c.id] for c in REALWORLD_DATASET]
    summary = _build_summary(ordered, cfg)
    (out_dir / "realworld_eval.json").write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")
    (out_dir / "realworld_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (out_dir / "REALWORLD_REPORT.md").write_text(_render_report(ordered, summary), encoding="utf-8")
    (out_dir / "REALWORLD_TRANSCRIPTS.md").write_text(_render_transcripts(ordered), encoding="utf-8")
    print("\nWrote REALWORLD_REPORT.md and REALWORLD_TRANSCRIPTS.md")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
