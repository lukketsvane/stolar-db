"""Reference solids with hand-computable geometry, independent of the museum sample."""

import importlib.util
import math
import unittest

from katalog import morphology
from katalog.schema import MORPHOLOGY


@unittest.skipUnless(all(importlib.util.find_spec(name) for name in ("trimesh", "scipy", "numpy")),
                     "Install katalog/requirements.txt for mesh tests")
class ShapeMeasurements(unittest.TestCase):
    def measurements(self, mesh, volume):
        import numpy as np

        v, faces = np.asarray(mesh.vertices), np.asarray(mesh.faces)
        a, b, c = v[faces].transpose(1, 0, 2)
        crosses = np.cross(b - a, c - a)
        areas = np.linalg.norm(crosses, axis=1) / 2
        values = morphology.measure(v, faces, crosses, areas, volume)
        self.assertEqual(values.keys(), MORPHOLOGY.keys())
        w, h, d = np.ptp(v, axis=0)
        row = dict(values, width_cm=w * 100, height_cm=h * 100, depth_cm=d * 100,
                   surface_area_m2=round(float(areas.sum()), 6), solid_fraction=round(volume / (w*h*d), 6))
        morphology.validate(row)
        return row

    def test_rectangular_box(self):
        import trimesh

        box = trimesh.creation.box(extents=[1, 2, 3]).apply_translation([0, 1, 0])
        row = self.measurements(box, 6)
        self.assertEqual(row["model_volume_m3"], 6)
        self.assertEqual(row["hull_volume_m3"], 6)
        self.assertEqual(row["model_hull_fraction"], 1)
        self.assertEqual(row["hull_box_fraction"], 1)
        self.assertAlmostEqual(row["sphericity"], math.cbrt(36 * math.pi * 36) / 22)
        self.assertAlmostEqual(row["inertia_ratio"], (1 + 4) / (4 + 9))
        self.assertEqual([row[f"model_centroid_{axis}_cm"] for axis in "xyz"], [0, 100, 0])
        self.assertAlmostEqual(row["upward_area_fraction"], 3 / 22)
        self.assertAlmostEqual(row["downward_area_fraction"], 3 / 22)
        self.assertAlmostEqual(row["vertical_area_fraction"], 16 / 22)

    def test_independent_bodies_and_unequal_sampling_density(self):
        import trimesh

        a = trimesh.creation.box().apply_translation([-1.5, .5, 0])
        b = trimesh.creation.box().apply_translation([1.5, .5, 0])
        row = self.measurements(trimesh.util.concatenate([a, b]), 2)
        dense = self.measurements(trimesh.util.concatenate([a.subdivide().subdivide(), b]), 2)
        self.assertEqual(row, dense)
        self.assertEqual(row["hull_volume_m3"], 4)
        self.assertEqual(row["model_hull_fraction"], .5)
        self.assertEqual(row["model_centroid_x_cm"], 0)
        self.assertAlmostEqual(row["inertia_ratio"], (1 / 3) / (1 / 3 + 2 * 1.5 ** 2))

    def test_tetrahedron_scale_and_sloping_faces(self):
        import trimesh

        def tetrahedron(s):
            mesh = trimesh.Trimesh(vertices=[[-.5, 0, -.5], [.5, 0, -.5], [-.5, 1, -.5], [-.5, 0, .5]],
                                   faces=[[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]])
            return self.measurements(mesh.apply_scale(s), s ** 3 / 6)

        a, b = tetrahedron(1.), tetrahedron(.25)
        self.assertAlmostEqual(a["hull_box_fraction"], 1 / 6)
        self.assertEqual(a["model_hull_fraction"], 1)
        self.assertEqual([a[f"model_centroid_{i}_cm"] for i in "xyz"], [-25, 25, -25])
        self.assertEqual(b["model_centroid_y_cm"], 6.25)
        self.assertEqual(a["upward_area_fraction"], 0)
        self.assertAlmostEqual(a["downward_area_fraction"], 1 / (3 + math.sqrt(3)))
        for k in ("sphericity", "inertia_ratio", "vertical_area_fraction", "hull_box_fraction"):
            self.assertEqual(a[k], b[k], k)

    def test_inconsistent_exported_measurements(self):
        import trimesh

        row = self.measurements(trimesh.creation.box().apply_translation([0, .5, 0]), 1)
        for field, change in dict(hull_volume_m3=5, model_volume_m3=.1, model_hull_fraction=.8,
                                  solid_fraction=.2, sphericity=.4, inertia_ratio=0, upward_area_fraction=.6,
                                  model_centroid_x_cm=51, model_centroid_y_cm=-.1).items():
            with self.subTest(field=field), self.assertRaises(ValueError):
                morphology.validate(dict(row, **{field: change}))
