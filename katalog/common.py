"""Shared I/O. All release files have deterministic ordering and encoding."""

import csv
import gzip
import hashlib
import html
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "STOLAR" / "v2"
FACTS = Path(__file__).parent / "data"
V1 = "a21e4b2f4844f026f80ba475bd8d24c788970d27"
PIPELINE = "stolar-mesh-2.0"
BRIEF_DATE = "V&A · briefDescription"
MUSEUMS = {
    "NM": "Nasjonalmuseet",
    "VA": "Victoria and Albert Museum",
    "RM": "Rijksmuseum",
    "MET": "The Metropolitan Museum of Art",
    "CMA": "Cleveland Museum of Art",
    "MIA": "Minneapolis Institute of Art",
    "MNF": "Mobilier national",
    "JPGM": "J. Paul Getty Museum",
    "MKG": "Museum für Kunst und Gewerbe Hamburg",
    "AIC": "Art Institute of Chicago",
    "WAM": "Walters Art Museum",
    "MV": "Museums Victoria",
    "WM": "Wien Museum",
    "CH": "Cooper Hewitt, Smithsonian Design Museum",
    "FI": "Finna",
    "NMAFA": "National Museum of African Art, Smithsonian Institution",
    "NMAH": "National Museum of American History, Smithsonian Institution",
    "NMAAHC": "National Museum of African American History and Culture, Smithsonian Institution",
}


def clean(value):
    if value is None:
        return ""
    text = re.sub(r"&(?:#\d+|#x[0-9a-fA-F]+|[a-zA-Z]+);", lambda m: html.unescape(m[0]), str(value))
    return " ".join(unicodedata.normalize("NFC", text).replace("\x7f", " ").split())


def many(seq):
    if isinstance(seq, list):
        return seq
    return [seq] if seq else []


def unique(values):
    return list(dict.fromkeys(v for v in map(clean, values or []) if v))


def join(seq, sep=", "):
    return sep.join(unique(seq))


def safe_id(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,100}", value) or ".." in value:
        raise ValueError(f"Unsafe object ID {value!r}")
    return value


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hashfile(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def dumps(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def museum_attribution(row):
    """Keep the museum's artist, title and photo credit together in standalone models."""
    if row.get("museum") == "AIC":
        return join([row["title"], "Art Institute of Chicago " + row["accession"],
                     "Source photograph by " + row["image_credit"], "3D interpretation by STOLAR"], ". ")
    if row.get("museum") == "NM" and row["image_rights"] == "https://creativecommons.org/licenses/by/4.0/":
        creators = join(join([m["name"], m.get("role"), m.get("qualifier")], " · ") for m in row["makers"])
        return join([creators, row["title"], "Photo by " + row["image_credit"], "The National Museum"], ". ")


def fingerprint(row, rotation, correction=None, reconstruction=None):
    """Identify the catalogue fields embedded in or used to scale the mesh."""
    keys = ["id", "accession", "title", "image_credit", "image_rights", "museum_url",
            "height_cm", "width_cm", "depth_cm"]
    inputs = [PIPELINE, [row[k] for k in keys], rotation]
    if credit := museum_attribution(row):
        inputs.append([credit, row["image_url"]])
    if correction:
        inputs.append(sorted(correction.items()))
    if reconstruction:
        inputs.append(["reviewed reconstruction", sorted(reconstruction.items())])
    return digest(dumps(inputs).encode())


def compressed(data):
    # Fix gzip's OS field too, so Linux and macOS snapshots agree.
    packed = gzip.compress(data, compresslevel=9, mtime=0)
    return packed[:9] + b"\xff" + packed[10:]


def write_rows(path, rows):
    path.parent.mkdir(exist_ok=True, parents=True)
    data = "".join(dumps(row) + "\n" for row in rows).encode("utf-8")
    if path.suffix == ".gz":
        data = compressed(data)
    path.write_bytes(data)


def read_rows(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def csv_rows(path):
    with open(path, encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def by_id(rows, key="id"):
    result = {}
    for row in rows:
        ident = safe_id(row[key])
        if ident in result:
            raise ValueError(f"Duplicate ID: {ident}")
        result[ident] = row
    return result
