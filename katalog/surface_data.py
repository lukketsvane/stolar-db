"""Keep derived samples in their own table. Join evidence only after measurement."""

from collections import Counter, defaultdict
from contextlib import closing
import csv
import gzip
import json
import shutil
import sqlite3
from statistics import fmean

from . import database, part_measurements as parts
from .common import compressed, digest, hashfile
from .schema import TAG
from .surfaces import MIN_HITS, PATCH, SIZE, measure

SOURCES = ("id", "museum", "institution", "accession", "title", "type_en", "model_method",
           "height_cm", "width_cm", "depth_cm", "seat_height_cm", "seat_height_label")
SURFACE = ("central_hits", "surface_status", "p10_cm", "surface_cm", "p90_cm", "inner_cm", "outer_cm")
CREDITS = ("museum_url", "image_credit", "image_rights", "model_sha256")
REVIEW = ("review_flags", "reviewed_seat_height_cm", "reviewed_seat_height_label")
IDS = ("comparison_group", "grid_sha256")
COLUMNS = (*SOURCES, *SURFACE, "difference_cm", *REVIEW, "reviewed_difference_cm", *IDS, *CREDITS)
DB = "stolar-surfaces.sqlite"
BASELINE = 45.5


def comparison_groups(rows):
    """Take transitive links through the full catalogue, including unlabelled chairs."""
    parent = {r["id"]: r["id"] for r in rows}

    def root(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    seen = {}
    for row in rows:
        key = row["id"]
        groups = [("photo", row["photo_group_id"])]
        groups.extend(("catalogue", g["group_id"]) for g in row["catalogue_groups"])
        for group in groups:
            a, b = root(key), root(seen.setdefault(group, key))
            parent[max(a, b)] = min(a, b)
    return {key: root(key) for key in parent}


def comparison(row, grid, group):
    levels = measure(grid)
    source, model = row["seat_height_cm"], levels["surface_cm"]
    if (source is not None) != bool(row["seat_height_label"]):
        raise ValueError("Missing or inconsistent seat evidence for " + row["id"])
    delta = None if source is None or model is None else round(model - source, 4)
    return {**{k: row[k] for k in SOURCES}, **levels, "difference_cm": delta,
            **parts.review(row, levels), "comparison_group": group,
            "grid_sha256": digest(grid.tobytes()), **{k: row[k] for k in CREDITS}}


def describe(rows, field="surface_cm"):
    """Summarise only matched pairs. Keep source counts and missingness visible."""
    import numpy as np

    labels = [r for r in rows if r["seat_height_cm"] is not None]
    pairs = [r for r in labels if r[field] is not None]
    out = dict(objects=len(rows), labelled=len(labels), surfaces=sum(r[field] is not None for r in rows),
               paired=len(pairs), unpaired_labels=len(labels) - len(pairs))
    if not pairs:
        return out
    delta = [round(r[field] - r["seat_height_cm"], 4) for r in pairs]
    absolute = list(map(abs, delta))
    constant = [abs(BASELINE - r["seat_height_cm"]) for r in pairs]
    groups = defaultdict(list)
    for r, value in zip(pairs, absolute, strict=True):
        groups[r["comparison_group"]].append(value)
    return dict(out, mean_signed_cm=round(fmean(delta), 4), mean_absolute_cm=round(fmean(absolute), 4),
                median_absolute_cm=round(float(np.median(absolute)), 4),
                p90_absolute_cm=round(float(np.percentile(absolute, 90)), 4),
                within_2_cm=round(sum(x <= 2 for x in absolute) / len(pairs), 6),
                within_5_cm=round(sum(x <= 5 for x in absolute) / len(pairs), 6),
                constant_mean_absolute_cm=round(fmean(constant), 4),
                groups=len(groups), group_mean_absolute_cm=round(fmean(map(fmean, groups.values())), 4))


def summary(records, catalogue_hash):
    def breakdown(*fields, rows=records):
        grouped = defaultdict(list)
        for row in rows:
            grouped[" / ".join(row[k] for k in fields)].append(row)
        return {key: describe(grouped[key]) for key in sorted(grouped)}

    # Extra labels discovered after fixing the original protocol. Exclude
    # uncertain scales here only, even when the mesh has a full central patch.
    updated = [dict(r, seat_height_cm=r["reviewed_seat_height_cm"],
                    surface_cm=None if "part_dimensions" in r["review_flags"] else r["surface_cm"])
               for r in records]
    flags = Counter(f for r in records for f in r["review_flags"].split("|") if f)
    return dict(release=TAG, catalogue_sha256=catalogue_hash, grid_size=SIZE, patch_size=PATCH,
                constant_cm=BASELINE, overall=describe(records), reviewed=describe(updated),
                review_flags=dict(sorted(flags.items())), reviewed_by_source=breakdown("museum", rows=updated),
                reviewed_by_method=breakdown("model_method", rows=updated), by_source=breakdown("museum"),
                by_method=breakdown("model_method"), by_source_method=breakdown("museum", "model_method"),
                by_status=breakdown("surface_status"), by_institution=breakdown("institution"),
                by_type=breakdown("type_en"),
                by_patch={k: describe(records, k) for k in ("inner_cm", "surface_cm", "outer_cm")})


def tables(db):
    db.executescript(f"""
        PRAGMA foreign_keys = ON;
        CREATE TABLE model_surfaces (
            chair_id TEXT PRIMARY KEY NOT NULL REFERENCES chairs(id),
            central_hits INTEGER NOT NULL CHECK (central_hits BETWEEN 0 AND {PATCH * PATCH}),
            surface_status TEXT NOT NULL CHECK (surface_status IN ('sparse','uneven','ok')),
            p10_cm REAL, surface_cm REAL, p90_cm REAL, inner_cm REAL, outer_cm REAL,
            review_flags TEXT NOT NULL,
            reviewed_seat_height_cm REAL, reviewed_seat_height_label TEXT,
            comparison_group TEXT NOT NULL REFERENCES chairs(id),
            grid_sha256 TEXT NOT NULL CHECK (length(grid_sha256) = 64),
            heights_gzip BLOB NOT NULL,
            CHECK ((central_hits < {MIN_HITS}) = (surface_status = 'sparse')),
            CHECK ((surface_status = 'sparse') = (surface_cm IS NULL)),
            CHECK ((p10_cm IS NULL) = (surface_cm IS NULL) AND (p90_cm IS NULL) = (surface_cm IS NULL)),
            CHECK (p10_cm <= surface_cm AND surface_cm <= p90_cm)
        );
        CREATE TABLE part_measurements (
            chair_id TEXT NOT NULL REFERENCES chairs(id), position INTEGER NOT NULL,
            kind TEXT NOT NULL, value_cm REAL NOT NULL CHECK(value_cm > 0),
            source_field TEXT NOT NULL, label TEXT NOT NULL,
            PRIMARY KEY(chair_id, position)
        );
        CREATE INDEX part_measurement_kind ON part_measurements(kind, value_cm);
        CREATE INDEX surface_group ON model_surfaces(comparison_group);
        CREATE INDEX surface_height ON model_surfaces(surface_cm);
        CREATE VIEW seat_comparison AS
            SELECT {', '.join('c.' + key for key in SOURCES)}, {', '.join('s.' + key for key in SURFACE)},
                   round(s.surface_cm - c.seat_height_cm, 4) AS difference_cm,
                   s.review_flags, s.reviewed_seat_height_cm, s.reviewed_seat_height_label,
                   CASE WHEN instr(s.review_flags,'part_dimensions') = 0
                        THEN round(s.surface_cm - s.reviewed_seat_height_cm, 4) END AS reviewed_difference_cm,
                   s.comparison_group, s.grid_sha256, {', '.join('c.' + key for key in CREDITS)}
            FROM chairs c JOIN model_surfaces s ON s.chair_id=c.id;
    """)


def unpack_grid(blob, sha):
    import numpy as np

    raw = gzip.decompress(blob)
    if len(raw) != 2 * SIZE * SIZE or digest(raw) != sha:
        raise ValueError("Damaged height grid")
    return np.frombuffer(raw, dtype="<u2").reshape(SIZE, SIZE)


def check_tables(db, rows):
    """Recompute every row from the stored grids and the original evidence."""
    original = {r["id"]: r for r in rows}
    groups = comparison_groups(rows)
    cursor = db.execute("SELECT * FROM seat_comparison ORDER BY id")
    if tuple(k[0] for k in cursor.description) != COLUMNS:
        raise ValueError("Unexpected comparison fields")
    grids = db.execute("SELECT chair_id, heights_gzip, grid_sha256 FROM model_surfaces ORDER BY chair_id")
    records = []
    for key, result, (stored, blob, sha) in zip(sorted(original), cursor, grids, strict=True):
        grid = unpack_grid(blob, sha)
        item = comparison(original[key], grid, groups[key])
        if stored != key or tuple(item[k] for k in COLUMNS) != result:
            raise ValueError("Changed surface or evidence for " + key)
        expected = list(parts.readings(original[key]))
        saved = db.execute("SELECT kind,value_cm,source_field,label FROM part_measurements "
                           "WHERE chair_id=? ORDER BY position", (key,)).fetchall()
        if saved != expected:
            raise ValueError("Changed part measurement for " + key)
        records.append(item)
    return records


def export(release, output, rows, grids):
    """Write and read back a new database, the joined tables and descriptive results."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    groups = comparison_groups(rows)
    output.mkdir(parents=True, exist_ok=False)
    path = output / DB
    shutil.copyfile(release / "stolar.sqlite", path)
    with closing(sqlite3.connect(path)) as db:
        tables(db)
        columns = (*SURFACE, *REVIEW, *IDS)
        placeholders = ", ".join(["?"] * (len(columns) + 2))
        insert = f"INSERT INTO model_surfaces (chair_id, {', '.join(columns)}, heights_gzip) VALUES ({placeholders})"
        with db:
            for i, (row, grid) in enumerate(zip(rows, grids, strict=True), 1):
                item = comparison(row, grid, groups[row["id"]])
                values = (row["id"], *(item[k] for k in columns), compressed(grid.tobytes()))
                db.execute(insert, values)
                db.executemany("INSERT INTO part_measurements VALUES (?,?,?,?,?,?)",
                               ((row["id"], pos, *entry) for pos, entry in enumerate(parts.readings(row))))
                if i % 500 == 0:
                    print(f"Measured {i} / {len(rows)}", flush=True)
        database.verify(db, rows)
        records = check_tables(db, rows)
        parts_table = db.execute("""SELECT c.id,c.museum,c.accession,p.position,p.kind,p.value_cm,
                                           p.source_field,p.label,c.museum_url
                                    FROM part_measurements p JOIN chairs c ON c.id=p.chair_id
                                    ORDER BY c.id,p.position""")
        names = [d[0] for d in parts_table.description]
        readings = [dict(zip(names, entry, strict=True)) for entry in parts_table]
    write_csv(output / "part-measurements.csv", names, readings)
    write_csv(output / "surfaces.csv", COLUMNS, records)

    parquet = output / "surfaces.parquet"
    pq.write_table(pa.Table.from_pylist(records), parquet, compression="zstd")
    if pq.read_table(parquet).to_pylist() != records:
        raise ValueError("Changed Parquet data")
    report = summary(records, hashfile(release / "catalogue.jsonl"))
    extra = [r for r in readings if r["source_field"] == "measurement_text"]
    report["parts"] = dict(objects=len({r["id"] for r in readings}), readings=len(readings),
                           by_field=dict(sorted(Counter(r["source_field"] for r in readings).items())),
                           additional=len(extra), additional_objects=len({r["id"] for r in extra}),
                           additional_by_source=dict(sorted(Counter(r["museum"] for r in extra).items())))
    report["flagged"] = sum(bool(r["review_flags"]) for r in records)
    (output / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
                                        + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("overall", "reviewed", "parts")}, indent=2))


def write_csv(csv_path, fields, records):
    with csv_path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    with csv_path.open(newline="", encoding="utf-8-sig") as stream:
        for row, actual in zip(records, csv.DictReader(stream), strict=True):
            if actual != {k: "" if v is None else str(v) for k, v in row.items()}:
                raise ValueError("Changed CSV row " + row["id"])
