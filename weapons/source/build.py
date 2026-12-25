"""Build the watchman's arming sword and round shield in the game's grip coordinates."""

import numpy as np
from mesh import Mesh, distances

Y = (1, 2, 0)
X = (2, 0, 1)


def stud(m, at, r, side=1, brass=True, axes=(0, 1, 2), n=12):
    # A shallow domed head with a shoulder peened into the plate.
    profile = [(0, -0.59), (0.48, -0.545), (0.85, -0.39), (1.0, -0.21), (0.98, 0.16)]
    v = np.linspace(0.02, 0.46, len(profile)) + (0.0 if brass else 0.52)
    m.lathe([(a * r, b * r) for a, b in profile], "pin", n, at, axes, side, v=v, light=[1.0, 1.0, 1.0, 0.85, 0.42])


def grip(m, low, high, offset=0):
    # Reuse the 35.6 mm round grasp measured by tools/grips.py, right down to the pinky.
    profile = [
        (17.55, low - 2),
        (17.76, low + 3),
        (17.8, low + 7),
        (17.8, high - 7),
        (17.76, high - 3),
        (17.55, high + 2),
    ]
    m.lathe(profile, "hide", 32, (0, 0, offset), Y, metal=0, light=[0.27, 0.72, 1, 1, 0.72, 0.27])
    for end, sign in [(low, -1), (high, 1)]:
        section = [
            (17, -0.8),
            (18, -0.5),
            (18.55, 0.25),
            (18.55, 1.5),
            (18.0, 2),
            (18.1, 2.6),
            (18.65, 3.3),
            (18.65, 5.3),
            (18.0, 6),
            (15.0, 6.3),
            (6.0, 7.0),
        ]
        p = [(r, end + sign * y) for r, y in section[::sign]]
        m.lathe(
            p,
            "pin",
            36,
            (0, 0, offset),
            Y,
            v=0.04 + 0.42 * distances(p),
            light=[0.6, 0.91, 1, 1, 0.55, 0.53, 0.97, 1, 0.9, 0.65, 0.45][::sign],
        )


def blade(m):
    # A shallow lenticular grind, with a broad centre fuller fading out before the point.
    levels = np.array(
        [
            (68, 26.4, 3.6),
            (78, 26.4, 3.6),
            (98, 26.1, 3.5),
            (120, 25.6, 3.45),
            (220, 23, 3.25),
            (440, 19.3, 2.95),
            (625, 15.4, 2.52),
            (664, 14.6, 2.43),
            (686, 14.1, 2.35),
            (698, 13.8, 2.3),
            (708, 13.5, 2.25),
            (740, 12.6, 2.12),
            (798, 10.1, 1.9),
            (837, 7.5, 1.59),
            (864, 4.4, 1.14),
            (878, 1.9, 0.72),
            (885, 0.045, 0.055),
        ]
    )
    x = np.array([0, 0.093, 0.184, 0.259, 0.305, 0.34, 0.367, 0.395, 0.44, 0.67, 0.884, 0.904, 0.988, 1.0])
    x = np.r_[-x[:0:-1], x]
    a = abs(x)
    grind = np.interp(
        a,
        [0, 0.32, 0.395, 0.44, 0.67, 0.884, 0.904, 0.988, 1],
        [1.07, 1.015, 1.0, 0.985, 0.748, 0.37, 0.275, 0.092, 0.0],
    )
    groove = np.maximum(0.0, 1.0 - (a / 0.36) ** 2) ** 1.35
    rows = []
    nicks = [(1, 316, 0.52), (-1, 495, 0.42), (1, 584, 0.37), (-1, 712, 0.62)]
    ys = sorted([*levels[:, 0]] + [k for _, y, _ in nicks for k in (y - 1.6, y, y + 1.1)])
    for y in ys:
        w, t = [np.interp(y, levels[:, 0], k) for k in levels[:, 1:].T]
        p = w * x
        for side, at, depth in nicks:
            if y == at:
                p -= side * depth * np.clip((side * x - 0.90) * 10, 0, 1)
        hollow = np.interp(y, [68, 89, 646, 679, 696, 708], [0.78, 1, 0.96, 0.78, 0.38, 0])
        rows.append(np.c_[p, y + 0 * x, t * (grind - 0.457 * groove * hollow)])
    for side in [1, -1]:
        m.patch(
            np.array(rows) * [side, 1, side],
            "blade",
            u=0.5 + 0.5 * x,
            v=(np.array(ys) - 68) / 817,
            light=np.interp(ys, [68, 78, 98], [0.42, 0.75, 1.0]),
        )


