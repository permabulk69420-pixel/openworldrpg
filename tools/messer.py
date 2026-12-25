"""The bandits' weapon: a war knife, as long as a sword and with one edge, for two hands. Poor work, and badly kept.

    python3 /home/claude/work/hh/bl.py - tools/messer.py

Writes combat/messer.glb, messer_albedo.jpg and messer_normal.jpg with the means of sword.py. The grip is the origin, the blade
goes up +Y to .885 like the practice sword's, and the edge looks to +X.
"""

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sword as S  # noqa: E402
from people_bake import fbm, vnoise  # noqa: E402

smooth, TAU = S.smooth, math.tau
B_Y = (0.074, 0.12, 0.30, 0.50, 0.64, 0.74, 0.80, 0.835, 0.860, 0.877, 0.885)
B_W = (0.0180, 0.0180, 0.0172, 0.0172, 0.0184, 0.0188, 0.0165, 0.0128, 0.0085, 0.0040, 0.0008)  # half as wide
B_T = (0.0034, 0.0034, 0.0030, 0.0026, 0.0022, 0.0019, 0.0016, 0.0013, 0.0010, 0.0007, 0.0004)  # half as thick, at the back
back = lambda y: -0.034 * max(0.0, (y - 0.10) / 0.785) ** 2.3  # it bends away from the edge
SIDE = ((1.0, 0.0), (0.72, 0.34), (0.20, 0.74), (-0.28, 0.98), (-0.40, 0.62), (-0.66, 0.62), (-0.78, 1.0), (-1.0, 0.92))
rnd = np.random.default_rng(8)
NICKS = [(float(y), float(d)) for y, d in zip(np.sort(rnd.uniform(0.30, 0.82, 9)), rnd.uniform(0.0008, 0.0026, 9))]


def blade_rings():
    ys = set(B_Y) | {0.20, 0.40, 0.475, 0.57, 0.69}
    for y, d in NICKS:
        ys |= {round(y - 0.003, 5), round(y, 5), round(y + 0.004, 5)}
    out = []
    for y in sorted(ys):
        w, t = np.interp(y, B_Y, B_W), np.interp(y, B_Y, B_T)
        hollow = float(np.clip((y - 0.10) / 0.04, 0, 1) * np.clip((0.62 - y) / 0.06, 0, 1))
        side = [(x, z + (1 - hollow) * (0.36 if x in (-0.40, -0.66) else 0)) for x, z in SIDE]
        ring = side + [(x, -z) for x, z in side[::-1][:-1]]
        bite = max([d * max(0.0, 1 - abs(y - at) / 0.0035) for at, d in NICKS])
        # The back drops to the point: the tip lies nearer the edge's side of the middle.
        drop = 0.010 * smooth(0.76, 0.885, y)
        out.append([(back(y) + drop + x * w - (bite if x > 0.95 else 0), y, z * t) for x, z in ring])
    return out


def bar(points, half, thin):
    """The cross: a square bar along X, its ends bent a little towards the blade and towards the hand."""
    out = []
    for x, y in points:
        s = 1 - 0.42 * (abs(x) / 0.098) ** 2
        h, d, c = half * s, thin * s, 0.0022
        out.append([(x, y + a, z) for z, a in ((d, -h + c), (d, h - c), (d - c, h), (-d + c, h), (-d, h - c), (-d, -h + c), (-d + c, -h), (d - c, -h))])
    return out


CROSS = [(x, 0.063 + 0.011 * np.sign(x) * (abs(x) / 0.098) ** 2.2) for x in (-0.098, -0.092, -0.06, -0.024, 0.024, 0.06, 0.092, 0.098)]
# up the grip: height, half width along X, half thickness along Z, how far its middle lies towards the edge
HAFT = ((-0.206, 0.0190, 0.0118, 0.020), (-0.198, 0.0212, 0.0132, 0.016), (-0.180, 0.0198, 0.0136, 0.008), (-0.150, 0.0166, 0.0132, 0.002),
        (-0.100, 0.0158, 0.0134, 0.0), (-0.030, 0.0166, 0.0140, 0.0), (0.030, 0.0166, 0.0136, 0.0), (0.0555, 0.0178, 0.0132, 0.0))


def haft_rings():
    out = []
    for y, w, t, off in HAFT:
        a = [TAU * k / 12 for k in range(12)]
        out.append([(off + w * np.sign(math.cos(q)) * abs(math.cos(q)) ** 0.75, y, t * np.sign(math.sin(q)) * abs(math.sin(q)) ** 0.75) for q in a])
    return out


class Thin(S.Mesh):
    def face(self, v, uv, part, smooth_, inside):
        """The walls of the hollow look away from the middle of the blade's thickness, not from the middle of the blade."""
        if part == "blade":
            c = np.mean([self.verts[i] for i in v], 0)
            if abs(c[2]) > 1e-5:
                inside = np.array((c[0], c[1], 0.0))
        super().face(v, uv, part, smooth_, inside)


