"""Evidence and exceptions for the museum's printed imperial and metric measurements."""

import unittest
from collections import Counter

from katalog.inputs import select_snapshot
from katalog.unit_pairs import compare, differs


def sample(text, *, museum="MET", height=76.2, width=50.8, depth=38.1, source="Met · dimensions"):
    return dict(museum=museum, measurement_text=text, measurement_source=source,
                height_cm=height, width_cm=width, depth_cm=depth)


class DimensionChecks(unittest.TestCase):
    def test_paired_units_in_either_order(self):
        inch = "30 x 20 x 15 in."
        cm = "76.2 x 50.8 x 38.1 cm"
        for line in [inch + " (" + cm + ")", cm + " (" + inch + ")",
                     '30″ × 20″ × 15″; 76.2 cm × 50.8 cm × 38.1 cm',
                     'H:30, W:20, D:15 inches (76.2 x 50.8 x 38.1 cm)',
                     'Height 76.2 cm (30 in.) Width 20 in. (50.8 cm) Depth 15 in. (38.1 cm)']:
            with self.subTest(line=line):
                checks = compare(sample(line))
                self.assertEqual([c["axis"] for c in checks], ["height", "width", "depth"])
                self.assertEqual([c["converted_cm"] for c in checks], [76.2, 50.8, 38.1])
                self.assertEqual({c["status"] for c in checks}, {"consistent"})

    def test_unpaired_or_component_entries_supply_nothing(self):
        paired = "30 x 20 x 15 in. (76.2 x 50.8 x 38.1 cm)"
        for row in [sample("30 x 20 x 15 in."), sample("76.2 x 50.8 x 38.1 cm"),
                    sample("Seat: " + paired), sample("Folded: " + paired),
                    sample(paired, depth=None), sample(paired, depth=42),
                    sample(paired, museum="FI")]:
            self.assertEqual(compare(row), [])
        open_state = sample("Folded: 30 x 20 x 5 in. (76.2 x 50.8 x 12.7 cm) | Open: " + paired)
        self.assertEqual(compare(open_state)[2]["inches_text"], "15")

    def test_rounding_and_conflicting_captions(self):
        self.assertFalse(differs(75.58, 75.95))
        self.assertTrue(differs(75.58, 75.951))
        row = sample("30 x 20 x 14 3 /4 in. (76.2 x 50.8 x 38.1 cm)")
        before = row.copy()
        self.assertEqual(compare(row)[2], dict(axis="depth", inches_text="14 3 /4", converted_cm=37.465,
                                               printed_cm=38.1, status="unit_conflict"))
        self.assertEqual(before, row)

    def test_labelled_va_pairs_require_equal_qualifiers_and_avoid_seats(self):
        row = sample("Width 508 mm | Width 17 in seat | Width 20 in | Depth 38.1 cm | Depth 15 in max",
                     museum="VA")
        self.assertEqual(compare(row), [dict(axis="width", inches_text="20", printed_cm=50.8,
                                             converted_cm=50.8, status="consistent")])
        self.assertEqual(compare(sample("Height 31 in | Height 30 in | Height 76.2 cm", museum="VA")), [])

    def test_snapshot_flags_and_complete_evidence(self):
        rows, _ = select_snapshot()
        checks = {key: compare(r) for key, r in rows.items()}
        flags = Counter(c["status"] for values in checks.values() for c in values)
        self.assertEqual(flags, dict(consistent=3245, unit_conflict=8, overall_differs=5,
                                     axis_order=2, axis_inferred=2))
        for key, values in checks.items():
            self.assertEqual(len(values), len({c["axis"] for c in values}))
            for c in values:
                self.assertIn(c["inches_text"], rows[key]["measurement_text"])
        for key in ("WAM-18084", "WAM-28157", "WAM-40387"):
            self.assertEqual([c["status"] for c in checks[key]], ["consistent"] * 3)
        self.assertEqual(checks["MET-42746"][2]["converted_cm"], 76.041)
        self.assertEqual(checks["MET-42746"][2]["printed_cm"], 53.2)
        self.assertEqual(checks["MET-1732"][2]["status"], "overall_differs")
        self.assertEqual(checks["O1486810"][0]["printed_cm"], 43.8)
        self.assertEqual(checks["O181599"][0]["inches_text"], "23¼")
        self.assertEqual(checks["MET-822455"][0]["axis"], "width")
        self.assertEqual(checks["MET-822455"][1]["printed_cm"], 44.5)
        self.assertEqual(checks["CH-1938-58-1092"][0]["status"], "axis_inferred")
        self.assertEqual(checks["NMAAHC-2010.19.2"][2]["status"], "axis_inferred")
        with self.assertRaises(ValueError):
            compare(dict(rows["MET-822455"], height_cm=57.2))
