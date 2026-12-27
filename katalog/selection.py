"""Apply the model and source-photo review to the reproducible candidate set."""

import argparse
from collections import Counter
from pathlib import Path

from . import acquisition, colours, concordance, editions, kanto, marks, nasjonal, readings, unit_pairs, views
from .archive import originals
from .catalogue import reasons
from .common import FACTS, by_id, clean, fingerprint, hashfile, read_rows, write_rows
from .contact import seat_plan, weight_label
from .groups import memberships
from .index_terms import search_terms
from .inputs import read_json, select_snapshot, write_json
from .makers import for_chair, profiles
from .provenance import (ARCHIVE_METHOD, NEW_METHOD, archived_mesh, component_note, component_reviews,
                         foot_adjustments, foot_fit, frame_repairs, geometry_reviews, reviews, threshold, validate_review)
from .schema import COLUMNS, MORPHOLOGY


def photo_groups(keys, pairs):
    """Group similar reference photos to aid splitting without inferring design identity."""
    parent = {key: key for key in keys}

    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for pair in pairs:
        a, b = pair["left"], pair["right"]
        if a not in parent or b not in parent:
            continue
        if pair["distance"] <= 5 and pair["mean_abs_error"] <= 12:
            x, y = root(a), root(b)
            parent[max(x, y)] = min(x, y)
    group = {key: root(key) for key in parent}
    sizes = Counter(group.values())
    return {key: (value, sizes[value]) for key, value in group.items()}


def history_fields(row, historical):
    """Keep the original Met helper and its return fields for downstream clients."""
    fields = editions.compare(row, historical, {})
    return {name: fields[name] for name in ("met_history_dating", "met_history_changes")}


def model_issues(metric, parts):
    if metric["scale_ratio"] > 1.75:
        yield "excessive_axis_scaling"
    if metric["largest_component_fraction"] < (.50 if parts else .85):
        yield "fragmented_model"
    if not .003 <= metric["solid_fraction"] <= .9:
        yield "implausible_solid_fraction"
    if metric["triangles"] < 1000:
        yield "insufficient_detail"
    if metric["open_edges"] or metric["nonmanifold_edges"]:
        yield "invalid_topology"


def assets(row, metric, checked, parts, *, reconstruction=None, correction=None):
    key, museum = row["id"], row["museum"]
    if key != metric["id"] or key != checked["id"]:
        raise ValueError("Wrong asset identifiers for " + key)
    for field in ("sha256", "preview_sha256", "signature", "vertices", "triangles", "method", "bytes"):
        if metric[field] != checked[field]:
            raise ValueError(f"Stale {field} for {key}")
    if checked["zero_area_triangles"] or checked["open_edges"] or checked["nonmanifold_edges"]:
        raise ValueError("Invalid mesh for " + key)
    validate_review(row, reconstruction, mesh_sha256=metric["source_mesh_sha256"])
    original = archived_mesh(row, reconstruction)
    if checked["method"] != (ARCHIVE_METHOD if original else NEW_METHOD):
        raise ValueError("Unknown reconstruction for " + key)
    if bool(metric["source_mesh_url"]) != original:
        raise ValueError("Incorrect raw mesh reference for " + key)
    return {
        "model_method": checked["method"], "model_units": "metres", "model_up": "+Y",
        "reconstruction_threshold": None if original else threshold(reconstruction),
        "reconstruction_note": reconstruction["reason"] if reconstruction else None,
        "geometry_note": correction["reason"] if correction else None,
        "frame_repairs": frame_repairs(row, correction),
        "foot_fit": foot_fit(correction),
        "foot_adjustments": foot_adjustments(row, correction),
        "model_path": f"models/{museum}/{key}.glb", "model_sha256": checked["sha256"],
        "model_bytes": checked["bytes"], "source_mesh_sha256": metric["source_mesh_sha256"],
        "source_mesh_url": metric["source_mesh_url"], "separate_parts_reviewed": bool(parts),
        "component_note": component_note(parts, checked["components"], checked["sha256"]),
        "preview_path": f"preview/{museum}/{key}.webp",
        "scale_ratio": metric["scale_ratio"],
        **{k: checked[k] for k in ("shape_sha256", "vertices", "triangles", "vertex_colors",
                                   "components", "largest_component_fraction",
                                   "surface_area_m2", "solid_fraction", *MORPHOLOGY, "preview_sha256", "preview_bytes")},
    }


