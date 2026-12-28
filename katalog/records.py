"""Validate documented metadata and cross-field invariants on an assembled catalogue."""

from collections import Counter, defaultdict
from functools import lru_cache

from . import (acquisition, chicago, colours, concordance, context, editions, getty, groups, hamburg, history, kanto, makers, marks,
               mobilier, morphology, nasjonal, projections, readings, unit_pairs, victoria, views, vocabulary, walters, wien)
from .archive import originals
from .catalogue import TYPES, date_kind, reasons
from .met_dates import interpretation as met_component_dates
from .common import safe_id
from .contact import seat_plan, weight_label
from .index_terms import search_terms
from .provenance import (ARCHIVE_METHOD, DEFAULT_THRESHOLD, component_note, component_reviews,
                         foot_adjustments, foot_fit, frame_repairs, geometry_reviews)
from .seating import primary_type, type_terms
from .schema import COLUMNS, SEARCH_KINDS, SEATS, VERSION, json_schema


@lru_cache(maxsize=1)
def validator():
    from jsonschema import Draft202012Validator
    schema = json_schema()
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def check_row(row, *, parts=None, corrections=None, palettes=None):
    key = safe_id(row["id"])

    def expect(ok, why):
        if not ok:
            raise ValueError(f"{key}: {why}")

    error = next(validator().iter_errors(row), None)
    if error:
        raise ValueError(f"{key}: {list(error.absolute_path)} {error.message[:200]}")
    for issue in reasons(row):
        raise ValueError(f"{key}: {issue}")
    expect(acquisition.fields(row)["acquisition_method"] == row["acquisition_method"],
           "Acquisition method does not match source evidence")
    expect(row["type_terms"] == type_terms(row), "Incorrect seating type evidence")
    expect(row["type_en"] == primary_type(row["type_terms"]) and row["type"] == TYPES[row["type_en"]],
           "Inconsistent type labels")
    expect((row["maker_status"] == "named") == bool(row["makers"]), "Conflicting maker status")
    expect(row["maker_matches"] == concordance.for_chair(row), "Incorrect maker match")
    linked = [p["authority"] for p in row["maker_profiles"]]
    expected = dict.fromkeys(m["authority"] for m in row["makers"] if m["authority"] in linked)
    expect(linked == list(expected), "Unlinked, repeated or misplaced maker profile")
    for profile in row["maker_profiles"]:
        aliases = profile["aliases"]
        expect(len(aliases) == len(set(aliases)) and profile["name"] not in aliases, "Repeated maker name")
        if row["museum"] == "VA":
            url = f"https://api.vam.ac.uk/v2/{profile['kind']}/{profile['authority']}"
            expect(profile["url"] == url, "Wrong V&A authority")
        if row["museum"] == "NM":
            expect(makers.same_nasjonal_creator(profile["authority"], profile["url"]),
                   "Wrong Nasjonalmuseet authority")
        if row["museum"] == "RM":
            expect(profile["url"] == profile["authority"], "Wrong museum authority")
    status = "recorded" if row["places"] else "culture_only" if row["culture"] else "unrecorded"
    expect(row["location_status"] == status, "Conflicting location status")
    expect(all(r["name"] in row["places"] for r in row["place_relations"]), "Unlinked place")
    expect(all(r["name"] in row["materials"] for r in row["material_authorities"]), "Unlinked material")
    vocabulary.validate(row)
    if row["museum"] == "MET":
        dates = met_component_dates(row["source_dating"], row["source_year_to"])
        if dates:
            expected = dict(dating=row["source_dating"], date_source="objectDate",
                            year_from=row["source_year_from"], year_to=row["source_year_to"])
            expected.update(dates)
            expect(all(row[k] == v for k, v in expected.items()) and row["date_kind"] == date_kind(expected),
                   "Incorrect dates for Met chair components")
        else:
            expect(not row["date_events"], "Unknown Met component dates")
    if row["museum"] == "MNF":
        mobilier.validate(row)
    if row["museum"] == "JPGM":
        getty.validate(row)
    if row["museum"] == "MV":
        victoria.validate(row)
    if row["museum"] == "AIC":
        chicago.validate(row)
    if row["museum"] == "WAM":
        walters.validate(row)
    if row["museum"] == "WM":
        wien.validate(row)
    if row["museum"] == "MKG":
        hamburg.validate(row)
    if row["museum"] == "FI":
        kanto.validate(row)
    expect(row["marks"] == marks.for_chair(row), "Mark differs from its museum entry")
    context.validate(row)
    history.validate(row)
    editions.validate(row)
    views.distinct(row, row, row["other_images"], strict=True)
    colours.validate(row["photo_palette"])
    expect(row["photo_palette"] == colours.for_chair(row, palettes), "Palette differs from the reference photograph")
    expect(row["search_terms"] == search_terms(row), "Search terms differ from source evidence")
    expect(row["dimension_checks"] == unit_pairs.compare(row), "Dimension checks differ from the source measurements")
    expect(row["accession"] not in row["part_numbers"], "Part number repeats main accession")
    for link in row["related_objects"]:
        expect(link["source_id"] != row["source_id"], "Object links to itself")
        if row["museum"] == "VA":
            expect(link["url"] == f"https://collections.vam.ac.uk/item/{link['source_id']}/",
                   "Wrong related museum object")
        if row["museum"] == "MIA":
            expect(link["url"] == f"https://collections.artsmia.org/art/{link['source_id']}",
                   "Wrong related museum object")
    for name, value in row.items():
        if isinstance(value, str):
            expect(value == value.strip() and "\x00" not in value, "Unclean text in " + name)
        elif isinstance(value, list) and value and isinstance(value[0], str):
            expect(len(value) == len(set(value)), "Duplicate terms in " + name)
    expect(all(row[key] == value for key, value in seat_plan(row).items()),
           "Seat dimensions differ from the source measurements")
    for part in SEATS:
        value = row[part + "_cm"]
        label = row[part + "_label"]
        expect((value is None) == (label is None), "Missing measurement evidence for " + part)
        if value is None:
            continue
        if part.endswith("height"):
            expect(15 <= value <= 90 and value < row["height_cm"], "Invalid " + part)
        else:
            axis = "width_cm" if part.endswith("width") else "depth_cm"
            expect(10 <= value <= row[axis], "Invalid " + part)
    expect(row["weight_kg"] is None or row["weight_kg"] > 0, "Invalid weight")
    expect(row["weight_label"] == weight_label(row), "Weight evidence does not match the source")
    expect(bool(row["museum_model_sha256"]) == bool(row["museum_model_url"]), "Missing museum model link")
    old = originals().get(key)
    legacy = old is not None
    readings.validate(row, old or {})
    if row["museum"] == "NM" and not legacy:
        nasjonal.validate(row, nasjonal.history().get(key))
    if legacy:
        expect(row["museum"] in ("NM", "VA") and old["legacy_page_url"] == row["legacy_page_url"] and
               old["museum_url"].rstrip("/") == row["museum_url"].rstrip("/"), "Wrong legacy page")
    else:
        expect(row["legacy_page_url"] is None, "Unexpected legacy page")
    original = row["model_method"] == ARCHIVE_METHOD
    expect(not original or legacy, "Unexpected reconstruction source")
    expect(bool(row["source_mesh_url"]) == original, "Incorrect original mesh link")
    expect(not original or row["archived_image_url"], "Missing archived image link")
    expect(legacy or not row["archived_image_url"], "Unexpected archived image link")
    expect((row["reconstruction_threshold"] is None) == original, "Incorrect surface extraction settings")
    if original:
        expect(row["reconstruction_note"] is None, "Unexpected replacement of archived geometry")
    elif legacy or row["reconstruction_threshold"] != DEFAULT_THRESHOLD:
        expect(row["reconstruction_note"], "Missing reconstruction review")
    expect(.003 <= row["solid_fraction"] <= .9 and row["surface_area_m2"] > 0, "Unexpected model density")
    try:
        morphology.validate(row)
        projections.validate(row)
    except ValueError as error:
        raise ValueError(f"{key}: {error}") from error
    if corrections is None:
        corrections = geometry_reviews()
    edit = corrections.get(key)
    expect(row["geometry_note"] == (edit["reason"] if edit else None), "Stale geometry note")
    expect(row["frame_repairs"] == frame_repairs(row, edit), "Incorrect frame repair coordinates")
    expect(not row["frame_repairs"] or row["components"] == 1, "Disconnected repaired frame")
    expect(row["foot_fit"] == foot_fit(edit), "Incorrect foot fit")
    expect(row["foot_adjustments"] == foot_adjustments(row, edit), "Incorrect foot adjustments")
    expect(not row["foot_adjustments"] or row["components"] == 1, "Disconnected adjusted legs")
    review = (component_reviews() if parts is None else parts).get(key)
    expect(row["separate_parts_reviewed"] == (row["components"] > 1), "Incorrect component review flag")
    expect(row["component_note"] == component_note(review, row["components"], row["model_sha256"]),
           "Incorrect description of separate parts")
    limit = .5 if review and review["kind"] == "assembly" else .85
    expect(row["largest_component_fraction"] >= limit, "Unreviewed fragments")
    expect(row["model_path"] == f"models/{row['museum']}/{key}.glb", "Wrong GLB path")
    expect(row["preview_path"] == f"preview/{row['museum']}/{key}.webp", "Wrong preview path")


