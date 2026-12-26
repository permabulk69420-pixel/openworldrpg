"""The town: where its streets run, what stands where, who fenced what. South of the forest, by the stream.

Everything is in world metres; north is -Z. Buildings turn about Y, and a yaw of 0 has the front door looking south.
"""

from functools import lru_cache

import cv2
import numpy as np

import hill
import land as L

S, N, E, W = 0.0, np.pi, np.pi / 2, -np.pi / 2

# --- the plan ------------------------------------------------------------------------------

# Streets: half width, how muddy (0 dry track, 1 churned mud), and the way they go.
STREETS = {
    "north": (2.3, 0.75, [(-27, 212), (-37, 224), (-47, 238), (-42, 255), (-28, 271), (-20.5, 288), (-28, 310), (-37, 336), (-45, 358), (-49, 378), (-49, 390)]),
    "south": (2.4, 0.9, [(-62, 412), (-69, 432), (-71, 458), (-67, 490), (-60, 525), (-53, 565), (-48, 600), (-46, 650)]),
    "east": (2.4, 0.85, [(-52, 399), (-34, 402), (-12, 405), (8, 408), (21, 409)]),
    "beyond": (2.0, 0.45, [(40, 409), (58, 411), (84, 418), (118, 430), (160, 437), (205, 446), (260, 462)]),
    "west": (2.1, 0.7, [(-84, 405), (-104, 412), (-128, 419), (-154, 420), (-184, 418), (-216, 424), (-262, 436)]),
    "mill": (1.5, 0.6, [(39, 408), (34, 396), (28, 380), (23, 366), (21, 358)]),
    "mage": (0.9, 0.2, [(-122, 418), (-139, 400), (-146, 380), (-142, 362), (-135, 351)]),
    "yard": (1.6, 0.8, [(-26, 402), (-24, 412), (-22, 418)]),
}
# What each guard walks: out along one side of these streets and back on the other. The third number is how long he stands there.
ROUNDS = {
    "guard_a": [(-20.5, 289, 12), (-28, 310, 0), (-37, 336, 0), (-45, 358, 0), (-49, 378, 0), (-48.5, 391, 0), (-49.5, 401, 7), (-54, 409.5, 0), (-66, 410, 9), (-78, 407.2, 0), (-88, 406.2, 0), (-104, 412, 0), (-128, 419, 6), (-154, 420, 0), (-172, 419, 12)],
    "guard_b": [(18.5, 409, 14), (8, 408, 0), (-12, 405, 0), (-34, 402, 0), (-47, 402, 8), (-54, 409, 0), (-62, 413, 0), (-69, 432, 0), (-71, 458, 6), (-67, 490, 0), (-60, 525, 0), (-53, 565, 0), (-50, 584, 12)],
}
GREEN = (-66, 398, 24, 15)  # the open place in the middle: centre and half sizes
POND = (-83, 399, 6.6, 4.4)
BRIDGE = (30.6, 409.0)
DEER = [(34, 272, 3), (-150, 556, 2), (-13, 36, 2)]  # where they are found, and how many together

