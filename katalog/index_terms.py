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
    ("beech", "bøk", "beech|beechwood|bøk|bøketre|pyökki|hêtre|buche"),
    ("birch", "bjørk", "birch|birchwood|bjørk|bjørketre|koivu|koivua|koivusta|koivupuu|visakoivu|loimukoivu|"
                        "koivuvaneri|koivuvaneria|koivuviilu"),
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
    ("mahogany", "mahogni", "mahogany|mahogony|mahogni|mahonki|mahongista|pyramidemahogni|mahognifinér|mahognifiner|acajou"),
    ("maple", "lønn", "maple|maplewood|lønn|lønnetre|vaahtera"),
    ("nut wood", "nøttetre", "nøttetre"),
    ("oak", "eik", "oak|oakwood|eik|eiketre|eikefiner|eikefinér|tammi|tammipuu|tammiviilu|tamminen|tammea|chêne|eiche"),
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
    ("walnut", "valnøtt", "walnut|walnutwood|valnøtt|valnøttre|valnøtt-tre|pähkinäpuu|noyer|wortelnotenhout|nussbaum"),
    ("willow", "pil", "willow|willow wood|piletre"),
    ("yew", "barlind", "yew|yew wood|barlind"),
    ("zebrawood", "zebrano", "zebrano|zebrawood"),
)

