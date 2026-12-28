"""One contract for the object register and its three long tables.

Model-specific tables keep their 2.0 field contract. The register also
contains documented objects with no distributable reference image or mesh.
"""
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing

from ..common import by_id, dumps, read_rows, write_rows
from ..inputs import read_json, write_json
from ..release import csv_encode
from . import catalogue

TABLES = {
    "objects": catalogue.COLUMNS,
    "creators": ("id", "position", "name", "role", "qualifier", "authority", "museum", "museum_url"),
    "measurements": ("id", "position", "kind", "value_cm", "source_field", "label", "museum",
                     "accession", "museum_url"),
    "axis_checks": ("id", "position", "axis", "inches_text", "converted_cm", "printed_cm",
                    "catalogue_cm", "status", "museum", "accession", "museum_url"),
}
PARQUET = {name: name + "/train-00000-of-00001.parquet" for name in TABLES}
OPTIONAL = {"seat_height_cm", "seat_height_label", "year_from", "year_to", "credit_line", "role",
            "qualifier", "authority", *catalogue.MODEL}
INTEGER = {"position", "year_from", "year_to"}
DECIMAL = {"value_cm", "seat_height_cm", "converted_cm", "printed_cm", "catalogue_cm", *catalogue.AXES}
LISTS = {"makers", "material_groups"}
SQL_NAMES = {"objects": "objects", "creators": "object_credits", "measurements": "object_measurements",
             "axis_checks": "object_axis_checks"}
SCHEMA = "register.schema.json"
GUIDE = "REGISTRY.md"
EXTRA = {"release.json", "objects.jsonl", SCHEMA, GUIDE, *PARQUET.values(), *(name + ".csv" for name in TABLES)}
PLAIN = ("reported", "units_agree", "axes_and_units_agree")


def fields(table):
    """Use consistent types even where an entire nullable field is empty."""
    import pyarrow as pa
    types = {**dict.fromkeys(INTEGER, pa.int32()), **dict.fromkeys(DECIMAL, pa.float64()),
             **dict.fromkeys(LISTS, pa.list_(pa.field("element", pa.string(), nullable=False))), "has_3d": pa.bool_()}
    return pa.schema([pa.field(k, types.get(k, pa.string()), nullable=k in OPTIONAL) for k in TABLES[table]],
                     metadata={"dataset": "STOLAR", "version": catalogue.VERSION, "table": table})


def statistics(objects, creators, measurements, axes):
    def counts(values):
        return dict(sorted(Counter(values).items()))

    return dict(version=catalogue.VERSION, model_schema="2.0.0",
                objects=len(objects), models=sum(r["has_3d"] for r in objects),
                catalogue_only=sum(not r["has_3d"] for r in objects),
                seat_heights=sum(r["seat_height_cm"] is not None for r in objects),
                credits=len(creators), credited_objects=len({r["id"] for r in creators}),
                part_measurements=len(measurements), measured_objects=len({r["id"] for r in measurements}),
                axis_checks=len(axes), checked_objects=len({r["id"] for r in axes}),
                flagged_axes=sum(r["status"] != "consistent" for r in axes),
                part_kinds=counts(r["kind"] for r in measurements),
                origins=counts(r["origin"] for r in objects), institutions=counts(r["institution"] for r in objects),
                sources=counts(r["museum"] for r in objects), types=counts(r["type_en"] for r in objects),
                title_scopes=counts(r["title_scope"] for r in objects),
                measurement_scopes=counts(r["measurement_scope"] for r in objects),
                material_groups=counts(tag for r in objects for tag in r["material_groups"]),
                dimension_status=counts(r["dimension_status"] for r in objects),
                flagged_dimensions=sum(r["dimension_status"] not in PLAIN for r in objects),
                seat_heights_by_source=counts(r["museum"] for r in objects if r["seat_height_cm"] is not None),
                models_by_source=counts(r["museum"] for r in objects if r["has_3d"]))


