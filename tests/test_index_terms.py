"""Bilingual filters can always be traced to an original word or phrase."""

import unittest

from katalog import features
from katalog.index_terms import search_terms
from katalog.inputs import select_snapshot


def matches(medium, materials=(), techniques=()):
    row = dict(medium=medium, materials=materials, techniques=techniques,
               materials_source="indexed" if materials else "medium")
    return {t["label_en"]: t for t in search_terms(row)}


class BilingualSearch(unittest.TestCase):
    def test_finnish_material_phrases_retain_original_forms(self):
        for wording, term in [("mahongista", "mahogany"), ("koivuvaneria", "birch"),
                              ("Tamminen", "oak"), ("sametilla", "velvet"),
                              ("Teräsputkirunko", "steel"), ("rottinkipunosta", "rattan"),
                              ("keinonahkaverhoilu", "imitation leather")]:
            self.assertEqual(matches(wording)[term]["matched_text"], wording)
        self.assertFalse({"beech", "birch"} & matches("Pyökki- tai koivurunkoinen").keys())
        self.assertNotIn("leather", matches("Bergamoidnahkainen istuinpehmike"))

    def test_furniture_vocabulary_does_not_overstate_the_species(self):
        for raw, label in [("Hardwood", "hardwood"), ("Lehtipuu", "hardwood"), ("havupuu", "softwood"),
                           ("tulipwood", "tulipwood"), ("Huali", "huali"), ("sycamore", "sycamore"),
                           ("Wood (jizhimu)", "chicken-wing wood"), ("Chicken-wing wood (jichimu)", "chicken-wing wood")]:
            self.assertEqual(list(matches(raw)), [label], raw)
        self.assertEqual(list(matches("tulipwood (American)")), ["tulip tree"])
        self.assertEqual(set(matches("oak or ash")), {"ash", "oak"})
        for code in ("VA", "NM"):
            row = dict(museum=code, medium="Or", materials=["Or"], materials_source="indexed", techniques=[])
            self.assertEqual([t["label_en"] for t in search_terms(row)], ["alder"] if code == "NM" else [])
            self.assertFalse(search_terms(dict(row, materials_source="medium")))

    def test_variants_of_techniques_and_upholstery(self):
        for phrase, expected in [
                ("Koivuviilutettu, lakattu", {"birch", "veneering", "lacquering"}),
                ("Finnish chair, paperinaruverhoilu", {"paper", "upholstery"}),
                ("keinonahkaverhoilu", {"imitation leather", "upholstery"}),
                ("Utskåret, beiset og fernissert", {"carving", "staining", "varnishing"}),
                ("Innlagt, forgylt, dreid", {"inlay", "gilding", "turning"}),
                ("Silkefløyel", {"silk", "velvet"}),
                ("silkedamask", {"silk", "damask"}),
                ("silkeatlask", {"silk", "satin"}),
                ("verhoilukankaalla", {"upholstery fabric"})]:
            self.assertEqual(set(matches(phrase)), expected, phrase)
        self.assertEqual(matches("wood", techniques=["Profilering"])["profiling"]["source_field"], "techniques")
        self.assertEqual(matches("wood", techniques=["Käsityöläisvalmiste"])["handcraft"]["label_nn"], "handverk")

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
        self.assertFalse(matches("turntable, splashed finish, deal, oakum, spine, wooden seat"))
        self.assertEqual(set(matches("deal or plywood")), {"plywood"})
        self.assertEqual(set(matches("tulip poplar, ebonized beech")), {"tulip tree", "ebonising", "beech"})

    def test_specific_materials_retain_a_witness_and_avoid_inferred_fibres(self):
        terms = matches("plywood, brass, velvet upholstery", ["Koivuvaneri", "Messinki", "Sametti"])
        self.assertEqual(terms["plywood"], dict(kind="substance", label_en="plywood", label_nn="kryssfiner",
                                                source_field="materials", matched_text="Koivuvaneri"))
        self.assertEqual(terms["birch"]["matched_text"], "Koivuvaneri")
        self.assertEqual(terms["brass"]["matched_text"], "Messinki")
        self.assertEqual(terms["velvet"]["label_nn"], "fløyel")
        self.assertNotIn("silk", terms)
        self.assertNotIn("cotton", terms)
        self.assertEqual(set(matches("Polyurethan Foam and aluminium")), {"polyurethane", "foam", "aluminium"})

    def test_material_names_distinguish_lookalikes_and_preserve_source_disagreements(self):
        terms = matches("satinwood, paper, artificial silk, imitation leather, ivory-coloured thread")
        self.assertEqual(set(terms), {"satinwood", "paper", "artificial silk", "imitation leather"})
        self.assertFalse(matches("cottonwood, mock silk, faux brass, wool-like, iron-coloured"))
        self.assertEqual(set(matches("Mahogany and horse hair with satin")), {"mahogany", "horsehair", "satin"})
        # A broad material heading can co-exist with a more specific description.
        evidence = matches("Faux leather made from a kaolin filled resin", ["leather"])
        self.assertEqual(evidence["leather"]["source_field"], "materials")
        self.assertEqual(evidence["imitation leather"]["matched_text"], "Faux leather")

    def test_snapshot_witnesses_are_present_and_unique(self):
        rows, _ = select_snapshot()
        for row in rows.values():
            terms = search_terms(row)
            self.assertEqual(len(terms), len({(p["kind"], p["label_en"]) for p in terms}))
            for item in terms:
                if item["source_field"] in features.DESCRIPTIONS.values():
                    witness = features.index()[row["id"]]
                    self.assertEqual(witness["field"], item["source_field"])
                    self.assertEqual(item["kind"], "feature")
                    self.assertIn(item["matched_text"], witness["phrases"])
                    continue
                values = row[item["source_field"]]
                fields = [values] if isinstance(values, str) else values
                self.assertTrue(any(item["matched_text"] in field for field in fields), row["id"])
                if item["kind"] == "wood":
                    self.assertIn("wood", row["material_groups"], row["id"])
        self.assertIn("gilding", {p["label_en"] for p in search_terms(rows["RM-200318392"])})
        self.assertIn(("substance", "silk", "silke", "silk"),
                      {(t["kind"], t["label_en"], t["label_nn"], t["matched_text"])
                       for t in search_terms(rows["RM-200318392"])})
        self.assertEqual({p["label_en"] for p in search_terms(rows["NMK.2005.0638"]) if p["kind"] == "substance"},
                         {"plywood", "leather"})
        self.assertTrue(set(features.index()) <= rows.keys())
        found = features.for_chair(rows["RM-200320655"])
        self.assertIn(("H-stretcher", "H-vormig kruis"), {(p["label_en"], p["matched_text"]) for p in found})
        self.assertIn("swivel base", {p["label_en"] for p in features.for_chair(rows["O144553"])})
        for key in ("O119009", "O8281", "O232826", "O94225"):
            self.assertNotIn("castors", {p["label_en"] for p in features.for_chair(rows[key])})

    def test_distinguish_stretchers_in_three_languages(self):
        for word in ("H-tuki", "H-form stretchers", "H-shaped stretcher", "H-vormig kruis"):
            self.assertEqual(list(features.extract(word)), [word])
            self.assertEqual(features.describe(word, "medium")["label_en"], "H-stretcher")
        self.assertEqual(features.describe("X-vormige kruis", "referred_to_by")["label_en"], "X-stretcher")
        chair = dict(title="Folding chair", medium="Folding frame with raked back legs")
        terms = features.for_chair(chair)
        self.assertEqual([t["label_en"] for t in terms], ["folding frame", "raked rear legs"])
        self.assertEqual(terms[0]["source_field"], "title")

    def test_ignore_missing_features(self):
        for phrase in ("without arm rests", "castors, now removed", "castors are now missing",
                       "no brass castors", "formerly fitted with casters", "upholstered seat (since removed)",
                       "cane seat rails", "curved back rails", "backless", "unturned legs"):
            self.assertEqual(list(features.extract(phrase)), [], phrase)
        self.assertEqual(list(features.extract("Castors. No armrests.")), ["Castors"])

    def test_check_description_identity_and_phrases(self):
        row = dict(id="O123", source_id="O123", accession="1", museum="VA")
        source = dict(row, field="physicalDescription", phrases=["Cabriole legs"])
        self.assertEqual(features.for_chair(row, {"O123":source})[0]["matched_text"], "Cabriole legs")
        for change in (dict(id="O001"), dict(accession="2"), dict(museum="RM"), dict(source_id="O1234"),
                       dict(field="notes"), dict(phrases=[]), dict(phrases=["No cabriole legs"])):
            with self.assertRaises(ValueError):
                features.for_chair(row, {"O123":dict(source, **change)})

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

    def test_frame_construction_has_direct_evidence(self):
        for word, label in (("Stålrørstol", "tubular steel"), ("Stahlrohrstuhl", "tubular steel"),
                            ("Klappstol", "folding frame"), ("Svingstol", "swivel base")):
            term, = features.for_chair(dict(object_type=word))
            self.assertEqual(term["source_field"], "object_type")
            self.assertEqual((term["label_en"], term["matched_text"]), (label, word))
        self.assertFalse(features.for_chair(dict(medium="steel wire, tubular aluminium")))

    def test_same_term_once_across_source_spellings(self):
        row = dict(medium="wood", materials=[], materials_source="medium", techniques=[],
                   styles=["Art Nouveau", "Jugend"], places=["Norge", "Norway"])
        labels = [(t["kind"], t["label_en"], t["matched_text"]) for t in search_terms(row)]
        self.assertEqual(labels, [("style", "Art Nouveau", "Art Nouveau"), ("place", "Norway", "Norge")])
