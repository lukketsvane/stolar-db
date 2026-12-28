"""Authority evidence, affiliation and ambiguous attributions."""

from unittest import TestCase

from katalog import makers
from katalog.inputs import select_snapshot


class Authorities(TestCase):
    def test_source_local_ids_and_multiple_roles(self):
        a = makers.profile("VA", "A1", "Company", "https://example.org/company")
        b = makers.profile("CMA", "A1", "Someone else", "https://example.org/artist")
        lookup = makers.index([a, b])
        row = dict(museum="VA", makers=[
            dict(authority="A1", role="designer", qualifier="attributed to"),
            dict(authority="A1", role="maker"), dict(authority=None, name="Someone else"),
        ])
        self.assertEqual([m["name"] for m in makers.for_chair(row, lookup)], ["Company"])
        self.assertEqual(row["makers"][0]["qualifier"], "attributed to")
        self.assertEqual(makers.for_chair(dict(row, museum="NM"), lookup), [])
        with self.assertRaises(ValueError):
            makers.index([a, a])

    def test_victoria_authority_years_and_aliases(self):
        obj = dict(systemNumber="AUTH101", displayName="Example", naturalName="Example",
                   altNames=["Variant", "Variant", "Example"], nationality=["Danish"],
                   birthDate={"text": "06/07/1902"}, deathDate={"text": "12 March 1980"})
        result = makers.victoria(obj, "person")
        self.assertEqual(result["dates"], "1902–1980")
        self.assertEqual(result["aliases"], ["Variant"])
        self.assertEqual(result["url"], "https://api.vam.ac.uk/v2/person/AUTH101")
        self.assertEqual(makers.period("ca. 1812", "1890-02-12"), "ca. 1812–1890")
        self.assertEqual(makers.period("13.08. 1913", None), "1913–")
        self.assertEqual(makers.period("active 1920s", ""), "active 1920s")
        self.assertIsNone(makers.period(None, "INS"))
        self.assertIsNone(makers.identifier(["https://www.wikidata.org/wiki/Q1",
                                             "https://www.wikidata.org/wiki/Q2"], makers.WIKIDATA))
        with self.assertRaises(ValueError):
            makers.victoria(dict(obj, systemNumber="../A123"), "person")

    def test_changed_museum_profile_link_retains_object_credit(self):
        base = "https://www.nasjonalmuseet.no/samlingen/produsent/"
        old = base + "35528/steen--strom-as-mobelfabrikk"
        current = base + "35528/steen--stroms-mobelfabrikk-as"
        label = "Steen & Strøm A/S Møbelfabrikk"
        source = dict(url=current, name="Steen & Strøms Møbelfabrikk AS")
        work = makers.nasjonal(source, authority=old, aliases=[label])
        self.assertEqual((work["authority"], work["url"], work["aliases"]), (old, current, [label]))
        self.assertTrue(makers.same_nasjonal_creator(old, current))
        for other in (base + "35529/steen--stroms-mobelfabrikk-as", old + "/another",
                      old + "?x=1", old.replace("www.", "other.")):
            self.assertFalse(makers.same_nasjonal_creator(other, current))
            with self.assertRaises(ValueError):
                makers.nasjonal(source, authority=other)
            with self.assertRaises(ValueError):
                makers.nasjonal(dict(source, url=other), authority=old)

    def test_roles_only_for_matched_objects_and_contributors(self):
        actor = dict(name="Møbel Fabrikk", authority="https://www.nasjonalmuseet.no/samlingen/produsent/13/test")
        row = dict(museum="NM", museum_url="https://example.org/chair", makers=[actor])
        source = dict(url=row["museum_url"], makers=[dict(actor, name="Møbel  Fabrikk", role="Produsent - antatt")])
        credits = makers.nasjonal_credits(row, source)
        self.assertEqual(credits[0], dict(actor, role="Produsent", qualifier="antatt"))
        self.assertEqual(makers.nasjonal_credits(row, dict(source, makers=[dict(actor, role="")]))[0]["role"], None)
        with self.assertRaises(ValueError):
            makers.nasjonal_credits(row, dict(source, url="https://example.org/other"))
        with self.assertRaises(ValueError):
            makers.nasjonal_credits(row, dict(source, makers=[dict(actor, name="Other company")]))

    def test_met_primary_contributor_never_attached_to_secondary_artist(self):
        url = "https://www.wikidata.org/wiki/Q101"
        item = dict(objectID=80, artistDisplayName="First", artistWikidata_URL=url,
                    artistDisplayBio="active 1860–1873", artistBeginDate="1820",
                    constituents=[dict(name="Attributed to First", constituentWikidata_URL=url),
                                  dict(name="Second", constituentID=23)])
        p = makers.met(item, dict(authority=url, name="Attributed to First"))
        self.assertEqual(p["dates"], "active 1860–1873")
        self.assertEqual(p["wikidata_id"], "Q101")
        self.assertIsNone(makers.met(item, dict(authority="23", name="Second")))
        self.assertIsNone(makers.met(dict(item, artistWikidata_URL=url + "1"),
                                     dict(authority=url, name="Attributed to First")))

    def test_met_bulk_credit_order_is_independent_of_the_api(self):
        url = "https://www.wikidata.org/wiki/Q101"
        item = dict(objectID=81, accessionNumber="01.02", isPublicDomain=True, constituents=[
            dict(name="Attributed to First", constituentWikidata_URL=url, role="Maker"),
            dict(name="Frame by Second", constituentID=23, role="Carver"),
        ])
        bulk = {
            "Object ID": "81", "Object Number": "01.02", "Is Public Domain": "True",
            "Artist Role": "Carver|Maker", "Artist Prefix": "Frame by|Attributed to",
            "Artist Display Name": "Second|First", "Artist Suffix": ", Paris| ",
            "Artist Display Bio": "|active 1860–1873", "Artist Alpha Sort": "Second|First",
            "Artist Nationality": "French|", "Artist Wikidata URL": "|" + url, "Artist ULAN URL": "|",
        }
        a, b = makers.met_contributions(item, bulk)
        self.assertEqual(a[0], dict(authority=url, name="First", role="Maker", qualifier="Attributed to"))
        self.assertEqual(a[1]["dates"], "active 1860–1873")
        self.assertIsNone(a[1]["nationality"])
        self.assertEqual(b[0]["name"], "Second")
        self.assertEqual(b[0]["authority"], "23")
        self.assertEqual(b[1]["nationality"], "French")
        self.assertIsNone(b[1]["dates"])
        self.assertEqual(b[2], "Frame by Second, Paris")
        for field, value in (("Object Number", "1.02"), ("Is Public Domain", "False"),
                             ("Artist Display Bio", "active 1860–1873"), ("Artist Role", "Maker|Carver"),
                             ("Artist Wikidata URL", url + "|"), ("Artist Prefix", "Frame by|")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                makers.met_contributions(item, {**bulk, field: value})

    def test_snapshot_ids_names_and_roles(self):
        rows, _ = select_snapshot()
        people = makers.profiles()
        linked = {(r["museum"], m["authority"]) for r in rows.values() for m in r["makers"]}
        self.assertLessEqual(set(people), linked)
        self.assertGreater(len(people), 650)
        self.assertEqual(people["VA", "A7917"]["dates"], "1902–1971")
        self.assertIn("Arne Emil Jacobsen", people["VA", "A7917"]["aliases"])
        self.assertEqual(people["VA", "A15210"]["kind"], "organisation")
        gravity = rows["NMK.2005.0638"]
        self.assertEqual([(m["name"], m["role"]) for m in gravity["makers"]],
                         [("Peter Opsvik", None), ("Stokke", "Produsent")])
        self.assertEqual([p["dates"] for p in makers.for_chair(gravity)], ["1939–2024", "1932–"])
        self.assertEqual({c for (c, _), p in people.items() if p["wikidata_id"] == "Q503567"}, {"RM", "MET"})
        met = [m for r in rows.values() if r["museum"] == "MET" for m in r["makers"]]
        self.assertTrue(all(("MET", m["authority"]) in people for m in met))
        self.assertTrue(any(m["qualifier"] == "Attributed to" for m in met))
        self.assertFalse(any(m["name"].startswith("Attributed to ") for m in met))
        self.assertEqual([(m["name"], m["role"], m["qualifier"]) for m in rows["MET-189330"]["makers"]],
                         [("René Cresson", "Maker", "Attributed to"), ("Beauvais", "Factory", "Tapestry upholstery by")])
