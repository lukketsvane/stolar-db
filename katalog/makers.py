"""Museum authority records. Identities are scoped to the source collection.

An object can credit a workshop, attribute work to a named person or relate a
maker to a previous attribution. Preserve those statements on the object.
The shared index only adds information tied to an actual source identifier.
"""

from functools import lru_cache
import re

from .common import FACTS, clean, join, read_rows, unique

WIKIDATA = re.compile(r"https?://(?:www\.)?wikidata\.org/(?:entity|wiki)/(Q[1-9]\d*)/?")
ULAN = re.compile(r"https?://vocab\.getty\.edu/(?:page/)?ulan/(\d+)/?")


def identifier(urls, pattern):
    values = {m[1] for url in urls if (m := pattern.fullmatch(clean(url)))}
    return values.pop() if len(values) == 1 else None


def date_text(label):
    """Retain approximate years, never publish a full day and month."""
    text = clean(label)
    text = re.sub(r"(?<!\d)(\d{4})-\d{2}-\d{2}(?!\d)", r"\1", text)
    text = re.sub(r"(?<!\d)\d{1,2}[./-]\s*\d{1,2}[./-]\s*(\d{4})(?!\d)", r"\1", text)
    text = re.sub(r"\b\d{1,2} (?:January|February|March|April|May|June|July|August|September|"
                  r"October|November|December) (\d{4})\b", r"\1", text, flags=re.I)
    text = re.sub(r"^(?:\d{1,2}/(\d{4})|(\d{4})-\d{2})$", r"\1\2", text)
    same_year = re.fullmatch(r"(\d{4})\s*[-–]\s*\1", text)
    return same_year[1] if same_year else text


def period(first, last):
    a, b = (s if re.search(r"\d{3}", s) else "" for s in map(date_text, (first, last)))
    if not b and "active" in a.casefold():
        return a
    dash = " – " if "-" in a + b else "–"
    return (a + dash + b).strip() if a or b else None


def profile(museum, authority, name, url, *, kind="unknown", dates=None, nationality=None,
            occupation=None, aliases=(), references=()):
    name = clean(name)
    if not name or not clean(authority) or not url.startswith("https://"):
        raise ValueError("Missing maker evidence")
    return dict(
        museum=museum, authority=clean(authority), name=name, kind=kind,
        dates=date_text(dates) or None, nationality=clean(nationality) or None,
        occupation=clean(occupation) or None,
        aliases=[s for s in unique(aliases) if s.casefold() != name.casefold()],
        wikidata_id=identifier(references, WIKIDATA), ulan_id=identifier(references, ULAN),
        url=url,
    )


def victoria(record, kind):
    if kind not in ("person", "organisation"):
        raise ValueError("Unexpected V&A maker type")
    key = record["systemNumber"]
    if not re.fullmatch(r"(?:A|AUTH|C|N)\d+", key):
        raise ValueError("Invalid V&A authority")
    date_fields = ("birthDate", "deathDate") if kind == "person" else ("foundationDate", "dissolutionDate")
    dates = period(*((record.get(k) or {}).get("text") for k in date_fields))
    return profile("VA", key, record.get("displayName") or record.get("naturalName"),
                   f"https://api.vam.ac.uk/v2/{kind}/{key}", kind=kind, dates=dates,
                   nationality=join(record.get("nationality") or []),
                   aliases=[record.get("naturalName"), record.get("mainBody"), *(record.get("altNames") or [])])


NM_CREATOR = re.compile(
    r"https://www\.nasjonalmuseet\.no/samlingen/produsent/([1-9][0-9]*)/(?:[\w'-]|%[0-9A-Fa-f]{2})+"
)


def same_nasjonal_creator(authority, url):
    """Compare museum IDs even when a revised display name changed the slug."""
    linked = NM_CREATOR.fullmatch(authority)
    current = NM_CREATOR.fullmatch(url)
    return bool(linked and current and linked[1] == current[1])


def nasjonal(record, *, authority=None, aliases=()):
    # The museum's schema.org data labels firms as Person too. Do not rely
    # on that field to classify them or to infer an object's maker role.
    url = record["url"]
    # A revised display name can change the final path segment. Keep the
    # object credit as the join key and link to the current profile.
    if authority is None:
        authority = url
    if not same_nasjonal_creator(authority, url):
        raise ValueError("Invalid Nasjonalmuseet authority")
    return profile("NM", authority, record["name"], url, nationality=record.get("nationality"),
                   aliases=aliases,
                   dates=period(record.get("birthDate"), record.get("deathDate")),
                   occupation=record.get("jobTitle"))


def nasjonal_credits(row, source):
    """Add roles from the object header after checking the linked data on the same page."""
    if row["museum"] != "NM" or row["museum_url"] != source["url"]:
        raise ValueError("Mismatched Nasjonalmuseet object")
    credits = []
    for maker in row["makers"]:
        linked = [x for x in source["makers"] if x["authority"] == maker["authority"]
                  and clean(x["name"]) == maker["name"]]
        if not maker["authority"] or len(linked) != 1:
            raise ValueError("Mismatched Nasjonalmuseet contributor")
        label = clean(linked[0]["role"])
        match = re.fullmatch(r"(?:(.+) - )?(antatt(?: (?:u?sikker))?|usikker)", label)
        role, qualifier = match.groups() if match else (label or None, None)
        credits.append(dict(maker, role=role, qualifier=qualifier))
    return credits


