"""Record, credit, date and measurement boundaries in the Museums Victoria sample."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from katalog import context, fetch, victoria, views
from katalog.catalogue import normalize
from katalog.common import FACTS, hashfile, read_rows


class MuseumsVictoria(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {item["id"]: normalize(item) for item in read_rows(FACTS / "observations.jsonl.gz")
                    if item["museum"] == "MV"}

    def setUp(self):
        self.tessa = self.rows["MV-1302145"]
        model = victoria.REVIEW[self.tessa["source_id"]]
        self.record = dict(
            id="items/1302145", recordType="item", type="Object", registrationNumber="HT 15584",
            licence=dict(uri=victoria.BY.rstrip("/")),
            media=[dict(id="media/" + str(n), type="image", sources=["Museums Victoria"],
                        medium=dict(uri=victoria.image_url(n)), licence=dict(uri=victoria.BY),
                        rightsStatement="Copyright Museums Victoria / CC BY", credit=None,
                        creators=list(model["credits"])) for n in model["media"]])

    def test_object_and_date_roles(self):
        self.assertEqual(set(self.rows), {"MV-1302145", "MV-255781", "MV-1211606"})
        for row in self.rows.values():
            victoria.validate(row)
            context.validate(row)
            self.assertEqual(row["materials_source"], "medium")
            self.assertTrue(row["materials"])
            self.assertEqual(row["image_rights"], views.BY)
        self.assertEqual(self.tessa["date_note"], "design_date_only")
        self.assertEqual(self.tessa["year_from"], 1973)
        self.assertEqual(self.tessa["makers"][0]["name"], "Fred Lowen")
        self.assertIn("Designer: Fred Lowan", self.tessa["image_credit"])
        self.assertIn("Photographer: Jennifer McNair", self.tessa["image_credit"])
        chair = self.rows["MV-1211606"]
        self.assertEqual(chair["dating"], "Mar 2006")
        self.assertEqual([p["name"] for p in chair["makers"]], ["Ramler Furniture Pty Ltd"])
        self.assertEqual(chair["associated_entities"][0]["role"], "Commissioned By")
        self.assertEqual(chair["related_objects"][0]["url"], victoria.SITE + "items/1203593")
        painted = self.rows["MV-255781"]
        self.assertEqual(painted["styles"], ["Hindeloopen"])
        self.assertEqual(painted["associated_entities"][0]["kind"], "place")

    def test_public_measurement_names(self):
        row = self.tessa.copy()
        row["seat_rail_height_label"] = row.pop("seat_rail_label")
        victoria.validate(row)
        del row["seat_rail_height_label"]
        with self.assertRaisesRegex(ValueError, "Measurements"):
            victoria.validate(row)

    def test_length_is_an_explicit_interpretation(self):
        self.assertIn("Length", self.tessa["measurement_source"])
        self.assertEqual(self.tessa["width_cm"], 76)
        self.assertEqual(self.tessa["depth_cm"], 80)
        self.assertEqual(self.rows["MV-255781"]["depth_cm"], 46)
        self.assertEqual(self.rows["MV-1211606"]["height_cm"], 81.8)
        self.assertEqual(self.rows["MV-1211606"]["depth_cm"], 47.5)
        for label in ("81 cm (Height), 47 cm (Width)", "81 cm (Height), 47 cm (Width), 22 cm (Width)",
                      "800 mm (Length), 760 mm (Width), 800 mm (Height)", "0 cm (Width), 1 cm (Depth), 1 cm (Height)"):
            with self.subTest(label=label), self.assertRaises(ValueError):
                victoria.dimensions("items/1211606", label)
        with self.assertRaises(ValueError):
            victoria.identify("items/1395766", "HT 21057")
        with self.assertRaises(ValueError):
            victoria.validate(dict(self.tessa, height_cm=76))

    def test_exact_reviewed_jpegs_and_credits(self):
        credits = (FACTS / "museums-victoria" / "README.md").read_text()
        with TemporaryDirectory() as folder:
            for row in self.rows.values():
                for field in ("image_credit", "image_url", "museum_url", "accession", "image_rights"):
                    self.assertIn(row[field], credits)
                self.assertFalse(fetch.museum_photo(None, Path(folder), row, row["image_url"]))
                self.assertEqual(hashfile(Path(folder, "media", row["id"] + ".jpg")), row["image_sha256"])
                with self.assertRaisesRegex(ValueError, "differs"):
                    fetch.museum_photo(None, Path(folder), row, row["image_url"] + "?image=wrong")

    def test_views_and_attribution_are_object_specific(self):
        images = list(views.candidates(self.tessa, self.record))
        self.assertEqual(len(images), 8)
        self.assertEqual(images[0]["image_url"], self.tessa["image_url"])
        for url in (images[1]["image_url"] + "?q=1", victoria.image_url(437332),
                    self.tessa["image_url"].replace("medium", "large")):
            self.assertFalse(views.matches(self.tessa, dict(images[1], image_url=url)))
        links = views.index()[self.tessa["id"]]["images"]
        self.assertEqual([p["image_url"] for p in links], [p["image_url"] for p in images[1:]])
        self.assertTrue(all(views.matches(self.tessa, photo) for photo in links))
        self.assertFalse(views.matches(self.tessa, dict(links[0], image_credit="Museums Victoria")))

    def test_reject_mixed_licences_or_unmatched_images(self):
        for changes in (dict(licence=dict(uri=views.CC0)), dict(registrationNumber="HT 11964"),
                        dict(media=self.record["media"][:-1]), dict(id="items/1211606")):
            with self.assertRaises(ValueError):
                list(views.candidates(self.tessa, dict(self.record, **changes)))
        for changes in (dict(licence=dict(uri=views.CC0)), dict(creators=[]), dict(id="media/481655"),
                        dict(sources=[]), dict(medium=dict(uri=victoria.image_url(437332)))):
            data = deepcopy(self.record)
            data["media"][0].update(changes)
            with self.assertRaises(ValueError):
                list(views.candidates(self.tessa, data))
