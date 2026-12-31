"""The skin of your own hands. From the root of the repo:

    python3 /home/claude/work/hh/bl.py - tools/skin.py [size]

Writes player/hands/skin/<left|right>_<albedo|normal|roughness>.png for the two models in player/hands. Nothing in them is a
photo: every spot of the picture knows where on the hand it is, how far along which finger and on which side of it, and from
that come wrinkles over the joints, the creases of the palm, tendons, veins, nails and the fine net that all skin has.
Heights are in metres. A leather glove is on the same model and has a surface of its own: its slopes are the green and the
blue of the picture whose red is how rough the skin is. How opaque the picture of the colours is says how dark the leather is,
up to a half, and beyond that where there is thread.
"""

import math
import sys

import bpy
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

SIZE = int(sys.argv[1]) if len(sys.argv) > 1 else 2048
FOLDER = "player/hands/"
FINGERS = ("index", "middle", "ring", "pinky", "thumb")
MM = 0.001


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bell(x, w):
    return np.exp(-((x / w) ** 2))


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


class Noise:
    """Smooth noise in space, a few lattices of random numbers laid over each other."""

    def __init__(self, seed):
        self.box = np.random.default_rng(seed).random((48, 48, 48)).astype(np.float32) * 2 - 1

    def __call__(self, p, scale, octaves=3, rough=0.5):
        out, much, whole = np.zeros(len(p), np.float32), 1.0, 0.0
        for k in range(octaves):
            q = (p / scale * 2**k + 7.3 * k).T % 48
            out += much * ndimage.map_coordinates(self.box, q, order=1, mode="grid-wrap")
            whole, much = whole + much, much * rough
        return out / whole


def loaded(side):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=f"{FOLDER}{side.capitalize()}Hand.glb")
    mesh = next(o for o in bpy.data.objects if o.type == "MESH" and "Hand" in o.name)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    # Both are worked on as if they were a left one.
    turn = np.array([1.0 if side == "left" else -1.0, 1, 1])
    at = {b.name[4:]: np.array(arm.matrix_world @ b.head_local) * turn for b in arm.data.bones}
    m = mesh.data
    m.calc_loop_triangles()
    uv = m.uv_layers[0].data
    world = np.array(mesh.matrix_world)
    v = np.array([p.co for p in m.vertices]) @ world[:3, :3].T + world[:3, 3]
    n = np.array([p.normal for p in m.vertices]) @ world[:3, :3].T
    tris = [([uv[l].uv[:] for l in t.loops], list(t.vertices)) for t in m.loop_triangles]
    return at, v * turn, n * turn, tris


def laid_out(v, n, tris):
    """Where on the hand each spot of the picture is, and which way it looks."""
    P, N, on = np.zeros((SIZE, SIZE, 3), np.float32), np.zeros((SIZE, SIZE, 3), np.float32), np.zeros((SIZE, SIZE), bool)
    for uv, k in tris:
        q = np.array(uv) * [SIZE, -SIZE] + [0, SIZE] - 0.5
        lo, hi = np.floor(q.min(0)).astype(int) - 1, np.ceil(q.max(0)).astype(int) + 2
        lo, hi = np.maximum(lo, 0), np.minimum(hi, SIZE)
        x, y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]))
        a, b, c = q
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(d) < 1e-9:
            continue
        w1 = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / d
        w2 = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / d
        w0 = 1 - w1 - w2
        near = 0.75 / math.sqrt(abs(d))
        k_ = (w0 > -near) & (w1 > -near) & (w2 > -near) & (~on[y, x] | ((w0 >= 0) & (w1 >= 0) & (w2 >= 0)))
        w = np.dstack([w0, w1, w2])[k_]
        P[y[k_], x[k_]], N[y[k_], x[k_]] = w @ v[k], w @ n[k]
        on[y[k_], x[k_]] = True
    return P, unit(N), on


