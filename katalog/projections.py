"""Scale-aware binary silhouettes from full resolution GLBs.

Each square shows an orthographic projection around the bounding-box centre.
The corresponding coordinate pairs increase to the right and down on screen.
"""

import ctypes as ct
import io
import math
from pathlib import Path

from .common import digest

SIZE = 320
SPAN = SIZE - 4
AXES = {"front": (0, 1, 1, -1), "side": (2, 1, -1, -1), "top": (0, 2, 1, 1)}
FIELDS = ("projection_pixel_mm", *(f"{name}_projection_cm2" for name in AXES))


def pitch(row):
    return round(max(row[k + "_cm"] for k in ("width", "height", "depth")) * 10 / SPAN, 9)


def validate(row):
    """Areas are integer counts of occupied samples at the published scale."""
    mm = pitch(row)
    if mm <= 0 or mm != row["projection_pixel_mm"]:
        raise ValueError("Invalid projection scale")
    lengths = [row[k + "_cm"] * 10 / mm for k in ("width", "height", "depth")]
    for name, (u, v, _, _) in AXES.items():
        area = row[name + "_projection_cm2"]
        count = round(area * 100 / mm ** 2)
        if (not 0 < count <= (lengths[u] + 1) * (lengths[v] + 1)
                or round(count * mm ** 2 / 100, 5) != area):
            raise ValueError("Invalid projected area for " + name)


def measure(mask, mm):
    import numpy as np

    if (mask.shape != (SIZE, len(AXES) * SIZE) or np.any((mask != 0) & (mask != 255))
            or not math.isfinite(mm) or mm <= 0):
        raise ValueError("Invalid binary projections")
    result = {"projection_pixel_mm": mm}
    for name, tile in zip(AXES, np.hsplit(mask, len(AXES)), strict=True):
        if not tile.any() or tile[[0, -1], :].any() or tile[:, [0, -1]].any():
            raise ValueError("Empty or clipped projection for " + name)
        result[name + "_projection_cm2"] = round(int(np.count_nonzero(tile)) * mm ** 2 / 100, 5)
    return result


def projector(library):
    import numpy as np

    draw = ct.CDLL(str(Path(library).resolve())).silhouette
    draw.argtypes = [ct.c_int, ct.c_int, ct.c_void_p, ct.c_void_p, ct.c_void_p]
    draw.restype = None

    def project(vertices, faces, row):
        v = np.asarray(vertices, dtype=np.float64)
        if (v.ndim != 2 or v.shape[1] != 3 or not len(v) or not np.isfinite(v).all()
                or faces.ndim != 2 or faces.shape[1] != 3 or not len(faces)
                or not np.issubdtype(faces.dtype, np.integer) or faces.min() < 0 or faces.max() >= len(v)):
            raise ValueError("Invalid projection geometry")
        dimensions = [row[k + "_cm"] for k in ("width", "height", "depth")]
        if not np.allclose(np.ptp(v, axis=0) * 100, dimensions, rtol=0, atol=.001):
            raise ValueError("Model dimensions disagree with projection scale")
        triangles = np.ascontiguousarray(faces, dtype=np.int32)
        mm = pitch(row)
        points = (v - (v.max(0) + v.min(0)) / 2) * (1000 / mm)
        images = []
        for u, w, sx, sy in AXES.values():
            xy = np.ascontiguousarray(points[:, [u, w]] * [sx, sy] + SIZE / 2)
            tile = np.zeros((SIZE, SIZE), dtype=np.uint8)
            draw(SIZE, len(triangles), xy.ctypes.data, triangles.ctypes.data, tile.ctypes.data)
            images.append(tile)
        return np.hstack(images)

    return project


