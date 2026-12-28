"""Index explicit measurements of furniture parts alongside the original labels.

The six existing seat fields remain the source for the 2.0 comparison. Additional
statements are read only from the museum measurement text, never the mesh.
"""
import re

from .measurements import NUM, converted, finna_dimensions, finna_seat
from .unit_pairs import IMPERIAL, METRIC, comparison

SEAT_FIELDS = ("seat_height", "seat_rail_height", "seat_width", "seat_depth",
               "seat_front_width", "seat_back_width")
FI = {
    "istuin syvyys": "seat_depth",
    "istuin edestä leveys": "seat_front_width",
    "istuin takaa leveys": "seat_back_width",
    "istuimen leveys leveys": "seat_width",
    "leveys, istuimen leveys": "seat_width",
    "hartia leveys": "shoulder_width",
    "leveys, pienin, istuin": "seat_min_width",
    "istuin edestä, leveys": "seat_front_width",
    "istuin, syvyys": "seat_depth",
    "selkänoja, korkeus": "back_height",
    "korkeus, selkänoja": "back_height",
    "selkänoja, leveys": "back_width",
    "leveys, selkänoja": "back_width",
    "leveys, selusta": "back_width",
    "korkeus, käsinojaan": "arm_height",
    "korkeus, jalkojen": "leg_height",
    "korkeus (jalat)": "leg_height",
}
# Keep maximum, approximate and named measuring points in the original label.
# Full matches prevent a longer statement about two different parts matching.
VA = {
    "seat_frame_height": ("Height", r"(?:of )?seat frame"),
    "seat_base_front_height": ("Height", r"to base of seat \(front\)"),
    "seat_front_height": ("Height", r"seat at front"),
    "seat_without_cushion_height": ("Height", r"of (?:upholstered seat, excluding|seat without) cushion"),
    "without_cushion_height": ("Height", r"without cushion"),
    "including_cushion_height": ("Height", r"including cushion"),
    "cushion_height": ("Height", r"of cushion, (?:approx\., )?across projecting braid edges|"
                                r"cushion · approx · measurements taken from object by max donnelly\."),
    "arm_front_height": ("Height", r"of arm at front"),
    "seat_back_height": ("Height", r"height of seat back"),
    "leg_height": ("Height", r"leg|to top of leg"),
    "front_rail_width": ("Width", r"front seat rail"),
    "side_rail_depth": ("Depth", r"side seat rail"),
    "seat_frame_depth": ("Depth", r"seat frame"),
    "seat_front_width": ("Width", r"seat at front"),
    "seat_back_width": ("Width", r"seat at back"),
    "seat_behind_arms_width": ("Width", r"seat \(behind arm-supports\)"),
    "upholstered_seat_width": ("Width", r"upholstered seat"),
    "upholstered_seat_depth": ("Depth", r"upholstered seat"),
    "at_seat_depth": ("Depth", r"at seat"),
    "cushion_width": ("Width", r"cushion · approx · measurements taken from object by max donnelly\."),
    "cushion_depth": ("Depth", r"cushion · approx · measurements taken from object by max donnelly\."),
    "top_back_width": ("Width", r"(?:at|across) top of back"),
    "bottom_back_width": ("Width", r"approx\., at bottom of back"),
    "back_frame_width": ("Width", r"of back-frame"),
    "between_arms_width": ("Width", r"between arms"),
    "front_legs_width": ("Width", r"(?:across )?front legs"),
    "back_legs_width": ("Width", r"across back legs"),
    "at_legs_depth": ("Depth", r"depth at legs|maximum depth \(at legs\)"),
    "back_direct_height": ("Height", r"direct(?: height|,) of back"),
    "back_sloping_height": ("Height", r"sloping(?: height|,) of back"),
    "back_width": ("Width", r"of chair-back|at widest point of chair-back|across chair back \(maximum\)"),
    "across_arms_width": ("Width", r"of arms|over arms|at widest point \(across arms\)|"
                                   r"maximum \(across arms\)|(?:width measured at widest point )?across arms"),
    "across_arm_ends_width": ("Width", r"(?:across|at) arm-ends"),
    "feet_depth": ("Depth", r"(?:depth )?at feet\.?|maximum \(at feet\)|from front feet to back feet|"
                            r"measured at foot level|deepest point is at the feet"),
    "feet_width": ("Width", r"(?:at )?feet|at back feet and front feet"),
    "front_feet_width": ("Width", r"(?:at|from outside of|across) front feet"),
    "back_feet_width": ("Width", r"at back feet"),
    "front_knees_width": ("Width", r"at front knees|width of front knees"),
    "seat_canted_depth": ("Depth", r"of seat, along canted side|along canted side of seat(?:, (?:to back of stuffing-cover|"
                                  r"including braid projecting at back|incl projecting braid at back))?"),
    "seat_component_height": ("Height", r"seat · (?:seat part|approx\.)"),
    "seat_component_width": ("Width", r"seat · (?:seat part|approx\.)"),
    "seat_component_depth": ("Depth", r"seat · (?:seat part|approx\.)"),
}
for part in ("back cushion", "seat cushion", "back rest", "back board", "front board"):
    for axis in ("Height", "Width", "Depth"):
        name = part.replace(" ", "_") + "_" + axis.lower()
        # One V&A measurement spells the seat cushion "Seat cusion".
        VA[name] = (axis, "seat cush?ion" if name == "seat_cushion_height" else part)

