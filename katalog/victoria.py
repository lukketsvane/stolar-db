"""Selected Museums Victoria objects and attributed CC BY photographs.

Check both licences independently. Object associations name the contributor.
Photo credit spellings are transcribed separately from the media response.
"""

import re

from .common import MUSEUMS, clean, join, unique
from .context import associate
from .measurements import converted, finish
from .sources import base, modified, origin, person, place_relation

SITE = "https://collections.museumsvictoria.com.au/"
BY = "https://creativecommons.org/licenses/by/4.0/"
DESIGN = "MV · objectSummary · design"
# Transcriptions of material and technique terms from physicalDescription.
# Two fixed-pose chair records use 'Length' for the third extent.
# Exclude the folding chair whose open and folded lengths are identical.
REVIEW = {
    "items/1302145": dict(
        accession="HT 15584", kind="Lounge chair", role="Designer", year=1973,
        media=(481645, 481655, 481647, 481651, 481657, 481653, 481659, 481649),
        materials=("timber", "string mesh", "fabric"), techniques=("upholstered",),
        styles=(), credits=("Designer: Fred Lowan", "Photographer: Jennifer McNair")),
    "items/255781": dict(
        accession="SH 931249", kind="Colonial chair", role="Maker", year=1994,
        media=(437332,), materials=("wood", "paint"), techniques=("turned", "painted"),
        styles=("Hindeloopen",), credits=("Artist: Yoka Van Den Brinken",)),
    "items/1211606": dict(
        accession="HT 11964", kind="Armchair", role="Manufacturer", year=2006,
        media=(1508451,), materials=("woollen fabric", "thread", "polyurethane foam", "timber", "plastic"),
        techniques=("embroidered", "stained"), styles=(), credits=()),
}


def image_url(number):
    return f"{SITE}content/media/{number % 50}/{number}-medium.jpg"


def credit(review):
    return join([MUSEUMS["MV"], *review["credits"], "Copyright Museums Victoria / CC BY"], " · ")


def identify(source, accession):
    item = REVIEW.get(source)
    if item is None or item["accession"] != accession:
        raise ValueError("Unreviewed Museums Victoria object or registration number")
    return item


def media(record):
    review = identify(record["id"], record["registrationNumber"])
    if (record["recordType"] != "item" or record["type"] != "Object"
            or record["licence"]["uri"].rstrip("/") != BY.rstrip("/")):
        raise ValueError("Unexpected Museums Victoria object licence or type")
    seen = set()
    for photo in record["media"]:
        number = photo["id"].removeprefix("media/")
        if (not number.isdecimal() or photo["id"] != "media/" + str(int(number))
                or int(number) not in review["media"] or number in seen
                or photo["medium"]["uri"] != image_url(int(number))
                or photo["type"] != "image" or photo["sources"] != [MUSEUMS["MV"]]
                or photo["rightsStatement"] != "Copyright Museums Victoria / CC BY"
                or photo["credit"] or tuple(photo["creators"]) != review["credits"]
                or photo["licence"]["uri"].rstrip("/") != BY.rstrip("/")):
            raise ValueError("Check Museums Victoria photo, creator and licence")
        seen.add(number)
    if len(seen) != len(review["media"]):
        raise ValueError("Incomplete Museums Victoria image list")
    return [image_url(n) for n in review["media"]]


def dimensions(source, label):
    """Read all three named axes, independent of their order in the text."""
    allowed = {"Height": "height", "Width": "width",
               "Depth" if source == "items/1211606" else "Length": "depth"}
    numbers = {}
    for part in label.split(", "):
        match = re.fullmatch(r"(\d+(?:\.\d+)?) (mm|cm) \((\w+)\)", part)
        if not match or match[3] not in allowed:
            raise ValueError("Ambiguous Museums Victoria dimensions")
        numbers[allowed.pop(match[3])] = converted(match[1], match[2])
    if allowed or not all(numbers.values()):
        raise ValueError("Missing Museums Victoria dimensions")
    basis = "MV · dimensions" + (" · Length → depth" if "(Length)" in label else "")
    return finish(numbers, basis, label)


