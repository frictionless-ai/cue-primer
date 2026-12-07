from cue_primer.lexicon import retrieve_cues


def test_lexicon_recalls_coding_and_noncoding_cues():
    auth = retrieve_cues("make password login")
    assert any("Argon2id" in c for c in auth)

    webhook = retrieve_cues("add payment webhook")
    assert any("HMAC" in c for c in webhook)
    assert any("idempotency" in c.lower() for c in webhook)

    raci = retrieve_cues("who owns what on the launch")
    assert any("RACI" in c for c in raci)

    contract = retrieve_cues("review this SaaS contract")
    assert any("liability" in c.lower() for c in contract)


def test_lexicon_returns_empty_for_unrelated_chatter():
    assert retrieve_cues("what is the capital of mars") == []
    assert retrieve_cues("purple elephant banana") == []
