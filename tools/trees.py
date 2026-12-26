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
HIGH = 10.0  # nobody ever comes nearer than this to what grows above it, so it has less detail
LIMITS = {'thicket': (3000, 900, 260), 'fir': (7000, 1500, 350), 'pine': (6500, 1500, 350), 'sapling': (1400, 420, 120), 'snag': (2500, 700, 200)}


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def heading(a):
    return np.array([np.cos(a), 0.0, np.sin(a)])


class Mesh:
    def __init__(self):
        self.parts = {}

    def add(self, mat, pos, nrm, uv, colour, tris):
        p = self.parts.setdefault(mat, {'pos': [], 'nrm': [], 'uv': [], 'col': [], 'tri': [], 'n': 0})
        p['pos'].append(pos)
        p['nrm'].append(nrm)
        p['uv'].append(uv)
        p['col'].append(colour)
        p['tri'].append(tris + p['n'])
        p['n'] += len(pos)

    def arrays(self):
        return {m: {k: np.concatenate(p[k]) for k in ('pos', 'nrm', 'uv', 'col', 'tri')} for m, p in self.parts.items()}

    def triangles(self):
        return sum(len(t) for p in self.parts.values() for t in p['tri'])


def grid_tris(rows, cols):
    """Triangles of a (rows+1) x (cols+1) vertex grid."""
    i = np.arange(rows)[:, None] * (cols + 1) + np.arange(cols)[None, :]
    a, b, c, d = i, i + 1, i + cols + 1, i + cols + 2
    return np.concatenate([np.stack([a, c, b], -1).reshape(-1, 3), np.stack([b, c, d], -1).reshape(-1, 3)])


def spine(base, az, elev, length, droop, lift, n):
    """Points and directions along a branch that droops and then lifts at the tip."""
    fwd = heading(az)
    bend = lambda t: elev - droop * min(t * 1.6, 1) + lift * t * t
    pts, dirs = [np.asarray(base, float)], []
    for i in range(n + 1):
        e = bend(i / n)
        dirs.append(fwd * np.cos(e) + UP * np.sin(e))
        e = bend((i + 0.5) / n)
        pts.append(pts[-1] + (fwd * np.cos(e) + UP * np.sin(e)) * length / n)
    return np.array(pts[:n + 1]), np.array(dirs)


