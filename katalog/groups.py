"""Connect catalogue members with inspectable evidence, scoped to a release."""

import re
from collections import defaultdict

from .common import FACTS
from .inputs import read_json
from .schema import CATALOGUE_KINDS, SEATING

RELATIONS = {("VA", "Pair"): "pair", ("RM", "pendant"): "pair",
             ("VA", "Set"): "set", ("VA", "Ensemble"): "ensemble"}
TITLE_WORDS = {"pair": r"\bpair\b|\([12] of 2\)",
               "set": r"\b(?:set|one of four)\b|\([1-4] of 4\)",
               "ensemble": r"\bsuite\b"}
# These are literal number stems, with no assumption about function or design.
SUFFIX = {"MNF": r"/[0-9]{3}", "RM": r"-[A-Z]", "NM": r"[A-Z]", "FI": r":[0-9]+"}


def inventory_stem(row):
    """Identify a literal accession series within one holding institution."""
    code, accession = row["museum"], row["accession"]
    if (code == "FI" and row["source_id"].startswith("kerava_mui.mui-")
            and re.fullmatch(r"KM245_[0-9]{6}(?:_[0-9]{3})+", accession)):
        # Kerava can have two levels, e.g. KM245_201708_002_001.
        # Preserve the immediate parent so sibling branches remain distinct.
        return accession.rsplit("_", 1)[0]
    if code in SUFFIX:
        stem, n = re.subn(r"(?<=[0-9])" + SUFFIX[code] + "$", "", accession)
        if n:
            return stem
    return None


def components(graph):
    """An incoming link can establish membership even if it has no inverse."""
    seen = set()
    for start in sorted(graph):
        if start in seen:
            continue
        found, todo = {start}, [start]
        while todo:
            new = graph[todo.pop()] - found
            found.update(new)
            todo.extend(new)
        seen.update(found)
        yield found


def memberships(rows, reviewed=None):
    """Return all memberships by object. Never count absent objects or add phantom rows."""
    records = {r["id"]: r for r in rows}
    result = {key: [] for key in records}
    scope = {key: (r["museum"], r["institution"]) for key, r in records.items()}
    lookup = {(scope[key], r["source_id"]): key for key, r in records.items()}
    used = set()

    def add(kind, basis, keys, reference):
        if len(keys) < 2:
            return
        group = kind + "-" + min(keys)
        if group in used or len({scope[k] for k in keys}) > 1 or (kind == "pair" and len(keys) != 2):
            raise ValueError(f"Ambiguous catalogue group {group}")
        used.add(group)
        for key in keys:
            result[key].append(dict(group_id=group, kind=kind, basis=basis, members=len(keys),
                                    reference=reference if isinstance(reference, str) else reference[key]))

    links = defaultdict(lambda: defaultdict(set))
    parents, numbers = defaultdict(set), defaultdict(set)
    for key, row in records.items():
        code = row["museum"]
        for item in row["related_objects"]:
            term = item["relation"]
            target = item["source_id"]
            other = lookup.get((scope[key], target))
            if (code, term) in RELATIONS and other and other != key:
                graph = links[code, term]
                graph[key].add(other)
                graph[other].add(key)
            if code == "RM" and term == "Part of" and target != row["source_id"]:
                parents[scope[key], target].add(key)
        if stem := inventory_stem(row):
            numbers[scope[key], stem].add(key)
    for pair, graph in links.items():
        for keys in components(graph):
            add(RELATIONS[pair], "museum_link", keys, pair[1])
    if reviewed is None:
        reviewed = read_json(FACTS / "seating_groups.json")
    for group in reviewed:
        kind, members = group["kind"], group["members"]
        if kind not in SEATING or len(members) < 2 or (kind == "pair" and len(members) != 2):
            raise ValueError("Invalid reviewed seating group")
        evidence = {}
        for key in members.keys() & records.keys():
            row = records[key]
            if row["accession"] != members[key] or not re.search(TITLE_WORDS[kind], row["title"], re.I):
                raise ValueError(f"Title or accession changed for {key}")
            evidence[key] = row["title"]
        add(kind, "title", evidence, evidence)
    for (_, target), keys in parents.items():
        add("parent", "shared_parent", keys, target)
    for (_, stem), keys in numbers.items():
        add("inventory", "accession", keys, stem)
    for items in result.values():
        items.sort(key=lambda g: (CATALOGUE_KINDS.index(g["kind"]), g["group_id"]))
    return result


def counts(rows):
    return {kind: len({g["group_id"] for row in rows for g in row["catalogue_groups"] if g["kind"] == kind})
            for kind in CATALOGUE_KINDS}


def in_suite(row):
    return any(g["kind"] in SEATING for g in row["catalogue_groups"])
