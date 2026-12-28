"""Reproduce 512 px TripoSR inputs from the checked museum photographs."""

import argparse
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

from .common import FACTS, by_id, hashfile, read_rows
from .fetch import WEIGHTS
from .inputs import read_json
from .provenance import archived_mesh, reviews, validate_review


def segmenter(path, threads=1):
    cv2.setNumThreads(1)
    if hashfile(path) != WEIGHTS["isnet-general-use.onnx"][1]:
        raise ValueError("Unexpected segmentation weights")
    so = ort.SessionOptions()
    so.intra_op_num_threads = threads
    so.inter_op_num_threads = 1
    so.add_session_config_entry("session.intra_op.allow_spinning", "0")
    return ort.InferenceSession(str(path), sess_options=so, providers=["CPUExecutionProvider"])


def mask(session, image):
    resized = cv2.resize(image, (1024, 1024), interpolation=cv2.INTER_LINEAR)
    rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
    sample = rgb.astype("float32") / np.float32(255.) - .5
    tensor = np.ascontiguousarray(sample.transpose(2, 0, 1)[None])
    output = session.run(["output_image"], {"input_image": tensor})[0][0, 0]
    return np.uint8(np.clip(255. * (output - output.min()) / (np.ptp(output) + 1e-8), 0, 255))


def paint(alpha, polygons, value):
    h, w = alpha.shape
    for polygon in polygons:
        points = np.asarray(polygon)
        if (points.ndim != 2 or points.shape[1] != 2 or len(points) < 3
                or points.dtype.kind not in "iu" or np.any(points < 0) or np.any(points >= [w, h])):
            raise ValueError("Invalid mask polygon")
        cv2.fillPoly(alpha, [points.astype(np.int32)], value)


def adjust_mask(alpha, polygons, value):
    """Select visible original pixels in a reviewed, source-specific region."""
    original = alpha.sum()
    paint(alpha, polygons, value)
    if abs(float(alpha.sum()) - float(original)) > .1 * original:
        raise ValueError("Mask adjustment changes too much foreground")


def traced_region(alpha, region):
    """Rasterise a reviewed region in the coordinate system of the exact museum photo."""
    h, w = alpha.shape
    if set(region) != {"size", "polygons", "pixels"} or region["size"] != [w, h]:
        raise ValueError("Tracing does not match the source image size")
    traced = np.zeros_like(alpha)
    paint(traced, region["polygons"], 255)
    area = cv2.countNonZero(traced)
    if not area or area != region["pixels"] or area > alpha.size // 3:
        raise ValueError("Unverified tracing area")
    return traced


