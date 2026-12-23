"""Broadleaf, crop and flower textures (all sources CC0): the `leaves` atlas and the tiling bark
sets bark_oak and bark_birch. Sprays are composed from scanned single leaves (ambientCG LeafSet,
Poly Haven plant textures); ears, petals and apples are drawn. Run: python3 tools/leaves.py
"""
import io, json, os, subprocess, sys, zipfile
import cv2
import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cards import ART, ROOT, SRC, Canvas, pad, rgb, to_linear, to_srgb

CACHE = f'{ROOT}/tools/cache/green'
ATLAS = 2048
SS = 2
WOOD = (0.05, 0.036, 0.024)

# name: cell x, y, w, h, height of the real thing in metres
CARDS = {
    'linden_a': (0, 0, 512, 512, 1.15), 'linden_b': (512, 0, 512, 512, 1.15),
    'oak_a': (1024, 0, 512, 512, 1.1), 'oak_b': (1536, 0, 512, 512, 1.1),
    'birch_a': (0, 512, 384, 512, 1.0), 'birch_b': (384, 512, 384, 512, 1.0),
    'apple_a': (768, 512, 384, 512, 0.75), 'apple_b': (1152, 512, 384, 512, 0.75),
    'hawthorn': (1536, 512, 512, 512, 0.75),
    'willow_a': (0, 1024, 256, 640, 1.9), 'willow_b': (256, 1024, 256, 640, 1.9),
    'reed': (512, 1024, 256, 640, 1.5), 'wheat_a': (768, 1024, 256, 640, 1.08),
    'wheat_b': (1024, 1024, 256, 640, 1.08), 'meadow': (1280, 1024, 384, 640, 0.72),
    'hazel': (1664, 1024, 384, 384, 0.8), 'wheat_top': (1664, 1408, 384, 384, 0.6),
    'daisy': (0, 1664, 256, 384, 0.52), 'buttercup': (256, 1664, 256, 384, 0.46),
    'poppy': (512, 1664, 256, 384, 0.55), 'cornflower': (768, 1664, 256, 384, 0.55),
    'cabbage': (1024, 1664, 320, 384, 0.3), 'nettle': (1344, 1664, 320, 384, 0.75),
    'herbs': (1664, 1792, 256, 192, 0.34),
}
# opaque patches: distant trunks and apples share the leaves material
PATCHES = {'bark_oak_patch': (1920, 1792, 64, 256), 'bark_birch_patch': (1984, 1792, 64, 256),
           'apple_patch': (1664, 1984, 128, 64)}

LEAFSETS = {'linden': '023', 'linden2': '004', 'oak': '016', 'birch': '014', 'apple': '003',
            'willow': '020', 'hazel': '009', 'nettle': '001'}
PLANTS = ('grass_medium_02', 'dandelion_01')


