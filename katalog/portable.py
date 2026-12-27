"""One-file catalogue. Search, thumbnails and all silhouettes work offline.

Only the Draco GLBs are fetched on demand. Keep the scripts, licences, fonts
and catalogue in the file so no JavaScript needs to be served by a third party.
"""

import base64
import gzip
import html
import io
import json
import re

from . import projections
from .common import ROOT, digest, safe_id
from .guide import RAW
from .publish import check

NAME = "stolar.html"
EDGE = 216
# Keep soft edges on the transparent background at thumbnail resolution.
ALPHA = [round(round(i / 255 * 16) * 255 / 16) for i in range(256)]


def encode(data):
    return base64.b64encode(data).decode("ascii")


def thumbnail(data):
    from PIL import Image

    with Image.open(io.BytesIO(data)) as im:
        check(im.format == "WEBP" and im.size == (384, 384) and "A" in im.getbands(), "Bad source preview")
        thumb = im.resize((EDGE, EDGE), Image.Resampling.LANCZOS)
        thumb.putalpha(thumb.getchannel("A").point(ALPHA))
    output = io.BytesIO()
    thumb.save(output, "WEBP", quality=78, method=5)
    result = output.getvalue()
    with Image.open(io.BytesIO(result)) as im:
        im.load()
        check(im.size == (EDGE, EDGE) and im.getbbox() is not None, "Bad compact preview")
    return result


def payload(web, rows, info):
    table = (web / "catalogue.jsonl.gz").read_bytes()
    check(len(table) == info["catalogue_gzip_bytes"] and
          digest(gzip.decompress(table)) == info["catalogue_sha256"], "Changed compact catalogue")
    check({r["id"] for r in rows} == set(info["models"]) and len(rows) == info["entries"],
          "Incomplete model list for compact catalogue")
    images = {}
    for row in rows:
        key = safe_id(row["id"])
        preview = (web / row["preview_path"]).read_bytes()
        check(digest(preview) == row["preview_sha256"], "Changed preview: " + key)
        mask = (web / projections.path(row)).read_bytes()
        check(digest(mask) == info["models"][key]["silhouettes_sha256"], "Changed silhouette: " + key)
        images[key] = [encode(thumbnail(preview)), encode(mask)]
    # HTML parsers recognise </script> even in non-executable script elements.
    data = dict(info=info, table=encode(table), images=images)
    return json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")


def render(web, rows, info):
    site = ROOT / "nett"
    assets = site / "assets"
    page = (site / "index.html").read_text(encoding="utf8")
    styles = (site / "catalogue.css").read_text(encoding="utf8")
    for font in sorted(assets.glob("*.woff2")):
        ref = "assets/" + font.name
        check(styles.count(ref) == 1, "Missing or repeated font: " + ref)
        styles = styles.replace(ref, "data:font/woff2;base64," + encode(font.read_bytes()))
    check("assets/" not in styles and "</style" not in styles.lower(), "Unexpected style dependency")
    icon = "data:image/svg+xml;base64," + encode((site / "stolar.svg").read_bytes())
    page = page.replace('"stolar.svg"', f'"{icon}"').replace('href="index.html"', 'href="#"')
    page = page.replace("../STOLAR/v2/catalogue.jsonl", RAW + "catalogue.jsonl")
    page = re.sub(r'^  <link rel="preload".*\n|^  <script defer src="catalogue[^"]*"></script>\n',
                  "", page, flags=re.MULTILINE)
    link = '<link rel="stylesheet" href="catalogue.css">'
    check(page.count(link) == page.count("</body>") == page.count("<!-- offline-data -->") == 1
          and "assets/" not in page and "<script " not in page, "Unexpected catalogue template")
    page = page.replace(link, "<style>" + styles + "</style>").replace("  <!-- offline-data -->\n", "")
    licences = [ROOT / "LICENSE", *sorted(assets.glob("*-LICENSE.txt"))]
    credits = "\n\n".join(p.name + "\n" + p.read_text(encoding="utf8") for p in licences)
    blocks = ['<pre hidden id="licences">' + html.escape(credits) + '</pre>',
              '<script type="application/json" id="stolar-compact">' + payload(web, rows, info) + '</script>']
    for path in [site / "catalogue-core.js", assets / "viewer.min.js", assets / "selection.min.js",
                 site / "catalogue.js"]:
        code = path.read_text(encoding="utf8")
        check(not re.search(r"</script|<!--", code, re.I), "Unsafe inline script: " + path.name)
        blocks.append("<script>\n" + code + "\n</script>")
    return page.replace("</body>", "\n".join(blocks) + "\n</body>").encode("utf8")
