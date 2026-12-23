"""Bakes the light and writes each chunk of the world to tools/cache/pack for tools/pack.gd."""

import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

import kits as K
import land as L
import place
from native import Light

DRAFT = "--draft" in sys.argv
PACK = Path("tools/cache/pack")
PACK.mkdir(parents=True, exist_ok=True)
Path("world/far").mkdir(parents=True, exist_ok=True)
SUN = np.array([-0.70, 0.66, 0.42])
SUN /= np.linalg.norm(SUN)
LIT = 128 if DRAFT else 512  # light texels along a chunk
C, H = L.CHUNK, L.HALF

BIG = ("fir_a", "fir_b", "pine_a", "pine_b")
TALL = BIG + ("snag_a", "sapling_a", "sapling_b")
BULKY = ("boulder_a", "boulder_b", "boulder_c", "log_a", "log_b", "stump")
SMALL = ("rock_a", "rock_b", "stones", "branches", "roots", "fern_a", "fern_b", "bush_a", "grass_a", "grass_b", "clover")

t0 = time.time()
say = lambda *a: print("%5.0f s" % (time.time() - t0), *a, flush=True)
kits = K.everything()
where = {k: v for k, v in place.everything().items() if k in kits}
say("placed", sum(len(v) for v in where.values()), "missing:", [k for k in TALL + BULKY + SMALL if k not in kits])


def matrices(r):
    """3x4 row-major transforms from rows of x, y, z, yaw, scale, lean x, lean z, phase."""
    n = np.c_[-r[:, 5], np.ones(len(r)), -r[:, 6]]
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    f = np.c_[np.sin(r[:, 3]), np.zeros(len(r)), np.cos(r[:, 3])]
    x = np.cross(n, f)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    z = np.cross(x, n)
    m = np.zeros((len(r), 3, 4), np.float32)
    s = r[:, 4:5]
    m[:, :, 0], m[:, :, 1], m[:, :, 2], m[:, :, 3] = x * s, n * s, z * s, r[:, :3]
    return m


# --- light ---------------------------------------------------------------------------------

light = Light()
a, h = L.core()
q = np.stack(np.meshgrid(a, a), -1)
v = np.dstack([q[..., 0], h, q[..., 1]]).astype(np.float32)[::2, ::2]
quads = lambda v: np.stack([v[:-1, :-1], v[1:, :-1], v[:-1, 1:], v[:-1, 1:], v[1:, :-1], v[1:, 1:]], 2).reshape(-1, 3, 3)
light.land(quads(v))
fa, fh = L.far()
q = np.stack(np.meshgrid(fa, fa), -1)
v = np.dstack([q[..., 0], fh - 25 * (np.abs(q).max(-1) < H + 20), q[..., 1]]).astype(np.float32)
light.land(quads(v))
alphas = {}


def alpha(material):
    if material not in alphas:
        f = Path(f"art/{material}_albedo.png")
        im = Image.open(f) if f.exists() else None
        alphas[material] = np.asarray(im.getchannel("A").resize((1024, 1024), Image.BOX)) if im and im.mode == "RGBA" else None
    return alphas[material]


for name, r in where.items():
    if name in ("grass_b", "clover", "grass_a", "bush_a", "stones"):
        continue
    level = kits[name].get("LOD1", kits[name]["LOD0"])
    m = light.model([(p["pos"][p["index"]], p["uv"][p["index"]], alpha(p["material"])) for p in level])
    light.place(m, matrices(r))
light.ready()
say("light scene")

