"""Dated use and public exhibitions, kept separate from production chronology."""

from datetime import date
import re

from .common import clean

USE = "Finna · käyttö"
SHOW = "Finna · näyttely"
CMA = "CMA · exhibitions.current"
KINDS = ("year", "range", "from", "day", "dates", "opening", "text", "undated")
SOURCES = (USE, SHOW, CMA)
FINNISH_DAY = r"\d{1,2}\.\d{1,2}\.\d{4}"
# Only date words and numbers in use labels. Names of residents, street
# addresses and free-form accounts of private use are outside this scope.
USE_WORDS = {
    "käyttöaika", "alkaen", "luku", "luvulta", "luvun", "alkuvuosilta", "luvulle", "l",
    "arvio", "viimeistään", "aikaisintaan", "ennen", "noin",
}


def iso_day(value):
    day, month, year = map(int, value.split("."))
    return date(year, month, day).isoformat()


def period(source, label):
    """Return only bounds explicitly supported by this event's own date field."""
    low = high = start = end = None
    kind = "text" if label else "undated"
    if source == CMA and label:
        start = date.fromisoformat(label).isoformat()
        low, kind = int(start[:4]), "opening"
    elif source == SHOW and label:
        if days := re.fullmatch(rf"({FINNISH_DAY})\s+({FINNISH_DAY})", label):
            start, end = map(iso_day, days.groups())
            if start > end:
                raise ValueError("Exhibition closes before it opens")
            low, high, kind = int(start[:4]), int(end[:4]), "dates"
    elif source == USE and label:
        text = label.removeprefix("käyttöaika ").strip()
        other_period = re.fullmatch(
            r"\d{4}-luvulta (?:\d{4}\(\?\)-luvulle|vuoteen \d{4})|\d{4}/\d{4}-luvu\(i\)lla"
            r"|\d{4} - (?:0?[1-9]|1[0-2])/\d{4}", text)
        if not other_period and not (re.search(r"\b\d{4}\b", text) and re.fullmatch(r"[\w.,;() -]+", text)
                                     and set(re.findall(r"[^\W\d_]+", label.casefold())) <= USE_WORDS):
            raise ValueError("Unsupported use date")
        if re.fullmatch(r"\d{4}", text):
            low = high = int(text)
            kind = "year"
        elif span := re.fullmatch(r"(\d{4})\s*-\s*(\d{4})?", text):
            low = int(span[1])
            if span[2]:
                high = int(span[2])
                if low > high:
                    raise ValueError("Reversed use period")
                kind = "range"
            else:
                kind = "from"
        elif re.fullmatch(FINNISH_DAY, text):
            start = end = iso_day(text)
            low = high = int(start[:4])
            kind = "day"
    return dict(date_kind=kind, year_from=low, year_to=high, start_date=start, end_date=end)


def event(source, title, label, source_id=None):
    """Create one link. No date is inferred from words or years in an exhibition title."""
    title = clean(title) or None
    label = clean(label) or None
    source_id = clean(source_id) or None
    if source == USE:
        if not label or title or source_id:
            raise ValueError("Use history must contain a date label only")
    elif source in (CMA, SHOW):
        if not title or (source == CMA and (not source_id or not source_id.isdigit())):
            raise ValueError("Missing exhibition title or identifier")
        if source == SHOW and source_id:
            raise ValueError("Unverified exhibition identifier")
    else:
        raise ValueError("Unknown event source")
    return dict(kind="use" if source == USE else "exhibition", title=title, source=source,
                source_id=source_id, date_label=label, **period(source, label))


def finnish(root):
    records = []
    for node in root.findall(".//event"):
        role = clean(node.findtext("eventType/term")).casefold()
        if role not in ("käyttö", "näyttely"):
            continue
        dates = [clean(x.text) for x in node.findall("eventDate/displayDate") if clean(x.text)]
        if role == "käyttö":
            values = [event(USE, None, label) for label in dates]
        else:
            title = clean(node.findtext("eventName/appellationValue"))
            if not title:
                continue
            values = [event(SHOW, title, label) for label in dates or [None]]
        for item in values:
            if item not in records:
                records.append(item)
    return records


def cleveland(source):
    records = []
    # 'current' is the schema label. It includes past shows. The legacy field
    # mixes citations with unstructured notes and is not used here.
    for item in (source.get("exhibitions") or {}).get("current") or []:
        if not item.get("id") or not clean(item.get("title")):
            continue
        label = clean(item.get("opening_date")).split("T", 1)[0]
        entry = event(CMA, item["title"], label, item["id"])
        if entry not in records:
            records.append(entry)
    return records


def validate(row):
    seen = set()
    for value in row["history_events"]:
        source = value["source"]
        required = "CMA" if source == CMA else "FI"
        entry = event(source, value["title"], value["date_label"], value["source_id"])
        key = (source, value["title"], value["date_label"], value["source_id"])
        if key in seen or entry != value or row["museum"] != required:
            raise ValueError("Inconsistent object history for " + row["id"])
        seen.add(key)
