"""Paints art/painted.png: windows, signs, runes and papers, sixteen squares that the whole town shares.

Square (column, row): 0,0 dark leaded glass; 1,0 the same lit from inside; 2,0 oiled parchment, dark; 3,0 parchment, lit;
0,1 inn sign, a white stag; 1,1 smith's sign; 2,1 the mage's sign; 3,1 baker's sign;
0,2 a circle of runes; 1,2 a column of runes; 2,2 a small ward for doors; 3,2 a stained glass window;
0,3 notices; 1,3 a map; 2,3 a patterned banner; 3,3 faded floral paint for beams and shutters.
The alpha is roughness, except in the rune squares, where it is how strongly they glow.
"""

import math
from pathlib import Path

import cairocffi as cairo
import cv2
import numpy as np

S = 512
rng = np.random.default_rng(12)
sheet = np.zeros((4 * S, 4 * S, 4), np.uint8)


def cell(col, row, paint, rough=200, stains=0.25, glow=False):
    k = 2
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, S * k, S * k)
    c = cairo.Context(surface)
    c.scale(k, k)
    paint(c)
    im = np.frombuffer(surface.get_data(), np.uint8).reshape(S * k, S * k, 4)
    im = cv2.resize(im, (S, S), interpolation=cv2.INTER_AREA).astype(np.float32)
    rgb = im[..., 2::-1]
    if glow:
        a = rgb.max(2)
        a = np.maximum(a, cv2.GaussianBlur(a, (0, 0), 9) * 0.55)
        rgb = np.maximum(rgb, cv2.GaussianBlur(rgb, (0, 0), 9) * 0.6)
    else:
        blot = cv2.GaussianBlur(rng.normal(size=(S, S)).astype(np.float32), (0, 0), 17)
        blot += 0.6 * cv2.GaussianBlur(rng.normal(size=(S, S)).astype(np.float32), (0, 0), 3) * 0.2
        blot = blot / blot.std()
        rgb = rgb * (1 - stains * np.clip(blot * 0.5 + 0.3, 0, 1))[..., None] + rng.normal(size=(S, S, 1)) * 3
        a = np.full((S, S), rough, np.float32)
    sheet[row * S : row * S + S, col * S : col * S + S] = np.dstack([rgb, a]).clip(0, 255).astype(np.uint8)


def fill(c, r, g, b):
    c.set_source_rgb(r, g, b)
    c.paint()


def leaded(lit):
    def paint(c):
        fill(c, 0.03, 0.03, 0.03)
        step = 512 / 7
        r = np.random.default_rng(3)
        for i in range(-1, 16):
            for j in range(-1, 16):
                x, y = i * step / 1 + (j % 2) * step / 2 - step / 2, j * step * 0.62
                c.move_to(x, y - step * 0.60)
                c.line_to(x + step * 0.48, y)
                c.line_to(x, y + step * 0.60)
                c.line_to(x - step * 0.48, y)
                c.close_path()
                v = r.uniform(0.75, 1.15)
                if lit:
                    d = math.hypot(x - 256, y - 300) / 420
                    c.set_source_rgb(min(1, 1.05 * v * (1 - 0.45 * d)), min(1, 0.62 * v * (1 - 0.6 * d)), 0.22 * v * (1 - 0.7 * d))
                else:
                    c.set_source_rgb(0.13 * v, 0.17 * v, 0.16 * v)
                c.fill()
        c.set_source_rgb(0.10, 0.075, 0.05)
        c.set_line_width(26)
        c.rectangle(0, 0, 512, 512)
        c.stroke()
        c.set_line_width(18)
        c.move_to(256, 0), c.line_to(256, 512), c.move_to(0, 230), c.line_to(512, 230)
        c.stroke()

    return paint


def parchment(lit):
    def paint(c):
        g = cairo.RadialGradient(256, 290, 30, 256, 256, 380)
        if lit:
            g.add_color_stop_rgb(0, 1, 0.72, 0.34), g.add_color_stop_rgb(1, 0.62, 0.30, 0.09)
        else:
            g.add_color_stop_rgb(0, 0.36, 0.30, 0.20), g.add_color_stop_rgb(1, 0.22, 0.18, 0.12)
        c.set_source(g)
        c.paint()
        c.set_source_rgb(0.12, 0.085, 0.055)
        c.set_line_width(30)
        c.rectangle(0, 0, 512, 512)
        c.stroke()
        c.set_line_width(16)
        for k in (1, 2):
            c.move_to(512 * k / 3, 0), c.line_to(512 * k / 3, 512)
        c.move_to(0, 256), c.line_to(512, 256)
        c.stroke()

    return paint


