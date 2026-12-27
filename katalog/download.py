"""Recover a verified STOLAR dataset from GitHub Releases using only Python.

The default command reconstructs the Hub file tree. A smaller download may
limit asset extraction by museum, object ID or a gallery selection. All modes retain the catalogue,
rights, validator report and file checksums. No archive can supply a URL or
a path outside the expected catalogue layout.
"""

import argparse
from contextlib import contextmanager
import hashlib
from http.client import IncompleteRead
from io import BytesIO
import json
from pathlib import Path
import re
import socket
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zipfile import ZipFile
import zlib

from .common import DATA, by_id, hashfile, read_rows, safe_id
from .publish import MANIFEST, MINIMUM, ROOT_FILES, check, verify
from .schema import REPOSITORY, TAG, VERSION

INDEX = "stolar-archives.json"
DOWNLOAD = f"{REPOSITORY}/releases/download/{TAG}/"
MODEL_ARCHIVE = re.compile(r"models-([A-Z]{2,8})-[0-9]{2,4}\.zip")
EXPECTED = {"catalogue.zip": "metadata", "previews.zip": "previews", "silhouettes.zip": "silhouettes",
            "stolar.sqlite": "sqlite", "stolar-offline.zip": "gallery", "stolar.html": "compact"}


def transfer(name, fetch, *args):
    """Retry transient network errors only. Never retry integrity failures."""
    for attempt in range(4):
        delay = 2 ** attempt
        try:
            return fetch(*args)
        except HTTPError as exc:
            exc.close()
            if attempt == 3 or exc.code not in (408, 429, 500, 502, 503, 504):
                raise
            wait = (exc.headers or {}).get("Retry-After")
            if wait:
                # Honour server backoff. Return control for long or dated waits.
                if not wait.isdecimal() or len(wait) > 2 or int(wait) > 60:
                    raise
                delay = max(delay, int(wait))
        except URLError as exc:
            if attempt == 3 or not isinstance(exc.reason, (ConnectionError, TimeoutError, socket.gaierror)):
                raise
        except (ConnectionError, TimeoutError, IncompleteRead):
            if attempt == 3:
                raise
        print(f"Retrying {name} in {delay}s", flush=True)
        time.sleep(delay)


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
        if "ranges" in info:
            spans = info["ranges"]
            check(info["kind"] in ("models", "previews") and isinstance(spans, list)
                  and len(spans) == info["entries"], "Wrong range count: " + name)
            previous = 0
            for span in spans:
                check(isinstance(span, list) and len(span) == 2 and all(type(n) is int for n in span)
                      and previous < span[0] < span[1] <= info["bytes"], "Invalid ZIP range: " + name)
                previous = span[1]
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

            def retrieve():
                request = Request(url, headers={"User-Agent": "stolar-db/" + VERSION})
                with urlopen(request, timeout=120) as response:
                    check(response.geturl().startswith("https://"), "Expected an HTTPS release asset")
                    copy_stream(response, path, limit=info["bytes"], size=info["bytes"], expected_sha256=info["sha256"])

            transfer(name, retrieve)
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


def range_payload(raw, kind, size):
    """Decode one stored WebP or raw DEFLATE stream with a strict output bound."""
    if kind == "models":
        decoder = zlib.decompressobj(-zlib.MAX_WBITS)
        try:
            raw = decoder.decompress(raw, size + 1)
        except zlib.error as exc:
            raise ValueError("Invalid compressed GLB") from exc
        check(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
              "Incomplete or oversized compressed GLB")
    else:
        check(kind == "previews", "Unexpected range type")
    check(len(raw) == size, "Unexpected asset size")
    return raw


def download_member(archive, info, span, target, name, sha, size):
    """Fetch a single entry. Return False when the host only supports whole files."""
    start, end = span
    request = Request(DOWNLOAD + archive, headers={"User-Agent": "stolar-db/" + VERSION,
                      "Range": f"bytes={start}-{end - 1}", "Accept-Encoding": "identity"})
    try:
        response = urlopen(request, timeout=120)
    except HTTPError as exc:
        if exc.code not in (400, 405, 416, 501):
            raise
        exc.close()
        return False
    with response:
        check(response.geturl().startswith("https://"), "Expected an HTTPS release asset")
        if response.status == 200:
            return False
        check(response.status == 206 and response.headers.get("Content-Range") ==
              f"bytes {start}-{end - 1}/{info['bytes']}", "Unexpected byte range: " + name)
        raw = response.read(end - start + 1)
        check(len(raw) == end - start, "Wrong byte count: " + name)
    data = range_payload(raw, info["kind"], size)
    path = target / name
    if not available(target, name, sha, size):
        path.parent.mkdir(exist_ok=True, parents=True)
        copy_stream(BytesIO(data), path, limit=size, size=size, expected_sha256=sha)
    return True


def assets(archive, files, source, target, members, hashes, pending, sizes):
    subset = members & pending
    if not subset:
        return
    info = files[archive]
    # A few range requests can save tens of megabytes. Keep bulk transfers
    # sequential and use the normal ZIP checksum path for local copies.
    if (source is None and "ranges" in info and len(subset) <= 8 and 2 * len(subset) <= len(members)
            and all(0 < sizes[name] <= 16 << 20 for name in subset)):
        print(f"{archive} · {len(subset)} selected", flush=True)
        for name, span in zip(sorted(members), info["ranges"], strict=True):
            if name not in subset:
                continue
            if span[1] - span[0] > 16 << 20 or not transfer(
                    name, download_member, archive, info, span, target, name, hashes[name], sizes[name]):
                break
        else:
            return
    with attachment(archive, files, source) as file, ZipFile(file) as full:
        install(full, target, members, hashes, pending, sizes)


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


def selection_ids(path, rows):
    """Accept unmodified JSONL exports. Never follow paths or URLs from a selection."""
    selected = set()
    with path.open(encoding="utf-8-sig") as stream:
        for number, line in enumerate(stream, 1):
            try:
                item = json.loads(line)
            except ValueError as exc:
                raise ValueError(f"Invalid gallery JSONL at line {number}") from exc
            key = item.get("id") if isinstance(item, dict) else None
            check(isinstance(key, str) and key in rows, f"Unknown ID in selection at line {number}")
            check(key not in selected, "Repeated ID in selection: " + key)
            check(item == rows[key], "Selection differs from this release: " + key)
            selected.add(key)
    check(selected, "Empty gallery selection")
    return selected


def recover(index, target, *, source=None, ids=(), museums=(), selection=None,
            metadata=False, previews=False, pilot=False):
    files = index_files(index, pilot=pilot)
    if selection is not None:
        check(not (ids or museums or metadata), "Use a gallery selection alone or with --previews")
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
    id_set = selection_ids(selection, rows) if selection is not None else set(ids)
    codes = set(museums)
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
    assets("previews.zip", files, source, target, all_previews, hashes, pending, sizes)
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
        assets(name, files, source, target, members, hashes, pending, sizes)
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
    objects.add_argument("--selection", type=Path, help="Use a stolar.jsonl selection from the gallery")
    args = parser.parse_args()
    if args.selection is not None and args.metadata:
        parser.error("--selection limits asset downloads and cannot be used with --metadata")
    index = json.loads(args.index.read_bytes())
    count = recover(index, args.destination, source=args.from_dir, ids=args.id or (), museums=args.museum or (),
                    selection=args.selection, metadata=args.metadata, previews=args.previews)
    print(f"Verified {count} objects in {args.destination}")


if __name__ == "__main__":
    main()
