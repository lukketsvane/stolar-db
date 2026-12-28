"""Cross-check Statens historiska museer exports, public pages and the earlier LSH catalogue.

The CSV export gives current terms and stable object links but omits most dates.
The museum's pages identify the printed dates. The earlier catalogue independently
preserves axis labels, units, counts, inventory numbers and date bounds. These
are versions of one museum catalogue, not independent physical measurements.
"""

import argparse
import csv
import io
import re
import tarfile
import time
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote

from ..common import FACTS, by_id, clean, digest, read_rows, write_rows
from ..seating import TYPES
from ..sources import person

SERVICE = "Statens historiska museer, Sweden"
WEBSITE = "https://samlingar.shm.se"
EXPORT = WEBSITE + "/download/csv?type=object&category="
REVISION = "94dda6b3977ac740c7b46ddf90d7140daa06c84a"
HISTORICAL = "https://github.com/lshSWE/collection/tree/" + REVISION
ARCHIVE = "https://codeload.github.com/lshSWE/collection/tar.gz/" + REVISION
SNAPSHOT = FACTS / "hub" / "swedish.jsonl.gz"
REVIEW = FACTS / "hub" / "swedish-review.csv"
SITES = {"Skoklosters slott": "SKO", "Hallwylska museet": "HWY"}
CATEGORIES = {"Sittmöbler": 646, "Fåtöljer": 33}
HISTORY = {
    "ObjDaten": (104530464, "dc8103316f8b6067999879bd972ec59a8a6fe3c2f0909adce9239a56561942ad"),
    "ObjMass": (13057812, "4dff57c0ff265763ec2a62c3b531009c3d04c2420b784aaeb97870fa2f43d19b"),
}
IDENTIFIER = re.compile(r"[A-F0-9]{8}(?:-[A-F0-9]{4}){3}-[A-F0-9]{12}")
NAMES = {"Stol", "Fåtölj", "Taburett", "Gungstol", "Länstol", "Scabello", "Länstol|Stol"}
AXES = {"Höjd": "height_cm", "Bredd": "width_cm", "Djup": "depth_cm"}
GROUPS = {
    "wood": "al alm ask björk bok ek furu lövträ mahogny rödbok trä valnöt",
    "textile": ("chinz fibertyg kattun kläde lin plysch sammet schagg siden sidenbrokad sidendamast "
                "silke silverbrokad ylle ylledamast yllemoire ylletyg"),
    "leather": "gyllenläder läder saffian skinn",
    "plant fibre": "bambu bast rotting",
    "paper": "papper",
}
TERMS = {value: label for label, terms in GROUPS.items() for value in terms.split()}
PLURAL = re.compile(r"^(?:två|tre|fyra|fem|sex|sju|åtta|nio|tio|stolar|fåtöljer|taburetter)\b", re.I)


def historic_table(archive, table):
    """Read the two fixed UTF-16 tables in memory, never extracting paths from a tar."""
    size, expected = HISTORY[table]
    name = "LSH Github - " + table
    with tarfile.open(archive, "r:gz") as outer:
        file = outer.getmember(f"collection-{REVISION}/{name}.tgz")
        if not file.isfile() or file.size > 22 << 20:
            raise ValueError("Unexpected LSH file")
        with tarfile.open(fileobj=outer.extractfile(file), mode="r:gz") as inner:
            member = inner.getmember(name + ".csv")
            if not member.isfile() or member.size != size:
                raise ValueError("Unexpected LSH table")
            data = inner.extractfile(member).read()
    if digest(data) != expected:
        raise ValueError("Unexpected historical export of " + table)
    with io.TextIOWrapper(io.BytesIO(data), encoding="utf-16", newline="") as stream:
        yield from csv.DictReader(stream, delimiter="|", quoting=csv.QUOTE_NONE)


