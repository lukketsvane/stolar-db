# STOLAR 2.3.0 · Register fields

[JSON Schema](register.schema.json) · [Model fields](FIELDS.md) · [Source terms](TERMS.md)

The default schema validates one `objects` row. Select `#/$defs/creators`, `#/$defs/measurements` or `#/$defs/axis_checks` for a related row. Every field is present. Nullable fields can hold `null` in JSON and Parquet and an empty cell in CSV. Lists use JSON arrays in CSV and SQLite.

Join the three related tables to `objects` on `id`. Each can have several rows per ID. Aggregate them separately before joining to avoid counting a chair multiple times. The population column counts non-null values, including false and zero. Empty lists count as missing.

## objects · 7,170 rows

SQLite table `objects`, primary key `id`.

| Field | Type | Nullable | Populated | Meaning |
|---|---|---|---:|---|
| `id` | string | no | 7,170 | Stable STOLAR key for the museum record. Join all tables on this exact string. |
| `title` | string | no | 7,170 | Catalogue title or short object label. M+ can include a Traditional Chinese title. |
| `type_en` | string | no | 7,170 | One normalized seating type in English. Some objects fit more than one category. |
| `institution` | string | no | 7,170 | Holding collection or reporting institution. A data service can cover many institutions. |
| `dating` | string | no | 7,170 | Date label from the catalogue, retaining uncertainty and design or production wording. |
| `makers` | array | no | 3,665 | Distinct credited display names in order. Empty when there is no usable attribution. |
| `medium` | string | no | 7,170 | Material and technique wording from the catalogue, in the source language. |
| `material_groups` | array | no | 7,170 | Broad search tags, including finishes and upholstery. Tags may overlap. |
| `height_cm` | number | no | 7,170 | Overall height in centimetres for the documented object or state. |
| `width_cm` | number | no | 7,170 | Overall width in centimetres for the documented object or state. |
| `depth_cm` | number | no | 7,170 | Overall depth in centimetres. Consult measurement_source for length conventions. |
| `seat_height_cm` | number | yes | 756 | Documented seat height in centimetres, separate from overall and rail heights. |
| `has_3d` | boolean | no | 7,170 | True when a reviewed GLB and WebP preview are included for this record. |
| `dimension_status` | string | no | 7,170 | Summary of available paired-unit comparisons. Reported means no comparable pair. |
| `museum` | string | no | 7,170 | Source code, shared by multiple institutions for aggregators such as Finna and Joconde. |
| `accession` | string | no | 7,170 | Inventory number as text. Preserve leading zeros, suffixes and punctuation. |
| `type` | string | no | 7,170 | Nynorsk label corresponding to type_en. |
| `year_from` | integer | yes | 7,167 | Earliest stated or parsed year, inclusive. Negative values indicate dates before the common era. |
| `year_to` | integer | yes | 7,102 | Latest stated or parsed year, inclusive. A range may describe design and production. |
| `date_source` | string | no | 7,170 | Source field or rule supporting the year bounds. |
| `seat_height_label` | string | yes | 756 | Evidence for seat_height_cm. Missing if the register has no documented seat height. |
| `measurement_source` | string | no | 7,170 | Source and interpretation of the measurements, including relevant axis or state choices. |
| `measurement_text` | string | no | 7,170 | Displayed or assembled measurement evidence, including original units where available. |
| `credit_line` | string | yes | 5,837 | Collection, acquisition or source credit when supplied. See TERMS.md for attribution obligations. |
| `source_id` | string | no | 7,170 | Museum or data-service identifier. Interpret it within the source code. |
| `museum_url` | string | no | 7,170 | Public collection page for the object or record. |
| `record_url` | string | no | 7,170 | Underlying catalogue entry, API, archive or published dataset used for verification. |
| `title_scope` | string | no | 7,170 | Explicit group or member wording in the title. Unmarked titles imply no count. |
| `measurement_scope` | string | no | 7,170 | Whether the caption assigns measurements to each item or the first numbered member. |
| `model_method` | string | yes | 4,251 | Reconstruction method for this GLB, when present. |
| `model_path` | string | yes | 4,251 | Relative GLB path inside the full dataset. Vertices are in metres with +Y up. |
| `preview_path` | string | yes | 4,251 | Relative path of the WebP rendering of the reconstructed model. |
| `origin` | string | no | 7,170 | Import batch. A museum can contribute records through several batches. |

