"""Normalize terms and decide eligibility before processing a single model."""

import re
from urllib.parse import urlsplit

from .common import MUSEUMS, clean, join, safe_id, unique

TYPES = {
    "armchair": "Armstol", "stool": "Krakk", "child's chair": "Barnestol",
    "rocking chair": "Gyngestol", "folding chair": "Klappstol", "desk chair": "Kontorstol",
    "stacking chair": "Stablestol", "dining chair": "Spisestol", "lounge chair": "Lenestol",
    "side chair": "Sidestol", "swivel chair": "Svingstol", "chair": "Stol",
    "kneeling chair": "Knelestol", "corner chair": "Hjørnestol", "wing chair": "Øyrelappstol",
}
TYPE_PATTERNS = [
    ("child's chair", r"child|high ?chair|barnestol|kinderstoel|lasten|syöttötuoli"),
    ("stool", r"stool|tabouret|taboeret|krakk|kruk|jakkara|palli|stol uten rygg|stol utan rygg"),
    ("rocking chair", r"rocking|schommelstoel|gyngestol|keinutuoli"),
    ("folding chair", r"folding|vouwstoel|klappstol|taittotuoli"),
    ("stacking chair", r"stacking|stablestol|pinottava"),
    ("swivel chair", r"swivel|svingstol|kääntötuoli"),
    ("desk chair", r"office chair|desk chair|writing (?:arm)?chair|bureaustoel|kontorstol|työtuoli"),
    ("kneeling chair", r"kneeling chair|knestol|knelestol|polvituoli"),
    ("corner chair", r"corner chair|hjørnestol|hoekstoel|kulmatuoli"),
    ("wing chair", r"wing(?:back)? chair|chair, wing|ørelappstol|korvatuoli"),
    ("dining chair", r"dining chair|eetkamerstoel|spisest|ruokasalin tuoli|ruokapöydän tuoli"),
    ("armchair", r"arm ?chair|chair, arm|armst[oø]|fauteuil|berg[eè]re|karmstol|nojatuoli|käsinojallinen|elbow chair"),
    ("lounge chair", r"lounge chair|easy chair|lenestol|leunstoel"),
    ("side chair", r"side ?chair|chair, side|sidestol"),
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
    if r["year_from"] is None:
        return "upper_bound"
    if r["year_to"] is None:
        return "lower_bound"
    if re.search(r"\b(ca|c|circa|about|possibly|antagelig|omkring|approx|noin|arvio)\b|\bn\.|\?", label):
        return "approximate"
    if re.search(r"century|tallet|luku|luvu|\d-l\.|\b\d{3}0['’]?s\b", label):
        return "period"
    if r["year_to"] and r["year_from"] != r["year_to"]:
        return "range"
    return "year"


def reconcile_date(row):
    """Keep source and search values side by side when the label conflicts."""
    row["source_dating"] = row["dating"]
    row["source_year_from"], row["source_year_to"] = row["year_from"], row["year_to"]
    row["date_note"] = None
    if row["museum"] == "NM":
        row["year_from"], row["year_to"] = nm_dates(row["dating"])
        row["date_source"] = "Nasjonalmuseet · Datering"
    if row["museum"] == "FI":
        # An era subject can refer to the design. creation_daterange is
        # more specific to this physical object. Retain both observations.
        match = re.fullmatch(r"(\d{4})(-l\.)?", row["dating"])
        if match and row["year_from"] and row["year_to"]:
            start = int(match[1])
            end = start + (9 if match[2] else 0)
            if start > row["year_to"] or end < row["year_from"]:
                row["date_note"] = "era_differs_from_creation_range"
                row["dating"] = "–".join(unique([row["year_from"], row["year_to"]]))
        events = [v for v in row["date_events"] if v["role"] == "valmistus"]
        if len(events) == 1:
            label = events[0]["label"]
            if label != row["source_dating"] and not row["date_note"]:
                row["date_note"] = "production_event_preferred"
            start, end = events[0]["year_from"], events[0]["year_to"]
            if start and end and (start, end) != (row["year_from"], row["year_to"]):
                row["year_from"], row["year_to"] = start, end
                row["date_note"] = "production_event_preferred"
            row["dating"] = label
            row["date_source"] = "Finna · LIDO valmistus · creation_daterange"
        elif any(v["role"] == "suunnittelu" for v in row["date_events"]):
            row["date_source"] = "Finna · LIDO suunnittelu"
            row["date_note"] = "design_date_only"
    if (row["id"] == "MET-460620" and row["year_from"] == row["year_to"] == 15 and
            row["dating"] == "15th or 16th century (textiles) and 16th century, second half (woodwork)"):
        # The numeric museum field contains a century number. Follow the
        # published dating of the wooden chair, excluding earlier textiles.
        row.update(year_from=1551, year_to=1600, date_source="objectDate · woodwork",
                   date_note="woodwork_from_century_label")
    row["date_kind"] = date_kind(row)


def medium_terms(medium):
    """Split a museum's own medium field, keeping parenthetical qualifications."""
    terms, start, level = [], 0, 0
    for i, char in enumerate(medium):
        if char in "([":
            level += 1
        elif char in ")]":
            level = max(0, level - 1)
        elif char in ",;" and level == 0:
            terms.append(medium[start:i])
            start = i + 1
    terms.append(medium[start:])
    return unique(re.sub(r"^and\s+", "", x.strip(), flags=re.I) for x in terms)


def normalize(fact):
    row = dict(fact)
    safe_id(row["id"])
    reconcile_date(row)
    # The Met's API can supply literal spaces in image filenames. Preserve
    # pre-escaped octets and the original API response in the input snapshot.
    for field in ("image_url", "archived_image_url", "museum_url", "museum_model_url",
                  "record_url", "image_rights"):
        if row.get(field):
            row[field] = row[field].replace(" ", "%20")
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
    row["medium"] = medium or join(materials) or None
    row["materials_source"] = "indexed" if materials else "medium"
    row["materials"] = materials or medium_terms(medium or "")
    terms = join(materials + [medium])
    row["material_groups"] = [group for group, pattern in TAGS if pattern.search(terms)]
    people = []
    for maker in row["makers"]:
        name = maker["name"]
        if name and not UNKNOWN.fullmatch(name) and maker not in people:
            people.append(maker)
    names = [m["name"].casefold() for m in row["makers"] if m["name"]]
    row["maker_status"] = ("named" if people else
                           "anonymous" if any(s in {"anonymous", "anonym", "anoniem"} for s in names)
                           else "unidentified" if names else "unrecorded")
    row["makers"] = people
    row["places"] = unique(p for p in row["places"] if p.strip("| ") and not UNKNOWN.fullmatch(p))
    row["place_relations"] = [p for p in row["place_relations"] if p["name"] in row["places"]]
    if not row["places"]:
        row["place_roles"] = []
    row["material_authorities"] = [x for x in row["material_authorities"] if x["name"] in row["materials"]]
    row["location_status"] = ("recorded" if row["places"] else
                              "culture_only" if row["culture"] else "unrecorded")
    row["image_sha256"] = row.get("image_sha256")
    row["archived_image_url"] = row.get("archived_image_url")
    row["object_rights"] = row.get("object_rights") or None
    row["object_rights_holders"] = unique(row.get("object_rights_holders"))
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
        if parts.scheme != "https" or not parts.netloc or re.search(r"\s", row[field]):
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
