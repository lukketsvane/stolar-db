"""Art Institute of Chicago furniture from the 27 December 2026 API export.

Read the official archive as a stream. Never extract it or run anything from
it. Retain only selected CC0 metadata, no descriptions or photography.
"""
import argparse
import json
import re
import tarfile
from collections import Counter
from pathlib import Path

from ..common import FACTS, MUSEUMS, by_id, clean, hashfile, read_rows, write_rows
from ..measurements import AXES, TRIPLE
from ..seating import TYPES, primary_type, type_terms
from ..sources import CC0, person, qualifier
from ..unit_pairs import compare

ARCHIVE = "https://artic-api-data.s3.amazonaws.com/artic-api-data.tar.bz2"
DIGEST = "049ba1338cc1ed5773c9e30bceaa7004132b89437a992242b1ee9793de0f5a5f"
SNAPSHOT = FACTS / "hub" / "chicago.jsonl.gz"
TARGET = re.compile(r"chair\b|stool\b|fauteuil|tabouret|sedia\b|\bstuhl|seat\b|sgabello|hocker\b|sessel\b|chairs?\s*\(", re.I)
EXCLUDE = re.compile(r"footstool|booklet|sketch|presentation drawing|table\b|ottoman|tête-à-tête|"
                     r"mold for|prototype shell|"
                     r"\b(?:pair of|set of|bench|chaise longue|wheelchair|miniature)\b", re.I)
# The two original Chicago records already have separately licensed models.
PRIOR = {7716: "1958.199", 183077: "2004.476"}
REVIEW = {
    120078: "uncertain_width", 148333: "uncertain_width", 239013: "uncertain_axes",
    201440: "uncertain_height", 201581: "same_as_unrelated_tube_chair", 201427: "same_as_unrelated_monza_chair",
    239017: "multipart_accession",
}
# Some artist_display credits shorten a name or invert an authority heading.
# Do not silently strip the uncertainty because the two names differ.
QUALIFIED = {
    33079: (43858, "Attributed to"), 49214: (57698, "Possibly by"),
    125662: (44271, "Attributed to"), 179972: (52383, "Attributed to"),
    276010: (100551, "Design attributed to"), 197723: (31339, "Attributed to"),
    197724: (31339, "Attributed to"),
}


def candidate(row):
    return row.get("artwork_type_title") in {"Furniture", "Design"} and TARGET.search(row.get("title") or "")


def extract(archive):
    if hashfile(archive) != DIGEST:
        raise ValueError("Different Chicago export. Review the new edition first.")
    agents, works = {}, {}
    with tarfile.open(archive, "r|bz2") as source:
        for entry in source:
            m = re.fullmatch(r"artic-api-data/json/(artworks|agents)/(\d+)\.json", entry.name)
            if not m or not entry.isfile():
                continue
            if entry.size > 32 << 20:
                raise ValueError("Unexpected Chicago record size")
            row = json.load(source.extractfile(entry))
            key = int(m[2])
            if row["id"] != key:
                raise ValueError("Wrong Chicago identifier")
            if m[1] == "agents":
                agents[key] = row["title"]
            elif candidate(row):
                if key in works:
                    raise ValueError("Repeated Chicago record")
                works[key] = row
    return works.values(), agents


