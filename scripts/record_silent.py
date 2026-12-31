"""Record the visible path through the local application using a disposable demo account."""

import json
from pathlib import Path
import secrets
import sys
import time
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright

root = Path(".devmind/silent")
root.mkdir(parents=True, exist_ok=True)
ui = "http://127.0.0.1:5179"
api = "http://127.0.0.1:8009"
state = root / "demo-account.json"
part = sys.argv[1]
assert part in ("launch", "inspect", "monitor")
record = {"events": {}, "errors": []}
viewport = {"width": 1344, "height": 672}

pointer = """
() => {
  const cursor = document.createElement('div');
  cursor.style.cssText = 'position:fixed;pointer-events:none;z-index:2147483647;width:26px;height:26px;border-radius:50%;background:#08c8df32;border:2px solid #086fe5;box-shadow:0 0 0 1px #fff;left:-50px;top:-50px';
  const dot = document.createElement('div');
  dot.style.cssText='width:6px;height:6px;border-radius:50%;background:#083c82;margin:8px';
  cursor.append(dot);
  document.body.append(cursor);
  document.addEventListener('mousemove', e => {cursor.style.left=(e.clientX-13)+'px';cursor.style.top=(e.clientY-13)+'px';}, true);
  document.addEventListener('pointerdown', () => cursor.animate([{transform:'scale(.7)',background:'#04bddf88'},{transform:'scale(1.6)'},{transform:'scale(1)'}], {duration:430}),true);
}
"""


def mark(key, shot=True):
    record["events"][key] = round(time.perf_counter() - start, 3)
    print(key, record["events"][key], flush=True)
    if shot:
        page.screenshot(path=root / (part + "-" + key + ".png"))
    (root / (part + ".json")).write_text(json.dumps(record, indent=2))


def move(x, y, steps=18):
    page.mouse.move(x, y, steps=steps)


def hover(node):
    node.scroll_into_view_if_needed()
    page.wait_for_timeout(230)
    box = node.bounding_box()
    assert box
    move(box["x"] + min(box["width"] * 0.52, 135), box["y"] + box["height"] * 0.5)
    page.wait_for_timeout(420)


def click(node):
    hover(node)
    page.mouse.down()
    page.wait_for_timeout(115)
    page.mouse.up()
    page.wait_for_timeout(630)


def btn(name):
    return page.get_by_role("button", name=name, exact=True).first


def nav(path):
    click(page.locator('aside a[href="/' + path + '"]').first)
    page.wait_for_url("**/" + path + "*")
    page.wait_for_timeout(1100)


def login():
    page.goto(ui + "/login")
    field = page.get_by_placeholder("Email address")
    expect(field).to_be_visible()
    page.evaluate(pointer)
    if part == "launch":
        mark("login")
        page.wait_for_timeout(1200)
        click(field)
        field.press_sequentially(account["email"], delay=85)
        click(page.locator("input[type=password]"))
        page.locator("input[type=password]").press_sequentially(account["password"], delay=50)
        mark("filled")
        click(btn("Sign In"))
    else:
        field.fill(account["email"])
        page.locator("input[type=password]").fill(account["password"])
        btn("Sign In").click()
    page.wait_for_url("**/dashboard")
    page.wait_for_timeout(1100)


def launch():
    mark("dashboard")
    page.wait_for_timeout(2400)
    click(btn("Connect Repository"))
    expect(page.get_by_placeholder("Local sample")).to_be_visible()
    mark("project")
    page.wait_for_timeout(1700)
    field = page.get_by_placeholder("Local sample")
    click(field)
    field.press_sequentially("Livraison Express", delay=98)
    page.wait_for_timeout(1000)
    mark("named")
    with page.expect_response(
        lambda r: r.request.method == "POST" and urlparse(r.url).path == "/projects"
    ) as created:
        click(btn("Create local project"))
    project = created.value.json()
    assert project["name"] == "Livraison Express" and not project["repo_url"]
    page.wait_for_url("**/projects/" + project["id"])
    page.wait_for_timeout(850)
    mark("created")
    page.wait_for_timeout(2400)
    nav("verification")
    selectors = page.locator("main select")
    expect(selectors.first).to_have_value(project["id"])
    mark("setup")
    hover(selectors.nth(1))
    page.wait_for_timeout(650)
    hover(selectors.nth(2))
    selectors.nth(2).select_option("t2_ft")
    page.wait_for_timeout(1200)
    mark("tuned")
    with page.expect_response(
        lambda r: r.request.method == "POST" and urlparse(r.url).path == "/runs"
    ) as posted:
        click(btn("Run workflow"))
    run = posted.value.json()
    assert run["project_id"] == project["id"]
    rid = run["id"]
    print("run", rid, flush=True)
    (root / "run.id").write_text(rid)
    (root / "project.id").write_text(project["id"])
    page.wait_for_timeout(1200)
    move(1180, 475)
    mark("running")
    last = ""
    stop = time.monotonic() + 1200
    while not btn("Approve preview").is_visible():
        assert time.monotonic() < stop
        text = page.locator("main").inner_text()
        for title in ["Analysis", "Review", "Tests", "Debug", "Quality", "Documentation", "DevOps"]:
            if "✓ " + title in text and title not in last:
                last += title
                mark(title)
        if "Run failed" in text:
            raise RuntimeError("Run failed")
        page.wait_for_timeout(900)
    page.wait_for_timeout(750)
    mark("decision")
    page.locator("main").evaluate("e=>e.scrollTo({top:320,behavior:'smooth'})")
    page.wait_for_timeout(1100)
    mark("coverage")
    page.wait_for_timeout(4500)
    hover(btn("Reject"))
    page.wait_for_timeout(900)
    mark("approve")
    click(btn("Approve preview"))
    expect(
        page.get_by_text("Deployment preview · pass · No external changes", exact=True)
    ).to_be_visible(timeout=120000)
    move(1180, 450)
    mark("preview")
    page.wait_for_timeout(4200)


