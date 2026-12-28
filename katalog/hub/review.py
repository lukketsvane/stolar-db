"""Produce small audit tables next to the transport, outside the sealed release."""

import argparse
import csv
import io
from collections import defaultdict
from pathlib import Path

from ..common import DATA, by_id, digest, dumps, hashfile, read_rows
from ..inputs import read_json
from ..release import csv_encode
from . import catalogue, tables
from .publish import detail

DIRECTORY = DATA.parent / "hub"
# 2.1.0 transport 5647642a07c89b1487f803f7d44efdd661589338. The two hashes cover
# objects.jsonl and the SHA256SUMS lines for models and previews in path order.
OBJECTS_21 = "9a6b75050bcf1772cbbb45ddbdf57a400df91f706f33603f269d5dee29c8d6d7"
ASSETS_21 = "8832aa83fe2c25360e5affc2ba15bd4efe8b2cf43cb5b90bb4f211ce3634b137"
# 2.2.0 transport df20c4075268d1d33dda994ab217be537b78c833.
OBJECTS_22 = "659259d7ac2643088cb7ab20c70c798e3309af9f3c3f1184bbdd5affec939624"
ASSETS_22 = "cbb6fb9a05bb32ada67e00596b261d96e7792ea43d7d7baf3629958ff4df3138"
EXTRA_MODELS_21 = {"CMA-131812", "CMA-371038", "MET-194544", "MET-197161", "MET-205082", "MET-219",
                   "MET-234", "MIA-19545", "MIA-24411"}
NEW_SOURCES = {catalogue.JOCONDE, catalogue.MPLUS, catalogue.SCIENCE}
NEW_HEIGHTS = {"MET-484197": 36.8, "MOMA-1981": 96.2}


def require_prior(prior, hashes, version, object_digest, asset_digest):
    if digest("".join(dumps(r) + "\n" for r in prior.values()).encode()) != object_digest:
        raise ValueError(f"Unaccounted change to the {version} object register")
    paths = [r[k] for r in prior.values() if r["has_3d"] for k in ("model_path", "preview_path")]
    assets = "".join(hashes.get(p, "") + "  " + p + "\n" for p in sorted(paths))
    if digest(assets.encode()) != asset_digest:
        raise ValueError(f"Changed or missing {version} model or preview")
    return prior


def edition_22(current, hashes):
    """Only the additional Swedish records and newly interpreted suite titles may differ."""
    prior = {}
    for key, row in current.items():
        if row["origin"] == catalogue.SWEDISH:
            continue
        scope = catalogue.suite_scope(row["title"])
        if scope:
            if row["title_scope"] != scope:
                raise ValueError("Unexpected title classification on " + key)
            row = dict(row, title_scope="unmarked")
        prior[key] = row
    return require_prior(prior, hashes, "2.2.0", OBJECTS_22, ASSETS_22)


def prior_edition(current, hashes):
    """Reverse the documented changes between 2.1.0 and 2.2.0."""
    prior = {}
    for key, row in current.items():
        if row["origin"] in NEW_SOURCES:
            continue
        if key in NEW_HEIGHTS:
            if row["seat_height_cm"] != NEW_HEIGHTS[key] or not row["seat_height_label"]:
                raise ValueError("Missing seat-height evidence on " + key)
            row = dict(row, seat_height_cm=None, seat_height_label=None)
        if row["has_3d"] and row["origin"] == catalogue.EXTENDED and key not in EXTRA_MODELS_21:
            row = dict(row, has_3d=False, model_method=None, model_path=None, preview_path=None)
        prior[key] = row
    return require_prior(prior, hashes, "2.1.0", OBJECTS_21, ASSETS_21)


def changes(previous, current, hashes, prior, last):
    """Classify every ID in all four editions. Require evidence for retained assets."""
    if set(previous) - set(current) != catalogue.PART_ONLY:
        raise ValueError("The set of exclusions changed")
    for key in sorted(previous.keys() | current.keys()):
        old = previous.get(key)
        new = current.get(key)
        if new is None:
            status = "excluded_part_dimensions"
        elif old is None:
            if new["origin"] == catalogue.ORIGINAL:
                raise ValueError("Unknown original record " + key)
            status = "added_with_model" if new["has_3d"] else "added_catalogue_only"
        else:
            if any(old[k + "_sha256"] != hashes.get(new[k + "_path"]) for k in ("model", "preview")):
                raise ValueError("Changed model or preview for " + key)
            before = catalogue.flatten(old, catalogue.ORIGINAL)
            diff = {field for field in catalogue.COLUMNS if before[field] != new[field]}
            if not diff:
                status = "retained"
            elif (diff == {"seat_height_cm", "seat_height_label"}
                  and old["seat_height_cm"] is None and new["seat_height_cm"] is not None):
                status = "seat_height_added"
            else:
                raise ValueError(f"Unreviewed change on {key} in {sorted(diff)}")
        obj = new or old
        middle = prior.get(key)
        base = last.get(key)
        recent = latest = "retained"
        if new is None:
            recent = latest = "previously_excluded"
        elif not base:
            recent = "not_yet_present"
            latest = "added_catalogue_only"
        elif not middle:
            recent = "added_catalogue_only"
        elif base["has_3d"] and not middle["has_3d"]:
            recent = "model_added"
        elif base["seat_height_cm"] != middle["seat_height_cm"]:
            recent = "seat_height_added"
        if base and new and base["title_scope"] != new["title_scope"]:
            latest = "title_scope_updated"
        yield dict(id=key, change=status, museum=obj["museum"], accession=obj["accession"],
                   in_2_0=bool(old), in_2_1=bool(middle), has_3d_2_1=middle and middle["has_3d"],
                   origin_2_1=middle and middle["origin"], seat_height_2_0_cm=old and old["seat_height_cm"],
                   seat_height_2_1_cm=middle and middle["seat_height_cm"], museum_url=obj["museum_url"],
                   change_since_2_1=recent, in_2_2=bool(base), has_3d_2_2=base and base["has_3d"],
                   origin_2_2=base and base["origin"], seat_height_2_2_cm=base and base["seat_height_cm"],
                   change_since_2_2=latest, in_2_3=bool(new), has_3d_2_3=new and new["has_3d"],
                   origin_2_3=new and new["origin"], seat_height_2_3_cm=new and new["seat_height_cm"],
                   title_scope_2_2=base and base["title_scope"], title_scope_2_3=new and new["title_scope"])


