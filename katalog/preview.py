"""CPU-rendered thumbnails are made from the published mesh, not the museum photo."""

import ctypes as ct
import io

import numpy as np
from PIL import Image


def renderer(lib):
    raster = ct.CDLL(str(lib)).raster
    raster.argtypes = [ct.c_int, ct.c_int, ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_void_p]
    raster.restype = None

    def render(arrays, yaw=32, pitch=12, size=384, *, span=None):
        v, f, n, rgb = arrays
        if not 32 <= size <= 2048 or not len(v) or f.min() < 0 or f.max() >= len(v):
            raise ValueError("Invalid canvas or triangle indices")
        a, b = np.radians([yaw, pitch])
        side = np.array([[np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, np.cos(a)]])
        elevation = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]])
        transform = (elevation @ side).T
        pos = v @ transform
        pos -= (pos.min(axis=0) + pos.max(axis=0)) / 2
        canvas = 2 * size
        extent = max(np.ptp(pos[:, :2], axis=0))
        if span is not None and (not np.isfinite(span) or span <= 0 or span + 1e-7 < extent):
            raise ValueError("Projection exceeds the shared scale")
        pos *= .90 * canvas / (extent if span is None else span)
        pos[:, 1] *= -1
        pos[:, :2] += canvas / 2
        normals = n @ transform
        key = np.maximum(0, normals @ np.array([-.53, .68, .50]))
        fill = np.maximum(0, normals @ np.array([.87, .43, -.22]))
        illumination = .50 + .62 * key + .25 * fill + .08 * normals[:, 1]
        if rgb is None:
            base = np.array([191, 172, 148])
        else:
            base = np.clip(rgb * 1.17 + 8, 0, 255)
        colours = np.ascontiguousarray(illumination[:, None] * base, dtype=np.float32)
        coords = np.ascontiguousarray(pos, dtype=np.float32)
        indices = np.ascontiguousarray(f, dtype=np.int32)
        out = np.zeros((canvas, canvas, 4), dtype=np.uint8)
        raster(canvas, len(f), coords.ctypes.data, indices.ctypes.data, colours.ctypes.data, out.ctypes.data)
        return Image.fromarray(out).resize((size, size), Image.Resampling.LANCZOS)

    return render


def webp(image):
    stream = io.BytesIO()
    image.save(stream, format="WEBP", quality=89, method=4, exact=False)
    return stream.getvalue()