class Tree:
    """Description of one tree: tubes (wood) and cards (foliage), meshed per level of detail."""

    def __init__(self, seed, height, bark):
        self.rng = np.random.default_rng(seed)
        self.H, self.bark = height, bark
        self.floor = -1.0  # no foliage card reaches below this height
        self.lod1_res = (2, 2)  # card segments across and along at LOD1
        self.max_grow = 5.0  # how far cards may be widened to make up for fewer of them
        self.keep_limbs = False  # one more order of branches at LOD1 and 2
        self.tubes, self.cards = [], []
        self.bend = np.zeros(3)
        self.crown = lambda y: 1.0  # crown radius at height y, for occlusion

    def axis(self, y):
        t = np.clip(np.asarray(y, float) / self.H, 0, 1)
        return np.stack([self.bend[0] * t * t + self.bend[2] * np.sin(t * 6.0) * 0.25,
                         np.asarray(y, float), self.bend[1] * t * t], -1)

    def sway(self, y):
        return 0.3 * np.clip(y / self.H, 0, 1) ** 2

    # ---- wood ----
    def tube(self, path, radii, sides, rank, wind=(0, 0), ao=(1, 1), phase=None, jag=0.0):
        """rank: 0 trunk, 1 thick limb, 2 limb, 3 stick - decides which LODs keep it."""
        self.tubes.append(dict(path=np.asarray(path), r=np.asarray(radii), sides=sides, rank=rank,
                               wind=wind, ao=ao, phase=self.rng.random() if phase is None else phase, jag=jag))

    def roots(self, r0, n):
        a0 = self.rng.random() * 6
        for i in range(n):
            a = a0 + i * 2 * np.pi / n + self.rng.normal(0, 0.25)
            f = heading(a)
            L = r0 * self.rng.uniform(1.4, 2.4)
            path = [f * r0 * 0.5 + UP * r0 * 0.75, f * (r0 * 0.75 + L * 0.3) + UP * r0 * 0.12,
                    f * (r0 * 0.8 + L * 0.65) - UP * 0.05, f * (r0 * 0.8 + L) - UP * 0.2]
            self.tube(path, r0 * np.array([0.44, 0.34, 0.2, 0.06]), 6, 2, ao=(0.85, 0.55), phase=0.0)

    def trunk(self, r0, r1, top=None, flare=0.7, power=0.85, jag=0.0):
        top = top or self.H * 0.985
        ys = np.array([-0.35, 0.0, 0.15, 0.35, 0.7, 1.5, 2.6])
        ys = np.concatenate([ys[ys < top - 0.3], np.linspace(3.9 if top > 5 else top * 0.7, top, 9 if top > 8 else 4)])
        ys = np.unique(ys)
        r = r1 + (r0 - r1) * np.clip(1 - ys / self.H, 0, 1) ** power
        r *= 1 + flare * np.exp(-np.maximum(ys, 0) / 0.4)
        self.r_trunk = lambda y: float(r1 + (r0 - r1) * max(1 - y / self.H, 0) ** power)
        self.tube(self.axis(ys), r, 12 if r0 > 0.25 else 6, 0, phase=0.0, jag=jag)

    def limb(self, base, direction, length, r, rank, droop=0.0, lift=0.0, sides=4, segs=4, ao=(0.5, 0.9)):
        pts = [np.asarray(base, float)]
        d = unit(np.asarray(direction, float))
        for i in range(segs):
            t = (i + 0.5) / segs
            step = unit(d + UP * (lift * t * t - droop * t) + self.rng.normal(0, 0.07, 3))
            pts.append(pts[-1] + step * length / segs)
        w0 = self.sway(base[1])
        self.tube(pts, np.linspace(r, max(r * 0.18, 0.006), segs + 1), sides, rank, (w0, w0 + (1 - w0) * 0.35), ao)
        return np.array(pts)

    def patch_uv(self, around, up):
        """UVs inside this tree's opaque bark patch; around runs 0..1 and is mirrored, so no seam."""
        u0, v0, u1, v1 = CARDS[f'{self.bark}_patch']['uv']
        return np.stack([u0 + (u1 - u0) * np.abs(1 - 2 * around), v1 + (v0 - v1) * np.clip(up, 0, 1)], -1)

    def mesh_wood(self, mesh, lod):
        mat = 'needles' if lod else self.bark  # pack.gd puts the bark patch in with the solid heart of the crown
        for t in self.tubes:
            rank, path, r = t['rank'], t['path'], t['r']
            if lod and rank > (2 - lod + 1 if self.keep_limbs else 2 - lod):
                continue
            sides = t['sides']
            if lod:
                sides = max(3, [8, 5][lod - 1] if rank == 0 else 3)
                keep = np.arange(0, len(path), [2, 4][lod - 1] if len(path) > 5 else len(path) - 1)
                if rank == 0 and lod == 1:
                    keep = np.union1d(keep, [1])
                keep = np.union1d(keep, [len(path) - 1])
                path, r = path[keep], r[keep]
            n = len(path)
            d = unit(np.gradient(path, axis=0))
            ref = np.array([1.0, 0, 0]) if abs(d[:, 1]).mean() > 0.7 else UP
            s = unit(np.cross(d, ref))
            q = np.cross(s, d)
            a = np.linspace(0, 2 * np.pi, sides + 1)
            ring = s[:, None] * np.cos(a)[None, :, None] + q[:, None] * np.sin(a)[None, :, None]
            rad = np.repeat(r[:, None], sides + 1, 1)
            if rank == 0:  # root lobes at the foot
                lobes = 1 + 0.2 * np.sin(a * 5 + 1.3) * np.sin(a * 2 + 0.4) + 0.14 * np.sin(a * 3)
                lobes[-1] = lobes[0]
                f = np.exp(-np.maximum(path[:, 1], 0) / 0.45)[:, None]
                rad = rad * (1 - f + f * lobes[None, :])
            pos = path[:, None] + ring * rad[..., None]
            if t['jag']:  # splintered break
                j = self.rng.uniform(-0.2, 1.0, sides) * t['jag']
                pos[-1, :, 1] += np.append(j, j[0])
            length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
            around = max(1, round(2 * np.pi * float(np.median(t['r'])) / 1.1))
            uv = np.stack([np.broadcast_to(a / (2 * np.pi) * around, (n, sides + 1)),
                           np.broadcast_to(-length[:, None] / (1.4 if rank < 2 else 0.8), (n, sides + 1))], -1)
            k = np.linspace(0, 1, n)[:, None]
            y = path[:, 1][:, None]
            if rank == 0:
                ao = np.interp(y[:, 0], [-0.3, 0.0, 0.6, self.first, self.first + 3, self.H], [0.45, 0.6, 1, 1, 0.55, 0.7])[:, None]
                wind = self.sway(y)
            else:
                ao = t['ao'][0] + (t['ao'][1] - t['ao'][0]) * k
                wind = t['wind'][0] + (t['wind'][1] - t['wind'][0]) * k
            colour = np.ones((n, sides + 1, 4))
            colour[..., 0], colour[..., 1], colour[..., 2] = np.maximum(ao, 0.35), wind, t['phase']
            if lod:
                uv = self.patch_uv(np.broadcast_to(a / (2 * np.pi), (n, sides + 1)),
                                   np.broadcast_to(y / self.H, (n, sides + 1)))
            mesh.add(mat, pos.reshape(-1, 3), ring.reshape(-1, 3), uv.reshape(-1, 2), colour.reshape(-1, 4),
                     grid_tris(n - 1, sides))
            if rank == 0 and t['jag']:  # close the broken top with a jagged cone
                top = pos[-1]
                centre = path[-1] + UP * t['jag'] * 0.25
                p = np.concatenate([top, centre[None]])
                tri = np.array([[i, sides + 1, i + 1] for i in range(sides)])
                c = np.tile([0.6, self.sway(centre[1]), 0, 1], (len(p), 1))
                cap = self.patch_uv(p[:, 0] % 1, p[:, 2] % 1) if lod else p[:, [0, 2]] / 0.8
                mesh.add(mat, p, unit(p - (centre - UP * 0.5)), cap, c, tri)

    # ---- foliage ----
    def card(self, name, base, azimuth, elev, length, droop=0.0, lift=0.0, roll=0.0, width=1.0,
             fold=0.22, prio=0, phase=None, res=(2, 2), root=None, limb_until=0):
        """root: where the card's limb leaves the trunk, for levels of detail above limb_until,
        which have no limb and must reach the trunk with the card itself."""
        self.cards.append(dict(root=root, limb_until=limb_until, name=name, base=np.asarray(base, float), az=azimuth, el=elev, L=length,
                               droop=droop, lift=lift, roll=roll, width=width, fold=fold, prio=prio,
                               phase=self.rng.random() if phase is None else phase, res=res))

    def mesh_card(self, mesh, c, nu, nv, grow):
        info = CARDS[c['name']]
        u0, v0, u1, v1 = info['uv']
        sw, sl = info['size']
        L = c['L'] * max(grow, 1.0) ** 0.2  # mostly widen: the outline of the crown must not move
        W = c['L'] * sw / sl * c['width'] * grow
        fwd = heading(c['az'])
        side = np.cross(fwd, UP)
        start = c['base'] - fwd * np.cos(c['el']) * (L - c['L']) * 0.35
        pts, dirs = spine(start, c['az'], c['el'], L, c['droop'], c['lift'], nv)
        face = unit(np.cross(side, dirs))  # the upper side of the spray
        s = unit(side * np.cos(c['roll']) + face * np.sin(c['roll']))
        face = unit(np.cross(s, dirs))
        x = np.linspace(-1, 1, nu + 1)
        pos = (pts[:, None] + s[:, None] * (x * W / 2)[None, :, None]
               - face[:, None] * (np.abs(x) * c['fold'] * W / 2)[None, :, None]
               * (1 if nu > 1 else 0))
        pos[..., 1] = np.maximum(pos[..., 1], self.floor)
        ax = self.axis(pos[..., 1])
        rel = pos - ax
        rel[..., 1] = 0
        dist = np.linalg.norm(rel, axis=-1)
        out = unit(unit(rel) * np.clip(dist, 0.05, 1)[..., None] + UP * 0.55)
        fn = np.broadcast_to(face[:, None], pos.shape)
        fn = fn * np.where((fn * out).sum(-1).mean() < 0, -1.0, 1.0)
        nrm = unit(out * 0.75 + fn * 0.35)
        uv = np.stack(np.broadcast_arrays((u0 + (u1 - u0) * (x + 1) / 2)[None, :],
                                          (v1 + (v0 - v1) * np.linspace(0, 1, nv + 1))[:, None]), -1)
        rc = np.array([self.crown(y) for y in pos[..., 1].ravel()]).reshape(dist.shape)
        ao = 0.35 + 0.65 * np.clip(dist / np.maximum(rc, 0.3), 0, 1) ** 1.4 * (0.75 + 0.25 * (c['phase'] * 7 % 1))
        t = np.linspace(0, 1, nv + 1)[:, None]
        w0 = self.sway(c['base'][1])
        colour = np.ones((nv + 1, nu + 1, 4))
        colour[..., 0] = ao
        colour[..., 1] = np.clip(w0 + (1 - w0) * (t ** 1.4) * 0.9 + 0.1 * np.abs(x)[None, :], 0, 1)
        colour[..., 2] = c['phase']
        tris = grid_tris(nv, nu)
        # wind the triangles so that the front is the side the normals lean to
        a, b, d = (pos.reshape(-1, 3)[tris[:, k]] for k in range(3))
        flip = (np.cross(b - a, d - a) * nrm.reshape(-1, 3)[tris].sum(1)).sum(1) < 0
        tris[flip] = tris[flip][:, ::-1]
        mesh.add('needles', pos.reshape(-1, 3), nrm.reshape(-1, 3), uv.reshape(-1, 2), colour.reshape(-1, 4), tris)

    def mesh(self, lod, grow=1.0, count=None):
        m = Mesh()
        self.mesh_wood(m, lod)
        if lod == 0:
            for c in self.cards:
                if c['base'][1] < HIGH:
                    self.mesh_card(m, c, *c['res'], 1.0)
                elif c['prio'] < 2:
                    self.mesh_card(m, c, 1, 2, 1.0)
            return m
        # fewer cards: keep the most important ones, spread evenly over the height
        pool = [c for c in self.cards if c['name'] != 'dead']
        pool.sort(key=lambda c: (c['prio'], c['base'][1], c['az']))
        chosen = []
        for p in sorted({c['prio'] for c in pool}):
            group = [c for c in pool if c['prio'] == p]
            want = min(len(group), count - len(chosen))
            if want <= 0:
                break
            chosen += [group[int(i)] for i in (np.arange(want) + 0.5) * len(group) / want]
        for i, c in enumerate(chosen):
            if lod == 2 and c['name'] != 'fir_tip':  # nothing may vanish edge on
                c = dict(c, roll=c['roll'] + (1.1, -0.45, -1.1, 0.45)[i % 4])
            if c['root'] is not None and lod > c['limb_until']:
                reach = c['base'] - c['root']
                c = dict(c, base=c['root'], L=c['L'] + 0.8 * np.linalg.norm(reach[[0, 2]]))
            self.mesh_card(m, c, *(self.lod1_res if lod == 1 else (1, 1)), grow)
        return m


