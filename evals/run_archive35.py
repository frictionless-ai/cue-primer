"""Run 4-way (or 3-way) live evaluation on 35 genericized real prompts mined from chat archives.

Compares:
  1. cue_primer_on       (/prompt-primer SPEAR standalone)
  2. persona_plus_primer (Expert Persona prefix + /prompt-primer SPEAR combined)
  3. expert_persona      (Expert Persona prefix standalone)
  4. baseline_off        (Raw prompt verbatim)

Grades every response on THREE complementary axes:
  A. Deterministic Ground-Truth Factual Accuracy & Constraint Compliance (140 binary checks across 35 prompts)
  B. Downstream MLP Activation Proxy (distinct novel technical terms & brief uptake)
  C. Blind Randomized 4-Way Sonnet Evaluator (invariant_rigor, actionability, scope_fidelity, overall winner)
"""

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
from evals.activation import brief_uptake, novel_term_count  # noqa: E402
from evals.ground_truth35 import score_ground_truth  # noqa: E402
from evals.harness import run_single_condition  # noqa: E402
from evals.judge import judge_case_blind  # noqa: E402

CONDITIONS_4WAY = ("cue_primer_on", "persona_plus_primer", "expert_persona", "baseline_off")
CONDITIONS_3WAY = ("cue_primer_on", "expert_persona", "baseline_off")


def _eval_one(
    item: dict,
    target_model: str,
    judge_model: str,
    cue_cfg: Config,
    custom_instructions: str | None = None,
    conditions: tuple[str, ...] = CONDITIONS_4WAY,
) -> dict:
    eff_custom = item.get("custom_instructions") or custom_instructions
    persona_prompt = item.get("persona_prompt")
    bare_prompt = item.get("bare_prompt")
    prime_target = persona_prompt or item["prompt"]

    primer_cfg = Config(**cue_cfg.to_dict())
    primer_cfg.cache_enabled = False
    compiled_primer = prime_prompt(prime_target, config=primer_cfg, custom_instructions=eff_custom)

    with ThreadPoolExecutor(max_workers=len(conditions)) as cond_pool:
        cond_futs = {}
        for cond in conditions:
            run_cfg = Config(**cue_cfg.to_dict())
            run_cfg.cache_enabled = False
            cond_futs[cond] = cond_pool.submit(
                run_single_condition,
                raw_prompt=item["prompt"],
                invariants=(),
                condition=cond,
                target_model=target_model,
                cue_cfg=run_cfg,
                custom_instructions=eff_custom,
                prebuilt_primer=compiled_primer if cond in {"cue_primer_on", "persona_plus_primer"} else None,
                persona_prompt=persona_prompt,
                bare_prompt=bare_prompt,
            )
        runs = {cond: cond_futs[cond].result() for cond in conditions}

    responses = {c: runs[c].response_text for c in conditions}
    run_dicts = {c: asdict(runs[c]) for c in conditions}
    ref_prompt_for_novel = persona_prompt or item["prompt"]
    for c in conditions:
        run_dicts[c]["novel_terms"] = novel_term_count(runs[c].response_text, ref_prompt_for_novel)
        gt = score_ground_truth(item["id"], runs[c].response_text)
        run_dicts[c]["ground_truth"] = gt
        run_dicts[c]["invariant_hits"] = gt["passed"]
        run_dicts[c]["invariant_total"] = gt["total"]
        run_dicts[c]["invariant_hit_rate"] = gt["rate"]
        run_dicts[c]["matched_invariants"] = gt["matched"]
        run_dicts[c]["missed_invariants"] = gt["missed"]

    on_cues = (run_dicts["cue_primer_on"].get("cue_result") or {}).get("cues") or []
    for c in ("cue_primer_on", "persona_plus_primer"):
        if c in run_dicts:
            run_dicts[c]["brief_uptake"] = round(brief_uptake(runs[c].response_text, on_cues), 3)

    judge_res = judge_case_blind(
        item["id"],
        ref_prompt_for_novel,
        responses,
        judge_model=judge_model,
        is_persona_case=bool(persona_prompt),
    )
    return {
        "id": item["id"],
        "title": item.get("title", ""),
        "cohort": item.get("cohort", "persona_reddit" if persona_prompt else "technical_dedup"),
        "source_platform": item["source_platform"],
        "reddit_url": item.get("reddit_url", ""),
        "prompt_words": item.get("words") or len(ref_prompt_for_novel.split()),
        "custom_instructions": eff_custom or "",
        "conditions": list(conditions),
        "prompt": ref_prompt_for_novel,
        "bare_prompt": bare_prompt or "",
        "runs": run_dicts,
        "judge": judge_res,
    }


