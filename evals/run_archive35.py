"""Run 3-way live evaluation on 35 genericized real prompts mined from chat archives."""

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

from cue_primer.config import Config, load_config  # noqa: E402
from evals.harness import run_single_condition  # noqa: E402
from evals.activation import brief_uptake, novel_term_count  # noqa: E402
from evals.judge import judge_case_blind  # noqa: E402

CONDITIONS = ("cue_primer_on", "expert_persona", "baseline_off")


def _eval_one(
    item: dict,
    target_model: str,
    judge_model: str,
    cue_cfg: Config,
    custom_instructions: str | None = None,
) -> dict:
    runs = {}
    eff_custom = item.get("custom_instructions") or custom_instructions
    for cond in CONDITIONS:
        run_cfg = Config(**cue_cfg.to_dict())
        run_cfg.cache_enabled = False
        runs[cond] = run_single_condition(
            raw_prompt=item["prompt"],
            invariants=(),
            condition=cond,
            target_model=target_model,
            cue_cfg=run_cfg,
            custom_instructions=eff_custom,
        )
    responses = {c: runs[c].response_text for c in CONDITIONS}
    run_dicts = {c: asdict(runs[c]) for c in CONDITIONS}
    for c in CONDITIONS:
        run_dicts[c]["novel_terms"] = novel_term_count(runs[c].response_text, item["prompt"])
    on_cues = (run_dicts["cue_primer_on"].get("cue_result") or {}).get("cues") or []
    run_dicts["cue_primer_on"]["brief_uptake"] = round(brief_uptake(runs["cue_primer_on"].response_text, on_cues), 3)
    judge_res = judge_case_blind(item["id"], item["prompt"], responses, judge_model=judge_model)
    return {
        "id": item["id"],
        "source_platform": item["source_platform"],
        "prompt_words": item["words"],
        "custom_instructions": eff_custom or "",
        "prompt": item["prompt"],
        "runs": run_dicts,
        "judge": judge_res,
    }


def _build_summary(results: list[dict], cfg: Config) -> dict:
    out: dict = {
        "backend": cfg.backend,
        "model": cfg.model,
        "total_cases": len(results),
        "mean_prompt_words": round(statistics.mean(r["prompt_words"] for r in results), 1),
        "conditions": {},
        "ties": sum(1 for r in results if r["judge"]["winner"] == "tie"),
        "mean_brief_uptake": round(statistics.mean(r["runs"]["cue_primer_on"].get("brief_uptake", 0) for r in results), 3),
    }
    for cond in CONDITIONS:
        j_all = [r["judge"]["scores"][cond] for r in results]
        wins = sum(1 for r in results if r["judge"]["winner"] == cond)
        ratios = [
            r["runs"][cond]["word_count"] / max(1, r["runs"]["baseline_off"]["word_count"])
            for r in results
        ]
        out["conditions"][cond] = {
            "wins": wins,
            "win_rate_pct": round(100.0 * wins / max(1, len(results)), 1),
            "mean_words": round(statistics.mean(r["runs"][cond]["word_count"] for r in results), 1),
            "length_ratio_vs_baseline": round(statistics.mean(ratios), 2),
            "mean_novel_terms": round(statistics.mean(r["runs"][cond].get("novel_terms", 0) for r in results), 1),
            "judge": {
                "invariant_rigor": round(statistics.mean(s["invariant_rigor"] for s in j_all), 2),
                "actionability": round(statistics.mean(s["actionability"] for s in j_all), 2),
                "scope_fidelity": round(statistics.mean(s["scope_fidelity"] for s in j_all), 2),
            },
        }
    return out


