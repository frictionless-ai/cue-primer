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

## 4-Way Evaluation Results (`Archive-35`, Multi-Turn Drift & 384-D Neural MLP Proximity)

Evaluated across **4 conditions**: `cue-primer ON (SPEAR)`, `Persona + cue-primer` (combined), `Expert Persona (Role)`, and `Baseline OFF (Raw)` — scored by **140 deterministic ground-truth checks** ([ground_truth35.py](evals/ground_truth35.py)), **384-D neural embedding proximity** (`BAAI/bge-small-en-v1.5` in [mlp_proximity.py](evals/mlp_proximity.py) over non-circular Ground-Truth + Consensus + Subspace targets), and a **blind randomized 4-way Sonnet judge**.

### 4-Way `Archive-35` (v0.5 `SPEAR-Fork`, 35 prompts · 140 GT checks · 420 neural targets)

| Condition | Rigor (/5) | Actionability | Scope | Ground Truth (140) | 384-D Neural Prox (420 targets) | `HIT` (≥80%) | `COLD` (<58%) | Blind 4-Way Wins |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`Persona + cue-primer`** | **`3.23`** | `3.00` | `2.77` | `131/140` (`93.6%`) | **`87.5%`** | **`297/420` (`70.7%`)** | **`24` (`5.7%`)** | `7` (`20.0%`) |
| **`cue-primer ON`** | `3.06` | `2.80` | `2.86` | `129/140` (`92.1%`) | `86.5%` | `282/420` (`67.1%`) | `31` (`7.4%`) | `5` (`14.3%`) |
| **`Expert Persona`** | `3.03` | **`3.34`** | `3.40` | **`134/140` (`95.7%`)** | `86.9%` | `290/420` (`69.0%`) | `27` (`6.4%`) | `11` (`31.4%`) |
| **`Baseline OFF`** | `3.09` | `3.29` | **`3.54`** | `132/140` (`94.3%`) | `86.8%` | `294/420` (`70.0%`) | `31` (`7.4%`) | **`12` (`34.3%`)** |

*(In the v0.4a `SPEAR` run on the same 35 prompts, `Persona + cue-primer` ranked `#1` in blind 4-way judging with `13/35` wins (`37.1%`), `3.23` rigor, `311/420` (`74.1%`) neural `HIT`s, `93.8%` independent `GT+CON` proximity, and `20/420` (`4.8%`) cold misses vs `Expert Persona`'s `294/420` `HIT`s and `100` soft near-misses.)*

### 4-Way Multi-Turn Context Drift (4 × 4-Turn Dialogues · 48 Neural Targets)

| Condition | Turn-1–4 Retention | Novel Tech Terms | 384-D Neural Prox | Independent `GT+CON` Prox | `COLD` Misses (<58%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`Persona + cue-primer`** | **`20/20` (`100.0%`)** | **`61.5`** | **`88.9%`** | **`93.1%`** | **`2/48` (`4.2%`)** |
| **`Expert Persona`** | `19/20` (`95.0%`) | `51.8` | `87.0%` | `90.4%` | `6/48` (`12.5%`) |
| **`Baseline OFF`** | `20/20` (`100.0%`) | `44.2` | `85.3%` | `87.9%` | `7/48` (`14.6%`) |
| **`cue-primer ON`** | `19/20` (`95.0%`) | `49.0` | `83.9%` | `85.9%` | `8/48` (`16.7%`) |

### Key Empirical Takeaway (Prefix-to-Prompt Attention Ratio)
- **`Persona + cue-primer` consistently ranks `#1` on domain rigor (`3.23`), 384-D target proximity (`87.5–88.9%`), and lowest cold-miss rate (`4.2–5.7%`)**, cutting multi-turn cold misses `3×` vs `Expert Persona`.
- **Remaining tradeoff**: On already-detailed 150-word prompts, a ~450-token `<operational_primer>` is `2–4×` larger than the user's request and pulls `scope_fidelity` down (`2.77–2.86` vs `3.54` Baseline). Future v0.6 work targets `<95`-token laser cue compression and specification-density gating.

Full verbatim reports & legacy 3-way multi-seed data: [ARCHIVE35_REPORT.md](evals/results/ARCHIVE35_REPORT.md), [ARCHIVE35_TRANSCRIPTS.md](evals/results/ARCHIVE35_TRANSCRIPTS.md), [MULTISEED_REPORT.md](evals/results/MULTISEED_REPORT.md).

### Interactive 4-Column Viewer, Live Playground & 384-D MLP Activator Map

```bash
python3 evals/server.py --bind 127.0.0.1 --port 8765
# Open http://localhost:8765/viewer.html
```

Compare all 4 conditions side-by-side across `Archive-35`, `Multi-Turn Context-Drift`, `Custom-Instructed /cue-primer`, and legacy datasets, inspect the **3-pane Interactive MLP Activator Map** (Subspace Polar Radar, `Targets × 4 Conditions` thermal proximity heatmap with click-to-highlight exact words, and 2D SVD Subspace Scope), or run any prompt live via **`+ Live 4-Way Test`** (`POST /api/prime`, `/api/compare4way`, `/api/mlp_map`).

## License

MIT — see [LICENSE](LICENSE).
