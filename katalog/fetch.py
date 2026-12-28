"""Fetch only approved input files. Check digests before committing to the cache."""

import argparse
import io
import time
from pathlib import Path
from urllib.parse import urlsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .common import FACTS, by_id, digest, hashfile, read_rows, safe_id
from .inputs import legacy_sources
from .provenance import archived_mesh, reviews, validate_review

REVISION = "5b521936b01fbe1890f6f9baed0254ab6351c04a"
WEIGHTS = {
    "model.ckpt": (
        f"https://huggingface.co/stabilityai/TripoSR/resolve/{REVISION}/model.ckpt",
        "429e2c6b22a0923967459de24d67f05962b235f79cde6b032aa7ed2ffcd970ee",
    ),
    "config.yaml": (
        f"https://huggingface.co/stabilityai/TripoSR/resolve/{REVISION}/config.yaml",
        "74ca708ce086bf68e97709ea6b3d91f14717921c04691e84043f0eb8fcc68e62",
    ),
    "isnet-general-use.onnx": (
        "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx",
        "60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a",
    ),
    "dino.json": (
        "https://huggingface.co/facebook/dino-vitb16/resolve/main/config.json",
        "b87c0270b97db085fd82cf114a761fd0f62ae7914fbd407c752a2260646b689c",
    ),
}
MEDIA_HOSTS = {
    "media.githubusercontent.com", "images.metmuseum.org", "iiif.micr.io", "openaccess-cdn.clevelandart.org",
    "ids.si.edu", "www.finna.fi", "museo.disec.fi", "framemark.vam.ac.uk", "ms01.nasjonalmuseet.no",
    "collection.mobilier-national.fr", "media.getty.edu", "resources.digicult-museen.net",
    "thumb.wikimedia.org", "art.thewalters.org", "collections.museumsvictoria.com.au", "sammlung.wienmuseum.at",
    *(f"{n}.api.artsmia.org" for n in range(7)),
}


def make_session():
    session = requests.Session()
    session.headers["User-Agent"] = "STOLAR-catalogue/2 (+https://github.com/lukketsvane/stolar-db)"
    retries = Retry(total=3, backoff_factor=2, allowed_methods={"GET"},
                    status_forcelist={429, 500, 502, 503, 504}, respect_retry_after_header=True)
    session.mount("https://", HTTPAdapter(max_retries=retries))
    return session


def download(session, url, path, expected, *, photo=False):
    if path.is_file():
        if hashfile(path) == expected:
            return False
        raise ValueError("Existing file has a different digest. Move it aside before retrying.")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".partial")
    with session.get(url, timeout=(20, 100), stream=True) as reply:
        reply.raise_for_status()
        with tmp.open("wb") as stream:
            for block in reply.iter_content(1 << 20):
                stream.write(block)
    if hashfile(tmp) != expected:
        if not photo:
            raise ValueError("Source hash mismatch")
        from PIL import Image
        with Image.open(tmp) as im:
            if im.format == "JPEG":
                raise ValueError("Source JPEG has changed")
            # The acquisition step normalises non-JPEG responses to JPEG.
            data = io.BytesIO()
            im.convert("RGB").save(data, format="JPEG", quality=95)
        if digest(data.getvalue()) != expected:
            raise ValueError("Normalised image does not match the snapshot")
        tmp.write_bytes(data.getvalue())
    tmp.replace(path)
    return True


def museum_photo(session, cache, item, url):
    key, expected = safe_id(item["id"]), item["image_sha256"]
    path = cache / "media" / (key + ".jpg")
    if item["museum"] == "AIC":
        from . import chicago
        chicago.validate(item)
        if url != item["image_url"]:
            raise ValueError("Wrong Chicago photograph")
    if item["museum"] == "WM":
        from . import wien
        wien.validate(item)
        if url != item["image_url"]:
            raise ValueError("Wrong Wien Museum photograph")
    if item["museum"] in {"WAM", "MV"}:
        # Repeated requests can return differently encoded JPEGs. Use the
        # preserved, credited files and insist on the exact reviewed bytes.
        from . import victoria, walters
        if item["museum"] == "WAM":
            walters.validate(item)
            directory = "walters"
        else:
            victoria.validate(item)
            directory = "museums-victoria"
        source = FACTS / directory / path.name
        if url != item["image_url"] or hashfile(source) != expected:
            raise ValueError(item["museum"] + " photo differs from the reviewed source")
        if path.exists():
            if hashfile(path) != expected:
                raise ValueError("Different file already exists for " + key)
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as copy:
            copy.write(source.read_bytes())
        return False
    return download(session, url, path, expected, photo=True)


