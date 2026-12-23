"""Reviewed connections between museum credits.

The group identifies a person or firm, without transferring any claim about
their role, attribution, dates or external IDs from one museum to another.
Every match is restricted to listed objects and their full original credit
(with the reviewed KANTO authority for Finna). There is no name fallback.
"""

from collections import defaultdict
from functools import lru_cache
import re

from .common import FACTS, clean, safe_id
from .inputs import read_json
from .schema import GROUP_PATTERN, MATCH_BASES

CREDIT = ("name", "role", "authority", "qualifier")


def signature(credit):
    return tuple(credit[k] for k in CREDIT)


def build(groups):
    links, owners = defaultdict(dict), {}
    for key, group in groups.items():
        if (not re.fullmatch(GROUP_PATTERN, key) or group["basis"] not in MATCH_BASES
                or not clean(group["display_name"]) or set(group) != {"basis", "display_name", "credits"}):
            raise ValueError("Invalid maker group " + key)
        sources = set()
        for credit in group["credits"]:
            if set(credit) != {*CREDIT, "objects", "museum"} or not credit["objects"] or not clean(credit["name"]):
                raise ValueError("Incomplete credit in " + key)
            museum = credit["museum"]
            sources.add(museum)
            if credit["authority"]:
                identity = museum, credit["authority"]
                if owners.setdefault(identity, key) != key:
                    raise ValueError("Museum authority assigned to more than one group")
            sig = museum, signature(credit)
            for obj in credit["objects"]:
                obj = safe_id(obj)
                if sig in links[obj]:
                    raise ValueError("Duplicate credit in maker concordance on " + obj)
                links[obj][sig] = dict(group_id=key, display_name=group["display_name"], basis=group["basis"])
        if len(sources) < 2:
            raise ValueError("Maker concordance requires multiple sources for " + key)
    return dict(links)


@lru_cache(maxsize=1)
def index(directory=FACTS):
    return build(read_json(directory / "maker_matches.json"))


def for_chair(row, lookup=None):
    links = (index() if lookup is None else lookup).get(row["id"], {})
    if not links:
        return []
    pending = links.copy()
    matches = []
    for pos, credit in enumerate(row["makers"]):
        sig = row["museum"], signature(credit)
        if sig in links:
            if sig not in pending:
                raise ValueError("Ambiguous maker match on " + row["id"])
            matches.append(dict(credit_position=pos, **pending.pop(sig)))
    if pending:
        raise ValueError("Missing or changed maker credit on " + row["id"])
    return matches
