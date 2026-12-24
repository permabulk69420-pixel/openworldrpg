"""Small things used by several of the town's builders, for timber.py's Builder: casks, barrels and benches.

    from bits import barrel, bench          # same arguments as the old ones in houses.py
    barrel(b, x, z, r=0.3, h=0.82)          # r is the belly radius, stands on y = 0
    bench(b, x, z, length=1.5, turn=0.0)    # seat top about 0.47
"""

import math
import random
import sys

sys.path.insert(0, "tools")
import timber  # noqa: E402

_tiles = dict(timber.TILE)
from tavern import bar as _bar, facing, tube  # noqa: E402

timber.TILE.update(_tiles)  # tavern changes two tile sizes for the indoors

from mathutils import Matrix, Vector, noise  # noqa: E402

V = Vector
TAU = math.tau


def bar(b, p0, p1, w, h=None, mat="beam", *a, **k):
    """tavern.py's chamfered timber, but with the grain of the "plank" sheet (which runs across it) turned along."""
    n = len(b.faces)
    _bar(b, p0, p1, w, h, mat, *a, **k)
    if mat == "plank":
        for i in range(n, len(b.faces)):
            f = b.faces[i]
            b.faces[i] = (f[0], [(v, u) for u, v in f[1]], *f[2:])


def quad(b, pts, mat, nrm=None, uv=None, tone=0.5, grime=1.0, moss=0.0, want=None, glow=0.0):
    """A face turned to look along its normals (or `want`); lists given per point are turned with it."""
    pts = [V(p) for p in pts]
    n = V((0, 0, 0))
    for i in range(len(pts)):
        a, c = pts[i], pts[(i + 1) % len(pts)]
        n += V(((a.y - c.y) * (a.z + c.z), (a.z - c.z) * (a.x + c.x), (a.x - c.x) * (a.y + c.y)))
    w = V(want) if want is not None else sum((V(q) for q in nrm), V((0, 0, 0)))
    if n.dot(w) < 0:
        pts = pts[::-1]
        nrm = nrm[::-1] if nrm else None
        uv = uv[::-1] if uv else None
        grime = grime[::-1] if isinstance(grime, list) else grime
        tone = tone[::-1] if isinstance(tone, list) else tone
    b.face(pts, mat, uv=uv, normals=nrm, tone=tone, grime=grime, moss=moss, glow=glow)


class Round:
    """Points about an axis: at(t, a, r) is t along it, angle a, radius r."""

    def __init__(self, c, axis=(0, 1, 0)):
        self.c = V(c)
        self.axis = V(axis).normalized()
        e1 = V((1, 0, 0)) if abs(self.axis.x) < 0.9 else V((0, 0, 1))
        self.e1 = (e1 - self.axis * self.axis.dot(e1)).normalized()
        self.e2 = self.axis.cross(self.e1)

    def out(self, a):
        return self.e1 * math.cos(a) + self.e2 * math.sin(a)

    def at(self, t, a, r):
        return self.c + self.axis * t + self.out(a) * r


