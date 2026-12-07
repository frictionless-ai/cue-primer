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


def test_expert_brief_parser_sections_leak_guard_and_no_midsentence_cuts():
    raw = (
        "DISCIPLINES:\n- Linux policy routing\n- You are a senior Linux expert\n- Docker networking\n"
        "SITUATION:\n- Container attached to warp-network and publicnet\n- Wants warp-network to always win\n- Not stated: Docker version\n"
        "STANDARDS_AND_MECHANISMS:\n- ip route metric, gw_priority, Mixture of Experts (MoE), IAM principal, policy routing, ip rule\n"
        "EXPERT_METHOD:\n- Inspect the container routing table first\n- Then set endpoint gateway priority on the network\n"
        "INVARIANTS:\n- The default route with the lowest metric wins\n- Interface order is not a stable contract\n"
        "FAILURE_CONDITIONS:\n- The default route with the lowest metric wins every time\n- Relying on --network flag order\n"
        "DELIVERABLES:\n- A network-level setting, not per-container config\n"
        "VERIFICATION:\n- docker exec ip-checker ip route shows warp-network default\n"
        "UNCERTAINTY:\n- gw_priority needs a recent Docker Engine\n"
        "---\n**Real answer:** just do X\n"
    )
    spec = parse_and_sanitize_spec(raw, "docker multiple networks priority", archetype="diagnostics_systems", token_budget=600)
    assert not spec.is_empty()
    assert spec.leak_lines_removed >= 2
    assert all("Real answer" not in b for v in spec.sections.values() for b in v)
    assert all("senior" not in d.lower() for d in spec.sections["DISCIPLINES"])
    assert "Mixture of Experts (MoE)" in spec.primitives and "IAM principal" in spec.primitives
    assert len(spec.sections["FAILURE_CONDITIONS"]) == 1  # near-duplicate of an invariant removed
    assert spec.sections["SITUATION"][-1].startswith("Not stated")
