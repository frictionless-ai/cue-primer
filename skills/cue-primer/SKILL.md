---
name: cue-primer
description: "Dynamically compile a high-density SPEAR operational primer (functional specialist identity & working practice, orthogonal MLP activator subspaces, contrastive invariants, epistemic boundaries, scope contract, and optional multi-turn session state) tailored to a prompt before answering it. Invoke explicitly via /cue-primer. Supports optional custom primer-writing instructions ([primer: ...] or --how \"...\"), optional --session <id> drift protection, and optional --with-persona mode."
argument-hint: "[optional: [primer: <custom instructions>] | --how \"<instructions>\" | --session <id> | --with-persona | --primer-only | --quiet] <prompt>"
---

# Dynamic Specialist & MLP Feature Primer (`/cue-primer` v0.4 `SPEAR`)

**Core Principle:** Unpack what a non-expert or terse user leaves implicit—without empty `"20+ years world-class"` resume theater, without static keyword tables, and without wasting tokens paraphrasing the user's prompt. Dynamically synthesize a prompt-specific `<operational_primer>` defining **what exact functional specialist owns the problem and how they work, 18–26 orthogonal technical triggers grouped across technical subspaces to fire downstream MLP key-value memories, contrastive governing invariants vs naive LLM mistakes, unstated facts never to assume, and strict fidelity to the user's deliverable and scope**—then answer the prompt in the same turn.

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
