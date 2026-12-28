"""Rebuild the feature index from individual museum API responses.

Only short search terms survive this step. Reject the entire response if
the museum identifiers do not match the catalogue object.
"""

from . import features, lido
from .common import clean, unique
from .sources import rm_text, smithsonian


def _descriptions(row, payload):
    code, key = row["museum"], row["id"]
    source, accession = row["source_id"], row["accession"]

    def require(condition):
        if not condition:
            raise ValueError("Unmatched physical description on " + key)

    if code == "VA":
        record = payload.get("record", payload)
        require(record["systemNumber"] == source == key and clean(record["accessionNumber"]) == accession)
        yield record.get("physicalDescription")
    elif code == "RM":
        require(payload["id"] == row["record_url"] and payload["id"].rsplit("/", 1)[-1] == source
                and key == "RM-" + source and clean(rm_text(payload["identified_by"], "312355")) == accession)
        for note in payload.get("referred_to_by", []):
            types = {item["id"].rsplit("/", 1)[-1] for item in note.get("classified_as", []) if item.get("id")}
            if {"300404670", "300435452"} <= types:
                yield note.get("content")
    elif code == "FI":
        require(payload["id"] == source and row["institution"] in {clean(i["value"]) for i in payload["institutions"]})
        root = lido.lido_xml(payload["fullRecord"])
        require(unique(item.text for item in root.findall(".//repositorySet/workID")) == [accession])
        for note in root.findall(".//objectDescriptionSet/descriptiveNoteValue"):
            value = clean(note.text)
            if value.casefold().startswith("fyysinen kuvaus:"):
                yield value
    elif code in ("CH", "NMAAHC"):
        record = smithsonian(payload)
        require(record and all(record[k] == row[k] for k in ("id", "museum", "source_id", "accession")))
        for note in payload["content"]["freetext"].get("notes", []):
            if note.get("label") == "Description":
                yield note["content"]
    else:
        raise ValueError("No physical description adapter for " + code)


def evidence(row, payload):
    """Keep the first exact source phrase for each distinct feature."""
    phrases = {}
    for text in _descriptions(row, payload):
        for phrase in features.extract(clean(text)):
            label = features.describe(phrase, features.DESCRIPTIONS[row["museum"]])["label_en"]
            phrases.setdefault(label, phrase)
    if not phrases:
        return None
    return dict(id=row["id"], accession=row["accession"], museum=row["museum"], source_id=row["source_id"],
                field=features.DESCRIPTIONS[row["museum"]], phrases=list(phrases.values()))
