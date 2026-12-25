"""The practice sword the player holds: an ash waster, one hand and a half.

    python3 /home/claude/work/hh/bl.py - tools/sword.py

Writes combat/sword.glb, sword_albedo.jpg and sword_normal.jpg. Everything here is in glTF axes (metres):
origin at the middle of the main hand, blade up +Y, crossguard along X, flats facing +Z and -Z. It matches
`blade` in people_cast.py. The atlas is laid out by hand so the blade gets most of it; colour and relief are
worked out texel by texel from the place on the sword, on the normals and tangents Blender will export.
The grain is partly Poly Haven's oak_veneer_01 (CC0).
"""

import json
import math
import subprocess
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from people_bake import fbm, raster, sample, vnoise  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "combat"
DL = ROOT / "tools/cache/dl/surfaces"
SIZE = 1024
TAU = math.tau

WOOD = np.array((0.40, 0.29, 0.17))      # the wood before its last grading (linear)
WOOD_SEEN = np.array((0.46, 0.35, 0.21))  # what the finished wood averages in the picture (sRGB)
PALEST = np.array((0.60, 0.48, 0.32))
LEATHER = np.array((0.105, 0.058, 0.034))

# ------------------------------------------------------------------ the shape

# half width and half thickness of the blade up its length
BL_Y = (0.072, 0.11, 0.42, 0.74, 0.800, 0.835, 0.857, 0.872, 0.881, 0.885)
BL_W = (0.0248, 0.0250, 0.0219, 0.0185, 0.0172, 0.0153, 0.0128, 0.0097, 0.0060, 0.0015)
BL_T = (0.0110, 0.0110, 0.0092, 0.0078, 0.0074, 0.0069, 0.0062, 0.0050, 0.0033, 0.0008)

# one side of the section from the +X edge to the -X edge: across, through (both as parts of the half sizes)
HALF = ((1.0, 0.0), (0.945, 0.47), (0.79, 0.78), (0.48, 0.99), (0.0, 0.84), (-0.48, 0.99), (-0.79, 0.78),
        (-0.945, 0.47), (-1.0, 0.0))

# notches knocked out of the edges: side, height, depth, half length
NICKS = ((1, 0.296, 0.0019, 0.0048), (1, 0.611, 0.0026, 0.0062), (1, 0.709, 0.0013, 0.0035),
         (-1, 0.228, 0.0012, 0.0036), (-1, 0.414, 0.0022, 0.0055), (-1, 0.662, 0.0018, 0.0045), (-1, 0.768, 0.0011, 0.0034))


def blade_rings():
    ys = set(BL_Y) | {0.475}
    for _, y, _, h in NICKS:
        ys |= {round(y - h, 5), round(y - h * 0.15, 5), round(y + h, 5)}
    rings = []
    for y in sorted(ys):
        w, t = np.interp(y, BL_Y, BL_W), np.interp(y, BL_Y, BL_T)
        # the hollow dies out towards the guard and the point
        hollow = np.clip((y - 0.10) / 0.07, 0, 1) * np.clip((0.80 - y) / 0.09, 0, 1)
        section = [(x, z + (1 - hollow) * 0.13 * (abs(x) < 0.3)) for x, z in HALF]
        ring = [(x, z) for x, z in section] + [(x, -z) for x, z in section[-2:0:-1]]
        pts = []
        for x, z in ring:
            px = x * w
            for side, ny, depth, half in NICKS:
                if x * side > 0.75:
                    dip = max(0.0, 1 - abs(y - (ny - half * 0.15)) / (half * 0.9))
                    px -= side * depth * dip * (1.0 if abs(x) > 0.99 else 0.55)
            pts.append((px, y, z * t))
        rings.append(pts)
    return rings


