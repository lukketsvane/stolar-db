"""Build a human-readable field reference from the release schema and checked records."""

from collections import Counter, defaultdict

from .card import cell
from .schema import COLUMNS, VERSION, types

# Read field names in declaration order. Keep the jump links stable when fields are added.
SECTIONS = {
    "id": "Object identity",
    "other_numbers": "Connections and references",
    "museum_url": "Sources and object rights",
    "dating": "Dates",
    "makers": "Makers and places",
    "medium": "Materials and classification",
    "height_cm": "Measurements",
    "image_url": "Museum media",
    "model_path": "Reconstruction",
    "shape_sha256": "Geometry and similarity",
    "model_volume_m3": "Shape measurements on the full model",
    "preview_path": "Previews",
    "met_history_dating": "Historical comparison",
}
FACETS = {
    "type_terms": "Specific type",
    "makers": "Maker",
    "places": "Place",
    "seat_height_cm": "Seat height",
    "seat_width_cm": "Seat width",
    "seat_depth_cm": "Seat depth",
    "dimension_checks": "Paired units",
    "weight_kg": "Weight",
    "other_images": "Extra photos",
    "bibliography": "References",
    "catalogue_groups": "Grouped objects",
    "marks": "Marks",
}


def populated(value):
    return value is not None and value != []


def kind(column):
    label = types(column)[0]
    if label == "array":
        label = "list of " + {"object": "records", "string": "strings"}[column["items"]["type"]]
    return label + ("?" if "null" in types(column) else "")


def coverage(rows):
    groups = defaultdict(Counter)
    for row in rows:
        for group in [row["museum"], "Total"]:
            counts = groups[group]
            counts["objects"] += 1
            counts.update(field for field in FACETS if populated(row[field]))
    labels = ["Source", "Objects", *FACETS.values()]
    yield "| " + " | ".join(labels) + " |"
    yield "|---|" + "---:|" * (len(labels) - 1)
    for group in [*sorted(groups.keys() - {"Total"}), "Total"]:
        counts = groups[group]
        values = [f"{counts[name]:,}" for name in ["objects", *FACETS]]
        yield f"| {group} | " + " | ".join(values) + " |"


def table_header(label):
    return [f"| Field | Type | {label} | Meaning |", "|---|---|---:|---|"]


def field_row(name, column, count):
    return f"| `{name}` | {kind(column)} | {count:,} | {cell(column['description'])} |"


def render(rows, stats):
    n = len(rows)
    if not n or stats["entries"] != n or stats["populated"].keys() != COLUMNS.keys():
        raise ValueError("Field reference needs the complete catalogue statistics")
    if not SECTIONS.keys() <= COLUMNS.keys() or not FACETS.keys() <= COLUMNS.keys():
        raise ValueError("Unknown field reference heading")
    sections = list(SECTIONS.values())
    links = " · ".join(f"[{label}](#{label.lower().replace(' ', '-')})" for label in sections)
    lines = [
        f"# STOLAR {VERSION} field reference", "",
        f"Each of the {n:,} objects has the same {len(COLUMNS)} top-level fields. "
        "Use `id` to join tables. Keep accession numbers as text. "
        "Object measurements use centimetres. GLB coordinates use metres. "
        "The anchor positions and radii in `frame_repairs` use millimetres. "
        "The `foot_adjustments` array gives model clearances before levelling in the same units. "
        "Check `foot_fit` to distinguish separate legs from a frame with low rails.", "",
        "The three projected areas are measured from the one-bit PNG in `silhouettes` in the elevations table. "
        "Multiply the count of white pixels in one square by `(projection_pixel_mm / 10) ** 2`. "
        "This gives an estimate of projected area in cm². It includes all visible parts of the model.", "",
        "Counts show how many objects have a value. An empty list or a null means the catalogue has no value "
        "for that field. Zero, false and explicit status labels count as values. "
        "A question mark after a type means the field can be null. CSV stores lists as JSON.", "",
        "[JSON Schema](schema.json) · [Statistics](stats.json) · [Credits and terms](TERMS.md)", "",
        "## Coverage by source", "",
        "FI includes multiple collections in Finna. The seat height count excludes measurements of the "
        "seat rail and historical interpretations without an explicit seat label. See `legacy_seat_height_cm` "
        "for the v1 values. A museum can describe a production place, a cultural attribution or both. "
        "The place column counts only objects with a recorded production place.", "",
        *coverage(rows), "",
        "## Find a field", "", links + " · [Fields inside lists](#fields-inside-lists)", "",
    ]
    nested = []
    for name, column in COLUMNS.items():
        if name in SECTIONS:
            lines.extend(["", "## " + SECTIONS[name], "", *table_header("Objects")])
        count = stats["populated"][name]
        if count != sum(populated(r[name]) for r in rows):
            raise ValueError("Coverage mismatch for " + name)
        lines.append(field_row(name, column, count))
        if column.get("items", {}).get("type") == "object":
            nested.append((name, column["items"]["properties"]))
    lines.extend(["", "## Fields inside lists", "",
                  "Counts here refer to individual list entries. A chair can have several entries in one list. "
                  "For example, one chair can credit both a designer and a manufacturer."])
    for name, columns in nested:
        counts = Counter()
        total = 0
        for row in rows:
            for item in row[name]:
                if item.keys() != columns.keys():
                    raise ValueError("Incomplete nested record in " + name)
                total += 1
                counts.update(k for k, v in item.items() if populated(v))
        lines.extend(["", f"### `{name}` · {total:,} entries", "", *table_header("Entries")])
        lines.extend(field_row(key, column, counts[key]) for key, column in columns.items())
    return "\n".join(lines) + "\n"
