"""UV unwrap the body, paint it in bind space and reserve three rows for the fittings."""

import numpy as np
import xatlas
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter
from sculpt import POLL

SWATCHES = {
    "hair": (31, 22, 24),
    "silk": (51, 35, 32),
    "black": (20, 14, 16),
    "hoof": (81, 67, 58),
    "sable": (58, 31, 22),
    "ear": (106, 49, 28),
    "eyelid": (53, 35, 33),
    "eye": (23, 12, 8),
    "leather": (78, 38, 23),
    "seat": (104, 55, 32),
    "welt": (126, 65, 35),
    "edge": (41, 23, 18),
    "brass": (162, 103, 42),
    "gilt": (245, 191, 91),
    "iron": (82, 77, 69),
    "glint": (245, 233, 207),
    "wool": (121, 25, 27),
    "weave": (103, 26, 29),
    "border": (52, 21, 23),
    "trim": (171, 122, 59),
    "stitch": (130, 66, 33),
    "cord": (101, 46, 24),
    "cream": (224, 200, 158),
    "rein": (75, 40, 25),
}
HEIGHT = 1760


def uv(key, u, v):
    n = list(SWATCHES).index(key)
    return ((256 * (n % 8) + 7 + 242 * u) / 2048, (HEIGHT + 96 * (n // 8) + 6 + 84 * v) / 2048)


def unwrap(v, t):
    a = xatlas.Atlas()
    a.add_mesh(v, t)
    p = xatlas.PackOptions()
    p.resolution, p.padding = 1850, 6
    a.generate(pack_options=p)
    i, idx, coords = a[0]
    coords = (coords * [2040, HEIGHT - 8] + 4) / 2048.0
    return i, idx, coords


def smooth(x):
    s = np.clip(x, 0, 1)
    return s * s * (3 - 2 * s)


def paint(positions, tex, tri, path):
    grid = np.zeros((HEIGHT, 2048, 3), np.float32)
    for uv3, p3 in zip(tex[tri] * 2048 - 0.5, positions[tri]):
        x0, y0 = np.ceil(uv3.min(0)).astype(int)
        x1, y1 = np.floor(uv3.max(0)).astype(int)
        y, x = np.mgrid[y0 : y1 + 1, x0 : x1 + 1]
        a, b, c = uv3
        dx, dy = x - a[0], y - a[1]
        u, v = b - a, c - a
        det = u[0] * v[1] - v[0] * u[1]
        if abs(det) < 1e-9:
            continue
        s, t = (v[1] * dx - v[0] * dy) / det, (u[0] * dy - u[1] * dx) / det
        ok = (s >= 0) & (t >= 0) & (s + t <= 1)
        grid[y[ok], x[ok]] = np.stack((1 - s[ok] - t[ok], s[ok], t[ok]), axis=1) @ p3

    rng = np.random.default_rng(221)
    img = np.zeros((2048, 2048, 3), np.uint8)
    valid = grid[:, :, 1] != 0
    x, y, z = grid[valid].T
    X = abs(x)

    def spot(cy, cz, h, w):
        return np.exp(-(((y - cy) / h) ** 2) - ((z - cz) / w) ** 2)

    def mix(base, tint, mask):
        return base + (np.array(tint) - base) * mask[:, None]

    # Warm seal brown in the shade, rich copper over the rounded muscles.
    val = 0.69 + 0.22 * np.sin(9 * y + z * 2) + 0.12 * np.sin(13 * z - 7 * y) + 0.05 * np.sin(20 * z + 10 * y)
    val -= 0.28 * spot(1.16, 0.648, 0.16, 0.046) + 0.18 * spot(1.03, -0.474, 0.187, 0.05)
    val += 0.19 * spot(1.12, 0.583, 0.21, 0.076) + 0.23 * spot(1.18, -0.612, 0.109, 0.16)
    val += 0.32 * spot(1.2, -0.68, 0.23, 0.32) + 0.25 * spot(1.31, 0.54, 0.26, 0.23)
    val -= 0.56 * spot(0.96, -0.31, 0.12, 0.19) + 0.42 * spot(1.39, 0.25, 0.18, 0.48)
    val -= 0.59 * spot(1.66, 0.84, 0.28, 0.11)
    coat = mix(np.array([58, 27, 19]), [111, 50, 29], val)
    coat = mix(
        coat, [144, 76, 42], 0.6 * spot(0.903, -0.25, 0.095, 0.17) + 0.48 * spot(1.05, 0.74, 0.12, 0.145)
    )
    # Dark points, one small white pastern on the near hind.
    coat = mix(coat, [35, 25, 25], smooth((0.86 + 0.036 * np.sin(28 * z + 10 * y) - y) * 4.2))
    coat = mix(
        coat,
        [211, 188, 154],
        smooth((0.265 + 0.013 * np.sin(56 * z) - 0.034 * np.cos(25 * x) - y) * 61) * (z < 0) * (x < 0),
    )
    d, r = -0.8 * (y - POLL[1]) + 0.6 * (z - POLL[2]), 0.6 * (y - POLL[1]) + 0.8 * (z - POLL[2])
    coat = mix(coat, [60, 46, 43], smooth((d - 0.36) * 7) * smooth((z - 1.13) * 13))
    coat = mix(
        coat,
        [20, 13, 14],
        smooth((X - 0.065) * 65) * smooth((1 - ((d - 0.527) / 0.042) ** 2 - ((r - 0.087) / 0.029) ** 2) * 4),
    )
    coat = mix(coat, [55, 31, 25], 0.93 * spot(1.787, 1.19, 0.071, 0.085))
    coat = mix(coat, [185, 92, 42], 0.52 * spot(1.7, 1.199, 0.032, 0.081))
    coat = mix(coat, [30, 20, 19], 0.89 * spot(1.505, 1.391, 0.056, 0.062))
    # Irregular tapered star down the forehead.
    star = 0.031 * np.exp(-(((d - 0.123) / 0.047) ** 2)) + 0.009 * np.exp(-(((d - 0.18) / 0.102) ** 2))
    edge = abs(x + 0.005 * np.sin(29 * d) + 0.002 * np.sin(413 * d + 134 * x))
    coat = mix(coat, [232, 216, 187], smooth((star - edge) * 290) * smooth((r - 0.084) * 55))
    # Fine grain and streaks in the hair.
    grain = rng.normal(0, 1, (HEIGHT, 2048)).astype("f")
    fleck = gaussian_filter(grain, (0.65, 2.8)) * 13 + grain * 2.7 + gaussian_filter(grain, 4) * 10
    img[:HEIGHT][valid] = np.clip(coat + fleck[valid, None], 0, 255)
    nearest = distance_transform_edt(~valid, return_distances=False, return_indices=True)
    img[:HEIGHT] = img[tuple(nearest)]
    y, x = np.mgrid[0:96, 0:256]
    for n, (key, col) in enumerate(SWATCHES.items()):
        a, b = HEIGHT + 96 * (n // 8), 256 * (n % 8)
        shade = 1 - 0.31 * (np.abs((y - 48) / 44) ** 3)
        shade += 0.1 * np.sin(y * 0.067)
        noise = rng.normal(0, 1, y.shape)
        if key in ("hair", "silk", "black", "hoof", "cord"):
            shade += gaussian_filter(noise, (0.4, 15)) * 2.85 + noise * 0.048
        elif key in ("wool", "weave", "border", "cream", "trim"):
            shade += 0.047 * (np.sin(x * 2 + y) + np.sin(y * 3)) + noise * 0.042
        elif key in ("brass", "gilt", "iron"):
            shade = 0.87 + 0.22 * np.sin(y * 0.127) + 0.35 * np.exp(-(((y - 71) / 6) ** 2)) + noise * 0.03
        else:
            shade += noise * 0.068 + gaussian_filter(noise, 2) * 0.25
        block = np.array(col) * shade[:, :, None]
        if key in ("leather", "seat", "stitch", "rein"):
            block[(((abs(y - 13) < 1) | (abs(y - 83) < 1)) & (x % 7 < 4))] *= 1.8
            block[(abs(y - 18) < 2) | (abs(y - 78) < 2)] *= 0.55
            block *= (1 + 0.04 * np.sin(x * 0.41 + y * 0.23))[:, :, None]
        if key == "border":
            zig = abs((x - 7) % 18 - 9) * 2.5
            block[(abs(y - 48) < 4 + zig * 0.56) | (abs(abs(y - 48) - 29) < 3)] = [174, 116, 53]
            block[(abs(y - 48) < zig * 0.45)] = [85, 21, 19]
        if key == "weave":
            # Offset lozenges in the damask.
            diamonds = np.cos(x * np.pi / 8.0) * np.cos(y * np.pi / 2.95)
            block *= (1.0 + 0.12 * diamonds)[:, :, None]
        img[a : a + 96, b : b + 256] = np.clip(block, 0, 255)
    Image.fromarray(img).save(path, quality=96, subsampling=0)
