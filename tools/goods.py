"""Barrels, market goods and the things that stand about the town.

    python3 /home/claude/work/hh/bl.py - tools/goods.py [kit ...]

Built with timber.py's builder (glTF axes, +Y up, front +Z, metres). The kits keep the names, origins and
footprints they had in props.py.
"""

import math
import random
import sys

sys.path.insert(0, "tools")
import timber  # noqa: E402
from timber import Builder, V, build_kit  # noqa: E402,F401

import bits  # noqa: E402
from bits import TAU, Round, cask, quad  # noqa: E402

_tiles = dict(timber.TILE)
import tavern  # noqa: E402

timber.TILE.update(_tiles)
from mathutils import Matrix, Vector, noise  # noqa: E402
from tavern import bar, blob, facing, lathe, tube, uv_in, FOOD  # noqa: E402,F401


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

    nrm = []
    for i in range(ni):
        row = []
        for k in range(nk):
            a = rings[i][(k + 1) % nk] if closed or k < nk - 1 else rings[i][k]
            c = rings[i][(k - 1) % nk] if closed or k > 0 else rings[i][k]
            d = rings[min(i + 1, ni - 1)][k] - rings[max(i - 1, 0)][k]
            n = (a - c).cross(d)
            want = V(out(i, k, rings[i][k]))
            if n.length < 1e-9:
                n = want
            n.normalize()
            if n.dot(want) < 0:
                n = -n
            row.append(n)
        nrm.append(row)
    value = lambda f, i, k: f(i, k) if callable(f) else f
    for i in range(ni - 1):
        for k in range(nk if closed else nk - 1):
            j = (k + 1) % nk
            idx = [(i, k, k), (i, j, k + 1), (i + 1, j, k + 1), (i + 1, k, k)]
            pts, ns, uvs, gr, tn = [], [], [], [], []
            for a, c, cu in idx:
                p = rings[a][c]
                if pts and (p - pts[-1]).length < 1e-6 or pts and len(pts) == 3 and (p - pts[0]).length < 1e-6:
                    continue
                pts.append(p)
                ns.append(nrm[a][c])
                uvs.append(uv(a, cu))
                gr.append(value(grime, a, c))
                tn.append(value(tone, a, c))
            if len(pts) < 3:
                continue
            if not smooth:
                ns = None
            want = sum((nrm[a][c] for a, c, _ in idx), V((0, 0, 0)))
            quad(b, pts, mat, ns, uv=uvs, tone=tn, grime=gr, moss=moss, want=None if ns else want)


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
        prof = [(0.0, -0.70), (0.5, -0.87), (0.96, -0.40), (0.99, 0.28), (0.68, 0.82), (0.0, 0.64)]
        n = 8 if b.lod == 0 else 6
        rings = [loop((0, h * r * 0.95, 0), max(q, 0.001) * r, n) for q, h in prof]
        patch = FOOD["apple"]
        skin(b, rings, "food", lambda i, k, p: p if 0 < i < len(prof) - 1 else (0, -1 if i == 0 else 1, 0), tone=tone,
             grime=lambda i, k: (0.6, 0.85, 1, 1, 0.9, 0.45)[i],
             uv=lambda i, k: uv_in(patch, [(k / n, i / (len(prof) - 1))])[0])
        tube(b, [(0, r * 0.6, 0), (r * 0.08, r * 0.92, 0), (r * 0.22, r * 1.2, 0)], [0.0022, 0.002, 0.0028], 3, "beam", tone=0.3)


def egg(b, x, y, z, yaw, pitch):
    with Tilt(b, (x, y, z), yaw, 0.0, pitch):
        prof = [(0.0, -1.0), (0.7, -0.72), (1.0, -0.08), (0.83, 0.55), (0.45, 0.89), (0.0, 1.0)]
        rings = [[V((h * 0.031, math.sin(TAU * k / 8) * max(q, 0.002) * 0.023, math.cos(TAU * k / 8) * max(q, 0.002) * 0.023))
                  for k in range(8)] for q, h in prof]
        skin(b, rings, "food", lambda i, k, p: p, tone=b.tone(0.1, 0.55), uv=lambda i, k: uv_in(FOOD["egg"], [(k / 8, i / 5)])[0])


