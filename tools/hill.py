"""The second town, on a hill south of the lake: walls with one main gate and a small one, a street up to a market square with
long houses round it, and the keep of whoever rules here behind a wall of its own, over a steep drop to the river.

Everything here lies south of BEGINS. The town is planned in metres from the middle of its square, AT, with south as +Z, as
everything else is. The road from the lake is one with south.py's.
"""

import math
import random
from contextlib import contextmanager
from functools import lru_cache

import cv2
import numpy as np
from scipy.interpolate import PchipInterpolator

import land as L

BEGINS = 1088.0  # where the land of the lake stops
LAKE_CHUNKS = 17
now = dict(old=False)
AT = (72.0, 1476.0)
S, N, E, W = 0.0, np.pi, np.pi / 2, -np.pi / 2

# --- the plan ------------------------------------------------------------------------------

BRIDGE = (0.0, 1138.0, -0.60)  # its long axis is X, turned to lie along the road
# The road, from where the lake's stops. It crosses the river, goes through a wood and over a rise, and then the town is there.
ROAD = [(-44, 1104), (-26, 1121), BRIDGE[:2], (27, 1156), (47, 1183), (52, 1213), (44, 1242), (47, 1272), (62, 1304), (71, 1340), (72, 1372), (72, 1393)]
RISE = (45, 1243)  # from up here one sees the town
# Where the river goes: z and x. North of that it runs as it always did.
COURSE = [(1084, 24.2), (1108, 20.0), (1128, 8.5), (1148, -8.5), (1172, -29), (1205, -47), (1255, -56), (1320, -51), (1390, -47), (1460, -49), (1510, -37), (1552, -8), (1590, 42), (1626, 104), (1664, 176), (1700, 236), (1760, 330)]

# Towers, from the main gate round by the east. The first ten are the town's, the rest stand at the corners of the keep.
GATE = (0.0, -80.0)
TOWERS = [(34, -73), (61, -53), (75, -22), (73, 31), (54, 53), (-55, 45), (-70, 18), (-72, -14), (-59, -48), (-33, -72)]
KEEP = [(-33, 50), (43, 53), (52, 77), (35, 99), (3, 107), (-25, 97), (-38, 74)]
KEEP_GATE = (6.0, 47.0)
POSTERN = (74.1, 2.5)  # in the wall between the third tower and the fourth
CLOSED = [GATE, *TOWERS[:5], KEEP[1], KEEP[2], KEEP[3], KEEP[4], KEEP[5], KEEP[6], KEEP[0], *TOWERS[5:]]  # the outer line
# Lengths of wall: from, to, and what stops it at either end short of the point.
RUNS = [(CLOSED[i], CLOSED[(i + 1) % len(CLOSED)]) for i in range(len(CLOSED))] + [(KEEP[0], KEEP_GATE), (KEEP_GATE, KEEP[1])]
PIECE = 6.0  # a length of wall

SQUARE = [(-18.5, -25), (17.5, -26), (20.5, 2), (18, 26), (-15.5, 26), (-19.5, 3)]
STREETS = {
    "main": (3.1, [(0, -92), (0, -80), (2, -66), (7, -51), (5, -37), (0, -23)]),
    "up": (2.7, [(3, 24), (8, 34), (6, 47), (6, 56)]),
    "west": (2.0, [(-18, 6.5), (-36, 8), (-50, -5), (-52, -26), (-42, -46), (-23, -57), (4, -59)]),
    "east": (2.0, [(19, 6.5), (38, 8), (56, 5), (80, 2)]),
    "back": (1.8, [(38, 8), (46, -12), (41, -33), (26, -46), (7, -49)]),
    "tan": (1.1, [(-1, -113), (-28, -112.5), (-46, -110), (-72, -100), (-92, -86), (-99, -76)]),  # down to the tanners by the river
}
# The long houses round the market, with shops below and homes above: middle, how long, how deep, which way they look, storeys.
MARKET = [
    ("market_w", (-24.6, -11.6), 25.0, 10.8, E - 0.02, 3), ("market_sw", (-22.9, 18.9), 14.6, 10.4, E + 0.15, 3), ("market_e", (24.6, -12.0), 26.0, 11.0, W + 0.10, 3), ("market_se", (25.0, 18.4), 14.8, 10.8, W - 0.10, 3),
    ("market_nw", (-11.3, -31.6), 14.0, 11.0, S + 0.03, 3), ("market_ne", (12.6, -32.4), 10.4, 11.0, S + 0.03, 3), ("market_s", (-8.0, 31.8), 14.6, 10.4, N, 3), ("market_s2", (16.0, 31.6), 9.0, 10.0, N + 0.03, 3),
]
CHURCH = ("church_block", (-39.5, -21), 9.5, 21.0, S)
CHURCHYARD = [(-46.5, -36), (-31.5, -35), (-31.0, -5), (-45.0, -4)]
# In the keep: what, where, across, deep, which way it looks, how high its walls are.
LORDS = [("great_tower", (3, 90), 13.0, 13.0, N, 19.0), ("great_hall", (35, 74), 23.0, 10.5, W + 0.30, 7.5), ("keep_stable", (-26, 73), 16.0, 6.8, E - 0.05, 3.4), ("chapel", (20, 60), 11.0, 6.6, S, 5.2)]
FOUNTAIN = (0.0, 0.5)
# Before the gate, of the same make as in Brodek.
OUTSIDE = [("stable", 20, -108, W + 0.05), ("barn_a", 38, -126, W - 0.5), ("smithy", -14.5, -105.6, E - 0.04), ("cottage_d", 17, -137, W + 0.1), ("cottage_c", -21, -123, E + 0.2), ("cottage_a", -40, -119.5, S + 0.1), ("shed", -106, -84, E + 0.6)]
# Ground made level for something: middle, half as long and half as deep, and how far it turns.
PADS = [((-34, -94), 24.0, 4.6, 0.0), ((-16.5, -213.5), 4.5, 4.5, 0.0)]
# Trodden ground: the horse seller's, the hangman's, the tanners', and the ring in the keep.
HORSE_YARD = [(25.5, -114.5), (50, -111), (52, -95), (25.5, -97)]
GALLOWS = (-16.5, -213.5)
RING = (-9.5, 67.0, 5.2)
YARDS = [HORSE_YARD, [(-22, -219), (-11, -219), (-10.5, -208), (-22, -208)], [(-108, -80), (-97, -79), (-93, -68), (-103, -66), (-109, -70)], [(-9.5 + 6.6 * math.cos(i * math.pi / 5), 67 + 6.6 * math.sin(i * math.pi / 5)) for i in range(10)]]
# The graveyard, over the lane from the church. The first side is on the lane.
GRAVES = [(-55.0, -28), (-53.2, -7), (-56.5, -2), (-67.5, -2), (-68.3, -14), (-63.5, -28)]
GONE = ("house_13", "house_14", "house_15")  # they stood where the graves are now
# Who has which house. A sign hangs from its front, so far from its middle: what is on it, the house, where.
SIGNS = [
    ("inn", "market_w", 0.0), ("general", "market_e", 7.6), ("armourer", "market_e", -7.6), ("butcher", "market_sw", 0.0), ("baker", "market_se", 0.0), ("tailor", "market_s", 0.0),
    ("tavern", "house_27", 0.0), ("potion", "house_10", 0.0), ("bath", "house_21", 0.0),
]


