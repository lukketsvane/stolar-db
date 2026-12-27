"""Use periods, historical exhibitions and source qualifications."""

from collections import Counter
from unittest import TestCase
from xml.etree import ElementTree as ET

from katalog import history
from katalog.common import FACTS, read_rows


class ObjectHistory(TestCase):
    def test_use_dates_keep_qualifiers_out_of_search_bounds(self):
        for text, kind, low, high in (
                ("1958", "year", 1958, 1958), ("24.2.1965", "day", 1965, 1965),
                ("1912 - 1997", "range", 1912, 1997), ("1938-", "from", 1938, None),
                ("1955-2013 (aikaisintaan)", "text", None, None), ("1890-luku", "text", None, None),
                ("1930-luvulta 1960(?)-luvulle", "text", None, None), ("2007 - 12/2025", "text", None, None),
                ("1960/1970-luvu(i)lla", "text", None, None), ("1970-luvulta vuoteen 2015", "text", None, None),
                ("1999 ennen", "text", None, None), ("-1951 ; 1951-1999", "text", None, None)):
            label = "käyttöaika " + text
            record = history.event(history.USE, None, label)
            self.assertEqual(record["date_label"], label)
            self.assertEqual((record["date_kind"], record["year_from"], record["year_to"]), (kind, low, high))
            if kind == "day":
                self.assertEqual(record["start_date"], "1965-02-24")
        for bad in ("käyttöaika 1970 - 1938", "31.2.1970", "käyttöaika street address 1903", "1995–?",
                    "2007 - 13/2025", "2020 - 01/2024 street address", "1970-luvulta vuoteen X"):
            with self.assertRaises(ValueError):
                history.event(history.USE, None, bad)

    def test_exhibition_name_is_not_a_dating_field(self):
        root = ET.fromstring("""
        <lido><event><eventType><term>valmistus</term></eventType>
        <eventDate><displayDate>1928</displayDate></eventDate></event>
        <event><eventType><term>käyttö</term></eventType>
        <eventName><appellationValue>Private name</appellationValue></eventName>
        <eventDate><displayDate>käyttöaika 1958</displayDate></eventDate></event>
        <event><eventType><term>näyttely</term></eventType>
        <eventName><appellationValue>Design 1920–1930</appellationValue></eventName></event>
        <event><eventType><term>näyttely</term></eventType>
        <eventName><appellationValue>Turku</appellationValue></eventName>
        <eventDate><displayDate>10.5.2019 30.10.2019</displayDate></eventDate></event>
        </lido>""")
        use, untimed, dated = history.finnish(root)
        self.assertIsNone(use["title"])
        self.assertEqual(use["year_from"], 1958)
        self.assertEqual((untimed["title"], untimed["year_from"]), ("Design 1920–1930", None))
        self.assertEqual((dated["start_date"], dated["end_date"]), ("2019-05-10", "2019-10-30"))
        with self.assertRaisesRegex(ValueError, "before"):
            history.event(history.SHOW, "Turku", "3.4.2018 2.4.2018")

    def test_cma_exhibition_opening_and_source_checks(self):
        current = dict(id=5231, title="Chairs", opening_date="2019-10-20T04:00:00")
        records = history.cleveland({"exhibitions": {"current": [current] * 2, "legacy": [dict(title="Book")]}})
        self.assertEqual(len(records), 1)
        item = records[0]
        self.assertEqual((item["source_id"], item["start_date"], item["year_to"]), ("5231", "2019-10-20", None))
        row = dict(id="a", museum="CMA", history_events=records)
        history.validate(row)
        for change in (dict(history_events=records * 2), dict(museum="FI"),
                       dict(history_events=[dict(item, year_to=2019)])):
            with self.assertRaises(ValueError):
                history.validate({**row, **change})

    def test_snapshot(self):
        counts = Counter()
        exhibitions = {}
        for row in read_rows(FACTS / "observations.jsonl.gz"):
            if not row.get("history_events"):
                continue
            history.validate(row)
            for item in row["history_events"]:
                counts[item["source"]] += 1
                if item["source_id"]:
                    self.assertEqual(exhibitions.setdefault(item["source_id"], item), item)
        for source in history.SOURCES:
            self.assertGreater(counts[source], 0)
        self.assertGreater(len(exhibitions), 1)
