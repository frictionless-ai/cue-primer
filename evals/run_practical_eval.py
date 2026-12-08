#!/usr/bin/env python3
"""16-Case 4-Way Practical Benchmark Runner: Context Primer vs Industry Role vs Role+Primer vs Raw Prompt."""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from prompt_primer.config import Config, load_config  # noqa: E402
from prompt_primer.engine import prime_prompt  # noqa: E402
from evals.activation import brief_uptake, novel_term_count  # noqa: E402
from evals.harness import (  # noqa: E402
    PERSONA_THEATER_RE,
    build_condition_prompt,
    call_target_llm,
)
from evals.judge import judge_case_blind  # noqa: E402
from evals.practical_suite import PRACTICAL_CASES  # noqa: E402

CONDITIONS_4WAY = ("cue_primer_on", "persona_plus_primer", "expert_persona", "baseline_off")


def _score_checks(text: str, checks: list[tuple[str, str, bool]]) -> dict:
    matched: list[str] = []
    missed: list[str] = []
    for name, pat, want in checks:
        found = bool(re.search(pat, text or "", re.IGNORECASE))
        if found is want:
            matched.append(name)
        else:
            missed.append(name)
    total = len(checks)
    return {
        "hits": len(matched),
        "total": total,
        "rate": round(len(matched) / max(1, total), 4),
        "matched": matched,
        "missed": missed,
        "theater": len(PERSONA_THEATER_RE.findall(text or "")),
    }


def _format_dialogue_prompt(history: list[tuple[str, str]], current_user_msg: str) -> str:
    if not history:
        return current_user_msg
    parts = ["Conversation history so far:"]
    for idx, (u_msg, a_msg) in enumerate(history, 1):
        parts.append(f"[Turn {idx} User]: {u_msg}")
        parts.append(f"[Turn {idx} Assistant]: {a_msg}")
    parts.append(f"\n[Current Turn {len(history) + 1} User Request]:\n{current_user_msg}")
    return "\n\n".join(parts)


def run_single_shot_case(
    case: dict,
    primer_cfg: Config,
    target_model: str,
    judge_model: str,
) -> dict:
    prompt_text = case["task_prompt"]
    compiled = prime_prompt(prompt_text, config=Config(**primer_cfg.to_dict()))
    role_prefix = compiled.role_prefix

    def _run_cond(cond: str) -> tuple[str, dict]:
        psent, cres = build_condition_prompt(
            prompt_text,
            cond,
            cfg=Config(**primer_cfg.to_dict()),
            prebuilt_primer=compiled if cond in {"cue_primer_on", "persona_plus_primer"} else None,
            role_prefix=role_prefix,
        )
        resp, dt_ms = call_target_llm(psent, model=target_model)
        sc = _score_checks(resp, case["checks"])
        cmeta = None
        if cres is not None:
            cmeta = {
                "mode": cres.mode,
                "domain": cres.domain,
                "role_prefix": cres.role_prefix,
                "cues": cres.cues,
                "source": cres.source,
                "latency_ms": round(cres.latency_ms, 2),
                "approx_tokens": cres.approx_tokens,
                "archetype": cres.archetype,
                "tier": cres.tier,
            }
        run_dict = {
            "condition": cond,
            "prompt_sent": psent,
            "response_text": resp,
            "model_latency_ms": round(dt_ms, 2),
            "word_count": len(resp.split()),
            "invariant_hits": sc["hits"],
            "invariant_total": sc["total"],
            "invariant_hit_rate": sc["rate"],
            "matched_invariants": sc["matched"],
            "missed_invariants": sc["missed"],
            "persona_theater_hits": sc["theater"],
            "novel_terms": novel_term_count(resp, prompt_text),
            "cue_result": cmeta,
        }
        if cond in {"cue_primer_on", "persona_plus_primer"}:
            run_dict["brief_uptake"] = round(brief_uptake(resp, compiled.cues), 3)
        return cond, run_dict

    with ThreadPoolExecutor(max_workers=4) as pool:
        results_list = list(pool.map(_run_cond, CONDITIONS_4WAY))
    runs_dict = dict(results_list)

    judge_res = judge_case_blind(
        case["id"],
        prompt_text,
        {c: runs_dict[c]["response_text"] for c in CONDITIONS_4WAY},
        judge_model=judge_model,
        is_persona_case=False,
    )
    return {
        "id": case["id"],
        "title": case["title"],
        "cohort": case["cohort"],
        "mode": "single_shot",
        "source_platform": case["source_platform"],
        "prompt": prompt_text,
        "role_prefix": role_prefix,
        "domain": compiled.domain,
        "runs": runs_dict,
        "judge": judge_res,
    }


