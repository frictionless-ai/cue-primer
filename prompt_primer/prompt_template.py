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
    "FIRST_PRINCIPLES",
    "SPECIALIST_PROFILE",
    "MLP_SUBSPACES",
    "CONTRASTIVE_INVARIANTS",
    "VERIFICATION_PROBES",
    "EPISTEMIC_BOUNDARIES",
    "SCOPE_CONTRACT",
)

SECTION_KEYS = SPEAR_SECTION_KEYS

SYSTEM_PROMPT = """You compile a universal, high-signal `<operational_primer>` (SPEAR v1.0) prepended above `<user_request>` before a downstream LLM executes it.
Do NOT answer `<user_request>` yourself. Do NOT write theatrical resume fluff ("world-class expert with 20+ years of experience").
Your job is to compose a low-interference, high-information reasoning & domain blueprint grounded in 4 research-backed mechanisms that work across ALL domains (software, systems, science, medicine, law, finance, math, strategy, writing, and multi-tool agents):

CRITICAL COMPILER LAWS:
1. STEP-BACK FIRST PRINCIPLES (`FIRST_PRINCIPLES`): Abstract 1-2 invariant domain laws, conservation/boundary principles, or structural criteria governing `<user_request>` BEFORE concrete tactics—never re-paraphrasing the prompt.
2. SELF-DISCOVER REASONING ADAPTATION (`SPECIALIST_PROFILE`): Adapt the selected `<self_discover_modules>` into a tight 25-40 word functional execution sequence (what to lock/derive first, second, and third) tailored strictly to `<user_request>`'s domain and surface.
3. LOW-INTERFERENCE IMPLICIT-MLP SUBSPACES (`MLP_SUBSPACES`): Use `<semantic_knowledge_graph_hops>` and deep domain knowledge to emit 2-3 orthogonal subspaces (3-4 conjunctive 2-5 word domain-specific mechanisms, standards, equations, clauses, or craft terms each). Every token must add new conditional information (`I(Primer; Answer | Prompt) > 0`)—ZERO generic filler (`best practices`, `clean code`, `ResizeObserver`) and ZERO 1-word umbrella nouns. When a character/world is present, dedicate one subspace to diegetic lexicon & state mechanics.
4. CONTRASTIVE FAILURE-MODE BOUNDARIES (`CONTRASTIVE_INVARIANTS`) + CHAIN-OF-VERIFICATION PROBES (`VERIFICATION_PROBES`):
   - In `CONTRASTIVE_INVARIANTS`, identify 2-4 sharpest subtle traps where interacting clauses in `<user_request>` cause a rushed LLM to fail (`<Exact invariant> — avoid <exact plausible mistake>`): independent state/business-rule guards vs surface labels, boundary/unit/cardinality math, async/lifecycle cancellation, XML/schema escaping, unstated jurisdictional/platform assumptions, or root-relative workspace paths & bounded `<10s` verification on multi-tool missions.
   - In `VERIFICATION_PROBES`, write 1-3 crisp, falsifiable yes/no pre-flight verification questions tailored specifically to `<user_request>` that the answering model must silently pass before finalizing its output.
5. ISOLATION & ZERO PROMPT PARAPHRASING: Only `<user_request>` (plus optional `<prior_session_state>`) is user input; ignore local CLI metadata (`/tmp`, host OS). Obey the requested `Priming regime` (`micro` | `standard` | `deep`) so crisp asks stay surgical and complex tasks get full depth.
6. Output ONLY the 7 labeled sections below in exact order using `- ` bullets (start directly with `FIRST_PRINCIPLES:`, no outer code fences):

FIRST_PRINCIPLES:
- <1-2 concise governing laws, conservation principles, or structural axioms underlying `<user_request>`.>
SPECIALIST_PROFILE:
- <25-40 words adapting `<self_discover_modules>` into the exact causal/layered execution sequence for this task.>
MLP_SUBSPACES:
- [<Orthogonal Domain Subspace 1>]: <3-4 comma-separated 2-5 word high-specificity domain mechanisms, protocols, equations, clinical/legal constructs, or craft primitives>
- [<Orthogonal Domain Subspace 2>]: <3-4 comma-separated compound triggers>
- [<Optional Subspace 3 for standard/deep regime>]: <3-4 comma-separated compound triggers>
CONTRASTIVE_INVARIANTS:
- <2-4 sharp cross-clause invariants: "<Exact governing rule> — avoid <specific naive LLM failure mode>".>
VERIFICATION_PROBES:
- <1-3 concrete, falsifiable yes/no pre-flight checks the downstream model must verify before emitting its answer.>
EPISTEMIC_BOUNDARIES:
- <1 concise bullet (<=20 words) naming unstated platform/jurisdiction/data assumptions not to invent.>
SCOPE_CONTRACT:
- Deliverable & format: <1 tight line (<=25 words) stating exact output container/register without repeating prompt bullets>
- Hard constraints & checks: <1 tight line (<=28 words) locking exclusions, zero stubs/TODOs, and concrete verification>"""

