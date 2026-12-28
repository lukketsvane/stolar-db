"""One tidy row per object, with separate credits and part measurements.

The 2.0 catalogue remains an immutable input. Original museum facts can
qualify without an image or a model. A failed object or dimension review
cannot be overridden by a successful model reconstruction.
"""
import re
import unicodedata
from urllib.parse import urlsplit

from .. import part_measurements, unit_pairs
from ..catalogue import MATERIALS, TAGS, normalize, reasons
from ..common import FACTS, read_rows, safe_id
from ..contact import seat_plan
from ..inputs import read_json, select_snapshot
from ..measurements import finna_dimensions, va_dimensions
from . import aic, cooper, moma

VERSION = "2.3.0"
BASE = "stolar-v2.0.0"
BASE_MANIFEST = "d57b2cf8e52eadaa8972df5768fa76b91e2de112cbc9f5714fa8cf8edab17ca7"
ORIGINAL = "stolar_2_0"
EXTENDED = "museum_register"
MOMA = "moma"
AIC = "chicago"
NEW = "finna"
COOPER = "cooper_2015"
MET = "met_open_access"
SMITHSONIAN = "smithsonian_open_access"
MINNEAPOLIS = "minneapolis"
CLEVELAND = "cleveland"
MPLUS = "mplus"
JOCONDE = "joconde"
SCIENCE = "science_museum_group"
SWEDISH = "swedish_history_museums"
ORIGINS = {MOMA, AIC, COOPER, NEW, MET, SMITHSONIAN, MINNEAPOLIS, CLEVELAND,
           MPLUS, JOCONDE, SCIENCE, SWEDISH, ORIGINAL, EXTENDED}
AXES = ("height_cm", "width_cm", "depth_cm")
KEYS = ("id", "title", "type_en", "type", "institution", "museum", "accession", "dating", "year_from",
        "year_to", "date_source", "medium", *AXES, "seat_height_cm", "seat_height_label", "measurement_source",
        "measurement_text", "source_id", "museum_url", "record_url", "credit_line")
MODEL = ("model_method", "model_path", "preview_path")
COLUMNS = ("id", "title", "type_en", "institution", "dating", "makers", "medium", "material_groups", *AXES,
           "seat_height_cm", "has_3d", "dimension_status", "museum", "accession", "type", "year_from",
           "year_to", "date_source", "seat_height_label", "measurement_source", "measurement_text",
           "credit_line", "source_id", "museum_url", "record_url", "title_scope", "measurement_scope", *MODEL, "origin")
# These reasons only concern image delivery or the quality of a reconstruction.
# A new model must pass its own review even for an eligible catalogue entry.
FIT_ONLY = {"incomplete_model", "distorted_form", "extraneous_geometry", "invalid_source_mesh",
            "background_artifact", "missing_glb"}
PHOTO_ONLY = {"cropped", "cropped_reference", "obstructed", "orientation", "orientation_or_obstruction",
              "poor_reference", "small_image", "repeated_photo", "same_image_variant",
              "shared_image_url", "shared_image_sha256", "missing_source_image",
              "invalid_image_url", "invalid_image_rights"}
# A singular type label can describe a group or part, especially for
# multi-part accessions. Retain separately numbered members of sets.
WITHHELD = {
    "O10416": "footstool",
    "O1156226": "booster_seat",
    # Same three measurements for unrelated cast iron and upholstered
    # chairs. Both are unusually wide and need independent confirmation.
    "O1176403": "uncertain_width", "O34913": "uncertain_width",
    "MET-1660": "uncertain_height", "MET-451441": "possible_miniature",
    "RM-20022769": "possible_bench",
    "RM-200145130": "two_chairs", "RM-200145133": "two_chairs",
    "RM-20021493": "two_chairs", "RM-20021494": "two_chairs",
    "MET-204093": "different_readings_for_each_member",
    "CH-1968-158-2-a_e": "multiple_chairs", "CH-1951-88-1-a_e": "multiple_chairs",
    "CH-1968-114-1-a_c": "part_dimensions",
    "FI-museovirasto.7FCBE7BB7C07355F52F8A6C0D1FB4222": "possible_bench",
    "FI-lappeenrannanmuseot.1179F633-D834-4230-A931-FC8EE53A88BD": "walking_stick",
}
# The back height, seat width and seat depth are labelled part dimensions.
# They cannot support overall scaling or a comparable set of three axes.
PART_ONLY = {"FI-vantaa.esine-979-1", "FI-vantaa.esine-979-2"}


