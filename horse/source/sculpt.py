"""Bay courser. Coordinates in metres, (right, height, forward).
The skin is a single implicit surface. The rig and fittings use the same landmarks.
"""

import fast_simplification
import numpy as np
from scipy.interpolate import PchipInterpolator
from skimage.measure import marching_cubes

# Stations along the spine: forward, bottom, top, half breadth.
BARREL = [
    (-0.959, 1.201, 1.217, 0.009),
    (-0.94, 1.041, 1.319, 0.097),
    (-0.853, 0.94, 1.413, 0.212),
    (-0.724, 0.91, 1.476, 0.285),
    (-0.553, 0.892, 1.493, 0.292),
    (-0.413, 0.862, 1.465, 0.252),
    (-0.302, 0.827, 1.44, 0.263),
    (-0.084, 0.791, 1.444, 0.324),
    (0.102, 0.788, 1.472, 0.337),
    (0.276, 0.802, 1.52, 0.313),
    (0.4, 0.827, 1.55, 0.279),
    (0.534, 0.849, 1.512, 0.252),
    (0.686, 0.915, 1.398, 0.208),
    (0.775, 1.014, 1.294, 0.153),
    (0.811, 1.105, 1.198, 0.075),
    (0.816, 1.14, 1.16, 0.017),
]
# The head is measured from the poll down the face. Local +r faces out along the nose.
POLL = np.array([0.0, 1.864, 1.018])
DOWN = np.array([0.0, -0.8, 0.6])
OUT = np.array([0.0, 0.6, 0.8])
FACE = [
    (-0.085, -0.012, 0.008, 0.01),
    (-0.062, -0.081, 0.064, 0.067),
    (-0.018, -0.122, 0.109, 0.10),
    (0.065, -0.142, 0.139, 0.12),
    (0.139, -0.155, 0.14, 0.128),
    (0.202, -0.144, 0.131, 0.111),
    (0.268, -0.100, 0.120, 0.093),
    (0.376, -0.066, 0.108, 0.075),
    (0.443, -0.06, 0.104, 0.077),
    (0.512, -0.066, 0.113, 0.09),
    (0.558, -0.073, 0.099, 0.09),
    (0.596, -0.073, 0.086, 0.081),
    (0.633, -0.043, 0.062, 0.06),
    (0.646, 0.002, 0.015, 0.013),
]
NECK_BASE = np.array([0.0, 1.27, 0.429])
UP = np.array([0.0, 0.69, 0.724])
CREST = np.array([0.0, 0.724, -0.69])
NECK = [
    (-0.175, -0.16, 0.065, 0.055),
    (0.0, -0.258, 0.249, 0.224),
    (0.17, -0.291, 0.255, 0.217),
    (0.34, -0.259, 0.252, 0.177),
    (0.51, -0.187, 0.212, 0.142),
    (0.68, -0.136, 0.165, 0.106),
    (0.78, -0.104, 0.111, 0.093),
    (0.855, -0.031, 0.025, 0.03),
]


def profile(rows):
    return PchipInterpolator(np.array(rows)[:, 0], np.array(rows)[:, 1:])


def face(x, d, r):
    return POLL + DOWN * d + OUT * r + [x, 0, 0]


def width(d, r):
    lo, hi, w = profile(FACE)(d)
    return w * np.sqrt(max(0.001, 1 - ((2 * r - hi - lo) / (hi - lo)) ** 2))


