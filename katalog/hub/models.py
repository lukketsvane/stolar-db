"""Re-index the intact 2.0 assets and add only separately reviewed reconstructions."""

import re
from zipfile import ZipFile

from .. import (
    check_assets,
    colours,
    groups,
    inputs,
    marks,
    photo_audit,
    projections,
    provenance,
    publish,
    records,
    release,
    selection,
    similarity,
    views,
)
from ..common import DATA, FACTS, by_id, fingerprint, hashfile, read_rows, safe_id
from ..inspect_glb import inspect, unpack
from ..schema import COLUMNS
from . import catalogue

REVIEWS = FACTS / "hub" / "reconstructions.jsonl.gz"
BUNDLE = DATA.parent / "hub" / "reconstructions.zip"


def original(folder):
    hashes, count = publish.verify(folder)
    if (hashes[publish.MANIFEST] != catalogue.BASE_MANIFEST or count != 4241
            or hashes["catalogue.jsonl"] != hashfile(DATA / "catalogue.jsonl")):
        raise ValueError("Expected the published STOLAR 2.0.0 edition")
    return by_id(read_rows(folder / "catalogue.jsonl"))


def reference(source, position, primary, alternate):
    """Resolve exactly the image whose pixels were measured at source ingestion."""
    key = source["id"]
    if type(position) is not int or position < 0:
        raise ValueError("Invalid image position on " + key)
    if not position:
        row, photo = dict(source), primary[key]
    else:
        info = alternate[key]
        if (any(info[k] != source[k] for k in ("id", "accession", "source_id"))
                or position > len(info["images"])):
            raise ValueError("Wrong alternate image on " + key)
        image = info["images"][position - 1]
        if not views.matches(source, image):
            raise ValueError("Invalid alternate image on " + key)
        row = dict(source, image_url=image["image_url"], image_sha256=image["sha256"],
                   image_rights=image["image_rights"], image_credit=image["image_credit"])
        photo = dict(id=key, image_sha256=image["sha256"], pixel_sha256=image["pixel_sha256"],
                     phash=image["phash"], image_width_px=image["width_px"], image_height_px=image["height_px"])
    historic = (row["museum"] == "FI" and row.get("year_to") and row["year_to"] <= 1925
                and not row["object_rights"] and row["image_credit"] and row["image_credit"].strip()
                and row["image_rights"] == "https://creativecommons.org/licenses/by/4.0/")
    if (row["image_sha256"] != photo["image_sha256"] or photo["id"] != key or row["archived_image_url"]
            or not historic and row["museum"] not in {"CH", "CMA", "MET", "MIA", "MKG", "NMAAHC", "NMAH"}):
        raise ValueError("Unexpected photo provenance on " + key)
    return row, photo


def checked_palette(row, sample):
    key = row["id"]
    sha = row["image_sha256"]
    options = colours.settings(key, sha, inputs.read_json(FACTS / "foreground_review.json"),
                               inputs.read_json(FACTS / "palette_review.json"))
    if (options or sample["id"] != key or sample["image_sha256"] != sha
            or sample["signature"] != colours.signature(sha, options) or sample["pixels"] < 100
            or not re.fullmatch("[0-9a-f]{64}", sample["mask_sha256"])):
        raise ValueError("Review new colour measurements on " + key)
    colours.validate(sample["photo_palette"])
    return sample


def reviewed(row, photo, data, glb, preview, project):
    """Check the GLB independently of its old review and join to the pinned facts."""
    key = row["id"]
    metric, review, edit = data["metrics"], data["review"], data["correction"]
    provenance.validate_review(row, review, mesh_sha256=metric["input_digest"])
    if (metric["signature"] != fingerprint(row, None, edit, review)
            or data["id"] != key or data["accession"] != row["accession"]):
        raise ValueError("Inconsistent model evidence on " + key)
    checked = check_assets.verify(row, metric, glb, preview)
    if checked["components"] != 1 or list(selection.model_issues(metric | checked, False)):
        raise ValueError("Incomplete or distorted reconstruction on " + key)
    assets = selection.assets(row, metric, checked, None, reconstruction=review, correction=edit)
    result = selection.merge(row, photo, assets, None, {})
    result["marks"] = marks.for_chair(row)
    result["photo_palette"] = checked_palette(row, data["palette"])["photo_palette"]
    inspect(glb, result, measure_shape=False)
    _, vertices, _, faces, _ = unpack(glb)
    result.update(projections.measure(project(vertices, faces, result), projections.pitch(result)))
    return result


