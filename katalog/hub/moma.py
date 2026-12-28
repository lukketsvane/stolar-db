"""Select individually accessioned seats from MoMA's two CC0 catalogues.

The public snapshot contains selected facts only. Neither thumbnails nor
photograph URLs are part of the import. Both input digests are the upstream
Git LFS object IDs at REVISION. Run with the two files to rebuild the snapshot.
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

from ..catalogue import OTHER
from ..common import FACTS, by_id, clean, hashfile, read_rows, write_rows
from ..seating import TYPES, primary_type, type_terms
from ..sources import person
from ..unit_pairs import compare, differs

REVISION = "6aa8da0a95e87ca67ed248577bf102a5c33afb40"
UPSTREAM = "https://github.com/MuseumofModernArt/collection/tree/" + REVISION
ARTISTS = "046f629a0dc59f5995335d3acee613d83525c8953a0df0eb2a8e4d09add1f754"
ARTWORKS = "21f010592851d06b60ba618bed05381c15eb9a6fca538eb6fbf77a006b2a972c"
SNAPSHOT = FACTS / "hub" / "moma.jsonl.gz"
INSTITUTION = "The Museum of Modern Art, New York"
TARGET = re.compile(r"chairs?\b|stools?\b|\b(?:seat|fauteuil|sgabello|sedia|poltrona|sessel|chaise)\b", re.I)
EXCLUDE = re.compile(r"chairs\b|stools\b|wheelchair|doublewide|ottoman|\bchaise\b|safety seat|"
                     r"seat cover|foot rest|pedestal-picture|set of|series of|\bpair\b", re.I)
METRIC = re.compile(r"\((\d+(?:\.\d+)?)\s*[×x]\s*(\d+(?:\.\d+)?)\s*[×x]\s*(\d+(?:\.\d+)?) cm\)", re.I)
SEAT = re.compile(r'\bseat h\.?\s*([\d /]+)"\s*\((\d+(?:\.\d+)?) cm\)', re.I)
YEAR = re.compile(r"(?:c\. ?|ca\. )?(\d{4})(s|[-–](\d{2}|\d{4}))?", re.I)
AXES = ("Height", "Width", "Depth")
# The catalogue describes the second configuration separately in each case.
POSES = {1580: "upright", 1877: "unfolded", 4142: "Open", 150085: "open"}


def years(label):
    """Prefer the example or manufacturing date where MoMA separates it from design."""
    text = clean(label)
    date = re.fullmatch(r"designed (.+?) \(this example (?:produced )?(.+)\)", text, re.I)
    made = re.fullmatch(r"designed (.+?); manufactured (.+)", text, re.I)
    match = date or made
    if match:
        if not YEAR.fullmatch(match[1]):
            raise ValueError("Unrecognised MoMA design date")
        text = match[2]
    period = YEAR.fullmatch(text)
    if not period:
        raise ValueError("Unrecognised MoMA date: " + text)
    start = int(period[1])
    end = start + 9 if period[2] == "s" else start
    if period[3]:
        end = int(period[3] if len(period[3]) == 4 else period[1][:2] + period[3])
    if not 1700 <= start <= end <= 2026:
        raise ValueError("Check date range: " + text)
    return start, end, "MoMA · this example" if match else "MoMA · Date"


def seat(text, height):
    """A fourth unlabelled length is never a seat height."""
    matches = list(SEAT.finditer(text))
    if len(matches) == 1:
        from ..measurements import va_value

        m = matches[0]
        cm, converted = float(m[2]), va_value(m[1], "in")[0]
        # The explicitly labelled W.W. Stool is unusually tall. Its two
        # units agree. Retain the value with its label and overall height.
        if converted and not differs(cm, converted) and 15 <= cm < height:
            return cm, m[0]
    # The parenthesised value on 3328 has no unit. Convert the explicitly
    # labelled inch measurement itself, keeping its original source wording.
    if not matches and text.endswith('seat h. 16" (40.6)') and height > 40.64:
        return 40.64, 'seat h. 16"'
    return None, None


def consider(row):
    """Return an explicit exclusion reason, or the published metric triple."""
    title, text = clean(row["Title"]), clean(row.get("Dimensions"))
    if row.get("Cataloged") != "Y" or not row.get("URL"):
        return "not_catalogued_or_no_link"
    if not all(row.get(k) for k in ("Date", "Medium", "AccessionNumber", "Dimensions")):
        return "missing_facts"
    if (OTHER.search(title) or EXCLUDE.search(title) or re.search(r"\b(?:each|ottoman)\b", text, re.I)
            or re.search(r"\d+-\d+$", row["AccessionNumber"])):
        return "group_or_out_of_scope"
    axes = [row.get(k + " (cm)") for k in AXES]
    if any(v is None or not 20 <= v <= 210 for v in axes):
        return "missing_or_out_of_range_axis"
    triples = METRIC.findall(text)
    if row["ObjectID"] in POSES:
        if not text.startswith(POSES[row["ObjectID"]] + ":") or len(triples) != 2:
            raise ValueError("Changed position labels")
    elif len(triples) != 1:
        return "no_unique_metric_triple"
    values = tuple(map(float, triples[0]))
    if any(abs(x - y) > .15 for x, y in zip(values, axes, strict=True)):
        return "axis_disagreement"
    checks = compare(dict(museum="MOMA", measurement_text=text, height_cm=values[0],
                          width_cm=values[1], depth_cm=values[2]))
    if len(checks) != 3 or any(c["status"] != "consistent" for c in checks):
        return "unverified_unit_pair"
    return values


def observation(row, artists, values):
    number = row["ObjectID"]
    if type(number) is not int or number <= 0 or row["URL"] != f"https://www.moma.org/collection/works/{number}":
        raise ValueError("Invalid MoMA work identity")
    title = clean(row["Title"])
    credits = [person(artists[c], authority=f"https://www.moma.org/artists/{c}") for c in row["ConstituentID"]]
    # MoMA's work export can split names containing commas. Rejoin both sides
    # and check the full string before using names from the authority records.
    if not credits or ", ".join(c["name"] for c in credits) != ", ".join(map(clean, row["Artist"])):
        raise ValueError(f"Check MoMA artist credit {number}")
    label = clean(row["Date"])
    start, end, date_source = years(label)
    terms = type_terms(dict(title=title, object_type=title, part_types=[], alternative_titles=[],
                           keywords=[], museum="MOMA"))
    kind = primary_type(terms)
    text = clean(row["Dimensions"])
    level, detail = seat(text, values[0])
    return dict(id=f"MOMA-{number}", museum="MOMA", institution=INSTITUTION, source_id=str(number),
                accession=clean(row["AccessionNumber"]), title=title, type_en=kind, type=TYPES[kind],
                dating=label, year_from=start, year_to=end, date_source=date_source, makers=credits,
                medium=clean(row["Medium"]), credit_line=clean(row.get("CreditLine")) or None,
                height_cm=values[0], width_cm=values[1], depth_cm=values[2],
                measurement_source="MoMA · Dimensions · axis fields and inches checked", measurement_text=text,
                seat_height_cm=level, seat_height_label=detail, record_url=UPSTREAM, museum_url=row["URL"])


def load(path, sha):
    if hashfile(path) != sha:
        raise ValueError("Unexpected MoMA source version: " + str(path))
    return json.loads(path.read_bytes())


def select(works, artists):
    names = {a["ConstituentID"]: clean(a["DisplayName"]) for a in artists}
    if len(names) != len(artists):
        raise ValueError("Repeated MoMA constituent")
    counts, rows = Counter(), []
    for row in works:
        if (row["Department"] != "Architecture & Design" or row["Classification"] != "Design"
                or not TARGET.search(row["Title"] or "")):
            continue
        result = consider(row)
        if isinstance(result, str):
            counts[result] += 1
        else:
            rows.append(observation(row, names, result))
    by_id(rows)
    if len({r["accession"].casefold() for r in rows}) != len(rows):
        raise ValueError("Repeated MoMA accession")
    return sorted(rows, key=lambda r: r["id"]), dict(sorted(counts.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artworks", type=Path)
    parser.add_argument("artists", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows, excluded = select(load(args.artworks, ARTWORKS), load(args.artists, ARTISTS))
    if args.output.exists():
        if list(read_rows(args.output)) != rows:
            raise ValueError("Different snapshot at " + str(args.output))
    else:
        write_rows(args.output, rows)
    print(f"{len(rows)} MoMA records, {sum(r['seat_height_cm'] is not None for r in rows)} seat heights")
    print(excluded)


if __name__ == "__main__":
    main()
