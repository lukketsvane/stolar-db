# STOLAR download tools

Extract the entire archive and open the extracted folder in a terminal. Python 3.12 is the tested version. The downloader and verifier only need Python’s standard library. They use the enclosed index for this release, including the size and SHA-256 of each archive.

## Get the collection

To browse without Python, download the [compact ZIP](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/stolar-compact.zip), extract `stolar.html` and open it in a recent browser. Search, thumbnails, silhouette comparisons and text exports work offline. Choose **Load 3D** to fetch a compressed model from GitHub. For offline rotation, extract [the gallery ZIP](https://github.com/lukketsvane/stolar-db/archive/refs/tags/stolar-v2.0.0-gallery.zip) and open `index.html`.

[Open the example in Colab](https://colab.research.google.com/github/lukketsvane/stolar-db/blob/stolar-v2.0.0/STOLAR/v2/Explore.ipynb) to try one chair, see its preview and look up the six closest 3D forms. For a local copy, use the commands below.

Choose a new folder for the data. The following commands use `chairs`. Reuse the folder to add assets or to resume an interrupted download. Existing files are checked before reuse. A conflicting file stops the download and is left untouched.

The downloader retries temporary network failures up to three times per request. If a transfer still fails, rerun the same command. A failed checksum stops the download immediately.

```sh
python3 -m katalog.download chairs
```

For a smaller download, choose one of these commands.

```sh
python3 -m katalog.download chairs --metadata
python3 -m katalog.download chairs --previews
python3 -m katalog.download chairs --museum NM VA
python3 -m katalog.download chairs --id O120564 O120670
```

All modes keep the entire catalogue, terms and manifest. Filters apply to the preview and model files. For small selections the downloader requests only the relevant bytes of each archive and checks each file against the release manifest. It falls back to downloading a complete archive when the server ignores range requests. Only your selected models are extracted.

### Get the chairs you selected in the gallery

Filter the gallery or open your saved chairs. Choose **Download** to export all matching records across every page. The **3D models ZIP** includes lightweight Draco GLBs for viewing, `models.csv` with their paths and hashes, `TERMS.md` and the complete records in `stolar.jsonl`. The **JSONL** button gives you the same records on their own.

To get the full models and previews, place `stolar.jsonl` beside the extracted `katalog` folder. In a terminal in that directory, run

```sh
python3 -m katalog.download chairs --selection stolar.jsonl
```

The downloader checks each record against this release before fetching assets. It rejects empty, edited, unknown or repeated records. You can also add `--previews` to get just the matching previews. The paths and hashes in `stolar.jsonl` describe the complete release. Use `models.csv` to find the lightweight GLBs in the gallery ZIP.

### Use existing archives

The [download guide](https://github.com/lukketsvane/stolar-db/blob/stolar-v2.0.0/STOLAR/v2/README.md) lists each archive on the versioned `stolar-v2.0.0-files` branch. The index in these tools pins the size and SHA-256 of each download. If you already have the ZIP files in `downloads`, you can read them locally.

```sh
python3 -m katalog.download chairs --from-dir downloads
```

Run a full verification after downloading all models and previews.

```sh
python3 -m katalog.publish chairs
```

The verifier checks the manifest, identities, GLB validation reports and hashes. A complete directory with no extra files is required. Read `chairs/TERMS.md` before reusing any object.

## Look up an earlier STOLAR ID

The [v1 lookup table](https://github.com/lukketsvane/stolar-db/blob/stolar-v2.0.0/STOLAR/v2/v1-crosswalk.csv) also comes with the offline gallery. Search `id` for the earlier `Objekt-ID`. Rows marked `included` use that same ID in the new catalogue. Other rows list the reasons for exclusion. A reference to a shared photograph does not establish that two objects are identical. Use `legacy_page_url` to read the original record at its archived revision.

## Look up museum acquisitions

Open `chairs/stolar.sqlite` in SQLite. This query finds chairs made before 1900 that entered a collection as a gift from 1950 onwards. The date range describes the object. The accession year describes the museum event. Only explicit acquisition dates and methods qualify.

```sql
SELECT id, title, institution, dating, accession_year, acquisition_statement, credit_line
FROM chairs
WHERE year_to < 1900 AND acquisition_method = 'gift' AND accession_year >= 1950
ORDER BY accession_year, id;
```

Search the original credits and Dutch acquisition statements in the `search` table. A blank method can mean that the museum's fields disagree, a fund was named without a method or no method was recorded.

## Compare models from three angles

The catalogue archive includes `views/train-00000-of-00001.parquet`. Each row pairs the object ID and model checksum with a 672 × 224 px WebP. The three squares show the mesh from +Z, +X and −Z at the same scale within a row. A uniform finish makes the outline visible. These views share IDs with the complete catalogue. They include the same model approximations.

With PyArrow installed, you can extract the first image from a metadata download.

```python
import hashlib
from pathlib import Path
import pyarrow.parquet as pq

path = Path("chairs/views/train-00000-of-00001.parquet")
with pq.ParquetFile(path) as table:
    row = next(table.iter_batches(batch_size=1)).to_pylist()[0]
image = row["views"]["bytes"]
assert hashlib.sha256(image).hexdigest() == row["views_sha256"]
Path("three-views.webp").write_bytes(image)
print(row["id"], row["title"], row["model_path"])
```

## Measure the silhouettes

The [standalone archive](https://raw.githubusercontent.com/lukketsvane/stolar-db/stolar-v2.0.0-files/silhouettes.zip) has one PNG per object and a CSV with the scales, areas and credits. The same PNG bytes are in the `silhouettes` column of the Parquet file above. The three squares show the mesh from +Z, +X and +Y. The last square looks down from above. All three are centred on the bounding box.

With Pillow installed, continue from the example above to count the projected area in each direction.

```python
from io import BytesIO
from PIL import Image

data = row["silhouettes"]["bytes"]
assert hashlib.sha256(data).hexdigest() == row["silhouettes_sha256"]
with Image.open(BytesIO(data)) as image:
    assert image.mode == "1" and image.size == (960, 320)
    for i, key in enumerate(("front", "side", "top")):
        tile = image.crop((i * 320, 0, (i + 1) * 320, 320))
        occupied = tile.convert("L").histogram()[255]
        cm2 = occupied * row["projection_pixel_mm"] ** 2 / 100
        assert round(cm2, 5) == row[key + "_projection_cm2"]
        print(key, round(cm2, 1), "cm²")
```

Overlaps count once. These are raster estimates from the full GLB. The top projection includes the back and arms. A projected area cannot establish the size of the seat or the contact area of the feet.

## Optional publication to Hugging Face

The maintainer can [open the publisher in Colab](https://colab.research.google.com/github/lukketsvane/stolar-db/blob/stolar-v2.0.0/STOLAR/v2/Publish.ipynb). It downloads the release from GitHub, checks the files and displays the reuse terms. Upload is off by default. Choose `stage` or `public` in the final cell and use the hidden prompt. Never paste a token into the notebook.

The two commands above do not upload anything. The following steps are for the maintainer of the collection. Use a virtual environment, a write-enabled Hub account and the complete verified directory. Sign in using the CLI prompt. Keep credentials out of scripts and command-line arguments.

```sh
python3 -m pip install huggingface-hub==0.36.2
hf auth login
hf auth whoami
python3 -m katalog.publish chairs --stage
```

This creates a private dataset called `stolar-db` in the signed-in personal account. The publisher can resume an interrupted transfer for this release. It will stop if the repository belongs to another release. To choose another dataset name, pass the same `--name` for staging and publication.

To make the checked dataset publicly accessible, run the publication command. It checks the uploaded file list and contents first.

```sh
python3 -m katalog.publish chairs --public
```

The repository includes the complete processing and validation code at [lukketsvane/stolar-db](https://github.com/lukketsvane/stolar-db). The software licence in this archive applies to the code. Data and image rights vary by record.
