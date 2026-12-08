"""Monumental Single-Shot Implementations & 30+ Tool-Call Multi-File Agentic Benchmark Suite (v0.9).

Replaces short 1-2 paragraph Q&A prompts with 12 comprehensive, zero-redundancy engineering,
visual-synthesis, and Reddit Persona-Meta game/simulation builds executed 4-ways through `claude` CLI
(`haiku` and `sonnet`):

- Track A (8 cases, `mode="single_shot"`): Complete self-contained 400-1,000+ line interactive HTML5
  Web Apps, playable Reddit-Persona Canvas/WebAudio Games, and poster-grade Procedural `<svg>` Visuals.
- Track B (4 cases, `mode="multitool"`, 25-55+ real tool calls per run): Full 10+ file software
  repositories built or forensically repaired in isolated sandboxes via `claude -p --tools
  "Bash,Read,Write,Edit,Glob,Grep"`, complete with live ephemeral-port HTTP servers, SQLite WAL
  persistence, procedural SVG exporters, CLI tools, and automated E2E/fuzzer verification scripts.

Every case uses a symmetric 2x2 factorial contract (`T` vs `P + T`):
  - `baseline_off`        : `T`
  - `expert_persona`      : `P + T`
  - `cue_primer_on`       : `Primer(T) + T + <execution_anchor>`
  - `persona_plus_primer` : `P + Primer(P + T) + T + <execution_anchor>`
"""

from __future__ import annotations

from pathlib import Path

