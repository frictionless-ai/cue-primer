# Prior Art & Theoretical Grounding

## 1. Origin Thesis

`cue-primer` operationalizes the argument in `u/th3w1zard1`'s Reddit post:
**"Stop telling LLMs who to pretend to be. Tell them what you actually expect."**
([r/PromptEngineering](https://www.reddit.com/r/PromptEngineering/comments/1yc97i3/stop_telling_llms_who_to_pretend_to_be_tell_them/) | [r/LocalLLM](https://www.reddit.com/r/LocalLLM/comments/1yd5kn3/stop_telling_llms_who_to_pretend_to_be_tell_them/))

Key points from that thesis:
1. Prepending a persona (*"You are a principal distributed systems architect with 20 years of experience..."*) steers tone and vocabulary, not core capability.
2. Sounding authoritative is not the same as enforcing technical invariants—persona-primed models frequently produce confident, jargon-filled but flawed designs.
3. Static system-prompt personas dilute over long multi-turn contexts.
4. Replacing roleplay fluff with explicit domain standards, operational invariants, failure conditions, and verification criteria (e.g., `Argon2id` for password storage, `idempotency` for distributed requests, `RACI` for ownership) gives the model concrete anchors in every turn.

## 2. Mechanistic & Academic Foundations

- **MLPs as Key–Value Memories** (Geva et al., 2021): Transformer feed-forward (MLP) layers store factual associations and domain patterns keyed by specific contextual triggers. Precise domain terms act as higher-specificity keys than generic job titles.
- **Relative Attention Invariance** (Petrov et al., ICLR 2024): Prepending prefix tokens can preserve relative attention relationships among existing content tokens in early layers while altering prefix attention allocation—explaining why generic persona prefixes do not create new reasoning primitives.
- **Step-Back Prompting** (Zheng et al., 2023) & **Rephrase and Respond** (Deng et al., 2023): Abstracting underlying principles or clarifying underspecified queries improves accuracy, though doing so inline adds heavy token overhead per turn.

## 3. Existing Open-Source Tooling & Where `cue-primer` Differs

| Tool / Pattern | Mechanism | Typical Overhead | Persona / Rewrite? | Gap Addressed by `cue-primer` |
| :--- | :--- | :--- | :--- | :--- |
| **`severity1/claude-code-prompt-improver`** / **`GaZmagik/claude-prompt-improver`** | `UserPromptSubmit` hook injecting structured templates + git/LSP metadata | 150–400+ tokens | Often injects Staff Architect persona or multi-paragraph instructions | Verbose; shifts tone and bloats short tasks |
| **`linshenkx/prompt-optimizer`** / **Cursor `beforeSubmitPrompt` enhancers** | Rewrites user draft into a full multi-section specification | 200–500 tokens | Full prompt rewrite (can alter user intent/scope) | Too heavy for casual turns; alters requested scope/brevity |
| **`frictionless-ai/mission-runtime`** | Compiles casual prompt into execution spec & delegates to subagents | Multi-turn subagent orchestration | Replaces direct reply loop with specialist delegation | Built for heavy multi-step missions, not lightweight per-turn priming |
| **`cue-primer` (this project)** | Per-turn hook + skip-gate + local model/lexicon extractor + sanitizer | **0 tokens** (skipped) or **~12–28 cue tokens** | **Zero persona, zero rewrite** — appends terse domain standards/invariants only | Preserves typical behavior & brevity while firing high-signal domain cues on lazy prompts |
