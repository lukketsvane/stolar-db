"""Unit and snapshot checks for the new public collection sources."""

import json
import unittest
from copy import deepcopy
from io import BytesIO

from katalog.common import by_id, read_rows
from katalog.hub import catalogue, joconde, met, models, moma, mplus, science


class HeightTests(unittest.TestCase):
    def test_met_seat_label_alone_does_not_establish_an_axis(self):
        text = "67.3 × 74.9 × 81.3 cm. Other (seat): 14 1/2 in. (36.8 cm)"
        record = dict(elementName="Other", elementDescription="seat", elementMeasurements={"Height": 36.830074})
        self.assertEqual(met.seat(text, 67.3), (None, None))
        height, evidence = met.named_seat(text, 67.3, [record])
        self.assertEqual(height, 36.8)
        self.assertIn("Height 36.830074 cm", evidence)
        for measurements in ([], [record, record], [dict(record, elementDescription="cushion")],
                             [dict(record, elementMeasurements={"Width": 36.830074})],
                             [dict(record, elementMeasurements={"Height": 36.83, "Depth": 19.2})],
                             [dict(record, elementMeasurements={"Height": 35.4})]):
            self.assertEqual(met.named_seat(text, 67.3, measurements), (None, None))
        for caption in (text.replace("36.8", "38.6"), text.replace("1/2", "1/4"), text + "–40 cm",
                        "Seat H. adjustable " + text, text + " " + text):
            self.assertEqual(met.named_seat(caption, 67.3, [record]), (None, None))

    def test_high_moma_stool_requires_a_matching_seat_label_and_both_units(self):
        sample = by_id(read_rows(moma.SNAPSHOT))["MOMA-1981"]
        row = catalogue.flatten(sample, catalogue.MOMA)
        self.assertEqual((row["accession"], row["seat_height_cm"], row["height_cm"]), ("72.2000", 96.2, 97.8))
        catalogue.validate([row])
        for wrong in (dict(seat_height_cm=96.1), dict(seat_height_label='37 7/8"'), dict(height_cm=96.2),
                      dict(measurement_text=row["measurement_text"].replace("37 7/8", "35 7/8"))):
            with self.assertRaisesRegex(ValueError, "seat"):
                catalogue.validate([row | wrong])

    def test_met_height_uses_the_named_axis_in_the_archive(self):
        row = by_id(read_rows(met.SNAPSHOT))["MET-484197"]
        self.assertEqual(row["seat_height_cm"], 36.8)
        self.assertIn("Other (seat)", row["measurement_text"])
        self.assertIn("Height", row["seat_height_label"])


