# Architecture: Dynamic `/prompt-primer` v0.9 Pipeline (Knowledge-Graph Link-Hopping & Adversarial Invariant Synthesis)

`prompt-primer` v0.9 operationalizes `u/th3w1zard1`'s thesis (*"Stop telling LLMs who to pretend to be. Tell them what you actually expect."*) with **zero hardcoded stopword or umbrella-word tables**, combining **2-Hop Wikipedia/WordNet Hyperlink Spreading Activation (`networkx` Personalized PageRank)**, **Corpus Information Theory (`wordfreq` Zipf self-information)**, and **Adversarial Cross-Clause Invariant Synthesis** for tasks ranging from surgical 1-command edits to **1,200+ line Web Apps, Playable Persona HTML5 Games, Procedural Vector SVGs, and 30–60+ Tool-Call Multi-File Repositories**.

```text
Explicit Skill / CLI Invocation:
  /prompt-primer [optional: [primer: <instructions>] | --how "..." | --session <id> | --with-persona] <prompt>
   │
   ▼
[Stage 1] Argument, Decimal/FQDN-Safe Session Ledger & Payload-Safe Constraint Lock
   ├─ arg_parser.py + session.py: Persists Turn-1..N rules, FQDNs, service counts, and empirical
   │  measurements (e.g., `11.5 tok/s`, `HTTP/1.1`) across turns without period-truncation drift.
   └─ precision.py (`extract_hard_constraints`): Strips fenced code/log blocks before extracting
      hard locks (`COMPLETE ARTIFACT GATE`, `AGENTIC MULTI-TOOL GATE`, JSON-only, spoken/TTS caps,
      total sentence-unit ceilings, and byte-exact payload preservation).
   │
   ▼
[Stage 2] Dynamic 2-Hop Semantic Knowledge-Graph Link-Hopper (semantic_graph.py)
   ├─ Extracts high-information domain/persona noun concepts dynamically via `wordfreq` Zipf
   │  Shannon self-information (zero hardcoded `_STOPWORDS` or `BROAD_UMBRELLA_TERMS`).
   ├─ Traverses 2 hops of inline lead-paragraph `[[Hyperlinks]]` & definitional sentences from
   │  Wikipedia (SQLite-cached in `~/.cache/prompt-primer/semantic_kg_v2.sqlite`, disambiguation-filtered
   │  and context-coherence verified) + offline Open English WordNet (`wn` `oewn:2024`) noun synsets.
   └─ Runs `networkx` Personalized PageRank (`alpha=0.82`) biased toward prompt seeds to surface
      converging multi-hop methodological & diegetic craft concepts (`<semantic_knowledge_graph_hops>`).
   │
   ▼
[Stage 3] Multi-Topology & Adversarial Cross-Clause Invariant Compiler (classifier.py + prompt_template.py)
   ├─ Routes across `monumental_artifact`, `agentic_multitool_mission`, `persona_character`,
   │  `cognitive_stance` (zero theatrical stage props), `debug_ops`, `compare_curate`,
   │  `codebase_patch`, `math_algo_proof`, `research_strategy`, and `writing_editing`.
   └─ Synthesizes:
        1. `SPECIALIST_PROFILE`      — Functional causal workflow & subsystem execution order.
        2. `MLP_SUBSPACES`           — Knowledge-graph-seeded 2–5 word conjunctive domain/craft triggers.
        3. `CONTRASTIVE_INVARIANTS`  — Adversarial cross-clause interaction guards (independent state
                                       reducers, cardinality/boundary math, headroom/lifecycle cancellation,
                                       unified live/export pipelines, root-relative paths, `<10s` fuzzers).
        4. `EPISTEMIC_BOUNDARIES`    — Unstated platforms/defaults isolated from CLI `/tmp` metadata.
        5. `SCOPE_CONTRACT`          — Surgical zero-paraphrasing deliverable & verification gate.
   │
   ▼
[Stage 4] Corpus-IC + PageRank Resonance + Submodular MMR Precision Gate (precision.py + sanitizer.py)
   └─ Scores candidate cues continuously by `wordfreq` phrase information content + PageRank graph
      resonance + subspace coherence - prompt redundancy, selecting orthogonal cues via greedy MMR.
   │
   ▼
[Stage 5] `<operational_primer>` + Post-Prompt `<execution_anchor>` (engine.py)
   └─ Prepends `[HARD CONSTRAINT LOCK]` + `<operational_primer>` and (for heavy/multi-tool builds)
      appends a compact ~30-token `<execution_anchor>` so final live Bash E2E verification and
      zero-stub completeness never wash out across 1,000+ generated lines or 60+ tool calls.
```
