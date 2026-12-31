"""Explicit, inference-only tasks on the selected project snapshot."""

import ast
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.security.guardrails import find_prompt_injection_signals
from backend.security.secrets import has_source_secret
from slm_server.config import ADAPTERS

AGENTS = {
    "stage1": "code_analysis",
    "stage2": "code_analysis",
    "stage3": "code_analysis",
    "stage4": "code_analysis",
    "t1": "test_generation",
    "t2": "test_generation",
    "t2_v4": "test_generation",
    "t3": "debug",
    "t4": "test_generation",
    "devops_v1": "devops",
}
TEST_KEYS = {"t1", "t2", "t2_v4", "t3", "t4"}


class AdapterTask(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    key: Literal[
        "stage1", "stage2", "stage3", "stage4", "t1", "t2", "t2_v4", "t3", "t4", "devops_v1"
    ]
    file: str = Field(default="", max_length=256)
    context: str = Field(default="", max_length=3500)
    tests: str = Field(default="", max_length=3500)
    traceback: str = Field(default="", max_length=3500)
    framework: Literal["pytest", "junit4", "junit5"] = "pytest"
    devops_task: Literal["workflow", "diagnose", "dockerfile"] = "workflow"

    @model_validator(mode="after")
    def valid_parameters(self):
        if self.key not in ADAPTERS:
            raise ValueError("Unknown adapter")
        if self.key in {"stage3", "devops_v1"} and not self.context:
            raise ValueError("Include the alert or DevOps request")
        if self.key in {"t3", "t4"} and not self.tests:
            raise ValueError("Include the existing test code")
        if self.key == "t3" and self.framework != "pytest":
            raise ValueError("T3 supports pytest only")
        if self.key == "t3" and not self.traceback:
            raise ValueError("Include the failure traceback")
        for value in (self.file, self.context, self.tests, self.traceback):
            if has_source_secret(value) or find_prompt_injection_signals(value) or "\x00" in value:
                raise ValueError("Remove sensitive values or unsafe instructions before submitting")
        return self


def choose_file(files, task):
    paths = list(files)
    if task.key in TEST_KEYS:
        suffix = ".py" if task.framework == "pytest" else ".java"
        paths = [p for p in paths if p.endswith(suffix)]
    if task.file:
        if task.file not in paths:
            raise ValueError("Selected file is unavailable or incompatible with the framework")
        return task.file
    if not paths:
        raise ValueError("No matching source file for this framework")
    return next(
        (
            p
            for p in paths
            if p.rsplit("/", 1)[-1] != "__init__.py" and not p.rsplit("/", 1)[-1].startswith("test")
        ),
        paths[0],
    )


def parameters(files, task):
    path = choose_file(files, task)
    key = task.key
    text = files[path][:4000]
    language = "java" if path.endswith(".java") else "python"
    shared = {"source_file": path, "language": language, "framework": task.framework}
    context = task.context
    if key == "stage1":
        structure = []
        for name, source in files.items():
            definitions = []
            if name.endswith(".py"):
                try:
                    definitions = [
                        n.name
                        for n in ast.parse(source).body
                        if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                    ]
                except (ValueError, SyntaxError, RecursionError):
                    pass
            structure.append(name + " " + ", ".join(definitions[:12]))
        data = {
            "context_pack": "Describe the repository as one JSON object. Required fields are languages, frameworks, services and entry_points (arrays of strings), architecture_style, business_domain and confidence (strings).\n"
            + "\n".join(structure)[:3500]
            + "\n"
            + context
        }
    elif key == "stage2":
        data = {
            "candidates": json.dumps(
                {"path": path, "source": text, "candidates": context}, ensure_ascii=False
            ),
            "retry_feedback": "Identify unused dependencies, dead code and patterns. Return one JSON object with exactly three arrays of objects: unused_dependencies, dead_code, patterns. Use empty arrays when no findings.",
        }
    elif key == "stage3":
        data = {"alert": context, "focal_code": text}
    elif key == "stage4":
        data = {
            "route_code": text,
            "referenced_dtos": context,
            "retry_feedback": "Describe this endpoint. Return one JSON object with exactly these fields: verb (string), path (string), summary (string), params (array), request_body (object or null), responses (object).",
        }
    elif key == "devops_v1":
        data = {"devops_task": task.devops_task, "context": context}
    elif key == "t2_v4":
        data = {**shared, "context": text + "\n" + context}
    else:
        data = {**shared, "focal_code": text}
        if key == "t3":
            data.update(test=task.tests, traceback=task.traceback)
        if key == "t4":
            data["existing_tests"] = task.tests
        if context:
            data["prior_results"] = context
    return path, data


def source_warnings(key, output, files):
    """Flag unsupported claims while preserving the model's exact proposal."""
    warnings = []
    evidence = "\n".join([*files, *files.values()]).casefold()
    if key == "stage1" and isinstance(output, dict):
        for name in output.get("frameworks", []):
            if name.casefold() not in evidence:
                warnings.append(f"No reference to {name} was found in the selected files.")
    if key == "stage2" and isinstance(output, dict):
        for candidate in output.get("unused_dependencies", []):
            name = candidate.get("name") or candidate.get("dependency") or candidate.get("package")
            if isinstance(name, str) and name.casefold() not in evidence:
                warnings.append(
                    f"Dependency {name} is absent from the selected files. Verify before removal."
                )
    return warnings
