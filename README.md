# prompt-primer

**Dynamic Prompt Engineering & Context Priming CLI / Agent Skill (`/prompt-primer` v0.9) — Knowledge-Graph Link-Hopped Domain Specifications, Adversarial Cross-Clause Invariants & Downstream MLP Feature Priming for Claude Code, Cursor, Codex, Gemini & Ollama.**

`prompt-primer` replaces theatrical persona prompts (*"You are a world-class principal expert with 20+ years of experience..."*) with an **explicit opt-in `/prompt-primer` skill and `prompt-primer` CLI** that dynamically compiles a prompt-specific `<operational_primer>` ahead of LLM execution—combining **2-hop Wikipedia/WordNet hyperlink spreading activation (`networkx` Personalized PageRank)**, **empirical corpus information theory (`wordfreq` Zipf self-information, zero hardcoded stopword/umbrella wordlists)**, and **adversarial cross-clause invariant synthesis** without rewriting your prompt.

**Live Hosted Interactive Comparison Studio (GitHub Pages — with live sandboxed HTML5 App, Playable Game & Vector SVG previews): [https://frictionless-ai.github.io/prompt-primer/](https://frictionless-ai.github.io/prompt-primer/)**

---

## Why `prompt-primer`? (v1.0 Research-Backed Universal Context Priming)

Operationalizes `u/th3w1zard1`'s thesis (*"Stop telling LLMs who to pretend to be. Tell them what you actually expect."*) alongside **2024–2026 arXiv & Hugging Face consensus** ([docs/prior-art.md](docs/prior-art.md)):

1. **Universal Self-Discover Reasoning Modules & Adaptive Density (`prompt_primer/reasoning_modules.py`)**:
   - Dynamically **SELECTS & ADAPTS** 3–4 of 18 domain-agnostic atomic reasoning modules (*Self-Discover*, NeurIPS 2024, `arXiv:2402.03620`) across **all domains** (software, systems, clinical triage, legal/SaaS contracts, formal math, strategy, and character/game simulations).
   - Calibrates priming regime (`micro` / `standard` / `deep`) by task entropy and clause-interaction complexity (*Revisiting LLMs as Context Engineers*, 2026; *Implicit MLP In-Context Weight Updates*, 2025/2026) so surgical asks stay crisp and complex tasks get full depth.
2. **Step-Back First Principles + Chain-of-Verification Bookends (`prompt_primer/prompt_template.py` & `prompt_primer/engine.py`)**:
   - Extracts invariant governing laws (`FIRST_PRINCIPLES`, *Step-Back Prompting*, ICLR 2024, `arXiv:2310.06117`) and falsifiable pre-flight yes/no checks (`VERIFICATION_PROBES`, *CoVe*, ACL 2024, `arXiv:2309.11495`), mirrored in a post-prompt `<verification_anchor>` to defeat *Lost in the Middle* / *Context Rot* attention decay.
3. **Zero Hardcoded Wordlists via Dynamic 2-Hop Knowledge-Graph Link-Hopping (`prompt_primer/semantic_graph.py`)**:
   - Uses **`wordfreq`** (`zipf_frequency`) to compute continuous Shannon self-information from multi-billion-word corpora—eliminating static `_STOPWORDS` and `BROAD_UMBRELLA_TERMS` lists completely.
   - Traverses **2 hops of inline lead-paragraph `[[Hyperlinks]]` and definitional sentences** across Wikipedia (cached locally in `~/.cache/prompt-primer/semantic_kg_v2.sqlite`) plus offline Open English WordNet (`wn` `oewn:2024`) noun synsets, ranked via **`networkx` Personalized PageRank (`nx.pagerank`)**.
4. **Multi-Topology & Adversarial Cross-Clause Invariant Synthesis (`prompt_primer/classifier.py` & `prompt_primer/precision.py`)**:
   - Routes seamlessly across **`monumental_artifact`** (500–1,250+ line Web Apps, Playable HTML5 Games & Vector SVGs), **`agentic_multitool_mission`** (25–60+ tool-call multi-file repos), **`cognitive_stance`**, **`persona_character`** (`SPEAR-Persona`), clinical/legal/scientific analysis, and surgical technical tasks.

See [docs/architecture.md](docs/architecture.md), [docs/quickstart-personas.md](docs/quickstart-personas.md), and [docs/prior-art.md](docs/prior-art.md).

---

## 4-Way Monumental Implementations & 30–60+ Tool-Call Agentic Benchmark (`v0.9`)

Evaluated across **12 comprehensive implementation & multi-tool software engineering challenges** executed 4 ways exclusively through **`claude` CLI (`haiku` and `sonnet`)** with automated runtime verification (`node --check` JS syntax, `py_compile`, strict XML `<svg>` parsing, hidden 7-bug security/pagination/concurrency probes, 150-episode state-machine fuzzers, and live ephemeral-port HTTP round-trips) + **384-D `BAAI/bge-small-en-v1.5` neural MLP proximity** + **randomized blind Sonnet 4-way judging**:

- **Track A — 8 Single-Shot Monumental Web Apps, Playable Reddit-Persona HTML5 Games & Standalone Vector SVGs** (`360–1,256` lines of runnable self-contained HTML5/Canvas/WebAudio/SVG per artifact).
- **Track B — 4 Deep Multi-Tool Agentic Workspace Missions** (`26–60` real `Bash`/`Read`/`Write`/`Edit`/`Glob`/`Grep` tool calls per run across 10–15 file repositories).

### Aggregate 4-Way Scoreboard (`12 / 12 = 100.0%` Primed Wins: `6` `prompt-primer ON` + `6` `Persona + prompt-primer`)

| Condition | Blind 4-Way Wins | Judge Composite (`/5`) | Rigor | Actionability | Scope Fidelity | Automated Runtime GT (`48`) | Mean Artifact Lines | Mean Multi-Tool Calls | Novel Activators | 384-D Neural Prox (`COLD` Misses) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`prompt-primer ON`** | **`6` (`50.0%`)** | **`4.53` (#1)** | **`4.33`** | **`4.67`** | **`4.58`** | **`48/48` (`100.0%`)** | **`744.2`** | **`38.5`** (up to `60`) | **`639.7`** | **`74.6%`** (**`21.5%` lowest COLD**) |
| **`Persona + prompt-primer`** | **`6` (`50.0%`)** | **`4.30` (#2)** | `4.25` | `4.08` | **`4.58`** | `47/48` (`97.9%`) | `660.1` | `32.2` (up to `38`) | `564.8` | `73.1%` (`24.3%`) |
| **`Baseline OFF`** | `0` (`0.0%`) | `4.03` | `3.67` | `4.00` | `4.42` | `48/48` (`100.0%`) | `622.6` | `33.5` | `519.7` | `74.3%` (`24.3%`) |
| **`Persona Meta` (`OFF + Role`)** | `0` (`0.0%`) | `3.83` | `3.67` | `3.75` | `4.08` | `45/48` (`93.8%`) | `584.8` | `20.5` | `504.3` | `73.9%` (`23.6%`) |

### Per-Case Breakdown (`evals/results/monumental_eval.json`)

| Case ID | Mode & Target Model | Deliverable Built | Scale (`ON` / `P+P`) | Blind Sonnet Winner |
| :--- | :---: | :--- | :---: | :---: |
| `APP01_webaudio_chiptune_daw` | Single-Shot (`haiku`) | 16-step polyphonic WebAudio synth DAW + FFT canvas + 44-byte RIFF `.wav` export | `878` / `901` lines | **`Persona + prompt-primer`** |
| `SVG01_clockwork_transit_metropolis` | Single-Shot (`haiku`) | `1600x1000` vector `<svg>` Clockwork Canal & 4-line Metro architectural blueprint | `364` / `361` lines | **`Persona + prompt-primer`** |
| `GAME01_echo7_firewatch_radar_console` | Single-Shot (`haiku`) | Reddit `Echo-7` VHF Firewatch contour-map + WebAudio static survival HTML5 game | **`1,256`** / `1,024` lines | **`prompt-primer ON`** |
| `GAME02_silas_caravan_barter_rpg` | Single-Shot (`haiku`) | Reddit `Silas` Dwarf Merchant inline-SVG metallurgy + affective JSON barter RPG | **`1,083`** / `748` lines | **`prompt-primer ON`** |
| `APP02_netfilter_tls_packet_workbench` | Single-Shot (`sonnet`) | Linux Netfilter (`DOCKER-USER`) + Cloudflare SSL/SNI animated packet simulator | `658` / `846` lines | **`prompt-primer ON`** |
| `SVG02_alchemical_astrolabe_codex` | Single-Shot (`sonnet`) | Reddit `Sylvi` rotatable multi-ring `<svg>` astrolabe & reflux meniscus studio | `700` / `748` lines | **`Persona + prompt-primer`** |
| `APP03_reaction_diffusion_generative_atelier` | Single-Shot (`haiku`) | 60fps `Float32Array` Gray-Scott PDE morphogenesis canvas + `.png` art exporter | **`984`** / `667` lines | **`prompt-primer ON`** |
| `GAME03_ashworth_noir_interrogation` | Single-Shot (`sonnet`) | Reddit `Arthur Pendelton` 1947 SVG manor + 11:15 contradiction noir deduction game | `654` / `551` lines | **`Persona + prompt-primer`** |
| `TOOL01_sqlite_jobqueue_observability_platform` | Multi-Tool (`haiku`) | Multi-file SQLite-WAL DAG job queue, DLQ worker, SVG exporter, SPA & live HTTP E2E | **`46`** / **`38`** tool calls | **`prompt-primer ON`** |
| `TOOL02_broken_incident_platform_forensic_repair` | Multi-Tool (`sonnet`) | Forensic audit & repair of 7 bugs across 10-file SQLite/Auth/SVG/CLI incident repo | `22` / **`34`** tool calls | **`Persona + prompt-primer`** |
| `TOOL03_skyrim_tavern_rpg_engine_and_fuzzer` | Multi-Tool (`haiku`) | Multi-file Tavern RPG NPC engine, SQLite save server, `<svg>` map & 150-run fuzzer | **`60`** / `28` tool calls | **`prompt-primer ON`** |
| `TOOL04_docs_compiler_bm25_and_svg_diagrams` | Multi-Tool (`sonnet`) | Multi-file Markdown static-site compiler, BM25 search, DSL-to-SVG diagrams & HTTP test | `26` / **`29`** tool calls | **`Persona + prompt-primer`** |

---

## Installation & Quickstart

```bash
git clone https://github.com/frictionless-ai/prompt-primer.git
cd prompt-primer
pip install -e .
python3 -c "import wn; wn.download('oewn:2024')"

# Install /prompt-primer skill into ~/.agents/skills/prompt-primer (or --host claude|gemini|antigravity|codex|cursor|all)
python3 scripts/install.py --host all
```

```bash
# Compile a knowledge-graph link-hopped SPEAR v0.9 primer via CLI:
prompt-primer prime --backend claude-cli --model sonnet "Build a single-file HTML5 WebAudio synth DAW..."

# Multi-turn drift-resistant session + mid-turn checkpoint:
prompt-primer prime --session app-build "Scaffold a multi-file SQLite WAL job queue..."
prompt-primer checkpoint --session app-build --verified "storage.py WAL lease passes"
```

## License

MIT — see [LICENSE](LICENSE).
