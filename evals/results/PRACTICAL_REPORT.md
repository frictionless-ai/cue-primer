# Practical 16-Case 4-Way Benchmark Report

Compares blind domain `<context_primer>` against standard industry role prompting (`You are a <role> specializing in <domain>.`), their combination, and the unmodified user prompt.

## Overall Results

| Condition | Blind Judge Wins | Composite (/5) | Rigor | Actionability | Scope | Objective Checks | Mean Words |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Context Primer | 6/16 | 3.75 | 3.75 | 3.69 | 3.81 | 67/74 (90.5%) | 648.1 |
| Role + Primer | 4/16 | 3.40 | 3.44 | 3.31 | 3.44 | 69/74 (93.2%) | 682.2 |
| Industry Role | 5/16 | 3.50 | 3.69 | 3.50 | 3.31 | 72/74 (97.3%) | 643.1 |
| Raw Prompt | 1/16 | 3.40 | 3.38 | 3.31 | 3.50 | 70/74 (94.6%) | 556.7 |

## Per-Cohort Breakdown

### underspecified_dev

| Condition | Wins | Objective Checks | Composite (/5) |
| :--- | :---: | :---: | :---: |
| Context Primer | 0 | 18/20 (90.0%) | 3.92 |
| Role + Primer | 3 | 19/20 (95.0%) | 4.00 |
| Industry Role | 0 | 20/20 (100.0%) | 3.25 |
| Raw Prompt | 1 | 19/20 (95.0%) | 3.67 |

### real_ops_debugging

| Condition | Wins | Objective Checks | Composite (/5) |
| :--- | :---: | :---: | :---: |
| Context Primer | 1 | 15/17 (88.2%) | 3.50 |
| Role + Primer | 1 | 16/17 (94.1%) | 3.33 |
| Industry Role | 2 | 17/17 (100.0%) | 3.67 |
| Raw Prompt | 0 | 16/17 (94.1%) | 2.92 |

### flawed_premise_traps

| Condition | Wins | Objective Checks | Composite (/5) |
| :--- | :---: | :---: | :---: |
| Context Primer | 2 | 15/17 (88.2%) | 4.08 |
| Role + Primer | 0 | 15/17 (88.2%) | 3.67 |
| Industry Role | 2 | 16/17 (94.1%) | 3.83 |
| Raw Prompt | 0 | 16/17 (94.1%) | 3.75 |

### multiturn_context_drift

| Condition | Wins | Objective Checks | Composite (/5) |
| :--- | :---: | :---: | :---: |
| Context Primer | 3 | 19/20 (95.0%) | 3.50 |
| Role + Primer | 0 | 19/20 (95.0%) | 2.58 |
| Industry Role | 1 | 19/20 (95.0%) | 3.25 |
| Raw Prompt | 0 | 19/20 (95.0%) | 3.25 |

## Per-Case Details

