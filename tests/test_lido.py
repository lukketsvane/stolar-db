"""Event roles, dates, places and identifier integrity in Finna records."""

from unittest import TestCase
from urllib.parse import parse_qs, urlsplit

from katalog import lido
from katalog.catalogue import normalize
from katalog.sources import base, finna, origin


def observation():
    item = base("FI-main.01", "FI", "main.01", "000.1", "tuoli", "tuoli",
                "https://example.org/objects/1", "https://example.org/data",
                "https://example.org/chair.jpg", "https://creativecommons.org/licenses/by/4.0/", "Museum")
    item["institution"] = "Earlier museum"
    origin(item, "1920-l.", 1952, 1952, "creation_daterange", [], [], ["puu"], "puu")
    return item


def xml(*events):
    doc = """<lidoWrap xmlns="urn:lido" xmlns="urn:gml"><lido>
              <repositorySet><workID>000.1</workID></repositorySet>
              <classification type="tyyli"><term>jugend</term></classification>
              <classification><term label="luokitus">352 huonekalut</term></classification>
              <titleSet><appellationValue>tuoli</appellationValue>
              <appellationValue lang="en">chair</appellationValue></titleSet>"""
    for event, detail in events:
        doc += f"<event><eventType><term>{event}</term></eventType>{detail}</event>"
    return dict(id="main.01", institutions=[{"value": "Earlier museum"}], fullRecord=doc + "</lido></lidoWrap>")


def actors(name, role, link="^^tekijä"):
    return f"""<eventActor><actorInRole><actor><actorID>{link}</actorID><nameActorSet>
               <appellationValue>{name}</appellationValue></nameActorSet></actor>
               <roleActor><term>{role}</term></roleActor></actorInRole></eventActor>"""


def date(value):
    return f"<eventDate><displayDate>{value}</displayDate></eventDate>"


