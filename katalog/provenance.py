"""Resolve the mesh source independently of the holding museum.

The archive still contains the original LFS references, including for chairs
whose original model failed review. A reviewed reconstruction must match the
specific photograph and raw mesh that were compared with the museum object.
"""

import math
import re

from .common import FACTS, clean
from .inputs import archive_ids, read_json
from .schema import FOOT_CORNERS, FRAME_REPAIRS

DEFAULT_THRESHOLD = 25
ARCHIVE_METHOD = "Hunyuan3D-2"
NEW_METHOD = "TripoSR"
FRAME_FIELDS = ("x1_mm", "y1_mm", "z1_mm", "x2_mm", "y2_mm", "z2_mm", "radius_mm",
                "arc_y_mm", "arc_z_mm")


def foot_dimensions(height_mm, review):
    """Bound the vertical change below the reviewed height."""
    if (not isinstance(review, list) or len(review) != 5 or
            any(type(n) not in (int, float) or not math.isfinite(n) for n in review)):
        raise ValueError("Expected a cut height and four reviewed gaps in millimetres")
    cap, *gaps = review
    if (not .06 * height_mm <= cap <= .30 * height_mm or min(gaps) != 0 or
            not 4 <= max(gaps) <= min(50, .06 * height_mm, .21 * cap)):
        raise ValueError("Foot adjustment exceeds review limits")
    return cap, gaps


def foot_fit(correction):
    """Distinguish the reviewed floor fit from other geometry or pose edits."""
    if correction and "linked_feet" in correction:
        if correction["linked_feet"] is not True or "feet_mm" not in correction:
            raise ValueError("A linked frame requires a reviewed set of four foot gaps")
        return "linked_frame"
    return "separate_legs" if correction and "feet_mm" in correction else "unchanged"


def foot_adjustments(row, correction):
    """Report the distances before levelling in the final orientation of the model."""
    fit = foot_fit(correction)
    if fit == "unchanged":
        return []
    if not clean(correction.get("reason")):
        raise ValueError("Foot adjustments require a documented review")
    cap, gaps = foot_dimensions(row["height_cm"] * 10, correction["feet_mm"])
    # On linked frames, we add new rails after fitting. Keep the four floor
    # contacts isolated. On separate legs the whole adjustment must stay
    # below every repaired rail to preserve its published anchors and radius.
    limit = min(.06 * row["height_cm"], 4.5) if fit == "linked_frame" else cap
    for key in FRAME_REPAIRS:
        for span in correction.get(key, []):
            rise = abs(span[7]) if len(span) == 9 else 0
            if min(span[1], span[4]) - span[6] - rise <= limit:
                raise ValueError("Foot adjustment overlaps a repaired section")
    return [dict(corner=corner, gap_mm=gap, fixed_above_mm=cap)
            for corner, gap in zip(FOOT_CORNERS, gaps, strict=True)]


def repair_dimensions(span, *, back_rail):
    """Expand a straight span or validate a shallow, bowed chair-back rail."""
    if (not isinstance(span, (list, tuple)) or len(span) not in (7, 9)
            or not all(type(n) in (int, float) and math.isfinite(n) for n in span)):
        raise ValueError("Invalid repair dimensions")
    if len(span) == 7:
        return (*span, 0, 0)
    # At the halfway point the two signed offsets are relative to the chord.
    length = math.dist(span[:3], span[3:6])
    if not back_rail or not 0 < math.hypot(*span[7:]) <= min(45, .20 * length):
        raise ValueError("Only short, shallow arcs on back rails are supported")
    return tuple(span)


def geometry_reviews(directory=FACTS, *, path=None):
    """Apply the inverse of any horizontal input flip after all fitted-space edits.

    Manual repair coordinates belong to the fitted model before this last step.
    Derive the inverse from the actual photo recipe so it cannot get out of sync.
    """
    edits = read_json(path or directory / "geometry_review.json")
    for key, change in edits.items():
        if "restore_handedness" in change:
            raise ValueError("Reflections must come from the photo review for " + key)
    for key, options in read_json(directory / "foreground_review.json").items():
        if not options.get("mirror"):
            continue
        if options["mirror"] is not True:
            raise ValueError("Invalid photo reflection for " + key)
        change = edits.get(key, {})
        note = "Undo the horizontal reflection used during reconstruction"
        if change:
            note = change["reason"].rstrip(".") + ". " + note
        edits[key] = dict(change, reason=note, restore_handedness=True)
    return edits


