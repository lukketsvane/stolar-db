"""CPU TripoSR inference with adaptive marching cubes and a resumable work queue."""

import argparse
import fcntl
import io
import math
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from time import monotonic
from unittest.mock import patch

import numpy as np
from PIL import Image
from scipy.ndimage import maximum_filter, minimum_filter
from skimage.measure import marching_cubes
import torch
import trimesh
from omegaconf import OmegaConf

from .common import by_id, digest, hashfile, read_rows, safe_id
from .fetch import WEIGHTS
from .provenance import DEFAULT_THRESHOLD, archived_mesh, reviews, threshold, validate_review

TRIPOSR = "107cefdc244c39106fa830359024f6a2f1c78871"


def cpu_sources(cache, source):
    """Copy the pinned MIT implementation without its unused GPU-only imports."""
    # Export the immutable tree. Uncommitted edits in the checkout cannot
    # silently change a reconstruction or be loaded as Python modules.
    archive = subprocess.check_output(["git", "-C", str(source), "archive", "--format=tar",
                                       TRIPOSR, "--", "tsr", "LICENSE"])
    (cache / "runtime").mkdir(exist_ok=True)
    dest = Path(tempfile.mkdtemp(dir=cache / "runtime", prefix="tsr-"))
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as files:
        files.extractall(dest, filter="data")
    package = dest / "tsr"
    replacements = [
        ("utils.py", "import rembg", "# Segmentation runs in katalog.foreground."),
        ("models/isosurface.py", "from torchmcubes import marching_cubes", "marching_cubes = None"),
    ]
    for file, old, new in replacements:
        path = package / file
        contents = path.read_text(encoding="utf-8")
        if contents.count(old) != 1:
            raise ValueError("Unexpected TripoSR sources: " + file)
        path.write_text(contents.replace(old, new), encoding="utf-8")
    sys.path.insert(0, str(dest.resolve()))


def load_model(cache, source, threads):
    torch.set_num_threads(threads)
    torch.set_num_interop_threads(1)
    weights = cache / "weights"
    for filename in ("model.ckpt", "config.yaml", "dino.json"):
        if hashfile(weights / filename) != WEIGHTS[filename][1]:
            raise ValueError("Unverified model input: " + filename)
    cpu_sources(cache, source)
    from tsr.system import TSR
    from tsr.models.tokenizers import image as tokenizer
    config = OmegaConf.load(weights / "config.yaml")
    OmegaConf.resolve(config)
    # Only a ViT configuration is read. Model state comes from the checked checkpoint.
    with patch.object(tokenizer, "hf_hub_download", return_value=str(weights / "dino.json")):
        tsr = TSR(config)
    ckpt = torch.load(weights / "model.ckpt", map_location="cpu", weights_only=True, mmap=True)
    tsr.load_state_dict(ckpt, strict=True)
    return tsr.eval()


def field(tsr, scene, points, *, color=False):
    """Evaluate the decoder in memory-bounded batches on the three feature planes."""
    scene = scene.float().contiguous()
    chunks = []
    for part in torch.from_numpy(points).split(32768):
        uv = part / .87
        coords = torch.stack([uv[:, :2], uv[:, ::2], uv[:, 1:3]])[:, None, :, :]
        sampled = torch.nn.functional.grid_sample(scene, coords, align_corners=False, mode="bilinear")
        features = sampled.squeeze(2).flatten(0, 1).T.contiguous()
        values = tsr.decoder.layers(features)
        if color:
            chunks.append(torch.sigmoid(values[:, 1:4]).numpy())
        else:
            chunks.append(values[:, 0].numpy() - 1)
    return np.concatenate(chunks)


