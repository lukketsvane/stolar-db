import unittest

from katalog import context
from katalog.rijks import BASE, INSTANCE, contributors, enrich, links, locations, named, references

AAT = "http://vocab.getty.edu/aat/300"


def reference(number, kind="HumanMadeObject"):
    return dict(id=BASE + str(number), type=kind)


def name(value, lang="388277"):
    return dict(type="Name", content=value, language=[dict(id=AAT + lang)],
                classified_as=[dict(id=AAT + "404670")])


class Rijksmuseum(unittest.TestCase):
    def test_edition_and_page_belong_together(self):
        edition = reference("3011234", INSTANCE)
        key = edition["id"]
        url = "https://library.rijksmuseum.nl/cgi-bin/koha/opac-detail.pl?biblionumber=1234"
        book = dict(id=key, url={"id": url}, name="Dutch furniture", creditText="Author",
                    publication=[{"startDate": {"@value": "2004"}}])

        def entry(code, **data):
            return dict(classified_as=[dict(id=AAT + code)], **data)

        def reference_to(**data):
            return dict(type="LinguisticObject", identified_by=[entry("311705", **data)])

        item = reference_to(part=[entry("404620", content="122f"), entry("445022", content="p. 406-411")])
        item["part_of"] = [edition]
        obj = dict(assigned_by=[entry("311954", assigned_property="referred_to_by", assigned=[
            item, item, edition, reference_to(content="Documentatiemap."), reference_to(content="Apollo, 1978"),
        ]), entry("311954", assigned_property="unrelated", assigned=[reference_to(content="Unrelated")])])
        found = context.bibliography(references(obj, {key: book}))
        self.assertEqual(len(found), 3)
        self.assertEqual(found[0], dict(citation="Dutch furniture · Author · 2004", authority=key,
                                        url=url, locator="nr. 122f · p. 406-411"))
        self.assertIsNone(found[1]["locator"])
        self.assertEqual(found[2]["citation"], "Apollo, 1978")
        self.assertIsNone(found[2]["authority"])
        self.assertIsNone(context.citation_url(url + "&redirect=1"))
        row = dict(id="RM-7", museum="RM", bibliography=found, associated_entities=[])
        context.validate(row)
        with self.assertRaisesRegex(ValueError, "library ID"):
            context.validate(dict(row, bibliography=[dict(found[0], authority="different")]))
        with self.assertRaisesRegex(ValueError, "publication"):
            list(references(obj, {key: dict(book, url={"id": url + "7"})}))

    def test_relation_not_identity(self):
        item = reference(22)
        authority = dict(item, identified_by=[dict(type="Identifier", content="BK-002",
                                                   classified_as=[dict(id=AAT + "312355")])])
        relation = dict(assigned=[item, item, reference(11), reference(7, "Place")],
                        classified_as=[dict(id=AAT + "444120")],
                        identified_by=[name("paar", "388256"), name("pair")])
        source = dict(reference(11), attributed_by=[relation], part_of=[reference(90)])
        self.assertEqual(links(source, {item["id"]: authority}), [
            dict(source_id="90", relation="Part of", url=BASE + "90", accession=None),
            dict(source_id="22", relation="pair", url=BASE + "22", accession="BK-002")])
        with self.assertRaises(ValueError):
            links(source, {item["id"]: reference(33)})

    def test_uncertain_locations(self):
        loc = reference(13, "Place")
        terms = {loc["id"]: dict(loc, identified_by=[name("Amsterdam")])}
        place = dict(took_place_at=[loc], assigned_by=[dict(assigned=[loc],
                     assigned_property="took_place_at", classified_as=[dict(id=AAT + "435722")])])
        self.assertEqual(list(locations(place, terms)), [
            dict(name="Amsterdam", role="produced_by", qualifier="possibly", authority=loc["id"])])
        self.assertEqual(list(locations(place, {})), [])
        with self.assertRaises(ValueError):
            named(loc, {loc["id"]: reference(13, "Person")})

    def test_attribution_and_influence(self):
        creator = reference(23, "Person")
        role = dict(content="designer: attributed to A", classified_as=[dict(id=AAT + "435416")])
        assignment = dict(assigned=[creator], assigned_property="carried_out_by",
                          classified_as=[dict(id=AAT + "404269")])
        part = dict(referred_to_by=[role], assigned_by=[assignment])
        terms = {creator["id"]: dict(creator, identified_by=[name("A")])}
        self.assertEqual(list(contributors(part, terms)), [
            dict(name="A", role="designer", qualifier="attributed to", authority=creator["id"])])
        assignment["assigned_property"] = "influenced_by"
        self.assertEqual(list(contributors(part, terms)), [])

    def test_workshop_is_not_a_person(self):
        person = dict(reference(99, "Person"), notation=[{"@language": "en", "@value": "Example"}])
        group = dict(type="Group", formed_by=dict(influenced_by=[person]))
        assignment = dict(assigned=[group], assigned_property="carried_out_by",
                          classified_as=[dict(id=AAT + "404274")])
        self.assertEqual(list(contributors(dict(assigned_by=[assignment]), {})),
                         [dict(name="Example", role=None, authority=None, qualifier="workshop of")])

    def test_wrong_accession(self):
        row = dict(id="RM-11", source_id="11", accession="A", museum="RM")
        with self.assertRaises(ValueError):
            enrich(row, dict(reference(11), identified_by=[]), {})


if __name__ == "__main__":
    unittest.main()
