"""Join the museum's CC0 catalogue extract to an attributed, current object page.

Only whole-object measurements are eligible. The current record supplies the
photograph, title, material, date and scale. The older catalogue can establish
axes for an unlabelled triple when all three numbers agree exactly.
"""

import argparse
from functools import lru_cache
import json
from pathlib import Path
import re
import tarfile

from . import views
from .catalogue import nm_dates
from .common import FACTS, by_id, clean, digest, join, read_rows, safe_id, write_rows
from .makers import nasjonal_credits
from .measurements import AXES, NUM, converted, finish, matches_record, number
from .sources import nm_record

VERSION = "f5851cfbad75d2a4f4b41ed628e14beac7514bd1"
REPOSITORY = "https://github.com/nasjonalmuseet/collection"
SNAPSHOT = "nm_history.jsonl.gz"
PARTS = (
    "4d514a0f6dcba71348e48377add1b450ab4c787e29640aba6b0551b71d645047",
    "ceb7fc12a03ae348eb1539cd495b63c1fc4101ec3063c4b439d3c2fb8326615b",
    "dd2bb8866c5c3f4c84f9d23e370f1622ce78c1a96e4f770791f7b5c818f85dc7",
    "1bad41349033d4c06156034851b3cc230027cd5d0128a1d7956dcfa7bb0bce3f",
    "d49fc787212fd3bf3e6cbbc2c1bd62ef4214d4bcef6e20d8d5351d7886a6adb8",
)
COPYRIGHT = "https://www.nasjonalmuseet.no/en/collection/about-the-collection/about-copyright/"
LABELS = dict(zip("HBD", AXES))
FIELDS = dict(zip(("Høyde", "Bredde", "Dybde"), AXES))
SOURCE = "Nasjonalmuseet · Mål"
CHECKED = SOURCE + " · Hovedmål (2020)"
DATE = "Nasjonalmuseet · Datering"
ROW = re.compile(rf"([HBD])?\s*:?\s*({NUM})\s*(cm)?", re.I)


def catalogue(path: Path):
    """Yield records without extracting a third-party tarball to the filesystem."""
    expected = {f"collection-{VERSION}/metadata-json/nasjonalmuseet-collection-part{i}.json": sha
                for i, sha in enumerate(PARTS)}
    with tarfile.open(path, "r:gz") as archive:
        for member in archive:
            if member.name not in expected:
                continue
            if not member.isfile() or not 1 <= member.size <= 48_000_000:
                raise ValueError("Invalid Norwegian export member")
            body = archive.extractfile(member).read()
            if digest(body) != expected.pop(member.name):
                raise ValueError("Unrecognised Norwegian catalogue version")
            # The distributed files contain a single key and array, without braces.
            if not body.startswith(b'"hits":['):
                raise ValueError("Unexpected Nasjonalmuseet JSON")
            for record in json.loads(body[7:]):
                yield record["_source"]
    if expected:
        raise ValueError("Incomplete Norwegian export")


def main_dimensions(data):
    """Require all three, unambiguous labelled Hovedmål. Ignore component dimensions."""
    found = {}
    for item in data.get("Dimensions", []):
        axis = FIELDS.get(item.get("DimensionsType"))
        if not axis or item.get("DimensionsCategory") != "Hovedmål":
            continue
        value = converted(item.get("DimensionNum"), item.get("DimSizeUnit"))
        if axis in found or value is None:
            return None
        found[axis] = value
    return found if len(found) == 3 else None


def previous(source):
    key = safe_id(source["NmId"])
    metadata = source["MetaData"]
    if metadata.get("ObjectNumber") != [key]:
        raise ValueError("Historical Nasjonalmuseet accession mismatch")
    return dict(id=key, accession=key, dating=join(metadata.get("Labeldate") or []),
                measurement_text=join(metadata.get("PreviewDimensionsNo") or []),
                main=main_dimensions(metadata), medium=join(metadata.get("MaterialTechnique") or []),
                object_type=join(metadata.get("ObjectName") or []))