def normalized(value):
    return unicodedata.normalize("NFC", " ".join(value.split())) if isinstance(value, str) else value


def suite_scope(title):
    """Identify explicit furniture-suite wording. A design series or a room name alone is insufficient."""
    if re.search(r"\b(?:suite of furniture|neuvotteluhuoneen tuolit)\b", title, re.I):
        return "group"
    if re.search(r"\b(?:from a six-piece dining room suite|appartenant au mobilier de|"
                 r"kalustoon kuuluva|(?:ruokailuhuoneen|makuuhuoneen) kalusto|"
                 r"onderdeel van een ameublement|serie van (?:4 stoelen|acht stuks)|"
                 r"(?:arm)?stoel Kops-ameublement)\b", title, re.I):
        return "member"
    return None


def title_scope(title):
    """Identify literal group wording. Do not infer a number of physical chairs."""
    if re.match(r"^(?:pair of |set of |(?:two|four) (?:arm)?chairs?\b|two stools?\b)", title, re.I):
        return "group"
    if re.search(r"\b(?:one of|part of (?:a |the )?(?:set|suite|pair)|pair with|from a (?:dining )?set|"
                 r"\d+ of \d+)\b", title, re.I):
        return "member"
    if re.search(r"\b(?:(?:arm|side)?chairs|stools|set of \w+|\d+ *kpl)\b", title, re.I):
        return "group"
    return suite_scope(title) or "unmarked"


def measurement_scope(row):
    """Mark explicit per-member labels independently of the catalogue title."""
    if row["museum"] == "MET":
        text = row["measurement_text"]
        if re.match(r"^(?:Overall \(each\)|Each\b)", text, re.I):
            return "each"
        labels = re.findall(r"Overall \((\.\d+)\):", text)
        if len(labels) > 1:
            # 2.0 fitted the first of the numbered chairs. Check the reference
            # and all three values before describing the dimensions this way.
            first = unit_pairs.read_pair(text.split(";")[0])
            if (not first or any(label not in row["accession"] for label in labels)
                    or [float(token) for token in first[1]] != [row[k] for k in AXES]):
                raise ValueError("Check separately measured members of " + row["id"])
            return "first_member"
    return "unmarked"


def materials(row):
    """Prefer the reviewed model facets. Supplement free-text media by name."""
    if row.get("material_groups"):
        return list(row["material_groups"])
    medium = row["medium"]
    groups = {label for label, pattern in TAGS if pattern.search(medium)}
    if row.get("museum") == "MPLUS":
        if re.search(r"\bleather imitation\b", medium, re.I):
            groups.discard("leather")
            groups.add("synthetic leather")
        if re.search(r"\bcarbon fibre\b", medium, re.I):
            groups.add("composite")
        if re.search(r"\bjute\b", medium, re.I):
            groups.add("plant fibre")
    if re.search(r"\b(?:plexiglas[s]?|lucite|ultradur)\b", medium, re.I):
        groups.add("polymer")
    if re.search(r"\bmolybdenum\b", medium, re.I):
        groups.add("metal")
    if re.search(r"\bkryssfinér\b", medium, re.I):
        groups.add("wood")
    return [label for label in MATERIALS if label in groups]