def flagged(current, axes):
    """Keep each disputed axis beside its own source text, including label order."""
    seen = set()
    for row in axes:
        if row["status"] == "consistent":
            continue
        obj = current[row["id"]]
        if row["status"] != obj["dimension_status"] or row != list(catalogue.axis_rows(obj))[row["position"]]:
            raise ValueError("Mismatched axis evidence for " + obj["id"])
        seen.add(obj["id"])
        yield {**row, **{k: obj[k] for k in ("title", "measurement_source", "measurement_text", "has_3d", "record_url")}}
    if seen != {k for k, obj in current.items() if obj["dimension_status"] not in tables.PLAIN}:
        raise ValueError("Missing dimension review evidence")


def coverage(previous, current, axes, prior, last):
    """Use holding institutions as units, including institutions sharing a data service."""
    checks = {r["id"] for r in axes}
    original = defaultdict(set)
    groups = defaultdict(list)
    for key, obj in previous.items():
        original[obj["institution"]].add(key)
    for obj in current.values():
        groups[obj["institution"]].append(obj)
    for institution in sorted(original.keys() | groups.keys()):
        records = groups[institution]
        old = original[institution]
        keys = {obj["id"] for obj in records}
        yield dict(institution=institution, records_2_0=len(old), records_2_1=len(keys & prior.keys()),
                   records_2_2=len(keys & last.keys()), records_2_3=len(keys),
                   added=len(keys - old), excluded=len(old - keys),
                   models=sum(r["has_3d"] for r in records),
                   catalogue_only=sum(not r["has_3d"] for r in records),
                   with_credit=sum(bool(r["makers"]) for r in records),
                   with_seat_height=sum(r["seat_height_cm"] is not None for r in records),
                   with_axis_checks=len(checks & keys),
                   dimension_review=sum(r["dimension_status"] not in tables.PLAIN for r in records))


def encode(rows):
    data = io.StringIO(newline="")
    writer = csv.writer(data, lineterminator="\n")
    columns = None
    for row in rows:
        if columns is None:
            columns = tuple(row)
            writer.writerow(columns)
        if tuple(row) != columns or any(isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                                        for v in row.values()):
            raise ValueError("Unsafe or inconsistent export")
        writer.writerow([csv_encode(v) for v in row.values()])
    if columns is None:
        raise ValueError("Empty review table")
    return data.getvalue().encode("utf-8-sig")


def reports(folder=DIRECTORY, base=DATA):
    source = base / "catalogue.jsonl"
    index = read_json(base / "stolar-archives.json")
    manifest = folder / "SHA256SUMS"
    release = read_json(folder / "transport.json")
    if (hashfile(source) != index["catalogue_sha256"] or index["manifest_sha256"] != catalogue.BASE_MANIFEST
            or hashfile(manifest) != release["manifest_sha256"] or release["version"] != catalogue.VERSION):
        raise ValueError("Check the reference editions")
    hashes = {path: value for value, path in
              (line.split("  ", 1) for line in manifest.read_text(encoding="ascii").splitlines())}
    for name in ("objects.jsonl", "axis_checks.csv", "release.json"):
        if hashfile(folder / name) != hashes[name]:
            raise ValueError("Incorrect checksum for " + name)
    previous = by_id(read_rows(source))
    current = by_id(read_rows(folder / "objects.jsonl"))
    axes = list(detail(folder, "axis_checks"))
    stats = read_json(folder / "release.json")
    if (len(previous) != index["entries"] or len(current) != stats["objects"] or len(axes) != stats["axis_checks"]):
        raise ValueError("Unexpected table sizes")
    last = edition_22(current, hashes)
    prior = prior_edition(last, hashes)
    return {"changes.csv": encode(changes(previous, current, hashes, prior, last)),
            "dimension-review.csv": encode(flagged(current, axes)),
            "coverage.csv": encode(coverage(previous, current, axes, prior, last))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Directory for the three review tables")
    parser.add_argument("--check", action="store_true", help="Compare existing CSVs without writing")
    args = parser.parse_args()
    data = reports()
    if not args.check:
        args.output.mkdir(parents=True, exist_ok=True)
    for name, content in data.items():
        path = args.output / name
        if not path.exists() and not args.check:
            path.write_bytes(content)
        if not path.is_file() or path.read_bytes() != content:
            raise ValueError("Review file missing or different: " + name)
        print("Checked", path)


if __name__ == "__main__":
    main()
