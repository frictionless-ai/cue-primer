---
name: cue-primer
description: "Dynamically compile a high-density SPEAR operational or semantic-character primer tailored to a prompt before answering it: functional specialist methodology & orthogonal technical MLP subspaces for engineering/research tasks (`SPEAR-Fork`), or rich character ontology, diegetic craft/world lexicon, voice/prosody, psychological friction, and player-agency/schema guardrails for video-game NPCs, TTRPGs, and interactive personas (`SPEAR-Persona`). Invoke explicitly via /cue-primer. Supports optional custom primer instructions ([primer: ...] or --how \"...\"), --session <id> drift protection, cue-primer checkpoint, and --with-persona."
argument-hint: "[optional: [primer: <custom instructions>] | --how \"<instructions>\" | --session <id> | --with-persona | --primer-only | --quiet] <prompt>"
---

# Dynamic Specialist, Character & MLP Feature Primer (`/cue-primer` v0.6 `SPEAR-Fork` + `SPEAR-Persona`)

**Core Principle:** Unpack what shallow prompts and `"You are X"` labels leave implicit—without static keyword tables and without wasting tokens paraphrasing the user's prompt:
- **For Engineering, Research, Math & Writing Tasks (`SPEAR-Fork`, 6 scenario topologies)**: Synthesize functional specialist working practice, 18–24 orthogonal technical subspace triggers, anti-poisoning decision forks, epistemic boundaries, and topology-proportional scope contracts.
- **For Video-Game NPCs, TTRPG Game Masters & Interactive Personas (`SPEAR-Persona`, `persona_character` topology)**: Decompose the character/persona with maximum semantic relevance across `Character Ontology, Psychology & Diegetic Identity`, `4 Diegetic Craft, Idiolect/Prosody, Psychological Friction & Game-Loop MLP Subspaces`, `Anti-Cliché & Player-Agency Invariants`, `Diegetic Knowledge Horizon`, and `Scene/Schema/TTS Pacing Contract`.

## Step 1: Parse Optional Arguments & Target Prompt

Inspect the text passed to `/cue-primer`:

1. **Optional Custom Primer-Writing Argument** (replaces the default `SPEAR` template and dictates *how* the primer itself is structured and written):
   - Bracketed prefix: `[primer: <custom primer instructions>] <target prompt>` (also `[how: ...]`, `[instructions: ...]`)
   - Key-value prefix: `primer:"<custom primer instructions>" <target prompt>`
   - Flag form: `--how "<custom primer instructions>" <target prompt>` (also `--primer`, `--instructions`, `-i`, or `--how <instructions> -- <target prompt>`)
2. **Optional Multi-Turn & Mode Flags**:
   - `--session <id>`: Enable multi-turn drift-resistant session tracking (persisting standing rules, architecture facts, `--verified "<outcome>"`, and `--reconsider "<invalidated assumption>"` across turns; `--reset-session` clears it).
   - `--with-persona`: Combine explicit senior-specialist role prefix + `<operational_primer>`.
   - `--primer-only`: Output ONLY `<operational_primer>...</operational_primer>` and stop without answering `<target prompt>`.
   - `--quiet`: Apply the primer silently without rendering a `<details>` preview block in chat.
3. **Target Prompt Resolution**:
   - Everything after optional flags/prefixes is `<target prompt>`. If empty, resolve `<target prompt>` from the active unresolved user task in conversation context.

## Step 2: Dynamically Synthesize `<operational_primer>`

1. **Configured Compiler Backend (`ollama`, `openai-compat`, `claude-cli`, `anthropic`, `gemini`)**:
   - Run [compile_primer.py](./scripts/compile_primer.py) via stdin so multiline code, logs, and quotes stay intact:
     ```bash
     python3 "<skill_dir>/scripts/compile_primer.py" --json <<'CUE_EOF'
     <raw /cue-primer arguments>
     CUE_EOF
     ```
   - If it exits `0` with non-empty `injected_text`, use that `<operational_primer>`.
2. **Agent-Native Dynamic Synthesis (`backend: "agent"` or when no external model daemon is reachable)**:
   - Follow [mod-ofp-spec.md](./references/mod-ofp-spec.md) to synthesize `<operational_primer>` directly:
     - **Custom Mode** (`custom_instructions` provided): Follow the user's custom primer-writing instructions verbatim (`<operational_primer mode="custom" ...>`).
     - **Default `SPEAR` Mode**: Compile the 5 zero-redundancy `SPEAR` blocks (`Specialist Identity & Working Practice`, `Downstream Technical Subspaces & Activators` across 3–4 named `[Subspaces]`, `Governing Invariants & Contrastive Traps`, `Epistemic Boundaries`, and `Execution & Scope Contract`), plus a `Session State Ledger` if continuing a multi-turn troubleshooting/design thread.

## Step 3: Deliver Output

- **If `--primer-only`**: Output `<operational_primer>...</operational_primer>` verbatim and stop.
- **Otherwise**:
  1. Unless `--quiet` was passed, display the compiled primer in a collapsed `<details>` block:
     ```markdown
     <details>
     <summary><code>cue-primer</code> · dynamic SPEAR primer</summary>

     ```xml
     <operational_primer ...>
     ...
     </operational_primer>
     ```

     </details>
     ```
  2. Immediately answer or execute `<target prompt>` in the **same turn**, embodying the specialist working practice, activating only the technical subspaces matching the stated setup, preserving any user-supplied artifact verbatim unless asked to edit it, and keeping length strictly proportional to the request. Never mention the primer inside the answer body.