def validate(row):
    source = row["source_id"]
    review = identify(source, row["accession"])
    if (row["id"] != "MV-" + source.split("/")[1] or row["museum_url"] != SITE + source
            or row["record_url"] != SITE + "api/" + source
            or row["image_rights"] != BY or row["image_credit"] != credit(review)
            or row["image_url"] not in {image_url(n) for n in review["media"]}):
        raise ValueError("Wrong Museums Victoria record or photograph")
    sizes = dimensions(source, row["measurement_text"])
    if any(row[k] != value for k, value in sizes.items()):
        raise ValueError("Measurements differ from the Museums Victoria record")
    if (row["year_from"] != review["year"] or row["year_to"] != review["year"]
            or [p["role"] for p in row["makers"]] != [review["role"]]
            or (row["date_source"] == DESIGN) != (review["role"] == "Designer")):
        raise ValueError("Wrong Museums Victoria production or design credit")


def observation(record):
    source = record["id"]
    item = identify(source, record["registrationNumber"])
    images = media(record)
    row = base("MV-" + source.split("/")[1], "MV", source, item["accession"], record["objectName"],
               item["kind"], SITE + source, SITE + "api/" + source, images[0], BY, credit(item))
    size, = record["dimensions"]
    if size["configuration"].lower() not in {"object dimensions", "object measurements", "overall dimensions"}:
        raise ValueError("Expected overall measurements")
    row.update(dimensions(source, size["dimensions"]))
    maker, = [a for a in record["associations"] if a["type"] == item["role"]]
    event = maker["date"]
    basis = "MV · associations · " + item["role"]
    if item["role"] == "Designer":
        if "design of the Tessa T4 chair in 1973" not in record["objectSummary"]:
            raise ValueError("Check Tessa design date")
        event, basis = "1973", DESIGN
    year = item["year"]
    if not event or not event.endswith(str(year)) or not record["objectName"].endswith(str(year)):
        raise ValueError("Check Museums Victoria event date")
    places = unique(maker[key] for key in ("locality", "region", "state", "country"))
    terms = item["materials"] + item["techniques"] + item["styles"]
    if not all(term.lower() in record["physicalDescription"].lower() for term in terms):
        raise ValueError("Check Museums Victoria material or technique terms")
    origin(row, event, year, year, basis, [person(maker["name"], maker["type"])], places,
           [], join(item["materials"], ", "), techniques=item["techniques"],
           styles=item["styles"], keywords=record["classifications"] + record["keywords"],
           credit=record["acquisitionInformation"])
    row["record_modified"] = modified(record["dateModified"])
    row["collections"] = unique(record["collectionNames"])
    row["place_relations"] = [place_relation(name, maker["type"]) for name in places]
    row["place_roles"] = [maker["type"]] if places else []
    row["date_events"] = [dict(label=event, role=maker["type"], year_from=year, year_to=year,
                               qualifier=None)]
    row["associated_entities"] = [
        dict(name=clean(a["name"]), role=a["type"], kind="agent", authority=None)
        for a in record["associations"] if a is not maker and a["name"]
    ]
    row["related_objects"] = []
    for target in record["relatedItemIds"]:
        if not re.fullmatch(r"items/\d+", target) or target == source:
            raise ValueError("Wrong Museums Victoria link")
        row["related_objects"].append(dict(source_id=target, accession=None, relation=None, url=SITE + target))
    if source == "items/255781":
        use, = [a for a in record["associations"] if a["type"] == "Place & Date Used"]
        associate(row["associated_entities"], join([use["locality"], use["state"], use["country"]], ", "),
                  "place", use["type"])
    if source == "items/1211606":
        if "Chair made by Ramler Furniture of Cheltenham, Victoria" not in record["objectSummary"]:
            raise ValueError("Check manufacturer location")
        associate(row["associated_entities"], "Cheltenham, Victoria", "place", "Manufacturer location")
        if not row["credit_line"].endswith("15 Mar 2006"):
            raise ValueError("Check donation date")
        row["accession_year"] = 2006
    if source == "items/1302145":
        url = "https://learnantiques.com.au/fred-lowen-dunera-boy"
        if url not in record["references"]:
            raise ValueError("Check reference")
        row["bibliography"] = [dict(citation=clean(record["references"]), url=None, locator=None, authority=None)]
    validate(row)
    return row