def validate(rows, *, palettes=None, corrections=None):
    """Validate all records together, including hashes and photo grouping."""
    from . import similarity

    if not rows:
        raise ValueError("The catalogue is empty")
    seen, photo_groups, profiles = {}, defaultdict(list), {}
    exhibitions = {}
    memberships = groups.memberships(rows)
    parts = component_reviews()
    if corrections is None:
        corrections = geometry_reviews()
    for row in rows:
        check_row(row, parts=parts, corrections=corrections, palettes=palettes)
        key = row["id"]
        if row["catalogue_groups"] != memberships[key]:
            raise ValueError(f"Inconsistent catalogue group at {key}")
        for item in row["history_events"]:
            if item["source_id"]:
                identifier = item["source"], item["source_id"]
                if exhibitions.setdefault(identifier, item) != item:
                    raise ValueError(f"Inconsistent exhibition at {key}")
        for profile in row["maker_profiles"]:
            identity = row["museum"], profile["authority"]
            if profiles.setdefault(identity, profile) != profile:
                raise ValueError(f"Inconsistent maker profile at {key}")
        names = ["id", "image_sha256", "pixel_sha256", "image_url", "shape_sha256", "model_sha256",
                 "source_mesh_sha256", "preview_sha256", "model_path", "preview_path"]
        handles = [(field, row[field]) for field in names]
        handles.extend([("inventory", (row["institution"], row["accession"].casefold())),
                        ("source_id", (row["museum"], row["source_id"]))])
        for handle in handles:
            if handle in seen:
                raise ValueError(f"Duplicate {handle[0]}: {seen[handle]} and {key}")
            seen[handle] = key
        photo_groups[row["photo_group_id"]].append(row)
    for key, group in photo_groups.items():
        if key != min(row["id"] for row in group) or any(row["photo_group_size"] != len(group) for row in group):
            raise ValueError("Inconsistent photo grouping: " + key)
    similarity.validate(rows)


