"""Estimate a small palette from the visible foreground of a reference photo.

Values describe the particular reproduction, including its lighting and colour
cast. They do not identify pigments, materials or the original finish. The
catalogue can read and validate the snapshot without image or ML libraries.
"""

import argparse
from functools import lru_cache
import json
import math
from pathlib import Path
import re

from .common import FACTS, by_id, digest, hashfile, read_rows, write_rows
from .inputs import read_json
from .schema import COLOUR_FAMILIES as FAMILIES, MAX_COLOURS

VERSION = "foreground-oklab-1"
SNAPSHOT = "photo_palettes.jsonl.gz"

# Linear sRGB to LMS and cube-root LMS to OKLab (Björn Ottosson).
TO_LMS = ((.4122214708, .5363325363, .0514459929),
          (.2119034982, .6806995451, .1073969566),
          (.0883024619, .2817188376, .6299787005))
TO_LAB = ((.2104542553, .7936177850, -.0040720468),
          (1.9779984951, -2.4285922050, .4505937099),
          (.0259040371, .7827717662, -.8086757660))


def linear(channel):
    return channel / 12.92 if channel <= .04045 else ((channel + .055) / 1.055) ** 2.4


def lab(rgb):
    def product(matrix, x):
        return [sum(a * b for a, b in zip(row, x)) for row in matrix]
    lms = product(TO_LMS, [linear(x / 255) for x in rgb])
    return product(TO_LAB, [math.cbrt(x) for x in lms])


def family(code):
    """Broad browse labels, defined on the rounded swatch shown to the reader."""
    if not re.fullmatch("#[0-9A-F]{6}", code):
        raise ValueError("Expected a six-digit sRGB swatch")
    light, a, b = lab(bytes.fromhex(code[1:]))
    hue = math.degrees(math.atan2(b, a)) % 360
    chroma = math.hypot(a, b)
    if light < .27 and chroma < .035:
        return "black"
    if light >= .88 and chroma < .033:
        return "white"
    if chroma < .022 or (84 <= hue < 123 and chroma < .036 and light < .64):
        return "grey"
    if 40 <= hue < 115 and light >= .645 and chroma < min(.105, (light - .545) * .48):
        return "beige"
    if 18 <= hue < 100 and light < .75 and chroma < (.095 if hue < 37 else .135):
        return "brown"
    if 100 <= hue < 111 and chroma < .06:
        return "grey"
    if hue >= 342 or hue < 36:
        return "pink" if (hue < 20 and light > .69) or (hue >= 342 and light > .55) else "red"
    if hue >= 325 and light > .60:
        return "pink"
    if hue < 74:
        return "orange"
    if hue < 111:
        return "yellow"
    if hue < 169:
        return "green"
    if hue < 212:
        return "teal"
    if hue < 283:
        return "blue"
    return "purple"


def divide(counts):
    """Allocate hundredths of a percent with the largest remainder method."""
    total = sum(counts)
    if not counts or min(counts) <= 0:
        raise ValueError("Empty colour group")
    shares, fractions = zip(*(divmod(n * 10000, total) for n in counts))
    rounded = list(shares)
    for i in sorted(range(len(shares)), key=lambda i: -fractions[i])[:10000 - sum(shares)]:
        rounded[i] += 1
    return [n / 100 for n in rounded]


def histogram(rgb):
    """Group pixels by their top five bits per channel, retaining true RGB sums."""
    import numpy as np

    code = (rgb[:, 0].astype(np.uint16) >> 3) << 10
    code |= (rgb[:, 1].astype(np.uint16) >> 3) << 5
    code |= rgb[:, 2] >> 3
    counts = np.bincount(code)
    used = counts > 0
    sums = np.stack([np.bincount(code, weights=channel)[used] for channel in rgb.T], axis=1)
    counts = counts[used]
    means = sums / counts[:, None] / 255
    rgb = np.where(means <= .04045, means / 12.92, ((means + .055) / 1.055) ** 2.4)
    lms = np.einsum("ij,kj->ik", rgb, TO_LMS)
    return np.einsum("ij,kj->ik", np.cbrt(lms), TO_LAB), sums, counts


