"""SQLite constraints, ordered child tables, search and links between objects."""

import sqlite3
import unittest

from katalog import database, history
from katalog.catalogue import normalize
from katalog.schema import COLUMNS, types
from test_catalogue import fact


def sample(key, source, accession):
    row = normalize(dict(fact(key, accession), source_id=source))
    row["image_sha256"] = "image-" + key
    row["related_objects"] = [
        dict(source_id="R2", accession="ACC 02", relation="Set", url="https://example.org/2"),
        dict(source_id="R3", accession="ACC 03", relation="Set", url="https://example.org/3"),
    ] if source == "R1" else []
    row["part_types"] = ["Cushion", "Handle"]
    row["makers"] = [dict(name="Øyvind", role="designer", authority="A1", qualifier=None)]
    row["places"] = ["Oslo"]
    for name, spec in COLUMNS.items():
        if name in row:
            continue
        kind = types(spec)[0]
        if "null" in types(spec):
            row[name] = None
        elif kind == "string":
            row[name] = name + key
        elif kind == "array":
            row[name] = []
        elif kind == "boolean":
            row[name] = False
        else:
            row[name] = spec.get("minimum", 1)
    return row


class Database(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        database.create(self.db)
        self.rows = [sample("CH-2", "R2", "ACC 02"), sample("CH-1", "R1", "ACC 01")]
        database.insert(self.db, self.rows)

    def test_acquisition_and_credit_search(self):
        row = dict(sample("RM-3", "R3", "ACC 03"), museum="RM", acquisition_method="gift",
                   credit_line="Gift of Baron van der Heydt", acquisition_statement="schenking 1959",
                   accession_year=1959)
        database.insert(self.db, [row])
        database.verify(self.db, self.rows + [row])
        self.assertEqual(self.db.execute(
            "SELECT id FROM chairs WHERE acquisition_method='gift' AND accession_year=1959 "
            "AND id IN (SELECT id FROM search WHERE search MATCH 'heydt AND schenking')"
        ).fetchall(), [("RM-3",)])

    def test_photo_palette_search_order_and_constraints(self):
        row = sample("CH-3", "R3", "ACC 03")
        row["photo_palette"] = [
            dict(hex="#0000FF", family="blue", share_pct=72.8),
            dict(hex="#1946A2", family="blue", share_pct=27.2),
        ]
        database.insert(self.db, [row])
        database.verify(self.db, self.rows + [row])
        self.assertEqual(self.db.execute(
            "SELECT chair_id, SUM(share_pct) FROM photo_palette WHERE family='blue' GROUP BY chair_id"
        ).fetchall(), [("CH-3", 100.0)])
        self.assertEqual(self.db.execute(
            "SELECT id FROM search WHERE search MATCH 'blue AND 1946A2'"
        ).fetchall(), [("CH-3",)])
        for change in ("hex='#0000FF'", "hex='#00ZZ00'", "hex='1234567'", "position=4",
                       "family='indigo'", "share_pct=101", "share_pct=0"):
            with self.subTest(change=change), self.assertRaises(sqlite3.IntegrityError):
                self.db.execute("UPDATE photo_palette SET " + change + " WHERE position=1")

    def test_secondary_types_are_searchable_and_bound_to_one_object(self):
        row = sample("CH-3", "R3", "ACC 03")
        row["title"] = "Folding armchair"
        from katalog.seating import type_terms
        row["type_terms"] = type_terms(row)
        database.insert(self.db, [row])
        database.verify(self.db, self.rows + [row])
        terms = self.db.execute("""SELECT label_en, source_field FROM type_terms
                                   WHERE chair_id = 'CH-3' ORDER BY position""").fetchall()
        self.assertEqual(terms, [("folding chair", "title"), ("armchair", "title")])
        self.assertEqual(self.db.execute("SELECT id FROM search WHERE search MATCH 'Armstol'").fetchall(),
                         [("CH-3",)])
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE type_terms SET label_en='armchair' WHERE chair_id='CH-3'")

    def test_marks_round_trip_in_source_order_and_are_searchable(self):
        from katalog.marks import entry
        row = sample("CH-3", "R3", "ACC 03")
        row["marks"] = [entry("notes.Markings", 1, "VI", location="Underneath"),
                        entry("notes.Markings", 4, "Bambino", note="Gold lettering")]
        database.insert(self.db, [row])
        database.verify(self.db, self.rows + [row])
        self.assertEqual(self.db.execute("SELECT text, source_position FROM marks ORDER BY position").fetchall(),
                         [("VI", 1), ("Bambino", 4)])
        for word in ("lettering", "Underneath", "Bambino"):
            self.assertEqual(self.db.execute("SELECT id FROM search WHERE search MATCH ?", (word,)).fetchall(),
                             [("CH-3",)])
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE marks SET source_position=1")

    def test_catalogue_groups_keep_each_object_and_each_basis(self):
        pair = [sample("CH-3", "R3", "ACC 03"), sample("CH-4", "R4", "ACC 04")]
        for row in pair:
            row["catalogue_groups"] = [dict(group_id="pair-CH-3", kind="pair", basis="title",
                                             reference="Chair from a pair", members=2)]
        database.insert(self.db, pair)
        database.verify(self.db, self.rows + pair)
        self.assertEqual(self.db.execute(
            "SELECT c.accession FROM catalogue_groups g JOIN chairs c ON g.chair_id=c.id "
            "WHERE group_id='pair-CH-3' ORDER BY c.accession"
        ).fetchall(), [("ACC 03",), ("ACC 04",)])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM search WHERE search MATCH 'pair'").fetchone(), (2,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE catalogue_groups SET members=3")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO catalogue_groups SELECT chair_id, 1, group_id, kind, basis, members, "
                            "reference FROM catalogue_groups")

    def test_readings_keep_separate_heights_and_an_unstated_unit(self):
        from katalog.readings import reading
        row = sample("OK-1", "R5", "ACC 05")
        row.update(museum="NM", legacy_page_url="https://example.org/1", legacy_seat_height_cm=40,
                   dimension_readings=[
                       reading("object_page", "unspecified", "Høyde", "43"),
                       reading("catalogue_2020", "unspecified", "Høyde", "40 cm"),
                       reading("catalogue_2020", "unspecified", "Høyde", "58 cm"),
                   ])
        database.insert(self.db, [row])
        database.verify(self.db, self.rows + [row])
        self.assertEqual(self.db.execute(
            "SELECT text, value_cm FROM dimension_readings WHERE axis='height' ORDER BY position"
        ).fetchall(), [("43", None), ("40 cm", 40), ("58 cm", 58)])
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE chairs SET seat_height_cm=legacy_seat_height_cm WHERE id='OK-1'")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE chairs SET legacy_page_url=NULL WHERE id='OK-1'")

    def test_paired_dimensions_keep_fractions_and_unique_axes(self):
        row = sample("MET-4", "R4", "ACC 04")
        row["dimension_checks"] = [
            dict(axis="height", inches_text="16 3/16", converted_cm=41.116, printed_cm=41.1, status="consistent"),
            dict(axis="depth", inches_text="29 15/16", converted_cm=76.041, printed_cm=53.2, status="unit_conflict"),
        ]
        database.insert(self.db, [row])
        database.verify(self.db, self.rows + [row])
        self.assertEqual(self.db.execute(
            "SELECT chair_id, axis, inches_text, converted_cm, printed_cm "
            "FROM dimension_checks WHERE status='unit_conflict'"
        ).fetchall(), [("MET-4", "depth", "29 15/16", 76.041, 53.2)])
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE dimension_checks SET axis='height' WHERE axis='depth'")

    def test_repair_anchors_remain_signed_and_ordered(self):
        chair = sample("CH-3", "R3", "ACC 03")
        chair["frame_repairs"] = [
            dict(kind="stretcher", x1_mm=-78.5, y1_mm=123, z1_mm=-11,
                 x2_mm=65, y2_mm=122, z2_mm=-9, radius_mm=8.5, arc_y_mm=0, arc_z_mm=0),
            dict(kind="upright", x1_mm=167, y1_mm=272, z1_mm=88,
                 x2_mm=166, y2_mm=310, z2_mm=89, radius_mm=9, arc_y_mm=0, arc_z_mm=0),
            dict(kind="back_rail", x1_mm=-88, y1_mm=640, z1_mm=-185,
                 x2_mm=86, y2_mm=642, z2_mm=-181, radius_mm=7.5, arc_y_mm=20, arc_z_mm=-12),
        ]
        database.insert(self.db, [chair])
        repairs = self.db.execute("SELECT kind, x1_mm, y2_mm, radius_mm, arc_y_mm, arc_z_mm FROM frame_repairs "
                                  "WHERE chair_id=? ORDER BY position", ("CH-3",)).fetchall()
        self.assertEqual(repairs, [("stretcher", -78.5, 122, 8.5, 0, 0), ("upright", 167, 310, 9, 0, 0),
                                   ("back_rail", -88, 642, 7.5, 20, -12)])

    def test_foot_adjustments_preserve_corner_and_fractional_gap(self):
        from katalog.provenance import foot_adjustments
        chair = sample("CH-3", "R3", "ACC 03")
        chair["foot_adjustments"] = foot_adjustments(
            {"height_cm": 85}, {"reason": "Level feet", "feet_mm": [130, 0, 12.25, 13.1, .7]})
        database.insert(self.db, [chair])
        database.verify(self.db, self.rows + [chair])
        self.assertEqual(self.db.execute(
            "SELECT corner, gap_mm, fixed_above_mm FROM foot_adjustments WHERE chair_id=? ORDER BY position",
            ("CH-3",)).fetchall(), [("-X -Z", 0, 130), ("-X +Z", 12.25, 130),
                                    ("+X -Z", 13.1, 130), ("+X +Z", .7, 130)])

    def test_linked_objects_and_search(self):
        database.verify(self.db, self.rows)
        self.assertEqual(self.db.execute("SELECT * FROM linked_chairs").fetchall(), [("CH-1", "CH-2", "Set")])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM associations").fetchone(), (2,))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM search WHERE search MATCH 'cushion'").fetchone(), (2,))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM search WHERE search MATCH 'Øyvind'").fetchone(), (2,))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM search WHERE search MATCH 'designer'").fetchone(), (2,))
        self.assertEqual(self.db.execute("SELECT id FROM search WHERE search MATCH 'Set'").fetchall(), [("CH-1",)])

    def test_shape_matches_are_separate_from_museum_associations(self):
        chair = sample("CH-3", "R3", "ACC 03")
        chair["shape_neighbors"] = [dict(target_id="CH-2", distance=.18), dict(target_id="CH-1", distance=.245)]
        database.insert(self.db, [chair])
        database.verify(self.db, self.rows + [chair])
        matches = self.db.execute("""
            SELECT c.accession, s.distance FROM shape_neighbors s
            JOIN chairs c ON s.target_id=c.id WHERE s.chair_id='CH-3' ORDER BY s.position
        """).fetchall()
        self.assertEqual(matches, [("ACC 02", .18), ("ACC 01", .245)])
        for target in ("CH-3", "absent", "CH-2"):
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.execute("INSERT INTO shape_neighbors VALUES ('CH-3', 2, ?, .3)", (target,))

    def test_source_associations_and_references(self):
        chair = sample("CH-3", "R3", "ACC 03")
        chair["associated_entities"] = [dict(name="Tammisaari", role="käyttö", kind="place", authority=None)]
        chair["bibliography"] = [dict(citation="Sari. Chairs of Finland.", locator="p. 20", url=None, authority=None)]
        database.insert(self.db, [chair])
        database.verify(self.db, self.rows + [chair])
        self.assertEqual(self.db.execute("SELECT name, role FROM associated_entities").fetchall(),
                         [("Tammisaari", "käyttö")])
        self.assertEqual(self.db.execute("SELECT locator FROM bibliography").fetchall(), [("p. 20",)])
        for term in ("Tammisaari", "Finland"):
            self.assertEqual(self.db.execute("SELECT id FROM search WHERE search MATCH ?", (term,)).fetchall(),
                             [("CH-3",)])
        self.assertEqual(self.db.execute("SELECT * FROM places WHERE name='Tammisaari'").fetchall(), [])

    def test_supplementary_photo_sizes_credits_and_terms(self):
        chair = sample("FI-3", "R3", "ACC 03")
        chair["other_images"] = [dict(image_url="https://www.finna.fi/Cover/Show?index=1",
                                      image_rights="https://creativecommons.org/licenses/by/4.0/",
                                      image_credit="Kuvaaja", source="FI · imagesExtended", sha256="c" * 64,
                                      phash="a" * 16, pixel_sha256="d" * 64, width_px=600, height_px=900)]
        database.insert(self.db, [chair])
        database.verify(self.db, self.rows + [chair])
        self.assertEqual(self.db.execute(
            "SELECT chair_id, image_credit, width_px, height_px FROM other_images"
        ).fetchall(), [("FI-3", "Kuvaaja", 600, 900)])
        self.assertEqual(self.db.execute("SELECT id FROM search WHERE search MATCH 'Kuvaaja'").fetchall(),
                         [("FI-3",)])

    def test_search_history_independently_of_production(self):
        chair = sample("FI-3", "R3", "ACC 03")
        chair["history_events"] = [
            history.event(history.USE, None, "käyttöaika 1951-1965"),
            history.event(history.SHOW, "Käsityö", "23.4.2021 29.5.2022"),
        ]
        database.insert(self.db, [chair])
        database.verify(self.db, self.rows + [chair])
        self.assertEqual(self.db.execute(
            "SELECT kind,year_from,year_to FROM history_events ORDER BY position"
        ).fetchall(), [("use", 1951, 1965), ("exhibition", 2021, 2022)])
        self.assertEqual(self.db.execute("SELECT id FROM search WHERE search MATCH 'Käsityö'").fetchall(),
                         [("FI-3",)])
        self.assertEqual(self.db.execute("SELECT * FROM dating_events WHERE chair_id = 'FI-3'").fetchall(), [])

    def test_maker_directory_is_normalized_and_searchable(self):
        first, second = sample("VA-4", "R4", "ACC 04"), sample("VA-5", "R5", "ACC 05")
        for row in (first, second):
            row["museum"] = "VA"
            row["maker_profiles"] = [dict(authority="A1", name="Øyvind", kind="person", dates="1890–",
                                          nationality="Norwegian", occupation=None, aliases=["Ole"],
                                          wikidata_id=None, ulan_id=None, url="https://api.vam.ac.uk/v2/person/A1")]
        database.insert(self.db, [first, second])
        all_rows = [*self.rows, first, second]
        database.verify(self.db, all_rows)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM maker_profiles").fetchone(), (1,))
        self.assertEqual(self.db.execute("SELECT alias FROM maker_aliases").fetchall(), [("Ole",)])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM credits WHERE profile_name IS NULL").fetchone(), (2,))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM search WHERE search MATCH 'Ole'").fetchone(), (2,))
        self.db.execute("UPDATE maker_aliases SET alias='Incorrect'")
        with self.assertRaisesRegex(ValueError, "aliases"):
            database.verify(self.db, all_rows)

    def test_matching_can_join_sources_without_changing_credits(self):
        chairs = [sample("FI-87", "R87", "ACC 87"), sample("VA-91", "R91", "ACC 91")]
        for row, label in zip(chairs, ("O. Berg", "Berg, Olav")):
            row["museum"] = row["id"].split("-")[0]
            row["makers"].append(dict(name=label, role="designer", authority=None, qualifier="possibly"))
            row["maker_matches"] = [dict(group_id="olav-berg", display_name="Olav Berg",
                                         credit_position=1, basis="name_context")]
        database.insert(self.db, chairs)
        database.verify(self.db, self.rows + chairs)
        self.assertEqual(self.db.execute("SELECT group_id, sources, chairs FROM shared_makers").fetchall(),
                         [("olav-berg", 2, 2)])
        self.assertEqual(self.db.execute(
            "SELECT name, qualifier FROM credits WHERE group_id = 'olav-berg' ORDER BY chair_id"
        ).fetchall(), [("O. Berg", "possibly"), ("Berg, Olav", "possibly")])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM search WHERE search MATCH 'Olav'").fetchone(), (2,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE maker_matches SET credit_position = 2")

    def test_wood_index_is_bilingual_and_unique_per_object(self):
        row = sample("FI-7", "R7", "ACC 07")
        row["search_terms"] = [dict(kind="wood", label_en="birch", label_nn="bjørk",
                                    source_field="medium", matched_text="Koivu")]
        row["medium"] = "Koivu"
        database.insert(self.db, [row])
        database.verify(self.db, self.rows + [row])
        for name in ["birch", "bjørk", "Koivu"]:
            self.assertEqual(self.db.execute("SELECT id FROM search WHERE search MATCH ?", (name,)).fetchall(),
                             [("FI-7",)])
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO search_terms SELECT chair_id, 1, label_en, label_nn, kind, "
                            "source_field, matched_text FROM search_terms")

    def test_indexed_concepts_retain_alternate_languages(self):
        row = sample("FI-3", "R3", "ACC 03")
        row["museum"] = "FI"
        ref = "http://www.yso.fi/onto/koko/p32028"
        row["term_links"] = [dict(label=name, language=language, kind="subject", authority=ref,
                                  aat_id=None, wikidata_id=None)
                             for name, language in [("tuolit", "fi"), ("stuolut", "se")]]
        database.insert(self.db, [row])
        database.verify(self.db, self.rows + [row])
        self.assertEqual(self.db.execute("SELECT label FROM term_links WHERE authority=? ORDER BY position",
                                         (ref,)).fetchall(), [("tuolit",), ("stuolut",)])
        for term in ("stuolut", "p32028"):
            self.assertEqual(self.db.execute("SELECT id FROM search WHERE search MATCH ?", (term,)).fetchall(),
                             [("FI-3",)])

    def test_changed_child_row_or_fulltext_document(self):
        for query, message in [
            ("UPDATE part_types SET term='Wrong term' WHERE position=1", "part_types"),
            ("UPDATE makers SET role='Unknown'", "makers"),
            ("UPDATE search SET title='Incorrect' WHERE id='CH-1'", "full-text"),
        ]:
            self.db.execute("SAVEPOINT example")
            self.db.execute(query)
            with self.assertRaisesRegex(ValueError, message):
                database.verify(self.db, self.rows)
            self.db.execute("ROLLBACK TO example")
            self.db.execute("RELEASE example")

    def test_source_uniqueness(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE chairs SET source_id='R1' WHERE id='CH-2'")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE chairs SET accession='acc 01' WHERE id='CH-2'")


if __name__ == "__main__":
    unittest.main()
