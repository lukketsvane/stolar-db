"""Select CC0 catalogue facts from the 21 December 2026 Smithsonian export.

The file index pins all 512 JSONL partitions for NMAH and NMAAHC. The
archives themselves, narrative text and photo references are not included.
"""
import argparse
import gzip
import json
import re
from collections import Counter
from pathlib import Path

from .. import catalogue, sources, unit_pairs
from ..common import FACTS, by_id, digest, read_rows, write_rows
from ..seating import TYPES
from .catalogue import PHOTO_ONLY, metadata

BASE = "https://smithsonian-open-access.s3.amazonaws.com/metadata/edan/"
UPSTREAM = "https://registry.opendata.aws/smithsonian-open-access/"
INDEX = FACTS / "hub" / "smithsonian-files.jsonl.gz"
SNAPSHOT = FACTS / "hub" / "smithsonian.jsonl.gz"
EXCLUDE = re.compile(r"wheelchair|chair base|base, chair|doll|miniatu|dental|chamber|barber|finial|"
                     r"fork, chair|stool, base|manicurist|hairdresser|headresser|shampoo|"
                     r"(?<!\w)chairs\b|set of|pair of|footstool|chair parts?", re.I)
REVIEW = {
    "NMAH-311978": "possible_packing_dimensions", "NMAH-1053356": "possible_packing_dimensions",
    "NMAH-312885": "ambiguous_month_or_year", "NMAH-661057": "uncertain_date",
    "NMAH-311262": "uncertain_scale", "NMAH-1193421": "uncertain_width",
    "NMAAHC-2022.82.1a-e": "frame_not_chair", "NMAAHC-2022.67": "parts_only",
    "NMAAHC-2014.97.1": "missing_depth_label",
}


def scan(root):
    """Read local copies of <unit>/<partition>.txt or .txt.gz, in release order."""
    files = list(read_rows(INDEX))
    expected = {(unit, f"{n:02x}") for unit in ("nmah", "nmaahc") for n in range(256)}
    if len(files) != len(expected) or {(r["unit"], r["name"]) for r in files} != expected:
        raise ValueError("Invalid Smithsonian file list")
    for record in files:
        path = root / record["unit"] / (record["name"] + ".txt")
        data = path.read_bytes() if path.exists() else gzip.decompress(path.with_suffix(".txt.gz").read_bytes())
        if digest(data) != record["sha256"] or data.count(b"\n") + (not data.endswith(b"\n")) != record["lines"]:
            raise ValueError("Unexpected Smithsonian partition: " + str(path))
        for line in data.splitlines():
            lower = line.lower()
            if not any(word in lower for word in (b"chair", b"stool", b"tabouret", b"sgabello",
                                                  b"fauteuil", b"berg", b"throne")):
                continue
            obj = json.loads(line)
            if obj["unitCode"].lower() != record["unit"]:
                raise ValueError("Unexpected Smithsonian unit")
            names = obj["content"].get("freetext", {}).get("objectType", [])
            if any(re.search(r"chair|stool|tabouret|sgabello|fauteuil|berg.re|throne", a["content"], re.I)
                   for a in names):
                yield obj


def dates(text):
    # An unbounded date cannot become an exact year, and both ends of
    # a printed range of decades belong in the searchable interval.
    if match := re.fullmatch(r"(\d{4}) or later", text, re.I):
        return int(match[1]), None
    if match := re.fullmatch(r"(?:ca\.? )?(\d{4})s?\s*[-–]\s*(\d{3}0)s", text, re.I):
        return int(match[1]), int(match[2]) + 9
    return sources.date_label(text)


def measurement(row):
    """Choose one in-use caption, excluding folded and component measurements from scaling."""
    labels = (row["measurement_text"] or "").split(" | ")
    if row["museum"] == "NMAH":
        options = [s for s in labels if re.match(r"^overall(?:, expanded|, chair| approximate)?:", s, re.I)
                   and unit_pairs.read_pair(s)]
        if len(options) != 1 or any(s.lower().startswith("average spatial:") for s in labels):
            return None
        label = options[0]
        basis = "expanded" if label.lower().startswith("overall, expanded:") else "overall"
    else:
        label = labels[0]
        if not re.match(r"^(?:H *[×x] *W *[×x] *D(?: \((?:Overall|Chair|2022\.53\.2\.[12])\))?:|"
                        r"Overall with Weight:|\d+[^:]*$)", label, re.I):
            return None
        basis = "H × W × D" if label.startswith("H ") else "overall"
    dimensions = sources.smithsonian_dimensions(label, "Smithsonian · physicalDescription · " + basis + " · paired units")
    test = unit_pairs.compare(dict(museum=row["museum"], **dimensions))
    if len(test) != 3 or any(d["status"] != "consistent" for d in test):
        return None
    # Retain secondary captions for explicitly labelled cushions when
    # available. Never let a folded state determine the object's scale.
    if row["museum"] == "NMAAHC":
        dimensions["measurement_text"] = row["measurement_text"]
    return dimensions


def consider(obj, prior_ids, prior_numbers):
    ds = obj["content"]["descriptiveNonRepeating"]
    if ds["record_ID"] in prior_ids:
        return "already_reviewed"
    if ds["unit_code"].lower() not in {"nmah", "nmaahc"} or ds.get("metadata_usage", {}).get("access") != "CC0":
        return "out_of_scope"
    source = sources.smithsonian(obj, metadata_only=True)
    if not source:
        return "out_of_scope"
    if (source["museum"], source["accession"].casefold()) in prior_numbers:
        return "already_reviewed"
    if source["id"] in REVIEW:
        return REVIEW[source["id"]]
    if (EXCLUDE.search(source["title"]) or
            (source["museum"] == "NMAH" and EXCLUDE.search(source["object_type"]))):
        return "out_of_scope"
    dimensions = measurement(source)
    if not dimensions:
        return "no_single_verified_measurement"
    source.update(dimensions)
    source["title"] = re.sub(r"</?i>", "", source["title"], flags=re.I)
    source["year_from"], source["year_to"] = dates(source["dating"])
    row = catalogue.normalize(source)
    # A drummer's throne is an adjustable stool. Keep the museum's title.
    if row["id"] == "NMAH-608258":
        if "Drummer's Throne" not in row["title"]:
            raise ValueError("Review the classification of NMAH-608258")
        row.update(type_en="stool", type=TYPES["stool"])
    issues = set(catalogue.reasons(row)) - PHOTO_ONLY - {"missing_image_credit"}
    if issues:
        return "missing_or_inconsistent_facts"
    return metadata(row, paired=True)


def select(objects):
    prior = [r for r in read_rows(FACTS / "observations.jsonl.gz") if r["museum"] in {"NMAH", "NMAAHC"}]
    ids = {r["source_id"] for r in prior}
    numbers = {(r["museum"], r["accession"].casefold()) for r in prior}
    output, omitted = [], Counter()
    for obj in objects:
        result = consider(obj, ids, numbers)
        if isinstance(result, str):
            omitted[result] += 1
        else:
            output.append(result)
    by_id(output)
    return sorted(output, key=lambda r: r["id"]), dict(sorted(omitted.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Folder containing the nmah/ and nmaahc/ partitions")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows, omitted = select(scan(args.root))
    if args.output.exists():
        if list(read_rows(args.output)) != rows:
            raise ValueError("Different Smithsonian selection")
    else:
        write_rows(args.output, rows)
    print(len(rows), "Smithsonian objects", Counter(r["museum"] for r in rows), omitted)


if __name__ == "__main__":
    main()
