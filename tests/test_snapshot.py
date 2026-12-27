"""Check the committed museum snapshot without any token or network access."""

import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from katalog import acquisition
from katalog.catalogue import normalize, reasons
from katalog.common import FACTS, ROOT, by_id, clean, read_rows
from katalog.inputs import archive_ids, archive_references, legacy_sources, read_json, restore, select_snapshot
from katalog.provenance import archived_mesh, component_note, component_reviews, reviews, validate_review
from katalog.selection import history_fields, model_issues, photo_groups, remove_repeats
from katalog.schema import SEATS, json_schema


class Snapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all = by_id(read_rows(FACTS / "observations.jsonl.gz"))
        cls.chairs, cls.held = select_snapshot()
        cls.history = by_id(read_rows(FACTS / "met-history.jsonl"))
        cls.originals = legacy_sources()

    def test_finnish_material_evidence_is_bound_to_the_correct_inventories(self):
        reviewed = read_json(FACTS / "finna_materials.json")
        self.assertGreaterEqual(len(reviewed), 50)
        for key, evidence in reviewed.items():
            r = self.chairs[key]
            self.assertEqual((r["museum"], r["source_id"], r["accession"]),
                             ("FI", evidence["source_id"], evidence["accession"]))
            self.assertEqual(r["materials"], evidence["terms"])
            if evidence["field"] == "eventMaterialsTech":
                self.assertEqual(r["materials_source"], "indexed")
                self.assertEqual((r["date_note"], r["year_from"], r["year_to"]), ("design_date_only", 1961, 1961))
            else:
                self.assertEqual((evidence["field"], r["materials_source"]), ("objectDescriptionSet", "medium"))
                self.assertEqual(r["medium"], ", ".join(evidence["terms"]))
        self.assertNotIn("leather", self.chairs["FI-tmk.161001908496800"]["material_groups"])
        self.assertIn("wood", self.chairs["FI-tmk.161001908496800"]["material_groups"])
        self.assertIn("synthetic leather", self.chairs["FI-kerava_mui.mui-103559"]["material_groups"])

    def test_rijksmuseum_acquisitions_and_materials(self):
        gift = self.chairs["RM-200107102"]
        self.assertEqual((gift["accession"], gift["accession_year"]), ("BK-1959-115", 1959))
        self.assertEqual(acquisition.fields(gift), dict(acquisition_method="gift",
                                                        acquisition_statement="schenking 1959"))
        exchange = self.chairs["RM-200143795"]
        self.assertEqual((exchange["accession"], exchange["object_rights"]), ("BK-16019", "Publiek domein"))
        self.assertEqual(acquisition.fields(exchange), dict(acquisition_method="exchange",
                                                            acquisition_statement="ruil 1947"))
        self.assertEqual(exchange["medium"], "palissander- en ebbenhout, bekleed met fluweel en leer")
        self.assertIn("velvet (fabric weave)", exchange["materials"])
        loan = self.chairs["RM-200143800"]
        self.assertEqual((acquisition.method(loan), loan["accession_year"]), ("loan", None))
        self.assertIsNone(acquisition.method(self.chairs["RM-20056804"]))
        self.assertNotIn("metal", self.chairs["RM-20056590"]["material_groups"])

    def test_met_frame_search_preserves_upholstery_years(self):
        chair = self.chairs["MET-231929"]
        self.assertEqual((chair["source_year_from"], chair["source_year_to"]), (1786, 1791))
        self.assertEqual((chair["year_from"], chair["year_to"]), (1851, 1900))
        self.assertEqual((chair["dating"], chair["date_kind"]),
                         ("chair frame second half 19th century", "period"))
        self.assertEqual([(r["role"], r["year_from"], r["year_to"]) for r in chair["date_events"]],
                         [("textile_design", 1786, 1786), ("weaving", 1790, 1791), ("chair_frame", 1851, 1900)])
        for row in self.chairs.values():
            if row["museum"] == "MET":
                for event in row["date_events"]:
                    self.assertIn(event["label"], row["source_dating"])
        uncertain = self.chairs["MET-460282"]
        self.assertEqual(uncertain["date_kind"], "approximate")
        self.assertIn("(?)", uncertain["dating"])
        self.assertEqual((uncertain["year_from"], uncertain["year_to"]), (1801, 1900))
        fabric = self.chairs["MET-461479"]
        self.assertEqual(fabric["dating"], fabric["source_dating"])
        self.assertEqual([e["role"] for e in fabric["date_events"]], ["textiles", "cushion"])
        self.assertEqual(fabric["date_note"], "multiple_component_dates")

    def test_met_conditions_avoid_guessing_about_unlabelled_parts(self):
        from katalog.met_dates import interpretation
        self.assertEqual(interpretation("15th century (textiles); later", 1876), {})
        self.assertEqual(interpretation("chair frame second half 19th century", 1900), {})
        self.assertEqual(interpretation("16th century (chair); 16th century (woodwork)", 1600), {})
        row = self.chairs["MET-202144"]
        self.assertEqual((row["year_from"], row["year_to"]), (1901, 1915))
        self.assertNotIn("style", row["dating"])
        self.assertIn("style", row["source_dating"])
        self.assertEqual(row["date_events"][0]["qualifier"], "early")
        wood = self.chairs["MET-460623"]
        self.assertEqual((wood["year_from"], wood["year_to"]), (1551, 1600))
        self.assertEqual([event["role"] for event in wood["date_events"]], ["woodwork", "textiles"])

    def test_photo_origins_can_be_fetched_for_all_selected_sources(self):
        from urllib.parse import urlsplit
        from katalog.fetch import MEDIA_HOSTS
        for row in self.chairs.values():
            url = urlsplit(row["archived_image_url"] or row["image_url"])
            self.assertEqual(url.scheme, "https", row["id"])
            self.assertIn(url.hostname, MEDIA_HOSTS, row["id"])

    def test_all_seating_labels_have_explicit_evidence(self):
        from katalog.seating import TYPES
        for row in self.chairs.values():
            terms = row["type_terms"]
            labels = [item["label_en"] for item in terms]
            self.assertEqual(len(labels), len(set(labels)))
            self.assertEqual(row["type_en"], labels[0] if labels else "chair")
            for term in terms:
                field = row[term["source_field"]]
                self.assertIn(term["matched_text"], [field] if isinstance(field, str) else field)
                self.assertEqual(term["label_nn"], TYPES[term["label_en"]])
        self.assertEqual(self.chairs["NMK.2018.0423"]["type_en"], "stacking chair")
        self.assertEqual(self.chairs["O1273522"]["type_en"], "dining chair")
        self.assertEqual(self.chairs["O144157"]["type_en"], "lounge chair")
        self.assertEqual(self.chairs["O1156226"]["type_en"], "child's chair")
        self.assertEqual(self.chairs["RM-200143800"]["type_en"], "armchair")

    def test_all_concordance_links_match_the_recorded_credits(self):
        from katalog import concordance, kanto, makers

        groups = concordance.index()
        self.assertTrue(groups.keys() <= self.chairs.keys())
        self.assertGreater(len(groups), 500)
        evidence = {}
        for key in groups:
            row = self.chairs[key]
            credits, profiles = (kanto.for_chair(row) if row["museum"] == "FI"
                                 else (row["makers"], makers.for_chair(row)))
            links = concordance.for_chair(dict(row, makers=credits))
            self.assertEqual(len(links), len(groups[key]))
            for link in links:
                if link["basis"] != "identifier":
                    continue
                source_id = credits[link["credit_position"]]["authority"]
                profile = next(p for p in profiles if p["authority"] == source_id)
                evidence.setdefault(link["group_id"], []).append(
                    {profile["wikidata_id"], profile["ulan_id"]} - {None})
        self.assertTrue(evidence)
        for group, identifiers in evidence.items():
            self.assertTrue(set.intersection(*identifiers), group)

    def test_all_inputs_accounted_for(self):
        self.assertNotIn("awaiting_review", read_json(FACTS / "source_review.json").values())
        self.assertFalse(self.held.keys() & self.chairs.keys())
        self.assertEqual(self.all.keys(), self.chairs.keys() | self.held.keys())
        self.assertGreater(len(self.chairs), 3000)
        self.assertTrue({"VA", "NM", "RM", "MET", "FI", "CMA", "CH", "NMAH", "NMAAHC", "MIA"}
                        <= {row["museum"] for row in self.chairs.values()})
        for k, row in self.chairs.items():
            self.assertEqual(list(reasons(row)), [], k)
            self.assertTrue(all(m["name"] in row["materials"] for m in row["material_authorities"]))
            self.assertTrue(all(p["name"] in row["places"] for p in row["place_relations"]))
            self.assertEqual(row["maker_status"] == "named", bool(row["makers"]))

    def test_stable_identity_and_uniqueness(self):
        self.assertEqual(len({r["image_sha256"] for r in self.chairs.values()}), len(self.chairs))
        self.assertEqual(len({(r["institution"], r["accession"].casefold()) for r in self.chairs.values()}),
                         len(self.chairs))
        self.assertEqual(len({(r["museum"], r["source_id"]) for r in self.chairs.values()}), len(self.chairs))
        for key in ["NMK.2005.0638", "NMK.2005.0646", "OK-09251"]:
            row = self.chairs.get(key) or normalize(self.all[key])
            self.assertIsNone(row["seat_height_cm"])
        self.assertEqual(self.chairs["O118736"]["seat_height_cm"], 39)

    def test_browser_ready_source_links(self):
        for key, row in self.chairs.items():
            for field in ("image_url", "archived_image_url", "museum_url", "museum_model_url",
                          "record_url", "image_rights"):
                if row.get(field):
                    self.assertRegex(row[field], r"^https://\S+$", (key, field))
        original = dict(self.all["O118736"], image_url="https://example.org/test chair%20photo.jpg")
        self.assertEqual(normalize(original)["image_url"], "https://example.org/test%20chair%20photo.jpg")

    def test_linked_rijksmuseum_terms(self):
        attributed = self.chairs["RM-200391151"]["makers"][0]
        self.assertEqual((attributed["name"], attributed["qualifier"]), ("Jan Ermans", "attributed to"))
        place = self.chairs["RM-200107102"]["place_relations"][0]
        self.assertEqual((place["name"], place["qualifier"]), ("Northern Netherlands", "possibly"))
        self.assertEqual(place["authority"], "https://id.rijksmuseum.nl/230143")
        item = self.chairs["RM-200143800"]
        self.assertIn(("200143804", "BK-KOG-602"),
                      [(v["source_id"], v["accession"]) for v in item["related_objects"]])
        for row in self.chairs.values():
            if row["museum"] != "RM":
                continue
            for link in row["related_objects"]:
                linked = self.chairs.get("RM-" + link["source_id"])
                if linked:
                    self.assertEqual((linked["accession"], linked["museum_url"]), (link["accession"], link["url"]))

    def test_current_museum_links_follow_archive_view(self):
        self.assertIn("/tif/95732.tif/", self.chairs["NMK.2014.0078"]["image_url"])
        self.assertIn("/collections/2006AM9611/", self.chairs["O112075"]["image_url"])

    def test_minneapolis(self):
        for r in self.chairs.values():
            if r["museum"] == "MIA":
                code = int(r["source_id"])
                self.assertEqual(r["id"], f"MIA-{code}")
                self.assertEqual(r["image_url"], f"https://{code % 7}.api.artsmia.org/800/{code}.jpg")
                self.assertEqual(r["image_rights"], "https://creativecommons.org/publicdomain/mark/1.0/")
                self.assertEqual(r["object_rights"], "Public Domain")
        self.assertIn("MIA-190", self.chairs)
        self.assertEqual(self.chairs["MIA-190"]["makers"][0]["role"], "Designer")
        self.assertEqual(self.held["MIA-4964"], ["different_object"])
        self.assertIn("multiple_objects", self.held["MIA-259"])

    def test_mobilier_national(self):
        from katalog import makers, mobilier

        french = [r for r in self.chairs.values() if r["museum"] == "MNF"]
        self.assertGreaterEqual(len(french), 68)
        for item in french:
            mobilier.validate(dict(item, maker_profiles=makers.for_chair(item)))
        throne = self.chairs["MNF-GMT-1294-003"]
        self.assertEqual(throne["type_en"], "throne")
        self.assertTrue(throne["image_url"].endswith("GMT-1294-003_9-2026-image(600x_).jpg"))
        self.assertEqual({part["number"] for part in throne["other_numbers"]
                          if part["kind"] == "Mobilier national image ID"}, {"1360458"})
        self.assertEqual(self.held["MNF-GMT-12988-006"], ["repeated_photo"])
        self.assertEqual(self.held["MNF-GME-1698-002"], ["same_image_variant"])
        chair = self.chairs["MNF-GMT-1306-000"]
        self.assertEqual([chair[field] for field in ("height_cm", "width_cm", "depth_cm")], [105, 68, 57])
        self.assertTrue(any(r["locator"] == "p. 162" for r in chair["bibliography"]))

    def test_model_inputs(self):
        original = legacy_sources()
        archive = self.chairs.keys() & archive_ids()
        self.assertEqual(len(archive_ids()), 2048)
        self.assertLessEqual(original.keys(), archive)
        reviewed = reviews()
        for key in archive - original.keys():
            self.assertIn(key, reviewed)
            self.assertEqual(reviewed[key]["reference"], "museum")
            self.assertIsNone(self.chairs[key]["archived_image_url"])
        refs = list(archive_references(self.chairs, original, reviewed))
        self.assertEqual(by_id(refs), {k: dict(id=k, **ref) for k, ref in original.items()})
        for k, ref in original.items():
            self.assertRegex(ref["sha256"], "^[0-9a-f]{64}$")
            # Some NM filenames include the IIIF image number as well as the accession.
            stems = [k]
            if self.chairs[k]["museum"] == "NM":
                image = re.search(r"/tif/(\d+)\.tif/", self.chairs[k]["image_url"])
                if image:
                    stems.append(k + "_" + image[1])
            self.assertTrue(any(ref["url"].endswith("/STOLAR/glb/" + s + ".glb") for s in stems), k)
            self.assertGreater(ref["bytes"], 1024)
        for file in ("foreground_review", "component_review", "model_review", "geometry_review"):
            self.assertFalse(read_json(FACTS / (file + ".json")).keys() - self.chairs.keys())
        groups = read_json(FACTS / "image_review.json")
        ids = [k for group in groups for k in group]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(set(ids) <= self.chairs.keys())

    def test_replacement_provenance(self):
        reviewed = reviews()
        self.assertFalse(reviewed.keys() - self.chairs.keys())
        self.assertFalse(reviewed.keys() & read_json(FACTS / "model_review.json").keys())
        for key, row in self.chairs.items():
            decision = reviewed.get(key)
            validate_review(row, decision)
            if decision is not None:
                self.assertFalse(archived_mesh(row, decision))
                validate_review(row, decision, mesh_sha256=decision["source_mesh_sha256"])
                if key in self.originals:
                    self.assertNotEqual(decision["source_mesh_sha256"], self.originals[key]["sha256"])
        self.assertTrue(archived_mesh(self.chairs["O118736"], None))
        self.assertFalse(archived_mesh(self.chairs["NMK.2011.0142"], reviewed["NMK.2011.0142"]))

    def test_new_victoria_acquisition_is_independent_of_v1(self):
        key = "O999999999"
        fresh = dict(self.chairs["O118736"], id=key, source_id=key, archived_image_url=None)
        self.assertNotIn(key, archive_ids())
        self.assertFalse(archived_mesh(fresh, None))
        validate_review(fresh, None)
        self.assertEqual(list(archive_references({key: fresh}, {}, {})), [])
        with self.assertRaisesRegex(ValueError, "Unexpected archive"):
            list(archive_references({key: fresh}, {key: self.originals["O118736"]}, {}))
        wrong = dict(fresh, archived_image_url=self.chairs["O118736"]["archived_image_url"])
        with self.assertRaisesRegex(ValueError, "Unexpected photo"):
            validate_review(wrong, None)
        with self.assertRaisesRegex(ValueError, "Unexpected archive"):
            validate_review(wrong, dict(method="TripoSR", threshold=11, reference="archive",
                                        reason="Rebuild", image_sha256=wrong["image_sha256"],
                                        source_mesh_sha256="a" * 64))

    def test_first_mesh_needs_verified_museum_photo(self):
        key = "O118736"
        row = dict(self.chairs[key], archived_image_url=None)
        review = dict(method="TripoSR", threshold=25, reference="museum", reason="First mesh",
                      image_sha256=row["image_sha256"], source_mesh_sha256="a" * 64)
        self.assertEqual(list(archive_references({key: row}, {}, {key: review})), [])
        for invalid in ({}, {key: dict(review, image_sha256="0" * 64)}, {key: dict(review, reference="archive")}):
            with self.assertRaises(ValueError):
                list(archive_references({key: row}, {}, invalid))
        with self.assertRaises(ValueError):
            list(archive_references({key: self.chairs[key]}, {}, {key: dict(review, reference="archive")}))

    def test_replacement_cannot_move_to_another_input(self):
        from katalog.common import fingerprint
        record = self.chairs["NMK.2011.0142"]
        decision = reviews()[record["id"]]
        self.assertNotEqual(fingerprint(record, None), fingerprint(record, None, reconstruction=decision))
        for change in (dict(reference="museum"), dict(threshold=0), dict(threshold=True), dict(reason="  "),
                       dict(image_sha256="0" * 64), dict(method="Other"), dict(unknown=True)):
            with self.assertRaises(ValueError):
                validate_review(record, {**decision, **change})
        with self.assertRaises(ValueError):
            validate_review(record, decision, mesh_sha256="1" * 64)

    def test_offline_rebuild(self):
        with TemporaryDirectory() as folder:
            restore(Path(folder))
            self.assertEqual(by_id(read_rows(Path(folder) / "working.jsonl")), self.chairs)
            reviewed_out = read_json(FACTS / "model_review.json")
            self.assertEqual(by_id(read_rows(Path(folder) / "model_inputs.jsonl")),
                             {k: r for k, r in self.chairs.items() if k not in reviewed_out})
            self.assertEqual(read_json(Path(folder) / "legacy-manifest.json"), legacy_sources())

    def test_short_description_does_not_replace_production_date(self):
        stool = self.chairs["O372124"]
        self.assertEqual(stool["date_note"], "structured_date_preferred")
        self.assertEqual((stool["dating"], stool["year_from"], stool["year_to"]), ("ca. 1750", 1745, 1754))
        self.assertEqual([(e["role"], e["label"]) for e in stool["date_events"]],
                         [("made", "ca. 1750"), ("V&A · briefDescription", "ca.1850")])
        # A design date may legitimately precede the year this example was made.
        self.assertIsNone(self.chairs["O1160555"]["date_note"])

    def test_ambiguous_dates_and_origin(self):
        fi = self.chairs["FI-heinolanmuseo.hkm-102427"]
        self.assertEqual((fi["dating"], fi["source_dating"], fi["date_note"]),
                         ("1899", "1898", "era_differs_from_creation_range"))
        # The generic geographic index alone was ambiguous. Full LIDO
        # explicitly records Tampere in the 1899 production event.
        self.assertIn("Tampere", fi["geographic_terms"])
        self.assertIn("Tampere", fi["places"])
        self.assertIn(("Tampere", "valmistuspaikka"),
                      [(p["name"], p["role"]) for p in fi["place_relations"]])
        usage = self.chairs["FI-ksm.158530144259900"]
        self.assertIn("käyttöpaikka Jyväskylä, Jyväskylän Lyseo", usage["geographic_terms"])
        self.assertFalse(usage["places"])
        r = self.chairs["FI-kerava_mui.mui-103590"]
        self.assertEqual((r["dating"], r["source_dating"]), ("1952", "1920-l."))
        r = self.chairs["MET-460620"]
        self.assertEqual((r["source_year_from"], r["year_from"], r["year_to"]), (15, 1551, 1600))
        self.assertNotIn("|", self.chairs["MET-548636"]["places"])
        self.assertNotIn("place used", self.chairs["NMAH-303888"]["place_roles"])
        self.assertTrue({"Paris", "New York"} <= set(self.chairs["MET-265"]["places"]))
        self.assertEqual(self.chairs["MET-543868"]["year_to"], -1473)

    def test_historical_agreement(self):
        common = self.history.keys() & self.chairs.keys()
        self.assertGreaterEqual(len(common), 700)
        for key in common:
            comparison = history_fields(self.chairs[key], self.history)
            self.assertEqual(comparison["met_history_dating"], self.history[key]["dating"])
        with self.assertRaises(ValueError):
            history_fields(dict(self.chairs[min(common)], accession="mismatch"), self.history)

    def test_museum_relationships(self):
        # These Panton chairs are separate accessions in different colours.
        # Preserve the source's own "Duplicate" relation and both identifiers.
        red, white = self.chairs["O120564"], self.chairs["O120670"]
        self.assertNotEqual(red["accession"], white["accession"])
        self.assertNotEqual(red["image_sha256"], white["image_sha256"])
        self.assertIn(("O120670", "Duplicate"), [(item["source_id"], item["relation"])
                                                 for item in red["related_objects"]])
        self.assertEqual((red["production_type"], red["accession_year"]), ("Mass produced", 1969))
        self.assertEqual(self.chairs["O184212"]["type_en"], "child's chair")
        self.assertEqual(self.chairs["O101947"]["record_created"], "2004-07-26")
        for row in self.chairs.values():
            self.assertTrue(all(item["source_id"] != row["source_id"] for item in row["related_objects"]))
            self.assertNotIn(row["accession"], row["part_numbers"])
            if row["museum"] == "VA":
                self.assertLessEqual(len(row["medium"]), 200)

    def test_event_scope_and_credits(self):
        fi = self.chairs["FI-kerava_mui.mui-103590"]
        self.assertEqual({(r["role"], r["year_from"]) for r in fi["date_events"]},
                         {("suunnittelu", 1920), ("valmistus", 1952)})
        self.assertEqual(fi["object_rights_holders"], ["Keravan museopalvelut Sinkka"])
        self.assertIn("käsityö", self.chairs["FI-tmk.160990126740900"]["techniques"])
        self.assertIn("myöhäisempire", self.chairs["FI-tmk.160990126740900"]["styles"])
        self.assertEqual(self.chairs["FI-ksm.162944844860400"]["year_to"], 1979)
        self.assertEqual(self.chairs["FI-ksm.163006806516000"]["year_to"], 1974)
        self.assertEqual(self.chairs["MET-1720"]["object_rights"], "Public Domain")
        self.assertIn("Thomas Day", self.chairs["NMAAHC-2017.108.2"]["makers"][0]["name"])
        self.assertGreater(sum(bool(r["styles"]) for r in self.chairs.values() if r["museum"] == "NM"), 200)
        self.assertGreater(sum(bool(r["accession_year"]) for r in self.chairs.values() if r["museum"] == "NM"), 340)

    def test_schema_consistency(self):
        schema = json_schema()
        self.assertEqual(schema["required"], list(schema["properties"]))
        self.assertFalse(schema["additionalProperties"])
        for name in SEATS:
            self.assertIn(name + "_label", schema["properties"])
            self.assertIn(name + "_cm", schema["properties"])


