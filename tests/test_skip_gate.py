from cue_primer.config import Config
from cue_primer.skip_gate import should_skip


def test_skips_trivial_and_conversational_prompts():
    cfg = Config()
    skip_cases = [
        "",
        "   ",
        "ok",
        "Thanks, that worked!",
        "lgtm",
        "/commit",
        "git status",
        "run tests",
        "what is 17 * 24?",
        "convert 100 fahrenheit to celsius",
        "write a haiku about rain",
        "summarize in one sentence what HTTP 404 means",
        "make password login !raw",
        "add redis cache [no-cues]",
    ]
    for prompt in skip_cases:
        skipped, reason = should_skip(prompt, cfg)
        assert skipped, f"Expected skip for {prompt!r}, got reason={reason!r}"


def test_skips_already_dense_spec_when_enabled():
    cfg = Config(skip_dense_prompts=True)
    dense = (
        "Implement password hashing using Argon2id with per-user 16-byte salt, "
        "constant-time verification, HttpOnly SameSite=Lax session cookies, "
        "and strict rate limiting <= 5 attempts per minute in under 20 lines."
    )
    skipped, reason = should_skip(dense, cfg)
    assert skipped and reason == "already_dense"

    dense_eval = (
        "Write a Python helper under 20 lines using Argon2id with per-user 16-byte salt, "
        "constant-time verification, and rate-limit tracking <= 5 attempts per minute."
    )
    skipped_eval, reason_eval = should_skip(dense_eval, cfg)
    assert skipped_eval and reason_eval == "already_dense"


def test_fires_on_lazy_domain_prompts():
    cfg = Config()
    lazy_cases = [
        "make password login",
        "add payment webhook",
        "fix slow postgres query",
        "who owns what on the launch",
        "review this SaaS contract",
        "help me negotiate salary",
        "make a mobile nav menu",
        "add rate limit",
    ]
    for prompt in lazy_cases:
        skipped, reason = should_skip(prompt, cfg)
        assert not skipped, f"Expected NOT skipped for {prompt!r}, got {reason!r}"
