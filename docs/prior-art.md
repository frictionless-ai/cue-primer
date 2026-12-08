# Prior Art & Theoretical Grounding

## 1. Origin Thesis

`prompt-primer` operationalizes the argument in `u/th3w1zard1`'s Reddit post:
**"Stop telling LLMs who to pretend to be. Tell them what you actually expect."**
([r/PromptEngineering](https://www.reddit.com/r/PromptEngineering/comments/1yc97i3/stop_telling_llms_who_to_pretend_to_be_tell_them/) | [r/LocalLLM](https://www.reddit.com/r/LocalLLM/comments/1yd5kn3/stop_telling_llms_who_to_pretend_to_be_tell_them/))

Key points from that thesis:
1. Prepending a persona (*"You are a principal distributed systems architect with 20 years of experience..."*) steers tone and vocabulary, not core capability.
2. Sounding authoritative is not the same as enforcing technical invariants—persona-primed models frequently produce confident, jargon-filled but flawed designs.
3. Static system-prompt personas dilute over long multi-turn contexts.
4. Replacing roleplay fluff with explicit domain standards, operational invariants, failure conditions, and verification criteria (e.g., `Argon2id` for password storage, `idempotency` for distributed requests, `RACI` for ownership) gives the model concrete anchors in every turn.

## 2. Mechanistic & Academic Foundations (arXiv & Hugging Face Consensus, 2021–2026)

- **Personas Do Not Improve Objective Performance** (Zheng et al., EMNLP 2024, `arXiv:2311.10054`; *Prompting Science Report 4*, Dec 2025; *When Does Persona Prompting Actually Help?*, May 2026): Across 162 roles, GPQA Diamond, and MMLU-Pro, expert persona prefixes fail to improve factual accuracy and trade away clarity for perceived stylistic authority.
- **Implicit MLP Weight Updates from In-Context Tokens** (Geva et al., 2021; *Learning without training: The implicit dynamics of in-context learning*, arXiv 2025/2026): Self-attention + MLP transforms context tokens into an implicit low-rank weight update $\Delta W_{\text{MLP}}$ without gradient steps—meaning low-information fluff injects interference, whereas orthogonal high-IC domain subspaces yield clean signal-to-noise.
- **Self-Discover Dynamic Reasoning Structures** (Zhou et al., NeurIPS 2024, `arXiv:2402.03620`): Dynamically selecting and adapting atomic reasoning modules (`prompt_primer/reasoning_modules.py`) into a task-specific blueprint outperforms rigid Chain-of-Thought across diverse domains.
- **Step-Back Abstraction** (Zheng et al., ICLR 2024, `arXiv:2310.06117`): Abstracting governing first principles (`FIRST_PRINCIPLES`) before concrete execution grounds downstream reasoning.
- **Chain-of-Verification (CoVe)** (Dhuliawala et al., ACL 2024, `arXiv:2309.11495`) & **Bookended Recency Anchoring** (Liu et al., TACL 2024 *Lost in the Middle*; Chroma *Context Rot* 2025): Synthesizing falsifiable pre-flight verification probes (`VERIFICATION_PROBES`) and bookending them in `<verification_anchor>` after `<user_request>` catches hallucinations and prevents long-context constraint decay.
- **Adaptive Priming Density** (*Revisiting LLMs as Context Engineers*, arXiv Nov 2026): Calibrating priming regimes (`micro` / `standard` / `deep`) by task entropy prevents over-priming surgical asks while giving complex multi-constraint tasks full depth.

## 3. Existing Open-Source Tooling & Where `prompt-primer` Differs

| Tool / Pattern | Mechanism | Typical Overhead | Persona / Rewrite? | Gap Addressed by `prompt-primer` |
| :--- | :--- | :--- | :--- | :--- |
| **`severity1/claude-code-prompt-improver`** / **`GaZmagik/claude-prompt-improver`** | `UserPromptSubmit` hook injecting structured templates + git/LSP metadata | 150–400+ tokens | Often injects Staff Architect persona or multi-paragraph instructions | Verbose; shifts tone and bloats short tasks |
| **`linshenkx/prompt-optimizer`** / **Cursor `beforeSubmitPrompt` enhancers** | Rewrites user draft into a full multi-section specification | 200–500 tokens | Full prompt rewrite (can alter user intent/scope) | Too heavy for casual turns; alters requested scope/brevity |
| **`frictionless-ai/mission-runtime`** | Compiles casual prompt into execution spec & delegates to subagents | Multi-turn subagent orchestration | Replaces direct reply loop with specialist delegation | Built for heavy multi-step missions, not lightweight per-turn priming |
| **`prompt-primer` (this project)** | Explicit opt-in `/prompt-primer` skill + dynamic knowledge-graph `SPEAR` v0.9 compiler + optional `[primer: ...]` / `--how` custom primer-authoring argument | **0 tokens** until explicitly invoked; **~320–480 tokens** of dense multi-axis specialist methodology, cross-clause invariants & MLP primitives when invoked | **Zero persona, zero raw-prompt rewrite** — prepends `<operational_primer>` preserving verbatim user prompt & exclusions | Fires orthogonal low-level MLP circuits, 2-hop Wikipedia/WordNet PageRank domain concepts, contrastive boundary checks, and user sub-question contract on demand |
