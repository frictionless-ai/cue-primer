"""Lightweight atomic JSON cache for extracted domain cues."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

def get_default_cache_path() -> Path:
    return Path(
        os.environ.get("CUE_PRIMER_CACHE", "~/.cache/cue-primer/cache.json")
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
    hybrid: bool = True,
) -> str:
    payload = json.dumps(
        {
            "p": prompt.strip(),
            "s": stack,
            "b": backend,
            "m": model,
            "mc": max_cues,
            "mt": max_tokens,
            "hyb": hybrid,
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

    def get(self, key: str) -> list[str] | None:
        data = self._load()
        entry = data.get(key)
        if isinstance(entry, dict) and isinstance(entry.get("cues"), list):
            return [str(c) for c in entry["cues"]]
        return None

    def set(self, key: str, cues: list[str]) -> None:
        data = self._load()
        if key in data:
            del data[key]
        data[key] = {"cues": cues}
        while len(data) > MAX_CACHE_ENTRIES:
            oldest = next(iter(data))
            del data[oldest]
        self._save(data)

    def get_turn_hash(self, conversation_id: str) -> str | None:
        data = self._load()
        entry = data.get(f"turn:{conversation_id}")
        if isinstance(entry, dict) and isinstance(entry.get("hash"), str):
            return entry["hash"]
        return None

    def set_turn_hash(self, conversation_id: str, prompt_hash: str) -> None:
        data = self._load()
        k = f"turn:{conversation_id}"
        if k in data:
            del data[k]
        data[k] = {"hash": prompt_hash}
        while len(data) > MAX_CACHE_ENTRIES:
            oldest = next(iter(data))
            del data[oldest]
        self._save(data)
