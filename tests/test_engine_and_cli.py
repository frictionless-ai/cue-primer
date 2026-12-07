import json
from pathlib import Path

from cue_primer.cache import CueCache
from cue_primer.cli import main as cli_main
from cue_primer.config import Config
from cue_primer.engine import prime_prompt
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


def test_engine_caches_results(tmp_path: Path):
    cache = CueCache(tmp_path / "cache.json")
    cfg = Config(backend="offline", cache_enabled=True)
    r1 = prime_prompt("make password login", config=cfg, cache=cache)
    assert r1.source == "offline"
    assert not r1.skipped

    r2 = prime_prompt("make password login", config=cfg, cache=cache)
    assert r2.source == "cache"
    assert r2.cues == r1.cues


def test_cli_prime_and_doctor_offline(tmp_path: Path, monkeypatch, capsys):
    cfg_path = tmp_path / "cfg.json"
    cfg_path.write_text(json.dumps({"backend": "offline", "cache_enabled": False}), encoding="utf-8")
    monkeypatch.setenv("CUE_PRIMER_CONFIG", str(cfg_path))
    monkeypatch.setenv("CUE_PRIMER_CACHE", str(tmp_path / "c.json"))

    rc = cli_main(["prime", "add payment webhook", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["source"] == "offline"
    assert any("HMAC" in c for c in out["cues"])

    rc_doc = cli_main(["doctor"])
    assert rc_doc == 0
    doc_out = capsys.readouterr().out
    assert "negative_ctrl" in doc_out
