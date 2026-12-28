"""Independently check exported STOLAR GLBs against catalogue measurements.

The decoder deliberately recognises the small, self-contained glTF profile
used by our exporter. Run the Khronos validator for general glTF compliance.
"""
import hashlib
import json
import struct

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from . import morphology
from .common import museum_attribution


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unpack(blob):
    """Read two length-delimited chunks without loading external resources."""
    require(len(blob) >= 28, "Short GLB")
    tag, version, total, width, name = struct.unpack_from("<4sIII4s", blob)
    require((tag, version, total) == (b"glTF", 2, len(blob)), "Invalid GLB header")
    require(name == b"JSON" and width % 4 == 0 and width + 28 <= len(blob), "Bad JSON chunk")
    doc = json.loads(blob[20:20 + width])
    size, binary = struct.unpack_from("<I4s", blob, 20 + width)
    require(binary == b"BIN\0" and size % 4 == 0 and size == len(blob) - width - 28, "Bad BIN chunk")
    require(doc["asset"]["version"] == "2.0", "Unexpected glTF version")
    require(doc["buffers"] == [{"byteLength": size}], "Expected one embedded buffer")
    require(not any(doc.get(key) for key in ("images", "textures", "animations", "skins", "extensionsRequired")),
            "Unexpected dependencies")
    require(doc["scene"] == 0 and doc["scenes"] == [{"nodes": [0]}], "Unexpected scene hierarchy")
    require(len(doc["nodes"]) == len(doc["meshes"]) == 1 and doc["nodes"][0].get("mesh") == 0,
            "Expected a single mesh")
    require(set(doc["nodes"][0]) <= {"name", "mesh"}, "Unexpected transform")
    require(len(doc["meshes"][0]["primitives"]) == 1, "Expected a single primitive")
    prim = doc["meshes"][0]["primitives"][0]
    require(prim.get("mode", 4) == 4, "Expected triangles")

    len_json = width

    def array(index, components, width, normalized=False):
        acc = doc["accessors"][index]
        require(acc["componentType"] == components and acc["type"] == {1: "SCALAR", 3: "VEC3", 4: "VEC4"}[width],
                "Unexpected accessor encoding")
        require(acc.get("normalized", False) == normalized and "sparse" not in acc, "Unexpected accessor form")
        view = doc["bufferViews"][acc["bufferView"]]
        dtype = np.dtype({5123: "<u2", 5126: "<f4"}[components])
        offset = view.get("byteOffset", 0)
        length = width * acc["count"] * dtype.itemsize
        require(view["buffer"] == 0 and view["byteLength"] == length and "byteStride" not in view,
                "Expected a packed buffer view")
        require(0 <= offset <= size - length and offset % 4 == 0 and acc.get("byteOffset", 0) == 0,
                "Bad buffer bounds")
        return np.frombuffer(blob, dtype=dtype, count=acc["count"] * width,
                             offset=28 + len_json + offset).reshape(-1, width)

    attrs = prim["attributes"]
    require(set(attrs) in ({"POSITION", "NORMAL"}, {"POSITION", "NORMAL", "COLOR_0"}), "Unexpected attributes")
    v = array(attrs["POSITION"], 5126, 3)
    n = array(attrs["NORMAL"], 5126, 3)
    f = array(prim["indices"], 5123, 1).reshape(-1, 3)
    color = array(attrs["COLOR_0"], 5123, 4, True) if "COLOR_0" in attrs else None
    require(len(f) > 0 and len(v) > 0 and f.max() < len(v), "Invalid triangle indices")
    require(v.shape == n.shape and np.isfinite(v).all() and np.isfinite(n).all(), "Invalid vectors")
    require(np.max(np.abs(np.linalg.norm(n, axis=1) - 1)) < 1e-4, "Normals are not unit vectors")
    if color is not None:
        require(len(color) == len(v) and (color[:, 3] == 65535).all(), "Bad vertex colours")
    accessor = doc["accessors"][attrs["POSITION"]]
    require((v.min(0) == accessor["min"]).all() and (v.max(0) == accessor["max"]).all(),
            "Advertised bounds disagree with vertices")
    return doc, v, n, f, color


def shape_hash(vertices):
    """Fingerprint unordered vertices in unit bounds, ignoring colour and metadata.

    This catches an identical mesh reused at a different scale. It does not
    establish whether different reconstructions depict the same furniture design.
    """
    normalized = (vertices - vertices.min(0)) / np.ptp(vertices, axis=0)
    points = np.rint(normalized * 100000).astype("<i4")
    return hashlib.sha256(points[np.lexsort(points.T)].tobytes()).hexdigest()


