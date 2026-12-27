"""Generate Colab and Jupyter examples pinned to the verified release tools."""

from pathlib import Path
from textwrap import dedent

from .common import hashfile
from .inputs import write_json
from .schema import REPOSITORY, TAG, VERSION

COLAB = f"https://colab.research.google.com/github/lukketsvane/stolar-db/blob/{TAG}/STOLAR/v2/"
EXPLORE = "Explore.ipynb"
PUBLISH = "Publish.ipynb"


def cell(key, text, *, code=False):
    source = dedent(text).strip().splitlines(keepends=True)
    record = dict(id=key, metadata={}, source=source, cell_type="code" if code else "markdown")
    if code:
        record.update(execution_count=None, outputs=[])
    return record


def setup(kit):
    """Trust the checksummed tools ZIP, which includes the archive index."""
    return cell("download-tools", f'''
        import hashlib, io, json, os, subprocess, sys, tempfile
        from pathlib import Path
        from urllib.request import Request, urlopen
        from zipfile import ZipFile

        url = "{REPOSITORY}/releases/download/{TAG}/{kit.name}"
        with urlopen(Request(url, headers={{"User-Agent": "stolar/{VERSION}"}}), timeout=120) as response:
            payload = response.read({kit.stat().st_size + 1})
        if hashlib.sha256(payload).hexdigest() != "{hashfile(kit)}":
            raise ValueError("The STOLAR download tools do not match this release.")

        work = Path(tempfile.mkdtemp(prefix="stolar-"))
        client = work / "tools"
        chairs = work / "chairs"
        with ZipFile(io.BytesIO(payload)) as package:
            package.extractall(client)

        def fetch(*options):
            subprocess.run([sys.executable, "-E", "-S", "-m", "katalog.download", chairs, *options],
                           cwd=client, check=True)

        print("Working folder", work)
    ''', code=True)


