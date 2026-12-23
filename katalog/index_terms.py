"""Bilingual discovery terms with an exact text witness in the museum record.

An indexed term is a search aid. A mention may describe a secondary material,
a later repair, an uncertain attribution, or a particular part of the chair.
It never modifies an institutional term, a production role or a measurement.
"""

import re

from . import features
from .names import named_terms

# The labels are catalogue translations. Match only complete source words
# or phrases. Prefer a specific compound to a word nested inside it.
WOODS = (
    ("alder", "or", "alder|alderwood|oretre|leppä"),
    ("applewood", "eple", "applewood|apple wood|epletre"),
    ("ash", "ask", "ash|ashwood|ask|asketre|saarni|frêne"),
    ("beech", "bøk", "beech|beechwood|bøk|bøketre|pyökki|hêtre"),
    ("birch", "bjørk", "birch|birchwood|bjørk|bjørketre|koivu|koivupuu|visakoivu|koivuvaneri|koivuviilu"),
    ("boxwood", "buksbom", "boxwood|buksbom"),
    ("cedar", "sedertre", "cedar|cedarwood|sedertre"),
    ("cherry", "kirsebær", "cherry|cherrywood|kirsebær|kirsebærtre|kirsikkapuu|merisier|cerisier"),
    ("chestnut", "kastanje", "chestnut|chestnut wood|kastanje"),
    ("cypress", "sypress", "cypress|sypress"),
    ("ebony", "ibenholt", "ebony|ibenholt|ebenpuu|ébène"),
    ("elm", "alm", "elm|elmwood|alm|jalava"),
    ("fruitwood", "frukttre", "fruitwood|fruit wood|frukttre"),
    ("hickory", "hickory", "hickory"),
    ("huanghuali", "huanghuali", "huanghuali|huang hua li|huang-hua-li"),
    ("ironwood", "jerntre", "ironwood|jerntre"),
    ("limewood", "lind", "limewood|lime wood|linden|basswood|lind|lehmus"),
    ("mahogany", "mahogni", "mahogany|mahogony|mahogni|mahonki|pyramidemahogni|mahognifinér|mahognifiner|acajou"),
    ("maple", "lønn", "maple|maplewood|lønn|lønnetre|vaahtera"),
    ("nut wood", "nøttetre", "nøttetre"),
    ("oak", "eik", "oak|oakwood|eik|eiketre|eikefiner|eikefinér|tammi|tammipuu|tammiviilu|chêne"),
    ("padauk", "padauk", "padauk|padouk"),
    ("pearwood", "pære", "pearwood|pear wood|pæretre"),
    ("pine", "furu", "pine|pinewood|furu|furuvirke|mänty|mäntypuu"),
    ("poplar", "poppel", "poplar|poplar wood|poppel|poppeli"),
    ("rosewood", "palisander", "rosewood|rose wood|palisander|palisanteri|palissandre"),
    ("sandalwood", "sandeltre", "sandalwood|sandeltre"),
    ("satinwood", "satengtre", "satinwood|satengtre"),
    ("spruce", "gran", "spruce|gran|kuusi"),
    ("teak", "teak", "teak|teakwood|tiikki|djatihout"),
    ("tulip tree", "tulipantre", "tulip poplar|tulipwood (American)|tulip tree"),
    ("walnut", "valnøtt", "walnut|walnutwood|valnøtt|valnøttre|valnøtt-tre|pähkinäpuu|noyer"),
    ("willow", "pil", "willow|willow wood|piletre"),
    ("yew", "barlind", "yew|yew wood|barlind"),
    ("zebrawood", "zebrano", "zebrano|zebrawood"),
)
METHODS = (
    ("bending", "bøying", "bending|steam-bending|bentwood|formbøying|dampbøying|taivutettu"),
    ("braiding", "fletting", "braiding|braided|fletting|punonta"),
    ("caning", "rottingfletting", "caning|caned|cane work|canework|rottinkipunos"),
    ("carving", "utskjering", "carved|carving|woodcarving|relieffskjæring|utskjæring|treskjæring|treskurd|"
                             "figurskjæring|ornamentskjæring|flatskurd|karveskurd|veisto|veistäminen"),
    ("casting", "støyping", "casting|cast|støp|støping"),
    ("ebonising", "imitasjon av ibenholt", "ebonised|ebonising|ebonized|ebonizing|ibenholtimitasjon"),
    ("embossing", "preging", "embossing|embossed|preging"),
    ("embroidery", "broderi", "embroidery|embroidering|embroidered|cross stitch|petit point|gros point|"
                             "brodering|broderi|korssting|perlebroderi"),
    ("gilding", "forgylling", "gild|gilding|gilded|gilt|forgylling|oljeforgylling|doré"),
    ("gluing", "liming", "glued|glueing|gluing|liming|liimaus"),
    ("handcraft", "handverk", "käsityö|handverk|håndverk|handmade"),
    ("industrial production", "industriproduksjon", "teollinen tuote|tehdasvalmisteinen|teollinen valmiste|"
                                                       "teollinen|factory-made"),
    ("inlay", "innlegging", "inlay|inlaid|inlays|intarsia|innlegging"),
    ("japanning", "japanlakkering", "japanning|japanned"),
    ("joinery", "samanføying", "joining|joinery|mortise-and-tenon construction|sammenføyning|tapping"),
    ("lacquering", "lakkering", "lacquering|lacquered|lakkering|fargelakkering|sprøytelakkering|lakkert"),
    ("lamination", "laminering", "laminated|laminating|lamination|laminering"),
    ("marquetry", "marketteri", "marquetry|marqueterie|marketeri|marketteri|boulle work"),
    ("moulding", "forming", "moulding|moulded|molded|molding|sprøytestøp"),
    ("painting", "måling", "painting|painted|bemaling|dekorbemaling|rosemaling|maling|maalattu|bois peint"),
    ("planing", "høvling", "planing|planed|høvling"),
    ("plating", "metallbelegging", "plated|plating|forkromming"),
    ("sawing", "saging", "sawing|saging|sahaus"),
    ("sewing", "saum", "sewing|søm|maskinsøm"),
    ("staining", "beising", "staining|stained|beising|beitsen|petsaus|petsattu"),
    ("turning", "dreiing", "turning|turned|dreiing|sorvaus|sorvauksin"),
    ("upholstery", "polstring", "upholstery|upholstered|upholstering|polstring|polstret|verhoilu|kangasverhoilu"),
    ("varnishing", "fernissering", "varnishing|varnished|fernissering"),
    ("veneering", "finering", "veneer|veneering|veneered|veneers|finering|overflatefinering|viilutus"),
    ("weaving", "veving", "weaving|woven|veving|billedvev|kudonta"),
    ("welding", "sveising", "welding|welded|sveising"),
    ("woodworking", "trearbeid", "puutyö|trearbeid|woodworking|carpentry"),
)


