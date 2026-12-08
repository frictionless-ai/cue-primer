# Blind Domain Context Primer Specification (v2.0)

This reference defines dynamic `<context_primer>` generation for both configured CLI backends and host-agent synthesis (`backend: "agent"`).

## Core Rules

1. Separate the domain topic from prompt specifics. Never read or repeat variable names, key ranges, line numbers, URLs, or concrete bug answers inside the primer.
2. Keep the text strictly declarative. Never include imperative commands (`must`, `never`, `do not`, `ensure`, `avoid`, `deliver`, `100%`, `TODO`).
3. Keep the tone plain and practical (45 to 75 words total across 3 sentences, zero em dashes, zero academic jargon stacking).
4. Do not suggest optional third-party libraries or extra UI widgets unless they belong to the domain topic itself.

## Output Layout (`mode="default"`)

```xml
<context_primer>
Context: <4 to 10 word general domain topic>.
Standard practice covers <core protocols, built-in APIs, or mechanisms>. Common pitfalls include <2 to 3 frequent mistakes or false assumptions>. A sound solution <what holds true when a solution in this domain works>.
</context_primer>
```

When `--session <id>` is active on turn 2 or later, append `Session notes (turn N):` inside `<context_primer>`:

```text
Session notes (turn N):
- Standing constraints: <active user exclusions>
- Setup facts: <preserved environment details>
- Verified so far: <confirmed empirical measurements>
- Needs reconsideration: <invalidated assumptions from latest turn>
```

## Custom Instructions (`mode="custom"`)

When `--how` or `[primer: ...]` is passed, follow the caller's structure while keeping the text strictly domain-level, declarative, and free of task spoilers or em dashes.