def measurement(label, known=None):
    """Use a whole current statement in centimetres. A second line may give weight."""
    label = clean(label)
    primary, *extras = label.split(" | ")
    primary = primary.removesuffix(" (stol med hengslet skammel)")
    separators = r"\s*[x×]\s*|,\s*(?=[HBD]\s*\d)|\s+(?=[HBD]\s*\d)"
    matches = [ROW.fullmatch(s.strip()) for s in re.split(separators, primary, flags=re.I)]
    if len(matches) != 3 or not all(matches) or not matches[-1][3] or len(extras) > 1:
        raise ValueError("Incomplete or ambiguous Norwegian dimensions")
    labels = [(m[1] or "").upper() for m in matches]
    values = [number(m[2]) for m in matches]
    if not all(values):
        raise ValueError("Nonpositive Norwegian dimension")
    if all(labels) and set(labels) == set(LABELS):
        quantities = {LABELS[key]: value for key, value in zip(labels, values)}
        basis = SOURCE
    elif all(not k or k == expected for k, expected in zip(labels, "HBD")) and (
            known and all(known.get(axis) == value for axis, value in zip(AXES, values))):
        quantities = dict(zip(AXES, values))
        basis = CHECKED
    else:
        raise ValueError("Unverified Norwegian axis order")
    if extras:
        mass = re.fullmatch(rf"({NUM})\s*(kg|g)", extras[0])
        if not mass or not (weight := converted(*mass.groups(), weight=True)):
            raise ValueError("Unverified Norwegian weight")
        quantities["weight"] = weight
    return finish(quantities, basis, label)


def observation(source, page, *, makers=None, image_url=None):
    """Match by accession twice, constrain reuse and select the exact credited photo."""
    old = previous(source)
    key = old["id"]
    info = page["info"]
    fields = page["attrs"]
    if any(clean(k).rstrip(":").casefold() == "opphavsrett" for k in fields) or any(
        clean(r.get("CopyrightsStatus")).casefold() != "inaktiv" and (
            not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", clean(r.get("DateTo")))
            or r["DateTo"][:4] >= "2026")
        for r in source["MetaData"].get("Copyrights", [])
    ):
        raise ValueError("Nasjonalmuseet rights require review")
    dating = clean(fields.get("Datering", {}).get("value"))
    if not dating:
        raise ValueError("Missing Nasjonalmuseet date")
    row = nm_record(page, key, *nm_dates(dating), DATE)
    row["image_rights"] = views.BY
    photos = {}
    for entry in views.candidates(row, page):
        if photos.setdefault(entry["image_url"], entry) != entry:
            raise ValueError("Inconsistent Nasjonalmuseet attribution")
    url = image_url or info.get("image")
    if url not in photos:
        raise ValueError("Missing attributed Nasjonalmuseet photo")
    row.update(image_url=url, image_credit=photos[url]["image_credit"])
    row.update(measurement(row["measurement_text"], old["main"]))
    if makers:
        row["makers"] = nasjonal_credits(row, makers)
    return row


def validate(row, previous_entry):
    """Check the new intake in both the normalised and published field names."""
    key = row["id"]
    if not previous_entry or previous_entry["id"] != key or previous_entry["accession"] != key:
        raise ValueError("Missing historical Nasjonalmuseet reference")
    page = views.NM_TERMS + "objekt/" + key
    link = dict(source="NM · images", image_url=row["image_url"], image_credit=row["image_credit"],
                image_rights=row["image_rights"])
    if (row["museum"] != "NM" or row["source_id"] != key or row["accession"] != key
            or row["museum_url"] != page or row["record_url"] != page or row["object_rights"]
            or row["image_rights"] != views.BY or not views.matches(row, link)):
        raise ValueError("Incorrect Nasjonalmuseet identity or attribution")
    if not matches_record(row, measurement(row["measurement_text"], previous_entry["main"])):
        raise ValueError("Unverified Nasjonalmuseet measurements")
    if (row["date_source"] != DATE or row["dating"] != row["source_dating"]
            or nm_dates(row["dating"]) != (row["year_from"], row["year_to"])):
        raise ValueError("Unverified Nasjonalmuseet date")


@lru_cache(maxsize=2)
def history(directory=FACTS):
    return by_id(read_rows(directory / SNAPSHOT))


def snapshot(archive, records):
    """Limit the historical extract to the corresponding current Norwegian accessions."""
    desired = {r["id"]: r["accession"] for r in records if r["museum"] == "NM"}
    matched = {}
    for source in catalogue(archive):
        key = source.get("NmId")
        if key not in desired:
            continue
        if key in matched or desired[key] != key:
            raise ValueError(f"Ambiguous historical accession {key}")
        matched[key] = previous(source)
    return [matched[k] for k in sorted(matched)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help=f"GitHub tar.gz of {REPOSITORY} at {VERSION}")
    parser.add_argument("observations", type=Path, help="STOLAR observations.jsonl.gz")
    parser.add_argument("output", type=Path, help="Destination .jsonl.gz for the comparison extract")
    args = parser.parse_args()
    rows = snapshot(args.archive, read_rows(args.observations))
    write_rows(args.output, rows)
    print(f"Matched {len(rows)} Norwegian accessions")


if __name__ == "__main__":
    main()
