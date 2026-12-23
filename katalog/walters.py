"""Join the Walters Art Museum's CC0 art, media, creators and collections exports."""

import re

from .common import MUSEUMS, clean, join, unique
from .measurements import AXES, text_dimensions
from .sources import CC0, base, origin
from .unit_pairs import INCH, METRIC, SEP, UNIT, compare

REVISION = "90459e68ea079ec6e95d0bbf120475ee55151eeb"
EXPORT = f"https://github.com/WaltersArtMuseum/api-thewalters-org/blob/{REVISION}/art.csv"
IMAGE = "https://art.thewalters.org/images/raw/"
PAGE = "https://purl.thewalters.org/art/"
OVERALL = re.compile(
    rf"(?:Overall )?H: {INCH}{SEP}W: {INCH}{SEP}D: {INCH}\s*{UNIT}\s*\({METRIC}\)"
)


def image_matches(accession, url):
    """The accession, including punctuation, occurs in every selected filename."""
    return bool(re.fullmatch(re.escape(IMAGE) + r"[A-Z0-9]+_" + re.escape(accession) +
                             r"_[a-zA-Z0-9_-]+\.jpg", url))


def media(record, photos):
    """Require the complete ranked image list to be linked in both CSVs."""
    names = record["Images"].split("|")
    pictures = {}
    for image in photos:
        name = image["Filename"]
        url = image["ImageURL"]
        rank = int(image["Rank"])
        if (name not in names or image["ObjectID"] != record["ObjectID"]
                or image["AccessionNumber"] != record["AccessionNumber"]
                or image["MediaType"] != "Image" or rank in pictures
                or url != IMAGE + name or not image_matches(record["AccessionNumber"], url)):
            raise ValueError("Unmatched Walters photograph")
        pictures[rank] = url
    if (not names or len(names) != len(set(names)) or sorted(pictures) != list(range(1, len(names) + 1))
            or {IMAGE + name for name in names} != set(pictures.values())):
        raise ValueError("Incomplete Walters image list")
    return dict(sorted(pictures.items()))


def validate(row):
    """Reject ambiguous object identity, part sizes, and disagreeing dimensions."""
    number = row["source_id"]
    accession = row["accession"]
    if (row["id"] != "WAM-" + number or not number.isdecimal() or not re.fullmatch(r"65\.\d+", accession)
            or row["museum_url"] != PAGE + accession or row["record_url"] != EXPORT
            or row["image_rights"] != CC0 or row["image_credit"] != MUSEUMS["WAM"]
            or not image_matches(accession, row["image_url"])):
        raise ValueError("Unexpected Walters identifier or rights")
    text = row["measurement_text"]
    measures = text_dimensions(text, "WAM · Dimensions")
    if (not OVERALL.fullmatch(text) or row["measurement_source"] != measures["measurement_source"]
            or any(row[key + "_cm"] != measures[key + "_cm"] for key in AXES)
            or [pair["status"] for pair in compare(row)] != ["consistent"] * 3):
        raise ValueError("Check both Walters unit systems")


def observation(record, photos, creators, collections, rank=1):
    code, number = record["ObjectID"], record["AccessionNumber"]
    images = media(record, photos)
    row = base("WAM-" + code, "WAM", code, number, record["Title"], record["ObjectName"],
               record["ResourceURL"], EXPORT, images[rank], CC0, MUSEUMS["WAM"])
    row.update(text_dimensions(record["Dimensions"], "WAM · Dimensions"))
    validate(row)
    row["collections"] = unique(collections[key]["CollectionName"] for key in record["CollectionID"].split("|"))
    # These creator records are cultural attributions, not named people.
    labels = []
    for key in record["Creators"].split("|"):
        author = creators[key]
        if author["id"] != key or author["name"] not in {"Chinese", "French", "Indian", "Venetian"}:
            raise ValueError("Review the Walters artist credit")
        labels.append(author["name"])
    origin(row, record["DateText"], record["DateBeginYear"], record["DateEndYear"],
           "WAM · DateText, DateBeginYear, DateEndYear", [], [], [record["Medium"]], record["Medium"],
           styles=[record["Style"]], keywords=[record["Classification"], record["Dynasty"]],
           culture=record["Culture"], attribution=join(labels, " · "), credit=record["CreditLine"])
    credit = re.fullmatch(r"Walters Art Museum, (\d{4}), by (?:purchase|bequest)\.", clean(record["CreditLine"]))
    row["accession_year"] = int(credit[1]) if credit else None
    return row
