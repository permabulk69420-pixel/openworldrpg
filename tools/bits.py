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

from mathutils import Vector  # noqa: E402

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
