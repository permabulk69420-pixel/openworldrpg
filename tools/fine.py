"""The better furniture of the insides of houses: what tools/scans.py brought in, set down among what tavern.py and herb_shop.py
make by hand; timber cut with worn round edges; carved panels; and the things that can be picked up, which are models of their
own (`wares` writes those). Everything here is of materials called fine_<tile>, which go into a kit of their own.

    python3 /home/claude/work/hh/bl.py - tools/fine.py wares     things/<name>.glb of each
"""

import math
import sys
from pathlib import Path

import numpy as np
from mathutils import Matrix, Vector, noise

sys.path.insert(0, "tools")
import scans  # noqa: E402
import timber  # noqa: E402
from timber import V  # noqa: E402

TAU = math.tau
timber.TILE.update(fine_planks=1.9, fine_front=1.7, fine_oak=1.3, fine_copper=0.42, fine_brass=0.36, fine_leather=0.5, fine_glazed=0.5, fine_crockery=0.5)
# Where one board of the sheet ends and the next begins, along U.
PLANKS = [(0.060, 0.155), (0.166, 0.266), (0.281, 0.374), (0.388, 0.476), (0.490, 0.584), (0.599, 0.687), (0.701, 0.788), (0.802, 0.887), (0.901, 0.988)]
FRONT = [(0.042, 0.126), (0.140, 0.226), (0.240, 0.326), (0.340, 0.426), (0.440, 0.525), (0.539, 0.624), (0.638, 0.724), (0.740, 0.826), (0.840, 0.927)]
STRIPS = {"fine_planks": PLANKS, "fine_front": FRONT}
kept = {}


def scan(b, name, at, turn=0.0, size=(1, 1, 1), tip=None, tone=0.5, grime=1.0, mat=None):
    """A measured thing, its foot at `at`. `size` stretches it, `tip` (a matrix) lays it over before it is turned."""
    if name not in kept:
        s = np.load(scans.KEEP / f"{name}.npz")
        kept[name] = [(p, n, u) for p, n, u in zip(s["pos"].tolist(), s["normal"].tolist(), s["uv"].tolist())]
    m = Matrix.Rotation(math.radians(turn), 3, "Y") @ (tip or Matrix.Identity(3))
    s, at = Vector(size), V(at)
    o = Vector((1 / s.x, 1 / s.y, 1 / s.z))
    mat = mat or "fine_" + name
    for p, n, uv in kept[name]:
        pts = [at + m @ Vector((q[0] * s.x, q[1] * s.y, q[2] * s.z)) for q in p]
        nor = [(m @ Vector((q[0] * o.x, q[1] * o.y, q[2] * o.z))).normalized() for q in n]
        b.face(pts, mat, uv=[tuple(u) for u in uv], normals=nor, tone=tone, grime=grime)


