"""Optional, offline browser checks for the public site. Uses only synthetic records."""

import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from personal_agent.tools import find_slot


SITE = Path(__file__).resolve().parents[1] / "site"
ORIGIN = "https://example.test/personalized-agent/"


def serve(route):
    """Serve only the site snapshot in the browser, without starting a server."""
    url = route.request.url.partition("#")[0]
    if not url.startswith(ORIGIN):
        route.abort()
        return
    path = SITE / (url[len(ORIGIN):] or "index.html")
    if path.resolve().parent == SITE and path.is_file():
        route.fulfill(path=path)
    else:
        route.fulfill(status=404, body="Missing asset")


def exercise(page):
    def check_schedule():
        trace = page.locator("#evidence").text_content()
        request, result = trace.split("\n→ ")
        args = json.loads(request.removeprefix("find_slot(").removesuffix(")"))
        assert json.loads(result) == find_slot(**args)

    page.goto(ORIGIN)
    expect(page.locator("#result")).to_have_text("10:00–10:45")
    check_schedule()
    page.get_by_label("09:45–10:30").check()
    expect(page.locator("#result")).to_have_text("10:30–11:15")
    check_schedule()
    page.get_by_label("11:00–12:00").check()
    expect(page.locator("#result")).to_have_text("No opening")
    check_schedule()
    page.locator("#reset").click()
    expect(page.locator("#result")).to_have_text("10:00–10:45")

    page.locator('[data-demo="memory"]').click()
    expect(page.locator("#save")).to_be_disabled()
    page.locator("#access").check()
    page.locator("#save").click()
    expect(page.locator("#visual")).to_contain_text("M1.v1")
    page.locator("#preference").select_option(index=1)
    expect(page.locator("#result")).to_have_text("Three short bullets")
    page.locator("#save").click()
    expect(page.locator("#visual")).to_contain_text("M1.v2")
    page.locator("#access").uncheck()
    expect(page.locator("#result")).to_have_text("Memory is off")
    expect(page.locator("#evidence")).not_to_contain_text("One paragraph")
    page.locator("#access").check()
    page.locator("#forget").click()
    expect(page.locator("#result")).to_have_text("No saved preference")

    page.locator('[data-demo="planning"]').click()
    steps = page.locator("#steps input")
    steps.nth(1).check()
    expect(page.locator("#result")).to_have_text("Review the latest results")
    steps.first.check()
    expect(page.locator("#result")).to_have_text("Draft three progress bullets")
    page.locator("#related").click()
    expect(page.locator("#topic")).to_contain_text("Lab 07")
    page.locator("#choices button").first.click()
    expect(page.locator("#progress")).to_have_text("1 of 21 answered")
    page.locator("#filter").fill("LoRA")
    page.locator("#catalog button").first.click()
    expect(page.locator("#topic")).to_contain_text("Lab 13")
    page.reload()
    expect(page.locator("#progress")).to_have_text("0 of 21 answered")
    expect(page.locator("#topic")).to_contain_text("Lab 13")
    page.locator("#open-local").click()
    expect(page.locator("#command")).to_contain_text("python3 -m personal_agent --temporary")
    page.keyboard.press("Escape")
    expect(page.locator("#local")).not_to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for width in (390, 1366):
                page = browser.new_page(viewport={"width": width, "height": 850}, reduced_motion="reduce")
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.route("**/*", serve)
                exercise(page)
                assert not errors, errors
                page.close()
        finally:
            browser.close()


if __name__ == "__main__":
    main()
