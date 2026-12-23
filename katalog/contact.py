"""Secondary dimensions, keeping the quoted part and measurement position."""

import re

from .common import clean
from .measurements import NUM, converted

SEAT_KEYS = ("seat_width", "seat_depth", "seat_front_width", "seat_back_width")

WEIGHT = re.compile(rf"(?<![\w.,-])({NUM})\s*(kg|g|lb)\b", re.I)


def weight_label(row):
    """Return the statement supporting the recorded mass, including any qualifiers."""
    weight = row.get("weight_kg")
    if weight is None:
        return None
    for text in row["measurement_text"].split(" | "):
        if any(converted(*m.groups(), weight=True) == weight for m in WEIGHT.finditer(text)):
            return text
    raise ValueError(f"{row.get('id')}: No matching weight in measurement text")


# Deliberately narrow. A measurement of an apron, rail, inset cushion, cover,
# or canted edge is not the full width or depth of a seat.
SEAT = re.compile(
    r"(?:of (?:stuffed )?seat|seat|seat seat part|seat (?:width|depth)|(?:width|depth) of seat|"
    r"seat front to back|(?:maximum, )?(?:at )?widest point of seat|maximum, at seat|"
    r"seat(?: each)? (?:measurement )?converted from department (?:files?|register)|"
    r"of seat(?:, | \()(?:excluding apron|including nailing)\)?|seat \(including nails\))"
    r"(?:,? approx)?\.?"
)
FRONT = re.compile(
    r"(?:(?:at |of |across |maximum, at )?front of seat|(?:greatest width )?of seat,? at front|"
    r"greatest width of seat at front|front seat)(?:,? approx)?\.?"
)
BACK = re.compile(r"(?:(?:at )?back of seat|of seat,? at back)(?:,? approx)?\.?")


def observation(line, museum):
    """Extract one explicitly named measurement, including its original label."""
    if museum in {"VA", "RM"}:
        match = re.fullmatch(rf"(Width|Depth) ({NUM}) (mm|cm|m|in|ft) (.+)", line, re.I)
        if not match:
            return None
        axis, raw, unit, label = (x.lower() for x in match.groups())
        if ((museum == "RM" and label == "zitting") or
                (museum == "VA" and SEAT.fullmatch(label) and
                 not (axis == "width" and "depth" in label or axis == "depth" and "width" in label))):
            field = "seat_" + axis
        elif museum == "VA" and axis == "width" and FRONT.fullmatch(label):
            field = "seat_front_width"
        elif museum == "VA" and axis == "width" and BACK.fullmatch(label):
            field = "seat_back_width"
        else:
            return None
        return field, converted(raw, unit), line
    if museum == "FI":
        match = re.fullmatch(
            rf"(?:istuimen |istuin)(leveys|syvyys)\s*:?\s*({NUM})\s*(cm|mm|m)",
            line, re.I)
        if match:
            key = "seat_width" if match[1].lower() == "leveys" else "seat_depth"
            return key, converted(match[2], match[3]), line
        match = re.fullmatch(
            rf"(leveys|syvyys),?\s+(?:suurin,? )?\(?istu(?:in|inosa|imen)\)?"
            rf"(?:,? (edestä|edessä|takaa|takana))?:?\s*({NUM})\s*(cm|mm|m)", line, re.I)
        if match:
            key = "seat_width" if match[1].lower() == "leveys" else "seat_depth"
            if match[2] and key == "seat_width":
                key = "seat_front_width" if match[2].lower().startswith("ed") else "seat_back_width"
            return key, converted(match[3], match[4]), line
    if museum == "MET":
        match = re.search(rf"Width of seat:\s*[\d /]+ in\. \(({NUM}) cm\)", line, re.I)
        if match:
            return "seat_width", converted(match[1], "cm"), match[0]
    return None


def seat_plan(row):
    """Return null on conflicting values, impossible sizes or missing labels."""
    observed = {key: {} for key in SEAT_KEYS}
    for raw in row["measurement_text"].split(" | "):
        result = observation(clean(raw), row["museum"])
        if result is None:
            continue
        field, cm, label = result
        if cm:
            observed[field].setdefault(cm, label)

    data = {}
    for field, values in observed.items():
        limit = row["width_cm"] if field.endswith("width") else row["depth_cm"]
        cm, label = next(iter(values.items())) if len(values) == 1 else (None, None)
        if cm is None or not 10 <= cm <= limit:
            cm, label = None, None
        data[field + "_cm"] = cm
        data[field + "_label"] = label
    return data