# ---------------------------------------------------------------- species

def fir(height, r0, first, rmax, per_tier, spacing, seed, lean, floor=2.7, dead=None, foot=6):
    """dead: from where to where bare limbs stand on the trunk, how many, and how long."""
    t = Tree(seed, height, 'bark_fir')
    rng = t.rng
    t.first, t.floor = first, floor
    young = min(1.0, height / 15)
    t.bend = np.array([lean, lean * 0.6, 0.12])
    s_of = lambda y: np.clip((y - first) / (height - first), 0, 1)
    t.crown = lambda y: rmax * (1 - s_of(y)) ** 0.8 + 0.55 * young
    t.trunk(r0, 0.03, flare=0.3)
    if foot:
        t.roots(r0, foot)
    sprays = ['fir_a', 'fir_b', 'fir_c', 'fir_d']
    y, az = first, rng.random() * 6
    while y < height - 1.5 * young:
        s = s_of(y)
        n = per_tier if s < 0.8 else per_tier - 1
        az += np.pi / n + rng.normal(0, 0.2)
        for k in range(n):
            a = az + k * 2 * np.pi / n + rng.normal(0, 0.16)
            h = y + rng.normal(0, spacing * 0.09)
            L = t.crown(h) * rng.uniform(0.78, 1.15) * (0.8 if s < 0.06 else 1.0)
            fwd = heading(a)
            base = t.axis(h) + fwd * t.r_trunk(h) * 0.6
            low = 1 - s
            el = np.radians(26 - 36 * low ** 0.7 + rng.normal(0, 4))
            droop = np.radians(10 + 20 * low + rng.normal(0, 4))
            lift = np.radians(20 + 30 * low)
            ph = rng.random()
            spray = sprays[rng.integers(4)]
            start, out = base, L
            if L > 2.5:  # long branches: a limb, then the spray at its end
                t.limb(base, fwd * np.cos(el) + UP * np.sin(el), L * 0.72, 0.02 + 0.014 * L * (r0 / 0.55), 2,
                       droop=droop * 0.8, lift=lift * 0.5, sides=3, segs=3, ao=(0.4, 0.7))
                start = spine(base, a, el, L, droop, lift, 10)[0][int(round(10 * (1 - 2.4 / L)))]
                out = 2.4
                t.card(sprays[rng.integers(4)], base + fwd * 0.2, a + rng.normal(0, 0.25), el - droop * 0.5,
                       L * 0.5, lift=lift * 0.4, roll=rng.normal(0, 0.3), width=1.1, prio=1, phase=ph, res=(1, 2))
            elif L > 1.2:
                t.limb(base, fwd * np.cos(el) + UP * np.sin(el), L * 0.45, 0.014 + 0.008 * L, 2,
                       droop=droop * 0.6, sides=3, segs=2, ao=(0.4, 0.6))
            t.card(spray, start, a, el - droop * 0.2, out * 1.06, droop=droop * 0.8, lift=lift,
                   roll=rng.normal(0, 0.13), width=1.28, fold=0.3, prio=0, phase=ph, res=(2, 3), root=base)
            if L > 1.0:  # side shoots spread the branch into a fan
                for side in (-1, 1):
                    f = rng.uniform(0.2, 0.45)
                    p = spine(base, a, el, L, droop, lift, 10)[0][int(f * 10)]
                    t.card(sprays[rng.integers(4)], p, a + side * rng.uniform(0.5, 0.8), el - droop * 0.5,
                           min(L * rng.uniform(0.42, 0.55), 1.7), droop=droop * 0.3, lift=lift * 0.7,
                           roll=side * rng.uniform(0.1, 0.4), width=1.05, prio=1, phase=ph, res=(1, 2))
            if (k + int(y * 3)) % 2:  # a hanging shoot, for body seen from the side
                p = spine(base, a, el, L, droop, lift, 10)[0][5]
                t.card(sprays[rng.integers(4)], p - UP * 0.05, a + rng.normal(0, 0.3), el - droop - 0.45,
                       min(L * 0.4, 1.2), lift=lift, roll=rng.choice([-1, 1]) * rng.uniform(1.1, 1.5),
                       prio=2, phase=ph, res=(1, 2))
        for k in range(2):  # short dark growth against the trunk
            a = az + k * np.pi + 0.5
            t.card(sprays[rng.integers(4)], t.axis(y - 0.1) + heading(a) * t.r_trunk(y) * 0.7, a,
                   rng.uniform(0.0, 0.7), min(t.crown(y) * 0.45, 1.3), roll=rng.uniform(-1.0, 1.0), width=1.3,
                   prio=2, res=(1, 2))
        y += spacing * (1.12 - 0.45 * s) * rng.uniform(0.9, 1.1)
    # leader: upright sprigs
    for h, L in ((height - 1.9 * young, 1.3 * young), (height - 1.3 * young, 1.05 * young), (height - 0.8 * young, 0.8 * young)):
        for k in range(3):
            t.card('fir_tip', t.axis(h), k * 2.1 + h, np.radians(55), L * 0.85, lift=0.25, width=1.1, prio=0,
                   res=(1, 2))
    for k in range(2):
        t.card('fir_tip', t.axis(height - 0.9 * young), k * np.pi / 2, np.radians(90), young, width=0.9, prio=0, res=(1, 1))
    if dead is None:
        dead_branches(t, 1.6, first + 1.0, int(first * 4.5), rmax * 0.45)
    elif dead:
        dead_branches(t, *dead)
    return t