def shops():
    """The doors behind which there will be a room: what it is, on which house, which bay of an arcade, and in the house's own
    frame where the ring hangs and where one stands who comes out. The rooms are called hill_<what>."""
    out = {}
    for what, name, a in SIGNS:
        if name.startswith("market"):
            _, _, wide, deep, *_ = next(m for m in MARKET if m[0] == name)
            n = max(2, round(wide / 4.1))
            bay = min(range(0, n, 2), key=lambda i: abs((i + 0.28) * wide / n - (a + wide / 2)))
            u, z = (bay + 0.28) * wide / n - wide / 2, deep / 2 - 2.7
            out[what] = name, bay, (u + 0.39, 1.02, z - 0.044), (u, 0.05, z + 0.85)
        else:
            _, _, wide, deep, _, storeys, *_ = next(h for h in houses() if h[0] == name)
            s, z = 1 if door_left(name) else -1, deep / 2 - 0.32 * (storeys - 1)
            out[what] = name, 0, (s * (1.24 - wide / 2), 1.12, z - 0.044), (s * (0.9 - wide / 2), 0.05, z + 0.85)
    return out


def wings():
    """What was built on behind a house: name, whose it is, how far along its front and out from its middle, how wide and deep."""
    return [("tavern_wing", "house_27", -1.0, -8.525, 12.72, 8.15)]


CELLAR = "house_27"  # what goes on under that tavern comes later
# Kit, u, v and which way. Lanterns stand along the streets by themselves.
THINGS = [
    ("pillory", -8.5, -10.5, E + 0.5), ("noticeboard", 6.8, -20.0, N + 0.5), ("stall_a", -11.5, 13.6, N + 0.22), ("stall_b", -6.4, 15.0, N + 0.08), ("stall_a", 11.6, 14.2, N - 0.2), ("wagon", 11.5, -15.5, 0.5), ("cart", 13.0, 3.5, 2.7),
    ("crates", -14.2, 15.6, 0.4), ("sacks", -9.0, 16.0, 1.3), ("barrels", 14.6, 15.4, 2.0), ("barrels", -17.4, -22.6, 0.8), ("crates", 16.2, -21.4, 1.9), ("bench", -3.4, -3.6, S + 0.75), ("bench", 3.7, 4.0, N + 0.75), ("barrel", 9.0, 15.4, 0), ("sacks", 15.6, -19.4, 0.3),
    # the back lanes
    ("midden", 58.6, -15.2, 0.4), ("midden", -41.5, -53.5, 2.0), ("midden", 25.0, -41.8, 1.2), ("woodpile", -39.6, 0.2, 2.0), ("barrel", 46.8, -23.2, 0), ("crates", 30.2, -43.9, 0.6), ("laundry", 60.5, -21, 1.4), ("cart", -47.5, -30.5, 0.2),
    # the bath house by the small gate, and the town's privy over the ditch
    ("tub", 66.3, 7.4, 0.0), ("tub", 68.2, 8.4, 1.3), ("woodpile", 67.0, 14.0, E), ("bucket", 67.2, 7.2, 0), ("trough", 70.2, 5.4, E + 0.1),
    # before the gate: the archers, the smith, the horses
    ("target", -32, -95.8, E), ("target", -43, -93.8, E + 0.04), ("target", -54, -92.2, E - 0.03), ("bench", -12.5, -90.4, S), ("table", -14.8, -97.4, 0.1), ("barrel", -13.0, -97.5, 0), ("rack", -17.6, -90.3, S), ("bench", -20.5, -90.4, S + 0.06),
    ("trough", 14.6, -98.6, E), ("trough", 33.0, -98.6, 0.1), ("hayrack", 43, -106, 0.5), ("haystack", 47.5, -119.5, 0.8), ("midden", 28.4, -118.4, 0.6), ("cart", 12.6, -118.0, 0.25), ("barrel", -9.6, -100.2, 0), ("woodpile", -19.6, -99.6, S),
    # the tanners
    ("tan_pit", -101.5, -75.5, 0.4), ("tan_pit", -99.0, -73.6, 0.45), ("tan_pit", -103.4, -72.9, 0.38), ("tan_pit", -100.9, -71.0, 0.42), ("hide_frame", -96.4, -78.4, E - 0.4), ("hide_frame", -106.8, -76.6, E + 0.3), ("hide_frame", -106.4, -73.2, E + 0.1), ("hide_frame", -95.0, -71.8, W + 0.2), ("barrels", -103.8, -79.2, 0.5), ("bucket", -98.0, -76.0, 0),
    # in the keep
    ("rack", -17.4, 62.4, E + 0.5), ("dummy", -16.8, 74.6, 2.2), ("dummy", -14.6, 76.6, 2.6), ("bench", -1.6, 72.6, W - 0.6), ("well", 12.4, 70.4, 0.4), ("wagon", -14.5, 88.0, 0.3), ("barrels", 22.4, 82.6, 0.2), ("crates", 24.8, 84.2, 1.1), ("haystack", -27.0, 86.6, 0.4), ("trough", -20.2, 80.8, E),
]
FIELDS = [
    ("wheat", [(-34, 1296), (30, 1288), (38, 1338), (-26, 1352)]), ("soil", [(92, 1288), (140, 1294), (142, 1332), (94, 1330)]), ("wheat", [(150, 1296), (206, 1304), (202, 1366), (152, 1352)]),
    ("stubble", [(170, 1384), (212, 1388), (212, 1450), (178, 1452)]),
]


def spot(u, v):
    return AT[0] + u, AT[1] + v


def river(z, was):
    """Where it runs now, given where it used to."""
    z = np.asarray(z, float)
    if now["old"]:
        return was
    k = L.smooth(1050, 1084, z)
    wander = 2.2 * np.sin(z / 17.0) * L.smooth(1180, 1230, z) * (1 - L.smooth(1500, 1540, z))
    return was * (1 - k) + (_course()(np.clip(z, 1040, 1760)) + wander) * k


@lru_cache(None)
def _course():
    p = np.array([(1040, 23.0)] + COURSE, float)
    return PchipInterpolator(p[:, 0], p[:, 1])


@contextmanager
def before():
    """The world as it was when it stopped at the lake. What was planted then by chance stays where it is."""
    import place
    import south

    def forget():
        for f in (south.masks, L.core, L._lines, L.far, masks):
            f.cache_clear()
        place.forget()

    cz, z1, rh, road = L.CZ, L.Z1, south.RH, south.ROADS
    L.CZ, L.Z1, south.RH = (cz[0], LAKE_CHUNKS), LAKE_CHUNKS * L.CHUNK, int((LAKE_CHUNKS * L.CHUNK + 8 - south.RZ) / south.RS)
    south.ROADS = south.SHORT
    south.now["roads"], now["old"] = south.SHORT, True
    forget()
    try:
        yield
    finally:
        L.CZ, L.Z1, south.RH, south.ROADS = cz, z1, rh, road
        south.now["roads"], now["old"] = road, False
        forget()


# --- the houses ----------------------------------------------------------------------------


