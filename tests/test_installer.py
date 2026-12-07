import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = str(ROOT / "scripts" / "install.py")


def test_installer_merges_and_uninstalls_non_destructively(tmp_path: Path):
    target_dir = tmp_path / "hooks"
    target_dir.mkdir()
    claude_file = target_dir / "claude.hooks.json"
    claude_file.write_text(
        json.dumps(
            {
                "hooks": {
                    "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "echo existing"}]}]
                }
            }
        ),
        encoding="utf-8",
    )

    cfg_file = tmp_path / "config.json"
    env = os.environ.copy()
    env["CUE_PRIMER_CONFIG"] = str(cfg_file)

    proc = subprocess.run(
        [
            sys.executable,
            INSTALLER,
            "--host",
            "claude",
            "--host",
            "antigravity",
            "--non-interactive",
            "--backend",
            "offline",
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
    assert json.loads(cfg_file.read_text(encoding="utf-8"))["backend"] == "offline"

    merged_claude = json.loads(claude_file.read_text(encoding="utf-8"))
    ups = merged_claude["hooks"]["UserPromptSubmit"]
    assert len(ups) == 2
    assert ups[0]["hooks"][0]["command"] == "echo existing"
    assert "--host claude" in ups[1]["hooks"][0]["command"]

    ag_file = target_dir / "antigravity.hooks.json"
    merged_ag = json.loads(ag_file.read_text(encoding="utf-8"))
    assert "cue-primer" in merged_ag
    assert "--host antigravity" in merged_ag["cue-primer"]["PreInvocation"][0]["command"]

    # Uninstall restores existing hook intact
    proc_rm = subprocess.run(
        [
            sys.executable,
            INSTALLER,
            "--uninstall",
            "--host",
            "claude",
            "--host",
            "antigravity",
            "--target-dir",
            str(target_dir),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_rm.returncode == 0
    after_claude = json.loads(claude_file.read_text(encoding="utf-8"))
    assert len(after_claude["hooks"]["UserPromptSubmit"]) == 1
    assert after_claude["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"] == "echo existing"
    after_ag = json.loads(ag_file.read_text(encoding="utf-8"))
    assert "cue-primer" not in after_ag
