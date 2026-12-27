"""Exercise the one-file download with all network traffic intercepted."""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

from katalog.common import DATA, read_rows
from katalog.guide import RAW
from katalog.portable import EDGE
from katalog.projections import path as mask_path


def run(browser, path, web, rows, screenshots, *, mobile, direct=False):
    name = "mobile" if mobile else "desktop"
    page = browser.new_page(viewport={"width": 390 if mobile else 1440, "height": 844 if mobile else 960},
                            has_touch=mobile, reduced_motion="reduce", color_scheme="dark" if mobile else "light")
    page.set_default_timeout(60000)
    errors, requested, unexpected = [], [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    offline = True
    local_url = path.resolve().as_uri() if direct else "http://127.0.0.1/stolar.html"
    files = {RAW + "web/" + r["museum"] + "/" + k + ".glb": web / "web" / r["museum"] / (k + ".glb")
             for k, r in rows.items()}

    def serve(route):
        url = route.request.url
        if url == local_url:
            return route.fulfill(path=str(path), content_type="text/html;charset=utf-8")
        if url not in files:
            unexpected.append(url)
            return route.abort()
        requested.append(url)
        if offline:
            return route.abort("internetdisconnected")
        route.fulfill(path=str(files[url]), content_type="model/gltf-binary",
                      headers={"Access-Control-Allow-Origin": "*"})

    page.route("https://**/*", serve)
    page.route("http://**/*", serve)
    element = page.locator
    cards = element("#items article")
    prompt = element(".compact-3d .action")

    def capture(suffix):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if element("#panel").is_visible():
            assert element("#content").evaluate("n=>n.scrollWidth <= n.clientWidth+1")
        if screenshots:
            screenshots.mkdir(exist_ok=True, parents=True)
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(screenshots / (name + "-" + suffix + ".png")))

    def export(button, filename):
        with page.expect_download() as download:
            button.click()
        item = download.value
        assert item.suggested_filename == filename
        return item.path().read_bytes()

    try:
        page.goto(local_url + "#lang=en", wait_until="domcontentloaded")
        expect(cards).to_have_count(48)
        page.evaluate("Promise.all(Array.from(document.images).slice(0,9).map(i=>i.decode()))")
        assert cards.first.locator("img").evaluate("n=>n.naturalWidth") == EDGE
        keys = element("article > a").evaluate_all("nodes=>nodes.slice(0,4).map(n=>n.dataset.id)")
        capture("initial")
        element("#query").fill(keys[0])
        expect(cards).to_have_count(1)
        cards.first.locator("a").first.click()
        expect(prompt).to_be_visible()
        record = rows[keys[0]]
        capture("portable")
        details = element("#panel details").filter(has=element(".mask-strip"))
        details.locator("summary").click()
        page.wait_for_function("document.querySelector('.mask-strip').naturalWidth===960")
        assert export(details.get_by_role("link"), keys[0] + ".png") == (web / mask_path(record)).read_bytes()
        metadata = export(element("#panel").get_by_role("button", name="JSON", exact=True), keys[0] + ".json")
        assert json.loads(metadata) == record
        element("#close-panel").click()
        element("#home").click()
        for i in range(4):
            cards.nth(i).locator(".add-compare").click()
        element("#compare-open").click()
        expect(prompt).to_be_visible()
        modes = element(".compare-modes button")
        modes.last.click()
        expect(element(".overlay-choice")).to_have_count(4)
        element(".overlay-picks button").last.click()
        expect(element(".overlay-base")).to_have_attribute("y1", "160")
        capture("portable-overlay")
        assert not requested and not unexpected and not errors, (requested, unexpected, errors)
        print(name, "search, record, exports and comparison made no external requests", flush=True)
        modes.first.click()
        prompt.click()
        expect(element("#notice")).to_contain_text("Check your connection")
        expect(prompt).to_be_enabled()
        expected = {RAW + "web/" + rows[k]["museum"] + "/" + k + ".glb" for k in keys}
        assert set(requested) == expected
        offline = False
        prompt.click()
        expect(element(".surface canvas")).to_be_visible()
        expect(element(".scene-tools button").first).to_be_enabled()
        expect(element("#notice")).to_be_hidden()
        expect(prompt).to_have_count(0)
        assert set(requested) == expected
        capture("portable-models")
        element("#close-panel").click()
        cards.first.locator("a").first.click()
        expect(element(".surface canvas")).to_be_visible()
        expect(element(".scene-tools button").first).to_be_enabled()
        model = export(element("#panel").get_by_role("button", name="Web model"), keys[0] + "-web.glb")
        url = RAW + "web/" + record["museum"] + "/" + keys[0] + ".glb"
        assert hashlib.sha256(model).digest() == hashlib.sha256(files[url].read_bytes()).digest()
        element("#close-panel").click()
        element("#query").fill(keys[0])
        expect(cards).to_have_count(1)
        element("#downloads").click()
        packed = export(element("#panel").get_by_role("button", name="3D models ZIP"), "stolar.zip")
        with ZipFile(BytesIO(packed)) as archive:
            assert archive.testzip() is None
            assert json.loads(archive.read("stolar.jsonl")) == record
            assert archive.read(url.removeprefix(RAW)) == model
        assert requested.count(url) == 2
        assert not unexpected and not errors, (unexpected, errors)
        print(name, "retry, 3D comparison, model cache and downloads passed", flush=True)
    finally:
        page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--web", type=Path, default=DATA)
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--chromium")
    parser.add_argument("--file", dest="direct", action="store_true", help="Use file URLs if allowed by the browser")
    args = parser.parse_args()
    expect.set_options(timeout=45000)
    records = {row["id"]: row for row in read_rows(args.web / "catalogue.jsonl")}
    with sync_playwright() as p:
        chromium = p.chromium.launch(executable_path=args.chromium, timeout=120000,
                                     args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                                           "--disable-background-networking", "--disable-dev-shm-usage"])
        try:
            for small in (False, True):
                run(chromium, args.file, args.web, records, args.screenshots, mobile=small, direct=args.direct)
        finally:
            chromium.close()
