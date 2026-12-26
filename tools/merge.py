"""Joins the town's models into one mesh a square, with a light map of their own.

Every model is cut from the same stack of materials, so a square full of houses and carts draws at once. Which
layer of the stack a corner uses is kept in its U: layer * 64 + u.
"""

import hashlib
from pathlib import Path

import numpy as np

from native import calm, pane, texels

LAYERS = ("lime", "daub", "beam", "boards", "rubble", "ashlar", "thatch", "shingle", "tile", "straw", "plank", "iron", "linen", "painted", "leather", "coal",
          "floor", "smoke", "wool", "pot", "pewter", "food", "wax", "flag")
CACHE = Path("tools/cache/unwrap")


def layer_of(material):
    """Which tile of its stack: the town's, or for the better furniture that of tools/scans.py."""
    if material.startswith("fine_"):
        from scans import FINE

        return FINE.index(material[5:])
    if material == "glass":
        return 0
    return LAYERS.index(material)


def whole(parts):
    """The parts of a model as one: pos, normal, uv with the layer in it, colour, index."""
    out, start = [], 0
    for p in parts:
        layer = layer_of(p["material"])
        uv = p["uv"].copy()
        uv[:, 0] -= np.floor(uv[:, 0].min())
        if uv[:, 0].max() >= 63:
            uv[:, 0] = np.clip(uv[:, 0], 0, 63)
        uv[:, 0] += layer * 64
        out.append((p["pos"], p["normal"], uv, p["color"], p["index"] + start))
        start += len(p["pos"])
    return [np.concatenate(a) for a in zip(*out)]


def unwrap(name, level, parts, density):
    """The same, cut up to lie flat: with a second uv in texels, and the size of the sheet it lies on."""
    import xatlas

    pos, normal, uv, color, index = whole(parts)
    key = hashlib.md5(b"3" + b"".join(np.ascontiguousarray(a).tobytes() for a in (pos, normal, uv, color, index)) + str(density).encode()).hexdigest()
    f = CACHE / f"{name}_{level}_{key}.npz"
    if f.exists():
        d = np.load(f)
        return [d[k] for k in ("pos", "normal", "uv", "color", "index", "flat")], tuple(int(v) for v in d["size"])
    CACHE.mkdir(parents=True, exist_ok=True)
    # The same shape with other paint on it lies as it did, and the light that was found for it still holds.
    shape = lambda p, n, i: hashlib.md5(b"".join(np.ascontiguousarray(a[i], np.float32).tobytes() for a in (p, n)) + str(density).encode()).hexdigest()
    mine = shape(pos, normal, index)
    for old in sorted(CACHE.glob(f"{name}_{level}_*.npz"), key=lambda f: -f.stat().st_mtime)[:4]:
        d = np.load(old)
        if len(d["index"]) == len(index) and shape(d["pos"], d["normal"], d["index"]) == mine:
            corners = np.concatenate([a[index.ravel()].astype(np.float32) for a in (pos, normal, uv, color)] + [d["flat"][d["index"].ravel()]], 1)
            _, first, back = np.unique(corners.view(np.uint32), axis=0, return_index=True, return_inverse=True)
            order = np.argsort(first)  # as they came, so that what is near is drawn near
            place = np.empty_like(order)
            place[order] = np.arange(len(order))
            corners = corners[first[order]]
            out = [corners[:, :3], corners[:, 3:6], corners[:, 6:8], corners[:, 8:-2], place[back.ravel()].reshape(-1, 3).astype(np.int32), corners[:, -2:]]
            np.savez(f, size=d["size"], **dict(zip(("pos", "normal", "uv", "color", "index", "flat"), out)))
            return out, tuple(int(v) for v in d["size"])
    a = xatlas.Atlas()
    a.add_mesh(pos.astype(np.float32), index.astype(np.uint32), normal.astype(np.float32))
    chart, pack = xatlas.ChartOptions(), xatlas.PackOptions()
    chart.max_cost = 3.0
    pack.texels_per_unit, pack.padding, pack.bilinear, pack.create_image, pack.rotate_charts = density, 2, True, False, True
    a.generate(chart, pack)
    which, index, flat = a[0]
    size = (a.width, a.height)
    flat = flat * np.float32(size)
    out = [pos[which], normal[which], uv[which], color[which], index.astype(np.int32), flat.astype(np.float32)]
    np.savez(f, size=size, **dict(zip(("pos", "normal", "uv", "color", "index", "flat"), out)))
    return out, size


def shelve(sizes, wide=None):
    """Lay rectangles out in rows. Returns where each goes and how big the sheet is."""
    area = sum(w * h for w, h in sizes)
    wide = max(max(w for w, h in sizes), int(np.ceil(np.sqrt(area * 1.12) / 4) * 4))
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i][1])
    at, x, y, row = [None] * len(sizes), 0, 0, 0
    for i in order:
        w, h = sizes[i]
        if x + w > wide:
            x, y, row = 0, y + row, 0
        at[i] = (x, y)
        x, row = x + w, max(row, h)
    return at, (int(wide), int(np.ceil((y + row) / 4) * 4))


