"""Vellum, ink, gold and ivy: paints the pages of the book the menus are in, and turns the things one can carry into pen
drawings with a thin wash of colour. From the repo root:

    python3 tools/book_art.py            # everything but the map, which is tools/book_map.py

Pages are painted at 1800 x 2400 and kept at two thirds of that. The light on them comes from tools/book_model.py and the
renders the drawings are made from out of tools/things.py, both in tools/cache/book. Anything new to carry only has to be
added to things.py: its drawing makes itself.
"""

import math
import random
import sys
from pathlib import Path

import cairocffi as cairo
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1800, 2400
KEPT = (1200, 1600)
OUT, CACHE = Path("book"), Path("tools/cache/book")
FACE = dict(title="UnifrakturCook-Bold", text="Almendra-Regular", bold="Almendra-Bold", ital="Almendra-Italic", uncial="UncialAntiqua-Regular")
INK = (0.13, 0.075, 0.04)
RED, BLUE, GREEN, GOLD, ROSE, WHITE = (0.62, 0.13, 0.08), (0.13, 0.24, 0.44), (0.23, 0.36, 0.18), (0.80, 0.58, 0.20), (0.72, 0.36, 0.32), (0.95, 0.91, 0.82)
VELLUM = np.array([0.875, 0.795, 0.635], np.float32)
TAU = 2 * math.pi


def blur(a, s):
    return cv2.GaussianBlur(a, (0, 0), s)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(h, w, size, seed):
    n = lambda k: int(k / size) + 4
    g = np.random.default_rng(seed).standard_normal((n(h), n(w))).astype(np.float32)
    s = int(size)
    return cv2.resize(g, (int(n(w) * size), int(n(h) * size)), interpolation=cv2.INTER_CUBIC)[s : s + h, s : s + w]


def font(kind, size):
    return ImageFont.truetype(str(OUT / "fonts" / (FACE[kind] + ".ttf")), size)


# --- the page ------------------------------------------------------------------------------


