"""Exercise a real local selection and one independent live adapter in Chromium."""

from pathlib import Path
import secrets
from playwright.sync_api import sync_playwright, expect

ui = "http://127.0.0.1:5179"
api = "http://127.0.0.1:8009"
folder = Path(".devmind/browser-source").resolve()
(folder / "tests").mkdir(exist_ok=True, parents=True)
(folder / "node_modules").mkdir(exist_ok=True)
(folder / "rates.py").write_text("def postage(total):\n    return 0 if total > 50 else 5\n")
(folder / "tests/test_rates.py").write_text(
    "from rates import postage\n\ndef test_free():\n    assert postage(50)==0\n"
)
(folder / "node_modules/dep.js").write_text("// excluded")
(folder / ".env").write_text("EXCLUDED=unused")
with sync_playwright() as pw:
    credentials = {
        "email": "tasks" + secrets.token_hex(5) + "@example.org",
        "password": secrets.token_hex(20),
    }
    assert pw.request.new_context().post(api + "/auth/register", data=credentials).ok
    browser = pw.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 940})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def btn(name):
        return page.get_by_role("button", name=name, exact=True)

    try:
        page.goto(ui + "/login")
        page.get_by_placeholder("Email address").fill(credentials["email"])
        page.locator("input[type=password]").fill(credentials["password"])
        btn("Sign In").click()
        page.wait_for_url("**/dashboard")
        page.goto(ui + "/projects/connect")
        with page.expect_file_chooser() as picker:
            btn("Browse folders").click()
        picker.value.set_files(str(folder))
        expect(page.get_by_text("2 eligible", exact=False)).to_be_visible()
        page.screenshot(path=".devmind/choose.png")
        with page.expect_response(
            lambda r: r.request.method == "POST" and r.url.endswith("/projects")
        ) as result:
            btn("Import project").click()
        project = result.value.json()
        assert project["local_paths"] == ["rates.py", "tests/test_rates.py"]
        page.wait_for_url("**/projects/" + project["id"])
        cards = page.locator("button[aria-pressed]")
        expect(cards).to_have_count(10)
        expect(btn("Run task")).to_be_enabled()
        page.screenshot(path=".devmind/tasks.png")
        print("Login, selection, exclusions, import and ten tasks OK", flush=True)
        for i in range(10):
            cards.nth(i).click()
            expect(cards.nth(i)).to_have_attribute("aria-pressed", "true")
        page.locator("#task-inputs select").select_option("diagnose")
        page.locator("#task-inputs textarea").fill(
            "Workflow: tests\nFailed job: pytest\nLog excerpt:\nFAILED tests/test_rates.py::test_free - assert 5 == 0"
        )
        with page.expect_response(
            lambda r: r.request.method == "POST" and r.url.endswith("/runs")
        ) as started:
            btn("Run task").click()
        rid = started.value.json()["id"]
        expect(page.get_by_text("Test Failure", exact=True)).to_be_visible(timeout=180000)
        assert "failure_types" not in page.locator("main").inner_text()
        assert "Run workflow" not in page.locator("main").inner_text()
        page.screenshot(path=".devmind/result.png")
        page.get_by_role("link", name="Choose one of 10 adapter tasks").click()
        page.locator('a[href*="' + rid + '"]').first.click()
        page.reload()
        expect(page.get_by_text("Test Failure", exact=True)).to_be_visible()
        page.set_viewport_size({"width": 390, "height": 844})
        page.screenshot(path=".devmind/mobile-task.png", full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        assert not errors, errors
        print("Live result, history, reload and mobile width OK", rid, flush=True)
    finally:
        page.screenshot(path=".devmind/ui.png")
        print(errors, flush=True)
        browser.close()
