"""The things you brew with, by hand. From the repo root:

    python3 /home/claude/work/hh/bl.py - tools/brewset.py

Makes brew/<name>.glb and their one paint, brew/brew_albedo.jpg, a square of it each (4 x 4, in the order of MODELS).
Built z up (y up in the game). Stone, wood and metal are unwrapped here and painted texel by texel from where each texel
is on the thing; the plant stuff is coloured by material, as tools/things.py does it.
"""

import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise
from PIL import Image

sys.path.insert(0, "tools")
import things as th  # noqa: E402
from things import blade_leaf, faces, loft, look, mottled, petal, span, tube  # noqa: E402

OUT = Path("brew")
TAU = math.tau
SIZE, ACROSS = 512, 4
sc = None


# ---- turned and cut solids, with their own unwrapping


def plain(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


def skin(name, rows, strips, sharp=50):
    """rows: rings of points (all the same count, closed round). strips: (i0, i1, k0, k1, u0, v0, u1, v1, turned), a
    piece of the skin from ring i0 to i1 and step k0 to k1 laid in that rectangle of the square."""
    n = len(rows[0])
    v = [tuple(p) for row in rows for p in row]
    f, uv = [], []
    length = [0.0]
    for a, b in zip(rows, rows[1:]):
        length.append(length[-1] + max(1e-4, sum((Vector(p) - Vector(q)).length for p, q in zip(a, b)) / n))
    for i0, i1, k0, k1, u0, v0, u1, v1, turned in strips:
        for i in range(i0, i1):
            for k in range(k0, k1):
                f.append((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k))
                q = []
                for ii, kk in ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k)):
                    a = (kk - k0) / (k1 - k0)
                    s = (length[ii] - length[i0]) / (length[i1] - length[i0])
                    x, y = (s, a) if turned else (a, s)
                    q.append((u0 + (u1 - u0) * x, v0 + (v1 - v0) * y))
                uv.append(q)
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    layer = me.uv_layers.new(name="paint")
    for p, q in zip(me.polygons, uv):
        p.use_smooth = True
        for li, t in zip(p.loop_indices, q):
            layer.data[li].uv = t
    me.materials.append(plain("solid"))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)  # the points on the axis
    bm.to_mesh(me)
    bm.free()
    me.set_sharp_from_angle(angle=math.radians(sharp))
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    return o


def turned(prof, n, rough=0.0, freq=60):
    rows = []
    for r, z in prof:
        row = []
        for k in range(n):
            a = TAU * k / n
            p = Vector((r * math.cos(a), r * math.sin(a), z))
            if rough and r > 0:
                d = noise.noise(p * freq) * rough
                p += Vector((math.cos(a), math.sin(a), 0)) * d
            row.append(p)
        rows.append(row)
    return rows


