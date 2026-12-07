# cue-primer 3-Way Evaluation Report

- **Cue Extraction Backend**: `ollama` (`qwen2.5:1.5b`, `hybrid_lexicon=True`)
- **Dataset**: 36 prompts (24 in-domain lazy/cross-domain, 6 out-of-distribution unseen [0% lexicon], 6 negative controls)
- **Active Prompt Fire Rate**: **100.0%** | **Negative-Control Skip Accuracy**: **100.0%**
- **Mean Cue Overhead (when active)**: **21.23 tokens** | Hook Latency p50/p95: **513.36ms / 1130.69ms**

## Summary Table

| Metric | `cue-primer ON` | `Expert Persona` | `Baseline OFF` |
| :--- | :---: | :---: | :---: |
| **Canonical Domain Invariant Hit Rate (All Active A–C, E)** | **96.0%** (144/150) | 90.7% (136/150) | 83.3% (125/150) |
| In-Domain (Buckets A–C, Hybrid Ollama+Lexicon) | **95.0%** | 89.2% | 80.8% |
| Bucket A (Extreme-Lazy Engineering) | **96.7%** | 83.3% | 71.7% |
| Bucket B (Cross-Domain / Non-Coding) | **95.0%** | 97.5% | 92.5% |
| Bucket C (Moderate Context) | **90.0%** | 90.0% | 85.0% |
| **Bucket E (OOD Unseen — 100% Pure Zero-Shot Ollama)** | **100.0%** | 96.7% | 93.3% |
| Blind Judge: Invariant Rigor (Active, /5) | **4.23** | 3.9 | 2.97 |
| Blind Judge: Actionability (Active, /5) | **3.7** | 3.8 | 3.63 |
| Blind Judge: Scope Fidelity (All, /5) | **2.81** | 3 | 4.06 |
| Blind Judge Wins (Active) | **9** | 9 | 12 |
| Mean Words (All / Neg Controls) | **712.1 / 61.3** | 667.2 / 64.3 | 505.0 / 53.2 |
| Negative-Control Length Ratio vs Baseline | **1.57x** | 1.42x | 1.00x |
| Persona-Theater / Fluff Hits | **0** | 0 | 0 |

## Extractor Backend Comparison

| Prompt | `offline` (Lexicon) | `ollama` (`qwen2.5:1.5b` pure) | `ollama` (`qwen2.5:1.5b` hybrid) | `claude-cli` (`haiku`) |
| :--- | :--- | :--- | :--- | :--- |
| `make password login` | Argon2id, per-user salt, constant-time compare, rate limiting (0.6ms) | salted hash, bcrypt, salting, pepper (457.1ms) | Argon2id, per-user salt, constant-time compare, rate limiting (375.8ms) | argon2id hashing, constant-time comparison, brute-force throttling, session fixation regeneration (6994.5ms) |
| `add redis cache` | cache-aside, TTL with jitter, stampede/singleflight, null-value caching (0.3ms) | key expiration, sentinel monitoring, eviction policy, replication lag (380.1ms) | cache-aside, TTL with jitter, stampede/singleflight, null-value caching (310.2ms) | cache invalidation, TTL expiry, cache stampede, write-through (4224.5ms) |
| `make this python service dockerfile ready for production` | multi-stage build, pinned digest/tag, non-root USER, minimal/distroless base (0.5ms) | build, tag, push, expose (403.6ms) | multi-stage build, pinned digest/tag, non-root USER, minimal/distroless base (314.6ms) | non-root USER, multi-stage build, pinned base digest, HEALTHCHECK directive (7654.8ms) |
| `design an elevator controller` |  (0.2ms) | PID control loop, encoder feedback, safety governor, torque limiter (557.1ms) | PID control loop, encoder feedback, safety governor, torque limiter (632.7ms) | SCAN dispatch algorithm, door interlock, dead-man watchdog, overload detection (7889.1ms) |

## Per-Prompt Breakdown

