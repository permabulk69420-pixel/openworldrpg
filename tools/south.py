"""South of the town: the road goes on through a wood and comes out by a lake, with a meadow full of poppies above the shore,
a fisherman's hut and a jetty. Beyond the water bandits have their camp in a clearing. The road then leaves for the town on
the hill, which is in tools/hill.py.

Everything here lies between land.END and hill.BEGINS, only the road goes on. The stream runs into the lake in the north and out of it in the south.
"""

from contextlib import contextmanager
from functools import lru_cache

import cv2
import numpy as np

import hill
import land as L

S, N, E, W = 0.0, np.pi, np.pi / 2, -np.pi / 2

# The first points are the last of the town's south street, so that one runs into the other.
BEYOND = [(-73, 830), (-78, 875), (-85, 920), (-81, 965), (-67, 1005), (-53, 1045), (-46, 1095), (-46, 1160)]
TRACK = (1.0, 0.35, [(-84, 921), (-74, 917), (-63, 911.5), (-53, 909)])
# Through the old wood it winds, so that nobody sees far along it. SHORT is the road as it was when the world stopped at the lake.
SHORT = {"road": (2.3, 0.62, [(-48, 600), (-46.5, 634), (-37, 660), (-33, 686), (-43, 709), (-61, 727), (-71, 748), (-67, 772), (-64, 795)] + BEYOND), "track": TRACK}
ROADS = {"road": (*SHORT["road"][:2], SHORT["road"][2][:-1] + hill.ROAD), "track": TRACK}
# It used to run straight. Whatever was planted by chance then is still planted so, and only then changed: tools/place.py.
STRAIGHT = {"road": (2.3, 0.62, [(-48, 600), (-46, 650), (-44, 700), (-54, 745), (-67, 786)] + BEYOND), "track": TRACK}
now = dict(roads=ROADS, banks=True)
IN, OUT = 806.0, 1003.0  # where the stream meets the lake and where it leaves
SHORE = [(27, 803), (52, 811), (84, 809), (118, 822), (146, 846), (158, 878), (154, 912), (163, 944), (146, 975), (112, 990), (80, 986), (48, 1001), (14, 1006), (-12, 992), (-33, 966), (-41, 938), (-47, 910), (-38, 884), (-30, 858), (-9, 836), (4, 818)]
BASIN = (57, 905, 105, 98)  # about how big it is: middle and half sizes
MEADOW = (-41, 822, 25, 33)  # the poppies: centre and half sizes
CLEARING = (201, 918, 19)  # on the far shore, where the bandits live
# Their camp, from its fire: people/camp.gd knows the same places.
CAMP = [("campfire", 0.0, 0.0, 0.0), ("log_seat", 0.0, 2.45, 0.0), ("log_seat", -2.7, -0.6, 1.45), ("tent_a", 5.6, -3.6, -1.0), ("tent_b", -4.9, -6.3, 0.66),
        ("camp_loot", 6.3, 1.9, -1.86), ("hide_frame", -6.4, 3.6, 2.08), ("woodpile", 1.5, -7.0, 0.2)]
HUT = (-58.5, 899.5, 0.55)
THINGS = [
    ("fishing_hut", *HUT), ("net_rack", -56.0, 918.2, 0.35), ("fish_rack", -65.4, 906.6, 1.15), ("boat_upturned", -50.6, 900.2, 1.0), ("woodpile", -63.9, 896.4, 0.55 + np.pi / 2),
]
THINGS += [(kit, CLEARING[0] + a, CLEARING[1] + b, yaw) for kit, a, b, yaw in CAMP]
JETTY = (-47.9, 909.4, W + 0.10)  # the shore end; it runs out over the water
BOAT = (-37.2, 906.4, W + 0.02)
DEER = [(96, 706, 3), (-168, 800, 2), (196, 1030, 3)]

RX, RZ, RS = -260.0, 590.0, 0.25
RW, RH = 2080, int((L.Z1 + 8 - 590) / 0.25)


def _pix(points):
    p = (np.asarray(points, float) - (RX, RZ)) / RS
    return (p * 16).round().astype(np.int32).reshape(-1, 1, 2)


@lru_cache(None)
def shore():
    """The shore as a closed line, a point every metre."""
    p = np.array(SHORE, float)
    n = len(p)
    out = []
    for i in range(n):
        a, b, c, d = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
        t = np.linspace(0, 1, max(2, int(np.hypot(*(c - b)))), endpoint=False)[:, None]
        out.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3))
    return np.concatenate(out)


