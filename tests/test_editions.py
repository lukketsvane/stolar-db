"""Historical comparisons are tied to one institution, object and accession."""

import unittest

from katalog import editions, nasjonal
from katalog.common import FACTS, read_rows
from katalog.inputs import select_snapshot


class Editions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, _ = select_snapshot()
        cls.nm = nasjonal.history()
        cls.met = editions.met_index()

    def test_frozen_accessions(self):
        facts = {r["id"]: r for r in read_rows(FACTS / "observations.jsonl.gz")}
        self.assertGreaterEqual(len(self.nm), 342)
        matched = self.rows.keys() & self.nm.keys()
        self.assertGreaterEqual(len(matched), 325)
        for key, old in self.nm.items():
            self.assertEqual(facts[key]["accession"], old["accession"])
            self.assertEqual(facts[key]["museum"], "NM")
        for key in matched:
            row = self.rows[key]
            outputs = editions.compare(row)
            self.assertEqual(outputs["earlier_catalogue"], editions.NM)
            self.assertIsNone(outputs["met_history_dating"])
            self.assertFalse(outputs["met_history_changes"])
            self.assertIn(nasjonal.VERSION, outputs["earlier_catalogue_url"])
            editions.validate(dict(row, **outputs))
            if not row["image_rights"] == nasjonal.views.NM_TERMS:
                nasjonal.validate(row, self.nm[key])

    def test_compares_source_values_and_skips_separate_weight(self):
        old = dict(id="OK-1", accession="OK-1", dating="c. 1950", medium="Tre",
                   measurement_text="H 80 x B 40 x D 50 cm", object_type="Stol")
        row = dict(old, museum="NM", source_dating="1949", dating="1950", medium=" Bøk ",
                   measurement_text=old["measurement_text"] + " | 2 kg")
        comparison = editions.compare(row, {}, {"OK-1": old})
        self.assertEqual(comparison["catalogue_differences"], [
            dict(field="medium", previous_value="Tre", current_value="Bøk"),
            dict(field="dating", previous_value="c. 1950", current_value="1949")])
        with self.assertRaisesRegex(ValueError, "accession"):
            editions.compare(dict(row, accession="OK-2"), {}, {"OK-1": old})
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            editions.compare(row, {"OK-1": old}, {"OK-1": old})

    def test_distinguish_missing_source_and_no_changes(self):
        missing = editions.compare({"id": "unknown"}, {}, {})
        self.assertIsNone(missing["earlier_catalogue"])
        self.assertFalse(missing["catalogue_differences"])
        choices = [self.rows[k] for k in self.met.keys() & self.rows.keys()]
        agreements = [row for row in choices if not editions.compare(row)["catalogue_differences"]]
        self.assertTrue(agreements)
        row = agreements[0]
        comparison = editions.compare(row)
        self.assertEqual(comparison["earlier_catalogue"], editions.MET)
        with self.assertRaisesRegex(ValueError, "Inconsistent historical"):
            editions.validate({**row, **comparison, "earlier_catalogue": None})

    def test_two_met_sources(self):
        chair = self.rows["MET-1618"]
        fields = editions.compare(chair)
        self.assertEqual(fields["met_history_dating"], "1765–75")
        self.assertIn("dating", fields["met_history_changes"])
        self.assertNotIn("credit_line", fields["met_history_changes"])
        changes = {d["field"]: d for d in fields["catalogue_differences"]}
        self.assertEqual(changes["dating"]["current_value"], chair["source_dating"])
        self.assertIn("credit_line", changes)
        with self.assertRaisesRegex(ValueError, "Inconsistent historical"):
            editions.validate({**chair, **fields, "catalogue_differences": []})
