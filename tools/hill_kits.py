"""What the walled town is built of: its walls and gates, the long houses round the market, the houses along the lanes, and the
first plain shapes of the keep. Where they stand is in hill.py. From the repo root:

    python3 /home/claude/work/hh/bl.py - tools/hill_kits.py [kit ...]     (walls, houses, market, keep: whole groups)
"""

import math
import random
import sys

sys.path.insert(0, "tools")
import hill  # noqa: E402
from houses import Door, Win, footing, frame, gable_timbers, openings, rect  # noqa: E402
from timber import UP, V, build_kit, gable_roof, noise  # noqa: E402

TAU = math.tau
PIECE = hill.PIECE
THICK = 1.0  # half of it
WALK = 6.4  # the way along the top
BREAST = 7.45  # the parapet between the merlons
MERLON = 8.45
DEEP = -4.0  # how far the footings go down: the ground falls away outside

# --- shapes --------------------------------------------------------------------------------


def look(b, pts, mat, want, **k):
    """A face turned to look along `want`."""
    pts = [V(p) for p in pts]
    n = V((0, 0, 0))
    for i in range(len(pts)):
        a, c = pts[i], pts[(i + 1) % len(pts)]
        n += V(((a.y - c.y) * (a.z + c.z), (a.z - c.z) * (a.x + c.x), (a.x - c.x) * (a.y + c.y)))
    if n.dot(V(want)) < 0:
        pts = pts[::-1]
        for key in ("grime", "tone", "moss", "uv"):
            if isinstance(k.get(key), list):
                k[key] = k[key][::-1]
    b.face(pts, mat, **k)


def damp(p):
    """Stone is dark and mossy low down, and streaked under whatever sticks out."""
    low = max(0.0, min(1.0, (2.2 - p[1]) / 3.0))
    q = noise.noise(V(p) * 0.35)
    r = 1 - 0.30 * low - 0.22 * max(0.0, q) - 0.10 * max(0.0, noise.noise(V(p) * V((1.4, 0.15, 1.4)) if False else V((p[0] * 1.4, p[1] * 0.15, p[2] * 1.4))))
    g = 0.42 * low * max(0.0, noise.noise(V(p) * 0.8 + V((3, 1, 2))) + 0.5) + 0.12 * max(0.0, -q)
    return max(0.35, min(1.0, r)), min(0.6, g)


def sheet(b, at, us, ys, mat, want, tone=0.5, skip=None):
    """A field of quads: at(u, y) says where each corner is. `skip` tells which to leave out."""
    off = b.off()
    for u0, u1 in zip(us, us[1:]):
        for y0, y1 in zip(ys, ys[1:]):
            if skip and skip((u0 + u1) / 2, (y0 + y1) / 2):
                continue
            q = [at(u0, y0), at(u1, y0), at(u1, y1), at(u0, y1)]
            w = [damp(p) for p in q]
            look(b, q, mat, want(q) if callable(want) else want, grime=[r for r, _ in w], moss=[g for _, g in w], tone=tone, uvoff=off)


def stones(b, at, n, u0, u1, y0, y1, out, mat="ashlar"):
    """Single stones that stand out of a wall a little, so that its face is not flat."""
    if b.lod:
        return
    for _ in range(n):
        w, h = b.rng.uniform(0.28, 0.62), b.rng.uniform(0.18, 0.32)
        u, y = b.rng.uniform(u0, u1 - w), b.rng.uniform(y0, y1 - h)
        d = b.rng.uniform(0.02, 0.05)
        p = [at(u, y, 0.0), at(u + w, y, 0.0), at(u + w, y + h, 0.0), at(u, y + h, 0.0)]
        i = 0.03
        q = [at(u + i, y + i, d), at(u + w - i, y + i, d), at(u + w - i, y + h - i, d), at(u + i, y + h - i, d)]
        tone, off = b.tone(0.16), b.off()
        r, g = damp(p[0])
        look(b, q, mat, out, tone=tone, uvoff=off, grime=r, moss=g)
        for j in range(4):
            k = (j + 1) % 4
            mid = (V(p[j]) + V(p[k])) / 2 - (V(p[0]) + V(p[2])) / 2
            look(b, [p[j], p[k], q[k], q[j]], mat, mid + V(out) * 0.4, tone=tone - 0.06, uvoff=off, grime=r * 0.8, moss=g)


def arch(half, spring, n):
    """Points along a round arch from left to right."""
    return [(-half * math.cos(math.pi * i / n), spring + half * math.sin(math.pi * i / n)) for i in range(n + 1)]


def arched(b, x0, x1, y0, y1, z, side, half, spring, mat, cx=0.0, tone=0.5, ring=None):
    """An upright face at z with a round-headed opening in it, looking along +Z (side 1) or -Z."""
    n = (10, 6, 4)[b.lod]
    want = (0, 0, side)
    c = arch(half, spring, n)
    lit = lambda q: dict(grime=[damp(p)[0] for p in q], moss=[damp(p)[1] for p in q])
    off = b.off()
    for a, e in ((x0, cx - half), (cx + half, x1)):
        if e - a > 1e-4:
            q = [(a, y0, z), (e, y0, z), (e, spring, z), (a, spring, z)]
            look(b, q, mat, want, tone=tone, uvoff=off, **lit(q))
            q = [(a, spring, z), (e, spring, z), (e, y1, z), (a, y1, z)]
            look(b, q, mat, want, tone=tone, uvoff=off, **lit(q))
    for (ax, ay), (bx, by) in zip(c, c[1:]):
        q = [(cx + ax, ay, z), (cx + bx, by, z), (cx + bx, y1, z), (cx + ax, y1, z)]
        look(b, q, mat, want, tone=tone, uvoff=off, **lit(q))
    if ring and b.lod < 2:
        # Dressed stones round it, alternating a little.
        wide, proud = ring
        jambs = [(-half, y0 + (spring - y0) * i / 4) for i in range(4)] + c + [(half, spring - (spring - y0) * (i + 1) / 4) for i in range(4)]
        for i, (p, q) in enumerate(zip(jambs, jambs[1:])):
            grow = wide * (1.0 if b.lod or i % 2 else 1.22)
            o = []
            for px, py in (p, q):
                if py > spring + 1e-6:
                    a = math.atan2(py - spring, px)
                    o.append((px + math.cos(a) * grow, py + math.sin(a) * grow))
                else:
                    o.append((px + math.copysign(grow, px), py))
            zz = z + side * proud
            f = [(cx + p[0], p[1], zz), (cx + q[0], q[1], zz), (cx + o[1][0], o[1][1], zz), (cx + o[0][0], o[0][1], zz)]
            t = b.tone(0.1, 0.56)
            look(b, f, "ashlar", want, tone=t, grime=0.95)
            if b.lod == 0:
                away = ((o[0][0] + o[1][0]) - (p[0] + q[0]), (o[0][1] + o[1][1]) - (p[1] + q[1]), 0)
                look(b, [f[3], f[2], (f[2][0], f[2][1], z), (f[3][0], f[3][1], z)], "ashlar", away, tone=t - 0.08, grime=0.8)
                look(b, [f[0], f[1], (f[1][0], f[1][1], z), (f[0][0], f[0][1], z)], "ashlar", (-away[0], -away[1], 0), tone=t - 0.08, grime=0.8)


def tunnel(b, half, spring, y0, z0, z1, mat, cx=0.0, floor=True):
    """The inside of a passage under such an arch."""
    n = (10, 6, 4)[b.lod]
    c = [(-half, y0)] + arch(half, spring, n) + [(half, y0)]
    off = b.off()
    for (ax, ay), (bx, by) in zip(c, c[1:]):
        m = ((ax + bx) / 2, (ay + by) / 2 - spring)
        look(b, [(cx + ax, ay, z0), (cx + bx, by, z0), (cx + bx, by, z1), (cx + ax, ay, z1)], mat, (-m[0], -max(m[1], 0), 0), grime=0.62, tone=0.45, uvoff=off)
    if floor:
        look(b, [(cx - half, y0 + 0.02, z0), (cx + half, y0 + 0.02, z0), (cx + half, y0 + 0.02, z1), (cx - half, y0 + 0.02, z1)], "ashlar", (0, 1, 0), grime=0.6, tone=0.35)


