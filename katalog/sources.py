"""Map heterogeneous museum records to attributed factual observations.

Adapters deliberately skip long curatorial texts, biographies and source images.
Dating labels, material descriptions and qualifications stay in the source language.
"""

import re
from datetime import UTC, datetime
from urllib.parse import quote

from . import context, history, vam, vocabulary
from .common import clean, join, many, unique
from .measurements import (cma_dimensions, met_dimensions, nm_dimensions,
                           rm_dimensions, text_dimensions, va_dimensions)

CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
PDM = "https://creativecommons.org/publicdomain/mark/1.0/"


def person(name, role="", authority="", qualifier=""):
    return dict(name=clean(name), role=clean(role) or None, authority=clean(authority) or None,
                qualifier=clean(qualifier) or None)


def qualifier(value):
    """Extract uncertainty without reproducing free-form catalogue essays."""
    match = re.match(r"(probably|possibly|attributed to|perhaps|formerly attributed to|"
                     r"after|presumably|uncertain|unconfirmed|likely|circa)\b|\?", clean(value), re.I)
    return match[0] if match else None


def place_relation(name, role="", authority="", note=""):
    return dict(name=clean(name), role=clean(role) or None, authority=clean(authority) or None,
                qualifier=qualifier(note))


def modified(text):
    match = re.match(r"\d{4}-\d\d-\d\d", clean(text))
    return match[0] if match else None


def year(text):
    # Astronomical signed years as supplied by museums. Do not manufacture
    # a date for an undated object from its acquisition year.
    match = re.match(r"^(-?\d{1,4})(?:$|[.-])", clean(text))
    return (int(match[1]) or None) if match else None


def base(key, museum, source_id, number, title, obj, url, record, image, rights, credit):
    return dict(id=key, museum=museum, source_id=clean(source_id), accession=clean(number),
                title=clean(title) or clean(obj), object_type=clean(obj),
                museum_url=clean(url), record_url=clean(record), image_url=clean(image),
                image_rights=clean(rights), image_credit=clean(credit), collections=[],
                object_rights=None, object_rights_holders=[],
                alternative_titles=[], geographic_terms=[], place_roles=[],
                accession_year=None, object_authorities=[], record_modified=None,
                museum_model_url=None, museum_model_sha256=None, place_relations=[],
                date_events=[], material_authorities=[])


def origin(row, label, start, end, basis, makers, places, materials, medium, *,
           techniques=(), styles=(), keywords=(), culture="", credit="", attribution=""):
    row.update(dating=clean(label), year_from=year(start), year_to=year(end), date_source=clean(basis),
               makers=makers, attribution=clean(attribution) or None, places=unique(places),
               culture=clean(culture) or None, materials=unique(materials), medium=clean(medium) or None,
               techniques=unique(techniques), styles=unique(styles), keywords=unique(keywords),
               credit_line=clean(credit) or None)


def nm_accession_year(label):
    """Read a single explicit acquisition year. Bounds, loans and approximations stay blank."""
    match = re.fullmatch(
        r"(?:(?:gave|kjøpt(?: på auksjon| på verdensutstillingen i paris)?|kjøp|ervervet|"
        r"testamentarisk gave,? innkommet|overført|innlemmet i samlingene),? *)?(\d{4})(?:-\1, gave)?",
        clean(label), flags=re.I)
    return int(match[1]) if match else None


def nm(obj, raw, approved):
    """Reconcile the original catalogue years and reviewed seat height with the museum page."""
    key = raw["Objekt-ID"]
    start, end = raw["Frå år"], raw["Til år"]
    if key == "OK-1995-0136C":
        # The second date belongs to the fabric design.
        start, end = 1905, None
    seat = raw["Setehøgde (cm)"] if approved["sete_ok"] == "1" else None
    return nm_record(obj, key, start, end, "Datering · STOLAR.csv", seat)


