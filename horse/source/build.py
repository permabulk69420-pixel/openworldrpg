"""Run with Python 3.12, NumPy, SciPy, Pillow, scikit-image, fast-simplification xatlas and embreex."""

from math import cos, pi, sin
from pathlib import Path

import coat
import numpy as np
from model import export, meshes, unit
from rig import BONES, SIDES, chain_weights, pivot, smooth, weight
from scipy.interpolate import CubicSpline
from scipy.sparse import csr_matrix
from sculpt import BARREL, CREST, FACE, NECK, NECK_BASE, UP, face, profile, skin, width

OUT = Path(__file__).resolve().parents[1]


def body(v, t, i, idx, tex):
    # Preserve smooth normals across all the UV seams.
    normals = np.zeros_like(v)
    a, b, c = v[t].transpose(1, 0, 2)
    for col in range(3):
        np.add.at(normals, t[:, col], np.cross(b - a, c - a))
    # Diffuse the envelopes across neighbouring rings at the elbow and stifle.
    pairs = np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    rows = csr_matrix((np.ones(len(pairs)), pairs.T), shape=(len(v), len(v)))
    rows = rows.multiply(1.0 / rows.sum(axis=1)).tocsr()
    w = np.array([[row.get(k, 0.0) for k in BONES] for row in map(weight, v)])
    factor = smooth((v[:, 1] - 0.32) / 0.48)[:, None] * 0.62
    for _ in range(5):
        w += factor * (rows @ w - w)
    blend = [dict(zip(BONES, row)) for row in w]
    meshes["Bay"].add(v[i], idx, tex, [blend[j] for j in i], unit(normals)[i])


def head():
    m = meshes["Bay"]
    for s, side in SIDES:
        ear = "Ear" + side
        # Pointed pinnae, darker margins and recessed cups.
        outline = [
            (0.0, 0.038, 0.044),
            (0.046, 0.048, 0.033),
            (0.088, 0.041, 0.024),
            (0.123, 0.028, 0.016),
            (0.151, 0.012, 0.007),
            (0.162, 0.001, 0.001),
        ]
        rows = []
        for h, a, b in outline:
            rows.append(
                [
                    pivot(ear) + [s * (0.15 * h + 0.66 * h * h) + a * cos(t), h, 0.19 * h + b * sin(t)]
                    for t in np.linspace(0, 2 * pi, 13)
                ]
            )
        m.grid(rows, "ear", ear, wrap=True)
        rows = []
        for h, a, b in outline:
            w = 0 if h == 0 else 0.79 * a
            rows.append(
                [
                    pivot(ear)
                    + [
                        s * (0.15 * h + 0.66 * h * h) + w * t,
                        h,
                        0.19 * h + b * np.sqrt(1 - (w * t / a) ** 2) + 0.0035,
                    ]
                    for t in np.linspace(-1, 1, 5)
                ]
            )
        m.grid(rows, "sable", ear, flip=True)
        # Almond eyes, raised lids, pupil and small wet highlights.
        eye = face(s * 0.119, 0.157, 0.082)
        m.oval(eye, [0.014, 0.019, 0.03], "eye", "Head", 12, 7)
        m.oval(eye + [s * 0.012, 0, 0.003], [0.003, 0.009, 0.018], "black", "Head", 8, 4)
        m.oval(eye + [s * 0.014, 0.006, 0.009], [0.002, 0.0032, 0.0043], "glint", "Head", 6, 3)
        for sign in [-1, 1]:
            points = [
                eye + [s * (0.009 - 0.021 * q * q), sign * 0.017 * (1 - q * q) - 0.004 * q, 0.033 * q]
                for q in np.linspace(-1, 1, 9)
            ]
            m.tube(points, 0.0055 if sign == 1 else 0.004, "eyelid", "Head", 5)
        # Corner of mouth to incisors.
        lip = [face(s * (width(d, -0.011) - 0.002), d, -0.011) for d in np.linspace(0.49, 0.633, 9)]
        m.tube(lip, 0.004, "black", "Jaw", 5)
    m.oval(face(0, 0.598, -0.043), [0.066, 0.043, 0.048], "eyelid", "Jaw", 12, 5)