def join(items):
    """`items` are (unwrapped model, its size, 3x4 matrix, tone, swap daub and lime). One mesh and its light map's size."""
    at, (w, h) = shelve([size for _, size, *_ in items])
    out, start = [], 0
    for ((pos, normal, uv, color, index, flat), size, m, tone, swap), (x, y) in zip(items, at):
        turn = m[:, :3].astype(float)
        p = pos @ turn.T + m[:, 3]
        n = normal @ np.linalg.inv(turn)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        if np.linalg.det(turn) < 0:
            index = index[:, ::-1]
        uv, color = uv.copy(), color.copy()
        layer = np.floor(uv[:, 0] / 64)
        if swap:
            uv[layer == 0, 0] += 64
            uv[layer == 1, 0] -= 64
        color[:, 2] = np.clip(color[:, 2] + tone, 0, 1)
        out.append((p, n, uv, color, flat + np.float32((x, y)), index + start))
        start += len(pos)
    p, n, uv, color, flat, index = (np.concatenate(a) for a in zip(*out))
    return dict(pos=p, normal=n, uv=uv, color=color, flat=flat, index=index), (w, h)


def bake(light, mesh, size, suns, samples, off, glow=None, lamps=None, soft=0):
    """What reaches each texel of a joined mesh, measured `off` metres from its surface: each of the suns, the sky, firelight
    (`glow`) and the light of windows and lanterns (`lamps`). Two maps: sun 0, 1, 2 and the sky, then sun 3, 4, fire and
    lamps. `soft` is how far the grain is smoothed out."""
    w, h = size
    i = mesh["index"].ravel()
    used, at, up = texels(mesh["flat"][i], mesh["pos"][i], mesh["normal"][i], w, h)
    p, n = at[used], up[used]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    q = p + n * off
    out = np.zeros((h, w, 8), np.float32)
    for sun, to in zip(suns, (0, 1, 2, 4, 5)):
        toward = n @ np.float32(sun)
        lit = np.zeros(len(p), np.float32)
        k = toward > -0.12
        lit[k] = light.sun(q[k], sun, samples[0], 0.006, 0.0)
        # Where the sun only grazes a wall, the wall's own bumps shade it.
        out[used, to] = lit * np.clip((toward + 0.02) / 0.2, 0, 1)
    out[used, 3] = 0.10 + 0.90 * light.facing(q, n, samples[1])
    if glow is not None:
        out[used, 6] = glow(p + n * 0.004, n)
    if lamps is not None:
        out[used, 7] = lamps(p + n * 0.004, n)
    if soft:
        out = calm(out, used, at, up, soft, 2)
    out = (out.clip(0, 1) * 255 + 0.5).astype(np.uint8)
    return out[..., :4], out[..., 4:]


def windows(pos, index, which, light):
    """Glowing panes as lamps for the tracer: a rectangle for each window. `which` picks the triangles."""
    out = []
    seen = {}
    for t in np.flatnonzero(which):
        p = pos[index[t]]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        l = np.linalg.norm(n)
        if l < 1e-6:
            continue
        n /= l
        key = (*np.round(n * 4).astype(int), round(float(n @ p[0]) * 20))
        seen.setdefault(key, []).append(p)
    for key, tris in seen.items():
        # Panes in one plane, gathered into windows by how near they are to each other.
        tris = np.array(tris)
        mid = tris.mean(1)
        left = set(range(len(tris)))
        while left:
            group, edge = [], [left.pop()]
            while edge:
                i = edge.pop()
                group.append(i)
                near = [j for j in left if np.linalg.norm(mid[j] - mid[i]) < 0.45]
                left -= set(near)
                edge += near
            q = tris[group].reshape(-1, 3)
            n = np.cross(tris[group[0]][1] - tris[group[0]][0], tris[group[0]][2] - tris[group[0]][0])
            n /= np.linalg.norm(n)
            v = np.array([0, 1.0, 0]) - n * n[1]
            v /= np.linalg.norm(v)
            u = np.cross(v, n)
            a, b = q @ u, q @ v
            c = u * (a.min() + a.max()) / 2 + v * (b.min() + b.max()) / 2 + n * (q[0] @ n)
            out.append(pane(c + n * 0.01, u * np.ptp(a) / 2, v * np.ptp(b) / 2, light))
    return out


def tangents(pos, normal, uv, index):
    """Which way U runs along the surface at each corner, and whether V turns left or right of it."""
    a, b, c = pos[index[:, 0]], pos[index[:, 1]], pos[index[:, 2]]
    s, t, r = uv[index[:, 0]], uv[index[:, 1]], uv[index[:, 2]]
    e, f = b - a, c - a
    u1, u2, v1, v2 = t[:, 0] - s[:, 0], r[:, 0] - s[:, 0], t[:, 1] - s[:, 1], r[:, 1] - s[:, 1]
    d = u1 * v2 - u2 * v1
    d = np.where(np.abs(d) < 1e-12, 1e-12, d)
    size = np.linalg.norm(np.cross(e, f), axis=1)[:, None]
    along = (e * v2[:, None] - f * v1[:, None]) / d[:, None]
    down = (f * u1[:, None] - e * u2[:, None]) / d[:, None]
    along = along / np.maximum(np.linalg.norm(along, axis=1, keepdims=True), 1e-9) * size
    down = down / np.maximum(np.linalg.norm(down, axis=1, keepdims=True), 1e-9) * size
    T, B = np.zeros((len(pos), 3)), np.zeros((len(pos), 3))
    for k in range(3):
        np.add.at(T, index[:, k], along)
        np.add.at(B, index[:, k], down)
    T -= normal * (T * normal).sum(1, keepdims=True)
    l = np.linalg.norm(T, axis=1, keepdims=True)
    side = np.cross(normal, np.where(np.abs(normal[:, 1:2]) < 0.9, [[0.0, 1, 0]], [[1.0, 0, 0]]))
    T = np.where(l > 1e-9, T / np.maximum(l, 1e-9), side)
    # In glTF and Godot V runs down, and a normal map's green points up.
    hand = np.where((np.cross(normal, T) * B).sum(1) > 0, -1.0, 1.0)
    return np.c_[T, hand].astype(np.float32)
