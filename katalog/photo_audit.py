"""Compare source images independently of their URLs and encoded-file checksums.

Only identical decoded pixels are definitive duplicates. The perceptual hash
shortlists alternate crops and similar poses for review, including sets of
separately accessioned chairs.
"""

import argparse
import io
import re
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from scipy.fft import dctn

from .common import FACTS, by_id, digest, read_rows, safe_id, write_rows


def signature(data):
    with Image.open(io.BytesIO(data)) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        h = digest(struct.pack("<II", *im.size) + im.tobytes())
        thumb = im.resize((64, 64), Image.Resampling.LANCZOS)
        gray = np.asarray(thumb.convert("L"), dtype=float)
        coeffs = dctn(gray, norm="ortho")[:8, :8].ravel()
        phash = np.packbits(coeffs > np.median(coeffs[1:])).tobytes().hex()
        return h, phash, im.size, np.asarray(thumb, dtype=np.uint8)


def neighbours(signatures):
    hashes = np.asarray([int(r["phash"], 16) for r in signatures], dtype=np.uint64)
    for i, num in enumerate(hashes):
        bits = np.bitwise_count(hashes[:i] ^ num)
        for j in np.flatnonzero(bits <= 5):
            yield j, i, int(bits[j])


def validate(rows, photos, pairs):
    """Check all candidate IDs and recompute the entire comparison list."""
    if list(rows) != list(photos):
        raise ValueError("The photo audit does not cover the catalogue in source order")
    for key, s in photos.items():
        if (s["image_sha256"] != rows[key]["image_sha256"]
                or not re.fullmatch("[a-f0-9]{64}", s["pixel_sha256"])
                or not re.fullmatch("[a-f0-9]{16}", s["phash"])
                or not all(type(s[a]) is int and s[a] > 0 for a in ("image_width_px", "image_height_px"))):
            raise ValueError("Invalid or stale photo signature for " + key)
    signatures = list(photos.values())
    expected = {(signatures[j]["id"], signatures[i]["id"]): d for j, i, d in neighbours(signatures)}
    for p in pairs:
        a, b = p["left"], p["right"]
        if (expected.pop((a, b), -1) != p["distance"] or not 0 <= p["distance"] <= 5
                or not 0 <= p["mean_abs_error"] <= p["max_error"] <= 255
                or p["identical"] is not (photos[a]["pixel_sha256"] == photos[b]["pixel_sha256"])
                or (p["identical"] and p["max_error"] != 0)):
            raise ValueError(f"Invalid photo comparison for {a} and {b}")
    if expected:
        raise ValueError(f"Missing photo comparisons: {len(expected)}")


def transfer(rows, cache, *, restore, directory=FACTS):
    """Copy verified numerical evidence only. No museum image bytes are needed."""
    source, target = (directory, cache) if restore else (cache, directory)
    before, after = (".gz", "") if restore else ("", ".gz")
    signatures = by_id(read_rows(source / ("photos.jsonl" + before)))
    pairs = list(read_rows(source / ("photo_pairs.jsonl" + before)))
    validate(rows, signatures, pairs)
    write_rows(target / ("photos.jsonl" + after), signatures.values())
    write_rows(target / ("photo_pairs.jsonl" + after), pairs)
    return len(signatures), len(pairs)


def audit(cache, rows):
    signatures, thumbs = [], []
    for row in rows:
        key = safe_id(row["id"])
        image = (cache / "media" / (key + ".jpg")).read_bytes()
        if digest(image) != row["image_sha256"]:
            raise ValueError("Source image changed: " + key)
        pixels, phash, size, thumb = signature(image)
        signatures.append(dict(id=key, image_sha256=row["image_sha256"], pixel_sha256=pixels,
                               phash=phash, image_width_px=size[0], image_height_px=size[1]))
        thumbs.append(thumb)
    write_rows(cache / "photos.jsonl", signatures)
    pairs = []
    for j, i, distance in neighbours(signatures):
        a, b = signatures[j], signatures[i]
        difference = np.abs(thumbs[i].astype(np.int16) - thumbs[j])
        pairs.append(dict(left=a["id"], right=b["id"], identical=a["pixel_sha256"] == b["pixel_sha256"],
                          distance=distance, mean_abs_error=round(float(difference.mean()), 4),
                          max_error=int(difference.max())))
    write_rows(cache / "photo_pairs.jsonl", sorted(pairs, key=lambda x: x["mean_abs_error"]))
    return len(signatures), len(pairs)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    action = p.add_mutually_exclusive_group()
    action.add_argument("--restore", action="store_true", help="Reuse the published audit without source photos")
    action.add_argument("--freeze", action="store_true", help="Maintainers only. Save a completed audit")
    args = p.parse_args()
    rows = by_id(read_rows(args.cache / "working.jsonl"))
    if args.restore or args.freeze:
        count, pairs = transfer(rows, args.cache, restore=args.restore)
        print(f"Checked {count} signatures and {pairs} comparison records.")
    else:
        count, pairs = audit(args.cache, rows.values())
        print(f"Verified {count} source photos. {pairs} pairs to compare.")


if __name__ == "__main__":
    main()
