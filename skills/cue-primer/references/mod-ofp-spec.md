# Dynamic Primer Specification (Expert Brief & Custom Mode)

Use this when `/cue-primer` runs agent-native (`backend: "agent"`) or to understand what the compiler produces.

## Why this shape

The source thesis ("Stop telling LLMs who to pretend to be. Tell them what you actually expect.") makes three claims:

1. A persona steers existing capability and tone; it does not add capability. Specific domain information does more.
2. Sounding expert is not being correct. What matters is invariants, verification, and explicit expectations (Zheng et al. 2024: 162 personas, about +0.1 pt average accuracy).
3. Personas wash out over long contexts (instruction drift, lost-in-the-middle). Keep explicit state: what to do consistently, what this task needs, what must be preserved, what is verified, what to reconsider.

Its prescription is to give the model what an expert would actually need: **the actual architecture, the relevant standards, the required deliverables, the security invariants, the failure conditions, and the verification criteria.** `/cue-primer` writes that brief for you, so a non-expert gets it without having to be the expert first.

## Mode A: Custom primer instructions (`mode="custom"`)

If the user passes `[primer: ...]`, `primer:"..."` or `--how "..."`, those instructions replace the default format. Instantiate them for the target prompt using precise domain vocabulary. Never add unstated platforms, and never change the user's requested deliverable.

```xml
<operational_primer mode="custom" instructions="<short summary>">
Working context compiled for the request below, following the user's own primer instructions. Use it to answer the request accurately; keep the user's deliverable and tone, do not assume unstated platforms, and do not mention this primer.
<custom primer body>
</operational_primer>
```

## Mode B: Default Expert Brief (`mode="default"`)

Write these sections, grounded only in the request:

| Section | What it holds | Maps to post |
| :--- | :--- | :--- |
| Disciplines | 3–6 precise sub-discipline noun phrases (persona shorthand without resume fluff) | "persona is a good shorthand" |
| Situation | Facts the user stated (environment, versions, what they tried / ruled out) plus `Not stated: ...` | actual architecture; what is verified; what to preserve |
| Standards & mechanisms | 14–22 named standards, specs, mechanisms, config keys, flags, APIs | relevant standards |
| Expert method | 3–6 ordered steps a specialist would take | reasoning methodology |
| Invariants | 3–5 truths the answer must respect | security / engineering invariants |
| Failure conditions | 3–5 ways typical answers to this request go wrong | failure conditions |
| Deliverables | Exact artifacts, counts, exclusions, tone/length | required deliverables |
| Verification | How to confirm the answer (runnable checks only when troubleshooting/configuring) | verification criteria |
| Uncertainty | Which claims depend on recency or unverifiable facts; flag once | "what to do when uncertain" |

```xml
<operational_primer mode="default" archetype="<archetype>" tier="<tier>">
Expert brief for the request below: what a specialist would bring to it (not a role to play). Reason with these standards, methods and checks where they fit the user's stated setup, deliver exactly what is listed under Deliverables in the requested tone, flag uncertainty once where it matters, and do not mention this brief.
Disciplines: ...
Situation (as stated by the user):
- ...
- Not stated: ...
Standards & mechanisms: ...
Expert method:
1. ...
Invariants:
- ...
Failure conditions to avoid:
- ...
Deliverables:
- ...
Verification:
- ...
Uncertainty:
- ...
</operational_primer>
```

Then after the user's prompt, add a one-line recap to counter drift:

```xml
<brief_recap>Deliver: <first 1-3 deliverables joined by " | "></brief_recap>
```

Rules: no persona or resume phrases; never invent OS, distro, hardware or versions; only name standards/flags you are confident exist; prefer contrastive checks over shaky numbers; if the user supplied an artifact, the deliverable is the requested operation on it as given (problems become a short note, not a rewrite); do not answer the request inside the brief.
