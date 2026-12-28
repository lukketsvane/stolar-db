"""Hugging Face configurations, source credits and a plain-language data guide."""
from .. import card, publish
from ..common import DATA, MUSEUMS
from ..schema import REPOSITORY
from . import (
    catalogue,
    cleveland,
    cooper,
    finna,
    joconde,
    met,
    minneapolis,
    moma,
    mplus,
    science,
    smithsonian,
    swedish,
    tables,
)

SOURCE_REVISION = "555adeaf33d4b5edda07db7bf4fca8083ca5ecf6"
SOURCE = REPOSITORY + "/tree/" + SOURCE_REVISION
TERMS_LINK = REPOSITORY + "/blob/" + SOURCE_REVISION + "/STOLAR/hub/TERMS.md"
PREVIOUS = REPOSITORY + "/tree/b2bcd0d6db1afc23cbb49d270d6da217c14d6e79/STOLAR/hub"
CONFIGS = tables.PARQUET | {"models": card.PARQUET, "elevations": publish.ELEVATIONS}


def terms():
    source = (DATA / "TERMS.md").read_text(encoding="utf8")
    source = source.replace("Every entry identifies", "Every entry in the 3D table identifies")
    source = source.replace("identify both artworks as public domain",
                            "identify both artworks used for 3D models as public domain")
    source = source.replace("The selected fields are CC0", "The selected catalogue fields are CC0")
    source = source.replace("The selected records carry CC0.", "The images used for 3D carry CC0.")
    source = source.replace("Objects in the [Open Access data]", "Objects used for 3D in the [Open Access data]")
    update = f"""## Additional object records in {catalogue.VERSION}

Some objects appear only in the object register. These rows contain catalogue facts, credits and source links. No museum photographs, thumbnails, design files or descriptive essays accompany them. The rights in each depicted object, the museum photography and the factual metadata are separate.

* **MOMA** · The Museum of Modern Art, New York. Selected and normalized from the [MoMA collection]({moma.UPSTREAM}), [DOI 10.5281/zenodo.25529495](https://doi.org/10.5281/zenodo.25529495), under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). STOLAR joined artists by constituent identifier, standardized dimensions and classified seating types. MoMA has not endorsed these changes.
* **MET** · The Metropolitan Museum of Art, New York. The [Met Open Access metadata]({met.UPSTREAM}) are available under CC0. STOLAR compared each additional record with the Met Collection API and retained the catalogue credit. The object's copyright status and any image rights are independent.
* **MIA** · Minneapolis Institute of Art. The [collection metadata]({minneapolis.UPSTREAM}) are available under CC0. STOLAR matched the archived accession, title, author field, date, material and dimensions to the museum catalogue. Image rights are separate.
* **CMA** · The Cleveland Museum of Art. The [Open Access metadata]({cleveland.UPSTREAM}) are CC0, including factual records for works under copyright. The register adds catalogue entries verified against the API. A metadata entry does not confer any right to an image or design.
* **CH** · Cooper Hewitt, Smithsonian Design Museum. The [historical catalogue of 13 November 2015]({cooper.UPSTREAM}) is CC0. The archived JSON files support the entries labelled `cooper_2015`. STOLAR extracted measurements, removed repeated title words, selected creator roles and linked to museum pages by TMS number. Current records may differ.
* **NMAH and NMAAHC** · National Museum of American History and National Museum of African American History and Culture. The [Smithsonian Open Access export]({smithsonian.UPSTREAM}) of 21 December 2026 marks the selected metadata CC0. STOLAR chose overall dimensions and, where explicitly marked, the expanded position for folding chairs.
* **AIC** · Art Institute of Chicago. The [API export](https://github.com/art-institute-of-chicago/api-data) of 27 December 2026 carries CC0 for the selected fields under the [museum terms](https://www.artic.edu/terms). STOLAR checked the named axes, paired units and artist identifiers. The import excludes the separately licensed `description` field. Membership in this table implies no public-domain status for the artwork or image.
* **FI** · Finna.fi and the individual providing institutions in `institution`. [Finna API terms]({finna.TERMS}) dedicate API metadata to the public domain under CC0. STOLAR selected object measurements, normalized names and preserved short material terms. Linked resources have their own conditions. No images were used for the `finna` metadata import. The additional Finnish models from `museum_register` use historic objects and reference photographs credited under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The `models` table identifies the photographer or supplying institution, image link and licence for each. STOLAR segmented the subject, generated a 3D mesh, fitted the published dimensions and made renderings. Model-specific changes are recorded alongside the geometry.
* **JOC** · Ministère de la Culture, France, and the museums named in `institution` and `credit_line`. [Collections des musées de France, base Joconde]({joconde.UPSTREAM}), export dated 23 December 2026, [Licence Ouverte / Open Licence 2.0]({joconde.LICENCE}). STOLAR selected seating, checked the public POP notices, parsed the French date and dimension labels, separated creator roles and added type and material tags. Preserve the source, institution and update date when reusing these facts.
* **MPLUS** · M+, Hong Kong. [M+ Collection Data]({mplus.UPSTREAM}), CC0. STOLAR checked the English and Traditional Chinese titles where available, the overall dimensions and named roles against the public object pages and archived records. Catalogue credits remain attached. Media and essays are excluded.
* **SMG** · [Science Museum Group]({science.WEBSITE}). © The Board of Trustees of the Science Museum. The [collection export and reuse guidance]({science.UPSTREAM}) of 9 April 2025 identify title, made, maker and details data as CC0. Other text is covered by [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). STOLAR used the factual fields, linked creator authorities and converted named millimetres to centimetres. No photographs or descriptions are included.
* **SHM** · [Statens historiska museer]({swedish.WEBSITE}), Skoklosters slott and Hallwylska museet. Object-page text and the [earlier LSH catalogue]({swedish.HISTORICAL}) are CC0. STOLAR selected the records, matched the two editions, assigned English and Norwegian seat types and converted millimetres to centimetres where needed. `Tillverkare` preserves the museum’s maker credit. Photographs have separate terms and are excluded from this import.
* **Earlier museum register** · Catalogue facts from the original STOLAR sources follow the individual notices below. Objects added from that register were checked separately from any previous decision about a photograph or a 3D reconstruction.

If citing this edition, give the STOLAR version, object ID, institution, accession, museum link and the dataset revision. The dataset card links to the processing code and review records for this edition.

"""
    return source.replace("## Source material\n", update + "## Source material\n")


