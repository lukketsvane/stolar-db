"""Run the archive, transport and recovery checks without network access."""

from copy import deepcopy
import functools
import gzip
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest import TestCase, mock
from zipfile import ZipFile

from katalog import distribute, download, guide, notebooks, publish
from katalog.common import by_id, digest, hashfile, read_rows, write_rows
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

    def mask_fixture(self):
        row = self.rows[0]
        mask = self.web / distribute.projections.path(row)
        mask.parent.mkdir(parents=True)
        mask.write_bytes(b"mask")
        return mask

    def example(self):
        mask = self.mask_fixture()
        (self.web / "TERMS.md").write_bytes(b"terms")
        info = dict(models={"CH-42": dict(silhouettes_sha256=hashfile(mask))})
        with (mock.patch.object(distribute, "offline_files", return_value=[("index.html", b"fixture")]),
              mock.patch.object(distribute.portable, "render", return_value=b"compact")):
            distribute.archives(self.folder, self.out, self.rows, self.hashes,
                                dict(distribute.split(self.rows)), self.web, info, True)
        return read_json(self.out / distribute.INDEX)

    def test_standalone_silhouettes_retain_scale_credits_and_checksums(self):
        import csv

        index = self.example()
        name = "silhouettes.zip"
        self.assertEqual(index["files"][name]["entries"], 1)
        with ZipFile(self.out / name) as archive:
            raw = archive.read("silhouettes.csv").decode("utf-8-sig")
            row, = csv.DictReader(raw.splitlines())
            self.assertEqual(row["file"], "silhouettes/CH/CH-42.png")
            self.assertEqual(row["silhouettes_sha256"], digest(archive.read(row["file"])))
            self.assertEqual(row["image_credit"], self.rows[0]["image_credit"])
            self.assertEqual(row["projection_pixel_mm"], "3.101265823")
            self.assertEqual(archive.read("TERMS.md"), b"terms")
            self.assertIn(b"316 samples", archive.read("README.md"))

    def test_source_download_guide(self):
        index = self.example()
        (self.web / "catalogue.jsonl").write_bytes((self.folder / "catalogue.jsonl").read_bytes())
        with self.assertRaisesRegex(ValueError, "different dataset"):
            guide.write(self.web, index, self.rows)
        index["pilot"] = False
        guide.write(self.web, index, self.rows)
        page = (self.web / "README.md").read_text()
        self.assertIn("models/CH/CH-42.glb", page)
        self.assertIn(guide.DOWNLOAD + "models-CH-01.zip", page)
        self.assertIn(guide.GALLERY, page)
        self.assertIn(guide.DOWNLOAD + "stolar-compact.zip", page)
        self.assertIn(guide.DOWNLOAD + "gallery.sha256", page)
        self.assertIn(guide.RAW + "catalogue.parquet", page)
        self.assertIn('load_dataset("parquet", data_files=url, split="train")', page)
        self.assertNotIn("huggingface.co", page)
        index["files"]["models-CH-02.zip"] = index["files"].pop("models-CH-01.zip")
        with self.assertRaisesRegex(ValueError, "Incomplete model archives"):
            guide.partition_table(index)

    def test_catalogue_compression_preserves_the_checked_bytes(self):
        data = (self.folder / "catalogue.jsonl").read_bytes()
        info = distribute.compress_table(self.folder)
        small = (self.folder / "catalogue.jsonl.gz").read_bytes()
        self.assertEqual(gzip.decompress(small), data)
        self.assertEqual(info, dict(catalogue_sha256=digest(data), catalogue_bytes=len(data),
                                    catalogue_gzip_bytes=len(small)))
        with self.assertRaises(FileExistsError):
            distribute.compress_table(self.folder)

    def test_notebooks_pin_tools_and_do_not_publish_on_run_all(self):
        index = self.example()
        kit = self.out / distribute.CLIENT
        notebooks.write(self.web, kit, self.rows)
        for name in (notebooks.EXPLORE, notebooks.PUBLISH):
            notebook = read_json(self.web / name)
            self.assertEqual(notebook["nbformat"], 4)
            cells = notebook["cells"]
            self.assertEqual(len({c["id"] for c in cells}), len(cells))
            code = {}
            for cell in cells:
                if cell["cell_type"] == "code":
                    self.assertEqual(cell["outputs"], [])
                    code[cell["id"]] = compile("".join(cell["source"]), name, "exec")
            with mock.patch("urllib.request.urlopen", return_value=BytesIO(b"wrong kit")):
                with self.assertRaisesRegex(ValueError, "do not match"):
                    exec(code["download-tools"], {})
            scope = {}
            scratch = self.root / (name + "-work")
            with (mock.patch("urllib.request.urlopen", return_value=BytesIO(kit.read_bytes())) as request,
                  mock.patch("tempfile.mkdtemp", return_value=str(scratch)), mock.patch("builtins.print")):
                exec(code["download-tools"], scope)
                self.assertEqual(request.call_args.args[0].full_url, guide.DOWNLOAD + kit.name)
                self.assertEqual(read_json(scope["client"] / "STOLAR/v2" / distribute.INDEX), index)
            if name == notebooks.PUBLISH:
                with (mock.patch("subprocess.run") as run, mock.patch("getpass.getpass") as prompt,
                      mock.patch("builtins.print")):
                    exec(code["send"], scope)
                    run.assert_not_called()
                    prompt.assert_not_called()
                    public = "".join(cells[-1]["source"]).replace('action = ""', 'action = "public"')
                    prompt.return_value = "dummy credential"
                    exec(public, scope)
                    self.assertEqual(run.call_count, 2)
                    self.assertEqual(run.call_args.args[0][-1], "--public")
                    self.assertNotIn(prompt.return_value, str(run.call_args.args[0]))
                    self.assertEqual(run.call_args.kwargs["env"]["HF_TOKEN"], prompt.return_value)
                    self.assertNotIn("token", scope)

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

    def test_gallery_selection_is_bound_to_the_release(self):
        index = self.example()
        filename = self.root / "stolar.jsonl"
        row = self.rows[0]
        write_rows(filename, [row])
        self.assertEqual(download.selection_ids(filename, by_id(self.rows)), {"CH-42"})
        get = functools.partial(download.recover, index, self.dest, source=self.out, pilot=True, selection=filename)
        with self.assertRaisesRegex(ValueError, "selection alone"):
            get(metadata=True)
        with self.assertRaisesRegex(ValueError, "selection alone"):
            get(ids=["CH-42"])
        self.assertEqual(get(previews=True), 1)
        self.assertFalse((self.dest / "models").exists())
        for items, error in [
            ([], "Empty gallery"), ([row, row], "Repeated ID"), ([dict(row, id="CH-17")], "Unknown ID"),
            ([dict(row, model_path="../file.glb")], "differs"), ([dict(row, model_sha256="0"*64)], "differs"),
        ]:
            write_rows(filename, items)
            with self.assertRaisesRegex(ValueError, error):
                get()
        filename.write_text("id,title\n", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "Invalid gallery JSONL"):
            get()
        self.assertFalse((self.dest / "models").exists())
        write_rows(filename, [row])
        self.assertEqual(get(), 1)
        self.assertEqual(publish.verify(self.dest, minimum=1), (self.hashes, 1))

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

    def test_single_file_ranges_and_whole_file_fallback(self):
        for kind, suffix in [("previews", "webp"), ("models", "glb")]:
            name = "previews.zip" if kind == "previews" else "models-CH-01.zip"
            members = {f"CH-{i}.{suffix}": bytes([i]) * 2300 for i in range(4)}
            archive = self.root / name
            hashes = distribute.zip_files(archive, members.items())
            offsets = distribute.member_ranges(archive, kind, hashes)
            binary = archive.read_bytes()
            files = {name: dict(kind=kind, ranges=offsets, bytes=len(binary), sha256=digest(binary))}
            sizes = {k: len(v) for k, v in members.items()}
            selected = f"CH-2.{suffix}"
            lo, hi = offsets[2]

            def reply(data, status=206, low=lo):
                result = BytesIO(data)
                result.status = status
                result.geturl = lambda: "https://example.org/files/download"
                result.headers = {"Content-Range": f"bytes {low}-{hi - 1}/{len(binary)}"}
                return result

            def get(dest, replies):
                dest.mkdir(exist_ok=True)
                with mock.patch.object(download, "urlopen", side_effect=replies) as request:
                    download.assets(name, files, None, dest, set(members), hashes, {selected}, sizes)
                self.assertEqual([p.name for p in dest.iterdir()], [selected])
                self.assertEqual((dest / selected).read_bytes(), members[selected])
                self.assertEqual(request.call_args_list[0].args[0].get_header("Range"), f"bytes={lo}-{hi - 1}")
                self.assertEqual(len(replies), request.call_count)

            get(self.root / kind, [reply(binary[lo:hi])])
            get(self.root / (kind + "-fallback"), [reply(b"", 200), reply(binary, 200)])
            for bad in [reply(binary[lo:hi], low=lo + 1), reply(binary[lo:hi - 1]),
                        reply(bytes(hi - lo)), reply(binary[lo:hi + 1])]:
                with self.assertRaises(ValueError):
                    get(self.dest, [bad])
                self.assertEqual(list(self.dest.iterdir()), [])
            with self.assertRaises(ValueError):
                download.range_payload(binary[lo:hi], kind, sizes[selected] - 1)

    @mock.patch.object(download.time, "sleep")
    def test_transient_transfer_retries_only(self, sleep):
        busy = download.HTTPError("https://example.org", 503, "Busy", {"Retry-After": "7"}, BytesIO())
        fetch = mock.Mock(side_effect=[busy, download.URLError(TimeoutError()), True])
        self.assertTrue(download.transfer("test.zip", fetch))
        self.assertEqual(sleep.call_args_list, [mock.call(7), mock.call(2)])
        sleep.reset_mock()
        fetch = mock.Mock(side_effect=ConnectionResetError())
        with self.assertRaises(ConnectionResetError):
            download.transfer("test.zip", fetch)
        self.assertEqual(fetch.call_count, 4)
        self.assertEqual(sleep.call_count, 3)
        for exc in (download.HTTPError("https://example.org", 403, "Denied", {}, BytesIO()),
                    download.HTTPError("https://example.org", 429, "Slow", {"Retry-After":"90"}, BytesIO()),
                    ValueError("Wrong checksum"), download.URLError("Untrusted issuer")):
            fetch = mock.Mock(side_effect=exc)
            with self.assertRaises(type(exc)):
                download.transfer("test.zip", fetch)
            fetch.assert_called_once_with()

    def test_invalid_zip_ranges(self):
        index = self.example()
        info = index["files"]["previews.zip"]
        for ranges in ([], [[True, 2]], [[0, 1]], [[1, 1]], [[1, info["bytes"] + 1]], [[1.0, 2]]):
            info["ranges"] = ranges
            with self.assertRaisesRegex(ValueError, "range"):
                download.index_files(index, pilot=True)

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

    def test_git_distribution_links_and_member_checksums(self):
        index = self.example()
        self.assertEqual(index["gallery_files"], 1)
        self.assertEqual(index["gallery_url"], guide.GALLERY)
        self.assertEqual(guide.DOWNLOAD, download.DOWNLOAD)
        self.assertIn("/stolar-v2.0.0-files/", download.DOWNLOAD)
        self.assertIn("stolar-v2.0.0-gallery.zip", guide.GALLERY)
        with ZipFile(self.out / "stolar-compact.zip") as compact:
            self.assertEqual(compact.namelist(), ["stolar.html"])
            self.assertEqual(compact.read("stolar.html"), b"compact")
        with ZipFile(self.out / "stolar-offline.zip") as gallery:
            sums = (self.out / "gallery.sha256").read_text().splitlines()
            self.assertEqual(sums, [digest(gallery.read("index.html")) + "  index.html"])
        files = {s[66:] for s in (self.out / "SHA256SUMS").read_text().splitlines()}
        self.assertIn("gallery.sha256", files)
        self.assertNotIn("stolar-offline.zip", files)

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
        mask = self.mask_fixture()
        meta = dict(models={"CH-42": dict(sha256=hashfile(model), bytes=4, archive="models-CH-01.zip",
                                         silhouettes_sha256=hashfile(mask))},
                    catalogue_sha256="a" * 64)
        assets = dict(distribute.offline_files(self.web, self.rows, meta))
        self.assertIn(b'<script defer src="data.js"></script>', assets["index.html"])
        self.assertTrue(assets["data.js"].startswith(b"window.STOLAR_DATA="))
        self.assertEqual(assets["web/CH/CH-42.js"], b'window.StolarGeometry("CH-42","Z2xURg==");\n')
        self.assertEqual(assets["silhouettes/CH/CH-42.png"], mask)
        self.assertIn("assets/viewer.min.js", assets)
        self.assertIn("assets/selection.min.js", assets)
        self.assertIn("assets/fflate-LICENSE.txt", assets)
        row.update(type="Stol", type_en="chair", type_terms=[], year_from=1900, year_to=1900, maker_status="unrecorded",
                   **{key + suffix: None for key in distribute.SEATS for suffix in ("_cm", "_label")},
                   weight_kg=None, weight_label=None,
                   measurement_source="Met · dimensions", measurement_text="Height 86 cm",
                   dimension_readings=[], legacy_seat_height_cm=None, dimension_checks=[], catalogue_groups=[], marks=[],
                   photo_palette=[dict(hex="#000000", family="black", share_pct=100)], model_method="TripoSR", makers=[], places=[], culture=None,
                   source_id="42", record_url="https://example.org/42", archived_image_url=None, legacy_page_url=None,
                   place_relations=[],
                   materials=["Wood"], techniques=[], keywords=[], credit_line="Gift of Smith", styles=[],
                   accession_year=1957, acquisition_method="gift", acquisition_statement=None,
                   object_rights="CC0", object_rights_holders=[], image_url="https://example.org/image")
        row.update(seat_depth_cm=36.5, seat_depth_label="Depth 36.5 cm of seat")
        for hub in (None, "https://huggingface.co/datasets/sample/stolar-db"):
            api = distribute.api([row], dict(meta, hub=hub))["chairs"][0]
            self.assertTrue(api["silhouettes_url"].endswith("silhouettes/CH/CH-42.png"))
            self.assertEqual(api["silhouettes_sha256"], hashfile(mask))
            self.assertEqual(api["top_projection_cm2"], row["top_projection_cm2"])
            self.assertEqual(api["glb_sha256"], hashfile(model))
            self.assertEqual(api["model_sha256"], row["model_sha256"])
            self.assertEqual(api["acquisition"], row["credit_line"])
            for field in ("dimension_checks", "dimension_readings", "legacy_seat_height_cm", "measurement_text",
                          "accession_year", "acquisition_method", "acquisition_statement"):
                self.assertEqual(api[field], row[field])
            self.assertEqual(api["type_terms"], row["type_terms"])
            self.assertEqual(api["seat_depth_cm"], 36.5)
            self.assertEqual(api["seat_depth_label"], "Depth 36.5 cm of seat")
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