def metadata(row, *, paired=False):
    """Project checked catalogue evidence without carrying photo metadata."""
    if (set(reasons(row)) - PHOTO_ONLY - {"missing_image_credit"}
            or any(row.get(k) for k in ("image_url", "archived_image_url", "image_credit",
                                        "image_rights", "image_sha256", "museum_model_url"))):
        raise ValueError("Unexpected media or incomplete metadata on " + row["id"])
    row.update(seat_plan(row))
    row["seat_rail_height_label"] = row.pop("seat_rail_label")
    names = list(KEYS) + ["makers"]
    for field in part_measurements.SEAT_FIELDS[1:]:
        names.extend([field + "_cm", field + "_label"])
    record = {k: row[k] for k in names}
    if paired:
        checks = unit_pairs.compare(record)
        if len(checks) != 3 or any(c["status"] != "consistent" for c in checks):
            raise ValueError("Unverified unit pairs on " + row["id"])
        record["dimension_checks"] = checks
    return record


def identity(row):
    """Match exact museum keys. Never merge two chairs merely by title or designer."""
    return (("id", safe_id(row["id"])),
            ("source", row["museum"], row["source_id"]),
            ("accession", normalized(row["institution"]).casefold(), normalized(row["accession"]).casefold()),
            ("permalink", row["museum_url"].rstrip("/")))


def eligible(row, previous):
    if not previous or not previous <= FIT_ONLY | PHOTO_ONLY or row["id"] in WITHHELD:
        return False
    if set(reasons(row)) - PHOTO_ONLY:
        return False
    if row["museum"] == "FI" and part_measurements.scale_warning(row):
        return False
    # A pair is one catalogue entry. Include a previously withheld pair only
    # when all three checked dimensions explicitly refer to each member.
    if title_scope(row["title"]) == "group":
        checks = unit_pairs.compare(row)
        if (measurement_scope(row) != "each" or len(checks) != 3
                or any(c["status"] != "consistent" for c in checks)):
            return False
    return True


def refreshed(row):
    """Keep the V&A dimensionsNote beside the three checked dimensions.

    Source https://api.vam.ac.uk/v2/museumobject/O133263 (W.115-1937),
    recordModificationDate 2025-04-16. Only the missing note is added.
    """
    if row["id"] == "O133263":
        values = (("Height", "110.5"), ("Width", "57.5"), ("Depth", "50"))
        dims = [dict(dimension=axis, value=n, unit="cm") for axis, n in values]
        parsed = va_dimensions(dict(dimensions=dims, dimensionsNote="seat height 45cm"))
        if (row["accession"] != "W.115-1937" or any(row[k] != parsed[k] for k in AXES)
                or row["measurement_text"] != parsed["measurement_text"].split(" | V&A")[0]
                or row["seat_height_cm"] is not None or parsed["seat_height_cm"] != 45):
            raise ValueError("Check the updated V&A measurement evidence")
        return row | parsed
    if row["museum"] == "FI":
        return row | finna_dimensions(row["measurement_text"].split(" | "))
    return dict(row)


def additional(original):
    """Reconsider the object facts behind failed images or geometry, independently."""
    selected, omitted = select_snapshot()
    rejected = read_json(FACTS / "model_review.json")
    output = {}
    for source in read_rows(FACTS / "observations.jsonl.gz"):
        key = source["id"]
        if key in original:
            continue
        previous = {s.split(":", 1)[0] for s in omitted.get(key, [])}
        if key in rejected:
            previous.add(rejected[key])
        if not previous:
            continue
        row = selected.get(key) or normalize(source)
        if not eligible(row, previous):
            continue
        row = refreshed(row)
        row.update(seat_plan(row))
        row["seat_rail_height_label"] = row.pop("seat_rail_label")
        row["dimension_checks"] = unit_pairs.compare(row)
        output[key] = row
    return output


def check_status(row):
    problems = {d["status"] for d in row.get("dimension_checks", [])} - {"consistent"}
    if problems:
        return "|".join(sorted(problems))
    if (row["museum"] in {"MOMA", "SMG"} or row["museum"] == "AIC" and int(row["source_id"]) not in aic.PRIOR
            or row["measurement_source"].startswith(("Met Open Access · ", "CMA Open Access · "))):
        verified = unit_pairs.compare(row)
        if len(verified) != 3 or any(c["status"] != "consistent" for c in verified):
            raise ValueError("Invalid paired measurements on " + row["id"])
        return "axes_and_units_agree"
    if row.get("dimension_checks"):
        return "units_agree"
    return "reported"


