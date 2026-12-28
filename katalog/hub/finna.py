"""Verify the reviewed Finna accessions with the indexed facts and full LIDO records.

Only catalogue metadata passes through this adapter. It deliberately omits
images, links to photographs and rights metadata for the excluded images.
"""
import argparse
import re
import time
from pathlib import Path

from .. import catalogue, part_measurements, sources
from ..common import FACTS, by_id, read_rows, write_rows
from ..inputs import read_json
from .catalogue import metadata

TERMS = "https://www.kiwi.fi/spaces/Finna/pages/53839699/Finna+API+Terms+of+Use"
SNAPSHOT = FACTS / "hub" / "finna.jsonl.gz"
SELECTION = FACTS / "hub" / "finna-selection.jsonl.gz"
FIELDS = ("id", "title", "institutions", "measurements", "collections", "subjects", "rawData", "fullRecord")
EXCLUDE = re.compile(r"leikkikalu|pienoismalli|lelu\b|nukke|poistettu|kahden\s*istuttava|tête-à-tête|"
                     r"\d+\s*kpl|penkki|askelkoroke|porrasjakkara|rullatuoli|pyörätuoli|reikätuoli|"
                     r"toilettituoli|pottatuoli|saarnatuoli|tutkimustuoli|tuolivaaka|kävelytuki", re.I)


def observation(record, choice):
    key = choice["source_id"]
    if (record["id"] != key or record["rawData"]["identifier"] != [choice["accession"]]
            or not record.get("fullRecord") or EXCLUDE.search(record["title"])):
        raise ValueError("Check the selected Finna object: " + key)
    terms = choice["material_terms"]
    review = (dict(source_id=key, accession=choice["accession"], terms=terms, field="objectDescriptionSet")
              if terms else None)
    source = sources.finna(record, full_record=record, material_review=review, metadata_only=True)
    if source is None:
        raise ValueError("Incomplete Finna fields on " + key)
    row = catalogue.normalize(source)
    if row["institution"] != choice["institution"] or part_measurements.scale_warning(row):
        raise ValueError("Inconsistent Finnish metadata on " + key)
    return metadata(row)


def select(records, choices):
    expected = {r["source_id"]: r for r in choices}
    if not expected or len(expected) != len(choices):
        raise ValueError("Missing or duplicate Finna selections")
    seen, result = set(), []
    for record in records:
        key = record["id"]
        if key in expected:
            if key in seen:
                raise ValueError("Repeated Finna source: " + key)
            seen.add(key)
            result.append(observation(record, expected[key]))
    if seen != set(expected):
        raise ValueError(f"Missing {len(set(expected) - seen)} selected Finna records")
    by_id(result)
    return sorted(result, key=lambda r: r["id"])


def refresh(choices):
    import requests
    with requests.Session() as session:
        session.headers["User-Agent"] = "STOLAR-catalogue/2 (+https://github.com/lukketsvane/stolar-db)"
        ids = sorted(row["source_id"] for row in choices)
        for start in range(0, len(ids), 15):
            if start:
                time.sleep(8)
            params = {"id[]": ids[start:start + 15], "field[]": FIELDS}
            result = session.get("https://api.finna.fi/v1/record", params=params, timeout=(10, 45))
            if result.status_code == 429:
                time.sleep(max(90, int(result.headers.get("Retry-After", "90"))))
                result = session.get("https://api.finna.fi/v1/record", params=params, timeout=(10, 45))
            result.raise_for_status()
            data = result.json()
            if data.get("status") != "OK":
                raise ValueError("Unexpected Finna response")
            yield from data["records"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cached", type=Path, nargs="+", help="Previously saved Finna record API responses")
    args = parser.parse_args()
    choices = list(read_rows(SELECTION))
    source = ((r for file in args.cached for r in read_json(file)["records"]) if args.cached else refresh(choices))
    rows = select(source, choices)
    if args.output.exists():
        if rows != list(read_rows(args.output)):
            raise ValueError("Updated Finna evidence. Compare with a new output before publishing.")
    else:
        write_rows(args.output, rows)
    print(f"{len(rows)} Finna records, {sum(r['seat_height_cm'] is not None for r in rows)} seat heights")


if __name__ == "__main__":
    main()
