"""Sjekk den publiserte fila og reglane for nye eksportar."""

import json
import unittest

if __package__:
    from .setehogd import API, HER, REINSA, indeks, les_csv, sjekk
else:
    from setehogd import API, HER, REINSA, indeks, les_csv, sjekk


class Setehogd(unittest.TestCase):
    def test_api(self):
        data = json.loads(API.read_text(encoding="utf-8"))
        stolar = data["chairs"]
        katalog = les_csv(HER / "STOLAR.csv", "Objekt-ID")
        reinsa = les_csv(REINSA, "id")
        self.assertEqual(sjekk(stolar, katalog, reinsa), [])
        self.assertEqual(len(stolar), data["total"])
        self.assertEqual(sum("seat_height_cm" in r for r in stolar), 234)

        api = indeks(stolar, "id")
        for nr, hogd in [("NMK.2005.0646", 120), ("NMK.2005.0638", 108), ("OK-09251", 92)]:
            self.assertNotIn("seat_height_cm", api[nr])
            self.assertEqual(api[nr]["height_cm"], hogd)
        # Lik totalhøgd og setehøgd i råkatalogen er ikkje åleine grunn til avvising.
        for nr, sete in [("O1486810", 43.8), ("O192614", 36)]:
            self.assertEqual(api[nr]["seat_height_cm"], sete)

    def test_berre_avviste_raamaal(self):
        katalog = {"a": {"Setehøgde (cm)": "3.5"}, "b": {"Setehøgde (cm)": ""}}
        reinsa = {"b": {"sete_ok": "1", "sete": "43"}, "a": {"sete_ok": "0"}}
        a, b = {"id": "a", "seat_height_cm": 3.5}, {"id": "b"}
        self.assertEqual(sjekk([b, a], katalog, reinsa), [a])
        del a["seat_height_cm"]
        self.assertEqual(sjekk([b, a], katalog, reinsa), [])
        b["seat_height_cm"] = 43
        with self.assertRaises(ValueError):
            sjekk([a, b], katalog, reinsa)

    def test_stopp_ved_avvik(self):
        katalog = {"a": {"Setehøgde (cm)": "46"}}
        reinsa = {"a": {"sete_ok": "1", "sete": "46"}}
        a = {"id": "a", "seat_height_cm": 46}
        for stolar in ([], [a, a], [{"id": "a"}], [{"id": "a", "seat_height_cm": 45}]):
            with self.subTest(stolar=stolar), self.assertRaises(ValueError):
                sjekk(stolar, katalog, reinsa)


if __name__ == "__main__":
    unittest.main()
