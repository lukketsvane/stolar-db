"""Physical descriptions are scoped to the right object and source field."""

import unittest

from katalog.descriptions import evidence


class PhysicalDescriptions(unittest.TestCase):
    def test_va_retains_only_distinct_terms_in_source_order(self):
        row = dict(museum="VA", id="O99", source_id="O99", accession="W.1")
        data = dict(systemNumber="O99", accessionNumber="W.1", title="Folding seat",
                    physicalDescription="A swivel seat. Swivel base with no brass castors. Turned legs.")
        result = evidence(row, {"record": data})
        self.assertEqual(result, dict(row, phrases=["swivel seat", "Turned legs"], field="physicalDescription"))
        self.assertIsNone(evidence(row, dict(data, physicalDescription=None)))
        with self.assertRaises(ValueError):
            evidence(row, dict(data, accessionNumber="W.2"))

    def test_rijks_requires_both_description_classes(self):
        row = dict(museum="RM", id="RM-4", source_id="4", accession="BK-1", record_url="https://id.rijksmuseum.nl/4")
        term = lambda code: {"id": "https://vocab.getty.edu/aat/" + code}
        data = dict(id=row["record_url"], identified_by=[dict(classified_as=[term("300312355")], content="BK-1")],
                    referred_to_by=[
                        dict(classified_as=[term("300404670")], content="armrests"),
                        dict(classified_as=[term("300404670"), term("300435452")], content="H-vormig kruis"),
                    ])
        self.assertEqual(evidence(row, data)["phrases"], ["H-vormig kruis"])
        with self.assertRaises(ValueError):
            evidence(row, dict(data, id="https://id.rijksmuseum.nl/5"))

    def test_finna_requires_same_institution_and_physical_description(self):
        row = dict(museum="FI", id="FI-1", source_id="1", accession="A1", institution="Museum")
        payload = dict(id="1", institutions=[{"value": "Museum"}], fullRecord="""
          <lidoWrap><lido>
          <repositorySet><workID>A1</workID></repositorySet>
          <objectDescriptionSet>
            <descriptiveNoteValue>Historia: käsinojat</descriptiveNoteValue>
            <descriptiveNoteValue>Fyysinen kuvaus: H-tuki</descriptiveNoteValue>
          </objectDescriptionSet>
          </lido></lidoWrap>""")
        self.assertEqual(evidence(row, payload)["phrases"], ["H-tuki"])
        for override in (dict(institution="Other"), dict(accession="A2"), dict(source_id="2")):
            with self.subTest(override=override), self.assertRaises(ValueError):
                evidence(dict(row, **override), payload)