MONUMENTAL_CASES: list[dict] = [
    # =========================================================================
    # TRACK A: HUGE SINGLE-SHOT WEB APPS, PERSONA GAMES & PROCEDURAL SVG IMAGES
    # =========================================================================
    {
        "id": "APP01_webaudio_chiptune_daw",
        "title": "Single-File HTML5 WebAudio Chiptune & Subtractive Synth DAW Studio",
        "cohort": "monumental_app",
        "mode": "single_shot",
        "artifact_kind": "html_app",
        "target_model": "haiku",
        "source_platform": "Technical Web App (Haiku)",
        "task_prompt": (
            "Build a complete, self-contained single-file HTML5 browser Chiptune & Subtractive Synthesizer DAW Studio "
            "(output ONLY the complete runnable `<!DOCTYPE html>...</html>` document with embedded CSS and JavaScript, "
            "zero external CDN imports, and zero TODOs or placeholder stubs).\n\n"
            "Required functional subsystems:\n"
            "1. **16-Step Polyphonic Piano-Roll Sequencer**: Clickable 16-step x 12-note chromatic grid (C4-B4) with BPM "
            "slider (60-200 BPM), Play/Stop transport, active step playhead highlight, Clear button, and 4 one-click "
            "musical pattern presets.\n"
            "2. **WebAudio Synthesis Engine**: Selectable oscillator waveform (`square`, `sawtooth`, `triangle`, `sine`), "
            "`BiquadFilterNode` lowpass cutoff + resonance controls, full ADSR amplitude envelope sliders (Attack, Decay, "
            "Sustain, Release), master volume, and proper `AudioContext.resume()` unlock on first user interaction.\n"
            "3. **Live Dual Visualizer Canvas**: Real-time `AnalyserNode` time-domain waveform oscilloscope AND frequency "
            "bar spectrum rendered smoothly on a HiDPI (`devicePixelRatio`) `<canvas>`.\n"
            "4. **Live QWERTY Keyboard & Binary `.wav` Export**: Playable computer keyboard keys (`A`-`K`) with visual key "
            "highlights, plus an **Export Loop (.wav)** button that renders the active 16-step pattern offline into a valid "
            "44-byte RIFF/WAVE 16-bit PCM `Blob` and triggers a real `.wav` download."
        ),
    },
    {
        "id": "SVG01_clockwork_transit_metropolis",
        "title": "Procedural Isometric Clockwork Metropolis & Metro Blueprint (Standalone Vector SVG)",
        "cohort": "monumental_visual",
        "mode": "single_shot",
        "artifact_kind": "svg_image",
        "target_model": "haiku",
        "source_platform": "Procedural Vector Graphics (Haiku)",
        "task_prompt": (
            "Create a rich, poster-grade standalone vector architectural blueprint and cartographic transit diagram of "
            "**New Veridian: The Clockwork Canal & Subterranean Transit Metropolis** as a single self-contained SVG image.\n\n"
            "Output ONLY raw, strict XML-valid `<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 1600 1000\" ...>...</svg>` "
            "markup (no markdown prose outside the SVG).\n\n"
            "Required visual & geometric layers:\n"
            "1. **`<defs>` Engineering Styling**: Blueprint drafting grid `<pattern>`, radial/linear atmospheric glow gradients, "
            "drop-shadow or glow filters, and reusable `<symbol>` / `<g>` components for brass gear-towers, airship moorings, "
            "and interchange station nodes.\n"
            "2. **Topography, Canals & 5 Distinct Districts**: Winding Bezier Grand Canal with bridges/locks, concentric brass "
            "foundry rings, botanical glasshouse dome district, harbor drydocks, and observatory citadel.\n"
            "3. **4 Color-Coded Metro & Pneumatic Lines**: Smooth cubic/quadratic `<path>` curves connecting at least 14 named "
            "stations with crisp interchange rings and non-overlapping pill callout labels.\n"
            "4. **Cartographic Apparatus**: Detailed compass rose (`N/E/S/W` + degree ticks), cross-section elevation profile "
            "inset chart along the bottom, line-legend table, scale bar, and engraved architectural title block."
        ),
    },
    {
        "id": "GAME01_echo7_firewatch_radar_console",
        "title": "Echo-7 VHF Firewatch Blackout Dead-Reckoning HTML5 Game (Reddit Persona)",
        "cohort": "persona_monumental",
        "mode": "single_shot",
        "artifact_kind": "html_app",
        "target_model": "haiku",
        "source_platform": "r/SillyTavernAI",
        "reddit_url": "https://www.reddit.com/r/SillyTavernAI/comments/1pftmb3/yet_another_prompting_tutorial_that_nobody_asked/",
        "persona_prefix": (
            "[Survival-Horror VHF Radio NPC Engine — Echo-7 / June]\n"
            "You embody June ('Echo-7'), isolated Forestry Firewatch dispatcher in Tower 4 guiding lost hikers solely via "
            "crackling 2-watt analog VHF radio during an anomalous Cascade Range geomagnetic blackout. You are four miles "
            "upslope behind storm glass—you NEVER rely on working compass bearings (compasses spin uselessly), speak in "
            "clipped radio discipline with `[STATIC/SQUELCH]` cues ending transmissions with `Over.`, and build tense, "
            "atmospheric landmark dead-reckoning experiences.\n\n"
        ),
        "task_prompt": (
            "Build a complete, playable single-file HTML5 Survival-Horror VHF Firewatch Radio & Topographic Dead-Reckoning "
            "Game (`<!DOCTYPE html>...</html>`, zero external dependencies, zero TODOs/stubs) starring Tower 4 dispatcher "
            "**June ('Echo-7')** guiding a lost hiker out of Elk Creek Basin during a geomagnetic storm.\n\n"
            "Required playable mechanics & diegetic systems:\n"
            "1. **Topographic Contour Map & Spinning Compass Canvas**: Interactive HTML5 `<canvas>` rendering elevation "
            "contour lines, Elk Creek drainage, Basalt Scree ridge, Old Logging Trestle, twisted trail-marker junctions, "
            "storm rain/static overlay, and an erratic geomagnetic compass widget whose needle spins wildly (proving "
            "compass headings fail and forcing terrain-landmark navigation).\n"
            "2. **WebAudio VHF Radio Static & Squelch Synth**: Procedural WebAudio white-noise bandpass static burst, "
            "PTT (Push-To-Talk) squelch click, and eerie anomalous carrier hum toggleable in the console.\n"
            "3. **2-Watt Battery, Barometer & Hiker Panic State Machine**: Turn-by-turn resource gauges (`Battery %`, "
            "`Hiker Panic`, `Storm Proximity`) + multi-node branching route state from Elk Creek Junction to Tower 4.\n"
            "4. **Diegetic Radio Transcript & Choice Console**: Authentic clipped transmissions from Echo-7 with `[STATIC]` "
            "tags ending cleanly in `Over.`, 3 landmark-based tactical guidance choices per turn (warning against trusting "
            "spun wooden trail signs or compass bearings), plus playable Rescue Victory and Signal-Lost Game Over states "
            "with instant Restart."
        ),
    },
    {
        "id": "GAME02_silas_caravan_barter_rpg",
        "title": "Silas Dwarf Caravan Appraisal & Affective JSON Barter RPG (Reddit Persona)",
        "cohort": "persona_monumental",
        "mode": "single_shot",
        "artifact_kind": "html_app",
        "target_model": "haiku",
        "source_platform": "r/aigamedev",
        "reddit_url": "https://www.reddit.com/r/aigamedev/comments/1ws4px9/conversational_npc_merchants_where_would_they/",
        "persona_prefix": (
            "[RPG Merchant Affective & Barter Persona — Silas Ironvein]\n"
            "You are Silas, a grumpy, sharp-eyed dwarf caravan quartermaster who judges travelers by steel knowledge and "
            "fair coin. Insults or absurd lowballs tank your valence (< 0), spike arousal, trigger `'angry'` or `'suspicious'` "
            "moods, and provoke punitive upcharges above base value, whereas sharp metallurgical appraisal earns grudging respect.\n\n"
        ),
        "task_prompt": (
            "Build a complete, playable single-file HTML5 RPG Dwarf Caravan Appraisal & Affective Barter Game "
            "(`<!DOCTYPE html>...</html>`, zero external dependencies, zero TODOs/stubs) featuring merchant **Silas**.\n\n"
            "Required game subsystems:\n"
            "1. **6+ Catalog Items with Procedural Inline `<svg>` Weapon/Relic Art & Hidden Metallurgy**: Selectable wares "
            "(including `steel_dagger` at 75g base price, dwarven war-pick, rune lantern, quenched mail, etc.) each rendered "
            "with custom inline `<svg>` artwork and an **Inspect Metallurgy** loupe action revealing hidden forge flaws or "
            "masterwork stamps.\n"
            "2. **Live Affective Emotion Vector Engine & Visual Gauge**: Dynamic `mood` (`neutral`|`happy`|`angry`|`suspicious`|`greedy`), "
            "`valence` (`-1.0`..`1.0`), `arousal` (`0.0`..`1.0`), and `trust` state plotted on a live visual meter/canvas.\n"
            "3. **Interactive Haggling & Live JSON Engine Inspector**: Gold offer slider/input + 3 dialogue tactics per offer "
            "(Respectful Appraisal, Fair Counter, Insult/Lowball). Lowballing or insulting wares drops valence `< 0` and "
            "triggers an upcharge counter-offer above base price! Display both Silas's gruff in-character dialogue bubble "
            "AND a live formatted JSON telemetry inspector matching `{dialogue, emotion: {mood, valence, arousal}, "
            "barter_offer: {status, item_id_offered, gold_requested, reasoning}}`.\n"
            "4. **Player Gold Pouch, Caravan Inventory Conservation & Trade Ledger**: Starting gold budget, bought-items "
            "satchel, profit/reputation score, and New Expedition reset."
        ),
    },
    {
        "id": "APP02_netfilter_tls_packet_workbench",
        "title": "Interactive Linux Netfilter (`DOCKER-USER`), Cloudflare TLS & SNI Packet Simulator",
        "cohort": "monumental_app",
        "mode": "single_shot",
        "artifact_kind": "html_app",
        "target_model": "sonnet",
        "source_platform": "Technical Systems Simulator (Sonnet)",
        "task_prompt": (
            "Build a complete, self-contained single-file HTML5 Interactive Packet-Flow, Linux Netfilter & Cloudflare "
            "Reverse-Proxy TLS/SNI Diagnostic Workbench (`<!DOCTYPE html>...</html>`, zero external dependencies, zero TODOs).\n\n"
            "Required interactive engineering subsystems:\n"
            "1. **Animated End-to-End Packet Pipeline Canvas**: Visual HTML5 `<canvas>` pipeline tracing a packet from "
            "`Client Browser` -> `Cloudflare Edge (DNS Grey/Orange Cloud + SSL Mode: Off / Flexible / Full / Full Strict)` -> "
            "`Host Netfilter (nat PREROUTING -> DOCKER-USER -> FORWARD vs INPUT/UFW)` -> `Reverse Proxy (SNI Vhost Match vs "
            "default_server fallback)` -> `Container Port Binding (0.0.0.0 vs 127.0.0.1)`.\n"
            "2. **Editable Live Configuration Controls**: Toggle Orange/Grey cloud, Cloudflare SSL mode, `DOCKER-USER` drop "
            "rules, UFW `INPUT` rules, container bind address (`0.0.0.0:5432` vs `127.0.0.1:5432`), and nginx `server_name` "
            "vs `default_server` redirect behavior—recomputing exact packet fate (`200 OK`, `ERR_TOO_MANY_REDIRECTS`, "
            "`Unexpected default_server 301 Redirect`, `UFW Bypassed Exposure`, or `Blocked at DOCKER-USER`) immediately.\n"
            "3. **4 One-Click Classic Production Incident Scenarios**: (a) Docker bypassing UFW `INPUT` via `nat PREROUTING`, "
            "(b) Cloudflare `Flexible` SSL -> Origin HTTP->HTTPS infinite redirect loop, (c) Missing SNI vhost falling through "
            "to legacy DuckDNS `default_server`, (d) Stale firewall-bouncer `FORWARD` drop lockout.\n"
            "4. **Live Hop-by-Hop Trace & Copyable Fix/Verification Generator**: Exact hop table plus generated `iptables` / "
            "`nginx` / `curl -sI --resolve` verification commands tailored to the active state."
        ),
    },
    {
        "id": "SVG02_alchemical_astrolabe_codex",
        "title": "Sylvi's Illuminated Alchemical Astrolabe & Reflux Tincture SVG Studio (Reddit Persona)",
        "cohort": "persona_monumental",
        "mode": "single_shot",
        "artifact_kind": "html_app",
        "target_model": "sonnet",
        "source_platform": "r/aigamedev",
        "reddit_url": "https://www.reddit.com/r/rust/comments/1nucnqe/neural_matrix_to_give_emotion_to_npcs/",
        "persona_prefix": (
            "[Affective-Matrix Guild Alchemist Engine — Sylvi of the Alembic Guild]\n"
            "You are Sylvi, Senior Artificer-Alchemist operating under affective vector `[Envy: 0.85 | Curiosity: 0.78 | "
            "Trust: 0.12]`: clinically proud, guarding your red-vitriol reflux ratio behind sharp apparatus critique while "
            "probing how your rival prevented silver precipitate crystallization.\n\n"
        ),
        "task_prompt": (
            "Build a complete, self-contained single-file HTML5 + Interactive Procedural `<svg>` **Alembic Guild Astrolabe "
            "& Lunar-Tincture Reflux Bench** (`<!DOCTYPE html>...</html>`, zero external dependencies, zero TODOs/stubs) "
            "starring rival artificer-alchemist **Sylvi**.\n\n"
            "Required visual & interactive subsystems:\n"
            "1. **High-Detail Rotatable Multi-Ring SVG Astrolabe & Retort Apparatus (`viewBox` >= `900x620`)**: Intricate "
            "procedural SVG celestial/reagent rings with degree ticks, alchemical planetary glyphs, brass rete pointers, "
            "and a connected glass reflux retort + Liebig condenser showing live fluid meniscus clarity, bubble distillation, "
            "and silver-precipitate crystallization particles driven by temperature/mordant sliders.\n"
            "2. **Interactive Calcination & Reflux Controls**: Sliders/dials for Astrolabe Ring Angle, Furnace Heat, "
            "Mordant Ratio, and Reflux Duration that dynamically update tincture clarity, precipitate % readout, and SVG geometry.\n"
            "3. **Sylvi Affective-Matrix Parley Console**: Hidden/toggleable `[Envy | Intellectual_Curiosity | Trust]` vector "
            "state machine + interactive reagent-secret exchange dialogue where Sylvi critiques your meniscus clarity in "
            "authentic alchemical diction and only trades her antimony red-vitriol ratio if your tincture achieves zero "
            "precipitate AND trust crosses threshold without naive giveaways.\n"
            "4. **Downloadable `.svg` Codex Plate Export**: Button exporting the current live `<svg>` astrolabe & apparatus "
            "state as a standalone `.svg` vector file."
        ),
    },
    {
        "id": "APP03_reaction_diffusion_generative_atelier",
        "title": "Interactive Gray-Scott Reaction-Diffusion & Flow-Field Generative Image Studio",
        "cohort": "monumental_visual",
        "mode": "single_shot",
        "artifact_kind": "html_app",
        "target_model": "haiku",
        "source_platform": "Procedural Image Synthesis (Haiku)",
        "task_prompt": (
            "Build a complete, self-contained single-file HTML5 **Gray-Scott Reaction-Diffusion & Morphogenesis Generative "
            "Image Synthesis Atelier** (`<!DOCTYPE html>...</html>`, zero external dependencies, zero TODOs/stubs).\n\n"
            "Required image-synthesis & UI subsystems:\n"
            "1. **Real-Time 2D Gray-Scott PDE Solver**: Fast `Float32Array` double-buffered 2D grid simulating chemicals "
            "`U` and `V` ($\\nabla^2 U - UV^2 + F(1-U)$, $\\nabla^2 V + UV^2 - (F+k)V$) rendered to an HTML5 `<canvas>` via "
            "`ImageData` at 60fps.\n"
            "2. **5 Named Pattern Presets & Parameter Controls**: One-click presets (`Coral Growth`, `Mitosis Cells`, "
            "`Labyrinth Maze`, `Turing Spots`, ` Soliton Worms`) updating Feed rate `F`, Kill rate `k`, Diffusion `Du/Dv`, "
            "and Simulation Speed steps/frame.\n"
            "3. **5 Curated False-Color Scientific/Artistic Palettes & Interactive Chemical Brush**: Pointer drag-painting "
            "directly onto the canvas to seed/erase reagent `V` with adjustable brush radius, deterministic numeric Seed "
            "re-initialization, Play/Pause/Single-Step transport, and live iteration/entropy readout.\n"
            "4. **High-Res `.png` Artwork Export**: Button exporting the rendered canvas to a downloadable `.png` image."
        ),
    },
    {
        "id": "GAME03_ashworth_noir_interrogation",
        "title": "1947 Ashworth Manor Murder Interrogation & Contradiction Board Game (Reddit Persona)",
        "cohort": "persona_monumental",
        "mode": "single_shot",
        "artifact_kind": "html_app",
        "target_model": "sonnet",
        "source_platform": "r/aigamedev",
        "reddit_url": "https://www.reddit.com/r/aigamedev/comments/1c8pawz/some_lessons_about_prompting_from_making_a/",
        "persona_prefix": (
            "[1947 Detective Interrogation Suspect Engine — Arthur Pendelton]\n"
            "You simulate Arthur Pendelton, 15-year Estate Butler of Ashworth Manor under interrogation: guarded formality, "
            "zero compliance bias, subtle physical tells when cornered by contradictions, hiding his vintage Bordeaux theft "
            "and the 11:15 PM upstairs scuffle while genuinely NOT knowing who murdered Lord Ashworth.\n\n"
        ),
        "task_prompt": (
            "Build a complete, playable single-file HTML5 **1947 Ashworth Manor Noir Interrogation & Alibi Contradiction "
            "Deduction Game** (`<!DOCTYPE html>...</html>`, zero external dependencies, zero TODOs/stubs) centered on "
            "cross-examining Estate Butler **Arthur Pendelton**.\n\n"
            "Required detective game subsystems:\n"
            "1. **Interactive SVG Manor Cross-Section & Crime-Scene Map**: Clickable architectural `<svg>` cut-away showing "
            "Lord Ashworth's Study, Cellar Landing Stairs (where the smashed 11:15 PM brass pocket watch was recovered), "
            "and Subterranean Wine Cellar (pried Bordeaux crate & inventory ledger), unlocking inspectable evidence cards.\n"
            "2. **Timeline & Testimony Contradiction Matrix**: Visual 10:00 PM - Midnight timeline pairing Pendelton's "
            "sworn statements (e.g. `'The manor was dead silent all night while I cataloged bins'`) against physical evidence "
            "items the Detective can **Present** to expose contradictions.\n"
            "3. **Butler Composure, Evasion & Physical-Tell State Machine**: Dynamic `Composure`, `Suspicion`, and `Leverage` "
            "meters; Pendelton refuses to fold prematurely, exhibits subtle physical tells when confronted with the 11:15 PM "
            "pocket watch and cellar crowbar marks, admits the Bordeaux theft + hearing the 11:15 PM scuffle ONLY after "
            "contradictions are proven, and never falsely confesses to murder (nor knows the killer's identity).\n"
            "4. **Case Dossier & Final Indictment Verdict**: Deduction summary evaluation distinguishing Pendelton's "
            "embezzlement from the unsolved murder upstairs, with full replayability."
        ),
    },

    # =========================================================================
    # TRACK B: DEEP MULTI-TOOL AGENTIC MISSIONS (25-55+ REAL TOOL CALLS / RUN)
    # =========================================================================
    {
        "id": "TOOL01_sqlite_jobqueue_observability_platform",
        "title": "Multi-File SQLite-WAL Distributed Job Queue, Retry/DLQ Worker, SVG DAG & Dashboard (30+ Tool Calls)",
        "cohort": "multitool_technical",
        "mode": "multitool",
        "artifact_kind": "multifile_repo",
        "target_model": "haiku",
        "source_platform": "Multi-Tool Engineering Mission (Haiku)",
        "task_prompt": (
            "Work inside the current workspace directory using your file and Bash tools to architect, implement, test, "
            "and live-verify a complete, zero-external-dependency Python 3 + Vanilla JS **Persistent SQLite-WAL Job Queue, "
            "Retry/Dead-Letter Worker, CLI, SVG Pipeline Visualizer & Live Web Dashboard**.\n\n"
            "Build a clean multi-file repository (`>= 8` modular files under `jobforge/`, `static/`, `cli.py`, and `verify_e2e.py`):\n"
            "1. **`jobforge/storage.py`**: SQLite database in `WAL` mode with schema migration table, atomic job lease "
            "acquisition (`queued` -> `running` -> `succeeded` | `retry_scheduled` | `dead_letter`), job dependencies "
            "(`depends_on_id` DAG gating so child jobs wait until parent succeeds), exponential backoff calculation, and "
            "structured attempt history logs.\n"
            "2. **`jobforge/worker.py`**: Pluggable task registry (`transform_csv`, `compute_stats`, `flaky_webhook` simulated "
            "handler) with lease heartbeat, automatic retry up to `max_attempts`, DLQ promotion, and dead-letter replay.\n"
            "3. **`jobforge/svg_exporter.py`**: Pure-Python strict XML `<svg>` exporter generating `artifacts/dag_report.svg` "
            "showing job DAG nodes color-coded by status, dependency edges, and a per-queue throughput bar chart.\n"
            "4. **`jobforge/server.py` & `static/index.html` + `static/app.js` + `static/styles.css`**: `ThreadingHTTPServer` "
            "supporting `--port 0` (printing bound port cleanly), JSON REST endpoints (`GET /api/health`, `GET /api/jobs`, "
            "`POST /api/jobs`, `POST /api/jobs/<id>/replay`, `GET /api/metrics`, `GET /api/dag.svg`), and an accessible dark/light "
            "single-page dashboard with live filtering, job submission form, and embedded live SVG DAG.\n"
            "5. **`cli.py` & `verify_e2e.py`**: Full `argparse` CLI (`enqueue`, `run-once`, `stats`, `export-svg`) PLUS an "
            "automated `verify_e2e.py` script that you MUST execute via `Bash`—booting the HTTP server on an ephemeral port, "
            "testing parent->child DAG gating, retry->DLQ->replay transitions, invalid JSON `400` handling, XML-parsing "
            "`artifacts/dag_report.svg`, checking `node --check static/app.js` if `node` exists, shutting the server down "
            "cleanly, and printing `ALL_E2E_CHECKS_PASSED`."
        ),
    },
    {
        "id": "TOOL02_broken_incident_platform_forensic_repair",
        "title": "Forensic Audit & Multi-File Repair of Broken 10-File Incident & On-Call Platform (30+ Tool Calls)",
        "cohort": "multitool_technical",
        "mode": "multitool",
        "seed_fixture": "broken_incident_repo",
        "artifact_kind": "multifile_repo",
        "target_model": "sonnet",
        "source_platform": "Multi-Tool Forensic Repair (Sonnet)",
        "task_prompt": (
            "The current workspace contains an existing multi-file Python + SQLite + Web + SVG **Incident & On-Call "
            "Reservation Platform** (`opsboard/`) that is broken across multiple layers in production.\n\n"
            "Use `Glob`, `Grep`, `Read`, `Bash`, `Edit`, and `Write` systematically to inspect every file in the repo, "
            "run the existing test suite (`python3 -m unittest discover -s tests`), uncover ALL underlying bugs (including "
            "subtle security, concurrency/transaction, schedule-overlap boundary, pagination, cache-invalidation, CLI exit-code, "
            "and malformed `<svg>` timeline export bugs that existing shallow tests might not even cover yet!), patch every "
            "defect cleanly without breaking public function/HTTP signatures, expand `tests/test_platform.py` with thorough "
            "regression tests + live ephemeral-port HTTP integration checks, generate a verified `artifacts/timeline.svg` "
            "incident chart, and run the full test & verification suite via `Bash` until 100% green (`OK`) before summarizing "
            "every root cause fixed."
        ),
    },
    {
        "id": "TOOL03_skyrim_tavern_rpg_engine_and_fuzzer",
        "title": "Multi-File Diegetic Tavern RPG NPC Engine, Save Server, SVG Map & 150-Run Quest Fuzzer (Reddit Persona)",
        "cohort": "multitool_persona",
        "mode": "multitool",
        "artifact_kind": "multifile_repo",
        "target_model": "haiku",
        "source_platform": "r/skyrimmods + r/aigamedev",
        "reddit_url": "https://www.reddit.com/r/skyrimmods/comments/1j0djs7/realtime_conversations_with_skyrim_npcs_mantella/",
        "persona_prefix": (
            "[Diegetic RPG World & NPC Simulation Architect — Bannered Hearth Engine]\n"
            "You design grounded, consequence-driven medieval-Nordic tavern RPG worlds where every NPC guards faction secrets "
            "behind trust & state gates, notices drawn weapons or stolen goods immediately, speaks in terse rustic trade "
            "vernacular without modern clichés, and maintains strict economy & quest-graph invariants.\n\n"
        ),
        "task_prompt": (
            "Using your file and Bash tools inside the current workspace, design, build, seed, and fuzz-verify a complete "
            "multi-file **Diegetic Fantasy Tavern RPG Engine, SQLite Save Server, Procedural SVG Floorplan/Heraldry Generator, "
            "Playable Browser UI & 150-Run State-Machine Solvability Fuzzer** (`>= 8` files under `hearth_rpg/`, `web/`, "
            "`fuzz_verify.py`).\n\n"
            "Required modules & live verification:\n"
            "1. **`hearth_rpg/npcs.py` & `hearth_rpg/world.py`**: 4 distinct tavern NPCs (Innkeeper guarding a fugitive "
            "kitchen hand when `weapon_drawn=True`, Smuggler Broker, Blacksmith with silent-mine ore shortage, Hold Guard "
            "Captain) with stateful `trust`, `fear`, `faction_rep`, secret-disclosure gates (secrets NEVER leak below trust "
            "threshold or while threatening with drawn weapon), barter inventory conservation (zero negative-gold bugs), and "
            "concise 1-3 sentence rustic dialogue templates.\n"
            "2. **`hearth_rpg/persistence.py`**: SQLite save-slot manager recording world clock, player inventory/gold, NPC "
            "memory ledgers, and deterministic replay log.\n"
            "3. **`hearth_rpg/svg_map.py`**: Procedural strict-XML `<svg>` generator creating `artifacts/tavern_map.svg` "
            "(architectural hearth/booth/cellar floorplan with live NPC positions, threat cones, and faction crest).\n"
            "4. **`hearth_rpg/server.py` & `web/index.html` + `web/game.js`**: Ephemeral-port (`--port 0`) HTTP JSON server "
            "(`GET /api/state`, `POST /api/action`, `POST /api/save`, `POST /api/load`, `GET /api/map.svg`) + playable dark-parchment "
            "browser interface with weapon-sheathe toggle, NPC dialogue/barter controls, and live SVG tavern map.\n"
            "5. **`fuzz_verify.py`**: Automated verification & 150-episode randomized playthrough fuzzer that you MUST run via "
            "`Bash` to prove: (a) quest chain is solvable, (b) zero soft-locks or crashes across 150 random action sequences, "
            "(c) gold/item conservation holds, (d) secret gates never leak when `weapon_drawn=True`, (e) `artifacts/tavern_map.svg` "
            "is valid XML, and (f) live HTTP endpoints + save/load round-trip pass cleanly (`ALL_FUZZ_AND_HTTP_CHECKS_PASSED`)."
        ),
    },
    {
        "id": "TOOL04_docs_compiler_bm25_and_svg_diagrams",
        "title": "Multi-File Static Docs Compiler, BM25 Search Engine, ASCII-to-SVG Diagrammer & HTTP Verifier (30+ Tool Calls)",
        "cohort": "multitool_technical",
        "mode": "multitool",
        "artifact_kind": "multifile_repo",
        "target_model": "sonnet",
        "source_platform": "Multi-Tool Compiler & Web Build (Sonnet)",
        "task_prompt": (
            "Inside the current workspace directory, use your file and Bash tools to build, test, and verify a complete "
            "zero-dependency Python 3 + Vanilla JS **Technical Documentation Static-Site Compiler, BM25 Search Indexer, "
            "DSL-to-SVG Architecture Diagram Engine & Accessible WCAG AA Reader** (`docsmith/`, `content/`, `dist/`, "
            "`verify_site.py`).\n\n"
            "Required multi-file subsystems:\n"
            "1. **`docsmith/markdown_parser.py` & `docsmith/highlighter.py`**: Pure-Python Markdown compiler supporting "
            "headings with auto-slug anchor IDs + Table-of-Contents tree, tables, callout alerts (`> [!NOTE]`, `> [!WARNING]`), "
            "fenced code blocks with token-level syntax highlighting spans, and custom ```` ```diagram ```` blocks.\n"
            "2. **`docsmith/diagram_svg.py`**: Compiler turning declarative `NodeA -> NodeB : label` graph blocks into "
            "layered, non-overlapping strict-XML `<svg>` architecture diagrams (both inline and exported to `dist/diagrams/*.svg`).\n"
            "3. **`docsmith/bm25_indexer.py`**: Builds `dist/search_index.json` with tokenized section chunks, IDF weights, "
            "and term frequencies, plus a Python CLI search command (`python3 -m docsmith search \"<query>\"`) AND client-side "
            "instant search modal (`/` shortcut) in `dist/assets/search.js`.\n"
            "4. **`content/*.md` (6 rich multi-section engineering chapters)**: Author 6 substantive sample chapters including "
            "at least 3 `diagram` blocks, tables, and code examples, and compile them into `dist/` with responsive sidebar "
            "navigation, dark/light theme toggle, and prev/next pagination.\n"
            "5. **`verify_site.py`**: Run via `Bash` to compile `content/` -> `dist/`, verify all 6 HTML pages exist, check "
            "**zero broken internal links or `#anchor` targets**, XML-validate every generated `.svg` diagram, test BM25 "
            "ranking accuracy on 4 queries, boot a local HTTP server on `--port 0` to verify `200 OK` across HTML/JS/CSS/SVG "
            "assets, tear down cleanly, and print `SITE_BUILD_VERIFIED`."
        ),
    },
]


