"""Render the dataset card from the checked release, without hard-coded counts."""

from .schema import RELEASE, REPOSITORY, TAG, VERSION

PARQUET = "data/train-00000-of-00001.parquet"


def render(stats, example, *, pilot=False):
    n = stats["entries"]
    filled = stats["populated"]
    title = "STOLAR " + VERSION + (" · local test subset" if pilot else "")
    sources = "\n".join(f"| {key} | {value:,} |" for key, value in stats["sources"].items())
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
  data_files:
  - split: train
    path: {PARQUET}
---

# {title}

{n:,} accessioned chairs, armchairs, stools and other single-seat objects from {len(stats["institutions"])} institutions. Each record has a source link, title, inventory number, dating, materials, overall height, width and depth, a standalone 3D model and a transparent preview. The catalogue is multilingual. The normalized types are available in Nynorsk and English.

**The models are AI reconstructions.** The collection measurements come from catalogues. Meshes were fitted to those dimensions. Their shape, hidden surfaces, colours and details are approximate.

## Explore the data

The single `train` split is the whole catalogue. It has no predefined training or evaluation subsets. The [GitHub release]({RELEASE}) provides archive downloads. The [source repository]({REPOSITORY}/tree/{TAG}) includes the processing code, review decisions and a web viewer.

| File | Contents |
|---|---|
| `{PARQUET}` | Typed records with lists and structured creator, origin and date fields |
| `catalogue.jsonl` | One complete UTF-8 JSON object per line |
| `STOLAR.csv` | Same fields with arrays encoded as JSON and blank scalar values for nulls |
| `stolar.sqlite` | Local database with full-text search, child tables, indexes and reporting views |
| `schema.json` | Field descriptions and a JSON Schema for each entry |
| `models/<source>/<id>.glb` | Self-contained binary glTF 2.0, metres, Y up, origin at the centre of the bounding box floor |
| `preview/<source>/<id>.webp` | 384 × 384 px transparent image rendered from the distributed mesh |
| `stats.json` | Totals, coverage by field, source counts and measurement ranges |
| `validator.jsonl` | Per-model Khronos glTF checks and file digests |
| `SHA256SUMS` | SHA-256 for every other release file |

### Fetch a single chair

Set `STOLAR_REPO` to the full Hub dataset name shown on its dataset page. This example downloads the catalogue and the two assets belonging to one record.

```python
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
```

### Search offline

```sql
SELECT c.id, c.title, c.institution, c.height_cm, c.model_path
FROM search JOIN chairs AS c ON c.id = search.id
WHERE search MATCH 'leather OR lær'
ORDER BY c.height_cm, c.id
LIMIT 20;
```

## Coverage and provenance

| Source code | Objects |
|---|---:|
{sources}

Source codes and image reuse conditions are listed in [TERMS.md](TERMS.md). FI covers several institutions contributing to Finna. Accession numbers are strings. Keep prefixes, punctuation and leading zeroes. The object is the unit of observation. Several objects may share a design.

* All {n:,} records use the same {stats["fields"]}-field schema. Undocumented facts remain null or empty lists. A date can have an open bound. Negative years denote BCE.
* {filled["makers"]:,} have named contributors. `maker_status` distinguishes anonymous, unidentified and unrecorded authorship. Consult attribution qualifiers before assigning credit.
* {filled["seat_height_cm"]:,} have a documented seat height. {filled["seat_rail_height_cm"]:,} have a separate rail height. A missing seat measurement is never inferred from a model. Part-specific measurements include their evidence labels.
* `styles` contains source vocabulary. `legacy_style` is a previous STOLAR project classification. `date_note` flags explicit reconciliation rules. Source dating remains available for inspection.
* {stats["historical_comparisons"]:,} records are linked to an earlier Met catalogue by object ID and accession. Values from a more recent source take priority.
* Records with shared accession numbers at the same institution, identical reference files, identical decoded pixels or repeated mesh fingerprints are excluded. Reviewed image variants are consolidated. `photo_group_id` connects visually similar photos by perceptual hash and thumbnail difference. It can help avoid leakage across data splits. It does not establish identity of design or ownership.

## Geometry and quality

{stats["method"].get("Hunyuan3D-2", 0):,} models use geometry from the earlier Hunyuan3D-2 archive. {stats["method"].get("TripoSR", 0):,} were reconstructed with TripoSR. The processing removes minute disconnected islands, reduces the mesh, estimates its orientation, fits all three measured extents and embeds provenance. Models with vertex colours retain an approximate colour interpretation. The other objects use a neutral display material. When an official museum model was available, its separate link and SHA-256 are included.

The full files were checked for valid bounds and normals, closed oriented edges, positive enclosed volume, zero-area faces, duplicate geometry, valid previews and agreement with the record. Each passed Khronos glTF validation without errors or warnings. This does not verify historical accuracy, manufacturability, strength, hidden joints or fine ornament.

See [TERMS.md](TERMS.md) for attribution, limitations and individual source terms. Retain the object link, image credit, rights reference and the notice of AI reconstruction. The distribution does not contain the source photos.
"""
