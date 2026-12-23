"""SQLite constraints, ordered child tables, search and links between objects."""

import sqlite3
import unittest

from katalog import database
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

    def test_linked_objects_and_search(self):
        database.verify(self.db, self.rows)
        self.assertEqual(self.db.execute("SELECT * FROM linked_chairs").fetchall(), [("CH-1", "CH-2", "Set")])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM associations").fetchone(), (2,))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM search WHERE search MATCH 'cushion'").fetchone(), (2,))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM search WHERE search MATCH 'Øyvind'").fetchone(), (2,))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM search WHERE search MATCH 'designer'").fetchone(), (2,))
        self.assertEqual(self.db.execute("SELECT id FROM search WHERE search MATCH 'Set'").fetchall(), [("CH-1",)])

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
