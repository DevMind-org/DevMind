"""One user-selected agent invocation per run."""

import json
from typing import TypedDict

import httpx
from langgraph.graph import END, START, StateGraph

from .devops import DevOpsRequest, run_devops
from .inputs import prepare

# Option IDs select fixed training templates or DevOps tasks. This catalog also drives the UI.
AGENTS = {
    "code_analysis": {
        "stage1": "Describe the repository architecture",
        "stage2": "Assess unused imports and dead code",
        "stage3": "Propose a patch for an alert",
    },
    "test_generation": {
        "t2": "Generate unit tests",
        "t1": "Plan test scenarios",
        "t4": "Add a coverage-gap test",
        "t2_ft": "Generate tests using T2 LoRA (experimental)",
        "t2_v4": "Generate context-only tests (experimental)",
    },
    "debug": {"t3": "Diagnose a failing Python test"},
    "review": {"base_review": "Review code quality and correctness"},
    "documentation": {"stage4": "Document an API route"},
    "devops": {
        "workflow": "Propose a CI workflow",
        "dockerfile": "Repair a Dockerfile",
        "diagnose": "Diagnose a CI failure",
    },
}


class Result(TypedDict, total=False):
    status: str
    output: object


def constrain_candidates(output, data):
    allowed = json.loads(data["candidates"])
    for field, keys, names in [
        ("unused_dependencies", ("name", "dependency", "package"), allowed["dependencies"]),
        ("dead_code", ("file", "path", "name"), allowed["files"]),
    ]:
        output[field] = [item for item in output[field] if any(item.get(k) in names for k in keys)]


async def invoke_agent(client: httpx.AsyncClient, agent, option, source, previous):
    data = prepare(source)
    # Results come from the project store, never from a client-provided blob.
    data["prior_results"] = json.dumps(previous, ensure_ascii=False) if previous else ""
    tests = [
        r["output"]
        for r in previous
        if r["option"] in {"t2", "t2_ft", "t2_v4", "t4"} and isinstance(r["output"], str)
    ]
    data["existing_tests"] = "\n".join(filter(None, [data["existing_tests"], *tests]))
    data["test"] = data["existing_tests"]
    if any(len(value) > 50000 for value in data.values()):
        raise ValueError("Selected context exceeds 50000 characters. Select fewer results.")
    if option == "stage3" and not data["alert"]:
        raise ValueError("Provide an alert for the patch prompt.")
    if option == "stage4" and not data["route_code"]:
        raise ValueError("No API route detected in the focal file.")
    if option == "t3" and (data["language"] != "python" or not data["traceback"]):
        raise ValueError("This prompt requires a Python source and traceback.")

    async def execute(_state):
        if agent == "devops":
            context = data["context"]
            if previous:
                context += "\nSelected earlier results (JSON):\n" + data["prior_results"]
            if len(context) > 50000:
                raise ValueError("Selected DevOps context exceeds 50000 characters.")
            report = await run_devops(client, DevOpsRequest(task=option, context=context))
            if not report.ok:
                raise ValueError(report.error or "DevOps task failed")
            output = report.result
        else:
            for attempt in range(3):
                response = await client.post("/infer/" + option, json=data)
                if response.headers.get("X-Adapter-Error") != "contract":
                    break
                if attempt == 2:
                    return {
                        "status": "degraded",
                        "output": {"warning": "Invalid adapter output after three attempts"},
                    }
                data["retry_feedback"] = response.json()["detail"]
            if response.is_error:
                detail = (
                    response.json().get("detail")
                    if response.headers.get("content-type", "").startswith("application/json")
                    else None
                )
                raise ValueError(
                    detail
                    if isinstance(detail, str)
                    else f"Model service returned HTTP {response.status_code}"
                )
            output = response.json()["output"]
            if option == "stage2":
                constrain_candidates(output, data)
            if option == "stage3" and output["patch"].startswith("@@"):
                output["patch"] = (
                    f"--- a/{data['source_file']}\n+++ b/{data['source_file']}\n" + output["patch"]
                )
        proposal = (
            option == "stage3"
            and output.get("patch")
            or option == "t3"
            and output.get("fix")
            or option in {"workflow", "dockerfile"}
        )
        return {"status": "awaiting_approval" if proposal else "completed", "output": output}

    graph = StateGraph(Result)
    graph.add_node(agent, execute)
    graph.add_edge(START, agent)
    graph.add_edge(agent, END)
    return await graph.compile().ainvoke({"status": "running"})
