"""Bakes the light and writes each chunk of the world to tools/cache/pack for tools/pack.gd.

--draft bakes rougher shadows. --part x0 z0 x1 z1 only does the chunks from x0, z0 to x1, z1, and keeps the rest.
"""

import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from scipy.interpolate import RegularGridInterpolator
from scipy.spatial import cKDTree
from PIL import Image

import hill
import kits as K
import land as L
import merge as M
import place
import south
import town
from native import Light, Room, flame, pane

DRAFT = "--draft" in sys.argv
PART = [int(v) for v in sys.argv[sys.argv.index("--part") + 1 :][:4]] if "--part" in sys.argv else None
PACK = Path("tools/cache/pack")
PACK.mkdir(parents=True, exist_ok=True)
Path("world/far").mkdir(parents=True, exist_ok=True)
SUNS = [L.sun_at(a) for a in L.SUNS]
SIDES = [s[[0, 2]] / np.hypot(s[0], s[2]) for s in SUNS]
LIT = 128 if DRAFT else 512  # light texels along a chunk
WALL = (6, 3, 1.5) if DRAFT else (14, 4, 1.5)  # and to a metre of wall, at each level of detail
FINE = {} if DRAFT else {("smithy", 0): 24}  # more for what is full of small things
if not DRAFT:
    # Less for the great plain faces of the walled town.
    FINE |= {(k, 0): 8 for k in ("wall_a", "wall_b", "wall_door", "wall_tower", "wall_turret", "gatehouse", "keep_gate", "church_block", "great_tower", "great_hall", "keep_stable", "chapel")}
    FINE |= {(m[0], 0): 11 for m in hill.MARKET}
C = L.CHUNK
CHUNKS = [(x, z) for z in range(*L.CZ) for x in range(*L.CX)]
DOING = [(x, z) for x, z in CHUNKS if PART is None or (PART[0] <= x <= PART[2] and PART[1] <= z <= PART[3])]

BIG = ("fir_a", "fir_b", "pine_a", "pine_b")
OLD = ("fir_old",)  # from afar it is a taller fir_a
BROAD = tuple(v["kit"] for v in json.loads(Path("source/trees_far_broad.json").read_text())["rows"])
TALL = BIG + BROAD + OLD + ("thicket", "snag_a", "sapling_a", "sapling_b")
BULKY = ("boulder_a", "boulder_b", "boulder_c", "log_a", "log_b", "stump")
SHRUBS = ("hedge", "bush_b")
SMALL = ("rock_a", "rock_b", "stones", "branches", "roots", "fern_a", "fern_b", "bush_a", "grass_a", "grass_b", "turf", "clover", "meadow", "flowers_a", "flowers_b", "wheat", "nettles", "reeds", "cabbage", "herbs")
SHADELESS = ("grass_a", "grass_b", "turf", "clover", "bush_a", "stones", "meadow", "flowers_a", "flowers_b", "nettles", "reeds", "cabbage", "herbs")
# Town things that repeat so often that they are drawn as instances. The rest are joined together.
FENCES = ("fence_rail", "fence_rail_b", "fence_wattle", "fence_pale", "fence_post", "gate_field", "gate_open", "wall_dry", "bed_a", "bed_b")

# Fences that can be shot and struck through: their rails and posts, as (middle, size). People still cannot walk through.
def bars(half, rails, posts, tall):
    return [((0, y, 0), (2 * half, 2 * r, 2 * r)) for y, r in rails] + [((x, tall / 2, 0), (0.17, tall, 0.17)) for x in posts]


FORGE = (-2.55, 0.86, -0.35)  # the middle of the coals, seen from the smithy
OPEN = {
    "fence_rail": bars(1.5, ((0.30, 0.062), (0.70, 0.066), (1.10, 0.070)), (-1.5, 0.0), 1.25),
    "fence_rail_b": bars(1.5, ((0.30, 0.062), (1.10, 0.070)), (-1.5, 0.0), 1.25),
    "ring_rail": bars(1.0, ((0.45, 0.047), (0.92, 0.056)), (-1.0,), 1.02),
}


def block(middle, size):
    """The twelve triangles of a box."""
    p = np.array([[x, y, z] for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]) * size + middle
    q = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return p[[i for a, b, c, d in q for i in (a, b, c, a, c, d)]]


t0 = time.time()
say = lambda *a: print("%5.0f s" % (time.time() - t0), *a, flush=True)
kits = K.everything()


def turf():
    """A piece of short grass more than a metre wide, made of the small tufts."""
    rng = np.random.default_rng(8)
    spots = [(0.0, 0.0)] + [(r * np.cos(a), r * np.sin(a)) for r, a in ((0.24 + 0.46 * ((i * 0.618) % 1), i * 2.39996) for i in range(9))]
    turns = [(rng.uniform(0, 6.28), rng.uniform(0.75, 1.15), rng.random()) for _ in spots]
    out = {}
    for level, of in (("LOD0", "LOD1"), ("LOD1", "LOD2")):
        p = kits["grass_b"][of][0]
        got = []
        for (x, z), (a, s, phase) in zip(spots, turns):
            c, d = np.cos(a), np.sin(a)
            m = np.float32([[c, 0, d], [0, 1, 0], [-d, 0, c]])
            colour = p["color"].copy()
            colour[:, 2] = (colour[:, 2] + phase) % 1
            got.append((p["pos"] @ m.T * np.float32((s * 1.5, s * 0.9, s * 1.5)) + np.float32((x, 0, z)), p["normal"] @ m.T, p["uv"], colour, p["index"]))
        n = len(p["pos"])
        out[level] = [dict(material="plants", pos=np.concatenate([g[0] for g in got]), normal=np.concatenate([g[1] for g in got]), uv=np.concatenate([g[2] for g in got]), color=np.concatenate([g[3] for g in got]), index=np.concatenate([g[4] + i * n for i, g in enumerate(got)]))]
    return out


kits["turf"] = turf()
everything = place.remembered()
where = {k: v for k, v in everything.items() if k in kits}
JOINED = tuple(k for k in where if k not in FENCES and all(p["material"] in M.LAYERS for p in kits[k]["LOD0"]))
say("placed", sum(len(v) for v in where.values()), "missing:", [k for k in everything if k not in kits])


def matrices(r):
    """3x4 row-major transforms from rows of x, y, z, yaw, scale, lean x, lean z, phase, stretch."""
    n = np.c_[-r[:, 5], np.ones(len(r)), -r[:, 6]]
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    f = np.c_[np.sin(r[:, 3]), np.zeros(len(r)), np.cos(r[:, 3])]
    x = np.cross(n, f)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    z = np.cross(x, n)
    m = np.zeros((len(r), 3, 4), np.float32)
    s = r[:, 4:5]
    m[:, :, 0], m[:, :, 1], m[:, :, 2], m[:, :, 3] = x * s * r[:, 8:9], n * s, z * s, r[:, :3]
    return m


def houses(name, r):
    """Some of the same house stand the other way round, some have clay where others have lime."""
    m = matrices(r)
    swap = np.zeros(len(r), bool)
    if name.startswith(("cottage", "farmhouse", "barn", "shed", "coop")):
        flip = (r[:, 7] * 7.13) % 1 < 0.5
        m[flip, :, 0] *= -1
    if name.startswith("cottage"):
        swap = (r[:, 7] * 3.77) % 1 < 0.45
    return m, ((r[:, 7] * 11.9) % 1 - 0.5) * 0.24, swap