def header():
    names = []
    for config, path in CONFIGS.items():
        names.append("- config_name: " + config)
        if config == "objects":
            names.append("  default: true")
        names.extend(["  data_files:", "  - split: train", "    path: " + path])
    return "\n".join([
        "---", f'pretty_name: "STOLAR {catalogue.VERSION} · Museum chairs and stools"',
        "license: other", "license_name: stolar-mixed-source-terms", "license_link: " + TERMS_LINK,
        "language:", "- nn", '- "no"', "- en", "- fi", "- nl", "- sv", "- de", "- fr", "- zh",
        "multilinguality:", "- multilingual", "size_categories:", "- 1K<n<10K", "tags:",
        "- furniture", "- design", "- 3d", "- gltf", "- museums", "- metadata",
        "- art-history", "- material-culture", "- synthetic", "configs:", *names, "---"])


def render(stats, models):
    n, meshes, measured = stats["objects"], stats["models"], stats["seat_heights"]
    institutions = len(stats["institutions"])
    origins = stats["origins"]
    labels = MUSEUMS | {"MOMA": moma.INSTITUTION, "FI": "Finna.fi participating institutions",
                        "MPLUS": mplus.INSTITUTION, "JOC": joconde.SERVICE, "SMG": science.INSTITUTION,
                        "SHM": swedish.SERVICE}
    new_count = origins[catalogue.SWEDISH]
    coverage = "\n".join(
        f"| {code} | {card.cell(labels[code])} | {count:,} | {stats['models_by_source'].get(code, 0):,} | "
        f"{stats['seat_heights_by_source'].get(code, 0):,} |"
        for code, count in sorted(stats["sources"].items(), key=lambda p: (-p[1], p[0])))
    return f"""{header()}

# STOLAR · A museum catalogue of chairs and stools

**{n:,} museum records from {institutions} institutions** with dates, materials, overall dimensions and a link to the source. **{measured:,}** have a documented seat height. **{meshes:,}** have a downloadable 3D reconstruction. STOLAR is Norwegian for chairs.

Choose **objects** for the complete register or **elevations** for the image browser. The images show reconstructed models. They are approximate, especially at thin supports and hidden surfaces.
{card.gallery(models)}
## What changed in {catalogue.VERSION}

Since [2.2.0]({PREVIOUS}), the register has gained **{new_count:,} records from Sweden**, {stats["institutions"]["Skoklosters slott"]} from Skokloster Castle and {stats["institutions"]["Hallwylska museet"]} from the Hallwyl Museum. These entries include names, dates, materials and dimensions. They have no 3D files. The [Swedish review]({SOURCE}/katalog/data/hub/swedish-review.csv) lists every candidate and explains why 118 stayed outside the register. We excluded sets with no measurements for an individual member and objects with unresolved dates or dimensions.

We also classified 48 previously unmarked titles in Dutch, Finnish, French and English. Of those, 45 name a member of a furniture set and three use group wording. The source titles, measurements and all {meshes:,} existing model and preview pairs are unchanged.

The [2.0.0 release]({REPOSITORY}/tree/{catalogue.BASE}/STOLAR/v2) paired every entry with a model. The expanded register includes documented objects whose photographs or models could not be used. Each row counts one museum record. A record can cover a pair or a set, and several records can share a design.

| Added records since 2.0.0 | Objects | `origin` |
|---|---:|---|
| Sweden, Statens historiska museer | {origins['swedish_history_museums']:,} | `swedish_history_museums` |
| France, Joconde | {origins['joconde']:,} | `joconde` |
| M+, Hong Kong | {origins['mplus']:,} | `mplus` |
| Science Museum Group | {origins['science_museum_group']:,} | `science_museum_group` |
| Previously reviewed museum register | {origins['museum_register']:,} | `museum_register` |
| The Museum of Modern Art, New York | {origins['moma']:,} | `moma` |
| The Metropolitan Museum of Art | {origins['met_open_access']:,} | `met_open_access` |
| Art Institute of Chicago | {origins['chicago']:,} | `chicago` |
| Smithsonian Open Access, December 2026 | {origins['smithsonian_open_access']:,} | `smithsonian_open_access` |
| Minneapolis Institute of Art | {origins['minneapolis']:,} | `minneapolis` |
| Finna.fi | {origins['finna']:,} | `finna` |
| Cooper Hewitt, historical catalogue of 2015 | {origins['cooper_2015']:,} | `cooper_2015` |
| Cleveland Museum of Art | {origins['cleveland']:,} | `cleveland` |

We retained {origins['stolar_2_0']:,} original models and added {meshes - origins['stolar_2_0']:,} reviewed reconstructions. We recovered four explicit seat heights for Vantaa 705:49 through 705:52. Two other Vantaa records (979:1 and 979:2) describe parts instead of the whole chair. They remain available in 2.0.0. Its original data and surface measurements are unchanged.

## Choose a table

[Register fields and coverage]({tables.GUIDE}) · [JSON Schema for the four register tables]({tables.SCHEMA})

Join on `id`. Each configuration has one `train` split for distribution. It has no assigned training, validation or test groups.

| Configuration | Rows | Use |
|---|---:|---|
| [objects]({CONFIGS["objects"]}) | {n:,} | One row per museum record. Filter `has_3d` to get models. |
| [creators]({CONFIGS["creators"]}) | {stats['credits']:,} | Ordered names, roles, attribution qualifiers and authority identifiers for {stats['credited_objects']:,} objects. |
| [measurements]({CONFIGS["measurements"]}) | {stats['part_measurements']:,} | Labelled measurements of seats, backs, frames and other parts for {stats['measured_objects']:,} objects. |
| [axis_checks]({CONFIGS["axis_checks"]}) | {stats['axis_checks']:,} | Compare published inches, printed centimetres and the catalogue value for each checked axis of {stats['checked_objects']:,} objects. |
| [models]({CONFIGS["models"]}) | {meshes:,} | The 154-field model catalogue, including photo credits, image terms, model checksums and shape neighbours. |
| [elevations]({CONFIGS["elevations"]}) | {meshes:,} | Orthographic WebP views and binary PNG silhouettes, with a link to each GLB. |

**Downloads** · [Objects CSV](objects.csv) · [Objects JSONL](objects.jsonl) · [Creators CSV](creators.csv) · [Measurements CSV](measurements.csv) · [Axis checks CSV](axis_checks.csv) · [SQLite](stolar.sqlite) · [Counts](release.json) · [SHA-256](SHA256SUMS)

The original model schema retains version 2.0.0 for compatibility. [STOLAR.csv](STOLAR.csv), [catalogue.jsonl](catalogue.jsonl), [field reference](FIELDS.md), [schema](schema.json) and [model statistics](stats.json) cover the {meshes:,} modelled objects. Use `objects.csv` to include the {stats['catalogue_only']:,} catalogue-only entries.

## Read the data

Set `repo_id` to the dataset ID shown at the top of this page. Pin `revision` to a commit for a repeatable analysis.

```python
from datasets import load_dataset
from huggingface_hub import hf_hub_download

def open_stolar(repo_id, revision="main"):
    objects = load_dataset(repo_id, "objects", split="train", revision=revision)
    chair = next(row for row in objects if row["has_3d"] and row["seat_height_cm"] is not None)
    model = hf_hub_download(repo_id, chair["model_path"], repo_type="dataset", revision=revision)
    return objects, chair["museum_url"], model
```

In SQLite the full register is `objects`. Join `object_credits`, `object_measurements` and `object_axis_checks` to that table by `id`. The `chairs` table and its original relationships cover only the models. Search all objects with `object_search`. Inspect flagged rows with `dimension_review`.

```sql
SELECT institution, count(*) AS objects, count(seat_height_cm) AS seat_heights,
       sum(has_3d) AS models
FROM objects
GROUP BY institution
ORDER BY objects DESC, institution;

SELECT id, axis, inches_text, converted_cm, printed_cm, catalogue_cm, status
FROM object_axis_checks
WHERE status <> 'consistent'
ORDER BY id, position;
```

## How to interpret an object

* **Identity.** `id` is the STOLAR key. Keep `accession` and `source_id` as text. `museum` identifies a source system, `institution` identifies the collection, `museum_url` links to the object and `record_url` to its data source. `origin` identifies the import batch. `credit_line` retains the museum's collection credit where available.
* **Names.** `title`, `medium`, `dating` and `measurement_text` draw on the catalogue wording. STOLAR normalizes whitespace and removes formatting tags. `type` is in Nynorsk and `type_en` in English. `material_groups` lists broad search tags, including finishes. `makers` lists distinct display names in credit order. Both lists are JSON arrays in CSV and SQLite. The creator table keeps separate roles and uncertainties. Its `position` starts at zero. Authority values can be local identifiers or URLs. Match them within their source.
* **Sets and pairs.** `title_scope` marks explicit title wording. `group` covers {stats["title_scopes"]["group"]:,} plural or group titles and `member` covers {stats["title_scopes"]["member"]:,} titles identifying a member. `unmarked` means no recognized phrase. The title alone cannot establish the number of physical seats. In `measurement_scope`, `each` marks {stats["measurement_scopes"]["each"]} Met entries with explicit per-item measurements. In {stats["measurement_scopes"]["first_member"]} Met entries, `first_member` indicates the first numbered chair in a multi-item caption. The other measurements remain in `measurement_text`. The value `unmarked` provides no information about which member was measured.
* **Dates.** `year_from` and `year_to` are inclusive bounds as reported or parsed from the date label. One end may be missing. `date_source` records the basis. Joconde dates can span a century, half-century or quarter-century. M+ ranges can cover both design and production. Swedish records keep the museum’s date label and numeric bounds. A lone approximate year such as `1650 cirka` has no upper bound. A design date can differ from a production date. Do not infer an exact year from a decade or century.
* **Measurements.** Lengths ending in `_cm` are centimetres. `measurement_source` identifies the interpretation, including any use of length as depth. `seat_height_cm` requires explicit evidence in `seat_height_label`. A blank value means no usable observation. Seat rails, frames, cushions and historical readings stay separate. In `measurements`, `kind` identifies the part, `value_cm` its length, `label` the evidence and `source_field` the field used. A numbered `extent` means the museum gave lengths without naming their axes.
* **Checks.** `reported` means no paired-unit check is available. `units_agree` means the comparable printed measures agree within 0.37 cm, allowing for rounding. `axes_and_units_agree` also checks the three named metric fields. For SMG the display starts in millimetres. The appended labelled pairs give the centimetre conversion and the export’s inch fractions. The `axis_checks` table includes {stats["flagged_axes"]} flagged measurements on {stats["flagged_dimensions"]} objects. Compare the original `inches_text`, its conversion to centimetres, the printed metric value and the value selected for the catalogue. `unit_conflict` marks inconsistent printed units, `overall_differs` a difference between a caption and the recorded overall dimensions, `axis_order` a different printed order, and `axis_inferred` an incomplete or unusual axis label. A successful check does not establish physical accuracy.
* **3D.** `model_path` and `preview_path` are relative paths. Empty paths indicate catalogue-only records. `model_method` gives the reconstruction system. GLB coordinates are in metres, with +Y up. Models were fitted to the published height, width and depth. Do not treat those fitted dimensions as independent evidence, or use inferred surfaces to fill absent museum measurements.
* **Splitting for research.** Keep related objects and visually similar photos together where possible. Use `photo_group_id` and `catalogue_groups` in the model table. Repeated designs, source imbalances and missing measurements can bias results. The sample reflects the holdings and cataloguing practices of the participating museums.

## Coverage

| Code | Collection or source | Objects | Models | Seat heights |
|---|---|---:|---:|---:|
{coverage}

## Rights and provenance

Read [terms and credits](TERMS.md) before reuse. STOLAR includes catalogue facts and AI-generated geometry under mixed source conditions. The collection does not include museum photographs or model weights. Keep the source, per-image credit and rights information with reused material. Separate rights can apply to designs.

The Museum of Modern Art, New York, [MoMA collection]({moma.UPSTREAM}), [DOI 10.5281/zenodo.25529495](https://doi.org/10.5281/zenodo.25529495) · [Chicago Open Data](https://github.com/art-institute-of-chicago/api-data) · [Finna.fi]({finna.TERMS}) and the named institutions. [Joconde, Ministère de la Culture]({joconde.UPSTREAM}), updated 23 December 2026 · [M+ Collection Data]({mplus.UPSTREAM}) · [Science Museum Group]({science.WEBSITE}), © The Board of Trustees of the Science Museum. [Statens historiska museer]({swedish.WEBSITE}) · [LSH collection]({swedish.HISTORICAL}), CC0. STOLAR made the selections and transformations. No museum endorsement is implied.

[Source code and reviews]({SOURCE}/katalog/hub) · [Report a correction]({REPOSITORY}/issues) · [glTF validation results](validator.jsonl)

**Nynorsk** · Vel `objects` for alle {f"{n:,}".replace(",", " ")} katalogpostane. Dei {f"{meshes:,}".replace(",", " ")} 3D-modellane er rekonstruksjonar. Mål frå musea står i centimeter, medan modellane bruker meter. Bruk `id` for å kople saman tabellane.
"""