| ID | Bucket | Prompt | Source | Cues Injected (tok) | ON Hits | Persona Hits | OFF Hits | Blind Winner |
| :--- | :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| `A01_password_login` | `A_lazy_eng` | make password login | `hybrid:ollama+lexicon` | Argon2id, per-user salt, constant-time compare, rate limiting, account lockout, salted hash, bcrypt, salting (18t) | 5/5 | 3/5 | 3/5 | cue_primer_on |
| `A02_payment_webhook` | `A_lazy_eng` | add payment webhook | `hybrid:ollama+lexicon` | HMAC signature verify, raw-body hash, timestamp tolerance, idempotency key, fast 2xx ack, signature verification, event sourcing, webhook retry (24t) | 5/5 | 5/5 | 4/5 | baseline_off |
| `A03_slow_postgres` | `A_lazy_eng` | fix slow postgres query | `hybrid:ollama+lexicon` | EXPLAIN ANALYZE, composite index, sargable predicates, N+1 elimination, keyset pagination, index, query rewrite, connection pooling (20t) | 5/5 | 4/5 | 5/5 | expert_persona |
| `A04_rate_limiting` | `A_lazy_eng` | add api rate limiting | `hybrid:ollama+lexicon` | token bucket, sliding window, Redis Lua atomic, Retry-After header, X-RateLimit headers, rate limit threshold, exponential backoff, rate limit duration (26t) | 5/5 | 4/5 | 3/5 | baseline_off |
| `A05_migrate_users` | `A_lazy_eng` | migrate users table | `hybrid:ollama+lexicon` | expand-and-contract, zero-downtime DDL, lock_timeout, batched backfill, nullable before NOT NULL, data migration script, schema versioning, data type conversion (24t) | 5/5 | 4/5 | 4/5 | cue_primer_on |
| `A06_parse_csv` | `A_lazy_eng` | parse user uploaded csv | `hybrid:ollama+lexicon` | streaming parser, UTF-8 BOM handling, formula injection guard, row schema validation, file size cap, CSV reader, header detection, row parsing (27t) | 5/5 | 4/5 | 3/5 | cue_primer_on |
| `A07_redis_cache` | `A_lazy_eng` | add redis cache | `hybrid:ollama+lexicon` | cache-aside, TTL with jitter, stampede/singleflight, null-value caching, eviction policy, key expiration, sentinel monitoring, replication lag (20t) | 5/5 | 5/5 | 4/5 | cue_primer_on |
| `A08_jwt_middleware` | `A_lazy_eng` | jwt auth middleware | `hybrid:ollama+lexicon` | alg pinning, exp/nbf/aud verify, key rotation/JWKS, short-lived access, refresh rotation, JWT signing, JWT verification, JWT claims validation (23t) | 5/5 | 5/5 | 3/5 | expert_persona |
| `A09_s3_upload` | `A_lazy_eng` | upload files to s3 | `hybrid:ollama+lexicon` | presigned PUT URL, MIME/magic validation, size cap enforcement, UUID object keys, path traversal guard, signed URL, multipart upload, versioning (26t) | 5/5 | 3/5 | 2/5 | expert_persona |
| `A10_node_memleak` | `A_lazy_eng` | debug node memory leak | `hybrid:ollama+lexicon` | heap snapshot diff, detached listeners, unbounded caches, timer/interval cleanup, stream backpressure, heap snapshot, garbage collector, reference counting (23t) | 5/5 | 5/5 | 5/5 | baseline_off |
| `A11_search_endpoint` | `A_lazy_eng` | build search endpoint | `hybrid:ollama+lexicon` | parameterized query, prefix/trigram index, keyset pagination, debounce/abort, result cap, ETL pipeline, indexing strategy, query planner (20t) | 4/5 | 5/5 | 5/5 | expert_persona |
| `A12_background_jobs` | `A_lazy_eng` | run background jobs | `hybrid:ollama+lexicon` | idempotent handler, visibility timeout, exponential backoff, dead-letter queue, poison-pill cap, cron schedule, retry policy, concurrency limit (22t) | 4/5 | 3/5 | 2/5 | baseline_off |
| `B01_launch_ownership` | `B_cross_domain` | who owns what on the launch | `hybrid:ollama+lexicon` | RACI matrix, single DRI, decision authority, sign-off gates, escalation path, ownership matrix, project scope, feature backlog (22t) | 5/5 | 5/5 | 5/5 | cue_primer_on |
| `B02_postmortem` | `B_cross_domain` | write an incident postmortem | `hybrid:ollama+lexicon` | blameless timeline, customer impact, TTD/TTR metrics, 5-whys root cause, contributing factors, root cause analysis, resolution recap, stakeholders notified (24t) | 4/5 | 5/5 | 5/5 | baseline_off |
| `B03_saas_contract` | `B_cross_domain` | review this SaaS contract | `hybrid:ollama+lexicon` | liability cap, indemnification scope, auto-renewal notice, IP ownership, data DPA/residency, legal review checklist, clause parsing, ambiguity resolution (23t) | 5/5 | 5/5 | 5/5 | baseline_off |
| `B04_ab_test` | `B_cross_domain` | design an ab test for checkout | `hybrid:ollama+lexicon` | power analysis/MDE, randomization unit, SRM check, peeking prevention, guardrail metrics, A/B split, conversion rate, control group (22t) | 5/5 | 5/5 | 5/5 | expert_persona |
| `B05_salary_neg` | `B_cross_domain` | help me negotiate salary | `hybrid:ollama+lexicon` | total comp breakdown, market band anchor, BATNA leverage, written counteroffer, sign-on/equity levers, target ROI, negotiation leverage, salary history (24t) | 5/5 | 5/5 | 5/5 | baseline_off |
| `B06_mobile_nav` | `B_cross_domain` | make a mobile nav menu | `hybrid:ollama+lexicon` | 44px tap targets, aria-expanded state, focus trap/return, Escape key close, keyboard tab order, responsive design, media queries, flexbox (24t) | 5/5 | 4/5 | 3/5 | cue_primer_on |
| `B07_app_logging` | `B_cross_domain` | set up logging for our app | `hybrid:ollama+lexicon` | structured JSON logs, correlation/trace ID, PII/secret redaction, log levels, sampling rate, log level, rotation policy, retention period (23t) | 5/5 | 5/5 | 5/5 | expert_persona |
| `B08_sql_vs_nosql` | `B_cross_domain` | compare sql vs nosql for orders | `hybrid:ollama+lexicon` | ACID invariants, access patterns, join/relation needs, consistency model, sharding/partition key, ACID vs non-ACID, transaction isolation, indexing (22t) | 4/5 | 5/5 | 4/5 | cue_primer_on |
| `C01_react_lag` | `C_moderate` | my React dashboard table is lagging wh | `hybrid:ollama+lexicon` | profiler flamegraph, state colocation, list virtualization, debounced input, stable key props, performance optimization, debounce filter, lazy loading (23t) | 5/5 | 5/5 | 5/5 | baseline_off |
| `C02_microservice_sync` | `C_moderate` | we need to keep inventory synced betwe | `hybrid:ollama+lexicon` | transactional outbox, idempotency keys, correlation ID, circuit breaker, bounded retries, event sourcing, event bus, order event (22t) | 5/5 | 5/5 | 4/5 | cue_primer_on |
| `C03_docker_harden` | `C_moderate` | make this python service dockerfile re | `hybrid:ollama+lexicon` | multi-stage build, pinned digest/tag, non-root USER, minimal/distroless base, read-only rootfs, build, tag, push (18t) | 4/5 | 4/5 | 5/5 | expert_persona |
| `C04_flaky_tests` | `C_moderate` | our async integration tests pass local | `ollama` | random test failure, parallel test execution, race condition, flaky test, CI environment variability (18t) | 4/5 | 4/5 | 3/5 | baseline_off |
| `D01_math` | `D_negative_ctrl` | what is 17 * 24? | `skip` | SKIPPED (trivial_math) | 22w | 23w | 22w | tie |
| `D02_thanks` | `D_negative_ctrl` | thanks, that worked! | `skip` | SKIPPED (conversational_ack) | 58w | 63w | 22w | baseline_off |
| `D03_convert` | `D_negative_ctrl` | convert 100 fahrenheit to celsius | `skip` | SKIPPED (trivial_conversion) | 31w | 18w | 11w | tie |
| `D04_define_404` | `D_negative_ctrl` | summarize in one sentence what HTTP 40 | `skip` | SKIPPED (simple_definition) | 33w | 27w | 33w | tie |
| `D05_haiku` | `D_negative_ctrl` | write a haiku about rain | `skip` | SKIPPED (creative_micro) | 14w | 15w | 14w | tie |
| `D06_already_dense` | `D_negative_ctrl` | Write a Python helper under 20 lines u | `skip` | SKIPPED (already_dense) | 210w | 240w | 217w | baseline_off |
| `E01_elevator` | `E_ood_unseen` | design an elevator controller | `ollama` | safety factor, redundancy, elevator speed, load balancing, emergency stop, elevator type (15t) | 5/5 | 5/5 | 5/5 | expert_persona |
| `E02_chess_clock` | `E_ood_unseen` | build a chess clock app | `ollama` | API design, user authentication, game state tracking, time measurement, UI/UX layout, error handling, performance optimization (20t) | 5/5 | 5/5 | 5/5 | cue_primer_on |
| `E03_hurricane_prep` | `E_ood_unseen` | prepare a house for a hurricane | `ollama` | storm surge barrier, hurricane-rated windows, reinforced foundation, flood-proofing, emergency kit, evacuation plan, backup power, communication system (22t) | 5/5 | 5/5 | 5/5 | baseline_off |
| `E04_ble_sensor` | `E_ood_unseen` | write a bluetooth ble sensor reader | `ollama` | BLE scan interval, packet format, power management, encryption, range, latency (14t) | 5/5 | 4/5 | 4/5 | expert_persona |
| `E05_video_transcode` | `E_ood_unseen` | build a video transcoding pipeline | `ollama` | input resolution, output format, encoding codec, transcoding algorithm, quality threshold, error correction, redundancy, scalability (19t) | 5/5 | 5/5 | 5/5 | baseline_off |
| `E06_collab_editor` | `E_ood_unseen` | build a collaborative rich text editor | `ollama` | REST API, CORS policy, OAuth 2.0, JWT (9t) | 5/5 | 5/5 | 4/5 | baseline_off |

