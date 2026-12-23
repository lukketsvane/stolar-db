"""Compare released geometry without using maker, dates, photos or museum names.

Run python -m katalog.similarity DATASET to recompute all neighbours from a
complete downloaded release. Only pilot builds reuse cached descriptors.
"""

import argparse
from pathlib import Path

import numpy as np

from .common import digest, read_rows, safe_id
from .inspect_glb import unpack

LIMIT = 6
ROWS, BINS = 16, 8
LENGTH = ROWS * BINS * 4 + 3


def profile(values, offsets, weights):
    """Smooth an area histogram with a mass-preserving [1, 2, 1] kernel."""
    bins = np.minimum((values * BINS).astype(np.intp), BINS - 1)
    grid = np.bincount(offsets + bins, weights=weights, minlength=ROWS * BINS).reshape(ROWS, BINS)
    padded = np.pad(grid, 1, mode="edge")
    vertical = padded[2:] + 2 * padded[1:-1] + padded[:-2]
    blurred = vertical[:, 2:] + 2 * vertical[:, 1:-1] + vertical[:, :-2]
    return np.sqrt(blurred.ravel() / 16)


def descriptor(vertices, faces):
    """Describe a Y-up mesh in metres. Area weights reduce the effect of tessellation."""
    v = np.asarray(vertices, dtype=np.float64)
    low = v.min(axis=0)
    size = v.max(axis=0) - low
    if not np.isfinite(size).all() or np.any(size <= 0) or not len(faces):
        raise ValueError("Degenerate model bounds")
    width, height, depth = size
    a, b, c = (v[i] for i in faces.T)
    normals = np.cross(b - a, c - a)
    area = np.sqrt(np.einsum("ij,ij->i", normals, normals))
    if not np.isfinite(area).all() or np.any(area <= 0):
        raise ValueError("Degenerate triangle")
    weights = area / area.sum()
    centres = ((a + b + c) / 3 - low) / size
    x, y, z = np.clip(centres, 0, 1).T
    x, z = np.abs(x * 2 - 1), np.abs(z * 2 - 1)
    radius = np.sqrt(((x * width) ** 2 + (z * depth) ** 2) / (width ** 2 + depth ** 2))
    up = np.abs(normals[:, 1]) / area
    offsets = np.minimum((y * ROWS).astype(np.intp), ROWS - 1) * BINS
    fields = [(x, .2), (z, .2), (radius, .4), (up, .2)]
    features = [profile(values, offsets, weights) * np.sqrt(k) for values, k in fields]
    features.append(np.log([width / height, depth / height, height]) * [.35, .35, .2])
    return np.concatenate(features).astype("<f4")


def feature(path, sha, directory=None):
    if directory:
        saved = directory / (safe_id(sha) + ".bin")
        if saved.is_file():
            payload = saved.read_bytes()
            if len(payload) == 4 * LENGTH + 64 and payload[:64] == digest(payload[64:]).encode():
                return np.frombuffer(payload[64:], dtype="<f4")
    data = path.read_bytes()
    if digest(data) != sha:
        raise ValueError("Cannot index changed mesh: " + str(path))
    _, vertices, _, faces, _ = unpack(data)
    vector = descriptor(vertices, faces)
    if directory:
        content = vector.tobytes()
        saved.write_bytes(digest(content).encode() + content)
    return vector


def nearest(features, groups):
    """Rank in blocks. Ties after rounding go to the lexicographically first ID."""
    keys = sorted(features)
    if not keys:
        return {}
    vectors = np.stack([features[key] for key in keys]).astype(np.float64)
    if not np.isfinite(vectors).all():
        raise ValueError("Non-finite shape descriptor")
    squared = np.einsum("ij,ij->i", vectors, vectors)
    result = {}
    for start in range(0, len(keys), 128):
        subset = slice(start, start + 128)
        # Avoid constructing a full N by N distance matrix or an N by N by D tensor.
        d2 = squared[None, :] + squared[subset, None] - 2 * (vectors[subset] @ vectors.T)
        distances = np.sqrt(np.maximum(d2, 0)).round(6)
        for i, order in enumerate(np.argsort(distances, axis=1, kind="stable")):
            key = keys[start + i]
            seen = {groups[key]}
            result[key] = matches = []
            for j in order:
                target = keys[j]
                if groups[target] in seen:
                    continue
                seen.add(groups[target])
                matches.append({"target_id": target, "distance": float(distances[i, j])})
                if len(matches) == LIMIT:
                    break
    return result


def compute(rows, root, *, pilot=False, released=False):
    """Use full-resolution models. The release path is derived from safe identifiers."""
    directory = root / "form-v1" if pilot and not released else None
    if directory:
        directory.mkdir(exist_ok=True)
    features, groups = {}, {}
    for row in rows:
        key = safe_id(row["id"])
        base = root / "models"
        if released:
            base = base / safe_id(row["museum"])
        features[key] = feature(base / (key + ".glb"), row["model_sha256"], directory)
        groups[key] = row["photo_group_id"]
    return nearest(features, groups)


def validate(rows):
    groups = {row["id"]: row["photo_group_id"] for row in rows}
    count = min(LIMIT, len(set(groups.values())) - 1)
    visited = {}
    for row in rows:
        key = row["id"]
        seen = {groups[key]}
        ordered = []
        for entry in row["shape_neighbors"]:
            target, distance = entry["target_id"], entry["distance"]
            if target not in groups or groups[target] in seen:
                raise ValueError(f"Missing or repeated shape group: {key} -> {target}")
            if (not np.isfinite(distance) or distance < 0 or distance != round(distance, 6)
                    or visited.get((target, key), distance) != distance):
                raise ValueError(f"Inconsistent shape distance: {key} -> {target}")
            visited[key, target] = distance
            seen.add(groups[target])
            ordered.append((distance, target))
        if len(ordered) != count or ordered != sorted(ordered):
            raise ValueError("Incorrect number or order of shape neighbours: " + key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    args = parser.parse_args()
    rows = list(read_rows(args.dataset / "catalogue.jsonl"))
    if not rows or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Expected distinct object IDs")
    validate(rows)
    index = compute(rows, args.dataset, released=True)
    for row in rows:
        if row["shape_neighbors"] != index[row["id"]]:
            raise ValueError("Shape neighbour mismatch for " + row["id"])
    print(f"Verified shape neighbours from {len(rows)} models")


if __name__ == "__main__":
    main()
