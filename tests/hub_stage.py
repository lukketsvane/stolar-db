"""Run a full offline staging, interruption and resume test with the real Hub SDK types.

Run from the repository root with HF_HUB_OFFLINE=1. No account or upload is used.
Keep only the two small repository control files and calculated blob metadata in memory.
"""

import argparse
import hashlib
import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import huggingface_hub as hub
from huggingface_hub import utils
from huggingface_hub.hf_api import RepoFile

from katalog import publish
from katalog.hub import publish as registry


class MissingDataset(Exception):
    pass


class InterruptedUpload(Exception):
    pass


class Stage:
    def __init__(self, root, hashes):
        self.root = root
        self.expected = hashes
        self.private = None
        self.files = {}
        self.revision = 0
        self.interrupted = False
        self.batch_sizes = []

    @property
    def head(self):
        return f"{self.revision:040x}"

    def info(self, **kwargs):
        if self.private is None:
            raise MissingDataset()
        return SimpleNamespace(private=self.private, sha=self.head)

    def create(self, *, repo_id, repo_type, private, exist_ok):
        assert self.private is None and private is True and not exist_ok
        assert (repo_id, repo_type) == ("offline/stolar-db", "dataset")
        self.private = True
        self.revision = 1
        self.control(".gitattributes", b"*.bin filter=lfs\n")

    def control(self, name, data):
        assert name in {publish.MARKER, ".gitattributes"}
        (self.root / name).write_bytes(data)
        self.files[name] = RepoFile(path=name, oid="0" * 40, size=len(data))

    def download(self, *, filename, revision, **kwargs):
        assert revision == self.head and filename in {publish.MARKER, ".gitattributes"}
        return str(self.root / filename)

    def tree(self, *, revision, recursive, **kwargs):
        assert revision == self.head and recursive
        return list(self.files.values())

    def commit(self, *, parent_commit, operations, **kwargs):
        assert self.private and parent_commit == self.head and 0 < len(operations) <= 100
        if len(self.batch_sizes) == 3 and not self.interrupted:
            self.interrupted = True
            raise InterruptedUpload()
        for op in operations:
            assert isinstance(op, hub.CommitOperationAdd)
            name = op.path_in_repo
            if name in {publish.MARKER, ".gitattributes"}:
                assert self.revision == 1 and isinstance(op.path_or_fileobj, bytes)
                self.control(name, op.path_or_fileobj)
                continue
            assert name in self.expected and name not in self.files
            meta = op.upload_info
            oid = meta.sha256.hex()
            assert oid == self.expected[name]
            # Use both Git blob metadata and the LFS representation returned by the Hub.
            if name.endswith((".glb", ".webp", ".csv", ".jsonl", ".parquet", ".sqlite")):
                lfs = dict(oid=oid, size=meta.size, pointerSize=132)
                item = RepoFile(path=name, size=meta.size, oid="0" * 40, lfs=lfs)
            else:
                with op.as_file() as f:
                    data = f.read()
                blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False)
                item = RepoFile(path=name, size=len(data), oid=blob.hexdigest())
            self.files[name] = item
        if self.revision > 1:
            self.batch_sizes.append(len(operations))
        self.revision += 1
        return SimpleNamespace(oid=self.head)

    def expose(self, *, private, **kwargs):
        assert self.private and not private
        assert set(self.files) == {*self.expected, publish.MARKER, ".gitattributes"}
        self.private = False


def test_run(folder, seal):
    if os.getenv("HF_HUB_OFFLINE") != "1" or not __debug__:
        raise RuntimeError("Run with HF_HUB_OFFLINE=1 and Python assertions enabled")
    hashes, count, info = registry.verify(folder, seal=seal)
    print("Verified local release", info["version"], len(hashes), "files", flush=True)
    with TemporaryDirectory() as tmp:
        state = Stage(Path(tmp), hashes)
        # autospec checks every method call against the currently installed SDK.
        with (patch.object(hub, "HfApi", autospec=True) as api,
              patch.object(hub, "hf_hub_download", autospec=True, side_effect=state.download),
              patch.object(utils, "RepositoryNotFoundError", MissingDataset),
              redirect_stdout(io.StringIO())):
            service = api.return_value
            service.endpoint = "https://huggingface.co"
            service.whoami.return_value = {"name": "offline"}
            service.repo_info.side_effect = state.info
            service.create_repo.side_effect = state.create
            service.list_repo_tree.side_effect = state.tree
            service.create_commit.side_effect = state.commit
            service.update_repo_settings.side_effect = state.expose
            try:
                publish.upload(folder, hashes, count, public=True)
            except InterruptedUpload:
                assert state.private and len(state.files) == 302
                service.update_repo_settings.assert_not_called()
            else:
                raise AssertionError("Interruption test did not run")
            publish.upload(folder, hashes, count, public=False)
            assert state.private and sum(state.batch_sizes) == len(hashes)
            assert json.loads((state.root / publish.MARKER).read_text())["manifest_sha256"] == hashes[publish.MANIFEST]
            assert publish.LFS_RULES in (state.root / ".gitattributes").read_bytes()
            before = state.head
            publish.upload(folder, hashes, count, public=True)
            assert not state.private and state.head == before
            publish.upload(folder, hashes, count, public=True)
            service.update_repo_settings.assert_called_once()
            assert state.head == before
        print(f"Offline staging passed in {len(state.batch_sizes)} batches. "
              "Interrupted after 300 files, resumed once and verified a repeat invocation.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--seal", type=Path, default=registry.SEAL)
    args = parser.parse_args()
    test_run(args.folder.resolve(), args.seal)