class Review(unittest.TestCase):
    def test_parts_review_binds_to_the_delivered_mesh(self):
        reviews = component_reviews()
        self.assertEqual(reviews["O144065"]["kind"], "assembly")
        self.assertEqual(reviews["O59273"]["kind"], "detail")
        self.assertIsNone(component_note(None, 1, "a" * 64))
        with self.assertRaisesRegex(ValueError, "need review"):
            component_note(None, 2, "a" * 64)
        part = reviews["O144065"]
        self.assertEqual(component_note(part, 2, part["model_sha256"]), part["note"])
        for components, sha in ((1, part["model_sha256"]), (2, "0" * 64)):
            with self.assertRaisesRegex(ValueError, "Stale"):
                component_note(part, components, sha)

    def test_malformed_component_decisions(self):
        review = dict(kind="detail", note="A separate length of wire", model_sha256="b" * 64)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "component_review.json"
            for change in (dict(kind="other"), dict(note=" "), dict(model_sha256=""), dict(extra=True)):
                path.write_text(json.dumps({"sample": {**review, **change}}))
                with self.assertRaisesRegex(ValueError, "Invalid component review"):
                    component_reviews(path.parent)

    def test_shape_and_fragment_limits(self):
        m = dict(scale_ratio=1.01, largest_component_fraction=.88, solid_fraction=.12, triangles=18000,
                 open_edges=0, nonmanifold_edges=0)
        self.assertFalse(list(model_issues(m, False)))
        self.assertIn("fragmented_model", list(model_issues(dict(m, largest_component_fraction=.72), False)))
        self.assertFalse(list(model_issues(dict(m, largest_component_fraction=.72), True)))
        self.assertIn("excessive_axis_scaling", list(model_issues(dict(m, scale_ratio=2), True)))
        self.assertIn("invalid_topology", list(model_issues(dict(m, open_edges=1), False)))
        self.assertIn("insufficient_detail", list(model_issues(dict(m, triangles=1), False)))

    def test_transitive_photo_groups(self):
        keys = ["B", "C", "A", "D"]
        pairs = [dict(left=a, right=b, distance=x, mean_abs_error=y)
                 for a, b, x, y in [("A", "B", 3, 11), ("C", "B", 5, 12), ("C", "D", 1, 13),
                                     ("D", "A", 6, 10), ("A", "Z", 0, 1)]]
        self.assertEqual(photo_groups(keys, pairs), {"A": ("A", 3), "B": ("A", 3), "C": ("A", 3), "D": ("D", 1)})
        self.assertEqual(photo_groups(keys, reversed(pairs)), photo_groups(keys, pairs))

    def test_repeated_mesh_and_photo_variants(self):
        def row(k):
            return dict(institution="A", accession=k, pixel_sha256=k, image_sha256=k, shape_sha256=k,
                        source_mesh_sha256=k, preview_sha256=k, model_sha256=k)
        rows = {k: row(k) for k in "ABCDE"}
        rows["E"]["shape_sha256"] = "A"
        rows["D"]["pixel_sha256"] = "A"
        rejected = {}
        remove_repeats(rows, [["X", "C", "B"]], rejected)
        self.assertEqual(sorted(rows), ["A", "C"])
        self.assertEqual(rejected["B"], ["same_photo_variant:C"])
        self.assertEqual(rejected["E"], ["shared_shape_sha256:A"])
        self.assertEqual(rejected["D"], ["shared_pixel_sha256:A"])
        with self.assertRaises(ValueError):
            remove_repeats(rows, [["X", "C"], ["C", "Z"]], rejected)


if __name__ == "__main__":
    unittest.main()
