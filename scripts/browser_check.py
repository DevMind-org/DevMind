"""Playwright acceptance and local screen recording. Use a dedicated demo account."""

import argparse
import json
import time
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from playwright.sync_api import sync_playwright, expect


def run(args):
    folder = Path(".devmind/output/playwright")
    folder.mkdir(parents=True, exist_ok=True)
    credentials = json.loads(Path(".devmind/local-user.json").read_text())
    assert urlparse(args.ui).hostname in ("127.0.0.1", "localhost")
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        opts = {"width": 1440, "height": 900}
        context = browser.new_context(viewport=opts, accept_downloads=True)
        auth = context.new_page()
        auth.goto(args.ui + "/login")
        auth.get_by_placeholder("Email address").fill(credentials["email"])
        auth.locator("input[type=password]").fill(credentials["password"])
        auth.get_by_role("button", name="Sign In", exact=True).click()
        auth.wait_for_url("**/dashboard")
        signed = context.storage_state()
        context.close()
        record = (
            {}
            if args.action == "check"
            else dict(record_video_dir=str(folder), record_video_size=opts)
        )
        context = browser.new_context(
            viewport=opts, storage_state=signed, accept_downloads=True, **record
        )
        start = time.monotonic()
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda m: errors.append(m.text[:180]) if m.type == "error" else None)
        markers = {}

        def mark(label):
            markers[label] = round(time.monotonic() - start, 3)
            print(label, markers[label], flush=True)

        def shot(label):
            page.wait_for_timeout(700)
            page.screenshot(path=folder / (label + ".png"))
            mark(label)

        def button(name):
            return page.get_by_role("button", name=name, exact=True)

        def visit(path):
            page.goto(args.ui + path)
            page.wait_for_selector("main")
            page.wait_for_timeout(800)

        visit("/verification")
        expect(page.get_by_text("Repository verification")).to_be_visible()
        project = page.locator("main select").first
        expect(project.locator("option", has_text="Parcel service").first).to_be_attached()
        project.select_option(
            label="Shipping boundary" if args.action == "launch" else "Parcel service"
        )
        page.wait_for_timeout(1500)
        if args.action in ("launch", "check"):
            if args.action == "launch":
                page.locator("main select").nth(2).select_option("t2_ft")
            shot("input")
            button("Run workflow").click()
            page.wait_for_url("**/verification?project=*&run=*")
            page.wait_for_timeout(1500)
            run_id = parse_qs(urlparse(page.url).query)["run"][0]
            if args.action == "check":
                button("Cancel run").click()
                expect(page.get_by_text("cancelled", exact=True)).to_be_visible(timeout=20000)
                visit("/models")
                expect(page.get_by_text("devops_v1", exact=True)).to_be_visible()
                visit("/evaluation")
                button("Test adapters").click()
                expect(page.get_by_text("Qwen Coder 3B · T2 LoRA").first).to_be_visible()
                shot("evaluation-check")
            else:
                Path(".devmind/live.id").write_text(run_id)
                Path(".devmind/demo.id").write_text(run_id)
                Path(".devmind/demo-project.id").write_text(
                    parse_qs(urlparse(page.url).query)["project"][0]
                )
                shot("running")
                expect(button("Approve preview")).to_be_visible(timeout=1500000)
                shot("approval")
                button("Approve preview").click()
                expect(
                    page.get_by_text("Deployment preview · pass · No external changes", exact=True)
                ).to_be_visible(timeout=90000)
                shot("result")
                with page.expect_download() as download:
                    button("Export Markdown ↓").click()
                export = folder / "export.md"
                download.value.save_as(export)
                assert run_id in export.read_text(encoding="utf8")
                page.reload()
                expect(
                    page.get_by_text("Deployment preview · pass · No external changes", exact=True)
                ).to_be_visible(timeout=30000)
                shot("restored")
        else:
            run_id = Path(".devmind/demo.id").read_text()
            project_id = Path(".devmind/demo-project.id").read_text()
            visit("/models")
            expect(page.get_by_text("devops_v1", exact=True)).to_be_visible()
            shot("registry")
            page.wait_for_timeout(4500)
            visit("/projects/connect")
            shot("connect")
            page.wait_for_timeout(2500)
            visit("/verification?project=" + project_id + "&run=" + run_id)
            expect(
                page.get_by_text("Deployment preview · pass · No external changes", exact=True)
            ).to_be_visible()
            shot("workflow")
            page.wait_for_timeout(4000)
            for title in ("analysis", "review", "tests", "fixes", "devops"):
                view = page.locator("summary").filter(has_text=title).first
                view.click()
                page.wait_for_timeout(400)
                view.evaluate("e=>e.scrollIntoView({block:'start'})")
                shot(title)
                page.wait_for_timeout(3500)
                view.click()
            page.get_by_text("Inference trace").evaluate("e=>e.scrollIntoView({block:'start'})")
            shot("trace")
            page.wait_for_timeout(3000)
            visit("/llmops")
            expect(page.get_by_text("LLMOps", exact=True).last).to_be_visible()
            shot("monitoring")
            page.wait_for_timeout(4000)
            visit("/evaluation")
            for name, label in [
                ("Model comparison", "models"),
                ("Test adapters", "adapters"),
                ("Label calibration", "training"),
                ("Inference settings", "inference"),
            ]:
                button(name).click()
                shot(label)
                page.wait_for_timeout(3800)
        mark("end")
        video = page.video
        context.close()
        if video:
            video.save_as(folder / (args.action + ".webm"))
            video.delete()
        browser.close()
        (folder / (args.action + ".json")).write_text(
            json.dumps(dict(markers=markers, errors=errors), indent=2)
        )
        assert not errors, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("check", "launch", "tour"))
    parser.add_argument("--ui", default="http://127.0.0.1:5179")
    run(parser.parse_args())
