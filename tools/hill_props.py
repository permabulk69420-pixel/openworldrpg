"""What stands about in the walled town and before its gate, on top of what Brodek's props give: signs over the shops, the
gallows, the pillory, the bone house, and the dirt. Where it all stands is in hill.py. From the repo root:

    python3 /home/claude/work/hh/bl.py - tools/hill_props.py [kit ...]
"""

import math
import sys

sys.path.insert(0, "tools")
from hill_kits import TAU, arched, disc, drum, look, stones, tunnel  # noqa: E402
from timber import V, build_kit, gable_roof, slope  # noqa: E402

# --- signs ---------------------------------------------------------------------------------


def stroke(points, wide):
    """A line with a width, as four-cornered pieces."""
    out = []
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        l = math.hypot(bx - ax, by - ay) or 1
        nx, ny = -(by - ay) / l * wide / 2, (bx - ax) / l * wide / 2
        ex, ey = (bx - ax) / l * wide * 0.25, (by - ay) / l * wide * 0.25
        out.append([(ax + nx - ex, ay + ny - ey), (ax - nx - ex, ay - ny - ey), (bx - nx + ex, by - ny + ey), (bx + nx + ex, by + ny + ey)])
    return out


def round_(cx, cy, r, n=12, a0=0.0, a1=360.0, squash=1.0):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * squash * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def star(points, r0, r1):
    p = [((r0 if i % 2 == 0 else r1) * math.sin(math.pi * i / points), (r0 if i % 2 == 0 else r1) * math.cos(math.pi * i / points)) for i in range(2 * points)]
    return [[(0, 0), p[i], p[(i + 1) % len(p)]] for i in range(len(p))]


P, G, R, W = "pewter", "straw", "tile", "lime"
# What is on each: material and pieces, over a board two across and two high. Later ones lie on top.
SIGNS = {
    "inn": [(G, star(8, 0.86, 0.42))],
    "tavern": [(G, [[(-0.5, -0.7), (0.3, -0.7), (0.24, 0.42), (-0.44, 0.42)]] + stroke(round_(0.28, -0.12, 0.34, 8, -80, 80), 0.13)), (W, [[(-0.52, 0.36), (0.32, 0.36), (0.34, 0.58), (-0.02, 0.72), (-0.54, 0.6)]])],
    "armourer": [(P, stroke([(-0.7, 0.78), (0.7, -0.78)], 0.13) + stroke([(0.7, 0.78), (-0.7, -0.78)], 0.13)), (R, [[(-0.5, 0.6), (-0.5, -0.05), (0, -0.05), (0, 0.6)], [(0, 0.6), (0, -0.05), (0.5, -0.05), (0.5, 0.6)], [(-0.5, -0.05), (-0.34, -0.42), (0, -0.72), (0.34, -0.42), (0.5, -0.05)]]), (W, [[(-0.08, 0.6), (-0.08, -0.66), (0.08, -0.66), (0.08, 0.6)], [(-0.5, 0.26), (-0.5, 0.10), (0.5, 0.10), (0.5, 0.26)]])],
    "tailor": [(W, [[(-0.52, 0.86), (-0.60, 0.70), (0.04, -0.08), (0.12, 0.04)], [(0.52, 0.86), (0.60, 0.70), (-0.04, -0.08), (-0.12, 0.04)]] + stroke([(0.06, 0.0), (0.26, -0.3)], 0.12) + stroke([(-0.06, 0.0), (-0.26, -0.3)], 0.12) + stroke(round_(0.36, -0.54, 0.24, 10), 0.11) + stroke(round_(-0.36, -0.54, 0.24, 10), 0.11))],
    "general": [(G, stroke([(-0.72, 0.5), (0.72, 0.5)], 0.10) + stroke([(0, 0.78), (0, -0.7)], 0.10) + stroke([(-0.3, -0.7), (0.3, -0.7)], 0.12) + [round_(s * 0.62, -0.18, 0.28, 6, 180, 360) for s in (-1, 1)] + [q for s in (-1, 1) for q in stroke([(s * 0.62 - 0.26, -0.18), (s * 0.62, 0.5), (s * 0.62 + 0.26, -0.18)], 0.045)])],
    "butcher": [(W, [[(-0.78, 0.52), (-0.78, -0.12), (0.22, -0.12), (0.22, 0.52)]]), (R, stroke([(0.20, 0.38), (0.86, 0.38)], 0.17))],
    "baker": [(G, stroke([(-0.12, -0.62), (0.32, 0.02), (0.68, 0.30), (0.62, 0.58), (0.32, 0.62), (0.05, 0.30), (-0.05, 0.30), (-0.32, 0.62), (-0.62, 0.58), (-0.68, 0.30), (-0.32, 0.02), (0.12, -0.62)], 0.17) + stroke(round_(0, 0.02, 0.70, 10, 200, 340, 0.92), 0.17))],
    "potion": [(W, [[(-0.52, 0.12), (-0.34, -0.5), (0.34, -0.5), (0.52, 0.12)], [(-0.24, -0.48), (-0.40, -0.74), (0.40, -0.74), (0.24, -0.48)], [(-0.60, 0.26), (-0.60, 0.10), (0.60, 0.10), (0.60, 0.26)]] + stroke([(0.06, 0.24), (0.44, 0.84)], 0.17))],
    "bath": [(G, [[(-0.66, -0.02), (-0.54, -0.66), (0.54, -0.66), (0.66, -0.02)]]), (W, [q for x in (-0.34, 0.0, 0.34) for q in stroke([(x, 0.12), (x + 0.10, 0.32), (x - 0.06, 0.52), (x + 0.06, 0.76)], 0.09)])],
}


