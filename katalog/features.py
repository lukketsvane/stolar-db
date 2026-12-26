"""Short furniture terms in fields explicitly describing the museum object.

A mention is searchable evidence, not a classification of the entire chair.
We retain the exact words for each match, never the surrounding descriptions.
"""

from functools import lru_cache
import re

from .common import FACTS, by_id, read_rows


DESCRIPTIONS = {
    "VA": "physicalDescription",
    "RM": "referred_to_by",
    "FI": "objectDescriptionSet",
    "CH": "notes",
    "NMAAHC": "notes",
}

# English and Norwegian Nynorsk are display labels. Each pattern is matched
# against the original description, with word boundaries and preserved case.
TERMS = (
    ("H-stretcher", "H-forma stag mellom beina",
     r"h[ -](?:form|shaped) stretchers?|h-vormige? kruis|h-tuki(?:ristikko)?"),
    ("X-stretcher", "X-forma stag mellom beina",
     r"x[ -](?:form|shaped) stretchers?|x-vormige? kruis|x-tuki(?:ristikko)?"),
    ("cross stretcher", "kryss-stag mellom beina", r"cross[ -]stretchers?|crossed stretchers?"),
    ("turned stretchers", "dreia stag mellom beina", r"turned stretchers?|sorvatut tukipienat"),
    ("cabriole legs", "kabriolbein", r"cabriole (?:(?:front|back|rear|fore) ?)?legs?|cabriole (?:fore|hind)legs"),
    ("sabre legs", "sabelbein", r"sab(?:re|er) (?:back |front |rear )?legs?|sabelvormige (?:achter|voor)?poten|"
                              r"(?:etu|taka)?sapelijalat"),
    ("turned legs", "dreia bein", r"turned (?:front |back |rear |fore )?legs?|gedraaide (?:voor|achter)?poten|"
                                 r"sorvatut (?:etu|taka)?jalat"),
    ("spiral legs", "spiralforma bein", r"spiral(?:ly)?[ -](?:turned |twisted )?legs?|"
                                      r"geslingerde (?:voor|achter)?poten|kierresorvatut (?:etu|taka)?jalat"),
    ("fluted legs", "kannelerte bein", r"fluted (?:front |back |rear )?legs?|gecanneleerde (?:voor|achter)?poten|"
                                      r"kanneloidut (?:etu|taka)?jalat"),
    ("tapering legs", "avsmalnande bein", r"taper(?:ing|ed) (?:front |back |rear )?legs?|"
                                         r"toelopende (?:voor|achter)?poten|kapenevat (?:etu|taka)?jalat"),
    ("square legs", "firkanta bein", r"square(?:[ -]section(?:ed)?)? (?:front |back |rear )?legs?|"
                                     r"vierkante (?:voor|achter)?poten|neliönmuotoiset (?:etu|taka)?jalat"),
    ("splayed legs", "skråstilte bein", r"splayed (?:front |back |rear )?legs?|legs splayed"),
    ("raked rear legs", "bakbein som skrår bakover", r"raked (?:back|rear) legs?"),
    ("curved legs", "bøygde bein", r"curved (?:front |back |rear )?legs?|gebogen (?:voor|achter)?poten|"
                                  r"kaartuvat (?:etu|taka)?jalat"),
    ("S-shaped legs", "S-forma bein", r"s[ -]shaped (?:front |back |rear )?legs?|s-vormige (?:voor|achter)?poten"),
    ("ball and claw feet", "kloføter med kule", r"(?:ball[ -]and[ -]claw|claw[ -]and[ -]ball)(?: feet| foot)?|klauw met bol"),
    ("paw feet", "labbar", r"(?:lion(?:'s|s')? )?paw (?:feet|foot)"),
    ("pad feet", "flate skiveføter", r"pad (?:feet|foot)"),
    ("ball feet", "kuleføter", r"ball (?:feet|foot)|bolvoeten|pallojalat"),
    ("castors", "møbelhjul", r"cast[eo]rs?|zwenkwielen|messing wielen"),
    ("drop-in seat", "laus seteramme", r"drop[ -]in seats?|loose seat frames?"),
    ("cane seat", "rottingfletting i setet", r"cane(?:d|work)? seats?|seat (?:is )?caned|rottinki-istuin"),
    ("rush seat", "sivsete", r"rush seats?|rush[ -]seated|rush seating"),
    ("leather seat", "lêrsete", r"leather seats?|leren zitting|nahkaistuin"),
    ("upholstered seat", "trekt sete", r"upholstered seats?|seats? (?:is |are )?upholstered|beklede zitting|"
                                       r"zitting is bekleed|verhoiltu istuin|istuin (?:on )?verhoiltu"),
    ("padded seat", "polstra sete", r"padded seats?|pehmustettu istuin|istuin (?:on )?pehmustettu"),
    ("plywood seat", "sete av kryssfiner", r"plywood seats?|vaneri-istuin"),
    ("seat cushion", "setepute", r"seat cushions?|zitkussens?|istuintyyny"),
    ("round seat", "rundt sete", r"(?:circular|round) seats?|ronde zitting|pyöreä istuin"),
    ("trapezoidal seat", "trapesforma sete", r"trapezoidal seats?|trapeziumvormige zitting"),
    ("open back", "open rygg", r"open(?:work|[ -]framed)? backs?|opengewerkte rug"),
    ("ladder back", "stigerygg", r"ladder[ -]backs?|ladder-backed"),
    ("spindle back", "pinnerygg", r"spindle[ -]backs?|spindle-backed|pinnaselkänoja|pinnaselkämys"),
    ("caned back", "rottingfletting i ryggen", r"cane(?:d|work)? backs?|back (?:is )?caned"),
    ("upholstered back", "trekt rygg", r"upholstered backs?|back (?:is )?upholstered|beklede rug|"
                                       r"verhoiltu selkänoja|selkänoja (?:on )?verhoiltu"),
    ("pierced splat", "gjennombroten ryggfjøl", r"pierced (?:central )?splats?|openwork splats?"),
    ("back splat", "ryggfjøl", r"(?:central |back )?splats?|(?:balusteri)?selkälauta"),
    ("arched crest rail", "boga toppstykke", r"arched (?:crest|top) rail|kaareva hartialauta"),
    ("high back", "høg rygg", r"high[ -]backs?|high-backed|hoge rug|korkea selkänoja"),
    ("oval back", "oval rygg", r"oval[ -]backs?|ovale rug|soikea selkänoja"),
    ("shield back", "skjoldforma rygg", r"shield(?:[ -]shaped)?[ -]backs?"),
    ("curved back", "bøygd rygg", r"curv(?:ed|ing) backs?|gebogen rug|kaareva selkänoja"),
    ("raked back", "skråstilt rygg", r"raked backs?|back raked"),
    ("panel back", "panelrygg", r"panel(?:led|ed)? backs?|panel-backed"),
    ("armrests", "armlene", r"arm[ -]?rests?|arm supports?|armleggers?|käsinojat|armlener|armlene"),
    ("writing arm", "skriveplate", r"writing[ -]arms?|writing[ -]tablets?|writing surfaces?"),
    ("swivel base", "svingunderstell", r"swivel (?:base|mechanism|chair|seat)|revolving (?:seat|chair)|draaistoel|svingstol"),
    ("folding frame", "samanleggbar ramme", r"folding (?:frame|stool|armchair|chair)s?|vouwstoel|klapstoel|klappstol|klappkrakk|taittotuoli"),
    ("tubular steel", "stålrøyr", r"tubular steel|steel tub(?:es?|ing)|stålr(?:ør|øyr)(?:stol)?|"
                                   r"stahlrohr(?:stuhl)?|stalen buizen|teräsputki"),
    ("stacking chair", "stablestol", r"stack(?:ing|able) (?:arm)?chairs?|stablestol|stabelstol"),
    ("cantilever frame", "utkraga ramme", r"cantilever(?:ed)? (?:frame|base|armchair|chair)s?"),
)

