"""Aggregate repeated Archive-35 runs (v2 vs v3.2) into mean ± sd and a paired per-prompt comparison."""

from __future__ import annotations

import json
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "evals" / "results"
CONDS = ("cue_primer_on", "expert_persona", "baseline_off")
RUNS = {
    "v2 (4-axis MOD-OFP)": ["archive35_v2_eval.json", "archive35_v2_r2_eval.json", "archive35_v2_r3_eval.json"],
    "v3.2 (Expert Brief)": ["archive35_v32_eval.json", "archive35_v32_r2_eval.json", "archive35_v32_r3_eval.json"],
}

sys.path.insert(0, str(ROOT))
from evals.activation import novel_term_count  # noqa: E402


def _load(name: str) -> list[dict]:
    return json.loads((RES / name).read_text(encoding="utf-8"))


def _score(r: dict, c: str) -> float:
    s = r["judge"]["scores"][c]
    return (s["invariant_rigor"] + s["actionability"] + s["scope_fidelity"]) / 3.0


def _terms(r: dict, c: str) -> int:
    v = r["runs"][c].get("novel_terms")
    return v if isinstance(v, int) else novel_term_count(r["runs"][c]["response_text"], r["prompt"])


def _ms(xs: list[float]) -> str:
    if len(xs) < 2:
        return f"{xs[0]:.2f}" if xs else "-"
    return f"{statistics.mean(xs):.2f} ± {statistics.stdev(xs):.2f}"


def _bootstrap_ci(diffs: list[float], n: int = 10000, seed: int = 7) -> tuple[float, float]:
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n)]


def main() -> int:
    summary: dict = {}
    per_prompt: dict[str, dict[str, list[float]]] = {}
    lines = [
        "# Multi-Seed Archive-35 Comparison: v2 vs v3.2",
        "",
        "Each version was run 3 times on all 35 prompts (target `haiku`, compiler `haiku`, blind randomized `sonnet` judge). "
        "Persona and baseline answers are re-sampled in every run, so their spread shows the noise floor.",
        "",
        "## Per-version mean ± sd over 3 runs",
        "",
        "| Version | Condition | Wins / 35 | Rigor | Actionability | Scope | Mean of 3 scores | New tech terms | Words |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for ver, files in RUNS.items():
        missing = [f for f in files if not (RES / f).exists()]
        if missing:
            print(f"missing for {ver}: {missing}", file=sys.stderr)
            return 1
        runs = [_load(f) for f in files]
        summary[ver] = {}
        for c in CONDS:
            wins = [sum(1 for r in run if r["judge"]["winner"] == c) for run in runs]
            rig = [statistics.mean(r["judge"]["scores"][c]["invariant_rigor"] for r in run) for run in runs]
            act = [statistics.mean(r["judge"]["scores"][c]["actionability"] for r in run) for run in runs]
            sco = [statistics.mean(r["judge"]["scores"][c]["scope_fidelity"] for r in run) for run in runs]
            tot = [statistics.mean(_score(r, c) for r in run) for run in runs]
            ter = [statistics.mean(_terms(r, c) for r in run) for run in runs]
            wds = [statistics.mean(r["runs"][c]["word_count"] for r in run) for run in runs]
            summary[ver][c] = {"wins": wins, "rigor": rig, "actionability": act, "scope": sco, "mean_score": tot, "novel_terms": ter, "words": wds}
            label = {"cue_primer_on": "**prompt-primer ON**", "expert_persona": "Expert Persona", "baseline_off": "Baseline OFF"}[c]
            lines.append(
                f"| {ver} | {label} | {_ms(wins)} | {_ms(rig)} | {_ms(act)} | {_ms(sco)} | {_ms(tot)} | {_ms(ter)} | {_ms(wds)} |"
            )
        for run in runs:
            for r in run:
                d = per_prompt.setdefault(r["id"], {})
                d.setdefault(f"{ver}|on", []).append(_score(r, "cue_primer_on"))
                d.setdefault(f"{ver}|persona", []).append(_score(r, "expert_persona"))
                d.setdefault(f"{ver}|terms_on", []).append(_terms(r, "cue_primer_on"))
                for c, short in (("cue_primer_on", "on"), ("expert_persona", "persona"), ("baseline_off", "off")):
                    for dim in ("invariant_rigor", "actionability", "scope_fidelity"):
                        d.setdefault(f"{ver}|{short}_{dim}", []).append(r["judge"]["scores"][c][dim])
                d.setdefault(f"{ver}|terms_persona", []).append(_terms(r, "expert_persona"))

    v2, v3 = list(RUNS)
    ids = sorted(per_prompt)

    def paired(key_a: str, key_b: str) -> tuple[float, tuple[float, float], int, int]:
        diffs = [statistics.mean(per_prompt[i][key_a]) - statistics.mean(per_prompt[i][key_b]) for i in ids]
        lo, hi = _bootstrap_ci(diffs)
        return statistics.mean(diffs), (lo, hi), sum(1 for d in diffs if d > 0), sum(1 for d in diffs if d < 0)

    comps = [
        ("v3.2 ON vs v2 ON (judge score, 1–5)", f"{v3}|on", f"{v2}|on"),
        ("v3.2 ON vs persona (judge score)", f"{v3}|on", f"{v3}|persona"),
        ("v2 ON vs persona (judge score)", f"{v2}|on", f"{v2}|persona"),
        ("v3.2 ON vs persona (rigor)", f"{v3}|on_invariant_rigor", f"{v3}|persona_invariant_rigor"),
        ("v2 ON vs persona (rigor)", f"{v2}|on_invariant_rigor", f"{v2}|persona_invariant_rigor"),
        ("v3.2 ON vs baseline (rigor)", f"{v3}|on_invariant_rigor", f"{v3}|off_invariant_rigor"),
        ("v3.2 ON vs persona (actionability)", f"{v3}|on_actionability", f"{v3}|persona_actionability"),
        ("v3.2 ON vs persona (scope)", f"{v3}|on_scope_fidelity", f"{v3}|persona_scope_fidelity"),
        ("v3.2 ON vs baseline (scope)", f"{v3}|on_scope_fidelity", f"{v3}|off_scope_fidelity"),
        ("v3.2 ON vs v2 ON (new tech terms)", f"{v3}|terms_on", f"{v2}|terms_on"),
        ("v3.2 ON vs persona (new tech terms)", f"{v3}|terms_on", f"{v3}|terms_persona"),
        ("v2 ON vs persona (new tech terms)", f"{v2}|terms_on", f"{v2}|terms_persona"),
    ]
    lines += [
        "",
        "## Paired per-prompt comparisons (each prompt averaged over its 3 runs; 95% bootstrap CI)",
        "",
        "| Comparison | Mean difference | 95% CI | Prompts better / worse |",
        "| :--- | :---: | :---: | :---: |",
    ]
    summary["paired"] = {}
    for name, a, b in comps:
        m, (lo, hi), up, down = paired(a, b)
        sig = " (CI excludes 0)" if lo > 0 or hi < 0 else ""
        lines.append(f"| {name} | {m:+.2f}{sig} | [{lo:+.2f}, {hi:+.2f}] | {up} / {down} |")
        summary["paired"][name] = {"mean_diff": round(m, 3), "ci95": [round(lo, 3), round(hi, 3)], "better": up, "worse": down}

    (RES / "MULTISEED_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (RES / "multiseed_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
