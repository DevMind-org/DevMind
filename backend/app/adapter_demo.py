"""Local-only demo API. Use one worker to execute runs against the local project store."""

import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal


import httpx
from fastapi import FastAPI, HTTPException

from pydantic import BaseModel, ConfigDict, Field, model_validator

from orchestrator.devops import DevOpsRequest, DevOpsResult, run_devops
from orchestrator.graph import AGENTS, invoke_agent
from .lab_store import LabStore
from orchestrator.inputs import Submission
from .adapter_sources import repository_files

EVALS = Path(__file__).resolve().parents[2] / "handoff/evals"


@asynccontextmanager
async def lifespan(app):
    async with httpx.AsyncClient(
        base_url=os.getenv("SLM_URL", "http://127.0.0.1:8011"), timeout=300
    ) as client:
        app.state.slm = client
        app.state.store = LabStore(
            Path(os.getenv("LAB_DB", EVALS.parents[1] / ".devmind/lab.sqlite3"))
        )
        app.state.tasks = set()
        try:
            yield
        finally:
            tasks = list(app.state.tasks)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(title="DevMind adapter demo", lifespan=lifespan)


@app.post("/agents/devops", response_model=DevOpsResult)
async def devops(data: DevOpsRequest):
    return await run_devops(app.state.slm, data)


@app.get("/api/lab/info")
async def info():
    try:
        result = await app.state.slm.get("/health")
        result.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Adapter server unavailable") from exc
    return {**result.json(), "agents": AGENTS}


@app.get("/api/lab/benchmarks")
def benchmarks():
    return [
        {
            "name": p.name,
            "content": json.loads(p.read_text(encoding="utf-8"))
            if p.suffix == ".json"
            else p.read_text(encoding="utf-8"),
        }
        for p in sorted(EVALS.iterdir())
        if p.is_file() and p.suffix in {".json", ".md"}
    ]


class Project(Submission):
    name: str = Field(min_length=1, max_length=120)


class Invocation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    agent: str
    option: str
    parents: list[str] = Field(default_factory=list, max_length=8)
    alert: str = Field(default="", max_length=1000)
    traceback: str = Field(default="", max_length=4000)
    existing_tests: str = Field(default="", max_length=4000)

    @model_validator(mode="after")
    def check_choice(self):
        if self.option not in AGENTS.get(self.agent, {}):
            raise ValueError("Unknown prompt option for this agent")
        if len(set(self.parents)) != len(self.parents):
            raise ValueError("Select each result once")
        return self


@app.get("/api/lab/projects")
async def projects():
    return app.state.store.projects()


@app.post("/api/lab/projects", status_code=201)
async def create_project(data: Project):
    if data.url:
        try:
            data.files = await repository_files(data.url, data.language)
        except httpx.HTTPError as exc:
            raise HTTPException(502, "Could not read GitHub repository") from exc
    return app.state.store.create(data.name, data.model_dump(exclude={"name"}))


@app.get("/api/lab/projects/{project_id}/runs")
async def history(project_id: str):
    return app.state.store.history(project_id)


@app.post("/api/lab/projects/{project_id}/runs", status_code=202)
async def start(project_id: str, data: Invocation):
    store = app.state.store
    source = store.source(project_id)
    source.update(data.model_dump(include={"alert", "traceback", "existing_tests"}))
    run_id, parents = store.begin(project_id, data.agent, data.option, data.parents)

    async def execute():
        try:
            result = await invoke_agent(app.state.slm, data.agent, data.option, source, parents)
            store.finish(run_id, result["status"], result["output"])
        except asyncio.CancelledError:
            store.finish(run_id, "failed", error="Demo server stopped")
            raise
        except Exception as exc:
            store.finish(run_id, "failed", error=str(exc))

    task = asyncio.create_task(execute())
    app.state.tasks.add(task)
    task.add_done_callback(app.state.tasks.discard)
    return {"id": run_id}


class Review(BaseModel):
    decision: Literal["approved", "rejected"]


@app.post("/api/lab/projects/{project_id}/runs/{run_id}/review")
async def review(project_id: str, run_id: str, data: Review):
    app.state.store.review(project_id, run_id, data.decision)
    return {"id": run_id, "status": data.decision}
