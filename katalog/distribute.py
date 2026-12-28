"""Build the compact web catalogue and deterministic GitHub Release downloads.

The full dataset is assembled and checked by katalog.release. The ZIP files
here are a second transport for precisely the same bytes. The gallery's
Draco-compressed models have their own digests and are never substituted for
the originals in the release manifest.
"""

import argparse
import base64
from collections import Counter
import gzip
from itertools import groupby
import json
from pathlib import Path
import re
import struct
import subprocess
import zipfile

from .archive import CROSSWALK, write_crosswalk
from .card import PARQUET
from .common import ROOT, by_id, compressed, digest, dumps, hashfile, read_rows, safe_id
from .download import range_payload
from . import notebooks, portable, projections
from .guide import DOWNLOAD, RAW, write as write_guide
from .inputs import read_json, write_json
from .publish import ELEVATIONS, MANIFEST, MINIMUM, ROOT_FILES, check, verify
from .release import hardlink
from .schema import GALLERY, SEATS, TAG, VERSION

CATALOGUE = "catalogue.zip"
PREVIEWS = "previews.zip"
SILHOUETTES = "silhouettes.zip"
OFFLINE = "stolar-offline.zip"
GALLERY_SUMS = "gallery.sha256"
COMPACT = "stolar-compact.zip"
CLIENT = "stolar-tools.zip"
INDEX = "stolar-archives.json"
PART_SIZE = 90 * (1 << 20)
WEB = ("catalogue-core.js", "catalogue.js", "catalogue.css", "stolar.svg")
TABLES = ("catalogue.jsonl", "TERMS.md", "FIELDS.md", "schema.json", "stats.json")
HUB = re.compile(r"https://huggingface\.co/datasets/[A-Za-z0-9][\w.-]*/[A-Za-z0-9][\w.-]*", re.ASCII)


def split(rows, limit=PART_SIZE):
    """Deterministic museum partitions, sized before ZIP compression."""
    record = lambda r: (r["museum"], r["id"])
    for code, group in groupby(sorted(rows, key=record), lambda r: r["museum"]):
        check(bool(re.fullmatch(r"[A-Z]{2,8}", code)), "Invalid museum code")
        batch, size, part = [], 0, 1
        for row in group:
            n = row["model_bytes"]
            check(0 < n <= limit, "Invalid model size for " + row["id"])
            if size + n > limit:
                yield f"models-{code}-{part:02}.zip", batch
                batch, size, part = [], 0, part + 1
            batch.append(row)
            size += n
        if batch:
            yield f"models-{code}-{part:02}.zip", batch


def zip_files(path, files):
    """Write stable timestamps, paths and permissions. Check every byte on readback."""
    expected = {}
    with zipfile.ZipFile(path, "x") as archive:
        for name, source in files:
            check(name not in expected and not name.startswith("/") and ".." not in name and
                  re.fullmatch(r"[A-Za-z0-9_./-]+", name) and Path(name).as_posix() == name,
                  "Unexpected or repeated ZIP path: " + name)
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            data = source if isinstance(source, bytes) else source.read_bytes()
            compressed = name.endswith((".webp", ".png", ".parquet", ".woff2"))
            mode = zipfile.ZIP_STORED if compressed else zipfile.ZIP_DEFLATED
            archive.writestr(info, data, compress_type=mode, compresslevel=None if compressed else 4)
            expected[name] = digest(data)
    with zipfile.ZipFile(path) as archive:
        check(archive.namelist() == list(expected), "ZIP member order mismatch")
        for name, sha in expected.items():
            check(digest(archive.read(name)) == sha, "Damaged archive member: " + name)
    return expected


