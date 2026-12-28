# STOLAR 2.3.0

**7,170 museum records from 88 institutions** cover chairs and stools with dates, materials, measurements, accession numbers and source links. **4,251** have a GLB model and a preview. **756** have a documented seat height. A museum record can describe a pair or a set.

[Download the tables and searchable SQLite database](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/stolar-data.zip) · [Objects CSV](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/objects.csv) · [Objects Parquet](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/objects.parquet) · [Dataset card](DATASET.md) · [Fields and coverage](REGISTRY.md) · [Register schema](register.schema.json) · [Terms](TERMS.md)

[Explore on Colab](https://colab.research.google.com/github/lukketsvane/stolar-db/blob/ea73646c67e64f766b3f03cf20b8aca24d92dae0/STOLAR/hub/Explore.ipynb) · [Download the notebook](https://raw.githubusercontent.com/lukketsvane/stolar-db/ea73646c67e64f766b3f03cf20b8aca24d92dae0/STOLAR/hub/Explore.ipynb) · [Swedish review](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/katalog/data/hub/swedish-review.csv) · [Twelve additional models](review/models/README.md) · [Institution coverage](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/review/coverage.csv) · [Changes by ID](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/review/changes.csv) · [Measurement review](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/review/dimension-review.csv)

**Nynorsk** · Last ned [tabellane og databasen](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/stolar-data.zip) eller opne [katalogen i CSV](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/objects.csv). Bruk `id` til å kople saman tabellane, og les inventarnummer som tekst. Sidan versjon 2.2.0 har vi lagt til 124 svenske katalogpostar og merkt 48 titlar som viser til grupper eller delar av møbelsett. Av dei 7 170 postane har 2 919 katalogopplysningar utan 3D-modell. [Galleriet for 2.0.0](../v2/README.md) og [analysen av setehøgd](../surfaces/README.md) er framleis tilgjengelege.

## Choose a file

| File | Rows | Contents |
|---|---:|---|
| [Objects](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/objects.parquet) · [CSV](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/objects.csv) · [JSONL](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/objects.jsonl) | 7,170 | One museum record per `id` with `has_3d`, `title_scope`, `measurement_scope` and `dimension_status` |
| [Creators](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/creators.parquet) · [CSV](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/creators.csv) | 5,803 | Ordered credits for 3,665 objects with names, roles, qualifications and authority identifiers |
| [Measurements](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/measurements.parquet) · [CSV](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/measurements.csv) | 1,767 | Seat, back, frame and cushion measurements for 919 objects, with their source labels |
| [Axis checks](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/axis_checks.parquet) · [CSV](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/axis_checks.csv) | 7,978 | Original inches, converted centimetres, source metric values and the chosen value for 2,660 objects |
| [Model catalogue inside the data archive](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/stolar-data.zip) | 4,251 | All [154 fields](FIELDS.md), [JSON Schema](schema.json), 3D file digests, photo credits, similarity links and [validation results](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/validator.jsonl) |
| [New model views](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/new-views.parquet) · [GLB and WebP pairs](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/reconstructions.zip) | 12 | [Front, side and top views](review/models/README.md) with photo credits. The [complete release](#restore-the-complete-release) includes all 4,251 GLB files, previews, views and silhouettes. |

`stolar-data.zip` is about 36 MiB and includes the objects, related tables, model catalogue, `stolar.sqlite`, dataset card and terms. The archive omits model binaries and rendered images. Use `id` for joins. Read `source_id` and `accession` as text. CSV uses UTF-8 with a BOM. List fields use JSON arrays in CSV and SQLite.

## Search the collection

[Download the offline reviewer · 39 MiB](https://raw.githubusercontent.com/lukketsvane/stolar-db/771c087733a1f145364b66de81a5210cdb34891e/STOLAR/review/stolar-review.zip). Extract the ZIP and open `stolar-review.html` in Firefox or Chromium. Compare unit conflicts, title changes and Swedish source decisions. The file includes all 7,170 records and the 4,251 sets of rendered views. Use **Export CSV** to save notes and **Import review CSV** to continue later.

In [Explore.ipynb](https://raw.githubusercontent.com/lukketsvane/stolar-db/ea73646c67e64f766b3f03cf20b8aca24d92dae0/STOLAR/hub/Explore.ipynb), the first search shows the 124 records added in 2.3.0. Try `björk` for birch or `1888_SKO` for a specific chair. Select **All** for earlier records and models, or choose any museum code. Select **member** or **group** to check how titles describe sets. Use the width and seat-height filters together to narrow the results. This notebook needs no sign-in.

Open `stolar.sqlite` with SQLite 3.37 or newer and FTS5. The `objects` table includes the 2,919 records with no model. The `chairs` table contains the modelled subset. Run the first query to search across titles, maker names, materials, institutions and accession numbers.

```sql
SELECT o.id, o.title, o.institution, o.dating, o.seat_height_cm, o.museum_url
FROM object_search AS s
JOIN objects AS o ON o.id = s.id
WHERE object_search MATCH 'Wegner'
ORDER BY o.year_from, o.id;

SELECT id, axis, inches_text, converted_cm, printed_cm, catalogue_cm, status
FROM object_axis_checks
WHERE status <> 'consistent'
ORDER BY id, position;
```

The [short review table](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/review/dimension-review.csv) puts all 18 flagged axes next to the full measurement text and museum links. To omit the 13 affected records in an analysis, filter by `dimension_status`. The `reported` group includes observations without an independent unit comparison. The [annotated worksheet](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/review/dimension-notes.csv) explains the evidence for each of the 13 records.

```sql
SELECT id, institution, height_cm, width_cm, depth_cm, dimension_status
FROM objects
WHERE dimension_status IN ('reported', 'units_agree', 'axes_and_units_agree')
ORDER BY id;
```

Join the tables on `id`. Four accession numbers occur at more than one institution. For example, `1986.425` identifies both [AIC-109695](https://www.artic.edu/artworks/109695) in Chicago and [MET-484643](https://www.metmuseum.org/art/collection/search/484643) at the Met. These are different objects. The following query finds all eight affected records.

```sql
SELECT id, accession, title, institution, museum_url
FROM objects
WHERE accession IN (
    SELECT accession FROM objects
    GROUP BY accession HAVING count(DISTINCT institution) > 1
)
ORDER BY accession, institution;
```

To inspect the Swedish additions, this query uses the source code shared by the two museums. The `institution` column identifies each holding collection.

```sql
SELECT institution, count(*) AS records, min(year_from) AS earliest_start,
       max(year_to) AS latest_end
FROM objects
WHERE museum = 'SHM'
GROUP BY institution
ORDER BY records DESC;
```

### How to interpret the checks

* Overall measurements are in centimetres. Seat height requires explicit evidence in `seat_height_label`. An empty value means no usable observation. A rail, cushion or simulated surface cannot supply a missing seat height. Of the 756 records with a documented seat height, 604 also have a 3D model.
* `dimension_review` lists 13 records with 18 flagged axes. Six records have inconsistent printed units, four have a discrepancy between the caption and named overall dimensions, two have incomplete or unusual axis labels and one presents the axes out of order. The [axis table](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/axis_checks.csv) keeps the competing observations.
* `title_scope` identifies 74 group titles and 325 titles naming a member. `measurement_scope` independently marks 40 per-member labels and two entries using the first numbered member in a longer caption. The text alone cannot establish the number of physical chairs.
* The GLBs use metres and +Y up. They are approximate reconstructions fitted to published dimensions. Thin supports, hidden surfaces and fine details can differ from the originals. Review the [credits and source conditions](TERMS.md) before reuse.

### Changes since 2.2.0

**124 records from Sweden** bring the total to 7,170. The 119 entries from Skokloster Castle and five from the Hallwyl Museum include 12 maker credits. These records have catalogue data only. All 4,251 previous GLB and preview pairs are intact.

The [Swedish review](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/katalog/data/hub/swedish-review.csv) lists each of the 242 candidates, the museum links, quantity where reported, current and earlier dates, and the selection decision. We checked each named axis against both the museum’s object page and the older inventory. Of the 118 entries withheld, 101 describe sets with no per-member measurements, 12 lack dates, two have revised date bounds, one lacks a numeric width, one exceeds the size limit and one has conflicting quantities.

All 7,046 earlier IDs remain. **6,998 object rows are identical** to [2.2.0](https://github.com/lukketsvane/stolar-db/tree/b2bcd0d6db1afc23cbb49d270d6da217c14d6e79/STOLAR/hub). Only `title_scope` changed for 48 rows. Of these, 45 titles identify members of furniture sets and three use group wording. Filter `change_since_2_2` in the [change list](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/review/changes.csv) to inspect them.

### Changes from 2.1.0 to 2.2.0

Version 2.2.0 retained all 6,483 records and 4,248 models from 2.1.0. The 563 additional records contributed 331 creator credits.

| Source | Records | What was checked |
|---|---:|---|
| French museums through Joconde | 481 | The official export and individual POP notices agree on the identifiers and catalogued fields. Each primary inventory number is unique within its museum. |
| M+, Hong Kong | 59 | The archive and museum pages agree. 57 titles include Traditional Chinese alongside English. |
| Science Museum Group, UK | 23 | All three named millimetre values agree with the public caption and the source inch fractions. |

Three Finnish objects gained [models](review/models/README.md). Two other records gained explicit seat heights, 96.2 cm for MoMA’s W.W. Stool (`MOMA-1981`) and 36.8 cm for the Met’s "#400" Armchair (`MET-484197`). The other 6,478 object rows stayed identical in that update. The [2.1.0 files](https://github.com/lukketsvane/stolar-db/tree/bc2bf36e442d9be25a70ec5b325500e46b1725d7/STOLAR/hub) remain available separately.

### Changes from 2.0.0

Of the original 4,241 records, 4,239 retain the same GLB and preview bytes. Two Vantaa entries supplied dimensions of the back and seat in place of overall measurements, so they were excluded. Four other Vantaa records gained documented seat heights. The new register also includes 548 entries reconsidered independently of photo or model quality and 2,259 additions from eleven collections or data services. The twelve new reconstructions belong to the 548.

The [change list](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/review/changes.csv) covers all 7,172 IDs present across the four editions, including two exclusions. Use `change_since_2_2` for 2.2 to 2.3, `change_since_2_1` for 2.1 to 2.2 and `change` for differences from 2.0.0. The `retained` status compares the shared fields in the object register and the two file digests. Model similarity rankings can still change as the collection grows. The [institution table](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/review/coverage.csv) reports additions, exclusions, models, named creators, seat heights and measurement checks.

See the [source editions and review decisions](../../katalog/data/hub/README.md), [coverage](release.json) and [original 2.0.0 release](https://github.com/lukketsvane/stolar-db/releases/tag/stolar-v2.0.0). The original release is unchanged.

## Restore the complete release

Use a new working folder with Python 3.12 and about 7 GB free. Download [stolar-tools.zip](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/stolar-tools.zip), [stolar-data.zip](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/stolar-data.zip) and [reconstructions.zip](https://raw.githubusercontent.com/lukketsvane/stolar-db/242415eb51ef07f6cd7fa0699f15c73b90c925c7/STOLAR/hub/reconstructions.zip) into it. The tools include the release manifest, the versioned 2.0.0 archive index and the new views.

```sh
python3.12 -m venv env
. env/bin/activate
python -m pip install pyarrow==27.0.0
python -m zipfile -e stolar-tools.zip tools
cp stolar-data.zip reconstructions.zip tools/STOLAR/hub/
cd tools
python -m katalog.download ../v2
python -m katalog.hub.restore ../v2 ../stolar-hub
python -m katalog.hub.publish ../stolar-hub
```

No sign-in is needed for these checks. They reuse the original downloads, verify the new models, assemble the complete elevation table and check all 8,526 files. If the download is interrupted, rerun it with the same paths. Keep the restored files and originals read-only because the installer can share their underlying data through hard links.

[Transport checksums](transport.json) cover the small distribution files. [SHA256SUMS](SHA256SUMS) covers the complete Hub tree except for the manifest itself. The checksums refer to paths **inside the restored directory**. See [build and verification](../../katalog/hub/README.md) for a fresh build from the reviewed museum snapshots.

### Publish to Hugging Face

[Publish with Colab](https://colab.research.google.com/github/lukketsvane/stolar-db/blob/ea73646c67e64f766b3f03cf20b8aca24d92dae0/STOLAR/hub/Publish.ipynb) · [Download the notebook](https://raw.githubusercontent.com/lukketsvane/stolar-db/ea73646c67e64f766b3f03cf20b8aca24d92dae0/STOLAR/hub/Publish.ipynb)

Run the first two code cells to restore the files. The final cell defaults to verification only. To publish, set `action` to `public`, run that cell and approve the short code at Hugging Face. Choose the personal account that will own `stolar-db`. Keep passwords and tokens out of the notebook.

The six configurations are `objects` (default), `creators`, `measurements`, `axis_checks`, `models` and `elevations`. The maintainer can run these commands from `tools` after restoration.

```sh
python -m pip install huggingface-hub==2.8.0
hf auth login
hf auth whoami
python -m katalog.hub.publish ../stolar-hub --public
```

The command creates `stolar-db` under the signed-in personal account. It first uploads privately and checks the remote files before changing visibility. Use `--stage` for a private upload only. If interrupted, rerun under the same account to resume. An unrelated repository or a different release manifest stops the upload.
