"""A checkpoint belongs to one local demo run and its review decision."""

import json
import time
from typing import TypedDict

import httpx
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .inputs import prepare
from .devops import DevOpsRequest, run_devops

STAGES = (
    "guardrail",
    "stage1",
    "stage2",
    "stage3",
    "stage4",
    "t1",
    "t2",
    "t2_v4",
    "t3",
    "t4",
    "devops_v1",
)


class State(TypedDict, total=False):
    submission: dict
    inputs: dict
    outputs: dict
    proposals: list[str]
    decision: str


def skip_reason(stage, submission, data):
    if stage == "guardrail":
        return ""
    if stage not in submission["stages"]:
        return "Disabled"
    if stage == "stage3" and not data["alert"]:
        return "No alert supplied or detected"
    if stage == "stage4" and not data["route_code"]:
        return "No route detected in the focal file"
    if stage == "t3":
        if data["language"] != "python":
            return "T3 supports Python only"
        if not data["traceback"]:
            return "No Python traceback supplied"
    return ""


def constrain_candidates(output, data):
    allowed = json.loads(data["candidates"])
    for field, keys, names in [
        ("unused_dependencies", ("name", "dependency", "package"), allowed["dependencies"]),
        ("dead_code", ("file", "path", "name"), allowed["files"]),
    ]:
        output[field] = [item for item in output[field] if any(item.get(k) in names for k in keys)]


def build_graph(client: httpx.AsyncClient, event):
    builder = StateGraph(State)

    def node(stage):
        async def run(state):
            outputs = dict(state.get("outputs", {}))
            data = dict(state.get("inputs") or prepare(state["submission"]))
            reason = skip_reason(stage, state["submission"], data)
            if reason:
                event(stage, "skipped", reason, 0)
                return {}
            payload = dict(data)
            previous_test = outputs.get("t2") or outputs.get("t2_v4")
            if stage == "t2_v4" and "t1" in outputs:
                payload["context"] += "\nScenarios: " + json.dumps(outputs["t1"])
            if stage == "t3":
                payload["test"] = (
                    previous_test if isinstance(previous_test, str) else data["existing_tests"]
                )
            if stage == "t4" and isinstance(previous_test, str):
                payload["existing_tests"] += "\n" + previous_test
            event(stage, "running", "", None)
            start = time.perf_counter()
            if stage == "devops_v1":
                report = await run_devops(
                    client, DevOpsRequest(task="workflow", context=data["context"])
                )
                elapsed = round(time.perf_counter() - start, 4)
                output = report.result if report.ok else {"warning": report.error}
            else:
                for attempt in range(3):
                    response = await client.post("/infer/" + stage, json=payload)
                    if response.headers.get("X-Adapter-Error") != "contract":
                        break
                    if attempt < 2:
                        payload["retry_feedback"] = response.json()["detail"]
                        event(stage, "running", f"Invalid output, retry {attempt + 1}/2", None)
                elapsed = round(time.perf_counter() - start, 4)
                if (
                    response.status_code == 502
                    and response.headers.get("X-Adapter-Error") == "contract"
                ):
                    outputs[stage] = {
                        "warning": "Invalid adapter output after three attempts",
                        "static_input": payload.get(
                            {"stage2": "candidates", "stage3": "alert", "stage4": "route_code"}.get(
                                stage, "context_pack"
                            )
                        ),
                    }
                    event(stage, "degraded", outputs[stage]["warning"], elapsed)
                    return {"outputs": outputs}
                if response.status_code != 200:
                    detail = (
                        response.json().get("detail", "SLM request failed")
                        if response.headers.get("content-type", "").startswith("application/json")
                        else "SLM request failed"
                    )
                    event(stage, "failed", str(detail), elapsed)
                    raise RuntimeError(f"{stage}: {detail}")
                output = response.json()["output"]
            if stage == "stage2":
                constrain_candidates(output, data)
            if stage == "stage3" and output["patch"].startswith("@@"):
                output["patch"] = (
                    f"--- a/{data['source_file']}\n+++ b/{data['source_file']}\n" + output["patch"]
                )
            outputs[stage] = output
            proposals = list(state.get("proposals", []))
            if (
                (stage == "stage3" and output.get("patch"))
                or (stage == "t3" and output.get("fix"))
                or (stage == "devops_v1" and isinstance(output, str) and output.strip())
            ):
                proposals.append(stage)
            warning = output.get("warning") if isinstance(output, dict) else None
            event(stage, "skipped" if warning else "completed", warning or "", elapsed)
            return {"inputs": data, "outputs": outputs, "proposals": proposals}

        return run

    for stage in STAGES:
        builder.add_node(stage, node(stage))
    for first, second in zip((START, *STAGES), STAGES):
        builder.add_edge(first, second)

    def approval(state):
        decision = interrupt({"proposals": state["proposals"]})
        return {"decision": decision}

    builder.add_node("approval", approval)
    builder.add_conditional_edges(
        STAGES[-1],
        lambda state: "approval" if state.get("proposals") else END,
        {"approval": "approval", END: END},
    )
    builder.add_edge("approval", END)
    return builder.compile(checkpointer=MemorySaver())
