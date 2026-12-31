"""Deterministic technology detection from ingested file paths.

No LLM, no network: every detected technology carries the files that
prove it. Conflicts are kept (monorepos really can have both).
"""

from __future__ import annotations

from typing import Any

# filename (lowercase) -> (technology, kind)
_MARKERS: dict[str, tuple[str, str]] = {
    "pyproject.toml": ("Python", "language"),
    "requirements.txt": ("Python", "language"),
    "setup.py": ("Python", "language"),
    "pom.xml": ("Java", "language"),
    "build.gradle": ("Java", "language"),
    "build.gradle.kts": ("Java", "language"),
    "package.json": ("JavaScript/TypeScript", "language"),
    "go.mod": ("Go", "language"),
    "cargo.toml": ("Rust", "language"),
    "composer.json": ("PHP", "language"),
    "gemfile": ("Ruby", "language"),
    "dockerfile": ("Docker", "tool"),
    "docker-compose.yml": ("Docker Compose", "tool"),
    "docker-compose.yaml": ("Docker Compose", "tool"),
    "application.properties": ("Spring Boot", "framework"),
    "application.yml": ("Spring Boot", "framework"),
    "application.yaml": ("Spring Boot", "framework"),
    "manage.py": ("Django", "framework"),
    "angular.json": ("Angular", "framework"),
    "vite.config.ts": ("Vite", "tool"),
    "vite.config.js": ("Vite", "tool"),
    "next.config.js": ("Next.js", "framework"),
    "next.config.ts": ("Next.js", "framework"),
    "main.tf": ("Terraform", "iac"),
}

_EXTENSION_TECH: dict[str, tuple[str, str]] = {
    ".py": ("Python", "language"),
    ".java": ("Java", "language"),
    ".js": ("JavaScript/TypeScript", "language"),
    ".ts": ("JavaScript/TypeScript", "language"),
    ".tsx": ("JavaScript/TypeScript", "language"),
    ".go": ("Go", "language"),
    ".rs": ("Rust", "language"),
    ".php": ("PHP", "language"),
    ".rb": ("Ruby", "language"),
    ".tf": ("Terraform", "iac"),
}


def detect_technologies(paths: list[str]) -> list[dict[str, Any]]:
    """Return detected technologies with file evidence, sorted by name."""
    evidence: dict[str, dict[str, Any]] = {}

    def _add(name: str, kind: str, path: str) -> None:
        entry = evidence.setdefault(name, {"name": name, "kind": kind, "evidence": []})
        if path not in entry["evidence"]:
            entry["evidence"].append(path)

    for raw in paths:
        path = str(raw).replace("\\", "/")
        lower = path.lower()
        filename = lower.rsplit("/", 1)[-1]
        if filename in _MARKERS:
            name, kind = _MARKERS[filename]
            _add(name, kind, path)
        if "/.github/workflows/" in f"/{lower}" or lower.startswith(".github/workflows/"):
            _add("GitHub Actions", "ci", path)
        if lower.endswith((".yaml", ".yml")) and ("/k8s/" in f"/{lower}" or lower.startswith("k8s/")):
            _add("Kubernetes", "iac", path)
        for ext, (name, kind) in _EXTENSION_TECH.items():
            if filename.endswith(ext):
                _add(name, kind, path)
                break

    # Evidence is capped for report size; counts stay honest via len in UI if needed.
    for entry in evidence.values():
        entry["evidence"] = sorted(entry["evidence"])[:6]
    return sorted(evidence.values(), key=lambda e: e["name"])
