"""Anchor selected Finna credits to Finnish National Library authority records.

The published STOLAR:KANTO prefix distinguishes an editorial link from an
identifier provided by Finna. Attach a record only to the individual object
and credit listed in the review. There is no automatic match by name.
"""

from functools import lru_cache
import re

from .common import FACTS, join, safe_id
from .inputs import read_json
from .makers import period, profile

PREFIX = "STOLAR:KANTO:"
URN = "http://urn.fi/URN:NBN:fi:au:finaf:"
PAGE = "https://finto.fi/finaf/fi/page/"


def build(entries):
    links = {}
    for tag, item in entries.items():
        if not re.fullmatch(r"[0-9]{9}", tag) or item["kind"] not in ("person", "organisation"):
            raise ValueError("Invalid KANTO record")
        years = [item[k] for k in ("first", "last")]
        if any(y is not None and not re.fullmatch(r"[0-9]{4}", y) for y in years):
            raise ValueError("Only year precision is supported")
        if all(years) and years[1] < years[0]:
            raise ValueError("Reversed authority dates")
        terms = item["occupations"]
        if any(not re.fullmatch(r"m[1-9][0-9]*", key) or not name for key, name in terms.items()):
            raise ValueError("Invalid MTS occupation")
        names = [item["label"].split(", " + years[0])[0]] if years[0] else []
        for credit in item["credits"]:
            original = credit["authority"]
            if original is not None and original != URN + tag:
                isni = item.get("isni", "")
                if not re.fullmatch(r"[0-9]{15}[0-9X]", isni) or original != "https://isni.org/isni/" + isni:
                    raise ValueError("Unrecognised Finna authority")
            key = original or PREFIX + tag
            data = profile("FI", key, item["name"], PAGE + tag, kind=item["kind"],
                           dates=period(*years), aliases=names + item["aliases"], occupation=join(terms.values()))
            del data["museum"]
            if not credit["objects"] or not credit["role"] or not credit["name"]:
                raise ValueError("Missing Finna credit")
            for obj in credit["objects"]:
                if not safe_id(obj).startswith("FI-"):
                    raise ValueError("Expected a Finna identifier")
                pair = credit["name"], credit["role"]
                reviewed = links.setdefault(obj, {})
                if pair in reviewed:
                    raise ValueError("Duplicate KANTO link on " + obj)
                reviewed[pair] = original, data
    return links


@lru_cache(maxsize=1)
def index(directory=FACTS):
    return build(read_json(directory / "kanto.json"))


def for_chair(row, lookup=None):
    """Return release credits and profiles while leaving input observations unchanged."""
    if row["museum"] != "FI":
        raise ValueError("KANTO links are limited to reviewed Finna records")
    links = (index() if lookup is None else lookup).get(row["id"], {})
    pending = links.copy()
    makers, profiles = [], {}
    for source in row["makers"]:
        credit = source.copy()
        pair = credit["name"], credit["role"]
        if pair in links:
            if pair not in pending:
                raise ValueError("Ambiguous Finna credit on " + row["id"])
            original, data = pending.pop(pair)
            if original != credit["authority"] or credit["qualifier"]:
                raise ValueError("Changed Finna attribution on " + row["id"])
            credit["authority"] = data["authority"]
            profiles[data["authority"]] = data
        elif (credit["authority"] or "").startswith(PREFIX):
            raise ValueError("Unreviewed KANTO identifier")
        makers.append(credit)
    if pending:
        raise ValueError("Missing Finna contributor on " + row["id"])
    return makers, list(profiles.values())


def validate(row):
    original = [dict(c, authority=None) if (c["authority"] or "").startswith(PREFIX) else c
                for c in row["makers"]]
    expected = for_chair(dict(row, makers=original))
    if (row["makers"], row["maker_profiles"]) != expected:
        raise ValueError("Incorrect KANTO links on " + row["id"])
