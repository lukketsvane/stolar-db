"""Re-run the reviewed additional reconstructions from their museum photos.

This is independent of the model archive used for routine release builds.
Use the pinned CPU environment and a dedicated external work directory.
Any change in photo, mask, raw mesh, colour, geometry or preview fails the run.
"""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

from .. import colours, fetch, inputs, views
from ..common import FACTS, by_id, digest, hashfile, read_rows
from . import models


def reproduce(cache, raster, source, *, ids=(), force=False):
    import cv2

    from .. import foreground, meshes, preview, reconstruct

    evidence = by_id(read_rows(models.REVIEWS))
    keys = sorted(set(ids or evidence))
    if not set(keys) <= evidence.keys() or not keys:
        raise ValueError("Choose IDs from the new reconstruction review file")
    for name in ("weights", "media", "inputs", "masks", "rawmesh", "lock", "models", "preview", "quality", "side"):
        (cache / name).mkdir(exist_ok=True, parents=True)
    selected, _ = inputs.select_snapshot()
    primary = by_id(read_rows(FACTS / "photos.jsonl.gz"))
    alternate = views.index()
    rows = {}
    with fetch.make_session() as session:
        for name, (url, expected) in fetch.WEIGHTS.items():
            fetch.download(session, url, cache / "weights" / name, expected)
        for key in keys:
            item = evidence[key]
            row, _ = models.reference(selected[key], item["position"], primary, alternate)
            url = urlsplit(row["image_url"])
            if (row["accession"] != item["accession"] or row["image_sha256"] != item["review"]["image_sha256"]
                    or url.scheme != "https" or url.hostname not in fetch.MEDIA_HOSTS):
                raise ValueError("Review the source of " + key)
            fetch.museum_photo(session, cache, row, row["image_url"])
            rows[key] = row
    cv2.setNumThreads(1)
    engine = foreground.segmenter(cache / "weights/isnet-general-use.onnx", 2)
    sampler = colours.Sampler(cache, reuse=True)
    for key, row in rows.items():
        img = cv2.imread(str(cache / "media" / (key + ".jpg")))
        if img is None:
            raise ValueError("Cannot decode " + key)
        crop, alpha = foreground.prepare(img, foreground.mask(engine, img), ratio=.85)
        if digest(alpha.tobytes()) != evidence[key]["palette"]["mask_sha256"]:
            raise ValueError("Different segmentation on " + key)
        foreground.write_png(cache / "masks" / (key + ".png"), alpha)
        foreground.write_png(cache / "inputs" / (key + ".png"), crop)
        if sampler.process(row) != evidence[key]["palette"]:
            raise ValueError("Different palette on " + key)
    print(f"Checked {len(rows)} images, masks and palettes", flush=True)
    del engine
    renderer = preview.renderer(raster)
    network = reconstruct.load_model(cache, source, 3)
    for key, row in rows.items():
        data = evidence[key]
        review = data["review"]
        result = reconstruct.reconstruct(cache, network, key, review=review, force=force)
        if result == "in progress":
            raise RuntimeError("Workspace is already active for " + key)
        meshes.build(row, cache, {}, renderer, {}, force=True, correction=data["correction"], reconstruction=review)
        metrics = inputs.read_json(cache / "quality" / (key + ".json"))
        if (metrics != data["metrics"] or hashfile(cache / "models" / (key + ".glb")) != metrics["sha256"]
                or hashfile(cache / "preview" / (key + ".webp")) != metrics["preview_sha256"]):
            raise ValueError("Different GLB, geometry or preview for " + key)
        print("Verified", key, metrics["sha256"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="Dedicated work directory outside the repository")
    parser.add_argument("--raster", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True, help="TripoSR Git checkout containing the pinned commit")
    parser.add_argument("--ids", nargs="+")
    parser.add_argument("--force", action="store_true", help="Repeat inference even for a verified cached raw GLB")
    args = parser.parse_args()
    reproduce(args.cache.resolve(), args.raster.resolve(), args.source.resolve(), ids=args.ids, force=args.force)


if __name__ == "__main__":
    main()
