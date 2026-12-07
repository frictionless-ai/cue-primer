"""Curated zero-latency offline lexicon covering 50+ engineering & cross-domain workflows."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class DomainEntry:
    domain: str
    triggers: tuple[str, ...]
    cues: tuple[str, ...]


DOMAIN_LEXICON: tuple[DomainEntry, ...] = (
    DomainEntry(
        domain="password_auth",
        triggers=("password", "login", "signup", "sign up", "credential", "hash", "auth", "register"),
        cues=("Argon2id", "per-user salt", "constant-time compare", "rate limiting", "account lockout", "HttpOnly cookies", "SameSite=Lax", "CSRF token"),
    ),
    DomainEntry(
        domain="jwt_session_auth",
        triggers=("jwt", "token", "bearer", "oauth", "oidc", "middleware", "session", "refresh token"),
        cues=("alg pinning", "exp/nbf/aud verify", "key rotation/JWKS", "short-lived access", "refresh rotation", "revocation list", "clock skew", "RBAC scope check"),
    ),
    DomainEntry(
        domain="payment_webhooks",
        triggers=("webhook", "payment", "stripe", "checkout", "billing", "invoice", "refund", "charge"),
        cues=("HMAC signature verify", "raw-body hash", "timestamp tolerance", "idempotency key", "fast 2xx ack", "dead-letter queue", "exponential backoff", "out-of-order events"),
    ),
    DomainEntry(
        domain="sql_performance",
        triggers=("postgres", "postgresql", "mysql", "sqlite", "sql", "query", "slow", "index", "n+1", "explain"),
        cues=("EXPLAIN ANALYZE", "composite index", "sargable predicates", "N+1 elimination", "keyset pagination", "query timeout", "connection pooling", "vacuum/bloat check"),
    ),
    DomainEntry(
        domain="schema_migration",
        triggers=("migrate", "migration", "alter table", "schema", "drop column", "backfill", "rename column"),
        cues=("expand-and-contract", "zero-downtime DDL", "lock_timeout", "batched backfill", "nullable before NOT NULL", "concurrent index", "backward compatibility", "rollback script"),
    ),
    DomainEntry(
        domain="rate_limiting",
        triggers=("rate limit", "rate limiting", "throttle", "throttling", "429", "quota", "abuse", "burst"),
        cues=("token bucket", "sliding window", "Redis Lua atomic", "Retry-After header", "X-RateLimit headers", "IP+tenant key", "fail-open fallback", "burst capacity"),
    ),
    DomainEntry(
        domain="csv_file_parsing",
        triggers=("csv", "tsv", "spreadsheet", "excel", "import", "parse", "uploaded", "upload", "ingest"),
        cues=("streaming parser", "UTF-8 BOM handling", "formula injection guard", "row schema validation", "file size cap", "MIME magic check", "partial-failure report", "delimiter detection"),
    ),
    DomainEntry(
        domain="caching",
        triggers=("cache", "redis", "memcached", "ttl", "invalidate", "invalidation", "stale"),
        cues=("cache-aside", "TTL with jitter", "stampede/singleflight", "null-value caching", "eviction policy", "versioned keys", "invalidation hook", "graceful bypass"),
    ),
    DomainEntry(
        domain="object_storage_upload",
        triggers=("s3", "bucket", "presigned", "blob", "gcs", "r2", "file upload", "upload files", "multipart"),
        cues=("presigned PUT URL", "MIME/magic validation", "size cap enforcement", "UUID object keys", "path traversal guard", "malware scan hook", "private ACL default", "CORS allowlist"),
    ),
    DomainEntry(
        domain="memory_leak_debugging",
        triggers=("memory leak", "oom", "heap", "gc", "ram", "leaking", "snapshot", "rss"),
        cues=("heap snapshot diff", "detached listeners", "unbounded caches", "timer/interval cleanup", "stream backpressure", "WeakRef/AbortController", "RSS vs heapUsed", "retainer path"),
    ),
    DomainEntry(
        domain="search_endpoint",
        triggers=("search", "autocomplete", "typeahead", "full-text", "fuzzy", "filter", "pagination"),
        cues=("parameterized query", "prefix/trigram index", "keyset pagination", "debounce/abort", "result cap", "empty/typo handling", "relevance ranking", "timeout budget"),
    ),
    DomainEntry(
        domain="background_jobs",
        triggers=("background job", "queue", "worker", "cron", "celery", "bullmq", "async task", "job"),
        cues=("idempotent handler", "visibility timeout", "exponential backoff", "dead-letter queue", "poison-pill cap", "graceful SIGTERM", "dedup key", "structured job logs"),
    ),
    DomainEntry(
        domain="raci_ownership",
        triggers=("who owns", "ownership", "launch", "stakeholder", "responsibilities", "roles", "handoff"),
        cues=("RACI matrix", "single DRI", "decision authority", "sign-off gates", "escalation path", "rollback owner", "SLA commitments", "dependency handoffs"),
    ),
    DomainEntry(
        domain="incident_postmortem",
        triggers=("postmortem", "post-mortem", "outage", "incident", "rca", "root cause", "sev1", "downtime"),
        cues=("blameless timeline", "customer impact", "TTD/TTR metrics", "5-whys root cause", "contributing factors", "preventive action items", "named owners/dates", "detection gaps"),
    ),
    DomainEntry(
        domain="contract_review",
        triggers=("contract", "saas", "nda", "msa", "dpa", "terms", "agreement", "vendor", "legal", "sla"),
        cues=("liability cap", "indemnification scope", "auto-renewal notice", "IP ownership", "data DPA/residency", "termination rights", "SLA remedies", "price-escalation cap"),
    ),
    DomainEntry(
        domain="ab_testing",
        triggers=("ab test", "a/b test", "experiment", "split test", "conversion", "hypothesis", "checkout"),
        cues=("power analysis/MDE", "randomization unit", "SRM check", "peeking prevention", "guardrail metrics", "novelty effect", "multiple-testing correction", "fixed horizon"),
    ),
    DomainEntry(
        domain="salary_negotiation",
        triggers=("salary", "negotiate", "offer", "compensation", "equity", "raise", "comp"),
        cues=("total comp breakdown", "market band anchor", "BATNA leverage", "written counteroffer", "sign-on/equity levers", "review-cycle timing", "scope-impact proof", "collaborative framing"),
    ),
    DomainEntry(
        domain="mobile_nav_a11y",
        triggers=("mobile nav", "nav menu", "navbar", "hamburger", "drawer", "navigation", "menu", "sidebar"),
        cues=("44px tap targets", "aria-expanded state", "focus trap/return", "Escape key close", "keyboard tab order", "prefers-reduced-motion", "viewport overflow guard", "WCAG AA contrast"),
    ),
    DomainEntry(
        domain="observability_logging",
        triggers=("logging", "logs", "observability", "telemetry", "metrics", "tracing", "monitoring", "alert"),
        cues=("structured JSON logs", "correlation/trace ID", "PII/secret redaction", "log levels", "sampling rate", "cardinality bounds", "SLO burn alerts", "retention policy"),
    ),
    DomainEntry(
        domain="sql_vs_nosql",
        triggers=("sql vs nosql", "nosql", "database choice", "postgres vs mongo", "dynamodb", "data model", "orders"),
        cues=("ACID invariants", "access patterns", "join/relation needs", "consistency model", "sharding/partition key", "schema evolution", "query flexibility", "operational TCO"),
    ),
    DomainEntry(
        domain="react_performance",
        triggers=("react", "rerender", "re-render", "lagging", "lag", "janky", "slow ui", "virtualize", "memo"),
        cues=("profiler flamegraph", "state colocation", "list virtualization", "debounced input", "stable key props", "transition/deferred value", "memoize expensive selectors", "avoid inline closures"),
    ),
    DomainEntry(
        domain="distributed_sync",
        triggers=("microservice", "distributed", "sync", "eventual consistency", "saga", "kafka", "event bus", "two services"),
        cues=("transactional outbox", "idempotency keys", "correlation ID", "circuit breaker", "bounded retries", "schema versioning", "compensation/saga", "clock-skew tolerance"),
    ),
    DomainEntry(
        domain="docker_hardening",
        triggers=("docker", "dockerfile", "container", "image", "kubernetes", "k8s", "pod"),
        cues=("multi-stage build", "pinned digest/tag", "non-root USER", "minimal/distroless base", "read-only rootfs", "drop capabilities", ".dockerignore", "no baked secrets"),
    ),
    DomainEntry(
        domain="flaky_tests",
        triggers=("flaky", "intermittent", "test suite", "async test", "ci fails", "race condition", "pytest", "jest"),
        cues=("clock mocking", "port/DB isolation", "deterministic seeds", "explicit condition wait", "no fixed sleep", "shared-state cleanup", "network stubbing", "concurrency ordering"),
    ),
    DomainEntry(
        domain="rest_api_design",
        triggers=("rest api", "endpoint", "crud", "http api", "openapi", "versioning", "payload"),
        cues=("input schema validation", "RFC 9457 errors", "idempotent PUT/DELETE", "pagination cursor", "status code semantics", "request timeout", "authz per resource", "OpenAPI contract"),
    ),
    DomainEntry(
        domain="xss_csrf_security",
        triggers=("xss", "csrf", "sanitize", "html", "security", "vulnerability", "audit", "exploit"),
        cues=("output encoding", "strict CSP", "DOMPurify allowlist", "SameSite cookies", "CSRF synchronizer", "least privilege", "input boundary check", "security headers"),
    ),
    DomainEntry(
        domain="llm_rag_pipeline",
        triggers=("rag", "embeddings", "vector db", "chunking", "retrieval", "semantic search", "rerank"),
        cues=("chunk overlap/boundaries", "hybrid BM25+vector", "metadata filtering", "cross-encoder rerank", "citation grounding", "context window budget", "eval recall@k", "prompt-injection isolation"),
    ),
    DomainEntry(
        domain="ci_cd_pipeline",
        triggers=("ci/cd", "github actions", "ci pipeline", "deploy pipeline", "deploy", "deployment", "release", "rollback"),
        cues=("pinned action SHAs", "least-privilege OIDC", "dependency caching", "smoke healthcheck", "canary/blue-green", "automated rollback", "secret scanning", "artifact provenance"),
    ),
    DomainEntry(
        domain="concurrency_locking",
        triggers=("race condition", "deadlock", "mutex", "lock", "concurrent", "parallel", "thread safe"),
        cues=("lock ordering", "optimistic versioning", "bounded queue", "atomic CAS", "critical-section minimization", "context cancellation", "deadlock detection", "race detector"),
    ),
    DomainEntry(
        domain="financial_modeling",
        triggers=("financial model", "dcf", "valuation", "unit economics", "cac", "ltv", "burn rate", "runway", "forecast"),
        cues=("sensitivity table", "working capital", "cohort retention", "gross vs net margin", "payback period", "discount rate/WACC", "base/bull/bear cases", "cash-flow reconciliation"),
    ),
    DomainEntry(
        domain="technical_writing",
        triggers=("readme", "docs", "documentation", "rfc", "design doc", "architecture doc", "spec"),
        cues=("non-goals section", "system invariants", "failure modes", "copy-paste quickstart", "tradeoffs matrix", "concrete examples", "rollout/rollback plan", "version assumptions"),
    ),
    DomainEntry(
        domain="ux_error_copy",
        triggers=("error message", "ui copy", "microcopy", "empty state", "onboarding", "tooltip"),
        cues=("actionable recovery", "plain language", "no blame phrasing", "preserve user input", "specific failure cause", "accessible aria-live", "consistent terminology", "concise hierarchy"),
    ),
    DomainEntry(
        domain="regex_parsing",
        triggers=("regex", "regular expression", "parser", "tokenize", "lex", "extract pattern"),
        cues=("ReDoS catastrophic-backtrack", "anchored boundaries", "non-greedy quantifiers", "unicode flags", "malformed input tests", "compiled pattern reuse", "named capture groups", "streaming vs full-string"),
    ),
    DomainEntry(
        domain="websocket_realtime",
        triggers=("websocket", "sse", "realtime", "real-time", "chat", "pub/sub", "socket"),
        cues=("heartbeat/ping-pong", "jittered reconnect", "backpressure drop", "auth on handshake", "message sequence ID", "graceful drain", "payload size limit", "fanout scaling"),
    ),
    DomainEntry(
        domain="email_delivery",
        triggers=("send email", "smtp", "transactional email", "newsletter", "deliverability", "bounce"),
        cues=("SPF/DKIM/DMARC", "idempotent send queue", "bounce/complaint webhook", "suppression list", "unsubscribe header", "template escaping", "TLS enforcement", "rate throttling"),
    ),
    DomainEntry(
        domain="backup_disaster_recovery",
        triggers=("backup", "restore", "disaster recovery", "rpo", "rto", "snapshot", "failover"),
        cues=("RPO/RTO targets", "automated restore drill", "off-region immutable copy", "encryption at rest", "point-in-time recovery", "checksum verification", "dependency boot order", "access audit"),
    ),
    DomainEntry(
        domain="accessibility_audit",
        triggers=("accessibility", "a11y", "screen reader", "wcag", "aria", "keyboard navigation", "contrast"),
        cues=("semantic landmarks", "keyboard-only parity", "visible focus ring", "WCAG AA 4.5:1", "ARIA live regions", "form label association", "skip-to-content link", "reduced motion"),
    ),
    DomainEntry(
        domain="pricing_monetization",
        triggers=("pricing", "tiers", "freemium", "subscription", "monetize", "paywall", "saas pricing"),
        cues=("value metric alignment", "usage-based fences", "anchor tier framing", "annual discount math", "upgrade triggers", "grandfathered cohorts", "churn/expansion impact", "billing proration"),
    ),
    DomainEntry(
        domain="feature_flags",
        triggers=("feature flag", "feature toggle", "rollout", "canary", "kill switch"),
        cues=("deterministic bucketing", "kill-switch fast path", "stale flag cleanup", "default-safe fallback", "targeting rule order", "audit trail", "zero-network local eval", "gradual percentage ramp"),
    ),
    DomainEntry(
        domain="secrets_management",
        triggers=("secret", "api key", "vault", "kms", "credentials", "env var", "rotate key"),
        cues=("envelope encryption", "zero-downtime rotation", "least-privilege IAM", "no git/log leakage", "short-lived OIDC", "pre-commit secret scan", "audit logging", "separate per-env keys"),
    ),
    DomainEntry(
        domain="timezone_datetime",
        triggers=("timezone", "dst", "datetime", "timestamp", "schedule", "calendar", "recurring"),
        cues=("store UTC ISO-8601", "IANA zone names", "DST gap/fold handling", "monotonic vs wall clock", "explicit user TZ display", "leap-year edge cases", "server-side validation", "epoch ms precision"),
    ),
    DomainEntry(
        domain="cli_tool_design",
        triggers=("cli", "command line", "argparse", "subcommand", "terminal tool", "flags"),
        cues=("non-zero exit codes", "stdout vs stderr split", "--json machine output", "idempotent flags", "TTY color detection", "SIGINT cleanup", "actionable error hints", "stdin pipe support"),
    ),
    DomainEntry(
        domain="terraform_iac",
        triggers=("terraform", "iac", "opentofu", "state file", "cloudformation", "provision"),
        cues=("remote state locking", "plan before apply", "prevent_destroy guards", "least-privilege roles", "pinned provider versions", "drift detection", "module boundaries", "no plaintext secrets"),
    ),
    DomainEntry(
        domain="graphql_api",
        triggers=("graphql", "apollo", "resolver", "dataloader", "gql", "mutation"),
        cues=("DataLoader batching", "query depth/cost limit", "persisted queries", "disable prod introspection", "field-level authz", "Relay cursor connections", "N+1 prevention", "typed error unions"),
    ),
    DomainEntry(
        domain="python_packaging_perf",
        triggers=("python", "asyncio", "pandas", "fastapi", "uvicorn", "slow python", "gil"),
        cues=("blocking I/O in event loop", "vectorized operations", "bounded worker pool", "pydantic strict validation", "generator streaming", "pinned lockfile", "type annotations", "context managers"),
    ),
    DomainEntry(
        domain="css_layout_ui",
        triggers=("css", "layout", "responsive", "flexbox", "grid", "overflow", "tailwind", "dark mode"),
        cues=("CSS Grid/Flexbox", "clamp() fluid type", "min-width: 0 overflow", "container queries", "prefers-color-scheme", "z-index stacking context", "CLS layout stability", "RTL logical props"),
    ),
)


def _tokenize(text: str) -> set[str]:
    return set(TOKEN_RE.findall(text.lower()))


def retrieve_cues(
    prompt: str,
    stack: list[str] | None = None,
    max_cues: int = 8,
) -> list[str]:
    """Score domains against the prompt + optional workspace stack and return top domain cues."""
    text_lower = prompt.lower()
    if stack:
        text_lower += " " + " ".join(s.lower() for s in stack)
    prompt_tokens = _tokenize(text_lower)
    if not prompt_tokens:
        return []

    scored: list[tuple[float, DomainEntry]] = []
    for entry in DOMAIN_LEXICON:
        score = 0.0
        for trig in entry.triggers:
            if " " in trig:
                if trig in text_lower:
                    score += 3.2
            else:
                if trig in prompt_tokens:
                    score += 2.0
                elif len(trig) >= 4 and any(tok.startswith(trig) or trig in tok for tok in prompt_tokens):
                    score += 1.1
        if score >= 1.8:
            # Normalize slightly by log trigger count so broad entries don't dominate
            norm_score = score / math.log2(len(entry.triggers) + 2)
            scored.append((norm_score, entry))

    if not scored:
        return []

    scored.sort(key=lambda item: item[0], reverse=True)
    top_score = scored[0][0]

    collected: list[str] = []
    seen: set[str] = set()
    for s, entry in scored[:2]:
        if s < top_score * 0.55 and collected:
            break
        for cue in entry.cues:
            key = cue.lower()
            if key not in seen:
                seen.add(key)
                collected.append(cue)
                if len(collected) >= max_cues:
                    return collected
    return collected