def cluster(points, counts):
    """Deterministic, count-weighted quantisation in OKLab."""
    import numpy as np

    def squared(x, y):
        return np.sum((x - y) ** 2, axis=-1)

    # Seed from a frequent colour. Give distant accents a chance without
    # selecting a single high-contrast pixel over a region of the same hue.
    centres = [points[counts.argmax()]]
    distance = squared(points, centres[0])
    while len(centres) < MAX_COLOURS and distance.max() > .06 ** 2:
        picked = (distance * np.sqrt(counts)).argmax()
        centres.append(points[picked])
        distance = np.minimum(distance, squared(points, points[picked]))

    centres = np.stack(centres)
    while True:
        labels = None
        for _ in range(24):
            new = squared(points[:, None, :], centres).argmin(axis=1)
            if np.array_equal(labels, new):
                break
            labels = new
            masses = np.bincount(labels, weights=counts, minlength=len(centres))
            sums = np.stack([np.bincount(labels, weights=x * counts, minlength=len(centres))
                             for x in points.T], axis=1)
            centres = sums[masses > 0] / masses[masses > 0, None]
            if len(centres) != len(masses):
                labels = np.cumsum(masses > 0)[labels] - 1
                masses = masses[masses > 0]
        if len(centres) == 1:
            return labels
        distances = squared(centres[:, None, :], centres)
        np.fill_diagonal(distances, np.inf)
        # Merge small fringes, then merge near-identical shades. Reassign
        # the histogram after each merge, preserving every sampled pixel.
        i = masses.argmin()
        if masses[i] >= counts.sum() * .04:
            i = distances.min(axis=1).argmin()
            if distances[i].min() >= .068 ** 2:
                return labels
        j = distances[i].argmin()
        centres[j] = (centres[i] * masses[i] + centres[j] * masses[j]) / (masses[i] + masses[j])
        centres = np.delete(centres, i, axis=0)


def palette(rgb):
    """Return up to four sRGB means, largest region first."""
    import numpy as np

    if rgb.dtype != np.uint8 or rgb.ndim != 2 or rgb.shape[1] != 3 or not len(rgb):
        raise ValueError("Expected RGB pixels")
    points, sums, counts = histogram(rgb)
    labels = cluster(points, counts)
    groups = {}
    for i in np.unique(labels):
        selected = labels == i
        size = int(counts[selected].sum())
        values = np.rint(sums[selected].sum(axis=0) / size).astype(np.uint8)
        code = "#" + values.tobytes().hex().upper()
        groups[code] = groups.get(code, 0) + size
    order = sorted(groups, key=lambda c: (-groups[c], c))
    shares = divide([groups[c] for c in order])
    return [dict(hex=c, family=family(c), share_pct=s) for c, s in zip(order, shares)]


def sample(bgr, alpha):
    """Ignore uncertain background edges, then erode a one-pixel boundary."""
    import cv2
    import numpy as np

    if (alpha.ndim != 2 or bgr.shape != alpha.shape + (3,)
            or bgr.dtype != np.uint8 or alpha.dtype != np.uint8):
        raise ValueError("Expected matching 8-bit image and foreground mask")
    keep = cv2.erode(np.uint8(alpha >= 230), np.ones((3, 3), np.uint8))
    pixels = bgr[keep != 0, ::-1]
    if len(pixels) < 100:
        raise ValueError("Too few reliable foreground pixels")
    return palette(pixels), len(pixels)


def validate(palette):
    if not isinstance(palette, list) or not 1 <= len(palette) <= MAX_COLOURS:
        raise ValueError("Missing or oversized palette")
    seen, shares = set(), []
    for swatch in palette:
        if not isinstance(swatch, dict) or swatch.keys() != {"hex", "family", "share_pct"}:
            raise ValueError("Invalid colour record")
        code, part = swatch["hex"], swatch["share_pct"]
        if not isinstance(code, str) or code in seen or family(code) != swatch["family"]:
            raise ValueError("Invalid or repeated colour")
        if type(part) not in (int, float) or not 0 < part <= 100 or part != round(part, 2):
            raise ValueError("Invalid percentage")
        seen.add(code)
        shares.append(round(part * 100))
    if sum(shares) != 10000 or shares != sorted(shares, reverse=True):
        raise ValueError("Unordered or incomplete colour shares")


def settings(key, sha, edits, crops):
    """Bind palette evidence to the exact photo and its reviewed foreground."""
    options = dict(edits.get(key, {}))
    if key in crops:
        crop = crops[key]
        if crop["image_sha256"] != sha or options:
            raise ValueError("Obsolete or conflicting photo crop on " + key)
        options["isolate"] = {k: crop[k] for k in ("size", "box")}
    return options


def signature(sha, options):
    configuration = json.dumps([VERSION, sha, options], allow_nan=False, sort_keys=True)
    return digest(configuration.encode())


