"""The map in the book, drawn from land.py and town.py: whatever is built there is drawn here. From the repo root:

    python3 tools/book_map.py

Two pages, the valley and the town. Each is painted twice: as it is before one has been anywhere (<page>.webp, with only
what can be seen from afar) and with everything on it (<page>_known.webp, whose alpha says how early each spot shows as one
comes near, so that the edge of what is known is ragged). book/map.json says where on the pages the world lies, and what
names go where: the game writes those itself, once their place has been seen.
"""

import json
import math
import random
import sys

sys.path.insert(0, "tools")
import cairocffi as cairo  # noqa: E402
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import hill  # noqa: E402
import land  # noqa: E402
import south  # noqa: E402
import town  # noqa: E402
from book_art import BLUE, GOLD, GREEN, INK, KEPT, OUT, RED, TAU, WHITE, H, Page, W, blur, initial, layer, noise, outline  # noqa: E402

THATCH, TILE, SHINGLE, LIME, WOOD, STONE = (0.80, 0.66, 0.36), (0.70, 0.33, 0.22), (0.50, 0.44, 0.36), (0.93, 0.88, 0.76), (0.62, 0.48, 0.32), (0.72, 0.70, 0.64)
WATER, LEAF, FIR, WHEAT, SOIL, ROAD = (0.42, 0.56, 0.62), (0.50, 0.56, 0.28), (0.30, 0.42, 0.27), (0.86, 0.70, 0.32), (0.62, 0.48, 0.34), (0.90, 0.80, 0.60)
# How each building is drawn: height of the wall, of the roof above it, roof, walls, how far its ends are hipped, timbers.
LOOK = dict(
    cottage_a=(2.4, 3.0, THATCH, LIME, 1.2, True), cottage_b=(2.4, 2.8, THATCH, LIME, 0, True), cottage_c=(2.4, 2.9, SHINGLE, WOOD, 0, False),
    cottage_d=(2.4, 2.8, THATCH, WOOD, 0, False), farmhouse=(2.6, 3.4, THATCH, LIME, 1.6, True), inn=(5.2, 4.0, TILE, LIME, 0, True),
    barn_a=(3.2, 3.6, THATCH, WOOD, 0, False), barn_b=(2.6, 2.8, SHINGLE, WOOD, 0, False), stable=(2.4, 2.2, SHINGLE, WOOD, 0, False),
    shed=(1.8, 1.2, SHINGLE, WOOD, 0, False), coop=(1.0, 0.8, SHINGLE, WOOD, 0, False), church=(5.4, 5.0, TILE, STONE, 0, False),
    smithy=(2.8, 3.0, SHINGLE, STONE, 0, False), mill=(4.2, 3.4, SHINGLE, STONE, 0, True), mage_house=(3.4, 3.4, SHINGLE, STONE, 0, False),
)


