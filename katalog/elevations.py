"""Orthographic renders and binary silhouettes of each distributed mesh."""

import io
from pathlib import Path

import numpy as np
from PIL import Image

from . import projections
from .common import digest, dumps
from .inspect_glb import unpack
from .preview import renderer
from .schema import arrow_schema

SIZE = 224
ANGLES = (0, 90, 180)
FIELDS = ("id", "title", "type_en", "dating", "year_from", "year_to", "makers", "material_groups",
          "height_cm", "width_cm", "depth_cm", "museum", "institution", "accession", "museum_url",
          "image_credit", "image_rights", "model_path", "model_method", "model_sha256", "photo_group_id",
          *projections.FIELDS)


def schema():
    import pyarrow as pa

    # Datasets recognises an Image via this semantic tag. Arrow clients can read
    # the WebP bytes with no Hub account, decoding library or follow-up request.
    source = arrow_schema()
    image = pa.struct([("bytes", pa.binary()), ("path", pa.string())])
    names = ("views", "silhouettes")
    tags = {"info": {"features": {name: {"_type": "Image"} for name in names}}}
    return pa.schema([source.field("id"), *(pa.field(name, image) for name in names),
                      *[source.field(k) for k in FIELDS[1:]],
                      *(pa.field(name + "_sha256", pa.string(), nullable=False) for name in names)],
                     metadata={**source.metadata, b"huggingface": dumps(tags).encode()})


def render_strip(render, vertices, normals, faces):
    """Use one scale and a neutral surface across all three projections."""
    points = vertices.astype(float)
    span = np.ptp(points, axis=0).max()
    if span <= 0:
        raise ValueError("Empty projection")
    canvas = Image.new("RGB", (len(ANGLES) * SIZE, SIZE), (252, 251, 248))
    for i, yaw in enumerate(ANGLES):
        tile = render((points, faces, normals, None), yaw=yaw, pitch=0, size=SIZE, span=span)
        canvas.paste(tile, (i * SIZE, 0), tile.getchannel("A"))
    output = io.BytesIO()
    canvas.save(output, format="WEBP", quality=87, method=4)
    return output.getvalue()


def check_strip(data):
    with Image.open(io.BytesIO(data)) as strip:
        if strip.format != "WEBP" or strip.size != (SIZE * len(ANGLES), SIZE) or strip.mode != "RGB":
            raise ValueError("Unexpected elevation format")
        for i in range(len(ANGLES)):
            tile = strip.crop((SIZE * i, 0, SIZE * (i + 1), SIZE))
            if np.ptp(np.asarray(tile), axis=(0, 1)).max() < 12:
                raise ValueError("Blank elevation")


def write(folder, rows, file, library):
    import pyarrow as pa
    import pyarrow.parquet as pq

    render = renderer(Path(library).resolve())
    project = projections.projector(library)
    specs = schema()
    hashes = {}
    file.parent.mkdir(parents=True, exist_ok=True)
    if file.exists():
        raise ValueError("Elevation file already exists")
    with pq.ParquetWriter(file, specs, compression="zstd", compression_level=3,
                          use_dictionary=False, write_statistics=False) as writer:
        for start in range(0, len(rows), 64):
            batch = []
            for row in rows[start:start + 64]:
                blob = (folder / row["model_path"]).read_bytes()
                if digest(blob) != row["model_sha256"]:
                    raise ValueError("Changed model for " + row["id"])
                _, vertices, normals, faces, _ = unpack(blob)
                image = render_strip(render, vertices, normals, faces)
                mask = projections.encode(project(vertices, faces, row))
                key = row["id"]
                hashes[key] = digest(image), digest(mask)
                batch.append({**{k: row[k] for k in FIELDS},
                              "views_sha256": hashes[key][0], "silhouettes_sha256": hashes[key][1],
                              "views": {"path": key + ".webp", "bytes": image},
                              "silhouettes": {"path": key + ".png", "bytes": mask}})
            writer.write_table(pa.Table.from_pylist(batch, schema=specs))
    return hashes


def check(file, rows, hashes):
    """Read back each view, including its decoded pixels and join to the GLB."""
    import pyarrow.parquet as pq

    with pq.ParquetFile(file) as table:
        actual = table.schema_arrow
        expected = schema()
        if (not actual.equals(expected) or actual.metadata != expected.metadata
                or table.metadata.num_rows != len(rows) or len(hashes) != len(rows)):
            raise ValueError("Unexpected elevation schema or record count")
        records = (r for batch in table.iter_batches(batch_size=64, use_threads=False) for r in batch.to_pylist())
        for row, item in zip(rows, records, strict=True):
            key = row["id"]
            image = item.pop("views")
            sha = item.pop("views_sha256")
            mask = item.pop("silhouettes")
            mask_sha = item.pop("silhouettes_sha256")
            if (item != {k: row[k] for k in FIELDS} or image["path"] != key + ".webp"
                    or mask["path"] != key + ".png" or (sha, mask_sha) != hashes[key]
                    or sha != digest(image["bytes"]) or mask_sha != digest(mask["bytes"])):
                raise ValueError("Mismatched elevation for " + key)
            check_strip(image["bytes"])
            projections.check(mask["bytes"], row)