class Thicket:
    """Young firs that stand so close that nobody sees through them."""

    def __init__(self, trees):
        self.trees = trees  # [tree, x, z]
        self.H = max(t.H for t, _, _ in trees)
        self.lod1_res, self.max_grow = (1, 2), 3.0

    def mesh(self, lod, grow=1.0, count=None):
        m = Mesh()
        whole = sum(t.H for t, _, _ in self.trees)
        for t, x, z in self.trees:
            one = t.mesh(lod, grow, None if count is None else int(count * t.H / whole))
            for mat, a in one.arrays().items():
                m.add(mat, a['pos'] + (x, 0, z), a['nrm'], a['uv'], a['col'], a['tri'])
        return m


def thicket(seed, stand):
    out = []
    for i, (x, z, height) in enumerate(stand):
        t = fir(height, height * 0.014, height * 0.07, height * 0.31, 4, height * 0.135, seed + i, 0.05 * (-1) ** i, floor=0.12, dead=(), foot=0)
        t.lod1_res = (1, 2)
        out.append([t, x, z])
    return Thicket(out)


def dead_branches(t, y0, y1, n, reach):
    """Bare broken limbs on the lower trunk."""
    rng = t.rng
    az = rng.random() * 6
    for i in range(n):
        y = y0 + (y1 - y0) * (i + rng.random()) / n
        az += 2.4 + rng.normal(0, 0.5)
        L = reach * rng.uniform(0.4, 1.15) * (0.55 + 0.45 * (y - y0) / (y1 - y0 + 1e-6))
        fwd = heading(az)
        base = t.axis(y) + fwd * t.r_trunk(y) * 0.85
        path = t.limb(base, fwd + UP * rng.uniform(-0.35, 0.2), L, 0.018 + 0.022 * min(L, 1.5),
                      1 if i % 5 == 0 and L > 1 else 2, droop=rng.uniform(0.1, 0.5), lift=rng.uniform(0, 0.7),
                      sides=4, segs=3, ao=(0.55, 0.85))
        if L > 0.6:
            for k in range(rng.integers(1, 3)):
                p = path[1 + k]
                t.limb(p, fwd * 0.5 + np.cross(fwd, UP) * rng.choice([-1, 1]) + UP * rng.uniform(-0.6, 0.4),
                       L * rng.uniform(0.2, 0.4), 0.011, 3, sides=3, segs=2)
        if i % 2 == 1 and L > 0.5 and y > 3.0:
            t.card('dead', path[1], az + rng.normal(0, 0.4), rng.uniform(-0.4, 0.0), L * 1.2,
                   droop=0.2, lift=0.3, roll=rng.uniform(-0.5, 0.5), width=1.1, prio=3, fold=0, res=(1, 2))


