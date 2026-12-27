"""Render the dataset card from the checked release, without hard-coded counts."""

import html
import re
from urllib.parse import quote

from .common import MUSEUMS
from .publish import ELEVATIONS
from .schema import RELEASE, REPOSITORY, TAG, VERSION

PARQUET = "data/train-00000-of-00001.parquet"
# The chosen records illustrate changes in construction from a folding
# frame to a sculptural upholstered chair. Only released objects can appear.
FEATURED = ("CMA-126807", "RM-20054829", "OK-1966-0108", "O1175028")


def cell(text):
    """Keep catalogue text inside one Markdown table cell."""
    value = html.escape(" ".join(text.split()), quote=False)
    return re.sub(r"[\\|\[\]_*~`]", lambda m: f"&#{ord(m[0])};", value)


def gallery(rows, *, prefix="./", note="Each render links to the museum object. The photo credits link to the source terms."):
    chosen = {r["id"]: r for r in rows if r["id"] in FEATURED}
    items = [chosen[key] for key in FEATURED if key in chosen]
    if not items:
        return ""

    def line(values):
        return "| " + " | ".join(values) + " |"

    def url(link):
        return quote(link, safe="/:.-_%=?&+#")

    def render_item(row):
        alt = cell(f"{row['title']}, {row['accession']}")
        return f"[![{alt}]({prefix}{row['preview_path']})]({url(row['museum_url'])})"

    def caption(row):
        title = row["title"].split(", ")[0]
        return f"[{cell(title)}]({url(row['museum_url'])})"

    return "\n".join([
        "",
        line(cell(r["dating"]) for r in items),
        line(":---:" for _ in items),
        line(render_item(r) for r in items),
        line(caption(r) for r in items),
        line(f"{cell(r['museum'])} · {cell(r['accession'])}" for r in items),
        line(f"[{cell(r['image_credit'])}]({url(r['image_rights'])})" for r in items),
        "",
        note,
        "",
    ])


