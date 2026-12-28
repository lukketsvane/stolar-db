"""Keep object, seat, rail and weight measurements separate.

Only museum measurements or explicitly accepted STOLAR catalogue measurements
are eligible. Neither model dimensions nor model estimates can fill gaps.
"""

import math
import re
import unicodedata

from .common import clean, join

AXES = ("height", "width", "depth")
TO_CM = {"mm": .1, "cm": 1, "m": 100, "in": 2.54, "ft": 30.48}
NUM = r"\d+(?:[.,]\d+)?"
TRIPLE = re.compile(
    rf"(?<![\d.,])({NUM})\s*[x×]\s*({NUM})\s*[x×]\s*({NUM})\s*cm\b", re.I
)


def number(value):
    try:
        value = float(clean(value).replace(",", "."))
    except ValueError:
        return None
    return value if 0 < value < math.inf else None


def converted(value, unit, weight=False):
    scale = ({"kg": 1, "g": .001, "lb": .45359237} if weight else TO_CM).get(clean(unit).lower())
    n = number(value)
    return round(n * scale, 3) if n and scale else None


def va_value(raw, unit, *, weight=False):
    """Return the metric reading and its source label, including mixed imperial units."""
    text = clean(raw)
    unit = clean(unit).lower()
    if weight:
        return converted(text, unit, True), join([text, unit], " ")
    # Some fields repeat a unit in the number, others leave the unit column blank.
    suffix = re.search(r"(mm|cm|in|ft|[″\"′'])$", text, re.I)
    if suffix:
        explicit = {"″": "in", '"': "in", "′": "ft", "'": "ft"}.get(suffix[1], suffix[1].lower())
        if unit and unit != explicit:
            return None, text
        unit, value, label = explicit, text[:suffix.start()].strip(), text
    else:
        value, label = text, join([text, unit], " ")
    simple = converted(value, unit)
    if simple is not None or unit != "in":
        return simple, label
    feet = re.fullmatch(r"(\d+)\s*(?:ft|['′])\s*(.+)", value, re.I)
    inches = feet[2] if feet else value
    # Expand one vulgar fraction separately. Normalizing the entire string
    # would turn 19½ into 191/2 and lose the boundary between the numbers.
    if inches.endswith(tuple("¼½¾⅛⅜⅝⅞")):
        fraction = unicodedata.normalize("NFKC", inches[-1])
        inches = (inches[:-1] + " " + fraction).strip()
    mixed = re.fullmatch(r"(?:(\d+)\s+)?(\d+)[/⁄](\d+)", inches)
    if mixed:
        numerator, denominator = int(mixed[2]), int(mixed[3])
        if not 0 < numerator < denominator:
            return None, label
        amount = int(mixed[1] or 0) + numerator / denominator
    elif feet and re.fullmatch(NUM, inches):
        amount = float(inches.replace(",", "."))
    else:
        return None, label
    if feet:
        if amount >= 12:
            return None, label
        amount += int(feet[1]) * 12
    return converted(amount, "in"), label


def finish(numbers, basis, description, seat_label="", rail_label=""):
    """A single, explicit contract for every dimension adapter."""
    h = numbers.get("height")
    for key in ("seat_height", "seat_rail_height"):
        s = numbers.get(key)
        if s and (not h or not 15 <= s <= 90 or s >= h):
            numbers.pop(key)
    data = {axis + "_cm": numbers.get(axis) for axis in (*AXES, "seat_height", "seat_rail_height")}
    data.update(
        weight_kg=numbers.get("weight"),
        measurement_source=basis,
        measurement_text=clean(description) or None,
        seat_height_label=(clean(seat_label) or None) if data["seat_height_cm"] else None,
        seat_rail_label=(clean(rail_label) or None) if data["seat_rail_height_cm"] else None,
    )
    return data