class MuseumEvents(TestCase):
    def test_transcribed_materials_require_both_descriptions_and_source_identity(self):
        row = dict(id="main.01", title="tuoli", measurements=["korkeus 82 cm"],
                   institutions=[{"value": "Earlier museum"}], imagesExtended=[
                       {"url": "https://example.org/a.jpg", "rights": {"copyright": "CC BY 4.0"}}],
                   rawData=dict(identifier=["000.1"], description="Runko tammea.",
                                creation_daterange="[1920-01-01 TO 1929-12-31]", era=["1920-l."]))
        doc = xml()
        doc["measurements"] = row["measurements"]
        doc["fullRecord"] = doc["fullRecord"].replace("</lido>",
            "<objectDescriptionSet><descriptiveNoteValue>Runko tammea.</descriptiveNoteValue>"
            "</objectDescriptionSet></lido>")
        evidence = dict(source_id="main.01", accession="000.1", field="objectDescriptionSet", terms=["tammea"])
        r = normalize(finna(row, full_record=doc, material_review=evidence))
        self.assertEqual((r["materials"], r["materials_source"], r["medium"]), (["tammea"], "medium", "tammea"))
        self.assertIn("wood", r["material_groups"])
        for change in (dict(terms=["tamme"]), dict(terms=["koivua"]), dict(terms=["tammea", "tammea"]),
                       dict(accession="000.2"), dict(source_id="main.02"), dict(field="eventName")):
            with self.assertRaises(ValueError):
                finna(row, full_record=doc, material_review={**evidence, **change})
        for changed in (dict(doc, id="main.02"), dict(doc, measurements=["korkeus 90 cm"]),
                        dict(doc, fullRecord=doc["fullRecord"].replace("tammea", "koivua"))):
            with self.assertRaises(ValueError):
                finna(row, full_record=changed, material_review=evidence)
        for change in (dict(description="Runko koivua."), dict(material=["puu"])):
            with self.assertRaises(ValueError):
                finna(dict(row, rawData={**row["rawData"], **change}), full_record=doc, material_review=evidence)

    def test_design_year_requires_production_materials_and_one_dated_design(self):
        row = dict(id="main.01", title="tuoli", measurements=["korkeus 82 cm"],
                   institutions=[{"value": "Earlier museum"}], imagesExtended=[
                       {"url": "https://example.org/a.jpg", "rights": {"copyright": "CC BY 4.0"}}],
                   rawData=dict(identifier=["000.1"], era=["2004"], material=["koivu"]))
        evidence = dict(source_id="main.01", accession="000.1", field="eventMaterialsTech", terms=["koivu"])
        materials = ("<eventMaterialsTech><materialsTech><termMaterialsTech><term>koivu</term>"
                     "</termMaterialsTech></materialsTech></eventMaterialsTech>")

        def read(*events):
            doc = xml(*events)
            doc["measurements"] = row["measurements"]
            return normalize(finna(row, full_record=doc, material_review=evidence))

        made = ("valmistus", materials)
        designed = ("suunnittelu", date("1961"))
        r = read(made, designed, ("käyttö", date("2004")))
        self.assertEqual((r["dating"], r["year_from"], r["year_to"]), ("1961", 1961, 1961))
        self.assertEqual((r["date_note"], r["materials_source"]), ("design_date_only", "indexed"))
        self.assertIsNone(finna(row))
        for bad in [(made,), (made, designed, designed), (made, ("käyttö", date("1961"))),
                    (made, ("suunnittelu", date("1960-l."))), (("käyttö", materials), designed),
                    (("valmistus", materials + date("1965")), designed),
                    (("valmistus", materials.replace("koivu", "tammi")), designed)]:
            with self.assertRaises(ValueError):
                read(*bad)

    def test_production_materials_match_local_index_in_every_language(self):
        term = """<eventMaterialsTech><materialsTech><termMaterialsTech>
          <conceptID type="URI">http://www.yso.fi/onto/koko/p35524</conceptID>
          <term lang="fi">materiaali, puu</term><term lang="en">material: wood</term>
          </termMaterialsTech></materialsTech></eventMaterialsTech>"""
        item = observation()
        record = xml(("valmistus", term * 2))
        record["fullRecord"] = record["fullRecord"].replace(
            "</eventType>", '<term lang="en">Creation</term></eventType>')
        self.assertEqual(lido.enrich(item, record)["term_links"], [])
        item["materials"].append("wood")
        result = lido.enrich(item, record)
        self.assertEqual([(v["label"], v["language"], v["kind"]) for v in result["term_links"]],
                         [("puu", "fi", "material"), ("wood", "en", "material")])
        self.assertEqual([v["name"] for v in result["material_authorities"]], ["puu", "wood"])
        ambiguous = term.replace("<term lang=", '<conceptID type="URI">http://www.yso.fi/onto/koko/p34345'
                                 '</conceptID><term lang=', 1)
        colour = term.replace("<termMaterialsTech>", '<termMaterialsTech type="color name">')
        for omitted in (xml(("käyttö", term)), xml(("valmistus", colour)), xml(("valmistus", ambiguous))):
            self.assertFalse(lido.enrich(item, omitted)["material_authorities"])

    def test_publication_references_exclude_other_related_works(self):
        def note(role, label, value):
            return f"""<relatedWorkSet><relatedWork>
                <displayObject label="{label}">{value}</displayObject></relatedWork>
                <relatedWorkRelType><term>{role}</term></relatedWorkRelType></relatedWorkSet>"""

        books = note("julkaisu", "julkaisu", "Moderne Bauformen 4, 1907.") * 2
        books += note("kirjallisuus", "lähdeviite", "Catalogue 1996, s. 208")
        other = note("paikka", "kohde", "Place") + note("Kokoelma", "julkaisu", "Collection")
        other += note("julkaisu", "kohde", "Different field")
        record = xml()
        record["fullRecord"] = record["fullRecord"].replace("</lido>", books + other + "</lido>")
        refs = lido.enrich(observation(), record)["bibliography"]
        self.assertEqual([v["citation"] for v in refs], ["Moderne Bauformen 4, 1907.", "Catalogue 1996, s. 208"])
        self.assertTrue(all(v["url"] is None and v["authority"] is None for v in refs))

    def test_manufacture_and_design(self):
        record = xml(
            ("käyttö", date("1985") + actors("Owner", "tekijä") +
             "<eventPlace><displayPlace>Place of use</displayPlace></eventPlace>"),
            ("valmistus", date("1952") + actors("Cabinetmaker", "Valmistaja") + actors("Donor", "henkilöyhteys") +
             """<eventPlace><displayPlace lang="fi">valmistuspaikka Turku</displayPlace>
             <displayPlace lang="sv">Åbo</displayPlace><place><placeID>https://example.org/p/2</placeID></place>
             </eventPlace><eventMethod><term lang="fi">tekniikka, käsityö</term></eventMethod>"""),
            ("suunnittelu", date("1920-l.") + actors("Designer", "suunnittelija", "https://example.org/p/1")))
        original = observation()
        result = normalize(lido.enrich(original, record))
        self.assertEqual(original["dating"], "1920-l.")
        self.assertEqual(result["dating"], "1952")
        self.assertEqual(result["source_dating"], "1920-l.")
        self.assertEqual([(e["role"], e["year_from"], e["year_to"]) for e in result["date_events"]],
                         [("valmistus", 1952, 1952), ("suunnittelu", 1920, 1929)])
        self.assertEqual([(a["name"], a["authority"]) for a in result["makers"]],
                         [("Designer", "https://example.org/p/1"), ("Cabinetmaker", None)])
        self.assertEqual(result["places"], ["Turku"])
        self.assertEqual(result["place_relations"][0]["authority"], "https://example.org/p/2")
        self.assertEqual(result["techniques"], ["käsityö"])
        self.assertEqual(result["styles"], ["jugend"])
        self.assertEqual(result["keywords"], ["352 huonekalut"])
        self.assertEqual(result["alternative_titles"], ["chair"])
        query = parse_qs(urlsplit(result["record_url"]).query)
        self.assertEqual(query["id[]"], [original["source_id"]])
        self.assertIn("fullRecord", query["field[]"])

    def test_dual_date_and_uncertainty(self):
        record = xml(("valmistus", date("suunnitteluaika 1965-1967") +
                      date("valmistusaika 1965 (noin) - 1974 (noin)")))
        original = dict(observation(), dating="suunnitteluaika 1965-1967", year_from=1965, year_to=1967)
        result = normalize(lido.enrich(original, record))
        self.assertEqual(result["source_year_to"], 1967)
        self.assertEqual(result["year_to"], 1974)
        self.assertEqual(result["date_kind"], "approximate")
        self.assertEqual(result["date_events"][0]["qualifier"], "noin")
        self.assertEqual(result["date_events"][1]["role"], "suunnittelu")
        self.assertEqual(result["date_note"], "production_event_preferred")

    def test_design_date_only(self):
        record = xml(("valmistus", date("valmistusaika suunniteltu 1955")))
        original = dict(observation(), dating="valmistusaika suunniteltu 1955", year_from=1955, year_to=1955)
        result = normalize(lido.enrich(original, record))
        self.assertEqual(result["date_note"], "design_date_only")
        self.assertEqual(result["date_events"][0]["role"], "suunnittelu")

    def test_missing_or_mismatched_identification(self):
        for change in ({"source_id": "another"}, {"museum": "NM"}, {"accession": "1"},
                       {"institution": "Museum"}):
            with self.assertRaises(ValueError):
                lido.enrich(dict(observation(), **change), xml())
        with self.assertRaisesRegex(ValueError, "Ambiguous production date"):
            lido.enrich(observation(), xml(("valmistus", date("1930") + date("1940"))))
        for value in ("<!DOCTYPE lido><lido/>", "<lidoWrap/>", "<lidoWrap><lido/><lido/></lidoWrap>"):
            with self.assertRaises(ValueError):
                lido.lido_xml(value)
