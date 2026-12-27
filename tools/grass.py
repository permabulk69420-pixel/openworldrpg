"""Grass, blade by blade: no pictures with holes in them, so its edges are sharp and it costs little to paint. Each tuft has three
levels, and every corner knows where the next one has it (as in tools/trees.py). Colours are in world/shaders/leaf.gdshaderinc: uv.x
says what a blade is (0 green, 1 dry), uv.y how far up it one is.
Run: python3 /home/claude/work/hh/bl.py - tools/grass.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, 'tools')
sys.argv = sys.argv[:1]
from trees import UP, Mesh, export, heading, unit  # noqa: E402

WIDER = (1.0, 2.0, 4.0)  # fewer blades, and each of them wider


class Blade:
    def __init__(self, rng, at, az, high, lean, wide, last, dry=0.0, head=0.0, bend=0.5):
        self.at, self.az, self.high, self.lean, self.wide, self.last, self.dry, self.head, self.bend = np.array([at[0], -0.015, at[1]]), az, high, lean, wide, last, dry, head, bend
        self.face = az + np.pi / 2 + rng.normal(0, 0.5)
        self.phase = rng.random()

    def spine(self, t):
        t = np.asarray(t, float)[:, None]
        # It rises and then leans over, more and more.
        return self.at + UP * self.high * (t - 0.22 * self.bend * t ** 3) + heading(self.az) * self.high * self.lean * (0.25 * t + 0.75 * t * t)

    def points(self, level, t, side):
        w = self.wide * WIDER[level] * (0.5 if self.head else 1.0)
        t = np.asarray(t, float)
        thin = np.interp(t, [0, 0.45, 1], [0.8, 1.0, 0.0])
        return self.spine(t) + heading(self.face) * (np.asarray(side) * thin * w / 2)[:, None]

    def put(self, mesh, level):
        """Two steps up close, else one."""
        short = level > 0 or self.high < 0.17
        t = np.array([0, 0, 1.0]) if short else np.array([0, 0, 0.52, 0.52, 1.0])
        side = np.array([-1, 1, 0.0]) if short else np.array([-1, 1, -1, 1, 0.0])
        tri = np.array([[0, 1, 2]]) if short else np.array([[0, 1, 2], [2, 1, 3], [2, 3, 4]])
        pos = self.points(level, t, side)
        way = None
        if level < 2:
            if self.last > level:
                # The next one is a plain triangle.
                foot, tip = self.points(level + 1, [0, 0], [-1, 1]), self.points(level + 1, [1.0], [0.0])[0]
                to = np.array([(foot[0] * (1 - s) / 2 + foot[1] * (1 + s) / 2) * (1 - q) + tip * q for q, s in zip(t, side)])
            else:
                to = np.repeat(self.at[None], len(t), 0)
            way = to - pos
        n = unit(UP * 0.8 + heading(self.az) * 0.35 + np.cross(heading(self.face), UP) * 0.2)
        nrm = np.tile(n, (len(t), 1))
        uv = np.stack([np.full(len(t), self.dry), t], 1)
        colour = np.ones((len(t), 4))
        colour[:, 0] = 0.60 + 0.40 * t
        colour[:, 1] = t ** 1.5
        colour[:, 2] = self.phase
        mesh.add('blades', pos, nrm, uv, colour, tri, way)
        if self.head and level < 2:  # an ear at the end of a stalk
            a, b = self.spine([0.80, 1.02])
            s = heading(self.face) * self.head * WIDER[level] * 0.5
            p = np.array([a, (a + b) / 2 - s, (a + b) / 2 + s, b])
            way = None
            if self.last > level:
                s2 = heading(self.face) * self.head * WIDER[level + 1] * 0.5
                way = (np.array([a, (a + b) / 2 - s2, (a + b) / 2 + s2, b]) if level == 0 else np.repeat(self.spine([1.0]), 4, 0)) - p
            else:
                way = self.at - p
            mesh.add('blades', p, np.tile(n, (4, 1)), np.tile([1.0, 1.0], (4, 1)), np.tile([1.0, 0.95, self.phase, 1.0], (4, 1)), np.array([[0, 1, 2], [2, 1, 3]]), way)


def tuft(seed, n, across, high, wide, lean, dry=0.12, stalks=0, clumps=1, bend=0.6, keep=(0.42, 0.40)):
    """Blades that fan out from the middle of a clump, or of several. keep: what share of them the second level still has, and what
    share of those the third."""
    rng = np.random.default_rng(seed)
    blades = []
    for c in range(clumps):
        a, r = c * 2.39996 + rng.normal(0, 0.2), np.sqrt((c + 0.5) / clumps) * across / 2 if clumps > 1 else 0.0
        middle = heading(a)[[0, 2]] * r
        size = rng.uniform(0.75, 1.2) if clumps > 1 else 1.0
        many = n // clumps
        for i in range(many):
            k = (i + 0.5) / many
            out = i * 2.39996 + rng.normal(0, 0.35)
            at = middle + heading(out)[[0, 2]] * k * (0.10 if clumps > 1 else 0.30 * across) * size
            # Those outside lie lower and further over.
            h = rng.uniform(*high) * size * (1.12 - 0.45 * k)
            q = (i * 0.618034 + c * 0.37) % 1
            last = 2 if q < keep[0] * keep[1] else (1 if q < keep[0] else 0)
            blades.append(Blade(rng, at, out, h, lean * (0.35 + 1.25 * k) * rng.uniform(0.75, 1.25), wide * rng.uniform(0.75, 1.25), last, dry=float(rng.random() < dry) * rng.uniform(0.4, 1.0), bend=bend))
    for i in range(stalks):
        out = i * 2.39996 + 1.0
        at = heading(out)[[0, 2]] * np.sqrt((i + 0.5) / stalks) * across * 0.42
        blades.append(Blade(rng, at, out, rng.uniform(1.1, 1.4) * high[1], lean * 0.4, wide * 0.6, 1 if i % 2 == 0 else 0, dry=0.8, head=0.020, bend=0.3))
    have = sum(b.last == 2 for b in blades)
    for b in blades[: max(0, 3 - have)]:
        b.last = 2
    return blades


KITS = {
    # by the road and in the glades
    'grass_a': lambda: tuft(4, 48, 1.05, (0.20, 0.42), 0.009, 0.95, dry=0.12, stalks=3, clumps=8),
    # under the trees: finer, and it hangs over
    'grass_b': lambda: tuft(5, 40, 0.90, (0.13, 0.28), 0.008, 1.25, dry=0.06, clumps=6, bend=1.0),
    # what is kept short
    'turf': lambda: tuft(6, 112, 1.35, (0.07, 0.15), 0.010, 1.0, dry=0.05, clumps=14, keep=(0.38, 0.34)),
    # the open meadow
    'meadow': lambda: tuft(7, 54, 1.25, (0.28, 0.58), 0.010, 0.80, dry=0.16, stalks=6, clumps=10),
}

if __name__ == '__main__':
    for kit, make in KITS.items():
        blades = make()
        out = []
        for level in range(3):
            m = Mesh()
            for b in blades:
                if b.last >= level:
                    b.put(m, level)
            out.append((f'{kit}_LOD{level}', m.arrays()))
        export(kit, out)
        print(kit, 'tris', [sum(len(a['tri']) for a in l.values()) for _, l in out], 'high', round(float(max(a['pos'][:, 1].max() for a in out[0][1].values())), 2))
