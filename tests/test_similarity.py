"""Mesh search uses geometry only. Exercise ranking separately from the catalogue."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from katalog.common import digest
from katalog.similarity import compute, descriptor, nearest, validate


class Geometry(unittest.TestCase):
    def setUp(self):
        self.v = np.array([[0., 0., 0.], [.44, 0., 0.], [.24, 0., .38], [.12, .91, .31]])
        self.f = np.array([[0, 1, 2], [0, 2, 3], [0, 3, 1], [1, 3, 2]])

    def test_position_winding_and_uniform_scale(self):
        d = descriptor(self.v, self.f)
        np.testing.assert_allclose(d, descriptor(self.v + [3, 4, 5], self.f[::-1, ::-1]), atol=1e-7)
        mirrored = self.v * [-1, 1, -1]
        np.testing.assert_allclose(d, descriptor(mirrored, self.f))
        other = descriptor(self.v * 2, self.f)
        np.testing.assert_allclose(d[:-1], other[:-1])
        self.assertAlmostEqual(float(other[-1] - d[-1]), .2 * np.log(2), places=6)
        # The four square-root area profiles retain their individual weights.
        masses = (d[:-3].reshape(4, -1) ** 2).sum(axis=1)
        np.testing.assert_allclose(masses, [.2, .2, .4, .2], atol=1e-6)

    def test_degenerate(self):
        with self.assertRaisesRegex(ValueError, "bounds"):
            descriptor(self.v * [0, 1, 1], self.f)
        with self.assertRaisesRegex(ValueError, "triangle"):
            descriptor(self.v, np.array([[1, 2, 1]]))

    def test_pilot_cache_and_full_reverification(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "models").mkdir()
            data = root / "models" / "A.glb"
            data.write_bytes(b"mesh A")
            rows = [dict(id="A", photo_group_id="A", model_sha256=digest(data.read_bytes()))]
            with patch("katalog.similarity.unpack", return_value=({}, self.v, None, self.f, None)) as unpack:
                self.assertEqual(compute(rows, root, pilot=True), {"A": []})
                self.assertEqual(compute(rows, root, pilot=True), {"A": []})
                self.assertEqual(unpack.call_count, 1)
                next((root / "form-v1").iterdir()).write_bytes(b"incomplete")
                self.assertEqual(compute(rows, root, pilot=True), {"A": []})
                self.assertEqual(unpack.call_count, 2)
            data.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "changed mesh"):
                compute(rows, root)


class Matches(unittest.TestCase):
    def test_deterministic_ties_and_groups(self):
        features = {"E": [4], "D": [-1], "C": [1.0000001], "B": [.2], "A": [0]}
        groups = {"A": "A", "B": "A", "C": "C", "D": "D", "E": "C"}
        result = nearest(features, groups)
        self.assertEqual(result, nearest(dict(reversed(list(features.items()))), groups))
        self.assertEqual(result["A"], [dict(target_id="C", distance=1.), dict(target_id="D", distance=1.)])
        self.assertEqual(result["E"][0], dict(target_id="B", distance=3.8))
        rows = [dict(id=k, photo_group_id=groups[k], shape_neighbors=v) for k, v in result.items()]
        validate(rows)
        result["A"].reverse()
        with self.assertRaisesRegex(ValueError, "order"):
            validate(rows)
        result["A"].reverse()
        result["A"][0]["target_id"] = "B"
        with self.assertRaisesRegex(ValueError, "group"):
            validate(rows)
        result["A"][0]["target_id"] = "absent"
        with self.assertRaisesRegex(ValueError, "group"):
            validate(rows)

    def test_multiple_blocks_and_distance_reciprocity(self):
        features = {str(i): [0, i, i / 10] for i in range(131)}
        groups = {k: k for k in features}
        result = nearest(features, groups)
        self.assertEqual([x["target_id"] for x in result["130"]], [str(n) for n in range(129, 123, -1)])
        rows = [dict(id=k, photo_group_id=k, shape_neighbors=v) for k, v in result.items()]
        validate(rows)
        result["0"][0]["distance"] = 0.
        with self.assertRaisesRegex(ValueError, "distance"):
            validate(rows)