def merge(row, photo, model, history, v1, maker_index=None, image_index=None, kanto_index=None, matches=None,
          norwegian=None, dimension_index=None):
    if photo["id"] != row["id"] or photo["image_sha256"] != row["image_sha256"]:
        raise ValueError("Source photograph mismatch: " + row["id"])
    old = v1.get(row["id"], {})
    if row["museum"] == "FI":
        credits, attached = kanto.for_chair(row, kanto_index)
    else:
        credits, attached = row["makers"], for_chair(row, maker_index)
    result = {
        **row, **acquisition.fields(row), **seat_plan(row), "weight_label": weight_label(row), **photo, **model,
        **editions.compare(row, history, norwegian), **readings.fields(row, old, dimension_index),
        "makers": credits, "maker_profiles": attached, "search_terms": search_terms(row),
        "dimension_checks": unit_pairs.compare(row),
        "other_images": views.for_chair(row, photo, image_index),
        "legacy_type": clean(old.get("type")) or None,
        "legacy_style": clean(old.get("style")) or None,
        "legacy_page_url": old.get("legacy_page_url"),
    }
    result["seat_rail_height_label"] = result.pop("seat_rail_label")
    result["maker_matches"] = concordance.for_chair(result, matches)
    return result


def remove_repeats(records, reviewed, rejected):
    """Keep a reviewed representative if several accessions share a photograph."""
    used = set()
    for group in reviewed:
        if len(set(group)) != len(group) or used.intersection(group):
            raise ValueError("Conflicting photo review groups")
        used.update(group)
        available = [key for key in group if key in records]
        for key in available[1:]:
            rejected[key] = ["same_photo_variant:" + available[0]]
            del records[key]
    seen = {}
    for key in sorted(records):
        row = records[key]
        handles = [(f, row[f]) for f in ("image_sha256", "pixel_sha256", "shape_sha256", "source_mesh_sha256",
                                         "preview_sha256", "model_sha256")]
        handles.append(("accession", (row["institution"], row["accession"].casefold())))
        for handle in handles:
            if handle in seen:
                rejected[key] = ["shared_" + handle[0] + ":" + seen[handle]]
                del records[key]
                break
        else:
            for handle in handles:
                seen[handle] = key


