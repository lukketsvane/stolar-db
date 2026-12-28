// Small orthographic renderer for deterministic catalogue thumbnails.
// Coordinates are pixels with positive z towards the viewer.
#include <algorithm>
#include <cmath>
#include <vector>

extern "C" void raster(int size, int count, const float *positions, const int *faces,
                       const float *colours, unsigned char *pixels) {
    std::vector<float> depth(size * size, -1e10f);
    for (int t = 0; t < 3 * count; t += 3) {
        int i = faces[t] * 3, j = faces[t + 1] * 3, k = faces[t + 2] * 3;
        const float *a = positions + i, *b = positions + j, *c = positions + k;
        int xmin = std::max(0, int(std::min({a[0], b[0], c[0]})));
        int xmax = std::min(size - 1, int(std::max({a[0], b[0], c[0]})));
        int ymin = std::max(0, int(std::min({a[1], b[1], c[1]})));
        int ymax = std::min(size - 1, int(std::max({a[1], b[1], c[1]})));
        float det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]);
        if (std::abs(det) < 1e-10f) continue;
        float inv = 1 / det;
        for (int y = ymin; y <= ymax; ++y) {
            for (int x = xmin; x <= xmax; ++x) {
                float u = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) * inv;
                if (u < 0 || u > 1) continue;
                float v = ((y - a[1]) * (b[0] - a[0]) - (x - a[0]) * (b[1] - a[1])) * inv;
                float w = 1 - u - v;
                if (v < 0 || w < 0) continue;
                int p = y * size + x;
                float z = w * a[2] + u * b[2] + v * c[2];
                if (z < depth[p]) continue;
                depth[p] = z;
                for (int d = 0; d < 3; ++d) {
                    float s = w * colours[i + d] + u * colours[j + d] + v * colours[k + d];
                    pixels[p * 4 + d] = static_cast<unsigned char>(std::clamp(s, 0.f, 255.f));
                }
                pixels[p * 4 + 3] = 255;
            }
        }
    }
}

// Sample pixel centres and include shared edges for either winding. A silhouette
// needs only the first hit. For a height map compare all hits along the ray.
template<bool heights>
static void project(int size, int count, const double *xy, const int *faces,
                    unsigned char *pixels, const double *y_mm, double *top) {
    for (int t = 0; t < 3 * count; t += 3) {
        const double *a = xy + 2 * faces[t];
        const double *b = xy + 2 * faces[t + 1];
        const double *c = xy + 2 * faces[t + 2];
        const double abx = b[0] - a[0], aby = b[1] - a[1];
        const double acx = c[0] - a[0], acy = c[1] - a[1];
        const double det = abx * acy - aby * acx;
        if (std::abs(det) < 1e-12) continue;
        const double sign = det < 0 ? -1 : 1;
        int xmin = std::max(0, int(std::min({a[0], b[0], c[0]})));
        int xmax = std::min(size - 1, int(std::max({a[0], b[0], c[0]})));
        int ymin = std::max(0, int(std::min({a[1], b[1], c[1]})));
        int ymax = std::min(size - 1, int(std::max({a[1], b[1], c[1]})));
        for (int y = ymin; y <= ymax; ++y) {
            for (int x = xmin; x <= xmax; ++x) {
                const int p = y * size + x;
                if (!heights && pixels[p]) continue;
                const double dx = x + .5 - a[0], dy = y + .5 - a[1];
                const double u = sign * (dx * acy - dy * acx);
                const double v = sign * (abx * dy - aby * dx);
                if (u < -1e-10 || v < -1e-10 || u + v > std::abs(det) + 1e-10) continue;
                if constexpr (heights) {
                    const double h = y_mm[faces[t]];
                    const double dh = u * (y_mm[faces[t+1]] - h) + v * (y_mm[faces[t+2]] - h);
                    top[p] = std::max(top[p], h + dh / std::abs(det));
                } else {
                    pixels[p] = 255;
                }
            }
        }
    }
}

extern "C" void silhouette(int size, int count, const double *xy, const int *faces,
                           unsigned char *pixels) {
    project<false>(size, count, xy, faces, pixels, nullptr, nullptr);
}

extern "C" void heightmap(int size, int count, const double *xz, const int *faces,
                          const double *y_mm, double *top) {
    project<true>(size, count, xz, faces, nullptr, y_mm, top);
}