def cut(b, p0, p1, w, h, mat="fine_planks", r=0.012, up=(0, 1, 0), step=0.08, worn=1.0, tone=None, strip=None, grime=1.0, ends=(True, True), k=3):
    """Timber from p0 to p1, w across and h thick, whose edges are rounded by r and have been knocked and rubbed. Its grain
    runs along it on every side, and one piece of wood is one board of the sheet."""
    p0, p1, up = V(p0), V(p1), V(up)
    axis = p1 - p0
    length = axis.length
    axis.normalize()
    up = (up - axis * up.dot(axis)).normalized()
    side = up.cross(axis)
    r = min(r, w * 0.49, h * 0.49)
    tone = b.tone(0.16) if tone is None else tone
    # The section, from the middle of the underside round: place, way out, and how far across the board it shows.
    sec = []
    for sx, sy, a0 in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        for i in range(k + 1):
            a = math.radians(a0 + 90 * i / k)
            sec.append(((sx * (w / 2 - r) + r * math.cos(a), sy * (h / 2 - r) + r * math.sin(a)), (math.cos(a), math.sin(a)), True))
    # A flat face is split, so that it can be worn hollow.
    full = []
    for i, q in enumerate(sec):
        full.append(q)
        n = sec[(i + 1) % len(sec)]
        if i % (k + 1) == k:
            gap = math.dist(q[0], n[0])
            for j in range(1, max(1, min(6, round(gap / 0.06)))):
                t = j / max(1, min(6, round(gap / 0.06)))
                full.append((((q[0][0] + (n[0][0] - q[0][0]) * t), (q[0][1] + (n[0][1] - q[0][1]) * t)), q[1], False))
    sec = full
    t = timber.TILE.get(mat, 1.0)
    v0 = b.rng.random()
    if mat in STRIPS:
        a, c = STRIPS[mat][b.rng.randrange(len(STRIPS[mat])) if strip is None else strip]
    else:
        a = b.rng.random()
        c = a + w / t
    # Across the board; over an edge it comes back the way it went, so no seam shows there.
    def across(x, y):
        f = (x + w / 2) / w
        d = (h / 2 - abs(y)) / w
        if abs(x) > w / 2 - r * 1.01 and abs(y) < h / 2 - 1e-6:
            f = f + d if x < 0 else f - d
        return a + (c - a) * min(max(f, 0.0), 1.0)
    n = max(1, round(length / step))
    seed = b.rng.random() * 50
    rows = []
    for i in range(n + 1):
        mid = p0.lerp(p1, i / n)
        row = []
        for (x, y), (nx, ny), edge in sec:
            q = mid + side * x + up * y
            d = 0.0
            if worn:
                f = noise.noise(q * 5.0 + V((seed, 0, 0)))
                if edge:
                    d = worn * r * (0.30 * max(0.0, f) + 0.55 * max(0.0, noise.noise(q * 19.0 + V((0, seed, 0))) - 0.25))
                elif y > h * 0.4:
                    d = worn * 0.0022 * max(0.0, f + 0.2)
            row.append((q - (side * nx + up * ny) * d, side * nx + up * ny, across(x, y)))
        rows.append(row)
    m = len(sec)
    for i in range(n):
        for j in range(m):
            q = [rows[i][j], rows[i][(j + 1) % m], rows[i + 1][(j + 1) % m], rows[i + 1][j]]
            l0, l1 = length * i / n / t + v0, length * (i + 1) / n / t + v0
            u0, u1 = q[0][2], q[1][2]
            (x0, y0), (x1, y1) = sec[j][0], sec[(j + 1) % m][0]
            if abs(x0 - x1) < 1e-6 and abs(y0 + y1) < 1e-6 and abs(y0) > 1e-4:
                # Down the middle of a side the board just goes on. The seam is at the lower edge.
                on = 2 * abs(y0) / w * (c - a) * (-1 if x0 > 0 else 1)
                u0, u1 = (u1 + on, u1) if y1 > y0 else (u0, u0 + on)
            uv = [(u0, l0), (u1, l0), (u1, l1), (u0, l1)]
            pts = [e[0] for e in q]
            nor = [e[1] for e in q]
            face(b, pts, mat, q[0][1] + q[1][1], uv=uv, normals=nor, tone=tone, grime=[grime(p) for p in pts] if callable(grime) else grime)
    for on, row, way in ((ends[0], rows[0], -axis), (ends[1], rows[-1], axis)):
        if on:
            face(b, [e[0] for e in row], mat, way, uv=[(e[2], ((e[0] - p0).dot(up)) / t * 0.35 + v0) for e in row], normals=[(e[1] * 0.25 + way).normalized() for e in row], tone=max(0.0, tone - 0.24), grime=0.72)


def face(b, pts, mat, want, **k):
    """A face turned to look along `want`."""
    n = Vector((0, 0, 0))
    for i in range(len(pts)):
        p, q = pts[i], pts[(i + 1) % len(pts)]
        n += Vector(((p.y - q.y) * (p.z + q.z), (p.z - q.z) * (p.x + q.x), (p.x - q.x) * (p.y + q.y)))
    if n.dot(V(want)) < 0:
        pts = pts[::-1]
        for key in ("uv", "normals", "grime", "tone"):
            if isinstance(k.get(key), list):
                k[key] = k[key][::-1]
    b.face(pts, mat, **k)


