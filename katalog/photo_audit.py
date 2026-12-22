"""Compare source images independently of their URLs and encoded-file checksums.

Only identical decoded pixels are definitive duplicates. The perceptual hash
shortlists alternate crops and similar poses for review, including sets of
separately accessioned chairs.
"""

import argparse
import io
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from scipy.fft import dctn

from .common import by_id, digest, read_rows, safe_id, write_rows


def signature(data):
    with Image.open(io.BytesIO(data)) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        h = digest(struct.pack("<II", *im.size) + im.tobytes())
        thumb = im.resize((64, 64), Image.Resampling.LANCZOS)
        gray = np.asarray(thumb.convert("L"), dtype=float)
        coeffs = dctn(gray, norm="ortho")[:8, :8].ravel()
        phash = np.packbits(coeffs > np.median(coeffs[1:])).tobytes().hex()
        return h, phash, im.size, np.asarray(thumb, dtype=np.uint8)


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
    hashes = np.asarray([int(r["phash"], 16) for r in signatures], dtype=np.uint64)
    pairs = []
    for i, num in enumerate(hashes):
        bits = np.bitwise_count(hashes[:i] ^ num)
        for j in np.flatnonzero(bits <= 5):
            a, b = signatures[j], signatures[i]
            difference = np.abs(thumbs[i].astype(np.int16) - thumbs[j])
            pairs.append(dict(left=a["id"], right=b["id"], identical=a["pixel_sha256"] == b["pixel_sha256"],
                              distance=int(bits[j]), mean_abs_error=round(float(difference.mean()), 4),
                              max_error=int(difference.max())))
    write_rows(cache / "photo_pairs.jsonl", sorted(pairs, key=lambda x: x["mean_abs_error"]))
    return len(signatures), len(pairs)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    args = p.parse_args()
    rows = by_id(read_rows(args.cache / "working.jsonl"))
    count, pairs = audit(args.cache, rows.values())
    print(f"Verified {count} source photos. {pairs} pairs to compare.")


if __name__ == "__main__":
    main()