def surface(tsr, scene, *, steps=256, threshold=DEFAULT_THRESHOLD, extent=.78, level0=64):
    """Evaluate log density near crossings at 64, 128 and 256 samples per side."""
    if steps not in (level0, level0 * 2, level0 * 4, level0 * 8):
        raise ValueError("Resolution must be a power-of-two multiple of the starting grid")
    resolution = level0
    axis = np.linspace(-extent, extent, resolution + 1, dtype="float32")
    grid = np.stack(np.meshgrid(axis, axis, axis, indexing="ij"), axis=-1).reshape(-1, 3)
    volume = field(tsr, scene, grid).reshape([resolution + 1] * 3)
    while resolution < steps:
        resolution *= 2
        near = ((maximum_filter(volume, 3) > math.log(threshold) - 1.4)
                & (minimum_filter(volume, 3) < math.log(threshold) + .9))

        def upsample(data):
            return data.repeat(2, axis=0).repeat(2, axis=1).repeat(2, axis=2)[:-1, :-1, :-1]

        grown = upsample(near)
        grown[::2, ::2, ::2] = False
        volume = upsample(volume).copy()
        ix = np.nonzero(grown)
        points = np.stack(ix, axis=-1).astype("float32") * (2 * extent / resolution) - extent
        volume[ix] = field(tsr, scene, points)
    verts, faces, _, _ = marching_cubes(volume, level=math.log(threshold),
                                        gradient_direction="ascent", allow_degenerate=False)
    verts = verts * (2 * extent / resolution) - extent
    colors = field(tsr, scene, verts.copy(), color=True)
    mesh = trimesh.Trimesh(vertices=verts[:, [1, 2, 0]], faces=faces, vertex_colors=colors, process=False)
    if mesh.volume < 0:
        mesh.invert()
    return mesh


def reconstruct(cache, model, key, *, force=False, review=None):
    safe_id(key)
    dst = cache / "rawmesh" / (key + ".glb")
    with (cache / "lock" / key).open("a") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "in progress"
        if not force and dst.is_file() and (review is None or hashfile(dst) == review["source_mesh_sha256"]):
            return "present"
        with Image.open(cache / "inputs" / (key + ".png")) as prepared:
            if prepared.size != (512, 512):
                raise ValueError("Unexpected input size")
            image = prepared.convert("RGB")
        with torch.inference_mode():
            code = model([image], device="cpu")
            mesh = surface(model, code[0], threshold=threshold(review))
        blob = mesh.export(file_type="glb")
        if review is not None and digest(blob) != review["source_mesh_sha256"]:
            raise ValueError("New raw mesh differs from reviewed version. Check photo, CPU and dependency versions.")
        tmp = dst.with_suffix(".partial")
        tmp.write_bytes(blob)
        tmp.replace(dst)
    return f"{len(mesh.faces)} triangles"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--source", type=Path)
    p.add_argument("--input", type=Path)
    p.add_argument("--ids", nargs="+")
    p.add_argument("--threads", type=int, default=1)
    p.add_argument("--force", action="store_true")
    args = p.parse_args()
    cache = args.cache
    for label in ("rawmesh", "lock"):
        (cache / label).mkdir(exist_ok=True, parents=True)
    rows = by_id(read_rows(args.input or cache / "working.jsonl"))
    reconstructions = reviews()
    selected = [k for k in (args.ids or rows) if not archived_mesh(rows[k], reconstructions.get(k))]
    if not selected:
        return
    tsr = load_model(cache, args.source or cache / "TripoSR", args.threads)
    errors = []
    for index, key in enumerate(selected, 1):
        if (cache / "pause").exists():
            print("Paused")
            return
        started = monotonic()
        try:
            review = reconstructions.get(key)
            validate_review(rows[key], review)
            state = reconstruct(cache, tsr, key, force=args.force, review=review)
            if state != "present":
                print(index, key, state, f"{monotonic() - started:.1f} s", flush=True)
        except (ValueError, OSError, RuntimeError) as e:
            print(key, str(e), flush=True)
            errors.append(key)
    if errors:
        raise SystemExit(f"Failed objects: {errors}")


if __name__ == "__main__":
    main()