def render(stats, example, *, pilot=False, rows=()):
    n = stats["entries"]
    filled = stats["populated"]
    title = "STOLAR " + VERSION + (" · local test subset" if pilot else "")
    sources = "\n".join(f"| {key} | {cell(MUSEUMS[key])} | {value:,} |"
                        for key, value in sorted(stats["sources"].items(), key=lambda x: (-x[1], x[0])))
    sample = example["id"]
    terms = f"{REPOSITORY}/blob/{TAG}/STOLAR/v2/TERMS.md"
    return f"""---
pretty_name: "{title}"
license: other
license_name: stolar-mixed-source-terms
license_link: {terms}
language:
- en
- no
- fi
- nl
- nn
- sv
- se
multilinguality:
- multilingual
size_categories:
- {"1K<n<10K" if 1000 <= n < 10000 else "n<1K"}
tags:
- 3d
- gltf
- furniture
- material-culture
- museum-collections
- art-history
- metadata
- synthetic
configs:
- config_name: default
  default: true
  data_files:
  - split: train
    path: {PARQUET}
- config_name: elevations
  data_files:
  - split: train
    path: {ELEVATIONS}
---

# {title}

{n:,} accessioned chairs, armchairs, stools and other single-seat objects from {len(stats["institutions"])} institutions. Each record has a source link, title, inventory number, dating, materials, overall height, width and depth, a standalone 3D model and a transparent preview. The catalogue is multilingual. The normalized types are available in Nynorsk and English.

**The models are AI reconstructions.** The collection measurements come from catalogues. Meshes were fitted to those dimensions. Their shape, hidden surfaces, colours and details are approximate.
{gallery(rows)}
## Explore the data

Both configurations cover the same {n:,} objects in the same order. Join them by `id` and count each object once. Each has a single `train` split with no predefined training or evaluation subsets. The [GitHub release]({RELEASE}) provides archive downloads. The [source repository]({REPOSITORY}/tree/{TAG}) includes the processing code, review decisions and a web viewer.

| File | Contents |
|---|---|
| `{PARQUET}` | Typed records with lists and structured creator, origin and date fields |
| `{ELEVATIONS}` | A WebP with three elevations and a one-bit PNG with three silhouettes, plus scale, areas, attribution and model checksum |
| `catalogue.jsonl` | One complete UTF-8 JSON object per line |
| `STOLAR.csv` | Same fields with arrays encoded as JSON and blank scalar values for nulls |
| `stolar.sqlite` | Local database with full-text search, child tables, indexes and reporting views |
| [FIELDS.md](FIELDS.md) | Definitions, data types, counts by source and coverage of every field, including the fields inside lists |
| `schema.json` | Field descriptions and a JSON Schema for each entry |
| `models/<source>/<id>.glb` | Self-contained binary glTF 2.0, metres, Y up, origin at the centre of the bounding box floor |
| `preview/<source>/<id>.webp` | 384 × 384 px transparent image rendered from the distributed mesh |
| `stats.json` | Totals, coverage by field, source counts and measurement ranges |
| `validator.jsonl` | Per-model Khronos glTF checks and file digests |
| `SHA256SUMS` | SHA-256 for every other release file |

### Read the catalogue with Hugging Face Datasets

Use the dataset name shown on this page as `STOLAR_REPO`. Loading the catalogue reads the Parquet file. The preview and model paths point to separate files in this dataset.

```python
import os
from datasets import load_dataset

chairs = load_dataset(os.environ["STOLAR_REPO"], split="train")
print(len(chairs), chairs[0]["id"], chairs[0]["title"], chairs[0]["museum_url"])
```

### Compare three views of a model

The `elevations` configuration includes a 672 × 224 px image of each mesh. The squares show the model along +Z, +X and −Z, usually front, side and back. They share one scale within each image. Use the catalogue dimensions to compare sizes across objects. All surfaces have the same neutral finish so the outline is easy to see. The images show the reconstructed geometry, including any gaps or simplifications. They contain no museum photography.

```python
import os
from datasets import load_dataset

views = load_dataset(os.environ["STOLAR_REPO"], "elevations", split="train")
item = views[0]
print(item["id"], item["title"], item["model_path"])
item["views"].save("three-views.png")
item["silhouettes"].save("three-silhouettes.png")
print(item["projection_pixel_mm"], "mm per pixel in the silhouettes")
print(item["top_projection_cm2"], "cm² seen from above")
```

The `silhouettes` PNG has three 320 × 320 px squares. The first two look from +Z and +X. The third looks **from above** (+Y). The directions to the right and down are (+X, −Y), (−Z, −Y) and (+X, +Z). The centre of each square is the centre of the model's bounding box. The longest dimension spans 316 samples. Use `projection_pixel_mm` to put different chairs on the same physical grid.

Each white pixel represents the projected model surface at the centre of the pixel. Overlapping parts count once. Multiply the count in a square by `(projection_pixel_mm / 10) ** 2` to recover the estimated area in cm². The top projection includes arms, backs and legs. Use it to study shape. It does not measure seat area or floor contact.

Install Pillow for image decoding. Use `datasets.Image(decode=False)` to verify the original WebP and PNG bytes against `views_sha256` and `silhouettes_sha256`. Join to the catalogue on `id` and check `model_sha256`.

### Fetch a single chair

This example downloads the JSONL catalogue and the two assets belonging to one record.

```python
import hashlib
import json
import os
from pathlib import Path
from huggingface_hub import hf_hub_download

def fetch(name):
    return Path(hf_hub_download(os.environ["STOLAR_REPO"], name, repo_type="dataset"))

with fetch("catalogue.jsonl").open(encoding="utf-8") as stream:
    chair = next(r for r in map(json.loads, stream) if r["id"] == "{sample}")

print(chair["title"], chair["height_cm"], chair["museum_url"])
model = fetch(chair["model_path"])
preview = fetch(chair["preview_path"])
assert hashlib.sha256(model.read_bytes()).hexdigest() == chair["model_sha256"]
assert hashlib.sha256(preview.read_bytes()).hexdigest() == chair["preview_sha256"]
```

### Search offline

```sql
SELECT c.id, c.title, c.institution, c.height_cm, c.model_path
FROM search JOIN chairs AS c ON c.id = search.id
WHERE search MATCH 'leather OR lær'
ORDER BY c.height_cm, c.id
LIMIT 20;
```

The `credits` view keeps each contribution and its attribution qualifier together. To see the roles recorded for one designer across collections, use the following query.

```sql
SELECT c.id, c.title, p.name, p.role, p.qualifier, p.url
FROM credits AS p JOIN chairs AS c ON c.id = p.chair_id
WHERE p.name LIKE '%Panton%' OR p.profile_name LIKE '%Panton%'
ORDER BY c.id, p.position;
```

To find terms supplied in several languages, look up their shared vocabulary ID. Here the subject is *tuolit* (chairs). Count distinct chair IDs to avoid counting each translation separately.

```sql
SELECT language, label, COUNT(DISTINCT chair_id) AS chairs
FROM term_links
WHERE authority = 'http://www.yso.fi/onto/koko/p32028'
GROUP BY language, label ORDER BY language;
```

To compare wood names across languages, use the bilingual index. This example shows how different museums describe birch. Each result includes the original phrase and a link back to the object.

```sql
SELECT c.id, c.title, s.label_nn, s.matched_text, s.source_field, c.medium, c.museum_url
FROM search_terms AS s JOIN chairs AS c ON c.id = s.chair_id
WHERE s.kind = 'wood' AND s.label_en = 'birch'
ORDER BY c.museum, c.id;
```

To see why a catalogue measurement may differ from the caption, compare the two printed units and the measurement used for the 3D model.

```sql
SELECT c.id, d.axis, d.inches_text, d.converted_cm, d.printed_cm,
       CASE d.axis WHEN 'width' THEN c.width_cm WHEN 'height' THEN c.height_cm
                   ELSE c.depth_cm END AS model_cm, d.status, c.museum_url
FROM dimension_checks AS d JOIN chairs AS c ON d.chair_id = c.id
WHERE d.status <> 'consistent'
ORDER BY c.id, d.position;
```

To compare dates between catalogue editions, match each object to its earlier museum record. These labels can refer to the design, the production of an individual chair or both.

```sql
SELECT c.id, c.earlier_catalogue, d.previous_value, d.current_value, c.museum_url
FROM catalogue_differences AS d JOIN chairs AS c ON d.chair_id = c.id
WHERE d.field = 'dating'
ORDER BY c.museum, c.id;
```

To look for repeated marks, group the exact museum wording and count distinct objects. This example includes both transcriptions and short descriptions.

```sql
SELECT m.text, count(DISTINCT m.chair_id) AS objects,
       group_concat(DISTINCT c.museum) AS sources
FROM marks AS m JOIN chairs AS c ON c.id = m.chair_id
GROUP BY m.text
HAVING count(DISTINCT m.chair_id) > 1
ORDER BY objects DESC, m.text;
```

The reference photo for each object has one to four colour swatches. To find chairs where blue takes up at least a quarter of the sampled area, add all the blue shades within each photo.

```sql
SELECT c.id, c.title, c.museum_url, SUM(p.share_pct) AS blue_pct
FROM chairs AS c JOIN photo_palette AS p ON c.id = p.chair_id
WHERE p.family = 'blue'
GROUP BY c.id, c.title, c.museum_url
HAVING SUM(p.share_pct) >= 25
ORDER BY blue_pct DESC, c.id;
```

To compare members of a museum pair, set or suite, use the group table. Each chair keeps its own accession number, measurements and model.

```sql
SELECT g.group_id, g.members, c.id, c.accession, c.width_cm, c.height_cm, c.depth_cm,
       g.basis, g.reference, c.museum_url
FROM catalogue_groups AS g JOIN chairs AS c ON c.id = g.chair_id
WHERE g.kind IN ('pair', 'set', 'ensemble')
ORDER BY g.group_id, c.accession;
```

## Coverage and provenance

| Code | Collection or service | Objects |
|---|---|---:|
{sources}

Source codes and image reuse conditions are listed in [TERMS.md](TERMS.md). FI covers several institutions contributing to Finna. Accession numbers are strings. Keep prefixes, punctuation and leading zeroes. The object is the unit of observation. Several objects may share a design.

* All {n:,} records use the same {stats["fields"]}-field schema. Undocumented facts remain null or empty lists. A date can have an open bound. Negative years denote BCE.
* {filled["makers"]:,} have named contributors. `maker_status` distinguishes anonymous, unidentified and unrecorded authorship. Consult attribution qualifiers before assigning credit.
* {filled["maker_profiles"]:,} records link to {stats["maker_authorities"]:,} contributor profiles. Join on `museum` and `authority`. Profile dates describe the person or organization. Alternate names are searchable. Different institutions can have their own records for the same maker.
* {filled["maker_matches"]:,} records have [reviewed links]({REPOSITORY}/blob/{TAG}/katalog/data/maker_matches.json) to {stats["maker_groups"]:,} people or firms identified across the source catalogues. In `maker_matches`, use `credit_position` as a zero-based index into `makers`. The original role, qualifier and museum ID apply to that credit. `date_variants` flags dates that differ between sources. The SQLite view `shared_makers` counts only groups with at least two source collections in this release.
* Finnish profiles link to the National Library of Finland’s [KANTO register](https://finto.fi/finaf/en/). A `STOLAR:KANTO:` key marks a match reviewed by STOLAR. Existing Finna identifiers, names and roles are preserved. Occupations come from the authority record and can differ from the maker’s role on this object.
* {filled["type_terms"]:,} objects have a specific seating term. {stats["multiple_types"]:,} have more than one. The first match determines `type_en` and `type`. If `type_terms` is empty, the primary label defaults to chair. The type filter includes secondary matches, so a folding armchair can be found under both terms.
* {filled["term_links"]:,} records have linked museum terms. The labels and translations come from the source records. V&A keys are local, including those beginning with `AAT`. Only `aat_id` contains Getty Art & Architecture Thesaurus identifiers supplied by a source.
* {filled["search_terms"]:,} records have search labels in English and Norwegian Nynorsk. Each includes the original phrase and the name of its source field. Place labels may describe a designer's location. See `place_relations` for the role and any uncertainty. The style index uses only explicit museum labels.
* The material index groups {sum(stats["substance_mentions"].values()):,} mentions under {len(stats["substance_mentions"]):,} names. Use `kind = 'substance'` to find terms such as brass, velvet and plywood across languages. A material list and a description can disagree. Each match retains the wording from its own source field.
* The [furniture index]({REPOSITORY}/blob/{TAG}/katalog/features.py) contains {sum(stats["feature_mentions"].values()):,} mentions of {len(stats["feature_mentions"]):,} features. In `search_terms`, filter on `kind = 'feature'` and `label_en = 'H-stretcher'` to compare chairs described with phrases such as *H-tuki* and *H-vormig kruis*. A term may describe a later alteration. Check the museum record for context. A missing term does not establish that the feature is absent.
* {filled["marks"]:,} objects have {sum(stats["marks"].values()):,} short entries for labels, stamps, inscriptions and previous inventory numbers in `marks`. Use `source_field` and the zero-based `source_position` to locate the entry. The source wording may describe a mark, quote it or express uncertainty. Identical wording can describe unrelated objects. A name may belong to an owner, dealer or workshop. For an attribution, consult the separate maker credits and the museum page.
* {stats["seating_group_members"]:,} objects belong to {stats["catalogue_groups"]["pair"]:,} pairs, {stats["catalogue_groups"]["set"]:,} sets and {stats["catalogue_groups"]["ensemble"]:,} suites. A chair can belong to both a pair and a larger set. `catalogue_groups` records the museum link or [reviewed title and accession evidence]({REPOSITORY}/blob/{TAG}/katalog/data/seating_groups.json). Group IDs and counts refer to members present in this version. Shared parent records (`parent`) and inventory prefixes (`inventory`) are separate ways to browse. Neither establishes a common design.
* {filled["associated_entities"]:,} have historical or subject associations. Read `role` to distinguish former owners, users, clients, subjects and places of use. The Finnish term `käyttö` denotes use. These entries are separate from the production credits.
* {filled["history_events"]:,} have documented use or exhibitions. The `history_events` table links chairs to {stats["history_events"].get("use", 0):,} periods of use and {stats["history_events"].get("exhibition", 0):,} exhibitions, counting one link per recorded event and object. Only explicit dates supply the year bounds. An exhibition opening leaves the closing date unknown.
* {filled["bibliography"]:,} have one or more museum-supplied references. The bibliography contains {stats["citations"]:,} object-to-reference links. A page or figure number refers to a publication, and dates in a citation need not describe the chair.
* {filled["places"]:,} records have production places. Another {stats["location_status"].get("culture_only", 0):,} have a cultural attribution alone. A holding institution's address is never used to fill a missing place of production.
* {filled["seat_height_cm"]:,} have a documented seat height, {filled["seat_width_cm"]:,} a seat width and {filled["seat_depth_cm"]:,} a seat depth. Another measurement records rail height on {filled["seat_rail_height_cm"]:,} entries. A missing seat measurement is never inferred from a model. Part-specific measurements include their evidence labels.
* `dimension_readings` preserves {sum(stats["dimension_readings"].values()):,} individual length readings from Nasjonalmuseet on {filled["dimension_readings"]:,} objects. The object page and the 2020 catalogue can give several heights without identifying the part. `legacy_seat_height_cm` retains the v1 API value on {filled["legacy_seat_height_cm"]:,} objects across all museums. Only an explicit seat label qualifies for `seat_height_cm`.
* {filled["weight_kg"]:,} have a recorded weight. Read `weight_label` for the source units and qualifications. `measurement_source` records the choice between complete measurement sets and flags shared or unchecked dimensions where identified.
* {filled["dimension_checks"]:,} objects have paired imperial and metric readings in `dimension_checks`. For {stats["dimension_notes"]:,} objects, the printed units disagree (`unit_conflict`), the caption differs from the separate overall measurements (`overall_differs`), the caption gives width before height (`axis_order`), or an axis label needs interpretation (`axis_inferred`). The 0.37 cm tolerance allows for rounding to a quarter inch and one decimal place in centimetres. The comparison never overrides the catalogued dimensions. An empty array means no comparable readings were identified. An individual V&A dimension can have a pair even when the other axes have a single unit.
* `styles` contains source vocabulary. `legacy_style` is a previous STOLAR project classification. `date_note` flags explicit reconciliation rules. Source dating remains available for inspection. For `structured_date_preferred`, the V&A production record determines the search years. A different reading in the short description appears in `date_events` with the role `V&A · briefDescription` and no year bounds.
* {filled["legacy_page_url"]:,} entries link to an earlier STOLAR record through `legacy_page_url`. The [v1 lookup table]({REPOSITORY}/blob/{TAG}/STOLAR/v2/v1-crosswalk.csv) covers all original IDs, including the reasons for exclusions. Use the new catalogue for current measurements and model files.
* {filled["earlier_catalogue"]:,} records have a matching earlier catalogue entry at The Met or Nasjonalmuseet. Of these, {filled["catalogue_differences"]:,} have one or more differences in the fields compared. `earlier_catalogue_url` links to the earlier source. A difference may reflect formatting or the scope of an extract. Current museum records determine the published values. The `met_history_dating` and `met_history_changes` fields retain the seven-field Met comparison.
* Some Met records date the chair frame and the textiles separately. In `date_events` each part retains its source wording. Year searches follow the chair, frame or woodwork when specified. For instance, the fabric on MET-231929 was woven in 1790–91 and the frame dates from 1851–1900. `multiple_component_dates` means the search keeps the full museum interval. Century bounds are inclusive. Qualifiers such as “late” remain in the text. See the [reviewed phrases]({REPOSITORY}/blob/{TAG}/katalog/met_dates.py).
* For the Norwegian objects, `date_events` distinguishes explicitly labelled dates such as `design`, `produksjon` and `dette eksemplar` (this example). For new Norwegian accessions, three unlabelled dimensions are accepted only when all match the individually labelled whole-object measurements in the [2020 catalogue](https://github.com/nasjonalmuseet/collection/tree/f5851cfbad75d2a4f4b41ed628e14beac7514bd1).
* `photo_palette` gives {stats["photo_swatches"]:,} swatches across the catalogue. [The extractor]({REPOSITORY}/blob/{TAG}/katalog/colours.py) samples the foreground away from uncertain edges, groups similar pixels in OKLab and reports mean sRGB hex values, broad colour families and rounded percentages. Shares sum to 100 for each object. A swatch can reflect lighting, a shadow, a leftover patch of background or the age of the photograph. Check the museum record for evidence of the original finish.
* {filled["other_images"]:,} objects have {stats["other_images"]:,} additional museum photo links covering {stats["other_image_files"]:,} distinct files. The `other_images` array and SQLite table give the credit, reuse terms, pixel dimensions and checksum of each one. A picture may show a detail or a complete set. Follow the top-level `image_url` or `archived_image_url` for the reconstruction reference.
* Records with shared accession numbers at the same institution, identical reference files, identical decoded pixels or repeated mesh fingerprints are excluded. Reviewed image variants are consolidated. `photo_group_id` connects visually similar photos by perceptual hash and thumbnail difference. It can help avoid leakage across data splits. It does not establish identity of design or ownership.

## Geometry and quality

Every record includes measurements from its **full-resolution GLB**. Compare `model_volume_m3` with `hull_volume_m3` to see how much space the model occupies inside its convex hull. `model_hull_fraction` gives their ratio. A model with widely spaced legs and an open back will often have a lower fraction than an upholstered chair of similar size. A missing rail or a filled opening can affect the result.

The volume centroid and `inertia_ratio` assume uniform density. `sphericity` compares an equal-volume sphere with the model by surface area. The three face-orientation fractions use triangle area and exclude intermediate slopes. These descriptors support shape comparisons. Physical mass, balance and material use require separate evidence. See the [field definitions](FIELDS.md) and [measurement code]({REPOSITORY}/blob/{TAG}/katalog/morphology.py).

`shape_neighbors` lists up to six other objects ranked by 3D geometry and dimensions. A lower distance means a closer match. A rare shape may have no close match. The method compares surface area by height, distance from the centre, surface orientation, proportions and size. It skips the object's own photo group and takes at most one result per other group. The ranking can change between releases. Use `related_objects` for relationships recorded by museums. [Recompute the distances]({REPOSITORY}/blob/{TAG}/katalog/similarity.py) with `python -m katalog.similarity DATASET_FOLDER` after downloading all models.

{stats["method"].get("Hunyuan3D-2", 0):,} models use geometry from the earlier Hunyuan3D-2 archive. {stats["method"].get("TripoSR", 0):,} were reconstructed with TripoSR. The processing removes minute disconnected islands, reduces the mesh, estimates its orientation, fits all three measured extents and embeds provenance. Models with vertex colours retain an approximate colour interpretation. The other objects use a neutral display material. When an official museum model was available, its separate link and SHA-256 are included.

The TripoSR count includes {stats["rebuilt_archive_models"]:,} records from the earlier catalogue given a new model from an identified photograph. Their museum IDs and accessions are unchanged. `reconstruction_note` explains why we created a new model, `reconstruction_threshold` identifies the density level used for surface extraction, and `geometry_note` documents individual changes to the mesh. The photograph digest refers to `archived_image_url` when present and otherwise to `image_url`.

Where the reconstruction used a horizontally flipped photo, the exporter reverses that reflection after fitting the mesh. Repair coordinates in `frame_repairs` follow the exported model. A single image still leaves the far side and hidden parts uncertain.

On {filled["foot_adjustments"]:,} models, we adjusted the lower frame vertically to bring all four feet to the floor. The seat, horizontal coordinates and overall dimensions stay fixed. The `foot_fit` field records how we adjusted each model. We levelled free lower legs individually (`separate_legs`). Where low rails join the legs, we varied the adjustment smoothly along the rails (`linked_frame`). The value `unchanged` means we skipped this step.

The `foot_adjustments` array records each foot's original clearance in the reconstruction (`gap_mm`) and the height above which the model is unchanged (`fixed_above_mm`). The signs of the X and Z coordinates identify the corner. A clearance of zero means the foot already touched the floor. An empty array means we skipped this step. These distances describe the digital model only. In the gallery, choose “Model with levelled feet” and open “Model and files” to see all four clearances.

Some oblique photos lead to a sloping top in the reconstruction of a square stool. In reviewed cases we estimated a plane from the flat central part of the seat and levelled the surface while preserving the overall dimensions. Where all four straight legs lean in the same direction we can also remove their common tilt. See `geometry_note` and the [review decisions]({REPOSITORY}/blob/{TAG}/katalog/data/geometry_review.json).

A stretcher, back rail, armrest, spindle, leg or ornament can appear broken in the initial reconstruction. The `frame_repairs` array records {sum(stats["frame_repairs"].values()):,} estimated spans across {filled["frame_repairs"]:,} models. Each segment joins two existing sections and preserves the outer dimensions. It may simplify a curve or carved detail. For bowed back rails, `arc_y_mm` and `arc_z_mm` describe the signed offsets of the centre from a straight line between the anchors. These values are zero for straight segments. The two anchor points lie inside the original mesh. Their positions and the radius are estimates in millimetres, relative to the centre of the model footprint at floor level. Divide by 1,000 for GLB coordinates. The gallery can highlight the spans. Read `geometry_note` for the reason behind each change.

To select only models without these added sections, use `WHERE json_array_length(frame_repairs) = 0` in SQLite. The separate `frame_repairs` table gives one row per span. These edits describe STOLAR's treatment of the digital model. They say nothing about the restoration history of the physical chair.

The full files were checked for valid bounds and normals, closed oriented edges, positive enclosed volume, zero-area faces, duplicate geometry, valid previews and agreement with the record. Each passed Khronos glTF validation without errors or warnings. This does not verify historical accuracy, manufacturability, strength, hidden joints or fine ornament.

{n - filled["component_note"]:,} full models have a single connected mesh. The other {filled["component_note"]:,} have separate pieces such as a wire base, a backrest, a carved insert or individual strands of fringe. Read `component_note` for the reviewed details and any gaps. For a single connected surface, filter on `components = 1`. This count describes the digital mesh. It does not count the physical parts of the chair.

See [TERMS.md](TERMS.md) for attribution, limitations and individual source terms. Retain the object link, image credit, rights reference and the notice of AI reconstruction. The distribution does not contain the source photos.
"""