def nm_record(obj, key, start, end, basis, seat=None):
    """Read a Norwegian object page using an independently verified inventory number."""
    info, attrs = obj["info"], obj["attrs"]

    def links(label):
        return [x["text"] for x in attrs.get(label, {}).get("links", [])]

    def attr(label):
        return attrs.get(label, {}).get("value", "")

    def text(label):
        return clean(re.sub(r"<[^>]*>", " ", attrs.get(label, {}).get("html", "")))

    if attr("Inventarnr.").casefold() != key.casefold():
        raise ValueError(key)
    images = obj.get("images") or []
    credit = join(images[0].get("photocredit", [])) if images else attr("Foto")
    rec = base(key, "NM", key, attr("Inventarnr."), info.get("name"), join(links("Betegnelse")),
               info["@id"], info["@id"], info.get("image"),
               "https://www.nasjonalmuseet.no/samlingen/", credit or "Nasjonalmuseet")
    people = [person(x["name"], "", x.get("sameAs")) for x in many(info.get("creator"))]
    date = attr("Datering") or info.get("dateCreated")
    origin(rec, date, start, end, basis, people, links("Produksjonssted"),
           links("Materiale"), attr("Teknikk og materiale") or info.get("material"),
           techniques=links("Teknikk") + links("Dekorteknikk"), keywords=links("Emneord"),
           styles=links("Stilperiode"),
           credit=attr("Ervervelse"))
    rec.update(nm_dimensions(attrs, seat))
    rec["alternative_titles"] = unique([text("Alternativ betegnelse"), text("Andre titler")])
    rec["object_rights"] = text("Opphavsrett") or None
    rec["accession_year"] = nm_accession_year(rec["credit_line"])
    rec["collections"] = unique([attr("Eier og samling")])
    rec["keywords"] = unique(rec["keywords"] + links("Klassifikasjon"))
    if rec["places"]:
        rec["place_roles"] = ["Produksjonssted"]
        rec["place_relations"] = [place_relation(name, "Produksjonssted") for name in rec["places"]]
    return rec


def va(obj):
    r = obj["record"]
    key, im = r["systemNumber"], obj.get("images", {})
    refs = [x for x in im.get("_images_meta", []) if not x.get("sensitiveImage")]
    image = "https://framemark.vam.ac.uk/collections/" + refs[0]["assetRef"] + "/full/!800,800/0/default.jpg" if refs else ""
    titles = unique(v["title"] for v in r.get("titles", []))
    rec = base(key, "VA", key, r["accessionNumber"], titles[0] if titles else "", r["objectType"],
               f"https://collections.vam.ac.uk/item/{key}/", f"https://api.vam.ac.uk/v2/object/{key}",
               image, "https://www.vam.ac.uk/info/va-websites-terms-conditions",
               (refs[0].get("copyright") if refs else "") or "Victoria and Albert Museum, London")
    people = []
    for field in ("artistMakerPerson", "artistMakerOrganisations", "artistMakerPeople"):
        for p in r.get(field, []):
            name = p.get("name") or {}
            people.append(person(name.get("text"), p["association"]["text"], name.get("id"),
                                 qualifier(p.get("note"))))
    priority = ["made", "designed and made", "manufactured", "constructed", "assembled",
                "designed", "released", "patented", ""]
    dates = [x for x in r.get("productionDates", []) if x.get("date", {}).get("text") and
             x["association"]["text"].lower() in priority]
    dates.sort(key=lambda x: priority.index(x["association"]["text"].lower()))
    d = dates[0]["date"] if dates else {}
    role = dates[0]["association"]["text"] if dates else ""

    def terms(field):
        return [x["text"] for x in r.get(field, [])]

    origins = [p for p in r["placesOfOrigin"] if p["association"]["text"].lower()
               not in ("restored", "acquired", "sold", "collected", "used", "place used")]
    places = [p["place"]["text"] for p in origins]
    origin(rec, d.get("text"), d.get("earliest"), d.get("latest"), "productionDates " + role,
           people, places, terms("materials"), r.get("materialsAndTechniques"),
           techniques=terms("techniques"), styles=terms("styles"),
           keywords=terms("categories") + titles[1:], credit=r.get("creditLine"))
    rec.update(va_dimensions(r))
    rec["alternative_titles"] = titles[1:]
    rec["place_roles"] = unique(p["association"]["text"] for p in origins)
    rec["place_relations"] = [
        place_relation(p["place"]["text"], p["association"]["text"], p["place"].get("id"), p.get("note"))
        for p in origins]
    rec["geographic_terms"] = unique(p["place"]["text"] for p in r["placesOfOrigin"])
    rec["record_modified"] = modified(r.get("recordModificationDate"))
    rec["date_events"] = [
        dict(label=clean(x["date"]["text"]), role=clean(x["association"]["text"]) or None,
             year_from=year(x["date"].get("earliest")), year_to=year(x["date"].get("latest")),
             qualifier=qualifier(x.get("note"))) for x in dates]
    rec["material_authorities"] = [dict(name=clean(x["text"]), authority=clean(x["id"]))
                                   for x in r.get("materials", []) if x.get("text") and x.get("id")]
    rec["term_links"] = vocabulary.victoria(r)
    return vam.enrich(rec, r)


