"""Read individual chairs in the MK&G open LIDO export of 6 October 2017."""

import re
from xml.etree import ElementTree

from . import makers, marks
from .common import MUSEUMS, clean, join, unique
from .measurements import AXES, NUM, finish, number
from .sources import CC0, base, modified, origin, person, place_relation

REVISION = "1343646f3e4209960cce5770b2574ab7483fdff0"
EXPORT = "https://github.com/MKGHamburg/MKGCollectionOnlineLIDO_XML/blob/" + REVISION
SITE = "https://www.mkg-hamburg.de/sammlung/objekt/"
BY = "https://creativecommons.org/licenses/by/3.0/de/"
NS = "{http://www.lido-schema.org}"
# Object page paths verified against the museum redirects. Check the
# accession as well as the identifier before joining the two catalogues.
PAGES = {
    "dc00002043": ("armlehnstuhl-modell-nr-6516", "1992.271", 0),
    "dc00002045": ("stuhl-dem-willow-tea-room", "1992.261", 0),
    "dc00002179": ("stuhl", "1982.015", 0),
    "mkg-e00110707": ("stuhl-fur-den-argyle-tea-room", "2014.428", 1),
    "mkg-e00120899": ("stuhl", "2014.462", 1),
}
MEASURE = re.compile(rf"Gesamt: Höhe: ({NUM}) cm; Breite: ({NUM}) cm; Tiefe: ({NUM}) cm")


def one(element, path):
    values = [clean(t.text) for t in element.findall(path)]
    if len(values) != 1 or not values[0]:
        raise ValueError("Expected a single MKG " + path)
    return values[0]


def dimensions(text):
    match = MEASURE.fullmatch(clean(text))
    if not match or not all(map(number, match.groups())):
        raise ValueError("Ambiguous MKG overall dimensions")
    return finish(dict(zip(AXES, map(number, match.groups()))), "MKG · displayObjectMeasurements", text)


def pages(source_id, accession):
    slug, number, part = PAGES[source_id]
    if number != accession:
        raise ValueError("MKG accession does not match the object page")
    return SITE + f"{slug}/{number}/{source_id}", EXPORT + f"/mkg_lido-dC.web_{part}.xml"


def https(text):
    return text.replace("http://", "https://", 1)


def photo(resource):
    url = https(one(resource, f"resourceRepresentation[@{NS}type='provided_image']/linkResource"))
    rights = https(one(resource, "rightsResource/rightsType/conceptID"))
    author = clean(resource.findtext("resourceSource/legalBodyName/appellationValue"))
    if (not re.fullmatch(r"https://resources\.digicult-museen\.net/dam/provided_image/m[a-z0-9]+", url)
            or rights not in (CC0, BY) or (rights == BY and not author)):
        raise ValueError("Check MKG photo, licence and credit")
    return url, rights, join([author, MUSEUMS["MKG"]])


def profile(actor):
    url = https(one(actor, f"actorID[@{NS}source='GND']"))
    if not re.fullmatch(r"https://d-nb.info/gnd/[0-9-]+X?", url):
        raise ValueError("Invalid MKG authority")
    name = one(actor, f"nameActorSet/appellationValue[@{NS}pref='preferred']")
    aliases = [s.text for s in actor.findall(f"nameActorSet/appellationValue[@{NS}pref='alternative']")]
    dates = makers.period(actor.findtext("vitalDatesActor/earliestDate"), actor.findtext("vitalDatesActor/latestDate"))
    kind = {"person": "person", "corporation": "organisation"}[actor.get(NS + "type")]
    return makers.profile("MKG", url, name, url, kind=kind, dates=dates, aliases=aliases)


def date_event(event, role):
    start, end = (int(one(event, "eventDate/date/" + field)) for field in ("earliestDate", "latestDate"))
    display = clean(event.findtext("eventDate/displayDate"))
    if start > end or (start != end and not display):
        raise ValueError("Ambiguous MKG dating")
    return dict(role=role, label=display or str(start), year_from=start, year_to=end,
                qualifier="um" if display.startswith("um ") else None)