def _build_summary(results: list[dict], cfg: Config, conditions: tuple[str, ...] = CONDITIONS_4WAY) -> dict:
    out: dict = {
        "backend": cfg.backend,
        "model": cfg.model,
        "primer_format": cfg.primer_format,
        "num_conditions": len(conditions),
        "total_cases": len(results),
        "mean_prompt_words": round(statistics.mean(r["prompt_words"] for r in results), 1),
        "conditions": {},
        "ties": sum(1 for r in results if r["judge"]["winner"] == "tie"),
        "mean_brief_uptake": round(
            statistics.mean(r["runs"]["cue_primer_on"].get("brief_uptake", 0) for r in results), 3
        ),
    }
    for cond in conditions:
        j_all = [r["judge"]["scores"][cond] for r in results]
        wins = sum(1 for r in results if r["judge"]["winner"] == cond)
        ratios = [
            r["runs"][cond]["word_count"] / max(1, r["runs"]["baseline_off"]["word_count"])
            for r in results
        ]
        gt_passed = sum(r["runs"][cond]["invariant_hits"] for r in results)
        gt_total = sum(r["runs"][cond]["invariant_total"] for r in results)
        out["conditions"][cond] = {
            "wins": wins,
            "win_rate_pct": round(100.0 * wins / max(1, len(results)), 1),
            "ground_truth_passed": gt_passed,
            "ground_truth_total": gt_total,
            "ground_truth_pct": round(100.0 * gt_passed / max(1, gt_total), 1),
            "mean_words": round(statistics.mean(r["runs"][cond]["word_count"] for r in results), 1),
            "length_ratio_vs_baseline": round(statistics.mean(ratios), 2),
            "mean_novel_terms": round(
                statistics.mean(r["runs"][cond].get("novel_terms", 0) for r in results), 1
            ),
            "judge": {
                "invariant_rigor": round(statistics.mean(s["invariant_rigor"] for s in j_all), 2),
                "actionability": round(statistics.mean(s["actionability"] for s in j_all), 2),
                "scope_fidelity": round(statistics.mean(s["scope_fidelity"] for s in j_all), 2),
                "mean_score": round(
                    statistics.mean(
                        (s["invariant_rigor"] + s["actionability"] + s["scope_fidelity"]) / 3.0
                        for s in j_all
                    ),
                    2,
                ),
            },
        }
    cohorts: dict[str, dict] = {}
    for cohort_key in ("persona_reddit", "technical_dedup"):
        sub = [r for r in results if r.get("cohort") == cohort_key]
        if not sub:
            continue
        c_stats: dict = {"cases": len(sub), "conditions": {}}
        for cond in conditions:
            j_sub = [r["judge"]["scores"][cond] for r in sub]
            gt_p = sum(r["runs"][cond]["invariant_hits"] for r in sub)
            gt_t = sum(r["runs"][cond]["invariant_total"] for r in sub)
            wins_c = sum(1 for r in sub if r["judge"]["winner"] == cond)
            c_stats["conditions"][cond] = {
                "wins": wins_c,
                "win_rate_pct": round(100.0 * wins_c / len(sub), 1),
                "ground_truth_passed": gt_p,
                "ground_truth_total": gt_t,
                "ground_truth_pct": round(100.0 * gt_p / max(1, gt_t), 1),
                "mean_words": round(statistics.mean(r["runs"][cond]["word_count"] for r in sub), 1),
                "mean_novel_terms": round(statistics.mean(r["runs"][cond].get("novel_terms", 0) for r in sub), 1),
                "judge": {
                    "invariant_rigor": round(statistics.mean(s["invariant_rigor"] for s in j_sub), 2),
                    "actionability": round(statistics.mean(s["actionability"] for s in j_sub), 2),
                    "scope_fidelity": round(statistics.mean(s["scope_fidelity"] for s in j_sub), 2),
                    "mean_score": round(
                        statistics.mean(
                            (s["invariant_rigor"] + s["actionability"] + s["scope_fidelity"]) / 3.0 for s in j_sub
                        ),
                        2,
                    ),
                },
            }
        cohorts[cohort_key] = c_stats
    if cohorts:
        out["by_cohort"] = cohorts
    return out


