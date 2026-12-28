"""Prepare compact, metre-scale meshes for display. No synthetic fallback shapes."""

import io
import json
import math
import struct

import fast_simplification
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import trimesh

from .common import digest, dumps, museum_attribution
from .provenance import foot_adjustments, foot_dimensions, foot_fit
from .schema import FRAME_REPAIRS


def decode(blob):
    if blob[:8] != b"glTF\x02\0\0\0" or len(blob) != struct.unpack_from("<I", blob, 8)[0]:
        raise ValueError("Not a complete binary glTF 2.0 model")
    size, chunk = struct.unpack_from("<I4s", blob, 12)
    if chunk != b"JSON":
        raise ValueError("Missing JSON chunk")
    doc = json.loads(blob[20:20 + size])
    if any("uri" in ref for key in ("buffers", "images") for ref in doc.get(key, [])):
        raise ValueError("External file references are not accepted")
    mesh = trimesh.load(io.BytesIO(blob), file_type="glb", process=False, force="mesh")
    v = np.asarray(mesh.vertices, dtype=float)
    f = np.asarray(mesh.faces, dtype=np.int32)
    if not len(f) or not len(v) or not np.isfinite(v).all() or f.min() < 0 or f.max() >= len(v):
        raise ValueError("Mesh has invalid coordinates or indices")
    colors = np.asarray(mesh.visual.vertex_colors)[:, :3] if mesh.visual.kind == "vertex" else None
    return v, f, colors


def regions(v, f):
    """Identify surfaces connected by the vertex indices of their triangles."""
    a, b, c = f.T
    graph = coo_matrix((np.ones(2 * len(f), dtype=np.uint8),
                        (np.tile(a, 2), np.concatenate([b, c]))), shape=(len(v),) * 2)
    return connected_components(graph.tocsr(), directed=False)


def reduce_mesh(v, f, colors, target=32000, *, main_only=False):
    """Decimate in native coordinates. Drop minute disconnected islands."""
    original = v
    if len(f) > target:
        v, f = fast_simplification.simplify(v, f, target_count=target, agg=7)
    sides = v[f[:, 1:]] - v[f[:, :1]]
    face_areas = np.linalg.norm(np.cross(sides[:, 0], sides[:, 1]), axis=1)
    # Keep even the tiny closing triangles until the manifold pass. Dropping
    # one beforehand could make the edge graph of a closed surface open.
    count, labels = regions(v, f)
    face_labels = labels[f[:, 0]]
    weights = np.bincount(face_labels, weights=face_areas, minlength=count)
    keep = weights >= weights.sum() * .001
    if main_only:
        if weights.max() < weights.sum() * .92 or int(keep.sum()) < 2:
            raise ValueError("Expected a small, separate secondary surface")
        keep = np.arange(count) == weights.argmax()
    if not keep.any():
        raise ValueError("No substantial surface")
    mask = keep[face_labels]
    ids, indices = np.unique(f[mask].ravel(), return_inverse=True)
    v, f = v[ids], indices.reshape(-1, 3)
    if colors is not None:
        if len(original) == len(v) and np.array_equal(original, v):
            colors = colors.copy()
        else:
            distance, ix = cKDTree(original).query(v, k=3)
            w = 1 / (distance + 1e-7)
            colors = np.average(colors[ix], weights=np.repeat(w[:, :, None], 3, axis=2), axis=1)
    return v, f, colors, {
        "components": int(keep.sum()),
        "largest_component_fraction": round(float(weights.max() / weights[keep].sum()), 5),
        "discarded_area_fraction": round(float(weights[~keep].sum() / weights.sum()), 6),
    }


def repair(v, f, colors):
    """Split coincident edges introduced by decimation, keeping the same surface."""
    import manifold3d as ma

    mesh = ma.Mesh(vert_properties=np.array(v, dtype=np.float32),
                   tri_verts=np.array(f, dtype=np.uint32))
    try:
        compact = ma.Manifold(mesh)
    except ma.ManifoldError:
        compact = ma.Manifold(mesh.merge())
    if compact.num_vert() == 0:
        raise ValueError("Unable to reconstruct a closed surface")
    fixed = compact.to_mesh()
    coords = np.array(fixed.vert_properties[:, :3], dtype=float)
    if colors is not None:
        colors = colors[cKDTree(v).query(coords)[1]]
    return coords, np.array(fixed.tri_verts, dtype=np.int32), colors


def preserve_wires(v, f, colors):
    """Preserve narrow connections in reviewed wire meshes before decimation."""
    import manifold3d as ma

    source = ma.Manifold(ma.Mesh(vert_properties=np.ascontiguousarray(v, dtype=np.float32),
                                 tri_verts=np.ascontiguousarray(f, dtype=np.uint32)))
    if source.is_empty():
        raise ValueError("Wire-preserving simplification needs a closed input")
    mesh = source.simplify(.0012).to_mesh()
    points = np.array(mesh.vert_properties[:, :3], dtype=np.float64)
    rgb = colors[cKDTree(v).query(points)[1]] if colors is not None else None
    return points, np.array(mesh.tri_verts, dtype=np.int32), rgb


def trim_residue(v, f, colors):
    """Discard minute isolated shells created by splitting coincident edges.

    Do this only when all six bounds are identical, no removed shell accounts
    for 0.1% of surface area and the combined loss stays below 0.3% of area
    and 0.1% of volume. A larger change warrants an individual review.
    """
    a, b, c = f.T
    count, labels = regions(v, f)
    if count == 1:
        return v, f, colors, {}
    # Evaluate the coordinates the reader will see, including float32 rounding.
    p = v.astype(np.float32).astype(np.float64)
    cross = np.cross(p[b] - p[a], p[c] - p[a])
    weights = np.bincount(labels[a], weights=np.linalg.norm(cross, axis=1), minlength=count)
    remove = weights < .001 * weights.sum()
    if not remove.any() or weights[remove].sum() >= .003 * weights.sum():
        return v, f, colors, {}
    volume = np.bincount(labels[a], weights=np.einsum("ij,ij->i", p[a], cross), minlength=count)
    if np.abs(volume[remove]).sum() >= .001 * abs(volume.sum()):
        return v, f, colors, {}
    keep = ~remove[labels]
    if not (np.array_equal(p[keep].min(0), p.min(0)) and np.array_equal(p[keep].max(0), p.max(0))):
        return v, f, colors, {}
    indices = np.cumsum(keep, dtype=np.int32) - 1
    return (v[keep], indices[f[keep[a]]], colors[keep] if colors is not None else None,
            {"removed_small_shells": int(remove.sum()),
             "removed_shell_area_fraction": round(float(weights[remove].sum() / weights.sum()), 7)})