class JocondeTests(unittest.TestCase):
    def test_child_seating_and_uncertain_authorship(self):
        row = dict(Denomination="chaise", Titre="Chaise haute", MANQUANT="", Domaine="mobilier",
                   Nom_officiel_musee="musée", Ville="Dijon", Materiaux_techniques="bois",
                   Millesime_de_creation="", Periode_de_creation="18e siècle", Reference="01234",
                   Code_Museofile="M1123", Numero_inventaire="121", Auteur="Exemple (1885-1966)",
                   Mesures="H. 95 cm ; l. 37 cm ; P. 37 cm")
        self.assertEqual(joconde.designation(row), ("Chaise haute", "child's chair"))
        self.assertEqual(joconde.designation(dict(row, Titre="Fauteuil de bureau canné"))[1], "desk chair")
        self.assertIsNone(joconde.designation(dict(row, Titre="Chaise percée")))
        with self.assertRaisesRegex(ValueError, "author and object dates"):
            joconde.observation(row, "")

    def test_material_lists_keep_distinct_wood_terms(self):
        self.assertEqual(joconde.material_label("bois;bois fruitier;laine, laine, coton"),
                         "bois; bois fruitier; laine, coton")
        self.assertTrue(joconde.FACETS["plant fibre"].search("bois, tourné; roseau; métal"))

    def test_axes_require_explicit_units_and_preserve_case(self):
        for text in ("Hauteur en cm 97 ; Largeur en cm 45.5 ; Profondeur en cm 52",
                     "H. 97 cm, l. 45,5 cm, P. 52 cm, Vol. 0,2295",
                     "Hauteur 97 cm ; Largeur 45.5 cm ; Profondeur 52 cm ; Poids (type dimension) 9.5 kg"):
            self.assertEqual(joconde.dimensions(text), dict(height_cm=97, width_cm=45.5, depth_cm=52))
        for text in ("H. 97 cm ; L. 45.5 cm ; P. 52 cm", "H. 97 ; l. 45 ; P. 52",
                     "H. 97 cm ; l. 45 cm ; P. 5 cm", "H. 97 cm ; l. 45 cm ; P. 52 cm ; H. 42 cm",
                     "Hauteur en cm 97 ; Longueur en cm 45.5 ; Profondeur en cm 52"):
            self.assertIsNone(joconde.dimensions(text))

    def test_dates_and_qualifiers_are_separate_from_age_estimates(self):
        self.assertEqual(joconde.dates("1785 vers", "4e quart 18e siècle")[:3], ("Vers 1785", 1785, 1785))
        self.assertEqual(joconde.dates("1800 de,1899 à", "19e siècle")[:3], ("De 1800 à 1899", 1800, 1899))
        self.assertEqual(joconde.dates("1852 entre,1870 et", "")[:3], ("Entre 1852 et 1870", 1852, 1870))
        self.assertEqual(joconde.dates("", "3e quart du 18e siècle")[1:3], (1751, 1775))
        self.assertEqual(joconde.dates("", "1ère moitié 19e siècle")[1:3], (1801, 1850))
        for number, period in (("", "18e siècle;19e siècle"), ("1821", "17e siècle"), ("1995-1978", ""),
                               ("", "3e quart du 18e siècle av. J.-C."), ("0", "17e siècle"), ("", "21e siècle")):
            self.assertIsNone(joconde.dates(number, period))

    def test_roles_and_uncertainty_stay_with_the_author(self):
        result = joconde.credits("anonyme (-);attribué à Inventé Test (ébéniste);Dupont Test (1800-1899) (d'après)")
        self.assertEqual([(r["name"], r["role"], r["qualifier"]) for r in result],
                         [("Inventé Test", "ébéniste", "attribué à"), ("Dupont Test", None, "d'après")])
        jacob = "JACOB François Honoré Georges;JACOB-DESMALTER (dit) (menuisier)"
        first, second = joconde.credits(jacob + ";" + jacob.replace("menuisier", "ébeniste"))
        self.assertEqual(first["name"], second["name"])
        self.assertEqual([first["role"], second["role"]], ["menuisier", "ébéniste"])

    def test_the_same_reference_must_have_the_same_measurements_in_both_sources(self):
        row = dict.fromkeys(joconde.FIELDS.values(), "")
        row.update(Reference="00127", Mesures="H. 97 cm ; l. 45 cm ; P. 52 cm", Millesime_de_creation="1852 entre,1870 et")
        data = {field: row[key] for field, key in joconde.FIELDS.items()}
        data.update(BASE=joconde.SERVICE, COPY="© Exemple", MILL=["1852 entre", "1870 et"])
        encoded = "2a:" + json.dumps({"notice": data}, ensure_ascii=False, separators=(",", ":"))
        content = "<script>self.__next_f.push(" + json.dumps([1, encoded]) + ")</script>"
        self.assertEqual(joconde.check_page(row, content), "© Exemple")
        with self.assertRaisesRegex(ValueError, "disagree.*DIMS"):
            joconde.check_page(dict(row, Mesures="H. 97 cm ; l. 55 cm ; P. 52 cm"), content)
        with self.assertRaisesRegex(ValueError, "corresponding"):
            joconde.check_page(dict(row, Reference="127"), content)


class ScienceTests(unittest.TestCase):
    @staticmethod
    def overall():
        text = "overall: 1085 mm x 660 mm x 580 mm, 43kg"
        entries = [dict(type="catalogue dimensions", value=text, primary=True)]
        for axis, mm, inch in (("depth", "580", "22 13/16"), ("height", "1085", "42 11/16"),
                               ("width", "660", "26")):
            entries.extend([dict(dimension=axis, value=mm, units="mm"), dict(dimension=axis, value=inch, units="in")])
        return dict(count="1", display=text, dimensions=entries)

    def test_archive_stream_handles_nested_records_without_flattening_them(self):
        source = [{"group": [{"id": "X"}, {"id": "Y"}]}, {"group": "Z"}]
        data = json.dumps(source, indent=2).encode()
        self.assertEqual([json.loads(b) for b in science.records(BytesIO(data))], source)
        with self.assertRaisesRegex(ValueError, "Truncated"):
            list(science.records(BytesIO(data[:-1])))

    def test_named_values_public_label_and_paired_units_agree(self):
        data = self.overall()
        result = science.dimensions(data)
        self.assertEqual([result[k] for k in catalogue.AXES], [108.5, 66, 58])
        self.assertIn("42 11/16 in", result["measurement_text"])
        self.assertEqual(catalogue.check_status(dict(museum="SMG", id="SMG-X", **result)), "axes_and_units_agree")
        data["dimensions"][4]["value"] = "42 9/16"
        with self.assertRaisesRegex(ValueError, "millimetre"):
            science.dimensions(data)

    def test_decline_conflicting_archive_labels_and_extra_dimensions(self):
        data = self.overall()
        data["dimensions"][0]["value"] = data["display"].replace("660 mm", "66 mm")
        with self.assertRaisesRegex(ValueError, "overall"):
            science.dimensions(data)
        extra = self.overall()
        extra["dimensions"].append(dict(units="mm", value="790"))
        with self.assertRaisesRegex(ValueError, "disagree"):
            science.dimensions(extra)
        with self.assertRaisesRegex(ValueError, "Repeated"):
            science.dimensions(dict(extra, dimensions=extra["dimensions"] + extra["dimensions"][1:2]))

    def test_circa_uses_event_dates_not_wider_index_bounds(self):
        fields = [{"source": "catalogue", "value": "circa 1880-1920", "from": "1875", "to": "1925"},
                  {"value": "circa 1880-1920", "from": "1880", "to": "1920"}]
        dates = science.dates(fields)
        self.assertEqual((dates["year_from"], dates["year_to"]), (1880, 1920))
        with self.assertRaisesRegex(ValueError, "dating"):
            science.dates(fields[:1])

    def test_require_named_authority_and_role_on_public_page(self):
        name = "Example & Co"
        author = {"@entity": "reference", "@admin": {"uid": "cp12"}, "summary": {"title": name},
                  "@link": {"role": [{"value": "maker"}]}}
        url = science.WEBSITE + "/people/cp12"
        html = f'<dt>maker:</dt><dd><a href="{url}">Example &amp; Co</a></dd>'
        row, = science.credits([author, {"@entity": "literal"}], html)
        self.assertEqual((row["name"], row["authority"], row["role"]), (name, url, "maker"))
        with self.assertRaisesRegex(ValueError, "creator"):
            science.credits([author], html.replace("cp12", "cp22"))