step = C / LIT
b = np.arange(-H + step / 2, H, step)
X, Z = np.meshgrid(b, b)
Y = L.ground(X, Z)
pts = np.dstack([X, Y, Z]).astype(np.float32).reshape(-1, 3)
sun = light.sun(pts, SUN, 6 if DRAFT else 14).reshape(X.shape)
say("sun on the ground", round(float(sun.mean()), 3))
k = max(1, LIT // 64)
d = np.arange(-H + 0.5, H, 1.0)
DX, DZ = np.meshgrid(d, d)
sky = light.sky(np.dstack([DX, L.ground(DX, DZ), DZ]).reshape(-1, 3), 24 if DRAFT else 72, reach=45).reshape(DX.shape)
# Some always filters down.
sky = 0.24 + 0.76 * sky
say("sky on the ground", round(float(sky.mean()), 3))
sky_fine = np.asarray(Image.fromarray(sky).resize(X.shape[::-1], Image.BICUBIC)).clip(0, 1)


def pixel(image, x, z, size):
    i = ((np.asarray(z) + H) / size).astype(int).clip(0, image.shape[0] - 1)
    j = ((np.asarray(x) + H) / size).astype(int).clip(0, image.shape[1] - 1)
    return image[i, j]


def instances(name, r):
    """The MultiMesh buffer: transform, colour (1, 1, phase, sky), custom (four sun values)."""
    n = len(r)
    m = matrices(r).reshape(n, 12)
    out = np.zeros((n, 20), np.float32)
    out[:, :12] = m
    out[:, 12] = out[:, 13] = 1
    out[:, 14] = r[:, 7]
    if name in TALL:
        around = [pixel(sky, r[:, 0] + dx, r[:, 2] + dz, 1.0) for dx, dz in ((1.3, 0), (-1.3, 0), (0, 1.3), (0, -1.3))]
        out[:, 15] = np.mean(around, 0)
    else:
        # Measured over the top of it, or a rock would stand in its own shade.
        over = max(p["pos"][:, 1].max() for p in kits[name]["LOD0"]) * r[:, 4] + 0.05
        out[:, 15] = 0.24 + 0.76 * light.sky(np.c_[r[:, 0], r[:, 1] + over, r[:, 2]], 32, 0.0, 45)
    if name in TALL:
        # The sun at four heights, just outside the crown on its side.
        top = max(p["pos"][:, 1].max() for p in kits[name]["LOD0"]) * r[:, 4]
        wide = np.max([np.abs(p["pos"][:, [0, 2]]).max() for p in kits[name]["LOD0"]]) * r[:, 4] * 0.72
        for i, f in enumerate((0.06, 0.34, 0.62, 0.92)):
            reach = wide * (1.05 - f) / 0.95
            p = np.c_[r[:, 0] + SUN[0] / 0.755 * reach, r[:, 1] + top * f, r[:, 2] + SUN[2] / 0.755 * reach]
            out[:, 16 + i] = light.sun(p, SUN, 24, 0.02, 0.0)
    elif name in BULKY or name in ("rock_a", "roots", "branches"):
        # At its four corners.
        e = np.max([np.abs(p["pos"][:, [0, 2]]).max(0) for p in kits[name]["LOD0"]], 0) * 0.55
        up = max(p["pos"][:, 1].max() for p in kits[name]["LOD0"]) * r[:, 4] * 0.9
        for i, (sx, sz) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
            w = m.reshape(n, 3, 4)
            p = w[:, :, 3] + w[:, :, 0] * sx * e[0] + w[:, :, 2] * sz * e[1]
            p[:, 1] = np.maximum(p[:, 1], L.ground(p[:, 0], p[:, 2])) + up + 0.05
            out[:, 16 + i] = light.sun(p, SUN, 16, 0.02, 0.0)
    else:
        p = np.c_[r[:, 0], r[:, 1] + 0.3 * r[:, 4], r[:, 2]]
        out[:, 16:] = light.sun(p, SUN, 8, 0.03, 0.0)[:, None]
    return out


buffers = {k: instances(k, r) for k, r in where.items()}
for k, wide in (("grass_a", 1.45), ("grass_b", 1.5)):
    # Tufts spread, so that fewer cover the ground.
    if k in buffers:
        buffers[k][:, [0, 2, 4, 6, 8, 10]] *= wide
say("light on the instances")

# --- writing -------------------------------------------------------------------------------


class File:
    """One binary file and what is where in it."""

    def __init__(self, name):
        self.name, self.data, self.map, self.at = name, [], {}, 0

    def add(self, key, array):
        raw = np.ascontiguousarray(array).tobytes()
        self.map[key] = [self.at, len(raw)] + list(array.shape)
        self.data.append(raw)
        self.at += len(raw)

    def save(self, **more):
        (PACK / f"{self.name}.bin").write_bytes(b"".join(self.data))
        (PACK / f"{self.name}.json").write_text(json.dumps({"arrays": self.map, **more}))


def patch(x0, z0, n, step, skirt, coarse=1):
    """A square of terrain with a skirt hanging from its edge to hide the seams."""
    i = np.arange(-1, n + 2).clip(0, n)
    down = np.zeros((n + 3, n + 3), np.float32)
    down[0], down[-1], down[:, 0], down[:, -1] = skirt, skirt, skirt, skirt
    x, z = np.meshgrid(x0 + i * step, z0 + i * step)
    y = L.ground(x, z)
    if coarse > 1:
        # Meet a coarser neighbour along the edge.
        g = np.arange(0, n + 1, coarse)
        for row in (1, -2):
            y[row, 1:-1] = np.interp(i[1:-1], g, y[row, 1:-1][g])
            y[1:-1, row] = np.interp(i[1:-1], g, y[1:-1, row][g])
        y[0], y[-1], y[:, 0], y[:, -1] = y[1], y[-2], y[:, 1], y[:, -2]
    e = max(step, 0.5)
    nx, nz = (L.ground(x - e, z) - L.ground(x + e, z)) / (2 * e), (L.ground(x, z - e) - L.ground(x, z + e)) / (2 * e)
    normal = np.dstack([nx, np.ones_like(nx), nz])
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    pos = np.dstack([x - x0, y - down, z - z0]).astype(np.float32)
    w = n + 3
    q = (np.arange(n + 2)[:, None] * w + np.arange(n + 2)).ravel()
    # Turn each square's diagonal along the crease.
    p = pos.reshape(-1, 3)
    turn = np.abs(p[q, 1] - p[q + w + 1, 1]) < np.abs(p[q + 1, 1] - p[q + w, 1])
    one = np.c_[q, q + 1, q + w, q + 1, q + w + 1, q + w]
    two = np.c_[q, q + 1, q + w + 1, q, q + w + 1, q + w]
    return p, normal.astype(np.float32).reshape(-1, 3), np.where(turn[:, None], two, one).astype(np.int32).ravel()


def cells(buffer, x0, z0, size, span):
    """Split instances into squares."""
    i = ((buffer[:, 3] - x0) / size).astype(int).clip(0, span - 1)
    j = ((buffer[:, 11] - z0) / size).astype(int).clip(0, span - 1)
    for b in range(span):
        for a in range(span):
            k = (i == a) & (j == b)
            if k.any():
                yield a, b, buffer[k]


weights = L.layers(*np.meshgrid(np.arange(-H + 0.25, H, 0.5), np.arange(-H + 0.25, H, 0.5)))
say("ground layers")
solid = 0
for cz in range(-L.CORE, L.CORE):
    for cx in range(-L.CORE, L.CORE):
        x0, z0 = cx * C, cz * C
        f = File(f"near_{cx}_{cz}")
        s = np.linspace(z0 - 6, z0 + C + 6, 60)
        fine = bool(((L.stream(s) > x0 - 6) & (L.stream(s) < x0 + C + 6)).any())
        n, grid = (128, 0.5) if fine else (64, 1.0)
        for key, arr in zip(("pos", "normal", "index"), patch(x0, z0, n, grid, 0.5, 2 if fine else 1)):
            f.add(key, arr)
        g = np.arange(n + 1) * grid
        f.add("heights", L.ground(*np.meshgrid(x0 + g, z0 + g)).astype(np.float32))
        i, j = (cz + L.CORE) * LIT, (cx + L.CORE) * LIT
        f.add("light", np.dstack([sun[i : i + LIT, j : j + LIT] * 255 + 0.5, (sky_fine[i : i + LIT, j : j + LIT] * 63 + 0.5).astype(int) * 4]).astype(np.uint8))
        i, j = (cz + L.CORE) * 128, (cx + L.CORE) * 128
        w = weights[i : i + 128, j : j + 128]
        f.add("layers", (w[..., 1:5] / np.maximum(1 - w[..., 5:6], 0.05) * 255 + 0.5).clip(0, 255).astype(np.uint8))
        tris = []
        for name, b in buffers.items():
            b = b[(b[:, 3] >= x0) & (b[:, 3] < x0 + C) & (b[:, 11] >= z0) & (b[:, 11] < z0 + C)].copy()
            if not len(b):
                continue
            if "COL" in kits[name]:
                for p in kits[name]["COL"]:
                    t = p["pos"][p["index"]].reshape(-1, 3)
                    m = b[:, :12].reshape(-1, 3, 4).astype(float)
                    w = np.einsum("nij,kj->nki", m[:, :, :3], t) + m[:, None, :, 3]
                    tris.append((w - (x0, 0, z0)).reshape(-1, 3))
            b[:, 3] -= x0
            b[:, 11] -= z0
            if name in SMALL:
                for i, j, c in cells(b, 0, 0, 16, 4):
                    f.add(f"small|{name}|{i}|{j}", c)
            else:
                for i, j, c in cells(b, 0, 0, 16, 4):
                    f.add(f"large|{name}|{i}|{j}", c)
        if tris:
            f.add("solid", np.concatenate(tris).astype(np.float32))
            solid += sum(len(t) for t in tris) // 3
        f.save(x=cx, z=cz, cells=n, grid=grid)

        f = File(f"mid_{cx}_{cz}")
        for key, arr in zip(("pos", "normal", "index"), patch(x0, z0, 16, 4.0, 1.6)):
            f.add(key, arr)
        for name, b in buffers.items():
            b = b[(b[:, 3] >= x0) & (b[:, 3] < x0 + C) & (b[:, 11] >= z0) & (b[:, 11] < z0 + C)].copy()
            if len(b) and name not in SMALL and "LOD2" in kits[name]:
                b[:, 3] -= x0
                b[:, 11] -= z0
                f.add(f"large|{name}", b)
        f.save(x=cx, z=cz)
say("chunks,", solid, "solid triangles")

# --- far away ------------------------------------------------------------------------------

f = File("far")
views = json.loads(Path("source/trees_far.json").read_text())["rows"]


def pictured(b, kind):
    """Far trees are all one mesh, so the colour says which row of the atlas each is and how tall."""
    b = b.copy()
    b[:, 12] = (np.asarray(kind) + 0.5) / 4
    b[:, 13] = np.array([v["height_m"] for v in views])[kind] / 32
    return b


for cz in range(-L.CORE, L.CORE):
    for cx in range(-L.CORE, L.CORE):
        for key, arr in zip(("pos", "normal", "index"), patch(cx * C, cz * C, 8, 8.0, 3.0)):
            f.add(f"tile|{cx}|{cz}|{key}", arr)
        b = np.concatenate([pictured(buffers[name], np.full(len(buffers[name]), i)) for i, name in enumerate(BIG)])
        b = b[(b[:, 3] >= cx * C) & (b[:, 3] < cx * C + C) & (b[:, 11] >= cz * C) & (b[:, 11] < cz * C + C)]
        b[:, 3] -= cx * C
        b[:, 11] -= cz * C
        f.add(f"trees|{cx}|{cz}", b)

# The hills: the coarse map, thinned where it is smooth, without the part the chunks cover.
import fast_simplification

n = len(fa)
gx, gz = np.meshgrid(fa, fa)
keep = np.abs(np.stack([gx, gz])).max(0) >= H - 1
i = (np.arange(n - 1)[:, None] * n + np.arange(n - 1)).ravel()
quad = np.c_[i, i + 1, i + n, i + 1, i + n + 1, i + n].reshape(-1, 3)
# Rows and columns of the grid that fall exactly on the edge of the chunks.
edge = np.abs(fa[:, None] - np.array([-H, H])).argmin(0)
px, pz = gx.copy(), gz.copy()
for e, side in zip(edge, (-H, H)):
    pz[e], px[:, e] = side, side
inside = (np.abs(px) <= H) & (np.abs(pz) <= H)
hy = np.where(np.hypot(px, pz) < 420, L.height(px, pz), fh)
verts = np.c_[px.ravel(), hy.ravel(), pz.ravel()].astype(np.float32)
hole = inside.ravel()[quad].all(1)
quad = quad[~hole]
used, quad = np.unique(quad, return_inverse=True)
verts, quad = verts[used], quad.reshape(-1, 3).astype(np.int32)
for agg in (5, 7, 9):
    if len(quad) > 34000:
        verts, quad = fast_simplification.simplify(verts, quad, target_count=30000, agg=agg)
e = verts[quad]
normal = np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0])
flip = normal[:, 1] > 0  # Godot's front faces are clockwise
quad[flip] = quad[flip][:, [0, 2, 1]]
e = 9.0
nh = lambda x, z: __import__("scipy.ndimage", fromlist=["x"]).map_coordinates(fh, [(z + L.FAR) / 12.0, (x + L.FAR) / 12.0], order=1, mode="nearest")
nrm = np.c_[nh(verts[:, 0] - e, verts[:, 2]) - nh(verts[:, 0] + e, verts[:, 2]), np.full(len(verts), 2 * e), nh(verts[:, 0], verts[:, 2] - e) - nh(verts[:, 0], verts[:, 2] + e)]
nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
f.add("hills|pos", verts.astype(np.float32))
f.add("hills|normal", nrm.astype(np.float32))
f.add("hills|index", quad.astype(np.int32).ravel())
f.add("hills|sun", light.sun(verts + nrm * 6 + (0, 3, 0), SUN, 12, 0.03, 0.0))
say("hills", len(quad), "triangles")

