"""Lossless export of STOLAR to a portable SQLite database and a search index."""

import sqlite3
from contextlib import closing
from itertools import zip_longest

from .common import dumps, join
from .provenance import FRAME_FIELDS
from .schema import COLUMNS, COLOUR_FAMILIES, MAX_COLOURS, types

# Main records retain every field. The child tables let SQLite clients query
# relationships without requiring JSON path expressions.
RELATIONS = {
    "makers": ("makers", ("name", "role", "authority", "qualifier")),
    "maker_matches": ("maker_matches", ("group_id", "credit_position", "display_name", "basis")),
    "places": ("place_relations", ("name", "role", "authority", "qualifier")),
    "material_ids": ("material_authorities", ("name", "authority")),
    "dating_events": ("date_events", ("label", "role", "year_from", "year_to", "qualifier")),
    "history_events": ("history_events", ("kind", "title", "source", "source_id", "date_label", "date_kind",
                                          "year_from", "year_to", "start_date", "end_date")),
    "catalogue_differences": ("catalogue_differences", ("field", "previous_value", "current_value")),
    "catalogue_groups": ("catalogue_groups", ("group_id", "kind", "basis", "members", "reference")),
    "associations": ("related_objects", ("source_id", "accession", "relation", "url")),
    "shape_neighbors": ("shape_neighbors", ("target_id", "distance")),
    "photo_palette": ("photo_palette", ("hex", "family", "share_pct")),
    "frame_repairs": ("frame_repairs", ("kind", *FRAME_FIELDS)),
    "foot_adjustments": ("foot_adjustments", ("corner", "gap_mm", "fixed_above_mm")),
    "dimension_readings": ("dimension_readings", ("axis", "label", "text", "value_cm", "source", "scope")),
    "dimension_checks": ("dimension_checks", ("axis", "inches_text", "converted_cm", "printed_cm", "status")),
    "other_images": ("other_images", ("image_url", "image_credit", "image_rights", "source", "sha256",
                                      "pixel_sha256", "phash", "width_px", "height_px")),
    "associated_entities": ("associated_entities", ("name", "kind", "role", "authority")),
    "bibliography": ("bibliography", ("citation", "locator", "url", "authority")),
    "marks": ("marks", ("source_field", "source_position", "text", "kind", "location", "method", "language", "note")),
    "identifiers": ("other_numbers", ("number", "kind")),
    "term_links": ("term_links", ("label", "language", "kind", "authority", "aat_id", "wikidata_id")),
    "type_terms": ("type_terms", ("label_en", "label_nn", "source_field", "matched_text")),
    "search_terms": ("search_terms", ("label_en", "label_nn", "kind", "source_field", "matched_text")),
}
TERMS = {
    "materials": "materials",
    "material_groups": "material_groups",
    "styles": "styles",
    "techniques": "techniques",
    "keywords": "keywords",
    "collections": "collections",
    "work_rights_holders": "object_rights_holders",
    "part_numbers": "part_numbers",
    "part_types": "part_types",
}
TEXT_TYPES = {"array": "TEXT", "integer": "INTEGER", "boolean": "INTEGER", "number": "REAL", "string": "TEXT"}
UNIQUE = {"model_sha256", "shape_sha256", "image_sha256", "pixel_sha256", "preview_sha256",
          "source_mesh_sha256", "image_url", "model_path", "preview_path"}
PROFILE_COLUMNS = ("authority", "name", "kind", "dates", "nationality", "occupation", "wikidata_id", "ulan_id", "url")