def member_ranges(path, kind, hashes):
    """Return half-open payload offsets in path order, checked against the dataset."""
    spans = []
    compression = {"models": zipfile.ZIP_DEFLATED, "previews": zipfile.ZIP_STORED}[kind]
    with zipfile.ZipFile(path) as archive, path.open("rb") as raw:
        check(archive.namelist() == sorted(hashes), "ZIP entries are not in path order")
        for entry in archive.infolist():
            check(entry.compress_type == compression and entry.flag_bits == 0, "Unexpected ZIP encoding")
            raw.seek(entry.header_offset)
            header = raw.read(30)
            check(header[:4] == b"PK\x03\x04" and len(header) == 30, "Missing ZIP local header")
            name_bytes, extra_bytes = struct.unpack_from("<HH", header, 26)
            check(raw.read(name_bytes) == entry.filename.encode("ascii"), "Wrong ZIP entry name")
            start = raw.seek(extra_bytes, 1)
            data = range_payload(raw.read(entry.compress_size), kind, entry.file_size)
            check(digest(data) == hashes[entry.filename], "Invalid member range: " + entry.filename)
            spans.append([start, start + entry.compress_size])
    return spans


def web_report(cache, web, rows):
    """Decode each Draco payload, then verify its metadata and Khronos report."""
    encoder = Path(__file__).with_name("web-model.cjs")
    validator = encoder.with_name("validate-gltf.cjs")
    keys = [safe_id(r["id"]) for r in rows]
    packed = {}
    # Limit command line length even on systems with small argument buffers.
    for start in range(0, len(keys), 300):
        args = ["node", str(encoder), str(cache / "lod"), str(cache / "draco"), *keys[start:start + 300]]
        result = subprocess.run(args, check=True, stdout=subprocess.PIPE)
        packed.update(by_id(json.loads(s) for s in result.stdout.splitlines()))
    variants = {}
    for row in rows:
        key, code = row["id"], row["museum"]
        compressed = cache / "draco" / (key + ".glb")
        simple = read_json(cache / "lod-checks" / (key + ".json"))
        variant = packed[key]
        data = compressed.read_bytes()
        magic, version, total, size, kind = struct.unpack_from("<4sIII4s", data)
        check((magic, version, total, kind) == (b"glTF", 2, len(data), b"JSON"), "Bad GLB header: " + key)
        doc = json.loads(data[20:20 + size])
        attrib = doc["asset"]["extras"]
        check(key == attrib["id"] == simple["id"] == variant["id"], "Mismatched object: " + key)
        check(row["model_sha256"] == simple["archival_sha256"] == attrib["archival_sha256"] and
              simple["sha256"] == variant["parent_sha256"] == attrib["parent_sha256"] and
              len(data) == variant["bytes"] and digest(data) == variant["sha256"],
              "Mismatched web GLB ancestry: " + key)
        check("KHR_draco_mesh_compression" in doc["extensionsRequired"] and
              variant["components"] == simple["components"] == row["components"] and
              abs(simple["largest_component_fraction"] - row["largest_component_fraction"]) <= .03 and
              all(simple[field] == 0 for field in ("zero_area_triangles", "open_edges", "nonmanifold_edges")),
              "Invalid web mesh: " + key)
        primitive = doc["meshes"][0]["primitives"][0]
        xyz = doc["accessors"][primitive["attributes"]["POSITION"]]
        check(xyz["count"] == simple["vertices"], "Changed web vertex count: " + key)
        check(all(abs(hi - lo - row[axis + "_cm"] / 100) <= .0002
                  for hi, lo, axis in zip(xyz["max"], xyz["min"], ("width", "height", "depth"), strict=True)),
              "Model bounds changed: " + key)
        check(doc["accessors"][primitive["indices"]]["count"] == simple["triangles"] * 3,
              "Changed web triangle count: " + key)
        hardlink(compressed, web / "web" / code / (key + ".glb"))
        variants[key] = dict(sha256=variant["sha256"], bytes=len(data), triangles=simple["triangles"])
    result = subprocess.run(["node", str(validator), str(web / "web")], stdout=subprocess.PIPE, check=True)
    validated = by_id(json.loads(s) for s in result.stdout.splitlines())
    check(validated.keys() == variants.keys(), "Partial validator results")
    for key, variant in variants.items():
        report = validated[key]
        check(not (report["errors"] or report["warnings"] or report["truncated"])
              and (variant["sha256"], variant["bytes"]) == (report["sha256"], report["bytes"]),
              "Failed web validation: " + key)
    return variants