def board(c, r, g, b):
    fill(c, r, g, b)
    c.set_source_rgba(0, 0, 0, 0.25)
    c.set_line_width(4)
    for y in (128, 262, 390):
        c.move_to(0, y), c.line_to(512, y + 3)
        c.stroke()
    c.set_source_rgb(0.45, 0.33, 0.13)
    c.set_line_width(16)
    c.rectangle(22, 22, 468, 468)
    c.stroke()


def curve(c, pts):
    """A smooth closed outline through the points."""
    n = len(pts)
    c.move_to(*pts[0])
    for i in range(n):
        p0, p1, p2, p3 = (pts[(i + k) % n] for k in (-1, 0, 1, 2))
        c.curve_to(p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6, p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6, *p2)
    c.close_path()


def stag(c):
    board(c, 0.12, 0.20, 0.14)
    c.set_source_rgb(0.86, 0.82, 0.70)
    curve(c, [(120, 250), (170, 232), (250, 238), (318, 226), (352, 176), (362, 140), (392, 132), (424, 150), (420, 164), (394, 172), (384, 214), (372, 262), (344, 292), (270, 300), (190, 296), (140, 300), (112, 280)])
    c.fill()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_width(17)
    for a, b, d in (((140, 282), (128, 350), (142, 424)), ((176, 290), (180, 352), (166, 424)), ((318, 288), (330, 350), (314, 424)), ((350, 276), (378, 336), (366, 420))):
        c.move_to(*a), c.line_to(*b), c.line_to(*d)
        c.stroke()
    c.set_line_width(8)
    for s in (0, 26):
        c.move_to(372 + s, 136), c.curve_to(350 + s, 110, 336 + s, 90, 340 + s, 54)
        c.move_to(352 + s, 104), c.line_to(322 + s, 84)
        c.move_to(342 + s, 80), c.line_to(366 + s, 58)
        c.stroke()


def smith(c):
    board(c, 0.16, 0.10, 0.08)
    c.set_source_rgb(0.62, 0.60, 0.56)
    c.set_line_width(44)
    c.arc(256, 226, 112, math.radians(140), math.radians(40))
    c.stroke()
    c.set_source_rgb(0.12, 0.09, 0.08)
    for a in (150, 190, 230, 270, 310, 350, 390):
        c.arc(256 + 112 * math.cos(math.radians(a)), 226 + 112 * math.sin(math.radians(a)), 7, 0, 7)
        c.fill()
    c.save()
    c.translate(256, 300), c.rotate(-0.7)
    c.set_source_rgb(0.50, 0.34, 0.18), c.rectangle(-11, -70, 22, 210), c.fill()
    c.set_source_rgb(0.70, 0.68, 0.64), c.rectangle(-62, -108, 124, 50), c.fill()
    c.restore()


def mage(c):
    board(c, 0.07, 0.08, 0.17)
    c.set_source_rgb(0.80, 0.72, 0.42)
    c.arc(256, 246, 132, 0, 7), c.fill()
    c.set_source_rgb(0.07, 0.08, 0.17)
    c.arc(312, 214, 118, 0, 7), c.fill()
    for x, y, r in ((330, 216, 46), (392, 320, 22), (150, 104, 18), (380, 110, 16), (250, 420, 14)):
        c.set_source_rgb(0.75, 0.86, 0.95)
        for k in range(16):
            q = r if k % 2 == 0 and k % 4 == 0 else (r * 0.55 if k % 2 == 0 else r * 0.22)
            t = k * math.pi / 8 - math.pi / 2
            (c.move_to if k == 0 else c.line_to)(x + q * math.cos(t), y + q * math.sin(t))
        c.close_path(), c.fill()


def baker(c):
    board(c, 0.30, 0.13, 0.09)
    c.set_source_rgb(0.84, 0.58, 0.24)
    c.set_line_width(36), c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(180, 380), c.curve_to(330, 300, 420, 120, 300, 120), c.curve_to(240, 120, 262, 200, 256, 210)
    c.move_to(332, 380), c.curve_to(182, 300, 92, 120, 212, 120), c.curve_to(272, 120, 250, 200, 256, 210)
    c.stroke()