def cask(b, c, r, h, axis=(0, 1, 0), tone=None, ends=(False, True), bung=True, hoops=6, staves=24, stain=True):
    """A coopered barrel from c (the middle of its bottom) along `axis`: separate staves with a bulge, a chime
    with the head set down in it, iron hoops that stand proud, a bung. `ends` says which heads can be seen."""
    R = Round(c, axis)
    rnd = random.Random("cask:%.3f:%.3f:%.3f:%.2f" % (R.c.x, R.c.y, R.c.z, r))
    tone = rnd.uniform(0.28, 0.46) if tone is None else tone
    rad = lambda f: r * (0.79 + 0.21 * math.sin(math.pi * (0.07 + 0.86 * min(max(f, 0), 1))))
    off = b.off()
    if b.lod:
        sides = 10 if b.lod == 1 else 8
        fs = (0, 0.3, 0.7, 1.0)
        for f0, f1 in zip(fs, fs[1:]):
            for k in range(sides):
                a0, a1 = TAU * k / sides, TAU * (k + 1) / sides
                quad(b, [R.at(f0 * h, a0, rad(f0)), R.at(f0 * h, a1, rad(f0)), R.at(f1 * h, a1, rad(f1)), R.at(f1 * h, a0, rad(f1))],
                     "boards", [R.out(a0), R.out(a1), R.out(a1), R.out(a0)], tone=tone)
        for on, t, way in ((ends[0], 0.0, -1), (ends[1], h - 0.015, 1)):
            if on:
                quad(b, [R.at(t, TAU * k / sides, rad(t / h)) for k in range(sides)], "boards", tone=tone + 0.08, grime=0.85,
                     want=R.axis * way)
        return

    weights = [rnd.uniform(0.72, 1.3) for _ in range(staves)]
    edges = [0.0]
    for w in weights:
        edges.append(edges[-1] + TAU * w / sum(weights))
    fs = [0, 0.055, 0.15, 0.31, 0.5, 0.69, 0.85, 0.945, 1.0]
    wet_at, wet_high = rnd.uniform(0, TAU), rnd.uniform(0.2, 0.36)
    bung_i = rnd.randrange(staves)

    def shade(f, a, i):
        g = 1.0
        if stain:  # damp has crept up one side, unevenly
            near = max(0.0, math.cos(a - wet_at))
            if f < wet_high * near * (1.15 if i % 3 else 0.7):
                g *= 0.62
        return g

    for i in range(staves):
        a0, a1 = edges[i], edges[i + 1]
        bevel = min(0.004 / r, (a1 - a0) * 0.2)
        tn = tone + rnd.uniform(-0.13, 0.13)
        u0 = rnd.randrange(9) / 9 + 0.012
        wide = min(r * (a1 - a0) / 2.0, 0.085)
        dv = rnd.random()
        section = [(a0, -0.0045, 0.42), (a0 + bevel, 0.0, 0.95), (a1 - bevel, 0.0, 0.95), (a1, -0.0045, 0.42)]
        proud = rnd.uniform(-0.0012, 0.0012)
        for f0, f1 in zip(fs, fs[1:]):
            for (p, dp, gp), (q, dq, gq) in zip(section, section[1:]):
                up, uq = u0 + (p - a0) / (a1 - a0) * wide, u0 + (q - a0) / (a1 - a0) * wide
                np_ = (R.out(p) * 1.0 + R.out(p - math.pi / 2) * (0.7 if dp and p == a0 else 0)).normalized()
                nq = (R.out(q) * 1.0 + R.out(q + math.pi / 2) * (0.7 if dq and q == a1 else 0)).normalized()
                quad(b, [R.at(f0 * h, p, rad(f0) + dp + proud), R.at(f0 * h, q, rad(f0) + dq + proud),
                         R.at(f1 * h, q, rad(f1) + dq + proud), R.at(f1 * h, p, rad(f1) + dp + proud)],
                     "boards", [np_, nq, nq, np_], uv=[(up, f0 * h / 2 + dv), (uq, f0 * h / 2 + dv), (uq, f1 * h / 2 + dv), (up, f1 * h / 2 + dv)],
                     tone=tn, grime=[gp * shade(f0, p, i), gq * shade(f0, q, i), gq * shade(f1, q, i), gp * shade(f1, p, i)])
        # the chime: the stave's end, bevelled inwards, and its inner face down to the head
        for on, t, way in ((ends[0], 0.0, -1), (ends[1], h, 1)):
            if not on:
                continue
            ro, ri = rad(t / h) - 0.002 + proud, rad(t / h) - 0.024
            top = [R.at(t, a0 + 0.004, ro), R.at(t, a1 - 0.004, ro), R.at(t - way * 0.007, a1 - 0.004, ri), R.at(t - way * 0.007, a0 + 0.004, ri)]
            quad(b, top, "plank", tone=tn + 0.14, grime=0.95, want=R.axis * way)
            inner = [R.at(t - way * 0.007, a0, ri), R.at(t - way * 0.007, a1, ri), R.at(t - way * 0.034, a1, ri - 0.001),
                     R.at(t - way * 0.034, a0, ri - 0.001)]
            quad(b, inner, "boards", [-R.out(a0), -R.out(a1), -R.out(a1), -R.out(a0)], tone=tn - 0.08, grime=[0.8, 0.8, 0.45, 0.45])
    # the head: a few boards with a shadowed joint between, set down inside the chime
    for on, t, way in ((ends[0], 0.0, -1), (ends[1], h, 1)):
        if not on:
            continue
        ri = rad(t / h) - 0.0235
        circle = [(math.cos(TAU * k / 28) * ri, math.sin(TAU * k / 28) * ri) for k in range(28)]
        cuts = [-ri * 1.1, -ri * 0.47, ri * 0.04, ri * 0.52, ri * 1.1]
        spin = rnd.uniform(0, TAU)
        u, v = R.out(spin), R.out(spin + math.pi / 2)
        mid = R.c + R.axis * (t - way * 0.025)
        for j, (x0, x1) in enumerate(zip(cuts, cuts[1:])):
            poly = timber.clip(circle, -1, 0, -(x0 + 0.002))
            poly = timber.clip(poly, 1, 0, x1 - 0.002)
            if len(poly) < 3:
                continue
            tn = tone + rnd.uniform(-0.06, 0.16)
            u0 = rnd.randrange(9) / 9 + 0.008
            quad(b, [mid + u * x + v * y for x, y in poly], "boards", uv=[(u0 + (x - x0) / 2.0, y / 2.0) for x, y in poly],
                 tone=tn, grime=0.85, want=R.axis * way)
        quad(b, [R.at(t - way * 0.033, TAU * k / 24, ri) for k in range(24)], "boards", tone=0.1, grime=0.35, want=R.axis * way)
    # hoops: a flat iron band with two edges, lapped and riveted
    spots = [(0.026, 0.042), (0.125, 0.030), (0.29, 0.034), (0.71, 0.034), (0.875, 0.030), (1 - 0.028 / h, 0.042)]
    if hoops == 4:
        spots = [spots[0], spots[2], spots[3], spots[5]]
    for f, wide in spots:
        lap = rnd.randrange(staves)
        lift = rnd.uniform(-0.004, 0.004)
        f0, f1 = f - wide / 2 / h, f + wide / 2 / h
        sect = [(f0 * h + lift, rad(f0) - 0.002), (f0 * h + lift, rad(f0) + 0.0042), (f1 * h + lift, rad(f1) + 0.0042),
                (f1 * h + lift, rad(f1) - 0.002)]
        tn = rnd.uniform(0.3, 0.6)
        for i in range(staves):
            a0, a1 = edges[i], edges[i + 1]
            for (t0, r0), (t1, r1), face in zip(sect, sect[1:], (-1, 0, 1)):
                pts = [R.at(t0, a0, r0), R.at(t0, a1, r0), R.at(t1, a1, r1), R.at(t1, a0, r1)]
                nrm = [R.out(a0), R.out(a1), R.out(a1), R.out(a0)] if face == 0 else [R.axis * face] * 4
                rust = shade(f, a0, i)
                quad(b, pts, "iron", nrm, tone=tn, grime=rust * (1.0 if face == 0 else 0.8))
        a = (edges[lap] + edges[lap + 1]) / 2
        out = R.out(a)
        p = R.at(f * h + lift, a, rad(f) + 0.003)
        side = R.axis.cross(out)
        ring = [p + (side * math.cos(TAU * k / 6) + R.axis * math.sin(TAU * k / 6)) * 0.008 for k in range(6)]
        for k in range(6):
            tri = [ring[k], ring[(k + 1) % 6], p + out * 0.0065]
            quad(b, tri, "iron", tone=0.65, want=out)
    if bung:
        a = (edges[bung_i] + edges[bung_i + 1]) / 2
        out = R.out(a)
        side = R.axis.cross(out)
        p = R.at(h * 0.47, a, rad(0.47) - 0.006)
        rings = [[p + (side * math.cos(TAU * k / 14) + R.axis * math.sin(TAU * k / 14)) * q + out * d for k in range(14)]
                 for q, d in ((0.030, 0.0), (0.029, 0.014), (0.021, 0.018))]
        for r0, r1 in zip(rings, rings[1:]):
            for k in range(14):
                j = (k + 1) % 14
                quad(b, [r0[k], r0[j], r1[j], r1[k]], "plank", tone=0.25, want=(r0[k] + r0[j]) / 2 - p + out * 0.006)
        quad(b, rings[-1], "plank", tone=0.2, grime=0.8, want=out)


