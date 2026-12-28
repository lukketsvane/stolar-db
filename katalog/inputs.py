"""Freeze attributed observations or reproduce the catalogue selection offline.

The input snapshot is separate from the publication. Records that failed the
object, image or measurement checks are traceable without counting as entries.
"""

import argparse
import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

from .catalogue import select
from .common import FACTS, ROOT, by_id, csv_rows, read_rows, write_rows


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
                    + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(path.read_bytes())


def select_snapshot(directory=FACTS):
    rows = read_rows(directory / "observations.jsonl.gz")
    decisions = read_json(directory / "source_review.json")
    included, withheld = select(rows, decisions)
    unknown = decisions.keys() - withheld.keys()
    if unknown:
        raise ValueError(f"Unknown review IDs: {sorted(unknown)[:10]}")
    return included, withheld


def legacy_sources(directory=FACTS):
    sources = by_id(read_rows(directory / "originals.jsonl.gz"))
    return {key: {k: v for k, v in obj.items() if k != "id"} for key, obj in sources.items()}


@lru_cache(maxsize=1)
def archive_ids():
    """The v1 inventory is independent of the current museums and photo choices."""
    table = csv_rows(ROOT / "STOLAR" / "STOLAR.csv")
    return frozenset(by_id(table, key="Objekt-ID"))


def archive_references(rows, original, reviewed):
    """Retain every original reference, including for replaced archive meshes."""
    from .provenance import validate_review

    for key, row in rows.items():
        if key not in archive_ids():
            if key in original or row.get("archived_image_url"):
                raise ValueError("Unexpected archive reference for " + key)
            continue
        if row["museum"] not in {"NM", "VA"}:
            raise ValueError("Wrong museum for archive item " + key)
        if key in original:
            yield dict(id=key, **original[key])
            continue
        # A few entries in the historical CSV never had a matching LFS model.
        review = reviewed.get(key)
        if review is None or row["archived_image_url"] is not None:
            raise ValueError(f"Missing archive model or first reconstruction for {key}")
        validate_review(row, review)


def freeze(cache, directory=FACTS):
    """Pack local harvest decisions and original LFS references for offline use."""
    observations = by_id(read_rows(cache / "all_facts.jsonl"))
    expected = by_id(read_rows(cache / "working.jsonl"))
    manual = {}
    # decisions only cover image review and source availability.
    # Re-evaluate all field requirements and deduplication in select().
    for key, reasons in read_json(cache / "current_exclusions.json").items():
        decisions = [v for v in reasons if not v.startswith(
            ("shared_", "missing_", "implausible_", "invalid_", "outside_scope")) or v == "missing_glb"]
        if decisions:
            if len(decisions) != 1:
                raise ValueError(f"Conflicting review decisions: {key}")
            manual[key] = decisions[0]
    result, _ = select(observations.values(), manual)
    if result != expected:
        diff = [k for k in sorted(set(result) | set(expected)) if result.get(k) != expected.get(k)]
        raise ValueError(f"Harvest and reproducible selection differ on {len(diff)} keys: {diff[:5]}")
    original = read_json(cache / "legacy-manifest.json")
    reviewed = read_json(directory / "reconstruction_review.json")
    sources = list(archive_references(expected, original, reviewed))
    write_rows(directory / "observations.jsonl.gz", observations.values())
    write_rows(directory / "originals.jsonl.gz", sources)
    write_json(directory / "source_review.json", manual)
    included, _ = select_snapshot(directory)
    if included != expected:
        raise ValueError("Round trip changed the selection")


def restore(cache, directory=FACTS):
    rows, withheld = select_snapshot(directory)
    cache.mkdir(parents=True, exist_ok=True)
    write_rows(cache / "working.jsonl", rows.values())
    excluded = read_json(directory / "model_review.json")
    write_rows(cache / "model_inputs.jsonl", (r for k, r in rows.items() if k not in excluded))
    write_json(cache / "legacy-manifest.json", legacy_sources(directory))
    write_json(cache / "current_exclusions.json", withheld)
    missing = archive_ids() - rows.keys() - withheld.keys()
    print(f"{len(rows)} candidates, {len(withheld)} withheld, {len(missing)} archive-only source records")
    print(dict(Counter(row["museum"] for row in rows.values())))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--freeze", action="store_true", help="Maintainers only. Replace the input snapshot.")
    args = p.parse_args()
    if args.freeze:
        freeze(args.cache)
    else:
        restore(args.cache)


if __name__ == "__main__":
    main()
