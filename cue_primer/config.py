"""Configuration loader/saver for cue-primer."""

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
    "anthropic",
    "gemini",
    "claude-cli",
    "offline",
)

DEFAULT_MODELS = {
    "ollama": "qwen2.5:1.5b",
    "openai-compat": "local-model",
    "anthropic": "claude-haiku-4-5",
    "gemini": "gemini-2.5-flash-lite",
    "claude-cli": "haiku",
    "offline": "lexicon-v1",
}


@dataclass
class Config:
    enabled: bool = True
    backend: str = "ollama"
    model: str = "qwen2.5:1.5b"
    base_url: str = "http://localhost:11434"
    api_key_env: str = ""
    fallback: str = "offline"
    timeout_seconds: float = 6.0
    max_cues: int = 8
    max_tokens: int = 28
    detect_workspace_stack: bool = True
    cache_enabled: bool = True
    skip_dense_prompts: bool = True
    hybrid_lexicon: bool = False
    debug_log: bool = False

    @classmethod
    def from_dict(cls, raw: dict) -> Config:
        valid_keys = {f.name for f in fields(cls)}
        filtered = {k: v for k, v in raw.items() if k in valid_keys}
        return cls(**filtered)

    def to_dict(self) -> dict:
        return asdict(self)


def _apply_env_overrides(cfg: Config) -> Config:
    enabled_env = os.environ.get("CUE_PRIMER_ENABLED")
    if enabled_env is not None:
        cfg.enabled = enabled_env.strip().lower() not in {"0", "false", "no", "off"}
    if os.environ.get("CUE_PRIMER_BACKEND"):
        cfg.backend = os.environ["CUE_PRIMER_BACKEND"].strip()
    if os.environ.get("CUE_PRIMER_MODEL"):
        cfg.model = os.environ["CUE_PRIMER_MODEL"].strip()
    if os.environ.get("CUE_PRIMER_BASE_URL"):
        cfg.base_url = os.environ["CUE_PRIMER_BASE_URL"].strip()
    if os.environ.get("CUE_PRIMER_FALLBACK"):
        cfg.fallback = os.environ["CUE_PRIMER_FALLBACK"].strip()
    hybrid_env = os.environ.get("CUE_PRIMER_HYBRID")
    if hybrid_env is not None:
        cfg.hybrid_lexicon = hybrid_env.strip().lower() not in {"0", "false", "no", "off"}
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
