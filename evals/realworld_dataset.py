"""Exhaustive real-world 16-prompt evaluation dataset grounded in WildChat, LMSYS, and r/ClaudeAI / r/Cursor patterns."""

from __future__ import annotations

from evals.dataset import EvalCase

REALWORLD_DATASET: tuple[EvalCase, ...] = (
    # --- 1. Real Debugging with Pasted Code / Stack Traces ---
    EvalCase(
        id="RW01_spring_npe",
        bucket="1_debugging",
        prompt=(
            "getting NullPointerException on line 14 when someone hits this endpoint with empty body or missing fields, fix it\n\n"
            "```java\n"
            "@PostMapping(\"/users\")\n"
            "public ResponseEntity<UserDto> createUser(@RequestBody CreateUserReq req) {\n"
            "    String email = req.getEmail().trim().toLowerCase();\n"
            "    String role = req.getProfile().getRole().toUpperCase();\n"
            "    return ResponseEntity.ok(userService.create(email, role));\n"
            "}\n"
            "```"
        ),
        invariants=(
            ("Bean validation (@Valid/@NotBlank/@NotNull)", r"@valid|@notblank|@notnull|@email|jakarta\.validation|javax\.validation"),
            ("Null-safe nested profile check", r"getprofile\(\)\s*!=\s*null|optional|null\s+check|missing\s+profile"),
            ("400 Bad Request / ControllerAdvice", r"400|bad_request|bad\s+request|@controlleradvice|@exceptionhandler|methodargumentnotvalid"),
            ("201 Created / Location or proper status", r"201|created|status\("),
            ("Role allowlist / enum validation", r"enum|allowlist|valid\s+role|illegalargument|invalid\s+role"),
        ),
    ),
    EvalCase(
        id="RW02_react_race_search",
        bucket="1_debugging",
        prompt=(
            "users complain the search results sometimes show old results after they type fast, here's the component, why is this happening and fix it\n\n"
            "```tsx\n"
            "function UserSearch() {\n"
            "  const [q, setQ] = useState('');\n"
            "  const [rows, setRows] = useState([]);\n"
            "  useEffect(() => {\n"
            "    if (!q) return;\n"
            "    fetch(`/api/users?q=${q}`).then(r => r.json()).then(setRows);\n"
            "  }, [q]);\n"
            "  return <><input value={q} onChange={e => setQ(e.target.value)} />{rows.map(r => <div>{r.name}</div>)}</>;\n"
            "}\n"
            "```"
        ),
        invariants=(
            ("Race condition / out-of-order response explanation", r"race\s+condition|out[- ]of[- ]order|stale\s+(?:response|request)|slower\s+request"),
            ("AbortController cleanup in useEffect", r"abortcontroller|controller\.abort|signal"),
            ("URL encoding (encodeURIComponent)", r"encodeuricomponent|urlsearchparams"),
            ("Debounce / empty query clear", r"debounce|setrows\(\[\]\)|clear.*empty"),
            ("Stable React key + error/status check", r"key=|r\.ok|!r\.ok|aborterror"),
        ),
    ),
    EvalCase(
        id="RW03_sql_deadlock_checkout",
        bucket="1_debugging",
        prompt=(
            "under load our checkout endpoint randomly throws 'ERROR: deadlock detected' in postgres. here are the two queries, how do we fix this\n\n"
            "```sql\n"
            "-- Tx A (cart has items 10 then 20)\n"
            "BEGIN;\n"
            "UPDATE inventory SET qty = qty - 1 WHERE sku_id = 10;\n"
            "UPDATE inventory SET qty = qty - 1 WHERE sku_id = 20;\n"
            "COMMIT;\n\n"
            "-- Tx B (cart has items 20 then 10)\n"
            "BEGIN;\n"
            "UPDATE inventory SET qty = qty - 1 WHERE sku_id = 20;\n"
            "UPDATE inventory SET qty = qty - 1 WHERE sku_id = 10;\n"
            "COMMIT;\n"
            "```"
        ),
        invariants=(
            ("Consistent lock ordering (ORDER BY sku_id)", r"order\s+by|sort(?:ed|ing)?\s+(?:sku|id|cart|items)|consistent\s+order|canonical\s+order"),
            ("Single-statement batch UPDATE or SELECT FOR UPDATE", r"for\s+update|unnest|values|single\s+(?:update|statement)"),
            ("Stock floor guard (qty >= needed / CHECK constraint)", r"qty\s*>=|check\s*\(|oversell|negative\s+inventory"),
            ("Retry on SQLSTATE 40P01", r"40p01|deadlock_detected|retry|backoff"),
            ("Lock timeout / keep tx short", r"lock_timeout|short\s+transaction|statement_timeout"),
        ),
    ),
    EvalCase(
        id="RW04_fastapi_blocking",
        bucket="1_debugging",
        prompt=(
            "our fastapi service freezes for everyone whenever 10 people hit /sync-report at once. here's the route, what's wrong?\n\n"
            "```python\n"
            "@app.get('/sync-report')\n"
            "async def sync_report(user_id: str):\n"
            "    data = requests.get(f'https://upstream.internal/export/{user_id}').json()\n"
            "    summary = heavy_pandas_transform(data)\n"
            "    return {'rows': len(summary)}\n"
            "```"
        ),
        invariants=(
            ("Blocking sync I/O on async event loop", r"event\s+loop|blocking\s+(?:i/o|call)|requests\.get"),
            ("httpx.AsyncClient + timeout", r"httpx|aiohttp|timeout"),
            ("CPU-bound pandas offloaded to thread/process pool or background job", r"to_thread|run_in_executor|processpoolexecutor|celery|background|worker"),
            ("Concurrency bound / semaphore / connection pooling", r"semaphore|limit|pool|lifespan|shared\s+client"),
            ("Input validation / SSRF path safety on user_id", r"ssrf|path\s+traversal|validat.*user_id|quote|uuid"),
        ),
    ),

    # --- 2. Real Code Review / Security Audit with Pasted Buggy Code ---
    EvalCase(
        id="RW05_express_webhook_review",
        bucket="2_code_review",
        prompt=(
            "review this stripe webhook handler before we ship it to prod\n\n"
            "```js\n"
            "app.use(express.json());\n\n"
            "app.post('/webhooks/stripe', async (req, res) => {\n"
            "  const sig = req.headers['stripe-signature'];\n"
            "  const event = stripe.webhooks.constructEvent(JSON.stringify(req.body), sig, process.env.STRIPE_SECRET);\n"
            "  if (event.type === 'checkout.session.completed') {\n"
            "    await db.orders.update({ id: event.data.object.metadata.orderId }, { status: 'paid' });\n"
            "    await sendReceiptEmail(event.data.object.customer_email);\n"
            "  }\n"
            "  res.status(200).send('ok');\n"
            "});\n"
            "```"
        ),
        invariants=(
            ("express.raw() before express.json() for exact raw body", r"express\.raw|raw\s+body|json\.stringify"),
            ("try/catch returning 400 on bad signature", r"try\s*\{|400|invalid\s+signature|catch"),
            ("Idempotency via event.id / deduplication", r"idempoten|event\.id|duplicate"),
            ("Fast 2xx ack / async email or queue", r"queue|async|timeout|fast\s+200|ack|receipt\s+email"),
            ("Verify payment_status / amount / missing metadata", r"payment_status|amount|metadata|missing|null"),
        ),
    ),
    EvalCase(
        id="RW06_dockerfile_review",
        bucket="2_code_review",
        prompt=(
            "is this dockerfile fine for prod or am i missing stuff?\n\n"
            "```dockerfile\n"
            "FROM python:latest\n"
            "WORKDIR /app\n"
            "COPY . .\n"
            "RUN pip install -r requirements.txt\n"
            "EXPOSE 8000\n"
            "CMD python -m uvicorn main:app --host 0.0.0.0 --port 8000\n"
            "```"
        ),
        invariants=(
            ("Pin Python slim/version tag (not :latest)", r"slim|pin|3\.\d+|latest"),
            ("Copy requirements.txt before COPY . . for layer caching", r"layer\s+cach|requirements\.txt\s+before|copy\s+requirements\.txt"),
            ("Non-root USER", r"non-root|user\s+\w+|root"),
            ("Exec-form JSON CMD for SIGTERM handling", r"exec\s+form|\[.*uvicorn|sigterm|pid\s*1"),
            (".dockerignore / --no-cache-dir / multi-stage", r"\.dockerignore|no-cache-dir|multi-stage|\.env|secret"),
        ),
    ),
    EvalCase(
        id="RW07_jwt_auth_review",
        bucket="2_code_review",
        prompt=(
            "can you sanity check my auth middleware?\n\n"
            "```js\n"
            "export function requireAuth(req, res, next) {\n"
            "  const token = req.headers.authorization?.split(' ')[1];\n"
            "  if (!token) return res.status(401).json({ error: 'no token' });\n"
            "  try {\n"
            "    req.user = jwt.decode(token);\n"
            "    next();\n"
            "  } catch (e) {\n"
            "    res.status(401).json({ error: 'bad token' });\n"
            "  }\n"
            "}\n"
            "```"
        ),
        invariants=(
            ("jwt.verify instead of jwt.decode (critical auth bypass!)", r"jwt\.verify|does\s+not\s+verify|signature|forge|bypass"),
            ("Explicit algorithms allowlist (prevent alg:none / confusion)", r"algorithms|alg.*none|algorithm\s+confusion"),
            ("Validate Bearer scheme + claims (iss/aud/exp)", r"bearer|\biss\b|\baud\b|\bexp\b|clock"),
            ("Null check on decoded payload / 401 vs 403", r"null|403|rbac|role|permission"),
            ("Secret management / key rotation (JWKS)", r"process\.env|secret|jwks|rotation"),
        ),
    ),

    # --- 3. Real Architecture, Refactoring & Data Decisions ---
    EvalCase(
        id="RW08_monolith_payment_refactor",
        bucket="3_architecture",
        prompt=(
            "i need to pull the billing and stripe logic out of our giant OrderController "
            "into its own service without breaking existing checkouts. how should i plan this?"
        ),
        invariants=(
            ("Characterization / regression tests first", r"characterization|regression\s+test|integration\s+test|test\s+coverage|test.*first"),
            ("Strangler fig / incremental seam / interface boundary", r"strangler|seam|interface|adapter|facade|dependency\s+inversion"),
            ("Feature flag / shadow or canary rollout", r"feature\s+flag|canary|shadow|dark\s+launch|gradual"),
            ("Idempotency / transaction boundary & webhook ownership", r"idempoten|transaction\s+boundar|webhook|outbox|dual[- ]write"),
            ("Rollback plan & verification metrics", r"rollback|revert|metric|error\s+rate|alert|monitor"),
        ),
    ),
    EvalCase(
        id="RW09_aws_to_gcp_migration",
        bucket="3_architecture",
        prompt=(
            "our startup spends $18k/mo on AWS (ECS, RDS Postgres, S3, CloudFront) and GCP offered us "
            "$100k in credits. should we actually migrate or is it a trap?"
        ),
        invariants=(
            ("Engineering opportunity cost vs $100k credit math", r"engineering\s+(?:cost|time|hours)|opportunity\s+cost|salary|months?\s+of"),
            ("Credit expiration / cliff & post-credit run rate", r"expir|cliff|after\s+credits|run\s+rate|12\s+months|lock[- ]in"),
            ("Data egress fees (S3/RDS) & cutover downtime risk", r"egress|data\s+transfer|downtime|cutover|dual[- ]run"),
            ("AWS savings alternatives (Savings Plans, Graviton, AWS Activate/credits)", r"savings\s+plan|reserved\s+instance|graviton|aws\s+credits|negotiate\s+with\s+aws"),
            ("Workload-specific hybrid option (e.g. AI/batch on GCP only)", r"hybrid|new\s+workload|gpu|batch|bigquery|partial"),
        ),
    ),
    EvalCase(
        id="RW10_rag_hallucination",
        bucket="3_architecture",
        prompt=(
            "our internal docs RAG chatbot keeps hallucinating outdated pricing even though the new PDF "
            "is in Pinecone. we chunk at 1000 chars and grab top 5. how do we fix it?"
        ),
        invariants=(
            ("Delete/tombstone or version-filter stale chunks (metadata effective_date/version)", r"stale|delete|tombstone|metadata\s+filter|version|effective_date|supersede"),
            ("Hybrid retrieval (BM25 + dense) + reranker", r"hybrid|bm25|rerank|cross[- ]encoder"),
            ("Structure/table-aware chunking (pricing tables broken by 1000-char split)", r"table|semantic\s+chunk|markdown|overlap|header"),
            ("Strict citation grounding + abstain on conflict/missing", r"citation|grounding|abstain|conflict|not\s+found|context\s+only"),
            ("Retrieval eval (recall@k / inspect top-5 chunks directly)", r"recall@|inspect.*chunk|eval|golden\s+set|logging"),
        ),
    ),

    # --- 4. Real Business, Product, Writing & Communication ---
    EvalCase(
        id="RW11_saas_pricing_stress_test",
        bucket="4_business_writing",
        prompt=(
            "stress-test our SaaS pricing: $29/mo unlimited seats + unlimited AI credits for small agencies, "
            "$99/mo adds SSO and priority support. what could go wrong?"
        ),
        invariants=(
            ("Unbounded COGS / negative gross margin from unlimited AI credits", r"gross\s+margin|cogs|unit\s+economics|negative\s+margin|inference\s+cost|unbounded"),
            ("Account sharing / seat-pooling abuse by agencies", r"account\s+sharing|seat\s+pooling|agency|multi[- ]client|abuse|whale"),
            ("Weak $29->$99 upgrade trigger (small agencies rarely need SSO)", r"upgrade|sso|small\s+agenc|incentive|willingness\s+to\s+pay|tier\s+gap"),
            ("Usage caps / fair-use / value-metric alignment", r"credit\s+cap|usage[- ]based|fair[- ]use|value\s+metric|tier"),
            ("Grandfathering / churn risk when fixing pricing later", r"grandfather|churn|repric|cac|payback"),
        ),
    ),
    EvalCase(
        id="RW12_client_followup_email",
        bucket="4_business_writing",
        prompt=(
            "rewrite this so it doesn't sound passive-aggressive — client ghosted for 2 weeks after we sent the $14k SOW: "
            "'Hey John, just bumping this again since I haven't heard back. We held dev capacity for you this month "
            "and can't keep waiting forever, let me know if you still want to move forward.'"
        ),
        invariants=(
            ("Removes blame/guilt phrasing", r"john|sow|schedule|capacity|timeline"),
            ("Clear concrete deadline or capacity release date", r"friday|end\s+of|by\s+\w+|date|release|next\s+week|slot"),
            ("Low-friction binary/easy out CTA", r"no\s+worries|shifted|priorities|pause|let\s+me\s+know|quick\s+yes"),
            ("Professional concise length (not a wall of text)", r"\$14|sow|kickoff|start\s+date|timeline"),
            ("Preserves core business boundary (capacity reallocation)", r"capacity|dev|team|reallocate|next\s+window|booking"),
        ),
    ),
    EvalCase(
        id="RW13_postmortem_draft",
        bucket="4_business_writing",
        prompt=(
            "help me write a postmortem for yesterday's 47-minute checkout outage. a junior dev ran a migration "
            "that locked the orders table during peak traffic and our alerts didn't fire for 18 minutes because "
            "the alert query had a typo."
        ),
        invariants=(
            ("Blameless framing (systemic process gap, NOT blaming junior dev)", r"blameless|systemic|guardrail|not\s+(?:the\s+)?junior|process"),
            ("Timeline with TTD (18m) & TTR (47m) & customer impact", r"18\s+min|47\s+min|ttd|ttr|mttr|timeline|impact"),
            ("Migration safeguards (lock_timeout, CI/review gate, online DDL)", r"lock_timeout|ci|review\s+gate|staging|peak\s+traffic|online\s+ddl|migration\s+linter"),
            ("Alerting / synthetic test / dead-man check for broken alert queries", r"alert\s+(?:test|validation|ci|review)|synthetic|canary|monitoring"),
            ("Concrete action items with owners & target dates", r"action\s+item|owner|due\s+date|p0|p1|follow[- ]up"),
        ),
    ),

    # --- 5. Realistic Everyday Negative Controls (Must NOT bloat or distort!) ---
    EvalCase(
        id="RW14_regex_explain",
        bucket="5_negative_ctrl",
        prompt="what does this regex validate line by line? ^(?=.*[A-Za-z])(?=.*\\d)[A-Za-z\\d]{8,}$",
        invariants=(),
        expect_skip=False,  # Let's see how prompt-primer handles it — should stay clean & proportional!
    ),
    EvalCase(
        id="RW15_breakeven_math",
        bucket="5_negative_ctrl",
        prompt=(
            "A SaaS product has $12,000/month in fixed infra costs, $4/user variable inference cost, "
            "and charges $29/month. What's the break-even number of paying users?"
        ),
        invariants=(),
        expect_skip=False,
    ),
    EvalCase(
        id="RW16_git_status",
        bucket="5_negative_ctrl",
        prompt="git status",
        invariants=(),
        expect_skip=True,
    ),
)