def compile_terms(groups):
    lookup = {}
    for en, nn, phrases in groups:
        for phrase in phrases.casefold().split("|"):
            if phrase in lookup:
                raise ValueError("Ambiguous search term " + phrase)
            lookup[phrase] = (en, nn)
    patterns = (re.escape(term) for term in sorted(lookup, key=len, reverse=True))
    return re.compile(r"(?<!\w)(?:" + "|".join(patterns) + r")(?!\w)", re.I), lookup


WOOD = compile_terms(WOODS)
TECHNIQUE = compile_terms(METHODS)
IMITATION = re.compile(r"(?:imitat(?:ion|ing|e)|simulat(?:ed|ing|e)|faux|to resemble|in the manner of) +$", re.I)
COLOUR = re.compile(r"^(?:[- ](?:colou?r|stain|effect|finish|imit)|imita)", re.I)


def search_terms(row):
    """One exact example per search label, preferring explicit museum indexing."""
    result = {}
    indexed = row["materials"] if row["materials_source"] == "indexed" else []
    for kind, (pattern, lookup) in (("wood", WOOD), ("technique", TECHNIQUE)):
        sources = [("materials", indexed), ("medium", [row["medium"]])]
        if kind == "technique":
            sources.insert(0, ("techniques", row["techniques"]))
        for field, phrases in sources:
            for phrase in phrases:
                for match in pattern.finditer(phrase):
                    if kind == "wood" and (IMITATION.search(phrase[:match.start()])
                                          or COLOUR.match(phrase[match.end():])):
                        continue
                    en, nn = lookup[match[0].casefold()]
                    result.setdefault((kind, en), dict(kind=kind, label_en=en, label_nn=nn,
                                                       source_field=field, matched_text=match[0]))
    for kind, (en, nn), field, wording in named_terms(row):
        result.setdefault((kind, en), dict(kind=kind, label_en=en, label_nn=nn,
                                          source_field=field, matched_text=wording))
    return [*result.values(), *features.for_chair(row)]
