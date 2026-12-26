"""Field-level comparisons to earlier museum catalogue extracts.

The comparison uses the museum label (before chronological reconciliation)
and the normalized transcription of the source text. Formatting, translation,
and a different scope of description can all produce differences.
"""

from functools import lru_cache

from . import nasjonal
from .common import FACTS, by_id, clean, read_rows
from .schema import REPOSITORY, TAG

MET = "The Met · 2021–2022"
NM = "Nasjonalmuseet · 2020"
MET_LINK = f"{REPOSITORY}/blob/{TAG}/katalog/data/README.md#historisk-kryssjekk-av-the-met"
NM_LINK = nasjonal.REPOSITORY + "/tree/" + nasjonal.VERSION
# Preserve the original seven-field Met comparison for existing clients.
MET_FIELDS = ("title", "object_type", "medium", "dating", "year_from", "year_to", "culture")
FIELDS = (*MET_FIELDS, "credit_line", "measurement_text")
CURRENT = {"dating": "source_dating", "year_from": "source_year_from", "year_to": "source_year_to"}


@lru_cache(maxsize=2)
def met_index(directory=FACTS):
    return by_id(read_rows(directory / "met-history.jsonl"))


def compare(row, met=None, norwegian=None):
    key = row["id"]
    old_met = (met if met is not None else met_index()).get(key)
    old_nm = (norwegian if norwegian is not None else nasjonal.history()).get(key)
    if old_met and old_nm:
        raise ValueError("Conflicting historical references for " + key)
    old = old_met or old_nm
    source = link = None
    differences = []
    if old:
        if (row["museum"] != ("MET" if old_met else "NM") or old["id"] != key
                or old["accession"] != row["accession"]):
            raise ValueError("Cannot match historical accession: " + key)
        if old_met:
            source, link = MET, MET_LINK
            fields = FIELDS
        else:
            source, link = NM, NM_LINK
            fields = ("object_type", "medium", "dating", "measurement_text")
        for name in fields:
            then = clean(old["dimensions" if old_met and name == "measurement_text" else name])
            now = clean(row[CURRENT.get(name, name)])
            if name == "measurement_text" and old_nm:
                # The historical preview gives dimensions without separate weight.
                now = now.split(" | ", 1)[0]
            if then != now:
                differences.append(dict(field=name, previous_value=then or None, current_value=now or None))
    return dict(earlier_catalogue=source, earlier_catalogue_url=link, catalogue_differences=differences,
                met_history_dating=old_met["dating"] if old_met else None,
                met_history_changes=[d["field"] for d in differences if old_met and d["field"] in MET_FIELDS])


def validate(row):
    if any(row[k] != value for k, value in compare(row).items()):
        raise ValueError("Inconsistent historical catalogue comparison for " + row["id"])