def guard_rings():
    """Lengthwise along X: a squared bar with its corners taken off, a little thinner at the ends."""
    rings = []
    for x, s in ((-0.108, 0.62), (-0.1045, 0.80), (-0.072, 0.89), (-0.031, 1.0), (0.031, 1.0), (0.072, 0.89), (0.1045, 0.80), (0.108, 0.62)):
        h, d = 0.017 * s, 0.016 * s
        if abs(x) < 0.04:
            h, d = 0.017, 0.016
        c = 0.005 * s
        ring = [(d, -h + c), (d, h - c), (d - c, h), (-d + c, h), (-d, h - c), (-d, -h + c), (-d + c, -h), (d - c, -h)]
        rings.append([(x, 0.064 + y, z) for z, y in ring])
    return rings


def lathe_rings(profile, sides, flat=1.0, turn=0.0):
    return [[(math.cos(TAU * k / sides + turn) * r, y, math.sin(TAU * k / sides + turn) * r * flat) for k in range(sides)]
            for y, r in profile]


GRIP = ((-0.167, 0.0168), (-0.163, 0.0185), (-0.1535, 0.0185), (-0.1515, 0.0167), (-0.085, 0.0171), (-0.010, 0.0175),
        (0.0355, 0.0171), (0.0375, 0.0187), (0.047, 0.0187), (0.050, 0.0170))
POMMEL = ((-0.214, 0.0135), (-0.2115, 0.021), (-0.2025, 0.0268), (-0.191, 0.0270), (-0.178, 0.0222), (-0.169, 0.0172),
          (-0.165, 0.0180), (-0.1635, 0.0160))

# Where each part goes in the atlas: pixels from the bottom left, (x, y, width, height). `flip` lays the
# length of the part along the picture's height.


class Mesh:
    def __init__(self):
        self.verts, self.tris, self.uvs, self.part, self.smooth = [], [], [], [], []

    def tube(self, rings, box, part, along_u=False, seam=0):
        """Skin the rings; the strip is unrolled into box, round it one way and along it the other."""
        n = len(rings[0])
        base = len(self.verts)
        for ring in rings:
            self.verts.extend(ring)
        R = np.array(rings)
        mid = R.mean(1)
        step = np.linalg.norm(np.diff(mid, axis=0), axis=1)
        # length along the surface as much as along the axis, so end slopes do not smear
        slope = np.linalg.norm(np.diff(R, axis=0), axis=2).mean(1)
        along = np.r_[0, np.cumsum(np.maximum(step, slope))]
        big = R[np.argmax([np.linalg.norm(np.diff(np.r_[r, r[:1]], axis=0), axis=1).sum() for r in R])]
        arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[big, big[:1]], axis=0), axis=1))]
        x, y, w, h = box

        def uv(k, i):
            a, b = arc[k] / arc[-1], along[i] / along[-1]
            return ((x + b * w) / SIZE, (y + (1 - a) * h) / SIZE) if along_u else ((x + a * w) / SIZE, (y + b * h) / SIZE)

        for i in range(len(rings) - 1):
            for k in range(n):
                q = [(k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1)]
                v = [base + ii * n + kk % n for kk, ii in q]
                for a, b, c in ((0, 1, 2), (0, 2, 3)):
                    self.face([v[a], v[b], v[c]], [uv(*q[a]), uv(*q[b]), uv(*q[c])], part, True, mid[i:i + 2].mean(0))

    def cap(self, ring, centre_px, px_per_m, part, towards):
        """A flat end with its own round patch of end grain."""
        base = len(self.verts)
        pts = np.array(ring)
        self.verts.extend(ring)
        axis = np.array(towards, float)
        e1 = np.array((1.0, 0, 0)) if abs(axis[0]) < 0.9 else np.array((0, 0, 1.0))
        e2 = np.cross(axis, e1)
        mid = pts.mean(0)
        uv = [((centre_px[0] + (p - mid) @ e1 * px_per_m) / SIZE, (centre_px[1] + (p - mid) @ e2 * px_per_m) / SIZE) for p in pts]
        for k in range(1, len(ring) - 1):
            self.face([base, base + k, base + k + 1], [uv[0], uv[k], uv[k + 1]], part, False, mid - axis)

    def face(self, v, uv, part, smooth, inside):
        p = [np.array(self.verts[i]) for i in v]
        normal = np.cross(p[1] - p[0], p[2] - p[0])
        if np.linalg.norm(normal) < 1e-12:
            return
        if normal @ (sum(p) / 3 - inside) < 0:
            v, uv = v[::-1], uv[::-1]
        self.tris.append(v)
        self.uvs.append(uv)
        self.part.append(part)
        self.smooth.append(smooth)


