"""Broadleaf trees, hedge, bush, crops and meadow plants (LOD0-2, trunk collision) and the far
pictures of the four big broadleaf trees. Built from the atlas of tools/leaves.py (run that first).
Run: python3 /home/claude/work/hh/bl.py - tools/green.py [kit ...]
"""
import json, os, sys
import numpy as np
from PIL import Image

sys.path.insert(0, 'tools')
import trees
from trees import Mesh, Tree, UP, unit, grid_tris, draw, side_view, export, make_lods
from cards import ART, SRC, pad

CARDS = json.load(open(f'{SRC}/green_cards.json'))
trees.CARDS = CARDS  # the trunks take their opaque LOD2 bark patch from our atlas
FAR_ROWS = ('linden', 'oak', 'birch', 'willow')


def vec(azimuth, elev=0.0):
    return np.array([np.cos(azimuth) * np.cos(elev), np.sin(elev), np.sin(azimuth) * np.cos(elev)])


def add_card(mesh, pos, nrm, name, ao, wind, phase, flip_u=False):
    """pos and nrm are (rows+1, cols+1, 3) from the card's foot to its tip."""
    nv, nu = pos.shape[0] - 1, pos.shape[1] - 1
    u0, v0, u1, v1 = CARDS[name]['uv']
    if flip_u:
        u0, u1 = u1, u0
    uv = np.stack(np.broadcast_arrays(np.linspace(u0, u1, nu + 1)[None, :],
                                      np.linspace(v1, v0, nv + 1)[:, None]), -1)
    colour = np.ones((nv + 1, nu + 1, 4))
    colour[..., 0] = np.clip(ao, 0.35, 1)
    colour[..., 1] = np.clip(wind, 0, 1)
    colour[..., 2] = phase
    tris = grid_tris(nv, nu)
    a, b, d = (pos.reshape(-1, 3)[tris[:, k]] for k in range(3))
    flip = (np.cross(b - a, d - a) * nrm.reshape(-1, 3)[tris].sum(1)).sum(1) < 0
    tris[flip] = tris[flip][:, ::-1]
    mesh.add('leaves', pos.reshape(-1, 3), nrm.reshape(-1, 3), uv.reshape(-1, 2), colour.reshape(-1, 4), tris)


# ---------------------------------------------------------------- trees

