"""DevOps handoff contract shared by the demo API and the workflow node."""

import asyncio
import json
import shutil
import subprocess
from typing import Literal

import httpx
import yaml
from pydantic import BaseModel, ConfigDict, Field


class DevOpsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task: Literal["workflow", "dockerfile", "diagnose"]
    context: str = Field(min_length=1, max_length=50000)


class DevOpsResult(BaseModel):
    ok: bool = False
    result: str | dict | None = None
    validation: dict = Field(default_factory=dict)
    attempts: int = 0
    error: str | None = None


def lint_dockerfile(code, executable):
    check = subprocess.run(
        [executable, "--format", "json", "-"],
        input=code,
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=15,
    )
    findings = json.loads(check.stdout)
    return {"tool": "hadolint", "passed": check.returncode == 0, "findings": findings}


async def run_devops(client: httpx.AsyncClient, data: DevOpsRequest) -> DevOpsResult:
    adapter = "devops_v1"
    linter = None
    if data.task == "dockerfile":
        adapter = "base_dockerfile"
        linter = shutil.which("hadolint")
        if not linter:
            return DevOpsResult(
                error="hadolint is required on the backend PATH",
                validation={"tool": "hadolint", "status": "unavailable"},
            )
    try:
        response = await client.post(
            "/infer/" + adapter, json={"context": data.context, "devops_task": data.task}
        )
        if response.is_error:
            detail = (
                response.json().get("detail")
                if response.headers.get("content-type", "").startswith("application/json")
                else None
            )
            return DevOpsResult(
                error=detail
                if isinstance(detail, str)
                else f"Model service returned HTTP {response.status_code}"
            )
        code = response.json()["output"]
        if isinstance(code, dict) and "warning" in code:
            return DevOpsResult(error=code["warning"])
    except httpx.HTTPError:
        return DevOpsResult(error="Model service unavailable")
    try:
        if linter:
            validation = await asyncio.to_thread(lint_dockerfile, code, linter)
        elif data.task == "diagnose":
            code = json.loads(code)
            labels = code.get("failure_types") if isinstance(code, dict) else None
            validation = {
                "tool": "diagnosis schema",
                "passed": isinstance(labels, list)
                and all(isinstance(label, str) for label in labels),
            }
        else:
            parsed = yaml.safe_load(code)
            validation = {
                "tool": "workflow YAML structure",
                "passed": isinstance(parsed, dict)
                and isinstance(parsed.get("jobs"), dict)
                and bool(parsed["jobs"]),
            }
    except (ValueError, yaml.YAMLError, OSError, subprocess.TimeoutExpired):
        return DevOpsResult(error=f"Could not validate {data.task} output", attempts=1)
    if not validation["passed"]:
        return DevOpsResult(error="Output failed validation", validation=validation, attempts=1)
    return DevOpsResult(ok=True, result=code, attempts=1, validation=validation)
