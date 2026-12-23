"""Run the archive, transport and recovery checks without network access."""

from copy import deepcopy
import gzip
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest import TestCase, mock
from zipfile import ZipFile

from katalog import distribute, download, publish
from katalog.common import by_id, digest, hashfile, read_rows
from katalog.inputs import read_json
from test_publish import small_release, tree


class Distribution(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / "full"
        self.web = self.root / "web"
        self.web.mkdir()
        self.out = self.root / "release"
        self.dest = self.root / "restored"
        self.hashes = tree(self.folder, small_release())
        self.rows = list(read_rows(self.folder / "catalogue.jsonl"))

    def example(self):
        with mock.patch.object(distribute, "offline_files", return_value=[("index.html", b"fixture")]):
            distribute.archives(self.folder, self.out, self.rows, self.hashes,
                                dict(distribute.split(self.rows)), self.web, {}, True)
        return read_json(self.out / distribute.INDEX)

    def test_catalogue_compression_preserves_the_checked_bytes(self):
        data = (self.folder / "catalogue.jsonl").read_bytes()
        info = distribute.compress_table(self.folder)
        small = (self.folder / "catalogue.jsonl.gz").read_bytes()
        self.assertEqual(gzip.decompress(small), data)
        self.assertEqual(info, dict(catalogue_sha256=digest(data), catalogue_bytes=len(data),
                                    catalogue_gzip_bytes=len(small)))
        with self.assertRaises(FileExistsError):
            distribute.compress_table(self.folder)

    def test_bounded_parts_and_order(self):
        make = lambda k, n: dict(museum=k.split("-")[0], id=k, model_bytes=n)
        records = [make("VA-9", 24), make("VA-11-1", 9), make("CH-2", 6),
                   make("VA-11", 15), make("VA-10", 10), make("CH-1", 5)]
        parts = dict(distribute.split(records, limit=25))
        expected = {"models-CH-01.zip": ["CH-1", "CH-2"], "models-VA-01.zip": ["VA-10", "VA-11"],
                    "models-VA-02.zip": ["VA-11-1"], "models-VA-03.zip": ["VA-9"]}
        self.assertEqual({k: list(by_id(batch)) for k, batch in parts.items()}, expected)
        with self.assertRaises(ValueError):
            list(distribute.split([make("VA-2", 10)], limit=9))
        with self.assertRaises(ValueError):
            list(distribute.split([make("../VA-1", 7)]))

    def test_roundtrip_and_resume(self):
        index = self.example()
        self.assertEqual(index, read_json(self.web / distribute.INDEX))
        self.assertIn("models-CH-01.zip", index["files"])
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            download.recover(index, self.dest, source=self.out)
        for options in (dict(metadata=True), dict(previews=True), dict(ids=["CH-42"]), {}):
            self.assertEqual(download.recover(index, self.dest, source=self.out, pilot=True, **options), 1)
            if options.get("metadata"):
                self.assertFalse((self.dest / "preview").exists())
            if options.get("previews"):
                self.assertFalse((self.dest / "models").exists())
        self.assertEqual(publish.verify(self.dest, minimum=1), (self.hashes, 1))
        with self.assertRaisesRegex(ValueError, "Unknown ID"):
            download.recover(index, self.dest, source=self.out, pilot=True, ids=["CH-2"])
        with self.assertRaisesRegex(ValueError, "Unknown museum"):
            download.recover(index, self.dest, source=self.out, pilot=True, museums=["NO"])
        existing = self.dest / self.rows[0]["model_path"]
        existing.write_bytes(b"local notes")
        with self.assertRaisesRegex(ValueError, "Existing file differs"):
            download.recover(index, self.dest, source=self.out, pilot=True)
        self.assertEqual(existing.read_bytes(), b"local notes")

    def test_damaged_release(self):
        index = self.example()
        for changes in (dict(entries=2), dict(tag="old"), dict(pilot=False)):
            with self.assertRaises(ValueError):
                download.index_files(dict(index, **changes), pilot=True)
        duplicate = deepcopy(index)
        duplicate["files"]["../copy.zip"] = index["files"]["catalogue.zip"]
        with self.assertRaisesRegex(ValueError, "Unexpected attachment"):
            download.index_files(duplicate, pilot=True)
        with self.assertRaisesRegex(ValueError, "manifest digest"):
            download.recover(dict(index, manifest_sha256="b"*64), self.dest, source=self.out, pilot=True)
        path = self.out / "models-CH-01.zip"
        path.write_bytes(path.read_bytes()[:-5])
        with self.assertRaisesRegex(ValueError, "Attachment checksum"):
            download.recover(index, self.dest, source=self.out, pilot=True)
        self.assertFalse((self.dest / "models").exists())

    def test_no_network_when_complete(self):
        index = self.example()
        download.recover(index, self.dest, source=self.out, pilot=True)
        with mock.patch.object(download, "attachment", side_effect=AssertionError("unexpected request")):
            self.assertEqual(download.recover(index, self.dest, pilot=True), 1)
        (self.dest / self.rows[0]["model_path"]).unlink()
        with mock.patch.object(download, "attachment", wraps=download.attachment) as fetch:
            download.recover(index, self.dest, source=self.out, pilot=True)
            self.assertEqual([call.args[0] for call in fetch.call_args_list], ["models-CH-01.zip"])

    def test_standalone_source_kit(self):
        index = self.example()
        client = self.root / "kit"
        package = self.out / distribute.CLIENT
        with ZipFile(package) as zipped:
            zipped.extractall(client)
        self.assertEqual(index, read_json(client / "STOLAR/v2" / distribute.INDEX))
        sums = (self.out / publish.MANIFEST).read_text()
        self.assertIn(f"{hashfile(package)}  {package.name}", sums)
        # Isolate the kit from the development checkout and site packages.
        code = """from katalog.common import DATA
import json, pathlib, sys
from katalog import download, publish
index = json.loads((DATA / download.INDEX).read_bytes())
target, source = map(pathlib.Path, sys.argv[1:])
assert download.recover(index, target, source=source, pilot=True) == 1
assert publish.verify(target, minimum=1)[1] == 1"""
        subprocess.run([sys.executable, "-E", "-S", "-c", code, self.dest, self.out],
                       cwd=client, check=True, capture_output=True)

    def test_deterministic_archives(self):
        files = [("a.txt", b"sample"), ("preview/VA/A.webp", b"payload")]
        paths = [self.root / name for name in ("one.zip", "two.zip")]
        for path in paths:
            self.assertEqual(distribute.zip_files(path, files), {k: digest(v) for k, v in files})
        self.assertEqual(hashfile(paths[0]), hashfile(paths[1]))
        for i, name in enumerate(["a.txt", "../bad", "a/../../b", "/file", "C:/test", "a\\b", "a//b"]):
            with self.assertRaisesRegex(ValueError, "ZIP path"):
                distribute.zip_files(self.root / f"bad{i}.zip", [*files, (name, b"x")])

    def test_redirected_subfolder_and_unexpected_member(self):
        index = self.example()
        self.dest.mkdir()
        (self.dest / "models").symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Unexpected link"):
            download.recover(index, self.dest, source=self.out, pilot=True)
        self.assertFalse((self.root / "CH").exists())
        with ZipFile(self.out / "models-CH-01.zip") as part:
            with self.assertRaisesRegex(ValueError, "Unexpected archive content"):
                download.install(part, self.dest, set(), {}, set(), {})
        for name in ["a/../../b", "/tmp/foo", "a//b", "a\\b", "SHA256SUMS"]:
            data = ("f" * 64 + "  " + name + "\n").encode()
            with self.assertRaises(ValueError):
                download.hashes_from_manifest(data, digest(data))

    def test_failed_transfer_never_installs_partial_file(self):
        target = self.root / "result"
        for bad in [b"", b"x", b"abce", b"abcde"]:
            with self.assertRaises(ValueError):
                download.copy_stream(BytesIO(bad), target, limit=4, size=4, expected_sha256=digest(b"abcd"))
            self.assertFalse(target.exists())
        download.copy_stream(BytesIO(b"abcd"), target, limit=4, size=4, expected_sha256=digest(b"abcd"))
        self.assertEqual(target.read_bytes(), b"abcd")
        self.assertEqual(set(self.root.iterdir()), {target, self.folder, self.web})

    def test_offline_models_and_download_urls(self):
        row = self.rows[0]
        image = self.web / row["preview_path"]
        image.parent.mkdir(parents=True)
        image.write_bytes(b"preview")
        model = self.web / "web" / "CH" / "CH-42.glb"
        model.parent.mkdir(parents=True)
        model.write_bytes(b"glTF")
        for name in (*distribute.TABLES, "catalogue.parquet"):
            (self.web / name).write_bytes(b"table")
        meta = dict(models={"CH-42": dict(sha256=hashfile(model), bytes=4, archive="models-CH-01.zip")},
                    catalogue_sha256="a" * 64)
        assets = dict(distribute.offline_files(self.web, self.rows, meta))
        self.assertIn(b'<script defer src="data.js"></script>', assets["index.html"])
        self.assertTrue(assets["data.js"].startswith(b"window.STOLAR_DATA="))
        self.assertEqual(assets["web/CH/CH-42.js"], b'window.StolarGeometry("CH-42","Z2xURg==");\n')
        self.assertIn("assets/viewer.min.js", assets)
        row.update(type="Stol", type_en="chair", year_from=1900, year_to=1900, maker_status="unrecorded",
                   seat_height_cm=None, weight_kg=None, model_method="TripoSR", makers=[], places=[], culture=None,
                   source_id="42", record_url="https://example.org/42", archived_image_url=None, place_relations=[],
                   materials=["Wood"], techniques=[], keywords=[], credit_line=None, styles=[],
                   object_rights="CC0", object_rights_holders=[], image_url="https://example.org/image")
        for hub in (None, "https://huggingface.co/datasets/sample/stolar-db"):
            api = distribute.api([row], dict(meta, hub=hub))["chairs"][0]
            self.assertEqual(api["glb_sha256"], hashfile(model))
            self.assertEqual(api["model_sha256"], row["model_sha256"])
            self.assertIn("web/CH/CH-42.glb", api["glb_url"])
            self.assertTrue(api["archive_url"].endswith("/models-CH-01.zip"))
            self.assertEqual("full_glb_url" in api, bool(hub))
        row.update(makers=[dict(name="Smith", qualifier="attributed to")],
                   maker_status="named", places=["Paris", "France"],
                   place_relations=[dict(name="Paris", qualifier="possibly")])
        api = distribute.api([row], meta)["chairs"][0]
        self.assertEqual((api["designer"], api["origin"]), ("attributed to Smith", "possibly Paris · France"))
        self.assertEqual(api["record_url"], row["record_url"])
        model.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Changed web"):
            dict(distribute.offline_files(self.web, self.rows, meta))
