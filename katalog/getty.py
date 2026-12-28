"""The Getty's public Linked Art object, media and person records.

An image is eligible only when the object representation and the separately
licensed media record agree on the asset, the object and the IIIF service.
"""

import re

from . import context, makers, vocabulary
from .common import clean, join, unique
from .measurements import AXES, TRIPLE, finish, number
from .sources import CC0, base, origin, person, place_relation

COLLECTION = "https://data.getty.edu/museum/collection/"
WEB = "https://www.getty.edu/art/collection/"
MEDIA = "https://data.getty.edu/media/image/"
IIIF = "https://media.getty.edu/iiif/image/"
RESOLUTION = "/full/900,/0/default.jpg"
DOWNLOAD = "https://data.getty.edu/local/thesaurus/clearance/download"
CM = "http://vocab.getty.edu/aat/300379098"
UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
MEASUREMENT = "J. Paul Getty Museum · dimension and Dimensions Statement"
CREDIT = "The J. Paul Getty Museum, Los Angeles"


def one(values, name):
    values = unique(values)
    if len(values) != 1:
        raise ValueError("Expected a unique Getty " + name)
    return values[0]


def labels(record, name, field="referred_to_by"):
    return unique(context.text(t.get("content")) for t in record.get(field, []) if t.get("_label") == name)


def rights(record):
    return {item["id"].replace("http://creativecommons.org/", "https://creativecommons.org/")
            for notice in record.get("subject_to", []) for item in notice.get("classified_as", [])}


def image_url(obj, media):
    if CC0 not in rights(obj) or not {CC0, DOWNLOAD} <= rights(media):
        raise ValueError("Missing Getty metadata or image clearance")
    if (not re.fullmatch(re.escape(MEDIA) + UUID, media["id"])
            or {link["id"] for link in media.get("shown_by", [])} != {obj["id"]}):
        raise ValueError("Wrong Getty media record")
    photos = obj.get("representation", [])
    if len(photos) != 1:
        raise ValueError("Expected one Getty representation")
    photo = photos[0]
    asset = one(labels(photo, "Asset ID", "identified_by"), "asset")
    if (not re.fullmatch(r"[a-f0-9]{40}", asset)
            or not any(link["id"] == media["id"] and any(i.get("content") == asset
                       for i in link.get("identified_by", [])) for link in obj.get("shows", []))):
        raise ValueError("Conflicting Getty asset identifiers")
    service = photo["id"].removesuffix("/full/full/0/default.jpg")
    if (not re.fullmatch(re.escape(IIIF) + UUID, service)
            or not any(t["id"] == service for d in media.get("digitally_shown_by", [])
                       for t in d.get("access_point", []))):
        raise ValueError("Unmatched Getty image service")
    holders = {t["_label"] for r in media["subject_to"] for t in r.get("possessed_by", [])}
    # A CC0 notice can omit a rights holder. In that case credit the museum
    # only when its own linked object explicitly supplies that credit line.
    if (holders and holders != {CREDIT}) or (not holders and not any(
            text == CREDIT or text.startswith(CREDIT + ", ") for text in labels(obj, "Source Credit Line"))):
        raise ValueError("Review Getty image credit")
    return service + RESOLUTION


def dimensions(obj):
    values = {}
    for item in obj.get("dimension", []):
        axis = item["_label"].lower()
        if axis not in AXES:
            continue
        if axis in values or item["unit"]["id"] != CM or not number(item.get("value")):
            raise ValueError("Ambiguous Getty dimension")
        # The raw values include sub-millimetre unit conversion residues.
        # Use the museum's published precision and require the text to agree.
        values[axis] = round(number(item["value"]), 1)
    text = one(labels(obj, "Dimensions Statement"), "dimension statement")
    compare_dimensions(text, [values.get(a) for a in AXES])
    return finish(values, MEASUREMENT, text)


def compare_dimensions(text, values):
    match = TRIPLE.search(text)
    if (not match or not text.startswith("Object: ") or len(TRIPLE.findall(text)) != 1
            or [number(n) for n in match.groups()] != values):
        raise ValueError("Getty dimensions and statement disagree")


def artist(record):
    url = one((link["id"] for link in record.get("subject_of", [])
               if link["id"].startswith(WEB + "person/")), "person page")
    name = one(labels(record, "Preferred Name", "identified_by"), "maker name")
    if record["type"] != "Person" or record["_label"] != name:
        raise ValueError("Conflicting Getty maker")
    return makers.profile("JPGM", record["id"], name, url, kind="person",
                          dates=join(labels(record, "Life Dates")),
                          nationality=join(labels(record, "Nationality Description")),
                          aliases=labels(record, "Alternate Name", "identified_by"),
                          references=[t["id"] for t in record.get("exact_match", [])])