def surface_parts(n_vertices, faces, areas):
    """Measure connected shells after all repairs and float32 conversion.

    Two of a triangle's edges suffice to connect all three vertices. Each
    surface is weighted by its measured area, independent of mesh density.
    """
    a, b, c = faces.T
    graph = coo_matrix((np.ones(len(faces) * 2, dtype=np.uint8),
                        (np.tile(a, 2), np.concatenate([b, c]))), shape=(n_vertices,) * 2)
    count, labels = connected_components(graph.tocsr(), directed=False)
    weights = np.bincount(labels[a], weights=areas, minlength=count)
    require(weights.sum() > 0, "Empty mesh")
    return {"components": int(count),
            "largest_component_fraction": round(float(weights.max() / weights.sum()), 6)}


def inspect(blob, row, *, measure_shape=True):
    doc, v, _, faces, color = unpack(blob)
    extras = doc["asset"]["extras"]
    for field, expected in (
        ("id", row["id"]), ("title", row["title"]), ("accession", row["accession"]),
        ("museum", row["museum_url"]), ("image_credit", row["image_credit"]),
        ("image_terms", row["image_rights"]), ("units", "metres"), ("up", "+Y"),
    ):
        require(extras[field] == expected, f"Wrong embedded {field}")
    if credit := museum_attribution(row):
        require(extras.get("attribution") == credit and extras.get("source_photo") == row["image_url"],
                "Missing or incorrect artist, title or photographer")
    if "foot_adjustments" in extras:
        require(len(extras["foot_adjustments"]) == 4, "Incomplete foot adjustment")
        for x in (-1, 1):
            for z in (-1, 1):
                section = v[(v[:, 0] * x > 0) & (v[:, 2] * z > 0)]
                require(len(section) and abs(section[:, 1].min()) < 1e-6, "Raised foot after adjustment")
    if "model_method" in row:
        require(extras["method"] == row["model_method"], "Wrong embedded reconstruction method")
        require(extras.get("geometry_review") == row["geometry_note"], "Wrong embedded geometry review")
        require(extras.get("foot_adjustments", []) == row.get("foot_adjustments", []),
                "Wrong embedded foot adjustment")
        review = extras.get("reconstruction_review")
        if row["reconstruction_note"] is not None:
            expected = {
                "method": row["model_method"], "threshold": row["reconstruction_threshold"],
                "reason": row["reconstruction_note"], "image_sha256": row["image_sha256"],
                "source_mesh_sha256": row["source_mesh_sha256"],
                "reference": "archive" if row["archived_image_url"] else "museum",
            }
            require(review == expected, "Wrong embedded reconstruction review")
        else:
            require(review is None, "Undocumented replacement reconstruction")
    require(doc["nodes"][0].get("name") == row["id"], "Node name mismatch")
    require("AI reconstruction" in extras["description"], "Missing reconstruction declaration")
    target = np.array([row[k + "_cm"] for k in ("width", "height", "depth")], dtype=np.float64) / 100
    centre = target * [0.5, 0, 0.5]
    require(np.isfinite(target).all() and (target > 0).all(), "Bad catalogue measurements")
    require(np.allclose(v.min(0), -centre, atol=1e-6, rtol=0) and
            np.allclose(v.max(0), target - centre, atol=1e-6, rtol=0), "Scale or ground level mismatch")
    a, b, c = faces.T.astype(np.int64)
    require(((a != b) & (b != c) & (a != c)).all(), "Degenerate indices")
    require(np.bincount(faces.ravel(), minlength=len(v)).min() > 0, "Unused vertex")
    # An oriented closed edge must occur once in each direction.
    x, y = np.concatenate([a, b, c]), np.concatenate([b, c, a])
    direct = np.sort(x * len(v) + y)
    require(np.all(np.diff(direct) > 0) and np.array_equal(direct, np.sort(y * len(v) + x)),
            "Open, nonmanifold or inconsistently wound edges")
    pos = v.astype(np.float64)
    normal = np.cross(pos[b] - pos[a], pos[c] - pos[a])
    areas = np.linalg.norm(normal, axis=1) / 2
    volume = float(np.einsum("ij,ij->", pos[a], normal) / 6)
    require(0 < volume < np.prod(target), "Impossible enclosed volume")
    return {
        "sha256": hashlib.sha256(blob).hexdigest(),
        "bytes": len(blob),
        "shape_sha256": shape_hash(pos),
        "method": extras["method"],
        "vertices": len(v),
        "triangles": len(faces),
        "vertex_colors": color is not None,
        "solid_fraction": round(float(volume / np.prod(target)), 6),
        "surface_area_m2": round(float(areas.sum()), 6),
        **surface_parts(len(v), faces, areas),
        **(morphology.measure(pos, faces, normal, areas, volume) if measure_shape else {}),
        "zero_area_triangles": int((areas == 0).sum()),
        "open_edges": 0,
        "nonmanifold_edges": 0,
    }
