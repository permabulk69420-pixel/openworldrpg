"""The hunting bow, its arrows and the arrow bag, made the same way as the practice sword.

    python3 /home/claude/work/hh/bl.py - tools/bow.py [bow arrow quiver]

Writes combat/<name>.glb, <name>_albedo.jpg and <name>_normal.jpg. Everything is in glTF axes (metres).
bow: origin mid handle, limbs along Y, back to -Z, belly to +Z. It is made straight: the game bends it in a
shader. The string is in the same mesh, marked with vertex colour G = 1.
arrow: origin at the nock, point towards -Z.  quiver: origin mid mouth, hanging along -Y, the back side to -Z.
Vertex colour R is occlusion. Atlases are laid out by hand; colour and relief are worked out texel by texel.
The wood's figure is partly Poly Haven's oak_veneer_01 (CC0), as on the sword.
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from people_bake import fbm, raster, sample, vnoise  # noqa: E402
from sword import GRAIN_PICTURE, Mesh, norm, occlusion, smooth, srgb  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "combat"
TAU = math.tau


def lin(c):
    """An sRGB colour as linear light."""
    c = np.array(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def box(size, x, y, w, h):
    """A patch of an atlas of `size` pixels, in the 1024 units that Mesh counts in."""
    s = 1024 / size
    return (x * s, y * s, w * s, h * s)


def mix(a, b, t):
    return a + (b - a) * np.clip(t, 0, 1)[:, None]


# ------------------------------------------------------------------ the bow

# half width and half depth of the stave up one limb (the two limbs are alike)
ST_Y = (0.0, 0.03, 0.06, 0.07, 0.11, 0.135, 0.30, 0.50, 0.62, 0.72)
ST_W = (0.01330, 0.01340, 0.01370, 0.01440, 0.01600, 0.01590, 0.01340, 0.01030, 0.00830, 0.00650)
ST_D = (0.01580, 0.01580, 0.01540, 0.01480, 0.01220, 0.01190, 0.01030, 0.00840, 0.00720, 0.00600)
# across and through, as parts of the half sizes: a flat back (-Z) and a round belly (+Z)
DEE = ((-1.0, -0.42), (-0.84, -0.86), (-0.42, -1.0), (0.42, -1.0), (0.84, -0.86), (1.0, -0.42),
       (0.95, 0.24), (0.74, 0.69), (0.29, 0.99), (-0.29, 0.99), (-0.74, 0.69), (-0.95, 0.24))
ROUND = tuple((math.cos(TAU * (k - 3.5) / 12), math.sin(TAU * (k - 3.5) / 12)) for k in range(12))
LIMB_Y = [round(float(y), 5) for y in np.linspace(0.07, 0.72, 17)]
# the horn tips: height, half width, half depth. The dip at .735 takes the loop of the string.
HORN = ((0.7195, 0.0073, 0.0068), (0.7290, 0.0068, 0.0065), (0.7350, 0.0049, 0.0051), (0.7400, 0.0066, 0.0064),
        (0.7462, 0.0046, 0.0048), (0.7500, 0.0016, 0.0018))
WRAP = (-0.060, 0.050)


def stave_ring(y, grow=0.0, shape=DEE):
    w = np.interp(abs(y), ST_Y, ST_W) + grow
    d = np.interp(abs(y), ST_Y, ST_D) + grow
    return [(x * w, y, z * d) for x, z in shape]


def bow_model():
    m = Mesh()
    lower = [-y for y in LIMB_Y[::-1]] + [WRAP[0]]
    upper = [WRAP[1]] + LIMB_Y
    m.tube([stave_ring(y) for y in lower], box(1024, 8, 8, 236, 1008), "stave")
    m.tube([stave_ring(y) for y in upper], box(1024, 260, 8, 236, 1008), "stave")
    y0, y1 = WRAP
    wrap = ((y0, -0.0001), (y0 + 0.003, 0.0011), (-0.030, 0.0009), (0.000, 0.0009), (0.028, 0.0009), (y1 - 0.003, 0.0011),
            (y1, -0.0001))
    m.tube([stave_ring(y, g) for y, g in wrap], box(1024, 512, 8, 320, 368), "wrap")
    for i, side in enumerate((1, -1)):
        rings = [[(x * w, side * y, z * d) for x, z in ROUND] for y, w, d in HORN]
        m.tube(rings, box(1024, 848 + i * 88, 8, 72, 140), "horn")
        m.cap(rings[-1], (870 + i * 60, 200), 5200, "horn", (0, side, 0))
    # the string: two lengths of it side by side in the picture, meeting at the middle
    def cord(ys, where):
        rings = []
        for y in ys:
            r = 0.0024 if abs(y) <= 0.0701 else 0.0017
            rings.append([(math.cos(TAU * k / 5) * r, y, math.sin(TAU * k / 5) * r) for k in range(5)])
        m.tube(rings, where, "string")
    half = (0.0, 0.07, 0.072, 0.12, 0.24, 0.36, 0.48, 0.60, 0.72, 0.735)
    cord([-y for y in half[::-1]], box(1024, 520, 392, 40, 624))
    cord(half, box(1024, 576, 392, 40, 624))
    return m


def bow_marks():
    rng = np.random.default_rng(11)

    def spot():
        y = rng.uniform(0.08, 0.70) * rng.choice((-1, 1))
        a = rng.uniform(0, TAU)
        return np.array((math.cos(a) * np.interp(abs(y), ST_Y, ST_W), y, math.sin(a) * np.interp(abs(y), ST_Y, ST_D)))
    pins = []
    for _ in range(16):     # in twos and threes, as buds sat on the trunk
        c = spot()
        for j in range(rng.integers(1, 4)):
            q = c + (rng.normal(0, 0.006), j * rng.uniform(0.006, 0.02), rng.normal(0, 0.004))
            pins.append((q, rng.uniform(0.0009, 0.0026) * (1.4 if j == 0 else 0.8)))
    dings = [(spot(), rng.uniform(-0.6, 0.6), rng.uniform(0.0006, 0.0016), rng.uniform(0.0025, 0.008),
              rng.uniform(0.00012, 0.0004), rng.uniform(-1, 1)) for _ in range(48)]
    return pins, dings


PINS, DINGS = bow_marks()


def yew(P, N):
    """Colour (sRGB values, mixed as linear afterwards) and height of the stave."""
    n = len(P)
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    d = np.interp(np.abs(y), ST_Y, ST_D)
    pin, ring_d, swirl = np.zeros(n), np.zeros(n), np.zeros(n)
    for c, r in PINS:
        near = np.flatnonzero((np.abs(P - c) < 0.02).all(1))
        if not len(near):
            continue
        q = P[near] - c
        rr = np.sqrt(q[:, 0] ** 2 + (q[:, 1] / 1.6) ** 2 + q[:, 2] ** 2)
        pin[near] = np.maximum(pin[near], smooth(r * 1.15, r * 0.6, rr))
        ring_d[near] = np.maximum(ring_d[near], smooth(r * 2.3, r * 1.3, rr) * smooth(r * 0.8, r * 1.3, rr))
        swirl[near] += np.exp(-(rr / (r * 2.6)) ** 2) * r * 0.9      # the grain goes round a pin
    # growth layers lie along the back; the maker followed them, so they show as long lines
    layer = z - 9.0 * x * x + (fbm(P, (45, 3.5, 45), 61) - 0.5) * 0.0055 + (fbm(P, (160, 22, 160), 62) - 0.5) * 0.0017 + swirl
    f = (layer / 0.00165 + 3.0 * fbm(P, (8, 2.0, 8), 63)) % 1.0
    late = smooth(0.55, 0.72, f) * smooth(1.0, 0.86, f)
    year = vnoise(np.stack([layer / 0.00165, y * 3, x * 0], 1), 1.0, 64) - 0.5

    # pale sapwood on the back, darker heartwood under it, the line between them wandering a little
    line = -d + 0.0052 + (fbm(P, (90, 9, 90), 65) - 0.5) * 0.0022
    sap = smooth(line + 0.0007, line - 0.0007, z)
    col = mix(np.tile(np.array((0.43, 0.305, 0.180)), (n, 1)), np.array((0.545, 0.445, 0.290)), sap)
    col *= (1 - 0.26 * late * (1 - 0.45 * sap) + 0.13 * year * (1 - 0.6 * sap))[:, None]
    fibre = vnoise(P, (1700, 55, 1700), 66)
    streak = vnoise(P, (520, 9, 520), 67)
    col *= (1 + 0.20 * (fibre - 0.5) + 0.17 * (streak - 0.5))[:, None]
    lum = 0
    for axis, across in ((2, 0), (0, 2)):
        w = np.abs(N[:, axis]) ** 4
        lum = lum + sample(GRAIN_PICTURE, P[:, across] / 0.22 + 0.11, y / 0.90)[:, 0] * w
    lum = lum / (np.abs(N[:, 2]) ** 4 + np.abs(N[:, 0]) ** 4 + 1e-6)
    col *= (1 + 0.14 * (lum - 1))[:, None]
    # broad patches of oil and weather
    col *= (1 + 0.36 * (fbm(P, (40, 9, 40), 68) - 0.5))[:, None]
    col = mix(col, col * np.array((0.80, 0.70, 0.58)), smooth(0.52, 0.80, fbm(P, (90, 28, 90), 69)) * 0.8)

    # pins: dark hearts in a ring of tight grain
    col = mix(col, col * 0.78, ring_d * 0.7)
    col = mix(col, np.array((0.17, 0.095, 0.050)) * (0.8 + 0.5 * vnoise(P, 1500, 71))[:, None], pin * 0.92)

    # handling: greasy and smooth about the handle, and a little where it is strung by hand
    ay = np.abs(y)
    grease = smooth(0.24, 0.07, ay + (fbm(P, 40, 72) - 0.5) * 0.09)
    col *= 1 - grease[:, None] * np.array((0.24, 0.29, 0.34))
    col *= 1 - 0.20 * smooth(0.66, 0.72, ay)[:, None]
    # the arrow has rubbed a pale patch beside the hand
    pass_ = smooth(0.014, 0.004, np.abs(y - 0.072 - (fbm(P, 300, 73) - 0.5) * 0.008)) * smooth(-0.3, -0.8, N[:, 0])
    col = mix(col, np.array((0.55, 0.42, 0.27)), pass_ * 0.55)

    # scraper facets, fibres and knocks
    h = 0.00022 * (vnoise(P, (130, 24, 130), 74) - 0.5) + 0.00005 * (fibre - 0.5) - 0.00004 * late + 0.00018 * pin
    jag = fbm(P, 500, 75) - 0.5
    for c, tilt, lng, wide, deep, tone in DINGS:
        near = np.flatnonzero((np.abs(P - c) < 0.012).all(1))
        if not len(near):
            continue
        q = P[near] - c
        across = q[:, 1] - tilt * (q[:, 0] + q[:, 2])
        r = np.sqrt((across / lng) ** 2 + (q[:, 0] / wide) ** 2 + (q[:, 2] / wide) ** 2) + jag[near] * 0.8
        bowl = smooth(1.15, 0.3, r)
        h[near] -= deep * bowl
        col[near] *= (1 + (0.10 * tone if tone > 0.3 else -0.20 * (0.4 - min(tone, 0))) * bowl)[:, None]
    return col, h


def leather_wrap(P, N):
    """A thin leather strip wound round the handle, tied off with waxed thread at both ends."""
    y = P[:, 1]
    a = np.arctan2(P[:, 2], P[:, 0]) / TAU
    wob = (fbm(P, 70, 81) - 0.5) * 0.25
    f = (y / 0.0105 + a + wob) % 1.0
    lap = (0.35 * smooth(0.0, 0.14, f) + 0.65 * smooth(0.05, 0.90, f)) * smooth(1.0, 0.93, f)
    grain = vnoise(P, 1100, 82)
    crease = smooth(0.62, 0.80, fbm(P, (300, 700, 300), 83))
    h = 0.0009 * lap + 0.00012 * (grain - 0.5) - 0.00015 * crease
    col = np.array((0.250, 0.172, 0.112)) * (1 + 0.40 * (fbm(P, 75, 84) - 0.5) + 0.22 * (grain - 0.5))[:, None]
    edge = smooth(0.66, 0.86, f) * smooth(0.96, 0.90, f)
    rub = edge * smooth(0.35, 0.62, fbm(P, 90, 85)) + 0.6 * smooth(0.55, 0.75, fbm(P, (60, 35, 60), 86))
    col = mix(col, np.array((0.43, 0.32, 0.21)), rub * 0.7)
    col *= 1 - 0.45 * (smooth(0.09, 0.0, f) + smooth(0.95, 1.0, f))[:, None] - 0.2 * crease[:, None]
    col *= (1 - 0.28 * smooth(0.45, 0.72, fbm(P, (50, 30, 50), 87)))[:, None]
    # the bindings
    end = (y > WRAP[1] - 0.0085) | (y < WRAP[0] + 0.0085)
    t = ((y / 0.0014) + a * 1.0) % 1.0
    round_ = np.sin(math.pi * t)
    thread = np.array((0.40, 0.32, 0.21)) * (0.45 + 0.65 * round_ + 0.3 * (vnoise(P, 900, 88) - 0.5))[:, None]
    col = np.where(end[:, None], thread, col)
    h = np.where(end, 0.0005 * round_, h)
    return col, h


def horn(P, N):
    y = np.abs(P[:, 1])
    a = np.arctan2(P[:, 2], P[:, 0])
    streak = vnoise(np.stack([a * 9, y * 60, a * 0], 1), 1.0, 91)
    col = mix(np.tile(np.array((0.17, 0.135, 0.10)), (len(P), 1)), np.array((0.52, 0.43, 0.29)),
              smooth(0.45, 0.85, streak) * 0.8 + (fbm(P, 180, 92) - 0.5) * 0.6)
    col *= (1 + 0.25 * (vnoise(P, 900, 93) - 0.5))[:, None]
    groove = smooth(0.0040, 0.0012, np.abs(y - 0.735))
    col *= 1 - 0.45 * groove[:, None]
    # a pale scarf where horn meets wood
    col = mix(col, np.array((0.07, 0.05, 0.035)), smooth(0.7225, 0.7200, y))
    return col, 0.00012 * (streak - 0.5) + 0.00005 * (vnoise(P, 1800, 94) - 0.5)


def linen_string(P, N):
    y = P[:, 1]
    a = np.arctan2(P[:, 2], P[:, 0]) / TAU
    served = np.abs(y) <= 0.0705
    twist = (y / 0.011 + a * 3) % 1.0                  # three plies
    ply = np.sin(math.pi * twist)
    wind = np.sin(math.pi * ((y / 0.0016 + a) % 1.0))   # serving thread laid close
    col = np.array((0.74, 0.69, 0.56)) * (0.66 + 0.40 * ply)[:, None]
    col *= (1 + 0.20 * (vnoise(P, (1400, 500, 1400), 95) - 0.5))[:, None]
    col = mix(col, col * np.array((0.72, 0.65, 0.52)), smooth(0.45, 0.75, fbm(P, (60, 14, 60), 96)))
    sc = np.array((0.47, 0.39, 0.27)) * (0.60 + 0.48 * wind)[:, None] * (1 + 0.35 * (fbm(P, 90, 97) - 0.5))[:, None]
    col = np.where(served[:, None], sc, col)
    col *= 1 - 0.25 * smooth(0.69, 0.73, np.abs(y))[:, None]
    return col, np.where(served, 0.00022 * wind, 0.00028 * ply)


def bow_surface(P, N, part):
    col, h = np.zeros((len(P), 3)), np.zeros(len(P))
    for name, fn in (("stave", yew), ("wrap", leather_wrap), ("horn", horn), ("string", linen_string)):
        sel = part == name
        col[sel], h[sel] = fn(P[sel], N[sel])
    return col, h


# ------------------------------------------------------------------ the arrow

def ring(z, r, sides=8, turn=0.5, off=(0.0, 0.0)):
    return [(off[0] + math.cos(TAU * (k + turn) / sides) * r, off[1] + math.sin(TAU * (k + turn) / sides) * r, z)
            for k in range(sides)]


# a feather's outline: where along the shaft, how high above it. Splits in the web are cut into the edge.
FEATHER = ((-0.0300, 0.0022), (-0.0345, 0.0113), (-0.0440, 0.0132), (-0.0560, 0.0127), (-0.0590, 0.0092), (-0.0610, 0.0125),
           (-0.0770, 0.0114), (-0.0920, 0.0100), (-0.0945, 0.0070), (-0.0965, 0.0093), (-0.1200, 0.0058),
           (-0.1400, 0.0008))
SPLITS = ((0, 0), (0.0022, -0.0014), (-0.0016, 0.0012))


def arrow_model():
    m = Mesh()
    # the shaft in two lengths side by side in the picture; it is not quite round or straight
    shaft = [ring(z, r, off=o) for z, r, o in (
        (0.0, 0.00412, (0, 0)), (-0.085, 0.00420, (0, 0)), (-0.150, 0.00418, (0, 0)),
        (-0.255, 0.00428, (0.00022, -0.00012)), (-0.355, 0.00416, (0.00005, 0.00018)), (-0.500, 0.00430, (-0.00020, 0.00008)),
        (-0.697, 0.00412, (0, 0)))]
    m.tube(shaft[:5], box(512, 4, 4, 36, 504), "shaft")
    m.tube(shaft[4:], box(512, 46, 4, 36, 504), "shaft")
    m.cap(shaft[0], (2 * 300, 2 * 390), 9000, "throat", (0, 0, 1))
    # the two ears of the nock, the slot between them running along Y for the string
    for side in (1, -1):
        def ear(z, r, gap):
            a = math.acos(gap / r)
            return [(side * r * math.cos(t), r * math.sin(t), z) for t in (-a, 0.0, a)]
        rings = [ear(0.0, 0.00405, 0.0019), ear(0.0062, 0.00420, 0.0022), ear(0.0080, 0.0036, 0.0022)]
        m.tube(rings, box(512, 260 + 70 * (side > 0), 420, 60, 40), "ear")
        m.cap(rings[-1], (2 * (290 + 70 * (side > 0)), 2 * 480), 9000, "ear", (0, 0, 1))
    # thread: behind the nock and at both ends of the feathers
    for i, (a, b) in enumerate(((-0.0015, -0.0105), (-0.0245, -0.0335), (-0.1360, -0.1490))):
        rings = [ring(a, 0.0042), ring((a + b) / 2, 0.0049), ring(b, 0.0042)]
        m.tube(rings, box(512, 260 + i * 82, 192, 74, 80), "thread")
    # the head: a socket, a waist and a four sided bodkin point
    socket = [ring(z, r) for z, r in ((-0.6900, 0.0043), (-0.6915, 0.0053), (-0.7170, 0.0040))]
    m.tube(socket, box(512, 92, 192, 150, 130), "socket")
    four = lambda z, r: [(math.cos(TAU * k / 8) * r * (1 if k % 2 == 0 else 0.72), math.sin(TAU * k / 8) * r * (1 if k % 2 == 0 else 0.72), z)
                         for k in range(8)]
    point = [ring(-0.7170, 0.0040, turn=0), four(-0.7255, 0.0060), four(-0.7380, 0.0034), four(-0.7500, 0.00004)]
    first = len(m.tris)
    m.tube(point, box(512, 92, 330, 150, 178), "point")
    for i in range(first, len(m.tris)):
        m.smooth[i] = False
    # the feathers
    for i in range(3):
        a = TAU * i / 3
        out = np.array((math.cos(a), math.sin(a), 0.0))
        side = np.array((-math.sin(a), math.cos(a), 0.0))
        rng = np.random.default_rng(5 + i)
        prof = []
        for j, (z, h) in enumerate(FEATHER):
            if 0 < j < len(FEATHER) - 1:
                z += SPLITS[i][0] * (j in (4, 5)) + SPLITS[i][1] * (j in (8, 9))
                h *= 1 + rng.uniform(-0.05, 0.05)
            prof.append((z, h))
        x0, y0, w, h0 = box(512, 92, 4 + i * 62, 416, 56)

        def point_at(z, h, face):
            lean = 0.0011 * (h / 0.013) ** 2        # the web curls a little
            p = out * (0.0038 + h) + side * (lean + face * 0.00012)
            return (p[0], p[1], z)

        def uv(z, h):
            return ((x0 + (-0.030 - z) / 0.110 * w) / 1024, (y0 + h / 0.014 * h0) / 1024)

        for face in (1, -1):
            for (za, ha), (zb, hb) in zip(prof, prof[1:]):
                base = len(m.verts)
                m.verts += [point_at(za, 0, face), point_at(zb, 0, face), point_at(zb, hb, face), point_at(za, ha, face)]
                uvs = [uv(za, 0), uv(zb, 0), uv(zb, hb), uv(za, ha)]
                for tri in ((0, 1, 2), (0, 2, 3)):
                    p = [np.array(m.verts[base + q]) for q in tri]
                    inside = sum(p) / 3 - side * face
                    m.face([base + q for q in tri], [uvs[q] for q in tri], "feather", False, inside)
    return m


def arrow_surface(P, N, part):
    n = len(P)
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    col, h = np.zeros((n, 3)), np.zeros(n)
    a = np.arctan2(y, x)

    def ash(sel, dark=1.0):
        Q = P[sel]
        aa = np.arctan2(Q[:, 1], Q[:, 0])
        figure = fbm(Q, (260, 260, 9), 101)
        r = Q[:, 0] * 0.8 + Q[:, 1] * 0.6 + (figure - 0.5) * 0.004 + (fbm(Q, (25, 25, 3), 102) - 0.5) * 0.006
        f = (r / 0.0019) % 1.0
        early = smooth(0.0, 0.12, f) * smooth(0.45, 0.25, f)
        pores = smooth(0.58, 0.76, vnoise(Q, (1900, 1900, 160), 103)) * (0.3 + 0.7 * early)
        c = np.array((0.60, 0.475, 0.31)) * (1 - 0.14 * early - 0.20 * pores)[:, None]
        c *= (1 + 0.22 * (vnoise(Q, (600, 600, 14), 104) - 0.5) + 0.25 * (fbm(Q, (60, 60, 7), 105) - 0.5))[:, None]
        # planed facets catch the dirt, and the hand has darkened the back end
        c *= (1 - 0.10 * smooth(0.5, 0.8, np.cos(aa * 8 + Q[:, 2] * 17)))[:, None]
        c = mix(c, c * np.array((0.74, 0.66, 0.55)), smooth(0.55, 0.80, fbm(Q, (180, 180, 30), 106)))
        c *= (1 - 0.16 * smooth(-0.24, -0.16, Q[:, 2]))[:, None]
        col[sel] = c * dark
        h[sel] = -0.00007 * pores + 0.00006 * (vnoise(Q, (500, 500, 70), 107) - 0.5)

    ash(part == "shaft")
    ash(part == "ear", 0.86)
    ash(part == "throat", 0.55)

    sel = part == "thread"
    Q = P[sel]
    t = (Q[:, 2] / 0.0011 + np.arctan2(Q[:, 1], Q[:, 0]) / TAU) % 1.0
    wind = np.sin(math.pi * t)
    c = np.array((0.30, 0.19, 0.11)) * (0.50 + 0.65 * wind)[:, None] * (1 + 0.5 * (fbm(Q, 250, 111) - 0.5))[:, None]
    col[sel], h[sel] = c, 0.00030 * wind

    for name in ("socket", "point"):
        sel = part == name
        Q = P[sel]
        rust = smooth(0.50, 0.78, fbm(Q, (380, 380, 150), 121))
        pit = smooth(0.62, 0.80, vnoise(Q, 1500, 122))
        c = np.tile(np.array((0.215, 0.205, 0.195)), (len(Q), 1)) * (1 + 0.45 * (fbm(Q, (900, 900, 90), 123) - 0.5))[:, None]
        c = mix(c, np.array((0.27, 0.170, 0.100)), rust * 0.7)
        c *= (1 - 0.15 * pit)[:, None]
        bright = smooth(-0.7335, -0.7460, Q[:, 2] + (fbm(Q, 500, 124) - 0.5) * 0.006)
        if name == "point":     # filed bright, along the four ridges too
            ang = np.arctan2(Q[:, 1], Q[:, 0])
            ridge = smooth(0.93, 0.995, np.abs(np.cos(ang * 2))) * smooth(-0.722, -0.728, Q[:, 2])
            c = mix(c, np.array((0.55, 0.54, 0.52)), np.maximum(bright, ridge * 0.6))
        else:                   # the seam of the rolled socket and its pin
            ang = np.arctan2(Q[:, 1], Q[:, 0])
            seam = smooth(0.10, 0.03, np.abs(ang + 1.6))
            pinhole = smooth(0.0016, 0.0009, np.hypot(Q[:, 2] + 0.699, (ang - 1.5) * 0.005))
            c *= (1 - 0.55 * seam - 0.6 * pinhole)[:, None]
        col[sel] = c
        h[sel] = -0.00007 * pit + 0.00010 * (rust - 0.5)

    sel = part == "feather"
    Q = P[sel]
    rho = np.hypot(Q[:, 0], Q[:, 1]) - 0.0038
    ang = np.arctan2(Q[:, 1], Q[:, 0])
    which = np.round(ang / (TAU / 3)).astype(int) % 3
    zz = Q[:, 2]
    # barbs run out and back from the quill
    s = zz + rho * 1.55 + (fbm(np.stack([zz * 40, rho * 90, which * 7.0], 1), 1.0, 131) - 0.5) * 0.004
    barb = vnoise(np.stack([s * 1100, which * 13.0 + 0.5, s * 0], 1), 1.0, 132)
    fine = np.sin(s * TAU / 0.00125)
    tone = 0.40 + 0.17 * (fbm(np.stack([s * 120, rho * 40, which * 5.0], 1), 1.0, 133) - 0.5) * 2
    tone += 0.20 * (barb - 0.5) + 0.035 * fine
    tone -= 0.13 * smooth(0.0065, 0.0125, rho) - 0.10 * smooth(0.0065, 0.0025, rho)
    tone += np.array((0.035, -0.01, -0.03))[which]
    c = tone[:, None] * np.array((1.04, 1.0, 0.93))
    split = smooth(0.79, 0.90, vnoise(np.stack([s * 420, which * 3.0 + 0.5, s * 0], 1), 1.0, 134)) * smooth(0.004, 0.009, rho)
    c *= (1 - 0.5 * split)[:, None]
    quill = smooth(0.0019, 0.0010, rho)
    c = mix(c, np.array((0.73, 0.69, 0.58)), quill * 0.9)
    col[sel] = c
    h[sel] = 0.00007 * fine + 0.00010 * (barb - 0.5) + 0.00035 * quill - 0.0001 * split
    return col, h


# ------------------------------------------------------------------ the arrow bag

# depth below the mouth, radius
BAG = ((0.000, 0.0550), (0.006, 0.0575), (0.045, 0.0565), (0.050, 0.0535), (0.180, 0.0505), (0.340, 0.0470), (0.480, 0.0440),
       (0.545, 0.0432), (0.552, 0.0462), (0.600, 0.0440), (0.617, 0.0340), (0.620, 0.0130))
# the feather strips and the shaft in this atlas (pixels): as in the arrow's, only smaller
Q_FEATHER = [(316, 8 + i * 36, 188, 28) for i in range(3)]
Q_SHAFT = (322, 130, 24, 372)
STUB = 0.200                            # how much of each arrow is modelled, down from the nock
SEAM = 0.55                             # where the bag is sewn up, round from +X towards the front


def bag_ring(depth, r, sides=14):
    out = []
    for k in range(sides):
        a = TAU * k / sides
        x, z = math.cos(a) * r, math.sin(a) * r
        # flat where it lies on the back, and a little slumped lower down
        z = max(z, -0.82 * r) if depth < 0.6 else z
        x *= 1 + 0.06 * math.sin(math.pi * min(depth / 0.5, 1.0))
        out.append((x, -depth, z * (1 - 0.10 * math.sin(math.pi * min(depth / 0.55, 1.0)))))
    return out


def quiver_model():
    m = Mesh()
    outer = [bag_ring(d, r) for d, r in BAG]
    m.tube(outer, box(512, 4, 4, 250, 504), "bag")
    m.cap(outer[-1], (2 * 290, 2 * 30), 2600, "foot", (0, -1, 0))
    # the rim turned in and the dark inside
    inner = [bag_ring(d, r) for d, r in ((0.000, 0.0550), (0.001, 0.0505), (0.055, 0.0485))]
    base = len(m.tris)
    m.tube(inner, box(512, 262, 70, 46, 130), "inside")
    for i in range(base, len(m.tris)):      # seen from within
        m.tris[i], m.uvs[i] = m.tris[i][::-1], m.uvs[i][::-1]
    m.cap(inner[-1], (2 * 290, 2 * 232), 560, "hole", (0, 1, 0))
    # the strap: sewn on below the mouth and low down, standing off the back side in a loop
    path = ((-0.018, -0.0470), (-0.045, -0.0535), (-0.072, -0.0690), (-0.115, -0.0870), (-0.185, -0.1000), (-0.260, -0.0990),
            (-0.325, -0.0860), (-0.375, -0.0640), (-0.412, -0.0455), (-0.460, -0.0360))
    strap = [[(x, y, z) for x, z in ((-0.015, z - 0.002), (0.015, z - 0.002), (0.015, z + 0.002), (-0.015, z + 0.002))] for y, z in path]
    first = len(m.tris)
    m.tube(strap, box(512, 262, 262, 44, 246), "strap")
    for i in range(first, len(m.tris)):
        m.smooth[i] = False
    # a dozen arrows
    rng = np.random.default_rng(23)
    spots = [(0.036, TAU * i / 8 + 0.2) for i in range(8)] + [(0.015, TAU * i / 4 + 0.6) for i in range(4)]
    for n, (r, a) in enumerate(spots):
        r += rng.uniform(-0.003, 0.003)
        a += rng.uniform(-0.18, 0.18)
        top = rng.uniform(0.122, 0.178)
        foot = np.array((math.cos(a) * r * 0.75, -0.045, math.sin(a) * r * 0.75))
        head = np.array((math.cos(a) * r * 1.30 + rng.uniform(-0.006, 0.006), top, math.sin(a) * r * 1.30 + rng.uniform(-0.006, 0.006)))
        down = norm(foot - head)
        e1 = norm(np.cross(down, (0.0, 0.0, 1.0)))
        e2 = np.cross(down, e1)
        turn = rng.uniform(0, TAU)

        def shaft(d, rad):
            return [tuple(head + down * d + (e1 * math.cos(TAU * k / 4 + turn) + e2 * math.sin(TAU * k / 4 + turn)) * rad) for k in range(4)]
        rings = [shaft(0.0, 0.0046), shaft(float(np.linalg.norm(foot - head)), 0.0044)]
        m.tube(rings, box(512, *Q_SHAFT), "q_shaft")
        m.cap(rings[0], (2 * 290, 2 * 255), 1500, "nock", tuple(-down))
        for i in range(3):
            c = turn + TAU * i / 3
            out = e1 * math.cos(c) + e2 * math.sin(c)
            side = -np.cross(down, out)
            x0, y0, w, h0 = box(512, *Q_FEATHER[i])
            prof = ((0.030, 0.0), (0.043, 0.0134), (0.094, 0.0099), (0.140, 0.0))
            for face in (1, -1):
                for (da, ha), (db, hb) in zip(prof, prof[1:]):
                    base = len(m.verts)
                    pts, uvs = [], []
                    for d, hh in ((da, 0), (db, 0), (db, hb), (da, ha)):
                        pts.append(tuple(head + down * d + out * (0.004 + hh) + side * face * 0.00012))
                        uvs.append(((x0 + (d - 0.030) / 0.110 * w) / 1024, (y0 + hh / 0.014 * h0) / 1024))
                    m.verts += pts
                    for tri in ((0, 1, 2), (0, 2, 3)):
                        p = [np.array(pts[q]) for q in tri]
                        m.face([base + q for q in tri], [uvs[q] for q in tri], "q_feather", False, sum(p) / 3 - side * face)
    return m


def quiver_surface(P, N, part):
    n = len(P)
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    depth = -y
    a = np.arctan2(z, x)
    grain = vnoise(P, 750, 141)
    crease = smooth(0.60, 0.80, fbm(P, (90, 260, 90), 142))
    base = np.array((0.270, 0.170, 0.102))
    col = base * (1 + 0.45 * (fbm(P, 28, 143) - 0.5) + 0.22 * (grain - 0.5) + 0.18 * (fbm(P, 110, 144) - 0.5))[:, None]
    h = 0.00030 * (grain - 0.5) - 0.00030 * crease + 0.0009 * (fbm(P, (40, 18, 40), 145) - 0.5)
    # scuffed pale where it knocks against things, dark with hand grease and mud
    rub = smooth(0.54, 0.76, fbm(P, (55, 30, 55), 146)) * (0.45 + 0.55 * smooth(0.0, 0.5, N[:, 2]))
    rub = np.maximum(rub, smooth(0.004, 0.0, np.abs(depth - 0.047)) * 0.6)
    col = mix(col, np.array((0.48, 0.34, 0.21)), rub * 0.6)
    col *= (1 - 0.30 * crease - 0.30 * smooth(0.45, 0.75, fbm(P, 45, 147)))[:, None]
    col = mix(col, np.array((0.23, 0.19, 0.13)), smooth(0.45, 0.62, depth + (fbm(P, 30, 148) - 0.5) * 0.12) * 0.5)

    bag = (part == "bag") | (part == "foot")
    # the band at the mouth and the boot at the foot are thicker pieces, darker, sewn on
    band = bag & ((depth < 0.047) | (depth > 0.549))
    col = np.where(band[:, None], col * 0.74, col)
    h = h + 0.0009 * band
    thread = np.array((0.60, 0.49, 0.31))

    def stitches(across, along):
        """A row of slanted stitches: across is the distance from the row, along runs down it."""
        t = ((along + across * 0.6) / 0.0085) % 1.0
        on = smooth(0.0016, 0.0009, np.abs(across)) * smooth(0.10, 0.22, t) * smooth(0.72, 0.60, t)
        hole = smooth(0.0022, 0.0012, np.abs(across)) * smooth(0.14, 0.04, np.abs(t - 0.78))
        return on, hole

    round_ = a * 0.052
    for d0 in (0.010, 0.040, 0.556):
        on, hole = stitches(depth - d0, round_)
        col = mix(col, thread, on * bag)
        col *= 1 - 0.55 * (hole * bag)[:, None]
        h += (0.0006 * on - 0.0005 * hole) * bag
    off = (np.angle(np.exp(1j * (a - SEAM)))) * 0.052
    seam = bag & (depth > 0.047) & (depth < 0.549)
    ridge = smooth(0.006, 0.0, np.abs(off))
    h += (0.0012 * ridge - 0.0009 * smooth(0.0012, 0.0, np.abs(off))) * seam
    col *= 1 - 0.45 * (smooth(0.0012, 0.0003, np.abs(off)) * seam)[:, None]
    for side in (-0.0042, 0.0042):
        on, hole = stitches(off - side, depth)
        col = mix(col, thread, on * seam)
        col *= 1 - 0.55 * (hole * seam)[:, None]
        h += (0.0006 * on - 0.0005 * hole) * seam

    sel = part == "strap"
    col = np.where(sel[:, None], col * 0.88, col)
    for side in (-0.0110, 0.0110):
        on, hole = stitches(x - side, y)
        col = mix(col, thread * 0.8, on * sel * 0.8)
        h += 0.0004 * on * sel
    # where the strap is sewn down
    for d0 in (0.035, 0.437):
        for off_ in (-0.008, 0.008):
            on, hole = stitches(depth - d0 - off_, x)
            col = mix(col, thread, on * sel)

    col = np.where((part == "inside")[:, None], col * np.clip(0.75 - depth / 0.07, 0.1, 1)[:, None], col)
    col = np.where((part == "hole")[:, None], 0.035, col)
    end = part == "nock"
    col = np.where(end[:, None], np.array((0.36, 0.27, 0.17)), col)
    h = np.where(end, 0.0, h)
    return col, h


def quiver_paste(alb, nrm):
    """Feathers and shafts are cut from the arrow's own pictures, so they are the same arrows."""
    for name, pic in (("albedo", alb), ("normal", nrm)):
        src = Image.open(OUT / f"arrow_{name}.jpg")
        H = src.height

        def cut(x, y, w, h):        # from the bottom left
            return src.crop((x, H - y - h, x + w, H - y))

        def lay(img, x, y, w, h, pad=3):
            a = np.asarray(img.resize((w, h), Image.LANCZOS), np.float32)[::-1] / 255
            a = np.pad(a, ((pad, pad), (pad, pad), (0, 0)), "edge")
            pic[y - pad:y + h + pad, x - pad:x + w + pad] = a
        for i, where in enumerate(Q_FEATHER):
            lay(cut(92, 4 + i * 62, 416, 56), *where)
        # the arrow's first shaft strip runs from the nock to 255 mm; take the top 200 of it
        x, y, w, h = Q_SHAFT
        lay(cut(4, 4, 36, int(504 * STUB / 0.255)), x, y, w, h)
        for d0, d1 in ((0.0015, 0.0105), (0.0245, 0.0335), (0.136, 0.149)):
            lay(cut(262, 196, 70, 72), x, y + int(h * d0 / STUB), w, max(3, int(h * (d1 - d0) / STUB)), pad=0)
    alb[254:256, 285:296] = (0.09, 0.06, 0.04)      # the string's slot in each nock end


