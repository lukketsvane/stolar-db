"""Check the final mesh data, previews and file hashes independently of the exporter."""

import argparse
import io
import json
from collections import Counter
from pathlib import Path

from PIL import Image

from .common import by_id, digest, dumps, hashfile, read_rows, safe_id
from .inspect_glb import inspect, require
from .schema import MORPHOLOGY


def preview_check(content):
    with Image.open(io.BytesIO(content)) as img:
        require(img.format == "WEBP" and img.mode == "RGBA" and img.size == (384, 384), "Bad thumbnail")
        alpha = img.getchannel("A")
        bounds = alpha.getbbox()
        require(bounds is not None and min(bounds[:2]) > 0 and max(bounds[2:]) < 384, "Blank or clipped thumbnail")
        coverage = sum(alpha.histogram()[128:]) / (384 * 384)
        require(.005 < coverage < .85, "Abnormal thumbnail coverage")
        return round(coverage, 6)


def verify(row, metrics, data, image):
    key = row["id"]
    require(metrics["id"] == key and metrics["preview_sha256"] == digest(image), "Wrong thumbnail hash")
    stats = inspect(data, row)
    require(stats["zero_area_triangles"] == 0, "Zero-area triangle")
    for field in MORPHOLOGY:
        if field in row:
            require(stats[field] == row[field], f"Model and catalogue differ in {field}")
    require(stats["triangles"] >= 1000, "Too few triangles")
    for field in ("sha256", "bytes", "method", "vertices", "triangles", "vertex_colors",
                  "open_edges", "nonmanifold_edges"):
        require(metrics[field] == stats[field], f"Inconsistent {field}")
    for field in ("surface_area_m2", "solid_fraction"):
        require(abs(metrics[field] - stats[field]) < .00002, f"Inconsistent {field}")
    return dict(id=key, signature=metrics["signature"], preview_bytes=len(image),
                preview_sha256=digest(image), preview_coverage=preview_check(image), **stats)


def check_one(row, cache, *, force=False):
    key = safe_id(row["id"])
    metadata = cache / "quality" / (key + ".json")
    if not metadata.exists():
        return "pending"
    metric = json.loads(metadata.read_bytes())
    glb, img = cache / "models" / (key + ".glb"), cache / "preview" / (key + ".webp")
    dest = cache / "checks" / (key + ".json")
    if not force and dest.exists():
        old = json.loads(dest.read_bytes())
        if ({"components", "largest_component_fraction", *MORPHOLOGY} <= old.keys()
                and all(row.get(k, old[k]) == old[k] for k in MORPHOLOGY)
                and metric["signature"] == old["signature"] and hashfile(glb) == old["sha256"] == metric["sha256"]
                and hashfile(img) == old["preview_sha256"] == metric["preview_sha256"]):
            return "checked"
    result = verify(row, metric, glb.read_bytes(), img.read_bytes())
    tmp = dest.with_suffix(".partial")
    tmp.write_text(dumps(result) + "\n", encoding="utf-8")
    tmp.replace(dest)
    return "verified"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--allow-pending", action="store_true", help="Check only currently prepared files")
    args = parser.parse_args()
    (args.cache / "checks").mkdir(exist_ok=True, parents=True)
    rows = by_id(read_rows(args.input or args.cache / "working.jsonl"))
    stats = Counter()
    for i, row in enumerate(rows.values(), 1):
        try:
            stats[check_one(row, args.cache, force=args.force)] += 1
        except Exception as error:
            print(row["id"], str(error), flush=True)
            stats["failed"] += 1
        if i % 250 == 0:
            print(i, dict(stats), flush=True)
        if args.limit and i >= args.limit:
            break
    print(dict(stats), flush=True)
    if stats["failed"] or (not args.allow_pending and stats["pending"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
