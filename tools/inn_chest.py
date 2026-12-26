"""The chest in the room upstairs at the inn: kits/inn_chest.glb, and its lid apart, kits/inn_lid.glb. From the repo root:

    python3 /home/claude/work/hh/bl.py - tools/inn_chest.py

Its front looks along +Z, the floor is y = 0. The lid's own zero is its hinge, along the upper edge of the back. Where it stands
is in tools/rooms.py, which lights it with the room. world/chest.gd has the measures of the ring.
"""

import math
import sys

sys.path.insert(0, "tools")
import tavern as T  # noqa: E402
from tavern import V, bar, block, facing, hoop, lathe, tube  # noqa: E402

W, D = 0.96, 0.50  # over the posts
FOOT, TOP = 0.22, 0.64  # the underside and the upper edge of the box
X, Z = W / 2, D / 2
STRAPS = (-0.30, 0.30)
RISE, LIP = 0.095, 0.060  # how far the lid is arched, and how deep its edge
OVER = 0.018


def studs(b, points, n, r=0.0095):
    for p in points:
        lathe(b, p, [(r, 0), (r * 0.86, r * 0.36), (r * 0.5, r * 0.62), (0, r * 0.7)], 8, "iron", axis=n, tone=b.tone(0.2, 0.62))


def strap(b, points, wide, out, thick=0.0045, mat_tone=0.5):
    """A flat iron band along `points`, each with the way it faces."""
    for (p, n), (q, m) in zip(points, points[1:]):
        bar(b, V(p) + V(n) * thick / 2, V(q) + V(m) * thick / 2, wide, thick, "iron", 0.0012, up=(V(n) + V(m)).normalized(), tone=mat_tone + 0.06 * math.sin(p[0] * 40 + p[1] * 9), ends=(True, True))


def leaf(b, c, wide, long):
    """The spear a band ends in, flat on the front and pointing down."""
    x, y, z = c
    pts = [(x - wide / 2, y, z), (x - wide * 0.95, y - long * 0.38, z), (x, y - long, z), (x + wide * 0.95, y - long * 0.38, z), (x + wide / 2, y, z)]
    front = [V(p) + V((0, 0, 0.0045)) for p in pts]
    facing(b, front, "iron", (0, 0, 1), tone=0.52)
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        mid = (V(pts[i]) + V(pts[j])) / 2 - V((x, y - long * 0.45, z))
        facing(b, [pts[i], pts[j], front[j], front[i]], "iron", mid, tone=0.45)


