"""The rough tavern in the walled town: kits/alehouse_tap.glb, the low room with the bar, and kits/alehouse_hall.glb, the hall
behind it with its fire, its gallery and the snugs. Cut from the same pieces as the inn. From the repo root:

    python3 /home/claude/work/hh/bl.py - tools/alehouse.py [tap] [hall] [--noao]

+Z is the street, y = 0 the ground outside, metres. Also writes source/alehouse_places.json.
"""

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, "tools")
import fine as F  # noqa: E402
import tavern as T  # noqa: E402
import timber  # noqa: E402
from mathutils import Matrix, noise  # noqa: E402
from tavern import Face, bar, blob, col, facing, lathe, tube, window, window_hole  # noqa: E402
from timber import UP, Builder, V, smooth01  # noqa: E402

PLACES = Path("source/alehouse_places.json")
TAU = math.tau
FY, CY, UY = T.FY, T.CY, T.UY
# The room with the bar: its inner faces, and how low its ceiling is.
AX0, AX1, AZ0, AZ1, LOW = -4.0, 4.0, -0.20, 8.0, 2.70
# The hall: where its walls begin to be roof, and the ridge along X.
HX0, HX1, HZ0, HZ1, EAVE = -7.0, 5.0, -8.05, -0.65, 5.2
MID = (HZ0 + HZ1) / 2
PITCH = math.tan(math.radians(40))
RIDGE = EAVE + (HZ1 - HZ0) / 2 * PITCH
ARCH = (-1.7, 3.7, 2.36)  # the way through between them: from, to, how high
EDGE_X, EDGE_Z = -4.70, -2.15  # where the gallery ends, to the left and along the front
DOOR = (2.78, 3.82, 2.20)
FIRE = (-0.55, 0.42, -7.55)
STOOLS = 0.35  # how much of the wood of a stool still shows through the dirt
SEATS = [
    dict(name="window", pos=[1.91, FY, 5.02], facing=[-0.892, 0, 0.452], yaw_deg=-63.1),
    dict(name="hall_west", pos=[-3.68, FY, -4.42], facing=[1, 0, 0], yaw_deg=90),
    dict(name="hall_east", pos=[-2.32, FY, -4.50], facing=[-1, 0, 0], yaw_deg=-90),
]
SNUGS = [HZ1 - 2.4667 * (i + 0.5) for i in range(3)]
TRUSSES = (-4.0, -0.85, 2.3)
# Everything the inn's pieces ask of the room they are in.
T.X0, T.X1, T.Z0, T.Z1 = HX0, HX1, HZ0, AZ1
T.UX0, T.UX1, T.UZ0, T.UZ1 = HX0, HX1, HZ0, HZ1


def roof_at(z):
    return EAVE + (min(z - HZ0, HZ1 - z)) * PITCH


def smoke(p):
    """How clean a wall or beam is: black by the fire and up in the roof, brown under the low ceiling."""
    if p.z > HZ1 + 0.02:
        r = 1.0 - 0.42 * smooth01(1.5, LOW, p.y)
    else:
        d = math.hypot(p.x - FIRE[0], (p.z - HZ0) * 0.8)
        r = 1.0 - 0.30 * smooth01(4.4, 7.5, p.y)
        r *= 1.0 - 0.38 * (1 - smooth01(0.8, 3.0, d)) * smooth01(0.6, 2.4, p.y)
    r *= 0.66 + 0.34 * smooth01(FY, FY + 0.45, p.y)
    return max(0.3, r - 0.16 * max(0.0, noise.noise(p * 1.6)) - 0.08 * max(0.0, noise.noise(p * 5.0)))


T.soot = smoke


def turned(b, fn, m):
    """What `fn` builds, moved by the matrix m, which may also turn it left for right."""
    own = Builder(0, seed=sum(map(ord, fn.__name__)))
    own.foot = False
    fn(own)
    left = m.to_3x3().determinant() < 0
    r = m.to_3x3()
    way = (lambda q: list(q)[::-1]) if left else list
    for pts, uv, nrm, cols, mat, group in own.faces:
        b.faces.append((way([m @ p for p in pts]), way(uv), way([(r @ n) for n in nrm]) if nrm is not None else None, way(cols), mat, None if group is None else (id(own), group)))
    b.col += [way([m @ p for p in q]) for q in own.col]


def beam(b, p, q, w, h, **k):
    k = {"c": min(w, h) * 0.14, "segs": max(2, round((V(q) - V(p)).length / 0.4)), "adze": 0.008, "grime": 0.8} | k
    bar(b, p, q, w, h, "beam", **k)


def post(b, x, z, y0, y1, w=0.22, d=None, foot=True, **k):
    if foot:
        blob(b, (x, y0, z), w * 0.85, 0.07, w * 0.85, "ashlar", 14, 6, 0.08, power=0.5)
    beam(b, (x, y0, z), (x, y1, z), d or w, w, up=(0, 0, 1), **k)
    col(b, x - w / 2, x + w / 2, y0, y1, z - (d or w) / 2, z + (d or w) / 2)


def brace(b, p, q, w=0.12, h=0.14, sag=0.035):
    beam(b, p, q, w, h, up=(0, 0, 1) if abs(p[2] - q[2]) < 1e-3 else (1, 0, 0), sag=sag)


def boards_over(b, x0, x1, z0, z1, y, along="x"):
    """Boards seen from below."""
    s = z0 if along == "x" else x0
    end, a, c = (z1, x0, x1) if along == "x" else (x1, z0, z1)
    while s < end - 0.01:
        w = min(b.rng.uniform(0.24, 0.36), end - s)
        tn, strip, g = b.tone(0.18, 0.45), b.rng.randrange(9), b.group()
        n = max(1, round((c - a) / 0.35))
        for i in range(n):
            u0, u1 = a + (c - a) * i / n, a + (c - a) * (i + 1) / n
            q = [(u0, s + 0.004), (u1, s + 0.004), (u1, s + w - 0.004), (u0, s + w - 0.004)]
            pts = [V((u, y, v)) if along == "x" else V((v, y, u)) for u, v in q]
            facing(b, pts, "boards", (0, -1, 0), uv=[((strip + (0.04 if v < s + w / 2 else 0.96)) / 9, u / 2.0) for u, v in q], tone=tn, grime=[0.6 + 0.08 * noise.noise(p) for p in pts], group=g)
        s += w
    facing(b, [(x0, y + 0.012, z0), (x1, y + 0.012, z0), (x1, y + 0.012, z1), (x0, y + 0.012, z1)], "beam", (0, -1, 0), grime=0.3)


def bare_stone(b, w, u, y, n=7):
    """A place where the plaster has come off."""
    for _ in range(n * 3):
        a, r = b.rng.random() * TAU, b.rng.random() ** 0.5
        p = w.pt(u + math.cos(a) * r * 0.36, y + math.sin(a) * r * 0.24, -0.012)
        flat = abs(w.n.z) > 0.5
        blob(b, p, 0.085 if flat else 0.035, 0.055, 0.035 if flat else 0.085, "rubble", 9, 5, 0.2, tone=b.tone(0.2, 0.45), power=0.8, grime=smoke(p) * 0.85)


def wainscot(b, w, u0, u1, top=1.05):
    T.dado(b, w, u0, u1, top)


