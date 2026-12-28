import unittest

from katalog.catalogue import nm_dates, normalize, reasons, select
from katalog.common import FACTS, by_id, clean, read_rows, safe_id
from katalog.contact import seat_plan, weight_label
from katalog.measurements import (
    converted, finna_dimensions, met_dimensions, nm_dimensions,
    rm_dimensions, text_dimensions, va_dimensions, va_value,
)
from katalog.sources import base, date_label, nm_accession_year, origin


def fact(key="CH-1", number=None):
    a = base(key, "CH", key, number or "A1", "Folding chair", "Chair",
             "https://example.org/item", "https://example.org/api", "https://example.org/photo/" + key,
             "https://creativecommons.org/publicdomain/zero/1.0/", "Example museum")
    a.update(text_dimensions("H. 81.0 cm, W. 41.3 cm, D. 48 cm", "Museum"))
    origin(a, "ca. 1900", 1895, 1905, "Catalogue", [], [], [], "Beech and leather")
    a["image_sha256"] = "a" * 64
    return a


class Catalogue(unittest.TestCase):
    def test_multilingual_terms(self):
        for medium, groups in [
                ("Ironwood and satinwood", ["wood"]),
                ("Huang hua-li, huanghuali", ["wood"]),
                ("Mahogony", ["wood"]),
                ("Horns, antlers, and velvet", ["textile", "horn and antler"]),
                ("Hornbeam wood", ["wood"]),
                ("Puuvillakangas, teollinen", ["textile"]),
                ("Reikäkoristelua, puuvilla, keinonahka", ["textile", "synthetic leather"]),
                ("Steel, faux leather", ["metal", "synthetic leather"]),
                ("Hestetagl, lønn, rotting", ["wood", "plant fibre", "padding"]),
                ("Kirsebærtre med flettet rotting", ["wood", "plant fibre"]),
                ("Cottonwood, ivory, mother-of-pearl", ["wood", "bone and ivory", "shell"]),
                ("Woven cane, beech", ["wood", "plant fibre"]),
                ("Painted ironwood", ["wood", "surface finish"])]:
            self.assertEqual(normalize(dict(fact(), medium=medium))["material_groups"], groups, medium)

    def test_norwegian_alder_and_finishes(self):
        row = normalize(dict(fact(), museum="NM", medium="Rødmalt or med skåret dekor", materials=["Or"]))
        self.assertEqual(row["material_groups"], ["wood", "surface finish"])
        self.assertEqual(normalize(dict(fact(), medium="Textile or metal"))["material_groups"], ["metal", "textile"])
        self.assertIn("shell", normalize(dict(fact(), medium="puu, helmiäinen"))["material_groups"])

    def test_visible_text_of_italicised_wood_names(self):
        for raw, expected in [("probably <i>huanghual</i>i", "probably huanghuali"),
                              ("<i>Huali</i>wood", "Huali wood")]:
            observation = dict(fact(), museum="VA", medium=raw)
            self.assertEqual(normalize(observation)["medium"], expected)
            self.assertEqual(observation["medium"], raw)

    def test_specific_chair_types(self):
        for title, keywords, expected in [
                ("Stoel van beschilderd satijnhout", [], "chair"),
                ("Child's Windsor chair", [], "child's chair"),
                ("Windsor armchair", [], "Windsor chair"),
                ("Tuoli", ["tuolit", "nojatuolit"], "armchair"),
                ("Tuoli", ["tuolit", "jakkarat", "0511106 tuolit ja jakkarat"], "chair"),
                ("Sewing chair", [], "sewing chair"),
                ("Tuoli", ["pinnatuolit"], "spindle-back chair"),
                ("Lepotuoli", [], "lounge chair"),
                ("Revolving chair", [], "swivel chair"),
                ("Armstoel", [], "armchair"),
                ("Spisestuestol", [], "dining chair"),
                ("Skrivebordstol", [], "desk chair"),
                ("Barstol", [], "stool"),
                ("Taburett", [], "stool"),
                ("Taburetti", [], "stool"),
                ("Baarituoli", [], "stool"),
                ("Tuoli · wieniläistuoli", [], "Viennese chair"),
                ("Tuoli", ["neuvottelutuoli"], "conference chair"),
                ("Tuoli", ["lapsen tuoli"], "child's chair"),
                ("Tuoli", ["kirjoituspöydäntuoli"], "desk chair"),
                ("Tuoli", ["morsiustuolit"], "bridal chair"),
                ("Tuoli", ["säleselkäinen tuoli"], "slat-back chair"),
                ("Perniön kirkon ns. piispantuoli", [], "bishop's chair"),
                ("Tuoli", ["elokuvateatterin tuoli"], "cinema chair"),
                ("Chair", ["Children & Childhood", "Office furniture"], "chair"),
                ("Chair (sgabello type)", [], "sgabello")]:
            row = normalize(dict(fact(), title=title, keywords=keywords))
            self.assertEqual(row["type_en"], expected, title)

    def test_seating_terms_are_supported_and_unique(self):
        row = normalize(dict(fact(), object_type="Armchair", title="Folding armchair",
                             keywords=["armchairs", "FOLDING CHAIR"]))
        self.assertEqual(row["type_terms"], [
            dict(label_en="folding chair", label_nn="Klappstol", source_field="title",
                 matched_text="Folding armchair"),
            dict(label_en="armchair", label_nn="Armstol", source_field="object_type", matched_text="Armchair"),
        ])
        self.assertEqual(row["type"], "Klappstol")
        stool = normalize(dict(fact(), title="Folding stool (pliant)"))
        self.assertEqual([t["label_en"] for t in stool["type_terms"]], ["stool", "folding stool"])
        self.assertEqual(normalize(dict(fact(), title="Chair", keywords=["tuolit", "jakkarat"]))["type_terms"], [])
        self.assertEqual(normalize(dict(fact(), title="Chair", keywords=["backstool"]))["type_en"], "backstool")

    def test_explicit_acquisitions_only(self):
        for label in ["Kjøpt 1892", "Gave1892", "Testamentarisk gave, innkommet 1892",
                      "Kjøpt på auksjon 1892", "1892-1892, Gave", "Overført 1892"]:
            self.assertEqual(nm_accession_year(label), 1892, label)
        for label in [None, "Tidligere innkommet, antagelig 1900", "1892-1898, Gave",
                      "Innkommet før 2009", "Ervervet mellom 1976 og 2011", "Ukjent"]:
            self.assertIsNone(nm_accession_year(label), label)

    def test_unknowns_stay_explicit(self):
        row = normalize(fact())
        self.assertEqual(row["maker_status"], "unrecorded")
        self.assertEqual(row["location_status"], "unrecorded")
        self.assertEqual(row["type_en"], "folding chair")
        self.assertEqual(row["material_groups"], ["wood", "leather"])
        self.assertEqual(row["makers"], [])
        self.assertEqual(row["date_kind"], "approximate")
        self.assertIsNone(row["weight_kg"])
        self.assertIsNone(row["seat_height_cm"])
        self.assertEqual(list(reasons(row)), [])

    def test_duplicate_inventory_and_image(self):
        first, second = fact(), fact("CH-2", "a1")
        third = fact("CH-3", "A2")
        fourth = fact("CH-4", "A3")
        fourth.update(image_url=first["image_url"], image_sha256="b" * 64)
        rows, excluded = select([first, second, third, fourth], {})
        self.assertEqual(list(rows), ["CH-1"])
        self.assertEqual(excluded["CH-2"], ["shared_accession:CH-1"])
        self.assertEqual(excluded["CH-3"], ["shared_image_sha256:CH-1"])
        self.assertEqual(excluded["CH-4"], ["shared_image_url:CH-1"])
        rows, _ = select([first, second], {"CH-1": "bad_photo"})
        self.assertEqual(list(rows), ["CH-2"])

    def test_contract_rejects_missing_measurement_and_image(self):
        row = normalize(fact())
        row.update(width_cm=None, depth_cm=0, image_sha256=None, object_type="chair leg")
        self.assertTrue({"missing_width_cm", "missing_depth_cm", "missing_source_image", "outside_scope"}
                        <= set(reasons(row)))
        row.update(object_type="Adjustable chair")
        self.assertNotIn("outside_scope", reasons(row))

    def test_identity_and_display(self):
        self.assertEqual(clean("  Ba\u030a\t &amp;   son "), "Bå & son")
        for value in ("../test", "/item", "test\n", "left/right", "", "A..B", "x" * 102):
            with self.assertRaises(ValueError):
                safe_id(value)
        with self.assertRaises(ValueError):
            by_id([fact(), fact()])
        with self.assertRaises(ValueError):
            select([fact(), fact()], {})

    def test_dating(self):
        self.assertEqual(nm_dates("Første halvdel av 1800-tallet"), (1800, 1849))
        self.assertEqual(nm_dates("1980- eller 1990-tallet"), (1980, 1999))
        self.assertEqual(nm_dates("før 1907"), (None, 1906))
        self.assertEqual(date_label("ca. 1790–03"), (1790, 1803))
        self.assertEqual(date_label("1890s"), (1890, 1899))
        self.assertEqual(date_label("before 1865"), (None, 1864))
        self.assertEqual(date_label("after 1910"), (1911, None))
        self.assertEqual(date_label("late 17th–early 18th century"), (1601, 1800))
        self.assertEqual(date_label("1930"), (1930, 1930))
        self.assertEqual(date_label("undated"), (None, None))

    def test_archive_accessions(self):
        rows = by_id(read_rows(FACTS / "met-history.jsonl"))
        self.assertEqual(len(rows), 949)
        self.assertEqual(len({x["accession"] for x in rows.values()}), len(rows))
        self.assertEqual(rows["MET-208"]["accession"], "1975.310")
        self.assertEqual(rows["MET-230982"]["accession"], "02.15")
        for key, row in rows.items():
            self.assertTrue(row["museum_url"].endswith("/" + key[4:]))
            self.assertTrue(row["snapshot_path"].split("/")[-1].startswith(key[4:] + " "))
            if row["image_url"]:
                self.assertTrue(row["is_public_domain"])
                self.assertTrue(row["image_url"].startswith("https://images.metmuseum.org/"))


