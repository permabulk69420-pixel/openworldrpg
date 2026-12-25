"""Bake grain, worn paint, leather and forged steel directly into the shared UV atlas."""

import numpy as np
from mesh import OUT, PAD, SIZE, TILES
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates

rng = np.random.default_rng(1407)
TAU = 2 * np.pi


def noise(x, y):
    x, y = np.broadcast_arrays(x, y)
    x, y = x - x.min(), y - y.min()
    samples = rng.normal(size=(int(y.max()) + 5, int(x.max()) + 5)).astype("f")
    return map_coordinates(samples, [y + 1, x + 1], order=3, mode="reflect")


def cloud(x, y):
    return sum(noise(x * k, y * k) / k**0.69 for k in [1, 2, 4, 8, 16])


def sat(a):
    return np.clip(a, 0, 1)


def line(a, width):
    return np.exp(-np.square(a / width))


def mix(a, b, t):
    return a + (np.asarray(b) - a) * sat(t)[..., None]


def scratches(u, count, length, width):
    # Sparse sharp cuts with a little intermittent, chipped paint along the torn edge.
    h, w = u.shape
    layer = Image.new("L", (w, h))
    pen = ImageDraw.Draw(layer)
    for _ in range(count):
        x, y = rng.uniform([0, 0], [w, h])
        a = rng.choice([0.5, 2.3, 1.62]) + rng.normal() * 0.27
        dx, dy = np.array([np.cos(a), np.sin(a)]) * rng.exponential(length)
        pen.line((x, y, x + dx, y + dy), int(rng.uniform(55, 255)), max(1, round(width * rng.random())))
    return gaussian_filter(np.asarray(layer).astype("f") / 255, 0.52)


def board(u, v, front):
    # Coordinates in the shield frame. Keep the same plank seams on the two faces.
    x, y = (u - 0.5) * (640 if front else -640), (v - 0.5) * 640
    r = np.hypot(x, y)
    a = np.arctan2(y, x)
    grit = rng.normal(size=u.shape).astype("f")
    erode = cloud(x * 0.14, y * 0.14)
    scuffs = scratches(u, 310, 27, 2.1)
    n = cloud(x * 0.021, y * 0.021)
    seams = np.array([-251.0, -169.0, -80.0, 8.0, 91.0, 174.0, 243.0])
    plank = np.searchsorted(seams, x)
    gap = np.min([abs(x - s) for s in seams], axis=0) + 0.125 * erode
    # Cathedral grain, small knots, open pores and medullary rays in the oak.
    X = x + plank * 89 + 2.5 * noise(x / 90, y / 135) + 0.7 * noise(x / 43, y / 68)
    knots = np.zeros_like(u)
    for k, l, s in [(-202, 72, 11), (42, 175, 8), (112, -83, 5), (-60, -226, 7), (219, -101, 14), (-119, 130, 4)]:
        d = np.hypot(x - k, (y - l) * 0.71) / s
        X += (x - k) * 2.6 * line(d, 1.85)
        knots += line(d, 0.78) + 0.4 * line(d - 1, 0.18)
    f = X + 0.28 * noise(X / 10, y / 16) + 0.09 * n
    slow = noise(f / 12, y / 120)
    ring = np.sin(f * 1.28 + slow * 4.1 + noise(f / 6, y / 69) * 1.25)
    pores = sat((noise(f * 1.25, y / 5) - 0.78) * 1.8)
    fibre = noise(f * 0.63, y / 83) + 0.63 * noise(f * 1.33, y / 17)
    flake = sat((noise(f / 3.8, y * 1.45) - 1.25) * 1.5)
    grade = np.array([2, -7, 4, 14, -6, 11, -12, 4])[plank]
    grain = 18 * slow + 10 * fibre + 6 * ring - 14 * sat((ring - 0.68) * 3) - 24 * pores + 16 * flake
    damage = n * 5 + grit * 3.3 + erode * 3 - 60 * knots
    oak = np.array([139.0, 87.0, 48.0]) + (grade + damage + grain)[..., None] * [1.0, 0.86, 0.65]
    oak += slow[..., None] * [3, -2, -2]
    relief = 0.064 * fibre + 0.064 * ring - 0.097 * pores + 0.018 * grit + 0.023 * erode - 0.26 * knots
    joint = sat((1.8 - gap) / 1.7)
    relief -= 1.15 * joint
    ao = (1 - 0.74 * sat(1.62 - gap)) * (1 - 0.24 * line(gap, 3.6))
    if front:
        # Eight long and eight short, hand-painted points. A narrow outline survives in the recesses.
        rr = r + 0.72 * n + 0.46 * erode
        ang = a + (0.62 * n + 0.28 * erode) / np.maximum(30, r)
        delta = (ang + TAU / 16) % (TAU / 8) - TAU / 16
        cross = rr * abs(np.sin(delta))
        length = rr * np.cos(delta)
        major = (266 - length) * 0.292 - cross
        minor = (192 - rr * np.cos(TAU / 16 - abs(delta))) * 0.265 - rr * np.sin(TAU / 16 - abs(delta))
        ray = np.maximum(major, minor)
        outline = np.maximum(np.maximum(3.1 - abs(ray + 7), 2.1 - abs(rr - 277)), 2.4 - abs(rr - 135))
        paint = mix(np.array([133.0, 33.0, 24.0]), [207, 144, 60], sat(outline + 0.45))
        paint = mix(paint, [222, 200, 151], sat(ray + 0.5))
        paint += (grade * 0.37 + damage * 0.95 + grain * 0.43)[..., None]
        # Thinly applied, with more exposed timber at the ironwork and on raised grain.
        stress = line(rr - 289, 15) + line(rr - 122, 10) + 0.72 * line(gap, 2)
        chips = sat(
            (erode * 0.49 + 0.47 * noise(x * 0.42, y * 0.14) + grit * 0.22 + stress * 1.53 + n * 0.29 - 1.67) * 3.1
        )
        chips = sat(chips + scuffs * (1.5 + 0.55 * grit))
        color = mix(paint, oak + [29, 25, 17], chips)
        relief += 0.12 * (1 - chips) + 0.052 * sat(ray + 0.5)
        ao *= (1 - 0.57 * line(r - 121, 6)) * (1 - 0.28 * line(r - 125, 14))
        rough = 0.71 + 0.07 * n + 0.05 * chips
    else:
        color = oak + scuffs[..., None] * [54, 55, 48]
        # Shadows left by the inner ring, the iron straps, and the handle itself.
        ao *= 1 - 0.46 * line(r - 83, 7)
        ao *= 1 - 0.43 * line(x, 21) * sat((211 - abs(y)) / 16) * sat((abs(y) - 92) / 17)
        ao *= 1 - 0.19 * line(x, 48) * line(y, 133)
        for i in range(8):
            t = TAU * (i + 0.5) / 8
            ao *= 1 - 0.65 * line(np.hypot(x - 104 * np.cos(t), y - 104 * np.sin(t)), 10)
        rough = 0.79 + 0.05 * n
    ao *= (1 - 0.58 * line(r - 292, 5)) * (1 - 0.26 * line(r - 292, 19))
    relief -= 0.21 * scuffs
    return color * ao[..., None], relief, rough, 640, 640


