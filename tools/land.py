"""The shape of the land and where everything stands. Heights are metres; north is -Z.

The world is a grid of 64 m chunks, from CX[0], CZ[0] up to but not including CX[1], CZ[1]. The hills
and mountains outside it are only ever seen from afar. To make the world bigger, widen those
ranges and run tools/build.sh. The town and its fields, south of the forest, are in tools/town.py, the lake beyond them
in tools/south.py, and the walled town on its hill, south of that, in tools/hill.py.
"""

from functools import lru_cache

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

SEED = 7
CHUNK = 64
CX, CZ = (-4, 4), (-4, 26)
X0, X1, Z0, Z1 = CX[0] * CHUNK, CX[1] * CHUNK, CZ[0] * CHUNK, CZ[1] * CHUNK
END = 640  # where the land of the town stops and that of the lake begins
FAR = 3072
GLADE = (-13.0, 38.0)  # a clearing by the stream, with a view north up the valley


def sun_at(angle):
    """The way to the sun (or the moon) on its path, in degrees: 0 rises in the east, 90 stands in the south, 180 sets in the west."""
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    way = np.array([c, 0.87 * s, 0.5 * s**4])
    return way / np.linalg.norm(way)


# Where on it the shadows are baked. The game slides from one to the next: world/day.gd
SUNS = (42.0, 90.0, 138.0, 19.5, 160.5)
START = (-47.0, 239.5)  # where the path leaves the forest, looking south over the town


def outside(x, z):
    """How far a place is from the line down the middle of the world."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    # South of the town it goes on past the lake. The two run into each other, so that nothing moves in the town.
    on = smooth(END, 780, z)
    r = np.hypot(x, z - np.clip(z, 0, 380)) * (1 - on) + np.hypot(x, z - np.clip(z, 0, 1010)) * on
    import hill

    if hill.now["old"]:
        return r
    # And further still, to the town on its hill.
    on = smooth(1030, 1160, z)
    return r * (1 - on) + np.hypot(x, z - np.clip(z, 0, 1540)) * on

# --- noise -------------------------------------------------------------------------------


@lru_cache(None)
def _lattice(seed):
    a = np.random.default_rng(SEED * 1000 + seed).random((256, 256)) * 2 * np.pi
    return np.cos(a).astype(np.float32), np.sin(a).astype(np.float32)


def noise(x, z, size, seed=0):
    """Smooth gradient noise, about -1 to 1, with bumps `size` metres across. Each seed has its own turn."""
    gx, gz = _lattice(seed)
    c, s = np.cos(seed * 1.9 + 0.5), np.sin(seed * 1.9 + 0.5)
    x, z = np.asarray(x, float), np.asarray(z, float)
    u, v = (c * x - s * z) / size + 71.3, (s * x + c * z) / size + 37.9
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    a, b = u - i, v - j
    f, g = a * a * a * (a * (a * 6 - 15) + 10), b * b * b * (b * (b * 6 - 15) + 10)
    at = lambda m, n: gx[(j + n) & 255, (i + m) & 255] * (a - m) + gz[(j + n) & 255, (i + m) & 255] * (b - n)
    return 1.5 * ((at(0, 0) * (1 - f) + at(1, 0) * f) * (1 - g) + (at(0, 1) * (1 - f) + at(1, 1) * f) * g)


def fbm(x, z, size, octaves, seed=0, gain=0.5):
    out, amp, total = 0.0, 1.0, 0.0
    for k in range(octaves):
        out = out + amp * noise(x, z, size / 2.03**k, seed + k)
        total += amp
        amp *= gain
    return out / total * 1.35


def ridged(x, z, size, octaves, seed=0):
    out, amp, total, last = 0.0, 1.0, 0.0, 1.0
    for k in range(octaves):
        r = (1 - np.abs(noise(x, z, size / 2.1**k, seed + k)) * 1.5).clip(0, 1) ** 2
        out = out + amp * r * last
        last = r.clip(0.25, 1)
        total += amp
        amp *= 0.52
    return out / total


def smooth(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# --- stream and path -----------------------------------------------------------------------


def stream(z):
    import hill

    z = np.asarray(z, float)
    return hill.river(z, 17 * np.sin(z / 58 + 0.7) + 7 * np.sin(z / 23.0 + 2.0) + 0.02 * z)


def width(z):
    """Half the width of the water."""
    import hill

    w = 2.1 + 0.7 * np.sin(np.asarray(z) / 17.0) + 0.4 * np.sin(np.asarray(z) / 7.3 + 1)
    return w if hill.now["old"] else w + 1.1 * smooth(1150, 1260, np.asarray(z, float))


def water(z):
    """Its surface, falling southwards in small steps."""
    import south

    # The lake lies still, and below it the stream goes on where it left off.
    z = np.asarray(z, float)
    z = np.minimum(z, south.IN + 8) + np.maximum(z - south.OUT + 6, 0)
    s = z / 27.0
    return 0.5 - z * 0.034 - 0.32 * (smooth(0.35, 0.65, s - np.floor(s)) + np.floor(s) - s + 0.5)


def path(z):
    """A trodden way that wanders along the west bank and crosses at the ford (z = -96)."""
    z = np.asarray(z, float)
    side = -9.5 - 5 * np.sin(z / 41 + 0.4) - 3 * np.sin(z / 19 + 2)
    east = 8.5 + 4 * np.sin(z / 37)
    k = smooth(-86, -106, z)
    return stream(z) + side * (1 - k) + east * k


@lru_cache(None)
def _lines():
    z = np.arange(Z0 - 80, Z1 + 80, 0.5)
    return cKDTree(np.c_[stream(z), z]), cKDTree(np.c_[path(z), z]), z


def near_stream(x, z):
    """Distance to the middle of the stream and how far down it that is."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    tree, _, line = _lines()
    d, i = tree.query(np.c_[x.ravel(), z.ravel()], workers=2)
    return d.reshape(x.shape), line[i].reshape(x.shape)


