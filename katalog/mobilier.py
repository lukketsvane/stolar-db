"""Mobilier national collection records with explicitly open photographs."""

import re
from urllib.parse import quote, unquote

from . import context, makers, vocabulary
from .common import clean, join
from .measurements import AXES, NUM, converted, finish
from .sources import base, origin, person, year

SITE = "https://collection.mobilier-national.fr"
TERMS = SITE + "/info"
NUMBER = re.compile(r"(GM[TE])-([0-9]+)-([0-9]{3})")
OBJECT = re.compile(r"(?:chaise|fauteuil|bergère|tabouret|cabriolet|pliant)\b", re.I)
UNSUITABLE = re.compile(r"longue|à porteurs|banquette|poupée|canapé|marchepied|paire|repose-pied", re.I)
LABEL = "Dimensions (h × l × L)"
MEASUREMENT = "Mobilier national · h × l × L · seat furniture, third axis as depth"
LICENCE = "Licence Ouverte 2.0"


def inventory(number):
    match = NUMBER.fullmatch(number)
    if not match:
        raise ValueError("Invalid Mobilier national identifier")
    prefix, group, member = match.groups()
    return f"{prefix} {group}" + ("/" + member if member != "000" else "")


def dimensions(item):
    """Require agreement between the three metric fields and their displayed order."""
    label = item["formatted_dimensions"]
    if label["label"] != LABEL:
        raise ValueError("Unexpected Mobilier national axis order")
    triple = re.fullmatch(rf"({NUM}) x ({NUM}) x ({NUM}) cm", label["dimensions"])
    if not triple:
        raise ValueError("Missing explicit Mobilier national metric triple")
    numbers = [converted(n, "cm") for n in triple.groups()]
    measures = [converted(item[k], "m") for k in ("height_or_thickness", "length_or_diameter", "depth_or_width")]
    if None in numbers or numbers != measures:
        raise ValueError("Conflicting Mobilier national measurements")
    return finish(dict(zip(AXES, numbers)), MEASUREMENT, LABEL + " · " + label["dimensions"])


def photo_url(number, image):
    """Check item, credit and licence per photograph, including for objects in sets."""
    path = image.get("path", "")
    if (not NUMBER.fullmatch(number) or not path.lower().startswith(number.lower() + "_")
            or ".." in path or not re.fullmatch(r"[\w .()-]+\.jpg", path, re.I)
            or image.get("has_marking") is not False or image.get("license") != "pub"
            or not clean(image.get("photographer"))):
        raise ValueError("Expected a matching open photograph from Mobilier national")
    return SITE + "/media/xl/" + quote(path[:-4] + "-image(600x_).jpg", safe="()_")


def name(item):
    return join([item.get("first_name"), item.get("last_name")], " ")


def maker_link(authority):
    """Search syntax from the collection. The workshops have a separate ID space."""
    if not re.fullmatch(r"(?:origin-)?[1-9][0-9]*", authority):
        raise ValueError("Bad Mobilier national maker reference")
    field = "production_origin_ids" if authority.startswith("origin-") else "author_ids"
    return SITE + "/recherche?" + field + "%5B%5D=" + authority.removeprefix("origin-")


def profiles(item, authors_index=None):
    for author in item["authors"]:
        key = clean(author["id"])
        dates = clean(author.get("dates")).strip("()")
        # French dates may include a day and a month. Keep the published years.
        dates = re.sub(r"\b[0-9]{1,2}(?:er)? [^\W\d_]+ ([0-9]{4})\b", r"\1", dates)
        aliases = []
        if authors_index is not None:
            match = authors_index[author["id"]]
            if match["id"] != author["id"]:
                raise ValueError("Mismatched Mobilier national author index")
            aliases.append(name(match))
        yield makers.profile("MNF", key, name(author), maker_link(key), dates=dates, aliases=aliases)
    shop = item.get("production_origin")
    if shop:
        key = "origin-" + clean(shop["id"])
        yield makers.profile("MNF", key, shop["name"], maker_link(key), kind="organisation")


def terms(item):
    result = []
    for field, kind in (("product_types", "object_type"), ("materials", "material"), ("style", "style")):
        values = item[field] or []
        if isinstance(values, dict):
            values = [values]
        for value in values:
            # Each filter has its own independent numbering.
            vocabulary.add(result, value["name"], kind, language="fr",
                           authority=kind + "-" + clean(value["id"]))
    return result


def bibliography(text):
    """Retain published references and their page or plate details."""
    lines = []
    for raw in (text or "").splitlines():
        line = re.sub(r"^[-–•]\s*(?:Réf\.\s*)?", "", context.text(raw))
        if (not line or re.match(r"^Dossier d['’](?:œ|oe)uvre\b", line, re.I)
                or re.search(r"(?:,\s*\?\s*,|https?://|www\.)", line)):
            continue
        if lines and lines[-1].endswith(",") and line.startswith("Paris "):
            lines[-1] += " " + line
        else:
            lines.append(line)
    references = []
    for line in lines:
        if line.endswith(",") or not re.search(r"\b(?:1[6789]|20)\d{2}\b|\bpl\.\s*\d", line):
            continue
        if len(line) > 500 and line.count(" ; ") > 12:
            # Abbreviate the long list of contributors to the Élysée catalogue.
            line = re.sub(r"^([^;]+) ; .+?, (Le Palais de l'Élysée\b)", r"\1 et al., \2", line)
        match = re.search(r"(?:,\s*|\s+)((?:pp?|pl)\.\s*\d.{0,160})$", line, re.I)
        citation, detail = (line[:match.start()], match[1]) if match else (line, "")
        references.append((citation, detail, None, None))
    return context.bibliography(references)