def wicker(b, rbot, rtop, height, sides=20, rows=None, squash=1.0, fill=None, handles=False, tone=0.38):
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
            q = math.pi * i * 0.5 + strand * math.pi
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
    for x, z, up in ring:
        apple(b, x + b.rng.uniform(-0.006, 0.006), y + up - r + b.rng.uniform(-0.006, 0.008), z + b.rng.uniform(-0.006, 0.006), r * b.rng.uniform(0.9, 1.08))


def sack(b, r=0.24, h=0.56, sides=28, tone=None, key=0):
    """A full sack of coarse linen: slumped on its seat, creased, the neck tied and the mouth ragged."""
    rnd = R("sack", key, r)
    tone = rnd.uniform(0.04, 0.22) if tone is None else tone
    n = sides if b.lod == 0 else (8 if b.lod == 1 else 6)
    # height, radius, squareness, creasing
    prof = [(0.0, 0.86, 0.7, 0.2), (0.025, 1.05, 0.65, 0.5), (0.09, 1.11, 0.7, 1.0), (0.19, 1.06, 0.75, 0.8), (0.31, 0.99, 0.8, 0.6),
            (0.43, 0.96, 0.82, 0.5), (0.54, 0.91, 0.85, 0.7), (0.64, 0.80, 0.9, 1.0), (0.73, 0.60, 0.95, 1.2), (0.805, 0.34, 1.0, 1.0),
            (0.85, 0.215, 1.0, 0.4), (0.89, 0.24, 1.0, 1.0), (0.945, 0.37, 1.0, 1.6), (1.0, 0.44, 1.0, 2.2)]
    if b.lod:
        prof = [prof[0], prof[2], prof[7], prof[10], prof[13]]
    seed = V((rnd.uniform(0, 30), rnd.uniform(0, 30), 0))
    lean = V((rnd.uniform(-0.09, 0.09), 0, rnd.uniform(-0.07, 0.07))) * r / 0.24
    tip = [rnd.uniform(-0.022, 0.012) for _ in range(n)]
    pleat = rnd.uniform(0, TAU)

    def at(i, k):
        f, q, sq, crease = prof[i]
        a = TAU * k / n
        c, s = math.cos(a), math.sin(a)
        x = math.copysign(abs(c) ** sq, c) * 1.06
        z = math.copysign(abs(s) ** sq, s) * 0.86
        nz = noise.noise(V((c * 2.2, f * 4.5, s * 2.2)) + seed)
        k2 = 1 + nz * 0.15 * crease + noise.noise(V((c * 5.5, f * 9, s * 5.5)) + seed) * 0.1 * crease
        # a few hard folds running up from the seat
        k2 -= max(0.0, math.sin(a * 5 + seed.x + f * 4)) ** 6 * 0.09 * max(0.0, 1 - f * 1.3)
        if f > 0.68:  # the gathers of the neck
            k2 += math.sin(a * 8 + pleat) * 0.13 * min((f - 0.68) * 6, 1.0) * (1.15 if f > 0.9 else 1.0)
        p = V((x * q * r * k2, f * h, z * q * r * k2)) + lean * f * f
        if f > 0.95:
            p.y += tip[k] * h / 0.56
        if 0.05 < f < 0.7:
            p.y += nz * 0.022
        return p

    rings = [[at(i, k) for k in range(n)] for i in range(len(prof))]

    def shade(i, k):
        f = prof[i][0]
        a = TAU * k / n
        g = 0.86 + noise.noise(V((math.cos(a) * 5.5, f * 9, math.sin(a) * 5.5)) + seed) * 0.5 + noise.noise(V((math.cos(a) * 1.6, f * 2.5, math.sin(a) * 1.6)) - seed) * 0.3
        g -= max(0.0, math.sin(a * 5 + seed.x + f * 4)) ** 6 * 0.35 * max(0.0, 1 - f * 1.3)
        if 0.8 < f < 0.9:
            g *= 0.6
        return min(g, 1.0)

    axis = lambda i, k, p: (p.x - lean.x * prof[i][0] ** 2, 0.15 if prof[i][0] > 0.6 else 0, p.z - lean.z * prof[i][0] ** 2)
    skin(b, rings, "linen", axis, tone=tone, grime=shade)
    top = rings[-1]
    if b.lod == 0:
        # inside of the mouth
        inner = [[V((p.x * 0.9 + lean.x * 0.1, p.y - 0.004, p.z * 0.9 + lean.z * 0.1)) for p in top],
                 [V((p.x * 0.45 + lean.x * 0.55, h * 0.9, p.z * 0.45 + lean.z * 0.55)) for p in top]]
        skin(b, inner, "linen", lambda i, k, p: (-(p.x - lean.x), 0.5, -(p.z - lean.z)), tone=tone - 0.05, grime=lambda i, k: (0.7, 0.3)[i])
        neck = lean * 0.72 + V((0, h * 0.853, 0))
        for d in (-0.008, 0.008):
            tube(b, [p + V((0, d, 0)) for p in loop(neck, r * 0.24, 17, (1, 0, 0), (0, 0, 0.86))], 0.0065, 5, "straw", tone=0.2, caps=(False, False))
        e = neck + V((r * 0.25, 0, 0.02))
        for s in (-1, 1):
            tube(b, [e, e + V((0.025, -0.02, s * 0.025)), e + V((0.035, -0.085, s * 0.04))], [0.0055, 0.005, 0.004], 5, "straw", tone=0.2)
        quad(b, loop((lean.x, h * 0.9, lean.z), r * 0.2, 10), "linen", tone=tone, grime=0.25, want=(0, 1, 0))
    else:
        quad(b, top, "linen", tone=tone, grime=0.6, want=(0, 1, 0))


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
    with Tilt(b, (0.52, 0.635, 0.02), 0.1, math.pi / 2):
        sack(b, 0.17, 0.46, key="oncrate")
    b.col_box(-0.67, 0.67, 0, 0.5, -0.275, 0.275)
    with b.at(-0.3, 0, 0, math.degrees(0.28)):
        b.col_box(-0.275, 0.275, 0.5, 0.92, -0.24, 0.24)


