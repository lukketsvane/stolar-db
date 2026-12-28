"""Check foreground colour estimates independently of any model weights."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from katalog import colours
from katalog.common import hashfile, write_rows
from katalog.inputs import write_json


class Swatches(unittest.TestCase):
    def test_perceptual_coordinates_and_labels(self):
        for actual, expected in zip(colours.lab([255, 0, 0]), [.627955, .224863, .125846]):
            self.assertAlmostEqual(actual, expected, places=5)
        examples = "101010 464646 FFFCF8 915D32 D5BD8E CC2233 EF8111 EDD134 37A052 098888 3366DD 903CAD F486B9"
        self.assertEqual(tuple(colours.family("#" + value) for value in examples.split()), colours.FAMILIES)
        self.assertEqual(colours.family("#97473C"), "red")
        self.assertEqual(colours.family("#ACA283"), "beige")
        self.assertEqual(colours.family("#382035"), "purple")

    def test_deterministic_rounding_and_pixel_order(self):
        self.assertEqual(colours.divide([1, 1, 1]), [33.34, 33.33, 33.33])
        rgb = np.uint8([[255, 0, 0]] * 500 + [[0, 0, 255]] * 300 + [[255, 255, 255]] * 200)
        result = colours.palette(rgb)
        self.assertEqual(result, [dict(hex="#FF0000", family="red", share_pct=50.0),
                                  dict(hex="#0000FF", family="blue", share_pct=30.0),
                                  dict(hex="#FFFFFF", family="white", share_pct=20.0)])
        self.assertEqual(result, colours.palette(rgb[::-1]))
        colours.validate(result)

    def test_similar_shades_and_tiny_fringes(self):
        rgb = np.uint8([[160, 40, 20]] * 80 + [[161, 41, 23]] * 20 + [[255, 255, 255]])
        self.assertEqual(colours.palette(rgb), [dict(hex="#A12A17", family="red", share_pct=100.0)])
        self.assertEqual(colours.palette(np.zeros((1, 3), np.uint8)),
                         [dict(hex="#000000", family="black", share_pct=100.0)])
        for x in (np.uint8([]), np.ones((20, 3)), np.zeros((0, 3), np.uint8)):
            with self.assertRaises(ValueError):
                colours.palette(x)

    def test_reject_bad_labels_duplicate_swatches_and_invalid_shares(self):
        a = dict(hex="#000000", family="black", share_pct=50.0)
        b = dict(hex="#FFFFFF", family="white", share_pct=50.0)
        for bad in ([], [a], [a, a], [dict(a, family="grey"), b], [a, dict(b, hex="fff")],
                    [dict(a, share_pct=40), dict(b, share_pct=60)], [dict(a, share_pct=float("nan"))],
                    [dict(a, share_pct=49.999), b], [a, dict(b, extra=True)]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                colours.validate(bad)

    def test_masks_exclude_background_and_uncertain_edges(self):
        try:
            import cv2  # noqa: F401
        except ImportError:
            self.skipTest("Sampling needs the optional OpenCV reconstruction dependency")
        bgr = np.full((40, 40, 3), (255, 255, 255), dtype=np.uint8)
        bgr[11:29, 11:29] = [0, 0, 255]
        matte = np.full((40, 40), 229, np.uint8)
        matte[10:30, 10:30] = 230
        self.assertEqual(colours.sample(bgr, matte),
                         ([dict(hex="#FF0000", family="red", share_pct=100.0)], 18 * 18))
        for invalid in (matte[:-1], matte.astype(float), np.zeros_like(matte)):
            with self.assertRaises(ValueError):
                colours.sample(bgr, invalid)


class Evidence(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(colours.index.cache_clear)
        self.path = Path(self.tmp.name)
        self.row = dict(id="O1", image_sha256="1" * 64)
        self.crop = dict(image_sha256=self.row["image_sha256"], size=[64, 32], box=[0, 0, 32, 32])
        self.colour = dict(hex="#0000FF", family="blue", share_pct=100.0)
        write_json(self.path / "foreground_review.json", {})
        write_json(self.path / "palette_review.json", {"O1": self.crop})

    def test_evidence_tracks_both_photo_and_foreground(self):
        sha = self.row["image_sha256"]
        settings = colours.settings("O1", sha, {}, {"O1": self.crop})
        record = dict(self.row, signature=colours.signature(sha, settings), mask_sha256="a" * 64,
                      pixels=400, photo_palette=[self.colour])
        write_rows(self.path / colours.SNAPSHOT, [record])
        lookup = colours.index(self.path)
        self.assertEqual(colours.for_chair(self.row, lookup), [self.colour])
        with self.assertRaises(ValueError):
            colours.for_chair(dict(self.row, image_sha256="2" * 64), lookup)
        with self.assertRaises(ValueError):
            colours.settings("O1", sha, {"O1": {"ratio": .9}}, {"O1": self.crop})
        colours.index.cache_clear()
        write_json(self.path / "palette_review.json", {})
        with self.assertRaisesRegex(ValueError, "Stale palette"):
            colours.index(self.path)

    def test_reviewed_group_photo_uses_only_the_selected_object(self):
        try:
            import cv2
            import onnxruntime  # noqa: F401
        except ImportError:
            self.skipTest("Rebuilding masks needs the optional reconstruction dependencies")
        source = self.path / "media" / "O1.jpg"
        source.parent.mkdir()
        image = np.zeros((32, 64, 3), dtype=np.uint8)
        image[:, :32, 0] = 255
        image[:, 32:, 2] = 255
        source.write_bytes(cv2.imencode(".png", image)[1].tobytes())
        self.row["image_sha256"] = self.crop["image_sha256"] = hashfile(source)
        write_json(self.path / "palette_review.json", {"O1": self.crop})
        with patch.object(colours, "FACTS", self.path), patch("katalog.foreground.segmenter", return_value=None), \
                patch("katalog.foreground.mask", return_value=np.full((32, 32), 255, np.uint8)) as segment:
            engine = colours.Sampler(self.path, reuse=True)
            self.assertIsNone(engine.process(self.row, available=True))
            data = engine.process(self.row)
            self.assertEqual(data["photo_palette"], [self.colour])
            self.assertEqual(data["pixels"], 1024)
            self.assertEqual(data, engine.process(self.row))
            segment.assert_called_once()
            source.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "checksum"):
                engine.process(self.row)
