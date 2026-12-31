"""Cross-check the curated evidence without a running server or model downloads."""

from pathlib import Path
import hashlib
import json

root = Path(__file__).resolve().parents[1]
folder = root / "docs/evidence"


def read(name):
    return json.loads((folder / (name + ".json")).read_text(encoding="utf8"))


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def main():
    full = read("workflow")
    assert full["status"] == "completed" and not full["errors"]
    assert full["deployment"]["published"] is False and full["deployment"]["status"] == "pass"
    assert full["quality_gate"]["status"] == "fail"
    assert full["fixes"]["applied_to_host"] is False
    assert full["fixes"]["triage"]["needs_human"] is True
    assert full["tests"]["model_executed"] and full["tests"]["before"]["coverage"] == 17.65
    assert full["tests"]["after"]["failed"] == 1 and full["tests"]["after"]["coverage"] == 100
    assert full["fixes"]["rerun"]["passed"] == 11 and full["fixes"]["rerun"]["failed"] == 0
    assert (
        len(full["step_usage"]) == 6 and len(full["audit"]) == full["audit_summary"]["event_count"]
    )
    assert digest(folder / "export.md") == full["approval_export_sha256"]
    export = (folder / "export.md").read_text(encoding="utf8")
    assert full["run_id"] in export and full["revision"] in export
    for call in full["step_usage"]:
        assert call["input_sha256"] in export and call["telemetry"]["mock"] is False
    for step in full["trace"]:
        calls = [c for c in full["step_usage"] if c["agent"] == step["agent"]]
        if calls:
            for key in ("latency_ms", "prompt_tokens", "completion_tokens"):
                assert step[key] == sum(c[key] for c in calls)
    assert read("review")["source_run_ids"]["code_analysis"] == read("analysis")["run_id"]
    assert read("review")["revision"] == read("analysis")["revision"] == full["revision"]
    assert read("rejection")["run_state"] == "cancelled"
    assert read("repository")["semgrep"]["available"]
    assert read("repository")["revision"] == read("repository-offline")["revision"]
    assert (
        read("repository")["status"] == "completed"
        and read("repository-offline")["status"] == "partial"
    )
    assert {s["gate"] for s in read("ci").values()} == {"pass", "fail", "unavailable"}
    assert all(not r["errors"] for r in read("browser").values())
    assert (
        digest(root / "docs/demo/DevMind.mp4")
        == "b7f97b330051003b77aff772869ea1f513232dbccef39c731cc4d885ca12e99d"
    )
    assert json.loads((root / "frontend/public/study.json").read_text()) == json.loads(
        (root / "evaluation/results/summary.json").read_text()
    )
    print("Verified fixture, trace, handoff, export, gates, browser, video digest and dashboard")


if __name__ == "__main__":
    main()