def sacks(b):
    for x, z, s, yaw, key in ((-0.3, -0.12, 1.0, 0.4, "a"), (0.22, -0.2, 0.92, 1.9, "b"), (-0.02, 0.22, 0.84, 3.3, "c")):
        with b.at(x, 0, z, math.degrees(yaw)):
            sack(b, 0.245 * s, 0.66 * s, key=key)
    with Tilt(b, (0.66, 0.19, 0.3), -0.5, math.pi / 2 - 0.04):
        sack(b, 0.19, 0.55, key="d", tone=0.2)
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
                quad(b, [grid[a][c] + nrm[a][c] * sign * thick / 2 for a, c in idx], m, [nrm[a][c] * sign for a, c in idx],
                     uv=[uv(a, c, m, r, i, j) for a, c in idx], tone=tn, grime=[grime(a, c) for a, c in idx])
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
    n, m = 20 if b.lod == 0 else 10, 5 if b.lod == 0 else 2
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
        turns, per = 3.0, 12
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
            back = [at(TAU * k / 14, f, 0.985) - V((way * 0.014, 0, 0)) for k in range(14)]
            quad(b, back, mat, uv=[look_uv(0.5, k / 14) for k in range(14)], tone=tone - 0.1, grime=0.35, want=(way, 0, 0))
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
            n = 16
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
            lathe(b, pan, [(0, 0.001), (0.045, 0), (0.066, 0.014), (0.069, 0.018), (0.064, 0.018), (0.043, 0.006), (0, 0.006)], 20, "pewter", tone=0.4)
            for k in range(3):
                a = TAU * k / 3 + 0.4
                tube(b, [end, pan + V((math.cos(a) * 0.064, 0.017, math.sin(a) * 0.064))], 0.0018, 3, "iron", tone=0.4, caps=(False, False))
            if s > 0:
                weight(b, pan.x, pan.y + 0.006, pan.z, 0.022)
        for i, rr in enumerate((0.028, 0.022, 0.016)):
            weight(b, 0.0 + i * 0.05 - 0.02, 0.0, 0.085, rr)


def weight(b, x, y, z, r):
    lathe(b, (x, y, z), [(r, 0), (r, r * 1.1), (r * 0.7, r * 1.4), (r * 0.28, r * 1.45), (r * 0.34, r * 1.9), (0, r * 2.05)], 12, "iron", tone=0.35, cap0=True)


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
    prof = [(0.0, -0.86), (0.62, -0.8), (1.02, -0.2), (0.9, 0.45), (0.42, 0.82), (0.12, 1.02), (0.07, 1.4)]
    rings = [loop((0, h * r, 0), max(q, 0.001) * r, 8) for q, h in prof]
    skin(b, rings, "food", lambda i, k, p: (p.x, -r if i == 0 else 0, p.z), tone=b.tone(0.14, 0.55), grime=lambda i, k: (0.6, 0.8, 1, 1, 1, 0.8, 0.6)[i],
         uv=lambda i, k: uv_in(FOOD["onion"], [(k / 8, i / 6)])[0])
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


