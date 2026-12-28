"""Retain the Norwegian museum's individual dimensions and the separate v1 seat interpretation.

Nasjonalmuseet can list several heights for one chair. The object page may
show only one of them. A height without a named part cannot establish the
seat height, even when its value agrees with the earlier STOLAR catalogue.
"""

import argparse
from functools import lru_cache
from pathlib import Path
import re

from . import nasjonal
from .common import FACTS, by_id, clean, join, read_rows, write_rows
from .inputs import read_json
from .measurements import NUM, number

SNAPSHOT = "nm_dimensions.jsonl.gz"
V1_LABEL = "STOLAR.csv · sete_ok=1"
AXES = {
    **nasjonal.FIELDS, "Diameter": "diameter", "Tverrmål": "across", "Rygglengde": "back_length",
    "Tykkelse": "thickness", "Omkrets": "circumference",
}


def reading(source, scope, label, text):
    """Preserve the original axis, decimal spelling and any absence of a unit."""
    match = re.fullmatch(rf"({NUM})(?:\s*(cm))?", clean(text))
    if (not match or label not in AXES or source not in ("object_page", "catalogue_2020")
            or scope not in ("overall", "unspecified") or scope == "overall" and (
                source != "catalogue_2020" or label not in nasjonal.FIELDS)):
        raise ValueError("Unrecognised Nasjonalmuseet dimension")
    value = number(match[1])
    if not value or (source == "catalogue_2020" and not match[2]):
        raise ValueError("Invalid Nasjonalmuseet dimension")
    return dict(axis=AXES[label], label=label, text=clean(text), value_cm=value if match[2] else None,
                source=source, scope=scope)


def extract(row, page, historical):
    """Bind two separately identified sources to one object without guessing a part."""
    key = row["id"]
    fields = page["attrs"]
    measures = fields["Mål"]
    statement = join(measures["items"], " | ")
    if (row["museum"] != "NM" or page["info"]["@id"] != row["record_url"]
            or key != row["accession"] or fields["Inventarnr."]["value"] != key
            or row["measurement_text"].split(" | ", 1)[0] != statement):
        raise ValueError("Nasjonalmuseet object or measurements changed for " + key)
    items = []
    for label, values in sorted((measures.get("children") or {}).items()):
        if label == "Vekt":
            continue  # The release already records weight and its label separately.
        if not isinstance(values, list):
            raise ValueError("Expected a list of museum dimensions")
        items.extend(reading("object_page", "unspecified", label, text) for text in values)
    if historical is not None:
        if historical["NmId"] != key or historical["MetaData"]["ObjectNumber"] != [key]:
            raise ValueError("Wrong 2020 catalogue entry for " + key)
        for measurement in historical["MetaData"].get("Dimensions", []):
            label = measurement["DimensionsType"]
            if label == "Vekt":
                continue
            group = measurement.get("DimensionsCategory")
            if group not in (None, "Hovedmål") or measurement["DimSizeUnit"] != "cm":
                raise ValueError("Unexpected dimension category or unit for " + key)
            scope = "overall" if group == "Hovedmål" else "unspecified"
            items.append(reading("catalogue_2020", scope, label, f"{measurement['DimensionNum']} cm"))
    return dict(id=key, accession=key, statement=statement, readings=items)


@lru_cache(maxsize=2)
def index(directory=FACTS):
    result = by_id(read_rows(directory / SNAPSHOT))
    for key, entry in result.items():
        if entry["accession"] != key or not entry["statement"]:
            raise ValueError("Missing Norwegian dimension reference for " + key)
        for item in entry["readings"]:
            if item != reading(item["source"], item["scope"], item["label"], item["text"]):
                raise ValueError("Changed dimension transcription for " + key)
    return result


def for_chair(row, lookup=None):
    """Return an ordered evidence list, even when different editions repeat values."""
    if row["museum"] != "NM":
        return []
    entry = (lookup if lookup is not None else index()).get(row["id"])
    if (not entry or entry["accession"] != row["accession"]
            or entry["statement"] != row["measurement_text"].split(" | ", 1)[0]):
        raise ValueError("Unmatched Norwegian dimension evidence for " + row["id"])
    return [item.copy() for item in entry["readings"]]


def check_legacy_height(key, old_height, items):
    if old_height is not None and not any(
            item["source"] == "object_page" and item["axis"] == "height" and item["value_cm"] == old_height
            for item in items):
        raise ValueError("Unmatched historical height for " + key)


def fields(row, legacy, lookup=None):
    """Only the attributed v1 field carries over the reading of unnamed heights as seats."""
    items = for_chair(row, lookup)
    old_height = legacy.get("seat_height_cm")
    result = dict(dimension_readings=items, legacy_seat_height_cm=old_height)
    if row["museum"] == "NM":
        if (old_height != row["seat_height_cm"] or
                row["seat_height_label"] != (V1_LABEL if old_height is not None else None)):
            raise ValueError("Norwegian seat height differs from STOLAR v1 for " + row["id"])
        check_legacy_height(row["id"], old_height, items)
        result.update(seat_height_cm=None, seat_height_label=None)
    return result


def validate(row, legacy):
    """Reject silent reassignment of a reading to a specific part of an object."""
    key = row["id"]
    old_height = legacy.get("seat_height_cm")
    if row["legacy_seat_height_cm"] != old_height or row["dimension_readings"] != for_chair(row):
        raise ValueError("Dimension readings differ from the source for " + key)
    if row["museum"] != "NM":
        return
    if row["seat_height_cm"] is not None or row["seat_height_label"] is not None:
        raise ValueError("Norwegian museum height has no explicit seat label for " + key)
    check_legacy_height(key, old_height, row["dimension_readings"])
    if any(t["source"] == "catalogue_2020" for t in row["dimension_readings"]) and not row["earlier_catalogue_url"]:
        raise ValueError("Missing 2020 reference for " + key)


def snapshot(cache, archive):
    rows = {k: row for k, row in by_id(read_rows(cache / "working.jsonl")).items() if row["museum"] == "NM"}
    old = nasjonal.history()
    sources = {}
    for source in nasjonal.catalogue(archive):
        key = source.get("NmId")
        if key in rows:
            if key in sources or nasjonal.previous(source) != old.get(key):
                raise ValueError("Inconsistent 2020 source for " + key)
            sources[key] = source
    if not rows or sources.keys() != old.keys() & rows.keys():
        raise ValueError("Missing Norwegian records")
    for key, row in sorted(rows.items()):
        yield extract(row, read_json(cache / "harvest" / ("NM-" + key + ".json")), sources.get(key))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="STOLAR workspace with working.jsonl and museum page extracts")
    parser.add_argument("archive", type=Path, help="Pinned 2020 catalogue archive used by katalog.nasjonal")
    parser.add_argument("output", type=Path, help="Destination .jsonl.gz")
    args = parser.parse_args()
    records = list(snapshot(args.cache, args.archive))
    write_rows(args.output, records)
    print(f"Matched {len(records)} objects with {sum(len(x['readings']) for x in records)} readings")


if __name__ == "__main__":
    main()
