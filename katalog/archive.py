"""Connect every original catalogue page to its outcome in the reviewed release."""

import csv
from functools import lru_cache
import re
from urllib.parse import quote

from .common import ROOT, V1, by_id, csv_rows, safe_id
from .inputs import read_json
from .schema import REPOSITORY

CROSSWALK = "v1-crosswalk.csv"
PAGE_ROOT = f"{REPOSITORY}/blob/{V1}/STOLAR/pages/"


def pages(directory, old):
    """Notion export filenames contain page IDs and are not object identifiers."""
    linked = {}
    for path in sorted(directory.glob("*.md")):
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Unexpected archive file {path.name}")
        text = path.read_text(encoding="utf-8")
        ids = re.findall(r"^Objekt-ID: (.+)$", text, re.M)
        urls = re.findall(r"^Nasjonalmuseet: (.+)$", text, re.M)
        if len(ids) != 1 or len(urls) != 1:
            raise ValueError(f"Ambiguous archive record {path.name}")
        key = safe_id(ids[0])
        if key not in old or key in linked:
            raise ValueError("Unknown or repeated archive ID " + key)
        if urls[0].rstrip("/") != old[key]["museum_url"].rstrip("/"):
            raise ValueError("Conflicting museum URLs in archive for " + key)
        linked[key] = {**old[key], "legacy_page_url": PAGE_ROOT + quote(path.name, safe="")}
    if linked.keys() != old.keys():
        raise ValueError("The STOLAR/pages directory must cover all original IDs")
    return linked


@lru_cache(maxsize=1)
def originals():
    """Require agreement across the three checked-in v1 representations."""
    directory = ROOT / "STOLAR"
    old = by_id(read_json(directory / "api.json")["chairs"])
    table = by_id(csv_rows(directory / "STOLAR.csv"), key="Objekt-ID")
    if old.keys() != table.keys():
        raise ValueError("Original STOLAR IDs differ between the CSV and API")
    for key, item in old.items():
        if item["museum_url"] != table[key]["Nasjonalmuseet"]:
            raise ValueError("Conflicting CSV museum URL for " + key)
    return pages(directory / "pages", old)


def crosswalk(old, rows, report):
    """Keep one line per original ID. Sharing a photo never merges object identities."""
    if report["pending"]:
        raise ValueError("Cannot map an incomplete selection")
    chosen = by_id(rows)
    source = report["source_exclusions"]
    models = report["model_and_photo_exclusions"]
    result = []
    for key, item in sorted(old.items()):
        if sum(key in group for group in (chosen, source, models)) != 1:
            raise ValueError("Missing or conflicting selection for " + key)
        row = chosen.get(key)
        if row:
            if (item["museum_url"].rstrip("/") != row["museum_url"].rstrip("/")
                    or item["legacy_page_url"] != row["legacy_page_url"]):
                raise ValueError("Changed object identity for " + key)
            status, reasons = "included", []
        else:
            status, reasons = (("source_exclusion", source[key]) if key in source
                               else ("model_or_photo_exclusion", models[key]))
            if not reasons or any(not re.fullmatch(r"[a-z][a-z0-9_]*(?::[A-Za-z0-9_.-]+)?", v)
                                  for v in reasons):
                raise ValueError("Missing or invalid exclusion reason for " + key)
        result.append(dict(id=key, status=status, reasons="|".join(reasons),
                           model_method=row["model_method"] if row else "",
                           model_path=row["model_path"] if row else "",
                           museum_url=item["museum_url"], legacy_page_url=item["legacy_page_url"]))
    return result


def write_crosswalk(folder, rows, report):
    records = crosswalk(originals(), rows, report)
    path = folder / CROSSWALK
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    if list(csv_rows(path)) != records:
        raise ValueError("STOLAR v1 crosswalk round trip failed")
