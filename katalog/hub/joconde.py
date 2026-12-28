"""Reconcile selected French museum furniture with the Joconde catalogue and POP.

Use only public object metadata under Licence Ouverte 2.0. No photos, essays,
biographical statements, private collection information or general text fields
are copied. The source CSV uses vertical bars, including in some quoted data.
"""

import argparse
import csv
import json
import re
import time
from collections import Counter
from pathlib import Path

from ..common import FACTS, by_id, clean, hashfile, read_rows, write_rows
from ..inputs import read_json
from ..seating import TYPES
from ..sources import person

UPSTREAM = "https://www.data.gouv.fr/datasets/collections-des-musees-de-france-base-joconde"
ARCHIVE = "https://ministere-culture.s3.sbg.io.cloud.ovh.net/POP/joconde.csv"
ARCHIVE_DATE = "2026-12-23"
DIGEST = "b35622846239cabc8513fa7b81453aa951490b73b3af146d831d84a4d25fb4c0"
NOTICE = "https://pop.culture.gouv.fr/notice/joconde/"
LICENCE = "https://www.etalab.gouv.fr/licence-ouverte-open-licence/"
SNAPSHOT = FACTS / "hub" / "joconde.jsonl.gz"
SELECTION = FACTS / "hub" / "joconde-selection.json"
SERVICE = "Collections des musées de France (Joconde)"
FIELDS = {
    "REF": "Reference", "MUSEO": "Code_Museofile", "INV": "Numero_inventaire",
    "VILLE_M": "Ville", "NOMOFF": "Nom_officiel_musee", "DENO": "Denomination",
    "APPL": "Appellation", "TITR": "Titre", "DIMS": "Mesures", "TECH": "Materiaux_techniques",
    "MILL": "Millesime_de_creation", "PERI": "Periode_de_creation", "AUTR": "Auteur",
}
SEAT = re.compile(
    r"(?:siège;)?(fauteuil|chaise|bergère|tabouret|escabelle|chaise haute|chaise d'enfant|chauffeuse|"
    r"trône|chaise pliante|fauteuil de bureau|fauteuil à bascule|chaise à bascule)"
    r"(?:;siège|;(?:partie|élément) d'(?:un )?ensemble|;fauteuil;siège)?", re.I)
KINDS = {"fauteuil": "armchair", "bergère": "armchair", "tabouret": "stool", "escabelle": "stool",
         "chaise haute": "child's chair",
         "chaise d'enfant": "child's chair", "trône": "throne", "chaise pliante": "folding chair",
         "fauteuil de bureau": "desk chair", "chaise à bascule": "rocking chair",
         "fauteuil à bascule": "rocking chair"}
EXCLUDE = re.compile(r"\b(?:paire|chaises|fauteuils|tabourets|canapés?|jouets?|poupée|miniature|maquette|"
                     r"repose-pieds|marchepied|chaise longue|chaise à porteurs|chaise percée)\b", re.I)
NUMBER = r"(\d+(?:[.,]\d+)?)"
# French l. (largeur) is distinct from L. (longueur). A length is never
# silently mapped to width or depth. Weight and volume after the triple are ignored.
AXES = re.compile(r"\s*[,;]\s*".join(
    rf"(?:{axis})\s+(?:en\s+cm\s*{NUMBER}|{NUMBER}\s*cm)" for axis in
    (r"Hauteur|H\.", r"Largeur|l\.", r"Profondeur|P\.|Pr\."))
    + r"(?:\s*[,;]\s*(?:(?:Vol\.|VOLUM\.)\s*\d+(?:[.,]\d+)?|Poids \(type dimension\) \d+(?:[.,]\d+)? kg))?")
