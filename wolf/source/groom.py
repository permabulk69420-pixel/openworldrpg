"""Sparse skinned fur strips using a shared cutout. The atlas supplies underfur between strips."""

from math import cos, pi, sin

import numpy as np
from coat import comb, smooth, winter_coat
from model import meshes, unit
from PIL import Image, ImageDraw
from rig import SIDES, chain_weights, pivot, weight
from scipy.interpolate import CubicSpline


def fibers(path):
    rng = np.random.default_rng(957)
    sheet = Image.new("RGBA", (1024, 1024), (202, 202, 202, 0))
    draw = ImageDraw.Draw(sheet)
    for row in range(2):
        for col in range(4):
            # Broad base, with finer, scattered outer hairs of varying lengths.
            for k in range(12):
                u = rng.uniform(-0.82, 0.82)
                high = rng.uniform(0.39, 0.94) * (1 - 0.38 * u * u)
                curve = rng.uniform(-0.17, 0.17)
                for _ in range(4):
                    x = u + rng.normal() * 0.077
                    tip = min(0.98, high * rng.uniform(0.68, 1.18))
                    sway = curve + rng.normal() * 0.083
                    light = int(rng.uniform(126, 255))
                    points = []
                    for t in np.linspace(0.0, 1.0, 10):
                        dx = x * (1.0 - 0.35 * t) + sway * t + 0.043 * sin(6 * t + 0.36 * col)
                        a = 256 * col + 128 + dx * 116
                        b = 512 * row + 16 + 480 * tip * t
                        points.append((np.clip(a, 256 * col + 9, 256 * col + 246), b))
                    draw.line(
                        points,
                        fill=(light, light, light, int(rng.integers(120, 255))),
                        width=int(rng.integers(2, 4)),
                    )
            for _ in range(9):
                x = rng.uniform(-0.92, 0.92)
                length = rng.uniform(0.54, 0.98)
                dx = rng.uniform(-0.15, 0.15)
                val = int(rng.uniform(164, 256))
                pts = [
                    (256 * col + 128 + (x * (1 - 0.29 * t) + dx * t) * 115, 512 * row + 24 + 470 * length * t)
                    for t in np.linspace(0.0, 1.0, 7)
                ]
                draw.line(pts, fill=(val, val, val, 255), width=2)
    sheet.resize((512, 512), Image.Resampling.LANCZOS).save(path)


def tail_weight(p):
    return chain_weights(
        ["Dock", "Tail", "Brush"], [smooth((0.67 - p[1]) / 0.214), smooth((0.49 - p[1]) / 0.239)]
    )


def tail(t):
    y, z, r = curve(t)
    dy, dz, _ = curve(t, 1)
    return np.array([0, y, z]), r, unit([0, dy, dz])


curve = CubicSpline(
    np.linspace(0, 1, 6),
    [
        (0.682, -0.488, 0.044),
        (0.635, -0.617, 0.067),
        (0.526, -0.69, 0.075),
        (0.379, -0.754, 0.079),
        (0.253, -0.839, 0.052),
        (0.205, -0.941, 0.001),
    ],
)