def additions(folder, project, decisions, archive):
    evidence = by_id(decisions)
    selected, _ = inputs.select_snapshot()
    old = inputs.read_json(FACTS / "model_review.json")
    primary = by_id(read_rows(FACTS / "photos.jsonl.gz"))
    alternate = views.index()
    rows, files = {}, set()
    with ZipFile(archive) as assets:
        for key, data in sorted(evidence.items()):
            if old.get(key) not in catalogue.FIT_ONLY or key in catalogue.WITHHELD:
                raise ValueError("Object not eligible for a model review: " + key)
            row, photo = reference(selected[key], data["position"], primary, alternate)
            # Use the same reviewed evidence as the catalogue-only record. In
            # particular, Finna's full seat label includes its measurement type.
            row = catalogue.refreshed(row)
            if not data["position"] and data["review"]["threshold"] == provenance.DEFAULT_THRESHOLD:
                raise ValueError("Reused an unsuccessful reconstruction on " + key)
            stem = safe_id(row["museum"]) + "/" + safe_id(key)
            paths = ["models/" + stem + ".glb", "preview/" + stem + ".webp"]
            if any(assets.getinfo(name).file_size > 8 << 20 for name in paths):
                raise ValueError("Unexpected asset size")
            blob, image = (assets.read(name) for name in paths)
            rows[key] = reviewed(row, photo, data, blob, image, project)
            for name, content in zip(paths, (blob, image), strict=True):
                path = folder / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as out:
                    out.write(content)
                files.add(name)
        if sorted(assets.namelist()) != sorted(files):
            raise ValueError("Unexpected archive contents")
    return rows


def regroup(rows, extra):
    """Keep prior near-photo links, reject unresolved links involving a new photo."""
    keys = sorted(rows)
    if extra:
        for left, right, _ in photo_audit.neighbours([rows[k] for k in keys]):
            if keys[left] in extra or keys[right] in extra:
                raise ValueError(f"Review these reference photos together: {keys[left]}, {keys[right]}")
    edges = (p for p in read_rows(FACTS / "photo_pairs.jsonl.gz")
             if p["left"] not in extra and p["right"] not in extra)
    photos = selection.photo_groups(rows, edges)
    members = groups.memberships(list(rows.values()))
    for key, row in rows.items():
        row["photo_group_id"], row["photo_group_size"] = photos[key]
        row["catalogue_groups"] = members[key]


def stage(source, folder, original_rows, library, *, decisions, archive=BUNDLE, cache=None):
    selected = {key: dict(r) for key, r in catalogue.corrected_v2(original_rows).items()}
    for row in selected.values():
        for k in ("model_path", "preview_path"):
            release.hardlink(source / row[k], folder / row[k])
    extra = additions(folder, projections.projector(library), decisions, archive) if decisions else {}
    if selected.keys() & extra.keys():
        raise ValueError("A reviewed addition would overwrite an existing model")
    selected.update(extra)
    regroup(selected, extra)
    if cache is not None:
        cache.mkdir(parents=True, exist_ok=True)
    features = {k: similarity.feature(folder / r["model_path"], r["model_sha256"], cache)
                for k, r in selected.items()}
    neighbors = similarity.nearest(features, {k: r["photo_group_id"] for k, r in selected.items()})
    result = []
    for key, row in sorted(selected.items()):
        row["shape_neighbors"] = neighbors[key]
        if row.keys() != COLUMNS.keys():
            raise ValueError(f"Unexpected fields on {key}: {row.keys() ^ COLUMNS.keys()}")
        result.append({k: row[k] for k in COLUMNS})
    palettes = colours.index() | {r["id"]: r["palette"] for r in decisions}
    edits = provenance.geometry_reviews() | {r["id"]: r["correction"] for r in decisions}
    records.validate(result, palettes=palettes, corrections=edits)
    return result