# Specific names complement the broad material_groups. Include only the terms
# a museum actually uses, so e.g. 'velvet' implies neither silk nor cotton.
SUBSTANCES = (
    ("aluminium", "aluminium", "aluminium|aluminum|alumiini"),
    ("brass", "messing", "brass|messing|messinki|laiton"),
    ("bronze", "bronse", "bronze|bronse|pronssi"),
    ("chromium", "krom", "chromium|chrome|krom|kromi"),
    ("copper", "kopar", "copper|kopar|kobber|kupari|cuivre|kupfer"),
    ("gold leaf", "bladgull", "gold leaf|gold-leaf|bladgull|gullblad"),
    ("iron", "jern", "iron|jern|ijzer|rauta|støypejern|støpejern|smijern|valurauta|kokorautainen"),
    ("metal thread", "metalltråd", "metal thread|metal threads|metalltråd"),
    ("steel", "stål", "steel|stål|stålrør|ståltråd|stålrøyr|teräs|teräsputki|teräsputkirunko|staal|stahl|acier"),
    ("tin", "tinn", "tin (metal)|zinn"),
    ("zinc", "sink", "zinc|zink|sinkki"),
    ("artificial silk", "kunstsilke", "artificial silk|kunstsilke"),
    ("brocade", "brokade", "brocade|brokade|brokadi"),
    ("canvas", "lerret", "canvas|lerret"),
    ("cotton", "bomull", "cotton|bomull|bomullsstoff|bomullstrekk|puuvilla|puuvillakangas|coton"),
    ("damask", "damask", "damask|damaskvev|damas|damasti"),
    ("felt", "filt", "felt|huopa|filt"),
    ("lampas", "lampas", "lampas"),
    ("linen", "lin", "linen|lin|linstoff|lintrekk|pellava|pellavakangas"),
    ("mockado", "mockado", "mockado"),
    ("moquette", "mokett", "moquette|mokett"),
    ("plush", "plysj", "plush|plysj|plyysi"),
    ("rep weave", "rips", "ripsi|reps|rips"),
    ("satin", "sateng", "satin|sateng|satiini"),
    ("serge", "sers", "serge"),
    ("silk", "silke", "silk|silke|silketrekk|silkestoff|silkedamask|silkki|silkkikangas|soie"),
    ("tapestry", "biletvev", "tapestry|tapestries|bildevev|billedvev|tapisserie"),
    ("terry cloth", "frotté", "terry cloth|terrycloth|frotté|frotee"),
    ("velvet", "fløyel", "velvet|fløyel|fløyelstrekk|sametti|samettikangas|sametilla|velours|fluweel|ribfluweel"),
    ("wool", "ull", "wool|woollen|woolen|ull|ullstoff|ulltrekk|ullgarn|villa|villakangas|villakankaat|laine"),
    ("horsehair", "hestetagl", "horsehair|horse hair|horse-hair|hestetagl|hestehår|hestehårstrekk|jouhi"),
    ("leather", "lêr", "leather|lær|lêr|læret|lærtrekk|nahka|nahkalla|leer|runderleer|cuir"),
    ("imitation leather", "kunstlêr", "leatherette|artificial leather|imitation leather|faux leather|"
                                      "synthetic leather|leather-cloth|leather cloth|tekonahka|keinonahka|"
                                      "keinonahkaverhoilu|kunstlær|kunstleer|naugahyde|skaï|skai"),
    ("parchment", "pergament", "parchment|pergament"),
    ("bamboo", "bambus", "bamboo|bambus|bambu"),
    ("cane", "røyrfletting", "cane|cane work|caning|caned|canework"),
    ("flax", "linfiber", "flax"),
    ("hemp", "hamp", "hemp|hamp"),
    ("rattan", "rotting", "rattan|rotting|rottingfletting|rottinki|rottinkipunos|rotan|rottingista|rottinkia|rottinkipunosta"),
    ("reed", "røyr", "reed|reeds|riet|ruoko"),
    ("rush", "siv", "rush|rushes|rushwork|siv|binsen"),
    ("seagrass", "sjøgras", "seagrass|sea grass|sjøgress|sjøgras"),
    ("sisal", "sisal", "sisal"),
    ("straw", "halm", "straw|halm|olki|strå"),
    ("wicker", "flettverk", "wicker|wickerwork|wicker work"),
    ("paper", "papir", "paper|papir|paperi"),
    ("papier-mâché", "papirmasjé", "papier-mâché|papier mâché|papier mache|papier-mache|papirmasjé|pappmasjé"),
    ("plywood", "kryssfiner", "plywood|kryssfiner|kryssfinér|vaneri|koivuvaneri|sperrholz|vaneria|vanerit|"
                              "koivuvaneria|vaneriselkänoja"),
    ("MDF", "MDF", "mdf|medium-density fibreboard|medium-density fiberboard"),
    ("ABS", "ABS", "abs|acrylonitrile-butadiene-styrene copolymer"),
    ("Bakelite", "bakelitt", "bakelite|bakelitt"),
    ("epoxy", "epoksy", "epoxy|epoksy"),
    ("fibreglass", "glasfiber", "fibreglass|fiberglass|glass fibre|glass fiber|glassfiber|lasikuitu"),
    ("foam", "skum", "foam|skum|skumplast|vaahtomuovi"),
    ("latex", "lateks", "latex|lateks"),
    ("nylon", "nylon", "nylon"),
    ("polycarbonate", "polykarbonat", "polycarbonate|polykarbonat|polykarbonaatti"),
    ("polyester", "polyester", "polyester|polyesteri"),
    ("polyethylene", "polyetylen", "polyethylene|polythene|polyetylen|polyeteeni"),
    ("polypropylene", "polypropylen", "polypropylene|polypropylen|polypropeeni"),
    ("polyurethane", "polyuretan", "polyurethane|polyurethan|polyuretan|polyuretaani|polyuretanskum"),
    ("PVC", "PVC", "pvc|polyvinyl chloride|polyvinylklorid"),
    ("rubber", "gummi", "rubber|gummi|kumi"),
    ("vinyl", "vinyl", "vinyl|vinyyli"),
    ("bone", "beinvev", "bone (material)|bone inlay|knochen"),
    ("gesso", "gesso", "gesso"),
    ("ivory", "elfenbein", "ivory|elfenbein|elfenben|norsunluu"),
    ("marble", "marmor", "marble|marmor"),
    ("mother-of-pearl", "perlemor", "mother-of-pearl|mother of pearl|perlemor"),
    ("porcelain", "porselen", "porcelain|porselen|posliini"),
    ("tortoiseshell", "skjelpaddeskal", "tortoiseshell|tortoise shell|tortoise-shell"),
)
METHODS = (
    ("bending", "bøying", "bending|steam-bending|bentwood|formbøying|dampbøying|taivutettu|bugholz"),
    ("braiding", "fletting", "braiding|braided|fletting|punonta|geflochten"),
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
    ("painting", "måling", "painting|painted|bemaling|dekorbemaling|rosemaling|maling|maalattu|bois peint|bemalt"),
    ("planing", "høvling", "planing|planed|høvling"),
    ("plating", "metallbelegging", "plated|plating|forkromming"),
    ("sawing", "saging", "sawing|saging|sahaus"),
    ("sewing", "saum", "sewing|søm|maskinsøm"),
    ("staining", "beising", "staining|stained|beising|beitsen|petsaus|petsattu|gebeizt"),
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
SUBSTANCE = compile_terms(SUBSTANCES)
TECHNIQUE = compile_terms(METHODS)
IMITATION = re.compile(r"\b(?:imitat(?:ion|ing|e)|simulat(?:ed|ing|e)|faux|to resemble|in the manner of|"
                       r"mock|artificial|synthetic|plastic imitation of|imitation of|painted to look like)[ -]+$", re.I)
COLOUR = re.compile(r"^(?:[- ](?:colou?r|effect|imit)|imita|[- ]like\b)", re.I)
WOOD_FINISH = re.compile(r"^[- ](?:stain|finish)", re.I)


def search_terms(row):
    """One exact example per search label, preferring explicit museum indexing."""
    result = {}
    indexed = row["materials"] if row["materials_source"] == "indexed" else []
    for kind, (pattern, lookup) in (("wood", WOOD), ("substance", SUBSTANCE), ("technique", TECHNIQUE)):
        sources = [("materials", indexed), ("medium", [row["medium"]])]
        if kind == "technique":
            sources.insert(0, ("techniques", row["techniques"]))
        for field, phrases in sources:
            for phrase in phrases:
                for match in pattern.finditer(phrase):
                    before, after = phrase[:match.start()], phrase[match.end():]
                    if kind != "technique" and (IMITATION.search(before) or COLOUR.match(after)):
                        continue
                    if kind == "wood" and (WOOD_FINISH.match(after) or after.startswith("- tai ")):
                        continue
                    en, nn = lookup[match[0].casefold()]
                    result.setdefault((kind, en), dict(kind=kind, label_en=en, label_nn=nn,
                                                       source_field=field, matched_text=match[0]))
    for kind, (en, nn), field, wording in named_terms(row):
        result.setdefault((kind, en), dict(kind=kind, label_en=en, label_nn=nn,
                                          source_field=field, matched_text=wording))
    return [*result.values(), *features.for_chair(row)]
