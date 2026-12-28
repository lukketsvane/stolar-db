"""Reconcile Mia's CC0 catalogue with the current museum object records.

Keep one stable accession per ID. The archive contains several copies of
most objects. Verify complete measurements against the live catalogue before
selecting any of them. This pipeline never requests or licenses photography.
"""
import json
import re
import tarfile
from collections import Counter, defaultdict

from .. import catalogue, mia, unit_pairs
from ..common import FACTS, by_id, clean, hashfile, read_rows
from .catalogue import PHOTO_ONLY, metadata

REVISION = "790eb625934680f2eeccb262391618d2ca948486"
DIGEST = "752d5761774a3e0a1060b1b742d7ddc33f99e959b06ee66a8c4c70beb0bc0846"
UPSTREAM = "https://github.com/artsmia/collection/tree/" + REVISION
ARCHIVE = "https://codeload.github.com/artsmia/collection/tar.gz/" + REVISION
API = "https://search.artsmia.org/id/"
SNAPSHOT = FACTS / "hub" / "minneapolis.jsonl.gz"
TARGET = re.compile(r"chair|stool|throne|tabouret|fauteuil|sgabello|sedia\b", re.I)
OMIT = re.compile(r"\b(?:foot ?stool|footrest|bench|cabinet|chaire|model of|scale model|miniature|stool frame|doll|"
                  r"rocking horse|stool cover|sedan chair)\b|^(?:set|pair) of ", re.I)
FIELDS = ("accession_number", "title", "dimension", "medium", "dated", "artist")


def source_id(value):
    match = re.fullmatch(r"(?:https?://api\.artsmia\.org/objects/)?([1-9]\d*)", str(value))
    if not match:
        raise ValueError("Unexpected Mia identifier")
    return match[1]


def candidates(archive):
    if hashfile(archive) != DIGEST:
        raise ValueError("Unexpected Mia edition")
    old = [r for r in read_rows(FACTS / "observations.jsonl.gz") if r["museum"] == "MIA"]
    numbers, keys = {r["accession"].casefold() for r in old}, {r["source_id"] for r in old}
    choices = defaultdict(list)
    with tarfile.open(archive, "r|gz") as tar:
        for member in tar:
            if (not member.isfile() or "/objects/" not in member.name
                    or not member.name.endswith(".json")):
                continue
            content = tar.extractfile(member).read()
            if not TARGET.search(content.decode("utf-8", errors="replace")):
                continue
            row = json.loads(content)
            if (not isinstance(row, dict) or clean(row.get("classification")) not in {"Furniture", "Woodwork"}
                    or not TARGET.search(clean(row.get("title")) + " " + clean(row.get("object_name")))):
                continue
            key = source_id(row["id"])
            if key in keys or clean(row["accession_number"]).casefold() in numbers:
                continue
            choices[key].append(row)
    return choices


def consider(key, choices, live):
    if source_id(live["id"]) != key or any(source_id(row["id"]) != key for row in choices):
        raise ValueError("Mia identity mismatch on " + key)
    if (not TARGET.search(clean(live.get("title")) + " " + clean(live.get("object_name")))
            or any(OMIT.search(clean(live.get(field))) for field in ("title", "object_name"))):
        return "outside_scope"
    # Match the facts together on one copy. An accession and a measurement
    # from different archived objects cannot corroborate each other.
    match = next((row for row in choices if all(clean(row.get(k)).casefold() == clean(live.get(k)).casefold()
                                                for k in FIELDS)), None)
    if match is None:
        return "changed_evidence"
    if clean(live.get("classification")) not in {"Furniture", "Woodwork"}:
        return "outside_scope"
    row = catalogue.normalize(mia.observation(dict(live, id=int(key)), metadata_only=True))
    issues = set(catalogue.reasons(row)) - PHOTO_ONLY - {"missing_image_credit"}
    if issues:
        return "+".join(sorted(issues))
    # Avoid transfers of room-level attribution to a single armchair.
    if key == "23273":
        row["makers"] = [m for m in row["makers"] if m["name"] != "Tiffany Studios (glass shades, fireplace tiles)"]
    for person in row["makers"]:
        if person["role"]:
            person["role"] = person["role"].capitalize()
        if person["name"].startswith("Original manufacturer ") and person["role"] == "Manufacturer":
            person.update(name=person["name"].removeprefix("Original manufacturer "), role="Original manufacturer")
    if row["measurement_source"].endswith(" · in to cm"):
        if not re.fullmatch(r"H\..+ [xX] W\..+ [xX] D\..+ in\.", row["measurement_text"]):
            return "ambiguous_imperial"
        return metadata(row)
    checks = unit_pairs.compare(row)
    if len(checks) != 3 or any(x["status"] != "consistent" for x in checks):
        return "unverified_units"
    return metadata(row, paired=True)


def select(choices, fetch):
    output, excluded = [], Counter()
    for key, copies in sorted(choices.items(), key=lambda item: int(item[0])):
        result = consider(key, copies, fetch(key))
        if isinstance(result, str):
            excluded[result] += 1
        else:
            output.append(result)
    by_id(output)
    return sorted(output, key=lambda r: r["id"]), dict(sorted(excluded.items()))


def main():
    from .evidence import refresh
    refresh(__doc__, "Mia", API, candidates, select)


if __name__ == "__main__":
    main()
