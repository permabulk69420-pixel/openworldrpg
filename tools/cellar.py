"""The cellar under the rough tavern, where they fight: kits/cellar.glb. From the repo root:

    python3 /home/claude/work/hh/bl.py - tools/cellar.py [--noao]

The middle of the circle is at 0, 0, its floor at FY like that of the room above. +Z is the wall with the door to the steps.
Also writes source/cellar_places.json.
"""

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, "tools")
import alehouse as A  # noqa: E402
import fine as F  # noqa: E402
import tavern as T  # noqa: E402
from mathutils import Matrix, noise  # noqa: E402
from tavern import Face, bar, col, facing, lathe, tube  # noqa: E402
from timber import UP, V, smooth01  # noqa: E402

FY = T.FY
X, Z, CEIL = 5.6, 5.2, 2.98
PIER, HALF = 2.98, 0.36
CIRCLE = 2.42
SHIFT = (-7.33, 0.0, Z - A.AZ1)  # the street door's leaf, brought here
DOOR = (A.DOOR[0] + SHIFT[0], A.DOOR[1] + SHIFT[0], A.DOOR[2])
FIRES = []
TORCHES = [("back", 1.9), ("left", -1.5), ("right", 1.6), ("front", -1.9)]  # few, and far apart: between them it is black


def spots(walls):
    return {k: [w.pt(w.u(*((c, 0) if k in ("back", "front") else (0, c))), 0) for n, c in TORCHES if n == k] for k, w in walls.items()}


BLACK = []  # above each torch the wall is black


def filth(p):
    """Damp from below, soot from above, and what has run down between."""
    r = 0.62 + 0.20 * smooth01(FY, FY + 1.1, p.y) - 0.26 * smooth01(1.9, CEIL, p.y)
    run = noise.noise(V((p.x * 3.1, p.y * 0.35, p.z * 3.1)))
    r -= 0.24 * max(0.0, run + 0.1) + 0.20 * max(0.0, noise.noise(p * 1.3)) + 0.12 * max(0.0, noise.noise(p * 5.0))
    for q in BLACK:
        d = math.hypot(p.x - q.x, p.z - q.z)
        r -= 0.42 * (1 - smooth01(0.10, 0.55, d)) * smooth01(1.75, 2.35, p.y)
    return max(0.10, r)


def stones(b, w, u0, u1, y0, y1, edge, out=0.03, size=0.13):
    """Rough walling that shows where the plaster is gone. `edge(u, y)` is 1 where it stands proud and 0 where it goes under."""
    n, m = max(2, round((u1 - u0) / size)), max(2, round((y1 - y0) / size))
    g, off = b.group(), b.off()

    def pt(i, j):
        u, y = u0 + (u1 - u0) * i / n, y0 + (y1 - y0) * j / m
        p = w.pt(u, y)
        k = noise.noise(p * 4.2) * 0.022 + noise.noise(p * 9.0) * 0.012
        e = edge(u, y) + noise.noise(p * 3.3) * 0.30 + noise.noise(p * 8.0) * 0.12
        return w.pt(u, y, out * min(1.0, max(-1.0, (e - 0.5) * 3)) + k * (1 if e > 0.4 else 0.3)), u, y

    for i in range(n):
        for j in range(m):
            q = [pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)]
            facing(b, [k[0] for k in q], "rubble", w.n, uv=[(k[1] / 1.6 + off[0], k[2] / 1.6 + off[1]) for k in q], grime=[filth(k[0]) * 0.95 for k in q], tone=0.42, group=g)


