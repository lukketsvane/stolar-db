"""Match two Art Institute records to the separately licensed Commons photos."""

import re
from urllib.parse import unquote

from . import context, marks, vocabulary
from .catalogue import normalize
from .common import FACTS, MUSEUMS, join
from .inputs import read_json
from .measurements import AXES, text_dimensions
from .sources import CC0, base, modified, origin, person, place_relation
from .unit_pairs import compare

BY = "https://creativecommons.org/licenses/by/3.0/"
# Commons page ID and reviewed revision. A museum's public domain flag on
# an artwork says nothing about the rights on someone else's photograph.
REVIEWS = {
    7716: ("1958.199", 64689516, 1293855984, "Sailko", "CC BY 3.0", BY),
    183077: ("2004.476", 187911813, 1197678847, MUSEUMS["AIC"], "CC0", CC0),
}


def snapshot():
    return read_json(FACTS / "chicago.json")


def photograph(art, photo):
    code = art["id"]
    page = f"https://www.artic.edu/artworks/{code}"
    if (code not in REVIEWS or art["api_model"] != "artworks"
            or art["api_link"] != f"https://api.artic.edu/api/v1/artworks/{code}"
            or art["is_public_domain"] is not True or art["artwork_type_title"] != "Furniture"
            or CC0 not in art["license_links"]):
        raise ValueError("Review the Art Institute artwork and rights")
    ref, pageid, revision, artist, licence, rights = REVIEWS[code]
    title = photo["title"].replace(" ", "_")
    name = title.removeprefix("File:")
    if (art["main_reference_number"] != ref or photo["accession"] != ref
            or photo["pageid"] != pageid or photo["revision"] != revision
            or photo["license"] != licence or photo["credit"] != artist
            or not re.fullmatch(page + r"/[a-z0-9-]+", photo["record"])
            or photo["source"] != "https://commons.wikimedia.org/wiki/" + title
            or not re.fullmatch(r"https://thumb\.wikimedia\.org/wikipedia/commons/thumb/"
                                r"([0-9a-f])/\1[0-9a-f]/" + re.escape(name) + "/960px-" + re.escape(name),
                                unquote(photo["thumbnail"]))
            or not re.fullmatch(r"[0-9a-f]{64}", photo["sha256"])):
        raise ValueError("Unmatched Chicago image or credit")
    credit = join([artist, photo["title"].removeprefix("File:"), "Wikimedia Commons", photo["source"]], " · ")
    return page, rights, credit


def observation(artwork, commons):
    x = artwork
    page, rights, credit = photograph(x, commons)
    code = x["id"]
    row = base(f"AIC-{code}", "AIC", code, x["main_reference_number"], x["title"], x["title"],
               page, x["api_link"], commons["thumbnail"], rights, credit)
    row.update(text_dimensions(x["dimensions"], "AIC · dimensions"),
               image_sha256=commons["sha256"], record_modified=modified(x["source_updated_at"]),
               object_rights="Public domain", collections=[x["department_title"]])
    # dimensions_detail gives the axes in whole cm, truncated. Scale with
    # the full metric transcription while retaining the printed inch values.
    detail, = x["dimensions_detail"]
    if (detail["clarification"] or detail["diameter"] or len(compare(row)) != 3
            or any(int(row[k + "_cm"]) != detail[k] for k in AXES)):
        raise ValueError("Check Chicago dimensions and axis order")
    if code == 183077 and x["artist_title"] == "Swahili" and "Lamu, Kenya" in x["artist_display"].splitlines():
        makers, culture, places = [], "Swahili", ["Lamu", x["place_of_origin"]]
    elif code == 7716 and x["artist_title"] == "Artist unknown":
        makers, culture, places = [person("Unknown")], "", [x["place_of_origin"]]
    else:
        raise ValueError("Review the Chicago cultural attribution")
    origin(row, x["date_display"], x["date_start"], x["date_end"],
           "AIC · date_display, date_start, date_end", makers, places, x["material_titles"], x["medium_display"],
           techniques=x["technique_titles"], styles=x["style_titles"],
           keywords=x["classification_titles"] + x["subject_titles"], culture=culture,
           attribution=x["artist_display"], credit=x["credit_line"])
    row["place_relations"] = [place_relation(place, "place of origin") for place in places]
    row["term_links"] = []
    for field in ("classification", "material", "technique", "style", "subject"):
        kind = "category" if field == "classification" else field
        for key, label in zip(x[field + "_ids"], x[field + "_titles"], strict=True):
            vocabulary.add(row["term_links"], label, kind, authority=key)
            if kind == "material":
                row["material_authorities"].append(dict(name=label, authority=key))
    row["bibliography"] = context.bibliography(
        (context.text(entry), "", None, None) for entry in x["publication_history"].split("\n\n"))
    # Read the final transfer, never the first four digits of an accession.
    transfer = re.search(r"(?:given|sold) to the Art Institute(?: of Chicago)?, (\d{4})\.$", x["provenance_text"])
    if transfer:
        row["accession_year"] = int(transfer[1])
    return row


def mark_evidence(row, artwork):
    return marks.evidence(row, [marks.entry("inscriptions", 0, artwork["inscriptions"])])


def validate(row):
    source = snapshot().get(row["source_id"])
    if not source:
        raise ValueError("Unknown Chicago source")
    expected = normalize(observation(**source))
    for field in ("id", "museum", "institution", "accession", "title", "record_modified", "record_url",
                  "museum_url", "image_url", "image_rights", "image_credit", "image_sha256", "object_rights",
                  "measurement_text", "measurement_source", "height_cm", "width_cm", "depth_cm", "term_links",
                  "material_authorities", "bibliography", "maker_status", "attribution", "places", "accession_year"):
        if row[field] != expected[field]:
            raise ValueError("Chicago record differs from reviewed " + field)
    if "marks" in row and row["marks"] != mark_evidence(expected, source["artwork"])["marks"]:
        raise ValueError("Incorrect Chicago inscription")
