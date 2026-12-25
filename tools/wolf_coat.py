"""How the wolf's fur is coloured and which way it lies. Everything goes by where a spot is on his body as tools/wolf_shape.py
makes it. Used by tools/wolf.py."""

import numpy as np
from scipy.ndimage import map_coordinates

_rng = np.random.default_rng(942)
_field = _rng.normal(size=(96, 96, 96)).astype("f")


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def noise(p):
    return map_coordinates(_field, p.T, order=1, mode="grid-wrap")


def comb(p):
    """Which way the hair points at each place, from the root out."""
    x, y, z = p.T
    side = np.tanh(x * 25)
    X = np.abs(x)
    head = ease((z - 0.44) / 0.06) * ease((y - 0.74) / 0.05)
    muzzle = ease((z - 0.60) / 0.05) * ease((y - 0.74) / 0.05)
    ruff = ease((z - 0.38) / 0.08) * ease((y - 0.72) / 0.06) * ease((X - 0.045) / 0.04)
    breast = ease((z - 0.24) / 0.12) * ease((0.78 - y) / 0.10)
    leg = ease((0.44 - y) / 0.12)
    tail = ease((-0.49 - z) / 0.03) * ease((y - 0.24) / 0.03) * ease((0.045 - X + 0.02) / 0.02)
    d = np.stack([side * (0.18 + 0.75 * ruff), np.full_like(x, -0.42), np.full_like(x, -0.95)], -1)
    d += breast[:, None] * np.stack([side * 0.10, np.full_like(x, -1.0), np.full_like(x, 0.62)], -1)
    d = d * (1 - leg[:, None]) + leg[:, None] * np.stack([side * 0.03, np.full_like(x, -1.0), np.full_like(x, -0.28)], -1)
    d = d * (1 - head[:, None]) + head[:, None] * np.stack([side * (0.20 + 0.8 * ruff), -0.1 - 0.7 * ruff + 0.35 * (1 - ruff), np.full_like(x, -0.95)], -1)
    d = d * (1 - muzzle[:, None]) + muzzle[:, None] * np.stack([side * 0.12, -0.10 - 0.25 * ease((0.88 - y) / 0.03), np.full_like(x, -1.0)], -1)
    d = d * (1 - tail[:, None]) + tail[:, None] * np.stack([x * 6, np.full_like(x, -1.0), np.full_like(x, -0.35)], -1)
    d += 0.10 * np.stack([np.sin(41 * y + 13 * z), np.sin(37 * z), np.sin(33 * y - 9 * x)], -1)
    return d / np.linalg.norm(d, axis=1, keepdims=True)