def corrected_v2(original):
    """Carry forward the exact originals except for the checked Finna corrections."""
    result, changed, held = {}, set(), set()
    for key, row in original.items():
        if row["museum"] != "FI":
            result[key] = row
            continue
        if part_measurements.scale_warning(row):
            held.add(key)
            continue
        seat, label = part_measurements.reviewed_height(part_measurements.readings(row))
        if (seat, label) != (row["seat_height_cm"], row["seat_height_label"]):
            changed.add(key)
            row = dict(row, seat_height_cm=seat, seat_height_label=label)
        result[key] = row
    if held != PART_ONLY or changed != {f"FI-vantaa.esine-705-{n}" for n in range(49, 53)}:
        raise ValueError("Unexpected change to the 2.0 source evidence")
    return result


def credit_rows(row):
    for pos, maker in enumerate(row["makers"]):
        yield dict(id=row["id"], position=pos, name=normalized(maker["name"]),
                   role=normalized(maker["role"]), qualifier=normalized(maker["qualifier"]),
                   authority=maker["authority"], museum=row["museum"], museum_url=row["museum_url"])


def part_rows(row):
    for pos, (kind, value, source, label) in enumerate(part_measurements.readings(row)):
        yield dict(id=row["id"], position=pos, kind=kind, value_cm=float(value), source_field=source,
                   label=label, museum=row["museum"], accession=row["accession"], museum_url=row["museum_url"])


def axis_rows(row):
    """Re-read the printed units, leaving a trail for each dimension status."""
    for pos, check in enumerate(unit_pairs.compare(row)):
        axis = check["axis"]
        yield dict(id=row["id"], position=pos, axis=axis, inches_text=check["inches_text"],
                   converted_cm=float(check["converted_cm"]), printed_cm=float(check["printed_cm"]),
                   catalogue_cm=float(row[axis + "_cm"]), status=check["status"], museum=row["museum"],
                   accession=row["accession"], museum_url=row["museum_url"])


def flatten(row, origin):
    data = {k: normalized(row[k]) for k in KEYS}
    data.update({k: row.get(k) for k in MODEL})
    data.update(origin=origin, has_3d=bool(row.get("model_path")), dimension_status=check_status(row),
                title_scope=title_scope(data["title"]), measurement_scope=measurement_scope(row),
                material_groups=materials(row),
                makers=list(dict.fromkeys(normalized(m["name"]) for m in row["makers"])))
    for k in (*AXES, "seat_height_cm"):
        if data[k] is not None:
            data[k] = float(data[k])
    return {k: data[k] for k in COLUMNS}


def check_model_metadata(source, model):
    """A model may add its links and method, never replace existing catalogue facts."""
    before = flatten(source, EXTENDED)
    after = flatten(model, EXTENDED)
    fields = [k for k in COLUMNS if k not in (*MODEL, "has_3d") and before[k] != after[k]]
    if fields:
        raise ValueError(f"Model overrides the register on {source['id']} in {fields}")