def inspect():
    nav("verification")
    expect(
        page.get_by_text("Deployment preview · pass · No external changes", exact=True)
    ).to_be_visible(timeout=30000)
    expect(page.get_by_label("Run history")).to_have_value((root / "run.id").read_text())
    mark("summary")
    page.wait_for_timeout(2000)
    for key in (
        "analysis",
        "review",
        "tests",
        "fixes",
        "quality_gate",
        "documentation",
        "devops",
        "audit_summary",
    ):
        summary = page.locator("summary").filter(has_text=key.replace("_", " ")).first
        summary.evaluate("e=>e.scrollIntoView({block:'center',behavior:'smooth'})")
        page.wait_for_timeout(900)
        click(summary)
        summary.evaluate("e=>e.scrollIntoView({block:'start',behavior:'smooth'})")
        page.wait_for_timeout(850)
        move(1230, 470)
        mark(key)
        page.wait_for_timeout(3600)
        pre = summary.locator("..").locator("pre").first
        if pre.count() and pre.evaluate("e=>e.scrollHeight>e.clientHeight+12"):
            pre.evaluate("e=>e.scrollTo({top:Math.min(305,e.scrollHeight),behavior:'smooth'})")
            page.wait_for_timeout(850)
            mark(key + "_more")
            page.wait_for_timeout(2600)
        click(summary)
    page.get_by_text("Inference trace", exact=True).evaluate(
        "e=>e.scrollIntoView({block:'start',behavior:'smooth'})"
    )
    page.wait_for_timeout(1000)
    mark("trace")
    page.wait_for_timeout(4800)
    page.locator("main").evaluate("e=>e.scrollTo({top:200,behavior:'smooth'})")
    page.wait_for_timeout(1000)
    mark("export")
    with page.expect_download() as dl:
        click(btn("Export Markdown ↓"))
    dl.value.save_as(root / "rapport.md")
    assert (root / "run.id").read_text() in (root / "rapport.md").read_text(encoding="utf8")
    mark("saved")
    page.wait_for_timeout(2400)


def monitor():
    nav("llmops")
    mark("monitor")
    page.wait_for_timeout(3300)
    page.locator("main").evaluate("e=>e.scrollBy({top:380,behavior:'smooth'})")
    page.wait_for_timeout(1000)
    mark("metrics")
    page.wait_for_timeout(3500)
    nav("evaluation")
    for name, key in [
        ("Model comparison", "models"),
        ("Test adapters", "tuning"),
        ("Label calibration", "training"),
        ("Inference settings", "quant"),
    ]:
        click(btn(name))
        page.wait_for_timeout(600)
        mark(key)
        page.wait_for_timeout(3000)
    nav("verification")
    mark("finish")
    page.wait_for_timeout(3300)


with sync_playwright() as pw:
    if not state.exists():
        account = {
            "email": "demo.lsi" + secrets.token_hex(2) + "@example.org",
            "password": secrets.token_hex(10),
        }
        result = pw.request.new_context().post(api + "/auth/register", data=account)
        assert result.ok, result.status
        state.write_text(json.dumps(account))
    account = json.loads(state.read_text())
    browser = pw.chromium.launch(headless=True)
    context = browser.new_context(
        viewport=viewport,
        record_video_dir=str(root),
        record_video_size=viewport,
        accept_downloads=True,
    )
    page = context.new_page()
    start = time.perf_counter()
    page.on("pageerror", lambda err: record["errors"].append(str(err)[:120]))
    page.on(
        "console", lambda m: record["errors"].append(m.text[:130]) if m.type == "error" else None
    )
    try:
        login()
        {"launch": launch, "inspect": inspect, "monitor": monitor}[part]()
        mark("end", False)
        assert not record["errors"], record["errors"]
    finally:
        video = page.video
        context.close()
        video.save_as(root / (part + ".webm"))
        video.delete()
        browser.close()
