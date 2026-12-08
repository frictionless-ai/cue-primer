# Architecture

The whole point of `prompt-primer` v2 is to add useful domain context without peeking at your prompt and pre-solving it, and without turning the prompt into a wall of shouty rules.

## Two-stage blind pipeline

Earlier versions tried to read the whole user prompt and generate a detailed spec in one pass. That failed for two obvious reasons: it leaked prompt-specific details back into the primer (basically cheating on benchmarks), and it tended to spit out bloated imperative instructions (`ZERO TODOs`, `100%`, invented numbers).

v2 splits the work into two isolated LLM calls (`prompt_primer/prompt_template.py`, `prompt_primer/engine.py`):

1. **Stage 1: Domain descriptor (`extract_domain_raw`)**
   - Any fenced code blocks in the user prompt are replaced with `[<lang> code snippet]` before Stage 1 ever sees them.
   - Stage 1 outputs only two lines: `ROLE:` (a clean job title like `frontend engineer`) and `DOMAIN:` (a short plain-English topic phrase).
   - `prompt_primer/sanitizer.py` turns that into a standard industry role line: `You are {a/an} {role} specializing in {domain}.`

2. **Stage 2: Blind domain primer (`generate_blind_primer_raw`)**
   - Stage 2 never receives the user's prompt. It only gets `domain`, `role`, `tier`, and optional custom instructions.
   - It writes 3 declarative sentences (`STANDARDS`, `PITFALLS`, `VERIFICATION`) in roughly 45 to 70 words.
   - Because it is blind to the user's specific request, it can only describe real domain practice and common failure modes, never prompt-specific answers.

3. **Sanitizer & wrapper (`prompt_primer/sanitizer.py`, `prompt_primer/engine.py`)**
   - Strips em dashes, markdown noise, and imperative filler.
   - Wraps the result in `<context_primer>...</context_primer>`.
   - If `--with-role` (or `--with-persona`) is passed, prepends `role_prefix` right before the primer block.

## Caching

Both stages are cached separately in a bounded local JSON cache (`prompt_primer/cache.py`, max 512 entries):

- Stage 1 cache key version: `2.2.0-dom`
- Stage 2 cache key version: `2.2.0-primer`

Because Stage 2 is keyed on `(domain, role, tier)`, different prompts in the same domain reuse the same cached domain primer automatically.

## Multi-turn session notes

Long debugging threads degrade because models drift away from constraints you gave 4 turns earlier. `prompt_primer/session.py` tracks a lightweight state summary across turns:

- Standing constraints (things you told the model not to do)
- Setup facts (versions, hostnames, configs you already confirmed)
- Verified so far (checks you already ran)
- Needs reconsideration (corrections when earlier assumptions turned out wrong)

Each note item is cleaned at word boundaries with balanced quotes/backticks/parens and injected as `Session notes (turn N):` inside `<context_primer>`.

## Supported backends

`prompt_primer/backends.py` supports:

- `claude-cli` (default, runs `claude -p --model claude-haiku-5-5`)
- `ollama`
- `openai-compat`
- `anthropic`
- `gemini`
