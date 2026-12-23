"""Editorial links are specific to the source, recorded role, qualifier and object."""

import unittest

from katalog import concordance, distribute


class MakerMatches(unittest.TestCase):
    def setUp(self):
        self.credit = dict(name="Belter", role="Attributed to", authority=None, qualifier=None)
        self.row = dict(id="CH-1", museum="CH", makers=[self.credit])
        self.ch = dict(self.credit, museum="CH", objects=["CH-1"])
        self.va = dict(self.credit, museum="VA", objects=["O1"], name="Belter, John", authority="A1")

    def make(self, *entries):
        return concordance.build({"belter": dict(display_name="Belter", basis="name_context",
                                                   credits=list(entries))})

    def test_single_scoped_match(self):
        lookup = self.make(self.ch, self.va)
        self.assertEqual(concordance.for_chair(self.row, lookup),
                         [dict(credit_position=0, group_id="belter", display_name="Belter", basis="name_context")])
        self.assertFalse(concordance.for_chair(dict(self.row, id="CH-2"), lookup))
        self.assertIsNone(self.credit["authority"])
        self.assertEqual(distribute.qualified(self.credit), "Attributed to Belter")

    def test_substitution_or_omission_is_an_error(self):
        lookup = self.make(self.ch, self.va)
        for key, new in [("authority", "A1"), ("qualifier", "possibly"), ("role", "Maker"), ("name", "P. Belter")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                concordance.for_chair(dict(self.row, makers=[dict(self.credit, **{key: new})]), lookup)
        for change in (dict(museum="VA"), dict(makers=[]), dict(makers=[self.credit, self.credit])):
            with self.assertRaises(ValueError):
                concordance.for_chair(dict(self.row, **change), lookup)

    def test_refuse_duplicate_or_single_source(self):
        with self.assertRaises(ValueError):
            self.make(self.ch)
        with self.assertRaises(ValueError):
            self.make(self.ch, self.va, self.va)