def guard(m):
    # An octagonal cross with subtly swept and belled quillons, filed lines near both ends.
    places = [
        (0, 61.5, 12, 12.7),
        (20, 62.0, 11.5, 11.7),
        (28, 62, 10.6, 10.9),
        (35, 62.4, 8.2, 9.2),
        (48, 63, 6.8, 8.1),
        (70, 65.5, 5.9, 7.25),
        (88, 69, 6.1, 7.5),
        (91, 69.7, 6.35, 7.6),
        (91.7, 69.84, 5.76, 7.1),
        (92.6, 70.0, 6.5, 7.7),
        (95, 70.5, 6.7, 7.9),
        (95.8, 70.7, 6.2, 7.4),
        (96.6, 70.9, 6.96, 8.1),
        (103, 72.6, 8.45, 9.45),
        (110, 74.8, 10.4, 11.3),
        (112.4, 75.3, 10.2, 11.15),
        (114, 75.3, 8.7, 9.65),
        (114.3, 75.3, 0.01, 0.012),
    ]
    places = [(-x, y, h, d) for x, y, h, d in places[:0:-1]] + places
    bevel = np.array([(1, 0), (1, 0.54), (0.965, 0.64), (0.64, 0.965), (0.54, 1.0)])
    curve = np.vstack([bevel @ np.linalg.matrix_power([[0, 1], [-1, 0]], q) for q in range(4)] + [[[1, 0]]])
    p = [[(x, y + h * u, d * v) for u, v in curve] for x, y, h, d in places]
    # U runs along the cross and V around it. Reverse V to preserve the face winding.
    edge = np.array([e[0] for e in places])
    m.patch(
        np.transpose(p, (1, 0, 2))[::-1],
        "guard",
        u=0.5 + 0.5 * edge / 114.3,
        v=distances(np.array(p[len(p) // 2])[::-1]),
        closed=True,
    )


def sword():
    m = Mesh("Arming")
    blade(m)
    guard(m)
    grip(m, -83, 44)
    # Pommel neck, bevelled disc, central copper-alloy plug and peened tang.
    m.lathe(
        [(12, -108), (16, -97), (17, -93), (17, -89), (16, -88)], "pin", 28, axes=Y, v=np.linspace(0.58, 0.97, 5)
    )
    half = [
        (0.04, -14.6),
        (9, -14.6),
        (11, -14.4),
        (11.65, -13.4),
        (12.3, -14.3),
        (13.5, -14.7),
        (15.2, -14.5),
        (21, -12.4),
        (23, -11.6),
        (23.4, -10.9),
        (24.1, -11.2),
        (25, -10.9),
        (29.6, -7),
        (30.3, -6),
        (30.3, 0),
    ]
    for s in [-1, 1]:
        m.lathe(half, "wheel", 48, (0, -119, 0), side=s)
        stud(m, (0, -119, -14.35 * s), 7.8, s, n=24)
    stud(m, (0, -148.5, 0), 5.6, axes=Y, brass=False)
    m.save()


def mount(m, sign):
    # Strap iron folded up from the back of the board to the handle. Path from foot to hand.
    steps = [
        (210, 7, 1),
        (204, 11.9, 9),
        (193, 12.6, 15),
        (183, 12.6, 14),
        (164, 12.6, 9.5),
        (148, 12.6, 11),
        (128, 12.6, 18),
        (119, 12.6, 19),
        (114, 13.2, 19),
        (110, 16.3, 18),
        (109, 22, 16.5),
        (109, 60, 14.5),
        (107.5, 66, 12.5),
        (104, 71, 11),
        (101, 76, 10),
        (98, 80, 9),
    ]
    # Chamfered rectangular cross section, kept perpendicular through both bends.
    cut = np.array(
        [
            (1, 0),
            (1, 0.6),
            (0.925, 1),
            (-0.925, 1),
            (-1, 0.6),
            (-1, -0.6),
            (-0.925, -1),
            (0.925, -1),
            (1, -0.6),
            (1, 0),
        ]
    )
    path = np.array(steps)[:, :2]
    rows = []
    for (y, z, w), (dy, dz) in zip(steps, np.gradient(path, axis=0)):
        lift = 3.25 / np.hypot(dy, dz)
        rows.append([(a * w, sign * (y + b * dz * lift), z - b * dy * lift) for a, b in cut])
    m.patch(
        np.array(rows)[:, ::sign],
        "bracket",
        wrap=True,
        v=distances(path),
        light=[0.7, 1, 1, 1, 1, 1, 1, 0.86, 0.82, 0.76, 0.87, 1, 1, 1, 0.85, 0.7],
    )
    m.lathe(
        [(15.0, 92), (17.4, 94), (18.2, 96), (18.2, 103), (16.0, 110), (12, 112), (0.02, 113)],
        "pin",
        24,
        (0, 0, 80),
        Y,
        side=sign,
        v=np.linspace(0.55, 0.98, 7),
    )
    stud(m, (0, sign * 112, 80), 7.5, -sign, axes=Y)
    stud(m, (0, sign * 191, 15.7), 6.8, -1)
    stud(m, (0, sign * 131, 15.7), 6.8, -1)


def shield():
    m = Mesh("Round")
    for s, tile in [(1, "face"), (-1, "back")]:
        m.lathe([(86, -11), (103, -11), (318, -11)], tile, 64, side=s, planar=True, metal=0.0)
    # Real opening inside the hollow boss.
    m.lathe([(86, 11), (83, 10), (81, 8), (81, -8)], "bracket", 64, light=[0.88, 0.8, 0.53, 0.41])
    rim = [
        (292, -10),
        (292, -13.6),
        (293.3, -15),
        (295, -15.3),
        (297, -14),
        (310, -14),
        (312, -14.5),
        (314, -16.9),
        (317.4, -17.7),
        (321, -16.4),
        (324, -13.8),
        (325.5, -10),
        (326, 0),
    ]
    rim += [(r, -z) for r, z in rim[-2::-1]]
    for k in range(4):
        m.lathe(rim, "rim", 24, start=k * 0.25, end=(k + 1) * 0.25)
    dome = [
        (0, -99),
        (15, -98),
        (30, -94),
        (44, -87),
        (58, -77),
        (69, -65),
        (78, -51),
        (84, -35),
        (86, -28),
        (87, -27),
        (88, -27),
        (90, -25),
        (90.5, -22),
        (90, -20),
        (92, -17),
        (96, -16),
        (112, -16),
        (115, -16.6),
        (116.5, -17.9),
        (119, -17.9),
        (121, -16.3),
        (122, -14.2),
        (122, -10),
    ]
    m.lathe(dome, "boss", 64)
    inside = [(81, -8), (81, -24), (78, -35), (72, -50), (63, -63), (49, -77), (34, -86), (18, -91), (0, -93)]
    m.lathe(inside, "boss", 64, v=np.linspace(0.84, 0.1, len(inside)), light=np.linspace(0.56, 0.25, len(inside)))
    for count, r, z, size in [(24, 304, 14, 5.65), (8, 104, 16, 7.5)]:
        for i in range(count):
            a = 2 * np.pi * (i + 0.5) / count
            x, y = r * np.cos(a), r * np.sin(a)
            stud(m, (x, y, -z), size)
            stud(m, (x, y, 14 if r > 200 else 11), size * 0.88, -1, False, n=10)
    for sign in [1, -1]:
        mount(m, sign)
    grip(m, -87, 87, 80)
    m.save()


if __name__ == "__main__":
    sword()
    shield()