# The Met gives pairs without axis labels. Do not infer height, width or depth
# from their order. Some of the seat panels include a fringe.
MET_PAIR = re.compile(rf"\b(back|seat|cushion):?\s+({NUM})\s*[x×]\s*({NUM})\s+cm\b"
                      r"(?: \(including fringe\))?(?=\.|;|,|$)", re.I)
SMITHSONIAN_CUSHION = re.compile(r"H x W x D \(Cushion\): [\d /×]+ in\. "
                                  rf"\(({NUM}) × ({NUM}) × ({NUM}) cm\)")
MIA_COMPONENT = re.compile(
    rf"{IMPERIAL}\s*\({METRIC}\) \((?:(seat cushion|back cushion)|"
    r"object part, (chair body|chair back|chair seat) \([a-z]\))\)", re.I)


def extra(source, text):
    if source == "FI":
        if cm := finna_seat(text):
            return "seat_height", cm
        match = re.fullmatch(rf"(.+?):?\s+({NUM})\s*(cm|mm|m)", text, re.I)
        if match and (kind := FI.get(match[1].lower())):
            return kind, converted(match[2], match[3])
    elif source in ("VA", "RM"):
        match = re.fullmatch(rf"(Height|Width|Depth) ({NUM}) (mm|cm|m) (.+)", text)
        if not match:
            return
        axis, raw, unit, label = match.groups()
        cm = converted(raw, unit)
        if source == "RM":
            if axis == "Height" and label == "kussen":
                return "cushion_height", cm
            return
        label = re.sub(r"^(?:approx\., )?maximum, ", "", label.lower())
        for kind, (expected, pattern) in VA.items():
            if expected == axis and re.fullmatch(pattern, label):
                return kind, cm