# ---------------------------------------------------------------- the room with the bar


def tap_shell(b):
    front, left, right = Face((AX1, AZ1), (AX0, AZ1), 0.13, LOW), Face((AX0, AZ1), (AX0, AZ0), 0.13, LOW), Face((AX1, AZ0), (AX1, AZ1), 0.13, LOW)
    holes = [(front.u(DOOR[1], 0) - 0.05, front.u(DOOR[0], 0) + 0.05, 0.13, DOOR[2] + 0.05)]
    for x in (-2.5, -0.6, 1.3):
        u = front.u(x, AZ1)
        holes.append(window_hole(u, 1.10, 0.85, 0.85, 0.16))
        window(b, front, u, 1.10, 0.85, 0.85, 0.36, 0.16)
    front.draw(b, holes=holes, grime=smoke)
    left.draw(b, grime=smoke)
    right.draw(b, grime=smoke)
    for w, u, y in ((right, 2.2, 1.75), (front, 2.6, 0.5), (left, 1.6, 0.6)):
        bare_stone(b, w, u, y)
    # Flagstones, wet more often than not.
    x0, x1, z0, z1 = HATCH[0] - 0.08, HATCH[1] + 0.08, HATCH[2] - 0.08, HATCH[3] + 0.08
    for q in ((AX0, AX1, AZ0 - 0.45, z0), (AX0, x0, z0, z1), (x1, AX1, z0, z1), (AX0, AX1, z1, AZ1)):
        T.flags(b, *q, FY, 0.55)
    # The ceiling, close over one's head: boards on joists on one great beam.
    boards_over(b, AX0 - 0.05, AX1 + 0.05, AZ0 - 0.05, AZ1 + 0.05, LOW)
    bz = 3.62
    beam(b, (AX0 - 0.05, 2.40, bz), (AX1 + 0.05, 2.40, bz), 0.30, 0.30, segs=26, adze=0.012, sag=0.02, tone=0.42)
    post(b, 1.32, bz, FY, 2.27, 0.24)
    for s in (-1, 1):
        brace(b, (1.32 + s * 0.09, 1.62, bz), (1.32 + s * 0.66, 2.29, bz))
        T.peg(b, (1.32 + s * 0.6, 2.2, bz + 0.07), (0, 0, 1))
    x = AX0 + 0.36
    while x < AX1:
        for z0, z1 in ((AZ0 - 0.05, bz - 0.14), (bz + 0.14, AZ1 + 0.05)):
            beam(b, (x, LOW - 0.075, z0), (x, LOW - 0.075, z1), 0.13, 0.15, ends=(False, False), grime=0.7)
        x += 0.728
    # The wall to the hall, and the wide way through it.
    a0, a1, top = ARCH
    inner = Face((AX0, AZ0), (AX1, AZ0), 0.13, LOW)
    inner.draw(b, holes=[(inner.u(a0, 0) - 0.1, inner.u(a1, 0) + 0.1, 0.13, LOW)], grime=smoke)
    for x in (a0 - 0.02, a1 + 0.02):
        beam(b, (x, FY, (AZ0 + HZ1) / 2), (x, LOW, (AZ0 + HZ1) / 2), 0.53, 0.26, up=(1, 0, 0), adze=0.01, tone=0.42)
        col(b, x - 0.13, x + 0.13, FY, LOW, HZ1 - 0.04, AZ0 + 0.04)
    beam(b, (a0 - 0.2, top + 0.17, (AZ0 + HZ1) / 2), (a1 + 0.2, top + 0.17, (AZ0 + HZ1) / 2), 0.55, 0.34, segs=16, adze=0.012, sag=0.015, tone=0.40)
    for x, s in ((a0 + 0.11, 1), (a1 - 0.11, -1)):
        for z in (AZ0 - 0.06, HZ1 + 0.06):
            brace(b, (x, 1.62, z), (x + s * 0.62, top + 0.02, z), 0.10, 0.15, -0.04 * s)
    for w, u0, u1 in ((right, 0.05, right.L - 0.1), (front, front.u(1.95, 0), front.L - 0.05), (inner, 0.05, inner.u(a0 - 0.2, 0)), (left, 0.05, 1.95)):
        wainscot(b, w, u0, u1, 1.0)
    # What is solid.
    col(b, HX0 - 0.5, HX1 + 0.5, -0.4, FY, HZ0 - 0.5, AZ1 + 0.6)
    for x0, x1, z0, z1 in ((AX0 - 0.45, AX0, HZ1, AZ1 + 0.45), (AX1, AX1 + 0.45, HZ1, AZ1 + 0.45), (AX0, AX1, AZ1, AZ1 + 0.45)):
        col(b, x0, x1, -0.2, LOW, z0, z1)
    for x0, x1 in ((AX0, a0), (a1, AX1)):
        col(b, x0, x1, FY, LOW, HZ1, AZ0)
    return front, left, right


