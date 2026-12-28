"""Build a maintainer notebook pinned to a reviewed GitHub commit."""

import argparse
import re
from pathlib import Path

from ..common import hashfile
from ..inputs import read_json, write_json
from ..notebooks import cell
from . import catalogue, package, restore

PUBLISH = "Publish.ipynb"
HUB_VERSION = "2.8.0"


def publish_cells(directory, revision):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Use a full GitHub commit identifier")
    stats = read_json(directory / "release.json")
    manifest = read_json(directory / package.TRANSPORT)
    names = (package.CLIENT, restore.ARCHIVE, restore.ASSETS)
    files = {name: manifest["files"][name] for name in names}
    if (stats["version"] != catalogue.VERSION or manifest["version"] != catalogue.VERSION
            or any(hashfile(directory / name) != d["sha256"] for name, d in files.items())):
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
            with urlopen(request, timeout=180) as response:
                data = response.read(spec["bytes"] + 1)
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


def write(directory, revision):
    cells = list(publish_cells(directory, revision))
    for item in cells:
        if item["cell_type"] == "code":
            compile("".join(item["source"]), item["id"], "exec")
    kernel = dict(display_name="Python 3", language="python", name="python3")
    write_json(directory / PUBLISH, dict(nbformat=4, nbformat_minor=5, metadata={"kernelspec": kernel}, cells=cells))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("revision", help="Full GitHub commit containing the transport files")
    args = parser.parse_args()
    write(args.directory, args.revision)


if __name__ == "__main__":
    main()