def notation(x):
    terms = many(x.get("notation"))
    for language in ("en", "nl"):
        for item in terms:
            if isinstance(item, dict) and item.get("@language") == language:
                return item.get("@value", "")
    return next((item for item in terms if isinstance(item, str)), "")


def rm_text(rows, code=""):
    options = [x for x in rows if not code or any(y.get("id", "").endswith(code)
                                               for y in x.get("classified_as", []))]
    english = [x for x in options if any(v["id"].endswith("388277") for v in x.get("language", []))]
    return (english or options or [{}])[0].get("content", "")


def rijks(r):
    source_id = r["id"].rsplit("/", 1)[-1]
    key = "RM-" + source_id
    ids = r["identified_by"]
    number = rm_text(ids, "312355")
    title = rm_text([x for x in ids if x["type"] == "Name"])
    types = unique(map(notation, r["classified_as"]))
    subtypes = [t for t in types if t not in ("furniture", "seating furniture", "suite", "chair")]
    obj = (subtypes or (["chair"] if "chair" in types else types) or [""])[0]
    links, images = [], []
    for item in r["subject_of"]:
        for d in item.get("digitally_carried_by", []):
            rights = [x.get("content") for x in d.get("referred_to_by", []) if x.get("content") in (PDM, CC0)]
            for access in d.get("access_point", []):
                url = access.get("id", "")
                if url.startswith("https://iiif.micr.io/") and rights:
                    images.append((url.replace("/full/max/", "/full/800,/"), rights[0]))
                if url.startswith("https://www.rijksmuseum.nl/"):
                    links.append(url)
    image, rights = (images or [("", "")])[0]
    rec = base(key, "RM", source_id, number, title, obj, (links or [r["id"]])[0],
               r["id"], image, rights, "Rijksmuseum, Amsterdam")
    production = r.get("produced_by") or {}
    dates = many(production.get("timespan"))
    start = min((t["begin_of_the_begin"] for t in dates if t.get("begin_of_the_begin")), default=None)
    end = max((t["end_of_the_end"] for t in dates if t.get("end_of_the_end")), default=None)
    makers, places, attribution = [], [], []
    for part in production.get("part", []):
        note = rm_text(part.get("referred_to_by", []), "435416")
        attribution.append(note)
        for maker in part.get("carried_out_by", []):
            makers.append(person(notation(maker), "", maker.get("id")))
        places.extend(map(notation, part.get("took_place_at", [])))
        for place in part.get("took_place_at", []):
            link = place_relation(notation(place), "produced_by", place.get("id"))
            if link["name"] and link not in rec["place_relations"]:
                rec["place_relations"].append(link)
    techniques = [notation(item) for kind, item in vocabulary.rijks_production(r) if kind == "technique"]
    materials = [notation(m) for m in r.get("made_of", [])]
    rec["material_authorities"] = [dict(name=clean(notation(x)), authority=clean(x["id"]))
                                   for x in r.get("made_of", []) if notation(x) and x.get("id")]
    origin(rec, join([rm_text(d.get("identified_by", [])) for d in dates], " / "),
           start, end, "produced_by · timespan", makers, places, materials, join(materials),
           techniques=techniques, keywords=types, credit=rm_text(r.get("referred_to_by", []), "026687"),
           attribution=join(attribution, " | "))
    rec.update(rm_dimensions(r, notation))
    rec["object_authorities"] = unique(x["id"].replace("http://hdl.handle.net/", "https://hdl.handle.net/")
                                       for x in r.get("equivalent", []) if x.get("id", "").startswith(
                                           ("http://hdl.handle.net/", "https://")))
    rec["alternative_titles"] = unique(x["content"] for x in ids if x["type"] == "Name"
                                        and x.get("content") and x["content"] != title)
    if rec["places"]:
        rec["place_roles"] = ["produced_by"]
    rec["term_links"] = vocabulary.rijks(r)
    return rec