def retain_body(v, f, colors, mode):
    """Apply a reviewed cleanup to shells separated during the final repair.

    A sealed internal cavity is invisible in an exterior model. Test the
    entire solid against the exterior, since matching bounding boxes alone
    tells us nothing about the open space between legs. Detached remnants
    use a separate, small area and volume allowance.
    """
    import manifold3d as ma

    p = v.astype(np.float32)
    a, b, c = f.T
    count, labels = regions(v, f)
    if count < 2:
        raise ValueError("No separate shells to review")
    points = p.astype(np.float64)
    cross = np.cross(points[b] - points[a], points[c] - points[a])
    area = np.bincount(labels[a], weights=np.linalg.norm(cross, axis=1), minlength=count)
    volume = np.bincount(labels[a], weights=np.einsum("ij,ij->i", points[a], cross), minlength=count)
    main = area.argmax()
    mask = labels == main
    if (volume[main] <= 0 or not np.array_equal(p[mask].min(0), p.min(0))
            or not np.array_equal(p[mask].max(0), p.max(0))):
        raise ValueError("Review would change model bounds or orientation")
    other = np.arange(count) != main
    if mode == "enclosed":
        if np.any(volume[other] >= 0):
            raise ValueError("Expected inward-facing cavity surfaces")

        def solid(index, reverse=False):
            faces = f[labels[a] == index]
            ids, indices = np.unique(faces.ravel(), return_inverse=True)
            triangles = indices.reshape(-1, 3)
            if reverse:
                triangles = triangles[:, ::-1]
            shape = ma.Manifold(ma.Mesh(vert_properties=p[ids],
                                        tri_verts=np.ascontiguousarray(triangles, dtype=np.uint32)))
            if shape.status() != ma.Error.NoError or shape.is_empty():
                raise ValueError("Invalid closed shell")
            return shape

        exterior = solid(main)
        for index in np.flatnonzero(other):
            outside = solid(index, reverse=True) - exterior
            if outside.status() != ma.Error.NoError or not outside.is_empty():
                raise ValueError("Cavity is not fully enclosed")
    elif mode == "debris":
        if (area[other].sum() > .01 * area.sum()
                or np.abs(volume[other]).sum() > .005 * volume[main]):
            raise ValueError("Detached pieces exceed the review limit")
    else:
        raise ValueError("Unknown shell review")
    indices = np.cumsum(mask, dtype=np.int32) - 1
    return v[mask], indices[f[mask[a]]], colors[mask] if colors is not None else None


def level(v):
    """Infer a support plane from the downward-facing hull of the lower third.

    Use wide facets spanning multiple feet. Ignore local triangles on a single
    leg and decline to correct an implausible tilt. Do not synthesise missing feet.
    """
    from scipy.spatial import ConvexHull, QhullError
    from scipy.spatial.transform import Rotation

    span = np.ptp(v, axis=0)
    lower = v[v[:, 1] < v[:, 1].min() + .36 * span[1]]
    if len(lower) < 4:
        return v, [0., 1., 0.], 0.
    try:
        hull = ConvexHull(lower)
    except QhullError:
        return v, [0., 1., 0.], 0.
    triangles = lower[hull.simplices]
    normals = -hull.equations[:, :3]
    cross = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    areas = np.abs(cross[:, 1]) / (2 * span[0] * span[2])
    areas[normals[:, 1] < .855] = 0
    eligible = areas > max(.012, .15 * areas.max())
    if areas[eligible].sum() < .12:
        return v, [0., 1., 0.], 0.
    # Pool adjacent contact triangles but exclude a steep step between feet.
    good = eligible & ((normals @ normals[areas.argmax()]) > .98)
    up = np.average(normals[good], axis=0, weights=areas[good])
    up /= np.linalg.norm(up)
    transform, _ = Rotation.align_vectors([0, 1, 0], up)
    adjusted = transform.apply(v)
    return adjusted, up.round(7).tolist(), round(float(areas[good].sum()), 4)


def rotate_y(v, degrees):
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    return v @ np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def alignment(v, target, *, yaw_deg=None):
    """Estimate yaw or score a reviewed direction in the same coordinate system."""
    if yaw_deg is not None and (type(yaw_deg) is not int or abs(yaw_deg) > 180):
        raise ValueError("Reviewed yaw must be a whole number from -180 to 180 degrees")
    # Compute reflection error in original space to reuse one tree across angles.
    span = np.ptp(v, axis=0)
    pts = (v - v.min(axis=0) - span / 2) / span.max()
    tree = cKDTree(pts)
    idx = np.linspace(0, len(v) - 1, min(640, len(v)), dtype=int)
    probe = pts[idx]
    upper = pts[pts[:, 1] > .22 * np.ptp(pts[:, 1])]
    if len(upper) < 10:
        upper = pts

    def evaluate(yaw):
        theta = math.radians(yaw)
        x_axis = np.array([math.cos(theta), 0, -math.sin(theta)])
        z_axis = np.array([math.sin(theta), 0, math.cos(theta)])
        x, z = pts @ x_axis, pts @ z_axis
        center = .5 * (x.max() + x.min())
        reflected = probe - 2 * ((probe @ x_axis - center)[:, None] * x_axis)
        error = tree.query(reflected, distance_upper_bound=.08)[0]
        sym = np.minimum(error, .08).mean()
        ext = np.array([np.ptp(x), np.ptp(pts[:, 1]), np.ptp(z)])
        log_scale = np.log(ext / target)
        scale_error = np.std(log_scale)
        offset = np.mean(upper @ z_axis) - .5 * (z.min() + z.max())
        back = abs(offset) / ext[2]
        score = sym + .045 * scale_error - .021 * back
        return score, yaw, sym, offset, back

    if yaw_deg is None:
        best = min(evaluate(a) for a in range(-90, 90, 6))
        best = min(best, *(evaluate(a) for a in range(best[1] - 4, best[1] + 5)))
        _, yaw, residual, offset, back = best
        if offset > 0:
            yaw += 180
        if yaw > 180:
            yaw -= 360
    else:
        # A symmetric stool can face a diagonal. Lock the reviewed front
        # before fitting its three dimensions, including the sign of the axis.
        _, yaw, residual, _, back = evaluate(yaw_deg)
    return yaw, round(float(residual), 5), round(float(back), 4)


