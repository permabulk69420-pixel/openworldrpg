"""Timber wolf in metres. Right, height, forward in bind space."""

import fast_simplification
import numpy as np
from scipy.interpolate import PchipInterpolator
from skimage.measure import marching_cubes

# Longitudinal sections: station, underside, topline, breadth from centre.
TORSO = [
    (-0.571, 0.608, 0.618, 0.009),
    (-0.548, 0.51, 0.708, 0.075),
    (-0.48, 0.456, 0.776, 0.118),
    (-0.37, 0.435, 0.799, 0.129),
    (-0.26, 0.447, 0.787, 0.113),
    (-0.14, 0.444, 0.771, 0.119),
    (0.01, 0.396, 0.765, 0.14),
    (0.14, 0.372, 0.786, 0.153),
    (0.245, 0.367, 0.816, 0.145),
    (0.316, 0.39, 0.823, 0.135),
    (0.388, 0.446, 0.78, 0.105),
    (0.437, 0.535, 0.69, 0.067),
    (0.45, 0.58, 0.628, 0.02),
]
# Forehead blends into a long nasal bridge. The upper lip turns down
# beyond the canines, tucking the mandible behind the whisker pads.
SKULL = [
    (0.385, 0.783, 0.983, 0.063),
    (0.476, 0.767, 1.034, 0.128),
    (0.55, 0.766, 1.028, 0.138),
    (0.602, 0.78, 1.01, 0.124),
    (0.632, 0.79, 0.991, 0.107),
    (0.657, 0.796, 0.965, 0.091),
    (0.69, 0.80, 0.944, 0.077),
    (0.727, 0.805, 0.925, 0.064),
    (0.786, 0.801, 0.91, 0.06),
    (0.831, 0.807, 0.897, 0.052),
    (0.846, 0.815, 0.886, 0.04),
    (0.852, 0.836, 0.875, 0.028),
]
LEGS = [
    [
        (0.038, -0.45, 0.033, 0.045),
        (0.078, -0.46, 0.03, 0.037),
        (0.138, -0.482, 0.025, 0.03),
        (0.213, -0.512, 0.029, 0.037),
        (0.257, -0.506, 0.035, 0.047),
        (0.318, -0.458, 0.04, 0.052),
        (0.41, -0.367, 0.059, 0.089),
        (0.473, -0.346, 0.079, 0.114),
        (0.575, -0.397, 0.086, 0.127),
        (0.68, -0.392, 0.078, 0.116),
    ],
    [
        (0.036, 0.278, 0.035, 0.051),
        (0.083, 0.258, 0.028, 0.037),
        (0.129, 0.248, 0.026, 0.033),
        (0.181, 0.249, 0.033, 0.041),
        (0.22, 0.249, 0.03, 0.037),
        (0.335, 0.234, 0.039, 0.052),
        (0.425, 0.208, 0.052, 0.069),
        (0.497, 0.229, 0.066, 0.086),
        (0.568, 0.284, 0.066, 0.08),
    ],
]
WIDTH = [0.095, 0.089]