def box(b):
    # Four posts, which are its feet too, cut to a slant below.
    for sx in (-1, 1):
        for sz in (-1, 1):
            at = lambda y, dx=0.0: (sx * (X - 0.045 + dx), y, sz * (Z - 0.022))
            bar(b, at(FOOT - 0.02), at(TOP), 0.090, 0.044, "beam", 0.006, up=(0, 0, 1), segs=4, adze=0.0016, tone=b.tone(0.1, 0.46))
            bar(b, at(0, 0.006), at(FOOT - 0.02), 0.078, 0.044, "beam", 0.006, up=(0, 0, 1), segs=2, adze=0.0016, tone=b.tone(0.1, 0.40), grime=lambda q: 0.62 + 0.38 * min(1, q.y / 0.14))
    n, high = 3, (TOP - FOOT) / 3
    for k in range(n):
        y = FOOT + high * (k + 0.5)
        for sz in (-1, 1):
            bar(b, (-X + 0.086, y, sz * (Z - 0.026)), (X - 0.086, y, sz * (Z - 0.026)), 0.026, high - 0.003, "plank", 0.0045, segs=7, adze=0.0014, tone=b.tone(0.16, 0.42), ends=(False, False))
        for sx in (-1, 1):
            bar(b, (sx * (X - 0.020), y, -Z + 0.040), (sx * (X - 0.020), y, Z - 0.040), 0.026, high - 0.003, "plank", 0.0045, segs=4, adze=0.0014, tone=b.tone(0.16, 0.42), ends=(False, False))
    for k in range(3):  # its bottom
        z = (k - 1) * (D - 0.09) / 3
        bar(b, (-X + 0.03, FOOT + 0.012, z), (X - 0.03, FOOT + 0.012, z), (D - 0.09) / 3 - 0.002, 0.022, "plank", 0.003, segs=2, tone=b.tone(0.1, 0.34), ends=(False, False))
    # A little box with a lid of its own at one end, for what one would lose in there.
    bar(b, (-X + 0.215, TOP - 0.075, -Z + 0.040), (-X + 0.215, TOP - 0.075, Z - 0.040), 0.014, 0.13, "plank", 0.002, segs=2, tone=0.45, ends=(False, False))
    bar(b, (-X + 0.125, TOP - 0.018, -Z + 0.044), (-X + 0.125, TOP - 0.018, Z - 0.044), 0.170, 0.012, "plank", 0.003, segs=2, tone=0.50, ends=(True, True))
    f = Z - 0.013  # the face of the boards
    for x in STRAPS:
        strap(b, [((x, TOP - 0.004, f), (0, 0, 1)), ((x, FOOT + 0.115, f), (0, 0, 1))], 0.044, 1)
        leaf(b, (x, FOOT + 0.115, f), 0.044, 0.085)
        studs(b, [(x, y, f + 0.0045) for y in (TOP - 0.03, TOP - 0.125, TOP - 0.22, FOOT + 0.085)], (0, 0, 1))
        strap(b, [((x, TOP - 0.004, -f), (0, 0, -1)), ((x, FOOT + 0.05, -f), (0, 0, -1))], 0.044, 1)
    # Round the corners, high and low.
    for y in (FOOT + 0.045, TOP - 0.045):
        for sx in (-1, 1):
            strap(b, [((sx * (X - 0.135), y, Z), (0, 0, 1)), ((sx * (X + 0.001), y, Z), (0, 0, 1))], 0.034, 1)
            strap(b, [((sx * X, y, Z + 0.004), (sx, 0, 0)), ((sx * X, y, Z - 0.150), (sx, 0, 0))], 0.034, 1)
            studs(b, [(sx * (X - q), y, Z + 0.0045) for q in (0.018, 0.112)], (0, 0, 1), 0.0082)
            studs(b, [(sx * (X + 0.0045), y, Z - q) for q in (0.030, 0.128)], (sx, 0, 0), 0.0082)
    # The plate the ring falls against, worn bright by it.
    block(b, (-0.066, TOP - 0.176, f), (0.066, TOP - 0.006, f + 0.0045), "iron", 0.0015, tone=0.66)
    studs(b, [(sx * 0.054, y, f + 0.0045) for sx in (-1, 1) for y in (TOP - 0.020, TOP - 0.162)], (0, 0, 1), 0.0075)
    # A bail on either side to carry it by.
    for sx in (-1, 1):
        x = sx * (X - 0.007)
        for z in (-0.075, 0.075):
            block(b, (min(x, x + sx * 0.005), 0.475, z - 0.022), (max(x, x + sx * 0.005), 0.525, z + 0.022), "iron", 0.001, tone=0.5)
            hoop(b, (x + sx * 0.013, 0.500, z), 0.011, 0.0042, "iron", 10, axis=(0, 0, 1), sect=6)
        pts = [(x + sx * 0.016, 0.500, -0.090), (x + sx * 0.018, 0.492, -0.075), (x + sx * 0.030, 0.440, -0.066), (x + sx * 0.032, 0.420, -0.045), (x + sx * 0.033, 0.414, 0),
               (x + sx * 0.032, 0.420, 0.045), (x + sx * 0.030, 0.440, 0.066), (x + sx * 0.018, 0.492, 0.075), (x + sx * 0.016, 0.500, 0.090)]
        tube(b, pts, [0.004, 0.0052, 0.0058, 0.0066, 0.0075, 0.0066, 0.0058, 0.0052, 0.004], 8, "iron", tone=0.5)
    T.col(b, -X, X, 0, TOP + LIP + RISE, -Z, Z)