def contributors(production):
    people, descriptions = [], []
    for event in production.get("part") or [production]:
        text = one(labels(event, "Artist/Maker (Producer) Description"), "maker description")
        descriptions.append(text)
        if len(event.get("carried_out_by", [])) != 1:
            raise ValueError("Review Getty contributor roles")
        maker = event["carried_out_by"][0]
        name = clean(maker["_label"])
        if not name or name not in text:
            raise ValueError("Conflicting Getty attribution")
        prefix = text.split(name, 1)[0].strip().removeprefix("and ").removesuffix(" by")
        if prefix == "and":
            prefix = ""
        if prefix == "Attributed to":
            people.append(person(name, "Maker", maker["id"], "attributed to"))
        elif prefix in ("", "Originally painted", "Fabric"):
            people.append(person(name, prefix or "Maker", maker["id"]))
        else:
            raise ValueError("Unreviewed Getty role " + prefix)
    return people, join(descriptions, " ")


def record(obj, media, sha256):
    slug = one(labels(obj, "Slug Identifier", "identified_by"), "slug").split("/")[-1]
    number = one(labels(obj, "Accession Number", "identified_by"), "accession")
    title = one(labels(obj, "Preferred Title", "identified_by"), "title")
    url = WEB + "object/" + slug
    if (not re.fullmatch("[A-Z0-9]+", slug) or not re.fullmatch(re.escape(COLLECTION) + "object/" + UUID, obj["id"])
            or url not in {item["id"] for item in obj["subject_of"]}
            or not obj["_label"].endswith("(" + number + ")")
            or not re.match(r"^(?:Chair|Side Chair|Folding Stool|Armchair|Desk Chair|Stool|Judge's Chair)\b", title)):
        raise ValueError("Review Getty identity or group")
    row = base("JPGM-" + slug, "JPGM", slug, number, title, title, url, obj["id"],
               image_url(obj, media), CC0, CREDIT)
    production = obj["produced_by"]
    period = production["timespan"]
    dates = one(labels(period, "Dates", "identified_by"), "dating")
    people, attribution = contributors(production)
    # Keep a tentative location qualified even in the standalone place list.
    places = labels(obj, "Place Created")
    terms = []
    for item in obj["classified_as"]:
        label = item.get("_label")
        if label not in ("Artwork", "Decorative Arts"):
            vocabulary.add(terms, label, "object_type", language="en", references=[item.get("id")])
    origin(row, dates, period["begin_of_the_begin"][:4], period["end_of_the_end"][:4],
           "J. Paul Getty Museum · production timespan", people, places, [],
           one(labels(obj, "Materials Description"), "medium"),
           keywords=[t["label"] for t in terms], culture=join(labels(obj, "Culture Statement")),
           credit=join(labels(obj, "Source Credit Line")), attribution=attribution)
    row.update(dimensions(obj))
    row.update(image_sha256=sha256,
               term_links=terms, place_relations=[place_relation(p, "Place Created") for p in places],
               place_roles=["Place Created"] if places else [],
               alternative_titles=[s for s in labels(obj, "Alternate Title", "identified_by") if s != title],
               other_numbers=[dict(kind="Getty image record", number=media["id"])] +
                             [dict(kind="Getty DOR ID", number=v)
                              for v in labels(obj, "Getty DOR ID", "identified_by")],
               bibliography=context.bibliography((v, "", None, None)
                            for v in labels(obj, "Citation (Bibliographic Reference)")))
    return row


def validate(row):
    slug = row["source_id"]
    if (not re.fullmatch("[A-Z0-9]+", slug) or row["id"] != "JPGM-" + slug
            or row["museum_url"] != WEB + "object/" + slug
            or not re.fullmatch(re.escape(COLLECTION) + "object/" + UUID, row["record_url"])
            or row["image_credit"] != CREDIT or row["image_rights"] != CC0
            or not re.fullmatch(re.escape(IIIF) + UUID + re.escape(RESOLUTION), row["image_url"])
            or not any(a["kind"] == "Getty image record" and re.fullmatch(re.escape(MEDIA) + UUID, a["number"])
                       for a in row["other_numbers"])):
        raise ValueError("Invalid Getty source or image attribution")
    if row["measurement_source"] != MEASUREMENT:
        raise ValueError("Unexpected Getty dimension source")
    compare_dimensions(row["measurement_text"], [row[a + "_cm"] for a in AXES])
    profiles = {p["authority"]: p for p in row["maker_profiles"]}
    for maker in row["makers"]:
        p = profiles.get(maker["authority"])
        if (not p or p["name"] != maker["name"] or not p["url"].startswith(WEB + "person/")
                or not re.fullmatch(re.escape(COLLECTION) + "person/" + UUID, p["authority"])):
            raise ValueError("Missing Getty maker record")