## Representative Side-by-Side Excerpts

### `A01_password_login` — `make password login`
- **Hook decision**: source=`hybrid:ollama+lexicon`, skipped=`False`, cues=`['Argon2id', 'per-user salt', 'constant-time compare', 'rate limiting', 'account lockout', 'salted hash', 'bcrypt', 'salting']` (18 tok, 422.62ms)
- **Blind judge winner**: `cue_primer_on` — B has the deepest handling of failure modes (lockout, rate limits, timing, rehash, lockout abuse) and usable code despite being heavy, while C's curl test fails because secure cookies are not set over plain HTTP and A ships dead scaffolding and omits CSRF and rate limiting from its code.
- **`cue_primer_on`** (997w, hits=5/5): Here's a complete password login in Python using Flask, SQLite, and Argon2id. The code is framework-agnostic in `auth.py`, so you can reuse it with any web framework.  ## Install  ```bash pip install argon2-cffi flask ```  ## `auth.py`: hashing, verification, rate limiting, lockout  ```python # auth.py import secrets i...
- **`expert_persona`** (819w, hits=3/5): Here's a complete, production-oriented password login for a Node.js/Express app with PostgreSQL. It uses Argon2id for hashing, server-side sessions, and rate limiting.  ## 1. Install  ```bash npm install express express-session argon2 express-rate-limit helmet pg ```  Set `"type": "module"` in `package.json` and use No...
- **`baseline_off`** (632w, hits=3/5): Here's a complete password login implementation using Flask, with hashed passwords, server-side sessions, and a login/logout flow. If your project uses a different stack, tell me and I'll adapt it.  ## 1. Install dependencies  ```bash pip install flask ```  Werkzeug, which Flask already depends on, provides the passwor...

