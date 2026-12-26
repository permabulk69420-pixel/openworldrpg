"""The inside of the herbalist's house: kits/herb_shop.glb. From the repo root:

    python3 /home/claude/work/hh/bl.py - tools/herb_shop.py [--noao]

Same frame as mage_house() in works.py: +Z is the front, y = 0 the ground, metres. A round stone brewing room in the
tower, and the shop in the thatched cottage east of it. Also writes source/herb_shop_places.json.
"""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import noise

sys.path.insert(0, "tools")
import fine as F  # noqa: E402
import tavern as T  # noqa: E402
import timber  # noqa: E402
from tavern import (bar, block, blob, cloth, col, col_solid, facing, hoop, lathe, surface, tube)  # noqa: E402
from timber import UP, V, smooth01  # noqa: E402

PLACES = Path("source/herb_shop_places.json")
TAU = math.tau
FY = 0.18
# the tower room
CX, CZ, R = -2.25, 0.0, 2.3
TCEIL = 3.10
# the shop
SX0, SX1, SZ0, SZ1 = 0.20, 5.0, -2.2, 2.2
EAVE = 2.50
RIDGE = EAVE + SZ1 * math.tan(math.radians(50))
# openings
ARCH_W, ARCH_SPRING = 0.75, 1.53
DOOR = (-2.68, -1.70, 0.18, 2.08)
LEAF_Z = 2.66
WIN_A, WIN_Y, WIN_R = -0.95, 2.1, 0.24
# fixed places
HEARTH_X = -2.25
FIRE = (HEARTH_X, 0.46, -1.86)
BENCH_TOP = FY + 0.95
COUNTER = (2.35, 2.90, -1.30, 1.30)
CTOP = FY + 1.02
MORTAR = (2.74, CTOP + 0.09, 0.0)
KEEPER = (3.16, FY, 0.0)
RING = (-1.84, 1.13, LEAF_Z - 0.035)

# patches of the food sheet used for dried things, and of the painted sheet for glass, brass and paper
HERB = dict(green=(0, 1024, 512, 1536), sage=(1540, 1040, 2030, 1520), yellow=(1040, 10, 1500, 500), red=(530, 1060, 640, 1200),
            purple=(1030, 520, 1530, 1020), brown=(1540, 1540, 2040, 2040), pale=(20, 1560, 500, 2030), straw=(520, 1540, 1010, 2040))
GLASS = dict(green=(1842, 1364, 1866, 1388), blue=(1574, 1212, 1598, 1236), amber=(1677, 1245, 1701, 1269))
PAPER = (62, 1590, 185, 1712)
BRASS = (1075, 60, 1165, 150)  # a dull olive brown: old brass
T.REAL = False  # crocks and jugs are part of the room here
# Glass is a kit of its own, drawn last. Its colour, and how much of what is behind it is hidden.
TINTS = dict(green=((0.10, 0.26, 0.08), 0.42), amber=((0.42, 0.17, 0.025), 0.48), blue=((0.05, 0.12, 0.34), 0.46), clear=((0.42, 0.50, 0.44), 0.16))
BREWS = dict(red=(0.30, 0.018, 0.018), gold=(0.55, 0.30, 0.03), brown=(0.12, 0.05, 0.018), moss=(0.08, 0.13, 0.025), milk=(0.62, 0.56, 0.42), violet=(0.12, 0.03, 0.16))


# ---------------------------------------------------------------- the round wall


def tp(a, y, r=R):
    """A point of the tower: angle 0 faces +z, positive towards +x."""
    return V((CX + math.sin(a) * r, y, CZ + math.cos(a) * r))


def on_wall(b, a, y=0.0, r=R):
    """A local frame on the tower wall: x along it, +z into the room."""
    p = tp(a, 0, r)
    return b.at(p.x, y, p.z, math.degrees(a) + 180)


def angdist(a, c):
    return abs((a - c + math.pi) % TAU - math.pi)


def hole_at(a):
    """The opening of the tower wall at an angle: (y0, y1) or None."""
    x, z = math.sin(a) * R, math.cos(a) * R
    e = 1e-5
    if x > 0 and abs(z) <= ARCH_W + e:
        return (FY, ARCH_SPRING + math.sqrt(max(0.0, ARCH_W ** 2 - z * z)))
    if z > 0 and DOOR[0] - e <= CX + x <= DOOR[1] + e:
        return (FY, DOOR[3])
    s = ((a - WIN_A + math.pi) % TAU - math.pi) * R
    if abs(s) <= WIN_R + e:
        h = math.sqrt(max(0.0, WIN_R ** 2 - s * s))
        return (WIN_Y - h, WIN_Y + h)
    return None


def tower_soot(p):
    a = math.atan2(p.x - CX, p.z - CZ)
    d = angdist(a, math.pi) * R
    r = 1.0 - 0.3 * smooth01(2.1, 3.1, p.y)
    r *= 1.0 - 0.45 * (1 - smooth01(0.4, 1.9, d)) * smooth01(0.9, 2.3, p.y)
    r *= 0.7 + 0.3 * smooth01(FY, FY + 0.5, p.y)
    return max(0.3, r - 0.14 * max(0.0, noise.noise(p * 1.7)) - 0.08 * max(0.0, noise.noise(p * 5.0)))


def limed(a, y):
    """Above zero where the limewash still holds."""
    p = tp(a, y)
    f = min(0.42, (y - 1.0) * 1.0) + noise.noise(p * 1.5 + V((7, 0, 0))) * 0.9 + noise.noise(p * 5.5) * 0.22
    h = hole_at(a)
    for da in (-0.05, 0.0, 0.05):
        h = h or hole_at(a + da)
    if h and h[0] - 0.1 < y < h[1] + 0.12:
        return -1.0
    return f


def tower_walls(b):
    marks = [TAU * i / 96 for i in range(96)]
    ta = math.acos(ARCH_W / R)
    marks += [ta, math.pi - ta, math.asin((DOOR[0] - CX) / R) % TAU, math.asin((DOOR[1] - CX) / R) % TAU]
    marks += [(WIN_A + WIN_R / R * k) % TAU for k in (-1, -0.75, -0.4, 0, 0.4, 0.75, 1)]
    marks = sorted(marks)
    g = b.group()
    top = TCEIL + 0.05

    def pt(a, y, edge):
        k = 0.0 if edge else max(0.0, noise.noise(tp(a, y) * 3.1)) * 0.045 + noise.noise(tp(a, y) * 9) * 0.006
        return tp(a, y, R + k)

    for i, a0 in enumerate(marks):
        a1 = marks[(i + 1) % len(marks)] + (TAU if i == len(marks) - 1 else 0)
        if a1 - a0 < 1e-4:
            continue
        am = (a0 + a1) / 2
        if hole_at(am):
            h0, h1 = hole_at(a0 + 1e-6), hole_at(a1 - 1e-6)
            h0, h1 = h0 or hole_at(am), h1 or hole_at(am)
            spans = [((h0[1], top), (h1[1], top), (True, False))]
            if h0[0] > FY + 0.01:
                spans.append(((FY - 0.04, h0[0]), (FY - 0.04, h1[0]), (False, True)))
        else:
            spans = [((FY - 0.04, top), (FY - 0.04, top), (False, False))]
        for (l0, u0), (l1, u1), (elo, ehi) in spans:
            n = max(1, math.ceil(max(u0 - l0, u1 - l1) / 0.2))
            for j in range(n):
                f0, f1 = j / n, (j + 1) / n
                q = [(a0, l0 + (u0 - l0) * f0, (elo and j == 0) or (ehi and j == n - 1)),
                     (a1, l1 + (u1 - l1) * f0, (elo and j == 0) or (ehi and j == n - 1)),
                     (a1, l1 + (u1 - l1) * f1, (elo and j + 1 == 0) or (ehi and j + 1 == n)),
                     (a0, l0 + (u0 - l0) * f1, ehi and j + 1 == n)]
                pts = [pt(a, y, e) for a, y, e in q]
                mid = sum(pts, V((0, 0, 0))) / 4
                facing(b, pts, "rubble", V((CX, mid.y, CZ)) - mid, uv=[(a * R / 1.6, y / 1.6) for a, y, _ in q],
                       grime=[tower_soot(p) for p in pts], tone=0.5, group=g)
    # limewash, its edges cut along where it has flaked off
    na, ny = 180, int((TCEIL - 0.4) / 0.085)
    vals = [[limed(TAU * i / na, 0.4 + (TCEIL - 0.4) * j / ny) for j in range(ny + 1)] for i in range(na)]
    g = b.group()
    for i in range(na):
        for j in range(ny):
            corner = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            v = [vals[a % na][c] for a, c in corner]
            if max(v) <= 0:
                continue
            poly = []
            for k in range(4):
                (a, c), (d, e) = corner[k], corner[(k + 1) % 4]
                va, vd = v[k], v[(k + 1) % 4]
                if va > 0:
                    poly.append((a, c))
                if (va > 0) != (vd > 0):
                    f = va / (va - vd)
                    poly.append((a + (d - a) * f, c + (e - c) * f))
            if len(poly) < 3:
                continue
            q = [(TAU * a / na, 0.4 + (TCEIL - 0.4) * c / ny) for a, c in poly]
            pts = [tp(a, y, R - 0.008 + max(0.0, noise.noise(tp(a, y) * 3.1)) * 0.03) for a, y in q]
            mid = sum(pts, V((0, 0, 0))) / len(pts)
            facing(b, pts, "lime", V((CX, mid.y, CZ)) - mid, uv=[(a * R / 2.5, y / 2.5) for a, y in q],
                   grime=[tower_soot(p) * 0.93 for p in pts], tone=0.4, group=g)
    # stones standing proud where the wall is bare
    got = []
    tries = 0
    while len(got) < 164 and tries < 5000:
        tries += 1
        a, y = b.rng.random() * TAU, FY + 0.06 + b.rng.random() ** 1.7 * 2.7
        rx, ry = b.rng.uniform(0.07, 0.17), b.rng.uniform(0.045, 0.09)
        if limed(a, y) > -0.12 or any(limed(a + s * rx / R, y) > 0.1 for s in (-1, 1)) or hole_at(a) and y < hole_at(a)[1] + 0.2:
            continue
        if any(angdist(a, c) * R < (rx + w) * 0.9 and abs(y - d) < (ry + h) * 0.9 for c, d, w, h in got):
            continue
        got.append((a, y, rx, ry))
        with on_wall(b, a):
            blob(b, (0, y, -0.012), rx, ry, b.rng.uniform(0.028, 0.045), "rubble", 9, 5, 0.14, power=0.65,
                 tone=b.tone(0.2, 0.5), grime=tower_soot(tp(a, y)) * 0.95)
    # the round window: a splayed stone reveal and the pane
    out = V((math.sin(WIN_A), 0, math.cos(WIN_A)))
    side = V((math.cos(WIN_A), 0, -math.sin(WIN_A)))
    c = tp(WIN_A, WIN_Y)
    n = 20
    ring = lambda r, d: [c + out * d + side * math.cos(TAU * k / n) * r + UP * math.sin(TAU * k / n) * r for k in range(n)]
    i_, o_ = ring(WIN_R + 0.02, -0.02), ring(WIN_R * 0.8, 0.24)
    for k in range(n):
        j = (k + 1) % n
        q = [i_[k], i_[j], o_[j], o_[k]]
        facing(b, q, "ashlar", c + out * 0.1 - (i_[k] + o_[j]) / 2, tone=0.6, grime=0.85)
    facing(b, ring(WIN_R * 0.82, 0.235), "lime", -out, glow=1.0, tone=0.55)
    for k in range(n):
        a0, a1 = TAU * k / n, TAU * (k + 1) / n
        p = lambda a: c - out * 0.005 + side * math.cos(a) * (WIN_R + 0.04) + UP * math.sin(a) * (WIN_R + 0.04)
        bar(b, p(a0), p(a1), 0.085, 0.07, "ashlar", 0.012, up=out, grime=0.85, tone=b.tone(0.1))
    for d in (side, UP):
        tube(b, [c + out * 0.2 - d * WIN_R * 0.82, c + out * 0.2 + d * WIN_R * 0.82], 0.009, 6, "iron", tone=0.3)
    T.EXTRA.setdefault("windows", []).append(dict(centre=[round(v, 3) for v in c + out * 0.235],
                                                  facing=[round(v, 3) for v in -out], size=[0.38, 0.38]))
    # collision: fifteen flat pieces, leaving the arch and the door open
    arcs = [(DOOR, math.asin((DOOR[1] - CX) / R), ta), (None, math.pi - ta, TAU + math.asin((DOOR[0] - CX) / R))]
    for _, a, e in arcs:
        k = max(1, math.ceil((e - a) / 0.42))
        for i in range(k):
            p, q = a + (e - a) * i / k, a + (e - a) * (i + 1) / k
            col_solid(b, [tp(p, FY, R - 0.02), tp(q, FY, R - 0.02), tp(q, FY, R + 0.3), tp(p, FY, R + 0.3)],
                      [tp(p, TCEIL, R - 0.02), tp(q, TCEIL, R - 0.02), tp(q, TCEIL, R + 0.3), tp(p, TCEIL, R + 0.3)])


def prism(b, lo, hi, mat, tone=0.5, grime=1.0, c=0.008):
    """A stone or board between two four-cornered ends, shrunk a little for the joint."""
    pts = [V(p) for p in lo] + [V(p) for p in hi]
    mid = sum(pts, V((0, 0, 0))) / 8
    pts = [p + (mid - p).normalized() * c for p in pts]
    lo, hi = pts[:4], pts[4:]
    for q in [lo, hi] + [[lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]] for i in range(4)]:
        m = sum(q, V((0, 0, 0))) / 4
        facing(b, q, mat, m - mid, tone=tone, grime=grime)


