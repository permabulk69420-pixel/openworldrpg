"""Makes the wolf: animals/wolf.glb with his bodies for near and far, his fur and all his movements, and the pictures that go on them.

python3 tools/wolf.py [shape]      `shape` leaves the movements out, to look at him while he is being made
"""

import json
import struct
import sys
from pathlib import Path

import cv2
import numpy as np
import xatlas
from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene
from scipy.ndimage import distance_transform_edt, gaussian_filter

import wolf_coat as W
import wolf_shape as S

OUT = Path("animals")
SIZE, SKIN = 2048, 1888  # the picture, and how much of it the skin gets; the rest is for eyes, nose, mouth and ears
PATCH = {k: i for i, k in enumerate(("eye", "lid", "nose", "gum", "tooth", "tongue", "earback", "earin"))}
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def patch(name, u, v):
    """A spot in one of the small pictures at the foot of the sheet."""
    return np.stack([(256 * PATCH[name] + 6 + 244 * np.clip(u, 0, 1)) / SIZE, (SKIN + 6 + (SIZE - SKIN - 12) * np.clip(v, 0, 1)) / SIZE], -1)


class Part:
    """Corners with all that belongs to them. `hold` says which bones move each: a name, or one row of weights each."""

    def __init__(self):
        self.v, self.n, self.uv, self.t, self.w, self.c = [], [], [], [], [], []
        self.count = 0

    def add(self, v, t, uv, hold, n=None, colour=None):
        v, t = np.asarray(v, float), np.asarray(t, int)
        if n is None:
            n = normals(v, t)
        if isinstance(hold, str):
            hold = np.tile(np.eye(len(BONES))[BONES.index(hold)], (len(v), 1))
        for to, what in ((self.v, v), (self.n, n), (self.uv, uv), (self.t, t + self.count), (self.w, hold), (self.c, np.ones((len(v), 3)) if colour is None else colour)):
            to.append(np.asarray(what))
        self.count += len(v)

    def done(self):
        return [np.concatenate(x) for x in (self.v, self.n, self.uv, self.t, self.w, self.c)]


BONES = list(S.BONES)
AT = {k: p for k, (_, p) in S.BONES.items()}


def normals(v, t):
    a, b, c = v[t].transpose(1, 0, 2)
    f, n = np.cross(b - a, c - a), np.zeros_like(v)
    for i in range(3):
        np.add.at(n, t[:, i], f)
    return unit(n)


def grid(rows, cols, flip=False):
    i = (np.arange(rows - 1)[:, None] * cols + np.arange(cols - 1)).ravel()
    t = np.concatenate([np.c_[i, i + cols, i + 1], np.c_[i + 1, i + cols, i + cols + 1]])
    return t[:, ::-1] if flip else t


def outward(v, t, middle):
    """Turn a closed or cupped piece so that it faces away from a point."""
    n = normals(v, t)
    return t if ((v - middle) * n).sum() > 0 else t[:, ::-1]


# --- which bone holds what ----------------------------------------------------------------------------


