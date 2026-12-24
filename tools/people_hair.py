"""Alpha-card hair: a painted atlas of locks, and little cards rooted over a painted shell.
Cards keep their own UVs (nothing is baked for them) and take the skull's normals, so that a head of hair is lit
as one rounded thing and not as a heap of flat leaves."""
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt
import people_geo as G
from people_wear import Part

norm, sstep = G.norm, G.sstep
COLS = 8
THICK, MID, WISP, BROW, ARM = (0, 1), (2, 3), (4, 5), (6,), (7,)


def atlas(path, dark, light, grey=(0.45, 0.40, 0.34), greyness=0.03, seed=5, strips=None):
    """Eight upright strips of hair, roots at the bottom: two thick locks, two middling, two wispy, one for the
    brows and one of sparse arm hair."""
    S, W, H = 2, 128, 512
    rng = np.random.default_rng(seed)
    img = Image.new("RGBA", (W * COLS * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    kinds = strips or [(70, 4.2, 0.35, 1.0), (64, 4.2, 0.35, 1.0), (44, 4.0, 0.35, 1.0), (40, 4.0, 0.35, 1.0),
                       (24, 3.6, 0.35, 1.0), (18, 3.6, 0.3, 1.0), (45, 4.4, 0.45, 1.0), (12, 3.0, 0.45, 1.0)]
    for k, (count, width, lo, hi) in enumerate(kinds):
        x0 = k * W
        clumps = rng.uniform(0.08, 0.92, 7)
        for i in range(count):
            root = rng.uniform(0.08, 0.92)
            length = rng.uniform(lo, hi) * (1 - 0.45 * abs(root - 0.5) ** 1.3)
            tip = 0.45 * clumps[int(root * 6.99)] + 0.55 * root + rng.normal(0, 0.07)
            bend = rng.normal(0, 0.09)
            c = np.array(dark) + (np.array(light) - np.array(dark)) * rng.beta(1.2, 1.6)
            if rng.random() < greyness:
                c = np.array(grey)
            y0 = rng.uniform(0.0, 0.06)
            pts = []
            for t in np.linspace(0, 1, 9):
                x = root + (tip - root) * t + bend * np.sin(np.pi * t)
                pts.append(((x0 + np.clip(x, 0.03, 0.97) * W) * S, (H - (y0 + (0.985 - y0) * length * t) * H) * S))
            for s in range(8):
                t = (s + 0.5) / 8
                shade = 0.65 + 0.7 * t
                col = tuple(int(v) for v in np.clip(c * shade * 255, 0, 255)) + (255,)
                wd = max(1, int(round(width * (1 - 0.75 * t ** 1.6) * S)))
                d.line([pts[s], pts[s + 1]], fill=col, width=wd)
    a = np.asarray(img.resize((W * COLS, H), Image.LANCZOS), np.float32) / 255
    rgb, al = a[..., :3], a[..., 3]
    ix = distance_transform_edt(al < 0.5, return_distances=False, return_indices=True)
    rgb = rgb[ix[0], ix[1]]                               # no pale or black fringes round the strands
    al = np.clip(al * 1.25, 0, 1)
    out = np.dstack([rgb, al])
    Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(path)


def scatter(V, F, spacing, weight=None, seed=1, limit=4000):
    """Points spread evenly over a surface (at least `spacing` apart), where weight(points) allows."""
    V = np.asarray(V, float)
    T = G.tris_of(F)
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    fn = np.cross(b - a, c - a)
    area = np.linalg.norm(fn, axis=1) / 2
    rng = np.random.default_rng(seed)
    n = int(area.sum() / spacing ** 2 * 12) + 200
    t = rng.choice(len(T), n, p=area / area.sum())
    r1, r2 = np.sqrt(rng.random(n)), rng.random(n)
    P = a[t] * (1 - r1)[:, None] + b[t] * (r1 * (1 - r2))[:, None] + c[t] * (r1 * r2)[:, None]
    if weight is not None:
        keep = rng.random(n) < weight(P)
        P = P[keep]
    grid, out = {}, []
    for p in P:
        k = tuple((p // spacing).astype(int))
        near = False
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for q in grid.get((k[0] + dx, k[1] + dy, k[2] + dz), ()):
                        if ((p - q) ** 2).sum() < spacing ** 2:
                            near = True
                            break
        if not near:
            grid.setdefault(k, []).append(p)
            out.append(p)
            if len(out) >= limit:
                break
    return np.array(out).reshape(-1, 3)


class Cards:
    """Collects cards and makes one part of them."""

    def __init__(self, p, seed=3):
        self.p = p
        self.V, self.F, self.UV, self.N, self.AO = [], [], [], [], []
        self.rng = np.random.default_rng(seed)

    def grow(self, roots, tree, flow, length, width, strips, lift=0.3, segs=2, jitter=0.25, root_ao=0.62, sink=0.0012, free=False):
        """One card from each root, lying along `flow(point)` over the surface in `tree`.
        length, width, lift may be numbers or functions of the root."""
        rng = self.rng
        for r in roots:
            val = lambda f: f(r) if callable(f) else f
            hit, n, _, _ = tree.find_nearest(Vector(r))
            n = np.array(n)
            d = np.asarray(flow(r), float)
            d = d - n * np.dot(d, n)
            d = norm(d)
            side = norm(np.cross(d, n))
            d = norm(d + side * rng.normal(0, jitter))
            side = norm(np.cross(d, n))
            L = val(length) * rng.uniform(0.8, 1.2)
            w = val(width) * rng.uniform(0.85, 1.15) / 2
            lf = val(lift) * rng.uniform(0.6, 1.4)
            strip = strips[rng.integers(len(strips))]
            flip = rng.random() < 0.5
            rows, norms = [], []
            for i in range(segs + 1):
                t = i / segs
                q = r + d * L * t
                if free:                              # a long lock hanging clear of the face
                    hn = n
                    q = q + n * (L * lf * np.sin(t * 1.9))
                else:
                    h, hn, _, _ = tree.find_nearest(Vector(q))
                    hn = np.array(hn)
                    q = np.array(h) + hn * (L * lf * np.sin(t * 1.9) - sink * (1 - t))
                rows.append(q)
                norms.append(norm(hn + n))
            o = len(self.V)
            u0, u1 = (strip + 0.04) / COLS, (strip + 0.96) / COLS
            if flip:
                u0, u1 = u1, u0
            for i, (q, m) in enumerate(zip(rows, norms)):
                taper = 1.0 - 0.2 * i / segs
                self.V += [q - side * w * taper, q + side * w * taper]
                self.N += [m, m]
                a = root_ao + (1 - root_ao) * min(1, i / segs * 1.5)
                self.AO += [a, a]
            for i in range(segs):
                self.F.append([o + 2 * i, o + 2 * i + 1, o + 2 * i + 3, o + 2 * i + 2])
                va, vb = 0.005 + 0.99 * i / segs, 0.005 + 0.99 * (i + 1) / segs
                self.UV.append(np.array([(u0, va), (u1, va), (u1, vb), (u0, vb)]))

    def part(self, name, rigid=None):
        V = np.array(self.V)
        p = self.p
        W = p.rigid(len(V), rigid) if rigid else p.weights(V)
        x = Part(name, V, self.F, None, None, W, mat=1)
        x.cards, x.UV, x.N, x.ao = True, self.UV, norm(np.array(self.N)), np.array(self.AO)
        p.parts.append(x)
        return x

    def tris(self):
        return 2 * len(self.F)
