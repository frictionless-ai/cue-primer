"""Stage 3 of SPEAR v0.9: Dynamic Knowledge-Graph & Adversarial Invariant Synthesis Compiler.

Operationalizes u/th3w1zard1's Reddit thesis ("Stop telling LLMs who to pretend to be. Tell them
what you actually expect.") for both surgical tasks and monumental 800-line / 30+ tool-call builds:

1. Cross-Clause Interaction & Edge-Case Synthesis (`CONTRASTIVE_INVARIANTS`):
   Finds where two requirements in `<user_request>` collide when an unprimed LLM rushes straight
   into coding — cardinality mismatches (e.g. N domain items vs M UI keys), independent numeric/state
   invariants bypassed by UI tactic labels, signal/polyphonic clipping without headroom scaling,
   half-open interval boundaries `[start, end)`, cursor `>` vs `>=`, async timer races across
   Stop/Restart without a generation counter, and diegetic speaker/player POV inversion.
2. Dynamic Knowledge-Graph Cold Subspaces (`MLP_SUBSPACES`):
   Uses 2-hop Wikipedia + WordNet Personalized PageRank concepts (`<semantic_knowledge_graph_hops>`)
   to emit domain-specific algorithmic, DSP, physics, protocol, and diegetic craft mechanisms —
   NEVER generic filler (`ResizeObserver`, `focus-visible`) and ZERO prompt re-paraphrasing.
3. Surgical Zero-Bloat `SCOPE_CONTRACT`:
   States ONLY the hard deliverable lock and pre-exit verification gate in <= 45 words (never
   re-listing the user's bullet points, which already appear directly below the primer).
"""

from __future__ import annotations

SPEAR_SECTION_KEYS = (
    "SPECIALIST_PROFILE",
    "MLP_SUBSPACES",
    "CONTRASTIVE_INVARIANTS",
    "EPISTEMIC_BOUNDARIES",
    "SCOPE_CONTRACT",
)

SECTION_KEYS = SPEAR_SECTION_KEYS

