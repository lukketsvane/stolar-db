"""Object associations, use places and bibliographic references.

These relationships are catalogue evidence about the object. A prior owner,
user, subject, historic event or stylistic influence is never a maker here.
"""
import re
from urllib.parse import urlsplit

from .common import clean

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
RIJKS_LIBRARY = re.compile(r"https://library\.rijksmuseum\.nl/cgi-bin/koha/opac-detail\.pl\?biblionumber=(\d+)")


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


def finnish_references(root):
    """Take publication entries only, leaving collection and use notes out."""
    result = []
    for item in root.findall(".//relatedWorkSet"):
        roles = {clean(t.text).casefold() for t in item.findall("relatedWorkRelType/term")}
        if len(roles) != 1 or not roles <= {"julkaisu", "kirjallisuus"}:
            continue
        for line in item.findall("relatedWork/displayObject"):
            if line.get("label") in (None, "julkaisu", "lähdeviite"):
                result.append((text(line.text), "", None, None))
    return bibliography(result)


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
    if RIJKS_LIBRARY.fullmatch(raw):
        return raw
    parts = urlsplit(raw)
    if (parts.scheme not in {"http", "https"} or parts.netloc not in PUBLICATIONS
            or re.search(r"[\s\\<>]", raw)):
        return None
    return parts._replace(scheme="https").geturl()


def free_reference(raw):
    """Separate a V&A catalogue heading from any objects described below it."""
    lines = [s for line in (raw or "").splitlines() if (s := text(line))]
    if not lines:
        return ""
    first = lines.pop(0)
    if re.fullmatch(r"(?:See (?:also|illustration in)|Illustrated in|Reference)\s*:?", first, re.I):
        first = lines.pop(0) if lines else ""
    # Some headings wrap before the place, year, page or publication number.
    while lines and re.match(r"^(?:\((?:[A-Z]|\d{4})|ISBN\b|pp?\.\s*\d|plate\s+\d)", lines[0], re.I):
        first = clean(first + " " + lines.pop(0))
    first = re.sub(r"^(?:From|Illustrated in|See illustration in):\s*", "", first, flags=re.I)
    first = re.split(r"(?<=\.)\s+(?:The author |In fact |This chair |It is |The chair |Text of catalogue )", first)[0]
    if (not first or len(first) > 300 or first.endswith((":", ","))
            or re.search(r"(?:https?://|www\.)", first, re.I)
            or re.match(r"^(?:Chair[,;.]|Contents of the |The design of |For further information |Literature$"
                        r"|Style of |Pair of lacquered chairs |A set of these chairs |A painting of "
                        r"|Illustrated (?:figure |p\.)|Sale catalogue for "
                        r"|[\d. '‘“]*\d+\.\s*(?:Chair|Large Windsor|Mendelsham)\b)", first, re.I)):
        return ""
    return first


def victoria_references(value):
    """A linked publication and a free citation may refer to two different works."""
    ref = value.get("reference") or {}
    citation = text(ref.get("text"))
    detail = text(value.get("details"))
    if len(detail) > 70 or re.search(r"(?:This object|https?://|www\.)", detail, re.I):
        detail = ""
    if citation:
        yield citation, detail, None, clean(ref.get("id")) or None
    free = free_reference(value.get("free"))
    if free and free != citation:
        yield free, "" if citation else detail, None, None


def references(museum, source):
    if museum == "CMA":
        values = ((text(value.get("citation")), text(value.get("page_number")),
                   citation_url(value.get("url")), None) for value in source.get("citations") or [])
    elif museum == "VA":
        values = (record for value in source.get("bibliographicReferences") or []
                  for record in victoria_references(value))
    else:
        return []
    return bibliography(values)


def bibliography(values):
    """Use one representation for museum citations, keeping distinct page references."""
    entries = []
    for citation, locator, url, authority in values:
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
        book = RIJKS_LIBRARY.fullmatch(ref["url"] or "")
        if book and (row["museum"] != "RM" or ref["authority"] != "https://id.rijksmuseum.nl/301" + book[1]):
            raise ValueError("Rijksmuseum library ID mismatch for " + row["id"])