def vellum(seed, left):
    """Calf skin, scraped thin: cloudy, with pores and veins, and darker where it has been handled."""
    n = lambda s, k: noise(H, W, s, seed * 50 + k)
    v = 1 + 0.030 * n(420, 0) + 0.022 * n(150, 1) + 0.014 * n(48, 2) + 0.010 * n(9, 3) + 0.008 * n(2.2, 4)
    q = np.abs(n(130, 5) + 0.45 * n(50, 6) + 0.2 * n(18, 7))
    v -= 0.030 * np.exp(-((q / 0.035) ** 2)) * step(-0.2, 1.3, n(330, 8))
    r = np.random.default_rng(seed)
    pores = np.zeros((H, W), np.float32)
    pores[r.integers(H, size=9000), r.integers(W, size=9000)] = r.uniform(0.4, 1, 9000)
    v -= 0.055 * np.clip(blur(pores, 1.3) * 8 * step(-0.3, 1.4, n(260, 9)), 0, 1)
    p = VELLUM * v[..., None]
    p *= 1 + n(300, 10)[..., None] * np.array([0.004, -0.004, -0.022], np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    outer = xx if left else W - xx
    edge = np.minimum.reduce([outer, yy, H - yy]) + 10 * n(60, 11) + 16 * n(300, 12)
    p *= 1 - np.clip(np.exp(-np.maximum(edge, -20) / 58), 0, 1.2)[..., None] * np.array([0.085, 0.135, 0.22], np.float32)
    thumb = np.exp(-(((outer - 90) / 210) ** 2 + ((yy - H * 0.93) / 260) ** 2))[..., None]
    p *= 1 - thumb * np.array([0.07, 0.11, 0.17], np.float32)
    for k in range(3):  # a few old spots of damp
        cx, cy, rr = r.uniform(0.1, 0.9) * W, r.uniform(0.05, 0.95) * H, r.uniform(40, 130)
        t = np.hypot(xx - cx, yy - cy) / rr + 0.22 * n(40, 20 + k)
        spot = np.exp(-(((t - 1) / 0.10) ** 2)) * 0.05 + np.where(t < 1, 0.025, 0.0) * step(1.1, 0.9, t)
        p *= 1 - spot[..., None] * np.array([0.6, 1, 1.5], np.float32)
    return np.clip(p, 0, 1).astype(np.float32)


class Page:
    def __init__(self, seed, left):
        self.p, self.gold = vellum(seed, left), np.zeros((H, W), np.float32)
        self.seed, self.left, self.n = seed, left, 0

    def pen(self):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        x = cairo.Context(s)
        x.set_line_cap(cairo.LINE_CAP_ROUND)
        x.set_line_join(cairo.LINE_JOIN_ROUND)
        return s, x

    def put(self, s, gold=False, strength=1.0):
        a, c = layer(s)
        self.on(a * strength, c, gold)

    def on(self, a, col, gold=False):
        """Lays ink or paint down where `a` is. A hand is never quite steady, and ink never quite even."""
        self.n += 1
        k = self.seed * 100 + self.n * 7
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        off = [0.9 * noise(H, W, 60, k + i) + 0.28 * noise(H, W, 6, k + 4 + i) for i in (0, 1)]
        a = cv2.remap(a.astype(np.float32), xx + off[0], yy + off[1], cv2.INTER_LINEAR)
        self.gold = np.maximum(self.gold * (1 - a), a) if gold else self.gold * (1 - a)
        a = (a * np.clip(0.95 + 0.025 * noise(H, W, 5, k + 2) + 0.045 * noise(H, W, 90, k + 3), 0, 1))[..., None]
        self.p = self.p * (1 - a) + np.asarray(col, np.float32) * a

    def text(self, x, y, words, kind, size, col, anchor="l"):
        m = Image.new("L", (W, H))
        ImageDraw.Draw(m).text((x, y), words, fill=255, font=font(kind, size), anchor=anchor + "s")
        self.on(np.asarray(m, np.float32) / 255, col)

    def lit(self):
        """With the light of the scene on it, and the shadow where the leaves dip to the middle of the book."""
        light = np.load(CACHE / ("light_left.npy" if self.left else "light_right.npy"))
        light = cv2.resize(blur(light, 3), (W, H), interpolation=cv2.INTER_CUBIC)
        xx = np.mgrid[0:H, 0:W][1].astype(np.float32)
        u = ((W - xx if self.left else xx) / W * 0.54)[..., None]
        light = light * (1 - 0.50 * np.exp(-u / 0.009) - 0.17 * np.exp(-u / 0.045))
        c = np.where(self.p <= 0.04045, self.p / 12.92, ((self.p + 0.055) / 1.055) ** 2.4)
        g = self.gold[..., None]
        c = c * light * (1 - g * 0.10)
        c = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - 0.055)
        c = np.where(c > 0.86, 0.86 + 0.14 * np.tanh((c - 0.86) / 0.14), c)
        return (np.clip(c - 0.022, 0, 1) ** 1.16 * 1.01).clip(0, 1)

    def save(self, name, gold=True):
        small = lambda a, size: (cv2.resize(a.astype(np.float32), size, interpolation=cv2.INTER_AREA) * 255 + 0.5).clip(0, 255).astype(np.uint8)
        Image.fromarray(small(self.lit(), KEPT)).save(OUT / f"{name}.webp", quality=95, method=6)
        if gold:
            Image.fromarray(small(self.gold, (KEPT[0] // 2, KEPT[1] // 2))).save(OUT / f"{name}_gold.webp", quality=90, method=6)
        print("PAGE", name, flush=True)


def layer(s):
    """What was drawn on a surface: how much of it there is, and its colour."""
    s.flush()
    a = np.frombuffer(s.get_data(), np.uint8).reshape(s.get_height(), s.get_width(), 4).astype(np.float32) / 255
    k = a[..., 3]
    return k.copy(), np.where(k[..., None] > 1e-3, a[..., 2::-1] / np.maximum(k, 1e-3)[..., None], 0)


# --- the border: ivy on hair-thin stems, as they did it in Paris and Prague ------------------


def outline(x, col, line):
    x.set_source_rgb(*col)
    x.fill_preserve()
    x.set_source_rgb(*INK)
    x.set_line_width(line)
    x.stroke()


def leaf(x, cx, cy, a, s, col, line=1.7):
    x.save()
    x.translate(cx, cy)
    x.rotate(a)
    x.scale(s, s)
    x.move_to(0, 0)
    half = ((0.10, 0.30, 0.52, 0.22, 0.62, 0.52), (0.40, 0.58, 0.34, 0.66, 0.27, 0.80), (0.16, 0.86, 0.06, 1.04, 0, 1.30))
    for c in half:
        x.curve_to(-c[0], c[1], -c[2], c[3], -c[4], c[5])
    x.curve_to(0.06, 1.04, 0.16, 0.86, 0.27, 0.80)
    x.curve_to(0.34, 0.66, 0.40, 0.58, 0.62, 0.52)
    x.curve_to(0.52, 0.22, 0.10, 0.30, 0, 0)
    x.close_path()
    x.restore()
    outline(x, col, line)


def bezant(x, cx, cy, r, col, rays=True, line=1.6, a=0.0):
    if rays:
        x.set_source_rgb(*INK)
        x.set_line_width(line * 0.7)
        for k in (-1, 0, 1):
            t = a + k * 0.5
            x.move_to(cx + math.cos(t) * r, cy + math.sin(t) * r)
            x.line_to(cx + math.cos(t) * r * (2.3 - 0.4 * abs(k)), cy + math.sin(t) * r * (2.3 - 0.4 * abs(k)))
            x.stroke()
    x.arc(cx, cy, r, 0, TAU)
    outline(x, col, line)


def flower(x, cx, cy, r, a, col, mid):
    for k in range(5):
        t = a + k * TAU / 5
        x.save()
        x.translate(cx + math.cos(t) * r * 0.62, cy + math.sin(t) * r * 0.62)
        x.rotate(t)
        x.scale(r * 0.50, r * 0.40)
        x.arc(0, 0, 1, 0, TAU)
        x.restore()
        outline(x, col, 1.7)
        x.move_to(cx + math.cos(t) * r * 0.35, cy + math.sin(t) * r * 0.35)
        x.line_to(cx + math.cos(t) * r * 0.8, cy + math.sin(t) * r * 0.8)
        x.set_source_rgba(*WHITE, 0.8)
        x.set_line_width(2.2)
        x.stroke()
    x.arc(cx, cy, r * 0.28, 0, TAU)
    outline(x, mid, 1.6)


class Vine:
    """Stems, and what grows on them. Gold leaves are kept apart so that they can shine."""

    def __init__(self, seed):
        self.r = random.Random(seed)
        self.stems, self.leaves, self.balls, self.flowers = [], [], [], []

    def pick(self):
        return self.r.choices((GOLD, BLUE, RED, GREEN), (10, 1.4, 1.4, 1.8))[0]

    def spiral(self, x, y, a, turn, size):
        """A stem that leaves at angle a and curls inwards, with leaves on its outer side."""
        n, pts = 46, [(x, y, a)]
        d = size * 2.9 / n
        for i in range(n):
            t = i / n
            a += turn / size * d * (0.55 + 1.9 * t**1.6)
            x, y = x + math.cos(a) * d * (1 - 0.45 * t), y + math.sin(a) * d * (1 - 0.45 * t)
            pts.append((x, y, a))
        self.stems.append(([p[:2] for p in pts], 2.6))
        side = -1 if turn > 0 else 1
        for i in range(9, n - 4, 9):
            px, py, pa = pts[i]
            self.twig(px, py, pa + side * self.r.uniform(0.7, 1.05), size * self.r.uniform(0.20, 0.28), side)
            if i % 2 and size > 70:
                self.twig(px, py, pa - side * 0.9, size * 0.13, -side, True)
        px, py, pa = pts[-1]
        if size > 62 and self.r.random() < 0.75:
            self.flowers.append((px, py, size * 0.23, self.r.uniform(0, 6), self.r.choice((RED, BLUE, ROSE)), GOLD))
        else:
            self.leaves.append((px, py, pa - math.pi / 2, size * 0.24, self.pick()))

    def twig(self, x, y, a, l, side, ball=False):
        c = []
        for i in range(9):
            c.append((x, y))
            x, y, a = x + math.cos(a) * l / 8, y + math.sin(a) * l / 8, a + side * 0.05
        self.stems.append((c, 1.8))
        if ball:
            self.balls.append((x, y, l * 0.22 + 3, a))
        else:
            self.leaves.append((x, y, a - math.pi / 2, max(l * 0.95, 17), self.pick()))

    def along(self, pts, size, side=1, every=1.0):
        """A stem along these points, throwing a curl to each side in turn."""
        P = np.array(pts, float)
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        n = int(d[-1] / 6)
        t = np.linspace(0, d[-1], n)
        q = np.c_[np.interp(t, d, P[:, 0]), np.interp(t, d, P[:, 1])]
        for _ in range(3):
            q[1:-1] = (q[:-2] + q[1:-1] * 2 + q[2:]) / 4
        way = lambda i: math.atan2(*(q[min(i + 3, n - 1)] - q[max(i - 3, 0)])[::-1])
        self.stems.append(([tuple(p) for p in q], 3.4))
        at = size * 0.4
        while at < d[-1] - size * 0.5:
            i = int(at / 6)
            self.spiral(*q[i], way(i) + side * 0.75, -side, size * self.r.uniform(0.86, 1.1))
            at += size * 1.28 * every
            side = -side
        self.spiral(*q[-1], way(n - 1), side, size)

    def draw(self, page):
        s, x = page.pen()
        for pts, w in self.stems:
            x.set_source_rgb(*INK)
            x.set_line_width(w)
            x.move_to(*pts[0])
            for p in pts[1:]:
                x.line_to(*p)
            x.stroke()
        page.put(s)
        s, x = page.pen()
        for l in self.leaves:
            if l[4] != GOLD:
                leaf(x, *l)
        for f in self.flowers:
            flower(x, *f)
        page.put(s)
        s, x = page.pen()
        for l in self.leaves:
            if l[4] == GOLD:
                leaf(x, *l)
        for b in self.balls:
            bezant(x, *b[:3], GOLD, a=b[3])
        page.put(s, gold=True)


def bar(page, x0, y0, y1, w=30):
    """The painted staff the ivy grows from: gold beside blue and red with white pen work."""
    s, x = page.pen()
    x.rectangle(x0, y0, w, y1 - y0)
    x.set_source_rgb(*GOLD)
    x.fill()
    page.put(s, gold=True)
    s, x = page.pen()
    n = max(1, round((y1 - y0) / 260))
    part = (y1 - y0) / n
    for i in range(n):
        a = y0 + i * part
        x.rectangle(x0 + w * 0.42, a, w * 0.58, part)
        x.set_source_rgb(*(BLUE if i % 2 else RED))
        x.fill()
        x.set_source_rgba(*WHITE, 0.9)
        x.set_line_width(2.4)
        m, k = x0 + w * 0.71, int(part / 26)
        for j in range(k):
            y = a + (j + 0.5) * part / k
            if j % 4 == 3:
                x.arc(m, y, 3.6, 0, 7)
                x.fill()
            else:
                x.move_to(m - 5, y - 8)
                x.curve_to(m + 9, y - 5, m - 9, y + 5, m + 5, y + 8)
                x.stroke()
    x.set_source_rgb(*INK)
    x.set_line_width(2.8)
    x.rectangle(x0, y0, w, y1 - y0)
    x.stroke()
    x.move_to(x0 + w * 0.42, y0)
    x.line_to(x0 + w * 0.42, y1)
    x.set_line_width(1.8)
    x.stroke()
    page.put(s)


def initial(page, x0, y0, s, ch, ground, letter, seed):
    """A letter on gold, with a painted field and white vines behind it."""
    r = random.Random(seed)
    c, x = page.pen()
    x.rectangle(x0, y0, s, s)
    for a in (x0, x0 + s):
        for b in (y0, y0 + s):
            x.move_to(a, b)
            x.line_to(a + (18 if a > x0 else -18), b + (18 if b > y0 else -18))
            x.line_to(a, b)
    outline(x, GOLD, 4)
    page.put(c, gold=True)
    m = s * 0.085
    c, x = page.pen()
    x.rectangle(x0 + m, y0 + m, s - 2 * m, s - 2 * m)
    outline(x, ground, 3)
    x.save()
    x.rectangle(x0 + m + 3, y0 + m + 3, s - 2 * m - 6, s - 2 * m - 6)
    x.clip()
    x.set_source_rgba(*WHITE, 0.62)
    x.set_line_width(2.6)
    for k in range(6):
        cx, cy = x0 + s * (0.22 + 0.56 * (k % 2)), y0 + s * (0.2 + 0.3 * (k // 2))
        d, a, big = 1 if k % 2 else -1, r.uniform(0, 6), s * 0.17
        for j in range(52):
            t = j / 51
            q, rr = a + d * t * 11, big * (1 - t * 0.86)
            (x.line_to if j else x.move_to)(cx + math.cos(q) * rr, cy + math.sin(q) * rr)
        x.stroke()
        for j in range(5):
            q = a + d * j * 1.25
            x.arc(cx + math.cos(q) * big * 1.06, cy + math.sin(q) * big * 1.06, 4.6, 0, 7)
            x.fill()
    x.restore()
    page.put(c)
    f = font("uncial", int(s * 0.94))
    b = f.getbbox(ch)
    at = (x0 + s / 2 - (b[0] + b[2]) / 2, y0 + s / 2 - (b[1] + b[3]) / 2)

    def shape(fat):
        im = Image.new("L", (W, H))
        ImageDraw.Draw(im).text(at, ch, fill=255, font=f, stroke_width=fat)
        return np.asarray(im)

    fat = int(s * 0.028)
    page.on(shape(fat + 4) / 255, INK)
    page.on(shape(fat) / 255, GOLD, True)
    core = cv2.erode(shape(0), np.ones((5, 5), np.uint8)).astype(np.float32) / 255
    page.on(blur(core, 0.8), letter)
    page.on(blur(np.clip(core - np.roll(core, (5, 5), (0, 1)), 0, 1), 0.9) * 0.75, WHITE)


# --- pen drawings of things -----------------------------------------------------------------


def strokes(p, gap, dark, wobble):
    """Lines a set way apart, as thick as it is dark."""
    s = p / gap + wobble
    return np.clip(dark * gap * 0.36 - np.abs(s - np.round(s)) * gap + 0.5, 0, 1) * (dark > 0.03)


def drawn(name, size, seed=1, pen=1.0, hatch=1.0):
    """The ink, the wash and its colour. `pen` is how broad the nib is: finer for slender things."""
    c = np.load(CACHE / f"{name}.npz")
    A, dc, N, Z, ob = c["rgb"][..., 3], c["colour"], c["normal"], c["depth"], c["part"]
    ok = A > 0.5
    near, far = Z[ok].min(), np.percentile(Z[ok], 99.9)
    Z = np.minimum((np.where(ok, Z, far + (far - near) * 0.6) - near) / max(far - near, 1e-6), 1.6)
    K = 2 if pen > 0.8 else 4
    h = size * K
    q = K / 2 * pen
    rs = lambda a: cv2.resize(a.astype(np.float32), (h, h), interpolation=cv2.INTER_LINEAR if h > a.shape[0] else cv2.INTER_AREA)
    ob = cv2.resize((ob * ok).astype(np.float32), (h, h), interpolation=cv2.INTER_NEAREST)
    grey = np.array([0.3, 0.55, 0.15], np.float32)
    A, Z, N, dc, L = rs(A), rs(Z), rs(N), rs(dc * ok[..., None]), rs(c["rgb"][..., :3] @ grey)
    lum = dc @ grey / np.maximum(A, 0.05)
    dc = dc / np.maximum(A, 0.05)[..., None]
    shade = blur(np.where(A > 0.3, L / np.maximum(lum * np.maximum(A, 0.05), 0.02), 1.0).astype(np.float32), 1.6 * K)
    dark = np.clip(1 - shade / np.percentile(shade[A > 0.9], 92), 0, 1)

    # Lines where the shape turns away, where one thing ends, and round the marks painted on it.
    def edge(a, s):
        a = blur(a, s * q)
        x, y = cv2.Sobel(a, cv2.CV_32F, 1, 0, ksize=3) / 8, cv2.Sobel(a, cv2.CV_32F, 0, 1, ksize=3) / 8
        m = x * x + y * y
        return np.sqrt(m.sum(2) if m.ndim == 3 else m) * q

    out, turn = edge(A, 1.3) * 3.1, edge(N * A[..., None], 1.2) * 1.9
    drop, part = np.minimum(edge(Z, 1.1) * 9, 1.2), edge((ob * 37 % 11).astype(np.float32), 1.0) * 0.9
    mark = edge(np.sqrt(np.clip(lum, 0, 1)), 1.1) * 3.0
    press = 1 + 0.22 * noise(h, h, 60 * K, seed) + 0.16 * noise(h, h, 14 * K, seed + 1)
    e = np.maximum.reduce([out * 1.25, step(0.16, 0.55, turn), step(0.10, 0.5, drop), step(0.15, 0.6, part) * 0.85]) + 0.55 * step(0.10, 0.42, mark)
    line = step(0.30, 0.62, blur(e.astype(np.float32), 1.1 * q) * (1 + 0.9 * dark) * press)
    # Hatching that bends round the form.
    yy, xx = np.mgrid[0:h, 0:h].astype(np.float32)
    wob, bend, gap = 0.10 * noise(h, h, 26 * K, seed + 2), N[..., 0] + N[..., 2] * 0.6, 5.2 * K
    inside = cv2.erode((A > 0.6).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32)
    a, b = np.deg2rad(52), np.deg2rad(8)
    broken = step(-1.5, -0.3, noise(h, h, 9 * K, seed + 4))
    h1 = strokes(xx * np.cos(a) + yy * np.sin(a) + bend * gap * 1.4, gap, step(0.16, 0.80, dark) * 0.86 * broken, wob)
    h2 = strokes(xx * np.cos(b) - yy * np.sin(b) - bend * gap, gap * 1.12, step(0.46, 1.0, dark) * 0.8, wob * 1.2)
    ink = np.maximum(line, np.maximum(h1, h2) * inside * hatch * 0.86)
    ink *= np.clip(0.86 + 0.13 * noise(h, h, 3 * K, seed + 5) + 0.10 * noise(h, h, 40 * K, seed + 6), 0, 1)
    # The wash: flat colour, thinned in the light, pooled at its edges, and not quite inside the lines.
    col = cv2.bilateralFilter((np.clip(dc, 0, 1) ** (1 / 2.2)).astype(np.float32), 0, 0.10, 5 * K)
    m = col.mean(2, keepdims=True)
    col = np.clip(m + (col - m) * 1.06, 0, 1)
    M = np.float32([[1, 0, 2.2 * K], [0, 1, 1.6 * K]])
    move = lambda a: cv2.warpAffine(a, M, (h, h))
    wet = step(0.35, 0.65, move(blur(A, 1.4 * K)) + 0.10 * noise(h, h, 12 * K, seed + 7))
    pool = wet - step(0.35, 1.0, blur(wet, 3.2 * K)) * wet
    k = np.clip(0.52 + 0.38 * move(dark) + 0.11 * noise(h, h, 30 * K, seed + 8) + 0.06 * noise(h, h, 2.2 * K, seed + 9) + 0.42 * pool, 0, 1) * wet
    small = lambda a: cv2.resize(a.astype(np.float32), (size, size), interpolation=cv2.INTER_AREA)
    return small(ink), np.clip(small(k), 0, 1), small(move(col))


def picture(name, **how):
    """The same as a picture with clear ground, to be laid on any page."""
    ink, wash, col = (a[..., None] if a.ndim == 2 else a for a in drawn(name, 372, **how))
    on = VELLUM * (1 - wash * (1 - np.clip(col * 1.12 + 0.10, 0, 1)))
    on = on * (1 - ink * 0.93) + np.array(INK) * ink * 0.93
    # The least of it that gives that colour over vellum.
    a = np.maximum((VELLUM - on) / VELLUM, (on - VELLUM) / (1 - VELLUM)).max(2, keepdims=True).clip(0, 1)
    a = np.clip(a * 1.15, 0, 1)
    rgb = np.clip((on - VELLUM * (1 - a)) / np.maximum(a, 1e-3), 0, 1) * (a > 0.004)
    im = cv2.resize(np.dstack([rgb * a, a]).astype(np.float32), (248, 248), interpolation=cv2.INTER_AREA)
    im[..., :3] /= np.maximum(im[..., 3:], 1e-3)
    Image.fromarray((im * 255 + 0.5).clip(0, 255).astype(np.uint8)).save(OUT / "drawn" / f"{name}.webp", quality=95, method=6)
    print("DRAWN", name, flush=True)


# How each thing is drawn. Whatever is not named here gets the ordinary nib.
PENS = dict(necklace=dict(pen=0.6, hatch=0.4), bracelet=dict(pen=0.6, hatch=0.4), bow=dict(pen=0.42), arrows=dict(pen=0.42), sword=dict(pen=0.7), messer=dict(pen=0.7), arming=dict(pen=0.7), herbs=dict(pen=0.5), knife=dict(pen=0.7), torch=dict(pen=0.6, hatch=0.3), cheese=dict(hatch=0.5),
            poppies=dict(pen=0.45), chamomile=dict(pen=0.4), nettles=dict(pen=0.45))


def coin():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 200, 200)
    x = cairo.Context(s)
    c, r = 98, 86
    x.arc(c + 7, c + 11, r, 0, 7)
    x.set_source_rgba(0.13, 0.08, 0.04, 0.45)
    x.fill()
    x.arc(c, c, r, 0, 7)
    outline(x, (0.66, 0.63, 0.56), 7)
    x.arc(c, c, r * 0.74, 0, 7)
    x.set_line_width(4)
    x.stroke()
    for k in range(22):
        t = k * TAU / 22
        x.arc(c + math.cos(t) * r * 0.87, c + math.sin(t) * r * 0.87, 3.8, 0, 7)
        x.fill()
    x.set_line_width(11)
    for k in range(4):
        t = k * math.pi / 2
        x.move_to(c, c)
        x.line_to(c + math.cos(t) * r * 0.55, c + math.sin(t) * r * 0.55)
        x.stroke()
    a, col = layer(s)
    im = cv2.resize(np.dstack([col * a[..., None], a]), (64, 64), interpolation=cv2.INTER_AREA)
    im[..., :3] /= np.maximum(im[..., 3:], 1e-3)
    Image.fromarray((im * 255 + 0.5).clip(0, 255).astype(np.uint8)).save(OUT / "drawn" / "coin.webp", quality=95, method=6)


# --- the two pages of the inventory -----------------------------------------------------------


def listing():
    p = Page(11, True)
    v = Vine(5)
    v.along([(188, 470), (120, 700), (178, 980), (116, 1290), (176, 1600), (122, 1890), (170, 2130)], 96, 1, 1.05)
    v.along([(230, 2262), (520, 2290), (860, 2262), (1200, 2292), (1290, 2280)], 56, -1, 1.05)
    v.along([(560, 128), (820, 104), (1120, 124), (1560, 100)], 50, 1, 1.0)
    v.draw(p)
    bar(p, 226, 150, 2262)
    initial(p, 226, 150, 310, "I", BLUE, RED, 3)
    p.text(585, 356, "nventory", "title", 230, INK)
    p.save("inventory_left")


def showing():
    p = Page(12, False)
    cx, cy, r = 870, 800, 560
    s, x = p.pen()
    # A ring drawn with compasses, for the thing to hang over.
    x.set_source_rgba(*INK, 0.60)
    for q, w in ((r, 3.4), (r - 14, 1.6), (r - 92, 1.6), (r - 104, 3.0)):
        x.arc(cx, cy, q, 0, 7)
        x.set_line_width(w)
        x.stroke()
    x.set_line_width(1.2)
    x.set_source_rgba(*INK, 0.28)
    for k in range(6):
        a, b = math.cos(k * math.pi / 6) * (r - 104), math.sin(k * math.pi / 6) * (r - 104)
        x.move_to(cx - a, cy - b)
        x.line_to(cx + a, cy + b)
        x.stroke()
    p.put(s)
    v, n = Vine(9), 18
    for k in range(n):
        at = lambda j: (k * TAU / n + j / 12 * TAU / n, r - 53 + 18 * math.sin(j / 12 * TAU))
        q = [(cx + math.cos(t) * m, cy + math.sin(t) * m) for t, m in map(at, range(13))]
        v.stems.append((q, 2.4))
        for j, out in ((3, 1), (9, -1)):
            a = math.atan2(q[j][1] - cy, q[j][0] - cx)
            v.leaves.append((*q[j], a + out * (math.pi / 2 - 0.5), 30, GOLD if (k + j) % 4 else (BLUE, RED)[k % 2]))
    v.draw(p)
    v = Vine(21)
    for sx, sy, a in ((-1, -1, -2.4), (1, -1, -0.75), (-1, 1, 2.4), (1, 1, 0.75)):
        ox, oy, k = cx + math.cos(a) * (r + 6), cy + math.sin(a) * (r + 6), sx * sy
        v.spiral(ox, oy, a + 0.55 * k, -k, 92)
        v.spiral(ox, oy, a - 0.6 * k, k, 70)
    v.draw(p)
    p.save("inventory_right")


# --- the two pages one trades on ----------------------------------------------------------------


def wares():
    """Theirs, on the left."""
    p = Page(13, True)
    v = Vine(31)
    v.along([(188, 470), (126, 720), (176, 1010), (118, 1300), (174, 1590), (124, 1880), (170, 2130)], 92, -1, 1.05)
    v.along([(230, 2262), (520, 2290), (860, 2262), (1200, 2292), (1290, 2280)], 56, 1, 1.05)
    v.along([(560, 128), (820, 104), (1120, 124), (1560, 100)], 50, -1, 1.0)
    v.draw(p)
    bar(p, 226, 150, 2262)
    initial(p, 226, 150, 310, "W", RED, BLUE, 5)
    p.text(585, 356, "ares", "title", 230, INK)
    p.save("wares")


def chest():
    """What lies in a chest, on the left."""
    p = Page(17, True)
    v = Vine(47)
    v.along([(188, 470), (126, 720), (176, 1010), (118, 1300), (174, 1590), (124, 1880), (170, 2130)], 92, -1, 1.05)
    v.along([(230, 2262), (520, 2290), (860, 2262), (1200, 2292), (1290, 2280)], 56, 1, 1.05)
    v.along([(560, 128), (820, 104), (1120, 124), (1560, 100)], 50, -1, 1.0)
    v.draw(p)
    bar(p, 226, 150, 2262)
    initial(p, 226, 150, 310, "C", BLUE, GREEN, 5)
    p.text(585, 356, "hest", "title", 230, INK)
    p.save("chest")


def yours():
    """And yours, on the right."""
    p = Page(14, False)
    v = Vine(37)
    v.along([(1614, 250), (1676, 520), (1622, 800), (1680, 1090), (1624, 1380), (1678, 1670), (1626, 1960), (1660, 2160)], 88, 1, 1.05)
    v.along([(1560, 2262), (1280, 2290), (940, 2262), (600, 2292), (500, 2280)], 56, -1, 1.05)
    v.along([(1560, 150), (1330, 110), (1080, 132), (900, 108)], 46, 1, 1.0)
    v.draw(p)
    bar(p, 1548, 150, 2262)
    initial(p, 166, 150, 310, "Y", GREEN, RED, 8)
    p.text(525, 356, "ours", "title", 230, INK)
    p.save("yours")


def quests():
    """What there is to do on the left, and all about one of them on the right."""
    p = Page(18, True)
    v = Vine(53)
    v.along([(188, 470), (126, 720), (176, 1010), (118, 1300), (174, 1590), (124, 1880), (170, 2130)], 92, -1, 1.05)
    v.along([(230, 2262), (520, 2290), (860, 2262), (1200, 2292), (1290, 2280)], 56, 1, 1.05)
    v.along([(560, 128), (820, 104), (1120, 124), (1560, 100)], 50, -1, 1.0)
    v.draw(p)
    bar(p, 226, 150, 2262)
    initial(p, 226, 150, 310, "Q", RED, BLUE, 7)
    p.text(585, 356, "uests", "title", 230, INK)
    p.save("quests")
    p = Page(19, False)
    v = Vine(59)
    v.along([(1614, 250), (1676, 520), (1622, 800), (1680, 1090), (1624, 1380), (1678, 1670), (1626, 1960), (1660, 2160)], 88, 1, 1.05)
    v.along([(1560, 2262), (1280, 2290), (940, 2262), (600, 2292), (500, 2280)], 56, -1, 1.05)
    v.along([(1560, 150), (1330, 110), (1080, 132), (900, 108)], 46, 1, 1.0)
    v.draw(p)
    bar(p, 1548, 150, 2262)
    p.save("quests_right")


PLACES = [(140, y) for y in (150, 475, 800, 1125)] + [(830, y) for y in (150, 475, 800)]  # as in book/armour.gd, 190 wide


def armour():
    """What can be worn on the left, and on the right the places for it, with room for him between them."""
    p = Page(23, True)
    v = Vine(71)
    v.along([(188, 470), (124, 720), (176, 1010), (118, 1300), (174, 1590), (124, 1880), (170, 2130)], 92, 1, 1.05)
    v.along([(230, 2262), (520, 2290), (860, 2262), (1200, 2292), (1290, 2280)], 56, -1, 1.05)
    v.along([(560, 128), (820, 104), (1120, 124), (1560, 100)], 50, 1, 1.0)
    v.draw(p)
    bar(p, 226, 150, 2262)
    initial(p, 226, 150, 310, "A", GREEN, RED, 9)
    p.text(585, 356, "rmour", "title", 230, INK)
    p.save("armour_left")
    p = Page(24, False)
    v = Vine(83)
    v.along([(1614, 250), (1676, 520), (1622, 800), (1680, 1090), (1624, 1380), (1678, 1670), (1626, 1960), (1660, 2160)], 88, -1, 1.05)
    v.along([(1560, 2262), (1280, 2290), (940, 2262), (600, 2292), (500, 2280)], 56, 1, 1.05)
    v.along([(1560, 150), (1330, 110), (1080, 132), (900, 108)], 46, -1, 1.0)
    v.draw(p)
    bar(p, 1548, 150, 2262)
    k, w = W / KEPT[0], 190 * W / KEPT[0]
    s, x = p.pen()
    for a, b in PLACES:
        x.rectangle(a * k, b * k, w, w)
        x.set_source_rgba(*INK, 0.055)
        x.fill()
        x.set_source_rgba(*INK, 0.85)
        for q, l in ((0, 3.6), (11, 1.5)):
            x.rectangle(a * k + q, b * k + q, w - 2 * q, w - 2 * q)
            x.set_line_width(l)
            x.stroke()
    p.put(s)
    s, x = p.pen()
    for a, b in PLACES:
        for i in (0, w):
            for j in (0, w):
                bezant(x, a * k + i, b * k + j, 8.5, GOLD, rays=False)
    p.put(s, gold=True)
    p.save("armour_right")


def settings():
    """How the game is to run, on the left. The page beside it stays empty."""
    p = Page(15, True)
    v = Vine(41)
    v.along([(188, 470), (126, 720), (176, 1010), (118, 1300), (174, 1590), (124, 1880), (170, 2130)], 92, -1, 1.05)
    v.along([(230, 2262), (520, 2290), (860, 2262), (1200, 2292), (1290, 2280)], 56, 1, 1.05)
    v.along([(560, 128), (820, 104), (1120, 124), (1560, 100)], 50, -1, 1.0)
    v.draw(p)
    bar(p, 226, 150, 2262)
    initial(p, 226, 150, 310, "S", GREEN, BLUE, 6)
    p.text(585, 356, "ettings", "title", 230, INK)
    p.save("settings")
    p = Page(16, False)
    v = Vine(43)
    v.along([(1614, 250), (1676, 520), (1622, 800), (1680, 1090), (1624, 1380), (1678, 1670), (1626, 1960), (1660, 2160)], 88, 1, 1.05)
    v.along([(1560, 2262), (1280, 2290), (940, 2262), (600, 2292), (500, 2280)], 56, -1, 1.05)
    v.along([(1560, 150), (1330, 110), (1080, 132), (900, 108)], 46, 1, 1.0)
    v.draw(p)
    bar(p, 1548, 150, 2262)
    p.save("settings_right")


if __name__ == "__main__":
    (OUT / "drawn").mkdir(parents=True, exist_ok=True)
    what = sys.argv[1:]
    if not what or "pages" in what:
        listing()
        showing()
    if not what or "pages" in what or "trade" in what:
        wares()
        yours()
    if not what or "pages" in what or "chest" in what:
        chest()
    if not what or "pages" in what or "quests" in what:
        quests()
    if not what or "pages" in what or "armour" in what:
        armour()
    if not what or "pages" in what or "settings" in what:
        settings()
    if not what or "drawn" in what:
        for i, f in enumerate(sorted(CACHE.glob("*.npz"))):
            picture(f.stem, seed=20 + i, **PENS.get(f.stem, {}))
        coin()
    for name in [w for w in what if (CACHE / f"{w}.npz").exists()]:  # some of them
        picture(name, seed=60 + len(name), **PENS.get(name, {}))
