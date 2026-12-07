"""Configuration loader/saver for cue-primer v2 (Dynamic Opt-In Skill)."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path


def get_default_config_path() -> Path:
    return Path(
        os.environ.get("CUE_PRIMER_CONFIG", "~/.config/cue-primer/config.json")
    ).expanduser()


DEFAULT_CONFIG_PATH = get_default_config_path()

VALID_BACKENDS = (
    "ollama",
    "openai-compat",
    "claude-cli",
    "anthropic",
    "gemini",
    "agent",
)

VALID_DEPTHS = ("auto", "compact", "standard", "deep")
VALID_FORMATS = ("spear", "brief", "mod-ofp")

DEFAULT_MODELS = {
    "ollama": "qwen2.5:1.5b",
    "openai-compat": "local-model",
    "claude-cli": "haiku",
    "anthropic": "claude-haiku-4-5",
    "gemini": "gemini-2.5-flash-lite",
    "agent": "host-agent",
}


@dataclass
class Config:
    backend: str = "ollama"
    model: str = "qwen2.5:1.5b"
    base_url: str = "http://localhost:11434"
    api_key_env: str = ""
    timeout_seconds: float = 60.0
    max_cues: int = 24
    max_tokens: int = 500
    depth: str = "auto"
    default_instructions: str = ""
    primer_format: str = "spear"  # "spear" (v0.4 default) | "brief" (v0.3) | "mod-ofp" (v0.2)
    combine_persona: bool = False  # Optional 4th mode: prepend explicit senior specialist role + primer
    detect_workspace_stack: bool = True
    cache_enabled: bool = True
    debug_log: bool = False

    @classmethod
    def from_dict(cls, raw: dict) -> Config:
        valid_keys = {f.name for f in fields(cls)}
        filtered = {k: v for k, v in raw.items() if k in valid_keys}
        if filtered.get("backend") not in VALID_BACKENDS and "backend" in filtered:
            filtered["backend"] = "ollama"
        return cls(**filtered)

    def to_dict(self) -> dict:
        return asdict(self)


def _apply_env_overrides(cfg: Config) -> Config:
    if os.environ.get("CUE_PRIMER_BACKEND") in VALID_BACKENDS:
        cfg.backend = os.environ["CUE_PRIMER_BACKEND"].strip()
    if os.environ.get("CUE_PRIMER_MODEL"):
        cfg.model = os.environ["CUE_PRIMER_MODEL"].strip()
    if os.environ.get("CUE_PRIMER_BASE_URL"):
        cfg.base_url = os.environ["CUE_PRIMER_BASE_URL"].strip()
    if os.environ.get("CUE_PRIMER_DEPTH") in VALID_DEPTHS:
        cfg.depth = os.environ["CUE_PRIMER_DEPTH"].strip()
    if os.environ.get("CUE_PRIMER_FORMAT") in VALID_FORMATS:
        cfg.primer_format = os.environ["CUE_PRIMER_FORMAT"].strip()
    if os.environ.get("CUE_PRIMER_INSTRUCTIONS"):
        cfg.default_instructions = os.environ["CUE_PRIMER_INSTRUCTIONS"].strip()
    return cfg


def load_config(cwd: str | None = None, config_path: Path | None = None) -> Config:
    """Load global config, merge optional project-local .cue-primer.json, and apply env overrides."""
    path = config_path or get_default_config_path()
    data: dict = {}

    if path.is_file():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data.update(loaded)
        except Exception:
            pass

    if cwd:
        local_cfg = Path(cwd) / ".cue-primer.json"
        if local_cfg.is_file():
            try:
                loaded_local = json.loads(local_cfg.read_text(encoding="utf-8"))
                if isinstance(loaded_local, dict):
                    data.update(loaded_local)
            except Exception:
                pass

    cfg = Config.from_dict(data)
    return _apply_env_overrides(cfg)


def save_config(cfg: Config, config_path: Path | None = None) -> Path:
    """Persist config atomically to disk."""
    path = config_path or get_default_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg.to_dict(), indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path