def prepare(image, alpha, *, ratio=.85, fill=(), mirror=False, exclude=(), include=(), fill_threshold=60,
            panel=None, shadow=None, silhouette=None):
    if not 0.5 <= ratio <= .98:
        raise ValueError("Unexpected foreground ratio")
    h, w = image.shape[:2]
    alpha = cv2.resize(alpha, (w, h), interpolation=cv2.INTER_LINEAR)
    # Pixel coordinates refer to the exact source file checked in main().
    if silhouette is not None:
        # An exhibition label can cover most of the space behind the object.
        # Keep the segmented pixels inside its outline, including any gaps.
        outline = traced_region(alpha, silhouette)
        clipped = cv2.min(alpha, outline)
        if clipped.sum() < alpha.sum() / 3 or clipped.sum() < .8 * outline.sum():
            raise ValueError("Tracing does not match the foreground")
        alpha = clipped
    if panel is not None:
        # Preserve the photograph, including grain or ornament mistaken for the background.
        alpha = cv2.max(alpha, traced_region(alpha, panel))
    if shadow is not None:
        # A floor shadow seen between the legs can become a solid slab in the mesh.
        clipped = cv2.min(alpha, cv2.bitwise_not(traced_region(alpha, shadow)))
        if clipped.sum() < .75 * alpha.sum():
            raise ValueError("Shadow tracing removes too much foreground")
        alpha = clipped
    if exclude:
        adjust_mask(alpha, exclude, 0)
    if include:
        adjust_mask(alpha, include, 255)
    if type(fill_threshold) is not int or not 1 <= fill_threshold <= 255:
        raise ValueError("Invalid panel threshold")
    for x, y in fill:
        # A few light, enclosed upholstery panels were mistaken for open
        # space. Restore only the pixels inside an identified enclosed region.
        region = np.uint8(alpha < fill_threshold)
        seed = (round(x * (w - 1)), round(y * (h - 1)))
        if not 0 <= x <= 1 or not 0 <= y <= 1 or not region[seed[1], seed[0]]:
            raise ValueError("Fill seed is not inside a hole")
        area, _, _, (x0, y0, dx, dy) = cv2.floodFill(region, None, seed, 2)
        if x0 < 1 or y0 < 1 or x0 + dx >= w or y0 + dy >= h or area > w * h * .25:
            raise ValueError("Refusing to fill a region reaching the background")
        alpha[region == 2] = 255
    n, labels, stats, _ = cv2.connectedComponentsWithStats(np.uint8(alpha >= 60))
    if n == 1:
        raise ValueError("Empty foreground")
    keep = stats[:, 4] >= max(60, stats[1:, 4].max() * .01)
    keep[0] = False
    selected = np.uint8(keep[labels])
    x, y, dx, dy = cv2.boundingRect(selected)
    scale = 512. / int(max(dx, dy) / ratio)
    transform = np.float32([[scale, 0, 256 - (x + dx / 2) * scale],
                            [0, scale, 256 - (y + dy / 2) * scale]])
    soft = np.clip((alpha.astype("float32") - 15) / 220, 0, 1)
    soft *= cv2.dilate(selected, np.ones((9, 9), np.uint8))
    bgr = (image.astype("float32") - 127.5) * soft[..., None] + 127.5
    crop = cv2.warpAffine(bgr, transform, (512, 512), borderValue=(127, 127, 127))
    prepared = np.uint8(crop)
    return (cv2.flip(prepared, 1) if mirror else prepared), np.uint8(soft * 255)


def isolate(image, size, box):
    """Crop one reviewed object before segmentation, in original source pixels."""
    height, width = image.shape[:2]
    if (size != [width, height] or len(box) != 4 or any(type(n) is not int for n in box)
            or not 0 <= box[0] < box[2] <= width or not 0 <= box[1] < box[3] <= height):
        raise ValueError("Object crop does not match the reviewed photo")
    return image[box[1]:box[3], box[0]:box[2]].copy()


def write_png(path, img):
    temporary = path.with_suffix(".partial.png")
    if not cv2.imwrite(str(temporary), img):
        raise OSError(f"Could not encode {path.name}")
    temporary.replace(path)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--input", type=Path)
    p.add_argument("--threads", type=int, default=1)
    p.add_argument("--ids", nargs="+")
    p.add_argument("--force", action="store_true")
    p.add_argument("--output", type=Path, help="Optional separate directory for a review run")
    p.add_argument("--corrections", type=Path, default=FACTS / "foreground_review.json")
    args = p.parse_args()
    cache, folder = args.cache, args.output or args.cache
    for label in ("inputs", "masks"):
        (folder / label).mkdir(parents=True, exist_ok=True)
    session = segmenter(cache / "weights" / "isnet-general-use.onnx", args.threads)
    rows = by_id(read_rows(args.input or cache / "working.jsonl"))
    corrections = read_json(args.corrections)
    reconstructions = reviews()
    for i, key in enumerate(args.ids or rows, 1):
        row = rows[key]
        output = folder / "inputs" / (key + ".png")
        review = reconstructions.get(key)
        validate_review(row, review)
        if archived_mesh(row, review) or (output.exists() and not args.force):
            continue
        source = cache / "media" / (key + ".jpg")
        if hashfile(source) != row["image_sha256"]:
            raise ValueError("Image mismatch: " + key)
        img = cv2.imread(str(source))
        if img is None:
            raise ValueError("Unreadable photo: " + key)
        options = dict(corrections.get(key, {}))
        if "isolate" in options:
            img = isolate(img, **options.pop("isolate"))
        cropped, alpha = prepare(img, mask(session, img), **options)
        write_png(folder / "masks" / output.name, alpha)
        write_png(output, cropped)
        print(i, key, flush=True)


if __name__ == "__main__":
    main()
