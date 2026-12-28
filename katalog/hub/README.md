# Rebuild STOLAR 2.2.0

[Downloads](../../STOLAR/hub/) · [Selection and sources](../data/hub/) · [Terms](../../STOLAR/hub/TERMS.md)

Use the [download guide](../../STOLAR/hub/README.md) to open the tables or restore the exact Hub directory. This page covers the independent build from catalogue facts and reviewed models. Nothing here requires a Hugging Face account.

## Build from the reviewed inputs

Run from the project root on Linux with Python 3.12, a C++17 compiler and Node.js. Use a work directory outside the repository. The download command verifies the original STOLAR 2.0.0 archive index and each extracted file. Keep the reference release and its hard-linked assets read-only.

```sh
W="$(mktemp -d)"
python3.12 -m venv "$W/venv"
. "$W/venv/bin/activate"
python -m pip install -r katalog/requirements.txt
npm ci --prefix katalog
c++ -std=c++17 -O3 -fPIC -shared katalog/raster.cpp -o "$W/raster.so"
python -m katalog.download "$W/v2"
python -m katalog.hub.build "$W/v2" "$W/hub" \
  --raster "$W/raster.so" --feature-cache "$W/form"
python -m katalog.hub.publish "$W/hub"
```

The build requires a new output directory. With no model cache it computes all shape features from the GLBs. The cache key includes the model digest. The final command runs a read-only integrity check. See the [source list](../data/hub/README.md) to repeat the eleven imports. Only the checked snapshots are needed here.

1. [models.py](models.py) checks the original release manifest, retains 4,239 models and reads the twelve new GLB and WebP pairs. It matches each photo to the archived museum facts, checks geometry and colours, tests for repeated images, then recomputes groups and nearest shapes over the new population.
2. [catalogue.py](catalogue.py) reviews any earlier exclusions, applies the documented Vantaa corrections and builds the register. It checks all four identity keys, every required field, date and measurement ranges, the labelling of component dimensions and the completeness of model links.
3. [tables.py](tables.py) writes and reads back CSV, JSONL, Parquet and SQLite. It checks roles and measurement positions, foreign keys, full-text search, SQLite integrity and every axis comparison. [dictionary.py](dictionary.py) validates each typed register row against JSON Schema 2020-12 and counts the populated values in each column. The 154-field model schema retains its original version. `release.json` describes the broader register.
4. [elevations.py](elevations.py) reuses the original orthographic views and masks for every retained model and renders the additions. The builder checks the image bytes and projections, runs the Khronos glTF validator on every model and verifies the complete file manifest and dataset card.

## Reproduce the twelve new models

This optional path starts from museum photographs. It requires the pinned CPU reconstruction environment, additional disk space for the model weights and network access to the sources. The release itself contains no photographs or weights. Review the [source conditions](../../STOLAR/hub/TERMS.md) first.

```sh
python -m pip install -r katalog/requirements-reconstruct.txt
git clone https://github.com/VAST-AI-Research/TripoSR.git "$W/TripoSR"
python -m katalog.hub.reproduce "$W/reconstruction" \
  --raster "$W/raster.so" --source "$W/TripoSR" --force
```

The reconstruction code reads TripoSR commit `107cefdc244c39106fa830359024f6a2f1c78871`. It uses the image checksum, a segmentation mask, the foreground crop at ratio 0.85 and the reviewed density threshold. The checks cover the mask digest, palette, raw mesh, fitted geometry and final GLB and WebP digests. An image change or numerical difference can stop reproduction. The packaged assets remain independently verifiable.