def sign(pieces):
    """An iron arm standing out from a wall (the wall is at z = 0, looking along +Z), and a board hanging from it."""
    def build(b):
        z, s, top = 0.70, 0.30, -0.10
        mid = top - 0.36
        if b.lod < 2:
            b.box((-0.02, -0.02, 0), (0.02, 0.02, 1.12), "iron", skip=("-z",), tone=0.4)
            b.beam((0, -0.62, 0.0), (0, -0.02, 0.60), 0.025, 0.025, out=(1, 0, 0), mat="iron", chamfer=0)
            b.box((-0.05, -0.68, 0), (0.05, 0.08, 0.02), "iron", skip=("-z",), tone=0.4)
            for e in (-0.24, 0.24):
                b.box((-0.008, top - 0.01, z + e - 0.012), (0.008, -0.01, z + e + 0.012), "iron", skip=("+y", "-y"), tone=0.4)
        b.box((-0.022, mid - 0.34, z - 0.36), (0.022, mid + 0.34, z + 0.36), "boards", tone=0.22, grime=0.62)
        if b.lod == 0:
            for lo, hi in (((mid - 0.36), (mid - 0.31)), ((mid + 0.31), (mid + 0.36))):
                b.box((-0.034, lo, z - 0.385), (0.034, hi, z + 0.385), "beam", tone=0.35)
            for e in (-1, 1):
                b.box((-0.034, mid - 0.31, z + e * 0.36 - 0.025), (0.034, mid + 0.31, z + e * 0.36 + 0.025), "beam", skip=("+y", "-y"), tone=0.35)
        if b.lod == 2:
            return
        for side in (-1, 1):
            for i, (mat, polys) in enumerate(pieces):
                x = side * (0.026 + 0.004 * i)
                for q in polys:
                    look(b, [(x, mid + py * s, z - side * px * s) for px, py in q], mat, (side, 0, 0), tone=0.62, grime=0.95)
    return build


# --- where people are punished ---------------------------------------------------------------


def rope(b, top, down, r=0.018):
    b.cyl(top, V(top) - V((0, down, 0)), r, sides=5, mat="linen", tone=0.35, grime=0.7, caps=(False, True))