def met(r, bulk, *, metadata_only=False):
    """Join Open Access facts. Only the original public-domain path can return media."""
    from .makers import met_contributions

    code = str(r["objectID"])
    key = "MET-" + code
    if not metadata_only and not r.get("isPublicDomain"):
        raise ValueError(key)
    image = ("", "", "") if metadata_only else (r.get("primaryImageSmall"), CC0,
                                               "The Metropolitan Museum of Art, New York")
    rec = base(key, "MET", code, r["accessionNumber"], r["title"], r["objectName"], r["objectURL"],
               "https://collectionapi.metmuseum.org/public/collection/v1/objects/" + code,
               *image)
    credits = met_contributions(r, bulk, metadata_only=metadata_only)
    makers = [maker for maker, _, _ in credits]
    if bulk["Object Number"] != r["accessionNumber"] or (not metadata_only and bulk["Is Public Domain"] != "True"):
        raise ValueError("Met accession/rights mismatch: " + code)
    if not metadata_only:
        rec["object_rights"] = "Public Domain"
    # The bulk export can include several alternatives while the API exposes
    # a single place. Retain both and never combine alternatives into one address.
    place = []
    geo = ("city", "state", "county", "country", "region", "subregion", "locale", "locus", "excavation")
    role = clean(r.get("geographyType"))
    roles = clean(bulk.get("Geography Type")).split("|")
    for k in geo:
        for i, name in enumerate(clean(bulk.get(k.title())).split("|")):
            if not name.strip():
                continue
            association = roles[i] if i < len(roles) else ""
            link = place_relation(name, association)
            if link not in rec["place_relations"]:
                rec["place_relations"].append(link)
        if r.get(k):
            link = place_relation(r[k], role)
            if link not in rec["place_relations"]:
                rec["place_relations"].append(link)
    place = unique(x["name"] for x in rec["place_relations"])
    origin(rec, r.get("objectDate"), r.get("objectBeginDate"), r.get("objectEndDate"),
           "objectDate", makers, place, [], r.get("medium"), culture=r.get("culture") or bulk.get("Culture"),
           styles=[r.get("period"), r.get("dynasty")], keywords=[r.get("department"), r.get("classification")],
           credit=r.get("creditLine"), attribution=join([line for _, _, line in credits], " | ") or join(
               [r.get("artistPrefix"), r.get("artistDisplayName"), r.get("artistSuffix")], " "))
    rec.update(met_dimensions(r))
    rec["collections"] = unique([r.get("department")])
    rec["object_authorities"] = unique([(r.get("objectWikidata_URL") or "").replace(
        "http://www.wikidata.org/", "https://www.wikidata.org/")])
    rec["place_roles"] = unique([role] + roles)
    rec["accession_year"] = year(r.get("accessionYear"))
    rec["geographic_terms"] = list(place)
    rec["record_modified"] = modified(r.get("metadataDate"))
    rec["term_links"] = vocabulary.met(r)
    rec["keywords"] = unique(rec["keywords"] + [x.get("term") for x in r.get("tags") or []]
                             + clean(bulk.get("Tags")).split("|"))
    return rec


