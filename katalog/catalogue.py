"""Normalize terms and decide eligibility before processing a single model."""

import re
from urllib.parse import urlsplit

from .common import BRIEF_DATE, MUSEUMS, clean, join, safe_id, unique

TYPES = {
    "armchair": "Armstol", "stool": "Krakk", "child's chair": "Barnestol",
    "rocking chair": "Gyngestol", "folding chair": "Klappstol", "desk chair": "Kontorstol",
    "stacking chair": "Stablestol", "dining chair": "Spisestol", "lounge chair": "Lenestol",
    "side chair": "Sidestol", "swivel chair": "Svingstol", "chair": "Stol",
    "kneeling chair": "Knelestol", "corner chair": "Hjørnestol", "wing chair": "Øyrelappstol",
    "spindle-back chair": "Pinnestol", "Windsor chair": "Windsorstol", "sgabello": "Sgabello",
    "throne": "Trone", "hall chair": "Hallstol", "reading chair": "Lesestol",
    "reclining chair": "Kvilestol", "school chair": "Skulestol", "church chair": "Kyrkjestol",
    "sewing chair": "Systol", "slipper chair": "Låg, polstra stol",
    "library chair": "Bibliotekstol", "cantilever chair": "Frisvingar",
}
TYPE_PATTERNS = [
    ("child's chair", r"\bchild(?:ren)?\b|high ?chair|barnestol|kinderstoel|lasten|syöttötuoli"),
    ("throne", r"\bthrone\b|tronstol|valtaistuin|troonstoel|fauteuil de trône"),
    ("sgabello", r"\bsgabell[oi]\b"),
    ("stool", r"stool|tabouret|taboeret|taburetti|krakk|kruk|jakkara|palli|stol uten rygg|stol utan rygg"),
    ("rocking chair", r"rocking|schommelstoel|gyngestol|keinutuoli"),
    ("folding chair", r"folding|vouwstoel|klappstol|taittotuoli|kla(?:ffi|hvi)tuoli|\bpliante?\b"),
    ("stacking chair", r"stacking|stablestol|pinottava"),
    ("swivel chair", r"swivel|revolving chair|svingstol|draaistoel|kääntötuoli"),
    ("desk chair", r"(?:office|desk|writing) (?:arm)?chair|bureaustoel|kontorstol|työtuoli|toimistotuoli|"
                   r"fauteuil de bureau"),
    ("reclining chair", r"reclining (?:arm)?chair|recliner\b"),
    ("lounge chair", r"lounge chair|easy chair|lenestol|leunstoel|hvilestol|lepotuoli"),
    ("school chair", r"school chair|skolestol|skulestol|koulutuoli|pulpettituoli"),
    ("church chair", r"church chair|kyrkjestol|kerkstoel|kirkontuoli"),
    ("library chair", r"library chair|bibliotekstol|kirjastotuoli"),
    ("cantilever chair", r"cantilever(?:ed)? (?:arm)?chair|frisvingar|frisvinger"),
    ("reading chair", r"reading chair|lesestol|lukutuoli"),
    ("sewing chair", r"sewing chair|systol|ompelutuoli"),
    ("slipper chair", r"slipper chair"),
    ("hall chair", r"\bhall chair|hallstol"),
    ("Windsor chair", r"windsor(?:[- ](?:arm)?chair|stol|stoel|tuoli)"),
    ("spindle-back chair", r"spindle[- ]back (?:arm)?chair|pinnestol|pinnatuoli"),
    ("kneeling chair", r"kneeling chair|knestol|knelestol|polvituoli"),
    ("corner chair", r"corner chair|hjørnestol|hoekstoel|kulmatuoli"),
    ("wing chair", r"\bwing(?:back)? chair|chair, wing|ørelappstol|korvatuoli"),
    ("dining chair", r"dining (?:arm)?chair|eetkamerstoel|spisest|ruokasalin tuoli|ruokapöydän tuoli"),
    ("armchair", r"arm ?chair|chair, arm|armst[oø]|fauteuil|berg[eè]re|karmstol|armlehnstuhl|nojatuoli|käsinojallinen|elbow chair"),
    ("side chair", r"side ?chair|chair, side|sidestol"),
]
LABELS = [(group, re.compile(pattern, re.I)) for group, pattern in TYPE_PATTERNS]
SUBJECTS = [(group, re.compile(f"(?:{pattern})(?:s|t)?", re.I)) for group, pattern in TYPE_PATTERNS]