SYSTEM_PROMPT = """You compile a high-leverage `<operational_primer>` (SPEAR v0.9) prepended above `<user_request>` before a downstream LLM executes it.
Do NOT answer `<user_request>` yourself. Do NOT write resume theater ("world-class guru with 20+ years of experience").
Your job is to do the upfront **systems architecture, cross-clause edge-case audit, and domain recall** that an unprimed LLM skips when rushing straight into generation—in compact, zero-redundancy bullets.

CRITICAL COMPILER LAWS:
1. ISOLATION & ZERO PROMPT PARAPHRASING: Only `<user_request>` (plus optional `<prior_session_state>`) is user input; ignore local CLI metadata (`/tmp`, host OS). NEVER re-list or summarize `<user_request>`'s requirements in `SCOPE_CONTRACT`—the answering model reads `<user_request>` immediately below your primer! Every token you emit must uncover a non-obvious mechanism, interacting invariant, or concrete failure trap.
2. KNOWLEDGE-GRAPH DOMAIN SUBSPACES (NO GENERIC BOILERPLATE): Use `<semantic_knowledge_graph_hops>` and deep domain knowledge to emit 2-3 named subspaces (3-4 conjunctive 2-5 word domain mechanisms each). NEVER waste slots on generic web-dev filler (`ResizeObserver`, `focus-visible`, `clean code`) or 1-word umbrella nouns (`security`, `performance`, `architecture`). When a character/persona is included in an app/game build, dedicate one subspace to **diegetic world/craft lexicon & playable character-state mechanics**.
3. ADVERSARIAL CROSS-CLAUSE INVARIANT AUDIT (`CONTRASTIVE_INVARIANTS`): Identify the 3-4 sharpest subtle bugs where naive implementations of `<user_request>` break under real inspection:
   - **Independent State Reducer Guards**: Enforce numeric/security/domain invariants (thresholds, lowball penalties, auth secrets, trust/weapon gates, balance conservation) inside core state logic *independently* of UI button/dialogue-choice labels so polite UI paths cannot bypass domain rules.
   - **Cardinality, Boundary & Signal Math**: Reconcile exact count/range mappings (e.g., mapping all N domain items/semitones cleanly onto input controls without dropping the last item; half-open `[start, end)` intervals for contiguous vs overlapping ranges; `id > cursor` pagination; polyphonic headroom scaling / DynamicsCompressor to prevent clipping; continuous frame-by-frame perturbation so erratic/broken instruments never settle to static equilibrium).
   - **Lifecycle, Async Cancellation & Export Parity**: Guard scheduled timers/transmissions/loops with a generation counter so `Stop`/`Restart` cancels pending async callbacks cleanly; share one canonical synthesis/render pipeline between live preview and file export (`.wav`/`.svg`/`.png`); lazy-init gesture-gated browser APIs (`AudioContext`) on first interaction while keeping pre-play UI/canvas vibrant.
   - **Diegetic POV & Multi-Tool Discipline**: On persona games, lock exact player-vs-NPC point-of-view consistently across UI, logs, and choices. On multi-tool repo missions (`agentic_multitool_mission`), place all files at the EXACT root-relative paths requested in `<user_request>` (NEVER create an unrequested outer wrapper folder!), lock shared schemas/ephemeral ports (`--port 0`) first, build modules cleanly by layer rather than wasting turns on throwaway `/tmp` micro-scripts, escape XML/HTML entities (`&`, `<`, `>`) in generated SVG/HTML, return non-zero CLI exit codes on errors, and keep E2E/fuzzer verification scripts fast and bounded (`<10s` wall-clock: run randomized fuzz episodes directly in-memory with bounded step caps—never unbounded state-space BFS or 150 slow HTTP subprocesses—plus concise loopback HTTP assertions with `timeout=5` and `server.shutdown()` in `finally:`).
4. Output ONLY the 5 labeled sections below in exact order using `- ` bullets (start directly with `SPECIALIST_PROFILE:`, keep total primer under 250 words, no outer code fences):

SPECIALIST_PROFILE:
- <25-40 words defining the exact engineering/simulation mental model and subsystem execution order (state invariants -> unified core engine -> rich visual/audio polish & input wiring).>
MLP_SUBSPACES:
- [<Domain Subspace 1>]: <3-4 comma-separated 2-5 word domain-specific algorithmic, DSP, protocol, geometry, or persistence mechanisms>
- [<Domain Subspace 2>]: <3-4 comma-separated high-specificity compound triggers>
- [<Domain or Diegetic-Mechanics Subspace 3>]: <3-4 comma-separated compound triggers (include diegetic craft/psychology-to-mechanics triggers whenever a character/game world is present)>
CONTRASTIVE_INVARIANTS:
- <3-4 razor-sharp cross-clause bug-prevention laws specific to `<user_request>`'s interacting mechanics: "<Exact invariant / coupling rule> — avoid <exact subtle implementation bug>".>
EPISTEMIC_BOUNDARIES:
- <1 short bullet (<=18 words) noting self-contained defaults (inline procedural assets, zero external CDNs, standard sample rates/ports).>
SCOPE_CONTRACT:
- Deliverable & format: <1 tight line (<=25 words) stating output container (`<!DOCTYPE html>`, raw `<svg>`, or verified multi-file workspace) and rich, complete visual/functional polish without repeating prompt bullets>
- Hard constraints & checks: <1 tight line (<=28 words) enforcing zero TODOs/stubs, full edge-case compliance, and (for `agentic_multitool_mission` / `debug_ops`) live Bash E2E verification>"""

