"""Verify an expanded, sealed STOLAR edition. Upload only with --stage or --public."""

import argparse
import csv
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from .. import publish
from ..common import DATA, by_id, read_rows
from ..inputs import read_json
from . import card, catalogue, dictionary, tables

SEAL = DATA.parent / "hub" / "SHA256SUMS"


def detail(folder, name):
    with (folder / (name + ".csv")).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames) != tables.TABLES[name]:
            raise ValueError("Unexpected schema for " + name)
        for row in reader:
            yield {k: None if v == "" else json.loads(v) if k in tables.INTEGER | tables.DECIMAL else v
                   for k, v in row.items()}


def verify(folder, *, seal=None):
    """Standalone upload preflight, usable without the reconstruction stack."""
    folder = folder.resolve()
    hashes, count = publish.verify(folder, extra_files=tables.EXTRA)
    if seal and (folder / publish.MANIFEST).read_bytes() != seal.read_bytes():
        raise ValueError("This tree differs from the reviewed release manifest")
    objects = list(read_rows(folder / "objects.jsonl"))
    values = (objects, *(list(detail(folder, name)) for name in tables.TABLES if name != "objects"))
    tables.validate(*values)
    dictionary.check(folder, values)
    info = tables.statistics(*values)
    if info != read_json(folder / "release.json") or count != info["models"]:
        raise ValueError("Incorrect object or model totals")
    models = by_id(read_rows(folder / "catalogue.jsonl"))
    selected = [r["id"] for r in objects if r["has_3d"]]
    if selected != list(models):
        raise ValueError("Object and model coverage differ")
    for item in objects:
        if item["has_3d"] and catalogue.flatten(models[item["id"]], item["origin"]) != item:
            raise ValueError("Model differs from object register: " + item["id"])
    with closing(sqlite3.connect((folder / "stolar.sqlite").as_uri() + "?mode=ro", uri=True)) as db:
        tables.check_db(db, values)
    if (folder / "README.md").read_text(encoding="utf8") != card.render(info, models.values()):
        raise ValueError("Card differs from the current tables")
    if (folder / "TERMS.md").read_text(encoding="utf8") != card.terms():
        raise ValueError("Missing source credits")
    return hashes, count, info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Complete unpacked Hugging Face folder")
    parser.add_argument("--name", default="stolar-db", help="Dataset name under the signed-in personal account")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--stage", action="store_true", help="Stage or resume a private dataset")
    mode.add_argument("--public", action="store_true", help="Publish after private staging and remote verification")
    args = parser.parse_args()
    uploading = args.stage or args.public
    hashes, count, stats = verify(args.folder, seal=SEAL if uploading else None)
    print(f"Checked {stats['objects']:,} objects, {count:,} models and {len(hashes):,} files", flush=True)
    if uploading:
        publish.upload(args.folder.resolve(), hashes, count, name=args.name, public=args.public)


if __name__ == "__main__":
    main()