def relief(b, o, across, up, wide, high, height, nx, ny, mat="fine_oak", tone=0.5, grain="up", deep=0.02):
    """A carved board: height(x, y) with x and y from 0 to 1 says how far each spot stands out of it, 0 to 1 of `deep`."""
    o, across, up = V(o), V(across).normalized(), V(up).normalized()
    out = across.cross(up).normalized()
    x, y = np.linspace(0, 1, nx + 1), np.linspace(0, 1, ny + 1)
    X, Y = np.meshgrid(x, y)
    H = height(X, Y) * deep
    gy, gx = np.gradient(H, high / ny, wide / nx)
    t = timber.TILE.get(mat, 1.0)
    u0, v0 = b.rng.random(), b.rng.random()
    P = [[o + across * (x[i] * wide) + up * (y[j] * high) + out * float(H[j, i]) for i in range(nx + 1)] for j in range(ny + 1)]
    Q = [[(out - across * float(gx[j, i]) - up * float(gy[j, i])).normalized() for i in range(nx + 1)] for j in range(ny + 1)]
    uv = (lambda i, j: (x[i] * wide / t + u0, y[j] * high / t + v0)) if grain == "up" else (lambda i, j: (y[j] * high / t + u0, x[i] * wide / t + v0))
    # Dust and old polish stay where a cloth does not reach.
    low = 0.62 + 0.38 * np.clip(H / max(deep, 1e-6) * 1.6, 0, 1)
    for j in range(ny):
        for i in range(nx):
            k = ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i))
            face(b, [P[q][p] for q, p in k], mat, out, uv=[uv(p, q) for q, p in k], normals=[Q[q][p] for q, p in k], tone=tone, grime=[float(low[q, p]) for q, p in k])


def linen(folds=5, margin=0.09):
    """Cloth in folds, as panels were carved then: upright pleats whose ends curl over one another."""
    def height(X, Y):
        x = (X - margin) / (1 - 2 * margin)
        s = np.abs(x - 0.5) * 2  # both sides are the same
        n = folds / 2
        f = s * n
        i, q = np.floor(f), f % 1
        roll = np.sqrt(np.clip(1 - ((q - 0.42) / 0.42) ** 2, 0, 1)) * (q < 0.84) + 0.0
        dip = 0.30 + 0.70 * roll
        top = dip * (1.0 - 0.13 * i)
        # Where the cloth ends, above and below.
        curl = 0.055 + 0.050 * np.cos(np.pi * (q - 0.42) / 0.5) * (1 - 0.12 * i) + 0.012 * i
        end = np.minimum(Y - curl, (1 - Y) - curl)
        inside = np.clip(end / 0.008, 0, 1) * (np.abs(x - 0.5) < 0.5)
        hem = 1 - 0.28 * np.exp(-(((end - 0.022) / 0.007) ** 2))
        return top * hem * inside
    return height


def fielded(wide, high, edge=0.055):
    """A plain panel: raised in the middle, falling off to a thin edge all round."""
    def height(X, Y):
        d = np.minimum(np.minimum(X, 1 - X) * wide, np.minimum(Y, 1 - Y) * high)
        slope = np.clip((d - 0.006) / edge, 0, 1)
        return 0.10 + 0.62 * slope + 0.28 * np.clip((d - 0.006 - edge) / 0.004, 0, 1)
    return height


def lunettes(many):
    """A row of half circles cut with a gouge, a fan of petals in each."""
    def height(X, Y):
        f = X * many
        q = (f % 1) * 2 - 1
        y = (Y - 0.12) / 0.76
        d, a = np.hypot(q, y * 1.02), np.arctan2(y, q)
        ring = np.exp(-(((d - 0.93) / 0.055) ** 2)) + 0.9 * np.exp(-(((d - 0.36) / 0.05) ** 2))
        petal = np.clip(np.cos((a - np.pi / 2) * 6) * 0.5 + 0.5, 0, 1) ** 0.6 * np.clip((d - 0.42) / 0.08, 0, 1) * np.clip((0.86 - d) / 0.08, 0, 1)
        corner = np.clip((np.hypot(np.abs(q) - 1, y - 0.92) < 0.26) * 1.0, 0, 1) * np.clip((0.26 - np.hypot(np.abs(q) - 1, y - 0.92)) / 0.10, 0, 1) * 0.8
        lines = np.exp(-(((Y - 0.05) / 0.028) ** 2)) + np.exp(-(((Y - 0.95) / 0.028) ** 2))
        return np.clip(0.18 + 0.55 * petal * (y > 0) + 0.62 * ring * (y > -0.05) + corner * (d > 1) + 0.6 * lines, 0, 1)
    return height