def gallows(b):
    """Three stone pillars on a round stone base, with beams from one to the next, as towns had them on a hill by the road."""
    b.foot = False
    n = (18, 12, 8)[b.lod]
    R, H, top = 3.1, 1.15, 5.2
    drum(b, 0, 0, R, [(-1.2, 0.10), (0.0, 0.05), (H, 0.0)], "rubble", n)
    if b.lod < 2:
        drum(b, 0, 0, R, [(H - 0.14, 0.05), (H + 0.02, 0.05)], "ashlar", n, tone=0.55)
    disc(b, 0, 0, R + 0.05, H + 0.02, "ashlar", n, tone=0.42, moss=0.15, grime=0.8)
    spots = [(math.sin(TAU * i / 3) * 2.45, math.cos(TAU * i / 3) * 2.45) for i in range(3)]
    for i, (x, z) in enumerate(spots):
        with b.at(x, 0, z, math.degrees(TAU * i / 3)):
            b.box((-0.30, H - 0.1, -0.30), (0.30, top, 0.30), "rubble", skip=("-y",), tone=b.tone(0.1), grime=0.9)
            if b.lod < 2:
                b.box((-0.37, top, -0.37), (0.37, top + 0.14, 0.37), "ashlar", tone=0.56, moss=0.15)
                b.box((-0.36, H - 0.05, -0.36), (0.36, H + 0.2, 0.36), "ashlar", skip=("-y",), tone=0.5)
    for i in range(3):
        (ax, az), (bx, bz) = spots[i], spots[(i + 1) % 3]
        y = top - 0.24
        b.beam((ax, y, az), (bx, y, bz), 0.21, 0.21, tone=0.3)
        if b.lod < 2:
            # Iron hooks, and what is left of old ropes.
            for t, l in ((0.32, 0.5 + 0.35 * i), (0.68, 0.9 - 0.3 * i)):
                x, z = ax + (bx - ax) * t, az + (bz - az) * t
                b.box((x - 0.02, y - 0.24, z - 0.02), (x + 0.02, y - 0.1, z + 0.02), "iron", tone=0.4)
                if (i + (t > 0.5)) % 3:
                    rope(b, (x, y - 0.22, z), l)
    if b.lod < 2:
        # A ladder against one of the beams.
        (ax, az), (bx, bz) = spots[0], spots[1]
        m = V(((ax + bx) / 2, 0, (az + bz) / 2))
        out = m.normalized()
        side = V((out.z, 0, -out.x))
        foot, head = m * 0.10 + V((0, H - 0.1, 0)), m - out * 0.14 + V((0, top + 0.25, 0))
        for s in (-0.23, 0.23):
            b.beam(foot + side * s, head + side * s, 0.07, 0.05, out=tuple(out), tone=0.45)
        for i in range(1, 12 if b.lod == 0 else 5):
            p = foot.lerp(head, i / (12 if b.lod == 0 else 5))
            b.cyl(p - side * 0.24, p + side * 0.24, 0.02, sides=5, tone=0.45)
        # Steps up to it.
        for i in range(3):
            b.box((-0.7, -0.6, R - 0.25 + 0.34 * (2 - i)), (0.7, H * (i + 1) / 3.6, R + 0.12 + 0.34 * (2 - i)), "ashlar", skip=("-y", "-z"), tone=b.tone(0.1), moss=0.15)
    for i in range(8):
        a, c = TAU * i / 8, TAU * (i + 1) / 8
        b.col_tri((0, 0), (math.sin(a) * R, math.cos(a) * R), (math.sin(c) * R, math.cos(c) * R), -1, H)
    for x, z in spots:
        b.col_box(x - 0.32, x + 0.32, H, top, z - 0.32, z + 0.32)
    b.col_ramp(-0.7, 0.7, R + 1.1, -0.1, R - 0.05, H)


def pillory(b):
    """Two round steps, a post, and boards that shut round a neck and two wrists."""
    b.foot = False
    n = (14, 10, 6)[b.lod]
    for r, y0, y1 in ((1.55, -0.5, 0.26), (1.05, 0.26, 0.56)):
        drum(b, 0, 0, r, [(y0, 0.02), (y1, 0.0)], "ashlar", n)
        disc(b, 0, 0, r, y1, "ashlar", n, tone=0.5, grime=0.85)
    b.beam((0, 0.5, 0), (0, 3.0, 0), 0.26, 0.26, tone=0.35)
    if b.lod < 2:
        for y in (2.0, 2.85):
            b.box((-0.145, y, -0.145), (0.145, y + 0.05, 0.145), "iron", tone=0.4)
        look(b, [(-0.2, 3.0, 0.2), (0.2, 3.0, 0.2), (0, 3.3, 0)], "beam", (0, 1, 1))
        for s in (-1, 1):
            look(b, [(s * 0.2, 3.0, 0.2), (s * 0.2, 3.0, -0.2), (0, 3.3, 0)], "beam", (s, 1, 0))
        look(b, [(-0.2, 3.0, -0.2), (0.2, 3.0, -0.2), (0, 3.3, 0)], "beam", (0, 1, -1))
    z = 0.17
    b.box((-0.78, 1.72, z), (0.78, 1.98, z + 0.07), "plank", tone=0.36)
    b.box((-0.78, 1.99, z), (0.78, 2.25, z + 0.07), "plank", tone=0.44)
    if b.lod < 2:
        for x, r in ((0, 0.095), (-0.46, 0.052), (0.46, 0.052)):
            for zz, s in ((z + 0.074, 1), (z - 0.004, -1)):
                look(b, [(x + px, 1.985 + py, zz) for px, py in round_(0, 0, r, 10 if b.lod == 0 else 6)[:-1]], "coal", (0, 0, s), grime=0.4, tone=0.1)
        for x in (-0.80, 0.78):
            b.box((x, 1.9, z - 0.015), (x + 0.02, 2.07, z + 0.085), "iron", tone=0.4)
    b.col_box(-1.1, 1.1, -0.5, 0.26, -1.1, 1.1)
    b.col_box(-0.74, 0.74, 0.26, 0.56, -0.74, 0.74)
    b.col_box(-0.16, 0.16, 0.5, 3.1, -0.16, 0.16)
    b.col_box(-0.78, 0.78, 1.7, 2.26, 0.15, 0.26)