# --- light ---------------------------------------------------------------------------------

light = Light()
ax, az, h = L.core()
qx, qz = np.meshgrid(ax, az)
v = np.dstack([qx, h, qz]).astype(np.float32)[::2, ::2]
quads = lambda v: np.stack([v[:-1, :-1], v[1:, :-1], v[:-1, 1:], v[:-1, 1:], v[1:, :-1], v[1:, 1:]], 2).reshape(-1, 3, 3)
light.land(quads(v))
fa, fh = L.far()
qx, qz = np.meshgrid(fa, fa)
near_us = (qx > L.X0 - 20) & (qx < L.X1 + 20) & (qz > L.Z0 - 20) & (qz < L.Z1 + 20)
light.land(quads(np.dstack([qx, fh - 25 * near_us, qz]).astype(np.float32)))
alphas = {}


def alpha(material):
    if material not in alphas:
        f = Path(f"art/{material}_albedo.png")
        im = Image.open(f) if f.exists() else None
        alphas[material] = np.asarray(im.getchannel("A").resize((1024, 1024), Image.BOX)) if im and im.mode == "RGBA" else None
    return alphas[material]


# The stone of the smith's grindstone is a kit of its own, so that it can be turned one day. It hangs in its frame.
wheel = where["smithy"][:1].copy()
wheel[0, :3] = houses("smithy", where["smithy"])[0][0] @ np.float32([2.95, 0.72, 2.60, 1])
where["grindwheel"] = wheel
JOINED += ("grindwheel",)
# Nothing grows through a barrel.
GROWS = [k for k in ("grass_a", "grass_b", "turf", "meadow", "flowers_a", "flowers_b", "clover", "nettles", "bush_a", "fern_a", "fern_b", "herbs") if k in where]
feet = {k: cKDTree(where[k][:, [0, 2]]) for k in GROWS}
gone = {k: set() for k in GROWS}
for name in JOINED:
    low = np.concatenate([p["pos"][p["pos"][:, 1] < 0.5] for p in kits[name]["LOD0"]])
    if not len(low) or np.ptp(low[:, 0]) > 5 or np.ptp(low[:, 2]) > 5 or name.startswith(("stall", "table", "bench", "hayrack")):
        continue
    lo, hi = low.min(0), low.max(0)
    lo, hi = lo * 0.92, hi * 0.92
    for m in houses(name, where[name])[0]:
        for k in GROWS:
            i = np.array(feet[k].query_ball_point(m[[0, 2], 3], np.hypot(*np.maximum(-lo, hi)[[0, 2]])), int)
            if len(i):
                at_ = (where[k][i][:, :3] - m[:, 3]) @ m[:, :3]
                gone[k].update(i[(at_[:, 0] > lo[0]) & (at_[:, 0] < hi[0]) & (at_[:, 2] > lo[2]) & (at_[:, 2] < hi[2])].tolist())
for k in GROWS:
    where[k] = np.delete(where[k], sorted(gone[k]), 0)
say("cleared", sum(len(v) for v in gone.values()), "plants from under things")
for name, r in where.items():
    if name in SHADELESS:
        continue
    level = kits[name]["LOD0"] if name in JOINED else kits[name].get("LOD1", kits[name]["LOD0"])
    m = light.model([(p["pos"][p["index"]], p["uv"][p["index"]], alpha(p["material"])) for p in level])
    light.place(m, houses(name, r)[0] if name in JOINED else matrices(r))
light.ready()
say("light scene")

# The sky over the whole land on a grid of a metre, and the sun on it, kept between runs.
dx, dz = np.arange(L.X0 + 0.5, L.X1, 1.0), np.arange(L.Z0 + 0.5, L.Z1, 1.0)
DX, DZ = np.meshgrid(dx, dz)
DY = L.ground(DX, DZ)
kept = Path("tools/cache/light.npz")
if PART and kept.exists() and "suns" in np.load(kept):
    # The land may have grown southwards since.
    sky, coarse, coarse_lamps = (np.concatenate([v[: len(DX)], np.zeros((max(0, len(DX) - len(v)), *v.shape[1:]), np.float32)]) for v in (np.load(kept)[k] for k in ("sky", "suns", "lamps")))
else:
    sky, coarse, coarse_lamps = np.zeros(DX.shape, np.float32), np.zeros((*DX.shape, 5), np.float32), np.zeros(DX.shape, np.float32)
for cx, cz in DOING:
    s = np.s_[(cz - L.CZ[0]) * C : (cz - L.CZ[0] + 1) * C, (cx - L.CX[0]) * C : (cx - L.CX[0] + 1) * C]
    # Some always filters down.
    sky[s] = 0.20 + 0.80 * light.sky(np.dstack([DX[s], DY[s], DZ[s]]).reshape(-1, 3), 24 if DRAFT else 72, reach=45).reshape(C, C)
say("sky on the ground", round(float(sky.mean()), 3))


def spots(cx, cz, n, up=0.0):
    """The middle of every texel of a map of a chunk's land."""
    a = (np.arange(n) + 0.5) * C / n
    x, z = np.meshgrid(cx * C + a, cz * C + a)
    return np.dstack([x, L.ground(x, z) + up, z]).astype(np.float32).reshape(-1, 3)


def square(cx, cz):
    return np.s_[(cz - L.CZ[0]) * C : (cz - L.CZ[0] + 1) * C, (cx - L.CX[0]) * C : (cx - L.CX[0] + 1) * C]


def sun_on(cx, cz, which):
    """One of the suns on a chunk's land. Low suns cast softer shadows, which need no more than half as fine a map."""
    n = LIT if which < 3 else LIT // 2
    out = light.sun(spots(cx, cz, n), SUNS[which], 6 if DRAFT else 14).reshape(n, n)
    coarse[square(cx, cz)][..., which] = cv2.resize(out, (C, C), interpolation=cv2.INTER_AREA)
    return out


def sky_at(x, z):
    i = (np.asarray(z) - L.Z0).astype(int).clip(0, sky.shape[0] - 1)
    j = (np.asarray(x) - L.X0).astype(int).clip(0, sky.shape[1] - 1)
    return sky[i, j]


# How finely each of the suns is kept for a plant or a tree, and the light of lamps.
STEPS = (4, 4, 4, 3, 3, 7)


def packed(suns, lamps, seed):
    """What reaches four places of each instance as four numbers. The game keeps those as half floats, which hold every whole
    number from -2048 to 2048: room for all of STEPS. Rounding goes up or down by chance, so the four together say more."""
    chance = np.random.default_rng(seed).random(suns[0].shape)
    out, k = np.zeros(suns[0].shape, np.float32), 1
    for v, n in zip((*suns, lamps), STEPS):
        out += k * np.minimum(np.floor(np.clip(v, 0, 1) * (n - 1) + 0.15 + 0.7 * chance), n - 1)
        k *= n
    return out - 2048


def lamps_at(p):
    """The light of lamps on something that has no one side: the most of what falls on it from above and from about."""
    near_ = np.zeros(len(p), bool)
    tree = cKDTree(LAMPS[:, [1, 3]])
    near_ = tree.query(p[:, [0, 2]])[0] < REACH
    out = np.zeros(len(p), np.float32)
    if near_.any():
        q = p[near_]
        for n in ((0, 1, 0), (0.94, 0.34, 0), (-0.94, 0.34, 0), (0, 0.34, 0.94), (0, 0.34, -0.94)):
            out[near_] = np.maximum(out[near_], light.lamps(q, np.tile(np.float32(n), (len(q), 1)), LAMPS, 6, REACH))
    return np.sqrt(out / 2).clip(0, 1)


