"""Index the explicit seating terms used by the cataloguing institution.

The first match remains the primary type. A source can identify both an
armchair and a folding chair in a single phrase. Keep an exact citation for
each type so the two searches can lead back to the same accession.
"""

import re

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
    "Viennese chair": "Wienarstol", "conference chair": "Møtestol",
    "cinema chair": "Kinostol", "bridal chair": "Brurestol", "bishop's chair": "Bispestol",
    "slat-back chair": "Stol med spiler i ryggen", "high-back chair": "Høgrygga stol",
    "Gripsholm chair": "Gripsholmstol", "captain's chair": "Kapteinsstol",
    "ceremonial chair": "Seremonistol", "commode chair": "Toalettstol",
    "folding stool": "Klappkrakk", "backstool": "Ryggkrakk",
}
TYPE_PATTERNS = [
    ("child's chair", r"\bchild(?:ren)?\b|high ?chair|booster seat|barnestol|kinderstoel|kinderhochsessel|lasten|lapsen tuoli|syöttötuoli"),
    ("throne", r"\bthrone\b|tronstol|valtaistuin|troonstoel|fauteuil de trône"),
    ("sgabello", r"\bsgabell[oi]\b"),
    ("backstool", r"\bbackstool"),
    ("stool", r"(?<!back)stool|tabouret|taboeret|taburetti?|barstol|baarituoli|barhocker|barkruk|krakk|kruk|hocker\b|jakkara|palli|stol uten rygg|stol utan rygg"),
    ("rocking chair", r"rocking|schommelstoel|gyngestol|keinutuoli"),
    ("folding stool", r"\bfolding stool|stool, folding|tabouret pliant|klappkrakk|taittojakkara"),
    ("folding chair", r"\bfolding(?! stools?)|vouwstoel|klapstoel|klappstol|taittotuoli|"
                      r"kla(?:ffi|hvi)tuoli|\bpliante?\b"),
    ("stacking chair", r"stacking|stablestol|pinottava"),
    ("swivel chair", r"swivel|revolving chair|svingstol|draaistoel|kääntötuoli"),
    ("desk chair", r"(?:office|desk|writing) (?:arm)?chair|bureaustoel|kontorstol|skrivebordstol|työtuoli|toimistotuoli|kirjoituspöydän ?tuoli|"
                   r"fauteuil de bureau"),
    ("Viennese chair", r"\bwieniläistuoli|wien[ae]rstol|viennese chair"),
    ("Gripsholm chair", r"\bgripsholm(?:in)?tuoli|gripsholmstol|gripsholm chair"),
    ("conference chair", r"conference chair|neuvottelutuoli|møtestol"),
    ("cinema chair", r"cinema (?:seat|chair)|kinostol|elokuvateatterin (?:puinen )?tuoli"),
    ("bridal chair", r"bridal chair|morsiustuoli|bru(?:re|de)stol"),
    ("bishop's chair", r"bishop['’]s chair|piispantuoli|bispestol"),
    ("captain's chair", r"captain['’]s chair|kapteenintuoli|kapteinsstol"),
    ("ceremonial chair", r"ceremonial chair|seremonistol"),
    ("commode chair", r"commode chair|toalettstol"),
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
    ("corner chair", r"corner (?:arm)?chair|hjørnestol|hoekstoel|kulmatuoli"),
    ("wing chair", r"\bwing(?:back)? chair|chair, wing|ørelappstol|korvatuoli"),
    ("dining chair", r"dining (?:arm)?chair|chair, from a (?:[\w-]+ )?dining room suite|eetkamerstoel|"
                      r"spise(?:stue|stove)?stol|ruokasalin tuoli|ruokapöydän tuoli"),
    ("slat-back chair", r"slat[- ]back(?:ed)? (?:arm)?chair|säleselkäinen tuoli"),
    ("high-back chair", r"high[- ]back(?:ed)? (?:arm)?chair|stoel met (?:een )?hoge rug|hø[yg]rygg[ae]t? stol"),
    ("armchair", r"arm ?chair|chair, arm|armstoel(?:en)?|armst[oø]l|fauteuil|berg[eè]re|karmstol|"
                 r"armlehn(?:stuhl|sessel)|nojatuoli|käsinojallinen|elbow chair"),
    ("side chair", r"side ?chair|chair, side|sidestol"),
]
LABELS = [(group, re.compile(pattern, re.I)) for group, pattern in TYPE_PATTERNS]
SUBJECTS = [(group, re.compile(f"(?:{pattern})(?:s|t)?", re.I)) for group, pattern in TYPE_PATTERNS]


VA_TERM = re.compile(r"[\w '’-]{0,32}chairs?(?: for (?:a )?(?:young )?child(?:ren)?| wood)?", re.I)


def primary_type(terms):
    return terms[0]["label_en"] if terms else "chair"


def type_terms(row):
    """Give each specific type one exact, ordered source string as evidence."""
    result = {}

    def add(label, field, text):
        result.setdefault(label, dict(label_en=label, label_nn=TYPES[label],
                                      source_field=field, matched_text=text))

    # Match a source phrase, never the boundary between title and object name.
    for label, pattern in LABELS:
        for field in ("object_type", "title"):
            if pattern.search(row[field]):
                add(label, field, row[field])
                break

    terms = [(field, text) for field in ("part_types", "alternative_titles", "keywords")
             for text in row[field]]
    if row["museum"] == "VA":
        # An opening designation or a chair part term can name a more
        # specific form. A department like Children & Childhood cannot.
        phrases = [(field, text) for field, text in terms if VA_TERM.fullmatch(text)]
        for field, text in terms:
            if re.search(r"\bsgabell[oi]\b", text, re.I):
                add("sgabello", field, text)
        for label, pattern in LABELS:
            for field, text in phrases:
                if pattern.search(text):
                    add(label, field, text)
                    break

    # Broad classes such as "tuolit ja jakkarat" cover chairs AND stools.
    # Use complete controlled terms here, including the Finnish plural.
    chair_group = any(text.casefold() == "tuolit" for _, text in terms)
    for label, pattern in SUBJECTS:
        if label in result or (label == "stool" and chair_group):
            continue
        for field, text in terms:
            word = text.removesuffix(" (Faguttrykk)") if row["museum"] == "NM" else text
            if word.casefold() == label.casefold() or pattern.fullmatch(word):
                add(label, field, text)
                break
    if "folding stool" in result:
        # The same record may say "pliant" or "Stool, folding".
        result.pop("folding chair", None)
    return list(result.values())