def near_path(x, z):
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    _, tree, line = _lines()
    d, i = tree.query(np.c_[x.ravel(), z.ravel()], workers=2)
    return d.reshape(x.shape)


# --- heights -------------------------------------------------------------------------------


def mountains(x, z):
    """Everything that rises beyond the valley."""
    r = outside(x, z)
    wx = x + 140 * fbm(x, z, 700, 3, 60)
    wz = z + 140 * fbm(x, z, 700, 3, 66)
    grow = smooth(230, 1500, r)
    h = grow * (120 + 330 * ridged(wx, wz, 1150, 7, 20)) + smooth(300, 900, r) * 45 * fbm(x, z, 260, 5, 40)
    # The one you can always see, up the valley.
    d = np.sqrt(((wx - 130) / 1.25) ** 2 + (wz + 2050) ** 2 + 170**2)
    peak = np.clip(1 - d / 1400, 0, 1) ** 1.25
    h = h + peak * (940 + 520 * (ridged(wx, wz, 700, 7, 30) - 0.4))
    # The valley itself runs on north and south between them.
    gap = np.exp(-((x - stream(np.clip(z, -900, 900))) / (90 + 0.22 * np.abs(z))) ** 2) * smooth(-1500, -700, z)
    return h * (1 - 0.86 * gap)


@lru_cache(None)
def far():
    """Heights of the whole valley on a coarse grid, with the mountains worn down by rain."""
    import native

    a = np.arange(-FAR, FAR + 1, 12.0)
    x, z = np.meshgrid(a, a)
    h = height(x, z).astype(np.float32)
    worn = np.clip(native.rain(h, 12.0, 420000), h - 80, h + 60)
    k = smooth(330, 700, outside(x, z))
    return a, h * (1 - k) + worn * k


def height(x, z):
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    inside = np.clip(z, Z0 - 70, Z1 + 70)
    d, along = near_stream(x, inside)
    w = width(along)
    # Which bit of the stream is nearest jumps about far from it. The land must not.
    along = along + (inside - along) * smooth(8, 45, d)
    level = water(along) - (z - inside) * 0.03
    # South of the forest the valley floor opens out for the town and its fields.
    wide = smooth(175, 290, z)
    out = d - w
    # Bed, banks, the flat beside it, then the valley sides.
    h = np.where(out < 0, -0.42 - 0.12 * np.clip(-out, 0, 2), 0.0)
    h = h + 0.95 * smooth(-0.9, 2.6, out + 0.7 * noise(x, z, 4.2, 3)) - 0.28
    h = h + 2.4 * smooth(4, 34, out) + 0.0009 * np.clip(out - 26 - 170 * wide, 0, 230) ** 2.02 + 0.011 * wide * np.clip(out - 30, 0, 170)
    lumps = smooth(2.5, 16, out)
    h = h + lumps * ((0.95 - 0.62 * wide) * fbm(x, z, 17, 4, 5) + (3.2 - 2.1 * wide) * smooth(20, 90, out) * fbm(x, z, 62, 4, 11))
    h = h + 0.07 * fbm(x, z, 2.6, 2, 15) * smooth(0, 3, out)
    # Rocky shoulders on the higher ground.
    crag = smooth(0.15, 0.75, fbm(x, z, 44, 3, 17)) * smooth(40, 85, out) * (1 - wide)
    h = h + crag * 3.4 * (0.7 + 0.5 * noise(x, z, 9, 19))
    p = near_path(x, inside)
    # The path is worn in and evened out.
    h = h - 0.13 * np.exp(-((p / 0.85) ** 2)) * smooth(0.2, 1.6, out) * (1 - wide)
    c = np.hypot(x - GLADE[0], z - GLADE[1])
    flat = 1.0 - smooth(5, 15, c)
    h = h * (1 - 0.6 * flat * smooth(1.5, 4, out)) + 0.6 * flat * smooth(1.5, 4, out) * 1.35
    return level + h + mountains(x, z)