def barrel(b, x, z, r=0.3, h=0.82):
    """A barrel standing on the ground against a house."""
    if b.lod == 2:
        return
    cask(b, (x, 0.0, z), r, h)


def bench(b, x, z, length=1.5, turn=0.0, seat=0.47):
    """A thick hewn plank on four splayed, wedged legs with a rail between each pair."""
    if b.lod == 2:
        return
    rnd = random.Random("bench:%.2f:%.2f:%.2f" % (x, z, length))
    half = length / 2
    with b.at(x, 0, z, turn):
        if b.lod == 1:
            bar(b, (-half, seat - 0.033, 0), (half, seat - 0.033, 0), 0.30, 0.066, "plank", 0.0, tone=0.5)
            for s in (-1, 1):
                bar(b, (s * (half - 0.16), -0.06, 0), (s * (half - 0.16), seat - 0.06, 0), 0.24, 0.055, "beam", 0.0,
                    up=(1, 0, 0), ends=(False, False), tone=0.4)
            return
        tone = rnd.uniform(0.42, 0.62)
        sag = rnd.uniform(0.004, 0.011)
        twist = rnd.uniform(-0.006, 0.006)
        a, e = V((-half, seat - 0.033 + twist, rnd.uniform(-0.006, 0.006))), V((half, seat - 0.033 - twist, rnd.uniform(-0.006, 0.006)))
        # worn pale on top, the edges waney
        bar(b, a, e, 0.30, 0.066, "plank", 0.016, segs=9, adze=0.007, tone=tone, sag=sag)
        legs = []
        for s in (-1, 1):
            u = s * (half - rnd.uniform(0.14, 0.19))
            for t in (-1, 1):
                top = V((u, seat - 0.05, t * 0.082))
                foot = V((u + s * rnd.uniform(0.05, 0.085), -0.08, t * rnd.uniform(0.155, 0.175)))
                tube(b, [foot, foot.lerp(top, 0.45), foot.lerp(top, 0.86), top], [0.030, 0.033, 0.035, 0.024], 9, "beam",
                     caps=(False, False))
                # the peg's end wedged through the seat
                y = seat - sag * math.sin(math.pi * (u + half) / length) + twist * -u / half + 0.001
                tube(b, [(u, y - 0.02, t * 0.082), (u, y + 0.003, t * 0.082)], [0.024, 0.022], 9, "beam", tone=0.22, caps=(False, True))
                legs.append((foot, top))
        for (f0, t0), (f1, t1) in zip(legs[::2], legs[1::2]):
            p, q = f0.lerp(t0, 0.42), f1.lerp(t1, 0.42)
            tube(b, [p, p.lerp(q, 0.5), q], [0.017, 0.02, 0.017], 8, "beam", caps=(False, False))


