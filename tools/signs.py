"""What is left lying by the hen house after a bad night: animals/signs.png, four pictures. Two feathers, old blood in the grass and
the print of a paw. From the root of the repo: python3 tools/signs.py
"""

import math
import random

import cairocffi as cairo
import cv2
import numpy as np
from PIL import Image

S, KEPT = 1024, 256
rnd = random.Random(12)


def canvas():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
    return s, cairo.Context(s)


def pixels(s):
    a = np.frombuffer(bytes(s.get_data()), np.uint8).reshape(S, S, 4)[..., [2, 1, 0, 3]].astype(np.float32) / 255
    a[..., :3] /= np.maximum(a[..., 3:], 1e-3)
    return a


def feather(base, tip, bend, long, wide, down):
    """The barbs one by one, along a bent quill, with gaps where they have come apart. It points up."""
    s, c = canvas()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    y0, y1 = S / 2 + long / 2, S / 2 - long / 2
    quill = lambda t: (S / 2 + bend * math.sin(t * math.pi) - bend * 0.5, y0 + (y1 - y0) * t)
    for side in (-1, 1):
        gap = [rnd.uniform(0.25, 0.9) for _ in range(3)]
        for i in range(330):
            t = 0.16 + 0.84 * i / 329
            x, y = quill(t)
            full = math.sin(min(1, (t - 0.12) / 0.42) * math.pi / 2) * (1 - max(0, (t - 0.60) / 0.40) ** 2.2) ** 0.5 if t < 1 else 0
            r = wide * full * (0.80 if side < 0 else 1.0) * rnd.uniform(0.93, 1.02)
            if t < 0.30:  # loose down near the quill
                r *= rnd.uniform(0.5, 1.15)
                lift = rnd.uniform(0.0, 0.5)
            else:
                lift = 0.72
            if any(abs(t - g) < 0.012 for g in gap):
                continue
            k = (t - 0.16) / 0.84
            tone = [b + (e - b) * k for b, e in zip(base, tip)]
            tone = [v * rnd.uniform(0.90, 1.08) for v in tone]
            if t < 0.30:
                tone = [v * 0.5 + d * 0.5 for v, d in zip(tone, down)]
            c.set_source_rgba(*[min(1, v) for v in tone], 0.96)
            c.set_line_width(5.5 if t > 0.3 else 3.2)
            c.move_to(x, y)
            c.curve_to(x + side * r * 0.45, y - r * lift * 0.18, x + side * r * 0.85, y - r * lift * 0.55, x + side * r, y - r * lift)
            c.stroke()
    c.move_to(*quill(0.0))
    for i in range(1, 40):
        c.line_to(*quill(i / 40))
    c.set_source_rgba(0.86, 0.80, 0.66, 1)
    c.set_line_width(9)
    c.stroke()
    return pixels(s)


def blood():
    """From animals/blood.png, one of the bigger splashes, dry."""
    im = np.asarray(Image.open("animals/blood.png").convert("RGB")).astype(np.float32) / 255
    h = im.shape[0] // 2
    k = cv2.resize(im[:h, h:], (S, S), interpolation=cv2.INTER_CUBIC)
    there = np.clip((k[..., 0] - 0.30) / 0.32, 0, 1)
    c = np.array([0.150, 0.030, 0.020]) + (np.array([0.070, 0.014, 0.010]) - np.array([0.150, 0.030, 0.020])) * k[..., 1:2]
    c = np.where(c < 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - 0.055)
    return np.dstack([c, there * 0.93])


def paw():
    """Pressed into soft ground: a pad, four toes and the points of the claws, dark in the middle with a pale rim."""
    s, c = canvas()
    c.set_source_rgba(1, 1, 1, 1)
    pad = [(0, -40), (120, 20), (190, 150), (110, 215), (0, 175), (-110, 215), (-190, 150), (-120, 20)]
    q = [(S / 2 + x, S / 2 + 90 + y) for x, y in pad]
    n = len(q)
    for i in range(n):
        a, b, d, e = q[i - 1], q[i], q[(i + 1) % n], q[(i + 2) % n]
        if i == 0:
            c.move_to(*b)
        c.curve_to(b[0] + (d[0] - a[0]) / 6, b[1] + (d[1] - a[1]) / 6, d[0] - (e[0] - b[0]) / 6, d[1] - (e[1] - b[1]) / 6, *d)
    c.fill()
    for x, y, a, w, h in ((-222, 40, -0.42, 66, 104), (-88, -112, -0.12, 70, 116), (88, -112, 0.12, 70, 116), (222, 40, 0.42, 66, 104)):
        c.save()
        c.translate(S / 2 + x, S / 2 + 40 + y)
        c.rotate(a)
        c.save()
        c.scale(w, h)
        c.arc(0, 0, 1, 0, math.tau)
        c.restore()
        c.fill()
        c.move_to(-13, -h - 26)
        c.line_to(0, -h - 78)
        c.line_to(13, -h - 26)
        c.close_path()
        c.fill()
        c.restore()
    m = pixels(s)[..., 3]
    soft, wide = cv2.GaussianBlur(m, (0, 0), 13), cv2.GaussianBlur(m, (0, 0), 34)
    g = np.random.default_rng(3).standard_normal((40, 40)).astype(np.float32)
    g = cv2.resize(g, (S, S), interpolation=cv2.INTER_CUBIC)
    press = np.clip(soft * 1.15 + 0.10 * g * soft, 0, 1)
    rim = np.clip(wide - soft, 0, 1) * 1.5
    c = np.array([0.150, 0.118, 0.082]) * press[..., None] + np.array([0.46, 0.39, 0.29]) * rim[..., None]
    a = np.clip(press * 0.86 + rim * 0.42, 0, 1)
    return np.dstack([c / np.maximum(press + rim, 1e-3)[..., None], a])


four = [feather((0.80, 0.70, 0.56), (0.50, 0.27, 0.13), 60, 800, 150, (0.90, 0.87, 0.80)), feather((0.93, 0.91, 0.86), (0.90, 0.87, 0.80), -46, 720, 175, (0.95, 0.94, 0.91)), blood(), paw()]
small = []
for a in four:
    p = a.copy()
    p[..., :3] *= p[..., 3:]
    p = cv2.resize(p, (KEPT, KEPT), interpolation=cv2.INTER_AREA)
    # What lies outside takes the colour of what is next to it, or its edge is dark from afar.
    spread = cv2.GaussianBlur(p, (0, 0), 9)
    colour = np.where(p[..., 3:] > 0.02, p[..., :3] / np.maximum(p[..., 3:], 1e-3), spread[..., :3] / np.maximum(spread[..., 3:], 1e-3))
    small.append(np.dstack([colour, p[..., 3]]))
sheet = np.vstack([np.hstack(small[:2]), np.hstack(small[2:])])
Image.fromarray((sheet.clip(0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save("animals/signs.png")
print("done")