def model():
    m = Mesh()
    rings = blade_rings()
    # the blade in two lengths side by side
    half = min(range(len(rings)), key=lambda i: abs(rings[i][0][1] - 0.475))
    m.tube(rings[:half + 1], (8, 8, 272, 1008), "blade")
    m.tube(rings[half:], (296, 8, 272, 1008), "blade")
    m.cap(rings[-1], (590, 1000), 2600, "end", (0, 1, 0))
    guard = guard_rings()
    m.tube(guard, (584, 8, 432, 268), "guard", along_u=True)
    m.cap(guard[0], (608, 960), 1500, "end", (-1, 0, 0))
    m.cap(guard[-1], (672, 960), 1500, "end", (1, 0, 0))
    m.tube(lathe_rings(GRIP, 12), (584, 290, 300, 620), "grip")
    pommel = lathe_rings(POMMEL, 12, 0.90)
    m.tube(pommel, (896, 290, 120, 620), "pommel")
    m.cap(pommel[0], (750, 966), 3400, "end", (0, -1, 0))
    return m


def to_blender(m):
    mesh = bpy.data.meshes.new("sword")
    mesh.from_pydata([(x, -z, y) for x, y, z in m.verts], [], m.tris)
    mesh.polygons.foreach_set("use_smooth", m.smooth)
    layer = mesh.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", [c for tri in m.uvs for uv in tri for c in uv])
    mat = bpy.data.materials.new("sword")
    mesh.materials.append(mat)
    mesh.update()
    ob = bpy.data.objects.new("sword", mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ------------------------------------------------------------------ the surface

def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def marks():
    """Where other swords have met this one: dents on the edges, scratches across the flats."""
    rng = np.random.default_rng(41)
    dents = []
    # in bunches, where blades have met again and again, and a scatter of single knocks
    bunches = [(0.14 + 0.72 * rng.beta(2.2, 1.6), rng.choice((-1, 1))) for _ in range(17)]
    for i in range(175):
        if i < 115:
            y, side = bunches[rng.integers(len(bunches))]
            y += rng.normal(0, 0.012)
        else:
            y, side = 0.12 + 0.76 * rng.random(), rng.choice((-1, 1))
        y = float(np.clip(y, 0.10, 0.872))
        x = side * np.interp(y, BL_Y, BL_W) * rng.uniform(0.80, 1.04)
        z = rng.choice((-1, 1)) * np.interp(y, BL_Y, BL_T) * rng.uniform(0.0, 0.8)
        big = rng.random() ** 2.6
        dents.append(dict(c=(x, y, z), tilt=rng.normal(0, 0.65), long=0.0007 + 0.0024 * big, wide=0.0026 + 0.0080 * big * rng.uniform(.6, 1.3),
                          deep=0.00020 + 0.0010 * big, tone=rng.uniform(-1, 1)))
    for _, y, depth, h in NICKS:
        for side, ny, *_ in NICKS:
            if ny == y:
                dents.append(dict(c=(side * (np.interp(y, BL_Y, BL_W) - depth), y - h * 0.15, 0.0), tilt=rng.uniform(-0.3, 0.3),
                                  long=h * 0.75, wide=0.010, deep=0.0004, tone=rng.uniform(0.2, 1.0)))
    # a few bruises on the guard and pommel
    for i in range(16):
        x = rng.uniform(-0.104, 0.104)
        dents.append(dict(c=(x, 0.064 + rng.choice((-1, 1)) * 0.013, rng.choice((-1, 1)) * 0.012), tilt=rng.uniform(-1, 1),
                          long=rng.uniform(.0012, .003), wide=rng.uniform(.004, .008), deep=rng.uniform(.0003, .0009), tone=rng.uniform(-1, .6)))
    scratches = []
    for i in range(110):
        y = 0.11 + 0.75 * rng.beta(1.9, 1.5)
        x = rng.uniform(-0.022, 0.022)
        angle = rng.choice((-1, 1)) * rng.uniform(0.15, 1.1)
        scratches.append(dict(c=(x, y), d=(math.cos(angle), math.sin(angle)), face=rng.choice((-1, 1)),
                              long=rng.uniform(0.004, 0.022), wide=rng.uniform(0.00022, 0.0006), tone=rng.uniform(-1, 1)))
    return dents, scratches


DENTS, SCRATCHES = marks()


def battered(P, N, fine):
    """Depth (negative, metres), how bruised dark and how freshly pale each point is."""
    n = len(P)
    h, dark, pale = np.zeros(n), np.zeros(n), np.zeros(n)
    jag = (fbm(P, 420, 77) - 0.5) * 0.9
    for d in DENTS:
        c = np.array(d["c"])
        near = np.flatnonzero((np.abs(P - c) < 0.016).all(1))
        if not len(near):
            continue
        q = P[near] - c
        across = q[:, 1] - d["tilt"] * q[:, 0]
        r = np.sqrt((across / d["long"]) ** 2 + (q[:, 0] / d["wide"]) ** 2 + (q[:, 2] / d["wide"]) ** 2) + jag[near] * 0.55
        bowl = smooth(1.15, 0.35, r)
        h[near] -= d["deep"] * bowl
        if d["tone"] > 0.25:        # fresh: the pale wood under the grime
            pale[near] = np.maximum(pale[near], smooth(1.0, 0.55, r) * (d["tone"] * 0.9))
        else:                       # old: bruised and dirty
            dark[near] = np.maximum(dark[near], smooth(1.6, 0.2, r) * (0.18 + 0.5 * -min(d["tone"], 0)) * (0.5 + jag[near] + 0.5))
    for s in SCRATCHES:
        cx, cy = s["c"]
        near = np.flatnonzero((np.abs(P[:, 0] - cx) < 0.02) & (np.abs(P[:, 1] - cy) < 0.02) & (N[:, 2] * s["face"] > 0.35))
        if not len(near):
            continue
        q = P[near, :2] - (cx, cy)
        a = q @ s["d"]
        b = q @ (-s["d"][1], s["d"][0]) + (jag[near]) * 0.0004
        line = smooth(s["wide"], s["wide"] * 0.3, np.abs(b)) * smooth(s["long"] / 2, s["long"] / 5, np.abs(a))
        h[near] -= 0.00016 * line
        if s["tone"] > 0.1:
            pale[near] = np.maximum(pale[near], line * 0.55 * s["tone"])
        else:
            dark[near] = np.maximum(dark[near], line * -0.6 * s["tone"])
    return h, dark, pale


def rings_of(P):
    """Growth rings of the log the sword was sawn from: its heart lies off to one side and runs a touch askew."""
    cx = 0.047 + (P[:, 1] - 0.3) * 0.035 + (fbm(P, (3, 4.5, 3), 5) - 0.5) * 0.018
    cz = 0.030 + (fbm(P, (3, 3.5, 3), 6) - 0.5) * 0.022
    r = np.hypot(P[:, 0] - cx, (P[:, 2] - cz) * 1.25)
    r = r + (fbm(P, (60, 14, 60), 8) - 0.5) * 0.0032 + (fbm(P, 2.2, 9) - 0.5) * 0.01
    f = (r / 0.0047) % 1.0
    # open pored spring wood, then dense summer wood
    early = smooth(0.0, 0.10, f) * smooth(0.46, 0.22, f)
    return early, (vnoise((r / 0.0047).astype(int)[:, None] * np.ones((1, 3)) * 1.0 + 0.5, 1.0, 3) - 0.5)


def veneer():
    out = DL / "oak_veneer_01_color.jpg"
    if not out.exists():
        DL.mkdir(parents=True, exist_ok=True)
        info = DL / "oak_veneer_01.json"
        if not info.exists():
            subprocess.run(["curl", "-sfL", "https://api.polyhaven.com/files/oak_veneer_01", "-o", str(info)], check=True)
        url = json.loads(info.read_text())["Diffuse"]["2k"]["jpg"]["url"]
        subprocess.run(["curl", "-sfL", "--retry", "3", url, "-o", str(out)], check=True)
    g = np.asarray(Image.open(out).convert("L"), np.float32) / 255
    g = g / gaussian_filter(g, 30, mode="wrap")
    return np.repeat(g[..., None], 3, 2)


GRAIN_PICTURE = veneer()


def wood(P, N, guard_bar):
    """Colour (linear) and height (metres) of the bare worn ash at points of the sword."""
    # the crossguard is its own piece, with the grain running along it
    G = np.where(guard_bar[:, None], np.stack([P[:, 1] - 0.064, P[:, 0] + 0.31, P[:, 2]], 1), P)
    Gn = np.where(guard_bar[:, None], N[:, [1, 0, 2]], N)
    early, year = rings_of(G)
    fine = vnoise(G, (1500, 85, 1500), 21)
    pores = smooth(0.56, 0.74, fine) * (0.25 + 0.75 * early)
    # the veneer's own figure, laid on from whichever side faces it
    lum = 0
    for axis, across in ((2, 0), (0, 2)):
        w = np.abs(Gn[:, axis]) ** 4
        lum = lum + sample(GRAIN_PICTURE, G[:, across] / 0.30 + 0.37, G[:, 1] / 0.75)[:, 0] * w
    lum = lum / (np.abs(Gn[:, 2]) ** 4 + np.abs(Gn[:, 0]) ** 4 + 1e-6)
    flat = np.abs(Gn[:, 1]) > 0.8
    lum = np.where(flat, 1.0, lum)

    tone = (1.0 + 0.11 * year - 0.20 * early - 0.34 * pores) * (1 + 0.75 * (lum - 1))
    tone *= 1 + 0.10 * (vnoise(G, (240, 16, 240), 24) - 0.5) * 2          # long streaks
    col = WOOD * tone[:, None]
    col *= 1 + early[:, None] * np.array((0.03, -0.02, -0.06))
    # broad stains: sweat, weather, years of oil
    m = fbm(P, (28, 14, 28), 31)
    col *= (1 + 0.55 * (m - 0.5))[:, None] * (1 + np.clip(fbm(P, 9, 32) - 0.5, -0.3, 0.3)[:, None] * np.array((0.35, 0.18, 0.0)))
    grey = smooth(0.55, 0.78, fbm(P, (55, 22, 55), 33))
    col += (col.mean(1, keepdims=True) * np.array((0.62, 0.60, 0.57)) - col) * (grey * 0.32)[:, None]

    # hands: dark and smooth about the guard, the lower blade where it is half-handed, and the pommel
    # old dirt in blotches and specks
    col *= (1 - 0.20 * smooth(0.52, 0.80, fbm(P, (130, 70, 130), 44)) - 0.13 * smooth(0.74, 0.86, vnoise(P, (700, 260, 700), 45)))[:, None]

    y = P[:, 1]
    grease = smooth(0.30, 0.085, y + (fbm(P, 45, 34) - 0.5) * 0.10) * 0.8
    grease = np.maximum(grease, smooth(-0.15, -0.195, y) * 0.5)
    guard = smooth(0.085, 0.078, y) * smooth(-0.16, -0.1, y)
    grease = np.where(guard > 0.5, 0.28 + 0.62 * smooth(0.42, 0.68, fbm(P, 38, 35)) * smooth(0.10, 0.02, np.abs(P[:, 0])), grease)
    col *= 1 - grease[:, None] * np.array((0.42, 0.50, 0.58))

    dents, dark, pale = battered(P, N, fine)
    # grime rubbed along the edges
    w = np.interp(y, BL_Y, BL_W)
    edge = smooth(w - 0.0065, w - 0.001, np.abs(P[:, 0])) * (y > 0.09)
    col *= 1 - (edge * smooth(0.40, 0.70, fbm(P, (160, 60, 160), 36)) * 0.28)[:, None]
    col += (WOOD * np.array((1.25, 1.25, 1.22)) - col) * (edge * smooth(0.56, 0.72, fbm(P, (240, 45, 240), 37)) * 0.45)[:, None]
    # freshly struck wood shows its pores in a paler ground
    col += (WOOD * np.array((1.55, 1.62, 1.70)) * (1 - 0.3 * pores)[:, None] - col) * (pale * 0.8)[:, None]
    col *= 1 - (np.clip(dark, 0, 1) * 0.66)[:, None] * np.array((0.9, 1.0, 1.1))

    # end grain drinks in the dirt: darker, with its pores as dots
    end = np.abs(N[:, 1]) > 0.86
    end &= (y > 0.8835) | (y < -0.2125)
    end |= guard_bar & (np.abs(N[:, 0]) > 0.86)
    dots = smooth(0.55, 0.72, vnoise(P, 1300, 39))
    col = np.where(end[:, None], col * (0.78 - 0.30 * early - 0.3 * dots * early)[:, None], col)
    height = dents - 0.00010 * pores - 0.00006 * early + 0.00030 * (fbm(G, (130, 28, 130), 40) - 0.5)
    height += 0.00010 * (vnoise(P, (900, 130, 900), 41) - 0.5) * (1 - 0.7 * grease)

    # two pegs through the guard and the blade's tang
    for px in (-0.0135, 0.0135):
        r = np.hypot(P[:, 0] - px, P[:, 1] - 0.064) + (fbm(P, 700, 42) - 0.5) * 0.0007
        face = (np.abs(P[:, 2]) > 0.012) & (y < 0.083) & (y > 0.046)
        peg = smooth(0.0049, 0.0043, r) * face
        gap = smooth(0.0007, 0.0002, np.abs(r - 0.0049)) * face
        peg_col = WOOD * (0.46 + 0.22 * ((r / 0.0016) % 1.0) - 0.2 * smooth(0.55, 0.75, vnoise(P, 1400, 43)))[:, None]
        col += (peg_col - col) * peg[:, None]
        col *= 1 - 0.65 * gap[:, None]
        height += peg * 0.0006 * (1 - (r / 0.005) ** 2).clip(0) - 0.0005 * gap
    return col, height


def grip(P, N):
    """A dark leather strip wound round, each turn lapping the last, with a band sewn on at both ends."""
    y = P[:, 1]
    a = np.arctan2(P[:, 2], P[:, 0]) / TAU
    wobble = (fbm(P, 60, 51) - 0.5) * 0.22
    band = (y < -0.1525) | (y > 0.0365)
    f = ((y / 0.0128) + a + wobble) % 1.0
    # rises to the lapping edge, then drops to the turn below
    lap = smooth(0.0, 0.16, f) * 0.35 + 0.65 * smooth(0.05, 0.90, f)
    lap *= smooth(1.0, 0.93, f)
    grain = vnoise(P, 1100, 52)
    crease = smooth(0.62, 0.80, fbm(P, (260, 620, 260), 53))
    height = 0.00115 * lap + 0.00013 * (grain - 0.5) - 0.00016 * crease
    step = smooth(0.09, 0.0, f) + smooth(0.95, 1.0, f)
    edge = smooth(0.66, 0.86, f) * smooth(0.96, 0.90, f)
    col = LEATHER * (1 + 0.55 * (fbm(P, 70, 54) - 0.5) + 0.25 * (grain - 0.5))[:, None]
    # rubbed through to tan on the raised edges and where the fingers close
    rub = edge * smooth(0.35, 0.62, fbm(P, 90, 55)) + 0.6 * smooth(0.55, 0.75, fbm(P, (55, 30, 55), 56))
    col += (np.array((0.235, 0.135, 0.072)) - col) * np.clip(rub, 0, 1)[:, None] * 0.75
    col *= 1 - 0.55 * step[:, None] - 0.25 * crease[:, None]
    col *= (1 - 0.35 * smooth(0.45, 0.72, fbm(P, (45, 28, 45), 59)))[:, None]

    rim = np.minimum(np.abs(y - np.where(y > 0, 0.0375, -0.1533)), np.abs(y - np.where(y > 0, 0.047, -0.163)))
    stitch_y = np.abs(y - np.where(y > 0, 0.0422, -0.158))
    stitch = smooth(0.0009, 0.0004, stitch_y) * smooth(0.55, 0.75, np.sin(a * TAU * 26))
    bh = 0.0006 * smooth(0.0, 0.0016, rim) + 0.00012 * (grain - 0.5) + 0.0004 * stitch
    bc = LEATHER * 0.85 * (1 + 0.5 * (fbm(P, 90, 57) - 0.5))[:, None]
    bc += (np.array((0.20, 0.115, 0.062)) - bc) * (smooth(0.0022, 0.0006, rim) * smooth(0.4, 0.7, fbm(P, 120, 58)))[:, None]
    bc += (np.array((0.17, 0.115, 0.065)) - bc) * (stitch * 0.7)[:, None]
    return np.where(band[:, None], bc, col), np.where(band, bh, height)


def surface(P, N, part):
    col, h = np.zeros((len(P), 3)), np.zeros(len(P))
    sel = part == "grip"
    col[sel], h[sel] = grip(P[sel], N[sel])
    sel = ~sel
    bar = (part == "guard") | ((part == "end") & (np.abs(P[:, 0]) > 0.1))
    col[sel], h[sel] = wood(P[sel], N[sel], bar[sel])
    return col, h


def srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 0) ** (1 / 2.4) - 0.055)