def matches_record(row, measurements):
    """Compare all measurements in either source or published field names."""
    expected = measurements.copy()
    if "seat_rail_height_label" in row:
        if "seat_rail_label" in row:
            return False
        expected["seat_rail_height_label"] = expected.pop("seat_rail_label")
    return all(field in row and row[field] == value for field, value in expected.items())


def _labelled(text):
    # Only explicit heights, widths and depths. A diameter is not copied into two axes.
    match = re.search(
        rf"\bH(?:eight)?\.?\s*:?\s*({NUM})\s*cm\b[\s.,;]+"
        rf"W(?:idth)?\.?\s*:?\s*({NUM})\s*cm\b[\s.,;]+"
        rf"D(?:epth)?\.?\s*:?\s*({NUM})\s*cm\b", text, re.I
    )
    return match or TRIPLE.search(text)


def text_dimensions(text, basis):
    line = clean(text)
    match = _labelled(line)
    dims = dict(zip(AXES, map(number, match.groups()))) if match else {}
    # The Met and Smithsonian occasionally add the weight to the overall
    # metric tuple, or label it separately just after the tuple. Never take
    # an unlabelled API number, or a weight on a separate component line.
    if match and not re.search(r"\b(?:frame|seat|part|cushion|base|package|shipping)\b", line, re.I):
        amount = re.fullmatch(
            rf"(?:,\s*|\)?\s+weight:?\s*(?:{NUM}\s*lbs?\.?\s*\()?)({NUM})\s*kg\)?\.?",
            line[match.end():], re.I)
        if amount:
            dims["weight"] = number(amount[1])
    return finish(dims, basis, text)


def met_dimensions(r):
    text = clean(r.get("dimensions"))
    # The API's elementMeasurements sometimes stores freshly converted inches
    # to six decimals. Use the displayed metric precision for an overall triple.
    text_dims = text_dimensions(text, "Met · dimensions")
    structured = []
    for m in r.get("measurements") or []:
        if m.get("elementName") != "Overall":
            continue
        values = {k: number((m.get("elementMeasurements") or {}).get(k.title())) for k in AXES}
        if all(values.values()):
            structured.append({k: round(v, 1) for k, v in values.items()})
    if structured and not any(
        all(abs(row[k] - (text_dims[k + "_cm"] or 0)) <= .12 for k in AXES)
        for row in structured
    ):
        result = finish(structured[0], "Met · measurements / Overall", text)
    else:
        result = text_dims

    # Read metric values only. Never assign unlabelled dimensions of a seat
    # panel or an "Other" height to the seated person.
    match = re.search(
        rf"\b(?:H(?:eight|\.) of (?:upholstered )?seat|Height \(seat(?: height)?\)|"
        rf"seat height(?:, confirmed)?|seat: H\.)\s*:?\s*(?:[\d /]+ in\. \()?({NUM}) cm\b\)?", text, re.I)
    if match:
        seat = number(match[1])
        if seat and 15 <= seat <= 90 and seat < (result["height_cm"] or 0):
            result.update(seat_height_cm=seat, seat_height_label=match[0])
    return result


# Labels in these accessions place an independently numbered seat or rail
# measurement in the description of a different dimension.
VA_SEAT_NOTES = {"O118736", "O371936", "O130191", "O131701", "O1578864", "O371872", "O371873"}
VA_EXTENTS = {
    "height": {"at rest", "at lowest height", "including cushion"},
    "width": {"at feet; width across rails is 64cm", "at widest point including seat nails", "feet"},
    "depth": {
        "front to back", "including lean of seat back", "to front of feet", "at deepest point including nails",
        "measured at foot level", "deepest point is at the feet", "when unfolded · approximately", "leg knees",
        "from widest point of front leg to widest point of back leg", "maimum (along rockers)",
    },
}


