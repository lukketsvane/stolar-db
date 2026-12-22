"""Normalize terms and decide eligibility before processing a single model."""

import re
from urllib.parse import urlsplit

from .common import MUSEUMS, clean, join, safe_id, unique

TYPES = {
    "armchair": "Armstol", "stool": "Krakk", "child's chair": "Barnestol",
    "rocking chair": "Gyngestol", "folding chair": "Klappstol", "desk chair": "Kontorstol",
    "stacking chair": "Stablestol", "dining chair": "Spisestol", "lounge chair": "Lenestol",
    "side chair": "Sidestol", "swivel chair": "Svingstol", "chair": "Stol",
}
TYPE_PATTERNS = [
    ("child's chair", r"child|high ?chair|barnestol|kinderstoel|lasten|syöttötuoli"),
    ("stool", r"stool|tabouret|taboeret|krakk|kruk|jakkara|palli"),
    ("rocking chair", r"rocking|schommelstoel|gyngestol|keinutuoli"),
    ("folding chair", r"folding|vouwstoel|klappstol|taittotuoli"),
    ("stacking chair", r"stacking|stablestol|pinottava"),
    ("swivel chair", r"swivel|svingstol|kääntötuoli"),
    ("desk chair", r"office chair|desk chair|bureaustoel|kontorstol|työtuoli"),
    ("dining chair", r"dining chair|eetkamerstoel|spisest|ruokasalin tuoli|ruokapöydän tuoli"),
    ("armchair", r"arm ?chair|armst[oø]|fauteuil|berg[eè]re|karmstol|nojatuoli|käsinojallinen|elbow chair"),
    ("lounge chair", r"lounge chair|easy chair|wing chair|lenestol|leunstoel"),
    ("side chair", r"side ?chair|sidestol"),
]

# Conservative, multilingual search facets. Exact museum vocabulary stays separate.
MATERIALS = {
    "wood": r"wood|walnut|mahogan|cherry|maple|rosewood|sycamore|birch|pine\b|poplar|beech|bamboo|ebony|"
            r"plywood|cedar|teak|elm\b|\boak\b|\bash\b|hickory|timber|trevirke|treverk|kryssfiner|\bfiner|"
            r"eik|bøk|bjørk|furu|(?:^|\W)(?:ask|tre|alm|gran)(?:$|\W)|valnøtt|palisander|mahogni|"
            r"mdf|nøttetre|pæretre|willow|chestnut|linden|\bdeal\b|hout|puu|koivu|mänty|tammi\b|pyökki|kuusi|pähkinä|vaneri|leppä|jalava|saarni",
    "metal": r"metal|stahl|steel|iron|copper|brass|alumini?um|bronze|silver|chrome|chromium|stål|jern|"
             r"chickenwire|messing|kopar|kobber|sølv|krom|staal|ijzer|zinc|teräs|rauta|messinki|metalli|kupari",
    "textile": r"texti|teksti|cloth|silk|wool|velvet|cotton|tapestr|linen|fabric|damask|brocade|satin|"
               r"plysj|wov(en|ing)|velour|canvas|fløyel|bomull|\bull\b|broder|stoff|lin\b|kangas|vill(a|ainen)|sametti|puuvilla",
    "leather": r"leather|hide\b|skinn|lær|leder|leer\b|nahka",
    "plant fibre": r"rattan|cane\b|caning|wicker|rush\b|reed\b|straw|raffia|bast\b|fiber cord|plant fib|"
                   r"rotting|rottink|siv\b|halm|bambus|olki|ruoko|punos",
    "polymer": r"polykarbonat|aramid|epoxy|\bABS\b|plastic|plast|poly(?:prop|eth|est|ure|amid|carb)|acrylic|acryl|rubber|nylon|\bpvc\b|"
               r"resin|vinyl|fibreglass|fiberglass|gummi|muovi|kumi\b|bakeli",
    "padding": r"upholster|padded|stuffed|foam|horsehair|polstr|stopp|skum|fyll|pehmuste|jouhi|vaahtomuovi",
    "glass": r"\bglass\b|\bglas\b|\blasi\b",
    "composite": r"composite|maderon|carbon core|karbonfiber",
    "paper": r"paper|papier|papir|papp\b|cardboard|pahvi",
    "stone": r"marble|granite|stone\b|marmor|\bstein\b|\bkivi\b",
    "ceramic": r"earthenware|ceramic|stoneware|pottery|porcelain|kerami|porselen|faience|fajanse",
}
TAGS = [(group, re.compile(pattern, re.I)) for group, pattern in MATERIALS.items()]
UNKNOWN = re.compile(
    r"^(?:unknown(?: (?:artist|designer|maker|manufacturer))?|anonymous|anoniem|"
    r"unidentified(?: artist)?|uidentifisert(?: kunstner| produsent| designer)?|ukjent|"
    r"ikkje registrert|ikke registrert|tuntematon|anonym|n/?a|[-?])$", re.I)
OTHER = re.compile(
    r"foot ?stool|miniatu|\btable\b|sofa|settee|fragment|frame of|sedan|toy\b|tapestry|photograph|"
    r"chaise longue|bank\b|buffet|crestrail|cover of|chair arm$|bed leg|seat cover|canap[ée]|bench\b|"
    r"stool pan|chair leg|installasjon|fotografi|skrivebord$|møblement$|figur$|nukke|lelu|piirustus|"
    r"pienoismalli|valokuva|sohva|pöytä ja|istuinosa|tuolin osa|sarja|kalusto", re.I)