## creators · 5,803 rows

SQLite table `object_credits`, primary key `id, position`.

| Field | Type | Nullable | Populated | Meaning |
|---|---|---|---:|---|
| `id` | string | no | 5,803 | Stable STOLAR key for the museum record. Join all tables on this exact string. |
| `position` | integer | no | 5,803 | Zero-based order within this table and object. The pair (id, position) is unique. |
| `name` | string | no | 5,803 | Credited person or organization as identified by the catalogue. |
| `role` | string | yes | 4,595 | Role such as designer or maker when supported by the source. |
| `qualifier` | string | yes | 583 | Attribution qualification such as attributed to or after, in source wording. |
| `authority` | string | yes | 4,680 | Source-specific authority identifier or URL. Match within the relevant catalogue. |
| `museum` | string | no | 5,803 | Source code, shared by multiple institutions for aggregators such as Finna and Joconde. |
| `museum_url` | string | no | 5,803 | Public collection page for the object or record. |

## measurements · 1,767 rows

SQLite table `object_measurements`, primary key `id, position`.

| Field | Type | Nullable | Populated | Meaning |
|---|---|---|---:|---|
| `id` | string | no | 1,767 | Stable STOLAR key for the museum record. Join all tables on this exact string. |
| `position` | integer | no | 1,767 | Zero-based order within this table and object. The pair (id, position) is unique. |
| `kind` | string | no | 1,767 | Part and dimension. Numbered extents preserve a source order without guessing unnamed axes. |
| `value_cm` | number | no | 1,767 | Recorded part length in centimetres. Use kind to distinguish seat height from other measures. |
| `source_field` | string | no | 1,767 | Catalogue field containing the evidence for this part. |
| `label` | string | no | 1,767 | Measurement label or short excerpt supporting the reading. |
| `museum` | string | no | 1,767 | Source code, shared by multiple institutions for aggregators such as Finna and Joconde. |
| `accession` | string | no | 1,767 | Inventory number as text. Preserve leading zeros, suffixes and punctuation. |
| `museum_url` | string | no | 1,767 | Public collection page for the object or record. |

## axis_checks · 7,978 rows

SQLite table `object_axis_checks`, primary key `id, position`.

| Field | Type | Nullable | Populated | Meaning |
|---|---|---|---:|---|
| `id` | string | no | 7,978 | Stable STOLAR key for the museum record. Join all tables on this exact string. |
| `position` | integer | no | 7,978 | Zero-based order within this table and object. The pair (id, position) is unique. |
| `axis` | string | no | 7,978 | Overall dimension being compared, independently of its position in the printed text. |
| `inches_text` | string | no | 7,978 | Source inch number, including fractions, preserved as text. |
| `converted_cm` | number | no | 7,978 | Centimetres calculated from inches_text. |
| `printed_cm` | number | no | 7,978 | Source metric value in centimetres, including conversion from millimetres. |
| `catalogue_cm` | number | no | 7,978 | Centimetre value retained in the object register for this axis. |
| `status` | string | no | 7,978 | Result for this axis. Keep flagged readings with their original values for review. |
| `museum` | string | no | 7,978 | Source code, shared by multiple institutions for aggregators such as Finna and Joconde. |
| `accession` | string | no | 7,978 | Inventory number as text. Preserve leading zeros, suffixes and punctuation. |
| `museum_url` | string | no | 7,978 | Public collection page for the object or record. |
