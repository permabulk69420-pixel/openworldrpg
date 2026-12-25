"""Eight more materials, made for the inside of the inn: the last two rows of art/town_paint.webp (tiles of 2048, roughness
in the alpha) and of art/town_relief.jpg (tiles of 1024, normal maps). From the repo root:

    python3 tools/inside.py [--look]

Plaster, oak and stone start from Poly Haven scans (CC0); the rest is painted here.
"""

import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, "tools")
from surfaces import picture  # noqa: E402

N = 2048
LOOK = Path("tools/cache/look/inside")
rng = np.random.default_rng(1400)
F = np.float32


def noise(cells, size=N, seed=None):
    """Smooth noise in -1..1 that repeats over the tile; cells across."""
    r = rng if seed is None else np.random.default_rng(seed)
    cx, cy = cells if isinstance(cells, tuple) else (cells, cells)
    g = r.random((cy, cx), dtype=F) * 2 - 1
    g = np.pad(g, 3, mode="wrap")
    w, h = int(size * (cx + 6) / cx), int(size * (cy + 6) / cy)
    up = cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
    x0, y0 = int(size * 3 / cx), int(size * 3 / cy)
    return up[y0:y0 + size, x0:x0 + size]


def fbm(cells, octaves=4, size=N):
    out, amp, tot = 0, 1.0, 0.0
    for o in range(octaves):
        c = tuple(min(size, v << o) for v in (cells if isinstance(cells, tuple) else (cells, cells)))
        out = out + noise(c, size) * amp
        tot += amp
        amp *= 0.55
    return out / tot


def lin(asset):
    return (picture(asset, "color").astype(F) / 255) ** 2.2


def grade(c, mean, keep=1.0, contrast=1.0):
    c = c / np.maximum(c.mean((0, 1)), 1e-4)
    g = c.mean(2, keepdims=True)
    c = g + (c - g) * keep
    c = 1 + (c - 1) * contrast
    return np.clip(c * F(mean), 0, 1)


def mix(c, colour, k):
    k = np.clip(k, 0, 1)[..., None]
    return c * (1 - k) + F(colour) * k


