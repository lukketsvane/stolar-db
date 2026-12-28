import unittest

from katalog.catalogue import normalize, reasons
from katalog.measurements import mia_dimensions
from katalog.mia import makers, observation
from katalog.sources import PDM


class Minneapolis(unittest.TestCase):
    sample = dict(id=12623, accession_number="17.59", title="Side chair", medium="Pear wood",
                  classification="Furniture", object_name="Side chair", country="Italy", artist="Italy",
                  dimension="45 3/4 x 23 1/2 x 22 in. (116.21 x 59.69 x 55.88 cm)",
                  role="Artist", dated="18th century", image="valid", rights_type="Public Domain",
                  public_access=1, Rights_Image_Display="Full", mtime="2026-10-16T00:00:41.778Z")

    def test_record(self):
        rec = normalize(dict(observation(self.sample), image_sha256="a" * 64))
        self.assertEqual(list(reasons(rec)), [])
        self.assertEqual(rec["id"], "MIA-12623")
        self.assertEqual(rec["institution"], "Minneapolis Institute of Art")
        self.assertEqual(rec["places"], ["Italy"])
        self.assertEqual(rec["makers"], [])
        self.assertEqual((rec["year_from"], rec["year_to"]), (1701, 1800))
        self.assertEqual(rec["record_modified"], "2026-10-16")
        self.assertEqual(rec["image_url"], "https://2.api.artsmia.org/800/12623.jpg")
        self.assertEqual(rec["image_rights"], PDM)
        self.assertEqual(rec["height_cm"], 116.21)
        self.assertEqual(rec["width_cm"], 59.69)
        self.assertEqual(rec["depth_cm"], 55.88)

    def test_permissions(self):
        for case in [dict(rights_type="No Known Copyright"), dict(restricted=1), dict(image="invalid"),
                     dict(public_access=None), dict(Rights_Image_Display="Thumbnail"),
                     dict(image_copyright="Named photographer"), dict(classification="Prints")]:
            with self.subTest(case=case), self.assertRaises(ValueError):
                observation({**self.sample, **case})

    def test_parts_and_contradictions(self):
        self.assertEqual(mia_dimensions("H.35-1/4 x W.20 x D.19 in.")["height_cm"], 89.535)
        self.assertEqual(mia_dimensions("41 × 31 11/16 × 27 1/2 in. (104.1 × 80.5 × 69.9 cm)\n"
                                        "32 × 20 × 1 in. (81.3 × 50.8 × 2.5 cm) (object part)")["depth_cm"], 69.9)
        for text in ["16 x 12 1/2 in. (40.6 x 31.75 cm)", "35 x 19 1/4 x 19 in. (48.9 cm)",
                     "36-3/4 x 19 x 18", "35 x 20 x 20 in. (98 x 51 x 51 cm)",
                     "8 x 2 x 1 cm (object part)", "H.35-3/0 x W.20 x D.19 in."]:
            with self.subTest(text=text):
                self.assertIsNone(mia_dimensions(text)["height_cm"])

    def test_attribution_and_links(self):
        for attribution in ["United States (New York); or United States (Pennsylvania)",
                            "Possibly United States (Boston, Massachusetts)", "artist: China",
                            "Chokwe artist", "Unknown American (Philadelphia, Pennsylvania)"]:
            country = "China" if "China" in attribution else "United States"
            self.assertEqual(makers(dict(artist=attribution, country=country)), [])
        row = observation(dict(self.sample, artist="Designer: A; Manufacturer: Attributed to B; C",
                               see_also=["12623", "002", "invalid", "351", "351"]))
        a, b, c = row["makers"]
        self.assertEqual((a["name"], a["role"]), ("A", "Designer"))
        self.assertEqual((b["name"], b["role"], b["qualifier"]), ("B", "Manufacturer", "Attributed to"))
        self.assertIsNone(c["role"])
        self.assertEqual(row["related_objects"], [dict(source_id="351", accession=None, relation="See also",
                                                        url="https://collections.artsmia.org/art/351")])


if __name__ == "__main__":
    unittest.main()
