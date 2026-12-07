from cue_primer.sanitizer import estimate_tokens, sanitize_cues


def test_strips_think_markdown_and_labels():
    raw = "<think>hmm</think>\nDomain cues: `Argon2id`, per-user salt, *constant-time verify*, CSRF token"
    cues = sanitize_cues(raw, "make password login")
    assert cues == ["Argon2id", "per-user salt", "constant-time verify", "CSRF token"]


def test_strips_persona_and_prompt_duplicates():
    raw = (
        "You are an expert senior engineer, Argon2id, password login, "
        "best practices, per-user salt, make sure to validate, constant-time verify"
    )
    cues = sanitize_cues(raw, "make password login")
    assert cues == ["Argon2id", "per-user salt", "constant-time verify"]


def test_respects_none_and_token_budget():
    assert sanitize_cues("NONE", "hello") == []
    assert sanitize_cues("N/A.", "hello") == []

    many = ", ".join(f"invariant-{i} check" for i in range(20))
    cues = sanitize_cues(many, "fix api", max_cues=8, max_tokens=16)
    assert len(cues) <= 8
    assert estimate_tokens(", ".join(cues)) <= 16