def validate(objects, creators, measurements, axes):
    catalogue.validate(objects)
    source = by_id(objects)
    if list(source) != sorted(source):
        raise ValueError("Objects must be ordered by id")
    credits, seats = defaultdict(list), {}
    for table, data in zip(TABLES, (objects, creators, measurements, axes), strict=True):
        seen, positions = set(), Counter()
        previous = ""
        for row in data:
            key = row["id"]
            if tuple(row) != TABLES[table] or key < previous or key not in source:
                raise ValueError(f"Wrong fields, order or unknown id in {table}: {key}")
            previous = key
            if any(v is None and k not in OPTIONAL for k, v in row.items()):
                raise ValueError(f"Missing required field in {table}: {key}")
            if any(isinstance(v, str) and (not v.strip() or v[0] in '=+@-' or '\x00' in v) for v in row.values()):
                raise ValueError(f"Empty or unsafe CSV field in {table}: {key}")
            if table == "objects":
                continue
            if (row["position"] != positions[key] or any(row[k] != source[key][k]
                    for k in ("museum", "museum_url", "accession") if k in row)):
                raise ValueError(f"Invalid source or position in {table}: {key}")
            positions[key] += 1
            handle = tuple(v for k, v in row.items() if k not in {"position", "source_field"})
            if handle in seen:
                raise ValueError(f"Duplicate entry in {table}: {key}")
            seen.add(handle)
            if table == "creators":
                credits[key].append(row["name"])
            elif table == "axis_checks":
                continue
            elif not 0 < row["value_cm"] <= 210:
                raise ValueError("Invalid part measurement on " + key)
            elif row["kind"] == "seat_height":
                if key in seats:
                    raise ValueError("Multiple seat heights on " + key)
                seats[key] = (row["value_cm"], row["label"])
    expected_axes = []
    for key, obj in source.items():
        if obj["makers"] != list(dict.fromkeys(credits[key])):
            raise ValueError("Maker summary differs from credited roles on " + key)
        if seats.get(key, (None, None)) != (obj["seat_height_cm"], obj["seat_height_label"]):
            raise ValueError("Seat height differs from its measurement evidence on " + key)
        evidence = list(catalogue.axis_rows(obj))
        expected_axes.extend(evidence)
        flags = {a["status"] for a in evidence} - {"consistent"}
        if (flags != set(obj["dimension_status"].split("|")) - set(PLAIN)
                or bool(evidence) != (obj["dimension_status"] != "reported")
                or obj["dimension_status"] == "axes_and_units_agree" and len(evidence) != 3):
            raise ValueError("Unit-check status differs from measurements on " + key)
    if axes != expected_axes:
        raise ValueError("Axis checks differ from printed measurements")


def sql_value(value):
    return dumps(value) if isinstance(value, list) else value


def sql_rows(data):
    for row in data:
        yield tuple(map(sql_value, row.values()))


def search_values(objects):
    for r in objects:
        yield (r["id"], r["title"], r["type_en"], r["institution"], r["accession"],
               " · ".join(r["makers"]), r["medium"], " · ".join(r["material_groups"]), r["dating"])


def extend(db, tables):
    """Insert the linked tables into the database holding the 3D catalogue."""
    db.execute("PRAGMA foreign_keys=ON")
    major, minor, patch = map(int, catalogue.VERSION.split("."))
    db.execute(f"PRAGMA user_version={major * 10000 + minor * 100 + patch}")
    for table, rows in zip(TABLES, tables, strict=True):
        name = SQL_NAMES[table]
        fields_sql = []
        for column in TABLES[table]:
            kind = "REAL" if column in DECIMAL else "INTEGER" if column in INTEGER | {"has_3d"} else "TEXT"
            fields_sql.append(column + " " + kind + ("" if column in OPTIONAL else " NOT NULL"))
        if table == "objects":
            fields_sql.extend(["PRIMARY KEY(id)", "UNIQUE(museum, source_id)",
                               "UNIQUE(institution, accession COLLATE NOCASE)", "UNIQUE(museum_url)",
                               "CHECK(json_type(makers)='array')", "CHECK(json_type(material_groups)='array')",
                               "CHECK(title_scope IN ('member','group','unmarked'))",
                               "CHECK(year_from IS NOT NULL OR year_to IS NOT NULL)",
                               "CHECK(year_from <= year_to)", "CHECK(has_3d IN (0,1))",
                               "CHECK(measurement_scope IN ('each', 'first_member', 'unmarked'))",
                               ("CHECK(has_3d=(model_path IS NOT NULL) AND has_3d=(preview_path IS NOT NULL) "
                                "AND has_3d=(model_method IS NOT NULL))"),
                               "CHECK((seat_height_cm IS NULL)=(seat_height_label IS NULL))",
                               "CHECK(seat_height_cm >= 15 AND seat_height_cm < height_cm)",
                               "CHECK(seat_height_cm <= 90 OR origin = 'moma')",
                               *(f"CHECK({k} BETWEEN 20 AND 210)" for k in catalogue.AXES)])
        else:
            fields_sql.extend(["PRIMARY KEY(id, position)", "CHECK(position >= 0)",
                               "FOREIGN KEY(id) REFERENCES objects(id)"])
            if table == "measurements":
                fields_sql.append("CHECK(value_cm > 0 AND value_cm <= 210)")
            elif table == "axis_checks":
                fields_sql.extend(["UNIQUE(id, axis)", "CHECK(axis IN ('height','width','depth'))",
                                   "CHECK(converted_cm > 0 AND printed_cm > 0 AND catalogue_cm > 0)"])
        db.execute(f"CREATE TABLE {name} (" + ", ".join(fields_sql) + ") STRICT")
        placeholders = ",".join("?" for _ in TABLES[table])
        db.executemany(f"INSERT INTO {name} VALUES ({placeholders})", sql_rows(rows))
    db.execute("CREATE INDEX objects_by_type ON objects(type_en, seat_height_cm)")
    db.execute("CREATE INDEX objects_by_date ON objects(year_from, year_to)")
    db.execute("CREATE INDEX object_credits_by_name ON object_credits(name COLLATE NOCASE)")
    db.execute("CREATE INDEX parts_by_kind ON object_measurements(kind, value_cm)")
    db.execute("CREATE INDEX axis_checks_by_status ON object_axis_checks(status, axis)")
    db.execute("CREATE VIRTUAL TABLE object_search USING fts5(id UNINDEXED, title, type_en, institution, "
               "accession, makers, medium, material_groups, dating, tokenize='unicode61 remove_diacritics 2')")
    db.executemany("INSERT INTO object_search VALUES (?,?,?,?,?,?,?,?,?)", search_values(tables[0]))
    db.execute("INSERT INTO object_search(object_search) VALUES ('optimize')")
    db.execute("INSERT INTO object_search(object_search) VALUES ('integrity-check')")
    db.execute("CREATE VIEW dimension_review AS SELECT * FROM objects WHERE "
               "dimension_status NOT IN ('reported', 'units_agree', 'axes_and_units_agree')")


