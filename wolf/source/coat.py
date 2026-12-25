"""UV unwrap the body, paint it in bind space and reserve three rows for the face, guard hairs and tail."""

import numpy as np
import xatlas
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter

SWATCHES = {
    "ink": (23, 21, 22),
    "lip": (39, 32, 32),
    "nose": (37, 33, 35),
    "whisker": (114, 104, 89),
    "gold": (210, 126, 39),
    "honey": (211, 143, 56),
    "pupil": (9, 8, 7),
    "glint": (240, 236, 216),
    "gum": (89, 41, 41),
    "tongue": (129, 59, 64),
    "bone": (204, 186, 148),
    "claw": (58, 49, 42),
    "rust": (141, 99, 66),
    "ear": (97, 71, 60),
    "fawn": (158, 139, 113),
    "cream": (196, 185, 162),
    "charcoal": (57, 53, 51),
    "shadow": (78, 73, 68),
    "smoke": (111, 104, 91),
    "silver": (139, 134, 122),
    "tip": (43, 40, 39),
    "tail": (118, 108, 94),
    "chest": (185, 171, 149),
    "brow": (176, 146, 99),
}
HEIGHT = 1760


def uv(key, u, v):
    n = list(SWATCHES).index(key)
    return ((256 * (n % 8) + 7 + 242 * u) / 2048, (HEIGHT + 96 * (n // 8) + 6 + 84 * v) / 2048)


def unwrap(v, t):
    a = xatlas.Atlas()
    a.add_mesh(v, t)
    p = xatlas.PackOptions()
    p.resolution, p.padding = 1850, 6
    a.generate(pack_options=p)
    i, idx, coords = a[0]
    coords = (coords * [2040, HEIGHT - 8] + 4) / 2048.0
    return i, idx, coords


def smooth(x):
    s = np.clip(x, 0, 1)
    return s * s * (3 - 2 * s)


def paint(positions, tex, tri, path):
    grid = np.zeros((HEIGHT, 2048, 3), np.float32)
    for uv3, p3 in zip(tex[tri] * 2048 - 0.5, positions[tri]):
        x0, y0 = np.ceil(uv3.min(0)).astype(int)
        x1, y1 = np.floor(uv3.max(0)).astype(int)
        y, x = np.mgrid[y0 : y1 + 1, x0 : x1 + 1]
        a, b, c = uv3
        dx, dy = x - a[0], y - a[1]
        u, v = b - a, c - a
        det = u[0] * v[1] - v[0] * u[1]
        if abs(det) < 1e-9:
            continue
        s, t = (v[1] * dx - v[0] * dy) / det, (u[0] * dy - u[1] * dx) / det
        ok = (s >= 0) & (t >= 0) & (s + t <= 1)
        grid[y[ok], x[ok]] = np.stack((1 - s[ok] - t[ok], s[ok], t[ok]), axis=1) @ p3

    rng = np.random.default_rng(221)
    img = np.zeros((2048, 2048, 3), np.uint8)
    valid = grid[:, :, 1] != 0
    for strip in range(0, HEIGHT, 128):
        ok = valid[strip : strip + 128]
        img[strip : strip + len(ok)][ok] = winter_coat(grid[strip : strip + 128][ok])
    nearest = distance_transform_edt(~valid, return_distances=False, return_indices=True)
    img[:HEIGHT] = img[tuple(nearest)]
    y, x = np.mgrid[0:96, 0:256]
    for n, (key, col) in enumerate(SWATCHES.items()):
        a, b = HEIGHT + 96 * (n // 8), 256 * (n % 8)
        shade = 1 - 0.14 * (abs(y - 48) / 44) ** 3
        grain = rng.normal(size=y.shape)
        if n >= 12:
            shade += gaussian_filter(grain, (0.55, 13)) * 1.22 + grain * 0.06 + (0.17 * x / 256 - 0.06)
        else:
            shade += 0.04 * grain
        block = np.array(col) * shade[:, :, None]
        img[a : a + 96, b : b + 256] = np.clip(block, 0, 255)
    Image.fromarray(img).save(path, quality=96, subsampling=0)


def comb(p):
    """Local root-to-tip direction. Same field drives the atlas and the loose guard hairs."""
    x, y, z = p.T
    side = np.tanh(x * 18)
    neck = smooth((z - 0.12) * 5) * smooth((y - 0.47) * 6)
    cheek = smooth((z - 0.458) * 9) * smooth((y - 0.72) * 11)
    fore = smooth((z - 0.27) * 7)
    crown = smooth((y - 0.86) * 7.3)
    chest = fore * smooth((0.78 - y) * 6)
    fall = 0.49 + neck * 0.35 + fore * 0.44 - smooth((y - 0.61) * 6) * 0.42
    leg = 1.0 - smooth((y - 0.24) * 4.2)
    dx = side * (0.26 + neck * 0.22 + cheek * 0.68 - 0.77 * crown) * (0.96 - leg)
    dy = -fall - leg + cheek * (0.66 * smooth((y - 0.845) * 17) + 0.62 * smooth((z - 0.63) * 9))
    dz = -(1.0 - leg * 0.95) * (1.0 - chest * 0.88) + 0.094 * np.sin(24 * y + 4 * z)
    v = np.stack([dx, dy, dz], -1)
    return v / np.maximum(0.01, np.linalg.norm(v, axis=1, keepdims=True))


def winter_coat(p):
    """Pigment in metres, with broken bands where the guard hairs cross each other."""
    from scipy.ndimage import map_coordinates

    rng = np.random.default_rng(942)
    field = rng.normal(size=(96, 96, 96)).astype("f")

    def n(v):
        return map_coordinates(field, v.T, order=1, mode="grid-wrap")

    def mix(a, b, m):
        return a + (np.asarray(b, "f") - a) * m[:, None]

    def spot(dx, dy):
        return np.exp(-(dx**2) - (dy**2))

    x, y, z = p.T
    X = abs(x)
    groom = comb(p)
    length = 1.0 - 0.17 * smooth((z - 0.51) * 6.6) * smooth((y - 0.71) * 7) - 0.34 * smooth((0.49 - y) * 4)
    groom *= length[:, None]

    def fibers(width, count):
        h = p / width
        v = n(h)
        for j in range(1, count):
            v += n(h + groom * j * 0.79)
        return v / np.sqrt(count)

    fine = fibers(0.00108, 13)
    clumps = fibers(0.0029, 9)
    locks = fibers(0.009, 6)
    grain = n(p / 0.00084)
    jitter = 0.008 * clumps + 0.023 * locks + 0.012 * n(p / 0.043) + 0.006 * fine
    # Dark mantle and pale patches under the shoulder blades. A hint of
    # rust on the haunch, ears and the pasterns.
    m = y - 0.562 - 0.31 * X + 0.048 * np.sin(z * 11 + 0.38) + jitter
    coat = mix([213, 204, 186], [167, 139, 106], smooth((y - 0.055 + jitter) * 4))
    coat = mix(coat, [216, 206, 187], smooth((0.468 - y - 0.32 * X + jitter) * 12))
    coat = mix(coat, [146, 132, 113], smooth((m + 0.164) * 8))
    coat = mix(coat, [91, 89, 86], smooth((m + 0.076) * 10))
    coat = mix(coat, [47, 46, 46], smooth((m - 0.015) * 8))
    coat = mix(coat, [50, 48, 45], smooth((y - 0.689 - 0.33 * X + jitter) * 13))
    hind = spot((z + 0.38) / 0.157, (y - 0.52 + jitter) / 0.17)
    coat = mix(coat, [174, 146, 107], 0.83 * hind)
    coat = mix(coat, [72, 67, 62], spot((z + 0.516) / 0.081, (y - 0.67 + jitter) / 0.109) * 0.76)
    coat = mix(coat, [83, 73, 60], spot((z - 0.284) / 0.038, (y - 0.30 + jitter) / 0.112) * 0.82)
    coat = mix(coat, [199, 178, 143], spot((z - 0.296) / 0.105, (y - 0.464 + jitter) / 0.126) * 0.92)
    coat = mix(coat, [189, 180, 161], spot((z - 0.058) / 0.184, (y - 0.538 + jitter) / 0.091) * 0.68)
    neck = smooth((z - 0.128) * 5.7) * smooth((y - 0.565) * 6)
    collar = 0.71 * spot((z - 0.274 - 0.33 * (y - 0.63)) / 0.076, (y - 0.733 + jitter) / 0.144)
    coat = mix(coat, [154, 148, 135], collar)
    slope = z - 0.379 - 0.29 * (y - 0.68) - 0.45 * X + jitter
    bib = smooth((slope + 0.03) * 13) * smooth((y - 0.365) * 8.0)
    coat = mix(coat, [203, 196, 181], bib)
    coat = mix(coat, [173, 145, 108], spot((z - 0.41) / 0.095, (y - 0.8 + jitter) / 0.096) * neck * 0.75)
    # The mask is strongest around the rim of each eye. The pale
    # muzzle sweeps up under it and fans out over the cheekbone.
    j = jitter * 0.207
    h = y + j
    mask = mix([197, 191, 179], [129, 110, 90], smooth((h - 0.867 + 0.29 * (z - 0.64)) * 20))
    side = smooth((X - 0.087 + (z - 0.622) * 0.13) * 27)
    grey = smooth((h - 0.887 - 0.012 * np.cos(46 * X) + 0.27 * (z - 0.65)) * 26)
    mask = mix(mask, [80, 74, 68], grey)
    mask = mix(mask, [58, 56, 55], smooth((h - 0.965 + (0.087 - X) * 0.51) * 23) * smooth((0.735 - z) * 17))
    mask = mix(mask, [170, 139, 101], spot((z - 0.551) / 0.077, (h - 0.944) / 0.048) * side)
    mask = mix(mask, [103, 92, 79], spot((z - 0.512) / 0.07, (h - 0.834) / 0.061) * side * 0.7)
    tear = spot((z - 0.656) / 0.061, (h - 0.912 + 0.35 * (z - 0.66)) / 0.035)
    mask = mix(mask, [57, 51, 48], smooth(tear * 1.17) * smooth((X - 0.025) * 33))
    mask = mix(
        mask,
        [221, 196, 151],
        spot((z - 0.641) / 0.05, (h - 0.944 + 0.11 * (z - 0.65)) / 0.011) * smooth((X - 0.025) * 32),
    )
    mask = mix(mask, [201, 179, 146], spot((z - 0.63) / 0.065, (h - 0.882 + 0.33 * (z - 0.663)) / 0.012))
    ring = spot((z - 0.662) / 0.035, (y - 0.915 + 0.3 * (z - 0.661) + j * 0.21) / 0.017)
    mask = mix(mask, [19, 17, 17], smooth(ring * 2.1) * smooth((X - 0.035) * 50))
    mask = mix(mask, [20, 19, 19], spot((z - 0.682) / 0.028, (h - 0.899 + 1.21 * (z - 0.678)) / 0.013))
    # Pepper coloured bridge, black lip line and whisker roots.
    nose = smooth((z - 0.658) * 28)
    bridge = smooth((h - 0.854 - 0.48 * X) * 24.0)
    muzzle = mix([198, 191, 172], [131, 114, 93], bridge)
    muzzle = mix(
        muzzle, [96, 88, 77], smooth((0.043 - X + j + 0.13 * (z - 0.75)) * 30) * smooth((y - 0.87) * 25)
    )
    muzzle = mix(muzzle, [49, 43, 40], smooth((z - 0.805) * 26) * smooth((h - 0.832) * 48))
    muzzle = mix(muzzle, [30, 25, 24], smooth((0.825 - y + 0.14 * (z - 0.79) + j * 0.34) * 97))
    for i in range(3):
        for k in range(5 - i):
            dots = spot(
                (z - 0.733 - 0.014 * k - 0.009 * i) / 0.0028, (y - 0.856 + 0.008 * i + 0.0015 * k) / 0.002
            )
            muzzle = mix(muzzle, [70, 62, 57], 0.84 * dots)
    mask = mix(mask, muzzle, nose)
    face = smooth((y - 0.734) * 10) * smooth((z - 0.417 + jitter * 0.49) * 8)
    coat = mix(coat, mask, face)
    # Taper the blaze down the bridge between two smoke-coloured stripes.
    brow = spot((X - 0.056 + 0.14 * (y - 0.923)) / 0.026, (y - 0.96 + j) / 0.058)
    coat = mix(coat, [67, 60, 53], brow * face * 0.84)
    stripe = spot((X - 0.101) / 0.036, (y - 0.917 + 0.063 * (z - 0.63) + j) / 0.026)
    coat = mix(coat, [62, 55, 50], stripe * face * 0.66)
    coat = mix(coat, [177, 142, 94], spot((X - 0.089) / 0.03, (y - 0.943 + j) / 0.012) * face * 0.85)
    muzzle_side = spot((z - 0.711) / 0.064, (h - 0.899 + 0.24 * (z - 0.72)) / 0.029)
    coat = mix(coat, [95, 79, 59], muzzle_side * 0.87)
    coat = mix(coat, [67, 63, 57], spot((X - 0.042) / 0.026, (h - 0.938) / 0.036) * face * 0.75)
    coat = mix(coat, [218, 194, 147], spot((X - 0.093) / 0.025, (h - 0.944) / 0.009) * face * 0.92)
    coat = mix(coat, [72, 62, 56], spot((z - 0.617) / 0.076, (h - 0.918) / 0.022) * face * side * 0.76)
    # Individual light hairs project over the darker roots.
    dark = 1.0 - smooth((coat[:, 0] - 45) / 165.0)
    fleck = np.maximum(0.0, fine - 0.6) * 19 * dark
    tone = (fine * 15 + clumps * 9 + locks * 7 + grain * 6 + fleck) * (0.81 + 0.19 * dark)
    return np.clip(coat + tone[:, None] * (1.0 - 0.29 * face[:, None]), 8, 249)
