"""Build a self-contained review file from a verified STOLAR release and the audit tables."""

import argparse
import html
import json
from base64 import b64encode
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

from ..common import FACTS, ROOT, by_id, csv_rows, digest, dumps, hashfile, read_rows
from ..distribute import zip_files
from ..hub.review import DIRECTORY, encode
from ..publish import check

HERE = Path(__file__).parent
ASSETS = ROOT / "nett" / "assets"
EDITION = "2.3.0"
VIEWS = "views/train-00000-of-00001.parquet"
GUIDE = "https://github.com/lukketsvane/stolar-db/tree/87d89c31b8123d305c14a8ee41f907b02e2fba5a/STOLAR/hub"
QUEUE_FILES = {
    DIRECTORY / "review/changes.csv": "85404fe0b669d3a90aa0cdcfccda5c94d84c4d4e318abf828f2865f2aa68f971",
    FACTS / "hub/swedish-review.csv": "b16b00d105a66ebd76de054a7b32cb45e4f5e45009189a20ff1845985e33ec87",
}
FONTS = {"IBM Plex Sans": ("ibm-plex-sans", "100 700"), "Literata": ("literata", "200 900"),
         "IBM Plex Mono": ("ibm-plex-mono", "400")}


def verify(root):
    expected = (DIRECTORY / "SHA256SUMS").read_bytes()
    check((root / "SHA256SUMS").read_bytes() == expected, "Wrong release")
    hashes = dict(line.split("  ", 1)[::-1] for line in expected.decode().splitlines())
    for name in ("release.json", "objects.jsonl", "catalogue.jsonl", "axis_checks.csv", "measurements.csv",
                 "creators.csv", "TERMS.md", VIEWS):
        check(hashfile(root / name) == hashes[name], "Changed input " + name)
    for path, sha in QUEUE_FILES.items():
        check(hashfile(path) == sha, "Changed review table " + path.name)
    stats = json.loads((root / "release.json").read_bytes())
    check(stats["version"] == EDITION, "Unexpected edition")
    return stats


def https(link):
    parts = urlsplit(link)
    check(parts.scheme == "https" and parts.netloc and not parts.username, "Expected a museum or credit URL")
    return link


def select(row, fields):
    return {k: row[k] for k in fields.split()}


def connect(rows, key, fields, items, size):
    seen = 0
    for item in items:
        obj = rows[item["id"]]
        check(obj["museum_url"] == item["museum_url"], "Unknown source for " + obj["id"])
        series = obj.setdefault(key, [])
        check(int(item["position"]) == len(series), "Wrong sequence for " + obj["id"])
        series.append(select(item, fields))
        seen += 1
    check(seen == size, "Incomplete " + key)


def queues(rows, stats):
    flags = [k for k, r in rows.items() if any(a["status"] != "consistent" for a in r.get("checks", []))]
    check(len(flags) == stats["flagged_dimensions"], "Wrong number of dimension flags")
    explanations = json.loads((HERE / "flags.json").read_bytes())
    check(set(explanations) == set(flags), "Outdated dimension explanations")
    for key in flags:
        rows[key]["flag_explanation"] = explanations[key]
    titles = []
    for change in csv_rows(DIRECTORY / "review/changes.csv"):
        if change["change_since_2_2"] == "title_scope_updated":
            key = change["id"]
            check(rows[key]["title_scope"] == change["title_scope_2_3"], "Changed title scope")
            rows[key]["old_scope"] = change["title_scope_2_2"]
            titles.append(key)
    accessions = defaultdict(list)
    for key, row in rows.items():
        accessions[row["accession"]].append(key)
    shared = []
    for accession in sorted(accessions):
        keys = accessions[accession]
        if len(keys) > 1:
            check(len({rows[k]["institution"] for k in keys}) == len(keys), "Reused ID within an institution")
            for key in keys:
                rows[key]["related"] = [k for k in keys if k != key]
                shared.append(key)
    all_ids = list(rows)
    swedish = []
    for raw in csv_rows(FACTS / "hub/swedish-review.csv"):
        key = raw["id"] or "candidate/" + raw["source_id"]
        if raw["id"]:
            check(raw["status"] == "included" and rows[key]["museum_url"] == raw["museum_url"]
                  and rows[key]["accession"] == raw["accession"], "Incorrect Swedish object")
        else:
            check(raw["status"] != "included" and key not in rows, "Invalid candidate")
            https(raw["museum_url"])
            rows[key] = select(raw, "id source_id museum_url accession institution title dating measurement_text")
        rows[key]["swedish"] = raw
        swedish.append(key)
    result = dict(dimensions=flags, titles=titles, swedish=swedish, shared=shared, all=all_ids)
    check([len(set(q)) for q in result.values()] == [13, 48, 242, 8, 7170] and len(rows) == 7288,
          "Review counts disagree")
    return result