def maker_tables(rows):
    profiles = {}
    for row in rows:
        for profile in row["maker_profiles"]:
            key = row["museum"], profile["authority"]
            if profiles.setdefault(key, profile) != profile:
                raise ValueError("Conflicting profiles for " + str(key))
    values, aliases = [], []
    for (museum, authority), profile in sorted(profiles.items()):
        values.append((museum, *(profile[k] for k in PROFILE_COLUMNS)))
        aliases.extend((museum, authority, i, alias) for i, alias in enumerate(profile["aliases"]))
    return values, aliases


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
        UNIQUE(museum, source_id),
        CHECK(year_from IS NOT NULL OR year_to IS NOT NULL),
        CHECK(year_from <= year_to),
        CHECK(seat_height_cm < height_cm),
        CHECK(legacy_seat_height_cm IS NULL OR legacy_page_url IS NOT NULL),
        CHECK(museum != 'NM' OR seat_height_cm IS NULL),
        CHECK(seat_rail_height_cm < height_cm),
        CHECK(seat_width_cm <= width_cm),
        CHECK(seat_front_width_cm <= width_cm),
        CHECK(seat_back_width_cm <= width_cm),
        CHECK(seat_depth_cm <= depth_cm)
    ) STRICT""")
    for key in ["museum", "type_en", "institution", "accession", "year_from", "year_to", "height_cm",
                "width_cm", "depth_cm", "seat_height_cm", "seat_width_cm", "seat_depth_cm",
                "photo_group_id", "maker_status", "model_method", "acquisition_method", "accession_year"]:
        db.execute(f"CREATE INDEX chairs_{key} ON chairs({key})")
    for table, (field, attributes) in RELATIONS.items():
        fields = COLUMNS[field]["items"]["properties"]
        definition = ", ".join(f"{key} {TEXT_TYPES[types(fields[key])[0]]}" for key in attributes)
        if table == "catalogue_differences":
            definition += ", CHECK(previous_value IS NOT current_value), UNIQUE(chair_id, field)"
        if table == "catalogue_groups":
            definition += """, CHECK(members >= 2 AND (kind != 'pair' OR members = 2)),
                UNIQUE(group_id, chair_id)"""
        if table == "shape_neighbors":
            definition = """target_id TEXT NOT NULL REFERENCES chairs(id) CHECK(target_id != chair_id),
                distance REAL NOT NULL CHECK(distance >= 0), UNIQUE(chair_id, target_id)"""
        if table == "photo_palette":
            definition = f"""hex TEXT NOT NULL CHECK(length(hex) = 7 AND substr(hex, 1, 1) = '#'
                    AND substr(hex, 2) NOT GLOB '*[^0-9A-F]*'),
                family TEXT NOT NULL CHECK(family IN {COLOUR_FAMILIES}),
                share_pct REAL NOT NULL CHECK(share_pct > 0 AND share_pct <= 100),
                CHECK(position BETWEEN 0 AND {MAX_COLOURS - 1}), UNIQUE(chair_id, hex)"""
        if table == "maker_matches":
            definition += """, UNIQUE(chair_id, credit_position),
                FOREIGN KEY(chair_id, credit_position) REFERENCES makers(chair_id, position)"""
        db.execute(f"""CREATE TABLE {table} (
            chair_id TEXT NOT NULL REFERENCES chairs(id), position INTEGER NOT NULL,
            {definition}, PRIMARY KEY(chair_id, position)
        ) STRICT, WITHOUT ROWID""")
        label = attributes[0]
        db.execute(f"CREATE INDEX {table}_{label} ON {table}({label} COLLATE NOCASE)")
        if "authority" in attributes:
            db.execute(f"CREATE INDEX {table}_authority ON {table}(authority) WHERE authority IS NOT NULL")
    for field in ("aat_id", "wikidata_id", "language"):
        db.execute(f"CREATE INDEX term_links_{field} ON term_links({field}) WHERE {field} IS NOT NULL")
    db.execute("CREATE INDEX seating_types ON catalogue_groups(kind, group_id)")
    db.execute("CREATE INDEX entities_role ON associated_entities(role COLLATE NOCASE, kind)")
    db.execute("CREATE INDEX compared_fields ON catalogue_differences(field, chair_id)")
    db.execute("CREATE INDEX history_dates ON history_events(kind, year_from, year_to)")
    db.execute("CREATE UNIQUE INDEX mark_entries ON marks(chair_id, source_field, source_position)")
    db.execute("CREATE INDEX mark_text ON marks(text COLLATE NOCASE)")
    db.execute("CREATE INDEX dimension_readings_source ON dimension_readings(source, scope, axis)")
    db.execute("CREATE UNIQUE INDEX dimension_checks_object ON dimension_checks(chair_id, axis)")
    db.execute("CREATE INDEX dimension_checks_status ON dimension_checks(status)")
    db.execute("CREATE UNIQUE INDEX other_image_files ON other_images(chair_id, sha256)")
    db.execute("CREATE INDEX shared_images ON other_images(sha256)")
    db.execute("CREATE INDEX photo_colours ON photo_palette(family, chair_id, share_pct)")
    db.execute("CREATE INDEX exhibition_ids ON history_events(source, source_id) WHERE source_id IS NOT NULL")
    db.execute("CREATE INDEX type_terms_label_nn ON type_terms(label_nn COLLATE NOCASE)")
    db.execute("CREATE UNIQUE INDEX type_terms_object ON type_terms(label_en, chair_id)")
    db.execute("CREATE INDEX search_terms_label_nn ON search_terms(label_nn COLLATE NOCASE)")
    db.execute("CREATE UNIQUE INDEX search_terms_object ON search_terms(kind, label_en, chair_id)")
    for table in TERMS:
        db.execute(f"""CREATE TABLE {table} (
            chair_id TEXT NOT NULL REFERENCES chairs(id), position INTEGER NOT NULL,
            term TEXT NOT NULL, PRIMARY KEY(chair_id, position), UNIQUE(chair_id, term)
        ) STRICT, WITHOUT ROWID""")
        db.execute(f"CREATE INDEX {table}_term ON {table}(term COLLATE NOCASE)")
    db.execute("""CREATE TABLE maker_profiles (
        museum TEXT NOT NULL, authority TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL,
        dates TEXT, nationality TEXT, occupation TEXT, wikidata_id TEXT, ulan_id TEXT, url TEXT NOT NULL,
        PRIMARY KEY(museum, authority)
    ) STRICT, WITHOUT ROWID""")
    db.execute("""CREATE TABLE maker_aliases (
        museum TEXT NOT NULL, authority TEXT NOT NULL, position INTEGER NOT NULL, alias TEXT NOT NULL,
        PRIMARY KEY(museum, authority, position), UNIQUE(museum, authority, alias),
        FOREIGN KEY(museum, authority) REFERENCES maker_profiles(museum, authority)
    ) STRICT, WITHOUT ROWID""")
    db.execute("CREATE INDEX profile_wikidata ON maker_profiles(wikidata_id) WHERE wikidata_id IS NOT NULL")
    db.execute("CREATE INDEX profile_ulan ON maker_profiles(ulan_id) WHERE ulan_id IS NOT NULL")
    db.execute("CREATE INDEX profile_name ON maker_profiles(name COLLATE NOCASE)")
    db.execute("CREATE INDEX profile_alias ON maker_aliases(alias COLLATE NOCASE)")
    db.execute("""CREATE VIEW credits AS
        SELECT m.chair_id, m.position, c.museum, m.authority, m.name, m.role, m.qualifier,
               p.name AS profile_name, p.kind, p.dates, p.nationality, p.occupation, p.wikidata_id, p.ulan_id, p.url,
               x.group_id, x.display_name, x.basis AS match_basis
        FROM makers m JOIN chairs c ON c.id=m.chair_id
        LEFT JOIN maker_profiles p ON p.museum=c.museum AND p.authority=m.authority
        LEFT JOIN maker_matches x ON x.chair_id=m.chair_id AND x.credit_position=m.position""")
    db.execute("""CREATE VIEW shared_makers AS
        SELECT group_id, display_name, match_basis, count(DISTINCT museum) AS sources,
               count(DISTINCT chair_id) AS chairs
        FROM credits WHERE group_id IS NOT NULL
        GROUP BY group_id, display_name, match_basis HAVING count(DISTINCT museum) > 1""")
    db.execute("""CREATE VIRTUAL TABLE search USING fts5(
        id UNINDEXED, title, names, places, materials, identifiers, description,
        tokenize='unicode61 remove_diacritics 2'
    )""")
    db.execute("""CREATE VIEW catalogue AS
        SELECT id, title, type, type_en, institution, accession, dating, year_from, year_to,
               height_cm, width_cm, depth_cm, seat_height_cm, seat_width_cm, seat_depth_cm, medium,
               museum_url, model_path, preview_path FROM chairs""")
    db.execute("""CREATE VIEW linked_chairs AS
        SELECT DISTINCT a.chair_id AS id, target.id AS related_id, a.relation
        FROM associations a
        JOIN chairs origin ON origin.id = a.chair_id
        JOIN chairs target ON target.museum = origin.museum AND target.source_id = a.source_id""")
    db.execute("""CREATE VIEW source_summary AS
        SELECT museum, institution, COUNT(*) AS objects, COUNT(seat_height_cm) AS seat_heights,
               COUNT(seat_width_cm) AS seat_widths, COUNT(seat_depth_cm) AS seat_depths,
               SUM(maker_status='named') AS named_makers, MIN(year_from) AS first_year,
               MAX(year_to) AS last_year, SUM(model_bytes) AS model_bytes
        FROM chairs GROUP BY museum, institution""")


def search_values(row):
    return (
        row["id"], join([row["title"], row["object_type"], row["type"], row["type_en"],
                         *row["alternative_titles"], *(item[f] for item in row["type_terms"]
                                                       for f in ("label_nn", "label_en"))], " "),
        join([*(m[k] for m in row["makers"] for k in ("name", "role", "qualifier", "authority")),
              *(m["display_name"] for m in row["maker_matches"]),
              *(p[k] for p in row["maker_profiles"]
                for k in ("name", "nationality", "occupation", "wikidata_id", "ulan_id")),
              *(s for p in row["maker_profiles"] for s in p["aliases"]),
              row["attribution"]], " "),
        join([*row["places"], row["culture"], *row["geographic_terms"],
              *(p[k] for p in row["place_relations"] for k in ("qualifier", "authority"))], " "),
        join([row["medium"], *row["materials"], *row["material_groups"],
              *(item[f] for item in row["search_terms"] for f in ("label_nn", "label_en", "matched_text"))], " "),
        join([row["id"], row["accession"], row["source_id"], *row["object_authorities"],
              *row["part_numbers"], *(item["number"] for item in row["other_numbers"]),
              *(item[f] for item in row["term_links"] for f in ("authority", "aat_id", "wikidata_id"))], " "),
        join([row["institution"], row["museum"], row["dating"], row["legacy_style"], row["production_type"],
              *row["collections"], *row["keywords"], *row["styles"], *row["techniques"], *row["part_types"],
              *(item[f] for item in row["marks"] for f in ("text", "kind", "location", "method", "language", "note")),
              *(item["relation"] for item in row["related_objects"]),
              *(item[f] for item in row["catalogue_groups"] for f in ("group_id", "kind", "reference")),
              row["acquisition_method"], row["credit_line"], row["acquisition_statement"],
              row["image_credit"], *(item["image_credit"] for item in row["other_images"]),
              *(s[f] for s in row["photo_palette"] for f in ("family", "hex")),
              *(item[f] for item in row["associated_entities"] for f in ("name", "role", "authority")),
              *(item[f] for item in row["history_events"] for f in ("kind", "title", "source", "date_label")),
              *(item[f] for item in row["bibliography"] for f in ("citation", "locator", "authority")),
              *(item["label"] for item in row["term_links"])], " "),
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
    profiles, aliases = maker_tables(rows)
    db.executemany("INSERT INTO maker_profiles VALUES (?,?,?,?,?,?,?,?,?,?)", profiles)
    db.executemany("INSERT INTO maker_aliases VALUES (?,?,?,?)", aliases)
    db.executemany("INSERT INTO search VALUES (?,?,?,?,?,?,?)", map(search_values, rows))
    db.execute("INSERT INTO search(search) VALUES ('optimize')")
    db.execute("INSERT INTO search(search) VALUES ('integrity-check')")


def verify(db, rows):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity error")
    if db.execute("PRAGMA foreign_key_check").fetchall():
        raise ValueError("SQLite orphan data")
    ordered = sorted(rows, key=lambda r: r["id"])
    profiles, aliases = maker_tables(ordered)
    if db.execute("SELECT * FROM maker_profiles ORDER BY museum, authority").fetchall() != profiles:
        raise ValueError("Changed maker profiles")
    if db.execute("SELECT * FROM maker_aliases ORDER BY museum, authority, position").fetchall() != aliases:
        raise ValueError("Changed maker aliases")
    for row in ordered:
        expected = {p["authority"] for p in row["maker_profiles"]}
        links = db.execute("SELECT authority FROM credits WHERE chair_id=? AND profile_name IS NOT NULL", (row["id"],))
        if expected != {link[0] for link in links}:
            raise ValueError("Inconsistent maker links at " + row["id"])
    for table, field in {**TERMS, **{t: v[0] for t, v in RELATIONS.items()}}.items():
        if table in RELATIONS:
            columns = RELATIONS[table][1]
            expected = ((row["id"], i, *(value[c] for c in columns)) for row in ordered
                        for i, value in enumerate(row[field]))
        else:
            expected = ((row["id"], i, value) for row in ordered for i, value in enumerate(row[field]))
        stored = db.execute(f"SELECT * FROM {table} ORDER BY chair_id, position")
        if any(left != right for left, right in zip_longest(stored, expected)):
            raise ValueError("Changed references in " + table)
    search = db.execute("SELECT * FROM search ORDER BY id")
    if any(a != b for a, b in zip_longest(search, map(search_values, ordered))):
        raise ValueError("Incorrect full-text search entries")
    source_ids = {(row["museum"], row["source_id"]): row["id"] for row in rows}
    links = {(row["id"], source_ids[row["museum"], item["source_id"]], item["relation"])
             for row in rows for item in row["related_objects"] if (row["museum"], item["source_id"]) in source_ids}
    if set(db.execute("SELECT * FROM linked_chairs")) != links:
        raise ValueError("Inconsistent catalogue links")
    cursor = db.execute("SELECT * FROM chairs ORDER BY id")
    if list(COLUMNS) != [c[0] for c in cursor.description]:
        raise ValueError("Database field order mismatch")
    for actual, row in zip(cursor, ordered, strict=True):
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
