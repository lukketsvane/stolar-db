"""Build an offline surface viewer from a checked supplement and the original views."""

import argparse
from contextlib import closing
import html
import json
from pathlib import Path
import sqlite3

from .common import DATA, ROOT, by_id, digest, dumps, read_rows
from .part_measurements import readings
from .portable import encode
from .projections import FIELDS, check
from .surface_data import COLUMNS, DB, check_tables
from .surfaces import MISSING, PATCH, SIZE

TEMPLATE = Path(__file__).parent / "gallery" / "surfaces"
ASSETS = ROOT / "nett" / "assets"
REFERENCES = DATA.parent / "surfaces" / "cleveland"


def masks(path, rows):
    import pyarrow.parquet as pq

    columns = ["id", "model_sha256", "silhouettes", "silhouettes_sha256", *FIELDS]
    with pq.ParquetFile(path) as table:
        batches = table.iter_batches(batch_size=64, columns=columns, use_threads=False)
        items = (r for batch in batches for r in batch.to_pylist())
        for row, item in zip(rows, items, strict=True):
            image = item.pop("silhouettes")
            sha = item.pop("silhouettes_sha256")
            if (image["path"] != row["id"] + ".png" or digest(image["bytes"]) != sha
                    or item != {k: row[k] for k in ("id", "model_sha256", *FIELDS)}):
                raise ValueError("Mismatched silhouette for " + row["id"])
            check(image["bytes"], row)
            yield encode(image["bytes"])


def references(rows, records):
    """Keep museum model comparisons separate from labelled seat measurements."""
    source = {k for k, r in rows.items() if r.get("museum_model_url")}
    models = by_id(json.loads((REFERENCES / "cleveland.json").read_bytes()))
    if set(models) != source:
        raise ValueError("Wrong set of Cleveland models")
    result = {}
    for item in records:
        key = item["id"]
        if key not in models:
            continue
        ref = models[key]
        if (any(ref[k] != rows[key][k] for k in ("accession", "model_sha256", "museum_model_sha256",
                                                  "museum_url", "museum_model_url"))
                or any(item[k] != value for k, value in ref["stolar_surface"].items())):
            raise ValueError("Mismatched museum reference for " + key)
        result[key] = dict(image=encode((REFERENCES / (key + ".png")).read_bytes()),
                           iou=ref["iou"], surface=ref["museum_surface"]["surface_cm"],
                           url=ref["museum_model_url"])
    return result


def payload(folder, release):
    rows = by_id(read_rows(DATA / "catalogue.jsonl"))
    assets = {}
    with closing(sqlite3.connect((folder / DB).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        records = check_tables(db, list(rows.values()))
        images = dict(zip(rows, masks(release / "views/train-00000-of-00001.parquet", rows.values()), strict=True))
        blobs = db.execute("SELECT chair_id, heights_gzip FROM model_surfaces ORDER BY chair_id")
        for item, (key, grid) in zip(records, blobs, strict=True):
            if item["id"] != key:
                raise ValueError("Wrong model order")
            r = rows[key]
            item.update(dating=r["dating"], projection_pixel_mm=r["projection_pixel_mm"],
                        makers=", ".join(m["name"] for m in r["makers"]), type=r["type"],
                        measurements=r["measurement_text"], readings=list(readings(r)))
            assets[key] = [encode(grid), images[key]]
    return dict(records=records, assets=assets, references=references(rows, records),
                fields=COLUMNS, size=SIZE, patch=PATCH, missing=MISSING)


def render(data):
    page = (TEMPLATE / "index.html").read_text(encoding="utf-8")
    css = (TEMPLATE / "style.css").read_text(encoding="utf-8")
    js = (TEMPLATE / "viewer.js").read_text(encoding="utf-8")
    fonts = ("ibm-plex-sans", "literata", "ibm-plex-mono")
    licences = [ROOT / "LICENSE", *(ASSETS / (font + "-LICENSE.txt") for font in fonts)]
    for font in fonts:
        for subset in ("latin", "latin-ext"):
            weight = "400" if font.endswith("-mono") else "wght"
            path = ASSETS / f"{font}-{subset}-{weight}-normal.woff2"
            css = css.replace(path.name, "data:font/woff2;base64," + encode(path.read_bytes()))
    credits = "\n\n".join(p.name + "\n" + p.read_text(encoding="utf-8") for p in licences)
    icon = "data:image/svg+xml;base64," + encode((ROOT / "nett/stolar.svg").read_bytes())
    if "</script" in js.lower() or "</style" in css.lower() or ".woff2" in css:
        raise ValueError("Unsafe script or missing font")
    for marker, body in (("ICON", icon), ("STYLES", css), ("JS", js), ("LICENCES", html.escape(credits)),
                         ("DATA", dumps(data).replace("<", r"\u003c"))):
        token = "<!--" + marker + "-->"
        if token not in page:
            raise ValueError("Missing template slot: " + marker)
        page = page.replace(token, body)
    return page.encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path, help="Original release from katalog.download")
    parser.add_argument("folder", type=Path, help="Directory containing the surface database")
    parser.add_argument("output", type=Path, help="New standalone .html file")
    args = parser.parse_args()
    page = render(payload(args.folder, args.release))
    with args.output.open("xb") as stream:
        stream.write(page)
    print(f"{args.output} · {len(page):,} bytes")


if __name__ == "__main__":
    main()
