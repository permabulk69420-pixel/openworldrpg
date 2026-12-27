"""Conifer kits (LOD0-2 + collision) and their far-distance pictures, built from the atlas and
bark sets made by tools/cards.py (run that first).
Run: python3 /home/claude/work/hh/bl.py - tools/trees.py [kit ...]
"""
import json, os, sys
import numpy as np
import bpy
from PIL import Image

sys.path.insert(0, 'tools')
from cards import ART, ROOT, SRC, pad, raster

CARDS = json.load(open(f'{SRC}/trees_cards.json'))
UP = np.array([0.0, 1.0, 0.0])
HIGH = 11.0  # what grows above that nobody sees from near by


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def heading(a):
    return np.array([np.cos(a), 0.0, np.sin(a)])


class Mesh:
    def __init__(self):
        self.parts = {}

    def add(self, mat, pos, nrm, uv, colour, tris, way=None):
        """way: how far each corner has gone when the next level takes over."""
        p = self.parts.setdefault(mat, {'pos': [], 'nrm': [], 'uv': [], 'col': [], 'tri': [], 'way': [], 'n': 0})
        for k, v in (('pos', pos), ('nrm', nrm), ('uv', uv), ('col', colour), ('tri', tris + p['n']), ('way', np.zeros_like(pos) if way is None else way)):
            p[k].append(v)
        p['n'] += len(pos)

    def arrays(self):
        return {m: {k: np.concatenate(p[k]) for k in ('pos', 'nrm', 'uv', 'col', 'tri', 'way')} for m, p in self.parts.items()}

    def triangles(self):
        return sum(len(t) for p in self.parts.values() for t in p['tri'])


def grid_tris(rows, cols):
    """Triangles of a (rows+1) x (cols+1) vertex grid."""
    i = np.arange(rows)[:, None] * (cols + 1) + np.arange(cols)[None, :]
    a, b, c, d = i, i + 1, i + cols + 1, i + cols + 2
    return np.concatenate([np.stack([a, c, b], -1).reshape(-1, 3), np.stack([b, c, d], -1).reshape(-1, 3)])


def between(grid, rows, cols, r, c):
    """The points at rows r and columns c of a surface that is flat between its own rows and columns."""
    i = np.clip(np.searchsorted(rows, r, 'right') - 1, 0, len(rows) - 2)
    j = np.clip(np.searchsorted(cols, c, 'right') - 1, 0, len(cols) - 2)
    u = ((r - rows[i]) / (rows[i + 1] - rows[i]))[:, None, None]
    v = ((c - cols[j]) / (cols[j + 1] - cols[j]))[None, :, None]
    at = lambda a, b: grid[np.ix_(a, b)]
    return (at(i, j) * (1 - v) + at(i, j + 1) * v) * (1 - u) + (at(i + 1, j) * (1 - v) + at(i + 1, j + 1) * v) * u


def outlines():
    """How wide the leaves on each card are, at 33 places along it: a card need not be there where its picture is empty."""
    alpha = np.asarray(Image.open(f'{ART}/needles_albedo.png'))[..., 3]
    out = {}
    for name, card in CARDS.items():
        if 'size' not in card:
            continue
        u0, v0, u1, v1 = card['uv']
        a = alpha[int(v0 * alpha.shape[0]):int(v1 * alpha.shape[0]), int(u0 * alpha.shape[1]):int(u1 * alpha.shape[1])] > 90
        a = a.T if name.startswith('comb') else a[::-1]  # along it first, from the stem
        lo, hi = [], []
        for part in np.array_split(a, 33):
            c = np.flatnonzero(part.any(0)) / a.shape[1]
            lo.append(c.min() if len(c) else 0.5)
            hi.append(c.max() if len(c) else 0.5)
        out[name] = np.array(lo), np.array(hi)
    return out


OUTLINE = outlines()


def spine(base, az, elev, length, droop, lift, t):
    """Points and directions along a branch that droops and then lifts at the tip, at fractions t of it."""
    n = 24
    fwd = heading(az)
    k = (np.arange(n) + 0.5) / n
    e = elev - droop * np.minimum(k * 1.6, 1) + lift * k * k
    steps = (fwd[None] * np.cos(e)[:, None] + UP[None] * np.sin(e)[:, None]) * length / n
    pts = np.concatenate([[np.zeros(3)], np.cumsum(steps, 0)]) + base
    t = np.asarray(t, float)
    at = np.stack([np.interp(t, np.linspace(0, 1, n + 1), pts[:, i]) for i in range(3)], -1)
    e = elev - droop * np.minimum(t * 1.6, 1) + lift * t * t
    return at, fwd[None] * np.cos(e)[:, None] + UP[None] * np.sin(e)[:, None]