def street_door(b):
    """One heavy leaf, seen from inside. The ring on it is the game's."""
    x0, x1, y1 = DOOR
    zf, zl = AZ1, AZ1 + 0.24
    for x, s in ((x0, -1), (x1, 1)):
        y = FY - 0.05
        while y < y1 + 0.03:
            h = b.rng.uniform(0.26, 0.4)
            h = y1 + 0.04 - y if y1 + 0.04 - y - h < 0.12 else h
            q = [V((x + s * 0.06, y + 0.004, zf - 0.012)), V((x - s * 0.005, y + 0.004, zl + 0.07)), V((x - s * 0.005, y + h - 0.004, zl + 0.07)), V((x + s * 0.06, y + h - 0.004, zf - 0.012))]
            tn = b.tone(0.18)
            facing(b, q, "ashlar", (-s, 0, -0.1), tone=tn)
            facing(b, [q[0], q[3], q[3] + V((s * 0.13, 0, 0)), q[0] + V((s * 0.13, 0, 0))], "ashlar", (0, 0, -1), tone=tn)
            y += h
        facing(b, [(x + s * 0.09, FY, zf), (x + s * 0.02, FY, zl + 0.08), (x + s * 0.02, y1 + 0.05, zl + 0.08), (x + s * 0.09, y1 + 0.05, zf)], "coal", (-s, 0, 0), grime=0.3)
    beam(b, (x0 - 0.24, y1 + 0.075, zf + 0.04), (x1 + 0.17, y1 + 0.075, zf + 0.04), 0.14, 0.16)
    facing(b, [(x0 - 0.12, y1 + 0.03, zf), (x1 + 0.12, y1 + 0.03, zf), (x1 + 0.12, y1 + 0.03, zl + 0.09), (x0 - 0.12, y1 + 0.03, zl + 0.09)], "beam", (0, -1, 0), grime=0.4)
    facing(b, [(x0 - 0.1, 0.1, zl + 0.085), (x1 + 0.1, 0.1, zl + 0.085), (x1 + 0.1, y1 + 0.1, zl + 0.085), (x0 - 0.1, y1 + 0.1, zl + 0.085)], "coal", (0, 0, -1), grime=0.25)
    T.stone_top(b, x0 - 0.02, x1 + 0.02, zf - 0.04, zl + 0.08, FY + 0.012, "ashlar")
    n = 5
    for i in range(n):
        wd = (x1 - x0 - 0.008) / n
        u = x0 + 0.004 + wd * (i + 0.5)
        bar(b, (u, FY + 0.018, zl + 0.027), (u, y1 - 0.008, zl + 0.027), wd - 0.005, 0.054, "boards", 0.008, up=(0, 0, 1), segs=8, adze=0.0025, tone=b.tone(0.14, 0.40), grime=0.85)
    iron = lambda p, r, d=0.009: lathe(b, p, [(r, 0), (r * 0.66, d * 0.7), (0, d)], 8, "iron", axis=(0, 0, -1), tone=0.45)
    for y in (FY + 0.30, FY + 1.06, y1 - 0.28):
        end = x0 + (x1 - x0) * 0.86
        bar(b, (x0, y, zl - 0.006), (end, y, zl - 0.006), 0.062, 0.012, "iron", 0.003, up=(0, 0, 1), taper=0.55, tone=0.35)
        iron((end, y, zl - 0.004), 0.03)
        for f in (0.08, 0.27, 0.46, 0.65, 0.84):
            iron((x0 + (end - x0) * f, y, zl - 0.012), 0.012)
        tube(b, [(x0, y - 0.07, zl - 0.012), (x0, y + 0.07, zl - 0.012)], 0.017, 10, "iron", tone=0.3)
    # A bar for the night, leaning ready in the corner, and what it drops into.
    beam(b, (x0 - 0.20, FY + 0.01, zf - 0.10), (x0 - 0.12, FY + 1.28, zf - 0.05), 0.075, 0.09, tone=0.55, grime=0.95)
    for x in (x0 + 0.14, x1 - 0.14):
        bar(b, (x, 1.375, zl - 0.004), (x, 1.375, zl - 0.12), 0.04, 0.012, "iron", 0.002)
        bar(b, (x, 1.37, zl - 0.115), (x, 1.46, zl - 0.115), 0.04, 0.012, "iron", 0.002, up=(0, 0, 1))
    rx, sy, rz = x1 - 0.17, 1.15 + 0.075, zl - 0.035
    lathe(b, (rx, sy, zl), [(0.043, 0), (0.04, 0.005), (0.022, 0.007), (0.014, 0.012), (0, 0.013)], 20, "iron", axis=(0, 0, -1), tone=0.3)
    tube(b, [(rx - 0.012, sy - 0.002, zl - 0.008), (rx - 0.012, sy + 0.006, rz), (rx, sy + 0.012, rz - 0.004), (rx + 0.012, sy + 0.006, rz), (rx + 0.012, sy - 0.002, zl - 0.008)], 0.0045, 7, "iron", tone=0.35)
    col(b, x0 - 0.1, x1 + 0.1, FY, y1 + 0.2, zl - 0.02, zl + 0.25)


HATCH = (-3.80, -2.38, 6.30, 7.62)  # the way down to the cellar (tools/cellar.py)


def cellar(b):
    """The flap over the steps, thrown back against the wall, and the steps as far as one can see them. The ring on it is the
    game's."""
    x0, x1, z0, z1 = HATCH
    y = FY + 0.012
    for a, c in (((x0, z0 - 0.06), (x1, z0 - 0.06)), ((x0, z1 + 0.06), (x1, z1 + 0.06)), ((x0 - 0.06, z0 - 0.12), (x0 - 0.06, z1 + 0.12)), ((x1 + 0.06, z0 - 0.12), (x1 + 0.06, z1 + 0.12))):
        beam(b, (a[0], y, a[1]), (c[0], y, c[1]), 0.12, 0.09, c=0.012, adze=0.004, tone=0.38)
    # The shaft.
    deep = -1.9
    dark = lambda p: max(0.10, 0.62 * smooth01(deep, FY, p.y))
    for o, u, n, ln in (((x0, deep, z0), (0, 0, 1), (1, 0, 0), z1 - z0), ((x1, deep, z0), (0, 0, 1), (-1, 0, 0), z1 - z0), ((x0, deep, z0), (1, 0, 0), (0, 0, 1), x1 - x0), ((x0, deep, z1), (1, 0, 0), (0, 0, -1), x1 - x0)):
        T.surface(b, o, u, UP, ln, FY - deep, "rubble", n, 0.2, wave=0.03, grime=dark, tone=0.4)
    facing(b, [(x0, deep, z0), (x1, deep, z0), (x1, deep, z1), (x0, deep, z1)], "coal", UP, grime=0.2)
    # Steps, from the side of the room down towards the wall.
    n = 7
    for i in range(n):
        h, x = FY - 0.20 - 0.235 * i, x1 - 0.16 - 0.175 * i
        bar(b, (x, h, z0 + 0.05), (x, h, z1 - 0.05), 0.245, 0.045, "plank", 0.010, segs=6, adze=0.006, tone=b.tone(0.16, 0.42), grime=dark(V((0, h, 0))))
    for z in (z0 + 0.045, z1 - 0.045):
        beam(b, (x1 - 0.02, FY - 0.13, z), (x1 - 0.02 - 0.175 * n, FY - 0.13 - 0.235 * n, z), 0.06, 0.20, tone=0.35, grime=0.5)
    # A post to hold on to on the way down, with the game's ring on it, and a rail from there to the wall.
    luck = b.rng.getstate()  # what is made after this stays as it was
    px, pz = x1 + 0.06, z0 - 0.06
    beam(b, (px, FY, pz), (px, FY + 1.16, pz), 0.12, 0.12, up=(0, 0, 1), c=0.014, adze=0.005, tone=0.36, grime=0.7)
    lathe(b, (px, FY + 1.16, pz), [(0.070, 0), (0.078, 0.018), (0.060, 0.040), (0, 0.046)], 12, "beam", tone=0.40)
    beam(b, (px, FY + 1.03, pz), (x0 - 0.15, FY + 1.03, pz), 0.05, 0.08, c=0.012, adze=0.005, sag=0.012, tone=0.38, grime=0.7)
    beam(b, (x0 + 0.02, FY, pz), (x0 + 0.02, FY + 1.02, pz), 0.09, 0.09, up=(0, 0, 1), c=0.012, adze=0.005, tone=0.36, grime=0.7)
    lathe(b, (px + 0.061, FY + 1.045, pz), [(0.030, 0), (0.026, 0.006), (0.012, 0.010), (0, 0.010)], 14, "iron", axis=(1, 0, 0), tone=0.4)
    col(b, x0 - 0.1, px + 0.06, FY, FY + 1.1, pz - 0.06, pz + 0.06)
    b.rng.setstate(luck)
    # The flap, on its hinges, leaning on the wainscot.
    lean = 0.10
    at = lambda u, h, out=0.0: V((x0 - 0.045 - lean * h + out, FY + 0.05 + h, u))
    tall, k = x1 - x0 - 0.02, 6
    for i in range(k):
        wd = (z1 - z0) / k
        u = z0 + wd * (i + 0.5)
        bar(b, at(u, 0), at(u, tall), wd - 0.007, 0.048, "plank", 0.008, up=(1, 0, 0), segs=6, adze=0.004, tone=b.tone(0.16, 0.42), grime=0.75)
    for h in (0.24, tall - 0.22):
        beam(b, at(z0 + 0.04, h, 0.045), at(z1 - 0.04, h, 0.045), 0.05, 0.10, up=(1, 0, 0), adze=0.004, tone=0.36)
        for i in range(k):
            lathe(b, at(z0 + (z1 - z0) / k * (i + 0.5), h, 0.070), [(0.013, 0), (0.009, 0.007), (0, 0.009)], 8, "iron", axis=(1, 0, 0), tone=0.45)
    for u in (z0 + 0.25, z1 - 0.25):
        bar(b, at(u, -0.03, 0.030), at(u, 0.52, 0.030), 0.05, 0.010, "iron", 0.002, up=(1, 0, 0), taper=0.6, tone=0.35)
    lathe(b, at(z0 + 0.30, 1.03, 0.026), [(0.034, 0), (0.030, 0.006), (0.012, 0.010), (0, 0.010)], 14, "iron", axis=(1, 0, 0), tone=0.4)
    # One does not fall in.
    col(b, x0 - 0.1, x1 + 0.02, FY, FY + 0.95, z0 - 0.02, z1 + 0.1)