def colour(p, detail=True):
    """The coat at these places, 0 to 255: grizzled grey over the back, tawny on the flanks and legs, pale below and in the face."""
    x, y, z = p.T.astype("f")
    X = np.abs(x)
    n = lambda size, seed=0: noise(p / size + seed)
    soft = 0.6 * n(0.035) + 0.4 * n(0.016, 7)
    dirs = comb(p)
    if detail:
        def hair(width, long, count):
            v = 0
            for j in range(count):
                v = v + noise(p / width + dirs * (j - count / 2) * long)
            return v / np.sqrt(count)
        fine, lock = hair(0.0011, 0.85, 16), hair(0.0034, 0.85, 12)
        tuft = hair(0.011, 0.8, 7)
    else:
        fine = lock = tuft = np.zeros_like(x)
    wob = 0.010 * soft + 0.007 * tuft
    c = np.zeros((len(p), 3), "f") + np.array([124, 112, 96], "f")  # tawny
    lay = lambda c, col, m: c + (np.asarray(col, "f") - c) * np.clip(m, 0, 1)[:, None]
    bump = lambda a, r: np.exp(-((a / r) ** 2))
    # The flanks go grey upwards, and the back is dark with black tips.
    c = lay(c, [104, 97, 87], ease((y + wob - 0.555) / 0.13))
    back = ease((y + wob * 1.6 - 0.675 - 0.05 * ease((z - 0.2) / 0.15)) / 0.075)
    c = lay(c, [68, 64, 60], back * 0.94)
    # A saddle: darkest behind the shoulders, with a pale band before it.
    c = lay(c, [40, 37, 36], back * ease((y + wob - 0.728) / 0.045) * 0.85)
    c = lay(c, [146, 134, 115], bump(z - 0.075 - 0.35 * (y - 0.70) + wob, 0.030) * ease((y - 0.55) / 0.06) * ease((0.765 - y) / 0.04) * 0.55)
    # Pale underneath, and inside the legs.
    c = lay(c, [196, 185, 165], ease((0.505 - y + wob) / 0.07) * ease((z + 0.33) / 0.10) * ease((0.115 - X) / 0.05) * ease((y - 0.36) / 0.05))
    legs = ease((0.47 - y) / 0.09)
    c = lay(c, [132, 116, 96], legs * 0.9)
    c = lay(c, [152, 137, 116], ease((0.24 - y + wob) / 0.20) * 0.70)
    c = lay(c, [168, 156, 136], legs * ease((0.082 - X) / 0.016) * 0.85)
    # A dark stripe down the front of the forelegs, as many wolves have.
    c = lay(c, [92, 80, 67], bump(X - 0.088, 0.013) * ease((z - 0.205) / 0.02) * ease((y - 0.13) / 0.06) * ease((0.40 - y) / 0.08) * 0.75)
    c = lay(c, [138, 119, 95], bump(y - 0.30, 0.09) * ease((-0.40 - z) / 0.03) * ease((X - 0.07) / 0.02) * 0.6)
    # Rump and the back of the thighs are light.
    c = lay(c, [186, 172, 149], ease((-0.435 - z + wob) / 0.045) * ease((0.655 - y) / 0.05) * ease((y - 0.40) / 0.06) * 0.75)
    # Neck: grey-brown above, a pale throat and breast.
    neck = ease((z - 0.23 + wob) / 0.08)
    c = lay(c, [104, 93, 79], neck * ease((y - 0.62) / 0.08) * 0.65)
    c = lay(c, [62, 57, 53], neck * ease((y + wob - 0.800 - 0.42 * (z - 0.30)) / 0.05) * 0.75)
    c = lay(c, [203, 193, 175], neck * ease((z - 0.335 - 0.52 * (y - 0.62) - 0.40 * X + wob) / 0.055) * ease((0.885 - y) / 0.06))
    c = lay(c, [138, 116, 91], bump(z - 0.40 - 0.35 * (y - 0.80), 0.045) * bump(y - 0.855 + wob, 0.055) * 0.60)
    # --- the face ---
    face = ease((z - 0.462 + 0.4 * wob) / 0.045) * ease((y - 0.76) / 0.04)
    w = wob * 0.45
    f = np.zeros_like(c) + np.array([180, 169, 151], "f")  # cheeks and chin
    f = lay(f, [101, 88, 74], ease((y + w - 0.893 + 0.28 * (z - 0.60) - 0.10 * ease((X - 0.075) / 0.03)) / 0.022))  # brow and crown
    f = lay(f, [76, 70, 65], ease((y + w - 0.935) / 0.022) * ease((0.605 - z) / 0.03) * 0.85)
    f = lay(f, [148, 116, 82], bump(z - 0.53, 0.035) * bump(y - 0.905 + w, 0.022) * ease((X - 0.05) / 0.02) * 0.7)  # rust behind the eye
    f = lay(f, [212, 198, 172], bump(X - 0.040, 0.016) * bump(y - 0.932 + 0.25 * (X - 0.04) + w * 0.5, 0.0085) * ease((z - 0.55) / 0.02) * 0.85)  # light spots over the eyes
    f = lay(f, [88, 78, 69], bump(X, 0.012) * ease((y - 0.905) / 0.02) * ease((z - 0.54) / 0.03) * ease((0.66 - z) / 0.03) * 0.55)  # the furrow between them
    # From the eye a dark line runs back and down, and another to the nose.
    f = lay(f, [66, 58, 52], bump(y - 0.900 + 0.55 * (0.585 - z) + w * 0.6, 0.0075) * ease((0.600 - z) / 0.012) * ease((z - 0.520) / 0.03) * ease((X - 0.045) / 0.015) * 0.75)
    f = lay(f, [84, 74, 65], bump(y - 0.893 - 0.10 * (0.62 - z) + w * 0.6, 0.0085) * ease((z - 0.605) / 0.012) * ease((0.665 - z) / 0.03) * 0.60)
    # Muzzle: brown-grey along the top, white at the lips.
    m = ease((z - 0.612) / 0.030)
    f = lay(f, [194, 186, 170], m * ease((0.885 - y + w) / 0.014) * 0.9)
    f = lay(f, [112, 92, 71], m * ease((y + w - 0.881 + 0.05 * (z - 0.62)) / 0.013))
    f = lay(f, [84, 76, 68], m * bump(X, 0.011) * ease((y - 0.88) / 0.01) * 0.55)
    f = lay(f, [58, 52, 49], ease((z - 0.728) / 0.022) * ease((y - 0.862) / 0.012) * 0.8)
    f = lay(f, [30, 26, 26], ease((0.8375 - y + 0.0012 * n(0.004)) / 0.0035) * ease((z - 0.585) / 0.02) * ease((y - 0.822) / 0.002))  # black lips
    rim = np.sqrt(((X - 0.0625) / 0.026) ** 2 + ((y - 0.905 - 0.22 * (0.600 - z)) / 0.0100) ** 2 + ((z - 0.600) / 0.0205) ** 2)
    f = lay(f, [24, 20, 19], ease((1.12 - rim) / 0.22))
    for i in range(4):  # where the whiskers grow
        for k in range(5):
            f = lay(f, [70, 60, 52], bump(z - 0.700 - 0.009 * k - 0.003 * i, 0.0016) * bump(y - 0.866 + 0.0068 * i - 0.001 * k, 0.0014) * 0.8)
    c = lay(c, f, face)
    # The tail is grey-brown, pale beneath, black at the end and with a dark spot near the root.
    t = ease((-0.492 - z) / 0.018) * ease((0.70 - y) / 0.02) * ease((0.072 - X) / 0.01)
    c = lay(c, [124, 112, 95], t)
    c = lay(c, [73, 67, 62], t * ease((-0.560 - 0.45 * (0.55 - y) - z + wob) / 0.03) * 0.75)
    c = lay(c, [46, 42, 41], t * bump(y - 0.625, 0.022) * ease((-0.53 - z) / 0.03))
    c = lay(c, [33, 31, 31], t * ease((0.375 - y + wob) / 0.035))
    if detail:
        l = c.mean(1)
        dark = ease((150 - l) / 90)
        short = 1 - 0.15 * face - 0.25 * ease((0.40 - y) / 0.08)
        # Every hair is banded: dark ones show pale rings and pale ones dark tips.
        tone = (fine * 13 + lock * 14 * short + tuft * 9 * short + n(0.0012) * 3) * (0.8 + 0.2 * dark)
        tone += np.maximum(0, fine * 0.6 + lock * 0.8 - 1.0) * 30 * dark - np.maximum(0, lock + 0.4 * fine - 1.3) * 26 * (1 - dark) * short
        c = c * (1 + tone[:, None] / 135)
    return np.clip(c, 6, 250)
