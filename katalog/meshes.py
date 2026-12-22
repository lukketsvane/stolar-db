"""Build individually verifiable meshes and previews into a resumable local cache."""

import argparse
import json
import time
from collections import Counter
from pathlib import Path

import zstandard

from .common import FACTS, by_id, digest, dumps, fingerprint, hashfile, read_rows, safe_id
from .geometry import process
from .preview import renderer, webp


def atomic(path, data):
    tmp = path.with_suffix(".partial")
    tmp.write_bytes(data)
    tmp.replace(path)


def build(item, cache, source, render, rotations, force=False, correction=None):
    key = safe_id(item["id"])
    original = item["museum"] in ("VA", "NM")
    rotation = rotations.get(key)
    signature = fingerprint(item, rotation, correction)
    raw = cache / ("legacy" if original else "rawmesh") / (key + (".zst" if original else ".glb"))
    glb = cache / "models" / (key + ".glb")
    image = cache / "preview" / (key + ".webp")
    record = cache / "quality" / (key + ".json")
    if not raw.exists():
        return "pending"
    if not force and record.exists() and glb.exists() and image.exists():
        old = json.loads(record.read_bytes())
        if (old["signature"] == signature and hashfile(glb) == old["sha256"]
                and hashfile(image) == old["preview_sha256"]
                and old["input_digest"] == hashfile(raw)):
            return "current"
    blob = raw.read_bytes()
    input_digest = digest(blob)
    if original:
        blob = zstandard.ZstdDecompressor().decompress(blob, max_output_size=128 << 20)
        if len(blob) != source[key]["bytes"] or digest(blob) != source[key]["sha256"]:
            raise ValueError("Original GLB does not match the pinned Git LFS object")
    method = "Hunyuan3D-2" if original else "TripoSR"
    data, metrics, arrays = process(blob, item, method, rotation=rotation, correction=correction)
    preview = webp(render(arrays))
    # A separate orthogonal view makes it easy to spot incomplete shapes.
    side = webp(render(arrays, yaw=103, pitch=6, size=200))
    metrics.update(id=key, signature=signature, input_digest=input_digest, preview_sha256=digest(preview),
                   source_mesh_url=source[key]["url"] if original else None)
    atomic(glb, data)
    atomic(image, preview)
    atomic(cache / "side" / (key + ".webp"), side)
    atomic(record, (dumps(metrics) + "\n").encode())
    return "created"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--input", type=Path, help="JSONL of eligible catalogue entries")
    p.add_argument("--raster", type=Path, required=True, help="Compiled raster.cpp shared library")
    p.add_argument("--rotations", type=Path, default=FACTS / "rotations.json")
    p.add_argument("--review", type=Path, default=FACTS / "geometry_review.json")
    p.add_argument("--force", action="store_true")
    p.add_argument("--limit", type=int)
    p.add_argument("--ids", nargs="*")
    p.add_argument("--museums", nargs="*")
    args = p.parse_args()
    cache = args.cache
    for name in ("models", "preview", "quality", "side"):
        (cache / name).mkdir(parents=True, exist_ok=True)
    source = json.loads((cache / "legacy-manifest.json").read_bytes())
    rows = by_id(read_rows(args.input or cache / "working.jsonl"))
    rotations = json.loads(args.rotations.read_bytes()) if args.rotations.exists() else {}
    corrections = json.loads(args.review.read_bytes())
    render = renderer(args.raster.resolve())
    summary = Counter()
    start = time.monotonic()
    failures = []
    for i, key in enumerate(args.ids or rows, 1):
        row = rows[key]
        if args.museums and row["museum"] not in args.museums:
            continue
        try:
            state = build(row, cache, source, render, rotations, force=args.force, correction=corrections.get(key))
            summary[state] += 1
        except Exception as exc:
            print(key, type(exc).__name__, str(exc), flush=True)
            failures.append(key)
        if i <= 3 or i % 50 == 0:
            print(i, dict(summary), "seconds", round(time.monotonic() - start, 1), flush=True)
        if args.limit and summary["created"] >= args.limit:
            break
    print(dict(summary), "failures", len(failures), flush=True)
    if failures:
        raise SystemExit(f"Failed models: {', '.join(failures)}")


if __name__ == "__main__":
    main()
