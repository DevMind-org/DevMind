"""Render training headers in order, keeping multiline source intact."""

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
        header = adapter[-1]
        fields = analysis[adapter]
    elif adapter == "devops_v1":
        header, fields = "DEVOPS", [("CONTEXT", data.context)]
    else:
        header = adapter.split("_")[0].upper()
        fields = [("LANGUAGE", data.language), ("FRAMEWORK", data.framework)]
        if adapter != "t2_v4":
            fields.append(("FOCAL_CODE", data.focal_code))
        if adapter in {"t2", "t2_v4"}:
            fields.append(("CONTEXT", f"source_file: {data.source_file}\n{data.context}"))
        elif adapter == "t3":
            fields.extend([("TEST", data.test), ("TRACEBACK", data.traceback)])
        elif adapter == "t4":
            fields.extend(
                [
                    ("EXISTING_TESTS", data.existing_tests),
                    ("GAP", "Add one more test covering behavior not yet tested."),
                ]
            )
    return "\n".join([f"[STAGE {header}]"] + [f"[{tag}]\n{value}" for tag, value in fields])