def hide(u, v):
    # Overlapping strips spiral around the grip, with a double impressed edge.
    speck = cloud(95 * u, 139 * v)
    scuff = cloud(12 * u, 14 * v)
    phase = (v * 14 - u + 0.018 * scuff + 0.009 * speck) % 1.0
    ridge = line(phase - 0.22, 0.15)
    gap = line(phase - 0.09, 0.062) + 0.5 * line(phase - 0.89, 0.038)
    edge = line(phase - 0.31, 0.044) + line(phase - 0.82, 0.04)
    d = 0.28 * np.cos(TAU * phase) + 0.17 * ridge - 0.54 * gap - 0.052 * edge + 0.05 * speck
    worn = 15 * scuff + 7 * speck + 29 * ridge - 42 * gap - 22 * edge + 7 * np.cos(TAU * phase)
    leather = np.array([103.0, 47.0, 26.0]) + worn[..., None] * [1.0, 0.78, 0.51]
    return leather, d, 0.62 + 0.044 * speck - 0.108 * ridge, 112, 132


def metal(u, v, key):
    hammer = noise(u * 34, v * 19)
    mottled = cloud(9 * u, 6 * v)
    patina = cloud(35 * u, 24 * v)
    grit = rng.normal(size=u.shape).astype("f")
    pits = sat((patina + 0.39 * grit - 1.61) * 2.5)
    scores = scratches(u, 380, 13, 1.5)
    polish = 0.46
    strength = 0.055
    scale = (410, 165)
    stain = 10 * mottled + 7 * patina + 5 * grit - 37 * pits - 26 * scores
    base = [106.0, 109.0, 111.0]
    tone = 0
    d = 0
    if key == "blade":
        x = abs(u * 2 - 1)
        y = 68 + v * 817
        scale = (52, 817)
        # Sharpening and draw-filing both leave fine lines along the blade.
        bars = noise(u * 87, v * 12)
        cut = noise(u * 142, v * 40)
        hollow = sat((0.351 - x) * 50) * sat((706 - y) / 50)
        lip = line(x - 0.373, 0.015) * sat((706 - y) / 50)
        edge = sat((x - 0.895) * 94)
        polish = 0.305 + 0.102 * hollow - 0.075 * edge
        tone = 43 + 6 * bars + 5 * cut - 37 * hollow + 24 * lip + 47 * edge - 37 * line(y - 74, 13)
        stain = stain * 0.49 - 36 * scores + 3 * grit
        strength = 0.009
        d = bars * 0.0027 + cut * 0.0022
        # A struck lozenge and split stem just above the cross.
        X, Y = x * 25.0, y - 121
        stamp = np.minimum(abs(X + abs(Y) * 0.72 - 3.86), np.hypot(X, np.maximum(0, abs(Y + 4) - 4)))
        stamp = np.minimum(stamp, np.hypot(np.maximum(X - 2.4, 0), Y + 7.7))
        mark = sat((0.89 - stamp) * 2.0)
        tone -= 101 * mark
        d -= 0.13 * mark
    elif key == "guard":
        scale = (230, 80)
        xx = abs(2 * u - 1) * 114.3
        # Two narrow file cuts on the ends of the cross.
        cuts = line(xx - 91.7, 0.61) + line(xx - 95.8, 0.54)
        along = noise(u * 5, v * 125)
        bevel = (v * 4 + 0.5) % 1 - 0.5
        tone = 12 - 60 * cuts + 20 * sat((xx - 93) / 18) + 4 * along + 35 * sat((abs(bevel) - 0.275) * 8)
        tone -= 21 * line(xx, 25) * line(bevel, 0.14)
        d = 0.01 * along
        strength = 0.029
    elif key == "wheel":
        scale = (125, 42)
        rings = line(v - 0.302, 0.026) + line(v - 0.627, 0.023)
        tone = 17 + 33 * line(v - 0.79, 0.07) - 46 * rings - 24 * line(v, 0.26) + 6 * noise(u * 4, v * 92)
        strength = 0.024
    elif key == "boss":
        scale = (365, 186)
        # Turned bevels and an irregular, cold-hammered surface.
        radial = noise(u * 5, v * 127)
        tone = -7 + 6 * radial + 12 * hammer + 23 * line(v - 0.602, 0.035) - 25 * line(v - 0.73, 0.022)
        tone += 33 * line(v - 0.933, 0.027) + 15 * line(v - 0.666, 0.018)
        at = np.hypot(((u * 8) % 1 - 0.5) * 82, (v - 0.801) * 186)
        tone -= 51 * line(at, 11)
        d = 0.021 * radial
        strength = 0.047
    elif key == "rim":
        scale = (486, 93)
        t = np.minimum(v, 1 - v)
        stripes = line(t - 0.068, 0.018) + line(t - 0.302, 0.029) + 0.45 * line(t - 0.424, 0.04)
        tone = -18 + stripes * 57 + 11 * line(t - 0.38, 0.031) + 4 * noise(u * 7, v * 113)
        at = np.hypot(((u * 6) % 1 - 0.5) * 80, (t - 0.162) * 93)
        tone -= 53 * line(at, 9)
        tone -= 23 * line(t - 0.109, 0.015)
    elif key == "bracket":
        scale = (86, 190)
        tone = -19 + 7 * noise(u * 72, v * 3)
        strength = 0.035
    elif key == "pin":
        base = mix(np.array([177.0, 119.0, 51.0]), [115.0, 110.0, 105.0], sat((v - 0.48) * 22))
        scale = (57, 30)
        tone = 42 * line(v - 0.29, 0.044) - 28 * line(v - 0.46, 0.04)
        stain *= 0.85
        strength = 0.015
    variation = (stain + tone)[..., None]
    color = base + variation + (sat(mottled - 1.0) * sat(patina + 0.2))[..., None] * [13.0, -1.0, -10.0]
    height = d + strength * (0.88 * hammer + 0.45 * patina + 0.25 * grit - 0.63 * pits - 0.9 * scores)
    rough = polish - 0.0017 * variation[..., 0] + 0.04 * patina
    return color, height, rough, *scale


