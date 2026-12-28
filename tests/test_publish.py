"""Test the release boundary and the upload protocol without network access."""

import hashlib
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, main, mock

from katalog import publish


def sha(data):
    return hashlib.sha256(data).hexdigest()


def tree(folder, files):
    files = dict(files)
    files[publish.MANIFEST] = "".join(f"{sha(data)}  {name}\n" for name, data in sorted(files.items())).encode()
    for path, data in files.items():
        dest = folder / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return {name: sha(data) for name, data in files.items()}


def small_release():
    files = {key: b"fixture" for key in publish.ROOT_FILES}
    model, image = "models/CH/CH-42.glb", "preview/CH/CH-42.webp"
    files[model], files[image] = b"model", b"image"
    row = dict(id="CH-42", museum="CH", institution="Museum", accession="001.2", title="Chair",
               shape_sha256=sha(b"shape"), pixel_sha256=sha(b"pixels"), image_sha256=sha(b"photo"),
               source_mesh_sha256=sha(b"original"), model_path=model, preview_path=image,
               model_sha256=sha(files[model]), preview_sha256=sha(files[image]),
               model_bytes=len(files[model]), preview_bytes=len(files[image]), museum_url="https://example.org",
               dating="1900", medium="Wood", image_rights="https://example.org/terms", image_credit="Museum",
               height_cm=98, width_cm=46, depth_cm=45, measurement_source="Museum catalogue",
               projection_pixel_mm=3.101265823, front_projection_cm2=2211,
               side_projection_cm2=1911, top_projection_cm2=1979)
    test = dict(id=row["id"], sha256=row["model_sha256"], bytes=row["model_bytes"],
                errors=0, warnings=0, truncated=False)
    files["stats.json"] = b'{"entries":1}'
    files["catalogue.jsonl"] = json.dumps(row).encode()
    files["validator.jsonl"] = json.dumps(test).encode()
    return files


class Integrity(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "release"
        self.files = small_release()
        self.hashes = tree(self.folder, self.files)

    def test_pilot_only(self):
        self.assertEqual(publish.verify(self.folder, minimum=1), (self.hashes, 1))
        with self.assertRaisesRegex(ValueError, "at least 3001"):
            publish.verify(self.folder)
        with mock.patch.object(publish, "MINIMUM", 1):
            tree(self.folder, dict(self.files, **{"README.md": b"local test subset"}))
            with self.assertRaisesRegex(ValueError, "pilot"):
                publish.verify(self.folder, minimum=1)

    def test_reject_changed_unlisted_and_redirected_assets(self):
        path = self.folder / "models/CH/CH-42.glb"
        path.write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "checksum"):
            publish.verify(self.folder, minimum=1)
        path.write_bytes(b"model")
        extra = self.folder / "unlisted"
        extra.write_bytes(b"x")
        with self.assertRaisesRegex(ValueError, "file list"):
            publish.verify(self.folder, minimum=1)
        extra.unlink()
        target = self.folder.parent / "outside"
        path.rename(target)
        path.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "unexpected link"):
            publish.verify(self.folder, minimum=1)

    def test_reject_tampered_manifest_and_orphaned_assets(self):
        manifest = self.folder / publish.MANIFEST
        for name in ("../outside", "/outside", "models/../outside", "README.md", "SHA256SUMS"):
            tree(self.folder, self.files)
            with manifest.open("a") as out:
                out.write(f"{sha(b'x')}  {name}\n")
            with self.assertRaisesRegex(ValueError, "Unsafe or repeated"):
                publish.verify(self.folder, minimum=1)
        tree(self.folder, dict(self.files, **{"models/CH/unlisted.glb": b"x"}))
        with self.assertRaisesRegex(ValueError, "orphan"):
            publish.verify(self.folder, minimum=1)

    def test_reject_failed_or_stale_validation_even_with_matching_manifest(self):
        valid = json.loads(self.files["validator.jsonl"])
        for key, value in [("warnings", 1), ("errors", 1), ("truncated", True), ("sha256", sha(b"x"))]:
            self.files["validator.jsonl"] = json.dumps(dict(valid, **{key: value})).encode()
            tree(self.folder, self.files)
            with self.assertRaises(ValueError):
                publish.verify(self.folder, minimum=1)


class MissingRepository(Exception):
    pass


