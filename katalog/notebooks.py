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
