"""Wien Museum pages with mixed-language labels and individual photo credits."""

import unittest

from katalog import views, wien
from katalog.catalogue import normalize
from katalog.common import FACTS, read_rows


class WienMuseum(unittest.TestCase):
    def setUp(self):
        self.page = wien.PAGE + "456-sessel-nr-14-modell-ab-1859/"
        self.url = wien.IMAGES + "456/539859_default.webp"
        self.credit = "Foto: Birgit und Peter Kainz, Wien Museum"
        self.html = f"""
            <meta property="og:url" content="{self.page}">
            <h1 class=title>Sessel Nr. 14, Modell ab 1859</h1>
            <figure><img src={self.url} width=992>
            <span data-caption>CC BY 4.0, {self.credit}</span></figure>
            <dt class=a>Inventory number</dt><dd class=b>199612</dd>
            <dt class=a>Artists/Producer</dt><dd class=b>
            <table><tbody><tr><td><a href="?people=p11398">Thonet</a></td>
            <td>realisation</td></tr></tbody></table></dd>
            <dt class=a>Classification</dt><dd class=b>
            <ol><li>utility items</li><li>furnishings</li><li>chair</li></ol></dd>
            <dt class=a>Date</dt><dd class=b><ul><li>around 1860 &ndash; 1870</li></ul></dd>
            <dt class=a>Material</dt><dd class=b><ul><li>wood</li>
            <li><a href="?materials=715505">beech</a></li></ul></dd>
            <dt class=a>Technique</dt><dd class=b><ul><li>bentwood</li></ul></dd>
            <dt class=a>Dimensions</dt><dd class=b><ul><li>Höhe 93 cm</li>
            <li>Breite 41,5 cm</li><li>Tiefe 41,5 cm</li></ul></dd>"""

    def chair(self, html=None):
        return normalize(wien.observation(html or self.html, image_url=self.url))

    def test_after_excludes_the_named_year(self):
        row = self.chair(self.html.replace("around 1860 &ndash; 1870", "after 1875"))
        self.assertEqual((row["dating"], row["date_kind"]), ("after 1875", "lower_bound"))
        self.assertEqual((row["year_from"], row["year_to"]), (1876, None))
        with self.assertRaisesRegex(ValueError, "date"):
            wien.validate(dict(row, year_from=1875))

    def test_public_measurement_names(self):
        row = self.chair()
        row["seat_rail_height_label"] = row.pop("seat_rail_label")
        wien.validate(row)
        with self.assertRaisesRegex(ValueError, "dimensions"):
            wien.validate(dict(row, seat_rail_height_label="inconsistent"))
        with self.assertRaisesRegex(ValueError, "dimensions"):
            wien.validate(dict(row, seat_rail_label=None))

    def test_labels_and_credits(self):
        row = self.chair()
        self.assertEqual(row["id"], "WM-456")
        self.assertEqual(row["accession"], "199612")
        self.assertEqual(row["makers"][0]["authority"], "p11398")
        self.assertEqual(row["material_authorities"], [{"name": "beech", "authority": "715505"}])
        self.assertEqual(row["techniques"], ["bentwood"])
        self.assertEqual(row["image_credit"], self.credit)
        self.assertEqual(row["image_rights"], views.BY)
        self.assertEqual((row["height_cm"], row["width_cm"], row["depth_cm"]), (93, 41.5, 41.5))
        self.assertEqual((row["year_from"], row["year_to"], row["date_kind"]), (1860, 1870, "approximate"))
        owner = self.chair(self.html.replace("realisation", "formerly owned by"))
        self.assertFalse(owner["makers"])
        self.assertEqual(owner["associated_entities"][0]["role"], "formerly owned by")
        self.assertEqual(self.chair(self.html.replace(">Thonet", ">presumably: Thonet"))["makers"][0]["qualifier"],
                         "presumably")

    def test_unlabelled_ambiguous_and_repeated_dimensions(self):
        triple = wien.dimensions(["Höhe×Breite×Tiefe 87,5×39×36 cm"])
        self.assertEqual(triple["height_cm"], 87.5)
        self.assertEqual(triple["depth_cm"], 36)
        seat = wien.dimensions(["Tiefe 44 cm", "Sitzhöhe 48 cm", "Breite 46 cm", "Höhe 90 cm"])
        self.assertEqual((seat["height_cm"], seat["seat_height_cm"]), (90, 48))
        for lines in (["Objektmaß 51×52×34 cm"], ["Breite 49 cm", "Sitzhöhe 48 cm", "Höhe 90 cm"],
                      ["Höhe 52 cm", "Höhe×Breite×Tiefe 90×47×42 cm"],
                      ["Höhe: max. 117,5 cm", "Breite 61 cm", "Tiefe: max. 78,5 cm"],
                      ["Höhe×Breite×Tiefe 89×52×48 cm", "Sitzhöhe 91 cm"]):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                wien.dimensions(lines)

    def test_wrong_object_photo_and_rights(self):
        row = self.chair()
        picture, = views.candidates(row, self.html)
        self.assertTrue(views.matches(row, picture))
        for field, other in (("image_url", self.url.replace("/456/", "/457/")),
                             ("image_rights", views.CC0), ("image_credit", "Wien Museum")):
            self.assertFalse(views.matches(row, {**picture, field: other}))
        for old, new in (("/456/", "/457/"), ("CC BY 4.0", "CC BY-NC 4.0"),
                         ("Foto: ", ""), ("furnishings", "photographs"), ("Tiefe", "Breite")):
            with self.subTest(old=old), self.assertRaises(ValueError):
                self.chair(self.html.replace(old, new))
        with self.assertRaises(ValueError):
            list(views.candidates(row, self.html.replace("199612", "199613")))
        for changes in (dict(width_cm=40), dict(seat_height_cm=43), dict(year_to=1872),
                        dict(image_url=self.url + "?other=1"), dict(record_url=self.page + "a")):
            with self.assertRaises(ValueError):
                wien.validate({**row, **changes})

    def test_reviewed_objects(self):
        rows = {r["id"]: normalize(r) for r in read_rows(FACTS / "observations.jsonl.gz") if r["museum"] == "WM"}
        self.assertEqual(len(rows), 21)
        self.assertEqual(len({row["accession"] for row in rows.values()}), len(rows))
        for row in rows.values():
            wien.validate(row)
            for photo in views.index().get(row["id"], {}).get("images", []):
                self.assertNotEqual(photo["image_url"], row["image_url"])
                self.assertTrue(views.matches(row, photo))
        self.assertEqual(rows["WM-719"]["type_en"], "child's chair")
        self.assertEqual(rows["WM-3829"]["type_en"], "stool")
        self.assertEqual(rows["WM-458"]["seat_height_cm"], 48)
        self.assertIsNone(rows["WM-458"]["year_to"])
        self.assertEqual(rows["WM-458"]["makers"][0]["qualifier"], "presumably")
        for i in range(1015062, 1015066):
            row = rows[f"WM-{i}"]
            self.assertFalse(row["makers"])
            self.assertEqual(row["type_en"], "armchair")
            self.assertIn("Egon Schiele", row["associated_entities"][0]["name"])