def lid(b):
    """Seven staves laid in a bow between two ends, bound with the same two bands."""
    half = Z + OVER
    r = (half**2 + RISE**2) / (2 * RISE)
    top = math.asin(half / r)
    # Seen from the hinge, which runs along the upper edge of the back.
    at = lambda a, out=0.0: V((0, LIP + RISE - r + (r + out) * math.cos(a), Z + (r + out) * math.sin(a)))
    way = lambda a: V((0, math.cos(a), math.sin(a)))
    n = 7
    long = X + 0.022
    for k in range(n):
        a = -top + 2 * top * (k + 0.5) / n
        c = at(a, -0.014)
        wide = 2 * r * math.sin(top / n) - 0.0016
        bar(b, c + V((-long, 0, 0)), c + V((long, 0, 0)), wide, 0.028, "plank", 0.0045, up=way(a), segs=8, adze=0.0016, tone=b.tone(0.16, 0.46))
    for sx in (-1, 1):  # what closes it at the ends
        x = sx * (X - 0.006)
        arc = [at(-top + 2 * top * i / 10, -0.026) for i in range(11)]
        for face, off in ((sx, 0.012), (-sx, -0.012)):
            for p, q in zip(arc, arc[1:]):
                facing(b, [(x + sx * off, 0.002, p.z), (x + sx * off, 0.002, q.z), (x + sx * off, q.y, q.z), (x + sx * off, p.y, p.z)], "plank", (face, 0, 0), tone=0.40,
                       uv=[(0.13 + (y) * 0.6, z * 0.6) for y, z in ((0.002, p.z), (0.002, q.z), (q.y, q.z), (p.y, p.z))])
        facing(b, [(x - 0.012, 0.002, -OVER + 0.03), (x + 0.012, 0.002, -OVER + 0.03), (x + 0.012, 0.002, D + OVER - 0.03), (x - 0.012, 0.002, D + OVER - 0.03)], "plank", (0, -1, 0), tone=0.35)
    for z, w in ((D + OVER - 0.013, 0.026), (-OVER + 0.013, 0.026)):  # its edge, before and behind
        bar(b, (-long - 0.002, LIP / 2 + 0.002, z), (long + 0.002, LIP / 2 + 0.002, z), w, LIP - 0.004, "beam", 0.005, segs=8, adze=0.0014, tone=b.tone(0.1, 0.44))
    front = D + OVER
    for x in STRAPS:
        pts = [((x, 0.004, front), (0, 0, 1)), ((x, LIP - 0.004, front), (0, 0, 1))]
        strap(b, pts, 0.044, 1)
        over = [-top + 2 * top * i / 9 for i in range(10)][::-1]
        strap(b, [(tuple(at(a) + V((x, 0, 0))), tuple(way(a))) for a in over], 0.044, 1)
        strap(b, [((x, LIP - 0.004, -OVER), (0, 0, -1)), ((x, 0.0, -OVER), (0, 0, -1))], 0.044, 1)
        studs(b, [tuple(at(a, 0.0045) + V((x, 0, 0))) for a in (-top * 0.78, -top * 0.40, 0.0, top * 0.40, top * 0.78)], (0, 1, 0.0))
        studs(b, [(x, LIP * 0.5, front + 0.0045)], (0, 0, 1))
        tube(b, [(x - 0.032, 0.004, -OVER - 0.006), (x + 0.032, 0.004, -OVER - 0.006)], 0.009, 8, "iron", tone=0.42)
    # Where the ring hangs: a plate and a staple.
    block(b, (-0.052, 0.006, front), (0.052, LIP - 0.004, front + 0.0045), "iron", 0.0015, tone=0.62)
    studs(b, [(sx * 0.041, LIP * 0.5, front + 0.0045) for sx in (-1, 1)], (0, 0, 1), 0.0075)
    tube(b, [(0.0, LIP * 0.5 + 0.017, front), (0.0, LIP * 0.5 + 0.015, front + 0.016), (0.0, LIP * 0.5, front + 0.025), (0.0, LIP * 0.5 - 0.015, front + 0.016), (0.0, LIP * 0.5 - 0.017, front)], 0.0058, 8, "iron", tone=0.55)


if __name__ == "__main__":
    for name, make in (("inn_chest", box), ("inn_lid", lid)):
        T.export(name, make, False)