def fit(v, row, rotation=None, *, keep_up=False, reverse=False, yaw_deg=None):
    """Y up, centre of floor at the origin, calibrated to the museum's W/H/D."""
    if yaw_deg is not None and reverse:
        raise ValueError("Cannot reverse a reviewed yaw")
    target = np.array([row[k + "_cm"] for k in ("width", "height", "depth")], dtype=float) / 100
    if not np.isfinite(target).all() or min(target) <= 0 or min(np.ptp(v, axis=0)) <= 0:
        raise ValueError("Missing physical or mesh dimensions")
    if rotation:
        from scipy.spatial.transform import Rotation
        v = Rotation.from_euler("xyz", rotation, degrees=True).apply(v)
    v, up, support = (v, [0., 1., 0.], 0.) if keep_up else level(v)
    yaw, symmetry, back = alignment(v, target, yaw_deg=yaw_deg)
    if reverse:
        yaw = yaw + 180 if yaw <= 0 else yaw - 180
    aligned = rotate_y(v, yaw)
    low = aligned.min(axis=0)
    span = np.ptp(aligned, axis=0)
    scales = target / span
    fitted = (aligned - low) * scales - target * [0.5, 0, 0.5]
    return fitted, {
        "yaw_deg": yaw,
        "up_vector": up,
        "support": support,
        "pre_rotation_deg": rotation or [0, 0, 0],
        "scale_xyz": scales.round(8).tolist(),
        "scale_ratio": round(float(scales.max() / scales.min()), 5),
        "symmetry_residual": symmetry,
        "back_offset": back,
    }


def level_stool(v, f, mode):
    """Straighten the flat seat of a reviewed stool, preserving the floor.

    Fit an area-weighted plane to the middle of the seat. Correct the vertical
    scale at each horizontal position. Only a stool with four matching straight
    legs is eligible for the optional common shear.
    """
    width, height, depth = size = np.ptp(v, axis=0)
    rectangular = mode in ("rectangular_seat", "rectangular_seat_and_legs")
    if rectangular:
        if min(width, depth) < .35 * max(width, depth):
            raise ValueError("Expected a reviewed rectangular stool")
    elif mode not in ("seat", "seat_and_legs") or abs(width - depth) > .001:
        raise ValueError("Expected a reviewed square stool")
    a, b, c = v[f].transpose(1, 0, 2)
    points = (a + b + c) / 3
    normals = np.cross(b - a, c - a)
    area = normals[:, 1] * .5
    x, y, z = points.T
    central = ((normals[:, 1] > .92 * np.linalg.norm(normals, axis=1)) &
               (y > .76 * height) & (abs(x) < .415 * width) & (abs(z) < .415 * depth))
    design = np.column_stack((x, z, np.ones(len(x))))
    mask = central.copy()
    for _ in range(4):
        if area[mask].sum() < .45 * width * depth:
            raise ValueError("Insufficient flat seat area")
        weights = np.sqrt(area[mask])
        slope, _, rank, _ = np.linalg.lstsq(design[mask] * weights[:, None], y[mask] * weights, rcond=None)
        if rank != 3:
            raise ValueError("Cannot determine seat plane")
        mask = central & (np.abs(y - design @ slope) < .016 * height)
    top = v[:, [0, 2]] @ slope[:2] + slope[2]
    if (area[mask].sum() < .45 * width * depth or top.min() < .76 * height
            or top.max() > 1.10 * height or np.linalg.norm(slope[:2]) > .27):
        raise ValueError("Seat correction exceeds review limits")
    result = np.array(v, dtype=float, copy=True)
    result[:, 1] *= height / top
    result[:, 1] *= height / result[:, 1].max()
    if mode in ("seat_and_legs", "rectangular_seat_and_legs"):
        limits = .23 * size[[0, 2]] if rectangular else .23 * width
        drift = []
        for sx, sz in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            corner = (sx * result[:, 0] > .21 * width) & (sz * result[:, 2] > .21 * depth)
            centres = []
            for h in (.11, .24, .37, .50):
                band = result[corner & (abs(result[:, 1] / height - h) < .05)]
                if len(band) < 4 or np.any(np.ptp(band[:, [0, 2]], axis=0) > limits):
                    raise ValueError("Expected four narrow stool legs")
                centres.append((band.max(0) + band.min(0)) * .5)
            centres = np.asarray(centres)
            drift.append(np.polyfit(centres[:, 1], centres[:, [0, 2]], 1)[0])
        delta = np.mean(drift, axis=0)
        if np.linalg.norm(delta) > .15 or np.max(np.std(drift, axis=0)) > .06:
            raise ValueError("Legs do not share a small lean")
        result[:, [0, 2]] -= (result[:, 1:2] - height * .5) * delta
    return (result - result.min(0)) * (size / np.ptp(result, axis=0)) - [width / 2, 0, depth / 2]