def net(p, between, seed):
    """The fine net on skin: 0 along its lines and 1 in the middle of its meshes."""
    r = np.random.default_rng(seed)
    pick = p[r.permutation(len(p))[: 260000]]
    keep = {}
    for q in pick:  # one to each small box: evenly strewn, but not in rows
        keep.setdefault(tuple(np.floor(q / between).astype(int)), q)
    d, _ = cKDTree(np.array(list(keep.values()))).query(p, k=2, workers=-1)
    return smooth(0.0, 0.55 * between, d[:, 1] - d[:, 0]).astype(np.float32)


def curve(points, n=60):
    """A smooth line through a few points."""
    pts = np.array(points, float)
    t = np.linspace(0, len(pts) - 1, n)
    out = []
    for k in t:
        i = min(int(k), len(pts) - 2)
        a, b = pts[max(i - 1, 0)], pts[min(i + 2, len(pts) - 1)]
        f = k - i
        p, q = pts[i], pts[i + 1]
        out.append(0.5 * (2 * p + (q - a) * f + (2 * a - 5 * p + 4 * q - b) * f**2 + (3 * p - a - 3 * q + b) * f**3))
    return np.array(out)


def off_line(xy, line):
    """How far each spot is from a line, and how far along it, 0 to 1."""
    fine = np.concatenate([np.linspace(a, b, 8, endpoint=False) for a, b in zip(line, line[1:])] + [line[-1:]])
    d, i = cKDTree(fine).query(xy, workers=-1)
    return d, i / (len(fine) - 1)


