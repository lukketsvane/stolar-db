"""Release regressions for the extended register. No external requests."""

import io
import json
import sqlite3
import unittest
from contextlib import closing
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from katalog import mia, sources
from katalog.common import DATA, FACTS, by_id, digest, read_rows
from katalog.hub import (
    aic,
    card,
    catalogue,
    cleveland,
    cooper,
    dictionary,
    finna,
    joconde,
    met,
    minneapolis,
    moma,
    mplus,
    publish,
    restore,
    science,
    smithsonian,
    swedish,
    tables,
)


def registry(rows, origin=catalogue.MOMA):
    objects = [catalogue.flatten(row, origin) for row in rows]
    return (objects, [c for row in rows for c in catalogue.credit_rows(row)],
            [m for row in rows for m in catalogue.part_rows(row)],
            [a for row in objects for a in catalogue.axis_rows(row)])


class MuseumTests(unittest.TestCase):
    def test_cleveland_checks_named_axes_credits_and_image_restrictions(self):
        creator = dict(name="Hans J. Wegner", id=16782, description="Hans J. Wegner (Danish, 1914–2007)",
                       qualifier=None, role="designed by")
        overall = dict(height=.767, height_inch=30, height_inch_fraction=.1875,
                       width=.629, width_inch=24, width_inch_fraction=.75,
                       depth=.508, depth_inch=20, depth_inch_fraction=0)
        entry = dict(id=151886, accession_number="1984.179", url="https://clevelandart.org/art/1984.179",
                     title="Armchair", type="Furniture and woodwork", share_license_status="Copyrighted",
                     creditline=None, technique="teak and split cane", creation_date="1949",
                     creation_date_earliest=1949, creation_date_latest=1949, creators=[creator],
                     measurements="Overall: 76.7 x 62.9 x 50.8 cm (30 3/16 x 24 3/4 x 20 in.)",
                     dimensions={"overall": overall})
        with self.assertRaises(ValueError):
            sources.cleveland(entry)
        row = cleveland.consider(entry, entry)
        self.assertEqual(row["makers"][0]["authority"], "16782")
        self.assertEqual(catalogue.check_status(row), "axes_and_units_agree")
        self.assertNotIn("image_url", row)
        with self.assertRaisesRegex(ValueError, "credit mismatch"):
            cleveland.consider(entry, dict(entry, creators=[dict(creator, id=111)]))
        bad = dict(entry, dimensions={"overall": dict(overall, depth_inch=28)})
        self.assertEqual(cleveland.consider(bad, bad), "unit_or_axis_conflict")

    def test_mia_archive_and_live_measurements_must_be_for_the_same_accession(self):
        entry = dict(id=330, accession_number="27.64", title="Side chair", object_name="Side chair",
                     classification="Furniture", dimension="45 1/4 x 19 x 19 in. (114.94 x 48.26 x 48.26 cm)",
                     country="United States", artist="United States (Boston, Massachusetts)",
                     medium="Maple and oak with leather upholstery (seat replaced)", dated="c. 1730–40")
        with self.assertRaises(ValueError):
            mia.observation(entry)
        source = mia.observation(entry, metadata_only=True)
        self.assertFalse(any(source[k] for k in ("object_rights", "image_credit", "image_url", "image_rights")))
        archived = dict(entry, id="http://api.artsmia.org/objects/330")
        row = minneapolis.consider("330", [archived, entry], entry)
        self.assertEqual((row["height_cm"], row["width_cm"], row["makers"]), (114.94, 48.26, []))
        self.assertEqual(len(row["dimension_checks"]), 3)
        changes = [dict(entry, accession_number="27.65"), dict(entry, dimension="51 x 23 x 24 in.")]
        self.assertEqual(minneapolis.consider("330", changes, entry), "changed_evidence")
        with self.assertRaisesRegex(ValueError, "identity"):
            minneapolis.consider("330", [entry], dict(entry, id=331))
        for title in ("Collector's cabinet and chair", "Footstool", "Model of a chair"):
            other = dict(entry, title=title)
            self.assertEqual(minneapolis.consider("330", [other], other), "outside_scope")
        other = dict(entry, title="Armchair, Model No. 31", dimension="H.19-3/4 x W.36-1/4 x D.36 in.")
        parsed = minneapolis.consider("330", [other], other)
        self.assertEqual(parsed["height_cm"], 50.165)
        self.assertEqual(catalogue.check_status(parsed), "reported")
        self.assertEqual(catalogue.title_scope("Chair, from a dining set"), "member")

    def test_moma_seat_requires_a_label_and_consistent_units(self):
        self.assertEqual(moma.seat('seat h. 16" (40.6)', 80), (40.64, 'seat h. 16"'))
        self.assertEqual(moma.seat('seat h. 19" (48.1 cm)', 85)[0], 48.1)
        for label in ['seat h. 16" (50 cm)', '16" (40.6 cm)', 'seat h. 40" (101.6 cm)',
                      'seat h. 16" (40.6 cm) seat h. 18" (45.7 cm)']:
            self.assertEqual(moma.seat(label, 80), (None, None))
        self.assertEqual(moma.years("designed 1949 (this example 1951–53)")[:2], (1951, 1953))
        self.assertEqual(moma.years("1960s")[:2], (1960, 1969))
        with self.assertRaises(ValueError):
            moma.years("1950–47")

    def test_moma_names_dimensions_and_exclusions(self):
        row = dict(Title="Armchair", Date="1980", Cataloged="Y", AccessionNumber="10.1981",
                   Medium="Oak", ConstituentID=[23], Artist=["Research", "Studio"],
                   ObjectID=88, URL="https://www.moma.org/collection/works/88",
                   Dimensions='28 x 30 x 36" (71.1 x 76.2 x 91.4 cm)',
                   **{"Height (cm)": 71.1, "Width (cm)": 76.2, "Depth (cm)": 91.4})
        values = moma.consider(row)
        self.assertEqual(values, (71.1, 76.2, 91.4))
        item = moma.observation(row, {23: "Research, Studio"}, values)
        self.assertEqual(item["makers"][0]["name"], "Research, Studio")
        with self.assertRaisesRegex(ValueError, "artist credit"):
            moma.observation(row, {23: "Different artist"}, values)
        self.assertEqual(moma.consider(dict(row, Title="Pair of armchairs")), "group_or_out_of_scope")
        self.assertEqual(moma.consider(row | {"Width (cm)": 91.4}), "axis_disagreement")
        self.assertEqual(moma.consider(dict(row, Dimensions=row["Dimensions"].replace("28 x", "12 x"))),
                         "unverified_unit_pair")

    def test_chicago_excludes_exceptions_and_requires_cc0_and_axis_confirmation(self):
        self.assertEqual(aic.consider(dict(id=7716, main_reference_number="1958.199")), "already_present")
        with self.assertRaisesRegex(ValueError, "accession"):
            aic.consider(dict(id=7716, main_reference_number="1958.200"))
        item = dict(id=88, title="Chair", main_reference_number="2024.11", date_start=1961,
                    date_end=1961, date_display="1961", medium_display="Oak", api_model="artworks",
                    api_link="https://api.artic.edu/api/v1/artworks/88", license_links=[sources.CC0],
                    license_text="All other data in this response is licensed under a Creative Commons Zero (CC0)",
                    dimensions="70.8 × 54.9 × 38.7 cm (27 7/8 × 21 5/8 × 15 1/4 in.)",
                    dimensions_detail=[dict(height=70, width=54, depth=38)])
        self.assertEqual(aic.consider(item)["height_cm"], 70.8)
        with self.assertRaisesRegex(ValueError, "identity or rights"):
            aic.consider(dict(item, license_links=[]))
        self.assertEqual(aic.consider(dict(item, dimensions_detail=[dict(height=70, width=38, depth=54)])),
                         "partial_or_uncertain_axes")
        self.assertEqual(aic.consider(dict(item, title="Prototype shell for Chair")), "outside_scope")

    def test_finna_rejects_missing_and_repeated_accession_evidence(self):
        choice = next(read_rows(finna.SELECTION))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            finna.select([], [choice, choice])
        with self.assertRaisesRegex(ValueError, "Missing"):
            finna.select([], [choice])
        stub = dict(id=choice["source_id"], title="Tuoli", rawData={"identifier": ["wrong"]}, fullRecord="<xml/>")
        with self.assertRaisesRegex(ValueError, "Finna object"):
            finna.observation(stub, choice)
        self.assertTrue(finna.EXCLUDE.search("Tuoli pienoismalli"))
        self.assertTrue(finna.EXCLUDE.search("Tuoli 4 kpl"))

    def test_met_caption_conversions_are_conservative(self):
        self.assertEqual(met.seat("Seat H. 19-1/2 inches (49.5 cm.)", 70)[0], 49.5)
        self.assertEqual(met.seat("Seat H. 18 in.", 73), (45.72, "Seat H. 18 in."))
        for text in ("Other (seat): 14 1/2 in. (36.8 cm)", "Seat H. adjustable", "Seat H. 16 inches (58.3 cm.)",
                     "Seat H. 16 in. to 20 in.", "Seat H. 16 in. Seat H. 20 in."):
            self.assertEqual(met.seat(text, 80), (None, None))

    def test_metadata_never_grants_met_image_rights(self):
        data = dict(objectID=13, isPublicDomain=False, objectURL="https://www.metmuseum.org/art/collection/search/13",
                    accessionNumber="32.1", title="Chair", objectName="Chair",
                    primaryImageSmall="https://example.org/restricted", constituents=[], dimensions="",
                    objectDate="1981", objectBeginDate=1981, objectEndDate=1981)
        bulk = {"Object Number": "32.1", "Object ID": "13", "Is Public Domain": "False"}
        with self.assertRaises(ValueError):
            sources.met(data, bulk)
        row = sources.met(data, bulk, metadata_only=True)
        self.assertFalse(any(row[k] for k in ("image_url", "image_rights", "image_credit", "object_rights")))
        with self.assertRaises(ValueError):
            sources.met(data, bulk | {"Object Number": "wrong"}, metadata_only=True)
        with self.assertRaises(ValueError):
            met.consider(data, bulk | {"Object ID": "14"})

    def test_cooper_hewitt_path_dates_and_one_complete_triple(self):
        self.assertEqual(cooper.object_path("18333047"), "objects/183/330/47/18333047.json")
        with self.assertRaises(ValueError):
            cooper.object_path("../12345")
        row = dict(type="side chair", title="Side Chair, ca. 1785", accession_number="1931-82-31",
                   department_id="35347497", is_loan_object=0, date="ca. 1785", year_start=None, year_end=None,
                   medium="mahogany", dimensions="H x W x D: 90 x 52 x 46cm (35 7/16 x 20 1/2 x 18 1/8in.)")
        self.assertEqual(cooper.consider(row)["depth_cm"], 46)
        self.assertEqual(cooper.years(row)[:2], (1785, 1785))
        self.assertIsNone(cooper.years(dict(row, date="1992", year_start=1994, year_end=1994)))
        self.assertIsInstance(cooper.consider(dict(row, is_loan_object=1)), str)
        self.assertIsInstance(cooper.consider(dict(row, dimensions=row["dimensions"] + "\nSeat 42 cm")), str)
        self.assertIsInstance(cooper.consider(dict(row, dimensions=row["dimensions"].replace("90", "98"))), str)

    def test_smithsonian_uses_expanded_overall_and_rejects_parts(self):
        label = "overall, expanded: 40 in x 20 in x 21 in; 101.6 cm x 50.8 cm x 53.34 cm"
        compact = label.replace("expanded", "folded").replace("40 in", "20 in").replace("101.6", "50.8")
        for text in (compact + " | " + label, label + " | " + compact):
            result = smithsonian.measurement(dict(museum="NMAH", measurement_text=text))
            self.assertEqual(result["height_cm"], 101.6)
            self.assertEqual(result["measurement_text"], label)
        for text in (compact, label.replace("expanded", "possibly crate dimension"), label + " | " + label,
                     label.replace("40 in", "20 in")):
            self.assertIsNone(smithsonian.measurement(dict(museum="NMAH", measurement_text=text)))
        self.assertEqual(smithsonian.dates("1866 or later"), (1866, None))
        self.assertEqual(smithsonian.dates("1950s-1960s"), (1950, 1969))
        self.assertEqual(smithsonian.dates("1800-1840s"), (1800, 1849))

    def test_smithsonian_metadata_rights_are_independent(self):
        entry = {"content": {"freetext": {}, "descriptiveNonRepeating":
                 {"unit_code": "NMAH", "record_ID": "nmah_7", "metadata_usage": {"access": "restricted"}}}}
        self.assertIsNone(sources.smithsonian(entry, metadata_only=True))
        entry["content"]["descriptiveNonRepeating"]["metadata_usage"]["access"] = "CC0"
        self.assertIsNone(sources.smithsonian(entry))