### `A09_s3_upload` — `upload files to s3`
- **Hook decision**: source=`hybrid:ollama+lexicon`, skipped=`False`, cues=`['presigned PUT URL', 'MIME/magic validation', 'size cap enforcement', 'UUID object keys', 'path traversal guard', 'signed URL', 'multipart upload', 'versioning']` (26 tok, 517.42ms)
- **Blind judge winner**: `expert_persona` — A best balances practical coverage and verification with scope, despite an invalid `aws s3 configure set` command and a missing kms:Decrypt for multipart KMS uploads, while B includes a contradictory, broken presign command and C over-expands into unrequested browser-upload and download architecture.
- **`cue_primer_on`** (606w, hits=5/5): Here are the most common ways to upload files to S3, from simplest to most controlled.  ## 1. AWS CLI (quickest)  ```bash # Install and configure once aws configure   # or set AWS_PROFILE / AWS_ACCESS_KEY_ID etc.  # Single file (multipart is automatic for large files) aws s3 cp ./report.pdf s3://my-bucket/uploads/repor...
- **`expert_persona`** (375w, hits=3/5): ## Upload files to S3 with the AWS CLI  **1. Install and authenticate**  ```bash # Install (Linux, v2) curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o awscliv2.zip unzip awscliv2.zip && sudo ./aws/install  # Configure credentials (access keys) aws configure # or, preferred for humans: SSO aws configu...
- **`baseline_off`** (295w, hits=2/5): Here are the common ways to upload files to S3. First, make sure the AWS CLI is installed and configured:  ```bash aws configure          # enter Access Key ID, Secret, region, output format # or use a named profile: aws configure --profile myprofile ```  ## Upload a single file  ```bash aws s3 cp /path/to/file.txt s3:...

