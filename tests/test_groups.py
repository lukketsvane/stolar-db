"""Keep object identity, catalogue evidence and inventory series distinct."""

import unittest

from katalog import groups
from katalog.common import FACTS
from katalog.inputs import read_json, select_snapshot


def item(key, code="VA", accession=None, title="Chair", links=(), institution="Museum"):
    return dict(id=key, source_id=key, museum=code, institution=institution, accession=accession or key,
                title=title, related_objects=[dict(source_id=k, relation=label) for k, label in links])


class CatalogueGroups(unittest.TestCase):
    def test_links_are_typed_and_scoped(self):
        a = item("A", links=[("B", "Pair"), ("B", "Set"), ("D", "Set"), ("E", "Set"), ("X", "Set")])
        b = item("B", links=[("C", "Set"), ("A", "Pair"), ("C", "Original")])
        c = item("C", links=[("C", "Pair")])
        rows = [a, b, c, item("D", "OTHER"), item("E", institution="Elsewhere")]
        result = groups.memberships(rows, [])
        self.assertEqual(result, groups.memberships(reversed(rows), []))
        self.assertEqual(result["A"], result["B"])
        self.assertEqual(result["C"], [dict(group_id="set-A", kind="set", basis="museum_link",
                                             reference="Set", members=3)])
        self.assertEqual(result["A"][0]["members"], 2)
        self.assertFalse(result["D"] or result["E"])
        self.assertEqual(groups.memberships([a, c], []), {"A": [], "C": []})

    def test_pair_cannot_have_three_members(self):
        with self.assertRaisesRegex(ValueError, "Ambiguous catalogue group"):
            groups.memberships([item("A", links=[("B", "Pair"), ("C", "Pair")]), item("B"), item("C")], [])

    def test_reviewed_accessions_and_titles(self):
        review = [{"kind": "set", "members": {"A": "88.1", "B": "88.2", "C": "88.3"}}]
        a = item("A", "MET", "88.1", "Chair (one of a set)")
        b = item("B", "MET", "88.2", "Side chair (one of four)")
        result = groups.memberships([a, b], review)
        self.assertEqual(result["B"][0]["reference"], b["title"])
        self.assertEqual(result["B"][0]["members"], 2)
        self.assertEqual(groups.memberships([b], review), {"B": []})
        for change in [dict(accession="88.0"), dict(title="Chair"), dict(institution="Other")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                groups.memberships([a, dict(b, **change)], review)

    def test_inventory_never_implies_a_set(self):
        for code, stem, a, b in [("NM", "OK-111", "A", "B"), ("FI", "TKM2:1", ":1", ":99"),
                                 ("RM", "BK-23", "-A", "-F"), ("MNF", "GME 1", "/001", "/002")]:
            with self.subTest(code=code):
                members = [item("A", code, stem + a), item("B", code, stem + b)]
                result = groups.memberships(members + [item("C", code, stem + a, institution="Other")], [])
                self.assertEqual(result["A"], result["B"])
                self.assertEqual(result["A"], [dict(group_id="inventory-A", kind="inventory",
                                                     reference=stem, members=2, basis="accession")])
                self.assertEqual(result["C"], [])
                self.assertFalse(groups.in_suite(dict(catalogue_groups=result["A"])))
        self.assertFalse(groups.memberships([item("A", "RM", "BK-1959-12"),
                                            item("B", "RM", "BK-1959-13")], [])["A"])

    def test_kerava_series_retains_nested_numbers(self):
        def kerava(key, number):
            return dict(item(key, "FI", number), source_id="kerava_mui.mui-" + key)

        rows = [kerava("A", "KM245_201708_002_001"), kerava("B", "KM245_201708_002_003"),
                kerava("C", "KM245_201708_003_001"), kerava("D", "KM245_201708_002_01"),
                item("E", "FI", "KM245_201708_002_005"), kerava("F", "KM245_201708_002"),
                kerava("G", "KM245_201708_004")]
        result = groups.memberships(rows, [])
        self.assertEqual(result["A"], result["B"])
        self.assertEqual(result["A"][0]["reference"], "KM245_201708_002")
        self.assertEqual(result["A"][0]["members"], 2)
        self.assertEqual(result["A"][0]["kind"], "inventory")
        self.assertEqual(result["F"], result["G"])
        self.assertEqual(result["F"][0]["reference"], "KM245_201708")
        self.assertFalse(result["C"] or result["D"] or result["E"])

    def test_common_parent_keeps_external_record(self):
        members = [item(k, "RM", links=[("007", "Part of"), ("X", "related object")]) for k in "AB"]
        result = groups.memberships(members, [])
        self.assertEqual(result["A"], [dict(group_id="parent-A", kind="parent", reference="007",
                                             members=2, basis="shared_parent")])
        self.assertFalse(groups.in_suite(dict(catalogue_groups=result["A"])))

    def test_reviewed_snapshot_members_exist(self):
        candidates, _ = select_snapshot()
        review = read_json(FACTS / "seating_groups.json")
        self.assertFalse({k for group in review for k in group["members"]} - candidates.keys())
        result = groups.memberships(candidates.values(), review)
        self.assertEqual(result["MET-453233"][0]["members"], 4)
        self.assertEqual(result["O100671"][0]["reference"], "Pair")
        self.assertEqual(result["O100678"][0]["group_id"], "pair-O100671")
        self.assertEqual(result["RM-20056326"][0]["reference"], "200363660")
        self.assertEqual(result["CMA-150682"][0]["kind"], "pair")