class Leaf:
    """A picture of a branch on a surface that bends with it. `last` is the coarsest level that still has it."""

    def __init__(self, tree, name, base, az, el, L, droop=0.0, lift=0.0, roll=0.0, width=1.0, fold=0.2, last=0, res=((2, 3), (2, 1), (2, 1)), turn=(0, 0, 0), hangs=0.0, phase=None, inner=False, start=0.0):
        self.inner, self.start = inner, start  # start: how much of the stem at its foot is left away
        self.tree, self.name, self.base, self.az, self.el, self.L = tree, name, np.asarray(base, float), az, el, L
        self.droop, self.lift, self.roll, self.width, self.fold = droop, lift, roll, width, fold
        self.last, self.res, self.turn, self.hangs = last, res, turn, hangs
        self.phase = tree.rng.random() if phase is None else phase

    def grid(self, level):
        """Rows along it, and in each of them the places across it."""
        across, along = self.res[level]
        r, c = np.linspace(self.start, 1, along + 1), np.linspace(0, 1, across + 1)
        if along == 1:
            return r, np.repeat(c[None], 2, 0)
        lo, hi = OUTLINE[self.name]
        at, half = np.linspace(0, 1, len(lo)), 0.5 / along
        out = []
        for q in r:
            near = np.abs(at - q) <= half + 1e-6
            a, b = (0.0 if self.hangs else max(lo[near].min() - 0.01, 0.0)), min(hi[near].max() + 0.01, 1.0)
            out.append([a, (a + b) / 2 if self.hangs else 0.5, b] if across == 2 else [a, b])
        return r, np.array(out)

    def goes(self, level, grow, r, c):
        """Where the next level has the same spots of the picture."""
        rows, cols = self.grid(level)
        pos = self.surface(level, grow, rows, cols)
        k = np.clip(np.searchsorted(rows, r, 'right') - 1, 0, len(rows) - 2)
        u = ((r - rows[k]) / (rows[k + 1] - rows[k]))[:, None, None]
        one = lambda j: np.stack([np.stack([np.interp(c[i], cols[q], pos[q, :, a]) for a in range(3)], -1) for i, q in enumerate(j)])
        return one(k) * (1 - u) + one(k + 1) * u

    def surface(self, level, grow, r, c, whole=False):
        """Its points at r along and c across. With `whole` also what else a corner needs."""
        t = self.tree
        u0, v0, u1, v1 = CARDS[self.name]['uv']
        sw, sl = CARDS[self.name]['size']
        if self.hangs:  # under the branch, its picture lies along it
            pts, dirs = spine(self.base, self.az, self.el, self.L, self.droop, self.lift, 0.12 + 0.86 * r)
            side = np.cross(heading(self.az), UP)
            down = unit(-UP * 1.0 + side * self.roll)
            pos = pts[:, None] + down * (c * self.hangs * grow)[..., None] - UP * 0.02
            face = np.broadcast_to(np.cross(heading(self.az), down), (len(r), 3))
        else:
            L = self.L * grow ** 0.25  # mostly widen: the outline of the crown must not move
            W = self.L * sw / sl * self.width * grow
            fwd = heading(self.az)
            pts, dirs = spine(self.base, self.az, self.el, L, self.droop, self.lift, r)
            side = np.cross(fwd, UP)
            face = unit(np.cross(side, dirs))
            roll = self.roll + self.turn[level]
            s = unit(side * np.cos(roll) + face * np.sin(roll))
            face = unit(np.cross(s, dirs))
            x = c * 2 - 1
            pos = pts[:, None] + s[:, None] * (x * W / 2)[..., None] - face[:, None] * (np.abs(x) * self.fold * W / 2)[..., None]
        pos[..., 1] = np.maximum(pos[..., 1], t.floor)
        if not whole:
            return pos
        ax = t.axis(pos[..., 1])
        rel = pos - ax
        rel[..., 1] = 0
        dist = np.linalg.norm(rel, axis=-1)
        out = unit(unit(rel) * np.clip(dist, 0.05, 1)[..., None] + UP * 0.55)
        fn = np.broadcast_to(face[:, None], pos.shape)
        fn = fn * np.where((fn * out).sum(-1).mean() < 0, -1.0, 1.0)
        nrm = unit(out * 0.75 + fn * 0.35)
        if self.hangs:
            uv = np.stack(np.broadcast_arrays((u0 + (u1 - u0) * r)[:, None], v0 + (v1 - v0) * c), -1)
        else:
            uv = np.stack(np.broadcast_arrays(u0 + (u1 - u0) * c, (v1 + (v0 - v1) * r)[:, None]), -1)
        rc = np.array([t.crown(y) for y in pos[..., 1].ravel()]).reshape(dist.shape)
        ao = 0.34 + 0.66 * np.clip(dist / np.maximum(rc, 0.3), 0, 1) ** 1.4 * (0.75 + 0.25 * (self.phase * 7 % 1))
        if self.hangs:
            ao = ao * (0.72 + 0.2 * c)
        if self.inner:
            ao = ao * 0 + 0.36
        w0 = t.sway(self.base[1])
        colour = np.ones((*c.shape, 4))
        colour[..., 0] = ao
        colour[..., 1] = np.clip(w0 + (1 - w0) * (r[:, None] ** 1.4) * 0.9, 0, 1)
        colour[..., 2] = self.phase
        return pos, nrm, uv, colour

    def stem(self, r):
        return spine(self.base, self.az, self.el, self.L, self.droop, self.lift, r)[0]

    def put(self, mesh, level, grow):
        r, c = self.grid(level)
        pos, nrm, uv, colour = self.surface(level, grow[level], r, c, True)
        way = None
        if level < 2:
            if self.last > level:
                to = self.goes(level + 1, grow[level + 1], r, c)
            else:  # it folds up on to its own stem
                to = np.broadcast_to(self.stem(0.12 + 0.86 * r if self.hangs else r)[:, None], pos.shape)
            way = to - pos
        tris = grid_tris(len(r) - 1, c.shape[1] - 1)
        # wind the triangles so that the front is the side the normals lean to
        a, b, d = (pos.reshape(-1, 3)[tris[:, k]] for k in range(3))
        flip = (np.cross(b - a, d - a) * nrm.reshape(-1, 3)[tris].sum(1)).sum(1) < 0
        tris[flip] = tris[flip][:, ::-1]
        mesh.add('needles', pos.reshape(-1, 3), nrm.reshape(-1, 3), uv.reshape(-1, 2), colour.reshape(-1, 4), tris, None if way is None else way.reshape(-1, 3))


