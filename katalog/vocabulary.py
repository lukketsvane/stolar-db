"""Preserve institutional subject headings and explicit vocabulary links.

A label belongs to a particular concept. The same text in different languages
or under different authority IDs is not sufficient to merge concepts.
"""

import re

from .common import clean, many
from .makers import WIKIDATA, identifier

AAT = re.compile(r"https?://vocab\.getty\.edu/(?:page/)?aat/(\d+)/?")
FINNISH = re.compile(r"https?://www\.yso\.fi/onto/(?:koko|mao|yso)/[A-Za-z0-9._-]+")
LOCAL = {
    "VA": re.compile(r"(?:AAT|THES|x)\d+"),
    "RM": re.compile(r"https://id\.rijksmuseum\.nl/\d+"),
    "FI": FINNISH,
}


def add(out, label, kind, *, language=None, authority=None, references=()):
    label = clean(label)
    if not label:
        return
    term = dict(label=label, kind=kind, language=language, authority=clean(authority) or None,
                aat_id=identifier(references, AAT), wikidata_id=identifier(references, WIKIDATA))
    if not any(term[k] for k in ("authority", "aat_id", "wikidata_id")):
        return
    if term not in out:
        out.append(term)


def victoria(record):
    """The V&A's AAT-prefixed keys are local IDs. Do not infer Getty URLs."""
    terms = []
    for field, kind in (("materials", "material"), ("techniques", "technique"),
                        ("styles", "style"), ("categories", "category")):
        for item in record.get(field) or []:
            add(terms, item.get("text"), kind, authority=item.get("id"))
    return terms


def met(record):
    terms = []
    for tag in record.get("tags") or []:
        add(terms, tag.get("term"), "subject", references=[tag.get("AAT_URL"), tag.get("Wikidata_URL")])
    return terms


def rijks(record):
    """Read multilingual Linked Art notations on objects, materials and techniques."""
    terms = []

    def labels(items, kind):
        for item in items:
            links = [other.get("id") for other in item.get("equivalent", [])]
            for term in many(item.get("notation")):
                if isinstance(term, dict):
                    add(terms, term.get("@value"), kind, language=term.get("@language"),
                        authority=item.get("id"), references=links)
                elif isinstance(term, str):
                    add(terms, term, kind, authority=item.get("id"), references=links)

    labels(record.get("classified_as", []), "object_type")
    labels(record.get("made_of", []), "material")
    production = record.get("produced_by") or {}
    for event in [production, *production.get("part", [])]:
        labels(event.get("technique", []), "technique")
    return terms


def finnish(root):
    """Use the subject vocabulary only. Other LIDO concept IDs include licences."""
    terms = []
    for subject in root.findall(".//subjectConcept"):
        ids = {clean(n.text) for n in subject.findall("conceptID") if FINNISH.fullmatch(clean(n.text))}
        if len(ids) != 1:
            continue
        authority = ids.pop()
        for label in subject.findall("term"):
            add(terms, label.text, "subject", language=label.get("lang"), authority=authority)
    return terms


def validate(row):
    """Detect copied terms from another source and orphaned identifiers."""
    seen = set()
    for term in row["term_links"]:
        key = tuple(sorted(term.items()))
        authority = term["authority"]
        if (key in seen or clean(term["label"]) != term["label"]
                or not (authority or term["aat_id"] or term["wikidata_id"])):
            raise ValueError("Invalid vocabulary entry on " + row["id"])
        if authority:
            pattern = LOCAL.get(row["museum"])
            if not pattern or not pattern.fullmatch(authority):
                raise ValueError("Unexpected vocabulary ID on " + row["id"])
        if row["museum"] not in {"MET", "RM"} and (term["aat_id"] or term["wikidata_id"]):
            raise ValueError("Unconfirmed external vocabulary ID on " + row["id"])
        if row["museum"] == "MET" and term["label"] not in row["keywords"]:
            raise ValueError("Unlinked subject on " + row["id"])
        seen.add(key)
