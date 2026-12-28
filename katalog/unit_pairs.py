"""Check paired metric and imperial overall dimensions without changing them.

Interpret only the museums' known formats for overall dimensions. A second, folded or
component measurement is not an alternative dimension of the open chair.
"""

import re

from .measurements import AXES, NUM, converted, va_value

PAIRED = {"MET", "CMA", "JPGM", "CH", "NMAH", "NMAAHC", "MIA", "WAM", "AIC", "MOMA", "SMG"}
# Allow rounding to the nearest quarter inch plus the last displayed metric decimal.
TOLERANCE_CM = .37
INCH = r"\d+(?:\.\d+|[ -]\d+\s*/\s*\d+|[¼½¾⅛⅜⅝⅞])?"
UNIT = r'(?:in(?:ches)?\b\.?|["″])'
SEP = r"\s*[×x]\s*"
IMPERIAL = rf"({INCH})\s*(?:{UNIT})?{SEP}(?:W[.:]\s*)?({INCH})\s*(?:{UNIT})?{SEP}(?:D[.:]\s*)?({INCH})\s*{UNIT}"
METRIC = rf"({NUM})\s*(?:cm)?{SEP}({NUM})\s*(?:cm)?{SEP}({NUM})\s*cm\b"
WEIGHT = rf"(?:,\s*{NUM}\s*lbs?\.?)?"
DUAL = re.compile(rf"(?<![\d.,/])(?:{IMPERIAL}{WEIGHT}\s*[;(]\s*{METRIC}|{METRIC}\s*\(\s*{IMPERIAL})", re.I)
SINGLE = re.compile(
    rf"\b(Height|Ht|H|Width|W|Depth|D)\.?\s*:?\s*(?:\(approx\.\)\s*)?"
    rf"(?:({INCH})\s*(?:{UNIT})?\s*\(\s*({NUM})\s*cm\.?|({NUM})\s*cm\s*\(\s*({INCH})\s*{UNIT})\s*\)", re.I)
NAMED = re.compile(
    rf'\bH\.?\s*:?\s*({INCH})\s*(?:{UNIT})?[, ]+\s*W\.?\s*:?\s*({INCH})\s*(?:{UNIT})?[, ]+\s*'
    rf"D\.?\s*:?\s*({INCH})\s*{UNIT}\s*\(\s*{METRIC}", re.I)


def read_pair(line):
    """Return the source numerals in display order, leaving fractions intact."""
    m = DUAL.search(line)
    if m:
        parts = m.groups()
        if parts[0]:
            return parts[:3], parts[3:6]
        return parts[9:], parts[6:9]
    m = NAMED.search(line)
    if m:
        return m.groups()[:3], m.groups()[3:]
    items = list(SINGLE.finditer(line))[:3]
    if "".join(m[1][0].lower() for m in items) == "hwd":
        return [m[2] or m[5] for m in items], [m[3] or m[4] for m in items]
    return None


V_AND_A = re.compile(
    rf"(Height|Width|Depth) (?:({INCH}) in|({NUM}) (mm|cm)"
    rf"(?: originally made in inches: ({INCH}) inches)?)"
    r"( max)?", re.I)


def differs(a, b):
    return round(abs(a - b), 6) > TOLERANCE_CM


def comparison(axis, original, cm, expected, note="consistent"):
    mixed = re.sub(r"\s*/\s*", "/", original.replace("-", " "))
    value = va_value(mixed, "in")[0]
    if not value or not cm:
        return None
    if differs(value, cm):
        note = "unit_conflict"
    elif differs(cm, expected):
        note = "overall_differs"
    return dict(axis=axis, inches_text=original, converted_cm=value, printed_cm=cm, status=note)


def va_pairs(row, text):
    """Match individually labelled V&A measurements. Keep qualifiers aligned."""
    inches, metric = {}, {}
    for line in text.split(" | "):
        m = V_AND_A.fullmatch(line)
        if not m:
            continue
        key = m[1].lower(), bool(m[6])
        if m[2] or m[5]:
            inches.setdefault(key, []).append(m[2] or m[5])
        if m[3]:
            metric.setdefault(key, []).append(converted(m[3], m[4]))
    results = []
    for key, readings in inches.items():
        axis = key[0]
        if len(readings) != 1 or len(metric.get(key, [])) != 1:
            continue
        expected = row[axis + "_cm"]
        cm = metric[key][0]
        if cm != expected:
            continue
        check = comparison(axis, readings[0], cm, expected)
        if check:
            results.append(check)
    return results if len({c["axis"] for c in results}) == len(results) else []


def compare(row):
    """Compare available readings without filling or changing any dimensions."""
    if not all(row.get(k + "_cm") for k in AXES):
        return []
    text = row.get("measurement_text") or ""
    if row.get("museum") == "VA":
        return va_pairs(row, text)
    if row.get("museum") not in PAIRED:
        return []
    # The printed Met caption for 2019.283.21 gives W × H × D. The API's
    # explicitly labelled Overall fields establish all three axes independently.
    axes = AXES
    if row.get("id") == "MET-822455":
        if row["accession"] != "2019.283.21" or row["measurement_source"] != "Met · measurements / Overall":
            raise ValueError("Check the Met stool's axis order")
        axes = ("width", "height", "depth")
    official = [row[k + "_cm"] for k in axes]
    for line in text.split(" | "):
        if re.match(r"(?:seat|footrest|cushion|frame|back|folded|package|shipping)\b", line, re.I):
            continue
        pair = read_pair(line)
        if not pair:
            continue
        inches, labels = pair
        metric = [float(x.replace(",", ".")) for x in labels]
        # Several museums describe more than one state or object. Accept a
        # discrepancy only for a single caption with separate overall fields.
        mismatch = any(differs(a, b) for a, b in zip(metric, official, strict=True))
        if mismatch and (" | " in text or row.get("measurement_source") != "Met · measurements / Overall"):
            continue
        if axes != AXES and mismatch:
            raise ValueError("Met stool measurements have changed")
        result = []
        for i, (axis, original, cm) in enumerate(zip(axes, inches, metric, strict=True)):
            status = "consistent"
            if axis != AXES[i]:
                status = "axis_order"
            elif (axis == "height" and line.startswith("L x W x D:") or
                  axis == "depth" and line.startswith("H x W:")):
                status = "axis_inferred"
            check = comparison(axis, original, cm, official[i], status)
            if not check:
                return []
            result.append(check)
        return result
    return []
