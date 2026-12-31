"""Collect one local browser run and repeat its tests in isolated containers for the film."""

import hashlib
import json
from pathlib import Path
import httpx

from backend.agents.workspace import digest
from backend.security.sandbox import run_in_sandbox
from backend.security.verification import example, proposed_fix, contract_tests, validated_test

root = Path(".devmind/silent")
rid = (root / "run.id").read_text()
account = json.loads((root / "demo-account.json").read_text())
c = httpx.Client(base_url="http://127.0.0.1:8009", timeout=60, trust_env=False)
c.headers["Authorization"] = (
    "Bearer " + c.post("/auth/login", json=account).raise_for_status().json()["access_token"]
)
data = c.get("/runs/" + rid).raise_for_status().json()
assert data["status"] == "completed", data["status"]
report = data["report"]
assert report["run_id"] == rid and report["revision"] == report["snapshot"] == digest(example())
assert (
    not report["errors"]
    and report["deployment"]["status"] == "pass"
    and report["deployment"]["published"] is False
)
assert report["quality_gate"]["status"] == "fail"
assert report["tests"]["model_executed"] and report["semgrep"]["available"]
assert report["fixes"]["applied_to_host"] is False
assert len(report["step_usage"]) == 6
trace = c.get("/runs/" + rid + "/trace").raise_for_status().json()
for call in report["step_usage"]:
    assert call["telemetry"]["mock"] is False and call["http"] == 200
    step = next(s for s in trace if s["agent"] == call["agent"])
    assert all(step[k] == call[k] for k in ("latency_ms", "prompt_tokens", "completion_tokens"))
md = c.get(f"/runs/{rid}/report.md").raise_for_status().content
(root / "api-export.md").write_bytes(md)
(root / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
files = example()
fix = proposed_fix(files)
assert report["fixes"]["fixes"] == [fix]
generated = report["tests"]["generated"]
assert set(generated) == {"test_dm_contract.py", "test_dm_model.py"}
assert generated["test_dm_contract.py"] == contract_tests()
validated_test(generated["test_dm_model.py"])
suite = {**files, **generated}
patch = {**suite, fix["file"]: files[fix["file"]].replace(fix["before"], fix["after"], 1)}
cmd = ["python", "-m", "pytest", "-v", "--tb=short", "--color=no", "-p", "no:cacheprovider"]
results = {}
for key, source, counters in [
    ("existing", files, report["tests"]["before"]),
    ("combined", suite, report["tests"]["after"]),
    ("repaired", patch, report["fixes"]["rerun"]),
]:
    rst = run_in_sandbox(source, cmd, timeout=40)
    assert not rst["timed_out"] and rst["exit_code"] == counters["exit_code"]
    out = rst["stdout"]
    assert out.count(" PASSED") == counters["passed"]
    assert out.count(" FAILED") == counters["failed"]
    print(key, counters["passed"], counters["failed"], counters["coverage"], flush=True)
    results[key] = {
        "stdout": out,
        "exit_code": rst["exit_code"],
        "source_sha256": digest(source),
        **{
            k: counters[k]
            for k in ("passed", "failed", "skipped", "collection_errors", "errors", "coverage")
        },
    }
assert digest(example()) == report["revision"]
evidence = dict(
    run_id=rid,
    revision=report["revision"],
    command=cmd,
    tests=results,
    trace=trace,
    step_usage=report["step_usage"],
    gate=report["quality_gate"],
    deployment=report["deployment"],
    audit_summary=report["audit_summary"],
    export_sha256=hashlib.sha256(md).hexdigest(),
)
(root / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
print("isolated reruns match all API counts and original files are unchanged")