def consider(row):
    key = row["id"]
    if key in PRIOR:
        if row["main_reference_number"] != PRIOR[key]:
            raise ValueError("Changed Chicago accession")
        return "already_present"
    if key in REVIEW:
        return REVIEW[key]
    if (row["api_model"] != "artworks" or row["api_link"] != f"https://api.artic.edu/api/v1/artworks/{key}"
            or CC0 not in row["license_links"] or "All other data in this response is licensed under a "
            "Creative Commons Zero (CC0)" not in row["license_text"]):
        raise ValueError("Check Chicago identity or rights")
    if EXCLUDE.search(row["title"]):
        return "outside_scope"
    if not re.match(r"^\d{4}\.\d", row.get("main_reference_number") or ""):
        return "no_accession"
    if not all(row.get(k) for k in ("date_display", "date_start", "date_end", "main_reference_number",
                                   "medium_display", "dimensions")) or not row["date_start"] <= row["date_end"] <= 2026:
        return "missing_facts"
    text, details = clean(row["dimensions"]), row.get("dimensions_detail") or []
    if len(details) != 1 or len(TRIPLE.findall(text)) != 1 or not TRIPLE.match(text):
        return "no_unique_metric_triple"
    detail = details[0]
    values = tuple(float(s.replace(",", ".")) for s in TRIPLE.match(text).groups())
    if (detail.get("clarification") not in (None, "Chair") or detail.get("diameter")
            or re.search(r"seat|box|folded|stored|cushion|packaged", text, re.I)
            or any(not 20 <= n <= 210 or int(n) != detail[axis] for axis, n in zip(AXES, values, strict=True))):
        return "partial_or_uncertain_axes"
    dims = {axis + "_cm": n for axis, n in zip(AXES, values, strict=True)}
    checks = compare(dict(museum="AIC", measurement_text=text, **dims))
    if len(checks) != 3 or any(c["status"] != "consistent" for c in checks):
        return "unverified_unit_pair"
    return dict(dims, dimension_checks=checks)


def observation(row, agents, dims):
    key = row["id"]
    title = clean(row["title"])
    kind = primary_type(type_terms(dict(title=title, object_type=title, part_types=[], alternative_titles=[],
                                       keywords=[], museum="AIC")))
    credits = []
    for code, name in zip(row["artist_ids"], row["artist_titles"], strict=True):
        if agents.get(code) != name:
            raise ValueError(f"Unverified Chicago authority on artwork {key}")
        if name.casefold() in {"artist unknown", "unknown"}:
            continue
        line = next((s for s in (row.get("artist_display") or "").splitlines() if name in s), "")
        prefix = clean(line.split(name)[0]) if line else ""
        note = qualifier(prefix)
        role = {"designed by": "design", "made by": "maker", "manufactured by": "manufacturer"}.get(prefix.lower())
        if key in QUALIFIED:
            expected, label = QUALIFIED[key]
            if code != expected or not row["artist_display"].startswith(label + " "):
                raise ValueError(f"Check attribution of Chicago object {key}")
            note = "Possibly" if label == "Possibly by" else "Attributed to"
            if label.startswith("Design"):
                role = "design"
        credits.append(person(name, role, authority=f"https://api.artic.edu/api/v1/agents/{code}", qualifier=note))
    return dict(id=f"AIC-{key}", museum="AIC", institution=MUSEUMS["AIC"], source_id=str(key),
                accession=clean(row["main_reference_number"]), title=title, type_en=kind, type=TYPES[kind],
                dating=clean(row["date_display"]), year_from=row["date_start"], year_to=row["date_end"],
                date_source="AIC · date_start / date_end", makers=credits, medium=clean(row["medium_display"]),
                credit_line=clean(row["credit_line"]) or None, **dims, seat_height_cm=None, seat_height_label=None,
                measurement_source="AIC · dimensions · dimensions_detail and inches checked",
                measurement_text=clean(row["dimensions"]), record_url=row["api_link"],
                museum_url=f"https://www.artic.edu/artworks/{key}")


def select(works, agents):
    rows, excluded = [], Counter()
    for row in works:
        if not candidate(row):
            continue
        result = consider(row)
        if isinstance(result, str):
            excluded[result] += 1
        else:
            rows.append(observation(row, agents, result))
    by_id(rows)
    if len({r["accession"].casefold() for r in rows}) != len(rows):
        raise ValueError("Repeated Chicago accession")
    return sorted(rows, key=lambda r: r["id"]), dict(sorted(excluded.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows, excluded = select(*extract(args.archive))
    if args.output.exists():
        if list(read_rows(args.output)) != rows:
            raise ValueError("Different Chicago selection")
    else:
        write_rows(args.output, rows)
    print(len(rows), "Chicago objects", excluded)


if __name__ == "__main__":
    main()
