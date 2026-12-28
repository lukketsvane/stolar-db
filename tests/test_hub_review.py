"""Check the edition crosswalk and the small tables that support manual review."""

import csv
import io
import unittest
from collections import Counter
from importlib.util import find_spec

from katalog.hub import catalogue, gallery, review


def decode(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = review.reports()
        cls.changes = decode(cls.data["changes.csv"])
        cls.flags = decode(cls.data["dimension-review.csv"])
        cls.institutions = decode(cls.data["coverage.csv"])

    def test_downloads_are_reproducible(self):
        for name, content in self.data.items():
            with self.subTest(name=name):
                self.assertEqual(content, (review.DIRECTORY / "review" / name).read_bytes())

    @unittest.skipUnless(find_spec("pyarrow"), "Checking the gallery requires PyArrow")
    def test_gallery_uses_exact_published_views_previews_and_photo_credits(self):
        directory = review.DIRECTORY / "review" / "models"
        files = gallery.files()
        self.assertEqual(set(files), {p.name for p in directory.iterdir()})
        self.assertEqual(len(files), 25)
        self.assertEqual(files["README.md"].count(b"Source photograph credited to"), 12)
        self.assertEqual(files["README.md"].count("Front · Side · Back".encode()), 12)
        self.assertEqual(files["README.md"].count(b"Front, side and back of "), 12)
        self.assertEqual(files["README.md"].count(b"CC BY 4.0"), 3)
        for name, data in files.items():
            self.assertEqual((directory / name).read_bytes(), data)
            if name.endswith(".webp"):
                self.assertEqual(data[8:12], b"WEBP")

    def test_each_edition_reconciles_with_the_change_log(self):
        self.assertEqual(len({r["id"] for r in self.changes}), 7172)
        self.assertEqual(Counter(r["change"] for r in self.changes),
                         dict(retained=4235, added_catalogue_only=2919, added_with_model=12,
                              seat_height_added=4, excluded_part_dimensions=2))
        self.assertEqual({r["id"] for r in self.changes if r["in_2_3"] == "false"}, catalogue.PART_ONLY)
        self.assertEqual(sum(r["in_2_0"] == "true" for r in self.changes), 4241)
        self.assertEqual(sum(r["in_2_1"] == "true" for r in self.changes), 6483)
        self.assertEqual(sum(r["in_2_2"] == "true" for r in self.changes), 7046)
        self.assertEqual(sum(r["in_2_3"] == "true" for r in self.changes), 7170)
        self.assertEqual({r["id"]: float(r["seat_height_2_2_cm"]) for r in self.changes
                          if r["change"] == "seat_height_added" and not r["seat_height_2_0_cm"]},
                         {f"FI-vantaa.esine-705-{k}": value for k, value in enumerate((43, 43.5, 42.5, 41.5), 49)})

    def test_changes_since_the_previous_release(self):
        self.assertEqual(Counter(r["change_since_2_1"] for r in self.changes),
                         dict(retained=6478, added_catalogue_only=563, model_added=3,
                              seat_height_added=2, previously_excluded=2, not_yet_present=124))
        self.assertEqual({r["id"]: float(r["seat_height_2_2_cm"]) for r in self.changes
                          if r["change_since_2_1"] == "seat_height_added" and not r["seat_height_2_1_cm"]},
                         {"MOMA-1981": 96.2, "MET-484197": 36.8})
        self.assertEqual(sum(r["has_3d_2_1"] == "true" for r in self.changes), 4248)
        self.assertEqual(sum(r["has_3d_2_2"] == "true" for r in self.changes), 4251)
        self.assertEqual(Counter(r["change_since_2_2"] for r in self.changes),
                         dict(retained=6998, added_catalogue_only=124, title_scope_updated=48,
                              previously_excluded=2))
        changes = [r for r in self.changes if r["change_since_2_2"] == "title_scope_updated"]
        self.assertEqual(Counter(r["title_scope_2_3"] for r in changes), dict(member=45, group=3))
        self.assertTrue(all(r["title_scope_2_2"] == "unmarked" for r in changes))
        self.assertTrue(all(r["has_3d_2_2"] == r["has_3d_2_3"] and r["origin_2_2"] == r["origin_2_3"]
                            for r in self.changes if r["in_2_2"] == "true"))
        with self.assertRaisesRegex(ValueError, "Unaccounted"):
            review.edition_22({}, {})
        with self.assertRaisesRegex(ValueError, "Unaccounted"):
            review.prior_edition({}, {})

    def test_coverage_sums_count_records_once(self):
        self.assertEqual(len({r["institution"] for r in self.institutions}), 88)
        totals = Counter()
        for row in self.institutions:
            n = {k: int(v) for k, v in row.items() if k != "institution"}
            self.assertEqual(n["records_2_3"], n["records_2_0"] + n["added"] - n["excluded"])
            self.assertGreaterEqual(n["records_2_3"], n["records_2_2"])
            self.assertGreaterEqual(n["records_2_2"], n["records_2_1"])
            self.assertEqual(n["records_2_3"], n["models"] + n["catalogue_only"])
            totals.update(n)
        self.assertEqual(totals, dict(records_2_0=4241, records_2_1=6483, records_2_2=7046, records_2_3=7170,
                                      added=2931, excluded=2,
                                      models=4251, catalogue_only=2919, with_credit=3665, with_seat_height=756,
                                      with_axis_checks=2660, dimension_review=13))

    def test_discrepancies_preserve_values_and_order(self):
        self.assertEqual(len(self.flags), 18)
        self.assertEqual(len({r["id"] for r in self.flags}), 13)
        self.assertTrue(all(r["measurement_text"] and r["museum_url"] and r["status"] != "consistent"
                            for r in self.flags))
        depth, = [r for r in self.flags if r["id"] == "MET-1732"]
        self.assertEqual((depth["printed_cm"], depth["catalogue_cm"]), ("40.0", "36.2"))
        self.assertEqual([r["axis"] for r in self.flags if r["id"] == "MET-822455"], ["width", "height"])

    def test_missing_and_changed_assets_fail_closed(self):
        old = {k: {} for k in catalogue.PART_ONLY}
        with self.assertRaisesRegex(ValueError, "exclusions"):
            list(review.changes({}, {}, {}, {}, {}))
        old["A"] = dict(model_sha256="a", preview_sha256="b")
        new = {"A": dict(model_path="p", preview_path="q")}
        with self.assertRaisesRegex(ValueError, "model or preview"):
            list(review.changes(old, new, {"p": "a", "q": "different"}, {}, {}))

    def test_missing_axes_and_unsafe_export_fail(self):
        with self.assertRaisesRegex(ValueError, "Missing dimension"):
            list(review.flagged({"X": {"dimension_status": "unit_conflict"}}, []))
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            review.encode([{"id": "X", "title": " =1+2"}])
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            review.encode([{"id": "X"}, {"title": "Y"}])