def historical(archive, accessions):
    objects, keys = {}, {}
    for row in historic_table(archive, "ObjDaten"):
        code = SITES.get(row["AufAufgabeS"])
        number = row["ObjInventarNrS"] + "_" + code if code else ""
        if number not in accessions:
            continue
        if number in objects or row["ObjId"] in keys:
            raise ValueError("Duplicate historical object " + number)
        objects[number] = row
        keys[row["ObjId"]] = number
    if objects.keys() != accessions:
        raise ValueError("Missing historical accession")
    measures = defaultdict(list)
    for row in historic_table(archive, "ObjMass"):
        number = keys.get(row["ObmObjId"])
        if number:
            measures[number].append(row)
    return objects, measures


def candidates(root):
    """Check local identities across both categories, including unselected objects."""
    selected, uris, accessions = {}, set(), set()
    for category, count in CATEGORIES.items():
        path = root / (category + ".csv")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        if len(rows) != count:
            raise ValueError("Compare the new SHM export with the reviewed edition")
        for row in rows:
            number, uri = row["Föremålsnummer"], row["SHM URI"]
            if uri in uris or number in accessions or not number:
                raise ValueError("Missing or duplicate SHM identifier")
            uris.add(uri)
            accessions.add(number)
            if (row["Föremålsbenämning"] not in NAMES or not row["Material"]
                    or sorted(row["Storlek dimension"].split("|")) != sorted(AXES)):
                continue
            key = uri.removeprefix(WEBSITE + "/object/")
            if (not IDENTIFIER.fullmatch(key) or uri != WEBSITE + "/object/" + key
                    or row["Kategori"].split("|")[0] != category or row["Museum"] not in SITES
                    or not number.endswith("_" + SITES[row["Museum"]])):
                raise ValueError("Check SHM category, link or museum on " + number)
            selected[number] = row
    return selected


def text(fragment):
    return clean(re.sub(r"<[^>]+>", " ", fragment))


def fields(page, row):
    """Only take displayed metadata. Reject redirects, title drift, or a non-CC0 page."""
    uri = row["SHM URI"]
    titles = re.findall(r"<h1\b[^>]*>(.*?)</h1>", page, re.S)
    cells = re.findall(r"<th>(.*?)</th>\s*<td>(.*?)</td>", page, re.S)
    values = dict(cells)
    if (len(titles) != 1 or text(titles[0]) != clean(row["Titel"]) or len(values) != len(cells)
            or "All textinformation (metadata) på denna sida är fri att använda enligt licensen CC0" not in text(page)
            or text(values.get("URI", "")).split(" ")[0] != uri):
        raise ValueError("Check SHM page identity, title and licence on " + uri)
    for label in ("Museum", "Föremålsnummer", "Föremålsbenämning", "Kategori", "Antal", "Material"):
        if text(values.get(label, "")) != clean(row[label].replace("|", " ")):
            raise ValueError("Check " + label + " on " + uri)
    return values


def measurements(row, history, cell):
    """Compare each named axis and its unit before converting any values."""
    labels, numbers, units = (row["Storlek " + key].split("|") for key in ("dimension", "värde", "enhet"))
    if sorted(labels) != sorted(AXES) or len(numbers) != 3 or len(units) != 3:
        raise ValueError("Expected exactly three named axes")
    prior = {r["ObmTypMasseS"]: r for r in history}
    if len(history) != 3 or prior.keys() != AXES.keys():
        raise ValueError("Missing or repeated historic axis")
    values, printed = {}, []
    for label, number, unit in zip(labels, numbers, units, strict=True):
        old = prior[label]
        if (not re.fullmatch(r"\d+(?:\.\d+)?", number) or unit not in {"mm", "cm"}
                or unit != old["ObmMasseMS"] or number != old["ObmMasseHF"]
                or old["ObmMasseS"].replace(",", ".") != number + " " + unit
                or old["ObmMasseBemVorS"] or old["ObmMasseBemNachS"]):
            raise ValueError("Unconfirmed overall measurement on " + row["Föremålsnummer"])
        printed.append(f"{label} {number} {unit}")
        values[AXES[label]] = float(Decimal(number) / (10 if unit == "mm" else 1))
    if text(cell).replace(",", ".") != " ".join(printed):
        raise ValueError("SHM page and named values disagree")
    return dict(**values, measurement_text=" | ".join(printed),
                measurement_source="SHM · Storlek / LSH · ObjMass")