def toned(col):
    """Old oiled oak: the grain spread a little wider, the middle colour moved to where it was asked for, and
    nothing paler than a fresh dent."""
    mid = col.mean(0)
    col = mid * (np.maximum(col, 1e-4) / mid) ** 1.2
    gain = np.ones(3)
    for _ in range(12):
        out = np.minimum(srgb(np.clip(col * gain, 0, 1)), PALEST)
        gain *= (WOOD_SEEN / out.mean(0)) ** 2.0
    print("wood mean (sRGB)", np.round(out.mean(0), 3), "99.5 per cent under", np.round(np.percentile(out, 99.5, 0), 3), flush=True)
    return np.where(out <= 0.04045, out / 12.92, ((out + 0.055) / 1.055) ** 2.4)


def norm(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def occlusion(ob, P, N, rays=48, reach=0.035):
    tree = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
    rng = np.random.default_rng(3)
    d = norm(rng.normal(size=(rays, 3)))
    out = np.ones(len(P))
    for i, (p, n) in enumerate(zip(P, N)):
        hit = 0.0
        for v in d:
            v = norm(n + v)
            got = tree.ray_cast(Vector(p + n * 0.0004), Vector(v), reach)
            if got[0] is not None:
                hit += 1 - 0.5 * got[3] / reach
        out[i] = 1 - hit / rays
    return out


def main(name="sword", finish=toned, metal=()):
    """Also makes other blades, for tools that bring their own model() and surface(): see messer.py."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    OUT.mkdir(exist_ok=True)
    m = model()
    ob = to_blender(m)
    mesh = ob.data
    mesh.calc_tangents(uvmap="UVMap")
    nl = len(mesh.loops)
    ln, lt, sign = np.zeros(nl * 3), np.zeros(nl * 3), np.zeros(nl)
    mesh.loops.foreach_get("normal", ln)
    mesh.loops.foreach_get("tangent", lt)
    mesh.loops.foreach_get("bitangent_sign", sign)
    # Blender's Z up back to Y up
    back = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)
    ln, lt = back(ln.reshape(-1, 3)).reshape(-1, 3, 3), back(lt.reshape(-1, 3)).reshape(-1, 3, 3)
    sign = sign.reshape(-1, 3)
    V = np.array(m.verts)
    T = np.array(m.tris)
    TUV = np.array(m.uvs)

    t, x, y, b = raster(TUV, SIZE)
    P = (V[T[t]] * b[..., None]).sum(1)
    N = norm((ln[t] * b[..., None]).sum(1))
    tx = (lt[t] * b[..., None]).sum(1)
    tx = norm(tx - N * (tx * N).sum(1)[:, None])
    ty = np.cross(N, tx) * sign[t, 0][:, None]
    part = np.array(m.part)[t]
    # the shape's own normal for placing marks and grain
    face_n = norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]))[t]
    wall = np.where((part == "end")[:, None], face_n, N)

    print("texels", len(t), flush=True)
    col, h = surface(P, wall, part)
    e = 0.00035
    hx = (surface(P + tx * e, wall, part)[1] - surface(P - tx * e, wall, part)[1]) / (2 * e)
    hy = (surface(P + ty * e, wall, part)[1] - surface(P - ty * e, wall, part)[1]) / (2 * e)
    nt = norm(np.stack([-hx, -hy, np.ones(len(t))], 1))

    # dirt settles in whatever is hollow
    cav = np.clip(-h / 0.0009, 0, 1) * (part != "grip")
    col *= (1 - 0.22 * cav)[:, None]
    # occlusion per vertex: into the colour a little, and into vertex colour red
    vn = np.zeros((len(V), 3))
    vn_count = ln.reshape(-1, 3)
    np.add.at(vn, T.reshape(-1), vn_count)
    vn = norm(vn)
    B = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)
    ao_v = occlusion(ob, B(V), B(vn))
    ao = (ao_v[T[t]] * b).sum(1)
    col *= (0.82 + 0.18 * ao)[:, None]
    bare = part != "grip"
    col[bare] = finish(col[bare])

    alb = np.zeros((SIZE, SIZE, 3), np.float32)
    nrm = np.zeros((SIZE, SIZE, 3), np.float32)
    done = np.zeros((SIZE, SIZE), bool)
    col = np.clip(col, 0, 1)
    alb[y, x] = srgb(col)
    nrm[y, x] = nt * 0.5 + 0.5
    done[y, x] = True
    ix = distance_transform_edt(~done, return_distances=False, return_indices=True)
    alb, nrm = alb[ix[0], ix[1]], nrm[ix[0], ix[1]]
    Image.fromarray((alb[::-1] * 255 + 0.5).astype(np.uint8)).save(OUT / f"{name}_albedo.jpg", quality=93)
    Image.fromarray((nrm[::-1] * 255 + 0.5).astype(np.uint8)).save(OUT / f"{name}_normal.jpg", quality=95, subsampling=0)

    colour = mesh.color_attributes.new("Color", "BYTE_COLOR", "CORNER")
    loops = np.ones((nl, 4), np.float32)
    loops[:, 0] = ao_v[T.reshape(-1)]
    if metal:  # green says what is iron
        loops[:, 1] = np.repeat(np.isin(np.array(m.part), metal), 3)
    colour.data.foreach_set("color", loops.ravel())
    mesh.color_attributes.active_color = colour
    mesh.free_tangents()
    bpy.ops.export_scene.gltf(filepath=str(OUT / f"{name}.glb"), export_format="GLB", export_image_format="NONE", export_normals=True,
                              export_texcoords=True, export_tangents=True, export_apply=True, export_yup=True,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_cameras=False, export_lights=False,
                              export_animations=False)
    print(name.upper(), "tris", len(mesh.polygons), "filled", round(float(done.mean()), 3), "bounds", V.min(0).round(4), V.max(0).round(4), flush=True)


if __name__ == "__main__":
    main()