RUNES = [[(0, 0, 0, 4), (0, 0, 2, 1), (0, 1.5, 2, 2.5)], [(0, 0, 0, 4), (0, 0, 2, 2), (2, 2, 0, 3)], [(1, 0, 1, 4), (0, 1, 2, 3)], [(0, 0, 0, 4), (2, 0, 2, 4), (0, 1, 2, 3)], [(1, 0, 1, 4), (0, 0, 2, 1.4), (0, 1.4, 2, 0)], [(0, 4, 0, 0), (0, 0, 2, 1.5), (2, 1.5, 2, 4)],
    [(1, 0, 1, 4), (1, 0, 0, 1.2), (1, 0, 2, 1.2)], [(0, 0, 2, 2), (2, 2, 0, 4)], [(0, 0, 0, 4), (0, 2, 2, 0), (0, 2, 2, 4)], [(1, 0, 0, 2), (0, 2, 1, 4), (1, 4, 2, 2), (2, 2, 1, 0)], [(0, 0, 0, 4), (0, 1, 2, 0), (0, 2.2, 2, 1.2)], [(1, 0, 1, 4), (0, 3, 1, 4), (1, 4, 2, 3), (0, 1, 1, 0)]]


def rune(c, i, x, y, h, turn=0.0):
    c.save()
    c.translate(x, y), c.rotate(turn), c.scale(h / 4, h / 4), c.translate(-1, -2)
    for a, b, d, e in RUNES[i % len(RUNES)]:
        c.move_to(a, b), c.line_to(d, e)
    c.restore()
    c.stroke()


def circle(c):
    fill(c, 0, 0, 0)
    c.set_source_rgb(0.36, 0.86, 1.0)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_width(5)
    for r in (232, 172, 60):
        c.arc(256, 256, r, 0, 7), c.stroke()
    c.set_line_width(6)
    for i in range(16):
        t = i * math.pi / 8
        rune(c, i * 5 + 1, 256 + 202 * math.cos(t), 256 + 202 * math.sin(t), 38, t + math.pi / 2)
    c.set_line_width(4)
    for i in range(7):
        a, b = i * 2 * math.pi / 7 - math.pi / 2, (i + 3) * 2 * math.pi / 7 - math.pi / 2
        c.move_to(256 + 168 * math.cos(a), 256 + 168 * math.sin(a)), c.line_to(256 + 168 * math.cos(b), 256 + 168 * math.sin(b)), c.stroke()


