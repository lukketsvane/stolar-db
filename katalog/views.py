"""Additional museum photographs, kept separate from the reconstruction image.

These are links in an object record. A photograph can depict a set or a detail.
Match both the record identifier and the accession number, then remove repeat
images within the object, even when the reconstruction reference has changed.
"""

from functools import lru_cache
import re
from urllib.parse import parse_qs, quote_plus, unquote, urlsplit

from . import victoria, walters, wien
from .common import FACTS, by_id, clean, join, read_rows, unique
from .sources import CC0, PDM, smithsonian_number

BY = "https://creativecommons.org/licenses/by/4.0/"
VA_TERMS = "https://www.vam.ac.uk/info/va-websites-terms-conditions"
NM_TERMS = "https://www.nasjonalmuseet.no/samlingen/"
NM_IIIF = "https://ms01.nasjonalmuseet.no/iip/?iiif=/tif/"
NM_FILE = r"[A-Za-z0-9][A-Za-z0-9_ .-]{0,119}\.tif"
NM_SIZE = "/full/1024,/0/default.jpg"
VA_ASSET = r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}"
TERMS = {"CC BY 4.0": BY, "CC0 1.0": CC0, "CC0": CC0, "Public Domain Mark": PDM}
# Source record unit and the separate prefix used in Smithsonian image IDs.
SI_UNITS = {"CH": ("CHNDM", "CHSDM"), "NMAH": ("NMAH", "NMAH"), "NMAAHC": ("NMAAHC", "NMAAHC")}
SI_IMAGES = "https://ids.si.edu/ids/deliveryService?id="
MEASURED = ("sha256", "pixel_sha256", "phash", "width_px", "height_px")


def replaced_finna_photo(row):
    """Index zero is an additional view only after selecting another Finna image."""
    url = urlsplit(row["image_url"])
    query = parse_qs(url.query, keep_blank_values=True)
    indexes = query.pop("index", [])
    return (url.scheme == "https" and url.netloc == "www.finna.fi"
            and url.path == "/Cover/Show" and not url.fragment
            and query == {"source": ["Solr"], "id": [row["source_id"]], "size": ["large"]}
            and len(indexes) == 1 and bool(re.fullmatch("[1-9][0-9]*", indexes[0])))


def matches(row, image):
    """Check the exact image service, source field and available reuse terms."""
    url = image["image_url"]
    credit = image["image_credit"]
    if not credit or clean(credit) != credit or re.search(r"[\s\\<>#\x00-\x1f]", url):
        return False
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.fragment or ".." in unquote(parts.path).split("/"):
        return False
    source, rights = image["source"], image["image_rights"]
    if row["museum"] == "VA":
        return (parts.netloc == "framemark.vam.ac.uk" and not parts.query
                and bool(re.fullmatch(r"/collections/" + VA_ASSET + r"/full/!800,800/0/default\.jpg", parts.path))
                and source == "VA · images" and rights == row["image_rights"] == VA_TERMS)
    if row["museum"] == "NM":
        return (source == "NM · images" and rights == row["image_rights"]
                and (rights == NM_TERMS or (rights == BY and not row.get("object_rights")))
                and ".." not in parts.query
                and bool(re.fullmatch(re.escape(NM_IIIF) + NM_FILE + re.escape(NM_SIZE), url.replace("+", " "))))
    if row["museum"] == "FI":
        query = parse_qs(parts.query, keep_blank_values=True)
        indexes = query.pop("index", [])
        return (parts.netloc == "www.finna.fi" and parts.path == "/Cover/Show"
                and query == {"source": ["Solr"], "id": [row["source_id"]], "size": ["large"]}
                and len(indexes) == 1 and (bool(re.fullmatch("[1-9][0-9]*", indexes[0]))
                    or indexes[0] == "0" and replaced_finna_photo(row))
                and source == "FI · imagesExtended" and rights in TERMS.values())
    if row["museum"] in SI_UNITS:
        _, prefix = SI_UNITS[row["museum"]]
        return (source == row["museum"] + " · online_media"
                and rights == row["image_rights"] == CC0 and credit == row["image_credit"]
                and bool(re.fullmatch(re.escape(SI_IMAGES + prefix) + r"-[A-Za-z0-9_-]{1,100}&max=950", url)))
    if row["museum"] == "MV":
        item = victoria.REVIEW.get(row["source_id"])
        return bool(item and row["accession"] == item["accession"]
                    and source == "MV · media" and rights == row["image_rights"] == BY
                    and credit == row["image_credit"] == victoria.credit(item)
                    and url in {victoria.image_url(n) for n in item["media"]})
    if row["museum"] == "WM":
        return (source == "WM · figure" and rights == row["image_rights"] == BY
                and credit == row["image_credit"] and wien.image_matches(row["source_id"], url, credit))
    if row["museum"] == "WAM":
        return (source == "WAM · media.csv" and rights == row["image_rights"] == CC0
                and credit == row["image_credit"] and walters.image_matches(row["accession"], url))
    if row["museum"] == "MKG":
        return (source == "MKG · resourceSet" and rights == row["image_rights"] == CC0
                and credit == row["image_credit"] and not parts.query
                and parts.netloc == "resources.digicult-museen.net"
                and bool(re.fullmatch(r"/dam/provided_image/m[a-z0-9]+", parts.path)))
    if parts.query or rights != CC0 or credit != row["image_credit"]:
        return False
    if row["museum"] == "MET":
        return (parts.netloc == "images.metmuseum.org"
                and bool(re.fullmatch(r"/CRDImages/[A-Za-z0-9]+/web-large/[\w(). -]+\.jpg",
                                      unquote(parts.path), re.I))
                and source in {"MET · primaryImageSmall", "MET · additionalImages"})
    if row["museum"] == "CMA":
        accession = re.escape(row["accession"])
        return (parts.netloc == "openaccess-cdn.clevelandart.org"
                and bool(re.fullmatch(f"/{accession}/{accession}" + r"_[\w.]+\.jpg", parts.path, re.I))
                and source in {"CMA · images", "CMA · alternate_images"})
    return False


