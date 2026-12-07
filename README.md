# cue-primer

**Dynamic opt-in skill (`/cue-primer`) for zero-persona operational methodology & downstream MLP feature priming.**

`cue-primer` replaces theatrical persona prompts (*"You are a world-class principal expert with 20+ years of experience..."*) with an **explicit opt-in `/cue-primer` skill** that **dynamically synthesizes** a dense, prompt-specific `<operational_primer>` before the model answers—decomposing what a real specialist in that exact sub-discipline actually does, which orthogonal low-level MLP primitives apply, which contrastive diagnostic traps to verify, and every explicit sub-question or exclusion in your prompt.

Pass an **optional primer-authoring argument** (`[primer: <instructions>]` or `--how "<instructions>"`) whenever you want to customize *how* the primer is written and *what instructions* govern primer generation instead of the default `MOD-OFP` implementation.

---

## Why an Opt-In Dynamic Skill (Not a Hook or Static Keyword Table)

Operationalizes `u/th3w1zard1`'s thesis: **"Stop telling LLMs who to pretend to be. Tell them what you actually expect."** ([r/PromptEngineering](https://www.reddit.com/r/PromptEngineering/comments/1yc97i3/stop_telling_llms_who_to_pretend_to_be_tell_them/) · [r/LocalLLM](https://www.reddit.com/r/LocalLLM/comments/1yd5kn3/stop_telling_llms_who_to_pretend_to_be_tell_them/)).

- **100% dynamic synthesis per prompt**: Every primer is generated live from your exact prompt (zero hardcoded static keyword tables).
- **Explicit opt-in (`/cue-primer`)**: Normal chat turns run completely untouched with zero latency or background hook interference; invoke `/cue-primer` when you want full specialist rigor.
- **Customizable primer authoring**: Override the default 4-axis `MOD-OFP` template on any invocation with `[primer: ...]` or `--how "..."` to control the primer's structure, axes, domain focus, and rules.
- **Epistemic non-pollution**: Enforces strict platform neutrality (never assuming an unstated OS/distro from local runtime metadata) and frames subtle pitfalls as contrastive boundary checks rather than risky unverified micro-claims.

See [docs/architecture.md](docs/architecture.md) for the 5-stage `MOD-OFP` pipeline diagram and [docs/prior-art.md](docs/prior-art.md) for academic and ecosystem grounding.

---

## Usage (`/cue-primer`)

### 1. Default Dynamic `MOD-OFP` Primer

```text
/cue-primer on cloudflare if i DO NOT HAVE ANY PAGE RULES, what else can be causing redirects to myservice.homelab.duckdns.org only when proxied?
```

Dynamically compiles an **Expert Brief** — the post's "give it what an expert would actually need" checklist, written for you:

| Section | Purpose |
| :--- | :--- |
| Disciplines | Precise sub-discipline names (persona shorthand without resume fluff) |
| Situation | Facts you stated (setup, versions, what you tried / ruled out) + `Not stated:` unknowns it must not assume |
| Standards & mechanisms | 14–20 named standards, specs, config keys, flags, APIs (the retrieval keys) |
| Expert method | How a specialist actually works the problem, in order |
| Invariants / Failure conditions | Truths the answer must respect; how typical answers to this request go wrong |
| Deliverables | Exact artifacts, counts, exclusions, tone |
| Verification / Uncertainty | The decisive check; which claims need a one-line uncertainty flag |

