"""Scale-aware shape measurements from the triangles of the delivered full GLB.

The body is treated as uniformly dense. These are mathematical properties of
a reconstructed surface. No estimate of the chair's actual mass is involved.
"""

import math


def measure(vertices, faces, crosses, areas, volume):
    """Reuse the oriented face cross products and positive volume from inspection."""
    import numpy as np
    from scipy.spatial import ConvexHull
    from trimesh.triangles import mass_properties

    box = float(np.prod(np.ptp(vertices, axis=0)))
    hull = float(ConvexHull(vertices).volume)
    if not 0 < volume <= hull * (1 + 1e-9) or hull > box * (1 + 1e-9):
        raise ValueError("Enclosed volume, convex hull and extents disagree")
    props = mass_properties(vertices[faces], crosses=crosses, density=1.)
    if not math.isclose(float(props.volume), volume, rel_tol=1e-8):
        raise ValueError("Signed-volume integrals disagree")
    moments = np.linalg.eigvalsh(props.inertia)
    if not np.isfinite(moments).all() or moments[0] <= 0:
        raise ValueError("Invalid principal moments")
    centre = props.center_mass
    if not ((vertices.min(axis=0) <= centre) & (centre <= vertices.max(axis=0))).all():
        raise ValueError("Volume centroid outside model bounds")
    area = float(areas.sum())
    # Use geometric face normals. Smooth shading or tessellating a flat
    # panel more densely must not change its contribution to a proportion.
    twice_area = 2 * areas
    y = crosses[:, 1]

    def fraction(mask):
        return round(float(areas[mask].sum()) / area, 8)

    return {
        "model_volume_m3": round(volume, 10),
        "hull_volume_m3": round(hull, 10),
        "hull_box_fraction": round(hull / box, 8),
        "model_hull_fraction": round(volume / hull, 8),
        "sphericity": round(math.cbrt(36 * math.pi * volume ** 2) / area, 8),
        "inertia_ratio": round(float(moments[0] / moments[-1]), 8),
        **{f"model_centroid_{axis}_cm": round(float(value) * 100, 5)
           for axis, value in zip("xyz", centre, strict=True)},
        "upward_area_fraction": fraction(y > .8 * twice_area),
        "downward_area_fraction": fraction(y < -.8 * twice_area),
        "vertical_area_fraction": fraction(np.abs(y) < .3 * twice_area),
    }


def validate(row):
    """Check identities after export using the documented rounding of volumes and area."""
    lengths = [row[axis + "_cm"] for axis in ("width", "height", "depth")]
    box = math.prod(lengths) / 1_000_000
    volume, hull = row["model_volume_m3"], row["hull_volume_m3"]
    area = row["surface_area_m2"]
    if not 0 < volume <= hull <= box * 1.00001 or not area > 0:
        raise ValueError("Inconsistent model volumes or area")
    # Decoded float32 extents can differ slightly from the museum dimensions.
    if (not math.isclose(volume, hull * row["model_hull_fraction"], abs_tol=1e-10 + 6e-9 * hull)
            or not math.isclose(hull, box * row["hull_box_fraction"], rel_tol=1e-5, abs_tol=1e-10)
            or not math.isclose(volume / box, row["solid_fraction"], rel_tol=1e-5, abs_tol=6e-7 + 5e-11 / box)
            or not math.isclose(row["sphericity"] * area, math.cbrt(36 * math.pi * volume ** 2),
                                rel_tol=1e-5, abs_tol=6e-7)):
        raise ValueError("Model fractions do not reproduce the volume or surface area")
    if not 0 < row["inertia_ratio"] <= 1 or not 0 < row["sphericity"] <= 1:
        raise ValueError("Invalid shape ratio")
    for axis, size in zip("xyz", lengths, strict=True):
        base = 0 if axis == "y" else -size / 2
        if not base <= row[f"model_centroid_{axis}_cm"] <= base + size:
            raise ValueError("Model centroid outside the chair's bounds")
    proportions = [row[f"{name}_area_fraction"] for name in ("upward", "downward", "vertical")]
    if min(proportions) < 0 or sum(proportions) > 1.00000002:
        raise ValueError("Inconsistent surface proportions")
