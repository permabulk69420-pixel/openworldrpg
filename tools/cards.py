"""Tree textures from Poly Haven (CC0): the `needles` atlas and the tiling bark sets. A picture is a whole
branch: a main stem, on it side shoots of their own, and on those the scanned twigs of fir_tree_01 / pine_tree_01.
Also holds the small numba rasteriser that tools/trees.py uses.  Run: python3 tools/cards.py
"""
import json, os, subprocess
import cv2
import numpy as np
from numba import njit
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE, ART, SRC = (os.path.join(ROOT, p) for p in ('tools/cache/trees', 'art', 'source'))
FINE = 1.5  # the cells below are for a sheet 2048 wide; it is that much larger
ATLAS = int(2048 * FINE)  # how wide it is, and
HIGH = int(2560 * FINE)  # how high
SS = 2  # supersampling while composing
TINT = {'fir': (0.5, 0.6, 0.74), 'pine': (0.42, 0.66, 0.80)}  # keeps needle albedo in 0.03-0.09

# scanned twigs in the source textures: name: (tree, a point on it, its base, its tip), 2048 px
TWIGS = {
    'two': ('fir', (1666, 420), (1655, 752), (1710, 90)),
    'three': ('fir', (626, 450), (626, 636), (584, 110)),
    'nine': ('fir', (1614, 1400), (1616, 1696), (1725, 935)),
    'small': ('fir', (1108, 700), (1108, 815), (1100, 545)),
    'shoot': ('fir', (1146, 400), (1144, 462), (1160, 205)),
    'tuft': ('pine', (270, 500), (278, 890), (250, 100)),
    'tuft2': ('pine', (1600, 920), (1375, 945), (1890, 790)),
}

# name: (kind, seed, cell x, y, w, h, length of the real thing in metres)
CARDS = {
    'fir_a': ('bough', 1, 0, 0, 680, 1040, 3.5),
    'fir_b': ('bough', 2, 680, 0, 680, 1040, 3.5),
    'fir_c': ('bough', 3, 1360, 0, 680, 1040, 3.5),
    'fir_d': ('spray', 4, 1536, 1040, 512, 800, 1.8),
    'pine_a': ('pad', 5, 0, 1040, 512, 800, 2.6),
    'pine_b': ('pad', 6, 512, 1040, 512, 800, 2.6),
    'pine_c': ('pad', 7, 1024, 1040, 512, 800, 2.6),
    'comb_a': ('comb', 11, 0, 1880, 1024, 320, 0.8),
    'comb_b': ('comb', 12, 0, 2200, 1024, 320, 0.8),
    'fir_tip': ('fir_tip', 8, 1024, 1880, 384, 512, 0.75),
    'dead': ('dead', 10, 1408, 1880, 352, 640, 1.6),
}
# opaque bark patches, so that the most distant trunks can share the needles material: x, y, w, h
PATCHES = {'bark_fir': (1760, 1880, 144, 256), 'bark_pine': (1904, 1880, 144, 256)}
CARDS = {k: (*v[:2], *(int(q * FINE) for q in v[2:6]), v[6]) for k, v in CARDS.items()}
PATCHES = {k: tuple(int(q * FINE) for q in v) for k, v in PATCHES.items()}
# fir fans: twigs per side, twig length (x card width), twigs missing
FIR = {1: (11, 0.60, 0.0), 2: (9, 0.62, 0.0), 3: (8, 0.56, 0.12), 4: (10, 0.58, 0.08)}


