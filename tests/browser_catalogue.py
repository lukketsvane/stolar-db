"""Exercise the static gallery and its extracted offline edition with Playwright.

Run from the repository root with Python 3.12 and Playwright Chromium installed.
Use --offline PATH/TO/index.html to check the standalone ZIP on loopback.
--file uses file:// directly where the browser permits it.
"""
import argparse
import contextlib
import csv
import functools
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import re
import threading
from urllib.parse import urlsplit
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Server(ThreadingHTTPServer):
    request_queue_size = 48


class LocalFiles(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def copyfile(self, *args):
        # A search can replace the results before a lazy preview finishes.
        with contextlib.suppress(BrokenPipeError, ConnectionResetError):
            super().copyfile(*args)


@contextlib.contextmanager
def address(root, offline, file=False):
    if offline and file:
        yield offline.resolve().as_uri()
        return
    path = "nett/index.html"
    if offline:
        path = offline.name
        root = offline.parent
    with Server(("127.0.0.1", 0), functools.partial(LocalFiles, directory=root)) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/{path}"
        finally:
            server.shutdown()
            worker.join()


def execute(browser, url, screenshots, available, photo_record, repaired_record, edition_record, feet_record, mobile=False):
    name = "mobile" if mobile else "desktop"
    page = browser.new_page(viewport={"width": 390 if mobile else 1440, "height": 844 if mobile else 960},
                            reduced_motion="reduce", color_scheme="light", has_touch=mobile)
    page.set_default_timeout(90000)
    errors, unexpected = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def restrict(request):
        parts = urlsplit(request.url)
        if parts.scheme in ("http", "https") and (parts.netloc != urlsplit(url).netloc):
            unexpected.append(request.url)
    page.on("request", restrict)
    element = page.locator
    cards = element("#items article")
    panel = element("#panel")

    def capture(suffix):
        if screenshots:
            screenshots.mkdir(exist_ok=True, parents=True)
            page.evaluate("document.fonts.ready")
            page.evaluate("new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))")
            page.screenshot(path=str(screenshots / (name + "-" + suffix + ".png")))

    def fit():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, page.url)
        if panel.is_visible():
            assert panel.evaluate("n=>n.scrollWidth <= n.clientWidth+1"), (name, page.url)
            assert element("#content").evaluate("n=>n.scrollWidth <= n.clientWidth+1"), (name, page.url)

    def export(button, filename):
        with page.expect_download() as download:
            button.click()
        value = download.value
        assert value.suggested_filename == filename
        return value.path().read_bytes()

    def three():
        expect(element(".surface canvas")).to_have_count(1)
        expect(element(".scene-tools button").first).to_be_enabled()
        expect(element(".stage-label.error")).to_have_count(0)
        expect(element(".fallback")).to_be_hidden()
        assert element(".surface canvas").evaluate("n=>n.width>1 && n.height>1")
        fit()

    try:
        page.goto(url + "#lang=nn", wait_until="domcontentloaded")
        expect(cards).to_have_count(48)
        page.evaluate("Promise.all(Array.from(document.images).slice(0,9).map(i=>i.decode()))")
        keys = element("article > a").evaluate_all("nodes=>nodes.map(n => n.dataset.id)")
        assert len(set(keys)) == 48
        if len(available) >= 3000:
            assert {available[k][0] for k in keys} == {m for m, _ in available.values()}
            assert len({available[k][1] for k in keys}) == 48
        capture("initial")
        fit()
        element("#en").click()
        expect(element("html")).to_have_attribute("lang", "en")
        expect(element("h1")).to_have_text("Chair catalogue")
        element("#theme").click()
        expect(element("html")).to_have_attribute("data-theme", "dark")
        element("#list").click()
        expect(element("#items")).to_have_class("items-list")
        fit()
        element("button[aria-label='Next page']").click()
        expect(element("[aria-current=page]")).to_have_text("2")
        assert keys[0] != element("article > a").first.get_attribute("data-id")
        page.go_back()
        expect(element("[aria-current=page]")).to_have_text("1")
        expect(element("article > a").first).to_have_attribute("data-id", keys[0])
        capture("list")
        print(name,"pagination passed", flush=True)
        element("#grid").click()
        if mobile:
            element("#open-filter").click()
            expect(element("#mobile-filters")).to_be_visible()
        element("input[name=type][value=armchair]").check()
        element("[data-group=dimensions] summary").click()
        element("input[name=widthMax]").fill("100")
        if mobile:
            capture("filters")
            element("#apply-filter").click()
            expect(element("#mobile-filters")).not_to_be_visible()
        expect(element("#chips button")).to_have_count(2)
        expect(page).to_have_url(re.compile(r"#(?=.*\btype=armchair\b)(?=.*\bwidthMax=100\b)"))
        print(name, "filters", page.url, flush=True)
        expect(cards.first).to_be_visible()
        element("#home").click()
        expect(element("#chips button")).to_have_count(0)
        if mobile:
            element("#open-filter").click()
        element("[data-group=more] summary").click()
        element("input[name=connected]").check()
        if mobile:
            element("#apply-filter").click()
        expect(page).to_have_url(re.compile(r"\bconnected=1\b"))
        expect(element("#chips")).to_contain_text("Single connected mesh")
        expect(cards.first).to_be_visible()
        element("#home").click()
        expect(element("#chips button")).to_have_count(0)
        if "MET-198808" in available:
            if mobile:
                element("#open-filter").click()
            group = element("[data-group=type]")
            target = group.locator('input[value="folding stool"]')
            if not target.is_visible():
                group.locator(".show-more").click()
            search = group.locator(".facet-search")
            if search.is_visible():
                # Secondary type, queried by its Norwegian label in English.
                search.fill("Klappkrakk")
                expect(target).to_be_visible()
                expect(group.locator('input[value="armchair"]')).to_be_hidden()
                capture("type-search")
            target.check()
            if mobile:
                element("#apply-filter").click()
            expect(element("#chips")).to_contain_text("Folding stool")
            expect(element('article > a[data-id="MET-198808"]')).to_have_count(1)
            element("#home").click()
            expect(element("#chips button")).to_have_count(0)
            print(name, "additional type search passed", flush=True)
        if "RM-200107102" in available:
            if mobile:
                element("#open-filter").click()
            acquisition = element("[data-group=acquired]")
            acquisition.locator("summary").click()
            acquisition.locator('input[value="gift"]').check()
            for axis, value in [("seatWidth", "47"), ("seatDepth", "39")]:
                element(f"input[name={axis}Min]").fill(value)
                element(f"input[name={axis}Max]").fill(value)
            if mobile:
                element("#apply-filter").click()
            expect(element("#chips")).to_contain_text("Gift")
            expect(element("#chips")).to_contain_text("Seat width")
            expect(element("#chips")).to_contain_text("Seat depth")
            expect(element('article > a[data-id="RM-200107102"]')).to_have_count(1)
            fit()
            element("#home").click()
            expect(element("#chips button")).to_have_count(0)
            print(name, "combined seat measurements passed", flush=True)
        if "NMK.2018.0423" in available:
            if mobile:
                element("#open-filter").click()
            for field, query, value in [("style", "skandinavisk design", "Scandinavian Design"),
                                        ("place", "stordal", "Stordal")]:
                group = element(f"[data-group={field}]")
                group.locator("summary").click()
                search = group.locator(".facet-search")
                if search.count():
                    search.fill("no-such-place-or-style-239")
                    expect(group.locator(".facet-empty")).to_be_visible()
                    search.fill(query)
                    expect(group.locator(".facet-empty")).to_be_hidden()
                elif not group.locator(f'input[value="{value}"]').is_visible():
                    group.locator(".show-more").click()
                group.locator(f'input[value="{value}"]').check()
            capture("place-filter")
            if mobile:
                element("#apply-filter").click()
            else:
                expect(element('article > a[data-id="NMK.2018.0423"]')).to_be_in_viewport()
            expect(element("#chips")).to_contain_text("Scandinavian Design")
            expect(element("#chips")).to_contain_text("Stordal")
            expect(element('article > a[data-id="NMK.2018.0423"]')).to_have_count(1)
            page.reload(wait_until="domcontentloaded")
            expect(element('article > a[data-id="NMK.2018.0423"]')).to_have_count(1)
            element("#home").click()
            expect(element("#chips button")).to_have_count(0)
            print(name, "style and place search passed", flush=True)
        element("#query").fill("ThisWillNeverMatchAChair24736")
        expect(element("#empty")).to_be_visible()
        expect(cards).to_have_count(0)
        element("#empty button").click()
        expect(cards).to_have_count(48)
        for index in range(2):
            cards.nth(index).locator(".add-save").click()
        element("#saved").click()
        expect(cards).to_have_count(2)
        print(name,"search and save passed", flush=True)
        page.reload(wait_until="domcontentloaded")
        expect(cards).to_have_count(2)
        expect(element("#save-count")).to_have_text("2")
        expect(element("h1")).to_have_text("Saved chairs")
        element("#downloads").click()
        expect(panel).to_be_visible()
        downloaded = export(panel.get_by_role("button", name="JSONL"), "stolar.jsonl")
        rows = [json.loads(line) for line in downloaded.splitlines()]
        assert [r["id"] for r in rows] == keys[:2]
        assert all(sum(round(s["share_pct"] * 100) for s in r["photo_palette"]) == 10000 for r in rows)
        with ZipFile(io.BytesIO(export(panel.get_by_role("button", name="3D models ZIP"), "stolar.zip"))) as archive:
            assert archive.testzip() is None
            assert archive.read("stolar.jsonl") == downloaded
            assert b"TERMS.md" in archive.read("README.md")
            assert b"TripoSR" in archive.read("TERMS.md")
            models = list(csv.DictReader(io.StringIO(archive.read("models.csv").decode("utf-8-sig"))))
            assert [m["id"] for m in models] == keys[:2]
            assert set(archive.namelist()) == {"models.csv", "stolar.jsonl", "README.md", "TERMS.md",
                                              *(m["web_path"] for m in models)}
            for r, m in zip(rows, models, strict=True):
                assert m["web_path"] == f"web/{r['museum']}/{r['id']}.glb"
                payload = archive.read(m["web_path"])
                assert payload[:4] == b"glTF" and len(payload) == int(m["web_bytes"])
                assert hashlib.sha256(payload).hexdigest() == m["web_sha256"]
                assert m["web_sha256"] != r["model_sha256"]
            print(name, "verified selection ZIP", len(models), flush=True)
        expect(panel.locator(".export-command")).to_contain_text("--selection stolar.jsonl")
        capture("downloads")
        fit()
        data = export(panel.get_by_role("button", name="CSV"), "stolar.csv")
        csv_rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
        assert [r["id"] for r in csv_rows] == keys[:2]
        assert csv_rows[0].keys() == rows[0].keys()
        fit()
        page.keyboard.press("Escape")
        expect(panel).to_be_hidden()
        element("#saved").click()
        expect(cards).to_have_count(48)
        element("#query").fill(keys[0])
        expect(cards).to_have_count(1)
        cards.first.locator("a").click()
        three()
        expect(element("#panel-heading")).to_have_text(rows[0]["title"])
        expect(page).to_have_url(re.compile(r"\bid=" + re.escape(keys[0]) + r"(?:&|$)"))
        canvas = element(".surface canvas")
        canvas.press("ArrowRight")
        canvas.press("+")
        canvas.press("Home")
        element(".scene-tools [data-icon=ruler]").click()
        expect(element(".dimension-overlay text")).to_have_count(3)
        capture("measurements")
        if "model_volume_m3" in rows[0]:
            element(".scene-tools [data-icon=ruler]").click()
            section = panel.locator("details").filter(has=element(".volume-chart"))
            section.locator("summary").click()
            expect(section.locator(".volume-chart li")).to_have_count(3)
            expect(section.locator(".volume-facts dd")).to_have_count(7)
            widths = section.locator(".volume-chart i").evaluate_all("bars=>bars.map(b=>parseFloat(b.style.width))")
            assert abs(widths[0] - 100) < .01
            for value, key in zip(widths[1:], ["hull_box_fraction", "solid_fraction"], strict=True):
                assert abs(value / 100 - rows[0][key]) < .00001
            toggle = section.locator(".volume-toggle")
            toggle.scroll_into_view_if_needed()
            capture("volumes")
            toggle.click()
            expect(toggle).to_have_attribute("aria-pressed", "true")
            expect(toggle).to_have_text("Hide outline and centre")
            ring = element(".dimension-overlay .shape-outline")
            expect(ring).to_be_visible()
            expect(element(".dimension-overlay .shape-box")).to_have_count(1)
            expect(element(".dimension-overlay .shape-centre")).to_have_count(1)
            initial = ring.get_attribute("points")
            assert len(initial.split()) >= 3 and "NaN" not in initial
            capture("hull")
            element(".scene-tools button").nth(2).click()
            page.wait_for_function("old=>document.querySelector('.shape-outline')?.getAttribute('points')!==old",
                                   arg=initial)
            element(".volume-hint button").click()
            expect(toggle).to_have_attribute("aria-pressed", "false")
            expect(toggle).to_have_text("Show outline and centre")
            expect(ring).to_have_count(0)
            fit()
            print(name, "model volume, projected convex hull and centroid passed", flush=True)
        element(".scene-tools [data-icon=cube]").click()
        element(".scene-tools [data-icon=cube]").click()
        expect(element("#notice")).to_have_text("Wireframe")
        if "projection_pixel_mm" in rows[0]:
            strip = panel.locator("details").filter(has=element(".mask-strip"))
            strip.locator("summary").click()
            page.wait_for_function("document.querySelector('.mask-strip').naturalWidth===960")
            expect(strip.locator("dd")).to_have_count(3)
            strip.scroll_into_view_if_needed()
            fit()
            capture("silhouettes")
            blob = export(strip.get_by_role("link"), keys[0] + ".png")
            assert blob.startswith(b"\x89PNG") and int.from_bytes(blob[16:20], "big") == 960
            strip.locator("summary").click()
        metadata = export(panel.get_by_role("button", name="JSON", exact=True), keys[0] + ".json")
        assert json.loads(metadata) == rows[0]
        model = export(panel.get_by_role("button", name="Web model"), keys[0] + "-web.glb")
        assert model[:4] == b"glTF" and int.from_bytes(model[8:12], "little") == len(model)
        print(name, "verified download", keys[0], hashlib.sha256(model).hexdigest()[:16], flush=True)
        element("#close-panel").click()
        expect(panel).to_be_hidden()
        element("#home").click()
        for i in range(4):
            cards.nth(i).locator(".add-compare").click()
        expect(element("#compare-stack button")).to_have_count(4)
        fit()
        element("#compare-open").click()
        three()
        assert element("#content").evaluate("n=>n.scrollTop === 0")
        expect(element(".compare-name")).to_have_count(4)
        expect(element(".comparison .colour-strip")).to_have_count(4)
        capture("comparison")
        if "projection_pixel_mm" in rows[0]:
            modes = panel.locator(".compare-modes button")
            modes.last.click()
            expect(element(".comparison .inspect")).to_be_hidden()
            layers = element(".overlay-chart [data-layer]")
            choices = element(".overlay-choice")
            expect(layers).to_have_count(4)
            expect(choices).to_have_count(4)
            expect(element(".overlay-note")).to_contain_text("cm per square")
            expect(element(".overlay-base")).to_have_attribute("y1", "320")
            expect(element(".overlay-chart image").first).to_have_attribute("x", "0")
            fit()
            capture("overlay")
            front = choices.first.locator(".overlay-area").inner_text()
            element(".overlay-picks button").nth(1).click()
            expect(element(".overlay-chart image").first).to_have_attribute("x", "-320")
            assert choices.first.locator(".overlay-area").inner_text() != front
            for i in range(3):
                choices.nth(i).click()
                expect(layers.nth(i)).to_have_attribute("opacity", "0")
            expect(choices.last).to_be_disabled()
            expect(layers.last).to_have_attribute("opacity", "0.92")
            choices.first.click()
            element(".overlay-picks button").last.click()
            expect(element(".overlay-chart image").first).to_have_attribute("x", "-640")
            expect(element(".overlay-base")).to_have_attribute("y1", "160")
            expect(element(".overlay-note")).to_contain_text("+Z")
            labels = [int(t) for t in element(".overlay-grid text").all_text_contents() if t != "cm"]
            assert labels[0] < 0 and labels == sorted(labels) and labels == [-v for v in reversed(labels)]
            expect(choices.last).to_be_enabled()
            expect(layers.nth(1)).to_have_attribute("opacity", "0")
            fit()
            capture("overlay-top")
            modes.first.click()
            three()
            print(name, "silhouettes, shared scale and live overlays passed", flush=True)
        if mobile:
            next_column = element("button[aria-label='Show next column']")
            next_column.click()
            next_column.click()
            expect(next_column).to_be_disabled()
            assert element(".compare-scroll").evaluate("n=>n.scrollLeft>0")
            capture("comparison-right")
        element(".comparison .compare-line .icon-btn").last.click()
        expect(element(".compare-name")).to_have_count(3)
        three()
        element("#panel-nav button").click()
        expect(panel).to_be_hidden()
        expect(element("#compare-bar")).to_be_hidden()
        element("#mobile-about" if mobile else "#about").click()
        expect(element("#panel-heading")).to_have_text("About the collection")
        fit()
        capture("about")
        page.keyboard.press("Escape")
        page.goto(url + "#lang=en&id=" + keys[1])
        three()
        expect(element("#panel-heading")).to_have_text(rows[1]["title"])
        element("button[aria-label='Previous chair']").click()
        expect(element("#panel-heading")).to_have_text(rows[0]["title"])
        three()
        page.keyboard.press("Escape")
        expect(panel).to_be_hidden()
        if "O120564" in available:
            page.goto(url + "#lang=en&id=O120564")
            three()
            expect(element("#panel-breadcrumb")).to_contain_text("O120564")
            element("summary").filter(has_text="Related objects").click()
            target = element(".related-item").filter(has_text="CIRC.73-1969")
            expect(target).to_be_visible()
            fit()
            capture("relations")
            target.click()
            expect(element("#panel-breadcrumb")).to_contain_text("O120670")
            three()
            expect(page).to_have_url(re.compile(r"\bid=O120670(?:&|$)"))
            page.keyboard.press("Escape")
            expect(panel).to_be_hidden()
            print(name, "linked objects passed", flush=True)
        if "OK-10862A" in available:
            page.goto(url + "#lang=en&id=OK-10862A")
            three()
            element("summary").filter(has_text="Measurements and evidence").click()
            readings = element(".reading-list")
            expect(readings).to_contain_text("Seat height in STOLAR v1 · 65 cm")
            expect(readings).to_contain_text("Seat height searches now exclude it.")
            expect(readings).to_contain_text("65 cm · 50.5 cm")
            expect(readings).to_contain_text("2020 catalogue · overall dimensions")
            expect(readings).to_contain_text("115 cm")
            readings.locator("h4").last.scroll_into_view_if_needed()
            fit()
            capture("height-evidence")
            page.keyboard.press("Escape")
            expect(panel).to_be_hidden()
            print(name, "Norwegian height labels and v1 interpretation passed", flush=True)
        if "OK-1978-0219" in available:
            page.goto(url + "#lang=nn&id=OK-1978-0219")
            three()
            element("summary").filter(has_text="Mål og målepunkt").click()
            expect(element(".reading-list")).to_contain_text("43 (utan eining)")
            page.keyboard.press("Escape")
            expect(panel).to_be_hidden()
        if {"MET-42746", "MET-1732", "MET-822455"} <= available.keys():
            page.goto(url + "#lang=en&id=MET-42746")
            three()
            expect(element(".measurement-note")).to_contain_text("imperial and metric values disagree")
            element(".measurement-note button").click()
            expect(element(".unit-pairs")).to_be_visible()
            expect(element(".unit-pairs")).to_contain_text("29 15/16″ ≈ 76.041 cm")
            expect(element(".unit-pairs")).to_contain_text("Source 53.2 cm")
            fit()
            capture("units")
            page.goto(url + "#lang=en&id=MET-1732")
            three()
            element(".measurement-note button").click()
            expect(element(".unit-pairs")).to_contain_text("Source 40 cm · Model 36.2 cm")
            page.goto(url + "#lang=nn&id=MET-822455")
            three()
            expect(element(".measurement-note")).to_contain_text("breidda før høgda")
            element(".measurement-note button").click()
            expect(element(".unit-pairs dt").first).to_have_text("Breidd")
            expect(element(".unit-pairs")).to_contain_text("57,15 cm")
            fit()
            page.keyboard.press("Escape")
            expect(panel).to_be_hidden()
            print(name, "unit checks, source disagreements and axis order passed", flush=True)
        if "O144065" in available:
            page.goto(url + "#lang=en&id=O144065")
            three()
            element("summary").filter(has_text="Model and files").click()
            expect(panel).to_contain_text("There is a gap between the seat and frame")
            fit()
            print(name, "multipart model notes passed", flush=True)
        if {"O144553", "O120564", "O120670"} <= available.keys():
            page.goto(url + "#lang=en&id=O144553")
            three()
            element("summary").filter(has_text="Sources and rights").click()
            archive = panel.get_by_role("link", name="Original STOLAR record")
            expect(archive).to_have_attribute("href", re.compile(
                r"^https://github\.com/lukketsvane/stolar-db/blob/[a-f0-9]{40}/STOLAR/pages/[^ ]+\.md$"))
            element("summary").filter(has_text="Sources and rights").click()
            element("summary").filter(has_text="People and organisations").click()
            expect(element(".maker-list")).to_contain_text("Arne Jacobsen")
            expect(element(".maker-list")).to_contain_text("1902–1971")
            expect(element(".maker-list")).to_contain_text("Fritz Hansen")
            fit()
            capture("makers")
            element("summary").filter(has_text="People and organisations").click()
            element("summary").filter(has_text="Museum vocabulary").click()
            expect(element(".term-list")).to_contain_text("aluminium")
            expect(element(".term-list")).to_contain_text("V&A AAT11015")
            expect(element(".term-list a")).to_have_count(0)
            fit()
            capture("vocabulary")
            element("summary").filter(has_text="Museum vocabulary").click()
            element("summary").filter(has_text="Search terms from the museum record").click()
            expect(element(".index-terms")).to_contain_text("physicalDescription")
            expect(element(".index-terms")).to_contain_text("Swivel base")
            element(".index-terms a").filter(has_text="Swivel base").click()
            expect(panel).to_be_hidden()
            expect(page).to_have_url(re.compile(r"\bfeature=swivel\+base"))
            expect(element("article > a[data-id=O144553]")).to_have_count(1)
            print(name, "construction terms and source fields passed", flush=True)
            page.goto(url + "#lang=en&id=O120564")
            expect(element("#panel-breadcrumb")).to_contain_text("O120564")
            element(".byline .maker-name").filter(has_text="Panton").click()
            expect(panel).to_be_hidden()
            expect(page).to_have_url(re.compile(r"\bmaker=stolar%2Fverner-panton"))
            expect(element("#chips button").first).to_contain_text("Panton")
            expect(element("article > a[data-id=O120564]")).to_have_count(1)
            expect(element("article > a[data-id=O120670]")).to_have_count(1)
            if "NMK.2008.0118" in available:
                expect(element('article > a[data-id="NMK.2008.0118"]')).to_have_count(1)
            page.reload(wait_until="domcontentloaded")
            expect(element("#chips button").first).to_contain_text("Panton")
            page.goto(url + "#lang=en&maker=VA%2FA17099")
            expect(element("article > a[data-id=O120564]")).to_have_count(1)
            expect(element('article > a[data-id="NMK.2008.0118"]')).to_have_count(0)
            element("#chips button").first.click()
            expect(cards).to_have_count(48)
            element("#query").fill('"Arne Emil Jacobsen"')
            expect(element("article > a[data-id=O144553]")).to_have_count(1)
            element("#query").fill("")
            expect(cards).to_have_count(48)
            if mobile:
                element("#open-filter").click()
            people = element("[data-group=maker]")
            people.locator("summary").click()
            lookup = people.locator(".facet-search")
            lookup.fill("no-such-maker-432")
            expect(people.locator(".facet-empty")).to_be_visible()
            lookup.fill("Arne Emil Jacobsen")
            expect(people.locator(".linked-maker").first).to_contain_text("Jacobsen")
            lookup.fill("panton")
            choice = people.locator('button[value="stolar/verner-panton"]')
            choice.click()
            expect(choice).to_have_attribute("aria-pressed", "true")
            expect(choice).to_be_focused()
            expect(choice.locator(".num")).to_have_text(str(cards.count()))
            capture("maker-filter")
            choice.click()
            expect(choice).to_have_attribute("aria-pressed", "false")
            expect(cards).to_have_count(48)
            choice.click()
            if mobile:
                element("#apply-filter").click()
            expect(page).to_have_url(re.compile(r"\bmaker=stolar%2Fverner-panton"))
            expect(element("article > a[data-id=O120564]")).to_have_count(1)
            element("#home").click()
            expect(lookup).to_have_value("")
            expect(cards).to_have_count(48)
            print(name, "maker profiles, aliases and links passed", flush=True)
        if "RM-200107102" in available:
            page.goto(url + "#lang=en&id=RM-200107102")
            expect(element("#panel-breadcrumb")).to_contain_text("RM-200107102")
            record = panel.locator("details").filter(has=element("summary").filter(has_text="Object record"))
            expect(record).to_contain_text("Acquisition method")
            expect(record).to_contain_text("schenking 1959")
            element("summary").filter(has_text="Museum vocabulary").click()
            expect(element(".term-list [lang=nl]").filter(has_text="textiel").first).to_be_visible()
            expect(element(".term-list")).to_contain_text("textile materials")
            expect(element('.term-list a[href="https://vocab.getty.edu/page/aat/300231565"]').first).to_be_visible()
            fit()
            capture("terms")
            page.keyboard.press("Escape")
            expect(panel).to_be_hidden()
            print(name, "museum vocabulary and language labels passed", flush=True)
        if "RM-200318392" in available:
            page.goto(url + "#lang=en&id=RM-200318392")
            expect(element("#panel-breadcrumb")).to_contain_text("RM-200318392")
            element("summary").filter(has_text="Museum vocabulary").click()
            expect(element(".term-list")).to_contain_text("Maker role")
            expect(element(".term-list")).to_contain_text("meubelmaker")
            expect(element(".term-list")).to_contain_text("vergulden")
            element("summary").filter(has_text="Search terms from the museum record").click()
            expect(element(".index-terms")).to_contain_text("Walnut")
            expect(element(".index-terms")).to_contain_text("Silk")
            expect(element(".index-terms")).to_contain_text('“gild”')
            fit()
            capture("index")
            element(".index-terms a").filter(has_text="Gilding").click()
            expect(panel).to_be_hidden()
            expect(element("#chips")).to_contain_text("Gilding")
            assert "technique=gilding" in page.url
            page.goto(url + "#lang=en&id=RM-200318392")
            expect(element("#panel-breadcrumb")).to_contain_text("RM-200318392")
            element("summary").filter(has_text="Search terms from the museum record").click()
            element(".index-terms a").filter(has_text="Silk").click()
            expect(panel).to_be_hidden()
            expect(element("#chips")).to_contain_text("Silk")
            expect(page).to_have_url(re.compile(r"\bsubstance=silk"))
            element("#query").fill("RM-200318392")
            expect(element("article > a[data-id=RM-200318392]")).to_have_count(1)
            expect(cards).to_have_count(1)
            element("#home").click()
            print(name, "linked wood, material and technique terms passed", flush=True)
        if {"RM-200318392", "RM-20054574"} <= available.keys():
            page.goto(url + "#lang=en&id=RM-200318392")
            expect(element("#panel-breadcrumb")).to_contain_text("RM-200318392")
            element("summary").filter(has_text="Bibliography").click()
            ref = element(".bibliography li").filter(has_text="nr. 466")
            expect(ref).to_contain_text("Catalogus van meubelen en betimmeringen")
            expect(ref.locator('a[href$="biblionumber=25657"]')).to_be_visible()
            ref.scroll_into_view_if_needed()
            fit()
            capture("publication")
            ref.locator(".publication-link").click()
            expect(panel).to_be_hidden()
            expect(element("#chips")).to_contain_text("Catalogus van meubelen")
            assert "publication=RM" in page.url
            element("#query").fill("RM-20054574")
            expect(cards).to_have_count(1)
            element("#chips button").first.click()
            expect(element("#chips")).not_to_contain_text("Catalogus van meubelen")
            element("#query").fill("")
            print(name, "shared library references passed", flush=True)
        if {"O125408", "O176214", "O176216", "O176218"} <= available.keys():
            page.goto(url + "#lang=en&marks=1&id=O125408")
            expect(element("#panel-breadcrumb")).to_contain_text("O125408")
            element("summary").filter(has_text="Marks and inscriptions").click()
            entry = element(".marks-list li").filter(has_text="AALTO DESIGN")
            expect(entry).to_contain_text("Red stamped lettering on underside")
            expect(entry).to_contain_text("marksAndInscriptions")
            entry.scroll_into_view_if_needed()
            fit()
            capture("marks")
            entry.locator(".mark-link").click()
            expect(panel).to_be_hidden()
            expect(element("#chips")).to_contain_text("AALTO DESIGN")
            expect(cards).to_have_count(4)
            assert "inscription=" in page.url
            element("#query").fill("O176216")
            expect(cards).to_have_count(1)
            element("#home").click()
            print(name, "museum marks and exact text matches passed", flush=True)
        if {"MET-453233", "MET-453234", "MET-453235", "MET-453236"} <= available.keys():
            page.goto(url + "#lang=en&id=MET-453233")
            expect(element("#panel-breadcrumb")).to_contain_text("MET-453233")
            expect(element(".group-hit")).to_have_count(0)
            element(".group-panel summary").click()
            expect(element(".group-hit")).to_have_count(3)
            expect(element(".group-hit").first).to_contain_text("1984.47.2")
            expect(element(".catalogue-groups")).to_contain_text("One of Set of Four")
            toggle = element(".group-members .add-compare").first
            before = toggle.get_attribute("aria-pressed")
            toggle.click()
            expect(toggle).to_have_attribute("aria-pressed", "false" if before == "true" else "true")
            toggle.click()
            expect(toggle).to_have_attribute("aria-pressed", before)
            element(".group-members").scroll_into_view_if_needed()
            fit()
            capture("set")
            element(".group-link").click()
            expect(panel).to_be_hidden()
            expect(cards).to_have_count(4)
            expect(element("#chips")).to_contain_text("1984.47.1")
            assert "group=set-MET-453233" in page.url
            element("#home").click()
            if {"O100671", "O100678"} <= available.keys():
                page.goto(url + "#lang=en&id=O100671&seating=1")
                expect(element("#panel-breadcrumb")).to_contain_text("O100671")
                element(".group-panel summary").click()
                element(".group-hit[data-id=O100678]").click()
                expect(element("#panel-breadcrumb")).to_contain_text("O100678")
                page.keyboard.press("Escape")
                expect(element("#chips")).to_contain_text("In a pair, set or suite")
                element("#home").click()
            print(name, "museum pairs, comparisons and complete set links passed", flush=True)
        if edition_record:
            page.goto(url + "#lang=en&compared=1&differences=1&id=" + edition_record["id"])
            expect(element("#panel-breadcrumb")).to_contain_text(edition_record["id"])
            section = panel.locator("details").filter(has=element(".edition-list"))
            section.locator("summary").click()
            expect(section.locator("a")).to_have_attribute("href", edition_record["earlier_catalogue_url"])
            listed = section.locator(".edition-list section")
            changes = edition_record["catalogue_differences"]
            expect(listed).to_have_count(len(changes))
            for i, change in enumerate(changes):
                expect(listed.nth(i).locator("dd")).to_have_text(
                    [change["previous_value"] or "Unrecorded", change["current_value"] or "Unrecorded"])
            listed.first.scroll_into_view_if_needed()
            fit()
            capture("earlier-catalogue")
            page.keyboard.press("Escape")
            expect(panel).to_be_hidden()
            expect(element("#chips")).to_contain_text("Earlier catalogue available")
            expect(element("#chips")).to_contain_text("Catalogue differences")
            element("#home").click()
            print(name, "earlier catalogue, field differences and filters passed", flush=True)
        if photo_record:
            page.goto(url + "#lang=en&photos=1&id=" + photo_record["id"])
            expect(element("#panel-breadcrumb")).to_contain_text(photo_record["id"])
            element("summary").filter(has_text="Other museum photos").click()
            links = element(".other-photos li")
            expect(links).to_have_count(len(photo_record["other_images"]))
            first = photo_record["other_images"][0]
            expect(links.first).to_contain_text(first["image_credit"])
            expect(links.first.locator("a").first).to_have_attribute("href", first["image_url"])
            expect(links.first.locator(".photo-terms a")).to_have_attribute("href", first["image_rights"])
            links.first.scroll_into_view_if_needed()
            fit()
            capture("photos")
            page.keyboard.press("Escape")
            expect(panel).to_be_hidden()
            expect(element("#chips")).to_contain_text("Other museum photos")
            element("#chips button").first.click()
            expect(element("#chips")).not_to_contain_text("Other museum photos")
            print(name, "museum photo credits, terms and filter passed", flush=True)
            page.goto(url + "#lang=en&id=" + photo_record["id"])
            expect(element("#panel-breadcrumb")).to_contain_text(photo_record["id"])
            palette = photo_record["photo_palette"]
            heading = panel.locator("summary").filter(has_text="Photo colours")
            expect(heading.locator(".colour-sample")).to_have_count(len(palette))
            heading.click()
            swatches = element(".palette-list li")
            expect(swatches).to_have_count(len(palette))
            for i, swatch in enumerate(palette):
                expect(swatches.nth(i).locator("code")).to_have_text(swatch["hex"])
                expect(swatches.nth(i).locator(".share")).to_have_text(f'{swatch["share_pct"]:g}%')
            swatches.last.scroll_into_view_if_needed()
            fit()
            capture("palette")
            family = palette[0]["family"]
            swatches.first.locator(".authority-link").click()
            expect(panel).to_be_hidden()
            expect(page).to_have_url(re.compile(r"\bcolour=" + family + r"\b"))
            expect(element("#chips")).to_contain_text(family.capitalize())
            expect(cards.first).to_be_visible()
            if mobile:
                element("#open-filter").click()
            box = element(f'[data-group=colour] input[value="{family}"]')
            expect(box).to_be_checked()
            if not box.is_visible():
                element("[data-group=colour] summary").click()
            box.scroll_into_view_if_needed()
            capture("colour-filter")
            box.uncheck()
            if mobile:
                element("#apply-filter").click()
            expect(element("#chips button")).to_have_count(0)
            print(name, "photo swatches, percentages and colour navigation passed", flush=True)
        if "MET-231929" in available:
            page.goto(url + "#lang=en&componentDates=1&id=MET-231929")
            expect(element("#panel-breadcrumb")).to_contain_text("MET-231929")
            section = panel.locator("details").filter(has=element("summary").filter(has_text="Object record"))
            section.locator("summary").click()
            for phrase in ("designed ca. 1786, woven 1790–91", "Textile design · designed ca. 1786",
                           "Weaving · woven 1790–91", "Chair frame · chair frame second half 19th century",
                           "1851 – 1900", "Year searches use the date of the chair or frame."):
                expect(section).to_contain_text(phrase)
            section.get_by_text("Recorded dates", exact=True).scroll_into_view_if_needed()
            fit()
            capture("component-dates")
            page.keyboard.press("Escape")
            expect(panel).to_be_hidden()
            expect(element("#chips")).to_contain_text("Separate dates for chair components")
            element("#home").click()
            print(name, "chair, design and weaving dates passed", flush=True)
        if feet_record:
            page.goto(url + "#lang=en&levelled=1&id=" + feet_record["id"])
            expect(element("#panel-breadcrumb")).to_contain_text(feet_record["id"])
            section = panel.locator("details").filter(has=element(".foot-gaps"))
            section.locator("summary").click()
            gaps = section.locator(".foot-gaps")
            measurements = feet_record["foot_adjustments"]
            expect(gaps.locator("dt")).to_have_text([foot["corner"] for foot in measurements])
            expect(gaps.locator("dd")).to_have_text([f"{foot['gap_mm']:g} mm" for foot in measurements])
            expect(section).to_contain_text(f"unchanged above {measurements[0]['fixed_above_mm']:g} mm")
            if feet_record["foot_fit"] == "linked_frame":
                expect(section).to_contain_text("Low crossbars link the legs")
            gaps.scroll_into_view_if_needed()
            fit()
            capture("adjusted-feet")
            page.keyboard.press("Escape")
            expect(panel).to_be_hidden()
            expect(element("#chips")).to_contain_text("Model with levelled feet")
            element("#home").click()
            print(name, "floor clearances and foot adjustment filter passed", flush=True)
        if repaired_record:
            page.goto(url + "#lang=en&repaired=1&id=" + repaired_record["id"])
            expect(element("#panel-breadcrumb")).to_contain_text(repaired_record["id"])
            three()
            toggle = element(".repair-toggle")
            marks = element(".dimension-overlay .repair-span")
            expect(marks).to_have_count(0)
            toggle.click()
            expect(toggle).to_have_attribute("aria-pressed", "true")
            expect(marks).to_have_count(len(repaired_record["frame_repairs"]))
            before = marks.first.get_attribute("d")
            assert before and "NaN" not in before and " Q" in before
            for span, path in zip(repaired_record["frame_repairs"], marks.all(), strict=True):
                data = path.get_attribute("d")
                x1, y1, cx, cy, x2, y2 = map(float, data.replace("M", "").replace("Q", "").split())
                bend = max(abs(2 * cx - x1 - x2), abs(2 * cy - y1 - y2))
                if span.get("arc_y_mm") or span.get("arc_z_mm"):
                    assert bend > 0.01, data
                else:
                    assert bend < 0.01, data
            assert marks.first.evaluate("p => parseFloat(getComputedStyle(p).strokeWidth)") >= 5
            element(".scene-tools button").filter(has_text="Side").click()
            element(".scene-tools [data-icon=ruler]").click()
            expect(element(".dimension-overlay text").first).to_be_visible()
            expect(marks.first).not_to_have_attribute("d", before)
            element(".scene-tools button").filter(has_text="3D").click()
            fit()
            capture("repairs")
            toggle.click()
            expect(marks).to_have_count(0)
            expect(element(".dimension-overlay text").first).to_be_visible()
            page.keyboard.press("Escape")
            expect(panel).to_be_hidden()
            expect(element("#chips")).to_contain_text("Model with repaired frame gaps")
            print(name, "frame repair locations follow the 3D view", flush=True)
        if photo_record and photo_record.get("shape_neighbors"):
            page.goto(url + "#lang=en&id=" + photo_record["id"])
            expect(element("#panel-breadcrumb")).to_contain_text(photo_record["id"])
            expect(element(".shape-hit")).to_have_count(0)
            element("summary").filter(has_text="Nearest 3D forms").click()
            hits = element(".shape-hit")
            matches = photo_record["shape_neighbors"]
            expect(hits).to_have_count(len(matches))
            expect(hits.first).to_have_attribute("data-id", matches[0]["target_id"])
            expect(hits.first).to_contain_text("Distance ")
            choose = element(".shape-row .add-compare").first
            before = choose.get_attribute("aria-pressed")
            choose.click()
            expect(choose).to_have_attribute("aria-pressed", "true" if before == "false" else "false")
            choose.click()
            expect(choose).to_have_attribute("aria-pressed", before)
            hits.first.scroll_into_view_if_needed()
            fit()
            capture("similar")
            hits.first.click()
            expect(element("#panel-breadcrumb")).to_contain_text(matches[0]["target_id"])
            page.keyboard.press("Escape")
            expect(panel).to_be_hidden()
            print(name, "3D shape matches, comparison and navigation passed", flush=True)
        if "O1359610" in available:
            page.goto(url + "#lang=en&id=O1359610")
            expect(element("#panel-breadcrumb")).to_contain_text("O1359610")
            element("summary").filter(has_text="History and associations").click()
            expect(panel).to_contain_text("Associated with")
            expect(panel).to_contain_text("Kenzo Tange")
            element("summary").filter(has_text="Bibliography").click()
            expect(element(".bibliography")).to_contain_text("Plywood: A Material Story")
            expect(element(".bibliography")).to_contain_text("AUTH345215")
            fit()
            capture("references")
            page.keyboard.press("Escape")
            expect(panel).to_be_hidden()
            element("#query").fill('"Kenzo Tange" AUTH345215')
            expect(element("article > a[data-id=O1359610]")).to_have_count(1)
            element("#query").fill("")
            expect(cards).to_have_count(48)
            print(name, "historical associations and references passed", flush=True)
        for width in ([320, 360, 412, 600, 768] if mobile else [810, 955, 1024, 1280, 1680]):
            page.set_viewport_size({"width": width, "height": 840})
            fit()
        assert not errors, errors
        assert not unexpected, unexpected
        print(name, "gallery and viewer passed", flush=True)
    except Exception:
        print("Failed", name, page.url, errors, unexpected, flush=True)
        capture("failure")
        raise
    finally:
        page.close()