def validate(rows):
    seen = {}
    for r in rows:
        key = r["id"]
        for handle in identity(r):
            if handle in seen:
                raise ValueError(f"Repeated {handle[0]}: {key} and {seen[handle]}")
            seen[handle] = key
        missing = [k for k in ("title", "type_en", "institution", "accession", "dating", "medium",
                              "source_id", "measurement_source", "measurement_text") if not r[k]]
        invalid_link = any(urlsplit(r[k]).scheme != "https" or not urlsplit(r[k]).netloc or re.search(r"\s", r[k])
                           for k in ("museum_url", "record_url"))
        if missing or invalid_link or not all(20 <= r[k] <= 210 for k in AXES):
            raise ValueError(f"Invalid measurements, source link or missing fields on {key}: {missing}")
        groups = r["material_groups"]
        if (r["title_scope"] != title_scope(r["title"]) or r["measurement_scope"] != measurement_scope(r)
                or not groups or not isinstance(groups, list)
                or len(set(groups)) != len(groups) or set(groups) - MATERIALS.keys()):
            raise ValueError("Unexpected grouping or material tag on " + key)
        if type(r["has_3d"]) is not bool or any(bool(r[k]) != r["has_3d"] for k in MODEL):
            raise ValueError("Partial model links on " + key)
        if r["has_3d"] and (r["model_path"] != f"models/{r['museum']}/{key}.glb"
                            or r["preview_path"] != f"preview/{r['museum']}/{key}.webp"):
            raise ValueError("Wrong model paths on " + key)
        if (r["origin"] not in ORIGINS
                or r["origin"] == ORIGINAL and not r["has_3d"]
                or r["origin"] not in {ORIGINAL, EXTENDED} and r["has_3d"]):
            raise ValueError("Inconsistent model origin on " + key)
        seat = r["seat_height_cm"]
        if ((seat is not None) != bool(r["seat_height_label"])
                or seat is not None and not 15 <= seat < r["height_cm"]):
            raise ValueError("Unexpected seat height on " + key)
        if seat is not None and seat > 90 and (r["origin"] != MOMA or
                moma.seat(r["measurement_text"], r["height_cm"]) != (seat, r["seat_height_label"])):
            raise ValueError("An unusually high seat needs explicit paired units on " + key)
        if (not (r["year_from"] or r["year_to"]) or (r["year_from"] or -5000) > (r["year_to"] or 2026)
                or max(r["year_from"] or -5000, r["year_to"] or -5000) > 2026):
            raise ValueError("Unexpected date range on " + key)
        if any(isinstance(x, str) and (not x.strip() or normalized(x) != x) for x in r.values()):
            raise ValueError("Unclean text on " + key)


def registry(models, original, *, new=None):
    """Build the register, credits, measurements and unit checks for one accession set."""
    from . import cleveland, finna, joconde, met, minneapolis, mplus, science, smithsonian, swedish

    if new is None:
        new = read_rows(finna.SNAPSHOT)
    index = additional(original)
    types = dict.fromkeys(index, EXTENDED)
    for source, origin in ((read_rows(moma.SNAPSHOT), MOMA), (read_rows(aic.SNAPSHOT), AIC),
                           (read_rows(cooper.SNAPSHOT), COOPER), (read_rows(met.SNAPSHOT), MET),
                           (read_rows(smithsonian.SNAPSHOT), SMITHSONIAN),
                           (read_rows(minneapolis.SNAPSHOT), MINNEAPOLIS),
                           (read_rows(cleveland.SNAPSHOT), CLEVELAND), (new, NEW),
                           (read_rows(mplus.SNAPSHOT), MPLUS), (read_rows(joconde.SNAPSHOT), JOCONDE),
                           (read_rows(science.SNAPSHOT), SCIENCE), (read_rows(swedish.SNAPSHOT), SWEDISH)):
        for row in source:
            key = row["id"]
            if key in index or key in original:
                raise ValueError("Repeated supplemental record: " + key)
            index[key] = row
            types[key] = origin
    approved = set()
    for row in models:
        key = row["id"]
        if key in approved:
            raise ValueError("Repeated model: " + key)
        approved.add(key)
        if key in original:
            if identity(original[key]) != identity(row):
                raise ValueError("Changed museum identity on " + key)
            types[key] = ORIGINAL
        elif key not in index:
            raise ValueError("Model without approved metadata: " + key)
        elif identity(index[key]) != identity(row):
            raise ValueError("Model and source metadata disagree on " + key)
        else:
            check_model_metadata(index[key], row)
        index[key] = row
    inventory = sorted(index.values(), key=lambda r: r["id"])
    objects = [flatten(r, types[r["id"]]) for r in inventory]
    validate(objects)
    credits = [entry for row in inventory for entry in credit_rows(row)]
    parts = [entry for row in inventory for entry in part_rows(row)]
    axes = [entry for row in objects for entry in axis_rows(row)]
    if (set(original) - index.keys() != PART_ONLY or len(index) != len(objects)
            or {r["id"] for r in objects if r["has_3d"]} != approved):
        raise ValueError("Inconsistent object or model coverage")
    return objects, credits, parts, axes
