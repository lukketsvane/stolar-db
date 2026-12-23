"""Object associations, use places and bibliographic references.

These relationships are catalogue evidence about the object. A prior owner,
user, subject, historic event or stylistic influence is never a maker here.
"""
import re
from urllib.parse import urlsplit

from .common import clean, join

VA_FIELDS = {
    "Person": "agent", "Organisations": "agent", "People": "agent",
    "Places": "place", "Events": "event",
}
SI_ROLES = {
    "client", "collector", "commissioned by", "owned by", "retailer",
    "style of", "subject of", "used by",
}
REGIONS = {
    "kunta/kaupunki (Suomi)", "kunta/kaupunki (ulkomainen)", "kunta/kaupunki",
    "aikaisempi kunta/kaupunki", "maa/valtio",
}
PUBLICATIONS = {"archive.org", "www.jstor.org", "www.apollo-magazine.com", "libmma.contentdm.oclc.org"}


def associate(entries, name, kind, role, authority=None):
    label = clean(name)
    if not label or label.casefold() in {"unknown", "unidentified", "unspecified", "unidentified woman or man"}:
        return
    item = dict(name=label, kind=kind, role=clean(role), authority=clean(authority) or None)
    if item not in entries:
        entries.append(item)


def smithsonian(ft, index):
    result = []
    for item in ft.get("name", []):
        if clean(item["label"]).casefold() in SI_ROLES:
            associate(result, item["content"], "agent", item["label"])
    for item in ft.get("place", []):
        if clean(item["label"]).casefold() in {"place collected", "place used"}:
            associate(result, item["content"], "place", item["label"])
    # The museum indexes topics and communities as well as production contexts.
    for value in index.get("culture", []):
        associate(result, value, "culture", "Indexed culture")
    return result


def finnish(root):
    entries = []
    for event in root.findall(".//event"):
        if not any(clean(x.text).casefold() == "käyttö" for x in event.findall("eventType/term")):
            continue
        # Select municipal or coarser headings only. Never copy displayPlace
        # (can contain an address), residents or the full private use history.
        for term in event.findall("eventPlace/place/namePlaceSet/appellationValue"):
            if term.get("label") in REGIONS:
                associate(entries, term.text, "place", "käyttö")
    return entries


def victoria(source):
    entries = []
    for suffix, kind in VA_FIELDS.items():
        for prefix, role in (("associated", "Associated with"), ("content", "Subject")):
            for term in source.get(prefix + suffix) or []:
                associate(entries, term.get("text"), kind, role, term.get("id"))
    return entries


def text(value):
    """Retain short catalogue citations as plain text, including page spans."""
    label = re.sub(r"<(?:br\s*/?|/?(?:div|p|li)(?:\s+[^>]*)?)>", " ", clean(value), flags=re.I)
    return clean(re.sub(r"<[^>]+>", "", label))


def citation_url(value):
    raw = clean(value)
    parts = urlsplit(raw)
    if (parts.scheme not in {"http", "https"} or parts.netloc not in PUBLICATIONS
            or re.search(r"[\s\\<>]", raw)):
        return None
    return parts._replace(scheme="https").geturl()


def references(museum, source):
    if museum == "CMA":
        values = source.get("citations") or []
    elif museum == "VA":
        values = source.get("bibliographicReferences") or []
    else:
        return []
    entries = []
    for value in values:
        if museum == "CMA":
            citation = text(value.get("citation"))
            locator = text(value.get("page_number"))
            url, authority = citation_url(value.get("url")), None
        else:
            ref = value.get("reference") or {}
            citation = join([text(ref.get("text")), text(value.get("free"))], " · ")
            locator = text(value.get("details"))
            url, authority = None, clean(ref.get("id")) or None
        if not citation or len(citation) > 500 or len(locator) > 180:
            continue
        item = dict(citation=citation, locator=locator or None, url=url, authority=authority)
        if item not in entries:
            entries.append(item)
    return entries


def validate(row):
    for field in ("associated_entities", "bibliography"):
        seen = set()
        for value in row[field]:
            key = tuple(sorted(value.items()))
            if key in seen:
                raise ValueError("Repeated " + field + " for " + row["id"])
            seen.add(key)
    for ref in row["bibliography"]:
        if (ref["url"] and citation_url(ref["url"]) != ref["url"]
                or len(ref["citation"]) > 500 or len(ref["locator"] or "") > 180):
            raise ValueError("Invalid reference for " + row["id"])
