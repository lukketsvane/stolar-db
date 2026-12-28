"""Synthetic controls for the STOLAR surface comparison."""
from importlib.util import find_spec
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from katalog import surfaces as s
from katalog.common import ROOT, digest

MESH = all(find_spec(k) for k in ("numpy", "trimesh", "scipy"))


@unittest.skipUnless(MESH and shutil.which("g++"), "Surface sampling requires a C++17 compiler and mesh packages")
class Sampler(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        lib = Path(tmp.name) / "raster.so"
        subprocess.run(["g++", "-std=c++17", "-O3", "-fPIC", "-shared", str(ROOT / "katalog/raster.cpp"),
                        "-o", str(lib)], check=True)
        cls.sample = staticmethod(s.sampler(lib))

    def test_upper_envelope_and_ground_zero(self):
        import numpy as np
        import trimesh

        # Full floor plate, a central seat, two raised arms and a narrow back.
        boxes = [([.6, .01, .6], [0, .005, 0]), ([.4, .04, .4], [0, .41, 0]),
                 ([.6, .6, .03], [0, .6, -.285]), ([.04, .1, .45], [-.28, .62, 0]),
                 ([.04, .1, .45], [.28, .62, 0])]
        m = trimesh.util.concatenate([trimesh.creation.box(ext).apply_translation(pos) for ext, pos in boxes])
        grid = self.sample(m.vertices, m.faces)
        self.assertEqual(grid.shape, (96, 96))
        self.assertEqual([grid[0, 48], grid[48, 0], grid[-1, 48], grid[48, 48]], [900, 670, 10, 430])
        np.testing.assert_array_equal(grid, self.sample(m.vertices, m.faces[::-1, ::-1]))
        result = s.measure(grid)
        self.assertEqual(result, dict(central_hits=2304, surface_status="ok", p10_cm=43, p90_cm=43,
                                      surface_cm=43, inner_cm=43, outer_cm=43))

    def test_ramp_above_a_hole_is_interpolated_at_ray_centres(self):
        import numpy as np

        # One triangle covers half the box. Height varies along both axes.
        v = np.array([[0, 0, 0], [1, .192, 0], [0, .384, 2]])
        grid = self.sample(v, np.array([[0, 1, 2]]))
        z, x = np.indices((96, 96))
        expected = np.where(x + z <= 95, 2*x + 4*z + 3, s.MISSING)
        np.testing.assert_array_equal(grid, expected)
        self.assertEqual(s.measure(grid)["surface_status"], "uneven")
        for faces in (np.array([[-1, 0, 2]]), np.array([[1., 0., 2.]]), np.array([[0, 1, 3]])):
            with self.assertRaisesRegex(ValueError, "geometry"):
                self.sample(v, faces)
        with self.assertRaisesRegex(ValueError, "floor"):
            self.sample(v + [0, .01, 0], np.array([[0, 1, 2]]))

    def test_openings_and_scattered_floor_hits(self):
        import numpy as np

        # A triangle at floor level is a real hit, distinct from a missed ray.
        v = np.array([[0, 0, 0], [1, 0, 0], [0, 0, 1], [1, .6, 1]])
        grid = self.sample(v, np.array([[0, 1, 2]]))
        self.assertEqual((grid[0, 0], grid[-1, -1]), (0, s.MISSING))
        self.assertEqual(s.measure(grid)["surface_cm"], 0)
        grid[:] = s.MISSING
        grid[24:48, 24:72] = 420
        self.assertEqual(s.measure(grid)["central_hits"], s.MIN_HITS)
        self.assertEqual(s.measure(grid)["surface_cm"], 42)
        grid[24, 24] = s.MISSING
        result = s.measure(grid)
        self.assertEqual(result["surface_status"], "sparse")
        self.assertIsNone(result["surface_cm"])
        self.assertIsNone(result["p90_cm"])
        self.assertEqual(result["inner_cm"], 42)
        self.assertIsNone(result["outer_cm"])

    def test_mismatch_stops_before_comparison(self):
        import numpy as np

        with TemporaryDirectory() as folder:
            path = Path(folder) / "example.glb"
            path.write_bytes(b"changed")
            row = dict(model_path=path.name, model_sha256="missing", id="ID", accession="Acc",
                       height_cm=90, width_cm=50, depth_cm=50)
            with self.assertRaisesRegex(ValueError, "Changed model"):
                s.read_model(path.parent, row, self.sample)
            row["model_sha256"] = digest(path.read_bytes())
            extras = dict(id="ID", accession="Acc", units="cm", up="+Y")
            with patch("katalog.inspect_glb.unpack", return_value=(
                    {"asset": {"extras": extras}}, np.zeros((3, 3)), None, None, None)):
                with self.assertRaisesRegex(ValueError, "coordinate system"):
                    s.read_model(path.parent, row, self.sample)
                extras["units"] = "metres"
                with self.assertRaisesRegex(ValueError, "model bounds"):
                    s.read_model(path.parent, row, self.sample)


@unittest.skipUnless(find_spec("numpy"), "Surface measurements require numpy")
class Levels(unittest.TestCase):
    def test_quantiles_threshold_and_patch_sensitivity(self):
        import numpy as np

        grid = np.full((96, 96), 320, dtype="<u2")
        grid[24:72, 24:72] = 450
        grid[32:64, 32:64] = 510
        result = s.measure(grid)
        self.assertEqual((result["inner_cm"], result["surface_cm"], result["outer_cm"]), (51, 45, 45))
        self.assertEqual(result["surface_status"], "ok")
        grid[32:64, 32:64] += 1
        self.assertEqual(s.measure(grid)["surface_status"], "uneven")
        grid[:48, :] = 421
        grid[48:, :] = 422
        self.assertEqual(s.measure(grid)["surface_cm"], 42.15)
        for bad in (grid[:32], grid.astype(float)):
            with self.assertRaises(ValueError):
                s.measure(bad)


@unittest.skipUnless(find_spec("numpy"), "Surface measurements require numpy")
class Comparisons(unittest.TestCase):
    def test_transitive_groups_include_unlabelled_links(self):
        from katalog.surface_data import comparison_groups

        def row(key, photo, *groups):
            return dict(id=key, photo_group_id=photo, catalogue_groups=[dict(group_id=g) for g in groups])

        rows = [row("d", "x", "pair"), row("b", "x"), row("c", "y", "set", "pair"),
                row("a", "z", "set"), row("e", "pair")]
        expected = dict.fromkeys("abcd", "a") | {"e": "e"}
        self.assertEqual(comparison_groups(rows), expected)
        self.assertEqual(comparison_groups(rows[::-1]), expected)

    def test_paired_denominators_sign_and_group_weights(self):
        from katalog.surface_data import describe

        def record(source, model, group):
            return dict(seat_height_cm=source, surface_cm=model, comparison_group=group)

        rows = [record(50, 48, "a"), record(40, 45, "a"), record(40, 49, "b"),
                record(None, 12, "b"), record(39, None, "c")]
        self.assertEqual(describe(rows), dict(objects=5, labelled=4, surfaces=4, paired=3,
                         unpaired_labels=1, mean_signed_cm=4.0, mean_absolute_cm=5.3333,
                         median_absolute_cm=5, p90_absolute_cm=8.2, within_2_cm=.333333,
                         within_5_cm=.666667, constant_mean_absolute_cm=5.1667, groups=2,
                         group_mean_absolute_cm=6.25))
        self.assertEqual(describe(rows[-2:]), dict(objects=2, labelled=1, surfaces=1, paired=0, unpaired_labels=1))

    @unittest.skipUnless(find_spec("pyarrow"), "Parquet export requires PyArrow")
    def test_separate_database_with_missing_evidence_and_corruption_checks(self):
        import csv
        import json
        import sqlite3
        from contextlib import closing
        import numpy as np
        from katalog import database, surface_data as d
        from test_database import sample

        rows = [sample("CH-2", "R2", "ACC 02"), sample("CH-1", "R1", "ACC 01"),
                sample("CH-3", "R3", "ACC 03")]
        for r in rows:
            r.update(seat_height_cm=None, seat_height_label=None, legacy_seat_height_cm=44,
                     legacy_page_url="https://example.org/page", seat_rail_height_cm=40, seat_rail_height_label="rail",
                     title='Stol, "blå"')
        rows[0].update(seat_height_cm=44.2, seat_height_label="to seat")
        rows[2].update(seat_height_cm=41, seat_height_label="seat")
        grid = np.full((s.SIZE, s.SIZE), 455, dtype="<u2")
        empty = np.full_like(grid, s.MISSING)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / "stolar.sqlite"
            database.write(source, rows)
            before = digest(source.read_bytes())
            (folder / "catalogue.jsonl").write_text("fixture")
            output = folder / "output"
            d.export(folder, output, rows, [grid, grid, empty])
            self.assertEqual(before, digest(source.read_bytes()))
            with self.assertRaises(FileExistsError):
                d.export(folder, output, rows, [])
            with (output / "surfaces.csv").open(encoding="utf-8-sig") as stream:
                exported = list(csv.DictReader(stream))
            self.assertEqual([r["difference_cm"] for r in exported], ["", "1.3", ""])
            self.assertEqual([r["seat_height_cm"] for r in exported], ["", "44.2", "41"])
            report = json.loads((output / "summary.json").read_bytes())
            self.assertEqual(report["overall"]["paired"], 1)
            with closing(sqlite3.connect(output / d.DB)) as db:
                db.execute("UPDATE model_surfaces SET surface_cm = 45.6, p90_cm = 45.6 WHERE chair_id='CH-2'")
                with self.assertRaisesRegex(ValueError, "Changed surface"):
                    d.check_tables(db, rows)
                db.rollback()
                db.execute("UPDATE model_surfaces SET grid_sha256 = ? WHERE chair_id='CH-1'", ("0"*64,))
                with self.assertRaisesRegex(ValueError, "Damaged height grid"):
                    d.check_tables(db, rows)
            with self.assertRaisesRegex(ValueError, "evidence"):
                d.comparison(dict(rows[0], seat_height_label=""), grid, "g")


@unittest.skipUnless(MESH, "Cleveland controls require mesh packages")
class MuseumModels(unittest.TestCase):
    def test_floor_and_box_alignment_preserve_units(self):
        import numpy as np
        from katalog.cleveland import align, reference

        corners = np.array([[2.4, -1., .1], [3., .2, .3]])
        result = align(corners)
        np.testing.assert_allclose(result, [[-.3, 0, -.1], [.3, 1.2, .1]])
        np.testing.assert_allclose(np.ptp(corners, axis=0), np.ptp(result, axis=0))
        with self.assertRaisesRegex(ValueError, "Clipped"):
            align(corners * 2)
        with self.assertRaisesRegex(ValueError, "changed"):
            reference(b"altered", "missing")

    def test_three_published_references_have_matching_objects_and_projections(self):
        import json
        import numpy as np
        from PIL import Image
        from katalog.common import DATA, read_rows

        root = DATA.parent / "surfaces" / "cleveland"
        catalogue = {r["id"]: r for r in read_rows(DATA / "catalogue.jsonl") if r["museum_model_url"]}
        results = json.loads((root / "cleveland.json").read_bytes())
        self.assertEqual({r["id"] for r in results}, set(catalogue))
        for item in results:
            row = catalogue[item["id"]]
            for k in ("model_sha256", "accession", "museum_url", "museum_model_url", "museum_model_sha256"):
                self.assertEqual(item[k], row[k])
            self.assertIsNone(row["seat_height_cm"])
            self.assertEqual(item["stolar_cm"], [row[k + "_cm"] for k in ("width", "height", "depth")])
            with Image.open(root / (item["id"] + ".png")) as image:
                self.assertEqual(image.size, (960, 320))
                for name, tile in zip(("front", "side", "top"), np.hsplit(np.asarray(image), 3)):
                    common = np.all(tile == [38, 48, 51], axis=2).sum()
                    either = np.any(tile != [250, 249, 246], axis=2).sum()
                    self.assertEqual(item["iou"][name], round(common / either, 5))