def run_multiturn_case(
    case: dict,
    primer_cfg: Config,
    target_model: str,
    judge_model: str,
) -> dict:
    histories: dict[str, list[tuple[str, str]]] = {c: [] for c in CONDITIONS_4WAY}
    turn1_role_prefix = ""
    turn1_domain = ""
    final_runs: dict[str, dict] = {}

    with tempfile.TemporaryDirectory() as td:
        sess_dir = Path(td)
        turns = case["turns"]
        for t_idx, user_turn in enumerate(turns, 1):
            is_final = t_idx == len(turns)
            cfg_copy = Config(**primer_cfg.to_dict())
            cfg_copy.cache_enabled = False
            primer_res = prime_prompt(
                user_turn,
                config=cfg_copy,
                session_id=case["id"],
                sessions_dir=sess_dir,
            )
            if t_idx == 1:
                turn1_role_prefix = primer_res.role_prefix
                turn1_domain = primer_res.domain

            cond_prompts: dict[str, str] = {}
            for cond in CONDITIONS_4WAY:
                base_dialogue = _format_dialogue_prompt(histories[cond], user_turn)
                if cond == "baseline_off":
                    cond_prompts[cond] = base_dialogue
                elif cond == "expert_persona":
                    cond_prompts[cond] = f"{turn1_role_prefix}\n\n{base_dialogue}"
                elif cond == "cue_primer_on":
                    if histories[cond]:
                        hist_only = _format_dialogue_prompt(histories[cond], "")
                        hist_head = hist_only.rsplit("\n\n[Current Turn", 1)[0]
                        cond_prompts[cond] = (
                            f"{hist_head}\n\n{primer_res.injected_text}\n\n"
                            f"[Current Turn {t_idx} User Request]:\n{user_turn}"
                        )
                    else:
                        cond_prompts[cond] = f"{primer_res.injected_text}\n\n{user_turn}"
                elif cond == "persona_plus_primer":
                    if histories[cond]:
                        hist_only = _format_dialogue_prompt(histories[cond], "")
                        hist_head = hist_only.rsplit("\n\n[Current Turn", 1)[0]
                        cond_prompts[cond] = (
                            f"{turn1_role_prefix}\n\n{hist_head}\n\n{primer_res.injected_text}\n\n"
                            f"[Current Turn {t_idx} User Request]:\n{user_turn}"
                        )
                    else:
                        cond_prompts[cond] = f"{turn1_role_prefix}\n\n{primer_res.injected_text}\n\n{user_turn}"

            def _exec_turn(cond: str) -> tuple[str, str, float]:
                resp, dt_ms = call_target_llm(cond_prompts[cond], model=target_model)
                return cond, resp, dt_ms

            with ThreadPoolExecutor(max_workers=4) as pool:
                turn_outs = list(pool.map(_exec_turn, CONDITIONS_4WAY))

            for cond, resp, dt_ms in turn_outs:
                histories[cond].append((user_turn, resp))
                if is_final:
                    sc = _score_checks(resp, case["checks"])
                    full_user_transcript = "\n\n".join(f"Turn {i}: {t}" for i, t in enumerate(turns, 1))
                    run_dict = {
                        "condition": cond,
                        "prompt_sent": cond_prompts[cond],
                        "response_text": resp,
                        "model_latency_ms": round(dt_ms, 2),
                        "word_count": len(resp.split()),
                        "invariant_hits": sc["hits"],
                        "invariant_total": sc["total"],
                        "invariant_hit_rate": sc["rate"],
                        "matched_invariants": sc["matched"],
                        "missed_invariants": sc["missed"],
                        "persona_theater_hits": sc["theater"],
                        "novel_terms": novel_term_count(resp, full_user_transcript),
                        "cue_result": (
                            {
                                "mode": primer_res.mode,
                                "domain": primer_res.domain,
                                "role_prefix": turn1_role_prefix,
                                "cues": primer_res.cues,
                                "source": primer_res.source,
                                "latency_ms": round(primer_res.latency_ms, 2),
                                "approx_tokens": primer_res.approx_tokens,
                                "session_turn": t_idx,
                            }
                            if cond in {"cue_primer_on", "persona_plus_primer"}
                            else None
                        ),
                    }
                    if cond in {"cue_primer_on", "persona_plus_primer"}:
                        run_dict["brief_uptake"] = round(brief_uptake(resp, primer_res.cues), 3)
                    final_runs[cond] = run_dict

    prompt_display = "\n\n".join(f"Turn {i}: {t}" for i, t in enumerate(case["turns"], 1))
    judge_res = judge_case_blind(
        case["id"],
        prompt_display,
        {c: final_runs[c]["response_text"] for c in CONDITIONS_4WAY},
        judge_model=judge_model,
        is_persona_case=False,
    )
    return {
        "id": case["id"],
        "title": case["title"],
        "cohort": case["cohort"],
        "mode": "multiturn",
        "source_platform": case["source_platform"],
        "prompt": prompt_display,
        "role_prefix": turn1_role_prefix,
        "domain": turn1_domain,
        "runs": final_runs,
        "judge": judge_res,
    }


