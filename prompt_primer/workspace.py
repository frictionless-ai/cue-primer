"""Fast (<3ms), non-recursive version-grounded workspace stack & architecture detector."""

from __future__ import annotations

import json
import re
from pathlib import Path

_VER_CLEAN_RE = re.compile(r"[^\d.]")
_COMPOSE_IMG_RE = re.compile(r"(?m)^\s*image:\s*['\"]?([a-zA-Z0-9._/-]+(?::[a-zA-Z0-9._-]+)?)")
_GO_VER_RE = re.compile(r"(?m)^go\s+(\d+\.\d+)")
_PY_DEP_RE = re.compile(r"(?i)\b(fastapi|django|flask|sqlalchemy|pydantic|pyqt6|pyside6|torch|litellm|uvicorn)\b[^\n,\"']{0,18}?(\d+\.\d+)?")


def _major_minor(raw: str) -> str:
    m = re.search(r"(\d+(?:\.\d+)?)", str(raw or ""))
    return m.group(1) if m else ""


def detect_stack(cwd: str | None) -> list[str]:
    """Inspect top-level project manifests & compose files to return up to 6 version-grounded stack tags."""
    if not cwd:
        return []
    root = Path(cwd)
    if not root.is_dir():
        return []

    tags: list[str] = []

    def add(tag: str) -> None:
        if tag and tag not in tags and len(tags) < 6:
            tags.append(tag)

    pkg_path = root / "package.json"
    if pkg_path.is_file():
        try:
            data = json.loads(pkg_path.read_text(encoding="utf-8", errors="ignore")[:32768])
            deps = {}
            for key in ("dependencies", "devDependencies"):
                if isinstance(data.get(key), dict):
                    deps.update(data[key])
            if "next" in deps:
                ver = _major_minor(deps.get("next", ""))
                router = "App Router" if ((root / "app").is_dir() or (root / "src" / "app").is_dir()) else (
                    "Pages Router" if ((root / "pages").is_dir() or (root / "src" / "pages").is_dir()) else ""
                )
                label = f"Next.js {ver}".strip() + (f" ({router})" if router else "")
                add(label)
            elif "react" in deps:
                ver = _major_minor(deps.get("react", ""))
                add(f"React {ver}".strip())
            if "typescript" in deps or (root / "tsconfig.json").is_file():
                add("TypeScript")
            if "fastify" in deps:
                add(f"Fastify {_major_minor(deps.get('fastify', ''))}".strip())
            elif "express" in deps:
                add(f"Express {_major_minor(deps.get('express', ''))}".strip())
            elif "hono" in deps:
                add("Hono")
            if "prisma" in deps or "@prisma/client" in deps:
                add("Prisma")
            if not tags:
                add("Node.js")
        except Exception:
            add("Node.js")

    for py_manifest in ("pyproject.toml", "requirements.txt"):
        p = root / py_manifest
        if p.is_file():
            try:
                content = p.read_text(encoding="utf-8", errors="ignore")[:16384]
                canonical = {
                    "fastapi": "FastAPI",
                    "django": "Django",
                    "flask": "Flask",
                    "sqlalchemy": "SQLAlchemy",
                    "pydantic": "Pydantic",
                    "pyqt6": "PyQt6",
                    "pyside6": "PySide6",
                    "torch": "PyTorch",
                    "litellm": "LiteLLM",
                }
                found_py = False
                for m in _PY_DEP_RE.finditer(content):
                    name = canonical.get(m.group(1).lower())
                    if name:
                        ver = m.group(2) or ""
                        add(f"{name} {ver}".strip())
                        found_py = True
                if not found_py:
                    add("Python")
            except Exception:
                add("Python")
            break

    cargo = root / "Cargo.toml"
    if cargo.is_file():
        try:
            ct = cargo.read_text(encoding="utf-8", errors="ignore")[:16384].lower()
            crates = [c for c in ("tokio", "axum", "actix-web", "serde", "sqlx") if c in ct][:2]
            add(f"Rust ({', '.join(crates)})" if crates else "Rust")
        except Exception:
            add("Rust")

    gomod = root / "go.mod"
    if gomod.is_file():
        try:
            gm = gomod.read_text(encoding="utf-8", errors="ignore")[:4096]
            m = _GO_VER_RE.search(gm)
            add(f"Go {m.group(1)}" if m else "Go")
        except Exception:
            add("Go")

    for comp in ("docker-compose.yml", "docker-compose.yaml", "compose.yaml", "compose.yml"):
        cp = root / comp
        if cp.is_file():
            try:
                imgs = [m.group(1).split("/")[-1] for m in _COMPOSE_IMG_RE.finditer(cp.read_text(encoding="utf-8", errors="ignore")[:12288])][:3]
                add(f"Docker Compose ({', '.join(imgs)})" if imgs else "Docker")
            except Exception:
                add("Docker")
            break
    else:
        if (root / "Dockerfile").is_file():
            add("Docker")

    if (root / "prisma" / "schema.prisma").is_file() or (root / "schema.prisma").is_file():
        add("Prisma")
    if any(root.glob("*.tf")):
        add("Terraform")

    return tags[:6]