def skin():
    step = 0.006
    x, y, f = np.ogrid[-0.42:0.426:step, -0.04:2.04:step, -1.015:1.59:step]
    x, y, f = [v.astype("f") for v in (x, y, f)]
    X = abs(x)
    field = None

    def join(value, k):
        nonlocal field
        if field is None:
            field = value
        else:
            field = np.minimum(field, value) - (0.25 / k) * np.maximum(0, k - abs(field - value)) ** 2

    def loft(data, d, r, k, shape=0):
        a, b = data[0][0], data[-1][0]
        lo, hi, w = np.moveaxis(profile(data)(d.clip(a, b)).astype("f"), -1, 0)
        mid = (hi + lo) * 0.5
        v = (r - mid) / ((hi - lo) * 0.5)
        w = w * (1.0 - shape * v.clip(-1, 1))
        join(np.maximum((np.hypot(X / np.maximum(w, 0.002), v) - 1) * w, np.maximum(a - d, d - b)), k)

    def bulb(pos, radii, k=0.035, angle=0):
        cx, cy, cz = pos
        rx, ry, rz = radii
        c, s = np.cos(angle), np.sin(angle)
        yy, zz = (y - cy) * c + (f - cz) * s, (f - cz) * c - (y - cy) * s
        join((np.sqrt(((X - cx) / rx) ** 2 + (yy / ry) ** 2 + (zz / rz) ** 2) - 1) * min(radii), k)

    loft(BARREL, f, y, 0.01, 0.10)
    # Scapula, shoulder, triceps, pectoral. The barrel narrows between the legs.
    bulb((0.161, 1.233, 0.479), (0.149, 0.325, 0.174), 0.052, -0.38)
    bulb((0.161, 1.036, 0.5), (0.122, 0.232, 0.141), 0.048, 0.35)
    bulb((0.125, 1.09, 0.644), (0.121, 0.201, 0.128), 0.059, 0.25)
    bulb((0.215, 1.12, 0.452), (0.077, 0.209, 0.135), 0.061, -0.26)
    # Hip, haunch and hamstrings.
    bulb((0.162, 1.163, -0.628), (0.164, 0.315, 0.274), 0.064, 0.15)
    bulb((0.172, 1.065, -0.523), (0.127, 0.282, 0.195), 0.053, -0.45)
    bulb((0.164, 0.996, -0.695), (0.128, 0.258, 0.144), 0.063, -0.61)
    bulb((0.177, 1.104, -0.805), (0.101, 0.247, 0.102), 0.06, -0.34)
    bulb((0.148, 0.898, -0.477), (0.104, 0.145, 0.134), 0.05, -0.16)
    # Swing the neck up from the withers. Soften throatlatch into the jaw.
    v, u = y - NECK_BASE[1], f - NECK_BASE[2]
    loft(NECK, UP[1] * v + UP[2] * u, CREST[1] * v + CREST[2] * u, 0.093, 0.14)
    bulb((0.101, 1.394, 0.692), (0.083, 0.251, 0.106), 0.05, 0.61)
    v, u = y - POLL[1], f - POLL[2]
    loft(FACE, DOWN[1] * v + DOWN[2] * u, OUT[1] * v + OUT[2] * u, 0.047)
    bulb(face(0.061, 0.146, -0.056), (0.078, 0.134, 0.115), 0.028, -0.62)
    bulb(face(0.096, 0.131, 0.077), (0.028, 0.043, 0.056), 0.022, -0.65)
    bulb(face(0.083, 0.213, 0.021), (0.027, 0.027, 0.084), 0.028, -0.54)
    bulb(face(0.055, 0.318, 0.060), (0.024, 0.114, 0.026), 0.016, -0.57)
    bulb(face(0.069, 0.516, 0.059), (0.039, 0.063, 0.051), 0.016, -0.64)
    bulb(face(0.039, 0.577, 0.043), (0.049, 0.054, 0.056), 0.015, -0.6)
    bulb(face(0.0, 0.591, -0.036), (0.066, 0.06, 0.059), 0.021)
    # Carve the nostril obliquely into the soft muzzle.
    cx, cy, cf = face(0.092, 0.527, 0.087)
    along, across = -0.8 * (y - cy) + 0.6 * (f - cf), 0.6 * (y - cy) + 0.8 * (f - cf)
    hollow = (1 - np.sqrt(((X - cx) / 0.024) ** 2 + (along / 0.038) ** 2 + (across / 0.028) ** 2)) * 0.024
    field = np.maximum(field, hollow)

    # Paired legs, tendons and pasterns. Height, centre, side and fore-aft radii.
    def legs(data, cx):
        a, b = data[0][0], data[-1][0]
        z, w, h = np.moveaxis(profile(data)(y.clip(a, b)).astype("f"), -1, 0)
        join(np.maximum((np.hypot((X - cx) / w, (f - z) / h) - 1) * w, np.maximum(a - y, y - b)), 0.04)

    legs(
        [
            (0.051, 0.538, 0.04, 0.041),
            (0.10, 0.529, 0.045, 0.051),
            (0.153, 0.51, 0.041, 0.046),
            (0.202, 0.49, 0.052, 0.066),
            (0.26, 0.502, 0.035, 0.047),
            (0.405, 0.521, 0.034, 0.042),
            (0.466, 0.529, 0.04, 0.048),
            (0.523, 0.524, 0.052, 0.064),
            (0.575, 0.526, 0.049, 0.056),
            (0.661, 0.514, 0.054, 0.068),
            (0.793, 0.478, 0.076, 0.105),
            (0.866, 0.466, 0.089, 0.12),
            (0.95, 0.486, 0.1, 0.117),
            (1.035, 0.512, 0.085, 0.084),
        ],
        0.157,
    )
    legs(
        [
            (0.05, -0.711, 0.042, 0.042),
            (0.103, -0.725, 0.045, 0.05),
            (0.16, -0.748, 0.042, 0.047),
            (0.21, -0.77, 0.052, 0.062),
            (0.284, -0.763, 0.035, 0.046),
            (0.436, -0.755, 0.04, 0.05),
            (0.505, -0.752, 0.047, 0.068),
            (0.558, -0.745, 0.061, 0.091),
            (0.606, -0.724, 0.056, 0.088),
            (0.70, -0.66, 0.063, 0.103),
            (0.805, -0.582, 0.088, 0.127),
            (0.907, -0.554, 0.109, 0.144),
            (1.0, -0.568, 0.09, 0.107),
        ],
        0.153,
    )
    # Hock point and elbow.
    bulb((0.153, 0.583, -0.814), (0.04, 0.055, 0.034), 0.023, 0.25)
    bulb((0.157, 0.911, 0.397), (0.069, 0.106, 0.098), 0.043, 0.25)
    vertices, tri, _, _ = marching_cubes(field, 0, spacing=(step,) * 3, allow_degenerate=False)
    vertices += np.array([x.min(), y.min(), f.min()])
    vertices, tri = fast_simplification.simplify(vertices, tri, target_count=16700, agg=5)
    # Consistent outward winding, including across the bridge of the nose.
    a, b, c = vertices[tri].transpose(1, 0, 2)
    if np.sum(a * np.cross(b, c)) < 0:
        tri = tri[:, ::-1].copy()
    return vertices, tri
