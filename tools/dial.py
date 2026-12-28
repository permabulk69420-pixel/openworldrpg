"""The dial in the book that shows the hour: book/dial.webp. Noon is at the top and midnight at the bottom, and it goes round the
way the sun does. The bright part is from when the sun comes up to when it goes down (RISE and DOWN in world/day.gd). The hand
is drawn by book/dial.gd. From the root of the repo: python3 tools/dial.py
"""

import math
import random

import cairocffi as cairo
import cv2
import numpy as np
from PIL import Image

S, KEPT = 1536, 512
C = S / 2
RISE, DOWN = 6.0, 20.0
INK, GOLD, RED = (0.105, 0.058, 0.030), (0.80, 0.58, 0.20), (0.62, 0.13, 0.08)
R = 690  # the outer edge
FACE, NIGHT = 520, 520

turn = lambda hour: (hour - 12) / 24 * math.tau  # from the top, clockwise
at = lambda hour, r: (C + math.sin(turn(hour)) * r, C - math.cos(turn(hour)) * r)
rnd = random.Random(5)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ring(c, r):
    c.new_sub_path()
    c.arc(C, C, r, 0, math.tau)


# --- the sky, by hand: a wash that is laid unevenly
yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
hour = (np.arctan2(xx - C, -(yy - C)) / math.tau * 24 + 12) % 24
far = np.hypot(xx - C, yy - C)
cloud = lambda size, seed: cv2.resize(np.random.default_rng(seed).standard_normal((int(S / size) + 3,) * 2).astype(np.float32), (S, S), interpolation=cv2.INTER_CUBIC)
day, dusk, night = np.array([0.45, 0.62, 0.72]), np.array([0.80, 0.42, 0.24]), np.array([0.085, 0.13, 0.27])
wash = 1 + 0.07 * cloud(260, 1) + 0.05 * cloud(70, 2) + 0.03 * cloud(18, 3)
edge = hour + 0.10 * cloud(120, 4)
light = step(RISE - 0.2, RISE + 1.8, edge) * step(DOWN + 0.2, DOWN - 1.8, edge)
glow = np.exp(-(((edge - RISE - 0.35) / 0.8) ** 2)) + np.exp(-(((edge - DOWN + 0.35) / 0.8) ** 2))
sky = night + (day - night) * light[..., None]
sky = sky + (dusk - sky) * np.clip(glow * 0.85, 0, 1)[..., None]
sky = sky + (np.array([0.80, 0.80, 0.70]) - sky) * (light * step(FACE, 60, far) * 0.42)[..., None]
sky = np.clip(sky * wash[..., None], 0, 1)
art = np.dstack([sky, np.ones((S, S))])
pic = cairo.ImageSurface.create_for_data(bytearray((art[..., [2, 1, 0, 3]] * 255 + 0.5).astype(np.uint8).tobytes()), cairo.FORMAT_ARGB32, S, S)

out = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
c = cairo.Context(out)
# the band with the hours, in gold leaf
ring(c, R)
ring(c, FACE)
c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
shine = cairo.LinearGradient(120, 60, S - 160, S - 80)
for k, v in ((0, 1.12), (0.28, 0.92), (0.46, 1.16), (0.66, 0.90), (1, 1.05)):
    shine.add_color_stop_rgb(k, *[min(1, q * v) for q in GOLD])
c.set_source(shine)
c.fill()
c.set_fill_rule(cairo.FILL_RULE_WINDING)
ring(c, FACE)
c.set_source_surface(pic, 0, 0)
c.fill()

# --- stars, the moon and the sun
def star(x, y, r, points=6, col=(0.93, 0.80, 0.45)):
    a0 = rnd.random() * math.tau
    for i in range(points * 2):
        a, q = a0 + i * math.pi / points, r if i % 2 == 0 else r * 0.38
        c.line_to(x + math.cos(a) * q, y + math.sin(a) * q)
    c.close_path()
    c.set_source_rgb(*col)
    c.fill()


placed = []
while len(placed) < 26:
    h, r = rnd.uniform(DOWN + 0.9, RISE + 24 - 0.9) % 24, rnd.uniform(150, FACE - 34)
    x, y = at(h, r)
    mx, my = at(1, 310)
    if math.hypot(x - mx, y - my) > 150 and all(math.hypot(x - a, y - b) > 62 for a, b in placed):
        placed.append((x, y))
        star(x, y, rnd.choice((9, 12, 12, 19)), rnd.choice((5, 6, 6, 8)))