@lru_cache(maxsize=1)
def index(directory=FACTS):
    entries = by_id(read_rows(directory / SNAPSHOT))
    edits = read_json(directory / "foreground_review.json")
    crops = read_json(directory / "palette_review.json")
    for key, data in entries.items():
        sha = data["image_sha256"]
        if (data["signature"] != signature(sha, settings(key, sha, edits, crops))
                or not all(re.fullmatch(r"[0-9a-f]{64}", data[k]) for k in ("image_sha256", "mask_sha256"))
                or type(data["pixels"]) is not int or data["pixels"] < 100):
            raise ValueError("Stale palette evidence on " + key)
        validate(data["photo_palette"])
    return entries


def for_chair(row, lookup=None):
    data = (index() if lookup is None else lookup).get(row["id"])
    if not data or data["image_sha256"] != row["image_sha256"]:
        raise ValueError("Missing palette for the reference photo of " + row["id"])
    return data["photo_palette"]


class Sampler:
    """Recompute from original media or use the masks in a verified work tree."""

    def __init__(self, cache, *, reuse=False):
        self.cache = cache
        self.reuse = reuse
        self.session = None
        self.edits = read_json(FACTS / "foreground_review.json")
        self.crops = read_json(FACTS / "palette_review.json")

    def process(self, row, *, available=False):
        import cv2
        from . import foreground

        key, sha = row["id"], row["image_sha256"]
        options = settings(key, sha, self.edits, self.crops)
        token = signature(sha, options)
        mask_path = self.cache / "colour-masks" / (token + ".png")
        prepared = self.cache / "masks" / (key + ".png")
        if self.reuse and key not in self.crops and prepared.is_file():
            mask_path = prepared
        if available and not mask_path.is_file():
            return None
        source = self.cache / "media" / (key + ".jpg")
        if hashfile(source) != sha:
            raise ValueError("Reference checksum mismatch for " + key)
        image = cv2.imread(str(source))
        if image is None:
            raise ValueError("Cannot decode " + key)
        if "isolate" in options:
            image = foreground.isolate(image, **options.pop("isolate"))
        if self.reuse and mask_path.is_file():
            alpha = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
            if alpha is None:
                raise ValueError("Cannot decode mask for " + key)
        else:
            if self.session is None:
                path = self.cache / "weights" / "isnet-general-use.onnx"
                self.session = foreground.segmenter(path)
            _, alpha = foreground.prepare(image, foreground.mask(self.session, image), **options)
            mask_path.parent.mkdir(exist_ok=True)
            foreground.write_png(mask_path, alpha)
        colours, count = sample(image, alpha)
        validate(colours)
        return dict(id=key, image_sha256=sha, signature=token, mask_sha256=digest(alpha.tobytes()),
                    pixels=count, photo_palette=colours)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--input", type=Path, help="Candidate file (defaults to working.jsonl)")
    parser.add_argument("--ids", nargs="+")
    parser.add_argument("--reuse", action="store_true", help="Use foreground masks from this checked work tree")
    parser.add_argument("--available", action="store_true", help="Sample only the existing masks in a partial build")
    parser.add_argument("--verify", action="store_true", help="Compare the results with the published evidence")
    parser.add_argument("--output", type=Path, help="Defaults to photo_palettes.jsonl.gz in the cache")
    args = parser.parse_args()
    if args.available and (not args.reuse or args.verify):
        parser.error("--available requires --reuse and cannot verify completeness")
    import cv2
    cv2.setNumThreads(1)
    rows = by_id(read_rows(args.input or args.cache / "working.jsonl"))
    saved = index() if args.verify else None
    keys = args.ids or list(saved if saved is not None else rows)
    if not keys or len(set(keys)) != len(keys):
        parser.error("Specify distinct object IDs")
    engine = Sampler(args.cache, reuse=args.reuse)
    results = []
    for i, key in enumerate(sorted(keys), 1):
        result = engine.process(rows[key], available=args.available)
        if result is None:
            continue
        if saved is not None and result != saved.get(key):
            raise ValueError("Palette differs for " + key)
        results.append(result)
        if len(results) % 100 == 0:
            print(i, "checked", len(results), "sampled", flush=True)
    if not results:
        parser.error("No matching masks")
    if saved is None or args.output:
        write_rows(args.output or args.cache / SNAPSHOT, results)
    print(len(results), "palettes", "verified" if saved is not None else "written")


if __name__ == "__main__":
    main()