PERIOD = re.compile(r"(?:(?:([1-4])(?:er|e) quart|([12])(?:ère|e) moitié) (?:du )?)?(\d\d)e siècle")
DATE = re.compile(
    r"(?:en |vers )?(\d{4})(?: ?\(?(?:vers)\)?)?|"
    r"(\d{4})\s*-\s*(\d{4})(?: \(entre\))?|entre (\d{4}) et (\d{4})|"
    r"(\d{4}) de,(\d{4}) à|(\d{4}) entre,(\d{4}) et", re.I)
LIFETIME = re.compile(r" \((?:vers )?(?:\d{4}|\?)? *- *(?:\d{4}|\?)?\)")
ROLE = re.compile(r" \(([eé]b[eé]niste|menuisier|inventeur|tapissier|fabricant, marchand)\)$", re.I)
QUALIFIER = re.compile(r" \((attribué à|d'après)\)$", re.I)
ALIAS = re.compile(r"JACOB François Honoré Georges;JACOB-DESMALTER \(dit\)")
# Include a label only when the French source names the material or technique.
MATERIALS = {
    "wood": r"bois|acajou|hêtre|noyer|frêne|chêne|orme|fruitier|cerisier|[eé]bène|châtaignier|résineux|amarante",
    "metal": r"métal|fer|acier|or|argent|cuivre|cuivreux|bronze|laiton",
    "textile": r"textile|tissus?|toile|satin|velours?|soie|broderie|brodé|laine|damas|damassé|lampas|lin|tapisserie|"
               r"étoffe|coton|passementerie|feutre|taffetas|gros de tours|moleskine",
    "leather": r"cuir|basane|peau",
    "plant fibre": r"cannage|canné|canne|rotin|osier|jonc|paille|paillage|jute|chanvre|fibre végétale|roseau",
    "polymer": r"polypropylène",
    "padding": r"crin",
    "stone": r"marbre",
    "ceramic": r"porcelaine",
    "bone and ivory": r"os",
    "surface finish": r"peint|laqué|laque|doré|dorure|polychromie|teinté",
}
FACETS = {k: re.compile(r"\b(?:" + v + r")\b", re.I) for k, v in MATERIALS.items()}


def dimensions(text):
    match = AXES.fullmatch(clean(text))
    if not match:
        return None
    values = [float(v.replace(",", ".")) for v in match.groups() if v]
    if len(values) != 3 or not all(20 <= v <= 210 for v in values):
        return None
    return dict(zip(("height_cm", "width_cm", "depth_cm"), values, strict=True))


def period(label):
    """Inclusive century, half and quarter bounds with no invented date within them."""
    if not (match := PERIOD.fullmatch(label)):
        return None
    q, half, century = match.groups()
    width = 25 if q else 50 if half else 100
    end = (int(century) - 1) * 100 + width * int(q or half or 1)
    if not 1500 <= end <= 2026:
        return None
    return end - width + 1, end


def dates(mill, peri):
    label = clean(mill)
    periods = [p for p in clean(peri).split(";") if p]
    if re.search(r"av\.|[?]", peri, re.I):
        return None
    if label:
        match = DATE.fullmatch(label)
        if not match:
            return None
        values = [int(v) for v in match.groups() if v]
        start, end = values[0], values[-1]
        if not 1450 <= start <= end <= 2026:
            return None
        # Some sources use 1700–1799 for the eighteenth century. Keep their
        # explicit years. Withhold disagreements larger than a boundary year.
        bounds = [p for text in periods if (p := period(text))]
        if bounds and all(end < a - 1 or start > b + 1 for a, b in bounds):
            return None
        # The tabular export puts the date before its qualifier. Restore
        # natural French word order while keeping the same years and meaning.
        if label.endswith(" de," + str(end) + " à"):
            label = f"De {start} à {end}"
        elif " entre," in label or label.endswith("(Entre)"):
            label = f"Entre {start} et {end}"
        elif start == end and "vers" in label.lower():
            label = f"Vers {start}"
        return label, start, end, "Joconde · Millesime_de_creation"
    if len(periods) == 1 and (years := period(periods[0])):
        return periods[0], *years, "Joconde · Periode_de_creation"
    return None