class Dimensions(unittest.TestCase):
    def test_units(self):
        self.assertEqual(converted("15,8", "in"), 40.132)
        self.assertEqual(converted("925", "mm"), 92.5)
        self.assertEqual(converted("1500", "g", weight=True), 1.5)
        for number, unit in [("1", "kg"), (0, "cm"), ("5-6", "mm"), ("nan", "m"), (None, "cm")]:
            self.assertIsNone(converted(number, unit))

    def test_seat_rail_is_not_the_seat(self):
        obj = {"dimensions": [
            {"dimension": "Height", "value": "43", "unit": "cm", "part": "top of seat rail"},
            {"dimension": "Height", "value": "99", "unit": "cm", "part": "overall"},
            {"dimension": "Width", "value": "51", "unit": "cm"},
            {"dimension": "Depth", "value": "53", "unit": "cm"},
        ]}
        row = va_dimensions(obj)
        self.assertEqual(row["height_cm"], 99)
        self.assertEqual(row["seat_rail_height_cm"], 43)
        self.assertIsNone(row["seat_height_cm"])
        obj["dimensions"].append({"dimension": "Height", "value": "46", "unit": "cm", "part": "of seat"})
        self.assertEqual(va_dimensions(obj)["seat_height_cm"], 46)
        obj["dimensions"].append({"dimension": "Height", "value": "65", "unit": "cm", "part": "floor to arm"})
        self.assertEqual(va_dimensions(obj)["height_cm"], 99)

    def test_va_height_with_a_different_number_in_note(self):
        rec = {"systemNumber": "O118736", "dimensions": [
            {"dimension": "Height", "unit": "cm", "value": "104", "note": "Seat height: 39cm"}]}
        self.assertEqual(va_dimensions(rec)["height_cm"], 104)
        self.assertEqual(va_dimensions(rec)["seat_height_cm"], 39)

    def test_va_fractional_imperial_readings(self):
        for raw, unit, cm in [
            ("19½", "in", 49.53), ("1 ft 11 1/2", "in", 59.69),
            ("3 ft 1 1/2 in", "", 95.25), ("17 1/4", "in", 43.815),
            ("3' 2 1/4\"", "in", 97.155), ("1′ 9½″", "", 54.61),
            ("65cm", "cm", 65), ("45.5cm", "", 45.5),
        ]:
            with self.subTest(raw=raw):
                converted_value, label = va_value(raw, unit)
                self.assertEqual(converted_value, cm)
                self.assertIn(raw, label)
        for raw, unit in [
            ("23 cm", "in"), ("19½", ""), ("18 1/2", "cm"),
            ("2 ft 12", "in"), ("1 ft 12½", "in"), ("1 to 2", "in"),
            ("4 2/0", "in"), ("-½", "in"), ("4 5/2", "in"), ("1 ft 2", ""),
        ]:
            with self.subTest(raw=raw):
                self.assertIsNone(va_value(raw, unit)[0])

    def test_va_complete_metric_series_preserves_both_readings(self):
        obj = {"dimensions": [
            {"dimension": "Width", "unit": "in", "value": "13"},
            {"dimension": "Depth", "unit": "in", "value": "12"},
            {"dimension": "Height", "unit": "cm", "value": "52"},
            {"dimension": "Width", "unit": "cm", "value": "34.3"},
            {"dimension": "Depth", "unit": "cm", "value": "35"},
        ]}
        row = va_dimensions(obj)
        self.assertEqual((row["width_cm"], row["depth_cm"]), (34.3, 35))
        self.assertIn("complete metric set", row["measurement_source"])
        self.assertIn("Width 13 in", row["measurement_text"])
        self.assertIn("Width 34.3 cm", row["measurement_text"])

    def test_va_explicit_metric_height_in_dimensions_note(self):
        back = {"dimension": "Height", "unit": "cm", "value": "104"}
        for note, label, cm in [
            ("54.2cm seat height", "54.2cm seat height", 54.2),
            ("Seat 54cm high. Back panel 18-23mm thick", "Seat 54cm high", 54),
            ("Taken from object. Upholstered seat height 41.5cm", "Upholstered seat height 41.5cm", 41.5),
            ("seat height 43.7cm at highest point", "seat height 43.7cm at highest point", 43.7),
            ("Height of seat 42cm", "Height of seat 42cm", 42),
        ]:
            row = va_dimensions({"dimensions": [back], "dimensionsNote": note})
            self.assertEqual((row["seat_height_cm"], row["seat_height_label"]), (cm, label))
            self.assertIn("V&A dimensionsNote · " + label, row["measurement_text"])
        for note in ("Seat height 55.5", "Seat height 49cm. Seat height 42cm", "Back seat height 44cm",
                     "seat height 52cm without cushion", "Seat height 44cm. https://example.org",
                     "Seat height 49cm to 53cm", "Seat height: 32mm", "Seat height 105cm"):
            self.assertIsNone(va_dimensions({"dimensions": [back], "dimensionsNote": note})["seat_height_cm"])
        top = "Seat height 49.5cm to the top of the rail"
        row = va_dimensions({"dimensions": [back], "dimensionsNote": top + " Dimensions from catalogue: 130 cm"})
        self.assertEqual((row["seat_rail_height_cm"], row["seat_rail_label"]), (49.5, top))
        self.assertIsNone(row["seat_height_cm"])
        seat = dict(back, value="46", part="seat", note="Height of top of seat rail from the floor: 39.5cm")
        row = va_dimensions({"dimensions": [back, seat]})
        self.assertEqual((row["seat_height_cm"], row["seat_rail_height_cm"]), (46, 39.5))
        self.assertEqual(row["seat_rail_label"], seat["note"])

    def test_va_prefer_complete_direct_set_and_preserve_original_measurements(self):
        axes = ["Height", "Width", "Depth"]
        inventory = [dict(dimension=a, value=n, unit="cm") for a, n in zip(axes, ["90.3", "50.85", "50.6"])]
        direct = [dict(d, value=v, note="Taken from object", date={"earliest": "2017-04-05"})
                  for d, v in zip(inventory, ("92", "58", "54.5"))]
        direct[1]["note"] = "Taken from oibject"
        for changes in (direct, direct[:1], direct + [dict(direct[0], value="94")]):
            for values in (inventory + changes, list(reversed(inventory + changes))):
                row = va_dimensions({"dimensions": values})
                result = row["height_cm"], row["width_cm"], row["depth_cm"]
                self.assertEqual(result, (92, 58, 54.5) if changes == direct else (90.3, 50.85, 50.6))
                self.assertEqual("2017-04-05" in row["measurement_source"], changes == direct)
                self.assertIn("Width 50.85 cm", row["measurement_text"])
        extra = [dict(inventory[1], value="57", part="cushion", note="Measured by Max Donnelly"),
                 dict(inventory[0], value="48"), dict(inventory[0], value="60", part="height of seat back")]
        row = va_dimensions({"dimensions": extra + inventory})
        self.assertEqual((row["height_cm"], row["width_cm"], row["seat_height_cm"]), (90.3, 50.85, None))

    def test_va_independent_seat_and_rail_notes(self):
        depth = {"dimension": "Depth", "unit": "cm", "value": "41", "note": "Height of seat 45.5cm"}
        rail = {"dimension": "Height", "unit": "cm", "value": "46", "note": "43cm to top of seat rail"}
        back = {"dimension": "Height", "unit": "cm", "value": "95.5"}
        row = va_dimensions({"systemNumber": "O131701", "dimensions": [back, depth]})
        self.assertEqual((row["depth_cm"], row["seat_height_cm"]), (41, 45.5))
        row = va_dimensions({"systemNumber": "O119009", "dimensions": [rail]})
        self.assertEqual((row["height_cm"], row["seat_rail_height_cm"]), (46, 43))
        self.assertIsNone(row["seat_height_cm"])
        part = {"dimension": "Depth", "unit": "cm", "value": "42", "part": "of seat"}
        self.assertIsNone(va_dimensions({"dimensions": [part]})["depth_cm"])

    def test_nm_main_statement(self):
        attr = {"Mål": {"items": ["H 108 x B 73 x D 127 cm"], "children": {"Høyde": ["40 cm"]}}}
        dims = nm_dimensions(attr, None)
        self.assertEqual((dims["height_cm"], dims["width_cm"], dims["depth_cm"]), (108, 73, 127))
        self.assertIsNone(dims["seat_height_cm"])
        self.assertIsNone(nm_dimensions(attr, "108")["seat_height_cm"])

    def test_unlabelled_smaller_number_is_not_seat_height(self):
        values = finna_dimensions(["korkeus: 42 cm", "korkeus: 91 cm", "leveys: 41,5 cm", "syvyys: 50 cm"])
        self.assertEqual(values["height_cm"], 91)
        self.assertIsNone(values["seat_height_cm"])
        self.assertEqual(finna_dimensions(["korkeus: 91 cm", "korkeus, istuin: 39 cm"])["seat_height_cm"], 39)
        data = {"dimension": [{"classified_as": ["height"], "unit": {"id": "aat/300379098"}, "value": n}
                              for n in (97, 45)]}
        self.assertEqual(rm_dimensions(data, str)["height_cm"], 97)
        self.assertIsNone(rm_dimensions(data, str)["seat_height_cm"])

    def test_finna_separate_axes(self):
        d = finna_dimensions(["leveys 51,0 cm, korkeus 89.0 cm, syvyys 45.0 cm (Koko esine)"])
        self.assertEqual((d["height_cm"], d["width_cm"], d["depth_cm"]), (89, 51, 45))
        d = finna_dimensions(["takakorkeus 81,00 cm", "etukorkeus 44,00 cm", "leveys 51 cm",
                              "pituus 72 cm", "paino 5,5 kg"])
        self.assertEqual((d["height_cm"], d["depth_cm"], d["weight_kg"]), (81, 72, 5.5))
        self.assertIn("takakorkeus", d["measurement_source"])
        self.assertIn("pituus", d["measurement_source"])
        self.assertIsNone(d["seat_height_cm"])
        d = finna_dimensions(["korkeus 90 cm", "syvyys,suurin 52 cm", "etukorkeus (istuin) 35,00 cm"])
        self.assertEqual((d["depth_cm"], d["seat_height_cm"]), (52, 35))
        d = finna_dimensions(["korkeus, selkänoja: 45 cm", "leveys (istuinosa) 43 cm", "pituus 68 cm"])
        self.assertIsNone(d["height_cm"])
        self.assertIsNone(d["width_cm"])
        self.assertIsNone(d["depth_cm"])
        self.assertIsNone(finna_dimensions(["95.5 x 48 x 45 cm"])["height_cm"])
        d = finna_dimensions(["Leveys: 60cm Korkeus: 82,5cm Syvyys: 55cm."])
        self.assertEqual((d["height_cm"], d["width_cm"], d["depth_cm"]), (82.5, 60, 55))
        d = finna_dimensions(["takakorkeus 81 cm", "etuleveys 45 cm", "takaleveys 40 cm",
                              "syvyys (kokonais) 54 cm"])
        self.assertEqual((d["height_cm"], d["width_cm"], d["depth_cm"]), (81, 45, 54))
        self.assertIn("larger of front and rear", d["measurement_source"])
        self.assertIsNone(finna_dimensions(["etuleveys 45 cm"])["width_cm"])
        d = finna_dimensions(["Pituus 36,00 cm", "Leveys 31,00 cm", "Korkeus 45,00 cm", "Syvyys 27 cm."])
        self.assertEqual(d["depth_cm"], 27)
        d = finna_dimensions(["korkeus (istuimen) 46 cm", "korkeus (kokonais) 83 cm"])
        self.assertEqual(d["seat_height_cm"], 46)
        self.assertIsNone(finna_dimensions(["syvyys (istuin) 50 cm."])["depth_cm"])
        d = finna_dimensions(["korkeus 90 cm", "korkeus, istuin: 42 cm", "istuinkorkeus 43 cm"])
        self.assertIsNone(d["seat_height_cm"])

    def test_finna_seat_part_labels_and_decimal_commas(self):
        for label, value in (("korkeus, istuinosa: 47 cm", 47), ("korkeus (istuinkorkeus) 41,50 cm", 41.5),
                             ("etukorkeus (istuimen keskeltä) 39,50 cm", 39.5)):
            row = finna_dimensions(["korkeus: 87 cm, " + label + ", leveys: 57 cm"])
            self.assertEqual((row["height_cm"], row["width_cm"]), (87, 57))
            self.assertEqual((row["seat_height_cm"], row["seat_height_label"]), (value, label))
        row = finna_dimensions(["korkeus: 92 cm", "korkeus, istuinosa: 47 cm", "istuinkorkeus: 49 cm"])
        self.assertIsNone(row["seat_height_cm"])

    def test_finna_vantaa_keeps_part_before_axis_and_separate_seat_terms(self):
        parts = ["selkänoja, korkeus 98 cm", "istuinkorkeus, korkeus 46,5 cm",
                 "istuin edestä, leveys 47 cm", "selkänoja, leveys 41 cm", "istuin, syvyys 44,5 cm"]
        result = finna_dimensions(parts)
        self.assertTrue(all(result[k + "_cm"] is None for k in ("height", "width", "depth", "seat_height")))
        valid = finna_dimensions(parts + ["korkeus 100 cm", "leveys 53 cm", "syvyys 51 cm"])
        self.assertEqual((valid["height_cm"], valid["width_cm"], valid["depth_cm"]), (100, 53, 51))
        self.assertEqual((valid["seat_height_cm"], valid["seat_height_label"]), (46.5, parts[1]))
        d = finna_dimensions(["korkeus 85,5 cm, leveys 37,5 cm, istumakorkeus, 43,5 cm"])
        self.assertEqual((d["height_cm"], d["seat_height_cm"]), (85.5, 43.5))
        self.assertIsNone(finna_dimensions(["korkeus 92 cm", "istumakorkeus, 43 cm",
                                            "istuinkorkeus, korkeus 45 cm"])["seat_height_cm"])

    def test_weight_source_and_qualifiers(self):
        for text, kg in [
            ("wt. approximated: 44 × 18 × 18 in., 10 lb. (112.7 × 47.6 × 46.4 cm, 4.5 kg)", 4.5),
            ("(91.1 x 57.8 x 55.9 cm) Weight: 20 lbs (9.1 kg)", 9.1),
        ]:
            row = text_dimensions(text, "Museum")
            self.assertEqual((row["weight_kg"], weight_label(row)), (kg, text))
        for extra in (" Weight: 53", " Cushion weight: 2 kg", " Weight 12 kg, 9 kg", " Weight: 12 g"):
            self.assertIsNone(text_dimensions("91 x 45 x 53 cm" + extra, "Museum")["weight_kg"])
        row = va_dimensions({"dimensions": [
            dict(dimension="Weight", unit="kg", value="0.3", part="legs"),
            dict(dimension="Weight", unit="kg", value="7", part="High Chair Only")]})
        self.assertEqual(weight_label(row), "Weight 7 kg High Chair Only")
        self.assertEqual(weight_label(dict(weight_kg=1.5, measurement_text="H 116 | 1500 g")), "1500 g")
        with self.assertRaises(ValueError):
            weight_label(dict(weight_kg=1.5, measurement_text="Weight 21.5 kg"))

    def test_met_seat_and_metric_triple(self):
        text = "Overall (92.9 × 44.8 × 47.6 cm) Other: H. of seat: 18 in. (45.7 cm)"
        d = met_dimensions({"dimensions": text})
        self.assertEqual(d["seat_height_cm"], 45.7)
        self.assertIn(d["seat_height_label"], text)
        self.assertEqual(d["width_cm"], 44.8)
        self.assertIsNone(met_dimensions({"dimensions": text.replace("H. of seat", "Other")})["seat_height_cm"])

    def test_part_positions_and_conflicts(self):
        r = dict(museum="VA", depth_cm=49.2, width_cm=50.0,
                 measurement_text="Width 46 cm at front of seat | Width 40 cm at back of seat | "
                                  "Depth 39 cm of seat | Width 55 cm front seat rail")
        p = seat_plan(r)
        self.assertEqual((p["seat_front_width_cm"], p["seat_back_width_cm"]), (46, 40))
        self.assertEqual(p["seat_depth_cm"], 39)
        self.assertIsNone(p["seat_width_cm"])
        r["measurement_text"] += " | Depth 47 cm of seat | Width 82 cm of seat"
        p = seat_plan(r)
        self.assertIsNone(p["seat_depth_cm"])
        self.assertIsNone(p["seat_width_cm"])
        r.update(museum="FI", measurement_text="leveys, istuin takaa: 38 cm | syvyys, istuin: 38 cm")
        self.assertEqual(seat_plan(r)["seat_back_width_cm"], 38)
        self.assertEqual(seat_plan(r)["seat_depth_cm"], 38)
        r.update(measurement_text="leveys, suurin, istuin, edessä: 47.5 cm | syvyys (istuinosa) 41,5 cm")
        self.assertEqual(seat_plan(r)["seat_front_width_cm"], 47.5)
        self.assertEqual(seat_plan(r)["seat_depth_cm"], 41.5)


if __name__ == "__main__":
    unittest.main()