def _render_report(results: list[dict], summary: dict) -> str:
    cs = summary["conditions"]
    lines = [
        "# Archive-35 Real-World 3-Way Evaluation Report (`/cue-primer` Dynamic Skill)",
        "",
        f"- **Source:** 35 self-contained, genericized real prompts mined from ChatGPT, Perplexity, and Grok history (mean prompt length: **{summary['mean_prompt_words']} words**).",
        f"- **Dynamic Primer Compiler:** `{summary['backend']}` (`{summary['model']}`, 100% dynamic `MOD-OFP` synthesis — zero static lexicon)",
        "- **Full verbatim prompts & responses (all 35 × 3 = 105 runs, untruncated):** [ARCHIVE35_TRANSCRIPTS.md](ARCHIVE35_TRANSCRIPTS.md)",
        "",
        "## Head-to-Head Summary",
        "",
        "| Metric | `cue-primer ON` | `Expert Persona` | `Baseline OFF` |",
        "| :--- | :---: | :---: | :---: |",
        f"| **Blind Sonnet Judge Wins (All 35)** | **{cs['cue_primer_on']['wins']} ({cs['cue_primer_on']['win_rate_pct']}%)** | {cs['expert_persona']['wins']} ({cs['expert_persona']['win_rate_pct']}%) | {cs['baseline_off']['wins']} ({cs['baseline_off']['win_rate_pct']}%) |",
        f"| Blind Judge: Invariant Rigor (/5) | **{cs['cue_primer_on']['judge']['invariant_rigor']}** | {cs['expert_persona']['judge']['invariant_rigor']} | {cs['baseline_off']['judge']['invariant_rigor']} |",
        f"| Blind Judge: Actionability (/5) | **{cs['cue_primer_on']['judge']['actionability']}** | {cs['expert_persona']['judge']['actionability']} | {cs['baseline_off']['judge']['actionability']} |",
        f"| Blind Judge: Scope Fidelity (/5) | **{cs['cue_primer_on']['judge']['scope_fidelity']}** | {cs['expert_persona']['judge']['scope_fidelity']} | {cs['baseline_off']['judge']['scope_fidelity']} |",
        f"| Downstream activation proxy: distinct new technical terms per answer | **{cs['cue_primer_on'].get('mean_novel_terms', '-')}** | {cs['expert_persona'].get('mean_novel_terms', '-')} | {cs['baseline_off'].get('mean_novel_terms', '-')} |",
        f"| Mean Response Words (Ratio vs Baseline) | **{cs['cue_primer_on']['mean_words']} ({cs['cue_primer_on']['length_ratio_vs_baseline']}x)** | {cs['expert_persona']['mean_words']} ({cs['expert_persona']['length_ratio_vs_baseline']}x) | {cs['baseline_off']['mean_words']} (1.00x) |",
        "",
        f"*(Ties: {summary['ties']})*",
        "",
        "## All 35 Prompts — Exact Cues, Word Counts & Blind Judge Winner",
        "",
        "| ID | Prompt Preview | Cues Injected (tok) | ON w | Persona w | OFF w | Blind Winner | Judge Rationale |",
        "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |",
    ]
    for r in results:
        cr = r["runs"]["cue_primer_on"]["cue_result"]
        if cr["skipped"]:
            cues_s = f"SKIPPED ({cr['skip_reason']})"
        else:
            arch = f"`{cr.get('archetype', 'tech')}` " if cr.get("archetype") else ""
            shown = ", ".join(cr["cues"][:8])
            more = f" (+{len(cr['cues']) - 8} more)" if len(cr["cues"]) > 8 else ""
            cues_s = f"{arch}{shown}{more} ({cr['approx_tokens']}t)"
        prev = r["prompt"].replace("\n", " ").replace("|", "/")[:64]
        rat = r["judge"]["rationale"].replace("|", "/")
        lines.append(
            f"| `{r['id']}` | {prev}… | {cues_s} | {r['runs']['cue_primer_on']['word_count']} | "
            f"{r['runs']['expert_persona']['word_count']} | {r['runs']['baseline_off']['word_count']} | "
            f"`{r['judge']['winner']}` | {rat} |"
        )
    return "\n".join(lines) + "\n"