def credits(text):
    """Split the controlled author list while keeping named roles and uncertainty."""
    result = []
    text = ALIAS.sub("JACOB François Honoré Georges, dit JACOB-DESMALTER", clean(text))
    for entry in text.split(";"):
        name = LIFETIME.sub("", clean(entry))
        if (not name or re.match(r"^(?:anonyme\b|manufacture indéterminée)", name, re.I)
                or name.endswith(" (commanditaire)")):
            continue
        role = qualifier = ""
        if match := ROLE.search(name):
            role, name = match[1], name[:match.start()]
            if re.fullmatch("[eé]b[eé]niste", role, re.I):
                role = "ébéniste"
        if match := QUALIFIER.search(name):
            qualifier, name = match[1], name[:match.start()]
        if name.startswith("attribué à "):
            qualifier, name = "attribué à", name.removeprefix("attribué à ")
        credit = person(name, role, qualifier=qualifier)
        if credit not in result:
            result.append(credit)
    return result


def accession(row):
    return clean(row["Numero_inventaire"].split(";")[0])


def identity(row):
    return clean(row["Code_Museofile"]), accession(row).casefold()


def designation(row):
    kind = SEAT.fullmatch(clean(row["Denomination"]))
    if not kind or row["MANQUANT"]:
        return None
    title = clean(row["Titre"]) or clean(row["Appellation"]) or kind[1]
    if (EXCLUDE.search(title + " " + row["Domaine"]) or len(title) > 200
            or any(not clean(row[key]) for key in ("Nom_officiel_musee", "Ville", "Materiaux_techniques"))):
        return None
    if re.search(r"\b(?:d'enfant|chaise haute)\b", title, re.I):
        return title, "child's chair"
    if re.match(r"^(?:fauteuil|chaise) de bureau\b", title, re.I):
        return title, "desk chair"
    if re.match(r"^chaise de lecteur\b", title, re.I):
        return title, "reading chair"
    return title, KINDS.get(kind[1].casefold(), "chair")


def material_label(text):
    """Space the public list and collapse adjacent verbatim duplicates only."""
    value = re.sub(r"\s*;\s*", "; ", clean(text))
    return re.sub(r"(^|[,;] )([^,;]+)(?:[,;] \2)+(?=[,;]|$)", r"\1\2", value)


def normalize_field(value, field):
    if isinstance(value, list):
        # In the official CSV only the year components use a comma.
        value = ("," if field == "MILL" else ";").join(value)
    return clean(value)


def page_evidence(text, key):
    """Read the public POP notice attached to this page, without executing site scripts."""
    decoder = json.JSONDecoder()
    for chunk in re.findall(r"<script[^>]*>self\.__next_f\.push\((.+?)\)</script>", text, re.S):
        if "DIMS" not in chunk or "notice" not in chunk:
            continue
        data = json.loads(chunk)
        if len(data) != 2 or not isinstance(data[1], str):
            continue
        for m in re.finditer(r'"notice":(?=\{)', data[1]):
            record = decoder.raw_decode(data[1], m.end())[0]
            if record.get("REF") == key and record.get("BASE") == SERVICE:
                return record
    raise ValueError("No corresponding public notice for " + key)


def check_page(row, page):
    key = row["Reference"]
    notice = page_evidence(page, key)
    diff = [field for field, column in FIELDS.items() if normalize_field(notice[field], field) != clean(row[column])]
    if diff:
        raise ValueError(f"Joconde catalogue and POP disagree on {key}: {', '.join(diff)}")
    return clean(notice["COPY"]) or None


