"""Catalogued seats in Cooper Hewitt's 13 November 2015 CC0 metadata release.

Resolve the current museum links through the museum's TMS numbers. The
record link identifies the exact historical JSON file. Only individually
numbered objects with explicit height, width and depth are eligible.
"""
import argparse
import json
import re
import tarfile
from collections import Counter
from pathlib import Path

from ..catalogue import OTHER
from ..common import FACTS, MUSEUMS, by_id, clean, hashfile, read_rows, write_rows
from ..seating import TYPES, primary_type, type_terms
from ..sources import date_label, person
from ..unit_pairs import DUAL, compare, read_pair

REVISION = "4272b8fa73697845507ff40cafeb19310218c896"
ARCHIVE = "https://codeload.github.com/cooperhewitt/collection/tar.gz/" + REVISION
DIGEST = "e4f8f659c73e8d09176ac38d4714f25ddacb47047932d66811fc95077c9bb159"
UPSTREAM = "https://github.com/cooperhewitt/collection/tree/" + REVISION
SNAPSHOT = FACTS / "hub" / "cooper.jsonl.gz"
HWD = re.compile(r"^H\s*[x×]\s*W\s*[x×]\s*D\s*:\s*", re.I)
KINDS = {"chair", "armchair", "stool", "side chair", "rocking chair", "lounge chair", "folding stool",
         "stacking side chair", "child's chair", "dining chair", "swivel chair", "office chair",
         "rocking stool", "adjustable stool"}
ROLES = {"Designer", "Manufacturer", "Co-Designer", "Maker", "Inventor", "Producer", "Fabricator",
         "Artist", "Textile Artist", "Metal Worker", "Design Director", "Design Team member"}
QUALIFIED = {"Attributed to", "After"}
# 97.8 cm deep despite a circular seat, and 115.5 cm wide for a narrow
# single-seat frame. The inch conversions agree but cannot verify the axes.
REVIEW = {"2013-50-46": "uncertain_depth", "1992-31-1": "uncertain_width"}


def object_path(key):
    if not re.fullmatch(r"\d{8}", key):
        raise ValueError("Unexpected Cooper Hewitt identifier")
    return f"objects/{key[:3]}/{key[3:6]}/{key[6:]}/{key}.json"


def extract(path):
    if hashfile(path) != DIGEST:
        raise ValueError("Unexpected Cooper Hewitt archive")
    prefix = "collection-" + REVISION + "/"
    with tarfile.open(path, "r|gz") as archive:
        for entry in archive:
            if not entry.isfile() or not entry.name.startswith(prefix + "objects/"):
                continue
            if not re.fullmatch(r"objects/[\d/]+\.json", entry.name[len(prefix):]):
                continue
            if entry.size > 16 << 20:
                raise ValueError("Unexpectedly large Cooper Hewitt object")
            row = json.load(archive.extractfile(entry))
            if isinstance(row.get("type"), str) and row["type"].lower() in KINDS:
                if entry.name != prefix + object_path(row["id"]):
                    raise ValueError("Mismatched Cooper Hewitt path")
                yield row


def museum_link(row):
    if not re.fullmatch(r"[1-9]\d*", row["tms:id"]):
        raise ValueError("Unexpected Cooper Hewitt TMS number")
    return "https://collection.cooperhewitt.org/view/objects/asitem/id/" + row["tms:id"]


def years(row):
    label = clean(row["date"])
    lower, upper = row["year_start"], row["year_end"]
    if label.isdigit() and lower and upper and not lower <= int(label) <= upper:
        return None
    # When two events are dated separately use the example's production
    # date, preserving both dates in the public dating string.
    match = re.search(r"(?:manufactured|produced)\s+(.+)$", label)
    if match:
        return *date_label(match[1]), "Cooper Hewitt 2015 · production date"
    if lower and upper:
        return lower, upper, "Cooper Hewitt 2015 · year_start / year_end"
    if re.fullmatch(r"(?:ca\. )?\d{4}(?:–(?:\d{4}|\d{2}))?", label):
        return *date_label(label), "Cooper Hewitt 2015 · date"
    return None


