"""Synthetic frame fragments for the photo-reviewed straight stretcher repair."""

from importlib.util import find_spec
import unittest


@unittest.skipUnless(all(find_spec(name) for name in ("numpy", "scipy", "manifold3d",
                                                      "fast_simplification", "trimesh")),
                     "Install katalog/requirements.txt for the geometry tests")
class StretcherTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        import trimesh

        parts = []
        for x in (-.085, .085):
            part = trimesh.creation.box(extents=(.086, .46, .075))
            parts.append(part.apply_translation((x, .23, 0)))
        model = trimesh.util.concatenate(parts)
        self.v = np.asarray(model.vertices)
        self.f = np.asarray(model.faces)
        self.rgb = np.tile([120, 90, 55], (len(self.v), 1))
        self.span = [-62, 96, 0, 62, 96, 0, 6]

    def test_bridge_connects_existing_parts_without_changing_bounds(self):
        import numpy as np
        from katalog.geometry import normals, regions, restore_stretchers

        self.assertEqual(regions(self.v, self.f)[0], 2)
        v, f, rgb = restore_stretchers(self.v, self.f, self.rgb, [self.span])
        self.assertEqual(regions(v, f)[0], 1)
        np.testing.assert_array_equal(v.min(0), self.v.astype("f").min(0))
        np.testing.assert_array_equal(v.max(0), self.v.astype("f").max(0))
        np.testing.assert_allclose(rgb, np.tile([120, 90, 55], (len(v), 1)))
        details = normals(v, f)[2]
        self.assertEqual(details["open_edges"], 0)
        self.assertEqual(details["nonmanifold_edges"], 0)
        _, _, no_rgb = restore_stretchers(self.v, self.f, None, [self.span])
        self.assertIsNone(no_rgb)

    def test_refuse_unsupported_geometry_and_free_ends(self):
        from katalog.geometry import restore_stretchers

        for segment in (
            [], [self.span[:6]], [self.span] * 5,
            [[-62, 96, 0, 62, 96, 0, float("nan")]],
            [[-62, 96, 0, 62, 96, 0, 20]],    # excessive radius
            [[-62, 96, 0, 62, 146, 0, 6]],    # diagonal
            [[-62, 300, 0, 62, 300, 0, 6]],   # too high
            [[-62, 96, 0, 0, 96, 0, 6]],      # ends in open air
            [[-110, 96, 0, -55, 96, 0, 6]],   # inside one solid
            [self.span, self.span],           # duplicate bridge
        ):
            with self.subTest(segment=segment), self.assertRaises(ValueError):
                restore_stretchers(self.v, self.f, self.rgb, segment)

    def test_bridge_cannot_leave_detached_geometry(self):
        import numpy as np
        from katalog.geometry import restore_stretchers

        n = len(self.v) // 2
        third = self.v[:n] + [0, 0, .15]
        v = np.vstack([self.v, third])
        f = np.vstack([self.f, self.f[(self.f < n).all(axis=1)] + len(self.v)])
        with self.assertRaisesRegex(ValueError, "disconnected"):
            restore_stretchers(v, f, None, [self.span])

    def test_back_rail_requires_a_short_gap_and_separate_review(self):
        from katalog.geometry import regions, restore_stretchers

        upper = [-52, 347, 0, 52, 347, 0, 6]
        v, f, _ = restore_stretchers(self.v, self.f, None, [], back_rails=[upper])
        self.assertEqual(regions(v, f)[0], 1)
        for bad in [self.span, [-62, 300, 0, 62, 300, 0, 6], [0, 300, -20, 0, 300, 20, 6]]:
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "Back rails"):
                restore_stretchers(self.v, self.f, None, [], back_rails=[bad])

    def test_bridge_cannot_cut_through_an_unrelated_upright(self):
        import numpy as np
        from katalog.geometry import restore_stretchers

        n = len(self.v) // 2
        third = self.v[:n].copy()
        third[:, 0] = (third[:, 0] + .085) * .2
        v = np.vstack([self.v, third])
        f = np.vstack([self.f, self.f[(self.f < n).all(axis=1)] + len(self.v)])
        with self.assertRaisesRegex(ValueError, "exactly one connection"):
            restore_stretchers(v, f, None, [self.span])
