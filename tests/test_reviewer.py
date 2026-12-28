"""Check the shipped offline viewer without executing untrusted catalogue strings."""

import base64
import csv
import io
import json
import unittest
from collections import Counter
from zipfile import ZipFile

from katalog.common import ROOT, hashfile, read_rows
from katalog.hub.review import DIRECTORY
from katalog.reviewer.__main__ import HERE, explanations, https, json_block

REVIEW = ROOT / "STOLAR" / "review"


def decode(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


class ReviewerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(REVIEW / "stolar-review.zip") as archive:
            content = archive.read("stolar-review.html")
        start = content.index(b'id="records">') + len(b'id="records">')
        cls.data = json.loads(content[start:content.index(b"</script>", start)])
        cls.groups = cls.data["groups"]
        cls.rows = cls.data["rows"]
        start = content.index(b'id="images">') + len(b'id="images">')
        cls.images = content[start:content.index(b"</script>", start)]

    def test_archive_and_annotated_worksheet(self):
        target = REVIEW / "stolar-review.zip"
        self.assertEqual(target.with_suffix(".zip.sha256").read_text(), hashfile(target) + "  " + target.name + "\n")
        with ZipFile(target) as archive:
            self.assertEqual(set(archive.namelist()),
                             {"stolar-review.html", "dimension-notes.csv", "TERMS.md", "LICENSE", "README.md"})
            self.assertEqual(archive.read("dimension-notes.csv"), explanations())
            self.assertEqual(archive.read("TERMS.md"), (DIRECTORY / "TERMS.md").read_bytes())
            self.assertEqual(archive.read("README.md"), (HERE / "README.md").read_bytes())
            self.assertEqual(archive.read("LICENSE"), (ROOT / "LICENSE").read_bytes())
            page = archive.read("stolar-review.html")
            for name in ("review.js", "style.css"):
                self.assertGreater(page.find((HERE / name).read_bytes()), 0)
        source = (DIRECTORY / "review/dimension-review.csv").read_bytes()
        self.assertEqual((REVIEW / "dimension-notes.csv").read_bytes(), explanations())
        notes = decode(explanations())
        for entry in notes:
            self.assertEqual(entry.pop("flag_explanation"), self.rows[entry["id"]]["flag_explanation"])
        self.assertEqual(notes, decode(source))
        self.assertEqual({a["id"] for a in notes}, set(self.groups["dimensions"]))

    def test_register_values_credits_parts_and_ids(self):
        original = {r["id"]: r for r in read_rows(DIRECTORY / "objects.jsonl")}
        self.assertEqual(self.groups["all"], list(original))
        for key, record in original.items():
            self.assertEqual({k: self.rows[key][k] for k in record}, record)
        self.assertEqual(sum(len(r.get("credits", [])) for r in self.rows.values()), 5803)
        self.assertEqual(sum(len(r.get("checks", [])) for r in self.rows.values()), 7978)
        self.assertEqual(sum(len(r.get("parts", [])) for r in self.rows.values()), 1767)
        shared = [self.rows[k] for k in self.groups["shared"]]
        self.assertEqual(sorted(Counter(r["accession"] for r in shared).values()), [2, 2, 2, 2])
        for row in shared:
            other, = row["related"]
            self.assertNotEqual(row["institution"], self.rows[other]["institution"])
            self.assertEqual(row["accession"], self.rows[other]["accession"])
        self.assertEqual(Counter(self.rows[k]["title_scope"] for k in self.groups["titles"]),
                         {"member": 45, "group": 3})

    def test_withheld_candidates_never_become_register_entries(self):
        keys = self.groups["swedish"]
        self.assertEqual(len(keys), 242)
        outside = set(self.rows) - set(self.groups["all"])
        self.assertEqual(len(outside), 118)
        self.assertTrue(outside.issubset(keys))
        for key in outside:
            self.assertTrue(key.startswith("candidate/"))
            self.assertEqual(self.rows[key]["id"], "")
            self.assertNotEqual(self.rows[key]["swedish"]["status"], "included")
            for field in ("height_cm", "width_cm", "depth_cm", "picture", "model_path"):
                self.assertNotIn(field, self.rows[key])

    def test_images_link_original_models_and_credits(self):
        hashes = dict(line.split("  ", 1)[::-1] for line in (DIRECTORY / "SHA256SUMS").read_text().splitlines())
        models = sorted((r for r in self.rows.values() if r.get("has_3d")), key=lambda r: r["picture"][0])
        self.assertEqual(len(models), 4251)
        offset = 0
        for row in models:
            start, stop = row["picture"]
            self.assertEqual(start, offset)
            view = base64.b64decode(self.images[start:stop], validate=True)
            self.assertEqual(view[8:12], b"WEBP")
            self.assertEqual(hashes[row["model_path"]], row["model_sha256"])
            self.assertTrue(https(row["image_url"]) and https(row["image_rights"]) and row["image_credit"])
            offset = stop
        self.assertEqual(offset, len(self.images))
        self.assertEqual(sum("picture" in r for r in self.rows.values()), 4251)

    def test_data_cannot_break_script_boundary(self):
        data = {"title": "</script><script>window.x=1</script>&曲木"}
        block = json_block(data)
        self.assertNotIn("<", block)
        self.assertEqual(json.loads(block), data)
        for uri in ("javascript:alert(1)", "/local", "https://name@example.com", "data:text/plain,not_a_url"):
            with self.assertRaises(ValueError):
                https(uri)