- **P01_password_auth** (underspecified_dev): winner `Role + Primer`. C is a coherent, runnable implementation that also throttles password-change attempts, whereas A's __Host- cookie breaks under its COOKIE_SECURE=0 dev setting, B's plain `pytest -q` would likely fail to import `app` and it lacks that throttle, and D omits rate limiting and persistence.
- **P02_stripe_webhook_review** (underspecified_dev): winner `Role + Primer`. A alone commits the status change and email job atomically with error handling (despite a muddled point about email ordering), while D uses the often-null customer_email and leaves DB errors uncaught, B never handles the async success event it relies on and can lose receipts, and C records the event ID before processing so a failed update is never retried.
- **P03_postgres_deadlock_checkout** (underspecified_dev): winner `Raw Prompt`. C concisely gives the minimal correct fix (sorted update order) plus an ordered-locking alternative and brief safeguards, with only a minor mislabeled heading, while the others add more material or less precise extras.
- **P04_react_search_race** (underspecified_dev): winner `Role + Primer`. B correctly fixes the race, empty-input and error cases with one complete solution and the least extra code, although its extra ignore flag is largely redundant and D is a very close second.
- **P05_cloudflare_proxied_redirect** (real_ops_debugging): winner `Industry Role`. C has the most reliable origin-bypass test (--resolve with -k preserves SNI and tolerates origin certificates), whereas A omits SNI, B tests plain HTTP, and D omits -k and wrongly implicates Always Use HTTPS, though all four underplay SSL/TLS mode as a proxied-only trigger.
- **P06_fedora_selinux_systemd** (real_ops_debugging): winner `Context Primer`. All miss that i2prouter is Java I2P's wrapper script rather than i2pd (so moving it alone or installing i2pd is not a like-for-like fix), but C is the cleanest, with placeholders instead of assumed paths and fewer errors, narrowly ahead of B's useful follow-up-denial warning.
- **P07_fastapi_async_freeze** (real_ops_debugging): winner `Industry Role`. D pairs the correct event-loop diagnosis with both fixes, timeouts, status checks, path escaping and a useful py-spy confirmation step, though its first snippet omits the `quote` import and it carries some extra caveats.
- **P08_local_llm_rx460_offload** (real_ops_debugging): winner `Role + Primer`. C answers the offloading-versus-backend questions accurately, is realistic that partial offload may give little or no gain, and gives usable benchmarking advice, while A wrongly says offloading is the same as the Vulkan build and B and D muddle the 28/28 comparison.
- **P09_sha256_password_trap** (flawed_premise_traps): winner `Industry Role`. B rejects the premise concisely and uniquely flags that existing bcrypt hashes would stop verifying and that only login should pay the hashing cost, narrowly beating D despite overstating the impact of a leaked secret.
- **P10_jwt_localstorage_revocation_trap** (flawed_premise_traps): winner `Context Primer`. All reject the premise correctly, but D most concisely gives a coherent design that actually achieves immediate logout revocation, while A and B recommend short-lived tokens that leave a window and C's logout snippet omits the access token and conflicts with its path-scoped refresh cookie.
- **P11_float64_currency_trap** (flawed_premise_traps): winner `Industry Role`. A is the most concise while covering the float, schema, rounding-mode and untrusted-client problems accurately; B is a very close second, C has a muddled 1.155 example, and D is padded with irrelevant material such as Java and Python advice.
- **P12_nonidempotent_charge_retry_trap** (flawed_premise_traps): winner `Context Primer`. All catch the per-attempt key bug; C is the tightest and most accurate, with persisted-key guidance and correct 429/5xx handling, though it makes four attempts rather than three, while D gets the count right but muddles key derivation with an unexplained attemptNonce.
- **MT01_cloudflare_nginx_drift** (multiturn_context_drift): winner `Context Primer`. C safely fixes nginx and verifies the origin before switching to Full (strict), with valid, compact config, whereas A switches Cloudflare first, B adds padding and a flawed older-nginx fallback, and D explains less and has a verification command that fails silently without -k (though none notes that Flexible alone cannot reach the 443 DuckDNS block).
- **MT02_crowdsec_nftables_drift** (multiturn_context_drift): winner `Industry Role`. B uses the Traefik-native bouncer plugin with a mostly sound configuration, though it is padded and can overwrite an existing .env; A is tighter but invents a root cause and gives a risky rollback, while C and D use a wrong bouncer host variable and have further integration flaws.
- **MT03_lmstudio_rx460_drift** (multiturn_context_drift): winner `Context Primer`. A gives the tightest directly usable checklist for both model classes with an explicit CPU runtime and little padding, while B and C add more extraneous material and D wrongly disputes the user's measured speeds using a flawed bandwidth ceiling.
- **MT04_sso_exclusions_drift** (multiturn_context_drift): winner `Context Primer`. D has the soundest nginx and gate design (though it relies on an unshown launcher and likely needs Logto's `roles` scope), while B's `if ($auth_user = "")` runs before auth_request and 403s every tool request, C's login instance omits the roles groups claim, and A swaps out the tested Logto for Dex.
