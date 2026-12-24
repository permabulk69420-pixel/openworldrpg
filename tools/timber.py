"""Shared construction helpers for the town kits (houses.py, works.py).

All coordinates are glTF metres: x right, y up, z towards the front door. UV0 is in tiles.
Vertex colour: R grime (1 clean), G moss, B tone (0.5 neutral), A glow.

Quick use
    def cottage(b):                       # b is a Builder; b.lod is 0, 1 or 2
        w = b.wall((-4, 3), (4, 3))       # walk so that outside is on your right hand seen from above
        w.panel(0.5, 2.6, "lime", [Opening(2, 3, 0.9, 1.6)])
        w.post(0.1, 0.4, 2.6); w.window(2.5, 0.9, 0.8, 0.7, lit=True)
        gable_roof(b, 8, 6, 2.6, mat="thatch")
        b.col_box(-4, 4, -0.6, 2.6, -3, 3)
    build_kit("cottage", cottage)         # writes kits/cottage.glb with LOD0..2 and COL

Every helper reads b.lod and simplifies itself, so a kit is written once. Guard small clutter with `if b.lod == 0:`.
"""

import math
import random
from pathlib import Path

import bpy
from mathutils import Matrix, Vector, noise

V = Vector
UP = V((0, 1, 0))
TILE = {
    "lime": 2.5, "daub": 2.5, "beam": 1.5, "boards": 2.0, "rubble": 2.2, "ashlar": 2.5, "thatch": 2.2,
    "shingle": 2.0, "tile": 2.0, "straw": 1.5, "plank": 1.6, "iron": 1.0, "linen": 0.8, "painted": 1.0, "leather": 1.0, "coal": 1.0,
    "floor": 1.8, "smoke": 2.4, "wool": 0.45, "pot": 0.55, "pewter": 0.45, "food": 1.0, "wax": 0.25, "flag": 1.5,
}


def smooth01(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


class Builder:
    """Collects faces for one level of detail. Transforms nest with `with b.at(x, y, z, turn):`."""

    def __init__(self, lod=0, seed=1):
        self.lod = lod
        self.rng = random.Random(seed)
        self.faces = []  # (points, uvs, normals or None, colours, material, smooth group)
        self.col = []  # list of polygons (collision)
        self.m = Matrix.Identity(4)
        self.lean = False  # square thin timbers (fewer triangles) on big buildings
        self.tuft = 0.0  # metres of thatch eave per loose wisp of straw at LOD0 (0: none)
        self.sparse = False
        self.pegs = False  # oak pegs at the ends of wall posts at LOD0
        self.worn = False  # hollowed door steps at LOD0
        self.foot = True  # darken the foot of things near the ground
        self.hewn = False  # close-up work at LOD0: stone by stone, hewn timbers, single boards, cut thatch
        self.coarse = 1.0  # above 1: the same close-up work in bigger pieces, for the big buildings
        self._group = 0
        self.corners = ([], [])  # footings: where quoins were laid, and room left for quoins to come

    # ---- transforms
    def at(self, x=0.0, y=0.0, z=0.0, turn=0.0):
        """Local frame: moved to (x, y, z) and turned `turn` degrees about +Y (90 turns +Z to +X)."""
        b = self

        class Frame:
            def __enter__(self):
                self.old = b.m
                b.m = b.m @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(turn), 4, "Y")

            def __exit__(self, *a):
                b.m = self.old

        return Frame()

    def finish(self):
        """Room left at the end of a footing for a neighbour's quoins that never came: fill it with stone."""
        laid, left = self.corners
        for point, stones in left:
            if not any((point - p).length < 0.2 for p in laid):
                stones()

    def group(self):
        self._group += 1
        return self._group

    def tone(self, spread=0.22, base=0.5):
        return base + self.rng.uniform(-spread, spread)

    def off(self):
        return (self.rng.random(), self.rng.random())

    # ---- the one place where faces are made
    def face(self, pts, mat, uv=None, normals=None, tone=0.5, moss=0.0, grime=1.0, glow=0.0,
             vaxis=None, uvoff=(0.0, 0.0), group=None):
        """A polygon, counter-clockwise seen from outside. tone/moss/grime may be one number or one per point.
        Without uv, UVs are projected flat with V along `vaxis` (default: up the surface)."""
        pts = [V(p) for p in pts]
        n = len(pts)
        nrm = V((0, 0, 0))
        for i in range(n):
            a, c = pts[i], pts[(i + 1) % n]
            nrm += V(((a.y - c.y) * (a.z + c.z), (a.z - c.z) * (a.x + c.x), (a.x - c.x) * (a.y + c.y)))
        if nrm.length < 1e-9:
            return
        nrm.normalize()
        if uv is None:
            va = V(vaxis) if vaxis is not None else (UP if abs(nrm.y) < 0.93 else V((0, 0, -1)))
            va = va - nrm * va.dot(nrm)
            if va.length < 1e-4:
                va = nrm.orthogonal()
            va.normalize()
            ua = va.cross(nrm)
            t = TILE.get(mat, 1.0)
            uv = [(p.dot(ua) / t + uvoff[0], p.dot(va) / t + uvoff[1]) for p in pts]
        m = self.m
        world = [m @ p for p in pts]
        rot = m.to_3x3()
        normals = [rot @ V(q) for q in normals] if normals is not None else None

        def each(v):
            return v if isinstance(v, (list, tuple)) else [v] * n

        cols = []
        for p, r, g, t, a in zip(world, each(grime), each(moss), each(tone), each(glow)):
            if self.foot and a == 0:
                # far levels have no vertex near the ground to stop the shade climbing the whole wall
                low = 0.55 if self.lod == 0 else 0.9
                r *= low + (1 - low) * smooth01(0.0, 0.75, p.y)
                if p.y < 0.45 and mat in ("rubble", "ashlar"):
                    g += 0.22 * (1 - smooth01(0.05, 0.45, p.y)) * max(0.0, noise.noise(p * 1.3) + 0.45)
            cols.append((min(max(r, 0.2), 1.0), min(max(g, 0.0), 1.0), min(max(t, 0.0), 1.0), a))
        self.faces.append((world, [tuple(q) for q in uv], normals, cols, mat, group))

    def quad(self, a, b, c, d, mat, **k):
        self.face([a, b, c, d], mat, **k)

    # ---- solids
    def box(self, lo, hi, mat, skip=(), **k):
        """Axis box from corner lo to corner hi. skip: any of '+x','-x','+y','-y','+z','-z'."""
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        sides = {
            "+x": [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)],
            "-x": [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)],
            "+y": [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)],
            "-y": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
            "+z": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
            "-z": [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)],
        }
        off = k.pop("uvoff", None) or self.off()
        for s, p in sides.items():
            if s not in skip:
                self.face(p, mat, uvoff=off, **k)

    def beam(self, p0, p1, w, d, out=(0, 0, 1), mat="beam", chamfer=0.014, back=False, ends=(True, True),
             tone=None, moss=0.0, grime=1.0, segs=1, wobble=0.0, major=False):
        """A hewn timber from p0 to p1, `w` wide across and `d` deep along `out`. p0/p1 are the centre of
        its BACK face (the face against a wall), which is left open unless back=True."""
        if self.lod == 2 and not major:
            return
        p0, p1 = V(p0), V(p1)
        axis = p1 - p0
        length = axis.length
        if length < 1e-4:
            return
        axis.normalize()
        o = V(out)
        o = (o - axis * o.dot(axis)).normalized()
        s = o.cross(axis)  # across
        tone = self.tone() if tone is None else tone
        uvo = self.off()
        h = w / 2
        t = TILE.get(mat, 1.0)
        if self.lod > 0:
            # a beam on a wall needs its front only; a free standing one (back=True) is closed all round,
            # as a four sided stick at LOD1 and a three sided one at LOD2
            if not back:
                sec = [(-h, d), (h, d)]
            elif self.lod == 1:
                sec = [(-h, 0.0), (-h, d), (h, d), (h, 0.0), (-h, 0.0)]
            else:
                sec = [(-h, 0.0), (0.0, d * 1.25), (h, 0.0), (-h, 0.0)]
            mid = (p0 + p1) / 2 + o * d / 2
            for (x0, y0), (x1, y1) in zip(sec, sec[1:]):
                q = [p0 + s * x0 + o * y0, p0 + s * x1 + o * y1, p1 + s * x1 + o * y1, p1 + s * x0 + o * y0]
                way = (q[0] + q[1] + q[2] + q[3]) / 4 - mid if back else o
                if (q[1] - q[0]).cross(q[2] - q[0]).dot(way) < 0:
                    q.reverse()
                self.face(q, mat, tone=tone, moss=moss, grime=grime, vaxis=axis, uvoff=uvo)
            if back:
                for end, p, way in ((ends[0], p0, -axis), (ends[1], p1, axis)):
                    if end and p.y > -0.05:
                        q = [p + s * x + o * y for x, y in sec[:-1]]
                        if (q[1] - q[0]).cross(q[2] - q[0]).dot(way) < 0:
                            q.reverse()
                        self.face(q, mat, tone=tone - 0.12, moss=moss, grime=grime * 0.85, uvoff=uvo)
            return
        if self.hewn and mat == "beam" and length > 0.42 and w >= 0.07 and d >= 0.03:
            self._hewn(p0, axis, o, s, length, w, d, back, ends, tone, moss, grime, uvo)
            return
        c = 0.0 if self.lean and d < 0.047 else min(chamfer, w * 0.3, d * 0.6)
        # section as (across, out, normal) going from one back edge over the front to the other
        sec = [(-h, 0.0, -s), (-h, d - c, -s), (-h + c, d, o), (h - c, d, o), (h, d - c, s), (h, 0.0, s)]
        if back:
            sec += [(h, 0.0, -o), (-h, 0.0, -o)]
        if self.lean:
            segs = (segs + 1) // 2
        rings = []
        for i in range(segs + 1):
            f = i / segs
            p = p0.lerp(p1, f)
            if wobble and 0 < i < segs:
                p = p + s * self.rng.uniform(-wobble, wobble) + o * self.rng.uniform(-wobble, wobble) * 0.3
            rings.append((p, f * length))
        flip = s.cross(o).dot(axis) < 0
        girth = [0.0]
        for i in range(1, len(sec)):
            girth.append(girth[-1] + math.hypot(sec[i][0] - sec[i - 1][0], sec[i][1] - sec[i - 1][1]))
        pairs = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)] + ([(6, 7)] if back else [])
        for i in range(segs):
            (a, la), (b, lb) = rings[i], rings[i + 1]
            for j, k in pairs:
                x0, y0, n0 = sec[j]
                x1, y1, n1 = sec[k]
                q = [a + s * x0 + o * y0, a + s * x1 + o * y1, b + s * x1 + o * y1, b + s * x0 + o * y0]
                u = [(girth[j] / t + uvo[0], la / t + uvo[1]), (girth[k] / t + uvo[0], la / t + uvo[1]),
                     (girth[k] / t + uvo[0], lb / t + uvo[1]), (girth[j] / t + uvo[0], lb / t + uvo[1])]
                nn = [n0, n1, n1, n0]
                if not flip:
                    q, u, nn = q[::-1], u[::-1], nn[::-1]
                self.face(q, mat, uv=u, normals=nn, tone=tone, moss=moss, grime=grime)
        for end, (p, _), direction in ((ends[0], rings[0], -axis), (ends[1], rings[-1], axis)):
            if not end:
                continue
            q = [p + s * x + o * y for x, y, _ in sec[:6]]
            if (q[1] - q[0]).cross(q[2] - q[0]).dot(direction) < 0:
                q.reverse()
            self.face(q, mat, tone=tone - 0.12, moss=moss, grime=grime * 0.85, uvoff=uvo)

    def _hewn(self, p0, axis, o, s, length, w, d, back, ends, tone, moss, grime, uvo):
        """A timber squared with an axe: waney edges, a slight bend and twist, long drying cracks."""
        rng = self.rng
        t = TILE["beam"]
        n = max(2, min(9, round(length / ((0.62 if length < 4 else 0.9) * self.coarse ** 2))))
        bend = rng.uniform(-0.012, 0.012) * min(1.0, length / 1.6)
        twist = math.radians(rng.uniform(-2.2, 2.2))
        flip = s.cross(o).dot(axis) < 0
        rings = []
        for i in range(n + 1):
            f = i / n
            inner = 0 < i < n
            h = w / 2 * (1 + (rng.uniform(-0.07, 0.06) if inner else rng.uniform(-0.03, 0.02)))
            dd = d + (rng.uniform(-0.004, 0.003) if inner else 0.0)
            p = p0 + axis * (f * length) + s * (bend * math.sin(math.pi * f) + (rng.uniform(-0.005, 0.005) if inner else 0.0))
            a = twist * (f - 0.5)
            sx, ox = s * math.cos(a) + o * math.sin(a), o * math.cos(a) - s * math.sin(a)
            cl = min(rng.uniform(0.012, 0.028), w * 0.28, dd * 0.6)
            cr = min(rng.uniform(0.012, 0.028), w * 0.28, dd * 0.6)
            sec = [(-h, 0.0, -sx), (-h, dd - cl, -sx), (-h + cl, dd, ox), (h - cr, dd, ox), (h, dd - cr, sx), (h, 0.0, sx)]
            if back:
                sec += [(h, 0.0, -ox), (-h, 0.0, -ox)]
            pts = [p + sx * x + ox * y for x, y, _ in sec]
            rings.append((pts, [q[2] for q in sec], f * length, p, sx, ox, h - max(cl, cr), dd))
        pairs = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)] + ([(6, 7)] if back else [])
        girth = [0.0, d, d + 0.02, d + w, d + w + 0.02, 2 * d + w, 2 * d + w, 2 * d + 2 * w]
        for i in range(n):
            a, b_ = rings[i], rings[i + 1]
            for j, k in pairs:
                q = [a[0][j], a[0][k], b_[0][k], b_[0][j]]
                u = [(girth[j] / t + uvo[0], a[2] / t + uvo[1]), (girth[k] / t + uvo[0], a[2] / t + uvo[1]),
                     (girth[k] / t + uvo[0], b_[2] / t + uvo[1]), (girth[j] / t + uvo[0], b_[2] / t + uvo[1])]
                nn = [a[1][j], a[1][k], b_[1][k], b_[1][j]]
                if not flip:
                    q, u, nn = q[::-1], u[::-1], nn[::-1]
                edge = 1.0 if (j, k) == (2, 3) else 0.9
                self.face(q, "beam", uv=u, normals=nn, tone=tone, moss=moss, grime=grime * edge)
        for end, ring_, direction in ((ends[0], rings[0], -axis), (ends[1], rings[-1], axis)):
            if not end or (self.coarse > 1.4 and not back):
                continue
            q = ring_[0][:6]
            if (q[1] - q[0]).cross(q[2] - q[0]).dot(direction) < 0:
                q = q[::-1]
            # the end grain: across the rings of the tree
            self.face(q, "plank", tone=max(0.0, tone - 0.28), moss=moss, grime=grime * 0.7, uvoff=uvo, vaxis=s)

        def on_front(f, x):
            i = min(int(f * n), n - 1)
            g = f * n - i
            a, b_ = rings[i], rings[i + 1]
            x = x * (a[6] + (b_[6] - a[6]) * g)
            pa = a[3] + a[4] * x + a[5] * (a[7] + 0.0045)
            pb = b_[3] + b_[4] * x + b_[5] * (b_[7] + 0.0045)
            return pa.lerp(pb, g)

        # drying cracks: thin dark slivers following the grain
        for _ in range(int(length * 0.9 + rng.random())):
            f0 = rng.uniform(0.02, 0.8)
            ln = min(rng.uniform(0.14, 0.5) / length, 0.97 - f0)
            x, wd = rng.uniform(-0.75, 0.75), rng.uniform(0.003, 0.0065)
            a, m, c = on_front(f0, x), on_front(f0 + ln * rng.uniform(0.35, 0.65), x + rng.uniform(-0.12, 0.12)), on_front(f0 + ln, x)
            q = [a, m + s * wd, c, m - s * wd]
            if (q[1] - q[0]).cross(q[2] - q[0]).dot(o) < 0:
                q = q[::-1]
            self.face(q, "beam", tone=0.1, grime=0.22)

    def cyl(self, p0, p1, r0, r1=None, sides=8, mat="beam", caps=(True, True), tone=None, moss=0.0,
            grime=1.0, segs=1, wobble=0.0, arc=(0.0, 360.0), side=None, cap_mat=None):
        """A round pole or log. arc limits the faces built (degrees, 0 = towards `side`)."""
        p0, p1 = V(p0), V(p1)
        r1 = r0 if r1 is None else r1
        axis = (p1 - p0)
        length = axis.length
        axis.normalize()
        a = V(side) if side is not None else axis.orthogonal()
        a = (a - axis * a.dot(axis)).normalized()
        b = axis.cross(a)
        tone = self.tone() if tone is None else tone
        uvo = self.off()
        t = TILE.get(mat, 1.0)
        full = arc[1] - arc[0] >= 359
        if self.lod == 1:
            sides, segs = max(4, sides // 2), 1
        if self.lod == 2:
            sides, segs = 3 if full else 2, 1
        span = arc[1] - arc[0]
        count = max(2, round(sides * span / 360)) if not full else sides
        angs = [math.radians(arc[0] + span * i / count) for i in range(count + 1)]
        rings = []
        for i in range(segs + 1):
            f = i / segs
            c = p0.lerp(p1, f)
            if wobble and 0 < i < segs:
                c = c + a * self.rng.uniform(-wobble, wobble) + b * self.rng.uniform(-wobble, wobble)
            r = r0 + (r1 - r0) * f
            rings.append([(c + (a * math.cos(q) + b * math.sin(q)) * r, a * math.cos(q) + b * math.sin(q), f * length)
                          for q in angs])
        for i in range(segs):
            for j in range(count):
                quad = [rings[i][j], rings[i][j + 1], rings[i + 1][j + 1], rings[i + 1][j]]
                circ = 2 * math.pi * r0 / t
                u0, u1 = uvo[0] + circ * j / sides, uvo[0] + circ * (j + 1) / sides
                uv = [(u0, quad[0][2] / t + uvo[1]), (u1, quad[1][2] / t + uvo[1]),
                      (u1, quad[2][2] / t + uvo[1]), (u0, quad[3][2] / t + uvo[1])]
                self.face([q[0] for q in quad], mat, uv=uv, normals=[q[1] for q in quad],
                          tone=tone, moss=moss, grime=grime)
        if self.lod < 2:
            for cap, ring, direction in ((caps[0], rings[0], -axis), (caps[1], rings[-1], axis)):
                if not cap:
                    continue
                q = [r[0] for r in ring[: (count if full else count + 1)]]
                if direction is rings or (q[1] - q[0]).cross(q[2] - q[0]).dot(direction) < 0:
                    q.reverse()
                self.face(q, cap_mat or mat, tone=tone + 0.1, grime=grime * 0.9)

    def lump(self, c, r, mat="rubble", tone=None, moss=0.0, squash=(1.0, 0.7, 1.0), grime=1.0):
        """A rough rounded stone / bundle (a jittered octahedron-like blob, 8 faces at LOD0)."""
        if self.lod == 2:
            return
        c = V(c)
        tone = self.tone() if tone is None else tone
        j = lambda: self.rng.uniform(0.8, 1.25)
        sx, sy, sz = squash
        px, nx = c + V((r * sx * j(), 0, 0)), c - V((r * sx * j(), 0, 0))
        py, ny = c + V((0, r * sy * j(), 0)), c - V((0, r * sy * j(), 0))
        pz, nz = c + V((0, 0, r * sz * j())), c - V((0, 0, r * sz * j()))
        g = self.group()
        off = self.off()
        for tri in ((px, py, pz), (pz, py, nx), (nx, py, nz), (nz, py, px),
                    (pz, ny, px), (nx, ny, pz), (nz, ny, nx), (px, ny, nz)):
            self.face(list(tri), mat, tone=tone, moss=moss, grime=grime, uvoff=off, group=g)

    def wall(self, a, b):
        return Wall(self, a, b)

    # ---- collision: solid closed shapes only
    def col_box(self, x0, x1, y0, y1, z0, z1):
        if self.lod:
            return
        lo, hi = (x0, y0, z0), (x1, y1, z1)
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        for q in (
            [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)],
            [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)],
            [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)],
            [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
            [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
            [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)],
        ):
            self.col.append([self.m @ V(p) for p in q])

    def col_prism(self, x0, x1, y0, y1, z0, z1):
        """A roof-shaped prism: base rectangle at y0, ridge along x at y1 in the middle of z."""
        if self.lod:
            return
        zm = (z0 + z1) / 2
        a, b, c, d = (x0, y0, z1), (x1, y0, z1), (x1, y0, z0), (x0, y0, z0)
        e, f = (x0, y1, zm), (x1, y1, zm)
        for q in ([a, b, f, e], [c, d, e, f], [d, a, e], [b, c, f], [d, c, b, a]):
            self.col.append([self.m @ V(p) for p in q])

    def col_ramp(self, x0, x1, za, ya, zb, yb, base=-0.6):
        """A solid wedge whose top runs from (za, ya) to (zb, yb): stairs and ramps."""
        if self.lod:
            return
        a, b_, c, d = (x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)
        e, f, g, h = (x0, base, za), (x1, base, za), (x1, base, zb), (x0, base, zb)
        flip = zb > za
        for q in ([a, b_, c, d], [e, h, g, f], [e, f, b_, a], [g, h, d, c], [f, g, c, b_], [h, e, a, d]):
            q = q[::-1] if flip else q
            self.col.append([self.m @ V(p) for p in q])


    def col_spike(self, x, z, r=0.2, top=3.2, base=-0.6):
        """A tall thin tetrahedron: 4 triangles of collision for a post."""
        if self.lod:
            return
        a, b_, c = [(x + r * math.sin(q), base, z + r * math.cos(q)) for q in (0.0, 2.094, 4.189)]
        t = (x, top, z)
        for q in ([a, b_, t], [b_, c, t], [c, a, t], [a, c, b_]):
            self.col.append([self.m @ V(p) for p in q])

    def col_tri(self, a, b_, c, y0, y1):
        """A triangular prism over three (x, z) points given counter-clockwise seen from above: 8 triangles."""
        if self.lod:
            return
        lo = [V((x, y0, z)) for x, z in (a, b_, c)]
        hi = [V((x, y1, z)) for x, z in (a, b_, c)]
        quads = [[lo[i], lo[(i + 1) % 3], hi[(i + 1) % 3], hi[i]] for i in range(3)]
        for q in quads + [hi, lo[::-1]]:
            self.col.append([self.m @ p for p in q])


