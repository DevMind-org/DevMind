"""Deterministic fixtures for the local demo. Never execute submitted code."""

import ast
import difflib
import json
import re
from pathlib import PurePath


def target(data):
    match = re.search(r"\b(?:def|function|int|String)\s+(\w+)\s*\(", data.focal_code)
    return match[1] if match else "subject"


def test_code(data, extra):
    module = PurePath(data.source_file).stem
    name = target(data)
    if data.language.lower() == "python":
        if name == "normalize_tag" and module.isidentifier():
            value, expected = ('"   "', '""') if extra else ('"  API  "', '"api"')
            case = "blank" if extra else "mixed_case"
            return f"from {module} import normalize_tag\n\n\ndef test_{case}():\n    assert normalize_tag({value}) == {expected}"
        try:
            functions = [
                n.name
                for n in ast.parse(data.focal_code).body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
        except SyntaxError:
            functions = []
        if functions and module.isidentifier():
            check = "inspect.signature" if extra else "callable"
            return f"import inspect\nfrom {module} import {functions[0]}\n\ndef test_{functions[0]}_{check.split('.')[-1]}():\n    assert {check}({functions[0]})"
        return f"import ast\n\ndef test_source_{'tree' if extra else 'parses'}():\n    assert isinstance(ast.parse({data.focal_code!r}), ast.Module)"
    if data.language.lower() == "java":
        suffix = "Present" if extra else "Loads"
        return f"@org.junit.jupiter.api.Test\nvoid sourceClass{suffix}() throws Exception {{\n    org.junit.jupiter.api.Assertions.assertNotNull(Class.forName({json.dumps(module)}));\n}}"
    test = "exports a symbol" if extra else "loads the module"
    assertion = "Object.keys(subject).length > 0" if extra else "typeof subject === 'object'"
    return f"import test from 'node:test';\nimport assert from 'node:assert/strict';\nimport * as subject from {json.dumps('./' + data.source_file)};\ntest('{test}', () => assert.ok({assertion}));"


def generate(adapter, data):
    if adapter == "stage1":
        is_api = "FastAPI" in data.context_pack
        result = dict(
            languages=[data.language],
            frameworks=["FastAPI"] if is_api else [],
            architecture_style="single service" if is_api else "module",
            services=["api"] if is_api else [],
            business_domain="unspecified",
            entry_points=[data.source_file],
            confidence="low",
        )
    elif adapter == "stage2":
        try:
            supplied = json.loads(data.candidates)
        except ValueError:
            supplied = {}
        deps = supplied.get("dependencies", []) if isinstance(supplied, dict) else []
        result = dict(
            unused_dependencies=[
                {"name": dep, "unused": "maybe", "reason": "No reference in the focal file."}
                for dep in deps
                if isinstance(dep, str)
            ],
            dead_code=[],
            patterns=[],
        )
    elif adapter == "stage3":
        old = data.focal_code
        new = old.replace("debug=True", "debug=False")
        patch = "".join(
            difflib.unified_diff(
                (old.rstrip() + "\n").splitlines(True),
                (new.rstrip() + "\n").splitlines(True),
                "a/" + data.source_file,
                "b/" + data.source_file,
            )
        )
        result = dict(
            issue_id="mock-1",
            problem=data.alert or "No alert supplied",
            severity="medium",
            blast_radius="unknown",
            patch=patch,
            risk="Review in deployment context",
            needs_human=False,
        )
    elif adapter == "stage4":
        route = re.search(
            r"""\.(get|post|delete|put|patch)\(\s*["']([^"']+)""", data.route_code, re.I
        )
        result = dict(
            verb=route[1].upper() if route else "UNKNOWN",
            path=route[2] if route else "",
            summary="Route handler",
            params=[],
            request_body=None,
            responses={"200": "Success"} if route else {},
        )
    elif adapter == "t1":
        result = [
            dict(
                name=f"test_{target(data)}",
                category="nominal",
                expected_behavior="The focal function accepts its documented input.",
            )
        ]
    elif adapter == "t3":
        missing = "ModuleNotFoundError" in data.traceback
        result = dict(
            cause="env_issue" if missing else "test_bug",
            explanation="Import failed"
            if missing
            else "The observed result differs from the test expectation",
            fix="Check the project import path"
            if missing
            else "Review the expected value against the function contract",
            needs_human=False,
        )
    elif adapter == "base_docs":
        return "Simulated documentation."
    elif adapter == "base_review":
        return (
            f"{data.source_file}: disable debug mode for deployment."
            if "debug=True" in data.context
            else f"{data.source_file}: mock review completed."
        )
    elif adapter == "base_dockerfile":
        return 'FROM python:3.13-slim\nWORKDIR /app\nCOPY . .\nCMD ["python", "app.py"]'
    elif adapter == "devops_v1":
        if data.devops_task == "diagnose":
            return json.dumps({"failure_types": ["Test Failure"]})
        return "name: Unit tests\non: [push]\njobs:\n  tests:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - run: python -m pip install -r requirements.txt\n      - run: python -m pytest"
    else:
        code = test_code(data, adapter == "t4")
        if adapter == "t2" and data.language == "python" and "app = FastAPI(" in data.focal_code:
            try:
                prior = json.loads(data.prior_results or "[]")
            except ValueError:
                prior = []
            analyzed_api = isinstance(prior, list) and any(
                isinstance(r, dict)
                and r.get("option") == "stage1"
                and isinstance(r.get("output"), dict)
                and "FastAPI" in (r["output"].get("frameworks") or [])
                for r in prior
            )
            module = PurePath(data.source_file).stem
            if analyzed_api and module.isidentifier():
                code += f"\n\ndef test_api_schema():\n    from {module} import app\n    assert app.openapi()['paths']"
        return code
    return json.dumps(result)