def qualified(item):
    """Keep attribution caveats even in the flattened, v1-style fields."""
    name, term = item["name"], item.get("qualifier")
    if not term and (item.get("role") or "").casefold() in {"attributed to", "after", "circle of", "workshop of"}:
        term = item["role"]
    if not term or name.casefold().startswith(term.casefold() + " "):
        return name
    if term == "mentioned on object":
        return f"{name} ({term})"
    return term + " " + name


def compact_origin(row):
    names = []
    for name in row["places"]:
        found = [qualified(p) for p in row["place_relations"] if p["name"] == name]
        names.extend(found or [name])
    return " · ".join(dict.fromkeys(names)) or row["culture"]


def api(rows, info):
    """Small, link-oriented index. The canonical table is catalogue.jsonl."""
    entries = []
    for row in rows:
        key = row["id"]
        web = info["models"][key]
        chair = {k: row[k] for k in (
            "id", "museum", "institution", "accession", "type", "type_en", "type_terms", "dating", "year_from", "year_to",
            "accession_year", "acquisition_method", "acquisition_statement",
            "source_id", "record_url", "archived_image_url", "legacy_page_url",
            "maker_status", "height_cm", "width_cm", "depth_cm",
            *(key + suffix for key in SEATS for suffix in ("_cm", "_label")),
            "measurement_source", "measurement_text", "dimension_readings", "legacy_seat_height_cm",
            "dimension_checks", "catalogue_groups", "marks", "weight_kg", "weight_label",
            "museum_url", "image_rights", "image_credit", "photo_palette", "object_rights", "object_rights_holders",
            "model_method", "model_sha256", "model_path", *projections.FIELDS,
        )}
        chair.update(
            name=row["title"], designer=" · ".join(dict.fromkeys(map(qualified, row["makers"]))) or None,
            origin=compact_origin(row), materials=", ".join(row["materials"]),
            materials_desc=row["medium"], technique=", ".join(row["techniques"]) or None,
            keywords=", ".join(row["keywords"]) or None, acquisition=row["credit_line"],
            style=", ".join(row["styles"]) or None, source_image_url=row["image_url"],
            preview_url=RAW + row["preview_path"], preview_sha256=row["preview_sha256"],
            silhouettes_url=RAW + projections.path(row), silhouettes_sha256=web["silhouettes_sha256"],
            glb_url=f"{RAW}web/{row['museum']}/{key}.glb", glb_sha256=web["sha256"], glb_bytes=web["bytes"],
            archive_url=DOWNLOAD + web["archive"],
        )
        if info.get("hub"):
            chair["full_glb_url"] = info["hub"] + "/resolve/main/" + row["model_path"]
        entries.append(chair)
    return {
        "version": VERSION, "total": len(rows), "with_3d": len(rows), "with_preview": len(rows),
        "base_url": RAW, "catalogue_url": RAW + "catalogue.jsonl",
        "catalogue_sha256": info["catalogue_sha256"], "glb_compression": "KHR_draco_mesh_compression",
        "model_units": "metres", "model_up": "+Y", "terms": RAW + "TERMS.md", "chairs": entries,
    }


def compress_table(web):
    """Also offer gzip for static hosts that serve JSONL without transfer compression."""
    data = (web / "catalogue.jsonl").read_bytes()
    blob = compressed(data)
    path = web / "catalogue.jsonl.gz"
    with path.open("xb") as out:
        out.write(blob)
    check(gzip.decompress(path.read_bytes()) == data, "Bad compressed web catalogue")
    return dict(catalogue_sha256=digest(data), catalogue_bytes=len(data), catalogue_gzip_bytes=len(blob))