def attach_images(root, rows, stats):
    """Keep the original WebP bytes, keyed by offsets into one inert base64 block."""
    import pyarrow.parquet as pq

    fields = "image_url image_credit image_rights geometry_note reconstruction_note model_method model_sha256"
    models = {r["id"]: select(r, fields) for r in read_rows(root / "catalogue.jsonl")}
    check(len(models) == stats["models"] and set(models) == {k for k, r in rows.items() if r["has_3d"]},
          "Wrong model identifiers")
    data, offset = [], 0
    for batch in pq.ParquetFile(root / VIEWS).iter_batches(
            batch_size=100, columns=["id", "views", "views_sha256", "model_sha256", "museum_url"]):
        for item in batch.to_pylist():
            key = item["id"]
            row, model = rows[key], models.pop(key)
            image = item["views"]["bytes"]
            check(image[8:12] == b"WEBP" and digest(image) == item["views_sha256"]
                  and model["model_sha256"] == item["model_sha256"]
                  and item["museum_url"] == row["museum_url"], "Incorrect render " + key)
            for name in ("image_url", "image_rights"):
                https(model[name])
            packed = b64encode(image).decode("ascii")
            data.append(packed)
            row["picture"] = [offset, offset + len(packed)]
            row.update(model)
            offset += len(packed)
    check(not models, "Missing model views")
    return "".join(data)


def prepare(root):
    stats = verify(root)
    rows = by_id(read_rows(root / "objects.jsonl"))
    check(len(rows) == stats["objects"], "Incomplete register")
    for r in rows.values():
        https(r["museum_url"])
        https(r["record_url"])
    connect(rows, "checks", "axis inches_text converted_cm printed_cm catalogue_cm status",
            csv_rows(root / "axis_checks.csv"), stats["axis_checks"])
    connect(rows, "parts", "kind value_cm label", csv_rows(root / "measurements.csv"), stats["part_measurements"])
    connect(rows, "credits", "name role qualifier", csv_rows(root / "creators.csv"), stats["credits"])
    images = attach_images(root, rows, stats)
    groups = queues(rows, stats)
    return {"version": EDITION, "rows": rows, "groups": groups}, images


def font_css():
    for name, (file, weight) in FONTS.items():
        suffix = "-400-normal" if weight == "400" else "-wght-normal"
        for variant in ("latin-ext", "latin"):
            data = b64encode((ASSETS / (file + "-" + variant + suffix + ".woff2")).read_bytes()).decode()
            ranges = ("U+0100-024F,U+1E00-1EFF,U+2C60-2C7F,U+A720-A7FF" if variant == "latin-ext"
                      else "U+0000-00FF,U+0300-036F,U+2000-206F,U+20AC,U+2122,U+2190-2193,U+2212")
            yield ("@font-face{font-family:'" + name + "';src:url(data:font/woff2;base64," + data
                   + ") format('woff2');font-weight:" + weight + ";unicode-range:" + ranges + ";}")


def json_block(data):
    return dumps(data).replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")


def explanations():
    """Make the annotated, one-line-per-axis worksheet usable without the viewer."""
    notes = json.loads((HERE / "flags.json").read_bytes())
    axes = list(csv_rows(DIRECTORY / "review/dimension-review.csv"))
    check(len(axes) == 18 and {r["id"] for r in axes} == set(notes), "Dimension review changed")
    return encode(dict(**row, flag_explanation=notes[row["id"]]) for row in axes)


def build(root):
    data, images = prepare(root)
    template = (HERE / "index.html").read_text(encoding="utf-8")
    licences = [ASSETS / (k + "-LICENSE.txt") for k, _ in FONTS.values()]
    licences += [ROOT / "LICENSE"]
    values = {
        "EDITION": EDITION, "GUIDE": GUIDE, "STYLE": (HERE / "style.css").read_text(encoding="utf-8"),
        "FONTS": "\n".join(font_css()), "SCRIPT": (HERE / "review.js").read_text(encoding="utf-8"),
        "TERMS": html.escape((root / "TERMS.md").read_text(encoding="utf-8")),
        "LICENSES": html.escape("\n\n".join(f.read_text(encoding="utf-8") for f in licences)),
        "RECORDS": json_block(data), "IMAGES": images,
    }
    for key, value in values.items():
        token = "{{" + key + "}}"
        check(template.count(token) == 1, "Missing or repeated marker " + token)
        template = template.replace(token, value)
    return template.encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hub", type=Path, help="Restored STOLAR 2.3.0 Hub directory")
    parser.add_argument("out", type=Path, help="A new .html or .zip file")
    args = parser.parse_args()
    check(not args.out.exists() and args.out.suffix in (".html", ".zip"), "Choose a new .html or .zip")
    data = build(args.hub)
    if args.out.suffix == ".zip":
        zip_files(args.out, [("stolar-review.html", data), ("TERMS.md", args.hub / "TERMS.md"),
                             ("README.md", HERE / "README.md"), ("LICENSE", ROOT / "LICENSE"),
                             ("dimension-notes.csv", explanations())])
    else:
        with args.out.open("xb") as output:
            output.write(data)
    print(hashfile(args.out), args.out)


if __name__ == "__main__":
    main()