def lower_components(edges, low):
    """Count connected supports in a horizontal slice from the floor up."""
    a, b = edges[low[edges].all(axis=1)].T
    graph = coo_matrix((np.ones(len(a), dtype=np.uint8), (a, b)), shape=(len(low), len(low)))
    count, labels = connected_components(graph.tocsr(), directed=False)
    return count - (~low).sum(), labels


def check_foot_fit(v, out, faces):
    """Reject triangle inversions, severe distortion or any change in bounds."""
    def vectors(p):
        a, b, c = p[faces].transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    old, new = vectors(v), vectors(out)
    before, after = np.linalg.norm(old, axis=1), np.linalg.norm(new, axis=1)
    if (not len(old) or np.any((old * new).sum(axis=1) <= .8 * before * after) or
            np.any(after < .8 * before) or np.any(after > 1.5 * before) or
            not np.allclose(np.ptp(out, axis=0), np.ptp(v, axis=0), atol=1e-6, rtol=0)):
        raise ValueError("Unsafe leg boundary")
    return out


def level_frame(v, f, review):
    """Level four distinct contacts joined by rails below the adjustment height.

    Use a constant offset over each foot. Blend these across the centre of the
    frame so that a rail crossing an axis never has a step. Only Y can change.
    """
    width, height, depth = np.ptp(v, axis=0)
    cap_mm, reviewed = foot_dimensions(height * 1000, review)
    cap = cap_mm / 1000
    x, y, z = v.T
    if abs(y.min()) > 1e-6:
        raise ValueError("Expected a model fitted to the floor")
    edges = f[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
    low = y < cap
    if lower_components(edges, low)[0] >= 4:
        raise ValueError("Expected links between supports below the cut")
    # The bottom of each foot must be isolated, even just above the highest
    # contact. Exclude runners, central pedestals and broad cabinet bases.
    contact = y < max(reviewed) / 1000 + min(.006 * height, .0045)
    count, labels = lower_components(edges, contact)
    if (count != 4 or np.any(np.abs(x[contact]) < .2 * width)
            or np.any(np.abs(z[contact]) < .2 * depth)):
        raise ValueError("Expected four isolated corner contacts")
    gaps = []
    for sx, sz in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        foot = contact & (sx * x > 0) & (sz * z > 0)
        if (foot.sum() < 3 or len(np.unique(labels[foot])) != 1
                or np.ptp(x[foot]) > .30 * width or np.ptp(z[foot]) > .30 * depth
                or not np.any(foot[edges[:, 0]] & ~contact[edges[:, 1]])):
            raise ValueError("Ambiguous corner contact")
        gaps.append(y[foot].min())
    if not np.allclose(np.asarray(gaps) * 1000, reviewed, rtol=0, atol=.01):
        raise ValueError("Model does not match reviewed foot gaps")

    def blend(axis, size):
        t = np.clip(.5 + axis / (.4 * size), 0, 1)
        return t * t * (3 - 2 * t)

    tx, tz = blend(x[low], width), blend(z[low], depth)
    left = (1 - tz) * gaps[0] + tz * gaps[1]
    right = (1 - tz) * gaps[2] + tz * gaps[3]
    gap = (1 - tx) * left + tx * right
    out = v.copy()
    out[low, 1] = (y[low] - gap) * (cap / (cap - gap))
    return check_foot_fit(v, out, f[low[f].any(axis=1)])


def level_feet(v, f, review):
    """Fit four reviewed, separate lower legs to the floor, leaving the seat fixed.

    The measurements describe the *model* before this step, in millimetres.
    Use the sign of X, then Z, to distinguish the four feet. A connected
    runner or a low crosspiece must never be split by this operation.
    """
    width, height, depth = np.ptp(v, axis=0)
    cap_mm, gaps = foot_dimensions(height * 1000, review)
    cap = cap_mm / 1000
    if abs(v[:, 1].min()) > 1e-6:
        raise ValueError("Expected a model fitted to the floor")
    low = v[:, 1] < cap
    edges = f[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
    count, labels = lower_components(edges, low)
    if count != 4:
        raise ValueError("Expected four separate supports below the cut")
    out = v.copy()
    for i, (sx, sz) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1))):
        leg = low & (sx * v[:, 0] > 0) & (sz * v[:, 2] > 0)
        if leg.sum() < 4 or len(np.unique(labels[leg])) != 1:
            raise ValueError("Expected one leg per corner")
        points = v[leg]
        reach = points[:, [0, 2]] * [sx / width, sz / depth]
        if (reach.min() < .08 or np.ptp(reach, axis=0).max() > .32 or
                np.any((labels == labels[leg][0]) & ~leg)):
            raise ValueError("Ambiguous support footprint")
        if not np.any(leg[edges[:, 0]] & ~low[edges[:, 1]]):
            raise ValueError("Foot is disconnected above the cut")
        y = points[:, 1]
        gap = y.min()
        if abs(gap * 1000 - gaps[i]) > .01:
            raise ValueError("Model does not match reviewed foot gaps")
        out[leg, 1] = (y - gap) * (cap / (cap - gap))
    # Edges that cross the cut interpolate between moved and fixed vertices.
    # Reject any model with a folded or severely distorted boundary triangle.
    seam = low[f].any(axis=1) & ~low[f].all(axis=1)
    return check_foot_fit(v, out, f[seam])