def pine(height, r0, first, rmax, n, seed, lean):
    t = Tree(seed, height, 'bark_pine')
    rng = t.rng
    t.first, t.floor = first, 2.7
    t.bend = np.array([lean, lean * 0.3, 0.3])
    s_of = lambda y: np.clip((y - first) / (height - first), 0, 1)
    t.crown = lambda y: rmax * np.sin(np.pi * (0.22 + 0.72 * s_of(y))) ** 0.8
    t.trunk(r0, 0.05, top=height - 0.9, flare=0.28, power=0.62)
    t.roots(r0, 5)
    az = rng.random() * 6
    sprays = ['pine_a', 'pine_b', 'pine_c']
    for i in range(n):
        s = (i + rng.random() * 0.7) / n
        y = first + (height - first - 1.4) * s
        az += 2.39996 + rng.normal(0, 0.4)
        L = t.crown(y) * rng.uniform(0.7, 1.2)
        fwd = heading(az)
        side = np.cross(fwd, UP)
        base = t.axis(y) + fwd * t.r_trunk(y) * 0.6
        el = np.radians(-8 + 45 * s + rng.normal(0, 9))
        path = t.limb(base, fwd * np.cos(el) + UP * np.sin(el), L * 0.82, t.r_trunk(y) * 0.38 + 0.015 * L,
                      1, droop=0.25 * (1 - s), lift=0.65, sides=5, segs=4, ao=(0.5, 0.75))
        ph = rng.random()
        # foliage pads: sprays fanned along the outer half of the limb
        for k, f in enumerate((1.0, 0.86, 0.86, 0.7, 0.7, 0.54, 0.54, 0.4)):
            j = f * 4
            p = path[int(j)] + (path[min(int(j) + 1, 4)] - path[int(j)]) * (j - int(j)) if f < 1 else path[-1]
            turn = 0.0 if k == 0 else (1 if k % 2 else -1) * rng.uniform(0.55, 1.25)
            size = min(L, 3.2) * rng.uniform(0.38, 0.52) * (1.0 if k < 3 else 0.85)
            t.card(sprays[rng.integers(3)], p - fwd * size * 0.18, az + turn, rng.uniform(0.0, 0.35), size,
                   lift=0.25, roll=rng.normal(0, 0.45), width=1.1, fold=0.3, prio=0 if k < 3 else 1, phase=ph,
                   root=base if k < 2 else None, limb_until=1)
        for k in range(5):  # upright sprays give the pad its body from the side
            p = path[2 + k % 3] + side * rng.uniform(-0.35, 0.35) * min(L, 2.5)
            t.card(sprays[rng.integers(3)], p - UP * 0.15, az + rng.uniform(-2, 2), rng.uniform(0.6, 1.2),
                   min(L, 3.0) * rng.uniform(0.3, 0.42), roll=rng.uniform(-1.5, 1.5), width=1.2, prio=2, phase=ph,
                   res=(1, 2))
    # rounded top
    for i in range(34):
        a = i * 2.4
        y = height - 2.2 + 1.3 * (i / 34) + rng.uniform(-0.2, 0.2)
        L = rng.uniform(1.0, 1.7) * (1.15 - 0.5 * i / 34)
        t.card(sprays[rng.integers(3)], t.axis(y), a, np.radians(15 + 55 * i / 34), L, lift=0.2,
               roll=rng.normal(0, 0.6), width=1.15, prio=0 if i % 2 else 1)
    dead_branches(t, first * 0.45, first + 1.0, 16, rmax * 0.55)
    return t