def download():
    """Fetch the twig textures (alpha only comes with the .blend bundle) and the barks."""
    def get(url, dst):
        if not os.path.exists(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            subprocess.run(['curl', '-sSf', '--retry', '3', '-o', dst + '.part', url], check=True)
            os.rename(dst + '.part', dst)

    def files(i):
        return json.loads(subprocess.check_output(['curl', '-sSf', f'https://api.polyhaven.com/files/{i}']))

    for i in ('fir_tree_01', 'pine_tree_01'):
        if os.path.exists(f'{CACHE}/{i}/textures/{i}_twig_alpha_2k.png'):
            continue
        f = files(i)
        for fmt, maps in (('gltf', ('twig_diff', 'twig_nor')), ('blend', ('twig_alpha',))):
            for k, v in f[fmt]['2k'][fmt]['include'].items():
                if any(m in k for m in maps):
                    get(v['url'], f'{CACHE}/{i}/{k}')
    for i in ('pine_bark', 'bark_brown_02'):
        if not os.path.exists(f'{CACHE}/{i}/{i}_nor_gl_1k.jpg'):
            f = files(i)
            for m in ('Diffuse', 'nor_gl'):
                get(f[m]['1k']['jpg']['url'], f'{CACHE}/{i}/{i}_{m}_1k.jpg')


@njit(cache=True)
def raster(xy, depth, uv, nrm, tex, alpha, shade, col, nor, z, cut, iw):
    """Alpha tested z-buffered triangles. xy in pixels (T,3,2), larger depth is nearer,
    iw is 1/distance per corner for perspective (ones when orthographic)."""
    H, W = z.shape
    th, tw = alpha.shape
    for t in range(xy.shape[0]):
        x0, y0 = xy[t, 0]
        x1, y1 = xy[t, 1]
        x2, y2 = xy[t, 2]
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        for y in range(max(int(min(y0, y1, y2)), 0), min(int(max(y0, y1, y2)) + 1, H)):
            py = y + 0.5
            for x in range(max(int(min(x0, x1, x2)), 0), min(int(max(x0, x1, x2)) + 1, W)):
                px = x + 0.5
                a = ((x1 - px) * (y2 - py) - (x2 - px) * (y1 - py)) / area
                b = ((x2 - px) * (y0 - py) - (x0 - px) * (y2 - py)) / area
                c = 1.0 - a - b
                if a < -1e-5 or b < -1e-5 or c < -1e-5:
                    continue
                d = a * depth[t, 0] + b * depth[t, 1] + c * depth[t, 2]
                if d <= z[y, x]:
                    continue
                pa, pb, pc = a * iw[t, 0], b * iw[t, 1], c * iw[t, 2]
                q = 1.0 / (pa + pb + pc)
                u = (pa * uv[t, 0, 0] + pb * uv[t, 1, 0] + pc * uv[t, 2, 0]) * q
                v = (pa * uv[t, 0, 1] + pb * uv[t, 1, 1] + pc * uv[t, 2, 1]) * q
                i = int((v % 1.0) * th) % th
                j = int((u % 1.0) * tw) % tw
                if alpha[i, j] < cut:
                    continue
                z[y, x] = d
                s = a * shade[t, 0] + b * shade[t, 1] + c * shade[t, 2]
                for k in range(3):
                    col[y, x, k] = tex[i, j, k] * s
                    nor[y, x, k] = a * nrm[t, 0, k] + b * nrm[t, 1, k] + c * nrm[t, 2, k]


def rgb(path):
    return np.asarray(Image.open(path).convert('RGB'))


def to_linear(c):
    c = c / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(c):
    c = np.clip(c, 0, 1)
    return (np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055) * 255 + 0.5).astype(np.uint8)


def pad(img, mask):
    """Spread the colour of covered pixels outwards over the uncovered ones."""
    _, (i, j) = ndimage.distance_transform_edt(~mask, return_indices=True)
    return img[i, j]


def load_twigs():
    """Cut each scanned twig out: linear colour, alpha, tangent normal, base and tip."""
    out, sheets = {}, {}
    for name, (kind, at, base, tip) in TWIGS.items():
        if kind not in sheets:
            d = f'{CACHE}/{kind}_tree_01/textures/{kind}_tree_01_twig'
            alpha = rgb(f'{d}_alpha_2k.png')[..., 0]
            blobs, _ = ndimage.label(ndimage.binary_dilation(alpha > 128, iterations=3))
            sheets[kind] = (to_linear(rgb(f'{d}_diff_2k.jpg')).astype(np.float32) * TINT[kind],
                            alpha, rgb(f'{d}_nor_gl_2k.jpg') / 127.5 - 1, blobs)
        colour, alpha, normal, blobs = sheets[kind]
        ys, xs = ndimage.find_objects((blobs == blobs[at[1], at[0]]).astype(int))[0]
        a = np.where(blobs[ys, xs] == blobs[at[1], at[0]], alpha[ys, xs], 0).astype(np.float32) / 255
        origin = np.array([xs.start, ys.start])
        out[name] = (pad(colour[ys, xs], a > 0.5), a, pad(normal[ys, xs], a > 0.5).astype(np.float32),
                     np.array(base) - origin, np.array(tip) - origin)
    return out