def cleveland(r, *, metadata_only=False):
    code = str(r["id"])
    key = "CMA-" + code
    if not metadata_only and r.get("share_license_status") != "CC0":
        raise ValueError(key)
    image = None if metadata_only else r["images"]["web"]["url"]
    rec = base(key, "CMA", code, r["accession_number"], r["title"], r["title"], r["url"],
               "https://openaccess-api.clevelandart.org/api/artworks/" + code,
               image, CC0 if image else None, "Cleveland Museum of Art" if image else None)
    if metadata_only:
        makers = [person(p["name"], p.get("role"), p.get("id"), p.get("qualifier")) for p in r["creators"]]
    else:
        makers = [person(p["name"], join([p["qualifier"], p["role"]], " "), p.get("id")) for p in r["creators"]]
    origin(rec, r.get("creation_date"), r.get("creation_date_earliest"), r.get("creation_date_latest"),
           "creation_date", makers, [], [], r.get("technique"), culture=join(many(r.get("culture"))),
           keywords=[r["type"]], credit=r.get("creditline"))
    rec.update(cma_dimensions(r))
    if metadata_only:
        return rec
    rec["object_rights"] = clean(r.get("copyright")) or None
    rec["collections"] = unique([r.get("department"), r.get("collection")])
    rec["other_numbers"] = [dict(number=n, kind="Former accession number")
                            for n in unique(r.get("former_accession_numbers")) if n != rec["accession"]]
    rec["bibliography"] = context.references("CMA", r)
    rec["history_events"] = history.cleveland(r)
    rec["accession_year"] = year(r.get("accession_date"))
    rec["record_modified"] = modified(r.get("updated_at"))
    mobile = (r.get("models") or {}).get("mobile")
    if mobile:
        rec["museum_model_url"] = mobile["url"]
        rec["museum_model_sha256"] = mobile["sha256"]
    rec["alternative_titles"] = unique(
        x if isinstance(x, str) else x.get("title") for x in many(r.get("alternate_titles")))
    return rec


def date_label(text):
    """Use the years in the published label. Preserve circa/early/late in that label."""
    bound = re.search(r"\b(before|pre|by|after|post)[-\s]+([12]\d{3})\b", text, re.I)
    if bound:
        value = int(bound[2])
        direction = bound[1].lower()
        if direction == "by":
            return None, value
        if direction in {"pre", "before"}:
            return None, value - 1
        return value + 1, None
    decade = re.search(r"\b([12]\d{2}0)['’]?s\b", text, re.I)
    if decade:
        return int(decade[1]), int(decade[1]) + 9
    match = re.search(r"\b([12]\d{3})(?:\s*[-–—]\s*(\d{4}|\d{2}))?\b", text)
    if match:
        start = int(match[1])
        end = match[2]
        if end and len(end) == 2:
            end = int(match[1][:2] + end)
            if end < start:
                end += 100
        return start, int(end) if end else start
    centuries = [int(x) for x in re.findall(r"\b(\d\d)(?:th|st|nd|rd)\b", text, re.I)]
    if centuries:
        return (min(centuries) - 1) * 100 + 1, max(centuries) * 100
    return None, None


def smithsonian_number(freetext):
    """Keep the unit's first inventory identifier, including any punctuation."""
    return next((v["content"] for v in freetext.get("identifier", [])
                 if v["label"].lower() in {"id number", "accession number", "object number"}), "")