def original_glb(session, cache, key, source):
    import zstandard

    output = cache / "legacy" / (key + ".zst")
    output.parent.mkdir(exist_ok=True)
    if output.exists():
        blob = zstandard.ZstdDecompressor().decompress(output.read_bytes(), max_output_size=128 << 20)
        if len(blob) != source["bytes"] or digest(blob) != source["sha256"]:
            raise ValueError("Cached original mesh is inconsistent")
        return False
    url = source["url"]
    if not url.startswith("https://media.githubusercontent.com/media/lukketsvane/stolar-db/"):
        raise ValueError("Unexpected Git LFS origin")
    path = output.with_suffix(".transfer")
    downloaded = download(session, url, path, source["sha256"])
    raw = path.read_bytes()
    if len(raw) != source["bytes"] or raw[:8] != b"glTF\x02\0\0\0":
        raise ValueError("Invalid source GLB")
    temp = output.with_suffix(".partial")
    temp.write_bytes(zstandard.ZstdCompressor(level=1).compress(raw))
    temp.replace(output)
    # Remove only our temporary copy after creating the verified cache entry.
    if downloaded:
        path.unlink()
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--weights", action="store_true")
    p.add_argument("--photos", action="store_true", help="Download the new reconstruction inputs")
    p.add_argument("--archived-photos", action="store_true", help="Optional audit of original LFS photos")
    p.add_argument("--originals", action="store_true", help="Download original STOLAR models")
    p.add_argument("--museum-models", action="store_true", help="Check separate official museum GLBs")
    p.add_argument("--ids", nargs="+")
    p.add_argument("--input", type=Path, help="Default: working.jsonl in the cache")
    args = p.parse_args()
    cache = args.cache
    cache.mkdir(parents=True, exist_ok=True)
    if not any((args.weights, args.photos, args.archived_photos, args.originals, args.museum_models)):
        p.error("Choose at least one class of input files")
    session = make_session()
    if args.weights:
        for name, (url, sha) in WEIGHTS.items():
            print("Checking", name, flush=True)
            download(session, url, cache / "weights" / name, sha)
    if not any((args.photos, args.archived_photos, args.originals, args.museum_models)):
        return
    rows = by_id(read_rows(args.input or cache / "working.jsonl"))
    sources = legacy_sources()
    reconstructions = reviews()
    failures = []
    for num, key in enumerate(args.ids or rows, 1):
        item = rows[safe_id(key)]
        review = reconstructions.get(key)
        legacy = archived_mesh(item, review)
        try:
            validate_review(item, review)
            if args.museum_models and item.get("museum_model_url"):
                url = item["museum_model_url"]
                if not url.startswith("https://3d.clevelandart.org/"):
                    raise ValueError("Unexpected museum model origin")
                if download(session, url, cache / "museum-glb" / (key + ".glb"), item["museum_model_sha256"]):
                    time.sleep(.6)
            if args.originals and legacy:
                if original_glb(session, cache, key, sources[key]):
                    time.sleep(.6)
            if (item["archived_image_url"] and args.archived_photos) or (not legacy and args.photos):
                url = item["archived_image_url"] or item["image_url"]
                parts = urlsplit(url)
                if parts.scheme != "https" or parts.hostname not in MEDIA_HOSTS:
                    raise ValueError("Unexpected source host")
                if museum_photo(session, cache, item, url):
                    time.sleep(.6)
        except (ValueError, OSError, requests.RequestException) as err:
            failures.append(key)
            print(key, str(err)[:180], flush=True)
        if num % 100 == 0:
            print(num, "reviewed", len(failures), "errors", flush=True)
    if failures:
        raise SystemExit(f"{len(failures)} unavailable or changed inputs. First IDs: {failures[:8]}")


if __name__ == "__main__":
    main()