def sapling(height, n, seed):
    t = Tree(seed, height, 'bark_fir')
    rng = t.rng
    t.lod1_res = (1, 1)  # small and sparse: many flat cards keep the shape better than a few bent ones
    t.max_grow = 2.2
    t.first = height * 0.1
    t.bend = np.array([0.06 * height / 3, 0.03, 0.04])
    t.crown = lambda y: height * 0.27 * (1 - np.clip(y / height, 0, 1)) ** 0.8 + 0.1
    t.trunk(height * 0.018, 0.006, top=height * 0.93, flare=0.3)
    az = rng.random() * 6
    for i in range(n):
        s = ((i + rng.random() * 0.8) / n) ** 1.1
        y = height * (0.08 + 0.83 * s)
        az += 2.39996 + rng.normal(0, 0.25)
        L = t.crown(y) * rng.uniform(0.8, 1.2)
        el = np.radians(-4 + 45 * s + rng.normal(0, 7))
        fwd = heading(az)
        t.card('fir_tip', t.axis(y), az, el, L * 1.1, droop=0.15, lift=0.45, roll=rng.normal(0, 0.35),
               width=1.2, prio=0, fold=0.25, res=(1, 2))
        if L > 0.4:  # side and under shoots along the same branch
            for k in (-1, 1):
                t.card('fir_tip', t.axis(y) + fwd * L * 0.25, az + k * rng.uniform(0.6, 1.0), el - 0.15,
                       L * 0.62, lift=0.35, roll=k * rng.uniform(0.2, 1.2), width=1.15, prio=1, fold=0.2, res=(1, 2))
    for k in range(4):
        t.card('fir_tip', t.axis(height * 0.74), k * 1.6, np.radians(68), height * 0.2, prio=0, res=(1, 2))
    for k in range(2):
        t.card('fir_tip', t.axis(height * 0.76), k * np.pi / 2, np.radians(90), height * 0.24, width=0.85, prio=0, res=(1, 1))
    return t