# ------------------------------------------------------------------ sacks

WEAVE = 0.3  # metres of the woven sheet a tile covers on a sack: coarse enough to read


def sack(b, c, r=0.24, h=0.56, turn=0.0, tone=None, key=0, lying=False, lean=0.0, hung=False):
    """A full sack of coarse cloth, tied at the neck: creases running from the tie, a seam down each side, an ear at
    each bottom corner, a patch, dirt at the foot. `c` is the point it stands on (lying: the point under its
    middle, the neck towards +z before `turn` radians about +Y). `hung` rounds the bottom off."""
    c = V(c)
    rnd = random.Random("sack:%s:%.2f:%.2f:%.2f:%.2f" % (key, c.x, c.y, c.z, r))
    tone = rnd.uniform(0.2, 0.38) if tone is None else 0.15 + tone * 0.8
    seed = V((rnd.uniform(0, 30), rnd.uniform(0, 30), rnd.uniform(0, 30)))
    phase = rnd.uniform(0, TAU)
    slump = V((rnd.uniform(-0.12, 0.12) + lean * 1.2, 0, rnd.uniform(-0.09, 0.09))) * r / 0.24
    rot = Matrix.Rotation(turn, 3, "Y")
    fine = b.lod == 0

    # angles round it: close together either side of the two seams (at 0 and half way)
    if fine:
        half = [0.0, 0.07, 0.24, 0.48, 0.74, 1.02, 1.3, 1.57, 1.84, 2.12, 2.4, 2.66, 2.9, math.pi - 0.07]
        angs = half + [math.pi + a for a in half]
    else:
        angs = [TAU * k / (8 if b.lod == 1 else 6) for k in range(8 if b.lod == 1 else 6)]
    n = len(angs)
    # height, width, squareness
    shape = [(0.0, 0.92, 0.68), (0.045, 1.08, 0.66), (0.13, 1.06, 0.72), (0.23, 1.06, 0.77), (0.3, 1.0, 0.8), (0.4, 0.98, 0.82),
             (0.5, 0.95, 0.84), (0.59, 0.9, 0.86), (0.67, 0.82, 0.9), (0.735, 0.68, 0.94), (0.79, 0.48, 1.0), (0.835, 0.27, 1.0), (0.86, 0.19, 1.0)]
    if b.lod == 1:
        shape = [shape[0], shape[2], shape[6], shape[9], shape[12]]
    elif b.lod == 2:
        shape = [shape[0], shape[5], shape[12]]

    def smooth_(a0, a1, x):
        t = min(max((x - a0) / (a1 - a0), 0.0), 1.0)
        return t * t * (3 - 2 * t)

    def creases(a, f):
        """0..1: how deep in a fold this point is."""
        wob = noise.noise(V((math.cos(a) * 2, f * 3, math.sin(a) * 2)) + seed)
        # the gathers, running down from the tie and dying out
        g = max(0.0, math.sin(a * 7 + phase + wob * 3.5)) ** 3 * smooth_(0.34, 0.82, f)
        # slanting drags across the belly
        d = max(0.0, math.sin(a * 3 - f * 14 + phase * 2 + wob * 4)) ** 6 * 0.75 * (1 - smooth_(0.55, 0.75, f))
        # and the wrinkles where its weight sits on itself
        s = max(0.0, math.sin(f * 62 + wob * 5 + a * 2)) ** 3 * (1 - smooth_(0.08, 0.24, f))
        return min(1.0, max(g, d, s))

    def local(f, q, sq, a):
        cs, sn = math.cos(a), math.sin(a)
        x = math.copysign(abs(cs) ** sq, cs) * 1.05
        z = math.copysign(abs(sn) ** sq, sn) * 0.84
        k = 1 + noise.noise(V((cs * 1.7, f * 3.2, sn * 1.7)) + seed) * 0.16 + noise.noise(V((cs * 4.5, f * 8, sn * 4.5)) + seed) * 0.08
        fold = creases(a, f) if b.lod == 0 else 0.0
        k -= fold * (0.06 + 0.17 * smooth_(0.55, 0.8, f))
        near_seam = min(abs(math.atan2(math.sin(a), math.cos(a))), abs(math.atan2(math.sin(a - math.pi), math.cos(a - math.pi))))
        if near_seam < 0.03:
            k += 0.045  # the stitched ridge
        ear = math.exp(-(near_seam / 0.3) ** 2) * math.exp(-((f - 0.025) / 0.055) ** 2) if fine else 0.0
        p = V((x * q * r * (k + ear * 0.34), f * h + noise.noise(V((cs * 3, f * 5, sn * 3)) - seed) * 0.03 * smooth_(0.03, 0.2, f), z * q * r * (k - ear * 0.25)))
        p += slump * (f * f * 1.4) + V((0, 0, r * 0.12 * max(0.0, 1 - f * 3.5) * sn))
        return p, fold, near_seam

    def world(p):
        if lying:
            # over on its broad face: the neck forward, flat where it rests, sagging on top
            q = V((p.x, -p.z, p.y - h * 0.46))
            y = q.y + r * 0.74
            if y < r * 0.24:
                y = r * 0.24 - (r * 0.24 - y) * 0.12
            y -= r * 0.24 - (r * 0.24) * 0.12
            y -= r * 0.14 * math.exp(-(q.z / (h * 0.25)) ** 2) * max(0.0, q.y / r)
            q = V((q.x * (1 + 0.1 * max(0.0, 1 - y / r)), max(y, 0.0), q.z))
        else:
            q = V((p.x, max(p.y, 0.0), p.z))
        return c + rot @ q

    rings, shade = [], []
    for f, q, sq in shape:
        row, sh = [], []
        for k, a in enumerate(angs):
            p, fold, seam = local(f, q, sq, a)
            row.append(world(p))
            g = 1.0 - 0.62 * fold - (0.4 if 0.03 < seam < 0.1 else 0.0)
            g *= 0.42 + 0.58 * smooth_(0.0, 0.3, f + noise.noise(V((math.cos(a) * 3, f * 4, math.sin(a) * 3)) + seed) * 0.12)  # dirt at the foot
            g *= 0.9 + 0.2 * noise.noise(V((math.cos(a) * 5, f * 11, math.sin(a) * 5)) - seed)
            sh.append(min(max(g, 0.22), 1.0))
        rings.append(row)
        shade.append(sh)

    # arc lengths for the weave
    girth = [0.0]
    big = rings[len(rings) // 2]
    for k in range(n):
        girth.append(girth[-1] + (big[(k + 1) % n] - big[k]).length)
    off = b.off()
    down = [0.0]
    for i in range(1, len(rings)):
        down.append(down[-1] + (rings[i][0] - rings[i - 1][0]).length)

    def uv_(k, d):
        return girth[k] / WEAVE + off[0], d / WEAVE + off[1]

    def skin(rows, shades, dist, mat="wool", t=tone, flip=False, sharp=0.55):
        m = len(rows)
        way = -1.0 if flip else 1.0
        nrm = [[V((0, 0, 0))] * n for _ in range(m)]
        faces = []
        for i in range(m - 1):
            for k in range(n):
                j = (k + 1) % n
                for tri in (((i, k, k), (i, j, k + 1), (i + 1, j, k + 1)), ((i, k, k), (i + 1, j, k + 1), (i + 1, k, k))):
                    p = [rows[a][e] for a, e, _ in tri]
                    # outwards for rows that climb: (up) x (round)
                    fn = (p[2] - p[0]).cross(p[1] - p[0]) * way
                    if fn.length < 1e-10:
                        continue
                    for a, e, _ in tri:
                        nrm[a][e] = nrm[a][e] + fn
                    faces.append((tri, fn.normalized()))
        for tri, fn in faces:
            pts = [rows[a][e] for a, e, _ in tri]
            ns = [(nrm[a][e].normalized() * (1 - sharp) + fn * sharp).normalized() for a, e, _ in tri]
            uvs = [uv_(u, dist[a]) for a, _, u in tri]
            gr = [shades[a][e] for a, e, _ in tri]
            nn = (pts[1] - pts[0]).cross(pts[2] - pts[0])
            if nn.dot(fn) < 0:
                pts, ns, uvs, gr = pts[::-1], ns[::-1], uvs[::-1], gr[::-1]
            b.face(pts, mat, uv=uvs, normals=ns, tone=t, grime=gr)

    # which way round: the angles run from +x towards +z, which seen from above is clockwise
    skin(rings, shade, down)

    # the bottom
    foot = rings[0]
    if lying or hung:
        under = [foot]
        sh = [shade[0]]
        dist = [0.0]
        for q, dip in ((0.82, 0.035), (0.55, 0.062), (0.25, 0.075)):
            row, s = [], []
            for k, a in enumerate(angs):
                p, _, seam = local(0.0, shape[0][1], shape[0][2], a)
                wr = noise.noise(V((math.cos(a) * 4, q * 6, math.sin(a) * 4)) + seed)
                # the bottom seam runs from ear to ear, so it closes to a ridge along x
                e = V((p.x * (q + (1 - q) * 0.25 * abs(math.cos(a))), -dip * h - (0.012 if seam < 0.1 else 0) + wr * 0.012, p.z * q ** 1.3))
                row.append(world(e) if lying else c + rot @ e)
                s.append(min(1.0, 0.72 + wr * 0.4 - (0.25 if seam < 0.1 else 0.0)))
            under.append(row)
            sh.append(s)
            dist.append((1 - q) * r)
        skin(under, sh, dist, flip=True, sharp=0.35)
        mid = V((0, -0.078 * h, 0))
        mid = world(mid) if lying else c + rot @ mid
        for k in range(n):
            j = (k + 1) % n
            quad(b, [under[-1][k], under[-1][j], mid], "wool", uv=[uv_(k, 0), uv_(k + 1, 0), uv_(k, r)], tone=tone,
                 grime=[sh[-1][k], sh[-1][j], 0.7], want=(mid - world(V((0, h * 0.4, 0)))) if lying else (0, -1, 0))
    else:
        mid = c + rot @ V((0, 0.005, 0))
        for k in range(n):
            j = (k + 1) % n
            quad(b, [foot[k], foot[j], mid], "wool", tone=tone, grime=0.35, want=(0, -1, 0))

    # the mouth above the tie: a ragged ruff
    ruff = [(0.86, 0.19, 0.0), (0.885, 0.215, 0.35), (0.93, 0.32, 0.75), (0.985, 0.4, 1.0)]
    if b.lod:
        ruff = [ruff[0], ruff[-1]]
    ragged = [rnd.uniform(-0.028, 0.022) for _ in range(n)]
    outer, inner, so, si = [], [], [], []
    for f, q, w in ruff:
        row, row_in, s, s2 = [], [], [], []
        for k, a in enumerate(angs):
            pleat = math.sin(a * 6 + phase) * 0.34 * w
            p = V((math.cos(a) * r * q * (1 + pleat) * 1.02, f * h + ragged[k] * w * h / 0.56, math.sin(a) * r * q * (1 + pleat) * 0.86))
            p += slump * (f * f * 1.4) + V((w * w * r * 0.14 * math.cos(phase), 0, w * w * r * 0.14 * math.sin(phase)))
            row.append(world(p))
            axis_p = slump * (f * f * 1.4) + V((0, p.y - (slump * (f * f * 1.4)).y, 0))
            row_in.append(world(axis_p + (p - axis_p) * 0.86 - V((0, 0.004 * w, 0))))
            s.append(max(0.3, 0.92 - max(0.0, -math.sin(a * 6 + phase)) * 0.5 * (0.4 + w)))
            s2.append(0.65 - 0.3 * (1 - w))
        outer.append(row)
        inner.append(row_in)
        so.append(s)
        si.append(s2)
    rd = [down[-1] + i * 0.028 for i in range(len(ruff))]
    skin(outer, so, rd, sharp=0.5)
    if b.lod:
        quad(b, outer[-1], "wool", tone=tone, grime=0.55, want=rot @ (V((0, 0, 1)) if lying else V((0, 1, 0))))
        return
    inner, si, rd = [inner[0], inner[1], inner[3]], [si[0], si[1], si[3]], [rd[0], rd[1], rd[3]]
    skin(inner, si, rd, flip=True, sharp=0.3)
    neck = world(slump * (0.86 ** 2 * 1.4) + V((0, h * 0.892, 0)))
    for k in range(n):
        j = (k + 1) % n
        quad(b, [inner[1][k], inner[1][j], neck], "wool", tone=tone, grime=0.25, want=rot @ (V((0, 0, 1)) if lying else V((0, 1, 0))))

    # the cord: two turns round the neck and two ends hanging
    along = rot @ (V((0, 0, 1)) if lying else V((0, 1, 0)))
    side = along.orthogonal().normalized()
    across = along.cross(side)
    at = world(slump * (0.862 ** 2 * 1.4) + V((0, h * 0.862, 0)))
    turns = [at + along * ((i / 14 - 0.5) * 0.02) + (side * math.cos(TAU * i / 7) + across * math.sin(TAU * i / 7)) * r * 0.232 for i in range(15)]
    tube(b, turns, 0.0065, 3, "straw", tone=0.2, caps=(False, False))
    knot = turns[3]
    for s in (-1, 1):
        out = (knot - at).normalized()
        tube(b, [knot, knot + out * 0.025 + side * s * 0.02 - V((0, 0.02, 0)), knot + out * 0.03 + side * s * 0.035 - V((0, 0.085, 0))],
             [0.0055, 0.005, 0.0038], 3, "straw", tone=0.2, caps=(False, True))

    if not fine:
        return

    # stitches along the two seams
    def stitch(p, q, out):
        d = (q - p).normalized()
        w = d.cross(out).normalized() * 0.0035
        quad(b, [p - w, p + w, q + w, q - w], "straw", tone=0.05, grime=0.55, want=out)

    for seam_k in (0, n // 2):
        for i in range(1, len(rings) - 3):
            for f in (0.25, 0.75):
                p = rings[i][seam_k].lerp(rings[i + 1][seam_k], f)
                axis_p = c + rot @ (V((0, p.y - c.y, 0)))
                out = (rings[i][seam_k] - rings[i][(seam_k + n // 2) % n]).normalized()
                across_ = (rings[i][(seam_k + 1) % n] - rings[i][seam_k - 1]).normalized()
                stitch(p - across_ * 0.012 + out * 0.004, p + across_ * 0.012 + out * 0.004, out)

    # a patch sewn over a hole, a little askew
    k0 = rnd.choice((4, 5, n // 2 + 4, n // 2 + 5))
    i0 = rnd.choice((3, 4, 5))
    centre = c + rot @ V((0, h * 0.4, 0))
    if lying:
        k0, centre = rnd.choice((n // 2 + 4, n // 2 + 5)), world(V((0, h * 0.4, 0)))
    grid = [[rings[i0 + a][k0 + e] for e in range(4)] for a in range(3)]
    lift = [[p + (p - V((centre.x, p.y, centre.z) if not lying else centre)).normalized() * 0.009 for p in row] for row in grid]
    for i in range(2):
        for k in range(3):
            for tri in (((i, k), (i, k + 1), (i + 1, k + 1)), ((i, k), (i + 1, k + 1), (i + 1, k))):
                pts = [lift[a][e] for a, e in tri]
                want = sum(pts, V((0, 0, 0))) / 3 - (V((centre.x, pts[0].y, centre.z)) if not lying else centre)
                quad(b, pts, "linen", uv=[(e * 0.07 / WEAVE, a * 0.07 / WEAVE) for a, e in tri], tone=max(0.05, tone - 0.22),
                     grime=0.85, want=want)
    edge = [lift[0][e] for e in range(4)] + [lift[a][3] for a in (1, 2)] + [lift[2][e] for e in (2, 1, 0)] + [lift[1][0]]
    for p, q in zip(edge, edge[1:] + edge[:1]):
        mid = (p + q) / 2
        out = (mid - (V((centre.x, mid.y, centre.z)) if not lying else centre)).normalized()
        d = (q - p).cross(out).normalized()
        for f in (0.3, 0.7):
            m = p.lerp(q, f) + out * 0.003
            stitch(m - d * 0.01, m + d * 0.01, out)
