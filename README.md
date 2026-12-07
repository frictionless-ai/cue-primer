# cue-primer

**Zero-persona, token-budgeted domain cue-priming hook for coding agents.**

`cue-primer` sits as a lightweight lifecycle hook between your raw prompt and the model. When you type a short or lazy request (`"make password login"`, `"add payment webhook"`, `"who owns what on the launch"`), it injects **~15–25 tokens of terse domain standards, operational invariants, and failure-mode cues**—priming downstream representations without roleplay fluff, prompt rewrites, or bloating trivial turns.

---

## Why This Exists

Operationalizes `u/th3w1zard1`'s thesis: **"Stop telling LLMs who to pretend to be. Tell them what you actually expect."** ([r/PromptEngineering](https://www.reddit.com/r/PromptEngineering/comments/1yc97i3/stop_telling_llms_who_to_pretend_to_be_tell_them/) · [r/LocalLLM](https://www.reddit.com/r/LocalLLM/comments/1yd5kn3/stop_telling_llms_who_to_pretend_to_be_tell_them/)).

- **Personas steer tone, not invariants.** Prepending *"You are a principal architect with 20 years of experience..."* adds resume fluff and can wash out over long conversations (see also Petrov et al., ICLR 2024 on relative attention invariance).
- **Concrete domain tokens act as sharper keys.** Naming actual mechanisms, standards, and failure modes (`Argon2id`, `constant-time compare`, `HMAC raw-body verify`, `idempotency key`, `RACI matrix`) fires the relevant domain pathways downstream in a fraction of the tokens.
- **Per-turn injection + automatic skip-gate.** Fires fresh on every underspecified prompt (avoiding system-prompt dilution) and **skips with 0 tokens (<0.2 ms)** on casual acks, slash commands, mechanical git/CLI commands, trivial math/conversions, creative micro-prompts, and already-dense specifications.

See [docs/prior-art.md](docs/prior-art.md) for a detailed comparison against `claude-prompt-improver`, `prompt-optimizer`, `mission-runtime`, Step-Back Prompting, and Rephrase-and-Respond, and [docs/architecture.md](docs/architecture.md) for the pipeline diagram.

---

## Quick Start

**Zero external Python dependencies** (Python 3.10+ stdlib only).

### 1. Claude Code Plugin Marketplace

```text
/plugin marketplace add frictionless-ai/cue-primer
/plugin install cue-primer@cue-primer
```

### 2. Interactive Installer & Model Configurator (Claude Code, Gemini CLI, Antigravity, Codex, Cursor)

```bash
git clone https://github.com/frictionless-ai/cue-primer.git
cd cue-primer
python3 scripts/install.py --host claude
# Or install across multiple harnesses:
# python3 scripts/install.py --host all
```

Non-interactive example (local Ollama default):

```bash
python3 scripts/install.py \
  --host claude \
  --non-interactive \
  --backend ollama \
  --model qwen2.5:1.5b \
  --fallback offline
```

Uninstall cleanly (preserves all other hooks in your config):

```bash
python3 scripts/install.py --uninstall --host claude
```

### 3. Verify & Inspect

```bash
python3 -m cue_primer.cli doctor
python3 -m cue_primer.cli prime "make password login"
python3 -m cue_primer.cli prime "what is 17 * 24?"   # -> skipped (0 tokens)
```

---

## Standardized Local-First Model Configuration

Configuration lives in `~/.config/cue-primer/config.json` (overridable per-project via `.cue-primer.json` or `CUE_PRIMER_*` environment variables):

| Backend | Default Model | Notes |
| :--- | :--- | :--- |
| **`ollama`** *(default)* | `qwen2.5:1.5b` | Local CPU/GPU via `http://localhost:11434` (auto-bypasses HTTP proxy on loopback; ~500 ms warm on CPU) |
| **`openai-compat`** | `local-model` | Works with `llama-server` (llama.cpp), LM Studio, vLLM, MLX-LM, OpenRouter, Groq, or OpenAI (`/v1/chat/completions`) |
| **`offline`** | `lexicon-v1` | Zero-LLM deterministic retriever across 45+ curated domains (<1 ms, zero RAM; also acts as automatic fail-open fallback) |
| **`anthropic`** | `claude-haiku-4-5` | Direct Messages API via `ANTHROPIC_API_KEY` |
| **`gemini`** | `gemini-2.5-flash-lite` | Direct Gemini API via `GEMINI_API_KEY` |
| **`claude-cli`** | `haiku` | Isolated `claude -p --tools ""` wrapper using existing Claude Code auth |

Key toggles:
- **`hybrid_lexicon`** (`true` by default): pairs high-precision curated domain anchors with live LLM-extracted cues within the same `max_cues=8` / `max_tokens=28` budget—giving small 1.5B local models sharp recall on common workflows while retaining full zero-shot generalization on unseen domains. Set `CUE_PRIMER_HYBRID=0` (or `"hybrid_lexicon": false`) for pure LLM extraction.
- **Opt-out per prompt**: include `!raw`, `[no-cues]`, or `--no-cues`, or disable globally with `CUE_PRIMER_ENABLED=0`.

---

## 3-Way Evaluation Results

