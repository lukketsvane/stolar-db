"""Measure visible model surfaces without using any recorded seat dimensions.

See STOLAR/surfaces/PROTOCOL.md. The original 2.0.0 files and all museum
fields stay unchanged. Run this on the output of katalog.download.
"""
import argparse
import ctypes as ct
import json
from pathlib import Path

from .common import DATA, by_id, digest, hashfile, read_rows
from .schema import TAG

SIZE = 96
MISSING = 65535
PATCH = SIZE // 2
MIN_HITS = PATCH * PATCH // 2


def sampler(library):
    """Return a function that casts vertical rays on the model's XZ box."""
    import numpy as np

    draw = ct.CDLL(str(Path(library).resolve())).heightmap
    draw.argtypes = [ct.c_int, ct.c_int, ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_void_p]
    draw.restype = None

    def sample(vertices, faces):
        v = np.asarray(vertices, dtype=np.float64)
        if (v.ndim != 2 or v.shape[1] != 3 or not len(v) or not np.isfinite(v).all()
                or faces.ndim != 2 or faces.shape[1] != 3 or not len(faces)
                or not np.issubdtype(faces.dtype, np.integer) or faces.min() < 0 or faces.max() >= len(v)):
            raise ValueError("Invalid surface geometry")
        lo, span = v.min(0), np.ptp(v, axis=0)
        if np.any(span <= 0) or abs(lo[1]) > 1e-6 or span[1] * 1000 >= MISSING - 1:
            raise ValueError("Invalid surface bounds or floor")
        xz = np.ascontiguousarray((v[:, [0, 2]] - lo[[0, 2]]) * (SIZE / span[[0, 2]]))
        mm = np.ascontiguousarray(v[:, 1] * 1000)
        triangles = np.ascontiguousarray(faces, dtype=np.int32)
        top = np.full((SIZE, SIZE), -np.inf)
        draw(SIZE, len(triangles), xz.ctypes.data, triangles.ctypes.data, mm.ctypes.data, top.ctypes.data)
        hits = top != -np.inf
        if not hits.any() or np.any((top[hits] < -.01) | (top[hits] > mm.max() + .01)):
            raise ValueError("Invalid top surface")
        return np.where(hits, np.rint(top), MISSING).astype("<u2")

    return sample


def read_model(folder, row, sample):
    """Only take measurements from the exact released, Y-up model for this ID."""
    import numpy as np

    from .inspect_glb import unpack

    key = row["id"]
    blob = (folder / row["model_path"]).read_bytes()
    if digest(blob) != row["model_sha256"]:
        raise ValueError("Changed model for " + key)
    doc, vertices, _, faces, _ = unpack(blob)
    extra = doc["asset"]["extras"]
    if (extra["id"], extra["accession"], extra["units"], extra["up"]) != (key, row["accession"], "metres", "+Y"):
        raise ValueError("Wrong object or coordinate system for " + key)
    dimensions = np.array([row[k + "_cm"] for k in ("width", "height", "depth")]) / 100
    centre = dimensions * [.5, 0, .5]
    if (not np.allclose(vertices.min(0), -centre, atol=1e-6, rtol=0)
            or not np.allclose(vertices.max(0), dimensions - centre, atol=1e-6, rtol=0)):
        raise ValueError("Wrong model bounds for " + key)
    return sample(vertices, faces)


def patch(grid, size):
    """Return hit count and P10, median and P90 in cm, or three missing values."""
    import numpy as np

    start = (SIZE - size) // 2
    middle = grid[start:start + size, start:start + size]
    hits = middle[middle != MISSING]
    if hits.size * 2 < middle.size:
        return hits.size, None, None, None
    low, level, high = np.percentile(hits, (10, 50, 90), method="linear")
    return hits.size, *(round(float(v) / 10, 2) for v in (low, level, high))


def measure(grid):
    """A model-only indicator. No collection, furniture type or seat label as input."""
    if grid.shape != (SIZE, SIZE) or grid.dtype != "<u2":
        raise ValueError("Expected 96 × 96 unsigned 16-bit heights")
    hits, low, level, high = patch(grid, PATCH)
    status = "sparse" if level is None else "uneven" if round(high - low, 2) > 6 else "ok"
    return dict(central_hits=hits, surface_status=status, p10_cm=low, surface_cm=level, p90_cm=high,
                inner_cm=patch(grid, SIZE // 3)[2], outer_cm=patch(grid, 2 * SIZE // 3)[2])


def source_rows(folder):
    """Pin the input to the local release manifest, including its SQLite export."""
    index = json.loads((DATA / "stolar-archives.json").read_bytes())
    path = folder / "catalogue.jsonl"
    if (index["tag"] != TAG or index["pilot"] or hashfile(path) != index["catalogue_sha256"]
            or hashfile(folder / "stolar.sqlite") != index["files"]["stolar.sqlite"]["sha256"]):
        raise ValueError("Expected the unmodified STOLAR release")
    rows = list(by_id(read_rows(path)).values())
    if len(rows) != index["entries"]:
        raise ValueError("Incomplete release")
    return rows


def main():
    from .surface_data import export

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path, help="Verified full release from katalog.download")
    parser.add_argument("output", type=Path, help="New directory outside the release tree")
    parser.add_argument("--raster", type=Path, required=True, help="Compiled katalog/raster.cpp library")
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(args.release.resolve()):
        parser.error("Keep the supplement outside the original release")
    rows = source_rows(args.release)
    sample = sampler(args.raster)
    export(args.release, args.output, rows, (read_model(args.release, r, sample) for r in rows))


if __name__ == "__main__":
    main()
