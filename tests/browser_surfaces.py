"""Check the self-contained STOLAR surface viewer at two widths with networking blocked."""

import argparse
import csv
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def run(browser, file, width, direct):
    errors, external = [], []
    tab = browser.new_page(viewport={"width": width, "height": 888}, has_touch=width < 500, locale="en-GB")
    tab.on("pageerror", lambda error: errors.append(str(error)))
    url = file.resolve().as_uri() if direct else "http://127.0.0.1/stolar.html"

    def offline(route):
        if route.request.url == url:
            if direct:
                return route.continue_()
            return route.fulfill(path=file, content_type="text/html; charset=utf-8")
        external.append(route.request.url)
        route.abort()

    tab.route("**/*", offline)
    el = lambda name: tab.locator("#" + name)
    try:
        tab.goto(url, timeout=90000)
        tab.wait_for_function("document.querySelector('#readout').textContent.length>0")
        tab.evaluate("document.fonts.ready")
        assert tab.evaluate("document.body.scrollWidth") <= width
        expect(el("pairs")).to_have_text("600")
        expect(el("median")).to_contain_text("2.1")
        first = el("object").inner_text()
        el("map").press("ArrowRight")
        expect(el("readout")).to_contain_text("50 / 49")
        el("front").click()
        expect(el("front")).to_have_attribute("aria-pressed", "true")
        el("next").click()
        expect(el("object")).not_to_have_text(first)
        el("prev").click()
        expect(el("object")).to_have_text(first)
        el("how").click()
        expect(el("method")).to_be_visible()
        tab.keyboard.press("Escape")
        el("edition").select_option("v2")
        expect(el("pairs")).to_have_text("596")
        el("edition").select_option("review")
        el("order").select_option("largest")
        expect(el("object")).to_have_text("RM-20041973")
        for option, count in (("sparse", 17), ("review", 83), ("part", 134), ("reference", 3)):
            el("scope").select_option(option)
            expect(el("count")).to_have_text(str(count))
        expect(el("reference")).to_be_visible()
        expect(el("overlap").locator("span")).to_have_count(3)
        tab.wait_for_function("document.getElementById('overlay').naturalWidth > 0")
        assert tab.evaluate("document.body.scrollWidth") <= width
        el("source").select_option("FI")
        expect(el("empty")).to_be_visible()
        expect(el("download")).to_be_disabled()
        el("scope").select_option("new")
        expect(el("count")).to_have_text("6")
        expect(el("pairs")).to_have_text("4")
        with tab.expect_download() as selection:
            el("download").click()
        with selection.value.path().open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
            assert len(rows) == 6 and all(r["id"].startswith("FI-vantaa.") for r in rows)
        el("find").fill("979-1")
        expect(el("object")).to_have_text("FI-vantaa.esine-979-1")
        expect(el("map")).to_have_attribute("tabindex", "-1")
        el("clear").click()
        el("nn").click()
        expect(el("how")).to_have_text("Metode")
        el("en").click()
        expect(el("how")).to_have_text("Method")
        expect(el("pairs")).to_have_text("600")
        assert not errors, errors
        assert not external, external
        print(width, "px passed offline with", first, flush=True)
    finally:
        tab.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--chromium")
    parser.add_argument("--firefox", action="store_true", help="Read the HTML directly via file://")
    args = parser.parse_args()
    expect.set_options(timeout=8000)
    with sync_playwright() as p:
        browser = (p.firefox.launch() if args.firefox else
                   p.chromium.launch(executable_path=args.chromium, args=["--disable-dev-shm-usage"]))
        try:
            for width in (1440, 390):
                run(browser, args.file, width, args.firefox)
        finally:
            browser.close()
