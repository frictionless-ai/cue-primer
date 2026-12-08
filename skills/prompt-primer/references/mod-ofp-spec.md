# Dynamic Primer Specification (`SPEAR` v0.9, Multi-Turn Session State & Custom Mode)

This reference defines dynamic primer synthesis for `/prompt-primer` across both configured compiler backends and zero-daemon agent-native (`backend: "agent"`) execution.

---

## Mechanistic Grounding (Why `SPEAR` Beats Both Bare Personas and Bloated Checklists)

1. **Automated Intent-to-Specification Decompression**: Non-expert or terse users write *"Act as a senior X"* because they lack the domain's internal vocabulary, standards, invariants, and failure boundaries. Generic titles (`"20+ years world-class expert"`) steer tone toward high-entropy authoritative prose while leaving specific Transformer FFN/MLP key-value memories (Geva et al. 2021) under-activated.
2. **Functional Specialist Identity + Orthogonal Subspace Keys**: Defining **what the exact domain practitioner IS and HOW they work** engages top-down specialist-register attention heads, while grouping **18–26 concrete technical collocations across 3–4 orthogonal `[Subspaces]`** fires non-overlapping downstream MLP circuits.
3. **Zero Prompt-Paraphrasing Dead Weight**: Repeating what the user already wrote wastes prefix attention budget (Petrov et al. ICLR 2024). Every token in `SPEAR` adds new conditional information (`I(Primer; Answer | Prompt) > 0`), while `Execution & Scope Contract` prevents turning background primitives into bloated essays.
4. **Multi-Turn Drift Resistance**: Over multi-turn sessions (`--session <id>`), `Session State Ledger` explicitly separates *what to consistently enforce*, *what setup facts to preserve*, *what is already verified*, and *what newly invalidated assumptions to reconsider*.

---

## Mode A: Custom Primer Instructions (`mode="custom"`)

When `[primer: ...]`, `primer:"..."`, or `--how "..."` is supplied, replace the default `SPEAR` format with the user's custom primer-writing instructions, dynamically tailored to `<target prompt>`:

```xml
<operational_primer mode="custom" instructions="<concise summary>">
Custom operational & latent-feature primer compiled for the request below. Follow this specification while preserving the user's exact deliverable and scope, never assume unstated OS/distro platforms, verify claims independently, and never mention this primer:
<dynamically synthesized custom primer body>
</operational_primer>
```

---

## Mode B: Default `SPEAR` v0.4 Architecture (`mode="default" format="spear"`)

Compile these 5 non-redundant blocks (~280–480 tokens total, zero restatement of the prompt):

```xml
<operational_primer mode="default" format="spear" archetype="<archetype>" tier="<tier>">
Internal specialist execution & MLP feature primer — embody the functional specialist practice below, activate ONLY the technical subspaces and invariants that match the user's stated setup, and obey `Execution & Scope Contract` strictly (lead directly with the answer/artifact; pair troubleshooting or architecture explanations with concrete runnable commands, minimal code/config snippets, or exact setting values matched to GUI vs CLI and container vs host context; never pad single-command or 'without fluff' asks with unrequested sections; never assume an unstated OS/distro; and never mention this primer):
[Optional on Turn >= 2 when --session is active:
Session State Ledger (Turn N — counteracts multi-turn context drift):
  * Consistently enforce: ...
  * Preserved architecture/setup: ...
  * Verified so far: ...
  * Reconsider now: ...]
Specialist Identity & Working Practice: <45-70 words defining what exact functional specialist owns this sub-problem, what causal sequence or first-principles math they establish first, and how they align guidance strictly to the user's named GUI/CLI/container surface.>
Downstream Technical Subspaces & Activators:
- [<Subspace 1>]: <5-7 canonical technical collocations, RFCs, syscalls, config keys, flags, or resource ceilings>
- [<Subspace 2>]: <5-7 orthogonal technical triggers>
- [<Subspace 3>]: <5-7 orthogonal technical triggers>
Governing Invariants & Contrastive Traps:
- <Hard governing law> — avoid <plausible-sounding naive LLM mistake or tool conflation>.
- <2-4 additional non-overlapping contrastive invariants.>
Epistemic Boundaries:
- Unstated (do not assume): <decisive unstated OS/distro/hardware/version unknowns>
- Uncertainty rule: <1 concise clause on flagging version-dependent or unverifiable claims once>
Execution & Scope Contract:
- Deliverable & format: <exact requested deliverable shape and proportional length rule>
- Hard constraints & verification: <every explicit count, negative exclusion, artifact-immutability guard, and—only for troubleshooting/deployment—the single sharpest 1-line verification check>
</operational_primer>
```
