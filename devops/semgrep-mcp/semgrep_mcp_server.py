"""Local Semgrep MCP server (stdio).

Tools:
- scan_files(files, config): scan in-memory file contents, return findings.
- scan_path(path, config): scan a host path inside the container (dev use).

The server only writes the provided contents to a temporary directory,
runs `semgrep --json`, normalizes results, and cleans up. No network,
no host-path disclosure beyond what the caller sends.
"""

import json
import os
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("semgrep-local")

MAX_FILES = 60
MAX_FILE_BYTES = 64_000
MAX_TOTAL_BYTES = 512_000
DEFAULT_CONFIG = os.environ.get("SEMGREP_CONFIG", "/app/rules")
DEFAULT_TIMEOUT_S = int(os.environ.get("SEMGREP_TIMEOUT_S", "120"))

_SEVERITY_MAP = {
    "error": "high",
    "warning": "medium",
    "info": "low",
}

_UNSAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _safe_relpath(raw: str) -> str | None:
    name = unicodedata.normalize("NFKC", str(raw)).replace("\\", "/").strip().lstrip("/")
    parts = [p for p in name.split("/") if p and p not in {".", ".."}]
    if not parts:
        return None
    joined = "/".join(_UNSAFE_RE.sub("_", p) for p in parts)
    return joined or None


def _normalize(payload: dict[str, Any], root: Path | None = None) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for item in payload.get("results", []) if isinstance(payload.get("results"), list) else []:
        if not isinstance(item, dict):
            continue
        path = item.get("path")
        check_id = item.get("check_id")
        start = item.get("start") if isinstance(item.get("start"), dict) else {}
        line = start.get("line") if isinstance(start.get("line"), int) else 1
        extra = item.get("extra") if isinstance(item.get("extra"), dict) else {}
        metadata = extra.get("metadata") if isinstance(extra.get("metadata"), dict) else {}
        category = metadata.get("category")
        severity = str(extra.get("severity") or "warning").lower()
        message = str(
            extra.get("message")
            or metadata.get("description")
            or check_id
            or "Semgrep finding"
        )
        display_path = str(path or "unknown")
        if root is not None:
            try:
                display_path = str(Path(display_path).resolve().relative_to(root.resolve()))
            except Exception:  # noqa: BLE001 - keep original if outside temp root
                display_path = Path(display_path).name
        findings.append(
            {
                "file": display_path,
                "line": max(1, int(line)),
                "severity": _SEVERITY_MAP.get(severity, "medium"),
                "category": (category.strip().lower() or None) if isinstance(category, str) else None,
                "message": message,
                "rule_id": str(check_id or "unknown"),
                "source": "semgrep",
            }
        )
    return findings[:500]


def _run_semgrep(target: Path, config: str, timeout_s: int) -> dict[str, Any]:
    cfg = (config or DEFAULT_CONFIG).strip() or DEFAULT_CONFIG
    cmd = [
        "semgrep",
        "--config", cfg,
        "--json",
        "--disable-version-check",
        "--quiet",
        str(target),
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=max(10, timeout_s),
            cwd=str(target.parent),
        )
    except subprocess.TimeoutExpired:
        return {"available": False, "reason": f"semgrep timed out after {timeout_s}s", "findings": []}
    except FileNotFoundError:
        return {"available": False, "reason": "semgrep binary not found in container", "findings": []}

    raw = (proc.stdout or "").strip()
    if not raw:
        # Semgrep prints JSON to stdout even on findings; empty means crash.
        err = (proc.stderr or "").strip()[-500:]
        return {"available": False, "reason": f"semgrep produced no output (rc={proc.returncode}): {err}", "findings": []}
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return {"available": False, "reason": "semgrep output was not valid JSON", "findings": []}

    findings = _normalize(payload if isinstance(payload, dict) else {}, root=target.resolve() if target.exists() else None)
    errors = payload.get("errors") if isinstance(payload, dict) else None
    return {
        "available": True,
        "findings": findings,
        "count": len(findings),
        "errors": errors if isinstance(errors, list) else [],
        "config": cfg,
    }


@mcp.tool()
def scan_files(
    files: dict[str, str],
    config: str = DEFAULT_CONFIG,
    timeout_s: int = DEFAULT_TIMEOUT_S,
) -> dict[str, Any]:
    """Scan in-memory file contents with Semgrep. Returns normalized findings."""
    if not isinstance(files, dict) or not files:
        return {"available": False, "reason": "files must be a non-empty mapping", "findings": []}

    total = 0
    prepared: list[tuple[str, bytes]] = []
    for raw_path, content in list(files.items())[:MAX_FILES]:
        rel = _safe_relpath(str(raw_path))
        if rel is None or not isinstance(content, str):
            continue
        data = content.encode("utf-8", errors="replace")[:MAX_FILE_BYTES]
        total += len(data)
        if total > MAX_TOTAL_BYTES:
            break
        prepared.append((rel, data))

    if not prepared:
        return {"available": False, "reason": "no scannable files after sanitization", "findings": []}

    with tempfile.TemporaryDirectory(prefix="semgrep-scan-") as tmp:
        root = Path(tmp)
        for rel, data in prepared:
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        return _run_semgrep(root, config, timeout_s)


@mcp.tool()
def scan_path(path: str, config: str = DEFAULT_CONFIG, timeout_s: int = DEFAULT_TIMEOUT_S) -> dict[str, Any]:
    """Scan a path inside this container (dev/tests). Prefer scan_files in production."""
    target = Path(path)
    if not target.exists():
        return {"available": False, "reason": f"path not found in container: {path}", "findings": []}
    return _run_semgrep(target, config, timeout_s)


if __name__ == "__main__":
    mcp.run(transport="stdio")
