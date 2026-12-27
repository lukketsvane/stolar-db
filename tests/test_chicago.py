"""Checks for the artwork, Commons file and reconstruction inputs."""

import unittest
from pathlib import Path
from unittest.mock import Mock

from katalog import chicago, marks, vocabulary
from katalog.catalogue import normalize
from katalog.common import FACTS, museum_attribution, read_rows
from katalog.fetch import museum_photo
from katalog.unit_pairs import compare


class ChicagoTests(unittest.TestCase):
    def setUp(self):
        self.sources = chicago.snapshot()
        self.side = self.sources["7716"]
        self.chair = self.sources["183077"]

    def test_reproduce_source_records_and_credits(self):
        facts = {r["id"]: r for r in read_rows(FACTS / "observations.jsonl.gz") if r["museum"] == "AIC"}
        self.assertEqual(set(facts), {"AIC-7716", "AIC-183077"})
        terms = set()
        for key, pair in self.sources.items():
            self.assertNotIn("description", pair["artwork"])
            source = chicago.observation(**pair)
            self.assertEqual(source, facts["AIC-" + key])
            row = normalize(source)
            row["marks"] = marks.for_chair(row)
            chicago.validate(row)
            vocabulary.validate(row)
            terms.update(t["authority"] for t in row["term_links"])
            credit = museum_attribution(row)
            for label in (pair["commons"]["credit"], pair["commons"]["source"],
                          row["accession"], "3D interpretation"):
                self.assertIn(label, credit)
        self.assertEqual(len(terms), 22)

    def test_cultural_attribution_and_dimensions(self):
        row = normalize(chicago.observation(**self.chair))
        self.assertEqual(row["culture"], "Swahili")
        self.assertEqual(row["places"], ["Lamu", "Kenya"])
        self.assertEqual(row["makers"], [])
        self.assertEqual([row["year_from"], row["year_to"], row["accession_year"]], [1801, 1900, 2004])
        self.assertEqual(len(row["bibliography"]), 4)
        self.assertEqual(row["height_cm"], 125.7)
        self.assertEqual(row["image_rights"], chicago.CC0)
        self.assertEqual([c["status"] for c in compare(row)], ["consistent"] * 3)
        self.assertEqual(marks.for_chair(row), [])

    def test_american_chair_preserves_inscription_and_discrepancy(self):
        row = normalize(chicago.observation(**self.side))
        self.assertEqual(row["maker_status"], "unidentified")
        self.assertEqual(row["makers"], [])
        self.assertEqual(row["image_rights"], chicago.BY)
        self.assertEqual(marks.for_chair(row)[0]["text"], 'Incised Roman numerals on front seat rail: "IIII"')
        self.assertEqual(row["accession_year"], 1958)
        self.assertEqual(len(row["bibliography"]), 2)
        self.assertEqual(row["depth_cm"], 49)
        self.assertEqual(compare(row)[2], dict(axis="depth", inches_text="19 5/8", printed_cm=49,
                                               converted_cm=49.848, status="unit_conflict"))
        changed = dict(self.side["artwork"], provenance_text="Bought in 1958.")
        self.assertIsNone(chicago.observation(changed, self.side["commons"])["accession_year"])

    def test_reject_copied_photo_or_unsupported_record(self):
        art = self.side["artwork"]
        photo = self.side["commons"]
        for field in ("pageid", "revision", "thumbnail", "source", "accession", "record", "credit", "license"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                chicago.observation(art, {**photo, field: self.chair["commons"][field]})
        for change in (dict(is_public_domain=False), dict(license_links=[]), dict(artist_title="New artist"),
                       dict(dimensions_detail=self.chair["artwork"]["dimensions_detail"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                chicago.observation({**art, **change}, photo)
        row = normalize(chicago.observation(**self.side))
        for field in ("image_url", "image_credit", "image_rights", "image_sha256", "accession", "term_links"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                chicago.validate({**row, field: None})
        session = Mock()
        with self.assertRaises(ValueError):
            museum_photo(session, Path("."), row, self.chair["commons"]["thumbnail"])
        session.get.assert_not_called()