def _aggregate(rows: list[dict]) -> dict:
    wins = {c: 0 for c in (*CONDITIONS_4WAY, "tie")}
    by_cond = {
        c: {
            "wins": 0,
            "rigor": [],
            "action": [],
            "scope": [],
            "composite": [],
            "check_hits": 0,
            "check_total": 0,
            "words": [],
            "novel_terms": [],
            "theater": [],
            "primer_tokens": [],
        }
        for c in CONDITIONS_4WAY
    }
    by_cohort: dict[str, dict[str, dict]] = {}

    for r in rows:
        coh = r.get("cohort", "other")
        c_map = by_cohort.setdefault(
            coh,
            {c: {"wins": 0, "check_hits": 0, "check_total": 0, "composite": []} for c in CONDITIONS_4WAY},
        )
        w = (r.get("judge") or {}).get("winner", "tie")
        wins[w] = wins.get(w, 0) + 1
        if w in CONDITIONS_4WAY:
            by_cond[w]["wins"] += 1
            c_map[w]["wins"] += 1
        scores = (r.get("judge") or {}).get("scores", {}) or {}
        for c in CONDITIONS_4WAY:
            rc = (r.get("runs") or {}).get(c) or {}
            sc = scores.get(c) or {}
            rig = float(sc.get("invariant_rigor", 3))
            act = float(sc.get("actionability", 3))
            scp = float(sc.get("scope_fidelity", 3))
            comp = (rig + act + scp) / 3.0
            by_cond[c]["rigor"].append(rig)
            by_cond[c]["action"].append(act)
            by_cond[c]["scope"].append(scp)
            by_cond[c]["composite"].append(comp)
            by_cond[c]["check_hits"] += int(rc.get("invariant_hits", 0))
            by_cond[c]["check_total"] += int(rc.get("invariant_total", 0))
            by_cond[c]["words"].append(int(rc.get("word_count", 0)))
            by_cond[c]["novel_terms"].append(int(rc.get("novel_terms", 0)))
            by_cond[c]["theater"].append(int(rc.get("persona_theater_hits", 0)))
            cm = rc.get("cue_result") or {}
            if cm.get("approx_tokens"):
                by_cond[c]["primer_tokens"].append(int(cm["approx_tokens"]))
            c_map[c]["check_hits"] += int(rc.get("invariant_hits", 0))
            c_map[c]["check_total"] += int(rc.get("invariant_total", 0))
            c_map[c]["composite"].append(comp)

    cond_summary = {}
    for c in CONDITIONS_4WAY:
        d = by_cond[c]
        cond_summary[c] = {
            "wins": d["wins"],
            "mean_composite": round(statistics.mean(d["composite"]), 2) if d["composite"] else 0.0,
            "mean_rigor": round(statistics.mean(d["rigor"]), 2) if d["rigor"] else 0.0,
            "mean_actionability": round(statistics.mean(d["action"]), 2) if d["action"] else 0.0,
            "mean_scope": round(statistics.mean(d["scope"]), 2) if d["scope"] else 0.0,
            "check_hits": d["check_hits"],
            "check_total": d["check_total"],
            "check_rate": round(d["check_hits"] / max(1, d["check_total"]), 4),
            "mean_words": round(statistics.mean(d["words"]), 1) if d["words"] else 0.0,
            "mean_novel_terms": round(statistics.mean(d["novel_terms"]), 1) if d["novel_terms"] else 0.0,
            "total_theater": sum(d["theater"]),
            "mean_primer_tokens": round(statistics.mean(d["primer_tokens"]), 1) if d["primer_tokens"] else 0.0,
        }

    cohort_summary = {}
    for coh, m in by_cohort.items():
        cohort_summary[coh] = {
            c: {
                "wins": m[c]["wins"],
                "check_hits": m[c]["check_hits"],
                "check_total": m[c]["check_total"],
                "check_rate": round(m[c]["check_hits"] / max(1, m[c]["check_total"]), 4),
                "mean_composite": round(statistics.mean(m[c]["composite"]), 2) if m[c]["composite"] else 0.0,
            }
            for c in CONDITIONS_4WAY
        }

    return {
        "total_cases": len(rows),
        "wins": wins,
        "conditions": cond_summary,
        "cohorts": cohort_summary,
    }


