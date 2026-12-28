"""Build reader and maintainer notebooks pinned to a reviewed GitHub commit."""

import argparse
import json
import re
from inspect import getsource
from pathlib import Path
from textwrap import indent

from ..common import hashfile
from ..download import transfer
from ..inputs import read_json, write_json
from ..notebooks import cell
from . import catalogue, package, restore

PUBLISH = "Publish.ipynb"
EXPLORE = "Explore.ipynb"
HUB_VERSION = "2.8.0"


def fetch_code():
    """Reuse the downloader's tested retry policy before its archive is available."""
    imports = ("import socket, time\nfrom http.client import IncompleteRead\n"
               "from urllib.error import HTTPError, URLError\n\n")
    return indent(imports + getsource(transfer).strip(), " " * 8).lstrip()


def publish_cells(directory, revision):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Use a full GitHub commit identifier")
    stats = read_json(directory / "release.json")
    manifest = read_json(directory / package.TRANSPORT)
    names = (package.CLIENT, restore.ARCHIVE, restore.ASSETS)
    files = {name: manifest["files"][name] for name in names}
    if (stats["version"] != catalogue.VERSION or manifest["version"] != catalogue.VERSION
            or any(stats[key] != manifest[key] for key in ("objects", "models"))
            or any((directory / name).stat().st_size != d["bytes"] or hashfile(directory / name) != d["sha256"]
                   for name, d in files.items())):
        raise ValueError("Notebook inputs differ from the verified release")
    yield cell("intro", f"""
        # Publish STOLAR {catalogue.VERSION} to Hugging Face

        For the collection maintainer. Run the first two code cells to recover and check
        **{stats['objects']:,} museum records** and **{stats['models']:,} GLBs** in a private CPU runtime.
        Allow about 7 GB of free space. No sign-in is needed to verify the data.

        The notebook uses [pinned files on GitHub](https://github.com/lukketsvane/stolar-db/tree/{revision}/STOLAR/hub)
        and the original 2.0.0 model downloads. Every file is checked against its SHA-256.
        The last cell is optional. It defaults to verification only.
    """)
    yield cell("tools", f'''
        import hashlib, io, json, os, subprocess, sys, tempfile
        from pathlib import Path
        from urllib.request import Request, urlopen
        from zipfile import ZipFile

        {fetch_code()}

        if sys.version_info < (3, 11):
            raise RuntimeError("Use Python 3.11 or newer.")
        work = Path(tempfile.mkdtemp(prefix="stolar-"))
        tools = work / "tools"
        original, release = work / "v2", work / "release"
        packages = work / "packages"
        base = "https://raw.githubusercontent.com/lukketsvane/stolar-db/{revision}/STOLAR/hub/"
        expected = {files!r}

        def checked(name):
            spec = expected[name]
            request = Request(base + name, headers={{"User-Agent": "stolar/{catalogue.VERSION}"}})
            def fetch():
                with urlopen(request, timeout=180) as response:
                    return response.read(spec["bytes"] + 1)
            data = transfer(name, fetch)
            if len(data) != spec["bytes"] or hashlib.sha256(data).hexdigest() != spec["sha256"]:
                raise ValueError("Unexpected file " + name)
            return data

        with ZipFile(io.BytesIO(checked("{package.CLIENT}"))) as archive:
            for entry in archive.infolist():
                dest = (tools / entry.filename).resolve()
                if not dest.is_relative_to(tools) or dest.exists() or entry.is_dir():
                    raise ValueError("Unexpected archive member")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(archive.read(entry))
        for name in ("{restore.ARCHIVE}", "{restore.ASSETS}"):
            (tools / "STOLAR" / "hub" / name).write_bytes(checked(name))

        def install(destination, requirement):
            subprocess.run([sys.executable, "-m", "pip", "install", "--no-input",
                            "--disable-pip-version-check", "--quiet", "--target", str(destination),
                            "--upgrade", requirement], check=True)

        install(packages, "pyarrow=={restore.ARROW_VERSION}")
        env = {{k: v for k, v in os.environ.items() if not k.startswith(("HF_", "HUGGING_FACE_", "HUGGINGFACE_"))}}
        env.update(PYTHONPATH=str(packages), HF_HUB_DISABLE_TELEMETRY="1", PYTHONUNBUFFERED="1")

        def run(*args, environment=env):
            subprocess.run([sys.executable, "-u", *args], env=environment, cwd=tools, check=True)

        print("Verified tools, metadata and new reconstructions. Working directory", work)
    ''', code=True)
    yield cell("recovery", f'''
        # If a transfer is interrupted, rerun this cell in the same runtime.
        run("-m", "katalog.download", original)
        run("-m", "katalog.hub.restore", original, release)
        info = json.loads((release / "release.json").read_bytes())
        if info["objects"] != {stats['objects']} or info["models"] != {stats['models']}:
            raise ValueError("Unexpected release totals")
        print((release / "TERMS.md").read_text(encoding="utf-8"))
    ''', code=True)
    yield cell("authorization", """
        ## Optional upload

        Leave `action` empty for a local check. Choose `stage` to upload privately or
        `public` to publish after the remote files pass verification.

        Follow the official Hugging Face device sign-in link in the output.
        Approve the five-minute code using the personal account that should own the dataset.
        You never need to paste a password or token into this notebook.

        Keep this runtime open until the uploader prints the dataset URL and revision.
        If interrupted, use the same account and dataset name to resume. An existing unrelated
        dataset will be left alone. Close the runtime after you finish.
    """)
    yield cell("publish", f'''
        action = ""  # @param ["", "stage", "public"]
        dataset_name = "stolar-db"  # @param {{type:"string"}}

        if action:
            if action not in ("stage", "public"):
                raise ValueError("Choose stage or public.")
            client = work / "hub-client"
            install(client, "huggingface-hub=={HUB_VERSION}")
            with tempfile.TemporaryDirectory(prefix="hf-account-", dir=work) as home:
                session = dict(env, HF_HOME=home, PYTHONPATH=os.pathsep.join([str(client), str(packages)]))
                run("-c", "from huggingface_hub.cli.hf import main; main()",
                    "auth", "login", "--format", "agent", environment=session)
                run("-m", "katalog.hub.publish", release, "--name", dataset_name, "--" + action,
                    environment=session)
        else:
            print("Verification only. No upload requested.")
    ''', code=True)


