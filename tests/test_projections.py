"""Independent geometry and scale checks for the binary views."""

from importlib.util import find_spec
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from katalog import projections as p
from katalog.common import ROOT


@unittest.skipUnless(shutil.which("g++") and all(find_spec(k) for k in ("PIL", "numpy", "trimesh")),
                     "Projection geometry requires a C++17 compiler and the mesh dependencies")
class Projections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        lib = Path(tmp.name) / "raster.so"
        subprocess.run(["g++", "-std=c++17", "-O3", "-fPIC", "-shared", str(ROOT / "katalog/raster.cpp"),
                        "-o", str(lib)], check=True)
        cls.project = staticmethod(p.projector(lib))

    def test_box_three_measured_areas_and_binary_round_trip(self):
        import numpy as np
        import trimesh

        # Every dimension covers an even number of samples at 2 mm per pixel.
        box = trimesh.creation.box([.32, .632, .212])
        meta = dict(id="box", width_cm=32, height_cm=63.2, depth_cm=21.2)
        raw = self.project(box.vertices, box.faces, meta)
        self.assertEqual(raw.shape, (320, 960))
        self.assertEqual(set(np.unique(raw)), {0, 255})
        values = p.measure(raw, p.pitch(meta))
        self.assertEqual(values, dict(projection_pixel_mm=2, front_projection_cm2=2022.4,
                                      side_projection_cm2=1339.84, top_projection_cm2=678.4))
        meta.update(values)
        p.validate(meta)
        p.check(p.encode(raw), meta)
        # Neither repeated geometry nor opposite winding should affect the union.
        np.testing.assert_array_equal(raw, self.project(box.vertices + [1, 2, 3],
                                                       np.vstack([box.faces[:, ::-1], box.faces]), meta))
        for bad in (dict(projection_pixel_mm=4), dict(side_projection_cm2=1327.203),
                    dict(top_projection_cm2=2150)):
            with self.assertRaises(ValueError):
                p.validate(dict(meta, **bad))
        with self.assertRaisesRegex(ValueError, "dimensions"):
            self.project(box.vertices, box.faces, dict(meta, width_cm=33))

    def test_views_use_published_coordinates_and_preserve_openings(self):
        import numpy as np
        import trimesh

        # Two smaller boxes share a height and differ in both horizontal axes.
        # The larger one occupies the +X, +Z quadrant.
        a = trimesh.creation.box([.10, .1, .12]).apply_translation([.19, .25, .16])
        b = trimesh.creation.box([.04, .1, .04]).apply_translation([-.22, -.25, -.20])
        mesh = trimesh.util.concatenate([a, b])
        meta = dict(width_cm=48, height_cm=60, depth_cm=44)
        tiles = np.hsplit(self.project(mesh.vertices, mesh.faces, meta), 3)
        for tile, (x, y) in zip(tiles, [(260, 28), (76, 28), (260, 244)]):
            self.assertEqual(tile[y, x], 255)
            self.assertEqual(tile[160, 160], 0)
            self.assertEqual(tile[320 - y, x], 0)
        broken = np.hstack(tiles)
        broken[0, 1] = 255
        with self.assertRaisesRegex(ValueError, "clipped"):
            p.measure(broken, 1)
        broken[0, 1] = 7
        with self.assertRaisesRegex(ValueError, "binary"):
            p.measure(broken, 1)
        with self.assertRaisesRegex(ValueError, "geometry"):
            self.project(mesh.vertices, mesh.faces - 1, meta)

    def test_halfway_rounding_is_consistent_with_validation(self):
        import numpy as np

        tile = np.zeros((320, 320), dtype=np.uint8)
        tile[1:102, 1:275] = 255
        tile[1, 1:8] = 0
        self.assertEqual(int(np.count_nonzero(tile)), 27667)
        row = dict(width_cm=49.1, height_cm=55.3, depth_cm=31.7)
        row.update(p.measure(np.hstack([tile] * 3), p.pitch(row)))
        self.assertIs(type(row["side_projection_cm2"]), float)
        p.validate(row)
