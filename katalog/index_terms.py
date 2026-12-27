"""Bilingual discovery terms with an exact text witness in the museum record.

An indexed term is a search aid. A mention may describe a secondary material,
a later repair, an uncertain attribution, or a particular part of the chair.
It never modifies an institutional term, a production role or a measurement.
"""

import re

from . import features
from .catalogue import alder_term
from .names import named_terms

# The labels are catalogue translations. Match only complete source words
# or phrases. Prefer a specific compound to a word nested inside it.
WOODS = (
    # Trade names stay distinct from botanical names and from one another.
    ("hardwood", "lauvtre", "hardwood|hardwoods|løvtre|lauvtre|lehtipuu|lehtipuut|lehtipuuta|lövträd|"
                            "broad-leaved trees"),
    ("softwood", "bartre", "softwood|softwoods|bartre|havupuu|havupuuta"),
    ("alder", "or", "alder|alderwood|oretre|leppä"),
    ("applewood", "eple", "applewood|apple wood|epletre"),
    ("ash", "ask", "ash|ashwood|ask|asketre|saarni|lehtosaarni|frêne"),
    ("aspen", "osp", "aspen|osp|haapa"),
    ("beech", "bøk", "beech|beechwood|bøk|bøketre|pyökki|hêtre|buche"),
    ("birch", "bjørk", "birch|birchwood|bjørk|bjerk|bjørketre|koivu|koivut|koivua|koivusta|koivupuu|visakoivu|"
                       "loimukoivu|"
                        "koivuvaneri|koivuvaneria|koivuviilu|koivuviilutettu"),
    ("boxwood", "buksbom", "boxwood|buksbom"),
    ("cedar", "sedertre", "cedar|cedarwood|sedertre"),
    ("cherry", "kirsebær", "cherry|cherrywood|kirsebær|kirsebærtre|kirsikkapuu|merisier|cerisier"),
    ("chestnut", "kastanje", "chestnut|chestnut wood|kastanje"),
    ("chicken-wing wood", "jichimu", "chicken-wing wood|jichimu|jizhimu"),
    ("cypress", "sypress", "cypress|sypress"),
    ("ebony", "ibenholt", "ebony|ibenholt|ebenpuu|ébène"),
    ("elm", "alm", "elm|elmwood|alm|jalava"),
    ("fruitwood", "frukttre", "fruitwood|fruit wood|frukttre"),
    ("hickory", "hickory", "hickory"),
    ("huali", "huali", "huali"),
    ("huanghuali", "huanghuali", "huanghuali|huang hua li|huang-hua-li"),
    ("ironwood", "jerntre", "ironwood|jerntre"),
    ("jacaranda", "jakaranda", "jacaranda|jakaranda"),
    ("limewood", "lind", "limewood|lime wood|linden|basswood|lind|lehmus"),
    ("mahogany", "mahogni", "mahogany|mahogony|mahogni|mahonki|mahongista|pyramidemahogni|mahognifinér|"
                            "mahognifiner|mahonkiviilutettu|cubamahogni|acajou"),
    ("maple", "lønn", "maple|maplewood|lønn|lønnetre|vaahtera"),
    ("nut wood", "nøttetre", "nøttetre"),
    ("oak", "eik", "oak|oakwood|eik|eiketre|eikefiner|eikefinér|tammi|tammipuu|tammiviilu|tamminen|tammea|"
                   "metsätammi|skogsek|chêne|eiche"),
    ("padauk", "padauk", "padauk|padouk"),
    ("pearwood", "pære", "pearwood|pear wood|pæretre"),
    ("pine", "furu", "pine|pinewood|furu|furuvirke|mänty|mäntypuu"),
    ("poplar", "poppel", "poplar|poplar wood|poppel|poppeli"),
    ("purpleheart", "amaranttre", "purpleheart"),
    ("purple incense wood", "purple incense wood", "purple incense wood"),
    ("rosewood", "palisander", "rosewood|rose wood|palisander|palisanteri|palissandre"),
    ("sandalwood", "sandeltre", "sandalwood|sandeltre"),
    ("satinwood", "satengtre", "satinwood|satengtre"),
    ("spruce", "gran", "spruce|gran|kuusi"),
    ("sweet gum", "ambratre", "sweet gum|sweetgum"),
    ("sycamore", "sycamore", "sycamore"),
    ("teak", "teak", "teak|teakwood|tiikki|djatihout"),
    ("tulip tree", "tulipantre", "tulip poplar|tulipwood (American)|tulip tree"),
    ("tulipwood", "tulipwood", "tulipwood"),
    ("walnut", "valnøtt", "walnut|walnutwood|valnøtt|valnøttre|valnøtt-tre|pähkinäpuu|noyer|notenhout|"
                          "wortelnotenhout|nussbaum"),
    ("whitewood", "whitewood", "whitewood"),
    ("willow", "pil", "willow|willow wood|piletre|paju"),
    ("yew", "barlind", "yew|yew wood|barlind"),
    ("zebrawood", "zebrano", "zebrano|zebrawood"),
)