def write(folder, tables):
    import pyarrow as pa
    import pyarrow.parquet as pq

    from . import dictionary

    validate(*tables)
    dictionary.write(folder, tables)
    write_json(folder / "release.json", statistics(*tables))
    write_rows(folder / "objects.jsonl", tables[0])
    for table, data in zip(TABLES, tables, strict=True):
        with (folder / (table + ".csv")).open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(TABLES[table])
            writer.writerows([csv_encode(v) for v in r.values()] for r in data)
        file = folder / PARQUET[table]
        file.parent.mkdir(exist_ok=True)
        batch = pa.Table.from_pylist(data, schema=fields(table))
        batch.validate(full=True)
        pq.write_table(batch, file, compression="zstd", compression_level=6, row_group_size=512)
    with closing(sqlite3.connect(folder / "stolar.sqlite")) as db, db:
        extend(db, tables)


def check_db(db, tables):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute("PRAGMA foreign_key_check").fetchall():
        raise ValueError("Corrupt SQLite or orphan rows")
    for table, rows in zip(TABLES, tables, strict=True):
        name = SQL_NAMES[table]
        order = "id" if table == "objects" else "id, position"
        cursor = db.execute(f"SELECT * FROM {name} ORDER BY {order}")
        if tuple(col[0] for col in cursor.description) != TABLES[table] or list(cursor) != list(sql_rows(rows)):
            raise ValueError("Changed SQLite values in " + name)
    if list(db.execute("SELECT * FROM object_search ORDER BY id")) != list(search_values(tables[0])):
        raise ValueError("Incorrect object search index")
    if (set(db.execute("SELECT id FROM dimension_review")) !=
            {(r["id"],) for r in tables[0] if r["dimension_status"] not in PLAIN}):
        raise ValueError("Missing dimension flags")
    if (set(db.execute("SELECT id,model_path,preview_path FROM chairs")) !=
            set(db.execute("SELECT id,model_path,preview_path FROM objects WHERE has_3d"))):
        raise ValueError("Wrong links between models and objects")


def check(folder, tables):
    import pyarrow.parquet as pq

    from . import dictionary

    validate(*tables)
    dictionary.check(folder, tables, validate_rows=True)
    if read_json(folder / "release.json") != statistics(*tables) or list(read_rows(folder / "objects.jsonl")) != tables[0]:
        raise ValueError("Wrong release counts or object JSONL")
    for table, data in zip(TABLES, tables, strict=True):
        batch = pq.read_table(folder / PARQUET[table], use_threads=False)
        batch.validate(full=True)
        if not batch.schema.equals(fields(table), check_metadata=True) or batch.to_pylist() != data:
            raise ValueError("Changed Parquet values in " + table)
        with (folder / (table + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream)
            if tuple(next(reader)) != TABLES[table]:
                raise ValueError("Wrong CSV header in " + table)
            for row, raw in zip(data, reader, strict=True):
                decoded = {k: None if not v else json.loads(v) if k in INTEGER | DECIMAL | LISTS | {"has_3d"} else v
                           for k, v in zip(TABLES[table], raw, strict=True)}
                if decoded != row:
                    raise ValueError("Changed CSV values in " + table + " for " + row["id"])
    with closing(sqlite3.connect((folder / "stolar.sqlite").resolve().as_uri() + "?mode=ro", uri=True)) as db:
        check_db(db, tables)