# --- what can be picked up -----------------------------------------------------------------

# How each is held: the place (in its own frame, standing, foot at zero) that comes to be the middle of the grip, and which
# ways its up and its +X look there. In the hand +X is forward and +Y up past the thumb. Then the boxes it falls with, in
# parts of its own box: from, to.
FLAT = ((0, 0, -1), (1, 0, 0))
UP_ = ((0, 1, 0), (1, 0, 0))
HELD = {
    "jug": dict(at="handle", way=UP_, grip="bunch"), "tankard": dict(at="handle", way=UP_, grip="bunch"),
    "bottle": dict(at=(0, 0.79, 0), way=UP_, grip="bunch"), "beaker": dict(at=(0, 0.45, 0), way=UP_, grip="ball"), "goblet": dict(at=(0, 0.36, 0), way=UP_, grip="bunch"),
    "candlestick": dict(at=(0, 0.42, 0), way=UP_, grip="bunch"), "onion": dict(at=(0, 0.40, 0), way=UP_, grip="ball"), "pear": dict(at=(0, 0.50, 0), way=((0, 0, 1), (0, 1, 0)), grip="ball"),
    "roll": dict(at=(0, 0.5, 0), way=((0, 0, 1), (0, 1, 0)), grip="loaf"), "bowl": dict(at=(-0.40, 0.55, 0), way=FLAT, grip="loaf"), "plate": dict(at=(-0.36, 0.55, 0), way=FLAT, grip="loaf"),
    "board": dict(at=(-0.38, 0.5, 0), way=FLAT, grip="loaf"), "crock": dict(at=(0, 0.70, 0.40), way=UP_, grip="loaf"),
    "spoon": dict(at="stick", way=((-1, 0, 0), (0, 1, 0)), grip="bunch"), "pan": dict(at="stick", way=((-1, 0, 0), (0, 1, 0)), grip="bunch"),
}


def held(name):
    """The points, normals and uv of a ware in the frame of the hand, and how that frame lies when it stands on a table."""
    s = np.load(scans.KEEP / f"{name}.npz")
    p, n, h = s["pos"].reshape(-1, 3).astype(float), s["normal"].reshape(-1, 3).astype(float), HELD[name]
    size = np.ptp(p, axis=0)
    turn = 0.0
    if h["at"] == "handle":
        # It sticks out to one side: turn the thing until that side is behind.
        top = p[p[:, 1] > 0.62 * size[1]]
        far = top[np.hypot(top[:, 0], top[:, 2]) > np.hypot(top[:, 0], top[:, 2]).max() * 0.93]
        turn = math.atan2(far[:, 2].mean(), far[:, 0].mean()) - math.pi
    elif h["at"] == "stick":
        # The long way, with its thin end behind.
        far = p[np.hypot(p[:, 0], p[:, 2]) > np.hypot(p[:, 0], p[:, 2]).max() * 0.80]
        wide = [np.ptp(far[far @ (0, 0, w) > 0][:, 0]) if (far @ (0, 0, w) > 0).any() else 9 for w in (1, -1)]
        turn = math.pi / 2 * (1 if wide[0] < wide[1] else -1) - math.pi
    c, d = math.cos(turn), math.sin(turn)
    r = np.array([[c, 0, d], [0, 1, 0], [-d, 0, c]])
    p, n = p @ r.T, n @ r.T
    if h["at"] == "handle":
        q = p[p[:, 1] > 0.45 * size[1]]
        back = q[:, 0].min()
        q = q[q[:, 0] < back + 0.022]
        at = np.array([back + 0.011, (q[:, 1].min() + q[:, 1].max()) / 2, 0])
    elif h["at"] == "stick":
        q = p[p[:, 0] < p[:, 0].min() + 0.30 * np.ptp(p[:, 0])]
        at = np.array([p[:, 0].min() + 0.17 * np.ptp(p[:, 0]), q[:, 1].mean(), q[:, 2].mean()])
    else:
        at = np.array(h["at"]) * np.ptp(p, axis=0)
    up, ahead = np.array(h["way"][0], float), np.array(h["way"][1], float)
    # Columns: where x, y and z of the standing thing go.
    R = np.c_[ahead, up, np.cross(ahead, up)]
    return (p - at) @ R.T, n @ R.T, s["uv"].reshape(-1, 2), R, at


