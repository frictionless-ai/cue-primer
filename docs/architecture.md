# Architecture: Dynamic `/cue-primer` Skill & `SPEAR` v0.4 Pipeline

`cue-primer` v0.4 is an **explicit opt-in agent skill (`/cue-primer`)** implementing **SPEAR (*Specialist Profile, Epistemic Invariants, & Associative Recall*)** plus **Multi-Turn Drift-Resistant Session State**.

```text
Explicit Skill Invocation:
  /cue-primer [optional: [primer: <instructions>] | --how "..." | --session <id> | --with-persona] <prompt>
   │
   ▼
[Stage 1] Argument, Session-State & Target-Prompt Resolution (arg_parser.py + session.py)
   ├─ Extracts optional custom primer-writing instructions (`[primer: ...]`, `primer:"..."`, `--how "..."`),
   │  multi-turn flags (`--session`, `--preserve`, `--verified`, `--reconsider`, `--reset-session`),
   │  and `--with-persona` / `--primer-only` / `--quiet` without corrupting multiline code or logs.
   └─ When `--session <id>` is active, loads & updates `~/.cache/cue-primer/sessions/<id>.json` separating:
        1. Consistent rules   (standing exclusions & tone across the whole conversation)
        2. Preserved setup    (pinned architecture, hardware, versions)
        3. Verified state     (confirmed diagnostic findings — do not re-litigate)
        4. Reconsider queue   (prior assumptions invalidated by new errors or user pivots)
   │
   ▼
[Stage 2] Dynamic Complexity, Archetype & Adaptive Budget Allocation (classifier.py + workspace.py)
   ├─ Scores prompt complexity, detects practitioner archetype (`diagnostics_systems`,
   │  `hardware_perf_optimization`, `code_security_audit`, `ecosystem_tooling_eval`,
   │  `architecture_design`, `strategy_commercial`, `general_technical`), and scans workspace manifests.
   └─ Allocates adaptive token budget (`380–500` tokens default; `560+` for custom primers).
   │
   ▼
[Stage 3] Dual-Mode Dynamic Primer Synthesis (prompt_template.py + backends.py / SKILL.md)
   ├─ Isolates `<user_request>...</user_request>` so CLI wrapper `<env>` metadata (`/tmp`, host OS) never leaks.
   ├─ Mode A — Custom Primer (`custom_instructions` supplied):
   │    • Replaces the default template with the user's custom primer-writing instructions.
   └─ Mode B — Default `SPEAR` v0.4 (`custom_instructions` omitted, zero prompt paraphrasing):
        1. `SPECIALIST_PROFILE`      — Functional practitioner identity & working causal mental model.
        2. `MLP_SUBSPACES`           — 18–26 canonical low-level technical triggers grouped across 3–4
                                       named orthogonal `[Subspaces]` to fire distinct FFN key-value circuits.
        3. `CONTRASTIVE_INVARIANTS`  — 3–5 `<Governing Law> — avoid <Naive LLM Trap>` pairs.
        4. `EPISTEMIC_BOUNDARIES`    — Unstated environment variables never to assume + 1-line uncertainty rule.
        5. `SCOPE_CONTRACT`          — Verbatim fidelity to deliverable shape, counts, exclusions, and
                                       byte-identical preservation of user-supplied config/code payloads.
   │
   ▼
[Stage 4] Sanitization, Leak Guard, Jaccard De-Duplication & Budget Trimming (sanitizer.py)
   ├─ Strips `<think>` blocks, answer leaks (`---`, `Real answer:`), CLI `/tmp` or host-kernel leaks,
   │  and theatrical resume bragging (`20+ years world-class`) while keeping functional specialist titles.
   ├─ Deduplicates across sections via token-set Jaccard similarity (>= 0.65) and drops whole bullets
   │  when over budget (never truncating mid-sentence; `SCOPE_CONTRACT` is protected).
   │
   ▼
[Stage 5] Selective `<operational_primer>` Execution (engine.py + SKILL.md)
   └─ Emits `<operational_primer mode="default" format="spear" ...>` (optionally paired with explicit
      persona role prefix when `--with-persona` is enabled) to guide the downstream response.
```