def pier(b, x, z):
    """Four of these carry the house."""
    y, k = FY - 0.02, 0
    while y < 2.64:
        h = min(b.rng.uniform(0.22, 0.31), 2.66 - y)
        if 2.66 - y - h < 0.12:
            h = 2.66 - y
        wide = HALF + (0.05 if y < FY + 0.2 else 0.0) + (0.05 if y + h > 2.6 else 0.0)
        cut = b.rng.uniform(-0.12, 0.12)
        for s, (a, c) in enumerate(((-wide, cut), (cut, wide))):
            lo, hi = (a, c) if k % 2 else (-wide, wide), (-wide, wide) if k % 2 else (a, c)
            ax, cx = x + lo[0] + 0.004, x + lo[1] - 0.004
            az, cz = z + hi[0] + 0.004, z + hi[1] - 0.004
            m = V(((ax + cx) / 2, y + h / 2, (az + cz) / 2))
            if k % 2:
                bar(b, (ax, m.y, m.z), (cx, m.y, m.z), cz - az, h - 0.010, "rubble" if b.rng.random() < 0.3 else "ashlar", 0.022, up=UP, segs=3, adze=0.010, tone=0.42 + b.rng.uniform(-0.18, 0.12), grime=filth(m) * b.rng.uniform(0.75, 1.0))
            else:
                bar(b, (m.x, m.y, az), (m.x, m.y, cz), cx - ax, h - 0.010, "rubble" if b.rng.random() < 0.3 else "ashlar", 0.022, up=UP, segs=3, adze=0.010, tone=0.42 + b.rng.uniform(-0.18, 0.12), grime=filth(m) * b.rng.uniform(0.75, 1.0))
        y += h
        k += 1
    # Mortar: nothing shines through between the stones.
    k = HALF - 0.03
    for sx, sz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        q = [(x + sx * k + sz * e * k, y, z + sz * k + sx * e * k) for e, y in ((-1, FY - 0.05), (1, FY - 0.05), (1, 2.68), (-1, 2.68))]
        facing(b, q, "rubble", (sx, 0, sz), grime=0.25, tone=0.3)
    col(b, x - HALF, x + HALF, FY, 2.7, z - HALF, z + HALF)


def torch(b, w, u):
    """Pitch and rag on a stick, in an iron ring on the wall."""
    p = lambda n, y, s=0.0: w.pt(u + s, y, n)
    bar(b, p(0.012, 1.42), p(0.012, 1.78), 0.055, 0.014, "iron", 0.003, up=w.n, tone=0.3)
    for y, r in ((1.47, 0.030), (1.72, 0.034)):
        out = 0.085 + (y - 1.47) * 0.30
        tube(b, [p(0.012, y - 0.01), p(out - 0.03, y - 0.015)], 0.008, 7, "iron", tone=0.35)
        T.hoop(b, p(out, y), r, 0.007, "iron", 14, sect=6, tone=0.35)
    a, c = p(0.070, 1.36), p(0.200, 1.90)
    tube(b, [a, a + (c - a) * 0.5, c], [0.015, 0.018, 0.021], 9, "beam", tone=0.4)
    d = (c - a).normalized()
    lathe(b, c - d * 0.09, [(0.022, 0), (0.036, 0.02), (0.041, 0.06), (0.043, 0.11), (0.036, 0.15), (0.018, 0.17), (0, 0.172)], 12, "coal", axis=d, rough=0.16, tone=0.3)
    f = c + d * 0.055
    FIRES.append([round(f.x, 3), round(f.y, 3), round(f.z, 3)])


def ground(b):
    """Flagstones, and in the middle a circle of earth and sand where they were taken up."""
    T.surface(b, (-X, FY - 0.022, -Z), (1, 0, 0), (0, 0, 1), 2 * X, 2 * Z, "rubble", UP, 0.6, wave=0.0, grime=lambda p: 0.22, tone=0.3)
    z = -Z
    first = len(b.faces)
    while z < Z - 0.05:
        d = min(b.rng.uniform(0.44, 0.78), Z - z)
        d = Z - z if Z - z - d < 0.22 else d
        x = -X
        while x < X - 0.05:
            wd = min(b.rng.uniform(0.42, 0.98), X - x)
            wd = X - x if X - x - wd < 0.22 else wd
            if max(math.hypot(a, c) for a in (x, x + wd) for c in (z, z + d)) > CIRCLE - 0.75:
                T.stone_top(b, x + 0.009, x + wd - 0.009, z + 0.009, z + d - 0.009, FY)
            x += wd
        z += d
    # Feet have worn it smooth and dirty.
    for i in range(first, len(b.faces)):
        pts, uv, nrm, cols, mat, group = b.faces[i]
        b.faces[i] = (pts, uv, nrm, [(c[0] * (0.62 - 0.22 * max(0.0, noise.noise(q * 1.1))), *c[1:]) for c, q in zip(cols, pts)], mat, group)
    rings, sides = 26, 84
    g, off = b.group(), b.off()

    def pt(i, j):
        a = math.tau * (j % sides) / sides
        edge = CIRCLE + 0.34 + 0.14 * noise.noise(V((math.cos(a) * 2.2, 3, math.sin(a) * 2.2))) + 0.05 * noise.noise(V((math.cos(a) * 7, 5, math.sin(a) * 7)))
        r = edge * (i / rings) ** 0.7
        p = V((math.cos(a) * r, 0, math.sin(a) * r))
        # Trodden into hollows, and thinner and thinner towards the edge, until the stones show through.
        out = smooth01(edge - 0.85, edge, r)
        p.y = FY + 0.016 + 0.010 * noise.noise(p * 2.3) + (0.006 + 0.010 * out) * noise.noise(p * 6.5) + 0.009 * out * noise.noise(p * 15.0) - 0.034 * out - 0.03 * smooth01(edge - 0.06, edge, r)
        return p, max(0.20, 0.62 - 0.20 * max(0, noise.noise(p * 1.7)) - 0.12 * max(0, noise.noise(p * 6)) + 0.08 * smooth01(1.0, 2.2, r))
    for i in range(rings):
        for j in range(sides):
            q = [pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)] if i else [pt(0, 0), pt(1, j), pt(1, j + 1)]
            facing(b, [k[0] for k in q], "daub", (0, 1, 0), uv=[(k[0].x / 1.7 + off[0], k[0].z / 1.7 + off[1]) for k in q], grime=[k[1] for k in q], tone=0.40, group=g)


