"""Trunks, limbs and leaf cards for the broadleaf trees of tools/green.py, at three levels of detail."""
import numpy as np

import trees
from trees import UP, Mesh, draw, grid_tris, heading, side_view, unit

HIGH = 10.0  # nobody ever comes nearer than this to what grows above it, so it has less detail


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
        u0, v0, u1, v1 = trees.CARDS[f'{self.bark}_patch']['uv']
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
        info = trees.CARDS[c['name']]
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
