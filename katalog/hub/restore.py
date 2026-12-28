"""Reassemble the exact Hub release without inference, a compiler or Node.

Only the checked archive members and the immutable 2.0 GLBs and previews
listed in the new manifest can enter the output directory. PyArrow 27.0.0
is used to interleave the original and new elevations in object ID order.
"""
import argparse
import tempfile
from pathlib import Path
from zipfile import ZipFile

from .. import download, publish, release
from ..common import by_id, hashfile, read_rows, safe_id
from . import catalogue, elevations, tables
from .publish import SEAL, verify

ARCHIVE = "stolar-data.zip"
ASSETS = "reconstructions.zip"
VIEWS = "new-views.parquet"
METADATA = (publish.ROOT_FILES | tables.EXTRA | {publish.MANIFEST}) - {publish.ELEVATIONS}
ARROW_VERSION = "27.0.0"


def install_zip(file, folder, allowed, hashes, sizes=None):
    """Install named members only and verify them before exposing the paths."""
    with ZipFile(file) as archive:
        download.install(archive, folder, allowed, hashes, allowed, sizes or {})


def view_table(source, folder, kit, rows, original, hashes):
    import pyarrow

    path = publish.ELEVATIONS
    if download.available(folder, path, hashes[path]):
        return
    if pyarrow.__version__ != ARROW_VERSION:
        raise ValueError("Reassembly requires pyarrow==" + ARROW_VERSION)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        work = Path(temp)
        elevations.assemble(source, work, rows, original, kit / VIEWS)
        publish.check(hashfile(work / path) == hashes[path], "Reassembled elevation checksum differs")
        dest = folder / path
        dest.parent.mkdir(exist_ok=True, parents=True)
        (work / path).replace(dest)


def restore(source, folder, *, kit=SEAL.parent):
    source, folder, kit = source.resolve(), folder.resolve(), kit.resolve()
    if (folder.is_relative_to(source) or source.is_relative_to(folder)
            or kit.is_relative_to(folder) or folder.is_relative_to(kit)):
        raise ValueError("Choose separate folders for the source, release and tools")
    seal = publish.check_path(kit, publish.MANIFEST)
    hashes = download.hashes_from_manifest(seal.read_bytes(), hashfile(seal))
    old = download.hashes_from_manifest(publish.check_path(source, publish.MANIFEST).read_bytes(),
                                        catalogue.BASE_MANIFEST)
    for name in ("catalogue.jsonl", publish.ELEVATIONS):
        publish.check(hashfile(publish.check_path(source, name)) == old[name], "Wrong reference file: " + name)
    original = by_id(read_rows(source / "catalogue.jsonl"))
    folder.mkdir(parents=True, exist_ok=True)
    install_zip(kit / ARCHIVE, folder, METADATA, hashes)
    rows = list(read_rows(folder / "catalogue.jsonl"))
    sizes, retained, added = {}, set(), set()
    for row in rows:
        key = safe_id(row["id"])
        code = safe_id(row["museum"])
        for label, prefix, ext in (("model", "models", "glb"), ("preview", "preview", "webp")):
            name = f"{prefix}/{code}/{key}.{ext}"
            if (name != row[label + "_path"] or name in sizes or hashes.get(name) != row[label + "_sha256"]):
                raise ValueError("Invalid asset reference: " + key)
            sizes[name] = row[label + "_bytes"]
            if key in original:
                publish.check(old.get(name) == hashes[name], "Unexpected change to a retained asset: " + key)
                retained.add(name)
            else:
                added.add(name)
    publish.check(set(hashes) == METADATA | {publish.ELEVATIONS} | retained | added, "Unexpected release files")
    install_zip(kit / ASSETS, folder, added, hashes, sizes)
    for name in sorted(retained):
        if not download.available(folder, name, hashes[name], sizes[name]):
            release.hardlink(publish.check_path(source, name), folder / name)
    print(f"Reused {len(retained):,} files and installed {len(added):,} new assets", flush=True)
    view_table(source, folder, kit, rows, original, hashes)
    valid, count, stats = verify(folder, seal=seal)
    print(f"Verified {len(valid):,} files, {stats['objects']:,} objects and {count:,} models", flush=True)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="The downloaded STOLAR 2.0.0 reference release")
    parser.add_argument("folder", type=Path, help="New output folder or a partial copy of this edition")
    args = parser.parse_args()
    restore(args.source, args.folder)


if __name__ == "__main__":
    main()
