"""Reconcile M+ furniture CSV, JSON, constituent IDs and public museum pages.

Source data are CC0. Only catalogue facts and credited roles enter STOLAR.
The reviewed links come from the English collection sitemap. An object name
is never used to guess a URL or assign an accession to another version.
"""

import argparse
import csv
import io
import json
import re
import tarfile
import time
from html.parser import HTMLParser
from pathlib import Path

from ..common import FACTS, by_id, clean, digest, read_rows, write_rows
from ..inputs import read_json
from ..seating import TYPES, primary_type, type_terms
from ..sources import person

REVISION = "e6c7792335589b5507c3dee202a65a8348b6f8c0"
REPO = "https://github.com/mplusmuseum/collection-data"
UPSTREAM = REPO + "/tree/" + REVISION
ARCHIVE = "https://codeload.github.com/mplusmuseum/collection-data/tar.gz/" + REVISION
OBJECTS = "31c31628764484b91fe36a1c50093424279abedbb44b4941fce767af479dc76d"
AUTHORS = "3143a8847c872610082cc445eb77c152d2de6188ce32a30da0c72ef1ff1cca19"
SNAPSHOT = FACTS / "hub" / "mplus.jsonl.gz"
LINKS = FACTS / "hub" / "mplus-links.json"
INSTITUTION = "M+, Hong Kong"
DOMAIN = "https://www.mplus.org.hk/en/collection/objects/"
ROLES = {"Designer", "Design Firm", "Architect", "Manufacturer", "Maker", "Artist", "Designer/Producer"}
TRIPLE = re.compile(r"(?:overall: )?(\d+(?:\.\d+)?) × (\d+(?:\.\d+)?) × (\d+(?:\.\d+)?) cm")


class Text(HTMLParser):
    """Keep visible words in the museum's Details panel, skipping scripts and graphics."""
    def __init__(self):
        super().__init__()
        self.ignore = 0
        self.words = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "svg"):
            self.ignore += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "svg"):
            self.ignore -= 1

    def handle_data(self, value):
        if not self.ignore and (text := clean(value)):
            self.words.append(text)


def resource(kind, key):
    if kind not in ("objects", "constituents") or not str(key).isdecimal() or int(key) <= 0:
        raise ValueError("Invalid collection file identifier")
    n = int(key)
    return f"{kind}_JSON/{n // 1000 * 1000}/{n:05}.json"


def public_url(url, accession):
    if (not re.fullmatch(re.escape(DOMAIN) + r"[^/?#\s]+/", url)
            or url.rstrip("/").split("-")[-1] != re.sub(r"[^a-z0-9]", "", accession.lower())):
        raise ValueError("Check the reviewed M+ link for " + accession)
    return url


def dimensions(row, entry):
    m = TRIPLE.fullmatch(clean(row["dimension"]))
    if (not m or row["dimensionElement"] != "overall" or row["dimensionUnit"] != "cm"
            or any(not row["dimension" + label] for label in ("Height", "Width", "Depth"))):
        raise ValueError("Expected one M+ overall dimension triple")
    fields = {key: float(row["dimension" + key.title()]) for key in ("height", "width", "depth")}
    if (entry["dimensionDetails"] != dict(fields, element="overall", unit="cm")
            or tuple(map(float, m.groups())) != tuple(fields.values())
            or any(not 20 <= value <= 210 for value in fields.values())):
        raise ValueError("M+ dimension fields disagree")
    return {key + "_cm": val for key, val in fields.items()}


def check_page(row, html, roles):
    doc = Text()
    doc.feed(html)
    doc.close()
    words = doc.words
    start = words.index("Details")
    info = words[start:words.index("Credit Line:", start) + 2]
    if any(clean(row[k]) not in words[:start] for k in ("title", "titleTC") if row[k]):
        raise ValueError("M+ page title changed")
    for label, field in (("Object Number:", "objectNumber"), ("Object Type:", None),
                         ("Medium:", "medium"), ("Dimensions:", "dimension"),
                         ("Date:", "displayDate"), ("Credit Line:", "creditLine")):
        published = info[info.index(label) + 1]
        expected = clean(row[field]) if field else "Furniture"
        if field == "medium" and row["id"] == "9398":
            # The page uses a serial comma. Preserve the archive wording.
            published = published.replace("wood, steel, and rubber", "wood, steel and rubber")
        if published != expected:
            raise ValueError("Changed M+ page field " + label + " " + row["id"])
    panel = info[info.index("Related Makers:") + 1:info.index("Medium:")]
    names = [part.rstrip(",").casefold() for part in panel]
    expected = [part.casefold() for name, role, _ in roles for part in (name, "(" + role + ")")]
    if names != expected:
        raise ValueError("M+ artist and role lists disagree on " + row["id"])