| Object | Reference | Threshold | Reviewed geometric adjustment |
|---|---|---:|---|
| CMA-131812 | Alternate 1 | 25 | Reconnect the side stretcher beside the right foot |
| CMA-371038 | Primary | 4 | Join the rear stretcher to the centre of the lower frame |
| FI-museovirasto.452EC4BB678294A2009D5431ABDA9593 | Primary | 9 | None |
| FI-museovirasto.DC742C9A49BFA251B1A03161C9EBFABD | Primary | 9 | None |
| FI-tmk.160988564560600 | Primary | 4 | Align the curved feet below 90 mm |
| MET-194544 | Alternate 1 | 25 | Align the feet below 95 mm |
| MET-197161 | Primary | 9 | None |
| MET-205082 | Alternate 2 | 25 | None |
| MET-219 | Alternate 1 | 25 | Align the feet below 100 mm |
| MET-234 | Primary | 9 | None |
| MIA-19545 | Primary | 9 | Align the feet below 75 mm |
| MIA-24411 | Primary | 9 | None |

The two Finnish National Museum chairs have separate accessions and source photographs. Some thin bars in their backs lean or merge in the models. The third Finnish reconstruction, from Turku, has approximate scrolls and finials. All three use credited CC BY 4.0 photographs. The release contains their reconstructions and source citations.

The two spans are estimated connections between surviving pieces. Each must join two surfaces, preserve the bounding box and add less than 2% to the model volume. The control points and radii are stored in millimetres. See [the review log](../data/hub/reconstructions.jsonl.gz) for the limits of each reconstruction. The models approximate hidden surfaces, carved decoration, thin supports and perforations. Use the museum's measurements for analysis.

## Test and package a build

```sh
python -m unittest discover -s tests
python -m katalog.hub.package "$W/hub" "$W/transport"
python3.12 -m venv "$W/client"
"$W/client/bin/python" -m pip install datasets==5.2.0 huggingface-hub==2.8.0 Pillow==13.0.0
HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 "$W/client/bin/python" tests/hub_load.py "$W/hub"
PYTHONPATH=. HF_HUB_OFFLINE=1 "$W/client/bin/python" tests/hub_stage.py "$W/hub" --seal "$W/hub/SHA256SUMS"
```

[hub_load.py](../../tests/hub_load.py) opens all six configurations through `datasets`, checks their joins and decodes sample images. [hub_stage.py](../../tests/hub_stage.py) exercises the upload code offline with the installed SDK, simulates interruption after 300 files and verifies a resume and repeat invocation. It writes only to a temporary local directory. The transport keeps the original models in the versioned 2.0.0 archives. [restore.py](restore.py) accepts only whitelisted members and checks the reassembled files against `SHA256SUMS`. Use PyArrow 27.0.0 for identical elevation bytes. A fresh export on another system can differ at the byte level, particularly in SQLite. Restore from the transport to get the exact published files.

Generate the reader and maintainer notebooks with `python -m katalog.hub.notebooks STOLAR/hub <commit>` after the verified transport is available at that GitHub commit. A new build must be reviewed before replacing the pinned files. Upload requires an explicit mode and the matching manifest. The publisher refuses to overwrite a different release or a dataset it does not recognize.

## Compare editions

Run `python -m katalog.hub.review STOLAR/hub/review --check` to verify the published CSVs. Use a new directory without `--check` to generate another copy. The `change` column compares 2.2.0 with 2.0.0. The `change_since_2_1` column compares it with the [2.1.0 register](https://github.com/lukketsvane/stolar-db/tree/5647642a07c89b1487f803f7d44efdd661589338/STOLAR/hub). To check that transition offline, the script reverses the documented additions in memory, checks the exact prior JSONL digest and verifies all 8,496 prior GLB and preview hashes in path order. The comparison also reads the original catalogue and checks the digest of every retained model and preview against the new manifest. It also checks the current object and axis tables before grouping by institution. The [three CSVs](../../STOLAR/hub/review/) are review aids outside the sealed Hub tree.

The [review gallery](../../STOLAR/hub/review/models/) pairs each preview from `reconstructions.zip` with its views from `new-views.parquet`. Run `python -m katalog.hub.gallery STOLAR/hub/review/models --check` to verify its renderings, photo credits, links and reconstruction notes against the transport.