PATTERN = re.compile(r"(?<!\w)(?:" + "|".join(f"({pattern})" for _, _, pattern in TERMS) + r")(?!\w)", re.I)
NEGATIVE = re.compile(
    r"(?:\b(?:no|not|without|lacking|removed|missing|formerly|unlike|geen|zonder|ei|ilman|puuttuu)|"
    r"\b(?:lost|replaced|originally) (?:the|its)|earlier|evidence of|formerly fitted with|"
    r"at one time been fitted with|former fixing of|originally held)\s+"
    r"(?:(?:a|an|the|any|its|their|original|brass|metal|een|de|het) )*$",
    re.I,
)
ABSENT = re.compile(
    r"^[ ,(]*(?:and (?:left|right) stretcher )?(?:(?:is|are|now|were|was|on|since) ){0,2}"
    r"(?:missing|lost|removed|absent|puuttuu|puuttuvat|ontbreekt|ontbreken)\b", re.I,
)
MODIFIER = re.compile(r"^ (?:leg|rail|splat|post|stile|spindle)s?\b", re.I)


def extract(text):
    """Yield only the matched words. Skip explicit negation and missing parts."""
    for m in PATTERN.finditer(text):
        before, after = text[max(0, m.start()-120):m.start()], text[m.end():m.end()+100]
        if NEGATIVE.search(before) or ABSENT.match(after):
            continue
        if m[0].casefold().endswith(("back", "seat")) and MODIFIER.match(after):
            continue
        yield m[0]


@lru_cache(maxsize=1)
def index(directory=FACTS):
    return by_id(read_rows(directory / "feature_evidence.jsonl.gz"))


def describe(wording, source):
    match = PATTERN.fullmatch(wording)
    if not match:
        raise ValueError("Unknown furniture term " + wording)
    en, nn, _ = TERMS[match.lastindex - 1]
    return dict(kind="feature", label_en=en, label_nn=nn, source_field=source, matched_text=wording)


def for_chair(row, lookup=None):
    key = row.get("id")
    result = {}
    # The short fields are retained verbatim in the public catalogue.
    for field in ("object_type", "title", "part_types", "alternative_titles", "medium"):
        value = row.get(field) or []
        for text in [value] if isinstance(value, str) else value:
            for phrase in extract(text):
                term = describe(phrase, field)
                result.setdefault(term["label_en"], term)
    if row.get("museum") in DESCRIPTIONS:
        evidence = (index() if lookup is None else lookup).get(key)
        if evidence:
            if any(row[f] != evidence[f] for f in ("id", "source_id", "accession", "museum")):
                raise ValueError("Unmatched construction term evidence on " + key)
            field = DESCRIPTIONS[row["museum"]]
            if evidence["field"] != field or not evidence["phrases"]:
                raise ValueError("Wrong description field on " + key)
            for phrase in evidence["phrases"]:
                term = describe(phrase, field)
                result.setdefault(term["label_en"], term)
    return list(result.values())
