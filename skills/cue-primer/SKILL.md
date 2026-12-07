---
name: cue-primer
description: "Dynamically compile a zero-persona Expert Brief (situation, standards, method, invariants, failure conditions, deliverables, verification, uncertainty) tailored to a prompt before answering it. Use only when explicitly invoked via /cue-primer or when the user asks to prime a prompt with cue-primer. Supports an optional argument ([primer: <instructions>] or --how \"<instructions>\") that customizes how the primer is written instead of the default MOD-OFP implementation."
argument-hint: "[optional: [primer: <custom primer instructions>] | --how \"<instructions>\" | --primer-only | --quiet] <prompt>"
---

# Dynamic Operational & MLP Feature Primer (`/cue-primer`)

**Core Principle:** Don't tell the model who to pretend to be; give it what an expert would actually bring. Never use persona roleplay (*"You are a 20-year principal expert..."*) and never use static keyword lists. Dynamically write a prompt-specific `<operational_primer>` Expert Brief: the disciplines involved, the situation as the user stated it (and what is not stated), named standards and mechanisms, the specialist's method, invariants, failure conditions, exact deliverables, verification, and an uncertainty policy. Then answer the prompt under that brief in the same turn.

## Step 1: Parse the Optional Primer-Customization Argument & Target Prompt

Inspect the text passed to `/cue-primer`:

1. **Optional Custom Primer-Writing Argument** (determines *how* to write the primer and *what instructions* govern primer synthesis, **replacing** the default 4-axis `MOD-OFP` template):
   - Bracketed prefix: `[primer: <custom primer instructions>] <target prompt>` (also `[how: ...]` or `[instructions: ...]`)
   - Key-value prefix: `primer:"<custom primer instructions>" <target prompt>` (also `how:"..."`)
   - CLI-style flags: `--how "<custom primer instructions>" <target prompt>` (also `--primer`, `--instructions`, `-i`, or `--how <instructions> -- <target prompt>`)
   - Optional flags:
     - `--primer-only`: Output ONLY the compiled `<operational_primer>...</operational_primer>` block and stop without answering the target prompt.
     - `--quiet`: Apply the compiled primer silently without rendering a `<details>` preview block in chat.
2. **Target Prompt Resolution**:
   - Everything after the optional customization prefix/flags is the `<target prompt>`.
   - If `<target prompt>` is empty (for example, the user typed bare `/cue-primer` or `/cue-primer [primer: focus on Linux kernel netfilter & container isolation]` right after describing a problem in chat), resolve `<target prompt>` from the active unresolved user task in the conversation. If no task exists yet, ask the user what prompt they want primed.

## Step 2: Dynamically Synthesize `<operational_primer>`

Every primer MUST be generated **100% dynamically** from the specific `<target prompt>` (zero hardcoded keyword tables):

1. **Configured Compiler Backend (when shell tools are available and `~/.config/cue-primer/config.json` uses `ollama`, `openai-compat`, `claude-cli`, `anthropic`, or `gemini`)**:
   - Run the bundled helper script via stdin so multiline code/logs and quotes stay intact:
     ```bash
     python3 "<skill_dir>/scripts/compile_primer.py" --json <<'CUE_EOF'
     <raw /cue-primer arguments>
     CUE_EOF
     ```
   - See [compile_primer.py](./scripts/compile_primer.py). If the helper exits `0` and returns non-empty `injected_text`, use that `<operational_primer>` directly.
2. **Agent-Native Dynamic Synthesis (when `backend` is `"agent"`, no shell tool is available, or no external model daemon is running)**:
   - Read [mod-ofp-spec.md](./references/mod-ofp-spec.md) and synthesize `<operational_primer>` directly from `<target prompt>`:
     - **If custom primer instructions were supplied**: Replace the default 4-axis template with the user's custom primer-writing instructions (`<operational_primer mode="custom" instructions="...">...</operational_primer>`), dynamically grounding every section, workflow rule, and technical primitive in `<target prompt>`.
     - **If no custom primer instructions were supplied**: Write the default 9-section Expert Brief (`<operational_primer mode="default" archetype="..." tier="...">...</operational_primer>`): Disciplines, Situation (+ `Not stated:`), Standards & mechanisms (14–22 named terms), Expert method, Invariants, Failure conditions, Deliverables, Verification, Uncertainty. Follow by a one-line `<brief_recap>Deliver: ...</brief_recap>` after the prompt.

## Step 3: Deliver Output

- **If `--primer-only` was passed**: Output the compiled `<operational_primer>...</operational_primer>` block verbatim and stop.
- **Otherwise**:
  1. Unless `--quiet` was passed, display the dynamically compiled primer at the top in a collapsed `<details>` disclosure so the user can inspect the exact MLP activators without visual clutter:
     ```markdown
     <details>
     <summary><code>cue-primer</code> · dynamic primer (mode: default|custom)</summary>

     ```xml
     <operational_primer ...>
     ...
     </operational_primer>
     ```

     </details>
     ```
  2. Immediately answer or execute `<target prompt>` in the **same turn**, strictly honoring the compiled primer's specialist methodology, relevant domain primitives, diagnostic invariants, platform neutrality (never assume an unstated OS/distro), and every sub-question/exclusion in `<target prompt>`. Never mention the primer inside the answer body itself.