def explore(example):
    yield cell("begin", f'''
        # Explore STOLAR {VERSION}

        Start with one chair. This notebook downloads the complete catalogue plus the full GLB
        and preview for your chosen ID. No account or GPU is needed. Run the cells in order.
        The downloader verifies the archive and each file before you use it.
    ''')
    yield cell("choose", f'''
        chair_id = {example!r}  # Replace with another catalogue ID and rerun from this cell.
        fetch("--id", chair_id)
        with (chairs / "catalogue.jsonl").open(encoding="utf-8") as records:
            catalogue = {{r["id"]: r for r in map(json.loads, records)}}
        item = catalogue[chair_id]
        print(len(catalogue), "catalogue entries")
        print(item["title"], "·", item["institution"], "·", item["accession"])
        print(item["dating"], "·", item["medium"])
        print("Height × width × depth in cm", item["height_cm"], item["width_cm"], item["depth_cm"])
        print(item["museum_url"])
    ''', code=True)
    yield cell("view", '''
        import base64
        from IPython.display import HTML, display

        preview = base64.b64encode((chairs / item["preview_path"]).read_bytes()).decode("ascii")
        display(HTML(f'<img src="data:image/webp;base64,{preview}" width="320" alt="STOLAR model preview">'))
        model = chairs / item["model_path"]
        print("Model file", model)
        print("Method", item["model_method"])
        print("Estimated frame repairs", len(item["frame_repairs"]))
        print("Image credit", item["image_credit"], item["image_rights"])
    ''', code=True)
    yield cell("compare", '''
        ## Find the closest shapes

        These matches compare approximate digital forms. They do not establish shared provenance
        or authorship. The preview shows a reconstruction, and the dimensions come from the museum.
        Check the object page and the terms in `chairs/TERMS.md` before reuse.
    ''')
    yield cell("neighbors", '''
        import sqlite3
        from contextlib import closing

        query = """
        SELECT c.id, c.title, c.museum, round(s.distance, 4)
        FROM shape_neighbors AS s JOIN chairs AS c ON c.id = s.target_id
        WHERE s.chair_id = ? ORDER BY s.position
        """
        with closing(sqlite3.connect((chairs / "stolar.sqlite").as_uri() + "?mode=ro", uri=True)) as db:
            matches = db.execute(query, (chair_id,)).fetchall()
        for match in matches:
            print(*match, sep=" · ")
    ''', code=True)
    yield cell("angles", '''
        ## Compare the front, side and back

        With PyArrow installed, the next cell shows the selected chair and its closest shapes.
        The three views use the same scale within each row. Check the measurements to compare
        sizes between rows. The neutral finish lets you compare form across different materials.
        The images come from the catalogue download, so there is no need to fetch more models.
    ''')
    yield cell("elevations", '''
        from html import escape

        try:
            import pyarrow.parquet as pq
        except ImportError:
            print("Install pyarrow and run this cell again to see the three views.")
        else:
            keys = [chair_id, *(row[0] for row in matches)]
            table = pq.read_table(chairs / "views/train-00000-of-00001.parquet",
                                  columns=["id", "views", "views_sha256", "model_sha256"],
                                  filters=[("id", "in", keys)])
            angles = {r["id"]: r for r in table.to_pylist()}
            cards = []
            for key in keys:
                record = catalogue[key]
                entry = angles[key]
                blob = entry["views"]["bytes"]
                if (entry["model_sha256"] != record["model_sha256"]
                        or hashlib.sha256(blob).hexdigest() != entry["views_sha256"]):
                    raise ValueError("Mismatched views for " + key)
                label = escape(f'{key} · {record["title"]} · {record["institution"]}')
                size = " × ".join(str(record[k + "_cm"]) for k in ("height", "width", "depth"))
                source = base64.b64encode(blob).decode("ascii")
                cards.append(f'<figure style="max-width:672px;margin:0 0 24px">'
                             f'<figcaption><b>{label}</b><br>H × W × D in cm &nbsp; {size}</figcaption>'
                             f'<img src="data:image/webp;base64,{source}" width="672" '
                             'style="width:100%;height:auto" alt="Front, side and back projections"></figure>')
            display(HTML("".join(cards)))
    ''', code=True)
    yield cell("masks", '''
        ## Overlay two chairs at the same physical scale

        Compare your chair in red with its closest shape in blue. Change `other_id` to any
        catalogue ID. The three panels show the front, the side and the view from above.
        The floor lines up in the first two panels. The third aligns the centres of the
        bounding boxes. All panels share one scale.

        The table above the images gives the area of each silhouette. Parts that overlap in
        a view count once. These areas describe the model and depend on the viewing direction.
    ''')
    yield cell("overlay", '''
        other_id = matches[0][0]

        try:
            from PIL import Image
            import pyarrow.parquet as pq
        except ImportError:
            print("Install Pillow and pyarrow to use the overlay.")
        else:
            from io import BytesIO

            pair = [chair_id, other_id]
            source = pq.read_table(chairs / "views/train-00000-of-00001.parquet",
                                   columns=["id", "silhouettes", "silhouettes_sha256", "model_sha256"],
                                   filters=[("id", "in", pair)])
            masks = {row["id"]: row for row in source.to_pylist()}
            longest = max(catalogue[k][d + "_cm"] for k in pair for d in ("width", "height", "depth"))
            px_per_cm = 296 / longest
            overlay = Image.new("RGB", (960, 320), "#f7f6f2")
            print("ID · front, side, top in cm²")
            for key, tone in zip(pair, ("#c94720", "#166887")):
                r, result = catalogue[key], masks[key]
                data = result["silhouettes"]["bytes"]
                if (hashlib.sha256(data).hexdigest() != result["silhouettes_sha256"]
                        or r["model_sha256"] != result["model_sha256"]):
                    raise ValueError("Wrong silhouette for " + key)
                png = Image.open(BytesIO(data)).convert("L")
                mm = r["projection_pixel_mm"]
                n = round(320 * mm * px_per_cm / 10)
                areas = []
                for i, direction in enumerate(("front", "side", "top")):
                    tile = png.crop((320 * i, 0, 320 * (i + 1), 320))
                    area = tile.histogram()[255] * mm ** 2 / 100
                    assert round(area, 5) == r[direction + "_projection_cm2"]
                    areas.append(round(area, 1))
                    centre = 160 if i == 2 else 308 - px_per_cm * r["height_cm"] / 2
                    alpha = tile.resize((n, n), Image.Resampling.BILINEAR).point(lambda p: p * .62)
                    x, y = i * 320 + (320 - n) // 2, round(centre - n / 2)
                    overlay.paste(Image.new("RGB", (n, n), tone), (x, y), alpha)
                print(key, *areas, sep=" · ")
            display(overlay)
    ''', code=True)
    yield cell("more", '''
        # Remove the leading # from one line to download more files into the same folder.
        # fetch("--id", *(row[0] for row in matches))
        # fetch("--museum", item["museum"])
        # fetch()  # All models and previews. Allow several GiB of free disk space.
    ''', code=True)