def bake():
    rgb = np.full((SIZE, SIZE, 3), 85, "uint8")
    relief = np.full_like(rgb, 128)
    for name, (x, y, w, h) in TILES.items():
        u, v = np.meshgrid(
            (np.arange(w, dtype="f") + 0.5 - PAD) / (w - 2 * PAD),
            (np.arange(h, dtype="f") + 0.5 - PAD) / (h - 2 * PAD),
        )
        if name in ["face", "back"]:
            tile = board(u, v, name == "face")
        elif name == "hide":
            tile = hide(u, v)
        else:
            tile = metal(u, v, name)
        color, z, rough, du, dv = tile
        # Encode the tangent normal's two signed components and roughness in RGB.
        gy, gx = np.gradient(z, dv / (h - 2 * PAD), du / (w - 2 * PAD))
        s = 0.5 / np.sqrt(1 + gx * gx + gy * gy)
        pack = np.stack((0.5 - gx * s, 0.5 + gy * s, np.clip(rough, 0.18, 0.96)), axis=-1)
        rgb[y : y + h, x : x + w] = np.clip(color, 10, 247)
        relief[y : y + h, x : x + w] = np.round(pack * 255)
    for name, pixels in [("finish", rgb), ("surface", relief)]:
        Image.fromarray(pixels).save(OUT / (name + ".jpg"), quality=95, subsampling=0, optimize=True)


if __name__ == "__main__":
    bake()