def web_tree(cache, folder, web, rows, parts, report, hub):
    web.mkdir(parents=True, exist_ok=False)
    check(not hub or HUB.fullmatch(hub) and ".." not in hub, "Invalid Hub dataset URL")
    # The v1 GLBs are stored in Git LFS. The small web GLBs must be directly
    # available at their raw GitHub URLs, including in a sparse checkout.
    (web / ".gitattributes").write_text(
        "*.glb -filter -diff -merge -text\n*.webp -filter -diff -merge -text\n"
        "*.parquet -filter -diff -merge -text\n*.jsonl -text\n", encoding="ascii")
    for name in TABLES:
        hardlink(folder / name, web / name)
    hardlink(folder / PARQUET, web / "catalogue.parquet")
    write_json(web / "selection.json", report)
    for row in rows:
        hardlink(folder / row["preview_path"], web / row["preview_path"])
    variants = web_report(cache, web, rows)
    projections.export(folder / ELEVATIONS, rows, web, variants)
    for name, batch in parts.items():
        for row in batch:
            variants[row["id"]]["archive"] = name
    info = dict(version=VERSION, entries=len(rows), models=variants,
                terms=(web / "TERMS.md").read_text(encoding="utf8"), **compress_table(web))
    if hub:
        info["hub"] = hub
    # Compact JSON reduces the cost of opening the gallery in a browser.
    for filename, data in [("web.json", info), ("api.json", api(rows, info))]:
        (web / filename).write_bytes((dumps(data) + "\n").encode())
        check(read_json(web / filename) == data, "JSON round trip failed: " + filename)
    return info


def offline_files(web, rows, info):
    site = ROOT / "nett"
    template = (site / "index.html").read_text(encoding="utf8")
    marker = "<!-- offline-data -->"
    check(template.count(marker) == 1, "Missing gallery data hook")
    template = template.replace(marker, '<script defer src="data.js"></script>')
    template = template.replace("../STOLAR/v2/catalogue.jsonl", "catalogue.jsonl")
    yield "index.html", template.encode()
    for name in WEB:
        yield name, site / name
    for path in sorted((site / "assets").iterdir()):
        check(not path.is_symlink() and path.is_file() and (
              path.name.endswith((".woff2", "-LICENSE.txt")) or path.name in {"viewer.min.js", "selection.min.js"}),
              "Unexpected gallery asset " + path.name)
        yield "assets/" + path.name, path
    for name in (*TABLES, "catalogue.parquet"):
        yield name, web / name
    if (web / CROSSWALK).is_file():
        yield CROSSWALK, web / CROSSWALK
    data = dumps({"rows": rows, "info": info}).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    yield "data.js", ("window.STOLAR_DATA=" + data + ";\n").encode()
    for row in rows:
        key = row["id"]
        prefix = f"web/{row['museum']}/{key}"
        source = (web / (prefix + ".glb")).read_bytes()
        check(digest(source) == info["models"][key]["sha256"], "Changed web GLB: " + key)
        yield prefix + ".js", b"window.StolarGeometry(" + dumps(key).encode() + b',"' + base64.b64encode(source) + b'");\n'
        yield row["preview_path"], web / row["preview_path"]
        mask = projections.path(row)
        check(hashfile(web / mask) == info["models"][key]["silhouettes_sha256"], "Changed silhouette: " + key)
        yield mask, web / mask


def client_files(index):
    """Small, standalone Python source kit with its own trusted release index."""
    yield "README.md", ROOT / "katalog" / "CLIENT.md"
    yield "LICENSE", ROOT / "LICENSE"
    yield f"STOLAR/v2/{INDEX}", index
    for name in ("__init__", "common", "acquisition", "history", "features", "schema", "seating",
                 "met_dates", "catalogue", "download", "publish"):
        yield f"katalog/{name}.py", ROOT / "katalog" / (name + ".py")