def va_seat_note(note):
    """Read a standalone metric statement, preserving its measurement position."""
    if re.search(r"https?://", note, re.I):
        return None
    statements = list(re.finditer(
        rf"(?:^|[.;]\s+)(?P<label>(?:(?:upholstered )?seat height|height of seat)\s*:?\s*"
        rf"(?P<after>{NUM})\s*cm(?: at highest point| to the top of the rail)?|"
        rf"(?P<before>{NUM})\s*cm seat height|seat (?P<high>{NUM})\s*cm high)"
        rf"(?=$|[.;]| (?:Dimensions from catalogue|From catalogue|Measured on object)\b)",
        note, re.I))
    if len(statements) != 1:
        return None
    match = statements[0]
    label = match["label"]
    field = "seat_rail_height" if "rail" in label.lower() else "seat_height"
    return field, number(match["before"] or match["after"] or match["high"]), label


def va_basis(basis, note):
    """Carry explicit source limitations through to the normalised fields."""
    if "given for all six chairs" in note:
        basis += " · shared inventory dimensions for six chairs"
    if "Measurements of individual chairs need to be checked" in note:
        basis += " · handbook dimensions may vary across chairs"
    if re.search(r"\b(?:not checked|to be checked)\b", note, re.I):
        basis += " · not checked against object"
    if "Suspect it may be" in note:
        basis += " · height and width questioned by museum"
    if re.match(r"(?:dimensions|measurements) taken from\b", note, re.I) and "https://" in note:
        basis += " · external reference cited by museum"
    return basis


