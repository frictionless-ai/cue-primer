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

Dynamically compiles a 4-axis `<operational_primer mode="default" archetype="diagnostics_systems" tier="deep">` covering:
1. **`Practitioner Methodology`** — Causal diagnostic sequence, resource/protocol math, and GUI/CLI/container surface alignment.
2. **`Domain MLP Primitives`** — 15–22 grounded low-level technical triggers across orthogonal subspaces.
3. **`Diagnostic Invariants & Subtle Traps`** — 4–5 contrastive technical laws & failure traps where naive LLM answers fail.
4. **`Prompt Contract & Epistemic Gates`** — Explicit audit of every sub-question, required count, negative exclusion, and epistemic boundary.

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

## 3-Way Evaluation Results (`Archive-35` & Custom-Instructed `/cue-primer`)

Evaluated on **35 complex, genericized real-world prompts** mined from ChatGPT, Perplexity, and Grok history (`evals/archive35_prompts.json`, mean prompt length **149.7 words**), comparing three isolated conditions on `claude-haiku` (zero tools, zero workspace/memory leakage) judged by a **blind, randomized `claude-sonnet` evaluator**:

1. **`cue-primer ON` (`/cue-primer` Dynamic `MOD-OFP` Skill)**
2. **`Expert Persona`**: Prompt prefixed with *"You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist."*
3. **`Baseline OFF`**: Raw user prompt verbatim.

Full verbatim prompts, compiled `<operational_primer>` blocks, and untruncated responses for all `35 × 3 = 105` runs live in [evals/results/ARCHIVE35_REPORT.md](evals/results/ARCHIVE35_REPORT.md) and [evals/results/ARCHIVE35_TRANSCRIPTS.md](evals/results/ARCHIVE35_TRANSCRIPTS.md).

| Metric | `cue-primer ON` (`/cue-primer`) | `Expert Persona` | `Baseline OFF` |
| :--- | :---: | :---: | :---: |
| **Blind Sonnet Judge Wins (All 35)** | **19 (54.3%)** | 9 (25.7%) | 7 (20.0%) |
| **Blind Judge: Invariant Rigor (/5)** | **3.77** | 3.34 | 3.14 |
| **Blind Judge: Actionability (/5)** | **3.71** | 3.46 | 3.51 |
| Blind Judge: Scope Fidelity (/5) | 3.43 | 3.20 | **3.57** |
| **Mean Response Words (Ratio vs Baseline)** | **562.1 (0.98x)** | 658.3 (1.15x) | 577.9 (1.00x) |

### Key Takeaways

- **More than 2× `Expert Persona` wins (`19` vs `9`) and beats `Expert Persona` + `Baseline OFF` combined (`19` vs `16`)**: Dynamic 4-axis `MOD-OFP` priming fires concrete operational circuitry and enforces every user sub-question and exclusion rather than authoritative-sounding filler.
- **Higher rigor in *fewer* words (`0.98x` vs Baseline, `-15%` shorter than `Expert Persona`)**: `Expert Persona` bloated responses to `658.3` words (`1.15x`) while scoring lower on `invariant_rigor` (`3.34` vs `3.77`), `actionability` (`3.46` vs `3.71`), and `scope_fidelity` (`3.20` vs `3.43`).
- **Custom Primer Argument (`[primer: ...]` / `--how`)**: On the 6-prompt custom-instructed suite (`evals/run_custom_skill_eval.py` -> `evals/results/custom_skill_summary.json`), custom-instructed `/cue-primer` won **50.0% (`3/6`)** vs **`16.7%` (`1/6`)** for `Expert Persona` (`3×` wins) with **`3.83/5`** invariant rigor.

### Interactive 3-Way Side-by-Side Comparison Viewer

```bash
cd evals && python3 -m http.server 8765 --bind 127.0.0.1
# Open http://localhost:8765/viewer.html
```

Compare exact prompts sent (with highlighted `<operational_primer mode="default|custom">` vs `Expert Persona` prefix vs raw `Baseline OFF`) and exact responses side-by-side across `Archive-35`, `Custom-Instructed /cue-primer`, `Exhaustive-35`, and `Real-World-16`.

## License

MIT — see [LICENSE](LICENSE).