def observation(row, page):
    key = row["Reference"]
    kind = designation(row)
    dating = dates(row["Millesime_de_creation"], row["Periode_de_creation"])
    values = dimensions(row["Mesures"])
    medium = material_label(row["Materiaux_techniques"])
    tags = [label for label, pattern in FACETS.items() if pattern.search(medium)]
    if (not re.fullmatch(r"[A-Za-z0-9]+", key) or not re.fullmatch(r"M\d{4}", row["Code_Museofile"])
            or not accession(row) or not kind or not dating or not values or not tags):
        raise ValueError("Check eligibility of " + key)
    museum = clean(row["Nom_officiel_musee"])
    city = clean(row["Ville"])
    institution = museum[:1].upper() + museum[1:]
    if not institution.endswith(city):
        institution += ", " + city
    title, label = kind
    for author in row["Auteur"].split(";"):
        if "d'après" in author:
            continue
        for birth, death in re.findall(r"\((?:vers )?(\d{4}) *- *(\d{4})?\)", author):
            if int(birth) > dating[2] or death and int(death) < dating[1]:
                raise ValueError("Check the author and object dates on " + key)
    credit_line = check_page(row, page)
    return dict(id="JOC-" + key, museum="JOC", institution=institution, source_id=key,
                accession=accession(row), title=title, type_en=label, type=TYPES[label],
                dating=dating[0], year_from=dating[1], year_to=dating[2], date_source=dating[3],
                makers=credits(row["Auteur"]), medium=medium, material_groups=tags, credit_line=credit_line,
                **values, measurement_source="Joconde · Mesures / POP · hauteur × largeur × profondeur",
                measurement_text=clean(row["Mesures"]), seat_height_cm=None, seat_height_label=None,
                museum_url=NOTICE + key, record_url=UPSTREAM)


def read_archive(archive, selection):
    """Cross-check primary inventory numbers across the whole 1M+ record export."""
    if hashfile(archive) != DIGEST:
        raise ValueError("Expected the Joconde export dated " + ARCHIVE_DATE)
    counts, found = Counter(), {}
    codes = {item["museum"] for item in selection.values()}
    csv.field_size_limit(50 << 20)
    with archive.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="|"):
            if None in row or None in row.values():
                raise ValueError("Joconde column mismatch")
            if row["Code_Museofile"] in codes:
                counts[identity(row)] += 1
            key = row["Reference"]
            if key in selection:
                spec = selection[key]
                if (key in found or not re.fullmatch("[A-Za-z0-9]+", key) or
                        (row["Code_Museofile"], accession(row)) != (spec["museum"], spec["accession"])):
                    raise ValueError("Check Joconde selection " + key)
                found[key] = row
    if found.keys() != selection.keys() or not found:
        raise ValueError("Missing reviewed French accessions")
    repeated = [key for key, r in found.items() if counts[identity(r)] != 1]
    if repeated:
        raise ValueError("Non-unique Joconde inventory number on " + ", ".join(repeated))
    return found


def refresh(key):
    import requests
    time.sleep(1.5)
    url = NOTICE + key
    response = requests.get(url, headers={"User-Agent": "STOLAR-catalogue/2 (+https://github.com/lukketsvane/stolar-db)"},
                            timeout=(10, 40))
    response.raise_for_status()
    if response.url != url:
        raise ValueError("Moved Joconde notice " + key)
    return response.content.decode("utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cached", type=Path, help="Previously captured public pages named <reference>.html")
    args = parser.parse_args()
    found = read_archive(args.archive, read_json(SELECTION))
    rows = []
    for key, row in sorted(found.items()):
        page = (args.cached / (key + ".html")).read_text(encoding="utf8") if args.cached else refresh(key)
        rows.append(observation(row, page))
    by_id(rows)
    if args.output.exists():
        if rows != list(read_rows(args.output)):
            raise ValueError("Updated French evidence. Compare with a new output before publishing.")
    else:
        write_rows(args.output, rows)
    print(len(rows), "Joconde records,", len({r["institution"] for r in rows}), "museums,",
          sum(len(r["makers"]) for r in rows), "credits")


if __name__ == "__main__":
    main()
