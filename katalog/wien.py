"""Extract the labelled fields and credited photographs of a Wien Museum object.

Accept the English collection page with its German object title and measurement
labels. Fail closed if an image caption, axis label or catalogue section changes.
"""

import re

from .common import clean, join, unique
from .measurements import AXES, NUM, finish, matches_record, number
from .sources import base, origin, person

HOST = "https://sammlung.wienmuseum.at/"
PAGE = HOST + "en/object/"
IMAGES = HOST + "images/objects/"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
LABELS = {"Höhe": "height", "Breite": "width", "Tiefe": "depth", "Sitzhöhe": "seat_height"}
BASIS = "WM · Dimensions"
DATE = "WM · Date"
OWNER_ROLES = {"formerly owned by", "ehem.in Besitz v. Person"}


def text(html):
    return clean(re.sub("<[^>]*>", " ", html))


def elements(html, tag):
    return re.findall(r"<" + tag + r"(?:\s[^>]*)?>(.*?)</" + tag + ">", html, re.S)


def details(html):
    fields = {}
    for label, content in re.findall(r"<dt [^>]*>(.*?)</dt><dd [^>]*>(.*?)</dd>", html, re.S):
        name = text(label)
        if name in fields:
            raise ValueError("Repeated Wien Museum field " + name)
        fields[name] = content
    return fields


def dimensions(lines):
    """Parse either three named axes in any order or the explicit H×W×D label."""
    values = {}
    seat = None
    for line in lines:
        triple = re.fullmatch(rf"Höhe×Breite×Tiefe ({NUM})×({NUM})×({NUM}) cm", line)
        single = re.fullmatch(rf"(Höhe|Breite|Tiefe|Sitzhöhe) ({NUM}) cm", line)
        if triple:
            entries = dict(zip(AXES, map(number, triple.groups())))
        elif single:
            entries = {LABELS[single[1]]: number(single[2])}
            if single[1] == "Sitzhöhe":
                seat = line
        else:
            raise ValueError("Unrecognised Wien Museum measurement " + line)
        if values.keys() & entries.keys() or not all(entries.values()):
            raise ValueError("Repeated or invalid Wien Museum measurement")
        values.update(entries)
    if not values.keys() >= set(AXES):
        raise ValueError("Incomplete Wien Museum measurements")
    result = finish(values, BASIS, " · ".join(lines), seat_label=seat)
    if seat and not result["seat_height_cm"]:
        raise ValueError("Invalid Wien Museum seat height")
    return result


def years(label):
    date = re.fullmatch(r"(?:around )?(\d{4})(?: – (\d{4}))?", label)
    if date and int(date[2] or date[1]) >= int(date[1]):
        return int(date[1]), int(date[2] or date[1])
    after = re.fullmatch(r"after (\d{4})", label)
    if after:
        # Our lower bound is inclusive. The page supplies only the text, so
        # the first possible year for “after 1875” is 1876.
        return int(after[1]) + 1, None
    raise ValueError("Check Wien Museum dating")


def credits(html):
    """Keep former owners apart from makers, including on mixed-credit pages."""
    makers, associations = [], []
    for body in elements(html, "tbody"):
        for line in elements(body, "tr"):
            fields = elements(line, "td")
            if len(fields) not in (1, 2):
                raise ValueError("Unexpected Wien Museum credit")
            label = text(fields[0])
            role = text(fields[1]) if len(fields) > 1 else ""
            authority = re.search(r"\?people=(p\d+)", fields[0])
            key = authority[1] if authority else None
            name = label.removeprefix("presumably: ")
            if role in OWNER_ROLES or not role and name != "Unknown":
                associations.append(dict(kind="agent", name=label, role=role or "Artists/Producer", authority=key))
            elif role in {"draft", "Producer", "realisation"} or name == "Unknown":
                makers.append(person(name, role, key, "presumably" if label != name else ""))
            else:
                raise ValueError("Unreviewed Wien Museum role " + role)
    return makers, associations


def identity(html):
    url, = re.findall(r'<meta property="og:url" content="([^"]+)">', html)
    match = re.fullmatch(re.escape(PAGE) + r"([1-9]\d*)-[a-z0-9-]+/", url)
    if not match:
        raise ValueError("Invalid Wien Museum object URL")
    return match[1], url


def image_matches(code, url, credit):
    return bool(re.fullmatch(re.escape(IMAGES + code + "/") + r"[1-9]\d*_default\.webp", url)
                and re.fullmatch(r"Foto: .+, Wien Museum", credit))


def media(html):
    code, _ = identity(html)
    photos = {}
    for figure in elements(html, "figure"):
        src, = re.findall(r"<img src=([^ >]+)", figure)
        caption, = re.findall(r" data-caption>(.*?)</span>", figure, re.S)
        terms, _, credit = text(caption).partition(", ")
        if terms != "CC BY 4.0" or src in photos or not image_matches(code, src, credit):
            raise ValueError("Unmatched Wien Museum photo or rights")
        photos[src] = credit
    if not photos:
        raise ValueError("No credited Wien Museum image")
    return photos


def observation(html, *, image_url):
    code, url = identity(html)
    fields = details(html)

    def labels(field):
        return [text(item) for item in elements(fields.get(field, ""), "li")]

    title, = map(text, elements(html, "h1"))
    categories = labels("Classification")
    if not (categories == ["utility items", "furnishings", "chair"]
            or categories == ["utility items", "furnishings", "sitting room suite"] and title == "Sessel"):
        raise ValueError("Not an individually catalogued chair")
    accession = text(fields["Inventory number"])
    photos = media(html)
    if image_url not in photos:
        raise ValueError("Photograph from a different object")
    row = base("WM-" + code, "WM", code, accession, title, "chair", url, url,
               image_url, LICENSE, photos[image_url])
    row.update(dimensions(labels("Dimensions")))
    date, = labels("Date")
    makers, associations = credits(fields.get("Artists/Producer", ""))
    materials = unique(labels("Material"))
    origin(row, date, *years(date), DATE, makers, [], materials, join(materials),
           techniques=labels("Technique"), keywords=labels("Subjects") + labels("Themes"))
    row["associated_entities"] = associations
    for item in elements(fields["Material"], "li"):
        link = re.search(r'\?materials=(\d+)"[^>]*>(.*?)</a>', item)
        if link and text(link[2]) == text(item):
            term = dict(name=text(item), authority=link[1])
            if term not in row["material_authorities"]:
                row["material_authorities"].append(term)
    validate(row)
    return row


def validate(row):
    code, page = row["source_id"], row["museum_url"]
    if (row["id"] != "WM-" + code or not re.fullmatch("[1-9][0-9]*", code)
            or not re.fullmatch(re.escape(PAGE + code + "-") + r"[a-z0-9-]+/", page)
            or not re.fullmatch(r"\d+(?:/\d+)*", row["accession"])
            or row["record_url"] != page or row["image_rights"] != LICENSE
            or not image_matches(code, row["image_url"], row["image_credit"])):
        raise ValueError("Invalid Wien Museum identity or rights")
    expected = dimensions(row["measurement_text"].split(" · "))
    if not matches_record(row, expected):
        raise ValueError("Inconsistent Wien Museum dimensions")
    if row["date_source"] != DATE or years(row["dating"]) != (row["year_from"], row["year_to"]):
        raise ValueError("Inconsistent Wien Museum date")
