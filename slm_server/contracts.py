import json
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


class Diagnosis(Contract):
    cause: Literal["test_bug", "env_issue"]
    explanation: str
    fix: str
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


def validate_output(adapter, raw):
    if adapter not in JSON_CONTRACTS:
        if not raw.strip() or raw.lstrip().startswith("```"):
            raise ValueError("Expected raw code")
        return raw.strip()
    value = json.loads(raw)
    if adapter in {"stage3", "t3"} and isinstance(value, dict):
        value["needs_human"] = True
    contract = JSON_CONTRACTS[adapter]
    return contract.dump_python(contract.validate_python(value))