@lru_cache(None)
def masks():
    import town

    far = lambda m: cv2.distanceTransform((m == 0).astype(np.uint8), cv2.DIST_L2, 5) * RS
    m = {}
    x, z = np.meshgrid(RX + np.arange(RW) * RS, RZ + np.arange(RH) * RS)
    best = np.full((RH, RW), 99.0, np.float32)
    centre, wet = best.copy(), np.zeros((RH, RW), np.float32)
    for half, much, way in now['roads'].values():
        line = np.zeros((RH, RW), np.uint8)
        cv2.polylines(line, [_pix(town.smooth_way(way))], False, 255, 1, cv2.LINE_AA, 4)
        d = far(line > 60) - half
        wet = np.where(d < best, much, wet)
        centre = np.where(d < best, d + half, centre)
        best = np.minimum(best, d)
    m["road"], m["centre"], m["wet"] = best, centre, cv2.GaussianBlur(wet, (0, 0), 12)
    a = np.zeros((RH, RW), np.uint8)
    cv2.fillPoly(a, [_pix(shore())], 255, cv2.LINE_8, 4)
    inner = cv2.distanceTransform((a > 0).astype(np.uint8), cv2.DIST_L2, 5) * RS
    # Little bays and points along it, but not where the jetty stands.
    calm = L.smooth(8, 26, np.hypot(x - JETTY[0], z - JETTY[1]))
    m["lake"] = (far(a) - inner + calm * (2.6 * L.fbm(x, z, 19, 3, 400) + 0.5 * L.fbm(x, z, 4.5, 2, 405))).astype(np.float32)
    return m


@contextmanager
def before():
    """The land as it was before the old wood."""
    def forget():
        masks.cache_clear()
        L.core.cache_clear()

    now.update(roads=STRAIGHT, banks=False)
    forget()
    try:
        yield
    finally:
        now.update(roads=ROADS, banks=True)
        forget()


def old_wood(x, z):
    """1 in the wood of old trees between the town and the lake, and how far the road is."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    d = at("centre", x, z)
    d = d + 5 * L.fbm(x, z, 30, 2, 505)
    return L.smooth(618, 640, z) * (1 - L.smooth(776, 794, z)) * (1 - L.smooth(70, 88, d)), at("centre", x, z)


def at(name, x, z, outside=99.0):
    u, v = np.broadcast_arrays((np.asarray(x, float) - RX) / RS, (np.asarray(z, float) - RZ) / RS)
    mask = masks()[name].astype(np.float32)
    fu, fv, parts = u.ravel().astype(np.float32), v.ravel().astype(np.float32), []
    for i in range(0, fu.size, 30000):
        parts.append(cv2.remap(mask, fu[i : i + 30000].reshape(-1, 1), fv[i : i + 30000].reshape(-1, 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=outside).ravel())
    return (np.concatenate(parts) if parts else np.zeros(0)).reshape(u.shape).astype(float)


def level():
    return float(L.water(IN + 20))


def meadow(x, z):
    """1 where the poppies stand thickest."""
    d = np.hypot((x - MEADOW[0]) / MEADOW[2], (z - MEADOW[1]) / MEADOW[3])
    return L.smooth(1.12, 0.62, d + 0.24 * L.fbm(x, z, 13, 3, 410))


def open_land(x, z):
    """1 where no wood stands: the road, the meadows by the lake, the fisherman's place and the clearing across the water."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    if not z.size or np.max(z) < L.END - 2:
        return np.zeros(np.broadcast(x, z).shape)
    n = 9 * L.fbm(x, z, 41, 3, 420) + 3 * L.fbm(x, z, 13, 2, 424)
    lake = at("lake", x, z)
    # Wide on the side of the road and narrow across the water, where the wood comes down to it.
    west = L.smooth(22, -34, x)
    rim = 1 - L.smooth(-4, 4, lake - (7 + 21 * west) + n)
    road = 1 - L.smooth(-1.5, 2.5, at("road", x, z) - 3.2 + 0.35 * n)
    field = 1 - L.smooth(-5, 5, 26 * (np.hypot((x + 45) / 34, (z - 825) / 47) - 1) + 0.7 * n)
    camp = 1 - L.smooth(-3, 3, np.hypot(x - CLEARING[0], z - CLEARING[1]) - CLEARING[2] + 0.5 * n)
    # A bay where the road leaves the wood, so that the lake comes into sight all at once.
    out = np.maximum.reduce([rim, road, field, camp])
    return out * L.smooth(L.END - 2, L.END + 10, z)


# --- the ground ----------------------------------------------------------------------------