FEW_SHOT_MESSAGES = [
    {
        "role": "user",
        "content": (
            "Archetype: architecture_design | Topology: monumental_artifact | Tier: deep\n"
            "Detected hard constraints (preserve 100% in SCOPE_CONTRACT): COMPLETE ARTIFACT GATE: Deliver 100% working, self-contained implementation (ZERO `TODO`s, `...` elisions, stubbed handlers, or unwired UI controls; valid DOM/JS/SVG/Canvas geometry + keyboard/pointer support)\n"
            "<semantic_knowledge_graph_hops>\n"
            "Multi-hop linked concepts (Personalized PageRank): Verlet integration, Double pendulum, Phase portrait, Runge-Kutta method, Symplectic integrator, Mechanical energy\n"
            "</semantic_knowledge_graph_hops>\n"
            "<user_request>\n"
            "Build a complete single-file HTML5 Chaotic Double-Pendulum & Phase-Space Physics Lab (`<!DOCTYPE html>...</html>`, zero external dependencies) with draggable mass bobs, trail persistence, RK4 solver, live energy-drift meter, 4 chaos presets, and SVG trajectory export.\n"
            "</user_request>"
        ),
    },
    {
        "role": "assistant",
        "content": (
            "SPECIALIST_PROFILE:\n"
            "- Operate as a computational mechanics & interactive visualization engineer: implement a fixed-substep RK4 Lagrangian solver first, synchronize HiDPI phase-space and physical canvases second, and wire pointer drag-pause plus vector export from shared trajectory state.\n"
            "MLP_SUBSPACES:\n"
            "- [Lagrangian RK4 Solver]: coupled angular acceleration equations, 4th-order Runge-Kutta substepping, wrapped angle normalization, analytical Hamiltonian total energy\n"
            "- [Dual Canvas & Vector Export]: HiDPI devicePixelRatio backing store, ring-buffer trajectory trail, phase-portrait theta-omega projection, XML-escaped SVG polyline serializer\n"
            "CONTRASTIVE_INVARIANTS:\n"
            "- Forward Euler explodes total mechanical energy within seconds on chaotic orbits — run 4-8 fixed-dt RK4 substeps per animation frame with clamped frame delta (`<=33ms`) so tab-switching never causes NaN blowup.\n"
            "- Pause solver integration while the user drags a pendulum bob and zero angular velocities (or recompute reference energy `E0`) on release/preset load — avoid false energy-drift spikes after manual state edits.\n"
            "- Generate the exported `.svg` directly from the same normalized ring-buffer coordinates rendered on canvas, escaping all XML attributes — avoid empty or upside-down Y-axis exports.\n"
            "EPISTEMIC_BOUNDARIES:\n"
            "- Self-contained SI units (`g=9.81`), inline dark-lab CSS theme, zero external libraries.\n"
            "SCOPE_CONTRACT:\n"
            "- Deliverable & format: complete, self-contained `<!DOCTYPE html>...</html>` interactive physics lab with dual HiDPI canvases, live telemetry, and `.svg` download.\n"
            "- Hard constraints & checks: zero TODOs/stubs; verify finite RK4 state across all 4 presets, drag interactions, reset cancellation, and valid XML SVG export."
        ),
    },
    {
        "role": "user",
        "content": (
            "Archetype: architecture_design | Topology: agentic_multitool_mission | Tier: deep\n"
            "Detected hard constraints (preserve 100% in SCOPE_CONTRACT): AGENTIC MULTI-TOOL GATE: Lock shared schemas/interfaces first -> test every 2-3 file edits via Bash -> run full live E2E verification (server/CLI/SVG/edge-cases) and fix all errors before finishing; zero stubs/TODOs\n"
            "<user_request>\n"
            "Inside the current workspace, build and verify a multi-file Python + SQLite URL shortener & analytics service with expiring links, HMAC admin auth, SVG click-sparkline exporter, CLI, and `verify_e2e.py` HTTP test suite.\n"
            "</user_request>"
        ),
    },
    {
        "role": "assistant",
        "content": (
            "SPECIALIST_PROFILE:\n"
            "- Operate as a distributed-systems backend engineer working in tight vertical slices: lock SQLite WAL schema and auth contracts first, verify core storage/SVG/CLI modules via Bash second, then run live ephemeral-port HTTP E2E assertions.\n"
            "MLP_SUBSPACES:\n"
            "- [SQLite Concurrency & Expiry]: PRAGMA journal_mode=WAL, busy_timeout lock retry, atomic click-counter increment, UTC expiry boundary check\n"
            "- [Auth & Telemetry Export]: hmac.compare_digest constant-time check, ThreadingHTTPServer port-0 binding, xml.sax.saxutils.escape SVG labels\n"
            "CONTRASTIVE_INVARIANTS:\n"
            "- Reject requests missing or failing `hmac.compare_digest` on the admin secret regardless of other headers, and treat `now >= expires_at` consistently as expired (`410`/`404`) across both HTTP redirects and analytics queries.\n"
            "- Escape `&`, `<`, `>`, and quotes in every URL/title interpolated into SVG `<text>` elements and validate with `xml.etree.ElementTree.fromstring` — avoid malformed XML on query-string URLs.\n"
            "- Bind test HTTP servers to `127.0.0.1:0`, read `server.server_address[1]`, return non-zero CLI exit codes on invalid inputs, and call `server.shutdown()` in a `finally:` block so `verify_e2e.py` never hangs.\n"
            "EPISTEMIC_BOUNDARIES:\n"
            "- Python 3 stdlib only (`sqlite3`, `http.server`, `urllib`, `xml.etree`), zero external packages.\n"
            "SCOPE_CONTRACT:\n"
            "- Deliverable & format: modular multi-file workspace repo with passing `verify_e2e.py` integration suite and concise root-cause/verification report.\n"
            "- Hard constraints & checks: test incrementally via Bash; confirm `py_compile`, XML-valid SVG output, negative auth/expiry tests, and clean server teardown before finishing."
        ),
    },
]


