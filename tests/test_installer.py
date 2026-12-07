import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = str(ROOT / "scripts" / "install.py")


def test_installer_links_and_uninstalls_skill_across_harnesses(tmp_path: Path):
    target_dir = tmp_path / "skills_root"
    cfg_file = tmp_path / "config.json"
    env = os.environ.copy()
    env["CUE_PRIMER_CONFIG"] = str(cfg_file)

    proc = subprocess.run(
        [
            sys.executable,
            INSTALLER,
            "--host",
            "agents",
            "--host",
            "claude",
            "--host",
            "antigravity",
            "--non-interactive",
            "--backend",
            "ollama",
            "--model",
            "qwen2.5:1.5b",
            "--target-dir",
            str(target_dir),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert cfg_file.is_file()
    assert json.loads(cfg_file.read_text(encoding="utf-8"))["backend"] == "ollama"

    for host in ("agents", "claude", "antigravity"):
        skill_md = target_dir / host / "cue-primer" / "SKILL.md"
        assert skill_md.is_file()

    proc_rm = subprocess.run(
        [
            sys.executable,
            INSTALLER,
            "--uninstall",
            "--host",
            "all",
            "--target-dir",
            str(target_dir),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_rm.returncode == 0, proc_rm.stderr
    for host in ("agents", "claude", "antigravity"):
        assert not (target_dir / host / "cue-primer").exists()