def stall(b, red):
    name = "stallb" if red else "stalla"
    posts = {(-1.3, -0.75): 2.48, (1.3, -0.75): 2.44, (-1.3, 0.9): 2.12, (1.3, 0.9): 2.08}
    dye = MADDER if red else WOAD
    for (x, z) in posts:
        b.col_box(x - 0.06, x + 0.06, 0, 2.1, z - 0.06, z + 0.06)
    b.col_box(-1.225, 1.225, 0, 0.9, 0.07, 0.87)
    if b.lod == 2:
        for (x, z), h in posts.items():
            tube(b, [(x, -0.6, z), (x, h, z)], 0.055, 3, "beam", tone=0.4, caps=(False, False))
        grid = [[V((x, y, z)) for y, z in ((2.54, -0.93), (2.0, 1.12))] for x in (-1.52, 0.0, 1.52)]
        drape(b, grid, lambda i, j: ("painted", MADDER, 0.55) if red else ("linen", None, 0.55), 0.012)
        box_ = lambda lo, hi: tavern.block(b, lo, hi, "plank", 0.0, tone=0.45)
        box_((-1.2, 0.72, 0.08), (1.2, 0.87, 0.86))
        return
    fine = b.lod == 0
    rnd = R(name, "posts")
    for (x, z), h in posts.items():
        top = V((x + rnd.uniform(-0.03, 0.03), h, z + rnd.uniform(-0.02, 0.02)))
        bar(b, (x, -0.6, z), top, 0.09, 0.09, "beam", 0.016 if fine else 0.0, up=(0, 0, 1), segs=5 if fine else 1, adze=0.006 if fine else 0,
            sag=rnd.uniform(-0.012, 0.012), ends=(False, True), taper=0.92, tone=rnd.uniform(0.3, 0.5))
        if fine:  # a wedge stone at the foot
            blob(b, (x + 0.07 * (1 if x < 0 else -1), 0.025, z + 0.03), 0.065, 0.05, 0.08, "rubble", 9, 6, 0.3, freq=14, tone=0.4)
    for z, h in ((-0.75, 2.46), (0.9, 2.10)):
        pole(b, [(-1.45, h + 0.03, z), (0, h - 0.02, z), (1.45, h, z)], 0.036, 10 if fine else 4, tone=0.55)
        if fine:
            for x in (-1.3, 1.3):
                lashing(b, (x, h - 0.012, z), (0, 1, 0), 0.062, 3)
    for x in (-1.3, 1.3):
        pole(b, [(x, 2.50, -0.9), (x, 2.29, 0.08), (x, 2.10, 1.08)], 0.028, 8 if fine else 4, tone=0.5)
        if fine:
            bar(b, (x, 1.72, -0.74), (x, 2.34, -0.33), 0.045, 0.045, "beam", 0.008, segs=3, tone=0.35)
    # the awning, sagging between its poles
    nu, nv = (18, 12) if fine else (6, 4)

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
        ci, cj = int(u * 12), int((j + 0.5) / nv * 9)
        if (ci, cj) in patches:
            return ("linen", None, 0.12)
        if (ci, cj) in ((5, 2), (6, 2), (10, 3)):
            return ("wool", None, 0.55)
        return ("linen", None, 0.42 + 0.05 * (i // 6 % 2))

    under = lambda i, j: 0.55 if j in (0, nv) else 0.74
    drape(b, [[awning(i / nu, j / nv) for j in range(nv + 1)] for i in range(nu + 1)], look, 0.009, ao=under)
    # the valance: scallops along the front, bound at the top
    n, scallops = (60, 10) if fine else (10, 5)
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
        pole(b, [awning(i / 16, 1.0) + V((0, 0.006, 0.006)) for i in range(17)], 0.0085, 5, tone=0.2, mat="straw")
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
            "plank", 0.008 if fine else 0.0, segs=9 if fine else 1, adze=0.0016 if fine else 0, tone=r2.uniform(0.3, 0.6))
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
    (cloth_goods if red else food_goods)(b, y)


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
    apple(b, -1.14, y, 0.76, 0.035)
    # loaves on a board
    bar(b, (-0.60, y + 0.011, 0.34), (-0.13, y + 0.011, 0.33), 0.33, 0.022, "plank", 0.006, segs=4, tone=0.62)
    for i, (x, z, h, rr, turn) in enumerate(((-0.49, 0.27, 0, 0.078, 0.5), (-0.33, 0.43, 0, 0.082, 2.0), (-0.21, 0.26, 0, 0.072, 1.1),
                                             (-0.36, 0.30, 0.087, 0.066, 0.2))):
        with b.at(x, y + 0.022 + h, z, math.degrees(turn)):
            blob(b, (0, rr * 0.45, 0), rr * 1.12, rr * 0.62, rr, "food", 14, 8, 0.06, flat=0.6, patch="crust", power=0.85, freq=16,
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
    for i, (dx, dz) in enumerate(((0, 0), (0.05, 0.012), (-0.048, -0.018), (0.008, 0.052), (-0.01, -0.052), (0.046, -0.042), (-0.045, 0.038),
                                  (0.048, 0.056), (-0.082, 0.012), (0.085, -0.004))):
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
    with b.at(-0.6, 0, -0.3, math.degrees(0.3)):
        crate(b, 0.52, 0.36, 0.42, key="stall", lid="")
        for i in range(6):
            a = i * 2.4
            onions(b, math.cos(a) * 0.07 * i ** 0.5 * 1.2, 0.26, math.sin(a) * 0.06 * i ** 0.5, 1, 0.055)
    with b.at(0.2, 0, 0.45, 40):
        sack(b, 0.19, 0.46, sides=20, key="stall_a")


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
        with b.at(0.7, 0, -0.25, 40):
            sack(b, 0.22, 0.55, key="stallsack")
        return
    for i, (x, z, h, yaw, rect, mat, tone, flap) in enumerate((
            (-0.85, 0.25, 0, 0.05, MADDER, "painted", 0.7, 0.0), (-0.83, 0.41, 0, -0.04, WOAD, "painted", 0.75, 0.0),
            (-0.86, 0.60, 0, 0.09, None, "wool", 0.55, 0.16), (-0.82, 0.33, 0.118, -0.07, None, "linen", 0.6, 0.0),
            (-0.86, 0.50, 0.12, 0.03, WELD, "painted", 0.95, 0.0))):
        roll(b, x, y + h, z, yaw, rect, mat, tone, length=0.52 - 0.02 * (i % 3), r=0.07 + 0.004 * (i % 2), flap=flap, seed=i)
    folded(b, -0.33, y, 0.62, 0.12, 0.34, 0.25, 0.10, MADDER, "painted", 0.6, 3)
    folded(b, -0.33, y + 0.10, 0.62, -0.05, 0.31, 0.23, 0.066, None, "linen", 0.72, 2)
    folded(b, 0.05, y, 0.66, -0.2, 0.30, 0.24, 0.085, WOAD, "painted", 0.8, 3)
    roll(b, -0.33, y, 0.26, 0.45, MADDER, "painted", 0.55, length=0.36, r=0.05, flap=0.08, seed=9)
    pot_(b, -0.06, y, 0.27, 190, 1.2, "jug")
    pot_(b, 0.16, y, 0.36, 140, 0.9, "jug")
    pot_(b, 0.33, y, 0.22, 0, 1.0, "crock")
    pot_(b, 0.32, y, 0.47, 30, 0.95, "open")
    pot_(b, 0.30, y, 0.72, 0, 1.05, "bowl")
    pot_(b, 0.30, y + 0.032, 0.72, 0, 0.92, "bowl")
    for i, (x, z) in enumerate(((0.49, 0.2), (0.55, 0.72))):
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
    with b.at(0.7, 0, -0.25, 40):
        sack(b, 0.22, 0.55, sides=20, key="stallsack")
    with b.at(0.45, 0, 0.45):
        for i, (x, z, s) in enumerate(((0, 0, 1.3), (0.24, 0.1, 1.0))):
            pot_(b, x, 0, z, 0, 1.25 * s, "crock" if i == 0 else "open")


def stall_a(b):
    stall(b, False)


def stall_b(b):
    stall(b, True)


KITS = dict(stall_a=stall_a, stall_b=stall_b, barrel=barrel, barrels=barrels, basket=basket, crate=crate_kit, crates=crates, sacks=sacks, bucket=bucket)


def main():
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name in sys.argv[1:] or KITS:
        build_kit(name, KITS[name], amp=0.004)


if __name__ == "__main__":
    main()