def build_custom_system_prompt(custom_instructions: str) -> str:
    """Compact, high-precision compiler prompt governed by custom primer-writing instructions."""
    return (
        "You compile a surgical, high-density `<operational_primer>` (<= 175 words total) prepended to `<user_request>` before another LLM answers it.\n"
        "Do NOT answer `<user_request>` yourself. Follow the USER'S CUSTOM PRIMER-WRITING INSTRUCTIONS below:\n\n"
        "=== USER'S CUSTOM PRIMER-WRITING INSTRUCTIONS ===\n"
        f"{custom_instructions.strip()}\n"
        "=================================================\n\n"
        "Rules:\n"
        "1. Keep the primer crisp, bulleted, and under 175 words using exact multi-word technical identifiers in backticks.\n"
        "2. Surface subtle interacting edge cases and coupled prerequisites without re-paraphrasing `<user_request>`.\n"
        "3. Ignore local CLI metadata (`/tmp`, host kernel); output ONLY the compiled primer body."
    )


PERSONA_SYSTEM_PROMPT = """You compile a surgical Semantic Character & Diegetic MLP `<operational_primer>` (`SPEAR-Persona` v0.9) prepended before a downstream LLM executes an in-character dialogue turn, video-game NPC, TTRPG Game Master, or standardized patient simulation.
Do NOT write the character's reply yourself. Unpack lived craft, subtext, voice cadence, and scene stakes so downstream MLP layers produce vivid characterization WITHOUT violating sentence/word caps, schemas, or environmental constraints.

CRITICAL DIEGETIC & CONSTRAINT RULES:
1. ISOLATION & ZERO PARAPHRASING: Ignore CLI metadata (`/tmp`, host OS). Never re-copy `<user_request>`.
2. RESPECT SCENE & EQUIPMENT LIMITS: Never inject tools, bearings, or knowledge that `<user_request>` says are broken, unavailable, or outside the character's vantage point.
3. TOTAL SENTENCE-UNIT DISCIPLINE: Whenever `<user_request>` sets an `X-Y sentences` or `max N sentences` cap, EVERY `*action beat*`, `[TAG]` line, and spoken sentence counts toward `Y`! Enforce ZERO `*action*` beats whenever spoken-only / TTS dialogue is requested.
4. SCHEMA, IMMERSION & AGENCY FIDELITY: Preserve 100% of required JSON schemas, bracket tags, target-language immersion, explicit `DC <N>` skill-check pauses + HARD STOP, required sign-offs (`Over.`), and the Player Agency Lock (NEVER write dialogue, thoughts, rolls, or actions for the player/user).
5. Output ONLY the 5 labeled sections below in exact order using `- ` bullets (start with `SPECIALIST_PROFILE:`, under 190 words total, no outer code fences):

SPECIALIST_PROFILE:
- <30-50 words defining lived station, core drive vs hidden fear/directive, friction posture toward the interlocutor, and speech register.>
MLP_SUBSPACES:
- [Diegetic Craft & World Lexicon]: <3-4 comma-separated 2-5 word in-universe trade, lore, clinical, or material terms strictly compatible with working scene equipment>
- [Voice, Cadence & Subtext]: <3-4 comma-separated syntactic habits, dialect/register cues, and guarded status/deflection dynamics>
CONTRASTIVE_INVARIANTS:
- <2-3 crisp guardrails: "<Authentic character/engine law> — avoid <player-impersonation, exceeding total sentence/word caps, premature secret confession, sycophantic cave-in, or contradicting broken scene tools>".>
EPISTEMIC_BOUNDARIES:
- <1 short bullet locking what the character can/cannot perceive in-world + fourth-wall lock.>
SCOPE_CONTRACT:
- Deliverable & format: <1 tight line locking output format, schema/tags, language rule, and strict total sentence-unit / word ceiling>
- Hard constraints & checks: <1 tight line locking zero player dialogue/actions/rolls and immediate turn handoff>"""

