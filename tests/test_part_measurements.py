"""Museum-specific dimension rules, tested without a network connection."""
import unittest
from collections import Counter

from katalog import part_measurements as p
from katalog.common import DATA, by_id, read_rows
from katalog.measurements import finna_dimensions


class Parts(unittest.TestCase):
    def test_positions_are_distinct(self):
        self.assertEqual(p.extra("FI", "istuinkorkeus, korkeus 46,5 cm"), ("seat_height", 46.5))
        self.assertEqual(p.extra("FI", "istumakorkeus, 43 cm"), ("seat_height", 43))
        self.assertEqual(p.extra("FI", "istuin edestä, leveys 47 cm"), ("seat_front_width", 47))
        self.assertEqual(p.extra("FI", "selkänoja, korkeus 98 cm"), ("back_height", 98))
        self.assertEqual(p.extra("FI", "leveys, pienin, istuin: 36,5 cm"), ("seat_min_width", 36.5))
        self.assertEqual(p.extra("VA", "Height 46 cm seat frame"), ("seat_frame_height", 46))
        self.assertEqual(p.extra("VA", "Height 25 mm Back cushion"), ("back_cushion_height", 2.5))
        for label in ("Seat cushion", "Seat cusion"):
            self.assertEqual(p.extra("VA", "Height 25 mm " + label), ("seat_cushion_height", 2.5))
        self.assertEqual(p.extra("VA", "Depth 48 cm maximum, at feet"), ("feet_depth", 48))
        self.assertEqual(p.extra("RM", "Height 12 cm kussen"), ("cushion_height", 12))
        self.assertIsNone(p.extra("VA", "Height 12 cm kussen"))
        self.assertIsNone(p.extra("VA", "Width 18 cm at feet ?? CHECK"))
        self.assertIsNone(p.extra("VA", "Height 11 cm without cushion or legs"))
        self.assertIsNone(p.extra("VA", "Depth 45 cm along canted side of seat, or is this the frame?"))
        self.assertIsNone(p.extra("FI", "istuinkorkeus, korkeus 46,5"))
        self.assertIsNone(p.extra("FI", "istuinkorkeus, korkeus 46,5–51 cm"))

    def test_reject_conflicting_values_and_never_promote_the_frame(self):
        def reviewed(source, text):
            return p.reviewed_height(p.readings(dict(museum=source, measurement_text=text)))
        self.assertEqual(reviewed("FI", "istuinkorkeus, korkeus 46,5 cm | istumakorkeus, 52 cm"), (None, None))
        self.assertEqual(reviewed("FI", "istumakorkeus, 4 cm"), (None, None))
        self.assertEqual(reviewed("VA", "Height 44 cm seat frame | Height 6 cm seat · seat part"), (None, None))

    def test_snapshot_only_six_new_seats_and_two_scale_warnings(self):
        rows = by_id(read_rows(DATA / "catalogue.jsonl"))
        counts, added, warnings = Counter(), {}, set()
        for key, row in rows.items():
            readings = list(p.readings(row))
            counts.update(field for _, _, field, _ in readings)
            for kind, cm, field, label in readings:
                self.assertGreater(cm, 0)
                if field == "measurement_text":
                    self.assertIn(label, row[field])
                elif field == "dimension_readings":
                    self.assertEqual((row["museum"], kind), ("NM", "back_length"))
                    self.assertIn((label, cm), [(v["label"] + " " + v["text"], v["value_cm"]) for v in row[field]
                                                if v["source"] == "object_page" and v["axis"] == kind])
                else:
                    self.assertEqual((row[field], row[kind + "_label"]), (cm, label))
            cm, label = p.reviewed_height(readings)
            if row["seat_height_cm"] is not None:
                self.assertEqual((cm, label), (row["seat_height_cm"], row["seat_height_label"]))
            elif cm is not None:
                self.assertEqual(row["institution"], "Vantaan kaupunginmuseo")
                self.assertEqual("vantaa.esine:" + row["accession"], row["source_id"])
                added[row["accession"]] = cm
            if p.scale_warning(row):
                warnings.add(key)
                parsed = finna_dimensions(row["measurement_text"].split(" | "))
                self.assertTrue(all(parsed[k] is None for k in ("width_cm", "depth_cm", "height_cm")))
        self.assertEqual(added, {"705:49": 43, "705:50": 43.5, "705:51": 42.5, "705:52": 41.5,
                                 "979:1": 46.5, "979:2": 47})
        self.assertEqual(warnings, {"FI-vantaa.esine-979-1", "FI-vantaa.esine-979-2"})
        self.assertEqual((counts["seat_height_cm"], counts["measurement_text"], counts["dimension_readings"],
                          counts.total()), (598, 301, 6, 1498))

    def test_named_axes_and_unlabelled_pairs(self):
        def items(source, text):
            return list(p.readings(dict(museum=source, measurement_text=text)))

        self.assertEqual(items("MET", "Seat 64 x 89 cm (including fringe)"), [
            ("seat_extent_1", 64, "measurement_text", "Seat 64 x 89 cm (including fringe)"),
            ("seat_extent_2", 89, "measurement_text", "Seat 64 x 89 cm (including fringe)")])
        self.assertFalse(items("MET", "Seat 64 x 89 cm or larger"))
        self.assertFalse(items("MET", "Seat 64 x 89 x 4 cm"))
        self.assertFalse(items("MET", "Seat 64 x 0 cm"))
        text = "H x W x D (Cushion): 5 × 19 1/2 × 20 1/2 in. (12.7 × 49.5 × 52.1 cm)"
        self.assertEqual([(k, v) for k, v, _, _ in items("NMAAHC", text)],
                         [("cushion_height", 12.7), ("cushion_width", 49.5), ("cushion_depth", 52.1)])
        self.assertFalse(items("NMAAHC", text.replace("Cushion", "Chair")))
        self.assertFalse(items("NMAAHC", text.replace("H x W x D", "W x D x H")))

    def test_cushions_and_rails_do_not_change_the_comparison(self):
        rows = by_id(read_rows(DATA / "catalogue.jsonl"))
        for key, expected in (("RM-20066973", {"seat_height": 41, "cushion_height": 12}),
                              ("O181076", {"seat_height": 54.5, "seat_frame_height": 43.4}),
                              ("O80448", {"seat_height": 46, "seat_rail_height": 39.5}),
                              ("O118736", {"seat_height": 39, "seat_inner_width": 48.5, "seat_depth": 37,
                                           "seat_to_crest": 67.5, "seat_to_stretcher": 38})):
            actual = {kind: value for kind, value, _, _ in p.readings(rows[key])}
            for kind in expected:
                self.assertEqual(actual[kind], expected[kind])