def tap_things(b):
    """What stands there and stays."""
    with b.at(0.40, 0, 3.85, 180):
        T.counter(b, -2.02)
        T.stillage(b)
    for y in (1.42, 1.86):
        T.shelf(b, (AX0, y, 5.75), (AX0, y, 1.45), (1, 0, 0), 0.25)
    y = T.round_table(b, 1.25, 5.35, 0.50)
    T.candle(b, 1.27, y, 5.33, 0.09)
    for x, z in ((0.55, 5.75), (1.62, 6.02), (1.91, 5.02), (0.80, 4.68)):
        T.stool_round(b, x, z, 0.17, 0.46, b.rng.uniform(0, 360), clean=STOOLS)
    y = T.round_table(b, 2.05, 1.72, 0.50)
    T.candle(b, 2.00, y, 1.75, 0.07)
    for x, z in ((1.28, 1.95), (2.50, 2.40), (2.72, 1.32), (1.72, 1.02)):
        T.stool_round(b, x, z, 0.17, 0.46, b.rng.uniform(0, 360), clean=STOOLS)
    x, z = 3.52, 4.05
    F.scan(b, "barrel", (x, FY, z), 150, (0.90, 1.0, 0.90))
    col(b, x - 0.33, x + 0.33, FY, FY + 0.87, z - 0.33, z + 0.33)
    T.candle(b, x + 0.05, FY + 0.855, z + 0.06, 0.06)
    # Lanterns over the bar and by the door.
    for x, z in ((-1.55, 4.65), (-1.55, 2.35)):
        T.chain(b, (x, 2.22, z), (x, LOW - 0.15, z))
        T.lantern(b, x, 1.90, z)
    tube(b, [(2.42, 2.02, AZ1), (2.42, 2.04, AZ1 - 0.22), (2.42, 1.99, AZ1 - 0.26)], 0.011, 8, "iron")
    tube(b, [(2.42, 1.80, AZ1), (2.42, 2.03, AZ1 - 0.16)], 0.008, 6, "iron")
    T.lantern(b, 2.42, 1.67, AZ1 - 0.26)


def tap_loose(b):
    """What can be picked up, by the bar and on its tables: the inn's things, and fewer of them."""
    y = T.BAR_TOP
    for x, z, turn in ((-1.52, 4.62, 200), (-1.70, 4.78, 160), (-1.45, 4.86, 250), (-1.40, 2.92, 20)):
        F.loose(b, "tankard", x, y, z, turn)
    F.loose(b, "jug", -1.72, y, 5.12, 70)
    F.loose(b, "board", -1.62, y, 2.52, 100)
    F.loose(b, "loaf", -1.60, y + 0.030, 2.55, 60)
    F.loose(b, "knife", -1.44, y, 2.36, 80)
    # On the shelves behind it.
    for kind, x, top, z in (("bottle", -3.88, 1.42, 5.35), ("bottle", -3.86, 1.42, 5.18), ("bottle", -3.90, 1.42, 4.98), ("crock", -3.87, 1.42, 4.35), ("jug", -3.88, 1.42, 2.75),
                            ("tankard", -3.88, 1.86, 4.90), ("tankard", -3.86, 1.86, 4.70), ("tankard", -3.89, 1.86, 4.50), ("crock", -3.87, 1.86, 3.30), ("bottle", -3.88, 1.86, 2.20)):
        F.loose(b, kind, x, top + 0.018, z, z * 777 % 360)
    # The table by the window, where one of them has been since noon.
    y = FY + T.TOP + 0.04
    F.loose(b, "jug", 1.02, y, 5.52, 30)
    F.loose(b, "roll", 1.40, y, 5.64, 80)
    F.loose(b, "tankard", 0.98, y, 5.16, 0, over=(90, 0.047))
    # Left on the other, and on the barrel.
    F.loose(b, "bowl", 1.86, y, 1.52, 40)
    F.loose(b, "spoon", 2.10, y, 1.46, 110)
    F.loose(b, "beaker", 2.28, y, 1.90, 0)
    F.loose(b, "tankard", 3.38, FY + 0.862, 3.98, 210)


def hall_loose(b):
    y = FY + T.TOP
    F.loose(b, "jug", -3.02, y, -4.72, 100)
    F.loose(b, "plate", -3.12, y, -4.98, 20)
    F.loose(b, "cheese", -3.12, y + 0.012, -4.98, 130)
    F.loose(b, "knife", -2.90, y, -5.05, 75)
    F.loose(b, "roll", -2.82, y, -5.22, 10)
    F.loose(b, "board", 1.78, y, -4.98, 85)
    F.loose(b, "tankard", 1.50, y, -4.72, 0)
    F.loose(b, "tankard", 2.02, y, -5.30, 140)
    F.loose(b, "beaker", -0.40, y + 0.04, -4.12, 0)
    F.loose(b, "beaker", -0.86, y + 0.04, -4.46, 0)
    # In the snugs, and up on the gallery.
    F.loose(b, "bottle", -5.85, y, SNUGS[0] - 0.12, 0)
    F.loose(b, "beaker", -5.62, y, SNUGS[0] + 0.10, 0)
    F.loose(b, "tankard", -5.70, y, SNUGS[2] + 0.08, 60)
    F.loose(b, "jug", -5.62, UY + T.TOP, -4.22, 200)


def build_tap(b):
    tap_loose(b)
    tap_shell(b)
    street_door(b)
    cellar(b)
    tap_things(b)


# ---------------------------------------------------------------- the hall


def gable(b, x, s):
    """The three-cornered top of an end wall. s is the way it looks."""
    n = 26
    g = b.group()
    y0 = EAVE - 0.01
    for i in range(n):
        z0, z1 = HZ0 + (HZ1 - HZ0) * i / n, HZ0 + (HZ1 - HZ0) * (i + 1) / n
        rows = max(1, math.ceil((max(roof_at(z0), roof_at(z1)) - y0) / 0.35))
        for j in range(rows):
            at = lambda z, f: V((x, y0 + (roof_at(z) + 0.02 - y0) * f, z))
            q = [at(z0, j / rows), at(z1, j / rows), at(z1, (j + 1) / rows), at(z0, (j + 1) / rows)]
            facing(b, q, "smoke", (s, 0, 0), uv=[(p.z / 2.4, p.y / 2.4) for p in q], grime=[smoke(p) for p in q], tone=0.5, group=g)


