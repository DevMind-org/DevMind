"""Local-only demo API. Run one worker so checkpoints and events share a lifetime."""

import asyncio
import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException
from langgraph.types import Command
from pydantic import BaseModel

from orchestrator.devops import DevOpsRequest, DevOpsResult, run_devops
from orchestrator.graph import STAGES, build_graph
from orchestrator.inputs import Submission
from .adapter_sources import repository_files

EVALS = Path(__file__).resolve().parents[2] / "handoff/evals"


@asynccontextmanager
async def lifespan(app):
    async with httpx.AsyncClient(
        base_url=os.getenv("SLM_URL", "http://127.0.0.1:8011"), timeout=300
    ) as client:
        app.state.slm = client
        app.state.runs = {}
        try:
            yield
        finally:
            tasks = [run.task for run in app.state.runs.values() if run.task]
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(title="DevMind adapter demo", lifespan=lifespan)


class Run:
    def __init__(self, client):
        self.id = uuid4().hex
        self.status = "running"
        self.error = ""
        self.steps = {stage: {"status": "pending"} for stage in (*STAGES, "approval")}
        self.events = []
        self.outputs = {}
        self.proposals = []
        self.task = None
        self.graph = build_graph(client, self.event)
        self.config = {"configurable": {"thread_id": self.id}}

    def event(self, stage, status, message, latency):
        details = dict(stage=stage, status=status, message=message, latency_s=latency)
        self.steps[stage] = details
        self.events.append({**details, "time": time.time()})

    def launch(self, payload):
        self.status = "running"
        self.task = asyncio.create_task(self.execute(payload))

    async def execute(self, payload):
        try:
            async for update in self.graph.astream(payload, self.config, stream_mode="values"):
                self.outputs = update.get("outputs", {})
                self.proposals = update.get("proposals", [])
            state = await self.graph.aget_state(self.config)
            if state.next:
                self.status = "awaiting_approval"
                self.event("approval", "waiting", "Review proposed changes", None)
            else:
                self.status = state.values.get("decision", "completed")
                self.event(
                    "approval",
                    self.status if self.proposals else "skipped",
                    "Decision recorded" if self.proposals else "No proposed changes",
                    None,
                )
        except Exception as exc:
            self.status = "failed"
            self.error = str(exc)
            for stage, step in self.steps.items():
                if step["status"] == "running":
                    self.event(stage, "failed", self.error, None)

    def snapshot(self):
        return dict(
            id=self.id,
            status=self.status,
            steps=self.steps,
            events=self.events,
            outputs=self.outputs,
            proposals=self.proposals,
            error=self.error,
        )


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
    return result.json()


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


@app.post("/api/lab/runs", status_code=202)
async def start(data: Submission):
    if data.url:
        try:
            data.files = await repository_files(data.url, data.language)
        except httpx.HTTPError as exc:
            raise HTTPException(502, "Could not read GitHub repository") from exc
    runs = app.state.runs
    if len(runs) >= 64:
        oldest = next(
            (
                key
                for key, run in runs.items()
                if run.status in {"failed", "completed", "approved", "rejected"}
            ),
            None,
        )
        if oldest is None:
            raise HTTPException(429, "All local review slots are in use")
        del runs[oldest]
    run = Run(app.state.slm)
    runs[run.id] = run
    run.launch({"submission": data.model_dump()})
    return {"id": run.id}


def lookup(run_id):
    run = app.state.runs.get(run_id)
    if run is None:
        raise HTTPException(404, "Run unavailable")
    return run


@app.get("/api/lab/runs/{run_id}")
async def snapshot(run_id: str):
    return lookup(run_id).snapshot()


class Review(BaseModel):
    decision: Literal["approved", "rejected"]


@app.post("/api/lab/runs/{run_id}/review", status_code=202)
async def review(run_id: str, review: Review):
    run = lookup(run_id)
    if run.status != "awaiting_approval":
        raise HTTPException(409, "Run has no pending decision")
    run.launch(Command(resume=review.decision))
    return {"id": run.id}
