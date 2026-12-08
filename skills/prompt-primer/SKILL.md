---
name: prompt-primer
description: "Generate a short blind domain context primer before running a prompt. Extracts a clean role and domain topic, then writes 3 plain declarative sentences covering standard practice, common pitfalls, and what a working result looks like, without peeking at the prompt or adding shouty checklists. Invoke via /prompt-primer."
argument-hint: "[optional: [primer: <custom instructions>] | --how \"<instructions>\" | --session <id> | --with-role | --primer-only | --quiet] <prompt>"
---

# Prompt Primer (`/prompt-primer` v2.0)

Adds a short, declarative `<context_primer>` block ahead of your prompt so the model starts with the right domain standards and common pitfalls in context.

How it works:

1. **Stage 1 (domain extraction):** Strips fenced code/log bodies from the prompt and extracts only a plain `ROLE` and a short `DOMAIN` topic.
2. **Stage 2 (blind domain primer):** Sees *only* `ROLE` and `DOMAIN` (never the prompt itself) and writes 3 plain-English declarative sentences (~45 to 70 words) covering standard practice, common failure modes, and what a working setup looks like.
3. **Multi-turn session notes (`--session <id>`):** Carries forward standing constraints, setup facts, verified checks, and corrections so the model doesn't forget what you already ruled out in earlier turns.

## Step 1: Parse Arguments and Target Prompt

1. Optional custom primer instructions: `[primer: <instructions>] <prompt>`, `primer:"..." <prompt>`, or `--how "<instructions>" <prompt>`.
2. Optional flags: `--session <id>` (`--verified "..."`, `--preserve "..."`, `--reconsider "..."`, `--reset-session`), `--with-role` (or `--with-persona`), `--primer-only`, `--quiet`.
3. Target prompt: everything after optional flags is `<target prompt>`.

## Step 2: Compile `<context_primer>`

1. Configured compiler backend (`claude-cli`, `ollama`, `openai-compat`, `anthropic`, `gemini`):
   ```bash
   python3 "<skill_dir>/scripts/compile_primer.py" --json <<'PRIMER_EOF'
   <raw /prompt-primer arguments>
   PRIMER_EOF
   ```
   If exit code is `0` and `injected_text` is non-empty, prepend `injected_text` above `<target prompt>`.
2. Host-agent synthesis (`backend: "agent"`): follow [mod-ofp-spec.md](./references/mod-ofp-spec.md) to write 3 plain declarative sentences strictly from the general domain topic.

## Step 3: Deliver Output

- If `--primer-only`: output `<context_primer>...</context_primer>` and stop.
- Otherwise:
  1. Unless `--quiet` was passed, show the compiled primer in a collapsed `<details>` block:
     ```markdown
     <details>
     <summary><code>prompt-primer</code> domain context</summary>

     ```xml
     <context_primer>
     ...
     </context_primer>
     ```

     </details>
     ```
  2. Answer `<target prompt>` directly without mentioning the primer inside the answer.
