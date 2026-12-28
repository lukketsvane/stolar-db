"""Make a compact review gallery from validated WebP bytes in the transport."""

import argparse
import json
from pathlib import Path
from urllib.parse import quote
from zipfile import ZipFile

from ..card import cell
from ..common import by_id, digest, hashfile, safe_id
from ..inputs import read_json
from . import catalogue, elevations, restore, review

TERMS = {
    "https://creativecommons.org/licenses/by/4.0/": "CC BY 4.0",
    "https://creativecommons.org/publicdomain/zero/1.0/": "CC0",
    "https://creativecommons.org/publicdomain/mark/1.0/": "Public Domain Mark",
}


def caption(row, prefix):
    key = safe_id(row["id"])
    sizes = " × ".join(f"{row[k]:g}" for k in catalogue.AXES)
    seat = row["seat_height_cm"]
    extra = "" if seat is None else f" · seat height {seat:g} cm"
    terms = row["image_rights"]
    url = quote(row["museum_url"], safe="/:.-_%=?&+#")
    image = quote(row["image_url"], safe="/:.-_%=?&+#")
    title = cell(row["title"])
    item = f"{cell(row['institution'])} · {cell(row['accession'])}"
    notes = [cell(s) for s in (row["reconstruction_note"], row["geometry_note"]) if s]
    if not notes or terms not in TERMS or not row["image_credit"]:
        raise ValueError("Missing model note or image terms for " + key)
    return [
        f"## [{title}]({url}) · {cell(row['dating'])}", "",
        f"{item} · **{sizes} cm**{extra}", "",
        "| Perspective | Front · Side · Back |", "|:---:|:---:|",
        f"| [![Render of {title}]({prefix}-preview.webp)]({url}) "
        f"| ![Front, side and back of {title}]({prefix}-views.webp) |", "",
        " ".join(notes), "",
        f"Source photograph credited to [{cell(row['image_credit'])}]({image}) · [{TERMS[terms]}]({terms})", "",
        f"`{row['model_path']}`", "",
    ]


def files(folder=review.DIRECTORY):
    transport = read_json(folder / "transport.json")
    for name in (restore.VIEWS, restore.ARCHIVE, restore.ASSETS):
        if hashfile(folder / name) != transport["files"][name]["sha256"]:
            raise ValueError("Wrong gallery input " + name)
    with ZipFile(folder / restore.ARCHIVE) as tables:
        stats = json.loads(tables.read("release.json"))
        models = by_id(json.loads(line) for line in tables.open("catalogue.jsonl"))
    views = by_id(elevations.decoded(folder / restore.VIEWS))
    expected = stats["models"] - stats["origins"][catalogue.ORIGINAL]
    if (stats["version"] != catalogue.VERSION or len(views) != expected
            or len(models) != stats["models"] or not review.EXTRA_MODELS_21 <= views.keys()):
        raise ValueError("Check the gallery model selection")
    text = [
        f"# STOLAR {catalogue.VERSION} · {len(views)} additional reconstructions", "",
        "[Browse the register](../../README.md) · [Download GLBs and previews](../../reconstructions.zip) "
        "· [Photo credits and terms](../../TERMS.md)", "",
        "Each row shows an AI reconstruction and three orthographic views of the same model. "
        "The measurements are the museum’s overall height × width × depth. Each object has its own display scale. "
        "STOLAR fitted the geometry to these measurements and rendered the views. "
        "Use the museum links to compare the original object and the estimated details.", "",
    ]
    output = {}
    with ZipFile(folder / restore.ASSETS) as assets:
        for edition, keys in (("2.2.0", views.keys() - review.EXTRA_MODELS_21), ("2.1.0", review.EXTRA_MODELS_21)):
            text += [f"**First included in {edition}** · {len(keys)} models", ""]
            for key in sorted(keys):
                row, view = models[key], views[key]
                preview = assets.read(row["preview_path"])
                strip = view["views"]["bytes"]
                if (digest(preview) != row["preview_sha256"] or digest(strip) != view["views_sha256"]
                        or digest(assets.read(row["model_path"])) != row["model_sha256"]
                        or any(view[k] != row[k] for k in ("accession", "museum_url", "model_sha256", "model_path"))):
                    raise ValueError("Wrong gallery asset for " + key)
                prefix = safe_id(key)
                output[prefix + "-preview.webp"] = preview
                output[prefix + "-views.webp"] = strip
                text += caption(row, prefix)
    output["README.md"] = "\n".join(text).encode()
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--transport", type=Path, default=review.DIRECTORY)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = files(args.transport)
    if not args.check:
        args.output.mkdir(parents=True, exist_ok=True)
    for name, expected in data.items():
        path = args.output / name
        if not args.check and not path.exists():
            path.write_bytes(expected)
        if not path.is_file() or path.read_bytes() != expected:
            raise ValueError("Missing or altered gallery file " + name)
    if {p.name for p in args.output.iterdir()} != set(data):
        raise ValueError("Unexpected gallery files")
    print("Checked", len(data), "gallery files")


if __name__ == "__main__":
    main()
