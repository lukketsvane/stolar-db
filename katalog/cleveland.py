"""Check three reconstructions against the corresponding Cleveland Museum of Art models."""

import argparse
import ctypes as ct
import json
from pathlib import Path
import struct
import subprocess

import numpy as np
from PIL import Image

from . import projections, surfaces
from .common import DATA, digest, read_rows, safe_id
from .inspect_glb import unpack

# Existing front, side and plan conventions. All objects share a 128 cm square.
MM = 4
SIZE = projections.SIZE


def reference(blob, sha):
    if digest(blob) != sha:
        raise ValueError("Museum file has changed")
    raw = subprocess.run(["node", str(Path(__file__).with_suffix(".cjs"))], input=blob,
                         stdout=subprocess.PIPE, check=True).stdout
    n, m = struct.unpack_from("<II", raw)
    if len(raw) != 8 + 12 * (n + m) or not (n and m):
        raise ValueError("Invalid decoded geometry")
    vertices = np.frombuffer(raw, "<f4", 3*n, 8).reshape(n, 3).astype(float)
    faces = np.frombuffer(raw, "<i4", 3*m, 8 + 12*n).reshape(m, 3)
    if not np.isfinite(vertices).all() or faces.min() < 0 or faces.max() >= n:
        raise ValueError("Invalid reference triangles")
    return vertices, faces


def align(vertices):
    """Translate to a shared floor and footprint centre. Retain the original scale."""
    lo, hi = vertices.min(0), vertices.max(0)
    shift = (lo + hi) / 2
    shift[1] = lo[1]
    if np.any(hi - lo >= MM * SIZE / 1000):
        raise ValueError("Clipped reference")
    return vertices - shift


def views(library, vertices, faces):
    draw = ct.CDLL(str(Path(library).resolve())).silhouette
    draw.argtypes = [ct.c_int, ct.c_int, ct.c_void_p, ct.c_void_p, ct.c_void_p]
    draw.restype = None
    triangles = np.ascontiguousarray(faces, dtype=np.int32)
    tiles = {}
    for name, (u, v, sx, sy) in projections.AXES.items():
        xy = vertices[:, [u, v]] * [sx * 1000 / MM, sy * 1000 / MM] + [SIZE / 2, SIZE if v == 1 else SIZE / 2]
        xy = np.ascontiguousarray(xy, dtype=np.float64)
        tile = np.zeros((SIZE, SIZE), dtype=np.uint8)
        draw(SIZE, len(triangles), xy.ctypes.data, triangles.ctypes.data, tile.ctypes.data)
        if not tile.any():
            raise ValueError("Empty view")
        tiles[name] = tile != 0
    return tiles


def compare(library, row, model, museum):
    if digest(model) != row["model_sha256"]:
        raise ValueError("STOLAR file has changed")
    _, v, _, f, _ = unpack(model)
    ref, triangles = reference(museum, row["museum_model_sha256"])
    v, ref = align(v.astype(float)), align(ref)
    sample = surfaces.sampler(library)
    ours, theirs = views(library, v, f), views(library, ref, triangles)
    iou, tiles = {}, []
    for name in projections.AXES:
        a, b = ours[name], theirs[name]
        iou[name] = round(float((a & b).sum() / (a | b).sum()), 5)
        tiles.append(a.astype(np.uint8) + 2 * b.astype(np.uint8))
    palette = np.array([[250, 249, 246], [194, 75, 34], [45, 145, 157], [38, 48, 51]], dtype=np.uint8)
    result = {k: row[k] for k in ("id", "title", "accession", "museum_url", "model_sha256",
                                   "museum_model_url", "museum_model_sha256")}
    result.update(stolar_cm=np.round(np.ptp(v, axis=0) * 100, 2).tolist(),
                  museum_cm=np.round(np.ptp(ref, axis=0) * 100, 2).tolist(),
                  stolar_surface=surfaces.measure(sample(v, f)),
                  museum_surface=surfaces.measure(sample(ref, triangles)), iou=iou)
    return result, Image.fromarray(palette[np.hstack(tiles)])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("release", type=Path)
    p.add_argument("cache", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--raster", type=Path, required=True)
    args = p.parse_args()
    rows = [r for r in read_rows(DATA / "catalogue.jsonl") if r["museum"] == "CMA" and r["museum_model_url"]]
    if len(rows) != 3:
        raise ValueError("Revisit the reference set for this release")
    args.output.mkdir(parents=True, exist_ok=False)
    results = []
    for row in rows:
        key = safe_id(row["id"])
        item, image = compare(args.raster, row, (args.release / row["model_path"]).read_bytes(),
                              (args.cache / "museum-glb" / (key + ".glb")).read_bytes())
        image.save(args.output / (key + ".png"))
        results.append(item)
    (args.output / "cleveland.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8")


if __name__ == "__main__":
    main()
