"""Short catalogue observations from the Minneapolis Institute of Art."""

import re

from .common import MUSEUMS, clean, unique
from .measurements import mia_dimensions
from .sources import PDM, base, date_label, modified, origin, person, place_relation

PAGE = "https://collections.artsmia.org/art/"
ROLE = re.compile(r"^(Artist|Designer|Maker|Manufacturer|Retailer|Distributor):\s*(.+)$", re.I)
QUALIFIER = re.compile(r"^(Attributed to|Possibly by|Possibly|Circle of|Probably by|Probably)\s+(.+)$", re.I)


def makers(r):
    """Mia also uses the artist field for geography and unnamed cultural traditions."""
    origins = {clean(r.get(k)).casefold() for k in ("country", "continent", "culture", "nationality")}
    origins.update({"illocos", "polynesia", "united states", "great britain"})
    names = []
    for term in clean(r.get("artist")).split(";"):
        name = term.strip()
        role = None
        if match := ROLE.fullmatch(name):
            role, name = match.groups()
        qualifier = None
        if match := QUALIFIER.fullmatch(name):
            qualifier, name = match.groups()
        stem = re.sub(r"^or\s+", "", name, flags=re.I).split(" (")[0].strip().casefold()
        if (stem in origins or re.match(r"^(?:anonymous|unknown|unidentified)\b", stem)
                or stem.endswith(" artist") or not stem):
            continue
        if not role and ";" not in r["artist"]:
            role = r.get("role")
        entry = person(name, role, qualifier=qualifier)
        if entry not in names:
            names.append(entry)
    return names


def observation(r, *, metadata_only=False):
    code = r["id"]
    key = "MIA-" + str(code)
    if type(code) is not int or code <= 0 or clean(r.get("classification")) not in {"Furniture", "Woodwork"}:
        raise ValueError("Not a Mia furniture or woodwork record: " + key)
    if not metadata_only and (r.get("rights_type") != "Public Domain"
                              or r.get("public_access") != 1 or r.get("Rights_Image_Display") != "Full"
                              or r.get("restricted") not in (None, 0) or clean(r.get("image_copyright"))
                              or r.get("image") != "valid"):
        raise ValueError("Not an unrestricted Mia collection record: " + key)
    image = None if metadata_only else f"https://{code % 7}.api.artsmia.org/800/{code}.jpg"
    rec = base(key, "MIA", code, r["accession_number"], r["title"], r.get("object_name") or r["title"],
               PAGE + str(code), f"https://search.artsmia.org/id/{code}",
               image, PDM if image else None, MUSEUMS["MIA"] if image else None)
    label = clean(r.get("dated"))
    country = clean(r.get("country"))
    origin(rec, label, *date_label(label), "Mia · dated", makers(r), [country], [], r.get("medium"),
           styles=[r.get("style")], keywords=[r.get("classification")], culture=r.get("culture"),
           credit=r.get("creditline"), attribution=r.get("artist"))
    rec.update(mia_dimensions(r.get("dimension")))
    if not metadata_only:
        rec["object_rights"] = r["rights_type"]
    rec["collections"] = unique([r.get("department")])
    rec["record_modified"] = modified(r.get("mtime"))
    rec["geographic_terms"] = unique([r.get("continent"), country])
    if country:
        rec["place_roles"] = ["Country"]
        rec["place_relations"] = [place_relation(country, "Country")]
    rec["related_objects"] = [
        dict(source_id=k, accession=None, relation="See also", url=PAGE + k)
        for k in unique(r.get("see_also")) if re.fullmatch(r"[1-9]\d*", k) and k != str(code)
    ]
    return rec