def arch(b):
    """The way through: dressed jambs and a round head between the tower and the shop."""
    xc = lambda z: CX + math.sqrt(R * R - z * z)  # the tower's face at a z
    front = SX0 + 0.03

    def piece(p0, p1, q0, q1):
        # p: on the opening, q: outer edge; each (y, z)
        lo = [(xc(z) - 0.035, y, z) for y, z in (p0, p1, q1, q0)]
        hi = [(front, y, z) for y, z in (p0, p1, q1, q0)]
        prism(b, lo, hi, "ashlar", tone=b.tone(0.18, 0.55), grime=0.9)

    for s in (-1, 1):
        y = FY - 0.01
        k = 0
        while y < ARCH_SPRING - 0.02:
            h = min(b.rng.uniform(0.24, 0.36), ARCH_SPRING - y)
            if ARCH_SPRING - y - h < 0.14:
                h = ARCH_SPRING - y
            w = 0.27 if k % 2 else 0.17
            piece((y, s * ARCH_W), (y + h, s * ARCH_W), (y, s * (ARCH_W + w)), (y + h, s * (ARCH_W + w)))
            y += h
            k += 1
    n = 11
    for i in range(n):
        a0, a1 = math.pi * i / n, math.pi * (i + 1) / n
        ro = ARCH_W + (0.23 if i != n // 2 else 0.29)
        P = lambda a, r: (ARCH_SPRING + math.sin(a) * r, math.cos(a) * r)
        piece(P(a0, ARCH_W), P(a1, ARCH_W), P(a0, ro), P(a1, ro))
    # lime in and behind the joints
    path = [(FY, ARCH_W + 0.03)] + [(ARCH_SPRING + math.sin(math.pi * i / 22) * (ARCH_W + 0.03), math.cos(math.pi * i / 22) * (ARCH_W + 0.03))
                                    for i in range(23)] + [(FY, -ARCH_W - 0.03)]
    for (y0, z0), (y1, z1) in zip(path, path[1:]):
        q = [(xc(z0) - 0.02, y0, z0), (front - 0.01, y0, z0), (front - 0.01, y1, z1), (xc(z1) - 0.02, y1, z1)]
        ym = (y0 + y1) / 2
        facing(b, q, "lime", V((0, min(ym, ARCH_SPRING) - ym, -(z0 + z1) / 2)), tone=0.4, grime=0.75)
        out = lambda y, z, r: (y, z * r) if y <= ARCH_SPRING else (ARCH_SPRING + (y - ARCH_SPRING) * r, z * r)
        r = (ARCH_W + 0.32) / (ARCH_W + 0.03)
        (y2, z2), (y3, z3) = out(y0, z0, r), out(y1, z1, r)
        for x, way in ((lambda z: xc(z) - 0.008, -1), (lambda z: SX0 + 0.006, 1)):
            facing(b, [(x(z), y, z) for y, z in ((y0, z0), (y1, z1), (y3, z3), (y2, z2))], "lime", V((way, 0, 0)), tone=0.4, grime=0.75)
    # the sill stone of the way through
    T.stone_top(b, -0.1, 0.24, -0.74, 0.0, FY + 0.008, "ashlar")
    T.stone_top(b, -0.1, 0.24, 0.0, 0.74, FY + 0.006, "ashlar")


def round_flag(b, x0, x1, z0, z1, y):
    """One worn flag, cut to the round of the tower where it meets the wall."""
    nx, nz = max(2, int((x1 - x0) / 0.17)), max(2, int((z1 - z0) / 0.17))
    tone, lift, off, g = b.tone(0.22), b.rng.uniform(-0.004, 0.003), b.off(), b.group()

    def pt(i, j):
        x, z = x0 + (x1 - x0) * i / nx, z0 + (z1 - z0) * j / nz
        edge = i in (0, nx) or j in (0, nz)
        if edge:
            x += noise.noise(V((x * 7, 1, z * 7))) * 0.03
            z += noise.noise(V((x * 7, 2, z * 7))) * 0.03
        d = math.hypot(x - CX, z - CZ)
        if d > R + 0.08:
            x, z = CX + (x - CX) * (R + 0.08) / d, CZ + (z - CZ) * (R + 0.08) / d
        return V((x, y + lift + noise.noise(V((x * 4, 0, z * 4))) * 0.006 - (0.01 if edge else 0.0), z))

    rim = [(i, 0) for i in range(nx + 1)] + [(nx, j) for j in range(1, nz + 1)] + [(i, nz) for i in range(nx - 1, -1, -1)] + \
          [(0, j) for j in range(nz - 1, 0, -1)]
    for i in range(nx):
        for j in range(nz):
            idx = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            pts = [pt(*k) for k in idx]
            facing(b, pts, "flag", UP, uv=[(p.x / 1.5 + off[0], p.z / 1.5 + off[1]) for p in pts],
                   grime=[(0.72 if k[0] in (0, nx) or k[1] in (0, nz) else 0.95 - 0.28 * max(0.0, noise.noise(pt(*k) * 2.3)))
                          for k in idx], tone=tone, group=g)
    mid = pt(nx // 2, nz // 2)
    for a, c in zip(rim, rim[1:] + rim[:1]):
        p, q = pt(*a), pt(*c)
        d = (p + q) / 2 - mid
        facing(b, [p, q, q - V((0, 0.02, 0)), p - V((0, 0.02, 0))], "flag", V((d.x, 0, d.z)), tone=tone - 0.1, grime=0.5)


def tower_floor(b):
    z = CZ - R
    while z < CZ + R - 0.02:
        d = min(b.rng.uniform(0.38, 0.62), CZ + R - z)
        if CZ + R - z - d < 0.22:
            d = CZ + R - z
        near = 0.0 if z < CZ < z + d else min(abs(z - CZ), abs(z + d - CZ))
        half = math.sqrt(max(0.05, R * R - near * near))
        x = CX - half - 0.03
        while x < CX + half:
            w = min(b.rng.uniform(0.34, 0.85), CX + half + 0.03 - x)
            if CX + half + 0.03 - x - w < 0.24:
                w = CX + half + 0.03 - x
            round_flag(b, x + 0.009, x + w - 0.009, z + 0.009, z + d - 0.009, FY)
            x += w
        z += d


def tower_ceiling(b):
    x = CX - R - 0.1
    while x < 0.1:
        wd = min(b.rng.uniform(0.22, 0.32), 0.1 - x)
        d = min(abs(x - CX), abs(x + wd - CX)) if not x < CX < x + wd else 0.0
        hz = math.sqrt(max(0.05, (R + 0.12) ** 2 - d * d))
        tn = b.tone(0.18, 0.4)
        strip = b.rng.randrange(9)
        n = max(2, int(hz * 2 / 0.35))
        g = b.group()
        zs = [-hz + 2 * hz * i / n for i in range(n + 1)]
        for i in range(n):
            q = [(x + 0.004, TCEIL, zs[i]), (x + wd - 0.004, TCEIL, zs[i]), (x + wd - 0.004, TCEIL, zs[i + 1]), (x + 0.004, TCEIL, zs[i + 1])]
            facing(b, q, "boards", (0, -1, 0), uv=[((strip + (0.04 if p[0] < x + wd / 2 else 0.96)) / 9, p[2] / 2.0) for p in q], tone=tn,
                   grime=[0.62 - 0.22 * max(0, 1 - math.hypot(p[0] - HEARTH_X, p[2] + 2.0) / 1.8) for p in q], group=g)
        x += wd
    facing(b, [(-4.8, TCEIL + 0.015, -2.6), (0.15, TCEIL + 0.015, -2.6), (0.15, TCEIL + 0.015, 2.6), (-4.8, TCEIL + 0.015, 2.6)], "coal", (0, -1, 0), grime=0.3)
    for z in (-1.55, -0.52, 0.52):
        h = math.sqrt((R + 0.1) ** 2 - z * z)
        bar(b, (CX - h, TCEIL - 0.11, z), (min(CX + h, 0.2), TCEIL - 0.11, z), 0.2, 0.22, "beam", 0.032, segs=14, adze=0.012, grime=0.75, tone=0.42,
            sag=0.012)
    # a short beam beside the trap, another beyond it
    bar(b, (CX - 1.5, TCEIL - 0.09, 1.6), (-1.22, TCEIL - 0.09, 1.6), 0.16, 0.18, "beam", 0.025, segs=6, adze=0.008, grime=0.75)
    # the trapdoor, shut
    x0, x1, z0, z1 = -1.18, -0.48, 0.86, 1.56
    y = TCEIL - 0.022
    for i in range(4):
        a, c = x0 + (x1 - x0) * i / 4, x0 + (x1 - x0) * (i + 1) / 4
        bar(b, ((a + c) / 2, y, z0 + 0.02), ((a + c) / 2, y, z1 - 0.02), c - a - 0.008, 0.04, "plank", 0.008, segs=3, tone=b.tone(0.12, 0.45), grime=0.8)
    for p, q in (((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))):
        bar(b, (p[0], TCEIL - 0.04, p[1]), (q[0], TCEIL - 0.04, q[1]), 0.08, 0.08, "beam", 0.014, segs=3, grime=0.8)
    for z in (z0 + 0.18, z1 - 0.18):
        bar(b, (x0 - 0.02, y - 0.024, z), (x0 + 0.5, y - 0.024, z), 0.05, 0.01, "iron", 0.002, taper=0.5, tone=0.35)
    hoop(b, (x1 - 0.16, y - 0.028, (z0 + z1) / 2), 0.05, 0.008, "iron", 16, sect=5)


def ladder(b):
    foot, top = V((-1.12, FY, 0.95)), V((-0.66, TCEIL - 0.02, 1.33))
    across = V((0.643, 0, -0.766))
    for s in (-1, 1):
        o = across * s * 0.24
        bar(b, foot + o, top + o, 0.055, 0.11, "beam", 0.014, up=(0.766, 0, 0.643), segs=8, adze=0.005, tone=0.45)
    n = 10
    for i in range(1, n + 1):
        p = foot.lerp(top, i / (n + 0.6))
        bar(b, p - across * 0.235, p + across * 0.235, 0.11, 0.04, "plank", 0.01, up=(0, 1, 0), segs=4, tone=b.tone(0.14, 0.55),
            sag=0.006)
    col(b, -1.3, -0.45, FY, 2.4, 0.68, 1.6)


# ---------------------------------------------------------------- the way in


def door(b):
    x0, x1, y0, y1 = DOOR
    zl = LEAF_Z
    za = lambda x: math.sqrt(R * R - (x - CX) ** 2)
    for x, s in ((x0, -1), (x1, 1)):
        y = FY - 0.02
        k = 0
        while y < y1 - 0.02:
            h = min(b.rng.uniform(0.25, 0.4), y1 - y)
            if y1 - y - h < 0.12:
                h = y1 - y
            w = 0.2 if k % 2 else 0.13
            xa, xb = x + s * w, x
            lo = [(xa, y, za(xa) - 0.025), (xb, y, za(xb) - 0.025), (xb, y, zl + 0.07), (xa, y, zl + 0.07)]
            prism(b, lo, [(p[0], y + h, p[2]) for p in lo], "ashlar", tone=b.tone(0.18, 0.55), grime=0.85)
            y += h
            k += 1
        col(b, x, x + s * 0.2, FY, y1, 2.22, zl + 0.1)
        e = x + s * 0.03
        facing(b, [(e, FY, 2.2), (e, FY, zl + 0.075), (e, y1 + 0.02, zl + 0.075), (e, y1 + 0.02, 2.2)], "coal", (-s, 0, 0), grime=0.4)
    # the lintel, and the dressed stone under the passage's roof
    bar(b, (x0 - 0.22, y1 + 0.095, za(x0) + 0.03), (x1 + 0.22, y1 + 0.095, za(x1) + 0.03), 0.16, 0.19, "beam", 0.025, segs=8, adze=0.008, grime=0.85)
    facing(b, [(x0 - 0.05, y1 + 0.004, 2.18), (x1 + 0.05, y1 + 0.004, 2.18), (x1 + 0.05, y1 + 0.004, zl + 0.08), (x0 - 0.05, y1 + 0.004, zl + 0.08)],
           "ashlar", (0, -1, 0), grime=0.55)
    facing(b, [(x0 - 0.1, 0.05, zl + 0.075), (x1 + 0.1, 0.05, zl + 0.075), (x1 + 0.1, y1 + 0.1, zl + 0.075), (x0 - 0.1, y1 + 0.1, zl + 0.075)],
           "coal", (0, 0, -1), grime=0.25)
    T.stone_top(b, x0 - 0.01, x1 + 0.01, 2.19, zl + 0.06, FY + 0.006, "ashlar")
    # one plank leaf
    w = (x1 - x0 - 0.01) / 5
    for i in range(5):
        u = x0 + 0.005 + w * (i + 0.5)
        bar(b, (u, FY + 0.012, zl + 0.028), (u, y1 - 0.006, zl + 0.028), w - 0.006, 0.054, "boards", 0.008, up=(0, 0, 1), segs=8, adze=0.0025,
            tone=b.tone(0.14, 0.44), grime=0.9)
    # ledges and a brace
    for y in (FY + 0.24, 1.55):
        bar(b, (x0 + 0.05, y, zl - 0.012), (x1 - 0.05, y, zl - 0.012), 0.13, 0.028, "plank", 0.006, up=(0, 0, 1), segs=4, tone=0.5)
        for i in range(5):
            lathe(b, (x0 + 0.005 + w * (i + 0.5), y, zl - 0.026), [(0.012, 0), (0.008, 0.006), (0, 0.008)], 8, "iron", axis=(0, 0, -1), tone=0.45)
    bar(b, (x0 + 0.08, FY + 0.34, zl - 0.01), (x1 - 0.1, 1.45, zl - 0.01), 0.11, 0.024, "plank", 0.006, up=(0, 0, 1), segs=4, tone=0.46)
    # strap hinges on the west side
    for y in (FY + 0.24, 1.55):
        bar(b, (x0, y, zl - 0.033), (x0 + 0.72, y, zl - 0.033), 0.06, 0.012, "iron", 0.003, up=(0, 0, 1), taper=0.5, tone=0.35)
        lathe(b, (x0 + 0.72, y, zl - 0.033), [(0.028, -0.006), (0.028, 0.006), (0.0, 0.009)], 10, "iron", axis=(0, 0, -1), tone=0.35)
        tube(b, [(x0 + 0.014, y - 0.07, zl - 0.04), (x0 + 0.014, y + 0.07, zl - 0.04)], 0.016, 10, "iron", tone=0.3)
    # the ring's plate and staple; the ring itself is the game's
    rx, ry, rz = RING
    sy = ry + 0.075
    lathe(b, (rx, sy, zl), [(0.043, 0), (0.04, 0.005), (0.022, 0.007), (0.014, 0.012), (0, 0.013)], 20, "iron", axis=(0, 0, -1), tone=0.3)
    for k in range(6):
        a = TAU * k / 6 + 0.5
        lathe(b, (rx + math.cos(a) * 0.031, sy + math.sin(a) * 0.031, zl - 0.004), [(0.0055, 0), (0.004, 0.004), (0, 0.005)], 6, "iron",
              axis=(0, 0, -1), tone=0.5)
    tube(b, [(rx - 0.012, sy - 0.002, zl - 0.008), (rx - 0.012, sy + 0.006, rz), (rx, sy + 0.012, rz - 0.004), (rx + 0.012, sy + 0.006, rz),
             (rx + 0.012, sy - 0.002, zl - 0.008)], 0.0045, 7, "iron", tone=0.35)
    col(b, x0 - 0.05, x1 + 0.05, FY, y1, zl - 0.01, zl + 0.2)


# ---------------------------------------------------------------- the shop's shell


def daub_soot(p):
    r = 1.0 - 0.22 * smooth01(1.9, 2.9, p.y) - 0.18 * smooth01(3.0, 5.0, p.y)
    r *= 0.7 + 0.3 * smooth01(FY, FY + 0.45, p.y)
    return max(0.4, r - 0.15 * max(0.0, noise.noise(p * 1.9)) - 0.07 * max(0.0, noise.noise(p * 6.0)))


def shop_window(b, w, x, sill, wide, high, parchment=False):
    u = w.u(x, w.a.z)
    n = len(b.faces)
    T.window(b, w, u, sill, wide, high, 0.28, 0.13, mat="daub")
    if parchment:  # no lead: two wooden bars hold the skin
        b.faces[n:] = [f for f in b.faces[n:] if f[4] != "iron"]
        o = -0.228
        bar(b, w.pt(u - wide / 2, sill + high * 0.5, o), w.pt(u + wide / 2, sill + high * 0.5, o), 0.022, 0.018, "beam", 0.003, up=UP, tone=0.45)
        for s in (-0.25, 0.25):
            bar(b, w.pt(u + s * wide, sill, o), w.pt(u + s * wide, sill + high, o), 0.02, 0.016, "beam", 0.003, up=w.n, tone=0.45)
    return T.window_hole(u, sill, wide, high, 0.13)


def post(b, x, z, y0, y1, w=0.16, d=0.09, up=(0, 0, 1), tone=0.45):
    bar(b, (x, y0, z), (x, y1, z), w, d, "beam", 0.018, up=up, segs=max(2, int((y1 - y0) / 0.35)), adze=0.007, tone=tone,
        grime=0.9)


def shop_walls(b):
    front = T.Face((SX1, SZ1), (SX0, SZ1), FY - 0.04, EAVE)
    back = T.Face((SX0, SZ0), (SX1, SZ0), FY - 0.04, EAVE)
    east = T.Face((SX1, SZ0), (SX1, SZ1), FY - 0.04, EAVE)
    west = T.Face((SX0, SZ1), (SX0, SZ0), FY - 0.04, EAVE)
    hf = [shop_window(b, front, 1.75, 0.95, 0.95, 0.75), shop_window(b, front, 3.55, 1.0, 0.55, 0.6, True)]
    hb = [shop_window(b, back, 2.0, 1.0, 0.6, 0.6)]
    front.draw(b, "daub", hf, grime=daub_soot, tone=0.56)
    back.draw(b, "daub", hb, grime=daub_soot, tone=0.56)
    east.draw(b, "daub", grime=daub_soot, tone=0.5)
    # the west wall and both gables, column by column (the arch and the roof slope)
    slope = lambda z: EAVE + (SZ1 - abs(z)) * math.tan(math.radians(50)) + 0.14
    zs = sorted({SZ0 + i * 0.2 for i in range(23)} | {0.0, -ARCH_W, ARCH_W} | {ARCH_W * math.cos(math.pi * i / 16) for i in range(17)})
    for x, way in ((SX0, 1), (SX1, -1)):
        g = b.group()
        for z0, z1 in zip(zs, zs[1:]):
            if z1 - z0 < 1e-4:
                continue
            zm = (z0 + z1) / 2
            opening = x == SX0 and abs(zm) < ARCH_W
            head = lambda z: ARCH_SPRING + math.sqrt(max(0.0, ARCH_W ** 2 - z * z))
            if x == SX1:
                l0 = l1 = EAVE
            else:
                l0, l1 = (head(z0), head(z1)) if opening else (FY - 0.04, FY - 0.04)
            u0, u1 = slope(z0), slope(z1)
            n = max(1, math.ceil(max(u0 - l0, u1 - l1) / 0.3))
            for j in range(n):
                f0, f1 = j / n, (j + 1) / n
                q = [V((x, l0 + (u0 - l0) * f0, z0)), V((x, l1 + (u1 - l1) * f0, z1)), V((x, l1 + (u1 - l1) * f1, z1)), V((x, l0 + (u0 - l0) * f1, z0))]
                facing(b, q, "daub", (way, 0, 0), uv=[(p.z / 2.5, p.y / 2.5) for p in q], grime=[daub_soot(p) for p in q], tone=0.54, group=g)
    # timber: corner and wall posts, rails, braces
    for x in (SX0 + 0.06, 0.86, 2.62, 4.22, SX1 - 0.06):
        for z in (SZ1 - 0.02, SZ0 + 0.02):
            post(b, x, z, FY, EAVE)
    for z in (SZ1 - 0.01, SZ0 + 0.01):
        bar(b, (SX0, EAVE - 0.03, z), (SX1, EAVE - 0.03, z), 0.13, 0.15, "beam", 0.022, segs=14, adze=0.007, grime=0.8)
    for s, z in ((1, SZ1 - 0.015), (-1, SZ0 + 0.015)):
        for a, e in (((0.3, 1.78), (0.82, 2.38)), ((4.93, 1.6), (4.3, 2.38)), ((2.66, 1.85), (3.1, 2.38))):
            bar(b, (a[0], a[1], z), (e[0], e[1], z), 0.1, 0.05, "beam", 0.012, up=(0, 0, 1), segs=5, adze=0.006, sag=0.02, grime=0.9)
    # west wall
    for z in (SZ0 + 0.08, -1.2, 1.2, SZ1 - 0.08):
        bar(b, (SX0 + 0.015, FY, z), (SX0 + 0.015, EAVE + 0.1, z), 0.14, 0.07, "beam", 0.016, up=(1, 0, 0), segs=7, adze=0.006, grime=0.9)
    bar(b, (SX0 + 0.02, EAVE + 0.14, -1.95), (SX0 + 0.02, EAVE + 0.14, 1.95), 0.16, 0.08, "beam", 0.018, up=(1, 0, 0), segs=12, adze=0.008, grime=0.8)
    bar(b, (SX0 + 0.015, EAVE + 0.2, 0), (SX0 + 0.015, RIDGE - 0.15, 0), 0.14, 0.07, "beam", 0.016, up=(1, 0, 0), segs=6, adze=0.006, grime=0.75)
    for s in (-1, 1):
        bar(b, (SX0 + 0.012, EAVE + 0.2, s * 1.35), (SX0 + 0.012, 3.95, s * 0.06), 0.1, 0.05, "beam", 0.012, up=(1, 0, 0), segs=5, adze=0.005, grime=0.8)
    # east gable
    bar(b, (SX1 - 0.02, EAVE + 0.02, SZ0), (SX1 - 0.02, EAVE + 0.02, SZ1), 0.14, 0.08, "beam", 0.018, up=(1, 0, 0), segs=12, adze=0.008, grime=0.85)
    for z in (-0.9, 0.0, 0.9):
        bar(b, (SX1 - 0.015, EAVE + 0.08, z), (SX1 - 0.015, slope(z) - 0.12, z), 0.11, 0.06, "beam", 0.014, up=(1, 0, 0), segs=5, adze=0.006, grime=0.8)
    # collision
    col(b, SX0, SX1, FY, 2.8, SZ1, SZ1 + 0.3)
    col(b, SX0, SX1, FY, 2.8, SZ0 - 0.3, SZ0)
    col(b, SX1, SX1 + 0.3, FY, 2.8, SZ0, SZ1)
    for s in (-1, 1):
        col(b, SX0 - 0.3, SX0 + 0.02, FY, 2.8, s * ARCH_W, s * (SZ1 + 0.1))
    col(b, -0.1, 0.22, 2.25, 2.8, -ARCH_W, ARCH_W)


def roof(b):
    """Seen from below: thatch on battens, rafters, purlins and the ridge."""
    ln = math.hypot(SZ1, RIDGE - EAVE)
    for s in (-1, 1):
        o = V((SX0 - 0.03, EAVE, s * (SZ1 + 0.012)))
        up = V((0, RIDGE - EAVE, -s * SZ1)).normalized()
        inn = V((0, -SZ1, -s * (RIDGE - EAVE))).normalized()
        surface(b, o - up * 0.06 - inn * 0.015, (1, 0, 0), up, SX1 - SX0 + 0.06, ln + 0.1, "thatch", inn, 0.2, wave=0.035,
                grime=lambda p: 0.68 - 0.18 * smooth01(3.5, 5.1, p.y) - 0.12 * max(0.0, noise.noise(p * 3)), tone=0.45)
        v = 0.2
        while v < ln - 0.1:  # battens
            p = o + up * v + inn * 0.02
            bar(b, p, p + V((SX1 - SX0, 0, 0)), 0.035, 0.028, "plank", 0.006, up=inn, segs=8, adze=0.004, tone=b.tone(0.15, 0.4), grime=0.7,
                ends=(False, False))
            v += 0.27
        x = SX0 + 0.12
        while x < SX1:
            p = V((x, EAVE, s * SZ1)) + inn * 0.075
            bar(b, p, p + up * (ln - 0.06), 0.1, 0.09, "beam", 0.018, up=inn, segs=9, adze=0.008, grime=0.72, tone=0.45)
            x += 0.665
        p = V((SX0, EAVE, s * SZ1)) + up * ln * 0.52 + inn * 0.16
        bar(b, p, p + V((SX1 - SX0, 0, 0)), 0.11, 0.1, "beam", 0.02, up=inn, segs=16, adze=0.009, grime=0.75)
    bar(b, (SX0, RIDGE - 0.2, 0), (SX1, RIDGE - 0.2, 0), 0.12, 0.16, "beam", 0.022, segs=16, adze=0.009, grime=0.65)
    for x in (1.25, 3.62):  # tie beams, with their king posts
        bar(b, (x, 2.43, SZ0), (x, 2.43, SZ1), 0.17, 0.17, "beam", 0.028, segs=18, adze=0.011, sag=0.012, grime=0.85, tone=0.45)
        bar(b, (x, 2.5, 0), (x, RIDGE - 0.24, 0), 0.13, 0.13, "beam", 0.022, up=(0, 0, 1), segs=8, adze=0.008, grime=0.75)
        for s in (-1, 1):
            bar(b, (x, 3.2, s * 0.05), (x, 3.95, s * 0.9), 0.09, 0.09, "beam", 0.015, up=(1, 0, 0), segs=4, adze=0.006, grime=0.75)


def shop_floor(b):
    old = (T.X0, T.X1, T.Z0, T.Z1)
    T.X0, T.X1, T.Z0, T.Z1 = SX0, SX1, SZ0, SZ1
    T.boards_floor(b, SX0 + 0.03, SX1, SZ0, SZ1, FY, wave=0.004, lifted=0.03)
    T.X0, T.X1, T.Z0, T.Z1 = old
    facing(b, [(-5.0, FY - 0.045, -2.9), (5.3, FY - 0.045, -2.9), (5.3, FY - 0.045, 2.9), (-5.0, FY - 0.045, 2.9)], "coal", UP, grime=0.3)
    col(b, -4.9, 5.2, -0.2, FY, -2.6, 2.9)
    col(b, -4.9, 0.2, TCEIL, TCEIL + 0.2, -2.6, 2.6)


def litter(b):
    """Bits of stalk, leaf and petal trodden into the floor."""
    def bit(x, z):
        a = b.rng.random() * TAU
        ln = b.rng.uniform(0.012, 0.05)
        d = V((math.cos(a), 0, math.sin(a))) * ln
        s = V((-d.z, 0, d.x)) * b.rng.uniform(0.08, 0.4)
        p = V((x, FY + b.rng.uniform(0.004, 0.009), z))
        key = b.rng.choice(("straw", "straw", "brown", "brown", "green", "sage", "yellow"))
        facing(b, [p - d, p + s, p + d, p - s], "food", UP, uv=T.uv_in(HERB[key], [(0, .5), (.5, 1), (1, .5), (.5, 0)]), tone=b.tone(0.2, 0.4), grime=0.8)

    for x, z, rx, rz, n in ((0.7, -1.6, 0.4, 0.4, 130), (1.7, -1.7, 0.4, 0.3, 90), (3.6, 0.0, 0.8, 1.2, 230), (1.2, 1.7, 0.7, 0.3, 90),
                            (-4.0, 1.4, 0.4, 0.4, 90), (-3.6, 0.0, 0.3, 0.8, 140), (-2.2, -1.2, 0.7, 0.4, 130), (-1.2, -1.2, 0.4, 0.4, 70),
                            (1.3, 0.0, 1.0, 1.4, 120)):
        for _ in range(n):
            px, pz = x + b.rng.gauss(0, rx * 0.6), z + b.rng.gauss(0, rz * 0.6)
            if (SX0 < px < SX1 - 0.3 and abs(pz) < 2.1) or math.hypot(px - CX, pz) < 2.2:
                bit(px, pz)


# ---------------------------------------------------------------- the hearth


def embers(b):
    x0, y, z0 = FIRE
    top = y - 0.04
    g = b.group()

    def ash(i, j):
        r, q = i / 8, TAU * j / 24
        p = V((x0 + math.cos(q) * r * 0.42, 0, z0 + math.sin(q) * r * 0.27))
        return V((p.x, top + (1 - r * r) * 0.05 + noise.noise(p * 14) * 0.012 * (1 - r), p.z))

    for i in range(8):
        for j in range(24):
            q = [ash(i, j), ash(i + 1, j), ash(i + 1, j + 1), ash(i, j + 1)]
            if i == 0:
                q = q[:3]
            facing(b, q, "coal" if i < 3 and b.rng.random() < 0.35 else "lime", UP, tone=b.tone(0.12, 0.3), grime=b.rng.uniform(0.4, 0.75), group=g)
    for _ in range(90):
        a, r = b.rng.random() * TAU, b.rng.random() ** 0.7
        blob(b, (x0 + math.cos(a) * r * 0.36, top + 0.028, z0 + math.sin(a) * r * 0.22), b.rng.uniform(0.01, 0.026), b.rng.uniform(0.006, 0.016),
             b.rng.uniform(0.01, 0.026), "coal", 6, 4, 0.3)
    for i, (a, c, r) in enumerate((((-0.34, 0.075, -0.1), (0.3, 0.07, -0.02), 0.052), ((-0.28, 0.072, 0.12), (0.35, 0.07, 0.06), 0.044),
                                   ((-0.16, 0.14, 0.15), (0.14, 0.13, -0.14), 0.042))):
        a, c = V((x0, top, z0)) + V(a), V((x0, top, z0)) + V(c)
        pts = [a.lerp(c, k / 6) + V((0, b.rng.uniform(-0.006, 0.006), b.rng.uniform(-0.008, 0.008))) for k in range(7)]
        radii = [r * b.rng.uniform(0.85, 1.12) for _ in pts]
        radii[3] *= 0.74
        tube(b, pts, radii, 11, "coal", tone=0.35, caps=(False, False))
        for p, q, rr in ((pts[0], pts[1], radii[0]), (pts[-1], pts[-2], radii[-1])):
            lathe(b, p, [(rr, 0), (rr * 0.6, 0.018), (0.0, 0.028)], 11, "beam", axis=p - q, tone=0.3, grime=0.55)
        for k in range(14):
            p = a.lerp(c, b.rng.random()) + V((0, r * 0.82, b.rng.uniform(-r, r) * 0.7))
            blob(b, p, 0.022, 0.007, 0.015, "coal" if k % 3 else "lime", 6, 3, 0.3, tone=0.4, grime=0.7)


def cauldron(b, c, s=1.0, contents=True):
    x, y, z = c
    lathe(b, c, [(r * s, h * s) for r, h in ((0.0, 0.0), (0.09, 0.008), (0.17, 0.05), (0.225, 0.135), (0.228, 0.215), (0.2, 0.29), (0.188, 0.325),
                                              (0.215, 0.36), (0.222, 0.376), (0.2, 0.376), (0.174, 0.325), (0.2, 0.22), (0.205, 0.14))],
          32, "iron", tone=0.14, grime=0.6)
    if contents:
        facing(b, [(x + math.cos(TAU * k / 32) * 0.199 * s, y + 0.27 * s, z + math.sin(TAU * k / 32) * 0.199 * s) for k in range(32)], "food", UP,
               uv=T.uv_in(HERB["sage"], [(0.5 + math.cos(TAU * k / 32) * 0.45, 0.5 + math.sin(TAU * k / 32) * 0.45) for k in range(32)]), tone=0.25,
               grime=0.6)
    for h, r in ((0.09, 0.201), (0.265, 0.211)):
        hoop(b, (x, y + h * s, z), r * s, 0.006 * s, "iron", 32, sect=4, tone=0.3)
    for i in range(3):
        a = TAU * i / 3 + 0.5
        tube(b, [(x + math.cos(a) * 0.15 * s, y + 0.045 * s, z + math.sin(a) * 0.15 * s),
                 (x + math.cos(a) * 0.19 * s, y - 0.035 * s, z + math.sin(a) * 0.19 * s)], [0.022 * s, 0.014 * s], 8, "iron", tone=0.25)
    for d in (-1, 1):
        hoop(b, (x + d * 0.22 * s, y + 0.365 * s, z), 0.024 * s, 0.007 * s, "iron", 10, axis=(1, 0, 0), sect=4)


def hearth(b):
    x0 = HEARTH_X
    face = -1.56
    # the raised stone
    for a, c in ((-0.75, -0.24), (-0.24, 0.3), (0.3, 0.75)):
        T.stone_top(b, x0 + a + 0.005, x0 + c - 0.005, -1.95, face, FY + 0.24, "ashlar")
        T.stone_top(b, x0 + a + 0.005, x0 + c - 0.005, -2.3, -1.95, FY + 0.239, "ashlar")
    T.stonework(b, (x0 - 0.75, 0, face - 0.07), (1, 0, 0), 1.5, FY - 0.01, FY + 0.23, (0, 0, 1), 0.07, "ashlar", 0.12, grime=0.6)
    # jambs
    for s in (-1, 1):
        a, c = x0 + s * 0.57, x0 + s * 0.79
        y = FY
        while y < 1.6:
            h = min(b.rng.uniform(0.24, 0.34), 1.6 - y)
            if 1.6 - y - h < 0.12:
                h = 1.6 - y
            block(b, (min(a, c), y + 0.004, -2.3), (max(a, c), y + h - 0.004, face - 0.04), "ashlar", 0.022, tone=b.tone(0.16),
                  grime=0.8 - 0.25 * smooth01(0.9, 1.5, y))
            y += h
        col(b, a, c, FY, 1.8, -2.35, face - 0.04)
    # the oak beam, and a board on it
    bar(b, (x0 - 0.89, 1.72, face - 0.1), (x0 + 0.89, 1.72, face - 0.1), 0.2, 0.22, "beam", 0.035, segs=16, adze=0.012, tone=0.4, grime=0.75)
    bar(b, (x0 - 0.93, 1.855, face - 0.085), (x0 + 0.93, 1.855, face - 0.085), 0.26, 0.04, "plank", 0.01, segs=10, tone=0.45, grime=0.8)
    for s in (-0.72, 0.72):
        T.peg(b, (x0 + s, 1.72, face + 0.002), (0, 0, 1))
    # the hood
    y0, y1 = 1.87, TCEIL
    P = lambda x, y, z: V((x, y, z))
    hg = lambda p: max(0.35, 0.78 - 0.22 * smooth01(1.9, 3.0, p.y) - 0.2 * max(0, 1 - abs(p.x - x0) / 0.5) - 0.15 * max(0, noise.noise(p * 2.5)))

    def panel(a, c, d, e, want):
        g = b.group()
        nu, nv = 12, 8

        def at(i, j):
            u, v = i / nu, j / nv
            p = a.lerp(c, u).lerp(e.lerp(d, u), v)
            if 0 < i < nu and 0 < j < nv:
                p += V(want).normalized() * noise.noise(p * 3.0) * 0.014
            return p

        for i in range(nu):
            for j in range(nv):
                q = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
                facing(b, q, "smoke", want, uv=[((p.x + p.z) / 2.4, p.y / 2.4) for p in q], grime=[hg(p) for p in q], tone=0.6, group=g)

    l0, r0, l1, r1 = x0 - 0.82, x0 + 0.82, x0 - 0.45, x0 + 0.45
    z0_, z1_ = face - 0.06, -1.92
    panel(P(l0, y0, z0_), P(r0, y0, z0_), P(r1, y1, z1_), P(l1, y1, z1_), (0, 0.3, 1))
    panel(P(l0, y0, -2.35), P(l0, y0, z0_), P(l1, y1, z1_), P(l1, y1, -2.35), (-1, 0.2, 0))
    panel(P(r0, y0, -2.35), P(r0, y0, z0_), P(r1, y1, z1_), P(r1, y1, -2.35), (1, 0.2, 0))
    for a, c in ((P(l0, y0, z0_), P(l1, y1, z1_)), (P(r0, y0, z0_), P(r1, y1, z1_))):
        bar(b, a, c, 0.09, 0.06, "beam", 0.012, up=(0, 0, 1), segs=6, adze=0.005, grime=0.65)
    facing(b, [(l0, 1.88, -2.35), (r0, 1.88, -2.35), (r0, 1.88, z0_), (l0, 1.88, z0_)], "coal", (0, -1, 0), grime=0.3, tone=0.2)
    # the black back of the fireplace
    T.stonework(b, (x0 - 0.62, 0, -2.3), (1, 0, 0), 1.24, FY + 0.24, 1.63, (0, 0, 1), 0.06, "rubble", 0.19,
                grime=lambda p: max(0.26, 0.72 - 0.5 * max(0, 1 - math.hypot(p.x - x0, (p.y - 0.8) * 0.8) / 0.9)), tone=0.25)
    facing(b, [(x0 - 0.65, FY, -2.305), (x0 + 0.65, FY, -2.305), (x0 + 0.65, 1.9, -2.305), (x0 - 0.65, 1.9, -2.305)], "coal", (0, 0, 1), grime=0.3)
    col(b, x0 - 0.8, x0 + 0.8, FY, FY + 0.24, -2.35, face)
    col(b, x0 - 0.5, x0 + 0.5, FY, 1.2, -2.3, -1.66)
    col(b, x0 - 0.9, x0 + 0.9, 1.6, TCEIL, -2.35, face + 0.02)
    embers(b)
    # the crane and the cauldron
    px, pz = x0 - 0.48, -2.14
    tube(b, [(px, FY + 0.24, pz), (px, 1.55, pz)], 0.022, 10, "iron", tone=0.3)
    for yy in (0.56, 1.5):
        bar(b, (px - 0.1, yy, pz), (px, yy, pz), 0.04, 0.03, "iron", 0.005, tone=0.25)
        hoop(b, (px, yy, pz), 0.028, 0.009, "iron", 10, sect=4, tone=0.25)
    end = V((x0 + 0.14, 1.44, FIRE[2]))
    bar(b, (px, 1.44, pz), end, 0.02, 0.034, "iron", 0.004, segs=4, tone=0.3)
    bar(b, (px, 1.02, pz), V((px, 1.44, pz)).lerp(end, 0.66), 0.018, 0.022, "iron", 0.004, tone=0.3)
    tube(b, [end, end + V((0.03, 0.035, 0.008)), end + V((0.05, 0.0, 0.012))], 0.008, 6, "iron")
    hx, hz = x0, FIRE[2]
    base = 0.66
    rim = base + 0.37
    bail = [V((hx + dx, rim + dy, hz)) for dx, dy in ((-0.22, 0.0), (-0.15, 0.095), (0, 0.125), (0.15, 0.095), (0.22, 0.0))]
    tube(b, bail, 0.009, 7, "iron", tone=0.3)
    top = V((x0 + 0.0, 1.425, hz))
    T.chain(b, (hx, rim + 0.135, hz), top, 0.05)
    cauldron(b, (hx, base, hz))
    tube(b, [(hx + 0.03, base + 0.19, hz + 0.02), (hx + 0.18, base + 0.54, hz + 0.1), (hx + 0.2, base + 0.6, hz + 0.11)], [0.012, 0.01, 0.016], 9, "plank",
         tone=0.6)
    # trivets, a small pot on one
    for dx, dz, pot_ in ((0.47, -1.74, True), (-0.45, -1.68, False)):
        cx_, cz_, y = x0 + dx, dz, FY + 0.24
        hoop(b, (cx_, y + 0.085, cz_), 0.085, 0.008, "iron", 18, sect=5)
        for i in range(3):
            a = TAU * i / 3 + dx
            tube(b, [(cx_ + math.cos(a) * 0.11, y, cz_ + math.sin(a) * 0.11), (cx_ + math.cos(a) * 0.082, y + 0.085, cz_ + math.sin(a) * 0.082)],
                 0.007, 6, "iron")
        if pot_:
            T.crock(b, cx_, y + 0.093, cz_, 0.082, 0.13, lid=True)
        else:
            cauldron(b, (cx_, y + 0.11, cz_), 0.42, contents=False)
    # tongs and poker leaning on the right jamb, bellows hung on the left
    xr = x0 + 0.86
    for k, (dx, ln) in enumerate(((0.0, 0.98), (0.06, 0.9), (0.14, 1.04))):
        tube(b, [(xr + dx, FY + 0.02, face + 0.12), (x0 + 0.72 + dx, FY + ln, face - 0.03)], 0.008, 7, "iron", tone=0.3 + 0.05 * k)
        hoop(b, (x0 + 0.72 + dx, FY + ln + 0.025, face - 0.035), 0.022, 0.0055, "iron", 10, axis=(0, 0, 1), sect=4)
    xl = x0 - 0.68
    tube(b, [(xl, 1.45, face - 0.04), (xl, 1.47, face + 0.02)], 0.007, 6, "iron")
    for dz in (0.004, 0.072):
        lathe(b, (xl, 1.02, face - 0.03 + dz), [(0, 0), (0.105, 0), (0.11, 0.01), (0.105, 0.018), (0, 0.018)], 18, "plank", axis=(0, 0, 1), tone=0.5)
        bar(b, (xl, 1.1, face - 0.02 + dz), (xl, 1.42 - dz, face - 0.02 + dz), 0.035, 0.016, "plank", 0.005, up=(0, 0, 1))
    lathe(b, (xl, 1.02, face - 0.01), [(0.09, 0), (0.106, 0.011), (0.086, 0.023), (0.104, 0.035), (0.09, 0.044)], 18, "leather", axis=(0, 0, 1), tone=0.5)
    tube(b, [(xl, 0.93, face + 0.01), (xl, 0.82, face + 0.01)], [0.016, 0.007], 9, "iron")
    # ladles and a skimmer hung under the board
    for k, x in enumerate((x0 - 0.45, x0 - 0.34, x0 + 0.4)):
        tube(b, [(x, 1.66, face + 0.012), (x, 1.69, face + 0.02), (x, 1.34 + 0.04 * k, face + 0.03)], 0.0055, 7, "iron")
        if k < 2:
            lathe(b, (x, 1.3 + 0.04 * k, face + 0.03), [(0, -0.024), (0.028, -0.014), (0.042, 0.012), (0.036, 0.012), (0, -0.01)], 14, "iron")
        else:
            lathe(b, (x, 1.33 + 0.04 * k, face + 0.03), [(0, 0), (0.055, 0.004), (0.056, 0.008), (0, 0.006)], 16, "iron", axis=(0, 0, 1))
    # on the board
    y = 1.877
    T.candle(b, x0 - 0.74, y, face - 0.06, 0.1, 0.015, "stick")
    T.jug(b, x0 - 0.45, y, face - 0.08, 20, 0.7)
    for k, x in enumerate((-0.14, 0.09, 0.3)):
        jar(b, x0 + x, y, face - 0.07, 0.06 + 0.008 * (k % 2), 0.12 + 0.02 * k)
    mortar(b, x0 + 0.58, y, face - 0.07, 0.06)
    # wood basket with split logs, and a few on the floor
    bx, bz = -1.05, -1.62
    wicker(b, bx, FY, bz, 0.25, 0.3)
    for i in range(16):
        a, r = i * 2.39996, math.sqrt(i / 16) * 0.17
        x, z = bx + math.cos(a) * r, bz + math.sin(a) * r
        lean = V((b.rng.uniform(-0.07, 0.07), 0, b.rng.uniform(-0.07, 0.07)))
        p, q = V((x, FY + 0.06, z)), V((x, FY + 0.42 + b.rng.uniform(-0.05, 0.1), z)) + lean
        rr = b.rng.uniform(0.028, 0.045)
        tube(b, [p, q], rr, 8, "beam", caps=(False, False), tone=b.tone(0.15, 0.55))
        lathe(b, q, [(rr, 0), (rr * 0.85, 0.006), (0.0, 0.007)], 8, "plank", axis=q - p, tone=b.tone(0.15, 0.7))
    col(b, bx - 0.26, bx + 0.26, FY, FY + 0.45, bz - 0.26, bz + 0.26)
    for z, dx in ((-1.3, 0.0), (-1.22, 0.05)):
        p, q = V((-1.5 + dx, FY + 0.035, z)), V((-1.22 + dx, FY + 0.035, z + 0.09))
        tube(b, [p, q], 0.036, 9, "beam", caps=(False, False))
        for e, o in ((p, p - q), (q, q - p)):
            lathe(b, e, [(0.035, 0), (0.03, 0.004), (0, 0.005)], 9, "plank", axis=o, tone=0.65)
    # a bucket of water
    T.bucket(b, -3.4, FY, -1.48, 0.15, 0.28)
    col(b, -3.56, -3.24, FY, FY + 0.3, -1.64, -1.32)


# ---------------------------------------------------------------- small wares


def jar(b, x, y, z, r=0.07, h=0.15, cover=None):
    """A crock or jar with a cloth or parchment lid tied down with string: bare clay below, glazed above, or all of one."""
    tn = b.tone(0.3)
    shape = b.rng.randrange(3)
    body = [[(0, 0.012), (0.70, 0.0), (0.80, 0.02), (0.95, 0.12), (1.0, 0.5), (0.95, 0.76), (0.66, 0.9), (0.68, 0.955), (0.74, 1.0)],
            [(0, 0.012), (0.78, 0.0), (0.87, 0.02), (0.92, 0.08), (0.94, 0.55), (0.9, 0.82), (0.74, 0.9), (0.75, 0.955), (0.82, 1.0)],
            [(0, 0.012), (0.55, 0.0), (0.64, 0.02), (0.9, 0.2), (1.02, 0.45), (0.88, 0.72), (0.56, 0.9), (0.58, 0.955), (0.68, 1.0)]][shape]
    prof = rounder([(r * a, h * c) for a, c in body], 3)
    n = 28 if r > 0.055 else 22
    kind = b.rng.random()
    if kind < 0.45:  # dipped
        line = h * b.rng.uniform(0.22, 0.45)
        i = next(k for k, q in enumerate(prof) if q[1] > line and k > 3)
        lathe(b, (x, y, z), prof[: i + 1], n, "fine_crockery", tone=tn, rough=0.006)
        lathe(b, (x, y, z), [(prof[i][0] + 0.0012, prof[i][1] - 0.001)] + [(a + 0.0012, c) for a, c in prof[i:]], n, "fine_glazed", tone=tn, rough=0.006)
    else:
        lathe(b, (x, y, z), prof, n, "fine_crockery" if kind < 0.72 else "fine_glazed" if kind < 0.86 else "pot", tone=tn, rough=0.008)
    top = r * body[-1][0]
    cover = cover or b.rng.choice(("linen", "linen", "leather", "wax", "wood"))
    if cover == "wood":
        lathe(b, (x, y + h, z), [(top * 1.02, -0.004), (top * 1.07, 0.002), (top * 1.05, 0.010), (top * 0.92, 0.014), (top * 0.30, 0.017), (top * 0.20, 0.022), (top * 0.26, 0.032), (top * 0.20, 0.040), (0, 0.042)], 24, "fine_oak", tone=b.tone(0.2, 0.62))
        return
    tone = b.tone(0.15, 0.62)
    n = 30
    ph = b.rng.random() * TAU
    rings = []
    for rr, yy, wav in ((top * 1.42, -0.030, 0.10), (top * 1.34, -0.026, 0.085), (top * 1.17, -0.012, 0.030), (top * 1.09, -0.005, 0.006), (top * 1.08, 0.003, 0.0), (top * 0.98, 0.0075, 0.0), (top * 0.55, 0.010, 0.0)):
        rings.append([V((x + math.cos(TAU * i / n) * rr * (1 + wav * math.sin(TAU * i / n * 9 + ph)), y + h + yy + wav * 0.05 * math.sin(TAU * i / n * 5 + ph),
                         z + math.sin(TAU * i / n) * rr * (1 + wav * math.sin(TAU * i / n * 9 + ph)))) for i in range(n)])
    mat = "linen" if cover == "linen" else ("fine_leather" if cover == "leather" else "wax")
    g = b.group()
    for a, c in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            mid = (a[i] + c[j]) / 2
            facing(b, [a[i], a[j], c[j], c[i]], mat, V((mid.x - x, 0.02, mid.z - z)), tone=tone, group=g)
    facing(b, rings[-1], mat, UP, tone=tone, group=g)
    for dy in (-0.0085, -0.0045):
        hoop(b, (x, y + h + dy, z), top * 1.115, 0.0021, "straw", 24, sect=4, tone=0.3)


def glass(b, c, profile, colour="clear", sides=30, axis=(0, 1, 0)):
    """Blown glass: only its outside, which is all one sees of it."""
    lathe(b, c, profile, sides, "glass_" + colour, axis=axis, tone=0.5)


def liquor(b, c, profile, full, what, sides=26):
    """What is in it, up to `full` metres: a little inside the glass."""
    inner = [(max(r - 0.0022, 0.0), h + 0.0015) for r, h in profile if h < full]
    r = np_interp(full, [h for _, h in profile], [r for r, _ in profile])
    lathe(b, c, inner + [(max(r - 0.0022, 0.0), full), (0.0, full)], sides, "glass_in_" + what, tone=0.5)


def np_interp(x, xs, ys):
    for (a, p), (c, q) in zip(zip(xs, ys), zip(xs[1:], ys[1:])):
        if a <= x <= c and c > a:
            return p + (q - p) * (x - a) / (c - a)
    return ys[-1]


def bottle(b, x, y, z, s=1.0, colour=None, label=None, seal=None):
    """A blown bottle or flask with shoulder, neck and cork, and something in it."""
    colour = colour or b.rng.choice(("green", "green", "amber", "clear", "clear", "blue" if b.rng.random() < 0.5 else "green"))
    kind = b.rng.randrange(4)
    prof = [[(0, 0.006), (0.030, 0.0), (0.038, 0.002), (0.041, 0.010), (0.0405, 0.108), (0.036, 0.126), (0.016, 0.146), (0.0125, 0.158), (0.0122, 0.186), (0.0178, 0.190), (0.0178, 0.196), (0.013, 0.198)],
            [(0, 0.006), (0.024, 0.0), (0.030, 0.001), (0.047, 0.020), (0.053, 0.042), (0.049, 0.068), (0.032, 0.094), (0.0135, 0.110), (0.0115, 0.122), (0.0113, 0.146), (0.0168, 0.150), (0.0168, 0.156), (0.012, 0.158)],
            [(0, 0.004), (0.021, 0.0), (0.026, 0.001), (0.0285, 0.007), (0.0282, 0.070), (0.024, 0.083), (0.0132, 0.093), (0.0122, 0.099), (0.0122, 0.108), (0.0168, 0.112), (0.0168, 0.117), (0.012, 0.119)],
            [(0, 0.005), (0.018, 0.0), (0.023, 0.001), (0.030, 0.014), (0.036, 0.040), (0.0345, 0.062), (0.022, 0.098), (0.0125, 0.128), (0.0110, 0.150), (0.0110, 0.190), (0.0160, 0.194), (0.0160, 0.200), (0.0115, 0.202)]][kind]
    prof = [(r * s, h * s) for r, h in prof]
    glass(b, (x, y, z), prof, colour)
    if b.rng.random() < 0.85:
        liquor(b, (x, y, z), prof, prof[-1][1] * b.rng.uniform(0.28, 0.58), b.rng.choice(tuple(BREWS)))
    top = prof[-1][1]
    lathe(b, (x, y + top - 0.010 * s, z), [(0.0098 * s, 0), (0.0104 * s, 0.010 * s), (0.0132 * s, 0.0265 * s), (0.0122 * s, 0.0285 * s), (0.0, 0.029 * s)], 16, "boards", tone=b.tone(0.15, 0.85), rough=0.03)
    if seal if seal is not None else b.rng.random() < 0.25:
        lathe(b, (x, y + top - 0.012 * s, z), [(0.0172 * s, 0), (0.0188 * s, 0.008 * s), (0.0165 * s, 0.018 * s), (0.0150 * s, 0.038 * s), (0.0125 * s, 0.043 * s), (0, 0.044 * s)], 18,
              "painted", uv=(1050, 1580, 1080, 1610), tone=0.5, rough=0.05)
    if label if label is not None else b.rng.random() < 0.55:
        i = max(range(len(prof) - 1), key=lambda k: prof[k + 1][1] - prof[k][1] if prof[k][0] > 0.02 * s else 0)
        (r0, h0), (r1, h1) = prof[i], prof[i + 1]
        lo, hi = h0 + (h1 - h0) * 0.12, h0 + min((h1 - h0) * 0.88, 0.055 * s)
        side = math.pi if x > -2 else 0.0  # turned to whoever stands before it
        a0 = side + b.rng.uniform(-0.5, 0.5)
        rad = lambda h: r0 + (r1 - r0) * (h - h0) / (h1 - h0) + 0.0008
        for k in range(10):
            a, c = a0 - 0.85 + 1.7 * k / 10, a0 - 0.85 + 1.7 * (k + 1) / 10
            P = lambda t, h: (x + math.cos(t) * rad(h), y + h, z + math.sin(t) * rad(h))
            facing(b, [P(a, lo), P(c, lo), P(c, hi), P(a, hi)], "painted", (math.cos((a + c) / 2), 0, math.sin((a + c) / 2)),
                   uv=T.uv_in(PAPER, [(k / 10, 0), ((k + 1) / 10, 0), ((k + 1) / 10, 1), (k / 10, 1)]), tone=0.55)


def salve(b, x, y, z, r=0.032):
    """A little pot of salve with a waxed cloth or wooden lid."""
    r *= b.rng.uniform(0.86, 1.10)
    lathe(b, (x, y, z), rounder([(0, 0.002), (r * 0.80, 0), (r * 0.93, r * 0.12), (r, r * 0.45), (r * 0.97, r * 1.15), (r * 0.82, r * 1.33), (r * 0.90, r * 1.5)], 3), 24, b.rng.choice(("fine_glazed", "fine_crockery", "pot")), tone=b.tone(0.3))
    m = b.rng.choice(("linen", "wax", "fine_oak"))
    lathe(b, (x, y + r * 1.4, z), [(r * 0.98, -0.001), (r * 1.05, r * 0.05), (r * 1.00, r * 0.22), (r * 0.6, r * 0.30), (0, r * 0.33)], 24, m, tone=b.tone(0.15, 0.6), rough=0.03 if m != "fine_oak" else 0.0)
    if m != "fine_oak":
        hoop(b, (x, y + r * 1.42, z), r * 1.0, 0.0018, "straw", 20, sect=4, tone=0.25)


def balance(b, x, y, z, high=0.32, arm=0.17, sway=0.0, load=None):
    """Brass scales on a turned pillar, with a drawer for the weights in the foot. Its beam runs along Z."""
    m = "fine_brass"
    F.cut(b, (x, y + 0.018, z - 0.115), (x, y + 0.018, z + 0.115), 0.115, 0.036, "fine_oak", 0.006, step=0.05, tone=0.45)
    F.cut(b, (x + 0.052, y + 0.017, z - 0.075), (x + 0.052, y + 0.017, z + 0.075), 0.016, 0.022, "fine_oak", 0.003, up=(1, 0, 0), step=0.05, tone=0.6)
    lathe(b, (x + 0.060, y + 0.017, z), [(0.0045, 0), (0.004, 0.004), (0.0065, 0.008), (0.005, 0.012), (0, 0.013)], 12, m, axis=(1, 0, 0), tone=0.6)
    lathe(b, (x, y + 0.036, z), rounder([(0, 0), (0.043, 0), (0.044, 0.006), (0.030, 0.013), (0.013, 0.022), (0.010, 0.035), (0.016, 0.045), (0.010, 0.055), (0.0072, 0.075), (0.0085, high * 0.5), (0.0068, high - 0.075), (0.013, high - 0.062),
                                       (0.0075, high - 0.050), (0.0065, high - 0.040), (0.0105, high - 0.030), (0.008, high - 0.020), (0.0045, high - 0.012), (0.0075, high - 0.004), (0.004, high + 0.004), (0, high + 0.006)], 3), 24, m, tone=0.55)
    p = V((x + 0.010, y + high + 0.004, z))
    along = V((0, math.sin(sway), math.cos(sway)))
    for s in (-1, 1):
        # Swelling towards the middle, and curled over at the end.
        pts = [p + along * s * arm * t + UP * (0.012 * math.sin(t * math.pi) + (0.010 * (t > 0.96))) for t in (0, 0.12, 0.3, 0.5, 0.7, 0.86, 0.95, 1.0)]
        tube(b, pts, [0.0062, 0.0056, 0.0046, 0.0038, 0.0032, 0.0028, 0.0034, 0.0022], 12, m, tone=0.6, squash=0.62)
        end = p + along * s * arm * 0.97 - UP * 0.002
        hoop(b, end - UP * 0.006, 0.0048, 0.0011, m, 12, axis=(1, 0, 0), sect=5, tone=0.6)
        dish = end - UP * high * 0.62
        for k in range(3):
            a = TAU * k / 3 + 0.5
            rim = dish + V((math.cos(a) * 0.052, 0.010, math.sin(a) * 0.052))
            top = end - UP * 0.011
            for i in range(9):
                q0, q1 = top.lerp(rim, i / 9), top.lerp(rim, (i + 0.86) / 9)
                tube(b, [q0, q1], 0.0011, 4, m, tone=0.5, caps=(False, False))
        lathe(b, dish, rounder([(0, 0.0005), (0.022, 0), (0.044, 0.006), (0.0555, 0.0125), (0.0565, 0.0140), (0.0548, 0.0138), (0.043, 0.0078), (0.022, 0.0022), (0, 0.0024)], 3), 36, m, tone=0.68)
    # The tongue, and what holds the beam.
    tube(b, [p + UP * 0.004, p + UP * 0.05], [0.0022, 0.0006], 6, m, tone=0.6)
    lathe(b, p - V((0.014, 0, 0)), [(0.0052, 0), (0.0052, 0.026), (0.0035, 0.028), (0, 0.028)], 14, m, axis=(1, 0, 0), tone=0.45)


def weights(b, x, y, z, n=5):
    """Weights, the big ones first, along Z."""
    for i in range(n):
        r = 0.0215 * 0.78 ** i
        lathe(b, (x + 0.002 * math.sin(i * 2.3), y, z), rounder([(0, 0.001), (r * 0.94, 0), (r, r * 0.12), (r, r * 1.25), (r * 0.90, r * 1.40), (r * 0.36, r * 1.48), (r * 0.30, r * 1.72), (r * 0.50, r * 1.95), (r * 0.42, r * 2.2), (0, r * 2.28)], 2), 22, "fine_brass", tone=0.6)
        z += r * 2 * 0.89 + 0.008


def tome(b, x, y, z, w=0.17, h=0.235, t=0.045, turn=0.0, tone=0.5):
    """A thick book lying down: boards in leather with ribs over the spine, clasps, and uneven leaves. The spine is at -X."""
    with b.at(x, y, z, turn):
        for yy in (0.0025, t - 0.0025):
            F.cut(b, (0.002, yy, -h / 2), (0.002, yy, h / 2), w, 0.005, "fine_leather", 0.0022, step=0.03, worn=1.4, tone=tone)
        n = 14
        for i in range(n):
            a0, a1 = math.pi / 2 + math.pi * i / n, math.pi / 2 + math.pi * (i + 1) / n
            P = lambda a, zz, k=1.0: V((-w / 2 + 0.003 + math.cos(a) * 0.016 * k, t / 2 + math.sin(a) * t / 2 * k, zz))
            facing(b, [P(a0, -h / 2), P(a1, -h / 2), P(a1, h / 2), P(a0, h / 2)], "fine_leather", V((math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 0)), tone=tone - 0.05, group=("spine", x, z))
            for f in (-0.36, -0.12, 0.12, 0.36):
                for d0, d1, k0, k1 in ((-0.005, -0.002, 1.0, 1.10), (-0.002, 0.002, 1.10, 1.10), (0.002, 0.005, 1.10, 1.0)):
                    facing(b, [P(a0, f * h + d0, k0), P(a1, f * h + d0, k0), P(a1, f * h + d1, k1), P(a0, f * h + d1, k1)], "fine_leather", V((math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 0)), tone=tone + 0.1, group=("rib", x, z, f))
        # Leaves.
        k = 9
        for i in range(k):
            y0, y1 = 0.005 + (t - 0.010) * i / k, 0.005 + (t - 0.010) * (i + 1) / k
            d = b.rng.uniform(-0.0012, 0.0012)
            for q, out in (([(w / 2 - 0.005 + d, y0, -h / 2 + 0.005), (w / 2 - 0.005 + d, y0, h / 2 - 0.005), (w / 2 - 0.005 + d, y1, h / 2 - 0.005), (w / 2 - 0.005 + d, y1, -h / 2 + 0.005)], (1, 0, 0)),
                           ([(-w / 2 + 0.004, y0, h / 2 - 0.005 + d), (w / 2 - 0.005, y0, h / 2 - 0.005 + d), (w / 2 - 0.005, y1, h / 2 - 0.005 + d), (-w / 2 + 0.004, y1, h / 2 - 0.005 + d)], (0, 0, 1)),
                           ([(-w / 2 + 0.004, y0, -h / 2 + 0.005 - d), (w / 2 - 0.005, y0, -h / 2 + 0.005 - d), (w / 2 - 0.005, y1, -h / 2 + 0.005 - d), (-w / 2 + 0.004, y1, -h / 2 + 0.005 - d)], (0, 0, -1))):
                facing(b, q, "linen", out, tone=0.62 + 0.10 * (i % 2), grime=0.66)
        for f in (-0.27, 0.27):
            F.cut(b, (w / 2 + 0.002, 0.001, f * h), (w / 2 + 0.002, t - 0.001, f * h), 0.011, 0.003, "fine_brass", 0.001, up=(1, 0, 0), step=0.02, worn=0, tone=0.55)
        for sx in (-1, 1):
            for sz in (-1, 1):
                facing(b, [V((sx * w / 2 + 0.002, t + 0.0006, sz * h / 2)), V((sx * w / 2 + 0.002 - sx * 0.024, t + 0.0006, sz * h / 2)), V((sx * w / 2 + 0.002, t + 0.0006, sz * h / 2 - sz * 0.024))], "fine_brass", UP, tone=0.5)


def scroll(b, p, q, r=0.013):
    """A sheet rolled up and tied."""
    p, q = V(p), V(q)
    tube(b, [p, p.lerp(q, 0.33), p.lerp(q, 0.66), q], [r, r * 0.97, r * 0.97, r * 1.02], 18, "linen", tone=0.55, caps=(False, False))
    for e, s in ((p, -1), (q, 1)):
        way = (q - p).normalized() * s
        for k in range(3):
            hoop(b, e - way * 0.0015 * k, r * (0.85 - 0.25 * k), 0.0009, "linen", 16, axis=way, sect=4, tone=0.4)
    m = (p + q) / 2
    for d in (-0.003, 0.003):
        hoop(b, m + (q - p).normalized() * d, r * 1.05, 0.0014, "wool", 16, axis=(q - p).normalized(), sect=4, tone=0.25)


def leaf_of_paper(b, x, y, z, w, h, turn, curl=0.012):
    """A written sheet lying loose, its corners coming up."""
    n = 8
    with b.at(x, y, z, turn):
        P = lambda i, j: V(((i / n - 0.5) * w, 0.0012 + curl * ((abs(i / n - 0.5) * 2) ** 4 * 0.6 + (abs(j / n - 0.5) * 2) ** 4) * (0.35 + 0.65 * ((i + 2 * j) % 5 == 0 or i / n > 0.5)), (j / n - 0.5) * h))
        for i in range(n):
            for j in range(n):
                facing(b, [P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)], "painted", UP, uv=T.uv_in(PAPER, [(i / n, 1 - (j % 4) / 4), ((i + 1) / n, 1 - (j % 4) / 4), ((i + 1) / n, 0.75 - (j % 4) / 4), (i / n, 0.75 - (j % 4) / 4)]), tone=0.55, group=("sheet", x, z))


def still(b, ax, y, az):
    """A copper still on a little clay furnace: pot, head with a long beak, and the flask it drips into."""
    c = V((ax, y, az))
    # The furnace, bound with iron, its mouth towards the room.
    lathe(b, c, rounder([(0, 0), (0.112, 0), (0.118, 0.008), (0.114, 0.030), (0.103, 0.120), (0.106, 0.145), (0.117, 0.158), (0.116, 0.168), (0.100, 0.172), (0.088, 0.168), (0.086, 0.150)], 3), 40, "fine_crockery", rough=0.012, tone=0.55, grime=0.9)
    for h, r in ((0.026, 0.1150), (0.118, 0.1050)):
        for d in (-0.006, 0.0, 0.006):
            hoop(b, c + UP * (h + d), r, 0.0032, "iron", 40, sect=5, tone=0.35)
    for a, yy, r in ((0.0, 0.070, 0.030), (0.62, 0.143, 0.009), (-0.62, 0.143, 0.009), (1.2, 0.143, 0.009), (-1.2, 0.143, 0.009)):
        rad = 0.1105 if r > 0.02 else 0.1085
        o = c + V((math.cos(a) * rad, yy, math.sin(a) * rad))
        n_ = V((math.cos(a), 0.09, math.sin(a))).normalized()
        side = UP.cross(n_).normalized()
        upp = n_.cross(side)
        ring = [o + side * math.cos(TAU * i / 20) * r + upp * math.sin(TAU * i / 20) * r * (1.15 if r > 0.02 else 1) for i in range(20)]
        facing(b, ring, "coal", n_, tone=0.1, grime=0.3)
        tube(b, ring + ring[:1], 0.0042 if r > 0.02 else 0.0018, 7, "fine_crockery", tone=0.4, caps=(False, False))
        if r > 0.02:
            for k in range(7):
                blob(b, o - n_ * 0.004 + side * (0.018 * math.cos(k * 2.4)) + upp * (-0.012 + 0.006 * (k % 3)), 0.008, 0.006, 0.006, "coal", 8, 5, 0.2, tone=0.5)
    cu = "fine_copper"
    # The pot, its collar with rivets, and two handles.
    lathe(b, c + UP * 0.150, rounder([(0.070, 0), (0.086, 0.022), (0.101, 0.052), (0.104, 0.078), (0.094, 0.110), (0.070, 0.136), (0.0525, 0.148), (0.0495, 0.160), (0.0500, 0.172)], 4), 48, cu, tone=0.50, rough=0.004)
    lathe(b, c + UP * 0.312, [(0.0505, -0.004), (0.0560, -0.002), (0.0575, 0.004), (0.0575, 0.018), (0.0560, 0.024), (0.0505, 0.026)], 48, cu, tone=0.62)
    for k in range(12):
        a = TAU * k / 12
        lathe(b, c + V((math.cos(a) * 0.0572, 0.323, math.sin(a) * 0.0572)), [(0.0042, 0), (0.0036, 0.0022), (0, 0.0032)], 8, cu, axis=(math.cos(a), 0, math.sin(a)), tone=0.75)
    for s in (-1, 1):
        a = 0.35 + (0 if s > 0 else math.pi)
        d = V((math.cos(a), 0, math.sin(a)))
        side = UP.cross(d)
        p = c + d * 0.099 + UP * 0.238
        tube(b, [p - side * 0.026, p - side * 0.027 + d * 0.016, p - side * 0.016 + d * 0.027, p + side * 0.016 + d * 0.027, p + side * 0.027 + d * 0.016, p + side * 0.026], 0.0042, 10, cu, tone=0.6)
        for e in (-1, 1):
            lathe(b, p + side * 0.026 * e - d * 0.003, [(0.0085, 0), (0.0078, 0.003), (0, 0.004)], 14, cu, axis=d, tone=0.7)
    # The head, like an onion.
    lathe(b, c + UP * 0.334, rounder([(0.0500, 0), (0.0480, 0.010), (0.0600, 0.028), (0.0730, 0.052), (0.0740, 0.074), (0.0610, 0.100), (0.0380, 0.120), (0.0180, 0.134), (0.0105, 0.146), (0.0130, 0.156), (0.0110, 0.166), (0.0, 0.170)], 4), 48, cu, tone=0.58, rough=0.004)
    # The beak comes out of it and runs down to the flask.
    start = c + V((0.004, 0.410, 0.058))
    rx, rz = ax + 0.040, az + 0.292
    end = V((rx, y + 0.205, rz - 0.010))
    way = [start, start + V((0.002, 0.012, 0.036)), start + V((0.006, 0.010, 0.080)), start + V((0.013, -0.022, 0.128)), start.lerp(end, 0.72) + V((0, 0.012, 0)), end + V((0, 0.030, -0.018)), end]
    path = []
    for i in range(len(way) - 1):
        p0, p1, p2, p3 = way[max(0, i - 1)], way[i], way[i + 1], way[min(len(way) - 1, i + 2)]
        for k in range(5):
            t = k / 5
            path.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    path.append(way[-1])
    m = len(path) - 1
    tube(b, path, [0.0225 - 0.0150 * (i / m) ** 0.75 for i in range(m + 1)], 22, cu, tone=0.55)
    hoop(b, start + V((0.0005, 0.004, 0.010)), 0.0225, 0.0032, cu, 26, axis=(0, 0.3, 1), sect=8, tone=0.72)
    k = round(m * 0.72)
    hoop(b, path[k], 0.0108, 0.0022, cu, 20, axis=(path[k + 1] - path[k]).normalized(), sect=7, tone=0.72)
    # The flask on its straw ring.
    for r, h in ((0.040, 0.007), (0.031, 0.008)):
        hoop(b, (rx, y + h, rz), r, 0.0068, "straw", 28, sect=7, tone=0.34)
    prof = rounder([(0, 0.004), (0.030, 0.003), (0.052, 0.022), (0.0595, 0.050), (0.052, 0.080), (0.030, 0.104), (0.0165, 0.120), (0.0140, 0.140), (0.0140, 0.170), (0.0185, 0.176), (0.0185, 0.181)], 3)
    glass(b, (rx, y + 0.012, rz), prof, "clear", 36)
    liquor(b, (rx, y + 0.012, rz), prof, 0.044, "gold", 32)


def mortar(b, x, y, z, r=0.075, mat="ashlar", pestle=True):
    """A stone mortar: thick rim, hollow bowl, a wooden pestle resting in it."""
    k = r / 0.075
    lathe(b, (x, y, z), [(0, 0.003), (0.052 * k, 0), (0.056 * k, 0.014 * k), (0.046 * k, 0.026 * k), (0.072 * k, 0.06 * k), (r, 0.082 * k), (r, 0.09 * k),
                         (r * 0.78, 0.09 * k), (0.05 * k, 0.062 * k), (0.03 * k, 0.044 * k), (0, 0.04 * k)], 22, mat, tone=b.tone(0.1, 0.5))
    facing(b, [(x + math.cos(TAU * i / 14) * r * 0.58, y + 0.058 * k, z + math.sin(TAU * i / 14) * r * 0.58) for i in range(14)], "food", UP,
           uv=T.uv_in(HERB["sage"], [(0.5 + math.cos(TAU * i / 14) * 0.3, 0.5 + math.sin(TAU * i / 14) * 0.3) for i in range(14)]), tone=0.4)
    if pestle:
        tube(b, [(x - 0.012 * k, y + 0.06 * k, z), (x + 0.02 * k, y + 0.082 * k, z + 0.012 * k), (x + 0.085 * k, y + 0.138 * k, z + 0.04 * k),
                 (x + 0.098 * k, y + 0.149 * k, z + 0.046 * k)], [0.019 * k, 0.015 * k, 0.012 * k, 0.014 * k], 12, "plank", tone=0.62)


def wicker(b, x, y, z, r=0.18, h=0.2):
    """A basket, rods woven round stakes."""
    n = max(3, int(h / 0.032))
    for i in range(n):
        yy = y + 0.012 + i * h / n
        rr = r * (0.78 + 0.22 * i / n)
        pts = [(x + math.cos(a) * (rr + 0.006 * math.sin(a * 8 + i * math.pi)), yy, z + math.sin(a) * (rr + 0.006 * math.sin(a * 8 + i * math.pi)))
               for a in [TAU * k / 24 for k in range(25)]]
        tube(b, pts, h / n * 0.6, 3, "straw", tone=b.tone(0.12, 0.33), caps=(False, False))
    hoop(b, (x, y + h + 0.012, z), r + 0.004, 0.014, "straw", 22, sect=5, tone=0.3)
    facing(b, [(x + math.cos(TAU * k / 18) * r * 0.77, y + 0.02, z + math.sin(TAU * k / 18) * r * 0.77) for k in range(18)], "straw", UP, grime=0.4)


def heap(b, x, y, z, r, key, n=140, size=0.035, rise=0.07):
    """Loose dried flowers or leaves heaped to a mound."""
    blob(b, (x, y - 0.02, z), r * 0.92, rise, r * 0.92, "food", 14, 6, 0.12, flat=0.8, patch=None, tone=0.3, grime=0.6)
    b.faces[-14 * 6:] = [(f[0], T.uv_in(HERB[key], [(u % 1, v % 1) for u, v in f[1]]), *f[2:]) for f in b.faces[-14 * 6:]]
    for _ in range(int(n * 0.5)):
        a, d = b.rng.random() * TAU, math.sqrt(b.rng.random()) * r
        p = V((x + math.cos(a) * d, y - 0.015 + rise * (1 - (d / r) ** 2) + b.rng.uniform(0, 0.012), z + math.sin(a) * d))
        leaf(b, p, V((b.rng.uniform(-1, 1), b.rng.uniform(-0.4, 0.5), b.rng.uniform(-1, 1))).normalized() * size, key)


def roots(b, x, y, z, r, n=28, rise=0.08):
    """Knotted dried roots heaped."""
    for _ in range(n):
        a, d = b.rng.random() * TAU, math.sqrt(b.rng.random()) * r * 0.8
        p = V((x + math.cos(a) * d, y + rise * (1 - d / r) * b.rng.random() + 0.012, z + math.sin(a) * d))
        v = V((b.rng.uniform(-1, 1), b.rng.uniform(-0.25, 0.4), b.rng.uniform(-1, 1))).normalized() * b.rng.uniform(0.04, 0.075)
        kink = V((b.rng.uniform(-0.02, 0.02), b.rng.uniform(-0.01, 0.02), b.rng.uniform(-0.02, 0.02)))
        mat, tn = b.rng.choice((("beam", 0.75), ("wax", 0.28), ("plank", 0.7)))
        tube(b, [p - v, p + kink, p + v], [0.014, 0.011, 0.002], 6, mat, tone=tn)
        tube(b, [p + kink, p + kink + v.orthogonal() * 0.6], [0.006, 0.001], 4, mat, tone=tn, caps=(False, False))


NEAR = False  # what hangs before the eyes of one who brews gets leaves with a fold and a point


def leaf(b, p, u, key, wide=0.28):
    p, u = V(p), V(u)
    v = u.orthogonal().normalized() * u.length * wide
    if NEAR:
        up = u.cross(v).normalized() * u.length
        curl = b.rng.uniform(-0.16, 0.26)
        a, c = b.rng.random() * 0.6, b.rng.random() * 0.6
        tn = b.tone(0.2, 0.84)
        rows = [(0.0, 0.0), (0.14, 0.34), (0.34, 0.86), (0.54, 0.92), (0.76, 0.56), (0.91, 0.20), (1.0, 0.0)]
        for s in (-1, 1):
            side = [(p + u * t + up * curl * t * t, p + u * (t - 0.05 * w) + v * s * w * 0.78 + up * (curl * t * t + 0.17 * w * wide * 2)) for t, w in rows]
            for (m0, e0), (m1, e1), (t0, w0), (t1, w1) in zip(side, side[1:], rows, rows[1:]):
                q, k = [m0, e0, e1, m1], [(a, c + t0 * 0.4), (a + w0 * 0.2, c + t0 * 0.4), (a + w1 * 0.2, c + t1 * 0.4), (a, c + t1 * 0.4)]
                if w0 == 0.0:
                    q, k = [m0, e1, m1], [k[0], k[2], k[3]]
                elif w1 == 0.0:
                    q, k = q[:3], k[:3]
                uv = T.uv_in(HERB[key], k)
                n = (q[1] - q[0]).cross(q[2] - q[0])
                back = n.normalized() * 0.0003 if n.length > 0 else V((0, 0, 0))
                b.face(q, "food", uv=uv, tone=tn - 0.05 * (s > 0))
                b.face([V(z) - back for z in q[::-1]], "food", uv=uv[::-1], tone=tn + 0.05)
        return
    q = [p, p + u * 0.5 + v, p + u, p + u * 0.5 - v]
    a, c = b.rng.random() * 0.6, b.rng.random() * 0.6
    uv = T.uv_in(HERB[key], [(a, c + 0.2), (a + 0.2, c + 0.4), (a + 0.4, c + 0.2), (a + 0.2, c)])
    tn = b.tone(0.15, 0.86)
    b.face(q, "food", uv=uv, tone=tn)
    back = u.cross(v).normalized() * 0.0004
    b.face([V(k) - back for k in q[::-1]], "food", uv=uv[::-1], tone=tn)


KINDS = [("yellow", "umbel"), ("sage", "leaf"), ("purple", "spike"), ("red", "head"), ("sage", "leaf"), ("straw", "grass"), ("yellow", "leaf"),
         ("pale", "umbel"), ("purple", "head"), ("yellow", "spike")]


def bunch(b, x, y, z, ln=0.34, kind=None, direction=(0, -1, 0), tie=0.07, spread=1.0):
    """A bundle of herbs hung (or laid, along `direction`) by its stalks."""
    key, form = KINDS[b.rng.randrange(len(KINDS))] if kind is None else KINDS[kind]
    top = V((x, y, z))
    d = V(direction).normalized()
    s1 = d.orthogonal().normalized()
    s2 = d.cross(s1)
    if tie:
        T.cord(b, top, top + d * tie, 0.003)
    knot = top + d * tie
    hoop(b, knot + d * 0.02, 0.017, 0.006, "straw", 7, axis=d, sect=3, tone=0.3)
    stalk_key = "straw" if form == "grass" else "brown"
    for i in range(8):
        a, r = b.rng.random() * TAU, math.sqrt(b.rng.random()) * 0.085 * spread
        side = s1 * math.cos(a) + s2 * math.sin(a)
        end = knot + d * ln * b.rng.uniform(0.72, 1.08) + side * r
        mid = knot + d * ln * 0.45 + side * r * 0.45
        tube(b, [knot - d * 0.035 + side * 0.012, mid, end], [0.0032, 0.0025, 0.001], 3, "straw",
             tone=0.45 if stalk_key == "brown" else 0.7, caps=(False, False))
        if form == "leaf":
            for k in range(6):
                p = knot.lerp(mid, 0.6 + 0.1 * k) if k < 3 else mid.lerp(end, (k - 3) / 3)
                u = (d * 0.8 + V((b.rng.uniform(-1, 1), b.rng.uniform(-1, 1), b.rng.uniform(-1, 1)))).normalized() * b.rng.uniform(0.038, 0.062)
                leaf(b, p, u, key, 0.44)
        elif form == "umbel":
            for k in range(3):
                p = mid.lerp(end, 0.2 + 0.3 * k)
                leaf(b, p, (d + side).normalized() * 0.04, "sage", 0.18)
            blob(b, end, 0.017, 0.01, 0.017, "food", 6, 3, 0.2, patch=None, axis=d)
            b.faces[-18:] = [(f[0], T.uv_in(HERB[key], [(u % 1, v % 1) for u, v in f[1]]), *f[2:]) for f in b.faces[-18:]]
            for k in range(5):
                u = V((b.rng.uniform(-1, 1), b.rng.uniform(-1, 1), b.rng.uniform(-1, 1))).normalized() * 0.022
                leaf(b, end, u, key, 0.45)
        elif form == "spike":
            for k in range(9):
                p = mid.lerp(end, 0.3 + 0.08 * k)
                u = (d * 0.6 + V((b.rng.uniform(-1, 1), b.rng.uniform(-1, 1), b.rng.uniform(-1, 1)))).normalized() * 0.026
                leaf(b, p, u, key, 0.42)
            for k in range(2):
                leaf(b, knot.lerp(mid, 0.5 + 0.3 * k), (d + side).normalized() * 0.055, "sage", 0.15)
        elif form == "head":
            for k in range(3):
                leaf(b, mid.lerp(end, 0.25 * k), (d + side * (1 if k % 2 else -1)).normalized() * 0.048, "brown", 0.25)
            for k in range(7):
                u = V((b.rng.uniform(-1, 1), b.rng.uniform(-1, 1), b.rng.uniform(-1, 1))).normalized() * 0.022
                leaf(b, end, u, key, 0.55)
        else:
            for k in range(5):
                p = mid.lerp(end, 0.4 + 0.14 * k)
                leaf(b, p, (d + V((b.rng.uniform(-.5, .5), b.rng.uniform(-.5, .5), b.rng.uniform(-.5, .5)))).normalized() * 0.04, key, 0.14)


def garlic_string(b, x, y, z, n=11):
    T.cord(b, (x, y, z), (x, y - 0.1 - n * 0.033, z), 0.008)
    for i in range(n):
        a = i * 2.4
        c = V((x + math.cos(a) * 0.028, y - 0.12 - i * 0.033, z + math.sin(a) * 0.028))
        r = b.rng.uniform(0.022, 0.03)
        lathe(b, c, [(0, -r), (r * 0.7, -r * 0.75), (r, -r * 0.1), (r * 0.72, r * 0.6), (r * 0.18, r * 1.05), (r * 0.1, r * 1.6)], 8, "food",
              axis=(math.cos(a) * 0.5, 1, math.sin(a) * 0.5), uv=HERB["pale"], rough=0.08, tone=0.5)


def mushroom_string(b, p, q, n=14, sag=0.08):
    p, q = V(p), V(q)
    pt = lambda f: p.lerp(q, f) - UP * sag * math.sin(math.pi * f)
    tube(b, [pt(i / 10) for i in range(11)], 0.0025, 4, "straw", tone=0.25, caps=(False, False))
    for i in range(n):
        c = pt((i + 0.5) / n)
        r = b.rng.uniform(0.014, 0.025)
        axis = V((b.rng.uniform(-0.7, 0.7), 1, b.rng.uniform(-0.7, 0.7)))
        lathe(b, c, [(r * 0.25, -0.012), (r, -0.006), (r * 0.85, 0.008), (r * 0.4, 0.018), (0, 0.02)], 8, "food", axis=axis, rough=0.15,
              uv=HERB["brown"], tone=b.tone(0.15, 0.42))
        tube(b, [c - axis.normalized() * 0.01, c - axis.normalized() * 0.038], [0.008, 0.006], 6, "wax", tone=0.3)


def creased(b, c, profile, sides, tone, seed):
    """A sack's side: folds running down it and wrinkles across."""
    c = V(c)
    rings = []
    for i, (r, h) in enumerate(profile):
        ring = []
        for k in range(sides):
            a = TAU * k / sides
            f = 1 + 0.09 * noise.noise(V((math.cos(a) * 2.6 + seed, math.sin(a) * 2.6, h * 4))) + \
                0.06 * math.sin(a * 7 + seed + h * 5) * (0.4 if i < 2 else 1.0)
            ring.append(c + V((math.cos(a) * r * f, h + 0.014 * noise.noise(V((a * 3, h * 9, seed))), math.sin(a) * r * f)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        dr, dh = profile[i + 1][0] - profile[i][0], profile[i + 1][1] - profile[i][1]
        for k in range(sides):
            j = (k + 1) % sides
            q = [rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k]]
            mid = sum(q, V((0, 0, 0))) / 4 - c
            flat = V((mid.x, 0, mid.z)).normalized()
            facing(b, q, "linen", flat * dh - UP * dr, uv=[(u / sides * 2.6, profile[v][1] / 0.6) for u, v in ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))],
                   tone=tone, grime=0.62 if i == 0 else 0.92)


