"""Furniture in the Cleveland Museum of Art's CC0 metadata export.

The permission for metadata is independent of the status of the artwork.
Do not ingest media, captions, biographies or free-text descriptions.
"""

import json
import re
from collections import Counter

from .. import catalogue, sources, unit_pairs
from ..common import FACTS, by_id, clean, hashfile, read_rows
from ..measurements import AXES
from .catalogue import PHOTO_ONLY, metadata

REVISION = "b71b24926e00e43beaca17744fe430a7b7897237"
UPSTREAM = "https://github.com/ClevelandMuseumArt/openaccess/tree/" + REVISION
ARCHIVE = "https://media.githubusercontent.com/media/ClevelandMuseumArt/openaccess/" + REVISION + "/data.json"
DIGEST = "77d38eeb6f7212c44eecdca5c6dfaadd4e91ba2c5262fc498c0af55e452f78a3"
SNAPSHOT = FACTS / "hub" / "cleveland.jsonl.gz"
API = "https://openaccess-api.clevelandart.org/api/artworks/"
TARGET = re.compile(r"chair|stool|throne|tabouret|fauteuil|sgabello|sedia\b", re.I)
EXCLUDE = re.compile(r"pair of|set of|footstool|chairs|part of|stools| and |bed leg", re.I)
FIELDS = ("id", "accession_number", "title", "type", "url", "creditline", "technique",
          "creation_date", "creation_date_earliest", "creation_date_latest", "dimensions", "measurements")


def furniture(archive):
    """Read one record at a time in the checked, indented JSON edition."""
    if hashfile(archive) != DIGEST:
        raise ValueError("Different Cleveland Open Access catalogue")
    count = 0
    with archive.open("rb") as stream:
        data = bytearray()
        for line in stream:
            if line.startswith(b"  {"):
                data.clear()
            data.extend(line)
            if line.startswith(b"  }"):
                count += 1
                if b'"type": "Furniture and woodwork"' in data or b'"type": "Wood"' in data:
                    row = json.loads(bytes(data).rstrip().rstrip(b","))
                    if row.get("type") in {"Furniture and woodwork", "Wood"}:
                        yield row
    if count != 68835:
        raise ValueError("Incomplete Cleveland Open Access catalogue")


def candidate(row):
    return (TARGET.search(row["title"]) and not EXCLUDE.search(row["title"])
            and clean(row.get("measurements")).startswith("Overall:")
            and all((row.get("dimensions") or {}).get("overall", {}).get(axis) for axis in AXES))


def candidates(archive):
    old = [r for r in read_rows(FACTS / "observations.jsonl.gz") if r["museum"] == "CMA"]
    keys, numbers = {r["source_id"] for r in old}, {r["accession"].casefold() for r in old}
    for row in furniture(archive):
        if (str(row["id"]) not in keys and clean(row["accession_number"]).casefold() not in numbers
                and candidate(row)):
            yield row


def consider(bulk, source):
    key = str(bulk["id"])
    if (not key.isdecimal() or not candidate(bulk) or any(bulk[k] != source[k] for k in FIELDS)
            or bulk["url"] != "https://clevelandart.org/art/" + bulk["accession_number"]):
        raise ValueError("Cleveland catalogue mismatch on " + key)
    # Check credit order, roles and identifiers before taking a name from the API.
    for a, b in zip(bulk["creators"], source["creators"], strict=True):
        if (any(a[k] != b[k] for k in ("id", "role", "qualifier"))
                or not clean(b["name"]) or b["name"] not in a["description"]):
            raise ValueError("Cleveland credit mismatch on " + key)
    row = catalogue.normalize(sources.cleveland(source, metadata_only=True))
    issues = set(catalogue.reasons(row)) - PHOTO_ONLY - {"missing_image_credit"}
    if issues:
        return "+".join(sorted(issues))
    if row["measurement_source"] != "CMA · dimensions / overall (m)":
        return "missing_named_axes"
    overall = source["dimensions"]["overall"]
    checks = unit_pairs.compare(row)
    if len(checks) != 3:
        return "missing_paired_units"
    for axis, check in zip(AXES, checks, strict=True):
        inches = overall[axis + "_inch"] + overall[axis + "_inch_fraction"]
        if (check["axis"] != axis or check["status"] != "consistent"
                or abs(check["converted_cm"] - inches * 2.54) > .001
                or abs(check["printed_cm"] - row[axis + "_cm"]) > .01):
            return "unit_or_axis_conflict"
    row["measurement_source"] = "CMA Open Access · overall (m) · H × W × D and inches checked"
    return metadata(row, paired=True)


def select(rows, fetch):
    output, excluded = [], Counter()
    for bulk in rows:
        result = consider(bulk, fetch(str(bulk["id"]))["data"])
        if isinstance(result, str):
            excluded[result] += 1
        else:
            output.append(result)
    by_id(output)
    return sorted(output, key=lambda r: r["id"]), dict(sorted(excluded.items()))


def main():
    from .evidence import refresh
    refresh(__doc__, "Cleveland", API, candidates, select)


if __name__ == "__main__":
    main()