def single_object(v, f, choice, source_digest):
    """Select one reviewed object from a pair without cutting or joining surfaces.

    The plane uses the initial fit of the complete scene. The selected vertices
    are fitted again in the original coordinate system.
    """
    if (not isinstance(choice, dict) or set(choice) != {"axis", "plane_m", "side", "source_sha256"}
            or choice["source_sha256"] != source_digest or choice["axis"] not in ("x", "y", "z")
            or choice["side"] not in ("low", "high") or type(choice["plane_m"]) not in (float, int)
            or not math.isfinite(choice["plane_m"])):
        raise ValueError("Invalid or stale object selection")
    distance = v[:, "xyz".index(choice["axis"])] - choice["plane_m"]
    keep = distance < 0 if choice["side"] == "low" else distance > 0
    if (np.min(np.abs(distance)) < .0005 or not keep.any() or keep.all()
            or np.any(keep[f] != keep[f[:, :1]])):
        raise ValueError("Expected an empty gap between objects")
    count, labels = regions(v, f)
    if count != 2:
        raise ValueError("Expected exactly two separate objects")
    a, b, c = f.T
    cross = np.cross(v[b] - v[a], v[c] - v[a])
    volumes = np.bincount(labels[a], weights=np.einsum("ij,ij->i", v[a], cross), minlength=2)
    # Some archive files use inward winding throughout. normals() corrects it.
    if not (np.all(volumes > 0) or np.all(volumes < 0)):
        raise ValueError("Inconsistent object winding")
    areas = np.linalg.norm(cross, axis=1)
    fraction = float(areas[keep[a]].sum() / areas.sum())
    if not .15 < fraction < .85:
        raise ValueError("Expected two substantial objects")
    indices = np.cumsum(keep, dtype=np.int32) - 1
    return keep, indices[f[keep[a]]], {
        "components": 1, "largest_component_fraction": 1.,
        "selected_object_area_fraction": round(fraction, 6),
    }


def isolate_fragment(v, f, box):
    """Find one disconnected object in a curator-reviewed box, without cutting any triangles.

    The box uses the initial fit in metres. Return indices so the remaining
    model can be levelled, aligned and scaled again in native coordinates.
    """
    low, high = np.asarray(box, dtype=float)
    if low.shape != (3,) or not np.isfinite(box).all() or not np.all(low < high):
        raise ValueError("Invalid fragment box")
    inside = ((v >= low) & (v <= high)).all(axis=1)
    if not inside.any() or np.any(inside[f] != inside[f[:, :1]]):
        raise ValueError("Box must isolate a complete fragment")
    a, b, c = f.T
    count, labels = regions(v, f)
    targets = np.unique(labels[inside])
    if count < 2 or len(targets) != 1:
        raise ValueError("Expected one detached fragment")
    target = targets[0]
    cross = np.cross(v[b] - v[a], v[c] - v[a])
    areas = np.bincount(labels[a], weights=np.linalg.norm(cross, axis=1), minlength=count)
    volumes = np.bincount(labels[a], weights=np.einsum("ij,ij->i", v[a], cross), minlength=count)
    share = areas[target] / areas.sum()
    if (share > .18 or target == areas.argmax() or volumes[target] <= 0
            or volumes[target] > .10 * volumes.sum()
            or np.any(np.ptp(v[~inside], axis=0) < .80 * np.ptp(v, axis=0))):
        raise ValueError("Detached fragment exceeds the review limit")
    indices = np.cumsum(~inside, dtype=np.int32) - 1
    return ~inside, indices[f[~inside[a]]], {
        "components": count - 1,
        "largest_component_fraction": round(float(areas.max() / (areas.sum() - areas[target])), 5),
        "removed_fragment_area_fraction": round(float(share), 6),
    }


def remove_background(v, f, colors, box, *others):
    """Cut individually reviewed labels or shelf pads in fitted metre coordinates.

    Solid subtraction caps each cut. Refit only after all cuts so the boxes
    refer to one coordinate system and share the same volume limit.
    """
    import manifold3d as ma

    part = ma.Manifold(ma.Mesh(vert_properties=np.ascontiguousarray(v, dtype=np.float32),
                              tri_verts=np.ascontiguousarray(f, dtype=np.uint32)))
    if part.is_empty() or part.volume() <= 0:
        raise ValueError("Invalid input to solid cut")
    clean = part
    for region in (box, *others):
        bounds = np.asarray(region, dtype=float)
        if (bounds.shape != (2, 3) or not np.isfinite(bounds).all()
                or not np.all(bounds[0] < bounds[1])):
            raise ValueError("Invalid cut box")
        low, high = bounds
        trimmed = clean - ma.Manifold.cube(high - low).translate(low)
        if not .94 * part.volume() < trimmed.volume() < clean.volume():
            raise ValueError("Unexpected fraction removed by solid cut")
        clean = trimmed
    out = clean.to_mesh()
    xyz = np.array(out.vert_properties[:, :3], dtype=float)
    faces = np.array(out.tri_verts, dtype=np.int32)
    span = np.ptp(xyz, axis=0)
    if np.any(span < .86 * np.ptp(v, axis=0)):
        raise ValueError("Excessive extent loss")
    if colors is not None:
        colors = colors[cKDTree(v).query(xyz)[1]]
    xyz = (xyz - xyz.min(0)) * (np.ptp(v, axis=0) / span) + v.min(0)
    return xyz, faces, colors


