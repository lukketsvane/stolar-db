# STOLAR · A museum catalogue of chairs and stools

**7,170 museum records from 88 institutions** with dates, materials, overall dimensions and a link to the source. **756** have a documented seat height. **4,251** have a downloadable 3D reconstruction. STOLAR is Norwegian for chairs.

Choose **objects** for the complete register or **elevations** for the image browser. The images show reconstructed models. They are approximate, especially at thin supports and hidden surfaces.

| c. 1450–1500 | 1845 | 1950 | 1984 |
| :---: | :---: | :---: | :---: |
| [![Curule (Folding) Chair, 1949.201](../v2/preview/CMA/CMA-126807.webp)](https://clevelandart.org/art/1949.201) | [![Stoel van notenhout, BK-1977-127](../v2/preview/RM/RM-20054829.webp)](https://www.rijksmuseum.nl/nl/collectie/object/BK-1977-127--f7569f9370962fd9f2e839e2a7517007) | [![Y-stolen, OK-1966-0108](../v2/preview/NM/OK-1966-0108.webp)](https://www.nasjonalmuseet.no/samlingen/objekt/OK-1966-0108) | [![Bel Air, W.19-2010](../v2/preview/VA/O1175028.webp)](https://collections.vam.ac.uk/item/O1175028/) |
| [Curule (Folding) Chair](https://clevelandart.org/art/1949.201) | [Stoel van notenhout](https://www.rijksmuseum.nl/nl/collectie/object/BK-1977-127--f7569f9370962fd9f2e839e2a7517007) | [Y-stolen](https://www.nasjonalmuseet.no/samlingen/objekt/OK-1966-0108) | [Bel Air](https://collections.vam.ac.uk/item/O1175028/) |
| CMA · 1949.201 | RM · BK-1977-127 | NM · OK-1966-0108 | VA · W.19-2010 |
| [Cleveland Museum of Art](https://creativecommons.org/publicdomain/zero/1.0/) | [Rijksmuseum, Amsterdam](https://creativecommons.org/publicdomain/mark/1.0/) | [Nasjonalmuseet/Annar Bjørgli](https://www.nasjonalmuseet.no/samlingen/) | [© Victoria and Albert Museum, London](https://www.vam.ac.uk/info/va-websites-terms-conditions) |

Each render links to the museum object. The photo credits link to the source terms.

## What changed in 2.3.0

Since [2.2.0](https://github.com/lukketsvane/stolar-db/tree/b2bcd0d6db1afc23cbb49d270d6da217c14d6e79/STOLAR/hub), the register has gained **124 records from Sweden**, 119 from Skokloster Castle and 5 from the Hallwyl Museum. These entries include names, dates, materials and dimensions. They have no 3D files. The [Swedish review](https://github.com/lukketsvane/stolar-db/tree/b8c9389373fd3fa9af89f6e7d5dcd861ee33e424/katalog/data/hub/swedish-review.csv) lists every candidate and explains why 118 stayed outside the register. We excluded sets with no measurements for an individual member and objects with unresolved dates or dimensions.

We also classified 48 previously unmarked titles in Dutch, Finnish, French and English. Of those, 45 name a member of a furniture set and three use group wording. The source titles, measurements and all 4,251 existing model and preview pairs are unchanged.

The [2.0.0 release](https://github.com/lukketsvane/stolar-db/tree/stolar-v2.0.0/STOLAR/v2) paired every entry with a model. The expanded register includes documented objects whose photographs or models could not be used. Each row counts one museum record. A record can cover a pair or a set, and several records can share a design.

| Added records since 2.0.0 | Objects | `origin` |
|---|---:|---|
| Sweden, Statens historiska museer | 124 | `swedish_history_museums` |
| France, Joconde | 481 | `joconde` |
| M+, Hong Kong | 59 | `mplus` |
| Science Museum Group | 23 | `science_museum_group` |
| Previously reviewed museum register | 548 | `museum_register` |
| The Museum of Modern Art, New York | 350 | `moma` |
| The Metropolitan Museum of Art | 317 | `met_open_access` |
| Art Institute of Chicago | 284 | `chicago` |
| Smithsonian Open Access, December 2026 | 216 | `smithsonian_open_access` |
| Minneapolis Institute of Art | 172 | `minneapolis` |
| Finna.fi | 199 | `finna` |
| Cooper Hewitt, historical catalogue of 2015 | 134 | `cooper_2015` |
| Cleveland Museum of Art | 24 | `cleveland` |

We retained 4,239 original models and added 12 reviewed reconstructions. We recovered four explicit seat heights for Vantaa 705:49 through 705:52. Two other Vantaa records (979:1 and 979:2) describe parts instead of the whole chair. They remain available in 2.0.0. Its original data and surface measurements are unchanged.

## Choose a table

The GitHub links for SQLite and the full model catalogue download [the data archive](stolar-data.zip). The complete elevation table is part of the [restored release](README.md#restore-the-complete-release).

[Register fields and coverage](REGISTRY.md) · [JSON Schema for the four register tables](register.schema.json)

Join on `id`. Each configuration has one `train` split for distribution. It has no assigned training, validation or test groups.

| Configuration | Rows | Use |
|---|---:|---|
| [objects](objects.parquet) | 7,170 | One row per museum record. Filter `has_3d` to get models. |
| [creators](creators.parquet) | 5,803 | Ordered names, roles, attribution qualifiers and authority identifiers for 3,665 objects. |
| [measurements](measurements.parquet) | 1,767 | Labelled measurements of seats, backs, frames and other parts for 919 objects. |
| [axis_checks](axis_checks.parquet) | 7,978 | Compare published inches, printed centimetres and the catalogue value for each checked axis of 2,660 objects. |
| [models](stolar-data.zip) | 4,251 | The 154-field model catalogue, including photo credits, image terms, model checksums and shape neighbours. |
| [elevations](README.md#restore-the-complete-release) | 4,251 | Orthographic WebP views and binary PNG silhouettes, with a link to each GLB. |

**Downloads** · [Objects CSV](objects.csv) · [Objects JSONL](objects.jsonl) · [Creators CSV](creators.csv) · [Measurements CSV](measurements.csv) · [Axis checks CSV](axis_checks.csv) · [SQLite](stolar-data.zip) · [Counts](release.json) · [SHA-256](SHA256SUMS)

The original model schema retains version 2.0.0 for compatibility. [STOLAR.csv](stolar-data.zip), [catalogue.jsonl](stolar-data.zip), [field reference](FIELDS.md), [schema](schema.json) and [model statistics](stats.json) cover the 4,251 modelled objects. Use `objects.csv` to include the 2,919 catalogue-only entries.

## Read the data

When using the Hugging Face release, set `repo_id` to its dataset ID. Pin `revision` to a commit for a repeatable analysis.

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
* **Sets and pairs.** `title_scope` marks explicit title wording. `group` covers 74 plural or group titles and `member` covers 325 titles identifying a member. `unmarked` means no recognized phrase. The title alone cannot establish the number of physical seats. In `measurement_scope`, `each` marks 40 Met entries with explicit per-item measurements. In 2 Met entries, `first_member` indicates the first numbered chair in a multi-item caption. The other measurements remain in `measurement_text`. The value `unmarked` provides no information about which member was measured.
* **Dates.** `year_from` and `year_to` are inclusive bounds as reported or parsed from the date label. One end may be missing. `date_source` records the basis. Joconde dates can span a century, half-century or quarter-century. M+ ranges can cover both design and production. Swedish records keep the museum’s date label and numeric bounds. A lone approximate year such as `1650 cirka` has no upper bound. A design date can differ from a production date. Do not infer an exact year from a decade or century.
* **Measurements.** Lengths ending in `_cm` are centimetres. `measurement_source` identifies the interpretation, including any use of length as depth. `seat_height_cm` requires explicit evidence in `seat_height_label`. A blank value means no usable observation. Seat rails, frames, cushions and historical readings stay separate. In `measurements`, `kind` identifies the part, `value_cm` its length, `label` the evidence and `source_field` the field used. A numbered `extent` means the museum gave lengths without naming their axes.
* **Checks.** `reported` means no paired-unit check is available. `units_agree` means the comparable printed measures agree within 0.37 cm, allowing for rounding. `axes_and_units_agree` also checks the three named metric fields. For SMG the display starts in millimetres. The appended labelled pairs give the centimetre conversion and the export’s inch fractions. The `axis_checks` table includes 18 flagged measurements on 13 objects. Compare the original `inches_text`, its conversion to centimetres, the printed metric value and the value selected for the catalogue. `unit_conflict` marks inconsistent printed units, `overall_differs` a difference between a caption and the recorded overall dimensions, `axis_order` a different printed order, and `axis_inferred` an incomplete or unusual axis label. A successful check does not establish physical accuracy.
* **3D.** `model_path` and `preview_path` are relative paths. Empty paths indicate catalogue-only records. `model_method` gives the reconstruction system. GLB coordinates are in metres, with +Y up. Models were fitted to the published height, width and depth. Do not treat those fitted dimensions as independent evidence, or use inferred surfaces to fill absent museum measurements.
* **Splitting for research.** Keep related objects and visually similar photos together where possible. Use `photo_group_id` and `catalogue_groups` in the model table. Repeated designs, source imbalances and missing measurements can bias results. The sample reflects the holdings and cataloguing practices of the participating museums.

## Coverage

| Code | Collection or source | Objects | Models | Seat heights |
|---|---|---:|---:|---:|
| VA | Victoria and Albert Museum | 1,259 | 1,157 | 261 |
| MET | The Metropolitan Museum of Art | 1,209 | 755 | 30 |
| FI | Finna.fi participating institutions | 1,157 | 861 | 89 |
| NM | Nasjonalmuseet | 668 | 608 | 5 |
| RM | Rijksmuseum | 607 | 517 | 308 |
| JOC | Collections des musées de France (Joconde) | 481 | 0 | 0 |
| MOMA | The Museum of Modern Art, New York | 350 | 0 | 59 |
| AIC | Art Institute of Chicago | 286 | 2 | 0 |
| MIA | Minneapolis Institute of Art | 252 | 71 | 0 |
| CH | Cooper Hewitt, Smithsonian Design Museum | 232 | 88 | 0 |
| NMAH | National Museum of American History, Smithsonian Institution | 198 | 11 | 0 |
| SHM | Statens historiska museer, Sweden | 124 | 0 | 0 |
| CMA | Cleveland Museum of Art | 86 | 56 | 0 |
| MNF | Mobilier national | 75 | 62 | 0 |
| NMAAHC | National Museum of African American History and Culture, Smithsonian Institution | 62 | 27 | 0 |
| MPLUS | M+, Hong Kong | 59 | 0 | 0 |
| SMG | Science Museum Group | 23 | 0 | 0 |
| WM | Wien Museum | 21 | 18 | 4 |
| JPGM | J. Paul Getty Museum | 10 | 9 | 0 |
| MKG | Museum für Kunst und Gewerbe Hamburg | 5 | 4 | 0 |
| MV | Museums Victoria | 3 | 3 | 0 |
| WAM | Walters Art Museum | 3 | 2 | 0 |

## Rights and provenance

Read [terms and credits](TERMS.md) before reuse. STOLAR includes catalogue facts and AI-generated geometry under mixed source conditions. The collection does not include museum photographs or model weights. Keep the source, per-image credit and rights information with reused material. Separate rights can apply to designs.

The Museum of Modern Art, New York, [MoMA collection](https://github.com/MuseumofModernArt/collection/tree/6aa8da0a95e87ca67ed248577bf102a5c33afb40), [DOI 10.5281/zenodo.25529495](https://doi.org/10.5281/zenodo.25529495) · [Chicago Open Data](https://github.com/art-institute-of-chicago/api-data) · [Finna.fi](https://www.kiwi.fi/spaces/Finna/pages/53839699/Finna+API+Terms+of+Use) and the named institutions. [Joconde, Ministère de la Culture](https://www.data.gouv.fr/datasets/collections-des-musees-de-france-base-joconde), updated 23 December 2026 · [M+ Collection Data](https://github.com/mplusmuseum/collection-data/tree/e6c7792335589b5507c3dee202a65a8348b6f8c0) · [Science Museum Group](https://collection.sciencemuseumgroup.org.uk), © The Board of Trustees of the Science Museum. [Statens historiska museer](https://samlingar.shm.se) · [LSH collection](https://github.com/lshSWE/collection/tree/94dda6b3977ac740c7b46ddf90d7140daa06c84a), CC0. STOLAR made the selections and transformations. No museum endorsement is implied.

[Source code and reviews](https://github.com/lukketsvane/stolar-db/tree/b8c9389373fd3fa9af89f6e7d5dcd861ee33e424/katalog/hub) · [Report a correction](https://github.com/lukketsvane/stolar-db/issues) · [glTF validation results](validator.jsonl)

**Nynorsk** · Vel `objects` for alle 7 170 katalogpostane. Dei 4 251 3D-modellane er rekonstruksjonar. Mål frå musea står i centimeter, medan modellane bruker meter. Bruk `id` for å kople saman tabellane.
