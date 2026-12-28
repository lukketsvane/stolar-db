"""Validate and publish an assembled STOLAR release to Hugging Face.

This command never uploads a working directory wholesale. Only named files
from the checksummed release are eligible. Remote writes use a private staging
repository and are resumable with the same immutable release manifest.
"""

import argparse
import hashlib
import json
import re
from pathlib import Path

MINIMUM = 3001
MARKER = "stolar-release.json"
MANIFEST = "SHA256SUMS"
ELEVATIONS = "views/train-00000-of-00001.parquet"
ROOT_FILES = {
    "README.md", "TERMS.md", "FIELDS.md", "schema.json", "stats.json", "catalogue.jsonl",
    "STOLAR.csv", "stolar.sqlite", "validator.jsonl", "data/train-00000-of-00001.parquet", ELEVATIONS,
}
LFS_RULES = b"".join(
    ("*." + ext + " filter=lfs diff=lfs merge=lfs -text\n").encode()
    for ext in ["glb", "webp", "parquet", "sqlite", "csv", "jsonl"]
)


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def check_path(folder, name):
    path = folder / name
    check(not path.is_symlink() and path.is_file() and path.resolve() == folder / name,
          f"Missing file or unexpected link: {name}")
    return path


def verify(folder, *, minimum=MINIMUM, extra_files=()):
    """Check for incomplete copies, mixed releases and unlisted assets, offline."""
    folder = folder.resolve()
    manifest = check_path(folder, MANIFEST)
    hashes = {}
    for i, line in enumerate(manifest.read_text(encoding="utf8").splitlines(), 1):
        m = re.fullmatch(r"([a-f0-9]{64})  ([A-Za-z0-9_./-]+)", line)
        check(m is not None, f"Bad manifest at line {i}")
        key = m[2]
        check(key not in hashes and key != MANIFEST and ".." not in key
              and not key.startswith("/") and str(Path(key)) == key, f"Unsafe or repeated path: {key}")
        hashes[key] = m[1]
    required = ROOT_FILES.union(extra_files)
    check(required <= set(hashes), "Missing release metadata")
    check(set(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())
          == {*hashes, MANIFEST}, "Release folder differs from the file list")
    for path, sha in hashes.items():
        check(digest(check_path(folder, path)) == sha, "Invalid checksum: " + path)
    ids, shapes, photos, inventory, models = set(), set(), set(), set(), set()
    pixels, original_meshes, previews = set(), set(), set()
    paths = set(required)
    validated = {}
    with (folder / "validator.jsonl").open(encoding="utf8") as records:
        for line in records:
            result = json.loads(line)
            key = result["id"]
            check(key not in validated and result["errors"] == result["warnings"] == 0
                  and not result.get("truncated"), f"Unvalidated GLB: {key}")
            validated[key] = (result["sha256"], result["bytes"])
    with (folder / "catalogue.jsonl").open(encoding="utf8") as records:
        for line in records:
            row = json.loads(line)
            key = row["id"]
            check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,100}", key) and ".." not in key,
                  "Unsafe identifier")
            for seen, value in ((ids, key), (shapes, row["shape_sha256"]), (photos, row["image_sha256"]),
                                (inventory, (row["institution"], row["accession"].casefold())),
                                (pixels, row["pixel_sha256"]), (original_meshes, row["source_mesh_sha256"]),
                                (previews, row["preview_sha256"]),
                                (models, row["model_sha256"])):
                check(value and value not in seen, f"Missing or duplicate object data: {key}")
                seen.add(value)
            for label, prefix, suffix in (("model", "models", "glb"), ("preview", "preview", "webp")):
                path = row[label + "_path"]
                check(path == f"{prefix}/{row['museum']}/{key}.{suffix}"
                      and path not in paths and hashes.get(path) == row[label + "_sha256"],
                      f"Asset mismatch: {key} {label}")
                check((folder / path).stat().st_size == row[label + "_bytes"], f"Size mismatch: {key} {label}")
                paths.add(path)
            check((row["model_sha256"], row["model_bytes"]) == validated.get(key),
                  f"GLB changed after validation: {key}")
            for label in ("title", "institution", "museum_url", "dating", "medium", "image_rights",
                          "image_credit", "height_cm", "width_cm", "depth_cm", "measurement_source"):
                check(row.get(label), f"Missing {label}: {key}")
    check(len(ids) >= minimum, f"Expected at least {minimum} complete records")
    check(json.loads((folder / "stats.json").read_bytes())["entries"] == len(ids), "Incorrect entry count")
    if minimum >= MINIMUM:
        check("local test subset" not in (folder / "README.md").read_text(encoding="utf8"),
              "A pilot build cannot be published")
    check(ids == set(validated) and paths == set(hashes), "Release has orphan assets or checks")
    hashes[MANIFEST] = digest(manifest)
    return hashes, len(ids)