def painted(side):
    at, v, n, tris = loaded(side)
    P, N, on = laid_out(v, n, tris)
    p, nn = P[on].astype(np.float64), N[on].astype(np.float64)
    noise = Noise(3 if side == "left" else 4)
    warp = np.stack([noise(p + k, 9 * MM, 2) for k in (0.0, 0.31, 0.77)], 1)
    back = smooth(-0.25, 0.35, nn[:, 2] + 0.10 * warp[:, 0])  # 1 on the back of the hand, 0 in the palm
    xy = p[:, :2] + 0.9 * MM * warp[:, :2]
    high = np.zeros(len(p))  # what stands out,
    crease = np.zeros(len(p))  # where skin folds,
    red = np.zeros(len(p))
    nail, moon, edge, quick = (np.zeros(len(p)) for _ in range(4))
    hide, worn, thread = (np.zeros(len(p)) for _ in range(3))  # the glove

    def sewn(k, d, along, mask, deep=1.0):
        """A seam in the glove: `d` is how far off it a spot is, to either side, and `along` how far down it. Metres."""
        hide[k] += mask * deep * (0.34 * MM * bell(abs(d) - 1.1 * MM, 0.62 * MM) - 0.50 * MM * bell(d, 0.40 * MM))
        stitch = smooth(0.62, 0.34, abs((along / (3.6 * MM)) % 1 - 0.5) * 2) * bell(abs(d) - 2.5 * MM, 0.46 * MM) * mask
        hide[k] += 0.22 * MM * stitch - mask * 0.16 * MM * bell(abs(d) - 2.5 * MM, 0.95 * MM)
        thread[k] = np.maximum(thread[k], smooth(0.25, 0.6, stitch))
        worn[k] = np.maximum(worn[k], 0.55 * mask * bell(d, 0.7 * MM))

    # Which finger each spot belongs to: the nearest, from its knuckle on.
    chains = {f: np.array([at[f + "1"], at[f + "2"], at[f + "3"], at[f + "_ignore"]]) for f in FINGERS}
    far = np.stack([cKDTree(np.concatenate([np.linspace(a, b, 24) for a, b in zip(c, c[1:])])).query(p, workers=-1)[0] for c in chains.values()], 1)
    whose = far.argmin(1)
    for i, f in enumerate(FINGERS):
        c = chains[f]
        k = np.flatnonzero((whose == i) & (far[:, i] < 26 * MM))
        q = p[k]
        # Along the bones of it, each spot by the nearest of the three.
        best, s, off, way = np.full(len(k), 9.0), np.zeros(len(k)), np.zeros((len(k), 3)), np.zeros((len(k), 3))
        start, joints = 0.0, [0.0]
        for a, b in zip(c, c[1:]):
            d = (b - a) / np.linalg.norm(b - a)
            t = (q - a) @ d
            u = np.clip(t, 0, np.linalg.norm(b - a) + (30 * MM if b is c[-1] else 0))
            o = q - a - u[:, None] * d
            r = np.linalg.norm(o, axis=1)
            w = r < best
            best[w], s[w], off[w], way[w] = r[w], start + np.clip(t, -20 * MM, None)[w], o[w], d
            start += np.linalg.norm(b - a)
            joints.append(start)
        # Its upper side: straight up for four of them, and for the thumb where its nail looks.
        up = np.array([0.0, 0.0, 1.0]) if f != "thumb" else unit(np.array([0.66, 0.10, 0.74]))
        up = unit(up - way * (way @ up)[:, None])
        across = np.cross(way, up)
        phi = np.arctan2((off * across).sum(1), (off * up).sum(1))
        wide = np.median(np.linalg.norm(off, axis=1)[s > joints[2] * 0.6]) if (s > joints[2] * 0.6).any() else 8 * MM
        end = np.percentile(s, 99.7)
        top, under = smooth(1.35, 0.75, abs(phi)), smooth(1.75, 2.35, abs(phi))
        sw = s + 0.7 * MM * noise(q, 5 * MM, 2)
        size = wide / (8.2 * MM)

        def fold(centre, width, deep, bow, mask):
            """One wrinkle across the finger, bowed around the joint."""
            x = sw - centre - bow * np.minimum(phi**2, 2.0) * wide + 0.55 * MM * noise(q + centre * 9, 3.2 * MM, 2)
            g = bell(x, width) * mask * np.clip(0.72 + 0.75 * noise(q + centre * 5, 4.5 * MM, 2), 0.05, 1.1)
            high[k] -= deep * g
            crease[k] = np.maximum(crease[k], g * min(1.0, deep / (0.42 * MM)))

        pip, dip = (joints[1], joints[2]) if f != "thumb" else (joints[2], None)
        r = np.random.default_rng(40 + i)
        # Loose skin over the middle joint: ovals round it, deeper where they cross the top.
        for m, much in ((-3.4, 0.10), (-2.1, 0.20), (-0.8, 0.30), (0.5, 0.32), (1.7, 0.22), (3.0, 0.11)):
            fold(pip + m * 1.75 * MM * size, 0.42 * MM, much * MM, 0.10 * m, top * (0.65 + 0.45 * noise(q + m, 6 * MM, 2)))
        high[k] += 0.55 * MM * bell(sw - pip, 7.5 * MM * size) * top
        red[k] += 0.75 * bell(sw - pip, 7 * MM * size) * top
        if dip:
            for m, much in ((-1.5, 0.12), (-0.3, 0.20), (0.9, 0.14)):
                fold(dip + m * 1.5 * MM * size, 0.34 * MM, much * MM, 0.08 * m, top)
            red[k] += 0.35 * bell(sw - dip, 5 * MM * size) * top
        # Underneath: a double crease at each joint and one at the root.
        for j, pair in ((pip, 1.7), *(((dip, 0.0),) if dip else ())):
            for m in ((-pair / 2, pair / 2) if pair else (0.0,)):
                fold(j + m * MM, 0.55 * MM, (0.30 if f != "thumb" else 0.12) * MM, 0.0, under)
        if f != "thumb":
            fold(joints[1] * 0.56, 0.60 * MM, 0.30 * MM, 0.0, under)
            fold(joints[1] * 0.56 - 2.0 * MM, 0.42 * MM, 0.14 * MM, 0.0, under)
        # The pads between them are fuller.
        for a, b in ((joints[1] * 0.56, joints[1]), (joints[1], joints[2]), (joints[2], end)):
            high[k] += 0.50 * MM * bell(s - (a + b) / 2, (b - a) * 0.42) * under
        red[k] += 0.60 * smooth(end - 15 * MM, end - 3 * MM, s) * (0.4 + 0.6 * under)

        # The glove has a few thick folds there, on both sides, and a seam down either side of every finger.
        for j in (pip, dip) if dip else (pip,):
            for m, much in ((-1.35, 0.7), (0.1, 1.0), (1.5, 0.6)):
                x = sw - j - m * 2.3 * MM * size - 0.10 * m * np.minimum(phi**2, 2.0) * wide + 0.9 * MM * noise(q + m, 6 * MM, 2)
                hide[k] -= 0.34 * MM * much * bell(x, 0.95 * MM) * np.maximum(top, 0.55 * under) * np.clip(0.7 + 0.7 * noise(q + j + m, 7 * MM, 2), 0.1, 1.1)
        sewn(k, (abs(phi) - 1.42) * wide, s, smooth(joints[1] * 0.40, joints[1] * 0.62, s))
        worn[k] = np.maximum(worn[k], 0.75 * smooth(end - 16 * MM, end - 4 * MM, s) * (0.45 + 0.55 * under))

        # The nail: how far from its middle, along and across, with round corners.
        long, broad = (12.6 * MM, 6.9 * MM) if f == "thumb" else (10.6 * MM * size**0.7, 5.6 * MM * size)
        mid = end - long * 0.5 - (1.6 * MM if f != "thumb" else 2.2 * MM)
        x, y = (s - mid) / (long / 2), phi * wide / broad
        round_ = np.where(x < 0, (abs(x) ** 2.6 + abs(y) ** 3.4) ** (1 / 3.0), (abs(x) ** 3.4 + abs(y) ** 3.4) ** (1 / 3.4))
        plate = smooth(1.02, 0.965, round_) * (abs(phi) < 1.5)
        rim = bell(round_ - 1.045, 0.045) * (abs(phi) < 1.6)
        high[k] = high[k] * (1 - plate) + plate * (0.10 * MM + 0.05 * MM * np.cos(y * 1.5))
        high[k] -= 0.30 * MM * rim
        high[k] += 0.26 * MM * bell(round_ - 1.19, 0.10) * (x < 0.75) * (abs(phi) < 1.7)  # the fold of skin round it
        high[k] += plate * 0.012 * MM * np.sin(phi * wide / (0.42 * MM) + 2 * noise(q, 3 * MM, 1))  # it is ribbed along
        nail[k], quick[k] = plate, rim
        moon[k] = plate * smooth(0.20, 0.05, np.hypot((x + 1.05) * 0.62, y * 0.62) - 0.22)
        edge[k] = plate * smooth(0.70, 0.79, x + 0.10 * y**2)
        crease[k] *= 1 - plate

    # The big knuckles, and the hollows between them.
    ridge = [at[f + "1"] for f in FINGERS[:4]]
    for j, w in zip(ridge, (8.5, 9, 8.2, 7.4)):
        d = np.hypot((p[:, 0] - j[0]) / 0.92, (p[:, 1] - j[1] + 1.5 * MM) / 1.15)
        high += 1.55 * MM * bell(d, w * MM) * back
        red += 0.65 * bell(d, w * 0.95 * MM) * back
        for m in (-2.6, -1.1, 0.4, 1.9, 3.3):
            g = bell(xy[:, 1] - j[1] - m * 1.9 * MM + 22 * (xy[:, 0] - j[0]) ** 2 * m * 0.25, 0.42 * MM) * bell(p[:, 0] - j[0], 8 * MM) * back
            high -= 0.09 * MM * g * np.clip(0.7 + noise(p + m, 5 * MM, 2), 0, 1)
            crease = np.maximum(crease, 0.18 * g)
    for a, b in zip(ridge, ridge[1:]):
        m = (a + b) / 2
        high -= 0.95 * MM * bell(np.hypot((p[:, 0] - m[0]) / 0.7, (p[:, 1] - m[1] + 4 * MM) / 1.9), 6.5 * MM) * back
    # Tendons from the wrist to each of them.
    wrist = np.array([0.004, 0.012])
    for j, w in zip(ridge, (1.0, 1.15, 0.95, 0.65)):
        d, t = off_line(p[:, :2], curve([wrist + (j[:2] - wrist) * [0.42, 0.10], wrist + (j[:2] - wrist) * [0.72, 0.52], j[:2] - [0, 6 * MM]]))
        high += 0.46 * MM * w * bell(d, 2.7 * MM) * smooth(0.02, 0.30, t) * smooth(1.0, 0.86, t) * back
    # The glove is of three pieces: one for the thumb, and one for the knuckles that is set on across the back.
    every = np.arange(len(p))
    for points, mask in (([(38, 74), (29, 66), (22, 50), (19, 30), (20, 8), (21, -14)], back), ([(-40, 57), (-24, 63), (-6, 66), (12, 65), (29, 60)], back)):
        line = curve(np.array(points) * MM)
        run = np.linalg.norm(np.diff(line, axis=0), axis=1).sum()
        near, t = off_line(p[:, :2] + 0.4 * MM * warp[:, :2], line)
        side_ = np.sign((p[:, 0] - line[:, 0].mean()) if abs(points[0][0] - points[-1][0]) < 30 else (p[:, 1] - line[:, 1].mean()))
        sewn(every, near * np.where(side_ == 0, 1, side_), t * run, mask * smooth(0.0, 0.03, t) * smooth(1.0, 0.985, t))
    for j in ridge:
        hide += 0.9 * MM * bell(np.hypot((p[:, 0] - j[0]) / 0.92, (p[:, 1] - j[1] + 1.5 * MM) / 1.15), 9 * MM) * back
    # And veins, which take ways of their own.
    veins = [[(-24, 14), (-20, 34), (-24, 52), (-21, 72), (-22, 84)], [(-20, 34), (-10, 46), (-3, 58), (1, 74), (3, 86)], [(6, 10), (12, 28), (9, 44), (16, 58), (24, 70), (26, 84)],
             [(9, 44), (0, 50), (-3, 58)], [(12, 28), (22, 36), (31, 44), (36, 52)], [(-3, 58), (-11, 68), (-10, 82)]]
    vein = np.zeros(len(p))
    for line in veins:
        d, t = off_line(p[:, :2] + 1.3 * MM * warp[:, :2], curve(np.array(line) * MM))
        vein = np.maximum(vein, bell(d, 1.55 * MM) * smooth(0, 0.12, t) * smooth(1, 0.80, t))
    vein *= smooth(0.35, 0.85, nn[:, 2])
    high += 0.27 * MM * vein

    # The palm: its three great lines, and the lesser ones that cross them.
    palm = smooth(0.10, -0.35, nn[:, 2])
    lines = [([(39, 69), (30, 68), (20, 60), (12, 45), (9, 28), (12, 12)], 0.34, 0.80), ([(39, 68), (27, 67), (12, 62), (-4, 53), (-17, 41), (-22, 33)], 0.27, 0.75), ([(-36, 64), (-25, 70), (-10, 71), (4, 73), (15, 79), (21, 87)], 0.29, 0.78),
             ([(1, 14), (4, 30), (3, 50), (6, 68)], 0.10, 0.50), ([(-31, 58), (-20, 61), (-9, 60)], 0.09, 0.42), ([(26, 24), (18, 33), (7, 36)], 0.09, 0.44), ([(33, 41), (24, 43), (13, 38)], 0.08, 0.40), ([(-28, 26), (-14, 31), (-2, 27)], 0.08, 0.40)]
    r = np.random.default_rng(12)
    for _ in range(26):
        a = np.array([r.uniform(-30, 30), r.uniform(12, 78)])
        d = r.uniform(-1, 1) * 1.1 + (0 if r.random() < 0.6 else 1.6)
        lines.append(([a, a + 6 * np.array([math.cos(d), math.sin(d)]) + r.uniform(-1, 1, 2), a + r.uniform(9, 16) * np.array([math.cos(d), math.sin(d)])], r.uniform(0.025, 0.06), 0.32))
    for line, deep, wide in lines:
        d, t = off_line(p[:, :2] + 0.8 * MM * warp[:, :2], curve(np.array(line) * MM))
        g = bell(d, wide * MM) * smooth(0, 0.14, t) * smooth(1, 0.62, t) * palm * np.clip(0.8 + 0.7 * noise(p + deep, 7 * MM, 2), 0.1, 1.1)
        high -= deep * MM * g
        crease = np.maximum(crease, g * min(1, deep / 0.46))
    # The ball of the thumb and the other one across from it.
    for (x, y), w, much in (((27, 36), 15, 0.9), ((-22, 34), 15, 0.8)):
        d = np.hypot(p[:, 0] - x * MM, (p[:, 1] - y * MM) / 1.5)
        high += much * MM * bell(d, w * MM) * palm
        red += 0.55 * bell(d, w * 1.05 * MM) * palm
    red += 0.45 * bell(p[:, 1] - 79 * MM, 7 * MM) * palm
    # The wrist has two or three folds.
    for y, much in ((6, 0.14), (1.5, 0.18), (-9, 0.10)):
        g = bell(xy[:, 1] - y * MM - 5 * xy[:, 0] ** 2, 0.55 * MM) * palm
        high -= much * MM * g
        crease = np.maximum(crease, g * 0.7)

    # And the net over all of it: wide and shallow on the back, finer in the palm.
    skin = 1 - nail
    coarse, fine = net(p + 0.35 * MM * warp, 1.25 * MM, 1), net(p + 0.2 * MM * warp, 0.72 * MM, 2)
    high += skin * ((coarse - 0.5) * 0.026 * MM * (0.25 + 0.75 * back) + (fine - 0.5) * 0.024 * MM)
    high += skin * 0.030 * MM * noise(p, 1.1 * MM, 2) + 0.16 * MM * noise(p, 14 * MM, 2) * skin

    pores = net(p + 0.5 * MM * warp, 1.7 * MM, 5)
    # Dark where things are held, and where it folds; paler over the knuckles.
    worn = np.maximum(worn, palm * (0.50 + 0.35 * noise(p + 0.4, 18 * MM, 3)))
    worn = np.clip(worn + 0.22 * noise(p + 0.6, 9 * MM, 3) + 0.10 * noise(p + 0.1, 2.5 * MM, 2) - 0.16 * red * back, 0, 1)
    hide += (pores - 0.5) * 0.075 * MM + (fine - 0.5) * 0.030 * MM + 0.30 * MM * noise(p, 10 * MM, 3)

    # ---- the slope of it, by how large the hand is laid out at each spot
    gone = ndimage.distance_transform_edt(~on, return_distances=False, return_indices=True)
    Q = P[tuple(gone)]
    step = lambda a, axis: ndimage.convolve1d(a, [0.5, 0, -0.5], axis=axis, mode="nearest")
    lu, lv = (np.linalg.norm(step(Q.astype(float), axis), axis=2) for axis in (1, 0))
    typical = np.median(lu[on]), np.median(lv[on])
    lu, lv = (np.where((l > t * 0.35) & (l < t * 2.2), l, t) for l, t in zip((lu, lv), typical))
    # Seams, where one part of the picture ends, have no slope of their own.
    inner = ndimage.binary_erosion(on, iterations=3)

    def sloped(h):
        H = np.zeros((SIZE, SIZE))
        H[on] = h
        H = ndimage.gaussian_filter(H[tuple(gone)], 0.45 * SIZE / 2048)
        dx, dy = (np.where(inner, step(H, axis) / l, 0) for axis, l in ((1, lu), (0, lv)))
        steep = np.maximum(np.hypot(dx, dy) / 0.75, 1)
        return dx, dy, unit(np.dstack([-dx / steep, dy / steep, np.ones_like(dx)]))

    dx, dy, nrm = sloped(high)
    leather = sloped(hide)[2]
    print(side, "a spot is %.2f mm wide, steepest %.2f, usual %.3f" % (typical[0] * 1000, np.hypot(dx, dy).max(), np.hypot(dx, dy)[inner].mean()), flush=True)

    # ---- its colour, as light
    c = np.array([0.400, 0.205, 0.127]) * back[:, None] + np.array([0.455, 0.243, 0.166]) * (1 - back[:, None])
    red = np.clip(red, 0, 1)[:, None]
    c = c * (1 - red) + c * np.array([1.05, 0.79, 0.76]) * red
    blotch = noise(p, 11 * MM, 3)[:, None]
    c = c * (1 + 0.10 * blotch * np.array([0.7, 1.15, 1.3]))
    c = c * (1 + 0.085 * noise(p + 0.5, 2.2 * MM, 3)[:, None])
    c = c * (0.945 + 0.045 * coarse * back + 0.035 * fine)[:, None]
    c = c * (1 - 0.30 * vein[:, None] * np.array([0.50, 0.24, 0.12]))
    # The sun has left a few marks on the back.
    r = np.random.default_rng(77 if side == "left" else 78)
    spots = p[(back > 0.9) & (nail < 0.1)]
    for q in spots[r.integers(0, len(spots), 46)]:
        w = r.uniform(0.35, 1.0) * MM
        g = bell(np.linalg.norm(p - q + 0.25 * MM * warp, axis=1), w) * r.uniform(0.18, 0.48) * back
        c = c * (1 - g[:, None] * np.array([0.42, 0.55, 0.62]))
    fold_ = np.clip(crease, 0, 1)[:, None]
    c = c * (1 - fold_ * np.array([0.30, 0.42, 0.45]))
    # Dirt stays in the folds of somebody who works with his hands.
    earth = np.clip(fold_[:, 0] * 0.34 + quick * 0.42 + 0.10 * smooth(0.15, 0.7, noise(p + 0.2, 16 * MM, 3)) * skin, 0, 0.6) * (0.65 + 0.5 * noise(p + 0.9, 7 * MM, 2))
    earth = np.clip(earth, 0, 1)[:, None]
    c = c * (1 - earth) + np.array([0.088, 0.054, 0.032]) * earth
    plate = np.array([0.485, 0.275, 0.215]) * (1 + 0.06 * noise(p, 4 * MM, 2)[:, None])
    plate = plate * (1 - moon[:, None]) + np.array([0.560, 0.390, 0.325]) * moon[:, None]
    white = np.array([0.430, 0.345, 0.250]) * (1 + 0.25 * noise(p, 1.4 * MM, 2)[:, None])
    plate = plate * (1 - edge[:, None]) + white * edge[:, None]
    c = c * (1 - nail[:, None]) + plate * nail[:, None]
    under_ = bell(edge - 0.5, 0.30)[:, None] * nail[:, None] * 0.35  # and there is some under it
    c = c * (1 - under_) + np.array([0.075, 0.045, 0.028]) * under_

    rough = 0.56 + 0.05 * back + 0.14 * fold_[:, 0] + 0.07 * (1 - coarse) + 0.05 * noise(p, 5 * MM, 2) + 0.10 * earth[:, 0]
    rough = np.clip(rough * (1 - nail) + (0.30 + 0.28 * edge) * nail, 0.05, 1)

    beyond = ndimage.distance_transform_edt(~on)
    fades = smooth(24, 60, beyond)[..., None]

    def saved(name, a, plain):
        whole = np.zeros((SIZE, SIZE, 3))
        whole[on] = a if a.ndim == 2 else a[:, None]
        whole = whole[tuple(gone)] * (1 - fades) + whole[on].mean(0) * fades
        if not plain:
            whole = np.where(whole <= 0.0031308, whole * 12.92, 1.055 * np.maximum(whole, 1e-6) ** (1 / 2.4) - 0.055)
        Image.fromarray((whole.clip(0, 1) * 255 + 0.5).astype(np.uint8)).save(f"{FOLDER}skin/{side}_{name}.png")

    saved("albedo", c, False)
    leather_ = np.full((SIZE, SIZE), 0.36)
    leather_[on] = np.maximum(0.46 * (1 - 0.8 * worn), 0.54 + 0.46 * thread * (thread > 0.02) - (thread <= 0.02))
    leather_ = leather_[tuple(gone)]
    seen = Image.open(f"{FOLDER}skin/{side}_albedo.png")
    seen.putalpha(Image.fromarray((leather_.clip(0, 1) * 255 + 0.5).astype(np.uint8)))
    seen.save(f"{FOLDER}skin/{side}_albedo.png")
    Image.fromarray(((nrm * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)).save(f"{FOLDER}skin/{side}_normal.png")
    both = leather * 0.5 + 0.5
    both = both[..., [2, 0, 1]]
    both[on, 0] = rough
    both[~on, 0] = rough.mean()
    Image.fromarray((both.clip(0, 1) * 255 + 0.5).astype(np.uint8)).save(f"{FOLDER}skin/{side}_roughness.png")


for one in ("left", "right"):
    painted(one)