def dates(old, cell):
    label = clean(old["ObjDatierungS"])
    start, end = old["ObjJahrVonL"], old["ObjJahrBisL"]
    if not label or not re.fullmatch(r"\d{4}", start) or (end and not re.fullmatch(r"\d{4}", end)):
        raise ValueError("Missing SHM date evidence")
    years = start + (" – " + end if end else "")
    if text(cell) != (years if label == years else years + " " + label) or (end and end < start):
        raise ValueError("Mismatched SHM date label or bounds")
    return dict(dating=label, year_from=int(start), year_to=int(end) if end else None,
                date_source="SHM · Datering / LSH · ObjDatierungS, ObjJahrVonL, ObjJahrBisL")


def credits(row, cell):
    names, uris = (row[field].split("|") if row[field] else [] for field in ("Tillverkare", "Tillverkare URI"))
    if (len(names) != len(uris) or len(set(uris)) != len(uris)
            or text(cell) != " ".join(name + " (Tillverkare)" for name in names)):
        raise ValueError("Check SHM creator list")
    links = re.findall(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', cell, re.S)
    if [(u, text(s)) for u, s in links] != list(zip(uris, names, strict=True)):
        raise ValueError("SHM maker links and names disagree")
    for uri in uris:
        prefix = WEBSITE + "/person/"
        if not uri.startswith(prefix) or not IDENTIFIER.fullmatch(uri[len(prefix):]):
            raise ValueError("Unexpected SHM authority link")
    return [person(k, "Tillverkare", u) for k, u in zip(names, uris, strict=True)]


def category(label, title):
    """The current Swedish title can be more specific than the museum's broad 'Stol' term."""
    if label not in NAMES or PLURAL.match(title):
        raise ValueError("Not a selected SHM seat title")
    for word, kind in (("sgabello", "sgabello"), ("gungstol", "rocking chair"), ("fällstol", "folding chair"),
                       ("taburett", "stool"), ("länstol", "armchair"), ("fåtölj", "armchair"), ("stol", "chair")):
        if re.search(r"\b" + word + r"\b", title, re.I):
            return kind
    raise ValueError("Unrecognised Swedish seat title")


def decision(row, old, history, page):
    """Return a short, reviewable exclusion reason or one catalogue record."""
    number = row["Föremålsnummer"]
    current = fields(page, row)
    title = re.sub(r" +([.,])", r"\1", clean(row["Titel"]))
    quantity = row["Antal"]
    if row["Museum"] != old["AufAufgabeS"] or quantity != old["ObjAnzahlS"]:
        raise ValueError("Historical museum or quantity mismatch on " + number)
    if not all(row["Storlek värde"].split("|")):
        return "incomplete_measurement", None
    if quantity == "1" and PLURAL.match(title):
        return "quantity_title_conflict", None
    if quantity and quantity != "1":
        return "group_without_member_measurements", None
    if not quantity and (row["Museum"] != "Hallwylska museet" or PLURAL.match(title)):
        return "unresolved_quantity", None
    # Hallwyl updated its descriptions, including scabello -> sgabello.
    # Each has a distinct inventory number, a singular title and its own measurements.
    historic_title = re.sub(r" +([.,])", r"\1", clean(old["ObjTitelWeitereM"]))
    if quantity and title != historic_title:
        raise ValueError("Review changed Skokloster title on " + number)
    if not old["ObjDatierungS"] and "Datering" not in current:
        return "no_date", None
    if number in {"VI:K.III:C.a.02._HWY", "VI:K.III:C.a.03._HWY"}:
        # Current 1700–1750 vs 1500–1599, and 1580–1630 vs 1600–1699.
        return "revised_date_bounds", None
    period = dates(old, current["Datering"])
    dims = measurements(row, history, current["Storlek"])
    if not all(20 <= dims[name] <= 210 for name in AXES.values()):
        return "outside_size_range", None
    makers = credits(row, current.get("Tillverkare", ""))
    medium = row["Material"].split("|")
    groups = {TERMS[k.casefold()] for k in medium}
    kind = category(row["Föremålsbenämning"], title)
    key = row["SHM URI"].rsplit("/", 1)[1]
    url = EXPORT + quote(row["Kategori"].split("|")[0])
    return "included", dict(
        id="SHM-" + key, museum="SHM", institution=row["Museum"], source_id=key, accession=number,
        title=title, type_en=kind, type=TYPES[kind], **period, makers=makers, medium=", ".join(medium),
        material_groups=[k for k in GROUPS if k in groups], credit_line=row["Museum"] + " / SHM · CC0",
        **dims, seat_height_cm=None, seat_height_label=None, museum_url=row["SHM URI"], record_url=url,
    )


def review_line(row, old, page, status):
    key = row["SHM URI"].rsplit("/", 1)[1]
    displayed = dict(re.findall(r"<th>(.*?)</th>\s*<td>(.*?)</td>", page, re.S))
    return dict(status=status, accession=row["Föremålsnummer"], institution=row["Museum"],
                id="SHM-" + key if status == "included" else "", source_id=key, lsh_id=old["ObjId"],
                title=clean(row["Titel"]), recorded_quantity=row["Antal"],
                measurement_text=text(displayed["Storlek"]), dating=text(displayed.get("Datering", "")),
                earlier_dating=clean(old["ObjDatierungS"]), earlier_year_from=old["ObjJahrVonL"],
                earlier_year_to=old["ObjJahrBisL"], museum_url=row["SHM URI"])


def review_csv(rows):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        if any(value.lstrip().startswith(("=", "+", "-", "@")) for value in row.values()):
            raise ValueError("Unsafe value in SHM review")
        writer.writerow(row)
    return out.getvalue().encode("utf-8-sig")


def read_page(url, cached):
    if cached:
        return (cached / (url.rsplit("/", 1)[1] + ".html")).read_text(encoding="utf8")
    import requests
    time.sleep(1)
    reply = requests.get(url, headers={"User-Agent": "STOLAR/2 (+https://github.com/lukketsvane/stolar-db)"},
                         timeout=(10, 40))
    reply.raise_for_status()
    if reply.url != url:
        raise ValueError("Moved SHM record " + url)
    return reply.content.decode("utf8")


def reconcile(root, cached):
    selected = candidates(root)
    old, history = historical(root / "source.tar.gz", set(selected))
    records, review = [], []
    for number, row in sorted(selected.items()):
        page = read_page(row["SHM URI"], cached)
        status, item = decision(row, old[number], history[number], page)
        if item:
            records.append(item)
        review.append(review_line(row, old[number], page, status))
    by_id(records)
    return sorted(records, key=lambda r: r["id"]), review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Directory with the two SHM CSVs and source.tar.gz")
    parser.add_argument("output", type=Path, help="Compressed JSON lines for included records")
    parser.add_argument("review", type=Path, help="CSV of all candidate accessions and decisions")
    parser.add_argument("--cached", type=Path, help="Optionally read public pages as <uuid>.html")
    args = parser.parse_args()
    records, review = reconcile(args.root, args.cached)
    encoded = review_csv(review)
    if args.output.exists() and list(read_rows(args.output)) != records:
        raise ValueError("SHM records have changed. Compare using a fresh path.")
    if args.review.exists() and args.review.read_bytes() != encoded:
        raise ValueError("SHM decisions have changed. Compare using a fresh path.")
    if not args.output.exists():
        write_rows(args.output, records)
    if not args.review.exists():
        args.review.write_bytes(encoded)
    print(len(records), "SHM records,", sum(len(r["makers"]) for r in records), "credits")
    print(dict(Counter(r["status"] for r in review)))


if __name__ == "__main__":
    main()