def summary(rows):
    def count(field):
        return sum(1 for r in rows if r[field] is not None and not (isinstance(r[field], list) and not r[field]))

    def histogram(values):
        return dict(sorted(Counter(values).items()))

    def distribution(field):
        return histogram(row[field] for row in rows)

    def bounds(field):
        values = [r[field] for r in rows if r[field] is not None]
        return dict(min=min(values), max=max(values)) if values else None

    return {
        "version": VERSION, "entries": len(rows), "fields": len(COLUMNS),
        "institutions": distribution("institution"), "sources": distribution("museum"),
        "acquisition_methods": histogram(r["acquisition_method"] for r in rows if r["acquisition_method"]),
        "accession_years": count("accession_year"), "acquisition_statements": count("acquisition_statement"),
        "seating_types": distribution("type_en"), "method": distribution("model_method"),
        "type_terms": histogram(t["label_en"] for row in rows for t in row["type_terms"]),
        "multiple_types": sum(len(row["type_terms"]) > 1 for row in rows),
        "material_groups": histogram(m for r in rows for m in r["material_groups"]),
        "photo_colours": histogram(label for row in rows
                                   for label in {s["family"] for s in row["photo_palette"]}),
        "photo_swatches": sum(len(row["photo_palette"]) for row in rows),
        "rights": distribution("image_rights"), "maker_status": distribution("maker_status"),
        "maker_authorities": len({(row["museum"], p["authority"]) for row in rows for p in row["maker_profiles"]}),
        "maker_groups": len({m["group_id"] for r in rows for m in r["maker_matches"]}),
        "term_languages": histogram(t["language"] for r in rows for t in r["term_links"] if t["language"]),
        "linked_terms": histogram(t["kind"] for r in rows for t in r["term_links"]),
        "marks": histogram(item["source_field"] for row in rows for item in row["marks"]),
        "dimension_readings": histogram(d["source"] for r in rows for d in r["dimension_readings"]),
        "dimension_checks": histogram(c["status"] for r in rows for c in r["dimension_checks"]),
        "dimension_notes": sum(any(c["status"] != "consistent" for c in r["dimension_checks"]) for r in rows),
        **{kind + "_mentions": histogram(t["label_en"] for r in rows for t in r["search_terms"]
                                         if t["kind"] == kind)
           for kind in SEARCH_KINDS},
        "associations_by_role": histogram(t["role"] for r in rows for t in r["associated_entities"]),
        "history_events": histogram(t["kind"] for r in rows for t in r["history_events"]),
        "citations": sum(len(r["bibliography"]) for r in rows),
        "location_status": distribution("location_status"), "date_kinds": distribution("date_kind"),
        "date_notes": histogram(r["date_note"] for r in rows if r["date_note"]),
        "measured_ranges": {k: bounds(k) for k in ["height_cm", "width_cm", "depth_cm", "year_from", "year_to",
                                                   "weight_kg", *(s + "_cm" for s in SEATS)]},
        "populated": {key: count(key) for key in COLUMNS},
        "model_bytes": sum(row["model_bytes"] for row in rows),
        "preview_bytes": sum(row["preview_bytes"] for row in rows),
        "triangles": sum(row["triangles"] for row in rows),
        "model_vertex_colors": sum(row["vertex_colors"] for row in rows),
        "frame_repairs": histogram(edit["kind"] for row in rows for edit in row["frame_repairs"]),
        "rebuilt_archive_models": sum(bool(r["legacy_page_url"]) and r["model_method"] != ARCHIVE_METHOD
                                      for r in rows),
        "historical_comparisons": count("met_history_dating"),
        "earlier_catalogues": histogram(r["earlier_catalogue"] for r in rows if r["earlier_catalogue"]),
        "catalogue_differences": histogram(d["field"] for r in rows for d in r["catalogue_differences"]),
        "catalogue_groups": groups.counts(rows),
        "seating_group_members": sum(map(groups.in_suite, rows)),
        "photo_groups": len({row["photo_group_id"] for row in rows}),
        "other_images": sum(len(row["other_images"]) for row in rows),
        "other_image_files": len({p["sha256"] for row in rows for p in row["other_images"]}),
        "other_image_rights": histogram(p["image_rights"] for row in rows for p in row["other_images"]),
        "multi_object_photo_groups": len({row["photo_group_id"] for row in rows if row["photo_group_size"] > 1}),
    }
