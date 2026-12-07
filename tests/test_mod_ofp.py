from pathlib import Path

from cue_primer.classifier import classify_prompt
from cue_primer.config import Config
from cue_primer.engine import prime_skill_invocation
from cue_primer.sanitizer import parse_and_sanitize_spec, serialize_brief
from cue_primer.session import load_session, update_session_from_turn
from evals.ground_truth35 import GROUND_TRUTH_CHECKS, score_ground_truth


def test_classifier_assigns_archetypes_and_adaptive_budgets():
    cfg = Config()
    c_empty = classify_prompt("   ", cfg)
    assert c_empty.skip is True and c_empty.tier == "skip"

    c_diag = classify_prompt(
        "in docker i have a container attached to multiple networks, how do i configure route priority?",
        cfg,
    )
    assert not c_diag.skip
    assert c_diag.archetype == "diagnostics_systems"
    assert c_diag.token_budget >= 380

    c_hw = classify_prompt(
        "I have 32GB RAM and 6-core i7 CPU running a 7B GGUF at 2 tok/s in llama.cpp with 4096 context window. Optimize it.",
        cfg,
    )
    assert c_hw.archetype == "hardware_perf_optimization"

    c_custom = classify_prompt("Optimize query", cfg, custom_instructions="Write a 3-point SQL index primer")
    assert c_custom.archetype == "custom_instructed"
    assert c_custom.token_budget >= 560


def test_spear_parser_preserves_functional_specialist_subspaces_and_strips_env_leaks():
    raw = (
        "SPECIALIST_PROFILE:\n"
        "- Operate as a POSIX shell & HashiCorp Nomad systems engineer. Audit redirection privilege boundaries first.\n"
        "MLP_SUBSPACES:\n"
        "- [Shell & Quoting]: quoted heredoc <<'EOF', sudo tee, mkdir -p, Mixture of Experts (MoE), IAM principal\n"
        "- [Nomad HCL]: bootstrap_expect, go-sockaddr GetPrivateIP, nomad config validate\n"
        "CONTRASTIVE_INVARIANTS:\n"
        "- Shell '>' redirection runs as the caller UID before sudo — avoid sudo cat > /etc/nomad.d/nomad.hcl.\n"
        "- Working directory /tmp, Linux fc44.x86_64 host metadata leak line\n"
        "EPISTEMIC_BOUNDARIES:\n"
        "- Unstated (do not assume): Nomad version, Linux distro.\n"
        "SCOPE_CONTRACT:\n"
        "- Deliverable & format: single bash command writing verbatim HCL.\n"
        "---\n"
        "**Real answer:** sudo tee ...\n"
    )
    spec = parse_and_sanitize_spec(raw, "save nomad.hcl in one bash command", archetype="architecture_design", token_budget=500)
    assert not spec.is_empty()
    assert spec.leak_lines_removed >= 3  # /tmp env leak + --- + Real answer
    rendered = serialize_brief(spec)
    assert "/tmp" not in rendered and "Real answer" not in rendered
    assert "POSIX shell & HashiCorp Nomad systems engineer" in rendered
    assert "Mixture of Experts (MoE)" in spec.primitives
    assert "IAM principal" in spec.primitives
    assert "bootstrap_expect" in spec.primitives


def test_multiturn_session_state_and_with_persona_combination(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(
        "cue_primer.engine.generate_raw_cues",
        lambda *a, **kw: (
            "SPECIALIST_PROFILE:\n- Operate as a Cloudflare edge diagnostics specialist.\n"
            "MLP_SUBSPACES:\n- [Edge]: Redirect Rules, SSL Flexible vs Full (strict), Location header\n"
            "CONTRASTIVE_INVARIANTS:\n- DNS records never emit HTTP 301 Location headers — avoid blaming DuckDNS DNS.\n"
            "SCOPE_CONTRACT:\n- Deliverable & format: tight step-by-step fix."
        ),
    )
    cfg = Config(backend="ollama", cache_enabled=False)
    _, r1 = prime_skill_invocation(
        "--session s1 Without the fluff, on 32GB RAM + Traefik v3. Do NOT suggest Cloudflare Tunnel.",
        config=cfg,
        sessions_dir=tmp_path,
    )
    assert r1.session_turn == 1

    _, r2 = prime_skill_invocation(
        "--session s1 --with-persona Confirmed grey-cloud works; actually SSL was Flexible.",
        config=cfg,
        sessions_dir=tmp_path,
    )
    assert r2.session_turn == 2
    assert "You are a world-class principal expert" in r2.injected_text
    assert "Session State Ledger (Turn 2" in r2.injected_text
    assert "Do NOT suggest Cloudflare Tunnel" in r2.injected_text

    st = load_session("s1", base_dir=tmp_path)
    update_session_from_turn(st, "tested curl")
    assert st.turn_count == 3


def test_ground_truth35_covers_all_35_prompts():
    assert len(GROUND_TRUTH_CHECKS) == 35
    res = score_ground_truth(
        "ARC01_chatgpt",
        "sudo mkdir -p /etc/nomad.d && sudo tee /etc/nomad.d/nomad.hcl >/dev/null <<'EOF'\n{{ GetPrivateIP }} 172.245.88.16\nEOF",
    )
    assert res["passed"] == 4 and res["total"] == 4
