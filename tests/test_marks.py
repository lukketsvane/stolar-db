"""Source-scoped inscriptions, label descriptions and inventory evidence."""

import unittest
from xml.etree import ElementTree as ET

from katalog import marks
from katalog.inputs import select_snapshot


def sample():
    return dict(id="O23", museum="VA", source_id="O23", accession="A.123", record_modified="2025-02-02")


class Marks(unittest.TestCase):
    def test_distinct_locations_and_source_positions(self):
        raw = {"marksAndInscriptions": [
            {"note": "A note alone is not a transcription"},
            {"content": "'A  12'", "position": "Seat", "note": "Under the cushion"},
            {"content": "'A 12'", "position": "Under the frame", "method": "Stamping"},
            {"content": "'A 12'", "position": "Under the frame", "method": "Stamping"},
        ]}
        row = sample()
        source = marks.evidence(row, marks.victoria(raw))
        a, b = marks.for_chair(row, {row["id"]: source})
        self.assertEqual((a["source_position"], a["location"], a["note"]), (1, "Seat", "Under the cushion"))
        self.assertEqual((b["source_position"], b["text"], b["method"]), (2, "'A 12'", "Stamping"))
        self.assertIsNone(b["note"])

    def test_no_unmatched_or_repeated_evidence(self):
        r = sample()
        a = marks.entry("marksAndInscriptions", 0, "1907")
        evidence = marks.evidence(r, [a])
        self.assertEqual(marks.for_chair(r, {}), [])
        for change in (dict(accession="002"), dict(record_modified=None), dict(source_id="O9989"), dict(museum="FI")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                marks.for_chair(dict(r, **change), {r["id"]: evidence})
        for entries in ([], [dict(a, source_position=-1)], [dict(a, source_field="notes.Markings")],
                        [a, a], [a, dict(a, source_position=1)], [a, dict(a, text="different")],
                        [dict(a, location=" untrimmed ")], [dict(a, kind="<b>seal</b>")]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                marks.for_chair(r, {r["id"]: dict(evidence, marks=entries)})

    def test_lido_preserves_the_mark_and_its_own_terms(self):
        root = ET.fromstring("""
            <inscriptionsWrap>
                <inscriptions>
                    <inscriptionDescription type="merkinnän sijainti">
                        <descriptiveNoteValue>istuimen pohja</descriptiveNoteValue>
                    </inscriptionDescription>
                    <inscriptionDescription type="Merkintä">
                        <descriptiveNoteValue>TK 03</descriptiveNoteValue>
                    </inscriptionDescription>
                    <inscriptionDescription type="Merkinnän tyyppi">
                        <descriptiveNoteValue>leima</descriptiveNoteValue>
                    </inscriptionDescription>
                </inscriptions>
                <inscriptions>
                    <inscriptionDescription type="Tulkinta">
                        <descriptiveNoteValue>A possible reading</descriptiveNoteValue>
                    </inscriptionDescription>
                </inscriptions>
                <inscriptions>
                    <inscriptionDescription type="sisältö">
                        <descriptiveNoteValue>ASKO</descriptiveNoteValue>
                    </inscriptionDescription>
                </inscriptions>
            </inscriptionsWrap>""")
        a, b = marks.finnish(root)
        self.assertEqual((a["text"], a["location"], a["kind"]), ("TK 03", "istuimen pohja", "leima"))
        self.assertEqual((b["text"], b["location"], b["source_position"]), ("ASKO", None, 2))

    def test_brief_facts_and_source_lines(self):
        for s in (" ", "?", "<em>Signed</em>", "https://example.org", "x" * 113):
            self.assertIsNone(marks.entry("marksAndInscriptions", 0, s))
        self.assertEqual(marks.entry("marksAndInscriptions", 0, "C.L.G.", note="a" * 200)["note"], None)
        raw = dict(legacy_inventory_number="- CP couronné\r\r- S 110/007")
        self.assertEqual([(m["text"], m["source_position"]) for m in marks.mobilier(raw) if m],
                         [("CP couronné", 0), ("S 110/007", 2)])
        item, = marks.cooper({"notes": [{"label": "Description", "content": "Description"},
                                        {"label": "Inscribed", "content": "VI on seat rail"}]})
        self.assertEqual((item["text"], item["source_position"]), ("VI on seat rail", 1))
        item, = marks.cooper({"notes": [
            {"label": "Inscribed", "content": "Photo of one chair in set shows pencil inscription"},
            {"label": "Markings", "content": "Label: text forthcoming"},
            {"label": "Markings", "content": "#4649"}]})
        self.assertEqual((item["text"], item["source_position"]), ("#4649", 2))
        self.assertIsNone(marks.entry("marksAndInscriptions", 1, "123", method="carved", location="seat",
                                      note="seat; carved")["note"])
        item, = [x for x in marks.minneapolis({"inscription": "Stamp", "markings": "No. 5"}) if x]
        self.assertEqual((item["kind"], item["source_field"]), ("Stamp", "markings"))
        item, = marks.cleveland({"inscriptions": [{"inscription": "VIII."}]})
        self.assertEqual(item["text"], "VIII.")

    def test_snapshot_matches_source_and_version(self):
        rows, _ = select_snapshot()
        lookup = marks.index()
        self.assertTrue(set(lookup).issubset(rows))
        self.assertEqual({rows[key]["museum"] for key in lookup}, set(marks.FIELDS))
        for key in lookup:
            marks.for_chair(rows[key])
        self.assertTrue(any("AALTO DESIGN" in item["text"] for item in marks.for_chair(rows["O125408"])))
        self.assertEqual(marks.for_chair(rows["MIA-19545"])[0]["text"], "signed: [W. Sawyer]")