def fallbacks(browser, url):
    if url.startswith("file:"):
        return
    page = browser.new_page()
    page.route("**/web/*/*.glb", lambda route: route.fulfill(body=b"broken data", status=200))
    page.goto(url + "#lang=en", wait_until="domcontentloaded")
    page.locator("article > a").first.click()
    expect(page.locator(".stage-label.error")).to_be_visible()
    expect(page.locator(".fallback img")).to_be_visible()
    page.route("**/catalogue.jsonl.gz", lambda route: route.fulfill(body=b"", status=404))
    page.reload(wait_until="domcontentloaded")
    expect(page.locator("article > a").first).to_be_visible()
    page.route("**/catalogue.jsonl", lambda route: route.fulfill(body=b"{}", status=200))
    page.reload(wait_until="domcontentloaded")
    expect(page.locator("#empty")).to_be_visible()
    expect(page.locator("#downloads")).to_be_disabled()
    page.close()
    print("Damaged catalogue and model handled", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--offline", type=Path)
    parser.add_argument("--file", action="store_true")
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--chromium")
    args = parser.parse_args()
    catalogue = args.offline.parent if args.offline else args.root / "STOLAR" / "v2"
    def coverage(record):
        spans = record.get("frame_repairs") or []
        curved = any(p.get("arc_y_mm") or p.get("arc_z_mm") for p in spans)
        return curved, len(spans)

    with (catalogue / "catalogue.jsonl").open(encoding="utf-8") as handle:
        available, photo_record, repaired_record, edition_record = {}, None, None, None
        feet_record = None
        for record in map(json.loads, handle):
            if record.get("foot_adjustments") and (not feet_record or
                    record["foot_fit"] == "linked_frame" and feet_record["foot_fit"] != "linked_frame"):
                feet_record = record
            available[record["id"]] = record["museum"], record["photo_group_id"]
            if record.get("catalogue_differences") and (not edition_record or record["id"] == "MET-1618"):
                edition_record = record
            if record.get("other_images") and not photo_record:
                photo_record = record
            if record.get("frame_repairs") and (not repaired_record or coverage(record) > coverage(repaired_record)):
                repaired_record = record
    expect.set_options(timeout=30000)
    with address(args.root, args.offline, args.file) as url, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chromium, timeout=120000,
                                    args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                                          "--disable-background-networking", "--disable-dev-shm-usage"])
        try:
            for mobile in (False, True):
                execute(browser, url, args.screenshots, available, photo_record, repaired_record,
                        edition_record, feet_record, mobile=mobile)
            if not args.offline:
                fallbacks(browser, url)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
