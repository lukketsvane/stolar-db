"""Extract short, attributable facts from Finna's fullRecord (LIDO XML).

Event scope matters: an owner, place of acquisition or exhibition date must
never become the designer, place of production or date of the physical object.
The original Finna index terms and inventory number remain available.
"""

import re
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

from . import context, history, vocabulary
from .common import clean, join, unique
from .sources import person, place_relation, qualifier

FIELDS = ["id", "title", "institutions", "measurements", "fullRecord", "collections"]
EVENTS = ("valmistus", "suunnittelu")
MAKERS = {"valmistaja", "suunnittelija", "tekijä", "muotoilija", "valmistuttaja",
          "valmistaja varma", "valmistaja aikaisemmin attribuoitu"}
LINK = re.compile(r"https?://[^\s/]+/\S+")


def query(ids):
    return "https://api.finna.fi/v1/record?" + urlencode({"id[]": list(ids), "field[]": FIELDS}, doseq=True)


def lido_xml(data):
    if len(data) > 2_000_000 or re.search(r"<!\s*(?:DOCTYPE|ENTITY)", data, re.I):
        raise ValueError("Unexpected LIDO XML declarations or size")
    # Finna can serialize both LIDO and GML as duplicate default namespaces.
    # The exported tags are unprefixed. Remove default declarations only.
    root = ET.fromstring(re.sub(r'\s+xmlns="[^"]*"', "", data))
    if root.tag != "lidoWrap" or len(root.findall("lido")) != 1:
        raise ValueError("Expected one LIDO record")
    return root


def values(node, path):
    """Read Finnish, then unlabelled fields, falling back to other languages."""
    elements = node.findall(path)
    for lang in ("fi", None, "en", "sv"):
        terms = unique(el.text for el in elements if el.get("lang") == lang)
        if terms:
            return terms
    return []


def first(node, path):
    terms = values(node, path)
    return terms[0] if terms else None


def uri(node, path):
    # Some LIDO actorID fields are role placeholders such as ^^valmistaja.
    return next((v for v in values(node, path) if LINK.fullmatch(v)), None)


def year(node, path):
    text = first(node, path)
    return int(text) if text and re.fullmatch(r"\d{4}", text) else None


def timing(date, role, row):
    label = first(date, "displayDate")
    low, high = year(date, "date/earliestDate"), year(date, "date/latestDate")
    if not label and low is None and high is None:
        return None
    # Some providers put both dates inside one production event. A label
    # that explicitly says "designed" takes precedence over its container.
    if re.search(r"\b(?:suunnitteluaika|suunniteltu)\b", label or "", re.I):
        role = "suunnittelu"
    terms = unique(re.findall(r"\b(?:arvio|noin|aikaisintaan|viimeistään)\b", label or "", re.I))
    plain = re.sub(r"\s*\((?:arvio|noin|aikaisintaan|viimeistään)\)", "", label or "", flags=re.I)
    plain = re.sub(r"^(?:valmistusaika |suunnitteluaika |suunniteltu )+", "", plain, flags=re.I)
    plain = re.sub(r"\s*[-–]\s*", "-", plain)
    if role == "valmistus" and low is None and high is None:
        span = re.fullmatch(r"(\d{4})-(\d{4})", plain)
        if span:
            low, high = int(span[1]), int(span[2])
        else:
            low, high = row["year_from"], row["year_to"]
    elif role == "suunnittelu" and low is None and high is None and label:
        span = re.fullmatch(r"(\d{4})(?:-(\d{4}))?(-l\.)?", plain)
        if span:
            low = int(span[1])
            high = int(span[2] or span[1])
            if span[3]:
                high += 99 if high % 100 == 0 else 9
    return dict(role=role, label=label or join([low, high], "–"), year_from=low, year_to=high,
                qualifier=join(terms) or qualifier(label))


def origin(place):
    display = first(place, "displayPlace")
    if not display:
        return None
    text = re.sub(r"^valmistuspaikka\s+", "", display, flags=re.I)
    name = join(text.split(","))
    return place_relation(name, "valmistuspaikka", uri(place, "place/placeID")) if name else None


def enrich(row, payload):
    """Return a new FI observation after verifying source ID and accession."""
    if row["museum"] != "FI" or row["source_id"] != payload["id"]:
        raise ValueError("Wrong Finna source for " + row["id"])
    root = lido_xml(payload["fullRecord"])
    numbers = unique(v.text for v in root.findall(".//repositorySet/workID"))
    if numbers != [row["accession"]] or row["institution"] not in [
            clean(item["value"]) for item in payload["institutions"]]:
        raise ValueError("LIDO accession or institution mismatch: " + row["id"])
    styles, techniques, terms, labels = [], [], [], []
    for node in root.findall(".//classification"):
        term = node.find("term")
        category = node.get("type") or (term.get("label") if term is not None else "")
        if category == "tyyli":
            styles.extend(values(node, "term"))
        if category in ("luokitus", "alaluokitus", "classification"):
            terms.extend(values(node, "term"))
    for node in root.findall(".//titleSet/appellationValue"):
        label = clean(node.text)
        if label and label.casefold() != row["title"].casefold():
            labels.append(label)
    events, places, people = [], [], []
    for event in root.findall(".//event"):
        role = (first(event, "eventType/term") or "").lower()
        if role not in EVENTS:
            continue
        for actor in event.findall("eventActor/actorInRole"):
            name = first(actor, "actor/nameActorSet/appellationValue")
            job = (first(actor, "roleActor/term") or "").lower()
            if not name or job not in MAKERS:
                continue
            author = person(name, job, uri(actor, "actor/actorID"))
            if author not in people:
                people.append(author)
        for date in event.findall("eventDate"):
            item = timing(date, role, row)
            if item and item not in events:
                events.append(item)
        if role != "valmistus":
            continue
        for place in event.findall("eventPlace"):
            item = origin(place)
            if item and item not in places:
                places.append(item)
        for method in event.findall("eventMethod"):
            techniques.extend(re.sub(r"^tekniikka,\s*", "", value, flags=re.I) for value in values(method, "term"))
        for term in event.findall('.//termMaterialsTech[@type="tekniikka"]'):
            techniques.extend(values(term, "term"))
    if len([e for e in events if e["role"] == "valmistus"]) > 1:
        raise ValueError("Ambiguous production date: " + row["id"])
    events.sort(key=lambda e: EVENTS.index(e["role"]))
    people.sort(key=lambda a: a["role"] not in {"suunnittelija", "muotoilija"})
    rights = values(root, ".//rightsWorkSet/rightsHolder/legalBodyName/appellationValue")
    terms_by_material, links = vocabulary.finnish_materials(root, row["materials"])
    return dict(row, record_url=query([row["source_id"]]), makers=people, associated_entities=context.finnish(root),
                bibliography=context.finnish_references(root), material_authorities=links,
                history_events=history.finnish(root), places=unique(p["name"] for p in places), place_relations=places,
                place_roles=unique(p["role"] for p in places), date_events=events,
                object_rights_holders=rights, term_links=vocabulary.finnish(root) + terms_by_material,
                techniques=unique(techniques), styles=unique(styles), alternative_titles=unique(labels),
                keywords=unique([*row["keywords"], *terms]))