class PhotographTermsTests(unittest.TestCase):
    def test_historic_photos_require_dated_objects_a_credit_and_cc_by(self):
        row = dict(id="A", museum="FI", year_to=1913, object_rights=None, image_sha256="123",
                   image_credit="Museum", archived_image_url=None, image_rights="https://creativecommons.org/licenses/by/4.0/")
        primary = {"A": dict(id="A", image_sha256="123")}
        self.assertEqual(models.reference(row, 0, primary, {})[0], row)
        for changes in (dict(image_credit="  "), dict(year_to=None), dict(year_to=1984), dict(object_rights="copyright"),
                        dict(image_rights="https://creativecommons.org/licenses/by-nc-nd/4.0/")):
            with self.assertRaisesRegex(ValueError, "photo provenance"):
                models.reference(row | changes, 0, primary, {})


class MPlusTests(unittest.TestCase):
    def test_one_triple_is_required_in_both_archive_files(self):
        row = dict(dimension="overall: 90 × 83 × 72 cm", dimensionWidth="83", dimensionHeight="90",
                   dimensionDepth="72", dimensionUnit="cm", dimensionElement="overall")
        work = {"dimensionDetails": dict(unit="cm", element="overall", height=90, width=83, depth=72)}
        self.assertEqual(mplus.dimensions(row, work), dict(height_cm=90, width_cm=83, depth_cm=72))
        other = deepcopy(work)
        other["dimensionDetails"]["width"] = 72
        with self.assertRaisesRegex(ValueError, "disagree"):
            mplus.dimensions(row, other)
        for bad in (dict(dimensionElement="each"), dict(dimension="overall (case): 90 × 83 × 72 cm"),
                    dict(dimension="overall: 90 × 83 × 72 × 42 cm"), dict(dimensionDepth="")):
            with self.assertRaisesRegex(ValueError, "overall"):
                mplus.dimensions(row | bad, work)

    def test_museum_links_require_the_accession_and_the_expected_host(self):
        link = mplus.DOMAIN + "harmonylight-chair-201371/"
        self.assertEqual(mplus.public_url(link, "2013.71"), link)
        for url in (link.replace("201371", "201372"), link + "?redirect=1", link.replace("www.", "other.")):
            with self.assertRaisesRegex(ValueError, "link"):
                mplus.public_url(url, "2013.71")
        self.assertEqual(mplus.resource("objects", "423"), "objects_JSON/0/00423.json")
        with self.assertRaises(ValueError):
            mplus.resource("objects", "../4")

    def test_title_translation_role_and_imitation_leather(self):
        rows = by_id(read_rows(mplus.SNAPSHOT))
        self.assertEqual(len(rows), 59)
        item = rows["MPLUS-423"]
        self.assertIn("融合", item["title"])
        self.assertEqual(item["makers"][0]["role"], "Designer")
        self.assertEqual(rows["MPLUS-9398"]["makers"], [])
        tags = catalogue.materials(rows["MPLUS-627"])
        self.assertIn("synthetic leather", tags)
        self.assertNotIn("leather", tags)
        for key in ("4000", "4027", "6537", "6684"):
            self.assertNotIn("MPLUS-" + key, rows)