def sackful(b, x, z, r, h, key, turn=0.0, y=FY):
    """An open sack, its mouth rolled down, full to the brim."""
    with b.at(x, y, z, turn):
        creased(b, (0, 0, 0), [(r * 0.78, 0), (r * 1.08, h * 0.14), (r * 1.04, h * 0.36), (r * 0.94, h * 0.62), (r * 0.86, h * 0.86), (r * 0.9, h * 0.89),
                               (r * 1.03, h * 0.88), (r * 1.09, h * 0.96), (r * 0.99, h * 1.04), (r * 0.82, h * 0.93)], 20, b.tone(0.08, 0.32), turn * 0.1 + h * 9)
        if key == "root":
            facing(b, [(math.cos(TAU * i / 12) * r * 0.85, h * 0.9, math.sin(TAU * i / 12) * r * 0.85) for i in range(12)], "coal", UP, grime=0.6)
            roots(b, 0, h * 0.9, 0, r * 0.85, 22, 0.08)
        else:
            heap(b, 0, h * 0.95, 0, r * 0.86, key, 120)
    col(b, x - r, x + r, y, y + h, z - r, z + r)


# ---------------------------------------------------------------- the brewing bench


def bench(b):
    y = BENCH_TOP
    xw, xf = -4.33, -3.72  # back and front edges
    under = y - 0.090
    # Three thick boards, the front one rubbed round, and a cleat across either end.
    for i, (a, c, r) in enumerate(((xw, xw + 0.195, 0.010), (xw + 0.195, xw + 0.395, 0.010), (xw + 0.395, xf + 0.012, 0.024))):
        F.cut(b, ((a + c) / 2, y - 0.045, -0.885), ((a + c) / 2, y - 0.045, 0.885), c - a - 0.003, 0.090, r=r, step=0.045, k=5 if i == 2 else 3, strip=(2, 6, 4)[i], tone=(0.38, 0.44, 0.48)[i], grime=T.stains)
    for s_ in (-1, 1):
        F.cut(b, (xw - 0.002, y - 0.045, s_ * 0.935), (xf + 0.018, y - 0.045, s_ * 0.935), 0.098, 0.092, r=0.020, step=0.04, k=4, strip=8, tone=0.40, grime=T.stains)
        for x in (xw + 0.10, xw + 0.30, xw + 0.51):
            lathe(b, (x, y, s_ * 0.935), [(0.0115, -0.003), (0.009, 0.0012), (0, 0.0016)], 10, "fine_oak", tone=0.18)
    # Turned legs with square heads and feet.
    for x in (xw + 0.075, xf - 0.062):
        for z in (-0.84, 0.84):
            c = V((x, FY, z))
            F.cut(b, c, c + UP * 0.30, 0.108, 0.108, "fine_oak", 0.009, up=(1, 0, 0), step=0.1, tone=0.45, grime=0.85)
            F.cut(b, c + UP * (under - FY - 0.20), c + UP * (under - FY), 0.108, 0.108, "fine_oak", 0.009, up=(1, 0, 0), step=0.1, tone=0.45)
            h = under - FY - 0.50
            lathe(b, c + UP * 0.30, rounder([(0.050, 0), (0.052, 0.008), (0.036, 0.020), (0.033, 0.030), (0.050, 0.048), (0.054, 0.075), (0.046, 0.110), (0.034, 0.140), (0.031, 0.165), (0.036, h * 0.62), (0.046, h - 0.072), (0.049, h - 0.050), (0.035, h - 0.030),
                                               (0.034, h - 0.022), (0.050, h - 0.010), (0.050, h)], 2), 26, "fine_oak", tone=0.52)
    # An apron with three drawers in it, and rails at the ends and the back.
    zf = xf - 0.022
    F.cut(b, (zf, under - 0.018, -0.79), (zf, under - 0.018, 0.79), 0.030, 0.034, "fine_oak", 0.004, step=0.1, tone=0.42)
    F.cut(b, (zf, under - 0.172, -0.79), (zf, under - 0.172, 0.79), 0.034, 0.040, "fine_oak", 0.007, step=0.1, tone=0.42)
    for z in (-0.79, -0.265, 0.265, 0.79):
        F.cut(b, (zf, under - 0.19, z), (zf, under, z), 0.040, 0.032, "fine_oak", 0.004, up=(1, 0, 0), step=0.1, tone=0.42)
    for i, z in enumerate((-0.527, 0.0, 0.527)):
        F.relief(b, (zf + 0.010, under - 0.149 , z + 0.238), (0, 0, -1), UP, 0.476, 0.112, F.fielded(0.476, 0.112, 0.022), 40, 16, "fine_front", (0.62, 0.55, 0.66)[i], grain="across", deep=0.011)
        for d in (-0.105, 0.105):
            p = V((zf + 0.021, under - 0.093, z + d))
            lathe(b, p, [(0.0135, -0.002), (0.0135, 0.0015), (0.010, 0.0035), (0.0045, 0.0045), (0.0045, 0.009), (0, 0.010)], 16, "fine_brass", axis=(1, 0, 0), tone=0.5)
            hoop(b, p + V((0.0085, -0.014, 0)), 0.0145, 0.0021, "fine_brass", 22, axis=(1, 0.25, 0), sect=7, tone=0.62)
    for z in (-0.84, 0.84):
        for yy, h in ((under - 0.075, 0.14), (FY + 0.235, 0.07)):
            F.cut(b, (xw + 0.11, yy, z), (xf - 0.10, yy, z), 0.030, h, "fine_oak", 0.006, step=0.1, tone=0.4)
    F.cut(b, (xw + 0.05, under - 0.075, -0.80), (xw + 0.05, under - 0.075, 0.80), 0.028, 0.14, "fine_oak", 0.005, step=0.15, tone=0.36)
    for i, x in enumerate((xw + 0.155, xw + 0.315, xw + 0.475)):
        F.cut(b, (x, FY + 0.285, -0.80), (x, FY + 0.285, 0.80), 0.156, 0.030, r=0.007, step=0.1, strip=(1, 5, 3)[i], tone=0.38, grime=0.78)
    # under it: jars, a small cask, a basket of roots and old books
    s = FY + 0.301
    F.scan(b, "barrel", (xw + 0.30, s, -0.62), 60, (0.40, 0.40, 0.40), tone=0.5)
    jar(b, xw + 0.24, s, -0.36, 0.092, 0.21, "linen")
    jar(b, xw + 0.42, s, -0.28, 0.062, 0.13, "leather")
    for z in (-0.10, 0.07):
        jar(b, xw + 0.27 + 0.03 * b.rng.random(), s, z, 0.072, 0.19)
    F.scan(b, "basket", (xw + 0.31, s, 0.46), 90, (0.80, 0.95, 0.80))
    roots(b, xw + 0.31, s + 0.06, 0.46, 0.13, 30, 0.07)
    tome(b, xw + 0.33, s, 0.72, 0.19, 0.26, 0.055, 92, 0.42)
    tome(b, xw + 0.34, s + 0.0555, 0.72, 0.165, 0.225, 0.038, 80, 0.62)
    col(b, xw - 0.05, xf + 0.02, FY, y, -0.98, 0.98)
    # a shelf on the wall above on forged brackets, with what is wanted often
    h = 1.68
    F.cut(b, (-4.372, h, -0.86), (-4.372, h, 0.78), 0.205, 0.036, r=0.010, step=0.06, strip=7, tone=0.44)
    for z in (-0.68, 0.60):
        w = -4.462
        tube(b, [(w, h - 0.020, z), (w + 0.180, h - 0.021, z), (w + 0.186, h - 0.024, z)], 0.0055, 8, "iron", tone=0.42)
        tube(b, [(w, h - 0.018, z), (w, h - 0.235, z)], 0.0055, 8, "iron", tone=0.42)
        curl = [V((w + 0.010 + 0.150 * math.sin(t * 1.5), h - 0.215 + 0.185 * (1 - math.cos(t * 1.5)), z)) for t in [k / 10 for k in range(11)]]
        tube(b, curl, 0.0045, 8, "iron", tone=0.45)
        for cx_, cy_, r in ((w + 0.052, h - 0.062, 0.030),):
            tube(b, [V((cx_ + math.cos(k * 0.55) * r * (1 - k / 17), cy_ + math.sin(k * 0.55) * r * (1 - k / 17), z)) for k in range(14)], 0.0036, 7, "iron", tone=0.45)
    top = h + 0.0185
    row = [("jar", 0.060, 0.155), ("bottle", 1.05, "green"), ("bottle", 0.95, "clear"), ("tome", 0, 0), ("jar", 0.052, 0.12), ("bottle", 1.12, "amber"), ("jar", 0.058, 0.17), ("bottle", 0.9, "clear"), ("bottle", 1.0, "blue"), ("jar", 0.055, 0.13), ("bottle", 1.1, "green"), ("jar", 0.050, 0.10)]
    z = -0.78
    for what, p, q in row:
        if what == "jar":
            jar(b, -4.372, top, z, p, q)
            z += p * 2 + 0.024
        elif what == "bottle":
            bottle(b, -4.366, top, z, p, q)
            z += 0.118
        else:
            tome(b, -4.385, top, z + 0.055, 0.13, 0.17, 0.034, 85, 0.50)
            tome(b, -4.380, top + 0.0345, z + 0.055, 0.12, 0.155, 0.028, 97, 0.35)
            z += 0.165
    # a rail under the shelf with small bunches and a horn spoon
    tube(b, [(-4.455, 1.5, -0.75), (-4.455, 1.5, 0.7)], 0.009, 10, "iron", tone=0.45)
    global NEAR
    NEAR = True
    for i, z in enumerate((-0.6, -0.36, -0.1, 0.16, 0.42, 0.62)):
        for more in range(2):
            bunch(b, -4.445, 1.5, z + 0.012 * more, 0.2 - 0.02 * more, (i * 3 + 1) % 10, tie=0.03, spread=0.62)
    NEAR = False
    # the two lights
    T.candle(b, -4.22, y, 0.45, 0.13, 0.016, "dish")
    T.rushlight(b, -4.17, y, -0.92, 100)