def restore_stretchers(v, f, colors, spans, *, back_rails=None, uprights=None, armrests=None):
    """Bridge individual, photo-reviewed gaps between surviving frame members.

    The two anchors and radius are estimates in fitted millimetres. Every
    anchor must be inside the input solid. Each bridge must cross open space
    and leave the outer dimensions and the surrounding geometry in place.
    """
    import manifold3d as ma
    from .provenance import repair_dimensions

    groups = {"stretchers_mm": spans, "back_rails_mm": [] if back_rails is None else back_rails,
              "uprights_mm": [] if uprights is None else uprights, "armrests_mm": [] if armrests is None else armrests}
    if not all(isinstance(group, list) for group in groups.values()):
        raise ValueError("Each repair group must be a list")
    if not 1 <= sum(map(len, groups.values())) <= 4:
        raise ValueError("Expected between one and four reviewed bars")
    points = np.ascontiguousarray(v, dtype=np.float32)
    part = ma.Manifold(ma.Mesh(vert_properties=points, tri_verts=np.ascontiguousarray(f, dtype=np.uint32)))
    if part.is_empty() or part.volume() <= 0:
        raise ValueError("Expected a solid frame")
    bounds = np.array([points.min(0), points.max(0)])
    connecting = part
    segments = ((kind, span) for field, kind in FRAME_REPAIRS.items() for span in groups[field])
    for kind, segment in segments:
        back = kind == "back_rail"
        upright = kind == "upright"
        spec = np.asarray(repair_dimensions(segment, back_rail=back), dtype=float)
        a, b = spec[:6].reshape(2, 3) / 1000
        radius = spec[6] / 1000
        delta = b - a
        length = np.linalg.norm(delta)
        width = np.ptp(bounds, axis=0)[np.argmax(abs(delta))]
        if kind == "armrest":
            # An armrest runs along one outer side of the seat. Exclude diagonals
            # across the body, transverse rails and short stubs below the seat.
            if (min(a[1], b[1]) <= .45 * bounds[1, 1] or a[0] * b[0] <= 0
                    or min(abs(a[0]), abs(b[0])) < .22 * np.ptp(bounds[:, 0])
                    or abs(delta[2]) < .85 * length or length > min(.17, .33 * width)):
                raise ValueError("Armrests require a short front-to-back span on one side")
        elif upright:
            if abs(delta[1]) < .97 * length or length > min(.125, .16 * bounds[1, 1]):
                raise ValueError("Uprights require a short, nearly vertical span")
        elif back:
            if (min(a[1], b[1]) <= .50 * bounds[1, 1] or abs(delta[0]) < .88 * length
                    or length > .42 * width):
                raise ValueError("Back rails must span a short horizontal gap above the seat")
        elif max(a[1], b[1]) > .50 * bounds[1, 1]:
            raise ValueError("A lower stretcher must be in the lower half of the frame")
        # A short end of a bowed back rail can descend toward its post.
        # Keep the tighter slope limit for longer spans and straight rails.
        bowed_end = back and bool(spec[7]) and length <= .20 * width
        slope_limit = .18 if kind == "armrest" else .12
        if bowed_end:
            slope_limit = .42
        # A central crossbar can run almost the full width between two
        # intact side frames. The entire bar must be visible in the source
        # views. Require a level, centred span across a single opening.
        wide = length >= .73 * width
        if wide:
            w, h, depth = np.ptp(bounds, axis=0)
            if (kind != "stretcher" or abs(delta[0]) < .998 * length
                    or length >= .88 * w or radius > .025 * w
                    or abs(delta[1]) > .02 * w or abs(a[0] + b[0]) > .05 * w
                    or max(abs(a[2]), abs(b[2])) > .10 * depth
                    or min(a[1], b[1]) < .12 * h):
                raise ValueError("Wide stretchers must cross the centre between opposite sides")
        if (not .003 <= radius <= min(.023, .04 * width) or not 3 * radius < length
                or (not upright and abs(delta[1]) > slope_limit * length)):
            raise ValueError("Unexpected stretcher size or slope")
        for p in (a, b):
            outer = p + np.array([.017, bounds[1, 1] + .1, .013])
            if len(part.ray_cast(p, outer)) % 2 != 1:
                raise ValueError("Both stretcher ends must sit inside the original frame")
        hits = part.ray_cast(a, b)
        if len(hits) < 2:
            raise ValueError("The specified span contains no gap")
        if wide and (len(hits) != 2 or math.dist(hits[0].position, hits[1].position) > .80 * width
                     or min(math.dist(a, hits[0].position), math.dist(b, hits[1].position)) < radius):
            raise ValueError("Expected one central gap with two embedded ends")
        if kind in ("upright", "armrest"):
            limit_mm = 55 if upright else 65
            if len(hits) != 2 or np.linalg.norm(np.subtract(hits[0].position, hits[1].position)) > limit_mm / 1000:
                raise ValueError(f"Expected a single gap of at most {limit_mm} mm in an {kind}")
        axis = delta / length
        side = np.cross(axis, [0., 0., 1.] if upright else [0., 1., 0.])
        side /= np.linalg.norm(side)
        pose = np.column_stack([side, np.cross(axis, side), axis, a])
        if np.any(spec[7:]):
            # Offset each of the 17 section centres from the straight chord by
            # 4t(1-t) times the reviewed offsets. Both anchor points stay fixed.
            offset = np.array([0, *spec[7:]]) / 1000
            def bend(points):
                t = points[:, 2:3] / length
                return points @ pose[:, :3].T + a + (4 * t * (1 - t)) * offset

            bar = ma.CrossSection.circle(radius, 24).extrude(length, 15).warp_batch(bend)
        else:
            bar = ma.Manifold.cylinder(length, radius, quality=24).transform(pose)
        joined = connecting + bar
        gain = (joined.volume() - connecting.volume()) / bar.volume()
        if not .02 < gain < .94:
            raise ValueError("Insufficient free space or intersection along the stretcher")
        # One bar joins two surfaces exactly once. Reject a bar that crosses
        # a third frame member, seals an opening or misses either anchor.
        if joined.genus() != connecting.genus() + 1:
            raise ValueError("A single repair must add exactly one connection")
        connecting = joined
    if not 1 < connecting.volume() / part.volume() < 1.02:
        raise ValueError("Unexpected volume after bridging gaps")
    out = connecting.to_mesh()
    xyz = np.array(out.vert_properties[:, :3], dtype=float)
    faces = np.array(out.tri_verts, dtype=np.int32)
    if not np.array_equal([xyz.min(0), xyz.max(0)], bounds) or regions(xyz, faces)[0] != 1:
        raise ValueError("Stretcher repair changed bounds or left disconnected parts")
    if colors is not None:
        distance, indices = cKDTree(v).query(xyz, k=4)
        weights = 1 / (distance + 1.e-10)
        rgb = np.sum(colors[indices] * weights[:, :, None], axis=1) / weights.sum(1)[:, None]
        retained = distance[:, 0] < 1.e-6
        rgb[retained] = colors[indices[retained, 0]]
        colors = rgb
    return xyz, faces, colors


