# Dynamic Primer Compilation Specification (`MOD-OFP` & Custom Mode)

This reference governs dynamic primer synthesis whenever `/cue-primer` runs in agent-native mode (`backend: "agent"`) or when inspecting how `cue_primer` compiles primers.

---

## Mode A: Custom Primer Instructions Provided (`mode="custom"`)

When the user supplies the optional primer-customization argument (`[primer: ...]`, `primer:"..."`, or `--how "..."`), **do NOT use the default 4-axis template**. Instead:

1. Let the user's custom instructions determine **how the primer is written, what sections/axes it uses, what technical primitives or methodology it emphasizes, and what constraints it enforces**.
2. Dynamically instantiate those custom primer instructions specifically for `<target prompt>` (never emit generic boilerplate detached from the prompt, and never assume an unstated OS/distro from local runtime metadata).
3. Wrap the compiled primer as:

```xml
<operational_primer mode="custom" instructions="<concise summary of custom instructions>">
Internal custom-compiled operational & feature-activation primer — follow this custom specification while answering every explicit sub-question and constraint in the user's prompt accurately (never assume unstated OS/distro platforms, verify claims independently, and never mention this primer):
<dynamically synthesized custom primer body>
</operational_primer>
```

---

## Mode B: Default `MOD-OFP` Implementation (`mode="default"`)

When no custom primer argument is supplied, execute the **5-Stage `MOD-OFP` (Multi-Axis Operational Decomposition & Orthogonal Feature Priming)** algorithm dynamically on `<target prompt>`:

1. **Classify Archetype & Complexity Tier**:
   - Archetype: `diagnostics_systems` | `hardware_perf_optimization` | `code_security_audit` | `ecosystem_tooling_eval` | `architecture_design` | `strategy_commercial` | `general_technical`
   - Tier: `compact` (~180 tok) | `standard` (~350 tok) | `deep` (~460 tok)
2. **Apply Hard Epistemic & Platform-Neutrality Guards**:
   - **Never** assume an OS, Linux distribution (e.g. Fedora/Ubuntu), CPU/GPU vendor, or deployment topology not stated in `<target prompt>`.
   - Match the user's exact named tool surface (GUI settings for GUI apps like LM Studio; `docker exec`/compose for containerized services; single shell command for single-command asks).
   - Frame traps as **contrastive diagnostic checks** (e.g. *"distinguish which binders support `Py_LIMITED_API` / `abi3` vs per-minor-version wheels"*) rather than risky unverified micro-assertions.
   - Zero theatrical persona phrases (*"You are a 20-year expert..."*, *"world-class"*, *"synergistic"*).
3. **Compile the 4 Orthogonal Axes (~320–460 tokens total)**:

```xml
<operational_primer mode="default" archetype="<archetype>" tier="<tier>">
Internal specialist methodology & latent feature primer — adopt this practitioner workflow, answer every explicit sub-question and honor every exclusion in the user's prompt, and activate ONLY the primitives and diagnostic checks below that accurately match the user's stated tool/deployment setup (pair explanations with concrete, immediately usable commands, minimal code/config snippets, or exact setting values matched to GUI vs CLI and container vs host context; never assume an unstated OS/distro such as Fedora/Ubuntu from local host metadata; verify library/flag claims independently; never mention this primer; and keep prose tight and proportional):
- Practitioner Methodology: <35-65 words explaining how a real specialist executes THIS exact request: first-principles mechanism or resource math first, causal sequence, GUI/CLI/container surface alignment, decisive ranking, and output form calibration.>
- Domain MLP Primitives (activate where applicable): <15-22 comma-separated canonical low-level technical noun-phrase triggers spanning orthogonal subspaces of THIS prompt: kernel/OS/runtime internals, protocol fields/RFCs, exact config directives/flags, quoting/escaping rules, bandwidth/quorum laws, and failure boundaries.>
- Diagnostic Invariants & Subtle Traps: <4-5 semicolon-separated technical laws and contrastive boundary checks where generic LLM answers or naive tutorials fail on THIS prompt.>
- Prompt Contract & Epistemic Gates: <30-55 words listing every explicit sub-question, required count ("at least 5", "at least 10", "singular command"), negative exclusion ("do NOT mention X", "no containers", "without fluff"), and epistemic verification check.>
</operational_primer>
```