# Where the brewing goes on. The game puts the mortar, the pan, what is in the bowls and the flasks there: see brew/brew.gd.
BREW = dict(
    bowls=[(-3.85, BENCH_TOP, 0.44), (-3.85, BENCH_TOP, 0.63), (-4.03, BENCH_TOP, 0.44), (-4.03, BENCH_TOP, 0.63)],
    mortar=(-3.93, BENCH_TOP, 0.19), fire=(-3.93, BENCH_TOP, -0.23), pan=(-3.90, BENCH_TOP, -0.52), flasks=[(-3.86, BENCH_TOP + 0.012, z) for z in (-0.71, -0.79, -0.87)],
    book=dict(middle=(-4.18, BENCH_TOP + 0.165, 0.03), tilt=52, wide=0.235, high=0.31))


def on_book(u, h, w):
    """A place on the open book: across to the reader's right, out of the page, and down it."""
    t = math.radians(BREW["book"]["tilt"])
    return V(BREW["book"]["middle"]) + V((math.sin(t) * h + math.cos(t) * w, math.cos(t) * h - math.sin(t) * w, -u))


def recipe_book(b):
    """An open book on a slanted rest. Its pages are empty: the game writes on them."""
    wide, high = BREW["book"]["wide"], BREW["book"]["high"]
    out = on_book(0, 1, 0) - on_book(0, 0, 0)

    def slab(u0, u1, h0, h1, w0, w1, mat, bevel=0.003, **kw):
        bar(b, on_book(u0, (h0 + h1) / 2, (w0 + w1) / 2), on_book(u1, (h0 + h1) / 2, (w0 + w1) / 2), abs(w1 - w0), abs(h1 - h0), mat, bevel, up=out, **kw)

    y = BENCH_TOP
    slab(-0.27, 0.27, -0.032, -0.016, -0.165, 0.175, "fine_oak", segs=6, tone=0.5)
    slab(-0.27, 0.27, -0.016, 0.026, 0.166, 0.182, "fine_oak", 0.005, tone=0.55)
    for u in (-0.2, 0.2):
        p = on_book(u, -0.032, -0.12)
        bar(b, p, (p.x - 0.03, y, p.z), 0.022, 0.016, "beam", 0.003, up=(0, 0, 1))
    slab(-wide - 0.012, wide + 0.012, -0.016, -0.006, -high / 2 - 0.008, high / 2 + 0.008, "fine_leather", 0.004, tone=0.42)
    n = 9
    page = lambda s, i, w, k=1.0: on_book(s * (0.003 + wide * i / n), k * (0.006 + 0.026 * math.sin(math.pi * min(1, i / n * 1.3) * 0.75) * (1 - 0.35 * i / n)), w * high / 2)
    for s in (-1, 1):
        for i in range(n):
            for k in range(4):
                w0, w1 = -1 + k / 2, -0.5 + k / 2
                q = [page(s, i, w0), page(s, i + 1, w0), page(s, i + 1, w1), page(s, i, w1)]
                g = lambda e: 0.8 if e else 1.0
                facing(b, q, "linen", out, tone=0.80, grime=0.78 if i == 0 else 0.97, group=("page", s))
            for w in (-1, 1):
                facing(b, [page(s, i, w), page(s, i + 1, w), page(s, i + 1, w, -0.7), page(s, i, w, -0.7)], "wax", on_book(0, 0, w) - on_book(0, 0, 0), tone=0.55, grime=0.7)
        facing(b, [page(s, n, -1), page(s, n, 1), page(s, n, 1, -0.7), page(s, n, -1, -0.7)], "wax", on_book(s, 0, 0) - on_book(0, 0, 0), tone=0.55, grime=0.7)
    # a ribbon hanging over the foot of it
    tube(b, [on_book(0.004, 0.012, 0.1), on_book(0.012, 0.03, 0.165), on_book(0.02, 0.034, 0.2), on_book(0.018, 0.03, 0.225)], 0.003, 4, "wool", tone=0.3)


