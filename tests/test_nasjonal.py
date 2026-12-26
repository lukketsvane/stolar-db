"""Nasjonalmuseet intake checks for archive identity, axis labels, rights and chronology."""

import copy
from pathlib import Path
import tarfile
import tempfile
import unittest

from katalog import nasjonal as nm, views
from katalog.catalogue import nm_dates, nm_events, normalize
from katalog.common import fingerprint, museum_attribution
from katalog.measurements import AXES


def old(key="OK-12345"):
    dims = [dict(DimensionsCategory="Hovedmål", DimensionsType=a, DimensionNum=n, DimSizeUnit="mm")
            for a, n in (("Høyde", "852"), ("Bredde", "420"), ("Dybde", "530"))]
    dims.append(dict(DimensionsType="Høyde", DimensionNum="40", DimSizeUnit="cm"))
    return dict(NmId=key, MetaData=dict(ObjectNumber=[key], ObjectName=["Stol"],
                                       Labeldate=["1953"], Dimensions=dims))


def photograph(file, name):
    return dict(originalFile=file, photocredit=["Nasjonalmuseet/" + name], is360=False,
                panorama=False, isGigapixel=False, manifestUrl=views.NM_IIIF + file + "/info.json")


def page():
    info = {"@id": views.NM_TERMS + "objekt/OK-12345", "name": "Stol",
            "image": views.NM_IIIF + "12345.tif" + views.NM_SIZE,
            "creator": {"name": "A. Designer", "sameAs": views.NM_TERMS + "produsent/1/a-designer"}}
    return dict(info=info, attrs={
        "Inventarnr.": {"value": "OK-12345"}, "Mål": {"items": ["85,2 × 42 × 53 cm"], "children": {
            "Høyde": ["40 cm"], "Vekt": ["3750 g"]}},
        "Datering": {"value": "1953 (design) / 1961 (produsert)"},
        "Betegnelse": {"links": [{"text": "Stol"}]},
        "Teknikk og materiale": {"value": "Bøk og skinn"}},
        images=[photograph("12345.tif", "F. Fotograf"), photograph("12345 B.tif", "C. Fotograf")])


