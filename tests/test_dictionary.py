"""Coverage uses individual objects for fields and individual entries for lists."""

from unittest import TestCase

from katalog import dictionary
from katalog.schema import COLUMNS, types


def example():
    result = []
    for museum in ["FI", "VA"]:
        row = {k: [] if types(v)[0] == "array" else None for k, v in COLUMNS.items()}
        row.update(museum=museum, year_from=0, separate_parts_reviewed=False)
        result.append(row)
    result[0]["makers"] = [
        dict(name="A", role="Designer", authority="123", qualifier=None),
        dict(name="B", role="Manufacturer", authority=None, qualifier=None),
    ]
    result[0]["type_terms"] = [dict(label_en="stool", label_nn="Krakk", source_field="title", matched_text="Jakkara")]
    result[0]["seat_rail_height_cm"] = 36.5
    result[1]["seat_height_cm"] = 41
    counts = {k: sum(v[k] is not None and v[k] != [] for v in result) for k in COLUMNS}
    return result, dict(entries=2, populated=counts)


class FieldGuide(TestCase):
    def test_coverage_and_nested_types(self):
        rows, stats = example()
        text = dictionary.render(rows, stats)
        self.assertIn("| Source | Objects | Specific type | Maker | Place | Seat height |", text)
        self.assertIn("| FI | 1 | 1 | 1 | 0 | 0 |", text)
        self.assertIn("| VA | 1 | 0 | 0 | 0 | 1 |", text)
        self.assertIn("| Total | 2 | 1 | 1 | 0 | 1 |", text)
        self.assertIn("### `type_terms` · 1 entries", text)
        self.assertIn("| `year_from` | integer? | 2 |", text)
        self.assertIn("| `separate_parts_reviewed` | boolean | 2 |", text)
        self.assertIn("| `makers` | list of records | 1 |", text)
        self.assertIn("### `makers` · 2 entries", text)
        self.assertIn("| `authority` | string? | 1 |", text)
        self.assertIn("| `qualifier` | string? | 0 |", text)
        main = text.split("## Fields inside lists")[0]
        self.assertTrue(all(main.count("| `" + key + "` |") == 1 for key in COLUMNS))
        for section in dictionary.SECTIONS.values():
            self.assertEqual(main.count("## " + section + "\n"), 1)

    def test_refuse_stale_counts_or_partial_nested_rows(self):
        rows, stats = example()
        stats["populated"]["makers"] += 1
        with self.assertRaisesRegex(ValueError, "Coverage mismatch"):
            dictionary.render(rows, stats)
        rows, stats = example()
        del rows[0]["makers"][0]["role"]
        with self.assertRaisesRegex(ValueError, "Incomplete nested record"):
            dictionary.render(rows, stats)