def nm_dates(label):
    """Parse Norwegian production dates, leaving ambiguity in the display label."""
    text = clean(label).lower()
    if "dette eksemplar" in text or re.search(r"\(prod(?:uksjon|uskjon)?\)", text):
        sample = re.search(r"(?:mellom )?(\d{4})(?: og (\d{4}))? \((?:dette eksemplar|prod\w*)\)", text)
        if sample:
            return int(sample[1]), int(sample[2] or sample[1])
    text = text.split("produsert ")[-1].split("(stol)")[0]
    if "1980- eller 1990-tallet" in text:
        return 1980, 1999
    century = re.search(r"(\d{4})-tallet", text)
    if century:
        base = int(century[1])
        width = 100 if base % 100 == 0 else 10
        if "første halvdel" in text:
            return base, base + width // 2 - 1
        if "siste halvdel" in text:
            return base + width // 2, base + width - 1
        return base, base + width - 1
    first = re.search(r"\d{4}", text)
    if not first:
        return None, None
    value = int(first[0])
    if text.startswith("før "):
        return None, value - 1
    if text.startswith("etter "):
        return value + 1, None
    span = re.search(r"(\d{4})\s*(?:og|–|-)\s*(\d{4})", text)
    if span:
        return int(span[1]), int(span[2])
    return value, value


def date_kind(r):
    label = r["dating"].lower()
    if not r["year_from"]:
        return "upper_bound"
    if not r["year_to"]:
        if re.search(r"(^|\s)(after|etter|post)\b", label):
            return "lower_bound"
    if re.search(r"\b(ca|c|circa|about|possibly|antagelig|omkring|approx)\b|\?", label):
        return "approximate"
    if re.search(r"century|tallet|luku|luvun|\b\d{3}0['’]?s\b", label):
        return "period"
    if r["year_to"] and r["year_from"] != r["year_to"]:
        return "range"
    return "year"


def normalize(fact):
    row = dict(fact)
    safe_id(row["id"])
    if row["museum"] == "NM":
        row["year_from"], row["year_to"] = nm_dates(row["dating"])
        row["date_source"] = "Nasjonalmuseet · Datering"
    row["date_kind"] = date_kind(row)
    row["institution"] = row.get("institution") or MUSEUMS.get(row["museum"], "")
    if row["museum"] == "CH":
        row["object_type"] = re.sub("^furniture, Decorative Arts, ", "", row["object_type"], flags=re.I)
    text = row["object_type"] + " · " + row["title"]
    kind = next((k for k, pattern in TYPE_PATTERNS if re.search(pattern, text, re.I)), "chair")
    row.update(type_en=kind, type=TYPES[kind])
    materials = unique(m for m in row["materials"] if not UNKNOWN.fullmatch(m))
    medium = row.get("medium")
    if UNKNOWN.fullmatch(medium or ""):
        medium = None
    row["materials"] = materials
    row["medium"] = medium or join(materials) or None
    terms = join(materials + [medium])
    row["material_groups"] = [group for group, pattern in TAGS if pattern.search(terms)]
    people = []
    for maker in row["makers"]:
        name = maker["name"]
        if name and not UNKNOWN.fullmatch(name) and maker not in people:
            people.append(maker)
    row["maker_status"] = ("identified" if people else
                           "anonymous" if any(m["name"] for m in row["makers"]) else "unrecorded")
    row["makers"] = people
    row["places"] = unique(p for p in row["places"] if not UNKNOWN.fullmatch(p))
    row["location_status"] = ("recorded" if row["places"] else
                              "culture_only" if row["culture"] else "unrecorded")
    row["image_sha256"] = row.get("image_sha256")
    row["archived_image_url"] = row.get("archived_image_url")
    if row["credit_line"] in ("Ervervelsesopplysninger under arbeid", "Under arbeid"):
        row["credit_line"] = None
    return row


def reasons(row):
    for field in ("title", "object_type", "source_id", "accession", "institution", "medium",
                  "material_groups", "image_credit", "measurement_text", "measurement_source", "date_source"):
        if not row.get(field):
            yield "missing_" + field
    for field in ("museum_url", "record_url", "image_url", "image_rights"):
        parts = urlsplit(row.get(field) or "")
        if parts.scheme != "https" or not parts.netloc:
            yield "invalid_" + field
    if not re.fullmatch(r"[a-f0-9]{64}", row.get("image_sha256") or ""):
        yield "missing_source_image"
    if OTHER.search(row["object_type"]) or re.search(r"miniatu|dollhouse|poppenhuis", row["title"], re.I):
        yield "outside_scope"
    low, high = row["year_from"], row["year_to"]
    if not (low or high) or not row["dating"]:
        yield "missing_date"
    elif (low and high and low > high) or max(low or -9999, high or -9999) > 2026:
        yield "invalid_date"
    for key in ("height_cm", "width_cm", "depth_cm"):
        if not row.get(key):
            yield "missing_" + key
        elif not 20 <= row[key] <= 210:
            yield "implausible_" + key


def select(facts, decisions):
    """Stable selection with one object per inventory number and source image."""
    included, withheld, seen = {}, {}, {}
    for fact in facts:
        row = normalize(fact)
        key = row["id"]
        if key in included or key in withheld:
            raise ValueError("Duplicate source ID: " + key)
        errors = list(reasons(row))
        if key in decisions:
            errors.append(decisions[key])
        handles = [("accession", row["institution"], row["accession"].casefold()),
                   ("image_url", row["image_url"])]
        if row["image_sha256"]:
            handles.append(("image_sha256", row["image_sha256"]))
        if not errors:
            for handle in handles:
                if handle in seen:
                    errors.append("shared_" + handle[0] + ":" + seen[handle])
                    break
        if errors:
            withheld[key] = errors
        else:
            included[key] = row
            for handle in handles:
                seen[handle] = key
    return included, withheld
