"""Evidence for acquisition filters is independent of the date of manufacture."""

import unittest

from katalog import acquisition, rijks


class Acquisition(unittest.TestCase):
    def test_complete_dates_only(self):
        for date in ["1882", "1882-03", "1882-03-01"]:
            self.assertEqual(acquisition.dutch_year("aankoop " + date), 1882)
        for text in [None, "1890", "aankoop 1910-14", "aankoop 1910-02-29",
                     "legaat 1910–1914", "schenking ca. 1880", "onbekend 1882"]:
            self.assertIsNone(acquisition.dutch_year(text))

    def test_leading_credits(self):
        examples = [
            ("NM", "Gave 2017", "gift"),
            ("NM", "Kjøpt i 1982", "purchase"),
            ("NM", "Testamentarisk gave", "bequest"),
            ("NM", "Tidligere innkommet", None),
            ("MET", "Purchase, Smith Gift, 1990", "purchase"),
            ("MET", "Smith Fund, 1990", None),
            ("MIA", "Gift of funds from Friends of the Museum", None),
            ("CMA", "Gift of A. Smith by exchange", None),
            ("RM", "On loan from the Koninklijk Oudheidkundig Genootschap", "loan"),
            ("VA", "Accepted by HM Government in lieu of inheritance tax", "acceptance_in_lieu"),
            ("NMAAHC", "Collection of the Smithsonian National Museum of African American "
             "History and Culture, Gift of Portsmouth Black Heritage Trail, Inc.", "gift"),
            ("FI", "Gift of an example", None),
        ]
        for museum, line, expected in examples:
            with self.subTest(credit=line):
                self.assertEqual(acquisition.method(dict(museum=museum, credit_line=line)), expected)

    def test_conflicts_and_missing_evidence(self):
        row = dict(museum="RM", credit_line="Purchased with the support of a foundation",
                   acquisition_statement="schenking 1970", accession_year=1970)
        self.assertIsNone(acquisition.fields(row)["acquisition_method"])
        for change in [dict(museum="VA"), dict(accession_year=1971), dict(acquisition_statement=None),
                       dict(acquisition_statement=" schenking 1970 "), dict(acquisition_statement="other 1970")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                acquisition.fields(dict(row, **change))

    def test_collection_page_requires_three_matching_identifiers(self):
        url = "https://www.rijksmuseum.nl/nl/collectie/object/Armstoel--" + "a" * 32
        row = dict(museum="RM", source_id="1234", record_url=rijks.BASE + "1234", accession="BK-42",
                   museum_url=url.replace("Armstoel", "BK-42"), materials=["wood (plant material)"],
                   medium="wood (plant material)", year_from=1720, year_to=1740, credit_line=None)

        def field(name, text):
            return (f'<li class="object-data-properties-item"><p class="body name">{name}</p>'
                    f'<div class="value text"><p><!--[-->{text}<!--]--></p></div></li>')

        page = (f'<link rel="canonical" href="{url}">' + field("Objectnummer", "BK-42")
                + field("", f'<a><span>{row["record_url"]}</span></a>') + field("Verwerving", "ruil 1947")
                + field("Copyright", "Publiek domein") + field("Fysieke kenmerken", "hout &amp; rotan"))
        result = rijks.from_page(row, page)
        self.assertEqual(result["medium"], "hout & rotan")
        self.assertEqual(result["materials"], row["materials"])
        self.assertEqual(result["object_rights"], "Publiek domein")
        self.assertEqual(acquisition.fields(result), dict(acquisition_method="exchange",
                                                          acquisition_statement="ruil 1947"))
        self.assertEqual((result["year_from"], result["year_to"], result["accession_year"]), (1720, 1740, 1947))
        self.assertNotIn("accession_year", row)
        self.assertEqual(rijks.from_page(dict(row, medium="custom"), page)["medium"], "custom")
        for other in [page.replace("aaaa", "bbbb"), page.replace("BK-42", "BK-43"),
                      page.replace("1234", "1235"), page + field("Verwerving", "ruil 1947"),
                      page.replace("ruil 1947", "ruil circa 1947")]:
            with self.assertRaises(ValueError):
                rijks.from_page(row, other)
