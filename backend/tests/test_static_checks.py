"""Tests for deterministic tech detection + static DevOps checks (Commit B)."""

from pathlib import Path

from backend.agents.devops.static_checks import static_devops_checks
from backend.agents.tech_detection import detect_technologies

FIXTURES = Path(__file__).parent / "fixtures" / "test-projects"


def _load(name: str) -> list[dict]:
    root = FIXTURES / name
    return [
        {"path": str(p.relative_to(root)), "content": p.read_text(errors="replace")}
        for p in sorted(root.rglob("*"))
        if p.is_file()
    ]


def test_detect_technologies_python_fixture_has_evidence() -> None:
    files = _load("python")
    techs = {t["name"]: t for t in detect_technologies([f["path"] for f in files])}
    assert "Python" in techs
    assert "pyproject.toml" in techs["Python"]["evidence"]
    assert "Docker" in techs
    assert "GitHub Actions" in techs


def test_detect_technologies_java_fixture() -> None:
    files = _load("java")
    techs = {t["name"]: t for t in detect_technologies([f["path"] for f in files])}
    assert "Java" in techs
    assert "pom.xml" in techs["Java"]["evidence"]
    assert "Spring Boot" in techs
    assert "Kubernetes" in techs


def test_detect_technologies_javascript_fixture() -> None:
    files = _load("javascript")
    techs = {t["name"]: t for t in detect_technologies([f["path"] for f in files])}
    assert "JavaScript/TypeScript" in techs
    assert "Terraform" in techs


def test_detect_technologies_empty_is_empty() -> None:
    assert detect_technologies([]) == []
    assert detect_technologies(["README.md"]) == []


def test_static_devops_python_fixture_inventory() -> None:
    out = static_devops_checks(_load("python"))
    assert len(out["inventory"]["dockerfiles"]) == 1
    assert len(out["inventory"]["workflows"]) == 1
    readiness = {r["item"]: r["status"] for r in out["readiness"]}
    assert readiness["Dockerfile"] == "ok"
    assert readiness["CI workflow"] == "ok"
    # compose without limits is a low finding, not a crash
    assert any(f["rule_id"] == "compose-no-resource-limits" for f in out["findings"])


def test_static_devops_detects_latest_tag_and_root() -> None:
    files = [
        {
            "path": "Dockerfile",
            "content": "FROM python\nUSER root\n",
        }
    ]
    out = static_devops_checks(files)
    rules = {f["rule_id"] for f in out["findings"]}
    assert "docker-unpinned-base" in rules
    assert "docker-root-user" in rules


def test_static_devops_missing_files_are_not_errors() -> None:
    out = static_devops_checks([{"path": "app.py", "content": "x = 1\n"}])
    readiness = {r["item"]: r["status"] for r in out["readiness"]}
    assert readiness["Dockerfile"] == "missing"
    # Terraform/k8s absence stays partial (not applicable), never a hard failure
    assert readiness["Terraform (IaC)"] == "partial"
    assert all(isinstance(f["line"], int) and f["line"] >= 1 for f in out["findings"])