def chair(element):
    """Return a fact, the associated maker profiles and the recorded marks."""
    # Accept both the namespaced export and a single extracted LIDO record.
    root = ElementTree.fromstring(ElementTree.tostring(element))
    for tag in root.iter():
        tag.tag = tag.tag.removeprefix(NS)
    code = one(root, ".//recordID")
    number = one(root, ".//workID")
    urls = pages(code, number)
    reference = one(root, "lidoRecID")
    terms = unique(s.text for s in root.findall(".//objectWorkType/term"))
    if (reference != "DE-MUS-059918/lido/" + code or one(root, ".//recordType/term") != "Einzelobjekt"
            or not one(root, ".//recordInfoLink").endswith(f"/{number}/{code}") or "Stuhl" not in terms
            or https(one(root, ".//recordRights/rightsType/conceptID")) != CC0
            or one(root, ".//rightsWorkSet/rightsType/term") != "gemeinfrei"):
        raise ValueError("Unexpected MKG object or rights")
    title = one(root, f".//titleSet/appellationValue[@{NS}pref='preferred']")
    first = root.findall(f".//resourceSet[@{NS}sortorder='1']")
    if len(first) != 1:
        raise ValueError("Expected one primary MKG image")
    row = base("MKG-" + code, "MKG", code, number, title, join(terms), *urls, *photo(first[0]))
    row.update(dimensions(one(root, ".//displayObjectMeasurements")))
    row["object_authorities"] = [reference]
    row["object_rights"] = "gemeinfrei"
    row["record_created"] = modified(root.findtext(f".//recordMetadataDate[@{NS}type='Erstellt']"))
    row["alternative_titles"] = unique(v.text for v in root.findall(
        f".//titleSet/appellationValue[@{NS}pref='alternative']"))
    categories = {}
    for node in root.findall(".//classification"):
        categories.setdefault(node.get(NS + "type"), []).append(node.findtext("term"))
    row["collections"] = unique(categories["Sammlung"])
    profiles, credits, places, materials, techniques = [], [], [], [], []
    for event in root.findall(".//event"):
        role = one(event, "eventType/term")
        if role not in ("Entwurf", "Herstellung", "Ausführung"):
            raise ValueError("Unknown MKG event")
        if event.find("eventDate") is not None:
            row["date_events"].append(date_event(event, role))
        for actor in event.findall(".//actor"):
            info = profile(actor)
            profiles.append(info)
            credits.append(person(info["name"], role, info["authority"]))
        for area in event.findall("eventPlace"):
            place = one(area, "displayPlace")
            places.append(place)
            row["place_relations"].append(place_relation(place, role, area.findtext("place/placeID")))
        for medium in event.findall("eventMaterialsTech"):
            label = one(medium, "displayMaterialsTech")
            value = medium.find("materialsTech/termMaterialsTech")
            if value.get(NS + "type") == "Technik":
                techniques.append(label)
            elif value.get(NS + "type") == "Material":
                materials.append(label)
                row["material_authorities"].append(dict(name=label, authority=one(value, "conceptID")))
            else:
                raise ValueError("Unknown MKG material or technique")
    row["place_roles"] = unique(p["role"] for p in row["place_relations"])
    dates = [e for e in row["date_events"] if e["role"] != "Entwurf"] or row["date_events"]
    if len(dates) != 1:
        raise ValueError("Missing or ambiguous MKG production date")
    date = dates[0]
    origin(row, date["label"], date["year_from"], date["year_to"], "MKG · " + date["role"],
           credits, places, materials, join(materials + techniques), techniques=techniques,
           styles=categories["Stil"], keywords=categories["Sachgruppe"],
           credit=root.findtext(".//rightsWorkSet/creditLine"))
    labels = [marks.entry("inscriptionDescription", i, v.text)
              for i, v in enumerate(root.findall(".//inscriptionDescription/descriptiveNoteValue"))
              if clean(v.text) != "unbezeichnet"]
    return row, profiles, marks.evidence(row, labels)


def validate(row):
    """Keep source references and manufacturing and design dates distinct."""
    source = row["source_id"]
    expected = dimensions(row["measurement_text"])
    # The public schema spells out the height qualifier in selection.merge.
    if "seat_rail_height_label" in row:
        expected["seat_rail_height_label"] = expected.pop("seat_rail_label")
    if (source not in PAGES or row["id"] != "MKG-" + source
            or (row["museum_url"], row["record_url"]) != pages(source, row["accession"])
            or row["image_rights"] not in (BY, CC0)
            or any(k not in row or row[k] != v for k, v in expected.items())):
        raise ValueError("MKG record mismatch")
    production = [e for e in row["date_events"] if e["role"] != "Entwurf"]
    date, = production or row["date_events"]
    if (any(row[f] != date[f] for f in ("year_from", "year_to"))
            or row["dating"] != date["label"] or row["date_source"] != "MKG · " + date["role"]
            or row["date_note"] != (None if production else "design_date_only")):
        raise ValueError("MKG dating mismatch")