def finna_texture(item):
    """Partage Plus also supplied texture strips in the photographic index."""
    return bool(re.fullmatch(r"NBA99050_\d+(?:_\d+)+\.jpg", item.get("name") or ""))


def candidates(row, raw):
    """Read the fields of a single public museum response, before checking bytes."""
    def link(url, field, rights=CC0, credit=None):
        image = dict(image_url=url, source=row["museum"] + " · " + field,
                     image_rights=rights, image_credit=credit or row["image_credit"])
        if not matches(row, image):
            raise ValueError("Invalid museum image link for " + row["id"])
        return image

    def identity(number, accession):
        if str(number) != row["source_id"] or clean(accession) != row["accession"]:
            raise ValueError("Wrong source record for " + row["id"])

    if row["museum"] == "VA":
        record = raw["record"]
        identity(record["systemNumber"], record["accessionNumber"])
        images = raw.get("images") or raw.get("meta", {}).get("images") or {}
        allowed = set(record.get("images") or [])
        for item in images.get("_images_meta") or []:
            asset = item.get("assetRef")
            credit = clean(item.get("copyright"))
            if (not credit or item.get("sensitiveImage") is not False or not isinstance(asset, str)
                    or asset not in allowed or not re.fullmatch(VA_ASSET, asset)):
                continue
            yield link(f"https://framemark.vam.ac.uk/collections/{asset}/full/!800,800/0/default.jpg",
                       "images", VA_TERMS, credit)
    elif row["museum"] == "MV":
        identity(raw["id"], raw["registrationNumber"])
        for url in victoria.media(raw):
            yield link(url, "media", BY)
    elif row["museum"] == "WM":
        code, page = wien.identity(raw)
        identity(code, wien.text(wien.details(raw)["Inventory number"]))
        if page != row["museum_url"]:
            raise ValueError("Wien Museum page differs from source")
        for url, credit in wien.media(raw).items():
            yield link(url, "figure", BY, credit)
    elif row["museum"] == "WAM":
        art, photos = raw
        identity(art["ObjectID"], art["AccessionNumber"])
        for url in walters.media(art, photos).values():
            yield link(url, "media.csv")
    elif row["museum"] == "MKG":
        from . import hamburg
        # The LIDO export lists the thumbnail under the same resource.
        # Check the object, accession and photo credit before taking a detail.
        identity(hamburg.one(raw, ".//recordID"), hamburg.one(raw, ".//workID"))
        for resource in raw.findall(".//resourceSet"):
            if resource.get(hamburg.NS + "sortorder") == "1":
                continue
            url, terms, credit = hamburg.photo(resource)
            if terms == CC0 and credit == row["image_credit"] and terms == row["image_rights"]:
                yield link(url, "resourceSet", terms, credit)
    elif row["museum"] == "NM":
        identity(row["id"], raw["attrs"]["Inventarnr."]["value"])
        page = NM_TERMS + "objekt/" + row["id"]
        if raw["info"]["@id"] != page or row["museum_url"] != page:
            raise ValueError("Wrong Nasjonalmuseet object page for " + row["id"])
        if row["image_rights"] == BY and "Opphavsrett" in raw["attrs"]:
            raise ValueError("Nasjonalmuseet copyright notice requires review")
        for item in raw.get("images") or []:
            name = item.get("originalFile")
            credit = join(item.get("photocredit") or [])
            if (not credit or any(item.get(k) is not False for k in ("is360", "panorama", "isGigapixel"))
                    or not isinstance(name, str) or ".." in name or not re.fullmatch(NM_FILE, name)
                    or item.get("manifestUrl") != NM_IIIF + name + "/info.json"):
                continue
            yield link(NM_IIIF + quote_plus(name) + NM_SIZE, "images", row["image_rights"], credit)
    elif row["museum"] in SI_UNITS:
        content = raw["content"]
        details = content["descriptiveNonRepeating"]
        identity(details["record_ID"], smithsonian_number(content["freetext"]))
        unit, prefix = SI_UNITS[row["museum"]]
        if details["unit_code"].upper() != unit or clean(details["data_source"]) != row["image_credit"]:
            raise ValueError("Wrong Smithsonian unit or credit for " + row["id"])
        if row["image_rights"] != CC0:
            return
        for item in (details.get("online_media") or {}).get("media") or []:
            if item.get("type") != "Images" or (item.get("usage") or {}).get("access") != "CC0":
                continue
            asset = (item.get("id") or "").removeprefix("media:")
            if (not re.fullmatch(prefix + r"-[A-Za-z0-9_-]{1,100}", asset)
                    or item["id"] != "media:" + asset or item.get("content") != SI_IMAGES + asset):
                continue
            yield link(item["content"] + "&max=950", "online_media")
    elif row["museum"] == "MET":
        identity(raw["objectID"], raw["accessionNumber"])
        if raw.get("isPublicDomain") is not True or row["image_rights"] != CC0:
            return
        for field, urls in [("primaryImageSmall", [raw.get("primaryImageSmall")]),
                            ("additionalImages", raw.get("additionalImages") or [])]:
            for url in urls:
                if url:
                    yield link(url.replace("/original/", "/web-large/").replace(" ", "%20"), field)
    elif row["museum"] == "CMA":
        identity(raw["id"], raw["accession_number"])
        if raw.get("share_license_status") != "CC0" or row["image_rights"] != CC0:
            return
        # A different view may have been a better reconstruction reference.
        for field, images in [("images", [raw.get("images") or {}]),
                              ("alternate_images", raw.get("alternate_images") or [])]:
            for item in images:
                url = (item.get("web") or {}).get("url")
                if url and url.startswith("https://openaccess-cdn.clevelandart.org/" + row["accession"] + "/"):
                    yield link(url, field)
    elif row["museum"] == "FI":
        identity(raw["id"], raw["rawData"]["identifier"][0])
        institution = join(i["value"] for i in raw.get("institutions", []))
        if institution != row["institution"]:
            raise ValueError("Wrong Finna institution for " + row["id"])
        for index, item in enumerate(raw.get("imagesExtended") or []):
            rights = item.get("rights") or {}
            terms = TERMS.get(rights.get("copyright"))
            url = item.get("url", "")
            if not index and not replaced_finna_photo(row):
                continue
            if not terms or finna_texture(item) or not url.startswith("https://www.finna.fi/Cover/Show?"):
                continue
            if parse_qs(urlsplit(url).query).get("index") != [str(index)]:
                continue
            holders = unique(h.get("name") for h in rights.get("rightsHolders", []))
            credit = join(holders + [institution] + raw.get("collections", []), " · ")
            yield link(url, "imagesExtended", terms, credit)