def feet():
    m = meshes["Bay"]
    for s, side in SIDES:
        for fore in (True, False):
            key = ("Hoof" if fore else "Foot") + side
            x, _, f = pivot(key)
            rows = []
            for y, w, h, off in [
                (0, 0.001, 0.002, 0.03),
                (0.004, 0.068, 0.076, 0.031),
                (0.016, 0.07, 0.08, 0.03),
                (0.076, 0.058, 0.062, 0.008),
                (0.106, 0.049, 0.049, 0),
                (0.11, 0.034, 0.035, 0),
            ]:
                rows.append([[x + w * cos(a), y, f + off + h * sin(a)] for a in np.linspace(0, 2 * pi, 15)])
            m.grid(rows, "hoof", key, wrap=True)
            m.tube(rows[3], 0.003, "sable", key, 4, closed=True, axis=(0, 1, 0))


def hair():
    m = meshes["Bay"]
    rng = np.random.default_rng(43)
    crest = profile(NECK)

    def top(d):
        return NECK_BASE + UP * d + CREST * crest(d)[1]

    def mane_weight(p):
        u = (p - NECK_BASE) @ UP
        return chain_weights(
            ["Chest", "Neck", "Crest", "Head"],
            [smooth(u / 0.23), smooth((u - 0.28) / 0.38), smooth((u - 0.685) / 0.14)],
        )

    # One swept crest, tapered overlapping locks and fine outer wisps.
    dlist = np.linspace(0.126, 0.81, 29)
    m.tube([top(d) - CREST * 0.028 for d in dlist], [(0.04, 0.024)] * len(dlist), "black", mane_weight, 7)
    for side in [-1, 1]:
        locks = []
        for d in np.linspace(0.167, 0.786, 36):
            length = (0.124 if side > 0 else 0.169) * (0.86 + 0.1 * sin(17 * d) + 0.041 * sin(139 * d))
            p = top(d)
            locks.append(
                [
                    p
                    + [
                        side * ((0.185 - 0.089 * d) * sin(t * 1.57) - 0.004) + 0.012 * sin(47 * d),
                        length * (0.098 * sin(t * 5.4) - t**1.85),
                        -length * (0.68 * t + 0.092 * sin(t * pi * 2)),
                    ]
                    for t in np.linspace(0, 1, 9)
                ]
            )
        m.grid(np.array(locks).transpose(1, 0, 2), "black", mane_weight, flip=side > 0)
    for i in range(84):
        d = 0.169 + 0.611 * (i // 2) / 41 + rng.uniform(-0.007, 0.007)
        p = top(d)
        side = 1 if i % 2 else -1
        slim = i % 3 == 0
        length = rng.uniform(0.164, 0.274) * (0.82 if side == 1 else 1.0) * (0.8 + 0.2 * sin((d - 0.17) * 5))
        back = rng.uniform(0.5, 0.89)
        wave = rng.uniform(-0.004, 0.021)
        w = rng.uniform(0.022, 0.034) if not slim else 0.006
        points, radii = [], []
        for t in np.linspace(0, 1, 8):
            spread = (0.187 - 0.089 * d) * sin(t * 1.57) - 0.005
            x = side * (spread + (0.008 if slim else 0) + wave * t**3) + 0.012 * sin(47 * d)
            y = length * (0.10 * sin(t * 5.4) - t**1.85) + 0.011 * sin(32 * d) * (1.0 - t) ** 3
            z = -length * (back * t + 0.066 * sin(t * pi * 2))
            points.append(p + [x, y, z])
            thick = w * (1.0 - 0.999 * t**3)
            radii.append((thick, 0.44 * thick))
        # Strips give the wisps a taper without spending triangles on an invisible underside.
        sheet = []
        for p, (w, h) in zip(points, radii):
            sheet.append([p + [side * h * (1 - u * u), 0.38 * w * u, w * u] for u in (-1.0, 0.0, 1.0)])
        m.grid(sheet, ["hair", "black", "silk", "hair", "black"][i % 5], mane_weight, flip=side > 0)
    # Wisps along the parting break up the outline from the rider's viewpoint.
    for i in range(18):
        d = 0.202 + 0.584 * i / 18
        p = top(d)
        points = []
        for t in np.linspace(0.0, 1.0, 7):
            points.append(
                p + [0.012 * sin(47 * d) - 0.03 + 0.082 * t, 0.026 * sin(pi * t) - 0.035 * t, -0.117 * t]
            )
        m.tube(
            points,
            [0.004, 0.009, 0.011, 0.012, 0.01, 0.007, 0.0005],
            "hair" if i % 3 else "silk",
            mane_weight,
            4,
        )
    for i in range(17):
        x = rng.uniform(-0.055, 0.055)
        length = rng.uniform(0.112, 0.191)
        points = []
        for a in np.linspace(0, 1, 10):
            d = -0.058 + length * a
            r = profile_face(d)[1] + 0.012 * (1.0 - a) + 0.007 * sin(pi * a)
            points.append(face(x - 0.031 * a + 0.016 * sin(a * 4), d, r))
        m.tube(points, np.linspace(0.012, 0.0008, 10), "silk" if i % 5 == 0 else "hair", "Head", 4)

    def tail_weight(p):
        return chain_weights(
            ["Dock", "Tail", "Brush"], [smooth((1.27 - p[1]) / 0.33), smooth((0.875 - p[1]) / 0.33)]
        )

    outline = np.array(
        [
            [0, 1.387, -0.844],
            [0, 1.358, -0.965],
            [0, 1.271, -1.036],
            [0, 1.119, -1.074],
            [0, 0.837, -1.11],
            [0, 0.618, -1.15],
            [0, 0.337, -1.182],
            [0, 0.195, -1.211],
        ]
    )
    m.tube(outline, [0.055, 0.076, 0.082, 0.074, 0.068, 0.061, 0.054, 0.014], "black", tail_weight, 9)
    for i in range(18):
        theta = i * 2 * pi / 18.0
        offsets = np.array(
            [[sin(theta) * a, 0, cos(theta) * a] for a in [0.015, 0.035, 0.05, 0.06, 0.064, 0.07, 0.078, 0.09]]
        )
        points = outline + offsets
        points[3:6, 2] += rng.uniform(-0.022, 0.028)
        points[-3:] += rng.uniform([-0.017, -0.03, -0.032], [0.017, 0.052, 0.032], size=(3, 3))
        points[-1, 1] = min(points[-2, 1] - 0.065, points[-1, 1] + rng.uniform(-0.041, 0.063))
        curve = CubicSpline(np.arange(8), points)
        t = np.linspace(0, 7, 12)
        m.tube(
            curve(t),
            np.interp(t, np.arange(8), [0.019, 0.026, 0.024, 0.023, 0.024, 0.021, 0.016, 0.0005]),
            ["hair", "black", "hair", "silk", "black"][i % 5],
            tail_weight,
            4,
        )


def bridle():
    m = meshes["Bridle"]
    # Noseband and browband shaped to the bridge of the face.
    for d in (0.032, 0.407):
        low, high, w = profile_face(d)
        pts = [
            face((w + 0.009) * sin(a), d, (high + low) * 0.5 + (0.011 + (high - low) * 0.5) * cos(a))
            for a in np.linspace(-2.5, 2.5, 21)
        ]
        m.tube(pts, [(0.014, 0.006)] * len(pts), "leather", "Head", 6, axis=(0, -0.8, 0.6))
        for sign in [-1, 1]:
            m.tube(np.array(pts) + [0, -0.008 * sign, 0.006 * sign], 0.0022, "welt", "Head", 4)
        if d < 0.1:
            for pt in pts[6:15:2]:
                m.oval(pt, [0.009, 0.011, 0.011], "brass", "Head", 7, 4)
    for s, side in SIDES:
        b = "Bit" + side
        bit = pivot(b)
        cheek = [
            face(s * x, d, r)
            for x, d, r in [
                (0.063, -0.058, -0.059),
                (0.108, -0.028, -0.032),
                (0.136, 0.041, -0.008),
                (0.146, 0.143, 0.003),
                (0.128, 0.223, 0.004),
                (0.106, 0.28, 0.002),
                (0.088, 0.37, -0.004),
                (0.091, 0.42, -0.012),
            ]
        ]
        cheek += [bit + [0, 0.026, -0.019]]
        m.tube(cheek, [(0.014, 0.006)] * len(cheek), "stitch", "Head", 7, axis=(0, 1, 0))
        m.tube(
            [
                cheek[1],
                face(s * 0.148, 0.08, -0.09),
                face(s * 0.148, 0.168, -0.08),
                face(s * 0.123, 0.24, -0.108),
                face(s * 0.086, 0.26, -0.126),
                face(0, 0.258, -0.132),
            ],
            0.009,
            "leather",
            "Head",
            6,
        )
        m.ring(bit, 0.034, "brass", b, 0.005)
        m.tube([bit + [0, 0, -0.034], bit * [0, 1, 1] + [0, 0, -0.032]], 0.007, "iron", b, 6, axis=(0, 1, 0))
        m.ring(cheek[2], 0.021, "brass", "Head", 0.004, 12)
        m.oval(cheek[2], [0.012, 0.017, 0.017], "gilt", "Head", 8, 4)
        for p in (cheek[5], cheek[7]):
            m.oval(p, [0.011, 0.012, 0.012], "brass", "Head", 7, 4)
        reins = meshes["Reins"]
        mid, end = "Bight" + side, "Grip" + side

        def pulls(p, bit=bit, b=b, mid=mid, end=end):
            t = min(1, max(0, (bit[2] - p[2]) / (bit[2] - pivot(end)[2])))
            return {b: (1 - t) ** 2, mid: 2 * t * (1 - t), end: t * t}

        strap = []
        for t in np.linspace(0, 1, 17):
            p = (1 - t) ** 2 * bit + 2 * t * (1 - t) * pivot(mid) + t * t * pivot(end)
            p[0] += s * 0.064 * sin(t * pi)
            p[2] -= 0.026 * (1 - t)
            strap.append(p)
        reins.tube(strap, [(0.005, 0.012)] * 17, "rein", pulls, 6)
        grip = pivot(end)
        reins.tube(
            [
                grip + [0, h, z]
                for h, z in [(-0.034, 0.065), (-0.01, 0.037), (0, 0), (-0.009, -0.05), (-0.031, -0.08)]
            ],
            [0.008, 0.014, 0.015, 0.014, 0.008],
            "cord",
            end,
            8,
        )
        reins.ring(grip + [0, -0.012, 0.036], 0.017, "brass", end, 0.003, 10, axis=2)


profile_face = profile(FACE)
barrel = profile(BARREL)


def blanket(f, t, pad):
    lo, hi, w = barrel(f)
    extra = 0.087 * smooth((-f - 0.275) / 0.18) + 0.054 * smooth((f - 0.253) / 0.12)
    return np.array(
        [
            (w * (1 - 0.10 * cos(t)) + pad + extra) * sin(t),
            0.5 * (lo + hi) + (0.5 * (hi - lo) + pad) * cos(t),
            f,
        ]
    )


def saddle():
    saddle = meshes["Saddle"]
    irons = meshes["Stirrups"]
    body = "Barrel"

    def layer(a, b, key, pad, radius, n):
        grid = []
        for f in np.linspace(a, b, n):
            angle = radius - 0.25 * (abs((f - 0.5 * (a + b)) / (0.5 * (b - a))) ** 6)
            grid.append([blanket(f, t, pad) for t in np.linspace(-angle, angle, 25)])
        saddle.grid(grid, key, body)
        return np.array(grid)

    cloth = layer(-0.507, 0.34, "weave", 0.024, 1.97, 19)
    for row in (cloth[0], cloth[-1]):
        saddle.tube(row, 0.008, "trim", body, 6, axis=(0, 0, 1))
    for s, side in SIDES:
        edge = cloth[:, 0 if s < 0 else -1]
        saddle.tube(edge, 0.008, "trim", body, 6)
        ribbon = []
        for p in edge:
            ribbon.append([p + [s * (0.012 + 0.24 * y), y, 0] for y in [0.008, 0.078]])
        saddle.grid(ribbon, "border", body, flip=s > 0)

        # A lozenge sewn onto the exposed corner of the saddlecloth.
        def patch(u, v, s=s):
            return blanket(-0.389 + u, s * (1.396 + v), 0.029)

        for size in [1.0, 0.71]:
            pts = [
                patch(u * size, v * size)
                for u, v in [(-0.072, 0), (0, 0.225), (0.072, 0), (0, -0.225), (-0.072, 0)]
            ]
            saddle.tube(pts, 0.004, "trim", body, 5, closed=True)
        saddle.oval(patch(0, 0), [0.012, 0.018, 0.018], "brass", body, 8, 4)
        saddle.tube(edge + [s * 0.031, 0.078, 0], 0.005, "trim", body, 5)
        # Girth under the belly, saddle skirts and side stitching.
        strap = [blanket(0.193, t, 0.016 + 0.028 * smooth((2.1 - t) / 0.6)) for t in np.linspace(1.24, pi, 13)]
        saddle.tube([p * [s, 1, 1] for p in strap], [(0.053, 0.013)] * 13, "leather", body, 8, axis=(0, 0, 1))
        rows = []
        for t, w in [
            (0.33, 0.252),
            (0.51, 0.269),
            (0.80, 0.28),
            (1.15, 0.269),
            (1.46, 0.245),
            (1.56, 0.17),
            (1.593, 0.073),
        ]:
            rows.append([blanket(0.035 + w * a, t * s, 0.06) for a in np.linspace(-1, 1, 11)])
        saddle.grid(rows, "leather", body, flip=s > 0)
        path = [row[0] for row in rows] + rows[-1][1:-1] + [row[-1] for row in rows[::-1]]
        saddle.tube(path, 0.008, "welt", body, 5)
        # Leather hangers, brass rosettes and forged stirrup irons.
        for f in [-0.18, 0.187]:
            p = blanket(f, 0.95 * s, 0.069)
            saddle.ring(p, 0.031, "brass", body, 0.006, 12)
            saddle.oval(p, [0.013, 0.018, 0.018], "brass", body, 8, 4)
        hanger = [
            [s * x, h, f]
            for x, h, f in [
                (0.195, 1.507, 0.105),
                (0.27, 1.442, 0.103),
                (0.342, 1.375, 0.103),
                (0.39, 1.289, 0.101),
                (0.405, 1.192, 0.096),
                (0.432, 1.029, 0.071),
                (0.43, 0.929, 0.061),
            ]
        ]
        irons.tube(hanger, [(0.024, 0.009)] * len(hanger), "stitch", body, 8, axis=(0, 0, 1))
        buckle = np.array(hanger[3]) + [s * 0.01, 0, 0]
        rim = [
            buckle + [-s * h * 0.34, h, z]
            for h, z in [(0.024, 0.029), (0.024, -0.029), (-0.024, -0.029), (-0.024, 0.029), (0.024, 0.029)]
        ]
        irons.tube(rim, 0.005, "brass", body, 5, closed=True)
        irons.tube([buckle + [0, 0, -0.027], buckle + [0, 0, 0.027]], 0.004, "brass", body, 5)
        tip = np.array(hanger[-1])
        irons.ring(tip, 0.023, "brass", body, 0.006, 12)
        irons.tube(
            [
                tip + [0, y, z]
                for y, z in [
                    (-0.019, 0),
                    (-0.038, 0.041),
                    (-0.087, 0.069),
                    (-0.152, 0.075),
                    (-0.172, 0.069),
                    (-0.172, -0.069),
                    (-0.152, -0.075),
                    (-0.087, -0.069),
                    (-0.038, -0.041),
                    (-0.019, 0),
                ]
            ],
            0.011,
            "iron",
            body,
            7,
        )
        irons.tube(
            [tip + [0, -0.17, z] for z in [-0.08, -0.075, 0.075, 0.08]],
            [(0.002, 0.002), (0.038, 0.012), (0.038, 0.012), (0.002, 0.002)],
            "iron",
            body,
            8,
        )
    # Raised cantle and pommel, dipped seat between them.
    rows = []
    for f, h, w, crown in [
        (-0.369, 1.445, 0.187, 0.09),
        (-0.352, 1.655, 0.209, 0.119),
        (-0.318, 1.716, 0.214, 0.128),
        (-0.279, 1.707, 0.207, 0.119),
        (-0.233, 1.594, 0.197, 0.083),
        (-0.177, 1.562, 0.186, 0.058),
        (-0.056, 1.551, 0.181, 0.052),
        (0.063, 1.562, 0.161, 0.062),
        (0.133, 1.589, 0.159, 0.071),
        (0.18, 1.697, 0.175, 0.11),
        (0.218, 1.702, 0.175, 0.11),
        (0.25, 1.674, 0.171, 0.117),
        (0.272, 1.505, 0.153, 0.058),
    ]:
        rows.append([[a * w, h - crown * a * a, f + 0.029 * a * a] for a in np.linspace(-1, 1, 15)])
    # Round the lip of the seat and turn the edge under the leather.
    rows = CubicSpline(np.arange(len(rows)), rows, axis=0)(np.linspace(0, len(rows) - 1, 25))
    saddle.grid(rows, "seat", body)
    for s in [-1, 1]:
        path = [row[0 if s < 0 else -1] for row in rows]
        saddle.grid([[p, [p[0] * 0.75, 1.391, p[2]]] for p in path], "leather", body, flip=s < 0)
        saddle.tube(path, 0.009, "edge", body, 6)
    for row in (rows[4], rows[-5]):
        saddle.tube(row, 0.012, "welt", body, 7, axis=(0, 1, 0))
        for p in row[2:-1:2]:
            saddle.oval(p, [0.007, 0.014, 0.013], "brass", body, 6, 4)


def finish():
    head()
    hair()
    feet()
    bridle()
    saddle()
    export(OUT / "courser.glb")


if __name__ == "__main__":
    v, t = skin()
    i, idx, tex = coat.unwrap(v, t)
    coat.paint(v[i], tex, idx, OUT / "bay.jpg")
    body(v, t, i, idx, tex)
    finish()
