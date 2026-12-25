"""Run with Python 3.12, NumPy, SciPy, Pillow, scikit-image, fast-simplification, xatlas and embreex."""

from math import cos, pi, sin
from pathlib import Path

import coat
import numpy as np
from groom import fibers, groom
from model import export, meshes, unit
from rig import BONES, SIDES, pivot, smooth, weight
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
    # Leather nose with a central groove, nostrils recessed under the alar rims.
    rows = []
    for z, w, h in [
        (0.81, 0.035, 0.023),
        (0.838, 0.048, 0.028),
        (0.855, 0.047, 0.029),
        (0.869, 0.037, 0.022),
        (0.873, 0.021, 0.016),
        (0.874, 0.002, 0.002),
    ]:
        ring = []
        for a in np.linspace(0, 2 * pi, 25):
            y = -sin(a)
            x = w * cos(a) * (0.9 + 0.19 * y)
            ring.append([x, 0.868 + h * y, z - 0.0025 * np.exp(-((x / 0.003) ** 2))])
        rows.append(ring)
    m.grid(rows, "nose", "Head", wrap=True)
    for side in [-1.0, 1.0]:
        m.oval((side * 0.024, 0.871, 0.868), (0.0125, 0.0085, 0.0048), "pupil", "Head", 14, 7)
        m.tube(
            [
                (side * 0.044, 0.863, 0.852),
                (side * 0.036, 0.874, 0.865),
                (side * 0.032, 0.88, 0.868),
                (side * 0.025, 0.882, 0.869),
                (side * 0.017, 0.88, 0.873),
                (side * 0.014, 0.873, 0.873),
            ],
            [0.001, 0.003, 0.004, 0.004, 0.003, 0.001],
            "nose",
            "Head",
            7,
        )
    m.tube([(0, 0.872, 0.874), (0, 0.849, 0.87), (0, 0.82, 0.852)], [0.001, 0.002, 0.001], "ink", "Head", 5)
    start = len(m.xyz)
    # Lower jaw and gums, canine teeth and incisors.
    m.tube(
        [
            (0, 0.825, 0.566),
            (0, 0.816, 0.662),
            (0, 0.804, 0.736),
            (0, 0.803, 0.811),
            (0, 0.81, 0.844),
            (0, 0.811, 0.86),
        ],
        [[0.056, 0.03], [0.078, 0.047], [0.055, 0.033], [0.05, 0.035], [0.039, 0.026], [0.001, 0.001]],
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
                    (s * 0.044, h + 0.005 * sign, f),
                    (s * 0.042, h + 0.024 * sign, f),
                    (s * 0.039, h + (0.043 if sign < 0 else 0.046) * sign, f - 0.009),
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
    # Taper the mandible inside the upper lip and seat the back of the jaw
    # in the cheek. Transform its gums and teeth along with it.
    for point in m.xyz[start:]:
        t = smooth((point[2] - 0.62) / 0.24)
        point[2] -= 0.024 * t
        point[1] -= 0.002 + 0.008 * t
        point[0] *= 0.92
    for s, side in SIDES:
        m.tube(
            [
                (s * 0.073, 0.813, 0.631),
                (s * 0.065, 0.807, 0.676),
                (s * 0.059, 0.805, 0.711),
                (s * 0.05, 0.803, 0.764),
                (s * 0.043, 0.803, 0.787),
                (s * 0.027, 0.806, 0.82),
                (s * 0.003, 0.813, 0.846),
            ],
            [0.002, 0.006, 0.006, 0.005, 0.006, 0.004, 0.002],
            "lip",
            "Head",
            7,
            axis=(0, 1, 0),
        )
        rng = np.random.default_rng(75 + int(s))
        for j in range(9):
            f = rng.uniform(0.736, 0.802)
            y = rng.uniform(0.83, 0.854)
            root = np.array([s * 0.061, y, f])
            d = np.array(
                [s * rng.uniform(0.036, 0.078), rng.uniform(-0.033, 0.016), rng.uniform(-0.086, -0.021)]
            )
            m.tube(
                [root, root + 0.56 * d + [0, 0.005, 0.007], root + d],
                [0.00037, 0.00026, 0.00004],
                "whisker",
                "Head",
                3,
            )
        # Almond-shaped eyes with black lids, amber irises and tear line.
        pos = np.array([0.071 * s, 0.914, 0.657])
        outward = np.array([s * 0.46, 0, 0.888])
        right = np.array([s * 0.91, 0.26, -0.415])
        up = np.array([0, 1, 0])
        m.oval(pos, [0.021, 0.0115, 0.016], "ink", "Head", 12, 6)
        for offset, r, key in [(0.011, 0.0105, "gold"), (0.014, 0.0085, "honey"), (0.017, 0.0056, "pupil")]:
            m.oval(pos + outward * offset, [r, r, r * 0.72], key, "Head", 10, 6)
        m.oval(pos + outward * 0.0208 + up * 0.0037 - right * 0.003, [0.00166] * 3, "glint", "Head", 6, 4)
        # Keep the inner and outer corners fixed as the upper lid slides
        # over the cornea. The same short movement closes the eyes on death.
        lid = "Lid" + side

        def blink(p, side_sign=s, lid_name=lid):
            dx = (side_sign * p[0] - 0.078) / 0.021
            w = smooth(1.42 - dx * dx) * smooth((0.94 - p[1]) / 0.016)
            return {lid_name: w, "Head": 1 - w}

        rows = []
        for v in np.linspace(0.0, 1.0, 5):
            points = []
            for t in np.linspace(-1.0, 1.0, 13):
                arch = 1.0 - t * t
                height = 0.009 * arch + 0.017 * v
                depth = (0.0209 + 0.002 * np.sin(pi * v)) * arch - 0.012 * v**4
                points.append(pos + right * 0.023 * t + up * height + outward * depth)
            rows.append(points)
        m.grid(rows, "shadow", blink, flip=s > 0)
        for sign in (1, -1):
            points = [
                pos
                + right * 0.023 * t
                + up * (0.0098 * sign * (1 - t * t))
                + outward * ((0.0208 if sign > 0 else 0.016) * (1.0 - t * t))
                for t in np.linspace(-1.0, 1.0, 9)
            ]
            m.tube(
                points,
                [0.001, 0.003, 0.0033, 0.004, 0.004, 0.004, 0.0035, 0.003, 0.001],
                "ink",
                blink if sign > 0 else "Head",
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
            return pivot(ear) + [s * (0.16 * h + w * u), 0.937 * h, -0.12 * h + d * f - 0.26 * w * u]

        m.grid(
            [[shell(h, w, d, cos(a), sin(a)) for a in np.linspace(0, 2 * pi, 13)] for h, w, d in sections],
            "charcoal",
            ear,
            wrap=True,
            flip=s < 0,
        )
        m.grid(
            [
                [shell(h, w, d, u * 0.82, 1.035 - 0.31 * u * u) for u in np.linspace(-1, 1, 7)]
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


def assemble(v, t, i, idx, tex):
    body(v, t, i, idx, tex)
    head()
    groom(v, t)
    fibers(OUT / "guard.png")
    export(OUT / "timber.glb")


if __name__ == "__main__":
    v, t = skin()
    i, idx, tex = coat.unwrap(v, t)
    coat.paint(v[i], tex, idx, OUT / "timber.jpg")
    assemble(v, t, i, idx, tex)