def download():
    def get(url, dst):
        if not os.path.exists(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            subprocess.run(['curl', '-sSfL', '--retry', '3', '-A', 'asset-fetch', '-o', dst + '.part', url], check=True)
            os.rename(dst + '.part', dst)

    def files(i):
        return json.loads(subprocess.check_output(['curl', '-sSf', f'https://api.polyhaven.com/files/{i}']))

    for n in LEAFSETS.values():
        get(f'https://ambientcg.com/get?file=LeafSet{n}_1K-JPG.zip', f'{CACHE}/zips/LeafSet{n}.zip')
    for i in PLANTS:
        if os.path.exists(f'{CACHE}/{i}/{i}_alpha_1k.png'):
            continue
        f = files(i)
        inc = dict(f['gltf']['1k']['gltf']['include'])
        inc.update(f['blend']['1k']['blend']['include'])
        for k, v in inc.items():
            if any(m in k for m in ('diff', 'alpha', 'nor_gl')) and not k.endswith('.exr'):
                get(v['url'], f'{CACHE}/{i}/{os.path.basename(k)}')
    if not os.path.exists(f'{CACHE}/tree_bark_03/nor_gl.jpg'):
        f = files('tree_bark_03')
        for m in ('Diffuse', 'nor_gl'):
            get(f[m]['1k']['jpg']['url'], f'{CACHE}/tree_bark_03/{m}.jpg')


# ---------------------------------------------------------------- scanned pieces

def piece(colour, alpha, normal, base, tip, target):
    """A cut-out leaf: linear colour scaled to the target mean, alpha, normal, base and tip."""
    solid = alpha > 0.5
    colour = colour * (np.asarray(target, np.float32) / np.maximum(colour[solid].mean(0), 1e-4))
    mean = colour[solid].mean(0)
    colour = mean + (colour - mean) * 0.75  # calmer scan contrast, fewer sparkling veins
    return (pad(colour.astype(np.float32), solid), alpha, pad(normal, solid).astype(np.float32),
            np.array(base, float), np.array(tip, float))


def leafset(key, target):
    n = LEAFSETS[key]
    z = zipfile.ZipFile(f'{CACHE}/zips/LeafSet{n}.zip')
    read = lambda tag: np.asarray(Image.open(io.BytesIO(z.read(
        next(x for x in z.namelist() if x.endswith(tag))))).convert('RGB'))
    colour = to_linear(read('_Color.jpg')).astype(np.float32)
    alpha = read('_Opacity.jpg')[..., 0].astype(np.float32) / 255
    normal = read('_NormalGL.jpg') / 127.5 - 1
    blobs, _ = ndimage.label(alpha > 0.5)
    out = []
    for i, (ys, xs) in enumerate(ndimage.find_objects(blobs)):
        if (ys.stop - ys.start) * (xs.stop - xs.start) < 6000:
            continue
        a = np.where(blobs[ys, xs] == i + 1, alpha[ys, xs], 0)
        c, nn = colour[ys, xs], normal[ys, xs]
        if key == 'linden':  # scanned lying on their side, stalk to the left
            a, c, nn = np.rot90(a).copy(), np.rot90(c).copy(), np.rot90(nn).copy()
            nn = np.dstack([-nn[..., 1], nn[..., 0], nn[..., 2]])
        h, w = a.shape
        bx = np.nonzero(a[-4:].max(0) > 0.5)[0]
        tx = np.nonzero(a[:4].max(0) > 0.5)[0]
        out.append(piece(c, a, nn, (bx.mean() if len(bx) else w / 2, h), (tx.mean() if len(tx) else w / 2, 0), target))
    return out


def plant_texture(name):
    d = f'{CACHE}/{name}/{name}'
    alpha = np.asarray(Image.open(f'{d}_alpha_1k.png').convert('L'), np.float32) / 255
    return to_linear(rgb(f'{d}_diff_1k.jpg')).astype(np.float32), alpha, rgb(f'{d}_nor_gl_1k.jpg') / 127.5 - 1


def blades():
    """The long upright grass blades of grass_medium_02."""
    colour, alpha, normal = plant_texture('grass_medium_02')
    blobs, _ = ndimage.label(alpha > 0.5)
    out = []
    for i, (ys, xs) in enumerate(ndimage.find_objects(blobs)):
        h, w = ys.stop - ys.start, xs.stop - xs.start
        if h < 400 or w > 130:
            continue
        a = np.where(blobs[ys, xs] == i + 1, alpha[ys, xs], 0)
        a = cv2.dilate(a, np.ones((3, 3)))
        bx, tx = np.nonzero(a[-6:].max(0) > 0.5)[0], np.nonzero(a[:6].max(0) > 0.5)[0]
        out.append(piece(colour[ys, xs], a, normal[ys, xs], (bx.mean(), h), (tx.mean(), 0), (0.1, 0.15, 0.045)))
    return out


# ---------------------------------------------------------------- composing

class Card(Canvas):
    def __init__(self, name, seed):
        x, y, w, h, metres = CARDS[name]
        super().__init__(w * SS * 3 // 2, h * SS, w * SS)
        self.name, self.rng = name, np.random.default_rng(seed)

    def leaf(self, leaf, at, angle, length, shade=1.0, squash=1.0, tint=(1, 1, 1)):
        """Lay a cut-out down with its base at `at`, pointing `angle` clockwise from up."""
        colour, alpha, normal, base, tip = leaf
        v = tip - base
        k = length / np.hypot(*v)
        own = np.arctan2(v[0], -v[1])
        rot = lambda t: np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
        m = rot(angle) @ np.diag([k * squash, k]) @ rot(-own)
        m = np.column_stack([m, np.asarray(at, float) - m @ base])
        corners = np.array([[0, 0], [alpha.shape[1], 0], [0, alpha.shape[0]], alpha.shape[::-1]])
        q = corners @ m[:, :2].T + m[:, 2]
        x0, y0 = np.clip(np.floor(q.min(0)).astype(int), 0, (self.w, self.h))
        x1, y1 = np.clip(np.ceil(q.max(0)).astype(int) + 1, 0, (self.w, self.h))
        if x1 <= x0 or y1 <= y0:
            return
        m[:, 2] -= (x0, y0)
        size = (int(x1 - x0), int(y1 - y0))
        shrink = max(1, int(0.6 / k))  # filter before a strong reduction
        if shrink > 1:
            blur = lambda i: cv2.blur(i, (shrink, shrink))
            colour, alpha, normal = blur(colour), blur(alpha), blur(normal)
        warp = lambda i: cv2.warpAffine(i, m.astype(np.float32), size, flags=cv2.INTER_LINEAR)
        c, a, n = warp(colour), warp(alpha), warp(normal)
        turn = angle - own
        nx = n[..., 0] * np.cos(turn) + n[..., 1] * np.sin(turn)
        ny = -n[..., 0] * np.sin(turn) + n[..., 1] * np.cos(turn)
        n = np.dstack([nx, ny, n[..., 2]]).astype(np.float32)
        self.blend(np.s_[y0:y1, x0:x1], c * np.float32(tint) * shade, a, n)

    def blend(self, box, colour, alpha, normal):
        a = alpha[..., None]
        self.colour[box] = colour * a + self.colour[box] * (1 - a)
        self.normal[box] = normal * a + self.normal[box] * (1 - a)
        self.alpha[box] = alpha + self.alpha[box] * (1 - alpha)

    def blob(self, centre, rx, ry, angle, colour, shade=1.0, dome=0.8, edge=0.75):
        """A shaded ellipse (grain, petal, apple): darker at the rim, rounded in the normal map."""
        r = int(max(rx, ry)) + 3
        cx, cy = centre
        x0, y0, x1, y1 = max(int(cx) - r, 0), max(int(cy) - r, 0), min(int(cx) + r, self.w), min(int(cy) + r, self.h)
        if x1 <= x0 or y1 <= y0:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        ca, sa = np.cos(angle), np.sin(angle)
        u = ((xx - cx) * ca + (yy - cy) * sa) / rx
        v = (-(xx - cx) * sa + (yy - cy) * ca) / ry
        d = u * u + v * v
        a = np.clip((1 - np.sqrt(d)) * min(rx, ry) + 0.5, 0, 1).astype(np.float32)
        col = np.float32(colour) * (shade * (1 - (1 - edge) * np.clip(d, 0, 1)))[..., None]
        nx = (u * ca - v * sa) * dome
        ny = -(u * sa + v * ca) * dome
        n = np.dstack([nx, ny, np.sqrt(np.clip(1 - nx ** 2 - ny ** 2, 0.15, 1))]).astype(np.float32)
        self.blend(np.s_[y0:y1, x0:x1], col.astype(np.float32), a, n)

    def line(self, pts, w0, w1, colour):
        self.stick([np.asarray(p, float) for p in pts], w0, w1, colour)


def bezier(p0, p1, p2, n=8):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * np.asarray(p0, float) + 2 * (1 - t) * t * np.asarray(p1, float) + t ** 2 * np.asarray(p2, float)


def at_curve(pts, t):
    f = t * (len(pts) - 1)
    i = min(int(f), len(pts) - 2)
    d = pts[i + 1] - pts[i]
    return pts[i] + d * (f - i), np.arctan2(d[0], -d[1])


def vec(a, r):
    return r * np.array([np.sin(a), -np.cos(a)])


def spray(c, leaves, length, twigs=7, per_twig=9, reach=0.42, squash=1.0, open_=1.05, fruit=None, stalk=0.25):
    """A leafy branch end: stem from the bottom centre, side twigs left and right, leaves on them."""
    rng, w, h = c.rng, c.width, c.h
    mid = c.w / 2
    stem = bezier((mid, h - 4), (mid + rng.uniform(-0.08, 0.08) * w, h * 0.6), (mid + rng.uniform(-0.1, 0.1) * w, h * 0.17))
    branches = [(stem, 1.0)]
    for i in range(twigs):
        t = 0.1 + 0.82 * (i + rng.uniform(0.2, 0.8)) / twigs
        p, head = at_curve(stem, t)
        side = -1 if i % 2 else 1
        a = head + side * open_ * rng.uniform(0.75, 1.2)
        ln = w * reach * np.interp(t, [0, 0.4, 1], [0.8, 1.0, 0.55]) * rng.uniform(0.75, 1.15)
        tw = bezier(p, p + vec(a, ln * 0.55), p + vec(a - side * 0.25, ln), 6)
        branches.append((tw, 0.6 + 0.3 * t))
    items = []
    for n, (tw, level) in enumerate(branches):
        count = per_twig if n else per_twig + 2
        for k in range(count):
            t = (k + rng.uniform(0.3, 0.9)) / count
            t = 0.2 + 0.8 * t if n else 0.35 + 0.65 * t
            p, head = at_curve(tw, min(t, 1.0))
            side = -1 if k % 2 else 1
            a = head + side * rng.uniform(0.45, 1.25)
            if k == count - 1:
                a = head + rng.uniform(-0.3, 0.3)
            depth = rng.random()
            items.append((depth, p, a, length * rng.uniform(0.75, 1.15), (0.55 + 0.5 * depth) * (0.72 + 0.32 * t * level + 0.1)))
    items.sort(key=lambda i: i[0])
    half = len(items) // 3

    def lay(chunk):
        for depth, p, a, ln, shade in chunk:
            leaf = leaves[rng.integers(len(leaves))]
            yellow = rng.uniform(0, 1) ** 2
            tint = (1 + 0.3 * yellow, 1 + 0.1 * yellow, 1 - 0.2 * yellow)
            petiole = p + vec(a, ln * stalk)
            c.line([p, petiole], 3, 2, np.float32(WOOD) * 2)
            c.leaf(leaf, petiole, a + rng.uniform(-0.25, 0.25), ln, shade, squash * rng.uniform(0.7, 1.05), tint)

    lay(items[:half])
    for tw, _ in branches:
        c.line(tw, w * 0.016, w * 0.006, WOOD)
    lay(items[half:])
    if fruit:
        for _ in range(fruit):
            p, _ = at_curve(branches[rng.integers(1, len(branches))][0], rng.uniform(0.2, 0.8))
            r = h * 0.042 * rng.uniform(0.85, 1.15)
            p = p + (0, r)
            red = np.float32((0.32, 0.028, 0.012)) * rng.uniform(0.8, 1.2)
            c.blob(p, r, r * 0.93, 0, red, dome=0.9, edge=0.45)
            if rng.random() < 0.6:  # a paler cheek
                c.blob(p + (r * rng.uniform(-0.3, 0.3), r * 0.15), r * 0.6, r * 0.7, 0.4, red * (1.15, 4.0, 1.6),
                       dome=0.3, edge=0.6)
            c.line([p - (0, r * 1.5), p - (0, r * 0.7)], 4, 3, WOOD)


def willow(c, leaves):
    rng, w, h = c.rng, c.width, c.h
    mid = c.w / 2
    for i in range(7):
        x = mid + (i - 3) * w * 0.105 + rng.uniform(-0.04, 0.04) * w
        top = h * rng.uniform(0.04, 0.42) if i != 3 else h * 0.03
        foot = (mid + (i - 3) * w * 0.07, h - 4 - abs(i - 3) * h * rng.uniform(0.0, 0.05))
        strand = bezier(foot, (x, h * 0.84), (x + rng.uniform(-0.07, 0.07) * w, top), 14)
        shade = rng.uniform(0.65, 1.1)
        items = 30
        for k in range(items):
            t = 0.08 + 0.92 * (k + rng.random()) / items
            p, head = at_curve(strand, min(t, 1.0))
            a = head + (-1 if k % 2 else 1) * rng.uniform(0.15, 0.6)
            c.leaf(leaves[rng.integers(len(leaves))], p, a, h * rng.uniform(0.08, 0.12),
                   shade * rng.uniform(0.75, 1.15) * (0.7 + 0.35 * t), 0.72)
        c.line(strand, 3, 2, (0.075, 0.095, 0.025))


def grass_blade(c, blade_set, foot, angle, length, width=1.0, shade=1.0, tint=(1, 1, 1)):
    b = blade_set[c.rng.integers(len(blade_set))]
    long = np.hypot(*(b[4] - b[3]))
    thick = b[1].sum() / long  # mean width of the scanned blade
    c.leaf(b, foot, angle, length, shade, width / (thick * length / long), tint)


def tuft(c, blade_set, n, height, spread, tint=(1, 1, 1), width=1.0, shade=1.0):
    rng = c.rng
    mid = c.w / 2
    for i in range(n):
        u = rng.uniform(-1, 1)
        foot = (mid + u * c.width * spread * 0.45, c.h - 4)
        ln = height * rng.uniform(0.45, 1.0) * (1 - 0.25 * abs(u))
        grass_blade(c, blade_set, foot, u * 0.35 + rng.uniform(-0.18, 0.18), ln, width,
                    shade * rng.uniform(0.65, 1.15), tint)


def ear(c, at, angle, length, shade, colour=(0.34, 0.195, 0.05)):
    """A wheat ear: two rows of fat grains with long awns."""
    rng = c.rng
    grains = 8
    for i in range(grains):
        t = i / grains
        p = np.asarray(at) + vec(angle, length * t)
        for side in (-1, 1):
            a = angle + side * 0.42
            q = p + vec(angle + side * np.pi / 2, length * 0.055 * (1 - 0.4 * t)) + vec(angle, length * (0.06 if side > 0 else 0))
            tip = q + vec(angle + side * 0.2 + rng.uniform(-0.08, 0.08), length * rng.uniform(0.45, 0.75))
            c.line([q, tip], 2, 1, np.float32(colour) * shade * 0.95)
            c.blob(q, length * 0.052 * (1 - 0.3 * t), length * 0.11 * (1 - 0.3 * t), a, colour,
                   shade * rng.uniform(0.8, 1.2), edge=0.55)


def wheat(c, blade_set):
    rng, w, h = c.rng, c.width, c.h
    mid = c.w / 2
    straw = (0.29, 0.18, 0.055)
    tuft(c, blade_set, 16, h * 0.62, 0.8, (2.1, 1.25, 0.9), 9)
    n = 15
    for i in np.argsort(rng.random(n)):
        x = mid + ((i + rng.uniform(0.2, 0.8)) / n - 0.5) * w * 0.86
        top = h * rng.uniform(0.1, 0.34)
        foot = (mid + (x - mid) * 0.55 + rng.uniform(-10, 10), h - 4)
        stalk = bezier(foot, (x, h * 0.6), (x + rng.uniform(-0.04, 0.04) * w, top + h * 0.1), 10)
        shade = rng.uniform(0.7, 1.15)
        c.line(stalk, 9, 7, np.float32(straw) * shade)
        p, head = at_curve(stalk, 1.0)
        ear(c, p, head + rng.uniform(-0.25, 0.25), h * rng.uniform(0.085, 0.115), shade)
    tuft(c, blade_set, 7, h * 0.45, 0.85, (2.2, 1.3, 0.9), 9, 0.8)


def wheat_top(c):
    """Ears seen from above, lying all ways."""
    rng = c.rng
    mid = np.array([c.w / 2, c.h / 2])
    for i in range(46):
        r = np.sqrt(rng.random()) * c.width * 0.4
        p = mid + vec(rng.uniform(0, 6.3), r)
        a = rng.uniform(0, 6.3)
        shade = 0.6 + 0.6 * i / 46
        c.line([p - vec(a, c.h * 0.14), p], 6, 5, np.float32((0.28, 0.17, 0.05)) * shade)
        ear(c, p - vec(a, c.h * 0.02), a, c.h * 0.15, shade)


def flower_tuft(c, blade_set, heads, n, height=0.92, leaves=None):
    """Grass and leaves below, flower heads on thin stalks above. `heads(c, p, r)` draws one."""
    rng, w, h = c.rng, c.width, c.h
    mid = c.w / 2
    tuft(c, blade_set, 46, h * 0.78, 0.85, (0.85, 0.95, 0.8), width=8, shade=0.9)
    if leaves:
        for i in range(14):
            u = rng.uniform(-1, 1)
            c.leaf(leaves[rng.integers(len(leaves))], (mid + u * w * 0.12, h - 4), u * 1.1 + rng.uniform(-0.3, 0.3),
                   h * rng.uniform(0.18, 0.33), rng.uniform(0.6, 1.0))
    order = np.argsort(rng.random(n))
    for i in order:
        x = mid + ((i + rng.uniform(0.1, 0.9)) / n - 0.5) * w * 0.82
        y = h * (1 - height * rng.uniform(0.5, 1.0)) + h * 0.05
        stalk = bezier((mid + (x - mid) * 0.35, h - 4), (x + rng.uniform(-0.1, 0.1) * w, (h + y) / 2), (x, y), 10)
        c.line(stalk, 6, 4, (0.075, 0.125, 0.03))
        heads(c, np.array([x, y]), rng.uniform(0.85, 1.15))
    tuft(c, blade_set, 18, h * 0.45, 0.9, (0.8, 0.95, 0.75), width=8, shade=0.85)


def petals(c, p, n, r, width, colour, tilt, angle0, length=0.55, edge=0.8, centre=0.3):
    """A flower seen at a slant: petals round a centre, squashed by tilt."""
    for k in range(n):
        a = angle0 + k * 2 * np.pi / n + c.rng.normal(0, 0.06)
        d = np.array([np.cos(a), np.sin(a) * tilt])
        q = p + d * r * (1 - length / 2 - centre * 0.2)
        ang = np.arctan2(d[1], d[0])
        c.blob(q, r * length * np.hypot(*d) * 1.05 + 1, r * width, ang, colour,
               c.rng.uniform(0.85, 1.1) * (1.0 if d[1] > 0 else 0.85), dome=0.4, edge=edge)


def daisy(c, p, s):
    r, tilt = c.h * 0.066 * s, c.rng.uniform(0.45, 0.85)
    petals(c, p, 17, r, 0.11, (0.72, 0.72, 0.66), tilt, c.rng.uniform(0, 1), 0.62)
    c.blob(p, r * 0.34, r * 0.34 * max(tilt, 0.6), 0, (0.62, 0.34, 0.01), dome=0.9, edge=0.6)


def buttercup(c, p, s):
    r, tilt = c.h * 0.038 * s, c.rng.uniform(0.55, 0.85)
    petals(c, p, 5, r, 0.45, (0.75, 0.5, 0.006), tilt, c.rng.uniform(0, 6), 0.75, 0.7, 0.1)
    c.blob(p, r * 0.3, r * 0.22, 0, (0.45, 0.28, 0.004), dome=0.8)


def poppy(c, p, s):
    r, tilt = c.h * 0.07 * s, c.rng.uniform(0.55, 0.8)
    red = (0.42, 0.018, 0.008)
    petals(c, p, 5, r, 0.55, red, tilt, c.rng.uniform(0, 6), 0.8, 0.55, 0.1)
    c.blob(p, r * 0.24, r * 0.2, 0, (0.012, 0.014, 0.01), dome=0.8)


def cornflower(c, p, s):
    r, tilt = c.h * 0.048 * s, c.rng.uniform(0.6, 0.9)
    c.blob(p + (0, r * 0.45), r * 0.3, r * 0.5, 0, (0.05, 0.085, 0.04))
    for ring, col in ((1.0, (0.022, 0.08, 0.5)), (0.66, (0.035, 0.05, 0.38))):
        petals(c, p, 11, r * ring, 0.13, col, tilt, c.rng.uniform(0, 6), 0.7, 0.75, 0.1)
    c.blob(p, r * 0.25, r * 0.2, 0, (0.07, 0.015, 0.15))


def cabbage(c):
    """One broad cupped leaf with pale ribs, seen face on."""
    rng, h = c.rng, c.h
    mid = c.w / 2
    green = np.float32((0.072, 0.142, 0.086))
    leaf = leafset('hazel', green)[0]
    c.leaf(leaf, (mid, h - 14), 0, h * 0.94, 1.0, 1.3)
    rib = np.float32((0.17, 0.25, 0.135))
    spine_ = bezier((mid, h - 6), (mid + 8, h * 0.55), (mid - 4, h * 0.14), 10)
    for k in range(9):
        t = 0.1 + 0.75 * (k // 2) / 5 + (k % 2) * 0.06
        p, _ = at_curve(spine_, t)
        side = -1 if k % 2 else 1
        q = p + (side * c.width * 0.36 * (1 - t * 0.6), -h * 0.17 * rng.uniform(0.7, 1.2))
        c.line(bezier(p, p + (side * c.width * 0.16, -h * 0.03), q, 6), 8 * (1 - t) + 3, 2, rib * 0.85)
    c.line(spine_, 30, 4, rib)


# ---------------------------------------------------------------- finishing

def finish(c, atlas_col, atlas_nor, bottom=True):
    """Shrink the canvas into its cell, stem at the bottom centre, pad colour past the cut-out."""
    cx, cy, cw, ch, metres = CARDS[c.name]
    rows, cols = np.nonzero(c.alpha > 0.3)
    half = max(c.w / 2 - cols.min(), cols.max() - c.w / 2) + 2
    fit = min(1.0, (c.width / 2 - 6 * SS) / half, (c.h - 8 * SS) / (c.h - rows.min()))
    m = np.float32([[fit, 0, c.width / 2 - fit * c.w / 2], [0, fit, (c.h - 4) * (1 - fit)]])
    warp = lambda i: cv2.warpAffine(i, m, (c.width, c.h), flags=cv2.INTER_LINEAR)
    alpha, colour, normal = warp(c.alpha), warp(c.colour), warp(c.normal)
    small = lambda a: cv2.resize(a, (cw, ch), interpolation=cv2.INTER_AREA)
    cov = small(alpha)
    colour = small(colour) / np.maximum(cov[..., None], 1e-4)
    n = small(normal) / np.maximum(cov[..., None], 1e-4)
    n = n * (0.6, 0.6, 0.4) + (0, 0, 0.6)
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
    a = np.clip(cov * 1.25, 0, 1)
    solid = a > 0.15
    colour = np.clip(pad(colour, solid), 0, 0.8)
    atlas_col[cy:cy + ch, cx:cx + cw, :3] = to_srgb(colour)
    atlas_col[cy:cy + ch, cx:cx + cw, 3] = (a * 255 + 0.5).astype(np.uint8)
    atlas_nor[cy:cy + ch, cx:cx + cw] = ((pad(n, solid) * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)
    rows, cols = np.nonzero(a > 0.4)
    used = min(max(cw / 2 - cols.min(), cols.max() + 1 - cw / 2) + 3, cw / 2)
    top = max(rows.min() - 3, 0)
    hull = cv2.convexHull(np.stack([cols, rows], 1).astype(np.int32))
    per_px = metres / (ch - top)
    mean = colour[a > 0.5].mean(0)
    print(f'{c.name}: {2 * used * per_px:.2f} x {metres} m, {len(rows) / cv2.contourArea(hull):.0%} covered, '
          f'albedo {mean.round(3)}')
    return {'uv': [(cx + cw / 2 - used) / ATLAS, (cy + top) / ATLAS, (cx + cw / 2 + used) / ATLAS, (cy + ch - 2) / ATLAS],
            'size': [2 * used * per_px, metres], 'colour': mean.tolist()}


def make_cards(col, nor):
    linden = leafset('linden', (0.064, 0.122, 0.026)) + leafset('linden2', (0.055, 0.108, 0.027))[:3]
    oak = leafset('oak', (0.052, 0.095, 0.022))
    birch = leafset('birch', (0.095, 0.16, 0.038))
    apple = leafset('apple', (0.062, 0.108, 0.04))
    haw = leafset('oak', (0.042, 0.078, 0.022))
    wil = leafset('willow', (0.095, 0.148, 0.055))
    hazel = leafset('hazel', (0.05, 0.096, 0.022))
    nettle = leafset('nettle', (0.04, 0.082, 0.022))
    herb = leafset('apple', (0.07, 0.125, 0.065)) + leafset('nettle', (0.058, 0.12, 0.032))
    grass = blades()
    dandy_colour, dandy_alpha, dandy_normal = plant_texture('dandelion_01')

    out = {}

    def card(name, seed, fill):
        c = Card(name, seed)
        fill(c)
        out[name] = finish(c, col, nor)

    h = lambda name: CARDS[name][3] * SS
    for i, n in enumerate(('linden_a', 'linden_b')):
        card(n, 1 + i, lambda c: spray(c, linden, h(n) * 0.115, 7, 9, 0.42, 1.1))
    for i, n in enumerate(('oak_a', 'oak_b')):
        card(n, 11 + i, lambda c: spray(c, oak, h(n) * 0.135, 7, 9, 0.4, 1.0, stalk=0.08))
    for i, n in enumerate(('birch_a', 'birch_b')):
        card(n, 21 + i, lambda c: spray(c, birch, h(n) * 0.068, 9, 11, 0.5, 1.05, 0.75, stalk=0.4))
    card('apple_a', 31, lambda c: spray(c, apple, h('apple_a') * 0.12, 7, 9, 0.45, 1.05))
    card('apple_b', 32, lambda c: spray(c, apple, h('apple_b') * 0.115, 7, 9, 0.45, 1.05, fruit=3))
    card('hawthorn', 41, lambda c: spray(c, haw, h('hawthorn') * 0.085, 11, 12, 0.46, 1.1, 1.2, stalk=0.1))
    card('hazel', 42, lambda c: spray(c, hazel, h('hazel') * 0.125, 7, 9, 0.46, 1.15))
    for i, n in enumerate(('willow_a', 'willow_b')):
        card(n, 51 + i, lambda c: willow(c, wil))

    def reed(c):
        tuft(c, grass, 34, c.h * 0.97, 0.75, (1.05, 0.95, 0.85), 11)
        for i in range(4):
            x = c.w / 2 + c.rng.uniform(-0.3, 0.3) * c.width
            top = c.h * c.rng.uniform(0.08, 0.3)
            c.line(bezier((c.w / 2 + (x - c.w / 2) * 0.4, c.h - 4), (x, c.h * 0.6), (x, top), 10), 8, 4, (0.13, 0.14, 0.05))
            c.blob((x, top + c.h * 0.085), 13, c.h * 0.055, 0, (0.07, 0.03, 0.012), edge=0.45)
        tuft(c, grass, 12, c.h * 0.6, 0.85, (0.9, 0.95, 0.8), 10, 0.8)

    def meadow(c):
        rng = c.rng
        tuft(c, grass, 90, c.h * 0.8, 0.65, (0.8, 0.9, 0.75), width=8)
        for i in range(16):
            u = rng.uniform(-1, 1)
            foot = np.array([c.w / 2 + u * c.width * 0.1, c.h - 4])
            top = np.array([c.w / 2 + u * c.width * 0.42, c.h * rng.uniform(0.04, 0.36)])
            stalk = bezier(foot, ((foot[0] + top[0]) / 2 - u * 20, c.h * 0.5), top, 10)
            colour = np.float32((0.2, 0.15, 0.055)) * rng.uniform(0.7, 1.2)
            c.line(stalk, 4, 2, colour * 0.8)
            for k in range(14):
                p, head = at_curve(stalk, 0.8 + 0.2 * k / 14)
                q = p + (rng.uniform(-13, 13), rng.uniform(-5, 9))
                c.blob(q, 3.6, 10, head * 0.6 + rng.uniform(-0.4, 0.4), colour, rng.uniform(0.8, 1.3))
        tuft(c, grass, 28, c.h * 0.45, 0.8, (0.75, 0.9, 0.7), width=8, shade=0.8)

    card('reed', 61, reed)
    card('meadow', 62, meadow)
    card('wheat_a', 71, lambda c: wheat(c, grass))
    card('wheat_b', 72, lambda c: wheat(c, grass))
    card('wheat_top', 73, wheat_top)
    dandy = leaf_cuts(dandy_colour, dandy_alpha, dandy_normal)
    card('daisy', 81, lambda c: flower_tuft(c, grass, daisy, 5, leaves=dandy))
    card('buttercup', 82, lambda c: flower_tuft(c, grass, buttercup, 7, leaves=dandy))
    card('poppy', 83, lambda c: flower_tuft(c, grass, poppy, 4, leaves=dandy))
    card('cornflower', 84, lambda c: flower_tuft(c, grass, cornflower, 6))
    card('cabbage', 91, cabbage)

    def nettles(c):
        rng = c.rng
        for i in range(7):
            x = c.w / 2 + (i - 3) * c.width * 0.11 + rng.uniform(-30, 30)
            top = c.h * rng.uniform(0.07, 0.5)
            stem = bezier((c.w / 2 + (x - c.w / 2) * 0.5, c.h - 4), (x, c.h * 0.6), (x, top), 10)
            c.line(stem, 7, 3, (0.07, 0.1, 0.03))
            for k in range(9):
                t = min(0.2 + 0.8 * (k + rng.uniform(-0.4, 0.4)) / 8, 1.0)
                p, head = at_curve(stem, t)
                for side in (-1, 1):
                    c.leaf(nettle[rng.integers(len(nettle))], p, head + side * (rng.uniform(1.0, 1.7) if k < 8 else 0.4),
                           c.h * 0.15 * (1.15 - 0.55 * t) * rng.uniform(0.85, 1.15), 0.6 + 0.6 * t)

    def herbs(c):
        rng = c.rng
        for i in range(48):
            u = rng.uniform(-1, 1)
            foot = (c.w / 2 + u * c.width * 0.3, c.h - 6 - rng.random() * c.h * 0.4 * (1 - abs(u)))
            c.line([(c.w / 2 + u * c.width * 0.2, c.h - 4), foot], 4, 3, (0.07, 0.12, 0.03))
            c.leaf(herb[rng.integers(len(herb))], foot, u * 0.9 + rng.uniform(-0.5, 0.5),
                   c.h * rng.uniform(0.28, 0.45), 0.45 + 0.75 * i / 48)

    card('nettle', 92, nettles)
    card('herbs', 93, herbs)
    return out


def leaf_cuts(colour, alpha, normal):
    """The dandelion leaves that stand upright at the left of their sheet."""
    box = np.s_[110:850, 0:190]
    colour, alpha, normal = colour[box], alpha[box], normal[box]
    blobs, _ = ndimage.label(alpha > 0.5)
    out = []
    for i, (ys, xs) in enumerate(ndimage.find_objects(blobs)):
        h, w = ys.stop - ys.start, xs.stop - xs.start
        if h >= 250:
            a = np.where(blobs[ys, xs] == i + 1, alpha[ys, xs], 0)
            out.append(piece(colour[ys, xs], a, normal[ys, xs], (w / 2, h), (w / 2, 0), (0.075, 0.14, 0.03)))
    return out


# ---------------------------------------------------------------- bark

def bark_oak():
    d = f'{CACHE}/tree_bark_03'
    lin = to_linear(rgb(f'{d}/Diffuse.jpg'))
    broad = ndimage.gaussian_filter(lin @ (0.2126, 0.7152, 0.0722), 110, mode='wrap')
    lin *= ((broad.mean() / broad) ** 0.8)[..., None]
    grey = (lin @ (0.2126, 0.7152, 0.0722))[..., None]
    lin = lin * 0.55 + grey * 0.45 * np.array([1.08, 0.98, 0.86])
    lin *= 0.09 / grey.mean()
    Image.fromarray(to_srgb(lin)).save(f'{ART}/bark_oak_albedo.jpg', quality=92)
    Image.open(f'{d}/nor_gl.jpg').convert('RGB').save(f'{ART}/bark_oak_normal.jpg', quality=92)


def noise(rng, size, sx, sy):
    """Tiling value noise stretched to cells of sx by sy pixels, 0..1."""
    small = rng.random((size // sy, size // sx)).astype(np.float32)
    big = cv2.resize(np.tile(small, (3, 3)), (size * 3, size * 3), interpolation=cv2.INTER_CUBIC)
    return np.clip(big[size:2 * size, size:2 * size], 0, 1)


def bark_birch():
    """White papery bark: thin dark lenticels across, a few black rough scars, grey weathering."""
    rng = np.random.default_rng(5)
    S = 1024
    base = np.ones((S, S, 3), np.float32) * (0.46, 0.45, 0.41)
    broad = noise(rng, S, 128, 64)[..., None]
    base *= 0.72 + 0.5 * broad
    base = base * (1 - 0.25 * noise(rng, S, 256, 8)[..., None]) * (0.9 + 0.2 * noise(rng, S, 8, 4)[..., None])
    peel = np.clip((noise(rng, S, 64, 32) - 0.62) * 4, 0, 1)[..., None]
    base = base * (1 - peel) + np.float32((0.36, 0.28, 0.2)) * peel
    height = noise(rng, S, 32, 8) * 0.25

    def dash(x, y, rx, ry, dark, depth):
        for ox in (-S, 0, S):
            for oy in (-S, 0, S):
                cx, cy = x + ox, y + oy
                if -rx < cx < S + rx and -ry * 2 < cy < S + ry * 2:
                    x0, x1 = max(int(cx - rx), 0), min(int(cx + rx) + 1, S)
                    y0, y1 = max(int(cy - ry * 2), 0), min(int(cy + ry * 2) + 1, S)
                    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
                    wob = (noise_w[y0:y1, x0:x1] - 0.5) * ry * 2.2
                    d = ((xx - cx) / rx) ** 2 + ((yy - cy + wob) / ry) ** 2
                    a = np.clip((1 - d) * 2.5, 0, 1)[..., None]
                    base[y0:y1, x0:x1] = base[y0:y1, x0:x1] * (1 - a) + np.float32(dark) * a
                    height[y0:y1, x0:x1] += depth * a[..., 0]

    noise_w = noise(rng, S, 16, 16)
    for _ in range(520):
        dash(rng.random() * S, rng.random() * S, rng.uniform(5, 45), rng.uniform(1.2, 4), (0.07, 0.058, 0.045), -0.35)
    for _ in range(11):
        x, y = rng.random() * S, rng.random() * S
        for k in range(26):
            dash(x + rng.normal(0, 30), y + rng.normal(0, 14) + abs(rng.normal(0, 16)), rng.uniform(10, 40),
                 rng.uniform(3, 12), np.float32((0.022, 0.02, 0.017)) * rng.uniform(0.7, 2.2), rng.uniform(-0.5, 0.7))
    base *= (0.85 + 0.3 * noise(rng, S, 4, 4))[..., None]
    Image.fromarray(to_srgb(base)).save(f'{ART}/bark_birch_albedo.jpg', quality=92)
    height = ndimage.gaussian_filter(height, 1.2, mode='wrap')
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 2.5
    gy = (np.roll(height, 1, 0) - np.roll(height, -1, 0)) * 2.5  # up the image
    n = np.dstack([-gx, -gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    Image.fromarray(((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)).save(f'{ART}/bark_birch_normal.jpg', quality=92)


def patch(name, atlas_col, atlas_nor):
    x, y, w, h = PATCHES[name]
    if name == 'apple_patch':
        t = np.clip(noise(np.random.default_rng(3), 256, 32, 32)[:h, :w] * 2.0 - 1.3, 0, 1)[..., None]
        atlas_col[y:y + h, x:x + w, :3] = to_srgb(np.float32((0.22, 0.014, 0.008)) * (1 - t) + np.float32((0.22, 0.07, 0.014)) * t)
        atlas_nor[y:y + h, x:x + w] = (128, 128, 255)
    else:
        for atlas, kind in ((atlas_col, 'albedo'), (atlas_nor, 'normal')):
            im = np.asarray(Image.open(f'{ART}/{name[:-6]}_{kind}.jpg').resize((w, h), Image.BOX), np.float32)
            atlas[y:y + h, x:x + w, :3] = (im * 0.45 + im.mean((0, 1)) * 0.55 + 0.5).astype(np.uint8)
    atlas_col[y:y + h, x:x + w, 3] = 255
    m = min(w, h) // 5
    return {'uv': [(x + m) / ATLAS, (y + m) / ATLAS, (x + w - m) / ATLAS, (y + h - m) / ATLAS]}


def main():
    download()
    os.makedirs(ART, exist_ok=True)
    bark_oak()
    bark_birch()
    col = np.zeros((ATLAS, ATLAS, 4), np.uint8)
    nor = np.full((ATLAS, ATLAS, 3), 128, np.uint8)
    nor[..., 2] = 255
    meta = make_cards(col, nor)
    meta.update({n: patch(n, col, nor) for n in PATCHES})
    Image.fromarray(col).save(f'{ART}/leaves_albedo.png')
    Image.fromarray(nor).save(f'{ART}/leaves_normal.jpg', quality=92)
    json.dump(meta, open(f'{SRC}/green_cards.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
