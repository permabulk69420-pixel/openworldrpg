"""Where every tree, rock and plant stands. Each kit gets rows of x, y, z, yaw, scale, lean x, lean z, phase."""

import numpy as np

import land as L

rng = np.random.default_rng(L.SEED)
u = rng.uniform
B = (-L.HALF, -L.HALF, L.HALF, L.HALF)


def banks(x, z):
    d, along = L.near_stream(x, z)
    return d - L.width(along)


def rows(p, scale, sink=0.0, tilt=0.0, yaw=None):
    """Stand things at points p. `tilt` is how far they follow the slope, 0 to 1."""
    n = len(p)
    x, z = p[:, 0], p[:, 1]
    e = 0.5
    gx = (L.ground(x + e, z) - L.ground(x - e, z)) / (2 * e)
    gz = (L.ground(x, z + e) - L.ground(x, z - e)) / (2 * e)
    s = scale(n) if callable(scale) else np.full(n, scale)
    a = u(0, 2 * np.pi, n) if yaw is None else yaw
    return np.c_[x, L.ground(x, z) - sink * s, z, a, s, gx * tilt, gz * tilt, u(0, 1, n)]


def grid(gap, keep):
    """Quick jittered grid for the small things."""
    a = np.arange(-L.HALF + gap / 2, L.HALF, gap)
    x, z = np.meshgrid(a, a)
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


