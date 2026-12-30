"""Deterministic, LOCAL static DevOps checks over ingested files.

Inspection only: no remote execution, no `gh` calls, no writes.
Every observation carries file+line evidence (line 1 for absence rules)
so the UI/SLM can explain proven facts instead of opinions.
"""

from __future__ import annotations

import re
from typing import Any

_SECRET_RE = re.compile(
    r"(?i)(api[_-]?key|secret|password|passwd|token)\s*[:=]\s*['\"][^'\"]{8,}['\"]"
)
_LATEST_TAG_RE = re.compile(r"^\s*FROM\s+\S+:latest\b", re.IGNORECASE)
_NO_TAG_FROM_RE = re.compile(r"^\s*FROM\s+(?!scratch\b)[^\s:@/]+(?:\s|$)", re.IGNORECASE)
_ROOT_USER_RE = re.compile(r"^\s*USER\s+(root|0)\b", re.IGNORECASE)
_MEM_LIMIT_RE = re.compile(r"(mem_limit|memory:|memswap_limit|deploy:\s*\n\s*resources:)", re.IGNORECASE)


def _lines(content: str) -> list[str]:
    return content.splitlines()


def _finding(rule: str, file: str, line: int, severity: str, message: str) -> dict[str, Any]:
    return {
        "rule_id": rule,
        "file": file,
        "line": max(1, int(line)),
        "severity": severity,
        "message": message,
        "source": "devops-static",
    }


def static_devops_checks(files: list[dict[str, Any]]) -> dict[str, Any]:
    """Run local inventory + rule checks. Returns findings + inventory."""
    by_path: dict[str, str] = {}
    for f in files:
        if isinstance(f, dict) and isinstance(f.get("path"), str):
            by_path[f["path"].replace("\\", "/")] = str(f.get("content") or "")

    def _find(pred) -> list[str]:
        return sorted(p for p in by_path if pred(p.lower()))

    dockerfiles = _find(lambda p: p.rsplit("/", 1)[-1].startswith("dockerfile"))
    composes = _find(lambda p: p.rsplit("/", 1)[-1] in {"docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"})
    workflows = _find(lambda p: "/.github/workflows/" in f"/{p}")
    terraforms = _find(lambda p: p.endswith(".tf"))
    k8s = _find(lambda p: ("/k8s/" in f"/{p}" or p.startswith("k8s/")) and p.endswith((".yaml", ".yml")))

    findings: list[dict[str, Any]] = []

    for path in dockerfiles:
        lines = _lines(by_path[path])
        has_user = False
        for idx, line in enumerate(lines, start=1):
            if _LATEST_TAG_RE.search(line):
                findings.append(_finding("docker-latest-tag", path, idx, "medium",
                                         "Base image uses :latest; pin an explicit version."))
            elif _NO_TAG_FROM_RE.search(line):
                findings.append(_finding("docker-unpinned-base", path, idx, "medium",
                                         "Base image has no explicit tag/digest; pin a version."))
            if re.match(r"\s*USER\s+", line, re.IGNORECASE):
                has_user = True
                if _ROOT_USER_RE.search(line):
                    findings.append(_finding("docker-root-user", path, idx, "medium",
                                             "Container runs as root; add a non-root USER."))
            if _SECRET_RE.search(line):
                findings.append(_finding("docker-hardcoded-secret", path, idx, "high",
                                         "Hardcoded secret-like value in Dockerfile; use build secrets/env at runtime."))
        if not has_user:
            findings.append(_finding("docker-no-user", path, 1, "low",
                                     "No USER directive; container defaults to root."))

    for path in composes:
        for idx, line in enumerate(_lines(by_path[path]), start=1):
            if _SECRET_RE.search(line):
                findings.append(_finding("compose-hardcoded-secret", path, idx, "high",
                                         "Hardcoded secret-like value in compose file; use a .env file (not committed)."))
        if not any(_MEM_LIMIT_RE.search(by_path[path]) for _ in [0]):
            findings.append(_finding("compose-no-resource-limits", path, 1, "low",
                                     "No memory/cpu limits found in compose file."))

    for path in workflows:
        for idx, line in enumerate(_lines(by_path[path]), start=1):
            if _SECRET_RE.search(line):
                findings.append(_finding("workflow-hardcoded-secret", path, idx, "high",
                                         "Hardcoded secret-like value in workflow; use GitHub secrets."))
        if "test" not in by_path[path].lower() and "pytest" not in by_path[path].lower() and "mvn" not in by_path[path].lower() and "npm" not in by_path[path].lower():
            findings.append(_finding("workflow-no-test-step", path, 1, "low",
                                     "Workflow does not mention any test command."))

    readiness = [
        {"item": "Dockerfile", "status": "ok" if dockerfiles else "missing",
         "notes": (f"{len(dockerfiles)} Dockerfile(s) found." if dockerfiles else "No Dockerfile found in ingested files.")},
        {"item": "Docker Compose", "status": "ok" if composes else "partial",
         "notes": (f"{len(composes)} compose file(s) found." if composes else "No compose file (optional for libraries).")},
        {"item": "CI workflow", "status": "ok" if workflows else "missing",
         "notes": (f"{len(workflows)} GitHub Actions workflow(s) found." if workflows else "No .github/workflows found.")},
        {"item": "Terraform (IaC)", "status": "ok" if terraforms else "partial",
         "notes": (f"{len(terraforms)} .tf file(s) found." if terraforms else "No Terraform files (only relevant for infra repos).")},
        {"item": "Kubernetes manifests", "status": "ok" if k8s else "partial",
         "notes": (f"{len(k8s)} manifest(s) found." if k8s else "No k8s manifests under k8s/ (only relevant if deploying to k8s).")},
    ]

    return {
        "inventory": {
            "dockerfiles": dockerfiles,
            "compose_files": composes,
            "workflows": workflows,
            "terraform_files": terraforms,
            "k8s_manifests": k8s,
        },
        "findings": findings,
        "readiness": readiness,
    }
