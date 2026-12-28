"""Reconcile a reviewed set of seats in the Science Museum Group's open data.

Only title, made, maker and details fields enter the register. Keep the export's
millimetres alongside named imperial values. Descriptions and media are excluded.
"""

import argparse
import json
import re
import time
from collections import Counter
from fractions import Fraction
from html import unescape
from pathlib import Path
from zipfile import ZipFile

from .. import unit_pairs
from ..common import FACTS, by_id, clean, hashfile, read_rows, write_rows
from ..inputs import read_json
from ..seating import TYPES
from ..sources import person

INSTITUTION = "Science Museum Group"
UPSTREAM = "https://coimages.sciencemuseumgroup.org.uk/datasets/index.html"
ARCHIVE = UPSTREAM.rsplit("/", 1)[0] + "/smg_object_records_all_09_04_2025.json.zip"
MEMBER = "smg_object_records_09_04_2025.json"
DIGEST = "6f341be6c67df59caf8d348edb7709dce6e65dbe43fd936aedca7b423b731fa0"
WEBSITE = "https://collection.sciencemuseumgroup.org.uk"
CREDIT = "© The Board of Trustees of the Science Museum · " + WEBSITE
SNAPSHOT = FACTS / "hub" / "science.jsonl.gz"
SELECTION = FACTS / "hub" / "science-selection.json"
AXES = ("height", "width", "depth")
OVERALL = re.compile(r"[Oo]verall: (\d+) mm x (\d+) mm x (\d+) mm,(?: [\d.]+ ?kg)?")


def records(stream):
    """Split only at top-level record boundaries in the pinned, indented JSON."""
    if stream.read(2) != b"[\n":
        raise ValueError("Unexpected SMG start of array")
    buf = b""
    while block := stream.read(2 << 20):
        pieces = (buf + block).split(b"\n  },\n")
        buf = pieces.pop()
        for item in pieces:
            yield item + b"\n  }"
    if not buf.rstrip().endswith(b"]"):
        raise ValueError("Truncated SMG export")
    yield buf.rstrip()[:-1].strip()


def read_archive(archive, selection):
    """Check primary accessions across the complete archive without extracting 4.7 GB."""
    if hashfile(archive) != DIGEST:
        raise ValueError("Expected the SMG object export of 9 April 2025")
    identifiers = {v["accession"] for v in selection.values()}
    if len(identifiers) != len(selection) or not selection:
        raise ValueError("Expected unique SMG accessions")
    counts, found = Counter(), {}
    total = 0
    with ZipFile(archive) as source, source.open(MEMBER) as stream:
        for raw in records(stream):
            total += 1
            row = json.loads(raw)
            numbers = [a.get("value") for a in row.get("identifier", [])
                       if a.get("type") == "accession number" and a.get("primary")]
            counts.update(n for n in numbers if n in identifiers)
            key = row["@admin"].get("uid")
            if key in selection:
                if key in found or numbers != [selection[key]["accession"]] or not re.fullmatch(r"co\d+", key):
                    raise ValueError("Inconsistent SMG identity on " + key)
                found[key] = row
    if total != 424565 or found.keys() != selection.keys() or any(counts[n] != 1 for n in identifiers):
        raise ValueError("Check missing or repeated SMG accessions")
    return found


def dimensions(data):
    # A redundant empty field can precede the weight on the public display.
    label = clean(data["display"]).replace(", , ", ", ")
    displayed = OVERALL.fullmatch(label)
    entries = data["dimensions"]
    primary = [e["value"] for e in entries if e.get("type") == "catalogue dimensions" and e.get("primary")]
    if not displayed or primary != [label] or data["count"] != "1":
        raise ValueError("Expected one overall SMG dimension triple")
    metric, inches, unnamed = {}, {}, []
    for entry in entries:
        axis, unit, value = entry.get("dimension"), entry.get("units"), entry["value"]
        if unit == "mm" and not axis:
            unnamed.append(float(value))
        elif axis in AXES:
            if unit not in {"mm", "in"}:
                raise ValueError("Unexpected SMG unit")
            dest = metric if unit == "mm" else inches
            if axis in dest:
                raise ValueError("Repeated SMG axis")
            dest[axis] = value
        elif unit in {"mm", "in"}:
            raise ValueError("Unexpected additional SMG dimension")
    if (set(metric) != set(AXES) or set(inches) != set(AXES)
            or tuple(metric[a] for a in AXES) != displayed.groups()
            or set(unnamed) - {float(x) for x in metric.values()}):
        raise ValueError("SMG named measurements and overall dimensions disagree")
    cm = {}
    for axis in AXES:
        mm = int(metric[axis])
        source = inches[axis]
        if not re.fullmatch(r"\d+(?: \d+/[1-9]\d*)?", source):
            raise ValueError("Expected an SMG inch value")
        number = sum(Fraction(token) for token in source.split())
        # Inches are rounded to 1/16 in. The largest allowable error is 25.4/32 mm.
        if abs(number * Fraction(254, 10) - mm) > Fraction(254, 320) or not 200 <= mm <= 2100:
            raise ValueError("Check SMG inch and millimetre values on " + axis)
        cm[axis + "_cm"] = mm / 10
    pairs = ", ".join(f"{a.title()} {cm[a + '_cm']:g} cm ({inches[a]} in)" for a in AXES)
    result = dict(**cm, measurement_text=label + " | " + pairs,
                  measurement_source="SMG · overall (mm) / named axes in cm from mm and original inches")
    checks = unit_pairs.compare(dict(museum="SMG", **result))
    if len(checks) != 3 or any(c["status"] != "consistent" for c in checks):
        raise ValueError("SMG unit comparison failed")
    return result