def attach(rows, cache):
    """Recompute the quantities for selection. The views export checks them again."""
    from .inspect_glb import unpack

    project = projector(cache / "raster.so")
    for row in rows:
        blob = (cache / "models" / (row["id"] + ".glb")).read_bytes()
        if digest(blob) != row["model_sha256"]:
            raise ValueError("Changed model for " + row["id"])
        _, v, _, f, _ = unpack(blob)
        row.update(measure(project(v, f, row), pitch(row)))


def encode(mask):
    from PIL import Image

    output = io.BytesIO()
    Image.fromarray(mask).convert("1", dither=Image.Dither.NONE).save(output, format="PNG")
    return output.getvalue()


def check(data, row):
    import numpy as np
    from PIL import Image

    with Image.open(io.BytesIO(data)) as im:
        if im.format != "PNG" or im.mode != "1" or im.size != (len(AXES) * SIZE, SIZE):
            raise ValueError("Unexpected silhouette format")
        actual = measure(np.asarray(im.convert("L")), pitch(row))
    if actual != {key: row[key] for key in FIELDS}:
        raise ValueError("Silhouettes disagree with published areas for " + row["id"])


def path(row):
    return f"silhouettes/{row['museum']}/{row['id']}.png"


def export(table, rows, web, variants):
    """Share the same checked pixels between Parquet, the gallery and PNG downloads."""
    import pyarrow.parquet as pq

    columns = ["id", "model_sha256", "silhouettes", "silhouettes_sha256", *FIELDS]
    with pq.ParquetFile(table) as source:
        batches = source.iter_batches(columns=columns, batch_size=64, use_threads=False)
        entries = (r for batch in batches for r in batch.to_pylist())
        for row, entry in zip(rows, entries, strict=True):
            key = row["id"]
            image = entry.pop("silhouettes")
            sha = entry.pop("silhouettes_sha256")
            if (image["path"] != key + ".png" or entry != {k: row[k] for k in ("id", "model_sha256", *FIELDS)}
                    or digest(image["bytes"]) != sha):
                raise ValueError("Mismatched silhouette for " + key)
            check(image["bytes"], row)
            target = web / path(row)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(image["bytes"])
            variants[key]["silhouettes_sha256"] = sha


def files(web, rows, info):
    """Yield a compact public archive of measured masks, attribution and links."""
    import csv

    description = """# STOLAR · Silhouettes

Each one-bit PNG contains three 320 × 320 px squares. From left to right they
show the model from +Z, +X and +Y (usually front, side and top). White pixels
belong to the silhouette. The axes pointing right and down in each square
are (+X, −Y), (−Z, −Y) and (+X, +Z). All squares are centred on the model's
bounding box. The three views of a single object share one physical scale.
Read it from projection_pixel_mm in silhouettes.csv before comparing chairs.

The longest dimension spans 316 samples. Projected area in cm² equals the
number of white pixels times (projection_pixel_mm / 10)², rounded to five
decimal places. Pixel sampling limits the precision. Overlap counts once.
The top view includes every surface visible from above, including arms and backs.

These projections describe approximate AI reconstructions fitted to catalogue
dimensions. Keep the original credits and source links with any reuse.
Join to the STOLAR catalogue by id. Verify the full model with model_sha256
and the PNG with silhouettes_sha256. See TERMS.md for rights and limitations.
"""
    yield "README.md", description.encode("utf-8")
    yield "TERMS.md", web / "TERMS.md"
    columns = ("id", "museum", "institution", "accession", "title", "height_cm", "width_cm", "depth_cm",
               *FIELDS, "model_sha256", "museum_url", "image_credit", "image_rights")
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow([*columns, "file", "silhouettes_sha256"])
    for row in rows:
        name = path(row)
        data = (web / name).read_bytes()
        sha = info["models"][row["id"]]["silhouettes_sha256"]
        if sha != digest(data):
            raise ValueError("Changed silhouette for " + row["id"])
        writer.writerow([*(row[k] for k in columns), name, sha])
        yield name, data
    yield "silhouettes.csv", stream.getvalue().encode("utf-8-sig")
