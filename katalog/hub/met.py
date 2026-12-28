"""Reconcile additional Met Open Access facts against named API dimensions.

No Met photographs or photograph links are admitted by this adapter.
A chair is eligible only when the bulk catalogue, API record, paired units
and a single named Overall measurement are consistent.
"""
import csv
import re
from collections import Counter

from .. import catalogue, sources, unit_pairs
from ..common import FACTS, by_id, clean, hashfile, read_rows
from ..measurements import met_dimensions, va_value
from .catalogue import AXES, PHOTO_ONLY, metadata

REVISION = "45c700be6bf38a0af7974a5edf14e86bb0df6480"
DIGEST = "80a36c9f1ee744fcfa243f2a5ba01fdadad9e1525800e4496015650df1a65189"
UPSTREAM = "https://github.com/metmuseum/openaccess/tree/" + REVISION
ARCHIVE = "https://media.githubusercontent.com/media/metmuseum/openaccess/" + REVISION + "/MetObjects.csv"
API = "https://collectionapi.metmuseum.org/public/collection/v1/objects/"
SNAPSHOT = FACTS / "hub" / "met.jsonl.gz"
TARGET = re.compile(r"chair|^stool|stool$|tabouret|fauteuil|sedia\b|throne|arm chair|berg.re|sgabello", re.I)
EXCLUDE = re.compile(r"pair of|set of|\bchairs\b|\barmchairs\b|stool frame|foot.?stool|votive|ottoman|"
                     r"sedan chair|dressing table|bench|wheelchair|double seat|coconut grating", re.I)
REVIEW = {"1698": "uncertain_footprint", "14434": "misaligned_artist_fields",
          "20558": "multipart_stool", "928715": "inconsistent_title"}
SEAT = re.compile(r"\bSeat H\. (\d+(?:[- ]\d+/\d+)?) (?:in\.|inches)(?: \((\d+(?:\.\d+)?) cm\.?\))?$", re.I)
OTHER_SEAT = re.compile(r"\bOther \(seat\): (\d+(?: \d+/\d+)?) in\. \((\d+(?:\.\d+)?) cm\)$")
FIELDS = {"objectID": "Object ID", "accessionNumber": "Object Number", "objectName": "Object Name",
          "title": "Title", "medium": "Medium", "dimensions": "Dimensions", "objectDate": "Object Date",
          "objectBeginDate": "Object Begin Date", "objectEndDate": "Object End Date", "creditLine": "Credit Line"}


def seat(text, height):
    """Only a named Seat H. enters this table. Cross-check any metric equivalent."""
    match = SEAT.search(clean(text))
    if match and len(re.findall(r"\bSeat H\.", text, re.I)) == 1:
        converted = va_value(match[1].replace("-", " "), "in")[0]
        if converted is not None:
            value = float(match[2]) if match[2] else converted
            if not unit_pairs.differs(value, converted) and 15 <= value <= 90 and value < height:
                return value, match[0]
    return None, None


def named_seat(text, height, measurements):
    """Require the Met's separate, explicit Height key for a caption naming only a seat."""
    match = OTHER_SEAT.search(clean(text))
    if not match or text.count("Other (seat)") != 1 or re.search(r"\bSeat H\.", text, re.I):
        return None, None
    observed = [m["elementMeasurements"] for m in measurements
                if m["elementName"] == "Other" and m.get("elementDescription") == "seat"]
    if len(observed) != 1 or set(observed[0]) != {"Height"}:
        return None, None
    numeric = observed[0]["Height"]
    printed = float(match[2])
    converted = va_value(match[1], "in")[0]
    if (not isinstance(numeric, (int, float)) or not converted or not 15 <= printed <= 90 or printed >= height
            or abs(numeric - converted) > .01 or abs(numeric - printed) > .06):
        return None, None
    return printed, f"{match[0]} · Met measurements / Other (seat) / Height {numeric} cm"


def consistent(row):
    values = unit_pairs.compare(row)
    return len(values) == 3 and all(x["status"] == "consistent" for x in values)


def candidates(archive):
    if hashfile(archive) != DIGEST:
        raise ValueError("Unexpected Met catalogue edition")
    old = [r for r in read_rows(FACTS / "observations.jsonl.gz") if r["museum"] == "MET"]
    numbers, keys = {r["accession"].casefold() for r in old}, {r["source_id"] for r in old}
    with archive.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if (not TARGET.search(row["Object Name"]) or row["Object ID"] in keys
                    or row["Object Number"].casefold() in numbers):
                continue
            dims = met_dimensions(dict(dimensions=row["Dimensions"]))
            if all(20 <= (dims[k] or 0) <= 210 for k in AXES) and consistent(dict(museum="MET", **dims)):
                yield row


def consider(source, bulk):
    key = bulk["Object ID"]
    if (not key.isdecimal() or str(source["objectID"]) != key
            or source["objectURL"] != f"https://www.metmuseum.org/art/collection/search/{key}"
            or source["accessionNumber"] != bulk["Object Number"]):
        raise ValueError("Met identity mismatch on " + key)
    if key in REVIEW:
        return REVIEW[key]
    if any(clean(source[a]) != clean(bulk[b]) for a, b in FIELDS.items()):
        raise ValueError("Evidence changed between the Met API and CSV on " + key)
    if EXCLUDE.search(source["objectName"]) or EXCLUDE.search(source["title"]):
        return "outside_scope"
    row = catalogue.normalize(sources.met(source, bulk, metadata_only=True))
    issues = set(catalogue.reasons(row)) - PHOTO_ONLY - {"missing_image_credit"}
    if issues:
        return "+".join(sorted(issues))
    overall = [r["elementMeasurements"] for r in source.get("measurements") or [] if r["elementName"] == "Overall"]
    if (len(overall) != 1 or row["measurement_source"] != "Met · dimensions" or not consistent(row)
            or not all(isinstance(overall[0].get(axis), (int, float))
                       and abs(overall[0][axis] - row[axis.lower() + "_cm"]) <= .12
                       for axis in ("Height", "Width", "Depth"))):
        return "unverified_overall"
    height, label = seat(row["measurement_text"], row["height_cm"])
    if height is None:
        height, label = named_seat(row["measurement_text"], row["height_cm"], source["measurements"])
    if height is not None:
        row.update(seat_height_cm=height, seat_height_label=label)
    row["measurement_source"] = "Met Open Access · dimensions / Overall · H × W × D and inches checked"
    return metadata(row, paired=True)


def select(rows, fetch):
    output, excluded = [], Counter()
    for bulk in rows:
        key = bulk["Object ID"]
        if not key.isdecimal():
            raise ValueError("Expected a numeric Met object identifier")
        result = consider(fetch(key), bulk)
        if isinstance(result, str):
            excluded[result] += 1
        else:
            output.append(result)
    by_id(output)
    return sorted(output, key=lambda r: r["id"]), dict(sorted(excluded.items()))


def main():
    from .evidence import refresh
    refresh(__doc__, "Met", API, candidates, select, delay=.35)


if __name__ == "__main__":
    main()