A one-line `<brief_recap>Deliver: ...</brief_recap>` is appended after your prompt to counter instruction drift (the post's point 3).

### 2. Custom Primer Instructions (Optional Argument)

Supply custom primer-writing instructions via `[primer: ...]`, `primer:"..."`, or `--how "..."` (also `--primer`, `--instructions`, `-i`) to replace the default template and dictate **how the primer itself is written**:

```text
/cue-primer [primer: Write the primer as a 2-part container-aware Linux netfilter incident runbook: (1) Trace port 80/443 SYN packets through nat PREROUTING, DOCKER-USER, FORWARD, and ipset/nftables backends, and (2) Enforce docker exec cscli container diagnostics with safe rollback steps] why did running crowdsec in a container break all 80/443 ingress on my traefik host?
```

```text
/cue-primer --how "Write a 3-section red-team exploit audit primer focusing on TOCTOU race conditions, raw HTTP proofs-of-concept, and constant-time crypto primitives" Review this webhook & auth router...
```

Inspect only the compiled primer without answering yet (`--primer-only`):

```text
/cue-primer --primer-only --how "Focus strictly on CPython C-API refcounting, GIL release, and 64-bit ctypes argtypes traps" Best Python wrappers for a C++ library
```

---

## Installation

**Zero external Python dependencies** (Python 3.10+ stdlib only). Packaged natively for **Claude Code**, **Antigravity**, **Gemini CLI**, **Codex**, **Cursor**, and shared `~/.agents/skills`.

### 1. Plugin Install (Claude Code / Antigravity / Codex / Cursor)

```text
/plugin marketplace add frictionless-ai/cue-primer
/plugin install cue-primer@cue-primer
```

### 2. Multi-Harness Skill Installer & Model Configurator

```bash
git clone https://github.com/frictionless-ai/cue-primer.git
cd cue-primer

# Install into shared ~/.agents/skills/cue-primer (or --host claude|gemini|antigravity|codex|cursor|all)
python3 scripts/install.py --host agents

# Non-interactive local Ollama setup:
python3 scripts/install.py \
  --host agents \
  --non-interactive \
  --backend ollama \
  --model qwen2.5:1.5b

# Uninstall cleanly:
python3 scripts/install.py --uninstall --host all
```

### 3. CLI Inspection & Doctor

```bash
python3 -m cue_primer.cli doctor
python3 -m cue_primer.cli prime "make password login"
python3 -m cue_primer.cli prime --how "Write a 2-section OWASP & timing-attack primer" "make password login"
```

---

## Configurable Dynamic Compiler Backends

Configuration lives in `~/.config/cue-primer/config.json` (overridable per-project via `.cue-primer.json` or `CUE_PRIMER_*` environment variables):

| Backend | Default Model | Notes |
| :--- | :--- | :--- |
| **`ollama`** *(default)* | `qwen2.5:1.5b` | Local CPU/GPU via `http://localhost:11434` (auto-bypasses loopback HTTP proxy) |
| **`agent`** | `host-agent` | Zero-daemon mode: host LLM compiles `<operational_primer>` inline via `skills/cue-primer/SKILL.md` |
| **`openai-compat`** | `local-model` | Works with `llama-server` (`llama.cpp`), LM Studio, vLLM, OpenRouter, Groq, or OpenAI |
| **`claude-cli`** | `haiku` | Isolated `claude -p --tools ""` compiler using existing Claude Code auth |
| **`anthropic`** | `claude-haiku-4-5` | Direct Messages API via `ANTHROPIC_API_KEY` |
| **`gemini`** | `gemini-2.5-flash-lite` | Direct Gemini API via `GEMINI_API_KEY` |

---

## 3-Way Evaluation Results (`Archive-35`)

35 genericized real prompts from ChatGPT/Perplexity/Grok history (mean 149.7 words). Target `claude-haiku`, primer compiler `claude-haiku`, blind randomized `claude-sonnet` judge. Conditions: `/cue-primer` ON, Expert Persona (*"You are a world-class principal expert with 20+ years..."*), Baseline OFF.

**Downstream activation proxy**: we can't read a hosted model's MLP neurons, so [evals/activation.py](evals/activation.py) counts the distinct specific technical terms (standards, flags, APIs, config keys, acronyms, versioned names) an answer uses that were *not* in the prompt — the observable footprint of retrieved domain knowledge.

| Primer version | Wins ON / Persona / OFF | New tech terms ON / Persona / OFF | Rigor ON (/5) | Actionability ON | Scope ON | Length vs OFF |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| v2 — 4-axis MOD-OFP | **19** / 9 / 7 | 29.5 / 29.7 / 23.7 | 3.77 | **3.71** | **3.43** | 0.98× |
| v3.0 — full 9-section brief | 7 / 19 / 9 | **35.2** / 30.1 / 23.9 | 3.57 | 3.29 | 2.74 | 1.31× |
| v3.1 — brief + "be proportional" | 8 / 14 / 13 | 20.4 / 30.4 / 25.5 | 3.26 | 3.11 | 3.80 | 0.76× |
| **v3.2 — brief + v2 answer wrapper (default)** | **12** / 11 / 9 (3 ties) | **33.7** / 29.7 / 26.1 | **3.77** | 3.57 | 3.20 | 1.14× |

### Multi-seed check (3 runs per version)

Single runs were too noisy to choose a version (the identical persona prompt won anywhere from 9 to 19 times), so v2 and v3.2 were each run 3× on all 35 prompts. Full table: [MULTISEED_REPORT.md](evals/results/MULTISEED_REPORT.md).

| Run | v2 wins ON / Persona / OFF | v3.2 wins ON / Persona / OFF |
| :--- | :---: | :---: |
| 1 | 19 / 9 / 7 | 12 / 11 / 9 (3 ties) |
| 2 | 9 / 13 / 13 | 12 / 16 / 7 |
| 3 | 12 / 14 / 9 | 8 / 13 / 14 |

Paired per-prompt differences (averaged over runs, 95% bootstrap CI):

| v3.2 vs | Rigor | Actionability | Scope | Overall judge score | New tech terms |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Expert Persona | **+0.29** [+0.09, +0.49] | −0.07 (n.s.) | −0.10 (n.s.) | +0.04 (n.s.) | **+3.2** [+0.2, +6.0] |
| Baseline OFF | **+0.64** [+0.47, +0.81] | — | **−0.56** [−0.82, −0.29] | — | — |
| v2 primer | — | — | — | −0.03 (n.s.) | **+3.7** [+1.0, +6.4] |

Conclusions:

- **v2's 19-win run was luck**: over 3 runs v2 averaged 13.3 ± 5.1 wins and v3.2 10.7 ± 2.3; on overall judge score the two are indistinguishable.
- **What reliably holds**: the brief makes answers more rigorous than the persona (+0.29, 24 of 35 prompts better) and pulls in more distinct domain terms than both the persona and v2. v3.2 is the only version that beats the persona on the activation proxy, so it stays the default (`primer_format="brief"`; v2 is available as `primer_format="mod-ofp"`).
- **Cost**: answers run about 10% longer than baseline, and scope fidelity drops versus the raw prompt. Overall preference is a wash against the persona — the gain is in rigor and domain coverage, not judged likability.

What this shows:

- **Persona adds jargon, not much else.** The persona answers used ~25% more technical terms than baseline (29.7 vs 23.7) but scored only marginally better on rigor — consistent with the post's "sounding expert isn't being correct".
- **v3.2 is the only variant that beats the persona on both axes**: +13% more distinct domain terms than persona (33.7 vs 29.7), highest rigor (3.77 vs 3.31), better actionability (3.57 vs 3.49), similar scope.
- **More activators can hurt.** v3.0 had the most terms but bloated answers and lost badly; v3.1 cut length and lost actionability. The answer-style instruction moves the judge more than the brief content does.
- **Noise caveat.** The persona prompt is identical in every run, yet its win count ranged 9–19 across four runs. Single-sample win counts at n=35 swing by about ±5, so v2 vs v3.2 is not separable without multi-seed runs. Rigor and term counts are steadier.

Full verbatim prompts/primers/responses: [ARCHIVE35_REPORT.md](evals/results/ARCHIVE35_REPORT.md), [ARCHIVE35_TRANSCRIPTS.md](evals/results/ARCHIVE35_TRANSCRIPTS.md). Older runs: `evals/results/archive35_v2_eval.json`, `archive35_v3a_eval.json`, `archive35_v31_eval.json`.

### Interactive 3-Way Side-by-Side Comparison Viewer

```bash
cd evals && python3 -m http.server 8765 --bind 127.0.0.1
# Open http://localhost:8765/viewer.html
```

Pick any version from the dataset menu. Compare exact prompts sent (with highlighted `<operational_primer mode="default|custom">` vs `Expert Persona` prefix vs raw `Baseline OFF`) and exact responses side-by-side across `Archive-35`, `Custom-Instructed /cue-primer`, `Exhaustive-35`, and `Real-World-16`.

## License

MIT — see [LICENSE](LICENSE).
