"""A museum can supply multiple heights without identifying a seat."""

import unittest

from katalog import nasjonal, readings
from katalog.archive import originals
from katalog.inputs import select_snapshot


class MuseumReadings(unittest.TestCase):
    def setUp(self):
        self.row = dict(id="OK-1", accession="OK-1", record_url="https://example.org/1",
                        measurement_text="H 95 x B 54 x D 45 cm | 6 kg", museum="NM",
                        seat_height_label=readings.V1_LABEL, seat_height_cm=40)
        self.page = dict(info={"@id": self.row["record_url"]}, attrs={
            "Inventarnr.": {"value": "OK-1"}, "Mål": {
                "items": ["H 95 x B 54 x D 45 cm"],
                "children": {"Høyde": ["40 cm"], "Dybde": ["41,5 cm"], "Vekt": ["6 kg"]},
            },
        })
        self.old = dict(NmId="OK-1", MetaData=dict(ObjectNumber=["OK-1"], Dimensions=[
            dict(DimensionsType="Høyde", DimensionNum=40.0, DimSizeUnit="cm"),
            dict(DimensionsType="Høyde", DimensionNum=55.0, DimSizeUnit="cm"),
            dict(DimensionsType="Høyde", DimensionNum=95.0, DimSizeUnit="cm", DimensionsCategory="Hovedmål"),
        ]))

    def test_partial_record_and_distinct_heights(self):
        entry = readings.extract(self.row, self.page, self.old)
        data = readings.fields(self.row, dict(seat_height_cm=40), {"OK-1": entry})
        self.assertIsNone(data["seat_height_cm"])
        self.assertIsNone(data["seat_height_label"])
        self.assertEqual(data["legacy_seat_height_cm"], 40)
        self.assertEqual([r["value_cm"] for r in data["dimension_readings"]], [41.5, 40, 40, 55, 95])
        self.assertEqual([r["value_cm"] for r in data["dimension_readings"] if r["scope"] == "overall"], [95])
        self.assertEqual(data["dimension_readings"][0]["text"], "41,5 cm")
        self.assertEqual(data["dimension_readings"][0]["source"], "object_page")
        self.assertEqual(data["dimension_readings"][2]["source"], "catalogue_2020")
        self.assertIsNot(data["dimension_readings"][0], entry["readings"][0])
        with self.assertRaisesRegex(ValueError, "differs from STOLAR"):
            readings.fields(self.row, dict(seat_height_cm=55), {"OK-1": entry})
        entry["readings"] = entry["readings"][2:]
        with self.assertRaisesRegex(ValueError, "Unmatched historical"):
            readings.fields(self.row, dict(seat_height_cm=40), {"OK-1": entry})

    def test_only_stated_units_and_confirmed_objects(self):
        detail = readings.reading("object_page", "unspecified", "Høyde", "43 ")
        self.assertIsNone(detail["value_cm"])
        self.assertEqual(detail["text"], "43")
        with self.assertRaises(ValueError):
            readings.reading("catalogue_2020", "overall", "Høyde", "43")
        with self.assertRaises(ValueError):
            readings.reading("object_page", "overall", "Bredde", "41 cm")
        with self.assertRaises(ValueError):
            readings.reading("object_page", "unspecified", "Høyde", "40 to 50 cm")
        with self.assertRaises(ValueError):
            readings.extract(dict(self.row, accession="OK-2"), self.page, self.old)
        with self.assertRaises(ValueError):
            readings.extract(dict(self.row, measurement_text="H 94 cm"), self.page, self.old)
        with self.assertRaises(ValueError):
            readings.extract(self.row, self.page, dict(self.old, NmId="OK-2"))
        self.old["MetaData"]["Dimensions"][0]["DimensionsCategory"] = "Rammemål"
        with self.assertRaises(ValueError):
            readings.extract(self.row, self.page, self.old)

    def test_snapshot_provenance_and_legacy_reconciliation(self):
        rows, _ = select_snapshot()
        historic = originals()
        index = readings.index()
        self.assertEqual({k for k, row in rows.items() if row["museum"] == "NM"}, index.keys())
        for key in index:
            row = rows[key]
            legacy = historic.get(key, {})
            published = {**row, **readings.fields(row, legacy)}
            published["earlier_catalogue_url"] = nasjonal.REPOSITORY if key in nasjonal.history() else None
            readings.validate(published, legacy)
        row = rows["OK-10862A"]
        legacy = historic[row["id"]]
        checked = {**row, **readings.fields(row, legacy), "earlier_catalogue_url": nasjonal.REPOSITORY}
        self.assertEqual(checked["legacy_seat_height_cm"], 65)
        self.assertIsNone(checked["seat_height_cm"])
        self.assertEqual([i["value_cm"] for i in checked["dimension_readings"]
                          if i["axis"] == "height" and i["source"] == "catalogue_2020"], [65, 50.5, 115])
        for change in (dict(seat_height_cm=65, seat_height_label="Høyde"),
                       dict(earlier_catalogue_url=None), dict(legacy_seat_height_cm=50.5),
                       dict(dimension_readings=checked["dimension_readings"][:-1])):
            with self.assertRaises(ValueError):
                readings.validate(dict(checked, **change), legacy)
        va = rows["O121088"]
        checked = {**va, **readings.fields(va, historic[va["id"]])}
        readings.validate(checked, historic[va["id"]])
        self.assertEqual((checked["seat_height_cm"], checked["legacy_seat_height_cm"]), (43, 43))
        self.assertEqual(checked["dimension_readings"], [])