def select_release(cache, *, allow_pending=False, directory=FACTS):
    from . import projections, similarity
    from .photo_audit import validate

    expected, exclusions = select_snapshot(directory)
    rows = by_id(read_rows(cache / "working.jsonl"))
    if rows != expected:
        raise ValueError("The working catalogue differs from the input snapshot. Run katalog.inputs first.")
    photos = by_id(read_rows(cache / "photos.jsonl"))
    pairs = list(read_rows(cache / "photo_pairs.jsonl"))
    validate(rows, photos, pairs)
    history = editions.met_index(directory)
    norwegian = nasjonal.history(directory)
    dimension_index = readings.index(directory)
    if dimension_index.keys() != {k for k, r in rows.items() if r["museum"] == "NM"}:
        raise ValueError("Norwegian dimension snapshot and candidate IDs differ")
    maker_index = profiles(directory)
    kanto_index = kanto.index(directory)
    if kanto_index.keys() - rows.keys():
        raise ValueError("KANTO credit refers to an unknown object")
    matches = concordance.index(directory)
    if matches.keys() - rows.keys():
        raise ValueError("Maker match refers to an unknown object")
    mark_index = marks.index(directory)
    if mark_index.keys() - rows.keys():
        raise ValueError("Marks refer to unknown objects")
    image_index = views.index(directory)
    if image_index.keys() - rows.keys():
        raise ValueError("Supplementary photographs refer to unknown objects")
    v1 = originals()
    model_reviews = read_json(directory / "model_review.json")
    image_reviews = read_json(directory / "image_review.json")
    components = component_reviews(directory)
    corrections = geometry_reviews(directory)
    reconstructions = reviews(directory)
    reviewed = set(model_reviews) | set(components) | set(corrections) | {k for group in image_reviews for k in group}
    reviewed.update(reconstructions)
    if reviewed - rows.keys():
        raise ValueError(f"Unexpected review keys: {sorted(reviewed - rows.keys())[:10]}")
    rotations = read_json(directory / "rotations.json") if (directory / "rotations.json").exists() else {}
    rejected, chosen, pending = {}, {}, {}
    for key, row in rows.items():
        if key in model_reviews:
            rejected[key] = [model_reviews[key]]
            continue
        if list(reasons(row)):
            raise ValueError("Ineligible candidate: " + key)
        path = cache / "quality" / (key + ".json")
        checked = cache / "checks" / (key + ".json")
        if not path.exists():
            pending[key] = "missing_model"
            continue
        metric = read_json(path)
        parts = components.get(key)
        assembly = bool(parts and parts["kind"] == "assembly")
        issues = list(model_issues(metric, assembly))
        if issues:
            rejected[key] = issues
            continue
        if not checked.exists():
            pending[key] = "unchecked"
            continue
        checks = read_json(checked)
        reconstruction = reconstructions.get(key)
        signature = fingerprint(row, rotations.get(key), corrections.get(key), reconstruction)
        if metric["signature"] != signature or checks["sha256"] != metric["sha256"]:
            pending[key] = "stale"
            continue
        if not {"components", "largest_component_fraction"} <= checks.keys():
            pending[key] = "unchecked_components"
            continue
        if not MORPHOLOGY.keys() <= checks.keys():
            pending[key] = "unchecked_shape"
            continue
        # A repair may split coincident edges into independent shells. Apply
        # the same limits to the delivered geometry as to the input mesh.
        issues = list(model_issues({**metric, **checks}, assembly))
        if issues:
            rejected[key] = issues
            continue
        if checks["components"] > 1 and not parts:
            pending[key] = "component_review"
            continue
        if row["museum_model_url"]:
            museum_path = cache / "museum-glb" / (key + ".glb")
            if hashfile(museum_path) != row["museum_model_sha256"]:
                raise ValueError("Official museum model digest mismatch: " + key)
        model = assets(row, metric, checks, parts, reconstruction=reconstruction, correction=corrections.get(key))
        chosen[key] = merge(row, photos[key], model, history, v1, maker_index, image_index,
                            kanto_index, matches, norwegian, dimension_index)
        chosen[key]["marks"] = marks.for_chair(row, mark_index)

    if pending and not allow_pending:
        problem = sorted(pending.items())[:5]
        raise ValueError(f"Pending checks on {len(pending)} objects: {problem}")
    remove_repeats(chosen, image_reviews, rejected)
    groups = photo_groups(chosen, pairs)
    for key, row in chosen.items():
        row["photo_group_id"], row["photo_group_size"] = groups[key]
    seating = memberships(chosen.values(), read_json(directory / "seating_groups.json"))
    neighbors = similarity.compute(chosen.values(), cache, pilot=allow_pending)
    projections.attach(chosen.values(), cache)
    palettes = colours.index(directory)
    ordered = []
    for key, row in sorted(chosen.items()):
        row["photo_palette"] = colours.for_chair(row, palettes)
        row["shape_neighbors"] = neighbors[key]
        row["catalogue_groups"] = seating[key]
        if row.keys() != COLUMNS.keys():
            raise ValueError(f"Schema mismatch for {key}: {row.keys() ^ COLUMNS.keys()}")
        ordered.append({field: row[field] for field in COLUMNS})

    missing = v1.keys() - rows.keys() - exclusions.keys()
    for key in missing:
        exclusions[key] = ["unavailable_source_record"]
    report = {
        "released": len(ordered), "candidates": len(rows), "observations": len(rows) + len(exclusions) - len(missing),
        "archive_only": len(missing), "source_exclusions": exclusions, "model_and_photo_exclusions": rejected,
        "pending": pending,
    }
    return ordered, report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--allow-pending", action="store_true", help="Write pilot files separately while building")
    args = p.parse_args()
    rows, report = select_release(args.cache, allow_pending=args.allow_pending)
    prefix = "pilot-" if args.allow_pending else ""
    write_rows(args.cache / (prefix + "selected.jsonl"), rows)
    write_json(args.cache / (prefix + "selection.json"), report)
    print("Selected", len(rows), "Pending", dict(Counter(report["pending"].values())))
    print(dict(Counter(r["museum"] for r in rows)))
    print("Withheld", dict(Counter(reason.split(":")[0] for rs in report["model_and_photo_exclusions"].values()
                                  for reason in rs)))


if __name__ == "__main__":
    main()
