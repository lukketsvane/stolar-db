"""Normalize terms and decide eligibility before processing a single model."""

import re
from urllib.parse import urlsplit

from .common import BRIEF_DATE, MUSEUMS, clean, join, safe_id, unique
from .met_dates import interpretation as met_component_dates
from .seating import TYPES, primary_type, type_terms


def seating_type(row):
    """The first explicit term or the generic catalogue class."""
    return primary_type(type_terms(row))


# Conservative, multilingual search facets. Exact museum vocabulary stays separate.
MATERIALS = {
    "wood": r"wood|walnut|mahog[ao]n|cherry|maple|huang[ -]?hua[ -]?li|sycamore|birch|pine\b|poplar|beech|bamboo|ebony|"
            r"plywood|cedar|teak|elm\b|\boak\b|\bash\b|hickory|timber|trevirke|treverk|kryssfiner|\bfiner|"
            r"eik(?!ä)|bøk|bjørk|furu|kirsebær(?:tre)?\b|\b(?:ask|tre|alm|gran|lind|beiset or)\b|valnøtt|palisander|mahogni|"
            r"mdf|nøttetre|pæretre|willow|chestnut|linden|\b(?:aspen|haapa|bjerk|paju|løvtre|purpleheart)\b|"
            r"\bdeal\b|(?<!throug)hout|puu(?!vill)|koivu|mänty|"
            r"tammi\b|pyökki|kuusi|pähkinä|vaneri|leppä|jalava|saarni|mahonki|buksbom|jakaranda|lønn|"
            r"\b(?:puinen|jalopuinen|mahongista|tamminen|tammea|höylätystä laudasta)\b|"
            r"\byew\b|cypress|lövträd|broad-leaved trees|sweet gum|ibenholt|viilu|zebrano|padouk|"
            r"\b(?:bois|acajou|noyer|hêtre|palissandre|chêne|frêne|merisier|cerisier|ébène|buche|eiche|nussbaum|holz|sperrholz)\b",
    "metal": r"metal|stahl|steel|iron(?!wood)|copper|brass|alumini?um|bronze|silver|(?<!poly)chrome|chromium|"
             r"stål|(?<!k)jern(?!yl)|chickenwire|messing|kopar|kobber|sølv|krom|staal|ijzer(?!hout)|zinc|teräs|"
             r"rauta|messinki|metalli|kupari|bronse|pronssi|\bzink\b|pewter|gold leaf|gullblad|"
             r"\b(?:métal|cuivre|laiton|kupfer|zinn)\b",
    "textile": r"texti|teksti|cloth|silk(?!eeik)|wool|velvet|fluweel|cotton(?!wood)|tapestr|\blinen|fabric(?!ation)|"
               r"damask|brocade|satin(?!wood|ised)|plysj|velour|canvas|fløyel|bomull|\bull\b|broder|stoff|"
               r"\blin\b|kangas|vill(?:a|ainen)|sametti|puuvilla|kanvas|mockado|satiini|frotee|\bripsi\b|plush|"
               r"embroidery|needlework|plyysi|moquette|jersey|webbing|\bserge\b|\bfelt\b|huopa|"
               r"\b(?:sametilla|(?:verhoilu)?kankaalla)\b|"
               r"\b(?:reps|damas|lampas|soie|tapisserie)\b",
    "leather": r"\bcuir\b(?! et skaï)|(?<!faux )(?<!imitation )(?<!artificial )(?<!synthetic )leather(?!ette|-cloth)|"
               r"hide\b|skinn|(?<!kunst)lær|leder|(?<!kunst)leer\b|(?<!teko)(?<!keino)(?<!bergamoid)nahka",
    "synthetic leather": r"(?:faux|imitation|artificial|synthetic) leather|leatherette|leather-cloth|"
                         r"(?:teko|keino)nahka|kunstlær|kunstleer|naugahyde",
    "plant fibre": r"rattan|cane(?:d|work)?\b|caning|wicker|rush(?:work)?\b|reed\b|straw|raffia|bast\b|"
                   r"fiber cord|plant fib|rotting|rottink|juutti|\bpalme\b|rotan\b|siv\b|halm|bambus(?!imit)|olki|ruoko|punos|"
                   r"\b(?:riet|binsen)\b|kasvimateriaali|vegetabilske fibre|hemp|\bstrå\b",
    "polymer": r"polykarbonat|aramid|epoxy|\bABS\b|plastic|plast|poly(?:prop|eth|est|ure|amid|carb)|acrylic|acryl|rubber|nylon|\bpvc\b|"
               r"resin|vinyl|fibreglass|fiberglass|lasikuitu|gummi|muovi|kumi\b|bakeli|polythene|latex|syntetiske fibre|tekokuitu|pleksiglass|melamin",
    "padding": r"upholster|padded|stuffed|foam|horse ?hair|hestetagl|polstr|stopp|skum|fyll|pehmuste|jouhi|vaahtomuovi",
    "glass": r"\bglass\b|\bglas\b|\blasi\b",
    "composite": r"composite|maderon|carbon core|karbonfiber",
    "paper": r"paper|papier|papir|papp\b|cardboard|pahvi",
    "stone": r"marble|granite|stone\b|marmor|\bstein\b|\bkivi\b",
    "ceramic": r"earthenware|ceramic|stoneware|pottery|porcelain|kerami|porselen|faience|fajanse",
    "bone and ivory": r"\bbone\b|ivory(?![- ]colou?r)|elfenben|elfenbein|norsunluu|\bknochen\b",
    "horn and antler": r"\b(?:horns?|antlers?|gevir|sarvi|sarvet|gewei)\b",
    "shell": r"mother[- ]of[- ]pearl|tortoise[- ]?shell|perlemor|helmiäinen",
    "surface finish": r"\bgild(?:ed|ing)\b|\bgilt\b|lacquer|gesso|\bstain(?:ed)?\b|\bpaint(?:ed|ing)?\b|"
                      r"maling|forgylt|lakkert|lakket|fernissert|beiset|maalattu|maali\b|lakattu|petsattu|polychrome|"
                      r"\b(?:rød|brun|sort|svart|dekorbe|be)?malt\b|\b(?:doré|bois peint|gebeizt)\b",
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


# Keep the museum's original dates and distinguish the design from the example
# on view. Untyped years have no implied role. "produskjon" occurs in the source.
NM_YEAR = r"(?:mellom )?\d{4}(?:(?: og |[-–/])(?:\d{4}|\d{2}))?"
NM_EVENT = re.compile(
    rf"(?P<date>{NM_YEAR}) \((?P<role>design|dette eksemplar|design og produksjon|"
    r"prod|produskjon|produksjon|produsert|nyproduksjon|lisensproduksjon i Norge|"
    r"katalog|bearbeiding|vevdesign|møblement)\)"
    rf"|\((?P<design>design(?:et)?) (?P<inside>{NM_YEAR})\)", re.I)
NM_PRODUCTION = {"dette eksemplar", "prod", "produskjon", "produksjon", "produsert",
                 "nyproduksjon", "lisensproduksjon i norge", "design og produksjon"}


def nm_years(text):
    years = re.findall(r"\d+", text)
    start, end = years[0], years[-1]
    if len(end) == 2:
        end = start[:2] + end
        if end < start:
            return int(start), None
    return int(start), int(end)


def nm_events(label):
    """Quote the original dated phrases, including embedded design dates."""
    events = []
    text = clean(label)
    for match in NM_EVENT.finditer(text):
        role = (match["role"] or match["design"]).lower()
        start, end = nm_years(match["date"] or match["inside"])
        qualifier = re.search(r"\b(?:ca\.|antagelig|antakelig|omkring)\s*$", text[:match.start()], re.I)
        events.append(dict(label=match.group().strip("()") if match["inside"] else match.group(),
                           role=role, year_from=start, year_to=end,
                           qualifier=qualifier.group().strip() if qualifier else None))
    return events


def nm_dates(label):
    """Parse Norwegian production dates, leaving ambiguity in the display label."""
    text = clean(label).lower()
    production = [e for e in nm_events(text) if e["role"] in NM_PRODUCTION]
    if len(production) == 1:
        return production[0]["year_from"], production[0]["year_to"]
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
    span = re.match(r"\d{4}(?: \(design\))?\s*(?:og|–|-)\s*(?:\d{4}|\d{2})\b", text[first.start():])
    if span:
        return nm_years(span[0])
    return value, value


def date_kind(r):
    label = r["dating"].lower()
    if r["year_from"] is None:
        return "upper_bound"
    if r["year_to"] is None:
        return "lower_bound"
    if re.search(r"\b(ca|c|circa|about|around|possibly|antagelig|omkring|approx|noin|arvio|um)\b|\bn\.|\?", label):
        return "approximate"
    if re.search(r"centur(?:y|ies)|tallet|luku|luvu|\d-l\.|\b\d{3}0['’]?s\b", label):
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
        events = row["date_events"] = nm_events(row["dating"])
        if len(events) > 1 and sum(e["role"] in NM_PRODUCTION for e in events) == 1:
            row["date_note"] = "production_event_preferred"
        elif events and events[0]["role"] == "design" and row["dating"].startswith(events[0]["label"]):
            if all(e["role"] in ("design", "katalog") for e in events) and (
                    len(events) > 1 or events[0]["label"] == row["dating"]):
                row["date_note"] = "design_date_only"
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
    if ((row["museum"] == "MKG" and row["date_source"] == "MKG · Entwurf")
            or (row["museum"] == "MV" and row["date_source"] == "MV · objectSummary · design")):
        row["date_note"] = "design_date_only"
    if row["museum"] == "MET" and row["dating"] and row.get("date_source") == "objectDate":
        row.update(met_component_dates(row["dating"], row["source_year_to"]))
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


def alder_term(row):
    """Only the stand-alone Norwegian index heading identifies alder unambiguously."""
    if row.get("museum") == "NM" and row["materials_source"] == "indexed":
        return next((m for m in row["materials"] if m.casefold() == "or"), None)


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
    row["type_terms"] = type_terms(row)
    kind = primary_type(row["type_terms"])
    row.update(type_en=kind, type=TYPES[kind])
    materials = unique(m for m in row["materials"] if not UNKNOWN.fullmatch(m))
    medium = row.get("medium")
    if row["museum"] == "VA" and medium:
        # Inline italics can end within a word. Keep the original markup in
        # the observation, and index the museum's visible text here.
        medium = re.sub(r"</?i>", "", medium).replace("Hualiwood", "Huali wood")
    if UNKNOWN.fullmatch(medium or ""):
        medium = None
    row["medium"] = medium or join(materials) or None
    row["materials_source"] = "indexed" if materials else "medium"
    row["materials"] = materials or medium_terms(medium or "")
    terms = join(materials + [medium])
    row["material_groups"] = [group for group, pattern in TAGS if pattern.search(terms)]
    if alder_term(row) and "wood" not in row["material_groups"]:
        row["material_groups"].insert(0, "wood")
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
