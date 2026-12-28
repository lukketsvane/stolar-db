"""Short inventory facts from the V&A Collections API.

Keep catalogue part terms and identifiers separately. The API sometimes has
more part terms than numbers, and even matching lengths do not prove a pairing.
"""
import re

from . import context
from .common import BRIEF_DATE, clean, join, unique

# Only retain the short seating term in the opening noun phrase. A later
# reference to another item in the set is not a designation of this object.
CHAIR = re.compile(
    r"\b(?:(?:child(?:ren)?['’]s|stacking|folding|rocking|school|side|office|desk|easy|"
    r"dining|hall|lounge|swivel|revolving|reading|Windsor|spindle[- ]back|church|sgabello|"
    r"library|balloon[- ]back|cantilever(?:ed)?|wing(?:back)?|slipper|high) )?(?:arm ?)?chairs?\b",
    re.I,
)
CHILD = re.compile(r"\bchair for (?:a )?(?:young )?child(?:ren)?\b", re.I)
IDENTIFIER = re.compile(r"O[0-9]+")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def designation(description):
    text = clean(description).split(".", 1)[0][:100]
    if match := CHILD.search(text):
        return match[0]
    match = CHAIR.search(text)
    if match and match[0].casefold() not in {"chair", "chairs"}:
        return match[0]
    return None


def short_medium(medium, materials):
    """Prefer indexed terms over long narratives in materialsAndTechniques."""
    text = clean(medium)
    if len(text) > 200 and materials:
        return join(materials, ", ")
    return text or None


def reviewed_date(record, source, label):
    """Keep a manually checked conflicting date as a quote, without inferring a range."""
    text = context.text(source.get("briefDescription"))
    events = record["date_events"]
    if (record["museum"] != "VA" or source["systemNumber"] != record["id"]
            or clean(source["accessionNumber"]) != record["accession"]
            or not label or label != clean(label) or not re.search(r"\d", label)
            or not re.search(r"(?<!\w)" + re.escape(label) + r"(?!\w)", text)
            or any(e["label"] == label or e["role"] == BRIEF_DATE for e in events)
            or not any(e["role"] == "made" and e["label"] == record["dating"] for e in events)):
        raise ValueError("Check the V&A date comparison for " + record["id"])
    return dict(role=BRIEF_DATE, label=label, qualifier=None, year_from=None, year_to=None)


def enrich(record, source):
    """Read explicit collection metadata for one object with a matching accession."""
    key = record["id"]
    if (record["museum"] != "VA" or not IDENTIFIER.fullmatch(key)
            or key != source["systemNumber"] or record["accession"] != clean(source["accessionNumber"])
            or record["object_type"] != clean(source["objectType"])):
        raise ValueError("Inconsistent V&A inventory record for " + key)

    result = dict(record)
    if "bibliographicReferences" in source:
        result["bibliography"] = context.references("VA", source)
    if any(field in source for field in ("contentPerson", "associatedPerson", "associatedPlaces", "associatedEvents")):
        result["associated_entities"] = context.victoria(source)
    result["medium"] = short_medium(record["medium"], record["materials"])
    if year := source.get("accessionYear"):
        if type(year) is not int or not 1800 <= year <= 2026:
            raise ValueError("Unexpected accession year for " + key)
        result["accession_year"] = year
    if value := source.get("recordCreationDate"):
        if not DATE.fullmatch(value):
            raise ValueError("Unexpected creation date for " + key)
        result["record_created"] = value
    code = clean((source.get("collectionCode") or {}).get("text"))
    result["collections"] = unique([*record["collections"], code])
    result["production_type"] = clean((source.get("productionType") or {}).get("text")) or None
    result["part_numbers"] = unique(n for n in source.get("partNumbers", [])
                                    if clean(n) != record["accession"])
    result["part_types"] = unique(x["text"] for group in source.get("partTypes", []) for x in group)
    result["other_numbers"] = []
    for entry in source.get("otherNumbers", []):
        label = clean((entry.get("type") or {}).get("text"))
        if number := clean(entry.get("number")):
            item = {"number": number, "kind": label or None}
            if item not in result["other_numbers"]:
                result["other_numbers"].append(item)

    result["related_objects"] = []
    for entry in source.get("associatedObjects", []):
        obj = entry.get("object") or {}
        related = clean(obj.get("id"))
        # Archive references have a separate identifier system and no item page.
        if not IDENTIFIER.fullmatch(related) or related == key:
            continue
        relation = {
            "source_id": related, "accession": clean(obj.get("text")) or None,
            "relation": clean(entry.get("association")) or None,
            "url": f"https://collections.vam.ac.uk/item/{related}/",
        }
        if relation not in result["related_objects"]:
            result["related_objects"].append(relation)
    # Keep the original objectType intact. The descriptor can aid discovery
    # even if the accession was indexed only as 'Chair'.
    extra = designation(source.get("briefDescription"))
    if extra and extra.casefold() != record["object_type"].casefold():
        result["keywords"] = unique([*record["keywords"], extra])
    return result