def gaol(b):
    """A barred door at the foot of the keep's tower with a barred hole to either side of it. The wall is at z = 0."""
    b.foot = False
    z = 0.30
    half, spring = 0.62, 1.55
    arched(b, -1.0, 1.0, -0.5, 2.65, z, 1, half, spring, "ashlar", ring=(0.2, 0.03) if b.lod == 0 else None)
    for s in (-1, 1):
        look(b, [(s, -0.5, 0), (s, -0.5, z), (s, 2.65, z), (s, 2.65, 0)], "ashlar", (s, 0, 0))
    look(b, [(-1, 2.65, 0), (1, 2.65, 0), (1, 2.65, z), (-1, 2.65, z)], "ashlar", (0, 1, 0))
    tunnel(b, half, spring, -0.5, 0.02, z, "ashlar", floor=False)
    look(b, [(-half, -0.5, 0.03), (half, -0.5, 0.03), (half, spring + half, 0.03), (-half, spring + half, 0.03)], "coal", (0, 0, 1), grime=0.3, tone=0.05)
    bars = 7 if b.lod == 0 else 4
    for i in range(bars if b.lod < 2 else 0):
        x = -half + 2 * half * (i + 0.5) / bars
        b.cyl((x, 0, 0.16), (x, spring + math.sqrt(half**2 - x * x), 0.16), 0.016, sides=5, mat="iron", caps=(False, False), tone=0.4)
    if b.lod < 2:
        for y in (0.35, 1.05, 1.6):
            b.box((-half, y, 0.13), (half, y + 0.06, 0.19), "iron", tone=0.42)
        b.box((0.30, 0.98, 0.18), (0.50, 1.20, 0.23), "iron", tone=0.5)
    for s in (-1, 1):
        x = s * 2.0
        look(b, [(x - 0.42, 0.25, 0.02), (x + 0.42, 0.25, 0.02), (x + 0.42, 0.72, 0.02), (x - 0.42, 0.72, 0.02)], "coal", (0, 0, 1), grime=0.3, tone=0.05)
        if b.lod < 2:
            for lo, hi in (((x - 0.56, 0.72), (x + 0.56, 0.90)), ((x - 0.56, 0.09), (x + 0.56, 0.25)), ((x - 0.56, 0.25), (x - 0.42, 0.72)), ((x + 0.42, 0.25), (x + 0.56, 0.72))):
                b.box((lo[0], lo[1], 0), (hi[0], hi[1], 0.10), "ashlar", skip=("-z",), tone=b.tone(0.08, 0.55))
            for i in range(5):
                b.box((x - 0.36 + 0.18 * i - 0.012, 0.25, 0.04), (x - 0.36 + 0.18 * i + 0.012, 0.72, 0.065), "iron", skip=("+y", "-y"), tone=0.4)
    b.col_box(-1.0, 1.0, -0.5, 2.65, 0.0, z)


# --- the dead ------------------------------------------------------------------------------


def skull(b, x, y, z, r, turn):
    """Seen from in front: a broad dome that narrows to the teeth, deep holes for the eyes and a smaller one for the nose."""
    n, m = (8, 6) if b.lod == 0 else (5, 3)
    g = b.group()
    t, dirt = b.tone(0.25, 0.6), b.rng.uniform(0.78, 1.0)

    def at(i, j):
        v = -1.05 + 2.02 * j / m
        a = math.pi * (i / n - 0.5) * 1.1
        across = math.sqrt(max(0.0, 1 - min(1.0, abs(v)) ** 2.4)) if v > -0.1 else 0.98 - 0.42 * ((-0.1 - v) / 0.95) ** 0.8
        return r * 0.80 * across * math.sin(a), r * v, r * (0.60 + 0.42 * across) * math.cos(a)

    with b.at(x, y, z, turn):
        for i in range(n):
            for j in range(m):
                q = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
                c = sum((V(p) for p in q), V((0, 0, 0)))
                k = [dirt * (0.62 if p[1] < -0.55 * r else 1.0) for p in q]
                look(b, q, "lime", c, tone=t, grime=k, group=g)
        if b.lod == 0:
            face = r * 1.03
            for s in (-1, 1):
                look(b, [(s * r * (0.35 + 0.25 * px), r * (-0.14 + 0.23 * py - 0.05 * px), face - 0.10 * r * px) for px, py in ((-0.85, 0.6), (0.1, 1.0), (1.0, 0.45), (0.95, -0.6), (0.1, -1.0), (-0.75, -0.7))], "coal", (0, 0, 1), grime=0.22, tone=0.05)
            look(b, [(-r * 0.12, -r * 0.60, face), (r * 0.12, -r * 0.60, face), (r * 0.05, -r * 0.34, face + 0.01 * r), (-r * 0.05, -r * 0.34, face + 0.01 * r)], "coal", (0, 0, 1), grime=0.25, tone=0.05)
            for k in range(4):
                u = -0.27 + 0.18 * k
                look(b, [(r * (u - 0.014), -r * 1.03, face * 0.99), (r * (u + 0.014), -r * 1.03, face * 0.99), (r * (u + 0.014), -r * 0.80, face), (r * (u - 0.014), -r * 0.80, face)], "coal", (0, 0, 1), grime=0.3, tone=0.05)


