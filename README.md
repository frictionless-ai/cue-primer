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

See [docs/quickstart-personas.md](docs/quickstart-personas.md) for copy-pasteable real Reddit video-game NPC & persona tutorial quickstarts (`r/aigamedev`, `r/SillyTavernAI`, `r/skyrimmods`, `r/ChatGPTPromptGenius`, `r/PromptEngineering`), [docs/architecture.md](docs/architecture.md) for the pipeline diagram, and the **live hosted GitHub Pages Comparison Studio: [https://frictionless-ai.github.io/cue-primer/](https://frictionless-ai.github.io/cue-primer/)**.

---

## Usage (`/cue-primer`)

### 1. Default Dynamic `SPEAR-Fork` Primer (`v0.5`)

```text
/cue-primer on cloudflare if i DO NOT HAVE ANY PAGE RULES, what else can be causing redirects to myservice.homelab.duckdns.org only when proxied?
```

Dynamically compiles a zero-redundancy **5-block `SPEAR-Fork` `<operational_primer>`** routed into 6 scenario-specific topologies (`debug_ops`, `compare_curate`, `codebase_patch`, `math_algo_proof`, `research_strategy`, `writing_editing`):

| Section | Purpose |
| :--- | :--- |
| `SPECIALIST_PROFILE` | Defines what the exact functional domain specialist IS and DOES in causal/evaluative order (activating specialist-register heads without empty "20-year world-class" resume theater) |
| `MLP_SUBSPACES` | 18–26 orthogonal low-level technical triggers grouped into `[Named Subspaces]` with character-3-gram orthogonality deduplication (zero dead-weight prompt paraphrasing) |
| `CONTRASTIVE_INVARIANTS` | Governing laws & decision forks paired with specific naive LLM mistakes to reject (anti-poisoning: keys & forks rather than brittle pre-committed micro-verdicts) |
| `EPISTEMIC_BOUNDARIES` | Unstated environment variables never to assume (`OS/distro`, hardware tier, versions) while isolating CLI `<env>` metadata |
| `SCOPE_CONTRACT` | Topology-proportional deliverable shape, explicit counts, negative exclusions, and verification invariants (only on `debug_ops`/`codebase_patch`, never bloating comparisons or prose) |

### 1b. Multi-Turn Drift-Resistant Sessions (`--session`) & Mid-Turn Checkpoints (`checkpoint`)

Counteracts multi-turn context wash-out (Section 3 of the Reddit thesis) by persisting a lossless `prior_turns` digest, standing exclusions, preserved setup facts, verified outcomes, failed hypotheses, and reconsiderations across turns:

```bash
cue-primer prime --session cf-debug "on cloudflare why does proxied DNS redirect to duckdns?"
cue-primer prime --session cf-debug --verified "SSL mode is Flexible" "Give me the final nginx + Cloudflare fix"
cue-primer checkpoint --session cf-debug --failed "disabling proxy is disallowed"
# Optional 4th combined mode (Expert Persona + SPEAR primer):
cue-primer prime --with-persona "Give me a single bash command to write /etc/nomad.d/nomad.hcl verbatim"
```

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

## 4-Way Evaluation Results (`v0.6` Reddit Persona-Meta + Deduplicated Tech & 384-D Neural MLP Proximity)

**Live Hosted Interactive Studio (GitHub Pages — zero localhost server required): [https://frictionless-ai.github.io/cue-primer/](https://frictionless-ai.github.io/cue-primer/)**

Evaluated across **35 deduplicated prompts** (**23 published Reddit tutorial/guide/quickstart Persona & Video-Game NPC System Prompts** from `r/aigamedev`, `r/SillyTavernAI`, `r/skyrimmods`, `r/LocalLLaMA`, `r/LocalLLM`, `r/Solo_Roleplaying`, `r/ChatGPTPromptGenius`, `r/PromptEngineering`, and `r/ChatGPT` + **12 zero-overlap Technical benchmarks**) across **4 conditions**: `cue-primer ON`, `Persona + cue-primer`, `Persona Meta` (the published Reddit Persona System Prompt verbatim, or 20-year expert role prefix on tech), and `Baseline OFF`.

### 1. Real Reddit Persona-Meta & Video-Game NPC Cohort (`23` Cases · `92` GT Checks · `276` Neural Targets)

| Condition | Judge Composite (/5) | Rigor | Actionability | Scope | Ground Truth (`92`) | 384-D Neural Prox | Indep `GT+CON` Prox | Neural `HIT`s (`276`) | Blind 4-Way Wins |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`Persona + cue-primer`** | **`3.87` (#1)** | **`3.74`** | **`4.09` (#1)** | `3.78` | **`91/92` (`98.9%`)** | **`70.6%` (#1)** | **`87.2%` (#1)** | **`159/276` (`57.6%`)** | `6` (`26.1%`) |
| **`cue-primer ON` (`SPEAR-Persona`)** | `3.80` (#2) | **`3.74`** | `3.57` | **`4.09` (#1)** | `90/92` (`97.8%`) | `70.3%` (#2) | `87.1%` (#2) | `158/276` (`57.2%`) | `7` (`30.4%`) |
| **`Reddit Persona Meta` (Verbatim)** | `3.62` | `3.52` | `3.74` | `3.61` | `90/92` (`97.8%`) | `65.7%` | `81.9%` | `144/276` (`52.2%`) | `8` (`34.8%`) |
| **`Baseline OFF` (Bare Turn)** | `2.87` | `2.78` | `2.96` | `2.87` | `86/92` (`93.5%`) | `63.6%` | `79.0%` | `137/276` (`49.6%`) | `2` (`8.7%`) |

- **`SPEAR-Persona` Primed (`cue-primer ON` + `Persona + cue-primer`) won `13 / 23` (`56.5%`)** vs `8 / 23` (`34.8%`) for raw Reddit Persona System Prompts alone vs `2 / 23` (`8.7%`) for `Baseline OFF`.
- **Downstream MLP Activator Lift**: Even on strictly non-circular `Ground-Truth + Cross-Condition Consensus` targets (`Indep GT+CON`), decomposing the character semantically lifted neural target proximity **`+5.3` percentage points over the published Reddit Persona System Prompts (`87.2%` vs `81.9%`)**, hitting **`+15` more target activators** and eliminating **`20` cold misses**.

### 2. Combined 35-Case Benchmark (`23` Reddit Persona + `12` Deduplicated Technical · `140` GT Checks · `420` Neural Targets)

| Condition | Judge Composite (/5) | Rigor | Actionability | Scope | Ground Truth (`140`) | 384-D Neural Prox | Indep `GT+CON` Prox | Neural `HIT`s (`420`) | Blind Wins |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`Persona + cue-primer`** | **`3.58` (#1)** | **`3.51`** | **`3.71`** | `3.51` | `135/140` (`96.4%`) | `76.5%` | `89.4%` | `263/420` (`62.6%`) | `7` (`20.0%`) |
| **`cue-primer ON`** | `3.50` | `3.46` | `3.31` | **`3.74` (#1)** | `136/140` (`97.1%`) | **`76.6%` (#1)** | **`89.9%` (#1)** | **`264/420` (`62.9%`)** | `8` (`22.9%`) |
| **`Persona Meta`** | `3.52` | `3.49` | `3.63` | `3.46` | **`137/140` (`97.9%`)** | `73.1%` | `85.8%` | `246/420` (`58.6%`) | `12` (`34.3%`) |
| **`Baseline OFF`** | `3.12` | `3.03` | `3.17` | `3.17` | `132/140` (`94.3%`) | `72.0%` | `84.0%` | `238/420` (`56.7%`) | `8` (`22.9%`) |

### 3. 4-Way Multi-Turn Context Drift (`4 × 4-Turn` Dialogues · `48` Neural Targets)

| Condition | Turn-1–4 Retention | Novel Activators | 384-D Neural Prox | Independent `GT+CON` Prox | `COLD` Misses (<58%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`Persona + cue-primer`** | **`20/20` (`100.0%`)** | **`61.5`** | **`88.9%`** | **`93.1%`** | **`2/48` (`4.2%`)** |
| **`Expert Persona`** | `19/20` (`95.0%`) | `51.8` | `87.0%` | `90.4%` | `6/48` (`12.5%`) |
| **`Baseline OFF`** | `20/20` (`100.0%`) | `44.2` | `85.3%` | `87.9%` | `7/48` (`14.6%`) |
| **`cue-primer ON`** | `19/20` (`95.0%`) | `49.0` | `83.9%` | `85.9%` | `8/48` (`16.7%`) |

Full verbatim reports: [ARCHIVE35_REPORT.md](evals/results/ARCHIVE35_REPORT.md), [ARCHIVE35_TRANSCRIPTS.md](evals/results/ARCHIVE35_TRANSCRIPTS.md), [MULTISEED_REPORT.md](evals/results/MULTISEED_REPORT.md), and [docs/quickstart-personas.md](docs/quickstart-personas.md).

### Hosted GitHub Pages Comparison Studio (WCAG 2.2 AA Accessible & Fully Resizable)

Open **[https://frictionless-ai.github.io/cue-primer/](https://frictionless-ai.github.io/cue-primer/)** directly in any browser (no local server needed):
- **Draggable & Keyboard-Resizable Splitters ("Spacers")**: Resize the prompt sidebar, MLP Activator Studio height, the 3 internal MLP sub-panes, and individual condition column widths (`Arrow` keys or pointer drag; double-click to reset).
- **Expanders & Focus Reader**: Collapsible `<details>` disclosures for Case Overview, MLP Studio, Ground-Truth Checks, and Exact Prompts Sent, plus `⤢` full-screen focus modals, column show/hide toggles, `Sync Scroll`, `A−/A+` font scaling, and WCAG 2.2 AA verified `Dark`/`Light` themes.

## License

MIT — see [LICENSE](LICENSE).