def readings(row):
    """Values, source fields and verbatim labels. Retain competing levels separately."""
    for kind in SEAT_FIELDS:
        cm, label = row.get(kind + "_cm"), row.get(kind + "_label")
        if cm is not None:
            if not label:
                raise ValueError("Missing measurement evidence for " + row["id"])
            yield kind, cm, kind + "_cm", label
    # Only the current labelled length. The 2020 catalogue repeats all six.
    for entry in row.get("dimension_readings") or []:
        if entry["source"] == "object_page" and entry["axis"] == "back_length":
            yield "back_length", entry["value_cm"], "dimension_readings", entry["label"] + " " + entry["text"]
    for text in (row.get("measurement_text") or "").split(" | "):
        if row["museum"] == "MET":
            for match in MET_PAIR.finditer(text):
                values = [converted(v, "cm") for v in match.groups()[1:]]
                if all(values):
                    for index, cm in enumerate(values, 1):
                        yield f"{match[1].lower()}_extent_{index}", cm, "measurement_text", match[0]
        if row["museum"] == "NMAAHC" and (triple := SMITHSONIAN_CUSHION.fullmatch(text)):
            values = [converted(v, "cm") for v in triple.groups()]
            if all(values):
                for axis, cm in zip(("height", "width", "depth"), values, strict=True):
                    yield "cushion_" + axis, cm, "measurement_text", text
        if row["museum"] == "MIA":
            for match in MIA_COMPONENT.finditer(text):
                # These component triples have no explicit axis labels.
                # A seat panel's thickness is not a height from the floor.
                part = (match[7] or match[8]).lower().replace(" ", "_")
                values = [converted(v, "cm") for v in match.groups()[3:6]]
                if all(values) and all((comparison("extent", inch, cm, cm) or {}).get("status") == "consistent"
                                       for inch, cm in zip(match.groups()[:3], values, strict=True)):
                    for index, cm in enumerate(values, 1):
                        yield f"{part}_extent_{index}", cm, "measurement_text", match[0]
        # V&A includes independent statements in a single measurement note.
        if row["museum"] == "VA" and ";" in text:
            points = {"depth of seat": "seat_depth", "width of seat within the arm supports": "seat_inner_width",
                      "distance from seat to top of crest": "seat_to_crest",
                      "distance from top of seat to bottom of stretcher": "seat_to_stretcher"}
            for clause in text.split("; "):
                match = re.fullmatch(rf"([^:]+): ({NUM})\s*cm", clause)
                if match and (kind := points.get(match[1].lower())) and row.get(kind + "_cm") is None:
                    yield kind, converted(match[2], "cm"), "measurement_text", clause
        item = extra(row["museum"], text)
        if not item or item[1] is None:
            continue
        kind, value = item
        if kind in SEAT_FIELDS and row.get(kind + "_cm") is not None:
            continue
        yield kind, value, "measurement_text", text


def scale_warning(row):
    """Recheck Finna's overall axes without splitting the part name from its axis."""
    if row["museum"] != "FI":
        return False
    parsed = finna_dimensions(row["measurement_text"].split(" | "))
    return any(parsed[k] != row[k] for k in ("height_cm", "width_cm", "depth_cm"))


def reviewed_height(items):
    heights = [(cm, label) for kind, cm, _, label in items if kind == "seat_height"]
    if len(heights) == 1 and 15 <= heights[0][0] <= 90:
        return heights[0]
    return None, None


def flags(row, levels, diff, uncertain):
    """Exploratory review list. Never use these flags to trim the fixed analysis."""
    if uncertain:
        yield "part_dimensions"
    if levels["surface_status"] == "sparse":
        yield "sparse"
    if diff is not None and abs(diff) > 10:
        yield "large_gap"
    small, large = levels["inner_cm"], levels["outer_cm"]
    if small is not None and large is not None and abs(round(small - large, 2)) > 10:
        yield "patch_shift"
    cm = levels["surface_cm"]
    if cm is not None:
        if cm > .8 * row["height_cm"] and row["type_en"] != "stool":
            yield "near_top"
        if cm < .24 * row["height_cm"]:
            yield "near_floor"


def review(row, levels):
    seat, label = reviewed_height(readings(row))
    warning = scale_warning(row)
    model = levels["surface_cm"]
    diff = None if warning or seat is None or model is None else round(model - seat, 4)
    return dict(review_flags="|".join(flags(row, levels, diff, warning)),
                reviewed_seat_height_cm=seat, reviewed_seat_height_label=label, reviewed_difference_cm=diff)