def groom(v, tri):
    rng = np.random.default_rng(897)
    m = meshes["Guard"]
    colors = []

    def strip(p, n, d, length, w, color, bones, rise=0.28):
        # Root beneath the skin, curved midsection, free tip. Use the
        # surface normal at the root for continuous lighting on both sides.
        tangent = unit(d - n * (n @ d))
        side = unit(np.cross(n, tangent))
        side = unit(side + n * rng.uniform(-0.51, 0.51))
        offset = side * rng.uniform(-0.23, 0.23) * length
        tile = int(rng.integers(8))
        xyz, tex, shade = [], [], []
        tint = np.clip(np.asarray(color) * rng.uniform(0.92, 1.06) / 255.0, 0.044, 1.0) ** 2.2
        for j, t in enumerate((0.0, 0.48, 1.0)):
            center = (
                p
                + length * t * tangent
                + n * (-0.004 + length * rise * (1.0 - (1.0 - t) ** 1.35))
                + offset * t * t
            )
            for s in [-1, 1]:
                xyz.append(center + side * w * s * (0.49 - 0.054 * t))
                tex.append(((tile % 4 + 0.5 + s * 0.482) / 4, (tile // 4 + 0.026 + 0.944 * t) * 0.5))
                shade.append([*np.clip(tint * (0.72 + 0.31 * t), 0.0, 1.0), 1.0])
        idx = [[0, 2, 1], [2, 3, 1], [2, 4, 3], [4, 5, 3]]
        m.add(xyz, idx, tex, bones, np.tile(n, (6, 1)))
        colors.extend(shade)

    a, b, c = v[tri].transpose(1, 0, 2)
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    ids = rng.choice(len(tri), 4600, p=area / area.sum())
    coords = rng.dirichlet(np.ones(3), size=len(ids))
    pts = np.einsum("ij,ijk->ik", coords, v[tri[ids]])
    normals = unit(np.cross(b[ids] - a[ids], c[ids] - a[ids]))
    tones = winter_coat(pts.astype("f"))
    for p, n, d, tint in zip(pts, normals, comb(pts), tones):
        x, y, z = p
        if y < 0.31 or z > 0.649 or (z > 0.59 and abs(x) < 0.115 and y < 0.946):
            continue
        long = y > 0.51 and z > 0.19
        cheek = z > 0.44 and y > 0.76 and abs(x) > 0.095
        chance = 0.79 if long else 0.35
        if not cheek and rng.random() > chance:
            continue
        if cheek:
            d = unit([np.sign(x) * 0.54, -0.62, -0.76])
        scale = 0.074 if cheek else 0.084 if long else 0.052
        if z > 0.56 or y < 0.41:
            scale *= 0.53
        if y > 0.926 and not cheek:
            scale *= 0.46
        length = rng.uniform(0.67, 1.27) * scale
        w = rng.uniform(0.25, 0.48) * length
        if z > 0.57 and y > 0.86 or z > 0.51 and y > 0.968:
            continue
        strip(p, n, d, length, w, tint, weight, 0.31 if cheek else 0.201)
    # Tail tapers to a black tip. Off-axis cards catch the side light.
    for start, end, col in [(0, 0.76, "smoke"), (0.76, 1, "tip")]:
        pts = [tail(t) for t in np.linspace(start, end, 12)]
        meshes["Pelt"].tube([p for p, _, _ in pts], [r for _, r, _ in pts], col, tail_weight, 13)
    for _ in range(490):
        t = rng.uniform(0.068, 0.956)
        center, r, d = tail(t)
        a = rng.uniform(0, pi * 2)
        n = np.array([cos(a), d[2] * sin(a), -d[1] * sin(a)])
        color = np.array([112, 106, 98]) - n[1] * 53
        if t + rng.uniform(-0.055, 0.055) > 0.685:
            color = np.array([57, 53, 49])
        strip(
            center + n * r, n, d, rng.uniform(0.09, 0.15), rng.uniform(0.028, 0.049), color, tail_weight, 0.285
        )
    for s, side in SIDES:
        ear = "Ear" + side
        for _ in range(64):
            h = rng.uniform(0.009, 0.131)
            u = rng.choice([-1.0, 1.0]) * rng.uniform(0.48, 0.86)
            w = 0.059 - 0.039 * (h / 0.134) ** 1.8
            p = pivot(ear) + [s * (0.225 * h + u * w), h, 0.035 - 0.305 * h - 0.014 * u]
            strip(
                p,
                unit([s * u * 0.4, 0, 1]),
                unit([-s * u, 0.54, 0.3]),
                rng.uniform(0.016, 0.038),
                rng.uniform(0.009, 0.016),
                [179, 157, 122] if u > 0 else [210, 197, 171],
                ear,
                0.35,
            )
    m.colors = np.asarray(colors)