# Trees on the hillsides near enough to be seen as trees, in 256 m tiles.
rng = np.random.default_rng(99)
R = 900
p = L.scatter(rng, 7.0, (-R, -R, R, R), lambda x, z: (np.abs(np.stack([x, z])).max(0) > H + 2) * (np.hypot(x, z) < R) * (0.35 + 0.65 * L.smooth(R, 380, np.hypot(x, z))), tries=60000)
d, along = L.near_stream(p[:, 0], np.clip(p[:, 1], -H - 70, H + 70))
p = p[d > 9 + 0.05 * np.abs(p[:, 1])]
y = np.where(np.hypot(*p.T) < 420, L.height(p[:, 0], p[:, 1]), nh(p[:, 0], p[:, 1]))
pine = rng.random(len(p)) < 0.4
kind = np.where(pine, 2, 0) + (rng.random(len(p)) < 0.45)
b = np.zeros((len(p), 20), np.float32)
s = rng.uniform(0.8, 1.2, len(p))
b[:, 0] = b[:, 5] = b[:, 10] = s
b[:, 3], b[:, 7], b[:, 11] = p[:, 0], y - 0.5, p[:, 1]
b[:, 12], b[:, 13], b[:, 14], b[:, 15] = 1, 1, rng.random(len(p)), 0.7
lit = light.sun(np.c_[p[:, 0], y + 16, p[:, 1]], SUN, 6, 0.03, 0.0)
b[:, 16:] = lit[:, None] * (0.35, 0.7, 0.95, 1.0)
for i, j, c in cells(pictured(b, kind), -1024, -1024, 256, 8):
    f.add(f"hilltrees|{i}|{j}", c)
