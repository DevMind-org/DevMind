"""Exercise a local API and preserve only non-sensitive verification data."""

import argparse
import json
import secrets
import time
from pathlib import Path
import httpx

parser = argparse.ArgumentParser()
parser.add_argument(
    "action",
    choices=[
        "demo",
        "smoke",
        "full",
        "single",
        "approve",
        "reject",
        "restart",
        "github",
        "check",
        "cancel",
        "review",
        "verify-review",
    ],
)
parser.add_argument("--base", default="http://127.0.0.1:8009")
args = parser.parse_args()
assert args.base.startswith(("http://127.0.0.1:", "http://localhost:"))
c = httpx.Client(base_url=args.base, timeout=60, trust_env=False)
folder = Path(".devmind")
folder.mkdir(exist_ok=True)
auth = folder / "local-user.json"
if not auth.exists():
    user = {
        "email": "review-" + secrets.token_hex(4) + "@example.org",
        "password": secrets.token_urlsafe(24),
    }
    c.post("/auth/register", json=user).raise_for_status()
    auth.write_text(json.dumps(user))
user = json.loads(auth.read_text())
c.headers["Authorization"] = (
    "Bearer " + c.post("/auth/login", json=user).raise_for_status().json()["access_token"]
)


def request(method, path, **kw):
    return c.request(method, path, **kw).raise_for_status().json()


def get(path):
    return request("GET", path)


real = args.action == "github"
name = "Sample Project" if real else "Parcel service"
project = next((p for p in get("/projects") if p["name"] == name), None)
if not project:
    project = request(
        "POST",
        "/projects",
        json={"name": name, "repo_url": "https://github.com/pypa/sampleproject" if real else None},
    )
if args.action == "demo":
    if not any(p["name"] == "Shipping boundary" for p in get("/projects")):
        request("POST", "/projects", json={"name": "Shipping boundary", "repo_url": None})
    print("Demo project ready")
    raise SystemExit(0)
idfile = folder / ("github.id" if real else "live.id")
if args.action in ("smoke", "single", "full", "github", "cancel", "review"):
    payload = dict(project_id=project["id"], engine="adapter")
    if args.action in ("single", "github", "cancel"):
        payload.update(target_agent="code_analysis")
    elif args.action == "review":
        payload.update(target_agent="review", input_handoffs={"code_analysis": idfile.read_text()})
    else:
        payload["preview"] = True
    run = request("POST", "/runs", json=payload)
    rid = run["id"]
    idfile.write_text(rid)
    print("started", rid, flush=True)
    if args.action == "cancel":
        assert request("POST", f"/runs/{rid}/cancel")["status"] == "cancelled"
else:
    rid = idfile.read_text()
if args.action in ("approve", "reject"):
    aid = get("/runs/" + rid)["report"]["approval_id"]
    path = f"/approvals/{aid}/{args.action}"
    request("POST", path)
    assert c.post(path).status_code == 409
    print("replay refused")
for _ in range(720):
    result = get("/runs/" + rid)
    if result["status"] not in ("pending", "running") and not (
        args.action == "approve" and result["status"] == "approval_required"
    ):
        break
    time.sleep(2)
report = result.get("report") or {}
print(result["status"], report.get("summary"), report.get("errors"), report.get("deployment"))
print("revision", report.get("revision"), "gate", report.get("quality_gate"))
if report.get("revision"):
    label = "review" if args.action == "verify-review" else args.action
    if label == "review":
        assert (
            report["source_run_ids"]["code_analysis"]
            == json.loads((folder / "single.json").read_text())["run_id"]
        )
    typed = get(f"/runs/{rid}/report")
    md = c.get(f"/runs/{rid}/report.md").raise_for_status().text
    assert typed["revision"] == report["revision"] and report["revision"] in md
    assert typed["step_usage"] == report["step_usage"]
    for call in report["step_usage"]:
        assert call["input_sha256"] in md
    trace = get(f"/runs/{rid}/trace")
    for agent in {c["agent"] for c in report["step_usage"]}:
        step = next(x for x in trace if x["agent"] == agent)
        for k in ("prompt_tokens", "completion_tokens", "latency_ms"):
            values = [
                c[k] for c in report["step_usage"] if c["agent"] == agent and c[k] is not None
            ]
            if values:
                assert sum(values) == step[k], (agent, k)
    (folder / (label + "-trace.json")).write_text(json.dumps(trace, indent=2))
    print("trace and export match", len(report["step_usage"]))
    (folder / (label + ".json")).write_text(json.dumps(report, indent=2))
if args.action == "restart":
    assert report == json.loads((folder / "approve.json").read_text())
    print("persisted report identical")
