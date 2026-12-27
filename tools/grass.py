"""Grass: tufts of cards with scanned grass on them. Each tuft has three levels, and every corner knows where the next one has it
(as in tools/trees.py): some cards sink away and the rest grow wider.
Run: python3 /home/claude/work/hh/bl.py - tools/grass.py
"""
import json
import sys

import numpy as np

sys.path.insert(0, 'tools')
sys.argv = sys.argv[:1]
from trees import UP, Mesh, export, grid_tris, heading, unit  # noqa: E402

WIDER = (1.0, 1.45, 2.1)  # fewer cards, and each of them wider
# material, and where the picture lies: tufts in the plants of tools/floor.py, long grass in the leaves of tools/leaves.py
PLANTS = 2048
PICTURES = {k: ('plants', x / PLANTS, y / PLANTS, (x + 640) / PLANTS, (y + 512) / PLANTS) for k, x, y in (('tuft_a', 768, 0), ('tuft_b', 1408, 0), ('tuft_c', 768, 512))}
PICTURES['long'] = ('leaves', *json.load(open('source/green_cards.json'))['meadow']['uv'])


class Card:
    def __init__(self, rng, picture, at, az, high, wide, lean, bend, last, crop=(0.0, 1.0), turn=0.0):
        self.picture, self.foot = PICTURES[picture], np.array([at[0], -0.03 * high / 0.4, at[1]])
        self.az, self.high, self.wide, self.lean, self.bend, self.last, self.crop = az, high, wide, lean, bend, last, crop
        self.side = heading(az + np.pi / 2 + turn)
        self.phase = rng.random()

    def spine(self, t):
        """Up from its foot and over to its side."""
        t = np.asarray(t, float)[:, None]
        return self.foot + self.high * (UP * (t * np.cos(self.lean) - 0.25 * self.bend * t * t) + heading(self.az) * (t * np.sin(self.lean) + 0.5 * self.bend * t * t))

    def points(self, level, t):
        return self.spine(t)[:, None] + self.side * np.array([-0.5, 0.5])[None, :, None] * self.wide * WIDER[level]

    def put(self, mesh, level):
        t = np.linspace(0, 1, 3 if level == 0 and self.high > 0.3 else 2)
        pos = self.points(level, t)
        way = None
        if level < 2:
            if self.last > level:
                ends = self.points(level + 1, [0, 1])
                to = ends[:1] * (1 - t[:, None, None]) + ends[1:] * t[:, None, None]
            else:
                to = np.repeat(self.points(level, [0]), len(t), 0)
            way = to - pos
        material, u0, v0, u1, v1 = self.picture
        a, b = (u0 + (u1 - u0) * k for k in self.crop)
        uv = np.stack(np.broadcast_arrays(np.array([a, b])[None], (v1 + (v0 - v1) * t)[:, None]), -1)
        nrm = np.broadcast_to(unit(UP * 0.85 + heading(self.az) * 0.4), pos.shape)
        colour = np.ones((len(t), 2, 4))
        colour[..., 0] = (0.42 + 0.58 * np.clip(t * 1.4, 0, 1))[:, None]
        colour[..., 1] = (t ** 1.3)[:, None]
        colour[..., 2] = self.phase
        mesh.add(material, pos.reshape(-1, 3), nrm.reshape(-1, 3), uv.reshape(-1, 2), colour.reshape(-1, 4), grid_tris(len(t) - 1, 1), None if way is None else way.reshape(-1, 3))


def tuft(seed, pictures, n, across, high, wide, lean, bend, clumps=1, keep=(0.5, 0.25)):
    """Cards that fan out from the middle of a clump, or of several. keep: what share of them the next two levels have."""
    rng = np.random.default_rng(seed)
    cards = []
    for i in range(n):
        c, k = i % clumps, (i // clumps + 0.5) / (n / clumps)
        a, r = c * 2.39996, np.sqrt((c + 0.5) / clumps) * across / 2 if clumps > 1 else 0.0
        out = i * 2.39996 + c + rng.uniform(-0.3, 0.3)
        at = heading(a)[[0, 2]] * r + heading(out)[[0, 2]] * np.sqrt(k) * (0.10 if clumps > 1 else 0.42 * across)
        last = 2 if i < n * keep[1] else (1 if i < n * keep[0] else 0)
        # Some of them stand across the middle, so that the tuft is no hollow ring.
        cards.append(Card(rng, pictures[i % len(pictures)], at, out, rng.uniform(*high), rng.uniform(*wide), rng.uniform(*lean) * (0.4 + 0.8 * k), rng.uniform(*bend), last,
                          crop=(0.0, 0.62) if i % 4 < 2 else (0.38, 1.0), turn=rng.uniform(-0.6, 0.6) + (1.5 if i % 3 == 1 else 0)))
    return cards


KITS = {
    # by the road and in the glades
    'grass_a': lambda: tuft(4, ('tuft_a', 'tuft_b'), 10, 0.42, (0.36, 0.52), (0.26, 0.36), (0.1, 0.35), (0.3, 0.7)),
    # under the trees
    'grass_b': lambda: tuft(5, ('tuft_c', 'tuft_b'), 11, 0.27, (0.16, 0.27), (0.19, 0.28), (0.05, 0.45), (0.15, 0.4)),
    # what is kept short
    'turf': lambda: tuft(6, ('tuft_c', 'tuft_b'), 54, 1.35, (0.11, 0.20), (0.18, 0.27), (0.05, 0.45), (0.15, 0.4), clumps=9, keep=(0.36, 0.17)),
    # the open meadow
    'meadow': lambda: tuft(7, ('long',), 11, 0.62, (0.50, 0.76), (0.34, 0.46), (0.05, 0.4), (0.15, 0.4)),
}

if __name__ == '__main__':
    for kit, make in KITS.items():
        cards = make()
        out = []
        for level in range(3):
            m = Mesh()
            for c in cards:
                if c.last >= level:
                    c.put(m, level)
            out.append((f'{kit}_LOD{level}', m.arrays()))
        export(kit, out)
        print(kit, 'tris', [sum(len(a['tri']) for a in l.values()) for _, l in out], 'high', round(float(max(a['pos'][:, 1].max() for a in out[0][1].values())), 2))