def merlons(b, spots, z0, z1, wide, y0=BREAST, y1=MERLON, broken=()):
    """The teeth along the top, each with a coping, on a straight stretch along X."""
    for i, x in enumerate(spots):
        top = y1 - (0.42 if i in broken else 0.0)
        r = b.tone(0.08, 0.5)
        b.box((x - wide / 2, y0, z0), (x + wide / 2, top, z1), "rubble", skip=("-y",) if b.lod else ("-y",), tone=r, grime=0.92)
        if b.lod < 2 and i not in broken:
            b.box((x - wide / 2 - 0.05, top, z0 - 0.06), (x + wide / 2 + 0.05, top + 0.12, z1 + 0.06), "ashlar", tone=b.tone(0.1, 0.58), moss=0.12, grime=0.9)
        if b.lod == 0 and i not in broken:
            for z, s in ((z1 + 0.004, 1), (z0 - 0.004, -1)):
                look(b, [(x - 0.055, y0 + 0.12, z), (x + 0.055, y0 + 0.12, z), (x + 0.055, y0 + 0.72, z), (x - 0.055, y0 + 0.72, z)], "coal", (0, 0, s), grime=0.4, tone=0.1)


# --- the walls -----------------------------------------------------------------------------


def wall_piece(b, second=False, door=False):
    b.foot = False
    h = PIECE / 2
    T = THICK
    us = [-h + 2 * h * i / (4, 2, 1)[b.lod] for i in range((4, 2, 1)[b.lod] + 1)]
    lean = lambda y: 0.5 * max(0.0, 1.6 - y) / 5.6  # it is thicker at the foot
    outer = lambda u, y, d=0.0: (u, y, T + lean(y) + d)
    inner = lambda u, y, d=0.0: (u, y, -T - d)
    ys = [DEEP, 1.6, 4.0, WALK, BREAST] if b.lod == 0 else [DEEP, 1.6, BREAST]
    if door:
        half, spring, y0 = 0.85, 1.75, 0.0
        look(b, [outer(-h, DEEP), outer(h, DEEP), outer(h, y0), outer(-h, y0)], "rubble", (0, 0, 1), grime=0.6, moss=0.3)
        z = T + lean(0) - 0.02
        arched(b, -h, h, y0, BREAST, z, 1, half, spring, "rubble", ring=(0.30, 0.06))
        arched(b, -h, h, DEEP + 3.6, WALK, -T, -1, half, spring, "rubble", ring=(0.26, 0.05))
        tunnel(b, half, spring, y0, -T, z, "rubble")
        # Its door stands open against the side of the way in.
        if b.lod < 2:
            b.box((-h * 0 - half + 0.03, y0 + 0.04, -T - 1.55), (-half + 0.10, spring + half - 0.08, -T - 0.02), "boards", tone=0.42)
            for y in (0.45, 1.9):
                b.box((-half + 0.10, y, -T - 1.45), (-half + 0.115, y + 0.07, -T - 0.05), "iron", tone=0.4)
    else:
        sheet(b, outer, us, ys, "rubble", (0, 0, 1))
        sheet(b, inner, us, [DEEP + 1.0, 1.6, 4.0, WALK] if b.lod == 0 else [DEEP + 1.0, WALK], "rubble", (0, 0, -1), tone=0.47)
        stones(b, outer, 16, -h, h, -0.6, 6.0, (0, 0, 1))
        stones(b, inner, 9, -h, h, 0.1, 5.8, (0, 0, -1))
    # A course that throws the rain off, and holes where the scaffold stood.
    if b.lod < 2:
        b.box((-h, WALK - 0.16, T), (h, WALK + 0.02, T + 0.10), "ashlar", skip=("-z", "+x", "-x"), tone=0.56, grime=0.85, moss=0.1)
        b.box((-h, WALK - 0.02, -T - 0.12), (h, WALK + 0.10, -T + 0.34), "ashlar", skip=("+x", "-x"), tone=0.55, grime=0.85, moss=0.12)
    if b.lod == 0 and not door:
        for u, y in ((-1.5, 2.5), (1.5, 2.5), (-1.5, 4.7), (1.5, 4.7)):
            look(b, [outer(u - 0.08, y, 0.006), outer(u + 0.08, y, 0.006), outer(u + 0.08, y + 0.17, 0.006), outer(u - 0.08, y + 0.17, 0.006)], "coal", (0, 0, 1), grime=0.4, tone=0.1)
    look(b, [(-h, WALK, -T + 0.3), (h, WALK, -T + 0.3), (h, WALK, T - 0.55), (-h, WALK, T - 0.55)], "ashlar", (0, 1, 0), tone=0.42, grime=0.75, moss=0.15)
    look(b, [(-h, WALK, T - 0.55), (h, WALK, T - 0.55), (h, BREAST, T - 0.55), (-h, BREAST, T - 0.55)], "rubble", (0, 0, -1), tone=0.5, grime=0.85)
    look(b, [(-h, BREAST, T - 0.55), (h, BREAST, T - 0.55), (h, BREAST, T), (-h, BREAST, T)], "ashlar", (0, 1, 0), tone=0.55, moss=0.2)
    for x, s in ((-h, -1), (h, 1)) if b.lod < 2 else ():
        look(b, [(x, 0, -T), (x, 0, T), (x, WALK, T), (x, WALK, -T)], "rubble", (s, 0, 0), grime=0.6)
        look(b, [(x, WALK, T - 0.55), (x, WALK, T), (x, BREAST, T), (x, BREAST, T - 0.55)], "rubble", (s, 0, 0), grime=0.8)
    merlons(b, (-2.0, 0.0, 2.0), T - 0.55, T, 1.22, broken=(1,) if second else ())
    if door:
        b.col_box(-h, -0.85, DEEP, WALK, -T, T + 0.2)
        b.col_box(0.85, h, DEEP, WALK, -T, T + 0.2)
        b.col_box(-0.85, 0.85, 2.5, WALK, -T, T + 0.2)
        b.col_box(-0.85, 0.85, DEEP, 0.02, -T, T + 0.2)
    else:
        b.col_box(-h, h, DEEP, WALK, -T, T)
    b.col_box(-h, h, WALK, BREAST + 0.6, T - 0.55, T)


def drum(b, cx, cz, r, ys, mat, n, a0=0.0, a1=TAU, tone=0.5, want=1):
    """A round wall: ys are (height, how much wider)."""
    full = a1 - a0 > TAU - 1e-6
    off, t = b.off(), 2.2
    for i in range(n):
        p, q = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        for (y0, d0), (y1, d1) in zip(ys, ys[1:]):
            pts = [(cx + math.sin(p) * (r + d0), y0, cz + math.cos(p) * (r + d0)), (cx + math.sin(q) * (r + d0), y0, cz + math.cos(q) * (r + d0)),
                   (cx + math.sin(q) * (r + d1), y1, cz + math.cos(q) * (r + d1)), (cx + math.sin(p) * (r + d1), y1, cz + math.cos(p) * (r + d1))]
            m = (math.sin((p + q) / 2) * want, 0, math.cos((p + q) / 2) * want)
            w = [damp(v) for v in pts]
            uv = [(a * r / t + off[0], y / t + off[1]) for a, y in ((p, y0), (q, y0), (q, y1), (p, y1))]
            look(b, pts, mat, m, tone=tone, grime=[k for k, _ in w], moss=[g for _, g in w], uv=uv)
    return full


def disc(b, cx, cz, r, y, mat, n, want=1, inner=0.0, **k):
    ring = [(cx + math.sin(TAU * i / n) * r, y, cz + math.cos(TAU * i / n) * r) for i in range(n)]
    if not inner:
        look(b, ring, mat, (0, want, 0), **k)
        return
    for i in range(n):
        a, c = TAU * i / n, TAU * (i + 1) / n
        look(b, [(cx + math.sin(a) * r, y, cz + math.cos(a) * r), (cx + math.sin(c) * r, y, cz + math.cos(c) * r), (cx + math.sin(c) * inner, y, cz + math.cos(c) * inner), (cx + math.sin(a) * inner, y, cz + math.cos(a) * inner)],
             mat, (0, want, 0), **k)