def bone_house(b):
    """Where the bones go when a grave is wanted again: a small stone house, open in front behind bars, stacked to the roof."""
    b.foot = False
    x, z, H = 2.3, 1.7, 2.6
    half, spring = 1.35, 1.10
    arched(b, -x, x, -0.8, H, z, 1, half, spring, "rubble", ring=(0.26, 0.05))
    tunnel(b, half, spring, 0.45, z - 0.45, z, "ashlar", floor=False)
    look(b, [(-half, 0.45, z + 0.001), (half, 0.45, z + 0.001), (half, -0.8, z + 0.001), (-half, -0.8, z + 0.001)], "rubble", (0, 0, 1), grime=0.7, moss=0.2)
    b.box((-half - 0.1, 0.40, z - 0.46), (half + 0.1, 0.52, z + 0.09), "ashlar", tone=0.57)
    for s in (-1, 1):
        look(b, [(s * x, -0.8, -z), (s * x, -0.8, z), (s * x, H, z), (s * x, H, -z)], "rubble", (s, 0, 0), grime=0.85, moss=0.15)
    look(b, [(-x, -0.8, -z), (x, -0.8, -z), (x, H, -z), (-x, H, -z)], "rubble", (0, 0, -1), grime=0.7, moss=0.25)
    roof = gable_roof(b, 2 * x, 2 * z, H, pitch=48, mat="shingle")
    for q, e in ((b.wall((x, z), (x, -z)), 1), (b.wall((-x, -z), (-x, z)), -1)):
        q.panel(H, roof.top_of_gable(e), "rubble", (), roof.gable_clips(end=e))
    look(b, [(-half, 0.45, z - 0.62), (half, 0.45, z - 0.62), (half, spring + half, z - 0.62), (-half, spring + half, z - 0.62)], "coal", (0, 0, 1), grime=0.4, tone=0.1)
    if b.lod < 2:
        r = 0.105 if b.lod == 0 else 0.21
        y, row = 0.52 + r * 1.02, 0
        while y < spring + half - r:
            w = half - r if y < spring else math.sqrt(max(0.0, half**2 - (y - spring) ** 2)) - r
            k = int(2 * w / (r * 1.75))
            for i in range(k + 1):
                skull(b, -w + 2 * w * i / max(1, k) + b.rng.uniform(-0.01, 0.01), y, z - 0.55 + b.rng.uniform(-0.02, 0.03), r, b.rng.uniform(-38, 38))
            if b.lod == 0 and row % 2 == 1:
                # A layer of long bones, seen from their ends, between two of skulls.
                y += r * 0.98
                for i in range(int(2 * w / 0.055)):
                    b.cyl((-w + 0.055 * i, y, z - 0.62), (-w + 0.055 * i, y + b.rng.uniform(-0.01, 0.01), z - 0.42 + b.rng.uniform(-0.03, 0.02)), 0.026, sides=5, mat="lime", tone=b.tone(0.2, 0.45), caps=(False, True), grime=b.rng.uniform(0.65, 0.95))
                y += 0.045 - r * 0.1
            y += r * 1.75
            row += 1
        for i in range(9 if b.lod == 0 else 5):
            k = 9 if b.lod == 0 else 5
            u = -half + 2 * half * (i + 0.5) / k
            b.cyl((u, 0.5, z - 0.2), (u, spring + math.sqrt(half**2 - u * u), z - 0.2), 0.015, sides=5, mat="iron", caps=(False, False), tone=0.4)
        b.box((-half, 1.25, z - 0.225), (half, 1.30, z - 0.175), "iron", tone=0.42)
    b.col_box(-x, x, -0.8, 3.4, -z, z)


