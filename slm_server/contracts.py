import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, TypeAdapter


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Architecture(Contract):
    languages: list[str]
    frameworks: list[str]
    architecture_style: str
    services: list[str]
    business_domain: str
    entry_points: list[str]
    confidence: str


class Candidates(Contract):
    unused_dependencies: list[dict]
    dead_code: list[dict]
    patterns: list[dict]


class Remediation(Contract):
    issue_id: str
    problem: str
    severity: str
    blast_radius: str
    patch: str
    risk: str
    needs_human: bool


class Route(Contract):
    verb: str
    path: str
    summary: str
    params: list
    request_body: dict | str | None
    responses: dict | list


class Scenario(Contract):
    name: str
    category: str
    expected_behavior: str


class ProposedTestEdit(Contract):
    line: int
    old: str
    new: str


class Diagnosis(Contract):
    cause: Literal["test_bug", "env_issue"]
    explanation: str
    fix: str | ProposedTestEdit
    needs_human: bool


JSON_CONTRACTS = {
    k: TypeAdapter(v)
    for k, v in {
        "stage1": Architecture,
        "stage2": Candidates,
        "stage3": Remediation,
        "stage4": Route,
        "t1": list[Scenario],
        "t3": Diagnosis,
    }.items()
}


def unwrap_code(raw):
    """Accept plain text or one complete fenced block, without surrounding prose."""
    code = raw.strip()
    if code.startswith("```"):
        match = re.fullmatch(r"```[\w+.-]*[^\S\r\n]*\r?\n(.*?)\r?\n```", code, re.DOTALL)
        if not match or re.search(r"(?m)^\s*```", match[1]):
            raise ValueError("Expected one complete Markdown code block")
        code = match[1].strip()
    if not code:
        raise ValueError("Empty output")
    return code


def check_test_syntax(code, language):
    language = language.strip().lower()
    if language == "python":
        try:
            compile(code, "<generated test>", "exec")
        except (SyntaxError, OverflowError) as exc:
            raise ValueError("Invalid Python syntax") from exc
        return
    from tree_sitter import Language, Parser

    if language == "java":
        import tree_sitter_java as grammar
    elif language == "javascript":
        import tree_sitter_javascript as grammar
    else:
        raise ValueError("Unsupported test language")
    tree = Parser(Language(grammar.language())).parse(code.encode("utf-8"))
    if tree.root_node.has_error:
        raise ValueError(f"Invalid {language} syntax")


def validate_output(adapter, raw, language="python", devops_task=None):
    if adapter in {"t2", "base_dockerfile"} or (
        adapter == "devops_v1" and devops_task == "workflow"
    ):
        code = unwrap_code(raw)
        if adapter == "t2":
            check_test_syntax(code, language)
        return code
    if adapter not in JSON_CONTRACTS:
        if not raw.strip() or raw.lstrip().startswith("```"):
            raise ValueError("Expected raw code")
        return raw.strip()
    value = json.loads(raw)
    if adapter in {"stage3", "t3"} and isinstance(value, dict):
        value["needs_human"] = True
    contract = JSON_CONTRACTS[adapter]
    return contract.dump_python(contract.validate_python(value))
