"""Fast (<2ms), non-recursive top-level workspace stack detector."""

from __future__ import annotations

import json
from pathlib import Path


def detect_stack(cwd: str | None) -> list[str]:
    """Inspect top-level project manifests to return up to 3 concise stack tags."""
    if not cwd:
        return []
    root = Path(cwd)
    if not root.is_dir():
        return []

    tags: list[str] = []

    def add(tag: str) -> None:
        if tag not in tags and len(tags) < 3:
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
                add("Next.js")
            elif "react" in deps:
                add("React")
            if "typescript" in deps or (root / "tsconfig.json").is_file():
                add("TypeScript")
            if "fastify" in deps:
                add("Fastify")
            elif "express" in deps:
                add("Express")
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
                content = p.read_text(encoding="utf-8", errors="ignore")[:16384].lower()
                if "fastapi" in content:
                    add("FastAPI")
                elif "django" in content:
                    add("Django")
                elif "flask" in content:
                    add("Flask")
                if "sqlalchemy" in content:
                    add("SQLAlchemy")
                if "torch" in content or "pytorch" in content:
                    add("PyTorch")
                if not any(t in tags for t in ("FastAPI", "Django", "Flask", "Python")):
                    add("Python")
            except Exception:
                add("Python")
            break

    if (root / "Cargo.toml").is_file():
        add("Rust")
    if (root / "go.mod").is_file():
        add("Go")
    if (root / "Dockerfile").is_file() or (root / "docker-compose.yml").is_file() or (root / "compose.yaml").is_file():
        add("Docker")
    if (root / "prisma" / "schema.prisma").is_file() or (root / "schema.prisma").is_file():
        add("Prisma")
    if any(root.glob("*.tf")):
        add("Terraform")

    return tags[:3]