def hall_shell(b):
    front, left, back, right = (Face((HX1, HZ1), (HX0, HZ1), 0.13, EAVE), Face((HX0, HZ1), (HX0, HZ0), 0.13, EAVE), Face((HX0, HZ0), (HX1, HZ0), 0.13, EAVE), Face((HX1, HZ0), (HX1, HZ1), 0.13, EAVE))
    wins = {
        "back": (back, [(back.u(-5.95, HZ0), 1.12, 0.75, 0.8), (back.u(2.95, HZ0), 1.05, 0.95, 1.0), (back.u(-3.6, HZ0), 3.55, 0.95, 1.25), (back.u(2.95, HZ0), 3.45, 0.95, 1.25)]),
        "left": (left, [(left.u(HX0, SNUGS[1]), 1.15, 0.7, 0.75), (left.u(HX0, -2.9), 3.95, 0.8, 0.95), (left.u(HX0, -5.9), 3.95, 0.8, 0.95)]),
        "right": (right, [(right.u(HX1, -6.95), 1.05, 0.9, 1.0), (right.u(HX1, -4.35), 3.55, 0.95, 1.25)]),
    }
    for name, (w, spots) in wins.items():
        holes = []
        for u, sill, wide, high in spots:
            holes.append(window_hole(u, sill, wide, high, 0.16))
            window(b, w, u, sill, wide, high, 0.36 if sill < 2 else 0.22, 0.16)
        if name == "back":
            holes.append((back.u(FIRE[0] - 1.10, 0), back.u(FIRE[0] + 1.10, 0), 0.13, 1.6))
        w.draw(b, holes=holes, grime=smoke, step=0.3)
    a0, a1, _ = ARCH
    doors = [front.u(x, 0) for x in (-0.9, 1.9)]
    front.draw(b, holes=[(front.u(a1, 0) - 0.1, front.u(a0, 0) + 0.1, 0.13, CY)] + [(u - T.DW / 2, u + T.DW / 2, UY - 0.03, UY + T.DH) for u in doors], grime=smoke, step=0.3)
    for n, x in ((1, -0.9), (2, 1.9)):
        T.room_door(b, n, HZ1, x, -1, False)
        facing(b, [(x - 0.6, UY, HZ1 + 0.06), (x + 0.6, UY, HZ1 + 0.06), (x + 0.6, UY + T.DH + 0.1, HZ1 + 0.06), (x - 0.6, UY + T.DH + 0.1, HZ1 + 0.06)], "coal", (0, 0, -1), grime=0.25)
    gable(b, HX0, 1)
    gable(b, HX1, -1)
    for w, u, y in ((back, 9.2, 0.55), (right, 2.6, 2.3), (left, 6.6, 2.75), (front, 7.6, 1.5), (back, 4.6, 2.9)):
        bare_stone(b, w, u, y, 8)
    # Timbers in the walls: posts under the trusses, and a plate all round where the roof begins.
    for w, z, s in ((front, HZ1 - 0.03, -1), (back, HZ0 + 0.03, 1)):
        beam(b, (HX0, EAVE - 0.10, z), (HX1, EAVE - 0.10, z), 0.10, 0.20, segs=30)
        for x in TRUSSES:
            y0 = UY if s < 0 else FY
            if not (s > 0 and abs(x - FIRE[0]) < 1.2):
                beam(b, (x, y0, z), (x, EAVE - 0.2, z), 0.10, 0.20, up=(1, 0, 0))
    for x, s in ((HX0 + 0.03, 1), (HX1 - 0.03, -1)):
        beam(b, (x, EAVE - 0.05, HZ0), (x, EAVE - 0.05, HZ1), 0.10, 0.22, segs=20)
        beam(b, (x, EAVE, MID), (x, RIDGE, MID), 0.18, 0.10, up=(1, 0, 0))
        for z in (HZ0 + 1.8, HZ1 - 1.8):
            beam(b, (x, EAVE, z), (x, roof_at(z), z), 0.16, 0.10, up=(1, 0, 0))
    # The floor.
    T.boards_floor(b, HX0, HX1, HZ0, HZ1, FY, cut=((FIRE[0] - 1.10, FIRE[0] + 1.10, HZ0 - 1, HZ0 + 1.80),), lifted=0.04)
    facing(b, [(HX0 - 0.2, FY - 0.04, HZ0 - 0.2), (HX1 + 0.2, FY - 0.04, HZ0 - 0.2), (HX1 + 0.2, FY - 0.04, HZ1 + 0.1), (HX0 - 0.2, FY - 0.04, HZ1 + 0.1)], "beam", UP, grime=0.25, tone=0.3)
    T.flags(b, FIRE[0] - 1.10, FIRE[0] + 1.10, HZ0, HZ0 + 1.80, FY + 0.002, 0.5)
    # What is solid.
    for x0, x1, z0, z1, y0 in ((HX0 - 0.45, HX0, HZ0 - 0.45, HZ1 + 0.45, -0.2), (HX1, HX1 + 0.45, HZ0 - 0.45, HZ1 + 0.45, -0.2), (HX0, HX1, HZ0 - 0.45, HZ0, -0.2), (HX0, ARCH[0], HZ1, HZ1 + 0.4, -0.2), (ARCH[1], HX1, HZ1, HZ1 + 0.4, -0.2), (HX0, HX1, HZ1, HZ1 + 0.4, ARCH[2])):
        col(b, x0, x1, y0, 9.0, z0, z1)
    return front, left, back, right


