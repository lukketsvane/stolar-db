"""Resolve explicit Linked Art relationships in Rijksmuseum object records."""

import re

from .common import clean, many, unique
from .sources import notation, person, rm_text, year

BASE = "https://id.rijksmuseum.nl/"
OBJECT_ID = re.compile(r"https://id\.rijksmuseum\.nl/(\d+)")
# The two general publication sets and the image-only filter are not departments.
SKIP_SETS = {"260238", "260251", "260241"}
ROLE = re.compile(r"^([\w ()-]{2,60}):\s")
QUALIFIERS = {
    "300435722": "possibly",
    "300404269": "attributed to",
    "300404274": "workshop of",
}


def named(item, authorities):
    label = notation(item)
    if label:
        return clean(label)
    obj = authorities.get(item.get("id"))
    if not obj:
        return ""
    if obj.get("id") != item["id"] or obj["type"] != item["type"]:
        raise ValueError("Mismatched Rijksmuseum name authority")
    names = [v for v in obj.get("identified_by", []) if v.get("type") == "Name"]
    return clean(rm_text(names, "404670") or rm_text(names))


def links(obj, authorities):
    """Use the actual relation, including the direction-neutral source labels."""
    linked = []
    targets = [(item, "Part of") for item in obj.get("part_of", [])]
    for relation in obj.get("attributed_by", []):
        if not any(v["id"].endswith("/300444120") for v in relation.get("classified_as", [])):
            continue
        role = clean(rm_text(relation.get("identified_by", []))) or None
        targets.extend((item, role) for item in relation.get("assigned", []))
    for item, role in targets:
        url = item.get("id", "")
        match = OBJECT_ID.fullmatch(url)
        if not match or item.get("type") != "HumanMadeObject" or url == obj["id"]:
            continue
        target = authorities.get(url, {})
        if target and (target.get("id") != url or target.get("type") != "HumanMadeObject"):
            raise ValueError("Mismatched Rijksmuseum object authority")
        accession = clean(rm_text(target.get("identified_by", []), "312355")) or None
        pages = [a["id"] for document in target.get("subject_of", [])
                 for carrier in document.get("digitally_carried_by", [])
                 for a in carrier.get("access_point", [])
                 if a.get("id", "").startswith("https://www.rijksmuseum.nl/")]
        link = dict(source_id=match[1], accession=accession, relation=role, url=next(iter(pages), url))
        if link not in linked:
            linked.append(link)
    return linked


def contributors(part, authorities):
    statement = clean(rm_text(part.get("referred_to_by", []), "435416"))
    match = ROLE.match(statement)
    role = match[1] if match else None
    for item in part.get("carried_out_by", []):
        yield person(named(item, authorities), role, item.get("id"))
    for assignment in part.get("assigned_by", []):
        if assignment.get("assigned_property") != "carried_out_by":
            continue
        terms = unique(QUALIFIERS.get(v["id"].rsplit("/", 1)[-1])
                       for v in assignment.get("classified_as", []))
        if not terms and "(mentioned on object)" in statement:
            terms = ["mentioned on object"]
        if not terms:
            continue
        for item in assignment.get("assigned", []):
            name = named(item, authorities)
            # A named workshop and its namesake are distinct entities.
            if not name and item.get("type") == "Group" and "workshop of" in terms:
                people = item.get("formed_by", {}).get("influenced_by", [])
                if len(people) == 1:
                    name = named(people[0], authorities)
            if name:
                yield person(name, role, item.get("id"), " ".join(terms))


def locations(part, authorities):
    qualifiers = {}
    for assignment in part.get("assigned_by", []):
        if assignment.get("assigned_property") != "took_place_at":
            continue
        possible = any(t["id"].endswith("/300435722") for t in assignment.get("classified_as", []))
        if possible:
            for item in assignment.get("assigned", []):
                if item.get("id"):
                    qualifiers[item["id"]] = "possibly"
    for item in part.get("took_place_at", []):
        name = named(item, authorities)
        if name:
            authority = item.get("id")
            yield dict(name=name, role="produced_by", authority=authority, qualifier=qualifiers.get(authority))


def enrich(row, obj, authorities):
    """Require a matching object and inventory number before attaching links."""
    if (row["museum"] != "RM" or obj["id"] != BASE + row["source_id"]
            or row["accession"] != clean(rm_text(obj["identified_by"], "312355"))):
        raise ValueError("Wrong Rijksmuseum source: " + row["id"])
    rec = dict(row)
    rec["related_objects"] = links(obj, authorities)
    rec["collections"] = unique(named(s, authorities) for s in obj.get("member_of", [])
                                if s.get("id", "").rsplit("/", 1)[-1] not in SKIP_SETS)
    production = obj.get("produced_by") or {}
    people, places = [], []
    for part in production.get("part", []):
        for creator in contributors(part, authorities):
            if creator["name"] and creator not in people:
                people.append(creator)
        for place in locations(part, authorities):
            if place not in places:
                places.append(place)
    rec["makers"] = people
    rec["place_relations"] = places
    rec["places"] = unique(p["name"] for p in places)
    rec["place_roles"] = ["produced_by"] if places else []
    rec["geographic_terms"] = list(rec["places"])
    dates = []
    for span in many(production.get("timespan")):
        label = clean(rm_text(span.get("identified_by", [])))
        if label:
            event = dict(role="produced_by", label=label, year_from=year(span.get("begin_of_the_begin")),
                         year_to=year(span.get("end_of_the_end")), qualifier=None)
            if event not in dates:
                dates.append(event)
    rec["date_events"] = dates
    return rec