def archives(folder, output, rows, hashes, parts, web, info, pilot):
    """The union of the data ZIPs is exactly the verified Hub tree."""
    output.mkdir(parents=True, exist_ok=False)
    files, covered = {}, {}

    def register(name, kind, entries):
        path = output / name
        files[name] = dict(kind=kind, entries=entries, sha256=hashfile(path), bytes=path.stat().st_size)

    def pack(name, kind, members, entries):
        print(f"{name} · {len(members)} files", flush=True)
        found = zip_files(output / name, ((file, folder / file) for file in members))
        check(not covered.keys() & found.keys(), "Repeated archive members")
        covered.update(found)
        register(name, kind, entries)
        if kind in ("models", "previews"):
            files[name]["ranges"] = member_ranges(output / name, kind, found)

    pack(CATALOGUE, "metadata", sorted(ROOT_FILES | {MANIFEST}), len(rows))
    pack(PREVIEWS, "previews", sorted(row["preview_path"] for row in rows), len(rows))
    for name, batch in parts.items():
        pack(name, "models", sorted(r["model_path"] for r in batch), len(batch))
    check(covered == hashes, "Archive coverage or checksums do not match the verified dataset")
    hardlink(folder / "stolar.sqlite", output / "stolar.sqlite")
    register("stolar.sqlite", "sqlite", len(rows))
    zip_files(output / SILHOUETTES, projections.files(web, rows, info))
    register(SILHOUETTES, "silhouettes", len(rows))
    print(f"{COMPACT} · {len(rows)} objects", flush=True)
    zip_files(output / COMPACT, [(portable.NAME, portable.render(web, rows, info))])
    register(COMPACT, "compact", len(rows))
    print(f"{OFFLINE} · {len(rows)} objects", flush=True)
    # GitHub packages the independent gallery tag on demand. Its compression
    # and root directory may vary, so verify each extracted file instead.
    gallery = zip_files(output / OFFLINE, offline_files(web, rows, info))
    with (output / GALLERY_SUMS).open("x", encoding="ascii", newline="\n") as f:
        for name, sha in sorted(gallery.items()):
            f.write(f"{sha}  {name}\n")
    register(GALLERY_SUMS, "gallery-manifest", len(rows))
    manifest = dict(version=VERSION, tag=TAG, entries=len(rows), sources=dict(Counter(row["museum"] for row in rows)),
                    manifest_sha256=hashes[MANIFEST], catalogue_sha256=hashes["catalogue.jsonl"], files=files,
                    gallery_url=GALLERY, gallery_files=len(gallery), pilot=pilot)
    write_json(output / INDEX, manifest)
    hardlink(output / INDEX, web / INDEX)
    # The tools contain the index, so cover them in the external checksums.
    zip_files(output / CLIENT, client_files(output / INDEX))
    with (output / MANIFEST).open("x", encoding="ascii", newline="\n") as f:
        for name in sorted({*files, INDEX, CLIENT}):
            f.write(f"{hashfile(output / name)}  {name}\n")


def assemble(cache, folder, web, output, *, hub=None, pilot=False):
    check(not web.exists() and not output.exists(), "Use fresh web and release output directories")
    hashes, count = verify(folder, minimum=1 if pilot else MINIMUM)
    report = read_json(cache / ("pilot-selection.json" if pilot else "selection.json"))
    rows = list(read_rows(folder / "catalogue.jsonl"))
    check(report["released"] == count and (pilot or not report["pending"]), "Selection is incomplete")
    check(rows == list(read_rows(cache / ("pilot-selected.jsonl" if pilot else "selected.jsonl"))),
          "The gallery and full release must use the same selection")
    parts = dict(split(rows))
    print(f"Verifying {count} web models", flush=True)
    info = web_tree(cache, folder, web, rows, parts, report, hub)
    if not pilot:
        write_crosswalk(web, rows, report)
    archives(folder, output, rows, hashes, parts, web, info, pilot)
    if not pilot:
        notebooks.write(web, output / CLIENT, rows)
        write_guide(web, read_json(web / INDEX), rows, hub)
    print(f"Built {count} objects, {len(parts)} model archives and a local gallery", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("folder", type=Path, help="Complete, verified katalog.release directory")
    parser.add_argument("web", type=Path, help="New STOLAR/v2 directory")
    parser.add_argument("output", type=Path, help="New directory of GitHub Release attachments")
    parser.add_argument("--hub", help="Public, verified Hub dataset URL, if available")
    parser.add_argument("--pilot", action="store_true", help="Test the workflow with a labelled pilot only")
    args = parser.parse_args()
    assemble(args.cache.resolve(), args.folder.resolve(), args.web.resolve(), args.output.resolve(),
             hub=args.hub, pilot=args.pilot)


if __name__ == "__main__":
    main()