def everything():
    out = {}

    # --- trees
    def wood(x, z):
        return (1 - L.clearing(x, z)) * (banks(x, z) > 1.9) * (L.near_path(x, z) > 2.0) * (L.slope(x, z) < 0.85)

    gap = lambda x, z: 5.3 + 2.2 * L.fbm(x, z, 26, 2, 120).clip(-0.6, 1)
    p = L.scatter(rng, gap, B, wood, tries=75000)
    dry = L.smooth(-0.25, 0.45, 0.5 * L.fbm(p[:, 0], p[:, 1], 85, 3, 130) + (banks(*p.T) - 45) / 160)
    pick = rng.random(len(p))
    pine = rng.random(len(p)) < 0.06 + 0.6 * dry
    kinds = np.where(pine, np.where(pick < 0.62, "pine_a", "pine_b"), np.where(pick < 0.55, "fir_a", "fir_b"))
    kinds = np.where(rng.random(len(p)) < 0.022, "snag_a", kinds)
    for k in ("fir_a", "fir_b", "pine_a", "pine_b", "snag_a"):
        out[k] = rows(p[kinds == k], lambda n: u(0.78, 1.16, n), 0.05)
    big = np.concatenate([out[k] for k in ("fir_a", "fir_b", "pine_a", "pine_b", "snag_a")])
    edge = lambda x, z: 0.10 + 0.55 * L.smooth(0.05, 0.4, L.clearing(x, z)) * (1 - L.smooth(0.5, 0.9, L.clearing(x, z)))
    dryfoot = lambda x, z, d=1.2, w=1.3: (banks(x, z) > d) * (L.near_path(x, z) > w)
    young = lambda size: lambda x, z: edge(x, z) * size * dryfoot(x, z) * (L.slope(x, z) < 0.8) * L.smooth(-0.2, 0.5, L.fbm(x, z, 19, 2, 140))
    s = away(L.scatter(rng, 3.4, B, young(1.0), tries=30000), big, 1.9)
    out["sapling_a"] = rows(s, lambda n: u(0.6, 1.25, n), 0.03)
    s = away(L.scatter(rng, 1.7, B, young(0.9), tries=40000), np.concatenate([big, out["sapling_a"]]), 1.2)
    out["sapling_b"] = rows(s, lambda n: u(0.55, 1.3, n), 0.02)

    # --- rock
    rocky = lambda x, z: 0.10 + 0.9 * L.smooth(0.05, 0.6, L.fbm(x, z, 44, 3, 17)) * L.smooth(30, 70, banks(x, z)) + 0.55 * np.exp(-(((banks(x, z) - 2.2) / 2.6) ** 2)) * L.smooth(0.0, 0.45, L.noise(x, z, 31, 150))
    free = lambda x, z, w: (L.near_path(x, z) > w) * (np.hypot(x - L.START[0], z - L.START[1]) > 5)
    keepout = big
    for name, gap, n, w, size, sink in (
        ("boulder_c", 15, 2600, 3.6, (0.8, 1.3), 0.25),
        ("boulder_a", 9, 5200, 2.8, (0.7, 1.3), 0.2),
        ("boulder_b", 6, 9000, 2.0, (0.6, 1.3), 0.15),
    ):
        s = away(L.scatter(rng, gap, B, lambda x, z: 0.55 * rocky(x, z) * free(x, z, w), tries=n), keepout, 1.0 + w * 0.45)
        out[name] = rows(s, lambda k: u(*size, k), sink, 0.75)
        keepout = np.concatenate([keepout, out[name]])
    s = away(grid(3.1, lambda x, z: 0.42 * rocky(x, z) * (L.near_path(x, z) > 0.9)), keepout, 1.1)
    k = rng.random(len(s)) < 0.45
    out["rock_a"], out["rock_b"] = rows(s[k], lambda n: u(0.6, 1.35, n), 0.05, 0.8), rows(s[~k], lambda n: u(0.55, 1.4, n), 0.03, 0.8)
    s = grid(2.0, lambda x, z: 0.5 * np.exp(-((banks(x, z) / 1.3) ** 2)) + 0.05 * np.exp(-((L.near_path(x, z) - 1.1) ** 2) / 0.3) + 0.03 * rocky(x, z))
    out["stones"] = rows(s, lambda n: u(0.6, 1.3, n), 0.0, 1.0)

    # --- dead wood
    under = lambda x, z: (1 - 0.7 * L.clearing(x, z)) * dryfoot(x, z, 1.5, 3.4) * (L.slope(x, z) < 0.55)
    s = away(L.scatter(rng, 14, B, lambda x, z: 0.62 * under(x, z), tries=5200), keepout, 1.7)
    out["log_a"] = rows(s, lambda n: u(0.8, 1.2, n), 0.02, 1.0)
    s = away(L.scatter(rng, 11, B, lambda x, z: 0.5 * under(x, z), tries=7000), np.concatenate([keepout, out["log_a"]]), 2.4)
    out["log_b"] = rows(s, lambda n: u(0.7, 1.2, n), 0.04, 1.0)
    s = away(L.scatter(rng, 12, B, lambda x, z: 0.5 * (banks(x, z) > 2) * (L.near_path(x, z) > 1.7), tries=6000), np.concatenate([keepout, out["log_a"], out["log_b"]]), 2.0)
    out["stump"] = rows(s, lambda n: u(0.7, 1.25, n), 0.04, 0.6)
    out["branches"] = rows(grid(4.2, lambda x, z: 0.28 * (1 - 0.8 * L.clearing(x, z)) * dryfoot(x, z, 1.0, 1.0)), lambda n: u(0.7, 1.3, n), 0.0, 1.0)
    # Roots show round the feet of the biggest trees.
    feet = np.concatenate([out[k] for k in ("fir_a", "pine_a", "fir_b")])
    feet = feet[(feet[:, 4] > 0.92) & (rng.random(len(feet)) < 0.42)]
    out["roots"] = rows(feet[:, [0, 2]], lambda n: u(0.8, 1.15, n), 0.04, 1.0)

    # --- undergrowth, in patches
    damp = lambda x, z: np.exp(-(((banks(x, z) - 7) / 16) ** 2))
    ferny = lambda x, z: L.smooth(0.02, 0.5, L.fbm(x, z, 24, 3, 160) + 0.42 * damp(x, z)) * (1 - 0.85 * L.smooth(0.4, 0.8, L.clearing(x, z)))
    ok = lambda x, z: dryfoot(x, z, 0.9, 0.95) * (L.slope(x, z) < 0.9)
    s = grid(1.15, lambda x, z: 0.62 * ferny(x, z) * ok(x, z))
    k = rng.random(len(s)) < 0.55
    out["fern_a"], out["fern_b"] = rows(s[k], lambda n: u(1.05, 1.9, n), 0.02, 0.6), rows(s[~k], lambda n: u(0.9, 1.7, n), 0.02, 0.7)
    berry = lambda x, z: L.smooth(0.12, 0.5, L.fbm(x, z, 31, 3, 170) + 0.18 * L.smooth(20, 80, banks(x, z))) * (1 - ferny(x, z)) * (1 - 0.6 * L.clearing(x, z))
    out["bush_a"] = rows(grid(0.95, lambda x, z: 0.55 * berry(x, z) * ok(x, z)), lambda n: u(0.6, 1.3, n), 0.02, 0.8)
    open_ = lambda x, z: L.smooth(0.3, 0.75, L.clearing(x, z) + 0.35 * L.fbm(x, z, 7.5, 4, 90))
    out["grass_a"] = rows(grid(0.40, lambda x, z: 0.85 * open_(x, z) * (banks(x, z) > 0.5) * (L.near_path(x, z) > 0.75)), lambda n: 0.42 + 0.75 * u(0, 1, n) ** 1.6, 0.01, 0.5)
    out["grass_b"] = rows(grid(0.8, lambda x, z: (0.10 + 0.4 * L.smooth(0, 0.6, L.fbm(x, z, 12, 3, 180))) * (banks(x, z) > 0.4) * (L.near_path(x, z) > 0.55)), lambda n: u(0.6, 1.4, n), 0.01, 0.7)
    out["clover"] = rows(grid(0.75, lambda x, z: 0.5 * L.smooth(0.0, 0.5, L.fbm(x, z, 14, 3, 190) + 0.25 * damp(x, z)) * ok(x, z)), lambda n: u(0.7, 1.4, n), 0.0, 1.0)
    return out


if __name__ == "__main__":
    import time

    t = time.time()
    for k, v in everything().items():
        print("%-10s %6d" % (k, len(v)))
    print("%.0f s" % (time.time() - t))