def normals(v, f):
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    face = np.cross(b - a, c - a)
    area = np.linalg.norm(face, axis=1).sum() * .5
    volume = np.einsum("ij,ij->", face, a) / 6
    if volume < 0:
        face = -face
        f = f[:, ::-1]
    normal = np.zeros(v.shape)
    for i in range(3):
        np.add.at(normal, f[:, i], face)
    norm = np.linalg.norm(normal, axis=1)
    normal[norm < 1e-15] = [0, 1, 0]
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    edges = np.sort(np.concatenate([f[:, (0, 1)], f[:, (1, 2)], f[:, (2, 0)]]), axis=1)
    _, counts = np.unique(edges[:, 0].astype(np.int64) * len(v) + edges[:, 1], return_counts=True)
    return normal, f, {
        "vertices": len(v), "triangles": len(f), "surface_area_m2": round(float(area), 6),
        "open_edges": int((counts == 1).sum()), "nonmanifold_edges": int((counts > 2).sum()),
        "solid_fraction": round(float(abs(volume) / np.prod(np.ptp(v, axis=0))), 6),
    }


def collapse_degenerate(v, f, colors):
    """Collapse zero-length edges after rounding to the GLB's float32 grid.

    A face can be valid in double precision and become a line in the output.
    A topology-aware collapse keeps both adjacent triangles consistent.
    """
    import manifold3d as ma

    def degenerate(coords, faces):
        a, b, c = coords.astype(np.float32).astype(np.float64)[faces].transpose(1, 0, 2)
        return int(np.count_nonzero(~np.cross(b - a, c - a).any(axis=1)))

    before = degenerate(v, f)
    if not before:
        return v, f, colors, {}
    mesh = ma.Mesh(vert_properties=np.asarray(v, dtype=np.float32, order="C"),
                   tri_verts=np.asarray(f, dtype=np.uint32, order="C"))
    solid = ma.Manifold(mesh)
    target = np.ptp(v, axis=0)
    for tolerance in (0., 1e-6, 1e-5, 1e-4):
        simplified = solid.simplify(tolerance).to_mesh()
        points = np.array(simplified.vert_properties[:, :3], dtype=np.float64)
        faces = np.array(simplified.tri_verts, dtype=np.int32)
        if not len(faces) or np.max(np.abs(np.ptp(points, axis=0) - target)) > .001:
            continue
        points = (points - points.min(axis=0)) * (target / np.ptp(points, axis=0)) + v.min(axis=0)
        if degenerate(points, faces):
            continue
        rgb = colors[cKDTree(v).query(points)[1]] if colors is not None else None
        return points, faces, rgb, dict(collapsed_degenerate_faces=before, repair_tolerance_m=tolerance)
    raise ValueError("Cannot clean collapsed triangles within tolerance")


def encode(v, f, n, rgb, extras):
    """Standalone GLB with 16-bit indices, smooth normals and embedded attribution."""
    if len(v) > 65535 or f.min() < 0 or f.max() >= len(v):
        raise ValueError("Index out of bounds")
    views, accessors, parts = [], [], []

    def add(a, gltf_type, component, **attrs):
        blob = np.ascontiguousarray(a).tobytes()
        views.append(dict(buffer=0, byteOffset=sum(map(len, parts)), byteLength=len(blob),
                          target=34963 if gltf_type == "SCALAR" else 34962))
        parts.append(blob + b"\0" * (-len(blob) % 4))
        accessors.append(dict(bufferView=len(views) - 1, componentType=component,
                              count=len(a), type=gltf_type, **attrs))
        return len(accessors) - 1

    pos = v.astype("<f4")
    attrs = dict(POSITION=add(pos, "VEC3", 5126, min=pos.min(axis=0).tolist(), max=pos.max(axis=0).tolist()),
                 NORMAL=add(n.astype("<f4"), "VEC3", 5126))
    if rgb is not None:
        # TripoSR predicts sRGB. glTF vertex colours are linear, including on dark wood.
        srgb = rgb.astype(float) / 255
        linear = np.where(srgb <= .04045, srgb / 12.92, ((srgb + .055) / 1.055) ** 2.4)
        rgba = np.column_stack([linear, np.ones(len(rgb))])
        attrs["COLOR_0"] = add(np.rint(rgba * 65535).astype("<u2"), "VEC4", 5123, normalized=True)
    index = add(f.ravel().astype("<u2"), "SCALAR", 5123)
    payload = b"".join(parts)
    prim = dict(attributes=attrs, indices=index, material=0, mode=4)
    color = [1, 1, 1, 1] if rgb is not None else [.62, .53, .425, 1]
    pbr = dict(baseColorFactor=color, metallicFactor=0, roughnessFactor=.79)
    doc = dict(asset=dict(version="2.0", generator="STOLAR 2", extras=extras), scene=0,
               scenes=[dict(nodes=[0])], nodes=[dict(mesh=0, name=extras["id"])],
               meshes=[dict(primitives=[prim])], materials=[dict(pbrMetallicRoughness=pbr, doubleSided=True)],
               buffers=[dict(byteLength=len(payload))], bufferViews=views, accessors=accessors)
    data = dumps(doc).encode("utf8")
    data += b" " * (-len(data) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 28 + len(data) + len(payload), len(data), b"JSON") +
            data + struct.pack("<I4s", len(payload), b"BIN\0") + payload)


