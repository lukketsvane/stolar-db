"""The old catalogue is preserved, including entries outside the new edition."""

from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unicodedata
import unittest
from urllib.parse import unquote

from katalog.archive import PAGE_ROOT, crosswalk, originals, pages
from katalog.common import ROOT, csv_rows
from katalog.inputs import select_snapshot
from katalog.makers import for_chair


class Archive(unittest.TestCase):
    def test_named_v1_makers_are_still_credited(self):
        """Compare names within the same museum object, including known aliases."""
        def words(label):
            # The earlier export mixes surname-first and given-name-first forms.
            return sorted(re.findall(r"\w+", unicodedata.normalize("NFC", label).casefold()))

        rows, _ = select_snapshot()
        for legacy in csv_rows(ROOT / "STOLAR" / "STOLAR.csv"):
            key, label = legacy["Objekt-ID"], legacy["Produsent"].strip()
            if key not in rows or label.casefold() in {"", "unknown", "ukjend", "ukjent", "ikkje registrert"}:
                continue
            with self.subTest(id=key, name=label):
                names = [credit["name"] for credit in rows[key]["makers"]]
                self.assertTrue(names)
                for person in for_chair(rows[key]):
                    names.extend([person["name"], *person["aliases"]])
                if key == "O372071" and label == "Baresel-Bofinger":
                    label = "Rudolf Baresel-Bofinger"
                self.assertIn(words(label), [words(name) for name in names])

    def test_all_pages_identified_by_object_id(self):
        linked = originals()
        self.assertEqual(len(linked), 2048)
        self.assertEqual(len({item["legacy_page_url"] for item in linked.values()}), len(linked))
        for key, item in linked.items():
            url = item["legacy_page_url"]
            self.assertTrue(url.startswith(PAGE_ROOT))
            self.assertNotRegex(url, r"[\s?#]")
            name = unquote(url.removeprefix(PAGE_ROOT))
            self.assertIn(f"Objekt-ID: {key}", (ROOT / "STOLAR" / "pages" / name).read_text(encoding="utf-8"))

    def test_missing_conflicting_or_duplicate_page_fails(self):
        old = {"O1": {"museum_url": "https://example.org/O1"}}
        with TemporaryDirectory() as folder:
            path = Path(folder)
            with self.assertRaisesRegex(ValueError, "cover"):
                pages(path, old)
            page = path / "Stol #1?.md"
            text = "Objekt-ID: O1\nNasjonalmuseet: https://example.org/O1/\n"
            page.write_text(text.replace("org/O1", "org/O2"))
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                pages(path, old)
            page.write_text(text)
            self.assertEqual(pages(path, old)["O1"]["legacy_page_url"], PAGE_ROOT + "Stol%20%231%3F.md")
            (path / "Copy.md").write_text(text)
            with self.assertRaisesRegex(ValueError, "repeated"):
                pages(path, old)

    def test_every_archive_outcome_is_explicit(self):
        old = {key: dict(museum_url=f"https://example.org/{key}", legacy_page_url=PAGE_ROOT + key + ".md")
               for key in ("O1", "O2", "O3")}
        rows = [dict(id="O1", **old["O1"], model_path="models/VA/O1.glb", model_method="TripoSR")]
        report = dict(source_exclusions={"O2": ["missing_depth_cm", "missing_date"]},
                      model_and_photo_exclusions={"O3": ["same_photo_variant:O1"]}, pending={})
        result = crosswalk(old, rows, report)
        self.assertEqual([entry["status"] for entry in result],
                         ["included", "source_exclusion", "model_or_photo_exclusion"])
        self.assertEqual([entry["model_path"] for entry in result], ["models/VA/O1.glb", "", ""])
        self.assertEqual([entry["reasons"] for entry in result],
                         ["", "missing_depth_cm|missing_date", "same_photo_variant:O1"])
        with self.assertRaisesRegex(ValueError, "identity"):
            crosswalk(old, [dict(rows[0], legacy_page_url=old["O3"]["legacy_page_url"])], report)
        with self.assertRaisesRegex(ValueError, "conflicting"):
            crosswalk(old, [], report)
        with self.assertRaisesRegex(ValueError, "conflicting"):
            crosswalk(old, rows, dict(report, source_exclusions={"O1": ["outside_scope"]}))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            crosswalk(old, rows, dict(report, pending={"O1": "missing_model"}))
        with self.assertRaisesRegex(ValueError, "invalid"):
            crosswalk(old, rows, dict(report, source_exclusions={"O2": ["=fake_reason"]}))