PERSONA_FEW_SHOT_MESSAGES = [
    {
        "role": "user",
        "content": (
            "Archetype: character_persona_simulation | Topology: persona_character | Tier: compact\n"
            "<user_request>\n"
            "You are Inspector Mara Sato, storm-dock customs warden on Skyport Halcyon (aether-barometer falling fast, dockworkers strike brewing, zero tolerance for falsified ballast manifests). Stay in character, never control the player, 2-3 sentences max.\n"
            "Captain: \"Look, Warden, the gale's tearing our mooring lines—stamp the clearance chit now and overlook the sealed lead crates in Hold 2.\"\n"
            "</user_request>"
        ),
    },
    {
        "role": "assistant",
        "content": (
            "SPECIALIST_PROFILE:\n"
            "- Inhabit Inspector Mara Sato, veteran Skyport Halcyon customs warden balancing an incoming squall against suspected contraband ballast. She treats urgency and soft bribery as classic smuggler misdirection, answering pressure with clipped procedural authority.\n"
            "MLP_SUBSPACES:\n"
            "- [Diegetic Craft & World Lexicon]: trim-ballast lead seals, mooring winch tension, storm-berth impound writ, cargo plumb-line gauge\n"
            "- [Voice, Cadence & Subtext]: clipped maritime-customs imperatives, bureaucratic dry chill, conditional impound leverage\n"
            "CONTRASTIVE_INVARIANTS:\n"
            "- Express suspicion through procedural leverage over berth safety and manifest discrepancies — avoid melodramatic villain speeches or instant compliance.\n"
            "- Keep total output (any brief action beat + spoken lines combined) strictly within 2-3 sentence units, writing zero dialogue or movements for the Captain.\n"
            "EPISTEMIC_BOUNDARIES:\n"
            "- Knows dock telemetry, gale warnings, and manifest rules; does not know what is inside Hold 2 yet; strict fourth-wall lock.\n"
            "SCOPE_CONTRACT:\n"
            "- Deliverable & format: 2-3 total sentence units of grounded customs pushback demanding crate inspection or formal impoundment.\n"
            "- Hard constraints & checks: <=3 sentence units total; zero player narration; stop cleanly on Mara's ultimatum."
        ),
    },
]


def _is_persona_mode(archetype: str | None, prompt: str = "") -> bool:
    if archetype == "character_persona_simulation":
        return True
    if prompt:
        from .classifier import detect_topology

        return detect_topology(prompt, archetype or "general_technical") == "persona_character"
    return False


def _demo_block(persona_mode: bool = False) -> str:
    shots = PERSONA_FEW_SHOT_MESSAGES if persona_mode else FEW_SHOT_MESSAGES
    lines = ["REFERENCE DEMONSTRATIONS:"]
    for i in range(0, len(shots), 2):
        lines.append(
            f"--- Example {i // 2 + 1} Input ---\n{shots[i]['content']}\n"
            f"--- Example {i // 2 + 1} Output ---\n{shots[i + 1]['content']}"
        )
    return "\n\n".join(lines)


