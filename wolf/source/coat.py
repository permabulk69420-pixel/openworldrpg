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
    "honey": (241, 183, 72),
    "pupil": (9, 8, 7),
    "glint": (240, 236, 216),
    "gum": (89, 41, 41),
    "tongue": (162, 84, 82),
    "bone": (222, 206, 163),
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
    x, y, z = grid[valid].T
    X = abs(x)

    # Streaked guard hairs follow the flanks, falling vertically down the legs.
    from scipy.ndimage import map_coordinates

    def noise(u, v, du, dv):
        return map_coordinates(
            rng.normal(size=(1024, 1024)).astype("f"), [u / du, v / dv], order=1, mode="grid-wrap"
        )

    def mix(a, b, m):
        return a + (np.asarray(b, "f") - a) * m[:, None]

    def spot(dx, dy):
        return np.exp(-(dx**2) - dy**2)

    flow = smooth((y - 0.24) / 0.29)
    # Blend two independent comb directions so the markings don't swirl
    # around the haunches or meet at a seam on the muzzle.
    u = y - 0.44 * z + 0.23 * x
    l = z + 0.46 * y + 0.19 * x

    def hairs(a, b):
        a = a + 0.0025 * noise(a, b, 0.016, 0.021)
        return (
            noise(a, b, 0.0014, 0.009) * 18
            + noise(a + 0.21 * b, b, 0.0027, 0.019) * 13
            + noise(a - 0.23 * b, b, 0.009, 0.035) * 13
        )

    fur = hairs(u, l) * flow + (1 - flow) * hairs(z + 0.76 * x, y - 0.51 * x)
    fur += 0.42 * hairs(x + 0.27 * y, z + 0.46 * y)
    fleck = noise(x + y - z, l, 0.025, 0.043) * 0.022 + 0.00072 * fur
    # Cool saddle bordered with tawny flanks and an ivory belly, socks and bib.
    d = y - 0.535 + 0.065 * np.cos(13 * z) - 0.28 * X + fleck
    coat = mix([226, 217, 196], [172, 146, 112], smooth((y - 0.124 - 0.14 * np.cos(16 * z) + fleck) * 4.4))
    coat = mix(coat, [226, 216, 194], smooth((0.52 - y - 0.5 * X + fleck) * 10))
    coat = mix(coat, [190, 166, 130], smooth((d + 0.111) * 10))
    coat = mix(coat, [137, 133, 122], smooth((d + 0.036) * 14))
    coat = mix(coat, [73, 70, 68], smooth((d - 0.018) * 9))
    coat = mix(coat, [49, 48, 47], smooth((y - 0.665 - 0.45 * X - 0.16 * z + fleck) * 13))
    bib = smooth((z - 0.306 + 0.39 * (0.67 - y) - X * 0.66 + fleck) * 16) * smooth((y - 0.336) * 16)
    coat = mix(coat, [223, 210, 183], bib)
    coat = mix(coat, [214, 202, 181], spot((z - 0.275) / 0.079, (y - 0.54 + fleck) / 0.126) * 0.69)
    coat = mix(
        coat, [69, 61, 58], spot((z - 0.19 - 0.49 * (y - 0.52)) / 0.077, (y - 0.59 + fleck) / 0.165) * 0.64
    )
    coat = mix(coat, [184, 152, 113], spot((z + 0.35) / 0.146, (y - 0.542 + fleck) / 0.13) * 0.7)
    # Wedge of pale cheek fur, frame the dark cap, brows and tear line.
    h = y + 0.34 * (z - 0.666) + fleck * 0.32
    head = mix([213, 205, 185], [178, 147, 107], smooth((h - 0.842) * 23))
    head = mix(head, [109, 104, 94], smooth((h - 0.862 + (0.1 - X) * 0.76) * 14))
    head = mix(head, [70, 65, 60], smooth((h - 0.928 + (0.09 - X) * 0.84) * 19))
    head = mix(head, [219, 200, 167], spot((z - 0.55) / 0.085, (y - 0.877 + fleck * 0.53) / 0.049))
    head = mix(
        head, [72, 62, 56], spot((z - 0.626) / 0.079, (y - 0.919 + 0.08 * (z - 0.66) + fleck * 0.16) / 0.025)
    )
    head = mix(
        head,
        [233, 201, 149],
        spot((z - 0.658) / 0.047, (y - 0.944 + 0.19 * (z - 0.655) + fleck * 0.16) / 0.013)
        * smooth((X - 0.039) * 29),
    )
    head = mix(head, [42, 34, 29], spot((z - 0.679) / 0.052, (y - 0.912 + 0.52 * (z - 0.671)) / 0.016))
    head = mix(head, [190, 161, 117], smooth((z - 0.697) * 35))
    head = mix(
        head,
        [77, 67, 60],
        smooth((0.055 - X + fleck * 0.31) * 39) * smooth((y - 0.896) * 60) * smooth((z - 0.65) * 33),
    )
    line = 0.873 + 0.016 * np.cos(28 * (z - 0.655)) - 0.38 * (z - 0.817).clip(0) + fleck * 0.19
    head = mix(head, [217, 205, 185], smooth((line - y) * 95))
    head = mix(head, [64, 51, 46], smooth((0.839 - y + fleck * 0.1) * 122) * smooth((z - 0.683) * 22))
    head = mix(head, [49, 44, 42], smooth((z - 0.822) * 39) * smooth((y - 0.85) * 45))
    coat = mix(coat, head, smooth((y - 0.692) * 11) * smooth((z - 0.394 + fleck) * 10))
    grain = rng.normal(size=x.shape) * 6.4 + fur * (0.34 + 0.49 * flow)
    img[:HEIGHT][valid] = np.clip(coat + grain[:, None], 0, 255)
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