def instances(name, r):
    """The MultiMesh buffer: transform, colour (1, 1, phase, sky), custom (sun and lamps at four places)."""
    n = len(r)
    m = matrices(r).reshape(n, 12)
    out = np.zeros((n, 20), np.float32)
    out[:, :12] = m
    out[:, 12] = out[:, 13] = 1
    out[:, 14] = r[:, 7]
    lod = kits[name]["LOD0"]
    top = max(p["pos"][:, 1].max() for p in lod) * r[:, 4]
    if name in TALL:
        around = [sky_at(r[:, 0] + dx, r[:, 2] + dz) for dx, dz in ((1.3, 0), (-1.3, 0), (0, 1.3), (0, -1.3))]
        out[:, 15] = np.mean(around, 0)
        # The sun at four heights, just outside the crown on its side.
        wide = np.max([np.abs(p["pos"][:, [0, 2]]).max() for p in lod]) * r[:, 4] * 0.72
        lit, by_lamps = np.zeros((5, n, 4), np.float32), np.zeros((n, 4), np.float32)
        for i, f in enumerate((0.06, 0.34, 0.62, 0.92)):
            reach = wide * (1.05 - f) / 0.95
            for k, (sun, side) in enumerate(zip(SUNS, SIDES)):
                p = np.c_[r[:, 0] + side[0] * reach, r[:, 1] + top * f, r[:, 2] + side[1] * reach]
                lit[k, :, i] = light.sun(p, sun, 24, 0.02, 0.0)
            by_lamps[:, i] = lamps_at(np.c_[r[:, 0], r[:, 1] + top * f, r[:, 2]].astype(np.float32))
        out[:, 16:] = packed(lit, by_lamps, len(r))
        return out
    # The sky is measured over the top of it, or a rock would stand in its own shade.
    out[:, 15] = 0.20 + 0.80 * light.sky(np.c_[r[:, 0], r[:, 1] + top + 0.05, r[:, 2]], 32, 0.0, 45)
    if name in SMALL and name not in ("rock_a", "roots", "branches"):
        p = np.c_[r[:, 0], r[:, 1] + 0.3 * r[:, 4], r[:, 2]]
        four = lambda v: np.repeat(v[:, None], 4, 1)
        out[:, 16:] = packed([four(light.sun(p, sun, 8, 0.03, 0.0)) for sun in SUNS], four(lamps_at(p.astype(np.float32))), len(r))
        return out
    # At its four corners.
    e = np.max([np.abs(p["pos"][:, [0, 2]]).max(0) for p in lod], 0) * (0.8 if name in FENCES else 0.55)
    lit, by_lamps = np.zeros((5, n, 4), np.float32), np.zeros((n, 4), np.float32)
    for i, (sx, sz) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        w = m.reshape(n, 3, 4)
        corner = w[:, :, 3] + w[:, :, 0] * sx * e[0] + w[:, :, 2] * sz * e[1]
        corner[:, 1] = np.maximum(corner[:, 1], L.ground(corner[:, 0], corner[:, 2])) + top * (0.7 if name in FENCES else 0.9) + 0.05
        for k, (sun, side) in enumerate(zip(SUNS, SIDES)):
            p = corner + np.float32((side[0] * 0.25, 0, side[1] * 0.25)) * (name in FENCES)
            lit[k, :, i] = light.sun(p, sun, 16, 0.02, 0.0)
        by_lamps[:, i] = lamps_at(corner.astype(np.float32))
    out[:, 16:] = packed(lit, by_lamps, n)
    if name in FENCES:
        # The town's models keep their glow in the last colour, so the sky goes in the first.
        out[:, 12], out[:, 13], out[:, 14], out[:, 15] = out[:, 15], 1, 0.9 + 0.2 * r[:, 7], 1
    return out


STAND = {k: houses(k, r) for k, r in where.items() if k in JOINED}


def town_lamps():
    """Every lit window and lantern, for the tracer. They are what the night has instead of the sun."""
    out = []
    for name, (m, *_) in STAND.items():
        found = []
        for p in kits[name]["LOD0"]:
            if p["material"] != "painted":
                continue
            uv = p["uv"][p["index"]].mean(1) % 1
            which = (p["color"][p["index"]][:, :, 3].min(1) > 0.25) & (uv[:, 1] < 0.25)
            found += M.windows(p["pos"], p["index"], which, (2.4, 0, 0))
        if name == "lantern":
            found = [flame((0.40, 2.0, 0), 0.17, (1.5, 0, 0))]
        if name == "wall_lantern":
            found = [flame((0, 2.15, 0.40), 0.17, (1.5, 0, 0))]
        if name == "campfire":
            found = [flame((0, 0.42, 0), 0.24, (4.5, 0, 0))]
        for one in np.array(found, np.float32).reshape(-1, 16):
            for at in m:
                got = one.copy()
                got[1:4] = at[:, :3] @ one[1:4] + at[:, 3]
                if one[0]:
                    got[4:7], got[7:10] = at[:, :3] @ one[4:7], at[:, :3] @ one[7:10]
                    if np.linalg.det(at[:, :3]) < 0:
                        got[4:7] *= -1
                out.append(got)
    return np.array(out, np.float32)


REACH = 15.0
LAMPS = town_lamps()
say(len(LAMPS), "windows and lanterns alight at night")
todo = np.zeros((L.CZ[1] - L.CZ[0], L.CX[1] - L.CX[0]), bool)
for cx, cz in DOING:
    todo[cz - L.CZ[0], cx - L.CX[0]] = True