class Wood:
    """A trunk or a limb: rings round a path. sides and every: how many corners and which rings each level has."""

    def __init__(self, tree, path, radii, sides=(5, 3, 3), every=(1, 2, 99), last=0, wind=(0, 0), ao=(1, 1), trunk=False, jag=0.0):
        self.tree, self.path, self.r = tree, np.asarray(path, float), np.asarray(radii, float)
        self.sides, self.every, self.last, self.wind, self.ao, self.trunk, self.jag = sides, every, last, wind, ao, trunk, jag
        self.phase = 0.0 if trunk else tree.rng.random()
        n = len(self.path)
        length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(self.path, axis=0), axis=1))])
        self.long = length[-1]
        self.at = length / length[-1]
        self.splinters = tree.rng.uniform(-0.2, 1.0, 24) * jag

    def rings(self, level):
        n = len(self.path)
        keep = np.arange(0, n, self.every[level])
        if self.trunk and level:
            keep = np.union1d(keep, [1])  # the foot
        return np.union1d(keep, [n - 1])

    def surface(self, level):
        k = self.rings(level)
        path, r, m = self.path[k], self.r[k], self.sides[level]
        d = unit(np.gradient(path, axis=0))
        ref = np.array([1.0, 0, 0]) if abs(d[:, 1]).mean() > 0.7 else UP
        s = unit(np.cross(d, ref))
        q = np.cross(s, d)
        a = np.linspace(0, 2 * np.pi, m + 1)
        ring = s[:, None] * np.cos(a)[None, :, None] + q[:, None] * np.sin(a)[None, :, None]
        rad = np.repeat(r[:, None], m + 1, 1) / (np.cos(np.pi / m) * 0.5 + 0.5)  # a ring with few corners is as thick on the whole
        if self.trunk:  # root lobes at the foot
            lobes = 1 + 0.2 * np.sin(a * 5 + 1.3) * np.sin(a * 2 + 0.4) + 0.14 * np.sin(a * 3)
            lobes[-1] = lobes[0]
            f = np.exp(-np.maximum(path[:, 1], 0) / 0.45)[:, None]
            rad = rad * (1 - f + f * lobes[None, :])
        pos = path[:, None] + ring * rad[..., None]
        if self.jag:
            pos[-1, :, 1] += np.append(self.splinters[:m], self.splinters[0])
        return pos, ring, self.at[k], a / (2 * np.pi)

    def put(self, mesh, level):
        pos, ring, r, c = self.surface(level)
        t = self.tree
        way = np.zeros_like(pos)
        if level < 2:
            if self.last > level:
                to, _, r2, c2 = self.surface(level + 1)
                way = between(to, r2, c2, r, c) - pos
            else:
                way = self.path[self.rings(level)][:, None] - pos
        path = self.path[self.rings(level)]
        n, m = pos.shape[:2]
        around = max(1, round(2 * np.pi * float(np.median(self.r)) / 1.1))
        uv = np.stack([np.broadcast_to(c * around, (n, m)), np.broadcast_to(-r[:, None] * self.long / (1.4 if self.trunk else 0.8), (n, m))], -1)
        y = path[:, 1][:, None]
        if self.trunk:
            ao = np.interp(y[:, 0], [-0.3, 0.0, 0.6, t.first, t.first + 3, t.H], [0.45, 0.6, 1, 1, 0.55, 0.7])[:, None]
            wind = t.sway(y)
        else:
            ao = self.ao[0] + (self.ao[1] - self.ao[0]) * r[:, None]
            wind = self.wind[0] + (self.wind[1] - self.wind[0]) * r[:, None]
        colour = np.ones((n, m, 4))
        colour[..., 0], colour[..., 1], colour[..., 2] = np.maximum(ao, 0.35), wind, self.phase
        kind = t.bark
        if level == 2 and t.leaves:  # so far off the bark is a patch in the picture of the needles, and the tree is drawn in one go
            kind = 'needles'
            u0, v0, u1, v1 = CARDS[t.bark + '_patch']['uv']
            uv = np.stack([np.broadcast_to(u0 + (u1 - u0) * c, (n, m)), np.broadcast_to(v0 + (v1 - v0) * r[:, None], (n, m))], -1)
        mesh.add(kind, pos.reshape(-1, 3), ring.reshape(-1, 3), uv.reshape(-1, 2), colour.reshape(-1, 4), grid_tris(n - 1, m - 1), way.reshape(-1, 3))
        if self.jag:  # close the broken top with a jagged cone
            k = m - 1
            centre = path[-1] + UP * self.jag * 0.25
            p = np.concatenate([pos[-1], centre[None]])
            tri = np.array([[i, m, i + 1] for i in range(k)])
            mesh.add(t.bark, p, unit(p - (centre - UP * 0.5)), p[:, [0, 2]] / 0.8, np.tile([0.6, t.sway(centre[1]), 0, 1], (len(p), 1)), tri)


