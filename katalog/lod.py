"""Build intermediate geometry for the optional small web models.

Every browser model carries the hash of its full-resolution counterpart.
Reduction may use a more conservative target on complex, thin structures.
The archival model is always preserved, regardless of the reduction outcome.
"""

import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np

from .common import by_id, digest, dumps, hashfile, read_rows, safe_id
from .geometry import collapse_degenerate, encode, normals, reduce_mesh, repair, trim_residue
from .inspect_glb import inspect, require, unpack
from .meshes import atomic


def srgb(color):
    if color is None:
        return None
    rgb = color[:, :3].astype(float) / 65535
    return np.where(rgb <= .0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - .055) * 255


def simplify(doc, v, f, color, target, full):
    """Preserve the calibrated extents and the coordinate system of the original."""
    xyz, faces, rgb, metrics = reduce_mesh(v.astype(float), f.astype(np.int32), srgb(color), target)
    require(metrics["discarded_area_fraction"] < .006, "Surface loss")
    xyz, faces, rgb = repair(xyz, faces, rgb)
    low, high = v.min(0).astype(float), v.max(0).astype(float)
    span = high - low
    drift = np.max(np.abs(np.array([xyz.min(0) - low, xyz.max(0) - high])) / span)
    require(drift < .008, "Extent loss")
    xyz = (xyz - xyz.min(0)) * (span / np.ptp(xyz, axis=0)) + low
    xyz, faces, rgb, _ = collapse_degenerate(xyz, faces, rgb)
    xyz, faces, rgb, _ = trim_residue(xyz, faces, rgb)
    n, faces, stat = normals(xyz, faces)
    for field, tolerance in [("surface_area_m2", .035), ("solid_fraction", .055)]:
        require(abs(stat[field] - full[field]) <= full[field] * tolerance, "Excessive change in " + field)
    attrs = dict(doc["asset"]["extras"], archival_sha256=full["sha256"], purpose="Web preview")
    return encode(xyz, faces, n, rgb, attrs)


def prepare(model, row, full, target=11000):
    require(full["sha256"] == digest(model), "Original file changed")
    doc, v, n, f, color = unpack(model)
    require(doc["asset"]["extras"]["id"] == row["id"], "Wrong parent asset")
    # The full-resolution fallback is re-encoded with the same provenance info.
    for k in dict.fromkeys([target, target * 2, target * 4, len(f)]):
        if k >= len(f):
            attrs = dict(doc["asset"]["extras"], archival_sha256=full["sha256"], purpose="Web preview")
            data = encode(v, f, n, srgb(color), attrs)
            result = inspect(data, row, measure_shape=False)
            require(result["zero_area_triangles"] == 0, "Degenerate parent")
            require(result["components"] == full["components"], "Parent connectivity mismatch")
            return data, result, "full"
        try:
            data = simplify(doc, v, f, color, k, full)
            result = inspect(data, row, measure_shape=False)
            require(result["zero_area_triangles"] == 0, "Degenerate preview")
            # A broken spindle or a hole in fine caning accounts for very
            # little area. Also check the number of connected surfaces.
            require(result["components"] == full["components"], "Preview connectivity changed")
            require(abs(result["largest_component_fraction"] - full["largest_component_fraction"]) <= .03,
                    "Preview surface proportions changed")
            return data, result, str(k)
        except (ValueError, RuntimeError):
            continue
    raise ValueError("No valid reduction")


def generate(cache, row, target, *, force=False):
    key = safe_id(row["id"])
    full = json.loads((cache / "checks" / (key + ".json")).read_bytes())
    require(full["id"] == key, "Wrong asset check")
    meta = cache / "lod-checks" / (key + ".json")
    path = cache / "lod" / (key + ".glb")
    if not force and meta.exists() and path.exists():
        earlier = json.loads(meta.read_bytes())
        if (earlier.get("components") == full["components"] and "largest_component_fraction" in earlier
                and abs(earlier["largest_component_fraction"] - full["largest_component_fraction"]) <= .03
                and earlier["archival_sha256"] == full["sha256"]
                and earlier["target"] == target
                and earlier["sha256"] == hashfile(path)):
            return "present"
    model = (cache / "models" / (key + ".glb")).read_bytes()
    data, stats, level = prepare(model, row, full, target)
    atomic(path, data)
    result = dict(id=key, archival_sha256=full["sha256"], target=target, level=level, **stats)
    atomic(meta, (dumps(result) + "\n").encode())
    return level


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--input", type=Path)
    p.add_argument("--ids", nargs="+")
    p.add_argument("--target", type=int, default=11000)
    p.add_argument("--force", action="store_true")
    args = p.parse_args()
    if args.target < 1000:
        p.error("Choose at least 1,000 triangles")
    cache = args.cache
    for label in ("lod", "lod-checks"):
        (cache / label).mkdir(exist_ok=True)
    rows = by_id(read_rows(args.input or cache / "selected.jsonl"))
    stats = Counter()
    for i, key in enumerate(args.ids or sorted(rows), 1):
        try:
            stats[generate(cache, rows[key], args.target, force=args.force)] += 1
        except Exception as exc:
            print(key, type(exc).__name__, str(exc), flush=True)
            stats["failed"] += 1
        if i % 100 == 0:
            print(i, dict(stats), flush=True)
    print(dict(stats))
    if stats["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