def frame_repairs(row, correction):
    """Describe the reviewed additions in the same order the mesh builder applied them."""
    if not correction:
        return []
    result = []
    for field, kind in FRAME_REPAIRS.items():
        for raw in correction.get(field, []):
            span = repair_dimensions(raw, back_rail=kind == "back_rail")
            if (not clean(correction.get("reason"))
                    or not 3 <= span[6] <= 23 or math.dist(span[:3], span[3:6]) <= span[6] * 3):
                raise ValueError("Invalid frame repair for " + row["id"])
            mid = [(a + b) / 2 + u for a, b, u in zip(span[:3], span[3:6], (0, *span[7:]))]
            for x, y, z in (span[:3], span[3:6], mid):
                if not (abs(x) < row["width_cm"] * 5 and 0 < y < row["height_cm"] * 10
                        and abs(z) < row["depth_cm"] * 5):
                    raise ValueError("Repair anchor outside fitted bounds for " + row["id"])
            if correction.get("restore_handedness"):
                span = (-span[0], span[1], span[2], -span[3], *span[4:])
            result.append(dict(kind=kind, **dict(zip(FRAME_FIELDS, span))))
    if len(result) > 4 or any(r in result[:i] for i, r in enumerate(result)):
        raise ValueError("Excess or repeated frame repairs for " + row["id"])
    return result


def reviews(directory=FACTS):
    return read_json(directory / "reconstruction_review.json")


def component_reviews(directory=FACTS):
    """A parts review applies to one exact exported mesh, independent of the source."""
    decisions = read_json(directory / "component_review.json")
    for key, item in decisions.items():
        if (not isinstance(item, dict) or set(item) != {"kind", "model_sha256", "note"}
                or item["kind"] not in ("assembly", "detail")
                or not isinstance(item["model_sha256"], str)
                or not re.fullmatch("[0-9a-f]{64}", item["model_sha256"])
                or not isinstance(item["note"], str) or not clean(item["note"])):
            raise ValueError("Invalid component review for " + key)
    return decisions


def component_note(review, components, model_sha256):
    """A reviewed multipart model can change even when the object ID stays the same."""
    if not review:
        if components != 1:
            raise ValueError("Separate components need review")
        return None
    if components <= 1 or review["model_sha256"] != model_sha256:
        raise ValueError("Stale component review")
    return review["note"]


def archived_mesh(row, review):
    return review is None and row["museum"] in ("VA", "NM") and row["id"] in archive_ids()


def threshold(review):
    return DEFAULT_THRESHOLD if review is None else review["threshold"]


def validate_review(row, review, *, mesh_sha256=None):
    """Reject a review applied to another source, photo, surface or method."""
    key = row["id"]
    if review is None:
        if bool(row["archived_image_url"]) != archived_mesh(row, None):
            raise ValueError("Unexpected photo reference for " + key)
        return
    fields = {"method", "threshold", "reference", "image_sha256", "source_mesh_sha256", "reason"}
    if set(review) != fields or review["method"] != NEW_METHOD:
        raise ValueError("Unknown reconstruction settings for " + key)
    level = review["threshold"]
    if type(level) is not int or not 1 <= level <= 100:
        raise ValueError("Invalid surface threshold for " + key)
    if not isinstance(review["reason"], str) or not clean(review["reason"]):
        raise ValueError("Missing review reason for " + key)
    if row["archived_image_url"] and not archived_mesh(row, None):
        raise ValueError("Unexpected archive reference for " + key)
    reference = "archive" if row["archived_image_url"] else "museum"
    if (review["reference"] != reference or review["image_sha256"] != row["image_sha256"]
            or not re.fullmatch(r"[a-f0-9]{64}", review["image_sha256"])):
        raise ValueError("Reviewed photograph has changed for " + key)
    expected = review["source_mesh_sha256"]
    if not re.fullmatch(r"[a-f0-9]{64}", expected) or mesh_sha256 is not None and mesh_sha256 != expected:
        raise ValueError("Reviewed raw mesh has changed for " + key)