def process(blob, row, method, *, target=32000, rotation=None, correction=None, reconstruction=None):
    v, f, colors = decode(blob)
    edit = dict(correction or {})
    reflect = edit.pop("restore_handedness", False)
    if (type(reflect) is not bool or
            reflect and (method != "TripoSR" or not reconstruction or not edit.get("reason"))):
        raise ValueError("Expected a reviewed TripoSR reconstruction for a reflected input")
    if edit.keys() - {"main_only", "keep_up", "reverse", "yaw_deg", "level_top", "feet_mm", "linked_feet",
                      "remove_box_m", "remove_boxes_m", "fragment_box_m",
                      "detail", "shells", "keep_object", "reason", *FRAME_REPAIRS}:
        raise ValueError("Unsupported geometry correction")
    if "keep_object" in edit and (edit.keys() - {"reason", "keep_object", "keep_up", "reverse", "yaw_deg"}
                                  or not edit.get("reason")):
        raise ValueError("Object selection requires a separate documented review")
    rails = edit.keys() & FRAME_REPAIRS.keys()
    if rails and (not edit.get("reason") or any(not edit[name] for name in rails)):
        raise ValueError("Rail repairs require a documented review")
    counts = {"source_mesh_sha256": digest(blob), "source_triangles": len(f)}
    if "detail" in edit:
        if edit["detail"] == "wire":
            v, f, colors = preserve_wires(v, f, colors)
            target = 110000
        elif edit["detail"] == "fine":
            target = 96000
        else:
            raise ValueError("Unknown level of detail")
    v, f, colors, comp = reduce_mesh(v, f, colors, target=target, main_only=edit.get("main_only", False))
    v, f, colors = repair(v, f, colors)
    options = {"keep_up": edit.get("keep_up", False), "reverse": edit.get("reverse", False),
               "yaw_deg": edit.get("yaw_deg")}
    if "keep_object" in edit or "fragment_box_m" in edit:
        if "keep_object" in edit:
            fitted, _ = fit(v, row, rotation)
            keep, f, cleaned = single_object(fitted, f, edit["keep_object"], counts["source_mesh_sha256"])
        else:
            fitted, _ = fit(v, row, rotation, **options)
            keep, f, cleaned = isolate_fragment(fitted, f, edit["fragment_box_m"])
        comp.update(cleaned)
        v = v[keep]
        if colors is not None:
            colors = colors[keep]
    v, spatial = fit(v, row, rotation, **options)
    level_after_cleanup = False
    if "level_top" in edit:
        if (row.get("type_en") != "stool" or not edit.get("reason") or "yaw_deg" not in edit
                or edit.keys() - {"level_top", "reason", "yaw_deg", "feet_mm", "shells"}):
            raise ValueError("Seat levelling requires a separate review and a known stool orientation")
        # Retain the original processing order for the earlier square stools.
        # Rectangular seats are reviewed against the final, cleaned surface.
        level_after_cleanup = edit["level_top"] in ("rectangular_seat", "rectangular_seat_and_legs")
        if not level_after_cleanup:
            if "shells" in edit:
                raise ValueError("Only level the reviewed surface after removing inner shells")
            v = level_stool(v, f, edit["level_top"])
    if "remove_box_m" in edit:
        if "remove_boxes_m" in edit:
            raise ValueError("Use one set of cut coordinates")
        v, f, colors = remove_background(v, f, colors, edit["remove_box_m"])
    elif "remove_boxes_m" in edit:
        cuts = edit["remove_boxes_m"]
        if not isinstance(cuts, list) or len(cuts) < 2 or not edit.get("reason"):
            raise ValueError("Multiple cuts require reviewed boxes and a reason")
        v, f, colors = remove_background(v, f, colors, *cuts)
    v, f, colors, cleanup = collapse_degenerate(v, f, colors)
    v, f, colors, residue = trim_residue(v, f, colors)
    if "shells" in edit:
        v, f, colors = retain_body(v, f, colors, edit["shells"])
        comp.update(components=1, largest_component_fraction=1.0)
    if level_after_cleanup:
        v = level_stool(v, f, edit["level_top"])
    fit_kind = foot_fit(edit)
    if fit_kind != "unchanged":
        feet = foot_adjustments(row, edit)
    if fit_kind == "linked_frame":
        # Fit the original frame before adding any reviewed spans. This keeps
        # the anchors and radii of new low rails in exact fitted coordinates.
        # The four clearances are always recorded in exported X/Z order.
        cap, *gaps = edit["feet_mm"]
        if reflect:
            gaps = gaps[2:] + gaps[:2]
        v = level_frame(v, f, [cap, *gaps])
    if rails:
        v, f, colors = restore_stretchers(v, f, colors, edit.get("stretchers_mm", []),
                                         back_rails=edit.get("back_rails_mm"), uprights=edit.get("uprights_mm"),
                                         armrests=edit.get("armrests_mm"))
        v, f, colors, cleaned = collapse_degenerate(v, f, colors)
        cleanup.update(cleaned)
        comp.update(components=1, largest_component_fraction=1.0)
    if reflect:
        # The fitted origin is centred in X. Reverse the winding to preserve
        # the outward direction of every triangle, including inner surfaces.
        v[:, 0] *= -1
        f = f[:, [0, 2, 1]]
    if fit_kind == "separate_legs":
        v = level_feet(v, f, edit["feet_mm"])
    n, f, stats = normals(v, f)
    source = dict(id=row["id"], title=row["title"], accession=row["accession"],
                  museum=row["museum_url"], method=method, units="metres", up="+Y",
                  image_credit=row["image_credit"], image_terms=row["image_rights"],
                  description="AI reconstruction. Simplified and fitted to catalogue dimensions. Approximate geometry.")
    if credit := museum_attribution(row):
        source.update(attribution=credit, source_photo=row["image_url"])
    if edit:
        source["geometry_review"] = edit["reason"]
    if "feet_mm" in edit:
        source["foot_adjustments"] = feet
    if reconstruction:
        source["reconstruction_review"] = reconstruction
    data = encode(v, f, n, colors, source)
    metrics = dict(method=method, sha256=digest(data), bytes=len(data), vertex_colors=colors is not None,
                   **counts, **comp, **spatial, **stats, **cleanup, **residue)
    return data, metrics, (v, f, n, colors)