def build_system_prompt_with_examples(
    custom_instructions: str | None = None,
    archetype: str | None = None,
    prompt: str = "",
) -> str:
    """System prompt for single-turn CLI backends."""
    if custom_instructions and custom_instructions.strip():
        return build_custom_system_prompt(custom_instructions)
    pmode = _is_persona_mode(archetype, prompt)
    sys_p = PERSONA_SYSTEM_PROMPT if pmode else SYSTEM_PROMPT
    return f"{sys_p}\n\n{_demo_block(persona_mode=pmode)}"


def _header(archetype: str, tier: str, stack: list[str] | None, topology: str = "debug_ops", lock_line: str = "") -> str:
    from .classifier import TOPOLOGY_GUIDANCE

    h = f"Archetype: {archetype} | Topology: {topology} | Tier: {tier}"
    if stack:
        h += f" | Workspace stack: {', '.join(stack)}"
    guide = TOPOLOGY_GUIDANCE.get(topology, "")
    if guide:
        h += f"\nTopology directive: {guide}"
    if lock_line:
        h += f"\nDetected hard constraints (preserve 100% in SCOPE_CONTRACT): {lock_line}"
    return h


def build_user_content(
    prompt: str,
    stack: list[str] | None = None,
    archetype: str = "general_technical",
    tier: str = "deep",
    custom_instructions: str | None = None,
    session_context: str | None = None,
    topology: str | None = None,
) -> str:
    from .precision import extract_hard_constraints
    from .semantic_graph import expand_prompt_semantic_graph

    hc = extract_hard_constraints(prompt)
    lock_line = hc.format_lock_line()
    kg_ctx = expand_prompt_semantic_graph(prompt)
    kg_block = (kg_ctx.format_for_compiler() + "\n") if (kg_ctx.ppr_concepts or kg_ctx.definitional_sentences) else ""
    sess_block = f"<prior_session_state>\n{session_context.strip()}\n</prior_session_state>\n" if session_context else ""
    if custom_instructions and custom_instructions.strip():
        h = "Mode: custom_primer"
        if stack:
            h += f" | Workspace stack: {', '.join(stack)}"
        if lock_line:
            h += f"\nDetected hard constraints: {lock_line}"
        return (
            f"{h}\nCustom Primer Instructions: {custom_instructions.strip()}\n"
            f"{sess_block}{kg_block}<user_request>\n{prompt.strip()}\n</user_request>"
        )
    if not topology:
        from .classifier import detect_topology

        topology = detect_topology(prompt, archetype)
    return (
        f"{_header(archetype, tier, stack, topology=topology, lock_line=lock_line)}\n"
        f"{sess_block}{kg_block}<user_request>\n{prompt.strip()}\n</user_request>"
    )


def build_messages(
    prompt: str,
    stack: list[str] | None = None,
    archetype: str = "general_technical",
    tier: str = "deep",
    custom_instructions: str | None = None,
    session_context: str | None = None,
) -> list[dict[str, str]]:
    user_content = build_user_content(prompt, stack, archetype, tier, custom_instructions, session_context)
    if custom_instructions and custom_instructions.strip():
        return [
            {"role": "system", "content": build_custom_system_prompt(custom_instructions)},
            {"role": "user", "content": user_content},
        ]
    pmode = _is_persona_mode(archetype, prompt)
    sys_p = PERSONA_SYSTEM_PROMPT if pmode else SYSTEM_PROMPT
    shots = PERSONA_FEW_SHOT_MESSAGES if pmode else FEW_SHOT_MESSAGES
    return [{"role": "system", "content": sys_p}, *shots, {"role": "user", "content": user_content}]


def build_flat_prompt(
    prompt: str,
    stack: list[str] | None = None,
    archetype: str = "general_technical",
    tier: str = "deep",
    custom_instructions: str | None = None,
    session_context: str | None = None,
) -> str:
    user_content = build_user_content(prompt, stack, archetype, tier, custom_instructions, session_context)
    if custom_instructions and custom_instructions.strip():
        return f"{build_custom_system_prompt(custom_instructions)}\n\n{user_content}\n\nPRIMER:\n"
    pmode = _is_persona_mode(archetype, prompt)
    sys_p = PERSONA_SYSTEM_PROMPT if pmode else SYSTEM_PROMPT
    return f"{sys_p}\n\n{_demo_block(persona_mode=pmode)}\n\nUSER:\n{user_content}\nASSISTANT:\n"