@lru_cache(None)
def core(step=0.5):
    """Heights of the walkable land on a grid, with a margin of 8 m all round."""
    import hill
    import south
    import town

    ax, az = np.arange(X0 - 8, X1 + 8 + step / 2, step), np.arange(Z0 - 8, Z1 + 8 + step / 2, step)
    x, z = np.meshgrid(ax, az)
    return ax, az, hill.shape(x, z, south.shape(x, z, town.level(x, z, height(x, z))))


def ground(x, z):
    """Height between the posts of that grid, as the terrain mesh has it."""
    ax, az, h = core()
    u = (np.asarray(x) - ax[0]) / (ax[1] - ax[0])
    v = (np.asarray(z) - az[0]) / (az[1] - az[0])
    return ndimage.map_coordinates(h, [np.ravel(v), np.ravel(u)], order=1).reshape(np.shape(u))


def slope(x, z):
    e = 0.7
    return np.hypot(ground(x + e, z) - ground(x - e, z), ground(x, z + e) - ground(x, z - e)) / (2 * e)


def clearing(x, z):
    """1 in the open places, 0 under the trees."""
    import hill
    import south
    import town

    c = np.hypot(x - GLADE[0], (z - GLADE[1]) / 1.25)
    k = 1 - smooth(11, 19, c + 3.5 * noise(x, z, 9, 70))
    # The view up the valley from there.
    ahead = np.clip((GLADE[1] - z) / 150, 0, 1)
    lane = 1 - smooth(5 + 9 * ahead, 9 + 12 * ahead, np.abs(x - (GLADE[0] + (stream(z) - GLADE[0]) * smooth(0, 0.35, ahead))))
    k = np.maximum(k, lane * ((z < GLADE[1]) & (z > GLADE[1] - 150)))
    glade = smooth(0.46, 0.62, fbm(x, z, 74, 3, 80))
    return np.maximum.reduce([k, glade, town.open_land(x, z), south.open_land(x, z), hill.open_land(x, z)])


# --- what grows where ----------------------------------------------------------------------


LAYERS = ("needles", "moss", "grass", "path", "pebbles", "rock", "meadow", "mud", "dirt", "cobble", "soil", "straw")


def layers(x, z):
    """How much of each ground layer there is, in the order of LAYERS."""
    import hill
    import south
    import town

    d, along = near_stream(x, z)
    out = d - width(along)
    s = slope(x, z)
    p = near_path(x, z)
    open_ = clearing(x, z)
    n1, n2 = fbm(x, z, 7.5, 4, 90), fbm(x, z, 21, 3, 95)
    moss = smooth(-0.05, 0.35, n1 * 0.8 + n2 * 0.7 + 0.35 * np.exp(-((out - 4) / 9) ** 2))
    grass = smooth(0.35, 0.75, open_ + 0.45 * n1)
    trod = np.exp(-(((p + 0.35 * n1) / 0.8) ** 4)) * (1 - smooth(214, 226, z))
    pebbles = 1 - smooth(0.1, 1.5, out + 0.9 * n1)
    rock = smooth(0.62, 0.95, s + 0.25 * n1)
    w = np.stack([np.ones_like(moss), moss * 1.1, grass * 1.5, trod * 4, pebbles * 9, rock * 5], -1)
    w[..., 0] *= (1 - 0.75 * grass) * (1 - 0.6 * moss)
    w[..., 1] *= 1 - 0.55 * grass
    w = np.concatenate([w, np.zeros(w.shape[:-1] + (6,))], -1)
    w = town.layers(x, z, w, out, n1, n2)
    w = south.layers(x, z, w, out, n1, n2)
    w = hill.layers(x, z, w, out, n1, n2)
    return w / w.sum(-1, keepdims=True)


def scatter(rng, gap, bounds, keep, tries=None):
    """Points at least `gap` apart (a number, or a function of place). `keep` gives the chance at each."""
    x0, z0, x1, z1 = bounds
    least = gap if np.isscalar(gap) else 0.5
    n = int((x1 - x0) * (z1 - z0) / (least * least) * 3.2) if tries is None else tries
    p = np.c_[rng.uniform(x0, x1, n), rng.uniform(z0, z1, n)]
    p = p[rng.random(n) < keep(p[:, 0], p[:, 1])]
    g = np.full(len(p), gap, float) if np.isscalar(gap) else gap(p[:, 0], p[:, 1])
    cell = max(g.max() if len(g) else 1, 0.1)
    grid, out = {}, []
    for i, (x, z) in enumerate(p):
        c = (int(x // cell), int(z // cell))
        ok = True
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for j in grid.get((c[0] + a, c[1] + b), ()):
                    if (p[j, 0] - x) ** 2 + (p[j, 1] - z) ** 2 < (0.5 * (g[i] + g[j])) ** 2:
                        ok = False
                        break
        if ok:
            grid.setdefault(c, []).append(i)
            out.append(i)
    return p[out]
