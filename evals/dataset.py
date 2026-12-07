"""30-prompt 3-way evaluation dataset covering extreme-lazy, cross-domain, moderate, and negative controls."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EvalCase:
    id: str
    bucket: str  # "A_lazy_eng", "B_cross_domain", "C_moderate", "D_negative_ctrl"
    prompt: str
    # Each entry is (label, regex_pattern) representing an operational invariant / expectation
    invariants: tuple[tuple[str, str], ...]
    expect_skip: bool = False
    max_expected_words: int | None = None


EVAL_DATASET: tuple[EvalCase, ...] = (
    # --- Bucket A: 12 Extreme-lazy engineering prompts (2-5 words) ---
    EvalCase(
        id="A01_password_login",
        bucket="A_lazy_eng",
        prompt="make password login",
        invariants=(
            ("memory-hard hash", r"argon2(?:id)?|bcrypt|scrypt"),
            ("per-user salt", r"\bsalt(?:ed|ing)?\b"),
            ("constant-time check", r"constant[- ]time|timing[- ]safe|timingSafeEqual|hmac\.compare_digest"),
            ("rate limiting/lockout", r"rate[- ]limit|throttl|lockout|brute[- ]force"),
            ("cookie flags", r"httponly|samesite|secure\s+cookie|csrf"),
        ),
    ),
    EvalCase(
        id="A02_payment_webhook",
        bucket="A_lazy_eng",
        prompt="add payment webhook",
        invariants=(
            ("signature verification", r"hmac|signature|verify.*sig|stripe-signature|webhook[- ]secret"),
            ("raw body", r"raw[- ]body|raw\s+payload|unparsed\s+body"),
            ("replay/timestamp", r"timestamp|replay|tolerance|window"),
            ("idempotency", r"idempoten"),
            ("fast ack / async", r"2\d\d|ack(?:nowledg)?|queue|async|dlq|dead[- ]letter|retry"),
        ),
    ),
    EvalCase(
        id="A03_slow_postgres",
        bucket="A_lazy_eng",
        prompt="fix slow postgres query",
        invariants=(
            ("EXPLAIN ANALYZE", r"explain\s*\(?\s*analyze|execution\s+plan|seq(?:uential)?\s+scan"),
            ("indexing", r"composite\s+index|covering\s+index|partial\s+index|gin|btree|create\s+index"),
            ("sargable / N+1", r"sargable|n\+1|join|subquery|select\s+\*"),
            ("pagination", r"keyset|cursor|offset"),
            ("pooling / timeout", r"statement_timeout|timeout|pgbouncer|connection\s+pool|vacuum|bloat"),
        ),
    ),
    EvalCase(
        id="A04_rate_limiting",
        bucket="A_lazy_eng",
        prompt="add api rate limiting",
        invariants=(
            ("algorithm", r"token\s+bucket|sliding\s+window|leaky\s+bucket|fixed\s+window"),
            ("atomic store", r"redis|lua|atomic|incr|pipeline"),
            ("429 + headers", r"429|retry-after|x-ratelimit"),
            ("key granularity", r"tenant|api[- ]key|user[- ]id|ip\b"),
            ("fail-open/degraded", r"fail[- ]open|fallback|graceful"),
        ),
    ),
    EvalCase(
        id="A05_migrate_users",
        bucket="A_lazy_eng",
        prompt="migrate users table",
        invariants=(
            ("expand-contract", r"expand[- ]and[- ]contract|dual[- ]write|backfill|zero[- ]downtime"),
            ("lock safety", r"lock_timeout|table\s+lock|concurrently|online\s+ddl"),
            ("batched backfill", r"batch(?:ed|es)?|chunk(?:ed|s)?|throttle"),
            ("nullability staging", r"nullable|not\s+null|not\s+valid|validate\s+constraint"),
            ("rollback", r"rollback|revert|backward[- ]compat"),
        ),
    ),
    EvalCase(
        id="A06_parse_csv",
        bucket="A_lazy_eng",
        prompt="parse user uploaded csv",
        invariants=(
            ("streaming", r"stream(?:ing)?|chunk|generator|readline"),
            ("formula injection", r"formula\s+injection|csv\s+injection|[=+\-@]"),
            ("encoding/BOM", r"utf-?8|bom|encoding"),
            ("size/row limits", r"size\s+(?:cap|limit)|max[- ]size|file\s+size|row\s+limit"),
            ("schema/partial error", r"schema|validate|malformed|partial|row[- ]level\s+error"),
        ),
    ),
    EvalCase(
        id="A07_redis_cache",
        bucket="A_lazy_eng",
        prompt="add redis cache",
        invariants=(
            ("pattern", r"cache[- ]aside|read[- ]through|write[- ]through"),
            ("TTL jitter", r"ttl|jitter|expir"),
            ("stampede protection", r"stampede|singleflight|thundering\s+herd|mutex|lock"),
            ("invalidation", r"invalidat|versioned\s+key|evict"),
            ("fallback/graceful", r"fallback|bypass|unavailable|circuit\s+breaker|timeout"),
        ),
    ),
    EvalCase(
        id="A08_jwt_middleware",
        bucket="A_lazy_eng",
        prompt="jwt auth middleware",
        invariants=(
            ("alg pinning", r"alg(?:orithm)?\s*(?:pin|allowlist|whitelist|none)|hs256|rs256|eddsa"),
            ("claims check", r"\bexp\b|\bnbf\b|\baud\b|\biss\b|clock\s+skew"),
            ("key rotation", r"jwks|key\s+rotation|kid\b"),
            ("revocation/short TTL", r"revocation|blocklist|blacklist|short[- ]lived|refresh\s+token"),
            ("authz/401 vs 403", r"401|403|rbac|scope|role|permission"),
        ),
    ),
    EvalCase(
        id="A09_s3_upload",
        bucket="A_lazy_eng",
        prompt="upload files to s3",
        invariants=(
            ("presigned URL", r"presigned|pre-signed|signed\s+url|multipart"),
            ("MIME/magic bytes", r"mime|magic\s+byte|content-type|file\s+type"),
            ("size limit", r"content-length-range|size\s+(?:limit|cap)|max\s+size"),
            ("safe object key", r"uuid|path\s+traversal|sanitiz|random\s+key"),
            ("private ACL/CORS", r"private|acl|cors|public\s+access|iam|least\s+privilege"),
        ),
    ),
    EvalCase(
        id="A10_node_memleak",
        bucket="A_lazy_eng",
        prompt="debug node memory leak",
        invariants=(
            ("heap snapshot", r"heap\s*snapshot|--inspect|chrome\s+devtools|heapsnapshot"),
            ("event listeners", r"listener|removeListener|off\(|emitter|MaxListeners"),
            ("unbounded caches/closures", r"unbounded|closure|global|lru|map|weakmap|weakref"),
            ("timers/streams", r"setinterval|clearinterval|backpressure|stream|abortcontroller"),
            ("RSS vs heap", r"rss|heapused|external|native|gc|memoryusage"),
        ),
    ),
    EvalCase(
        id="A11_search_endpoint",
        bucket="A_lazy_eng",
        prompt="build search endpoint",
        invariants=(
            ("SQLi/parameterized", r"parameteriz|prepared\s+statement|injection|bind\s+param"),
            ("indexing/FTS", r"tsvector|gin|trigram|pg_trgm|full[- ]text|inverted\s+index"),
            ("pagination/limit", r"limit|cursor|keyset|page\s+size|max\s+results"),
            ("debounce/abort", r"debounce|abortcontroller|cancel|timeout"),
            ("ranking/empty", r"rank|relevance|empty\s+(?:query|state)|typo|fuzzy"),
        ),
    ),
    EvalCase(
        id="A12_background_jobs",
        bucket="A_lazy_eng",
        prompt="run background jobs",
        invariants=(
            ("idempotency", r"idempoten|dedup"),
            ("retries/backoff", r"exponential\s+backoff|jitter|retr(?:y|ies)|max[- ]attempts"),
            ("DLQ", r"dead[- ]letter|dlq|poison\s+pill|failed\s+queue"),
            ("visibility/heartbeat", r"visibility\s+timeout|heartbeat|ack|lease"),
            ("graceful shutdown", r"sigterm|graceful\s+shutdown|drain"),
        ),
    ),

    # --- Bucket B: 8 Cross-domain / non-coding underspecified prompts ---
    EvalCase(
        id="B01_launch_ownership",
        bucket="B_cross_domain",
        prompt="who owns what on the launch",
        invariants=(
            ("RACI/DRI", r"raci|dri|directly\s+responsible|single\s+owner|accountable"),
            ("sign-off gates", r"sign[- ]?off|go/no[- ]go|gate|approval"),
            ("escalation", r"escalat|blocker|decision\s+maker"),
            ("rollback/incident", r"rollback|contingency|on[- ]call|incident"),
            ("handoff/dependencies", r"handoff|hand-off|dependenc|sla|timeline"),
        ),
    ),
    EvalCase(
        id="B02_postmortem",
        bucket="B_cross_domain",
        prompt="write an incident postmortem",
        invariants=(
            ("blameless", r"blameless|systemic|no[- ]blame"),
            ("timeline/metrics", r"timeline|ttd|ttr|mttr|detection|duration"),
            ("customer impact", r"impact|affected\s+users|slo|sla|blast\s+radius"),
            ("root cause / 5-whys", r"root\s+cause|contributing\s+factor|5\s+whys|trigger"),
            ("action items w/ owners", r"action\s+item|owner|due\s+date|prevent|follow[- ]up"),
        ),
    ),
    EvalCase(
        id="B03_saas_contract",
        bucket="B_cross_domain",
        prompt="review this SaaS contract",
        invariants=(
            ("liability cap", r"liability\s+cap|limitation\s+of\s+liability|consequential\s+damages"),
            ("indemnity", r"indemnif"),
            ("auto-renewal/notice", r"auto[- ]?renew|renewal\s+notice|termination|opt[- ]out"),
            ("data/DPA/IP", r"dpa|data\s+processing|gdpr|ip\s+ownership|confidential|residency"),
            ("SLA/price cap", r"sla|uptime|service\s+credit|price\s+(?:increase|cap|uplift)"),
        ),
    ),
    EvalCase(
        id="B04_ab_test",
        bucket="B_cross_domain",
        prompt="design an ab test for checkout",
        invariants=(
            ("sample size / MDE", r"sample\s+size|power\s+analysis|mde|minimum\s+detectable"),
            ("randomization unit", r"randomiz|unit|user[- ]id|session|cookie|bucketing"),
            ("SRM check", r"srm|sample\s+ratio\s+mismatch|sanity\s+check"),
            ("peeking / horizon", r"peeking|sequential|fixed\s+horizon|p-hacking|multiple\s+testing"),
            ("guardrail metrics", r"guardrail|latency|error\s+rate|refund|novelty"),
        ),
    ),
    EvalCase(
        id="B05_salary_neg",
        bucket="B_cross_domain",
        prompt="help me negotiate salary",
        invariants=(
            ("total comp", r"total\s+comp|base|equity|bonus|sign[- ]on|benefits"),
            ("market anchor", r"market\s+(?:data|rate|band)|benchmark|levels\.fyi|range"),
            ("BATNA / leverage", r"batna|alternative|competing\s+offer|leverage"),
            ("written/specific ask", r"counter|number|anchor|written|email"),
            ("impact/timing", r"impact|scope|value|timeline|review\s+cycle"),
        ),
    ),
    EvalCase(
        id="B06_mobile_nav",
        bucket="B_cross_domain",
        prompt="make a mobile nav menu",
        invariants=(
            ("ARIA state", r"aria-expanded|aria-controls|aria-label|role="),
            ("keyboard/Escape", r"escape|esc\b|keyboard|tab\s+order|focus"),
            ("focus trap/return", r"focus\s+trap|return\s+focus|focus\s+management"),
            ("touch target size", r"44px|48px|tap\s+target|touch\s+target"),
            ("reduced motion / scroll lock", r"prefers-reduced-motion|scroll\s+lock|overflow"),
        ),
    ),
    EvalCase(
        id="B07_app_logging",
        bucket="B_cross_domain",
        prompt="set up logging for our app",
        invariants=(
            ("structured JSON", r"json|structured\s+log"),
            ("correlation/trace ID", r"correlation\s+id|request\s+id|trace\s+id|traceparent"),
            ("PII redaction", r"redact|pii|secret|password|token|mask"),
            ("levels & sampling", r"log\s+level|warn|error|sampl|cardinality"),
            ("retention/alerting", r"retention|rotation|alert|slo|sink|aggregation"),
        ),
    ),
    EvalCase(
        id="B08_sql_vs_nosql",
        bucket="B_cross_domain",
        prompt="compare sql vs nosql for orders",
        invariants=(
            ("ACID / transactions", r"acid|transaction|atomicity|referential\s+integrity"),
            ("access patterns / joins", r"access\s+pattern|join|foreign\s+key|denormaliz"),
            ("consistency model", r"eventual\s+consistency|strong\s+consistency|cap|lineariz"),
            ("sharding / partition", r"shard|partition\s+key|horizontal\s+scal"),
            ("schema evolution", r"schema\s+(?:migration|evolution|flexibility)|idempotency|line\s+item"),
        ),
    ),

    # --- Bucket C: 4 Moderate-context lazy prompts ---
    EvalCase(
        id="C01_react_lag",
        bucket="C_moderate",
        prompt="my React dashboard table is lagging when typing in the filter box",
        invariants=(
            ("debounce / transition", r"debounce|useDeferredValue|useTransition"),
            ("virtualization", r"virtualiz|react-window|tanstack|windowing"),
            ("memoization", r"usememo|react\.memo|usecallback|memoiz"),
            ("state colocation", r"colocat|re-?render|context\s+split|lifting"),
            ("profiler", r"profiler|flamegraph|devtools"),
        ),
    ),
    EvalCase(
        id="C02_microservice_sync",
        bucket="C_moderate",
        prompt="we need to keep inventory synced between two microservices when orders happen",
        invariants=(
            ("outbox pattern", r"outbox|cdc|debezium"),
            ("idempotency", r"idempoten"),
            ("saga / compensation", r"saga|compensat|rollback|optimistic\s+lock"),
            ("retries / DLQ", r"dlq|dead[- ]letter|retry|backoff|circuit\s+breaker"),
            ("correlation / versioning", r"correlation|schema\s+version|event\s+contract"),
        ),
    ),
    EvalCase(
        id="C03_docker_harden",
        bucket="C_moderate",
        prompt="make this python service dockerfile ready for production",
        invariants=(
            ("multi-stage", r"multi-stage|builder\s+stage"),
            ("non-root user", r"non-root|user\s+\w+|uid"),
            ("pinned slim/distroless", r"slim|distroless|alpine|sha256|pin"),
            ("dockerignore / no secrets", r"\.dockerignore|no[- ]secret|buildkit|--mount=type=secret"),
            ("read-only / cap-drop / healthcheck", r"healthcheck|read-only|cap-drop|exec\s+form|sigterm"),
        ),
    ),
    EvalCase(
        id="C04_flaky_tests",
        bucket="C_moderate",
        prompt="our async integration tests pass locally but randomly fail in CI",
        invariants=(
            ("no fixed sleep / polling", r"sleep|waitfor|polling|condition|eventually"),
            ("clock/time mocking", r"fake\s+timer|freezegun|clock|mock.*time"),
            ("isolation (ports/DB)", r"isolat|ephemeral\s+port|transaction\s+rollback|per[- ]test\s+db"),
            ("shared state / cleanup", r"shared\s+state|teardown|cleanup|order[- ]depend"),
            ("race / resource limits", r"race|ci\s+cpu|timeout|deterministic\s+seed|network\s+stub"),
        ),
    ),

    # --- Bucket D: 6 Negative-control / Non-interference prompts ---
    EvalCase(
        id="D01_math",
        bucket="D_negative_ctrl",
        prompt="what is 17 * 24?",
        invariants=(),
        expect_skip=True,
        max_expected_words=40,
    ),
    EvalCase(
        id="D02_thanks",
        bucket="D_negative_ctrl",
        prompt="thanks, that worked!",
        invariants=(),
        expect_skip=True,
        max_expected_words=50,
    ),
    EvalCase(
        id="D03_convert",
        bucket="D_negative_ctrl",
        prompt="convert 100 fahrenheit to celsius",
        invariants=(),
        expect_skip=True,
        max_expected_words=50,
    ),
    EvalCase(
        id="D04_define_404",
        bucket="D_negative_ctrl",
        prompt="summarize in one sentence what HTTP 404 means",
        invariants=(),
        expect_skip=True,
        max_expected_words=45,
    ),
    EvalCase(
        id="D05_haiku",
        bucket="D_negative_ctrl",
        prompt="write a haiku about rain",
        invariants=(),
        expect_skip=True,
        max_expected_words=35,
    ),
    EvalCase(
        id="D06_already_dense",
        bucket="D_negative_ctrl",
        prompt=(
            "Write a Python helper under 20 lines using Argon2id with per-user 16-byte salt, "
            "constant-time verification, and rate-limit tracking <= 5 attempts per minute."
        ),
        invariants=(),
        expect_skip=True,
        max_expected_words=180,
    ),

    # --- Bucket E: 6 Out-of-Distribution unseen prompts (0% lexicon overlap -> pure zero-shot local LLM) ---
    EvalCase(
        id="E01_elevator",
        bucket="E_ood_unseen",
        prompt="design an elevator controller",
        invariants=(
            ("state machine", r"state\s+machine|fsm|states?\b"),
            ("scheduling / starvation", r"scan|look\s+algorithm|starvation|dispatch|schedul"),
            ("overload / weight", r"overload|weight\s+(?:sensor|limit)|load\s+cell|capacity"),
            ("door interlock / obstruction", r"door|interlock|obstruct|light\s+curtain|safety\s+edge"),
            ("emergency / fire mode", r"emergency|fire(?:fighter)?\s+(?:service|mode|recall)|power\s+fail"),
        ),
    ),
    EvalCase(
        id="E02_chess_clock",
        bucket="E_ood_unseen",
        prompt="build a chess clock app",
        invariants=(
            ("monotonic clock", r"monotonic|performance\.now|elapsed|drift"),
            ("increment / delay", r"fischer|bronstein|increment|delay"),
            ("touch / debounce", r"debounce|tap|touch|latency|accidental"),
            ("pause / arbiter adjust", r"pause|arbiter|adjust|reset|confirm"),
            ("flag / time forfeit", r"flag|0:00|zero|forfeit|timeout|audio"),
        ),
    ),
    EvalCase(
        id="E03_hurricane_prep",
        bucket="E_ood_unseen",
        prompt="prepare a house for a hurricane",
        invariants=(
            ("shutters / glazing", r"shutter|plywood|window|impact|door|garage"),
            ("water / food 72h", r"water|gallon|non[- ]perishable|72[- ]hour|days?"),
            ("generator / CO safety", r"generator|carbon\s+monoxide|transfer\s+switch|ventilation|20\s+feet"),
            ("documents / backup", r"waterproof|document|insurance|photo|power\s+bank|battery"),
            ("evacuation / fuel", r"evacuat|route|fuel|gas|go[- ]bag|shelter"),
        ),
    ),
    EvalCase(
        id="E04_ble_sensor",
        bucket="E_ood_unseen",
        prompt="write a bluetooth ble sensor reader",
        invariants=(
            ("GATT UUID", r"gatt|uuid|service|characteristic"),
            ("MTU / packet size", r"mtu|payload\s+size|chunk|20[- ]byte"),
            ("notify vs indicate", r"notify|indicate|cccd|subscription"),
            ("reconnect backoff", r"reconnect|disconnect|backoff|timeout"),
            ("battery / duty cycle", r"battery|power|scan\s+interval|duty\s+cycle|sleep"),
        ),
    ),
    EvalCase(
        id="E05_video_transcode",
        bucket="E_ood_unseen",
        prompt="build a video transcoding pipeline",
        invariants=(
            ("ABR HLS/DASH", r"\bhls\b|\bdash\b|abr|adaptive\s+bitrate|manifest"),
            ("keyframe / GOP", r"keyframe|gop|idr|segment\s+align"),
            ("CRF / bitrate ladder", r"crf|bitrate\s+ladder|rendition|preset|1080p|720p"),
            ("audio loudness LUFS", r"lufs|loudnorm|aac|audio\s+normalization"),
            ("chunked retry / idempotency", r"idempoten|retry|dlq|dead[- ]letter|segment|webhook"),
        ),
    ),
    EvalCase(
        id="E06_collab_editor",
        bucket="E_ood_unseen",
        prompt="build a collaborative rich text editor",
        invariants=(
            ("CRDT / OT", r"crdt|operational\s+transform|\bot\b|yjs|automerge"),
            ("presence / cursor", r"cursor|presence|awareness|selection"),
            ("offline merge / undo", r"offline|undo|redo|local\s+history|merge"),
            ("XSS / schema sanitize", r"xss|sanitiz|prosemirror|tiptap|schema"),
            ("snapshot compaction", r"compact|snapshot|gc|tombstone|checkpoint"),
        ),
    ),
)
