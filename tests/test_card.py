"""Dataset card examples must refer to genuine members of the exported subset."""

import unittest

from katalog import card
from katalog.records import summary
from test_database import sample


class DatasetCard(unittest.TestCase):
    def setUp(self):
        self.row = sample(card.FEATURED[0], "record", "No. 002")
        self.row.update(museum="RM", institution="Rijksmuseum", preview_path="preview/RM/example.webp",
                        title="A [chair] | with <details>", museum_url="https://example.org/item(1)",
                        image_credit="A*B | C", image_rights="https://example.org/rights",
                        model_method="TripoSR", vertex_colors=True, dating="1901")

    def test_only_present_objects_are_shown(self):
        self.assertEqual(card.gallery([]), "")
        self.assertEqual(card.gallery([dict(self.row, id="other")]), "")
        text = card.gallery([self.row])
        self.assertIn("./preview/RM/example.webp", text)
        self.assertIn("No. 002", text)
        self.assertIn("A&#42;B &#124; C", text)
        self.assertNotIn("<details>", text)
        self.assertIn("https://example.org/item%281%29", text)
        for line in text.splitlines():
            if line.startswith("|"):
                self.assertEqual(line.count("|"), 2)

    def test_showcase_order_does_not_depend_on_row_order(self):
        newest = dict(self.row, id=card.FEATURED[-1], dating="2021")
        self.assertEqual(card.gallery([self.row, newest]), card.gallery([newest, self.row]))

    def test_pilot_card_uses_export_counts_and_example(self):
        rows = [self.row]
        result = card.render(summary(rows), self.row, rows=rows, pilot=True)
        self.assertIn("local test subset", result)
        self.assertIn("| RM | Rijksmuseum | 1 |", result)
        self.assertIn(card.PARQUET, result)
        self.assertIn(self.row["id"], result)
        self.assertNotIn(card.FEATURED[-1], result)
        self.assertIn('chair["model_sha256"]', result)
        self.assertIn('chair["preview_sha256"]', result)