def roof(b):
    """Open to the ridge: trusses, purlins, rafters, and the boards the thatch lies on."""
    half = (HZ1 - HZ0) / 2
    long = math.hypot(half, RIDGE - EAVE)
    for s in (-1, 1):
        # s = 1 is the side over the street.
        at = lambda f, down=0.0: (EAVE + (RIDGE - EAVE) * f - down, MID + s * half * (1 - f))
        f = 0.0
        while f < 0.999:
            w = min(b.rng.uniform(0.24, 0.36) / long, 1 - f)
            tn, strip, g = b.tone(0.2, 0.34), b.rng.randrange(9), b.group()
            n = 30
            (y0, z0), (y1, z1) = at(f + 0.001), at(f + w - 0.001)
            for i in range(n):
                x0, x1 = HX0 - 0.05 + (HX1 - HX0 + 0.1) * i / n, HX0 - 0.05 + (HX1 - HX0 + 0.1) * (i + 1) / n
                q = [V((x0, y0, z0)), V((x1, y0, z0)), V((x1, y1, z1)), V((x0, y1, z1))]
                facing(b, q, "boards", (0, -1, -s), uv=[((strip + v) / 9, u / 2.0) for u, v in ((x0, 0.04), (x1, 0.04), (x1, 0.96), (x0, 0.96))], tone=tn, grime=[smoke(p) * 0.72 for p in q], group=g)
            f += w
        x = HX0 + 0.35
        while x < HX1:
            (y0, z0), (y1, z1) = at(0.0, 0.08), at(1.0, 0.08)
            beam(b, (x, y0, z0), (x, y1, z1), 0.11, 0.12, up=(0, 1, 0), adze=0.006, grime=0.62)
            x += 0.79
        y, z = at(0.5, 0.26)
        beam(b, (HX0, y, z), (HX1, y, z), 0.19, 0.21, segs=30, adze=0.01, grime=0.66)
    beam(b, (HX0, RIDGE - 0.22, MID), (HX1, RIDGE - 0.22, MID), 0.18, 0.24, segs=30, adze=0.01, grime=0.6)
    # What is behind the cracks between the boards.
    for s in (-1, 1):
        facing(b, [(HX0 - 0.1, EAVE + 0.02, MID + s * half), (HX1 + 0.1, EAVE + 0.02, MID + s * half), (HX1 + 0.1, RIDGE + 0.03, MID - s * 0.02), (HX0 - 0.1, RIDGE + 0.03, MID - s * 0.02)], "coal", (0, -1, -s), grime=0.3, tone=0.1)
    y = EAVE + 0.02
    for x in TRUSSES:
        beam(b, (x, y, HZ0), (x, y, HZ1), 0.27, 0.32, segs=20, adze=0.012, sag=-0.03, grime=0.7, tone=0.44)
        beam(b, (x, y + 0.14, MID), (x, RIDGE - 0.3, MID), 0.22, 0.22, up=(1, 0, 0), grime=0.62)
        for s in (-1, 1):
            beam(b, (x, y + 0.10, MID + s * (half - 0.15)), (x, RIDGE - 0.36, MID + s * 0.06), 0.20, 0.22, up=(0, 1, 0), segs=12, adze=0.01, grime=0.64)
            beam(b, (x, y + 0.42, MID + s * 0.10), (x, y + 1.28, MID + s * 1.40), 0.13, 0.15, up=(1, 0, 0), grime=0.64)
            T.peg(b, (x + 0.14, y, MID + s * (half - 0.4)), (1, 0, 0))
            # From the post in the wall, bending up to the tie beam.
            if s > 0 or abs(x - FIRE[0]) > 1.2:
                brace(b, (x, EAVE - 1.05, MID + s * (half - 0.09)), (x, EAVE - 0.12, MID + s * (half - 0.95)), 0.13, 0.16, 0.05 * s)


def gallery(b):
    """Along the front of the hall and down its left side, on posts."""
    # The top of the way in from the taproom, which the gallery's floor meets.
    facing(b, [(ARCH[0] - 0.2, ARCH[2] + 0.1, HZ1 + 0.01), (ARCH[1] + 0.2, ARCH[2] + 0.1, HZ1 + 0.01), (ARCH[1] + 0.2, UY, HZ1 + 0.01), (ARCH[0] - 0.2, UY, HZ1 + 0.01)], "boards", (0, 0, -1), tone=0.35, grime=0.6)
    for x0, x1, z0, z1, along in ((HX0, HX1, EDGE_Z, HZ1, "x"), (HX0, EDGE_X, HZ0, EDGE_Z, "z")):
        boards_over(b, x0, x1, z0, z1, CY, along)
        T.boards_floor(b, x0, x1, z0, z1, UY, wave=0.010, lifted=0.03, tone=0.46)
        facing(b, [(x0, UY - 0.045, z0), (x1, UY - 0.045, z0), (x1, UY - 0.045, z1), (x0, UY - 0.045, z1)], "beam", UP, grime=0.25, tone=0.3)
        col(b, x0, x1, CY - 0.04, UY, z0, z1)
    x = HX0 + 0.3
    while x < HX1:
        beam(b, (x, CY - 0.07, EDGE_Z), (x, CY - 0.07, HZ1), 0.12, 0.14, ends=(False, False), grime=0.72)
        x += 0.72
    z = EDGE_Z - 0.45
    while z > HZ0:
        beam(b, (HX0, CY - 0.07, z), (EDGE_X, CY - 0.07, z), 0.12, 0.14, ends=(False, False), grime=0.72)
        z -= 0.72
    # The beams along its edge, and what they rest on.
    by = CY - 0.16
    beam(b, (EDGE_X, by, EDGE_Z + 0.12), (HX1, by, EDGE_Z + 0.12), 0.24, 0.30, segs=24, adze=0.012, sag=0.012, tone=0.42)
    beam(b, (EDGE_X - 0.02, by - 0.02, HZ1), (EDGE_X - 0.02, by - 0.02, HZ0), 0.24, 0.30, segs=18, adze=0.012, sag=0.012, tone=0.42)
    lo = by - 0.14
    for x in (-1.95, 3.70):
        post(b, x, EDGE_Z + 0.12, FY, lo, 0.22)
        for s in (-1, 1):
            if x + s * 0.7 < HX1 - 0.6:
                brace(b, (x + s * 0.09, lo - 0.68, EDGE_Z + 0.12), (x + s * 0.64, lo + 0.03, EDGE_Z + 0.12))
    for z in (HZ1 - 2.4667, HZ1 - 4.9333):
        post(b, EDGE_X - 0.02, z, FY, lo - 0.02, 0.20)
        for s in (-1, 1):
            brace(b, (EDGE_X - 0.02, lo - 0.55, z + s * 0.08), (EDGE_X - 0.02, lo + 0.01, z + s * 0.50), 0.10, 0.12, 0.03)
    # The nosing, and a rail with turned posts.
    ends = [((EDGE_X, EDGE_Z), (3.84, EDGE_Z)), ((EDGE_X, HZ0), (EDGE_X, EDGE_Z))]
    for (ax, az), (cx, cz) in ends:
        a, c = V((ax, 0, az)), V((cx, 0, cz))
        d, ln = (c - a).normalized(), (c - a).length
        beam(b, a + UP * (UY - 0.03), c + UP * (UY - 0.03), 0.10, 0.07, c=0.015, adze=0.004)
        n = round(ln / 1.9)
        for i in range(n + 1):
            p = a + d * (ln * i / n)
            beam(b, p + UP * UY, p + UP * (UY + 1.0), 0.10, 0.10, up=(0, 0, 1), segs=4, adze=0.003)
            lathe(b, p + UP * (UY + 1.0), [(0.045, 0), (0.06, 0.015), (0.035, 0.04), (0.052, 0.075), (0.04, 0.1), (0, 0.115)], 16, "beam", tone=0.55)
        bar(b, a + UP * (UY + 0.93), c + UP * (UY + 0.93), 0.075, 0.075, "plank", 0.022, segs=round(ln / 0.35), tone=0.62)
        beam(b, a + UP * (UY + 0.13), c + UP * (UY + 0.13), 0.05, 0.06, c=0.01, adze=0.003)
        k = round(ln / 0.155)
        for i in range(k):
            p = a + d * (ln * (i + 0.5) / k)
            if min(abs(ln * (i + 0.5) / k - ln * j / n) for j in range(n + 1)) < 0.08:
                continue
            lathe(b, p + UP * (UY + 0.15), [(0.016, 0), (0.017, 0.12), (0.024, 0.17), (0.016, 0.21), (0.022, 0.38), (0.016, 0.55), (0.024, 0.59), (0.017, 0.63), (0.016, 0.76)], 8, "beam", tone=b.tone(0.2, 0.45))
        lo_, hi_ = V((min(ax, cx), 0, min(az, cz))), V((max(ax, cx), 0, max(az, cz)))
        col(b, lo_.x - 0.05, hi_.x + 0.05, UY, UY + 1.0, lo_.z - 0.05, hi_.z + 0.05)


