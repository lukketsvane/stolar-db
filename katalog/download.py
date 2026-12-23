"""Recover a verified STOLAR dataset from GitHub Releases using only Python.

The default command reconstructs the Hub file tree. A smaller download may
limit asset extraction by museum or object ID. All modes retain the catalogue,
rights, validator report and file checksums. No archive can supply a URL or
a path outside the expected catalogue layout.
"""

import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
import tempfile
from urllib.request import Request, urlopen
from zipfile import ZipFile

from .common import DATA, by_id, hashfile, read_rows, safe_id
from .publish import MANIFEST, MINIMUM, ROOT_FILES, check, verify
from .schema import REPOSITORY, TAG, VERSION

INDEX = "stolar-archives.json"
DOWNLOAD = f"{REPOSITORY}/releases/download/{TAG}/"
MODEL_ARCHIVE = re.compile(r"models-([A-Z]{2,8})-[0-9]{2,4}\.zip")
EXPECTED = {"catalogue.zip": "metadata", "previews.zip": "previews",
            "stolar.sqlite": "sqlite", "stolar-offline.zip": "gallery"}


def index_files(index, *, pilot=False):
    check(index["tag"] == TAG and index["version"] == VERSION, "Archive version differs from this checkout")
    check(index["pilot"] is pilot and index["entries"] >= (1 if pilot else MINIMUM), "Incomplete release")
    files = index["files"]
    check(EXPECTED.keys() <= files.keys(), "Incomplete archive listing")
    sources = {}
    for name, info in files.items():
        m = MODEL_ARCHIVE.fullmatch(name)
        check((m and info["kind"] == "models") or
              (name in EXPECTED and info["kind"] == EXPECTED[name]), "Unexpected attachment: " + name)
        check(0 < info["bytes"] < 2**31 and 0 < info["entries"] <= index["entries"] and
              re.fullmatch("[a-f0-9]{64}", info["sha256"]), "Invalid attachment metadata: " + name)
        if m:
            sources[m[1]] = sources.get(m[1], 0) + info["entries"]
        else:
            check(info["entries"] == index["entries"], "Incomplete attachment: " + name)
    check(sources == index["sources"] and sum(sources.values()) == index["entries"], "Wrong archive counts")
    return files


def copy_stream(stream, dest, *, limit, expected_sha256, size=None):
    """Install a file only after receiving the expected number of verified bytes."""
    h, n = hashlib.sha256(), 0
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as f:
        partial = Path(f.name)
        try:
            for data in iter(lambda: stream.read(1 << 20), b""):
                n += len(data)
                check(n <= limit, "Unexpected file length: " + dest.name)
                h.update(data)
                f.write(data)
            check(size is None or n == size, "Short read: " + dest.name)
            check(h.hexdigest() == expected_sha256, "Invalid checksum: " + dest.name)
            f.close()
            check(not dest.exists() and not dest.is_symlink(), "Existing file: " + dest.name)
            partial.replace(dest)
        finally:
            f.close()
            partial.unlink(missing_ok=True)


@contextmanager
def attachment(name, files, source=None):
    info = files[name]
    print(name, flush=True)
    if source:
        path = source / name
        check(path.is_file() and not path.is_symlink() and path.stat().st_size == info["bytes"]
              and hashfile(path) == info["sha256"], "Attachment checksum mismatch: " + name)
        yield path
    else:
        with tempfile.TemporaryDirectory() as temp:
            url = DOWNLOAD + name
            path = Path(temp) / name
            request = Request(url, headers={"User-Agent": "stolar-db/" + VERSION})
            with urlopen(request, timeout=120) as response:
                check(response.geturl().startswith("https://"), "Expected an HTTPS release asset")
                copy_stream(response, path, limit=info["bytes"], size=info["bytes"], expected_sha256=info["sha256"])
            yield path


def hashes_from_manifest(raw, expected):
    check(hashlib.sha256(raw).hexdigest() == expected, "Dataset manifest digest mismatch")
    hashes = {MANIFEST: expected}
    for line in raw.decode("ascii").splitlines():
        m = re.fullmatch(r"([a-f0-9]{64})  ([A-Za-z0-9_.\-/]+)", line)
        check(m and m[2] not in hashes and ".." not in m[2] and not m[2].startswith("/")
              and Path(m[2]).as_posix() == m[2], "Unsafe or repeated manifest path")
        hashes[m[2]] = m[1]
    return hashes


def available(target, name, sha, size=None):
    """Allow a transfer to resume without requesting already verified archives."""
    path = target / name
    check(path.resolve() == path and path.is_relative_to(target) and not path.is_symlink(),
          "Unexpected link: " + name)
    if not path.exists():
        return False
    check(path.is_file() and (size is None or path.stat().st_size == size) and hashfile(path) == sha,
          "Existing file differs: " + name)
    return True


def install(archive, target, expected, hashes, wanted, sizes):
    """Never extractall. Check names, hashes and existing files independently."""
    check(set(archive.namelist()) == expected and len(archive.namelist()) == len(expected),
          "Unexpected archive content")
    for name in sorted(expected & wanted):
        path = target / name
        size = archive.getinfo(name).file_size
        check(0 < size < 512 << 20 and size == sizes.get(name, size), "Invalid size: " + name)
        if available(target, name, hashes[name], size):
            continue
        path.parent.mkdir(exist_ok=True, parents=True)
        with archive.open(name) as stream:
            copy_stream(stream, path, limit=size, size=size, expected_sha256=hashes[name])


