"""Verify object-specific Finnish maker links, independently of internet access."""

from copy import deepcopy
import unittest

from katalog import kanto
from katalog.common import FACTS
from katalog.inputs import read_json, select_snapshot


class FinnishMakerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, _ = select_snapshot()
        cls.links = kanto.index()

    def test_source_names_roles_and_identifiers_are_preserved(self):
        self.assertGreaterEqual(len(self.links), 200)
        self.assertTrue(self.links.keys() <= self.rows.keys())
        linked, editorial = set(), set()
        for key in self.links:
            row = self.rows[key]
            original = deepcopy(row["makers"])
            credits, profiles = kanto.for_chair(row)
            self.assertEqual(original, row["makers"])
            for before, after in zip(original, credits, strict=True):
                self.assertEqual(dict(after, authority=before["authority"]), before)
                if before["authority"]:
                    self.assertEqual(before["authority"], after["authority"])
                elif after["authority"]:
                    self.assertTrue(after["authority"].startswith(kanto.PREFIX))
                    editorial.add(after["authority"])
            kanto.validate(dict(row, makers=credits, maker_profiles=profiles))
            linked.update(p["authority"] for p in profiles)
            for p in profiles:
                self.assertRegex(p["url"], r"^https://finto\.fi/finaf/fi/page/[0-9]{9}$")
                self.assertNotIn(p["name"], p["aliases"])
                self.assertEqual(p["aliases"], list(dict.fromkeys(p["aliases"])))
        self.assertIn(kanto.URN + "000113906", linked)
        self.assertIn("https://isni.org/isni/0000000066665487", linked)
        self.assertIn(kanto.PREFIX + "000127257", editorial)

    def test_namesake_requires_review_of_each_object(self):
        row = self.rows["FI-lahdenmuseo.lkm-466"]
        credits, profiles = kanto.for_chair(row)
        position = next(i for i, m in enumerate(credits) if m["name"] == "Borg Olli")
        profile = next(p for p in profiles if p["name"] == "Olli Borg")
        self.assertEqual(profile["dates"], "1921–1979")
        self.assertEqual(credits[position]["authority"], "STOLAR:KANTO:000237953")
        other = dict(row, id="FI-unreviewed")
        self.assertEqual(kanto.for_chair(other), (row["makers"], []))
        with self.assertRaisesRegex(ValueError, "Unreviewed"):
            kanto.for_chair(dict(other, makers=credits))
        for overrides in (dict(role="other"), dict(qualifier="possibly"), dict(authority="000237956")):
            changed = deepcopy(row)
            changed["makers"][position].update(overrides)
            with self.assertRaises(ValueError):
                kanto.for_chair(changed)
        with self.assertRaisesRegex(ValueError, "Incorrect KANTO links"):
            kanto.validate(dict(row, makers=credits, maker_profiles=[]))

    def test_variants_share_a_profile_and_occupation_is_independent_of_role(self):
        names = set()
        for key in self.links:
            credits, profiles = kanto.for_chair(self.rows[key])
            for p in profiles:
                if p["name"] == "Eliel Saarinen":
                    self.assertEqual(p["occupation"], "arkkitehti")
                    self.assertIn("Saarinen, Gottlieb Eliel", p["aliases"])
                    self.assertEqual(p["authority"], "STOLAR:KANTO:000057712")
                    names.update(c["name"] for c in credits if c["authority"] == p["authority"])
        self.assertEqual(names, {"Saarinen, Eliel", "Eliel Saarinen"})

    def test_reject_unmatched_identifiers_and_duplicate_claims(self):
        entries = read_json(FACTS / "kanto.json")
        r = entries["000070912"]
        r["isni"] = "0000000116748812"
        with self.assertRaisesRegex(ValueError, "authority"):
            kanto.build(entries)
        r["isni"] = "0000000066665487"
        r["credits"].append(r["credits"][0])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            kanto.build(entries)
