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
        self._group = 0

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
        us = {u0, u1}
        ys = {y0, y1}
        for o in ops:
            us |= {o.u0, o.u1}
            ys |= {o.y0, o.y1}
        if b.lod == 0:
            k = max(1, int((u1 - u0) / step))
            us |= {u0 + (u1 - u0) * i / k for i in range(1, k)}
            ys |= {y0 + 0.55}
            if eaves is not None:
                ys |= {eaves - 0.45}
        if b.lod == 0:
            us |= set(bays)  # posts, so that each bay of infill can weather its own way
        us = sorted(u for u in us if u0 - 1e-6 <= u <= u1 + 1e-6)
        ys = sorted(y for y in ys if y0 - 1e-6 <= y <= y1 + 1e-6)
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
                pts = [self.pt(u, y, n) for u, y in q]
                dt, dg = shade.get(sum(1 for p_ in bays if p_ < cu), (0.0, 1.0))
                g = [x * dg for x in g]
                t = TILE.get(mat, 1.0)
                uv = [(u / t + off[0], y / t + off[1]) for u, y in q]
                b.face(pts, mat, uv=uv, tone=tone + dt, grime=g, moss=moss)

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

    def brace(self, p, q, w=0.12, d=0.034, n=0.0, **k):
        if self.b.lod and not k.get("back"):
            p, q = [(min(max(u, w * 0.75), self.L - w * 0.75), y) for u, y in (p, q)]
        k.setdefault("ends", (False, False))
        self.b.beam(self.pt(p[0], p[1], n), self.pt(q[0], q[1], n), w, d, out=self.n, **k)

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
                    self.leaf(a0, a1, sill, sill + h, n + 0.045, swing if side > 0 else 0, swing if side < 0 else 0)
                else:
                    a0, a1 = sorted((u, u + side * sw))
                    self.leaf(a0 + 0.006, a1 - 0.006, sill + 0.012, sill + h - 0.012, n - 0.06)
        return o

    def leaf(self, u0, u1, y0, y1, n, lift0=0.0, lift1=0.0, mat="boards", tone=None, ledges=True, thick=0.032):
        """A boarded panel (shutter, door leaf) standing at depth n; lift0/lift1 pull its sides off the wall."""
        b = self.b
        tone = b.tone() if tone is None else tone
        p = self.pt
        back0, back1 = n + lift0, n + lift1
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

    def door(self, u, w=1.05, h=1.9, y0=0.18, n=0.0, step=True, hinge=-1, open_angle=0.0, frame=True, tone=None):
        """A shut plank door with ledges, strap hinges, ring, frame and stone step.
        The wall panel needs door_opening(u, w, h, y0)."""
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

    def plinth(self, y1, out=0.07, u0=0.0, u1=None, openings=(), mat="rubble", stones=True, y0=-0.6, tone=None):
        """Rubble footing standing out from the wall, with an uneven top and a ledge."""
        b = self.b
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


def ring(b, c, r, normal, thick=0.012, mat="iron", sides=8, back=False):
    """A ring lying against a surface that faces `normal`; back=True for one that hangs free."""
    if back:
        ring(b, c, r, -V(normal), thick, mat, sides)
    if b.lod:
        return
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
                b.face(pts, mat, grime=0.45, tone=tone - 0.12, uvoff=off, vaxis=up0, group=None)
    if b.lod == 0 and soft and eave and b.tuft:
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