# kit, x, z, yaw. The ground is levelled under each one.
BUILDINGS = [
    ("inn", -65, 371, S), ("church", -119, 387, S), ("smithy", -29, 387, S), ("mill", 14.6, 352, S), ("mage_house", -134, 340, 0.45),
    # the north street
    ("cottage_c", -34, 293, E), ("cottage_a", -49, 326, E - 0.12), ("cottage_b", -13, 312, W + 0.12), ("cottage_d", -28.5, 350, W + 0.1),
    ("cottage_d", -53.5, 350, E + 0.05),
    # round the green
    ("cottage_d", -92, 373, S + 0.5), ("cottage_a", -90, 424, N - 0.45), ("cottage_c", -44, 421, N + 0.12),
    # the south street
    ("cottage_b", -87, 450, E), ("farmhouse", -88, 477, E), ("cottage_c", -82, 508, E - 0.1), ("cottage_a", -52, 452, W), ("cottage_d", -51, 476, W + 0.08), ("cottage_b", -44, 505, W + 0.12), ("cottage_a", -38, 545, W + 0.12),
    ("cottage_d", -73, 531, E - 0.1),
    # the west lane
    ("cottage_a", -149, 406, S), ("cottage_c", -147, 435, N), ("farmhouse", -183, 401, S), ("cottage_b", -176, 434, N),
    # over the bridge
    ("stable", 66, 397, S - 0.12), ("cottage_a", 66, 429, N + 0.2), ("barn_a", 98, 437, N + 0.22), ("barn_b", 98, 406, S),
    ("cottage_b", 50, 424.5, N + 0.12),
    # the east street
    ("cottage_b", -6, 391.5, S + 0.08), ("cottage_c", 5, 423.5, N + 0.05),
    # farm buildings behind
    ("barn_a", -121, 486, E), ("shed", -104, 466, E), ("barn_b", -112, 512, S), ("barn_a", -209, 444, E), ("coop", -101, 494, S), ("shed", -196, 378, S),
    ("coop", -160, 446, E), ("shed", -62, 330, E), ("coop", -13, 324, N), ("shed", -32, 459, W), ("coop", -104, 431, E), ("shed", 82, 393, S), ("shed", 27, 344, W), ("coop", -46, 301, E),
]
BUTCHER = E + 0.2  # which way his stall faces
# Things that stand on their own. A tilt of 0 keeps them upright.
THINGS = [
    ("well", -76, 388.5, 0.3), ("bridge", *BRIDGE, 0.0), ("runestone", -55, 404, 2.6), ("noticeboard", -78, 381.5, S + 0.3), ("shrine", -35.9, 322.3, E + 0.2), ("shrine", -62.6, 545, E), ("shrine", 47, 404, S),
    ("stall_a", -57, 384.5, S + 0.1), ("stall_b", -51.5, 385.5, S - 0.12), ("stall_c", -86, 391, BUTCHER), ("wagon", -42, 395, 0.35), ("cart", -58, 377.8, 1.5), ("cart", 84, 404, 2.2), ("cart", -107, 499, 0.7), ("cart", -192, 412, 1.3), ("wagon", -112, 471, 2.8),
    ("lantern", -73, 378.5, 0), ("lantern", -47, 393, 2.16), ("lantern", -87.9, 409.3, 1.95), ("lantern", 21, 412.4, 1.57), ("lantern", 40.5, 405.6, -2.78), ("lantern", -60.7, 417.1, 2.74), ("lantern", -38.6, 348.5, 2.78), ("lantern", -104, 408, -1.22),
    ("lantern", -63.6, 376.7, -1.57), ("lantern", -27.1, 300.1, -0.37), ("lantern", -67.4, 463, -3.04), ("lantern", -140, 423.2, 1.61), ("lantern", -13, 408.4, 1.42), ("lantern", 56, 407.4, -1.77), ("lantern", 18.4, 361, 0.22),
    ("table", -71, 379.5, 0.1), ("table", -61.5, 379.8, 1.6), ("barrels", -75.5, 374, 0.4), ("barrels", -22.8, 391, 1.2), ("crates", -54.5, 376, 2.0), ("sacks", 23.6, 357.2, 0.5), ("sacks", 20.8, 347.5, 2.2), ("barrel", -55.2, 373.5, 0), ("barrel", -34.6, 383, 0),
    ("haystack", -128, 501, 0), ("haystack", -120, 526, 1.0), ("haystack", 118, 402, 0), ("haystack", 126, 407, 2.0), ("haystack", -216, 462, 0.4), ("haystack", 150, 470, 1.4), ("haystack", 172, 482, 0.2), ("haystack", -170, 470, 1.9),
    ("hayrack", 78, 352, 0.3), ("hayrack", -130, 292, 1.2), ("hayrack", 96, 480, 0.6), ("trough", 60, 387, 0.0), ("trough", 88, 346, 0.8), ("trough", -112, 300, 0.2), ("trough", 84, 474, 1.3), ("trough", -79, 384.6, 0.2),
    ("beehives", -152, 352, S), ("beehives", -20, 476, W), ("plough", -122, 474, 0.6), ("plough", -205, 402, 1.8), ("midden", -101, 477, 0), ("midden", 76, 389.5, 0), ("midden", -198, 392, 0), ("midden", -44, 284, 0),
    ("scarecrow", -170, 520, 0.4), ("scarecrow", 128, 292, 2.4), ("scarecrow", -184, 368, 1.0), ("ladder", 91.4, 439, N + 0.22),
    ("beehives", -146.5, 335, 2.0), ("lantern", -138.4, 353.1, -0.57), ("lantern", -141.6, 383, -2.96), ("crystal", 6, 250, 1.0), ("wardpost", -47.4, 250.5, 1.2), ("wardpost", -39.6, 253, 4.4), ("barrel", -137.6, 343.9, 0), ("table", -130.3, 342.6, 0.45), ("wardpost", -58, 604, N), ("wardpost", -40, 603, N),
    # the practice yard by the smithy
    ("dummy", -15.6, 419.8, N), ("dummy", -11.6, 421.6, N + 0.4), ("dummy", -14.6, 424.0, N - 0.3), ("rack", -28.6, 418.3, 2.5), ("target", -9.5, 430.5, W + 0.35), ("target", -9.2, 427, W + 0.1), ("bench", -30.75, 425.6, E), ("barrel", -31.2, 418.6, 0),
]
# What the herbalist grows, beside her house. The first side is towards it.
HERB_GARDEN = [(-130.4, 333.3), (-126.9, 340.5), (-119.3, 336.8), (-122.8, 329.6)]
YARD = [(-32, 415.5), (-7, 416), (-6.5, 433), (-32.5, 432)]
RING = (-25.3, 424.9, 4.4)  # the sparring ring in it: its middle and how far it is to the rail. It is open to the north
# Marks for archers down the lane between the apple trees, and where the bow stands.
BUTTS = [("target", -17.4, 450.5, N), ("target", -17.6, 468.0, N + 0.06), ("bow_stand", -15.3, 431.6, N)]
RING_BENCHES = [(-25.0, 430.45, S), (-21.3, 429.0, S + 0.78), (-19.75, 425.2, E)]
CHURCHYARD = [(-140, 370), (-101, 371), (-99, 401), (-138, 407)]
MILL_WHEEL = (14.6 - 5.2, 352.0)  # its axle, 0.9 m above the mill's floor
CHURCHYARD_GATE = (-113, 404.6)