mx, my = at(1, 310)
c.push_group()
c.arc(mx, my, 98, 0, math.tau)
c.set_source_rgb(0.90, 0.87, 0.76)
c.fill()
c.set_operator(cairo.OPERATOR_CLEAR)
c.arc(mx + 46, my - 26, 84, 0, math.tau)
c.fill()
c.set_operator(cairo.OPERATOR_OVER)
c.pop_group_to_source()
c.paint()
edge_ = lambda: (c.set_source_rgba(*INK, 0.95), c.set_line_width(7))
c.save()
c.arc(mx, my, 98, 0, math.tau)
c.clip()
c.arc(mx + 46, my - 26, 84, 0, math.tau)
edge_(), c.stroke()
c.restore()
c.save()
c.rectangle(0, 0, S, S)
c.new_sub_path()
c.arc_negative(mx + 46, my - 26, 84, math.tau, 0)
c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
c.clip()
c.arc(mx, my, 98, 0, math.tau)
edge_(), c.stroke()
c.restore()

sx, sy = at(13, 300)
for i in range(16):
    a = i / 16 * math.tau
    long, wide = (182, 0.105) if i % 2 == 0 else (150, 0.075)
    c.move_to(sx + math.cos(a - wide) * 98, sy + math.sin(a - wide) * 98)
    if i % 2 == 0:
        c.line_to(sx + math.cos(a) * long, sy + math.sin(a) * long)
    else:
        w = 0.14
        c.curve_to(sx + math.cos(a + w) * 118, sy + math.sin(a + w) * 118, sx + math.cos(a - w) * 138, sy + math.sin(a - w) * 138, sx + math.cos(a) * long, sy + math.sin(a) * long)
    c.line_to(sx + math.cos(a + wide) * 98, sy + math.sin(a + wide) * 98)
    c.close_path()
    c.set_source_rgb(*(GOLD if i % 2 == 0 else (0.80, 0.36, 0.13)))
    c.fill_preserve()
    c.set_source_rgba(*INK, 0.9)
    c.set_line_width(4.5)
    c.stroke()
c.arc(sx, sy, 100, 0, math.tau)
g = cairo.RadialGradient(sx - 30, sy - 34, 8, sx, sy, 104)
g.add_color_stop_rgb(0, 0.98, 0.86, 0.50)
g.add_color_stop_rgb(1, 0.86, 0.60, 0.18)
c.set_source(g)
c.fill_preserve()
edge_(), c.stroke()

# --- the hours
c.set_line_cap(cairo.LINE_CAP_ROUND)
for h in range(24):
    big = h % 6 == 0
    if big:
        continue
    three = h % 3 == 0
    c.move_to(*at(h, FACE + 22))
    c.line_to(*at(h, FACE + (118 if three else 74)))
    c.set_source_rgba(*INK, 0.95)
    c.set_line_width(13 if three else 8)
    c.stroke()
c.select_font_face("serif")
face = "book/fonts/Almendra-Bold.ttf"
paint = lambda r, w: (ring(c, r), c.set_source_rgba(*INK, 0.96), c.set_line_width(w), c.stroke())
paint(R - 5, 11), paint(R - 26, 3.5), paint(FACE + 2, 10)

a = np.frombuffer(bytes(out.get_data()), np.uint8).reshape(S, S, 4)[..., [2, 1, 0, 3]].copy()
im = Image.fromarray(a, "RGBA")
from PIL import ImageDraw, ImageFont  # noqa: E402

font = ImageFont.truetype(face, 128)
for h, words in ((12, "XII"), (18, "VI"), (0, "XII"), (6, "VI")):
    x, y = at(h, (R + FACE) / 2 - 8)
    ImageDraw.Draw(im).text((x, y), words, font=font, fill=tuple(int(v * 255) for v in INK) + (245,), anchor="mm")
# a little of the skin shows through all of it
a = np.asarray(im).astype(np.float32) / 255
grain = 1 + 0.035 * cloud(5, 9) + 0.03 * cloud(33, 10)
a[..., :3] = np.clip(a[..., :3] * grain[..., None], 0, 1)
pre = a.copy()
pre[..., :3] *= a[..., 3:]
small = cv2.resize(pre, (KEPT, KEPT), interpolation=cv2.INTER_AREA)
small[..., :3] /= np.maximum(small[..., 3:], 1e-3)
Image.fromarray((small.clip(0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save("book/dial.webp", quality=92, method=6)
print("done")
