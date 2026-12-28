"""Describe the register fields and report how many values are available for each."""

from ..catalogue import MATERIALS
from ..inputs import read_json, write_json
from ..schema import IDENTIFIER
from ..seating import TYPES
from . import catalogue, tables

DESCRIPTIONS = {
    "id": "Stable STOLAR key for the museum record. Join all tables on this exact string.",
    "title": "Catalogue title or short object label. M+ can include a Traditional Chinese title.",
    "type_en": "One normalized seating type in English. Some objects fit more than one category.",
    "type": "Nynorsk label corresponding to type_en.",
    "institution": "Holding collection or reporting institution. A data service can cover many institutions.",
    "dating": "Date label from the catalogue, retaining uncertainty and design or production wording.",
    "makers": "Distinct credited display names in order. Empty when there is no usable attribution.",
    "medium": "Material and technique wording from the catalogue, in the source language.",
    "material_groups": "Broad search tags, including finishes and upholstery. Tags may overlap.",
    "height_cm": "Overall height in centimetres for the documented object or state.",
    "width_cm": "Overall width in centimetres for the documented object or state.",
    "depth_cm": "Overall depth in centimetres. Consult measurement_source for length conventions.",
    "seat_height_cm": "Documented seat height in centimetres, separate from overall and rail heights.",
    "has_3d": "True when a reviewed GLB and WebP preview are included for this record.",
    "dimension_status": "Summary of available paired-unit comparisons. Reported means no comparable pair.",
    "museum": "Source code, shared by multiple institutions for aggregators such as Finna and Joconde.",
    "accession": "Inventory number as text. Preserve leading zeros, suffixes and punctuation.",
    "year_from": "Earliest stated or parsed year, inclusive. Negative values indicate dates before the common era.",
    "year_to": "Latest stated or parsed year, inclusive. A range may describe design and production.",
    "date_source": "Source field or rule supporting the year bounds.",
    "seat_height_label": "Evidence for seat_height_cm. Missing if the register has no documented seat height.",
    "measurement_source": "Source and interpretation of the measurements, including relevant axis or state choices.",
    "measurement_text": "Displayed or assembled measurement evidence, including original units where available.",
    "credit_line": "Collection, acquisition or source credit when supplied. See TERMS.md for attribution obligations.",
    "source_id": "Museum or data-service identifier. Interpret it within the source code.",
    "museum_url": "Public collection page for the object or record.",
    "record_url": "Underlying catalogue entry, API, archive or published dataset used for verification.",
    "title_scope": "Explicit group or member wording in the title. Unmarked titles imply no count.",
    "measurement_scope": "Whether the caption assigns measurements to each item or the first numbered member.",
    "model_method": "Reconstruction method for this GLB, when present.",
    "model_path": "Relative GLB path inside the full dataset. Vertices are in metres with +Y up.",
    "preview_path": "Relative path of the WebP rendering of the reconstructed model.",
    "origin": "Import batch. A museum can contribute records through several batches.",
    "position": "Zero-based order within this table and object. The pair (id, position) is unique.",
    "name": "Credited person or organization as identified by the catalogue.",
    "role": "Role such as designer or maker when supported by the source.",
    "qualifier": "Attribution qualification such as attributed to or after, in source wording.",
    "authority": "Source-specific authority identifier or URL. Match within the relevant catalogue.",
    "kind": "Part and dimension. Numbered extents preserve a source order without guessing unnamed axes.",
    "value_cm": "Recorded part length in centimetres. Use kind to distinguish seat height from other measures.",
    "source_field": "Catalogue field containing the evidence for this part.",
    "label": "Measurement label or short excerpt supporting the reading.",
    "axis": "Overall dimension being compared, independently of its position in the printed text.",
    "inches_text": "Source inch number, including fractions, preserved as text.",
    "converted_cm": "Centimetres calculated from inches_text.",
    "printed_cm": "Source metric value in centimetres, including conversion from millimetres.",
    "catalogue_cm": "Centimetre value retained in the object register for this axis.",
    "status": "Result for this axis. Keep flagged readings with their original values for review.",
}
FLAGS = ["unit_conflict", "overall_differs", "axis_order", "axis_inferred"]
CHOICES = {
    "axis": ["height", "width", "depth"],
    "origin": sorted(catalogue.ORIGINS),
    "status": ["consistent", *FLAGS],
    "dimension_status": [*tables.PLAIN, *FLAGS],
    "type": sorted(set(TYPES.values())),
    "type_en": sorted(TYPES),
    "model_method": ["TripoSR", "Hunyuan3D-2", None],
    "title_scope": ["group", "member", "unmarked"],
    "measurement_scope": ["each", "first_member", "unmarked"],
}


