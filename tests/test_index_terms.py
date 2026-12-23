"""Bilingual filters can always be traced to an original word or phrase."""

import unittest

from katalog.index_terms import search_terms
from katalog.inputs import select_snapshot


def matches(medium, materials=(), techniques=()):
    row = dict(medium=medium, materials=materials, techniques=techniques,
               materials_source="indexed" if materials else "medium")
    return {t["label_en"]: t for t in search_terms(row)}


class BilingualSearch(unittest.TestCase):
    def test_equivalent_source_words_and_case(self):
        for word in ("Bøk", "beech", "beechwood", "Pyökki"):
            entry = matches(word)["beech"]
            self.assertEqual(entry, dict(kind="wood", label_en="beech", label_nn="bøk",
                                         source_field="medium", matched_text=word))
        self.assertEqual(matches("BJØRK, pähkinäpuu")["walnut"]["label_nn"], "valnøtt")
        self.assertEqual(matches("wood", techniques=["puutyö; petsaus"])["staining"]["matched_text"], "petsaus")

    def test_explicit_source_index_takes_precedence(self):
        terms = matches("Gilded and carved oak, oak veneer", ["Oak"], ["gilding"])
        self.assertEqual(set(terms), {"oak", "gilding", "carving", "veneering"})
        self.assertEqual(terms["oak"]["source_field"], "materials")
        self.assertEqual(terms["oak"]["matched_text"], "Oak")
        self.assertEqual(terms["gilding"]["source_field"], "techniques")
        self.assertEqual(terms["gilding"]["matched_text"], "gilding")
        self.assertEqual(terms["carving"]["matched_text"], "carved")

    def test_do_not_match_embedded_words_or_imitations(self):
        terms = matches("Beechwood, stained to imitate rosewood, with mahogany-colour stain")
        self.assertEqual(set(terms), {"beech", "staining"})
        self.assertFalse(matches("faux oak, walnut effect, pine-coloured, imitation ebony"))
        self.assertFalse(matches("turntable, splashed finish, deal or plywood, oakum, spine, wooden seat"))
        self.assertEqual(set(matches("tulip poplar, ebonized beech")), {"tulip tree", "ebonising", "beech"})

    def test_snapshot_witnesses_are_present_and_unique(self):
        rows, _ = select_snapshot()
        for row in rows.values():
            terms = search_terms(row)
            self.assertEqual(len(terms), len({(p["kind"], p["label_en"]) for p in terms}))
            for item in terms:
                values = row[item["source_field"]]
                fields = [values] if isinstance(values, str) else values
                self.assertTrue(any(item["matched_text"] in field for field in fields), row["id"])
                if item["kind"] == "wood":
                    self.assertIn("wood", row["material_groups"], row["id"])
        self.assertIn("gilding", {p["label_en"] for p in search_terms(rows["RM-200318392"])})

    def test_link_only_explicit_styles(self):
        from katalog.names import named_terms
        item = dict(styles=["Rokokko", "uusrokokoo", "Regence", "Regency", "19th century"],
                    legacy_style="Bauhaus", attribution="in the style of Chippendale")
        labels = {terms[0]: raw for kind, terms, field, raw in named_terms(item)}
        self.assertEqual(labels, {"Rococo": "Rokokko", "Rococo Revival": "uusrokokoo",
                                  "Régence": "Regence", "Regency": "Regency"})

    def test_qualified_locations_and_literal_hierarchy(self):
        from katalog.names import named_terms
        item = dict(places=["Wien, Itävalta", "possibly Germany", "London", "Suomi?", "Nord",
                            "Normandy or England", "New England", "Tukholma"], culture="Swedish")
        labels = {terms[0]: raw for kind, terms, field, raw in named_terms(item)}
        self.assertEqual(labels, {"Austria": "Wien, Itävalta", "Vienna": "Wien, Itävalta",
                                  "Germany": "possibly Germany", "London": "London", "Finland": "Suomi?",
                                  "New England": "New England", "Stockholm": "Tukholma"})
        self.assertEqual(len(list(named_terms(dict(places=["England", "United Kingdom", "Great Britain"])))), 3)

    def test_same_term_once_across_source_spellings(self):
        row = dict(medium="wood", materials=[], materials_source="medium", techniques=[],
                   styles=["Art Nouveau", "Jugend"], places=["Norge", "Norway"])
        labels = [(t["kind"], t["label_en"], t["matched_text"]) for t in search_terms(row)]
        self.assertEqual(labels, [("style", "Art Nouveau", "Art Nouveau"), ("place", "Norway", "Norge")])
