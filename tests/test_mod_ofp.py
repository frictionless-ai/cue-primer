from cue_primer.classifier import classify_prompt
from cue_primer.config import Config
from cue_primer.sanitizer import parse_and_sanitize_spec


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
    assert c_diag.token_budget >= 320

    c_hw = classify_prompt(
        "I have 32GB RAM and 6-core i7 CPU running a 7B GGUF at 2 tok/s in llama.cpp with 4096 context window. Optimize it.",
        cfg,
    )
    assert c_hw.archetype == "hardware_perf_optimization"

    c_custom = classify_prompt("Optimize query", cfg, custom_instructions="Write a 3-point SQL index primer")
    assert c_custom.archetype == "custom_instructed"
    assert c_custom.token_budget >= 520


def test_parse_and_sanitize_spec_preserves_moe_and_deduplicates_axes():
    raw = (
        "EXPERT_METHODOLOGY: You are a senior Linux expert with 20 years of experience. Trace netfilter hooks and ip route metric tables first.\n"
        "MLP_PRIMITIVES: ip route metric, gw_priority, Mixture of Experts (MoE), IAM principal, policy routing, ip rule\n"
        "INVARIANTS_AND_TRAPS: Default gateway follows lowest metric value; container network interface order is non-deterministic unless gw_priority is set\n"
        "FAILURE_TRAPS: Default gateway follows lowest metric value; assuming --network flag order guarantees default route across restarts\n"
        "VERIFICATION_AND_SCOPE: Exact docker network connect --driver-opt com.docker.network.endpoint.gw_priority commands and verification."
    )
    spec = parse_and_sanitize_spec(raw, "docker multiple networks priority", archetype="diagnostics_systems", token_budget=440)
    assert not spec.is_empty()
    assert "you are a senior" not in spec.methodology.lower()
    assert "Mixture of Experts (MoE)" in spec.primitives
    assert "IAM principal" in spec.primitives
    assert len(spec.invariants) == 2
    assert len(spec.failure_traps) == 1
    assert "gw_priority" in spec.deliverables
    assert spec.density_score > 0.5