def rijks(record, name):
    url = record["id"]
    if not re.fullmatch(r"https://id\.rijksmuseum\.nl/\d+", url):
        raise ValueError("Invalid Rijksmuseum authority")
    labels = [r["content"] for r in record.get("identified_by", []) if r["type"] == "Name" and r.get("content")]

    def stated(event):
        # Do not manufacture a date from the extremes of a cataloguing interval.
        values = record.get(event, {}).get("timespan", {}).get("identified_by", [])
        return next((v["content"] for v in values if v.get("content")), None)

    person = record["type"] == "Person"
    events = ("born", "died") if person else ("formed_by", "dissolved_by")
    return profile("RM", url, name, url, kind="person" if person else "group",
                   aliases=labels, dates=period(*map(stated, events)),
                   references=[v.get("id") for v in record.get("equivalent", [])])


def met(record, maker):
    """The Met's artist fields describe one contributor, even on multi-maker objects."""
    name = clean(record.get("artistDisplayName"))
    if not name or not maker["authority"]:
        return None
    for entry in record.get("constituents") or []:
        links = [entry.get("constituentWikidata_URL"), entry.get("constituentULAN_URL")]
        key = clean(links[0] or links[1] or entry.get("constituentID"))
        if maker["authority"] != key or clean(entry["name"]) != maker["name"]:
            continue
        if not re.search(r"(?:^|\W)" + re.escape(name) + r"$", maker["name"], re.I):
            continue
        for field, pattern in (("artistWikidata_URL", WIKIDATA), ("artistULAN_URL", ULAN)):
            ref = record.get(field)
            if ref and identifier([ref], pattern) != identifier(links, pattern):
                return None
        # Use display text to retain "active", "attributed" and uncertain
        # year ranges. Machine indexing bounds can be misleading here.
        url = "https://collectionapi.metmuseum.org/public/collection/v1/objects/" + str(record["objectID"])
        return profile("MET", key, name, url, dates=record.get("artistDisplayBio"),
                       nationality=record.get("artistNationality"),
                       aliases=[record.get("artistAlphaSort")], references=links)
    return None


def met_contributions(record, bulk, *, metadata_only=False):
    """Join the Met's constituent list to its Open Access artist columns.

    A bulk row stores the fields for several contributors in parallel, with
    empty positions. The API can list them in a different order. Never assume
    that the first artist or even the first maker is the same in both sources.
    """
    key = clean(record["objectID"])
    if (not key.isdecimal() or (not metadata_only and
            (not record["isPublicDomain"] or bulk["Is Public Domain"] != "True"))
            or key != clean(bulk["Object ID"]) or record["accessionNumber"] != bulk["Object Number"]):
        raise ValueError("Met contributor source mismatch")
    entries = record.get("constituents") or []
    if not entries:
        return []
    fields = ("Role", "Prefix", "Display Name", "Suffix", "Display Bio", "Alpha Sort",
              "Nationality", "Wikidata URL", "ULAN URL")
    columns = {f: [clean(v) for v in (bulk["Artist " + f] or "").split("|")] for f in fields}
    if any(len(v) != len(entries) for v in columns.values()):
        raise ValueError("Misaligned artist fields on Met object " + key)
    lookup = {}
    for values in zip(*columns.values(), strict=True):
        item = dict(zip(fields, values, strict=True))
        credit = clean(item["Prefix"] + " " + item["Display Name"])
        signature = (credit, item["Role"], item["Wikidata URL"], item["ULAN URL"])
        if not item["Display Name"] or signature in lookup:
            raise ValueError("Ambiguous contributor on Met object " + key)
        lookup[signature] = item

    contributions = []
    for entry in entries:
        signature = tuple(clean(entry.get(f)) for f in
                          ("name", "role", "constituentWikidata_URL", "constituentULAN_URL"))
        item = lookup.pop(signature, None)
        if item is None:
            raise ValueError("Unmatched contributor on Met object " + key)
        credit, role, wikidata, ulan = signature
        authority = wikidata or ulan or clean(entry.get("constituentID"))
        maker = dict(name=item["Display Name"], role=role or None,
                     qualifier=item["Prefix"] or None, authority=authority or None)
        url = "https://collectionapi.metmuseum.org/public/collection/v1/objects/" + key
        bio = profile("MET", authority, maker["name"], url, dates=item["Display Bio"],
                      nationality=item["Nationality"], aliases=[item["Alpha Sort"]],
                      references=[wikidata, ulan]) if authority else None
        suffix = item["Suffix"]
        if suffix:
            credit += ("" if suffix.startswith((",", "'", "’")) else " ") + suffix
        contributions.append((maker, bio, credit))
    return contributions


def cleveland(creator, record_url):
    label = clean(creator["origin"]).removeprefix("(").removesuffix(")")
    # The source gives one label with an origin and optional qualified dates.
    location, separator, dates = label.rpartition(", ")
    if not separator or not re.search(r"\d", dates):
        location, dates = label, None
    return profile("CMA", creator["id"], creator["name"], record_url, dates=dates, nationality=location,
                   aliases=[creator.get("name_in_original_language")])


def index(records):
    out = {}
    for entry in records:
        row = dict(entry)
        key = row.pop("museum"), row["authority"]
        if key in out:
            raise ValueError("Duplicate maker authority " + str(key))
        out[key] = row
    return out


@lru_cache(maxsize=1)
def profiles(directory=FACTS):
    return index(read_rows(directory / "maker_profiles.jsonl.gz"))


def for_chair(row, lookup=None):
    lookup = profiles() if lookup is None else lookup
    keys = dict.fromkeys((row["museum"], m["authority"]) for m in row["makers"] if m["authority"])
    return [lookup[k] for k in keys if k in lookup]