def _render_report(results: list[dict], summary: dict, conditions: tuple[str, ...] = CONDITIONS_4WAY) -> str:
    cs = summary["conditions"]
    has_combo = "persona_plus_primer" in cs
    if has_combo:
        hdr = "| Metric | `prompt-primer ON` (`SPEAR`) | `Persona + prompt-primer` | `Expert Persona` | `Baseline OFF` |"
        sep = "| :--- | :---: | :---: | :---: | :---: |"
        row_gt = (
            f"| **Ground-Truth Fact & Constraint Pass Rate** | **{cs['cue_primer_on']['ground_truth_pct']}%** ({cs['cue_primer_on']['ground_truth_passed']}/{cs['cue_primer_on']['ground_truth_total']}) | "
            f"{cs['persona_plus_primer']['ground_truth_pct']}% ({cs['persona_plus_primer']['ground_truth_passed']}/{cs['persona_plus_primer']['ground_truth_total']}) | "
            f"{cs['expert_persona']['ground_truth_pct']}% ({cs['expert_persona']['ground_truth_passed']}/{cs['expert_persona']['ground_truth_total']}) | "
            f"{cs['baseline_off']['ground_truth_pct']}% ({cs['baseline_off']['ground_truth_passed']}/{cs['baseline_off']['ground_truth_total']}) |"
        )
        row_win = (
            f"| **Blind 4-Way Sonnet Judge Wins (All 35)** | **{cs['cue_primer_on']['wins']} ({cs['cue_primer_on']['win_rate_pct']}%)** | "
            f"{cs['persona_plus_primer']['wins']} ({cs['persona_plus_primer']['win_rate_pct']}%) | "
            f"{cs['expert_persona']['wins']} ({cs['expert_persona']['win_rate_pct']}%) | "
            f"{cs['baseline_off']['wins']} ({cs['baseline_off']['win_rate_pct']}%) |"
        )
        row_rig = f"| Blind Judge: Invariant Rigor (/5) | **{cs['cue_primer_on']['judge']['invariant_rigor']}** | {cs['persona_plus_primer']['judge']['invariant_rigor']} | {cs['expert_persona']['judge']['invariant_rigor']} | {cs['baseline_off']['judge']['invariant_rigor']} |"
        row_act = f"| Blind Judge: Actionability (/5) | **{cs['cue_primer_on']['judge']['actionability']}** | {cs['persona_plus_primer']['judge']['actionability']} | {cs['expert_persona']['judge']['actionability']} | {cs['baseline_off']['judge']['actionability']} |"
        row_sco = f"| Blind Judge: Scope Fidelity (/5) | **{cs['cue_primer_on']['judge']['scope_fidelity']}** | {cs['persona_plus_primer']['judge']['scope_fidelity']} | {cs['expert_persona']['judge']['scope_fidelity']} | {cs['baseline_off']['judge']['scope_fidelity']} |"
        row_tot = f"| Blind Judge: Composite Score (/5) | **{cs['cue_primer_on']['judge']['mean_score']}** | {cs['persona_plus_primer']['judge']['mean_score']} | {cs['expert_persona']['judge']['mean_score']} | {cs['baseline_off']['judge']['mean_score']} |"
        row_ter = f"| Downstream MLP Proxy: Novel Technical Terms | **{cs['cue_primer_on']['mean_novel_terms']}** | {cs['persona_plus_primer']['mean_novel_terms']} | {cs['expert_persona']['mean_novel_terms']} | {cs['baseline_off']['mean_novel_terms']} |"
        row_wds = (
            f"| Mean Response Words (Ratio vs Baseline) | **{cs['cue_primer_on']['mean_words']} ({cs['cue_primer_on']['length_ratio_vs_baseline']}x)** | "
            f"{cs['persona_plus_primer']['mean_words']} ({cs['persona_plus_primer']['length_ratio_vs_baseline']}x) | "
            f"{cs['expert_persona']['mean_words']} ({cs['expert_persona']['length_ratio_vs_baseline']}x) | "
            f"{cs['baseline_off']['mean_words']} (1.00x) |"
        )
        table_rows = [hdr, sep, row_gt, row_win, row_rig, row_act, row_sco, row_tot, row_ter, row_wds]
    else:
        table_rows = [
            "| Metric | `prompt-primer ON` | `Expert Persona` | `Baseline OFF` |",
            "| :--- | :---: | :---: | :---: |",
            f"| **Ground-Truth Fact & Constraint Pass Rate** | **{cs['cue_primer_on']['ground_truth_pct']}%** | {cs['expert_persona']['ground_truth_pct']}% | {cs['baseline_off']['ground_truth_pct']}% |",
            f"| **Blind Sonnet Judge Wins** | **{cs['cue_primer_on']['wins']} ({cs['cue_primer_on']['win_rate_pct']}%)** | {cs['expert_persona']['wins']} ({cs['expert_persona']['win_rate_pct']}%) | {cs['baseline_off']['wins']} ({cs['baseline_off']['win_rate_pct']}%) |",
        ]

    lines = [
        "# Archive-35 Real-World 4-Way Evaluation Report (`SPEAR` v0.4 + `Persona + Primer`)",
        "",
        f"- **Source:** 35 self-contained, genericized real prompts mined from ChatGPT, Perplexity, and Grok history (mean prompt length: **{summary['mean_prompt_words']} words**).",
        f"- **Dynamic Primer Compiler:** `{summary['backend']}` (`{summary['model']}`, format=`{summary['primer_format']}`)",
        "- **Full verbatim prompts & responses:** [ARCHIVE35_TRANSCRIPTS.md](ARCHIVE35_TRANSCRIPTS.md)",
        "",
        "## 4-Way Head-to-Head Summary",
        "",
        *table_rows,
        "",
        f"*(Ties: {summary['ties']} · Mean brief term uptake: {round(summary['mean_brief_uptake'] * 100, 1)}%)*",
        "",
        "## Per-Prompt Breakdown",
        "",
        "| ID | Prompt Preview | Ground Truth (ON / P+P / PE / OFF) | Words (ON / P+P / PE / OFF) | Blind Winner | Rationale |",
        "| :--- | :--- | :---: | :---: | :---: | :--- |",
    ]
    for r in results:
        prev = r["prompt"].replace("\n", " ").replace("|", "/")[:58]
        rat = r["judge"]["rationale"].replace("|", "/")
        gt_s = " / ".join(
            f"{r['runs'][c]['invariant_hits']}/{r['runs'][c]['invariant_total']}"
            for c in conditions
        )
        wd_s = " / ".join(str(r["runs"][c]["word_count"]) for c in conditions)
        lines.append(f"| `{r['id']}` | {prev}… | {gt_s} | {wd_s} | `{r['judge']['winner']}` | {rat} |")
    return "\n".join(lines) + "\n"