class RegisterTests(unittest.TestCase):
    def setUp(self):
        index = by_id(read_rows(moma.SNAPSHOT))
        self.rows = [index["MOMA-100177"], index["MOMA-100389"]]
        self.values = registry(self.rows)
        self.objects, self.credits, self.parts, self.axes = self.values

    def test_counts_and_join_contract(self):
        tables.validate(*self.values)
        stats = tables.statistics(*self.values)
        self.assertEqual((stats["objects"], stats["catalogue_only"], stats["models"]), (2, 2, 0))
        self.assertEqual((stats["seat_heights"], stats["axis_checks"], stats["flagged_axes"]), (1, 6, 0))
        self.assertEqual(self.objects[0]["makers"], list(dict.fromkeys(m["name"] for m in self.rows[0]["makers"])))

    def test_a_model_cannot_replace_the_documented_measurement_label(self):
        source = next(r for r in self.rows if r["seat_height_cm"] is not None)
        model = dict(source, model_path="models/A.glb", preview_path="preview/A.webp", model_method="TripoSR")
        catalogue.check_model_metadata(source, model)
        with self.assertRaisesRegex(ValueError, "seat_height_label"):
            catalogue.check_model_metadata(source, dict(model, seat_height_label="short label"))

    @unittest.skipUnless(find_spec("jsonschema"), "Checking JSON Schema requires jsonschema")
    def test_schema_matches_all_fields_and_rejects_partial_records(self):
        from jsonschema import Draft202012Validator

        contract = dictionary.schema()
        Draft202012Validator.check_schema(contract)
        guide = dictionary.guide(self.values)
        for name, rows in zip(tables.TABLES, self.values, strict=True):
            definition = contract["$defs"][name]
            self.assertEqual(tuple(definition["properties"]), tables.TABLES[name])
            self.assertEqual(definition["required"], list(tables.TABLES[name]))
            self.assertIn("## " + name, guide)
            validator = Draft202012Validator(definition)
            for row in rows:
                validator.validate(row)
                self.assertFalse(validator.is_valid(dict(row, unrecognized=True)))
        base = self.objects[0]
        default = Draft202012Validator(contract)
        self.assertTrue(default.is_valid(base))
        for bad in (dict(has_3d=True), dict(model_path="models/XX/demo.glb"),
                    dict(year_from=None, year_to=None), dict(seat_height_cm=46, seat_height_label=None),
                    dict(height_cm="80"), dict(material_groups=[]), dict(makers=["a", "a"])):
            self.assertFalse(default.is_valid(base | bad), bad)

    def test_key_collisions_and_heterogeneous_text(self):
        for key in ("id", "museum_url", "source_id", "accession"):
            first, second = self.objects
            value = first[key].swapcase() if key == "accession" else first[key]
            if key == "museum_url":
                value += "/"
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "Repeated"):
                catalogue.validate([first, dict(second, **{key: value})])
        self.assertEqual(catalogue.normalized("  e\u0301 \t en  "), "é en")
        with self.assertRaisesRegex(ValueError, "Unsafe object"):
            catalogue.validate([dict(first, id="../unsafe")])

    def test_group_wording_and_materials(self):
        for title in ("Pair of side chairs", "Pair of armchairs (part of a set)", "Tuoli 4 kpl", "Four chairs"):
            self.assertEqual(catalogue.title_scope(title), "group")
        for title in ("Armchair (1 of 3)", "Chair (part of a set)", "Side chair (one of a pair)"):
            self.assertEqual(catalogue.title_scope(title), "member")
        for title in ("Chair Series 7 (3107)", "Folding chair with two birds among flowers"):
            self.assertEqual(catalogue.title_scope(title), "unmarked")
        self.assertEqual(catalogue.materials(dict(medium="Molybdenum alloy and lucite")), ["metal", "polymer"])
        self.assertEqual(catalogue.materials(dict(medium="BASF ultradur high speed")), ["polymer"])

    def test_damaged_roles_axes_or_parts_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Seat height"):
            tables.validate(self.objects, self.credits, [], self.axes)
        with self.assertRaisesRegex(ValueError, "Maker"):
            tables.validate(self.objects, [], self.parts, self.axes)
        with self.assertRaisesRegex(ValueError, "Axis checks"):
            tables.validate(self.objects, self.credits, self.parts, self.axes[:-1])
        self.axes[0]["catalogue_cm"] = 10
        with self.assertRaisesRegex(ValueError, "Axis checks"):
            tables.validate(*self.values)
        self.credits[0]["position"] = 5
        with self.assertRaisesRegex(ValueError, "position"):
            tables.validate(*self.values)

    def test_invalid_spreadsheet_and_model_links(self):
        self.objects[0]["preview_path"] = "preview/wrong.webp"
        with self.assertRaisesRegex(ValueError, "Partial model"):
            tables.validate(*self.values)
        self.objects[0]["preview_path"] = None
        self.objects[0]["title"] = "=bad()"
        with self.assertRaisesRegex(ValueError, "unsafe CSV"):
            tables.validate(*self.values)

    def test_sqlite_foreign_keys_full_text_search_and_integrity(self):
        with closing(sqlite3.connect(":memory:")) as db, db:
            db.execute("CREATE TABLE chairs(id TEXT PRIMARY KEY, model_path TEXT, preview_path TEXT)")
            tables.extend(db, self.values)
            tables.check_db(db, self.values)
            self.assertEqual(db.execute("SELECT count(*) FROM object_search WHERE object_search MATCH ?",
                                        ("chair OR armchair",)).fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT id FROM object_search WHERE object_search MATCH ?",
                                        ("armchair",)).fetchall(), [("MOMA-100177",)])
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE object_credits SET id='MISSING'")
            db.execute("UPDATE objects SET title='different'")
            with self.assertRaisesRegex(ValueError, "Changed SQLite"):
                tables.check_db(db, self.values)

    @unittest.skipUnless(find_spec("pyarrow"), "Parquet export requires PyArrow")
    def test_round_trip_and_read_only_upload_preflight(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with closing(sqlite3.connect(folder / "stolar.sqlite")) as db:
                db.execute("CREATE TABLE chairs(id TEXT PRIMARY KEY, model_path TEXT, preview_path TEXT)")
            tables.write(folder, self.values)
            tables.check(folder, self.values)
            for table, rows in zip(list(tables.TABLES)[1:], self.values[1:], strict=True):
                self.assertEqual(list(publish.detail(folder, table)), rows)
            (folder / tables.GUIDE).write_text("old coverage")
            with self.assertRaisesRegex(ValueError, "field guide"):
                dictionary.check(folder, self.values)
            dictionary.write(folder, self.values)
            (folder / "creators.csv").write_text("wrong\n", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "CSV header"):
                tables.check(folder, self.values)

    def test_unexpected_files_and_tampering_cannot_pass_archive_install(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            archive = folder / "test.zip"
            with ZipFile(archive, "w") as z:
                z.writestr("allowed", "ok")
                z.writestr("../outside", "bad")
            with self.assertRaisesRegex(ValueError, "archive content"):
                restore.install_zip(archive, folder, {"allowed"}, {"allowed": digest(b"ok")})
            self.assertFalse((folder / "allowed").exists())
            with ZipFile(archive, "w") as z:
                z.writestr("allowed", "changed")
            with self.assertRaisesRegex(ValueError, "checksum"):
                restore.install_zip(archive, folder, {"allowed"}, {"allowed": digest(b"ok")})
            self.assertFalse((folder / "allowed").exists())

    def test_seal_prevents_publishing_a_different_build(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "SHA256SUMS").write_text("unreviewed")
            seal = folder / "expected"
            seal.write_text("reviewed")
            with (patch.object(publish.publish, "verify", return_value=({}, 4243)),
                  self.assertRaisesRegex(ValueError, "release manifest")):
                publish.verify(folder, seal=seal)

    def test_hub_upload_is_opt_in_and_requires_the_seal(self):
        for mode in ([], ["--stage"], ["--public"]):
            with (patch("sys.argv", ["publish", ".", *mode]),
                  patch.object(publish, "verify", return_value=({}, 5000, {"objects": 6000})) as check,
                  patch.object(publish.publish, "upload") as send, patch("sys.stdout", io.StringIO())):
                publish.main()
                self.assertEqual(check.call_args.kwargs["seal"], publish.SEAL if mode else None)
                self.assertEqual(send.call_count, int(bool(mode)))
                if mode:
                    self.assertEqual(send.call_args.kwargs["public"], mode == ["--public"])


class NotebookTests(unittest.TestCase):
    def test_reader_and_publisher_pin_inputs_and_default_to_no_upload(self):
        from katalog.hub import notebooks, package

        revision = "abc12345" * 5
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            names = [package.CLIENT, restore.ARCHIVE, restore.ASSETS, restore.VIEWS]
            names.extend(name + ".parquet" for name in tables.TABLES)
            files = {}
            for name in names:
                data = name.encode("utf8")
                (root / name).write_bytes(data)
                files[name] = dict(bytes=len(data), sha256=digest(data))
            info = dict(version=catalogue.VERSION, models=2, objects=3, flagged_axes=0,
                        flagged_dimensions=0, origins={catalogue.ORIGINAL: 1}, sources={"SHM": 2, "MET": 1})
            (root / "release.json").write_text(json.dumps(info))
            (root / package.TRANSPORT).write_text(json.dumps(dict(info, files=files)))
            with self.assertRaisesRegex(ValueError, "commit identifier"):
                notebooks.write(root, "main")
            notebooks.write(root, revision)
            for book in (notebooks.EXPLORE, notebooks.PUBLISH):
                cells = json.loads((root / book).read_text())["cells"]
                code = ["".join(c["source"]) for c in cells if c["cell_type"] == "code"]
                self.assertTrue(all(c["execution_count"] is None and not c["outputs"] for c in cells
                                    if c["cell_type"] == "code"))
                self.assertIn("/" + revision + "/", code[0])
                if book == notebooks.PUBLISH:
                    self.assertIn('action = ""', code[-1])
                    with patch("sys.stdout", io.StringIO()):
                        exec(code[-1], {})
                else:
                    caption = "".join(next(c["source"] for c in cells if c["id"] == "model-info"))
                    self.assertIn("WebP strip shows front, side and back", caption)
                    self.assertIn("PNG silhouettes in the full release show the front, side and top", caption)
                    self.assertIn('["New in 2.3", "All", "New in 2.2", "MET", "SHM"]', "".join(code))
                    self.assertNotIn("subprocess", "".join(code))
                    self.assertNotIn("auth", "".join(code))
            (root / "objects.parquet").write_bytes(b"edited")
            with self.assertRaisesRegex(ValueError, "table inputs"):
                notebooks.write(root, revision)


class SnapshotTests(unittest.TestCase):
    def test_no_derived_photos_or_cross_source_duplicates_in_new_groups(self):
        seen = {r["id"] for r in read_rows(FACTS / "observations.jsonl.gz")}
        groups = ((moma, catalogue.MOMA, 350, 59), (aic, catalogue.AIC, 284, 0),
                  (met, catalogue.MET, 317, 12), (finna, catalogue.NEW, 199, 13),
                  (cooper, catalogue.COOPER, 134, 0), (smithsonian, catalogue.SMITHSONIAN, 216, 0),
                  (minneapolis, catalogue.MINNEAPOLIS, 172, 0), (cleveland, catalogue.CLEVELAND, 24, 0),
                  (joconde, catalogue.JOCONDE, 481, 0), (mplus, catalogue.MPLUS, 59, 0),
                  (science, catalogue.SCIENCE, 23, 0), (swedish, catalogue.SWEDISH, 124, 0))
        for module, origin, count, heights in groups:
            with self.subTest(origin=origin):
                rows = list(read_rows(module.SNAPSHOT))
                self.assertEqual(len(rows), count)
                self.assertEqual(sum(r["seat_height_cm"] is not None for r in rows), heights)
                self.assertFalse(any(set(row) & {"image_url", "primaryImage", "description", "images", "fullRecord"}
                                     for row in rows))
                self.assertFalse(set(by_id(rows)) & seen)
                seen.update(by_id(rows))
                tables.validate(*registry(rows, origin))

    def test_edition_totals_exclusions_and_detailed_checks(self):
        original = by_id(read_rows(DATA / "catalogue.jsonl"))
        corrected = catalogue.corrected_v2(original)
        self.assertEqual(len(original), 4241)
        self.assertEqual(set(original) - set(corrected), catalogue.PART_ONLY)
        for key in (f"FI-vantaa.esine-705-{n}" for n in range(49, 53)):
            self.assertIsNone(original[key]["seat_height_cm"])
            self.assertIsNotNone(corrected[key]["seat_height_cm"])
        values = catalogue.registry(corrected.values(), original)
        tables.validate(*values)
        totals = tables.statistics(*values)
        records = by_id(values[0])
        self.assertEqual(totals["objects"], 7170)
        self.assertEqual(len(totals["institutions"]), 88)
        self.assertEqual(totals["title_scopes"], {"member": 325, "group": 74, "unmarked": 6771})
        self.assertEqual(totals["origins"]["museum_register"], 548)
        self.assertEqual(totals["measurement_scopes"], {"each": 40, "first_member": 2, "unmarked": 7128})
        for key in ("MET-191524", "MET-198984", "MET-203708", "MET-205508"):
            self.assertEqual(records[key]["title_scope"], "group")
            self.assertEqual(records[key]["measurement_scope"], "each")
        self.assertEqual(records["MET-192384"]["measurement_scope"], "first_member")
        self.assertEqual(records["MET-200544"]["measurement_scope"], "first_member")
        with self.assertRaisesRegex(ValueError, "separately measured"):
            catalogue.measurement_scope(dict(records["MET-200544"], height_cm=90.5))
        self.assertEqual((totals["credits"], totals["seat_heights"], totals["part_measurements"]), (5803, 756, 1767))
        self.assertEqual((totals["axis_checks"], totals["flagged_axes"], totals["flagged_dimensions"]), (7978, 18, 13))
        self.assertEqual(records["MOMA-1981"]["seat_height_cm"], 96.2)
        self.assertEqual(records["MET-484197"]["seat_height_cm"], 36.8)
        self.assertEqual(records["SMG-co8063728"]["dimension_status"], "axes_and_units_agree")
        self.assertNotIn("SMG-co8356520", records)
        self.assertNotIn("JOC-M1111160006757", records)
        self.assertEqual(records["JOC-02300026285"]["type_en"], "child's chair")
        self.assertNotIn("MIA-3636", records)
        self.assertNotIn("MIA-40291", records)
        self.assertNotIn("Tiffany Studios (glass shades, fireplace tiles)", records["MIA-23273"]["makers"])
        components = [r for r in values[2] if r["id"] in {"MIA-3347", "MIA-9962"}]
        self.assertEqual(len(components), 15)
        self.assertTrue(all("_extent_" in p["kind"] for p in components))
        self.assertIsNone(records["MIA-3347"]["seat_height_cm"])
        self.assertEqual(records["O133263"]["seat_height_cm"], 45)
        self.assertIn("FI-werstas.we-1546063", records)
        self.assertNotIn("FI-werstas.we-1469986", records)
        self.assertFalse((catalogue.PART_ONLY | set(catalogue.WITHHELD)) & set(records))
        self.assertEqual(records["MET-822455"]["dimension_status"], "axis_order")
        self.assertEqual(records["NMAH-315866"]["height_cm"], 93.98)
        self.assertEqual(records["NMAH-608258"]["type_en"], "stool")
        self.assertEqual(records["MET-492021"]["seat_height_cm"], 45.72)
        self.assertEqual(set(card.CONFIGS), {"creators", "objects", "measurements", "axis_checks", "models", "elevations"})


if __name__ == "__main__":
    unittest.main()
