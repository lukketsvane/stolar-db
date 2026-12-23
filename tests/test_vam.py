"""Inventory identifiers, related objects and V&A type labels."""

import unittest

from katalog.catalogue import normalize
from katalog.vam import designation, enrich, short_medium
from test_catalogue import fact


class Inventory(unittest.TestCase):
    def setUp(self):
        self.row = dict(fact("O42"), museum="VA", title="Chair", source_id="O42")
        self.source = {
            "systemNumber": "O42", "accessionNumber": "A1", "objectType": "Chair", "accessionYear": 1980,
            "partNumbers": ["A1", "A1-2", "A1-2"],
            "partTypes": [[{"text": "Chair"}], [{"text": "Cushion"}]],
            "productionType": {"text": "Prototype"},
            "collectionCode": {"text": "FWK"},
            "briefDescription": "Stacking chair, London.",
            "recordCreationDate": "2000-05-01",
            "otherNumbers": [{"number": "04123", "type": {"text": "Previous number"}}],
            "associatedObjects": [
                {"object": {"id": "O193", "text": "A9"}, "association": "Set"},
                {"object": {"id": "O193", "text": "A9"}, "association": "Set"},
                {"object": {"id": "ARC93", "text": "Archive"}, "association": "Archive record"},
                {"object": {"id": "O42", "text": "A1"}, "association": ""},
            ],
        }

    def test_inventory_and_related_objects(self):
        result = normalize(enrich(self.row, self.source))
        self.assertEqual(result["accession_year"], 1980)
        self.assertEqual(result["record_created"], "2000-05-01")
        self.assertEqual(result["collections"], ["FWK"])
        self.assertEqual(result["production_type"], "Prototype")
        self.assertEqual(result["part_numbers"], ["A1-2"])
        self.assertEqual(result["part_types"], ["Chair", "Cushion"])
        self.assertEqual(result["other_numbers"], [{"number": "04123", "kind": "Previous number"}])
        self.assertEqual(result["type_en"], "stacking chair")
        self.assertEqual(result["object_type"], "Chair")
        self.assertEqual(result["related_objects"], [
            {"source_id": "O193", "accession": "A9", "relation": "Set",
             "url": "https://collections.vam.ac.uk/item/O193/"}
        ])
        self.assertNotIn("Stacking chair", self.row["keywords"])

    def test_specific_opening_term_only(self):
        for text, value in [
            ("Walnut chair from a suite of armchairs.", None),
            ("Cushion. Formerly on a child's chair.", None),
            ("Child’s arm chair, painted", "Child’s arm chair"),
            ("Mobile chair for a young child, patented 1922", "chair for a young child"),
            ("An oak library chair", "library chair"),
        ]:
            self.assertEqual(designation(text), value)
        for short, kind in [("Child’s arm chair", "child's chair"), ("Revolving chair", "swivel chair"),
                            ("Mobile chair for a young child", "child's chair")]:
            enriched = enrich(self.row, dict(self.source, briefDescription=short))
            self.assertEqual(normalize(enriched)["type_en"], kind)
        self.assertEqual(short_medium("words " * 50, ["brass", "oak"]), "brass, oak")
        self.assertEqual(short_medium("walnut inlaid with rosewood", ["walnut"]),
                         "walnut inlaid with rosewood")

    def test_reject_conflicting_sources(self):
        for field, value in [("accessionNumber", "A2"), ("systemNumber", "O212"),
                             ("objectType", "Table"), ("accessionYear", 0.5)]:
            with self.assertRaises(ValueError):
                enrich(self.row, {**self.source, field: value})


if __name__ == "__main__":
    unittest.main()