def model():
    m = Thin()
    rings = blade_rings()
    half = min(range(len(rings)), key=lambda i: abs(rings[i][0][1] - 0.475))
    m.tube(rings[: half + 1], (8, 8, 272, 1008), "blade")
    m.tube(rings[half:], (296, 8, 272, 1008), "blade")
    cross = bar(CROSS, 0.0085, 0.0088)
    m.tube(cross, (584, 8, 432, 200), "cross", along_u=True)
    m.cap(cross[0], (600, 980), 1300, "cap", (-1, 0, 0))
    m.cap(cross[-1], (640, 980), 1300, "cap", (1, 0, 0))
    haft = haft_rings()
    m.tube(haft, (584, 226, 420, 700), "haft")
    m.cap(haft[0], (740, 976), 1500, "cap", (0, -1, 0))
    return m


def iron(P, N, part):
    """Dull grey, spotted with rust, with the marks of a coarse stone along the edge."""
    y, x = P[:, 1], P[:, 0] - np.vectorize(back)(P[:, 1])
    blade = part == "blade"
    w = np.interp(y, B_Y, B_W)
    base = np.array((0.235, 0.232, 0.225)) * (1 + 0.32 * (fbm(P, (90, 24, 90), 61) - 0.5) + 0.12 * (vnoise(P, (900, 60, 900), 62) - 0.5))[:, None]
    edge = smooth(0.42, 0.66, x / w) * blade
    lines = vnoise(P, (120, 1900, 120), 63)
    base = base * (1 - edge[:, None]) + np.array((0.40, 0.40, 0.395)) * (0.82 + 0.36 * lines)[:, None] * edge[:, None]
    # the rust sits where hands and stone do not come
    spots = smooth(0.56, 0.74, fbm(P, 85, 64) + 0.16 * smooth(0.22, 0.08, y) * blade + 0.12 * (~blade) - 0.10 * edge)
    pits = smooth(0.66, 0.80, vnoise(P, 520, 65))
    rust = np.array((0.115, 0.050, 0.022)) * (0.7 + 0.7 * vnoise(P, 260, 66))[:, None]
    col = base + (rust - base) * (spots * 0.80)[:, None]
    col *= (1 - 0.45 * pits * (0.35 + spots))[:, None]
    hollow = blade & (np.abs(x / w + 0.53) < 0.16) & (y < 0.62)
    col *= (1 - 0.30 * hollow)[:, None]
    height = -0.00022 * pits * (0.3 + spots) + 0.00010 * spots * (vnoise(P, 700, 67) - 0.5) + 0.00005 * lines * edge + 0.00016 * (fbm(P, 60, 68) - 0.5)
    return col, height


def haft(P, N):
    """Two slabs of dark wood riveted to the iron between them."""
    y, z = P[:, 1], P[:, 2]
    grain = vnoise(P, (1100, 55, 1100), 71)
    col = np.array((0.088, 0.046, 0.024)) * (1 + 0.8 * (fbm(P, (150, 9, 150), 72) - 0.5) + 0.35 * (grain - 0.5))[:, None]
    rub = smooth(0.50, 0.75, fbm(P, 42, 73)) * smooth(0.30, 0.9, np.abs(N[:, 2]) + 0.4 * np.abs(N[:, 0]))
    col += (np.array((0.17, 0.098, 0.052)) - col) * (0.55 * rub)[:, None]
    height = 0.00030 * (grain - 0.5) * (1 - 0.6 * rub)
    tang = np.abs(z) < 0.0021
    c, h = iron(P, N, np.full(len(P), "tang"))
    col = np.where(tang[:, None], c * 0.8, col)
    seam = smooth(0.0010, 0.0002, np.abs(np.abs(z) - 0.0021))
    col *= (1 - 0.6 * seam)[:, None]
    height -= 0.0005 * seam
    for at in (0.034, -0.030, -0.094, -0.158):
        off = np.interp(at, [k[0] for k in HAFT], [k[3] for k in HAFT])
        r = np.hypot(P[:, 0] - off, y - at)
        head = smooth(0.0046, 0.0040, r) * (np.abs(z) > 0.006)
        col += (c * 1.1 - col) * head[:, None]
        col *= (1 - 0.55 * smooth(0.0010, 0.0003, np.abs(r - 0.0047)) * (np.abs(z) > 0.006))[:, None]
        height += head * 0.0007 * (1 - (r / 0.005) ** 2).clip(0)
    return col, height


def surface(P, N, part):
    wood = part == "haft"
    col, h = np.zeros((len(P), 3)), np.zeros(len(P))
    if wood.any():
        col[wood], h[wood] = haft(P[wood], N[wood])
    if (~wood).any():
        col[~wood], h[~wood] = iron(P[~wood], N[~wood], part[~wood])
    return col, h


if __name__ == "__main__":
    S.model, S.surface, S.wood = model, surface, None
    S.main("messer", lambda c: c, ("blade", "cross", "cap"))