def shape(x, z, h):
    if np.max(z) < 600:
        return h
    pick = z[:, 0] > 592
    X, Z, H = x[pick], z[pick], h[pick].copy()
    lake, top = at("lake", X, Z), level()
    if now["banks"]:
        # The road through the old wood goes over a rise, and then between banks.
        wood, off = old_wood(X, Z)
        out = L.near_stream(X, Z)[0]
        H += 2.7 * np.exp(-(((Z - 654) / 14) ** 2)) * (1 - L.smooth(34, 72, off)) * L.smooth(8, 24, out)
        lump = np.clip(0.72 + 0.9 * L.fbm(X, Z, 21, 3, 510), 0.05, 1.5)
        H += wood * 2.3 * lump * L.smooth(3.4, 10.0, off) * (1 - L.smooth(16, 38, off)) * L.smooth(5, 16, out)
    # The land comes down to it: a gentle meadow on the road's side, steeper across the water.
    west = L.smooth(30, -30, X)
    rise = 0.10 + (0.055 + 0.075 * (1 - west)) * np.maximum(lake, 0) + 0.0011 * (1 - 0.6 * west) * np.maximum(lake, 0) ** 2
    rise += 0.22 * L.fbm(X, Z, 11, 3, 430) * L.smooth(2, 14, lake)
    k = 1 - L.smooth(16, 74, lake)
    H = H * (1 - k) + np.minimum(top + rise, np.maximum(H, top + 0.4 * rise)) * k
    # Nowhere lower than the water that it holds.
    least = top + 0.10 * L.smooth(0, 2.5, lake)
    if not hill.now["old"]:
        # But south of it the land goes on down with the river, which finds its way out.
        least = least - 60 * L.smooth(3, 24, lake) * L.smooth(985, 1012, Z)
        out_, along = L.near_stream(X, Z)
        k = (1 - L.smooth(0.6, 6.5, out_ - L.width(along))) * L.smooth(996, 1008, Z)
        H = H * (1 - k) + np.minimum(H, h[pick]) * k
        least = least - 60 * k
    H = np.maximum(H, least) * (lake > 0) + H * (lake <= 0)
    deep = np.maximum(-lake, 0)
    # Round the jetty one can always stand.
    c, s = np.cos(JETTY[2]), np.sin(JETTY[2])
    along = np.clip(-(X - JETTY[0]) * s - (Z - JETTY[1]) * c, 0, 13)
    off = np.hypot(X - JETTY[0] + along * s, Z - JETTY[1] + along * c)
    bed = top - 0.05 - 0.105 * np.minimum(deep, 12) - 2.6 * L.smooth(11, 40, deep) - 0.10 * L.fbm(X, Z, 6, 3, 434) * L.smooth(1, 6, deep)
    bed = np.maximum(bed, top - 0.95 - 0.25 * np.maximum(off - 5, 0))
    j = 1 - L.smooth(-0.6, 0.6, lake)
    H = H * (1 - j) + bed * j
    # The bank is built up to the deck of the jetty.
    back = (X - JETTY[0]) * s + (Z - JETTY[1]) * c
    side = np.abs((X - JETTY[0]) * c - (Z - JETTY[1]) * s)
    k = (1 - L.smooth(0.9, 3.0, side)) * (1 - L.smooth(1.5, 8.0, back)) * L.smooth(-1.6, -0.1, back)
    H = np.maximum(H, H * (1 - k) + (top + 0.43) * k)
    # The road is worn down between the wheels, and evened out across.
    road = at("road", X, Z)
    south = L.smooth(645, 655, Z)
    H -= 0.16 * (1 - L.smooth(-1.2, 0.8, road)) * south
    for kit, tx, tz, *_ in THINGS:
        wide = {"fishing_hut": 3.2, "net_rack": 2.4, "boat_upturned": 1.8, "tent_a": 2.3, "tent_b": 1.9, "campfire": 1.5}.get(kit, 1.2)
        near = (np.abs(X - tx) < wide + 4) & (np.abs(Z - tz) < wide + 4)
        d = np.hypot(X[near] - tx, Z[near] - tz)
        m = 1 - L.smooth(wide, wide + 2.6, d)
        H[near] = H[near] * (1 - m) + H[near][d < 1.3].mean() * m
    out = h.copy()
    out[pick] = H
    return out