def snug(b, zc, which):
    """Two seats that face each other over a table, boarded off, with a curtain to draw."""
    half = 2.4667 / 2
    x0, x1 = HX0, -4.95
    for s in (-1, 1):
        z = zc + s * half
        if HZ0 + 0.1 < z < HZ1 - 0.1:
            if s < 0:  # one screen between two snugs
                x = x0 + 0.02
                while x < x1 - 0.02:
                    w = min(b.rng.uniform(0.15, 0.22), x1 - x)
                    bar(b, (x + w / 2, FY, z), (x + w / 2, FY + 1.80, z), w - 0.005, 0.045, "boards", 0.007, up=(0, 0, 1), segs=6, adze=0.002, tone=b.tone(0.15, 0.42), grime=0.82)
                    x += w
                beam(b, (x0, FY + 1.83, z), (x1 + 0.08, FY + 1.83, z), 0.10, 0.07, c=0.014, adze=0.004)
                beam(b, (x1 + 0.05, FY, z), (x1 + 0.05, FY + 1.86, z), 0.10, 0.10, up=(0, 0, 1), adze=0.004)
                col(b, x0, x1 + 0.1, FY, FY + 1.85, z - 0.04, z + 0.04)
        # The seat.
        a = z - s * 0.03
        F.cut(b, (x0 + 0.02, FY + 0.445, a - s * 0.23), (x1 - 0.05, FY + 0.445, a - s * 0.23), 0.44, 0.05, r=0.016, step=0.09, tone=0.45, grime=T.stains)
        n = 9
        for i in range(n):
            w = (x1 - x0 - 0.12) / n
            bar(b, (x0 + 0.04 + w * (i + 0.5), FY, a - s * 0.40), (x0 + 0.04 + w * (i + 0.5), FY + 0.42, a - s * 0.40), w - 0.005, 0.025, "boards", 0.005, up=(0, 0, 1), segs=2, tone=b.tone(0.15, 0.4), grime=0.7)
        facing(b, [(x1 - 0.06, FY, a), (x1 - 0.06, FY, a - s * 0.41), (x1 - 0.06, FY + 0.43, a - s * 0.41), (x1 - 0.06, FY + 0.43, a)], "boards", (1, 0, 0), tone=0.4, grime=0.75)
        col(b, x0, x1 - 0.05, FY, FY + 0.47, *sorted((a, a - s * 0.45)))
    y = T.trestle(b, -6.02, zc, 1.45, 0.66)
    if which != 1:
        T.candle(b, -6.62, y, zc + 0.06, 0.08, 0.016)
    else:
        T.rushlight(b, -6.62, y, zc, 40)
    # The curtain on its iron rod.
    rx, ry = -4.93, 2.28
    r0, r1 = zc - half + 0.10, zc + half - 0.10
    tube(b, [(rx, ry, r0), (rx, ry - 0.006, zc), (rx, ry, r1)], 0.009, 8, "iron", tone=0.4)
    for z in (r0, r1):
        tube(b, [(rx, ry, z), (rx + 0.05, ry + 0.10, z), (rx + 0.10, ry + 0.14, z)], 0.007, 6, "iron", tone=0.4)
    wide, folds, tone = ((0.42, 6, 0.30), (0.40, 6, 0.24), (1.45, 13, 0.34))[which]
    z0 = r1 - 0.03 - wide
    ni, nj = 13, folds * 8 + 1
    grid, shade = [], []
    for i in range(ni):
        f = i / (ni - 1)
        row, dark = [], []
        for j in range(nj):
            v = j / (nj - 1)
            a = v * folds * TAU + 0.5 * math.sin(v * 9 + which) + f * 0.35 * math.sin(v * 5 + which * 2)
            deep = (0.020 + 0.030 * f) * (1 + 0.35 * noise.noise(V((v * 4, which, f))))
            z = z0 + wide * v + 0.02 * f * math.sin(v * 7 + which)
            row.append(V((rx + math.sin(a) * deep, ry - 0.035 - f * (1.90 + 0.02 * math.sin(v * 11)), z)))
            dark.append(0.55 + 0.45 * (0.5 + 0.5 * math.sin(a)) - 0.18 * smooth01(0.85, 1.0, f))
        grid.append(row)
        shade.append(dark)
    T.cloth(b, grid, "wool", 0.008, tone, shade)
    for i in range(folds):
        T.hoop(b, (rx, ry - 0.012, z0 + wide * (i + 0.25) / folds), 0.017, 0.003, "iron", 10, axis=(0, 0, 1), sect=4, tone=0.45)


def fireplace(b):
    """The inn's, turned to face down the hall, with a chimney breast of its own that goes up through the roof."""
    turn = Matrix.Translation((FIRE[0] - 0.35, 0, 0)) @ Matrix.Rotation(math.radians(-90), 4, "Y")
    keep, T.X0 = T.X0, -8.05
    was, T.soot = T.soot, (lambda p: 0.7)
    fire, T.FIRE = T.FIRE, (-7.55, 0.42, -0.35)
    flames = len(T.FLAMES)
    turned(b, T.hearth, turn)
    assert len(T.FLAMES) == flames
    T.X0, T.soot, T.FIRE = keep, was, fire
    # Blackened stone behind the flames.
    burnt = lambda p: max(0.24, 0.75 - 0.55 * max(0, 1 - math.hypot(p.x - FIRE[0], (p.y - 0.7) * 0.8) / 1.1))
    T.stonework(b, (FIRE[0] - 1.10, 0, HZ0), (1, 0, 0), 2.2, 0.2, 1.62, (0, 0, 1), 0.05, "rubble", 0.2, grime=burnt, tone=0.25)
    facing(b, [(FIRE[0] - 1.12, 0.13, HZ0 - 0.01), (FIRE[0] + 1.12, 0.13, HZ0 - 0.01), (FIRE[0] + 1.12, 1.95, HZ0 - 0.01), (FIRE[0] - 1.12, 1.95, HZ0 - 0.01)], "rubble", (0, 0, 1), grime=0.3, tone=0.2)
    w, d, y0 = 0.98, 0.62, CY - 0.02
    x0, x1, z = FIRE[0] - w, FIRE[0] + w, HZ0 + d
    dark = lambda p: max(0.3, 0.86 - 0.35 * smooth01(3.0, 7.0, p.y) - 0.2 * max(0, noise.noise(p * 1.7)))
    T.surface(b, (x0, y0, z), (1, 0, 0), UP, 2 * w, RIDGE - y0, "rubble", (0, 0, 1), 0.4, wave=0.02, grime=dark, tone=0.42)
    T.surface(b, (x0, y0, HZ0), (0, 0, 1), UP, d, RIDGE - y0, "rubble", (-1, 0, 0), 0.4, wave=0.02, grime=dark, tone=0.42)
    T.surface(b, (x1, y0, HZ0), (0, 0, 1), UP, d, RIDGE - y0, "rubble", (1, 0, 0), 0.4, wave=0.02, grime=dark, tone=0.42)
    facing(b, [(x0, y0, HZ0), (x1, y0, HZ0), (x1, y0, z), (x0, y0, z)], "coal", (0, -1, 0), grime=0.4)
    # Its corners are dressed, and it stands on a course of big stones.
    y, i = y0, 0
    while y < RIDGE - 0.6:
        h = b.rng.uniform(0.24, 0.34)
        for x, s in ((x0, 1), (x1, -1)):
            wd, dp = (0.40, 0.24) if i % 2 else (0.24, 0.40)
            T.block(b, (min(x - s * 0.02, x + s * wd), y, z - dp), (max(x - s * 0.02, x + s * wd), y + h - 0.012, z + 0.022), "ashlar", 0.014, tone=b.tone(0.18, 0.5), grime=dark(V((x, y, z))))
        y, i = y + h, i + 1
    T.block(b, (x0 - 0.08, y0 - 0.02, HZ0), (x1 + 0.08, y0 + 0.20, z + 0.08), "ashlar", 0.03, tone=0.45, grime=0.7)
    col(b, x0, x1, CY, 9, HZ0, z)


