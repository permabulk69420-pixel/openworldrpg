"""Where every tree, rock and plant stands. Each kit gets rows of x, y, z, yaw, scale, lean x, lean z,
phase, and how much it is stretched along its length."""

import hashlib
from pathlib import Path

import cv2
import numpy as np

import hill
import land as L
import south
import town

rng = np.random.default_rng(L.SEED)
u = rng.uniform
B = (L.X0, L.Z0, L.X1, L.END)  # what is being planted: first the land of the town, then that of the lake
SHARE = 1.0


DRAWN = []


def drawn(f, step=0.5):
    """The same function of place, worked out once on a grid over the whole world and read off that."""
    grid = []

    def read(x, z):
        if not grid:
            size = (int((L.Z1 - L.Z0) / step) + 41, int((L.X1 - L.X0) / step) + 41)
            a, b = L.X0 + (np.arange(size[1]) - 20) * step, L.Z0 + (np.arange(size[0]) - 20) * step
            grid.append(np.asarray(f(*np.meshgrid(a, b)), np.float32))
        x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
        u, v = ((x - L.X0) / step + 20).astype(np.float32).ravel(), ((z - L.Z0) / step + 20).astype(np.float32).ravel()
        out = [cv2.remap(grid[0], u[i : i + 30000].reshape(-1, 1), v[i : i + 30000].reshape(-1, 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).ravel() for i in range(0, u.size, 30000)]
        return np.concatenate(out).reshape(x.shape).astype(float) if out else np.zeros(x.shape)

    DRAWN.append(grid)
    return read


def forget():
    """The land is another now."""
    for grid in DRAWN:
        grid.clear()


def _worn(x, z):
    """How much of the ground is bare earth, stone or straw."""
    w = L.layers(x, z)
    return w[..., [L.LAYERS.index(k) for k in ("mud", "dirt", "cobble", "soil", "straw", "path", "pebbles")]].sum(-1)


def _banks(x, z):
    d, along = L.near_stream(x, z)
    return np.where(np.asarray(z) < L.END + 1, d - L.width(along), np.minimum(d - L.width(along), south.at("lake", x, z)))


def _near_path(x, z):
    """To the path in the forest or the road by the lake."""
    return np.where(np.asarray(z) < L.END + 1, L.near_path(x, z), south.at("road", x, z) + 1.2)


banks = drawn(_banks)
near_path = drawn(_near_path)
clearing = drawn(L.clearing)
open_land = drawn(lambda x, z: np.maximum.reduce([town.open_land(x, z), south.open_land(x, z), hill.open_land(x, z)]))
worn = drawn(_worn)


def rows(p, scale, sink=0.0, tilt=0.0, yaw=None):
    """Stand things at points p. `tilt` is how far they follow the slope, 0 to 1."""
    n = len(p)
    x, z = p[:, 0], p[:, 1]
    e = 0.5
    gx = (L.ground(x + e, z) - L.ground(x - e, z)) / (2 * e)
    gz = (L.ground(x, z + e) - L.ground(x, z - e)) / (2 * e)
    s = scale(n) if callable(scale) else np.full(n, scale)
    a = u(0, 2 * np.pi, n) if yaw is None else yaw
    return np.c_[x, L.ground(x, z) - sink * s, z, a, s, gx * tilt, gz * tilt, u(0, 1, n), np.ones(n)]


def grid(gap, keep):
    """Quick jittered grid for the small things."""
    x, z = np.meshgrid(np.arange(B[0] + gap / 2, B[2], gap), np.arange(B[1] + gap / 2, B[3], gap))
    x, z = x.ravel() + u(-0.48, 0.48, x.size) * gap, z.ravel() + u(-0.48, 0.48, z.size) * gap
    k = rng.random(x.size) < keep(x, z)
    return np.c_[x[k], z[k]]


def away(p, others, gap):
    """Drop the points that are closer than `gap` to any of the others."""
    from scipy.spatial import cKDTree

    if not len(p) or not len(others):
        return p
    d, _ = cKDTree(others[:, [0, 2]]).query(p)
    return p[d > gap]


def tame(x, z):
    """1 on open land that is not the forest's: fields, streets and all between them, and round the lake."""
    return L.smooth(0.25, 0.75, open_land(x, z))


def everything():
    """All that was there when the world stopped at the lake, set down on the land as it is, and the town on the hill."""
    with hill.before():
        out = as_far_as_the_lake()
        was = {k: r[:, 1] - L.ground(r[:, 0], r[:, 2]) for k, r in out.items()}
    for k, r in out.items():
        near = r[:, 2] > 1000
        r[near, 1] = L.ground(r[near, 0], r[near, 2]) + was[k][near]
        # The road goes another way there.
        out[k] = r[~(near & (south.at("road", r[:, 0], r[:, 2]) < 0.4)) | np.isin(k, ("turf", "stones"))]
    hill.plant(out)
    hill.stand(out)
    out.pop("roots", None)
    thin(out, ("fir_a", "fir_b", "pine_a", "pine_b", "snag_a"), 0.30)
    thin(out, ("sapling_a", "sapling_b"), 0.50)
    thin(out, ("thicket",), 0.50)
    return {k: v for k, v in out.items() if len(v)}


def thin(out, kits, share):
    """Take that share of them away: always the smaller of the two that stand closest together."""
    from scipy.spatial import cKDTree

    kits = [k for k in kits if k in out]
    rows_ = np.concatenate([out[k] for k in kits])
    # Dead ones go first: three of them side by side are a graveyard, and one is a dead tree.
    size = rows_[:, 4] - 0.5 * np.repeat([k == "snag_a" for k in kits], [len(out[k]) for k in kits])
    tree = cKDTree(rows_[:, [0, 2]])
    far, who = tree.query(rows_[:, [0, 2]], k=12)
    there = np.ones(len(rows_), bool)
    pairs = [(far[i, j], i, who[i, j]) for i in range(len(rows_)) for j in range(1, 12) if i < who[i, j]]
    left = int(len(rows_) * share)
    for _, a, b in sorted(pairs):
        if left == 0:
            break
        if there[a] and there[b]:
            there[a if size[a] < size[b] else b] = False
            left -= 1
    first = 0
    for k in kits:
        n = len(out[k])
        out[k] = out[k][there[first : first + n]]
        first += n


def as_far_as_the_lake():
    """What was planted on the land as it was, set down on the land as it is, and the old wood in the middle of it."""
    with south.before():
        out = planted()
        was = {k: r[:, 1] - L.ground(r[:, 0], r[:, 2]) for k, r in out.items()}
    for k, r in out.items():
        near = (r[:, 2] > 600) & (r[:, 2] < 830)
        r[near, 1] = L.ground(r[near, 0], r[near, 2]) + was[k][near]
    old_wood(out)
    return {k: v for k, v in out.items() if len(v)}


def old_wood(out):
    """Between the town and the lake: old firs far apart with their branches high up, thickets of young ones that close the
    view, banks along the road, and moss and fern under it all."""
    own = np.random.default_rng(901)
    v = own.uniform
    wood = lambda x, z: south.old_wood(x, z)[0]
    off = lambda x, z: south.at("centre", x, z)
    trees = ("fir_a", "fir_b", "pine_a", "pine_b", "snag_a", "oak", "birch", "willow")
    for k in trees + ("sapling_a", "sapling_b", "boulder_a", "boulder_b", "boulder_c", "rock_a", "rock_b", "stones", "log_a", "log_b", "stump", "branches", "roots",
                      "fern_a", "fern_b", "bush_a", "bush_b", "grass_a", "grass_b", "clover", "turf", "meadow", "flowers_a", "nettles"):
        if k not in out:
            continue
        r = out[k]
        m, d = south.old_wood(r[:, 0], r[:, 2])
        keep = own.random(len(r)) >= m
        # Nothing stands in the road where it runs now, and little of the open land's grass where it used to.
        keep &= ~((r[:, 2] > 628) & (r[:, 2] < 830) & (south.at("road", r[:, 0], r[:, 2]) < (1.9 if k in trees else 0.4)) & (k not in ("turf", "stones")))
        out[k] = r[keep]
    box = (-165, 616, 60, 796)
    dry = lambda x, z: L.near_stream(x, z)[0] - 3.2 > 0

    def stand(gap, chance, tries, others=(), least=0.0):
        p = L.scatter(own, gap, box, lambda x, z: chance(x, z) * wood(x, z) * dry(x, z), tries=tries)
        for r in others:
            p = away(p, r, least)
        return p

    def put(kit, p, size, sink=0.03, tilt=0.0):
        n = len(p)
        if n:
            r = rows(p, 1.0, 0.0, tilt)
            r[:, 3], r[:, 4], r[:, 7] = v(0, 2 * np.pi, n), size(n) if callable(size) else size, own.random(n)
            r[:, 1] -= sink * r[:, 4]
            add(out, kit, r)
        return p

    around = np.concatenate([out[k] for k in trees if k in out])
    around = around[(around[:, 0] > -190) & (around[:, 0] < 90) & (around[:, 2] > 590) & (around[:, 2] < 830)][:, :3]
    # The road's edge is kept by trees that almost lean over it.
    glade = lambda x, z: L.smooth(0.30, 0.50, L.fbm(x, z, 34, 3, 530)) * L.smooth(9, 15, off(x, z))
    piny = lambda x, z: L.fbm(x, z, 60, 2, 540) > 0.16
    big = stand(8.6, lambda x, z: (off(x, z) > 3.9) * (1 - glade(x, z)) * 0.9, 16000, [around], 4.5)
    pine = piny(big[:, 0], big[:, 1])
    old = put("fir_old", big[~pine], lambda n: v(0.80, 1.12, n), 0.10)
    put("pine_a", big[pine], lambda n: v(0.95, 1.2, n), 0.06)
    seat = lambda p: np.c_[p[:, 0], p[:, 0], p[:, 1]]
    second = stand(8.0, lambda x, z: 0.55 * (off(x, z) > 7) * (1 - glade(x, z)), 9000, [around, seat(big)], 4.2)
    put("fir_b", second, lambda n: v(0.75, 1.3, n), 0.05)
    stems = [seat(big), seat(second), around]
    # Thickets: along the backs of the banks, with gaps to look through, here and there further in, and all round the outside.
    def close(x, z):
        d = off(x, z)
        gaps = L.smooth(-0.22, -0.02, L.fbm(x, z, 15, 2, 520))
        bank = L.smooth(9, 13, d) * (1 - L.smooth(25, 31, d)) * gaps * 0.92
        inner = L.smooth(0.10, 0.34, L.fbm(x, z, 22, 2, 524)) * L.smooth(28, 34, d) * 0.7
        rim = L.smooth(50, 58, d) * (1 - L.smooth(76, 84, d)) * 0.55
        mouth = np.exp(-(((np.asarray(z) - 634) / 7) ** 2)) * L.smooth(5, 8, d) * 0.9
        return np.maximum.reduce([bank, inner, rim, mouth]) * (1 - 0.8 * glade(x, z))

    thick = put("thicket", stand(3.9, close, 26000, stems, 2.0), lambda n: v(0.75, 1.25, n), 0.04)
    stems.append(seat(thick))
    put("sapling_a", stand(4.2, lambda x, z: 0.09 * (off(x, z) > 4), 9000, stems, 2.3), lambda n: v(0.6, 1.2, n), 0.03)
    # Stone in the banks, and what has fallen.
    ledge = lambda x, z: np.exp(-(((off(x, z) - 6.4) / 2.0) ** 2)) * L.smooth(0.05, 0.3, L.fbm(x, z, 19, 2, 550))
    lying = stems[:]
    for kit, gap, c, size, sink in (("boulder_c", 19, 0.4, (0.7, 1.1), 0.30), ("boulder_a", 5, 0.6, (0.6, 1.6), 0.25)):
        lying.append(seat(put(kit, stand(gap, lambda x, z: c * (ledge(x, z) * (off(x, z) > (7.0 if kit == "boulder_c" else 4.2)) + 0.05 * (off(x, z) > 12)), 9000, lying, 1.7), lambda n: v(*size, n), sink, 0.75)))
    lying.append(seat(put("log_a", stand(15, lambda x, z: 0.8 * (off(x, z) > 5.5), 3000, lying, 2.0), lambda n: v(1.0, 1.6, n), 0.05, 1.0)))
    lying.append(seat(put("log_b", stand(17, lambda x, z: 0.7 * (off(x, z) > 5.0), 3000, lying, 2.0), lambda n: v(0.9, 1.5, n), 0.05, 1.0)))
    lying.append(seat(put("stump", stand(14, lambda x, z: 0.7 * (off(x, z) > 3.8), 3000, lying, 1.7), lambda n: v(0.8, 1.5, n), 0.05, 0.6)))
    # The floor.
    def sown(gap, chance):
        x, z = np.meshgrid(np.arange(box[0], box[2], gap), np.arange(box[1], box[3], gap))
        x, z = x.ravel() + v(-0.48, 0.48, x.size) * gap, z.ravel() + v(-0.48, 0.48, z.size) * gap
        k = own.random(x.size) < chance(x, z) * wood(x, z) * dry(x, z) * (off(x, z) > 2.5)
        return np.c_[x[k], z[k]]

    ferny = lambda x, z: np.maximum(L.smooth(-0.14, 0.18, L.fbm(x, z, 17, 3, 560)), glade(x, z)) * (0.45 + 0.55 * L.smooth(3, 6, off(x, z)))
    put("fern_a", away(sown(1.2, lambda x, z: 0.72 * ferny(x, z)), np.concatenate(lying), 0.75), lambda n: v(1.1, 2.0, n), 0.02, 0.6)
    berry = lambda x, z: L.smooth(0.05, 0.35, L.fbm(x, z, 23, 3, 570)) * (1 - ferny(x, z))
    put("bush_a", away(sown(1.15, lambda x, z: 0.6 * berry(x, z)), np.concatenate(lying), 0.75), lambda n: v(0.8, 1.5, n), 0.02, 0.8)
    verge = lambda x, z: np.exp(-(((off(x, z) - 3.3) / 0.9) ** 2)) * 0.75 + 0.06
    put("grass_b", sown(0.95, verge), lambda n: v(0.8, 1.5, n), 0.01, 0.7)
    put("branches", sown(5.0, lambda x, z: 0.35 * (off(x, z) > 3.5)), lambda n: v(0.7, 1.3, n), 0.0, 1.0)


def planted():
    """The land of the town first and that of the lake after it, so that changes there move nothing here."""
    global B, SHARE
    out = forest()
    farmland(out)
    # Poppies grow only by the lake. Some of the places they had here go to chamomile, and all of those in the garden.
    p = out.pop("flowers_b")
    add(out, "flowers_a", p[(rng.random(len(p)) < 0.4) | (town.at("herb_garden", p[:, 0], p[:, 2]) < 0.3)])
    # The wood had closed over the road.
    for k in out:
        r = out[k]
        shut = (r[:, 2] > 600) & (south.at("road", r[:, 0], r[:, 2]) < (1.6 if k in ("fir_a", "fir_b", "pine_a", "pine_b", "snag_a", "oak", "birch") else 0.5))
        out[k] = r[~shut | np.isin(k, ("wardpost", "stones", "turf"))]
    B, SHARE = (L.X0, L.END, L.X1, L.Z1), (L.Z1 - L.END) / (L.END - L.Z0)
    more = forest()
    # No tree closer than it would like across the line between the two.
    big = ("fir_a", "fir_b", "pine_a", "pine_b", "snag_a")
    line_ = np.concatenate([out[k][out[k][:, 2] > L.END - 8] for k in big])
    for k in big + ("sapling_a", "sapling_b"):
        more[k] = more[k][_apart(more[k], line_, 4.0)]
    lakeside(more)
    for k, r in more.items():
        add(out, k, r)
    return {k: v for k, v in out.items() if len(v)}


def _apart(r, others, gap):
    from scipy.spatial import cKDTree

    return cKDTree(others[:, [0, 2]]).query(r[:, [0, 2]])[0] > gap


def lakeside(out):
    """The meadows round the lake, its reeds and willows, and the fisherman's place."""
    lake = lambda x, z: south.at("lake", x, z)
    road = lambda x, z: south.at("road", x, z)
    jetty = lambda x, z: np.hypot(x - south.JETTY[0], z - south.JETTY[1])
    hut = lambda x, z: np.hypot(x - south.HUT[0], z - south.HUT[1])
    things = np.array([t[1:3] for t in south.THINGS])
    clear = lambda x, z: np.min(np.hypot(np.asarray(x)[..., None] - things[:, 0], np.asarray(z)[..., None] - things[:, 1]), -1)
    land_ = lambda x, z: tame(x, z) * (banks(x, z) > 0.7) * (road(x, z) > 0.15)
    whole = lambda x, z: L.smooth(0.55, 0.25, worn(x, z))
    lush = lambda x, z: L.smooth(-0.35, 0.45, L.fbm(x, z, 21, 3, 95) + 0.35 * L.fbm(x, z, 6, 2, 220))
    lane = lambda x, z: 1 - 0.8 * np.exp(-((np.maximum(road(x, z), 0) / 1.6) ** 2))
    red = south.meadow
    long_ = lambda x, z: land_(x, z) * whole(x, z) * lane(x, z) * (0.25 + 0.75 * lush(x, z)) * (hut(x, z) > 3.6)

    # --- trees and bushes
    s = L.scatter(rng, 11, B, lambda x, z: 0.55 * np.exp(-(((lake(x, z) - 4.0) / 2.0) ** 2)) * L.smooth(-0.15, 0.3, L.noise(x, z, 37, 450)) * (jetty(x, z) > 17) * (hut(x, z) > 9) * (1 - 0.95 * (red(x + 12, z + 12) > 0.05)) * (road(x, z) > 4), tries=9000)
    k = rng.random(len(s)) < 0.55
    add(out, "willow", rows(s[k], lambda n: u(0.7, 1.15, n), 0.05))
    add(out, "birch", rows(s[~k], lambda n: u(0.7, 1.05, n), 0.05))
    edge = lambda x, z: L.smooth(0.05, 0.4, open_land(x, z)) * (1 - L.smooth(0.5, 0.95, open_land(x, z)))
    s = L.scatter(rng, 9, B, lambda x, z: 0.42 * edge(x, z) * (road(x, z) > 3.2) * (banks(x, z) > 2.5) * (hut(x, z) > 8), tries=9000)
    s = s[_apart(np.c_[s[:, 0], s[:, 0], s[:, 1]], np.concatenate([out["willow"], out["birch"]]), 5.0)]
    k = rng.random(len(s))
    add(out, "birch", rows(s[k < 0.7], lambda n: u(0.6, 1.1, n), 0.05))
    add(out, "oak", rows(s[k >= 0.7], lambda n: u(0.55, 0.95, n), 0.05))
    # One big old tree by the road, just where the lake comes into sight.
    add(out, "oak", rows(np.array([[-60.5, 853.0]]), 1.05, 0.05))
    s = L.scatter(rng, 7, B, lambda x, z: 0.10 * tame(x, z) * edge(x, z) * (road(x, z) > 2.2) * (banks(x, z) > 1.5) + 0.05 * edge(x, z) * (road(x, z) > 2.2) * (banks(x, z) > 1.5), tries=14000)
    add(out, "bush_b", rows(s, lambda n: u(0.6, 1.35, n), 0.04, 0.5))

    # --- what covers the ground
    add(out, "meadow", rows(grid(0.62, lambda x, z: 0.55 * long_(x, z) * (1 - 0.72 * red(x, z))), lambda n: u(0.6, 1.15, n), 0.01, 0.4))
    add(out, "grass_a", rows(grid(0.62, lambda x, z: 0.42 * long_(x, z)), lambda n: u(0.5, 1.0, n), 0.01, 0.5))
    add(out, "turf", rows(grid(0.92, lambda x, z: 0.95 * land_(x, z) * whole(x, z) * (0.45 + 0.55 * lush(x, z)) * (hut(x, z) > 2.6)), lambda n: u(0.75, 1.15, n), 0.01, 0.9))
    drift = lambda x, z, seed: L.smooth(0.12, 0.6, L.fbm(x, z, 15, 3, seed))
    add(out, "flowers_a", rows(grid(0.9, lambda x, z: 0.5 * long_(x, z) * drift(x, z, 230) * (1 - red(x, z))), lambda n: u(0.7, 1.2, n), 0.01, 0.4))
    add(out, "flowers_b", rows(grid(0.50, lambda x, z: 0.92 * red(x, z) * land_(x, z) * (0.55 + 0.45 * L.smooth(-0.3, 0.3, L.fbm(x, z, 5, 2, 455)))), lambda n: u(0.75, 1.25, n), 0.01, 0.4))
    reedy = lambda x, z: np.exp(-(((lake(x, z) + 1.3) / 1.0) ** 2)) * L.smooth(-0.12, 0.22, L.noise(x, z, 31, 460) + 0.12 * L.noise(x, z, 7, 462)) * L.smooth(9, 17, jetty(x, z))
    add(out, "reeds", rows(grid(0.45, lambda x, z: 0.72 * reedy(x, z)), lambda n: u(0.75, 1.25, n), 0.05))
    add(out, "nettles", rows(grid(0.7, lambda x, z: 0.35 * np.exp(-(((hut(x, z) - 3.7) / 0.7) ** 2)) * (road(x, z) > 1.5) * (z < south.HUT[1])), lambda n: u(0.6, 1.1, n), 0.01, 0.4))

    # --- by hand
    for kit, x, z, yaw in south.THINGS:
        add(out, kit, rows(np.array([[x, z]], float), 1.0, 0.0, 0.0 if kit == "fishing_hut" else 0.8, yaw=np.array([yaw])))
    for kit, (x, z, yaw), up in (("jetty", south.JETTY, 0.45), ("rowing_boat", south.BOAT, 0.0)):
        r = rows(np.array([[x, z]], float), 1.0, 0.0, 0.0, yaw=np.array([yaw]))
        r[:, 1] = south.level() + up
        add(out, kit, r)


def forest():
    out = {}
    wild = lambda f: lambda x, z: f(x, z) * (1 - tame(x, z))

    # --- trees
    def wood(x, z):
        return (1 - clearing(x, z)) * (banks(x, z) > 1.9) * (near_path(x, z) > 2.0) * (L.slope(x, z) < 0.85)

    gap = lambda x, z: 5.3 + 2.2 * L.fbm(x, z, 26, 2, 120).clip(-0.6, 1)
    p = L.scatter(rng, gap, B, wild(wood), tries=int(130000 * SHARE))
    dry = L.smooth(-0.25, 0.45, 0.5 * L.fbm(p[:, 0], p[:, 1], 85, 3, 130) + (banks(*p.T) - 45) / 160)
    pick = rng.random(len(p))
    pine = rng.random(len(p)) < 0.06 + 0.6 * dry
    kinds = np.where(pine, np.where(pick < 0.62, "pine_a", "pine_b"), np.where(pick < 0.55, "fir_a", "fir_b"))
    kinds = np.where(rng.random(len(p)) < 0.022, "snag_a", kinds)
    for k in ("fir_a", "fir_b", "pine_a", "pine_b", "snag_a"):
        out[k] = rows(p[kinds == k], lambda n: u(0.78, 1.16, n), 0.05)
    big = np.concatenate([out[k] for k in ("fir_a", "fir_b", "pine_a", "pine_b", "snag_a")])
    edge = lambda x, z: 0.10 + 0.55 * L.smooth(0.05, 0.4, clearing(x, z)) * (1 - L.smooth(0.5, 0.9, clearing(x, z)))
    dryfoot = lambda x, z, d=1.2, w=1.3: (banks(x, z) > d) * (near_path(x, z) > w)
    young = lambda size: lambda x, z: (1 - tame(x, z)) * edge(x, z) * size * dryfoot(x, z) * (L.slope(x, z) < 0.8) * L.smooth(-0.2, 0.5, L.fbm(x, z, 19, 2, 140))
    s = away(L.scatter(rng, 3.4, B, young(1.0), tries=int(90000 * SHARE)), big, 1.9)
    out["sapling_a"] = rows(s, lambda n: u(0.6, 1.25, n), 0.03)
    s = away(L.scatter(rng, 1.7, B, young(0.9), tries=int(120000 * SHARE)), np.concatenate([big, out["sapling_a"]]), 1.2)
    out["sapling_b"] = rows(s, lambda n: u(0.55, 1.3, n), 0.02)

    # --- rock
    rocky = lambda x, z: (1 - 0.93 * tame(x, z)) * (np.minimum.reduce([town.at(k, x, z) for k in ("street", "house", "garden", "yard", "churchyard", "green", "wheat", "soil")]) > 4) * (0.10 + 0.9 * L.smooth(0.05, 0.6, L.fbm(x, z, 44, 3, 17)) * L.smooth(30, 70, banks(x, z)) + 0.55 * np.exp(-(((banks(x, z) - 2.2) / 2.6) ** 2)) * L.smooth(0.0, 0.45, L.noise(x, z, 31, 150)))
    free = lambda x, z, w: (near_path(x, z) > w) * (np.hypot(x - L.GLADE[0], z - L.GLADE[1]) > 5)
    keepout = big
    for name, gap, n, w, size, sink in (
        ("boulder_c", 15, 4500, 3.6, (0.8, 1.3), 0.25),
        ("boulder_a", 9, 9000, 2.8, (0.7, 1.3), 0.2),
        ("boulder_b", 6, 15000, 2.0, (0.6, 1.3), 0.15),
    ):
        s = away(L.scatter(rng, gap, B, lambda x, z: 0.55 * rocky(x, z) * free(x, z, w), tries=int(n * SHARE)), keepout, 1.0 + w * 0.45)
        out[name] = rows(s, lambda k: u(*size, k), sink, 0.75)
        keepout = np.concatenate([keepout, out[name]])
    s = away(grid(3.1, lambda x, z: 0.42 * rocky(x, z) * (near_path(x, z) > 0.9)), keepout, 1.1)
    k = rng.random(len(s)) < 0.45
    out["rock_a"], out["rock_b"] = rows(s[k], lambda n: u(0.6, 1.35, n), 0.05, 0.8), rows(s[~k], lambda n: u(0.55, 1.4, n), 0.03, 0.8)
    s = grid(2.0, lambda x, z: 0.5 * np.exp(-((banks(x, z) / 1.3) ** 2)) + 0.05 * np.exp(-((near_path(x, z) - 1.1) ** 2) / 0.3) + 0.03 * rocky(x, z))
    out["stones"] = rows(s, lambda n: u(0.6, 1.3, n), 0.0, 1.0)

    # --- dead wood
    under = lambda x, z: (1 - tame(x, z)) * (1 - 0.7 * clearing(x, z)) * dryfoot(x, z, 1.5, 3.4) * (L.slope(x, z) < 0.55)
    s = away(L.scatter(rng, 14, B, lambda x, z: 0.62 * under(x, z), tries=int(5200 * SHARE)), keepout, 1.7)
    out["log_a"] = rows(s, lambda n: u(0.8, 1.2, n), 0.02, 1.0)
    s = away(L.scatter(rng, 11, B, lambda x, z: 0.5 * under(x, z), tries=int(7000 * SHARE)), np.concatenate([keepout, out["log_a"]]), 2.4)
    out["log_b"] = rows(s, lambda n: u(0.7, 1.2, n), 0.04, 1.0)
    s = away(L.scatter(rng, 12, B, lambda x, z: (1 - tame(x, z)) * 0.5 * (banks(x, z) > 2) * (near_path(x, z) > 1.7), tries=int(10000 * SHARE)), np.concatenate([keepout, out["log_a"], out["log_b"]]), 2.0)
    out["stump"] = rows(s, lambda n: u(0.7, 1.25, n), 0.04, 0.6)
    out["branches"] = rows(grid(4.2, lambda x, z: (1 - tame(x, z)) * 0.28 * (1 - 0.8 * clearing(x, z)) * dryfoot(x, z, 1.0, 1.0)), lambda n: u(0.7, 1.3, n), 0.0, 1.0)
    # Loose roots lay here once. Nobody liked them, but all that comes after was thrown with the same dice: they are thrown still,
    # and `everything` leaves them out.
    feet = np.concatenate([out[k] for k in ("fir_a", "pine_a", "fir_b")])
    feet = feet[(feet[:, 4] > 0.92) & (rng.random(len(feet)) < 0.42)]
    out["roots"] = rows(feet[:, [0, 2]], lambda n: u(0.8, 1.15, n), 0.04, 1.0)

    # --- undergrowth, in patches
    damp = lambda x, z: np.exp(-(((banks(x, z) - 7) / 16) ** 2))
    ferny = lambda x, z: L.smooth(0.02, 0.5, L.fbm(x, z, 24, 3, 160) + 0.42 * damp(x, z)) * (1 - 0.85 * L.smooth(0.4, 0.8, clearing(x, z)))
    ok = lambda x, z: (1 - tame(x, z)) * dryfoot(x, z, 0.9, 0.95) * (L.slope(x, z) < 0.9)
    s = grid(1.15, lambda x, z: 0.62 * ferny(x, z) * ok(x, z))
    k = rng.random(len(s)) < 0.55
    out["fern_a"], out["fern_b"] = rows(s[k], lambda n: u(1.05, 1.9, n), 0.02, 0.6), rows(s[~k], lambda n: u(0.9, 1.7, n), 0.02, 0.7)
    berry = lambda x, z: L.smooth(0.12, 0.5, L.fbm(x, z, 31, 3, 170) + 0.18 * L.smooth(20, 80, banks(x, z))) * (1 - ferny(x, z)) * (1 - 0.6 * clearing(x, z))
    out["bush_a"] = rows(grid(0.95, lambda x, z: 0.55 * berry(x, z) * ok(x, z)), lambda n: u(0.6, 1.3, n), 0.02, 0.8)
    open_ = lambda x, z: L.smooth(0.3, 0.75, clearing(x, z) + 0.35 * L.fbm(x, z, 7.5, 4, 90)) * (1 - tame(x, z))
    path = lambda x, z, w: (near_path(x, z) > w) | (np.asarray(z) > 226)
    out["grass_a"] = rows(grid(0.40, lambda x, z: 0.85 * open_(x, z) * (banks(x, z) > 0.5) * path(x, z, 0.75)), lambda n: 0.42 + 0.75 * u(0, 1, n) ** 1.6, 0.01, 0.5)
    out["grass_b"] = rows(grid(0.8, lambda x, z: (1 - tame(x, z)) * (0.10 + 0.4 * L.smooth(0, 0.6, L.fbm(x, z, 12, 3, 180))) * (banks(x, z) > 0.4) * path(x, z, 0.55)), lambda n: u(0.6, 1.4, n), 0.01, 0.7)
    out["clover"] = rows(grid(0.75, lambda x, z: 0.5 * L.smooth(0.0, 0.5, L.fbm(x, z, 14, 3, 190) + 0.25 * damp(x, z)) * ok(x, z)), lambda n: u(0.7, 1.4, n), 0.0, 1.0)
    return out


def line(points, length=3.0):
    """Places for lengths of fence or hedge set end to end along a line: x, z, yaw, stretch, rise."""
    out = []
    for (ax, az), (bx, bz) in zip(points, points[1:]):
        span = np.hypot(bx - ax, bz - az)
        n = max(1, round(span / length))
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            x0, z0, x1, z1 = ax + (bx - ax) * t0, az + (bz - az) * t0, ax + (bx - ax) * t1, az + (bz - az) * t1
            out.append(((x0 + x1) / 2, (z0 + z1) / 2, np.arctan2(-(z1 - z0), x1 - x0), span / n / length, (L.ground(x1, z1) - L.ground(x0, z0)) / (span / n)))
    return np.array(out, float).reshape(-1, 5)


def lengths(l, sink=0.0):
    """Rows for those: they lean along the line and stand straight across it."""
    n = len(l)
    run = np.c_[np.cos(l[:, 2]), -np.sin(l[:, 2])] * l[:, 4:5]
    return np.c_[l[:, 0], L.ground(l[:, 0], l[:, 1]) - sink, l[:, 1], l[:, 2], np.ones(n), run, u(0, 1, n), l[:, 3]]


def gap_in(points, side, t, wide):
    """A closed ring of corners with an opening `wide` metres across in one side."""
    p = [tuple(q) for q in points]
    a, b = np.array(p[side]), np.array(p[(side + 1) % len(p)])
    d = (b - a) / np.hypot(*(b - a))
    m = a + (b - a) * t
    ring = [tuple(m + d * wide / 2)] + [p[(side + 1 + i) % len(p)] for i in range(len(p))] + [tuple(m - d * wide / 2)]
    return ring, m, np.arctan2(-d[1], d[0])


def add(out, kit, r):
    r = np.asarray(r, float)
    if r.shape[1] < 9:
        r = np.c_[r, np.ones(len(r))]
    out[kit] = np.concatenate([out[kit], r]) if kit in out else r


def farmland(out):
    """Everything that is planted or fenced round the town."""
    busy = lambda x, z: np.minimum.reduce([town.at("street", x, z) - 0.3, town.at("house", x, z) - 0.5, town.at("garden", x, z) - 0.2, town.at("yard", x, z), town.at("pond", x, z) - 0.6])
    crops = lambda x, z: np.minimum.reduce([town.at("wheat", x, z), town.at("soil", x, z), town.at("stubble", x, z)])

    # --- fences and hedges
    for corners, (side, t), _ in town.PADDOCKS:
        ring, m, yaw = gap_in(corners, side, t, 3.0)
        l = line(ring)
        broken = rng.random(len(l)) < 0.09
        add(out, "fence_rail", lengths(l[~broken]))
        add(out, "fence_rail_b", lengths(l[broken]))
        gate = lengths(np.array([[m[0], m[1], yaw, 1.0, 0.0]]))
        add(out, "gate_field" if rng.random() < 0.6 else "gate_open", gate)
        end = np.array(ring[-1])
        add(out, "fence_post", rows(end[None], 1.0, yaw=np.array([yaw])))
    ring, _, _ = gap_in(town.YARD, 0, 0.36, 3.2)
    add(out, "fence_rail", lengths(line(ring)))
    ring, _, _ = gap_in([(x, z) for x, z in town.CHURCHYARD], 2, 0.36, 3.0)
    add(out, "wall_dry", lengths(line(ring), 0.05))
    beds = []
    for corners, house, wattle in town.gardens():
        ring, m, _ = gap_in(corners, 0, 0.5, 2.2)
        # The side towards the house stays open where the house itself closes it.
        add(out, "fence_wattle" if wattle else "fence_pale", lengths(line(ring[1:-1] if len(ring) > 5 else ring, 3.0)))
        c = np.array(corners, float)
        across, deep = c[1] - c[0], c[3] - c[0]
        w, d = np.hypot(*across), np.hypot(*deep)
        for i in range(int((w - 1.2) // 3.6)):
            for j in range(int((d - 1.6) // 2.1)):
                p = c[0] + across * ((1.9 + 3.6 * i + (w - 1.2) % 3.6 / 2) / w) + deep * ((1.9 + 2.1 * j) / d)
                beds.append((*p, np.arctan2(-across[1], across[0]) + u(-0.03, 0.03), rng.random()))
    beds = np.array(beds)
    k = beds[:, 3] < 0.5
    for kit, b in (("bed_a", beds[k]), ("bed_b", beds[~k])):
        add(out, kit, rows(b[:, :2], 1.0, 0.0, 0.0, b[:, 2]))
    # Cabbages in rows, herbs, and something tall at the back.
    for x, z, yaw, q in beds:
        c, s = np.cos(yaw), -np.sin(yaw)
        kind = rng.choice(["cabbage", "herbs", "cabbage", "none"], p=[0.4, 0.3, 0.15, 0.15])
        if kind == "cabbage":
            g = np.array([(a, b) for a in np.arange(-1.2, 1.3, 0.48) for b in (-0.26, 0.26)]) + u(-0.05, 0.05, (12, 2))
            p = np.c_[x + g[:, 0] * c - g[:, 1] * s, z + g[:, 0] * s + g[:, 1] * c]
            add(out, "cabbage", rows(p, lambda n: u(0.7, 1.15, n), -0.22, 0.0))
        elif kind == "herbs":
            p = np.array([(x + a * c - b * s, z + a * s + b * c) for a in (-0.95, 0.0, 0.95) for b in (-0.28, 0.28)])
            add(out, "herbs", rows(p, lambda n: u(0.8, 1.2, n), -0.2, 0.0, np.full(6, yaw)))
    for points, kind in town.fronts():
        add(out, kind, lengths(line(points)))
    for way in town.HEDGES:
        l = line(way)
        l = l[(town.at("street", l[:, 0], l[:, 1]) > 2.2) & (rng.random(len(l)) > 0.05)]
        add(out, "hedge", lengths(l, 0.05))

    # --- trees
    for kit, x, z, yaw, s in town.TREES:
        add(out, kit, rows(np.array([[x, z]], float), s, 0.05, yaw=np.array([yaw])))
    for corners, gap in town.ORCHARDS:
        c = np.array(corners, float)
        lo, hi = c.min(0), c.max(0)
        gx, gz = np.meshgrid(np.arange(lo[0] + 2, hi[0], gap), np.arange(lo[1] + 2, hi[1], gap))
        p = np.c_[gx.ravel(), gz.ravel()] + u(-0.7, 0.7, (gx.size, 2))
        p = p[(town.at("orchard", p[:, 0], p[:, 1]) < -0.5) & (busy(p[:, 0], p[:, 1]) > 1.5) & (rng.random(len(p)) < 0.9)]
        add(out, "apple", rows(p, lambda n: u(0.75, 1.15, n), 0.04))
    # One or two by every home.
    taken = [np.array([[t[1], t[2]] for t in town.TREES])]
    for kit, x, z, yaw in town.BUILDINGS:
        if not kit.startswith(("cottage", "farmhouse", "inn", "smithy", "stable")):
            continue
        for _ in range(rng.integers(1, 4)):
            for _ in range(30):
                a, r = u(0, 2 * np.pi), max(town.SIZES[kit]) + u(2.5, 8)
                p = np.array([[x + r * np.cos(a), z + r * np.sin(a)]])
                front = (p[0, 0] - x) * np.sin(yaw) + (p[0, 1] - z) * np.cos(yaw)
                if busy(p[:, 0], p[:, 1])[0] < 2.2 or front > town.SIZES[kit][1] + 1 or crops(p[:, 0], p[:, 1])[0] < 1 or np.hypot(*(np.concatenate(taken) - p).T).min() < 7.5:
                    continue
                k = rng.choice(["apple", "birch", "linden", "oak"], p=[0.5, 0.25, 0.15, 0.10])
                add(out, k, rows(p, {"apple": u(0.8, 1.15), "birch": u(0.7, 1.0), "linden": u(0.5, 0.75), "oak": u(0.55, 0.75)}[k], 0.05))
                taken.append(p)
                break
    # Willows and birches along the stream, bushes at the edges of things.
    s = L.scatter(rng, 13, (-60, 250, 80, 620), lambda x, z: 0.5 * np.exp(-(((banks(x, z) - 3.4) / 1.6) ** 2)) * tame(x, z) * (busy(x, z) > 3) * (z > 306) * (np.hypot(x - town.BRIDGE[0], z - town.BRIDGE[1]) > 14) * (np.hypot(x - 10, z - 352) > 13), tries=9000)
    k = rng.random(len(s)) < 0.62
    add(out, "willow", rows(s[k], lambda n: u(0.75, 1.15, n), 0.05))
    add(out, "birch", rows(s[~k], lambda n: u(0.7, 1.05, n), 0.05))
    verge = lambda x, z: np.exp(-(((np.minimum(np.abs(town.at("paddock", x, z)), np.abs(crops(x, z))) - 1.4) / 0.8) ** 2)) + 0.5 * np.exp(-(((open_land(x, z) - 0.6) / 0.25) ** 2))
    s = L.scatter(rng, 7, B, lambda x, z: 0.10 * tame(x, z) * verge(x, z) * (busy(x, z) > 2.5) * (banks(x, z) > 1.5), tries=30000)
    add(out, "bush_b", rows(s, lambda n: u(0.6, 1.35, n), 0.04, 0.5))
    s = L.scatter(rng, 9, B, lambda x, z: 0.55 * L.smooth(0.05, 0.4, open_land(x, z)) * (1 - L.smooth(0.5, 0.95, open_land(x, z))) * (busy(x, z) > 4), tries=16000)
    k = rng.random(len(s))
    add(out, "birch", rows(s[k < 0.55], lambda n: u(0.6, 1.1, n), 0.05))
    add(out, "oak", rows(s[k >= 0.55], lambda n: u(0.6, 1.0, n), 0.05))

    # --- what covers the ground
    dry = lambda x, z: tame(x, z) * (banks(x, z) > 0.7)
    ready = lambda x, z: dry(x, z) * (busy(x, z) > 0.15) * (crops(x, z) > 0.25)
    short = lambda x, z: town.at("graze", x, z, 0) * (town.at("paddock", x, z) < 0)
    lush = lambda x, z: L.smooth(-0.35, 0.45, L.fbm(x, z, 21, 3, 95) + 0.35 * L.fbm(x, z, 6, 2, 220))
    lane = lambda x, z: 1 - 0.8 * np.exp(-((np.maximum(busy(x, z), 0) / 1.6) ** 2))
    green = lambda x, z: 1 - L.smooth(-0.5, 2.0, town.at("green", x, z))
    # Not where feet and hooves have worn it to mud.
    whole = lambda x, z: L.smooth(0.55, 0.25, worn(x, z))
    long_ = lambda x, z: ready(x, z) * whole(x, z) * (1 - 0.93 * short(x, z)) * lane(x, z) * (1 - 0.92 * green(x, z)) * (0.25 + 0.75 * lush(x, z))
    out["meadow"] = rows(grid(0.62, lambda x, z: 0.55 * long_(x, z)), lambda n: u(0.6, 1.15, n), 0.01, 0.4)
    add(out, "grass_a", rows(grid(0.62, lambda x, z: 0.42 * long_(x, z)), lambda n: u(0.5, 1.0, n), 0.01, 0.5))
    # Turf comes in pieces more than a metre wide.
    out["turf"] = rows(grid(0.92, lambda x, z: 0.95 * ready(x, z) * whole(x, z) * (0.45 + 0.55 * lush(x, z))), lambda n: u(0.75, 1.15, n), 0.01, 0.9)
    drift = lambda x, z, seed: L.smooth(0.12, 0.6, L.fbm(x, z, 15, 3, seed))
    out["flowers_a"] = rows(grid(0.9, lambda x, z: 0.55 * long_(x, z) * drift(x, z, 230)), lambda n: u(0.7, 1.2, n), 0.01, 0.4)
    out["flowers_b"] = rows(grid(0.9, lambda x, z: 0.40 * long_(x, z) * drift(x, z, 236) + 0.35 * dry(x, z) * np.exp(-(((crops(x, z) - 0.5) / 0.5) ** 2)) * (busy(x, z) > 0.2)), lambda n: u(0.7, 1.2, n), 0.01, 0.4)
    # Wheat stands in the lines it was sown in.
    s = grid(0.86, lambda x, z: (town.at("wheat", x, z) < -0.45) * (0.985 - 0.5 * L.smooth(0.35, 0.6, L.fbm(x, z, 13, 2, 240))))
    out["wheat"] = rows(s, lambda n: u(0.88, 1.1, n), 0.02, 0.6)
    walls = lambda x, z: np.exp(-(((np.minimum(town.at("house", x, z), np.abs(town.at("garden", x, z))) - 0.7) / 0.35) ** 2))
    out["nettles"] = rows(grid(0.7, lambda x, z: 0.30 * dry(x, z) * walls(x, z) * L.smooth(0.0, 0.4, L.fbm(x, z, 7, 2, 250)) * (town.at("street", x, z) > 1.6) * (green(x, z) < 0.3)), lambda n: u(0.6, 1.1, n), 0.01, 0.4)
    ring = lambda x, z: np.exp(-(((town.at("pond", x, z) + 0.5) / 0.4) ** 2)) * L.smooth(0.1, 0.4, L.noise(x, z, 6, 260)) * (z < town.POND[1] + 1)
    brook = lambda x, z: tame(x, z) * np.exp(-(((banks(x, z) - 0.2) / 0.45) ** 2)) * L.smooth(0.1, 0.5, L.noise(x, z, 13, 262)) * (np.hypot(x - 12, z - 352) > 8) * (np.hypot(x - town.BRIDGE[0], z - town.BRIDGE[1]) > 5)
    out["reeds"] = rows(grid(0.45, lambda x, z: 0.6 * np.maximum(ring(x, z), brook(x, z))), lambda n: u(0.6, 1.1, n), 0.05)

    # --- by hand
    for kit, x, z, yaw in town.THINGS:
        lean = kit in ("cart", "wagon", "haystack", "midden", "trough", "plough", "table", "sacks", "crates", "barrels")
        r = rows(np.array([[x, z]], float), 1.0, 0.0, 0.9 if lean else 0.0, yaw=np.array([yaw]))
        if kit == "bridge":
            r[:, 1] = L.water(z) + 1.3
        add(out, kit, r)
    for kit, x, z, yaw in town.BUILDINGS:
        add(out, kit, rows(np.array([[x, z]], float), 1.0, 0.0, 0.0, yaw=np.array([yaw])))
    graves = L.scatter(rng, 2.3, (-139, 371, -100, 404), lambda x, z: 0.42 * (town.at("churchyard", x, z) < -1.3) * (town.at("house", x, z) > 1.6) * (np.hypot((x + 113) / 0.6, z - 400) > 6) * (np.hypot((x + 113) / 1.0, z - 397) > 3), tries=2600)
    q = rng.random(len(graves))
    for kit, k in (("gravestone_a", q < 0.4), ("gravestone_b", (q >= 0.4) & (q < 0.65)), ("cross", q >= 0.65)):
        add(out, kit, rows(graves[k], lambda n: u(0.85, 1.12, n), 0.05, 0.6, yaw=E_() + u(-0.18, 0.18, int(k.sum()))))
    clutter(out)
    # Keep the mage's tower in sight from his path.
    a = out["apple"]
    out["apple"] = a[np.hypot(a[:, 0] + 130, a[:, 2] - 354) > 9.5]
    # The sparring ring: twelve lengths of rail with one left out for a way in. Last, so that nothing else moves.
    x, z, wide = town.RING
    a = np.radians(np.arange(12) * 30 - 90 + 15)
    corners = np.c_[x + np.cos(a) * wide / np.cos(np.pi / 12), z + np.sin(a) * wide / np.cos(np.pi / 12)]
    add(out, "ring_rail", lengths(line([tuple(corners[i % 12]) for i in range(12)], 2.0)))
    add(out, "fence_post", rows(corners[11][None], 0.8, 0.0, 0.0, yaw=np.zeros(1)))
    # A length of rail has its posts at the start and in the middle, so whatever stops needs one more.
    ends = [gap_in(town.YARD, 0, 0.36, 3.2)[0]] + [points for points, _ in town.fronts()]
    for corners, _, _ in town.gardens():
        ring = gap_in(corners, 0, 0.5, 2.2)[0]
        ends.append(ring[1:-1] if len(ring) > 5 else ring)
    for points in ends:
        l = line(points)[-1]
        x, z = points[-1]
        add(out, "fence_post", np.array([[x, L.ground(x, z), z, l[2], 1.0, 0.0, 0.0, 0.37, 1.0]]))
    herb_garden(out)
    for bx, bz, yaw in town.RING_BENCHES:
        add(out, "bench", rows(np.array([[bx, bz]]), 1.0, 0.0, 0.0, yaw=np.array([yaw])))
    for kit, bx, bz, yaw in town.BUTTS:
        add(out, kit, rows(np.array([[bx, bz]]), 1.0, 0.0, 0.0, yaw=np.array([yaw])))


def herb_garden(out):
    """The herbalist's own beds, with a woven fence round them. It takes the place of whatever grew there."""
    own = np.random.default_rng(77)
    c = np.array(town.HERB_GARDEN, float)
    for kit in out:
        if not kit.startswith(("house", "mage", "fence", "lantern", "wall_lantern")):
            r = out[kit]
            tree = kit in ("apple", "birch", "oak", "linden", "willow", "bush_b", "hedge")
            out[kit] = r[town.at("herb_garden", r[:, 0], r[:, 2]) > (2.6 if tree else 0.15)]
    ring, _, _ = gap_in([tuple(p) for p in c], 0, 0.5, 2.0)
    add(out, "fence_wattle", lengths(line(ring, 3.0)))
    across, deep = c[1] - c[0], c[3] - c[0]
    w, d = np.hypot(*across), np.hypot(*deep)
    yaw = np.arctan2(-across[1], across[0])
    cos, sin = np.cos(yaw), -np.sin(yaw)
    grown = ["herbs", "flowers_b", "herbs", "flowers_a", "herbs", "clover"]
    for i in range(2):
        for j in range(3):
            x, z = c[0] + across * (0.27 + 0.46 * i) + deep * (2.1 + 2.15 * j) / d
            bed = rows(np.array([[x, z]]), 1.0, 0.0, 0.0, yaw=np.array([yaw]))
            add(out, "bed_a" if (i + j) % 2 else "bed_b", bed)
            kind = grown[i * 3 + j]
            g = np.array([(a, b) for a in np.arange(-1.15, 1.2, 0.38) for b in (-0.3, 0.02, 0.32)]) + own.uniform(-0.06, 0.06, (21, 2))
            p = np.c_[x + g[:, 0] * cos - g[:, 1] * sin, z + g[:, 0] * sin + g[:, 1] * cos]
            r = rows(p, 1.0, -0.2, 0.0)
            r[:, 4] = own.uniform(0.75, 1.15, len(r))
            add(out, kind, r)


def E_():
    return np.pi / 2


def clutter(out):
    """The odds and ends that gather round houses."""
    side = [("woodpile", 0.62), ("barrel", 0.55), ("bucket", 0.6), ("basket", 0.35), ("chopping", 0.4), ("bench", 0.4), ("barrels", 0.25), ("crates", 0.28), ("laundry", 0.42), ("ladder", 0.22), ("sacks", 0.2), ("crate", 0.4)]
    for i, (kit, x, z, yaw) in enumerate(town.BUILDINGS):
        if kit in ("shed", "coop", "church", "smithy", "mage_house", "barn_a", "barn_b", "stable", "mill"):
            continue
        w, d = town.SIZES[kit]
        c, s = np.cos(yaw), np.sin(yaw)
        spot = lambda a, b: (x + c * a + s * b, z - s * a + c * b)
        taken = [(0.0, d + 0.8, 1.7)]  # the door
        for name, chance in side:
            if kit == "inn" and name in ("laundry", "chopping", "ladder", "bench"):
                continue
            if rng.random() > chance:
                continue
            for _ in range(24):
                wide = {"woodpile": 1.7, "laundry": 2.3, "barrels": 0.9, "crates": 0.8, "chopping": 1.0, "bench": 0.9, "sacks": 0.7}.get(name, 0.5)
                out_ = {"laundry": 2.6, "chopping": 2.0, "ladder": 0.25}.get(name, 0.62)
                face = rng.integers(4)
                if face == 0:
                    a, b, turn = u(-w + wide, w - wide), d + out_, 0.0
                elif face == 1:
                    a, b, turn = u(-w + wide, w - wide), -d - out_, np.pi
                else:
                    q = 1 if face == 2 else -1
                    a, b, turn = q * (w + out_), u(-d + min(wide, d - 0.1), d - min(wide, d - 0.1)), q * np.pi / 2
                px, pz = spot(a, b)
                if any(np.hypot(a - p, b - r) < q + wide for p, r, q in taken) or town.at("street", px, pz) < 0.6 or town.at("garden", px, pz) < 0.4:
                    continue
                if any(np.hypot(px - t[1], pz - t[2]) < 1.6 for t in town.THINGS):
                    continue
                taken.append((a, b, wide))
                add(out, name, rows(np.array([[px, pz]]), 1.0, 0.0, 0.5, yaw=np.array([yaw + turn + u(-0.12, 0.12)])))
                break


def cover(x, z):
    """What the crops and long grass look like from too far off to draw them: colours, and how much of each."""
    town_ = tame(x, z)
    wheat = L.smooth(0.0, -0.8, np.minimum(town.at("wheat", x, z), hill.at("wheat", x, z)))
    bare = np.minimum.reduce([town.at(k, x, z) for k in ("street", "house", "garden", "yard", "soil", "stubble", "wheat")] + [hill.at(k, x, z) for k in ("street", "house", "square", "soil", "stubble", "wheat")])
    bare = np.minimum(bare, hill.at("keep", x, z) + 1)
    short = town.at("graze", x, z, 0) * (town.at("paddock", x, z) < 0)
    lush = L.smooth(-0.35, 0.45, L.fbm(x, z, 21, 3, 95))
    long_ = town_ * L.smooth(0.2, 1.5, bare) * (1 - 0.8 * short) * (0.3 + 0.7 * lush) * (town.at("pond", x, z) > 0)
    turf = town_ * L.smooth(0.0, 0.8, bare) * (town.at("pond", x, z) > 0)
    # Over the lake's bed there is nothing to see of all that.
    dry = south.at("lake", x, z) > 0
    red = south.meadow(x, z) * dry
    return [((0.066, 0.092, 0.026), 0.5 * turf * dry), ((0.105, 0.115, 0.036), 0.45 * long_ * dry), ((0.30, 0.205, 0.070), 0.9 * wheat), ((0.36, 0.030, 0.014), 0.55 * red)]


def key():
    here = Path(__file__).parent
    return hashlib.md5(b"".join((here / f).read_bytes() for f in ("land.py", "town.py", "south.py", "hill.py", "place.py"))).hexdigest()


def remembered():
    """What `everything` gives, kept until the land, the town or this file changes."""
    f = Path(__file__).parent / "cache" / f"place_{key()}.npz"
    if not f.exists():
        for old in f.parent.glob("place_*.npz"):
            old.unlink()
        np.savez(f, **everything())
    return dict(np.load(f))


if __name__ == "__main__":
    import time

    t = time.time()
    for k, v in everything().items():
        print("%-10s %6d" % (k, len(v)))
    print("%.0f s" % (time.time() - t))
