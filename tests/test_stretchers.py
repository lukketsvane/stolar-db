"""Synthetic frame fragments for testing repairs to chair models."""

from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from katalog.inputs import write_json
from katalog.provenance import foot_adjustments, foot_fit, frame_repairs, geometry_reviews


class RepairRecords(unittest.TestCase):
    row = dict(id="example", height_cm=86, width_cm=54, depth_cm=49)
    span = [-91, 125.5, -8, 66, 127, -6, 6.5]

    def test_reviewed_foot_gaps_use_the_final_orientation(self):
        self.assertEqual(foot_adjustments(self.row, None), [])
        edit = dict(reason="Level the feet", feet_mm=[100, 0, 5, 11.25, 4], stretchers_mm=[self.span])
        entries = foot_adjustments(self.row, edit)
        self.assertEqual([entry["corner"] for entry in entries], ["-X -Z", "-X +Z", "+X -Z", "+X +Z"])
        self.assertEqual(entries[2], {"corner": "+X -Z", "gap_mm": 11.25, "fixed_above_mm": 100})
        self.assertEqual(foot_adjustments(self.row, dict(edit, restore_handedness=True)), entries)
        with self.assertRaisesRegex(ValueError, "overlaps"):
            foot_adjustments(self.row, dict(edit, feet_mm=[120, 0, 5, 11.25, 4]))
        with self.assertRaisesRegex(ValueError, "documented"):
            foot_adjustments(self.row, dict(edit, reason=""))

    def test_linked_supports_require_four_reviewed_feet(self):
        edit = dict(reason="Level the frame", feet_mm=[180, 9, 0, .01, 9.03])
        self.assertEqual(foot_fit(None), "unchanged")
        self.assertEqual(foot_fit({"reason": "Rotate the seat"}), "unchanged")
        self.assertEqual(foot_fit(edit), "separate_legs")
        linked = dict(edit, linked_feet=True)
        self.assertEqual(foot_fit(linked), "linked_frame")
        self.assertEqual(foot_adjustments(self.row, linked), foot_adjustments(self.row, edit))
        for bad in (dict(linked_feet=True), dict(edit, linked_feet=1), dict(edit, linked_feet=False)):
            with self.assertRaisesRegex(ValueError, "linked frame"):
                foot_adjustments(self.row, bad)
        self.assertEqual(foot_adjustments(self.row, dict(linked, stretchers_mm=[self.span])),
                         foot_adjustments(self.row, edit))
        with self.assertRaisesRegex(ValueError, "overlaps"):
            foot_adjustments(self.row, dict(linked, stretchers_mm=[[-90, 9, 0, 66, 10, 0, 6]]))

    def test_repair_anchors_are_in_final_mesh_coordinates(self):
        rail = [-86, 720, -192, 10, 720, -192, 5, 11, -5]
        edit = dict(reason="Join the rail.", back_rails_mm=[rail])
        with TemporaryDirectory() as folder:
            path = Path(folder)
            write_json(path / "geometry_review.json", {"a": edit, "b": edit})
            write_json(path / "foreground_review.json", {"a": {"mirror": True}, "c": {"mirror": True}})
            reviewed = geometry_reviews(path)
            self.assertTrue(reviewed["c"]["restore_handedness"])
            self.assertEqual(edit, reviewed["b"])
            self.assertEqual(reviewed["a"]["back_rails_mm"], [rail])
            reflected, = frame_repairs(self.row, reviewed["a"])
            ordinary, = frame_repairs(self.row, reviewed["b"])
            self.assertEqual(reflected, dict(ordinary, x1_mm=86, x2_mm=-10))
            write_json(path / "geometry_review.json", reviewed)
            with self.assertRaisesRegex(ValueError, "photo review"):
                geometry_reviews(path)

    def test_exported_frame_order_and_units(self):
        self.assertEqual(frame_repairs(self.row, None), [])
        self.assertEqual(frame_repairs(self.row, dict(reverse=True)), [])
        edits = dict(reason="Reviewed", uprights_mm=[[92, 602, -180, 92, 658, -180, 5]],
                     stretchers_mm=[self.span], back_rails_mm=[[-86, 720, -192, 10, 720, -192, 5]],
                     armrests_mm=[[183, 576, 8, 183, 580, 83, 10]])
        result = frame_repairs(self.row, edits)
        self.assertEqual([r["kind"] for r in result], ["stretcher", "back_rail", "upright", "armrest"])
        self.assertEqual(result[0], dict(kind="stretcher", x1_mm=-91, y1_mm=125.5, z1_mm=-8,
                                         x2_mm=66, y2_mm=127, z2_mm=-6, radius_mm=6.5,
                                         arc_y_mm=0, arc_z_mm=0))
        edits["back_rails_mm"][0].extend([11, -5])
        arc = frame_repairs(self.row, edits)[1]
        self.assertEqual((arc["arc_y_mm"], arc["arc_z_mm"]), (11, -5))
        for field in ["stretchers_mm", "uprights_mm", "armrests_mm"]:
            with self.assertRaises(ValueError):
                frame_repairs(self.row, {field: [self.span + [10, -8]], "reason": "Reviewed"})
        with self.assertRaises(ValueError):
            frame_repairs(self.row, dict(back_rails_mm=[[-90, 850, 0, 90, 850, 0, 6, 20, 0]], reason="Arc"))

    def test_invalid_spans_are_not_exported(self):
        for bad in [[self.span] * 2, [self.span[:-1]], [self.span[:-1] + [float('nan')]],
                    [[-300] + self.span[1:]], [[2, -10, 1, 0, 78, 1, 6]],
                    [[1, 1, 1, 1, 2, 1, 6]], [[True] + self.span[1:]]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                frame_repairs(self.row, dict(stretchers_mm=bad, reason="Reviewed"))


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

    def test_wide_central_stretcher_requires_two_embedded_ends(self):
        import numpy as np
        from katalog.geometry import normals, regions, restore_stretchers

        sides = self.v.copy()
        sides[:, 0] += np.sign(sides[:, 0]) * .15
        span = [-222, 136, 0, 222, 136, 0, 9]
        self.assertGreater((span[3] - span[0]) / 1000, .73 * np.ptp(sides[:, 0]))
        v, f, _ = restore_stretchers(sides, self.f, None, [span])
        self.assertEqual(regions(v, f)[0], 1)
        self.assertEqual(normals(v, f)[2]["open_edges"], 0)
        for bad in (
            [-222, 136, 15, 222, 136, 15, 9],  # outside the centre of the frame
            [-222, 136, 0, 222, 159, 0, 9],    # off level
            [-222, 136, 0, 222, 136, 0, 15],   # too thick for a wide span
            [-222, 136, 0, 199, 136, 0, 9],    # insufficient purchase at the right
            [-247, 136, 0, 247, 136, 0, 9],    # too wide
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                restore_stretchers(sides, self.f, None, [bad])

        # Even with centred anchors, the unsupported gap cannot exceed 80%.
        thin = sides.copy()
        thin[:, 0] = np.sign(thin[:, 0]) * (.226 + .049 * (np.abs(thin[:, 0]) > .235))
        with self.assertRaisesRegex(ValueError, "central gap"):
            restore_stretchers(thin, self.f, None, [[-238, 136, 0, 238, 136, 0, 9]])

    def test_back_rail_requires_a_short_gap_and_separate_review(self):
        from katalog.geometry import regions, restore_stretchers

        upper = [-52, 347, 0, 52, 347, 0, 6]
        v, f, _ = restore_stretchers(self.v, self.f, None, [], back_rails=[upper])
        self.assertEqual(regions(v, f)[0], 1)
        for bad in [self.span, [-62, 300, 0, 62, 300, 0, 6], [0, 300, -20, 0, 300, 20, 6]]:
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "Back rails"):
                restore_stretchers(self.v, self.f, None, [], back_rails=[bad])

    def test_armrest_joins_a_single_short_gap_on_one_side(self):
        import numpy as np
        from katalog.geometry import normals, regions, restore_stretchers

        # Two fragments running along Z, separated by 50 mm.
        arms = self.v[:, [2, 1, 0]].copy()
        arms[:, 0] += .20
        arms[:, 2] = -arms[:, 2]
        arms[:, 2] += np.sign(arms[:, 2]) * -.017
        arms[np.abs(arms[:, 2]) > .1, 2] *= 2  # Extend the outer ends, leaving the gap unchanged.
        span = [201, 318, -50, 197, 320, 50, 10]
        v, f, _ = restore_stretchers(arms, self.f, None, [], armrests=[span])
        self.assertEqual(regions(v, f)[0], 1)
        self.assertEqual(normals(v, f)[2]["open_edges"], 0)
        np.testing.assert_array_equal(np.ptp(v, axis=0), np.ptp(arms.astype("f").astype(float), axis=0))
        for bad in ([200, 92, -50, 200, 92, 50, 10], [200, 318, -50, -200, 318, 50, 10],
                    [200, 318, -90, 200, 318, 90, 10], [175, 318, -28, 225, 318, 28, 8]):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "Armrests"):
                restore_stretchers(arms, self.f, None, [], armrests=[bad])
        arms[:, 2] += np.sign(arms[:, 2]) * .012
        with self.assertRaisesRegex(ValueError, "65 mm"):
            restore_stretchers(arms, self.f, None, [], armrests=[span])

    def test_bowed_rail_preserves_anchor_points_and_reaches_reviewed_offset(self):
        import numpy as np
        from katalog.geometry import normals, regions, restore_stretchers

        upper = [-52, 347, 0, 52, 347, 0, 6]
        v, f, _ = restore_stretchers(self.v, self.f, None, [], back_rails=[upper + [17, -6]])
        self.assertEqual(regions(v, f)[0], 1)
        self.assertEqual(normals(v, f)[2]["open_edges"], 0)
        centre = v[np.isclose(v[:, 0], 0)]
        np.testing.assert_allclose((centre.min(0) + centre.max(0)) / 2, [0, .364, -.006], atol=1e-6)
        for arc in ([28, 0], [0, 0], [0], [0, float("nan")]):
            with self.assertRaises(ValueError):
                restore_stretchers(self.v, self.f, None, [], back_rails=[upper + arc])

    def test_only_short_bowed_ends_can_slope_into_a_post(self):
        from katalog.geometry import regions, restore_stretchers
        # Move the two inner faces closer together to make a short gap.
        v = self.v.copy()
        v[abs(v[:, 0]) < .06, 0] *= .3
        short = [-19, 308, 0, 19, 323, 0, 4]
        xyz, faces, _ = restore_stretchers(v, self.f, None, [], back_rails=[short + [3, 0]])
        self.assertEqual(regions(xyz, faces)[0], 1)
        for bad in (short, short + [0, 3], [-49, 308, 0, 49, 345, 0, 4, 3, 0],
                    [-19, 308, 0, 19, 327, 0, 4, 3, 0]):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "slope"):
                restore_stretchers(v, self.f, None, [], back_rails=[bad])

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

    def test_small_break_in_spindle_requires_two_aligned_ends(self):
        import numpy as np
        import trimesh
        from katalog.geometry import regions, restore_stretchers

        def spindle(gap):
            parts = []
            for y in [.2, .6 + gap]:
                box = trimesh.creation.box(extents=(.065, .40, .065))
                parts.append(box.apply_translation((0, y, 0)))
            model = trimesh.util.concatenate(parts)
            return np.asarray(model.vertices), np.asarray(model.faces)

        segment = [0, 380, 0, 0, 485, 0, 6]
        v, f = spindle(.04)
        points, faces, _ = restore_stretchers(v, f, None, [], uprights=[segment])
        self.assertEqual(regions(points, faces)[0], 1)
        with self.assertRaisesRegex(ValueError, "Uprights"):
            restore_stretchers(v, f, None, [], uprights=[self.span])
        with self.assertRaisesRegex(ValueError, "55 mm"):
            restore_stretchers(*spindle(.065), None, [], uprights=[segment])