def grave(b):
    """Earth heaped over someone not long ago, with a stick at his head."""
    b.foot = False
    n, m = ((8, 5), (5, 3), (3, 2))[b.lod]
    g = b.group()
    at = lambda i, j: (0.46 * math.cos(math.pi * j / m) * (0.55 + 0.45 * math.sin(math.pi * min(max(i / n, 0.02), 0.98)) ** 0.5), 0.34 * math.sin(math.pi * j / m) * math.sin(math.pi * i / n) ** 0.45 * (1 + 0.25 * math.sin(i * 2.3 + j)) - 0.05, -1.0 + 2.0 * i / n)
    for i in range(n):
        for j in range(m):
            q = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
            look(b, q, "daub", (math.cos(math.pi * (j + 0.5) / m), 1.0, 0), tone=0.1, grime=0.34, moss=0.25, group=g)
    if b.lod < 2:
        b.beam((0.02, -0.2, -1.12), (-0.03, 0.72, -1.15), 0.06, 0.05, tone=0.4)
        b.beam((-0.2, 0.50, -1.09), (0.19, 0.54, -1.09), 0.05, 0.035, tone=0.45)


# --- dirt ----------------------------------------------------------------------------------


def gutter(b):
    """A length of the open drain that runs down the middle of a street: stones on edge, and what has been emptied into it."""
    b.foot = False
    L = 1.22
    look(b, [(-0.24, 0.016, -L), (0.24, 0.016, -L), (0.24, 0.016, L), (-0.24, 0.016, L)], "leather", (0, 1, 0), tone=0.05, grime=0.24)
    if b.lod == 2:
        return
    k = 5 if b.lod == 0 else 2
    for s in (-1, 1):
        for i in range(k):
            z0, z1 = -L + 2 * L * i / k + 0.015, -L + 2 * L * (i + 1) / k - 0.015
            j = b.rng.uniform(-0.03, 0.03)
            lo, hi = sorted((s * (0.21 + j * 0.5), s * (0.42 + j)))
            b.box((lo, -0.12, z0), (hi, 0.05 + b.rng.uniform(-0.012, 0.018), z1), "ashlar", skip=("-y",), tone=b.tone(0.22, 0.42), grime=0.68, moss=0.12)
    if b.lod == 0:
        for _ in range(4):
            x, z, r = b.rng.uniform(-0.15, 0.15), b.rng.uniform(-L * 0.9, L * 0.9), b.rng.uniform(0.035, 0.08)
            b.lump((x, 0.02, z), r, b.rng.choice(["straw", "coal", "leather", "leather"]), tone=0.25, squash=(1.2, 0.35, 1.0), grime=0.5)


def privy(b):
    """The town's own: a roof against the wall and one long board with holes. The wall is at z = 0."""
    L, D = 2.5, 1.55
    b.foot = False
    for x in (-L + 0.08, 0.0, L - 0.08):
        b.beam((x, -0.4, D - 0.08), (x, 2.05, D - 0.08), 0.13, 0.13)
    b.beam((-L - 0.1, 2.08, D - 0.08), (L + 0.1, 2.08, D - 0.08), 0.12, 0.13)
    slope(b, [((-L - 0.2, 2.10, D + 0.22), (L + 0.2, 2.10, D + 0.22)), ((-L - 0.2, 2.62, 0.02), (L + 0.2, 2.62, 0.02))], "shingle", 0.07, moss=0.3)
    for s in (-1, 1):
        look(b, [(s * L, -0.4, 0), (s * L, -0.4, D - 0.1), (s * L, 2.1, D - 0.1), (s * L, 2.6, 0)], "boards", (s, 0, 0), tone=0.35, grime=0.7)
        look(b, [(s * (L - 0.04), -0.4, 0), (s * (L - 0.04), -0.4, D - 0.1), (s * (L - 0.04), 2.1, D - 0.1), (s * (L - 0.04), 2.6, 0)], "boards", (-s, 0, 0), tone=0.3, grime=0.55)
    b.box((-L + 0.04, -0.3, 0.02), (L - 0.04, 0.46, 0.60), "boards", skip=("-y", "-z", "+x", "-x", "+y"), tone=0.28, grime=0.5)
    b.box((-L + 0.04, 0.46, 0.02), (L - 0.04, 0.51, 0.66), "plank", skip=("-z", "+x", "-x"), tone=0.4, grime=0.72)
    look(b, [(-L, 0.02, 0.6), (L, 0.02, 0.6), (L, 0.02, D), (-L, 0.02, D)], "ashlar", (0, 1, 0), tone=0.25, grime=0.42)
    if b.lod < 2:
        for i in range(5):
            x = -L + 0.55 + (2 * L - 1.1) * i / 4
            look(b, [(x + px, 0.513, 0.34 + py) for px, py in round_(0, 0, 0.13, 10 if b.lod == 0 else 6, squash=1.15)[:-1]], "coal", (0, 1, 0), grime=0.3, tone=0.05)
            if b.lod == 0:
                look(b, [(x - 0.09, 0.44, 0.603), (x + 0.07, 0.45, 0.603), (x + 0.10, 0.08, 0.603), (x - 0.05, 0.02, 0.603)], "leather", (0, 0, 1), tone=0.1, grime=0.4)
        for i in range(6 if b.lod == 0 else 0):
            b.lump((b.rng.uniform(-L + 0.3, L - 0.3), 0.03, b.rng.uniform(0.75, 1.4)), b.rng.uniform(0.05, 0.10), b.rng.choice(["straw", "leather"]), tone=0.3, squash=(1.3, 0.3, 1.2), grime=0.55)
    b.col_box(-L, L, -0.4, 0.5, 0.0, 0.64)
    b.col_box(-L, -L + 0.08, -0.4, 2.3, 0.0, D)
    b.col_box(L - 0.08, L, -0.4, 2.3, 0.0, D)