def smithsonian_dimensions(text, basis="Smithsonian · physicalDescription"):
    """Read repeated metric units while preserving the exact museum caption."""
    converted = re.sub(r"(?<=\d)\s*cm\s*(?=[×x])", " ", text, flags=re.I)
    return text_dimensions(converted, basis) | {"measurement_text": text or None}


def smithsonian(obj, *, metadata_only=False):
    ft = obj["content"]["freetext"]
    ds = obj["content"]["descriptiveNonRepeating"]
    unit = ds["unit_code"].upper()
    code = "CH" if unit == "CHNDM" else unit
    source_id = ds["record_ID"]
    key = code + "-" + source_id.split("_", 1)[-1]
    media = [] if metadata_only else [v for v in ds.get("online_media", {}).get("media", []) if v["type"] == "Images"
             and v.get("usage", {}).get("access") == "CC0"
             and v["content"].startswith("https://ids.si.edu/ids/deliveryService?id=")]
    if metadata_only:
        if ds.get("metadata_usage", {}).get("access") != "CC0":
            return None
        image, rights, credit = "", "", ""
    elif not media:
        return None
    else:
        image, rights, credit = media[0]["content"] + "&max=950", CC0, ds["data_source"]

    def labels(field, *names):
        return [v["content"] for v in ft.get(field, []) if not names or v["label"].lower() in names]

    if code == "CH" and "Product Design and Decorative Arts Department" not in labels("setName"):
        return None
    obj_type = join(labels("objectType", "object name")) or join(labels("objectType", "type"))
    if not re.search("chair|stool|tabouret|sgabello|fauteuil|berg.re|throne", obj_type, re.I):
        return None
    number = smithsonian_number(ft)
    guid = ds["guid"].replace("http://n2t.net", "https://n2t.net")
    link = ds.get("record_link") or "https://www.si.edu/object/" + quote(source_id)
    rec = base(key, code, source_id, number, obj["title"], obj_type, link.replace("http://", "https://"),
               guid, image, rights, credit)
    people = [person(a["content"], a["label"]) for a in ft.get("name", []) if
              re.fullmatch(r"manufacturer|manufactured by|created by|designed by|designer|artist|"
                           r"attributed to|maker|made by|after|producer", clean(a["label"]), re.I)]
    dates = labels("date", "date", "date made", "date created", "date designed")
    date = clean((dates or [""])[0])
    materials = labels("physicalDescription", "medium", "physical description", "materials", "material")
    origins = [x for x in ft.get("place", []) if x["label"].lower() in {
        "made in", "place made", "place of manufacture", "designed in", "place of origin"}]
    place = [x["content"] for x in origins]
    origin(rec, date, *date_label(date), "Smithsonian · freetext.date", people, place,
           materials if code != "CH" else [], join(materials), keywords=labels("topic"),
           credit=join(labels("creditLine")))
    text = join(labels("physicalDescription", "measurements", "dimensions"), " | ")
    rec.update(smithsonian_dimensions(text))
    rec["collections"] = unique(labels("setName"))
    rec["object_rights"] = join(labels("objectRights"), " · ") or None
    rec["object_authorities"] = unique([source_id, guid, *labels("identifier", "catalog number")])
    rec["attribution"] = join([a["label"] + " " + a["content"] for a in ft.get("name", [])
                               if a["label"].casefold() in {"style of", "possibly", "attributed to"}], " | ") or None
    rec["geographic_terms"] = unique(labels("place"))
    rec["place_roles"] = unique(v["label"] for v in origins)
    rec["place_relations"] = [place_relation(v["content"], v["label"]) for v in origins]
    index = obj["content"].get("indexedStructured", {})
    rec["associated_entities"] = context.smithsonian(ft, index)
    rec["keywords"] = unique([*rec["keywords"], *index.get("object_type", []), *index.get("topic", [])])
    rec["other_numbers"] = [
        dict(number=clean(entry["content"]), kind=clean(entry["label"]) or None)
        for entry in ft.get("identifier", []) if clean(entry["content"]) not in ("", number)
    ]
    if type(obj.get("lastTimeUpdated")) is int:
        rec["record_modified"] = datetime.fromtimestamp(obj["lastTimeUpdated"], UTC).date().isoformat()
    return rec


