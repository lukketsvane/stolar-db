"""Exercise offline review, export and re-import with Playwright and the real 2.3.0 HTML."""

import argparse
import csv
import io
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

NOTE = '=1+2, "two units"\nKøbenhavn · åäö <b>Δ</b>'
STATES = ["Checked", "Follow up"]


def local_html(file):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/review":
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(file.stat().st_size))
            self.end_headers()
            self.wfile.write(file.read_bytes())

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/review"


def run(browser, url, width):
    mobile = width < 800
    page = browser.new_page(viewport=dict(width=width, height=890), locale="en-GB", has_touch=mobile)
    errors, external = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)
    page.on("request", lambda req: external.append(req.url[:150]) if req.url != url else None)
    page.set_default_timeout(7000)

    def el(name):
        return page.locator("#" + name)

    def open_page():
        page.context.set_offline(False)
        page.goto(url, timeout=30000)
        page.context.set_offline(True)
        expect(el("identity")).to_have_text("AIC-7716")
        expect(el("position")).to_have_text("1 / 13")
        expect(el("evidence")).to_contain_text("49.848 cm")
        expect(el("evidence")).to_contain_text("19 5/8 in")
        assert el("art").locator("img").evaluate("img=>img.decode().then(()=>img.naturalWidth)") == 672
        page.evaluate("document.fonts.ready")
        assert page.evaluate("""['body','header','#master','#detail','#navigation','#form'].every(
            s=>document.querySelector(s).scrollWidth<=document.querySelector(s).clientWidth+1)""")

    def queue(name, query=""):
        if mobile:
            el("queue-menu").select_option(name)
        else:
            page.locator(f'#tabs [data-name="{name}"]').click()
        if query:
            el("query").fill(query)
        if mobile:
            page.locator("#list button.item").first.click()

    def export_csv(expected, option="results"):
        el("export").click()
        expect(el("options")).to_be_visible()
        page.locator(f'#choices input[value="{option}"]').check()
        with page.expect_download(timeout=18000) as down:
            el("save").click()
        data = down.value.path().read_bytes()
        assert data[:3] == b"\xef\xbb\xbf"
        items = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline="")))
        assert len(items) == expected and len({r["review_key"] for r in items}) == expected
        return data, items

    def load_csv(data):
        el("file").set_input_files(dict(name="review.csv", mimeType="text/csv", buffer=data))

    open_page()
    expect(el("title")).to_have_text("Side Chair")
    page.get_by_text("Why this record is flagged", exact=True).click()
    expect(el("more")).to_contain_text("0.37 cm rounding allowance")
    assert el("museum").locator("a").get_attribute("href") == "https://www.artic.edu/artworks/7716"
    assert el("more").inner_text().count("Makers and credits") == 1
    page.get_by_text("Makers and credits", exact=True).click()
    expect(el("more")).to_contain_text("Sailko")
    el("rights").click()
    expect(el("terms")).to_be_visible()
    el("terms").locator("button").click()
    expect(el("terms")).not_to_be_visible()
    el("note").fill(NOTE)
    el("state").select_option(STATES[0])
    el("next").click()
    expect(el("identity")).to_have_text("CH-1938-58-1092")
    el("previous").click()
    expect(el("note")).to_have_value(NOTE)
    if not mobile:
        el("filter").select_option(STATES[0])
        expect(el("position")).to_have_text("1 / 1")
        el("filter").select_option("")
        el("query").fill("No_Real_Result_X")
        expect(el("title")).to_have_text("No records found")
        page.get_by_text("Clear search and filters", exact=True).click()
        page.keyboard.press("ArrowRight")
        expect(el("identity")).to_have_text("CH-1938-58-1092")
        el("query").fill("O181599")
        expect(el("evidence").locator("table")).to_have_count(3)
        el("query").fill("NMAAHC-2010.19.2")
        expect(el("art")).not_to_be_visible()
        expect(el("evidence")).to_contain_text("Axis inferred")
        el("query").fill("")
    data, items = export_csv(13)
    assert items[0]["id"] == "AIC-7716" and items[0]["note"] == "'" + NOTE and items[0]["state"] == STATES[0]
    assert sum(a["status"] != "consistent" for r in items for a in json.loads(r["checks"])) == 18
    assert all(r["flag_explanation"] for r in items)
    queue("titles")
    expect(el("position")).to_have_text("1 / 48")
    expect(el("evidence")).to_contain_text("Classification updated")
    queue("swedish", "10009_SKO")
    expect(el("evidence")).to_contain_text("Withheld")
    expect(el("evidence")).to_contain_text("Group without individual measurements")
    el("state").select_option(STATES[1])
    queue("shared", "1986.425")
    expect(el("position")).to_have_text("1 / 2")
    first = el("identity").text_content()
    el("evidence").locator("button").click()
    assert {first, el("identity").text_content()} == {"AIC-109695", "MET-484643"}
    queue("all", "Giles Grendey")
    expect(el("position")).to_have_text("1 / 4")
    if mobile:
        el("show-list").click()
        el("query").fill("")
        page.locator("#list button.item").first.click()
    else:
        el("query").fill("")
    expect(el("position")).to_have_text("1 / 7,170")
    el("previous").click()
    expect(el("position")).to_have_text("7,170 / 7,170")
    expect(el("identity")).to_have_text("WM-905")
    if not mobile:
        expect(page.locator(".item[aria-current=true]")).to_be_in_viewport()
        full, entire = export_csv(7170)
        assert sum(bool(r["id"]) for r in entire) == 7170
        assert sum(r["has_3d"] == "true" for r in entire) == 4251
        assert sum(bool(r["seat_height_cm"]) for r in entire) == 756
    changes, edited = export_csv(2, "changes")
    assert [e["state"] for e in edited] == STATES
    assert not edited[1]["id"] and edited[1]["review_key"].startswith("candidate/")
    open_page()
    load_csv(changes.replace(b"AIC-7716", b"AIC-9999", 1))
    expect(el("notification")).to_contain_text("Import cancelled")
    expect(el("note")).to_have_value("")
    load_csv(changes)
    expect(el("notification")).to_contain_text("Restored 2 reviews")
    expect(el("note")).to_have_value(NOTE)
    expect(el("state")).to_have_value(STATES[0])
    queue("swedish", "10009_SKO")
    expect(el("state")).to_have_value(STATES[1])
    if not mobile:
        load_csv(full)
        expect(el("notification")).to_contain_text("Restored 1 review")
        queue("swedish")
        _, candidates = export_csv(242)
        assert sum(bool(r["id"]) for r in candidates) == 124
        assert all(r["id"] or (not r["height_cm"] and not r["width_cm"] and not r["depth_cm"]) for r in candidates)
    assert not errors, errors
    assert not external, external[:5]
    print(f"Passed catalogue review offline at {width}px", flush=True)
    page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--chromium")
    parser.add_argument("--firefox", action="store_true", help="Open a local file with Firefox")
    args = parser.parse_args()
    server, url = (None, args.file.resolve().as_uri()) if args.firefox else local_html(args.file)
    try:
        with sync_playwright() as p:
            browser = (p.firefox.launch() if args.firefox else
                       p.chromium.launch(executable_path=args.chromium, args=["--disable-dev-shm-usage"]))
            try:
                for w in (1536, 390):
                    run(browser, url, w)
            finally:
                browser.close()
    finally:
        if server:
            server.shutdown()
            server.server_close()