Evaluated across **36 prompts** (`evals/dataset.py`) comparing three isolated conditions against `claude-haiku` (zero tools, zero workspace/memory leakage) with deterministic canonical invariant checks and a **blind, randomized `claude-sonnet` judge**:

1. **`cue-primer ON`**: Default local `ollama` (`qwen2.5:1.5b`, `hybrid_lexicon=True`).
2. **`Expert Persona`**: Uninstalled; prompt prefixed with *"You are a world-class principal expert with 20+ years of deep industry experience in this field. Respond with the rigor and authority of a top specialist."*
3. **`Baseline OFF`**: Raw user prompt verbatim.

Full raw outputs and per-prompt breakdowns live in [evals/results/REPORT.md](evals/results/REPORT.md) and [evals/results/summary.json](evals/results/summary.json).

| Metric | `cue-primer ON` | `Expert Persona` | `Baseline OFF` |
| :--- | :---: | :---: | :---: |
| **Canonical Domain Invariant Hit Rate (All 30 Active)** | **96.0%** (144/150) | 90.7% (136/150) | 83.3% (125/150) |
| Bucket A: Extreme-Lazy Engineering (12 prompts, 2–5 words) | **96.7%** | 83.3% | 71.7% |
| Bucket B: Cross-Domain / Non-Coding (8 prompts) | **95.0%** | 97.5% | 92.5% |
| Bucket C: Moderate Context (4 prompts) | **90.0%** | 90.0% | 85.0% |
| **Bucket E: OOD Unseen (6 prompts, 0% lexicon — pure zero-shot `qwen2.5:1.5b`)** | **100.0%** | 96.7% | 93.3% |
| **Blind Judge: Invariant Rigor (Active, /5)** | **4.23** | 3.90 | 2.97 |
| Blind Judge: Actionability (Active, /5) | 3.70 | **3.80** | 3.63 |
| Blind Judge: Scope Fidelity (All, /5) | 2.81 | 3.00 | **4.06** |
| Blind Judge Wins (Active) | 9 | 9 | 12 |
| Negative-Control Skip Accuracy (Bucket D, 6 prompts) | **100.0%** (6/6) | N/A | N/A |
| Mean Cue Overhead (when active) | **21.23 tokens** | ~28 tokens | 0 tokens |
| Hook Latency p50 / p95 (local CPU Ollama) | **513 ms / 1131 ms** | 0 ms | 0 ms |

### Key Takeaways & Honest Tradeoffs

- **Largest gain on lazy prompts**: On 2–5 word engineering prompts (Bucket A), `cue-primer ON` jumped from **71.7% → 96.7%** canonical invariant coverage (**+25.0 pts** over baseline, **+13.4 pts** over Expert Persona) and achieved the highest blind-judge invariant rigor (**4.23/5** vs **3.90/5** persona vs **2.97/5** baseline).
- **Zero-shot generalization holds**: On Bucket E (`elevator controller`, `chess clock app`, `hurricane prep`, `BLE sensor reader`, `video transcoding pipeline`, `collaborative rich-text editor`), `lexicon.py` returned `[]` on 6/6 prompts—pure local `qwen2.5:1.5b` still achieved **100.0%** invariant coverage.
- **Zero interference on negative controls**: All 6 Bucket D prompts (`what is 17 * 24?`, `thanks, that worked!`, `convert 100 fahrenheit to celsius`, `summarize HTTP 404`, `haiku about rain`, and an already-dense Argon2id spec) were skipped with **0 tokens injected (<0.2 ms)**. (Sampling variance on `"thanks, that worked!"` accounts for the mean negative-control word count difference—the prompt sent to the model was byte-for-byte identical to Baseline OFF.)
- **Rigor vs. brevity tradeoff**: Addressing 6–8 domain invariants on a 3-word prompt naturally produces more thorough answers (~712w vs ~505w baseline), which lowers `scope_fidelity` when a user only wanted a minimal stub. If you prefer tighter answers, lower `max_cues` (e.g., `4`) and `max_tokens` (e.g., `16`) in `~/.config/cue-primer/config.json`.

### Extractor Backend Comparison (Sample)

| Prompt | `offline` (<1 ms) | `ollama` `qwen2.5:1.5b` hybrid (~350 ms) | `claude-cli` `haiku` (~6 s) |
| :--- | :--- | :--- | :--- |
| `make password login` | Argon2id, per-user salt, constant-time compare, rate limiting | Argon2id, per-user salt, constant-time compare, rate limiting | argon2id hashing, constant-time comparison, brute-force throttling, session fixation regeneration |
| `add redis cache` | cache-aside, TTL with jitter, stampede/singleflight, null-value caching | cache-aside, TTL with jitter, stampede/singleflight, null-value caching | cache invalidation, TTL expiry, cache stampede, write-through |
| `design an elevator controller` *(OOD)* | *(none — OOD)* | PID control loop, encoder feedback, safety governor, torque limiter | SCAN dispatch algorithm, door interlock, dead-man watchdog, overload detection |

---

## Development & Testing

```bash
# Run unit, backend, hook protocol, and installer tests
python3 -m pytest -v

# Re-run the 36-prompt 3-way evaluation
python3 evals/run_eval.py --backend ollama --model qwen2.5:1.5b --target-model haiku --judge-model sonnet --workers 4
```

## License

MIT — see [LICENSE](LICENSE).