buffers = {}
for name, r in where.items():
    if name in JOINED:
        continue
    r = r[(r[:, 0] >= L.X0) & (r[:, 0] < L.X1) & (r[:, 2] >= L.Z0) & (r[:, 2] < L.Z1)]
    if name not in BIG + BROAD + OLD:
        r = r[todo[((r[:, 2] - L.Z0) // C).astype(int), ((r[:, 0] - L.X0) // C).astype(int)]]
    if len(r):
        buffers[name] = instances(name, r)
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


def cells(buffer, x0, z0, size, span, deep=None):
    """Split instances into squares."""
    i = ((buffer[:, 3] - x0) / size).astype(int).clip(0, span - 1)
    j = ((buffer[:, 11] - z0) / size).astype(int).clip(0, (deep or span) - 1)
    for b in range(deep or span):
        for a in range(span):
            k = (i == a) & (j == b)
            if k.any():
                yield a, b, buffer[k]


def inside(b, x0, z0, size=C):
    return (b[:, 3] >= x0) & (b[:, 3] < x0 + size) & (b[:, 11] >= z0) & (b[:, 11] < z0 + size)


# Fires that light what is round them: where, how wide and how strong. They are baked for the squares near them, into
# the blue of the light maps as the root of a quarter of the light.
pit = STAND["smithy"][0][0] @ np.float32([*FORGE, 1])
FIRES = [(pit[:3] + np.float32([0, 0.10, 0]), 0.22, 1.7)]
rooms = {}


def glow_near(x0, z0, size):
    """A function that says how much firelight falls on spots in a square, or None if no fire is near it."""
    for i, (at, wide, strong) in enumerate(FIRES):
        if not (x0 - 7 < at[0] < x0 + size + 7 and z0 - 7 < at[2] < z0 + size + 7):
            continue
        if i not in rooms:
            tris = []
            for name, (m, *_) in STAND.items():
                for j in np.flatnonzero(np.hypot(m[:, 0, 3] - at[0], m[:, 2, 3] - at[2]) < 14):
                    tris += [(p["pos"][p["index"]].reshape(-1, 3) @ m[j][:, :3].T + m[j][:, 3]).reshape(-1, 3, 3) for p in kits[name]["LOD0"]]
            g = np.arange(-14, 14.1, 1.0)
            X, Z = np.meshgrid(at[0] + g, at[2] + g)
            P = np.dstack([X, L.ground(X, Z), Z])
            a, b, c, d = P[:-1, :-1].reshape(-1, 3), P[:-1, 1:].reshape(-1, 3), P[1:, :-1].reshape(-1, 3), P[1:, 1:].reshape(-1, 3)
            tris += [np.stack([a, c, b], 1), np.stack([b, c, d], 1)]
            rooms[i] = np.concatenate(tris).astype(np.float32)
        room = Room(rooms[i], np.full((len(rooms[i]), 3), 0.28))

        def glow(p, n, at=at, wide=wide, strong=strong):
            out = np.zeros(len(p), np.float32)
            k = np.linalg.norm(p - at, axis=1) < 13
            if k.any():
                out[k] = room.light(p[k], n[k], [flame(at, wide, (strong,) * 3)], 24 if DRAFT else 128, 2)[:, 0]
            return np.sqrt(out / 4).clip(0, 1)

        return glow
    return None


def lamps_near(x0, z0, size, samples):
    """A function that says how much light windows and lanterns throw on spots in a square, or None if there are none."""
    k = (LAMPS[:, 1] > x0 - REACH) & (LAMPS[:, 1] < x0 + size + REACH) & (LAMPS[:, 3] > z0 - REACH) & (LAMPS[:, 3] < z0 + size + REACH)
    if k.any():
        return lambda p, n: np.sqrt(light.lamps(p, n, LAMPS[k], samples, REACH) / 2).clip(0, 1)
    return None


def underfoot(x0, z0):
    """The dimness of the ground close to and under things, without which they seem to float."""
    out = np.ones((LIT, LIT), np.float32)
    touched = np.zeros((LIT, LIT), np.uint8)
    for name, (m, *_) in STAND.items():
        k = (m[:, 0, 3] > x0 - 14) & (m[:, 0, 3] < x0 + C + 14) & (m[:, 2, 3] > z0 - 14) & (m[:, 2, 3] < z0 + C + 14)
        if k.any():
            v = np.concatenate([p["pos"][p["pos"][:, 1] < 1.3] for p in kits[name]["LOD0"]])
            for one in m[k]:
                p = ((v @ one[[0, 2], :3].T + one[[0, 2], 3] - (x0, z0)) * LIT / C).astype(int)
                p = p[((p >= 0) & (p < LIT)).all(1)]
                touched[p[:, 1], p[:, 0]] = 1
    if not touched.any():
        return out
    j, i = np.nonzero(cv2.dilate(touched, np.ones((13, 13), np.uint8)))
    x, z = x0 + (i + 0.5) * C / LIT, z0 + (j + 0.5) * C / LIT
    p = np.c_[x, L.ground(x, z) + 0.03, z].astype(np.float32)
    out[j, i] = light.facing(p, np.tile(np.float32([0, 1, 0]), (len(p), 1)), 16 if DRAFT else 48, 2.5)
    return cv2.GaussianBlur(out, (0, 0), 0.8)


def built(x0, z0, size, level):
    """The town's things in a square, joined and lit, or None."""
    items = []
    for name, (m, tone, swap) in STAND.items():
        k = (m[:, 0, 3] >= x0) & (m[:, 0, 3] < x0 + size) & (m[:, 2, 3] >= z0) & (m[:, 2, 3] < z0 + size)
        parts = kits[name].get(f"LOD{level}") or (kits[name].get("LOD0") if level == 1 else None)
        if not k.any() or not parts:
            continue
        model, sheet = M.unwrap(name, f"LOD{level}", parts, FINE.get((name, level), WALL[level]))
        items += [(model, sheet, m[i], tone[i], swap[i]) for i in np.flatnonzero(k)]
    if not items:
        return None
    mesh, sheet = M.join(items)
    lit = M.bake(
        light, mesh, sheet, SUNS, ((4, 12) if DRAFT else (12, 56)) if level < 2 else (4, 16), (0.02, 0.12, 0.35)[level],
        glow_near(x0, z0, size) if level == 0 else None, lamps_near(x0, z0, size, 4 if DRAFT or level else 14), 0.09 if level == 0 else 0,
    )
    return mesh, sheet, lit


def write_built(f, key, x0, z0, size, level, ox, oz):
    got = built(x0, z0, size, level)
    if not got:
        return 0
    mesh, (w, h), lit = got
    f.add(f"{key}|tangent", M.tangents(mesh["pos"], mesh["normal"], mesh["uv"], mesh["index"]))
    f.add(f"{key}|pos", (mesh["pos"] - (ox, 0, oz)).astype(np.float32))
    f.add(f"{key}|normal", mesh["normal"].astype(np.float32))
    f.add(f"{key}|uv", mesh["uv"].astype(np.float32))
    f.add(f"{key}|uv2", (mesh["flat"] / (w, h)).astype(np.float32))
    f.add(f"{key}|color", mesh["color"].astype(np.float32))
    # Godot's front faces are clockwise.
    f.add(f"{key}|index", mesh["index"][:, ::-1].astype(np.int32).ravel())
    f.add(f"{key}|light", lit[0])
    f.add(f"{key}|light2", lit[1])
    return len(mesh["index"])


ROCK = L.LAYERS.index("rock")
gx, gz = np.meshgrid(np.arange(L.X0 + 0.25, L.X1, 0.5), np.arange(L.Z0 + 0.25, L.Z1, 0.5))
kept_w = Path("tools/cache/weights.npy")
key_w = PACK / "weights.key"
now = place.key()
if kept_w.exists() and key_w.exists() and key_w.read_text() == now:
    weights = np.load(kept_w).astype(np.float32) / 255
else:
    weights = L.layers(gx, gz).astype(np.float32)
    np.save(kept_w, (weights * 255 + 0.5).astype(np.uint8))
    key_w.write_text(now)
say("ground layers")
solid = count = 0
for cx, cz in DOING:
    x0, z0 = cx * C, cz * C
    f = File(f"near_{cx}_{cz}")
    bank, along = L.near_stream(*np.meshgrid(x0 + np.arange(0, C + 1, 4.0), z0 + np.arange(0, C + 1, 4.0)))
    fine = bool((bank - L.width(along) < 6).any())
    fine |= x0 - 12 < town.POND[0] < x0 + C + 12 and z0 - 12 < town.POND[1] < z0 + C + 12
    fine |= bool((np.abs(south.at("lake", *np.meshgrid(x0 + np.arange(0, C + 1, 4.0), z0 + np.arange(0, C + 1, 4.0)))) < 7).any())
    n, grid = (128, 0.5) if fine else (64, 1.0)
    for key, arr in zip(("pos", "normal", "index"), patch(x0, z0, n, grid, 0.5, 2 if fine else 1)):
        f.add(key, arr)
    g = np.arange(n + 1) * grid
    f.add("heights", L.ground(*np.meshgrid(x0 + g, z0 + g)).astype(np.float32))
    i, j = (cz - L.CZ[0]) * C, (cx - L.CX[0]) * C
    around = cv2.copyMakeBorder(sky, 1, 1, 1, 1, cv2.BORDER_REPLICATE)[i : i + C + 2, j : j + C + 2]
    k = LIT // C
    fine_sky = cv2.resize(around, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)[k:-k, k:-k].clip(0, 1)
    fine_sky = fine_sky * underfoot(x0, z0)
    whole = lambda *a: (np.dstack(a).clip(0, 1) * 255 + 0.5).astype(np.uint8)
    f.add("light", whole(*[sun_on(cx, cz, k) for k in range(3)], fine_sky))
    # The low suns, and what burns: half as fine, unless there is something to see.
    low = [sun_on(cx, cz, k) for k in (3, 4)]
    fires, lamps = glow_near(x0, z0, C), lamps_near(x0, z0, C, 4 if DRAFT else 14)
    if fires or lamps:
        p = spots(cx, cz, LIT)
        # Lamps are low, and the land that the light meets is coarser than the ground: nothing may lie under it.
        p[:, 1] = np.maximum(p[:, 1], RegularGridInterpolator((az[::2], ax[::2]), h[::2, ::2], bounds_error=False, fill_value=-1e3)(p[:, [2, 0]])) + 0.02
        n_ = np.tile(np.float32([0, 1, 0]), (len(p), 1))
        burn = [one(p, n_).reshape(LIT, LIT) if one else np.zeros((LIT, LIT), np.float32) for one in (fires, lamps)]
        coarse_lamps[square(cx, cz)] = cv2.resize(burn[1], (C, C), interpolation=cv2.INTER_AREA)
        low = [cv2.resize(one, (LIT, LIT), interpolation=cv2.INTER_LINEAR) for one in low] + burn
    else:
        low += [low[0] * 0, low[0] * 0]
    f.add("light2", whole(*low))
    w = weights[i * 2 : i * 2 + 128, j * 2 : j * 2 + 128]
    across = 128
    spread = np.meshgrid(x0 + np.arange(0, C + 1, 2.0), z0 + np.arange(0, C + 1, 2.0))
    if (np.minimum.reduce([town.at("street", *spread), south.at("road", *spread), hill.at("street", *spread), hill.at("square", *spread)]) < 1).any():
        # Wheel ruts are narrow.
        across = 256
        w = L.layers(*np.meshgrid(x0 + (np.arange(256) + 0.5) / 4, z0 + (np.arange(256) + 0.5) / 4)).astype(np.float32)
    w = np.delete(w, ROCK, -1)
    w = w / np.maximum(w.sum(-1, keepdims=True), 0.05)
    names = [k for k in range(len(L.LAYERS)) if k != ROCK]
    # The commonest is what is left over, and up to eight more are painted on it.
    order = sorted(range(len(names)), key=lambda k: -(w[..., k] ** 2).sum())
    seen = [k for k in order[1:] if w[..., k].max() > 0.06]
    if len(seen) > 8:
        # Those that are never the most of what is there go first.
        seen = sorted(seen, key=lambda k: -(w[..., k] > 0.35).sum())[:8]
    order = order[:1] + seen
    w = w[..., order]
    w /= np.maximum(w.sum(-1, keepdims=True), 0.05)
    paint = (w[..., 1:] * 255 + 0.5).clip(0, 255).astype(np.uint8)
    paint = np.dstack([paint, np.zeros((across, across, 8), np.uint8)])
    f.add("layers", paint[..., :4])
    if len(order) > 5:
        f.add("layers2", paint[..., 4:8])
    tris, fill = [], []
    for name, m in [(k, b[:, :12].reshape(-1, 3, 4)) for k, b in buffers.items()] + [(k, v[0]) for k, v in STAND.items()]:
        if "COL" not in kits[name]:
            continue
        m = m[(m[:, 0, 3] >= x0) & (m[:, 0, 3] < x0 + C) & (m[:, 2, 3] >= z0) & (m[:, 2, 3] < z0 + C)].astype(float)
        for p in kits[name]["COL"] if len(m) else ():
            t = p["pos"][p["index"]].reshape(-1, 3)
            laid = lambda t: (np.einsum("nij,kj->nki", m[:, :, :3], t) + m[:, None, :, 3] - (x0, 0, z0)).reshape(-1, 3)
            if name in OPEN:
                fill.append(laid(t))
                t = np.concatenate([block(*b) for b in OPEN[name]])
            tris.append(laid(t))
    for name, b in buffers.items():
        b = b[inside(b, x0, z0)].copy()
        if not len(b):
            continue
        b[:, 3] -= x0
        b[:, 11] -= z0
        for i, j, c in cells(b, 0, 0, 16, 4):
            f.add(f"{'small' if name in SMALL else 'large'}|{name}|{i}|{j}", c)
    for i in (0, 1):
        for j in (0, 1):
            count += write_built(f, f"town|{i}|{j}", x0 + 32 * i, z0 + 32 * j, 32, 0, x0, z0)
    if tris:
        f.add("solid", np.concatenate(tris).astype(np.float32))
        solid += sum(len(t) for t in tris) // 3
    if fill:
        f.add("fill", np.concatenate(fill).astype(np.float32))
    f.save(x=cx, z=cz, cells=n, grid=grid, kinds=[names[k] for k in order])

    f = File(f"mid_{cx}_{cz}")
    for key, arr in zip(("pos", "normal", "index"), patch(x0, z0, 16, 4.0, 1.6)):
        f.add(key, arr)
    for name, b in buffers.items():
        b = b[inside(b, x0, z0)].copy()
        if len(b) and name not in SMALL and "LOD2" in kits[name]:
            b[:, 3] -= x0
            b[:, 11] -= z0
            f.add(f"large|{name}", b)
    for i in (0, 1):
        for j in (0, 1):
            write_built(f, f"town|{i}|{j}", x0 + 32 * i, z0 + 32 * j, 32, 1, x0, z0)
    f.save(x=cx, z=cz)
np.savez(kept, sky=sky, suns=coarse, lamps=coarse_lamps)
say("chunks,", solid, "solid triangles,", count, "in the town")

# The town's repeated things, as single models.
f = File("fences")
for name in FENCES:
    for level in ("LOD0", "LOD1", "LOD2"):
        if level in kits.get(name, {}):
            pos, normal, uv, color, index = M.whole(kits[name][level])
            for key, arr in (("pos", pos), ("normal", normal), ("uv", uv), ("color", color), ("tangent", M.tangents(pos, normal, uv, index))):
                f.add(f"{name}|{level}|{key}", arr.astype(np.float32))
            f.add(f"{name}|{level}|index", index[:, ::-1].astype(np.int32).ravel())
for level in ("LOD0", "LOD1"):
    p = kits["turf"][level][0]
    for key in ("pos", "normal", "uv", "color"):
        f.add(f"turf|{level}|{key}", p[key].astype(np.float32))
    f.add(f"turf|{level}|index", p["index"][:, ::-1].astype(np.int32).ravel())
# The mill's wheel turns, so it is lit by what reaches it on the whole.
for level in ("LOD0", "LOD1"):
    pos, normal, uv, color, index = M.whole(kits["wheel"][level])
    for key, arr in (("pos", pos), ("normal", normal), ("uv", uv), ("color", color), ("tangent", M.tangents(pos, normal, uv, index))):
        f.add(f"wheel|{level}|{key}", arr.astype(np.float32))
    f.add(f"wheel|{level}|index", index[:, ::-1].astype(np.int32).ravel())
f.save(fences=[k for k in FENCES if k in kits])

# --- far away ------------------------------------------------------------------------------

f = File("far")
views = {k: json.loads(Path(f"source/{v}.json").read_text())["rows"] for k, v in (("trees", "trees_far"), ("broad", "trees_far_broad"))}


def pictured(b, kind, group="trees"):
    """Far trees are all one mesh, so the colour says which row of the atlas each is and how tall."""
    b = b.copy()
    b[:, 12] = (np.asarray(kind) + 0.5) / 8
    b[:, 13] = np.array([v["height_m"] for v in views[group]])[kind] / 32
    return b


pictures = {}
for group, names in (("trees", BIG), ("broad", BROAD)):
    got = [pictured(buffers[name], np.full(len(buffers[name]), i), group) for i, name in enumerate(names) if name in buffers]
    if group == "trees" and "fir_old" in buffers:
        old = pictured(buffers["fir_old"], np.zeros(len(buffers["fir_old"]), int))
        old[:, 13] = 31.6 / 32
        got.append(old)
    pictures[group] = np.concatenate(got) if got else np.zeros((0, 20), np.float32)
for cx, cz in CHUNKS:
    for key, arr in zip(("pos", "normal", "index"), patch(cx * C, cz * C, 8, 8.0, 3.0)):
        f.add(f"tile|{cx}|{cz}|{key}", arr)
    for group, b in pictures.items():
        b = b[inside(b, cx * C, cz * C)].copy()
        b[:, 3] -= cx * C
        b[:, 11] -= cz * C
        if len(b):
            f.add(f"{group}|{cx}|{cz}", b)
    write_built(f, f"town|{cx}|{cz}", cx * C, cz * C, C, 2, cx * C, cz * C)
say("tiles")

# The hills: the coarse map, thinned where it is smooth, without the part the chunks cover.
import fast_simplification
from scipy import ndimage

n = len(fa)
gx, gz = np.meshgrid(fa, fa)
i = (np.arange(n - 1)[:, None] * n + np.arange(n - 1)).ravel()
quad = np.c_[i, i + 1, i + n, i + 1, i + n + 1, i + n].reshape(-1, 3)
# Rows and columns of the grid that fall exactly on the edge of the chunks.
px, pz = gx.copy(), gz.copy()
for side in (L.X0, L.X1):
    px[:, np.abs(fa - side).argmin()] = side
for side in (L.Z0, L.Z1):
    pz[np.abs(fa - side).argmin()] = side
within = (px >= L.X0) & (px <= L.X1) & (pz >= L.Z0) & (pz <= L.Z1)
hy = np.where(L.outside(px, pz) < 420, L.height(px, pz), fh)
verts = np.c_[px.ravel(), hy.ravel(), pz.ravel()].astype(np.float32)
quad = quad[~within.ravel()[quad].all(1)]
used, quad = np.unique(quad, return_inverse=True)
verts, quad = verts[used], quad.reshape(-1, 3).astype(np.int32)
for agg in (5, 7, 9):
    if len(quad) > 34000:
        verts, quad = fast_simplification.simplify(verts, quad, target_count=30000, agg=agg)
e = verts[quad]
normal = np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0])
flip = normal[:, 1] > 0
quad[flip] = quad[flip][:, [0, 2, 1]]
e = 9.0
nh = lambda x, z: ndimage.map_coordinates(fh, [(z + L.FAR) / 12.0, (x + L.FAR) / 12.0], order=1, mode="nearest")
nrm = np.c_[nh(verts[:, 0] - e, verts[:, 2]) - nh(verts[:, 0] + e, verts[:, 2]), np.full(len(verts), 2 * e), nh(verts[:, 0], verts[:, 2] - e) - nh(verts[:, 0], verts[:, 2] + e)]
nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
f.add("hills|pos", verts.astype(np.float32))
f.add("hills|normal", nrm.astype(np.float32))
f.add("hills|index", quad.astype(np.int32).ravel())
f.add("hills|sun", np.stack([light.sun(verts + nrm * 6 + (0, 3, 0), sun, 12, 0.03, 0.0) for sun in SUNS], 1).astype(np.float32))
say("hills", len(quad), "triangles")

# Trees on the hillsides near enough to be seen as trees, in 256 m tiles.
rng = np.random.default_rng(99)
R = 900
beyond = lambda x, z: (x < L.X0 - 2) | (x > L.X1 + 2) | (z < L.Z0 - 2) | (z > L.Z1 + 2)
p = L.scatter(rng, 7.0, (-R, -R, R, R + 1586), lambda x, z: beyond(x, z) * (L.outside(x, z) < R) * (0.35 + 0.65 * L.smooth(R, 380, L.outside(x, z))), tries=130000)
d, along = L.near_stream(p[:, 0], np.clip(p[:, 1], L.Z0 - 70, L.Z1 + 70))
p = p[d > 9 + 0.05 * L.outside(0, p[:, 1])]
y = np.where(L.outside(p[:, 0], p[:, 1]) < 420, L.height(p[:, 0], p[:, 1]), nh(p[:, 0], p[:, 1]))
kind = np.where(rng.random(len(p)) < 0.4, 2, 0) + (rng.random(len(p)) < 0.45)
b = np.zeros((len(p), 20), np.float32)
s = rng.uniform(0.8, 1.2, len(p))
b[:, 0] = b[:, 5] = b[:, 10] = s
b[:, 3], b[:, 7], b[:, 11] = p[:, 0], y - 0.5, p[:, 1]
b[:, 12], b[:, 13], b[:, 14], b[:, 15] = 1, 1, rng.random(len(p)), 0.7
lit = [light.sun(np.c_[p[:, 0], y + 16, p[:, 1]], sun, 6, 0.03, 0.0)[:, None] * (0.35, 0.7, 0.95, 1.0) for sun in SUNS]
b[:, 16:] = packed(lit, lit[0] * 0, 99)
for i, j, c in cells(pictured(b, kind), -1024, -1024, 256, 8, 14):
    f.add(f"hilltrees|{i}|{j}", c)
say("hill trees", len(p))

# The stream and the pond: a net over the water with its real depth at every knot. Colour is how deep it is and how still.
def pool(name, x, y, z, u, v, out=None):
    """Keep what lies over water, and a step more so that the edge runs under the bank."""
    deep = y - L.ground(x, z.clip(L.Z0 - 7, L.Z1 + 7))
    n, m = x.shape
    i = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)).ravel()
    quad = np.c_[i, i + 1, i + m, i + 1, i + m + 1, i + m]
    k = (deep.ravel()[np.c_[i, i + 1, i + m, i + m + 1]] > 0).any(1)
    if out is not None:
        k &= ~out.ravel()[np.c_[i, i + 1, i + m, i + m + 1]].all(1)
    quad = quad[k]
    used, index = np.unique(quad, return_inverse=True)
    pick = lambda *a: np.dstack(a).reshape(-1, len(a))[used].astype(np.float32)
    f.add(f"{name}|pos", pick(x, y, z))
    f.add(f"{name}|uv", pick(u, v))
    f.add(f"{name}|deep", deep.clip(-0.5, 2).ravel()[used].astype(np.float32))
    f.add(f"{name}|index", index.astype(np.int32).ravel())
    say(name, len(quad) * 2, "triangles")