def catalogue(target, files, source, index):
    names = ROOT_FILES | {MANIFEST}
    if available(target, MANIFEST, index["manifest_sha256"]):
        check((target / MANIFEST).stat().st_size <= 32 << 20, "Oversized manifest")
        hashes = hashes_from_manifest((target / MANIFEST).read_bytes(), index["manifest_sha256"])
        check(ROOT_FILES <= hashes.keys(), "Missing dataset metadata")
        if all(available(target, name, hashes[name]) for name in ROOT_FILES):
            return hashes
    with attachment("catalogue.zip", files, source) as file, ZipFile(file) as archive:
        check(archive.getinfo(MANIFEST).file_size <= 32 << 20, "Oversized manifest")
        hashes = hashes_from_manifest(archive.read(MANIFEST), index["manifest_sha256"])
        check(ROOT_FILES <= hashes.keys(), "Missing dataset metadata")
        check(hashes["catalogue.jsonl"] == index["catalogue_sha256"], "Catalogue digest mismatch")
        install(archive, target, names, hashes, names, {})
        return hashes


def recover(index, target, *, source=None, ids=(), museums=(), metadata=False, previews=False, pilot=False):
    files = index_files(index, pilot=pilot)
    target = target.resolve()
    target.mkdir(parents=True, exist_ok=True)
    names = ROOT_FILES | {MANIFEST}
    hashes = catalogue(target, files, source, index)
    check(hashes["catalogue.jsonl"] == index["catalogue_sha256"], "Catalogue digest mismatch")
    rows = by_id(read_rows(target / "catalogue.jsonl"))
    check(len(rows) == index["entries"], "Unexpected catalogue size")
    check(set(ids).issubset(rows), "Unknown ID in request")
    check(set(museums).issubset(index["sources"]), "Unknown museum code")
    all_previews, all_models, wanted, sizes = set(), set(), set(), {}
    id_set, codes = set(ids), set(museums)
    for key, row in rows.items():
        safe_id(key)
        code = row["museum"]
        check(code in index["sources"], "Unexpected museum code")
        include = (not id_set or key in id_set) and (not codes or code in codes)
        for attr, subdir, ext, paths in (("preview", "preview", "webp", all_previews),
                                         ("model", "models", "glb", all_models)):
            name = f"{subdir}/{code}/{key}.{ext}"
            check(row[attr + "_path"] == name and row[attr + "_sha256"] == hashes.get(name),
                  "Catalogue path or hash mismatch: " + key)
            paths.add(name)
            sizes[name] = row[attr + "_bytes"]
            if include and not metadata and (attr == "preview" or not previews):
                wanted.add(name)
    check(set(hashes) == names | all_previews | all_models, "Unexpected files in manifest")
    check(wanted or metadata, "No assets match this request")
    if metadata:
        return len(rows)
    pending = {name for name in wanted if not available(target, name, hashes[name], sizes[name])}
    if pending & all_previews:
        with attachment("previews.zip", files, source) as file, ZipFile(file) as archive:
            install(archive, target, all_previews, hashes, pending, sizes)
    # The ordered catalogue and the per-archive counts identify every part,
    # even if the transport size limit changes between releases.
    ordered = [r["model_path"] for r in sorted(rows.values(), key=lambda r: (r["museum"], r["id"]))]
    cursor = 0
    for name in sorted(files):
        part = MODEL_ARCHIVE.fullmatch(name)
        if not part:
            continue
        end = cursor + files[name]["entries"]
        members = set(ordered[cursor:end])
        cursor = end
        check(members and all(path.startswith("models/" + part[1] + "/") for path in members),
              "Archive ordering mismatch")
        if not members & pending:
            continue
        with attachment(name, files, source) as file, ZipFile(file) as archive:
            install(archive, target, members, hashes, pending, sizes)
    check(cursor == len(rows), "Missing model archive")
    if wanted == all_previews | all_models:
        verify(target, minimum=1 if pilot else MINIMUM)
    return len(wanted & all_previews)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New or partially downloaded dataset directory")
    parser.add_argument("--index", type=Path, default=DATA / INDEX,
                        help="Use a trusted local copy of the release index")
    parser.add_argument("--from-dir", type=Path, help="Use local ZIPs instead of downloading them")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--metadata", action="store_true", help="Only the complete catalogue and metadata")
    scope.add_argument("--previews", action="store_true", help="Add previews without the full GLBs")
    objects = parser.add_mutually_exclusive_group()
    objects.add_argument("--museum", nargs="+", help="Limit asset downloads by source code, e.g. MET VA")
    objects.add_argument("--id", nargs="+", help="Extract assets for specific object IDs")
    args = parser.parse_args()
    index = json.loads(args.index.read_bytes())
    count = recover(index, args.destination, source=args.from_dir, ids=args.id or (), museums=args.museum or (),
                    metadata=args.metadata, previews=args.previews)
    print(f"Verified {count} objects in {args.destination}")


if __name__ == "__main__":
    main()