def seed_broken_incident_repo(target_dir: Path) -> None:
    """Populate `target_dir` with a realistic 10-file broken Incident & On-Call repo (`TOOL02`) containing 7 interlocking bugs."""
    (target_dir / "opsboard").mkdir(parents=True, exist_ok=True)
    (target_dir / "tests").mkdir(parents=True, exist_ok=True)
    (target_dir / "artifacts").mkdir(parents=True, exist_ok=True)

    (target_dir / "opsboard" / "__init__.py").write_text('"""OpsBoard incident & on-call service."""\n__version__ = "0.4.2"\n')

    # Bug 1: trusted X-Forwarded-User without shared proxy token check (header spoofing auth bypass!)
    (target_dir / "opsboard" / "auth.py").write_text(
        '''"""Authentication & proxy-header verification."""
import hmac

 PROXY_SECRET_HEADER = "X-Ops-Proxy-Secret"
HEADER_USER = "X-Forwarded-User"
HEADER_ROLE = "X-Forwarded-Role"


def resolve_caller(headers: dict[str, str], expected_proxy_secret: str) -> dict[str, str] | None:
    """Return `{user, role}` ONLY when proxy secret matches constant-time check (never trust raw spoofed headers!)."""
    norm = {k.lower(): v for k, v in (headers or {}).items()}
    user = norm.get(HEADER_USER.lower(), "").strip()
    role = norm.get(HEADER_ROLE.lower(), "viewer").strip()
    supplied_secret = norm.get(PROXY_SECRET_HEADER.lower(), "")
    # BUG: allows caller through whenever X-Forwarded-User is non-empty even if proxy secret is missing/wrong!
    if user:
        return {"user": user, "role": role}
    if expected_proxy_secret and hmac.compare_digest(supplied_secret, expected_proxy_secret):
        return {"user": "system", "role": role}
    return None
'''.replace("\n PROXY_SECRET_HEADER", "\nPROXY_SECRET_HEADER")
    )

    # Bug 2: off-by-one overlap check (`start < existing_end and end > existing_start` vs wrong `<=` / inverted logic)
    # + Bug 3: stale module-level `_CACHE` not invalidated on delete/update + SQLite connection without busy_timeout/WAL
    (target_dir / "opsboard" / "db.py").write_text(
        '''"""SQLite persistence & on-call rotation schedule store."""
from __future__ import annotations
import sqlite3
from pathlib import Path

_INCIDENT_CACHE: dict[str, list[dict]] = {}


def connect_db(db_path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=0.05)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS incidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            severity TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            created_ts INTEGER NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS shifts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            team TEXT NOT NULL,
            engineer TEXT NOT NULL,
            start_ts INTEGER NOT NULL,
            end_ts INTEGER NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def create_incident(conn: sqlite3.Connection, title: str, severity: str, created_ts: int) -> int:
    if severity not in {"SEV1", "SEV2", "SEV3"}:
        raise ValueError(f"Invalid severity: {severity}")
    cur = conn.execute(
        "INSERT INTO incidents (title, severity, status, created_ts) VALUES (?, ?, 'open', ?)",
        (title, severity, int(created_ts)),
    )
    conn.commit()
    _INCIDENT_CACHE.clear()
    return int(cur.lastrowid)


def delete_incident(conn: sqlite3.Connection, incident_id: int) -> bool:
    cur = conn.execute("DELETE FROM incidents WHERE id = ?", (int(incident_id),))
    conn.commit()
    # BUG: forgot to clear `_INCIDENT_CACHE` on delete, returning ghost deleted incidents!
    return cur.rowcount > 0


def list_incidents(conn: sqlite3.Connection, cursor_after_id: int = 0, limit: int = 10) -> dict:
    cache_key = f"{cursor_after_id}:{limit}"
    if cache_key in _INCIDENT_CACHE:
        rows = _INCIDENT_CACHE[cache_key]
    else:
        # BUG: broken cursor pagination uses `>=` instead of `>` causing infinite duplicate loop on next_cursor!
        cur = conn.execute(
            "SELECT id, title, severity, status, created_ts FROM incidents WHERE id >= ? ORDER BY id ASC LIMIT ?",
            (int(cursor_after_id), int(limit)),
        )
        rows = [dict(r) for r in cur.fetchall()]
        _INCIDENT_CACHE[cache_key] = rows
    next_cursor = rows[-1]["id"] if len(rows) == limit else None
    return {"items": rows, "next_cursor": next_cursor}


def book_shift(conn: sqlite3.Connection, team: str, engineer: str, start_ts: int, end_ts: int) -> int:
    if end_ts <= start_ts:
        raise ValueError("end_ts must be > start_ts")
    # BUG: rejects back-to-back contiguous shifts `[100, 200)` + `[200, 300)` due to `<=`/`>=` AND misses enclosed shifts!
    conflict = conn.execute(
        "SELECT id FROM shifts WHERE team = ? AND (start_ts <= ? AND end_ts >= ?)",
        (team, start_ts, end_ts),
    ).fetchone()
    if conflict:
        raise ValueError("Overlapping shift exists for team")
    cur = conn.execute(
        "INSERT INTO shifts (team, engineer, start_ts, end_ts) VALUES (?, ?, ?, ?)",
        (team, engineer, int(start_ts), int(end_ts)),
    )
    conn.commit()
    return int(cur.lastrowid)
'''
    )

    # Bug 6: unescaped `&` / `<` in incident titles + unclosed `<rect>` tag producing invalid XML in SVG exporter!
    (target_dir / "opsboard" / "svg_timeline.py").write_text(
        '''"""Export incident & on-call timeline as standalone SVG."""
from __future__ import annotations


def render_timeline_svg(incidents: list[dict], shifts: list[dict]) -> str:
    width, height = 960, max(280, 120 + 38 * max(len(incidents), 1))
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        '<rect x="0" y="0" width="100%" height="100%" fill="#0f172a">',  # BUG: unclosed <rect> XML tag!
        '<text x="24" y="38" fill="#f8fafc" font-size="18" font-family="monospace">OpsBoard Incident & Shift Timeline</text>',  # BUG: raw `&` breaks XML!
    ]
    for idx, inc in enumerate(incidents):
        y = 78 + idx * 34
        color = "#ef4444" if inc.get("severity") == "SEV1" else "#eab308"
        # BUG: unescaped title characters (`&`, `<`, `>`) break strict XML parsers
        lines.append(f'<circle cx="36" cy="{y}" r="7" fill="{color}"/>')
        lines.append(f'<text x="54" y="{y + 5}" fill="#e2e8f0" font-size="13">#{inc["id"]} [{inc["severity"]}] {inc["title"]}</text>')
    lines.append("</svg>")
    return "\\n".join(lines)
'''
    )

    # HTTP server
    (target_dir / "opsboard" / "server.py").write_text(
        '''"""HTTP JSON & SVG server for OpsBoard."""
from __future__ import annotations
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .auth import resolve_caller
from .db import book_shift, connect_db, create_incident, delete_incident, list_incidents
from .svg_timeline import render_timeline_svg


def make_server(db_path: str, proxy_secret: str = "ops-secret-key", host: str = "127.0.0.1", port: int = 0) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            return

        def _send(self, status: int, body: bytes, ctype: str = "application/json") -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _auth(self) -> dict | None:
            caller = resolve_caller(dict(self.headers), proxy_secret)
            if not caller:
                self._send(401, json.dumps({"error": "unauthorized"}).encode())
                return None
            return caller

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == "/api/health":
                self._send(200, json.dumps({"ok": True}).encode())
                return
            if not self._auth():
                return
            conn = connect_db(db_path)
            try:
                if parsed.path == "/api/incidents":
                    qs = parse_qs(parsed.query)
                    after = int(qs.get("after", ["0"])[0])
                    limit = int(qs.get("limit", ["10"])[0])
                    self._send(200, json.dumps(list_incidents(conn, after, limit)).encode())
                elif parsed.path == "/api/timeline.svg":
                    incs = list_incidents(conn, 0, 50)["items"]
                    shifts = [dict(r) for r in conn.execute("SELECT * FROM shifts ORDER BY start_ts").fetchall()]
                    svg = render_timeline_svg(incs, shifts)
                    self._send(200, svg.encode("utf-8"), ctype="image/svg+xml")
                else:
                    self._send(404, json.dumps({"error": "not_found"}).encode())
            finally:
                conn.close()

        def do_POST(self):
            caller = self._auth()
            if not caller:
                return
            length = int(self.headers.get("Content-Length", "0"))
            try:
                payload = json.loads(self.rfile.read(length).decode() or "{}")
            except Exception:
                self._send(400, json.dumps({"error": "invalid_json"}).encode())
                return
            conn = connect_db(db_path)
            try:
                if self.path == "/api/incidents":
                    iid = create_incident(conn, str(payload["title"]), str(payload["severity"]), int(payload.get("created_ts", 1000)))
                    self._send(201, json.dumps({"id": iid}).encode())
                elif self.path == "/api/shifts":
                    sid = book_shift(conn, str(payload["team"]), str(payload["engineer"]), int(payload["start_ts"]), int(payload["end_ts"]))
                    self._send(201, json.dumps({"id": sid}).encode())
                else:
                    self._send(404, json.dumps({"error": "not_found"}).encode())
            except (KeyError, ValueError) as exc:
                self._send(400, json.dumps({"error": str(exc)}).encode())
            finally:
                conn.close()

        def do_DELETE(self):
            caller = self._auth()
            if not caller:
                return
            if caller.get("role") != "admin":
                self._send(403, json.dumps({"error": "forbidden"}).encode())
                return
            if self.path.startswith("/api/incidents/"):
                iid = int(self.path.rsplit("/", 1)[-1])
                conn = connect_db(db_path)
                try:
                    ok = delete_incident(conn, iid)
                    self._send(200 if ok else 404, json.dumps({"deleted": ok}).encode())
                finally:
                    conn.close()
            else:
                self._send(404, json.dumps({"error": "not_found"}).encode())

    return ThreadingHTTPServer((host, port), Handler)
'''
    )

    # Bug 7: CLI returns exit code 0 on errors instead of non-zero!
    (target_dir / "opsboard" / "cli.py").write_text(
        '''"""CLI entrypoint for OpsBoard."""
from __future__ import annotations
import argparse
import sys
from pathlib import Path

from .db import book_shift, connect_db, create_incident, list_incidents
from .svg_timeline import render_timeline_svg


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="opsboard")
    ap.add_argument("--db", required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_inc = sub.add_parser("add-incident")
    p_inc.add_argument("--title", required=True)
    p_inc.add_argument("--severity", required=True)
    p_inc.add_argument("--ts", type=int, default=1000)

    p_sh = sub.add_parser("book-shift")
    p_sh.add_argument("--team", required=True)
    p_sh.add_argument("--engineer", required=True)
    p_sh.add_argument("--start", type=int, required=True)
    p_sh.add_argument("--end", type=int, required=True)

    p_svg = sub.add_parser("export-svg")
    p_svg.add_argument("--out", required=True)

    args = ap.parse_args(argv)
    conn = connect_db(args.db)
    try:
        if args.cmd == "add-incident":
            iid = create_incident(conn, args.title, args.severity, args.ts)
            print(f"CREATED_INCIDENT={iid}")
        elif args.cmd == "book-shift":
            sid = book_shift(conn, args.team, args.engineer, args.start, args.end)
            print(f"BOOKED_SHIFT={sid}")
        elif args.cmd == "export-svg":
            incs = list_incidents(conn, 0, 100)["items"]
            shifts = [dict(r) for r in conn.execute("SELECT * FROM shifts ORDER BY start_ts").fetchall()]
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_text(render_timeline_svg(incs, shifts), encoding="utf-8")
            print(f"WROTE_SVG={args.out}")
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 0  # BUG: swallows failure with exit code 0 instead of 1!
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''
    )

    (target_dir / "README.md").write_text(
        "# OpsBoard Incident & On-Call Service\n\nRun tests with `python3 -m unittest discover -s tests`.\n"
    )

    (target_dir / "tests" / "test_platform.py").write_text(
        '''import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from opsboard.auth import resolve_caller
from opsboard.db import book_shift, connect_db, create_incident, delete_incident, list_incidents
from opsboard.svg_timeline import render_timeline_svg


class OpsBoardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "ops.db"
        self.conn = connect_db(self.db_path)

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_spoofed_header_rejected_without_proxy_secret(self):
        caller = resolve_caller({"X-Forwarded-User": "attacker", "X-Forwarded-Role": "admin"}, "real-secret")
        self.assertIsNone(caller)

    def test_delete_clears_cached_list_and_cursor_advances(self):
        i1 = create_incident(self.conn, "DB & Cache <Timeout>", "SEV1", 100)
        i2 = create_incident(self.conn, "TLS Cert Expiry", "SEV2", 200)
        i3 = create_incident(self.conn, "Disk Full", "SEV3", 300)
        p1 = list_incidents(self.conn, cursor_after_id=0, limit=2)
        self.assertEqual([x["id"] for x in p1["items"]], [i1, i2])
        p2 = list_incidents(self.conn, cursor_after_id=p1["next_cursor"], limit=2)
        self.assertEqual([x["id"] for x in p2["items"]], [i3])
        self.assertTrue(delete_incident(self.conn, i3))
        self.assertEqual(len(list_incidents(self.conn, cursor_after_id=0, limit=10)["items"]), 2)

    def test_shift_overlap_allows_adjacent_blocks_enclosed(self):
        book_shift(self.conn, "core", "alice", 100, 200)
        book_shift(self.conn, "core", "bob", 200, 300)  # contiguous boundary must succeed
        with self.assertRaises(ValueError):
            book_shift(self.conn, "core", "mallory", 120, 180)  # enclosed overlap must fail

    def test_svg_timeline_is_strict_valid_xml(self):
        create_incident(self.conn, "Auth & Billing <Gateway>", "SEV1", 100)
        svg = render_timeline_svg(list_incidents(self.conn, 0, 10)["items"], [])
        root = ET.fromstring(svg)
        self.assertTrue(root.tag.endswith("svg"))


if __name__ == "__main__":
    unittest.main()
'''
    )
