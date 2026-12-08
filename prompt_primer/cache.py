"""Lightweight atomic JSON cache for dynamically compiled operational primers."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path


def get_default_cache_path() -> Path:
    return Path(
        os.environ.get("PROMPT_PRIMER_CACHE")
        or os.environ.get("CUE_PRIMER_CACHE")
        or "~/.cache/prompt-primer/cache.json"
    ).expanduser()


DEFAULT_CACHE_PATH = get_default_cache_path()
MAX_CACHE_ENTRIES = 512


def make_cache_key(
    prompt: str,
    stack: list[str],
    backend: str,
    model: str,
    max_cues: int,
    max_tokens: int,
    custom_instructions: str | None = None,
) -> str:
    payload = json.dumps(
        {
            "p": prompt.strip(),
            "ci": (custom_instructions or "").strip(),
            "s": stack,
            "b": backend,
            "m": model,
            "mc": max_cues,
            "mt": max_tokens,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


class CueCache:
    """Tiny bounded JSON cache that fails silently on any I/O error."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or get_default_cache_path()

    def _load(self) -> dict[str, dict]:
        try:
            if not self.path.is_file():
                return {}
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save(self, data: dict[str, dict]) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data), encoding="utf-8")
            os.replace(tmp, self.path)
        except Exception:
            pass

    def get_spec(self, key: str) -> dict | None:
        data = self._load()
        entry = data.get(key)
        if isinstance(entry, dict) and isinstance(entry.get("spec"), dict):
            return entry["spec"]
        return None

    def set_spec(self, key: str, spec: dict) -> None:
        data = self._load()
        if key in data:
            del data[key]
        data[key] = {"spec": spec, "cues": spec.get("primitives", [])}
        while len(data) > MAX_CACHE_ENTRIES:
            oldest = next(iter(data))
            del data[oldest]
        self._save(data)