def va_dimensions(r):
    candidates = {}
    lines = []
    metric = {}
    imperial = set()
    direct = {}
    note_text = clean(r.get("dimensionsNote"))
    for d in r.get("dimensions") or []:
        typ = clean(d.get("dimension")).lower()
        if typ not in (*AXES, "weight"):
            continue
        part, qualifier, note = (clean(d.get(k)) for k in ("part", "qualifier", "note"))
        label = join([part, qualifier, note], " · ")
        desc = label.lower()
        raw = clean(d.get("value"))
        unit = clean(d.get("unit"))
        value, reading = va_value(raw, unit, weight=typ == "weight")
        if value is None:
            continue
        lines.append(join([typ.title(), reading, label], " "))
        rank = 0
        # Some "maximum across seat" widths and "top rail to front
        # feet" depths explicitly describe the object's full envelope.
        maximum = bool(re.search(r"\b(?:max(?:imum)?|greatest|full height|total|overall)\b",
                                 re.sub(r"\bby max\b", "", desc)))
        rail_depth = typ == "depth" and "rail" in desc and "front" in desc and "seat" not in desc
        if typ == "weight" and part.lower() == "high chair only":
            rank = 1
        elif part.lower() in {"cushion", "seat cushion", "back cushion"}:
            continue
        elif desc in VA_EXTENTS.get(typ, ()):
            rank = -1
        elif typ in ("width", "depth") and (maximum or rail_depth):
            rank = -1
        elif "seat" in desc or "rail" in desc:
            if typ != "height":
                continue
            if re.search("from seat to (?:the )?(?:back|top)|thickness|underside|including seat|of back|"
                         "height of seat back|to top rail", desc):
                continue
            rail = re.fullmatch(rf"Height of top of seat rail from the floor: ({NUM})\s*cm", note, re.I)
            if part.lower() == "seat" and rail:
                candidates.setdefault("seat_rail_height", []).append((0, number(rail[1]), note))
                typ, label = "seat_height", part
            elif "rail" in desc and "topmost point of seat" not in desc:
                typ = "seat_rail_height"
            elif re.search(r"\b(frame|part|block|slip|cushion only|board)\b", desc):
                continue
            elif "seat" in desc:
                typ = "seat_height"
                if re.search(r"\b(?:base of seat|without cushion|seat at front)\b", desc):
                    rank = 1
            else:
                continue
        elif re.search("stacked|collapsed|folded|without legs|floor to arm|without back|detached|underneath", desc):
            continue
        elif part and not re.match(
            r"^(?:whole\b|overall\b|total\b|max(?:imum)?\b|chair$|each\b|approx|including upholstery|"
            r"(?:from )?floor to top of (?:the )?back|at (?:feet|widest|knees|back feet|front|top)|"
            r"unfolded\b|including finials|from outside of front feet|across (?:chair|arms|front|top of back)|"
            r"front legs|width of front knees|depth at legs|from top of back to front|full height|"
            r"fully open|greatest|over (?:arm|knees|front of upholstery)|height including nail|"
            r"circa|with rod on second rung|front, maximum|base of feet to top)", part.lower()
        ):
            continue
        elif part.lower().startswith(("max", "overall", "whole", "total")):
            rank = -1
        if typ in AXES and unit == "cm" and not part and re.fullmatch(
                r"taken from (?:the )?oi?bject\.?", desc):
            # Prefer a complete dated set only. Several chairs can share
            # one record and an incomplete set must not override one axis.
            rank = 1
            date = (d.get("date") or {}).get("earliest")
            if date:
                direct.setdefault(date, []).append((typ, value, label))
        candidates.setdefault(typ, []).append((rank, value, label))
        if typ in AXES and unit in ("mm", "cm", "m"):
            metric.setdefault(typ, []).append((rank, value, label))
        if typ in AXES and unit in ("in", "ft"):
            imperial.add(typ)
    def select_field(typ, entries):
        # Multiple unqualified heights can include one smaller measurement
        # with no part name. It cannot be attributed to the seat.
        return min(entries, key=lambda x: (x[0], -x[1] if typ in AXES else 0))

    selected = {typ: select_field(typ, entries) for typ, entries in candidates.items()}
    # A historical note in inches can disagree with the metric dimensions.
    # Keep both transcriptions, but avoid building a hybrid across unit sets.
    basis = va_basis("V&A · dimensions", note_text)
    if imperial and len(metric) == len(AXES):
        selected.update({axis: select_field(axis, metric[axis]) for axis in AXES})
        basis += " · complete metric set"
    for date, readings in sorted(direct.items(), reverse=True):
        if len(readings) == 3 and {x[0] for x in readings} == set(AXES):
            selected.update({axis: (0, n, label) for axis, n, label in readings})
            basis += " · using complete object measurements " + date
            break
    values = {k: v[1] for k, v in selected.items()}
    if r.get("systemNumber") in VA_SEAT_NOTES | {"O119009"}:
        for d in r["dimensions"]:
            label = join([d.get(k) for k in ("part", "qualifier", "note")], " · ")
            seat = re.search(rf"\b(?:seat height|height of seat):?\s*({NUM})\s*cm\b", label, re.I)
            rail = re.search(rf"\b({NUM})\s*cm to top of seat rails?\b", label, re.I)
            if d["dimension"] not in ("Height", "Depth") or not (seat or rail):
                continue
            values[d["dimension"].lower()] = va_value(d["value"], d["unit"])[0]
            for field, match in (("seat_height", seat), ("seat_rail_height", rail)):
                if match:
                    values[field] = number(match[1])
                    selected[field] = (0, number(match[1]), match[0])
    extra = va_seat_note(note_text)
    if extra:
        field, n, label = extra
        lines.append("V&A dimensionsNote · " + label)
        if field not in values:
            values[field] = n
            selected[field] = (0, n, label)
    return finish(values, basis, join(lines, " | "),
                  selected.get("seat_height", (0, 0, ""))[2],
                  selected.get("seat_rail_height", (0, 0, ""))[2])