say("hill trees", len(p))

# The stream, a strip five points wide that follows the water.
z = np.arange(-H - 60, H + 60.1, 1.0)
flow = np.r_[0, np.cumsum(np.hypot(np.diff(z), np.diff(L.stream(z))))]
strip, uv = [], []
for side in (-1, -0.55, 0, 0.55, 1):
    reach = (L.width(z) + 0.95) * side
    x = L.stream(z) + reach
    strip.append(np.c_[x, L.water(z), z])
    uv.append(np.c_[reach, flow])
strip, uv = np.stack(strip, 1), np.stack(uv, 1)
bed = L.height(strip[..., 0].clip(-H - 7, H + 7), strip[..., 2])
deep = (strip[..., 1] - bed).clip(0, 2)
i = (np.arange(len(z) - 1)[:, None] * 5 + np.arange(4)).ravel()
f.add("water|pos", strip.reshape(-1, 3).astype(np.float32))
f.add("water|uv", uv.reshape(-1, 2).astype(np.float32))
f.add("water|deep", deep.reshape(-1).astype(np.float32))
f.add("water|index", np.c_[i, i + 1, i + 5, i + 1, i + 6, i + 5].astype(np.int32).ravel())

# The land in one picture, for the distance: colour, and light.
mean = []
for name in ("needles", "moss", "grass", "path", "pebbles", "rock"):
    im = next(Path("art/ground").glob(f"?_{name}_albedo.png"))
    mean.append((np.asarray(Image.open(im).convert("RGB")).astype(np.float32) / 255) ** 2.2)
mean = np.array([m.reshape(-1, 3).mean(0) for m in mean])
picture = weights @ mean
under = np.asarray(Image.fromarray(sky).resize(picture.shape[1::-1], Image.BICUBIC))
Image.fromarray(((picture.clip(0, 1) ** (1 / 2.2)) * 255 + 0.5).astype(np.uint8)).save("world/far/land.png")
small = np.asarray(Image.fromarray(sun).resize((1024, 1024), Image.BOX))
Image.fromarray((np.dstack([small, under, under * 0]).clip(0, 1) * 255 + 0.5).astype(np.uint8)).save("world/far/light.png")
gy, gx = np.gradient(L.ground(DX, DZ))
f.save(
    core=L.CORE, chunk=C, start=[L.START[0], float(L.ground(*L.START)), L.START[1]], sun=SUN.tolist(),
    small=SMALL, tall=TALL, big=BIG, mean=mean.tolist(),
)
say("done")