class Tree:
    """One tree: what of wood there is and which branches, each with the last level of detail that has it."""

    def __init__(self, seed, height, bark):
        self.rng = np.random.default_rng(seed)
        self.H, self.bark = height, bark
        self.floor = -1.0  # no branch reaches below this height
        self.wood, self.leaves = [], []
        self.bend = np.zeros(3)
        self.crown = lambda y: 1.0  # its radius at height y

    def axis(self, y):
        t = np.clip(np.asarray(y, float) / self.H, 0, 1)
        return np.stack([self.bend[0] * t * t + self.bend[2] * np.sin(t * 6.0) * 0.25, np.asarray(y, float), self.bend[1] * t * t], -1)

    def sway(self, y):
        return 0.3 * np.clip(y / self.H, 0, 1) ** 2

    def leaf(self, *a, **k):
        self.leaves.append(Leaf(self, *a, **k))

    def trunk(self, r0, r1, top=None, flare=0.7, power=0.85, jag=0.0):
        top = top or self.H * 0.985
        ys = np.array([-0.35, 0.0, 0.15, 0.35, 0.7, 1.5, 2.6])
        ys = np.concatenate([ys[ys < top - 0.3], np.linspace(3.9 if top > 5 else top * 0.7, top, 9 if top > 8 else 4)])
        ys = np.unique(ys)
        r = r1 + (r0 - r1) * np.clip(1 - ys / self.H, 0, 1) ** power
        r *= 1 + flare * np.exp(-np.maximum(ys, 0) / 0.4)
        self.r_trunk = lambda y: float(r1 + (r0 - r1) * max(1 - y / self.H, 0) ** power)
        big = r0 > 0.25
        self.wood.append(Wood(self, self.axis(ys), r, sides=(12, 8, 5) if big else (6, 4, 3), every=(1, 2, 4) if big else (1, 2, 3), last=2, trunk=True, jag=jag))

    def limb(self, base, direction, length, r, droop=0.0, lift=0.0, segs=4, ao=(0.5, 0.9), last=0, sides=(4, 3, 3), wander=0.07):
        pts = [np.asarray(base, float)]
        d = unit(np.asarray(direction, float))
        for i in range(segs):
            t = (i + 0.5) / segs
            step = unit(d + UP * (lift * t * t - droop * t) + self.rng.normal(0, wander, 3))
            pts.append(pts[-1] + step * length / segs)
        w0 = self.sway(base[1])
        self.wood.append(Wood(self, pts, np.linspace(r, max(r * 0.18, 0.006), segs + 1), sides=sides, wind=(w0, w0 + (1 - w0) * 0.35), ao=ao, last=last))
        return np.array(pts)

    def mesh(self, level, grow):
        m = Mesh()
        for w in self.wood:
            if w.last >= level:
                w.put(m, level)
        for c in self.leaves:
            if c.last >= level:
                c.put(m, level, grow)
        return m


# ---------------------------------------------------------------- species

BOUGHS = ('fir_a', 'fir_b', 'fir_c')
ROLLS = (0.55, -0.35, -0.6, 0.4)  # nothing may vanish edge on when there is little of it