def nm_dimensions(attrs, approved_seat):
    data = attrs.get("Mål", {})
    text = join(data.get("items", []), " | ")
    children = data.get("children") or {}
    values = {}
    for axis, key in zip(AXES, "HBD"):
        # 'children' often describes the seat or another component. The
        # labelled main statement describes the whole object.
        match = re.search(rf"\b{key}\s*(?:x\s*)?({NUM})", text)
        if match and ("cm" in text or "mm" not in text and " m" not in text):
            values[axis] = number(match[1])
        elif not values and (triple := TRIPLE.fullmatch(text)):
            values = dict(zip(AXES, map(number, triple.groups())))
            break
    weight = (children.get("Vekt") or [""])[0]
    match = re.fullmatch(rf"({NUM})\s*(kg|g)", clean(weight))
    if match:
        values["weight"] = converted(*match.groups(), weight=True)
    if approved_seat:
        values["seat_height"] = number(approved_seat)
    return finish(values, "Nasjonalmuseet · Mål", join([text, weight], " | "), "STOLAR.csv · sete_ok=1")


def rm_dimensions(r, notation):
    values = {}
    lines = []
    for d in r.get("dimension", []):
        part = join(x["content"] for x in d.get("identified_by", []))
        kind = next((notation(x) for x in d.get("classified_as", []) if notation(x) in (*AXES, "weight")), "")
        code = d.get("unit", {}).get("id", "").rsplit("/", 1)[-1]
        if kind in AXES and code == "300379098":
            unit = "cm"
        elif kind == "weight" and code == "300379226":
            unit = "kg"
        else:
            continue
        value = converted(d.get("value"), unit, kind == "weight")
        if value is None:
            continue
        lines.append(join([kind.title(), d["value"], unit, part], " "))
        if part.lower() == "zitting" and kind == "height":
            kind = "seat_height"
        elif part.lower() not in ("", "geheel", "totaal", "stoel", "taboeret"):
            continue
        # When an unlabeled set includes both seat and total dimensions,
        # the smaller height is not an attributed measurement of the seat.
        values[kind] = max(values.get(kind, 0), value)
    return finish(values, "Rijksmuseum · dimension (max per whole axis)", join(lines, " | "), "zitting")


def cma_dimensions(r):
    text = clean(r.get("measurements"))
    raw = (r.get("dimensions") or {}).get("overall") or {}
    values = {k: converted(raw.get(k), "m") for k in AXES}
    if all(values.values()):
        return finish(values, "CMA · dimensions / overall (m)", text)
    return text_dimensions(text, "CMA · measurements")


def finna_seat(text):
    """An explicit height from the floor to a seat, even in a part-only record."""
    match = re.fullmatch(
        rf"(?:istumakorkeus,?|istuinkorkeus(?:,?\s+korkeus|,korkeus)?|istuimen korkeus(?: korkeus)?|"
        rf"istuin korkeus|korkeus, istuimen korkeus|(?:etu)?korkeus,?\s*"
        rf"\(?istu(?:in|inosa|inkorkeus|imen|imen etureuna|imen keskeltä)\)?)"
        rf"\s*:?\s*({NUM})\s*(cm|mm|m)\.?", clean(text), re.I)
    if match:
        return converted(*match.groups())