# Specific names complement the broad material_groups. Include only the terms
# a museum actually uses, so e.g. 'velvet' implies neither silk nor cotton.
SUBSTANCES = (
    ("aluminium", "aluminium", "aluminium|aluminum|alumiini"),
    ("brass", "messing", "brass|messing|messingnagler|messinki|laiton"),
    ("bronze", "bronse", "bronze|bronse|pronssi"),
    ("chromium", "krom", "chromium|chrome|krom|kromi"),
    ("copper", "kopar", "copper|kopar|kobber|kupari|cuivre|kupfer"),
    ("gold leaf", "bladgull", "gold leaf|gold-leaf|bladgull|gullblad"),
    ("iron", "jern", "iron|jern|ijzer|rauta|støypejern|støpejern|smijern|valurauta|kokorautainen|rautapinnasta|"
                     "rautamekanismi"),
    ("metal thread", "metalltråd", "metal thread|metal threads|metalltråd"),
    ("pewter", "tinnlegering", "pewter"),
    ("steel", "stål", "steel|stål|stålrør|stålrørsben|ståltråd|stålrøyr|teräs|teräsputki|teräsputkirunko|staal|"
                      "stahl|acier"),
    ("tin", "tinn", "tin (metal)|zinn"),
    ("zinc", "sink", "zinc|zink|sinkki"),
    ("artificial silk", "kunstsilke", "artificial silk|kunstsilke"),
    ("brocade", "brokade", "brocade|brokade|brokadi"),
    ("canvas", "lerret", "canvas|lerret|kanvas"),
    ("cotton", "bomull", "cotton|bomull|bomullsstoff|bomullstrekk|puuvilla|puuvillakangas|coton"),
    ("damask", "damask", "damask|damaskvev|damas|damasti"),
    ("felt", "filt", "felt|huopa|filt"),
    ("lampas", "lampas", "lampas"),
    ("linen", "lin", "linen|lin|linstoff|lintrekk|pellava|pellavakangas"),
    ("mockado", "mockado", "mockado"),
    ("moquette", "mokett", "moquette|mokett"),
    ("plush", "plysj", "plush|plysj|plysjtrekk|plyysi"),
    ("rep weave", "rips", "ripsi|reps|rips"),
    ("satin", "sateng", "satin|sateng|satiini"),
    ("serge", "sers", "serge"),
    ("silk", "silke", "silk|silke|silketrekk|silkestoff|silkedamask|silkefløyel|silkeatlask|silkki|silkkikangas|"
                      "soie"),
    ("tapestry", "biletvev", "tapestry|tapestries|bildevev|billedvev|tapisserie"),
    ("terry cloth", "frotté", "terry cloth|terrycloth|frotté|frotee"),
    ("upholstery fabric", "møbelstoff", "upholstery fabric|møbelstoff|verhoilukangas|verhoilukankaalla|"
                                        "huonekalukangas"),
    ("velvet", "fløyel", "velvet|fløyel|fløyelstrekk|sametti|samettikangas|sametilla|velours|fluweel|ribfluweel"),
    ("wool", "ull", "wool|woollen|woolen|ull|ullstoff|ulltrekk|ullgarn|villa|villakangas|villakankaat|laine"),
    ("hide", "skinn", "hide|skinn|skinntrekk"),
    ("horsehair", "hestetagl", "horsehair|horse hair|horse-hair|hestetagl|hestehår|hestehårstrekk|jouhi"),
    ("leather", "lêr", "leather|lær|lêr|læret|lærtrekk|nahka|nahkalla|nahkaverhoilu|leer|runderleer|cuir"),
    ("imitation leather", "kunstlêr", "leatherette|artificial leather|imitation leather|faux leather|"
                                      "synthetic leather|leather-cloth|leather cloth|tekonahka|keinonahka|"
                                      "keinonahkaverhoilu|kunstlær|kunstleer|skaitrekk|naugahyde|skaï|skai"),
    ("parchment", "pergament", "parchment|pergament|perkament"),
    ("bamboo", "bambus", "bamboo|bambus|bambu"),
    ("cane", "røyrfletting", "cane|cane work|caning|caned|canework"),
    ("flax", "linfiber", "flax"),
    ("hemp", "hamp", "hemp|hamp"),
    ("jute", "jute", "jute|juutti"),
    ("palm", "palme", "palme"),
    ("rattan", "rotting", "rattan|rotting|rottingfletting|rottingsete|rottinki|rottinkipunos|rotan|rottingista|"
                          "rottinkia|rottinkipunosta"),
    ("reed", "røyr", "reed|reeds|riet|ruoko"),
    ("rush", "siv", "rush|rushes|rushwork|siv|binsen"),
    ("seagrass", "sjøgras", "seagrass|sea grass|sjøgress|sjøgras"),
    ("sisal", "sisal", "sisal"),
    ("straw", "halm", "straw|halm|olki|strå"),
    ("wicker", "flettverk", "wicker|wickerwork|wicker work"),
    ("paper", "papir", "paper|papir|paperi|paperinaru|paperinaruverhoilu"),
    ("papier-mâché", "papirmasjé", "papier-mâché|papier mâché|papier mache|papier-mache|papirmasjé|pappmasjé"),
    ("plywood", "kryssfiner", "plywood|kryssfiner|kryssfinér|vaneri|koivuvaneri|sperrholz|vaneria|vanerit|"
                              "koivuvaneria|vaneriselkänoja"),
    ("MDF", "MDF", "mdf|medium-density fibreboard|medium-density fiberboard"),
    ("ABS", "ABS", "abs|acrylonitrile-butadiene-styrene copolymer"),
    ("acrylic", "akryl", "acrylic|akryl|pleksiglass"),
    ("Bakelite", "bakelitt", "bakelite|bakelitt"),
    ("epoxy", "epoksy", "epoxy|epoksy"),
    ("fibreglass", "glasfiber", "fibreglass|fiberglass|glass fibre|glass fiber|glassfiber|lasikuitu"),
    ("foam", "skum", "foam|skum|skumplast|vaahtomuovi"),
    ("latex", "lateks", "latex|lateks"),
    ("linoleum", "linoleum", "linoleum"),
    ("melamine", "melamin", "melamine|melamin"),
    ("nylon", "nylon", "nylon"),
    ("polycarbonate", "polykarbonat", "polycarbonate|polykarbonat|polykarbonaatti"),
    ("polyester", "polyester", "polyester|polyesteri"),
    ("polyethylene", "polyetylen", "polyethylene|polythene|polyetylen|polyeteeni"),
    ("polypropylene", "polypropylen", "polypropylene|polypropylen|polypropeeni"),
    ("polyurethane", "polyuretan", "polyurethane|polyurethan|polyuretan|polyuretaani|polyuretanskum"),
    ("PVC", "PVC", "pvc|polyvinyl chloride|polyvinylklorid"),
    ("rubber", "gummi", "rubber|gummi|kumi"),
    ("synthetic fibre", "syntetisk fiber", "synthetic fiber|synthetic fibres|synthetic fibers|synthetic fibre|"
                                           "syntetiske fibre|tekokuitu"),
    ("vinyl", "vinyl", "vinyl|vinyyli"),
    ("bone", "beinvev", "bone (material)|bone inlay|knochen"),
    ("gesso", "gesso", "gesso"),
    ("ivory", "elfenbein", "ivory|elfenbein|elfenben|norsunluu"),
    ("marble", "marmor", "marble|marmor"),
    ("mother-of-pearl", "perlemor", "mother-of-pearl|mother of pearl|perlemor|helmiäinen"),
    ("paint", "måling", "paint|maali|maalit|paints"),
    ("porcelain", "porselen", "porcelain|porselen|posliini"),
    ("tortoiseshell", "skjelpaddeskal", "tortoiseshell|tortoise shell|tortoise-shell"),
)
# These compounds explicitly state both the fibre and the fabric.
# The reverse implication is unsafe. Velvet on its own need not be silk.
SILK_FABRICS = {"silkeatlask": ("satin", "sateng"), "silkedamask": ("damask", "damask"),
                "silkefløyel": ("velvet", "fløyel")}