def _render_transcripts(results: list[dict]) -> str:
    lines = ["# Archive-35 Full Verbatim 3-Way Prompt & Response Transcripts", ""]
    for r in results:
        cr = r["runs"]["cue_primer_on"]["cue_result"]
        lines.append(f"## `{r['id']}` (source: `{r['source_platform']}`, {r['prompt_words']}w prompt)")
        lines.append(f"- **Skill (`/cue-primer`):** `mode={cr.get('mode', 'default')}`, `source={cr['source']}`, `archetype={cr.get('archetype', '-')}`, `cues={cr['cues']}` ({cr['approx_tokens']} tok, {cr['latency_ms']} ms)")
        lines.append(f"- **Blind Sonnet Judge Winner:** `{r['judge']['winner']}` — {r['judge']['rationale']}")
        lines.append(f"- **Blind Scores:** `{json.dumps(r['judge']['scores'])}`")
        lines.append("")
        for cond in CONDITIONS:
            rc = r["runs"][cond]
            lines.append(f"### `{cond}` ({rc['word_count']} words)")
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
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--format", choices=("brief", "mod-ofp"), default="brief")
    parser.add_argument("--tag", default="", help="Suffix for output files, e.g. v32_r2 -> archive35_v32_r2_eval.json")
    parser.add_argument("--how", default=None, help="Optional custom primer-writing instructions override")
    parser.add_argument("--resume", action="store_true", help="Resume from archive35.partial.jsonl if present")
    args = parser.parse_args(argv)

    cfg = load_config()
    cfg.backend = args.backend
    cfg.model = args.model
    cfg.cache_enabled = False
    cfg.primer_format = args.format
    sfx = f"_{args.tag}" if args.tag else ""

    prompts = json.loads((ROOT / "evals" / "archive35_prompts.json").read_text(encoding="utf-8"))
    out_dir = ROOT / "evals" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    partial = out_dir / f"archive35{sfx}.partial.jsonl"

    results_map: dict[str, dict] = {}
    if args.resume and partial.exists():
        for line in partial.read_text(encoding="utf-8").splitlines():
            if line.strip():
                obj = json.loads(line)
                results_map[obj["id"]] = obj
        print(f"Resumed {len(results_map)} completed prompts from {partial.name}", flush=True)
    elif args.resume:
        print("Nothing to resume (no partial checkpoint); previous run completed.", flush=True)
        return 0
    elif partial.exists():
        partial.unlink()

    pending = [item for item in prompts if item["id"] not in results_map]
    errors: list[str] = []
    print(
        f"Running {len(pending)}/{len(prompts)} archive prompts x 3 conditions "
        f"(extractor={cfg.backend}/{cfg.model}, target={args.target_model}, judge={args.judge_model}, workers={args.workers})...",
        flush=True,
    )
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(_eval_one, item, args.target_model, args.judge_model, cfg, args.how): item for item in pending}
        done = len(results_map)
        for fut in as_completed(futs):
            item = futs[fut]
            done += 1
            try:
                res = fut.result()
            except Exception as exc:
                errors.append(f"{item['id']}: {exc}")
                print(f"  [{done:2d}/{len(prompts)}] {item['id']:18s} ERROR: {exc}", flush=True)
                continue
            results_map[item["id"]] = res
            with partial.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(res) + "\n")
            on_w = res["runs"]["cue_primer_on"]["word_count"]
            pe_w = res["runs"]["expert_persona"]["word_count"]
            of_w = res["runs"]["baseline_off"]["word_count"]
            print(
                f"  [{done:2d}/{len(prompts)}] {item['id']:18s} ON={on_w:4d}w PE={pe_w:4d}w OFF={of_w:4d}w win={res['judge']['winner']}",
                flush=True,
            )

    if errors:
        print(f"Errors: {errors}", file=sys.stderr)
        return 1

    ordered = [results_map[item["id"]] for item in prompts]
    summary = _build_summary(ordered, cfg)
    (out_dir / f"archive35{sfx}_eval.json").write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")
    (out_dir / f"archive35{sfx}_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (out_dir / f"ARCHIVE35{sfx.upper()}_REPORT.md").write_text(_render_report(ordered, summary), encoding="utf-8")
    (out_dir / f"ARCHIVE35{sfx.upper()}_TRANSCRIPTS.md").write_text(_render_transcripts(ordered), encoding="utf-8")
    if partial.exists():
        partial.unlink()

    print("\nWrote ARCHIVE35_REPORT.md and ARCHIVE35_TRANSCRIPTS.md")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
