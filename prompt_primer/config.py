"""Configuration loader/saver for prompt-primer (Dynamic Opt-In Skill & CLI)."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path


def _env_or_legacy(primary: str, legacy: str) -> str | None:
    return os.environ.get(primary) or os.environ.get(legacy)


def get_default_config_path() -> Path:
    explicit = _env_or_legacy("PROMPT_PRIMER_CONFIG", "CUE_PRIMER_CONFIG")
    if explicit:
        return Path(explicit).expanduser()
    primary = Path("~/.config/prompt-primer/config.json").expanduser()
    legacy = Path("~/.config/cue-primer/config.json").expanduser()
    if not primary.is_file() and legacy.is_file():
        return legacy
    return primary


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
    primer_format: str = "spear"  # "spear" (default) | "brief" | "mod-ofp"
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
    backend_env = _env_or_legacy("PROMPT_PRIMER_BACKEND", "CUE_PRIMER_BACKEND")
    if backend_env in VALID_BACKENDS:
        cfg.backend = backend_env.strip()
    model_env = _env_or_legacy("PROMPT_PRIMER_MODEL", "CUE_PRIMER_MODEL")
    if model_env:
        cfg.model = model_env.strip()
    url_env = _env_or_legacy("PROMPT_PRIMER_BASE_URL", "CUE_PRIMER_BASE_URL")
    if url_env:
        cfg.base_url = url_env.strip()
    depth_env = _env_or_legacy("PROMPT_PRIMER_DEPTH", "CUE_PRIMER_DEPTH")
    if depth_env in VALID_DEPTHS:
        cfg.depth = depth_env.strip()
    fmt_env = _env_or_legacy("PROMPT_PRIMER_FORMAT", "CUE_PRIMER_FORMAT")
    if fmt_env in VALID_FORMATS:
        cfg.primer_format = fmt_env.strip()
    inst_env = _env_or_legacy("PROMPT_PRIMER_INSTRUCTIONS", "CUE_PRIMER_INSTRUCTIONS")
    if inst_env:
        cfg.default_instructions = inst_env.strip()
    return cfg


def load_config(cwd: str | None = None, config_path: Path | None = None) -> Config:
    """Load global config, merge optional project-local .prompt-primer.json, and apply env overrides."""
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
        for fname in (".prompt-primer.json", ".cue-primer.json"):
            local_cfg = Path(cwd) / fname
            if local_cfg.is_file():
                try:
                    loaded_local = json.loads(local_cfg.read_text(encoding="utf-8"))
                    if isinstance(loaded_local, dict):
                        data.update(loaded_local)
                        break
                except Exception:
                    pass

    cfg = Config.from_dict(data)
    return _apply_env_overrides(cfg)


def save_config(cfg: Config, config_path: Path | None = None) -> Path:
    """Persist config atomically to disk."""
    path = config_path or Path(
        _env_or_legacy("PROMPT_PRIMER_CONFIG", "CUE_PRIMER_CONFIG")
        or "~/.config/prompt-primer/config.json"
    ).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg.to_dict(), indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path
