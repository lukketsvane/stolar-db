"""Match the Getty object, dimensions, person and independently licensed photo."""

from copy import deepcopy
import unittest

from katalog import getty, makers, vocabulary
from katalog.inputs import select_snapshot


class Getty(unittest.TestCase):
    def test_cross_check_centimetres(self):
        raw = dict(dimension=[
            dict(_label=axis, unit=dict(id=getty.CM), value=n)
            for axis, n in (("Height", 41.28), ("Width", 68.9), ("Depth", 43.5))
        ], referred_to_by=[dict(_label="Dimensions Statement", content="Object: 41.3 × 68.9 × 43.5 cm")])
        result = getty.dimensions(raw)
        self.assertEqual(result["height_cm"], 41.3)
        self.assertIsNone(result["seat_height_cm"])
        for change in ({"value": 41.18}, {"unit": {"id": "mm"}}, {"_label": "Width"}):
            other = deepcopy(raw)
            other["dimension"][0].update(change)
            with self.assertRaises(ValueError):
                getty.dimensions(other)

    def test_license_and_asset_must_match_the_same_photo(self):
        uid = "abcd0123-4567-89ab-cdef-0123456789ab"
        obj, media, iiif = getty.COLLECTION + "object/" + uid, getty.MEDIA + uid, getty.IIIF + uid
        ident = dict(_label="Asset ID", content="c" * 40)
        item = dict(id=obj, subject_to=[dict(classified_as=[dict(id=getty.CC0)])],
                    representation=[dict(id=iiif + "/full/full/0/default.jpg", identified_by=[ident])],
                    shows=[dict(id=media, identified_by=[ident])])
        proof = dict(id=media, shown_by=[dict(id=obj)],
                     subject_to=[dict(classified_as=[dict(id=getty.CC0), dict(id=getty.DOWNLOAD)],
                                      possessed_by=[dict(_label=getty.CREDIT)])],
                     digitally_shown_by=[dict(access_point=[dict(id=iiif)])])
        self.assertEqual(getty.image_url(item, proof), iiif + getty.RESOLUTION)
        for change in (dict(shown_by=[dict(id=obj + "x")]), dict(subject_to=[]), dict(digitally_shown_by=[]),
                       dict(subject_to=[dict(classified_as=[dict(id=getty.CC0)])])):
            with self.assertRaises(ValueError):
                getty.image_url(item, {**proof, **change})
        for change in (dict(subject_to=[]), dict(shows=[]),
                       dict(shows=[dict(id=media, identified_by=[dict(content="d" * 40)])])):
            with self.assertRaises(ValueError):
                getty.image_url({**item, **change}, proof)

    def test_qualified_production_and_roles(self):
        rows, held = select_snapshot()
        chairs = [r for r in rows.values() if r["museum"] == "JPGM"]
        self.assertGreaterEqual(len(chairs), 10)
        for r in chairs:
            getty.validate(dict(r, maker_profiles=makers.for_chair(r)))
            vocabulary.validate(r)
        self.assertEqual(held["JPGM-105X72"], ["incomplete"])
        self.assertEqual(held["JPGM-105X78"], ["incomplete"])
        swivel = rows["JPGM-103SE5"]
        self.assertEqual(swivel["accession"], "72.DA.51")
        self.assertEqual(swivel["dating"], "about 1787")
        self.assertIn("Swivel Chair", swivel["alternative_titles"])
        self.assertIn(("Chaillot", "Originally painted"), [(m["name"], m["role"]) for m in swivel["makers"]])
        self.assertEqual(rows["JPGM-103SD2"]["makers"][0]["qualifier"], "attributed to")
        side = rows["JPGM-103SFG"]
        self.assertEqual(side["maker_status"], "unidentified")
        self.assertIn("possibly London, England", side["places"])
        self.assertGreaterEqual(len(swivel["bibliography"]), 10)
        with self.assertRaisesRegex(ValueError, "Invalid Getty"):
            getty.validate(dict(swivel, image_url=swivel["image_url"].replace("media.", "other.")))