def _render_transcripts(results: list[dict], conditions: tuple[str, ...] = CONDITIONS_4WAY) -> str:
    lines = ["# Archive-35 Full Verbatim 4-Way Prompt & Response Transcripts", ""]
    for r in results:
        cr = r["runs"]["cue_primer_on"]["cue_result"]
        lines.append(f"## `{r['id']}` (source: `{r['source_platform']}`, {r['prompt_words']}w prompt)")
        lines.append(f"- **Skill (`/prompt-primer`):** `mode={cr.get('mode', 'default')}`, `source={cr['source']}`, `archetype={cr.get('archetype', '-')}`, `cues={cr['cues']}` ({cr['approx_tokens']} tok, {cr['latency_ms']} ms)")
        lines.append(f"- **Blind Sonnet Judge Winner:** `{r['judge']['winner']}` — {r['judge']['rationale']}")
        lines.append(f"- **Blind Scores:** `{json.dumps(r['judge']['scores'])}`")
        lines.append("")
        for cond in conditions:
            rc = r["runs"][cond]
            lines.append(f"### `{cond}` ({rc['word_count']} words · Ground Truth {rc['invariant_hits']}/{rc['invariant_total']} · Novel Tech Terms {rc.get('novel_terms', 0)})")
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
    parser.add_argument("--format", choices=("spear", "brief", "mod-ofp"), default="spear")
    parser.add_argument("--three-way", action="store_true", help="Run 3-way instead of 4-way")
    parser.add_argument("--tag", default="", help="Suffix for output files")
    parser.add_argument("--how", default=None, help="Optional custom primer-writing instructions override")
    parser.add_argument("--resume", action="store_true", help="Resume from partial checkpoint if present")
    args = parser.parse_args(argv)

    conditions = CONDITIONS_3WAY if args.three_way else CONDITIONS_4WAY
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
        f"Running {len(pending)}/{len(prompts)} archive prompts x {len(conditions)} conditions "
        f"(format={cfg.primer_format}, extractor={cfg.backend}/{cfg.model}, target={args.target_model}, judge={args.judge_model}, workers={args.workers})...",
        flush=True,
    )
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {
            pool.submit(_eval_one, item, args.target_model, args.judge_model, cfg, args.how, conditions): item
            for item in pending
        }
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
            gt_on = res["runs"]["cue_primer_on"]["invariant_hits"]
            gt_tot = res["runs"]["cue_primer_on"]["invariant_total"]
            on_w = res["runs"]["cue_primer_on"]["word_count"]
            pp_w = res["runs"].get("persona_plus_primer", {}).get("word_count", 0)
            pe_w = res["runs"]["expert_persona"]["word_count"]
            of_w = res["runs"]["baseline_off"]["word_count"]
            print(
                f"  [{done:2d}/{len(prompts)}] {item['id']:18s} GT_ON={gt_on}/{gt_tot} "
                f"ON={on_w:4d}w P+P={pp_w:4d}w PE={pe_w:4d}w OFF={of_w:4d}w win={res['judge']['winner']}",
                flush=True,
            )

    if errors:
        print(f"Errors: {errors}", file=sys.stderr)
        return 1

    ordered = [results_map[item["id"]] for item in prompts]
    summary = _build_summary(ordered, cfg, conditions)
    (out_dir / f"archive35{sfx}_eval.json").write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")
    (out_dir / f"archive35{sfx}_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (out_dir / f"ARCHIVE35{sfx.upper()}_REPORT.md").write_text(_render_report(ordered, summary, conditions), encoding="utf-8")
    (out_dir / f"ARCHIVE35{sfx.upper()}_TRANSCRIPTS.md").write_text(_render_transcripts(ordered, conditions), encoding="utf-8")
    if partial.exists():
        partial.unlink()

    print(f"\nWrote ARCHIVE35{sfx.upper()}_REPORT.md and ARCHIVE35{sfx.upper()}_TRANSCRIPTS.md")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