@lru_cache(maxsize=1)
def index(directory=FACTS):
    return by_id(read_rows(directory / "other_images.jsonl.gz"))


def distinct(row, photo, images, *, strict=False):
    urls = {unquote(row["image_url"])}
    files = {photo["image_sha256"]}
    pixels = {photo["pixel_sha256"]}
    hashes = [int(photo["phash"], 16)]
    result = []
    for image in images:
        if not matches(row, image):
            raise ValueError("Invalid museum image on " + row["id"])
        url = unquote(image["image_url"])
        value = int(image["phash"], 16)
        if (url in urls or image["sha256"] in files or image["pixel_sha256"] in pixels
                or any((value ^ prev).bit_count() <= 5 for prev in hashes)):
            if strict:
                raise ValueError("Repeated museum photograph on " + row["id"])
            continue
        result.append(image)
        urls.add(url)
        files.add(image["sha256"])
        pixels.add(image["pixel_sha256"])
        hashes.append(value)
    return result


def for_chair(row, photo, lookup=None):
    record = (index() if lookup is None else lookup).get(row["id"])
    if not record:
        return []
    if any(row[field] != record[field] for field in ("id", "source_id", "accession")):
        raise ValueError("Unmatched photograph record for " + row["id"])
    return distinct(row, photo, record["images"])