def dates(entries):
    main, = (e for e in entries if e.get("source") == "catalogue")
    label = main["value"]
    m = re.fullmatch(r"(?:circa )?(\d{4})(?:-(\d{4}))?", label)
    if not m or any(d["value"] != label for d in entries):
        raise ValueError("Check SMG date labels")
    start, end = m[1], m[2] or m[1]
    # The search index widens some circa ranges. Use the public label and the
    # corresponding event dates instead of extending it five years each way.
    if not 1450 <= int(start) <= int(end) <= 2026 or not any(
            (d["from"], d["to"]) == (start, end) for d in entries):
        raise ValueError("Check SMG dating")
    return dict(dating=label, year_from=int(start), year_to=int(end), date_source="SMG · creation / date")


def credits(authors, page):
    result = []
    for entry in authors:
        # Unlinked catalogue names can be commissioners, owners or compound labels.
        if entry["@entity"] != "reference":
            continue
        name, key = clean(entry["summary"]["title"]), entry["@admin"]["uid"]
        if not re.fullmatch(r"cp\d+", key) or not name:
            raise ValueError("Check SMG creator identity")
        url = WEBSITE + "/people/" + key
        for label in entry["@link"]["role"]:
            role = clean(label["value"])
            if (role not in {"designer", "maker"} or not re.search(
                    rf'<dt>{role}:</dt>\s*<dd[^>]*>\s*<a href="{re.escape(url)}">{re.escape(name)}</a>',
                    unescape(page))):
                raise ValueError("Check SMG creator on " + key)
            result.append(person(name, role, authority=url))
    return result


def public_evidence(page, key):
    for text in re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S):
        doc = json.loads(text)
        if (doc.get("@type") == "Thing" and doc.get("@id", "").startswith(WEBSITE + "/objects/" + key + "/")
                and doc["@id"] == doc.get("url")):
            return doc
    raise ValueError("Missing SMG public object " + key)


def observation(row, spec, page):
    key = row["@admin"]["uid"]
    name, = (e["value"] for e in row["name"] if e.get("primary") and e["type"] == "catalogue name")
    title, label = clean(row["summary"]["title"]), spec["type_en"]
    if (name != spec["object_name"] or label not in TYPES or not re.search("chair|stool", title, re.I)
            or re.search(r"rail chair|sleeper|wheelchair|commode|pushchair|dental|exercise", name + " " + title, re.I)):
        raise ValueError("Check SMG object type on " + key)
    material = ", ".join(clean(m["value"]) for m in row["material"]
                         if m["type"] == "catalogue materials" and m["value"] != "complete")
    made = dates(row["creation"]["date"])
    dims = dimensions(row["measurements"])
    evidence = public_evidence(page, key)
    expected = dict(name=title, identifier=spec["accession"], dateCreated=made["dating"], material=material)
    if (not material or any(evidence.get(field) != value for field, value in expected.items())
            or row["measurements"]["display"] not in unescape(page)):
        raise ValueError("Archive and live SMG page disagree on " + key)
    return dict(id="SMG-" + key, institution=INSTITUTION, museum="SMG", source_id=key, accession=spec["accession"],
                title=title, type_en=label, type=TYPES[label], **made, medium=material, **dims,
                makers=credits(row["creation"].get("maker", []), page), credit_line=CREDIT,
                seat_height_cm=None, seat_height_label=None, museum_url=WEBSITE + "/objects/" + key, record_url=UPSTREAM)


def refresh(key):
    import requests
    time.sleep(1.5)
    url = WEBSITE + "/objects/" + key
    response = requests.get(url, headers={"User-Agent": "STOLAR-catalogue/2 (+https://github.com/lukketsvane/stolar-db)"},
                            timeout=(10, 40))
    response.raise_for_status()
    if response.url != url:
        raise ValueError("Moved SMG record " + key)
    return response.content.decode("utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cached", type=Path, help="Existing public SMG pages named <uid>.html")
    args = parser.parse_args()
    selection = read_json(SELECTION)
    result = []
    for key, raw in sorted(read_archive(args.archive, selection).items()):
        page = (args.cached / (key + ".html")).read_text(encoding="utf8") if args.cached else refresh(key)
        result.append(observation(raw, selection[key], page))
    by_id(result)
    if args.output.exists():
        if list(read_rows(args.output)) != result:
            raise ValueError("SMG records have changed. Compare with a new output first.")
    else:
        write_rows(args.output, result)
    print(len(result), "Science Museum Group records,", sum(len(r["makers"]) for r in result), "credits")


if __name__ == "__main__":
    main()