def observation(row, entry, authors, pages, url):
    k = row["id"]
    accession, title = clean(row["objectNumber"]), clean(row["title"])
    public_url(url, accession)
    if (row["publicAccess"] != "true" or entry["publicAccess"] is not True
            or json.loads(row["category"]) != ["Furniture"] or entry["classification"]["category"]["en"] != ["Furniture"]
            or str(entry["id"]) != k or entry["objectNumber"] != accession
            or not re.search(r"chair|stool|椅|凳", title + row["titleTC"], re.I)
            or re.search(r"\b(bench|sofa|chairs|stools|study model|chaise longue|photograph)\b", title, re.I)):
        raise ValueError("Wrong M+ object or category: " + k)
    for field in ("title", "dimension", "medium", "displayDate", "creditLine"):
        if not row[field] or clean(entry[field]["en"]) != clean(row[field]):
            raise ValueError(f"M+ CSV and JSON disagree on {field} of {k}")
    if clean(entry["title"].get("zh-hant")) != clean(row["titleTC"]):
        raise ValueError("M+ titles disagree on " + k)
    start, end = int(row["beginDate"]), int(row["endDate"])
    if ([int(entry[a]) for a in ("beginDate", "endDate")] != [start, end] or not 1850 <= start <= end <= 2026):
        raise ValueError("Check M+ dates on " + k)
    values = dimensions(row, entry)
    roles = []
    for num, role, credit in zip(json.loads(row["constituents"]), json.loads(row["constituentsRole"]),
                                 entry["constituents"], strict=True):
        a = authors[str(num)]
        if (credit["id"] != num or credit["role"]["en"] != role or a["publicAccess"] != "true"
                or not a["name"] or role not in ROLES | {"Commissioned by"}):
            raise ValueError("Check M+ constituent or role on " + k)
        roles.append((clean(a["name"]), role, num))
    check_page(row, pages(k, url), roles)
    makers = [person(name, role, authority=f"{REPO}/blob/{REVISION}/" + resource("constituents", num))
              for name, role, num in roles if role in ROLES and not name.startswith("Unknown (")]
    terms = type_terms(dict(title=title, object_type=title, part_types=[], alternative_titles=[],
                           keywords=[], museum="MPLUS"))
    kind = primary_type(terms)
    if local := clean(row["titleTC"]):
        title += " · " + local
    return dict(id="MPLUS-" + k, museum="MPLUS", institution=INSTITUTION, source_id=k,
                accession=accession, title=title, type_en=kind, type=TYPES[kind], makers=makers,
                dating=clean(row["displayDate"]), year_from=start, year_to=end,
                date_source="M+ · beginDate / endDate · can span design and manufacture",
                medium=clean(row["medium"]), credit_line=clean(row["creditLine"]), **values,
                measurement_source="M+ · dimensionDetails · overall H × W × D, checked against museum page",
                measurement_text=clean(row["dimension"]), seat_height_cm=None, seat_height_label=None,
                museum_url=url, record_url=f"{REPO}/blob/{REVISION}/" + resource("objects", k))


def records(archive, links, pages):
    """Read only the pinned CSVs and explicitly selected object JSONs, never extract files."""
    want = {resource("objects", key) for key in links} | {"objects.csv", "constituents.csv"}
    prefix = f"collection-data-{REVISION}/"
    files, authorities = {}, set()
    with tarfile.open(archive, "r:gz") as data:
        for item in data:
            name = item.name.removeprefix(prefix)
            if item.name.startswith(prefix + "constituents_JSON/") and item.isfile():
                authorities.add(name)
            if name not in want:
                continue
            if not item.name.startswith(prefix) or name in files or not item.isfile() or item.size > 20 << 20:
                raise ValueError("Unexpected M+ archive member " + name)
            files[name] = data.extractfile(item).read()
    if (files.keys() != want or digest(files["objects.csv"]) != OBJECTS or digest(files["constituents.csv"]) != AUTHORS):
        raise ValueError("Check the M+ source edition")
    artists = by_id(csv.DictReader(io.StringIO(files["constituents.csv"].decode("utf-8-sig"))))
    objects = csv.DictReader(io.StringIO(files["objects.csv"].decode("utf-8-sig")))
    selected = by_id(r for r in objects if r["id"] in links)
    if not selected or selected.keys() != links.keys():
        raise ValueError("Missing M+ objects")
    rows = [observation(selected[k], json.loads(files[resource("objects", k)]), artists, pages, links[k])
            for k in sorted(links)]
    for row in rows:
        for artist in row["makers"]:
            if artist["authority"].removeprefix(f"{REPO}/blob/{REVISION}/") not in authorities:
                raise ValueError("Missing M+ constituent record for " + row["id"])
    return rows


def refresh(key, url):
    import requests
    time.sleep(1.5)
    response = requests.get(url, headers={"User-Agent": "STOLAR-catalogue/2 (+https://github.com/lukketsvane/stolar-db)"},
                            timeout=(10, 40))
    response.raise_for_status()
    if response.url != url:
        raise ValueError("Moved M+ object " + key)
    return response.content.decode("utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="The versioned GitHub tar.gz collection archive")
    parser.add_argument("output", type=Path)
    parser.add_argument("--cached", type=Path, help="Existing museum pages named <object ID>.html")
    args = parser.parse_args()

    def page(key, url):
        return (args.cached / f"{key}.html").read_text(encoding="utf8") if args.cached else refresh(key, url)

    rows = records(args.archive, read_json(LINKS), page)
    if args.output.exists():
        if rows != list(read_rows(args.output)):
            raise ValueError("Changed M+ evidence. Compare with a new output before publishing.")
    else:
        write_rows(args.output, rows)
    print(len(rows), "M+ records,", sum(len(r["makers"]) for r in rows), "credits")


if __name__ == "__main__":
    main()