def _write_markdown_report(rows: list[dict], summary: dict, path: Path) -> None:
    cond_names = {
        "cue_primer_on": "Context Primer",
        "persona_plus_primer": "Role + Primer",
        "expert_persona": "Industry Role",
        "baseline_off": "Raw Prompt",
    }
    lines = [
        "# Practical 16-Case 4-Way Benchmark Report",
        "",
        "Compares blind domain `<context_primer>` against standard industry role prompting (`You are a <role> specializing in <domain>.`), their combination, and the unmodified user prompt.",
        "",
        "## Overall Results",
        "",
        "| Condition | Blind Judge Wins | Composite (/5) | Rigor | Actionability | Scope | Objective Checks | Mean Words |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for c in CONDITIONS_4WAY:
        d = summary["conditions"][c]
        lines.append(
            f"| {cond_names[c]} | {d['wins']}/{summary['total_cases']} | {d['mean_composite']:.2f} | "
            f"{d['mean_rigor']:.2f} | {d['mean_actionability']:.2f} | {d['mean_scope']:.2f} | "
            f"{d['check_hits']}/{d['check_total']} ({d['check_rate'] * 100:.1f}%) | {d['mean_words']:.1f} |"
        )
    lines.extend(["", "## Per-Cohort Breakdown", ""])
    for coh, cmap in summary["cohorts"].items():
        lines.append(f"### {coh}")
        lines.append("")
        lines.append("| Condition | Wins | Objective Checks | Composite (/5) |")
        lines.append("| :--- | :---: | :---: | :---: |")
        for c in CONDITIONS_4WAY:
            cd = cmap[c]
            lines.append(
                f"| {cond_names[c]} | {cd['wins']} | {cd['check_hits']}/{cd['check_total']} ({cd['check_rate'] * 100:.1f}%) | {cd['mean_composite']:.2f} |"
            )
        lines.append("")

    lines.extend(["## Per-Case Details", ""])
    for r in rows:
        j = r.get("judge") or {}
        w = j.get("winner", "tie")
        lines.append(f"- **{r['id']}** ({r['cohort']}): winner `{cond_names.get(w, w)}`. {j.get('rationale', '')}")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run 16-case 4-way practical evaluation")
    parser.add_argument("--primer-model", default="claude-haiku-5-5")
    parser.add_argument("--target-model", default="claude-haiku-5-5")
    parser.add_argument("--judge-model", default="claude-sonnet-5-5")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--out", default="evals/results/practical_eval.json")
    parser.add_argument("--summary-out", default="evals/results/practical_summary.json")
    parser.add_argument("--report-out", default="evals/results/PRACTICAL_REPORT.md")
    args = parser.parse_args(argv)

    cfg = load_config()
    cfg.backend = "claude-cli"
    cfg.model = args.primer_model
    cfg.cache_enabled = False
    cfg.primer_format = "spear"

    cases = PRACTICAL_CASES[: args.limit] if args.limit > 0 else PRACTICAL_CASES
    rows: list[dict] = []
    t_start = time.perf_counter()

    for idx, case in enumerate(cases, 1):
        t0 = time.perf_counter()
        print(f"[{idx}/{len(cases)}] Running {case['id']} ({case['cohort']}, {case['mode']})...", flush=True)
        if case["mode"] == "multiturn":
            row = run_multiturn_case(case, cfg, args.target_model, args.judge_model)
        else:
            row = run_single_shot_case(case, cfg, args.target_model, args.judge_model)
        rows.append(row)
        w = (row.get("judge") or {}).get("winner", "tie")
        hits_str = ", ".join(
            f"{c}={row['runs'][c]['invariant_hits']}/{row['runs'][c]['invariant_total']}"
            for c in CONDITIONS_4WAY
        )
        print(f"  done in {time.perf_counter() - t0:.1f}s | winner={w} | checks: {hits_str}", flush=True)

        # Save incremental progress after each case so partial runs aren't lost
        out_path = ROOT / args.out
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(rows, indent=2), encoding="utf-8")

    summary = _aggregate(rows)
    (ROOT / args.summary_out).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _write_markdown_report(rows, summary, ROOT / args.report_out)

    print(f"\nCompleted {len(rows)} cases in {time.perf_counter() - t_start:.1f}s")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
