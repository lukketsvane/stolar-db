"""Resolve the mesh source independently of the holding museum.

The archive still contains the original LFS references, including for chairs
whose original model failed review. A reviewed reconstruction must match the
specific photograph and raw mesh that were compared with the museum object.
"""

import re

from .common import FACTS, clean
from .inputs import read_json

DEFAULT_THRESHOLD = 25
ARCHIVE_METHOD = "Hunyuan3D-2"
NEW_METHOD = "TripoSR"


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
    return row["museum"] in ("VA", "NM") and review is None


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
    if row["archived_image_url"] and row["museum"] not in ("VA", "NM"):
        raise ValueError("Unexpected archive reference for " + key)
    reference = "archive" if row["archived_image_url"] else "museum"
    if (review["reference"] != reference or review["image_sha256"] != row["image_sha256"]
            or not re.fullmatch(r"[a-f0-9]{64}", review["image_sha256"])):
        raise ValueError("Reviewed photograph has changed for " + key)
    expected = review["source_mesh_sha256"]
    if not re.fullmatch(r"[a-f0-9]{64}", expected) or mesh_sha256 is not None and mesh_sha256 != expected:
        raise ValueError("Reviewed raw mesh has changed for " + key)
