# Architecture: Dynamic `/cue-primer` Skill & `MOD-OFP` Pipeline

`cue-primer` v0.2 is an **explicit opt-in agent skill (`/cue-primer`)** — not an always-on lifecycle hook and never a static keyword lookup table. Every invocation **dynamically synthesizes** a prompt-specific `<operational_primer>` tailored to the exact prompt, using either:

1. **Default Expert Brief** (v3.2: Disciplines, Situation + Not stated, Standards & mechanisms, Expert method, Invariants, Failure conditions, Deliverables, Verification, Uncertainty, plus a post-prompt `<brief_recap>`) when invoked as `/cue-primer <prompt>`, or
2. **Custom Primer Implementation** when invoked with the optional primer-customization argument (`/cue-primer [primer: <instructions>] <prompt>` or `/cue-primer --how "<instructions>" <prompt>`), which replaces the default template and determines *how* the primer is written and *what instructions* govern writing it.

```text
Explicit Skill Invocation: /cue-primer [optional: [primer: <instructions>] | --how "<instructions>"] <prompt>
   │
   ▼
[Stage 1] Argument & Target-Prompt Resolution (arg_parser.py + skills/cue-primer/SKILL.md)
   ├─ Extracts optional custom primer-writing instructions (`[primer: ...]`, `primer:"..."`, `--how "..."`)
   │  and flags (`--primer-only`, `--quiet`, `--depth`, `--backend`, `--model`) without corrupting
   │  multiline code blocks, bullet lists (`- 32GB RAM...`), or logs (`acme :: error`).
   └─ If `<prompt>` is omitted (e.g. bare `/cue-primer` or `/cue-primer --how "..."`), resolves the
      target prompt from the active unresolved task in conversation context.
   │
   ▼
[Stage 2] Dynamic Complexity, Archetype & Budget Allocation (classifier.py + workspace.py)
   ├─ Scores structural complexity (word count, code/log blocks, sub-question density, bullet constraints).
   ├─ Detects operational practitioner archetype (in default mode):
   │    • `diagnostics_systems`        • `hardware_perf_optimization`
   │    • `code_security_audit`        • `ecosystem_tooling_eval`
   │    • `architecture_design`        • `strategy_commercial`
   │    • `general_technical`
   ├─ Scans top-level workspace manifests (<2 ms) when enabled (`pyproject.toml`, `Cargo.toml`, etc.).
   └─ Allocates adaptive primer token budget (`330–460` tokens default; `520+` for custom primers).
   │
   ▼
[Stage 3] 100% Dynamic Primer Synthesis (prompt_template.py + backends.py / SKILL.md)
   ├─ Supports both isolated model backends (`ollama` local `qwen2.5:1.5b` default, `openai-compat`,
   │  `claude-cli`, `anthropic`, `gemini`) AND zero-daemon `agent` mode (host LLM via `SKILL.md`).
   ├─ Mode A — Custom Primer (`custom_instructions` supplied):
   │    • Replaces the default 4-axis template with the user's custom primer-writing instructions,
   │      dynamically instantiating the requested sections, depth, and triggers for `<prompt>`.
   └─ Mode B — Default `MOD-OFP` (`custom_instructions` omitted):
        1. `EXPERT_METHODOLOGY`     — How a real specialist sequences causal analysis, resource math,
                                      and concrete commands/code matched to GUI vs CLI & container vs host.
        2. `MLP_PRIMITIVES`         — 15–22 canonical low-level technical noun-phrase triggers across
                                      orthogonal subspaces (protocols, syscalls, flags, bandwidth/quorum laws).
        3. `INVARIANTS_AND_TRAPS`   — 4–5 contrastive diagnostic checks and subtle failure traps where
                                      naive LLM answers conflate tools or break persistence.
        4. `VERIFICATION_AND_SCOPE` — Explicit audit of every user sub-question, required count, negative
                                      exclusion ("do NOT mention X", "without fluff"), and epistemic boundary.
   │
   ▼
[Stage 4] Sanitization, Jaccard De-Duplication & Density Scoring (sanitizer.py)
   ├─ Default mode: strips `<think>` blocks and theatrical persona phrases via word-boundary regex
   │  (while preserving technical terms like `Mixture of Experts` or `IAM principal`), deduplicates
   │  clauses across axes via pairwise token-set Jaccard similarity (>= 0.65), and protects the
   │  Prompt Contract (`VERIFICATION_AND_SCOPE`) during budget trimming.
   ├─ Custom mode: strips `<think>` blocks and outer fences while preserving the exact headings,
   │  structure, and directives dictated by the user's custom primer instructions.
   └─ Computes lexical uniqueness density (`unique_content_words / total_content_words`).
   │
   ▼
[Stage 5] Selective Epistemic `<operational_primer>` Execution (engine.py + SKILL.md)
   └─ Emits `<operational_primer mode="default|custom" ...>...</operational_primer>` (either standalone
      when `--primer-only` is set, or applied immediately in the same turn to answer `<prompt>`).
```

## Design Guarantees

1. **100% Dynamic, Zero Static Lexicon**: Primers are synthesized live from the prompt every time (cached per exact `(prompt, custom_instructions, stack, model)` hash); there are no hardcoded canned keyword lists.
2. **Explicit Opt-In, Zero Background Interference**: Packaged as a portable skill (`skills/cue-primer/SKILL.md` + `plugin.json` / `.claude-plugin` / `.codex-plugin` / `.cursor-plugin`), so normal prompts are untouched until you invoke `/cue-primer`.
3. **Full User Control Over Primer Authoring**: Passing `[primer: <instructions>]` or `--how "<instructions>"` overrides the default `MOD-OFP` template so you control how the primer itself is structured and written.
4. **Epistemic Non-Pollution**: Enforces platform neutrality (never assuming an unstated OS/distro from local runtime metadata) and contrastive boundary checks rather than shaky micro-assertions.

## v3 changes (Expert Brief)

- Sections now map one-to-one to the source post's checklist (architecture → Situation, standards, deliverables, invariants, failure conditions, verification) plus its context-management point (what is stated / not stated) and an uncertainty policy.
- Leak guard: anything after a `---`, markdown heading, or "answer:" marker inside the compiler output is discarded (v2 leaked a partial answer into 1/35 primers).
- No mid-sentence truncation: the budget drops whole low-priority bullets; Situation and Deliverables are protected (v2 cut 13/35 primers mid-sentence).
- Artifact rule: when the user supplies a file/config and asks for an operation on it, the deliverable is that operation on the artifact as given (v2 caused an unrequested rewrite on ARC01).
- `<brief_recap>` after the prompt restates the deliverables to counter instruction drift.
