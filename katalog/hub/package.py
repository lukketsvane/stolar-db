"""Write a compact, reproducible transport for one verified STOLAR Hub tree."""

import argparse
import shutil
from pathlib import Path
from zipfile import ZipFile

from .. import download, publish
from ..common import DATA, ROOT, by_id, digest, hashfile, read_rows
from ..distribute import zip_files
from ..inputs import write_json
from . import catalogue, elevations, models, restore, tables
from .publish import verify

CLIENT = "stolar-tools.zip"
TRANSPORT = "transport.json"
README = "DATASET.md"
DIRECT = ("TERMS.md", "release.json", publish.MANIFEST, *(name + ".csv" for name in tables.TABLES))


def new_views(folder, target, added):
    """Cache only the new rows. The full elevation table is rebuilt on restore."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    source = folder / publish.ELEVATIONS
    selected = [row for row in elevations.decoded(source) if row["id"] in added]
    if set(by_id(selected)) != added or not selected:
        raise ValueError("Unexpected size of the supplementary image set")
    table = pa.Table.from_pylist(selected, schema=pq.read_schema(source))
    pq.write_table(table, target, compression="zstd", compression_level=3,
                   use_dictionary=False, write_statistics=False)
    if list(elevations.decoded(target)) != selected:
        raise ValueError("The supplementary images changed")


def client_files(output):
    """Bundle only project code, licence, the original index, credits and release seal."""
    yield "LICENSE", ROOT / "LICENSE"
    yield "STOLAR/v2/" + download.INDEX, DATA / download.INDEX
    yield "STOLAR/v2/TERMS.md", DATA / "TERMS.md"
    for name in (publish.MANIFEST, restore.VIEWS):
        yield "STOLAR/hub/" + name, output / name
    for path in (ROOT / "katalog", ROOT / "katalog" / "hub"):
        for file in sorted(path.glob("*.py")):
            yield file.relative_to(ROOT).as_posix(), file


def pack(folder, output):
    hashes, count, stats = verify(folder)
    output.mkdir(parents=True, exist_ok=False)
    rows = by_id(read_rows(folder / "catalogue.jsonl"))
    additions = set(rows) - set(by_id(read_rows(DATA / "catalogue.jsonl")))
    if additions != set(by_id(read_rows(models.REVIEWS))) or len(rows) != count:
        raise ValueError("Supplementary assets differ from the selected objects")
    members = {rows[key][field] for key in additions for field in ("model_path", "preview_path")}
    with ZipFile(models.BUNDLE) as assets:
        if (sorted(assets.namelist()) != sorted(members)
                or any(digest(assets.read(name)) != hashes[name] for name in members)):
            raise ValueError("Model archive differs from the verified release")
    shutil.copyfile(models.BUNDLE, output / restore.ASSETS)
    for file in DIRECT:
        shutil.copyfile(folder / file, output / file)
    shutil.copyfile(folder / "README.md", output / README)
    for name, path in tables.PARQUET.items():
        shutil.copyfile(folder / path, output / (name + ".parquet"))
    print("Packing the typed tables, database and credits", flush=True)
    names = sorted(restore.METADATA)
    found = zip_files(output / restore.ARCHIVE, [(name, folder / name) for name in names])
    if found != {name: hashes[name] for name in names}:
        raise ValueError("Archived tables differ from the Hub tree")
    new_views(folder, output / restore.VIEWS, additions)
    zip_files(output / CLIENT, client_files(output))
    files = {f.name: dict(bytes=f.stat().st_size, sha256=hashfile(f)) for f in sorted(output.iterdir())}
    write_json(output / TRANSPORT, dict(version=catalogue.VERSION, objects=stats["objects"], models=count,
                                        base=catalogue.BASE, manifest_sha256=hashes[publish.MANIFEST], files=files))
    print(f"Checked {len(files)} transport files including {len(additions)} new reconstructions", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Verified release folder")
    parser.add_argument("output", type=Path, help="New transport folder")
    args = parser.parse_args()
    pack(args.folder.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