# Fields: what grows there and the corners.
FIELDS = [
    ("wheat", [(-226, 460), (-138, 458), (-136, 534), (-222, 540)]), ("soil", [(-224, 345), (-160, 343), (-158, 384), (-222, 390)]), ("wheat", [(62, 262), (196, 258), (200, 318), (64, 316)]),
    ("soil", [(-34, 572), (-10, 566), (-14, 600), (-38, 602)]), ("soil", [(112, 484), (206, 492), (202, 520), (110, 512)]), ("stubble", [(-128, 548), (-72, 556), (-66, 598), (-126, 596)]),
]
# Paddocks: corners, where the gate is (along which side, how far), and how closely they are grazed.
PADDOCKS = [
    ([(-206, 262), (-66, 258), (-72, 300), (-82, 326), (-118, 322), (-204, 334)], (1, 0.5), 0.75), ([(54, 326), (196, 328), (200, 392), (130, 394), (58, 384)], (3, 0.55), 0.6), ([(46, 452), (92, 460), (100, 552), (42, 556)], (0, 0.5), 0.7),
    ([(112, 450), (214, 464), (208, 482), (110, 474)], (0, 0.25), 0.3), ([(-132, 436), (-112, 434), (-108, 458), (-130, 460)], (1, 0.5), 0.9),
]
ORCHARDS = [([(-36, 438), (-2, 436), (-6, 498), (-30, 496)], 6.6), ([(-160, 344), (-150, 330), (-112, 344), (-112, 366), (-128, 368)], 6.2), ([(82, 446), (126, 446), (124, 449), (84, 449)], 5.5)]
# Old trees that have been left standing.
TREES = [
    ("linden", -64, 396, 0.4, 1.0), ("oak", 52, 440, 1.0, 1.0), ("oak", -154, 454, 2.0, 1.05), ("linden", -143, 396, 1.2, 0.72), ("oak", 132, 322, 0.5, 1.1), ("oak", -96, 312, 2.2, 0.95), ("birch", -56, 268, 0, 1.0), ("birch", -55, 276, 1, 0.8), ("birch", 2, 296, 2, 0.95), ("birch", -118, 352, 3, 0.9), ("birch", -152, 366, 3, 1.05),
    ("birch", 104, 392, 1, 1.0), ("birch", 110, 396, 2, 0.85), ("oak", 206, 420, 0, 1.0), ("oak", -78, 566, 1, 1.0), ("birch", -98, 540, 0, 1.0), ("oak", 60, 566, 3, 0.95), ("linden", 44, 392, 0.2, 0.62), ("birch", -205, 356, 0.6, 1.0), ("oak", -128, 270, 0.9, 0.85),
]
HEDGES = [[(-226, 456), (-180, 453), (-136, 454)], [(60, 322), (120, 320), (198, 323)], [(-208, 338), (-160, 339)], [(106, 556), (212, 532)], [(-232, 400), (-228, 456)], [(210, 330), (214, 400), (218, 456)], [(-64, 256), (-60, 298)], [(38, 446), (36, 556)]]

# --- masks ---------------------------------------------------------------------------------

# A picture of the town's ground at 0.25 m, to ask questions of.
RX, RZ, RS = -260.0, 190.0, 0.25
RW, RH = 2080, 1840


def _pix(points):
    p = (np.asarray(points, float) - (RX, RZ)) / RS
    return (p * 16).round().astype(np.int32).reshape(-1, 1, 2)


def _sample(mask, x, z, outside=0.0):
    u, v = (np.asarray(x, float) - RX) / RS, (np.asarray(z, float) - RZ) / RS
    x_, z_ = np.broadcast_arrays(u, v)
    out = cv2.remap(mask.astype(np.float32), x_.astype(np.float32).reshape(-1, 1).copy(), z_.astype(np.float32).reshape(-1, 1).copy(), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=outside) if x_.size < 32000 else _remap_big(mask, x_, z_, outside)
    return out.reshape(x_.shape).astype(float)


