# Architecture

```text
User Prompt (stdin JSON from Claude / Gemini / Antigravity / Codex / Cursor)
   │
   ▼
[1] skip_gate.should_skip()
   ├─ Empty, `!raw` / `[no-cues]`, `/slash`, acks ("thanks", "lgtm"),
   │  mechanical CLI ("git status"), trivial math/conversions,
   │  creative micro-prompts, or already-dense technical specs
   └─► Return {} immediately (~0.1 ms, zero interference)
   │
   ▼
[2] workspace.detect_stack(cwd)          (<2 ms, top-level manifest scan)
   │
   ▼
[3] cache.CueCache.get()                 (bounded 512-entry atomic JSON cache)
   │
   ▼ (cache miss)
[4] backends.generate_raw_cues()
   ├─ Default: local Ollama (`qwen2.5:1.5b` or `0.5b`, proxy-bypassed on loopback)
   ├─ Also supports: `openai-compat` (llama-server/LM Studio/vLLM), `anthropic`, `gemini`, `claude-cli`, `offline`
   └─ On error/timeout ──► fallback to `lexicon.retrieve_cues()` (50+ curated domains)
   │
   ▼
[5] sanitizer.sanitize_cues()
   ├─ Strips `<think>`, markdown, labels
   ├─ Enforces persona/fluff banlist ("you are", "expert", "best practices", ...)
   ├─ Deduplicates tokens already present in user prompt
   └─ Enforces hard budget: <= max_cues (8) and <= max_tokens (28)
   │
   ▼
[6] format_injected_context() ──► Host-specific stdout JSON (always exits 0, fail-open)
```

## Design Guarantees

1. **Zero external runtime dependencies**: Pure Python 3 standard library (`urllib`, `json`, `re`, `pathlib`).
2. **Fail-open**: Any exception, timeout, or unreachable backend either falls back to the offline lexicon or returns `{}` with exit code `0` so the user's coding agent is never blocked.
3. **Loopback proxy-bypass**: Local HTTP calls (`localhost`, `127.0.0.1`, `::1`) explicitly bypass `HTTP_PROXY`/`HTTPS_PROXY` environment variables.
4. **Antigravity multi-step deduplication**: Because Antigravity fires `PreInvocation` before each model step in a tool loop, `cue-primer` tracks the last prompt hash per `conversationId` and injects cues only on the first invocation for each new user message.