def privy_out(b):
    """And what one sees of it from outside: holes at the foot of the wall, and what runs down from them. The wall is at z = 0."""
    b.foot = False
    for i in range(5):
        x = -1.9 + 0.95 * i
        if b.lod < 2:
            b.box((x - 0.24, 0.02, 0.0), (x + 0.24, 0.12, 0.24), "ashlar", skip=("-z",), tone=0.45, grime=0.7)
            look(b, [(x - 0.13, 0.13, 0.03), (x + 0.13, 0.13, 0.03), (x + 0.13, 0.46, 0.03), (x - 0.13, 0.46, 0.03)], "coal", (0, 0, 1), grime=0.3, tone=0.05)
        w, l = b.rng.uniform(0.13, 0.2), b.rng.uniform(1.7, 2.6)
        look(b, [(x - w, 0.0, 0.24), (x + w, 0.0, 0.24), (x + w * 1.6, -l, 0.10 + 0.105 * l), (x - w * 1.5, -l, 0.10 + 0.105 * l)], "leather", (0, 0.2, 1), tone=0.1, grime=0.42)


def tan_pit(b):
    """A pit lined with planks, full of bark, water and worse."""
    b.foot = False
    x, z = 0.95, 0.68
    look(b, [(-x, 0.10, -z), (x, 0.10, -z), (x, 0.10, z), (-x, 0.10, z)], "leather", (0, 1, 0), tone=0.15, grime=0.4)
    for s in (-1, 1):
        b.box((-x - 0.07, -0.3, s * z - 0.05), (x + 0.07, 0.24, s * z + 0.05), "boards", skip=("-y",), tone=b.tone(0.15, 0.4), grime=0.75)
        b.box((s * x - 0.05, -0.3, -z), (s * x + 0.05, 0.24, z), "boards", skip=("-y",), tone=b.tone(0.15, 0.4), grime=0.75)
    if b.lod < 2:
        b.cyl((-1.25, 0.29, -0.35), (1.2, 0.29, 0.22), 0.032, sides=6)
        look(b, [(-0.42, 0.33, -0.36), (0.25, 0.33, -0.20), (0.28, 0.12, 0.28), (-0.46, 0.12, 0.18)], "leather", (0, 1, 0.4), tone=0.6, grime=0.8)
    b.col_box(-x, x, -0.3, 0.24, -z, z)


# --- houses' own ---------------------------------------------------------------------------


def cellar_hatch(b):
    """Slanting doors over the steps down to a cellar. The house's wall is at z = 0."""
    b.foot = False
    w, d, h0, h1 = 0.95, 1.5, 0.95, 0.30
    for s in (-1, 1):
        a, c = sorted((s * w, s * (w + 0.24)))
        for x, n in ((a, -1), (c, 1)):
            look(b, [(x, -0.5, 0), (x, -0.5, d), (x, h1, d), (x, h0, 0)], "ashlar", (n, 0, 0), grime=0.8, moss=0.1)
        look(b, [(a, h1, d), (c, h1, d), (c, h0, 0), (a, h0, 0)], "ashlar", (0, 1, 0.4), tone=0.56)
        look(b, [(a, -0.5, d), (c, -0.5, d), (c, h1, d), (a, h1, d)], "ashlar", (0, 0, 1), tone=0.5, grime=0.8)
    look(b, [(-w, -0.5, d - 0.02), (w, -0.5, d - 0.02), (w, h1 - 0.03, d - 0.02), (-w, h1 - 0.03, d - 0.02)], "rubble", (0, 0, 1), grime=0.7)
    y = lambda z, up=0.0: h0 + (h1 - h0) * z / d - 0.02 + up
    for s in (-1, 1):
        look(b, [(s * 0.012, y(0), 0), (s * w, y(0), 0), (s * w, y(d), d), (s * 0.012, y(d), d)], "boards", (0, 1, 0.4), tone=b.tone(0.1, 0.34), grime=0.8)
        if b.lod < 2:
            for z in (0.28, 1.18):
                look(b, [(s * 0.10, y(z, 0.016), z), (s * w, y(z, 0.016), z), (s * w, y(z + 0.07, 0.016), z + 0.07), (s * 0.10, y(z + 0.07, 0.016), z + 0.07)], "iron", (0, 1, 0.4), tone=0.42)
    if b.lod == 0:
        for i in range(8):
            p, q = round_(-0.17, 0.75, 0.075, 8)[i : i + 2]
            b.cyl((p[0], y(p[1], 0.02), p[1]), (q[0], y(q[1], 0.02), q[1]), 0.011, sides=5, mat="iron", caps=(False, False), tone=0.45)
    b.col_ramp(-w - 0.24, w + 0.24, d, h1, 0.0, h0)