def solid(p, name):
    """Boxes it falls with: two for what has a thin part."""
    lo, hi = p.min(0), p.max(0)
    cuts = {"goblet": (1, 0.5), "candlestick": (1, 0.2), "bottle": (1, 0.62), "jug": (1, 0.68), "spoon": (1, 0.68), "pan": (1, 0.57)}
    out = []
    if name in cuts:
        a, f = cuts[name]
        m = lo[a] + (hi[a] - lo[a]) * f
        parts = [p[p[:, a] <= m], p[p[:, a] >= m]]
    else:
        parts = [p]
    for q in parts:
        l, h = np.percentile(q, 1, axis=0), np.percentile(q, 99, axis=0)
        out.append(((h - l).round(3).tolist(), ((h + l) / 2).round(4).tolist()))
    return out


# How the older things lie on a table: which way their up and forward look, and how high their middle is.
OLD = {"loaf": (((0, 0, 1), (1, 0, 0)), 0.029), "cheese": (((0, 0, 1), (1, 0, 0)), 0.025), "apples": (UP_, 0.034), "sausage": (((0, 0, 1), (1, 0, 0)), 0.017), "bacon": (((0, 0, 1), (1, 0, 0)), 0.040),
       "knife": (((0, 0, 1), (1, 0, 0)), 0.010), "mug": (UP_, 0.040), "ale": (UP_, 0.040), "flask": (UP_, 0.031), "salve": (UP_, 0.030)}
LOOSE = []


def loose(b, kind, x, y, z, turn=0.0, over=None):
    """Something that can be picked up, standing at x, y, z. `over` tips it over: a turn about its own X in degrees."""
    if kind in HELD:
        _, _, _, R, at = held(kind)
    else:
        (up, ahead), high = OLD[kind]
        up, ahead = np.array(up, float), np.array(ahead, float)
        R, at = np.c_[ahead, up, np.cross(ahead, up)], np.array([0, high, 0])
    m = b.m @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(turn), 4, "Y")
    if over:
        m = m @ Matrix.Translation((0, over[1], 0)) @ Matrix.Rotation(math.radians(over[0]), 4, "X")
    # From the hand's frame back to where it stands.
    back = Matrix([[*R.T[i], at[i]] for i in range(3)] + [[0, 0, 0, 1]])
    m = m @ back
    LOOSE.append([kind, [round(m[i][j], 4) for j in range(4) for i in range(3)]])


def wares():
    import bpy

    lines = []
    for i, name in enumerate(scans.WARES):
        p, n, uv, R, at = held(name)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        keys, index = np.unique(np.c_[p, n * 0.05, uv].round(5), axis=0, return_inverse=True)
        me = bpy.data.meshes.new(name)
        q = keys[:, :3]
        me.from_pydata([(a, -c, b_) for a, b_, c in q], [], index.reshape(-1, 3).tolist())
        layer = me.uv_layers.new(name="UVMap")
        # The tile is in U, as in the kits.
        layer.data.foreach_set("uv", np.c_[np.clip(uv[:, 0], 0, 0.9999) + 64 * i, uv[:, 1]].astype(np.float32).ravel())
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.normals_split_custom_set(np.c_[n[:, 0], -n[:, 2], n[:, 1]].tolist())
        me.materials.append(bpy.data.materials.new("ware"))
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        bpy.ops.export_scene.gltf(filepath=f"things/{name}.glb", export_format="GLB", export_image_format="NONE", export_normals=True, export_texcoords=True, export_tangents=True, export_apply=True, export_yup=True)
        boxes = ", ".join("[Vector3(%s), Vector3(%s)]" % (", ".join("%g" % max(v, 0.012) for v in s), ", ".join("%g" % v for v in c)) for s, c in solid(p, name))
        lines.append(f'    &"{name}": "grip": "{HELD[name]["grip"]}", "solid": [{boxes}]')
        print("WARE", lines[-1].strip(), flush=True)


if __name__ == "__main__":
    if "wares" in sys.argv:
        wares()