class Opening:
    """A hole in a wall panel: u along the wall, y in metres."""

    def __init__(self, u0, u1, y0, y1):
        self.u0, self.u1, self.y0, self.y1 = u0, u1, y0, y1


def clip(poly, a, b, c):
    """Keep the part of a (u, y) polygon where a*u + b*y <= c."""
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        fp, fq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if fp <= 0:
            out.append(p)
        if fp * fq < 0:
            t = fp / (fp - fq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


class Wall:
    """A vertical wall from a to b ((x, z) pairs). u runs from a to b, n points outwards
    (n = u x up: the front wall runs from -x to +x and faces +z)."""

    def __init__(self, b, a, e):
        self.b = b
        self.a = V((a[0], 0, a[1]))
        d = V((e[0], 0, e[1])) - self.a
        self.L = d.length
        self.d = d.normalized()
        self.infill, self.holes = None, []
        self.n = self.d.cross(UP)

    def pt(self, u, y, n=0.0):
        return self.a + self.d * u + UP * y + self.n * n

    def poly(self, uy, mat, n=0.0, **k):
        self.b.face([self.pt(u, y, n) for u, y in uy], mat, **k)

    def panel(self, y0, y1, mat, openings=(), clips=(), n=0.0, u0=0.0, u1=None, tone=None,
              grime=1.0, eaves=None, moss=0.0, step=1.6, bays=()):
        """Infill between y0 and y1 with holes. clips: (a, b, c) half planes a*u + b*y <= c (gables).
        eaves: a height above which the wall is darkened."""
        b = self.b
        u1 = self.L if u1 is None else u1
        eaves = None if b.lod else eaves
        ops = list(openings) if b.lod < 2 else []
        close = b.hewn and b.lod == 0
        boarded = close and mat == "boards"
        plaster = close and mat in ("lime", "daub")
        if plaster:
            self.infill, self.holes, self.span = mat, ops, (y0, y1)
            step = 0.45 * b.coarse
        us = {u0, u1}
        ys = {y0, y1}
        for o in ops:
            us |= {o.u0, o.u1}
            ys |= {o.y0, o.y1}
        if b.lod == 0:
            k = max(1, int((u1 - u0) / step))
            us |= {u0 + (u1 - u0) * i / k for i in range(1, k)}
            ys |= {y0 + 0.55}
            if plaster:
                k = max(1, int((y1 - y0) / step))
                ys |= {y0 + (y1 - y0) * i / k for i in range(1, k)}
            if eaves is not None:
                ys |= {eaves - 0.45}
        if b.lod == 0:
            us |= set(bays)  # posts, so that each bay of infill can weather its own way
        us = sorted(u for u in us if u0 - 1e-6 <= u <= u1 + 1e-6)
        ys = sorted(y for y in ys if y0 - 1e-6 <= y <= y1 + 1e-6)
        if plaster:
            self.grid = (us, ys)
        tone = b.tone(0.1) if tone is None else tone
        off = b.off()
        shade = {k: (b.rng.uniform(-0.13, 0.13), b.rng.uniform(0.86, 1.0)) for k in range(len(bays) + 1)} if bays and b.lod == 0 else {}
        for i in range(len(us) - 1):
            for j in range(len(ys) - 1):
                cu, cy = (us[i] + us[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
                if any(o.u0 < cu < o.u1 and o.y0 < cy < o.y1 for o in ops):
                    continue
                q = [(us[i], ys[j]), (us[i + 1], ys[j]), (us[i + 1], ys[j + 1]), (us[i], ys[j + 1])]
                for c in clips:
                    q = clip(q, *c) if q else q
                if len(q) < 3:
                    continue
                g = [grime * (1 - (0.4 * smooth01(eaves - 0.45, eaves, y) if eaves is not None else 0)) for _, y in q]
                pts = [self.pt(u, y, n + (self.bulge(u, y) if plaster else 0.0) - (0.014 if boarded else 0.0)) for u, y in q]
                if boarded:
                    g = [x * 0.35 for x in g]  # seen only through the gaps
                dt, dg = shade.get(sum(1 for p_ in bays if p_ < cu), (0.0, 1.0))
                g = [x * dg for x in g]
                t = TILE.get(mat, 1.0)
                uv = [(u / t + off[0], y / t + off[1]) for u, y in q]
                b.face(pts, mat, uv=uv, tone=tone + dt, grime=g, moss=moss)
        if boarded:
            self.boards(y0, y1, ops, clips, n, u0, u1, tone, grime, eaves, moss)

    def proud(self, poly):
        """A depth that clears every corner of the infill's grid around a polygon lying on it."""
        def around(values, lo, hi):
            a = max([v for v in values if v <= lo] or values[:1])
            c = min([v for v in values if v >= hi] or values[-1:])
            return [v for v in values if a <= v <= c]

        us = around(self.grid[0], min(u for u, _ in poly), max(u for u, _ in poly))
        ys = around(self.grid[1], min(y for _, y in poly), max(y for _, y in poly))
        return max(self.bulge(u, y) for u in us for y in ys) + 0.0045

    def bulge(self, u, y):
        """How far the daub stands off the true face of the wall here (nothing at holes and corners)."""
        # nothing at the panel's own edges either: flat pieces join on there
        fade = min(1.0, u / 0.25, (self.L - u) / 0.25, (y - self.span[0]) / 0.25, (self.span[1] - y) / 0.25)
        for o in self.holes:
            du = max(o.u0 - u, u - o.u1, 0.0)
            dy = max(o.y0 - y, y - o.y1, 0.0)
            fade = min(fade, math.hypot(du, dy) / 0.3)
        if fade <= 0 or self.b.coarse > 1.8:  # (the church: dressed flat work joins its plaster everywhere)
            return 0.0
        p = self.pt(u, y)
        return fade * (noise.noise(p * 1.9) * 0.024 + noise.noise(p * 5.0 + V((3, 1, 7))) * 0.008)

    def boards(self, y0, y1, ops, clips, n, u0, u1, tone, grime, eaves, moss):
        """Upright boards, one by one, each with its own width, set, colour and worn arrises."""
        b = self.b
        rng = b.rng
        t = TILE["boards"]
        edges = sorted({u0, u1} | {x for o in ops for x in (o.u0, o.u1) if u0 < x < u1})
        for a, c in zip(edges, edges[1:]):
            if c - a < 0.02:
                continue
            k = max(1, round((c - a) / 0.215))
            widths = [rng.uniform(0.75, 1.25) for _ in range(k)]
            ua = a
            for wd in widths:
                ub = ua + (c - a) * wd / sum(widths)
                holes = sorted((o.y0, o.y1) for o in ops if o.u0 - 0.001 <= ua and ub <= o.u1 + 0.001)
                spans, y = [], y0
                for h0, h1 in holes:
                    if h0 > y:
                        spans.append((y, h0))
                    y = max(y, h1)
                if y < y1:
                    spans.append((y, y1))
                z = n + rng.uniform(-0.004, 0.004)
                tn = tone + rng.uniform(-0.17, 0.17)
                # a painted board's middle, away from the drawn joints of the sheet
                col = rng.randrange(8)
                su = (col * 57 + 16) / 512
                sv = rng.random()
                for ya, yb in spans:
                    l, r = ua + 0.0035, ub - 0.0035
                    c_ = min(0.008, (r - l) * 0.2)
                    for x0_, x1_, z0_, z1_ in ((l, l + c_, z - 0.012, z), (l + c_, r - c_, z, z), (r - c_, r, z, z - 0.012)):
                        q = [(x0_, ya, z0_), (x1_, ya, z1_), (x1_, yb, z1_), (x0_, yb, z0_)]
                        poly = [(x, yy) for x, yy, _ in q]
                        for cl in clips:
                            poly = clip(poly, *cl) if poly else poly
                        if len(poly) < 3:
                            continue
                        depth = lambda x: z0_ if x1_ - x0_ < 1e-6 else z0_ + (z1_ - z0_) * min(max((x - x0_) / (x1_ - x0_), 0), 1)
                        g = [grime * (1 - (0.4 * smooth01(eaves - 0.45, eaves, yy) if eaves is not None else 0)) for _, yy in poly]
                        b.face([self.pt(x, yy, depth(x)) for x, yy in poly], "boards", grime=g, tone=tn, moss=moss,
                               uv=[(su + (x - l) / t * 0.35, sv + yy / t) for x, yy in poly])
                ua = ub

    def chips(self, u0, u1, y0, y1, way):
        """Plaster broken back to the clay where it meets a timber. The broken edge is the line u0..u1, y0..y1;
        way is the direction (du, dy) it spreads."""
        b = self.b
        if not self.infill or b.lod or not b.hewn:
            return
        rng = b.rng
        length = math.hypot(u1 - u0, y1 - y0)
        f = rng.uniform(0.0, 0.5)
        while f < 1.0:
            size = rng.uniform(0.07, 0.34)
            end = min(1.0, f + size / length)
            if rng.random() < 0.42 / b.coarse ** 2 and end - f > 0.03:
                deep = rng.uniform(0.02, 0.075)
                pts = []
                for i in range(6):
                    g = f + (end - f) * i / 5
                    out = 0.0 if i in (0, 5) else deep * rng.uniform(0.35, 1.0)
                    pts.append((u0 + (u1 - u0) * g, y0 + (y1 - y0) * g, out))
                line = [(u, y) for u, y, _ in pts]
                jag = [(u + way[0] * d, y + way[1] * d) for u, y, d in pts]
                if not any(o.u0 - 0.04 < u < o.u1 + 0.04 and o.y0 - 0.04 < y < o.y1 + 0.04 for o in self.holes for u, y in jag):
                    for i in range(5):
                        q = [line[i], line[i + 1], jag[i + 1], jag[i]]
                        q = [p_ for k_, p_ in enumerate(q) if all(math.dist(p_, o_) > 1e-4 for o_ in q[:k_])]
                        if len(q) < 3:
                            continue
                        area = sum(q[k_][0] * q[(k_ + 1) % len(q)][1] - q[(k_ + 1) % len(q)][0] * q[k_][1] for k_ in range(len(q)))
                        if abs(area) < 1e-6:
                            continue
                        if area < 0:
                            q = q[::-1]
                        b.face([self.pt(u, y, self.proud(q)) for u, y in q], "daub", tone=0.22, grime=0.62)
            f = end + rng.uniform(0.02, 0.3)

    def stonework(self, y1, out, u0, u1, openings=(), dressed=False, quoins=(True, True), y0=-0.6):
        """A footing laid stone by stone on its mortar. An end asked to run past the wall is a corner: the wall
        that starts there lays the quoins for both faces, turn and turn about."""
        b = self.b
        rng = b.rng
        gaps = sorted((o.u0 - 0.14, o.u1 + 0.14) for o in openings)
        corner0, corner1 = u0 < 0 and quoins[0], u1 > self.L and quoins[1]
        u0, u1 = max(u0, 0.0), min(u1, self.L)
        spans, x = [], u0
        for a, c in gaps:
            if a > x:
                spans.append((x, a))
            x = max(x, c)
        if x < u1:
            spans.append((x, u1))
        bed = out - 0.038  # the face of the mortar
        top = y1 - 0.025
        low = -0.1
        count = max(2, round((top - low) / ((0.27 if dressed else 0.175) * min(b.coarse, 1.9))))
        frac = [0.0, 0.57, 1.0] if count == 2 else [i / count for i in range(count + 1)]
        lines = [low + (top - low) * f for f in frac]
        phase = self.a.x * 3.1 + self.a.z * 1.7

        def line(i, u, a, c):
            if i in (0, len(lines) - 1):
                return lines[i] + noise.noise(V((u * 2.1 + phase, i * 5.3, 0))) * 0.022
            fade = min(1.0, max(0.0, min(u - a, c - u) / 0.4))
            return lines[i] + noise.noise(V((u * 1.6 + phase, i * 5.3, 0))) * 0.085 * fade

        lo_len, hi_len = (0.42, 0.62) if dressed else (0.21, 0.56)
        lo_len, hi_len = lo_len * b.coarse, hi_len * b.coarse
        for a, c in spans:
            start, stop = corner0 and a <= u0 + 1e-6, corner1 and c >= u1 - 1e-6
            if start:
                b.corners[0].append(self.pt(0, 0))
            # mortar behind the stones, and the sloped bed that sheds water off the top course
            ua, ub = (-bed if start else a), (self.L + bed if stop else c)
            m = b.tone(0.05, 0.3)
            off = b.off()
            k = max(1, int((ub - ua) / 0.5))
            xs = [ua + (ub - ua) * i / k for i in range(k + 1)]
            inner = [min(max(x, -0.02 if start else a), self.L + 0.02 if stop else c) for x in xs]
            for i in range(k):
                b.face([self.pt(xs[i], y0, bed), self.pt(xs[i + 1], y0, bed), self.pt(xs[i + 1], top - 0.03, bed),
                        self.pt(xs[i], top - 0.03, bed)], "lime", tone=m, grime=[0.3, 0.3, 0.55, 0.55], moss=0.25, uvoff=off)
                h0, h1 = y1 + 0.012 + rng.uniform(-0.012, 0.012), y1 + 0.012 + rng.uniform(-0.012, 0.012)
                b.face([self.pt(xs[i], top - 0.03, bed), self.pt(xs[i + 1], top - 0.03, bed),
                        self.pt(inner[i + 1], h1, 0.015), self.pt(inner[i], h0, 0.015)], "lime", tone=m + 0.08, grime=0.68,
                       moss=max(0.0, noise.noise(V((xs[i] * 2.3, phase, 0))) * 0.5), uvoff=off)
            for x, s, is_corner in ((a, -1, start), (c, 1, stop)):
                if not is_corner:
                    q = [self.pt(x, y0, bed), self.pt(x, y0, -0.02), self.pt(x, y1 + 0.012, -0.02), self.pt(x, top - 0.03, bed)]
                    b.face(q[::-1] if s < 0 else q, "lime", tone=m, grime=0.5)
            tall = []  # stretches of the next course already filled by a big stone from below
            for i in range(len(lines) - 1):
                even = i % 2 == 0
                x = a
                taken, tall = tall, []
                if start:
                    qa, qc = (0.44, 0.25) if even else (0.25, 0.44)
                    n1 = out + rng.uniform(-0.01, 0.012)
                    block(b, self, -n1, qa - 0.008 - rng.uniform(0, 0.04), line(i, 0.0, a, c) + 0.011,
                          line(i + 1, 0.0, a, c) - 0.011, -qc + 0.008, n1, b.tone(0.2, 0.47), bevel=rng.uniform(0.035, 0.055),
                          jitter=0.017, moss=0.3 if i == 0 else 0.0)
                    x = qa + 0.008
                end = c - ((0.25 if even else 0.44) if stop else 0.0)
                if stop:
                    def fill(i=i, a=a, c=c, end=end, m=b.m.copy()):
                        keep, b.m = b.m, m
                        um = (end + c) / 2
                        fieldstone(b, self, end + 0.007, c - 0.005, line(i, um, a, c) + 0.009, line(i + 1, um, a, c) - 0.009,
                                   bed - 0.004, out - 0.008, b.tone(0.2, 0.47))
                        b.m = keep

                    b.corners[1].append((self.pt(self.L, 0), fill))
                while end - x > 0.07:
                    covered = next((t_ for t_ in taken if t_[0] - 0.01 <= x < t_[1] - 0.01), None)
                    if covered:
                        x = covered[1]
                        continue
                    stop_at = min([t_[0] for t_ in taken if t_[0] > x] + [end])
                    wd = rng.uniform(lo_len, hi_len)
                    if stop_at - x - wd < lo_len * 0.7:
                        wd = stop_at - x
                        if wd > hi_len * 1.15:
                            wd *= 0.5
                    if wd < 0.06:
                        x += wd
                        continue
                    um = x + wd / 2
                    ya, yb = line(i, um, a, c), line(i + 1, um, a, c)
                    if not dressed and i + 2 < len(lines) and 0.2 < wd < 0.42 and rng.random() < 0.2:
                        yb = line(i + 2, um, a, c)  # a big one, two courses high
                        tall.append((x, x + wd))
                    n1 = out + rng.uniform(-0.018, 0.012 if dressed else 0.018)
                    turn = rng.uniform(-0.04, 0.04) * (0.3 if dressed else 1.0)
                    dy = 0.0
                    if not dressed and rng.random() < 0.035:  # one that has slipped
                        turn = rng.choice((-1, 1)) * rng.uniform(0.1, 0.2)
                        dy = -rng.uniform(0.012, 0.03)
                        n1 += 0.028
                    g = 1.0 - 0.3 * max(0.0, 0.6 - (ya + yb) * 3)
                    fieldstone(b, self, x + 0.007, x + wd - 0.007, ya + 0.008 + dy, yb - 0.008 - (0.0 if dressed else rng.random() * 0.02) + dy,
                               bed - 0.004, n1, b.tone(0.1 if dressed else 0.3, 0.47), turn, 0.35 if dressed else 1.5, g,
                               moss=max(0.0, noise.noise(V((um * 1.9, ya * 4, phase))) - 0.05) * (1.0 if i == 0 else 0.3))
                    x += wd
            # fallen and half buried stones and spills of earth along the foot
            x = a + rng.uniform(0.2, 0.8)
            while x < c - 0.25:
                wd = rng.uniform(0.08, 0.17)
                fieldstone(b, self, x, x + wd, -0.07, rng.uniform(0.015, 0.06), out - 0.02, out + rng.uniform(0.04, 0.09),
                           b.tone(0.15, 0.35), rng.uniform(-0.25, 0.25), 1.0, 0.7, moss=rng.uniform(0.0, 0.5))
                x += rng.uniform(0.6, 1.5)

    # timber members, standing proud of the infill (different depths so faces never share a plane)
    def post(self, u, y0, y1, w=0.17, d=0.048, n=0.0, **k):
        k.setdefault("major", True)
        k.setdefault("segs", 2 if y1 - y0 > 1.5 else 1)
        k.setdefault("wobble", 0.01)
        if self.b.lod and not k.get("back") and (u - w / 2 < 0.02 or u + w / 2 > self.L - 0.02):
            # a corner post: meet the next wall's on the corner, and come back to the wall on the inner side
            if self.b.lod == 1 or k.get("major"):
                start = u - w / 2 < 0.02
                lo, hi = (-d - n, u + w / 2) if start else (u - w / 2, self.L + d + n)
                nl, nh = (n + d, n + 0.004) if start else (n + 0.004, n + d)
                self.b.face([self.pt(lo, y0, nl), self.pt(hi, y0, nh), self.pt(hi, y1, nh), self.pt(lo, y1, nl)], "beam",
                            tone=k.get("tone") if k.get("tone") is not None else self.b.tone(), vaxis=UP)
                if self.b.lod == 1 and y0 > 1.5:
                    # up on a jetty the foot of the corner is seen from below
                    foot = [self.pt(lo, y0, nl), self.pt(hi, y0, nh), self.pt(max(lo, 0.0) if start else min(hi, self.L), y0, n)]
                    if (foot[1] - foot[0]).cross(foot[2] - foot[0]).y > 0:
                        foot.reverse()
                    self.b.face(foot, "beam", grime=0.5)
            return
        self.b.beam(self.pt(u, y0, n), self.pt(u, y1, n), w, d, out=self.n, **k)
        if y1 - y0 > 0.9 and n == 0.0 and k.get("mat", "beam") == "beam":
            for side in (-1, 1):
                x = u + side * (w / 2 - 0.012)
                if 0.1 < x + side * 0.08 < self.L - 0.1:
                    self.chips(x, x, y0 + 0.12, y1 - 0.12, (side, 0))
        if self.b.pegs and self.b.lod == 0 and k["major"] and y1 - y0 > 1.2:
            for y in (y0 + 0.075, y1 - 0.075):
                self.peg(u, y, n + d)

    def peg(self, u, y, n, r=0.022):
        """The head of an oak peg holding a joint."""
        p = self.pt
        tip = p(u, y, n + 0.016)
        ring_ = [p(u - r, y, n - 0.006), p(u, y - r, n - 0.006), p(u + r, y, n - 0.006), p(u, y + r, n - 0.006)]
        tone = self.b.tone(0.1, 0.68)
        for i in range(4):
            self.b.face([ring_[i], ring_[(i + 1) % 4], tip], "beam", tone=tone, grime=0.9 if i < 2 else 0.6)

    def rail(self, y, u0=0.0, u1=None, h=0.15, d=0.042, n=0.0, **k):
        u1 = self.L if u1 is None else u1
        if self.b.lod and not k.get("back"):
            u0 = -d - n if u0 < 0 else u0
            u1 = self.L + d + n if u1 > self.L else u1
        k.setdefault("segs", max(1, int((u1 - u0) / 1.8)))
        k.setdefault("wobble", 0.012)
        self.b.beam(self.pt(u0, y, n), self.pt(u1, y, n), h, d, out=self.n, **k)
        if n == 0.0 and u1 - u0 > 1.5 and k.get("mat", "beam") == "beam":
            a, c = max(u0, 0.15), min(u1, self.L - 0.15)
            self.chips(a, c, y + h / 2 - 0.012, y + h / 2 - 0.012, (0, 1))
            self.chips(a, c, y - h / 2 + 0.012, y - h / 2 + 0.012, (0, -1))

    def brace(self, p, q, w=0.12, d=0.034, n=0.0, **k):
        if self.b.lod and not k.get("back"):
            p, q = [(min(max(u, w * 0.75), self.L - w * 0.75), y) for u, y in (p, q)]
        k.setdefault("ends", (False, False))
        length = math.dist(p, q)
        a, c = self.pt(p[0], p[1], n), self.pt(q[0], q[1], n)
        if self.b.hewn and self.b.lod == 0 and length > 0.6:
            over = (c - a).normalized() * w * 0.45  # run into the timbers it meets, no wedge of daylight
            a, c = a - over, c + over
        self.b.beam(a, c, w, d, out=self.n, **k)
        if self.b.hewn and self.b.pegs and self.b.lod == 0 and length > 0.8 and w > 0.09:
            for f in (0.11 / length, 1 - 0.11 / length):
                self.peg(p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f, n + d - 0.002, 0.018)

    def reveal(self, o, depth=0.13, mat="beam", n=0.0, floor=True):
        """The four inner faces of an opening (LOD0 and LOD1)."""
        if self.b.lod == 2:
            return
        u0, u1, y0, y1 = o.u0, o.u1, o.y0, o.y1
        p = self.pt
        t = self.b.tone(0.1, 0.4)
        self.b.face([p(u0, y0, n), p(u0, y0, n - depth), p(u0, y1, n - depth), p(u0, y1, n)], mat, grime=0.65, tone=t)
        self.b.face([p(u1, y0, n - depth), p(u1, y0, n), p(u1, y1, n), p(u1, y1, n - depth)], mat, grime=0.65, tone=t)
        self.b.face([p(u0, y1, n), p(u0, y1, n - depth), p(u1, y1, n - depth), p(u1, y1, n)], mat, grime=0.5, tone=t, vaxis=self.d)
        if floor:
            self.b.face([p(u0, y0, n - depth), p(u0, y0, n), p(u1, y0, n), p(u1, y0, n - depth)], mat, grime=0.8, tone=t, vaxis=self.d)

    def pane(self, o, cell, n=-0.1, lit=False):
        """A glazed/painted square (col, row) of the `painted` sheet filling an opening."""
        col, row = cell
        u0, u1 = col / 4 + 0.004, (col + 1) / 4 - 0.004
        v0, v1 = 1 - (row + 1) / 4 + 0.004, 1 - row / 4 - 0.004
        q = [(o.u0, o.y0), (o.u1, o.y0), (o.u1, o.y1), (o.u0, o.y1)]
        self.poly(q, "painted", n, uv=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)], glow=1.0 if lit else 0.0)

    def window_opening(self, u, sill, w=0.75, h=0.72):
        return Opening(u - w / 2, u + w / 2, sill, sill + h)

    def window(self, u, sill, w=0.75, h=0.72, lit=False, kind="parchment", shutters="open", n=0.0, frame=True):
        """Call together with a panel that was given window_opening(u, sill, w, h)."""
        b = self.b
        o = self.window_opening(u, sill, w, h)
        cell = ((1 if lit else 0) if kind == "leaded" else (3 if lit else 2), 0)
        if b.lod == 2:
            self.pane(o, cell, n + 0.015, lit)
            return o
        if b.lod == 1:
            self.pane(o, cell, n, lit)
        else:
            self.reveal(o, 0.12, n=n)
            if b.hewn and kind == "parchment":
                self.casement(o, cell, n - 0.1, lit)
            else:
                self.pane(o, cell, n - 0.11, lit)
        if frame:
            fw = 0.085
            tone = b.tone()
            self.post(o.u0 - fw / 2, sill - 0.02, sill + h + 0.02, fw, 0.052, n, tone=tone, major=False, segs=1)
            self.post(o.u1 + fw / 2, sill - 0.02, sill + h + 0.02, fw, 0.052, n, tone=tone, major=False, segs=1)
            self.rail(sill + h + fw / 2, o.u0 - fw - 0.03, o.u1 + fw + 0.03, fw + 0.02, 0.064, n, tone=tone, segs=1)
            self.rail(sill - fw / 2, o.u0 - fw - 0.05, o.u1 + fw + 0.05, fw, 0.11, n, tone=tone + 0.08, segs=1)
        if shutters:
            for side, edge in ((-1, o.u0 - 0.1), (1, o.u1 + 0.1)):
                state = shutters
                if shutters == "one":
                    state = "open" if side < 0 else "closed"
                sw = w / 2
                if state == "open":
                    a0, a1 = sorted((edge, edge + side * sw))
                    swing = b.rng.uniform(0.0, 0.06)  # not quite flat on the wall
                    self.leaf(a0, a1, sill, sill + h, n + 0.045, swing if side > 0 else 0, swing if side < 0 else 0,
                              strap=-side)
                else:
                    a0, a1 = sorted((u, u + side * sw))
                    self.leaf(a0 + 0.006, a1 - 0.006, sill + 0.012, sill + h - 0.012, n - 0.06, strap=side)
        return o

    def casement(self, o, cell, n, lit):
        """Six panes of scraped horn or parchment, each sagging its own way, held in a wooden lattice."""
        b = self.b
        col, row = cell
        su0, su1 = col / 4 + 0.004, (col + 1) / 4 - 0.004
        sv0, sv1 = 1 - (row + 1) / 4 + 0.004, 1 - row / 4 - 0.004
        W, H = o.u1 - o.u0, o.y1 - o.y0
        for i in range(3):
            for j in range(2):
                fr = [(i / 3, j / 2), ((i + 1) / 3, j / 2), ((i + 1) / 3, (j + 1) / 2), (i / 3, (j + 1) / 2)]
                q = [(self.pt(o.u0 + W * a, o.y0 + H * c, n), (su0 + (su1 - su0) * a, sv0 + (sv1 - sv0) * c)) for a, c in fr]
                a, c = (i + 0.5) / 3 + b.rng.uniform(-0.06, 0.06), (j + 0.5) / 2 + b.rng.uniform(-0.09, 0.09)
                m = (self.pt(o.u0 + W * a, o.y0 + H * c, n + b.rng.uniform(-0.012, 0.014)),
                     (su0 + (su1 - su0) * a, sv0 + (sv1 - sv0) * c))
                tone = 0.58 + b.rng.uniform(-0.16, 0.34)
                for k in range(4):
                    tri = [q[k], q[(k + 1) % 4], m]
                    b.face([p for p, _ in tri], "painted", uv=[v for _, v in tri], tone=tone, glow=1.0 if lit else 0.0)
        for a in (1 / 3, 2 / 3):
            u = o.u0 + W * a
            b.beam(self.pt(u, o.y0, n + 0.012), self.pt(u, o.y1, n + 0.012), 0.022, 0.018, out=self.n, mat="plank",
                   chamfer=0.005, tone=0.25, ends=(False, False))
        b.beam(self.pt(o.u0, o.y0 + H / 2, n + 0.014), self.pt(o.u1, o.y0 + H / 2, n + 0.014), 0.024, 0.02, out=self.n,
               mat="plank", chamfer=0.005, tone=0.22, ends=(False, False))

    def planks(self, u0, u1, y0, y1, back0, back1, thick, mat, tone, ledges, strap, behind):
        """A leaf made of separate boards on ledges, hung on iron straps."""
        b = self.b
        rng = b.rng
        p = self.pt
        W = u1 - u0
        k = max(2, round(W / 0.14))
        widths = [rng.uniform(0.75, 1.25) for _ in range(k)]
        ua = u0
        back = lambda u: back0 + (back1 - back0) * (u - u0) / W
        for wd in widths:
            ub = ua + W * wd / sum(widths)
            um = (ua + ub) / 2
            j = rng.uniform(-0.003, 0.003)
            dy0, dy1 = rng.uniform(-0.006, 0.008), rng.uniform(-0.008, 0.006)
            b.beam(p(um, y0 + dy0, back(um) + j), p(um, y1 + dy1, back(um) + j), ub - ua - 0.006, thick, out=self.n,
                   mat=mat, chamfer=0.006, tone=tone + rng.uniform(-0.16, 0.16), back=behind, ends=(True, True))
            ua = ub
        front = lambda u: back(u) + thick + 0.002
        if ledges:
            for y in (y0 + (y1 - y0) * 0.17, y1 - (y1 - y0) * 0.17):
                b.beam(p(u0 + 0.015, y, front(u0)), p(u1 - 0.015, y, front(u1)), 0.075, 0.022, out=self.n, mat="plank",
                       chamfer=0.008, tone=tone - 0.12)
                top = 0.022
                if strap:
                    hu, fu = (u0, u0 + W * 0.82) if strap < 0 else (u1, u1 - W * 0.82)
                    b.beam(p(hu, y, front(hu) + top), p(fu, y, front(fu) + top), 0.032, 0.007, out=self.n, mat="iron",
                           chamfer=0.002, tone=0.5)
                    if b.coarse < 1.4:
                        b.cyl(p(hu + strap * 0.01, y - 0.035, front(hu) + top), p(hu + strap * 0.01, y + 0.035, front(hu) + top), 0.011,
                              sides=8, mat="iron", tone=0.45)
                    for f in (0.15, 0.5, 0.92) if b.coarse < 1.4 else (0.5,):
                        x = hu + (fu - hu) * f
                        nail(b, self, x, y, front(x) + top + 0.007, 0.008)
                else:
                    for x in (u0 + 0.06, u1 - 0.06):
                        nail(b, self, x, y, front(x) + top, 0.008)
        if strap and ledges and b.coarse < 1.4:
            x = u1 - 0.035 if strap < 0 else u0 + 0.035
            ring(b, p(x, (y0 + y1) / 2, front(x) + 0.01), 0.032, self.n, 0.006)

    def leaf(self, u0, u1, y0, y1, n, lift0=0.0, lift1=0.0, mat="boards", tone=None, ledges=True, thick=0.032, strap=0):
        """A boarded panel (shutter, door leaf) standing at depth n; lift0/lift1 pull its sides off the wall."""
        b = self.b
        tone = b.tone() if tone is None else tone
        p = self.pt
        back0, back1 = n + lift0, n + lift1
        if b.hewn and b.lod == 0:
            self.planks(u0, u1, y0, y1, back0, back1, thick, mat, tone, ledges, strap, max(lift0, lift1) > 0.02 or n > 0.12)
            return
        front = [p(u0, y0, back0 + thick), p(u1, y0, back1 + thick), p(u1, y1, back1 + thick), p(u0, y1, back0 + thick)]
        off = b.off()
        b.face(front, mat, tone=tone, uvoff=off)
        if b.lod and thick < 0.05:
            return
        b.face([p(u0, y0, back0), front[0], front[3], p(u0, y1, back0)], mat, tone=tone - 0.1, uvoff=off)
        b.face([front[1], p(u1, y0, back1), p(u1, y1, back1), front[2]], mat, tone=tone - 0.1, uvoff=off)
        b.face([front[3], front[2], p(u1, y1, back1), p(u0, y1, back0)], mat, tone=tone, uvoff=off)
        b.face([p(u0, y0, back0), p(u1, y0, back1), front[1], front[0]], mat, tone=tone - 0.15, uvoff=off)
        if max(lift0, lift1) > 0.02 or n > 0.12:  # standing off the wall: seen from behind too
            b.face([p(u0, y0, back0), p(u0, y1, back0), p(u1, y1, back1), p(u1, y0, back1)], mat, tone=tone - 0.15, uvoff=off)
        if ledges and not b.lean:
            for y in (y0 + (y1 - y0) * 0.17, y1 - (y1 - y0) * 0.17):
                b.beam(p(u0 + 0.02, y, back0 + thick), p(u1 - 0.02, y, back1 + thick), 0.07, 0.022, out=self.n,
                       mat="plank", chamfer=0.006, tone=tone - 0.2)

    def door_opening(self, u, w=1.05, h=1.9, y0=0.18):
        return Opening(u - w / 2, u + w / 2, y0, y0 + h)

    def door(self, u, w=1.05, h=1.9, y0=0.18, n=0.0, step=True, hinge=-1, open_angle=0.0, frame=True, tone=None, ringed=True):
        """A shut plank door with ledges, strap hinges, ring, frame and stone step.
        The wall panel needs door_opening(u, w, h, y0). Doors that open in the game have their ring hung there: `ringed` False."""
        b = self.b
        o = self.door_opening(u, w, h, y0)
        tone = b.tone(0.15) if tone is None else tone
        if b.lod == 2:
            low = -0.3 if step else y0
            self.poly([(o.u0, low), (o.u1, low), (o.u1, o.y1), (o.u0, o.y1)], "boards", n + 0.015, tone=tone)
        elif b.lod == 1:
            self.poly([(o.u0, y0), (o.u1, y0), (o.u1, o.y1), (o.u0, o.y1)], "boards", n, tone=tone)
        else:
            self.reveal(o, 0.14, n=n, floor=False)
            count = max(4, round(w / 0.21))
            x = o.u0
            widths = [b.rng.uniform(0.8, 1.2) for _ in range(count)]
            total = sum(widths)
            for wd in widths:
                x1 = x + w * wd / total
                depth = n - 0.11 + b.rng.uniform(-0.004, 0.004)
                self.b.beam(self.pt((x + x1) / 2, y0, depth), self.pt((x + x1) / 2, o.y1, depth), x1 - x - 0.008,
                            0.035, out=self.n, mat="boards", chamfer=0.007, tone=tone + b.rng.uniform(-0.15, 0.15),
                            ends=(False, False))
                x = x1
            self.poly([(o.u0, y0), (o.u1, y0), (o.u1, o.y1), (o.u0, o.y1)], "boards", n - 0.135, grime=0.35)
            face = n - 0.072
            hu = o.u0 if hinge < 0 else o.u1
            for y in (y0 + 0.3, o.y1 - 0.32):
                end = hu - hinge * w * 0.78
                self.b.beam(self.pt(hu - hinge * 0.01, y, face), self.pt(end, y, face), 0.055, 0.014, out=self.n,
                            mat="iron", chamfer=0.004, tone=0.45)
                self.b.beam(self.pt(end, y - 0.04, face), self.pt(end, y + 0.04, face), 0.03, 0.016, out=self.n,
                            mat="iron", chamfer=0.003, tone=0.45)
            ru = o.u1 - 0.16 if hinge < 0 else o.u0 + 0.16
            if b.hewn:
                for y in (y0 + 0.3, o.y1 - 0.32):
                    for f in (0.08, 0.28, 0.5, 0.72, 0.93):
                        nail(b, self, hu - hinge * w * 0.78 * f, y, face + 0.014, 0.01)
                    b.cyl(self.pt(hu - hinge * 0.014, y - 0.05, face + 0.012), self.pt(hu - hinge * 0.014, y + 0.05, face + 0.012),
                          0.015, sides=10, mat="iron", tone=0.45)
                for y in (y0 + 0.62, o.y1 - 0.62):  # nail heads into the ledges behind
                    for i in range(count):
                        nail(b, self, o.u0 + w * (i + 0.5) / count + b.rng.uniform(-0.02, 0.02), y, n - 0.091, 0.008)
            if ringed:
                ring(b, self.pt(ru, y0 + 1.0, face + 0.028), 0.065, self.n, 0.011)
            self.b.beam(self.pt(ru, y0 + 1.04, face), self.pt(ru, y0 + 1.11, face), 0.045, 0.02, out=self.n,
                        mat="iron", chamfer=0.004)
        if frame:
            fw = 0.14
            t = b.tone()
            self.post(o.u0 - fw / 2, -0.05, o.y1 + 0.02, fw, 0.062, n, tone=t)
            self.post(o.u1 + fw / 2, -0.05, o.y1 + 0.02, fw, 0.062, n, tone=t)
            self.rail(o.y1 + 0.09, o.u0 - fw - 0.06, o.u1 + fw + 0.06, 0.18, 0.075, n, tone=t, segs=1)
        if step and b.lod < 2:
            t = b.tone()
            stone(b, self, o.u0 - 0.18, o.u1 + 0.18, -0.6, y0 - 0.004, n - 0.14, n + 0.34, t)
        return o

    def plinth(self, y1, out=0.07, u0=0.0, u1=None, openings=(), mat="rubble", stones=True, y0=-0.6, tone=None,
               quoins=(True, True)):
        """Rubble footing standing out from the wall, with an uneven top and a ledge."""
        b = self.b
        if b.hewn and b.lod == 0:
            self.stonework(y1, out, u0, self.L if u1 is None else u1, openings, dressed=mat == "ashlar", quoins=quoins)
            return
        u1 = self.L if u1 is None else u1
        gaps = sorted((o.u0 - 0.14, o.u1 + 0.14) for o in openings) if b.lod < 2 else []
        miter0, miter1 = u0 < 0, u1 > self.L  # asked to run past the wall's end: that is a corner
        u0, u1 = (0.0 if miter0 else u0), (self.L if miter1 else u1)
        spans, x = [], u0
        for a, c in gaps:
            if a > x:
                spans.append((x, a))
            x = max(x, c)
        if x < u1:
            spans.append((x, u1))
        tone = b.tone(0.08) if tone is None else tone
        for a, c in spans:
            k = 1 if b.lod else max(1, int((c - a) / 0.55))
            us = [a + (c - a) * i / k for i in range(k + 1)]
            tops = [y1 + (b.rng.uniform(-0.05, 0.05) if b.lod == 0 else 0) for _ in us]
            outs = [out + (b.rng.uniform(-0.018, 0.022) if b.lod == 0 else 0) for _ in us]
            off = b.off()
            start, stop = miter0 and a <= u0 + 1e-6, miter1 and c >= u1 - 1e-6
            if start:
                tops[0], outs[0] = y1, out
            if stop:
                tops[-1], outs[-1] = y1, out

            def at(i, y, q):  # q: how far out; at a corner the end also runs that far along
                u = -q if start and i == 0 else self.L + q if stop and i == k else us[i]
                return self.pt(u, y, q)

            for i in range(k):
                ol, orr = outs[i], outs[i + 1]
                mid = 0.3
                pts = [at(i, y0, ol + 0.02), at(i + 1, y0, orr + 0.02), at(i + 1, mid, orr + 0.015), at(i, mid, ol + 0.015)]
                upper = [pts[3], pts[2], at(i + 1, tops[i + 1], orr - 0.015), at(i, tops[i], ol - 0.015)]
                if b.lod == 2:
                    b.face(pts[:2] + upper[2:], mat, tone=tone, uvoff=off)
                else:
                    b.face(pts, mat, tone=tone, uvoff=off)
                    b.face(upper, mat, tone=tone, uvoff=off)
                if True:
                    b.face([at(i, tops[i], ol - 0.015), at(i + 1, tops[i + 1], orr - 0.015),
                            at(i + 1, tops[i + 1] + 0.02, -0.02), at(i, tops[i] + 0.02, -0.02)], mat, tone=tone + 0.08, uvoff=off, moss=0.12)
            if b.lod < 2:
                for u, t, o, s, corner in ((a, tops[0], outs[0], -1, start), (c, tops[-1], outs[-1], 1, stop)):
                    if not corner:
                        q = [self.pt(u, y0, o + 0.02), self.pt(u, y0, -0.02), self.pt(u, t + 0.02, -0.02), self.pt(u, t - 0.015, o - 0.015)]
                        b.face(q[::-1] if s < 0 else q, mat, tone=tone - 0.1)
            if b.lod == 0:
                if stones:
                    x = a + b.rng.uniform(0.2, 0.5)
                    while x < c - 0.2:
                        b.lump(self.pt(x, b.rng.uniform(0.0, 0.14), out + 0.01), b.rng.uniform(0.09, 0.17), mat,
                               squash=(1.2, 0.8, 0.6), moss=0.15)
                        x += b.rng.uniform(0.45, 1.1)


def stone(b, w, u0, u1, y0, y1, n0, n1, tone):
    """A dressed stone block (step) in front of a wall."""
    p = w.pt
    c = 0.015
    off = b.off()
    # stations along the step: (u, hollow, how far the nosing is rubbed back)
    st = [(u0, 0.0, 0.0), (u1, 0.0, 0.0)]
    if b.worn and b.lod == 0:
        m = (u0 + u1) / 2
        st[1:1] = [(m - 0.34, 0.006, 0.005), (m - 0.13, 0.03, 0.04), (m + 0.16, 0.026, 0.032), (m + 0.37, 0.004, 0.004)]
    inner = [min(max(u, u0 + c), u1 - c) for u, _, _ in st]
    front = [p(iu, y1 - h, n1 - c - r) for iu, (_, h, r) in zip(inner, st)]
    back = [p(iu, y1 - h * 0.35, n0) for iu, (_, h, r) in zip(inner, st)]
    lip = [p(u, y1 - c - h, n1 - r) for u, h, r in st]
    for i in range(len(st) - 1):
        worn = 0.1 * (st[i][1] > 0.02 or st[i + 1][1] > 0.02)
        b.face([front[i], front[i + 1], back[i + 1], back[i]], "ashlar", tone=tone + 0.05 + worn, uvoff=off, grime=1.2)
        b.face([lip[i], lip[i + 1], front[i + 1], front[i]], "ashlar", tone=tone + worn, uvoff=off, grime=1.2)
        b.face([p(st[i][0], y0, n1), p(st[i + 1][0], y0, n1), lip[i + 1], lip[i]], "ashlar", tone=tone, uvoff=off)
    b.face([p(u0, y0, n0), p(u0, y0, n1), lip[0], front[0], back[0]], "ashlar", tone=tone - 0.08, uvoff=off)
    b.face([p(u1, y0, n1), p(u1, y0, n0), back[-1], front[-1], lip[-1]], "ashlar", tone=tone - 0.08, uvoff=off)


# clear patches of the dressed stone sheet (u0, v0, u1, v1), for giving one stone one face
STONES = [(x0 / 1024, 1 - y1 / 1024, x1 / 1024, 1 - y0 / 1024) for x0, y0, x1, y1 in (
    (150, 22, 470, 196), (495, 22, 785, 196), (298, 224, 668, 403), (30, 427, 376, 618), (602, 427, 1008, 613),
    (332, 640, 753, 820), (202, 844, 518, 1012), (674, 844, 1012, 1012))]


def fieldstone(b, w, u0, u1, y0, y1, n0, n1, tone, turn=0.0, rough=1.0, grime=1.0, moss=0.0):
    """One rounded stone bedded in a wall: an uneven outline, a soft shoulder, a slightly domed face."""
    rng = b.rng
    cu, cy = (u0 + u1) / 2, (y0 + y1) / 2
    hu, hy = (u1 - u0) / 2, (y1 - y0) / 2
    r = min(hu, hy) * rng.uniform(0.3, 0.62)
    j = min(0.016, hy * 0.2) * rough
    ct, st = math.cos(turn), math.sin(turn)

    def jit():
        return rng.uniform(-j, j)

    outline = [(-hu + r, -hy + jit()), (hu - r, -hy + jit()), (hu + jit() * 0.5, -hy + r), (hu + jit() * 0.5, hy - r),
               (hu - r, hy + jit()), (-hu + r, hy + jit()), (-hu + jit() * 0.5, hy - r), (-hu + jit() * 0.5, -hy + r)]
    block = STONES[rng.randrange(len(STONES))]
    t = TILE["ashlar"]
    ou = rng.uniform(block[0] + hu / t, max(block[0] + hu / t, block[2] - hu / t))
    ov = rng.uniform(block[1] + hy / t, max(block[1] + hy / t, block[3] - hy / t))
    lean_u, lean_y = rng.uniform(-0.009, 0.009) * rough, rng.uniform(-0.012, 0.009) * rough
    rings = []
    for scale, shrink, n in ((0.99, 0.0, n0), (1.0, 0.0, n1 - 0.022), (1.0, min(0.028, hy * 0.45), n1)):
        ring_ = []
        for x, y in outline:
            x = x * scale - math.copysign(min(shrink, abs(x)), x)
            y = y * scale - math.copysign(min(shrink, abs(y)), y)
            x, y = x * ct - y * st, x * st + y * ct
            nn = n + (x / hu * lean_u + y / hy * lean_y if n > n0 else 0.0)
            ring_.append((w.pt(cu + x, cy + y, nn), (ou + x / t, ov + y / t)))
        rings.append(ring_)
    mid = (w.pt(cu + jit(), cy + jit(), n1 + rng.uniform(0.0, 0.012) * rough), (ou, ov))
    g = b.group()

    def f(pts, dirt):
        b.face([p for p, _ in pts], "ashlar", uv=[q for _, q in pts], group=g, tone=tone, grime=grime * dirt, moss=moss)

    for i in range(8):
        k = (i + 1) % 8
        f([rings[0][i], rings[0][k], rings[1][k], rings[1][i]], 0.55)
        f([rings[1][i], rings[1][k], rings[2][k], rings[2][i]], 0.9)
        f([rings[2][i], rings[2][k], mid], 1.0)


def block(b, w, u0, u1, y0, y1, n0, n1, tone, bevel=0.028, grime=1.0, moss=0.0, mat="ashlar", jitter=0.009):
    """A roughly squared stone with rounded arrises (a quoin): all six sides, in wall coordinates."""
    rng = b.rng
    lo, hi = (u0, y0, n0), (u1, y1, n1)
    bevel = min(bevel, min(hi[i] - lo[i] for i in range(3)) * 0.3)
    verts = {}
    for c in ((i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)):
        jit = [rng.uniform(-jitter, jitter) for _ in range(3)]
        for axis in range(3):
            p = [(hi if c[i] else lo)[i] + jit[i] for i in range(3)]
            for other in range(3):
                if other != axis:
                    p[other] += -bevel if c[other] else bevel
            verts[c, axis] = tuple(p)
    mid = w.pt((u0 + u1) / 2, (y0 + y1) / 2, (n0 + n1) / 2)
    g = b.group()
    off = b.off()

    def f(keys):
        pts = [w.pt(*verts[k]) for k in keys]
        centre = sum(pts, V((0, 0, 0))) / len(pts)
        nrm = (pts[1] - pts[0]).cross(pts[2] - pts[0])
        if nrm.dot(centre - mid) < 0:
            pts.reverse()
        b.face(pts, mat, group=g, tone=tone, grime=grime, moss=moss, uvoff=off)

    def corner(axis, side, p, q):
        c = [0, 0, 0]
        c[axis] = side
        others = [i for i in range(3) if i != axis]
        c[others[0]], c[others[1]] = p, q
        return tuple(c)

    for axis in range(3):
        for side in (0, 1):
            f([(corner(axis, side, p, q), axis) for p, q in ((0, 0), (1, 0), (1, 1), (0, 1))])
    for axis in range(3):  # the twelve rounded edges: those running along `axis`
        a1, a2 = [i for i in range(3) if i != axis]
        for s1 in (0, 1):
            for s2 in (0, 1):
                c0, c1 = [0, 0, 0], [0, 0, 0]
                c0[a1] = c1[a1] = s1
                c0[a2] = c1[a2] = s2
                c1[axis] = 1
                c0, c1 = tuple(c0), tuple(c1)
                f([(c0, a1), (c1, a1), (c1, a2), (c0, a2)])
    for c in ((i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)):
        f([(c, 0), (c, 1), (c, 2)])


def nail(b, w, u, y, n, r=0.009, mat="iron"):
    p = w.pt
    tip = p(u, y, n + 0.008)
    ring_ = [p(u - r, y, n - 0.002), p(u, y - r, n - 0.002), p(u + r, y, n - 0.002), p(u, y + r, n - 0.002)]
    for i in range(4):
        b.face([ring_[i], ring_[(i + 1) % 4], tip], mat, tone=0.62, grime=0.9)


def ring(b, c, r, normal, thick=0.012, mat="iron", sides=8, back=False):
    """A ring lying against a surface that faces `normal`; back=True for one that hangs free."""
    if back:
        ring(b, c, r, -V(normal), thick, mat, sides)
    if b.lod:
        return
    if b.hewn:
        sides = max(sides, 12)
    c, normal = V(c), V(normal).normalized()
    a = UP
    s = normal.cross(a)
    pts = [c + (s * math.sin(q) + a * math.cos(q)) * r for q in (2 * math.pi * i / sides for i in range(sides))]
    for i in range(sides):
        p, q = pts[i], pts[(i + 1) % sides]
        ro, qo = (p - c).normalized(), (q - c).normalized()
        for d0, d1 in ((-ro, normal), (normal, ro)):
            e0 = -qo if d0 == -ro else d0
            e1 = qo if d1 == ro else d1
            quad = [p + d0 * thick, q + e0 * thick, q + e1 * thick, p + d1 * thick]
            nn = [d0, e0, e1, d1]
            if (quad[1] - quad[0]).cross(quad[2] - quad[0]).dot(d0 + d1) < 0:
                quad, nn = quad[::-1], nn[::-1]
            b.face(quad, mat, normals=nn)


# ---------------------------------------------------------------- roofs

THATCH = dict(thick=0.40, sag=0.11, ragged=0.05, over=0.55, verge=0.42)
SHINGLE = dict(thick=0.09, sag=0.05, ragged=0.035, over=0.45, verge=0.32)
TILES = dict(thick=0.11, sag=0.04, ragged=0.008, over=0.42, verge=0.28)
ROOF_STYLE = {"thatch": THATCH, "straw": THATCH, "shingle": SHINGLE, "tile": TILES, "boards": SHINGLE, "plank": SHINGLE}


def slope(b, rows, mat, thick, sag=0.0, ragged=0.0, under=1, verges=(True, True), moss=0.0, tone=None,
          eave=True, lumps=None, columns=None, verge_to=None, top_edge=False, soffit_to=None):
    """One roof plane with thickness. rows: list of (left point, right point) on the TOP surface from the
    eave up to the ridge, left/right as seen from outside. under: number of row gaps to give an underside
    (-1 = all, for open sheds). verges: close the left/right edges."""
    rows = [(V(l), V(r)) for l, r in rows]
    width = max((r - l).length for l, r in rows)
    cols = columns or {0: max(2, int(width / 0.55)), 1: max(2, int(width / 2.2)), 2: 2}[b.lod]
    if b.lod == 2:
        keep = sorted({0, len(rows) - 1} | {i for i in range(1, len(rows) - 1)
                       if abs((rows[i][1] - rows[i][0]).length - (rows[i - 1][1] - rows[i - 1][0]).length) < 1e-3
                       and abs((rows[i + 1][1] - rows[i + 1][0]).length - (rows[i][1] - rows[i][0]).length) > 1e-3})
        rows = [rows[i] for i in keep]
    elif b.lod == 1 and len(rows) > 4:
        hipk = [i for i in range(1, len(rows) - 1)
                if abs((rows[i + 1][1] - rows[i + 1][0]).length - (rows[i][1] - rows[i][0]).length) > 1e-3
                and abs((rows[i][1] - rows[i][0]).length - (rows[i - 1][1] - rows[i - 1][0]).length) < 1e-3]
        rows = [rows[i] for i in sorted({0, len(rows) // 2, len(rows) - 1, *hipk})]
    lumps = (0.035 if mat in ("thatch", "straw") else 0.008) if lumps is None else lumps
    tone = b.tone(0.08) if tone is None else tone
    t = TILE[mat]
    off = b.off()
    nrows = len(rows)
    up0 = (rows[-1][0] + rows[-1][1]) / 2 - (rows[0][0] + rows[0][1]) / 2
    across = rows[0][1] - rows[0][0]
    nrm = across.cross(up0).normalized()
    top, uv, ms, gr = [], [], [], []
    plane = []  # the surface without its lumps: the underside follows this, so it cannot rise off the walls
    dist = 0.0
    for i, (l, r) in enumerate(rows):
        if i:
            dist += ((l + r) / 2 - (rows[i - 1][0] + rows[i - 1][1]) / 2).length
        line, flat, luv, lm, lg = [], [], [], [], []
        h = i / (nrows - 1)
        for j in range(cols + 1):
            f = j / cols
            p = l.lerp(r, f)
            p.y -= sag * math.sin(math.pi * f) * (0.45 + 0.55 * h)
            if b.lod == 0:
                if i == 0 and ragged and (0 < j < cols or verges[0 if j == 0 else 1]):
                    p.y += b.rng.uniform(-ragged, ragged)
                    p += up0.normalized() * b.rng.uniform(-ragged, ragged)
            flat.append(p.copy())
            if b.lod == 0 and 0 < i < nrows - 1 and 0 < j < cols:
                p += nrm * noise.noise(b.m @ p * 1.7) * lumps * 2
            line.append(p)
            along = p.dot(across.normalized())
            luv.append((along / t + off[0], dist / t + off[1]))
            w = noise.noise((b.m @ p) * 0.55)
            lm.append(min(0.6, moss * max(0.0, w + 0.25) * 1.6 * (1.0 - 0.5 * h)))
            lg.append(1.0 - 0.18 * max(0.0, noise.noise((b.m @ p) * 1.1 + V((7, 0, 0)))) - (0.12 if i == 0 else 0))
        top.append(line)
        plane.append(flat)
        uv.append(luv)
        ms.append(lm)
        gr.append(lg)
    group = b.group()
    b.ends = {"verge": {}, "eave": {}}  # profile points where the verges stop short and at the eave corners

    def q(pts, uvs, mo, g, tn=tone, grp=group):
        b.face(pts, mat, uv=uvs, moss=mo, grime=g, tone=tn, group=grp)

    soft = mat in ("thatch", "straw")
    for i in range(nrows - 1):
        for j in range(cols):
            idx = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            pts = [top[a][c] for a, c in idx]
            if (pts[2] - pts[3]).length < 1e-4:
                idx, pts = idx[:3], pts[:3]
            if (pts[0] - pts[1]).length < 1e-4:
                continue
            q(pts, [uv[a][c] for a, c in idx], [ms[a][c] for a, c in idx], [gr[a][c] for a, c in idx], grp=group if soft else None)
    down = -nrm * thick
    bottom = [[p + down for p in line] for line in plane]
    # the underside stops plumb under the ridge: offset square to the slope it would cross over and show on the far side
    bottom[-1] = [p + V((0, -thick / max(nrm.y, 0.35), 0)) for p in plane[-1]]
    if soffit_to:  # (left, right, top) points the underside must run between: a half hip sits on the slopes' creases
        l, r, apex = soffit_to
        bottom = [[l.lerp(apex, i / (nrows - 1)).lerp(r.lerp(apex, i / (nrows - 1)), j / cols) for j in range(cols + 1)]
                  for i in range(nrows)]
    out = (-up0).normalized()
    gap = nrows - 1 if under < 0 else min(under, nrows - 1)

    sideways = across.normalized()
    stop = [nrows - 1, nrows - 1]  # each verge edge ends at its height in verge_to (where a half hip takes over)
    for side, y in enumerate(verge_to or ()):
        if y is not None:
            stop[side] = next((i for i, row in enumerate(rows) if row[side].y >= y - 0.002), nrows - 1)

    def bulge_at(i, j):
        """Which way the rounded edge swells at this point of the outline (two edges meet at a corner)."""
        d = V((0, 0, 0))
        if i == 0 and eave:
            d += out
        if j == 0 and verges[0]:
            d -= sideways
        if j == cols and verges[1]:
            d += sideways
        return d

    def rim(a_top, b_top, a_bot, b_bot, away, uvs, mo, rounded, swell):
        """Edge strip from two top points down to the two underside points."""
        (ua, va), (ub, vb) = uvs
        th = thick / t
        if rounded and b.lod == 0 and b.hewn:
            return cut_edge(b, mat, (a_top, b_top), (a_bot, b_bot), away, (ua, va, ub, vb), thick, mo, tone, swell)
        if rounded and b.lod == 0:
            s0, s1 = swell[0] * thick * 0.28, swell[1] * thick * 0.28
            m0, m1 = a_top.lerp(a_bot, 0.3) + s0, b_top.lerp(b_bot, 0.3) + s1
            n0, n1 = a_top.lerp(a_bot, 0.78) + s0 * 0.75, b_top.lerp(b_bot, 0.78) + s1 * 0.75
            chain = [(a_top, b_top, 1.0, 0), (m0, m1, 0.9, 0.35), (n0, n1, 0.68, 0.85), (a_bot, b_bot, 0.5, 1.15)]
        else:
            chain = [(a_top, b_top, 0.85, 0), (a_bot, b_bot, 0.55, 1.0)]
        ends = ([c[0] for c in chain], [c[1] for c in chain])
        g = b.group() if rounded else None
        for (p0, p1, g0, v0), (p2, p3, g1, v1) in zip(chain, chain[1:]):
            pts = [p2, p3, p1, p0]
            u = [(ua, va - v1 * th), (ub, vb - v1 * th), (ub, vb - v0 * th), (ua, va - v0 * th)]
            gg = [g1, g1, g0, g0]
            if (pts[1] - pts[0]).cross(pts[2] - pts[0]).dot(away) < 0:
                pts, u, gg = pts[::-1], u[::-1], gg[::-1]
            b.face(pts, mat, uv=u, grime=gg, moss=mo * 0.5, tone=tone, group=g)
        return ends

    if eave:
        for j in range(cols):
            e = rim(top[0][j], top[0][j + 1], bottom[0][j], bottom[0][j + 1], out,
                    (uv[0][j], uv[0][j + 1]), ms[0][j], soft, (bulge_at(0, j), bulge_at(0, j + 1)))
            if j == 0:
                b.ends["eave"][0] = e[0]
            if j == cols - 1:
                b.ends["eave"][1] = e[1]
    for i in range(nrows - 1):
        for side, j, sgn in ((0, 0, -1), (1, cols, 1)):
            if not verges[side] or i >= stop[side]:
                continue
            a, c = top[i][j], top[i + 1][j]
            if (a - c).length < 1e-4:
                continue
            away = across.normalized() * sgn
            if sgn < 0:
                e = rim(c, a, bottom[i + 1][j], bottom[i][j], away, (uv[i + 1][j], uv[i][j]), ms[i][j], soft,
                        (bulge_at(i + 1, j), bulge_at(i, j)))[0]
            else:
                e = rim(a, c, bottom[i][j], bottom[i + 1][j], away, (uv[i][j], uv[i + 1][j]), ms[i][j], soft,
                        (bulge_at(i, j), bulge_at(i + 1, j)))[1]
            if i == stop[side] - 1 and stop[side] < nrows - 1:
                b.ends["verge"][side] = e
    if top_edge:  # a roof that just stops at the top (lean-to) instead of meeting a ridge or a wall
        for j in range(cols):
            a, c = top[-1][j], top[-1][j + 1]
            pts = [c, a, bottom[-1][j], bottom[-1][j + 1]]
            if (pts[1] - pts[0]).cross(pts[2] - pts[0]).dot(up0) < 0:
                pts.reverse()
            b.face(pts, mat, grime=0.7, tone=tone - 0.1, uvoff=off)
    # underside (at every level: from below, the eaves would otherwise be a slot of open sky)
    if True:
        for i in range(nrows - 1):
            strips = range(cols) if i < gap else [j for j, v in ((0, verges[0]), (cols - 1, verges[1])) if v]
            for j in strips:
                pts = [bottom[i + 1][j], bottom[i + 1][j + 1], bottom[i][j + 1], bottom[i][j]]
                if (pts[0] - pts[1]).length < 1e-4:
                    pts = pts[1:]
                if b.lod == 0 and b.hewn and not soffit_to:
                    idx = [(i + 1, j), (i + 1, j + 1), (i, j + 1), (i, j)][-len(pts):]
                    b.face(pts, mat, uv=[uv[a][c] for a, c in idx], grime=0.45, tone=tone - 0.12, group=None)
                elif b.lod == 0 and b.hewn:
                    b.face(pts, mat, grime=0.45, tone=tone - 0.12, uvoff=off, vaxis=(1, 1, 0) if abs(sideways.x) < 0.5 else (0, 1, 1))
                else:
                    b.face(pts, mat, grime=0.45, tone=tone - 0.12, uvoff=off, vaxis=up0, group=None)
    if b.lod == 0 and soft and eave and b.hewn:
        # fine ends of straw poking out of the cut, too small to read as anything but roughness
        run = (top[0][-1] - top[0][0]).length
        along = across.normalized()
        for _ in range(int(run * 8)):
            f = b.rng.random() * cols
            j = min(int(f), cols - 1)
            f -= j
            high = top[0][j].lerp(top[0][j + 1], f)
            low = bottom[0][j].lerp(bottom[0][j + 1], f)
            depth = b.rng.uniform(0.35, 1.0)
            root = high.lerp(low, depth) + out * thick * 0.24
            tip = root + out * b.rng.uniform(0.02, 0.07) + V((b.rng.uniform(-0.03, 0.03), -b.rng.uniform(0.015, 0.075), 0))
            spike(b, root, tip, along, b.rng.uniform(0.006, 0.011), mat, tone=tone + b.rng.uniform(-0.05, 0.25),
                  grime=1.0 - 0.4 * depth)
    elif b.lod == 0 and soft and eave and b.tuft:
        # loose straw hanging ragged along the eave
        run = (top[0][-1] - top[0][0]).length
        along = across.normalized()
        for _ in range(int(run / b.tuft)):
            f = b.rng.random() * cols
            j = min(int(f), cols - 1)
            f -= j
            high = top[0][j].lerp(top[0][j + 1], f)
            low = bottom[0][j].lerp(bottom[0][j + 1], f)
            depth = b.rng.uniform(0.3, 0.85)
            root = high.lerp(low, depth) + out * thick * 0.16
            tip = root + out * b.rng.uniform(0.02, 0.11) + V((b.rng.uniform(-0.05, 0.05), -b.rng.uniform(0.07, 0.19), 0))
            spike(b, root, tip, along, b.rng.uniform(0.022, 0.045), mat, tone=tone + b.rng.uniform(0.0, 0.2),
                  grime=0.95 - 0.35 * depth)
    return top


def cut_edge(b, mat, tops, bots, away, uv, thick, moss, tone, swell):
    """The trimmed edge of a thatched roof: rounded over at the top, cut in ragged handfuls below. Points that
    two pieces share are jittered alike (by where they are), so the edge stays closed."""
    (a_top, b_top), (a_bot, b_bot) = tops, bots
    ua, va, ub, vb = uv
    t = TILE[mat]
    away = V(away)
    k = max(1, round((b_top - a_top).length / (0.11 * b.coarse)))
    profile = [(0.0, 0.0, 1.0, 0.0), (0.13, 0.25, 1.0, 0.0), (0.43, 0.34, 0.9, 0.6), (0.77, 0.28, 0.75, 1.0),
               (1.06, 0.12, 0.55, 1.0), (1.0, 0.0, 0.45, 0.0)]  # down, swell, clean, how ragged
    cols = []
    for i in range(k + 1):
        f = i / k
        top, bot = a_top.lerp(b_top, f), a_bot.lerp(b_bot, f)
        s = V(swell[0]).lerp(V(swell[1]), f)
        line = []
        for down, sw, g, rag in profile:
            p = top.lerp(bot, down) + s * thick * sw
            if rag:
                w = b.m @ p
                r = noise.noise(w * 11.0)
                r2 = noise.noise(w * 27.0 + V((5, 2, 8)))
                out = s if s.length > 0.1 else V((0, 0, 0))
                p = p + (out * (r * 0.045 + r2 * 0.02) + V((0, -max(0.0, r + 0.2) * 0.055 + r2 * 0.015, 0))) * rag
                g *= 1.0 + 0.35 * r2 + 0.2 * r
            line.append((p, down * thick / t, min(1.0, g)))
        along = (b_top - a_top).normalized()
        cols.append((line, top.dot(along) / t, va + (vb - va) * f))
    g = b.group()
    for i in range(k):
        (l0, u0, _), (l1, u1, _) = cols[i], cols[i + 1]
        v0 = v1 = 0.0
        for m in range(len(profile) - 1):
            pts = [l0[m + 1][0], l1[m + 1][0], l1[m][0], l0[m][0]]
            uvs = [(u0, v0 - l0[m + 1][1]), (u1, v1 - l1[m + 1][1]), (u1, v1 - l1[m][1]), (u0, v0 - l0[m][1])]
            gg = [l0[m + 1][2], l1[m + 1][2], l1[m][2], l0[m][2]]
            way = away if m < len(profile) - 2 else away * 0.3 + V((0, -1, 0))  # the last strip is the underlip
            if (pts[1] - pts[0]).cross(pts[2] - pts[0]).dot(way) < 0:
                pts, uvs, gg = pts[::-1], uvs[::-1], gg[::-1]
            b.face(pts, mat, uv=uvs, grime=gg, moss=moss * 0.5, tone=tone + (0.1 if m >= 2 else 0.0), group=g)
    # the profiles at the two ends, for closing the corners of a half hip
    pick = (0, 2, 3, 5)
    return ([cols[0][0][m][0] for m in pick], [cols[-1][0][m][0] for m in pick])


def spike(b, root, tip, side, width, mat="thatch", **k):
    """A wisp of straw: three faces to a point. Its open base must be buried in something."""
    root, tip = V(root), V(tip)
    axis = (tip - root).normalized()
    s = V(side) - axis * axis.dot(V(side))
    s.normalize()
    t = axis.cross(s)
    base = [root + s * width, root + (t * 0.8 - s * 0.5) * width, root - (t * 0.8 + s * 0.5) * width]
    mid = (base[0] + base[1] + base[2] + tip) / 4
    off = b.off()
    for i in range(3):
        q = [base[i], base[(i + 1) % 3], tip]
        if (q[1] - q[0]).cross(q[2] - q[0]).dot((q[0] + q[1] + q[2]) / 3 - mid) < 0:
            q.reverse()
        b.face(q, mat, vaxis=axis, uvoff=off, **k)


class Roof:
    """What gable_roof made: heights for clipping the gable walls under it."""

    def __init__(self, W, D, H, rise, hip):
        self.W, self.D, self.H, self.rise, self.hip = W, D, H, rise, hip
        self.tan = rise / (D / 2)
        self.hip_lift = 0.0  # a half hip rises inwards, so the gable wall under it goes higher than its eave

    def gable_clips(self, u_of_centre=None, end=1):
        """Half planes for the wall panel of a gable end wall of length D (u from 0 to D)."""
        D, H, t = self.D, self.H, self.tan
        out = [(-t, 1, H + 0.02), (t, 1, H + t * D + 0.02)]
        h = self.hip[0 if end < 0 else 1]
        if h is not None:
            out.append((0, 1, H + self.rise * h + self.hip_lift))
        return out

    def top_of_gable(self, end):
        h = self.hip[0 if end < 0 else 1]
        return self.H + self.rise if h is None else self.H + self.rise * h + self.hip_lift


def gable_roof(b, W, D, H, pitch=48, mat="thatch", hip=(None, None), thick=None, sag=None, over=None,
               verge=None, moss=0.3, under=1, ridge=True, rafters=None, barge=None, ends=(True, True),
               eaves=(True, True), tone=None, wall_at=None):
    """A roof over a W (x) by D (z) rectangle, ridge along x, with walls of height H.
    hip=(left, right): None for a full gable, or the fraction of the rise where a half hip starts (0.55).
    wall_at=(front, back): how far out from the middle the walls stand, where they are set back under the roof.
    under=-1 builds the whole underside (open barns). ends: whether each gable end has a verge
    (turn off where the roof runs into another one). eaves: (front, back)."""
    s = ROOF_STYLE[mat]
    thick = s["thick"] if thick is None else thick
    sag = s["sag"] if sag is None else sag
    over = s["over"] if over is None else over
    verge = s["verge"] if verge is None else verge
    tan = math.tan(math.radians(pitch))
    rise = D / 2 * tan
    lift = thick / math.cos(math.radians(pitch))
    ze = D / 2 + over
    ye = H - over * tan + lift
    yr = H + rise + lift
    roof = Roof(W, D, H, rise, hip)
    xl = -W / 2 - (verge if ends[0] else 0)
    xr = W / 2 + (verge if ends[1] else 0)
    htan = math.tan(math.radians(min(62, pitch + 8)))
    hipd = [0.0 if h is None else rise * (1 - h) / htan for h in hip]
    roof.hip_lift = verge * htan + lift - thick * math.sqrt(1 + htan * htan) + 0.05
    # rows: heights up the slope as fractions of (ye..yr)
    nr = 8 if b.lod == 0 else 4
    fr = [i / nr for i in range(nr + 1)]
    hf = [None if h is None else (H + rise * h + lift - ye) / (yr - ye) for h in hip]
    for f in hf:
        if f is not None:
            fr = [x for x in fr if abs(x - f) > 0.5 / nr or x in (0, 1)] + [f]
    fr = sorted(set(fr))

    def ends_at(f):
        e = [xl, xr]
        for k, sgn in ((0, 1), (1, -1)):
            if hf[k] is not None and f > hf[k]:
                e[k] += sgn * hipd[k] * (f - hf[k]) / (1 - hf[k])
        return e

    reach_in = [under, under]
    if under >= 0:
        # enough rows of soffit to reach in past the wall
        for k, z in enumerate(wall_at or (D / 2, D / 2)):
            reach_in[k] = next((i for i, f in enumerate(fr) if ze * (1 - f) <= z - 0.02), under)
    ridge_line = None
    verge_ends = {}
    for side, front in ((1, True), (-1, False)):
        rows = []
        for f in fr:
            y = ye + (yr - ye) * f
            z = side * ze * (1 - f)
            a, c = ends_at(f)
            l, r = (a, c) if side > 0 else (c, a)
            rows.append(((l, y, z), (r, y, z)))
        v = (ends[0], ends[1]) if side > 0 else (ends[1], ends[0])
        brk = [None if f is None else ye + (yr - ye) * f for f in hf]
        if side < 0:
            brk = brk[::-1]  # the back slope's left is the house's right
        line = slope(b, rows, mat, thick, sag, s["ragged"], reach_in[0 if front else 1], v, moss * (1.0 if side < 0 else 0.45), tone,
                     eave=eaves[0 if front else 1], verge_to=brk)
        for j, chain in b.ends["verge"].items():
            verge_ends[(side, j if side > 0 else 1 - j)] = chain  # keyed by slope and the house's end
        if side > 0:
            ridge_line = line[-1]
    for k, sgn in ((0, -1), (1, 1)):
        if hf[k] is None:
            continue
        x0 = xl if sgn < 0 else xr
        yb = ye + (yr - ye) * hf[k]
        zb = ze * (1 - hf[k])
        apex = (x0 - sgn * hipd[k], yr, 0)
        rows = []
        for f in (0, 0.5, 1):
            a, c = V((x0, yb, sgn * zb)), V((x0, yb, -sgn * zb))
            rows.append((a.lerp(V(apex), f), c.lerp(V(apex), f)))
        corners = [V((x0, yb, side * zb)) - V((0, ze, side * (yr - ye))).normalized() * thick for side in (sgn, -sgn)]
        ridge_under = V((x0 - sgn * hipd[k], yr - thick / math.cos(math.radians(pitch)), 0))
        slope(b, rows, mat, thick, 0.0, s["ragged"], -1, (False, False), moss * 0.6, tone, lumps=0.01,
              soffit_to=(corners[0], corners[1], ridge_under))
        hip_ends = b.ends["eave"]
        # join the edge profiles that end at each corner of the hip: the slope's verge and the hip's eave
        for side in (1, -1):
            p = V((x0, yb, side * zb))
            va = verge_ends.get((side, k))
            ha = hip_ends.get(0 if (side > 0) == (sgn > 0) else 1)
            if not va or not ha:
                continue
            count = max(len(va), len(ha))
            va = va + [va[-1]] * (count - len(va))
            ha = ha + [ha[-1]] * (count - len(ha))
            inside = p + V((-sgn * thick, -thick * 0.45, -side * thick))
            for i in range(count - 1):
                q = []
                for v in (va[i], va[i + 1], ha[i + 1], ha[i]):
                    if all((v - w).length > 1e-4 for w in q):
                        q.append(v)
                if len(q) < 3:
                    continue
                n = (q[1] - q[0]).cross(q[2] - q[0])
                if n.dot((q[0] + q[1] + q[2]) / 3 - inside) < 0:
                    q.reverse()
                b.face(q, mat, tone=0.42, grime=0.6)
    a, c = ends_at(1.0)
    if ridge:
        ridge_cap(b, a, c, yr, sag, mat, moss, pitch)
    if rafters is None:
        rafters = True
    if rafters and b.lod == 0 and under >= 0:
        k = max(2, round(W / 0.8))
        for side in (1, -1):
            if not eaves[0 if side > 0 else 1]:
                continue
            for i in range(k + 1):
                x = -W / 2 + 0.08 + (W - 0.16) * i / k
                y = H - 0.085
                reach = max(over - 0.26, 0.1)
                drop = sag * math.sin(math.pi * (x - xl) / (xr - xl)) * 0.45
                if b.hewn:
                    y = H + 0.008
                    x += b.rng.uniform(-0.035, 0.035)
                b.beam((x, y - drop + 0.1 * tan, side * (D / 2 - 0.1)), (x, y - drop - reach * tan, side * (D / 2 + reach)),
                       0.09, 0.1, out=(0, -1, 0), back=True, chamfer=0.01, ends=(False, True))
    if barge is None:
        barge = mat not in ("thatch", "straw")
    if barge and b.lod < 2:
        for k, x, sgn in ((0, xl, -1), (1, xr, 1)):
            if not ends[k]:
                continue
            f1 = hf[k] if hf[k] is not None else 1.0
            for side in (1, -1):
                p0 = V((x, ye - thick * 0.8, side * (ze + 0.02)))
                p1 = V((x, ye + (yr - ye) * f1 - thick * 0.8, side * ze * (1 - f1)))
                b.beam(p0 + V((sgn * 0.005, 0, 0)), p1 + V((sgn * 0.005, 0, 0)), 0.17, 0.04, out=(sgn, 0, 0),
                       back=True, chamfer=0.01)
    return roof


def ridge_cap(b, x0, x1, y, sag, mat, moss=0.3, pitch=48):
    """The roll of straw, or the ridge boards, along a ridge running in x."""
    thatchy = mat in ("thatch", "straw")
    n = {0: max(3, int((x1 - x0) / 0.5)), 1: 4, 2: 2}[b.lod]
    t = TILE[mat]
    off = b.off()
    w = 0.34 if thatchy else 0.13
    drop = w * math.tan(math.radians(pitch))
    if thatchy:
        low = -(w + 0.04) * math.tan(math.radians(pitch)) - 0.05
        sec = [(w + 0.04, low), (w * 0.75, -drop * 0.45 + 0.13), (0, 0.17), (-w * 0.75, -drop * 0.45 + 0.13), (-w - 0.04, low)]
    else:
        sec = [(w, -drop - 0.025), (0, 0.055), (-w, -drop - 0.025)]
    if b.lod == 2:
        sec = [sec[0], sec[len(sec) // 2], sec[-1]]
    rings = []
    for i in range(n + 1):
        f = i / n
        yy = y - sag * math.sin(math.pi * f)
        j = b.rng.uniform(-0.02, 0.02) if b.lod == 0 else 0
        x = x0 + (x1 - x0) * f
        rings.append([V((x, yy + dy + j, z)) for z, dy in sec])
    g = b.group()
    m = mat if thatchy else "plank" if mat == "shingle" else mat
    tm = TILE[m]
    for i in range(n):
        for k in range(len(sec) - 1):
            pts = [rings[i][k], rings[i + 1][k], rings[i + 1][k + 1], rings[i][k + 1]]
            u = [(p.x / tm + off[0], (p.z if thatchy else p.x) / tm + off[1]) for p in pts]
            if not thatchy:
                u = [(p.x / tm, abs(p.z) / tm) for p in pts]
            moss_v = moss * max(0.0, noise.noise(pts[0] * 1.3) + 0.45)
            b.face(pts, m, uv=u, tone=0.42 if thatchy else 0.35, moss=moss_v, group=g if thatchy else None,
                   grime=[0.8 if k in (0, len(sec) - 2) else 1.0] * 4)
    for i, sgn in ((0, -1), (n, 1)):
        q = list(rings[i])
        if (q[1] - q[0]).cross(q[2] - q[0]).x * sgn < 0:
            q.reverse()
        b.face(q, m, tone=0.35, grime=0.75)
    if thatchy and b.lod == 0:
        # hazel rods pinned across the roll
        for side in (1, -1):
            pts = []
            for i in range(n + 1):
                p = rings[i][1 if side > 0 else 3]
                pts.append(p + V((0, 0.012, side * 0.012)))
            for i in range(n):
                b.cyl(pts[i], pts[i + 1], 0.012, sides=3, mat="beam", caps=(False, False), tone=0.55)
        for i in range(n):
            for side in (1, -1):
                k = 1 if side > 0 else 3
                p, q = rings[i][k], rings[i + 1][k]
                b.cyl(p + V((0, 0.02, side * 0.02)), q + V((0, 0.05, side * 0.0)), 0.011, sides=3, caps=(False, False), tone=0.6)
        for _ in range(int((x1 - x0) / (b.tuft * 2.2)) if b.tuft else 0):
            i = b.rng.randrange(n)
            root = rings[i][2].lerp(rings[i + 1][2], b.rng.random()) - V((0, 0.035, 0))
            tip = root + V((b.rng.uniform(-0.09, 0.09), b.rng.uniform(0.09, 0.17), b.rng.uniform(-0.09, 0.09)))
            spike(b, root, tip, (1, 0, 0), 0.028, mat, tone=0.55 + b.rng.uniform(0.0, 0.2))


def chimney(b, x, z, y0, y1, w=0.62, d=0.55, mat="rubble"):
    """A stone stack with a capping slab and flue."""
    with b.at(x, 0, z):
        h = w / 2
        e = d / 2
        tone = b.tone(0.1)
        off = b.off()
        k = 0.86
        lo = [(-h, y0, e), (h, y0, e), (h, y0, -e), (-h, y0, -e)]
        hi = [(-h * k + 0.02, y1, e * k), (h * k + 0.02, y1, e * k), (h * k + 0.02, y1, -e * k), (-h * k + 0.02, y1, -e * k)]
        for i in range(4):
            j = (i + 1) % 4
            b.face([lo[i], lo[j], hi[j], hi[i]], mat, tone=tone, uvoff=off, grime=[0.9, 0.9, 0.55, 0.55])
        if b.lod == 2:
            b.face(hi, mat, tone=tone, grime=0.4)
            return
        c, t = 0.07, 0.11
        b.box((-h * k - c + 0.02, y1, -e * k - c), (h * k + c + 0.02, y1 + t, e * k + c), "ashlar", tone=tone - 0.1, grime=0.6)
        b.box((-h * 0.45 + 0.02, y1 + t, -e * 0.45), (h * 0.45 + 0.02, y1 + t + 0.14, e * 0.45), "rubble", skip=("-y", "+y"), grime=0.5)
        yf = y1 + t + 0.139
        b.face([(-h * 0.45 + 0.02, yf, e * 0.45), (h * 0.45 + 0.02, yf, e * 0.45),
                (h * 0.45 + 0.02, yf, -e * 0.45), (-h * 0.45 + 0.02, yf, -e * 0.45)], "iron", grime=0.2)


# ---------------------------------------------------------------- writing the kit

def material(name):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
    return m


def warp(p, amp, lean=(0.0, 0.0, 0.0, 0.0)):
    """A little out of true: the walls lean and the whole thing twists. Lines along x, y or z stay straight,
    so one long face still meets a row of short ones without a crack."""
    h = max(p.y, 0.0) * amp
    a, c, d, e = lean
    return V((p.x + h * (a + c * p.z / 6), p.y, p.z + h * (d + e * p.x / 8)))


def make_object(name, faces, amp, lean=(0.0, 0.0, 0.0, 0.0)):
    verts, polys, uvs, cols, mats, normals = [], [], [], [], [], []
    index = {}
    slots = []
    soft = {}
    prepared = []
    for pts, uv, nrm, col, mat, group in faces:
        pts = [warp(p, amp, lean) for p in pts]
        n = V((0, 0, 0))
        for i in range(len(pts)):
            a, c = pts[i], pts[(i + 1) % len(pts)]
            n += V(((a.y - c.y) * (a.z + c.z), (a.z - c.z) * (a.x + c.x), (a.x - c.x) * (a.y + c.y)))
        keys = [(round(p.x, 4), round(p.y, 4), round(p.z, 4)) for p in pts]
        if len(set(keys)) < len(keys):
            seen, keep = set(), []
            for i, k in enumerate(keys):
                if k not in seen:
                    seen.add(k)
                    keep.append(i)
            if len(keep) < 3:
                continue
            pts, uv, col, keys = [pts[i] for i in keep], [uv[i] for i in keep], [col[i] for i in keep], [keys[i] for i in keep]
            nrm = [nrm[i] for i in keep] if nrm else None
        if n.length < 1e-10:
            continue
        if group is not None:
            for k in keys:
                soft[(group, k)] = soft.get((group, k), V((0, 0, 0))) + n
        prepared.append((pts, uv, nrm, col, mat, group, keys, n.normalized()))
    for pts, uv, nrm, col, mat, group, keys, fn in prepared:
        face = []
        for i, (p, k) in enumerate(zip(pts, keys)):
            vk = (group if group is not None else -1, k)
            if vk not in index:
                index[vk] = len(verts)
                verts.append((p.x, -p.z, p.y))
            face.append(index[vk])
            if nrm:
                q = nrm[i].normalized()
            elif group is not None:
                q = soft[(group, k)].normalized()
                if q.dot(fn) < 0.35:
                    q = fn
            else:
                q = fn
            normals.append((q.x, -q.z, q.y))
        if len(set(face)) < 3:
            del normals[-len(face):]
            continue
        polys.append(face)
        uvs.extend(uv)
        cols.extend(col)
        if mat not in slots:
            slots.append(mat)
        mats.append(slots.index(mat))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], polys)
    for s in slots:
        me.materials.append(material(s))
    me.polygons.foreach_set("material_index", mats)
    me.polygons.foreach_set("use_smooth", [True] * len(polys))
    layer = me.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", [c for q in uvs for c in q])
    attr = me.color_attributes.new(name="Color", type="FLOAT_COLOR", domain="CORNER")
    attr.data.foreach_set("color", [c for q in cols for c in q])
    me.color_attributes.active_color_index = 0
    me.color_attributes.render_color_index = 0
    me.normals_split_custom_set(normals)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)


def triangles(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def build_kit(name, fn, seed=None, amp=0.012, directory="kits"):
    """Run fn(builder) once per level and write kits/<name>.glb. Returns triangle counts."""
    clear_scene()
    seed = seed if seed is not None else sum(ord(c) * (i + 7) for i, c in enumerate(name))
    rng = random.Random(seed + 77)
    lean = tuple(rng.choice((-1, 1)) * rng.uniform(0.3, 0.8) for _ in range(4))
    counts = []
    col = []
    for lod in (0, 1, 2):
        b = Builder(lod, seed)
        fn(b)
        b.finish()
        ob = make_object("%s_LOD%d" % (name, lod), b.faces, amp, lean)
        counts.append(triangles(ob))
        col = col or b.col
    verts, polys = [], []
    for q in col:
        polys.append(list(range(len(verts), len(verts) + len(q))))
        verts.extend((p.x, -p.z, p.y) for p in q)
    if polys:
        me = bpy.data.meshes.new(name + "_COL")
        me.from_pydata(verts, [], polys)
        ob = bpy.data.objects.new(name + "_COL", me)
        bpy.context.scene.collection.objects.link(ob)
        counts.append(triangles(ob))
    Path(directory).mkdir(exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(Path(directory) / (name + ".glb")), export_format="GLB", export_image_format="NONE",
        export_normals=True, export_texcoords=True, export_tangents=False, export_apply=True, export_yup=True,
        export_vertex_color="ACTIVE", export_materials="EXPORT",
    )
    print("%s: LOD0 %d  LOD1 %d  LOD2 %d  COL %s" % (name, counts[0], counts[1], counts[2], counts[3] if len(counts) > 3 else 0))
    return counts