def conception(item):
    """Preserve a separate design date. Never equate it to the production interval."""
    text = clean(item.get("conception_year_as_text"))
    if not text:
        return []
    match = re.fullmatch(r"(?:(vers|entre|en) )?(\d{4})(?:\s*-\s*(\d{4}))?", text, re.I)
    low, high, qualifier = None, None, None
    if match:
        qualifier, low, end = match.groups()
        low, high = int(low), int(end or low)
        if low > high or (item.get("conception_year") and int(item["conception_year"]) != low):
            raise ValueError("Inconsistent conception date")
    return [dict(role="conception", label=text, year_from=low, year_to=high, qualifier=qualifier)]


def record(item):
    number, obj, pic = item["inventory_id"], clean(item["denomination"]), item["image"]
    if not OBJECT.match(obj) or UNSUITABLE.search(obj):
        raise ValueError("Expected an individual seat")
    if inventory(number) != item["formatted_inventory_id"]:
        raise ValueError("Conflicting Mobilier national accession")
    image = photo_url(number, pic)
    if image != item["image_url"]:
        raise ValueError("Mismatched Mobilier national image URL")
    credit = join([pic.get("photographer"), "Mobilier national", pic.get("update_date"),
                   LICENCE], " · ")
    row = base("MNF-" + number, "MNF", number, item["formatted_inventory_id"], item["title_or_designation"],
               obj, SITE + "/objet/" + number, SITE + "/api/product/" + number, image, TERMS, credit)
    authors = [person(a["name"], "Origine de production" if a["authority"].startswith("origin-") else "Auteur",
                      a["authority"]) for a in profiles(item)]
    materials = [v for v in item["materials"] if clean(v["name"])]
    mode = item.get("acquisition_mode") or {}
    if isinstance(mode, list):
        if mode:
            raise ValueError("Ambiguous acquisition mode")
        mode = {}
    style = item.get("style") or {}
    label = clean(item["period_name"])
    first, last = item["period_start_year"], item["period_end_year"]
    if not label or not first or not last or first > last:
        raise ValueError("Incomplete production period")
    origin(row, label, first, last, "Mobilier national · period_name and object period bounds", authors,
           [], [m["name"] for m in materials],
           join([m.get("mapping_key") or m["name"] for m in materials if m.get("is_leaf")], ", "),
           styles=[style.get("name")], keywords=[v.get("name") for v in item["product_types"]],
           credit=join([mode.get("name"), item.get("acquisition_date")], " · "))
    row.update(dimensions(item))
    row.update(date_events=conception(item), image_sha256=item["image_sha256"],
               bibliography=bibliography(item.get("bibliography")),
               accession_year=year(item.get("acquisition_date")), term_links=terms(item),
               material_authorities=[dict(name=clean(m["name"]), authority=clean(m["id"])) for m in materials],
               other_numbers=[dict(number=clean(item["id"]), kind="Mobilier national record ID"),
                              dict(number=clean(pic["zetcom_image_id"]), kind="Mobilier national image ID")])
    return row


def validate(row):
    number = row["source_id"]
    if (row["id"] != "MNF-" + number or row["accession"] != inventory(number)
            or row["museum_url"] != SITE + "/objet/" + number
            or row["record_url"] != SITE + "/api/product/" + number):
        raise ValueError("Mismatched Mobilier national object")
    path = unquote(row["image_url"].removeprefix(SITE + "/media/xl/"))
    if (not row["image_url"].startswith(SITE + "/media/xl/")
            or not re.fullmatch(re.escape(number) + r"_[\w .()-]+-image\(600x_\)\.jpg", path, re.I)
            or ".." in path or row["image_rights"] != TERMS
            or " · Mobilier national · " not in row["image_credit"]
            or not row["image_credit"].endswith(" · " + LICENCE)):
        raise ValueError("Mismatched Mobilier national photograph or licence")
    if not row["measurement_text"].startswith(LABEL + " · ") or row["measurement_source"] != MEASUREMENT:
        raise ValueError("Missing Mobilier national dimension evidence")
    triple = re.fullmatch(rf"({NUM}) x ({NUM}) x ({NUM}) cm", row["measurement_text"].removeprefix(LABEL + " · "))
    if not triple or [converted(n, "cm") for n in triple.groups()] != [row[axis + "_cm"] for axis in AXES]:
        raise ValueError("Mobilier national measurements differ from transcription")
    profiles_by_id = {p["authority"]: p for p in row["maker_profiles"]}
    for maker in row["makers"]:
        key = maker["authority"]
        entry = profiles_by_id.get(key)
        if not entry or entry["name"] != maker["name"] or entry["url"] != maker_link(key):
            raise ValueError("Unmatched Mobilier national maker")
    attributes = {"style": "styles", "material": "materials", "object_type": "keywords"}
    for term in row["term_links"]:
        group = term["kind"]
        if (group not in attributes or not (term["authority"] or "").startswith(group + "-")
                or term["label"] not in row[attributes[group]] or term["language"] != "fr"):
            raise ValueError("Unmatched Mobilier national term")
