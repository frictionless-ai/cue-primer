---
name: prompt-primer
description: "Dynamically compile a universal v1.0 SPEAR operational or diegetic-character primer tailored to any prompt before answering: Self-Discover atomic reasoning modules (arXiv:2402.03620), Step-Back first principles (arXiv:2310.06117), 2-hop Wikipedia/WordNet Personalized PageRank domain recall (wordfreq corpus IC, zero static wordlists), adversarial cross-clause invariants, and bookended Chain-of-Verification (CoVe, arXiv:2309.11495) pre-flight probes. Invoke explicitly via /prompt-primer."
argument-hint: "[optional: [primer: <custom instructions>] | --how \"<instructions>\" | --session <id> | --with-persona | --primer-only | --quiet] <prompt>"
---

# Universal Research-Backed Context & Reasoning Primer (`/prompt-primer` v1.0)

**Core Principle:** Unpack what terse, complex, or persona-wrapped prompts leave implicit across **all domains** (software, systems, science, clinical triage, legal/SaaS contracts, formal math, strategy, and character/game simulations) using peer-reviewed prompting & context-engineering mechanisms—with zero hardcoded keyword tables and zero prompt re-paraphrasing:

- **Self-Discover Reasoning Adaptation (`arXiv:2402.03620`) + Adaptive Priming Regime**: Dynamically selects and adapts 3–4 of 18 domain-agnostic atomic reasoning modules and calibrates density (`micro` / `standard` / `deep`) for high implicit-MLP signal-to-noise.
- **Step-Back First Principles (`arXiv:2310.06117`) + 2-Hop Knowledge-Graph Link-Hopping**: Grounds every primer in invariant domain laws plus 2-hop Wikipedia/WordNet Personalized PageRank concepts (`wordfreq` Zipf self-information).
- **Adversarial Cross-Clause Invariants + Bookended CoVe Verification (`arXiv:2309.11495`)**: Blocks interacting failure modes upfront and appends a post-prompt `<verification_anchor>` / `<execution_anchor>` with falsifiable pre-flight probes to defeat *Lost in the Middle* / *Context Rot* decay.

## Step 1: Parse Optional Arguments & Target Prompt

1. **Optional Custom Primer-Writing Argument**: `[primer: <instructions>] <prompt>`, `primer:"..." <prompt>`, or `--how "<instructions>" <prompt>`.
2. **Optional Multi-Turn & Mode Flags**: `--session <id>` (`--verified "..."`, `--reconsider "..."`, `--reset-session`), `--with-persona`, `--primer-only`, `--quiet`.
3. **Target Prompt Resolution**: Everything after optional flags/prefixes is `<target prompt>` (or the active unresolved user request if omitted).

## Step 2: Dynamically Synthesize `<operational_primer>`

1. **Configured Compiler Backend (`ollama`, `claude-cli`, `openai-compat`, `anthropic`, `gemini`)**:
   ```bash
   python3 "<skill_dir>/scripts/compile_primer.py" --json <<'PRIMER_EOF'
   <raw /prompt-primer arguments>
   PRIMER_EOF
   ```
   If it exits `0` with non-empty `injected_text`, use that `<operational_primer>` (and append `recap_text` after `<target prompt>` when non-empty).
2. **Agent-Native Dynamic Synthesis (`backend: "agent"`)**:
   Follow [mod-ofp-spec.md](./references/mod-ofp-spec.md) to synthesize the 5 zero-redundancy `SPEAR` v0.9 blocks (`SPECIALIST_PROFILE`, `MLP_SUBSPACES`, `CONTRASTIVE_INVARIANTS`, `EPISTEMIC_BOUNDARIES`, `SCOPE_CONTRACT`).

## Step 3: Deliver Output

- **If `--primer-only`**: Output `<operational_primer>...</operational_primer>` verbatim and stop.
- **Otherwise**:
  1. Unless `--quiet` was passed, display the compiled primer in a collapsed `<details>` block:
     ```markdown
     <details>
     <summary><code>prompt-primer</code> · dynamic SPEAR primer</summary>

     ```xml
     <operational_primer ...>
     ...
     </operational_primer>
     ```

     </details>
     ```
  2. Immediately answer or execute `<target prompt>` in the **same turn**, honoring `[HARD CONSTRAINT LOCK]` and every cross-clause invariant without mentioning the primer inside the answer body.
