"""MKG identity, independent rights, event dates and object-specific crops."""

import unittest
from xml.etree import ElementTree

import numpy as np

from katalog import concordance, hamburg, makers, marks
from katalog.catalogue import normalize
from katalog.common import FACTS, read_rows
from katalog.foreground import isolate
from katalog.index_terms import search_terms


class Hamburg(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r["source_id"]: normalize(r) for r in read_rows(FACTS / "observations.jsonl.gz")
                    if r["museum"] == "MKG"}

    def test_snapshot_and_credits(self):
        self.assertEqual(set(self.rows), set(hamburg.PAGES))
        for row in self.rows.values():
            hamburg.validate(row)
            self.assertEqual(row["styles"], ["Jugendstil"])
            self.assertEqual(row["collections"], ["Moderne"])
            self.assertEqual(len(makers.for_chair(row)), len(row["makers"]))
            self.assertEqual(len(concordance.for_chair(row)), len(row["makers"]))
            self.assertTrue(all(c["authority"].startswith("https://d-nb.info/gnd/") for c in row["makers"]))
        wagner = self.rows["dc00002043"]
        self.assertEqual(wagner["type_en"], "armchair")
        self.assertEqual(wagner["year_from"], 1906)
        self.assertEqual([d["year_from"] for d in wagner["date_events"]], [1904, 1906])
        self.assertEqual([m["role"] for m in wagner["makers"]], ["Entwurf", "Ausführung"])
        self.assertIn("THONET", marks.for_chair(wagner)[0]["text"])
        self.assertIn("Luther & Fellenberg", wagner["image_credit"])
        self.assertEqual(wagner["image_rights"], hamburg.BY)
        self.assertEqual(wagner["object_rights"], "gemeinfrei")
        self.assertIn("Bugholz", wagner["techniques"])
        self.assertEqual(wagner["width_cm"], 55.5)
        with self.assertRaises(ValueError):
            hamburg.validate(dict(wagner, year_from=1904))
        with self.assertRaises(ValueError):
            hamburg.validate(dict(wagner, accession="1992.261"))
        with self.assertRaises(ValueError):
            hamburg.validate(dict(wagner, depth_cm=55.5))

    def test_published_measurements_match_the_source(self):
        for observation in self.rows.values():
            row = observation.copy()
            row["seat_rail_height_label"] = row.pop("seat_rail_label")
            hamburg.validate(row)
            with self.assertRaises(ValueError):
                hamburg.validate(dict(row, seat_rail_height_label="Sitz"))
            with self.assertRaises(ValueError):
                hamburg.validate(dict(row, width_cm=row["width_cm"] + 1))

    def test_terms_use_the_original_german_evidence(self):
        wagner = {s["label_en"]: s["matched_text"] for s in search_terms(self.rows["dc00002043"])}
        self.assertEqual(wagner["beech"], "Buche")
        self.assertEqual(wagner["bending"], "Bugholz")
        self.assertEqual(wagner["plywood"], "Sperrholz")
        self.assertEqual(wagner["Vienna"], "Wien (Stadt)")
        bugatti = {s["label_en"]: s["matched_text"] for s in search_terms(self.rows["dc00002179"])}
        self.assertEqual(bugatti["walnut"], "Nussbaum")
        self.assertEqual(bugatti["Milan"], "Mailand")

    def test_design_is_not_the_production_year(self):
        willow = self.rows["dc00002045"]
        self.assertEqual((willow["dating"], willow["date_note"]), ("1903", "design_date_only"))
        self.assertIn("plant fibre", willow["material_groups"])
        self.assertEqual(marks.for_chair(willow), [])
        bugatti = self.rows["dc00002179"]
        self.assertEqual((bugatti["dating"], bugatti["date_kind"]), ("um 1895", "approximate"))
        self.assertEqual([bugatti[k] for k in ("year_from", "year_to")], [1890, 1900])
        made = self.rows["mkg-e00120899"]
        self.assertEqual(made["date_source"], "MKG · Herstellung")
        self.assertIsNone(made["date_note"])

    def test_secondary_images_and_multiple_measurements_cannot_sneak_in(self):
        text = "Gesamt: Höhe: 93 cm; Breite: 31 cm; Tiefe: 34,5 cm"
        self.assertEqual(hamburg.dimensions(text)["depth_cm"], 34.5)
        for line in (text.replace("Gesamt", "Sitz"), text + " " + text, text.replace("31 cm", "31 mm")):
            with self.assertRaises(ValueError):
                hamburg.dimensions(line)
        example = f"""<resourceSet xmlns:lido="http://www.lido-schema.org">
          <resourceRepresentation lido:type="provided_image">
            <linkResource>http://resources.digicult-museen.net/dam/provided_image/m57d2eaf87a115</linkResource>
          </resourceRepresentation>
          <rightsResource><rightsType><conceptID>{hamburg.BY}</conceptID></rightsType></rightsResource>
        </resourceSet>"""
        with self.assertRaises(ValueError):
            hamburg.photo(ElementTree.fromstring(example))
        free = example.replace(hamburg.BY, hamburg.CC0)
        self.assertEqual(hamburg.photo(ElementTree.fromstring(free))[1], hamburg.CC0)
        for invalid in (free.replace("provided_image", "image_thumbnail"), free.replace("digicult", "other"),
                        free.replace(hamburg.CC0, "https://example.org")):
            with self.assertRaises(ValueError):
                hamburg.photo(ElementTree.fromstring(invalid))

    def test_isolate_one_chair_in_original_source_coordinates(self):
        image = np.zeros((849, 1200, 3), dtype=np.uint8)
        image[:, 458:] = 255
        cut = isolate(image, [1200, 849], [0, 0, 455, 849])
        self.assertEqual(cut.shape, (849, 455, 3))
        self.assertFalse(cut.any())
        self.assertTrue(image.any())
        for size, box in [([849, 1200], [0, 0, 455, 849]), ([1200, 849], [-1, 0, 455, 849]),
                          ([1200, 849], [455, 0, 455, 849]), ([1200, 849], [0, 0, 455.0, 849])]:
            with self.assertRaises(ValueError):
                isolate(image, size, box)
