"""Render training headers in order, keeping multiline source intact."""

from typing import Literal

from .config import TEST_SPEC
from pydantic import BaseModel, ConfigDict, Field


class Inputs(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=50000)
    language: str = "python"
    framework: str = "pytest"
    source_file: str = Field(default="example.py", max_length=256, pattern=r"^[^\r\n]+$")
    focal_code: str = ""
    context_pack: str = ""
    candidates: str = ""
    alert: str = ""
    route_code: str = ""
    referenced_dtos: str = ""
    context: str = ""
    test: str = ""
    traceback: str = ""
    prior_results: str = ""
    devops_task: Literal["workflow", "dockerfile", "diagnose"] = "workflow"
    retry_feedback: str = Field(default="", max_length=1000)
    existing_tests: str = ""


def render(adapter: str, data: Inputs) -> str:
    analysis = {
        "stage1": [("CONTEXT_PACK", data.context_pack)],
        "stage2": [("CANDIDATES", data.candidates)],
        "stage3": [("ALERT", data.alert), ("CODE", data.focal_code)],
        "stage4": [("ROUTE_CODE", data.route_code), ("REFERENCED_DTOS", data.referenced_dtos)],
    }
    if adapter in analysis:
        return "\n".join(
            [f"[STAGE {adapter[-1]}]"] + [f"[{tag}]\n{value}" for tag, value in analysis[adapter]]
        )
    if adapter == "base_docs":
        return "Write a README section for this source:\n" + data.context
    if adapter == "base_review":
        return f"Review the following source files.\n{data.context}"
    if adapter in {"devops_v1", "base_dockerfile"}:
        if (
            adapter == "devops_v1"
            and data.devops_task == "diagnose"
            and not data.context.startswith("Workflow:")
        ):
            return f"Workflow: (unknown)\nFailed job: (unknown)\nLog excerpt:\n{data.context}"
        return data.context
    stage = "t2" if adapter in {"t2_ft", "t2_v4"} else adapter
    header = TEST_SPEC["header_template"].format_map(
        {
            "STAGE": stage.upper(),
            "python|java": data.language,
            "pytest|junit5|junit4": data.framework,
        }
    )
    if adapter == "t2_v4":
        return f"{header}[CONTEXT]\nsource_file: {data.source_file}\n{data.context}"
    return TEST_SPEC["stages"][stage]["user_template"].format(
        header=header,
        focal_code=data.focal_code,
        source_path=data.source_file,
        existing_tests=data.existing_tests,
        test_code=data.test,
        traceback=data.traceback,
    )