class FakeHub:
    """In-memory store, with parent revision checks and both Git and LFS metadata."""

    endpoint = "https://huggingface.co"

    def __init__(self, folder):
        self.folder = folder
        self.private = None
        self.head = 0
        self.files = {}
        self.attempts = []
        self.fail_at = None
        self.damage = False

    def whoami(self):
        return {"name": "tester"}

    def repo_info(self, *, repo_id, repo_type):
        if self.private is None:
            raise MissingRepository()
        return SimpleNamespace(private=self.private, sha=str(self.head))

    def create_repo(self, *, repo_id, repo_type, private, exist_ok):
        assert (repo_id, repo_type, private, exist_ok) == ("tester/stolar-db", "dataset", True, False)
        self.private = True
        self.head = 1
        self.files[".gitattributes"] = b"*.bin filter=lfs\n"

    def list_repo_tree(self, *, repo_id, repo_type, recursive, revision):
        assert recursive and revision == str(self.head)
        yield SimpleNamespace(path="models")
        for key, data in self.files.items():
            oid = hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest()
            lfs = {"sha256": sha(data)} if key.endswith(".glb") else None
            yield SimpleNamespace(path=key, blob_id=oid, lfs=lfs, size=len(data))

    def create_commit(self, *, repo_id, repo_type, parent_commit, operations, commit_message):
        assert self.private and parent_commit == str(self.head) and len(operations) <= 100
        self.attempts.append(len(operations))
        if len(self.attempts) == self.fail_at:
            raise ConnectionError()
        for op in operations:
            data = op.path_or_fileobj
            self.files[op.path_in_repo] = data if isinstance(data, bytes) else Path(data).read_bytes()
            if self.damage and op.path_in_repo.endswith(".glb"):
                self.files[op.path_in_repo] = b"x" * len(data)
        self.head += 1
        return SimpleNamespace(oid=str(self.head))

    def download(self, *, repo_id, repo_type, filename, revision, endpoint):
        assert revision == str(self.head) and endpoint == self.endpoint
        dest = self.folder / filename
        dest.write_bytes(self.files[filename])
        return str(dest)

    def update_repo_settings(self, *, repo_id, repo_type, private):
        assert self.private and not private and publish.MANIFEST in self.files
        self.private = private


class Upload(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "local"
        self.hashes = tree(self.folder, {f"{i}.glb": str(i).encode() for i in range(118)})
        self.hub = FakeHub(Path(temp.name))
        fake = SimpleNamespace(HfApi=lambda **kwargs: self.hub, hf_hub_download=self.hub.download,
                               CommitOperationAdd=SimpleNamespace)
        self.enterContext(mock.patch.dict("sys.modules", {
            "huggingface_hub": fake,
            "huggingface_hub.utils": SimpleNamespace(RepositoryNotFoundError=MissingRepository),
        }))
        self.enterContext(redirect_stdout(io.StringIO()))

    def send(self, public=True):
        publish.upload(self.folder, self.hashes, publish.MINIMUM, public=public)

    def test_pilot_rejected_before_any_write(self):
        with self.assertRaisesRegex(ValueError, "pilot"):
            publish.upload(self.folder, self.hashes, 1, public=True)
        self.assertIsNone(self.hub.private)

    def test_interruption_then_resume_and_public_verification(self):
        self.hub.fail_at = 3
        with self.assertRaises(ConnectionError):
            self.send()
        self.assertTrue(self.hub.private)
        self.assertEqual(len(self.hub.files), 102)
        self.send(public=False)
        self.assertTrue(self.hub.private)
        self.assertEqual(self.hub.attempts, [2, 100, 19, 19])
        self.assertIn(publish.LFS_RULES, self.hub.files[".gitattributes"])
        self.send()
        self.assertFalse(self.hub.private)
        self.send()
        self.assertEqual(len(self.hub.attempts), 4)
        del self.hub.files["1.glb"]
        with self.assertRaisesRegex(ValueError, "public release"):
            self.send()

    def test_remote_mismatch_keeps_staging_private(self):
        self.hub.damage = True
        with self.assertRaisesRegex(ValueError, "verification failed"):
            self.send()
        self.assertTrue(self.hub.private)
        with self.assertRaisesRegex(ValueError, "Different remote file"):
            self.send()

    def test_no_overwrite(self):
        self.hub.private = True
        with self.assertRaisesRegex(ValueError, "no STOLAR marker"):
            self.send()
        self.hub.files[publish.MARKER] = b"{}"
        with self.assertRaisesRegex(ValueError, "different release"):
            self.send()
        self.assertEqual(self.hub.attempts, [])


if __name__ == "__main__":
    main()