line = np.arange(L.Z0 - 60, L.Z1 + 60.1, 0.8)
flow = np.r_[0, np.cumsum(np.hypot(np.diff(line), np.diff(L.stream(line))))]
heard = np.c_[L.stream(line), L.water(line), line][::5].astype(np.float32)
f.add("water|middle", heard[south.at("lake", heard[:, 0], heard[:, 2]) > -4])
part = np.array([-1, -0.86, -0.7, -0.45, 0, 0.45, 0.7, 0.86, 1])
reach = (L.width(line) + 1.25)[:, None] * part
wide = np.ones(len(part))
# Where it runs aslant, its banks are at right angles to it.
bend = np.gradient(L.stream(line), line) * L.smooth(1050, 1084, line)
x, z = L.stream(line)[:, None] + reach / np.sqrt(1 + bend**2)[:, None], line[:, None] - reach * (bend / np.sqrt(1 + bend**2))[:, None]
pool("water", x, L.water(line)[:, None] * wide, z, reach, flow[:, None] * wide, south.at("lake", x, z) < 0.2)
cx, cz, rx, rz = town.POND
x, z = np.meshgrid(np.arange(cx - rx - 2, cx + rx + 2.1, 0.4), np.arange(cz - rz - 2, cz + rz + 2.1, 0.4))
pool("pond", x, np.full(x.shape, town.pond_level()), z, x, z)
# The fountain's basin.
x, z = hill.spot(*hill.FOUNTAIN)
ring = np.r_[[[0.0, 0.0]], [[2.35 * np.sin(np.pi / 4 * (i + 0.5)), 2.35 * np.cos(np.pi / 4 * (i + 0.5))] for i in range(8)]]
f.add("fountain|pos", np.c_[x + ring[:, 0], np.full(9, where["fountain"][0, 1] + 0.60), z + ring[:, 1]].astype(np.float32))
f.add("fountain|uv", ring.astype(np.float32))
f.add("fountain|deep", np.full(9, 0.55, np.float32))
f.add("fountain|index", np.array([[0, (i + 1) % 8 + 1, i + 1] for i in range(8)], np.int32).ravel())