# the mortar's hollow is half a ball: radius 0.060 about (0, 0, 0.100)
def mortar():
    inner = [(0.060 * math.cos(t), 0.100 - 0.060 * math.sin(t)) for t in [math.radians(d) for d in (0, 10, 21, 32, 44, 56, 68, 79, 90)]]
    inner[-1] = (0.0, 0.040)
    outer = [(0, 0.004), (0.036, 0.003), (0.047, 0.0), (0.052, 0.002), (0.0525, 0.010), (0.049, 0.0155), (0.0505, 0.020), (0.060, 0.030), (0.0685, 0.043), (0.0735, 0.058), (0.0755, 0.074), (0.0758, 0.086), (0.0775, 0.091), (0.078, 0.097), (0.0765, 0.1022), (0.073, 0.1048), (0.068, 0.105), (0.0635, 0.1038), (0.0608, 0.1018)]
    prof = outer + inner
    cut, end, n = len(outer) - 4, len(prof) - 1, 38
    rows = turned(prof, n, 0.0011, 75)
    # the hollow and the rim stay true: only the outside is roughly dressed
    for i, (r, z) in enumerate(prof):
        if i >= cut + 1:
            rows[i] = [Vector((r * math.cos(TAU * k / n), r * math.sin(TAU * k / n), z)) for k in range(n)]
    strips = []
    for h, (k0, k1) in enumerate(((0, n // 2), (n // 2, n))):
        strips.append((0, cut, k0, k1, 0.004, 0.004 + h * 0.29, 0.996, 0.286 + h * 0.29, False))
        strips.append((cut, end, k0, k1, 0.004, 0.586 + h * 0.206, 0.996, 0.786 + h * 0.206, False))
    return [skin("mortar", rows, strips)]


def pestle():
    prof = [(0, -0.125), (0.008, -0.1242), (0.0148, -0.121), (0.0192, -0.115), (0.021, -0.106), (0.0205, -0.097), (0.0182, -0.087), (0.0150, -0.073), (0.01355, -0.058), (0.0135, -0.045), (0.0135, -0.015), (0.0135, 0.015), (0.0135, 0.045), (0.0128, 0.053), (0.0115, 0.058), (0.0145, 0.063), (0.0158, 0.067), (0.0135, 0.0715), (0.008, 0.0742), (0, 0.075)]
    rows = turned(prof, 20)
    return [skin("pestle", rows, [(0, len(prof) - 1, 0, 20, 0.006, 0.006, 0.994, 0.994, True)])]


# the pot's inside, (radius, height) from the lip down
PAN_IN = [(0.068, 0.1244), (0.067, 0.120), (0.0690, 0.110), (0.0732, 0.100), (0.0762, 0.090), (0.0772, 0.080), (0.0745, 0.070), (0.0645, 0.060), (0.050, 0.0535), (0.030, 0.0498), (0.0, 0.049)]


def pan():
    outer = [(0, 0.045), (0.028, 0.0455), (0.049, 0.0487), (0.064, 0.0555), (0.0755, 0.065), (0.0815, 0.075), (0.082, 0.082), (0.0805, 0.092), (0.077, 0.102), (0.0738, 0.111), (0.0742, 0.117), (0.0775, 0.1215), (0.0772, 0.124), (0.0735, 0.1252), (0.0695, 0.125)]
    prof = outer + PAN_IN
    cut, end, n = len(outer) - 2, len(prof) - 1, 36
    strips = []
    for h, (k0, k1) in enumerate(((0, n // 2), (n // 2, n))):
        strips.append((0, cut, k0, k1, 0.004, 0.004 + h * 0.215, 0.996, 0.212 + h * 0.215, False))
        strips.append((cut, end, k0, k1, 0.004, 0.436 + h * 0.19, 0.996, 0.622 + h * 0.19, False))
    out = [skin("pot", turned(prof, n), strips)]

    def rod(name, path, sides, rect, turned_=True):
        rows = []
        for i, (p, r) in enumerate(path):
            d = (Vector(path[min(i + 1, len(path) - 1)][0]) - Vector(path[max(i - 1, 0)][0])).normalized()
            u = d.orthogonal().normalized()
            v = d.cross(u)
            rows.append([Vector(p) + (u * math.cos(TAU * k / sides) + v * math.sin(TAU * k / sides)) * r for k in range(sides)])
        return skin(name, rows, [(0, len(path) - 1, 0, sides, *rect, turned_)])

    z = lambda x: 0.125 + 0.1125 * (x - 0.19)
    h = [(x, r) for x, r in ((0.0748, 0.0118), (0.0785, 0.0152), (0.085, 0.0126), (0.095, 0.012), (0.14, 0.012), (0.19, 0.012), (0.24, 0.012), (0.255, 0.0118), (0.259, 0.0142), (0.2655, 0.014), (0.2692, 0.010), (0.270, 0.0))]
    out.append(rod("handle", [((x, 0, z(x)), r) for x, r in h], 12, (0.004, 0.822, 0.996, 0.916)))
    for j in range(3):
        a = TAU * j / 3
        at = lambda q, zz: (q * math.cos(a), q * math.sin(a), zz)
        leg = [(at(0.049, 0.0495), 0.0105), (at(0.0535, 0.041), 0.0103), (at(0.0575, 0.022), 0.0082), (at(0.061, 0.008), 0.0078), (at(0.0635, 0.003), 0.0098), (at(0.064, 0.0), 0.0085), (at(0.064, 0.0), 0.0)]
        out.append(rod("leg", leg, 8, (0.004 + j * 0.332, 0.924, 0.326 + j * 0.332, 0.996)))
    return out


# ---- paint, from where each texel is


def vnoise(p, f, seed=0):
    """Smooth value noise over points p (N, 3), 0..1."""
    q = p * f + seed * 17.31
    i = np.floor(q).astype(np.int64)
    t = q - i
    t = t * t * (3 - 2 * t)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = ((i[:, 0] + dx) * 374761393 + (i[:, 1] + dy) * 668265263 + (i[:, 2] + dz) * 1440662683) & 0xFFFFFFFF
                h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
                h = (h ^ (h >> 16)) / 0xFFFFFFFF
                out = out + h * (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1]) * (t[:, 2] if dz else 1 - t[:, 2])
    return out


def mix(c, col, a):
    a = np.clip(a, 0, 1)[:, None]
    return c * (1 - a) + np.array(col, np.float32) / 255 * a


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def flat(p, col):
    return np.tile(np.array(col, np.float32) / 255, (len(p), 1))


def grain(c, p, amount=1.0, seed=0):
    """The small stuff stone and metal are made of: dark and pale specks."""
    c = c * (1 + amount * 0.22 * (vnoise(p, 700, seed + 1) - 0.5) + amount * 0.20 * (vnoise(p, 1500, seed + 2) - 0.5))[:, None]
    c = mix(c, (55, 46, 38), step(0.73, 0.83, vnoise(p, 520, seed + 3)) * 0.65 * amount)
    return mix(c, (188, 176, 156), step(0.75, 0.86, vnoise(p, 620, seed + 4)) * 0.55 * amount)


def paint_mortar(p):
    x, y, z = p.T
    r = np.hypot(x, y)
    inside = (np.sqrt(r * r + (z - 0.100) ** 2) < 0.0612) & (z < 0.1025)
    c = flat(p, (122, 108, 91))
    c = mix(c, (146, 134, 116), step(0.42, 0.72, vnoise(p, 38, 1)))
    c = mix(c, (96, 80, 63), step(0.45, 0.75, vnoise(p, 55, 2)))
    c = grain(c, p, 1.0)
    # chisel strokes: short slanting cuts, a dark trough and a lit lip
    rnd = random.Random(4)
    a = np.arctan2(y, x)
    dark, lit = np.zeros(len(p)), np.zeros(len(p))
    for row in range(8):
        for k in range(27):
            a0 = TAU * (k + rnd.uniform(-0.5, 0.5)) / 27 + row * 0.4
            z0 = 0.008 + row * 0.0115 + rnd.uniform(-0.007, 0.007)
            lean = math.radians(rnd.uniform(42, 88))
            L, w = rnd.uniform(0.0050, 0.0095), rnd.uniform(0.0007, 0.0012)
            du = ((a - a0 + math.pi) % TAU - math.pi) * np.maximum(r, 0.02)
            near = (np.abs(du) < 0.012) & (np.abs(z - z0) < 0.012) & ~inside
            u, v = du[near], z[near] - z0
            s = u * math.cos(lean) + v * math.sin(lean)
            t = -u * math.sin(lean) + v * math.cos(lean)
            end = np.clip(1 - (s / L) ** 4, 0, 1)
            dark[near] = np.maximum(dark[near], np.clip(1 - np.abs(t) / w, 0, 1) * end)
            lit[near] = np.maximum(lit[near], np.clip(1 - np.abs(t + w * 1.3) / w, 0, 1) * end)
    fade = 1 - step(0.090, 0.097, z)
    c = mix(c, (52, 42, 33), dark * (0.35 + 0.5 * vnoise(p, 60, 21)) * fade)
    c = mix(c, (178, 164, 143), lit * (0.2 + 0.45 * vnoise(p, 60, 22)) * fade)
    c = mix(c, (168, 156, 137), step(0.099, 0.104, z) * (~inside) * 0.6)  # the rim worn pale
    c = mix(c, (80, 64, 47), step(0.022, 0.0, z) * 0.6)
    # smooth inside, stained darker the lower it goes, with tide marks and streaks of green
    s = flat(p, (128, 113, 94))
    s = mix(s, (104, 87, 68), step(0.4, 0.7, vnoise(p, 45, 7)))
    s = grain(s, p, 0.5, 8)
    low = step(0.092, 0.050, z + 0.012 * (vnoise(p, 60, 9) - 0.5))
    s = mix(s, (74, 62, 40), low * 0.75)
    s = mix(s, (62, 66, 30), step(0.52, 0.75, vnoise(p * np.array((1, 1, 0.35)), 85, 11)) * low * 0.7)
    s = mix(s, (48, 36, 24), step(0.60, 0.80, vnoise(p, 130, 12)) * low * 0.5)
    for zz, q in ((0.078, 0.35), (0.066, 0.25)):
        s = mix(s, (64, 48, 32), np.clip(1 - np.abs(z - zz - 0.006 * (vnoise(p, 40, 13) - 0.5)) / 0.0016, 0, 1) * q)
    c = np.where(inside[:, None], s, c)
    # greasy drips over the lip
    run = step(0.62, 0.78, vnoise(p * np.array((1, 1, 0.16)), 90, 15)) * step(0.055, 0.095, z) * step(0.102, 0.093, z) * (~inside)
    return mix(c, (70, 55, 39), run * 0.35)


def paint_pestle(p):
    z = p[:, 2]
    q = p * np.array((1, 1, 0.06))
    c = flat(p, (196, 160, 112))
    c = mix(c, (210, 176, 128), step(0.35, 0.75, vnoise(q, 170, 1)) * 0.7)
    c = mix(c, (172, 134, 90), step(0.45, 0.80, vnoise(q, 420, 2)) * 0.35)  # the grain, faint
    c *= (1 + 0.05 * (vnoise(p, 900, 4) - 0.5))[:, None]
    # where the hand goes: browned and polished, fading out at both ends
    hand = step(-0.062, -0.030, z) * step(0.056, 0.030, z)
    c = mix(c, (138, 98, 62), hand * (0.55 + 0.2 * vnoise(p, 55, 5)))
    # the head: soaked with juice, its end rubbed pale again
    stain = step(-0.076, -0.102, z + 0.010 * (vnoise(p, 60, 6) - 0.5))
    c = mix(c, (96, 70, 42), stain * 0.9)
    c = mix(c, (82, 74, 38), step(0.45, 0.80, vnoise(p, 75, 7)) * stain * 0.5)
    c = mix(c, (170, 138, 96), step(-0.114, -0.124, z) * 0.5)
    for zz in (0.0555, -0.056):  # two turned lines
        c = mix(c, (112, 80, 50), np.clip(1 - np.abs(z - zz) / 0.0009, 0, 1) * 0.7)
    return c


def paint_pan(p):
    x, y, z = p.T
    r = np.hypot(x, y)
    zi = np.array([h for _, h in PAN_IN][::-1])
    ri = np.array([q for q, _ in PAN_IN][::-1])
    inside = (z > 0.0485) & (z < 0.1246) & (r < np.interp(z, zi, ri) + 0.0012)
    c = flat(p, (34, 29, 26))
    c = mix(c, (58, 44, 33), step(0.45, 0.72, vnoise(p, 42, 1)))
    c = mix(c, (15, 13, 12), step(0.50, 0.72, vnoise(p, 75, 2)) * 0.8)
    c = grain(c, p, 0.28, 3)
    c = mix(c, (16, 13, 11), step(0.078, 0.048, z) * 0.7)  # caked soot underneath
    c = mix(c, (92, 80, 68), step(0.64, 0.82, vnoise(p, 210, 4)) * step(0.055, 0.09, z) * 0.3)  # ash
    metal = flat(p, (122, 87, 50))
    metal = mix(metal, (146, 108, 62), step(0.3, 0.8, vnoise(p, 55, 5)))
    metal = mix(metal, (84, 60, 38), step(0.4, 0.85, vnoise(p, 120, 6)) * 0.7)
    metal = mix(metal, (70, 50, 32), step(0.45, 0.8, vnoise(p, 330, 8)) * 0.4)
    metal = mix(metal, (184, 146, 92), step(0.70, 0.82, vnoise(p * np.array((0.3, 0.3, 4)), 300, 7)) * 0.6)  # scouring
    metal = grain(metal, p, 0.25, 9)
    rim = step(0.1150, 0.1225, z + 0.006 * (vnoise(p, 90, 10) - 0.5)) * (r < 0.082)
    c = c * (1 - rim[:, None] * 0.9) + metal * rim[:, None] * 0.9
    end = step(0.175, 0.245, x + 0.035 * (vnoise(p, 70, 11) - 0.5)) * (z > 0.1)
    c = c * (1 - end[:, None] * 0.85) + metal * end[:, None] * 0.85
    for q, zz in ((0.0805, 0.0905), (0.0812, 0.0860)):  # two raised lines round the belly
        band = np.clip(1 - np.abs(z - zz) / 0.0013, 0, 1) * (r > 0.076) * (~inside)
        c = mix(c, (104, 80, 54), band * 0.6)
    s = flat(p, (84, 62, 41))
    s = mix(s, (112, 82, 50), step(0.45, 0.7, vnoise(p, 55, 12)))
    s = mix(s, (52, 40, 29), step(0.5, 0.75, vnoise(p, 120, 13)) * 0.8)
    a = np.arctan2(y, x)
    turns = np.stack((a * 0.02, r, z), 1)
    s = mix(s, (148, 112, 70), step(0.68, 0.82, vnoise(turns * np.array((0.6, 1, 4)), 340, 14)) * 0.5)
    s = grain(s, p, 0.3, 15)
    s = mix(s, (38, 30, 20), np.clip(1 - np.abs(z - 0.082 - 0.006 * (vnoise(p, 45, 16) - 0.5)) / 0.0022, 0, 1) * 0.5)
    s = s * (1 - step(0.114, 0.123, z)[:, None] * 0.8) + metal * step(0.114, 0.123, z)[:, None] * 0.8
    return np.where(inside[:, None], s, c)


def paint_powder(p):
    x, y, z = p.T
    r = np.hypot(x, y)
    a = np.arctan2(y, x)
    g = 0.78 + 0.16 * (vnoise(p, 130, 1) - 0.5) + 0.20 * (vnoise(p, 420, 2) - 0.5) + 0.22 * (vnoise(p, 1100, 3) - 0.5)
    g -= 0.20 * step(0.72, 0.86, vnoise(p, 650, 4))
    g += 0.14 * step(0.76, 0.88, vnoise(p, 760, 5))
    sw = np.sin(r * 1000 + a * 2 + 9 * vnoise(p, 55, 6))
    ring = step(0.010, 0.020, r) * step(0.044, 0.032, r) * step(0.42, 0.62, vnoise(p, 75, 7))
    g += ring * (0.10 * np.clip(sw * 2, -1, 1))
    return np.repeat(np.clip(g, 0.45, 0.97)[:, None], 3, 1).astype(np.float32)


# ---- the plant stuff


def kinds():
    m = dict(
        stem=mottled("p_stem", (0.075, 0.125, 0.030), (0.135, 0.20, 0.055), 400, 0.8),
        red=mottled("p_red", (0.50, 0.022, 0.006), (0.78, 0.095, 0.012), 110, 0.6),
        red2=mottled("p_red2", (0.28, 0.010, 0.012), (0.60, 0.040, 0.010), 130, 0.6),
        pod=mottled("p_pod", (0.060, 0.095, 0.040), (0.17, 0.23, 0.10), 250, 0.7),
        black=mottled("p_black", (0.008, 0.006, 0.012), (0.040, 0.025, 0.045), 500, 0.7),
        white=mottled("p_white", (0.72, 0.70, 0.56), (0.90, 0.88, 0.78), 200, 0.6),
        disc=mottled("p_disc", (0.62, 0.30, 0.004), (0.90, 0.58, 0.015), 600, 0.7),
        thread=mottled("p_thread", (0.14, 0.24, 0.055), (0.26, 0.38, 0.10), 300, 0.8),
        nettle=mottled("p_nettle", (0.028, 0.080, 0.022), (0.060, 0.135, 0.035), 260, 0.8),
        nettle2=mottled("p_nettle2", (0.065, 0.135, 0.032), (0.115, 0.20, 0.055), 260, 0.8),
        leaf=mottled("p_leaf", (0.072, 0.135, 0.035), (0.125, 0.19, 0.055), 300, 0.8),
        leaf2=mottled("p_leaf2", (0.15, 0.20, 0.060), (0.23, 0.26, 0.085), 300, 0.8),
        yellow=mottled("p_yellow", (0.72, 0.40, 0.012), (0.88, 0.62, 0.030), 300, 0.6),
        brown=mottled("p_brown", (0.10, 0.055, 0.018), (0.24, 0.15, 0.045), 300, 0.8),
    )
    for k, a, b in (("g1", 0.80, 0.95), ("g2", 0.56, 0.74), ("g3", 0.36, 0.55), ("g4", 0.68, 0.84)):
        m[k] = mottled("p_" + k, (a,) * 3, (b,) * 3, 350, 0.8)
    return m


def frame(r, up, tilt):
    """A normal near `up`, and a direction lying across it."""
    n = (Vector(up) + Vector((r.gauss(0, tilt), r.gauss(0, tilt), r.gauss(0, tilt)))).normalized()
    u = n.orthogonal().normalized()
    a = r.uniform(0, TAU)
    return n, u * math.cos(a) + n.cross(u) * math.sin(a)


def seed_head(out, c, d, s, m):
    """A poppy's capsule, ribbed, with its flat dark crown."""
    d = Vector(d).normalized()
    u = d.orthogonal().normalized()
    v = d.cross(u)
    ring = lambda q, z, k: c + d * z * s + (u * math.cos(TAU * k / 8) + v * math.sin(TAU * k / 8)) * q * s
    out.append(loft("pod", [[ring(q * (1 if k % 2 else 0.90), z, k) for k in range(8)] for q, z in ((0.0022, -0.008), (0.0058, -0.003), (0.0064, 0.003), (0.0046, 0.0068))], m["pod"], 60))
    out.append(loft("crown", [[ring(q * (1 if k % 2 else 0.55), z, k) for k in range(8)] for q, z in ((0.0058, 0.0066), (0.0060, 0.0078), (0.0015, 0.0094))], m["black"], 40))


def daisy(out, c, n, d, s, m, rays=10, wide=1.0):
    u, v = d, n.cross(d)
    for k in range(rays):
        a = TAU * k / rays
        e = u * math.cos(a) + v * math.sin(a)
        t = n.cross(e) * wide
        p0, p1 = c + e * 0.0030 * s, c + e * 0.0125 * s - n * 0.0022 * s
        out.append(faces("ray", [[p0 - t * 0.0011 * s, p1 - t * 0.0024 * s, p1 + t * 0.0024 * s, p0 + t * 0.0011 * s]], m["white"], 80))
    rg = [[c + n * z * s + (u * math.cos(TAU * k / 7) + v * math.sin(TAU * k / 7)) * q * s for k in range(7)] for q, z in ((0.0052, -0.0010), (0.0046, 0.0032), (0.0020, 0.0060))]
    out.append(loft("disc", rg, m["disc"], 70))


def wort(out, c, n, d, s, m):
    u, v = d, n.cross(d)
    for k in range(5):
        a = TAU * k / 5
        e = u * math.cos(a) + v * math.sin(a)
        blade_leaf(out, c, e + n * 0.3, 0.0105 * s, 0.0037 * s, m["yellow"], 2, face=n, droop=0.1, broad=0.6)
    for k in range(5):
        a = TAU * k / 5 + 0.6
        e = c + (u * math.cos(a) + v * math.sin(a)) * 0.0038 * s + n * 0.0062 * s
        w = n.cross(e - c).normalized() * 0.0008
        out.append(faces("stamen", [[c, e - w, e + w]], m["disc"], 80))


def bit(out, p, d, L, rad, m, r):
    d = Vector(d).normalized()
    mid = p + d * L * 0.5 + Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1))) * L * 0.08
    out.append(tube("stem", [(*(p), 1), (*mid, 0.9), (*(p + d * L), 0.75)], rad, m, fine=0))


def piece(out, what, c, n, d, s, m, r, piled=False):
    """One torn thing lying at c, its face towards n."""
    if what == "petal":
        petal(out, c - d * 0.011 * s, d, n, 0.022 * s * r.uniform(0.8, 1.15), 0.0125 * s, r.uniform(0.05, 0.45), m["red" if r.random() < 0.7 else "red2"], False, r)
    elif what == "pod":
        seed_head(out, c, n * 0.6 + d, s, m)
    elif what == "daisy":
        daisy(out, c, n, d, s, m, *((8, 1.3) if piled else ()))
    elif what == "thread":  # a sprig of chamomile's thready leaf
        side = n.cross(d)
        L = 0.022 * s
        blade_leaf(out, c - d * L / 2, d, L, 0.0011, m["thread"], 2, face=n, droop=0.1)
        for t in (0.2, 0.5):
            for q in (-1, 1):
                a = c - d * L / 2 + d * L * t
                e = a + (side * q + d * 0.8 + n * r.uniform(-0.2, 0.5)).normalized() * L * 0.42
                out.append(faces("thread", [[a - d * 0.0011, e, a + d * 0.0011]], m["thread"], 80))
    elif what == "nettle":
        L = 0.031 * s * r.uniform(0.8, 1.2)
        blade_leaf(out, c - d * L / 2, d, L, L * 0.33, m["nettle" if r.random() < 0.6 else "nettle2"], 7, face=n, droop=r.uniform(-0.15, 0.3), cup=0.28, teeth=0.32, broad=1.0)
    elif what == "oval":
        L = 0.020 * s * r.uniform(0.8, 1.2)
        blade_leaf(out, c - d * L / 2, d, L, L * 0.25, m["leaf" if r.random() < 0.6 else "leaf2"], 3, face=n, droop=r.uniform(-0.1, 0.3), broad=0.7)
    elif what == "wort":
        wort(out, c, n, d, s, m)
    elif what == "stem":
        bit(out, c - d * 0.011 * s, d, 0.022 * s, 0.0009, m["stem"], r)


# what a handful or a heap of each is made of: (piece, how many in the fist, how many in the bowl, size)
RECIPES = {
    "poppies": [("petal", 23, 62, 1.05), ("pod", 2, 2, 0.75), ("stem", 2, 2, 1.0)],
    "chamomile": [("daisy", 8, 31, 0.85), ("thread", 14, 9, 1.0), ("stem", 3, 3, 0.8)],
    "nettles": [("nettle", 20, 56, 1.0), ("stem", 4, 6, 1.0)],
    "herbs": [("wort", 8, 29, 0.85), ("oval", 24, 30, 1.0), ("stem", 4, 4, 1.0)],
}
# the shaded stuff deep in the pile, and the small torn bits that fill it up
DEEP = {
    "poppies": ((0.10, 0.006, 0.004), (0.028, 0.003, 0.003)),
    "chamomile": ((0.040, 0.050, 0.012), (0.16, 0.13, 0.035)),
    "nettles": ((0.006, 0.020, 0.005), (0.018, 0.045, 0.011)),
    "herbs": ((0.015, 0.034, 0.008), (0.045, 0.075, 0.018)),
}
SCRAPS = {"poppies": ("red", "red2", "red"), "chamomile": ("white", "white", "thread", "yellow"), "nettles": ("nettle", "nettle2"), "herbs": ("yellow", "leaf2", "yellow", "leaf")}
# how many torn bits lie in each bowl
FILL = {"poppies": 66, "chamomile": 36, "nettles": 40, "herbs": 58}


def outwards(out, centre):
    """Turn each loose face away from the middle, so its paint is baked on the side that is seen."""
    for o in out:
        if o.type != "MESH":
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        if not all(len(e.link_faces) == 2 for e in bm.edges):
            bm.normal_update()
            if sum(f.normal.dot(f.calc_center_median() - centre) * f.calc_area() for f in bm.faces) < 0:
                bmesh.ops.reverse_faces(bm, faces=bm.faces)
            bm.to_mesh(o.data)
        bm.free()


def clamp(out, f):
    for o in out:
        if o.type == "MESH":
            for v in o.data.vertices:
                v.co = f(v.co.copy())


def scrap(out, c, n, d, L, W, m, r):
    """A small torn bit: four triangles."""
    if m.name.startswith(("p_white", "p_yellow")):  # torn petals are slighter than torn leaves
        L, W = L * 0.6, W * 0.55
    s = n.cross(d)
    j = lambda: n * r.uniform(-0.18, 0.25) * L
    q = [c - d * L / 2 + j(), c - d * L * r.uniform(-0.1, 0.3) + s * W + j(), c + d * L / 2 + j(), c + d * L * r.uniform(-0.1, 0.3) - s * W * r.uniform(0.5, 1) + j()]
    out.append(faces("torn", [[q[0], q[1], c], [q[1], q[2], c], [q[2], q[3], c], [q[3], q[0], c]], m, 50))


def dark(name, a, b):
    return mottled("p_" + name, a, b, 420, 0.9)


def core(kind, m, seed):
    """The packed middle of a handful."""
    r = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in bm.verts:
        q = r.uniform(0.75, 1.2)
        v.co = (v.co.x * 0.020 * q, v.co.y * 0.020 * q, v.co.z * 0.015 * q)
    me = bpy.data.meshes.new("core")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(dark("core_" + kind, *DEEP[kind]))
    o = bpy.data.objects.new("core", me)
    sc.collection.objects.link(o)
    return o


def handful(kind, seed):
    r, m, out = random.Random(seed), kinds(), []
    todo = [(w, s) for w, n, _, s in RECIPES[kind] for _ in range(n)]
    r.shuffle(todo)
    R = Vector((0.033, 0.033, 0.025))
    out.append(core(kind, m, seed))
    for i in range(20 if kind == "poppies" else 28):
        d = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized()
        n, t = frame(r, d, 0.5)
        w = SCRAPS[kind][i % len(SCRAPS[kind])]
        scrap(out, Vector((d.x * R.x, d.y * R.y, d.z * R.z)) * r.uniform(0.55, 0.8), n, t, r.uniform(0.011, 0.019), r.uniform(0.003, 0.006), m[w], r)
    for i, (w, s) in enumerate(todo):
        # spread evenly over a squashed ball, a few inside it
        z = 1 - 2 * (i + 0.5) / len(todo)
        a = i * 2.39996
        d = Vector((math.cos(a) * math.sqrt(1 - z * z), math.sin(a) * math.sqrt(1 - z * z), z))
        q = r.uniform(0.35, 0.60) if i % 4 == 0 else r.uniform(0.68, 0.92)
        if w in ("pod", "daisy", "wort"):
            q = r.uniform(0.8, 0.95)
            d = Vector((d.x, d.y, abs(d.z) * (1 if i % 3 else -0.4))).normalized()
        c = Vector((d.x * R.x, d.y * R.y, d.z * R.z)) * q
        n, t = frame(r, d, 0.35)
        piece(out, w, c, n, t, s, m, r)

    def keep(p):
        k = math.sqrt((p.x / 0.040) ** 2 + (p.y / 0.040) ** 2 + (p.z / 0.032) ** 2)
        return p / k if k > 1 else p

    bpy.context.view_layer.update()
    clamp(out, keep)
    outwards(out, Vector((0, 0, 0)))
    return out


def mound(R, H, seed, segs, rings, m, lumps=0.16):
    """A heap with a shut underside: its top H at the middle, its edge radius R at z 0."""
    r = random.Random(seed)
    rows = [[(0, 0, H * (1 + 0.0))] * segs]
    for i in range(1, rings + 1):
        t = i / rings
        row = []
        for k in range(segs):
            a = TAU * (k + 0.5 * (i % 2)) / segs
            h = H * (1 - t * t) ** 0.85 * (1 + lumps * r.uniform(-1, 1))
            q = R * t * (r.uniform(0.90, 1.0) if i == rings else 1 + 0.04 * r.uniform(-1, 1))
            row.append((q * math.cos(a), q * math.sin(a), max(0.0, h)))
        rows.append(row)
    polys = []
    for a, b in zip(rows, rows[1:]):
        for k in range(segs):
            polys.append([a[k], b[k], b[(k + 1) % segs], a[(k + 1) % segs]])
    polys.append(rows[-1][::-1])
    o = faces("mound", polys, m, 70)
    o.data.materials.append(plain("under"))
    for f in o.data.polygons:
        if all(o.data.vertices[i].co.z < 1e-5 for i in f.vertices):
            f.material_index = 1
    return o


def over(r, i, n, R, H):
    """Spread point i of n over the heap: where it is and which way is up there."""
    t = math.sqrt((i + 0.5) / n)
    a = i * 2.39996 + r.uniform(-0.3, 0.3)
    c = Vector((R * t * math.cos(a), R * t * math.sin(a), H * (1 - t * t) ** 0.85))
    up = Vector((c.x / R**2 * 2 * H, c.y / R**2 * 2 * H, 1)).normalized()
    return c, up


def heap(kind, seed):
    r, m = random.Random(seed), kinds()
    out = [mound(0.066, 0.021, seed, 18, 4, dark("heap_" + kind, *DEEP[kind]), 0.3)]
    todo = [(w, s) for w, _, n, s in RECIPES[kind] for _ in range(n)]
    r.shuffle(todo)
    loose = []
    for i, (w, s) in enumerate(todo):
        c, up = over(r, i, len(todo), 0.062, 0.024)
        n, t = frame(r, up, 0.42)
        if w in ("daisy", "wort"):  # heads mostly look up and out
            n = (n + up + Vector((0, 0, 0.5))).normalized()
            t = n.orthogonal().normalized()
        lift = r.choice((0.001, 0.003, 0.006, 0.009, 0.012)) * (1 - 0.45 * math.hypot(c.x, c.y) / 0.062)
        if w in ("daisy", "wort"):
            lift += r.uniform(0.001, 0.006)
        piece(loose, w, c + up * lift, n, t, s, m, r, True)
    for i in range(FILL[kind]):
        c, up = over(r, i, FILL[kind], 0.064, 0.022)
        n, t = frame(r, up, 0.5)
        scrap(loose, c + up * r.uniform(0.0, 0.006), n, t, r.uniform(0.012, 0.019), r.uniform(0.004, 0.0065), m[SCRAPS[kind][i % len(SCRAPS[kind])]], r)

    def keep(p):
        q = math.hypot(p.x, p.y)
        if q > 0.0718:
            p.x, p.y = p.x * 0.0718 / q, p.y * 0.0718 / q
        p.z = min(0.045, max(0.0006, p.z))
        return p

    bpy.context.view_layer.update()
    clamp(loose, keep)
    outwards(loose, Vector((0, 0, -0.04)))
    return out + loose


def mash():
    r, m = random.Random(61), kinds()
    out = [mound(0.048, 0.010, 61, 16, 3, dark("mashdeep", (0.22,) * 3, (0.46,) * 3), 0.35)]
    loose = []
    for i in range(130):
        c, up = over(r, i, 130, 0.045, 0.0125)
        n, t = frame(r, up, 0.35)
        c += up * r.uniform(0.0, 0.0025)
        g = m[r.choice(("g1", "g1", "g2", "g3", "g4", "g4"))]
        if i % 14 == 0:
            bit(loose, c - t * 0.007, t, 0.015, 0.0012, g, r)
        else:
            scrap(loose, c, n, t, r.uniform(0.007, 0.015), r.uniform(0.003, 0.0058), g, r)

    def keep(p):
        q = math.hypot(p.x, p.y)
        if q > 0.050:
            p.x, p.y = p.x * 0.050 / q, p.y * 0.050 / q
        p.z = min(0.017, max(0.0005, p.z))
        return p

    bpy.context.view_layer.update()
    clamp(loose, keep)
    outwards(loose, Vector((0, 0, -0.04)))
    return out + loose


def powder():
    R, n, rings = 0.048, 24, 8
    r = random.Random(71)

    def h(q, a):
        t = q / R
        p = Vector((q * math.cos(a), q * math.sin(a), 0))
        base = 0.0108 * max(0.0, 1 - t**2.2) ** 0.75
        dent = 0.0062 * math.exp(-(((p.x - 0.006) ** 2 + (p.y + 0.004) ** 2) / 0.012**2))
        furrow = 0.0016 * math.exp(-(((q - 0.026) / 0.0035) ** 2)) * max(0, math.cos((a - 2.2) / 2)) ** 0.5
        lump = 0.0022 * noise.noise(p * 140 + Vector((3, 1, 7))) * (1 - t**3)
        return max(0.0, base - dent - furrow + lump)

    rows = [[(0, 0, h(0, 0))] * n]
    for i in range(1, rings + 1):
        t = i / rings
        row = []
        for k in range(n):
            a = TAU * (k + 0.5 * (i % 2)) / n
            q = R * t * (1 if i == rings else 1 + 0.03 * r.uniform(-1, 1))
            row.append((q * math.cos(a), q * math.sin(a), h(q, a) if i < rings else 0.0))
        rows.append(row)
    polys = []
    for a, b in zip(rows, rows[1:]):
        for k in range(n):
            polys.append([a[k], b[k], b[(k + 1) % n], a[(k + 1) % n]])
    polys.append(rows[-1][::-1])
    return [faces("powder", polys, plain("solid"), 75)]


# name: (how it is built, its paint if painted here, whether it stands on something, how far its shade reaches)
MODELS = {
    "mortar": (mortar, paint_mortar, True, 0.09),
    "pestle": (pestle, paint_pestle, False, 0.04),
    "pan": (pan, paint_pan, True, 0.08),
    **{f"handful_{k}": ((lambda k=k, i=i: handful(k, 11 + i)), None, False, 0.025) for i, k in enumerate(RECIPES)},
    **{f"heap_{k}": ((lambda k=k, i=i: heap(k, 25 + i)), None, True, 0.022) for i, k in enumerate(RECIPES)},
    "mash": (mash, None, True, 0.014),
    "powder": (powder, paint_powder, True, 0.015),
}


def into(o, im):
    for s in o.material_slots:
        s.material.use_nodes = True
        t = s.material.node_tree.nodes
        k = t.get("bake") or t.new("ShaderNodeTexImage")
        k.name, k.image = "bake", im
        for q in t:
            q.select = False
        k.select, t.active = True, k


def build(name):
    """One model, unwrapped, baked, painted: the object and its square."""
    make, paint, ground, reach = MODELS[name]
    obs = make()
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.convert(target="MESH")
    if len(obs) > 1:
        bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = name
    if name not in ("mortar", "pestle", "pan"):
        for l in list(o.data.uv_layers):
            o.data.uv_layers.remove(l)
        o.data.uv_layers.new(name="paint")
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        under = {i for i, s in enumerate(o.material_slots) if s.material.name == "under"}
        bpy.ops.object.mode_set(mode="OBJECT")
        for f in o.data.polygons:
            f.select = f.material_index not in under
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
        bpy.ops.object.mode_set(mode="OBJECT")
        if under:
            l = o.data.uv_layers["paint"].data
            for f in o.data.polygons:
                for li in f.loop_indices:
                    if f.material_index in under:
                        co = o.data.vertices[o.data.loops[li].vertex_index].co
                        l[li].uv = (0.022 + co.x * 0.3, 0.022 + co.y * 0.3)
                    else:
                        l[li].uv = (0.05 + l[li].uv[0] * 0.95, 0.05 + l[li].uv[1] * 0.95)
            u = o.data.materials[next(iter(under))]
            u.use_nodes = True
            u.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.05, 0.03, 1)
    o.data.uv_layers.active = o.data.uv_layers["paint"]
    if ground:
        for v in o.data.vertices:
            v.co.z = max(v.co.z, 0.0)
            q, far = math.hypot(v.co.x, v.co.y), {"mash": 0.050, "powder": 0.048}.get(name, 0.072 if name.startswith("heap") else 9)
            if q > far:
                v.co.x, v.co.y = v.co.x * far / q, v.co.y * far / q
    floor = None
    if ground:
        bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, -0.0003))
        floor = bpy.context.view_layer.objects.active
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        floor.select_set(False)
    sc.world.light_settings.distance = reach

    def bake(kind, samples):
        im = bpy.data.images.new(f"{name}_{kind}", SIZE, SIZE, float_buffer=True, alpha=True)
        im.colorspace_settings.name = "Non-Color"
        into(o, im)
        sc.cycles.samples = samples
        bpy.ops.object.bake(type=kind, pass_filter={"COLOR"} if kind == "DIFFUSE" else set(), margin=6, use_clear=True)
        return np.array(im.pixels[:], np.float32).reshape(SIZE, SIZE, 4)[::-1, :, :3].copy()

    ao = bake("AO", 96)[:, :, 0]
    if paint:
        keep = [s.material for s in o.material_slots]
        m = bpy.data.materials.new("where")
        m.use_nodes = True
        t = m.node_tree
        g, e = t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeEmission")
        t.links.new(g.outputs["Position"], e.inputs["Color"])
        t.links.new(e.outputs[0], t.nodes["Material Output"].inputs["Surface"])
        for s in o.material_slots:
            s.material = m
        pos = bake("EMIT", 1).reshape(-1, 3).astype(np.float64)
        a = np.concatenate([paint(pos[i : i + 65536]) for i in range(0, len(pos), 65536)]).reshape(SIZE, SIZE, 3)
    else:
        a = bake("DIFFUSE", 4)
        a = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.maximum(a, 1e-6) ** (1 / 2.4) - 0.055)
    # soft baked shade, gentler where the thing is seen into
    deep = dict(mortar=0.45, pan=0.5, pestle=0.35, powder=0.3, mash=0.4).get(name, 0.55)
    if name.startswith("heap"):
        deep = 0.68
    a = a * ((1 - deep) + deep * np.clip(ao, 0, 1) ** 0.8)[:, :, None]
    if name in ("mash", "powder"):  # the game tints these: pure light grey
        g = a.mean(axis=2)
        if name == "mash":
            g = np.clip(g * 1.04 + 0.03, 0, 0.96)
        a = np.repeat(g[:, :, None], 3, 2)
    if floor:
        bpy.data.objects.remove(floor)
    return o, a.clip(0, 1)