METHODS = (
    ("batik", "batikk", "batik|batikk"),
    ("bending", "bøying", "bending|steam-bending|bentwood|bent wood|formbøying|formbøyd|formbøyet|formbøyde|"
                          "dampbøying|taivutettu|bugholz"),
    ("braiding", "fletting", "braiding|braided|fletting|flettet|punonta|geflochten"),
    ("caning", "rottingfletting", "caning|caned|cane work|canework|rottinkipunos"),
    ("carving", "utskjering", "carved|carving|woodcarving|relieffskjæring|utskjæring|treskjæring|treskurd|"
                             "figurskjæring|ornamentskjæring|flatskurd|karveskurd|skåret|utskåret|relieffskåret|"
                             "utskjæringer|veisto|veistäminen"),
    ("cabinetmaking", "møbelsnekring", "cabinet-making|cabinetmaking"),
    ("casting", "støyping", "casting|cast|støp|støping|støpt"),
    ("chair making", "stolmaking", "chair-making|chair making"),
    ("chamfering", "fasing", "chamfering|chamfered|fasing"),
    ("CNC milling", "CNC-fresing", "cnc milling"),
    ("dowelling", "plugging", "plugging|dowelled|doweled"),
    ("ebonising", "imitasjon av ibenholt", "ebonised|ebonising|ebonized|ebonizing|ibenholtimitasjon"),
    ("embossing", "preging", "embossing|embossed|preging|pregetrykk|preget"),
    ("embroidery", "broderi", "embroidery|embroidering|embroidered|cross stitch|petit point|gros point|"
                             "brodering|broderi|brodert|korssting|perlebroderi"),
    ("enamelling", "emaljering", "enamelling|enameling|enamelled|enameled"),
    ("fluting", "kannelering", "fluting|kannelyre"),
    ("furniture making", "møbelproduksjon", "furniture making"),
    ("gilt leather work", "gyllenlêrarbeid", "gyllenlærfremstilling"),
    ("glazing", "lasering", "lasering"),
    ("gilding", "forgylling", "gild|gilding|gilded|gilt|forgylling|oljeforgylling|forgylt|verguld|doré"),
    ("gluing", "liming", "glued|glueing|gluing|liming|liimaus"),
    ("graining", "ådring", "graining|ootraus|ådring"),
    ("grooving", "noting", "grooving|noting"),
    ("handcraft", "handverk", "käsityö|handverk|håndverk|handmade|käsityöläisvalmiste|käsin tekeminen"),
    ("high relief", "høgrelieff", "høyt relieff|high relief"),
    ("hinging", "hengsling", "hengsling"),
    ("home production", "heimeproduksjon", "kotitekoinen"),
    ("industrial production", "industriproduksjon", "teollinen tuote|tehdasvalmisteinen|teollinen valmiste|"
                                                       "teollinen|factory-made"),
    ("inlay", "innlegging", "inlay|inlaid|inlays|intarsia|innlegging|innlagt"),
    ("recessing", "innfelling", "innfelling"),
    ("japanning", "japanlakkering", "japanning|japanned"),
    ("joinery", "samanføying", "joining|joined|joinery|mortise-and-tenon construction|sammenføyning|tapping"),
    ("lacquering", "lakkering", "lacquering|lacquered|lakkering|fargelakkering|sprøytelakkering|lakkert|"
                                 "fargelakkert|sortlakkert|svartlakkert|lakket|lakkerte|lakattu|lakkaus|lackering"),
    ("lamination", "laminering", "laminated|laminating|lamination|laminering|laminert"),
    ("low relief", "lågrelieff", "lavt relieff|low relief|bas-relief"),
    ("marquetry", "marketteri", "marquetry|marqueterie|marketeri|marketteri|marketeridekor|boulle work"),
    ("metalworking", "metallarbeid", "metalworking|metallityö"),
    ("moulding", "forming", "moulding|moulded|molded|molding|sprøytestøp|formpresset|formpressing"),
    ("nailing", "spikring", "nailing|nailed|spikring"),
    ("needlework", "nålarbeid", "needlework"),
    ("oiling", "oljing", "oiling|oljet|oljing"),
    ("painting", "måling", "painting|painted|bemaling|dekorbemaling|rosemaling|maling|maalattu|maalaus|"
                             "bois peint|bemalt|dekorbemalt|brunmalt|rødmalt|sortmalt|svartmalt|malt"),
    ("planing", "høvling", "planing|planed|høvling|höylätystä laudasta"),
    ("plating", "metallbelegging", "plated|plating|forkromming|forkrommet"),
    ("polishing", "polering", "polert|polished|polishing"),
    ("printing", "trykking", "printing|printed"),
    ("profiling", "profilering", "profilering|profilert|profilerte"),
    ("rush seating", "sivfletting", "rush-seating|rush seating"),
    ("sawing", "saging", "sawing|saging|sahaus"),
    ("screw fastening", "skruing", "skruing|screwed"),
    ("sewing", "saum", "sewing|søm|maskinsøm|ompelu"),
    ("staining", "beising", "staining|stained|beising|beiset|beitsen|petsaus|petsattu|gebeizt"),
    ("turning", "dreiing", "turning|turned|dreiing|dreid|dreide|dreiet|svarvet|sorvaus|sorvauksin"),
    ("upholstery", "polstring", "upholstery|upholstered|upholstering|polstring|polstret|stopping|stoppet|"
                                "verhoilu|verhoiltu|kangasverhoilu|nahkaverhoilu|keinonahkaverhoilu|paperinaruverhoilu"),
    ("varnishing", "fernissering", "varnishing|varnished|fernissering|fernissert|vernissering"),
    ("veneering", "finering", "veneer|veneering|veneered|veneers|finering|finert|overflatefinering|viilutus|viilu|"
                               "viilutettu|koivuviilu|koivuviilutettu|mahonkiviilutettu|tammiviilu|eikefiner|eikefinér|"
                               "mahognifiner|mahognifinér"),
    ("wax polishing", "voksboning", "voksboning"),
    ("weaving", "veving", "weaving|woven|veving|billedvev|kudonta"),
    ("welding", "sveising", "welding|welded|sveising|sveiset"),
    ("woodworking", "trearbeid", "puutyö|puutyöt|trearbeid|woodworking|carpentry"),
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
    if alder := alder_term(row):
        result["wood", "alder"] = dict(kind="wood", label_en="alder", label_nn="or",
                                       source_field="materials", matched_text=alder)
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
                    key = match[0].casefold()
                    labels = [lookup[key]]
                    if kind == "substance" and key in SILK_FABRICS:
                        labels.append(SILK_FABRICS[key])
                    for en, nn in labels:
                        result.setdefault((kind, en), dict(kind=kind, label_en=en, label_nn=nn,
                                                           source_field=field, matched_text=match[0]))
    for kind, (en, nn), field, wording in named_terms(row):
        result.setdefault((kind, en), dict(kind=kind, label_en=en, label_nn=nn,
                                          source_field=field, matched_text=wording))
    return [*result.values(), *features.for_chair(row)]