def remote_hash(file):
    lfs = getattr(file, "lfs", None)
    if lfs:
        return getattr(lfs, "sha256", None) or lfs["sha256"]
    return None


def matches(remote, path, sha):
    if remote.size != path.stat().st_size:
        return False
    if remote_hash(remote):
        return remote_hash(remote) == sha
    # The Hub reports Git blob IDs for regular files and SHA-256 for large files.
    h = hashlib.sha1(f"blob {remote.size}\0".encode(), usedforsecurity=False)
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest() == remote.blob_id


def upload(folder, hashes, count, name="stolar-db", *, public=False):
    from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download
    from huggingface_hub.utils import RepositoryNotFoundError

    check(count >= MINIMUM, "A pilot build cannot be uploaded")
    check(digest(check_path(folder, MANIFEST)) == hashes[MANIFEST], "Manifest changed before upload")
    check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name) and ".." not in name,
          "Expected a dataset name without a namespace")
    api = HfApi(endpoint="https://huggingface.co")
    account = api.whoami()["name"]
    repo = account + "/" + name
    target = {"repo_id": repo, "repo_type": "dataset"}
    marker = {"format": "STOLAR 2", "entries": count, "manifest_sha256": hashes[MANIFEST]}

    def read_remote(revision):
        return {f.path: f for f in api.list_repo_tree(**target, recursive=True, revision=revision)
                if hasattr(f, "blob_id")}

    def commit(paths, title, parent):
        operations = [CommitOperationAdd(path_in_repo=key, path_or_fileobj=data) for key, data in paths]
        return api.create_commit(**target, operations=operations, commit_message=title,
                                 parent_commit=parent).oid

    try:
        info = api.repo_info(**target)
    except RepositoryNotFoundError:
        api.create_repo(**target, private=True, exist_ok=False)
        info = api.repo_info(**target)
        items = read_remote(info.sha)
        check(info.private and set(items) <= {".gitattributes"}, "Unexpected repository state after creation")
        attrs = b""
        if ".gitattributes" in items:
            attrs = Path(hf_hub_download(**target, filename=".gitattributes",
                         revision=info.sha, endpoint=api.endpoint)).read_bytes().rstrip() + b"\n"
        commit([(MARKER, (json.dumps(marker, sort_keys=True) + "\n").encode()),
                (".gitattributes", attrs + LFS_RULES)], "Stage the STOLAR release manifest", info.sha)
        info = api.repo_info(**target)

    items = read_remote(info.sha)
    check(MARKER in items, "Existing dataset has no STOLAR marker. Choose a different --name.")
    existing = json.loads(Path(hf_hub_download(**target, filename=MARKER, revision=info.sha,
                                               endpoint=api.endpoint)).read_bytes())
    check(existing == marker, "A different release exists. Choose a new --name.")
    check(set(items) <= {*hashes, ".gitattributes", MARKER}, "Unrecognised files in dataset")
    pending = []
    for path, sha in sorted(hashes.items()):
        if path not in items:
            pending.append(path)
        else:
            check(matches(items[path], folder / path, sha), "Different remote file: " + path)
    check(not pending or info.private, "Cannot add missing files to a public release")
    head = info.sha
    for i in range(0, len(pending), 100):
        batch = pending[i:i + 100]
        additions = []
        for path in batch:
            full = check_path(folder, path)
            check(digest(full) == hashes[path], "Local file changed during upload: " + path)
            additions.append((path, str(full)))
        head = commit(additions, f"Upload STOLAR files {i + 1}–{i + len(batch)} of {len(pending)}", head)
        print(f"Uploaded {i + len(batch)}/{len(pending)} files", flush=True)

    items = read_remote(head)
    check(set(items) == {*hashes, ".gitattributes", MARKER}, "Remote tree differs from release")
    for path, sha in hashes.items():
        check(matches(items[path], folder / path, sha), "Remote verification failed: " + path)
    info = api.repo_info(**target)
    check(info.sha == head, "Dataset changed since verification began")
    if public and info.private:
        api.update_repo_settings(**target, private=False)
        info = api.repo_info(**target)
        check(not info.private and info.sha == head, "Could not verify the public release revision")
    print(f"https://huggingface.co/datasets/{repo} ({'private' if info.private else 'public'}, {info.sha})")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--name", default="stolar-db", help="Repository name in the signed-in personal account")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--stage", action="store_true", help="Upload to a new private dataset or resume it")
    mode.add_argument("--public", action="store_true", help="Upload and make public after verification")
    args = p.parse_args()
    folder = args.folder.resolve()
    hashes, count = verify(folder)
    print(f"Checked {count} entries and {len(hashes)} files")
    if args.stage or args.public:
        upload(folder, hashes, count, args.name, public=args.public)


if __name__ == "__main__":
    main()
