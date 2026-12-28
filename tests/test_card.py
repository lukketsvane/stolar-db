"""Dataset card examples must refer to genuine members of the exported subset."""

import unittest
from unittest.mock import patch

from test_database import sample

from katalog import card, frontpage
from katalog.records import summary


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

    def test_project_overview_only_links_to_released_assets(self):
        rows = [self.row]
        stats = summary(rows)
        index = dict(pilot=False, entries=1, tag=card.TAG, version=card.VERSION, sources={"RM": 1}, files={
            "stolar.sqlite": {"kind": "sqlite", "bytes": 1024},
            "stolar-compact.zip": {"kind": "compact", "bytes": 700},
            "gallery.sha256": {"kind": "gallery-manifest", "bytes": 1200},
            "models-RM-01.zip": {"kind": "models", "entries": 1, "bytes": 1567},
        })
        with self.assertRaises(ValueError):
            frontpage.render(rows, index, stats)
        with patch.object(frontpage, "MINIMUM", 1):
            page = frontpage.render(rows, index, stats)
            self.assertIn("STOLAR/v2/preview/RM/example.webp", page)
            self.assertIn("stolar.html", page)
            self.assertIn(frontpage.GALLERY, page)
            self.assertIn(frontpage.DOWNLOAD + "stolar-compact.zip", page)
            self.assertIn("WHERE s.chair_id = '" + self.row["id"] + "'", page)
            self.assertNotIn("Hugging Face", page)
            self.assertNotIn("STOLAR/hub/", page)
            extension = dict(model_schema=card.VERSION, version="2.1.0", models=2, catalogue_only=1,
                             objects=3, institutions={"Rijksmuseum": 3}, seat_heights=1)
            expanded = frontpage.render(rows, index, stats, extension=extension)
            self.assertIn("STOLAR/hub/stolar-data.zip", expanded)
            self.assertIn("STOLAR/hub/Explore.ipynb", expanded)
            with self.assertRaisesRegex(ValueError, "Inconsistent extension"):
                frontpage.render(rows, index, stats, extension=dict(extension, models=3))
            hub = "https://huggingface.co/datasets/account/stolar-db"
            self.assertIn(hub, frontpage.render(rows, index, stats, hub))
            for changed in (dict(pilot=True), dict(sources={"RM": 2}), dict(tag="other")):
                with self.assertRaises(ValueError):
                    frontpage.render(rows, dict(index, **changed), stats)

    def test_pilot_card_uses_export_counts_and_example(self):
        rows = [self.row]
        result = card.render(summary(rows), self.row, rows=rows, pilot=True)
        self.assertIn("local test subset", result)
        self.assertIn("| RM | Rijksmuseum | 1 |", result)
        self.assertIn(card.PARQUET, result)
        self.assertIn(card.ELEVATIONS, result)
        self.assertIn('config_name: elevations', result)
        self.assertIn('views_sha256', result)
        self.assertIn('load_dataset(os.environ["STOLAR_REPO"], split="train")', result)
        self.assertIn(self.row["id"], result)
        self.assertNotIn(card.FEATURED[-1], result)
        self.assertIn('chair["model_sha256"]', result)
        self.assertIn('chair["preview_sha256"]', result)