def export(o, n):
    x, y = n % ACROSS, n // ACROSS
    for q in o.data.uv_layers["paint"].data:
        q.uv = ((min(max(q.uv[0], 0), 1) + x) / ACROSS, (min(max(q.uv[1], 0), 1) + ACROSS - 1 - y) / ACROSS)
    for l in list(o.data.color_attributes):
        o.data.color_attributes.remove(l)
    o.data.materials.clear()
    o.data.materials.append(plain("thing"))
    o.data.calc_loop_triangles()
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(OUT / f"{o.name}.glb"), export_format="GLB", use_selection=True, export_image_format="NONE", export_tangents=False, export_yup=True, export_apply=True)
    co = np.array([v.co for v in o.data.vertices])
    lo, hi = co.min(0), co.max(0)
    rad = np.hypot(co[:, 0], co[:, 1]).max()
    print("MODEL", o.name, "tris", len(o.data.loop_triangles), "x", lo[0].round(4), hi[0].round(4), "up", lo[2].round(4), hi[2].round(4), "radius", rad.round(4), flush=True)


def main():
    global sc
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = th.sc = bpy.context.scene
    sc.render.engine, sc.cycles.device = "CYCLES", "CPU"
    sc.world = bpy.data.worlds.new("w")
    OUT.mkdir(exist_ok=True)
    sheet = np.zeros((SIZE * ACROSS, SIZE * ACROSS, 3), np.float32)
    old = OUT / "brew_albedo.jpg"
    want = [a for a in sys.argv[1:] if a in MODELS]  # names: only those are remade, the other squares are kept
    if want and old.exists():
        sheet = np.array(Image.open(old).convert("RGB"), np.float32) / 255
    for n, name in enumerate(MODELS):
        if want and name not in want:
            continue
        for q in list(bpy.data.objects):
            bpy.data.objects.remove(q)
        o, a = build(name)
        x, y = n % ACROSS, n // ACROSS
        sheet[y * SIZE : (y + 1) * SIZE, x * SIZE : (x + 1) * SIZE] = a
        export(o, n)
    Image.fromarray((sheet.clip(0, 1) * 255 + 0.5).astype(np.uint8)).save(old, quality=93)


if __name__ == "__main__":
    main()