def column(c):
    fill(c, 0, 0, 0)
    c.set_source_rgb(0.36, 0.86, 1.0)
    c.set_line_cap(cairo.LINE_CAP_ROUND), c.set_line_width(11)
    for i in range(12):
        rune(c, i, 85 + (i % 3) * 171, 64 + (i // 3) * 128, 88)


def ward(c):
    fill(c, 0, 0, 0)
    c.set_source_rgb(1.0, 0.70, 0.30)
    c.set_line_cap(cairo.LINE_CAP_ROUND), c.set_line_width(12)
    c.arc(256, 256, 190, 0, 7), c.stroke()
    for i in range(3):
        a, b = i * 2 * math.pi / 3 - math.pi / 2, (i + 1) * 2 * math.pi / 3 - math.pi / 2
        c.move_to(256 + 190 * math.cos(a), 256 + 190 * math.sin(a)), c.line_to(256 + 190 * math.cos(b), 256 + 190 * math.sin(b)), c.stroke()
    rune(c, 6, 256, 262, 130)


def stained(c):
    fill(c, 0.03, 0.03, 0.03)
    r = np.random.default_rng(8)
    colours = [(0.55, 0.10, 0.09), (0.10, 0.20, 0.52), (0.62, 0.45, 0.10), (0.12, 0.38, 0.20), (0.50, 0.55, 0.50)]
    for ring, n in ((250, 14), (190, 12), (130, 10), (74, 8)):
        for i in range(n):
            a, b = 2 * math.pi * i / n + 0.03, 2 * math.pi * (i + 1) / n - 0.03
            k = colours[(i + ring // 60) % 5]
            v = r.uniform(0.8, 1.2)
            c.set_source_rgb(k[0] * v, k[1] * v, k[2] * v)
            c.arc(256, 256, ring, a, b), c.arc_negative(256, 256, ring - 52, b, a), c.close_path(), c.fill()
    c.set_source_rgb(0.72, 0.62, 0.30), c.arc(256, 256, 20, 0, 7), c.fill()


def notices(c):
    fill(c, 0.20, 0.145, 0.095)
    r = np.random.default_rng(5)
    for x, y, w, h, t in ((40, 40, 190, 250, -0.04), (270, 60, 200, 160, 0.05), (290, 260, 170, 220, -0.03), (70, 320, 180, 150, 0.06)):
        c.save(), c.translate(x + w / 2, y + h / 2), c.rotate(t)
        v = r.uniform(0.85, 1)
        c.set_source_rgb(0.80 * v, 0.70 * v, 0.50 * v), c.rectangle(-w / 2, -h / 2, w, h), c.fill()
        c.set_source_rgb(0.18, 0.11, 0.07), c.set_line_width(4)
        for i, q in enumerate(np.arange(-h / 2 + 30, h / 2 - 18, 17)):
            c.move_to(-w / 2 + 18, q)
            for s in np.arange(-w / 2 + 18, w / 2 - r.uniform(20, 60), 7):
                c.line_to(s, q + r.uniform(-3, 3))
            c.stroke()
        c.set_source_rgb(0.5, 0.08, 0.06), c.arc(w / 2 - 28, h / 2 - 26, 11, 0, 7), c.fill()
        c.restore()


def chart(c):
    fill(c, 0.72, 0.60, 0.40)
    c.set_source_rgb(0.25, 0.15, 0.08), c.set_line_width(5)
    c.rectangle(24, 24, 464, 464), c.stroke()
    c.set_source_rgb(0.20, 0.34, 0.42), c.set_line_width(14)
    c.move_to(230, 30), c.curve_to(300, 160, 180, 260, 290, 480), c.stroke()
    c.set_source_rgb(0.25, 0.15, 0.08), c.set_line_width(5)
    for x, y in ((90, 110), (140, 90), (190, 120), (330, 80), (390, 110), (430, 90)):
        c.move_to(x - 28, y + 28), c.line_to(x, y - 22), c.line_to(x + 28, y + 28), c.stroke()
    for x, y in ((80, 220), (110, 250), (380, 200), (420, 230), (400, 260), (90, 290)):
        c.move_to(x, y + 16), c.line_to(x, y), c.move_to(x - 10, y), c.line_to(x, y - 22), c.line_to(x + 10, y), c.close_path(), c.stroke()
    for x, y in ((180, 380), (210, 400), (160, 410), (340, 390)):
        c.rectangle(x - 10, y - 6, 20, 14), c.move_to(x - 13, y - 6), c.line_to(x, y - 20), c.line_to(x + 13, y - 6), c.stroke()


def banner(c):
    fill(c, 0.38, 0.07, 0.07)
    c.set_source_rgb(0.70, 0.56, 0.24)
    c.set_line_width(12)
    for x in (40, 472):
        c.move_to(x, 0), c.line_to(x, 512), c.stroke()
    c.save(), c.translate(256, 256), c.scale(1.05, 1.05)
    for i in range(6):
        c.save(), c.rotate(i * math.pi / 3)
        c.move_to(0, -10), c.curve_to(46, -60, 34, -130, 0, -160), c.curve_to(-34, -130, -46, -60, 0, -10), c.fill()
        c.restore()
    c.restore()


def floral(c):
    fill(c, 0.16, 0.24, 0.20)
    c.set_line_width(9), c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_source_rgb(0.64, 0.55, 0.34)
    for k in range(4):
        y = 64 + k * 128
        c.move_to(0, y), c.curve_to(85, y - 70, 171, y + 70, 256, y), c.curve_to(341, y - 70, 427, y + 70, 512, y), c.stroke()
        for x, s in ((64, -1), (192, 1), (320, -1), (448, 1)):
            c.set_source_rgb(0.56, 0.16, 0.11)
            for i in range(5):
                t = i * 2 * math.pi / 5
                c.arc(x + 13 * math.cos(t), y + s * 34 + 13 * math.sin(t), 9, 0, 7), c.fill()
            c.set_source_rgb(0.78, 0.65, 0.30), c.arc(x, y + s * 34, 7, 0, 7), c.fill()
            c.set_source_rgb(0.64, 0.55, 0.34)


for args in (
    (0, 0, leaded(False), 60, 0.15), (1, 0, leaded(True), 90, 0.12), (2, 0, parchment(False), 170), (3, 0, parchment(True), 170, 0.18),
    (0, 1, stag, 190), (1, 1, smith, 190), (2, 1, mage, 190), (3, 1, baker, 190),
    (0, 2, circle, 0, 0, True), (1, 2, column, 0, 0, True), (2, 2, ward, 0, 0, True), (3, 2, stained, 70, 0.1),
    (0, 3, notices, 220), (1, 3, chart, 220, 0.35), (2, 3, banner, 230, 0.2), (3, 3, floral, 200, 0.45),
):
    cell(*args)
cv2.imwrite("art/painted.png", cv2.cvtColor(sheet, cv2.COLOR_RGBA2BGRA))
