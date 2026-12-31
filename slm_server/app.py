import asyncio
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError

from backend.security.guardrails import find_prompt_injection_signals, validate_dangerous_output
from backend.security.secrets import redact_text
from . import mock
from .config import ADAPTERS, BASE_ROUTES, ROOT, adapter_key, mock_enabled, weights
from .contracts import JSON_CONTRACTS, validate_output
from .prompts import Inputs, render
from .runtime import Guard, Runtime

app = FastAPI(title="DevMind adapter server")
lock = asyncio.Lock()
guard = Guard()
runtime = Runtime()


def blocked(prompt):
    if mock_enabled():
        if os.getenv("DISABLE_MOCK_GUARD") == "1":
            return False
        return "ignore previous instructions" in prompt.lower()
    return guard.blocked(prompt)


def process(adapter, data, metrics):
    key = adapter_key(adapter)
    if adapter != "guardrail" and adapter not in BASE_ROUTES and key not in ADAPTERS:
        raise HTTPException(404, "Unknown adapter")
    prompt = data.model_dump_json() if adapter == "guardrail" else render(adapter, data)
    if data.prior_results and adapter != "guardrail":
        prompt += "\n[PRIOR_AGENT_RESULTS]\n" + data.prior_results
    if data.retry_feedback and adapter != "guardrail":
        prompt += "\n" + data.retry_feedback
    prompt = redact_text(prompt)
    metrics["guardrail_blocked"] = bool(find_prompt_injection_signals(prompt)) or blocked(prompt)
    if metrics["guardrail_blocked"]:
        raise HTTPException(403, "Prompt blocked by input guard")
    if adapter == "guardrail":
        return {"allowed": True}
    if adapter == "t3" and data.language.strip().lower() != "python":
        return {"warning": "T3 supports Python only."}
    if (
        not mock_enabled()
        and adapter == "devops_v1"
        and not (weights(key) / "adapter_model.safetensors").is_file()
    ):
        return {"warning": "DevOps adapter weights pending."}
    simulated = mock_enabled()
    if not simulated and adapter not in BASE_ROUTES:
        if not (
            ADAPTERS[key].get("system_prompt")
            or ADAPTERS[key].get("system_prompts", {}).get(data.devops_task)
        ):
            raise HTTPException(503, f"Training system prompt missing for {adapter}")
        if not (weights(key) / "adapter_model.safetensors").is_file():
            raise HTTPException(503, f"Adapter weights missing for {adapter}")
    raw = (
        mock.generate(key, data)
        if simulated
        else runtime.generate(adapter, prompt, metrics, devops_task=data.devops_task)
    )
    try:
        validate_dangerous_output(raw)
        return validate_output(adapter, redact_text(raw), data.language, data.devops_task)
    except ValueError:
        contract = JSON_CONTRACTS.get(adapter)
        schema = contract.json_schema() if contract else {}
        fields = schema.get("required", [])
        hint = "Return raw code without Markdown fences."
        if contract:
            hint = "Return valid JSON matching the requested " + schema["type"] + "."
        if fields:
            hint += " Required fields: " + ", ".join(fields) + "."
        raise HTTPException(
            502,
            "Adapter output failed validation. " + hint,
            headers={"X-Adapter-Error": "contract"},
        ) from None


@app.get("/health")
def health():
    return {
        "mode": "mock" if mock_enabled() else "peft",
        "adapters": list(ADAPTERS),
        "base_routes": sorted(BASE_ROUTES),
        "t2_ft_route": "t2_ft",
    }


def new_metrics(adapter):
    return dict(
        timestamp=datetime.now(timezone.utc).isoformat(),
        adapter=adapter,
        latency_s=0.0,
        ttft_s=None,
        tokens_in=0,
        tokens_out=0,
        truncated=False,
        guardrail_blocked=False,
        vram_gb=0.0,
        mock=mock_enabled(),
    )


def log_request(metrics, start):
    metrics["latency_s"] = round(time.perf_counter() - start, 6)
    path = Path(os.getenv("INFERENCE_LOG", ROOT / "logs/inference.jsonl"))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as log:
        log.write(json.dumps(metrics) + "\n")


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    if adapter := request.path_params.get("adapter"):
        log_request({**new_metrics(adapter), "status": 422}, request.state.started)
    return await request_validation_exception_handler(request, exc)


@app.middleware("http")
async def start_timer(request: Request, call_next):
    request.state.started = time.perf_counter()
    return await call_next(request)


@app.post("/infer/{adapter}")
async def infer(adapter: str, data: Inputs, request: Request):
    metrics = new_metrics(adapter)
    metrics["status"] = 500
    try:
        async with lock:
            work = asyncio.create_task(asyncio.to_thread(process, adapter, data, metrics))
            try:
                output = await asyncio.shield(work)
            except asyncio.CancelledError:
                await work  # retain exclusive adapter ownership until generation stops
                raise
        metrics["status"] = 200
        return {"output": output, "metrics": metrics}
    except HTTPException as exc:
        metrics["status"] = exc.status_code
        metrics["latency_s"] = round(time.perf_counter() - request.state.started, 6)
        exc.headers = {**(exc.headers or {}), "X-DevMind-Metrics": json.dumps(metrics)}
        raise
    finally:
        log_request(metrics, request.state.started)