def skin():
    step = 0.0045
    x, y, z = [a.astype("f") for a in np.ogrid[-0.24:0.244:step, -0.032:1.09:step, -0.616:0.94:step]]
    X = abs(x)
    field = None

    def join(v, k):
        nonlocal field
        if field is None:
            field = v
        else:
            field = np.minimum(field, v) - (0.25 / k) * np.maximum(0, k - abs(field - v)) ** 2

    def ell(x0, h, f, a, b, c, k=0.016, tilt=0.0):
        C, S = np.cos(tilt), np.sin(tilt)
        u, v = (y - h) * C + (z - f) * S, (z - f) * C - (y - h) * S
        join((np.sqrt(((X - x0) / a) ** 2 + (u / b) ** 2 + (v / c) ** 2) - 1) * min(a, b, c), k)

    def rows(data, d):
        lo, hi = data[0][0], data[-1][0]
        p = PchipInterpolator(np.array(data)[:, 0], np.array(data)[:, 1:])
        return np.moveaxis(p(d.clip(lo, hi)).astype("f"), -1, 0), np.maximum(lo - d, d - hi)

    def loft(data, d, r, k):
        (low, high, w), ends = rows(data, d)
        u = (2 * r - low - high) / (high - low)
        join(np.maximum(ends, (np.hypot(X / w, u) - 1) * w), k)

    loft(TORSO, z, y, 0.01)
    # Scapula, triceps and deep rib cage.
    ell(0.078, 0.643, 0.259, 0.089, 0.19, 0.113, 0.032, 0.24)
    ell(0.073, 0.519, 0.286, 0.078, 0.142, 0.092, 0.034, 0.43)
    ell(0.058, 0.579, 0.369, 0.078, 0.139, 0.057, 0.032, 0.23)
    # Croup, quadriceps, fold of the flank and hamstring.
    ell(0.081, 0.604, -0.406, 0.089, 0.19, 0.144, 0.03, -0.19)
    ell(0.093, 0.527, -0.343, 0.074, 0.155, 0.106, 0.024, -0.45)
    ell(0.09, 0.512, -0.449, 0.063, 0.139, 0.077, 0.024, 0.38)
    # Ruff slopes into the withers. Make room underneath the mandible.
    ell(0, 0.748, 0.377, 0.176, 0.294, 0.196, 0.054, 0.645)
    ell(0, 0.833, 0.438, 0.172, 0.216, 0.173, 0.042, 0.60)
    ell(0.061, 0.711, 0.352, 0.094, 0.18, 0.124, 0.025, 0.36)
    # Gussets of fur blend the cheek, chest and shoulder.
    ell(0.094, 0.762, 0.343, 0.077, 0.169, 0.135, 0.036, 0.3)
    ell(0.057, 0.645, 0.414, 0.074, 0.174, 0.08, 0.05, 0.46)
    ell(0, 0.744, 0.221, 0.128, 0.096, 0.185, 0.046, -0.36)
    loft(SKULL, z, y, 0.044)
    ell(0.085, 0.871, 0.53, 0.068, 0.103, 0.115, 0.037, 0.44)
    ell(0.077, 0.891, 0.592, 0.05, 0.064, 0.06, 0.023, -0.29)
    ell(0.061, 0.939, 0.629, 0.038, 0.022, 0.05, 0.024, -0.18)
    ell(0.037, 0.862, 0.69, 0.041, 0.053, 0.053, 0.026)
    ell(0.042, 0.827, 0.669, 0.046, 0.041, 0.06, 0.023, -0.11)
    ell(0.027, 0.839, 0.783, 0.039, 0.041, 0.061, 0.013)
    ell(0, 0.913, 0.681, 0.05, 0.036, 0.06, 0.01, 0.48)
    socket = 1.0 - np.sqrt(((X - 0.079) / 0.024) ** 2 + ((y - 0.914) / 0.018) ** 2 + ((z - 0.661) / 0.026) ** 2)
    field = np.maximum(field, 0.019 * socket)
    for ix, stations in enumerate(LEGS):
        (f, w, depth), ends = rows(stations, y)
        join(np.maximum((np.hypot((X - WIDTH[ix]) / w, (z - f) / depth) - 1) * w, ends), 0.023)
        # Paw pad and four separate toe arches, the middle two leading.
        f0 = 0.302 if ix else -0.42
        ell(WIDTH[ix], 0.034, f0 - 0.024, 0.054, 0.034, 0.064, 0.008)
        for toe in [-1.5, -0.5, 0.5, 1.5]:
            ell(WIDTH[ix] + toe * 0.026, 0.026, f0 + 0.046 - 0.014 * abs(toe), 0.018, 0.027, 0.042, 0.004)
    ell(0.095, 0.248, -0.551, 0.025, 0.041, 0.024, 0.014, 0.08)
    ell(0.089, 0.451, 0.155, 0.042, 0.057, 0.041, 0.016)
    v, t, _, _ = marching_cubes(field, 0, spacing=(step,) * 3, allow_degenerate=False)
    v += [x.min(), y.min(), z.min()]
    v, t = fast_simplification.simplify(v, t, target_count=21100, agg=5)
    a, b, c = v[t].transpose(1, 0, 2)
    if np.sum(a * np.cross(b, c)) < 0:
        t = t[:, ::-1].copy()
    return v, t
