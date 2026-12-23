"""Lossless export of STOLAR to a portable SQLite database and a search index."""

import sqlite3
from contextlib import closing

from .common import dumps, join
from .schema import COLUMNS, types

# Main records retain every field. The child tables let SQLite clients query
# relationships without requiring JSON path expressions.
RELATIONS = {
    "makers": ("makers", ("name", "role", "authority", "qualifier")),
    "places": ("place_relations", ("name", "role", "authority", "qualifier")),
    "material_ids": ("material_authorities", ("name", "authority")),
    "dating_events": ("date_events", ("label", "role", "year_from", "year_to", "qualifier")),
}
TERMS = {
    "materials": "materials",
    "material_groups": "material_groups",
    "styles": "styles",
    "techniques": "techniques",
    "keywords": "keywords",
    "collections": "collections",
    "work_rights_holders": "object_rights_holders",
}
TEXT_TYPES = {"array": "TEXT", "integer": "INTEGER", "boolean": "INTEGER", "number": "REAL", "string": "TEXT"}
UNIQUE = {"model_sha256", "shape_sha256", "image_sha256", "pixel_sha256", "preview_sha256",
          "source_mesh_sha256", "model_path", "preview_path"}


def sql_value(value):
    return dumps(value) if isinstance(value, list) else value


def sql_columns():
    for key, column in COLUMNS.items():
        kind = types(column)[0]
        spec = [f'"{key}"', TEXT_TYPES[kind]]
        if key == "id":
            spec.append("PRIMARY KEY")
        if "null" not in types(column):
            spec.append("NOT NULL")
        if key in UNIQUE:
            spec.append("UNIQUE")
        if kind == "array":
            spec.append(f"CHECK(json_valid({key}) AND json_type({key})='array')")
        elif kind == "boolean":
            spec.append(f"CHECK({key} IN (0,1))")
        elif "minimum" in column:
            spec.append(f"CHECK({key} >= {column['minimum']})")
        if "maximum" in column:
            spec.append(f"CHECK({key} <= {column['maximum']})")
        yield " ".join(spec)


def create(db):
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA user_version=20000")
    db.execute("CREATE TABLE chairs (" + ",".join(sql_columns()) + """,
        UNIQUE(institution, accession COLLATE NOCASE),
        CHECK(year_from IS NOT NULL OR year_to IS NOT NULL),
        CHECK(year_from <= year_to),
        CHECK(seat_height_cm < height_cm),
        CHECK(seat_rail_height_cm < height_cm),
        CHECK(seat_width_cm <= width_cm),
        CHECK(seat_depth_cm <= depth_cm)
    ) STRICT""")
    for key in ["museum", "type_en", "institution", "accession", "year_from", "year_to", "height_cm",
                "width_cm", "depth_cm", "seat_height_cm", "photo_group_id", "maker_status", "model_method"]:
        db.execute(f"CREATE INDEX chairs_{key} ON chairs({key})")
    for table, (_, attributes) in RELATIONS.items():
        definition = ", ".join(f"{key} " + ("INTEGER" if key.startswith("year_") else "TEXT") for key in attributes)
        db.execute(f"""CREATE TABLE {table} (
            chair_id TEXT NOT NULL REFERENCES chairs(id), position INTEGER NOT NULL,
            {definition}, PRIMARY KEY(chair_id, position)
        ) STRICT, WITHOUT ROWID""")
        label = attributes[0]
        db.execute(f"CREATE INDEX {table}_{label} ON {table}({label} COLLATE NOCASE)")
        if "authority" in attributes:
            db.execute(f"CREATE INDEX {table}_authority ON {table}(authority) WHERE authority IS NOT NULL")
    for table in TERMS:
        db.execute(f"""CREATE TABLE {table} (
            chair_id TEXT NOT NULL REFERENCES chairs(id), position INTEGER NOT NULL,
            term TEXT NOT NULL, PRIMARY KEY(chair_id, position), UNIQUE(chair_id, term)
        ) STRICT, WITHOUT ROWID""")
        db.execute(f"CREATE INDEX {table}_term ON {table}(term COLLATE NOCASE)")
    db.execute("""CREATE VIRTUAL TABLE search USING fts5(
        id UNINDEXED, title, names, places, materials, identifiers, description,
        tokenize='unicode61 remove_diacritics 2'
    )""")
    db.execute("""CREATE VIEW catalogue AS
        SELECT id, title, type, type_en, institution, accession, dating, year_from, year_to,
               height_cm, width_cm, depth_cm, seat_height_cm, medium,
               museum_url, model_path, preview_path FROM chairs""")
    db.execute("""CREATE VIEW source_summary AS
        SELECT museum, institution, COUNT(*) AS objects, COUNT(seat_height_cm) AS seat_heights,
               SUM(maker_status='named') AS named_makers, MIN(year_from) AS first_year,
               MAX(year_to) AS last_year, SUM(model_bytes) AS model_bytes
        FROM chairs GROUP BY museum, institution""")