def fir(height, r0, first, rmax, per_tier, spacing, seed, lean, floor=2.5, grown=True):
    """A spruce: storeys of boughs that hang a little and lift their tips, with a fringe under each."""
    t = Tree(seed, height, 'bark_fir')
    rng = t.rng
    t.first, t.floor = first, floor
    young = min(1.0, height / 15)
    t.bend = np.array([lean, lean * 0.6, 0.12])
    s_of = lambda y: np.clip((y - first) / (height - first), 0, 1)
    t.crown = lambda y: rmax * (1 - s_of(y)) ** 0.85 + 0.45 * young
    t.trunk(r0, 0.03, flare=0.3)
    y, az, count = first, rng.random() * 6, 0
    while y < height - 1.2 * young:
        s = s_of(y)
        n = per_tier if s < 0.5 else per_tier - 1
        az += np.pi / n + rng.normal(0, 0.2)
        for k in range(n):
            a = az + k * 2 * np.pi / n + rng.normal(0, 0.16)
            h = max(y + rng.uniform(-0.5, 0.5) * spacing, first)
            L = t.crown(h) * rng.uniform(0.74, 1.16) * (0.86 if s < 0.05 else 1.0)
            low = 1 - s
            el = np.radians(32 - 40 * low ** 0.7 + rng.normal(0, 7) + 8 * max(0, 1 - s / 0.12))
            droop, lift = np.radians(14 + 20 * low + rng.normal(0, 6)), np.radians(18 + 30 * low + rng.normal(0, 5))
            base = t.axis(h) + heading(a) * t.r_trunk(h) * 0.4
            ph = rng.random()
            count += 1
            # Of each storey about half the boughs are there to the last, evenly round the tree.
            last = 2 if count % 2 == 0 else (1 if count % 4 == 1 or L > 2.0 else 0)
            big = L > 1.5
            low_down = h < HIGH
            t.leaf(BOUGHS[rng.integers(3)] if big else 'fir_d', base, a, el, L * 1.04, droop, lift, rng.normal(0, 0.16), width=0.94 if big else 1.15, fold=0.55, last=last,
                   res=((2, 4 if low_down else 2), (2, 2 if L > 2.4 else 1), (2, 1) if grown else (1, 1)), turn=(0, 0, ROLLS[count // 2 % 4]), phase=ph)
            # Everything one sees through is painted, layer over layer, and that is what a forest costs: nothing is here twice.
            if L > 0.8 and count % 3 == 0:
                t.leaf(('comb_a', 'comb_b')[count % 2], base, a, el, L * 0.98, droop, lift, rng.uniform(-0.45, 0.45), hangs=np.clip(min(0.40 * L, (h - floor) * 0.45), 0.35, 1.15), last=1 if grown else 0,
                       res=((1, 3 if low_down else 2), (1, 1), (1, 1)), phase=ph)
            if big and h < first + 2.6 and grown:  # what one walks under has shoots of its own, each at its own slant
                for f, side in ((0.42, 1), (0.66, -1)):
                    at, _ = spine(base, a, el, L, droop, lift, [f])
                    t.leaf('fir_d', at[0] + UP * 0.03, a + side * rng.uniform(0.55, 0.95), el - droop * 0.5 + rng.uniform(-0.25, 0.1), min(L * rng.uniform(0.36, 0.46), 1.7), droop=rng.uniform(0.2, 0.5), lift=rng.uniform(0.2, 0.5),
                           roll=side * rng.uniform(0.15, 0.75), width=1.0, fold=0.35, last=0, res=((1, 2), (1, 1), (1, 1)), phase=ph)
        y += spacing * (1.14 - 0.48 * s) * rng.uniform(0.92, 1.08)
    # Close to the stem it is dark and full of small growth.
    y, k = first + 0.3, 0
    while y < height - 2.5 * young:
        L = min(3.5, t.crown(y) * 1.25)
        t.leaf(BOUGHS[k % 3], t.axis(y) - UP * 0.2, k * np.pi / 2 + rng.normal(0, 0.2), np.radians(90), L, width=0.66, fold=0, last=2, res=((1, 2), (1, 2), (1, 1)), phase=rng.random(), inner=True)
        y += L * 0.62
        k += 1
    # the leader: upright sprigs
    for h, L in ((height - 1.8 * young, 1.35 * young), (height - 1.15 * young, 1.0 * young)):
        for k in range(3):
            t.leaf('fir_d', t.axis(h), k * 2.1 + h, np.radians(48), L, lift=0.25, last=2 if k < 2 else 1, res=((1, 2), (1, 1), (1, 1)))
    for k in range(2):
        t.leaf('fir_tip', t.axis(height - 0.95 * young), k * np.pi / 2, np.radians(90), young, last=2, res=((1, 1),) * 3, fold=0)
    return t


class Thicket:
    """Young firs that stand so close that nobody sees through them."""

    def __init__(self, trees):
        self.trees = trees  # [tree, x, z]
        self.H = max(t.H for t, _, _ in trees)
        self.bark = trees[0][0].bark

    def mesh(self, level, grow):
        m = Mesh()
        for t, x, z in self.trees:
            for mat, a in t.mesh(level, grow).arrays().items():
                m.add(mat, a['pos'] + (x, 0, z), a['nrm'], a['uv'], a['col'], a['tri'], a['way'])
        return m


def thicket(seed, stand):
    return Thicket([[fir(h, h * 0.014, h * 0.06, h * 0.33, 4, h * 0.14, seed + i, 0.05 * (-1) ** i, floor=0.10, grown=False), x, z] for i, (x, z, h) in enumerate(stand)])


def pine(height, r0, first, rmax, n, seed, lean):
    """A Scots pine: a tall bare stem, and up there limbs that each carry a cushion of needles."""
    t = Tree(seed, height, 'bark_pine')
    rng = t.rng
    t.first, t.floor = first, 2.7
    t.bend = np.array([lean, lean * 0.3, 0.3])
    s_of = lambda y: np.clip((y - first) / (height - first), 0, 1)
    t.crown = lambda y: rmax * np.sin(np.pi * (0.20 + 0.72 * s_of(y))) ** 0.8
    t.trunk(r0, 0.05, top=height - 0.9, flare=0.28, power=0.62)
    az = rng.random() * 6
    pads = ('pine_a', 'pine_b', 'pine_c')
    for i in range(n):
        s = (i + rng.random() * 0.7) / n
        y = first + (height - first - 1.2) * s
        az += 2.39996 + rng.normal(0, 0.35)
        L = t.crown(y) * rng.uniform(0.72, 1.15)
        fwd = heading(az)
        base = t.axis(y) + fwd * t.r_trunk(y) * 0.5
        el = np.radians(-4 + 42 * s + rng.normal(0, 8))
        path = t.limb(base, fwd * np.cos(el) + UP * np.sin(el), L * 0.84, t.r_trunk(y) * 0.34 + 0.012 * L, droop=0.2 * (1 - s), lift=0.55, segs=3, ao=(0.5, 0.75), last=1 if i % 3 == 0 else 0, sides=(5, 3, 3), wander=0.05)
        ph = rng.random()
        size = np.clip(L * 0.86, 2.0, 3.3)
        last = 2 if i % 2 == 0 else 1
        middle = path[-1] - fwd * size * 0.30
        # the cushion from above, more of it on either side, and what stands up in it
        t.leaf(pads[i % 3], middle - fwd * size * 0.45, az, 0.10, size * 1.1, lift=0.3, roll=rng.normal(0, 0.25), width=1.25, fold=0.45, last=2, res=((2, 2), (2, 1), (2, 1)), turn=(0, 0, ROLLS[i % 4]), phase=ph)
        for k in (-1, 1):
            at = path[2] * 0.6 + path[1] * 0.4
            t.leaf(pads[(i + k) % 3], at - fwd * 0.3, az + k * rng.uniform(0.7, 1.15), 0.10, size * rng.uniform(0.80, 1.0), lift=0.3, roll=k * rng.uniform(0.0, 0.5), width=1.2, fold=0.45,
                   last=last if k == 1 else 1, res=((2, 2), (2, 1), (2, 1)), turn=(0, 0, ROLLS[(i + 1) % 4]), phase=ph)
        t.leaf(pads[i % 3], middle - fwd * 0.6 * size * 0.25 - UP * size * 0.38, az + 1.2 + rng.normal(0, 0.5), np.radians(80) + rng.normal(0, 0.12), size * 0.98, roll=rng.normal(0, 0.3), width=1.45, fold=0.1,
               last=last, res=((1, 1), (1, 1), (1, 1)), phase=ph, start=0.22)
    # rounded top
    for i in range(9):
        a = i * 2.4
        t.leaf(pads[i % 3], t.axis(height - 2.4 + 0.12 * i), a, np.radians(8 + 66 * i / 9), rng.uniform(1.9, 2.5) * (1.1 - 0.3 * i / 9), lift=0.2, roll=rng.normal(0, 0.5), width=1.25, last=2 if i % 2 else 1,
               res=((2, 1), (2, 1), (1, 1)), fold=0.3)
    return t


def sapling(height, n, seed):
    t = Tree(seed, height, 'bark_fir')
    rng = t.rng
    t.first = height * 0.1
    t.bend = np.array([0.06 * height / 3, 0.03, 0.04])
    t.crown = lambda y: height * 0.27 * (1 - np.clip(y / height, 0, 1)) ** 0.8 + 0.1
    t.trunk(height * 0.018, 0.006, top=height * 0.93, flare=0.3)
    az = rng.random() * 6
    one = dict(res=((1, 2), (1, 1), (1, 1)))
    for i in range(n):
        s = ((i + rng.random() * 0.8) / n) ** 1.1
        y = height * (0.08 + 0.83 * s)
        az += 2.39996 + rng.normal(0, 0.25)
        L = t.crown(y) * rng.uniform(0.8, 1.2)
        el = np.radians(-4 + 45 * s + rng.normal(0, 7))
        big = height > 2
        last = 2 if i % 3 == 0 else (1 if i % 3 == 1 else 0)
        t.leaf('fir_d' if big else 'fir_tip', t.axis(y), az, el, L * 1.1, droop=0.15, lift=0.45, roll=rng.normal(0, 0.35), width=1.15, fold=0.25, last=last, turn=(0, 0, ROLLS[i // 3 % 4]), res=((2 if big else 1, 2), (1, 1), (1, 1)))
        if L > 0.4 and i % 2:  # a shoot to the side
            k = rng.choice([-1, 1])
            t.leaf('fir_tip', t.axis(y) + heading(az) * L * 0.25, az + k * rng.uniform(0.6, 1.0), el - 0.15, L * 0.62, lift=0.35, roll=k * rng.uniform(0.2, 1.2), width=1.15, last=1 if i % 4 == 1 else 0, fold=0.2, **one)
    for k in range(4):
        t.leaf('fir_tip', t.axis(height * 0.74), k * 1.6, np.radians(68), height * 0.2, last=2 if k < 2 else 1, **one)
    for k in range(2):
        t.leaf('fir_tip', t.axis(height * 0.76), k * np.pi / 2, np.radians(90), height * 0.24, width=0.85, last=2, fold=0, res=((1, 1),) * 3)
    return t


def snag(seed):
    """A dead tree, broken off: the stem and the few stout limbs that are left."""
    t = Tree(seed, 16.0, 'bark_fir')
    rng = t.rng
    t.first = 30
    t.bend = np.array([0.7, -0.3, 0.2])
    t.trunk(0.38, 0.1, top=10.4, flare=0.3, jag=0.9)
    for y, a, L, r in ((5.9, 3.5, 1.1, 0.1), (6.8, 5.1, 2.6, 0.13), (8.1, 1.9, 1.7, 0.09), (9.2, 4.0, 1.3, 0.07)):
        fwd = heading(a)
        path = t.limb(t.axis(y) + fwd * t.r_trunk(y) * 0.6, fwd + UP * rng.uniform(0.2, 0.7), L, r, droop=rng.uniform(0.2, 0.5), lift=rng.uniform(0.6, 1.2), sides=(5, 4, 3), segs=4, ao=(0.6, 0.95), last=2)
        t.limb(path[2], fwd * 0.5 + np.cross(fwd, UP) * rng.choice([-1, 1]) + UP * rng.uniform(0.1, 0.8), L * 0.45, r * 0.4, lift=0.6, sides=(4, 3, 3), segs=3, last=1)
    for i in range(4):  # splinters standing up from the break
        a = i * 1.6 + 0.2
        p = t.axis(10.1) + heading(a) * t.r_trunk(10.1) * 0.6
        t.limb(p, UP + heading(a) * 0.12, rng.uniform(0.5, 1.2), 0.06, sides=(3, 3, 3), segs=2, ao=(0.7, 1.0), last=1)
    return t


KITS = {
    'fir_a': lambda: fir(24.0, 0.46, 4.7, 4.0, 5, 1.10, 11, 0.35),
    'fir_b': lambda: fir(17.0, 0.31, 4.0, 3.2, 5, 0.95, 23, -0.2),
    'fir_old': lambda: fir(31.0, 0.72, 9.2, 5.0, 6, 1.40, 61, 0.25, floor=6.2),
    'thicket': lambda: thicket(71, ((0.0, 0.0, 5.4), (1.45, 0.75, 4.3), (-1.25, 1.0, 4.7), (0.15, -1.5, 3.5))),
    'pine_a': lambda: pine(26.0, 0.44, 14.5, 4.3, 16, 5, 0.5),
    'pine_b': lambda: pine(20.0, 0.33, 11.0, 3.6, 14, 17, 2.0),
    'sapling_a': lambda: sapling(3.5, 90, 31),
    'sapling_b': lambda: sapling(1.4, 48, 37),
    'snag_a': lambda: snag(43),
}


# ---------------------------------------------------------------- software renderer (matches the game's alpha test)

def load_textures():
    out = {}
    for name in ('needles', 'bark_fir', 'bark_pine'):
        ext = 'png' if name == 'needles' else 'jpg'
        im = Image.open(f'{ART}/{name}_albedo.{ext}').convert('RGBA')
        mips = []
        for level in range(6):
            a = np.asarray(im.resize((im.width >> level, im.height >> level), Image.BOX))
            mips.append((np.ascontiguousarray(a[..., :3]), np.ascontiguousarray(a[..., 3])))
        out[name] = mips
    return out


def draw(arrays, tex, project, size, level):
    """project(pos) -> pixel xy, depth, 1/distance. Returns albedo times occlusion (uint8),
    tree space normals and the coverage mask."""
    W, H = size
    z = np.full((H, W), -1e18)
    col = np.zeros((H, W, 3), np.uint8)
    nor = np.zeros((H, W, 3), np.float32)
    for name, p in arrays.items():
        xy, depth, iw = project(p['pos'])
        tri = p['tri']
        ok = (iw[tri] > 0).all(1)
        tri = tri[ok]
        shade = (p['col'][:, 0] ** (1 / 2.2))[tri]
        t, a = tex[name][level]
        raster(xy[tri], depth[tri], p['uv'][tri], p['nrm'][tri], t, a, shade, col, nor, z, 102, iw[tri])
    return col, nor, z > -1e17


def side_view(azimuth, width, height, cover_h, cx=0.0):
    """Orthographic, looking along -heading(azimuth); foot at the bottom middle."""
    look = heading(azimuth)
    right = np.cross(UP, look)
    scale = height / cover_h

    def project(pos):
        x = width / 2 + (pos @ right - cx) * scale
        y = height - pos[:, 1] * scale
        return np.stack([x, y], 1), pos @ look, np.ones(len(pos))
    return project


def coverage(arrays, tex, H, px, level):
    total = 0.0
    for k in range(4):
        _, _, mask = draw(arrays, tex, side_view(k * np.pi / 4 + 0.3, px, px, H * 1.05), (px, px), level)  # wide: some lean
        total += mask.sum()
    return total


def make_lods(tree, tex):
    """Three levels. Each is wide enough to cover as much as the first, and ends as the next one begins."""
    grow = [1.0, 1.0, 1.0]
    want = {}
    for level in (1, 2):
        px, mip = (320, 2) if level == 1 else (160, 3)
        want = coverage(tree.mesh(0, grow).arrays(), tex, tree.H, px, mip)
        lo, hi = 0.8, 3.0
        for _ in range(7):
            grow[level] = (lo + hi) / 2
            got = coverage(tree.mesh(level, grow).arrays(), tex, tree.H, px, mip)
            lo, hi = (grow[level], hi) if got < want else (lo, grow[level])
    print('  grow', np.round(grow, 2))
    return [tree.mesh(level, grow).arrays() for level in range(3)]


def collision(tree):
    m = Mesh()
    if isinstance(tree, Thicket):  # nobody gets through either
        a = np.linspace(0, 2 * np.pi, 7, endpoint=False)
        for t, x, z in tree.trees:
            ring = np.stack([np.cos(a), np.zeros(7), np.sin(a)], 1) * t.H * 0.15
            pos = np.concatenate([ring, ring * 0.7 + UP * t.H * 0.55]) + (x, 0, z)
            tri = np.array([q for i in range(7) for q in ([i, i + 7, (i + 1) % 7], [(i + 1) % 7, i + 7, (i + 1) % 7 + 7])])
            m.add(t.bark, pos, unit(np.tile(ring, (2, 1))), np.zeros((14, 2)), np.ones((14, 4)), tri)
        return m.arrays()
    top = min(4.0, tree.H)
    ys = np.array([0.0, top])
    path = tree.axis(ys)
    r = np.array([tree.r_trunk(0.3) * 1.1, tree.r_trunk(top)])
    a = np.linspace(0, 2 * np.pi, 8, endpoint=False)
    ring = np.stack([np.cos(a), np.zeros(8), np.sin(a)], 1)
    pos = np.concatenate([path[0] + ring * r[0], path[1] + ring * r[1], path])
    tri = []
    for i in range(8):
        j = (i + 1) % 8
        tri += [[i, i + 8, j], [j, i + 8, j + 8], [16, i, j], [17, j + 8, i + 8]]
    n = len(pos)
    m.add(tree.bark, pos, unit(pos - tree.axis(pos[:, 1])), np.zeros((n, 2)), np.ones((n, 4)), np.array(tri))
    return m.arrays()


# ---------------------------------------------------------------- export

def to_blender(v):
    return np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)


def make_object(name, arrays):
    mats = list(arrays)
    off = np.cumsum([0] + [len(arrays[m]['pos']) for m in mats])
    pos = to_blender(np.concatenate([arrays[m]['pos'] for m in mats]))
    nrm = to_blender(np.concatenate([arrays[m]['nrm'] for m in mats]))
    uv = np.concatenate([arrays[m]['uv'] for m in mats])
    col = np.concatenate([arrays[m]['col'] for m in mats])
    tri = np.concatenate([arrays[m]['tri'] + off[i] for i, m in enumerate(mats)])
    me = bpy.data.meshes.new(name)
    me.from_pydata(pos.tolist(), [], tri.tolist())
    for m in mats:
        me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
    me.polygons.foreach_set('material_index', np.repeat(np.arange(len(mats)), [len(arrays[m]['tri']) for m in mats]))
    loops = tri.ravel()
    layer = me.uv_layers.new()
    layer.data.foreach_set('uv', np.stack([uv[loops, 0], 1 - uv[loops, 1]], 1).astype(np.float32).ravel())
    way = np.concatenate([arrays[m]['way'] for m in mats])
    for k, pair in enumerate((way[:, :2], np.stack([way[:, 2], np.zeros(len(way))], 1))):
        me.uv_layers.new(name=f'way{k}').data.foreach_set('uv', np.stack([pair[loops, 0], 1 - pair[loops, 1]], 1).astype(np.float32).ravel())
    attr = me.color_attributes.new('Color', 'FLOAT_COLOR', 'POINT')
    attr.data.foreach_set('color', col.astype(np.float32).ravel())
    me.color_attributes.active_color = attr
    me.polygons.foreach_set('use_smooth', np.ones(len(tri), bool))
    me.normals_split_custom_set_from_vertices(unit(nrm).tolist())
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def export(kit, objects):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name, arrays in objects:
        make_object(name, arrays)
    os.makedirs(f'{ROOT}/kits', exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=f'{ROOT}/kits/{kit}.glb', export_format='GLB', export_yup=True,
                              export_normals=True, export_tangents=False, export_texcoords=True,
                              export_vertex_color='ACTIVE', export_image_format='NONE', export_cameras=False,
                              export_lights=False, export_animations=False)


def hull(reach):
    """Five heights and how far the tree goes to the side there, so that lines between them hold all of it and little else."""
    from itertools import combinations
    from scipy.optimize import linprog
    y = 1 - (np.arange(512) + 0.5) / 512
    has = reach > 0
    top = min(1.0, y[has].max() + 0.004)
    y, reach = y[has][::3], reach[has][::3]
    best = None
    for mid in combinations(np.linspace(0, top, 22)[1:-1], 3):
        at = np.array([0, *mid, top])
        A = np.stack([np.interp(y, at, np.eye(5)[i]) for i in range(5)], 1)
        area = np.array([np.trapezoid(np.eye(5)[i], at) for i in range(5)])
        got = linprog(area, A_ub=-A, b_ub=-reach, bounds=[(0.004, 0.25)] * 5)
        if got.status == 0 and (best is None or got.fun < best[0]):
            best = (got.fun, at, got.x)
    return [[round(float(a), 4), round(float(b), 4)] for a, b in zip(best[1], best[2])]


def far_atlas(lod0s, tex):
    """8 views of the four big trees, 256x512 each, rendered at 2x and filtered down."""
    albedo = np.zeros((2048, 2048, 4), np.uint8)
    normal = np.zeros((2048, 2048, 3), np.uint8)
    meta = {'rows': [], 'cell_px': [256, 512], 'columns': 8,
            'views': 'column k is seen by a viewer standing in direction (sin(k*45), 0, cos(k*45)) from the trunk '
                     '(glTF axes, +Y up), looking back at it: column 0 from +Z looking to -Z, column 2 from +X '
                     'looking to -X. Image right is the viewer\'s right.'}
    for row, kit in enumerate(('fir_a', 'fir_b', 'pine_a', 'pine_b')):
        arrays = lod0s[kit]
        pos = np.concatenate([a['pos'] for a in arrays.values()])
        cover = max(pos[:, 1].max() * 1.015, 4.04 * np.hypot(pos[:, 0], pos[:, 2]).max())
        meta['rows'].append({'kit': kit, 'height_m': round(float(cover), 3), 'width_m': round(float(cover) / 2, 3)})
        reach = np.zeros(512)
        for k in range(8):
            th = k * np.pi / 4
            az = np.arctan2(np.cos(th), np.sin(th))  # heading() angle of the direction to the viewer
            col, nor, mask = draw(arrays, tex, side_view(az, 512, 1024, cover), (512, 1024), 1)
            m = mask.reshape(512, 2, 256, 2).astype(np.float32)
            cov = m.sum((1, 3))
            def down(img):
                v = img.reshape(512, 2, 256, 2, 3) * m[..., None]
                return v.sum((1, 3)) / np.maximum(cov[..., None], 1)
            c = down(col.astype(np.float32))
            n = down(nor)
            n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
            solid = cov > 0
            y, x = row * 512, k * 256
            out = np.where(solid, np.abs(np.arange(256) - 127.5) + 1.5, 0).max(1)  # how far it goes to either side, row by row
            reach = np.maximum(reach, out / 512)
            albedo[y:y + 512, x:x + 256, :3] = pad(c, solid).astype(np.uint8)
            albedo[y:y + 512, x:x + 256, 3] = np.clip(cov / 4 * 1.25 * 255, 0, 255).astype(np.uint8)
            normal[y:y + 512, x:x + 256] = ((pad(n, solid) * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)
        meta['rows'][-1]['outline'] = hull(reach)
    Image.fromarray(albedo).save(f'{ART}/far_albedo.png')
    Image.fromarray(normal).save(f'{ART}/far_normal.png')
    json.dump(meta, open(f'{SRC}/trees_far.json', 'w'), indent=1)


def main():
    only = sys.argv[1:]
    tex = load_textures()
    lod0s, report = {}, {}
    for kit, make in KITS.items():
        if only and kit not in only:
            continue
        tree = make()
        lods = make_lods(tree, tex)
        counts = [sum(len(a['tri']) for a in l.values()) for l in lods]
        objects = [(f'{kit}_LOD{i}', a) for i, a in enumerate(lods)]
        if kit != 'sapling_b' and kit != 'sapling_a':
            objects.append((f'{kit}_COL', collision(tree)))
        export(kit, objects)
        top = max(a['pos'][:, 1].max() for a in lods[0].values())
        print(kit, 'tris', counts, f'height {top:.1f}')
        lod0s[kit] = lods[0]
    if not only:
        far_atlas(lod0s, tex)


if __name__ == "__main__":
    main()