def corners(u, v, wide, deep, yaw, grow=0.0):
    c, s = np.cos(yaw), np.sin(yaw)
    return [(u + c * a * (wide / 2 + grow) + s * b * (deep / 2 + grow), v - s * a * (wide / 2 + grow) + c * b * (deep / 2 + grow)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


@lru_cache(None)
def houses():
    """Every house inside the walls: name, middle, width along the street, depth, which way it looks, storeys, whether its
    gable looks at the street, and what is on its roof. In rows along the streets, wall to wall."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union

    import town

    town_ = Polygon([p for p in CLOSED]).difference(Polygon(KEEP).buffer(4)).buffer(-4.2)
    ways = {k: (h, town.smooth_way(p)) for k, (h, p) in STREETS.items()}
    paved = unary_union([Polygon(SQUARE)] + [LineString(w).buffer(h) for h, w in ways.values()])
    taken = [Polygon(corners(*at, wide, deep, yaw)) for _, at, wide, deep, yaw, _ in MARKET] + [Polygon(CHURCHYARD)]
    out, rnd = [], random.Random(12)

    def row(way, half, side, start, end, kinds, wide, deep, tall):
        l = LineString(way)
        s = start + rnd.uniform(0, 1.5)
        while s < l.length - end:
            w, d = rnd.uniform(*wide), rnd.uniform(*deep)
            if s + w > l.length - end:
                break
            a, b = np.array(l.interpolate(s).coords[0]), np.array(l.interpolate(s + w).coords[0])
            t = (b - a) / np.hypot(*(b - a))
            n = np.array([-t[1], t[0]]) * side
            m = (a + b) / 2 + n * (half + 0.45 + d / 2)
            yaw = math.atan2(-n[0], -n[1])
            r = Polygon(corners(*m, w - 0.12, d, yaw))
            core = r.buffer(-0.6)
            if town_.contains(r) and not core.intersects(paved) and r.intersection(paved).area < 1.5 and not any(core.intersects(o) for o in taken):
                out.append((f"house_{len(out):02d}", (float(m[0]), float(m[1])), w - 0.12, d, yaw, rnd.choice(tall), rnd.random() < 0.55, rnd.choice(kinds)))
                taken.append(r)
                s += w
            else:
                s += 0.8

    main = ways["main"][1]
    main = main[(main[:, 1] > -73) & (main[:, 1] < -36)]
    for side in (1, -1):
        row(main, 3.1, side, 1, 0, ("tile", "tile", "shingle"), (6.6, 8.6), (9.5, 12), (2, 3, 3))
    for name, kinds, tall in (("west", ("shingle", "tile", "shingle", "thatch"), (1, 2, 2)), ("east", ("tile", "shingle", "tile"), (2, 2, 3)), ("back", ("shingle", "tile", "thatch"), (1, 2, 2))):
        half, way = ways[name]
        for side in (1, -1):
            row(way, half, side, 3, 3, kinds, (6.2, 9.0), (7.5, 10), tall)
    return [h for h in out if h[0] not in GONE]


# --- masks ---------------------------------------------------------------------------------

RX, RZ, RS = -260.0, 1060.0, 0.25
RW, RH = 2080, int((26 * L.CHUNK + 8 - 1060) / 0.25)


def _pix(points, town_=False):
    p = np.asarray(points, float) + (AT if town_ else (0, 0)) - (RX, RZ)
    return (p / RS * 16).round().astype(np.int32).reshape(-1, 1, 2)


@lru_cache(None)
def masks():
    import town

    blank = lambda: np.zeros((RH, RW), np.uint8)
    far = lambda a: cv2.distanceTransform((a == 0).astype(np.uint8), cv2.DIST_L2, 5) * RS

    def signed(groups, town_):
        a = blank()
        for p in groups:
            cv2.fillPoly(a, [_pix(p, town_)], 255, cv2.LINE_8, 4)
        return (far(a) - cv2.distanceTransform((a > 0).astype(np.uint8), cv2.DIST_L2, 5) * RS).astype(np.float32)

    m = {"wall": signed([CLOSED], True), "keep": signed([KEEP], True), "square": signed([SQUARE], True), "churchyard": signed([CHURCHYARD], True), "graves": signed([GRAVES], True), "yard": signed(YARDS, True)}
    best = np.full((RH, RW), 99.0, np.float32)
    for k, (half, way) in STREETS.items():
        line = blank()
        cv2.polylines(line, [_pix(town.smooth_way(way), True)], False, 255, 1, cv2.LINE_AA, 4)
        d = far(line > 60) - half
        if k in ("main", "up"):
            m["main"] = np.minimum(m.get("main", 99.0), d).astype(np.float32)
        best = np.minimum(best, d)
    m["street"] = best
    built = [corners(*at, w, d, yaw) for _, at, w, d, yaw, *_ in houses()] + [corners(*at, w, d, yaw) for _, at, w, d, yaw, *_ in MARKET + LORDS + [(*CHURCH,)]]
    for _, of, a, b, w, d in wings():
        _, (u, v), _, _, yaw, *_ = next(h for h in houses() if h[0] == of)
        built.append(corners(u + math.cos(yaw) * a + math.sin(yaw) * b, v - math.sin(yaw) * a + math.cos(yaw) * b, w, d, yaw))
    built += [[(x - AT[0], z - AT[1]) for x, z in town.box(k, *spot(u, v), yaw)] for k, u, v, yaw in OUTSIDE]
    m["house"] = signed(built, True)
    for name in ("wheat", "soil", "stubble"):
        m[name] = signed([p for k, p in FIELDS if k == name], False)
    return m


def at(name, x, z, outside=99.0):
    u, v = np.broadcast_arrays((np.asarray(x, float) - RX) / RS, (np.asarray(z, float) - RZ) / RS)
    if now["old"] or not v.size or v.max() < 0:
        return np.full(u.shape, float(outside))
    mask, parts = masks()[name].astype(np.float32), []
    fu, fv = u.ravel().astype(np.float32), v.ravel().astype(np.float32)
    for i in range(0, fu.size, 30000):
        parts.append(cv2.remap(mask, fu[i : i + 30000].reshape(-1, 1), fv[i : i + 30000].reshape(-1, 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=outside).ravel())
    return np.concatenate(parts).reshape(u.shape).astype(float)


def open_land(x, z):
    """1 where no wood stands: the meadow by the bridge, the fields, and the hill the town is on."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    if now["old"] or not z.size or np.max(z) < BEGINS - 30:
        return np.zeros(np.broadcast(x, z).shape)
    n = 11 * L.fbm(x, z, 47, 3, 620) + 3 * L.fbm(x, z, 13, 2, 624)
    meadow = 1 - L.smooth(-5, 5, 32 * (np.hypot((x - 4) / 74, (z - 1118) / 34) - 1) + n)
    fields = 1 - L.smooth(-5, 5, 60 * (np.hypot((x - 78) / 146, (z - 1334) / 88) - 1) + n)
    # Round the walls everything has been cut down, but not far down the steep side.
    v = z - AT[1]
    wide = 46 - 26 * L.smooth(20, 90, v)
    hill = 1 - L.smooth(-5, 5, at("wall", x, z) - wide + 0.8 * n)
    # The bend before the rise closes the view.
    return np.maximum.reduce([meadow, fields * L.smooth(1236, 1252, z + 0.5 * n), hill])


# --- the ground ----------------------------------------------------------------------------


@lru_cache(None)
def heights():
    """The town's ground from north to south: at the gate, up the street, over the square and up to the keep."""
    field = float(L.water(AT[1] - 80)) + 4.2
    gate = field + 12.0
    v = [-130, -80, -72, -28, 28, 47, 58, 130]
    h = [gate - 0.4, gate, gate + 0.35, gate + 4.0, gate + 4.35, gate + 6.6, gate + 7.0, gate + 7.0]
    return PchipInterpolator(v, h)


def top(x, z):
    return heights()(np.clip(np.asarray(z, float) - AT[1], -130, 130))


def shape(x, z, h):
    if now["old"] or np.max(z) < BEGINS:
        return h
    pick = z[:, 0] > 1070
    X, Z, H = x[pick], z[pick], h[pick].copy()
    out_, along = L.near_stream(X, Z)
    out_ = out_ - L.width(along)
    dry = L.smooth(3, 16, out_)
    # A rise at the end of the wood.
    H += 6.0 * np.exp(-(((X - RISE[0]) / 62) ** 2) - ((Z - RISE[1]) / 32) ** 2) * dry
    # The hill: easy on the side of the road, steep over the river.
    wall, v = at("wall", X, Z), Z - AT[1]
    T = top(X, Z)
    rough = 1 + 0.32 * L.fbm(X, Z, 34, 3, 640)
    wide = (80 - 50 * L.smooth(0, 95, v)) * rough
    # It ends where the river's bank begins.
    wide = np.minimum(wide, np.maximum(0.94 * (wall + out_) - 4.0, 6.0))
    f = np.clip((wall - 2.2) / wide, 0, 1)
    k = 1 - (0.45 * f + 0.55 * f * f * (3 - 2 * f))
    H = H * (1 - k) + T * k + 0.5 * L.fbm(X, Z, 9, 3, 644) * L.smooth(3, 14, wall) * k * (1 - 0.7 * k)
    # What sticks out of the steep side.
    crag = L.smooth(0.05, 0.6, L.fbm(X, Z, 17, 3, 650)) * L.smooth(3, 9, wall) * (1 - L.smooth(20, 34, wall)) * L.smooth(30, 70, v) * dry
    H += 1.9 * crag * (0.7 + 0.5 * L.noise(X, Z, 5, 652))
    # A dry ditch before the wall, but where the ways go in the ground was left standing.
    import south

    gap = np.minimum(south.at("road", X, Z), np.minimum(at("street", X, Z), np.hypot((X - AT[0] - 84) / 1.6, Z - AT[1] - 2) - 4))
    ditch = np.exp(-(((wall - 6.6) / 2.6) ** 2)) * (1 - L.smooth(26, 44, v)) * L.smooth(1.5, 5.5, gap)
    H -= 2.3 * ditch
    # Level inside the walls, whatever the hill does.
    H = np.where(wall < 0, T, H)
    # Nothing of it in the river's bed.
    H = np.where(out_ < 1.5, np.minimum(H, h[pick] * (1 - L.smooth(0, 1.5, out_)) + H * L.smooth(0, 1.5, out_)), H)
    street = np.minimum(at("street", X, Z), at("square", X, Z))
    H -= 0.10 * (1 - L.smooth(-0.9, 0.5, at("street", X, Z))) * (at("square", X, Z) > 0.5)
    H += 0.05 * L.fbm(X, Z, 5, 3, 660) * L.smooth(0.5, 3, street) * (wall < -1)
    # The houses before the gate stand level.
    import town

    # And a bank of earth behind the archers' marks.
    H += 1.7 * np.exp(-(((X - AT[0] + 60.5) / 1.5) ** 2) - np.maximum(np.abs(Z - AT[1] + 94) - 4.0, 0) ** 2 / 2.5)
    for (bx, bz), w, d, yaw in [(spot(u, w_), *town.SIZES[kit], yaw) for kit, u, w_, yaw in OUTSIDE] + [(spot(*at_), w, d, yaw) for at_, w, d, yaw in PADS]:
        near = (np.abs(X - bx) < w + d + 8) & (np.abs(Z - bz) < w + d + 8)
        floor = H[near][np.hypot(X[near] - bx, Z[near] - bz) < 3].mean() + 0.06
        c, s = np.cos(yaw), np.sin(yaw)
        a = np.abs((X[near] - bx) * c - (Z[near] - bz) * s) - w - 0.5
        b = np.abs((X[near] - bx) * s + (Z[near] - bz) * c) - d - 0.5
        q = 1 - L.smooth(0.2, 5.0, np.hypot(np.maximum(a, 0), np.maximum(b, 0)))
        H[near] = H[near] * (1 - q) + floor * q
    # Up to the ends of the bridge.
    bx, bz, yaw = BRIDGE
    c, s = np.cos(yaw), -np.sin(yaw)
    deck = float(L.water(bz)) + 1.3
    a, b = np.abs((X - bx) * c + (Z - bz) * s) - 7, np.abs(-(X - bx) * s + (Z - bz) * c)
    q = (1 - L.smooth(1.7, 4.2, b)) * (1 - L.smooth(2, 13, a)) * L.smooth(-2.6, -0.6, a)
    H = np.maximum(H, H * (1 - q) + deck * q)
    out = h.copy()
    out[pick] = H
    return out


def layers(x, z, w, out, n1, n2):
    """Paint this land over the forest's. Columns are in the order of land.LAYERS."""
    if now["old"] or np.max(z) < BEGINS - 40:
        return w
    import south

    I = {k: i for i, k in enumerate(L.LAYERS)}
    put = lambda name, k: w.__setitem__(..., w * (1 - k)[..., None]) or w.__setitem__((..., I[name]), w[..., I[name]] + k)
    w /= np.maximum(w.sum(-1, keepdims=True), 1e-6)
    open_, wall = open_land(x, z), at("wall", x, z)
    steep = L.smooth(0.55, 0.9, L.slope(x, z) + 0.2 * n1)
    bank = 1 - L.smooth(0.2, 1.8, out + 0.9 * n1)
    road = L.smooth(0.0, 1.2, south.at("road", x, z))
    put("meadow", open_ * (1 - bank) * (1 - 0.85 * steep) * road)
    put("grass", open_ * (1 - bank) * 0.85 * L.smooth(0.05, 0.6, n2 + 0.5 * np.exp(-((out / 14) ** 2)) - 0.1) * (1 - 0.85 * steep) * road)
    put("rock", steep * L.smooth(-0.5, 0.2, n1 + n2) * 0.9 * (wall > 0))
    for name, kind, ragged in (("wheat", "soil", 0.3), ("soil", "soil", 0.5), ("stubble", "straw", 0.6)):
        put(kind, 1 - L.smooth(-0.5, 0.4, at(name, x, z) + ragged * n1))
    # Trodden along the foot of the wall, and earth and worn grass inside it.
    put("dirt", np.exp(-(((wall - 1.4) / 1.3) ** 2)) * 0.6 * L.smooth(-0.5, 0.3, n1))
    inside = 1 - L.smooth(-1.0, 0.0, wall)
    put("grass", inside * 0.95)
    house = at("house", x, z)
    put("dirt", inside * np.maximum(L.smooth(0.0, 0.5, n1 + 0.6 * n2 + 0.12) * 0.85, 1 - L.smooth(0.3, 2.4, house + n1 + 0.7 * n2)))
    put("dirt", (1 - L.smooth(0.3, 2.6, house + 1.0 * n1 + 0.7 * n2)) * 0.95 * open_)
    yard = 1 - L.smooth(-2.2, -1.0, at("keep", x, z))
    put("dirt", yard * 0.95)
    put("pebbles", yard * L.smooth(-0.1, 0.45, n1 + 0.4 * n2) * 0.7)
    put("grass", (1 - L.smooth(-1.0, 0.2, np.minimum(at("churchyard", x, z), at("graves", x, z)))) * 0.95)
    put("dirt", (1 - L.smooth(-0.8, 0.7, at("yard", x, z) + 0.9 * n1)) * 0.92)
    lane = at("street", x, z) + 0.5 * n1
    put("dirt", (1 - L.smooth(-0.4, 0.8, lane)))
    put("mud", (1 - L.smooth(-0.9, 0.2, lane)) * L.smooth(0.0, 0.6, n2 * 0.9 + n1 * 0.6 - 0.05) * 0.8)
    laid = np.minimum(at("main", x, z), at("square", x, z)) + 0.35 * n1
    put("cobble", 1 - L.smooth(-0.5, 0.35, laid))
    return w


# --- walls ---------------------------------------------------------------------------------


@lru_cache(None)
def walls():
    """Every piece of the walls: kit, x, z, yaw, height of the ground it is built up from, and how far it is stretched. Their
    outer face is +Z."""
    out = []
    inner = len(CLOSED)
    centre = np.array([0.0, 8.0])
    stop = {GATE: 9.6, KEEP_GATE: 4.0}
    for i, (a, b) in enumerate(RUNS):
        a, b = np.array(a, float), np.array(b, float)
        t = (b - a) / np.hypot(*(b - a))
        way = np.array([t[1], -t[0]])
        # Outside is away from the middle of the town, and for the keep's own wall towards it.
        mid = (a + b) / 2
        outward = mid - centre if i < inner else centre - np.array([4.0, 78.0])
        if way @ outward < 0:
            way = -way
        yaw = math.atan2(way[0], way[1])
        p, q = a + t * stop.get(tuple(a), 2.6), b - t * stop.get(tuple(b), 2.6)
        long = np.hypot(*(q - p))
        door = i < inner and abs((np.array(POSTERN) - a) @ way) < 2 and 0 < (np.array(POSTERN) - a) @ t < np.hypot(*(b - a))
        parts = [(p, q, False)]
        if door:
            m = a + t * ((np.array(POSTERN) - a) @ t)
            parts = [(p, m - t * PIECE / 2, False), (m - t * PIECE / 2, m + t * PIECE / 2, True), (m + t * PIECE / 2, q, False)]
        for p_, q_, is_door in parts:
            n = max(1, round(np.hypot(*(q_ - p_)) / PIECE))
            for j in range(n):
                m = p_ + (q_ - p_) * (j + 0.5) / n
                x, z = spot(*m)
                kit = "wall_door" if is_door else ("wall_b" if (j * 7 + i * 3) % 5 == 2 else "wall_a")
                out.append((kit, x, z, yaw, float(top(x, z)), np.hypot(*(q_ - p_)) / n / PIECE))
    for i, (u, v) in enumerate(TOWERS + KEEP):
        x, z = spot(u, v)
        d = np.array([u, v]) - ((0, 0) if i < 10 else (4, 78))
        out.append(("wall_tower" if i % 3 else "wall_turret", x, z, math.atan2(d[0], d[1]), float(top(x, z)), 1.0))
    x, z = spot(*GATE)
    out.append(("gatehouse", x, z, N, float(top(x, z)), 1.0))
    x, z = spot(*KEEP_GATE)
    out.append(("keep_gate", x, z, N, float(top(x, z)), 1.0))
    return out


# --- what stands and grows here ------------------------------------------------------------


def stand(out):
    """The walls, the houses, and everything set down by hand."""
    import place

    row = lambda x, y, z, yaw, stretch=1.0, phase=0.37: np.array([[x, y, z, yaw, 1.0, 0.0, 0.0, phase, stretch]])
    for i, (kit, x, z, yaw, y, long) in enumerate(walls()):
        # Each a little lower or higher than the next, as the ground goes.
        place.add(out, kit, row(x, round(y / 0.4) * 0.4 if kit in ("wall_a", "wall_b") else y - 0.13 * (kit == "wall_door"), z, yaw, long, (i * 0.618) % 1))
    base = {}
    for name, at_, *more in houses() + MARKET + LORDS + [CHURCH]:
        x, z = spot(*at_)
        wide, deep, yaw = more[0], more[1], more[2]
        # The threshold is a hand above the highest of the street before it.
        front = np.array([(x + np.cos(yaw) * a + np.sin(yaw) * (deep / 2 + 0.6), z - np.sin(yaw) * a + np.cos(yaw) * (deep / 2 + 0.6)) for a in np.linspace(-wide * 0.3, wide * 0.3, 5)])
        base[name] = x, float(L.ground(front[:, 0], front[:, 1]).mean()) + 0.10, z, yaw, wide, deep, (more + [1])[3]
        place.add(out, name, row(*base[name][:4]))
    x, z = spot(*FOUNTAIN)
    place.add(out, "fountain", row(x, float(L.ground(x, z)), z, 0.0))
    for kit, u, v, yaw in OUTSIDE:
        x, z = spot(u, v)
        place.add(out, kit, place.rows(np.array([[x, z]]), 1.0, 0.0, 0.0, yaw=np.array([yaw])))
    x, z, yaw = BRIDGE
    place.add(out, "bridge", row(x, float(L.water(z)) + 1.3, z, yaw))

    def on(name, kit, a, h, b, turn=0.0):
        """Set something on a house: so far along its front, up, and out from its middle."""
        x, y, z, yaw, *_ = base[name]
        place.add(out, kit, row(x + math.cos(yaw) * a + math.sin(yaw) * b, y + h, z - math.sin(yaw) * a + math.cos(yaw) * b, yaw + turn))

    for name, of, a, b, *_ in wings():
        on(of, name, a, 0.0, b)
    for what, name, a in SIGNS:
        *_, wide, deep, storeys = base[name]
        if name.startswith("market"):
            bays = max(2, round(wide / 4.1))
            on(name, "sign_" + what, round((a + wide / 2) / (wide / bays)) * wide / bays - wide / 2, 3.62, deep / 2 + 0.05)
        else:
            on(name, "sign_" + what, wide / 2 - 0.12 if door_left(name) else 0.12 - wide / 2, 3.95, deep / 2 - 0.32 * (storeys - 2) + 0.05)
    *_, wide, deep, storeys = base[CELLAR]
    on(CELLAR, "cellar_hatch", wide / 2 - 1.45 if door_left(CELLAR) else 1.45 - wide / 2, -0.10, deep / 2 - 0.32 * (storeys - 1) + 0.02)
    on("great_tower", "gaol", 6.2, 0.0, 0.0, math.pi / 2)
    ground = lambda x, z: float(L.ground(np.array([x]), np.array([z]))[0])
    # The privy, inside and out.
    kit, x, z, yaw, y, _ = min((w for w in walls() if w[0] in ("wall_a", "wall_b")), key=lambda w: math.hypot(w[1] - AT[0] - 74.5, w[2] - AT[1] + 9))
    c, s = math.cos(yaw), math.sin(yaw)
    place.add(out, "privy", row(x - s * 1.0, ground(x - s * 1.8, z - c * 1.8) + 0.02, z - c * 1.0, yaw + math.pi))
    place.add(out, "privy_out", row(x + s * 1.08, round(y / 0.4) * 0.4 + 0.7, z + c * 1.08, yaw))
    place.add(out, "gallows", row(*spot(*GALLOWS)[:1], ground(*spot(*GALLOWS)), spot(*GALLOWS)[1], W + 0.4))
    for u, v, yaw in ((-10.5, -219.8, 0.3), (-12.8, -221.4, 0.1), (-15.2, -221.0, -0.2), (-18.0, -221.8, 0.25)):
        place.add(out, "grave", place.rows(np.array([spot(u, v)]), 1.0, 0.0, 1.0, yaw=np.array([yaw])))
    for kit, u, v, yaw in THINGS:
        if kit != "bridge":
            u, v = beside((u, v), 0.45)[0]  # nothing stands in a street
        place.add(out, kit, place.rows(np.array([spot(u, v)]), 1.0, 0.0, 1.0 if kit in ("midden", "trough", "bench", "table", "crates", "barrels", "sacks", "woodpile") else 0.0, yaw=np.array([yaw])))
    # Graves in crooked rows, the stones looking east, with the bone house at the end.
    own = random.Random(41)
    for i in range(6):
        for j in range(19):
            u, v = -66.4 + 2.25 * i + own.uniform(-0.25, 0.25), -27 + 1.36 * j + own.uniform(-0.2, 0.2)
            if own.random() < 0.34 or at("graves", *spot(u, v)) > -1.3 or math.hypot(u + 64.2, v + 6.2) < 4.4 or abs(v + 17.5) < 1.2:
                continue
            kit = own.choices(("gravestone_a", "gravestone_b", "cross", "grave"), (30, 22, 34, 14))[0]
            place.add(out, kit, place.rows(np.array([spot(u, v)]), own.uniform(0.85, 1.1), 0.0, 0.3, yaw=np.array([E + own.uniform(-0.16, 0.16)])))
    for u, v in ((-33.2, -33.5), (-33.0, -30.9), (-32.8, -28.2), (-32.9, -14.2), (-32.7, -11.6), (-45.8, -33.0)):
        place.add(out, own.choice(("gravestone_a", "gravestone_b")), place.rows(np.array([spot(u, v)]), 1.0, 0.0, 0.2, yaw=np.array([E + own.uniform(-0.2, 0.2)])))
    place.add(out, "bone_house", row(*spot(-64.4, -5.9)[:1], ground(*spot(-64.4, -5.4)) + 0.05, spot(-64.4, -5.9)[1], N - 0.5))
    ring, _, _ = place.gap_in([spot(*p) for p in GRAVES], 0, 0.5, 2.6)
    place.add(out, "wall_dry", place.lengths(place.line(ring), 0.05))
    # Fences: the horse yard, and beside the archers.
    ring, m, yaw = place.gap_in([spot(*p) for p in HORSE_YARD], 3, 0.5, 3.0)
    place.add(out, "fence_rail", place.lengths(place.line(ring)))
    place.add(out, "gate_field", place.lengths(np.array([[m[0], m[1], yaw, 1.0, 0.0]])))
    place.add(out, "fence_post", place.rows(np.array([ring[-1]]), 1.0, yaw=np.array([yaw])))
    place.add(out, "fence_wattle", place.lengths(place.line([spot(-22, -99.4), spot(-57, -99.4)])))
    # The ring for swords, open towards the keep's gate, and seats to watch from.
    u, v, r = RING
    p = [spot(u + r * math.cos(math.radians(a)), v + r * math.sin(math.radians(a))) for a in range(-34, 291, 25)]
    place.add(out, "ring_rail", place.lengths(place.line(p, 2.0)))
    place.add(out, "seats", place.rows(np.array([spot(u - 1.0, v + 8.6)]), 1.0, 0.0, 0.0, yaw=np.array([N])))
    place.add(out, "fence_post", place.rows(np.array([p[-1]]), 0.8, 0.0, 0.0, yaw=np.zeros(1)))
    lights(out, on, base)


def ways():
    """The middle of every street, a point every quarter of a metre."""
    import town

    return {name: (half, np.array(town.smooth_way(way, 0.25))) for name, (half, way) in STREETS.items()}


def beside(p, clear):
    """The nearest place to p that is so far from the edge of every street, and the way from there to the nearest one."""
    p = np.array(p, float)
    for _ in range(80):
        d, to = min(((float(np.hypot(*(w - p).T).min()) - half, w[np.hypot(*(w - p).T).argmin()] - p) for half, w in ways().values()), key=lambda e: e[0])
        if d >= clear:
            break
        p -= to / max(float(np.hypot(*to)), 1e-6) * 0.05
    return p, to / max(float(np.hypot(*to)), 1e-6)


def lights(out, on, base):
    """Lanterns: on the walls of the houses, where people pass close by, and on posts only where there is no wall."""
    import place

    have = []

    def wall(name, a, b, h=0.0):
        x, _, z, yaw, *_ = base[name]
        have.append((x - AT[0] + math.cos(yaw) * a + math.sin(yaw) * b, z - AT[1] - math.sin(yaw) * a + math.cos(yaw) * b))
        on(name, "wall_lantern", a, h, b)

    # Before the gates, and at the smith's.
    for u, v, yaw in ((4.6, -84.5, math.pi), (-4.6, -84.5, 0.0), (9.4, 53.2, math.pi), (-9.0, -110.2, 0.8)):
        place.add(out, "lantern", place.rows(np.array([spot(u, v)]), 1.0, 0.0, 0.0, yaw=np.array([yaw])))
        have.append((u, v))
    # Under the arches of the market, but not where a sign hangs.
    for name, _, wide, deep, *_ in MARKET:
        n = max(2, round(wide / 4.1))
        signs, last = [round((a + wide / 2) / (wide / n)) for _, k, a in SIGNS if k == name], -9
        for i in range(1, n):
            if i not in signs and i - last > 1:
                wall(name, -wide / 2 + wide / n * i, deep / 2)
                last = i
    wall("great_tower", -2.75, 6.2, 1.45)
    wall("great_hall", -10.7, 5.25, 0.45)
    wall(CHURCH[0], 2.85, 10.45, 0.45)
    # By the doors in the lanes. Where there is a sign there is a light as well.
    named = [k for _, k, _ in SIGNS]
    for name, _, wide, deep, _, storeys, *_ in sorted(houses(), key=lambda h: h[0] not in named):
        x, _, z, yaw, *_ = base[name]
        a, b = (1.72 - wide / 2) * (1 if door_left(name) else -1), deep / 2 - 0.32 * (storeys - 1)
        q = (x - AT[0] + math.cos(yaw) * a + math.sin(yaw) * b, z - AT[1] - math.sin(yaw) * a + math.cos(yaw) * b)
        if name in named or all(math.hypot(q[0] - u, q[1] - v) > 9.5 for u, v in have):
            wall(name, a, b)
    for name, (half, way) in ways().items():
        if name == "tan":
            continue
        for u, v in way[::4]:
            for s in (1, -1):
                i = int(np.hypot(*(way - (u, v)).T).argmin())
                d = way[min(i + 4, len(way) - 1)] - way[max(i - 4, 0)]
                q, to = beside(np.array([u, v]) + np.array([d[1], -d[0]]) / np.hypot(*d) * s * (half + 0.5), 0.5)
                if min(math.hypot(q[0] - a, q[1] - b) for a, b in have) > 13 and at("house", *spot(*q)) > 1.2 and at("wall", *spot(*q)) < -2.4 and at("square", *spot(*q)) > 1.0:
                    have.append(tuple(q))
                    place.add(out, "lantern", place.rows(np.array([spot(*q)]), 1.0, 0.0, 0.0, yaw=np.array([math.atan2(-to[1], to[0])])))


def door_left(name):
    """Whether a house's door is at the left end of its front: hill_kits.town_house throws the same dice."""
    dice = random.Random(100 + int(name[6:]))
    dice.random()
    return dice.random() < 0.5


def plant(out):
    """The wood, the meadows, the fields and what grows between the houses."""
    import place
    import south

    keep_ = place.rng, place.u, place.B, place.SHARE
    place.rng = np.random.default_rng(2207)
    place.u = u = place.rng.uniform
    place.B, place.SHARE = (L.X0, BEGINS, L.X1, L.Z1), (L.Z1 - BEGINS) / (L.END - L.Z0)
    rng, rows, add, grid = place.rng, place.rows, place.add, place.grid
    more = place.forest()
    big = ("fir_a", "fir_b", "pine_a", "pine_b", "snag_a")
    line = np.concatenate([out[k][out[k][:, 2] > BEGINS - 8] for k in big])
    for k in big + ("sapling_a", "sapling_b"):
        more[k] = more[k][place._apart(more[k], line, 4.0)]
    wall, road = lambda x, z: at("wall", x, z), lambda x, z: south.at("road", x, z)
    crops = lambda x, z: np.minimum.reduce([at(k, x, z) for k in ("wheat", "soil", "stubble")])
    street = lambda x, z: np.minimum(at("street", x, z), at("square", x, z))
    house = lambda x, z: np.minimum(at("house", x, z), at("yard", x, z) + 0.6)
    # Nothing the forest leaves lying about belongs on the hill or in the town.
    for k, r in more.items():
        more[k] = r[(at("wall", r[:, 0], r[:, 2]) > (3.5 if k not in ("stones", "rock_a", "rock_b", "boulder_a", "boulder_b") else 9)) & (crops(r[:, 0], r[:, 2]) > 0.4) & (house(r[:, 0], r[:, 2]) > 1.0)]
    out_ = lambda x, z: place.tame(x, z) * (place.banks(x, z) > 0.7) * (road(x, z) > 0.15) * (crops(x, z) > 0.25) * (house(x, z) > 0.8)
    land_ = lambda x, z: out_(x, z) * (wall(x, z) > 2.4) * (L.slope(x, z) < 0.8)
    lush = lambda x, z: L.smooth(-0.35, 0.45, L.fbm(x, z, 21, 3, 95) + 0.35 * L.fbm(x, z, 6, 2, 220))
    lane = lambda x, z: 1 - 0.8 * np.exp(-((np.maximum(road(x, z), 0) / 1.6) ** 2))
    whole = lambda x, z: L.smooth(0.55, 0.25, place.worn(x, z))
    long_ = lambda x, z: land_(x, z) * whole(x, z) * lane(x, z) * (0.25 + 0.75 * lush(x, z))
    B = place.B

    # --- trees and bushes: willows by the river, oaks and birches at the edge of the wood, a few big ones on the hill
    s = L.scatter(rng, 12, B, lambda x, z: 0.5 * np.exp(-(((place.banks(x, z) - 3.4) / 1.6) ** 2)) * place.tame(x, z) * (road(x, z) > 5) * (np.hypot(x - BRIDGE[0], z - BRIDGE[1]) > 13), tries=14000)
    k = rng.random(len(s)) < 0.6
    add(more, "willow", rows(s[k], lambda n: u(0.75, 1.15, n), 0.05))
    add(more, "birch", rows(s[~k], lambda n: u(0.7, 1.05, n), 0.05))
    edge = lambda x, z: L.smooth(0.05, 0.4, place.open_land(x, z)) * (1 - L.smooth(0.5, 0.95, place.open_land(x, z)))
    s = L.scatter(rng, 9, B, lambda x, z: 0.42 * edge(x, z) * (road(x, z) > 3.2) * (place.banks(x, z) > 2.5) * (crops(x, z) > 3) * (wall(x, z) > 14), tries=16000)
    k = rng.random(len(s))
    add(more, "birch", rows(s[k < 0.6], lambda n: u(0.6, 1.1, n), 0.05))
    add(more, "oak", rows(s[k >= 0.6], lambda n: u(0.6, 1.0, n), 0.05))
    s = L.scatter(rng, 17, B, lambda x, z: 0.30 * land_(x, z) * (road(x, z) > 7) * (crops(x, z) > 4) * (house(x, z) > 7) * (wall(x, z) > 20), tries=5000)
    k = rng.random(len(s))
    add(more, "oak", rows(s[k < 0.4], lambda n: u(0.75, 1.1, n), 0.05))
    add(more, "birch", rows(s[(k >= 0.4) & (k < 0.7)], lambda n: u(0.7, 1.1, n), 0.05))
    add(more, "apple", rows(s[k >= 0.7], lambda n: u(0.8, 1.15, n), 0.05))
    s = L.scatter(rng, 6, B, lambda x, z: (0.05 * edge(x, z) + 0.05 * land_(x, z) * L.smooth(0.3, 0.6, L.slope(x, z)) * (wall(x, z) > 5)) * (road(x, z) > 2.2) * (place.banks(x, z) > 1.5), tries=20000)
    add(more, "bush_b", rows(s, lambda n: u(0.6, 1.35, n), 0.04, 0.5))
    # Behind the houses.
    inner = lambda x, z: (wall(x, z) < -3.6) * (at("keep", x, z) > 4) * (house(x, z) > 2.4) * (street(x, z) > 1.8) * (at("graves", x, z) > 1.5) * (at("churchyard", x, z) > 0)
    box = (AT[0] - 80, AT[1] - 82, AT[0] + 82, AT[1] + 60)
    s = L.scatter(rng, 6.5, box, lambda x, z: 0.5 * inner(x, z), tries=6000)
    k = rng.random(len(s))
    add(more, "apple", rows(s[k < 0.6], lambda n: u(0.7, 1.05, n), 0.05))
    add(more, "linden", rows(s[k > 0.93], lambda n: u(0.45, 0.6, n), 0.05))
    add(more, "bush_b", rows(s[(k >= 0.6) & (k <= 0.93)], lambda n: u(0.6, 1.1, n), 0.04, 0.5))

    # --- what covers the ground
    add(more, "meadow", rows(grid(0.66, lambda x, z: 0.52 * long_(x, z)), lambda n: u(0.6, 1.15, n), 0.01, 0.4))
    add(more, "grass_a", rows(grid(0.66, lambda x, z: 0.40 * long_(x, z)), lambda n: u(0.5, 1.0, n), 0.01, 0.5))
    add(more, "turf", rows(grid(0.95, lambda x, z: 0.92 * land_(x, z) * whole(x, z) * (0.45 + 0.55 * lush(x, z))), lambda n: u(0.75, 1.15, n), 0.01, 0.9))
    yards = lambda x, z: (wall(x, z) < -1.6) * (at("keep", x, z) > 2) * (house(x, z) > 0.5) * (street(x, z) > 0.6) * whole(x, z)
    add(more, "turf", rows(grid(1.05, lambda x, z: 0.75 * yards(x, z)), lambda n: u(0.7, 1.1, n), 0.01, 0.9))
    add(more, "nettles", rows(grid(0.8, lambda x, z: 0.22 * yards(x, z) * np.exp(-(((house(x, z) - 0.8) / 0.4) ** 2)) * (street(x, z) > 2.5)), lambda n: u(0.6, 1.1, n), 0.01, 0.4))
    drift = lambda x, z, seed: L.smooth(0.12, 0.6, L.fbm(x, z, 15, 3, seed))
    add(more, "flowers_a", rows(grid(0.95, lambda x, z: 0.45 * long_(x, z) * drift(x, z, 230)), lambda n: u(0.7, 1.2, n), 0.01, 0.4))
    s = grid(0.86, lambda x, z: (at("wheat", x, z) < -0.45) * (0.985 - 0.5 * L.smooth(0.35, 0.6, L.fbm(x, z, 13, 2, 240))))
    add(more, "wheat", rows(s, lambda n: u(0.88, 1.1, n), 0.02, 0.6))
    reedy = lambda x, z: place.tame(x, z) * np.exp(-(((place.banks(x, z) - 0.2) / 0.45) ** 2)) * L.smooth(0.1, 0.5, L.noise(x, z, 13, 262)) * (np.hypot(x - BRIDGE[0], z - BRIDGE[1]) > 6)
    add(more, "reeds", rows(grid(0.45, lambda x, z: 0.5 * reedy(x, z)), lambda n: u(0.6, 1.1, n), 0.05))
    # Rock in the steep side.
    s = L.scatter(rng, 4.5, (AT[0] - 90, AT[1] + 30, AT[0] + 90, AT[1] + 150), lambda x, z: 0.5 * L.smooth(0.5, 0.9, L.slope(x, z)) * (wall(x, z) > 3) * (place.banks(x, z) > 1), tries=4000)
    k = rng.random(len(s))
    add(more, "boulder_a", rows(s[k < 0.4], lambda n: u(0.8, 1.7, n), 0.3, 0.75))
    add(more, "boulder_b", rows(s[(k >= 0.4) & (k < 0.75)], lambda n: u(0.9, 1.8, n), 0.25, 0.75))
    add(more, "rock_a", rows(s[k >= 0.75], lambda n: u(1.0, 1.9, n), 0.1, 0.8))
    place.rng, place.u, place.B, place.SHARE = keep_
    # Nothing big where people shoot, hang or sit.
    big = ("fir_", "pine_", "snag", "sapling", "oak", "birch", "linden", "apple", "willow", "bush_b", "boulder", "rock_", "log_", "stump", "roots", "branches")
    for k, r in more.items():
        if k.startswith(big) and len(r):
            U, V = r[:, 0] - AT[0], r[:, 2] - AT[1]
            r = r[~((np.abs(U + 34) < 28) & (np.abs(V + 94) < 6.2) | (np.hypot(U - GALLOWS[0], V - GALLOWS[1]) < 8.5) | (np.hypot(U - 71, V + 9) < 4.6) | (np.abs(U - CHURCH[1][0]) < 5) & (np.abs(V - CHURCH[1][1] - 14) < 5))]
        if len(r):
            add(out, k, r)


if __name__ == "__main__":
    from PIL import Image

    col = np.array([[0.36, 0.26, 0.17], [0.25, 0.33, 0.12], [0.33, 0.45, 0.18], [0.45, 0.36, 0.25], [0.5, 0.5, 0.48], [0.42, 0.42, 0.4], [0.47, 0.5, 0.25], [0.3, 0.22, 0.16], [0.56, 0.48, 0.36], [0.55, 0.53, 0.5], [0.33, 0.22, 0.14], [0.75, 0.65, 0.4]])
    x, z = np.meshgrid(np.arange(-256, 256, 0.5), np.arange(1040, L.Z1, 0.5))
    w, h = L.layers(x, z), L.ground(x, z)
    gz, gx = np.gradient(h, 0.5)
    im = ((w @ col) * (0.8 - 0.8 * gx - 0.5 * gz).clip(0.3, 1.4)[..., None]).clip(0, 1)
    im[L.clearing(x, z) < 0.4] *= 0.6
    d, along = L.near_stream(x, z)
    im[d < L.width(along)] = (0.15, 0.3, 0.4)
    im = (im * 255).astype(np.uint8).copy()
    for v in np.arange(-70, 0, 2.0):
        im[np.abs(h - v) < 0.05] = im[np.abs(h - v) < 0.05] * 0.6
    pix = lambda p: np.round((np.asarray(p, float) + AT - (-256, 1040)) * 2 * 16).astype(np.int32).reshape(-1, 1, 2)
    for k, at_, wide, deep, yaw, *_ in houses() + MARKET + LORDS + [CHURCH]:
        cv2.fillPoly(im, [pix(corners(*at_, wide, deep, yaw))], (190, 80, 60) if k.startswith("market") else ((90, 95, 110) if k in [n[0] for n in LORDS] else (150, 100, 70)), cv2.LINE_AA, 4)
        q = corners(*at_, wide, deep, yaw)
        cv2.line(im, tuple(pix(q[2])[0, 0].tolist()), tuple(pix(q[3])[0, 0].tolist()), (255, 235, 140), 2, cv2.LINE_AA, 4)
    for kit, x_, z_, yaw, y, long in walls():
        c, s = np.cos(yaw), np.sin(yaw)
        r = 3 * long if kit.startswith("wall_") and kit[5] in "abd" else 4
        p = [((x_ - AT[0]) - c * r, (z_ - AT[1]) + s * r), ((x_ - AT[0]) + c * r, (z_ - AT[1]) - s * r)]
        cv2.line(im, tuple(pix(p[0])[0, 0].tolist()), tuple(pix(p[1])[0, 0].tolist()), (235, 230, 215), 4 if r != 4 else 14, cv2.LINE_AA, 4)
    Image.fromarray(im).save("/tmp/hill.png")
    import town

    way = town.smooth_way(ROAD, 1.0)
    g = L.ground(way[:, 0], way[:, 1])
    grade = np.diff(cv2.blur(g.reshape(-1, 1), (1, 9)).ravel()) / np.hypot(*np.diff(way, axis=0).T)
    print("road", round(float(np.hypot(*np.diff(way, axis=0).T).sum())), "m, steepest", round(float(np.abs(grade).max()), 3), "houses", len(houses()), "gate", round(float(top(*spot(*GATE))), 1), "field", round(float(L.ground(60, 1320)), 1), "rise", round(float(L.ground(*RISE)), 1), "keep", round(float(top(*spot(0, 80))), 1), "river", round(float(L.water(1600)), 1))