def seating_type(row):
    """Use the object label first. Only narrow source terms can refine a generic chair."""
    label = row["object_type"] + " · " + row["title"]
    for group, pattern in LABELS:
        if pattern.search(label):
            return group
    # Furniture classifications such as "tuolit ja jakkarat" (chairs and
    # stools) describe a broader class. Match a whole term in the fallback.
    terms = {term.casefold() for term in row["keywords"] + row["alternative_titles"] + row["part_types"]}
    if row["museum"] == "VA":
        # Specific terms from the opening designation or the part list, never
        # a broad department name such as Children & Childhood.
        explicit = " · ".join(term for term in sorted(terms)
                              if re.fullmatch(r"[\w '’-]{0,32}chairs?(?: for (?:a )?(?:young )?child(?:ren)?)?", term))
        if any("sgabello" in term for term in terms):
            return "sgabello"
        for group, pattern in LABELS:
            if pattern.search(explicit):
                return group
    for group, pattern in SUBJECTS:
        if group == "stool" and "tuolit" in terms:
            continue
        if group.casefold() in terms or any(map(pattern.fullmatch, terms)):
            return group
    return "chair"

# Conservative, multilingual search facets. Exact museum vocabulary stays separate.
MATERIALS = {
    "wood": r"wood|walnut|mahog[ao]n|cherry|maple|huang[ -]?hua[ -]?li|sycamore|birch|pine\b|poplar|beech|bamboo|ebony|"
            r"plywood|cedar|teak|elm\b|\boak\b|\bash\b|hickory|timber|trevirke|treverk|kryssfiner|\bfiner|"
            r"eik(?!ä)|bøk|bjørk|furu|\b(?:ask|tre|alm|gran|lind)\b|valnøtt|palisander|mahogni|"
            r"mdf|nøttetre|pæretre|willow|chestnut|linden|\bdeal\b|(?<!throug)hout|puu(?!vill)|koivu|mänty|"
            r"tammi\b|pyökki|kuusi|pähkinä|vaneri|leppä|jalava|saarni|mahonki|buksbom|jakaranda|lønn|"
            r"\byew\b|cypress|lövträd|broad-leaved trees|sweet gum|ibenholt|viilu|zebrano|padouk|"
            r"\b(?:bois|acajou|noyer|hêtre|palissandre|chêne|frêne|merisier|cerisier|ébène|buche|eiche|nussbaum|holz|sperrholz)\b",
    "metal": r"metal|stahl|steel|iron(?!wood)|copper|brass|alumini?um|bronze|silver|(?<!poly)chrome|chromium|"
             r"stål|(?<!k)jern(?!yl)|chickenwire|messing|kopar|kobber|sølv|krom|staal|ijzer|zinc|teräs|"
             r"rauta|messinki|metalli|kupari|bronse|pronssi|\bzink\b|pewter|gold leaf|gullblad|"
             r"\b(?:métal|cuivre|laiton|kupfer|zinn)\b",
    "textile": r"texti|teksti|cloth|silk(?!eeik)|wool|velvet|cotton(?!wood)|tapestr|\blinen|fabric(?!ation)|"
               r"damask|brocade|satin(?!wood|ised)|plysj|velour|canvas|fløyel|bomull|\bull\b|broder|stoff|"
               r"\blin\b|kangas|vill(?:a|ainen)|sametti|puuvilla|mockado|satiini|frotee|\bripsi\b|plush|"
               r"embroidery|needlework|plyysi|moquette|jersey|webbing|\bserge\b|\bfelt\b|huopa|"
               r"\b(?:reps|damas|lampas|soie|tapisserie)\b",
    "leather": r"\bcuir\b(?! et skaï)|(?<!faux )(?<!imitation )(?<!artificial )(?<!synthetic )leather(?!ette|-cloth)|"
               r"hide\b|skinn|(?<!kunst)lær|leder|leer\b|(?<!teko)(?<!keino)nahka",
    "synthetic leather": r"(?:faux|imitation|artificial|synthetic) leather|leatherette|leather-cloth|"
                         r"(?:teko|keino)nahka|kunstlær|naugahyde",
    "plant fibre": r"rattan|cane(?:d|work)?\b|caning|wicker|rush(?:work)?\b|reed\b|straw|raffia|bast\b|"
                   r"fiber cord|plant fib|rotting|rottink|siv\b|halm|bambus(?!imit)|olki|ruoko|punos|"
                   r"\b(?:riet|binsen)\b|kasvimateriaali|vegetabilske fibre|hemp|\bstrå\b",
    "polymer": r"polykarbonat|aramid|epoxy|\bABS\b|plastic|plast|poly(?:prop|eth|est|ure|amid|carb)|acrylic|acryl|rubber|nylon|\bpvc\b|"
               r"resin|vinyl|fibreglass|fiberglass|gummi|muovi|kumi\b|bakeli|polythene|latex|syntetiske fibre",
    "padding": r"upholster|padded|stuffed|foam|horse ?hair|hestetagl|polstr|stopp|skum|fyll|pehmuste|jouhi|vaahtomuovi",
    "glass": r"\bglass\b|\bglas\b|\blasi\b",
    "composite": r"composite|maderon|carbon core|karbonfiber",
    "paper": r"paper|papier|papir|papp\b|cardboard|pahvi",
    "stone": r"marble|granite|stone\b|marmor|\bstein\b|\bkivi\b",
    "ceramic": r"earthenware|ceramic|stoneware|pottery|porcelain|kerami|porselen|faience|fajanse",
    "bone and ivory": r"\bbone\b|ivory(?![- ]colou?r)|elfenben|elfenbein|norsunluu|\bknochen\b",
    "horn and antler": r"\b(?:horns?|antlers?|gevir|sarvi|sarvet|gewei)\b",
    "shell": r"mother[- ]of[- ]pearl|tortoise[- ]?shell|perlemor",
    "surface finish": r"\bgild(?:ed|ing)\b|\bgilt\b|lacquer|gesso|\bstain(?:ed)?\b|\bpaint(?:ed|ing)?\b|"
                      r"maling|forgylt|lakkert|maalattu|maali\b|lakattu|polychrome|\b(?:doré|bois peint|gebeizt|bemalt)\b",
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
    if re.search(r"\b(ca|c|circa|about|possibly|antagelig|omkring|approx|noin|arvio|um)\b|\bn\.|\?", label):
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
    if row["museum"] == "VA" and any(e["role"] == BRIEF_DATE for e in row["date_events"]):
        # A second reading from the description is for comparison only.
        row["date_note"] = "structured_date_preferred"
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
    if row["museum"] == "MKG" and row["date_source"] == "MKG · Entwurf":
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
    for key in ("record_created", "production_type"):
        row[key] = row.get(key) or None
    for key in ("part_numbers", "part_types", "other_numbers", "related_objects",
                "term_links", "associated_entities", "history_events", "bibliography"):
        row[key] = row.get(key) or []
    if row["museum"] == "CH":
        row["object_type"] = re.sub("^furniture, Decorative Arts, ", "", row["object_type"], flags=re.I)
    kind = seating_type(row)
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