class Nasjonalmuseet(unittest.TestCase):
    def test_photo_roles_and_measurements(self):
        p = page()
        author = p["info"]["creator"]
        roles = {"url": p["info"]["@id"], "makers": [
            dict(name=author["name"], authority=author["sameAs"], role="Formgiver - antatt")]}
        row = normalize(nm.observation(old(), p, makers=roles))
        nm.validate(row, nm.previous(old()))
        self.assertEqual([row[a + "_cm"] for a in AXES], [85.2, 42, 53])
        self.assertIsNone(row["seat_height_cm"])
        self.assertEqual(row["weight_kg"], 3.75)
        self.assertEqual(row["measurement_source"], nm.CHECKED)
        self.assertEqual(row["year_from"], 1961)
        self.assertEqual(row["date_note"], "production_event_preferred")
        self.assertEqual(row["image_rights"], views.BY)
        self.assertEqual(row["makers"][0]["qualifier"], "antatt")
        credit = museum_attribution(row)
        for term in ("A. Designer", "antatt", "Stol", "F. Fotograf", "The National Museum"):
            self.assertIn(term, credit)
        self.assertNotEqual(fingerprint(row, None), fingerprint(dict(row, makers=[]), None))
        row["seat_rail_height_label"] = row.pop("seat_rail_label")
        nm.validate(row, nm.previous(old()))
        for field, bad in (("seat_rail_height_label", "test"), ("width_cm", 53), ("weight_kg", 2),
                           ("year_from", 1953), ("source_dating", "1953"), ("record_url", "https://invalid.test"),
                           ("image_credit", ""), ("image_rights", views.NM_TERMS), ("object_rights", "©")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                nm.validate(dict(row, **{field: bad}), nm.previous(old()))
        roles["makers"][0]["name"] = "Another maker"
        with self.assertRaisesRegex(ValueError, "contributor"):
            nm.observation(old(), p, makers=roles)

    def test_alternate_credit_matches_exact_asset(self):
        url = views.NM_IIIF + "12345+B.tif" + views.NM_SIZE
        p = page()
        selected = nm.observation(old(), p, image_url=url)
        self.assertEqual(selected["image_credit"], "Nasjonalmuseet/C. Fotograf")
        self.assertEqual(selected["image_url"], url)
        for field, bad in (("manifestUrl", "https://invalid.test"), ("is360", True), ("photocredit", [])):
            wrong = copy.deepcopy(p)
            wrong["images"][1][field] = bad
            with self.assertRaisesRegex(ValueError, "photo"):
                nm.observation(old(), wrong, image_url=url)
        p["images"].append(photograph("12345.tif", "another name"))
        with self.assertRaisesRegex(ValueError, "attribution"):
            nm.observation(old(), p)

    def test_no_relinking(self):
        first, second = old(), page()
        first["MetaData"]["ObjectNumber"] = ["OK-12346"]
        with self.assertRaisesRegex(ValueError, "accession"):
            nm.observation(first, second)
        with self.assertRaises(ValueError):
            nm.observation(old("OK-12346"), second)
        second["info"]["@id"] += "A"
        with self.assertRaisesRegex(ValueError, "page"):
            nm.observation(old(), second)
        with self.assertRaises(ValueError):
            nm.validate(normalize(nm.observation(old(), page())), nm.previous(old("OK-12346")))

    def test_rights_review_excludes_current_or_uncertain_copyright(self):
        for deadline in (None, "2027-01-01T00:00:00Z", "2026-05-02T00:00:00Z", "?"):
            record = old()
            record["MetaData"]["Copyrights"] = [{"CopyrightsStatus": "Aktiv", "DateTo": deadline}]
            with self.assertRaisesRegex(ValueError, "rights"):
                nm.observation(record, page())
        p = page()
        p["attrs"]["Opphavsrett"] = {"html": "©"}
        with self.assertRaisesRegex(ValueError, "rights"):
            nm.observation(old(), p)

    def test_only_labelled_or_corroborated_axes(self):
        known = nm.previous(old())["main"]
        for label in ("D:53 x B:42 x H:85,2cm", "H 85,2 cm, D 53 cm, B 42 cm",
                      "H 85,2 x B 42 D 53 cm"):
            with self.subTest(label=label):
                dims = nm.measurement(label)
                self.assertEqual([dims[x + "_cm"] for x in AXES], [85.2, 42, 53])
                self.assertEqual(dims["measurement_source"], nm.SOURCE)
        for label in ("H 85,2 x 53 x 42 cm", "H 85,2 x B 42 x B 53 cm", "85,2 x 42 x 53 mm",
                      "85,2 x 42 x 53", "H 85,2 x B 42 cm", "H 85,2 x B 42 x L 53 cm",
                      "85,2 x 42 x 53 cm | 55 cm", "85,2 x 42 x 53 cm | 2 kg | 0,3 kg",
                      "H 85,2 x B 0 x D 53 cm", "85,2 x 42 x 53 cm (sete)"):
            with self.subTest(label=label), self.assertRaises(ValueError):
                nm.measurement(label, known)
        for change in ("no_primary", "multiple_primary"):
            first = old()
            dims = first["MetaData"]["Dimensions"]
            if change == "no_primary":
                del dims[0]
            else:
                dims.append(dims[0])
            self.assertIsNone(nm.previous(first)["main"])
            with self.assertRaisesRegex(ValueError, "axis"):
                nm.observation(first, page())

    def test_explicit_production_design_and_range(self):
        for label, years in (("1958-59 (design) / 1960 (produksjon)", (1960, 1960)),
                             ("1936 (design)/ 1988 (nyproduksjon)", (1988, 1988)),
                             ("1944 (design) / 1953 (lisensproduksjon i Norge)", (1953, 1953)),
                             ("1972 (design) / Mellom 1989 og 2006 (produksjon)", (1989, 2006)),
                             ("Mellom 1961 (design) og 1976", (1961, 1976)),
                             ("1889-90", (1889, 1890)), ("Antakelig første halvdel 1200-tallet", (1200, 1249)),
                             ("1978 (design 1933-36)", (1978, 1978))):
            with self.subTest(label=label):
                self.assertEqual(nm_dates(label), years)
        self.assertEqual(nm_events("1978 (design 1933-36)")[0]["year_to"], 1936)
        self.assertEqual(nm_events("2008 (design 1959/60)")[0]["label"], "design 1959/60")
        self.assertEqual(nm_events("ca. 1920"), [])

    def test_archive_must_contain_all_five_verified_parts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "catalogue.tar.gz"
            with tarfile.open(path, "w:gz") as tar:
                tar.addfile(tarfile.TarInfo("../../bogus.json"))
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                list(nm.catalogue(path))
            with tarfile.open(path, "w:gz") as tar:
                tar.addfile(tarfile.TarInfo(f"collection-{nm.VERSION}/metadata-json/nasjonalmuseet-collection-part0.json"))
            with self.assertRaisesRegex(ValueError, "member"):
                list(nm.catalogue(path))
