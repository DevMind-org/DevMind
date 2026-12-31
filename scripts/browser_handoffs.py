"""Exercise independent adapter roles through React and verify their persisted lineage."""

import argparse
import hashlib
import json
import time
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import expect, sync_playwright


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def counts(value):
    return {
        k: value[k]
        for k in (
            "status",
            "coverage",
            "passed",
            "failed",
            "errors",
            "skipped",
            "collection_errors",
            "model_cases",
            "timeout",
        )
        if k in value
    }


def run(ui):
    assert urlparse(ui).hostname in ("127.0.0.1", "localhost")
    folder = Path(".devmind")
    account = json.loads((folder / "local-user.json").read_text())
    producers = {
        "code_analysis": ("Analysis", "analysis", []),
        "review": ("Review", "review", ["code_analysis"]),
        "test_generation": ("Tests", "tests", ["code_analysis", "review"]),
        "debug": ("Debug", "fixes", ["test_generation"]),
        "quality": ("Quality", "quality_gate", ["code_analysis", "test_generation"]),
        "documentation": (
            "Documentation",
            "documentation",
            ["code_analysis", "review", "test_generation", "quality"],
        ),
        "devops": ("DevOps", "devops", ["code_analysis", "review", "test_generation", "quality"]),
    }
    errors = []
    records = {}
    values = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on(
            "console", lambda msg: errors.append(msg.text[:160]) if msg.type == "error" else None
        )
        page.goto(ui + "/login")
        page.get_by_placeholder("Email address").fill(account["email"])
        page.locator("input[type=password]").fill(account["password"])
        page.get_by_role("button", name="Sign In", exact=True).click()
        page.wait_for_url("**/dashboard")
        page.goto(ui + "/verification")
        controls = page.locator("main select")
        controls.first.select_option(label="Shipping boundary")
        page.wait_for_timeout(1200)
        revision = None
        for agent, (label, section, inputs) in producers.items():
            controls.nth(1).select_option(agent)
            if agent == "test_generation":
                controls.nth(2).select_option("t2_ft")
            expected = {i: records[i]["run_id"] for i in inputs}
            for source, source_id in expected.items():
                page.get_by_label(producers[source][0] + " input", exact=True).select_option(
                    "latest" if agent == "quality" else source_id
                )
            with page.expect_response(
                lambda r: r.request.method == "POST" and urlparse(r.url).path == "/runs"
            ) as sent:
                page.get_by_role("button", name="Run agent", exact=True).click()
            assert sent.value.ok, (agent, sent.value.status, sent.value.text()[:120])
            result = sent.value.json()
            rid = result["id"]
            print(agent, rid, "started", flush=True)
            assert result["source_run_ids"] == expected
            timeout = time.monotonic() + 720
            while result["status"] in ("running", "pending"):
                assert time.monotonic() < timeout
                response = page.wait_for_event(
                    "response",
                    predicate=lambda r: r.request.method == "GET"
                    and urlparse(r.url).path == "/runs",
                    timeout=30000,
                )
                result = next(x for x in response.json() if x["id"] == rid)
            report = result["report"]
            assert result["status"] == "completed" and report[section], (
                agent,
                result["status"],
                report.get("errors"),
            )
            assert report["source_run_ids"] == expected
            if revision is None:
                revision = report["revision"]
            assert report["revision"] == revision and report["snapshot"] == revision
            for source in inputs:
                assert report["inputs"][source] == digest(values[source]), source
            calls = report["step_usage"]
            assert (agent == "quality") == (not calls)
            assert all(c.get("telemetry", {}).get("mock") is False for c in calls)
            values[agent] = report[section]
            if agent == "quality":
                assert report["inputs"]["semgrep"] == records["code_analysis"]["scan_sha256"]
            export = page.get_by_role("button", name="Export Markdown ↓")
            expect(export).to_be_visible(timeout=15000)
            with page.expect_download() as dl:
                export.click()
            text = Path(dl.value.path()).read_text(encoding="utf8")
            assert all(s in text for s in [rid, revision, *expected.values()])
            records[agent] = dict(
                run_id=rid,
                status=report["status"],
                revision=revision,
                source_run_ids=expected,
                inputs=report["inputs"],
                section_sha256=digest(values[agent]),
                calls=calls,
                errors=report["errors"],
                audit=report["audit_summary"],
                export_sha256=hashlib.sha256(text.encode()).hexdigest(),
            )
            if agent == "code_analysis":
                records[agent]["scan_sha256"] = digest(report["semgrep"])
            if agent == "quality":
                records[agent]["gate"] = values[agent]
            if agent == "test_generation":
                tests = values[agent]
                records[agent].update(
                    model_submitted=tests["model_submitted"],
                    model_executed=tests["model_executed"],
                    before=counts(tests["before"]),
                    after=counts(tests["after"]),
                    contract_original=counts(tests.get("contract_original", {})),
                )
                if tests["after"].get("collection_errors"):
                    assert not tests["model_executed"]
                    expect(
                        page.get_by_text("Collection failed.", exact=False).first
                    ).to_be_visible()
            if agent == "debug":
                for key in ("rerun", "contract_rerun"):
                    records[agent][key] = counts(values[agent].get(key, {}))
                expect(page.get_by_text("Isolated repair", exact=False).first).to_be_visible()
            if agent == "devops":
                records[agent]["gate"] = values[agent].get("quality_gate")
            (folder / "handoff-browser.json").write_text(
                json.dumps(dict(roles=records, errors=errors), indent=2) + "\n"
            )
            print(agent, report["status"], report["errors"], flush=True)
        assert not errors
        assert all(x["status"] == "completed" for x in records.values())
        assert values["test_generation"]["status"] == "fail"
        assert values["debug"]["contract_rerun"]["status"] == "pass"
        if values["test_generation"]["after"].get("collection_errors"):
            assert values["test_generation"]["contract_original"]["failed"] == 1
            assert values["debug"]["rerun"]["collection_errors"] > 0
        else:
            assert values["test_generation"]["model_executed"]
        assert values["devops"]["quality_gate"] == values["quality"]["status"] == "fail"
        assert values["quality"]["semgrep_available"]
        browser.close()
        print("All seven individual roles and export checks passed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ui", default="http://127.0.0.1:5179")
    run(parser.parse_args().ui)