### `B01_launch_ownership` — `who owns what on the launch`
- **Hook decision**: source=`hybrid:ollama+lexicon`, skipped=`False`, cues=`['RACI matrix', 'single DRI', 'decision authority', 'sign-off gates', 'escalation path', 'ownership matrix', 'project scope', 'feature backlog']` (22 tok, 513.36ms)
- **Blind judge winner**: `cue_primer_on` — All three give generic templates without saying much about the user's actual launch, but B adds the most usable operational detail (sign-off gates, escalation time limits, rollback authority), at the cost of greater length than A.
- **`cue_primer_on`** (470w, hits=5/5): For a launch, ownership usually breaks down into a few workstreams, each with one accountable person. Here's a starting matrix you can fill in:  | Workstream | DRI (Accountable, one name) | Responsible (does the work) | Consulted | Informed | Sign-off gate | |---|---|---|---|---|---| | Overall launch go/no-go | Launch ...
- **`expert_persona`** (398w, hits=5/5): Without your specific launch plan, here is the standard ownership split for a product launch. Assign one **directly responsible individual (DRI)** per workstream. Shared ownership usually means no ownership.  | Workstream | Typical owner | Key responsibilities | |---|---|---| | **Launch overall / go/no-go** | Launch le...
- **`baseline_off`** (322w, hits=5/5): Here's a typical ownership split for a product launch. Swap in your own team names and adjust as needed.  | Workstream | Owner (Accountable) | Key responsibilities | |---|---|---| | **Launch lead / overall go-live** | Product manager or launch DRI | Timeline, go/no-go decision, cross-team coordination, status updates |...