def roof(b):
    A.boards_over(b, -X - 0.05, X + 0.05, -Z - 0.05, Z + 0.05, CEIL)
    for z in (-PIER, PIER):
        A.beam(b, (-X - 0.05, 2.82, z), (X + 0.05, 2.82, z), 0.34, 0.32, segs=30, adze=0.014, sag=0.025, tone=0.36, grime=0.6)
    x = -X + 0.42
    while x < X:
        for z0, z1 in ((-Z - 0.05, -PIER - 0.15), (-PIER + 0.15, PIER - 0.15), (PIER + 0.15, Z + 0.05)):
            A.beam(b, (x, CEIL - 0.085, z0), (x, CEIL - 0.085, z1), 0.14, 0.17, ends=(False, False), adze=0.008, tone=0.36, grime=0.5)
        x += 0.767


def things(b):
    # The light over the circle.
    T.CY = CEIL - 0.02
    T.candle_hoop(b, 0.0, 2.60, 0.0, 0.42)
    # Barrels nobody has room for upstairs.
    for x, z, turn, k in ((4.95, -4.55, 20, 0.95), (4.18, -4.68, 130, 0.90), (4.98, -3.72, 250, 0.92), (-5.02, -4.60, 70, 0.95), (-4.98, -3.80, 300, 0.88)):
        F.scan(b, "barrel", (x, FY, z), turn, (k,) * 3, tone=b.tone(0.18, 0.40), grime=0.62)
        col(b, x - 0.33 * k, x + 0.33 * k, FY, FY + 0.87 * k, z - 0.33 * k, z + 0.33 * k)
    F.scan(b, "barrel", (4.62, FY + 0.80, -4.36), 200, (0.8,) * 3, tone=0.36, grime=0.55)
    # Where the money is.
    y = T.square_table(b, -1.55, 4.62, 0.72)
    T.candle(b, -1.82, y, 4.80, 0.05, 0.017)
    for i in range(26):
        a, r = b.rng.random() * math.tau, b.rng.random() ** 0.6 * 0.085
        lathe(b, (-1.42 + math.cos(a) * r, y + 0.0022 * (i // 7), 4.52 + math.sin(a) * r), [(0.0095, 0), (0.0100, 0.0008), (0.0088, 0.0017), (0, 0.0017)], 9, "pewter", tone=b.tone(0.2, 0.55))
    T.bench(b, 0.2, 4.88, 1.7)
    T.bench(b, 5.28, 0.1, 2.1, 90)
    T.bench(b, -5.28, 1.4, 2.1, 90, 2)
    # Water, a rag and a stool, for whoever is still on his feet.
    T.stool_round(b, 2.72, -2.02, 0.17, 0.44, 40, clean=0.3)
    T.bucket(b, 2.30, -2.34, FY) if False else F.scan(b, "bucket", (2.28, FY, -2.36), 70, (0.95,) * 3, tone=0.35, grime=0.6)
    lathe(b, (2.28, FY + 0.19, -2.36), [(0, 0), (0.125, 0)], 20, "pot", tone=0.30, grime=0.35)
    # Rings in the wall and what hangs from them.
    for x, y0, n in ((-1.15, 1.95, 9), (-0.55, 1.95, 6)):
        T.hoop(b, (x, y0, -Z + 0.045), 0.045, 0.008, "iron", 16, axis=(0, 0, 1), sect=6, tone=0.3)
        T.chain(b, (x, y0 - 0.04, -Z + 0.05), (x + 0.02, y0 - 0.04 - n * 0.09, -Z + 0.055))
        T.hoop(b, (x + 0.02, y0 - 0.10 - n * 0.09, -Z + 0.055), 0.050, 0.009, "iron", 14, axis=(0, 0, 1), sect=6, tone=0.3)


def build(b):
    walls = {"front": Face((X, Z), (-X, Z), 0.13, CEIL), "left": Face((-X, Z), (-X, -Z), 0.13, CEIL), "back": Face((-X, -Z), (X, -Z), 0.13, CEIL), "right": Face((X, -Z), (X, Z), 0.13, CEIL)}
    at = spots(walls)
    BLACK.extend(q for k in at for q in at[k])
    front = walls["front"]
    d0, d1 = front.u(DOOR[1], 0) - 0.05, front.u(DOOR[0], 0) + 0.05
    for name, w in walls.items():
        w.draw(b, "lime", holes=[(d0, d1, 0.13, DOOR[2] + 0.05)] if name == "front" else [], step=0.26, tone=0.30, wave=0.022, grime=filth)
        # The foot of the wall was never plastered, and higher up it has come away.
        foot = lambda u, y, s=len(name): 1.15 - 0.95 * smooth01(0.55 + 0.45 * noise.noise(V((u * 0.55, s, 0))), 1.30 + 0.45 * noise.noise(V((u * 0.55, s, 0))), y)
        for u0, u1 in (((0, d0), (d1, w.L)) if name == "front" else ((0, w.L),)):
            stones(b, w, u0, u1, FY - 0.05, 1.75, foot)
        for _ in range(4):
            u, y, ru, ry = b.rng.uniform(1, w.L - 1), b.rng.uniform(1.7, 2.5), b.rng.uniform(0.4, 0.9), b.rng.uniform(0.25, 0.5)
            if name == "front" and d0 - 1 < u < d1 + 1:
                continue
            stones(b, w, u - ru, u + ru, max(y - ry, 1.2), min(y + ry, CEIL - 0.05), lambda u_, y_: 1.1 - 1.1 * math.hypot((u_ - u) / ru, (y_ - y) / ry) ** 1.5, 0.018, 0.11)
        for n, c in TORCHES:
            if n == name:
                torch(b, w, w.u(*((c, 0) if n in ("back", "front") else (0, c))))
    ground(b)
    roof(b)
    for x in (-PIER, PIER):
        for z in (-PIER, PIER):
            pier(b, x, z)
    A.turned(b, A.street_door, Matrix.Translation(SHIFT))
    things(b)
    col(b, -X - 0.5, X + 0.5, -0.4, FY, -Z - 0.5, Z + 0.6)
    for x0, x1, z0, z1 in ((-X - 0.4, -X, -Z, Z), (X, X + 0.4, -Z, Z), (-X, X, -Z - 0.4, -Z), (-X, X, Z, Z + 0.4)):
        col(b, x0, x1, -0.2, CEIL, z0, z1)
    # Nobody gets at what hangs from the ceiling.
    col(b, -X, X, CEIL, CEIL + 0.3, -Z, Z)


def main():
    T.X0, T.X1, T.Z0, T.Z1 = -X, X, -Z, Z
    T.soot = filth
    del T.FLAMES[:], F.LOOSE[:]
    T.export("cellar", build, "--noao" in sys.argv)
    Path("source/cellar_places.json").write_text(json.dumps(dict(
        note="As in alehouse_places.json. `fires` are the torches, `up` the room its door leads to, `pit` the middle of the circle and how wide it is.",
        floor_y=FY, floor_y_at_door=FY, door=dict(ring=[DOOR[1] - 0.17, 1.15, Z + 0.205], ring_facing=[0, 0, -1]), fire=FIRES[0], fires=FIRES, up="hill_tavern",
        lamps=[[0.0, 2.47, 0.0]], pit=[0.0, FY + 0.02, 0.0, CIRCLE], seats=[], keeper=dict(pos=[0, FY, -1.6], facing=[0, 0, 1], yaw_deg=0), flames=T.FLAMES, loose=[], windows=[],
    ), indent=1))


if __name__ == "__main__":
    main()