def consider(row):
    if row.get("accession_number") in REVIEW:
        return REVIEW[row["accession_number"]]
    if (not isinstance(row.get("type"), str) or row["type"].lower() not in KINDS or row["department_id"] != "35347497"
            or row["is_loan_object"] != 0 or not re.fullmatch(r"\d{4}-\d+-\d+", row["accession_number"] or "")
            or OTHER.search(row["title"] or "")):
        return "outside_scope"
    if not row["date"] or not clean(row["medium"]) or not years(row):
        return "insufficient_or_conflicting_facts"
    text = row["dimensions"] or ""
    prefix = HWD.match(text)
    match = DUAL.match(text, prefix.end()) if prefix else None
    if not match or text[match.end():].strip() != ")":
        return "not_one_labelled_triple"
    values = tuple(float(s.replace(",", ".")) for s in read_pair(text)[1])
    if not all(20 <= value <= 210 for value in values):
        return "outside_scale"
    dims = dict(zip(("height_cm", "width_cm", "depth_cm"), values, strict=True))
    checks = compare(dict(museum="CH", measurement_text=text, **dims))
    if len(checks) != 3 or any(test["status"] != "consistent" for test in checks):
        return "unverified_units"
    return dict(**dims, dimension_checks=checks)


def observation(row, dims):
    key, accession = row["id"], row["accession_number"]
    title, date = clean(row["title"]), clean(row["date"])
    if not title.endswith(", " + date):
        raise ValueError("Review the Cooper Hewitt title and date")
    title = title.removesuffix(", " + date)
    # A museum-generated title can append "Chair" to a design name that
    # already ends with "Chair". Keep the spelling of the name itself.
    title = re.sub(r"\b(chair|stool) \1$", r"\1", title, flags=re.I)
    kind = primary_type(type_terms(dict(title=title, object_type=row["type"], part_types=[],
                                       alternative_titles=[], keywords=[], museum="CH")))
    start, end, source = years(row)
    makers = []
    for participant in row["participants"]:
        role = participant["role_name"]
        if role not in ROLES | QUALIFIED:
            continue
        authority = participant["person_id"]
        if (not re.fullmatch(r"\d+", authority)
                or participant["person_url"] != f"https://collection.cooperhewitt.org/people/{authority}/"):
            raise ValueError("Unexpected Cooper Hewitt creator identifier")
        makers.append(person(participant["person_name"], role if role in ROLES else None,
                             authority=authority, qualifier=role if role in QUALIFIED else None))
    return dict(id="CH-" + accession, source_id=key, museum="CH", institution=MUSEUMS["CH"],
                accession=accession, title=title, type_en=kind, type=TYPES[kind],
                dating=date, date_source=source, year_from=start, year_to=end, makers=makers,
                medium=clean(row["medium"]), credit_line=clean(row["creditline"]) or None, **dims,
                measurement_text=clean(row["dimensions"]),
                measurement_source="Cooper Hewitt 2015 · H × W × D · paired units",
                seat_height_cm=None, seat_height_label=None, museum_url=museum_link(row),
                record_url=f"https://raw.githubusercontent.com/cooperhewitt/collection/{REVISION}/" + object_path(key))


def select(records):
    prior = {r["accession"].casefold(): r for r in read_rows(FACTS / "observations.jsonl.gz") if r["museum"] == "CH"}
    urls = {r["museum_url"] for r in prior.values()}
    rows, reasons = [], Counter()
    for record in records:
        old = prior.get((record["accession_number"] or "").casefold())
        if old:
            if museum_link(record) != old["museum_url"]:
                raise ValueError("Conflicting TMS identifiers for " + old["accession"])
            reasons["already_reviewed"] += 1
            continue
        values = consider(record)
        if isinstance(values, str):
            reasons[values] += 1
        else:
            if museum_link(record) in urls:
                raise ValueError("Duplicate Cooper Hewitt TMS object")
            urls.add(museum_link(record))
            rows.append(observation(record, values))
    by_id(rows)
    return sorted(rows, key=lambda row: row["id"]), dict(sorted(reasons.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows, reasons = select(extract(args.archive))
    if args.output.exists():
        if list(read_rows(args.output)) != rows:
            raise ValueError("Different Cooper Hewitt selection")
    else:
        write_rows(args.output, rows)
    print(f"{len(rows)} Cooper Hewitt records", reasons)


if __name__ == "__main__":
    main()
