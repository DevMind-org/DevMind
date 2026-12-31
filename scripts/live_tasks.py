"""Check the ten real routes using an isolated account on a local instance."""

from pathlib import Path
import json
import secrets
import time
import httpx
import sys
import os
from slm_server.config import ADAPTERS

out = Path(".devmind/live-tasks")
out.mkdir(exist_ok=True)
client = httpx.Client(base_url="http://127.0.0.1:8009", timeout=30, trust_env=False)
account = out / "account.json"
if not account.exists():
    user = dict(email=f"tasks{secrets.token_hex(4)}@example.org", password=secrets.token_hex(16))
    client.post("/auth/register", json=user).raise_for_status()
    with os.fdopen(os.open(account, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
        json.dump(user, f)
user = json.loads(account.read_text())
client.headers["Authorization"] = (
    "Bearer " + client.post("/auth/login", json=user).raise_for_status().json()["access_token"]
)
files = {
    "rates.py": "def postage(total):\n    if total < 0:\n        raise ValueError('invalid total')\n    return 0 if total > 50 else 5\n",
    "api.py": "from fastapi import FastAPI\napp = FastAPI(debug=True)\n\n@app.get('/orders/{order_id}')\ndef order(order_id: int):\n    return {'id':order_id}\n",
    "tests/test_rates.py": "from rates import postage\n\ndef test_fee():\n    assert postage(10) == 5\n",
}
pfile = out / "project.id"
if not pfile.exists():
    res = client.post(
        "/projects",
        json=dict(
            name="Tarifs locaux", local_files=[dict(path=k, content=v) for k, v in files.items()]
        ),
    )
    print(res.status_code, res.text[:320], flush=True)
    res.raise_for_status()
    pfile.write_text(res.json()["id"])
pid = pfile.read_text()
tasks = [
    dict(key="stage1"),
    dict(key="t2", file="rates.py"),
    dict(
        key="devops_v1",
        devops_task="diagnose",
        context="Workflow: tests\nFailed job: pytest\nLog excerpt:\nFAILED tests/test_rates.py::test_free - assert 5 == 0",
    ),
    dict(key="stage4", file="api.py"),
    dict(key="stage2", file="rates.py", context="No external imports. Check for dead code."),
    dict(
        key="stage3",
        file="api.py",
        context="Issue SEC-1. FastAPI debug mode enabled. Set debug to False.",
    ),
    dict(key="t1", file="rates.py"),
    dict(
        key="t2_v4",
        file="rates.py",
        context="from rates import postage. Add two short behavioral pytest tests.",
    ),
    dict(
        key="t3",
        file="rates.py",
        tests="def test_free():\n    assert postage(50) == 0",
        traceback="tests/test_rates.py:7: in test_free\n    assert postage(50)==0\nE   assert 5 == 0",
    ),
    dict(key="t4", file="rates.py", tests=files["tests/test_rates.py"]),
]


def get(rid):
    return client.get("/runs/" + rid).raise_for_status().json()


def check_result(r, key):
    assert r["adapter_key"] == key and r["status"] == "completed", r["id"]
    rep = r["report"]
    assert (
        rep["source"] == "local folder"
        and rep["adapter_task"]["key"] == key
        and len(rep["step_usage"]) == 1
    )
    assert rep["adapter_task"]["output"] is not None
    metrics = rep["step_usage"][0]["telemetry"]
    assert metrics["mock"] is False and metrics["adapter_sha256"] == ADAPTERS[key]["sha256"]


for task in tasks:
    key = task["key"]
    saved = out / (key + ".json")
    if saved.exists():
        existing = json.loads(saved.read_text())
        assert get(existing["id"]) == existing
        check_result(existing, key)
        print(key, "persisted", existing["status"], flush=True)
        continue
    if "verify" in sys.argv:
        raise ValueError("No record for " + key)
    res = client.post("/runs", json=dict(project_id=pid, engine="adapter", adapter_task=task))
    res.raise_for_status()
    rid = res.json()["id"]
    print(key, rid, flush=True)
    for i in range(330):
        r = get(rid)
        if r["status"] not in ("running", "pending"):
            break
        time.sleep(1)
    rep = r["report"]
    print(
        r["status"],
        rep.get("errors"),
        rep.get("source"),
        [(c["step"], c.get("http")) for c in rep.get("step_usage", [])],
        flush=True,
    )
    check_result(r, key)
    saved.write_text(json.dumps(r))