def crown(b, cx, cz, r, floor, n, teeth):
    """The top of an open tower: it stands out on corbels, and has teeth all round."""
    o = 0.36
    if b.lod < 2:
        for i in range(n if b.lod == 0 else n // 2):
            a = TAU * (i + 0.5) / (n if b.lod == 0 else n // 2)
            with b.at(cx, 0, cz, math.degrees(a)):
                b.box((-0.16, floor - 0.62, r - 0.1), (0.16, floor - 0.30, r + 0.20), "ashlar", skip=("-z", "+y"), tone=b.tone(0.1), grime=0.75)
                b.box((-0.16, floor - 0.30, r - 0.1), (0.16, floor + 0.0, r + o), "ashlar", skip=("-z", "+y"), tone=b.tone(0.1), grime=0.8)
    disc(b, cx, cz, r + o, floor, "ashlar", n, -1, r - 0.05, grime=0.5)
    drum(b, cx, cz, r, [(floor, o), (floor + 1.1, o)], "rubble", n)
    drum(b, cx, cz, r, [(floor + 0.05, o - 0.5), (floor + 1.1, o - 0.5)], "rubble", n, want=-1)
    disc(b, cx, cz, r + o, floor + 1.1, "ashlar", n, 1, r + o - 0.5, tone=0.55, moss=0.15)
    disc(b, cx, cz, r + o - 0.45, floor + 0.05, "ashlar", n, 1, tone=0.4, grime=0.75)
    for i in range(teeth):
        a = TAU * (i + 0.5) / teeth
        w = TAU / teeth * 0.30 * (r + o)
        with b.at(cx, 0, cz, math.degrees(a)):
            b.box((-w, floor + 1.1, r + o - 0.5), (w, floor + 2.05, r + o - 0.02), "rubble", skip=("-y",), tone=b.tone(0.08), grime=0.92)
            if b.lod < 2:
                b.box((-w - 0.05, floor + 2.05, r + o - 0.56), (w + 0.05, floor + 2.17, r + o + 0.04), "ashlar", tone=0.58, grime=0.9, moss=0.1)


def cone(b, cx, cz, r, y0, y1, mat, n):
    """A steep round roof with a kick at the eaves."""
    rows = [(r + 0.75, y0 - 0.55), (r + 0.25, y0 + 0.35), (r * 0.62, y0 + (y1 - y0) * 0.42), (r * 0.27, y0 + (y1 - y0) * 0.75), (0.04, y1)]
    if b.lod:
        rows = [rows[0], rows[1], rows[-1]]
    off, t = b.off(), 2.0
    length = 0.0
    g = b.group()
    for (r0, h0), (r1, h1) in zip(rows, rows[1:]):
        step = math.hypot(r1 - r0, h1 - h0)
        for i in range(n):
            a, c = TAU * i / n, TAU * (i + 1) / n
            pts = [(cx + math.sin(a) * r0, h0, cz + math.cos(a) * r0), (cx + math.sin(c) * r0, h0, cz + math.cos(c) * r0), (cx + math.sin(c) * r1, h1, cz + math.cos(c) * r1), (cx + math.sin(a) * r1, h1, cz + math.cos(a) * r1)]
            uv = [(a * r / t + off[0], length / t + off[1]), (c * r / t + off[0], length / t + off[1]), (c * r / t + off[0] - (c - a) * (1 - r1 / r0) * 0.0, (length + step) / t + off[1]), (a * r / t + off[0], (length + step) / t + off[1])]
            m = (a + c) / 2
            look(b, pts, mat, (math.sin(m), 0.5, math.cos(m)), uv=uv, tone=0.5, moss=0.1 + 0.2 * max(0.0, -math.cos(m)), group=g)
        length += step
    disc(b, cx, cz, r + 0.72, y0 - 0.56, "boards", n, -1, r - 0.1, grime=0.4)
    if b.lod < 2:
        b.cyl((cx, y1 - 0.2, cz), (cx, y1 + 1.1, cz), 0.05, 0.02, sides=5, mat="iron")


def slits(b, cx, cz, r, spots):
    """Arrow loops: where round the tower, and how high."""
    if b.lod == 2:
        return
    for a, y in spots:
        with b.at(cx, 0, cz, math.degrees(a)):
            if b.lod == 0:
                b.box((-0.24, y - 0.16, r - 0.06), (0.24, y + 1.26, r + 0.035), "ashlar", skip=("-z",), tone=b.tone(0.1, 0.57))
            look(b, [(-0.06, y, r + 0.04), (0.06, y, r + 0.04), (0.06, y + 1.1, r + 0.04), (-0.06, y + 1.1, r + 0.04)], "coal", (0, 0, 1), grime=0.35, tone=0.1)


def round_col(b, cx, cz, r, y0, y1):
    p = [(cx + math.sin(TAU * i / 8) * r, cz + math.cos(TAU * i / 8) * r) for i in range(8)]
    for i in range(1, 7):
        b.col_tri(p[0], p[i], p[i + 1], y0, y1)


def wall_tower(b):
    b.foot = False
    n = (20, 12, 8)[b.lod]
    r, floor = 3.7, 9.4
    drum(b, 0, 0, r, [(DEEP, 0.55), (1.6, 0.0), (5.6, 0.0), (floor, 0.0)] if b.lod == 0 else [(DEEP, 0.55), (1.6, 0.0), (floor, 0.0)], "rubble", n)
    stones(b, lambda u, y, d: (math.sin(u) * (r + d), y, math.cos(u) * (r + d)), 0, 0, TAU, 0, floor, (0, 0, 1))
    crown(b, 0, 0, r, floor, n, 9)
    slits(b, 0, 0, r, [(0.0, 3.0), (0.95, 5.4), (-0.95, 5.4)])
    round_col(b, 0, 0, r, DEEP, floor + 0.05)


def wall_turret(b):
    b.foot = False
    n = (20, 12, 8)[b.lod]
    r, top = 3.7, 10.6
    drum(b, 0, 0, r, [(DEEP, 0.55), (1.6, 0.0), (6.0, 0.0), (top, 0.0)] if b.lod == 0 else [(DEEP, 0.55), (1.6, 0.0), (top, 0.0)], "rubble", n)
    if b.lod < 2:
        drum(b, 0, 0, r, [(7.4, 0.02), (7.4, 0.10), (7.62, 0.10), (7.62, 0.02)], "ashlar", n, tone=0.56)
    cone(b, 0, 0, r, top, top + 7.6, "shingle", n)
    slits(b, 0, 0, r, [(0.0, 3.0), (0.95, 5.0), (-0.95, 5.0), (0.0, 8.4), (1.57, 8.4), (-1.57, 8.4), (3.14, 8.4)])
    round_col(b, 0, 0, r, DEEP, top)


def grille(b, half, spring, z, drop):
    """The bottom of a portcullis hanging in the arch."""
    if b.lod == 2:
        return
    crown_ = spring + half
    for i in range(9):
        x = -half + 0.16 + (2 * half - 0.32) * i / 8
        y1 = spring + math.sqrt(max(0.0, half**2 - x * x)) + 0.1
        b.box((x - 0.05, crown_ - drop, z - 0.05), (x + 0.05, y1, z + 0.05), "beam", skip=("+y",), tone=0.3)
        if b.lod == 0:
            b.box((x - 0.04, crown_ - drop - 0.16, z - 0.04), (x + 0.04, crown_ - drop, z + 0.04), "iron", tone=0.35)
    for y in (crown_ - drop + 0.12, crown_ - drop + 0.62):
        b.box((-half, y, z - 0.07), (half, y + 0.10, z + 0.07), "beam", skip=("+x", "-x"), tone=0.33)


def leaves(b, half, height, z, way):
    """A gate of two leaves, folded back inside."""
    if b.lod == 2:
        return
    for s in (-1, 1):
        x0, x1 = sorted((s * (half - 0.04), s * (half - 0.15)))
        z0, z1 = sorted((z, z + way * (half - 0.05)))
        b.box((x0, 0.06, z0), (x1, height, z1), "boards", tone=0.38)
        if b.lod == 0:
            xi = s * (half - 0.15)
            for y in (0.5, 1.5, 2.5):
                b.box((min(xi, xi - s * 0.02), y, z0 + 0.03), (max(xi, xi - s * 0.02), y + 0.09, z1 - 0.03), "iron", tone=0.42)


def gatehouse(b):
    """Two towers with a way in between them, a room above it, and steep roofs."""
    b.foot = False
    n = (22, 12, 8)[b.lod]
    X, Zt, r, top = 5.9, 0.9, 3.9, 11.6
    half, spring = 1.85, 2.75
    zf, zb, H = 2.6, -4.6, 10.2
    for s in (-1, 1):
        drum(b, s * X, Zt, r, [(DEEP, 0.6), (1.6, 0.0), (6.0, 0.0), (top, 0.0)] if b.lod == 0 else [(DEEP, 0.6), (1.6, 0.0), (top, 0.0)], "rubble", n)
        if b.lod < 2:
            for y in (4.9, 8.6):
                drum(b, s * X, Zt, r, [(y, 0.02), (y, 0.11), (y + 0.24, 0.11), (y + 0.24, 0.02)], "ashlar", n, tone=0.57)
        cone(b, s * X, Zt, r, top, top + 8.4, "tile", n)
        slits(b, s * X, Zt, r, [(0.0, 2.6), (s * 0.85, 2.6), (0.0, 6.2), (s * 0.85, 6.2), (0.0, 9.4), (s * 0.8, 9.4), (-s * 0.55, 9.4)])
        round_col(b, s * X, Zt, r, DEEP, top)
    x = 4.2
    # The front, a little behind the towers' faces, and the back.
    look(b, [(-x, DEEP, zf), (x, DEEP, zf), (x, 0, zf), (-x, 0, zf)], "rubble", (0, 0, 1), grime=0.6)
    arched(b, -x, x, 0, H, zf, 1, half, spring, "ashlar", ring=(0.42, 0.09), tone=0.5)
    arched(b, -x - 1.4, x + 1.4, -1.0, H, zb, -1, half, spring, "rubble", ring=(0.36, 0.07))
    tunnel(b, half, spring, 0, zb, zf, "rubble")
    for s in (-1, 1):
        look(b, [(s * (x + 1.4), -1, zb), (s * (x + 1.4), -1, zf), (s * (x + 1.4), H, zf), (s * (x + 1.4), H, zb)], "rubble", (s, 0, 0), grime=0.85)
    # A ledge on corbels over the arch, from which things can be dropped, with windows above it.
    if b.lod < 2:
        for i in range(5):
            u = -1.7 + 0.85 * i
            b.box((u - 0.15, 6.5, zf), (u + 0.15, 7.15, zf + 0.55), "ashlar", skip=("-z",), tone=b.tone(0.1), grime=0.8)
        b.box((-2.05, 7.15, zf), (2.05, 8.7, zf + 0.62), "ashlar", skip=("-z",), tone=0.54)
        for u in (-1.2, 0.0, 1.2):
            look(b, [(u - 0.07, 7.5, zf + 0.625), (u + 0.07, 7.5, zf + 0.625), (u + 0.07, 8.35, zf + 0.625), (u - 0.07, 8.35, zf + 0.625)], "coal", (0, 0, 1), grime=0.35, tone=0.1)
        w = b.wall((x + 1.4, zb), (-x - 1.4, zb))
        for u in (2.6, 5.6, 8.6):
            w.window(u, 6.7, 0.8, 1.1, lit=u == 5.6, kind="leaded", shutters=None)
    with b.at(0, 0, (zf + zb) / 2):
        gable_roof(b, 2 * x + 2.8, zf - zb, H, pitch=50, mat="tile", ends=(True, True))
    t = math.tan(math.radians(50))
    m, d = (zf + zb) / 2, (zf - zb) / 2
    for s in (-1, 1):
        look(b, [(s * (x + 1.4), H, zb), (s * (x + 1.4), H, zf), (s * (x + 1.4), H + d * t, m)], "rubble", (s, 0, 0), grime=0.85)
    grille(b, half, spring, zf - 0.9, 1.25)
    leaves(b, half, 3.3, zf - 1.5, -1)
    for s in (-1, 1):
        b.col_box(*sorted((s * half, s * (x + 1.4))), DEEP, H, zb, zf)
    b.col_box(-half, half, 4.2, H, zb, zf)


def keep_gate(b):
    """A square tower over the way into the keep."""
    b.foot = False
    x, zf, zb, floor = 4.1, 3.0, -3.4, 11.2
    half, spring = 1.6, 2.5
    look(b, [(-x, DEEP, zf), (x, DEEP, zf), (x, 0, zf), (-x, 0, zf)], "rubble", (0, 0, 1), grime=0.6)
    arched(b, -x, x, 0, floor, zf, 1, half, spring, "rubble", ring=(0.40, 0.08))
    arched(b, -x, x, -1, floor, zb, -1, half, spring, "rubble", ring=(0.32, 0.06))
    tunnel(b, half, spring, 0, zb, zf, "rubble")
    ys = [-1, 4, floor] if b.lod == 0 else [-1, floor]
    for s in (-1, 1):
        sheet(b, lambda u, y: (s * x, y, u), [zb, (zb + zf) / 2, zf] if b.lod == 0 else [zb, zf], ys, "rubble", (s, 0, 0))
    if b.lod < 2:
        for y in (5.6,):
            b.box((-x - 0.08, y, zb - 0.08), (x + 0.08, y + 0.22, zf + 0.08), "ashlar", tone=0.56)
        for q, (sx, sz) in enumerate(((-1, 1), (1, 1), (1, -1), (-1, -1))):
            z = zf if sz > 0 else zb
            k = 0.0
            while k < floor - 0.4:
                lx, lz = ((0.62, 0.34), (0.34, 0.62))[int(k / 0.42) % 2]
                b.box((min(sx * x + sx * 0.03, sx * (x - lx)), k, min(z + sz * 0.03, z - sz * lz)), (max(sx * x + sx * 0.03, sx * (x - lx)), k + 0.40, max(z + sz * 0.03, z - sz * lz)), "ashlar", tone=b.tone(0.12, 0.56))
                k += 0.42 if b.lod == 0 else 0.84
                if b.lod:
                    k += 0.42
    # The floor of the top and its teeth.
    o = 0.3
    b.box((-x - o, floor, zb - o), (x + o, floor + 1.0, zf + o), "rubble", skip=("+y",), tone=0.5, grime=0.9)
    look(b, [(-x, floor + 0.04, zb), (x, floor + 0.04, zb), (x, floor + 0.04, zf), (-x, floor + 0.04, zf)], "ashlar", (0, 1, 0), tone=0.4)
    for w0, w1, along in ((-x - o, x + o, "x"), (zb - o, zf + o, "z")):
        k = 5
        for i in range(k):
            m = w0 + (w1 - w0) * (i + 0.5) / k
            w = (w1 - w0) / k * 0.30
            for side in (-1, 1):
                if along == "x":
                    z = zf + o if side > 0 else zb - o
                    lo, hi = (m - w, floor + 1.0, min(z, z - side * 0.45)), (m + w, floor + 1.95, max(z, z - side * 0.45))
                else:
                    e = side * (x + o)
                    lo, hi = (min(e, e - side * 0.45), floor + 1.0, m - w), (max(e, e - side * 0.45), floor + 1.95, m + w)
                b.box(lo, hi, "rubble", skip=("-y",), tone=b.tone(0.08), grime=0.92)
                if b.lod < 2:
                    b.box((lo[0] - 0.05, hi[1], lo[2] - 0.05), (hi[0] + 0.05, hi[1] + 0.12, hi[2] + 0.05), "ashlar", tone=0.58, moss=0.1)
    w = b.wall((-x, zf), (x, zf))
    if b.lod < 2:
        for u in (2.4, 5.8):
            w.window(u, 7.0, 0.7, 1.15, lit=False, kind="leaded", shutters=None)
    grille(b, half, spring, zf - 0.8, 0.9)
    leaves(b, half, 3.0, zf - 1.3, -1)
    for s in (-1, 1):
        b.col_box(*sorted((s * half, s * x)), DEEP, floor + 1, zb, zf)
    b.col_box(-half, half, spring + half, floor + 1, zb, zf)


# --- houses --------------------------------------------------------------------------------


def town_house(w, d, storeys, gable, mat, seed):
    """One of a row: the ground floor plastered over stone, timber and lime above it, each floor a little further out over the lane."""
    def build(b):
        rnd = random.Random(seed)
        b.lean = b.sparse = True
        G, F = 2.75, 2.45
        lime = "lime" if rnd.random() < 0.7 else "daub"
        x, zb = w / 2, -d / 2
        out = 0.32
        zf = d / 2 - out * (storeys - 1)
        left = rnd.random() < 0.5
        u_door = 0.9 if left else w - 0.9
        shut = lambda: rnd.choice(["open", "open", "closed", "one"])
        # The ground floor.
        walls = rect(b, -x, x, zb, zf)
        door = Door(u_door, 1.0, 1.95, 0.12, -1 if left else 1)
        wide = w - 2.4
        us = [(2.0 if left else 0.6) + wide * (i + 0.5) / max(1, round(wide / 2.1)) for i in range(max(1, round(wide / 2.1)))]
        wins = [Win(u, 0.95, 0.8, 0.8, shut(), "leaded" if mat == "tile" else "parchment") for u in us]
        back = [Win(w * 0.35, 1.0, 0.65, 0.6, shut())]
        walls[0].panel(-1.2, G, lime, openings(wins, [door]), eaves=G)
        for q in wins:
            walls[0].window(q["u"], q["sill"], q["w"], q["h"], lit=rnd.random() < 0.45, kind=q["kind"], shutters=q["shutters"])
        walls[0].door(door["u"], door["w"], door["h"], door["y0"], hinge=door["hinge"])
        walls[1].panel(-1.2, G, lime, eaves=G)
        walls[3].panel(-1.2, G, lime, eaves=G)
        walls[2].panel(-1.2, G, "rubble", openings(back, []), eaves=G)
        for q in back:
            walls[2].window(q["u"], q["sill"], q["w"], q["h"], lit=rnd.random() < 0.3, shutters=q["shutters"])
        if b.lod < 2:
            footing(b, walls[:1], 0.42, ([door],))
        # And those above.
        for s in range(1, storeys):
            y0, y1 = G + F * (s - 1), G + F * s
            zs = zf + out * s
            b.face([(-x, y0, zs - out), (-x, y0, zs), (x, y0, zs), (x, y0, zs - out)][::-1], "boards", grime=0.45)
            if b.lod == 0:
                k = max(3, round(w / 0.75))
                for i in range(k):
                    e = -x + 0.14 + (w - 0.28) * i / (k - 1)
                    b.box((e - 0.07, y0 - 0.17, zs - out), (e + 0.07, y0, zs + 0.05), "beam", skip=("-z", "+y"), tone=b.tone(0.15))
            up = rect(b, -x, x, zb, zs)
            n = max(2, round(w / 1.75))
            posts = [w * i / n for i in range(n + 1)]
            posts[0], posts[-1] = 0.1, w - 0.1
            bays = [(p + q) / 2 for p, q in zip(posts, posts[1:])]
            ws = [Win(u, y0 + 0.85, 0.66, 0.78, shut(), "leaded" if mat == "tile" and s == 1 else "parchment") for i, u in enumerate(bays) if rnd.random() < 0.72 or i == 0]
            braces = [((posts[0] + 0.05, y0 + 0.2), (posts[0] + 0.62, y1 - 0.5))] if rnd.random() < 0.6 and not any(abs(q["u"] - bays[0]) < 0.1 for q in ws) else []
            frame(b, up[0], y0, y1, lime, posts, ws, braces=braces, mid=y0 + 0.72 if b.lod == 0 else None, eaves=False)
            k = max(2, round(d / 2.6))
            side = [up[1].L * i / k for i in range(k + 1)]
            side[0], side[-1] = 0.1, up[1].L - 0.1
            for q in (up[1], up[3]):
                q.panel(y0, y1, lime)
                if b.lod == 0:
                    q.rail(y0 + 0.08, 0, q.L, 0.15, d=0.04)
            frame(b, up[2], y0, y1, lime, posts[:: 2 if n > 2 else 1], [Win(w * 0.6, y0 + 0.85, 0.6, 0.65, shut())], eaves=False)
        H = G + F * (storeys - 1)
        zs = zf + out * (storeys - 1)
        depth, mid = zs - zb, (zs + zb) / 2
        pitch = {"tile": 52, "shingle": 50, "thatch": 50}[mat]
        if gable:
            with b.at(0, 0, mid, -90):
                roof = gable_roof(b, depth, w, H, pitch=pitch, mat=mat, over=0.28)
                ends = [(b.wall((depth / 2, w / 2), (depth / 2, -w / 2)), 1), (b.wall((-depth / 2, -w / 2), (-depth / 2, w / 2)), -1)]
                for q, e in ends:
                    front = e > 0
                    gable_timbers(b, q, roof, e, H, Win(w / 2, H + 0.7, 0.6, 0.7, shut()) if front else None, lime, posts=b.lod < 2)
        else:
            with b.at(0, 0, mid):
                roof = gable_roof(b, w, depth, H, pitch=pitch, mat=mat, verge=0.10)
                for q, e in ((b.wall((x, depth / 2), (x, -depth / 2)), 1), (b.wall((-x, -depth / 2), (-x, depth / 2)), -1)):
                    gable_timbers(b, q, roof, e, H, None, lime, posts=False)
        top = H + (w if gable else depth) / 2 * math.tan(math.radians(pitch))
        chimney_(b, x * 0.55 * (1 if left else -1), mid - depth * 0.22, H - 0.5, top + 0.7)
        b.col_box(-x, x, -1.2, G, zb, zf)
        b.col_box(-x, x, G, H + 1.5, zb, zs)
    return build


def chimney_(b, x, z, y0, y1):
    from timber import chimney

    chimney(b, x, z, y0, y1, 0.62, 0.55, "rubble")


def market_house(W, D, storeys, seed, belfry=False):
    """A long house on the market: stone arches along its front with a covered way behind them, a shop under every other two,
    and two floors of homes over that."""
    def build(b):
        rnd = random.Random(seed)
        b.lean = b.sparse = True
        A, F, deep = 3.95, 2.85, 2.7  # how high the arcade is, a floor, and how deep the covered way
        x, zf, zb = W / 2, D / 2, -D / 2
        n = max(2, round(W / 4.1))
        bay = W / n
        half = bay / 2 - 0.42
        spring = A - 0.75 - half
        lime = "lime"
        # The arches.
        for z, s in ((zf, 1), (zf - 0.62, -1)):
            for i in range(n):
                c = -x + bay * (i + 0.5)
                arched(b, c - bay / 2, c + bay / 2, -1.2, A, z, s, half, spring, "ashlar" if s > 0 else "lime", cx=c, tone=0.55, ring=(0.24, 0.05) if s > 0 else None)
        for i in range(n):
            tunnel(b, half, spring, -1.2, zf - 0.62, zf, "ashlar", cx=-x + bay * (i + 0.5), floor=False)
        for s in (-1, 1):
            # One can walk in from the ends as well.
            q = b.wall((s * x, zf), (s * x, zb)) if s > 0 else b.wall((s * x, zb), (s * x, zf))
            a = 0.62 if s > 0 else D - deep
            e = deep if s > 0 else D - 0.62
            q.panel(-1.2, A, lime, u0=deep if s > 0 else 0, u1=D if s > 0 else D - deep, eaves=A)
            q.panel(2.9, A, "ashlar", u0=a, u1=e)
            q.panel(-1.2, A, "ashlar", u0=0 if s > 0 else D - 0.62, u1=0.62 if s > 0 else D)
        look(b, [(-x, A - 0.02, zf - deep), (x, A - 0.02, zf - deep), (x, A - 0.02, zf - 0.6), (-x, A - 0.02, zf - 0.6)], "boards", (0, -1, 0), grime=0.42)
        look(b, [(-x, 0.0, zf - deep), (x, 0.0, zf - deep), (x, 0.0, zf - 0.02), (-x, 0.0, zf - 0.02)], "ashlar", (0, 1, 0), grime=0.62, tone=0.4)
        if b.lod == 0:
            k = round(W / 1.15)
            for i in range(k):
                e = -x + 0.4 + (W - 0.8) * i / (k - 1)
                b.box((e - 0.09, A - 0.24, zf - deep), (e + 0.09, A - 0.03, zf - 0.6), "beam", skip=("+z", "-z", "+y"), tone=b.tone(0.14), grime=0.55)
        # The shops behind them.
        shop = b.wall((-x, zf - deep), (x, zf - deep))
        holes, wins, doors = [], [], []
        for i in range(n):
            c = bay * (i + 0.5)
            if i % 2 == 0:
                doors.append(Door(c - bay * 0.22, 1.1, 2.1, 0.02, -1, False))
                wins.append(Win(c + bay * 0.20, 0.95, 1.35, 1.15, None, "leaded"))
            else:
                wins.append(Win(c - bay * 0.12, 0.95, 1.7, 1.15, None, "leaded"))
        shop.panel(-0.2, A, lime, openings(wins, doors), tone=0.5, grime=0.9)
        for i, q in enumerate(wins):
            shop.window(q["u"], q["sill"], q["w"], q["h"], lit=rnd.random() < 0.6, kind="leaded", shutters=None)
            if b.lod < 2:
                # The shutter lets down to make a counter.
                u, wide = q["u"], q["w"] / 2 + 0.06
                p, r = shop.pt(u - wide, q["sill"] - 0.06, 0.05), shop.pt(u + wide, q["sill"] - 0.06, 0.05)
                b.box((p.x, p.y - 0.05, p.z), (r.x, r.y, p.z + 0.52), "plank", tone=0.45)
                for e in (p.x + 0.12, r.x - 0.12):
                    b.beam((e, p.y - 0.5, p.z + 0.0), (e, p.y - 0.04, p.z + 0.42), 0.05, 0.05, out=(1, 0, 0))
        for q in doors:
            shop.door(q["u"], q["w"], q["h"], q["y0"], hinge=q["hinge"], step=False)
        rear = b.wall((x, zb), (-x, zb))
        rw = [Win(W * (i + 0.5) / n, 1.2, 0.7, 0.7, rnd.choice(["open", "closed"])) for i in range(n)]
        rear.panel(-1.2, A, "rubble", openings(rw, []), eaves=A)
        for q in rw:
            rear.window(q["u"], q["sill"], q["w"], q["h"], lit=rnd.random() < 0.3, shutters=q["shutters"])
        if b.lod < 2:
            b.box((-x - 0.06, A, zf - 0.02), (x + 0.06, A + 0.2, zf + 0.10), "ashlar", skip=("-z",), tone=0.58)
        # The floors above.
        out = 0.0
        for s in range(1, storeys):
            y0, y1 = A + F * (s - 1), A + F * s
            zs = zf + (0.34 if s > 1 else 0.0)
            if s == 2:
                b.face([(-x, y0, zf), (-x, y0, zs), (x, y0, zs), (x, y0, zf)][::-1], "boards", grime=0.45)
                if b.lod == 0:
                    k = round(W / 0.9)
                    for i in range(k):
                        e = -x + 0.16 + (W - 0.32) * i / (k - 1)
                        b.box((e - 0.08, y0 - 0.2, zf), (e + 0.08, y0, zs + 0.05), "beam", skip=("-z", "+y"), tone=b.tone(0.15))
            up = rect(b, -x, x, zb, zs)
            k = n * 2
            posts = [W * i / k for i in range(k + 1)]
            posts[0], posts[-1] = 0.12, W - 0.12
            bays = [(p + q) / 2 for p, q in zip(posts, posts[1:])]
            ws = [Win(u, y0 + 0.9, 0.85, 1.05, rnd.choice(["open", "open", "one", None]) if s == 2 else None, "leaded") for i, u in enumerate(bays)]
            frame(b, up[0], y0, y1, lime, posts, ws, mid=y0 + 0.76 if b.lod == 0 else None, eaves=s == storeys - 1)
            for q in (up[1], up[3]):
                m = 4
                frame(b, q, y0, y1, lime, [0.1] + [q.L * i / m for i in range(1, m)] + [q.L - 0.1], [Win(q.L * 0.375, y0 + 0.95, 0.75, 0.9, "open")], eaves=False)
            frame(b, up[2], y0, y1, lime, posts[::2], [Win(W * (i + 0.5) / n + 0.6, y0 + 0.95, 0.7, 0.8, rnd.choice(["open", "closed", "one"])) for i in range(n)], eaves=False)
            out = zs - zf
        H = A + F * (storeys - 1)
        depth, mid = zf + out - zb, (zf + out + zb) / 2
        pitch = 52
        with b.at(0, 0, mid):
            roof = gable_roof(b, W, depth, H, pitch=pitch, mat="tile")
            for q, e in ((b.wall((x, depth / 2), (x, -depth / 2)), 1), (b.wall((-x, -depth / 2), (-x, depth / 2)), -1)):
                gable_timbers(b, q, roof, e, H, Win(depth / 2, H + 1.2, 0.8, 0.95, "open"), lime, posts=b.lod < 2)
        t = math.tan(math.radians(pitch))
        # Little gables along the roof.
        if b.lod < 2 or W > 16:
            for i in range(max(1, n // 2)):
                dormer_(b, -x + W * (i + 0.5) / max(1, n // 2), zf + out, H, t, rnd)
        top = H + depth / 2 * t
        for i in range(max(1, round(W / 10))):
            chimney_(b, -x + W * (i + 0.5) / max(1, round(W / 10)) + 1.3, mid - depth * 0.2, H, top + 0.8)
        if belfry:
            bell(b, -x + W * 0.5, mid, top)
        if b.lod == 0:
            b.col_box(-x, x, -1.2, A, zb, zf - deep)
            b.col_box(-x, x, A - 0.05, H + 2, zb, zf + out)
            b.col_box(-x, x, -1.2, 0.0, zf - deep, zf - 0.02)
            for i in range(n + 1):
                c = -x + bay * i
                b.col_box(max(-x, c - 0.42), min(x, c + 0.42), -1.2, A, zf - 0.62, zf)
    return build


def dormer_(b, x, zf, H, t, rnd):
    """A window in the roof with a gable of its own, standing on the front wall."""
    w, h = 1.7, 1.75
    y0 = H + 0.35
    z = zf - 0.55
    yt = y0 + h
    back = zf - (yt + w / 2 * 1.2 - H) / t - 0.3
    q = b.wall((x - w / 2, z), (x + w / 2, z))
    q.panel(y0 - 0.6, yt, "lime", openings([Win(w / 2, y0 + 0.45, 0.75, 0.95, None, "leaded")], []))
    q.window(w / 2, y0 + 0.45, 0.75, 0.95, lit=rnd.random() < 0.4, kind="leaded", shutters=None)
    for s in (-1, 1):
        look(b, [(x + s * w / 2, y0 - 0.6, z), (x + s * w / 2, yt, z), (x + s * w / 2, yt, zf - (yt - H) / t), (x + s * w / 2, y0 - 0.6, zf - (y0 - 0.6 - H) / t)], "boards", (s, 0, 0), grime=0.8)
    pk = yt + w / 2 * 1.2
    look(b, [(x - w / 2, yt, z), (x + w / 2, yt, z), (x, pk, z)], "lime", (0, 0, 1))
    o = 0.22
    for s in (-1, 1):
        e = (x + s * (w / 2 + o), yt - o * 1.2)
        look(b, [(e[0], e[1], z + 0.25), (e[0], e[1], zf - (e[1] - H) / t - 0.05), (x, pk, back), (x, pk, z + 0.25)], "tile", (s, 1, 0), tone=0.5)
        look(b, [(e[0], e[1] - 0.07, z + 0.25), (e[0], e[1] - 0.07, z - 0.1), (x, pk - 0.07, z - 0.1), (x, pk - 0.07, z + 0.25)], "boards", (-s, -1, 0), grime=0.6)
        if b.lod == 0:
            look(b, [(e[0], e[1] - 0.09, z + 0.255), (e[0], e[1] + 0.04, z + 0.255), (x, pk + 0.04, z + 0.255), (x, pk - 0.09, z + 0.255)], "beam", (0, 0, 1))


def bell(b, x, z, top):
    """The town hall has a little tower on its ridge."""
    r = 1.15
    y0, y1 = top - 1.6, top + 2.6
    b.box((x - r, y0, z - r), (x + r, top + 0.7, z + r), "boards", skip=("-y",), tone=0.42)
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.beam((x + sx * (r - 0.12), top + 0.7, z + sz * (r - 0.12)), (x + sx * (r - 0.12), y1, z + sz * (r - 0.12)), 0.2, 0.2)
    b.box((x - r, y1 - 0.2, z - r), (x + r, y1, z + r), "beam", tone=0.4)
    if b.lod < 2:
        b.cyl((x, y1 - 1.35, z), (x, y1 - 0.55, z), 0.42, 0.22, sides=10, mat="iron", caps=(False, True))
    p = [(x - r - 0.3, y1, z + r + 0.3), (x + r + 0.3, y1, z + r + 0.3), (x + r + 0.3, y1, z - r - 0.3), (x - r - 0.3, y1, z - r - 0.3)]
    for i in range(4):
        a, c = p[i], p[(i + 1) % 4]
        look(b, [a, c, (x, y1 + 4.2, z)], "shingle", ((a[0] + c[0]) / 2 - x, 0.4, (a[2] + c[2]) / 2 - z), tone=0.45)
    look(b, p, "boards", (0, -1, 0), grime=0.5)


# --- church and keep: their shapes, to be finished later -------------------------------------


def stone_block(b, W, D, H, wins=(), mat="rubble", low=-3.0):
    x, z = W / 2, D / 2
    ws = rect(b, -x, x, -z, z)
    for q, v in zip(ws, wins or ((), (), (), ())):
        q.panel(low, H, mat, openings(v, []), step=2.6)
        for o in v:
            q.window(o["u"], o["sill"], o["w"], o["h"], lit=o.get("lit", False), kind="leaded", shutters=None)
    if b.lod < 2:
        for sx in (-1, 1):
            for sz in (-1, 1):
                k, i = 0.0, 0
                step = 0.45 if b.lod == 0 else 0.9
                while k < H - 0.3:
                    lx, lz = ((0.7, 0.36), (0.36, 0.7))[i % 2]
                    b.box((min(sx * (x + 0.03), sx * (x - lx)), k, min(sz * (z + 0.03), sz * (z - lz))), (max(sx * (x + 0.03), sx * (x - lx)), min(H, k + step - 0.03), max(sz * (z + 0.03), sz * (z - lz))), "ashlar", tone=b.tone(0.12, 0.56))
                    k, i = k + step, i + 1
    return ws


def roofed(b, W, D, H, pitch, mat, infill="rubble"):
    roof = gable_roof(b, W, D, H, pitch=pitch, mat=mat)
    x, z = W / 2, D / 2
    for q, e in ((b.wall((x, z), (x, -z)), 1), (b.wall((-x, -z), (-x, z)), -1)):
        q.panel(H, roof.top_of_gable(e), infill, (), roof.gable_clips(end=e), step=2.6)
    return roof


def battlements(b, x, z, floor, every=1.9, o=0.35):
    """Teeth round a square top that stands out a little."""
    b.box((-x - o, floor - 0.35, -z - o), (x + o, floor + 1.0, z + o), "rubble", skip=("+y",), grime=0.9)
    look(b, [(-x, floor + 0.04, -z), (x, floor + 0.04, -z), (x, floor + 0.04, z), (-x, floor + 0.04, z)], "ashlar", (0, 1, 0), tone=0.4)
    for h, along in ((x + o, 0), (z + o, 1)):
        k = max(3, round(2 * h / every))
        for i in range(k):
            m, w = -h + 2 * h * (i + 0.5) / k, 2 * h / k * 0.30
            for s in (-1, 1):
                e = s * ((z if along == 0 else x) + o)
                a, c = sorted((e, e - s * 0.45))
                lo, hi = ((m - w, floor + 1.0, a), (m + w, floor + 1.95, c)) if along == 0 else ((a, floor + 1.0, m - w), (c, floor + 1.95, m + w))
                b.box(lo, hi, "rubble", skip=("-y",), tone=b.tone(0.08), grime=0.92)
                if b.lod < 2:
                    b.box((lo[0] - 0.05, hi[1], lo[2] - 0.05), (hi[0] + 0.05, hi[1] + 0.12, hi[2] + 0.05), "ashlar", tone=0.58)


def church_block(b):
    b.foot = False
    W, D = 9.0, 14.5
    lit = lambda us, sill, w, h: [dict(Win(u, sill, w, h, None, "leaded"), lit=i % 2 == 0) for i, u in enumerate(us)]
    with b.at(0, 0, 3.2, 90):
        stone_block(b, D, W, 6.6, (lit((2.6, 5.8, 9.0, 12.0), 2.0, 1.0, 3.0), (), lit((2.6, 5.8, 9.0, 12.0), 2.0, 1.0, 3.0), ()), "ashlar")
        roofed(b, D, W, 6.6, 58, "tile", "ashlar")
    with b.at(0, 0, -7.0):
        w = stone_block(b, 6.0, 6.0, 17.5, (lit((3.0,), 12.6, 1.1, 2.6), lit((3.0,), 12.6, 1.1, 2.6), lit((3.0,), 12.6, 1.1, 2.6), lit((3.0,), 12.6, 1.1, 2.6)))
        if b.lod < 2:
            for y in (6.0, 11.6, 17.3):
                b.box((-3.12, y, -3.12), (3.12, y + 0.22, 3.12), "ashlar", tone=0.57)
        p = [(-3.4, 17.5, 3.4), (3.4, 17.5, 3.4), (3.4, 17.5, -3.4), (-3.4, 17.5, -3.4)]
        o = [(math.sin(TAU * (i + 0.5) / 8) * 2.5, 19.6, math.cos(TAU * (i + 0.5) / 8) * 2.5) for i in range(8)]
        for i in range(8):
            look(b, [o[i], o[(i + 1) % 8], (0, 31.5, 0)], "shingle", (o[i][0] + o[(i + 1) % 8][0], 1, o[i][2] + o[(i + 1) % 8][2]), tone=0.42)
        for i, (a, c) in enumerate(zip(p, p[1:] + p[:1])):
            m = V(((a[0] + c[0]) / 2, 0, (a[2] + c[2]) / 2))
            near = sorted(o, key=lambda q: -(q[0] * m.x + q[2] * m.z))[:2]
            near.sort(key=lambda q: (V(q) - V(a)).length)
            look(b, [a, c, near[1], near[0]], "shingle", (m.x, 2, m.z), tone=0.42)
        for a in p:
            near = sorted(o, key=lambda q: (V(q) - V(a)).length)[:2]
            look(b, [a, near[0], near[1]], "shingle", (a[0], 3, a[2]), tone=0.42)
        look(b, p, "boards", (0, -1, 0), grime=0.4)
        if b.lod < 2:
            b.cyl((0, 31.2, 0), (0, 33.0, 0), 0.06, 0.04, sides=5, mat="iron")
            b.box((-0.45, 32.3, -0.04), (0.45, 32.4, 0.04), "iron")
    # The way in is in the south end.
    front = b.wall((-W / 2, 10.45), (W / 2, 10.45))
    b.box((-1.5, -0.4, 10.4), (1.5, 3.3, 10.9), "ashlar", skip=("-z",), tone=0.56)
    look(b, [(-0.85, 0.05, 10.91), (0.85, 0.05, 10.91), (0.85, 2.5, 10.91), (-0.85, 2.5, 10.91)], "boards", (0, 0, 1), tone=0.35)
    b.col_box(-4.5, 4.5, -3, 9, -4.05, 10.5)
    b.col_box(-3, 3, -3, 18, -10, -4)


def great_tower(b):
    b.foot = False
    W = 12.4
    v = lambda: [dict(Win(u, y, 0.8, 1.5, None, "leaded"), lit=k == 1) for k, (u, y) in enumerate(((3.6, 7.0), (8.6, 7.0), (3.6, 13.0), (8.6, 13.0)))]
    stone_block(b, W, W, 18.6, (v(), v()[:2], v()[2:], v()), low=-4)
    if b.lod < 2:
        for y in (5.6, 11.6):
            b.box((-W / 2 - 0.09, y, -W / 2 - 0.09), (W / 2 + 0.09, y + 0.25, W / 2 + 0.09), "ashlar", tone=0.57)
    battlements(b, W / 2, W / 2, 18.6)
    # A steep roof set back behind the teeth.
    with b.at(0, 0, 0):
        roofed(b, 9.4, 9.0, 19.6, 58, "tile", "lime")
    z = W / 2
    b.box((-1.5, -0.4, z - 0.02), (1.5, 3.2, z + 0.42), "ashlar", skip=("-z",), tone=0.56)
    look(b, [(-0.8, 0.05, z + 0.43), (0.8, 0.05, z + 0.43), (0.8, 2.4, z + 0.43), (-0.8, 2.4, z + 0.43)], "boards", (0, 0, 1), tone=0.33)
    b.col_box(-W / 2, W / 2, -4, 22, -W / 2, W / 2)


def great_hall(b):
    b.foot = False
    W, D, H = 23.0, 10.5, 7.4
    row = lambda: [dict(Win(u, 2.4, 1.2, 3.2, None, "leaded"), lit=True) for u in (8.0, 11.6, 15.2, 18.8)]
    stone_block(b, W, D, H, (row(), (), row(), ()), low=-4)
    roofed(b, W, D, H, 55, "tile")
    if b.lod < 2:
        for z, s in ((D / 2, 1), (-D / 2, -1)):
            for u in (-5.4, -1.8, 1.8, 5.4, 9.0):
                b.box((u - 0.4, -0.5, min(z, z + s * 0.9)), (u + 0.4, 4.4, max(z, z + s * 0.9)), "ashlar", tone=0.53)
                b.box((u - 0.36, 4.4, min(z, z + s * 0.5)), (u + 0.36, 6.4, max(z, z + s * 0.5)), "ashlar", tone=0.53)
    z = D / 2
    b.box((-9.3, -0.4, z - 0.02), (-6.3, 3.5, z + 0.5), "ashlar", skip=("-z",), tone=0.56)
    look(b, [(-8.6, 0.05, z + 0.51), (-7.0, 0.05, z + 0.51), (-7.0, 2.6, z + 0.51), (-8.6, 2.6, z + 0.51)], "boards", (0, 0, 1), tone=0.33)
    chimney_(b, 3.0, -2.2, H, H + 9.5)
    b.col_box(-W / 2, W / 2, -4, 13, -D / 2, D / 2)


def keep_stable(b):
    W, D, H = 16.0, 6.4, 3.3
    ws = rect(b, -W / 2, W / 2, -D / 2, D / 2)
    doors = [Door(u, 1.5, 2.3, 0.04, -1, False) for u in (2.6, 6.2, 9.8, 13.4)]
    frame(b, ws[0], 0.0, H, "boards", [0.1, 4.4, 8.0, 11.6, W - 0.1], (), doors, eaves=True)
    for q in ws[1:]:
        q.panel(-1.5, H, "rubble")
    ws[0].panel(-1.5, 0.02, "rubble")
    roofed(b, W, D, H, 46, "shingle", "boards")
    b.col_box(-W / 2, W / 2, -1.5, 5, -D / 2, D / 2)


def chapel(b):
    b.foot = False
    W, D, H = 10.5, 6.2, 5.2
    row = lambda: [dict(Win(u, 1.7, 0.8, 2.3, None, "leaded"), lit=True) for u in (5.0, 7.0, 9.0)]
    stone_block(b, W, D, H, (row(), (), row(), ()), "ashlar", low=-2)
    roofed(b, W, D, H, 58, "shingle", "ashlar")
    z = D / 2
    b.box((-4.2, -0.3, z - 0.02), (-1.8, 2.9, z + 0.35), "ashlar", skip=("-z",), tone=0.57)
    look(b, [(-3.6, 0.05, z + 0.36), (-2.4, 0.05, z + 0.36), (-2.4, 2.2, z + 0.36), (-3.6, 2.2, z + 0.36)], "boards", (0, 0, 1), tone=0.33)
    b.col_box(-W / 2, W / 2, -2, 8, -D / 2, D / 2)


def fountain(b):
    """Eight sides of dressed stone round the water, and a pillar with a bowl in the middle."""
    b.foot = False
    n, R, H = 8, 2.5, 0.78
    p = lambda r, y, i: (math.sin(TAU * (i + 0.5) / n) * r, y, math.cos(TAU * (i + 0.5) / n) * r)
    for i in range(n):
        m = TAU * (i + 1) / n
        out = (math.sin(m), 0, math.cos(m))
        inw = (-out[0], 0, -out[2])
        t = b.tone(0.08, 0.55)
        look(b, [p(R + 0.5, -0.6, i), p(R + 0.5, -0.6, i + 1), p(R + 0.5, 0.2, i + 1), p(R + 0.5, 0.2, i)], "ashlar", out, tone=t - 0.05, grime=0.75)
        look(b, [p(R + 0.5, 0.2, i), p(R + 0.5, 0.2, i + 1), p(R, 0.2, i + 1), p(R, 0.2, i)], "ashlar", (0, 1, 0), tone=t, grime=0.8)
        look(b, [p(R, 0.2, i), p(R, 0.2, i + 1), p(R, H, i + 1), p(R, H, i)], "ashlar", out, tone=t, grime=[0.7, 0.7, 0.95, 0.95], moss=[0.3, 0.3, 0.05, 0.05])
        look(b, [p(R + 0.07, H, i), p(R + 0.07, H, i + 1), p(R - 0.34, H, i + 1), p(R - 0.34, H, i)], "ashlar", (0, 1, 0), tone=t + 0.04)
        look(b, [p(R + 0.07, H - 0.13, i), p(R + 0.07, H - 0.13, i + 1), p(R + 0.07, H, i + 1), p(R + 0.07, H, i)], "ashlar", out, tone=t + 0.04)
        look(b, [p(R - 0.34, 0.0, i), p(R - 0.34, 0.0, i + 1), p(R - 0.34, H, i + 1), p(R - 0.34, H, i)], "ashlar", inw, tone=t - 0.08, grime=0.6, moss=0.35)
    k = (16, 10, 6)[b.lod]
    rows = [(0.55, 0.0), (0.55, 0.35), (0.34, 0.50), (0.25, 0.75), (0.23, 1.45), (0.34, 1.60), (0.95, 1.92), (1.02, 2.06), (0.93, 2.06), (0.45, 1.84)]
    if b.lod:
        rows = [rows[i] for i in (0, 2, 4, 7, 9)]
    g = b.group()
    for (r0, y0), (r1, y1) in zip(rows, rows[1:]):
        for i in range(k):
            a, c = TAU * i / k, TAU * (i + 1) / k
            up = r1 < r0 and y1 <= y0
            look(b, [(math.sin(a) * r0, y0, math.cos(a) * r0), (math.sin(c) * r0, y0, math.cos(c) * r0), (math.sin(c) * r1, y1, math.cos(c) * r1), (math.sin(a) * r1, y1, math.cos(a) * r1)], "ashlar",
                 (-math.sin((a + c) / 2) * 0.3, 1, -math.cos((a + c) / 2) * 0.3) if up else (math.sin((a + c) / 2), (r0 - r1) * 0.5, math.cos((a + c) / 2)), tone=0.57, grime=0.9, moss=0.08, group=g)
    if b.lod < 2:
        b.cyl((0, 1.8, 0), (0, 2.7, 0), 0.13, 0.09, sides=8, mat="ashlar")
        b.cyl((0, 2.7, 0), (0, 2.95, 0), 0.17, 0.02, sides=8, mat="ashlar")
    b.col_box(-2.35, 2.35, -0.6, H, -1.05, 1.05)
    b.col_box(-1.05, 1.05, -0.6, H, -2.35, 2.35)
    b.col_box(-1.8, 1.8, -0.6, H, -1.8, 1.8)
    b.col_box(-0.4, 0.4, H, 2.8, -0.4, 0.4)


KITS = {
    "walls": {"wall_a": wall_piece, "wall_b": lambda b: wall_piece(b, second=True), "wall_door": lambda b: wall_piece(b, door=True), "wall_tower": wall_tower, "wall_turret": wall_turret, "gatehouse": gatehouse, "keep_gate": keep_gate},
    "houses": {name: town_house(w, d, storeys, gable, mat, 100 + int(name[6:])) for name, _, w, d, _, storeys, gable, mat in hill.houses()},
    "market": {name: market_house(w, d, storeys, 300 + i, belfry=name == "market_e") for i, (name, _, w, d, _, storeys) in enumerate(hill.MARKET)},
    "keep": {"church_block": church_block, "great_tower": great_tower, "great_hall": great_hall, "keep_stable": keep_stable, "chapel": chapel, "fountain": fountain},
}

if __name__ == "__main__":
    for word in sys.argv[1:] or KITS:
        for name, make in KITS[word].items() if word in KITS else [(word, next(g[word] for g in KITS.values() if word in g))]:
            build_kit(name, make, amp=0.0 if word in ("walls", "keep") else 0.006)