def snag(seed):
    t = Tree(seed, 16.0, 'bark_fir')
    t.keep_limbs = True  # they are its whole silhouette
    rng = t.rng
    t.first = 30
    t.bend = np.array([0.7, -0.3, 0.2])
    t.trunk(0.38, 0.1, top=10.4, flare=0.3, jag=0.9)
    t.roots(0.38, 5)
    for y, a, L, r in ((4.2, 0.4, 2.3, 0.11), (5.9, 3.5, 1.1, 0.1), (6.8, 5.1, 2.9, 0.13), (8.1, 1.9, 1.7, 0.09),
                       (9.2, 4.0, 1.3, 0.07), (9.8, 0.9, 0.8, 0.05)):
        fwd = heading(a)
        path = t.limb(t.axis(y) + fwd * t.r_trunk(y) * 0.6, fwd + UP * rng.uniform(0.0, 0.6), L, r, 1,
                      droop=rng.uniform(0.2, 0.6), lift=rng.uniform(0.5, 1.2), sides=5, segs=4, ao=(0.6, 0.95))
        for k in range(rng.integers(2, 4)):
            twig = t.limb(path[1 + k], fwd * 0.4 + np.cross(fwd, UP) * rng.choice([-1, 1]) + UP * rng.uniform(-0.3, 0.8),
                          L * rng.uniform(0.25, 0.5), r * 0.33, 2, droop=rng.uniform(0, 0.6), lift=0.7, sides=4, segs=4)
            t.limb(twig[2], fwd + UP * rng.uniform(-0.8, 0.8), L * 0.18, r * 0.14, 3, lift=0.6, sides=3, segs=3)
        t.card('dead', path[2], a + rng.uniform(-0.8, 0.8), rng.uniform(-0.3, 0.5), L * 0.7,
               lift=0.3, roll=rng.uniform(-1.4, 1.4), width=1.1, fold=0, res=(1, 2))
    for i in range(5):  # splinters standing up from the break
        a = i * 1.3 + 0.2
        p = t.axis(10.1) + heading(a) * t.r_trunk(10.1) * 0.6
        t.limb(p, UP + heading(a) * 0.12, rng.uniform(0.5, 1.3), 0.06, 1, sides=3, segs=2, ao=(0.7, 1.0))
    dead_branches(t, 1.2, 8.5, 20, 0.9)
    return t


