"""Short museum records of inscriptions, signatures, labels and older numbers."""

import re
from functools import lru_cache

from .common import FACTS, by_id, clean, read_rows
from .lido import values

FIELDS = {
    "AIC": ("inscriptions",),
    "VA": ("marksAndInscriptions",),
    "FI": ("inscriptionDescription",),
    "MKG": ("inscriptionDescription",),
    "MNF": ("legacy_inventory_number",),
    "CH": ("notes.Inscribed", "notes.Markings"),
    "CMA": ("inscriptions.inscription",),
    "MIA": ("inscription", "markings", "signed"),
}
IDENTITY = ("id", "museum", "source_id", "accession", "record_modified")
MAX_LENGTH = {"text": 180, "kind": 68, "location": 108, "method": 68, "language": 48, "note": 84}
INVALID = re.compile(r"<[/!a-zA-Z][^>]*>|https?://|[\x00-\x1f\x7f]")


def short(value, limit):
    s = clean(value)
    if not s or len(s) > limit or INVALID.search(s) or not any(ch.isalnum() for ch in s):
        return None
    return s


def entry(field, index, text, **terms):
    """Skip overlong entries intact. A cut-off signature or part number could be misleading."""
    if terms.keys() - MAX_LENGTH.keys():
        raise ValueError("Unknown inscription term")
    limit = 112 if field in ("marksAndInscriptions", "inscriptionDescription", "legacy_inventory_number") else 180
    text = short(text, limit)
    if not text:
        return None
    result = dict(source_field=field, source_position=index, text=text)
    for name, length in MAX_LENGTH.items():
        if name == "text":
            continue
        value = short(terms.get(name), length)
        result[name] = value if value != text else None
    # Some notes simply repeat a semicolon-delimited list of the other terms.
    if result["note"]:
        parts = {s.strip() for s in result["note"].split(";")}
        if parts.issubset({result[k] for k in MAX_LENGTH if k != "note"}):
            result["note"] = None
    return result


def finnish(root):
    """Read a single LIDO inscriptions element at a time so locations cannot cross entries."""
    keys = {"merkintä": "text", "sisältö": "text", "merkinnän sijainti": "location", "sijainti": "location",
            "merkintätekniikka": "method", "merkinnän kieli": "language", "merkinnän tyyppi": "kind",
            "merkinnän kuvailu": "note", "": "text"}
    for i, inscription in enumerate(root.findall(".//inscriptions")):
        fields = {}
        for item in inscription.findall("inscriptionDescription"):
            key = keys.get(clean(item.get("type")).casefold())
            if key:
                terms = values(item, "descriptiveNoteValue")
                if terms:
                    fields.setdefault(key, []).extend(terms)
        if "text" in fields:
            yield entry("inscriptionDescription", i, **{
                key: " / ".join(dict.fromkeys(parts)) for key, parts in fields.items()})


def victoria(raw):
    for i, item in enumerate(raw["marksAndInscriptions"]):
        yield entry("marksAndInscriptions", i, item.get("content"), kind=item.get("type"),
                    method=item.get("method"), location=item.get("position"),
                    language=item.get("language"), note=item.get("note"))


def mobilier(raw):
    for i, line in enumerate((raw.get("legacy_inventory_number") or "").splitlines()):
        yield entry("legacy_inventory_number", i, re.sub(r"^\s*[-•]\s+", "", line))


def cleveland(raw):
    for i, item in enumerate(raw.get("inscriptions") or []):
        yield entry("inscriptions.inscription", i, item.get("inscription"))


def cooper(raw):
    for i, item in enumerate(raw.get("notes", [])):
        label = item.get("label")
        if label in ("Inscribed", "Markings"):
            text = clean(item.get("content"))
            # CH-2010-5-1 has both an object mark and a note on a different photograph.
            if text.startswith("Photo of one chair in set ") or text == "Label: text forthcoming":
                continue
            yield entry("notes." + label, i, text)


def minneapolis(raw):
    header = clean(raw.get("inscription"))
    # A heading such as "Label" or "Signature" sometimes describes the following field.
    heading = bool(re.fullmatch(r"(?:inscription|mark(?:ing)?s?|label|stamp|signature|sticker)"
                                r"(?:[, &/]+(?:mark(?:ing)?s?|label|stamp|signature|sticker))*", header, re.I))
    if not heading:
        yield entry("inscription", 0, header)
    for name in ("markings", "signed"):
        yield entry(name, 0, raw.get(name), kind=header if heading else None)


def evidence(row, items):
    distinct, seen = [], set()
    for item in items:
        if not item:
            continue
        key = tuple(item[k] for k in MAX_LENGTH)
        if key not in seen:
            distinct.append(item)
            seen.add(key)
    return {**{k: row[k] for k in IDENTITY}, "marks": distinct}


@lru_cache(maxsize=1)
def index(directory=FACTS):
    return by_id(read_rows(directory / "mark_evidence.jsonl.gz"))


def for_chair(row, lookup=None):
    source = (index() if lookup is None else lookup).get(row["id"])
    if source is None:
        return []
    if any(row[k] != source[k] for k in IDENTITY) or not source["marks"]:
        raise ValueError("Unmatched mark evidence for " + row["id"])
    seen = set()
    for item in source["marks"]:
        field, position = item["source_field"], item["source_position"]
        terms = {k: item[k] for k in MAX_LENGTH}
        if (field not in FIELDS.get(row["museum"], ()) or type(position) is not int or position < 0
                or (field, position) in seen or item != entry(field, position, **terms)):
            raise ValueError("Invalid mark evidence for " + row["id"])
        seen.add((field, position))
    if evidence(row, source["marks"]) != source:
        raise ValueError("Repeated or unexpected mark evidence for " + row["id"])
    return source["marks"]
