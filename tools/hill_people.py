"""Where the people of the walled town stand and walk: people/hill.json, read by people/people.gd. From the repo root:

    python3 tools/hill_people.py

For everybody: x, z, which way he looks, and if he walks, his way as x, z and how long he stands there. The watch goes round
and round; the others go to the end and come back.
"""
import json
import math

import numpy as np

import hill
from hill import N, S, beside, spot

# Behind the table, as in the first town.
STALLS = {"breadwife": 0, "clothier": 1, "grower": 2}
STREETS = hill.ways()


def along(street, a, b, every=5.0):
    """The middle of a street from near a to near b, a point every few metres."""
    w = STREETS[street][1]
    i, j = (int(np.hypot(*(w - p).T).argmin()) for p in (a, b))
    p = w[i : j + 1] if i <= j else w[j : i + 1][::-1]
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    t = np.linspace(0, d[-1], max(int(round(d[-1] / every)), 1) + 1)
    return [(float(np.interp(q, d, p[:, 0])), float(np.interp(q, d, p[:, 1]))) for q in t]


def slope(p):
    d = np.gradient(p, axis=0)
    return d / np.hypot(*d.T)[:, None]


def right(p, side):
    d = slope(p)
    return p + np.c_[-d[:, 1], d[:, 0]] * side


def beat(points, stops, side=0.8):
    """There and back, always on the right of the street. stops: near where, and how many seconds."""
    p = np.float64(points)
    rest = np.zeros(len(p))
    for q, s in stops:
        rest[np.hypot(*(p - q).T).argmin()] = s
    there, back = right(p, side), right(p[::-1], side)
    return [[*a, s] for a, s in zip(there, rest)] + [[*a, 0] for a in back]


def errand(points, side=0.5):
    return [[*a, 0] for a in right(np.float64(points), side)]


WAYS = {
    "watch_c": beat(along("main", (0.5, -74), (0, -24)) + [(-4, -16), (-6.6, -9), (-7.2, -1), (-5.6, 6.5), (-1.2, 13), (2.2, 19)] + along("up", (3, 24), (6, 43)), [((0.5, -74), 8), ((0, -24), 6), ((-5.6, 6.5), 10), ((6, 43), 12)]),
    "watch_d": beat(along("west", (-23, -57), (-18, 6.5)) + [(-12.5, 8.2), (-6, 9.6), (1, 9.8), (8, 9.2), (14, 7.6)] + along("east", (19, 6.5), (37, 8)) + along("back", (39.5, 5), (11, -49)), [((-23, -57), 8), ((-50, -5), 6), ((1, 9.8), 9), ((41, -33), 7), ((11, -49), 8)], 0.6),
    "goodwife": errand(along("west", (-42, -46), (-19, 6.5)) + [(-14.6, 9.2), (-12.2, 11.0)]),
    "matron": errand(along("up", (6, 43), (3, 24)) + [(2.6, 17), (4.2, 11), (6.4, 4), (6.2, -3), (4.0, -11), (1.6, -18)] + along("main", (0, -24), (7, -50))),
    "tenant": errand(along("east", (56, 5), (20, 6.5)) + [(15.5, 0.5), (10.5, -5), (5.6, -10.5), (1.5, -17)] + along("main", (0, -24), (1.4, -68))),
    "elder": errand([(-14.5, 1.5), (-9.4, -2.2), (-4.8, -5.9), (1.5, -7.2), (8.4, -5.6)], 0.0),
    "loader": errand([(12.8, -12.5), (8.4, -13.2)], 0.0),
}


def everybody():
    out = {"watch_a": [-3.05, -84.6, math.pi - 0.15], "watch_b": [3.05, -84.6, math.pi + 0.15]}
    stalls = [t for t in hill.THINGS if t[0].startswith("stall_")]
    for who, i in STALLS.items():
        _, u, v, yaw = stalls[i]
        u, v = beside((u, v), 0.45)[0]
        out[who] = [u - 0.27 * math.sin(yaw), v - 0.27 * math.cos(yaw), yaw]
    for who, way in WAYS.items():
        d = np.subtract(way[1], way[0])
        out[who] = [*way[0][:2], math.atan2(d[0], d[1]), way]
    return out


if __name__ == "__main__":
    town = {}
    for who, (u, v, yaw, *way) in everybody().items():
        x, z = spot(u, v)
        town[who] = {"at": [round(float(x), 2), round(float(z), 2), round(yaw, 3)]}
        if way:
            town[who]["way"] = [[round(float(c), 2) for c in (*spot(*q[:2]), q[2])] for q in way[0]]
    json.dump({"middle": list(hill.AT), "who": town}, open("people/hill.json", "w"), separators=(",", ":"))
    json.dump({k: [q for q in w] for k, w in WAYS.items()}, open("/tmp/ways43.json", "w"))
    print(len(town), {k: len(w.get("way", [])) for k, w in town.items()})