def lake():
    """The lake: knots close together along the shore and far apart in the middle."""
    from scipy.spatial import Delaunay

    x, z = np.meshgrid(np.arange(-70, 185, 1.0), np.arange(785, 1025, 1.0))
    x[1::2] += 0.5
    far_in, top = south.at("lake", x, z), south.level()
    k = (far_in < 2.2) & (far_in > -7) | (far_in <= -7) & (np.round(x) % 6 == 0) & (np.round(z) % 6 == 0)
    p = np.c_[x[k], z[k]]
    tri = Delaunay(p).simplices
    deep = top - L.ground(p[:, 0], p[:, 1])
    mid = p[tri].mean(1)
    tri = tri[(deep[tri] > 0).any(1) & (south.at("lake", mid[:, 0], mid[:, 1]) < 1.6)]
    a, b, c = (p[tri[:, i]] for i in range(3))
    turn = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]) < 0
    tri[turn] = tri[turn][:, [0, 2, 1]]
    used, index = np.unique(tri, return_inverse=True)
    p, deep = p[used], deep[used]
    f.add("lake|pos", np.c_[p[:, 0], np.full(len(p), top), p[:, 1]].astype(np.float32))
    f.add("lake|uv", p.astype(np.float32))
    f.add("lake|deep", deep.clip(-0.5, 2).astype(np.float32))
    f.add("lake|index", index.astype(np.int32).ravel())
    say("lake", len(tri), "triangles")
    # How far one can wade: a wall, up to just over the water, where it reaches the chest.
    x, z = np.meshgrid(np.arange(-70, 185, 0.5), np.arange(785, 1025, 0.5))
    too = ((top - L.ground(x, z) > 1.12) & (south.at("lake", x, z) < -2)).astype(np.uint8)
    faces = []
    for line in cv2.findContours(cv2.medianBlur(too, 5), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
        if len(line) < 60:
            continue
        q = cv2.approxPolyDP(line, 0.8, True)[:, 0] * 0.5 + (-70, 785)
        for (ax_, az_), (bx, bz) in zip(q, np.roll(q, -1, 0)):
            lo, hi = top - 3.0, top + 0.34
            faces += [[(ax_, lo, az_), (bx, lo, bz), (bx, hi, bz)], [(ax_, lo, az_), (bx, hi, bz), (ax_, hi, az_)]]
    f.add("lake|wall", np.array(faces, np.float32))
    edge = south.shore()[::4]
    f.add("lake|shore", np.c_[edge[:, 0], np.full(len(edge), top), edge[:, 1]].astype(np.float32))
    say("wading stops at", len(faces) // 2, "walls")


lake()

# The land in one picture, for the distance: colour, and light.
sheet = cv2.imread("art/ground_paint.webp", cv2.IMREAD_UNCHANGED)
size = sheet.shape[1] // 4
mean = [((sheet[i // 4 * size : (i // 4 + 1) * size, i % 4 * size : (i % 4 + 1) * size, 2::-1].astype(np.float32) / 255) ** 2.2).reshape(-1, 3).mean(0) for i in range(len(L.LAYERS))]
picture = weights @ np.array(mean, np.float32)
# With the crops and long grass that stand on it.
x, z = np.meshgrid(np.arange(L.X0 + 0.25, L.X1, 0.5), np.arange(L.Z0 + 0.25, L.Z1, 0.5))
for colour, k in place.cover(x, z):
    picture = picture * (1 - k[..., None]) + np.float32(colour) * k[..., None]
Image.fromarray(((picture.clip(0, 1) ** (1 / 2.2)) * 255 + 0.5).astype(np.uint8)).save("world/far/land.png")
for name, layers in (("light", (coarse[..., 0], coarse[..., 1], coarse[..., 2], sky)), ("light2", (coarse[..., 3], coarse[..., 4], coarse_lamps))):
    sheet = (np.dstack(layers).clip(0, 1) * 255 + 0.5).astype(np.uint8)
    # Each channel on its own: what is dark in the last one must not darken the rest.
    sheet = np.dstack([cv2.resize(sheet[..., i], (1024, 2 * (L.Z1 - L.Z0)), interpolation=cv2.INTER_LINEAR) for i in range(len(layers))])
    Image.fromarray(sheet).save(f"world/far/{name}.png")
# Where smoke rises, and where old magic hangs about.
smoke, motes = [], []
for name, (m, _, _) in STAND.items():
    flues = [p["pos"][p["pos"][:, 1] > p["pos"][:, 1].max() - 0.2] for p in kits[name]["LOD0"] if p["material"] == "iron"]
    if name == "mage_house":
        flues = [np.float32([[2.7, 5.5, -0.75]])]
    if not flues or not name.startswith(("cottage", "farmhouse", "inn", "smithy", "mage", "house_", "market_", "tavern_")) or name == "market_e":
        continue
    if name.startswith("house_") and int(name[6:]) % 3:
        continue
    v = flues[0]
    tops = [v[v[:, 0] < v[:, 0].mean()].mean(0), v[v[:, 0] >= v[:, 0].mean()].mean(0)] if np.ptp(v[:, 0]) > 3 else [v.mean(0)]
    for i in range(len(m)):
        for top in tops:
            much = {"smithy": 1.0, "mage_house": 0.7, "inn": 0.8}.get(name, 0.62)
            if name.startswith("cottage") and (where[name][i, 7] * 5.31) % 1 < 0.35:
                continue  # nobody has lit the fire
            smoke.append([*(m[i, :, :3] @ top + m[i, :, 3]).tolist(), much, 0.0])
smoke += [[r[0], r[1] + 0.8, r[2], 0.42, 0.0] for r in where["campfire"][:, :3].tolist()]
rng = np.random.default_rng(4)
for name, n, wide, low, high in (("runestone", 34, 2.4, 0.3, 3.2), ("crystal", 9, 0.8, 0.2, 1.3), ("wardpost", 4, 0.35, 1.2, 2.1)):
    for r in where[name]:
        a, q = rng.uniform(0, 2 * np.pi, n), wide * np.sqrt(rng.uniform(0.1, 1, n))
        motes += np.c_[r[0] + q * np.cos(a), r[1] + rng.uniform(low, high, n), r[2] + q * np.sin(a)].round(3).tolist()
voices = [["hen", *STAND["coop"][0][i][:, 3].tolist()] for i in range(len(STAND["coop"][0]))]
voices += [["cock", -104.0, 494.0], ["cock", -160.0, 446.0], ["cock", -13.0, 324.0], ["dog", -88.0, 480.0], ["dog", -183.0, 401.0], ["dog", 66.0, 429.0], ["creak", town.MILL_WHEEL[0], town.MILL_WHEEL[1]], ["creak", town.MILL_WHEEL[0] + 1.5, town.MILL_WHEEL[1]]]
voices += [["sheep", float(x), float(z)] for x, z in ((-130, 290), (-170, 285), (90, 350), (140, 365), (70, 500), (85, 530), (-121, 447))]
voices = [[v[0], v[1], float(L.ground(v[1], v[-1])) + 1.0, v[-1]] for v in voices]
# Where people stand: x, z, which way they face, and how far the floor is above the land.
spot = lambda kit, i, a, b: (STAND[kit][0][i] @ np.float32([a, 0, b, 1]))[[0, 2]].tolist()
people = {
    "smith": [*spot("smithy", 0, -0.2, 0.80), 0.0, 0.0], "swordmaster": [town.RING[0], town.RING[1] + 0.9, np.pi, 0.0],
    "farmer": [-100.6, 470.4, 1.1, 0.0], "butcher": [*spot("stall_c", 0, 0.0, -0.27), town.BUTCHER, 0.0], "maid": [-74.2, 390.6, 0.6, 0.0],
}
rounds = town.rounds()
for kind, way in rounds.items():
    people[kind] = [way[0][0], way[0][1], 0.0, 0.0]
maid = [(-74.2, 390.6), (-73.5, 385.5), (-68.0, 383.5), (-59.0, 387.5), (-50.5, 393.0), (-49.5, 402.0), (-57.0, 412.0), (-66.5, 418.0), (-70.5, 436.0), (-71.5, 449.0)]
# Where deer can go, for every two metres: off the streets and the plots, over no fence, and not into a tree or the water.
x, z = np.meshgrid(np.arange(L.X0 + 1, L.X1, 2.0), np.arange(L.Z0 + 1, L.Z1, 2.0))
spot2 = np.c_[x.ravel(), z.ravel()]
off = lambda want, k: cKDTree(np.concatenate([where[n][:, [0, 2]] for n in where if n.startswith(want)])).query(spot2, workers=2)[0].reshape(x.shape) > k
roam = off(("fir_", "pine_", "oak", "linden", "birch", "willow", "apple", "snag", "sapling_a", "boulder", "haystack", "hayrack", "scarecrow"), 1.4)
roam &= off(("fence", "gate", "wall_dry", "hedge", "bed_", "ring_rail"), 2.4)
roam &= np.minimum.reduce([town.at(k, x, z) for k in ("street", "house", "garden", "yard", "churchyard", "green", "pond", "paddock")] + [south.at("road", x, z), south.at("lake", x, z)] + [hill.at(k, x, z) for k in ("wall", "house", "wheat", "soil")]) > 2.5
bank, along_ = L.near_stream(x, z)
roam &= (bank - L.width(along_) > 1.2) & (L.slope(x, z) < 0.7)
deer = dict(corner=[L.X0, L.Z0], wide=x.shape[1], step=2.0, parties=town.DEER + south.DEER)
f.add("roam", roam.astype(np.uint8))
# Doors that lead somewhere: the ring on them, which way they face, and where one stands who comes out.
DOORS = {"inn": ("inn", (-1.96, 1.15, 4.36), (0, 0, 1), (-1.96, 0.0, 5.15)), "herb_shop": ("mage_house", (-1.86, 1.18, 2.766), (0, 0, 1), (-2.19, 0.0, 3.6))}
# In the walled town. Until there is a room behind it such a door is locked.
DOORS |= {"hill_" + what: (kit, ring_, (0, 0, 1), at_) for what, (kit, _, ring_, at_) in hill.shops().items()}
doors = [dict(room=room, ring=(STAND[kit][0][0] @ np.float32([*ring_, 1]))[:3].tolist(), out=(STAND[kit][0][0][:3, :3] @ np.float32(out)).tolist(), stand=(STAND[kit][0][0] @ np.float32([*at_, 1]))[:3].tolist()) for room, (kit, ring_, out, at_) in DOORS.items()]
stone = where["runestone"][0]
tower = STAND["church"][0][0] @ np.float32([-9.0, 24.0, 0, 1])
# The sword that can be taken stands in the empty place in the rack, point down.
c, s = np.cos(-0.13), np.sin(-0.13)
slot = np.float32([[-1, 0, 0, -0.14], [0, -c, -s, 0.075 + 0.885 * c], [0, -s, c, 0.135 + 0.885 * s], [0, 0, 0, 1]])
slot = STAND["rack"][0][0][:3] @ slot
ring = [town.RING[0], float(L.ground(*town.RING[:2])), town.RING[1], town.RING[2]]
# The bow stands in its own rack with the quiver on a peg beside it.
stand = STAND["bow_stand"][0][0][:3]
lean = np.float32([[1, 0, 0, -0.38], [0, np.cos(-0.05), -np.sin(-0.05), 0.83], [0, np.sin(-0.05), np.cos(-0.05), 0.045], [0, 0, 0, 1]])
hang = np.float32([[1, 0, 0, -0.10], [0, 1, 0, 0.90], [0, 0, 1, 0.09], [0, 0, 0, 1]])
f.save(
    deer=deer, bow=(stand @ lean).tolist(), quiver=(stand @ hang).tolist(), targets=[m[:3].tolist() for m in STAND["target"][0]],
    doors=doors, forge=(STAND["smithy"][0][0] @ np.float32([[1, 0, 0, FORGE[0]], [0, 1, 0, FORGE[1]], [0, 0, 1, FORGE[2]], [0, 0, 0, 1]])).tolist(), sword=slot.tolist(), ring=ring, dummies=[[t[1], float(L.ground(t[1], t[2])), t[2]] for t in town.THINGS if t[0] == "dummy"],
    basin=south.BASIN, smoke=smoke, motes=motes, camp=where["campfire"][0, :3].tolist(), voices=voices, people=people, maid=maid, rounds=rounds, runestone=stone[:3].tolist(), tower=tower.tolist(), cx=L.CX, cz=L.CZ, chunk=C, wheel=[town.MILL_WHEEL[0], float(L.water(town.MILL_WHEEL[1])) + 1.15 + 0.9, town.MILL_WHEEL[1]], start=[L.START[0], float(L.ground(*L.START)), L.START[1]], suns=list(L.SUNS),
    small=SMALL, tall=TALL, big=BIG, broad=BROAD, mean=np.array(mean).tolist(), doing=DOING,
)
say("done")
