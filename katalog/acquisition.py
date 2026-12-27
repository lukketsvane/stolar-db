"""Identify explicit museum acquisition methods without dating the object.

Use a labelled acquisition when available. Otherwise only a short list of
unambiguous credit formulas is eligible. A donor's name or the word 'fund'
does not establish how the museum obtained a particular chair.
"""

from datetime import date
import re

from .common import clean

METHODS = ("gift", "bequest", "purchase", "exchange", "loan", "deposit", "transfer", "acceptance_in_lieu")
DUTCH = {"schenking": "gift", "aankoop": "purchase", "legaat": "bequest", "ruil": "exchange"}
ENGLISH = {"VA", "MET", "RM", "AIC", "CMA", "MIA", "CH", "NMAAHC", "NMAH", "MV", "JPGM"}


def dutch_year(statement):
    """Read a complete acquisition field. Keep partial ISO dates at their original precision."""
    match = re.fullmatch(r"([a-z]+) ((?:1[5-9]|20)[0-9]{2})(?:-(\d{2})(?:-(\d{2}))?)?", clean(statement))
    if not match or match[1] not in DUTCH:
        return None
    _, y, m, d = match.groups()
    try:
        return date(int(y), int(m or 1), int(d or 1)).year
    except ValueError:
        return None


def credit_method(row):
    """Classify the lead credit without counting fund names as donations."""
    code, credit = row["museum"], clean(row.get("credit_line")).casefold()
    if code == "NMAAHC":
        credit = credit.removeprefix(
            "collection of the smithsonian national museum of african american history and culture, "
        )
    if code == "NM":
        if credit.startswith("testamentarisk gave"):
            return "bequest"
        if re.match(r"gave(?=\b|\d{4}\b)", credit):
            return "gift"
        if re.match(r"kjøp(?:t)?\b", credit):
            return "purchase"
        return {"lån": "loan", "deponert": "deposit", "overført": "transfer"}.get(credit.partition(" ")[0])
    if code == "WAM":
        if credit.endswith("by bequest."):
            return "bequest"
        if credit.endswith("by purchase."):
            return "purchase"
    if code not in ENGLISH:
        return None
    if code == "VA" and credit.startswith("accepted ") and "in lieu of inheritance tax" in credit:
        return "acceptance_in_lieu"
    if re.match(r"(?:museum )?purchased?\b", credit):
        return "purchase"
    if re.search(r"\b(?:by exchange|gift of (?:the )?funds|part of (?:a )?larger bequest)\b", credit):
        return None
    if re.match(r"(?:(?:given|kindly given|gifted|presented) by|(?:private |museum )gift|gift (?:of|in)|donation from)\b", credit):
        return "gift"
    if re.match(r"bequeathed by\b|bequest of\b", credit):
        return "bequest"
    if re.match(r"lent by\b|on loan from\b", credit):
        return "loan"
    if re.match(r"transferred from\b|transfer from\b", credit):
        return "transfer"
    if code in {"MET", "MIA"}:
        match = re.match(r"[^,]+ collection, (gift|bequest) of\b", credit)
        return match[1] if match else None
    return None


def method(row):
    """Leave contradictory statements for the reader to resolve."""
    credit = credit_method(row)
    statement = row.get("acquisition_statement")
    if not statement:
        return credit
    if row["museum"] != "RM" or not dutch_year(statement):
        raise ValueError("Unexpected acquisition source or date")
    labelled = DUTCH[statement.partition(" ")[0]]
    return labelled if credit in (None, labelled) else None


def fields(row):
    statement = row.get("acquisition_statement")
    if statement is not None and (not statement or clean(statement) != statement):
        raise ValueError("Invalid acquisition statement")
    if row["museum"] == "RM" and row.get("accession_year") != dutch_year(statement):
        raise ValueError("Unconfirmed Rijksmuseum acquisition year")
    return dict(acquisition_method=method(row), acquisition_statement=statement)