def field(key):
    kind = ("array" if key in tables.LISTS else "number" if key in tables.DECIMAL
            else "integer" if key in tables.INTEGER else "boolean" if key == "has_3d" else "string")
    spec = dict(type=[kind, "null"] if key in tables.OPTIONAL else kind, description=DESCRIPTIONS[key])
    if kind == "string":
        spec.update(minLength=1)
    if key in CHOICES:
        spec.update(enum=CHOICES[key])
    if key in tables.LISTS:
        spec.update(uniqueItems=True, items=dict(type="string", minLength=1))
        if key == "material_groups":
            spec["items"]["enum"] = sorted(MATERIALS)
            spec.update(minItems=1)
    if key == "id":
        spec.update(pattern=IDENTIFIER)
    elif key.endswith("_url"):
        spec.update(pattern=r"^https://[^\s/]+(?:/[^\s]*)?$")
    elif key in {"model_path", "preview_path"}:
        prefix, ext = ("models", "glb") if key == "model_path" else ("preview", "webp")
        spec.update(pattern=rf"^{prefix}/[A-Za-z0-9_-]+/{IDENTIFIER[1:-1]}\.{ext}$")
    elif key in catalogue.AXES:
        spec.update(minimum=20, maximum=210)
    elif key == "seat_height_cm":
        spec.update(minimum=15, exclusiveMaximum=210)
    elif key in tables.DECIMAL:
        spec.update(exclusiveMinimum=0)
    elif key == "position":
        spec.update(minimum=0)
    elif key in {"year_from", "year_to"}:
        spec.update(maximum=2026)
    return spec


def paired(condition, fields):
    """Require the entire nullable field group to follow the condition."""
    return {"if": {"properties": condition},
            "then": {"properties": {k: {"type": "string"} for k in fields}},
            "else": {"properties": {k: {"type": "null"} for k in fields}}}


def schema():
    definitions = {}
    for name, keys in tables.TABLES.items():
        definitions[name] = dict(type="object", title=f"STOLAR {catalogue.VERSION} · {name}",
                                 additionalProperties=False, required=list(keys),
                                 properties={k: field(k) for k in keys})
    definitions["objects"]["allOf"] = [
        paired({"has_3d": {"const": True}}, catalogue.MODEL),
        paired({"seat_height_cm": {"type": "number"}}, ["seat_height_label"]),
        {"anyOf": [{"properties": {k: {"type": "integer"}}} for k in ("year_from", "year_to")]},
    ]
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "$ref": "#/$defs/objects",
            "$defs": definitions}


def guide(values):
    lines = [f"# STOLAR {catalogue.VERSION} · Register fields", "",
             "[JSON Schema](register.schema.json) · [Model fields](FIELDS.md) · [Source terms](TERMS.md)", "",
             "The default schema validates one `objects` row. Select `#/$defs/creators`, `#/$defs/measurements` "
             "or `#/$defs/axis_checks` for a related row. Every field is present. Nullable fields can hold `null` "
             "in JSON and Parquet and an empty cell in CSV. Lists use JSON arrays in CSV and SQLite.", "",
             "Join the three related tables to `objects` on `id`. Each can have several rows per ID. "
             "Aggregate them separately before joining to avoid counting a chair multiple times. "
             "The population column counts non-null values, including false and zero. Empty lists count as missing.", ""]
    for (name, keys), rows in zip(tables.TABLES.items(), values, strict=True):
        title = f"## {name} · {len(rows):,} rows"
        sql = tables.SQL_NAMES[name]
        primary = "id" if name == "objects" else "id, position"
        lines += [title, "", f"SQLite table `{sql}`, primary key `{primary}`.", "",
                  "| Field | Type | Nullable | Populated | Meaning |", "|---|---|---|---:|---|"]
        for key in keys:
            spec = field(key)
            kind = spec["type"][0] if key in tables.OPTIONAL else spec["type"]
            nullable = "yes" if key in tables.OPTIONAL else "no"
            n = sum(r[key] is not None and r[key] != [] for r in rows)
            lines.append(f"| `{key}` | {kind} | {nullable} | {n:,} | {spec['description']} |")
        lines.append("")
    return "\n".join(lines)


def write(folder, values):
    write_json(folder / tables.SCHEMA, schema())
    (folder / tables.GUIDE).write_text(guide(values), encoding="utf8")


def check(folder, values, *, validate_rows=False):
    contract = schema()
    if (read_json(folder / tables.SCHEMA) != contract
            or (folder / tables.GUIDE).read_text(encoding="utf8") != guide(values)):
        raise ValueError("Registry schema or field guide differs from the checked tables")
    if validate_rows:
        from jsonschema import Draft202012Validator
        Draft202012Validator.check_schema(contract)
        for name, rows in zip(tables.TABLES, values, strict=True):
            validator = Draft202012Validator(contract["$defs"][name])
            for row in rows:
                validator.validate(row)