def explore_cells(directory, revision):
    """Make the compact tables and additional model views available without an account."""
    stats = read_json(directory / "release.json")
    files = read_json(directory / package.TRANSPORT)["files"]
    names = ("objects", "creators", "measurements", "axis_checks", "new-views")
    expected = {name: files[name + ".parquet"] for name in names}
    if any((directory / (name + ".parquet")).stat().st_size != spec["bytes"]
           or hashfile(directory / (name + ".parquet")) != spec["sha256"] for name, spec in expected.items()):
        raise ValueError("Notebook table inputs differ from the transport")
    size = sum(spec["bytes"] for spec in expected.values()) / (1 << 20)
    n = stats["models"] - stats["origins"]["stolar_2_0"]
    yield cell("about", f"""
        # Explore STOLAR {catalogue.VERSION}

        Search **{stats['objects']:,} museum records**, check who received credit for a design,
        and compare museum measurements with the printed labels. The last section shows the
        **{n} new reconstructions**.

        Run the cells in order. The first downloads {size:.1f} MiB of verified tables and views.
        No account or GPU is needed. Colab includes the required packages. In a local Jupyter
        environment install `pandas`, `pyarrow` and `Pillow` first.

        [Source data](https://github.com/lukketsvane/stolar-db/tree/{revision}/STOLAR/hub)
        · [Fields and coverage](https://github.com/lukketsvane/stolar-db/blob/{revision}/STOLAR/hub/REGISTRY.md)
        · [Rights and credits](https://github.com/lukketsvane/stolar-db/blob/{revision}/STOLAR/hub/TERMS.md)
    """)
    yield cell("read", f'''
        from hashlib import sha256
        from io import BytesIO
        from urllib.request import Request, urlopen

        import pandas as pd
        import pyarrow.parquet as pq
        from IPython.display import display
        from PIL import Image

        {fetch_code()}

        base = "https://raw.githubusercontent.com/lukketsvane/stolar-db/{revision}/STOLAR/hub/"
        files = {expected!r}

        def table(name):
            spec = files[name]
            request = Request(base + name + ".parquet", headers={{"User-Agent": "STOLAR/{catalogue.VERSION}"}})
            def fetch():
                with urlopen(request, timeout=120) as response:
                    return response.read(spec["bytes"] + 1)
            data = transfer(name, fetch)
            if len(data) != spec["bytes"] or sha256(data).hexdigest() != spec["sha256"]:
                raise ValueError("Check the download for " + name)
            return pq.read_table(BytesIO(data))

        objects = table("objects").to_pandas().set_index("id", verify_integrity=True)
        creators = table("creators").to_pandas()
        parts = table("measurements").to_pandas()
        checks = table("axis_checks").to_pandas()
        views = table("new-views").to_pylist()
        assert len(objects) == {stats['objects']} and objects.has_3d.sum() == {stats['models']}
        assert all(t.id.isin(objects.index).all() for t in (creators, parts, checks))
        print(f"{{len(objects):,}} museum records across {{objects.institution.nunique()}} institutions")
        print(f"{{objects.has_3d.sum():,}} models and {{objects.seat_height_cm.count():,}} documented seat heights")
    ''', code=True)
    yield cell("browse-intro", """
        ## Search the register

        The summary shows the catalogue batches and their coverage. To explore a batch, choose a
        source or enter a word, inventory number or ID. The initial search covers the Swedish additions.
        Try **björk** for birch or **1888_SKO** for a specific chair. Choose **All** to find **fauteuil**
        or **椅** across the collection. You can also select group titles or individual members of sets.
        Results include catalogue-only records unless you tick the model filter. The width limit
        is the overall width of the furniture. A measured seat height is a separate option.
    """)
    yield cell("coverage", '''
        coverage = objects.groupby("origin").agg(
            records=("title", "size"), institutions=("institution", "nunique"),
            models=("has_3d", "sum"), seat_heights=("seat_height_cm", "count")
        )
        assert coverage.records.sum() == len(objects)
        display(coverage.sort_values("records", ascending=False))
    ''', code=True)
    choices = ["New in 2.3", "All", "New in 2.2", *sorted(stats["sources"])]
    yield cell("search", '''
        from unicodedata import combining, normalize

        query = ""  # @param {type:"string"}
        source = "New in 2.3"  # @param SOURCE_LIST
        title_scope = "All"  # @param ["All", "member", "group", "unmarked"]
        maximum_width_cm = 210  # @param {type:"number"}
        models_only = False  # @param {type:"boolean"}
        measured_seats_only = False  # @param {type:"boolean"}
        exclude_flagged = True  # @param {type:"boolean"}

        def search_key(text):
            return "".join(c for c in normalize("NFKD", text.casefold()) if not combining(c))

        def find_objects(data, text, batch, width, need_model, need_seat, omit_flags, scope="All"):
            keep = data.width_cm.le(width)
            if scope != "All":
                keep &= data.title_scope.eq(scope)
            if batch == "New in 2.3":
                keep &= data.origin.eq("swedish_history_museums")
            elif batch == "New in 2.2":
                keep &= data.origin.isin(["joconde", "mplus", "science_museum_group"])
            elif batch != "All":
                keep &= data.museum.eq(batch)
            if need_model:
                keep &= data.has_3d
            if need_seat:
                keep &= data.seat_height_cm.notna()
            if omit_flags:
                keep &= data.dimension_status.isin(["reported", "axes_and_units_agree", "units_agree"])
            found = data.loc[keep]
            if text.strip() and len(found):
                needle = search_key(text.strip())
                fields = ["id", "title", "institution", "type_en", "type", "museum", "accession",
                          "source_id", "dating", "medium", "makers", "material_groups"]
                searchable = found.reset_index()[fields].astype(str).agg(" ".join, axis=1)
                found = found.loc[searchable.map(lambda s: needle in search_key(s)).to_numpy()]
            return found.sort_values(["width_cm", "height_cm"])

        results = find_objects(objects, query, source, maximum_width_cm, models_only,
                               measured_seats_only, exclude_flagged, title_scope)
        print(f"{len(results):,} matches. Showing up to 30, narrowest first.")
        if results.empty:
            print("Try All and clear a filter. The Swedish additions have catalogue records only.")
        else:
            display(results[["title", "institution", "accession", "dating", "width_cm", "height_cm",
                             "depth_cm", "seat_height_cm", "title_scope", "has_3d", "museum_url"]].head(30))
    '''.replace("SOURCE_LIST", json.dumps(choices)), code=True)
    yield cell("credits", """
        ## Find a designer across museums

        Change the name and rerun the next cell. Each row is a credit. A single object can
        have a designer, manufacturer and distributor. Look at the role and qualifier before
        combining matches. A name match alone cannot establish a shared identity.
    """)
    yield cell("find", '''
        name = "Wegner"  # @param {type:"string"}
        hits = creators[creators.name.str.contains(name, case=False, regex=False, na=False)]
        columns = ["title", "institution", "accession", "dating", "has_3d"]
        matches = hits.join(objects[columns], on="id", validate="many_to_one")
        print(len(hits), "credits across", matches.institution.nunique(), "institutions")
        display(matches[["id", "name", "role", "qualifier", *columns, "museum_url"]].head(35))
    ''', code=True)
    yield cell("seats", """
        ## Compare documented seat heights

        All lengths below are in centimetres. Unknown seat heights stay empty. Use the
        count alongside each median. This sample reflects what the museums measured.
        Each record has the same weight, including records for a pair or set.
    """)
    yield cell("summarize", '''
        groups = objects.groupby("type_en")["seat_height_cm"]
        heights = groups.agg(records="size", measured="count", median_cm="median")
        heights["coverage_pct"] = 100 * heights.measured / heights.records
        display(heights[heights.measured >= 5].sort_values("measured", ascending=False).round(1))
    ''', code=True)
    yield cell("record", '''
        object_id = "MOMA-1981"  # @param {type:"string"}
        item = objects.loc[object_id]
        print(item.title, "·", item.institution, "·", item.accession)
        print("Height × width × depth (cm)", item.height_cm, item.width_cm, item.depth_cm)
        print(item.measurement_text)
        print(item.museum_url)
        display(parts.loc[parts.id.eq(object_id), ["kind", "value_cm", "label"]])
        display(checks.loc[checks.id.eq(object_id),
                           ["axis", "inches_text", "converted_cm", "printed_cm", "catalogue_cm", "status"]])
    ''', code=True)
    yield cell("discrepancies", """
        ## Inspect measurement flags

        `converted_cm` converts the printed inches. `printed_cm` is the adjacent metric value.
        `catalogue_cm` records the value used by STOLAR. For example, the Met's named overall
        depth for `MET-1732` differs from the caption. The table also flags inferred axis labels
        and unusual axis order.
    """)
    yield cell("flags", f'''
        flagged = checks[checks.status.ne("consistent")]
        assert len(flagged) == {stats['flagged_axes']} and flagged.id.nunique() == {stats['flagged_dimensions']}
        display(flagged[["id", "axis", "inches_text", "converted_cm", "printed_cm",
                         "catalogue_cm", "status", "museum_url"]])
    ''', code=True)
    yield cell("model-info", f"""
        ## New reconstructions

        Each WebP strip shows front, side and back views of an estimated 3D model at its own scale.
        The separate PNG silhouettes in the full release show the front, side and top.
        Hidden details and thin supports can be inaccurate. Use the museum links for identification.
        The source image credits and terms apply separately. The `elevations` configuration
        in the full release contains these views for all {stats['models']:,} models.
    """)
    yield cell("gallery", f'''
        assert len(views) == {n}
        for row in views:
            assert objects.at[row["id"], "model_path"] == row["model_path"]
            image = row["views"]["bytes"]
            assert sha256(image).hexdigest() == row["views_sha256"]
            print(row["id"], "·", row["title"], "·", row["dating"])
            display(Image.open(BytesIO(image)))
            print(row["museum_url"])
            print("Source photograph", row["image_credit"], row["image_rights"])
    ''', code=True)


def write_one(directory, name, cells):
    cells = list(cells)
    for item in cells:
        if item["cell_type"] == "code":
            compile("".join(item["source"]), item["id"], "exec")
    kernel = dict(display_name="Python 3", language="python", name="python3")
    write_json(directory / name, dict(nbformat=4, nbformat_minor=5, metadata={"kernelspec": kernel}, cells=cells))


def write(directory, revision):
    maintainer = list(publish_cells(directory, revision))
    reader = list(explore_cells(directory, revision))
    write_one(directory, PUBLISH, maintainer)
    write_one(directory, EXPLORE, reader)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("revision", help="Full GitHub commit containing the transport files")
    args = parser.parse_args()
    write(args.directory, args.revision)


if __name__ == "__main__":
    main()