def hall_things(b):
    # The stairs, along the right wall up to the front of the gallery: the inn's, left for right.
    keep, T.Z0 = T.Z0, -4.55
    turned(b, T.stair, Matrix(((0, 0, -1, 0.45), (0, 1, 0, 0), (-1, 0, 0, -7.5), (0, 0, 0, 1))))
    T.Z0 = keep
    y = T.trestle(b, -3.0, -4.75, 3.2, 0.88, 90)
    T.candle(b, -2.96, y, -5.55, 0.11)
    T.candle(b, -3.05, y, -3.85, 0.07, 0.017)
    T.bench(b, -3.68, -4.75, 2.9, 90)
    T.bench(b, -2.32, -4.68, 2.9, 90, 2)
    y = T.trestle(b, 1.75, -4.75, 3.2, 0.88, 90)
    T.candle(b, 1.72, y, -4.35, 0.09)
    T.candle(b, 1.80, y, -5.95, 0.12)
    T.bench(b, 1.07, -4.80, 2.9, 90, 2)
    T.bench(b, 2.43, -4.70, 2.9, 90)
    y = T.round_table(b, -0.65, -4.30, 0.48)
    T.candle(b, -0.62, y, -4.32, 0.06)
    for x, z in ((-1.25, -4.75), (-0.10, -4.88), (-0.98, -3.55)):
        T.stool_round(b, x, z, 0.17, 0.46, b.rng.uniform(0, 360), clean=STOOLS)
    # Whoever plays sits in the corner by the window, a step up.
    for i in range(6):
        w = 1.62 / 6
        bar(b, (2.35, FY + 0.17, HZ0 + 0.03 + w * (i + 0.5)), (HX1 - 0.02, FY + 0.17, HZ0 + 0.03 + w * (i + 0.5)), w - 0.006, 0.04, "plank", 0.008, segs=7, adze=0.003, tone=b.tone(0.16, 0.45), grime=0.85)
    for p, q in (((2.38, HZ0), (2.38, HZ0 + 1.66)), ((2.35, HZ0 + 1.64), (HX1, HZ0 + 1.64))):
        beam(b, (p[0], FY + 0.085, p[1]), (q[0], FY + 0.085, q[1]), 0.06, 0.15, c=0.01, adze=0.003)
    col(b, 2.35, HX1, FY, FY + 0.19, HZ0, HZ0 + 1.66)
    F.scan(b, "stool", (3.65, FY + 0.19, -7.20), 30, (0.95, 1.0, 0.95), tone=0.2, grime=STOOLS)
    # Firewood.
    with b.at(0, 0, 0):
        T.logs(b, 1.12, 1.62, HZ0 + 0.02, HZ0 + 0.62, 5)
        col(b, 1.05, 1.68, FY, FY + 0.62, HZ0, HZ0 + 0.64)
    # Hoops of candles under the tie beams, and lanterns on the posts of the gallery.
    keep, T.CY = T.CY, EAVE - 0.14
    for x in (TRUSSES[0] + 0.9, TRUSSES[2] - 0.9):
        T.candle_hoop(b, x, 3.05, -4.75, 0.62)
    T.CY = keep
    for x in (-1.95, 3.70):
        z = EDGE_Z - 0.01
        tube(b, [(x, 2.10, z + 0.02), (x, 2.12, z - 0.20), (x, 2.07, z - 0.24)], 0.011, 8, "iron")
        tube(b, [(x, 1.90, z + 0.02), (x, 2.11, z - 0.14)], 0.008, 6, "iron")
        T.lantern(b, x, 1.74, z - 0.24)
    # Up on the gallery: a table to look down from.
    with b.at(0, UY - FY, 0):
        y = T.square_table(b, -5.75, -4.35, 0.7)
        T.rushlight(b, -5.85, y, -4.5, 70)
        T.stool_round(b, -5.72, -3.62, 0.16, 0.45, 20, clean=STOOLS)
        T.stool_round(b, -5.78, -5.10, 0.16, 0.45, 80, 4, clean=STOOLS)
        F.scan(b, "barrel", (-6.55, FY, -7.55), 20, (0.9, 0.95, 0.9))
        F.scan(b, "barrel", (-5.85, FY, -7.62), 200, (0.85, 0.9, 0.85))
        col(b, -6.95, -5.5, FY, FY + 0.85, -8.0, -7.2)


def build_hall(b):
    hall_loose(b)
    front, left, back, right = hall_shell(b)
    roof(b)
    gallery(b)
    for i, z in enumerate(SNUGS):
        snug(b, z, i)
    fireplace(b)
    hall_things(b)
    for w, u0, u1 in ((back, 2.2, back.u(FIRE[0] - 1.8, 0)), (back, back.u(1.7, 0), back.L - 0.05), (right, 0.05, 2.1), (front, 0.05, front.u(ARCH[1] + 0.2, 0)), (front, front.u(ARCH[0] - 0.2, 0), front.L - 2.1)):
        wainscot(b, w, u0, u1, 1.0)


def main():
    noao = "--noao" in sys.argv
    words = [a for a in sys.argv[1:] if a in ("tap", "hall")] or ["tap", "hall"]
    T.DOOR = (DOOR[0], DOOR[1], FY, DOOR[2])
    for name, fn in (("tap", build_tap), ("hall", build_hall)):
        if name in words:
            T.export("alehouse_" + name, fn, noao)
    if len(words) < 2:
        return
    PLACES.write_text(json.dumps(dict(
        note="Kit coordinates (glTF): x right, y up, +z to the street. yaw_deg: about +y, 0 faces +z, 90 faces +x.",
        floor_y=FY, floor_y_at_door=FY, upper_floor_y=UY, door=dict(ring=[DOOR[1] - 0.17, 1.15, AZ1 + 0.205], ring_facing=[0, 0, -1]),
        fire=list(FIRE), fire_turn=-math.pi / 2, doors=[dict(room="hill_cellar", ring=[HATCH[1] + 0.06 + 0.075, FY + 0.975, HATCH[2] - 0.06], ring_facing=[1, 0, 0], stand=[-1.62, FY, 6.72], look=[0.75, 0, -0.65])],
        glows=[[-3.1, -1.45, 7.0]], seats=SEATS, keeper=dict(pos=[-2.6, FY, 3.6], facing=[1, 0, 0], yaw_deg=90),
        flames=T.FLAMES, loose=F.LOOSE, windows=T.EXTRA.get("windows", []),
    ), indent=1))


if __name__ == "__main__":
    main()
