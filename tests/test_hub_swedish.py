"""Source, unit, title and exclusion checks for the Swedish museum records."""

import csv
import unittest
from collections import Counter

from katalog.common import read_rows
from katalog.hub import catalogue, swedish


def readings(entries):
    return [dict(ObmTypMasseS=label, ObmMasseHF=number, ObmMasseS=number.replace(".", ",") + " " + unit,
                 ObmMasseMS=unit, ObmMasseBemVorS="", ObmMasseBemNachS="") for label, number, unit in entries]


class SwedishTests(unittest.TestCase):
    def test_units_are_paired_with_named_axes_not_positions(self):
        row = {"Föremålsnummer": "B", "Storlek dimension": "Djup|Bredd|Höjd",
               "Storlek värde": "57|63.5|140", "Storlek enhet": "cm|cm|cm"}
        old = readings([("Höjd", "140", "cm"), ("Bredd", "63.5", "cm"), ("Djup", "57", "cm")])
        cell = "<ul><li>Djup 57 cm</li><li>Bredd 63.5 cm</li><li>Höjd 140 cm</li></ul>"
        actual = swedish.measurements(row, old, cell)
        self.assertEqual([actual[k] for k in catalogue.AXES], [140, 63.5, 57])
        for key, changed in (("Storlek värde", "63.5|57|140"), ("Storlek dimension", "Bredd|Bredd|Höjd"),
                             ("Storlek enhet", "mm|cm|cm"), ("Storlek värde", "57||140"),
                             ("Storlek enhet", "cm|cm")):
            with self.subTest(label=key, value=changed), self.assertRaises(ValueError):
                swedish.measurements(row | {key: changed}, old, cell)
        with self.assertRaisesRegex(ValueError, "page"):
            swedish.measurements(row, old, cell.replace("57 cm", "75 cm"))
        with self.assertRaisesRegex(ValueError, "historic axis"):
            swedish.measurements(row, old + old[:1], cell)
        old[0]["ObmMasseBemVorS"] = "Sits"
        with self.assertRaisesRegex(ValueError, "overall"):
            swedish.measurements(row, old, cell)

    def test_dates_keep_lone_years_and_uncertainty(self):
        old = dict(ObjDatierungS="1650 cirka", ObjJahrVonL="1650", ObjJahrBisL="")
        years = swedish.dates(old, "<div>1650<p>1650 cirka</p></div>")
        self.assertEqual((years["dating"], years["year_from"], years["year_to"]), ("1650 cirka", 1650, None))
        self.assertIsNone(swedish.dates(dict(old, ObjDatierungS="1650"), "1650")["year_to"])
        with self.assertRaisesRegex(ValueError, "Mismatched"):
            swedish.dates(old, "1630 1630 cirka")
        with self.assertRaisesRegex(ValueError, "Missing"):
            swedish.dates(dict(old, ObjJahrVonL=""), "1650 cirka")

    def test_no_ambiguous_creator_associations(self):
        url = swedish.WEBSITE + "/person/37F08914-9DD2-4423-BC18-EFFC766D064C"
        row = {"Tillverkare": "Ståhl, Efraim", "Tillverkare URI": url}
        cell = f'<a href="{url}">Ståhl, Efraim</a> (Tillverkare)'
        maker, = swedish.credits(row, cell)
        self.assertEqual((maker["name"], maker["role"], maker["authority"]),
                         ("Ståhl, Efraim", "Tillverkare", url))
        for change in [cell.replace("person", "object"), cell.replace("Tillverkare", "Efter"),
                       cell.replace("Ståhl", "Stahl")]:
            with self.assertRaises(ValueError):
                swedish.credits(row, change)
        with self.assertRaises(ValueError):
            swedish.credits(row | {"Tillverkare URI": url + "|" + url}, cell)

    def test_require_public_page_identity_and_rights(self):
        row = {"SHM URI": swedish.WEBSITE + "/object/6F55A92A-7E82-4AC7-A8C1-21A3D4558EED", "Titel": "Stol"}
        data = {"Museum": "Skoklosters slott", "Föremålsnummer": "1888_SKO",
                "Föremålsbenämning": "Stol", "Kategori": "Sittmöbler", "Antal": "1", "Material": "Björk"}
        page = "<h1>Stol</h1><p>All textinformation (metadata) på denna sida är fri att använda enligt licensen CC0.</p>"
        for field, value in {**data, "URI": row["SHM URI"]}.items():
            page += f"<tr><th>{field}</th><td>{value}</td></tr>"
        self.assertEqual(swedish.fields(page, row | data)["Antal"], "1")
        for name, change in (("CC0", "CC BY"), ("1888_SKO", "1889_SKO"), ("Björk", "Bok"),
                             ("<h1>Stol", "<h1>Stolar"), ("6F55A92A", "7F55A92A")):
            with self.subTest(field=name), self.assertRaises(ValueError):
                swedish.fields(page.replace(name, change), row | data)

    def test_public_decisions_match_all_included_ids(self):
        records = {r["id"]: r for r in read_rows(swedish.SNAPSHOT)}
        with swedish.REVIEW.open(encoding="utf-8-sig", newline="") as file:
            reviews = list(csv.DictReader(file))
        self.assertEqual(Counter(r["status"] for r in reviews),
                         dict(included=124, group_without_member_measurements=101, no_date=12, outside_size_range=1,
                              incomplete_measurement=1, quantity_title_conflict=1, revised_date_bounds=2))
        self.assertEqual(len({r["source_id"] for r in reviews}), 242)
        self.assertEqual(len({r["lsh_id"] for r in reviews}), 242)
        self.assertEqual(len({r["accession"] for r in reviews}), 242)
        self.assertEqual({r["id"] for r in reviews if r["id"]}, set(records))
        self.assertEqual(Counter(r["institution"] for r in records.values()),
                         {"Hallwylska museet": 5, "Skoklosters slott": 119})
        for r in reviews:
            if r["status"] != "included":
                self.assertFalse(r["id"])
                continue
            item = records[r["id"]]
            self.assertEqual(r["recorded_quantity"], "1" if r["institution"] == "Skoklosters slott" else "")
            self.assertTrue(all(item[k] == r[k] for k in ("museum_url", "institution", "source_id", "accession")))
            self.assertIn(item["dating"], r["dating"])
            self.assertEqual(item["year_from"], int(r["earlier_year_from"]))
            self.assertEqual(item["year_to"], int(r["earlier_year_to"]) if r["earlier_year_to"] else None)
        self.assertEqual(sum(len(r["makers"]) for r in records.values()), 12)
        by_number = {r["accession"]: r for r in records.values()}
        self.assertEqual([by_number["1888_SKO"][k] for k in catalogue.AXES], [123, 45.5, 50])
        self.assertEqual([by_number["VI:K.III:B.a.01._HWY"][k] for k in catalogue.AXES], [140, 63.5, 57])
        self.assertEqual(by_number["VI:K.III:C.a.04._HWY"]["type_en"], "sgabello")
        self.assertNotIn("1389_SKO", by_number)
        self.assertNotIn("11760_SKO", by_number)
        with self.assertRaises(ValueError):
            swedish.review_csv([dict(id=" =value")])

    def test_title_scope_requires_set_wording(self):
        for title in ("Chair, from a six-piece dining room suite", "Stoel (serie van 4 stoelen)",
                      "Fauteuil appartenant au mobilier de Jacob", "Ruokasalin kalustoon kuuluva tuoli",
                      "Tuoli · ruokailuhuoneen kalusto nro 44", "Armstoel Kops-ameublement"):
            self.assertEqual(catalogue.title_scope(title), "member")
        for title in ("TUOLI · Osuusliike Koitto, neuvotteluhuoneen tuolit", "Suite of furniture"):
            self.assertEqual(catalogue.title_scope(title), "group")
        for title in ("Chair (model MR 90)", "Chaise au blason de pair de France", "Three-legged armchair",
                      "Chaise du salon de réception", "Nojatuoli · Pulkka-sarja", "Meubilair"):
            self.assertEqual(catalogue.title_scope(title), "unmarked")
        with self.assertRaisesRegex(ValueError, "seat title"):
            swedish.category("Stol", "Tio stolar av bonad ek.")
