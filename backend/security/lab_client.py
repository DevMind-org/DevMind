"""Constrained access to the local model service, including failed attempts."""

import hashlib
import json
import os
import time

import httpx

from backend.security.audit import create_audit_logger
from backend.security.guardrails import find_prompt_injection_signals, validate_dangerous_output
from backend.security.secrets import redact_object
from slm_server.config import REGISTRY

ROUTES = {
    "code_analysis": {"stage1", "stage2", "stage3", "stage4"},
    "review": {"base_review"},
    "test_generation": {"t1", "t2", "t2_ft", "t2_v4", "t4"},
    "debug": {"t3"},
    "devops": {"devops_v1"},
    "documentation": {"base_docs"},
}


async def infer(report, agent, route, **data):
    logger = create_audit_logger()
    clean = redact_object(data)
    serialized = json.dumps(clean, sort_keys=True)
    row = dict(
        step=route,
        agent=agent,
        model=REGISTRY["base_model"],
        prompt_version="workspace-v1",
        input_sha256=hashlib.sha256(serialized.encode()).hexdigest(),
        dataset=report["revision"],
        prompt_tokens=None,
        completion_tokens=None,
        status="failed",
        attempt=len(report["step_usage"]) + 1,
    )
    report["step_usage"].append(row)
    start = time.perf_counter()
    metrics = {}
    try:
        if route not in ROUTES.get(agent, set()) or find_prompt_injection_signals(serialized):
            row["status"] = "blocked"
            raise PermissionError("Guard refused request")
        async with httpx.AsyncClient(timeout=300, trust_env=False) as client:
            base = os.getenv("SLM_URL", "http://127.0.0.1:8011")
            res = await client.post(base + "/infer/" + route, json=clean)
            row["http"] = res.status_code
            if res.is_error:
                metrics = json.loads(res.headers.get("X-DevMind-Metrics", "{}"))
                if res.status_code == 403:
                    row["status"] = "blocked"
                if res.status_code == 502 and res.headers.get("X-Adapter-Error") == "contract":
                    report["errors"].append(
                        {
                            "step": agent,
                            "message": f"{route} returned an invalid result. Check the file and inputs, then try again.",
                        }
                    )
                    return None
                res.raise_for_status()
            body = res.json()
            metrics = body["metrics"]
            if metrics["mock"] or metrics.get("adapter") != route or body.get("warning"):
                raise ValueError("Live routing required")
            validate_dangerous_output(body["output"])
            row["status"] = "completed"
            return redact_object(body["output"])
    except Exception as exc:
        report["errors"].append(
            {
                "step": agent,
                "message": f"{route} {row['status']} ({type(exc).__name__}, HTTP {row.get('http', 'unavailable')})",
            }
        )
        return None
    finally:
        row["latency_ms"] = round((time.perf_counter() - start) * 1000)
        if metrics:
            row.update(
                prompt_tokens=metrics.get("tokens_in"),
                completion_tokens=metrics.get("tokens_out"),
                telemetry=metrics,
            )
        await logger.log_event(
            run_id=report["run_id"],
            agent=agent,
            action="adapter_call",
            status=row["status"],
            decision="denied" if row["status"] == "blocked" else "allowed",
            result=row,
        )
