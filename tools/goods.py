"""Barrels, market goods and the things that stand about the town.

    python3 /home/claude/work/hh/bl.py - tools/goods.py [kit ...]

Built with timber.py's builder (glTF axes, +Y up, front +Z, metres). The kits keep the names, origins and
footprints they had in props.py.
"""

import math
import random
import sys

import bpy

sys.path.insert(0, "tools")
import timber  # noqa: E402
from timber import Builder, V, build_kit  # noqa: E402,F401

import bits  # noqa: E402
from bits import TAU, Round, bar, cask, quad, sack  # noqa: E402

_tiles = dict(timber.TILE)
import tavern  # noqa: E402

timber.TILE.update(_tiles)
from mathutils import Matrix, Vector, noise  # noqa: E402
from tavern import blob, facing, lathe, tube, uv_in, FOOD  # noqa: E402,F401


def R(*key):
    return random.Random(":".join(map(str, key)))


# ------------------------------------------------------------------ barrels


def barrel(b):
    if b.lod < 2:
        cask(b, (0, 0, 0), 0.33, 0.9, tone=0.34)
    else:
        cask(b, (0, 0, 0), 0.33, 0.9, tone=0.34)
    b.col_box(-0.31, 0.31, 0, 0.9, -0.31, 0.31)


def barrels(b):
    cask(b, (-0.36, 0, -0.2), 0.325, 0.9, tone=0.36)
    cask(b, (0.32, 0, -0.3), 0.3, 0.828, tone=0.42, hoops=4)
    # one on its side on two runners, wedged
    yaw, r, h = 1.25, 0.318, 0.88
    axis = V((math.sin(yaw), 0, math.cos(yaw)))
    side = V((math.cos(yaw), 0, -math.sin(yaw)))
    mid = V((0.05, 0.338, 0.42))
    cask(b, mid - axis * h / 2, r, h, axis=axis, tone=0.3, ends=(True, True), stain=False)
    if b.lod == 0:
        for s in (-1, 1):
            c = V((mid.x, 0.022, mid.z)) + axis * s * 0.25
            bar(b, c - side * 0.34, c + side * 0.34, 0.085, 0.05, "beam", 0.012, segs=2, adze=0.004, tone=0.32)
            for t in (-1, 1):  # wedges under the belly
                p = c + side * t * 0.17 + V((0, 0.022, 0))
                e, o = side * t, axis * 0.036
                tri = [p - e * 0.055, p + e * 0.07, p + e * 0.045 + V((0, 0.07, 0))]
                for d, way in ((o, axis), (-o, -axis)):
                    facing(b, [q + d for q in tri], "plank", way, tone=0.45)
                for i in range(3):
                    q0, q1 = tri[i], tri[(i + 1) % 3]
                    m = (q0 + q1) / 2 - (tri[0] + tri[1] + tri[2]) / 3
                    facing(b, [q0 - o, q1 - o, q1 + o, q0 + o], "plank", m, tone=0.3)
    b.col_box(-0.67, 0.63, 0, 0.9, -0.58, 0.08)
    with b.at(0.05, 0, 0.42, math.degrees(-0.32)):
        b.col_box(-0.45, 0.45, 0, 0.66, -0.33, 0.33)


# ------------------------------------------------------------------ surfaces


def square(col, row, x0, y0, x1, y1):
    """Part of a square of the painted sheet; x and y run right and up inside it."""
    u, v = col / 4, 1 - (row + 1) / 4
    return u + x0 / 4, v + y0 / 4, u + x1 / 4, v + y1 / 4


MADDER = square(3, 1, 0.075, 0.08, 0.17, 0.92)  # plain ground of the painted signs: the old dyes
WOAD = square(2, 1, 0.075, 0.08, 0.17, 0.92)
WELD = square(0, 1, 0.075, 0.08, 0.17, 0.92)
WATER = square(0, 0, 0.14, 0.60, 0.19, 0.66)


def in_rect(rect, u, v):
    return rect[0] + (rect[2] - rect[0]) * u, rect[1] + (rect[3] - rect[1]) * v


def skin(b, rings, mat, out, tone=0.5, grime=1.0, closed=True, uv=None, smooth=True, moss=0.0, sharp=()):
    """A smooth skin through rows of points. out(i, k, p) points the way it is seen from; grime and tone may be
    functions of (i, k); uv(i, k) gives a point's place on the sheet (k runs one past the end when closed)."""
    ni, nk = len(rings), len(rings[0])
    tile = timber.TILE.get(mat, 1.0)
    off = b.off()
    if uv is None:
        girth = [0.0]
        big = max(rings, key=lambda r: sum((r[k] - r[k - 1]).length for k in range(nk)))
        for k in range(nk):
            girth.append(girth[-1] + (big[(k + 1) % nk] - big[k]).length)
        down = [0.0]
        for i in range(1, ni):
            down.append(down[-1] + max((rings[i][k] - rings[i - 1][k]).length for k in range(nk)))

        def uv(i, k):
            return girth[k] / tile + off[0], down[i] / tile + off[1]

    # which way round the grid is turned is settled once, by all the points together, so that folds stay as modelled
    raw, say = [], 0.0
    for i in range(ni):
        row = []
        for k in range(nk):
            a = rings[i][(k + 1) % nk] if closed or k < nk - 1 else rings[i][k]
            c = rings[i][(k - 1) % nk] if closed or k > 0 else rings[i][k]
            d = rings[min(i + 1, ni - 1)][k] - rings[max(i - 1, 0)][k]
            n = (a - c).cross(d)
            want = V(out(i, k, rings[i][k]))
            if n.length > 1e-9:
                n.normalize()
                say += n.dot(want.normalized())
            row.append((n, want))
        raw.append(row)
    sign = 1.0 if say >= 0 else -1.0
    nrm = [[n * sign if n.length > 0.5 else want.normalized() for n, want in row] for row in raw]
    value = lambda f, i, k: f(i, k) if callable(f) else f
    for i in range(ni - 1):
        for k in range(nk if closed else nk - 1):
            j = (k + 1) % nk
            idx = [(i, k, k), (i, j, k + 1), (i + 1, j, k + 1), (i + 1, k, k)]
            pts, ns, uvs, gr, tn = [], [], [], [], []
            for a, c, cu in idx:
                p = rings[a][c]
                if any((p - q).length < 1e-6 for q in pts):
                    continue
                pts.append(p)
                ns.append(nrm[a][c])
                uvs.append(uv(a, cu))
                gr.append(value(grime, a, c))
                tn.append(value(tone, a, c))
            if len(pts) < 3:
                continue
            if sign < 0:
                pts, ns, uvs, gr, tn = pts[::-1], ns[::-1], uvs[::-1], gr[::-1], tn[::-1]
            b.face(pts, mat, uv=uvs, normals=ns if smooth else None, tone=tn, grime=gr, moss=moss)


class Tilt:
    """A turned and tipped frame: with Tilt(b, (x, y, z), yaw, roll, pitch): ... (radians)."""

    def __init__(self, b, at, yaw=0.0, roll=0.0, pitch=0.0):
        self.b = b
        self.m = Matrix.Translation(at) @ Matrix.Rotation(yaw, 4, "Y") @ Matrix.Rotation(pitch, 4, "X") @ Matrix.Rotation(roll, 4, "Z")

    def __enter__(self):
        self.old = self.b.m
        self.b.m = self.old @ self.m

    def __exit__(self, *a):
        self.b.m = self.old


def loop(centre, r, n, e1=(1, 0, 0), e2=(0, 0, 1), phase=0.0):
    c, e1, e2 = V(centre), V(e1), V(e2)
    return [c + (e1 * math.cos(phase + TAU * k / n) + e2 * math.sin(phase + TAU * k / n)) * r for k in range(n)]


# ------------------------------------------------------------------ goods


def apple(b, x, y, z, r=0.039, tone=None):
    rnd = b.rng
    tone = rnd.uniform(0.35, 0.75) if tone is None else tone
    with Tilt(b, (x, y + r * 0.85, z), rnd.uniform(0, TAU), rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6)):
        # deep at the stalk, a small pucker at the eye
        prof = [(0.0, -0.74), (0.72, -0.78), (1.0, 0.0), (0.68, 0.82), (0.0, 0.62)]
        n = 8 if b.lod == 0 else 6
        rings = [loop((0, h * r * 0.95, 0), max(q, 0.001) * r, n) for q, h in prof]
        patch = FOOD["apple"]
        skin(b, rings, "food", lambda i, k, p: p if 0 < i < len(prof) - 1 else (0, -1 if i == 0 else 1, 0), tone=tone,
             grime=lambda i, k: (0.6, 0.9, 1, 0.9, 0.45)[i],
             uv=lambda i, k: uv_in(patch, [(k / n, i / (len(prof) - 1))])[0])
        tube(b, [(0, r * 0.6, 0), (r * 0.08, r * 0.92, 0), (r * 0.22, r * 1.2, 0)], [0.0022, 0.002, 0.0028], 3, "beam", tone=0.3)


def egg(b, x, y, z, yaw, pitch):
    with Tilt(b, (x, y, z), yaw, 0.0, pitch):
        prof = [(0.0, -1.0), (0.7, -0.72), (1.0, -0.08), (0.83, 0.55), (0.45, 0.89), (0.0, 1.0)]
        rings = [[V((h * 0.031, math.sin(TAU * k / 8) * max(q, 0.002) * 0.023, math.cos(TAU * k / 8) * max(q, 0.002) * 0.023))
                  for k in range(8)] for q, h in prof]
        skin(b, rings, "food", lambda i, k, p: p, tone=b.tone(0.1, 0.55), uv=lambda i, k: uv_in(FOOD["egg"], [(k / 8, i / 5)])[0])


def wicker(b, rbot, rtop, height, sides=16, rows=None, squash=1.0, fill=None, handles=False, tone=0.38):
    """A round basket woven of withies over stakes, with a twisted rim; stands at the origin."""
    rows = rows or max(4, round(height / 0.038))
    rh = (height - 0.016) / rows
    base = lambda y: rbot + (rtop - rbot) * math.sin(min(y / height, 1) * math.pi / 2) ** 0.9

    def ring(y, r_of):
        return [V((math.cos(TAU * k / sides) * r_of(k), y, math.sin(TAU * k / sides) * r_of(k) * squash)) for k in range(sides)]

    if b.lod:
        n = 12 if b.lod == 1 else 8
        rings = [loop((0, y, 0), base(y), n) for y in (0, height * 0.5, height)]
        skin(b, rings, "straw", lambda i, k, p: (p.x, 0, p.z), tone=tone, grime=0.85)
        quad(b, loop((0, height - 0.03, 0), rtop - 0.01, n), "straw", tone=tone, grime=0.55, want=(0, 1, 0))
        return
    for j in range(rows):
        y0 = 0.006 + j * rh
        # over one stake, under the next; the row above the other way round
        wave = lambda k, j=j: 0.0062 if (k + j) % 2 else -0.0016
        rings = [ring(y0 + rh * f, lambda k, f=f, d=d: base(y0 + rh * f) + wave(k) + d) for f, d in ((0.0, -0.0042), (0.5, 0.0022), (1.0, -0.0042))]
        tn = tone + b.rng.uniform(-0.14, 0.16)
        skin(b, rings, "straw", lambda i, k, p: (p.x, 0, p.z), tone=tn,
             grime=lambda i, k, j=j: (0.34, 1.0, 0.34)[i] * (1.0 if wave(k) > 0 else 0.7))
    # the foot ring, the inside and the floor of it
    skin(b, [ring(0.0, lambda k: rbot - 0.004), ring(0.007, lambda k: rbot + 0.002)], "straw", lambda i, k, p: (p.x, 0, p.z), tone=tone - 0.1, grime=0.5)
    inner = [ring(y, lambda k, y=y: base(y) - 0.012) for y in (0.02, height * 0.55, height)]
    skin(b, inner, "straw", lambda i, k, p: (-p.x, 0, -p.z), tone=tone + 0.05, grime=lambda i, k: (0.3, 0.55, 0.8)[i])
    quad(b, loop((0, 0.022, 0), rbot - 0.008, 12), "straw", tone=tone, grime=0.35, want=(0, 1, 0))
    mid = base(height) - 0.005
    for strand in (0, 1):
        n = sides
        pts = []
        for i in range(n + 1):
            a = TAU * i / n
            q = math.pi * i * 0.5 + strand * math.pi + 0.35
            rr = mid + math.cos(q) * 0.0085
            pts.append((math.cos(a) * rr, height + 0.003 + math.sin(q) * 0.0085, math.sin(a) * rr * squash))
        tube(b, pts, 0.0105, 4, "straw", tone=tone + 0.1 - strand * 0.08, caps=(False, False))
    if handles:
        for s in (-1, 1):
            tube(b, [(s * (mid - 0.004), height - 0.005, -0.065), (s * (mid + 0.03), height + 0.04, -0.038), (s * (mid + 0.038), height + 0.052, 0),
                     (s * (mid + 0.03), height + 0.04, 0.038), (s * (mid - 0.004), height - 0.005, 0.065)], 0.009, 7, "straw", tone=tone, caps=(False, False))
    if fill == "apples":
        heap_of_apples(b, height - 0.045, rtop - 0.03)


def heap_of_apples(b, y, radius, r=0.04, crown=0.055):
    """Apples filling a round mouth of the given radius, their middles about y, heaped towards the middle."""
    ring = [(0.0, 0.0, crown)]
    q = radius - r * 0.6
    n = int(TAU * q / (r * 1.95))
    ring += [(math.cos(TAU * i / n) * q, math.sin(TAU * i / n) * q, 0.0) for i in range(n)]
    for step, up in ((1.75, 0.65),):
        q2 = q - r * step
        if q2 > r * 0.7:
            n = int(TAU * q2 / (r * 1.9))
            ring += [(math.cos(TAU * i / n + step) * q2, math.sin(TAU * i / n + step) * q2, crown * up) for i in range(n)]
    # the ones underneath, seen only between the others
    blob(b, (0, y - r * 1.3, 0), radius - 0.012, r * 1.5, radius - 0.012, "food", 12, 6, 0.12, tone=0.2, grime=0.6, patch="apple", freq=30)
    for x, z, up in ring:
        apple(b, x + b.rng.uniform(-0.006, 0.006), y + up - r + b.rng.uniform(-0.006, 0.008), z + b.rng.uniform(-0.006, 0.006), r * b.rng.uniform(0.9, 1.08))


def crate(b, w, h, d, tone=None, lid="on", key=0):
    """A slatted crate with corner battens and nail heads; stands at the origin."""
    rnd = R("crate", key, w)
    tone = rnd.uniform(0.35, 0.65) if tone is None else tone
    if b.lod:
        bar(b, (-w / 2, h / 2, 0), (w / 2, h / 2, 0), d, h, "plank", 0.0, tone=tone)
        return
    t = 0.017
    rows = 3 if h > 0.35 else 2
    bh = (h - 0.004) / rows
    for side in range(4):
        length, depth = (w, d) if side % 2 == 0 else (d, w)
        with b.at(0, 0, 0, side * 90):
            for j in range(rows):
                gap = rnd.uniform(0.008, 0.022)
                y = bh * (j + 0.5) + rnd.uniform(-0.003, 0.003)
                tilt = rnd.uniform(-0.004, 0.004)
                bar(b, (-length / 2 + 0.004 + t * (side % 2), y - tilt, depth / 2 - t / 2), (length / 2 - 0.004 - t * (side % 2), y + tilt, depth / 2 - t / 2),
                    t, bh - gap, "plank", 0.0035, up=(0, 1, 0), segs=2, adze=0.0016, tone=tone + rnd.uniform(-0.22, 0.22))
                for s in (-1, 1):
                    q = V((s * (length / 2 - 0.028), y + rnd.uniform(-0.012, 0.012), depth / 2 + 0.0005))
                    head = loop(q, 0.0055, 6, (1, 0, 0), (0, 1, 0))
                    for k in range(6):
                        quad(b, [head[k], head[(k + 1) % 6], q + V((0, 0, 0.003))], "iron", tone=0.45, want=(0, 0, 1))
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (w / 2 - t - 0.019), sz * (d / 2 - t - 0.019)
            bar(b, (x, 0, z), (x, h + rnd.uniform(0.0, 0.012), z), 0.036, 0.036, "beam", 0.006, up=(0, 0, 1), tone=tone - 0.08)
    # the floor inside, seen through the gaps
    quad(b, [(-w / 2 + t, 0.03, -d / 2 + t), (w / 2 - t, 0.03, -d / 2 + t), (w / 2 - t, 0.03, d / 2 - t), (-w / 2 + t, 0.03, d / 2 - t)],
         "plank", tone=tone - 0.2, grime=0.3, want=(0, 1, 0))
    if lid:
        n = 3
        bw = (d - 0.02) / n
        for i in range(n):
            z = -d / 2 + 0.01 + bw * (i + 0.5)
            off = rnd.uniform(-0.008, 0.008)
            y = h + 0.008
            if lid == "open" and i == 2:
                continue
            bar(b, (-w / 2 + 0.008 + off, y, z), (w / 2 - 0.008 + off, y + rnd.uniform(-0.003, 0.003), z), bw - rnd.uniform(0.006, 0.016), 0.016,
                "plank", 0.004, segs=3, adze=0.0018, tone=tone + rnd.uniform(-0.15, 0.25))


# ------------------------------------------------------------------ baskets, sacks, crates


def basket(b):
    wicker(b, 0.185, 0.27, 0.25, fill="apples" if b.lod == 0 else None, handles=True)
    if b.lod == 0:
        apple(b, 0.33, 0.0, 0.1)
        apple(b, -0.27, 0.0, 0.2)
        apple(b, -0.33, 0.0, 0.11, 0.034)
    elif b.lod == 1:
        blob(b, (0, 0.23, 0), 0.21, 0.07, 0.21, "food", 8, 4, 0.1, patch="apple")


def crate_kit(b):
    crate(b, 0.62, 0.46, 0.48, key="one")
    b.col_box(-0.31, 0.31, 0, 0.46, -0.24, 0.24)


def crates(b):
    with b.at(-0.36, 0, 0, math.degrees(0.05)):
        crate(b, 0.66, 0.5, 0.52, key="a")
    with b.at(0.35, 0, 0.03, math.degrees(-0.12)):
        crate(b, 0.6, 0.44, 0.5, key="b")
    with b.at(-0.3, 0.515, -0.02, math.degrees(0.28)):
        crate(b, 0.52, 0.4, 0.44, key="c", lid="open")
        if b.lod == 0:
            for i in range(7):
                a = i * 2.4
                apple(b, math.cos(a) * 0.035 * i ** 0.6 * 1.6, 0.3, math.sin(a) * 0.03 * i ** 0.6 * 1.6 - 0.02)
    # a sack lying on the lower one
    sack(b, (0.32, 0.455, 0.02), 0.17, 0.46, turn=-math.pi / 2 + 0.1, key="oncrate", lying=True)
    b.col_box(-0.67, 0.67, 0, 0.5, -0.275, 0.275)
    with b.at(-0.3, 0, 0, math.degrees(0.28)):
        b.col_box(-0.275, 0.275, 0.5, 0.92, -0.24, 0.24)