def publish(count):
    yield cell("begin", f'''
        # Publish STOLAR {VERSION} to Hugging Face

        For the collection maintainer. Use a private session with several GiB of free disk space.
        The notebook downloads and verifies all {count:,} records, previews and GLBs from the
        [GitHub release]({REPOSITORY}/releases/tag/{TAG}). This works on a CPU.
        Keep the session open until verification finishes. The first two code cells only read public data.
    ''')
    yield cell("check-files", f'''
        fetch()
        print("Verified {count:,} entries with models and previews")
        print((chairs / "TERMS.md").read_text(encoding="utf-8"))
    ''', code=True)
    yield cell("account", '''
        ## Upload with your personal account

        Leave `action` empty to stop after local verification. Set it to `stage` for a private
        dataset or `public` to publish after remote verification. Reuse the same dataset name
        to resume. The uploader stops if it finds an unrelated dataset at that name.

        Run the cell and use the hidden prompt for a Hugging Face token with write access.
        Keep the token out of the notebook and its outputs. The prompt passes it only to the
        upload process. Restart the runtime when you finish.
    ''')
    yield cell("send", '''
        action = ""  # "stage" or "public"
        dataset_name = "stolar-db"
        if action:
            if action not in ("stage", "public"):
                raise ValueError("Choose stage or public.")
            from getpass import getpass
            packages = work / "hub-packages"
            subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                            "--quiet", "--no-input", "--target", packages, "--upgrade",
                            "huggingface-hub==0.36.2"], check=True)

            def upload():
                token = getpass("Hugging Face write token (hidden) ").strip()
                if not token:
                    raise ValueError("No token provided.")
                env = dict(os.environ, HF_TOKEN=token, HF_HOME=str(work / "hub-cache"),
                           PYTHONPATH=str(packages), HF_ENDPOINT="https://huggingface.co")
                subprocess.run([sys.executable, "-S", "-u", "-m", "katalog.publish", chairs,
                                "--name", dataset_name, "--" + action], cwd=client, env=env, check=True)

            upload()
        else:
            print("Local verification only. No upload requested.")
    ''', code=True)


def write(web: Path, kit: Path, rows):
    example = next((r["id"] for r in rows if r["id"] == "O120564"), rows[0]["id"])
    bootstrap = setup(kit)
    for name, cells in ((EXPLORE, explore(example)), (PUBLISH, publish(len(rows)))):
        intro = next(cells)
        kernel = dict(display_name="Python 3", language="python", name="python3")
        write_json(web / name, dict(nbformat=4, nbformat_minor=5, metadata={"kernelspec": kernel},
                                    cells=[intro, bootstrap, *cells]))