def srgb(c):
    return (np.clip(c, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)


def normals(h, strength):
    """A normal map (green up) from a height in pixels-ish units."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    n = np.dstack([-dx, dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return ((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)


def blend_normals(a, b):
    va, vb = a.astype(F) / 127.5 - 1, b.astype(F) / 127.5 - 1
    n = np.dstack([va[..., 0] + vb[..., 0], va[..., 1] + vb[..., 1], va[..., 2] * vb[..., 2]])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return ((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)


def cracks(count, length, width=2, size=N):
    """Thin wandering lines, wrapping round."""
    im = np.zeros((size, size), np.uint8)
    for _ in range(count):
        p = rng.random(2) * size
        a = rng.random() * 6.28
        for _ in range(int(length * rng.uniform(0.4, 1.4) / 9)):
            a += rng.normal(0, 0.35)
            q = p + np.array((np.cos(a), np.sin(a))) * 9
            for ox in (-size, 0, size):
                for oy in (-size, 0, size):
                    cv2.line(im, (int(p[0] + ox), int(p[1] + oy)), (int(q[0] + ox), int(q[1] + oy)), 255, width, cv2.LINE_AA)
            p = q
    return im.astype(F) / 255


def dots(count, r0, r1, size=N, soft=1.0):
    im = np.zeros((size, size), np.uint8)
    for _ in range(count):
        x, y = rng.integers(0, size, 2)
        r = rng.uniform(r0, r1)
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                if -20 < x + ox < size + 20 and -20 < y + oy < size + 20:
                    cv2.circle(im, (int(x + ox), int(y + oy)), int(max(1, r)), int(rng.uniform(120, 255)), -1, cv2.LINE_AA)
    return cv2.GaussianBlur(im, (0, 0), soft).astype(F) / 255


# ------------------------------------------------------------------ the eight


def floor():
    """Six boards across, the grain running down the sheet: old oak, scrubbed, stained and worn pale in places."""
    wood = lin("rough_wood")
    g = wood.mean(2)
    g = g / g.mean()
    W = N // 6 + 1
    lum = np.ones((N, N), F)
    hue = np.ones((N, N, 3), F)
    height = np.zeros((N, N), F)
    for i in range(6):
        x0, x1 = i * N // 6, (i + 1) * N // 6
        sx, sy = rng.integers(0, N - (x1 - x0)), rng.integers(0, N)
        s = np.roll(g, sy, 0)[:, sx:sx + x1 - x0]
        lum[:, x0:x1] = 1 + (s - 1) * 0.6
        hue[:, x0:x1] = np.array([1, 1, 1], F) * rng.uniform(0.82, 1.18) + F([rng.uniform(-.06, .06), 0, rng.uniform(-.05, .05)])
        height[:, x0:x1] = s * 2.5
        # knots, the grain swirling round them
        for _ in range(rng.integers(0, 3)):
            cx, cy = rng.integers(x0 + 60, x1 - 60), rng.integers(100, N - 100)
            rx, ry = rng.uniform(14, 34), rng.uniform(28, 70)
            yy, xx = np.mgrid[cy - 160:cy + 160, max(x0, cx - 90):min(x1, cx + 90)]
            yy %= N
            d = np.hypot((xx - cx) / rx, (np.mgrid[-160:160, 0:xx.shape[1]][0]) / ry)
            knot = np.clip(1.6 - d, 0, 1)
            rings = 0.5 + 0.5 * np.cos(d * 9)
            lum[yy, xx] *= 1 - 0.55 * knot - 0.14 * rings * np.clip(2.6 - d, 0, 1)
            height[yy, xx] += knot * 3
    lum *= 1 + fbm((24, 4), 4) * 0.18 + fbm(96, 3) * 0.10
    c = F([0.125, 0.083, 0.047]) * hue * lum[..., None]
    wear = np.clip(fbm(5, 5) * 2.6 - 0.35, 0, 1)
    c = mix(c, (0.215, 0.160, 0.100), wear * np.clip(0.55 + fbm((180, 24), 3), 0, 1) * 0.75)
    stain = np.clip(fbm(7, 5) * 3.0 - 0.9, 0, 1)
    c = mix(c, (0.030, 0.020, 0.012), stain * 0.6)
    c = mix(c, (0.045, 0.030, 0.018), dots(1400, 1, 5) * 0.55)
    scratch = cracks(900, 70, 1)
    c = mix(c, (0.24, 0.19, 0.13), scratch * 0.35)
    split = cracks(26, 500, 3)
    split = cv2.warpAffine(split, F([[0.12, 0, N * 0.44], [0, 1, 0]]), (N, N), borderMode=cv2.BORDER_WRAP)
    c = mix(c, (0.012, 0.009, 0.006), split)
    for i in range(7):  # the seams between boards
        x = min(N - 1, i * N // 6)
        for d, k in ((0, 0.75), (1, 0.6), (2, 0.35), (3, 0.18)):
            for xx in ((x - d) % N, (x + d) % N):
                c[:, xx] *= 1 - k
    rough = 0.82 - 0.22 * wear + 0.1 * stain
    height += -split * 6 - scratch * 1.2 + fbm(256, 2) * 0.6 - wear * 1.5
    return srgb(c), rough, blend_normals(normals(height, 0.55), normals(fbm((200, 30), 3), 2.0))


def smoke():
    c = grade(lin("yellow_plaster"), (0.350, 0.232, 0.105), 0.85, 0.8)
    broad = fbm(4, 5)
    c = c * (1 + broad * 0.20 + fbm(18, 4) * 0.10)[..., None]
    soot = np.clip(fbm((6, 4), 5) * 2.2 - 0.25, 0, 1)
    c = mix(c, (0.085, 0.055, 0.028), soot * 0.55)
    streak = np.clip(fbm((70, 3), 4) * 2.5 - 0.7, 0, 1) * np.clip(fbm(5, 3) * 2 + 0.3, 0, 1)
    c = mix(c, (0.11, 0.065, 0.028), streak * 0.55)
    pale = np.clip(fbm(9, 5) * 3 - 1.3, 0, 1)
    c = mix(c, (0.40, 0.33, 0.21), pale * 0.5)
    crack = cv2.GaussianBlur(cracks(9, 420, 1), (0, 0), 0.6)
    c = mix(c, (0.085, 0.058, 0.032), crack * 0.6)
    pit = dots(2600, 1, 3.5)
    c = mix(c, (0.07, 0.05, 0.03), pit * 0.55)
    trowel = fbm((11, 30), 4)
    height = trowel * 9 + fbm(60, 4) * 3 - crack * 3 - pit * 2.5 + pale * -2
    n = blend_normals(normals(height, 0.45), normals(fbm(300, 2), 0.9))
    return srgb(c), 0.9 - 0.12 * soot, n


def wool():
    """An undyed twill: 64 threads each way, fuzzy and a little uneven."""
    threads = 64
    y, x = np.mgrid[0:N, 0:N].astype(F)
    wob = fbm(24, 3) * 5
    u, v = (x + wob) / N * threads, (y + np.roll(wob, 700, 0)) / N * threads
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    over = ((iu + iv) % 4) < 2  # warp on top
    fu, fv = u - iu, v - iv
    warp = np.sin(np.pi * fu)
    weft = np.sin(np.pi * fv)
    h = np.where(over, warp ** 0.6 * (0.7 + 0.3 * np.sin(np.pi * ((v + iu) % 2) / 2)), weft ** 0.6 * (0.7 + 0.3 * np.sin(np.pi * ((u - iv + 64) % 2) / 2)))
    tu = rng.uniform(0.82, 1.18, threads).astype(F)
    tv = rng.uniform(0.82, 1.18, threads).astype(F)
    shade = np.where(over, tu[iu % threads], tv[iv % threads])
    lum = shade * (0.52 + 0.6 * h) * (1 + fbm(700, 2) * 0.28 + fbm(6, 4) * 0.20)
    c = F([0.285, 0.232, 0.155]) * lum[..., None]
    fibre = cracks(2600, 40, 1)
    c = mix(c, (0.46, 0.40, 0.29), fibre * 0.45)
    c = mix(c, (0.09, 0.06, 0.035), dots(1500, 1, 4) * 0.5)
    c = mix(c, (0.11, 0.08, 0.05), np.clip(fbm(5, 4) * 3 - 1.1, 0, 1) * 0.5)
    return srgb(c), np.full((N, N), 0.95, F), normals(h * 7 + fibre * 1.5 + fbm(500, 2), 0.45)


def pot():
    """Stoneware and earthenware: brown shading to grey, salt glaze pitted like orange peel, runs and chips."""
    a = np.clip(fbm(3, 4) * 1.8 + 0.5, 0, 1)
    c = np.zeros((N, N, 3), F) + F([0.215, 0.100, 0.045])
    c = mix(c, (0.205, 0.170, 0.122), a)
    c = c * (1 + fbm(12, 5) * 0.28 + fbm(80, 3) * 0.14)[..., None]
    run = np.clip(fbm((22, 2), 4) * 3 - 0.8, 0, 1)
    c = mix(c, (0.095, 0.050, 0.022), run * 0.7)
    peel = fbm(180, 2)
    c = c * (1 + peel * 0.16)[..., None]
    speck = dots(9000, 1, 3.5, soft=0.7)
    c = mix(c, (0.022, 0.016, 0.012), speck * 0.8)
    c = mix(c, (0.34, 0.27, 0.17), dots(900, 1, 3, soft=0.7) * 0.6)
    chip = np.clip(fbm(30, 4) * 5 - 2.5, 0, 1)
    c = mix(c, (0.26, 0.15, 0.085), chip)
    rings = np.sin(np.arange(N, dtype=F)[:, None] / N * 46 * 6.283 + fbm(8, 2) * 3)
    c = c * (1 + rings * 0.05)[..., None]
    rough = 0.34 + 0.45 * chip + 0.1 * peel + 0.08 * a
    return srgb(c), rough, normals(peel * 2.4 + rings * 0.9 - chip * 2.5 - speck * 0.8, 0.7)


def pewter():
    c = np.zeros((N, N, 3), F) + F([0.175, 0.165, 0.148])
    c = c * (1 + fbm(6, 5) * 0.22 + fbm(60, 3) * 0.08)[..., None]
    tarnish = np.clip(fbm(5, 5) * 2.4 - 0.2, 0, 1)
    c = mix(c, (0.072, 0.064, 0.052), tarnish * 0.7)
    scr = cracks(2400, 90, 1)
    c = mix(c, (0.36, 0.35, 0.32), scr * 0.5)
    pit = dots(3000, 1, 3, soft=0.7)
    c = mix(c, (0.04, 0.035, 0.028), pit * 0.7)
    dent = fbm(14, 3)
    return srgb(c), 0.36 + 0.34 * tarnish - 0.1 * scr, normals(dent * 9 - scr * 0.8 - pit, 0.45)


def wax():
    c = np.zeros((N, N, 3), F) + F([0.60, 0.47, 0.25])
    c = c * (1 + fbm(5, 4) * 0.10 + fbm(40, 3) * 0.05)[..., None]
    c = mix(c, (0.43, 0.30, 0.13), np.clip(fbm(9, 4) * 2.5 - 0.6, 0, 1) * 0.6)
    c = mix(c, (0.18, 0.12, 0.06), dots(500, 1, 4) * 0.6)
    drip = np.clip(fbm((26, 4), 3) * 2.2 - 0.4, 0, 1)
    return srgb(c), np.full((N, N), 0.5, F), normals(drip * 10 + fbm(30, 3) * 4, 0.35)


def flag():
    c = grade(lin("rock_surface"), (0.165, 0.140, 0.108), 0.6, 0.75)
    c = c * (1 + fbm(3, 5) * 0.28 + fbm(30, 4) * 0.12)[..., None]
    grime = np.clip(fbm(6, 5) * 2.6 - 0.4, 0, 1)
    c = mix(c, (0.055, 0.042, 0.028), grime * 0.6)
    crack = cracks(5, 500, 2)
    c = mix(c, (0.040, 0.032, 0.024), crack * 0.6)
    pit = dots(1800, 1, 6)
    c = mix(c, (0.055, 0.045, 0.033), pit * 0.6)
    n = blend_normals(picture("rock_surface", "normal"), normals(fbm(20, 4) * 6 - crack * 3 - pit * 2, 0.5))
    return srgb(c), 0.78 - 0.14 * np.clip(fbm(4, 4) * 2, 0, 1), n


# ------------------------------------------------------------------ the food sheet: sixteen patches of 512

P = 512


def base(colour, broad=0.2, fine=0.15, cells=6):
    c = np.zeros((P, P, 3), F) + F(colour)
    return c * (1 + fbm(cells, 5, P) * broad + fbm(90, 2, P) * fine)[..., None]


def spots(c, colour, count, r0, r1, k=1.0, soft=1.0):
    d = dots(count, r0, r1, P, soft)
    return mix(c, colour, d * k), d


def food():
    out = {}
    # crust: blistered, browner on the high parts, floured in places
    bl = fbm(9, 4, P)
    c = base((0.30, 0.145, 0.045), 0.25, 0.22)
    c = mix(c, (0.085, 0.035, 0.012), np.clip(bl * 2.6, 0, 1) * 0.8)
    c = mix(c, (0.50, 0.33, 0.14), np.clip(-bl * 2.4, 0, 1) * 0.7)
    fl = np.clip(fbm(4, 5, P) * 3 - 0.8, 0, 1) * np.clip(fbm(130, 2, P) * 3, 0, 1)
    c = mix(c, (0.66, 0.58, 0.44), fl * 0.85)
    cr = cracks(6, 110, 2, P)
    out["crust"] = (mix(c, (0.55, 0.40, 0.19), cr * 0.8), 0.75, bl * 9 - cr * 5 + fbm(60, 3, P) * 2)
    c, d = spots(base((0.56, 0.42, 0.21), 0.12, 0.14), (0.24, 0.16, 0.07), 700, 1, 9, 0.85)
    out["crumb"] = (c, 0.9, -d * 8 + fbm(70, 3, P) * 3)
    c, d = spots(base((0.66, 0.45, 0.12), 0.10, 0.06), (0.38, 0.22, 0.05), 70, 3, 14, 0.9)
    out["cheese"] = (c, 0.55, -d * 9 + fbm(30, 3, P) * 1.5)
    c = base((0.40, 0.19, 0.045), 0.28, 0.14, 4)
    c, d = spots(c, (0.55, 0.47, 0.30), 260, 1, 4, 0.6)
    cr = cracks(16, 150, 2, P)
    out["rind"] = (mix(c, (0.10, 0.045, 0.012), cr * 0.8), 0.5, fbm(20, 4, P) * 4 - cr * 3)
    c = base((0.36, 0.130, 0.042), 0.4, 0.16, 5)
    fat = np.clip(1 - np.abs(fbm(5, 4, P)) * 9, 0, 1)
    c = mix(c, (0.52, 0.33, 0.14), fat * 0.6)
    c = mix(c, (0.090, 0.030, 0.012), np.clip(fbm(4, 5, P) * 3 - 0.3, 0, 1) * 0.65)
    out["ham"] = (c, 0.42, fbm(14, 4, P) * 5 + fbm(80, 2, P) * 1.5)
    c = base((0.36, 0.075, 0.048), 0.22, 0.14)
    fat = np.clip(1 - np.abs(fbm((3, 9), 4, P)) * 6, 0, 1)
    c = mix(c, (0.68, 0.52, 0.38), fat)
    out["meat"] = (c, 0.5, fbm(30, 3, P) * 2 + fat)
    c = base((0.23, 0.055, 0.022), 0.35, 0.2, 5)
    c, d = spots(c, (0.48, 0.34, 0.22), 420, 1, 6, 0.75)
    wr = np.abs(fbm((40, 7), 3, P))
    out["sausage"] = (c * (0.75 + np.clip(wr * 5, 0, 1) * 0.3)[..., None], 0.4, np.clip(wr * 5, 0, 1) * 5 + d * 2)
    y, x = np.mgrid[0:P, 0:P].astype(F)
    lines = np.sin((x / P * 30 + fbm(5, 3, P) * 1.6) * 6.283)
    c = base((0.45, 0.20, 0.045), 0.3, 0.1) * (1 + lines * 0.16)[..., None]
    c = mix(c, (0.62, 0.42, 0.18), np.clip(fbm(5, 4, P) * 3 - 0.5, 0, 1) * 0.6)
    out["onion"] = (c, 0.45, lines * 1.5 + fbm(20, 3, P) * 2)
    # herbs: small dried leaves lying every way
    c = base((0.040, 0.050, 0.018), 0.3, 0.3)
    h = np.zeros((P, P), F)
    im, hm = srgb(c).copy(), np.zeros((P, P), np.uint8)
    for _ in range(900):
        px, py = rng.integers(0, P, 2)
        a = rng.uniform(0, 180)
        tone = F((0.075, 0.105, 0.035)) * rng.uniform(0.45, 1.9) + F((rng.uniform(0, 0.05), 0, 0))
        col = [int(v) for v in srgb(tone)]
        for ox in (-P, 0, P):
            for oy in (-P, 0, P):
                cv2.ellipse(im, (int(px + ox), int(py + oy)), (int(rng.uniform(12, 30)), int(rng.uniform(4, 9))), a, 0, 360, col, -1, cv2.LINE_AA)
                cv2.ellipse(hm, (int(px + ox), int(py + oy)), (20, 6), a, 0, 360, int(rng.uniform(60, 255)), -1, cv2.LINE_AA)
    out["herb"] = ((im.astype(F) / 255) ** 2.2, 0.85, hm.astype(F) / 255 * 6)
    c = base((0.34, 0.045, 0.020), 0.2, 0.06)
    c = mix(c, (0.50, 0.37, 0.055), np.clip(fbm((7, 3), 4, P) * 3 + 0.1, 0, 1))
    c, d = spots(c, (0.62, 0.50, 0.20), 240, 1, 3, 0.7)
    c, d2 = spots(c, (0.09, 0.05, 0.018), 30, 2, 9, 0.8)
    out["apple"] = (c, 0.35, fbm(8, 3, P) * 2)
    c = base((0.17, 0.075, 0.020), 0.35, 0.1)
    im = srgb(c).copy()
    hm = np.zeros((P, P), np.uint8)
    for _ in range(90):
        px, py = rng.integers(30, P - 30, 2)
        kind = [(0.40, 0.14, 0.02), (0.45, 0.33, 0.14), (0.085, 0.030, 0.012), (0.09, 0.11, 0.03)][rng.integers(4)]
        pts = cv2.ellipse2Poly((int(px), int(py)), (int(rng.uniform(10, 30)), int(rng.uniform(8, 22))), int(rng.uniform(0, 180)), 0, 360, 55)
        cv2.fillConvexPoly(im, pts, [int(v) for v in srgb(F(kind))], cv2.LINE_AA)
        cv2.fillConvexPoly(hm, pts, 200, cv2.LINE_AA)
    c = (cv2.GaussianBlur(im, (0, 0), 1.2).astype(F) / 255) ** 2.2
    c, d = spots(c, (0.62, 0.42, 0.10), 260, 1, 5, 0.7)
    out["stew"] = (c, 0.18, cv2.GaussianBlur(hm, (0, 0), 3).astype(F) / 255 * 6 + d)
    veins = np.clip(1 - np.abs(fbm(6, 4, P)) * 10, 0, 1)
    c = base((0.20, 0.29, 0.085), 0.25, 0.08)
    out["cabbage"] = (mix(c, (0.50, 0.55, 0.28), veins * 0.8), 0.6, veins * 4)
    lines = np.sin((x / P * 14 + fbm(4, 3, P)) * 6.283)
    c = base((0.62, 0.52, 0.38), 0.12, 0.06) * (1 + lines * 0.07)[..., None]
    out["garlic"] = (mix(c, (0.36, 0.17, 0.16), np.clip(fbm(5, 4, P) * 3 - 0.3, 0, 1) * 0.55), 0.6, lines * 1.5)
    c, d = spots(base((0.46, 0.27, 0.12), 0.15, 0.08), (0.18, 0.08, 0.03), 380, 1, 4, 0.75)
    out["egg"] = (c, 0.4, fbm(120, 2, P))
    c, d = spots(base((0.66, 0.60, 0.47), 0.10, 0.12), (0.40, 0.33, 0.22), 800, 1, 3, 0.5)
    out["flour"] = (c, 0.95, fbm(12, 5, P) * 8)
    wr = np.abs(fbm((16, 16), 4, P))
    c = base((0.19, 0.095, 0.038), 0.35, 0.2)
    out["dried"] = (c * (0.6 + np.clip(wr * 4, 0, 1) * 0.6)[..., None], 0.6, np.clip(wr * 4, 0, 1) * 6)

    # Raw meat, again: dark muscle in bundles that all run one way, seams of fat between them and fine threads of it within.
    fib = fbm((70, 5), 4, P)
    bundle = fbm((7, 2), 4, P)
    c = base((0.205, 0.026, 0.020), 0.22, 0.10) * (1 + fib * 0.55 + bundle * 0.35)[..., None]
    c = mix(c, (0.090, 0.010, 0.010), np.clip(bundle * 2.4 - 0.25, 0, 1) * 0.6)
    fine_ = np.clip(1 - np.abs(fbm((34, 6), 4, P)) * 15, 0, 1) * np.clip(fbm(5, 3, P) * 3 + 0.25, 0, 1)
    c = mix(c, (0.46, 0.24, 0.175), fine_ * 0.55)
    seam = np.clip(1.15 - np.abs(fbm((5, 2), 5, P)) * 17, 0, 1) ** 0.7 * np.clip(fbm(3, 3, P) * 2.5 + 0.55, 0, 1)
    c = mix(c, (0.60, 0.44, 0.33), seam * 0.85)
    out["meat"] = (c, 0.34, fib * 3 + seam * 2.5 - np.clip(bundle, 0, 1) * 2)

    order = ["crust", "crumb", "cheese", "rind", "ham", "meat", "sausage", "onion", "herb", "apple", "stew", "cabbage",
             "garlic", "egg", "flour", "dried"]
    colour = np.zeros((N, N, 3), np.uint8)
    rough = np.zeros((N, N), F)
    normal = np.zeros((N, N, 3), np.uint8)
    for i, name in enumerate(order):
        y0, x0 = i // 4 * P, i % 4 * P
        c, r, h = out[name]
        colour[y0:y0 + P, x0:x0 + P] = srgb(c)
        rough[y0:y0 + P, x0:x0 + P] = r
        normal[y0:y0 + P, x0:x0 + P] = normals(h, 0.55)
    return colour, rough, normal


def main():
    rows = [floor, smoke, wool, pot, pewter, food, wax, flag]
    paint = np.zeros((2 * N, 4 * N, 4), np.uint8)
    relief = np.zeros((2048, 4096, 3), np.uint8)
    LOOK.mkdir(parents=True, exist_ok=True)
    thumbs = []
    for i, fn in enumerate(rows):
        c, a, n = fn()
        y, x = i // 4, i % 4
        paint[y * N:(y + 1) * N, x * N:(x + 1) * N, :3] = c[..., ::-1]
        paint[y * N:(y + 1) * N, x * N:(x + 1) * N, 3] = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
        relief[y * 1024:(y + 1) * 1024, x * 1024:(x + 1) * 1024] = cv2.resize(n, (1024, 1024), interpolation=cv2.INTER_AREA)[..., ::-1]
        cv2.imwrite(str(LOOK / f"{fn.__name__}.jpg"), cv2.resize(c, (1024, 1024), interpolation=cv2.INTER_AREA)[..., ::-1], [1, 90])
        thumbs.append(cv2.resize(c, (480, 480), interpolation=cv2.INTER_AREA))
        print(fn.__name__, "done", flush=True)
    cv2.imwrite(str(LOOK / "sheet.jpg"), np.vstack([np.hstack(thumbs[k:k + 4]) for k in (0, 4)])[..., ::-1])
    if "--look" not in sys.argv:
        # Under what tools/surfaces.py painted.
        paint = np.vstack([cv2.imread("art/town_paint.webp", cv2.IMREAD_UNCHANGED)[: 4 * N], paint])
        relief = np.vstack([cv2.imread("art/town_relief.jpg")[: 4 * 1024], relief])
        cv2.imwrite("art/town_paint.webp", paint, [cv2.IMWRITE_WEBP_QUALITY, 90])
        cv2.imwrite("art/town_relief.jpg", relief, [cv2.IMWRITE_JPEG_QUALITY, 90, cv2.IMWRITE_JPEG_SAMPLING_FACTOR,
                                                      cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])


if __name__ == "__main__":
    main()
