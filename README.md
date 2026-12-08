# prompt-primer

Stop telling LLMs who to pretend to be. Tell them what domain context and standards actually matter.

Interactive comparison viewer: https://frictionless-ai.github.io/prompt-primer/

## TLDR

A lot of people still open prompts with standard role framing like `"You are a senior backend engineer specializing in..."`. It works fine as a baseline, and on single-shot troubleshooting it actually does pretty well. The catch is that a one-line role only nudges tone and surface vocabulary. When your prompt is underspecified, has a flawed premise, or drags across 5+ turns of back-and-forth debugging, a role line doesn't tell the model which failure modes to watch for or keep track of the constraints you already established.

`prompt-primer` is a small CLI and skill that generates a short, blind domain context block (`<context_primer>`) before your prompt runs. Instead of pre-solving your task or stuffing the prompt with shouty rules, it runs two separate stages:

1. **Stage 1 (domain extraction):** Strips code blocks and extracts only a clean role and a short domain phrase (for example, `asynchronous search request race conditions and stale response handling`).
2. **Stage 2 (blind primer):** Receives *only* that domain phrase and role, never your actual prompt. It writes 3 plain-English declarative sentences covering standard practice, common pitfalls, and what a working result looks like (~45 to 70 words).

In multi-turn sessions, it also appends compact `Session notes` tracking standing constraints, verified facts, and corrections so the model stops forgetting what you already ruled out 4 turns ago.

## Honest benchmark results (16 cases, 4 conditions)

I ran a 16-case, 4-way benchmark on live Claude (`claude-haiku-5-5` for primer generation, `claude-sonnet-5-5` for responses and blind A/B/C/D judging) across 4 cohorts: underspecified dev tasks, real ops debugging, flawed-premise traps, and 6-turn context drift threads.

To keep this fair, the role baseline uses standard industry role framing (`You are a <role> specializing in <domain>.`), not a cartoon persona strawman.

| Condition | Blind Judge Wins | Mean Composite (/5) | Rigor | Actionability | Scope | Objective Checks | Mean Words |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Context Primer** | **6 / 16** | **3.75** | **3.75** | **3.69** | **3.81** | 67/74 (90.5%) | 648.1 |
| **Industry Role** | 5 / 16 | 3.50 | 3.69 | 3.50 | 3.31 | **72/74 (97.3%)** | 643.1 |
| **Role + Primer** | 4 / 16 | 3.40 | 3.44 | 3.31 | 3.44 | 69/74 (93.2%) | 682.2 |
| **Raw Prompt** | 1 / 16 | 3.40 | 3.38 | 3.31 | 3.50 | 70/74 (94.6%) | 556.7 |

### Where each approach actually won

| Cohort | Context Primer | Role + Primer | Industry Role | Raw Prompt |
| :--- | :---: | :---: | :---: | :---: |
| `underspecified_dev` (4 cases) | 0 wins (3.92) | **3 wins (4.00)** | 0 wins (3.25) | 1 win (3.67) |
| `real_ops_debugging` (4 cases) | 1 win (3.50) | 1 win (3.33) | **2 wins (3.67)** | 0 wins (2.92) |
| `flawed_premise_traps` (4 cases) | **2 wins (4.08)** | 0 wins (3.67) | **2 wins (3.83)** | 0 wins (3.75) |
| `multiturn_context_drift` (4 cases) | **3 wins (3.50)** | 0 wins (2.58) | 1 win (3.25) | 0 wins (3.25) |

Here is the real takeaway from those numbers:

- **Primer-assisted runs (`Context Primer` + `Role + Primer`) won 10 of 16 cases**, compared to 5 for `Industry Role` and 1 for `Raw Prompt`.
- **On multi-turn context drift, `Context Primer` won 3 of 4 cases.** Carrying compact session notes forward keeps the model from re-suggesting things you already ruled out.
- **On underspecified dev prompts, `Role + Primer` won 3 of 4 cases** and hit a 4.00 mean composite, while `Industry Role` alone won 0 (3.25).
- **On single-shot ops debugging, `Industry Role` held its own and won 2 of 4 cases** with 100% objective check hits. If you already wrote a tight, specific ops prompt with logs and exact symptoms, a plain role line is often all you need.
- **Scope discipline is where the primer separates itself:** `Context Primer` scored 3.81 on scope vs 3.31 for `Industry Role`. It stays tighter on what you actually asked instead of padding answers with tangential advice.

Full per-case breakdown and judge notes are in [evals/results/PRACTICAL_REPORT.md](evals/results/PRACTICAL_REPORT.md).

## Real example: Industry Role vs Context Primer

For an underspecified React search race-condition prompt (`P04_react_search_race`):

**Industry Role baseline:**
```text
You are a frontend engineer specializing in asynchronous search request race conditions and stale response handling.
```

**Context Primer output (blind to the user's code and prompt):**
```xml
<context_primer>
Context: asynchronous search request race conditions and stale response handling.
Standard practice covers cancelling superseded requests with AbortController, tagging each request with a monotonically increasing sequence number or query key, and checking that tag before committing state. Common pitfalls include letting slower earlier responses overwrite newer results, failing to abort or ignore in-flight requests on unmount or input change, and treating aborted requests as errors that surface stale UI states. A sound solution renders only results matching the latest active query, and fetches superseded by newer input are cancelled without leaking listeners or state updates.
</context_primer>
```

Notice what isn't in there: no `"100%"`, no `"ZERO TODOs"`, no shouty rules, no invented requirements, and no leaking of the user's actual code. Just domain standards, common traps, and what a working fix looks like.

## Usage

### CLI

```bash
# Generate a blind context primer using local claude CLI (default)
python3 -m prompt_primer "My React search box shows old results when typing fast"

# Combine standard industry role framing with the context primer
python3 -m prompt_primer --with-role "Build a login and password reset endpoint in FastAPI"

# JSON output (includes role_prefix, domain, tier, token count, and injected_text)
python3 -m prompt_primer --json "Debug nginx 301 redirect loop behind Cloudflare"

# Override backend (claude-cli, ollama, openai-compat, anthropic, gemini)
python3 -m prompt_primer --backend ollama --model qwen2.5:7b "Fix Postgres checkout deadlocks"
```

### Install as an agent skill

```bash
python3 scripts/install.py --host all --skip-configure
```

### Run the local comparison viewer

```bash
python3 evals/server.py --port 8765
# Open http://127.0.0.1:8765/viewer.html
```

## Docs

- [docs/architecture.md](docs/architecture.md) - How the two-stage blind pipeline, sanitizer, cache, and multi-turn session tracker work.
- [docs/prior-art.md](docs/prior-art.md) - Why standard role prompting hits a ceiling and what the research actually says.
- [docs/quickstart-personas.md](docs/quickstart-personas.md) - When to use a plain role, when to use `<context_primer>`, and when to combine them.
- [evals/results/PRACTICAL_REPORT.md](evals/results/PRACTICAL_REPORT.md) - Full 16-case benchmark table and blind judge notes.