class Broad(Tree):
    """A crown of separate leaf clumps on a skeleton of limbs."""

    def __init__(self, seed, height, bark, first):
        super().__init__(seed, height, bark)
        self.first = first
        self.lod1_res = (1, 1)
        self.max_grow = 6.0
        self.floor = 0.05
        self.centre = np.array([0.0, (first + height) / 2, 0.0])
        self.radii = np.array([height / 2, (height - first) / 2, height / 2])
        self.clumps, self.fruit = [], []
        self.trunk_path, self.trunk_r = None, None

    def stem(self, pts, radii, sides):
        self.trunk_path, self.trunk_r = np.array(pts, float), np.array(radii, float)
        self.r_trunk = lambda y: float(np.interp(y, self.trunk_path[:, 1], self.trunk_r))
        self.tube(self.trunk_path, self.trunk_r, sides, 0, phase=0.0)

    def stem_at(self, y):
        p = self.trunk_path
        return np.array([np.interp(y, p[:, 1], p[:, 0]), y, np.interp(y, p[:, 1], p[:, 2])])

    def bough(self, a, b, r0, r1, rank, rise=0.0, sides=5, segs=4, wob=0.08):
        """A crooked limb from a to b, bowed upwards by `rise`."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        t = np.linspace(0, 1, segs + 1)[:, None]
        L = np.linalg.norm(b - a)
        path = a + (b - a) * t + UP * (rise * L * np.sin(np.pi * t))
        path[1:-1] += self.rng.normal(0, wob * L / segs * 2, (segs - 1, 3))
        self.tube(path, r0 + (r1 - r0) * t[:, 0] ** 0.8, sides, rank,
                  (self.sway(a[1]), self.sway(b[1]) + 0.1), (0.75 if rank < 2 else 0.6, 0.45))
        return path

    def leaves(self, name, base, direction, side, length, centre, phase, prio, fold=0.2, res=(1, 2), droop=0.0):
        self.cards.append(dict(name=name, base=np.asarray(base, float), d=unit(np.asarray(direction, float)),
                               s=unit(np.asarray(side, float)), L=length, centre=np.asarray(centre, float),
                               phase=phase, prio=prio, fold=fold, res=res, droop=droop, az=self.rng.random(),
                               roll=0.0, root=None, limb_until=0))

    def clump(self, centre, rc, names, count, size, droop=0.25, flat=0.75, facing=False):
        """`count` sprays radiating from a clump of radius rc."""
        rng = self.rng
        centre = np.asarray(centre, float)
        phase = rng.random()
        out = unit((centre - self.centre) / self.radii)
        for i in range(count):
            # spread the sprays evenly over the clump (golden spiral), leaning to the outside of the crown
            h = 1 - 2 * (i + 0.5) / count
            a = i * 2.39996 + phase * 6
            u = np.array([np.cos(a) * np.sqrt(1 - h * h), h * flat, np.sin(a) * np.sqrt(1 - h * h)])
            d = unit(u + out * 0.45 - UP * droop + rng.normal(0, 0.2, 3))
            side = unit(np.cross(d, UP) + rng.normal(0, 0.05, 3))
            roll = rng.normal(0, 0.75)
            face = np.cross(side, d)
            side = side * np.cos(roll) + face * np.sin(roll)
            if facing:  # rise steeply and turn the upper side away from the middle
                d = unit(u * 0.6 + out * 0.3 + UP * 0.7 + rng.normal(0, 0.15, 3))
                side = unit(np.cross(d, unit(u + out * 0.5) * (1, 0.2, 1) + rng.normal(0, 0.15, 3)))
            L = size * rng.uniform(0.8, 1.2)
            base = centre + unit(u) * rc * rng.uniform(0.15, 0.75) * np.array([1, flat, 1]) - d * L * 0.3
            self.leaves(names[rng.integers(len(names))], base, d, side, L, centre, phase, i % 3, droop=droop * 0.3)

    def mesh_card(self, mesh, c, nu, nv, grow):
        info = CARDS[c['name']]
        sw, sl = info['size']
        g = max(grow, 0.3) ** 0.5
        L = c['L'] * g
        W = c['L'] * sw / sl * g
        d, s = c['d'], c['s']
        face = unit(np.cross(s, d))
        s2 = s * np.cos(c['roll']) + face * np.sin(c['roll'])
        face = unit(np.cross(s2, d))
        if face[1] < 0:
            face = -face
        t = np.linspace(0, 1, nv + 1)[:, None, None]
        x = np.linspace(-1, 1, nu + 1)[None, :, None]
        start = c['base'] - d * (L - c['L']) * 0.5
        pos = (start + d * L * t - UP * c['droop'] * L * t ** 2 + s2 * x * W / 2
               - face * np.abs(x) * c['fold'] * W / 2 * (nu > 1))
        pos[..., 1] = np.maximum(pos[..., 1], self.floor)
        out = unit((pos - self.centre) / self.radii)
        local = unit(pos - c['centre'])
        nrm = unit(out * 0.55 + local * 0.4 + face * 0.3 + UP * 0.25)
        depth = np.linalg.norm((pos - self.centre) / self.radii, axis=-1)
        near = np.clip((pos - c['centre']) @ unit(c['centre'] - self.centre + UP * 0.5) / (L * 0.8) * 0.5 + 0.5, 0, 1)
        ao = 0.36 + 0.64 * np.clip((depth - 0.35) / 0.65, 0, 1) * 0.75 + 0.2 * near
        w0 = self.sway(c['base'][1])
        wind = w0 + (1 - w0) * (t[..., 0] ** 1.3 * 0.85 + 0.1 * np.abs(x[..., 0]))
        add_card(mesh, pos, nrm, c['name'], np.broadcast_to(ao, pos.shape[:2]),
                 np.broadcast_to(wind, pos.shape[:2]), c['phase'], c['phase'] * 13 % 1 > 0.5)

    def mesh(self, lod, grow=1.0, count=None):
        trunk = next((t for t in self.tubes if t['rank'] == 0), None)
        if lod == 2 and trunk:  # the few rings kept at this level: foot, breast height, fork
            old = trunk['path'], trunk['r']
            ys = np.concatenate([np.linspace(-0.4, 0.9, 5)[:-1], np.linspace(0.9, self.first + 1.5, 5),
                                 [self.trunk_path[-1, 1]]])
            trunk['path'] = np.array([self.stem_at(y) for y in ys])
            trunk['r'] = np.array([self.r_trunk(y) for y in ys])
            m = super().mesh(lod, grow, count)
            trunk['path'], trunk['r'] = old
        else:
            m = super().mesh(lod, grow, count)
        if count != 0:
            for p, r, ph in self.fruit if lod == 0 else []:
                self.apple(m, p, r, ph)
        return m

    def apple(self, mesh, p, r, phase):
        g = (1 + 5 ** 0.5) / 2
        pts = unit(np.array([(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g),
                             (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)], float))
        tri = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
                        (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5),
                        (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)])
        u0, v0, u1, v1 = CARDS['apple_patch']['uv']
        uv = np.stack([u0 + (u1 - u0) * (pts[:, 0] * 0.45 + 0.5), v0 + (v1 - v0) * (0.5 - pts[:, 1] * 0.45)], -1)
        colour = np.tile([0.9, self.sway(p[1]) + 0.3, phase, 1.0], (12, 1))
        mesh.add('leaves', p + pts * r * (1, 0.9, 1), pts, uv, colour, tri)


def shell(rng, centre, radii, n, inner=0.6, outer=0.82, low=-0.75):
    """n points spread over an ellipsoid shell (golden spiral), from height `low` upwards."""
    out = []
    a0 = rng.random() * 6
    for i in range(n):
        h = low + (1 - low) * (i + 0.5) / n
        a = a0 + i * 2.39996
        u = np.array([np.cos(a) * np.sqrt(1 - h * h), h, np.sin(a) * np.sqrt(1 - h * h)])
        out.append(centre + u * radii * rng.uniform(inner, outer))
    return np.array(out)


def skeleton(t, points, forks, limb_r, fork_y, rise=0.12):
    """Heavy limbs from the trunk; each serves the clumps in its sector of the crown."""
    rng = t.rng
    az = np.arctan2(points[:, 2], points[:, 0])
    a0 = rng.random() * 6
    sector = np.floor(((az - a0) % (2 * np.pi)) / (2 * np.pi / forks)).astype(int) % forks
    for s in range(forks):
        group = points[sector == s]
        if not len(group):
            continue
        mid = group.mean(0)
        y = fork_y[0] + (fork_y[1] - fork_y[0]) * ((s * 0.618) % 1)
        start = t.stem_at(y)
        knee = start + (mid - start) * 0.62
        limb = t.bough(start, knee, limb_r, limb_r * 0.45, 1, rise, 6, 5)
        for k, p in enumerate(group):
            j = 2 + k % 3
            r = limb_r * (0.62 - 0.1 * j)
            end = p + (start - p) * 0.08
            t.bough(limb[j], end, r, 0.025, 2 if k % 3 else 1, 0.08, 4 if r > 0.09 else 3, 3)


def card_count(t, budget):
    wood = t.mesh(0, count=0).triangles()
    return (budget - wood - 20 * len(t.fruit)) // 4


def crowned(t, points, rc, names, size, budget, **kw):
    count = card_count(t, budget) // len(points)
    for p in points:
        t.clump(p, rc * t.rng.uniform(0.85, 1.2), names, count, size, **kw)


def linden():
    t = Broad(7, 15.0, 'bark_oak', 3.0)
    rng = t.rng
    t.centre, t.radii = np.array([0.1, 8.9, 0.0]), np.array([7.0, 5.7, 6.8])
    t.stem([(0, -0.4, 0), (0, 0, 0), (0, 0.25, 0), (0.02, 0.7, 0), (0.06, 1.8, 0.02), (0.02, 2.7, 0.04),
            (0.0, 3.6, 0), (0.15, 5.5, -0.1), (0.05, 8.5, 0.1), (0.2, 11.5, 0)],
           [1.05, 0.98, 0.87, 0.78, 0.72, 0.72, 0.62, 0.44, 0.22, 0.04], 14)
    t.roots(0.64, 8)
    pts = np.concatenate([shell(rng, t.centre, t.radii, 46, 0.68, 0.84, -0.72),
                          shell(rng, t.centre, t.radii, 14, 0.25, 0.5, -0.5)])
    skeleton(t, pts, 7, 0.37, (2.1, 3.5))
    crowned(t, pts, 1.25, ['linden_a', 'linden_b'], 1.3, 7960, droop=0.3)
    return t


def oak():
    t = Broad(19, 13.0, 'bark_oak', 3.2)
    rng = t.rng
    t.centre, t.radii = np.array([0.0, 8.1, 0.0]), np.array([5.6, 5.0, 5.3])
    t.stem([(0, -0.4, 0), (0, 0, 0), (0, 0.25, 0), (0.03, 0.8, 0), (0.12, 2.2, 0.05), (0.05, 3.5, 0.1),
            (-0.2, 5.5, 0.0), (0.1, 8.0, -0.15), (0.0, 10.8, 0)],
           [0.78, 0.62, 0.5, 0.44, 0.4, 0.36, 0.27, 0.16, 0.04], 12)
    t.roots(0.48, 6)
    pts = np.concatenate([shell(rng, t.centre, t.radii, 30, 0.6, 0.92, -0.65),
                          shell(rng, t.centre, t.radii, 9, 0.2, 0.5, -0.4)])
    skeleton(t, pts, 6, 0.21, (2.7, 5.5), 0.06)
    crowned(t, pts, 1.0, ['oak_a', 'oak_b'], 1.2, 6470, droop=0.15)
    return t


def birch():
    t = Broad(5, 12.0, 'bark_birch', 3.4)
    rng = t.rng
    t.centre, t.radii = np.array([0.25, 8.0, 0.1]), np.array([2.7, 4.4, 2.6])
    t.stem([(0, -0.35, 0), (0, 0, 0), (0, 0.3, 0), (0.03, 1.2, 0), (0.1, 3.0, 0.02), (0.2, 5.0, 0.06),
            (0.22, 7.0, 0.1), (0.3, 9.0, 0.08), (0.34, 11.4, 0.1)],
           [0.27, 0.2, 0.165, 0.15, 0.135, 0.11, 0.085, 0.05, 0.012], 10)
    pts = []
    for i in range(30):
        s = (i + rng.random() * 0.6) / 30
        y = 4.2 + 6.9 * s
        a = i * 2.39996 + rng.normal(0, 0.3)
        reach = 2.3 * np.sin(np.pi * (0.2 + 0.7 * s)) * rng.uniform(0.65, 1.1)
        start = t.stem_at(y - 0.5)
        end = start + vec(a) * reach + UP * (0.55 + 0.3 * s)
        t.bough(start, end, t.r_trunk(y) * 0.42, 0.012, 1 if i % 3 == 0 else 2, 0.22, 3, 3)
        pts.append(end - UP * 0.15)
    pts.append(t.stem_at(11.3))
    crowned(t, np.array(pts), 0.55, ['birch_a', 'birch_b'], 0.95, 4970, droop=0.75, flat=1.0)
    return t


def apple():
    t = Broad(33, 4.8, 'bark_oak', 1.5)
    rng = t.rng
    t.centre, t.radii = np.array([0.0, 3.15, 0.0]), np.array([2.6, 1.75, 2.4])
    t.stem([(0, -0.3, 0), (0, 0, 0), (0, 0.15, 0), (0.06, 0.5, -0.02), (0.02, 0.95, 0.07), (-0.1, 1.35, 0.03),
            (-0.04, 2.1, -0.05), (0.1, 2.9, 0.0), (0.05, 3.9, 0.05)],
           [0.36, 0.27, 0.21, 0.18, 0.17, 0.18, 0.11, 0.07, 0.025], 9)
    pts = np.concatenate([shell(rng, t.centre, t.radii, 17, 0.62, 0.85, -0.6),
                          shell(rng, t.centre, t.radii, 4, 0.15, 0.4, -0.2)])
    skeleton(t, pts, 4, 0.12, (1.15, 1.7), 0.05)
    for p in pts[:17]:  # apples hang under the outer clumps
        for k in range(1 + (rng.random() < 0.5)):
            u = unit((p - t.centre) / t.radii)
            q = p + u * rng.uniform(0.35, 0.6) + rng.normal(0, 0.22, 3) - UP * 0.2
            t.fruit.append((q, rng.uniform(0.045, 0.058), rng.random()))
    crowned(t, pts, 0.55, ['apple_a'] * 5 + ['apple_b'], 0.74, 3960, droop=0.2)
    return t


def willow():
    t = Broad(41, 9.0, 'bark_oak', 2.0)
    rng = t.rng
    t.centre, t.radii = np.array([0.0, 5.3, 0.0]), np.array([4.3, 3.7, 4.1])
    t.stem([(0, -0.4, 0), (0, 0, 0), (0, 0.25, 0), (0.08, 0.8, 0), (0.22, 1.8, 0.05), (0.3, 2.7, 0.08),
            (0.2, 4.2, 0), (0.1, 6.0, 0)],
           [0.72, 0.56, 0.45, 0.4, 0.38, 0.42, 0.18, 0.06], 12)
    t.roots(0.42, 6)
    tops = shell(rng, t.centre, t.radii, 26, 0.55, 0.85, 0.05)
    skeleton(t, tops, 6, 0.2, (2.3, 3.0), 0.25)
    wood = t.mesh(0, count=0).triangles()
    cards = (5480 - wood) // 4
    hanging = int(cards * 0.62)
    for i in range(hanging):  # curtains from the outer half of each clump
        p = tops[i % len(tops)]
        out = unit((p - t.centre) * (1, 0, 1) + rng.normal(0, 0.4, 3) * (1, 0, 1))
        base = p + out * rng.uniform(0.1, 1.1) + UP * rng.uniform(-0.2, 0.5)
        L = min(rng.uniform(1.4, 3.4), base[1] - rng.uniform(0.6, 2.2))
        d = unit(-UP + out * rng.uniform(0.0, 0.22))
        side = np.cross(out, UP) + out * rng.normal(0, 0.6)
        t.leaves(['willow_a', 'willow_b'][i % 2], base, d, side, L, p - UP * 1.0, (i % len(tops)) * 0.37 % 1,
                 0 if i % 3 else 1, fold=0.15, res=(1, 2))
    per = (cards - hanging) // len(tops)
    for p in tops:
        t.clump(p, 0.9, ['willow_a', 'willow_b'], per, 1.35, droop=0.55)
    return t


def bush():
    t = Broad(57, 1.6, 'bark_oak', 0.6)
    rng = t.rng
    t.centre, t.radii = np.array([0.0, 0.75, 0.0]), np.array([0.95, 0.85, 0.9])
    for i in range(5):
        a = i * 1.3 + rng.random()
        t.tube([vec(a) * 0.05 - UP * 0.1, vec(a) * 0.2 + UP * 0.5, vec(a) * rng.uniform(0.35, 0.6) + UP * 1.1],
               [0.03, 0.022, 0.008], 3, 1, (0, 0.3), (0.5, 0.45))
    pts = shell(rng, t.centre, t.radii, 11, 0.45, 0.68, -0.55)
    pts = np.concatenate([pts, [t.centre]])
    wood = t.mesh(0, count=0).triangles()
    per = (590 - wood) // 4 // len(pts)
    for p in pts:
        t.clump(p, 0.28, ['hazel'], per, 0.66, facing=True)
    return t


def wood_to_leaves(arrays):
    """Bush and hedge stems use the opaque bark patch, so that they draw as one material."""
    if 'bark_oak' not in arrays:
        return arrays
    bark = arrays.pop('bark_oak')
    u0, v0, u1, v1 = CARDS['bark_oak_patch']['uv']
    bark['uv'] = np.stack([u0 + (u1 - u0) * np.abs(bark['uv'][:, 0] % 2 - 1),
                           v0 + (v1 - v0) * np.abs(bark['uv'][:, 1] % 2 - 1)], -1)
    if 'leaves' not in arrays:
        arrays['leaves'] = bark
        return arrays
    leaf = arrays['leaves']
    bark['tri'] = bark['tri'] + len(leaf['pos'])
    arrays['leaves'] = {k: np.concatenate([leaf[k], bark[k]]) for k in leaf}
    return arrays


def hedge_mesh(n, size, seed, stems):
    """A 3 m run of hawthorn along X. Everything is jittered around an even spread, so that pieces
    set end to end show no seam."""
    rng = np.random.default_rng(seed)
    m = Mesh()
    u0, v0, u1, v1 = CARDS['bark_oak_patch']['uv']
    for i in range(stems):
        x = -1.5 + 3.0 * (i + 0.5) / stems + rng.uniform(-0.15, 0.15)
        z = rng.uniform(-0.15, 0.15)
        for k, a in enumerate((0.0, 2.1, 4.2)):
            b = a + 2.1
            foot, top = np.array([x, -0.2, z]), np.array([x + rng.uniform(-0.25, 0.25), 1.15, z])
            ring = [vec(a), vec(b)]
            pos = np.array([foot + ring[0] * 0.04, foot + ring[1] * 0.04, top + ring[0] * 0.012, top + ring[1] * 0.012])
            m.add('leaves', pos, np.array(ring * 2), np.array([(u0, v1), (u1, v1), (u0, v0), (u1, v0)]),
                  np.tile([0.35, 0.1, 0.0, 1], (4, 1)), np.array([[0, 2, 1], [1, 2, 3]]))
    info = CARDS['hawthorn']
    aspect = info['size'][0] / info['size'][1]
    for i in range(n):
        kind = i % 10
        x = -1.5 + 3.0 * ((i * 0.618034) % 1) + rng.uniform(-0.08, 0.08)
        L = size * rng.uniform(0.8, 1.2)
        W = L * aspect * 0.9
        x = np.clip(x, -1.5 + W * 0.2, 1.5 - W * 0.2)
        side = 1 if i % 2 else -1
        if kind < 4:  # upper faces
            base = np.array([x, rng.uniform(0.35, 1.05), side * rng.uniform(0.08, 0.3)])
            d = unit(np.array([rng.normal(0, 0.8), rng.uniform(0.3, 1.0), side * rng.uniform(0.15, 0.55)]))
        elif kind < 7:  # foot: sprays hanging outwards and down, so that no bare stems show
            base = np.array([x, rng.uniform(0.4, 0.8), side * rng.uniform(0.05, 0.25)])
            d = unit(np.array([rng.normal(0, 0.8), rng.uniform(-1.0, -0.35), side * rng.uniform(0.2, 0.55)]))
            L *= 1.1
        elif kind < 9:  # ragged top
            base = np.array([x, rng.uniform(0.85, 1.15), rng.uniform(-0.3, 0.3)])
            d = unit(np.array([rng.normal(0, 0.4), 1.0, rng.normal(0, 0.45)]))
        else:  # dark heart
            base = np.array([x, rng.uniform(-0.15, 0.4), rng.uniform(-0.1, 0.1)])
            d = unit(np.array([rng.normal(0, 0.3), 1.0, rng.normal(0, 0.1)]))
            L *= 1.3
        side_v = unit(np.cross(d, (0, 0, 1.0 if base[2] >= 0 else -1.0)) if kind < 7 else np.cross(d, vec(rng.random() * 6)))
        t = np.array([0.0, 1.0])[:, None, None]
        xs = np.array([-1.0, 1.0])[None, :, None]
        pos = base + d * L * t + side_v * xs * W / 2
        pos[..., 0] = np.clip(pos[..., 0], -1.7, 1.7)
        pos[..., 1] = np.clip(pos[..., 1], 0.02, 1.72)
        pos[..., 2] = np.clip(pos[..., 2], -0.56, 0.56)
        away = pos - np.array([0, 0.75, 0])
        away[..., 0] = 0
        nrm = unit(unit(away) * 0.8 + UP * 0.35 + np.array([0, 0, 0.25]) * np.sign(base[2] + 1e-3))
        depth = np.clip(np.abs(pos[..., 2]) / 0.48, 0, 1)
        ao = 0.35 + 0.4 * depth + 0.3 * np.clip((pos[..., 1] - 0.3) / 1.2, 0, 1) - (0.2 if kind == 9 else 0)
        add_card(m, pos, nrm, 'hawthorn', ao, 0.1 + 0.75 * pos[..., 1] / 1.7 * t[..., 0] + 0.1, rng.random(), i % 3 == 0)
    return m.arrays()


# ---------------------------------------------------------------- low plants

def upright(m, rng, name, foot, yaw, width, height, lean=0.0, bend=0.0, segs=1, ao=(0.45, 1.0), sway=0.8,
            phase=None):
    """A card standing on `foot`, facing `yaw`, leaning `lean` radians towards its front."""
    front, side = vec(yaw), vec(yaw + np.pi / 2)
    t = np.linspace(0, 1, segs + 1)
    angle = lean + bend * t
    step = np.stack([np.sin(a) * front + np.cos(a) * UP for a in (angle[:-1] + angle[1:]) / 2])
    spine = np.concatenate([[np.zeros(3)], np.cumsum(step, 0)]) * height / segs + foot
    pos = spine[:, None] + side * np.array([-0.5, 0.5])[None, :, None] * width
    nrm = np.broadcast_to(unit(UP * 0.85 + front * 0.4), pos.shape)
    a = (ao[0] + (ao[1] - ao[0]) * np.clip(t * 1.5, 0, 1))[:, None] * np.ones((1, 2))
    add_card(m, pos, nrm, name, a, (t ** 1.3 * sway)[:, None] * np.ones((1, 2)),
             rng.random() if phase is None else phase, rng.random() < 0.5)


def lying(m, rng, name, centre, width, depth, yaw, tilt, ao=1.0, sway=0.8):
    """A nearly level card, for crops seen from above."""
    a, b = vec(yaw), vec(yaw + np.pi / 2)
    t = np.array([-0.5, 0.5])[:, None, None]
    x = np.array([-0.5, 0.5])[None, :, None]
    pos = centre + a * t * depth + b * x * width + UP * t * depth * np.sin(tilt)
    nrm = np.broadcast_to(UP, pos.shape)
    add_card(m, pos, nrm, name, np.full((2, 2), ao), np.full((2, 2), sway), rng.random())


def wheat(lod):
    rng = np.random.default_rng(3)
    m = Mesh()
    nx, nz = [(6, 6), (4, 4), (2, 2)][lod]
    tops = [(3, 4), (2, 2), (1, 2)][lod]
    for i in range(nx):
        for j in range(nz):
            foot = np.array([(i + 0.5 + rng.uniform(-0.3, 0.3)) / nx - 0.5, -0.03,
                             (j + 0.5 + rng.uniform(-0.3, 0.3)) / nz - 0.5])
            yaw = (i + 2 * j) % 4 * np.pi / 4 + rng.uniform(-0.3, 0.3)
            upright(m, rng, ['wheat_a', 'wheat_b'][(i + j) % 2], foot, yaw, [0.42, 0.55, 0.9][lod],
                    rng.uniform(0.95, 1.1), rng.uniform(-0.12, 0.12), ao=(0.4, 1.0), sway=0.75)
    for i in range(tops[0]):
        for j in range(tops[1]):
            centre = np.array([(i + 0.5) / tops[0] - 0.5 + rng.uniform(-0.08, 0.08), rng.uniform(0.79, 0.87),
                               (j + 0.5) / tops[1] - 0.5 + rng.uniform(-0.08, 0.08)])
            size = [0.46, 0.62, 0.85][lod]
            lying(m, rng, 'wheat_top', centre, size, size, rng.random() * 6, rng.uniform(-0.2, 0.2), 0.95, 0.7)
    return m.arrays()


def clumped(seed, names, cards, radius, width, height, segs, lean=(0.05, 0.45), bend=0.0, ao=(0.45, 1.0), sway=0.85):
    """Cards spread round a clump, each facing outwards and leaning out."""
    rng = np.random.default_rng(seed)
    m = Mesh()
    for i in range(cards):
        a = i * 2.39996 + rng.uniform(-0.2, 0.2)
        r = radius * np.sqrt((i + 0.5) / cards)
        k = r / radius
        foot = vec(a) * r - UP * 0.02
        yaw = a + rng.uniform(-0.6, 0.6)
        upright(m, rng, names[i % len(names)], foot, yaw, width * rng.uniform(0.85, 1.15),
                height * rng.uniform(0.7, 1.12) * (1 - 0.12 * k), lean[0] + (lean[1] - lean[0]) * k,
                bend * rng.uniform(0.5, 1.5), segs, ao, sway)
    return m.arrays()


def herbs(lod):
    rng = np.random.default_rng(9)
    m = Mesh()
    n, segs = [(22, 2), (16, 1), (5, 1)][lod]
    for i in range(n):
        x = -0.5 + (i + 0.5) / n + rng.uniform(-0.02, 0.02)
        w = [0.3, 0.34, 0.55][lod]
        x = np.clip(x, -0.55 + w / 2, 0.55 - w / 2)
        foot = np.array([x, -0.02, (i % 3 - 1) * 0.07 + rng.uniform(-0.03, 0.03)])
        yaw = np.pi / 2 * (1 if i % 2 else -1) + rng.uniform(-0.7, 0.7) + (np.pi / 2 if i % 5 == 0 and lod < 2 else 0)
        upright(m, rng, 'herbs', foot, yaw, w, rng.uniform(0.28, 0.38), rng.uniform(0.0, 0.35), 0.3, segs, (0.5, 1.0), 0.5)
    return m.arrays()


def cabbage(lod):
    rng = np.random.default_rng(12)
    m = Mesh()
    u0, v0, u1, v1 = CARDS['cabbage']['uv']
    if lod < 2:  # the head: a squat ball wrapped in two half leaves
        sides, rings = [(6, 3), (4, 2)][lod]
        a = np.linspace(0, 2 * np.pi, sides + 1)
        e = np.array([[-1.15, -0.15, 0.75, 1.5], [-1.1, 0.25, 1.5]][lod])
        n = np.stack([np.cos(e)[:, None] * np.cos(a)[None, :], np.sin(e)[:, None] * np.ones((1, sides + 1)),
                      np.cos(e)[:, None] * np.sin(a)[None, :]], -1)
        pos = n * (0.13, 0.125, 0.13) + (0, 0.125, 0)
        # inside the leaf's opaque middle
        uu = u0 + (u1 - u0) * (0.25 + 0.5 * np.abs(1 - (a / np.pi) % 2))
        vv = v1 + (v0 - v1) * (0.2 + 0.55 * np.linspace(0, 1, rings + 1))
        uv = np.stack(np.broadcast_arrays(uu[None, :], vv[:, None]), -1)
        colour = np.ones((rings + 1, sides + 1, 4))
        colour[..., 0] = np.linspace(0.55, 1, rings + 1)[:, None]
        colour[..., 1], colour[..., 2] = 0.05, 0.3
        tri = grid_tris(rings, sides)[:, ::-1]
        m.add('leaves', pos.reshape(-1, 3), n.reshape(-1, 3), uv.reshape(-1, 2), colour.reshape(-1, 4), tri)
    leaves, nu, nv = [(5, 2, 2), (6, 1, 1), (4, 1, 1)][lod]
    for i in range(leaves):
        a = i * 2 * np.pi / leaves + rng.uniform(-0.25, 0.25)
        f, s = vec(a), vec(a + np.pi / 2)
        L = rng.uniform(0.2, 0.25)
        t = np.linspace(0, 1, nv + 1)
        x = np.linspace(-1, 1, nu + 1)
        cupped = i % 2 if lod == 2 else i in (1, 3)  # leaves that stand up round the head
        elev = np.radians(rng.uniform(52, 68) if cupped else rng.uniform(4, 30))
        curl = elev + (t - 0.5) * (1.3 if cupped else 0.7)
        out = np.cos(curl) * L * t + 0.035
        up = np.sin(elev) * L * t + 0.05 * t ** 2 + 0.01
        pos = (f * out[:, None] + UP * up[:, None])[:, None] + s * (x * L * (0.75 if lod == 2 and cupped else 0.52))[None, :, None]
        pos = pos + UP * (np.abs(x) * 0.045)[None, :, None] * (nu > 1)
        nrm = unit(UP * 0.8 + f * 0.25 - s * (x * 0.4)[None, :, None] + 0 * pos)
        ao = np.ones((nv + 1, nu + 1)) * (0.55 + 0.45 * t)[:, None]
        add_card(m, pos, nrm, 'cabbage', ao, np.ones_like(ao) * 0.2 * t[:, None], rng.random(), i % 2)
    return m.arrays()


def low_plant(kit, lod):
    if kit == 'wheat':
        return wheat(lod)
    if kit == 'herbs':
        return herbs(lod)
    if kit == 'cabbage':
        return cabbage(lod)
    pick = lambda *v: v[lod]
    if kit == 'flowers_a':
        return clumped(21, ['daisy', 'buttercup'], pick(14, 12, 4), 0.34, pick(0.38, 0.4, 0.62), 0.52, pick(2, 1, 1),
                       (0.05, 0.4), sway=0.8)
    if kit == 'flowers_b':
        return clumped(22, ['poppy', 'cornflower'], pick(14, 12, 4), 0.34, pick(0.4, 0.42, 0.65), 0.55, pick(2, 1, 1),
                       (0.05, 0.4), sway=0.8)
    if kit == 'meadow':
        return clumped(23, ['meadow'], pick(12, 10, 3), 0.2, pick(0.38, 0.42, 0.7), 0.72, pick(2, 1, 1),
                       (0.05, 0.4), 0.25, (0.45, 1.0), 1.0)
    if kit == 'nettles':
        return clumped(24, ['nettle'], pick(15, 12, 4), 0.34, pick(0.36, 0.4, 0.66), 0.82, pick(2, 1, 1),
                       (0.0, 0.35), ao=(0.4, 1.0), sway=0.5)
    return clumped(25, ['reed'], pick(20, 15, 5), 0.6, pick(0.6, 0.7, 1.15), 1.55, pick(2, 1, 1),
                   (0.0, 0.25), pick(0.15, 0.0, 0.0), (0.45, 1.0), 0.8)


# ---------------------------------------------------------------- collision, far pictures

def collision(t):
    """An eight sided prism round the lower trunk."""
    m = Mesh()
    top = min(t.first, 3.0)
    lo, hi = t.stem_at(0.0), t.stem_at(top)
    r = np.array([t.r_trunk(0.35) * 1.05, t.r_trunk(top)])
    a = np.linspace(0, 2 * np.pi, 8, endpoint=False)
    ring = np.stack([np.cos(a), np.zeros(8), np.sin(a)], 1)
    pos = np.concatenate([lo + ring * r[0], hi + ring * r[1], [lo, hi]])
    tri = []
    for i in range(8):
        j = (i + 1) % 8
        tri += [[i, i + 8, j], [j, i + 8, j + 8], [16, i, j], [17, j + 8, i + 8]]
    m.add(t.bark, pos, unit(pos - (lo + hi) / 2), np.zeros((18, 2)), np.ones((18, 4)), np.array(tri))
    return m.arrays()


def load_textures():
    out = {}
    for name, ext in (('leaves', 'png'), ('bark_oak', 'jpg'), ('bark_birch', 'jpg')):
        im = Image.open(f'{ART}/{name}_albedo.{ext}').convert('RGBA')
        mips = []
        for level in range(6):
            a = np.asarray(im.resize((im.width >> level, im.height >> level), Image.BOX))
            mips.append((np.ascontiguousarray(a[..., :3]), np.ascontiguousarray(a[..., 3])))
        out[name] = mips
    out['needles'] = out['leaves']  # the name trees.py gives the trunks' LOD2 material
    return out


def rename(arrays):
    """trees.py calls the LOD2 trunk material `needles`; here it is part of `leaves`."""
    if 'needles' not in arrays:
        return arrays
    old = arrays.pop('needles')
    if 'leaves' in arrays:
        new = arrays['leaves']
        old['tri'] = old['tri'] + len(new['pos'])
        old = {k: np.concatenate([new[k], old[k]]) for k in new}
    arrays['leaves'] = old
    return arrays


def far_atlas(lod0s, tex):
    """8 views of the four big trees, 256x512 each, rendered at 2x and filtered down."""
    albedo = np.zeros((2048, 2048, 4), np.uint8)
    normal = np.zeros((2048, 2048, 3), np.uint8)
    meta = dict(json.load(open(f'{SRC}/trees_far.json')), rows=[])  # same layout and wording
    for row, kit in enumerate(FAR_ROWS):
        arrays = lod0s[kit]
        pos = np.concatenate([a['pos'] for a in arrays.values()])
        cover = max(pos[:, 1].max() * 1.015, 4.04 * np.hypot(pos[:, 0], pos[:, 2]).max())
        meta['rows'].append({'kit': kit, 'height_m': round(float(cover), 3), 'width_m': round(float(cover) / 2, 3)})
        for k in range(8):
            th = k * np.pi / 4
            az = np.arctan2(np.cos(th), np.sin(th))
            col, nor, mask = draw(arrays, tex, side_view(az, 512, 1024, cover), (512, 1024), 1)
            m = mask.reshape(512, 2, 256, 2).astype(np.float32)
            cov = m.sum((1, 3))

            def down(img):
                return (img.reshape(512, 2, 256, 2, 3) * m[..., None]).sum((1, 3)) / np.maximum(cov[..., None], 1)

            c = down(col.astype(np.float32))
            n = down(nor)
            n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
            y, x = row * 512, k * 256
            albedo[y:y + 512, x:x + 256, :3] = pad(c, cov > 0).astype(np.uint8)
            albedo[y:y + 512, x:x + 256, 3] = np.clip(cov / 4 * 1.25 * 255, 0, 255).astype(np.uint8)
            normal[y:y + 512, x:x + 256] = ((pad(n, cov > 0) * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(albedo).save(f'{ART}/far_broad_albedo.png')
    Image.fromarray(normal).save(f'{ART}/far_broad_normal.png')
    json.dump(meta, open(f'{SRC}/trees_far_broad.json', 'w'), indent=1)


# ---------------------------------------------------------------- building

TREES = {'linden': (linden, (8000, 2200, 450)), 'oak': (oak, (6500, 1700, 380)), 'birch': (birch, (5000, 1400, 320)),
         'apple': (apple, (4000, 1100, 240)), 'willow': (willow, (5500, 1500, 320)), 'bush_b': (bush, (600, 180, 40))}
LOW = {'wheat': (96, 40, 12), 'flowers_a': (60, 24, 8), 'flowers_b': (60, 24, 8), 'meadow': (48, 20, 6),
       'cabbage': (80, 28, 8), 'herbs': (90, 32, 10), 'nettles': (90, 32, 10), 'reeds': (80, 30, 10)}
LIMITS = dict({k: v[1] for k, v in TREES.items()}, hedge=(700, 200, 40), **LOW)


def build(kit, tex):
    """The meshes of one kit: a list of (object name, arrays)."""
    limits = LIMITS[kit]
    if kit == 'hedge':
        lods = [hedge_mesh(*a) for a in ((341, 0.56, 4, 3), (100, 0.9, 4, 0), (20, 1.45, 4, 0))]
    elif kit in LOW:
        lods = [low_plant(kit, i) for i in range(3)]
    else:
        tree = TREES[kit][0]()
        if kit == 'bush_b':
            lods = [tree.mesh(0).arrays(), tree.mesh(1, 2.6, 80).arrays(), tree.mesh(2, 2.8, 20).arrays()]
            for lod in (1, 2):
                lods[lod].pop('bark_oak', None), lods[lod].pop('needles', None)
            lods = [wood_to_leaves(a) for a in lods]
        else:
            lods = [rename(a) for a in make_lods(tree, limits, tex)]
    objects = [(f'{kit}_LOD{i}', a) for i, a in enumerate(lods)]
    if kit in TREES and kit != 'bush_b':
        objects.append((f'{kit}_COL', collision(tree)))
    counts = [sum(len(a['tri']) for a in l.values()) for l in lods]
    pos = np.concatenate([a['pos'] for a in lods[0].values()])
    print(kit, 'tris', counts, 'limits', limits, 'size', np.ptp(pos, 0).round(2), 'top', pos[:, 1].max().round(2))
    assert all(c <= l for c, l in zip(counts, limits)), kit
    return objects


def main():
    only = sys.argv[1:]
    tex = load_textures()
    lod0s = {}
    for kit in LIMITS:
        if only and kit not in only:
            continue
        objects = build(kit, tex)
        export(kit, objects)
        lod0s[kit] = objects[0][1]
    if all(k in lod0s for k in FAR_ROWS):
        far_atlas(lod0s, tex)


if __name__ == '__main__':
    main()
