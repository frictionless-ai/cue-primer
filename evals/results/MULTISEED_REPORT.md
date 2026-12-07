# Multi-Seed Archive-35 Comparison: v2 vs v3.2

Each version was run 3 times on all 35 prompts (target `haiku`, compiler `haiku`, blind randomized `sonnet` judge). Persona and baseline answers are re-sampled in every run, so their spread shows the noise floor.

## Per-version mean ± sd over 3 runs

| Version | Condition | Wins / 35 | Rigor | Actionability | Scope | Mean of 3 scores | New tech terms | Words |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| v2 (4-axis MOD-OFP) | **cue-primer ON** | 13.33 ± 5.13 | 3.63 ± 0.14 | 3.50 ± 0.19 | 3.32 ± 0.10 | 3.49 ± 0.14 | 28.10 ± 1.29 | 576.62 ± 13.91 |
| v2 (4-axis MOD-OFP) | Expert Persona | 12.00 ± 2.65 | 3.38 ± 0.04 | 3.54 ± 0.12 | 3.18 ± 0.06 | 3.37 ± 0.05 | 30.84 ± 1.04 | 672.41 ± 13.15 |
| v2 (4-axis MOD-OFP) | Baseline OFF | 9.67 ± 3.06 | 3.10 ± 0.04 | 3.50 ± 0.04 | 3.68 ± 0.10 | 3.43 ± 0.01 | 25.17 ± 1.33 | 568.31 ± 9.56 |
| v3.2 (Expert Brief) | **cue-primer ON** | 10.67 ± 2.31 | 3.71 ± 0.10 | 3.49 ± 0.08 | 3.16 ± 0.09 | 3.45 ± 0.08 | 31.77 ± 2.11 | 626.90 ± 6.13 |
| v3.2 (Expert Brief) | Expert Persona | 13.33 ± 2.52 | 3.43 ± 0.13 | 3.55 ± 0.07 | 3.27 ± 0.08 | 3.42 ± 0.09 | 28.56 ± 1.02 | 663.35 ± 11.98 |
| v3.2 (Expert Brief) | Baseline OFF | 10.00 ± 3.61 | 3.08 ± 0.04 | 3.55 ± 0.11 | 3.72 ± 0.04 | 3.45 ± 0.06 | 24.96 ± 1.46 | 573.66 ± 0.85 |

## Paired per-prompt comparisons (each prompt averaged over its 3 runs; 95% bootstrap CI)

| Comparison | Mean difference | 95% CI | Prompts better / worse |
| :--- | :---: | :---: | :---: |
| v3.2 ON vs v2 ON (judge score, 1–5) | -0.03 | [-0.19, +0.13] | 15 / 19 |
| v3.2 ON vs persona (judge score) | +0.04 | [-0.12, +0.19] | 13 / 17 |
| v2 ON vs persona (judge score) | +0.12 | [-0.04, +0.27] | 17 / 14 |
| v3.2 ON vs persona (rigor) | +0.29 (CI excludes 0) | [+0.09, +0.49] | 24 / 7 |
| v2 ON vs persona (rigor) | +0.25 (CI excludes 0) | [+0.08, +0.42] | 21 / 8 |
| v3.2 ON vs baseline (rigor) | +0.64 (CI excludes 0) | [+0.47, +0.81] | 30 / 2 |
| v3.2 ON vs persona (actionability) | -0.07 | [-0.25, +0.11] | 11 / 14 |
| v3.2 ON vs persona (scope) | -0.10 | [-0.38, +0.18] | 12 / 17 |
| v3.2 ON vs baseline (scope) | -0.56 (CI excludes 0) | [-0.82, -0.29] | 4 / 27 |
| v3.2 ON vs v2 ON (new tech terms) | +3.68 (CI excludes 0) | [+1.00, +6.37] | 23 / 12 |
| v3.2 ON vs persona (new tech terms) | +3.21 (CI excludes 0) | [+0.21, +6.04] | 22 / 13 |
| v2 ON vs persona (new tech terms) | -2.74 | [-5.85, +0.04] | 12 / 21 |
