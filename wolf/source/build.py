"""Run with Python 3.12, NumPy, SciPy, Pillow, scikit-image, fast-simplification, xatlas and embreex."""

from math import cos, pi, sin
from pathlib import Path

import coat
import numpy as np
from model import export, meshes, unit
from rig import BONES, SIDES, chain_weights, pivot, smooth, weight
from scipy.interpolate import CubicSpline
from scipy.sparse import csr_matrix
from sculpt import WIDTH, skin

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
    factor = smooth((v[:, 1] - 0.13) / 0.32)[:, None] * 0.62
    for _ in range(5):
        w += factor * (rows @ w - w)
    blend = [dict(zip(BONES, row)) for row in w]
    meshes["Pelt"].add(v[i], idx, tex, [blend[j] for j in i], unit(normals)[i])


def head():
    m = meshes["Pelt"]
    m.tube(
        [(0, 0.884, 0.837), (0, 0.882, 0.876), (0, 0.883, 0.899), (0, 0.882, 0.907)],
        [[0.046, 0.031], [0.057, 0.037], [0.043, 0.028], [0.001, 0.001]],
        "nose",
        "Head",
        16,
    )
    # Lower jaw and gums, canine teeth and incisors.
    m.tube(
        [
            (0, 0.818, 0.573),
            (0, 0.803, 0.662),
            (0, 0.804, 0.736),
            (0, 0.803, 0.811),
            (0, 0.81, 0.844),
            (0, 0.811, 0.86),
        ],
        [[0.056, 0.03], [0.071, 0.043], [0.058, 0.038], [0.05, 0.033], [0.036, 0.025], [0.001, 0.001]],
        "chest",
        "Jaw",
        14,
    )
    for sign, bone in [(1, "Jaw"), (-1, "Head")]:
        h = 0.823 if sign > 0 else 0.834
        m.oval((0, h, 0.758), (0.063, 0.017, 0.109), "lip", bone, 14, 5)
        m.oval((0, h + 0.006 * sign, 0.761), (0.056, 0.015, 0.096), "gum", bone, 12, 5)
        for a in range(-2, 3):
            f = 0.848 - 0.002 * a * a
            m.tube(
                [
                    (a * 0.009, h + 0.008 * sign, f),
                    (a * 0.009, h + 0.024 * sign, f),
                    (a * 0.009, h + 0.026 * sign, f),
                ],
                [0.006, 0.004, 0.0004],
                "bone",
                bone,
                5,
            )
        for s, side in SIDES:
            f = 0.817 - 0.017 * (sign < 0)
            m.tube(
                [
                    (s * 0.04, h + 0.005 * sign, f),
                    (s * 0.041, h + 0.024 * sign, f),
                    (s * 0.042, h + 0.046 * sign, f - 0.009),
                ],
                [0.011, 0.008, 0.0004],
                "bone",
                bone,
                7,
            )
            for i in range(5):
                f = 0.768 - i * 0.016
                m.tube(
                    [(s * 0.047, h + 0.007 * sign, f), (s * 0.048, h + (0.03 - 0.001 * i) * sign, f - 0.006)],
                    [0.01, 0.0006],
                    "bone",
                    bone,
                    5,
                )
    m.oval((0, 0.842, 0.749), (0.039, 0.012, 0.081), "tongue", "Jaw", 12, 5)
    for s, side in SIDES:
        m.oval((0.032 * s, 0.886, 0.901), (0.014, 0.009, 0.006), "pupil", "Head", 9, 5)
        m.tube(
            [
                (0.053 * s, 0.878, 0.884),
                (0.044 * s, 0.894, 0.898),
                (0.032 * s, 0.896, 0.901),
                (0.019 * s, 0.893, 0.906),
            ],
            [0.003, 0.004, 0.003, 0.001],
            "charcoal",
            "Head",
            6,
        )
        for i in range(3):
            for j in range(4 - i):
                m.oval(
                    (s * (0.0645 + 0.001 * i), 0.857 - 0.007 * i, 0.782 + 0.012 * j + 0.006 * i),
                    (0.0021, 0.0019, 0.0023),
                    "whisker",
                    "Head",
                    5,
                    3,
                )
        # Almond-shaped eyes with black lids, amber irises and tear line.
        pos = np.array([0.0815 * s, 0.914, 0.663])
        outward = np.array([s * 0.49, 0, 0.872])
        right = np.array([s * 0.872, 0.21, -0.49])
        up = np.array([0, 1, 0])
        m.oval(pos, [0.021, 0.014, 0.018], "ink", "Head", 12, 6)
        for offset, r, key in [(0.011, 0.0115, "gold"), (0.014, 0.009, "honey"), (0.019, 0.0068, "pupil")]:
            m.oval(pos + outward * offset, [r, r, r * 0.72], key, "Head", 10, 6)
        m.oval(pos + outward * 0.0238 + up * 0.0035 - right * 0.0024, [0.0017] * 3, "glint", "Head", 6, 4)
        for sign in (1, -1):
            points = [
                pos + right * 0.026 * t + up * (0.011 * sign * (1 - t * t)) + outward * (0.013 - 0.011 * t * t)
                for t in np.linspace(-1.0, 1.0, 9)
            ]
            m.tube(
                points,
                [0.001, 0.003, 0.0033, 0.004, 0.004, 0.004, 0.0035, 0.003, 0.001],
                "ink",
                "Head",
                5,
                axis=up,
            )
        # Pinnae. The inner shell slopes away from a folded outer lip.
        ear = "Ear" + side
        sections = [
            (-0.017, 0.061, 0.042),
            (0.032, 0.058, 0.039),
            (0.075, 0.045, 0.029),
            (0.123, 0.026, 0.018),
            (0.153, 0.012, 0.01),
            (0.16, 0.003, 0.002),
        ]

        def shell(h, w, d, u, f, ear=ear, s=s):
            return pivot(ear) + [s * (0.23 * h + w * u), 0.87 * h, -0.114 * h + d * f - 0.13 * w * u]

        m.grid(
            [[shell(h, w, d, cos(a), sin(a)) for a in np.linspace(0, 2 * pi, 13)] for h, w, d in sections],
            "charcoal",
            ear,
            wrap=True,
            flip=s < 0,
        )
        m.grid(
            [
                [shell(h, w, d, u * 0.82, 1.06 - 0.31 * u * u) for u in np.linspace(-1, 1, 7)]
                for h, w, d in sections[:-1]
            ],
            "ear",
            ear,
            flip=s > 0,
        )
        for sign in (-1, 1):
            m.tube(
                [shell(h, w, d, sign * 0.76, 0.67) for h, w, d in sections],
                [0.011, 0.009, 0.007, 0.005, 0.003, 0.0005],
                "fawn",
                ear,
            )
            for i in range(5):
                h, w, d = sections[i // 3 + 1]
                h += 0.009 * (i % 3)
                m.tube(
                    [
                        shell(h, w, d, 0.78 * sign, 0.82),
                        shell(h + 0.009, w, d, 0.65 * sign, 1.09),
                        shell(h + 0.022, w, d, 0.48 * sign, 1.19),
                    ],
                    [0.005, 0.004, 0.0001],
                    "fawn",
                    ear,
                    4,
                )
        for fore in (0, 1):
            for toe in [-1.5, -0.5, 0.5, 1.5]:
                x = WIDTH[fore] * s + toe * 0.026
                f = (0.302 if fore else -0.42) + 0.046 - 0.014 * abs(toe)
                m.tube(
                    [(x, 0.029, f + 0.028), (x, 0.023, f + 0.039), (x, 0.008, f + 0.05)],
                    [0.007, 0.006, 0.0005],
                    "claw",
                    ("Paw" if fore else "Foot") + side,
                    5,
                )


def coat_detail():
    rng = np.random.default_rng(286)
    m = meshes["Pelt"]

    # Wide tapered locks break the silhouette of the winter coat without alpha overdraw.
    def lock(p, d, w, col, bone):
        a = np.array(p)
        delta = np.array(d) * rng.uniform(0.69, 1.11)
        start = len(m.norm)
        m.tube(
            [a, a + delta * 0.47, a + delta],
            [[w * 0.61, w * 0.85], [w * 0.39, w * 0.76], [0.00014, 0.00023]],
            col,
            bone,
            4,
            axis=(1, 0, 0),
        )
        # Borrow the underlying surface normal so neighbouring tufts
        # read as fur instead of a collection of separately lit spikes.
        if a[2] > 0:
            n = unit([a[0], 0.024, 0.16 if abs(a[0]) < 0.11 else 0.035])
            for j in range(start, len(m.norm)):
                m.norm[j] = unit(0.34 * m.norm[j] + 0.66 * n)

    for s, side in SIDES:
        for i in range(54):
            t = rng.uniform()
            u = rng.uniform()
            x = 0.106 + 0.022 * sin(pi * u)
            y = 0.809 + 0.14 * u
            z = 0.466 + 0.125 * t
            tone = (
                rng.choice(["chest", "silver", "cream", "fawn"])
                if u < 0.62
                else rng.choice(["smoke", "silver", "fawn", "shadow"])
            )
            lock(
                (x * s, y, z),
                (s * (0.039 + 0.017 * t), -0.062 - 0.03 * t, -0.095 + 0.044 * t),
                rng.uniform(0.013, 0.025),
                tone,
                "Head",
            )
        for i in range(66):
            y = rng.uniform(0.58, 0.886)
            z = 0.316 + 0.66 * (y - 0.58) + rng.uniform(-0.063, 0.05)
            col = (
                rng.choice(["smoke", "silver", "fawn", "shadow"])
                if y > 0.69
                else rng.choice(["silver", "chest", "smoke"])
            )
            lock((0.131 * s, y, z), (0.044 * s, -0.087, -0.071), rng.uniform(0.016, 0.036), col, weight)
        for i in range(39):
            y = rng.uniform(0.5, 0.78)
            a = rng.uniform(0.06, 1.24)
            z = 0.357 + 0.375 * (y - 0.5) + 0.078 * cos(a)
            lock(
                (s * 0.124 * sin(a), y, z),
                (0.027 * s, -0.104, 0.003),
                0.028,
                rng.choice(["chest", "cream", "fawn"]),
                weight,
            )

    # Tail centreline, fluffy guard hairs and black tip.
    def tail_weight(p):
        return chain_weights(
            ["Dock", "Tail", "Brush"], [smooth((0.67 - p[1]) / 0.214), smooth((0.49 - p[1]) / 0.239)]
        )

    curve = CubicSpline(
        np.linspace(0, 1, 6),
        [
            (0.684, -0.481, 0.044),
            (0.627, -0.626, 0.078),
            (0.52, -0.697, 0.09),
            (0.385, -0.768, 0.092),
            (0.264, -0.87, 0.061),
            (0.194, -0.98, 0.001),
        ],
    )
    for a, b, col in [(0, 0.795, "tail"), (0.795, 1, "tip")]:
        points = curve(np.linspace(a, b, 13))
        m.tube([[0, y, z] for y, z, r in points], points[:, 2], col, tail_weight, 13)
    for i in range(155):
        t = rng.uniform(0.09, 0.895)
        a = rng.uniform(0, pi * 2)
        y, z, r = curve(t)
        ny, nz, _ = curve(t, 1)
        u = unit(np.array([0, nz, -ny])) * cos(a) + np.array([sin(a), 0, 0])
        color = (
            rng.choice(["silver", "shadow", "smoke", "tail"])
            if u[1] > -0.4
            else rng.choice(["chest", "fawn", "silver"])
        )
        lock(
            [0, y, z] + u * r * 0.79,
            unit(np.array([0, ny, nz])) * 0.134 + u * 0.047,
            0.022,
            "tip" if t > 0.721 else color,
            tail_weight,
        )


def assemble(v, t, i, idx, tex):
    body(v, t, i, idx, tex)
    head()
    coat_detail()
    export(OUT / "timber.glb")


if __name__ == "__main__":
    v, t = skin()
    i, idx, tex = coat.unwrap(v, t)
    coat.paint(v[i], tex, idx, OUT / "timber.jpg")
    assemble(v, t, i, idx, tex)
