"""Small, synthetic test shapes exercise format checks without shipping any fixture mesh."""

import importlib.util
import shutil
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest

from katalog.common import ROOT
from katalog.catalogue import normalize
from test_catalogue import fact


def found(*names):
    return all(importlib.util.find_spec(name) is not None for name in names)


MESH = found("numpy", "scipy", "trimesh", "manifold3d", "fast_simplification", "PIL", "zstandard")


@unittest.skipUnless(MESH, "Install katalog/requirements.txt to test GLB processing")
class Assets(unittest.TestCase):
    def test_explicit_empty_mesh_filter_never_rebuilds_the_collection(self):
        import contextlib
        import io
        from unittest.mock import patch
        from katalog import meshes

        with TemporaryDirectory() as tmp:
            for option in ("--ids", "--museums"):
                args = ["meshes", tmp, "--raster", "unused.so", "--force", option]
                with self.subTest(option=option), patch("sys.argv", args), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as error:
                        meshes.main()
                    self.assertEqual(error.exception.code, 2)
                    self.assertEqual(list(Path(tmp).iterdir()), [])

    @classmethod
    def setUpClass(cls):
        import numpy as np
        import trimesh
        from katalog.geometry import process
        from katalog.inspect_glb import inspect

        cls.row = normalize(fact())
        mesh = trimesh.creation.icosphere(subdivisions=4)
        mesh.apply_scale([.45, .9, .5])
        mesh.visual.vertex_colors = np.array([160, 80, 30, 255], dtype=np.uint8)
        cls.blob, cls.metrics, cls.arrays = process(mesh.export(file_type="glb"), cls.row, "TripoSR", target=4000)
        cls.inspected = inspect(cls.blob, cls.row)

    def test_geometry_measures_from_glb_are_required_only_for_full_mesh(self):
        from katalog.inspect_glb import inspect
        from katalog.schema import MORPHOLOGY

        self.assertTrue(MORPHOLOGY.keys() <= self.inspected.keys())
        reduced = inspect(self.blob, self.row, measure_shape=False)
        self.assertFalse(MORPHOLOGY.keys() & reduced.keys())
        self.assertEqual({**reduced, **{k: self.inspected[k] for k in MORPHOLOGY}}, self.inspected)

    def test_reflected_photograph_is_unflipped_after_fitting(self):
        import numpy as np
        from katalog.common import digest
        from katalog.geometry import process
        from katalog.inspect_glb import inspect

        review = dict(method="TripoSR", threshold=11, reason="Preserve the thin supports", reference="museum",
                      image_sha256="a" * 64, source_mesh_sha256=digest(self.blob))
        correction = dict(restore_handedness=True, reason="Undo input reflection")
        _, expected, (v, f, n, colors) = process(self.blob, self.row, "TripoSR", reconstruction=review)
        data, stats, (points, faces, normals, rgb) = process(self.blob, self.row, "TripoSR",
                                                            reconstruction=review, correction=correction)
        np.testing.assert_array_equal(points, v * [-1, 1, 1])
        np.testing.assert_array_equal(faces, f[:, [0, 2, 1]])
        np.testing.assert_allclose(normals, n * [-1, 1, 1], atol=1e-6)
        np.testing.assert_array_equal(rgb, colors)
        for field in ("surface_area_m2", "solid_fraction", "vertices", "triangles"):
            self.assertEqual(stats[field], expected[field])
        inspect(data, dict(self.row, model_method=review["method"], reconstruction_threshold=review["threshold"],
                           reconstruction_note=review["reason"], archived_image_url=None,
                           geometry_note=correction["reason"], image_sha256=review["image_sha256"],
                           source_mesh_sha256=review["source_mesh_sha256"]))
        for method, source in (("Hunyuan3D-2", review), ("TripoSR", None)):
            with self.assertRaisesRegex(ValueError, "reflected input"):
                process(self.blob, self.row, method, correction=correction, reconstruction=source)

    def test_reviewed_yaw_matches_sides_before_fitting_dimensions(self):
        import numpy as np
        from itertools import product
        from katalog.geometry import fit, rotate_y

        row = dict(width_cm=48, height_cm=57, depth_cm=28)
        corners = np.array(list(product((-.24, .24), (0, .57), (-.14, .14))))
        native = rotate_y(corners, 154)
        fitted, stats = fit(native, row, keep_up=True, yaw_deg=-154)
        np.testing.assert_allclose(fitted, corners, atol=1e-10)
        self.assertEqual(stats["yaw_deg"], -154)
        self.assertEqual(stats["scale_ratio"], 1)
        for angle in (-181, 181, 3.5, True, "10"):
            with self.assertRaisesRegex(ValueError, "yaw"):
                fit(native, row, keep_up=True, yaw_deg=angle)
        with self.assertRaisesRegex(ValueError, "reverse"):
            fit(native, row, keep_up=True, yaw_deg=0, reverse=True)

    def test_feet_meet_the_floor_without_moving_the_seat_or_changing_dimensions(self):
        from itertools import product

        import numpy as np
        import trimesh
        from katalog.geometry import level_feet

        parts = [trimesh.creation.box([.6, .05, .5]).apply_translation([0, .475, 0])]
        gaps = [0, 14, 7, 2]
        for (x, z), mm in zip(product([-.25, .25], [-.20, .20]), gaps):
            part = trimesh.creation.box([.04, .45 - mm / 1000, .04])
            parts.append(part.apply_translation([x, .225 + mm / 2000, z]))
        shape = trimesh.util.concatenate(parts)
        v, f = np.asarray(shape.vertices), np.asarray(shape.faces)
        original = v.copy()
        fixed = level_feet(v, f, [95, *gaps])
        np.testing.assert_array_equal(v, original)
        np.testing.assert_array_equal(fixed[:, [0, 2]], v[:, [0, 2]])
        np.testing.assert_array_equal(fixed[v[:, 1] >= .095], v[v[:, 1] >= .095])
        np.testing.assert_allclose(np.ptp(fixed, axis=0), [.6, .5, .5])
        for x, z in product([-1, 1], repeat=2):
            foot = fixed[(x * v[:, 0] > 0) & (z * v[:, 2] > 0)]
            self.assertEqual(foot[:, 1].min(), 0)
        for spec in (True, [], [95, 0, float("nan"), 7, 2], [95, 0, -1, 7, 2],
                     [95, 0, 15, 7, 2], [50, *gaps], [210, *gaps]):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                level_feet(v, f, spec)
        with self.assertRaisesRegex(ValueError, "four separate"):
            level_feet(v[:-8], f[f.max(axis=1) < len(v) - 8], [95, *gaps])
        # A horizontal link between the two left feet forms a runner.
        low = np.where((v[:, 0] < 0) & (v[:, 1] < .02))[0]
        link = [low[0], low[1], low[-1]]
        with self.assertRaisesRegex(ValueError, "four separate"):
            level_feet(v, np.vstack([f, link]), [95, *gaps])

    def test_linked_lower_frame_has_continuous_fit_with_four_distinct_contacts(self):
        from itertools import product

        import numpy as np
        import trimesh
        from katalog.geometry import level_feet, level_frame

        parts = []
        gaps = [0, 13.004, 9.001, 1]
        for (x, z), mm in zip(product([-.25, .25], [-.20, .20]), gaps):
            leg = trimesh.creation.box([.04, .5 - mm / 1000, .04])
            parts.append(leg.apply_translation([x, .25 + mm / 2000, z]).subdivide().subdivide())
        shape = trimesh.util.concatenate(parts)
        v, f = np.asarray(shape.vertices), np.asarray(shape.faces)
        spec = [150, 0, 13, 9, 1]
        with self.assertRaisesRegex(ValueError, "links"):
            level_frame(v, f, spec)
        # Join two legs via a low rail with a central vertex on the Z axis.
        a, b, c, d = [np.argmin(np.linalg.norm(v - pos, axis=1))
                      for pos in product([-.27, -.23], [.13], [-.18, .18])]
        joined = np.vstack([v, [-.25, .131, 0]])
        faces = np.vstack([f, [a, b, len(v)], [b, d, len(v)], [d, c, len(v)], [c, a, len(v)]])
        with self.assertRaisesRegex(ValueError, "four separate"):
            level_feet(joined, faces, spec)
        fixed = level_frame(joined, faces, spec)
        np.testing.assert_array_equal(fixed[:, [0, 2]], joined[:, [0, 2]])
        high = joined[:, 1] >= .150
        np.testing.assert_array_equal(fixed[high], joined[high])
        np.testing.assert_allclose(np.ptp(fixed, axis=0), np.ptp(joined, axis=0))
        for x, z in product([-1, 1], repeat=2):
            corner = (x * joined[:, 0] > 0) & (z * joined[:, 2] > 0)
            self.assertEqual(fixed[corner, 1].min(), 0)
        # At midspan use the mean of the two measured gaps before rounding.
        mm = .5 * gaps[1]
        self.assertAlmostEqual(fixed[-1, 1], (131 - mm) * .15 / (150 - mm))
        with self.assertRaisesRegex(ValueError, "reviewed foot gaps"):
            level_frame(joined, faces, [150, 0, 11, 9, 1])
        # Connect the bottom of a pair to mimic a runner.
        foot = np.flatnonzero((joined[:, 0] < 0) & (joined[:, 1] < .02))
        with self.assertRaisesRegex(ValueError, "isolated"):
            level_frame(joined, np.vstack([faces, foot[[0, 1, -1]]]), spec)

    def test_level_only_a_reviewed_flat_seat_and_parallel_supports(self):
        from itertools import product

        import numpy as np
        from katalog.geometry import level_stool, process

        # The reference seat spans half a metre. Simulate height drift from
        # an oblique view and a common sideways drift in the supports.
        points, faces = [], []
        for x, z in product(range(21), repeat=2):
            points.append([x / 40 - .25, .5, z / 40 - .25])
            if x and z:
                i = len(points) - 1
                faces.extend([(i - 22, i - 21, i), (i - 22, i, i - 1)])
        for x, z in product((-.18, .18), repeat=2):
            for h in (0., .11, .24, .37, .50):
                for dx, dz in product((-.01, .01), repeat=2):
                    points.append([x + dx + .04 * h, h / 2, z + dz])
        v, f = np.array(points), np.array(faces)
        v[:, 1] *= .94 + .1 * v[:, 0] + .14 * v[:, 2]
        before = v.copy()
        corrected = level_stool(v, f, "seat_and_legs")
        np.testing.assert_array_equal(v, before)
        np.testing.assert_allclose(corrected[:441, 1], .5, atol=1e-10)
        np.testing.assert_allclose(np.ptp(corrected, 0), [.5, .5, .5])
        np.testing.assert_allclose(corrected[441::20, 1], 0.)
        np.testing.assert_allclose(corrected[441::20, 0], corrected[457::20, 0], atol=1e-10)
        self.assertAlmostEqual(level_stool(v, f, "seat")[457, 0] - v[441, 0], .02)
        with self.assertRaisesRegex(ValueError, "flat seat"):
            level_stool(v, f[:50], "seat")
        with self.assertRaisesRegex(ValueError, "four narrow"):
            level_stool(v[:-20], f, "seat_and_legs")
        with self.assertRaisesRegex(ValueError, "reviewed square"):
            level_stool(v * [1, 1, .8], f, "seat")
        rectangular = v * [1, 1, .8]
        table = level_stool(rectangular, f, "rectangular_seat")
        np.testing.assert_allclose(table[:441, 1], .5, atol=1e-10)
        np.testing.assert_allclose(table[:, [0, 2]], rectangular[:, [0, 2]], atol=1e-10)
        both = level_stool(rectangular, f, "rectangular_seat_and_legs")
        np.testing.assert_allclose(both[441::20, 1], 0.)
        np.testing.assert_allclose(both[441::20, 0], both[457::20, 0], atol=1e-10)
        np.testing.assert_allclose(np.ptp(both, 0), [.5, .5, .4])
        with self.assertRaisesRegex(ValueError, "reviewed rectangular"):
            level_stool(v * [1, 1, .15], f, "rectangular_seat")
        with self.assertRaisesRegex(ValueError, "reviewed square"):
            level_stool(v, f, True)
        shifted = v.copy()
        shifted[441:461, 0] += np.repeat([0, 0, .013, .026, .04], 4)
        with self.assertRaisesRegex(ValueError, "do not share"):
            level_stool(shifted, f, "seat_and_legs")
        with self.assertRaisesRegex(ValueError, "separate review"):
            process(self.blob, self.row, "TripoSR", correction=dict(level_top="seat", reason="Level seat"))
    def test_process_records_explicit_front_and_rescores_fit(self):
        from katalog.geometry import process
        from katalog.inspect_glb import inspect

        correction = dict(yaw_deg=0, reason="Orient the front edge")
        data, stats, _ = process(self.blob, self.row, "TripoSR", correction=correction)
        self.assertEqual(stats["yaw_deg"], 0)
        self.assertGreaterEqual(stats["symmetry_residual"], 0)
        self.assertGreaterEqual(stats["back_offset"], 0)
        inspect(data, {**self.row, "geometry_note": correction["reason"]})

    def test_embedded_replacement_matches_catalogue(self):
        from katalog.common import digest
        from katalog.geometry import process
        from katalog.inspect_glb import inspect
        review = dict(method="TripoSR", threshold=17, reason="Recover thin supports", reference="museum",
                      image_sha256="b" * 64, source_mesh_sha256=digest(self.blob))
        data, _, _ = process(self.blob, self.row, "TripoSR", reconstruction=review)
        published = dict(self.row, model_method=review["method"], reconstruction_threshold=review["threshold"],
                         reconstruction_note=review["reason"], archived_image_url=None, geometry_note=None,
                         image_sha256=review["image_sha256"], source_mesh_sha256=review["source_mesh_sha256"])
        inspect(data, published)
        for change in (dict(reconstruction_threshold=25), dict(image_sha256="a" * 64),
                       dict(geometry_note="New rotation"), dict(reconstruction_note=None)):
            with self.assertRaises(ValueError):
                inspect(data, {**published, **change})

    def test_embedded_metadata_and_scale(self):
        from katalog.inspect_glb import inspect, unpack
        import numpy as np
        doc, v, n, f, colors = unpack(self.blob)
        self.assertEqual(doc["asset"]["extras"]["accession"], self.row["accession"])
        self.assertTrue(self.inspected["vertex_colors"])
        self.assertEqual(self.inspected["sha256"], self.metrics["sha256"])
        self.assertEqual(self.inspected["open_edges"], 0)
        self.assertEqual(self.inspected["nonmanifold_edges"], 0)
        self.assertEqual(self.inspected["zero_area_triangles"], 0)
        self.assertEqual(self.inspected["components"], 1)
        self.assertEqual(self.inspected["largest_component_fraction"], 1)
        self.assertLessEqual(len(f), 4000)
        self.assertTrue(np.allclose(np.ptp(v, axis=0), [.413, .81, .48]))
        for key, value in [("id", "CH-8"), ("title", "A different object"), ("image_credit", "Other"),
                           ("width_cm", 44), ("height_cm", 30)]:
            with self.assertRaises(ValueError):
                inspect(self.blob, dict(self.row, **{key: value}))
        for partial in [b"", self.blob[:-12], b"x" * 8 + self.blob[8:]]:
            with self.assertRaises(ValueError):
                unpack(partial)

    def test_open_edges_and_duplicate_geometry(self):
        from katalog.geometry import encode
        from katalog.inspect_glb import inspect, shape_hash, unpack
        import numpy as np
        doc, v, n, f, _ = unpack(self.blob)
        with self.assertRaises(ValueError):
            inspect(encode(v, f[1:], n, None, doc["asset"]["extras"]), self.row)
        orig = v.astype(float)
        # Reordering, translating and scaling cannot manufacture new objects.
        self.assertEqual(shape_hash(orig), shape_hash(orig[::-1] * [2, 3, 4] + [4, 4, 4]))
        changed = orig.copy()
        changed[10] += .1
        self.assertNotEqual(shape_hash(orig), shape_hash(changed))

    def test_final_shells_weighted_by_area(self):
        import numpy as np
        from katalog.inspect_glb import surface_parts
        # A large, coarsely triangulated part and a smaller, denser part.
        faces = np.array([[0, 1, 2], [3, 4, 5], [6, 4, 3], [0, 7, 1], [6, 8, 4]])
        parts = surface_parts(9, faces, np.array([5., 1., 1., 4., 1.]))
        self.assertEqual(parts, {"components": 2, "largest_component_fraction": .75})

    def test_remove_only_insignificant_shells(self):
        import numpy as np
        import trimesh
        from katalog.geometry import trim_residue

        def clean(small, shift):
            big = trimesh.creation.box(extents=[1., 1., 1.])
            other = trimesh.creation.box(extents=[small] * 3)
            other.apply_translation([shift, 0., 0.])
            obj = trimesh.util.concatenate([big, other])
            rgb = np.r_[np.zeros((8, 3)), np.ones((8, 3))]
            return trim_residue(np.asarray(obj.vertices), np.asarray(obj.faces), rgb)

        v, f, c, stats = clean(.01, .1)
        self.assertEqual((len(v), len(f), len(c)), (8, 12, 8))
        self.assertFalse(c.any())
        self.assertEqual(stats["removed_small_shells"], 1)
        # Keep extent-defining details as well as substantial interior parts.
        self.assertEqual(clean(.01, .6)[3], {})
        self.assertEqual(clean(.1, .2)[3], {})

    def test_detail_options(self):
        from katalog.geometry import process
        from katalog.inspect_glb import inspect
        for method in ("fine", "wire"):
            data, _, _ = process(self.blob, self.row, "TripoSR",
                                 correction={"detail": method, "reason": "Test thin structures"})
            self.assertEqual(inspect(data, self.row)["components"], 1)
        with self.assertRaises(ValueError):
            process(self.blob, self.row, "TripoSR", correction={"detail": "invalid"})

    def test_reviewed_trimming_and_removal(self):
        import numpy as np
        import trimesh
        from katalog.geometry import remove_background, reduce_mesh, normals
        from katalog.common import fingerprint
        main = trimesh.creation.box([.4, .6, .38])
        main.apply_translation([0, .3, 0])
        pad = trimesh.creation.box([.11, .01, .16])
        pad.apply_translation([.03, -.04, 0])
        model = trimesh.util.concatenate([main, pad])
        xyz, faces, _, metrics = reduce_mesh(np.asarray(model.vertices), np.asarray(model.faces),
                                             None, main_only=True)
        self.assertEqual(metrics["components"], 1)
        self.assertTrue(0 < metrics["discarded_area_fraction"] < .08)
        self.assertTrue(np.allclose(np.ptp(xyz, axis=0), [.4, .6, .38]))
        cut = [[-.3, -.1, -.3], [.3, .012, .3]]
        v, f, _ = remove_background(xyz, faces, None, cut)
        self.assertTrue(np.allclose(np.ptp(v, axis=0), [.4, .6, .38]))
        self.assertEqual(normals(v, f)[2]["open_edges"], 0)
        with self.assertRaises(ValueError):
            remove_background(xyz, faces, None, [[-.3, -.1, -.3], [.3, .2, .3]])
        self.assertNotEqual(fingerprint(self.row, None), fingerprint(self.row, None, {"remove_box_m": cut}))

    def test_reviewed_cut_boxes_share_original_coordinates_and_a_volume_limit(self):
        import numpy as np
        import trimesh
        from katalog.geometry import normals, process, remove_background

        mesh = trimesh.creation.box([1., 1., 1.])
        args = (np.asarray(mesh.vertices), np.asarray(mesh.faces), None)
        floor = [[-1, -1, -1], [1, -.48, 1]]
        notch = [[-.2, .38, .4], [.2, .42, .6]]
        v, f, _ = remove_background(*args, floor, notch)
        self.assertTrue(np.allclose(np.ptp(v, axis=0), [1., 1., 1.]))
        self.assertEqual(normals(v, f)[2]["open_edges"], 0)
        # A point at the bottom of the notch is rescaled only once at the end.
        self.assertTrue(np.isclose(v[:, 1], (.38 + .48) / .98 - .5).any())
        for other in (floor, [[-1, .455, -1], [1, 1, 1]], [[0, 1], [2, 3]]):
            with self.assertRaises(ValueError):
                remove_background(*args, floor, other)
        for edit in ({"remove_box_m": floor, "remove_boxes_m": [floor, notch]},
                     {"remove_boxes_m": []}, {"remove_boxes_m": [floor, notch]}):
            with self.assertRaises(ValueError):
                process(self.blob, self.row, "TripoSR", correction=edit)

    def test_box_selects_only_one_complete_piece(self):
        import numpy as np
        import trimesh
        from katalog.geometry import isolate_fragment

        main = trimesh.creation.box([1., 1., 1.])
        piece = trimesh.creation.box([.06, .25, .1])
        piece.apply_translation([.6, 0, 0])
        relief = piece.copy()
        relief.apply_translation([0, .35, 0])
        model = trimesh.util.concatenate([main, piece, relief])
        v, f = np.asarray(model.vertices), np.asarray(model.faces)
        keep, faces, report = isolate_fragment(v, f, [[.55, -.2, -.2], [.65, .2, .2]])
        expected = trimesh.util.concatenate([main, relief])
        np.testing.assert_array_equal(v[keep], expected.vertices)
        np.testing.assert_array_equal(faces, expected.faces)
        self.assertEqual(report["components"], 2)
        self.assertGreater(report["largest_component_fraction"], .95)
        for box, reason in [
            ([[.55, -.2, -.2], [.65, 0, .2]], "complete fragment"),
            ([[.55, -.2, -.2], [.65, .55, .2]], "one detached"),
            ([[-.55, -.55, -.55], [.55, .55, .55]], "exceeds"),
            ([[1., 1., 1.], [0., 0., 0.]], "Invalid"),
        ]:
            with self.assertRaisesRegex(ValueError, reason):
                isolate_fragment(v, f, box)

    def test_separate_catalogued_object_preserves_whole_surface(self):
        import numpy as np
        import trimesh
        from katalog.geometry import single_object

        left = trimesh.creation.box([.5, .8, .48])
        right = trimesh.creation.box([.45, .44, .45])
        right.apply_translation([.9, -.18, 0])
        model = trimesh.util.concatenate([left, right])
        v, f = np.asarray(model.vertices), np.asarray(model.faces)
        choice = dict(axis="x", plane_m=.5, side="high", source_sha256="a" * 64)
        for side, source in (("low", left), ("high", right)):
            keep, faces, report = single_object(v, f, dict(choice, side=side), "a" * 64)
            np.testing.assert_array_equal(v[keep], source.vertices)
            np.testing.assert_array_equal(faces, source.faces)
            self.assertEqual(report["components"], 1)
        for invalid in [dict(axis="X"), dict(side="any"), dict(plane_m=float("nan")),
                        dict(plane_m=0), dict(plane_m=-2), dict(plane_m=.25), dict(source_sha256="b" * 64)]:
            with self.assertRaises(ValueError):
                single_object(v, f, {**choice, **invalid}, "a" * 64)
        debris = trimesh.creation.box([.01] * 3)
        debris.apply_translation([.7, 0, 0])
        for extra, message in [([left, debris], "substantial"), ([left, right, debris], "exactly two")]:
            invalid = trimesh.util.concatenate(extra)
            with self.assertRaisesRegex(ValueError, message):
                single_object(invalid.vertices, invalid.faces, choice, "a" * 64)
        right.invert()
        mixed = trimesh.util.concatenate([left, right])
        with self.assertRaisesRegex(ValueError, "winding"):
            single_object(mixed.vertices, mixed.faces, choice, "a" * 64)

    def test_object_selection_refits_only_the_chosen_object(self):
        import numpy as np
        import trimesh
        from katalog.common import digest
        from katalog.geometry import process
        from katalog.inspect_glb import inspect

        first = trimesh.creation.box([.48, .9, .48])
        second = first.copy()
        second.apply_translation([0, 1.3, 0])
        first.visual.vertex_colors = [210, 45, 10, 255]
        second.visual.vertex_colors = [20, 60, 150, 255]
        blob = trimesh.util.concatenate([first, second]).export(file_type="glb")
        choice = dict(axis="y", plane_m=self.row["height_cm"] / 200, side="high", source_sha256=digest(blob))
        review = dict(keep_object=choice, reason="Retain the upper of two separate objects")
        data, metrics, (v, _, _, rgb) = process(blob, self.row, "TripoSR", correction=review)
        np.testing.assert_allclose(np.ptp(v, axis=0),
                                   [self.row[k + "_cm"] / 100 for k in ("width", "height", "depth")])
        self.assertTrue(np.all(rgb[:, 2] > rgb[:, 0]))
        self.assertEqual(metrics["selected_object_area_fraction"], .5)
        self.assertEqual(inspect(data, {**self.row, "geometry_note": review["reason"]})["components"], 1)
        for wrong in [dict(review, main_only=True), dict(review, reason=""), dict(review, shells="debris")]:
            with self.assertRaisesRegex(ValueError, "separate documented"):
                process(blob, self.row, "TripoSR", correction=wrong)

    def test_enclosed_shell_and_reviewed_debris(self):
        import numpy as np
        import trimesh
        from katalog.geometry import retain_body

        def keep(outer, inner, mode="enclosed"):
            model = trimesh.util.concatenate([outer, inner])
            rgb = np.full((len(model.vertices), 3), 123, dtype=np.uint8)
            return retain_body(np.asarray(model.vertices), np.asarray(model.faces), rgb, mode)

        body = trimesh.creation.box([1, 1, 1])
        inside = trimesh.creation.box([.3, .3, .3])
        with self.assertRaisesRegex(ValueError, "inward-facing"):
            keep(body, inside)
        inside.invert()
        points, triangles, colors = keep(body, inside)
        np.testing.assert_array_equal(points, body.vertices)
        np.testing.assert_array_equal(triangles, body.faces)
        self.assertEqual(len(colors), len(points))
        # A tiny shell in the corner of a sphere's box lies outside its solid.
        ball = trimesh.creation.icosphere(subdivisions=2, radius=.5)
        piece = trimesh.creation.box([.02, .02, .02])
        piece.apply_translation([.45, .45, .45])
        self.assertEqual(len(keep(ball, piece, "debris")[0]), len(ball.vertices))
        piece.invert()
        with self.assertRaisesRegex(ValueError, "fully enclosed"):
            keep(ball, piece)
        with self.assertRaisesRegex(ValueError, "exceed"):
            keep(body, inside, "debris")
        inside.apply_translation([0, .55, 0])
        with self.assertRaisesRegex(ValueError, "bounds"):
            keep(body, inside)

    def test_web_derivative(self):
        from katalog.inspect_glb import unpack
        from katalog.lod import prepare
        reduced, check, level = prepare(self.blob, self.row, self.inspected, target=1700)
        doc, *_ = unpack(reduced)
        self.assertEqual(doc["asset"]["extras"]["archival_sha256"], self.inspected["sha256"])
        self.assertLessEqual(check["triangles"], self.inspected["triangles"])
        self.assertEqual(check["zero_area_triangles"], 0)
        self.assertEqual(check["components"], self.inspected["components"])
        self.assertNotEqual(check["sha256"], self.inspected["sha256"])

    def test_web_derivative_retries_even_a_small_detached_piece(self):
        from unittest.mock import patch
        from katalog.lod import prepare
        from katalog.inspect_glb import inspect

        def detached(blob, row, *, measure_shape):
            self.assertFalse(measure_shape)
            report = inspect(blob, row, measure_shape=measure_shape)
            if report["triangles"] <= 1700:
                report.update(components=2, largest_component_fraction=.999)
            return report

        with patch("katalog.lod.inspect", side_effect=detached) as inspected:
            _, check, level = prepare(self.blob, self.row, self.inspected, target=1700)
        self.assertGreaterEqual(inspected.call_count, 2)
        self.assertNotEqual(level, "1700")
        self.assertEqual(check["components"], 1)

    def test_draco_preserves_touching_surfaces_and_small_triangles(self):
        if not shutil.which("node") or not (ROOT / "katalog/node_modules/draco3dgltf").is_dir():
            self.skipTest("Install katalog/package-lock.json for Draco tests")
        import json
        import numpy as np
        import struct
        from katalog.geometry import encode

        # Two closed tetrahedra share a point. One edge is shorter than
        # the quantization step of the default 14-bit position encoder.
        v = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.], [0., 0., 1.],
                      [-.000004, 0., 0.], [0., -.5, 0.], [0., 0., -.5]])
        f = np.array([[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]])
        faces = np.vstack([f, np.array([0, 4, 5, 6])[f[:, ::-1]]])
        data = encode(v, faces, np.tile([0., 1., 0.], (len(v), 1)), None, {"id": "T1"})
        with TemporaryDirectory() as folder:
            src, dst = Path(folder) / "source", Path(folder) / "web"
            src.mkdir()
            (src / "T1.glb").write_bytes(data)
            command = ["node", ROOT / "katalog/web-model.cjs", src, dst]
            report = json.loads(subprocess.run(command, capture_output=True, check=True).stdout)
            self.assertEqual(report["components"], 1)
            blob = (dst / "T1.glb").read_bytes()
            doc = json.loads(blob[20:20 + struct.unpack_from("<I", blob, 12)[0]])
            self.assertEqual(doc["accessors"][0]["count"], len(v))
            self.assertEqual(doc["accessors"][-1]["count"], faces.size)

    def test_draco_round_trip_and_reuse(self):
        if not shutil.which("node") or not (ROOT / "katalog/node_modules/draco3dgltf").is_dir():
            self.skipTest("Install katalog/package-lock.json for Draco tests")
        from katalog.common import hashfile
        from katalog.lod import prepare
        import json
        with TemporaryDirectory() as folder:
            src, dst = Path(folder) / "source", Path(folder) / "web"
            src.mkdir()
            name = self.row["id"] + ".glb"
            reduced, _, _ = prepare(self.blob, self.row, self.inspected, target=1700)
            (src / name).write_bytes(reduced)
            command = ["node", ROOT / "katalog/web-model.cjs", src, dst]
            first = json.loads(subprocess.run(command, capture_output=True, check=True).stdout)
            second = json.loads(subprocess.run(command, capture_output=True, check=True).stdout)
            self.assertEqual(first, second)
            self.assertEqual(first["sha256"], hashfile(dst / name))
            self.assertEqual(first["parent_sha256"], hashfile(src / name))
            (dst / name).write_bytes((dst / name).read_bytes()[:-1])
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)

    def test_preview(self):
        if not shutil.which("g++"):
            self.skipTest("C++17 compiler unavailable")
        from katalog.preview import renderer, webp
        from katalog.check_assets import verify
        from katalog.common import digest
        with TemporaryDirectory() as folder:
            lib = Path(folder) / "raster.so"
            subprocess.run(["g++", "-fPIC", "-std=c++17", "-shared", "-O2", str(ROOT / "katalog/raster.cpp"),
                            "-o", str(lib)], check=True)
            image = webp(renderer(lib)(self.arrays))
            metrics = dict(self.metrics, id=self.row["id"], preview_sha256=digest(image), signature="test")
            report = verify(self.row, metrics, self.blob, image)
            self.assertGreater(report["preview_coverage"], .01)
            with self.assertRaises(ValueError):
                verify(self.row, metrics, self.blob, image[:-2])

    @unittest.skipUnless(found("pyarrow") and shutil.which("g++"), "PyArrow and C++17 required")
    def test_elevations_keep_model_identity_and_shared_scale(self):
        from io import BytesIO
        import numpy as np
        import pyarrow.parquet as pq
        from PIL import Image
        from katalog import elevations, projections
        from katalog.common import digest
        from katalog.preview import renderer
        from test_database import sample

        with TemporaryDirectory() as directory:
            folder = Path(directory)
            lib = folder / "raster.so"
            subprocess.run(["g++", "-fPIC", "-std=c++17", "-shared", "-O2", str(ROOT / "katalog/raster.cpp"),
                            "-o", str(lib)], check=True)
            with self.assertRaisesRegex(ValueError, "shared scale"):
                renderer(lib)(self.arrays, span=.001)
            row = sample(self.row["id"], "A", "001")
            row["model_sha256"] = digest(self.blob)
            models = folder / "models"
            models.mkdir()
            row["model_path"] = "models/" + row["id"] + ".glb"
            (folder / row["model_path"]).write_bytes(self.blob)
            projections.attach([row], folder)
            projections.validate(row)
            path = folder / "views" / "train.parquet"
            hashes = elevations.write(folder, [row], path, lib)
            elevations.check(path, [row], hashes)
            table = pq.read_table(path)
            self.assertIn(b'"_type":"Image"', table.schema.metadata[b"huggingface"])
            value, = table.to_pylist()
            self.assertEqual(value["views_sha256"], digest(value["views"]["bytes"]))
            self.assertEqual(value["silhouettes_sha256"], digest(value["silhouettes"]["bytes"]))
            projections.check(value["silhouettes"]["bytes"], row)
            with self.assertRaisesRegex(ValueError, "disagree"):
                projections.check(value["silhouettes"]["bytes"], dict(row, front_projection_cm2=0))
            with self.assertRaisesRegex(ValueError, "format"):
                projections.check(value["views"]["bytes"], row)
            with Image.open(BytesIO(value["views"]["bytes"])) as im:
                self.assertEqual(im.size, (3 * elevations.SIZE, elevations.SIZE))
                mask = np.asarray(im).min(axis=2) < 205
                heights = [np.ptp(np.where(panel)[0]) for panel in np.hsplit(mask, 3)]
                self.assertLessEqual(np.ptp(heights), 2)
            with self.assertRaisesRegex(ValueError, "Mismatched elevation"):
                elevations.check(path, [dict(row, title="Other")], hashes)
            with self.assertRaisesRegex(ValueError, "Mismatched elevation"):
                elevations.check(path, [row], {row["id"]: "0" * 64})
            with self.assertRaisesRegex(ValueError, "Changed model"):
                elevations.write(folder, [dict(row, model_sha256="0" * 64)], folder / "other.parquet", lib)

    def test_image_fingerprint(self):
        import io
        from PIL import Image
        from katalog.photo_audit import signature
        a, b = io.BytesIO(), io.BytesIO()
        img = Image.new("RGB", (100, 50), "#c9853c")
        img.save(a, format="PNG", compress_level=1)
        img.save(b, format="PNG", compress_level=9)
        self.assertNotEqual(a.getvalue(), b.getvalue())
        self.assertEqual(signature(a.getvalue())[:3], signature(b.getvalue())[:3])