def rounder(prof, k=4):
    """A profile with a smooth curve through its points."""
    p = [prof[0], *prof, prof[-1]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for i in range(k):
            t = i / k
            out.append(tuple(0.5 * (2 * q + (r - o) * t + (2 * o - 5 * q + 4 * r - s) * t * t + (3 * q - o - 3 * r + s) * t ** 3) for o, q, r, s in zip(a, b, c, d)))
    return [(max(r, 0.0), h) for r, h in out] + [prof[-1]]


def bowl(b, x, y, z, r=0.078):
    """A turned wooden bowl, empty."""
    lathe(b, (x, y, z), rounder([(0, 0.004), (0.034, 0.001), (0.039, 0.0), (0.041, 0.006), (0.050, 0.013), (0.064, 0.024), (r * 0.96, 0.043), (r, 0.053), (r - 0.0025, 0.0575), (r - 0.0075, 0.055), (0.062, 0.033),
                                 (0.038, 0.0145), (0, 0.010)], 3), 44, "fine_oak", tone=b.tone(0.16, 0.66), grime=0.95, rough=0.008)


def bench_tools(b):
    """Every tool that lies on the bench. From left to right: herbs, mortar, fire, pan and flasks, with the recipe behind."""
    y = BENCH_TOP
    recipe_book(b)
    for p in BREW["bowls"]:
        bowl(b, *p)
    # a brazier: a clay dish for the coals in an iron stand
    x, _, z = BREW["fire"]
    lathe(b, (x, y, z), rounder([(0, 0.006), (0.070, 0.004), (0.082, 0.008), (0.104, 0.022), (0.120, 0.044), (0.1255, 0.0525), (0.1225, 0.0575), (0.1150, 0.054), (0.104, 0.036), (0.07, 0.021), (0, 0.018)], 3),
          44, "fine_crockery", rough=0.010, tone=0.42, grime=0.62)
    hoop(b, (x, y + 0.047, z), 0.1235, 0.0038, "iron", 44, sect=7, tone=0.4)
    for k in range(4):
        a = TAU * k / 4 + 0.6
        d = V((math.cos(a), 0, math.sin(a)))
        o = V((x, y, z))
        tube(b, [o + d * 0.124 + UP * 0.050, o + d * 0.131 + UP * 0.030, o + d * 0.122 + UP * 0.010, o + d * 0.128 + UP * 0.004, o + d * 0.139 + UP * 0.005], [0.004, 0.004, 0.0038, 0.0045, 0.003], 8, "iron", tone=0.42)
        lathe(b, o + d * 0.126 + UP * 0.049, [(0.0055, 0), (0.0045, 0.003), (0, 0.004)], 10, "iron", axis=d, tone=0.5)
    # a straw ring where the pan stands when it is off the fire
    x, _, z = BREW["pan"]
    for r, h in ((0.075, 0.006), (0.064, 0.007), (0.053, 0.006)):
        hoop(b, (x, y + h, z), r, 0.0065, "straw", 34, sect=6, tone=b.tone(0.1, 0.32))
    # a tray for the flasks
    zs = [p[2] for p in BREW["flasks"]]
    x = BREW["flasks"][0][0]
    F.cut(b, (x, y + 0.006, min(zs) - 0.052), (x, y + 0.006, max(zs) + 0.052), 0.1, 0.012, r=0.002, step=0.05, tone=0.42)
    for s in (-1, 1):
        F.cut(b, (x + s * 0.05, y + 0.014, min(zs) - 0.060), (x + s * 0.05, y + 0.014, max(zs) + 0.060), 0.009, 0.028, "fine_oak", 0.003, step=0.05, tone=0.5)
    for z in (min(zs) - 0.056, max(zs) + 0.056):
        F.cut(b, (x - 0.046, y + 0.013, z), (x + 0.046, y + 0.013, z), 0.008, 0.026, "fine_oak", 0.003, step=0.05, tone=0.5)
    # scales, and their weights in a row
    balance(b, -4.235, y, 0.735, 0.33, 0.145, sway=0.045)
    weights(b, -4.120, y, 0.640, 5)
    # an ink pot with a quill
    ix, iz = -4.235, -0.300
    lathe(b, (ix, y, iz), rounder([(0, 0.003), (0.026, 0), (0.0305, 0.006), (0.031, 0.026), (0.024, 0.040), (0.0165, 0.044), (0.0175, 0.052), (0.0140, 0.053), (0.0125, 0.044), (0.0125, 0.034), (0, 0.033)], 3), 30, "fine_glazed", tone=0.3)
    quill = [V((ix + 0.004, y + 0.036, iz + 0.003)), V((ix - 0.012, y + 0.105, iz - 0.017)), V((ix - 0.034, y + 0.170, iz - 0.050)), V((ix - 0.050, y + 0.215, iz - 0.095))]
    tube(b, quill, [0.0022, 0.0021, 0.0016, 0.0006], 7, "wax", tone=0.75)
    for k in range(34):
        t = 0.34 + 0.64 * k / 34
        i = min(2, int(t * 3))
        p = quill[i].lerp(quill[i + 1], t * 3 - i)
        d = (quill[i + 1] - quill[i]).normalized()
        out = d.cross(V((1, 0.2, 0))).normalized()
        w = 0.017 * math.sin(min(1.0, (t - 0.30) / 0.72) * math.pi) ** 0.6
        for s in (-1, 1):
            q = p + out * s * w * (1.0 if s > 0 else 0.6) + d * 0.014
            facing(b, [p - d * 0.0022, p + d * 0.0022, q + d * 0.0018, q - d * 0.0018], "linen", V((1, 0.4, 0)), tone=0.85)
    # sand glass: real glass between two turned plates
    gx, gz = -4.235, 0.325
    for yy, flip in ((0.0, 1), (0.158, -1)):
        lathe(b, (gx, y + yy + (0.013 if flip < 0 else 0), gz), [(0, 0), (0.040, 0), (0.0435, 0.003 * flip), (0.0435, 0.008 * flip), (0.039, 0.012 * flip), (0.030, 0.013 * flip), (0, 0.013 * flip)], 30, "fine_oak", tone=0.5)
    for k in range(3):
        a = TAU * k / 3
        lathe(b, (gx + math.cos(a) * 0.036, y + 0.012, gz + math.sin(a) * 0.036), rounder([(0.0036, 0), (0.0048, 0.010), (0.0030, 0.022), (0.0042, 0.050), (0.0060, 0.0735), (0.0042, 0.097), (0.0030, 0.125), (0.0048, 0.137), (0.0036, 0.147)], 2), 12, "fine_oak", tone=0.55)
    glass(b, (gx, y + 0.013, gz), rounder([(0.020, 0), (0.0265, 0.010), (0.0275, 0.030), (0.0190, 0.056), (0.0042, 0.0710), (0.0042, 0.0745), (0.0190, 0.089), (0.0275, 0.115), (0.0265, 0.135), (0.020, 0.145)], 3), "clear", 28)
    lathe(b, (gx, y + 0.0135, gz), rounder([(0.0245, 0.002), (0.0245, 0.016), (0.012, 0.030), (0, 0.040)], 3), 22, "straw", tone=0.72)
    lathe(b, (gx, y + 0.0135, gz), [(0.0030, 0.074), (0.0120, 0.084), (0.0128, 0.086), (0, 0.083)], 18, "straw", tone=0.72)
    still(b, -4.11, y, -0.68)
    # what she is reading and has written, between the rest and the herbs
    leaf_of_paper(b, -3.835, y, -0.02, 0.115, 0.160, 74)
    leaf_of_paper(b, -4.190, y, 0.865, 0.105, 0.150, 20, 0.02)
    scroll(b, (-4.285, y + 0.014, -0.905), (-4.115, y + 0.014, -0.925))
    scroll(b, (-4.270, y + 0.040, -0.915), (-4.120, y + 0.039, -0.905), 0.0115)
    F.loose(b, "board", -3.905, y, 0.845, -4)
    F.loose(b, "knife", -3.90, y + 0.030, 0.850, -80)


# ---------------------------------------------------------------- the rest of the tower


def wall_shelf(b, a, y, w, items=True):
    with on_wall(b, a, 0, R - 0.04):
        T.shelf(b, (-w / 2, y, 0.0), (w / 2, y, 0.0), (0, 0, 1), 0.2)
        x = -w / 2 + 0.09
        while x < w / 2 - 0.06 and items:
            k = b.rng.random()
            if k < 0.5:
                r = b.rng.uniform(0.05, 0.075)
                jar(b, x, y + 0.018, 0.11, r, b.rng.uniform(0.11, 0.2))
                x += r * 2 + 0.03
            elif k < 0.8:
                bottle(b, x, y + 0.018, 0.12, b.rng.uniform(0.9, 1.2))
                x += 0.12
            else:
                for dx in (0, 0.065):
                    salve(b, x + dx, y + 0.018, 0.12)
                x += 0.17


def tower_things(b):
    # shelves either side of the hearth
    for a, w in ((-2.38, 0.95), (2.45, 0.9)):
        for y in (1.28, 1.72, 2.16):
            wall_shelf(b, a, y, w * (1.0 if y < 2 else 0.8))
    # a water cask with a lid and ladle, north east
    cx, cz = -0.86, -1.02
    lathe(b, (cx, FY, cz), [(0, 0.02), (0.22, 0), (0.265, 0.3), (0.235, 0.6), (0.21, 0.62), (0.2, 0.56), (0, 0.56)], 22, "boards", smooth=False)
    for y, r in ((0.08, 0.238), (0.3, 0.268), (0.52, 0.248)):
        hoop(b, (cx, FY + y, cz), r, 0.01, "iron", 26, sect=4)
    lathe(b, (cx, FY + 0.615, cz), [(0.235, 0), (0.23, 0.025), (0.0, 0.028)], 22, "plank", tone=0.45)
    T.jug(b, cx - 0.04, FY + 0.643, cz + 0.02, 140, 0.85)
    col(b, cx - 0.27, cx + 0.27, FY, FY + 0.65, cz - 0.27, cz + 0.27)
    # south west, under the round window: a chest with cloths and a drying frame above it
    with on_wall(b, -0.95, 0, R - 0.28):
        block(b, (-0.42, FY + 0.05, -0.2), (0.42, FY + 0.45, 0.2), "boards", 0.02, tone=0.42)
        bar(b, (-0.45, FY + 0.48, 0), (0.45, FY + 0.48, 0), 0.45, 0.055, "plank", 0.018, segs=6, tone=0.5)
        for x in (-0.36, 0.36):
            bar(b, (x, FY + 0.06, 0.205), (x, FY + 0.5, 0.205), 0.045, 0.012, "iron", 0.003, up=(0, 0, 1))
            for z in (-0.17, 0.17):
                block(b, (x - 0.04, FY, z - 0.04), (x + 0.04, FY + 0.07, z + 0.04), "beam", 0.01)
        folded(b, -0.18, FY + 0.51, 0.0, 0.32, 0.24, 3)
        wicker(b, 0.21, FY + 0.51, 0.0, 0.16, 0.11)
        heap(b, 0.21, FY + 0.6, 0.0, 0.14, "yellow", 110)
    p = tp(-0.95, 0, R - 0.28)
    col(b, p.x - 0.35, p.x + 0.35, FY, FY + 0.6, p.z - 0.35, p.z + 0.35)
    # a drying frame with three trays, west of the door
    with on_wall(b, -0.47, 0, R - 0.22):
        for x in (-0.3, 0.3):
            for z in (-0.13, 0.13):
                bar(b, (x, FY, z), (x, FY + 1.25, z), 0.045, 0.045, "beam", 0.009, up=(0, 0, 1), segs=3)
        for k, (yy, key) in enumerate(((0.45, "brown"), (0.8, "red"), (1.15, "sage"))):
            for z in (-0.14, 0.14):
                bar(b, (-0.33, FY + yy, z), (0.33, FY + yy, z), 0.02, 0.05, "plank", 0.005)
            for x in (-0.32, 0.32):
                bar(b, (x, FY + yy, -0.14), (x, FY + yy, 0.14), 0.02, 0.05, "plank", 0.005)
            for i in range(11):
                tube(b, [(-0.32, FY + yy - 0.012, -0.12 + i * 0.024), (0.32, FY + yy - 0.012, -0.12 + i * 0.024)], 0.004, 4, "straw", caps=(False, False))
            for _ in range(190):
                q = V((b.rng.uniform(-0.29, 0.27), FY + yy - 0.002 + b.rng.random() * 0.018, b.rng.uniform(-0.11, 0.11)))
                leaf(b, q, V((b.rng.uniform(-1, 1), b.rng.uniform(-.2, .3), b.rng.uniform(-1, 1))).normalized() * 0.038, key)
    p = tp(-0.47, 0, R - 0.22)
    col(b, p.x - 0.3, p.x + 0.3, FY, FY + 1.25, p.z - 0.2, p.z + 0.2)
    # by the door: a lantern on a bracket (west), a cloak and pegs (east)
    with on_wall(b, 0.36, 0, R):
        tube(b, [(0, 2.34, 0.0), (0, 2.36, 0.2), (0, 2.31, 0.25)], 0.011, 8, "iron")
        tube(b, [(0, 2.08, 0.0), (0, 2.35, 0.16)], 0.008, 6, "iron")
        T.lantern(b, 0, 2.01, 0.24)
    with on_wall(b, 0.52, 0, R - 0.02):
        bar(b, (-0.3, 1.72, 0.0), (0.3, 1.72, 0.0), 0.028, 0.09, "plank", 0.008, segs=4)
        for x in (-0.18, 0.18):
            tube(b, [(x, 1.71, 0.01), (x, 1.73, 0.09), (x, 1.755, 0.11)], [0.016, 0.013, 0.017], 8, "beam", tone=0.55)
        T.garment(b, V((-0.16, 1.72, 0.11)), V((1, 0, 0)), V((0, 0, 1)), 1.1, 0.27, "wool", 0.32, 4)
        blob(b, (-0.16, 1.65, 0.09), 0.09, 0.08, 0.055, "wool", 14, 8, 0.12, tone=0.3)
        lathe(b, (0.18, 1.6, 0.06), [(0.17, 0), (0.16, 0.012), (0.085, 0.02), (0.08, 0.085), (0.05, 0.11), (0, 0.115)], 24, "straw", axis=(0, 0.25, 1))
    # a stool by the bench end and one by the fire
    T.stool_round(b, -3.3, 1.02, 0.17, 0.46, 30)
    T.stool_round(b, -3.15, -0.98, 0.15, 0.34, 80)
    # garlic, mushrooms and bunches from the ceiling beams
    y = TCEIL - 0.22
    for i, x in enumerate((-3.95, -3.55, -3.15, -2.7, -1.65, -1.2)):
        bunch(b, x, y, -0.52, b.rng.uniform(0.28, 0.4), (i * 3) % 10, tie=b.rng.uniform(0.08, 0.2))
    for i, x in enumerate((-3.8, -3.35, -1.6, -1.15, -0.75)):
        bunch(b, x, y, 0.52, b.rng.uniform(0.28, 0.4), (i * 3 + 4) % 10, tie=b.rng.uniform(0.06, 0.18))
    for x in (-3.5, -3.25, -1.0):
        garlic_string(b, x, y, -1.55)
    mushroom_string(b, (-3.0, y, 0.52), (-1.9, y, 0.52), 18, 0.14)
    mushroom_string(b, (-4.2, y, -0.45), (-3.5, y + 0.02, 0.5), 12, 0.1)
    mushroom_string(b, (-1.45, y, -1.55), (-0.6, y, -0.55), 14, 0.1)


# ---------------------------------------------------------------- the counter and the shop


def folded(b, x, y, z, w, d, n, turn=0.0):
    with b.at(x, y, z, turn):
        yy = 0.0
        for i in range(n):
            h = b.rng.uniform(0.028, 0.045)
            dx, dz = b.rng.uniform(-0.012, 0.012), b.rng.uniform(-0.01, 0.01)
            mat = b.rng.choice(("linen", "linen", "wool"))
            tn = b.tone(0.2, 0.55)
            block(b, (dx - w / 2, yy, dz - d / 2), (dx + w / 2, yy + h * 0.46, dz + d / 2), mat, h * 0.2, tone=tn)
            block(b, (dx - w / 2 + 0.008, yy + h * 0.5, dz - d / 2), (dx + w / 2, yy + h * 0.96, dz + d / 2), mat, h * 0.2, tone=tn - 0.04)
            yy += h


def counter(b):
    x0, x1, z0, z1 = COUNTER
    y = CTOP
    under = y - 0.080
    for i, (a, c, r) in enumerate(((x0 - 0.05, x0 + 0.17, 0.027), (x0 + 0.17, x0 + 0.37, 0.010), (x0 + 0.37, x1 + 0.01, 0.010))):
        F.cut(b, ((a + c) / 2, y - 0.040, z0 + 0.075), ((a + c) / 2, y - 0.040, z1 - 0.045), c - a - 0.003, 0.080, r=r, step=0.045, k=5 if i == 0 else 3, strip=(5, 1, 8)[i], tone=(0.56, 0.50, 0.53)[i], grime=T.stains)
    for z in (z0 + 0.020, z1 + 0.010):
        F.cut(b, (x0 - 0.056, y - 0.040, z), (x1 + 0.016, y - 0.040, z), 0.108, 0.082, r=0.022, step=0.04, k=4, strip=3, tone=0.46, grime=T.stains)
    T.panelled(b, (x0 + 0.05, 0, z0 + 0.03), (0, 0, 1), z1 - z0 - 0.06, FY, under, 4, carved=False)
    T.panelled(b, (x1 - 0.02, 0, z0 + 0.03), (-1, 0, 0), x1 - x0 - 0.07, FY, under, 1, carved=False)
    T.panelled(b, (x0 + 0.05, 0, z1 - 0.03), (1, 0, 0), x1 - x0 - 0.07, FY, under, 1, carved=False)
    for z in (z0 + 0.05, z1 - 0.05):
        bar(b, (x1 - 0.05, FY, z), (x1 - 0.05, under, z), 0.07, 0.07, "beam", 0.012, up=(0, 0, 1))
    # her side: a shelf under the top with cloths and paper-wrapped goods
    bar(b, (x1 - 0.21, FY + 0.45, z0 + 0.04), (x1 - 0.21, FY + 0.45, z1 - 0.04), 0.38, 0.03, "plank", 0.007, segs=14, tone=0.42)
    folded(b, x1 - 0.2, FY + 0.465, -0.9, 0.26, 0.3, 4)
    for z in (-0.5, -0.36):
        jar(b, x1 - 0.2, FY + 0.465, z, 0.065, 0.14)
    wicker(b, x1 - 0.2, FY + 0.465, 0.66, 0.15, 0.13)
    heap(b, x1 - 0.2, FY + 0.57, 0.66, 0.13, "straw", 90)
    for z in (0.95, 1.1):
        sackful(b, x1 - 0.2, z, 0.09, 0.19, "brown", y=FY + 0.465)
    col(b, x0, x1, FY, y, z0, z1)
    # the closed end, towards the front wall: a half door of planks
    hx = x0 + 0.24
    z = z1 + 0.05
    while z < SZ1 - 0.06:
        w = min(0.2, SZ1 - 0.03 - z)
        bar(b, (hx, FY + 0.04, z + w / 2), (hx, FY + 0.9, z + w / 2), w - 0.008, 0.035, "boards", 0.007, up=(1, 0, 0), segs=3, tone=b.tone(0.15, 0.45))
        z += w
    for yy in (FY + 0.18, FY + 0.76):
        bar(b, (hx - 0.028, yy, z1 + 0.03), (hx - 0.028, yy, SZ1 - 0.03), 0.02, 0.09, "plank", 0.005)
        bar(b, (hx - 0.042, yy, SZ1 - 0.45), (hx - 0.042, yy, SZ1 - 0.02), 0.01, 0.045, "iron", 0.002, taper=0.6)
    bar(b, (hx, FY + 0.93, z1 + 0.02), (hx, FY + 0.93, SZ1 - 0.02), 0.07, 0.05, "beam", 0.012)
    col(b, hx - 0.05, hx + 0.05, FY, FY + 0.95, z1, SZ1)
    counter_things(b)


def counter_things(b):
    y = CTOP
    # the keeper's small mortar, before them
    mortar(b, MORTAR[0], y, MORTAR[2], 0.075, pestle=False)  # she has the pestle
    # scales, at the north end
    balance(b, 2.66, y, -0.74, 0.385, 0.18)
    heap(b, 2.67, y + 0.158, -0.74 - 0.175, 0.040, "yellow", 30, 0.018, 0.013)
    weights(b, 2.50, y, -0.56, 4)
    # a tray of little salve pots
    tx, tz = 2.56, 0.72
    F.cut(b, (tx, y + 0.007, tz - 0.2), (tx, y + 0.007, tz + 0.2), 0.28, 0.014, r=0.003, step=0.06, tone=0.55)
    for p, q in (((-0.14, -0.2), (0.14, -0.2)), ((-0.14, 0.2), (0.14, 0.2)), ((-0.14, -0.2), (-0.14, 0.2)), ((0.14, -0.2), (0.14, 0.2))):
        F.cut(b, (tx + p[0], y + 0.022, tz + p[1]), (tx + q[0], y + 0.022, tz + q[1]), 0.014, 0.034, "fine_oak", 0.004, step=0.05, tone=0.6)
    for i in range(3):
        for j in range(4):
            if (i, j) != (2, 1):
                salve(b, tx - 0.085 + i * 0.085, y + 0.014, tz - 0.14 + j * 0.093, 0.03)
    # a bunch being tied, its cord and shears
    bunch(b, 2.57, y + 0.035, 0.38, 0.26, 2, direction=(-0.45, 0.0, 1.0), tie=0.0, spread=0.55)
    pts = [(2.6 + 0.03 * math.cos(i * 1.3) + i * 0.012, y + 0.004, 0.42 + 0.03 * math.sin(i * 1.3)) for i in range(16)]
    tube(b, pts, 0.0028, 5, "straw", tone=0.55, caps=(False, False))
    lathe(b, (2.79, y, 0.45), [(0, 0), (0.035, 0), (0.042, 0.022), (0.035, 0.045), (0, 0.048)], 14, "straw", tone=0.55)
    # candles at both ends
    T.candle(b, 2.52, y, -1.14, 0.15, 0.017, "stick")
    T.candle(b, 2.7, y, 1.1, 0.1, 0.018, "dish")
    # a couple of bottles for a customer
    for dx, dz, s, colr in ((2.44, -1.0, 1.1, "amber"), (2.52, -0.93, 0.85, "green"), (2.46, 1.08, 1.2, "blue")):
        bottle(b, dx, y, dz, s, colr, label=True, seal=True)


def drawers(b, z0, z1, y0, y1, cols, rows):
    """A chest of small drawers against the east wall, fronts facing -x."""
    xf = SX1 - 0.34
    block(b, (xf + 0.012, y0, z0), (SX1 - 0.02, y1, z1), "beam", 0.008, tone=0.35)
    w, h = (z1 - z0 - 0.04) / cols, (y1 - y0 - 0.04) / rows
    for i in range(cols):
        for j in range(rows):
            za, ya = z0 + 0.02 + w * i, y0 + 0.02 + h * j
            out = b.rng.uniform(0.025, 0.06) if b.rng.random() < 0.06 else 0.0
            block(b, (xf - out, ya + 0.008, za + 0.008), (xf + 0.02, ya + h - 0.008, za + w - 0.008), "plank", 0.006, tone=b.tone(0.14, 0.55))
            c = (xf - out, ya + h * 0.42, za + w / 2)
            lathe(b, c, [(0.008, 0), (0.007, 0.012), (0.016, 0.018), (0.014, 0.028), (0, 0.031)], 10, "iron" if (i + j) % 7 == 0 else "beam", axis=(-1, 0, 0), tone=0.65)
            ly = ya + h * 0.6
            facing(b, [(xf - out - 0.002, ly, za + w * 0.3), (xf - out - 0.002, ly, za + w * 0.7), (xf - out - 0.002, ly + h * 0.22, za + w * 0.7),
                       (xf - out - 0.002, ly + h * 0.22, za + w * 0.3)], "painted", (-1, 0, 0),
                   uv=T.uv_in(PAPER, [(0, 0), (1, 0), (1, 0.4), (0, 0.4)]), tone=0.55)


def shelves(b):
    xf, xb = SX1 - 0.33, SX1 - 0.02
    zs = [SZ0 + 0.02, -1.1, 0.0, 1.1, SZ1 - 0.02]
    levels = [FY + 0.1, FY + 0.54, FY + 0.98, FY + 1.38, FY + 1.76, FY + 2.14]
    for z in zs:
        bar(b, (xf + 0.03, FY, z), (xf + 0.03, levels[-1] + 0.04, z), 0.06, 0.06, "beam", 0.01, up=(0, 0, 1), segs=7, adze=0.003)
    for i, (za, zb) in enumerate(zip(zs, zs[1:])):
        chest = i in (1, 2)
        for k, y in enumerate(levels):
            if chest and k < 2:
                continue
            bar(b, ((xf + xb) / 2, y - 0.018, za), ((xf + xb) / 2, y - 0.018, zb), xb - xf, 0.034, "plank", 0.007, segs=4, tone=b.tone(0.1, 0.46))
        if chest:
            drawers(b, za + 0.035, zb - 0.035, FY, levels[2] - 0.035, 5, 5)
        for k, y in enumerate(levels[:-1]):
            if chest and k < 2:
                continue
            high = levels[k + 1] - y - 0.05
            z = za + 0.05
            what = {0: ("basket", "crock"), 1: ("crock", "cloth", "basket"), 2: ("jar", "jar", "bottle", "salve"),
                    3: ("jar", "bottle", "bottle", "jar"), 4: ("jar", "jar", "bottle", "cloth", "basket")}[k]
            last = None
            while z < zb - 0.09:
                if last is None or b.rng.random() < 0.35:
                    last = b.rng.choice(what)
                room = zb - 0.04 - z
                x = SX1 - 0.2 + b.rng.uniform(-0.04, 0.02)
                if last == "basket" and room > 0.3:
                    r = min(0.14, room / 2)
                    wicker(b, SX1 - 0.18, y, z + r, r, min(0.17, high - 0.1))
                    top = y + min(0.17, high - 0.1)
                    key = b.rng.choice(("root", "brown", "yellow", "sage", "red", "pale"))
                    if key == "root":
                        roots(b, SX1 - 0.18, top - 0.05, z + r, r * 0.85, 18, 0.06)
                    else:
                        heap(b, SX1 - 0.18, top - 0.015, z + r, r * 0.82, key, 70, 0.03, 0.05)
                    z += r * 2 + 0.03
                elif last == "crock" and room > 0.2:
                    r = b.rng.uniform(0.085, 0.13)
                    r = min(r, room / 2)
                    T.crock(b, SX1 - 0.18, y, z + r, r, min(high - 0.06, r * 2.4))
                    z += r * 2 + 0.035
                elif last == "cloth" and room > 0.3:
                    folded(b, SX1 - 0.17, y, z + 0.13, 0.26, 0.24, b.rng.randrange(3, 7))
                    z += 0.29
                elif last == "bottle":
                    s = b.rng.uniform(0.9, 1.3)
                    bottle(b, x - 0.02, y, z + 0.04 * s, s)
                    if b.rng.random() < 0.6:
                        bottle(b, x + 0.1, y, z + 0.04 * s + 0.02, s * 0.95, label=False)
                    z += 0.095 * s
                elif last == "salve" and room > 0.09:
                    for dx in (-0.08, 0.01, 0.09):
                        salve(b, x + dx, y, z + 0.036, 0.033)
                    if b.rng.random() < 0.5:
                        salve(b, x - 0.035, y + 0.052, z + 0.04, 0.03)
                    z += 0.085
                else:
                    r = min(b.rng.uniform(0.05, 0.085), room / 2)
                    jar(b, x, y, z + r, r, min(high - 0.05, b.rng.uniform(0.11, 0.24)))
                    z += r * 2 + 0.028
        # the top: big things and baskets
        y = levels[-1]
        z = za + 0.18
        while z < zb - 0.14:
            k = b.rng.random()
            if k < 0.35:
                wicker(b, SX1 - 0.19, y, z, 0.14, 0.13)
            elif k < 0.75:
                T.crock(b, SX1 - 0.19, y, z, b.rng.uniform(0.08, 0.12), b.rng.uniform(0.16, 0.24))
            else:
                T.jug(b, SX1 - 0.2, y, z, 180 + b.rng.uniform(-40, 40))
            z += b.rng.uniform(0.3, 0.4)
    # two candles among the jars, in the wall's brackets before the uprights
    for z in (-1.1, 1.1):
        y = FY + 1.52
        tube(b, [(xf, y - 0.012, z), (xf - 0.11, y - 0.012, z)], 0.01, 8, "iron")
        tube(b, [(xf, y - 0.13, z), (xf - 0.09, y - 0.015, z)], 0.006, 6, "iron")
        lathe(b, (xf - 0.11, y - 0.01, z), [(0.012, 0), (0.045, 0.012), (0.046, 0.018), (0.012, 0.014)], 14, "iron", cap0=True)
        T.candle(b, xf - 0.11, y + 0.003, z, 0.09, 0.014, None)
    col(b, xf - 0.02, SX1, FY, FY + 2.2, SZ0, SZ1)


def customers(b):
    # a bench under the front window, and the cat's cushion on its end
    T.bench(b, 1.15, 1.9, 1.3, 0.0, 0)
    y = FY + 0.46
    blob(b, (0.72, y + 0.035, 1.9), 0.19, 0.05, 0.14, "wool", 24, 9, 0.05, flat=0.6, power=0.55, tone=0.4)
    hoop(b, (0.72, y + 0.072, 1.9), 0.075, 0.018, "wool", 18, sect=6, tone=0.3, squash=0.75)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p = V((0.72 + sx * 0.165, y + 0.032, 1.9 + sz * 0.118))
            for k in range(6):
                tube(b, [p, p + V((sx * 0.03 + b.rng.uniform(-.012, .012), -0.025, sz * 0.025 + b.rng.uniform(-.012, .012)))], 0.002, 3, "straw", tone=0.45)
    # the table of salves by the back wall
    x0, x1, z0, z1 = 1.12, 2.06, SZ0 + 0.1, SZ0 + 0.58
    ty = FY + 0.76
    for k in range(3):
        d = (z1 - z0) / 3
        bar(b, (x0, ty - 0.022, z0 + d * (k + 0.5)), (x1, ty - 0.022, z0 + d * (k + 0.5)), d - 0.004, 0.044, "plank", 0.008, segs=9, tone=b.tone(0.12, 0.46),
            grime=T.stains)
    for x in (x0 + 0.09, x1 - 0.09):
        for z, s in ((z0 + 0.07, -1), (z1 - 0.07, 1)):
            bar(b, (x + (-0.03 if x < 1.6 else 0.03), FY, z + s * 0.02), (x, ty - 0.04, z), 0.055, 0.055, "beam", 0.012, up=(0, 0, 1), segs=3)
        bar(b, (x, FY + 0.24, z0 + 0.07), (x, FY + 0.24, z1 - 0.07), 0.035, 0.05, "beam", 0.008)
    cloth(b, [[(x0 + 0.2 + 0.055 * i, ty + 0.004 + 0.002 * math.sin(i * 2.1 + j), z0 + 0.04 + 0.085 * j) for j in range(6)] +
              [(x0 + 0.2 + 0.055 * i, ty - 0.11 - 0.01 * math.sin(i * 1.7), z1 + 0.012)] for i in range(11)], "linen", 0.004, 0.45)
    for i in range(5):
        for j in range(3):
            if (i + j * 2) % 7 != 3:
                salve(b, x0 + 0.26 + i * 0.105, ty + 0.008, z0 + 0.1 + j * 0.12, 0.034)
    for j in range(2):
        salve(b, x0 + 0.34 + j * 0.2, ty + 0.06, z0 + 0.16, 0.03)
    T.crock(b, x0 + 0.1, ty, z0 + 0.16, 0.075, 0.15)
    bunch(b, x1 - 0.04, ty + 0.03, z0 + 0.1, 0.26, 3, direction=(-0.25, 0.0, 1.0), tie=0.0, spread=0.6)
    wicker(b, 1.45, FY, z0 + 0.24, 0.2, 0.2)
    heap(b, 1.45, FY + 0.19, z0 + 0.24, 0.17, "purple", 130)
    col(b, x0, x1, FY, ty, SZ0, z1)
    # sacks and baskets of roots and flowers in the north west corner
    sackful(b, 0.56, -1.86, 0.23, 0.55, "root", 20)
    sackful(b, 0.53, -1.34, 0.19, 0.42, "yellow", -15)
    wicker(b, 0.93, FY, -1.76, 0.16, 0.24)
    heap(b, 0.93, FY + 0.23, -1.76, 0.14, "red", 110)
    col(b, 0.77, 1.09, FY, FY + 0.3, -1.92, -1.6)
    T.sack(b, 0.42, FY, -0.98, 0.15, 0.4, 40)
    # a barrel behind the table end, with a lid and a basket on it
    cx, cz = 0.62, 1.2
    lathe(b, (cx, FY, cz), [(0, 0.02), (0.21, 0), (0.262, 0.34), (0.225, 0.68), (0.2, 0.7), (0.19, 0.64), (0, 0.64)], 22, "boards", smooth=False)
    for y_, r in ((0.08, 0.227), (0.22, 0.252), (0.46, 0.254), (0.6, 0.236)):
        hoop(b, (cx, FY + y_, cz), r, 0.009, "iron", 26, sect=4)
    lathe(b, (cx, FY + 0.695, cz), [(0.225, 0), (0.22, 0.026), (0.0, 0.03)], 22, "plank", tone=0.45)
    wicker(b, cx - 0.02, FY + 0.725, cz, 0.16, 0.12)
    heap(b, cx - 0.02, FY + 0.835, cz, 0.14, "sage", 110)
    col(b, cx - 0.27, cx + 0.27, FY, FY + 0.73, cz - 0.27, cz + 0.27)
    # broom in the corner
    tube(b, [(0.4, FY + 0.34, 2.02), (0.3, FY + 1.42, 2.14)], 0.014, 9, "plank", tone=0.6)
    for i in range(130):
        a, r = b.rng.random() * TAU, b.rng.random() ** 0.5
        top = V((0.4 + math.cos(a) * r * 0.025, FY + 0.38, 2.015 + math.sin(a) * r * 0.025))
        end = V((0.42 + math.cos(a) * r * 0.11, FY + 0.006, 1.98 + math.sin(a) * r * 0.075))
        tube(b, [top, top.lerp(end, 0.5) + V((0, 0, -0.01)), end], [0.0035, 0.003, 0.0015], 3, "straw", tone=b.tone(0.2, 0.4), caps=(False, False))
    for yy, r in ((0.3, 0.035), (0.37, 0.028)):
        hoop(b, (0.403, FY + yy, 2.012), r, 0.006, "straw", 14, sect=4, tone=0.25)
    # a rush mat before the counter
    for i in range(34):
        z = -0.55 + i * 0.033
        tube(b, [(1.62 + b.rng.uniform(-.01, .01), FY + 0.007, z), (1.95, FY + 0.009, z + 0.006), (2.28 + b.rng.uniform(-.01, .01), FY + 0.007, z)],
             0.017, 5, "straw", tone=b.tone(0.14, 0.3), squash=0.45)
    for x in (1.68, 1.95, 2.22):
        tube(b, [(x, FY + 0.016, -0.56), (x, FY + 0.016, 0.57)], 0.005, 4, "straw", tone=0.2)
    # window sills
    s = 0.95 - 0.13 * 0.75 + 0.026
    T.jug(b, 1.45, s, 2.32, 200, 0.65)
    bottle(b, 1.85, s, 2.3, 1.1, "blue")
    bottle(b, 1.97, s, 2.33, 0.9, "amber")
    jar(b, 2.12, s, 2.31, 0.05, 0.1)
    jar(b, 2.02, 1.0 - 0.13 * 0.75 + 0.026, -2.31, 0.055, 0.11)
    bottle(b, 1.85, 1.0 - 0.13 * 0.75 + 0.026, -2.32, 1.0, "green")
    # a candle on a bracket by the arch
    bx, by, bz = SX0 + 0.14, 1.72, -1.2
    tube(b, [(SX0 + 0.05, by - 0.012, bz), (bx, by - 0.012, bz)], 0.01, 8, "iron")
    tube(b, [(SX0 + 0.05, by - 0.13, bz), (bx - 0.02, by - 0.015, bz)], 0.006, 6, "iron")
    lathe(b, (bx, by - 0.01, bz), [(0.012, 0), (0.045, 0.012), (0.046, 0.018), (0.012, 0.014)], 14, "iron", cap0=True)
    T.candle(b, bx, by + 0.003, bz, 0.1, 0.015, None)
    # small shelf of bottles on the west wall, south of the arch
    for yy in (1.45, 1.85):
        T.shelf(b, (SX0 + 0.02, yy, 1.32), (SX0 + 0.02, yy, 2.05), (1, 0, 0), 0.17)
        z = 1.4
        while z < 2.0:
            if yy < 1.6:
                jar(b, SX0 + 0.11, yy + 0.018, z, 0.055, b.rng.uniform(0.11, 0.17))
                z += 0.15
            else:
                bottle(b, SX0 + 0.11, yy + 0.018, z, b.rng.uniform(0.9, 1.15), label=True)
                z += 0.12


def hanging(b):
    """Poles on the tie beams, thick with drying herbs. All of it ends 2 m or more above the floor."""
    rail = 2.54
    for z in (-1.45, -0.72, 0.72, 1.45):
        tube(b, [(0.22, rail, z), (2.4, rail - 0.006, z), (4.98, rail, z)], 0.02, 9, "plank", tone=0.45)
        for x in (1.25, 3.62):
            hoop(b, (x, rail - 0.005, z), 0.03, 0.007, "straw", 10, axis=(1, 0, 0), sect=4, tone=0.3)
    k = 0
    for z in (-1.45, -0.72, 0.72, 1.45):
        x = 0.45 + 0.1 * (k % 3)
        while x < 4.6:
            if abs(x - 1.25) > 0.13 and abs(x - 3.62) > 0.13:
                k += 1
                if k % 11 == 5:
                    garlic_string(b, x, rail - 0.01, z, 5)
                else:
                    bunch(b, x, rail - 0.01, z, b.rng.uniform(0.2, 0.25), (k * 7) % 10, tie=0.025, spread=1.15)
            x += b.rng.uniform(0.24, 0.32)
    # against the faces of the tie beams
    for x in (1.25, 3.62):
        for i, z in enumerate((-1.85, -1.1, -0.35, 0.05, 0.42, 1.1, 1.85)):
            if x < 2 and abs(z) < 0.6:
                continue
            bunch(b, x + (0.11 if i % 2 else -0.11), 2.51, z, b.rng.uniform(0.2, 0.24), (i * 3 + int(x)) % 10, tie=0.02)
    mushroom_string(b, (1.3, 2.52, -0.66), (3.55, 2.52, -0.2), 30, 0.12)
    mushroom_string(b, (3.66, 2.52, -1.4), (4.85, 2.52, 0.1), 18, 0.1)
    # high up in the roof, more of them on a second pole
    tube(b, [(SX0, 3.3, -0.75), (SX1, 3.3, -0.75)], 0.022, 8, "plank", tone=0.4)
    x = 0.5
    while x < 4.8:
        bunch(b, x, 3.29, -0.75, b.rng.uniform(0.3, 0.45), b.rng.randrange(10), tie=0.06)
        x += 0.34


def build(b):
    tower_walls(b)
    arch(b)
    tower_floor(b)
    tower_ceiling(b)
    ladder(b)
    door(b)
    shop_walls(b)
    roof(b)
    shop_floor(b)
    hearth(b)
    bench(b)
    bench_tools(b)
    tower_things(b)
    counter(b)
    shelves(b)
    customers(b)
    hanging(b)
    litter(b)


# ---------------------------------------------------------------- out


def looks(faces):
    """What the materials alone do not say: tarnish on what is painted brass, light through dry leaves, and glass."""
    u0, u1 = (BRASS[0] - 1) / 2048, (BRASS[2] + 1) / 2048
    v0, v1 = 1 - (BRASS[3] + 1) / 2048, 1 - (BRASS[1] - 1) / 2048

    def one(f):
        if f[4] == "food":
            # dried leaves are thin and let the light through: the shade must not turn them black
            return (f[0], f[1], f[2], [(max(c[0], 0.78), *c[1:]) for c in f[3]], *f[4:])
        if f[4].startswith("glass_"):
            what = f[4][6:]
            c = (*BREWS[what[3:]], 0.93) if what.startswith("in_") else (*TINTS[what][0], TINTS[what][1])
            return (f[0], f[1], f[2], [c] * len(f[0]), "glass", *f[5:])
        if f[4] != "painted" or not all(u0 <= u <= u1 and v0 <= v <= v1 for u, v in f[1]):
            return f
        cols = [(max(0.38, c[0] ** 2 * (1.0 - 0.45 * max(0.0, noise.noise(p * 38.0)))), c[1], 0.66 + 0.22 * noise.noise(p * 17.0), c[3])
                for p, c in zip(f[0], f[3])]
        return (f[0], f[1], f[2], cols, *f[4:])

    return [one(f) for f in faces]


def write_places():
    r3 = lambda p: [round(v, 3) for v in p]
    data = dict(
        note="Kit coordinates (glTF): x right, y up, +z to the front door. yaw_deg: about +y, 0 faces +z, 90 faces +x.",
        floor_y=FY, floor_y_at_door=FY,
        door=dict(centre_x=-2.19, width=0.98, sill_y=FY, leaf_face_z=LEAF_Z, ring=r3(RING), ring_facing=[0, 0, -1], hinges="west"),
        fire=r3(FIRE), fire_note="middle of the ash bed; no flames are modelled",
        cauldron=[HEARTH_X, 0.93, FIRE[2]],
        flames=T.FLAMES,
        seats=[dict(name="shop_bench", where="shop", pos=[1.4, FY, 1.9], facing=[0, 0, -1], yaw_deg=180),
               dict(name="bench_stool", where="tower", pos=[-3.3, FY, 1.02], facing=[0, 0, -1], yaw_deg=180)],
        keeper=dict(pos=r3(KEEPER), facing=[-1, 0, 0], yaw_deg=-90),
        mortar=r3(MORTAR),
        bench=dict(pos=[-3.35, FY, 0.0], facing=[-1, 0, 0], yaw_deg=-90, top_y=round(BENCH_TOP, 3)),
        brew=BREW,
        glows=[[BREW["fire"][0], BREW["fire"][1] + 0.055, BREW["fire"][2]]],
        counter_top_y=round(CTOP, 3),
        windows=T.EXTRA.get("windows", []), loose=F.LOOSE,
    )
    PLACES.write_text(json.dumps(data, indent=1))


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    T.export("herb_shop", build, "--noao" in sys.argv, by=looks)
    write_places()


if __name__ == "__main__":
    main()