def layers(x, z, w, out, n1, n2):
    """Paint this land over the forest's. Columns are in the order of land.LAYERS."""
    if np.max(z) < L.END - 40:
        return w
    I = {k: i for i, k in enumerate(L.LAYERS)}
    put = lambda name, k: w.__setitem__(..., w * (1 - k)[..., None]) or w.__setitem__((..., I[name]), w[..., I[name]] + k)
    w /= w.sum(-1, keepdims=True)
    open_, lake = open_land(x, z), at("lake", x, z)
    bank = 1 - L.smooth(0.2, 1.8, np.minimum(out, lake) + 0.9 * n1)
    put("meadow", open_ * (1 - bank))
    lush = L.smooth(0.0, 0.55, n2 + 0.7 * np.exp(-((lake / 16) ** 2)) - 0.12)
    put("grass", open_ * (1 - bank) * 0.85 * lush)
    # Moss lies thick under the old trees.
    wood, _ = old_wood(x, z)
    put("moss", (1 - open_) * wood * L.smooth(-0.55, 0.1, n1 + 0.5 * n2) * 0.86 * L.smooth(0.3, 2.2, at("road", x, z)))
    # The wood's floor by the water is mossy.
    put("moss", (1 - open_) * np.exp(-((np.maximum(lake, 0) / 20) ** 2)) * L.smooth(-0.3, 0.3, n1) * 0.6)
    # Shingle where the waves come in, and mud among the reeds and further out.
    beach = L.smooth(-0.05, 0.35, L.fbm(x, z, 34, 2, 440) + 0.55 * np.exp(-(((x - JETTY[0]) / 20) ** 2 + ((z - JETTY[1]) / 16) ** 2)))
    wet = 1 - L.smooth(-0.2, 1.7 + 1.6 * beach, lake + 0.8 * n1)
    put("mud", wet * 0.95)
    put("pebbles", wet * beach * L.smooth(-9, -5, lake) * 0.95)
    # Trodden before the hut and round the racks.
    spot = np.minimum.reduce([np.hypot(x - HUT[0] - 1.6, z - HUT[1] - 2.6) - 3.6, np.hypot(x - JETTY[0] + 2.5, z - JETTY[1]) - 2.6, np.hypot(x + 56, z - 916.5) - 2.8,
                              np.hypot(x - CLEARING[0] + 0.4, z - CLEARING[1] - 0.6) - 4.0, np.hypot(x - CLEARING[0] - 4.6, z - CLEARING[1] + 2.6) - 1.7, np.hypot(x - CLEARING[0] + 4.0, z - CLEARING[1] + 4.9) - 1.5])
    put("dirt", (1 - L.smooth(-0.6, 1.8, spot + 1.3 * n1)) * (lake > 0) * 0.9)
    south = L.smooth(640, 642, z)  # from where the town stops painting its street
    road = at("road", x, z) + 0.9 * n1
    soft = at("wet", x, z, 0)
    put("dirt", (1 - L.smooth(-0.6, 0.9, road)) * south)
    put("mud", (1 - L.smooth(-1.0, 0.4, road)) * L.smooth(0.0, 0.6, n2 * 0.9 + n1 * 0.6 + soft * 0.9 - 0.42) * south)
    mid = at("centre", x, z)
    put("grass", np.exp(-((mid / 0.34) ** 2)) * L.smooth(0.75, 0.3, soft) * L.smooth(-0.35, 0.25, n2 + 0.5 * n1) * south)
    put("mud", np.exp(-(((mid - 0.74 - 0.16 * n1) / 0.21) ** 2)) * L.smooth(-0.55, 0.1, n2 + 0.6 * soft) * 0.95 * south)
    return w


if __name__ == "__main__":
    from PIL import Image

    col = np.array([[0.36, 0.26, 0.17], [0.25, 0.33, 0.12], [0.33, 0.45, 0.18], [0.45, 0.36, 0.25], [0.5, 0.5, 0.48], [0.42, 0.42, 0.4], [0.47, 0.5, 0.25], [0.3, 0.22, 0.16], [0.56, 0.48, 0.36], [0.55, 0.53, 0.5], [0.33, 0.22, 0.14], [0.75, 0.65, 0.4]])
    x, z = np.meshgrid(np.arange(-256, 256, 0.5), np.arange(560, L.Z1, 0.5))
    w, h = L.layers(x, z), L.ground(x, z)
    _, gx = np.gradient(h, 0.5)
    im = ((w @ col) * (0.75 - 1.1 * gx).clip(0.3, 1.3)[..., None]).clip(0, 1)
    im[L.clearing(x, z) < 0.4] *= 0.6
    d, along = L.near_stream(x, z)
    im[(d < L.width(along)) & (at("lake", x, z) > 0)] = (0.15, 0.3, 0.4)
    deep = level() - h
    im[(at("lake", x, z) < 0) & (deep > 0)] = (0.18, 0.36, 0.44)
    im[(at("lake", x, z) < 0) & (deep > 1.15)] = (0.10, 0.24, 0.34)
    im = im * (1 - 0.55 * (z < 1e9)[..., None] * meadow(x, z)[..., None]) + 0.55 * meadow(x, z)[..., None] * (0.75, 0.12, 0.06)
    im = (im * 255).astype(np.uint8)
    for v in np.arange(-60, 60, 2.0):
        im[np.abs(h - v) < 0.035] = im[np.abs(h - v) < 0.035] * 0.6 + 60
    for k, tx, tz, *_ in THINGS + [("jetty", *JETTY), ("boat", *BOAT)]:
        cv2.circle(im, (int((tx + 256) * 2), int((tz - 560) * 2)), 4, (255, 60, 200), -1, cv2.LINE_AA)
    Image.fromarray(im).save("/tmp/south.png")
    print("level", level(), "deepest", deep[at("lake", x, z) < 0].max())