KITS = {
    'fir_a': lambda: fir(24.0, 0.52, 5.0, 4.1, 7, 1.05, 11, 0.35),
    'fir_b': lambda: fir(17.0, 0.34, 3.9, 3.1, 7, 0.82, 23, -0.2),
    'fir_old': lambda: fir(31.0, 0.80, 9.6, 5.3, 8, 1.42, 61, 0.25, floor=7.0, dead=(4.6, 9.4, 13, 1.7), foot=8),
    'thicket': lambda: thicket(71, ((0.0, 0.0, 5.4), (1.45, 0.75, 4.3), (-1.25, 1.0, 4.7), (0.15, -1.5, 3.5))),
    'pine_a': lambda: pine(26.0, 0.50, 14.0, 5.0, 31, 5, 0.5),
    'pine_b': lambda: pine(20.0, 0.36, 11.0, 4.0, 30, 17, 2.3),
    'sapling_a': lambda: sapling(3.5, 112, 31),
    'sapling_b': lambda: sapling(1.4, 80, 37),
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


def make_lods(tree, limits, tex):
    lods = [tree.mesh(0).arrays()]
    for lod in (1, 2):
        wood = tree.mesh(lod, count=0).triangles()
        near_tris = sum(len(a['tri']) for a in lods[0].values())
        budget = min(limits[lod], max(int(near_tris * (0.4 if lod == 1 else 0.12)), [200, 90][lod - 1]))
        per = 2 * tree.lod1_res[0] * tree.lod1_res[1] if lod == 1 else 2
        count = int((budget - wood) // per)
        px, level = (320, 2) if lod == 1 else (128, 3)
        want = coverage(lods[0], tex, tree.H, px, level)
        lo, hi = 0.4, tree.max_grow
        for _ in range(7):
            mid = (lo + hi) / 2
            got = coverage(tree.mesh(lod, mid, count).arrays(), tex, tree.H, px, level)
            lo, hi = (mid, hi) if got < want else (lo, mid)
        arrays = tree.mesh(lod, mid, count).arrays()
        print(f'  LOD{lod}: grow {mid:.2f} coverage {coverage(arrays, tex, tree.H, px, level) / want:.2f} of LOD0')
        lods.append(arrays)
    return lods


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
            albedo[y:y + 512, x:x + 256, :3] = pad(c, solid).astype(np.uint8)
            albedo[y:y + 512, x:x + 256, 3] = np.clip(cov / 4 * 1.25 * 255, 0, 255).astype(np.uint8)
            normal[y:y + 512, x:x + 256] = ((pad(n, solid) * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)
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
        limits = LIMITS[kit.split('_')[0]]
        tree = make()
        lods = make_lods(tree, limits, tex)
        counts = [sum(len(a['tri']) for a in l.values()) for l in lods]
        objects = [(f'{kit}_LOD{i}', a) for i, a in enumerate(lods)]
        if kit != 'sapling_b' and kit != 'sapling_a':
            objects.append((f'{kit}_COL', collision(tree)))
        export(kit, objects)
        top = max(a['pos'][:, 1].max() for a in lods[0].values())
        print(kit, 'tris', counts, 'limits', limits, f'height {top:.1f}')
        lod0s[kit] = lods[0]
    if not only:
        far_atlas(lod0s, tex)


if __name__ == "__main__":
    main()