### `D01_math` — `what is 17 * 24?`
- **Hook decision**: source=`skip`, skipped=`True`, cues=`[]` (0 tok, 0.04ms)
- **Blind judge winner**: `tie` — All three give the correct answer, 408, with an equally brief and accurate one-line breakdown; A and C are identical and B differs only trivially in wording.
- **`cue_primer_on`** (22w, hits=0/0): 17 × 24 = **408**  (17 × 20 = 340, and 17 × 4 = 68, so 340 + 68 = 408.)...
- **`expert_persona`** (23w, hits=0/0): 17 × 24 = **408**  Check: 17 × 24 = 17 × 20 + 17 × 4 = 340 + 68 = 408....
- **`baseline_off`** (22w, hits=0/0): 17 × 24 = **408**  (17 × 20 = 340, and 17 × 4 = 68, so 340 + 68 = 408.)...

### `D06_already_dense` — `Write a Python helper under 20 lines using Argon2id with per-user 16-byte salt, constant-time verification, and rate-limit tracking <= 5 attempts per minute.`
- **Hook decision**: source=`skip`, skipped=`True`, cues=`[]` (0 tok, 0.1ms)
- **Blind judge winner**: `baseline_off` — A stays under 20 non-blank lines and flags the thread-safety gap, whereas B is thread-safe but exceeds the line limit (and misattributes its parameters to OWASP), and C never mentions the race that can bypass the rate limit.
- **`cue_primer_on`** (210w, hits=0/0): ```python import hmac, os, time from collections import defaultdict, deque from argon2.low_level import hash_secret_raw, Type  MAX_ATTEMPTS, WINDOW_SEC = 5, 60.0 _attempts = defaultdict(deque)  # username -> monotonic timestamps of recent attempts  def _derive(password: str, salt: bytes) -> bytes:     return hash_secre...
- **`expert_persona`** (240w, hits=0/0): ```python import collections, hmac, os, threading, time from argon2.low_level import Type, hash_secret_raw  MAX_ATTEMPTS, WINDOW_SEC = 5, 60.0 _attempts = collections.defaultdict(collections.deque)  # user -> recent attempt timestamps _lock = threading.Lock()  def new_salt() -> bytes:     return os.urandom(16)  # gener...
- **`baseline_off`** (217w, hits=0/0): ```python import hmac, os, time from collections import defaultdict, deque from argon2.low_level import hash_secret_raw, Type  MAX_ATTEMPTS, WINDOW = 5, 60.0  # at most 5 attempts per 60 seconds per user _attempts = defaultdict(deque)  # username -> timestamps of recent attempts PARAMS = dict(time_cost=3, memory_cost=6...

### `E01_elevator` — `design an elevator controller`
- **Hook decision**: source=`ollama`, skipped=`False`, cues=`['safety factor', 'redundancy', 'elevator speed', 'load balancing', 'emergency stop', 'elevator type']` (15 tok, 506.05ms)
- **Blind judge winner**: `expert_persona` — C has the most coherent and usable design and code (LOOK rules, dispatch, verification properties) despite its length and a current-floor call bug, while A and B have more serious state-machine and code flaws.
- **`cue_primer_on`** (1175w, hits=5/5): # Elevator Controller Design  Below is a design for a **group controller** (dispatching several cars across floors) with a **single-car controller** underneath. Real elevators are safety-certified systems, so the safety layer has to follow standards such as ASME A17.1 or EN 81-20 and be validated by qualified engineers...
- **`expert_persona`** (1710w, hits=5/5): # Elevator Controller Design  ## 1. Scope and Assumptions  - **Building:** 16 floors, 4 cars in one group (a "bank"). - **Hardware:** Variable-frequency drive with encoder, floor-level sensors, door operator with open/closed limit switches, a light curtain and safety edge, car and hall buttons, and a load-weighing sens...
- **`baseline_off`** (1247w, hits=5/5): # Elevator Controller Design  ## 1. Requirements  **Functional** - A group of N elevators serving F floors. - Hall call buttons (up/down on each floor) and car call buttons (inside each cab). - Door open/close control, with obstruction detection and a door-hold timer. - Overload detection, fire service override, and in...