@unittest.skipUnless(found("cv2", "numpy", "onnxruntime"), "Install reconstruction dependencies")
class Segmentation(unittest.TestCase):
    def test_wall_trim_and_translucent_upholstery(self):
        import numpy as np
        from katalog.foreground import prepare
        picture = np.full((100, 120, 3), 128, np.uint8)
        mask = np.zeros((100, 120), np.uint8)
        mask[10:90, 20:100] = 255
        mask[22:28, 98:118] = 245
        mask[22:52, 55:72] = 106
        before = mask.copy()
        _, alpha = prepare(picture, mask, fill=[[.5, .3]], fill_threshold=218,
                           include=[[[21, 85], [29, 85], [29, 96], [21, 96]]],
                           exclude=[[[100, 20], [119, 20], [119, 31], [100, 31]]])
        self.assertEqual(alpha[30, 60], 255)
        self.assertEqual(alpha[24, 111], 0)
        self.assertEqual(alpha[24, 99], 255)
        self.assertEqual(alpha[93, 24], 255)
        np.testing.assert_array_equal(mask, before)
        for options in (dict(fill_threshold=256), dict(exclude=[[[0, 1], [120, 1], [0, 1]]]),
                        dict(exclude=[[[10, 10], [100, 10], [100, 90]]])):
            with self.assertRaises(ValueError):
                prepare(picture, mask, **options)

    def test_traced_panel_is_bound_to_the_checked_coordinates_and_area(self):
        import numpy as np
        from katalog.foreground import prepare
        image = np.full((100, 120, 3), 33, np.uint8)
        mask = np.zeros((100, 120), np.uint8)
        mask[68:89, 21:98] = 255
        panel = dict(size=[120, 100], pixels=2000, polygons=[[[32, 19], [71, 19], [71, 68], [32, 68]]])
        view, alpha = prepare(image, mask, panel=panel)
        self.assertEqual(alpha[30, 50], 255)
        self.assertEqual(alpha[74, 92], 255)
        self.assertEqual(alpha[30, 75], 0)
        self.assertEqual(mask[30, 50], 0)
        self.assertTrue((view[256, 256] == 33).all())
        full = [[[0, 0], [119, 0], [119, 99], [0, 99]]]
        for bad in (dict(size=[100, 120]), dict(pixels=1999), dict(pixels=12000, polygons=full),
                    dict(polygons=[[[2, 12], [120, 2], [19, 22]]])):
            with self.assertRaises(ValueError):
                prepare(image, mask, panel={**panel, **bad})

    def test_shadow_tracing_preserves_foreground_and_is_bounded(self):
        import numpy as np
        from katalog.foreground import prepare
        image = np.zeros((100, 120, 3), np.uint8)
        mask = np.zeros((100, 120), np.uint8)
        mask[5:95, 10:110] = 255
        shadow = dict(size=[120, 100], pixels=1600, polygons=[[[40, 55], [79, 55], [79, 94], [40, 94]]])
        _, alpha = prepare(image, mask, shadow=shadow)
        self.assertEqual((alpha[77, 49], alpha[77, 80], mask[77, 49]), (0, 255, 255))
        mask[5:55, :] = 0
        with self.assertRaisesRegex(ValueError, "too much foreground"):
            prepare(image, mask, shadow=shadow)

    def test_silhouette_retains_openings_and_requires_source_overlap(self):
        import numpy as np
        from katalog.foreground import prepare
        image = np.zeros((100, 120, 3), np.uint8)
        mask = np.zeros(image.shape[:2], np.uint8)
        mask[5:75, 10:110] = 255
        mask[30:36, 50:60] = 0
        outline = dict(size=[120, 100], pixels=3000, polygons=[[[30, 20], [89, 20], [89, 69], [30, 69]]])
        _, alpha = prepare(image, mask, silhouette=outline)
        self.assertEqual((alpha[32, 54], alpha[10, 20], alpha[24, 31]), (0, 0, 255))
        self.assertEqual(mask[10, 20], 255)
        for points in ([[30, 50], [89, 50], [89, 99], [30, 99]],
                       [[30, 20], [39, 20], [39, 29], [30, 29]]):
            with self.assertRaisesRegex(ValueError, "does not match the foreground"):
                prepare(image, mask, silhouette={**outline, "polygons": [points],
                                                 "pixels": 3000 if points[0][1] == 50 else 100})

    def test_protected_fill(self):
        import numpy as np
        from katalog.foreground import prepare
        image = np.zeros((100, 100, 3), dtype=np.uint8)
        mask = np.zeros((100, 100), dtype=np.uint8)
        mask[10:90, 10:90] = 255
        mask[30:45, 30:60] = 0
        prepared, alpha = prepare(image, mask, fill=[(.4, .4)])
        self.assertEqual(prepared.shape, (512, 512, 3))
        self.assertEqual(alpha[40, 40], 255)
        self.assertEqual(alpha[4, 4], 0)
        with self.assertRaises(ValueError):
            prepare(image, mask, fill=[(.02, .02)])
        with self.assertRaises(ValueError):
            prepare(image, mask, fill=[(.6, .6)])
        with self.assertRaises(ValueError):
            prepare(image, mask, ratio=1.2)


if __name__ == "__main__":
    unittest.main()