def sacks(b):
    for x, z, s, yaw, key in ((-0.3, -0.12, 1.0, 0.4, "a"), (0.22, -0.2, 0.92, 1.9, "b"), (-0.02, 0.22, 0.84, 3.3, "c")):
        sack(b, (x, 0, z), 0.245 * s, 0.66 * s, turn=yaw, key=key)
    sack(b, (0.42, 0, 0.19), 0.19, 0.55, turn=-2.07, key="d", lying=True)
    b.col_box(-0.52, 0.52, 0, 0.6, -0.35, 0.35)


def bucket(b):
    """A stave built bucket with two long ears, iron bands and a bail, nearly full."""
    n = 22 if b.lod == 0 else 10
    rad = lambda y: 0.135 + 0.04 * y / 0.32
    ear = {0: 1.0, n // 2: 1.0}
    off = b.off()
    for k in range(n):
        a0, a1 = TAU * k / n, TAU * (k + 1) / n
        top = 0.385 if k in ear else 0.32 + b.rng.uniform(-0.004, 0.004)
        tn = b.tone(0.16, 0.42)
        u0 = b.rng.randrange(9) / 9 + 0.012
        P = lambda a, y, d=0.0: V((math.cos(a) * (rad(y) + d), y, math.sin(a) * (rad(y) + d)))
        out = lambda a: V((math.cos(a), 0, math.sin(a)))
        gap = 0.012
        for (p, dp, gp), (q, dq, gq) in (((a0, -0.004, 0.4), (a0 + gap, 0, 1)), ((a0 + gap, 0, 1), (a1 - gap, 0, 1)), ((a1 - gap, 0, 1), (a1, -0.004, 0.4))):
            u = lambda a: u0 + (a - a0) / (a1 - a0) * 0.022
            quad(b, [P(p, 0.0, dp), P(q, 0.0, dq), P(q, top, dq), P(p, top, dp)], "boards", [out(p), out(q), out(q), out(p)],
                 uv=[(u(p), 0), (u(q), 0), (u(q), top / 2), (u(p), top / 2)], tone=tn, grime=[gp, gq, gq, gp])
        if b.lod:
            continue
        ri = lambda y: rad(y) - 0.02
        Q = lambda a, y: V((math.cos(a) * ri(y), y, math.sin(a) * ri(y)))
        quad(b, [Q(a0, 0.24), Q(a1, 0.24), Q(a1, top), Q(a0, top)], "boards", [-out(a0), -out(a1), -out(a1), -out(a0)], tone=tn - 0.05,
             grime=[0.45, 0.45, 0.85, 0.85])
        quad(b, [P(a0, top), P(a1, top), Q(a1, top), Q(a0, top)], "plank", tone=tn + 0.15, want=(0, 1, 0))
        if k in ear:  # the sides of the ear, and the peg hole in it
            for a, way in ((a0, -1), (a1, 1)):
                quad(b, [P(a, 0.32), P(a, top), Q(a, top), Q(a, 0.32)], "plank", tone=tn, grime=0.8,
                     want=V((-math.sin(a), 0, math.cos(a))) * way)
            am = (a0 + a1) / 2
            hole = loop(P(am, 0.355, 0.0015), 0.011, 8, (-math.sin(am), 0, math.cos(am)), (0, 1, 0))
            quad(b, hole, "iron", tone=0.15, grime=0.3, want=out(am))
    if b.lod:
        quad(b, loop((0, 0.29, 0), 0.165, n), "painted", uv=[in_rect(WATER, 0.5 + math.cos(TAU * k / n) / 2, 0.5 + math.sin(TAU * k / n) / 2) for k in range(n)],
             tone=0.4, want=(0, 1, 0))
        return
    quad(b, loop((0, 0.262, 0), rad(0.26) - 0.018, n), "painted", uv=[in_rect(WATER, 0.5 + math.cos(TAU * k / n) / 2, 0.5 + math.sin(TAU * k / n) / 2)
         for k in range(n)], tone=0.35, grime=0.8, want=(0, 1, 0))
    for y in (0.055, 0.245):
        rings = [loop((0, yy, 0), rad(yy) + d, n) for yy, d in ((y - 0.018, -0.001), (y - 0.018, 0.0042), (y + 0.018, 0.0042), (y + 0.018, -0.001))]
        for (r0, r1), way in zip(zip(rings, rings[1:]), (-1, 0, 1)):
            for k in range(n):
                j = (k + 1) % n
                nn = [V((p.x, 0, p.z)).normalized() for p in (r0[k], r0[j], r1[j], r1[k])] if way == 0 else [V((0, way, 0))] * 4
                quad(b, [r0[k], r0[j], r1[j], r1[k]], "iron", nn, tone=0.42)
    reach = rad(0.355) + 0.004
    bail = [(math.cos(math.pi * i / 14) * reach, 0.355 + math.sin(math.pi * i / 14) * 0.035, math.sin(math.pi * i / 14) * 0.145) for i in range(15)]
    tube(b, bail, 0.0065, 7, "iron", tone=0.4)
    for s in (-1, 1):
        tube(b, [(s * (reach - 0.03), 0.355, 0), (s * (reach + 0.012), 0.355, 0)], 0.009, 8, "plank", tone=0.3)


# ------------------------------------------------------------------ market stalls


def drape(b, grid, look, thick=0.008, ao=1.0):
    """Cloth through grid[i][j], seen from both sides and from its edges. look(i, j) -> (material, rect or None, tone)."""
    ni, nj = len(grid), len(grid[0])
    nrm = [[(grid[min(i + 1, ni - 1)][j] - grid[max(i - 1, 0)][j]).cross(grid[i][min(j + 1, nj - 1)] - grid[i][max(j - 1, 0)]).normalized()
            for j in range(nj)] for i in range(ni)]
    us, vs = [0.0], [0.0]
    for i in range(1, ni):
        us.append(us[-1] + (grid[i][0] - grid[i - 1][0]).length)
    for j in range(1, nj):
        vs.append(vs[-1] + (grid[0][j] - grid[0][j - 1]).length)
    off = b.off()

    def uv(i, j, m, r, ci, cj):
        if r:
            return in_rect(r, 0.05 + (i - ci) * 0.9, 0.05 + (j - cj) * 0.9)
        t = timber.TILE.get(m, 1.0)
        return us[i] / t + off[0], vs[j] / t + off[1]

    grime = ao if callable(ao) else (lambda i, j: ao)
    for i in range(ni - 1):
        for j in range(nj - 1):
            m, r, tn = look(i, j)
            idx = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            for sign in (1, -1):
                # both sides cut along the same diagonal, or a twisted patch pokes through itself
                for tri in ((idx[0], idx[1], idx[2]), (idx[0], idx[2], idx[3])):
                    quad(b, [grid[a][c] + nrm[a][c] * sign * thick / 2 for a, c in tri], m, [nrm[a][c] * sign for a, c in tri],
                         uv=[uv(a, c, m, r, i, j) for a, c in tri], tone=tn, grime=[grime(a, c) for a, c in tri])
    edge = [(i, 0) for i in range(ni)] + [(ni - 1, j) for j in range(1, nj)] + \
           [(i, nj - 1) for i in range(ni - 2, -1, -1)] + [(0, j) for j in range(nj - 2, 0, -1)]
    mid = grid[ni // 2][nj // 2]
    for (a, c), (d, e) in zip(edge, edge[1:] + edge[:1]):
        m, r, tn = look(min(a, d, ni - 2), min(c, e, nj - 2))
        p, q = grid[a][c], grid[d][e]
        h0, h1 = nrm[a][c] * thick / 2, nrm[d][e] * thick / 2
        quad(b, [p - h0, q - h1, q + h1, p + h0], m, uv=[uv(a, c, m, r, a, c), uv(d, e, m, r, a, c), uv(d, e, m, r, a, c), uv(a, c, m, r, a, c)],
             tone=tn, grime=0.7, want=(p + q) / 2 - mid)


def pole(b, points, r, sides=10, tone=None, mat="beam", caps=(True, True)):
    """A peeled, slightly knotted pole."""
    pts = [V(p) for p in points]
    fine = []
    for p, q in zip(pts, pts[1:]):
        n = max(1, int((q - p).length / 0.45)) if b.lod == 0 else 1
        fine += [p.lerp(q, i / n) for i in range(n)]
    fine.append(pts[-1])
    radii = [r * (1 + (b.rng.uniform(-0.12, 0.14) if b.lod == 0 else 0)) for _ in fine]
    for i in range(1, len(fine) - 1):
        fine[i] += V((b.rng.uniform(-0.006, 0.006), b.rng.uniform(-0.006, 0.006), b.rng.uniform(-0.006, 0.006))) * (b.lod == 0)
    tube(b, fine, radii, sides, mat, tone=tone, caps=caps)


def lashing(b, c, axis, r, turns=4, tone=0.25):
    """Cord wound round a pole."""
    c, axis = V(c), V(axis).normalized()
    e1 = axis.orthogonal().normalized()
    e2 = axis.cross(e1)
    n = turns * 8
    pts = [c + axis * ((i / n - 0.5) * turns * 0.011) + (e1 * math.cos(TAU * i / 8) + e2 * math.sin(TAU * i / 8)) * r for i in range(n + 1)]
    tube(b, pts, 0.0058, 4, "straw", tone=tone, caps=(True, True))


def roll(b, x, y, z, yaw, rect, mat, tone, length=0.5, r=0.072, flap=0.14, seed=0):
    """A soft roll of cloth lying on y: its ends show the winding, a loose end lies out towards +z."""
    rnd = R("roll", seed, x, z)
    n, m = 18 if b.lod == 0 else 10, 4 if b.lod == 0 else 2
    ph = rnd.uniform(0, 6)

    def radius(a, f):
        k = 1 + noise.noise(V((f * 5 + ph, math.cos(a) * 1.7, math.sin(a) * 1.7))) * 0.14
        return r * k * (1 - 0.06 * (abs(f - 0.5) * 2) ** 6)

    def at(a, f, q=1.0):
        rr = radius(a, f) * q
        # flattened where it rests
        return V(((f - 0.5) * length, max(math.sin(a) * rr, -r * 0.72) * 0.92 + r * 0.665, math.cos(a) * rr * 1.04))

    def look_uv(u, v):
        if rect:
            return in_rect(rect, 0.04 + 0.92 * (v % 1.0001), 0.04 + 0.92 * u)
        t = timber.TILE.get(mat, 1.0)
        return u * length / t, v * TAU * r / t

    with Tilt(b, (x, y, z), yaw):
        rings = [[at(TAU * k / n, i / m) for k in range(n)] for i in range(m + 1)]
        skin(b, rings, mat, lambda i, k, p: (0, p.y - r * 0.665, p.z), tone=tone,
             grime=lambda i, k: 0.55 if math.sin(TAU * k / n) < -0.6 else 1.0, uv=lambda i, k: look_uv(i / m, k / n))
        if b.lod:
            for f, way in ((0, -1), (1, 1)):
                quad(b, [at(TAU * k / n, f) for k in range(n)], mat, uv=[look_uv(f, k / n) for k in range(n)], tone=tone, grime=0.7, want=(way, 0, 0))
            return
        turns, per = 2.8, 11
        total = int(turns * per)
        for f, way in ((0.0, -1), (1.0, 1)):
            centre = V(((f - 0.5) * length, r * 0.665, 0))
            # the layers, wound tighter towards the middle and standing out a little there
            pts = []
            for i in range(total + 1):
                a = math.pi * 1.5 + TAU * i / per
                q = 0.16 + 0.84 * i / total
                thick = 0.84 / turns * 0.8
                push = way * 0.012 * (1 - q) ** 1.5
                pts.append((at(a, f, q) + V((push, 0, 0)), at(a, f, max(q - thick, 0.02)) + V((push, 0, 0))))
            for i in range(total):
                (o0, i0), (o1, i1) = pts[i], pts[i + 1]
                quad(b, [i0, o0, o1, i1], mat, uv=[look_uv(0.1, i / per), look_uv(0.2, i / per), look_uv(0.2, (i + 1) / per), look_uv(0.1, (i + 1) / per)],
                     tone=tone + 0.08, grime=[0.6, 1.0, 1.0, 0.6], want=(way, 0, 0))
            back = [at(TAU * k / 11, f, 0.985) - V((way * 0.014, 0, 0)) for k in range(11)]
            quad(b, back, mat, uv=[look_uv(0.5, k / 11) for k in range(11)], tone=tone - 0.1, grime=0.35, want=(way, 0, 0))
        if flap:
            start = [at(-0.25 * math.pi, i / 4, 1.02) for i in range(5)]
            grid = []
            for i, p in enumerate(start):
                wav = noise.noise(V((i * 1.1, ph, 0))) * 0.022
                grid.append([p, V((p.x, r * 0.35, p.z + 0.012)), V((p.x + wav * 0.3, 0.012, r * 1.08 + 0.012)),
                             V((p.x + wav, 0.007 + abs(wav) * 0.3, r + flap * 0.55 + wav)), V((p.x + wav * 1.4, 0.006, r + flap + wav * 1.6))])
            drape(b, grid, lambda i, j: (mat, rect, tone + 0.04), 0.006)


def folded(b, x, y, z, yaw, w, d, h, rect, mat, tone, layers=3):
    """Cloth folded flat: soft rounded layers, a fold at the back and edges at the front."""
    with Tilt(b, (x, y, z), yaw):
        lh = h / layers
        for i in range(layers):
            y0 = i * lh
            dx, dz = b.rng.uniform(-0.008, 0.008), b.rng.uniform(-0.008, 0.008)
            prof = [(0.92, 0.04), (1.0, 0.3), (1.0, 0.7), (0.93, 0.93), (0.55, 1.04), (0.02, 1.0)]
            n = 14
            def ring(q, f):
                out = []
                for k in range(n):
                    a = TAU * k / n
                    c, s = math.cos(a), math.sin(a)
                    px = math.copysign(abs(c) ** 0.3, c) * w / 2 * q
                    pz = math.copysign(abs(s) ** 0.3, s) * d / 2 * q
                    out.append(V((px + dx, y0 + lh * f + noise.noise(V((px * 9, i * 3.1, pz * 9))) * 0.006 * (f > 0.2), pz + dz)))
                return out
            rings = [ring(q, f) for q, f in prof]
            skin(b, rings, mat, lambda i_, k, p: (p.x - dx, 1 if i_ > 2 else 0, p.z - dz), tone=tone + b.rng.uniform(-0.05, 0.08),
                 grime=lambda i_, k: (0.45, 0.8, 1, 1, 1, 1)[i_],
                 uv=(lambda i_, k, rr=rings: in_rect(rect, 0.5 + (rr[i_][k % n].x - dx) / w * 0.9, 0.5 + (rr[i_][k % n].z - dz) / d * 0.9)) if rect else None)


def pot_(b, x, y, z, turn, s, kind):
    """Pottery: a bellied jug with a handle, a lidded crock, an open pot, a wide bowl, a little mug."""
    tone = b.tone(0.28, 0.45)
    if kind == "jug":
        with b.at(x, y, z, turn):
            prof = [(0, 0.003), (0.055, 0), (0.066, 0.014), (0.093, 0.075), (0.094, 0.125), (0.07, 0.18), (0.04, 0.215), (0.038, 0.24),
                    (0.053, 0.272), (0.045, 0.276), (0.031, 0.245), (0.0, 0.2)]
            lathe(b, (0, 0, 0), [(r * s, h * s) for r, h in prof], 20, "pot", tone=tone)
            tube(b, [(px * s, py * s, 0) for px, py in ((0.042, 0.252), (0.092, 0.245), (0.115, 0.185), (0.086, 0.112))], 0.012 * s, 7, "pot",
                 caps=(False, False), tone=tone)
    elif kind in ("crock", "open"):
        r, h = 0.085 * s, 0.16 * s
        inner = [(r * 0.84, h), (r * 0.7, h - 0.002), (r * 0.66, h - 0.04), (0, h - 0.045)] if kind == "open" else []
        lathe(b, (x, y, z), [(0, 0.004), (r * 0.82, 0), (r, h * 0.3), (r * 0.98, h * 0.65), (r * 0.74, h * 0.9), (r * 0.86, h * 0.95), (r * 0.84, h)] + inner,
              20, "pot", tone=tone)
        if kind == "crock":
            lathe(b, (x, y + h, z), [(r * 0.9, -0.003), (r * 0.88, 0.009), (r * 0.3, 0.025), (r * 0.16, 0.028), (r * 0.22, 0.046), (0, 0.048)], 20,
                  "plank", tone=0.45)
    elif kind == "mug":
        with b.at(x, y, z, turn):
            lathe(b, (0, 0, 0), [(0, 0.002), (0.036, 0), (0.049, 0.035), (0.04, 0.088), (0.043, 0.106), (0.036, 0.106), (0.033, 0.08), (0, 0.02)], 18,
                  "pot", tone=tone)
            tube(b, [(0.041, 0.092, 0), (0.074, 0.08, 0), (0.07, 0.045, 0), (0.046, 0.028, 0)], 0.008, 6, "pot", caps=(False, False), tone=tone)
    else:
        lathe(b, (x, y, z), [(0, 0.008), (0.06 * s, 0), (0.125 * s, 0.07 * s), (0.138 * s, 0.082 * s), (0.132 * s, 0.09 * s),
                             (0.115 * s, 0.078 * s), (0.07 * s, 0.026), (0, 0.022)], 26, "pot", tone=tone)


def scales(b, x, y, z, yaw):
    """A small beam balance on a post, a weight in one pan."""
    with Tilt(b, (x, y, z), yaw):
        bar(b, (-0.11, 0.016, 0), (0.11, 0.016, 0), 0.085, 0.03, "plank", 0.007, tone=0.35)
        lathe(b, (0, 0.03, 0), [(0.022, 0), (0.012, 0.012), (0.009, 0.25), (0.015, 0.262), (0.009, 0.275), (0.0, 0.285)], 10, "plank", tone=0.3)
        tube(b, [(-0.175, 0.268, 0), (-0.02, 0.285, 0), (0.02, 0.285, 0), (0.175, 0.268, 0)], [0.0045, 0.008, 0.008, 0.0045], 8, "iron", tone=0.5)
        for s, drop in ((-1, 0.185), (1, 0.2)):
            end = V((s * 0.172, 0.266, 0))
            pan = V((s * 0.172, 0.266 - drop, 0))
            lathe(b, pan, [(0, 0.001), (0.045, 0), (0.066, 0.014), (0.069, 0.018), (0.064, 0.018), (0.043, 0.006), (0, 0.006)], 16, "pewter", tone=0.4)
            for k in range(3):
                a = TAU * k / 3 + 0.4
                tube(b, [end, pan + V((math.cos(a) * 0.064, 0.017, math.sin(a) * 0.064))], 0.0018, 3, "iron", tone=0.4, caps=(False, False))
            if s > 0:
                weight(b, pan.x, pan.y + 0.006, pan.z, 0.022)
        for i, rr in enumerate((0.028, 0.022, 0.016)):
            weight(b, 0.0 + i * 0.05 - 0.02, 0.0, 0.085, rr)


def weight(b, x, y, z, r):
    lathe(b, (x, y, z), [(r, 0), (r, r * 1.1), (r * 0.28, r * 1.45), (0, r * 2.05)], 10, "iron", tone=0.35, cap0=True)


def knife_(b, x, y, z, yaw):
    with Tilt(b, (x, y + 0.001, z), yaw):
        blade = [V((-0.15, 0.006, -0.002)), V((-0.11, 0.008, -0.016)), V((0.0, 0.009, -0.017)), V((0.0, 0.009, 0.014)), V((-0.1, 0.008, 0.012))]
        quad(b, blade, "pewter", tone=0.65, want=(0, 1, 0))
        for i in range(len(blade)):
            p, q = blade[i], blade[(i + 1) % len(blade)]
            quad(b, [p, q, q - V((0, 0.004, 0)), p - V((0, 0.004, 0))], "iron", tone=0.6, want=(p + q) / 2 - V((-0.07, 0.008, 0)))
        tube(b, [(0.0, 0.011, 0), (0.05, 0.012, 0), (0.105, 0.012, 0.002)], [0.011, 0.013, 0.012], 10, "beam", squash=0.75, tone=0.35)
        lathe(b, (-0.004, 0.011, 0), [(0.0125, 0), (0.0125, 0.012)], 10, "iron", axis=(1, 0, 0), tone=0.4)


def straw_bed(b, x, y, z, rx, rz, count, length=0.07, tone=0.6):
    for _ in range(count):
        a, q = b.rng.uniform(0, TAU), math.sqrt(b.rng.random())
        p = V((x + math.cos(a) * q * rx, y + b.rng.uniform(0, 0.012), z + math.sin(a) * q * rz))
        d = V((b.rng.uniform(-1, 1), b.rng.uniform(-0.1, 0.35), b.rng.uniform(-1, 1))).normalized() * length * b.rng.uniform(0.5, 1.2)
        side = d.orthogonal().normalized() * 0.0028
        quad(b, [p - side, p + side, p + d], "straw", tone=tone + b.rng.uniform(-0.2, 0.25), want=(0, 1, 0))


def onion(b, r):
    prof = [(0.0, -0.86), (0.82, -0.6), (0.98, 0.2), (0.45, 0.82), (0.07, 1.38)]
    rings = [loop((0, h * r, 0), max(q, 0.001) * r, 8) for q, h in prof]
    skin(b, rings, "food", lambda i, k, p: (p.x, -r if i == 0 else 0, p.z), tone=b.tone(0.14, 0.55), grime=lambda i, k: (0.6, 0.9, 1, 0.85, 0.6)[i],
         uv=lambda i, k: uv_in(FOOD["onion"], [(k / 8, i / 4)])[0])
    tube(b, [(0, r * 1.36, 0), (r * 0.12, r * 1.65, r * 0.05)], [0.004, 0.0014], 4, "straw", tone=0.4)


def onions(b, x, y, z, n, r=0.038):
    for i in range(n):
        a = i * 2.4
        q = 0.04 * math.sqrt(i) * 1.15
        up = 0.05 if i > n - 3 else 0.0
        with Tilt(b, (x + math.cos(a) * q * (0.6 if up else 1), y + r * 0.9 + up, z + math.sin(a) * q * (0.6 if up else 1)),
                  b.rng.uniform(0, TAU), b.rng.uniform(-0.5, 0.5), b.rng.uniform(-0.5, 0.5)):
            onion(b, r * b.rng.uniform(0.85, 1.1))


def cabbage(b, x, y, z, r=0.085):
    blob(b, (x, y + r * 0.85, z), r, r * 0.88, r, "food", 12, 8, 0.08, tone=b.tone(0.1, 0.45), patch="cabbage", freq=14)
    if b.lod:
        return
    for k in range(4):  # outer leaves cupped round it
        a0 = TAU * k / 4 + b.rng.uniform(-0.2, 0.2)
        grid = []
        for i in range(4):
            row = []
            a = a0 + (i / 3 - 0.5) * 1.5
            for j in range(3):
                e = -1.25 + j * (0.82 + 0.16 * (i in (1, 2)))
                rr = r * (1.05 + 0.1 * j / 2 + 0.02 * ((i + j) % 2))
                row.append(V((x + math.cos(a) * math.cos(e) * rr, y + r * 0.86 + math.sin(e) * rr * 0.9, z + math.sin(a) * math.cos(e) * rr)))
            grid.append(row)
        drape(b, grid, lambda i, j: ("food", square_food("cabbage"), 0.62), 0.004, ao=lambda i, j: (0.5, 0.85, 1.0)[j])


def square_food(name):
    x0, y0, x1, y1 = FOOD[name]
    return (x0 + 8) / 2048, 1 - (y1 - 8) / 2048, (x1 - 8) / 2048, 1 - (y0 + 8) / 2048


def stall(b, red, meat=False):
    name = "stallc" if meat else "stallb" if red else "stalla"
    posts = {(-1.3, -0.75): 2.48, (1.3, -0.75): 2.44, (-1.3, 0.9): 2.12, (1.3, 0.9): 2.08}
    dye = MADDER if red or meat else WOAD
    for (x, z) in posts:
        b.col_box(x - 0.06, x + 0.06, 0, 2.1, z - 0.06, z + 0.06)
    b.col_box(-1.225, 1.225, 0, 0.9, 0.07, 0.87)
    if b.lod == 2:
        for (x, z), h in posts.items():
            tube(b, [(x, -0.6, z), (x, h, z)], 0.055, 3, "beam", tone=0.4, caps=(False, False))
        grid = [[V((x, y, z)) for y, z in ((2.54, -0.93), (2.0, 1.12))] for x in (-1.52, 0.0, 1.52)]
        drape(b, grid, lambda i, j: ("painted", MADDER, 0.55) if red else ("linen", None, 0.38 if meat else 0.55), 0.012)
        box_ = lambda lo, hi: tavern.block(b, lo, hi, "plank", 0.0, tone=0.45)
        box_((-1.2, 0.72, 0.08), (1.2, 0.87, 0.86))
        return
    fine = b.lod == 0
    rnd = R(name, "posts")
    for (x, z), h in posts.items():
        top = V((x + rnd.uniform(-0.03, 0.03), h, z + rnd.uniform(-0.02, 0.02)))
        bar(b, (x, -0.6, z), top, 0.09, 0.09, "beam", 0.016 if fine else 0.0, up=(0, 0, 1), segs=3 if fine else 1, adze=0.006 if fine else 0,
            sag=rnd.uniform(-0.012, 0.012), ends=(False, True), taper=0.92, tone=rnd.uniform(0.3, 0.5))
        if fine:  # a wedge stone at the foot
            blob(b, (x + 0.07 * (1 if x < 0 else -1), 0.025, z + 0.03), 0.065, 0.05, 0.08, "rubble", 7, 4, 0.3, freq=14, tone=0.4)
    for z, h in ((-0.75, 2.46), (0.9, 2.10)):
        pole(b, [(-1.45, h + 0.03, z), (0, h - 0.02, z), (1.45, h, z)], 0.036, 10 if fine else 4, tone=0.55)
        if fine:
            for x in (-1.3, 1.3):
                lashing(b, (x, h - 0.012, z), (0, 1, 0), 0.062, 2)
    for x in (-1.3, 1.3):
        pole(b, [(x, 2.50, -0.9), (x, 2.29, 0.08), (x, 2.10, 1.08)], 0.028, 8 if fine else 4, tone=0.5)
        if fine:
            bar(b, (x, 1.72, -0.74), (x, 2.34, -0.33), 0.045, 0.045, "beam", 0.008, segs=3, tone=0.35)
    # the awning, sagging between its poles
    nu, nv = (14, 8) if fine else (6, 4)

    def awning(u, v):
        x = -1.52 + 3.04 * u
        z = -0.93 + 2.05 * v
        y = 2.545 - 0.40 * v - 0.12 * math.sin(math.pi * u) * (0.35 + math.sin(math.pi * v)) - 0.085 * math.sin(math.pi * v)
        if fine:
            y += (noise.noise(V((u * 9, v * 6, 3.0 if red else 7.0))) * 0.035 + math.sin(u * 23 + v * 3) * 0.008) * math.sin(math.pi * v) ** 0.5
        return V((x, y, z))

    patches = {(2, 5), (3, 5), (2, 6), (8, 1), (9, 6), (9, 7)}

    def look(i, j):
        u = (i + 0.5) / nu
        if red:
            return ("painted", MADDER, 0.62) if int(u * 8) % 2 == 1 else ("linen", None, 0.3)
        if meat:  # old sailcloth with a red stripe at each side
            return ("painted", MADDER, 0.42) if int(u * 14) in (1, 12) else ("linen", None, 0.30 + 0.05 * ((i * 7 + j * 3) % 3))
        ci, cj = int(u * 12), int((j + 0.5) / nv * 9)
        if (ci, cj) in patches:
            return ("linen", None, 0.12)
        if (ci, cj) in ((5, 2), (6, 2), (10, 3)):
            return ("wool", None, 0.55)
        return ("linen", None, 0.42 + 0.05 * (i // 6 % 2))

    under = lambda i, j: 0.55 if j in (0, nv) else 0.74
    drape(b, [[awning(i / nu, j / nv) for j in range(nv + 1)] for i in range(nu + 1)], look, 0.009, ao=under)
    # the valance: scallops along the front, bound at the top
    n, scallops = (40, 10) if fine else (10, 5)
    rows = 2 if fine else 1
    grid = []
    for i in range(n + 1):
        u = i / n
        p = awning(u, 1.0)
        f = (u * scallops) % 1.0 if i < n else 1.0
        hang = 0.085 + 0.10 * abs(math.sin(math.pi * f)) ** 0.55 if fine else 0.17
        hang *= 1 + noise.noise(V((u * 13, 2.0, 0.0))) * 0.18
        ripple = math.sin(u * scallops * TAU + 1.0) * 0.012 + noise.noise(V((u * 17, 5.0, 1.0))) * 0.014
        grid.append([p + V((0, -hang * (1 - j / rows), 0.008 + (ripple + 0.022) * (1 - j / rows))) for j in range(rows + 1)])
    drape(b, grid, lambda i, j: ("painted", dye, 0.62) if (int((i + 0.5) / n * scallops) % 2 == 0) else ("linen", None, 0.42), 0.007,
          ao=0.85)
    if fine:
        pole(b, [awning(i / 12, 1.0) + V((0, 0.006, 0.006)) for i in range(13)], 0.0085, 5, tone=0.2, mat="straw")
        for u in (0.02, 0.98):
            for v, z in ((0.04, -0.75), (0.93, 0.9)):
                p = awning(u, v)
                q = V((1.3 if u > 0.5 else -1.3, 2.3 if z < 0 else 1.93, z))
                tube(b, [p, p.lerp(q, 0.5) + V((0, -0.015, 0)), q], 0.004, 5, "straw", tone=0.2)
    # the table: four boards on two trestles
    y = 0.867
    z = 0.08
    for i, part in enumerate((0.19, 0.215, 0.18, 0.195) if fine else (0.78,)):
        r2 = R(name, "board", i)
        bar(b, (-1.2 - r2.uniform(0, 0.05), 0.842, z + part / 2), (1.2 + r2.uniform(0, 0.05), 0.842, z + part / 2), part - (0.007 if fine else 0), 0.046,
            "plank", 0.008 if fine else 0.0, segs=6 if fine else 1, adze=0.0016 if fine else 0, tone=r2.uniform(0.3, 0.6))
        z += part
    for x in (-0.85, 0.85):
        bar(b, (x, 0.78, 0.12), (x, 0.78, 0.82), 0.09, 0.075, "beam", 0.012 if fine else 0, up=(0, 1, 0), segs=2, tone=0.35)
        for z0, z1 in ((0.2, 0.11), (0.74, 0.83)):
            bar(b, (x, 0.755, z0), (x, -0.03, z1), 0.065, 0.06, "beam", 0.01 if fine else 0, up=(1, 0, 0), segs=3 if fine else 1,
                adze=0.004 if fine else 0, ends=(False, False), tone=0.35)
        if fine:
            bar(b, (x, 0.3, 0.14), (x, 0.3, 0.80), 0.035, 0.065, "plank", 0.006, tone=0.3)
    if fine:
        bar(b, (-0.85, 0.3, 0.47), (0.85, 0.3, 0.47), 0.035, 0.07, "plank", 0.006, segs=6, adze=0.002, tone=0.3)
    (meat_goods if meat else cloth_goods if red else food_goods)(b, y)


def food_goods(b, y):
    if b.lod:
        with b.at(-0.85, y, 0.44):
            wicker(b, 0.16, 0.23, 0.14)
        blob(b, (-0.85, y + 0.13, 0.44), 0.2, 0.06, 0.2, "food", 8, 4, 0.1, patch="apple")
        for x, z in ((-0.42, 0.3), (-0.26, 0.55)):
            blob(b, (x, y + 0.04, z), 0.11, 0.055, 0.09, "food", 8, 4, 0.0, patch="crust")
        lathe(b, (0.14, y, 0.38), [(0.14, 0), (0.135, 0.09), (0, 0.09)], 8, "food", uv=FOOD["rind"])
        lathe(b, (0.9, y, 0.42), [(0.06, 0), (0.095, 0.1), (0.04, 0.24), (0.05, 0.27)], 6, "pot", tone=0.5)
        with b.at(0.75, 0, -0.2):
            wicker(b, 0.2, 0.29, 0.26)
        with b.at(-0.6, 0, -0.3, math.degrees(0.3)):
            crate(b, 0.52, 0.36, 0.42, key="stall")
        return
    with b.at(-0.87, y, 0.44):
        wicker(b, 0.17, 0.235, 0.14, fill="apples", handles=True)
    apple(b, -0.57, y, 0.72)
    # loaves on a board
    bar(b, (-0.60, y + 0.011, 0.34), (-0.13, y + 0.011, 0.33), 0.33, 0.022, "plank", 0.006, segs=4, tone=0.62)
    for i, (x, z, h, rr, turn) in enumerate(((-0.49, 0.27, 0, 0.078, 0.5), (-0.33, 0.43, 0, 0.082, 2.0), (-0.21, 0.26, 0, 0.072, 1.1),
                                             (-0.36, 0.30, 0.087, 0.066, 0.2))):
        with b.at(x, y + 0.022 + h, z, math.degrees(turn)):
            blob(b, (0, rr * 0.45, 0), rr * 1.12, rr * 0.62, rr, "food", 12, 7, 0.06, flat=0.6, patch="crust", power=0.85, freq=16,
                 tone=b.tone(0.12, 0.45))
    with b.at(-0.33, y + 0.022, 0.66, 12):
        blob(b, (0, 0.035, 0), 0.155, 0.047, 0.06, "food", 14, 8, 0.05, flat=0.55, patch="crust", power=0.75)
    tavern.cheese(b, 0.11, y, 0.36, 20, 0.135, 0.085, 0.001)
    tavern.cheese(b, 0.12, y + 0.086, 0.36, 110, 0.10, 0.072, 1.5)
    tavern.cheese(b, 0.11, y, 0.68, 200, 0.105, 0.075, 1.9)
    knife_(b, 0.33, y, 0.74, -0.5)
    # eggs in straw
    with b.at(0.41, y, 0.33):
        wicker(b, 0.105, 0.14, 0.065, sides=18, rows=2, tone=0.33)
    straw_bed(b, 0.41, y + 0.028, 0.33, 0.12, 0.12, 110, 0.065)
    for i, (dx, dz) in enumerate(((0, 0), (0.05, 0.012), (-0.048, -0.018), (0.008, 0.052), (0.046, -0.042), (-0.045, 0.038),
                                  (0.048, 0.056), (-0.082, 0.012))):
        egg(b, 0.41 + dx, y + 0.06 + b.rng.uniform(-0.006, 0.008) + (0.012 if i < 3 else 0), 0.33 + dz, b.rng.uniform(0, TAU), b.rng.uniform(-0.25, 0.25))
    onions(b, 0.49, y, 0.66, 7)
    scales(b, 0.77, y, 0.63, -0.25)
    pot_(b, 0.73, y, 0.25, 200, 1.05, "jug")
    pot_(b, 0.95, y, 0.36, 160, 0.82, "jug")
    pot_(b, 1.08, y, 0.63, 0, 1.0, "crock")
    pot_(b, 1.09, y, 0.23, 70, 1.0, "mug")
    # under and behind the table
    with b.at(0.75, 0, -0.2):
        wicker(b, 0.2, 0.29, 0.26, handles=True)
        cabbage(b, -0.08, 0.14, -0.04, 0.095)
        cabbage(b, 0.11, 0.15, 0.06, 0.085)
    sack(b, (0.2, 0, 0.45), 0.19, 0.46, turn=0.7, key="stall_a")


def cloth_goods(b, y):
    linen = ("linen", None, 0.55)
    if b.lod:
        for i, (z, h, rect) in enumerate(((0.28, 0, MADDER), (0.45, 0, WOAD), (0.62, 0, WELD), (0.37, 0.11, None))):
            roll(b, -0.82, y + h, z, 0.0, rect, "painted" if rect else "linen", 0.6, flap=0)
        for x, z, s in ((-0.3, 0.32, 1.0), (0.1, 0.3, 0.85)):
            lathe(b, (x, y, z), [(0.06 * s, 0), (0.095 * s, 0.1 * s), (0.04 * s, 0.24 * s), (0.05 * s, 0.27 * s)], 6, "pot", tone=0.5)
        with b.at(0.6, y, 0.45):
            wicker(b, 0.15, 0.21, 0.12)
        with b.at(-0.6, 0, 0.25):
            wicker(b, 0.2, 0.29, 0.26)
        sack(b, (0.7, 0, -0.25), 0.22, 0.55, turn=0.7, key="stallsack")
        return
    for i, (x, z, h, yaw, rect, mat, tone, flap) in enumerate((
            (-1.09, 0.47, 0, 0.05, MADDER, "painted", 0.7, 0.0), (-0.935, 0.45, 0, -0.04, WOAD, "painted", 0.75, 0.0),
            (-0.775, 0.48, 0, 0.03, None, "wool", 0.55, 0.0), (-1.012, 0.46, 0.115, -0.06, None, "linen", 0.6, 0.0),
            (-0.855, 0.46, 0.117, 0.04, WELD, "painted", 0.95, 0.0), (-0.59, 0.42, 0, -0.16, None, "linen", 0.35, 0.2))):
        roll(b, x, y + h, z, -math.pi / 2 + yaw, rect, mat, tone, length=0.56 - 0.02 * (i % 3), r=0.069 + 0.004 * (i % 2), flap=0, seed=i)
    # one length pulled off its roll and hanging over the edge
    grid = [[V((-0.59 + u + noise.noise(V((u * 9, v, 2.0))) * 0.012, yy, zz)) for v, (yy, zz) in enumerate(
        ((y + 0.11, 0.55), (y + 0.02, 0.72), (y + 0.008, 0.865), (y - 0.03, 0.895), (y - 0.2, 0.9 + u * 0.05), (y - 0.3 + u * 0.12, 0.915)))]
        for u in (-0.07, -0.023, 0.023, 0.07)]
    drape(b, grid, lambda i, j: ("linen", None, 0.4), 0.006)
    folded(b, -0.33, y, 0.62, 0.12, 0.34, 0.25, 0.10, MADDER, "painted", 0.6, 3)
    folded(b, -0.33, y + 0.10, 0.62, -0.05, 0.31, 0.23, 0.066, None, "linen", 0.72, 2)
    folded(b, 0.05, y, 0.66, -0.2, 0.30, 0.24, 0.085, WOAD, "painted", 0.8, 3)
    roll(b, -0.33, y, 0.26, 0.45, MADDER, "painted", 0.55, length=0.36, r=0.05, flap=0.08, seed=9)
    pot_(b, -0.06, y, 0.27, 190, 1.2, "jug")
    pot_(b, 0.16, y, 0.36, 140, 0.9, "jug")
    pot_(b, 0.33, y, 0.22, 0, 1.0, "crock")
    pot_(b, 0.32, y, 0.47, 30, 0.95, "open")
    pot_(b, 0.30, y, 0.72, 0, 1.05, "bowl")
    for i, (x, z) in enumerate(((0.53, 0.72),)):
        pot_(b, x, y, z, 60 * i + 20, 1.0, "mug")
    with b.at(0.68, y, 0.44):
        wicker(b, 0.13, 0.18, 0.11, handles=True)
        for i in range(7):  # balls of wool
            a = i * 2.4
            q = 0.042 * math.sqrt(i)
            blob(b, (math.cos(a) * q, 0.09 + (0.035 if i < 3 else 0), math.sin(a) * q), 0.044, 0.04, 0.044, "wool", 10, 6, 0.06,
                 tone=(0.75, 0.35, 0.55)[i % 3], freq=30)
    scales(b, 1.02, y, 0.55, 1.35)
    knife_(b, 0.02, y, 0.46, 2.6)
    with b.at(-0.6, 0, 0.25):
        wicker(b, 0.2, 0.29, 0.26, handles=True)
    roll(b, -0.62, 0.17, 0.2, 0.5, None, "wool", 0.4, length=0.52, r=0.075, flap=0, seed=20)
    roll(b, -0.57, 0.17, 0.37, 0.65, MADDER, "painted", 0.45, length=0.46, r=0.065, flap=0, seed=21)
    sack(b, (0.7, 0, -0.25), 0.22, 0.55, turn=0.7, key="stallsack")
    pot_(b, 0.5, 0, 0.45, 0, 1.6, "open")


def hung(b, x, y, z, drop=0.10):
    """An iron hook over a pole at y; what hangs from it starts at the point returned."""
    fine = b.lod == 0
    tube(b, [(x, y - 0.02, z - 0.045), (x, y + 0.035, z - 0.03), (x, y + 0.045, z), (x, y + 0.02, z + 0.034), (x, y - drop * 0.6, z + 0.012), (x, y - drop, z), (x, y - drop - 0.02, z + 0.018), (x, y - drop + 0.012, z + 0.034)],
         0.0055, 6 if fine else 3, "iron", tone=0.4)
    return V((x, y - drop, z))


def side_of_pork(b, x, y, z, turn=0.0, ln=1.32):
    """Half a pig hung by the hind leg, split down the back: skin and fat behind, the ribs and the red of it to the front."""
    fine = b.lod == 0
    with b.at(x, y, z, turn):
        # how far down, how far it reaches to the belly and to the back, how deep
        prof = [(0.00, 0.018, 0.018, 0.018), (0.05, 0.025, 0.024, 0.025), (0.12, 0.040, 0.045, 0.042), (0.19, 0.085, 0.095, 0.080), (0.28, 0.150, 0.122, 0.115), (0.36, 0.155, 0.118, 0.115), (0.43, 0.125, 0.102, 0.092),
                (0.52, 0.152, 0.100, 0.090), (0.62, 0.195, 0.104, 0.100), (0.73, 0.212, 0.108, 0.115), (0.82, 0.200, 0.112, 0.125), (0.90, 0.155, 0.112, 0.118), (0.96, 0.095, 0.095, 0.088), (1.00, 0.040, 0.055, 0.045)]
        if not fine:
            prof = prof[::2] + prof[-1:]
        n, m = (11, 8) if fine else (4, 3)
        lump = lambda p, k=0.010: noise.noise(p * 7 + V((x, 3, 0))) * k
        back, face_ = [], []
        for t, belly, spine_, deep in prof:
            yy = -ln * t
            row = []
            for i in range(n + 1):
                a = math.pi * i / n
                q = V(((belly if math.cos(a) > 0 else spine_) * math.copysign(abs(math.cos(a)) ** 0.8, math.cos(a)), yy, -deep * math.sin(a) ** 0.75))
                row.append(q + V((lump(q), 0, lump(q + V((5, 0, 0))))) * (1 if 0.1 < t < 0.97 else 0.2))
            back.append(row)
            inner = []
            for i in range(m + 1):
                q = row[0].lerp(row[-1], i / m)
                hollow = math.sin(math.pi * min(1, i / m * 1.15)) if i < m else 0
                belly_in = max(0.0, 1 - abs(t - 0.66) / 0.27)
                inner.append(q + V((0, 0, -hollow * deep * 0.62 * belly_in + (1 - belly_in) * hollow * 0.018)))
            face_.append(inner)
        g, h = b.group(), b.group()
        for i in range(len(prof) - 1):
            for k in range(n):
                q = [back[i][k], back[i][k + 1], back[i + 1][k + 1], back[i + 1][k]]
                mid = sum(q, V((0, 0, 0))) / 4
                facing(b, q, "food", mid - V((0, mid.y, 0.0)), uv=uv_in(FOOD["garlic"], [(k / n, prof[i][0]), ((k + 1) / n, prof[i][0]), ((k + 1) / n, prof[i + 1][0]), (k / n, prof[i + 1][0])]), tone=0.30, grime=0.8, group=g)
            for k in range(m):
                q = [face_[i][k], face_[i][k + 1], face_[i + 1][k + 1], face_[i + 1][k]]
                rim_ = k in (0, m - 1) and fine
                patch = "garlic" if rim_ else "meat"
                facing(b, q, "food", (0, 0, 1), uv=uv_in(FOOD[patch], [(k / m, prof[i][0] * 0.98), ((k + 1) / m, prof[i][0] * 0.98), ((k + 1) / m, prof[i + 1][0] * 0.98), (k / m, prof[i + 1][0] * 0.98)]), tone=0.32 if rim_ else 0.46, grime=0.85, group=h)
        facing(b, back[-1], "food", (0, -1, 0), uv=uv_in(FOOD["meat"], [(p.x * 4 + 0.5, p.z * 4 + 0.7) for p in back[-1]]), tone=0.4, grime=0.7)
        if fine:
            for j in range(11):  # ribs, from the spine round to the belly
                t = 0.50 + j * 0.034
                k = min(range(len(prof) - 1), key=lambda i: abs((prof[i][0] + prof[i + 1][0]) / 2 - t))
                f = (t - prof[k][0]) / (prof[k + 1][0] - prof[k][0])
                line = [face_[k][i].lerp(face_[k + 1][i], f) + V((0, -0.052 * ((m - i) / m) ** 1.6, 0.0012)) for i in range(2, m + 1)]
                tube(b, line, [0.002] + [0.0062] * (len(line) - 2) + [0.005], 6, "food", tone=0.30, grime=0.8, patch="garlic", caps=(False, False))
            tube(b, [V((-prof[i][2] + 0.012, -ln * prof[i][0], 0.004)) for i in range(4, 12)], 0.011, 6, "food", tone=0.30, grime=0.85, patch="garlic")
            low = V((0.165, -ln * 0.845, -0.055))  # the foreleg, bent up against it
            tube(b, [low + V((-0.05, 0.02, -0.01)), low + V((0.015, -0.055, 0)), low + V((0.045, -0.13, 0.012)), low + V((0.052, -0.21, 0.020))], [0.062, 0.046, 0.030, 0.021], 9, "food", tone=0.42, patch="garlic")
            for s in (0, 1):
                blob(b, low + V((0.043 + 0.020 * s, -0.232, 0.022)), 0.011, 0.027, 0.014, "wax", 7, 5, 0.05, tone=0.12)
            for s in (0, 1):  # the trotter at the top
                blob(b, (0.010 - 0.020 * s, 0.018, 0.0), 0.011, 0.028, 0.014, "wax", 7, 5, 0.05, tone=0.12)


def cut_of_meat(b, x, y, z, rx, rz, h, turn, fat=0.012, tone=0.45):
    """A slice or a joint lying flat: the cut side up, a band of fat round part of it."""
    fine = b.lod == 0
    n = 18 if fine else 7
    with b.at(x, y, z, turn):
        rim_ = lambda k, s=1.0: V((math.cos(TAU * k / n) * rx * s * (1 + 0.16 * math.sin(2 * TAU * k / n + x * 9) + 0.05 * math.sin(5 * TAU * k / n)), 0, math.sin(TAU * k / n) * rz * s * (1 + 0.10 * math.sin(3 * TAU * k / n + z * 7))))
        up = V((0, h, 0))
        g = b.group()
        uv = lambda q, patch: uv_in(FOOD[patch], [(p.x / rx * 0.42 + 0.5, p.z / rz * 0.42 + 0.5) for p in q])
        inside = 1 - fat / max(rx, rz) * 1.6
        for k in range(n):
            j = (k + 1) % n
            a0, a1 = rim_(k), rim_(j)
            lean = math.sin(TAU * k / n + turn) < 0.05  # on one side the red goes to the edge and over it
            coat_ = "meat" if lean else "garlic"
            facing(b, [a0 * 1.0, a1 * 1.0, a1 * 1.03 + up * 0.55, a0 * 1.03 + up * 0.55], "food", (a0 + a1), uv=uv_in(FOOD[coat_], [(k / n, 0), ((k + 1) / n, 0), ((k + 1) / n, 0.2), (k / n, 0.2)]), tone=0.40 if lean else 0.26, grime=0.6, group=g)
            facing(b, [a0 * 1.03 + up * 0.55, a1 * 1.03 + up * 0.55, a1 * 0.97 + up, a0 * 0.97 + up], "food", (a0 + a1) + up * 4, uv=uv_in(FOOD[coat_], [(k / n, 0.2), ((k + 1) / n, 0.2), ((k + 1) / n, 0.3), (k / n, 0.3)]), tone=0.42 if lean else 0.30, grime=0.9, group=g)
            q = [a0 * 0.97 + up, a1 * 0.97 + up, a1 * inside + up * 1.02, a0 * inside + up * 1.02]
            facing(b, q, "food", (0, 1, 0), uv=uv(q, "meat" if lean else "garlic"), tone=tone if lean else 0.34, group=g)
            q = [a0 * inside + up * 1.02, a1 * inside + up * 1.02, up * 1.04]
            facing(b, q, "food", (0, 1, 0), uv=uv(q, "meat"), tone=tone, group=g)


def meat_goods(b, y):
    fine = b.lod == 0
    with b.at(-0.075, 0, 0):  # the block he works at: people_butcher.py strikes its top at y + 0.10
        bar(b, (-0.24, y + 0.052, 0.31), (0.36, y + 0.052, 0.31), 0.36, 0.10, "plank", 0.014 if fine else 0.0, segs=6 if fine else 1, adze=0.003 if fine else 0, tone=0.42)
    block_ = y + 0.103
    cut_of_meat(b, 0.055, block_, 0.31, 0.12, 0.085, 0.055, 12, 0.016)
    cut_of_meat(b, -0.20, block_, 0.38, 0.060, 0.048, 0.022, 70, 0.009)
    # hooks and what hangs on them: from the back pole, and from the one in front at the sides, where they hide nobody
    for x, turn in ((-1.03, 12), (-0.60, -6)):
        p = hung(b, x, 2.445, -0.75, 0.07)
        side_of_pork(b, p.x, p.y - 0.02, p.z + 0.02, turn, 1.42 if x < -0.7 else 1.33)
    for x, ln, turn in ((0.98, 0.42, 20), (1.16, 0.36, 100)):
        if fine:
            tavern.ham(b, x, 2.10, 0.90, ln, turn)
        else:
            blob(b, (x, 1.80, 0.90), 0.10, 0.19, 0.075, "food", 7, 4, 0.05, patch="ham", tone=0.3)
    if fine:
        tavern.sausages(b, -1.06, 2.115, 0.90, 5, 4)
        tavern.sausages(b, 0.72, 2.095, 0.90, -4, 2)
        tavern.sausages(b, 0.62, 2.435, -0.75, 0, 4)
        tavern.ham(b, 0.98, 2.43, -0.75, 0.45, 60)
    else:
        for x, z, h in ((-1.06, 0.90, 2.11), (0.72, 0.90, 2.09), (0.62, -0.75, 2.43)):
            blob(b, (x, h - 0.32, z), 0.13, 0.17, 0.02, "food", 6, 3, 0.05, patch="sausage", tone=0.22)
        blob(b, (0.98, 2.10, -0.75), 0.10, 0.20, 0.075, "food", 7, 4, 0.05, patch="ham", tone=0.3)
    # on the table: joints and chops on a board, bacon, sausages in a dish, the scales
    bar(b, (-1.10, y + 0.011, 0.50), (-0.52, y + 0.011, 0.49), 0.50, 0.022, "plank", 0.006 if fine else 0.0, segs=4 if fine else 1, tone=0.55)
    top = y + 0.023
    for x, z, rx, rz, h, turn in ((-0.96, 0.38, 0.085, 0.062, 0.024, 20), (-0.90, 0.43, 0.080, 0.060, 0.024, 50), (-0.78, 0.39, 0.090, 0.060, 0.026, -15), (-0.93, 0.62, 0.12, 0.080, 0.075, 5), (-0.66, 0.60, 0.105, 0.085, 0.085, 95), (-0.62, 0.36, 0.070, 0.052, 0.022, 30)):
        cut_of_meat(b, x, top + (0.022 if (x, z) == (-0.90, 0.43) else 0), z, rx, rz, h, turn, 0.011, b.tone(0.08, 0.46))
    for i, (x, z, turn) in enumerate(((0.52, 0.66, 4), (0.53, 0.65, -9))):  # sides of bacon, one on the other
        with b.at(x, y + i * 0.042, z, turn):
            for (h0, h1), patch, tn in zip(((0.0, 0.009), (0.009, 0.018), (0.018, 0.027), (0.027, 0.033), (0.033, 0.041)), ("rind", "garlic", "meat", "garlic", "meat"), (0.3, 0.55, 0.40, 0.55, 0.42)):
                w, d = 0.155 - i * 0.012, 0.085 - i * 0.006
                cor = [V((-w, 0, -d)), V((w, 0, -d * 0.9)), V((w * 0.97, 0, d)), V((-w * 0.98, 0, d * 0.94))]
                for k in range(4):
                    p, q = cor[k], cor[(k + 1) % 4]
                    facing(b, [p + V((0, h0, 0)), q + V((0, h0, 0)), q + V((0, h1, 0)), p + V((0, h1, 0))], "food", p + q, uv=uv_in(FOOD[patch], [(0, h0 * 9), (0.7, h0 * 9), (0.7, h1 * 9), (0, h1 * 9)]), tone=tn)
            facing(b, [c + V((0, 0.041, 0)) for c in cor], "food", (0, 1, 0), uv=uv_in(FOOD["meat"], [(0, 0), (1, 0), (1, 0.6), (0, 0.6)]), tone=0.42)
    if fine:
        pot_(b, 0.50, y, 0.32, 40, 1.35, "bowl")
        for i in range(5):  # fresh sausages coiled in it
            a, r = i * 1.35, 0.062
            pts = [V((0.50 + math.cos(a + t * 0.3) * r, y + 0.060 + i * 0.010, 0.32 + math.sin(a + t * 0.3) * r)) for t in range(5)]
            tube(b, pts, [0.006, 0.016, 0.018, 0.016, 0.006], 9, "food", tone=0.42, patch="sausage")
        scales(b, 0.88, y, 0.56, -0.15)
        knife_(b, -0.40, y, 0.70, 0.5)
        knife_(b, 0.24, y, 0.66, 2.75)
        folded(b, 1.08, y, 0.25, 0.3, 0.17, 0.13, 0.035, None, "linen", 0.45, 2)
    else:
        blob(b, (0.50, y + 0.03, 0.32), 0.11, 0.05, 0.11, "pot", 8, 4, 0.0, tone=0.5)
    # under it a tub of brine with the lid half off, and a pail for the bones
    with b.at(0.62, 0, 0.42):
        wicker(b, 0.19, 0.26, 0.24, handles=fine)
        if fine:
            for k in range(6):
                a = k * 1.9
                tube(b, [(math.cos(a) * 0.14, 0.17, math.sin(a) * 0.13), (0, 0.215 + 0.008 * k, 0.01), (-math.cos(a) * 0.12, 0.20 + 0.01 * k, -math.sin(a) * 0.12)], [0.020, 0.011, 0.018], 7, "food", tone=0.5, patch="garlic")
    sack(b, (-0.62, 0, 0.42), 0.18, 0.40, turn=1.9, key="salt")


def stall_c(b):
    """The butcher's."""
    stall(b, False, True)


def stall_a(b):
    stall(b, False)


def stall_b(b):
    stall(b, True)


# ------------------------------------------------------------------ wood


def split_wood(b, c, axis, r, length, a0, span, tone=None, key=0):
    """A cleft billet from c (the pith, middle of its length): bark round the back, two riven faces, both ends
    sawn. span is the share of the round it keeps, in radians; TAU for a whole log."""
    R_ = Round(V(c) - V(axis).normalized() * length / 2, axis)
    rnd = R("wood", key, round(R_.c.x, 3), round(R_.c.y, 3))
    whole = span >= TAU - 0.01
    n = 11 if whole else max(3, int(span / 0.42))
    tone = rnd.uniform(0.3, 0.6) if tone is None else tone
    angs = [a0 + span * i / n for i in range(n + (0 if whole else 1))]
    lumps = [r * rnd.uniform(0.9, 1.1) for _ in angs]
    # where the riven faces meet, a little inside the pith
    core = (0.0, 0.0) if whole else (a0 + span / 2, -r * 0.12 if span > 2 else r * 0.02)
    ends = [-rnd.uniform(0, 0.012), length + rnd.uniform(0, 0.012)]
    ring = [[R_.at(t, a, q) for a, q in zip(angs, lumps)] for t in ends]
    pith = [R_.at(t, core[0], core[1]) for t in ends]
    m = len(angs)
    for k in range(m if whole else m - 1):
        j = (k + 1) % m
        quad(b, [ring[0][k], ring[0][j], ring[1][j], ring[1][k]], "beam", [R_.out(angs[k]), R_.out(angs[j]), R_.out(angs[j]), R_.out(angs[k])],
             tone=tone - 0.12, grime=0.8 if k % 2 else 1.0)
    if not whole:
        for k, way in ((0, -1), (m - 1, 1)):
            want = V(R_.axis).cross(R_.out(angs[k])) * way
            mid = [(ring[i][k] + pith[i]) / 2 + want * rnd.uniform(-0.006, 0.006) for i in (0, 1)]
            for p, q in ((pith, mid), (mid, [ring[0][k], ring[1][k]])):
                quad(b, [p[0], q[0], q[1], p[1]], "plank", tone=tone + 0.22, grime=0.95, want=want)
    for i, way in ((0, -1), (1, 1)):
        outer = ring[i] if whole else ring[i] + [pith[i]]
        cen = sum(outer, V((0, 0, 0))) / len(outer)
        inner = [cen.lerp(p, 0.55) + R_.axis * way * 0.002 for p in outer]
        for k in range(len(outer)):
            j = (k + 1) % len(outer)
            quad(b, [outer[k], outer[j], inner[j], inner[k]], "plank", tone=tone + 0.2, grime=[0.45, 0.45, 1.0, 1.0], want=R_.axis * way)
            quad(b, [inner[k], inner[j], cen + R_.axis * way * 0.003], "plank", tone=tone + 0.16, grime=[1.0, 1.0, 0.55], want=R_.axis * way)


def woodpile(b):
    ROW = 0.148
    if b.lod == 0:
        i = 0
        for row in range(7):
            x = -1.36 + (row % 2) * 0.09
            while x < 1.36:
                rnd = R("billet", i)
                r = rnd.uniform(0.085, 0.108)
                kind = rnd.random()
                span = TAU if kind < 0.16 else (math.pi if kind < 0.55 else math.pi / 2)
                if span == TAU:
                    r *= 0.82
                y = 0.085 + row * ROW + rnd.uniform(-0.01, 0.01)
                a0 = rnd.uniform(0, TAU)
                # sit the billet so that its middle, not its pith, is at (x, y)
                off = 0.0 if span == TAU else r * (0.42 if span == math.pi else 0.6)
                am = a0 + span / 2
                # with the axis along +z, angle a points to (cos a, sin a)
                split_wood(b, (x - math.cos(am) * off + rnd.uniform(-0.01, 0.01), y - math.sin(am) * off, rnd.uniform(-0.03, 0.03)),
                           (0, 0, 1), r if span == TAU else r * (1.2 if span == math.pi else 1.5), 0.54 + rnd.uniform(-0.03, 0.05), a0, span, key=i)
                x += 0.181 + rnd.uniform(-0.008, 0.02)
                i += 1
        for s in (-1, 1):  # two rails under it, off the wet ground
            bar(b, (-1.45, 0.012, s * 0.17), (1.45, 0.012, s * 0.17), 0.09, 0.06, "beam", 0.012, segs=4, adze=0.006, tone=0.25, grime=0.7)
    else:
        tavern.block(b, (-1.44, 0.015, -0.28), (1.44, 1.06, 0.28), "beam", 0.0, tone=0.3, grime=0.6)
        if b.lod == 1:
            for i in range(36):
                rnd = R("end", i)
                x, y = -1.27 + (i % 9) * 0.315 + (i // 9 % 2) * 0.06, 0.16 + (i // 9) * 0.255
                for z in (0.29, -0.29):
                    pts = [(x + sx * rnd.uniform(0.07, 0.17), y + sy * rnd.uniform(0.06, 0.14), z) for sx, sy in ((-1, -0.7), (0.6, -1), (1, 0.6), (-0.5, 1))]
                    quad(b, pts, "plank", tone=rnd.uniform(0.45, 0.75), grime=0.9, want=(0, 0, z))
    fine = b.lod == 0
    if b.lod < 2:
        for x in (-1.5, 1.5):
            for z in (-0.26, 0.26):
                bar(b, (x, -0.6, z), (x, 1.32 + (z < 0) * 0.16, z), 0.085, 0.085, "beam", 0.022 if fine else 0.0, up=(0, 0, 1),
                    segs=4 if fine else 1, adze=0.008 if fine else 0, ends=(False, True), tone=0.3)
    # a little shingled lid, falling to the front
    a, c = V((0, 1.56, -0.42)), V((0, 1.30, 0.46))
    slope = (c - a).normalized()
    up = slope.cross(V((-1, 0, 0))).normalized()
    if up.y < 0:
        up = -up
    if not fine:
        for lift, way in ((0.035, 1), (-0.02, -1)):
            quad(b, [a + V((-1.64, 0, 0)) + up * lift, a + V((1.64, 0, 0)) + up * lift, c + V((1.64, 0, 0)) + up * lift,
                     c + V((-1.64, 0, 0)) + up * lift], "shingle", tone=0.4, moss=0.3, want=up * way)
        return
    for x in (-1.5, 1.5):
        bar(b, (x, 1.47, -0.34), (x, 1.26, 0.38), 0.06, 0.06, "beam", 0.008)
    for z, y in ((-0.3, 1.475), (0.3, 1.29)):
        bar(b, (-1.6, y, z), (1.6, y - 0.008, z), 0.06, 0.045, "beam", 0.008, segs=5, tone=0.35)
    length = (c - a).length
    for course in range(4):
        x = -1.64
        i = 0
        while x < 1.62:
            rnd = R("shg", course, i)
            w = min(rnd.uniform(0.13, 0.21), 1.64 - x)
            d0 = course * length / 4.4
            d1 = d0 + length / 4.4 + 0.085 + rnd.uniform(-0.025, 0.025)
            sag = -0.022 * math.sin(math.pi * (x + 1.64) / 3.28)
            p0 = a + slope * d0 + up * (0.022 + sag + 0.001 * (i % 2)) + V((x + w / 2, 0, 0))
            p1 = a + slope * min(d1, length + 0.03) + up * (0.042 + sag + rnd.uniform(-0.004, 0.006)) + V((x + w / 2, 0, 0))
            bar(b, p0, p1, w - 0.008, 0.014, "boards", 0.003, up=up, tone=rnd.uniform(0.2, 0.55), ends=(course == 0, True))
            x += w
            i += 1


def chopping(b):
    fine = b.lod == 0
    n = 32 if fine else 10
    seed = V((3.1, 7.7, 1.2))
    levels = [(-0.05, 1.30), (0.02, 1.18), (0.09, 1.08), (0.22, 1.02), (0.37, 1.0), (0.485, 0.99), (0.5, 0.955)]
    if not fine:
        levels = [levels[0], levels[2], levels[5], levels[6]]

    def at(y, q, k):
        a = TAU * k / n
        bark = noise.noise(V((math.cos(a) * 3, y * 2, math.sin(a) * 3)) + seed) * 0.11 + (0.035 if k % 3 else -0.02) * fine
        root = max(0.0, math.sin(a * 3 + 1.0)) ** 2 * 0.22 * max(0.0, 1 - max(y, 0) / 0.14)
        return V((math.cos(a) * 0.27 * (q + bark + root), y, math.sin(a) * 0.27 * (q + bark + root)))

    rings = [[at(y, q, k) for k in range(n)] for y, q in levels]
    skin(b, rings, "beam", lambda i, k, p: (p.x, 0.2 if i == len(levels) - 1 else 0, p.z), tone=0.3, grime=lambda i, k: 0.62 if k % 3 == 0 else 1.0)
    top = rings[-1]
    cen = V((0.02, 0.492, -0.015))
    shells = [1.0, 0.86, 0.55, 0.2] if fine else [1.0]
    disc_ = [[cen.lerp(p, q) + V((0, noise.noise(p * 14 * q) * 0.006 - 0.008 * (1 - q), 0)) if q < 1 else p for p in top] for q in shells]
    shade = (0.55, 1.0, 0.82, 0.95)
    for i in range(len(shells) - 1):
        for k in range(n):
            j = (k + 1) % n
            quad(b, [disc_[i][k], disc_[i][j], disc_[i + 1][j], disc_[i + 1][k]], "plank", tone=0.42 + 0.07 * (i % 2),
                 grime=[shade[i], shade[i], shade[i + 1], shade[i + 1]], want=(0, 1, 0))
    for k in range(n):
        quad(b, [disc_[-1][k], disc_[-1][(k + 1) % n], cen - V((0, 0.008, 0))], "plank", tone=0.35, grime=0.7, want=(0, 1, 0))
    if fine:  # old cuts in the top
        for i in range(16):
            rnd = R("cut", i)
            p = V((rnd.uniform(-0.17, 0.17), 0.5, rnd.uniform(-0.17, 0.17)))
            d = V((math.cos(rnd.uniform(-0.5, 0.5)), 0, rnd.uniform(-0.45, 0.45))) * rnd.uniform(0.03, 0.08)
            side = V((-d.z, 0, d.x)).normalized() * 0.0035
            quad(b, [p - d, p - side, p + d, p + side], "plank", tone=0.2, grime=0.35, want=(0, 1, 0))
    # the axe, its bit sunk in the block
    tube(b, [(0.015, 0.565, 0.0), (0.09, 0.65, 0.012), (0.22, 0.745, 0.03), (0.35, 0.835, 0.045), (0.45, 0.915, 0.058), (0.485, 0.955, 0.063)],
         [0.019, 0.017, 0.016, 0.017, 0.021, 0.024], 10 if fine else 5, "plank", squash=0.75, tone=0.5)
    head = [(-0.11, 0.462), (-0.02, 0.458), (0.062, 0.475), (0.05, 0.525), (0.055, 0.575), (0.02, 0.615), (-0.028, 0.585), (-0.05, 0.55), (-0.105, 0.54),
            (-0.118, 0.50)]
    thick = lambda y: 0.003 + 0.022 * min(max((y - 0.47) / 0.09, 0), 1)
    for s in (-1, 1):
        quad(b, [(x, y, s * thick(y)) for x, y in head], "iron", tone=0.55, want=(0, 0, s))
    for i in range(len(head)):
        (x0, y0), (x1, y1) = head[i], head[(i + 1) % len(head)]
        quad(b, [(x0, y0, -thick(y0)), (x1, y1, -thick(y1)), (x1, y1, thick(y1)), (x0, y0, thick(y0))], "iron", tone=0.75 if y0 < 0.48 else 0.45,
             want=(y1 - y0, x0 - x1, 0) if (y0 + y1) else (0, 1, 0))
    rnd = R("chips")
    for i in range(9 if fine else 4):
        a = i * TAU / 9 + rnd.uniform(-0.25, 0.25)
        d = rnd.uniform(0.5, 0.78)
        span = math.pi / 2 if rnd.random() < 0.65 else math.pi
        yaw = rnd.uniform(0, TAU)
        r = 0.105
        roll_ = rnd.choice((0.0, math.pi / 2, math.pi))
        # lying on a riven face
        lift = 0.004 if roll_ == 0 and span <= math.pi else (r if roll_ == math.pi else r * 0.6)
        split_wood(b, (math.cos(a) * d, lift, math.sin(a) * d), (math.sin(yaw), 0, math.cos(yaw)), r, rnd.uniform(0.34, 0.42),
                   0.0 if True else roll_, span, key=i) if fine else bar(b, (math.cos(a) * d - 0.18 * math.sin(yaw), 0.05, math.sin(a) * d - 0.18 * math.cos(yaw)),
                   (math.cos(a) * d + 0.18 * math.sin(yaw), 0.05, math.sin(a) * d + 0.18 * math.cos(yaw)), 0.12, 0.09, "beam", 0.0, tone=0.4)
    if fine:
        for i in range(60):
            rnd = R("sliver", i)
            a, q = rnd.uniform(0, TAU), rnd.uniform(0.3, 0.75)
            p = V((math.cos(a) * q, 0.004 + rnd.uniform(0, 0.008), math.sin(a) * q))
            d = V((rnd.uniform(-1, 1), 0, rnd.uniform(-1, 1))).normalized() * rnd.uniform(0.02, 0.07)
            side = V((-d.z, 0, d.x)).normalized() * rnd.uniform(0.006, 0.014)
            quad(b, [p - d, p - side, p + d, p + side], "plank", tone=rnd.uniform(0.4, 0.9), want=(0, 1, 0))
    b.col_box(-0.27, 0.27, 0, 0.5, -0.27, 0.27)


def trough(b):
    fine = b.lod == 0
    # the section, round the outside then back through the hollow (z, y)
    outline = [(-0.25, 0.525), (-0.305, 0.50), (-0.325, 0.36), (-0.265, 0.21), (-0.16, 0.125), (0.0, 0.10), (0.16, 0.125), (0.265, 0.21), (0.325, 0.36),
               (0.305, 0.50), (0.25, 0.525), (0.215, 0.50), (0.19, 0.36), (0.12, 0.285), (0.0, 0.262), (-0.12, 0.285), (-0.19, 0.36), (-0.215, 0.50)]
    if not fine:
        outline = [outline[i] for i in (1, 3, 5, 7, 9, 11, 14, 17)]
    m = len(outline)
    area = sum(outline[i][0] * outline[(i + 1) % m][1] - outline[(i + 1) % m][0] * outline[i][1] for i in range(m))
    way = 1 if area > 0 else -1
    norm = []
    for k in range(m):
        dz, dy = outline[(k + 1) % m][0] - outline[k - 1][0], outline[(k + 1) % m][1] - outline[k - 1][1]
        norm.append(V((0, -dz * way, dy * way)).normalized())
    n = 12 if fine else 2

    def at(i, k):
        x = -0.99 + 1.98 * i / n
        z, y = outline[k]
        rough = noise.noise(V((x * 3.1, k * 0.7, 4.0))) * (0.02 if k < 11 else 0.006) if fine else 0
        return V((x, y + 0.02 + rough * 0.5 - 0.008 * math.sin(math.pi * i / n), z * (1 + rough * 2)))

    rings = [[at(i, k) for k in range(m)] for i in range(n + 1)]
    wet = lambda i, k: 0.55 if k >= (11 if fine else 5) else (0.75 if fine and 3 <= k <= 7 else 1.0)
    skin(b, rings, "beam", lambda i, k, p: norm[k], tone=0.5, grime=wet, moss=0.07, uv=None)
    # the ends: solid blocks left when it was hollowed, sawn across
    block_ = [(-0.305, 0.50), (-0.325, 0.36), (-0.265, 0.21), (-0.16, 0.125), (0.0, 0.10), (0.16, 0.125), (0.265, 0.21), (0.325, 0.36), (0.305, 0.50), (0.25, 0.53),
              (-0.25, 0.53)]
    for s in (-1, 1):
        inner = [V((s * 0.93, y + 0.022, z * 1.015)) for z, y in block_]
        outer = [V((s * 1.075, y + 0.022 + (0.0 if y < 0.4 else -0.006), z * 0.985)) for z, y in block_]
        for k in range(len(block_)):
            j = (k + 1) % len(block_)
            z, y = block_[k]
            quad(b, [inner[k], inner[j], outer[j], outer[k]], "beam", tone=0.45, want=(0, y - 0.33, z), moss=0.05)
        cen = V((s * 1.077, 0.33, 0))
        mid = [cen.lerp(p, 0.55) + V((s * 0.002, 0, 0)) for p in outer]
        for k in range(len(block_)):
            j = (k + 1) % len(block_)
            quad(b, [outer[k], outer[j], mid[j], mid[k]], "plank", tone=0.35, grime=[0.6, 0.6, 1.0, 1.0], want=(s, 0, 0))
            quad(b, [mid[k], mid[j], cen], "plank", tone=0.3, grime=[1.0, 1.0, 0.6], want=(s, 0, 0))
        quad(b, inner, "beam", tone=0.3, grime=0.55, want=(-s, 0, 0))
    quad(b, [(-0.93, 0.455, -0.205), (-0.93, 0.455, 0.205), (0.93, 0.455, 0.205), (0.93, 0.455, -0.205)], "painted",
         uv=[in_rect(WATER, 0, 0), in_rect(WATER, 0, 1), in_rect(WATER, 1, 1), in_rect(WATER, 1, 0)], tone=0.4, grime=0.9, want=(0, 1, 0))
    for x in (-0.65, 0.65):
        bar(b, (x, 0.06, -0.38), (x + 0.03, 0.06, 0.38), 0.18, 0.15, "beam", 0.03 if fine else 0.0, segs=3 if fine else 1, adze=0.006 if fine else 0,
            tone=0.3, moss=0.0) if False else bar(b, (x, 0.055, -0.38), (x + 0.03, 0.055, 0.38), 0.18, 0.15, "beam", 0.03 if fine else 0.0,
                                               segs=3 if fine else 1, adze=0.006 if fine else 0, tone=0.3)
    b.col_box(-1.075, 1.075, 0, 0.56, -0.33, 0.33)


# ------------------------------------------------------------------ benches and table


def bench_kit(b):
    lod, b.lod = b.lod, min(b.lod, 1)
    bits.bench(b, 0, 0, 1.6)
    b.lod = lod
    b.col_box(-0.8, 0.8, 0, 0.5, -0.16, 0.16)


def table(b):
    fine = b.lod == 0
    top = 0.782
    z = -0.42
    for i, part in enumerate((0.29, 0.31, 0.24) if fine else (0.84,)):
        rnd = R("tboard", i)
        bar(b, (-0.95 - rnd.uniform(0, 0.04), top - 0.028, z + part / 2), (0.95 + rnd.uniform(0, 0.04), top - 0.028, z + part / 2), part - (0.006 if fine else 0),
            0.056, "plank", 0.01 if fine else 0.0, segs=12 if fine else 1, adze=0.002 if fine else 0, tone=rnd.uniform(0.32, 0.55))
        z += part
    for x in (-0.7, 0.7):
        bar(b, (x, 0.69, -0.36), (x, 0.69, 0.36), 0.1, 0.07, "beam", 0.014 if fine else 0, segs=2, tone=0.35)
        for s in (-1, 1):
            bar(b, (x * 1.02, 0.70, s * 0.2), (x * 1.1, -0.03, s * 0.35), 0.075, 0.07, "beam", 0.016 if fine else 0, up=(1, 0, 0),
                segs=3 if fine else 1, adze=0.005 if fine else 0, ends=(False, False), tone=0.32)
        if fine:
            bar(b, (x * 1.065, 0.27, -0.29), (x * 1.065, 0.27, 0.29), 0.06, 0.07, "beam", 0.01, tone=0.35)
            for s in (-1, 1):
                tube(b, [(x, top - 0.02, s * 0.12), (x, top + 0.002, s * 0.12)], [0.014, 0.012], 8, "beam", tone=0.2, caps=(False, True))
    if b.lod < 2:
        bar(b, (-0.8, 0.27, 0), (0.8, 0.27, 0), 0.055, 0.09, "beam", 0.012 if fine else 0, segs=4 if fine else 1, tone=0.35)
    lod, b.lod = b.lod, min(b.lod, 1)
    for s in (-1, 1):
        bits.bench(b, 0.02 * s, s * 0.72, 1.75)
    b.lod = lod
    b.col_box(-0.975, 0.975, 0, 0.8, -0.43, 0.43)
    for s in (-1, 1):
        b.col_box(-0.875, 0.875, 0, 0.5, s * 0.72 - 0.15, s * 0.72 + 0.15)
    if b.lod:
        lathe(b, (0.08, top, -0.02), [(0.07, 0), (0.1, 0.1), (0.04, 0.22), (0.05, 0.28)], 6, "pot", tone=0.5)
        return
    for i, (x, z) in enumerate(((-0.62, -0.22), (-0.18, 0.26), (0.35, -0.25), (0.70, 0.18))):
        pot_(b, x, top, z, 70 * i + 30, 1.0, "mug")
    pot_(b, 0.08, top, -0.04, 200, 1.05, "jug")
    tavern.trencher(b, -0.42, top, 0.03, 10)
    blob(b, (-0.43, top + 0.062, 0.02), 0.09, 0.052, 0.082, "food", 16, 9, 0.06, flat=0.6, patch="crust", power=0.85, freq=16)
    tavern.trencher(b, 0.45, top, 0.12, -14, square=True)
    tavern.cheese(b, 0.47, top + 0.023, 0.12, 40, 0.065, 0.05, 1.7)
    knife_(b, 0.3, top, 0.2, 0.3)
    pot_(b, -0.75, top, 0.2, 0, 0.85, "bowl")
    apple(b, 0.55, top, -0.1)
    apple(b, 0.63, top, -0.04, 0.035)


# ------------------------------------------------------------------ hay, straw and muck


def wisps(b, count, where, length=0.14, width=0.006, tone=(0.2, 0.9), key="w"):
    """Loose stalks, one face each. where(rnd) -> (root, way out, way they hang)."""
    for i in range(count):
        rnd = R(key, i)
        p, out, hang = where(rnd)
        d = (V(hang) + V((rnd.uniform(-0.5, 0.5), rnd.uniform(-0.4, 0.4), rnd.uniform(-0.5, 0.5)))).normalized()
        d = (d + V(out) * rnd.uniform(0.15, 0.6)).normalized() * length * rnd.uniform(0.5, 1.4)
        side = d.cross(V(out))
        if side.length < 1e-6:
            side = d.orthogonal()
        side.normalize()
        quad(b, [p - side * width, p + side * width, p + d], "straw", tone=rnd.uniform(*tone), grime=rnd.uniform(0.75, 1.0), want=out)


def haystack(b):
    prof = [(1.34, -0.1), (1.48, 0.06), (1.52, 0.24), (1.38, 0.46), (1.37, 0.8), (1.22, 1.05), (1.10, 1.25), (1.08, 1.5), (0.90, 1.8), (0.76, 2.1), (0.70, 2.3),
            (0.50, 2.62), (0.34, 2.86), (0.14, 3.14), (0.05, 3.2)]
    if b.lod:
        prof = [(1.36, -0.1), (1.50, 0.25), (1.15, 1.25), (0.68, 2.25), (0.12, 3.18)] if b.lod == 1 else [(1.42, -0.1), (1.45, 0.35), (0.72, 2.2), (0.12, 3.18)]

    def radius(y):
        for (r0, h0), (r1, h1) in zip(prof, prof[1:]):
            if y <= h1:
                return r0 + (r1 - r0) * min(max((y - h0) / max(h1 - h0, 1e-5), 0), 1)
        return prof[-1][0]

    if b.lod:
        n = 11 if b.lod == 1 else 7
        rings = [loop((0, y, 0), r, n) for r, y in prof]
        skin(b, rings, "straw", lambda i, k, p: (p.x, 0.4, p.z), tone=0.3, grime=0.85)
        quad(b, rings[-1], "straw", tone=0.3, want=(0, 1, 0))
        tube(b, [(0, 3.0, 0), (0.03, 3.42, 0.01)], [0.06, 0.04], 4 if b.lod == 1 else 3, "beam", tone=0.3, caps=(False, True))
    else:
        n, rows = 36, 30
        rings, under = [], {}
        for i in range(rows + 1):
            y = -0.1 + 3.3 * i / rows
            ring = []
            for k in range(n):
                a = TAU * k / n
                c, s = math.cos(a), math.sin(a)
                r = radius(y)
                nz = noise.noise(V((c * 2.2, y * 1.7, s * 2.2))) * 0.11 + noise.noise(V((c * 6, y * 5, s * 6))) * 0.05
                # forkfuls settle in layers, each overhanging the next
                layer = (y * 3.3 + noise.noise(V((c * 1.3, 3.0, s * 1.3))) * 1.4) % 1.0
                q = r * (1 + nz) + (0.085 * (1 - layer) ** 2 - 0.035) * min(r * 1.4, 1.0)
                under[(i, k)] = 0.55 + 0.45 * min(layer * 2.5, 1.0)
                ring.append(V((c * q, y, s * q)))
            rings.append(ring)
        skin(b, rings, "straw", lambda i, k, p: (p.x, 0.35, p.z), tone=lambda i, k: 0.3 + noise.noise(V((i * 0.31, k * 0.29, 0.5))) * 0.35,
             grime=lambda i, k: under[(i, k)])
        quad(b, rings[-1], "straw", tone=0.3, want=(0, 1, 0))

        def on(rnd):
            i, k = rnd.randrange(2, rows), rnd.randrange(n)
            p = rings[i][k].lerp(rings[i][(k + 1) % n], rnd.random()).lerp(rings[i - 1][k], rnd.random() * 0.6)
            out = V((p.x, 0.3, p.z)).normalized()
            return p + out * 0.008, out, (0, -1, 0)

        wisps(b, 1500, on, 0.2, 0.0065, (0.15, 0.85), "hay")

        def foot(rnd):
            a, q = rnd.uniform(0, TAU), rnd.uniform(1.42, 1.85)
            return V((math.cos(a) * q, rnd.uniform(0.008, 0.03), math.sin(a) * q)), V((0, 1, 0)), (math.cos(a) * 0.3, 0, math.sin(a) * 0.3)

        wisps(b, 260, foot, 0.17, 0.005, (0.2, 0.8), "hayfoot")
        pole(b, [(0, 2.9, 0), (0.02, 3.18, 0.0), (0.035, 3.42, 0.01)], 0.05, 10, tone=0.35, caps=(False, True))
        # a straw rope round the neck, and two thrown over with stones to hold the top
        for y, r in ((2.66, radius(2.66) * 1.06), (2.74, radius(2.74) * 1.04)):
            tube(b, [p + V((0, math.sin(k * 1.7) * 0.012, 0)) for k, p in enumerate(loop((0, y, 0), r, 24) + [V((r, y, 0))])], 0.02, 6, "straw", tone=0.15,
                 caps=(False, False))
        for a in (0.5, 0.5 + math.pi):
            pts = [(math.cos(a) * (radius(y) + 0.07), y, math.sin(a) * (radius(y) + 0.07)) for y in (2.68, 2.4, 2.1, 1.8, 1.55, 1.38)]
            tube(b, pts, 0.014, 6, "straw", tone=0.15, caps=(False, True))
            e = V(pts[-1])
            blob(b, e - V((0, 0.07, 0)), 0.085, 0.075, 0.085, "rubble", 10, 7, 0.22, freq=12, tone=0.4)
    b.col_box(-1.3, 1.3, 0, 1.8, -0.7, 0.7)
    b.col_box(-0.7, 0.7, 0, 1.8, -1.3, 1.3)


def heap(b, c, rx, ry, rz, mat, n, m, rough, tone, grime, seed=0.0, flat=0.8):
    """A lumpy mound with its foot at c.y."""
    c = V(c)
    rings = []
    for i in range(m + 1):
        e = -0.25 + (math.pi / 2 + 0.25) * i / m
        ring = []
        for k in range(n):
            a = TAU * k / n
            d = V((math.cos(a) * math.cos(e), math.sin(e), math.sin(a) * math.cos(e)))
            q = 1 + noise.noise(d * 2.3 + V((seed, 0, 0))) * rough + noise.noise(d * 6 + V((0, seed, 0))) * rough * 0.5
            if i == m:
                d, q = V((0, 1, 0)), 1.0
            ring.append(c + V((d.x * rx * q, d.y * ry * q if d.y > 0 else d.y * ry * (1 - flat), d.z * rz * q)))
        rings.append(ring)
    skin(b, rings, mat, lambda i, k, p: (p.x - c.x, (p.y - c.y) * 2 + 0.1, p.z - c.z), tone=lambda i, k: tone + noise.noise(V((i * 0.8, k * 0.7, seed))) * 0.3,
         grime=grime)
    return rings


def hayrack(b):
    fine = b.lod == 0
    for x in (-0.95, 0.95):
        for s, z in ((-1, -0.42), (1, 0.42)):
            bar(b, (x, -0.6, z * 0.8), (x, 1.35, z * 1.15), 0.085, 0.085, "beam", 0.022 if fine else 0.0, up=(0, 0, 1), segs=4 if fine else 1,
                adze=0.008 if fine else 0, ends=(False, True), tone=0.32)
        if fine:
            bar(b, (x, 0.50, -0.42), (x, 0.50, 0.42), 0.06, 0.07, "beam", 0.012, tone=0.3)
    for z in (-0.49, 0.49):
        pole(b, [(-1.1, 1.28, z), (0, 1.262, z), (1.1, 1.27, z)], 0.04, 10 if fine else 4, tone=0.55)
    pole(b, [(-1.05, 0.50, 0), (0, 0.49, 0), (1.05, 0.50, 0)], 0.045, 10 if fine else 4, tone=0.5)
    n = 11 if fine else 4
    for i in range(n):
        x = -0.92 + 1.84 * i / (n - 1)
        for z in (-0.47, 0.47):
            rnd = R("slat", i, z > 0)
            pole(b, [(x, 0.5, 0), (x + rnd.uniform(-0.03, 0.03), 1.33 + rnd.uniform(-0.02, 0.05), z)], 0.017, 6 if fine else 3, tone=rnd.uniform(0.4, 0.7))
    waist = lambda y: min(max((y - 0.45) / 0.85, 0.12), 1.0)
    rings = []
    n2, m2 = (28, 10) if fine else (8, 3)
    for i in range(m2 + 1):
        f = i / m2
        y = 0.62 + 0.9 * f
        dome = math.sqrt(max(1 - max(0.0, (y - 1.2) / 0.34) ** 2, 0.004))
        ring = []
        for k in range(n2):
            a = TAU * k / n2
            c, sn = math.cos(a), math.sin(a)
            q = 1 + noise.noise(V((c * 2.5, y * 4, sn * 2.5))) * 0.22 + noise.noise(V((c * 6, y * 9, sn * 6))) * 0.12
            ring.append(V((c * (0.72 + 0.22 * waist(y)) * dome * q, y + noise.noise(V((c * 4, sn * 4, f))) * 0.07 * f * (i < m2), sn * 0.42 * waist(y) * dome * q)))
        rings.append(ring)
    skin(b, rings, "straw", lambda i, k, p: (p.x, (p.y - 1.0) * 2, p.z), tone=lambda i, k: 0.4 + noise.noise(V((i * 0.6, k * 0.5, 9.0))) * 0.35, grime=0.9)
    if fine:
        def on(rnd):
            i, k = rnd.randrange(1, 11), rnd.randrange(28)
            p = rings[i][k].lerp(rings[i][(k + 1) % 28], rnd.random()).lerp(rings[i - 1][k], rnd.random())
            out = (p - V((0, 1.0, 0))).normalized()
            return p, out, (out.x, -0.4, out.z)

        wisps(b, 420, on, 0.18, 0.006, (0.2, 0.9), "rack")

        def under(rnd):
            x = rnd.uniform(-0.8, 0.8)
            s = rnd.choice((-1, 1))
            y = rnd.uniform(0.62, 1.1)
            return V((x, y, s * (y - 0.5) / 0.83 * 0.44)), V((0, 0, s)), (0, -1, 0)

        wisps(b, 90, under, 0.17, 0.005, (0.2, 0.8), "rackunder")

        def ground(rnd):
            return V((rnd.uniform(-0.7, 0.9), rnd.uniform(0.008, 0.03), rnd.uniform(-0.2, 0.65))), V((0, 1, 0)), (0.3, 0, 0.3)

        wisps(b, 200, ground, 0.17, 0.005, (0.2, 0.8), "spilt")
    b.col_box(-1.075, 1.075, 0, 1.4, -0.5, 0.5)


def skep(b, x, y, key):
    """A bee skep: coils of straw rope bound with bramble, a slot to come and go by."""
    rnd = R("skep", key)
    n = 24 if b.lod == 0 else 8
    s = rnd.uniform(0.94, 1.05)
    shape = [(0.205, 0.0), (0.222, 0.07), (0.218, 0.15), (0.198, 0.23), (0.165, 0.31), (0.11, 0.385), (0.04, 0.425)]
    if b.lod:
        rings = [loop((x, y + h * s, 0), r * s, n) for r, h in (shape[0], shape[2], shape[4], shape[6])]
        skin(b, rings, "straw", lambda i, k, p: (p.x - x, 0.3, p.z), tone=0.3)
        return

    def radius(h):
        for (r0, h0), (r1, h1) in zip(shape, shape[1:]):
            if h <= h1:
                return r0 + (r1 - r0) * (h - h0) / (h1 - h0)
        return shape[-1][0]

    coils = 12
    ch = 0.43 / coils
    for j in range(coils):
        tn = 0.3 + rnd.uniform(-0.1, 0.14)
        rings = [loop((x, y + (j + f) * ch * s, 0), (radius((j + f) * ch) + d) * s, n) for f, d in ((0.0, -0.007), (0.5, 0.004), (1.0, -0.007))]
        skin(b, rings, "straw", lambda i, k, p: (p.x - x, 0.2, p.z), tone=tn, grime=lambda i, k, j=j: (0.4, 0.7 if (k + j) % 3 == 0 else 1.0, 0.4)[i])
    quad(b, loop((x, y + 0.43 * s, 0), radius(0.43) * s - 0.006, n), "straw", tone=0.2, want=(0, 1, 0))
    blob(b, (x, y + 0.43 * s, 0), 0.04, 0.028, 0.04, "straw", 10, 6, 0.15, tone=0.2, freq=30)
    z = 0.224 * s
    mouth = [(x - 0.045, y + 0.012, z + 0.002), (x + 0.045, y + 0.012, z + 0.002), (x + 0.035, y + 0.038, z + 0.004), (x, y + 0.048, z + 0.004),
             (x - 0.035, y + 0.038, z + 0.004)]
    quad(b, mouth, "coal", tone=0.0, grime=0.25, want=(0, 0, 1))


def beehives(b):
    if b.lod == 2:
        tavern.block(b, (-0.9, 0.45, -0.28), (0.9, 0.57, 0.28), "plank", 0.0, tone=0.4)
        for x in (-0.52, 0.02, 0.55):
            tube(b, [(x, 0.57, 0), (x, 0.99, 0)], [0.22, 0.04], 3, "straw", tone=0.2, caps=(False, False))
        for lift, way in ((0.02, 1), (-0.02, -1)):
            quad(b, [(-1.02, 1.6 + lift, -0.45), (1.02, 1.6 + lift, -0.45), (1.02, 1.24 + lift, 0.48), (-1.02, 1.24 + lift, 0.48)], "thatch",
                 tone=0.45, want=(0, way, way * 0.4))
        return
    fine = b.lod == 0
    for i in range(3 if fine else 1):
        w = 0.56 / (3 if fine else 1)
        z = -0.28 + w * (i + 0.5)
        bar(b, (-0.92, 0.548, z), (0.92, 0.55, z), w - 0.008 * fine, 0.05, "plank", 0.008 if fine else 0.0, segs=8 if fine else 1,
            adze=0.002 if fine else 0, tone=R("hb", i).uniform(0.3, 0.55))
    for x in (-0.82, 0.82):
        for z in (-0.27, 0.27):
            bar(b, (x, -0.5, z), (x, 1.45 if z < 0 else 1.22, z), 0.075, 0.075, "beam", 0.018 if fine else 0.0, up=(0, 0, 1), segs=4 if fine else 1,
                adze=0.006 if fine else 0, ends=(False, True), tone=0.3)
        bar(b, (x, 0.49, -0.3), (x, 0.49, 0.3), 0.06, 0.07, "beam", 0.01 if fine else 0.0, tone=0.3)
    for i, x in enumerate((-0.52, 0.02, 0.55)):
        skep(b, x, 0.574, i)
    # a little roof of thatch
    a, c = V((0, 1.55, -0.45)), V((0, 1.20, 0.48))
    n = 16 if fine else 2
    rings = []
    for i in range(n + 1):
        x = -1.02 + 2.04 * i / n
        sag = -0.02 * math.sin(math.pi * i / n)
        rag = noise.noise(V((i * 0.9, 1.0, 0))) * 0.05 if fine else 0
        jag = noise.noise(V((i * 2.3, 4.0, 0))) * 0.022 if fine else 0
        rings.append([p + V((x, sag, 0)) for p in (
            a, a + V((0, 0.10 + jag, 0.03)), a.lerp(c, 0.33) + V((0, 0.17 + jag, 0)), a.lerp(c, 0.66) + V((0, 0.17 - jag, 0)),
            c + V((0, 0.10 + rag * 0.4, rag - 0.01)), c + V((0, 0.015 + rag * 0.4, rag + 0.015)), c + V((0, -0.03 + rag * 0.4, rag - 0.02)),
            a.lerp(c, 0.5) + V((0, 0.0, 0)))])
    skin(b, rings, "thatch", lambda i, k, p: p - V((p.x, 1.42, 0.0)), tone=0.6, moss=0.04, smooth=False,
         uv=lambda i, k: ((-1.02 + 2.04 * i / n) / 1.1, (0, 0.1, 0.45, 0.8, 1.12, 1.2, 1.26, 1.6, 2.2)[k] / 1.1),
         grime=lambda i, k: 0.5 if k >= 6 else 1.0)
    for i, way in ((0, -1), (n, 1)):
        quad(b, rings[i], "thatch", tone=0.35, grime=0.75, want=(way, 0, 0))
    if fine:
        def eave(rnd):
            front = rnd.random() < 0.7
            p = (c if front else a) + V((rnd.uniform(-1, 1), rnd.uniform(0.0, 0.05), 0.0 if front else 0.0))
            out = V((0, 0.5, 1 if front else -1)).normalized()
            return p, out, (0, -0.7, 0.5 if front else -0.5)

        for i in range(260):
            rnd = R("hstraw", i)
            p, out, hang = eave(rnd)
            d = (V(hang) + V((rnd.uniform(-0.3, 0.3), rnd.uniform(-0.2, 0.2), 0))).normalized() * rnd.uniform(0.03, 0.12)
            quad(b, [p - V((0.006, 0, 0)), p + V((0.006, 0, 0)), p + d], "thatch", tone=rnd.uniform(0.3, 0.8), want=out)
    b.col_box(-0.875, 0.875, 0, 1.2, -0.31, 0.31)


def midden(b):
    """A dung heap: a wet dark core, clods forked onto it, mats of rotting straw, dry litter on top, boards
    holding the back of it and a wooden fork left standing."""
    fine = b.lod == 0
    back = -0.9  # the boards

    def top(x, z):
        d = (x / 1.18) ** 2 + (z / 0.98) ** 2
        lumpy = 1 + noise.noise(V((x * 2.6, z * 2.6, 7.0))) * 0.45 + noise.noise(V((x * 6, z * 6, 3.0))) * 0.2
        return max(0.0, 1 - d) ** 0.62 * (0.40 + 0.12 * noise.noise(V((x * 1.3, z * 1.3, 1.0)))) * lumpy

    n, m = (28, 7) if fine else ((10, 3) if b.lod == 1 else (6, 1))
    rings = []
    for i in range(m + 1):
        q = 1 - i / m
        ring = []
        for k in range(n):
            a = TAU * k / n
            edge = 1 + noise.noise(V((math.cos(a) * 2.5, math.sin(a) * 2.5, 9.0))) * 0.22
            x, z = math.cos(a) * 1.18 * q * edge, math.sin(a) * 0.98 * q * edge
            x = max(x, back)
            ring.append(V((x, max(top(x / edge, z / edge), 0.0) + (0.012 if i else -0.03), z)))
        rings.append(ring)
    skin(b, rings, "daub", lambda i, k, p: (p.x * 0.4, 1, p.z * 0.4), tone=0.0, smooth=not fine,
         grime=lambda i, k: 0.05 + 0.12 * noise.noise(V((i * 0.9, k * 0.7, 2.0))))
    b.col_box(-0.95, 0.95, 0, 0.5, -0.8, 0.8)
    if not fine:
        for y in (0.08,) if b.lod == 1 else ():
            bar(b, (back - 0.04, y + 0.07, -0.72), (back - 0.04, y + 0.07, 0.72), 0.04, 0.24, "boards", 0.0, tone=0.35)
        return

    def spot(rnd, lo=0.0, hi=0.97):
        while True:
            a, q = rnd.uniform(0, TAU), math.sqrt(rnd.uniform(lo, hi))
            x, z = math.cos(a) * 1.18 * q, math.sin(a) * 0.98 * q
            if x > back + 0.05:
                return V((x, top(x, z), z))

    # clods: small, ragged and many, black and wet low down, browner above, straw stuck through them
    for i in range(160):
        rnd = R("clod", i)
        p = spot(rnd)
        q = rnd.uniform(0.025, 0.062) * (1.15 - 0.3 * p.y)
        dry = min(p.y / 0.4, 1.0)
        blob(b, p + V((0, q * 0.05, 0)), q * rnd.uniform(1.0, 1.8), q * rnd.uniform(0.4, 0.65), q, "thatch" if i % 3 == 0 else "daub", 6, 3, 0.55,
             tone=rnd.uniform(0.0, 0.06) + dry * 0.05, grime=rnd.uniform(0.0, 0.14) + dry * 0.22, freq=38, yaw=rnd.uniform(0, TAU))
    # mats of straw pressed into it, in layers, their edges ragged
    for i in range(40):
        rnd = R("mat", i)
        p = spot(rnd, 0.0, 0.85) if i < 30 else spot(rnd, 0.75, 1.0)
        yaw = rnd.uniform(0, TAU)
        u, v = V((math.cos(yaw), 0, math.sin(yaw))), V((-math.sin(yaw), 0, math.cos(yaw)))
        lu, lv = rnd.uniform(0.16, 0.32), rnd.uniform(0.09, 0.17)
        lift = rnd.uniform(0.02, 0.055)
        grid = []
        for a in range(5):
            row = []
            for e in range(4):
                q = p + u * (a / 4 - 0.5) * lu * 2 * (1 + noise.noise(V((a * 1.7, e * 2.3, i))) * 0.5) + v * (e / 3 - 0.5) * lv * 2 * (1 + noise.noise(V((e * 1.9, a, i + 3))) * 0.7)
                q.x = max(q.x, back + 0.02)
                q.y = max(top(q.x, q.z), 0.0) + lift - (0.03 if e in (0, 3) or a in (0, 4) else 0.0)
                row.append(q)
            grid.append(row)
        dry = min(p.y / 0.35, 1.0)
        for a in range(4):
            for e in range(3):
                pts = [grid[a][e], grid[a + 1][e], grid[a + 1][e + 1], grid[a][e + 1]]
                for tri in ((pts[0], pts[1], pts[2]), (pts[0], pts[2], pts[3])):
                    quad(b, list(tri), "thatch", uv=[((q - p).dot(v) / 0.7 + i * 0.13, (q - p).dot(u) / 0.7) for q in tri],
                         tone=0.2 + dry * 0.45 + rnd.uniform(-0.1, 0.1), grime=0.4 + dry * 0.5, want=(0, 1, 0))

    def straws(count, key, lo, hi, tone, grime, length, lift):
        for i in range(count):
            rnd = R(key, i)
            p = spot(rnd, lo, hi) + V((0, rnd.uniform(*lift), 0))
            d = V((rnd.uniform(-1, 1), 0, rnd.uniform(-1, 1))).normalized()
            e = p + d * length * rnd.uniform(0.5, 1.4)
            e.x = max(e.x, back + 0.02)
            e.y = max(top(e.x, e.z), 0.0) + rnd.uniform(*lift)
            side = V((-d.z, 0, d.x)) * 0.0045
            mid = (p + e) / 2 + V((0, 0.015, 0))
            quad(b, [p - side, mid - side, mid + side, p + side], "straw", tone=rnd.uniform(*tone), grime=grime, want=(0, 1, 0))
            quad(b, [mid - side, e, mid + side], "straw", tone=rnd.uniform(*tone), grime=grime, want=(0, 1, 0))

    straws(290, "rot", 0.15, 1.15, (0.0, 0.35), 0.55, 0.13, (0.012, 0.05))
    straws(300, "dry", 0.0, 0.55, (0.55, 1.0), 1.0, 0.15, (0.045, 0.09))
    straws(120, "litter", 0.95, 1.45, (0.35, 0.85), 0.8, 0.14, (0.008, 0.02))
    # the boards that hold the back of it, on two stakes
    for y, t in ((0.085, 0.24), (0.245, 0.34)):
        bar(b, (back - 0.045, y, -0.74 + y * 0.1), (back - 0.05, y + 0.012, 0.76), 0.04, 0.15, "boards", 0.008, up=(0, 1, 0), segs=5,
            adze=0.004, tone=t, grime=0.7)
    for z in (-0.55, 0.58):
        bar(b, (back - 0.105, -0.15, z), (back - 0.085, 0.46, z + 0.01), 0.075, 0.07, "beam", 0.018, up=(0, 0, 1), segs=3, adze=0.006, tone=0.25)
    # a wooden fork left standing in it
    grip, head, tip = V((0.92, 1.28, 0.46)), V((0.55, 0.52, 0.22)), V((0.38, 0.17, 0.11))
    pole(b, [head, head.lerp(grip, 0.5), grip], 0.019, 9, tone=0.55, mat="plank")
    across = (grip - head).cross(V((0, 1, 0))).normalized()
    bar(b, head - across * 0.1, head + across * 0.1, 0.04, 0.035, "beam", 0.008, tone=0.45)
    for s in (-1, 0, 1):
        a0 = head + across * s * 0.085
        e = tip + across * s * 0.13
        tube(b, [a0, a0.lerp(e, 0.55) + V((0, 0.035, 0)), e], [0.014, 0.012, 0.006], 7, "beam", tone=0.45)


# ------------------------------------------------------------------ washing, light and practice


def laundry(b):
    fine = b.lod == 0
    for i, x in enumerate((-2.0, 2.0)):
        lean = -0.05 if x < 0 else 0.06
        pole(b, [(x, -0.6, 0), (x + lean * 0.4, 0.9, 0), (x + lean, 2.08, 0.01)], 0.052, 10 if fine else (4 if b.lod == 1 else 3), tone=0.35, caps=(False, True))
        if fine:
            pole(b, [(x + lean * 0.9, 1.86, 0.01), (x + lean - (0.14 if x < 0 else -0.14), 2.06, 0.02)], 0.026, 8, tone=0.35)
        b.col_box(x - 0.07, x + 0.07, 0, 2.0, -0.07, 0.07)

    def line(x):
        return V((x, 1.95 - 0.22 * math.sin(math.pi * min(max((x + 2.0) / 4.0, 0), 1)), 0))

    if b.lod < 2:
        n = 24 if fine else 6
        tube(b, [line(-2.03 + 4.06 * i / n) for i in range(n + 1)], 0.008, 5 if fine else 3, "straw", tone=0.2, caps=(False, False))
        if fine:
            for x in (-2.0, 2.0):
                lashing(b, (x + (-0.05 if x < 0 else 0.06), 1.95, 0.008), (0, 1, 0), 0.06, 3)

    def hang(x0, x1, drop, key, tone, mat="linen", rect=None, waist=False, back=0.0):
        nu, nv = (14, 10) if fine else ((3, 3) if b.lod == 1 else (1, 1))
        rnd = R("wash", key)
        phase = rnd.uniform(0, TAU)
        def fall(length, rows, lift, seed):
            grid = []
            for i in range(nu + 1):
                u = i / nu
                col_ = []
                for j in range(rows + 1):
                    w = j / rows * length / drop
                    x = x0 + (x1 - x0) * u
                    p = line(x)
                    pinch = 1 - (0.12 * math.sin(math.pi * w) if waist else 0)
                    x = (x0 + x1) / 2 + (x - (x0 + x1) / 2) * pinch * (1 + 0.07 * w)
                    fold = math.sin(u * 4.6 * math.pi + seed + w * 1.3) * 0.042 * min(0.1 + w * 1.4, 1) + noise.noise(V((u * 4, w * 4, seed))) * 0.03 * w
                    sag = 0.012 * math.sin(math.pi * u) * max(1 - w * 2.2, 0)
                    d = drop * w * (1 + 0.035 * math.sin(u * 7 + seed) + noise.noise(V((u * 9, 2.0, seed))) * 0.04)
                    col_.append(V((x, p.y + 0.007 - d - sag, fold + 0.07 * w * w * (1 if lift > 0 else -1) + lift * (1 if j else 0.4))))
                grid.append(col_)
            return grid

        drape(b, fall(drop, nv, 0.011, phase), lambda i, j: (mat, rect, tone), 0.006, ao=0.85)
        if fine and back:
            drape(b, fall(back, 4, -0.014, phase + 0.4), lambda i, j: (mat, rect, tone - 0.04), 0.006, ao=0.75)
        if fine:
            for x in (x0 + 0.06, x1 - 0.06):
                p = line(x)
                sag = 0.012 * math.sin(math.pi * (x - x0) / (x1 - x0))
                for s in (-1, 1):  # a split wooden peg
                    bar(b, p + V((0, -0.055 - sag, s * 0.02)), p + V((s * 0.003, 0.045 - sag, s * 0.008)), 0.018, 0.012, "plank", 0.003, up=(0, 0, 1), tone=0.45)

    if b.lod == 2:
        for x0, x1, drop in ((-1.82, -0.72, 1.18), (-0.48, 0.10, 0.78), (0.34, 1.02, 0.72)):
            p, q = line(x0), line(x1)
            drape(b, [[p + V((0, -drop, 0.06)), p], [q + V((0, -drop, 0.06)), q]], lambda i, j: ("linen", None, 0.7), 0.01)
        return
    hang(-1.82, -0.72, 1.18, "sheet", 0.72, back=0.42)
    hang(-0.48, 0.10, 0.78, "shirt", 0.55, waist=True, back=0.14)
    for side, x0 in ((-1, -0.48), (1, 0.10)):
        p = line(x0)
        grid = []
        for i in range(4 if fine else 2):
            f = i / (3 if fine else 1)
            grid.append([p + V((side * 0.15 * f, -0.02 - 0.62 * f, 0.028 + 0.04 * f + math.sin(i * 2) * 0.012)),
                         p + V((-side * 0.02 + side * 0.07 * f, -0.2 - 0.46 * f, 0.036 + 0.042 * f))])
        drape(b, grid, lambda i, j: ("linen", None, 0.52), 0.006, ao=0.82)
    hang(0.34, 1.02, 0.72, "cloth", 0.5, "painted", MADDER, back=0.22)
    hang(1.22, 1.74, 0.50, "small", 0.8, back=0.3)
    if fine:  # the wash basket left below
        with b.at(1.45, 0, 0.35):
            wicker(b, 0.2, 0.28, 0.24, handles=True)
            folded(b, -0.02, 0.17, 0.0, 0.5, 0.33, 0.27, 0.1, None, "linen", 0.75, 2)
            folded(b, 0.04, 0.26, 0.02, 0.9, 0.26, 0.2, 0.05, WOAD, "painted", 0.7, 1)


LAMP = square(3, 0, 0.04, 0.04, 0.96, 0.96)


def hung(b, cx, y0, y1):
    """The lantern itself: six panes of horn in an iron frame."""
    fine = b.lod == 0

    def panes(sides, r0, r1):
        for k in range(sides):
            a0, a1 = TAU * k / sides, TAU * (k + 1) / sides
            P = lambda a, r, y: V((cx + math.cos(a) * r, y, math.sin(a) * r))
            am = (a0 + a1) / 2
            quad(b, [P(a0, r0, y0), P(a1, r0, y0), P(a1, r1, y1), P(a0, r1, y1)], "painted",
                 uv=[in_rect(LAMP, 0, 0), in_rect(LAMP, 1, 0), in_rect(LAMP, 1, 1), in_rect(LAMP, 0, 1)], glow=1.0, tone=0.5,
                 want=(math.cos(am), 0, math.sin(am)))

    if b.lod == 2:
        panes(4, 0.09, 0.13)
        quad(b, loop((cx, y1, 0), 0.13, 4), "iron", tone=0.3, want=(0, 1, 0))
        return
    if fine:
        for i, y in enumerate((y1 + 0.17, y1 + 0.142, y1 + 0.114)):
            tube(b, loop((cx, y, 0), 0.018, 10, (1, 0, 0) if i % 2 else (0, 0, 1), (0, 1, 0)), 0.0042, 5, "iron", tone=0.4, caps=(False, False))
    sides = 6 if fine else 4
    panes(sides, 0.085, 0.115)
    lathe(b, (cx, 0, 0), [(0.11, y1 - 0.004), (0.155, y1), (0.152, y1 + 0.012), (0.085, y1 + 0.055), (0.03, y1 + 0.095), (0.022, y1 + 0.115), (0.0, y1 + 0.12)],
          sides * 3 if fine else sides, "iron", tone=0.35)
    lathe(b, (cx, 0, 0), [(0.0, y0 - 0.06), (0.02, y0 - 0.055), (0.04, y0 - 0.025), (0.096, y0 - 0.012), (0.096, y0 + 0.006), (0.082, y0 + 0.006)],
          sides * 3 if fine else sides, "iron", tone=0.3)
    if fine:
        for i in range(6):
            a = TAU * i / 6
            d = V((math.cos(a), 0, math.sin(a)))
            tube(b, [V((cx, y0, 0)) + d * 0.089, V((cx, y1, 0)) + d * 0.12], 0.0075, 6, "iron", tone=0.4, caps=(False, False))
        for y, r in ((y0 + 0.008, 0.089), (y0 + 0.125, 0.104), (y1 - 0.008, 0.119)):
            pts = [(cx + math.cos(TAU * i / 6) * r, y, math.sin(TAU * i / 6) * r) for i in range(7)]
            tube(b, pts, 0.0048, 4, "iron", tone=0.4, caps=(False, False))


def lantern(b):
    """On a post, with its arm along +X."""
    fine = b.lod == 0
    b.col_box(-0.07, 0.07, 0, 2.2, -0.07, 0.07)
    if b.lod == 2:
        tube(b, [(0, -0.6, 0), (0, 2.34, 0)], 0.07, 3, "beam", tone=0.3, caps=(False, False))
    else:
        bar(b, (0, -0.6, 0), (0.015, 2.34, 0), 0.12, 0.12, "beam", 0.028 if fine else 0.0, up=(0, 0, 1), segs=8 if fine else 1, adze=0.008 if fine else 0,
            taper=0.82, ends=(False, True), tone=0.35)
        bar(b, (0.0, 2.27, 0), (0.47, 2.33, 0), 0.05, 0.06, "beam", 0.012 if fine else 0.0, tone=0.35)
        if fine:
            bar(b, (0.03, 1.88, 0), (0.29, 2.28, 0), 0.042, 0.042, "beam", 0.01, tone=0.35)
            for y in (2.27, 1.9):
                tube(b, loop((0.012, y, 0), 0.075, 16) + [V((0.087, y, 0))], 0.006, 5, "iron", tone=0.3, caps=(False, False))
            lathe(b, (0.015, 2.34, 0), [(0.06, 0), (0.055, 0.012), (0.02, 0.04), (0, 0.045)], 12, "iron", tone=0.3)
    hung(b, 0.40, 1.88, 2.13)


def wall_lantern(b):
    """The same on an iron bracket, for a house's wall at z = 0. It stands out along +Z."""
    out, y0, y1 = 0.40, 2.03, 2.28
    with b.at(0, 0, 0, -90):
        if b.lod < 2:
            top = y1 + 0.185
            sides = 7 if b.lod == 0 else 3
            bar(b, (0.008, 1.98, 0), (0.008, 2.60, 0), 0.055, 0.016, "iron", 0.004 if b.lod == 0 else 0.0, up=(0, 0, 1), tone=0.35)
            tube(b, [(0, top + 0.02, 0), (0.24, top + 0.025, 0), (out + 0.04, top, 0), (out + 0.075, top + 0.015, 0), (out + 0.07, top + 0.05, 0), (out + 0.04, top + 0.05, 0)][: 6 if b.lod == 0 else 3], 0.0095, sides, "iron", tone=0.38, caps=(False, True))
        if b.lod == 0:
            curl = [(0.012, 2.05), (0.03, 2.16), (0.09, 2.29), (0.18, 2.39), (0.27, 2.445), (0.33, 2.47)]
            tube(b, [(x, y, 0) for x, y in curl], 0.0075, 6, "iron", tone=0.38, caps=(False, False))
            ring = [(0.115 + math.cos(k * 0.62) * 0.052 * (1 - k / 15), 2.215 + math.sin(k * 0.62) * 0.052 * (1 - k / 15), 0) for k in range(12)]
            tube(b, ring, 0.006, 5, "iron", tone=0.38, caps=(False, True))
            for y in (2.02, 2.56):
                lathe(b, (0.014, y, 0), [(0.012, 0), (0.009, 0.006), (0, 0.008)], 8, "iron", axis=(1, 0, 0), tone=0.45)
        hung(b, out, y0, y1)


def shield(b, centre, r, rect, yaw, lean):
    fine = b.lod == 0
    n = 32 if fine else 8
    with Tilt(b, centre, yaw, 0.0, lean):
        front = [V((math.cos(TAU * k / n) * r, math.sin(TAU * k / n) * r, 0.018)) for k in range(n)]
        back = [p - V((0, 0, 0.036)) for p in front]
        for k in range(n):
            j = (k + 1) % n
            quad(b, [back[k], back[j], front[j], front[k]], "boards", tone=0.3, want=V((front[k].x, front[k].y, 0)))
        quad(b, back, "boards", tone=0.35, grime=0.8, want=(0, 0, -1))
        quarter = n // 4
        for q in range(4):
            pts = [V((0, 0, 0.0195))] + [front[(q * quarter + k) % n] + V((0, 0, 0.0015)) for k in range(quarter + 1)]
            if q % 2 == 0:
                quad(b, pts, "painted", uv=[in_rect(rect, 0.5 + p.x / r * 0.45, 0.5 + p.y / r * 0.45) for p in pts], tone=0.6, want=(0, 0, 1))
            else:
                quad(b, pts, "boards", uv=[(p.x / 2, p.y / 2) for p in pts], tone=0.55, want=(0, 0, 1))
        rim = [V((p.x, p.y, 0.006)) for p in front] + [V((front[0].x, front[0].y, 0.006))]
        tube(b, rim, 0.02, 7 if fine else 4, "iron", tone=0.4, caps=(False, False))
        lathe(b, (0, 0, 0.02), [(0.085, 0), (0.082, 0.008), (0.064, 0.012), (0.056, 0.038), (0.03, 0.058), (0, 0.064)], 20 if fine else 6, "iron",
              axis=(0, 0, 1), tone=0.45)
        if fine:
            for k in range(8):
                a = TAU * k / 8 + 0.2
                p = V((math.cos(a) * r * 0.84, math.sin(a) * r * 0.84, 0.022))
                lathe(b, p, [(0.01, 0), (0.007, 0.006), (0, 0.008)], 8, "iron", axis=(0, 0, 1), tone=0.6)


def dummy(b):
    fine = b.lod == 0
    b.col_box(-0.21, 0.21, 0, 1.8, -0.21, 0.21)
    b.col_box(-0.65, 0.65, 1.22, 1.47, -0.1, 0.1)
    if b.lod == 2:
        tube(b, [(0, -0.6, 0), (0, 1.86, 0)], 0.09, 3, "beam", tone=0.3, caps=(False, True))
        lathe(b, (0, 0, 0), [(0.22, 0.75), (0.2, 1.52), (0, 1.56)], 5, "linen", tone=0.1)
        bar(b, (-0.62, 1.39, 0), (0.62, 1.33, 0), 0.08, 0.08, "beam", 0.0, ends=(False, False), tone=0.3)
        quad(b, loop((0.56, 1.2, 0.09), 0.3, 6, (1, 0, 0), (0, 1, 0)), "boards", tone=0.4, want=(0, 0, 1))
        return
    pole(b, [(0, -0.6, 0), (0.01, 0.6, 0), (0.015, 1.76, 0)], 0.09, 12 if fine else 5, tone=0.3, caps=(False, True))
    n = 28 if fine else 8
    body = [(0.11, 0.72), (0.17, 0.745), (0.215, 0.81), (0.228, 0.98), (0.19, 1.11), (0.222, 1.22), (0.24, 1.33), (0.215, 1.46), (0.14, 1.53), (0.095, 1.57)]
    if not fine:
        body = [body[0], body[2], body[4], body[6], body[9]]
    rings = []
    for i, (r, y) in enumerate(body):
        ring = []
        for k in range(n):
            a = TAU * k / n
            nz = noise.noise(V((math.cos(a) * 3, y * 7, math.sin(a) * 3))) * 0.14 + noise.noise(V((math.cos(a) * 7, y * 16, math.sin(a) * 7))) * 0.06
            ring.append(V((0.012 + math.cos(a) * r * (1 + nz), y + nz * 0.05, math.sin(a) * r * (1 + nz) * 0.9)))
        rings.append(ring)
    skin(b, rings, "linen", lambda i, k, p: (p.x - 0.012, 0, p.z), tone=0.1,
         grime=lambda i, k: min(1.0, 0.75 + noise.noise(V((i * 0.7, k * 0.45, 1.0))) * 0.6))
    sack(b, (0.015, 1.56, 0.012), 0.135, 0.33, turn=0.26, key="head")
    bar(b, (-0.62, 1.39, 0.0), (0.62, 1.33, 0), 0.075, 0.075, "beam", 0.018 if fine else 0.0, segs=6 if fine else 1, adze=0.006 if fine else 0, tone=0.35)
    shield(b, (0.56, 1.20, 0.09), 0.30, MADDER, -0.12, -0.04)
    for a in (0, math.pi / 2):
        with b.at(0, 0.0, 0, math.degrees(a + 0.1)):
            y = 0.045 + 0.004 * (a > 0)
            bar(b, (-0.55, y, 0), (0.55, y, 0), 0.13, 0.09, "beam", 0.018 if fine else 0.0, segs=3 if fine else 1, adze=0.006 if fine else 0, tone=0.28)
    if not fine:
        return
    for y, r in ((0.84, 0.236), (0.87, 0.238), (1.11, 0.20), (1.135, 0.205), (1.55, 0.122)):
        tube(b, [(0.012 + r * math.cos(TAU * i / 24), y + 0.012 * math.sin(i * 0.8), r * 0.9 * math.sin(TAU * i / 24)) for i in range(25)],
             0.009, 5, "straw", tone=0.12, caps=(False, False))

    def ends(rnd):
        a = rnd.uniform(0, TAU)
        low = rnd.random() < 0.65
        y = 0.75 if low else 1.545
        out = V((math.cos(a), -0.3 if low else 0.6, math.sin(a)))
        return V((0.012 + math.cos(a) * 0.115, y, math.sin(a) * 0.105)), out.normalized(), (math.cos(a), -1.4 if low else 0.5, math.sin(a))

    wisps(b, 260, ends, 0.15, 0.005, (0.15, 0.9), "dstraw")
    blob(b, (-0.60, 1.39, 0), 0.10, 0.085, 0.085, "linen", 14, 9, 0.12, tone=0.1, freq=14)
    lashing(b, (-0.52, 1.386, 0), (1, 0, 0), 0.062, 4, 0.15)
    bar(b, (-0.08, 0.14, -0.42), (-0.01, 0.55, -0.06), 0.06, 0.06, "beam", 0.012, tone=0.3)
    bar(b, (0.45, 0.14, 0.12), (0.07, 0.55, 0.03), 0.06, 0.06, "beam", 0.012, tone=0.3)


def target(b):
    fine = b.lod == 0
    b.col_box(-0.6, 0.6, 0, 1.6, -0.3, 0.2)
    if b.lod == 2:
        with Tilt(b, (0, 1.08, 0), 0.0, 0.0, -0.14):
            lathe(b, (0, 0, -0.14), [(0.6, 0), (0.6, 0.26), (0, 0.26)], 7, "straw", axis=(0, 0, 1), smooth=False, tone=0.35)
            quad(b, loop((0, 0, 0.125), 0.28, 5, (1, 0, 0), (0, 1, 0)), "painted", uv=[in_rect(MADDER, 0.5, 0.5)] * 5, tone=0.6, want=(0, 0, 1))
        for x in (-0.45, 0.45):
            bar(b, (x * 1.25, -0.05, 0.28), (x * 0.55, 1.55, -0.2), 0.08, 0.07, "beam", 0.0, up=(0, 0, 1), ends=(False, False), tone=0.3)
        return
    n = 36 if fine else 7
    with Tilt(b, (0, 1.08, 0), 0.0, 0.0, -0.14):
        # the back and the thick coiled rim
        lathe(b, (0, 0, 0), [(0.0, -0.15), (0.45, -0.16), (0.54, -0.135), (0.58, -0.10), (0.555, -0.075), (0.60, -0.045), (0.572, -0.015), (0.605, 0.02),
                             (0.57, 0.05), (0.585, 0.085), (0.54, 0.12), (0.50, 0.125)], n, "straw", axis=(0, 0, 1), tone=0.3, rough=0.012)
        rings = [(0.50, 0.40, False), (0.40, 0.31, True), (0.31, 0.22, False), (0.22, 0.125, True), (0.125, 0.06, False), (0.06, 0.0, True)]
        if not fine:
            rings = [(0.50, 0.31, False), (0.31, 0.14, True), (0.14, 0.0, False)]
        for i, (ro, ri, red) in enumerate(rings):
            z = 0.128
            steps = [(ro, z - 0.006), ((ro + ri) / 2, z + 0.009), (ri, z - 0.006)]
            circles = [loop((0, 0, h), max(r, 0.002), n, (1, 0, 0), (0, 1, 0)) for r, h in steps]
            mat = "painted" if red else "linen"
            uv = None
            if red:
                uv = lambda i_, k, c=circles: in_rect(MADDER, 0.5 + c[i_][k % n].x, 0.5 + c[i_][k % n].y)
            skin(b, circles, mat, lambda i_, k, p: (0, 0, 1), tone=0.65 if red else 0.75, grime=lambda i_, k: (0.6, 1.0, 0.6)[i_], uv=uv)
        if fine:
            for j, (x, y, dx, dy) in enumerate(((0.05, 0.09, -0.05, 0.1), (-0.22, -0.05, -0.18, -0.05), (0.3, -0.28, 0.15, -0.1))):
                d = V((dx, dy, 1)).normalized()
                p = V((x, y, 0.09))
                e = p + d * 0.62
                tube(b, [p, e], 0.0065, 7, "plank", tone=0.7)
                tube(b, [e - d * 0.012, e + d * 0.012], 0.0085, 8, "wax", tone=0.4)
                for q in range(3):
                    side = d.orthogonal().normalized()
                    side.rotate(Matrix.Rotation(TAU * q / 3 + j, 3, d))
                    pts = [e - d * 0.015 + side * 0.006, e - d * 0.035 + side * 0.028, e - d * 0.11 + side * 0.03, e - d * 0.135 + side * 0.006]
                    across = d.cross(side).normalized()
                    for s in (-1, 1):
                        quad(b, [pt + across * s * 0.0016 for pt in pts], "linen", tone=0.85, want=across * s)
    for x in (-0.45, 0.45):
        bar(b, (x * 1.25, -0.05, 0.28), (x * 0.55, 1.55, -0.20), 0.075, 0.065, "beam", 0.014 if fine else 0.0, up=(0, 0, 1), segs=5 if fine else 1,
            adze=0.006 if fine else 0, ends=(False, True), tone=0.35)
    bar(b, (0, -0.05, -0.85), (0, 1.5, -0.22), 0.075, 0.065, "beam", 0.014 if fine else 0.0, up=(1, 0, 0), ends=(False, True), tone=0.35)
    bar(b, (-0.55, 0.47, 0.17), (0.55, 0.47, 0.17), 0.06, 0.07, "beam", 0.012 if fine else 0.0, tone=0.35)
    if fine:
        def around(rnd):
            a = rnd.uniform(0, TAU)
            p = V((math.cos(a) * 0.59, 1.08 + math.sin(a) * 0.585, rnd.uniform(-0.1, 0.07)))
            out = V((math.cos(a), math.sin(a), 0))
            return p, out, (-math.sin(a), math.cos(a) - 0.4, 0)

        wisps(b, 130, around, 0.09, 0.004, (0.2, 0.8), "boss")


def scarecrow(b):
    fine = b.lod == 0
    b.col_box(-0.07, 0.13, 0, 1.6, -0.1, 0.1)
    if b.lod == 2:
        tube(b, [(0, -0.6, 0), (0.04, 1.6, 0)], 0.05, 3, "beam", tone=0.3, caps=(False, False))
        bar(b, (-0.72, 1.34, 0), (0.74, 1.4, 0), 0.04, 0.09, "linen", 0.0, tone=0.15)
        lathe(b, (0.035, 0, 0), [(0.28, 0.68), (0.2, 1.48), (0, 1.5)], 4, "linen", smooth=False, tone=0.1)
        lathe(b, (0.05, 1.55, 0), [(0.28, 0.08), (0.03, 0.37)], 3, "straw", smooth=False, tone=0.2)
        return
    pole(b, [(0, -0.6, 0), (0.02, 0.9, 0), (0.05, 1.62, 0)], 0.04, 10 if fine else 4, tone=0.3, caps=(False, False))
    pole(b, [(-0.72, 1.34, 0), (0, 1.43, 0), (0.74, 1.41, 0.02)], 0.026, 8 if fine else 4, tone=0.35)
    n = 36 if fine else 8
    levels = [(1.52, 0.09, 0.07), (1.48, 0.17, 0.11), (1.36, 0.24, 0.14), (1.22, 0.2, 0.13), (1.10, 0.18, 0.13), (1.0, 0.2, 0.14), (0.88, 0.23, 0.165),
              (0.76, 0.28, 0.19), (0.66, 0.32, 0.22)]
    if not fine:
        levels = [levels[0], levels[2], levels[4], levels[8]]

    def coat(i, k, shrink=1.0):
        y, rx, rz = levels[i]
        a = TAU * k / n
        low = i / (len(levels) - 1)
        fold = 1 + math.sin(a * 7 + i * 0.35) * 0.13 * max(low - 0.25, 0) * 1.6 + noise.noise(V((math.cos(a) * 3, y * 6, math.sin(a) * 3))) * 0.1
        dy = (noise.noise(V((k * 0.77, 3.0, 0))) * 0.13 - (0.05 if k % 4 == 0 else 0)) if i == len(levels) - 1 and fine else 0
        return V((0.035 + math.cos(a) * rx * fold * shrink, y + dy, math.sin(a) * rz * fold * shrink))

    rings = [[coat(i, k) for k in range(n)] for i in range(len(levels))]
    skin(b, rings, "wool", lambda i, k, p: (p.x - 0.035, 0.3 if i < 2 else 0, p.z), tone=0.12, grime=lambda i, k: 0.7 + 0.3 * noise.noise(V((i * 0.6, k * 0.4, 2.0))))
    if fine:  # the inside of the skirt
        inner = [[coat(i, k, 0.93) for k in range(n)] for i in range(4, len(levels))]
        skin(b, inner, "wool", lambda i, k, p: (0.035 - p.x, 0, -p.z), tone=0.06, grime=0.4)
    for side in (-1, 1):
        pts = [(side * 0.15 + 0.035, 1.425, 0), (side * 0.3 + 0.01, 1.405, 0.006), (side * 0.45, 1.38, 0.004), (side * 0.6, 1.345, 0.01)]
        tube(b, pts, [0.095, 0.068, 0.072, 0.05], 16 if fine else 5, "wool", tone=0.12, caps=(False, False))
    sack(b, (0.055, 1.52, 0.012), 0.12, 0.31, turn=1.57, key="crow")
    hat = [(0.29, -0.035), (0.295, -0.022), (0.20, -0.002), (0.135, 0.012), (0.115, 0.095), (0.075, 0.14), (0.0, 0.155)]
    with Tilt(b, (0.062, 1.765, 0.0), 0.0, -0.09, -0.06):
        lathe(b, (0, 0, 0), hat, 30 if fine else 7, "straw", tone=0.15, rough=0.035)
        lathe(b, (0, 0, 0), [(0.0, 0.0), (0.135, 0.0), (0.29, -0.037)], 30 if fine else 7, "straw", tone=0.05, grime=0.5)
        if fine:
            tube(b, loop((0, 0.03, 0), 0.135, 24) + [V((0.135, 0.03, 0))], 0.009, 5, "leather", tone=0.3, caps=(False, False))
    if not fine:
        return
    for x in (0.012, 0.098):
        for s in (0.25,):
            tube(b, [(x - 0.014, 1.665 - s * 0.014, 0.128), (x + 0.014, 1.665 + s * 0.014, 0.128)], 0.0045, 5, "coal", tone=0.2)
    tube(b, loop((0.035, 1.09, 0), 0.19, 24, (1, 0, 0), (0, 0, 0.74)) + [V((0.225, 1.09, 0))], 0.012, 6, "straw", tone=0.2, caps=(False, False))
    for s in (-1, 1):
        c = V((s * 0.60, 1.345, 0.01))
        wisps(b, 45, lambda rnd, c=c, s=s: (c + V((0, rnd.uniform(-0.03, 0.03), rnd.uniform(-0.03, 0.03))), V((0, 0, 1 if rnd.random() < 0.5 else -1)), (s, -0.25, 0)),
              0.15, 0.0045, (0.2, 0.9), f"hand{s}")

    def hem(rnd):
        a = rnd.uniform(0, TAU)
        return V((0.035 + math.cos(a) * 0.25, 0.73, math.sin(a) * 0.16)), V((math.cos(a), 0, math.sin(a))), (0, -1, 0)

    wisps(b, 110, hem, 0.16, 0.0045, (0.15, 0.85), "hem")

    def collar(rnd):
        a = rnd.uniform(0, TAU)
        return V((0.05 + math.cos(a) * 0.07, 1.535, math.sin(a) * 0.065)), V((math.cos(a), 0.5, math.sin(a))).normalized(), (math.cos(a), -0.7, math.sin(a))

    wisps(b, 60, collar, 0.11, 0.004, (0.3, 0.9), "collar")


KITS = dict(stall_a=stall_a, stall_b=stall_b, stall_c=stall_c, barrel=barrel, barrels=barrels, basket=basket, crate=crate_kit, crates=crates, sacks=sacks,
            bucket=bucket, trough=trough, bench=bench_kit, table=table, chopping=chopping, woodpile=woodpile, haystack=haystack, hayrack=hayrack,
            beehives=beehives, midden=midden, laundry=laundry, lantern=lantern, wall_lantern=wall_lantern, target=target, dummy=dummy, scarecrow=scarecrow)
# kits that only ever had a near and a middle level
TWO = {"barrel", "barrels", "basket", "crate", "crates", "sacks", "bucket", "trough", "bench", "table", "chopping", "hayrack"}
NO_COL = {"bucket", "basket"}


def write(name):
    """timber.build_kit, but with the number of levels the kit had."""
    timber.clear_scene()
    counts, col = [], []
    for lod in range(2 if name in TWO else 3):
        b = Builder(lod, sum(ord(c) * (i + 7) for i, c in enumerate(name)))
        KITS[name](b)
        ob = timber.make_object("%s_LOD%d" % (name, lod), b.faces, 0.0)
        counts.append(timber.triangles(ob))
        col = col or b.col
    if col and name not in NO_COL:
        verts, polys = [], []
        for q in col:
            polys.append(list(range(len(verts), len(verts) + len(q))))
            verts.extend((p.x, -p.z, p.y) for p in q)
        me = bpy.data.meshes.new(name + "_COL")
        me.from_pydata(verts, [], polys)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(name + "_COL", me))
    bpy.ops.export_scene.gltf(filepath="kits/%s.glb" % name, export_format="GLB", export_image_format="NONE", export_normals=True,
                              export_texcoords=True, export_tangents=False, export_apply=True, export_yup=True,
                              export_vertex_color="ACTIVE", export_materials="EXPORT")
    print("KIT", name, counts, flush=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name in sys.argv[1:] or KITS:
        write(name)


if __name__ == "__main__":
    main()