def search_values(row):
    return (
        row["id"], join([row["title"], row["object_type"], row["type"], row["type_en"],
                         *row["alternative_titles"]], " "),
        join([m["name"] for m in row["makers"]] + [row["attribution"]], " "),
        join(row["places"] + [row["culture"]] + row["geographic_terms"], " "),
        join([row["medium"], *row["materials"], *row["material_groups"]], " "),
        join([row["id"], row["accession"], row["source_id"]], " "),
        join([row["institution"], row["museum"], row["dating"], row["legacy_style"],
              *row["collections"], *row["keywords"], *row["styles"], *row["techniques"]], " "),
    )


def insert(db, rows):
    refs = ",".join("?" for _ in COLUMNS)
    db.executemany(f"INSERT INTO chairs VALUES ({refs})",
                   (tuple(sql_value(row[k]) for k in COLUMNS) for row in rows))
    for table, (key, columns) in RELATIONS.items():
        refs = ",".join("?" for _ in range(2 + len(columns)))
        db.executemany(f"INSERT INTO {table} VALUES ({refs})",
                       ((r["id"], pos, *(rel[k] for k in columns))
                        for r in rows for pos, rel in enumerate(r[key])))
    for table, key in TERMS.items():
        db.executemany(f"INSERT INTO {table} VALUES (?, ?, ?)",
                       ((r["id"], pos, term) for r in rows for pos, term in enumerate(r[key])))
    db.executemany("INSERT INTO search VALUES (?,?,?,?,?,?,?)", map(search_values, rows))
    db.execute("INSERT INTO search(search) VALUES ('optimize')")
    db.execute("INSERT INTO search(search) VALUES ('integrity-check')")


def verify(db, rows):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity error")
    if db.execute("PRAGMA foreign_key_check").fetchall():
        raise ValueError("SQLite orphan data")
    for table, field in {**TERMS, **{t: v[0] for t, v in RELATIONS.items()}}.items():
        count, = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
        if count != sum(len(r[field]) for r in rows):
            raise ValueError("Lost references in " + table)
    if {r[0] for r in db.execute("SELECT id FROM search")} != {r["id"] for r in rows}:
        raise ValueError("Missing search entries")
    cursor = db.execute("SELECT * FROM chairs ORDER BY id")
    if list(COLUMNS) != [c[0] for c in cursor.description]:
        raise ValueError("Database field order mismatch")
    for actual, row in zip(cursor, sorted(rows, key=lambda r: r["id"]), strict=True):
        if tuple(sql_value(row[k]) for k in COLUMNS) != actual:
            raise ValueError("SQLite conversion changed " + row["id"])


def write(path, rows):
    if path.exists():
        raise FileExistsError(path)
    with closing(sqlite3.connect(path)) as db:
        create(db)
        with db:
            insert(db, rows)
        verify(db, rows)