class Canvas:
    """A card being composed; angles are clockwise from straight up, in pixels."""

    def __init__(self, w, h, width=None):
        self.w, self.h = w, h
        self.width = width or w  # of the finished card; the canvas may be wider so nothing is cut off
        self.colour = np.zeros((h, w, 3), np.float32)
        self.alpha = np.zeros((h, w), np.float32)
        self.normal = np.zeros((h, w, 3), np.float32)

    def over(self, colour, alpha, normal):
        a = alpha[..., None]
        self.colour = colour * a + self.colour * (1 - a)
        self.normal = normal * a + self.normal * (1 - a)
        self.alpha = alpha + self.alpha * (1 - alpha)

    def twig(self, twig, at, angle, length, shade, squash=1.0):
        """Lay a scanned twig down from `at`; darker at its base, lighter and yellower at its tip."""
        colour, alpha, normal, base, tip = twig
        v = tip - base
        k = length / np.hypot(*v)
        own = np.arctan2(v[0], -v[1])
        rot = lambda t: np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
        m = rot(angle) @ np.diag([k * squash, k]) @ rot(-own)
        m = np.column_stack([m, np.asarray(at) - m @ base])
        corners = np.array([[0, 0], [alpha.shape[1], 0], [0, alpha.shape[0]], alpha.shape[::-1]])
        q = corners @ m[:, :2].T + m[:, 2]
        x0, y0 = np.clip(np.floor(q.min(0)).astype(int), 0, (self.w, self.h))
        x1, y1 = np.clip(np.ceil(q.max(0)).astype(int) + 1, 0, (self.w, self.h))
        if x1 <= x0 or y1 <= y0:
            return
        m[:, 2] -= (x0, y0)
        size = (int(x1 - x0), int(y1 - y0))
        warp = lambda img: cv2.warpAffine(img, m, size, flags=cv2.INTER_LINEAR)
        yy, xx = np.mgrid[0:alpha.shape[0], 0:alpha.shape[1]]
        t = np.clip(((xx - base[0]) * v[0] + (yy - base[1]) * v[1]) / (v @ v), 0, 1).astype(np.float32)
        t = t[..., None] ** 0.8
        grade = shade * (0.55 + 0.9 * t) * (1 + t * np.array([0.24, 0.08, -0.25], np.float32))
        c, a, n = warp((colour * grade).astype(np.float32)), warp(alpha), warp(normal)
        turn = angle - own
        nx = n[..., 0] * np.cos(turn) + n[..., 1] * np.sin(turn)
        ny = -n[..., 0] * np.sin(turn) + n[..., 1] * np.cos(turn)
        n = np.dstack([nx, ny, n[..., 2]]).astype(np.float32)
        part = Canvas(size[0], size[1])
        part.colour, part.alpha, part.normal = (self.colour[y0:y1, x0:x1], self.alpha[y0:y1, x0:x1],
                                                self.normal[y0:y1, x0:x1])
        part.over(c, a, n)
        self.colour[y0:y1, x0:x1], self.alpha[y0:y1, x0:x1], self.normal[y0:y1, x0:x1] = \
            part.colour, part.alpha, part.normal

    def stick(self, pts, w0, w1, colour):
        """A tapered woody stem along a polyline."""
        for i in range(len(pts) - 1):
            mask = np.zeros((self.h, self.w), np.uint8)
            width = max(1, int(round(w0 + (w1 - w0) * i / max(len(pts) - 2, 1))))
            cv2.line(mask, tuple(int(v) for v in pts[i]), tuple(int(v) for v in pts[i + 1]), 255, width, cv2.LINE_AA)
            a = mask.astype(np.float32) / 255
            ys, xs = np.nonzero(a)
            if not len(ys):
                continue
            box = np.s_[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            a = a[box]
            grain = cv2.resize(np.random.default_rng(i).uniform(0.6, 1.45, (a.shape[0] // 6 + 1, a.shape[1] // 3 + 1)),
                               a.shape[::-1]).astype(np.float32)
            alpha = a[..., None]
            self.colour[box] = np.float32(colour) * grain[..., None] * alpha + self.colour[box] * (1 - alpha)
            self.normal[box] = np.float32((0, 0, 1)) * alpha + self.normal[box] * (1 - alpha)
            self.alpha[box] = a + self.alpha[box] * (1 - a)


WOOD = (0.045, 0.031, 0.02)


def along(pts, t):
    """Point and heading at fraction t of a polyline."""
    f = t * (len(pts) - 1)
    i = min(int(f), len(pts) - 2)
    d = pts[i + 1] - pts[i]
    return pts[i] + d * (f - i), np.arctan2(d[0], -d[1])


def stem_line(rng, w, h, wander):
    ys = np.linspace(h - 4, h * 0.2, 9)
    xs = w / 2 + np.cumsum(rng.normal(0, wander * w, 9)) * np.linspace(0, 1, 9)
    return np.stack([xs, ys], 1)


def fir_fan(c, rng, twigs, seed):
    per_side, reach, missing = FIR[seed]
    stem = stem_line(rng, c.w, c.h, 0.012)
    names = ['two', 'three', 'nine', 'small']
    layers = []
    for side in (-1, 1):
        for i in range(per_side):
            t = (i + rng.uniform(0.25, 0.75) + (0.25 if side > 0 else -0.05)) / (per_side + 0.3)
            if rng.random() < missing:
                continue
            envelope = np.interp(t, [0, 0.12, 0.35, 0.7, 1], [0.45, 0.85, 1.0, 0.75, 0.34])
            angle = side * np.radians(np.interp(t, [0, 1], [68, 40]) + rng.uniform(-7, 7))
            length = c.width * reach * envelope * rng.uniform(0.85, 1.12)
            name = names[rng.integers(len(names))] if length > c.width * 0.25 else ['shoot', 'small'][rng.integers(2)]
            layers.append((rng.random(), t * 0.94, name, angle, length))
    # short shoots lying under the stem keep the middle from looking combed
    under = [(rng.uniform(-1, -0.5), rng.uniform(0.1, 0.75), 'shoot', rng.choice([-1, 1]) * rng.uniform(0.3, 0.9),
              c.width * rng.uniform(0.18, 0.28)) for _ in range(per_side)]
    for order, t, name, angle, length in sorted(under + layers, key=lambda l: l[0]):
        at, heading = along(stem, t)
        shade = 0.55 if order < 0 else 0.72 + 0.34 * order
        c.twig(twigs[name], at, heading + angle, length, shade * (0.8 + 0.25 * t), squash=0.9)
    c.stick(stem, c.width * 0.024, c.width * 0.008, WOOD)
    at, heading = along(stem, 0.93)
    c.twig(twigs['three'], at, heading, c.h * 0.17, 1.1)
    c.twig(twigs['shoot'], along(stem, 0.5)[0], along(stem, 0.5)[1], c.h * 0.12, 0.8)


def shoots(twigs, rng):
    """Side shoots of a branch, each put together from the scanned twigs, to be laid down as twigs themselves."""
    out = []
    for seed in (1, 2, 4, 1, 2):
        c = Canvas(760, 760, 420)
        fir_fan(c, rng, twigs, seed)
        a = c.alpha[..., None]
        solid = c.alpha > 0.3
        out.append((pad(c.colour / np.maximum(a, 1e-3), solid).astype(np.float32), c.alpha.copy(), pad(c.normal / np.maximum(a, 1e-3), solid).astype(np.float32),
                    np.array([c.w / 2, c.h - 4.0]), np.array([c.w / 2, c.h * 0.05])))
    return out


def bough(c, rng, twigs, seed):
    """A whole branch of a spruce from above: side shoots to the left and right, longest a third of the way out, shorter to the tip."""
    own = shoots(twigs, rng)
    stem = stem_line(rng, c.w, c.h, 0.010)
    n = 8
    layers = []
    for side in (-1, 1):
        for i in range(n):
            t = (i + rng.uniform(0.25, 0.75) + (0.5 if side > 0 else 0.0)) / (n + 0.8)
            reach = np.interp(t, [0, 0.10, 0.30, 0.60, 0.85, 1], [0.40, 0.66, 0.74, 0.62, 0.44, 0.30]) * rng.uniform(0.84, 1.08)
            angle = side * np.radians(np.interp(t, [0, 1], [70, 36]) + rng.uniform(-7, 7))
            layers.append((0.35 + 0.65 * rng.random(), 0.02 + t * 0.90, angle, c.width * reach, 0.62))
        for i in range(5):  # darker, shorter ones under them, near the stem
            t = rng.uniform(0.04, 0.80)
            layers.append((rng.uniform(0, 0.3), t, side * np.radians(rng.uniform(30, 80)), c.width * np.interp(t, [0, 0.3, 1], [0.24, 0.36, 0.20]), 0.9))
    for order, t, angle, length, slim in sorted(layers, key=lambda l: l[0]):
        at, heading = along(stem, t)
        c.twig(own[rng.integers(len(own))], at, heading + angle, length, 0.50 + 0.58 * order, squash=slim * rng.uniform(0.9, 1.1))
    c.stick(stem[:6], c.width * 0.016, c.width * 0.006, WOOD)
    at, heading = along(stem, 0.90)
    for k in (-0.55, 0.55, 0.0):
        c.twig(own[rng.integers(len(own))], at, heading + k, c.h * 0.17, 1.0, squash=0.7)


def comb(c, rng, twigs):
    """What hangs from a branch of a spruce, from the side. The stem runs along the top."""
    for i in range(46):
        t = (i * 0.618034) % 1
        long_ = c.h * np.interp(t, [0, 0.15, 0.5, 1], [0.55, 0.9, 0.86, 0.45]) * rng.uniform(0.6, 1.05)
        order = i / 46
        name = ['two', 'three', 'nine'][rng.integers(3)]
        c.twig(twigs[name], (c.w / 2 + (t - 0.5) * c.width * 0.93, c.h * 0.03), np.pi + rng.normal(0, 0.20) - 0.25 * (t - 0.2), long_, 0.40 + 0.55 * order, squash=0.85)


def pad_(c, rng, twigs):
    """The end of a pine's limb: tufts close together, dark ones behind and light ones in front."""
    middle = np.array([c.w / 2, c.h * 0.44])
    half = np.array([c.width * 0.40, c.h * 0.31])
    stem = np.array([[c.w / 2, c.h - 4], [c.w / 2 + c.width * 0.02, c.h * 0.8], [c.w / 2 - c.width * 0.01, c.h * 0.62], middle])
    ends = []
    for i in range(15):
        a = i * 2.39996 + rng.uniform(-0.3, 0.3)
        q = np.sqrt((i + 0.5) / 15) * rng.uniform(0.88, 1.05)
        ends.append(middle + half * q * (np.cos(a), np.sin(a)))
    c.stick(stem, c.width * 0.040, c.width * 0.020, WOOD)
    for e in ends:
        t = np.clip((stem[0, 1] - e[1]) / (stem[0, 1] - middle[1]) * 0.75, 0.25, 0.97)
        at, _ = along(stem, t)
        c.stick([at, (at + e) / 2 + (0, c.h * 0.012), e], c.width * 0.016, c.width * 0.008, WOOD)
    size = c.h * 0.125
    for layer, (n, shade) in enumerate(((3, 0.46), (4, 0.70), (4, 1.0))):
        for k in rng.permutation(len(ends)):
            e = ends[k]
            out = e - middle
            heading = np.arctan2(out[0], -out[1]) * 0.75
            for j in range(n):
                a = heading + (j - (n - 1) / 2) * 0.70 + rng.uniform(-0.25, 0.25)
                at = e + rng.normal(0, size * 0.16, 2) + (0, size * (0.22 - 0.12 * layer))
                c.twig(twigs[['tuft', 'tuft2'][rng.integers(2)]], at, a, size * rng.uniform(0.85, 1.2), shade * rng.uniform(0.85, 1.12) * (1.06 - 0.25 * (e[1] - middle[1]) / half[1]), squash=1.1)


def dead_fan(c, rng):
    def grow(at, angle, length, width, depth):
        pts = [np.asarray(at, float)]
        for _ in range(4):
            angle += rng.normal(0, 0.14)
            pts.append(pts[-1] + length / 4 * np.array([np.sin(angle), -np.cos(angle)]))
        c.stick(pts, width, width * 0.45, (0.05, 0.043, 0.036))
        if depth:
            for k in range(3 + depth):
                p, heading = along(np.array(pts), (k + 1) / (4.3 + depth))
                grow(p, heading + (1 if k % 2 else -1) * rng.uniform(0.6, 1.1), length * rng.uniform(0.22, 0.4),
                     width * 0.45, depth - 1)

    grow((c.w / 2, c.h - 4), 0.0, c.h * 0.94, c.width * 0.05, 2)


def make_card(name, twigs, atlas_col, atlas_nor):
    kind, seed, cx, cy, cw, ch, metres = CARDS[name]
    rng = np.random.default_rng(seed)
    c = Canvas(cw * SS * 3 // 2, ch * SS, cw * SS)
    if kind == 'bough':
        bough(c, rng, twigs, seed)
    elif kind == 'spray':
        fir_fan(c, rng, twigs, seed)
    elif kind == 'comb':
        comb(c, rng, twigs)
    elif kind == 'pad':
        pad_(c, rng, twigs)
    elif kind == 'dead':
        dead_fan(c, rng)
    elif kind == 'fir_tip':
        c.twig(twigs['two'], (c.w / 2, c.h - 4), 0, c.h * 0.95, 0.95)
    else:
        c.twig(twigs['tuft'], (c.w / 2, c.h - 4), 0, c.h * 0.96, 0.95)
    # shrink to fit the cell with a margin, stem staying at the bottom centre
    rows, cols = np.nonzero(c.alpha > 0.3)
    half = max(c.w / 2 - cols.min(), cols.max() - c.w / 2) + 2
    fit = min(1.0, (c.width / 2 - 8 * SS) / half, (c.h - 8 * SS) / (c.h - rows.min()))
    m = np.float32([[fit, 0, c.width / 2 - fit * c.w / 2], [0, fit, (c.h - 4) * (1 - fit)]])
    warp = lambda img: cv2.warpAffine(img, m, (c.width, c.h), flags=cv2.INTER_LINEAR)
    alpha, colour, normal = warp(c.alpha), warp(c.colour), warp(c.normal)  # both premultiplied by alpha
    alpha = cv2.dilate(alpha, np.ones((2, 2)))  # half a texel fatter needles survive the mips
    colour, normal = cv2.dilate(colour, np.ones((2, 2))), cv2.dilate(normal, np.ones((2, 2)))
    small = lambda a: cv2.resize(a, (cw, ch), interpolation=cv2.INTER_AREA)
    cov = small(alpha)
    weight = cov[..., None]
    colour = small(colour) / np.maximum(weight, 1e-4)
    n = small(normal) / np.maximum(weight, 1e-4)
    n = n * (0.6, 0.6, 0.4) + (0, 0, 0.6)
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
    a = np.clip(cov * 1.3, 0, 1)
    solid = a > 0.15
    colour = np.clip(pad(colour, solid), 0, 0.3)
    if kind in ('bough', 'comb', 'pad', 'spray'):
        # The smallest gaps between the needles are closed with something dark: they would only flicker.
        whole = cv2.morphologyEx(a.astype(np.float32), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7) if kind != 'pad' else (9, 9)))
        new = np.clip(whole - a, 0, 1)[..., None]
        colour = colour * (1 - new) + colour * 0.42 * new
        a = whole
    atlas_col[cy:cy + ch, cx:cx + cw, :3] = to_srgb(colour)
    atlas_col[cy:cy + ch, cx:cx + cw, 3] = (a * 255 + 0.5).astype(np.uint8)
    atlas_nor[cy:cy + ch, cx:cx + cw] = ((pad(n, solid) * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)
    rows, cols = np.nonzero(a > 0.4)
    used = min(max(cw / 2 - cols.min(), cols.max() + 1 - cw / 2) + 3, cw / 2)
    top = max(rows.min() - 3, 0)
    hull = cv2.convexHull(np.stack([cols, rows], 1).astype(np.int32))
    per_px = metres / (ch - top)
    mean = colour[a > 0.5].mean(0)
    print(f'{name}: {2 * used * per_px:.2f} x {metres} m, {len(rows) / cv2.contourArea(hull):.0%} of outline covered, '
          f'mean albedo {mean.round(3)}')
    # rect in the atlas (0..1, glTF convention: v down) and its size in metres
    return {'uv': [(cx + cw / 2 - used) / ATLAS, (cy + top) / HIGH, (cx + cw / 2 + used) / ATLAS, (cy + ch - 2) / HIGH],
            'size': [2 * used * per_px, metres], 'colour': mean.tolist()}


def bark_set(name, asset, target, saturation=1.0):
    """1024 tiling bark, scaled to the given mean linear albedo."""
    lin = to_linear(rgb(f'{CACHE}/{asset}/{asset}_Diffuse_1k.jpg'))
    # even out broad light and dark patches, which show as stripes when tiled
    broad = ndimage.gaussian_filter(lin @ (0.2126, 0.7152, 0.0722), 110, mode='wrap')
    lin *= ((broad.mean() / broad) ** 0.8)[..., None]
    grey = (lin @ (0.2126, 0.7152, 0.0722))[..., None]
    lin = lin * saturation + grey * (1 - saturation)
    lin *= target / grey.mean()
    Image.fromarray(to_srgb(lin)).save(f'{ART}/{name}_albedo.jpg', quality=92)
    Image.open(f'{CACHE}/{asset}/{asset}_nor_gl_1k.jpg').convert('RGB').save(f'{ART}/{name}_normal.jpg', quality=92)


def bark_patch(name, atlas_col, atlas_nor):
    x, y, w, h = PATCHES[name]
    for atlas, kind in ((atlas_col, 'albedo'), (atlas_nor, 'normal')):
        im = np.asarray(Image.open(f'{ART}/{name}_{kind}.jpg').resize((w, h), Image.BOX), np.float32)
        # mostly the average: stretched over a whole trunk, strong detail would turn into bands
        atlas[y:y + h, x:x + w, :3] = (im * 0.3 + im.mean((0, 1)) * 0.7 + 0.5).astype(np.uint8)
    atlas_col[y:y + h, x:x + w, 3] = 255
    # the rect used is inset so that the mips stay opaque
    return {'uv': [(x + 32) / ATLAS, (y + 32) / HIGH, (x + w - 32) / ATLAS, (y + h - 32) / HIGH]}


def main():
    download()
    os.makedirs(ART, exist_ok=True)
    os.makedirs(SRC, exist_ok=True)
    bark_set('bark_fir', 'bark_brown_02', 0.09)
    bark_set('bark_pine', 'pine_bark', 0.095, 0.8)
    col = np.zeros((HIGH, ATLAS, 4), np.uint8)
    nor = np.full((HIGH, ATLAS, 3), 128, np.uint8)
    nor[..., 2] = 255
    twigs = load_twigs()
    meta = {name: make_card(name, twigs, col, nor) for name in CARDS}
    meta.update({f'{name}_patch': bark_patch(name, col, nor) for name in PATCHES})
    Image.fromarray(col).save(f'{ART}/needles_albedo.png')
    Image.fromarray(nor).save(f'{ART}/needles_normal.jpg', quality=92)
    json.dump(meta, open(f'{SRC}/trees_cards.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
