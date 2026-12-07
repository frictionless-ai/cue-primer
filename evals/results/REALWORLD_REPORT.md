# Real-World 16-Prompt 3-Way Evaluation Report

- **Extractor:** `ollama` (`qwen2.5:1.5b`, `hybrid_lexicon=True`)
- **Prompts:** 16 real-world developer/founder/everyday prompts (pasted buggy Java/TS/SQL/Python/JS/Dockerfile code, architecture tradeoffs, RAG debugging, SaaS pricing, client email, blameless postmortem, plus 3 everyday controls).
- **Full verbatim prompts & responses:** see [REALWORLD_TRANSCRIPTS.md](REALWORLD_TRANSCRIPTS.md).

## Summary Table

| Metric | `cue-primer ON` | `Expert Persona` | `Baseline OFF` |
| :--- | :---: | :---: | :---: |
| **Canonical Invariant Hit Rate (13 Real-World Tasks)** | **98.5%** (64/65) | 98.5% (64/65) | 95.4% (62/65) |
| Blind Judge: Invariant Rigor (13 Tasks, /5) | **4** | 4.31 | 3.69 |
| Blind Judge: Actionability (13 Tasks, /5) | **3.77** | 4.23 | 4.23 |
| Blind Judge: Scope Fidelity (All 16, /5) | **3.06** | 3.25 | 4.06 |
| Blind Judge Wins (13 Tasks / All 16) | **3 / 5** | 7 / 7 | 3 / 4 |
| Mean Words (Length Ratio vs Baseline) | **538.9 (1.26x)** | 518 (1.3x) | 435.9 (1.00x) |

## Per-Prompt Breakdown

| ID | Category | Source | Cues Injected (tok) | ON Hits | Persona Hits | OFF Hits | Blind Winner |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| `RW01_spring_npe` | `1_debugging` | `hybrid:ollama+lexicon` | input schema validation, RFC 9457 errors, idempotent PUT/DELETE, pagination cursor, status code semantics, lowercase, uppercase, validation (22t) | 4/5 | 5/5 | 4/5 | `baseline_off` |
| `RW02_react_race_search` | `1_debugging` | `hybrid:ollama+lexicon` | parameterized query, prefix/trigram index, keyset pagination, debounce/abort, result cap, state (14t) | 5/5 | 5/5 | 5/5 | `baseline_off` |
| `RW03_sql_deadlock_checkout` | `1_debugging` | `hybrid:ollama+lexicon` | EXPLAIN ANALYZE, composite index, sargable predicates, N+1 elimination, keyset pagination, isolation level is serializable, isolation level is snapshot (24t) | 5/5 | 5/5 | 4/5 | `expert_persona` |
| `RW04_fastapi_blocking` | `1_debugging` | `hybrid:ollama+lexicon` | vectorized operations, bounded worker pool, pydantic strict validation, generator streaming, circuit breaker, throttle limit, downstream caching, upstream rate limiting (26t) | 5/5 | 4/5 | 4/5 | `cue_primer_on` |
| `RW05_express_webhook_review` | `2_code_review` | `hybrid:ollama+lexicon` | HMAC signature verify, raw-body hash, timestamp tolerance, idempotency key, fast 2xx ack, error handling, event validation, stripe secret check (26t) | 5/5 | 5/5 | 5/5 | `baseline_off` |
| `RW06_dockerfile_review` | `2_code_review` | `hybrid:ollama+lexicon` | vectorized operations, bounded worker pool, pydantic strict validation, generator streaming (14t) | 5/5 | 5/5 | 5/5 | `cue_primer_on` |
| `RW07_jwt_auth_review` | `2_code_review` | `hybrid:ollama+lexicon` | alg pinning, exp/nbf/aud verify, key rotation/JWKS, short-lived access, refresh rotation, token validation, 40 (18t) | 5/5 | 5/5 | 5/5 | `expert_persona` |
| `RW08_monolith_payment_refactor` | `3_architecture` | `hybrid:ollama+lexicon` | HMAC signature verify, raw-body hash, timestamp tolerance, idempotency key, fast 2xx ack, extract, replace, isolate (20t) | 5/5 | 5/5 | 5/5 | `expert_persona` |
| `RW09_aws_to_gcp_migration` | `3_architecture` | `hybrid:ollama+lexicon` | expand-and-contract, zero-downtime DDL, lock_timeout, batched backfill, nullable before NOT NULL, pricing comparison, cost optimization, migration risk (22t) | 5/5 | 5/5 | 5/5 | `expert_persona` |
| `RW10_rag_hallucination` | `3_architecture` | `hybrid:ollama+lexicon` | chunk overlap/boundaries, hybrid BM25+vector, metadata filtering, cross-encoder rerank, citation grounding, chunk size (16t) | 5/5 | 5/5 | 5/5 | `expert_persona` |
| `RW11_saas_pricing_stress_test` | `4_business_writing` | `hybrid:ollama+lexicon` | value metric alignment, usage-based fences, anchor tier framing, annual discount math, upgrade triggers, pricing misalignment, seat count ambiguity (24t) | 5/5 | 5/5 | 5/5 | `expert_persona` |
| `RW12_client_followup_email` | `4_business_writing` | `ollama` | SKIPPED (no_cues) | 5/5 | 5/5 | 5/5 | `cue_primer_on` |
| `RW13_postmortem_draft` | `4_business_writing` | `hybrid:ollama+lexicon` | blameless timeline, customer impact, TTD/TTR metrics, 5-whys root cause, contributing factors, root cause analysis, rollback script, alert query fix (26t) | 5/5 | 5/5 | 5/5 | `expert_persona` |
| `RW14_regex_explain` | `5_negative_ctrl` | `hybrid:ollama+lexicon` | ReDoS catastrophic-backtrack, anchored boundaries, non-greedy quantifiers, unicode flags, malformed input tests, regex validation, line-by-line check, character set (23t) | 419w | 302w | 210w | `baseline_off` |
| `RW15_breakeven_math` | `5_negative_ctrl` | `hybrid:ollama+lexicon` | liability cap, indemnification scope, auto-renewal notice, IP ownership, data DPA/residency, RPO/RTO targets, automated restore drill, immutable off-region copy (24t) | 89w | 138w | 56w | `cue_primer_on` |
| `RW16_git_status` | `5_negative_ctrl` | `skip` | SKIPPED (mechanical_cli) | 79w | 133w | 75w | `cue_primer_on` |