def _remap_big(mask, u, v, outside):
    flat_u, flat_v, parts = u.ravel(), v.ravel(), []
    for i in range(0, flat_u.size, 30000):
        parts.append(cv2.remap(mask.astype(np.float32), flat_u[i : i + 30000].astype(np.float32).reshape(-1, 1), flat_v[i : i + 30000].astype(np.float32).reshape(-1, 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=outside).ravel())
    return np.concatenate(parts)


@lru_cache(None)
def footprints():
    """Half width and half depth of every kit, from its model."""
    import kits

    return {k: tuple(np.max([np.abs(p["pos"][:, [0, 2]]).max(0) for p in v["LOD0"]], 0)) for k, v in kits.everything().items()}


SIZES = {"cottage_a": (4.8, 3.4), "cottage_b": (4.4, 3.2), "cottage_c": (6, 3.6), "cottage_d": (3.8, 3.4), "farmhouse": (7.4, 4.8), "inn": (8.8, 5.4), "barn_a": (7.3, 4.3), "barn_b": (4.7, 3.2), "stable": (6.7, 2.7), "shed": (1.9, 1.6), "coop": (1.0, 0.8), "church": (11, 4.6), "smithy": (4.6, 4.2), "mill": (4.8, 3.9), "mage_house": (6, 4.4)}


def box(kit, x, z, yaw, grow=0.0):
    w, d = SIZES[kit]
    c, s = np.cos(yaw), np.sin(yaw)
    return [(x + c * a * (w + grow) + s * b * (d + grow), z - s * a * (w + grow) + c * b * (d + grow)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


@lru_cache(None)
def masks():
    blank = lambda: np.zeros((RH, RW), np.uint8)
    far = lambda m: cv2.distanceTransform((m == 0).astype(np.uint8), cv2.DIST_L2, 5) * RS
    m = {}
    road, mud = blank(), np.zeros((RH, RW), np.float32)
    best = np.full((RH, RW), 99.0, np.float32)
    centre = best.copy()
    for half, wet, way in STREETS.values():
        line = blank()
        cv2.polylines(line, [_pix(smooth_way(way))], False, 255, 1, cv2.LINE_AA, 4)
        d = far(line > 60) - half
        mud = np.where(d < best, wet, mud)
        centre = np.where(d < best, d + half, centre)
        best = np.minimum(best, d)
    m["centre"] = centre
    m["street"], m["wet"] = best, cv2.GaussianBlur(mud, (0, 0), 12)
    x, z = np.meshgrid(RX + np.arange(RW) * RS, RZ + np.arange(RH) * RS)
    n = L.fbm(x, z, 9, 3, 200)
    m["green"] = (np.hypot((x - GREEN[0]) / GREEN[2], (z - GREEN[1]) / GREEN[3]) - 1) * GREEN[3] + 1.6 * n
    m["pond"] = (np.hypot((x - POND[0]) / POND[2], (z - POND[1]) / POND[3]) - 1) * POND[3] + 0.9 * n
    built = blank()
    for b in BUILDINGS:
        cv2.fillPoly(built, [_pix(box(*b))], 255, cv2.LINE_8, 4)
    m["house"] = far(built)
    for name, group in (("wheat", [p for k, p in FIELDS if k == "wheat"]), ("soil", [p for k, p in FIELDS if k == "soil"]), ("stubble", [p for k, p in FIELDS if k == "stubble"]), ("paddock", [p for p, _, _ in PADDOCKS]), ("orchard", [p for p, _ in ORCHARDS]), ("yard", [YARD]), ("churchyard", [CHURCHYARD]), ("herb_garden", [HERB_GARDEN])):
        a = blank()
        for p in group:
            cv2.fillPoly(a, [_pix(p)], 255, cv2.LINE_8, 4)
        inner = cv2.distanceTransform((a > 0).astype(np.uint8), cv2.DIST_L2, 5) * RS
        m[name] = far(a) - inner  # negative inside
    graze = np.zeros((RH, RW), np.float32)
    for p, _, g in PADDOCKS:
        a = blank()
        cv2.fillPoly(a, [_pix(p)], 255, cv2.LINE_8, 4)
        graze[a > 0] = g
    m["graze"] = cv2.GaussianBlur(graze, (0, 0), 3)
    plots = blank()
    for corners, *_ in gardens():
        cv2.fillPoly(plots, [_pix(corners)], 255, cv2.LINE_8, 4)
    inner = cv2.distanceTransform((plots > 0).astype(np.uint8), cv2.DIST_L2, 5) * RS
    m["garden"] = far(plots) - inner
    return m


def at(name, x, z, outside=99.0):
    return _sample(masks()[name], x, z, outside)


def smooth_way(way, step=1.0):
    """A curve through the points, one every `step` metres."""
    p = np.asarray(way, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        n = max(2, int(np.hypot(*(p[i + 1] - p[i])) / step))
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
        out.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3))
    out.append(p[-2][None])
    return np.concatenate(out)


@lru_cache(None)
def rounds(side=0.95):
    """The guards' rounds as closed ways: x, z, and how long he stands there."""
    out = {}
    for who, way in ROUNDS.items():
        p, stay = np.float64([q[:2] for q in way]), [q[2] for q in way]
        d = np.diff(p, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        t = np.vstack([d[:1], d[:-1] + d[1:], d[-1:]])
        t /= np.linalg.norm(t, axis=1)[:, None]
        right = np.c_[-t[:, 1], t[:, 0]] * side
        there, back = p + right, (p - right)[::-1]
        out[who] = [[*a.round(2).tolist(), s] for a, s in zip(there, stay)] + [[*a.round(2).tolist(), 0] for a in back]
    return out


def gardens():
    """A fenced plot behind each home, where there is room: its corners, and which house it belongs to."""
    blank = np.zeros((RH, RW), np.uint8)
    for half, _, way in STREETS.values():
        cv2.polylines(blank, [_pix(smooth_way(way))], False, 255, int((2 * half + 1.6) / RS), cv2.LINE_8, 4)
    for b in BUILDINGS:
        cv2.fillPoly(blank, [_pix(box(*b, 0.5))], 255, cv2.LINE_8, 4)
    for k, x, z, *_ in THINGS:
        cv2.circle(blank, tuple(int(v) for v in _pix([(x, z)])[0, 0]), int(1.6 / RS * 16), 255, -1, cv2.LINE_8, 4)
    for p in [YARD, CHURCHYARD] + [p for p, _, _ in PADDOCKS] + [p for _, p in FIELDS] + [p for p, _ in ORCHARDS]:
        cv2.fillPoly(blank, [_pix(p)], 255, cv2.LINE_8, 4)
    z = np.arange(190, 650, 0.5)
    cv2.polylines(blank, [_pix(np.c_[L.stream(z), z])], False, 255, int(9 / RS), cv2.LINE_8, 4)
    cv2.ellipse(blank, tuple(int(v) for v in ((GREEN[0] - RX) / RS, (GREEN[1] - RZ) / RS)), (int(GREEN[2] / RS), int(GREEN[3] / RS)), 0, 0, 360, 255, -1)
    rng = np.random.default_rng(41)
    out = []
    for i, (kit, x, z, yaw) in enumerate(BUILDINGS):
        if not (kit.startswith("cottage") or kit in ("farmhouse", "mage_house")):
            continue
        w, d = SIZES[kit]
        c, s = np.cos(yaw), np.sin(yaw)
        spot = lambda a, b: (x + c * a + s * b, z - s * a + c * b)
        done = False
        for back in ((0, -1), (1, 0), (-1, 0)):
            for deep in (13, 11, 9, 7.5, 6):
                for wide in (w + 1.0, w, w * 0.8):
                    if back[0] == 0:
                        c4 = [spot(-wide, -d - 1.1), spot(wide, -d - 1.1), spot(wide, -d - 1.1 - deep), spot(-wide, -d - 1.1 - deep)]
                    else:
                        q = back[0]
                        c4 = [spot(q * (w + 1.1), -d), spot(q * (w + 1.1), d), spot(q * (w + 1.1 + deep), d), spot(q * (w + 1.1 + deep), -d)]
                    test = np.zeros_like(blank)
                    cv2.fillPoly(test, [_pix(c4)], 255, cv2.LINE_8, 4)
                    if not (blank[test > 0]).any():
                        cv2.fillPoly(blank, [_pix(c4)], 255, cv2.LINE_8, 4)
                        out.append((c4, i, bool(rng.random() < 0.6)))
                        done = True
                        break
                if done:
                    break
            if done:
                break
    return out


@lru_cache(None)
def fronts():
    """Fences between the homes and the street: lines of points, and which kind."""
    rng = np.random.default_rng(12)
    homes = [b for b in BUILDINGS if b[0].startswith(("cottage", "farmhouse"))]
    kinds = rng.choice(["fence_wattle", "fence_pale", "fence_rail"], len(homes), p=[0.5, 0.25, 0.25])
    things = np.array([t[1:3] for t in THINGS])
    out = []
    for name, (half, _, way) in STREETS.items():
        if name in ("yard", "mage"):
            continue
        p = smooth_way(way, 0.5)
        t = np.gradient(p, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        for side in (-1, 1):
            q = p + side * np.c_[-t[:, 1], t[:, 0]] * (half + 1.7 + 0.35 * L.noise(p[:, 0], p[:, 1], 11, 300 + side)[:, None])
            free = (at("street", *q.T) > 1.1) & (at("house", *q.T) > 0.9) & (at("green", *q.T) > 0.5) & (at("pond", *q.T) > 0.8) & (at("garden", *q.T) > 0.3)
            for area in ("yard", "churchyard", "paddock", "wheat", "soil", "stubble", "orchard"):
                free &= at(area, *q.T) > 0.8
            free &= np.min(np.hypot(q[:, None, 0] - things[None, :, 0], q[:, None, 1] - things[None, :, 1]), 1) > 1.7
            free &= np.abs(q[:, 0] - L.stream(q[:, 1])) > 9
            whose = np.full(len(q), -1)
            for i, (kit, x, z, yaw) in enumerate(homes):
                w, d = SIZES[kit]
                a = (q[:, 0] - x) * np.cos(yaw) - (q[:, 1] - z) * np.sin(yaw)
                b = (q[:, 0] - x) * np.sin(yaw) + (q[:, 1] - z) * np.cos(yaw)
                away = np.hypot(np.maximum(np.abs(a) - w, 0), np.maximum(np.abs(b) - d, 0))
                # A way in before the door.
                whose[(away < 11) & (np.abs(a) < w + 7.5)] = i
                free &= ~((np.abs(a) < 1.9) & (b > 0) & (b < d + 14))
            free &= whose >= 0
            run = []
            for i in range(len(q) + 1):
                if i < len(q) and free[i] and (not run or whose[run[-1]] == whose[i]):
                    run.append(i)
                    continue
                n = len(run) // 6
                if n >= 1:
                    out.append((q[run[0] : run[0] + n * 6 + 1 : 6], str(kinds[whose[run[0]]])))
                run = [i] if i < len(q) and free[i] else []
    return out


def open_land(x, z):
    """1 on the town's fields and streets, 0 in the woods round them."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    n = 24 * L.fbm(x, z, 105, 3, 210) + 7 * L.fbm(x, z, 27, 2, 215)
    side = 1 - L.smooth(-6, 6, np.abs(x + 2) - 226 + n)
    # The wood comes down furthest along the slopes, and the road leaves it in a bay.
    top = z - 247 + 0.8 * n + 18 * np.exp(-(((x + 46) / 34) ** 2)) - 0.004 * np.clip(np.abs(x + 20) - 70, 0, 200) ** 1.6
    return side * L.smooth(-6, 6, top) * (1 - L.smooth(-6, 6, z - 606 + n))


# --- the ground ----------------------------------------------------------------------------


def level(x, z, h):
    """Shape the land for people: level under the houses, a mound for the church, a pond, ramps to the bridge."""
    if np.max(z) < 200:
        return h
    pick = z[:, 0] > 150
    X, Z, H = x[pick], z[pick], h[pick].copy()
    # The road comes out of the forest on a rise, with the whole town below.
    H += 6.5 * np.exp(-(((X + 50) / 31) ** 2) - ((Z - 235) / 26) ** 2) * L.smooth(5, 19, np.abs(X - L.stream(Z)))
    H += 1.5 * np.exp(-((np.hypot((X + 119) / 24, (Z - 388) / 19)) ** 4))
    H += 0.35 * np.exp(-((np.hypot(X + 55, Z - 404) / 4.2) ** 4))
    street = at("street", X, Z)
    # Streets are worn down between the wheels.
    H -= 0.16 * (1 - L.smooth(-1.2, 0.8, street))
    pond = at("pond", X, Z)
    # A hollow dug for the cattle: shallow at the edge, deep enough to swim in the middle, with a low bank all round that
    # keeps the water in on the side where the land falls away.
    top = pond_level()
    bowl = top + np.where(pond < 0, -0.95 * L.smooth(0.1, -3.0, pond), 0.15 * L.smooth(0.0, 0.9, pond))
    dip = 1 - L.smooth(-0.2, 3.2, pond)
    H = H * (1 - dip) + bowl * dip
    H = np.where((pond > 0) & ((Z < L.END) | hill.now["old"]), np.maximum(H, top + 0.15 * L.smooth(0.0, 0.9, pond) - 0.075 * np.maximum(pond - 1.2, 0) ** 1.2), H)
    for kit, bx, bz, yaw in BUILDINGS:
        w, d = SIZES[kit]
        near = (np.abs(X - bx) < w + d + 8) & (np.abs(Z - bz) < w + d + 8)
        if kit == "mill":
            floor = L.water(bz) + 1.15
        else:
            floor = H[near][np.hypot(X[near] - bx, Z[near] - bz) < 3].mean() + 0.06
        c, s = np.cos(yaw), np.sin(yaw)
        a = np.abs((X[near] - bx) * c - (Z[near] - bz) * s) - w - 0.5
        b = np.abs((X[near] - bx) * s + (Z[near] - bz) * c) - d - 0.5
        away = np.hypot(np.maximum(a, 0), np.maximum(b, 0))
        k = 1 - L.smooth(0.2, 5.0, away)
        if kit == "mill":
            # Not into the stream.
            sd, along = L.near_stream(X[near], Z[near])
            k = k * L.smooth(-0.1, 0.9, sd - L.width(along))
        H[near] = H[near] * (1 - k) + floor * k
    # Somebody made it even where a stall or a table was to stand.
    for kit, tx, tz, *_ in THINGS:
        if kit in ("stall_a", "stall_b", "stall_c", "table", "barrels", "crates", "sacks", "haystack", "hayrack", "trough", "well", "beehives"):
            wide = 1.3
        elif kit == "runestone":
            wide = 3.7  # with the small stones round it
        else:
            continue
        near = (np.abs(X - tx) < wide + 2.5) & (np.abs(Z - tz) < wide + 2.5)
        d = np.hypot(X[near] - tx, Z[near] - tz)
        k = 1 - L.smooth(wide, wide + 1.9, d)
        H[near] = H[near] * (1 - k) + H[near][d < 1.3].mean() * k
    # Up to the ends of the bridge.
    bx, bz = BRIDGE
    top = L.water(bz) + 1.3
    for side in (-1, 1):
        a, b = side * (X - bx) - 7, np.abs(Z - bz)
        k = (1 - L.smooth(1.7, 4.2, b)) * (1 - L.smooth(2, 13, a)) * L.smooth(-2.6, -0.6, a)
        H = np.maximum(H, H * (1 - k) + top * k)
    # Room for the mill's wheel to dip in the stream.
    wx, wz = MILL_WHEEL
    k = (1 - L.smooth(1.1, 1.7, np.abs(X - wx))) * (1 - L.smooth(2.4, 3.4, np.abs(Z - wz)))
    H = H * (1 - k) + np.minimum(H, L.water(wz) - 0.5) * k
    out = h.copy()
    out[pick] = H
    return out


@lru_cache(None)
def pond_level():
    return float(L.height(np.array(POND[0]), np.array(POND[1]))) - 0.46


def layers(x, z, w, out, n1, n2):
    """Paint the town's ground over the forest's. Columns are in the order of land.LAYERS."""
    if np.max(z) < 200:
        return w
    I = {k: i for i, k in enumerate(L.LAYERS)}
    open_ = open_land(x, z)
    put = lambda name, k: w.__setitem__(..., w * (1 - k)[..., None]) or w.__setitem__((..., I[name]), w[..., I[name]] + k)
    w /= w.sum(-1, keepdims=True)
    # Meadow everywhere, greener in patches and near the water.
    bank = 1 - L.smooth(0.2, 1.8, out + 0.9 * n1)
    put("meadow", open_ * (1 - bank))
    lush = L.smooth(0.05, 0.6, n2 + 0.6 * np.exp(-((out / 14) ** 2)) - 0.2)
    put("grass", open_ * (1 - bank) * 0.85 * lush)
    # Paddocks are grazed short, and bare where the animals stand.
    pad = at("paddock", x, z)
    graze = at("graze", x, z, 0)
    put("dirt", (1 - L.smooth(-1.5, 0.3, pad)) * graze * L.smooth(0.15, 0.6, n1 + 0.5 * n2 + 0.25 * np.exp(-((pad + 2.5) / 2) ** 2)) * 0.9)
    for name, kind, ragged in (("wheat", "soil", 0.3), ("soil", "soil", 0.5), ("stubble", "straw", 0.6)):
        put(kind, 1 - L.smooth(-0.5, 0.4, at(name, x, z) + ragged * n1))
    put("soil", (1 - L.smooth(-0.9, 0.0, np.minimum(at("garden", x, z), at("herb_garden", x, z)) + 0.4 * n1)) * 0.55)
    put("dirt", (1 - L.smooth(-1.5, 0.4, at("yard", x, z) + 0.6 * n1)) * 0.95)
    # The green is worn grass; round the houses it is trodden earth, and straw by the barns.
    green = 1 - L.smooth(-2.5, 1.0, at("green", x, z))
    put("grass", green * 0.6)
    house = at("house", x, z)
    put("dirt", (1 - L.smooth(0.3, 2.6, house + 1.0 * n1 + 0.7 * n2)) * 0.95)
    put("mud", green * L.smooth(-0.15, 0.45, n1 + 0.8 * n2 - 0.12) * 0.9)
    street = at("street", x, z) + 0.9 * n1
    wet = at("wet", x, z, 0)
    put("dirt", 1 - L.smooth(-0.6, 0.9, street))
    ruts = L.smooth(0.0, 0.6, n2 * 0.9 + n1 * 0.6 + wet * 0.9 - 0.42)
    put("mud", (1 - L.smooth(-1.0, 0.4, street)) * ruts)
    # Two ruts from the wheels, and on the quiet lanes grass between them.
    mid = at("centre", x, z)
    put("grass", np.exp(-((mid / 0.34) ** 2)) * L.smooth(0.75, 0.3, wet) * L.smooth(-0.35, 0.25, n2 + 0.5 * n1))
    put("mud", np.exp(-(((mid - 0.74 - 0.16 * n1) / 0.21) ** 2)) * L.smooth(-0.55, 0.1, n2 + 0.6 * wet) * 0.95)
    # Stones laid before the inn and the church, and at the well.
    laid = np.minimum(np.minimum(np.hypot((x + 65) / 1.35, z - 379) - 5.6, np.hypot((x + 113) / 0.55, z - 397) - 5.0), np.hypot(x + 76, z - 388.5) - 2.6)
    put("cobble", (1 - L.smooth(-0.7, 0.5, laid + 0.9 * n1)) * 0.95)
    put("straw", (1 - L.smooth(0.2, 2.2, np.minimum.reduce([np.hypot(x - bx, z - bz) - 6.5 for k, bx, bz, _ in BUILDINGS if k in ("barn_a", "barn_b", "stable")]) + 1.6 * n1)) * 0.6)
    put("mud", (1 - L.smooth(-0.8, 1.6, at("pond", x, z) + 0.4 * n1)) * 0.9)
    put("rock", np.zeros_like(open_))
    return w


if __name__ == "__main__":
    from PIL import Image

    col = np.array([[0.36, 0.26, 0.17], [0.25, 0.33, 0.12], [0.33, 0.45, 0.18], [0.45, 0.36, 0.25], [0.5, 0.5, 0.48], [0.42, 0.42, 0.4], [0.47, 0.5, 0.25], [0.3, 0.22, 0.16], [0.56, 0.48, 0.36], [0.55, 0.53, 0.5], [0.33, 0.22, 0.14], [0.75, 0.65, 0.4]])
    a, b = np.arange(-256, 256, 0.5), np.arange(196, 640, 0.5)
    x, z = np.meshgrid(a, b)
    w = L.layers(x, z)
    h = L.ground(x, z)
    gz, gx = np.gradient(h, 0.5)
    shade = (0.75 - 1.1 * gx).clip(0.3, 1.3)
    im = ((w @ col) * shade[..., None]).clip(0, 1)
    d, al = L.near_stream(x, z)
    im[d < L.width(al)] = (0.15, 0.3, 0.4)
    im[(at("pond", x, z) < -0.6)] = (0.2, 0.32, 0.38)
    im[(L.clearing(x, z) < 0.4)] *= 0.62
    im = cv2.resize((im * 255).astype(np.uint8), None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR)
    pix = lambda p: ((np.asarray(p, float) - (-256, 196)) * 4).round().astype(np.int32).reshape(-1, 1, 2)
    for k in BUILDINGS:
        cv2.fillPoly(im, [pix(box(*k))], (150, 70, 50), cv2.LINE_AA)
        q = box(*k)
        cv2.line(im, tuple(pix(q[2:3])[0, 0].tolist()), tuple(pix(q[3:4])[0, 0].tolist()), (255, 230, 120), 3, cv2.LINE_AA)
        cv2.putText(im, k[0], tuple((pix([k[1:3]])[0, 0] - (30, 0)).tolist()), 0, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
    for corners, *_ in gardens():
        cv2.polylines(im, [pix(corners)], True, (240, 200, 150), 2, cv2.LINE_AA)
    for p, _, _ in PADDOCKS:
        cv2.polylines(im, [pix(p)], True, (250, 240, 200), 2, cv2.LINE_AA)
    for p in (YARD, CHURCHYARD):
        cv2.polylines(im, [pix(p)], True, (255, 255, 255), 2, cv2.LINE_AA)
    for p, _ in fronts():
        cv2.polylines(im, [pix(p)], False, (255, 160, 90), 3, cv2.LINE_AA)
    for p in HEDGES:
        cv2.polylines(im, [pix(p)], False, (40, 110, 30), 6, cv2.LINE_AA)
    for k, tx, tz, *_ in TREES:
        cv2.circle(im, tuple(pix([(tx, tz)])[0, 0].tolist()), 20, (60, 130, 40), -1, cv2.LINE_AA)
    for k, tx, tz, *_ in THINGS:
        cv2.circle(im, tuple(pix([(tx, tz)])[0, 0].tolist()), 4, (255, 60, 200), -1, cv2.LINE_AA)
    Image.fromarray(im).save("/tmp/town.png")
    print("gardens", len(gardens()), "heights", h.min(), h.max())