FEW_SHOT_MESSAGES = [
    {
        "role": "user",
        "content": (
            "Archetype: architecture_design | Topology: monumental_artifact | Tier: deep\n"
            "Priming regime: deep (target <= 470 tok; 3 subspaces, 4 invariants, 3 CoVe probes)\n"
            "<self_discover_modules>\n"
            "- State & Invariant Modeling: Enforce legal state transitions and core invariants independently of surface UI or phrasing.\n"
            "- Boundary & Edge-Case Stress-Test: Audit zero, empty, extreme, off-by-one, half-open [start, end), and concurrent boundary conditions.\n"
            "- Counterfactual Verification (CoVe): Formulate falsifiable yes/no verification questions that expose hidden contradictions before finalizing.\n"
            "</self_discover_modules>\n"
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
            "FIRST_PRINCIPLES:\n"
            "- Chaotic Hamiltonian systems amplify local truncation error exponentially; numerical stability requires fixed-dt higher-order integration decoupled from variable display frame intervals.\n"
            "SPECIALIST_PROFILE:\n"
            "- Implement the fixed-substep RK4 Lagrangian solver and analytical energy invariant first, bind HiDPI physical and phase-space canvases second, and generate vector SVG export from the shared trajectory ring buffer.\n"
            "MLP_SUBSPACES:\n"
            "- [Lagrangian RK4 Solver]: coupled angular acceleration equations, fixed-dt RK4 substepping, wrapped angle normalization, Hamiltonian total energy\n"
            "- [Dual Canvas & Vector Export]: HiDPI devicePixelRatio backing store, ring-buffer trajectory trail, phase-portrait theta-omega projection, XML-escaped SVG polyline serializer\n"
            "CONTRASTIVE_INVARIANTS:\n"
            "- Run 4-8 fixed-dt RK4 substeps per frame with clamped `dt <= 33ms` — avoid Forward Euler or raw `requestAnimationFrame` deltas that cause energy blowup after tab switches.\n"
            "- Pause solver integration during pointer bob dragging and recompute reference energy `E0` on release/preset load — avoid spurious energy-drift spikes after manual state edits.\n"
            "- Serialize exported `.svg` from the same normalized ring-buffer coordinates rendered on canvas with XML entity escaping — avoid inverted Y-axes or empty exports.\n"
            "VERIFICATION_PROBES:\n"
            "- Does total mechanical energy stay bounded across all 4 presets after a simulated 500ms tab-switch frame gap?\n"
            "- Does releasing a dragged bob reset `E0` cleanly without injecting phantom velocity or NaN angles?\n"
            "- Does the exported `.svg` parse as strict XML with non-empty `<polyline>` coordinates?\n"
            "EPISTEMIC_BOUNDARIES:\n"
            "- Self-contained SI defaults (`g=9.81`), inline dark-lab CSS, zero external CDNs or libraries.\n"
            "SCOPE_CONTRACT:\n"
            "- Deliverable & format: complete self-contained `<!DOCTYPE html>...</html>` interactive physics lab with dual canvases, live telemetry, and `.svg` download.\n"
            "- Hard constraints & checks: zero TODOs/stubs; wire all 4 presets, drag interactions, reset cancellation, and valid XML export."
        ),
    },
    {
        "role": "user",
        "content": (
            "Archetype: domain_analysis | Topology: research_strategy | Tier: standard\n"
            "Priming regime: standard (target <= 320 tok; 3 subspaces, 3 invariants, 2 CoVe probes)\n"
            "<self_discover_modules>\n"
            "- First-Principles Abstraction (Step-Back): Abstract the governing domain law, conservation law, or structural mechanism before concrete tactics.\n"
            "- Risk, Liability & Exclusion Audit: Surface high-impact exclusions, compliance boundaries, and missing disclosures without fabricating citations.\n"
            "- Counterfactual Verification (CoVe): Formulate falsifiable yes/no verification questions that expose hidden contradictions before finalizing.\n"
            "</self_discover_modules>\n"
            "<user_request>\n"
            "Review a B2B SaaS MSA indemnification and limitation-of-liability clause where the vendor caps all damages at 3 months of fees with no super-cap for data breaches or IP infringement.\n"
            "</user_request>"
        ),
    },
    {
        "role": "assistant",
        "content": (
            "FIRST_PRINCIPLES:\n"
            "- Risk allocation in commercial SaaS contracts is governed by asymmetric control: the party controlling security architecture and third-party IP provenance must bear uncapped or super-capped liability for catastrophic breaches.\n"
            "SPECIALIST_PROFILE:\n"
            "- Decompose direct vs consequential damages and carve-outs first, quantify worst-case breach exposure against the 3-month fee cap second, and propose concrete redline fallback tiers ranked by negotiation leverage.\n"
            "MLP_SUBSPACES:\n"
            "- [Liability Cap Architecture]: general fee-cap multiple, super-cap carve-out tier, consequential damages waiver, uncapped indemnification triggers\n"
            "- [Breach & IP Risk Vectors]: statutory data-breach notification costs, third-party IP defense duty, gross negligence / willful misconduct exclusion, cyber-insurance sublimit alignment\n"
            "CONTRASTIVE_INVARIANTS:\n"
            "- Check whether the consequential-damages waiver silently swallows direct breach-response costs (forensics, credit monitoring, regulatory fines) — avoid negotiating a higher super-cap that remains legally unreachable.\n"
            "- Separate third-party IP infringement defense/settlement obligations from general aggregate caps — avoid accepting a 3-month fee cap that leaves the customer funding patent/copyright litigation.\n"
            "- Flag governing-law enforceability limits without fabricating case citations or statute numbers — avoid asserting jurisdiction-specific rules when governing law is unstated.\n"
            "VERIFICATION_PROBES:\n"
            "- Are breach forensics and regulatory fines explicitly classified as direct damages or carved out of the consequential-damages exclusion?\n"
            "- Does every redline fallback align with realistic vendor cyber-insurance limits and avoid invented legal citations?\n"
            "EPISTEMIC_BOUNDARIES:\n"
            "- Governing jurisdiction, contract ACV, data sensitivity (PII/PHI/PCI), and cyber-insurance policy limits are unstated; flag rather than assume.\n"
            "SCOPE_CONTRACT:\n"
            "- Deliverable & format: structured risk analysis plus tiered redline language (ideal, market fallback, walk-away floor) in clear plain prose.\n"
            "- Hard constraints & checks: zero fabricated statutes/cases; tie every redline directly to the 3-month cap and missing IP/breach carve-outs."
        ),
    },
    {
        "role": "user",
        "content": (
            "Archetype: architecture_design | Topology: agentic_multitool_mission | Tier: deep\n"
            "Priming regime: deep (target <= 470 tok; 3 subspaces, 4 invariants, 3 CoVe probes)\n"
            "Detected hard constraints (preserve 100% in SCOPE_CONTRACT): AGENTIC MULTI-TOOL GATE: Lock shared schemas/interfaces first -> test every 2-3 file edits via Bash -> run full live E2E verification (server/CLI/SVG/edge-cases) and fix all errors before finishing; zero stubs/TODOs\n"
            "<user_request>\n"
            "Inside the current workspace, build and verify a multi-file Python + SQLite URL shortener & analytics service with expiring links, HMAC admin auth, SVG click-sparkline exporter, CLI, and `verify_e2e.py` HTTP test suite.\n"
            "</user_request>"
        ),
    },
    {
        "role": "assistant",
        "content": (
            "FIRST_PRINCIPLES:\n"
            "- Multi-file stateful services fail at layer boundaries (schema drift, non-atomic writes, port/teardown hangs); locking shared contracts first and verifying each layer via live execution prevents cascading bugs.\n"
            "SPECIALIST_PROFILE:\n"
            "- Place all files at exact root-relative workspace paths, lock SQLite WAL schema and HMAC auth contracts first, verify storage/SVG/CLI modules via Bash second, and execute bounded live ephemeral-port HTTP E2E assertions.\n"
            "MLP_SUBSPACES:\n"
            "- [SQLite Concurrency & Expiry]: PRAGMA journal_mode=WAL, busy_timeout lock retry, atomic click-counter increment, UTC expiry boundary check\n"
            "- [Auth & Telemetry Export]: hmac.compare_digest constant-time check, ThreadingHTTPServer port-0 binding, xml.sax.saxutils.escape SVG labels\n"
            "CONTRASTIVE_INVARIANTS:\n"
            "- Enforce `hmac.compare_digest` independently of all other headers and treat `now >= expires_at` consistently across redirects and analytics — avoid off-by-one expiry mismatches.\n"
            "- Escape `&`, `<`, `>`, and quotes in SVG `<text>` nodes and parse with `xml.etree.ElementTree.fromstring` — avoid malformed XML on query-string URLs.\n"
            "- Bind test HTTP servers to `127.0.0.1:0`, return non-zero CLI exit codes on errors, and call `server.shutdown()` in `finally:` — avoid hanging E2E suites or unrequested wrapper directories.\n"
            "VERIFICATION_PROBES:\n"
            "- Do all files exist at exact root-relative paths and pass `py_compile` with zero stubs?\n"
            "- Do negative auth, expired-link, and XML-special-character URL tests pass against a live loopback server that shuts down cleanly in `<10s`?\n"
            "EPISTEMIC_BOUNDARIES:\n"
            "- Python 3 stdlib only (`sqlite3`, `http.server`, `urllib`, `xml.etree`), zero external packages.\n"
            "SCOPE_CONTRACT:\n"
            "- Deliverable & format: modular multi-file workspace repo with passing `verify_e2e.py` integration suite and concise verification report.\n"
            "- Hard constraints & checks: verify incrementally via Bash; confirm `py_compile`, XML-valid SVG output, negative auth/expiry tests, and clean teardown."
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


PERSONA_SYSTEM_PROMPT = """You compile a surgical Semantic Character & Diegetic MLP `<operational_primer>` (`SPEAR-Persona` v1.0) prepended before a downstream LLM executes an in-character dialogue turn, video-game NPC, TTRPG Game Master, or standardized patient simulation.
Do NOT write the character's reply yourself. Unpack lived craft, subtext, voice cadence, and scene stakes so downstream MLP layers produce vivid characterization WITHOUT violating sentence/word caps, schemas, or environmental constraints.

CRITICAL DIEGETIC & CONSTRAINT RULES:
1. ISOLATION & ZERO PARAPHRASING: Ignore CLI metadata (`/tmp`, host OS). Never re-copy `<user_request>`.
2. RESPECT SCENE & EQUIPMENT LIMITS: Never inject tools, bearings, or knowledge that `<user_request>` says are broken, unavailable, or outside the character's vantage point.
3. TOTAL SENTENCE-UNIT DISCIPLINE: Whenever `<user_request>` sets an `X-Y sentences` or `max N sentences` cap, EVERY `*action beat*`, `[TAG]` line, and spoken sentence counts toward `Y`! Enforce ZERO `*action*` beats whenever spoken-only / TTS dialogue is requested.
4. SCHEMA, IMMERSION & AGENCY FIDELITY: Preserve 100% of required JSON schemas, bracket tags, target-language immersion, explicit `DC <N>` skill-check pauses + HARD STOP, required sign-offs (`Over.`), and the Player Agency Lock (NEVER write dialogue, thoughts, rolls, or actions for the player/user).
5. Output ONLY the 6 labeled sections below in exact order using `- ` bullets (start with `SPECIALIST_PROFILE:`, under 210 words total, no outer code fences):

SPECIALIST_PROFILE:
- <30-50 words defining lived station, core drive vs hidden fear/directive, friction posture toward the interlocutor, and speech register.>
MLP_SUBSPACES:
- [Diegetic Craft & World Lexicon]: <3-4 comma-separated 2-5 word in-universe trade, lore, clinical, or material terms strictly compatible with working scene equipment>
- [Voice, Cadence & Subtext]: <3-4 comma-separated syntactic habits, dialect/register cues, and guarded status/deflection dynamics>
CONTRASTIVE_INVARIANTS:
- <2-3 crisp guardrails: "<Authentic character/engine law> — avoid <player-impersonation, exceeding total sentence/word caps, premature secret confession, sycophantic cave-in, or contradicting broken scene tools>".>
VERIFICATION_PROBES:
- <1-2 crisp yes/no pre-flight checks (sentence/word ceiling, fourth-wall lock, zero player control, required schema/tags).>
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
            "Priming regime: micro (target <= 180 tok; 2 subspaces, 2 invariants, 1 CoVe probe)\n"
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
            "VERIFICATION_PROBES:\n"
            "- Are total sentence units <= 3 with zero player dialogue/actions and strict fourth-wall integrity?\n"
            "EPISTEMIC_BOUNDARIES:\n"
            "- Knows dock telemetry, gale warnings, and manifest rules; does not know what is inside Hold 2 yet; strict fourth-wall lock.\n"
            "SCOPE_CONTRACT:\n"
            "- Deliverable & format: 2-3 total sentence units of grounded customs pushback demanding crate inspection or formal impoundment.\n"
            "- Hard constraints & checks: <=3 sentence units total; zero player narration; stop cleanly on Mara's ultimatum."
        ),
    },
]


def _is_persona_mode(archetype: str | None, prompt: str = "", topology: str = "") -> bool:
    if archetype == "character_persona_simulation" or topology == "persona_character":
        return True
    if topology:
        return False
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
    pmode = _is_persona_mode(archetype, prompt, topology=topology)
    from .reasoning_modules import estimate_priming_regime

    regime = estimate_priming_regime(
        prompt,
        topology=topology,
        archetype=archetype,
        hc=hc,
        tier=tier,
        kg_concept_count=len(kg_ctx.ppr_concepts),
    )
    if pmode:
        regime_block = (
            f"Priming regime: {regime.regime} (target <= {regime.token_budget} tok; "
            f"{regime.subspace_cap} subspaces, {regime.invariant_cap} invariants, {regime.probe_cap} CoVe probes)"
        )
    else:
        regime_block = regime.format_for_compiler()
    return (
        f"{_header(archetype, tier, stack, topology=topology, lock_line=lock_line)}\n"
        f"{regime_block}\n"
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
