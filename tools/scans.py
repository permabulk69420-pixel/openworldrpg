"""Things for the inside of houses that others have measured from real ones: models and materials from polyhaven.com, free for
any use (CC0). From the repo root:

    python3 tools/scans.py fetch                                     into tools/cache/scans
    python3 /home/claude/work/hh/bl.py - tools/scans.py shapes       cut to size, thinned: tools/cache/scans/<name>.npz
    python3 tools/scans.py paint                                     art/fine_paint.webp, art/fine_relief.jpg (what stays where it
                                                                     is), things/wares_paint.webp, things/wares_relief.jpg (what
                                                                     can be picked up)

The pictures are stacks of tiles, four across, like art/town_paint.webp: colour, and in the alpha how rough it is. The relief
has the slopes in red and green, and in blue whether it is metal. fine() and WARES say which tile is whose.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

KEEP = Path("tools/cache/scans")
# What stands still, a tile each. The first ones are models with their own unwrapping, the others are cut like timber.
FINE = ("table", "barrel", "stool", "bench", "planks", "front", "oak", "copper", "leather", "bucket", "stewpot", "brass", "basket", "glazed", "crockery", "kettle")
# name: model, which of its parts, how high it is, how many triangles, thing it is held by (0 to 1 across its box), and how it is turned there
SCANS = {
    "table": ("WoodenTable_01", None, 0.76, None), "barrel": ("wine_barrel_01", None, 0.87, None), "stool": ("wooden_stool_01", None, 0.45, None), "bench": ("wooden_stool_02", None, 0.45, None),
    "bucket": ("wooden_bucket_01", None, 0.50, None), "stewpot": ("ceramic_pot", None, 0.27, None), "basket": ("wicker_basket_01", None, 0.15, 9000), "kettle": ("brass_pot_02", None, 0.13, None),
}
WARES = {
    "jug": ("ceramic_vase_04", None, 0.27, 4200), "bottle": ("ceramic_vase_01", None, 0.25, 4200), "beaker": ("planter_pot_clay", None, 0.086, None), "tankard": (None, None, 0.132, None),
    "goblet": ("brass_goblets", "goblet_02", 0.165, None), "bowl": ("wooden_bowl_02", None, 0.078, None), "plate": ("carved_wooden_plate", None, 0.032, None), "spoon": ("wooden_spoon", None, 0.021, 3000),
    "board": ("wooden_cutting_board", None, 0.030, None), "onion": ("yellow_onion", None, 0.085, 3200), "pear": ("food_pears_asian_01", "01b", 0.058, None), "roll": ("hamburger_buns", "023", 0.058, None),
    "candlestick": ("wooden_candlestick", None, 0.21, 5000), "crock": ("ceramic_vase_02", None, 0.20, 4500), "pan": ("brass_pan_01", None, 0.058, None),
}
WOODS = {"planks": "wood_table", "front": "wood_cabinet_worn_long", "oak": "wood_table_worn", "leather": "brown_leather"}
N, M = 2048, 1024  # a tile of what stands still, and of what can be picked up


def fetch():
    get = lambda u: json.loads(subprocess.run(["curl", "-sfL", "-m", "40", u], capture_output=True, check=True).stdout)

    def save(u, p):
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists():
            subprocess.run(["curl", "-sfL", "-m", "200", u, "-o", str(p)], check=True)

    for table, size in ((SCANS, "2k"), (WARES, "1k")):
        for model, *_ in table.values():
            f = get(f"https://api.polyhaven.com/files/{model}")["gltf"][size]["gltf"]
            save(f["url"], KEEP / model / f"{model}.gltf")
            for k, v in f["include"].items():
                save(v["url"], KEEP / model / k)
    for wood in WOODS.values():
        f = get(f"https://api.polyhaven.com/files/{wood}")
        for k in ("Diffuse", "nor_gl", "Rough", "AO"):
            save(f[k]["2k"]["jpg"]["url"], KEEP / "wood" / f"{wood}_{k}.jpg")


# --- shapes (in Blender) ---------------------------------------------------------------------


def tankard():
    """A quart pot of pewter, which nobody has scanned: turned body with mouldings, and a handle like an S."""
    tris = []

    def skin(rows, u, v, shut):
        """Rings of points with one normal each, and where they lie on the picture."""
        for i in range(len(rows) - 1):
            m = len(rows[i])
            for j in range(m if shut else m - 1):
                k = (j + 1) % m
                q = [(*rows[a][c], (u[0] + (u[1] - u[0]) * (c + (c < j)* m) / (m if shut else m - 1), v[a])) for a, c in ((i, j), (i, k), (i + 1, k), (i + 1, j))]
                for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                    if np.linalg.norm(np.cross(t[1][0] - t[0][0], t[2][0] - t[0][0])) > 1e-10:
                        tris.append(t)

    def turned(profile, u, v, sides=32):
        p = np.array(profile, float)
        d = np.gradient(p, axis=0)
        n = np.c_[d[:, 1], -d[:, 0]] / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]
        go = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        a = np.arange(sides) / sides * 2 * np.pi
        ring = lambda r, h: np.c_[np.cos(a) * r, np.full(sides, h), -np.sin(a) * r]
        skin([[(x, y) for x, y in zip(ring(r, h), ring(*w))] for (r, h), w in zip(p, n)], u, v[0] + (v[1] - v[0]) * go / go[-1], True)

    outside = [(0.0, 0.004), (0.040, 0.004), (0.046, 0.0), (0.0510, 0.0), (0.0525, 0.003), (0.0515, 0.0085), (0.0480, 0.0125), (0.0490, 0.0155), (0.0475, 0.0185), (0.0466, 0.022), (0.0452, 0.050), (0.0450, 0.0515), (0.0468, 0.0535),
               (0.0468, 0.0575), (0.0448, 0.0595), (0.0425, 0.095), (0.0412, 0.118), (0.0412, 0.1195), (0.0430, 0.1215), (0.0438, 0.126), (0.0432, 0.1305), (0.0415, 0.132)]
    inside = [(0.0415, 0.132), (0.0398, 0.1305), (0.0392, 0.124), (0.0405, 0.095), (0.0435, 0.045), (0.0445, 0.016), (0.040, 0.010), (0.0, 0.009)]
    turned(outside, (0, 1), (1.0, 0.36))
    turned(inside, (0, 1), (0.35, 0.12))
    # The handle: out of the rim, down in a bow, and its tail curled away from the body.
    way = np.array([(-0.0410, 0.1150), (-0.0520, 0.1210), (-0.0660, 0.1185), (-0.0775, 0.1040), (-0.0790, 0.0840), (-0.0725, 0.0640), (-0.0610, 0.0470), (-0.0510, 0.0360), (-0.0470, 0.0290), (-0.0500, 0.0225), (-0.0570, 0.0215)])
    t = np.linspace(0, len(way) - 1.001, 34)
    i = t.astype(int)
    P = np.pad(way, ((1, 2), (0, 0)), "edge")
    f = (t - i)[:, None]
    a, b, c, d = P[i], P[i + 1], P[i + 2], P[i + 3]
    line = 0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f**2 + (3 * b - a - 3 * c + d) * f**3)
    g = np.gradient(line, axis=0)
    g /= np.linalg.norm(g, axis=1, keepdims=True)
    wide, thick = np.interp(t, [0, 1, 4, 8, 10], [0.0075, 0.0072, 0.0062, 0.0048, 0.0030]), np.interp(t, [0, 1, 4, 8, 10], [0.0045, 0.0042, 0.0038, 0.0032, 0.0026])
    s = 12
    rows = []
    for (x, y), (gx, gy), w, h in zip(line, g, wide, thick):
        k = np.arange(s) / s * 2 * np.pi
        flat, out = np.cos(k), np.sin(k)
        n = np.c_[out / h * -gy, out / h * gx, flat / w]
        rows.append(list(zip(np.c_[x + out * h * -gy, y + out * h * gx, flat * w], n / np.linalg.norm(n, axis=1, keepdims=True))))
    skin(rows, (0.0, 0.30), np.interp(t, [0, 10], [0.0, 0.10]) + 0.0, True)
    # A knob for the thumb.
    k = np.linspace(-np.pi / 2, np.pi / 2, 9)
    e = np.arange(14) / 14 * 2 * np.pi
    rows = [[(np.array([-0.0530, 0.1275, 0]) + np.array([np.cos(q) * np.cos(o) * 0.0068, np.sin(q) * 0.0058, -np.cos(q) * np.sin(o) * 0.0080]), np.array([np.cos(q) * np.cos(o), np.sin(q), -np.cos(q) * np.sin(o)])) for o in e] for q in k]
    skin(rows, (0.4, 0.55), np.linspace(0.0, 0.10, 9), True)
    pos, normal, uv = (np.array([[c[z] for c in t] for t in tris], np.float32) for z in range(3))
    # All of it turned the way its normals say.
    way = np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0])
    back = (way * normal.sum(1)).sum(1) < 0
    for q in (pos, normal, uv):
        q[back] = q[back][:, ::-1]
    print("handle turned", int(back.sum()), "of", len(back))
    return pos, normal, uv


def shapes(only=()):
    import bpy
    from mathutils import Matrix, Vector

    for name, (model, part, high, tris) in {**SCANS, **WARES}.items():
        if only and name not in only:
            continue
        if not model:
            np.savez(KEEP / f"{name}.npz", **dict(zip(("pos", "normal", "uv"), tankard())))
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str((KEEP / model / f"{model}.gltf").resolve()))
        obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        for o in obs:
            if part and part not in o.name and part not in o.data.name:
                bpy.data.objects.remove(o)
        obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        bpy.ops.object.select_all(action="DESELECT")
        for o in obs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = obs[0]
        bpy.ops.object.make_single_user(object=True, obdata=True)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        if len(obs) > 1:
            bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        now = sum(len(p.vertices) - 2 for p in o.data.polygons)
        if tris and now > tris:
            o.modifiers.new("d", "DECIMATE").ratio = tris / now
        me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        me.calc_loop_triangles()
        v = np.array([(p.co.x, p.co.z, -p.co.y) for p in me.vertices], np.float32)  # y up
        lo, hi = v.min(0), v.max(0)
        size = high / (hi[1] - lo[1])
        v = (v - ((lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2)) * size
        loops = np.array([t.loops for t in me.loop_triangles])
        vert = np.array([l.vertex_index for l in me.loops])
        n = np.array([(c.vector.x, c.vector.z, -c.vector.y) for c in me.corner_normals], np.float32)
        uv = np.array([l.uv for l in me.uv_layers.active.data], np.float32)
        v = v * dict(beaker=(0.80, 1, 0.80)).get(name, (1, 1, 1))  # a flower pot made slim
        np.savez(KEEP / f"{name}.npz", pos=v[vert[loops]], normal=n[loops], uv=uv[loops])
        print("%-12s %6d triangles, %s" % (name, len(loops), (v.max(0) - v.min(0)).round(3)), flush=True)


# --- pictures --------------------------------------------------------------------------------


def paint():
    import cv2
    from native import texels

    rng = np.random.default_rng(3)
    linear = lambda im: np.where(im <= 0.04045, im / 12.92, ((im + 0.055) / 1.055) ** 2.4)
    srgb = lambda im: np.where(im <= 0.0031308, im * 12.92, 1.055 * np.maximum(im, 0) ** (1 / 2.4) - 0.055)
    read = lambda f, n: cv2.resize(cv2.imread(str(f)), (n, n), interpolation=cv2.INTER_AREA)[..., ::-1].astype(np.float32) / 255

    def rough_noise(n, f, seed):
        """Noise that tiles, from 0 to 1, with about f bumps across."""
        r = np.random.default_rng(seed)
        q = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n))
        h = np.fft.ifft2(np.fft.fft2(r.normal(size=(n, n))) * np.exp(-((np.log(np.maximum(q, 0.5) / f)) ** 2) / 0.5)).real
        h = (h - h.mean()) / h.std()
        return np.clip(0.5 + h * 0.22, 0, 1).astype(np.float32)

    def slopes(h, k):
        """A normal map from heights."""
        gx, gy = (np.roll(h, 1, 1) - np.roll(h, -1, 1)) * k, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
        l = np.sqrt(gx**2 + gy**2 + 1)
        return np.dstack([gx / l, gy / l]) * 0.5 + 0.5

    def own(model, part, n):
        """A model's own pictures: colour (linear), roughness, relief, metal."""
        d = KEEP / model / "textures"
        files = sorted(f.name for f in d.iterdir())
        pick = lambda *w: next((d / f for f in files if any(x in f for x in w) and (not part or part in f or not any(part in g for g in files))), None)
        c = linear(read(pick("_diff"), n))
        arm = pick("_arm")
        r = read(arm, n) if arm else None
        rough = r[..., 1] if arm else read(pick("rough"), n)[..., 0]
        metal = r[..., 2] if arm else np.zeros((n, n), np.float32)
        c = c * (0.55 + 0.45 * r[..., :1]) if arm else c
        return c, rough, read(pick("nor_gl"), n)[..., :2], metal

    def where_(name, n):
        """For each texel: how high it is on the thing (0 to 1), and its place on it."""
        s = np.load(KEEP / f"{name}.npz")
        uv = s["uv"].copy()
        uv[..., 1] = 1 - uv[..., 1]
        used, at, _ = texels((uv * n).reshape(-1, 2), s["pos"].reshape(-1, 3), s["normal"].reshape(-1, 3), n, n)
        i = cv2.distanceTransformWithLabels((~used).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)[1]
        spots = np.zeros((i.max() + 1, 3), np.float32)
        spots[i[used]] = at[used]
        at = spots[i]
        return at[..., 1] / s["pos"][..., 1].max(), at

    def dipped(name, c, rough, n, glaze, clay, line, seed, shiny=0.16):
        """White ware made into what was fired then: bare clay, dipped in a glaze that ran a little and broke at the edges."""
        up, at = where_(name, n)
        f = rough_noise(n, 9, seed) - 0.5
        turn = np.arctan2(at[..., 2], at[..., 0])
        edge = line + 0.035 * np.sin(turn * 3 + seed) + 0.030 * np.sin(turn * 7 + 2 * seed) + 0.05 * f
        k = np.clip((up - edge) / 0.012, 0, 1)
        thick = np.clip((up - edge) / 0.10, 0, 1)
        own_ = (c.mean(2) / max(float(np.median(c.mean(2))), 1e-3)).clip(0.35, 1.25)
        rings = 0.94 + 0.06 * np.sin(up * 160 + 2 * f)  # from the wheel
        spots = np.clip((rough_noise(n, 90, seed + 1) - 0.66) * 6, 0, 1)
        blotch = rough_noise(n, 5, seed + 2)
        g = np.float32(glaze) * (0.65 + 0.7 * blotch)[..., None] * (1.35 - 0.55 * thick)[..., None] * (1 - 0.55 * spots)[..., None]
        e = np.float32(clay) * (0.80 + 0.4 * rough_noise(n, 30, seed + 3))[..., None] * rings[..., None] * (1 - 0.25 * spots)[..., None]
        soot = np.clip(1 - up / 0.05, 0, 1) * 0.45
        out = (e * (1 - k[..., None]) + g * k[..., None]) * own_[..., None] * (1 - soot[..., None])
        return out, 0.82 * (1 - k) + (shiny + 0.25 * np.clip(rough - 0.3, 0, 1) + 0.12 * spots) * k

    def sheet(names, table, n, across=4):
        high = -(-len(names) // across)
        big, bump = np.zeros((high * n, across * n, 4), np.uint8), np.zeros((high * n // 2 if n == N else high * n, across * n // 2 if n == N else across * n, 3), np.uint8)
        m = n // 2 if n == N else n
        for i, name in enumerate(names):
            metal = np.zeros((n, n), np.float32)
            if name in WOODS:
                w = KEEP / "wood" / WOODS[name]
                c, rough, rel = linear(read(f"{w}_Diffuse.jpg", n)) * (0.5 + 0.5 * read(f"{w}_AO.jpg", n)), read(f"{w}_Rough.jpg", n)[..., 0], read(f"{w}_nor_gl.jpg", n)[..., :2]
                if name in ("planks", "oak"):
                    # Grain runs along V, as on every other wood.
                    c, rough = np.rot90(c).copy(), np.rot90(rough).copy()
                    rel = np.rot90(rel).copy()
                    rel = np.dstack([1 - rel[..., 1], rel[..., 0]])
                if name == "planks":
                    c = c * (1.02, 0.95, 0.86)
                    rough = np.clip(rough * 0.8, 0.22, 1)
                if name == "front":
                    c = c * (0.72, 0.70, 0.72)
                if name == "oak":
                    c = c * (0.80, 0.80, 0.80)
                    rough = np.clip(rough * 0.9, 0.25, 1)
            elif name in ("copper", "brass"):
                # Beaten by hand: little dents side by side, and tarnish that stays in them.
                p = rng.random((2600, 2)) * n
                y, x = np.mgrid[0:n:4, 0:n:4].astype(np.float32)
                from scipy.spatial import cKDTree

                d = cKDTree(p, boxsize=n).query(np.c_[x.ravel(), y.ravel()], k=2)[0]
                h = cv2.resize((np.minimum((d[:, 1] - d[:, 0]) / 22, 1.0) - (d[:, 0] / 34) ** 2 * 0.6).reshape(x.shape).astype(np.float32), (n, n), interpolation=cv2.INTER_CUBIC)
                h = cv2.GaussianBlur(h, (0, 0), 5)
                rel = slopes(cv2.GaussianBlur(h, (0, 0), 4), 1.5)
                t, s, f = rough_noise(n, 4, 21 + i), rough_noise(n, 14, 22 + i), rough_noise(n, 70, 23 + i)
                new, old = ((0.82, 0.36, 0.15), (0.27, 0.115, 0.055)) if name == "copper" else ((0.78, 0.55, 0.20), (0.26, 0.18, 0.06))
                k = np.clip((t * 0.55 + s * 0.35 + f * 0.25 - 0.52 - 0.12 * h) * 2.0, 0, 0.85)[..., None]
                c = np.float32(new) * (1 - k) + np.float32(old) * k
                if name == "copper":
                    g = np.clip((rough_noise(n, 11, 31) - 0.72) * 5, 0, 0.55)[..., None] * k
                    c = c * (1 - g) + np.float32((0.10, 0.22, 0.17)) * g
                rough = 0.24 + 0.36 * k[..., 0] + 0.08 * f
                metal += 1 - 0.35 * k[..., 0]
            elif name in ("glazed", "crockery"):
                # Pottery that is turned here and not scanned: a green lead glaze, and plain red clay.
                b, s, f = rough_noise(n, 5, 41 + i), np.clip((rough_noise(n, 80, 42 + i) - 0.68) * 6, 0, 1), rough_noise(n, 26, 43 + i)
                base = (0.115, 0.135, 0.040) if name == "glazed" else (0.36, 0.17, 0.095)
                c = np.float32(base) * (0.6 + 0.85 * b * f + 0.2)[..., None] * (1 - 0.5 * s)[..., None]
                rough = 0.14 + 0.18 * s + 0.1 * f if name == "glazed" else 0.78 + 0.1 * f
                rel = slopes(cv2.GaussianBlur(rough_noise(n, 60, 44 + i), (0, 0), 2) + 0.25 * np.sin(np.arange(n) * 2 * np.pi * 64 / n)[:, None].astype(np.float32), 0.8 if name == "glazed" else 1.6)
            elif name == "tankard":
                up, at = where_(name, n)
                r = np.hypot(at[..., 0], at[..., 2])
                h = at[..., 1]
                within = (r < np.interp(h, [0, 0.0091, 0.0101, 0.016, 0.045, 0.095, 0.124, 0.1305, 0.1312], [0, 0, 0.0412, 0.0453, 0.0443, 0.0412, 0.0399, 0.0405, 0.0])).astype(np.float32)
                seams = sum(np.exp(-(((h - s) / 0.0011) ** 2)) for s in (0.0125, 0.0185, 0.0512, 0.0598, 0.1192)) * (r < 0.0485)
                a, s, f = rough_noise(n, 6, 61), rough_noise(n, 22, 62), rough_noise(n, 120, 63)
                pits = np.clip((rough_noise(n, 55, 64) - 0.70) * 7, 0, 1)
                scratch = np.zeros((n, n), np.float32)
                for _ in range(60):
                    q, w, l = rng.random(2) * n, rng.normal(0, 0.35) + (np.pi / 2 if rng.random() < 0.25 else 0), rng.uniform(12, 90)
                    cv2.line(scratch, tuple(int(v) for v in q), tuple(int(v) for v in q + l * np.array([np.cos(w), np.sin(w)])), float(rng.uniform(0.2, 0.9)), 1, cv2.LINE_AA)
                worn = np.clip((h - 0.121) / 0.006, 0, 1) * (1 - within)  # the rim is rubbed bright
                old = np.clip(0.08 + 0.50 * a * s * 2 + 0.30 * pits + 0.8 * seams - 0.35 * worn, 0, 1)
                c = (np.float32((0.27, 0.268, 0.26)) * (1 - old[..., None]) + np.float32((0.075, 0.072, 0.066)) * old[..., None]) * (0.92 + 0.16 * f + 0.25 * scratch)[..., None]
                c = c * (1 - within * (0.50 + 0.42 * np.clip(1 - h / 0.12, 0, 1)))[..., None]
                rough = np.clip(0.34 + 0.25 * old + 0.08 * f - 0.14 * worn, 0.18, 0.75)
                rel = slopes(cv2.GaussianBlur(rough_noise(n, 13, 65), (0, 0), 3) * 1.0 - 0.10 * scratch - 0.08 * pits, 1.7)
                metal += 0.60 - 0.30 * old + 0.2 * worn
            else:
                model, part, *_ = table[name]
                c, rough, rel, metal = own(model, part, n)
                if name == "jug":
                    c, rough = dipped(name, c, rough, n, (0.150, 0.070, 0.020), (0.42, 0.25, 0.14), 0.30, 5)
                elif name == "bottle":
                    c, rough = dipped(name, c, rough, n, (0.075, 0.090, 0.036), (0.36, 0.27, 0.18), 0.24, 9, 0.13)
                elif name == "crock":
                    c, rough = dipped(name, c, rough, n, (0.30, 0.175, 0.052), (0.40, 0.20, 0.11), 0.62, 14, 0.18)
                elif name == "goblet":
                    # Pewter, gone grey, brighter where hands and mouths have been.
                    l = c.mean(2)
                    l = (l / np.percentile(l, 85)).clip(0.15, 1.1)
                    c = (l * (0.80 + 0.35 * rough_noise(n, 12, 51 + i)))[..., None] * np.float32((0.50, 0.49, 0.46))
                    rough = np.clip(rough + 0.10, 0.22, 0.7)
                elif name in ("kettle", "pan"):
                    c, rough = c * (0.95, 0.80, 0.72), np.clip(rough + 0.05, 0.2, 1)
                elif name == "beaker":
                    c = c * (0.95, 0.86, 0.78)
                elif name == "bench":
                    c = c * (0.85, 0.86, 0.86)
                elif name == "table":
                    c, rough = c * (0.92, 0.86, 0.80), np.clip(rough * 0.85, 0.2, 1)
            if name in ("table", "planks", "front", "oak", "bench"):
                # The pictures are redder than old oak is.
                c = c * 0.62 + (c @ np.float32((0.35, 0.5, 0.15)))[..., None] * np.float32((1.25, 0.96, 0.66)) * 0.38
            if name in ("planks", "front", "oak"):
                c = (c * 0.55 + (c @ np.float32((0.35, 0.5, 0.15)))[..., None] * np.float32((1.12, 0.98, 0.76)) * 0.45) * 1.15
            y, x = i // across, i % across
            big[y * n : (y + 1) * n, x * n : (x + 1) * n] = np.dstack([(srgb(c.clip(0, 1)) * 255 + 0.5), np.clip(rough, 0.02, 1) * 255]).clip(0, 255).astype(np.uint8)
            bump[y * m : (y + 1) * m, x * m : (x + 1) * m] = (np.dstack([cv2.resize(rel.astype(np.float32), (m, m), interpolation=cv2.INTER_AREA), cv2.resize(metal.astype(np.float32), (m, m), interpolation=cv2.INTER_AREA)]).clip(0, 1) * 255 + 0.5).astype(np.uint8)
            print(name, (c.mean((0, 1))).round(3), round(float(rough.mean()), 2), flush=True)
        return big, bump

    for f, names, table, n in (("art/fine", FINE, SCANS, N), ("things/wares", tuple(WARES), WARES, M)):
        big, bump = sheet(names, table, n)
        cv2.imwrite(f"{f}_paint.webp", big[..., [2, 1, 0, 3]], [cv2.IMWRITE_WEBP_QUALITY, 90])
        cv2.imwrite(f"{f}_relief.jpg", bump[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])
        print(f, big.shape, os.path.getsize(f"{f}_paint.webp") // 1000, "kB")


if __name__ == "__main__":
    sys.path.insert(0, "tools")
    word = next(a for a in sys.argv[1:] if a in ("fetch", "shapes", "paint"))
    if word == "shapes":
        shapes([a for a in sys.argv[1:] if a in SCANS or a in WARES])
    else:
        dict(fetch=fetch, paint=paint)[word]()
