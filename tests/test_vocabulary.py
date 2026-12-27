"""Multilingual terms, local authority identifiers and exact museum links."""

import unittest
from xml.etree.ElementTree import fromstring

from katalog import vocabulary
from katalog.inputs import select_snapshot


class Vocabulary(unittest.TestCase):
    def test_finnish_subjects_skip_licences_and_ambiguous_concepts(self):
        doc = fromstring("""
        <record>
          <subjectConcept>
            <conceptID>http://www.yso.fi/onto/koko/p32028</conceptID>
            <term lang="fi">tuolit</term>
            <conceptID>http://www.yso.fi/onto/koko/p32028</conceptID>
            <term lang="en">chairs</term>
            <term lang="sv">stolar</term>
            <term lang="se">stuolut</term>
            <term lang="en">chairs</term>
          </subjectConcept>
          <subjectConcept>
            <conceptID>http://www.yso.fi/onto/koko/p12</conceptID>
            <conceptID>http://www.yso.fi/onto/koko/p13</conceptID>
            <term lang="en">Unresolved</term>
          </subjectConcept>
          <rightsType><conceptID>CC BY 4.0</conceptID><term>Licence</term></rightsType>
        </record>""")
        links = vocabulary.finnish(doc)
        self.assertEqual([(t["language"], t["label"]) for t in links],
                         [("fi", "tuolit"), ("en", "chairs"), ("sv", "stolar"), ("se", "stuolut")])
        self.assertTrue(all(t["kind"] == "subject" for t in links))
        vocabulary.validate(dict(id="sample", museum="FI", term_links=links))

    def test_links_are_explicit_and_scoped(self):
        va = vocabulary.victoria(dict(techniques=[dict(id="AAT53158", text="Turning")]))
        self.assertEqual(va[0]["authority"], "AAT53158")
        self.assertIsNone(va[0]["aat_id"])
        self.assertIsNone(va[0]["language"])
        vocabulary.validate(dict(id="sample", museum="VA", term_links=va))
        with self.assertRaisesRegex(ValueError, "Unexpected vocabulary"):
            vocabulary.validate(dict(id="sample", museum="RM", term_links=va))
        with self.assertRaisesRegex(ValueError, "Unconfirmed"):
            vocabulary.validate(dict(id="sample", museum="VA", term_links=[dict(va[0], aat_id="53158")]))
        met = vocabulary.met(dict(tags=[dict(term="Griffins", Wikidata_URL="https://www.wikidata.org/wiki/Q130223",
                                             AAT_URL="http://vocab.getty.edu/page/aat/300379594")]))
        self.assertEqual((met[0]["label"], met[0]["aat_id"], met[0]["wikidata_id"]),
                         ("Griffins", "300379594", "Q130223"))
        self.assertFalse(vocabulary.met(dict(tags=[dict(term="Other", Wikidata_URL="https://example.org/Q1")])))
        with self.assertRaisesRegex(ValueError, "Unlinked"):
            vocabulary.validate(dict(id="sample", museum="MET", term_links=met, keywords=[]))

    def test_rijks_links_keep_the_language(self):
        materials = [dict(id="https://id.rijksmuseum.nl/22011907", equivalent=[
            dict(id="http://vocab.getty.edu/aat/300231565")], notation=[
            {"@language": "en", "@value": "textile materials"}, {"@language": "nl", "@value": "textiel"}])]
        links = vocabulary.rijks(dict(made_of=materials))
        self.assertEqual([t["label"] for t in links], ["textile materials", "textiel"])
        self.assertEqual([t["language"] for t in links], ["en", "nl"])
        self.assertTrue(all(t["aat_id"] == "300231565" for t in links))
        with self.assertRaisesRegex(ValueError, "Invalid vocabulary"):
            vocabulary.validate(dict(id="sample", museum="RM", term_links=links * 2))

    def test_rijks_production_distinguishes_methods_and_roles(self):
        def term(key, label):
            return dict(id="https://id.rijksmuseum.nl/" + key, notation=[{"@language": "en", "@value": label}])

        gild = term("2206822", "gild")
        maker = term("2205308", "furniture maker (person)")
        turn = term("22018", "turning")
        event = dict(technique=[gild], part=[dict(technique=[maker, turn, gild])])
        terms = vocabulary.rijks(dict(produced_by=event))
        self.assertEqual([(t["kind"], t["label"]) for t in terms], [
            ("technique", "gild"), ("maker_role", "furniture maker (person)"), ("technique", "turning")])
        with self.assertRaisesRegex(ValueError, "Unmatched maker role"):
            vocabulary.validate(dict(id="sample", museum="RM", term_links=[dict(terms[1], kind="technique")]))

    def test_source_snapshot(self):
        rows, _ = select_snapshot()
        for row in rows.values():
            vocabulary.validate(row)
            if row["museum"] == "RM":
                methods = {t["label"] for t in row["term_links"] if t["kind"] == "technique"}
                roles = {t["label"] for t in row["term_links"] if t["kind"] == "maker_role"}
                self.assertLessEqual(set(row["techniques"]), methods)
                self.assertFalse(set(row["techniques"]) & roles)
        chair = rows["FI-museovirasto.49F00908EF6496EC0C07C28DFF43BF69"]
        zinc = "http://www.yso.fi/onto/koko/p36770"
        self.assertEqual({(v["language"], v["label"]) for v in chair["term_links"]
                          if v["authority"] == zinc and v["kind"] == "material"},
                         {("fi", "sinkki (metallit)"), ("en", "zinc"), ("sv", "zink")})
        self.assertEqual(len(chair["bibliography"]), 2)
        with self.assertRaises(ValueError):
            vocabulary.validate(dict(chair, material_authorities=[]))
        self.assertTrue(any(row["museum"] == "RM" and "gild" in row["techniques"] for row in rows.values()))
        self.assertEqual({k["language"] for row in rows.values() for k in row["term_links"] if k["language"]},
                         {"fi", "sv", "se", "nl", "en", "fr"})
        self.assertTrue(any(t["label"] == "Cuir" and t["language"] == "fr" and t["authority"] == "material-53"
                            for t in rows["MNF-GMT-12988-005"]["term_links"]))
        self.assertTrue(any(t["label"] == "stuolut" and t["language"] == "se"
                            for r in rows.values() for t in r["term_links"]))
