"""Assemble an upload-ready, checksummed dataset in a new directory."""

import argparse
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess

from . import card, database, dictionary
from .common import by_id, dumps, hashfile, read_rows, write_rows
from .inputs import read_json, write_json
from .publish import MANIFEST, MINIMUM, ROOT_FILES, verify
from .records import summary, validate
from .schema import COLUMNS, arrow_schema, json_schema, types
from .selection import select_release


def hardlink(source, target):
    """Hardlink immutable checked files on one volume, otherwise copy them."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.is_symlink() or not source.is_file() or target.exists():
        raise ValueError("Expected a regular file and an unused destination: " + str(target))
    try:
        os.link(source, target)
    except OSError:
        shutil.copyfile(source, target)


def csv_encode(value):
    if value is None:
        return ""
    if isinstance(value, (list, bool)):
        return dumps(value)
    return str(value)


def csv_decode(value, definition):
    if value == "" and "null" in types(definition):
        return None
    kind = types(definition)[0]
    return value if kind == "string" else json.loads(value)


def write_csv(path, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(COLUMNS)
        for row in rows:
            writer.writerow(csv_encode(row[k]) for k in COLUMNS)


def write_tables(folder, rows):
    import pyarrow as pa
    import pyarrow.parquet as pq

    write_rows(folder / "catalogue.jsonl", rows)
    write_json(folder / "schema.json", json_schema())
    (folder / "FIELDS.md").write_text(dictionary.render(rows, summary(rows)), encoding="utf-8")
    write_csv(folder / "STOLAR.csv", rows)
    database.write(folder / "stolar.sqlite", rows)
    file = folder / card.PARQUET
    file.parent.mkdir(exist_ok=True)
    table = pa.Table.from_pylist(rows, schema=arrow_schema())
    table.validate(full=True)
    pq.write_table(table, file, compression="zstd", compression_level=6, row_group_size=512)


def check_tables(folder, rows):
    """Check every value after reading each export with an independent reader."""
    import pyarrow.parquet as pq
    import sqlite3
    from contextlib import closing

    if list(read_rows(folder / "catalogue.jsonl")) != rows:
        raise ValueError("JSONL round-trip failed")
    with (folder / "STOLAR.csv").open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        if next(reader) != list(COLUMNS):
            raise ValueError("Unexpected CSV header")
        for row, raw in zip(rows, reader, strict=True):
            recovered = {k: csv_decode(v, c) for (k, c), v in zip(COLUMNS.items(), raw, strict=True)}
            if row != recovered:
                raise ValueError("CSV round-trip failed on " + row["id"])
    with closing(sqlite3.connect((folder / "stolar.sqlite").resolve().as_uri() + "?mode=ro", uri=True)) as db:
        database.verify(db, rows)
    table = pq.read_table(folder / card.PARQUET, use_threads=False)
    table.validate(full=True)
    if not table.schema.equals(arrow_schema()) or table.to_pylist() != rows:
        raise ValueError("Parquet round-trip failed")
    stats = summary(rows)
    if read_json(folder / "schema.json") != json_schema() or read_json(folder / "stats.json") != stats:
        raise ValueError("Metadata differs from the records")
    if (folder / "FIELDS.md").read_text(encoding="utf-8") != dictionary.render(rows, stats):
        raise ValueError("Field descriptions or coverage differ from the records")


def manifest(folder, rows, *, extra_files=()):
    filenames = ROOT_FILES.union(extra_files)
    for row in rows:
        filenames.update([row["model_path"], row["preview_path"]])
    with (folder / MANIFEST).open("x", encoding="ascii", newline="\n") as stream:
        for name in sorted(filenames):
            stream.write(f"{hashfile(folder / name)}  {name}\n")


def validate_glbs(folder, rows):
    validator = Path(__file__).with_name("validate-gltf.cjs")
    records = folder / "validator.jsonl"
    with records.open("xb") as stream:
        subprocess.run(["node", str(validator), str(folder / "models")], stdout=stream, check=True)
    results = by_id(read_rows(records))
    if results.keys() != {r["id"] for r in rows}:
        raise ValueError("Validation coverage mismatch")
    for r in rows:
        report = results[r["id"]]
        if (report["errors"] or report["warnings"] or report["truncated"]
                or report["sha256"] != r["model_sha256"] or report["bytes"] != r["model_bytes"]):
            raise ValueError("Unexpected Khronos report: " + r["id"])


def write_elevations(folder, rows, library):
    from . import elevations

    path = folder / card.ELEVATIONS
    hashes = elevations.write(folder, rows, path, library)
    elevations.check(path, rows, hashes)


def stage(cache, folder, *, pilot=False):
    """Write a new stage. Never merge assets from two versions of a release."""
    if folder.exists():
        raise FileExistsError("Choose a new output directory: " + str(folder))
    prefix = "pilot-" if pilot else ""
    rows, report = select_release(cache, allow_pending=pilot)
    if len(rows) < (1 if pilot else MINIMUM):
        raise ValueError("Too few eligible objects for this distribution")
    if (rows != list(read_rows(cache / (prefix + "selected.jsonl")))
            or not pilot and report != read_json(cache / (prefix + "selection.json"))):
        raise ValueError("Build inputs have changed. Run katalog.selection again before exporting.")
    print(f"Validating metadata for {len(rows)} objects", flush=True)
    validate(rows)
    folder.mkdir(parents=True)
    for row in rows:
        key = row["id"]
        for name, source, ext in (("model", "models", ".glb"), ("preview", "preview", ".webp")):
            path = cache / source / (key + ext)
            if path.stat().st_size != row[name + "_bytes"] or hashfile(path) != row[name + "_sha256"]:
                raise ValueError("Changed asset: " + key)
            hardlink(path, folder / row[name + "_path"])
    print("Checking GLBs with the Khronos validator", flush=True)
    validate_glbs(folder, rows)
    print("Writing tables and checking each representation", flush=True)
    stats = summary(rows)
    write_json(folder / "stats.json", stats)
    write_tables(folder, rows)
    check_tables(folder, rows)
    print("Rendering and checking three elevations and three silhouettes per object", flush=True)
    write_elevations(folder, rows, cache / "raster.so")
    example = next((r for r in rows if r["id"] == "NMK.2005.0638"), rows[0])
    (folder / "README.md").write_text(card.render(stats, example, pilot=pilot, rows=rows), encoding="utf-8")
    shutil.copyfile(Path(__file__).with_name("TERMS.md"), folder / "TERMS.md")
    manifest(folder, rows)
    hashes, count = verify(folder, minimum=1 if pilot else MINIMUM)
    print(f"Verified {len(hashes)} files for {count} distinct objects in {folder}", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--pilot", action="store_true", help="Export a labelled, incomplete local test subset")
    args = p.parse_args()
    stage(args.cache.resolve(), args.folder.resolve(), pilot=args.pilot)


if __name__ == "__main__":
    main()
