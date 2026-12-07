import json
from pathlib import Path

from cue_primer.arg_parser import parse_skill_args
from cue_primer.cache import CueCache
from cue_primer.cli import main as cli_main
from cue_primer.config import Config
from cue_primer.engine import prime_prompt, prime_skill_invocation
from cue_primer.workspace import detect_stack


def test_detect_stack_reads_top_level_manifests(tmp_path: Path):
    (tmp_path / "package.json").write_text(
        json.dumps({"dependencies": {"react": "18.0.0", "next": "14.0.0", "prisma": "5.0.0"}}),
        encoding="utf-8",
    )
    (tmp_path / "tsconfig.json").write_text("{}", encoding="utf-8")
    stack = detect_stack(str(tmp_path))
    assert "Next.js" in stack
    assert "TypeScript" in stack
    assert len(stack) <= 3


def test_parse_skill_args_preserves_prompts_and_extracts_custom_instructions():
    c_bullet = parse_skill_args("- 32GB RAM\n- 6-core i7\nOptimize llama.cpp in LMStudio")
    assert c_bullet.custom_instructions is None
    assert c_bullet.prompt.startswith("- 32GB RAM")

    c_acme = parse_skill_args("acme: error: 400 :: urn:ietf:params:acme:error:tls :: 170.9.225.137")
    assert c_acme.custom_instructions is None
    assert ":: urn:ietf" in c_acme.prompt

    c_bracket = parse_skill_args("[primer: Write a 3-section red-team audit primer] Review this webhook handler")
    assert c_bracket.custom_instructions == "Write a 3-section red-team audit primer"
    assert c_bracket.prompt == "Review this webhook handler"

    c_flag = parse_skill_args('--how "Focus on NT syscalls" --primer-only Why does WINE not emulate the kernel?')
    assert c_flag.primer_only is True
    assert c_flag.custom_instructions == "Focus on NT syscalls"
    assert c_flag.prompt == "Why does WINE not emulate the kernel?"


def test_engine_caches_default_and_custom_primers_separately(monkeypatch, tmp_path: Path):
    calls = {"n": 0}

    def fake_gen(prompt, stack, cfg, archetype="general_technical", tier="deep", custom_instructions=None):
        calls["n"] += 1
        if custom_instructions:
            return "1. Custom Audit\n2. `HMAC-SHA256`, `idempotency key`"
        return (
            "DISCIPLINES:\n- Webhook security\n- Payment event processing\n"
            "SITUATION:\n- User wants to add a payment webhook\n- Not stated: provider\n"
            "STANDARDS_AND_MECHANISMS:\n- raw-body HMAC, replay timestamp window, idempotency key\n"
            "EXPERT_METHOD:\n- Verify raw body HMAC before JSON parsing\n"
            "INVARIANTS:\n- Parsing JSON before HMAC verification breaks signature byte fidelity\n"
            "DELIVERABLES:\n- Minimal webhook verification handler\n"
        )

    monkeypatch.setattr("cue_primer.engine.generate_raw_cues", fake_gen)
    cache = CueCache(tmp_path / "cache.json")
    cfg = Config(backend="ollama", cache_enabled=True)

    r1 = prime_prompt("add payment webhook", config=cfg, cache=cache)
    r2 = prime_prompt("add payment webhook", config=cfg, cache=cache)
    assert r1.source == "ollama" and r2.source == "cache"
    assert calls["n"] == 1

    inv, r_custom = prime_skill_invocation(
        "[primer: Write a 2-line security checklist] add payment webhook",
        config=cfg,
        cache=cache,
    )
    assert inv.custom_instructions == "Write a 2-line security checklist"
    assert r_custom.mode == "custom"
    assert calls["n"] == 2


def test_cli_prime_json_and_agent_doctor(tmp_path: Path, monkeypatch, capsys):
    cfg_path = tmp_path / "cfg.json"
    cfg_path.write_text(json.dumps({"backend": "agent", "cache_enabled": False}), encoding="utf-8")
    monkeypatch.setenv("CUE_PRIMER_CONFIG", str(cfg_path))

    rc_doc = cli_main(["doctor"])
    assert rc_doc == 0
    assert "SKILL.md" in capsys.readouterr().out

    monkeypatch.setattr(
        "cue_primer.engine.generate_raw_cues",
        lambda *a, **kw: "DISCIPLINES:\n- Password authentication\nSITUATION:\n- Wants password login\nSTANDARDS_AND_MECHANISMS:\n- Argon2id, per-user salt, constant-time compare\nINVARIANTS:\n- Never log plaintext secrets\nDELIVERABLES:\n- Minimal login flow\n",
    )
    rc_p = cli_main(["prime", "--backend", "ollama", "--json", "make password login"])
    assert rc_p == 0
    out = json.loads(capsys.readouterr().out)
    assert out["mode"] == "default"
    assert "Argon2id" in out["cues"]