class Chart:
    """Ink and washes on two sheets, over a part of the page. What stands in front hides what is behind it."""

    def __init__(self, page, x0, z0, scale, box, seed):
        self.page, self.x0, self.z0, self.k, self.box = page, x0, z0, scale, box
        self.r = random.Random(seed)
        (self.si, self.i), (self.sw, self.w) = page.pen(), page.pen()
        for c in (self.i, self.w):
            c.rectangle(*box)
            c.clip()

    def at(self, x, z):
        return self.box[0] + (x - self.x0) * self.k, self.box[1] + (z - self.z0) * self.k

    def j(self, a=1.0):
        return self.r.uniform(-a, a)

    @staticmethod
    def shape(c, pts, close=True):
        c.new_path()
        for n, p in enumerate(pts):
            (c.line_to if n else c.move_to)(*p)
        if close:
            c.close_path()

    def clear(self, pts):
        for c in (self.i, self.w):
            c.save()
            c.set_operator(cairo.OPERATOR_CLEAR)
            self.shape(c, pts)
            c.fill()
            c.restore()

    def paint(self, pts, col, a=0.55):
        self.w.set_source_rgba(*col, a)
        self.shape(self.w, pts)
        self.w.fill()

    def line(self, pts, w=2.0, close=False, a=1.0):
        self.i.set_source_rgba(*INK, a)
        self.i.set_line_width(w)
        self.shape(self.i, pts, close)
        self.i.stroke()

    def blot(self, pts=None):
        self.i.set_source_rgb(*INK)
        if pts:
            self.shape(self.i, pts)
        self.i.fill()

    def solid(self, pts, col, a=0.6, w=2.2):
        self.clear(pts)
        self.paint(pts, col, a)
        self.line(pts, w, True)

    # --- things that grow and stand

    def fir(self, x, y, h):
        w = h * 0.30
        self.clear([(x - w, y), (x, y - h), (x + w, y)])
        left, right = [], []
        for k in range(4):
            t = k / 4
            yy = y - h * (1 - t)
            left += [(x - w * (t + 0.02) * 0.9, yy), (x - w * (t + 0.36), yy + h * 0.23)]
            right += [(x + w * (t + 0.02) * 0.9, yy), (x + w * (t + 0.36), yy + h * 0.23)]
        self.paint(left + right[::-1], FIR, 0.42)
        self.line(left, 1.7)
        self.line(right, 2.3)
        for k in range(1, 4):
            t = k / 4
            yy = y - h * (1 - t) + h * 0.12
            self.line([(x + 1, yy - h * 0.06), (x + w * (t + 0.10), yy + h * 0.05)], 1.5)
            self.line([(x + 1, yy + h * 0.02), (x + w * (t * 0.7), yy + h * 0.09)], 1.3)
        self.line([(x, y - h * 0.02), (x, y + h * 0.10)], 2.4)

    def broad(self, x, y, h, col=LEAF):
        r, cy, n = h * 0.40, y - h * 0.60, 9
        pts = []
        for k in range(n):
            for q in range(5):
                u = k * TAU / n + 0.3 + q / 5 * TAU / n
                b = r * (1 + 0.13 * math.sin(q / 5 * math.pi))
                pts.append((x + math.cos(u) * b * 1.08, cy + math.sin(u) * b * 0.95))
        self.clear(pts)
        self.clear([(x - 3, cy), (x + 3, cy), (x + 3, y), (x - 3, y)])
        self.paint(pts, col, 0.55)
        self.line(pts, 2.0, True)
        for s in (-1, 1):
            self.line([(x + 2 * s, cy + r * 0.9), (x + 2.5 * s, y)], 2)
        for k in range(4):
            t = -0.5 + k * 0.42
            self.line([(x + math.cos(t) * r * 0.55, cy + math.sin(t) * r * 0.62), (x + math.cos(t + 0.25) * r * 0.92, cy + math.sin(t + 0.25) * r * 0.80)], 1.5)

    def hill(self, x, y, w, h):
        """A mountain as they drew them: one good outline, and shading down the side away from the sun."""
        rise = lambda t: h * (1 - (abs(t - 0.46) / (0.46 if t < 0.46 else 0.54)) ** 1.25)
        P = []
        for q in range(16):
            t = q / 15
            inner = 0.05 < abs(t - 0.46) * 2 < 0.9
            P.append((x - w / 2 + w * t + self.j(w * 0.008), y - rise(t) * (1 - 0.10 * math.sin(q * 2.1) * inner) + self.j(h * 0.012)))
        self.clear(P + [(x + w / 2, y + 4), (x - w / 2, y + 4)])
        g = cairo.LinearGradient(x, y - h, x, y)
        for at, a in ((0, 0.42), (0.55, 0.15), (1, 0)):
            g.add_color_stop_rgba(at, 0.55, 0.52, 0.44, a)
        self.w.set_source(g)
        self.shape(self.w, P)
        self.w.fill()
        self.line(P, 2.6)
        n = int(w / 11)
        for q in range(n):
            t = 0.49 + 0.49 * q / n
            xx, yy = x - w / 2 + w * t, y - rise(t)
            l = rise(t) * 0.62 * (0.65 + 0.35 * self.r.random())
            self.line([(xx, yy + 3), (xx + l * 0.16 + self.j(1.5), yy + l * 0.5), (xx + l * 0.10 + self.j(2), yy + l)], 1.6, a=0.85)
        tx, ty = P[7]
        self.line([(tx, ty), (tx - w * 0.03, ty + h * 0.22), (tx + w * 0.02, ty + h * 0.40), (tx - w * 0.02, ty + h * 0.62)], 1.8, a=0.8)
        for q in range(3):
            t = 0.12 + 0.09 * q
            self.line([(x - w / 2 + w * t, y - rise(t) + 5), (x - w / 2 + w * t - 2, y - rise(t) * 0.55)], 1.2, a=0.55)

    def house(self, x, z, yaw, hw, hd, look, scale, plain=False, shed=False, pen=2.4):
        """Seen from above and a bit to the south: the plan keeps its shape and heights go up the page."""
        wall, rise, roof, walls, hip, timber = look
        k, (X, Y), c, q = self.k * scale, self.at(x, z), math.cos(yaw), math.sin(yaw)
        P = lambda a, b, h=0: (X + (c * a + q * b) * k, Y + (-q * a + c * b) * k * 0.86 - h * k * 0.92)
        C = [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]
        self.paint([(px + 0.55 * wall * k, py + 0.25 * wall * k) for px, py in (P(a * 1.04, b * 1.06) for a, b in C)], (0.30, 0.24, 0.20), 0.30)
        base, top = [P(a, b) for a, b in C], [P(a, b, wall) for a, b in C]
        hull = cv2.convexHull(np.array(base + top + [P(-hw + hip, 0, wall + rise), P(hw - hip, 0, wall + rise)], np.float32)).reshape(-1, 2)
        self.clear([tuple(map(float, p)) for p in hull])
        for n in range(4):  # the walls that face the reader
            i, j = n, (n + 1) % 4
            nx, nz = ((0, -1), (1, 0), (0, 1), (-1, 0))[n]
            wx, wz = c * nx + q * nz, -q * nx + c * nz
            if wz <= 0.02:
                continue
            quad = [base[i], base[j], top[j], top[i]]
            if n in (1, 3) and hip < 0.5:
                quad.insert(3, P(C[i][0], 0, wall + rise))
            self.clear(quad)
            self.paint(quad, (0.16, 0.12, 0.09) if shed else walls, 0.75 if shed else 0.55)
            if (wx > 0.15 or wz < 0.5) and not shed:
                self.paint(quad, (0.45, 0.36, 0.28), 0.28)
            self.line(quad, pen, True)
            L = math.dist(base[i], base[j])
            on = lambda u, h: (base[i][0] + (base[j][0] - base[i][0]) * u, base[i][1] + (base[j][1] - base[i][1]) * u - h * k * 0.92)
            if timber and not plain and L > 22:
                for u in np.linspace(0, 1, max(3, int(L / 15) + 1))[1:-1]:
                    self.line([on(u, 0), on(u, wall)], 1.5)
                self.line([on(0, wall * 0.5), on(1, wall * 0.5)], 1.4)
            if n == 2 and not shed and L > 24:
                self.blot([on(0.44, 0), on(0.56, 0), on(0.56, wall * 0.72), on(0.44, wall * 0.72)])
                if L > 40:
                    for u in (0.2, 0.8):
                        self.blot([on(u - 0.045, wall * 0.38), on(u + 0.045, wall * 0.38), on(u + 0.045, wall * 0.72), on(u - 0.045, wall * 0.72)])
        e = 0.35
        out = hip - (e if hip < 0.5 else 0)
        ra, rb = P(-hw + out, 0, wall + rise), P(hw - out, 0, wall + rise)
        ea = lambda a, b: P(a * (1 + e / hw), b * (1 + e / hd * 1.2), wall - 0.25)
        slopes = [([ea(-hw, -hd), ea(hw, -hd), rb, ra], (0, -1)), ([ea(hw, hd), ea(-hw, hd), ra, rb], (0, 1))]
        if hip >= 0.5:
            slopes += [([ea(hw, -hd), ea(hw, hd), rb], (1, 0)), ([ea(-hw, hd), ea(-hw, -hd), ra], (-1, 0))]
        way = lambda n: (c * n[0] + q * n[1], -q * n[0] + c * n[1])
        for poly, n in sorted(slopes, key=lambda g: way(g[1])[1]):
            wx, wz = way(n)
            if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1])) <= 0:
                continue
            self.clear(poly)
            self.paint(poly, roof, 0.72)
            dark = wx * 0.7 + max(wz, 0) * 0.12 > 0.12
            if dark:
                self.paint(poly, (0.32, 0.22, 0.16), 0.30)
            self.line(poly, pen, True)
            A, B, D, E = (poly + [poly[-1]])[:4]
            m = max(3, int(math.dist(A, B) / (5.2 if dark else 9)))
            mix = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            for g in range(1, m):
                p0, p1 = mix(A, B, g / m), mix(E, D, g / m)
                self.line([p0, mix(p0, p1, self.r.uniform(*((0.7, 1.0) if dark else (0.35, 0.95))))], 1.4 if dark else 1.2, a=0.8)

    def tower(self, X, Y, r, h, cap, cross=False):
        self.solid([(X - r, Y), (X + r, Y), (X + r, Y - h), (X - r, Y - h)], STONE, 0.6, 2.4)
        self.paint([(X + r * 0.2, Y), (X + r, Y), (X + r, Y - h), (X + r * 0.2, Y - h)], (0.4, 0.33, 0.28), 0.35)
        x = X + r * 0.25
        while x < X + r:
            self.line([(x, Y - 2), (x, Y - h + 2)], 1.2, a=0.7)
            x += 3.4
        self.solid([(X - r * 1.25, Y - h), (X + r * 1.25, Y - h), (X, Y - h - cap)], SHINGLE, 0.75, 2.4)
        self.paint([(X + r * 0.2, Y - h), (X + r * 1.25, Y - h), (X, Y - h - cap)], (0.3, 0.2, 0.15), 0.35)
        for g in range(5):
            self.line([(X + r * 1.25 * (0.1 + g * 0.2), Y - h - 1), (X + 1, Y - h - cap * 0.86)], 1.2, a=0.7)
        self.blot([(X - r * 0.22, Y - h * 0.72), (X + r * 0.22, Y - h * 0.72), (X + r * 0.22, Y - h * 0.48), (X - r * 0.22, Y - h * 0.48)])
        if cross:
            t = Y - h - cap
            self.line([(X, t), (X, t - 17)], 2.6)
            self.line([(X - 6, t - 11), (X + 6, t - 11)], 2.6)

    def fence(self, pts, gap=13, stone=False):
        P = [self.at(*p) for p in pts]
        for a, b in zip(P, P[1:] + P[:1]):
            self.line([a, b], 1.5)
            if stone:
                self.line([(a[0], a[1] + 5), (b[0], b[1] + 5)], 2.4)
            n = max(1, int(math.dist(a, b) / gap))
            for i in range(n + 1):
                x, y = a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n
                self.line([(x, y), (x, y + 5)] if stone else [(x, y + 3), (x, y - 6)], 1.4 if stone else 2.0)

    def field(self, poly, kind):
        P = np.array([self.at(*p) for p in poly], np.float32)
        own = [tuple(map(float, p)) for p in P]
        self.paint(own, {"wheat": WHEAT, "soil": SOIL, "stubble": (0.86, 0.76, 0.5)}[kind], 0.42)
        inside = lambda x, y: cv2.pointPolygonTest(P, (float(x), float(y)), True) > 4
        if kind == "soil":  # furrows
            d, m = P[1] - P[0], P.mean(0)
            c, q = d / np.hypot(*d)
            for off in np.arange(-900, 900, 9.5):
                run = []
                for t in np.arange(-900, 908, 8):
                    x, y = m[0] + c * t - q * off, m[1] + q * t + c * off + 1.2 * math.sin(t * 0.05 + off)
                    if t < 900 and inside(x, y):
                        run.append((float(x), float(y)))
                        continue
                    if len(run) > 1:
                        self.line(run, 1.4, a=0.75)
                    run = []
        else:
            gx, gy = (13, 15) if kind == "wheat" else (17, 14)
            (x0, y0), (x1, y1) = P.min(0), P.max(0)
            for n, y in enumerate(np.arange(y0, y1, gy)):
                for x in np.arange(x0 + n % 2 * gx / 2, x1, gx):
                    a, b = float(x) + self.j(2), float(y) + self.j(2)
                    if not inside(a, b):
                        continue
                    if kind == "wheat":
                        self.line([(a, b + 4), (a + 1, b - 6)], 1.4, a=0.8)
                        self.line([(a + 1, b - 3), (a + 4, b - 7)], 1.3, a=0.8)
                        self.line([(a + 0.5, b - 1), (a - 3, b - 6)], 1.3, a=0.8)
                    else:
                        self.line([(a - 3, b), (a - 3, b - 4)], 1.2, a=0.7)
                        self.line([(a + 1, b), (a + 1, b - 4)], 1.2, a=0.7)
        self.line(own, 2.0, True)

    def river(self, z0, z1, least=0.0):
        z = np.arange(z0, z1, 1.5)
        m, w = land.stream(z), np.maximum(land.width(z) * 1.15, least)
        d = np.gradient(m, z)
        n = np.c_[np.ones_like(d), -d] / np.hypot(1, d)[:, None]
        mid = np.c_[m, z]
        a, b = ([self.at(*q) for q in mid + s * n * w[:, None]] for s in (-1, 1))
        self.clear(a + b[::-1])
        self.paint(a + b[::-1], WATER, 0.75)
        self.line(a, 2.6)
        self.line(b, 2.6)
        for off in (-0.35, 0.3):
            i = 0
            while i < len(z) - 14:
                e = i + self.r.randint(6, 13)
                self.line([self.at(*v) for v in mid[i:e] + n[i:e] * (w[i:e] * off)[:, None]], 1.3, a=0.65)
                i = e + self.r.randint(5, 14)

    def roads(self, ways):
        ways = [(half, town.smooth_way(w)) for half, w in ways]
        sides = []
        for half, q in ways:
            d = np.gradient(q, axis=0)
            n = np.c_[-d[:, 1], d[:, 0]] / np.hypot(*d.T)[:, None]
            sides.append([[self.at(*v) for v in q + s * n * half] for s in (-1, 1)])
        for a, b in sides:
            self.line(a, 2.2)
            self.line(b, 2.2)
        for a, b in sides:
            self.clear(a[1:-1] + b[1:-1][::-1])
            self.paint(a + b[::-1], ROAD, 0.45)
        for _, q in ways:
            i = 4
            while i < len(q) - 6:
                e = i + self.r.randint(3, 6)
                self.line([self.at(*v) for v in q[i:e]], 1.2, a=0.4)
                i = e + self.r.randint(4, 9)

    def pond(self):
        x, z, a, b = town.POND
        t = np.linspace(0, TAU, 40)[:-1]
        self.solid([self.at(x + math.cos(u) * a * (1 + 0.08 * math.sin(3 * u)), z + math.sin(u) * b * (1 + 0.07 * math.cos(4 * u))) for u in t], WATER, 0.75, 2.4)
        X, Y = self.at(x, z)
        w = a * self.k
        for k in (-1, 0, 1):
            self.line([(X - w * 0.45, Y + k * 9), (X - w * 0.1, Y + k * 9 - 3), (X + w * 0.35, Y + k * 9)], 1.4, a=0.7)

    def trees(self, x0, x1, z0, z1, gap, ok, seed):
        """Places for trees, no two closer than gap metres."""
        r = np.random.default_rng(seed)
        P = np.c_[r.uniform(x0, x1, 60000), r.uniform(z0, z1, 60000)]
        P, grid = P[ok(P[:, 0], P[:, 1])], {}
        for x, z in P:
            i, j = int(x // gap), int(z // gap)
            if not any((x - a) ** 2 + (z - b) ** 2 < gap * gap for u in (-1, 0, 1) for v in (-1, 0, 1) for a, b in grid.get((i + u, j + v), ())):
                grid.setdefault((i, j), []).append((x, z))
        return [p for g in grid.values() for p in g]

    def onto(self):
        """Wash first, then ink."""
        A, col = layer(self.sw)
        pool = np.clip(A - blur(A, 5), 0, 1)
        k = np.clip(A * (0.80 + 0.12 * noise(H, W, 46, 5) + 0.06 * noise(H, W, 2.4, 6)) + pool * 0.75, 0, 1)[..., None] * 0.92
        self.page.p = self.page.p * (1 - k * (1 - np.clip(np.where(A[..., None] > 1e-3, col, 1) * 1.02, 0, 1)))
        self.page.on(layer(self.si)[0] * 0.94, INK)


# --- what is round the map --------------------------------------------------------------------


def frame(p, x, y, w, h, nx, ny):
    """Painted all round, but it stops for the heading: nx along the top, ny down the side."""
    s, c = p.pen()
    c.set_source_rgb(*INK)
    for d, l in ((0, 4.5), (34, 2.2), (42, 3.4)):
        for q, at in enumerate(((x + nx, y + d), (x + w - d, y + d), (x + w - d, y + h - d), (x + d, y + h - d), (x + d, y + ny))):
            (c.line_to if q else c.move_to)(*at)
        c.set_line_width(l)
        c.stroke()
    p.put(s)
    (sg, g), (s, c) = p.pen(), p.pen()
    for ax, ay, bx, by in ((x + nx + 36, y + 17, x + w - 34, y + 17), (x + 34, y + h - 17, x + w - 34, y + h - 17), (x + 17, y + ny + 36, x + 17, y + h - 34), (x + w - 17, y + 34, x + w - 17, y + h - 34)):
        L = math.hypot(bx - ax, by - ay)
        m = max(2, round(L / 92))
        ux, uy, d = (bx - ax) / L, (by - ay) / L, L / m
        for i in range(m):
            q = g if i % 2 else c
            q.set_line_cap(cairo.LINE_CAP_BUTT)
            q.set_line_width(26)
            q.set_source_rgb(*(RED, GOLD, BLUE, GOLD)[i % 4])
            q.move_to(ax + ux * (i * d + 2), ay + uy * (i * d + 2))
            q.line_to(ax + ux * ((i + 1) * d - 2), ay + uy * ((i + 1) * d - 2))
            q.stroke()
    p.put(sg, gold=True)
    p.put(s)
    s, c = p.pen()
    for a, b in ((x + nx + 17, y + 17), (x + 17, y + ny + 17), (x + w - 17, y + 17), (x + 17, y + h - 17), (x + w - 17, y + h - 17)):
        c.rectangle(a - 19, b - 19, 38, 38)
        outline(c, GOLD, 3)
    p.put(s, gold=True)


def rose(p, cx, cy, r):
    s, c = p.pen()
    c.set_source_rgb(*INK)
    for q, l in ((0.62, 2.0), (0.70, 3.0)):
        c.arc(cx, cy, r * q, 0, 7)
        c.set_line_width(l)
        c.stroke()
    for k in range(32):
        t, b = k * math.pi / 16, 0.76 if k % 2 else 0.80
        c.move_to(cx + math.cos(t) * r * 0.70, cy + math.sin(t) * r * 0.70)
        c.line_to(cx + math.cos(t) * r * b, cy + math.sin(t) * r * b)
        c.set_line_width(2)
        c.stroke()
    for first, long, wide, cols in ((math.pi / 4, 0.56, 0.13, (BLUE, WHITE)), (0, 1.0, 0.17, (RED, GOLD))):
        for k in range(4):
            t = k * math.pi / 2 + first - math.pi / 2
            for side, col in zip((-1, 1), cols):
                u = t + side * math.pi / 4
                c.new_path()
                c.move_to(cx, cy)
                c.line_to(cx + math.cos(u) * r * wide * 1.25, cy + math.sin(u) * r * wide * 1.25)
                c.line_to(cx + math.cos(t) * r * long, cy + math.sin(t) * r * long)
                c.close_path()
                outline(c, col, 2.2)
    c.arc(cx, cy, r * 0.07, 0, 7)
    outline(c, GOLD, 2.2)
    p.put(s)
    p.text(cx, cy - r * 1.10, "N", "uncial", int(r * 0.42), RED, "m")


def heading(p, bare, x, y, s, first, rest, ground, letter, seed, room):
    k = np.zeros((H, W), np.float32)
    k[int(y) - 10 : int(y + s) + 26, int(x) - 10 : int(x + room)] = 1
    k = blur(k, 16)[..., None]
    p.p = p.p * (1 - k) + bare * k
    initial(p, x, y, s, first, ground, letter, seed)
    p.text(x + s + 26, y + s * 0.80, rest, "title", 196, INK)


def plot(s, corners):
    """A kitchen garden."""
    P = np.array([s.at(*q) for q in corners], np.float32)
    s.paint([tuple(map(float, q)) for q in P], (0.52, 0.56, 0.34), 0.35)
    m = P.mean(0)
    for u in (-0.5, 0, 0.5):
        a, b = (m + (P[0] - P[3]) * u * 0.55 + (P[1] - P[0]) * e for e in (-0.36, 0.36))
        n = max(2, int(math.dist(a, b) / 8))
        for i in range(n + 1):
            q = a + (b - a) * i / n
            s.i.arc(float(q[0]) + s.j(), float(q[1]) + s.j(), 1.9, 0, 7)
            s.i.set_source_rgba(*INK, 0.7)
            s.i.fill()


def lake(s):
    """The lake with its reeds, the poppies above it, and the fisherman's hut."""
    shore = [s.at(*q) for q in south.shore()[::4]]
    s.solid(shore, WATER, 0.78, 2.8)
    r = random.Random(12)
    for _ in range(46):
        x, z = r.uniform(-40, 156), r.uniform(815, 995)
        if south.at("lake", x, z) > -13:
            continue
        X, Y = s.at(x, z)
        w = r.uniform(9, 17)
        s.line([(X - w, Y), (X - w * 0.45, Y - 3.2), (X, Y), (X + w * 0.45, Y - 3.2), (X + w, Y)], 1.4, a=0.6)
    for x, z in south.shore()[::11]:
        if land.noise(x, z, 31, 460) > 0.0 and math.hypot(x - south.JETTY[0], z - south.JETTY[1]) > 22:
            X, Y = s.at(x, z)
            for d in (-4, 0, 4):
                s.line([(X + d, Y + 4), (X + d * 1.5, Y - 9 + abs(d) * 0.6)], 1.4, a=0.85)
    for _ in range(130):
        x, z = r.gauss(south.MEADOW[0], 11), r.gauss(south.MEADOW[1], 15)
        if south.meadow(np.array([x]), np.array([z]))[0] > 0.2 and south.at("lake", x, z) > 3 and south.at("road", x, z) > 2:
            X, Y = s.at(x, z)
            s.w.set_source_rgba(0.80, 0.16, 0.10, 0.85)
            s.w.new_path()
            s.w.arc(X, Y, r.uniform(2.6, 4.0), 0, 7)
            s.w.fill()
            s.line([(X, Y + 2), (X + r.uniform(-1, 1), Y + 7)], 1.2, a=0.6)
    a, b = s.at(south.JETTY[0] - 1, south.JETTY[1]), s.at(south.JETTY[0] + 15, south.JETTY[1] - 1)
    s.solid([(a[0], a[1] - 3), (b[0] + 6, b[1] - 3), (b[0] + 6, b[1] + 3), (a[0], a[1] + 3)], WOOD, 0.8, 2.0)


def valley(p, chart):
    s = chart
    z1 = s.z0 + s.box[3] / s.k
    s.river(s.z0, z1 + 5, 5.2)
    lake(s)
    z = np.arange(-300, 232, 1.0)
    s.i.set_dash([13, 9])
    s.line([s.at(a, b) for a, b in zip(land.path(z), z)], 4.2)
    s.i.set_dash([])
    s.roads([(3.6, w) for n, (_, _, w) in town.STREETS.items() if n not in ("yard", "south")] + [(3.6, town.STREETS["south"][2][:-2] + south.ROADS["road"][2] + [hill.spot(0, -86)]), (2.2, south.ROADS["track"][2])])
    for kind, f in town.FIELDS:
        s.field(f, kind)
    for kind, f in hill.FIELDS:
        s.field(f, kind)
    s.pond()

    def ok(x, z):
        c = np.clip(z, -330, 1700)
        return (land.clearing(x, z) < 0.45) & (np.abs(x - land.stream(c)) > 12) & (_out(x, z) < 300 + 14 * np.sin(x * 0.05 + z * 0.03)) & (np.abs(x - land.path(c)) > 9 * (z < 240)) & (south.at("lake", x, z) > 9) & (south.at("road", x, z) > 7) & (hill.at("wall", x, z) > 16)

    items = [(q[1], "fir", q) for q in s.trees(-420, 400, -420, z1, 26, ok, 3)] + [(t[2], "broad", t[1:3]) for t in town.TREES]
    items += [(b[2], "house", b) for b in town.BUILDINGS if b[0] not in ("shed", "coop")]
    items += [(south.HUT[1], "house", ("shed", south.HUT[0] - 4, *south.HUT[1:]))]
    for _, kind, t in sorted(items, key=lambda q: q[0]):
        if kind != "house":
            X, Y = s.at(*t)
            s.fir(X, Y + 8, 32 + s.j(5)) if kind == "fir" else s.broad(X, Y + 6, 23)
            continue
        kit, x, z, yaw = t
        s.house(x, z, yaw, *town.SIZES[kit], LOOK[kit], 4.6 if kit == "shed" else 3.0 if kit in ("church", "inn", "mill", "smithy", "mage_house") else 2.1, True, kit == "smithy", 1.8)
        X, Y = s.at(x, z)
        if kit == "church":
            s.tower(X - 27, Y + 7, 10, 45, 40, True)
        elif kit == "mage_house":
            s.tower(X + 16, Y + 8, 8.5, 37, 29)
    walled(s)


def walled(s):
    """The town on the hill, small: its wall and towers from behind to in front, and its houses between them."""
    flat = lambda q: s.at(*hill.spot(*q))
    s.clear([flat(q) for q in hill.CLOSED])
    s.paint([flat(q) for q in hill.CLOSED], (0.80, 0.72, 0.55), 0.35)

    def wall(a, b):
        (ax, ay), (bx, by) = flat(a), flat(b)
        s.solid([(ax, ay), (bx, by), (bx, by - 11), (ax, ay - 11)], STONE, 0.6, 2.0)
        for i in range(1, max(2, int(math.dist((ax, ay), (bx, by)) / 6))):
            t = i / max(2, int(math.dist((ax, ay), (bx, by)) / 6))
            x, y = ax + (bx - ax) * t, ay + (by - ay) * t - 11
            s.line([(x, y), (x, y - 3)], 2.2)

    items = [(max(a[1], b[1]) - 1, "wall", (a, b)) for a, b in hill.RUNS] + [(q[1], "round", q) for q in hill.TOWERS + hill.KEEP]
    items += [(q[1][1], "house", q) for q in hill.MARKET + hill.houses()[::2]] + [(hill.LORDS[0][1][1], "keep", hill.LORDS[0][1]), (hill.CHURCH[1][1], "church", hill.CHURCH[1]), (hill.GATE[1], "gate", hill.GATE)]
    for _, kind, q in sorted(items, key=lambda v: v[0]):
        if kind == "wall":
            wall(*q)
        elif kind == "round":
            X, Y = flat(q)
            s.tower(X, Y + 2, 4.6, 17, 9)
        elif kind == "gate":
            X, Y = flat(q)
            for d in (-7, 7):
                s.tower(X + d, Y + 3, 5.4, 21, 14)
            s.blot([(X - 2.6, Y + 3), (X + 2.6, Y + 3), (X + 2.6, Y - 7), (X - 2.6, Y - 7)])
        elif kind == "keep":
            X, Y = flat(q)
            s.tower(X, Y + 5, 10, 40, 20)
        elif kind == "church":
            X, Y = flat(q)
            s.tower(X, Y + 4, 5.5, 24, 26, True)
        else:
            name, at, wide, deep, yaw = q[:5]
            s.house(*hill.spot(*at), yaw, wide / 2, deep / 2, (3.4 if name.startswith("market") else 2.6, 3.4, TILE, LIME, 0, False), 1.25, True, False, 1.5)


def _out(x, z):
    """How far from the line down the middle of the world, as the map has it."""
    return np.hypot(x, z - np.clip(z, 0, 1560))


def mountains(s):
    """They can be seen from anywhere, so they are on the map from the start, bigger the higher they are."""
    z1 = s.z0 + s.box[3] / s.k
    r = np.random.default_rng(5)
    X, Z = np.meshgrid(np.arange(-820, 800, 119), np.arange(-600, z1 + 100, 99))
    X[1::2] += 47
    X, Z = X + r.uniform(-22, 22, X.shape), Z + r.uniform(-18, 18, X.shape)
    all_ = []
    for x, z in zip(X.ravel(), Z.ravel()):
        o = math.hypot(x, max(0.0, abs(z - 780) - 780))
        if o > 305 and abs(x - float(land.stream(np.clip(z, -330, 1700)))) > (90 if z > 0 else -1) and not (z < -215 and x > -30):
            g = min(1.0, max(0.12, (o - 300) / 210))
            a, b = s.at(x, z)
            all_.append((b + 30, a, 104 + 92 * g, 44 + 92 * g * (1.2 if z < -200 else 1.0)))
    for x, z, w, h in ((168, -318, 520, 300), (20, -290, 250, 150), (330, -292, 230, 190), (90, -262, 230, 130), (262, -252, 250, 150), (180, -226, 200, 96), (352, -214, 190, 120), (40, -232, 170, 74)):
        # The one that is always in sight, and those about it, stand where they look well.
        a, b = s.box[0] + (x + 392) * 1.824, s.box[1] + (z + 432) * 1.824
        all_.append((b + 44, a, w, h))
    for y, x, w, h in sorted(all_):
        s.hill(x, y, w, h)


def streets(p, chart):
    s = chart
    z1 = s.z0 + s.box[3] / s.k
    for kind, f in town.FIELDS:
        s.field(f, kind)
    for f, _, _ in town.PADDOCKS:
        s.fence(f)
        P = np.array([s.at(*q) for q in f], np.float32)
        s.paint([tuple(map(float, q)) for q in P], (0.62, 0.66, 0.38), 0.20)
        for _ in range(26):
            x, y = s.r.uniform(float(P[:, 0].min()), float(P[:, 0].max())), s.r.uniform(float(P[:, 1].min()), float(P[:, 1].max()))
            if cv2.pointPolygonTest(P, (x, y), True) > 10:
                for d in (-4, 0, 4):
                    s.line([(x + d, y), (x + d * 1.6, y - 7)], 1.3, a=0.6)
    s.river(s.z0 - 4, z1 + 4)
    s.roads([(half * 1.05, w) for half, _, w in town.STREETS.values()] + [(2.4, south.ROADS["road"][2][1:4])])
    s.pond()
    X, Y = s.at(*town.BRIDGE[:2])
    s.solid([(X - 44, Y - 13), (X + 44, Y - 13), (X + 44, Y + 13), (X - 44, Y + 13)], WOOD, 0.7, 2.6)
    for i in range(1, 11):
        s.line([(X - 44 + 8 * i, Y - 13), (X - 44 + 8 * i, Y + 13)], 1.4)
    for corners, _, _ in town.gardens():
        s.fence(corners, 9)
        plot(s, corners)
    s.fence(town.CHURCHYARD, 9, True)
    s.fence(town.YARD, 10)
    items = [(b[2], "house", b) for b in town.BUILDINGS] + [(t[2], "broad", t) for t in town.TREES]
    for poly, gap in town.ORCHARDS:
        P = np.array(poly, np.float32)
        a, b = P.min(0), P.max(0)
        for z in np.arange(b[1] - 2, a[1], -gap * 1.25):
            for x in np.arange(a[0] + 2, b[0], gap * 1.25):
                if cv2.pointPolygonTest(P, (float(x), float(z)), True) > 1 and not any(abs(x - h[1]) < 12 and -9 < z - h[2] < 17 for h in town.BUILDINGS):
                    items.append((z, "fruit", ("", x, z)))
    items += [(z, "bush", ("", x, z)) for h in town.HEDGES for x, z in town.smooth_way(h)[::4]]
    ok = lambda x, z: (town.open_land(x, z) < 0.5) & (np.abs(x - land.stream(z)) > 8) & (town.at("street", x, z) > 4) & (south.at("road", x, z) > 4)
    items += [(q[1], "fir", ("", *q)) for q in s.trees(-200, 112, 226, z1 + 4, 7.4, ok, 8)]
    items += [(t[2], t[0], t) for t in town.THINGS if t[0] in ("well", "stall_a", "stall_b", "stall_c", "runestone", "target", "haystack")]
    for _, kind, t in sorted(items, key=lambda q: q[0]):
        X, Y = s.at(float(t[1]), float(t[2]))
        if kind == "fir":
            s.fir(X, Y + 10, 48 + s.j(8))
        elif kind == "broad":
            s.broad(X, Y + 10, 64)
        elif kind == "fruit":
            s.broad(X, Y + 6, 30, (0.58, 0.60, 0.30))
        elif kind == "bush":
            s.broad(X, Y + 4, 19)
        elif kind == "house":
            kit, x, z, yaw = t
            s.house(x, z, yaw, *town.SIZES[kit], LOOK[kit], 1.32, False, kit == "smithy")
            if kit == "church":
                s.tower(X - 74, Y + 16, 22, 84, 74, True)
            elif kit == "mage_house":
                s.tower(X + 34, Y + 20, 19, 72, 52)
            elif kit == "mill":
                a, b = s.at(town.MILL_WHEEL[0] - 1.6, town.MILL_WHEEL[1] + 3)
                c = s.i
                c.save()
                c.translate(a, b - 14)
                c.scale(0.55, 1)
                c.set_source_rgb(*INK)
                for r, l in ((27, 3.4), (21, 1.8)):
                    c.new_path()
                    c.arc(0, 0, r, 0, 7)
                    c.set_line_width(l)
                    c.stroke()
                for g in range(8):
                    c.move_to(0, 0)
                    c.line_to(math.cos(g * math.pi / 4) * 30, math.sin(g * math.pi / 4) * 30)
                    c.set_line_width(2.4)
                    c.stroke()
                c.restore()
        elif kind == "well":
            s.solid([(X - 11, Y - 4), (X + 11, Y - 4), (X + 9, Y + 9), (X - 9, Y + 9)], STONE)
            for d in (-10, 10):
                s.line([(X + d, Y - 4), (X + d, Y - 22)], 2)
            s.solid([(X - 16, Y - 20), (X, Y - 33), (X + 16, Y - 20)], SHINGLE, 0.7)
        elif kind.startswith("stall"):
            s.solid([(X - 15, Y - 16), (X + 15, Y - 16), (X + 18, Y - 4), (X - 18, Y - 4)], RED if kind in ("stall_b", "stall_c") else (0.35, 0.45, 0.6), 0.55)
            for d in (-16, 16):
                s.line([(X + d, Y - 4), (X + d, Y + 9)], 2)
        elif kind == "runestone":
            s.solid([(X - 7, Y + 9), (X - 6, Y - 15), (X + 1, Y - 23), (X + 7, Y - 13), (X + 7, Y + 9)], STONE, 0.6, 2.6)
        elif kind == "target":
            s.i.new_path()
            s.i.arc(X, Y - 4, 9, 0, 7)
            s.i.set_source_rgb(*INK)
            s.i.set_line_width(2.4)
            s.i.stroke()
            s.i.arc(X, Y - 4, 3.4, 0, 7)
            s.i.fill()
        elif kind == "haystack":
            s.solid([(X - 13, Y + 7), (X - 11, Y - 7), (X, Y - 19), (X + 11, Y - 7), (X + 13, Y + 7)], WHEAT, 0.7)
            for d in (-6, 0, 6):
                s.line([(X + d, Y - 6), (X + d * 1.2, Y + 4)], 1.3)


# Names: where, how big, red or not, which way they run from the spot, and the place that has to have been seen.
NAMES = {
    "valley": [("Forest", -150, 110, 80, 0, "m", -40, 118), ("Glade", 14, 46, 64, 0, "l", -13, 38), ("Town", 132, 372, 88, 1, "l", -60, 392), ("Lake", 62, 912, 84, 0, "m", -50, 900)],
    "town": [("Inn", -79, 357, 70, 0, "m", -65, 371), ("Herbs", -134, 317, 64, 0, "m", -134, 346), ("Church", -125, 428, 64, 0, "m", -119, 387), ("Smithy", -20, 374, 70, 0, "m", -29, 387), ("Butcher", -88, 384, 56, 0, "m", -86, 391), ("Mill", 36, 340, 70, 0, "l", 14.6, 352)],
}


def main():
    where = {}
    for name, seed, left, x, scale, corner, room, head, draw in (
        ("valley", 21, True, 196, 0.944, (-746, -400), 700, (150, "V", "alley", GREEN, RED, 4), valley),
        ("town", 22, False, 134, 1386 / 304, (-196, 236), 590, (88, "T", "own", RED, BLUE, 6), streets),
    ):
        box = (x + 42, 222, 1386, 1926)
        page = Page(seed, left)
        bare = page.p.copy()
        if left:
            far = Chart(page, *corner, scale, box, 6)
            mountains(far)
            far.onto()
        blank = page.p.copy()
        chart = Chart(page, *corner, scale, box, 4 if left else 9)
        draw(page, chart)
        chart.onto()
        known = page.p.copy()

        def finish(suffix, p, gold):
            page.p, page.gold[:], page.n = p.copy(), 0, 50
            hx, first, rest, ground, letter, s = head
            heading(page, bare, hx, 136, 250, first, rest, ground, letter, s, room)
            frame(page, x, 180, 1470, 2010, room, 250)
            if not left:
                rose(page, 1375, 1960, 150)
            page.save(name + suffix, gold)

        finish("", blank, True)
        finish("_known", known, False)
        # Ragged: how early each spot shows goes in the alpha.
        ragged = np.clip(0.5 + 0.26 * noise(H, W, 60, seed * 9) + 0.14 * noise(H, W, 20, seed * 9 + 1) + 0.05 * noise(H, W, 6, seed * 9 + 2), 0, 1)
        im = Image.open(OUT / f"{name}_known.webp").convert("RGB")
        im.putalpha(Image.fromarray((cv2.resize(ragged, KEPT, interpolation=cv2.INTER_AREA) * 255).astype(np.uint8)))
        im.save(OUT / f"{name}_known.webp", quality=95, method=6, exact=True)
        k = KEPT[0] / W
        where[name] = dict(corner=corner, box=[v * k for v in box], scale=scale * k, names=[dict(name=n, at=[a, b], size=round(z * k), red=bool(r), run=w, seen=[c, d]) for n, a, b, z, r, w, c, d in NAMES[name]])
    (OUT / "map.json").write_text(json.dumps(where, indent=1) + "\n")


main()