def finna(r, *, full_record=None, material_review=None, metadata_only=False):
    """Read Finna facts. The metadata path can't supply a reference photograph."""
    from . import lido
    from .measurements import finna_dimensions

    raw = r["rawData"]
    source_id = r["id"]
    key = "FI-" + re.sub(r"[^A-Za-z0-9_.-]", "-", source_id)
    institution = join(i["value"] for i in r.get("institutions", []))
    image = licence = credit = ""
    if not metadata_only:
        img = r["imagesExtended"][0]
        rights = img["rights"]
        licence = {"CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/",
                   "CC0 1.0": CC0, "CC0": CC0, "Public Domain Mark": PDM}.get(rights.get("copyright"))
        if not licence:
            return None
        image = img["url"]
        holders = unique(x.get("name") for x in rights.get("rightsHolders", []))
        credit = join(holders + [institution] + r.get("collections", []), " · ")
    title = join(r.get("title", "").split(";"), " · ")
    rec = base(key, "FI", source_id, raw["identifier"][0], title, title.split(" · ")[0],
               "https://www.finna.fi/Record/" + quote(source_id, safe=":"),
               "https://api.finna.fi/v1/record?id=" + quote(source_id, safe=":"),
               image, licence, credit)
    rec["institution"] = institution
    mats = unique(vocabulary.material_label(m) for m in raw.get("material", []))
    medium, design = join(mats), None
    if material_review is not None:
        mats, medium, design = lido.reviewed_facts(r, full_record, material_review)
    dates = re.findall(r"(\d{4})-\d\d-\d\d", raw.get("creation_daterange") or "")
    if design:
        dates = [design, design]
    if len(dates) != 2:
        return None
    eras = unique(raw.get("era", []))
    date = next((x for x in eras if x.startswith("valmistusaika")), (eras or [""])[0])
    people = []
    for a in raw.get("author", []):
        name, _, role = clean(a).rpartition(", ")
        if name and role.casefold() in {"valmistaja", "suunnittelija", "tekijä", "muotoilija",
                                       "valmistuttaja", "valmistaja varma", "valmistaja aikaisemmin attribuoitu"}:
            people.append(person(name, role))
    for name in raw.get("manufacturer_str_mv", []):
        if not any(name == p["name"] for p in people):
            people.append(person(name, "valmistaja"))
    # Finna's geographic index also includes places of use and acquisition.
    places = [re.sub(r"^v?almistuspaikka\s+", "", s, flags=re.I)
              for s in raw.get("geographic", []) if re.match(r"^v?almistuspaikka\s+", s, re.I)]
    basis = "Finna · LIDO suunnittelu" if design else "Finna · creation_daterange"
    origin(rec, design or date, dates[0], dates[1], basis, people, places, mats,
           medium, keywords=[kw for row in r.get("subjects", []) for kw in many(row)],
           credit=join(r.get("collections", [])))
    rec.update(finna_dimensions(r.get("measurements", [])))
    rec["collections"] = unique(r.get("collections", []))
    rec["geographic_terms"] = unique(raw.get("geographic", []))
    if rec["places"]:
        rec["place_roles"] = ["valmistuspaikka"]
        rec["place_relations"] = [place_relation(name, "valmistuspaikka") for name in rec["places"]]
    if full_record is not None:
        rec = lido.enrich(rec, full_record)
        if design and [(e["role"], e["year_from"], e["year_to"]) for e in rec["date_events"]] != [
                ("suunnittelu", int(design), int(design))]:
            raise ValueError("Inconsistent design dates")
    return rec