# ------------------------------------------------------------------ making one

def finish(name, m, size, surface, e, ao_off=(), grade=None, cav=0.0006, reach=0.035, lone=(), paste=None):
    """Mesh, bake and export. ao_off: parts left unshaded. lone: parts that shade only themselves."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(x, -z, y) for x, y, z in m.verts], [], m.tris)
    mesh.polygons.foreach_set("use_smooth", m.smooth)
    layer = mesh.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", [c for tri in m.uvs for uv in tri for c in uv])
    mesh.materials.append(bpy.data.materials.new(name))
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    mesh.calc_tangents(uvmap="UVMap")
    nl = len(mesh.loops)
    ln, lt, sign = np.zeros(nl * 3), np.zeros(nl * 3), np.zeros(nl)
    mesh.loops.foreach_get("normal", ln)
    mesh.loops.foreach_get("tangent", lt)
    mesh.loops.foreach_get("bitangent_sign", sign)
    back = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)
    ln, lt = back(ln.reshape(-1, 3)).reshape(-1, 3, 3), back(lt.reshape(-1, 3)).reshape(-1, 3, 3)
    sign = sign.reshape(-1, 3)
    V, T, TUV = np.array(m.verts), np.array(m.tris), np.array(m.uvs)
    parts = np.array(m.part)

    t, x, y, b = raster(TUV, size)
    P = (V[T[t]] * b[..., None]).sum(1)
    N = norm((ln[t] * b[..., None]).sum(1))
    tx = (lt[t] * b[..., None]).sum(1)
    tx = norm(tx - N * (tx * N).sum(1)[:, None])
    ty = np.cross(N, tx) * sign[t, 0][:, None]
    part = parts[t]
    print(name, "texels", len(t), flush=True)
    col, h = surface(P, N, part)
    hx = (surface(P + tx * e, N, part)[1] - surface(P - tx * e, N, part)[1]) / (2 * e)
    hy = (surface(P + ty * e, N, part)[1] - surface(P - ty * e, N, part)[1]) / (2 * e)
    nt = norm(np.stack([-hx, -hy, np.ones(len(t))], 1))

    col = np.clip(col, 0, 1) * (1 - 0.20 * np.clip(-h / cav, 0, 1))[:, None]
    vn = np.zeros((len(V), 3))
    np.add.at(vn, T.reshape(-1), ln.reshape(-1, 3))
    vn = norm(vn)
    B = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)
    ao_v = occlusion(ob, B(V), B(vn), reach=reach)
    for p in lone:
        sel = np.unique(T[parts == p])
        ids = {int(v): i for i, v in enumerate(sel)}
        alone = bpy.data.meshes.new("lone")
        alone.from_pydata([(v[0], -v[2], v[1]) for v in V[sel]], [], [[ids[int(i)] for i in tri] for tri in T[parts == p]])
        other = bpy.data.objects.new("lone", alone)
        bpy.context.scene.collection.objects.link(other)
        bpy.context.view_layer.update()
        ao_v[sel] = occlusion(other, B(V[sel]), B(vn[sel]), reach=reach)
        bpy.data.objects.remove(other)
    for p in ao_off:
        ao_v[np.unique(T[parts == p])] = 1.0
    ao = (ao_v[T[t]] * b).sum(1)
    col *= (0.80 + 0.20 * ao)[:, None]
    if grade:
        col = grade(col, part)
    col = lin(np.clip(col, 0, 1))

    alb = np.zeros((size, size, 3), np.float32)
    nrm = np.zeros((size, size, 3), np.float32)
    done = np.zeros((size, size), bool)
    alb[y, x] = srgb(col)
    nrm[y, x] = nt * 0.5 + 0.5
    done[y, x] = True
    ix = distance_transform_edt(~done, return_distances=False, return_indices=True)
    alb, nrm = alb[ix[0], ix[1]], nrm[ix[0], ix[1]]
    if paste:
        paste(alb, nrm)
    Image.fromarray((alb[::-1] * 255 + 0.5).astype(np.uint8)).save(OUT / f"{name}_albedo.jpg", quality=93)
    Image.fromarray((nrm[::-1] * 255 + 0.5).astype(np.uint8)).save(OUT / f"{name}_normal.jpg", quality=95, subsampling=0)

    colour = mesh.color_attributes.new("Color", "BYTE_COLOR", "CORNER")
    loops = np.ones((nl, 4), np.float32)
    loops[:, 0] = ao_v[T.reshape(-1)]
    loops[:, 1] = np.repeat(parts == "string", 3)
    loops[:, 2] = 0.0
    colour.data.foreach_set("color", loops.ravel())
    mesh.color_attributes.active_color = colour
    mesh.free_tangents()
    bpy.ops.export_scene.gltf(filepath=str(OUT / f"{name}.glb"), export_format="GLB", export_image_format="NONE", export_normals=True,
                              export_texcoords=True, export_tangents=True, export_apply=True, export_yup=True,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_cameras=False, export_lights=False,
                              export_animations=False)
    print(name.upper(), "tris", len(mesh.polygons), "filled", round(float(done.mean()), 3), "bounds", V.min(0).round(4),
          V.max(0).round(4), flush=True)


def grade_bow(col, part):
    """The stave's middle colour is moved to what the sword's wood averages."""
    sel = part == "stave"
    want = np.array((0.46, 0.35, 0.21))
    for _ in range(6):
        col[sel] = np.clip(col[sel] * (want / col[sel].mean(0)), 0, 0.72)
    print("wood mean (sRGB)", np.round(col[sel].mean(0), 3), flush=True)
    return col


def main():
    OUT.mkdir(exist_ok=True)
    which = sys.argv[1:] or ("bow", "arrow", "quiver")
    if "bow" in which:
        finish("bow", bow_model(), 1024, bow_surface, 0.0003, ao_off=("string",), grade=grade_bow)
    if "arrow" in which:
        finish("arrow", arrow_model(), 512, arrow_surface, 0.00025, cav=0.0004, reach=0.012)
    if "quiver" in which:      # takes its arrows' pictures from the arrow's atlas
        finish("quiver", quiver_model(), 512, quiver_surface, 0.0006, cav=0.0012, reach=0.05, paste=quiver_paste)


if __name__ == "__main__":
    main()
