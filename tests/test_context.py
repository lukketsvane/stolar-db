"""Historical associations remain distinct from production and ownership of image rights."""

from xml.etree import ElementTree
import unittest

from katalog import context
from katalog.common import FACTS, by_id, read_rows


class Context(unittest.TestCase):
    def test_source_people_keep_their_roles(self):
        source = {"name": [
            {"label": "Style of", "content": "A. Example"},
            {"label": "Owned by", "content": "A. Example"},
            {"label": "Owned by", "content": "A. Example"},
            {"label": "Manufacturer", "content": "B. Example"},
            {"label": "Collector", "content": "Unidentified"},
        ], "place": [
            {"label": "place made", "content": "Paris"},
            {"label": "place used", "content": "Rome"},
        ]}
        records = context.smithsonian(source, {"culture": ["Example"]})
        self.assertEqual([(entry["name"], entry["role"]) for entry in records], [
            ("A. Example", "Style of"), ("A. Example", "Owned by"),
            ("Rome", "place used"), ("Example", "Indexed culture"),
        ])

    def test_use_is_town_level_only(self):
        root = ElementTree.fromstring("""
          <lido><event><eventType><term>käyttö</term></eventType>
          <eventPlace><displayPlace>Street and town</displayPlace>
          <place><namePlaceSet>
            <appellationValue label="kunta/kaupunki (Suomi)">Turku</appellationValue>
            <appellationValue label="katuosoite">Street 12</appellationValue>
            <appellationValue>Other</appellationValue>
          </namePlaceSet></place></eventPlace></event>
          <event><eventType><term>valmistus</term></eventType>
          <eventPlace><place><namePlaceSet>
            <appellationValue label="kunta/kaupunki (Suomi)">Pori</appellationValue>
          </namePlaceSet></place></eventPlace></event></lido>""")
        self.assertEqual(context.finnish(root), [
            dict(name="Turku", kind="place", role="käyttö", authority=None)
        ])

    def test_victoria_local_keys_and_relationships(self):
        source = {"contentPlaces": [{"text": "Paris", "id": "A1"}],
                  "associatedEvents": [{"text": "Fair", "id": "V2"}],
                  "associatedPerson": [{"text": "Example", "id": "N1"}]}
        rows = context.victoria(source)
        self.assertEqual({(r["role"], r["kind"], r["authority"]) for r in rows}, {
            ("Subject", "place", "A1"), ("Associated with", "event", "V2"), ("Associated with", "agent", "N1")
        })

    def test_bibliography_is_short_plain_text(self):
        raw = dict(citation="Author. <em>Title</em> &amp; year", page_number="Fig. 10",
                   url="http://www.jstor.org/stable/123")
        entries = context.references("CMA", {"citations": [raw, raw, {"citation": "a" * 501}]})
        self.assertEqual(entries, [dict(citation="Author. Title & year", locator="Fig. 10",
                                        url="https://www.jstor.org/stable/123", authority=None)])
        self.assertEqual(context.references("VA", {"bibliographicReferences": [
            dict(reference={"text": "Catalogue", "id": "B1"}, free="", details="p. 88"),
            dict(reference={}, free="<font -u>Chairs</font>", details=""),
        ]}), [dict(citation="Catalogue", authority="B1", locator="p. 88", url=None),
              dict(citation="Chairs", authority=None, locator=None, url=None)])
        for unsafe in ("javascript:alert(1)", "https://archive.org.example.com/book", "https://archive.org@a.com",
                       "https://archive.org/a b", "http://example.org/"):
            self.assertIsNone(context.citation_url(unsafe))
        item = dict(associated_entities=[], bibliography=entries, id="test")
        context.validate(item)
        with self.assertRaises(ValueError):
            context.validate(dict(item, bibliography=entries * 2))

    def test_library_record_and_free_reference_keep_their_own_citations(self):
        item = dict(reference={"text": "Chairs in the collection", "id": "B19"}, details="p. 35",
                    free="From: Smith, <u>Furniture</u>\r\n(London 1930), cat. 543.\r\nChair; oak with a cane seat.")
        self.assertEqual(context.references("VA", {"bibliographicReferences": [item, item]}), [
            dict(citation="Chairs in the collection", locator="p. 35", url=None, authority="B19"),
            dict(citation="Smith, Furniture (London 1930), cat. 543.", locator=None, url=None, authority=None)])
        for note in ("Contents of the Hôtel Lambert, a Paris house", "Illustrated p.60",
                     "For further information on this chair: https://example.org", "Literature"):
            self.assertFalse(context.free_reference(note))
        self.assertEqual(context.free_reference("Illustrated in:\n<em>Woodwork, 1973</em>"), "Woodwork, 1973")

    def test_source_evidence(self):
        rows = by_id(read_rows(FACTS / "observations.jsonl.gz"))
        edition = next(v for v in rows["RM-200318392"]["bibliography"]
                       if v["authority"] == "https://id.rijksmuseum.nl/30125657")
        self.assertIn("Catalogus van meubelen en betimmeringen", edition["citation"])
        self.assertEqual(edition["locator"], "nr. 466")
        self.assertTrue(edition["url"].endswith("biblionumber=25657"))
        chair = rows["NMAAHC-2010.28.6"]
        self.assertTrue(any(t["name"].startswith("Robert Smalls") and t["role"] == "Owned by"
                            for t in chair["associated_entities"]))
        self.assertFalse(any("Smalls" in m["name"] for m in chair["makers"]))
        self.assertFalse(chair["places"])
        side = rows["CH-1927-20-3"]
        self.assertEqual(side["associated_entities"][0]["role"], "Style of")
        self.assertFalse(side["makers"])
        self.assertIn({"number": "182022", "kind": "accession number"}, rows["NMAH-318224"]["other_numbers"])
        chair = rows["O1359610"]
        self.assertTrue(any(v["name"] == "Kenzo Tange" and v["role"] == "Associated with"
                            for v in chair["associated_entities"]))
        self.assertTrue(any(v["authority"] == "AUTH345215" and "Plywood: A Material Story" in v["citation"]
                            for v in chair["bibliography"]))
        for entry in rows["O76449"]["bibliography"]:
            self.assertNotIn("the open back consists", entry["citation"])
