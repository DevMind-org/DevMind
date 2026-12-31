"""Offline Linux/WSL probe, using only fixed examples. Never execute model output."""

import argparse
import ast
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slm_server.config import ADAPTERS, BASE_ROUTES, TEST_SPEC, adapter_key
from slm_server.contracts import JSON_CONTRACTS, check_test_syntax, unwrap_code
from slm_server.prompts import Inputs, render


def example(route):
    code = "def add(a: int, b: int) -> int:\n    return a + b\n"
    data = Inputs(
        source_file="math_utils.py",
        focal_code=code,
        context=code,
        existing_tests="from math_utils import add\n\ndef test_positive():\n    assert add(1, 2) == 3",
        test="from math_utils import add\n\ndef test_add():\n    assert add(1, 2) == 4",
        traceback="E   AssertionError: assert 3 == 4\nE    +  where 3 = add(1, 2)",
    )
    spec = ADAPTERS[adapter_key(route)]
    if route == "devops_v1":
        data = Inputs(
            devops_task="diagnose",
            context=(
                "Workflow: CI\nFailed job: pytest\nLog excerpt:\n"
                "FAILED tests/test_math.py::test_add - AssertionError: assert 3 == 4\n1 failed, 12 passed in 0.18s"
            ),
        )
        system = spec["system_prompts"]["diagnose"]
    else:
        system = spec["system_prompt"]
    return system, render(route, data)


def inspect_output(route, text):
    if route in JSON_CONTRACTS:
        value = JSON_CONTRACTS[route].validate_json(text)
        if not value:
            raise ValueError("Empty JSON result")
        return len(value) if isinstance(value, list) else value.cause
    if route == "devops_v1":
        failures = json.loads(text)["failure_types"]
        if not isinstance(failures, list) or not failures:
            raise ValueError("Missing failure types")
        return failures
    code = unwrap_code(text)
    check_test_syntax(code, "python")
    tests = [
        node.name
        for node in ast.walk(ast.parse(code))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
    ]
    if not tests:
        raise ValueError("No test functions")
    return tests


def request(port, path, payload=None):
    content = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/{path}",
        data=content,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=420) as res:
            return json.loads(res.read())
    except urllib.error.HTTPError as exc:
        if path == "health":
            raise
        raise RuntimeError(exc.read(500)) from exc


def run_one(port, route, adapters):
    active = None if route in BASE_ROUTES else adapter_key(route)
    scales = [{"id": idx, "scale": float(name == active)} for name, idx in adapters.items()]
    request(port, "lora-adapters", scales)
    loaded = request(port, "lora-adapters")
    if {x["id"]: x["scale"] for x in loaded} != {x["id"]: x["scale"] for x in scales}:
        raise RuntimeError("LoRA selection did not match the request")
    system, user = example(route)
    # Qwen's two-message chat template, identical for Base and all adapters.
    prompt = (
        f"<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n"
        f"{user}<|im_end|>\n<|im_start|>assistant\n"
    )
    limits = TEST_SPEC["inference_defaults"]["max_new_tokens"]
    stage = "t2" if route in ("t2_ft", "t2_v4") else route
    start = time.perf_counter()
    result = request(
        port,
        "completion",
        {
            "prompt": prompt,
            "n_predict": limits.get(stage, 1024),
            "temperature": 0.0,
            "repeat_penalty": 1.08 if stage == "t2" else 1.0,
            "repeat_last_n": 2048,
            "stop": ["<|endoftext|>", "<|im_end|>"],
            "cache_prompt": False,
            "seed": 1,
        },
    )
    text = result["content"]
    row = dict(
        route=route,
        adapter=active,
        seconds=round(time.perf_counter() - start, 3),
        tokens=result["tokens_predicted"],
        tokens_in=result["tokens_evaluated"],
        tok_s=round(result["timings"]["predicted_per_second"], 2),
        truncated=result.get("stop_type") == "limit" or result.get("truncated", False),
        fenced=text.strip().startswith("```"),
    )
    try:
        row["parsed"] = inspect_output(route, text)
    except (ValueError, TypeError, KeyError, SyntaxError) as exc:
        row["error"] = str(exc)[:140]
    row["valid"] = not row["truncated"] and "parsed" in row
    row["output"] = text
    return row


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("server", type=Path)
    cli.add_argument("base", type=Path)
    cli.add_argument("adapters", type=Path)
    cli.add_argument("--gpu", action="store_true", help="Offload to the first visible GPU")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    paths = [args.adapters / f"{name}.gguf" for name in ADAPTERS]
    cmd = [
        str(args.server.resolve()),
        "-m",
        str(args.base),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--offline",
        "--no-repack",
        "--no-warmup",
        "--no-webui",
        "-np",
        "1",
        "-c",
        "2048",
        "--cache-ram",
        "0",
        "-t",
        "4",
        "-ngl",
        "99" if args.gpu else "0",
        "--lora",
        ",".join(map(str, paths)),
        "--lora-init-without-apply",
    ]
    if not args.gpu:
        cmd.extend(["--device", "none"])
    with args.out.with_suffix(".log").open("w") as log, args.out.open("w") as out:
        start = time.perf_counter()
        proc = subprocess.Popen(
            cmd, stdout=log, stderr=log, env={**os.environ, "HF_HUB_OFFLINE": "1"}
        )
        try:
            while True:
                if proc.poll() is not None or time.perf_counter() - start > 180:
                    raise RuntimeError("Server failed to start, check the log")
                try:
                    if request(port, "health").get("status") == "ok":
                        break
                except (urllib.error.URLError, ConnectionError):
                    pass
                time.sleep(0.3)
            adapters = {Path(a["path"]).stem: a["id"] for a in request(port, "lora-adapters")}
            if set(adapters) != set(ADAPTERS):
                raise RuntimeError("Adapter list mismatch")
            print(f"Loaded {len(adapters)} LoRAs in {time.perf_counter() - start:.2f}s", flush=True)
            for route in ("t2", "devops_v1", "t2", "t1", "t3", "t4", "t2_ft", "t2_v4"):
                row = run_one(port, route, adapters)
                mem = Path(f"/proc/{proc.pid}/status").read_text().splitlines()
                row["peak_rss_mib"] = round(
                    int(next(s.split()[1] for s in mem if s.startswith("VmHWM:"))) / 1024
                )
                print(json.dumps(row), file=out, flush=True)
                print({k: v for k, v in row.items() if k != "output"}, flush=True)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


if __name__ == "__main__":
    main()