def finna_dimensions(lines):
    """Finnish LIDO statements. Use the largest unqualified whole axis.

    A second, smaller unlabelled height can be a seat or a different part.
    Only an explicit seat label counts as a seat observation.
    """
    values, seats = {}, {}
    axes = {"korkeus": "height", "leveys": "width", "syvyys": "depth", "pituus": "length",
            "takakorkeus": "rear_height", "etukorkeus": "front_height",
            "takaleveys": "rear_width", "etuleveys": "front_width"}
    # Split successive measurements only after a unit. In "selkänoja, korkeus"
    # the comma introduces the axis of the backrest, not the whole chair.
    parts = [part for line in lines for part in re.split(
        r"(?:(?<=cm)|(?<=mm)|(?<=\bm)|(?<=kg)|(?<=\bg)|(?<=\(koko esine\)))"
        r"(?:\.?[,;]\s*|\.?\s+)(?=(?:(?:etu|taka)?(?:korkeus|leveys)|syvyys|pituus|"
        r"istuin(?:korkeus|leveys|syvyys)|istumakorkeus|istuimen korkeus|paino)\b)",
        clean(line), flags=re.I)]
    for item in parts:
        text = clean(item).lower()
        match = re.fullmatch(
            rf"((?:etu|taka)?(?:korkeus|leveys)|syvyys|pituus)"
            rf"(?:(?:,\s*|\s+)(?:suurin|edessä|max\.?|maksimi|takana|ylhäältä|tuoli|palli|etu|taka|\(kokonais\)))?"
            rf"\s*:?\s*({NUM})\s*(cm|mm|m)(?:\s*\(koko esine\))?\.?", text)
        weight = re.fullmatch(rf"paino\s*:?\s*({NUM})\s*(kg|g)", text)
        if match:
            axis = axes[match[1]]
            n = converted(match[2], match[3])
            if n is not None:
                values[axis] = max(values.get(axis, 0), n)
        elif seat_cm := finna_seat(text):
            seats[seat_cm] = clean(item)
        elif weight:
            values["weight"] = converted(*weight.groups(), weight=True)
    basis = "Finna · measurements (max per whole axis)"
    # A named rear height is a vertical extent. It is distinct from a
    # measurement of the backrest alone. Front height is not seat height.
    if "height" not in values and values.get("rear_height", 0) > values.get("front_height", 0):
        values["height"] = values["rear_height"]
        basis += " · takakorkeus (rear height)"
    if "width" not in values and {"front_width", "rear_width"} <= values.keys():
        values["width"] = max(values["front_width"], values["rear_width"])
        basis += " · etuleveys and takaleveys (larger of front and rear widths)"
    # A few museums name the whole third axis length, particularly on
    # rockers. Require both of the other axes to be stated separately.
    if "depth" not in values and {"width", "height", "length"} <= values.keys():
        values["depth"] = values["length"]
        basis += " · pituus (length as depth)"
    seat = ""
    if len(seats) == 1:
        values["seat_height"], seat = next(iter(seats.items()))
    return finish(values, basis, join(lines, " | "), seat)


def mia_dimensions(text):
    """Use the overall H × W × D line. Cross-check paired metric and imperial figures."""
    label = clean(text)
    basis = "Mia · dimension (H × W × D)"
    line = next((clean(s) for s in (text or "").splitlines() if clean(s)), "")
    measured = TRIPLE.search(line)
    inches = r"\d+(?:[- ]\d+/\d+)?"
    imperial = re.match(
        rf"^(?:H\.\s*)?({inches})\s*[×x]\s*(?:W\.\s*)?({inches})\s*[×x]\s*"
        rf"(?:D\.\s*)?({inches})\s*in(?:\.|ches)?\b\.?", line, re.I)
    if re.search(r"\b(?:object part|seat only|chair back|frame only|diameter)\b", line, re.I):
        return finish({}, basis, label)
    converted_values = []
    if imperial:
        for token in imperial.groups():
            count, *fraction = re.split("[- ]", token)
            value = int(count)
            if fraction:
                top, bottom = map(int, fraction[0].split("/"))
                if not 0 < top < bottom:
                    return finish({}, basis, label)
                value += top / bottom
            converted_values.append(round(value * 2.54, 3))
    if measured:
        metric = [number(s) for s in measured.groups()]
        if not all(metric) or any(abs(cm - check) > .25 for cm, check in zip(metric, converted_values)):
            return finish({}, basis, label)
        return finish(dict(zip(AXES, metric)), basis, label)
    # Never infer units for an unlabelled string or assign a single cm value to three axes.
    if imperial and imperial.end() == len(line) and re.match(r"^H\.", line, re.I):
        return finish(dict(zip(AXES, converted_values)), basis + " · in to cm", label)
    return finish({}, basis, label)