def tub(b):
    """A bath for two, with a cloth over its edge."""
    n = (18, 10, 6)[b.lod]
    r0, r1, h = 0.72, 0.82, 0.68
    rows = [(r0, 0.0), (r1, h)]
    drum(b, 0, 0, 0.0, [(0.0, r0), (h, r1)], "plank", n, tone=0.42)
    drum(b, 0, 0, 0.0, [(h - 0.2, r1 - 0.07), (h, r1 - 0.05)], "plank", n, want=-1, tone=0.36)
    disc(b, 0, 0, r1, h, "plank", n, inner=r1 - 0.05, tone=0.5)
    disc(b, 0, 0, r1 - 0.06, h - 0.13, "pewter", n, tone=0.35, grime=0.75)
    if b.lod < 2:
        for y in (0.14, 0.50):
            e = r0 + (r1 - r0) * y / h
            drum(b, 0, 0, 0.0, [(y, e + 0.008), (y + 0.045, e + 0.012)], "iron", n, tone=0.42)
    if b.lod == 0:
        for i in range(5):
            a, c = -0.5 + 0.25 * i, -0.25 + 0.25 * i
            f = lambda q, r, y: (math.sin(q) * r, y, math.cos(q) * r)
            low = 0.22 + 0.05 * math.sin(i * 2.1)
            look(b, [f(a, r1 + 0.03, low), f(c, r1 + 0.03, low + 0.03), f(c, r1 + 0.02, h + 0.015), f(a, r1 + 0.02, h + 0.015)], "linen", (math.sin((a + c) / 2), 0, math.cos((a + c) / 2)), tone=0.6)
            look(b, [f(a, r1 + 0.02, h + 0.015), f(c, r1 + 0.02, h + 0.015), f(c, r1 - 0.10, h - 0.10), f(a, r1 - 0.10, h - 0.10)], "linen", (0, 1, 0), tone=0.6)
    b.col_box(-0.6, 0.6, 0, h, -0.6, 0.6)


def seats(b):
    """Three steps of planks for those who come to watch. They look along +Z."""
    L = 2.6
    for i in range(3):
        y, z = 0.44 * (i + 1), 0.6 - 0.72 * i
        b.box((-L, y - 0.05, z - 0.34), (L, y, z + 0.04), "plank", tone=b.tone(0.15, 0.45))
        if b.lod < 2 and i:
            b.box((-L, y - 0.40, z + 0.02), (L, y - 0.34, z + 0.38), "plank", tone=b.tone(0.15, 0.38), grime=0.8)
        for x in (-L + 0.2, 0.0, L - 0.2):
            b.box((x - 0.05, -0.3, z - 0.30), (x + 0.05, y - 0.05, z - 0.20), "beam", skip=("+y", "-y"), tone=0.4)
    for x in (-L + 0.2, 0.0, L - 0.2):
        b.beam((x, 0.0, 0.72), (x, 1.22, -1.15), 0.08, 0.10, out=(1, 0, 0), tone=0.4)
        b.beam((x, -0.3, -1.12), (x, 2.0, -1.16), 0.10, 0.10, tone=0.4)
    b.box((-L, 1.72, -1.13), (L, 1.86, -1.09), "plank", tone=0.45)
    b.col_box(-L, L, -0.3, 0.44, -1.2, 0.64)
    b.col_box(-L, L, 0.44, 0.88, -1.2, -0.08)
    b.col_box(-L, L, 0.88, 1.32, -1.2, -0.80)


KITS = {f"sign_{k}": sign(v) for k, v in SIGNS.items()} | dict(gallows=gallows, pillory=pillory, gaol=gaol, bone_house=bone_house, grave=grave, gutter=gutter, privy=privy, privy_out=privy_out, tan_pit=tan_pit, cellar_hatch=cellar_hatch, tub=tub, seats=seats)

if __name__ == "__main__":
    for name in sys.argv[1:] or KITS:
        build_kit(name, KITS[name], amp=0.0)
