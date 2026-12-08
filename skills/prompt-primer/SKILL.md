---
name: prompt-primer
description: "Dynamically compile a knowledge-graph link-hopped SPEAR v0.9 operational or diegetic-character primer tailored to a prompt before answering it: 2-hop Wikipedia/WordNet Personalized PageRank domain recall (`wordfreq` corpus IC, zero static wordlists), adversarial cross-clause invariant synthesis, zero-stub completeness gates for large web apps/games/SVGs (`monumental_artifact`), and root-relative layered build-verify loops for 30+ tool-call workspace missions (`agentic_multitool_mission`). Invoke explicitly via /prompt-primer."
argument-hint: "[optional: [primer: <custom instructions>] | --how \"<instructions>\" | --session <id> | --with-persona | --primer-only | --quiet] <prompt>"
---

# Dynamic Knowledge-Graph & Adversarial Invariant Primer (`/prompt-primer` v0.9)

**Core Principle:** Unpack what terse, lazy, or persona-wrapped prompts leave implicit—using dynamic 2-hop semantic link-hopping (`wordfreq` Zipf self-information + Wikipedia lead-paragraph `[[Hyperlinks]]` + offline WordNet `oewn:2024` + `networkx` Personalized PageRank) and adversarial cross-clause invariant synthesis, with zero static keyword tables and zero prompt re-paraphrasing:

- **For Monumental Single-Shot Apps, Persona Games & Vector SVGs (`monumental_artifact`)**: Enforces complete zero-stub implementation, unified live-render & file-export pipelines, independent state-reducer guards, polyphonic/numeric headroom, gesture-gated browser APIs, async generation cancellation on Stop/Restart, and diegetic psychology-to-mechanics binding.
- **For Multi-Tool Agentic Engineering Missions (`agentic_multitool_mission`, 25–60+ tool calls)**: Enforces exact root-relative workspace paths, upfront schema/ephemeral-port (`--port 0`) locking, XML/HTML entity escaping, bounded (`<10s`) in-memory fuzzing + live loopback HTTP verification, and a post-prompt `<execution_anchor>` so verification never washes out across dozens of tool calls.
- **For Cognitive Stances (`cognitive_stance`) vs Fictional Roleplay (`persona_character`)**: Separates analytical/Socratic/critic/negotiator/coach workflows (zero theatrical stage directions) from diegetic NPCs/GMs (lived craft lexicon, voice cadence, total sentence-unit caps, and player-agency locks).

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