def held(v, t):
    """Blender works out how the bones warm the skin round them; that is how much each moves it."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new("skin")
    me.from_pydata([tuple(p) for p in v], [], [tuple(map(int, f)) for f in t])
    skin = bpy.data.objects.new("skin", me)
    bpy.context.scene.collection.objects.link(skin)
    arm = bpy.data.objects.new("arm", bpy.data.armatures.new("arm"))
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    ends = {"Hips": AT["Loin"], "Loin": AT["Ribs"], "Ribs": AT["Chest"], "Chest": AT["NeckA"], "NeckA": AT["NeckB"], "NeckB": AT["Head"], "Head": (0, 0.868, 0.740),
            "TailA": AT["TailB"], "TailB": AT["TailC"], "TailC": AT["TailD"], "TailD": (0, 0.290, -0.638)}
    for s, k in S.SIDES:
        for a, b in (("Blade", "Arm"), ("Arm", "Elbow"), ("Elbow", "Wrist"), ("Wrist", "Paw"), ("Thigh", "Shin"), ("Shin", "Hock"), ("Hock", "Foot")):
            ends[a + k] = AT[b + k]
        for a in ("Paw", "Foot"):
            ends[a + k] = AT[a + k] + (0, -0.025, 0.075)
    for k, end in ends.items():
        b = arm.data.edit_bones.new(k)
        b.head, b.tail = AT[k], end
    bpy.ops.object.mode_set(mode="OBJECT")
    skin.select_set(True)
    arm.select_set(True)
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    w = np.zeros((len(v), len(BONES)))
    names = {g.index: BONES.index(g.name) for g in skin.vertex_groups}
    for p in me.vertices:
        for g in p.groups:
            w[p.index, names[g.group]] = g.weight
    print("held: %d corners have no bone" % (w.sum(1) < 1e-3).sum())
    # A little smoother than it comes, but not between one leg and the other.
    e = np.r_[t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]
    for _ in range(6):
        sum_, n = np.zeros_like(w), np.zeros(len(v))
        np.add.at(sum_, e[:, 0], w[e[:, 1]])
        np.add.at(n, e[:, 0], 1)
        w = w * 0.5 + 0.5 * sum_ / np.maximum(n, 1)[:, None]
    # The face is bone: it does not bend.
    stiff = W.ease((v[:, 2] - 0.485) / 0.05) * W.ease((v[:, 1] - 0.76) / 0.04)
    w = w * (1 - stiff[:, None])
    w[:, BONES.index("Head")] += stiff
    # But the throat and the corners of the mouth go some of the way with the jaw.
    slack = 0.62 * W.ease((0.829 - v[:, 1]) / 0.022) * W.ease((v[:, 2] - 0.470) / 0.05) * W.ease((0.62 - v[:, 2]) / 0.03) * W.ease((v[:, 1] - 0.755) / 0.02)
    w = w * (1 - slack[:, None])
    w[:, BONES.index("Jaw")] += slack
    return w / np.maximum(w.sum(1, keepdims=True), 1e-9)


# --- the sheet ----------------------------------------------------------------------------------------


def unwrap(v, t):
    # The face is looked at from close by and gets more of the sheet.
    m = (W.ease((v[:, 2] - 0.44) / 0.10) * W.ease((v[:, 1] - 0.74) / 0.05))[:, None]
    big = v + (v - (0, 0.87, 0.60)) * 0.75 * m
    a = xatlas.Atlas()
    a.add_mesh(big.astype("f"), t.astype(np.uint32))
    c, p = xatlas.ChartOptions(), xatlas.PackOptions()
    c.max_iterations = 4
    p.resolution, p.padding, p.bruteForce = 1870, 6, False
    a.generate(chart_options=c, pack_options=p)
    of, tri, uv = a[0]
    print("sheet: %d charts, %.0f%% full" % (a.chart_count, 100 * a.utilization))
    wide, high = a.width, a.height
    k = min((SIZE - 8) / wide, (SKIN - 8) / high)
    return of, tri.astype(int), (uv * (wide, high) * k + 4) / SIZE


def spots(v, tri, uv):
    """Which place on him every pixel of the sheet shows, and which triangle."""
    at, whose = np.zeros((SKIN, SIZE, 3), "f"), np.full((SKIN, SIZE), -1, np.int32)
    for i, (q, p) in enumerate(zip(uv[tri] * SIZE - 0.5, v[tri])):
        lo, hi = np.floor(q.min(0)).astype(int), np.ceil(q.max(0)).astype(int) + 1
        x, y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]))
        a, b, c = q
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(d) < 1e-9:
            continue
        s = ((c[1] - a[1]) * (x - a[0]) - (c[0] - a[0]) * (y - a[1])) / d
        r = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / d
        ok = (s >= -0.02) & (r >= -0.02) & (s + r <= 1.02) & (y >= 0) & (y < SKIN) & (x >= 0) & (x < SIZE)
        at[y[ok], x[ok]] = np.stack([1 - s[ok] - r[ok], s[ok], r[ok]], 1) @ p
        whose[y[ok], x[ok]] = i
    return at, whose


def paint(v, tri, uv, jaw_from):
    at, whose = spots(v, tri, uv)
    seen = whose >= 0
    img = np.zeros((SIZE, SIZE, 3), "f")
    p = at[seen]
    c = W.colour(p)
    # The lower jaw: pale outside, black at the lip, and gum on top.
    low = whose[seen] >= jaw_from
    q = p[low]
    n = normals(v, tri)[tri[whose[seen][low]]].mean(1)
    j = np.array([205, 196, 180], "f") * (1 + 0.10 * W.noise(q / 0.002)[:, None] + 0.05 * W.noise(q / 0.007)[:, None])
    j = j + (np.array([30, 26, 26]) - j) * W.ease((q[:, 1] - 0.8335 + 0.0008 * W.noise(q / 0.003)) / 0.004)[:, None]
    j = j + (np.array([112, 58, 56]) - j) * (W.ease((n[:, 1] - 0.75) / 0.2) * W.ease((q[:, 1] - 0.836) / 0.004))[:, None]
    c[low] = j
    img[:SKIN][seen] = c
    near = distance_transform_edt(~seen, return_distances=False, return_indices=True)
    img[:SKIN] = img[:SKIN][tuple(near)]
    # The small pictures.
    h, rng = SIZE - SKIN, np.random.default_rng(4)
    y, x = np.mgrid[0:h, 0:256]
    u, w = (x - 6) / 244, (y - 6) / (h - 12)
    r = np.hypot(u - 0.5, w - 0.5) * 2
    turn = np.arctan2(w - 0.5, u - 0.5)
    streak = np.array([np.interp(turn, np.linspace(-np.pi, np.pi, 240), rng.normal(size=240)) for _ in range(1)])[0]
    amber = np.array([196, 128, 44]) * (1.12 - 0.35 * W.ease((r - 0.18) / 0.30))[..., None] * (1 + 0.13 * streak)[..., None]
    amber = amber + (np.array([226, 176, 84]) - amber) * np.exp(-(((r - 0.25) / 0.07) ** 2))[..., None] * 0.6
    eye = amber + (np.array([26, 17, 12]) - amber) * W.ease((r - 0.53) / 0.07)[..., None]
    eye = eye + (np.array([6, 5, 5]) - eye) * W.ease((0.215 - r) / 0.03)[..., None]
    hair = gaussian_filter(rng.normal(size=(h, 256)), (7, 0.7)) * 6
    fur = lambda a, b, k: (np.array(a) + (np.array(b) - np.array(a)) * k[..., None]) * (1 + 0.16 * hair)[..., None]
    edge = np.abs(u - 0.5) * 2
    pics = {
        "eye": eye,
        "lid": fur([18, 15, 15], [92, 79, 66], W.ease((w - 0.22) / 0.45)),
        "nose": np.array([31, 28, 29]) * (1 + 0.25 * gaussian_filter(rng.normal(size=(h, 256)), 1.6) * 3)[..., None],
        "gum": np.array([98, 47, 46]) * (1.1 - 0.5 * w)[..., None],
        "tooth": np.array([214, 201, 170]) * (1 - 0.35 * w**2)[..., None],
        "tongue": np.array([158, 82, 84]) * (1 - 0.28 * np.exp(-(((u - 0.5) / 0.05) ** 2)) + 0.05 * rng.normal(size=(h, 256)))[..., None],
        "earback": fur([112, 88, 66], [66, 57, 51], np.maximum(W.ease((edge - 0.72) / 0.2), W.ease((0.25 - w) / 0.2) * 0.8)),
        "earin": fur([196, 178, 150], [92, 70, 61], W.ease((0.62 - edge) / 0.35) * W.ease((w - 0.12) / 0.2) * 0.85) * (1 - 0.55 * W.ease((edge - 0.90) / 0.08))[..., None],
    }
    for k, pic in pics.items():
        img[SKIN:, 256 * PATCH[k] : 256 * PATCH[k] + 256] = pic
    cv2.imwrite(str(OUT / "wolf_albedo.jpg"), img[..., ::-1].clip(0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 93])


# --- eyes, nose, teeth and ears --------------------------------------------------------------------------


def ball(at, r, n=14, m=9):
    a, b = np.meshgrid(np.linspace(0, 2 * np.pi, n + 1), np.linspace(-np.pi / 2, np.pi / 2, m + 1))
    v = np.stack([np.cos(a) * np.cos(b), np.sin(b), np.sin(a) * np.cos(b)], -1).reshape(-1, 3) * r + at
    return v, outward(v, grid(m + 1, n + 1), np.asarray(at)), a.ravel(), b.ravel()


def spike(part, foot, tip, r, hold, sides=6):
    """A tooth or a claw, bent a little."""
    foot, tip = np.asarray(foot, float), np.asarray(tip, float)
    d = unit(tip - foot)
    x = unit(np.cross(d, (0.3, 0.2, 1.0)))
    y = np.cross(d, x)
    rows = []
    for t, k in ((0, 1.0), (0.45, 0.80), (0.8, 0.42), (1.0, 0.04)):
        for a in np.linspace(0, 2 * np.pi, sides + 1):
            rows.append(foot + (tip - foot) * t + (x * np.cos(a) + y * np.sin(a)) * r * k)
    v = np.array(rows)
    t = outward(v, grid(4, sides + 1), (foot + tip) / 2)
    k = np.repeat([0, 0.45, 0.8, 1.0], sides + 1)
    return v, t, k


def face(part):
    for s, side in S.SIDES:
        # The eyeball looks out to the side as much as ahead, and its corners slant.
        at = AT["Lid" + side] + (s * 0.0070, 0.0010, 0.0035)
        out = unit(np.array([s * 0.66, 0.10, 0.74]))
        right = unit(np.cross((0, 1, 0), out))
        up = np.cross(out, right)
        lean = np.radians(20) * s  # the outer corner is higher
        right, up = right * np.cos(lean) + up * np.sin(lean), up * np.cos(lean) - right * np.sin(lean)
        r = 0.0148
        rows, tex = [], []
        for b in np.radians((0, 9, 18, 27, 36, 50, 70, 95)):
            for a in np.linspace(0, 2 * np.pi, 17):
                d = out * np.cos(b) + (right * np.cos(a) + up * np.sin(a)) * np.sin(b)
                rows.append(at + d * r * (1.045 if b < 0.4 else 1.0))
                k = min(b / np.radians(82), 1) / 2
                tex.append((0.5 + k * np.cos(a), 0.5 + k * np.sin(a)))
        v = np.array(rows)
        part.add(v, outward(v, grid(8, 17), at), patch("eye", *np.array(tex).T), "Head", unit(v - at))
        for top in (True, False):
            # The lid is a piece of a slightly larger ball, from the slit outwards.
            rows, tex = [], []
            wide = np.radians(52)
            for k, e in enumerate(np.linspace(0, 1, 5)):
                for a in np.linspace(-1, 1, 13):
                    slit = np.radians(20 if top else -16) * (1 - a * a) ** 0.8
                    lift = slit + ((np.radians(88) if top else np.radians(-80)) - slit) * e
                    d = out * np.cos(a * wide) * np.cos(lift) + right * np.sin(a * wide) * np.cos(lift) + up * np.sin(lift)
                    rows.append(at + d * r * (1.10 + 0.10 * min(1, e * 3) * (1 - a * a)))
                    tex.append(((a + 1) / 2, e))
            v = np.array(rows)
            part.add(v, outward(v, grid(5, 13), at), patch("lid", *np.array(tex).T), ("Lid" + side) if top else "Head")
        ear(part, s, side)
    # The nose: a pad with two nostrils that open to the sides.
    q = S.Soup((-0.03, 0.85, 0.745), (0.03, 0.905, 0.80), 0.0011)
    q.blob((0, 0.8800, 0.7665), (0.0225, 0.0170, 0.0165), 0.004, -0.15)
    q.blob((0.0125, 0.8765, 0.7690), (0.0110, 0.0115, 0.0135), 0.007)
    q.blob((0, 0.8610, 0.7690), (0.0050, 0.0110, 0.0090), 0.007)
    hole = 1 - np.sqrt(((q.X - 0.0110) / 0.0052) ** 2 + ((q.y - 0.8770) / 0.0046) ** 2 + ((q.z - 0.7835) / 0.0085) ** 2)
    slot = 1 - np.sqrt(((q.X - 0.0190) / 0.0070) ** 2 + ((q.y - 0.8745) / 0.0022) ** 2 + ((q.z - 0.7780) / 0.0090) ** 2)
    line = 1 - np.sqrt((q.X / 0.0011) ** 2 + ((q.y - 0.866) / 0.0140) ** 2 + ((q.z - 0.7830) / 0.0060) ** 2)
    for h, k in ((hole, 0.0045), (slot, 0.0022), (line, 0.0011)):
        q.f = np.maximum(q.f, (h * k).astype("f"))
    v, t = q.skin(700)
    part.add(v, t, patch("nose", (v[:, 0] + 0.03) / 0.06, (0.905 - v[:, 1]) / 0.055), "Head")
    # Gums, teeth and tongue: only seen when he opens his mouth.
    for hold, y, d in (("Head", 0.8335, -1), ("Jaw", 0.8400, 1)):
        back = -0.012 if d > 0 else 0
        for s in (1, -1):
            cheek = [((0.0390 - 0.0023 * i) * s, y, 0.625 + 0.0165 * i + back) for i in range(6)]
            for i, foot in enumerate(cheek):
                high = (0.0125, 0.0150, 0.0115, 0.0100, 0.0085, 0.0070)[i]
                v, t, k = spike(part, foot, np.add(foot, (0, high * d, -0.002)), 0.0060 - 0.0004 * i, hold, 5)
                part.add(v, t, patch("tooth", np.full(len(v), 0.5), 1 - k), hold)
            foot = ((0.0260 if d < 0 else 0.0205) * s, y, (0.737 if d < 0 else 0.7440) + back)
            v, t, k = spike(part, foot, np.add(foot, (0.002 * s * -d, 0.0245 * d, -0.006)), 0.0058, hold, 7)
            part.add(v, t, patch("tooth", np.full(len(v), 0.5), 1 - k), hold)
            for i in range(3):
                foot = ((0.0035 + 0.0065 * i) * s, y, 0.7475 - 0.002 * i * i + back)
                v, t, k = spike(part, foot, np.add(foot, (0, 0.0085 * d, 0)), 0.0033, hold, 5)
                part.add(v, t, patch("tooth", np.full(len(v), 0.5), 1 - k), hold)
        v, t, a, b = ball((0, y - 0.001 * d, 0.680 + back), (0.036, 0.0045, 0.075))
        part.add(v, t, patch("gum", a / 6.3, b / 3.2 + 0.5), hold)
    v, t, a, b = ball((0, 0.8425, 0.652), (0.0225, 0.0068, 0.078))
    part.add(v, t, patch("tongue", v[:, 0] / 0.045 + 0.5, (v[:, 2] - 0.57) / 0.16), "Jaw")
    # Claws.
    for leg, long, wide in (("Paw", 0.086, 0.040), ("Foot", 0.082, 0.037)):
        for s, side in S.SIDES:
            x, _, z = AT[leg + side]
            for toe in (-1.5, -0.5, 0.5, 1.5):
                ahead = long * (0.62 if abs(toe) < 1 else 0.42)
                foot = np.array([x + s * toe * wide * 0.52, 0.0205, z + ahead + 0.011])
                v, t, k = spike(part, foot, foot + (0, -0.0140, 0.0150), 0.0040, leg + side, 5)
                part.add(v, t, patch("nose", np.full(len(v), 0.1), k * 0.3), leg + side)


def ear(part, s, side):
    """Cupped, round at the tip, opening ahead and out to the side."""
    foot = AT["Ear" + side]
    up = unit(np.array([s * 0.36, 0.93, -0.06]))
    ahead = np.array([s * 0.45, 0, 0.89])
    ahead = unit(ahead - up * (ahead @ up))
    across = np.cross(up, ahead) * s  # towards the outside
    H, turn = 0.103, np.radians(74)
    shells = {}
    for inner in (False, True):
        rows, tex = [], []
        for h in (-0.22, 0.0, 0.2, 0.4, 0.58, 0.74, 0.87, 0.96, 1.0):
            k = max(h, 0)
            w = 0.0395 * max(1 - k, 0.002) ** 0.62 * (1 + 0.10 * np.sin(np.pi * k)) + (0.004 if h < 0 else 0)
            R = w / np.sin(turn)
            for u in np.linspace(-1, 1, 11):
                a = u * turn
                thick = 0.0030 * (1 - u * u) * (1 - k**3) + 0.0004
                r = R - (thick if inner else 0)
                bend = across * (0.006 * k * k) - ahead * 0.010 * k * k
                rows.append(foot + up * H * h + across * r * np.sin(a) - ahead * (r * np.cos(a) - R * np.cos(turn)) * 0.92 + bend)
                tex.append(((u + 1) / 2, 1 - k))
        v = np.array(rows)
        t = grid(9, 11)
        n = normals(v, t)
        # The back looks back.
        if ((n @ -ahead).mean() > 0) == inner:
            t = t[:, ::-1]
        part.add(v, t, patch("earin" if inner else "earback", *np.array(tex).T), "Ear" + side)


# --- loose hair -------------------------------------------------------------------------------------------


def locks():
    """Eight locks of hair on a small sheet: thick at the root, and running out into points."""
    rng = np.random.default_rng(12)
    big = 4
    img, a = np.zeros((512 * big // 2, 512 * big // 2), "f"), np.zeros((512 * big // 2, 512 * big // 2), "f")
    n = len(img)
    for tile in range(8):
        cx, cy = (tile % 4 + 0.5) * n / 4, (tile // 4) * n / 2
        tips = [(rng.uniform(-0.80, 0.80), rng.uniform(0.50, 0.97)) for _ in range(11)]
        for i in range(105):
            tip = tips[rng.integers(11)]
            x0 = np.clip(tip[0] * 0.85 + rng.normal() * 0.22, -0.90, 0.90)
            end = min(tip[1] * rng.uniform(0.60, 1.08), 0.99)
            light, bend = rng.uniform(0.45, 1.0), rng.normal() * 0.09
            u = np.linspace(0, 1, 24)
            x = x0 + (tip[0] - x0) * u**1.5 + bend * np.sin(u * np.pi)
            pts = np.stack([cx + x * n / 8 * 0.94, cy + n / 2 * (0.02 + 0.95 * end * u)], 1)
            for k in range(23):
                wide = max(1, int(round(big * 0.95 * (1.30 - u[k]))))
                p, q = tuple(int(c * 16) for c in pts[k]), tuple(int(c * 16) for c in pts[k + 1])
                cv2.line(img, p, q, float(light * (0.70 + 0.35 * u[k])), wide, cv2.LINE_AA, 4)
                cv2.line(a, p, q, 1.0, wide, cv2.LINE_AA, 4)
    img, a = (cv2.resize(m, (512, 512), interpolation=cv2.INTER_AREA) for m in (img, a))
    near = distance_transform_edt(a < 0.3, return_distances=False, return_indices=True)
    img = np.where(a > 0.3, img / np.maximum(a, 0.3), (img / np.maximum(a, 0.3))[tuple(near)])
    cv2.imwrite(str(OUT / "wolf_fur.png"), (np.dstack([img, img, img, a]).clip(0, 1) * 255).astype(np.uint8))


def long_at(p):
    """How long his hair is at each place, in metres, and how thick it stands there."""
    x, y, z = p.T
    X = np.abs(x)
    e, b = W.ease, lambda a, r: np.exp(-((a / r) ** 2))
    long = 0.030 + 0.016 * e((y - 0.70) / 0.06)
    much = np.full(len(p), 0.42) + 0.3 * e((y - 0.72) / 0.05)
    ruff = e((z - 0.22) / 0.12) * e((y - 0.52) / 0.10)
    long += 0.026 * ruff * (1 - 0.65 * e((y - 0.80 - 0.30 * (z - 0.30)) / 0.05))
    much += 0.6 * ruff
    under = e((0.50 - y) / 0.05) * e((y - 0.38) / 0.02) * e((z + 0.30) / 0.05) * e((0.32 - z) / 0.04)
    long += 0.012 * under
    much += 0.35 * under
    rear = e((-0.43 - z) / 0.03) * e((y - 0.42) / 0.06)
    long += 0.012 * rear
    much += 0.4 * rear
    tail = e((-0.50 - z) / 0.03) * e((0.68 - y) / 0.05)
    long += 0.030 * tail
    much += 1.9 * tail
    head = e((z - 0.445) / 0.03) * e((y - 0.76) / 0.04)
    cheek = head * e((X - 0.075) / 0.02) * e((0.93 - y) / 0.04) * e((0.545 - z) / 0.03)
    long = long * (1 - head) + head * 0.044 * cheek
    much = much * (1 - head) + head * 1.1 * cheek
    legs = e((0.43 - y) / 0.07) * (1 - tail)
    behind = legs * e((y - 0.20) / 0.05) * np.maximum(b(z - 0.150, 0.022), b(z + 0.42 + 0.35 * (0.36 - y), 0.03))
    long = long * (1 - legs) + legs * 0.030 * (behind > 0.3)
    much = much * (1 - legs) + legs * 0.8 * behind
    return long, much


def fur(part, v, t, w, count, segments, wide=1.0):
    """Strips of loose hair, more where he is shaggy, each in the colour of the coat under it."""
    rng = np.random.default_rng(31)
    a, b, c = v[t].transpose(1, 0, 2)
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    long, much = long_at((a + b + c) / 3)
    p = area * much
    i = rng.choice(len(t), count, p=p / p.sum())
    r = rng.dirichlet((1, 1, 1), count)
    root = np.einsum("ij,ijk->ik", r, v[t[i]])
    n = unit(np.einsum("ij,ijk->ik", r, normals(v, t)[t[i]]))
    hold = np.einsum("ij,ijk->ik", r, w[t[i]])
    long, _ = long_at(root)
    long = long * rng.uniform(0.75, 1.25, count)
    keep = long > 0.012
    root, n, hold, long = root[keep], n[keep], hold[keep], long[keep]
    d = W.comb(root) + rng.normal(size=root.shape) * 0.13
    along = unit(d - n * (d * n).sum(1, keepdims=True))
    side = unit(np.cross(n, along) + n * rng.uniform(-0.55, 0.55, (len(n), 1)))
    # The coat round the root as it is painted, seen from a little way off.
    tint = np.mean([W.colour(root + rng.normal(size=root.shape) * 0.004) / 255 for _ in range(8)], 0) * rng.uniform(0.80, 1.20, (len(n), 1))
    tile = rng.integers(8, size=len(n))
    k = np.linspace(0, 1, segments + 1)
    V, N, T, H, C = [], [], [], [], []
    half = long * 0.36 * wide
    tint = tint * (0.80 + 0.20 * W.ease((long - 0.030) / 0.025))[:, None]  # short hair lies flat and shows less
    for u in k:
        lift = 0.30 * (1 - (1 - u) ** 1.5) * long
        at = root + along * (long * u)[:, None] + n * (lift - 0.004)[:, None]
        for s in (-1, 1):
            V.append(at + side * (half * s * (1 - 0.12 * u))[:, None])
            N.append(unit(n + along * 0.25 * u))
            T.append(np.stack([(tile % 4 + 0.5 + s * 0.47) / 4, (tile // 4 + 0.03 + 0.94 * u) / 2], 1))
            H.append(hold)
            C.append(tint * (0.95 + 0.36 * u))
    m = 2 * (segments + 1)
    V, N, T, H, C = (np.stack(q, 1).reshape(-1, q[0].shape[1]) for q in (V, N, T, H, C))
    tri = np.concatenate([[(2 * j, 2 * j + 2, 2 * j + 1), (2 * j + 1, 2 * j + 2, 2 * j + 3)] for j in range(segments)])
    part.add(V, (np.arange(len(root))[:, None, None] * m + tri).reshape(-1, 3), T, H, N, C.clip(0, 1))


def shade(v, n, solid, reach=0.30, rays=96):
    """How much light his own body leaves at each corner."""
    scene = EmbreeScene()
    keep = TriangleMesh(scene, solid[0].astype("f"), solid[1].astype(np.int32))  # noqa: F841
    out, sum_ = np.zeros(len(v)), np.zeros(len(v))
    for i in range(rays):
        y = (i + 0.5) / rays * 2 - 1
        r = np.sqrt(1 - y * y)
        d = np.array([r * np.sin(i * 2.39996), y, r * np.cos(i * 2.39996)])
        k = n @ d
        ok = k > 0.02
        far = scene.run((v[ok] + n[ok] * 0.003).astype("f"), np.tile(d, (ok.sum(), 1)).astype("f"), query="DISTANCE")
        out[ok] += k[ok] * (1 - np.exp(-np.minimum(far, 5) / reach * 2.2))
        sum_[ok] += k[ok]
    return np.clip(out / np.maximum(sum_, 1e-6), 0, 1)


# --- writing it down ------------------------------------------------------------------------------------------


def lighter(part, count):
    """The same with fewer triangles, for further off."""
    import bpy

    v, n, uv, t, w, c = part
    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new("m")
    me.from_pydata([tuple(p) for p in v], [], [tuple(map(int, f)) for f in t])
    layer = me.uv_layers.new(name="uv")
    at = np.zeros(len(me.loops), int)
    me.loops.foreach_get("vertex_index", at)
    layer.data.foreach_set("uv", uv[at].ravel())
    o = bpy.data.objects.new("m", me)
    bpy.context.scene.collection.objects.link(o)
    for i, k in enumerate(BONES):
        g = o.vertex_groups.new(name=k)
        for j in np.nonzero(w[:, i] > 0.002)[0]:
            g.add([int(j)], float(w[j, i]), "REPLACE")
    bpy.context.view_layer.objects.active = o
    weld = o.modifiers.new("weld", "WELD")
    weld.merge_threshold = 0.00001
    d = o.modifiers.new("less", "DECIMATE")
    d.ratio = count / len(t)
    for k in ("weld", "less"):
        bpy.ops.object.modifier_apply(modifier=k)
    me.calc_loop_triangles()
    seen, V, UV, H, T = {}, [], [], [], []
    layer = me.uv_layers[0].data
    for tri in me.loop_triangles:
        for q in tri.loops:
            p, m = me.loops[q].vertex_index, layer[q].uv
            key = (p, round(m[0], 5), round(m[1], 5))
            if key not in seen:
                seen[key] = len(V)
                V.append(p)
                UV.append(tuple(m))
            T.append(seen[key])
    co = np.array([p.co[:] for p in me.vertices])
    hold = np.zeros((len(co), len(BONES)))
    for p in me.vertices:
        for g in p.groups:
            hold[p.index, g.group] = g.weight
    faces = np.array([[me.loops[q].vertex_index for q in tri.loops] for tri in me.loop_triangles])
    nn = normals(co, faces)
    V = np.array(V)
    return [co[V], nn[V], np.array(UV), np.array(T).reshape(-1, 3), hold[V], np.ones((len(V), 3))]


def write(path, meshes, clips):
    """clips: name -> (times, {bone: turns as quaternions x y z w}, {bone: moves})"""
    data, gl = bytearray(), {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": "Wolf", "children": [1]}], "meshes": [], "accessors": [],
                             "bufferViews": [], "skins": [], "animations": [], "materials": [{"name": "Coat"}, {"name": "Fur"}]}

    def put(a, kind="f"):
        a = np.asarray(a, {"f": "<f4", "H": "<u2", "B": "u1", "I": "<u4"}[kind])
        gl["bufferViews"].append({"buffer": 0, "byteOffset": len(data), "byteLength": a.nbytes})
        data.extend(a.tobytes())
        data.extend(bytes(-len(data) % 4))
        info = {"bufferView": len(gl["bufferViews"]) - 1, "componentType": {"f": 5126, "H": 5123, "B": 5121, "I": 5125}[kind], "count": len(a),
                "type": {1: "SCALAR", 2: "VEC2", 3: "VEC3", 4: "VEC4", 16: "MAT4"}[a.size // len(a)]}
        if info["type"] in ("VEC3", "SCALAR"):
            info.update(min=np.atleast_1d(a.min(0)).tolist(), max=np.atleast_1d(a.max(0)).tolist())
        gl["accessors"].append(info)
        return len(gl["accessors"]) - 1

    bind = []
    for k in BONES:
        on = S.BONES[k][0]
        if on:
            gl["nodes"][1 + BONES.index(on)].setdefault("children", []).append(len(gl["nodes"]))
        gl["nodes"].append({"name": k, "translation": (AT[k] - (AT[on] if on else 0)).tolist()})
        m = np.eye(4)
        m[3, :3] = -AT[k]
        bind.append(m.ravel())
    gl["skins"] = [{"skeleton": 1, "joints": list(range(1, len(BONES) + 1)), "inverseBindMatrices": put(bind)}]
    for name, (v, n, uv, t, w, c) in meshes.items():
        top = np.argsort(-w, 1)[:, :4]
        hold = np.take_along_axis(w, top, 1)
        hold = hold / np.maximum(hold.sum(1, keepdims=True), 1e-9)
        gl["meshes"].append({"name": name, "primitives": [{"material": int("Fur" in name), "indices": put(t.ravel(), "I" if len(v) > 65535 else "H"), "attributes": {
            "POSITION": put(v), "NORMAL": put(n), "TEXCOORD_0": put(uv), "COLOR_0": put(np.c_[c, np.ones(len(c))]), "JOINTS_0": put(top, "B"), "WEIGHTS_0": put(hold)}}]})
        gl["nodes"][0]["children"].append(len(gl["nodes"]))
        gl["nodes"].append({"name": name, "mesh": len(gl["meshes"]) - 1, "skin": 0})
        print("%-10s %6d triangles, %6d corners" % (name, len(t), len(v)))
    for name, (times, turns, moves) in clips.items():
        s, ch, at = [], [], put(times)
        for path_, what in (("rotation", turns), ("translation", moves)):
            for k, a in what.items():
                if path_ == "translation":
                    a = np.asarray(a) + gl["nodes"][1 + BONES.index(k)]["translation"]
                ch.append({"sampler": len(s), "target": {"node": 1 + BONES.index(k), "path": path_}})
                s.append({"input": at, "output": put(a), "interpolation": "LINEAR"})
        gl["animations"].append({"name": name, "samplers": s, "channels": ch})
    if not clips:
        del gl["animations"]
    gl["buffers"] = [{"byteLength": len(data)}]
    j = json.dumps(gl, separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    Path(path).write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(j) + len(data), len(j), b"JSON") + j + struct.pack("<I4s", len(data), b"BIN\0") + data)


def main(clips):
    (bv, bt), (jv, jt) = S.body(), S.jaw()
    w = held(bv, bt)
    jw = np.zeros((len(jv), len(BONES)))
    jw[:, BONES.index("Jaw")] = 1
    v, t = np.concatenate([bv, jv]), np.concatenate([bt, jt + len(bv)])
    w = np.concatenate([w, jw])
    n = np.concatenate([normals(bv, bt), normals(jv, jt)])
    of, tri, uv = unwrap(v, t)
    paint(v[of], tri, uv, len(bt))
    locks()
    coat = Part()
    coat.add(v[of], tri, uv, w[of], n[of])
    face(coat)
    near = coat.done()
    solid = (v, t)
    hair = Part()
    fur(hair, bv, bt, w[: len(bv)], 3300, 2, 0.85)
    hair = hair.done()
    meshes = {"LOD0": near, "Fur0": hair, "LOD1": lighter(near, 5200), "LOD2": lighter(near, 1300)}
    for name, m in meshes.items():
        own = shade(m[0], m[1], solid)
        m[5] = m[5] * 1.0
        if "Fur" in name:
            m[5] *= (0.45 + 0.55 * own)[:, None]
        else:
            # Red is what his own body leaves of the light. Green says where the pelt comes off, and blue how late.
            y, z = m[0][:, 1], m[0][:, 2]
            m[5][:, 0] = own
            m[5][:, 1] = np.clip((y - 0.30) / 0.08, 0, 1) * np.clip((0.46 - z) / 0.05, 0, 1) * np.clip((z + 0.52) / 0.04, 0, 1)
            m[5][:, 2] = np.clip((y - 0.40) / 0.42, 0, 1)
    write(OUT / "wolf.glb", meshes, clips)


if __name__ == "__main__":
    if "shape" in sys.argv:
        main({})
    else:
        import wolf_moves

        main(wolf_moves.clips())
