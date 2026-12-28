"""Public photograph, accession and measurement evidence from Mobilier national."""

from unittest import TestCase

from katalog import mobilier as mn, vocabulary
from katalog.catalogue import normalize, reasons
from katalog.index_terms import search_terms


def sample():
    item = {
        "id": 40734, "inventory_id": "GMT-12988-006", "formatted_inventory_id": "GMT 12988/006",
        "denomination": "Chaise à palme et volutes cordiformes",
        "title_or_designation": "Chaise à palme et volutes cordiformes",
        "image": {"license": "pub", "path": "GMT-12988-006_9-2018.jpg", "has_marking": False,
                  "photographer": "Isabelle Bideau", "update_date": "2018", "zetcom_image_id": "308597"},
        "image_url": mn.SITE + "/media/xl/GMT-12988-006_9-2018-image(600x_).jpg",
        "image_sha256": "2" * 64, "acquisition_mode": [], "acquisition_date": "1937-05-20",
        "authors": [{"id": 340, "first_name": "Pierre-Benoît", "last_name": "Marcion",
                     "dates": "(19 février 1769 - 17 mai 1840)"}],
        "materials": [{"id": 27, "name": "Noyer", "mapping_key": "Bois > Noyer", "is_leaf": True},
                      {"id": 1, "name": "Bois"}],
        "product_types": [{"id": 12, "name": "Chaise"}, {"id": 1, "name": "Siège"}],
        "style": {"id": 10, "name": "Empire"}, "production_origin": [],
        "period_name": "Premier Empire (1804-1815)", "period_start_year": 1804, "period_end_year": 1815,
        "height_or_thickness": 0.89, "length_or_diameter": 0.47, "depth_or_width": 0.40,
        "formatted_dimensions": {"dimensions": "89 x 47 x 40 cm", "label": "Dimensions (h × l × L)"},
    }
    return item


def assembled(item):
    row = normalize(mn.record(item))
    row["maker_profiles"] = list(mn.profiles(item))
    return row


class MobilierNational(TestCase):
    def test_chair_and_local_terminology(self):
        row = assembled(sample())
        self.assertFalse(list(reasons(row)))
        mn.validate(row)
        vocabulary.validate(row)
        self.assertEqual(row["maker_profiles"][0]["dates"], "1769 - 1840")
        self.assertEqual(row["accession_year"], 1937)
        self.assertEqual(row["image_credit"], "Isabelle Bideau · Mobilier national · 2018 · Licence Ouverte 2.0")
        self.assertEqual(row["measurement_text"], "Dimensions (h × l × L) · 89 x 47 x 40 cm")
        self.assertEqual((row["height_cm"], row["width_cm"], row["depth_cm"]), (89, 47, 40))
        self.assertEqual(row["material_groups"], ["wood"])
        self.assertIn(("Noyer", "walnut"), {(t["matched_text"], t["label_en"]) for t in search_terms(row)})
        links = {t["label"]: t["authority"] for t in row["term_links"]}
        self.assertEqual((links["Bois"], links["Siège"]), ("material-1", "object_type-1"))

    def test_authors_and_production_workshops(self):
        item = sample()
        item["production_origin"] = {"id": 2, "name": "Manufacture de Beauvais"}
        item["authors"][0]["id"] = 2
        directory = {2: {"id": 2, "first_name": "", "last_name": "Marcion"}}
        writer, shop = mn.profiles(item, directory)
        self.assertEqual(writer["aliases"], ["Marcion"])
        self.assertEqual((writer["authority"], shop["authority"]), ("2", "origin-2"))
        self.assertIn("author_ids%5B%5D=2", writer["url"])
        self.assertIn("production_origin_ids%5B%5D=2", shop["url"])
        row = assembled(item)
        self.assertEqual(row["places"], [])
        self.assertEqual(row["makers"][1]["role"], "Origine de production")
        mn.validate(row)
        row["maker_profiles"][0]["url"] = shop["url"]
        with self.assertRaises(ValueError):
            mn.validate(row)

    def test_strict_per_photo_reuse_and_accession(self):
        for patch in ({"license": "perso"}, {"license": None}, {"has_marking": True},
                      {"path": "GMT-12988-004_9-2018.jpg"}, {"path": "GMT-12988-006_../wrong.jpg"},
                      {"photographer": ""}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                item = sample()
                item["image"].update(patch)
                mn.record(item)
        self.assertEqual(mn.inventory("GME-1234-000"), "GME 1234")
        with self.assertRaises(ValueError):
            mn.record(dict(sample(), formatted_inventory_id="GMT 12988/003"))
        with self.assertRaises(ValueError):
            mn.record(dict(sample(), image_url="https://example.org/other.jpg"))
        row = assembled(sample())
        for field in ("museum_url", "record_url", "image_url", "image_rights", "image_credit"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                mn.validate(dict(row, **{field: "https://example.org/other"}))

    def test_measurements_and_scope(self):
        with self.assertRaises(ValueError):
            mn.record(dict(sample(), depth_or_width=0.47))
        with self.assertRaises(ValueError):
            mn.record(dict(sample(), denomination="Chaise longue"))
        with self.assertRaises(ValueError):
            mn.validate(dict(assembled(sample()), height_cm=87))
        item = sample()
        item["formatted_dimensions"]["label"] = "Autres dimensions"
        with self.assertRaises(ValueError):
            mn.record(item)

    def test_distinct_design_and_production_periods(self):
        item = dict(sample(), denomination="Fauteuil de trône", conception_year_as_text="vers 1801",
                    conception_year=1801, period_start_year=1809)
        row = assembled(item)
        self.assertEqual(row["type_en"], "throne")
        self.assertEqual((row["year_from"], row["year_to"]), (1809, 1815))
        self.assertEqual(row["date_events"][0], dict(label="vers 1801", year_from=1801, year_to=1801,
                                                    qualifier="vers", role="conception"))
        with self.assertRaises(ValueError):
            mn.record(dict(item, conception_year=1811))
        self.assertEqual(assembled(dict(sample(), denomination="Pliant"))["type_en"], "folding chair")

    def test_bibliography_with_wrapped_titles(self):
        refs = mn.bibliography("Dossier d’œuvre\n- Guérinet (Armand), ?, pl. 46\n"
                               "- Une publication,\nParis : Musée, 2020, p. 86, fig. 2bis\n"
                               "Dumonthier. Bois de sièges, tome 1 pl. 53.")
        self.assertEqual([(r["citation"], r["locator"]) for r in refs],
                         [("Une publication, Paris : Musée, 2020", "p. 86, fig. 2bis"),
                          ("Dumonthier. Bois de sièges, tome 1", "pl. 53.")])
