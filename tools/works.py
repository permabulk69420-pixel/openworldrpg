"""Builds the town's landmarks and odds and ends into kits/*.glb.

python3 /home/claude/work/hh/bl.py - tools/works.py [kit ...]

Everything is designed in glTF coordinates (+Y up, door towards +Z) and turned to Blender's on the way out.
"""

import math
import random
import sys
import zlib
from pathlib import Path

import bpy
from mathutils import Matrix, Vector, noise

import bits
import timber

OUT = Path("kits")
TAU = math.tau
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
PER = dict(lime=2.5, daub=2.5, beam=1.5, boards=2.0, rubble=2.2, ashlar=2.5, thatch=2.2, shingle=2.0, tile=2.0,
           straw=1.5, plank=1.6, iron=1.0, linen=0.8, painted=1.0)
CYAN = (469.5 / 1024, 1 - 731.5 / 1024)  # a spot of solid glowing paint in `painted`
AMBER = (628.5 / 1024, 1 - 623.5 / 1024)


def V(*a):
    return Vector(a)


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def square(col, row):
    """UV corners (bottom left, bottom right, top right, top left) of one square of `painted`."""
    u, v = col / 4 + 0.004, 1 - (row + 1) / 4 + 0.004
    w = 0.242
    return [(u, v), (u + w, v), (u + w, v + w), (u, v + w)]


class Kit:
    """Collects faces; `ground` gives the vertex colour's grime and moss from position and normal."""

    def __init__(self, name, level=0, seed=None):
        self.name, self.level = name, level
        self.rng = random.Random(seed if seed is not None else zlib.crc32(name.encode()))
        self.verts, self.faces = [], []
        self.moss = 1.0
        self.grime = 1.0

    # colour ---------------------------------------------------------------------------------
    def weather(self, p, n):
        low = clamp(1 - p.y / 0.7)
        blotch = noise.noise(p * 1.7)
        r = 1 - 0.42 * low - 0.10 * max(0, blotch) - (0.18 if n.y < -0.5 else 0)
        g = self.moss * (0.38 * clamp(1 - p.y / 0.55) + 0.22 * clamp(-n.z) * clamp(0.3 + noise.noise(p * 0.9)))
        g *= clamp(0.55 + 1.3 * noise.noise(p * 2.6))
        return clamp(1 - (1 - r) * self.grime, 0.3, 1), clamp(g, 0, 0.5)

    def tone(self, mid=0.5, spread=0.14):
        return clamp(mid + self.rng.uniform(-spread, spread))

    def leaf(self, pts, mat, gap=0.0016, **kw):
        """A two sided scrap: two faces held a hair apart."""
        pts = [Vector(p) for p in pts]
        n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
        if len(pts) > 3:
            n += (pts[2] - pts[0]).cross(pts[3] - pts[0])
        n = n.normalized() * gap / 2
        self.face([p + n for p in pts], mat, **kw)
        self.face([p - n for p in pts[::-1]], mat, **kw)

    # primitives -----------------------------------------------------------------------------
    def uvs(self, pts, n, mat, up=None, off=None, swap=False):
        up = Vector(up) if up is not None else (Y if abs(n.y) < 0.95 else -Z)
        t = up - n * n.dot(up)
        if t.length < 1e-4:
            t = X - n * n.dot(X)
        t.normalize()
        s = t.cross(n)
        m = PER[mat]
        o = off or (self.rng.random(), self.rng.random())
        out = [(p.dot(s) / m + o[0], p.dot(t) / m + o[1]) for p in pts]
        return [(v, u) for u, v in out] if swap else out

    def face(self, pts, mat, up=None, tone=None, glow=0.0, smooth=False, uv=None, off=None, r=None, g=None, swap=False):
        pts = [Vector(p) for p in pts]
        n = Vector((0, 0, 0))
        for i, a in enumerate(pts):
            b = pts[(i + 1) % len(pts)]
            n += V((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y))
        if n.length < 1e-9:
            return
        n.normalize()
        uv = uv or self.uvs(pts, n, mat, up, off, swap)
        tone = self.tone() if tone is None else tone
        cols = []
        for p in pts:
            wr, wg = self.weather(p, n)
            cols.append((wr if r is None else r, wg if g is None else g, tone, glow))
        start = len(self.verts)
        self.verts += pts
        self.faces.append((list(range(start, start + len(pts))), mat, uv, cols, smooth))

    def block(self, c, size, mat, rot=None, bevel=0.0, skip=(), tone=None, grain=None, jitter=0.0, glow=0.0,
              r=None, g=None):
        """A box, chamfered if `bevel`; `skip` names faces to leave out (+x -x +y -y +z -z, box axes)."""
        c = Vector(c)
        rot = rot or Matrix.Identity(3)
        h = [s / 2 for s in size]
        tone = self.tone() if tone is None else tone
        b = min(bevel, min(h) * 0.45) if self.level == 0 else 0.0
        jit = {s: Vector([self.rng.uniform(-jitter, jitter) for _ in range(3)])
               for s in [(i, j, k) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]}

        def vert(sign, axis):
            p = [sign[i] * (h[i] - (b if i != axis else 0)) for i in range(3)]
            return c + rot @ (Vector(p) + jit[sign])

        o = (self.rng.random(), self.rng.random())
        kw = dict(tone=tone, glow=glow, r=r, g=g)
        names = "xyz"
        quads = []
        for axis in range(3):
            i, j = (axis + 1) % 3, (axis + 2) % 3
            for s in (-1, 1):
                if ("+" if s > 0 else "-") + names[axis] in skip:
                    continue
                loop = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
                if s < 0:
                    loop.reverse()
                pts = []
                for a, d in loop:
                    sign = [0, 0, 0]
                    sign[axis], sign[i], sign[j] = s, a, d
                    pts.append(vert(tuple(sign), axis))
                quads.append(pts)
        if b:
            skipped = lambda axis, s: ("+" if s > 0 else "-") + names[axis] in skip
            for along in range(3):
                i, j = (along + 1) % 3, (along + 2) % 3
                for si in (-1, 1):
                    for sj in (-1, 1):
                        if skipped(i, si) or skipped(j, sj):
                            continue
                        lo, hi = [0, 0, 0], [0, 0, 0]
                        lo[along], hi[along] = -1, 1
                        lo[i] = hi[i] = si
                        lo[j] = hi[j] = sj
                        pts = [vert(tuple(lo), i), vert(tuple(hi), i), vert(tuple(hi), j), vert(tuple(lo), j)]
                        quads.append(pts)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    for sz in (-1, 1):
                        s = (sx, sy, sz)
                        if skipped(0, sx) or skipped(1, sy) or skipped(2, sz):
                            continue
                        quads.append([vert(s, 0), vert(s, 1), vert(s, 2)])
        axis_up = rot @ grain if grain is not None else None
        for pts in quads:
            mid = sum(pts, Vector()) / len(pts)
            n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
            if n.dot(mid - c) < 0:
                pts.reverse()
            self.face(pts, mat, up=axis_up, off=o, **kw)

    def beam(self, a, b, w, d, mat="beam", bevel=0.012, tone=None, side=None, ends=True, **kw):
        """A squared timber from a to b, w across and d deep."""
        a, b = Vector(a), Vector(b)
        along = b - a
        length = along.length
        y = along.normalized()
        hint = Vector(side) if side is not None else (X if abs(y.x) < 0.9 else Z)
        x = (hint - y * hint.dot(y)).normalized()
        rot = Matrix((x, y, x.cross(y))).transposed()
        self.block((a + b) / 2, (w, length, d), mat, rot=rot, bevel=bevel, tone=tone, grain=Y,
                   skip=() if ends else ("+y", "-y"), **kw)

    def grid(self, rows, mat, uv, closed=False, smooth=True, tone=None, glow=0.0, r=None, g=None, flip=False):
        """rows[i][j] with shared, smooth vertices; uv[i][j] in tiles (one column more when closed)."""
        tone = self.tone() if tone is None else tone
        ni, nj = len(rows), len(rows[0])
        P = [[Vector(p) for p in row] for row in rows]
        index = []
        for i in range(ni):
            index.append([len(self.verts) + j for j in range(nj)])
            self.verts += P[i]
        normals = [[Vector() for _ in range(nj)] for _ in range(ni)]
        cells = []
        for i in range(ni - 1):
            for j in range(nj if closed else nj - 1):
                k = (j + 1) % nj
                cell = [(i, j), (i, k), (i + 1, k), (i + 1, j)]
                uvw = [uv[i][j], uv[i][j + 1], uv[i + 1][j + 1], uv[i + 1][j]]
                if flip:
                    cell.reverse()
                    uvw.reverse()
                keep, seen = [], []
                for c, t in zip(cell, uvw):
                    p = P[c[0]][c[1]]
                    if all((p - q).length > 1e-5 for q in seen):
                        keep.append((c, t))
                        seen.append(p)
                if len(keep) < 3:
                    continue
                n = (seen[1] - seen[0]).cross(seen[2] - seen[0])
                if len(seen) > 3:
                    n += (seen[2] - seen[0]).cross(seen[3] - seen[0])
                for c, _ in keep:
                    normals[c[0]][c[1]] += n
                cells.append(keep)
        for keep in cells:
            cols = []
            for (i, j), _ in keep:
                n = normals[i][j].normalized() if normals[i][j].length else Y
                wr, wg = self.weather(P[i][j], n)
                rr = wr if r is None else (r(P[i][j]) if callable(r) else r)
                gg = wg if g is None else (g(P[i][j]) if callable(g) else g)
                al = glow(P[i][j]) if callable(glow) else glow
                cols.append((rr, gg, tone, al))
            self.faces.append(([index[i][j] for (i, j), _ in keep], mat, [t for _, t in keep], cols, smooth))

    def lathe(self, profile, seg, mat, c=(0, 0, 0), wobble=0.0, start=0.0, sweep=TAU, smooth=True, axis=None,
              **kw):
        """Turns (radius, height) pairs about +Y (or `axis` matrix). Profile runs upwards for an outer skin."""
        c = Vector(c)
        closed = abs(sweep - TAU) < 1e-6
        n = seg if closed else seg + 1
        m = PER[mat]
        widest = max(p[0] for p in profile)
        around = max(1, round(sweep * widest / m * 2)) / 2
        o = (self.rng.random(), self.rng.random())
        rows, uv, dist = [], [], 0.0
        for i, (rad, h) in enumerate(profile):
            if i:
                dist += math.hypot(rad - profile[i - 1][0], h - profile[i - 1][1])
            row = []
            for j in range(n):
                a = start + sweep * j / seg
                k = 1 + wobble * noise.noise(V(math.cos(a) * 2.1, h * 2.3, math.sin(a) * 2.1 + 7.3))
                p = V(math.cos(a) * rad * k, h, -math.sin(a) * rad * k)
                row.append(c + (axis @ p if axis else p))
            rows.append(row)
            uv.append([(around * j / seg + o[0], dist / m + o[1]) for j in range(seg + 1)])
        self.grid(rows, mat, uv, closed=closed, smooth=smooth, **kw)

    def tube(self, path, radius, seg, mat, caps=False, **kw):
        path = [Vector(p) for p in path]
        rows, uv, dist = [], [], 0.0
        m = PER[mat]
        o = (self.rng.random(), self.rng.random())
        side = None
        for i, p in enumerate(path):
            t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            if side is None:
                side = t.orthogonal()
            side = (side - t * side.dot(t)).normalized()
            other = t.cross(side)
            rad = radius[i] if isinstance(radius, (list, tuple)) else radius
            rows.append([p + (side * math.cos(TAU * j / seg) + other * math.sin(TAU * j / seg)) * rad
                         for j in range(seg)])
            if i:
                dist += (p - path[i - 1]).length
            uv.append([(TAU * rad * j / seg / m + o[0], dist / m + o[1]) for j in range(seg + 1)])
        self.grid(rows, mat, uv, closed=True, **kw)
        if caps:
            tone = kw.get("tone")
            self.face(rows[0][::-1], mat, tone=tone)
            self.face(rows[-1], mat, tone=tone)

    # output ---------------------------------------------------------------------------------
    def triangles(self):
        return sum(len(f[0]) - 2 for f in self.faces)

    def make(self, name):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(p.x, -p.z, p.y) for p in self.verts], [], [f[0] for f in self.faces])
        uv = mesh.uv_layers.new(name="UVMap")
        col = mesh.color_attributes.new("Color", "BYTE_COLOR", "CORNER")
        slots = []
        loop = 0
        for poly, (_, mat, uvs, cols, smooth) in zip(mesh.polygons, self.faces):
            if mat:
                if mat not in slots:
                    slots.append(mat)
                    mesh.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat))
                poly.material_index = slots.index(mat)
            poly.use_smooth = smooth
            for t, c in zip(uvs, cols):
                uv.data[loop].uv = t
                col.data[loop].color = c
                loop += 1
        mesh.color_attributes.active_color = col
        mesh.color_attributes.render_color_index = 0
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        return ob


# collision ----------------------------------------------------------------------------------
class Col(Kit):
    def __init__(self):
        super().__init__("col", level=1)

    def box(self, c, size, ry=0.0):
        self.block(c, size, "iron", rot=Matrix.Rotation(ry, 3, "Y"), bevel=0, tone=0.5)

    def prism(self, ring, y0, y1):
        """A convex outline of (x, z), counter clockwise seen from above, between two heights."""
        top = [V(x, y1, z) for x, z in ring]
        bot = [V(x, y0, z) for x, z in ring]
        self.face(top, "iron")
        self.face(bot[::-1], "iron")
        for i in range(len(ring)):
            j = (i + 1) % len(ring)
            self.face([bot[i], bot[j], top[j], top[i]], "iron")

    def extrude(self, profile, z0, z1):
        """A side view outline of (x, y), counter clockwise seen from +Z, between two depths."""
        front = [V(x, y, z1) for x, y in profile]
        back = [V(x, y, z0) for x, y in profile]
        self.face(front, "iron")
        self.face(back[::-1], "iron")
        for i in range(len(profile)):
            j = (i + 1) % len(profile)
            self.face([front[i], back[i], back[j], front[j]], "iron")

    def make(self, name):
        self.faces = [(f[0], None, f[2], f[3], False) for f in self.faces]
        return super().make(name)


def ring(n, rad, phase=0.0):
    return [(math.cos(TAU * i / n + phase) * rad, -math.sin(TAU * i / n + phase) * rad) for i in range(n)]


# stones -------------------------------------------------------------------------------------
def rock(k, c, size, n=6, mat="lime", tone=0.14, rot=None, seed=0, round_=0.62, amp=0.09, chips=5, moss=0.45,
         lichen=0.35, taper=0.0):
    """A weathered field stone: a rounded block, lumpy, with flat chips knocked off it, pale lichen and moss on
    the side that faces the sky. `c` is its middle."""
    rnd = random.Random("rock:%s:%d" % (k.name, seed))
    c = V(*c)
    rot = rot or Matrix.Identity(3)
    half = V(*size) / 2
    off = V(rnd.uniform(0, 40), rnd.uniform(0, 40), rnd.uniform(0, 40))
    cuts = []
    for i in range(chips):
        d = V(rnd.uniform(-1, 1), rnd.uniform(-0.4, 1), rnd.uniform(-1, 1)).normalized()
        cuts.append((d, rnd.uniform(0.8, 0.93)))
    verts, index, quads = [], {}, []

    def vert(p):
        key = (round(p.x, 4), round(p.y, 4), round(p.z, 4))
        if key not in index:
            d = p.normalized()
            # between a cube and a ball
            s = p.lerp(d, round_)
            s *= 1 + amp * 1.7 * noise.noise(d * 1.5 + off) + amp * 0.7 * noise.noise(d * 4.2 + off)
            flat = 0
            # the chips: whatever stands beyond a cutting plane is pushed back onto it
            reach = (1 - round_) * sum(abs(e) for e in d) / max(1e-6, max(abs(e) for e in d)) + round_
            for cut, depth in cuts:
                over = s.dot(cut) - depth * max(1.0, reach * 0.93)
                if over > 0:
                    s -= cut * over
                    flat = 1
            q = V(s.x * half.x, s.y * half.y, s.z * half.z)
            t = 1 - taper * clamp((s.y + 1) / 2)
            q.x *= t
            q.z *= t
            index[key] = len(verts)
            verts.append((c + rot @ q, flat, d))
        return index[key]

    for axis in range(3):
        for sign in (-1, 1):
            def at(i, j):
                p = [0.0, 0.0, 0.0]
                p[axis] = sign
                p[(axis + 1) % 3] = -1 + 2 * i / n
                p[(axis + 2) % 3] = -1 + 2 * j / n
                return vert(V(*p))
            for i in range(n):
                for j in range(n):
                    q = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
                    quads.append(q if sign > 0 else q[::-1])
    normals = [V(0, 0, 0) for _ in verts]
    for q in quads:
        a, b_, cc, d = (verts[i][0] for i in q)
        fn = (cc - a).cross(d - b_)
        for i in q:
            normals[i] += fn
    o = (rnd.random(), rnd.random())
    m = PER[mat]
    for q in quads:
        pts = [verts[i][0] for i in q]
        fn = (pts[2] - pts[0]).cross(pts[3] - pts[1])
        ax = max(range(3), key=lambda e: abs(fn[e]))
        uv = [(p[(ax + 1) % 3] / m * 2 + o[0], p[(ax + 2) % 3] / m * 2 + o[1]) for p in pts]
        cols = []
        for i in q:
            p = verts[i][0]
            nn = normals[i].normalized()
            r, g = k.weather(p, nn)
            patch = noise.noise(p * 7.5 + off)
            t = tone + clamp((patch - 0.12) * 4) * lichen + noise.noise(p * 3.0 - off) * 0.08
            sky = clamp((nn.y - 0.25) * 1.6) * moss * clamp(0.4 + noise.noise(p * 5.0 + off) * 1.8)
            r *= 0.88 + 0.3 * noise.noise(p * 11 - off)
            cols.append((clamp(r, 0.3, 1), clamp(g + sky, 0, 0.75), clamp(t), 0.0))
        start = len(k.verts)
        k.verts += pts
        k.faces.append((list(range(start, start + 4)), mat, uv, cols, not all(verts[i][1] for i in q)))


def weld(k, start):
    """Joins the loose corners of faces made since `start` that lie together, so smooth shading runs over them."""
    seen, remap = {}, {}
    for f in k.faces[start:]:
        idx = f[0]
        for n, i in enumerate(idx):
            p = k.verts[i]
            key = (round(p.x, 4), round(p.y, 4), round(p.z, 4))
            idx[n] = seen.setdefault(key, i)


def pillow(k, quad, out, proud, bevel, mat, tone, moss=0.0, dirt=1.0):
    """One dressed stone standing `proud` of a wall: its face and four worn edges (10 triangles). `quad` is its
    four corners on the wall, any winding; `out` the way it faces."""
    quad = [Vector(p) for p in quad]
    out = Vector(out).normalized()
    if (quad[1] - quad[0]).cross(quad[2] - quad[0]).dot(out) < 0:
        quad.reverse()
    mid = sum(quad, Vector()) / 4
    top = []
    for p in quad:
        d = mid - p
        top.append(p + d.normalized() * min(bevel, d.length * 0.4) * k.rng.uniform(0.7, 1.4)
                   + out * proud * k.rng.uniform(0.75, 1.15))
    start = len(k.faces)
    o = (k.rng.random(), k.rng.random())
    k.face(top, mat, tone=tone, off=o)
    for i in range(4):
        j = (i + 1) % 4
        k.face([quad[i], quad[j], top[j], top[i]], mat, tone=clamp(tone - 0.06), off=o)
    for f in k.faces[start:]:
        cols = f[3]
        for n, (r, g, t, a) in enumerate(cols):
            p = k.verts[f[0][n]]
            cols[n] = (clamp(r * dirt * (0.9 + 0.25 * noise.noise(p * 6.0)), 0.3, 1),
                       clamp(g + moss * clamp(noise.noise(p * 2.7) * 2 + 0.3), 0, 0.6), t, a)


# well ---------------------------------------------------------------------------------------
def gable(k, ridge, eave_y, half_w, half_len, thick, mat="shingle", sag=0.03, verge=True):
    """A small roof with its ridge along X."""
    nx = 4 if k.level == 0 else 1
    o = k.rng.random()
    for s in (-1, 1):
        for under in (False, True):
            rows, uv = [], []
            slope = math.hypot(half_w, ridge - eave_y)
            for i, f in enumerate((1.0, 0.0)):  # eave, then ridge
                row, t = [], []
                for j in range(nx + 1):
                    x = -half_len + 2 * half_len * j / nx
                    d = sag * (1 - (x / half_len) ** 2)
                    drop = thick if under else 0
                    row.append(V(x, ridge - (ridge - eave_y) * f - d - drop, s * half_w * f))
                    t.append((x / PER[mat] * s + o, (1 - f) * slope / PER[mat]))
                rows.append(row)
                uv.append(t)
            flip = (s < 0) != under
            k.grid(rows, "boards" if under else mat, uv, smooth=False, flip=flip, tone=k.tone(0.45, 0.05),
                   r=(lambda p: 0.45) if under else (lambda p, e=eave_y: clamp(0.75 + (p.y - e) * 0.8)),
                   g=None if under else (lambda p: clamp(0.25 * noise.noise(p * 3) + (0.2 if p.z < 0 else 0.05))))
        # eave edge
        eave = [V(-half_len, eave_y, s * half_w), V(0, eave_y - sag, s * half_w), V(half_len, eave_y, s * half_w)]
        for a, b in zip(eave, eave[1:]):
            q = [a - Y * thick, b - Y * thick, b, a]
            k.face(q if s > 0 else q[::-1], mat, r=0.6)
    for end in (-1, 1):
        for s in (-1, 1):
            q = [V(end * half_len, eave_y - thick, s * half_w), V(end * half_len, eave_y, s * half_w),
                 V(end * half_len, ridge, 0), V(end * half_len, ridge - thick, 0)]
            if (end > 0) == (s > 0):
                q.reverse()
            k.face(q, "beam", r=0.8)
            if verge and k.level == 0:
                k.beam(V(end * half_len, ridge + 0.0, 0), V(end * half_len, eave_y - 0.01, s * half_w * 1.01),
                       0.05, 0.1, side=X, tone=k.tone(0.45))
    if k.level < 2:
        for s in (-1, 1):
            k.beam(V(-half_len - 0.04, ridge + 0.02 - sag * 0.5, s * 0.055),
                   V(half_len + 0.04, ridge + 0.02 - sag * 0.5, s * 0.055), 0.16, 0.035, "boards",
                   side=V(0, -0.6 * s, 1), tone=k.tone(0.4))


def well(k):
    seg = (18, 12, 8)[k.level]
    if k.level == 0:
        # the kerb: stones laid in courses on a core of dark mortar, and a ring of thick coping stones
        k.lathe([(0.985, -0.6), (0.985, 0.76)], seg, "daub", tone=0.05, r=lambda p: 0.35)
        y = -0.08
        for course, h in enumerate((0.25, 0.2, 0.22, 0.19)):
            a = k.rng.uniform(0, TAU)
            end = a + TAU
            while a < end - 1e-3:
                wide = k.rng.uniform(0.22, 0.44)
                if end - a - wide < 0.2:
                    wide = end - a
                gap = 0.012
                q = []
                for aa, yy in ((a + gap, y + 0.008), (a + wide - gap, y + 0.008), (a + wide - gap, y + h - 0.008), (a + gap, y + h - 0.008)):
                    q.append(V(math.cos(aa) * 1.015, yy + k.rng.uniform(-0.022, 0.022), -math.sin(aa) * 1.015))
                m = a + wide / 2
                pillow(k, q, V(math.cos(m), 0, -math.sin(m)), k.rng.uniform(0.04, 0.09), 0.065, "ashlar", k.tone(0.45, 0.28),
                       0.35 if course == 0 else 0.08)
                a += wide
            y += h
        n = 13
        for i in range(n):
            a = TAU * i / n + 0.1
            rot = Matrix.Rotation(a, 3, "Y")
            rock(k, rot @ V(0.875, 0.825 + k.rng.uniform(-0.012, 0.012), 0), (0.43, 0.17, TAU * 0.875 / n - 0.004), n=4,
                 mat="ashlar", tone=k.tone(0.45, 0.2), rot=rot, seed=i, round_=0.3, amp=0.06, chips=3, moss=0.2,
                 lichen=0.2)
        # the shaft, dark going down
        k.lathe([(0.7, 0.8), (0.69, 0.3), (0.68, -0.5)], seg, "rubble", r=lambda p: clamp(0.2 + p.y * 0.55, 0.12, 0.7))
        k.face([V(x, -0.45, z) for x, z in ring(seg, 0.69)], "iron", tone=0.05, r=0.1, g=0)
    elif k.level == 1:
        k.lathe([(1.02, -0.6), (1.04, 0.05), (1.01, 0.45), (1.0, 0.76)], seg, "rubble", wobble=0.05)
        k.lathe([(0.7, 0.76), (0.69, 0.3), (0.68, -0.5)], seg, "rubble", r=lambda p: clamp(0.2 + p.y * 0.55, 0.12, 0.7))
        k.face([V(x, -0.45, z) for x, z in ring(seg, 0.69)], "iron", tone=0.05, r=0.1, g=0)
        k.lathe([(1.08, 0.74), (1.08, 0.9), (0.68, 0.9), (0.68, 0.74)], seg, "ashlar", smooth=False)
    else:
        k.lathe([(1.04, -0.6), (1.05, 0.88), (0.7, 0.88), (0.66, 0.6)], seg, "rubble", smooth=False)
        k.face([V(x, 0.6, z) for x, z in ring(seg, 0.66)], "iron", tone=0.05, r=0.2)
    for s in (-1, 1):
        if k.level == 0:
            # round posts, barked smooth with use, a little out of true
            k.tube([(s * 0.93, 0.2, 0), (s * 0.925, 1.0, 0.006), (s * 0.91, 1.8, -0.006), (s * 0.9, 2.56, 0)],
                   [0.09, 0.083, 0.078, 0.072], 10, "beam", caps=True, tone=0.45)
            k.tube([(s * 0.928, 0.86, 0.001), (s * 0.927, 0.93, 0.002)], 0.095, 10, "iron", tone=0.35)
        else:
            k.beam((s * 0.93, 0.2, 0), (s * 0.9, 2.56, 0), 0.14, 0.14)
        if k.level == 0:
            for t in (-1, 1):
                k.beam((s * 0.915, 1.93, t * 0.02), (s * 0.915, 2.33, t * 0.46), 0.08, 0.08, side=X)
            k.beam((s * 0.915, 2.34, -0.66), (s * 0.915, 2.34, 0.66), 0.1, 0.09, side=X)
    gable(k, 2.82, 2.27, 0.78, 1.22, 0.07)
    # windlass
    if k.level < 2:
        k.beam((-1.05, 2.56, 0), (1.05, 2.56, 0), 0.1, 0.1)
        k.tube([(-1.05, 1.5, 0), (1.05, 1.5, 0)], 0.028, 6, "iron", tone=0.4)
        k.tube([(-0.78, 1.5, 0), (-0.74, 1.5, 0), (0.74, 1.5, 0), (0.78, 1.5, 0)], [0.07, 0.11, 0.11, 0.07],
               9 if k.level == 0 else 6, "beam", caps=True, tone=0.55)
    if k.level == 0:
        k.tube([(1.05, 1.5, 0), (1.09, 1.5, 0), (1.09, 1.24, 0.1), (1.27, 1.24, 0.1)], 0.022, 6, "iron",
               smooth=False, tone=0.4)
        k.tube([(1.14, 1.24, 0.1), (1.28, 1.24, 0.1)], 0.032, 6, "plank", caps=True)
        coil = []  # rope wound on the drum, one long run of turns
        for i in range(12 * 9 + 1):
            t = i / 12
            coil.append(V(-0.19 + t * 0.042, 1.5 + 0.126 * math.cos(TAU * t), 0.126 * math.sin(TAU * t)))
        k.tube(coil, 0.017, 4, "straw", tone=0.2)
        # rope down to the bucket standing on the rim
        k.tube([(0.18, 1.5, 0.126), (0.18, 1.42, 0.2), (0.19, 1.3, 0.45), (0.2, 1.3, 0.7), (0.2, 1.275, 0.86)], 0.017, 5, "straw",
               tone=0.2)
    if k.level < 2:
        b = V(0.2, 0.88, 0.86)
        seg = 10 if k.level == 0 else 6
        k.lathe([(0.13, 0), (0.165, 0.27)], seg, "boards", c=b, smooth=False, tone=0.55)
        k.lathe([(0.145, 0.27), (0.115, 0.04)], seg, "boards", c=b, smooth=False, r=lambda p: 0.45)
        k.lathe([(0.165, 0.27), (0.145, 0.27)], seg, "boards", c=b, smooth=False)
        k.face([b + V(x, 0.05, z) for x, z in ring(seg, 0.117)], "boards", r=0.3)
        if k.level == 0:
            for h, rad in ((0.05, 0.14), (0.2, 0.159)):
                k.lathe([(rad, h), (rad + 0.005, h + 0.03)], seg, "iron", c=b, smooth=False)
            k.tube([b + V(0.16 * math.cos(math.pi * t / 6), 0.25 + 0.15 * math.sin(math.pi * t / 6), 0)
                    for t in range(7)], 0.01, 4, "iron")


def well_col(c):
    c.prism(ring(8, 1.08, TAU / 16), -0.6, 0.88)
    for s in (-1, 1):
        c.box((s * 0.92, 1.6, 0), (0.16, 1.5, 0.16))


# bridge -------------------------------------------------------------------------------------
def road(x):
    return 0.7 * math.cos(math.pi * clamp(abs(x) / 14, 0, 0.5)) ** 2


SPRING, CROWN, SPAN = -1.3, 0.12, 3.0
ARCH_R = (SPAN * SPAN + (CROWN - SPRING) ** 2) / (2 * (CROWN - SPRING))


def arch(x, extra=0.0):
    return CROWN - ARCH_R + math.sqrt(max(0.0, (ARCH_R + extra) ** 2 - x * x))


def foot(x):
    return -2.6 if abs(x) <= 5.2 else -2.6 + (abs(x) - 5.2) / 1.8 * 1.8


def bridge_weather(k):
    def fn(p, n):
        damp = clamp(1 - (p.y + 1.1) / 0.8)
        blotch = noise.noise(p * 1.3)
        r = 1 - 0.45 * damp - 0.12 * max(0, blotch) - (0.35 if n.y < -0.3 else 0)
        g = 0.45 * damp + 0.2 * clamp(noise.noise(p * 0.8 + V(4, 0, 0)) * 2) * (0.4 if n.y > 0.5 else 1)
        if n.y > 0.7 and p.y < road(p.x) + 0.1:  # worn road: dirt and moss along the edges
            edge = clamp((abs(p.z) - 0.9) / 0.75)
            g = 0.45 * edge * clamp(0.6 + noise.noise(p * 2.2))
            r = clamp(0.95 - 0.35 * edge - 0.2 * max(0, noise.noise(p * 0.9)) - 0.12 * math.exp(-((abs(p.z) - 0.6) / 0.2) ** 2))
        return clamp(r, 0.3, 1), clamp(g, 0, 0.5)
    return fn


def bridge(k):
    L = k.level
    k.weather = bridge_weather(k)
    half = 2.0
    step = (0.7, 1.4, 2.34)[L]

    def samples(a, b, s):
        n = max(1, round((b - a) / s))
        return [a + (b - a) * i / n for i in range(n + 1)]

    xs = samples(-7, -SPAN, step) + samples(-SPAN, SPAN, (0.6, 1.2, 2.0)[L])[1:] + samples(SPAN, 7, step)[1:]
    low = lambda x: arch(x) if abs(x) < SPAN - 1e-6 else foot(x)
    ring_top = 0.34
    o = (k.rng.random(), k.rng.random())
    for s in (-1, 1):  # spandrel walls
        z = s * half
        for a, b in zip(xs, xs[1:]):
            mid = (a + b) / 2
            if abs(mid) < SPAN:
                ya, yb = arch(a, 0.02), arch(b, 0.02)
                ya, yb = min(ya, road(a)), min(yb, road(b))
            else:
                ya, yb = foot(a), foot(b)
            q = [V(a, ya, z), V(b, yb, z), V(b, road(b), z), V(a, road(a), z)]
            if s < 0:
                q.reverse()
            k.face(q, "rubble", tone=0.5, off=o)
    # underside of the arch and the abutment faces
    inner = samples(-SPAN, SPAN, (0.5, 1.0, 1.5)[L])
    dist = 0
    for a, b in zip(inner, inner[1:]):
        ln = math.hypot(b - a, arch(b) - arch(a))
        k.face([V(a, arch(a), half), V(a, arch(a), -half), V(b, arch(b), -half), V(b, arch(b), half)], "rubble",
               uv=[(0, dist / 2.2), (4 / 2.2, dist / 2.2), (4 / 2.2, (dist + ln) / 2.2), (0, (dist + ln) / 2.2)],
               tone=0.45)
        dist += ln
    for s in (-1, 1):
        q = [V(s * SPAN, -2.6, -half), V(s * SPAN, -2.6, half), V(s * SPAN, SPRING, half), V(s * SPAN, SPRING, -half)]
        if s < 0:
            q.reverse()
        k.face(q, "rubble", tone=0.45, r=0.55, g=0.4)
    # arch ring of dressed stone
    if L < 2:
        n = 17 if L == 0 else 7
        theta = math.asin(SPAN / ARCH_R)
        cy = CROWN - ARCH_R
        for s in (-1, 1):
            z = s * (half + 0.035)
            for i in range(n):
                gap = 0.006 / ARCH_R if L == 0 else 0
                a0 = -theta + 2 * theta * i / n + gap
                a1 = -theta + 2 * theta * (i + 1) / n - gap
                ro = ARCH_R + ring_top + (k.rng.uniform(-0.04, 0.04) if L == 0 else 0)
                pt = lambda a, rad, zz: V(math.sin(a) * rad, cy + math.cos(a) * rad, zz)
                tone = k.tone(0.52, 0.2 if L == 0 else 0.08)
                q = [pt(a0, ARCH_R, z), pt(a1, ARCH_R, z), pt(a1, ro, z), pt(a0, ro, z)]
                back = s * (half - 0.02)
                sides = [[pt(a0, ARCH_R, back), pt(a1, ARCH_R, back), q[1], q[0]],
                         [q[3], q[2], pt(a1, ro, back), pt(a0, ro, back)]]
                if L == 0:
                    sides += [[q[0], q[3], pt(a0, ro, back), pt(a0, ARCH_R, back)],
                              [q[2], q[1], pt(a1, ARCH_R, back), pt(a1, ro, back)]]
                if L == 0:  # the face of each arch stone stands out, its edges worn round
                    pillow(k, q, (0, 0, s), 0.04, 0.035, "ashlar", tone, moss=0.06)
                for f in (sides if L == 0 else [q] + sides):
                    k.face(f if s > 0 else f[::-1], "ashlar", tone=tone)
    # roadway, gently humped
    dx = samples(-7, 7, (0.7, 1.75, 2.34)[L])
    zs = [-1.66, -1.0, 0.0, 1.0, 1.66] if L == 0 else [-1.66, 1.66]
    rows, uv = [], []
    for z in zs[::-1]:
        rows.append([V(x, road(x) + (0.018 * noise.noise(V(x * 1.6, 0, z * 1.6)) if L == 0 and 0 < abs(x) < 7 and abs(z) < 1.6 else 0)
                       + (0.025 * (1 - (z / 1.66) ** 2) if 0 < abs(x) < 6.9 else 0), z) for x in dx])
        uv.append([(x / 2.2, -z / 2.2) for x in dx])
    k.grid(rows, "rubble", uv, tone=0.4)
    # parapets
    PT, PH = 0.36, 0.8
    px = samples(-7, 7, (1.0, 2.8, 4.67)[L])
    for s in (-1, 1):
        zo, zi = s * (half + 0.01), s * (half + 0.01 - PT)
        coping = 0.16
        for a, b in zip(px, px[1:]):
            ha = road(a) + PH - coping
            hb = road(b) + PH - coping
            for z, out in ((zo, 1), (zi, -1)):
                up = 0.06 if L == 0 else 0.0  # tuck under the coping
                q = [V(a, road(a) - 0.03, z), V(b, road(b) - 0.03, z), V(b, hb + up, z), V(a, ha + up, z)]
                if s * out < 0:
                    q.reverse()
                k.face(q, "daub" if L == 0 else "rubble", tone=0.1 if L == 0 else 0.55, r=0.5 if L == 0 else (None if out > 0 else 0.85))
            if L > 0:
                top = [V(a, ha + coping, zo), V(b, hb + coping, zo), V(b, hb + coping, zi), V(a, ha + coping, zi)]
                if s < 0:
                    top.reverse()
                k.face(top, "ashlar", tone=0.55)
                for z, out in ((zo, 1), (zi, -1)):
                    q = [V(a, ha, z), V(b, hb, z), V(b, hb + coping, z), V(a, ha + coping, z)]
                    if s * out < 0:
                        q.reverse()
                    k.face(q, "ashlar", tone=0.55)
        for end in (-7, 7):
            q = [V(end, road(end) - 0.6, zo), V(end, road(end) - 0.6, zi),
                 V(end, road(end) + PH, zi), V(end, road(end) + PH, zo)]
            n = (q[1] - q[0]).cross(q[2] - q[0])
            if n.x * end < 0:
                q.reverse()
            k.face(q, "rubble", tone=0.5)
        if L == 0:  # the parapet's blocks, three courses on each face, over the dark mortar
            for z, out in ((zo, 1), (zi, -1)):
                low, high = -0.02, PH - coping + 0.012
                h = (high - low) / 3
                for course in range(3):
                    x = -7.0
                    first = k.rng.uniform(0.25, 0.7)
                    while x < 7.0 - 1e-6:
                        ln = first if x == -7.0 else k.rng.uniform(0.34, 0.8)
                        if 7.0 - x - ln < 0.28:
                            ln = 7.0 - x
                        a, b = x + 0.009, x + ln - 0.009
                        y0, y1 = low + h * course + 0.008, low + h * (course + 1) - 0.008
                        j = lambda: k.rng.uniform(-0.012, 0.012)
                        q = [V(a, road(a) + y0 + j(), z), V(b, road(b) + y0 + j(), z), V(b, road(b) + y1 + j(), z),
                             V(a, road(a) + y1 + j(), z)]
                        pillow(k, q, (0, 0, s * out), k.rng.uniform(0.022, 0.045), 0.045, "ashlar", k.tone(0.45, 0.26),
                               moss=0.22 if course == 0 else 0.05)
                        x += ln
        if L == 0:  # worn coping stones, one by one
            x = -7.06
            while x < 7.0:
                ln = min(k.rng.uniform(0.6, 1.15), 7.06 - x)
                if 7.06 - x - ln < 0.4:
                    ln = 7.06 - x
                a, b = x + 0.008, x + ln - 0.008
                ang = math.atan2(road(b) - road(a), b - a)
                c = V((a + b) / 2, (road(a) + road(b)) / 2 + PH - coping / 2 + k.rng.uniform(-0.012, 0.012),
                      (zo + zi) / 2 + s * k.rng.uniform(-0.012, 0.012))
                k.block(c, ((b - a) / math.cos(ang), coping, PT + 0.07), "ashlar", rot=Matrix.Rotation(ang, 3, "Z"),
                        bevel=0.035, jitter=0.012, tone=k.tone(0.55, 0.22))
                x += ln


def bridge_col(c):
    top = [(x, road(x)) for x in (-7, -4.5, -1.8, 0, 1.8, 4.5, 7)]
    profile = [(-7, -0.7), (-3, -2.6), (-3, -0.15), (3, -0.15), (3, -2.6), (7, -0.7)] + top[::-1]
    c.extrude(profile, -2.0, 2.0)
    for s in (-1, 1):
        z = s * 1.83
        c.extrude([(-7, -0.15), (7, -0.15), (7, 0.8), (0, 1.5), (-7, 0.8)], z - 0.19, z + 0.19)


# runestone ----------------------------------------------------------------------------------
STONE_LEAN = Matrix.Rotation(math.radians(4.5), 3, "Z") @ Matrix.Rotation(math.radians(-2.5), 3, "X")


def rough_stone(k, base, height, wx, wz, seg, levels, mat, rot=None, flat=(), tone=0.5, amp=0.11, top=0.55,
                weather=True, smooth=False, worn=False):
    """A standing stone lofted from uneven rounded sections; `flat` lists angles whose faces stay plane."""
    rot = rot or Matrix.Identity(3)
    base = Vector(base)
    rows, uv = [], []
    o = (k.rng.random(), k.rng.random())
    phase = k.rng.uniform(0, 50)
    for i, t in enumerate(levels):
        y = t * height
        shrink = 1.0 - 0.28 * t - (top * clamp((t - 0.72) / 0.28) ** 2)
        row = []
        for j in range(seg):
            a = TAU * j / seg
            ca, sa = math.cos(a), math.sin(a)
            ex = math.copysign(abs(ca) ** 0.65, ca) * wx / 2
            ez = -math.copysign(abs(sa) ** 0.65, sa) * wz / 2
            k_ = 1 + amp * 2 * noise.noise(V(ca * 1.4 + phase, y * 1.5, sa * 1.4))
            if worn:
                # edges knocked about: pits and broken corners, the two carved faces left nearly whole
                side = abs(ca) ** 1.5
                d = V(ca * 3.5 + phase, y * 5.0, sa * 3.5)
                k_ += side * (0.11 * noise.noise(d) - 0.16 * max(0.0, noise.noise(d * 0.6 + V(9, 0, 3)) - 0.1))
                k_ += 0.02 * noise.noise(d * 2.3)
            p = V(ex * shrink * k_, y, ez * shrink * k_)
            if t > 0.9:
                p.y += 0.16 * noise.noise(V(ca * 2 + phase, 3.1, sa * 2)) * height / 3
            row.append(base + rot @ p)
        rows.append(row)
        uv.append([((wx + wz) * 2 * j / seg / PER[mat] + o[0], y / PER[mat] + o[1]) for j in range(seg + 1)])
    start = len(k.faces)
    k.grid(rows, mat, uv, closed=True, smooth=smooth, tone=tone)
    if worn:
        # pale lichen in patches, moss creeping up from the ground and lying on the top
        for f in k.faces[start:]:
            for n, (r, g, t, a) in enumerate(f[3]):
                p = k.verts[f[0][n]]
                t = tone + clamp((noise.noise(p * 4.2 + V(phase, 0, 0)) - 0.1) * 3.5) * 0.4
                g += clamp((p.y - height * 0.86) * 3) * 0.3 + clamp(noise.noise(p * 2.8 + V(0, phase, 0)) * 2.5 - 0.5) * 0.3
                f[3][n] = (r, clamp(g, 0, 0.75), clamp(t), a)
        mid = sum(rows[-1], Vector()) / seg + rot @ V(0, 0.05, 0)
        for j in range(seg):
            k.face([rows[-1][j], rows[-1][(j + 1) % seg], mid], mat, tone=tone, g=0.45)
    else:
        k.face(rows[-1], mat, tone=tone)
    return rows


def rune_strokes(glyph):
    """Line segments of a few Futhark shapes in a 1 x 1.6 box."""
    shapes = [
        [((0.2, 0), (0.2, 1.6)), ((0.2, 1.5), (0.9, 1.15)), ((0.2, 1.05), (0.9, 0.7))],
        [((0.2, 0), (0.2, 1.6)), ((0.2, 1.3), (0.85, 0.9)), ((0.85, 0.9), (0.2, 0.5))],
        [((0.5, 0), (0.5, 1.6)), ((0.5, 1.6), (0.05, 1.1)), ((0.5, 1.6), (0.95, 1.1))],
        [((0.2, 0), (0.2, 1.6)), ((0.8, 0), (0.8, 1.6)), ((0.2, 1.05), (0.8, 0.55))],
        [((0.5, 0), (0.5, 1.6)), ((0.1, 1.5), (0.9, 0.8)), ((0.9, 1.5), (0.1, 0.8))],
        [((0.8, 1.5), (0.2, 0.8)), ((0.2, 0.8), (0.8, 0.1))],
        [((0.5, 1.6), (0.05, 0.9)), ((0.5, 1.6), (0.95, 0.9)), ((0.05, 0.9), (0.9, 0)), ((0.95, 0.9), (0.1, 0))],
        [((0.2, 0), (0.2, 1.6)), ((0.2, 0.9), (0.9, 1.4)), ((0.9, 1.4), (0.2, 1.6))],
    ]
    return shapes[glyph % len(shapes)]


def stroke(k, a, b, n, width, spot=CYAN, glow=0.8):
    d = (b - a).normalized()
    s = n.cross(d).normalized() * width / 2
    a, b = a - d * width * 0.3, b + d * width * 0.3
    e = 0.0012
    u, v = spot
    k.face([a - s, b - s, b + s, a + s], "painted", uv=[(u - e, v - e), (u + e, v - e), (u + e, v + e), (u - e, v + e)],
           tone=0.5, glow=glow, r=1, g=0)


def stone_surface(rows, levels, y, angle):
    """Where the lofted stone's skin is at a height and a fraction of a turn."""
    seg = len(rows[0])
    t = y / 3.1
    i = max(0, min(len(levels) - 2, next((i for i in range(len(levels) - 1) if levels[i + 1] >= t), len(levels) - 2)))
    f = (t - levels[i]) / (levels[i + 1] - levels[i])
    j = int(math.floor(angle * seg)) % seg
    g = angle * seg - math.floor(angle * seg)
    lo = rows[i][j].lerp(rows[i][(j + 1) % seg], g)
    hi = rows[i + 1][j].lerp(rows[i + 1][(j + 1) % seg], g)
    return lo.lerp(hi, f)


def runestone(k):
    L = k.level
    k.moss = 1.1
    k.rng = random.Random(77)
    levels = [-0.1, 0.0, 0.05, 0.12, 0.2, 0.28, 0.36, 0.44, 0.52, 0.6, 0.67, 0.74, 0.8, 0.86, 0.9, 0.94, 0.975, 1.0]
    if L == 1:
        levels = [-0.1, 0.12, 0.44, 0.74, 0.92, 1.0]
    if L == 2:
        levels = [-0.1, 0.5, 0.86, 1.0]
    seg = (28, 12, 7)[L]
    plain = k.weather
    k.weather = lambda p, n: (lambda r, g: (clamp(r * (0.8 + 0.35 * noise.noise(p * 3.1)), 0.3, 1),
                                            clamp(g + 0.3 * clamp(noise.noise(p * 1.6 + V(5, 0, 0)) * 2), 0, 0.5)))(*plain(p, n))
    rows = rough_stone(k, (0, 0, 0), 3.1, 0.92, 0.5, seg, levels, "lime", rot=STONE_LEAN, amp=0.07, tone=0.1,
                       smooth=L == 0, worn=L == 0)
    # the runes: a column on the front and one on the back, following the skin of the stone
    if L < 2:
        for side, angle in (("front", 0.75), ("back", 0.25)):
            for i in range(6 if L == 0 else 4):
                y = 2.42 - i * (0.3 if L == 0 else 0.45)
                p = stone_surface(rows, levels, y + 0.08, angle)
                px = stone_surface(rows, levels, y + 0.08, angle + 0.03)
                py = stone_surface(rows, levels, y + 0.2, angle)
                tx, ty = (px - p).normalized(), (py - p).normalized()
                n = tx.cross(ty).normalized()
                if n.dot(p - STONE_LEAN @ V(0, y, 0)) < 0:
                    n = -n
                if tx.cross(ty).dot(n) < 0:
                    tx = -tx
                p = p + n * 0.02
                w = 0.13
                if L == 0:
                    for a, b in rune_strokes(i * 3 + (side == "back")):
                        stroke(k, p + tx * (a[0] - 0.5) * w + ty * (a[1] - 0.8) * w,
                               p + tx * (b[0] - 0.5) * w + ty * (b[1] - 0.8) * w, n, 0.022)
                else:
                    stroke(k, p - ty * 0.11, p + ty * 0.11, n, 0.07, glow=0.6)
    # ring of small stones: field stones set on end, half sunk
    for i in range(7):
        a = TAU * (i + 0.5) / 7 + k.rng.uniform(-0.12, 0.12)
        h = k.rng.uniform(0.38, 0.68)
        rot = Matrix.Rotation(-a + math.pi / 2, 3, "Y") @ Matrix.Rotation(k.rng.uniform(-0.16, 0.16), 3, "X")
        tone = k.tone(0.14, 0.08)
        c = V(math.cos(a) * 2.2, h * 0.5 - 0.1, math.sin(a) * 2.2)
        rock(k, c, (0.42 * k.rng.uniform(0.85, 1.15), h + 0.14, 0.3 * k.rng.uniform(0.85, 1.2)), n=(6, 2, 1)[L],
             tone=tone, rot=rot, seed=i, round_=0.55, amp=0.11, chips=6, moss=0.55, taper=0.25)
        if L == 0:  # small stuff fallen round its foot
            for j in range(2):
                a2 = k.rng.uniform(0, TAU)
                rr = k.rng.uniform(0.05, 0.11)
                rock(k, c + V(math.cos(a2) * 0.28, -c.y + rr * 0.2, math.sin(a2) * 0.28), (rr * 2, rr, rr * 1.6), n=2,
                     tone=tone, seed=100 + i * 2 + j, moss=0.6, chips=2)
    if L == 0:
        for x, z, h in ((0.3, 0.46, 0.13), (0.38, 0.4, 0.08), (0.24, 0.55, 0.055), (-0.42, 0.42, 0.1)):
            k.lathe([(0.034, -0.02), (0.027, h * 0.8), (0.022, h)], 6, "linen", c=(x, 0, z), tone=0.85)
            k.face([V(x + dx, h, z + dz) for dx, dz in ring(6, 0.022)], "linen", tone=0.9)
            flame = V(x, h + 0.012, z)
            for ax in (X, Z):
                k.leaf([flame - ax * 0.012 + Y * 0.012, flame, flame + ax * 0.012 + Y * 0.012, flame + Y * 0.05], "straw",
                       tone=1.0, glow=1.0, r=1, g=0)
        # offerings: a flat stone with a bowl, a loaf and a few sprigs
        k.block((-0.05, 0.03, 0.56), (0.5, 0.09, 0.34), "rubble", rot=Matrix.Rotation(0.2, 3, "Y"), bevel=0.02,
                jitter=0.02, skip=("-y",))
        k.lathe([(0.04, 0), (0.085, 0.05), (0.09, 0.065)], 9, "plank", c=(-0.15, 0.075, 0.56), tone=0.3)
        k.lathe([(0.09, 0.065), (0.06, 0.035)], 9, "plank", c=(-0.15, 0.075, 0.56), r=lambda p: 0.55, tone=0.3)
        k.face([V(-0.15 + x, 0.11, 0.56 + z) for x, z in ring(9, 0.06)], "straw", tone=0.35)
        k.lathe([(0.07, 0), (0.085, 0.03), (0.06, 0.065), (0.0, 0.08)], 9, "daub", c=(0.09, 0.075, 0.55), tone=0.3)
        for i in range(9):
            a = k.rng.uniform(-0.7, 0.7)
            base = V(-0.5 + k.rng.uniform(-0.05, 0.05), 0.02, 0.6 + k.rng.uniform(-0.05, 0.05))
            tip = base + V(math.cos(a) * 0.24, 0.05, math.sin(a) * 0.24)
            side = V(-math.sin(a), 0, math.cos(a)) * 0.022
            k.leaf([base, tip - side, tip + Y * 0.02, tip + side], "straw", tone=0.3, g=0.4)


def runestone_col(c):
    c.box((0.03, 1.2, -0.04), (0.78, 2.8, 0.46))


# wardpost -----------------------------------------------------------------------------------
def wardpost(k):
    L = k.level
    k.moss = 0.8
    seg = (8, 6, 4)[L]
    phase = TAU / seg / 2
    if L == 0:
        prof = [(0.115, -0.6), (0.11, 0.3), (0.103, 1.0), (0.085, 1.04), (0.1, 1.08), (0.102, 1.16), (0.106, 1.5),
                (0.085, 1.53), (0.12, 1.57), (0.115, 1.62), (0.02, 1.72)]
    elif L == 1:
        prof = [(0.115, -0.6), (0.103, 1.1), (0.108, 1.5), (0.12, 1.58), (0.02, 1.72)]
    else:
        prof = [(0.115, -0.6), (0.115, 1.6), (0.02, 1.72)]
    k.lathe(prof, seg, "beam", smooth=False, start=phase, tone=0.55)
    # the ward: a carved disc on the front
    front = 0.118
    n = (14, 8, 4)[L]
    cy, rad = 1.33, 0.125
    pts = [V(math.cos(TAU * i / n) * rad, cy + math.sin(TAU * i / n) * rad, front) for i in range(n)]
    sq = square(2, 2)
    mid = ((sq[0][0] + sq[2][0]) / 2, (sq[0][1] + sq[2][1]) / 2)
    uv = [(mid[0] + math.cos(TAU * i / n) * 0.11, mid[1] + math.sin(TAU * i / n) * 0.11) for i in range(n)]
    k.face(pts, "painted", uv=uv, glow=0.8, tone=0.5, r=1, g=0)
    if L < 2:
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            back = V(0, 0, -0.045)
            k.face([a + back, b + back, b, a], "beam", tone=0.5, r=0.7)
    if L == 0:
        # a bunch of dried herbs hung by the head, on the side
        knot = V(0.135, 1.46, 0.045)
        k.tube([V(0.07, 1.55, 0.02), knot + V(0, 0.02, 0)], 0.008, 4, "straw", tone=0.2)
        k.lathe([(0.022, -0.02), (0.022, 0.02)], 6, "linen", c=knot, tone=0.35)
        for i in range(22):
            a = k.rng.uniform(0, TAU)
            spread = k.rng.uniform(0.02, 0.085)
            tip = knot + V(math.cos(a) * spread + 0.02, -k.rng.uniform(0.2, 0.36), math.sin(a) * spread)
            side = V(-math.sin(a), 0, math.cos(a)) * 0.016
            mid_ = knot.lerp(tip, 0.65)
            tone, g = k.tone(0.25, 0.1), k.rng.uniform(0.15, 0.5)
            q = [knot, mid_ - side, tip, mid_ + side]
            k.leaf(q, "straw", tone=tone, g=g, r=0.85)
    elif L == 1:
        k.lathe([(0.01, 1.14), (0.075, 1.2), (0.015, 1.48)], 5, "straw", c=(0.16, 0, 0.045), tone=0.25,
                g=lambda p: 0.3)


def wardpost_col(c):
    c.box((0, 0.56, 0), (0.22, 2.32, 0.22))


# shrine -------------------------------------------------------------------------------------
def shrine(k):
    L = k.level
    k.beam((0, -0.6, 0), (0, 1.2, 0), 0.2, 0.18, bevel=0.02, tone=0.45)
    if L == 0:  # field stones packed round its foot
        for i in range(6):
            a = TAU * i / 6 + k.rng.uniform(-0.3, 0.3)
            r = k.rng.uniform(0.07, 0.12)
            rock(k, (math.cos(a) * 0.19, r * 0.3, math.sin(a) * 0.18), (r * 2.1, r * 1.3, r * 1.7), n=3, tone=k.tone(0.12, 0.08),
                 rot=Matrix.Rotation(-a, 3, "Y"), seed=i, moss=0.6, chips=3)
    if L == 0:
        for s in (-1, 1):
            k.beam((s * 0.08, 0.82, 0.0), (s * 0.34, 1.16, 0.0), 0.08, 0.07, side=Z)
    k.block((0, 1.235, 0), (0.86, 0.09, 0.46), "beam", rot=None, bevel=0.015, grain=X)
    # cabinet: back, sides, and a front framing a niche
    y0, y1 = 1.28, 2.1
    if L < 2:
        k.block((0, (y0 + y1) / 2, -0.14), (0.66, y1 - y0, 0.06), "boards", bevel=0.006, skip=("-y",))
        for s in (-1, 1):
            k.block((s * 0.29, (y0 + y1) / 2, 0.02), (0.08, y1 - y0, 0.3), "boards", bevel=0.008, skip=("-y", "-z"))
            k.block((s * 0.25, 1.62, 0.18), (0.07, 0.68, 0.045), "beam", bevel=0.01, skip=("-z",))
        k.block((0, 1.325, 0.19), (0.6, 0.085, 0.06), "beam", bevel=0.012, skip=("-z",), grain=X)
        # pointed head of the niche
        for s in (-1, 1):
            q = [V(s * 0.215, 1.76, 0.185), V(s * 0.215, 2.1, 0.185), V(0, 2.1, 0.185), V(0, 2.02, 0.185),
                 V(s * 0.14, 1.9, 0.185)]
            if s > 0:
                q.reverse()
            k.face(q[::-1], "plank", tone=0.25, up=X)
        k.block((0, 2.08, 0.05), (0.66, 0.07, 0.34), "beam", bevel=0.01, grain=X, skip=("-z",))
        k.face([V(-0.25, 1.37, -0.105), V(0.25, 1.37, -0.105), V(0.25, 2.04, -0.105), V(-0.25, 2.04, -0.105)],
               "painted", uv=square(3, 3), tone=0.35, r=0.75)
    else:
        k.block((0, 1.69, 0.02), (0.66, 0.82, 0.36), "boards", skip=("-y",))
        k.face([V(-0.2, 1.37, 0.205), V(0.2, 1.37, 0.205), V(0.2, 1.95, 0.205), V(-0.2, 1.95, 0.205)], "beam",
               tone=0.2, r=0.45)
    if L == 0:
        # a little carved figure with a hood, a candle and a sprig
        k.lathe([(0.085, 1.37), (0.075, 1.5), (0.05, 1.63), (0.035, 1.68)], 8, "plank", c=(0, 0, -0.02), tone=0.55)
        k.lathe([(0.035, 1.68), (0.058, 1.73), (0.048, 1.79), (0.0, 1.83)], 8, "plank", c=(0, 0, -0.02), tone=0.45)
        k.beam((-0.04, 1.56, 0.045), (0.04, 1.6, 0.045), 0.025, 0.025, "plank", bevel=0.004, tone=0.6)
        k.lathe([(0.025, 1.365), (0.022, 1.43)], 6, "linen", c=(0.15, 0, 0.08), tone=0.9)
        k.face([V(0.15 + x, 1.43, 0.08 + z) for x, z in ring(6, 0.022)], "linen", tone=0.9)
        for ax in (X, Z):
            f = V(0.15, 1.44, 0.08)
            q = [f - ax * 0.011 + Y * 0.012, f, f + ax * 0.011 + Y * 0.012, f + Y * 0.048]
            k.leaf(q, "straw", tone=1, glow=1, r=1, g=0)
        for i in range(8):
            base = V(-0.15 + k.rng.uniform(-0.03, 0.03), 1.37, 0.1)
            tip = base + V(k.rng.uniform(-0.09, 0.05), k.rng.uniform(0.09, 0.2), k.rng.uniform(-0.02, 0.07))
            q = [base, tip - X * 0.014, tip + Y * 0.035, tip + X * 0.014]
            tone = k.tone(0.3)
            k.leaf(q, "straw", tone=tone, g=0.45)
    # roof: ridge front to back so the gable faces the road
    start = len(k.verts)
    gable(k, 2.54, 2.05, 0.53, 0.34, 0.06, sag=0.012)
    turn = Matrix.Rotation(math.pi / 2, 3, "Y")
    for i in range(start, len(k.verts)):
        k.verts[i] = turn @ k.verts[i] + V(0, 0, 0.03)
    for z, out in ((0.225, 1), (-0.17, -1)):
        q = [V(-0.34, 2.11, z), V(0.34, 2.11, z), V(0, 2.44, z)]
        k.face(q if out > 0 else q[::-1], "boards", tone=0.4, r=0.6)
    if L < 2:
        k.beam((0, 2.52, 0.34), (0, 2.73, 0.34), 0.04, 0.035, bevel=0.006)
        k.beam((-0.07, 2.665, 0.34), (0.07, 2.665, 0.34), 0.035, 0.03, bevel=0.005)


def shrine_col(c):
    c.box((0, 0.3, 0), (0.22, 1.8, 0.2))
    c.box((0, 1.72, 0.02), (0.78, 0.96, 0.44))


# wheel --------------------------------------------------------------------------------------
def wheel_weather(k):
    def fn(p, n):
        rad = math.hypot(p.y, p.z)
        rim = clamp((rad - 1.35) / 0.75)
        blotch = noise.noise(p * 1.9)
        r = 0.95 - 0.35 * rim - 0.2 * max(0, blotch) - 0.2 * clamp(1 - rad / 0.5)
        g = 0.48 * rim * clamp(0.55 + noise.noise(p * 1.3 + V(0, 9, 0)) * 1.6)
        return clamp(r, 0.35, 1), clamp(g, 0, 0.5)
    return fn


def wheel(k):
    L = k.level
    k.weather = wheel_weather(k)
    turn = lambda a: Matrix.Rotation(a, 3, "X")
    n = (24, 16, 8)[L]
    # two sides: felloes made of short curved timbers
    for s in (-1, 1):
        x = s * 0.45
        for i in range(n):
            a0, a1 = TAU * i / n, TAU * (i + 1) / n
            tone = k.tone(0.42, 0.12 if L == 0 else 0.05)
            pt = lambda a, r, dx: V(x + dx, math.cos(a) * r, math.sin(a) * r)
            ro, ri, h = 1.93, 1.72, 0.06
            faces = [[pt(a0, ri, h), pt(a0, ro, h), pt(a1, ro, h), pt(a1, ri, h)],
                     [pt(a1, ri, -h), pt(a1, ro, -h), pt(a0, ro, -h), pt(a0, ri, -h)],
                     [pt(a0, ro, h), pt(a0, ro, -h), pt(a1, ro, -h), pt(a1, ro, h)],
                     [pt(a0, ri, -h), pt(a0, ri, h), pt(a1, ri, h), pt(a1, ri, -h)]]
            radial = V(0, math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2))
            tangent = V(0, -radial.z, radial.y)
            centre = radial * ((ro + ri) / 2) + V(x, 0, 0)
            for f in faces[:3] if L == 2 else faces:
                m = sum(f, Vector()) / 4 - centre
                if (f[1] - f[0]).cross(f[2] - f[0]).dot(m) < 0:
                    f.reverse()
                k.face(f, "beam", tone=tone, up=tangent)
        # spokes
        for i in range(8 if L < 2 else 0):
            a = TAU * i / 8 + 0.12
            d = turn(a) @ Y
            k.beam(V(x, 0, 0) + d * 0.24, V(x, 0, 0) + d * 1.75, 0.09, 0.13, side=X, ends=False,
                   tone=k.tone(0.45, 0.1))
        if L == 0:
            for i in range(8):
                a = TAU * i / 8 + 0.12
                d = turn(a) @ Y
                k.block(V(x + s * 0.068, 0, 0) + d * 1.82, (0.012, 0.3, 0.07), "iron", rot=turn(a), skip=("-x",) if s > 0 else ("+x",))
    if L == 2:  # crossed spokes as flat strips
        for s in (-1, 1):
            for a in (0.12, 0.12 + math.pi / 2):
                d, e = turn(a) @ Y * 1.75, turn(a) @ Z * 0.07
                q = [V(s * 0.47, 0, 0) - d - e, V(s * 0.47, 0, 0) + d - e, V(s * 0.47, 0, 0) + d + e,
                     V(s * 0.47, 0, 0) - d + e]
                if (q[1] - q[0]).cross(q[2] - q[0]).x * s < 0:
                    q.reverse()
                k.face(q, "beam", tone=0.45)
    # float boards
    m = (24, 16, 8)[L]
    for i in range(m):
        a = TAU * (i + 0.5) / m
        rot = turn(a)
        if L == 2:
            d, t = rot @ Y, rot @ Z * 0.02
            for s in (-1, 1):
                q = [V(x, 0, 0) + d * y + t * s for x, y in ((-0.55, 1.82), (0.55, 1.82), (0.55, 2.2), (-0.55, 2.2))]
                if (q[1] - q[0]).cross(q[2] - q[0]).dot(t * s) < 0:
                    q.reverse()
                k.face(q, "boards", tone=0.4)
            continue
        k.block(rot @ V(0, 2.0, 0), (1.1 if i % 7 else 1.04, 0.4, 0.05), "boards", rot=rot, bevel=0.008,
                grain=X, tone=k.tone(0.4, 0.16 if L == 0 else 0.06), jitter=0.006 if L == 0 else 0)
    if L == 0:  # the sole boards that close the buckets
        for i in range(m):
            a0, a1 = TAU * i / m, TAU * (i + 1) / m
            pt = lambda a, dx, r: V(dx, math.cos(a) * r, math.sin(a) * r)
            tone = k.tone(0.35, 0.1)
            quad = lambda r: [pt(a0, -0.4, r), pt(a0, 0.4, r), pt(a1, 0.4, r), pt(a1, -0.4, r)]
            k.face(quad(1.725), "boards", tone=tone, up=X, r=0.55)
            k.face(quad(1.75)[::-1], "boards", tone=tone, up=X, r=0.55)
    # hub and axle
    if L == 2:
        return
    seg = (12, 8, 5)[L]
    along = Matrix.Rotation(-math.pi / 2, 3, "Z")  # turns +Y to +X
    prof = [(0.2, -0.6), (0.3, -0.52), (0.3, 0.52), (0.2, 0.6)]
    k.lathe(prof, seg, "beam", axis=along, smooth=False, tone=0.45)
    for h, flip in ((-0.6, -1), (0.6, 1)):
        pts = [V(h, math.cos(TAU * i / seg) * 0.2, math.sin(TAU * i / seg) * 0.2) for i in range(seg)]
        k.face(pts if flip > 0 else pts[::-1], "beam", tone=0.5)
    k.tube([(-0.95, 0, 0), (0.95, 0, 0)], 0.13, seg, "beam", caps=True, smooth=False, tone=0.5)
    if L == 0:
        for h in (-0.5, 0.45):
            k.lathe([(0.312, h), (0.312, h + 0.05)], seg, "iron", axis=along, smooth=False)


def wheel_col(c):
    pts = [(math.cos(TAU * i / 8 + TAU / 16) * 2.2, math.sin(TAU * i / 8 + TAU / 16) * 2.2) for i in range(8)]
    front = [V(0.55, y, z) for y, z in pts]
    back = [V(-0.55, y, z) for y, z in pts]
    c.face(front, "iron")
    c.face(back[::-1], "iron")
    for i in range(8):
        j = (i + 1) % 8
        c.face([front[i], back[i], back[j], front[j]], "iron")


# graves -------------------------------------------------------------------------------------
def slab(k, outline, depth, mat, rot, tone, base=V(0, 0, 0), seed=0):
    """A headstone cut to a front outline of (x, y): rounded worn edges all round, chips out of the rim, two
    faces a little uneven, lichen and moss."""
    rnd = random.Random("slab:%s:%d" % (k.name, seed))
    step = (0.078, 0.16, 0.4)[k.level]
    pts = []
    for i, a in enumerate(outline):
        c = outline[(i + 1) % len(outline)]
        n = max(1, round(math.hypot(c[0] - a[0], c[1] - a[1]) / step))
        for j in range(n):
            if k.level < 2 or j == 0:
                pts.append((a[0] + (c[0] - a[0]) * j / n, a[1] + (c[1] - a[1]) * j / n))
    n = len(pts)
    off = V(rnd.uniform(0, 30), rnd.uniform(0, 30), rnd.uniform(0, 30))
    # inward directions and the bites taken out of the edge
    inward = []
    for i in range(n):
        p, a, c = V(*pts[i], 0), V(*pts[i - 1], 0), V(*pts[(i + 1) % n], 0)
        d = ((c - p).normalized() + (p - a).normalized()).normalized()
        inward.append(V(-d.y, d.x, 0))
    bite = []
    for i, (x, y) in enumerate(pts):
        e = noise.noise(V(x * 9, y * 9, 0) + off) * 0.008
        if y > 0.02:
            e += max(0.0, noise.noise(V(x * 5, y * 5, 3) - off) - 0.18) * 0.085
        bite.append(e)
    h = depth / 2
    r = min(0.04, h * 0.6)
    if k.level == 0:
        layers = [(r * 1.25, h), (r * 0.35, h - r * 0.3), (0.0, h - r), (0.0, -h + r), (r * 0.35, -h + r * 0.3), (r * 1.25, -h)]
    else:
        layers = [(r * 0.5, h), (0.0, h - r), (0.0, -h + r), (r * 0.5, -h)]
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n

    def at(x, y, z):
        if y > 0.0:
            z += noise.noise(V(x * 6, y * 6, z * 20) + off) * 0.006
        return base + rot @ V(x, y, z)

    rows = []
    for inset, z in layers:
        rows.append([at(x + inward[i].x * (inset + bite[i]), y + inward[i].y * (inset + bite[i]), z) for i, (x, y) in enumerate(pts)])
    start = len(k.faces)
    o = (rnd.random(), rnd.random())
    for a in range(len(rows) - 1):
        for i in range(n):
            j = (i + 1) % n
            if pts[i][1] < -0.2 and pts[j][1] < -0.2:
                continue
            mid = (rows[a][i] + rows[a + 1][j]) / 2
            want = mid - (base + rot @ V(cx, cy, 0))
            for tri in ((rows[a][i], rows[a + 1][i], rows[a + 1][j]), (rows[a][i], rows[a + 1][j], rows[a][j])):
                tri = list(tri)
                if (tri[1] - tri[0]).cross(tri[2] - tri[0]).dot(want) < 0:
                    tri.reverse()
                k.face(tri, mat, tone=tone, off=o, smooth=k.level == 0)
    for row, side in ((rows[0], 1), (rows[-1], -1)):
        middle = at(cx, cy, h * side)
        for i in range(n):
            j = (i + 1) % n
            tri = [row[i], row[j], middle]
            if (tri[1] - tri[0]).cross(tri[2] - tri[0]).dot(rot @ V(0, 0, side)) < 0:
                tri.reverse()
            k.face(tri, mat, tone=tone, off=o, smooth=k.level == 0)
    for f in k.faces[start:]:
        for m, (rr, g, t, al) in enumerate(f[3]):
            p = k.verts[f[0][m]]
            t = tone + clamp((noise.noise(p * 8 + off) - 0.12) * 4) * 0.4 + noise.noise(p * 3 - off) * 0.1
            g += clamp((p.y - 0.62) * 2.5) * 0.45 * clamp(0.3 + noise.noise(p * 7 + off) * 2)
            rr *= 0.86 + 0.3 * noise.noise(p * 10 - off)
            f[3][m] = (clamp(rr, 0.3, 1), clamp(g, 0, 0.7), clamp(t), al)
    weld(k, start)


GLYPHS = {
    "I": [((0.5, 0), (0.5, 1))],
    "H": [((0, 0), (0, 1)), ((1, 0), (1, 1)), ((0, 0.5), (1, 0.5))],
    "S": [((1, 0.9), (0.2, 1)), ((0.2, 1), (0, 0.75)), ((0, 0.75), (1, 0.3)), ((1, 0.3), (0.8, 0)), ((0.8, 0), (0, 0.1))],
    "A": [((0, 0), (0.5, 1)), ((0.5, 1), (1, 0)), ((0.22, 0.4), (0.78, 0.4))],
    "M": [((0, 0), (0, 1)), ((0, 1), (0.5, 0.4)), ((0.5, 0.4), (1, 1)), ((1, 1), (1, 0))],
    "R": [((0, 0), (0, 1)), ((0, 1), (0.9, 0.8)), ((0.9, 0.8), (0, 0.5)), ((0.3, 0.55), (1, 0))],
    "V": [((0, 1), (0.5, 0)), ((0.5, 0), (1, 1))],
}


def letters(word, cx, y, w, h, gap=0.35):
    """Strokes for a row of cut letters centred on cx."""
    out = []
    x = cx - (len(word) * w * (1 + gap) - w * gap) / 2
    for ch in word:
        out += [((x + a[0] * w, y + a[1] * h), (x + b[0] * w, y + b[1] * h)) for a, b in GLYPHS[ch]]
        x += w * (1 + gap)
    return out


def carve(k, rot, depth, marks, width=0.014, mat="lime", lift=0.0075):
    """Grooves: a dark floor with the lit lower lip beside it."""
    n = rot @ Z
    for a, c in marks:
        p, q = rot @ V(a[0], a[1], depth / 2 + lift), rot @ V(c[0], c[1], depth / 2 + lift)
        d = (q - p).normalized()
        s = n.cross(d).normalized()
        p, q = p - d * width * 0.3, q + d * width * 0.3
        k.face([p - s * width / 2, q - s * width / 2, q + s * width / 2, p + s * width / 2], mat, tone=0.0, r=0.3, g=0)
        lip = s if s.y < 0 or (abs(s.y) < 1e-3 and s.x > 0) else -s
        quad = [p + lip * width * 0.52, q + lip * width * 0.52, q + lip * width * 0.95, p + lip * width * 0.95]
        if (quad[1] - quad[0]).cross(quad[2] - quad[0]).dot(n) < 0:
            quad.reverse()
        k.face(quad, mat, tone=0.75, r=1.0, g=0)


def grave_foot(k, w):
    if k.level:
        return
    for i in range(2):
        x = (i - 0.5) * w * 0.7 + k.rng.uniform(-0.04, 0.04)
        r = k.rng.uniform(0.04, 0.075)
        rock(k, (x, r * 0.15, (0.13 if i % 2 else -0.12) + k.rng.uniform(-0.02, 0.03)), (r * 2.2, r, r * 1.6), n=2, tone=0.1,
             seed=40 + i, chips=2, moss=0.6)


def gravestone_a(k):
    k.moss = 1.2
    L = k.level
    rot = Matrix.Rotation(math.radians(7), 3, "Z") @ Matrix.Rotation(math.radians(-9), 3, "X")
    n = (8, 4, 2)[L]
    top = [(math.cos(math.pi * i / n) * 0.29, 0.58 + math.sin(math.pi * i / n) * 0.27) for i in range(n + 1)]
    slab(k, [(-0.26, -0.3), (0.26, -0.3)] + top, 0.14, "lime", rot, 0.1)
    if L == 0:
        carve(k, rot, 0.14, [((0, 0.51), (0, 0.76)), ((-0.085, 0.68), (0.085, 0.68))], width=0.022)
        carve(k, rot, 0.14, letters("IHS", 0, 0.34, 0.06, 0.09), width=0.012)
        carve(k, rot, 0.14, letters("MARIA", 0, 0.22, 0.045, 0.065), width=0.009)
    grave_foot(k, 0.5)


def gravestone_b(k):
    k.moss = 1.1
    L = k.level
    rot = Matrix.Rotation(math.radians(-8), 3, "Z") @ Matrix.Rotation(math.radians(5), 3, "X")
    n = (14, 8, 6)[L]
    cy, rad = 0.82, 0.27
    start, end = -math.pi / 2 + 0.5, math.pi * 1.5 - 0.5
    disc = [(math.cos(start + (end - start) * i / n) * rad, cy + math.sin(start + (end - start) * i / n) * rad)
            for i in range(n + 1)]
    outline = [(-0.19, -0.3), (0.19, -0.3), (0.12, 0.5)] + disc + [(-0.12, 0.5)]
    slab(k, outline, 0.13, "lime", rot, 0.14)
    if L == 0:
        carve(k, rot, 0.13, [((0, 0.66), (0, 0.98)), ((-0.16, 0.82), (0.16, 0.82))], width=0.024)
        m = 12
        carve(k, rot, 0.13, [((math.cos(TAU * i / m) * 0.195, cy + math.sin(TAU * i / m) * 0.195),
                              (math.cos(TAU * (i + 1) / m) * 0.195, cy + math.sin(TAU * (i + 1) / m) * 0.195))
                             for i in range(m)], width=0.011)
        carve(k, rot, 0.13, letters("IVA", 0, 0.32, 0.045, 0.07), width=0.009)
    grave_foot(k, 0.42)


def stake(k, a, b, w, d, tone, seed, side=(1, 0, 0), segs=6):
    """A weathered wooden member: eight sides round a squared section, wavering, its end rotted ragged."""
    rnd = random.Random("stake:%s:%d" % (k.name, seed))
    a, b = Vector(a), Vector(b)
    along = (b - a).normalized()
    x = Vector(side)
    x = (x - along * x.dot(along)).normalized()
    z = x.cross(along)
    ring_ = [(1, 0.55), (0.55, 1), (-0.55, 1), (-1, 0.55), (-1, -0.55), (-0.55, -1), (0.55, -1), (1, -0.55)]
    segs = segs if k.level == 0 else 1
    rows, uv = [], []
    o = (rnd.random(), rnd.random())
    for i in range(segs + 1):
        t = i / segs
        p = a.lerp(b, t)
        if 0 < i < segs:
            p += x * rnd.uniform(-0.007, 0.007) + z * rnd.uniform(-0.006, 0.006)
        grow = 1 + rnd.uniform(-0.09, 0.09)
        ragged = rnd.uniform(-0.02, 0.006) if i == segs and k.level == 0 else 0
        rows.append([p + x * e[0] * w / 2 * grow + z * e[1] * d / 2 * grow + along * (rnd.uniform(-0.02, 0.012) if i == segs else ragged)
                     for e in ring_])
        uv.append([(j * 0.04 / PER["beam"] + o[0], (b - a).length * t / PER["beam"] + o[1]) for j in range(9)])
    if (rows[0][1] - rows[0][0]).cross(rows[1][0] - rows[0][0]).dot(rows[0][0] - a) < 0:
        rows = [row[::-1] for row in rows]
    start = len(k.faces)
    k.grid(rows, "beam", uv, closed=True, smooth=False, tone=tone)
    for row, way in ((rows[0], -along), (rows[-1], along)):
        mid = sum(row, Vector()) / 8 + way * 0.006
        for j in range(8):
            tri = [row[j], row[(j + 1) % 8], mid]
            if (tri[1] - tri[0]).cross(tri[2] - tri[0]).dot(way) < 0:
                tri.reverse()
            k.face(tri, "beam", tone=clamp(tone + 0.2), r=0.55)
    for f in k.faces[start:]:
        for m, (rr, g, t, al) in enumerate(f[3]):
            p = k.verts[f[0][m]]
            g += clamp(noise.noise(p * 6) * 2.5 - 0.3) * 0.35 + (0.3 if p.y > b.y - 0.04 and along.y > 0.7 else 0)
            f[3][m] = (clamp(rr * (0.85 + 0.3 * noise.noise(p * 9)), 0.3, 1), clamp(g, 0, 0.7), clamp(t + noise.noise(p * 5) * 0.2), al)


def cross(k):
    L = k.level
    k.moss = 1.0
    rot = Matrix.Rotation(math.radians(10), 3, "Z") @ Matrix.Rotation(math.radians(4), 3, "X")
    stake(k, rot @ V(0, -0.35, 0), rot @ V(0, 1.13, 0), 0.105, 0.085, 0.55, 1, side=rot @ X, segs=7)
    stake(k, rot @ V(-0.31, 0.8, 0.052), rot @ V(0.31, 0.815, 0.052), 0.098, 0.052, 0.45, 2, side=rot @ Y, segs=5)
    if L < 2:
        for s in (-1, 1):
            k.beam(rot @ V(0, 1.24, 0.01), rot @ V(s * 0.24, 1.02, 0.01), 0.025, 0.13, "boards", bevel=0.005,
                   side=rot @ V(s * 0.22, 0.24, 0), tone=0.4)
    if L == 0:
        for x in (-0.028, 0.028):
            k.block(rot @ V(x, 0.81, 0.084), (0.017, 0.017, 0.012), "iron", rot=rot, skip=("-z",))
        # cut into the post under the arm
        carve(k, rot, 0.085, [((0, 0.53), (0, 0.69)), ((-0.03, 0.64), (0.03, 0.64))], width=0.01, mat="beam", lift=0.008)
        carve(k, rot, 0.085, letters("IHS", 0, 0.43, 0.018, 0.05, 0.4), width=0.006, mat="beam", lift=0.008)
        for i, (x, z, r) in enumerate(((0.0, 0.11, 0.1), (-0.12, -0.03, 0.085), (0.13, -0.04, 0.075), (0.02, -0.11, 0.07), (-0.11, 0.1, 0.055))):
            rock(k, (x, 0.025, z), (r * 1.9, r * 1.1, r * 1.6), n=3 if i < 1 else 2, tone=0.12, seed=60 + i, chips=3, moss=0.6)


# ---------------------------------------------------------------------------------------------
# The buildings, on the shared helpers in timber.py. Here `b` is a timber.Builder.


def reveal(wall, o, depth=0.13, mat="beam", n=0.0, floor=True):
    """timber.Wall.reveal with its faces turned into the opening (they face the other way there)."""
    b = wall.b
    if b.lod:
        return
    mid = wall.pt((o.u0 + o.u1) / 2, (o.y0 + o.y1) / 2, n - depth / 2)
    tone = b.tone(0.1, 0.4)
    sides = [((o.u0, o.y0), (o.u0, o.y1)), ((o.u1, o.y0), (o.u1, o.y1)), ((o.u0, o.y1), (o.u1, o.y1))]
    for p, q in sides + ([((o.u0, o.y0), (o.u1, o.y0))] if floor else []):
        pts = [wall.pt(*p, n), wall.pt(*q, n), wall.pt(*q, n - depth), wall.pt(*p, n - depth)]
        toward(b, pts, mat, mid - sum(pts, Vector()) / 4, grime=0.65, tone=tone)


timber.Wall.reveal = reveal


def area(uy):
    return sum(a[0] * b_[1] - b_[0] * a[1] for a, b_ in zip(uy, uy[1:] + uy[:1]))


def flat(b, w, uy, mat, n=0.0, **kw):
    """A polygon in a wall's (u, y) plane facing outwards, whatever order it came in."""
    uy = list(uy)
    if area(uy) < 0:
        uy.reverse()
        if "uv" in kw:
            kw["uv"] = kw["uv"][::-1]
    b.face([w.pt(u, y, n) for u, y in uy], mat, **kw)


def toward(b, pts, mat, direction, **kw):
    """A polygon wound so that it faces `direction`."""
    pts = [Vector(p) for p in pts]
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
    if len(pts) > 3:
        n += (pts[2] - pts[0]).cross(pts[3] - pts[0])
    if n.dot(Vector(direction)) < 0:
        pts.reverse()
        if "uv" in kw:
            kw["uv"] = kw["uv"][::-1]
    b.face(pts, mat, **kw)


def pole(b, p0, p1, w, **kw):
    """A free standing square timber. timber.beam draws only its front face away from LOD0."""
    if b.lod == 0:
        kw.setdefault("out", (0, 0, 1) if abs(p1[1] - p0[1]) > 0.5 else (0, 1, 0))
        half = Vector(kw["out"]) * w / 2
        b.beam(Vector(p0) - half, Vector(p1) - half, w, w, back=True, **kw)
        return
    way = (Vector(p1) - Vector(p0)).normalized()
    flat_side = Vector((1, 0, 0)) if abs(way.y) > 0.9 else Vector((0, 1, 0)).cross(way).normalized()
    side = flat_side + way.cross(flat_side)  # 45 degrees round, so that the four sides lie square
    b.cyl(p0, p1, w * 0.7, sides=4, caps=(False, False), side=side, tone=kw.get("tone"))


def arc(u, spring, w, n):
    """A pointed arch from the left springing over the apex to the right one."""
    left = [(u + w / 2 + math.cos(math.pi - math.pi / 3 * i / n) * w, spring + math.sin(math.pi / 3 * i / n) * w)
            for i in range(n + 1)]
    return left + [(2 * u - x, y) for x, y in left[-2::-1]]


def lancet(b, w, u, sill, width, spring, depth=0.3, fill="lime", glass=(0, 0), surround=True, back=True):
    """A pointed opening. Returns the rectangle to leave out of the wall panel."""
    n = {0: 4, 1: 2, 2: 2}[b.lod]
    top = spring + width * 0.866
    u0, u1 = u - width / 2, u + width / 2
    curve = arc(u, spring, width, n)
    outline = [(u0, sill), (u1, sill)] + curve[::-1]

    def pane(pts, at, grime=1.0):
        if glass is None:
            flat(b, w, pts, "iron", at, tone=0.05, grime=0.25)
            return
        col, row = glass
        lo, hi = min(p[1] for p in pts), max(p[1] for p in pts)
        uv = [(col / 4 + 0.008 + (x - u0) / width * 0.234, 1 - (row + 1) / 4 + 0.008 + (y - lo) / max(hi - lo, 0.01) * 0.234)
              for x, y in pts]
        flat(b, w, pts, "painted", at, uv=uv, tone=0.5, grime=grime)

    if b.lod == 2:  # well clear of the wall, which is coarser here and warped apart from it
        if glass is not None:
            pane([(u0, sill), (u1, sill), (u1, spring), (u, top), (u0, spring)], 0.09)
        return timber.Opening(u0, u1, sill, top)
    for corner, part in (((u0, top), curve[: n + 1]), ((u1, top), curve[n:])):
        for a, c in zip(part, part[1:]):
            flat(b, w, [corner, a, c], fill, tone=0.55)
    at = -depth if b.lod == 0 else -0.06
    if back:
        height = spring - sill
        rows = max(1, round(height / (width * 1.4))) if b.lod == 0 else 1
        for i in range(rows):
            y0, y1 = sill + height * i / rows, sill + height * (i + 1) / rows
            pane([(u0, y0), (u1, y0), (u1, y1), (u0, y1)], at)
        pane([(u0, spring)] + curve[1:-1] + [(u1, spring)], at)
    if b.lod == 0:
        rim = [(u0, sill)] + curve + [(u1, sill), (u0, sill)]
        centre = w.pt(u, (sill + spring) / 2, -depth / 2)
        lip = 0.035 if surround else 0.0
        for a, c in zip(rim, rim[1:]):
            pts = [w.pt(*a, lip), w.pt(*c, lip), w.pt(*c, -depth), w.pt(*a, -depth)]
            toward(b, pts, "ashlar", centre - sum(pts, Vector()) / 4, tone=b.tone(0.08), grime=0.75)
    if surround:
        t = 0.17
        outer = [(u0 - t, sill)] + arc(u, spring, width + 2 * t, n) + [(u1 + t, sill)]
        inner = [(u0, sill)] + curve + [(u1, sill)]
        for i in range(len(inner) - 1):
            tone = b.tone(0.16 if b.lod == 0 else 0.05, 0.58)
            flat(b, w, [outer[i], outer[i + 1], inner[i + 1], inner[i]], "ashlar", 0.035, tone=tone)
            if b.lod == 0:
                pts = [w.pt(*outer[i], 0.035), w.pt(*outer[i + 1], 0.035), w.pt(*outer[i + 1], 0), w.pt(*outer[i], 0)]
                toward(b, pts, "ashlar", (pts[0] + pts[1]) / 2 - centre, tone=tone)
        if b.lod == 0:  # weathered sill
            lo, hi = u0 - 0.24, u1 + 0.24
            front = [w.pt(lo, sill - 0.14, 0.1), w.pt(hi, sill - 0.14, 0.1), w.pt(hi, sill - 0.07, 0.1),
                     w.pt(lo, sill - 0.07, 0.1)]
            toward(b, front, "ashlar", w.n, tone=0.55)
            toward(b, [front[3], front[2], w.pt(hi, sill + 0.01, -0.02), w.pt(lo, sill + 0.01, -0.02)], "ashlar",
                   (0, 1, 0), tone=0.6, moss=0.15)
            toward(b, [front[0], front[1], w.pt(hi, sill - 0.16, 0), w.pt(lo, sill - 0.16, 0)], "ashlar", (0, -1, 0),
                   grime=0.6)
            for x, out in ((lo, -w.d), (hi, w.d)):
                toward(b, [w.pt(x, sill - 0.16, 0), w.pt(x, sill - 0.14, 0.1), w.pt(x, sill - 0.07, 0.1),
                           w.pt(x, sill + 0.01, 0)], "ashlar", out)
    return timber.Opening(u0, u1, sill, top)


def quoins(b, x, z, sx, sz, y0, y1, h=0.42):
    """Dressed corner stones, long and short in turn, on the corner at (x, z) facing (sx, sz)."""
    out = 0.032
    if b.lod:
        lx = 0.48
        toward(b, [(x - sx * lx, y0, z + sz * out), (x + sx * out, y0, z + sz * out), (x + sx * out, y1, z + sz * out),
                   (x - sx * lx, y1, z + sz * out)], "ashlar", (0, 0, sz), tone=0.55)
        toward(b, [(x + sx * out, y0, z - sz * lx), (x + sx * out, y0, z + sz * out), (x + sx * out, y1, z + sz * out),
                   (x + sx * out, y1, z - sz * lx)], "ashlar", (sx, 0, 0), tone=0.55)
        return
    y, i = y0, 0
    while y < y1 - 0.1:
        top = min(y + h * b.rng.uniform(0.85, 1.15), y1)
        if y1 - top < 0.2:
            top = y1
        lx, lz = (0.68, 0.34) if i % 2 else (0.34, 0.68)
        lo = (min(x - sx * lx, x + sx * out), y + 0.012, min(z - sz * lz, z + sz * out))
        hi = (max(x - sx * lx, x + sx * out), top - 0.012, max(z - sz * lz, z + sz * out))
        b.box(lo, hi, "ashlar", tone=b.tone(0.2, 0.55))
        y, i = top, i + 1


def buttress(b, w, u, h, width=0.6, depth=0.75, back=0.0):
    stages = ((-0.6, h * 0.55, depth), (h * 0.55 - depth * 0.6, h, depth * 0.55))
    u0, u1 = u - width / 2, u + width / 2
    if b.lod == 2:
        stages = ((-0.6, h * 0.8, depth * 0.85),)
    for y0, y1, d in stages:
        cap = d * 0.75
        face = y1 - cap
        courses = 1 if b.lod else max(1, round((face - y0) / 0.5))
        for i in range(courses):
            a, c = y0 + (face - y0) * i / courses, y0 + (face - y0) * (i + 1) / courses
            tone = b.tone(0.14 if b.lod == 0 else 0.04, 0.5)
            off = b.off()
            toward(b, [w.pt(u0, a, d), w.pt(u1, a, d), w.pt(u1, c, d), w.pt(u0, c, d)], "ashlar", w.n, tone=tone,
                   uvoff=off)
            for x, way in ((u0, -w.d), (u1, w.d)):
                toward(b, [w.pt(x, a, -back), w.pt(x, a, d), w.pt(x, c, d), w.pt(x, c, -back)], "ashlar", way, tone=tone - 0.04,
                       uvoff=off)
        toward(b, [w.pt(u0, face, d), w.pt(u1, face, d), w.pt(u1, y1 + 0.1, 0), w.pt(u0, y1 + 0.1, 0)], "ashlar",
               w.n + timber.UP, tone=0.45, moss=0.25)
        for x, way in ((u0, -w.d), (u1, w.d)):
            toward(b, [w.pt(x, face, -back), w.pt(x, face, d), w.pt(x, y1 + 0.1, 0), w.pt(x, y1 + 0.1, -back)], "ashlar", way, tone=0.45)


def course(b, w, y, u0, u1, h=0.18, out=0.09):
    """A projecting string course or cornice, mitred so that neighbouring walls meet."""
    if b.lod == 2:
        return
    lo, hi = y + h * 0.6, y + h
    a, c = w.pt(u0 - out, y, out), w.pt(u1 + out, y, out)
    d, e = w.pt(u0 - out, lo, out), w.pt(u1 + out, lo, out)
    toward(b, [a, c, e, d], "ashlar", w.n, tone=0.55)
    toward(b, [d, e, w.pt(u1, hi, 0), w.pt(u0, hi, 0)], "ashlar", w.n + timber.UP, tone=0.45, moss=0.2)
    toward(b, [a, c, w.pt(u1, y, 0), w.pt(u0, y, 0)], "ashlar", -timber.UP, grime=0.5)


def iron_cross(b, c, h):
    c = Vector(c)
    t = 0.035 if b.lod == 0 else 0.05
    b.box((c.x - t, c.y, c.z - t), (c.x + t, c.y + h, c.z + t), "iron", skip=("-y",))
    b.box((c.x - t * 0.8, c.y + h * 0.62, c.z - h * 0.27), (c.x + t * 0.8, c.y + h * 0.62 + t * 2, c.z + h * 0.27), "iron")


def ring_wall(b, centre, pts_out, y0, y1, mat, **kw):
    for a, c in zip(pts_out, pts_out[1:]):
        mid = Vector(((a[0] + c[0]) / 2 - centre[0], 0, (a[1] + c[1]) / 2 - centre[1]))
        toward(b, [(a[0], y0, a[1]), (c[0], y0, c[1]), (c[0], y1, c[1]), (a[0], y1, a[1])], mat, mid, **kw)


def spire(b):
    cx, cz = -9.0, 0.0
    levels = [(16.85, 3.5, 3.5 * math.sqrt(2)), (17.5, 3.0, 3.55), (18.7, 2.6, 2.7), (21.2, 1.85, 1.9),
              (24.0, 1.02, 1.05), (27.2, 0.07, 0.07)]
    if b.lod == 1:
        levels = [levels[i] for i in (0, 1, 2, 4, 5)]
    if b.lod == 2:
        levels = [levels[i] for i in (0, 2, 5)]
    rings = []
    for k, (y, mid, corner) in enumerate(levels):
        lean = 0.12 * ((y - 17) / 10) ** 2
        row = []
        for i in range(8):
            a = math.pi / 4 * i
            r = mid if i % 2 == 0 else corner
            row.append(Vector((cx + math.cos(a) * r + lean, y, cz - math.sin(a) * r)))
        rings.append(row)
    for k, (lo, hi) in enumerate(zip(rings, rings[1:])):
        for i in range(8):
            j = (i + 1) % 8
            mid = (lo[i] + lo[j]) / 2
            north = 0.3 if mid.z < cz - 0.5 else 0.06
            toward(b, [lo[i], lo[j], hi[j], hi[i]], "shingle", (mid.x - cx, 1.0, mid.z - cz),
                   tone=b.tone(0.05, 0.44), moss=north * (1 if k < 3 else 0.4))
    under = [Vector((cx + (p.x - cx) * 0.82, p.y - 0.02, p.z * 0.82)) for p in rings[0]]
    for i in range(8):
        j = (i + 1) % 8
        toward(b, [rings[0][i], rings[0][j], under[j], under[i]], "boards", (0, -1, 0), grime=0.45)
    if b.lod < 2:
        tip = (cx + 0.12, 27.1, cz)
        b.cyl(tip, (tip[0], 27.55, cz), 0.09, 0.05, sides=6, mat="iron")
        iron_cross(b, (tip[0], 27.5, cz), 1.1)
    else:
        iron_cross(b, (cx + 0.12, 27.2, cz), 1.4)


def church(b):
    b.hewn = True  # stood next to: stone by stone at the nearest level
    b.coarse = 1.9  # long walls: big stones
    H = 6.0
    # --- nave ------------------------------------------------------------------------------
    south = b.wall((-6, 4), (9, 4))
    north = b.wall((9, -4), (-6, -4))
    for side, wall, spots in (("s", south, (1.3, 5.3, 9.55)), ("n", north, (1.8, 5.95, 9.6, 13.2))):
        ops = []
        if side == "s":
            spots = (7.3, 11.5)
            door = wall.door_opening(3.5, 1.35, 2.15)
            ops.append(door)
        else:
            spots = (3.4, 7.5, 11.6)
        for u in spots:
            ops.append(lancet(b, wall, u, 2.1, 0.85, 3.9))
        wall.panel(-0.6, H, "lime", ops, eaves=H, tone=0.55, step=2.4)
        wall.plinth(0.75, out=0.09, u0=-0.09, u1=15.09, openings=[door] if side == "s" else [], stones=False)
        for u in ((5.3, 9.3, 14.62) if side == "s" else (0.38, 5.45, 9.55, 14.0)):
            buttress(b, wall, u, 5.1)
        course(b, wall, H - 0.22, 0, 15, 0.2, 0.1)
        if side == "s":
            wall.door(3.5, 1.35, 2.15, hinge=-1, step=True, frame=False)
            # a dressed arch over the porch door
            n = 4 if b.lod == 0 else 2
            inner, outer = arc(3.5, 2.33, 1.35, n), arc(3.5, 2.33, 1.75, n)
            for i in range(len(inner) - 1):
                flat(b, wall, [outer[i], outer[i + 1], inner[i + 1], inner[i]], "ashlar", 0.05, tone=b.tone(0.15, 0.55))
            flat(b, wall, [(2.825, 2.33)] + inner[1:-1] + [(4.175, 2.33)], "boards", 0.025, tone=0.3, grime=0.7)
            for x0, x1 in ((2.63, 2.83), (4.17, 4.37)):
                flat(b, wall, [(x0, 0.18), (x1, 0.18), (x1, 2.33), (x0, 2.33)], "ashlar", 0.05, tone=0.55)
    quoins(b, 9, 4, 1, 1, -0.6, H - 0.2)
    quoins(b, 9, -4, 1, -1, -0.6, H - 0.2)
    quoins(b, -6, 4, -1, 1, -0.6, H - 0.2)
    quoins(b, -6, -4, -1, -1, -0.6, H - 0.2)
    with b.at(1.5, 0, 0):
        roof = timber.gable_roof(b, 15, 8, H, pitch=52, mat="shingle", ends=(True, True), over=0.45, verge=0.25,
                                 moss=0.4, sag=0.06, tone=0.42)
    east = b.wall((9, 4), (9, -4))
    east.panel(H - 0.01, roof.H + roof.rise, "lime", clips=roof.gable_clips(), tone=0.55, step=2.4)
    east.panel(-0.6, H, "lime", u0=0.0, u1=1.0, tone=0.55)
    east.panel(-0.6, H, "lime", u0=7.0, u1=8.0, tone=0.55)
    east.panel(4.9, H, "lime", u0=1.0, u1=7.0, tone=0.55)
    east.plinth(0.75, out=0.09, u1=1.0, stones=False)
    east.plinth(0.75, out=0.09, u0=7.0, stones=False)
    west = b.wall((-6, -4), (-6, 4))
    for u0, u1 in ((0, 1.0), (7.0, 8.0)):
        west.panel(-0.6, roof.H + roof.rise, "lime", u0=u0, u1=u1, clips=roof.gable_clips(), tone=0.55)
        west.plinth(0.75, out=0.09, u0=u0, u1=u1, stones=False)
    iron_cross(b, (9.15, roof.H + roof.rise + 0.25, 0), 0.9)
    # --- apse ------------------------------------------------------------------------------
    sides = 5 if b.lod < 2 else 3
    pts = [(9 + 3.0 * math.sin(math.pi * i / sides), 3.0 * math.cos(math.pi * i / sides)) for i in range(sides + 1)]
    for i in range(sides):
        wall = b.wall(pts[i], pts[i + 1])
        ops = [lancet(b, wall, wall.L / 2, 2.0, 0.55, 3.4, depth=0.25)] if i % 2 == 0 and b.lod < 2 else []
        wall.panel(-0.6, 5.0, "lime", ops, eaves=5.0, tone=0.55, step=2.4)
        wall.plinth(0.75, out=0.09, u0=-0.06, u1=wall.L + 0.06, stones=False)
        course(b, wall, 4.82, -0.03, wall.L + 0.03, 0.18, 0.1)
        if 0 < i and b.lod < 2:
            with b.at(pts[i][0], 0, pts[i][1], 90 - 0 + math.degrees(math.pi * i / sides) - 90):
                corner = b.wall((-0.5, 0), (0.5, 0))
                buttress(b, corner, 0.5, 4.2, width=0.45, depth=0.55, back=0.2)
    apex = Vector((9.0, 8.4, 0))
    eave = [Vector((9 + 3.45 * math.sin(math.pi * i / sides), 4.85, 3.45 * math.cos(math.pi * i / sides)))
            for i in range(sides + 1)]
    for a, c in zip(eave, eave[1:]):
        mid = (a + c) / 2
        rows = 1 if b.lod else 4
        for k in range(rows):
            f, g = k / rows, (k + 1) / rows
            toward(b, [a.lerp(apex, f), c.lerp(apex, f), c.lerp(apex, g), a.lerp(apex, g)] if g < 1 else
                   [a.lerp(apex, f), c.lerp(apex, f), apex], "shingle", (mid.x - 9, 2.0, mid.z), tone=b.tone(0.05, 0.42),
                   moss=0.3 if mid.z < 0 else 0.08)
        d = Vector((0, -0.12, 0))
        toward(b, [a, c, c + d, a + d], "boards", (mid.x - 9, 0, mid.z), tone=0.35)
        ia = Vector((9 + (a.x - 9) * 0.86, 4.9, a.z * 0.86))
        ic = Vector((9 + (c.x - 9) * 0.86, 4.9, c.z * 0.86))
        toward(b, [a + d, c + d, ic, ia], "boards", (0, -1, 0), grime=0.45)
    # --- tower -----------------------------------------------------------------------------
    faces = dict(south=b.wall((-12, 3), (-6, 3)), east=b.wall((-6, 3), (-6, -3)),
                 north=b.wall((-6, -3), (-12, -3)), west=b.wall((-12, -3), (-12, 3)))
    for name, wall in faces.items():
        base = 7.0 if name == "east" else -0.6
        ops = [lancet(b, wall, 3, 13.3, 1.2, 14.7, depth=0.4, glass=None)]
        if name != "east":
            ops.append(lancet(b, wall, 3, 9.0, 0.32, 10.0, depth=0.35, glass=None))
        wall.panel(base, 17.0, "lime", ops, eaves=17.0, tone=0.55, step=2.6)
        if b.lod == 2:
            flat(b, wall, [(2.4, 13.3), (3.6, 13.3), (3.6, 14.9), (3, 15.7), (2.4, 14.9)], "boards", 0.1, tone=0.35,
                 grime=0.6)
        if b.lod < 2:  # louvres
            for i in range(6 if b.lod == 0 else 3):
                y = 13.4 + i * (0.36 if b.lod == 0 else 0.72)
                wd = 0.62 if y < 14.7 else 0.62 - (y - 14.7) * 0.45
                q = [wall.pt(3 - wd, y, -0.06), wall.pt(3 + wd, y, -0.06), wall.pt(3 + wd, y + 0.24, -0.3),
                     wall.pt(3 - wd, y + 0.24, -0.3)]
                toward(b, q, "boards", wall.n + timber.UP, tone=b.tone(0.12, 0.4))
                toward(b, [p_ - timber.UP * 0.045 for p_ in q], "boards", -(wall.n + timber.UP), tone=0.35, grime=0.5)
                toward(b, [q[0], q[1], q[1] - timber.UP * 0.045, q[0] - timber.UP * 0.045], "boards", wall.n, tone=0.35)
        if name != "east":
            wall.plinth(1.0, out=0.12, u0=-0.12, u1=6.12, stones=False)
            course(b, wall, 6.7, 0, 6, 0.2, 0.09)
        course(b, wall, 12.2, 0, 6, 0.2, 0.09)
        course(b, wall, 16.75, -0.1, 6.1, 0.27, 0.15)
    for sx, sz in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        quoins(b, -9 + 3 * sx, 3 * sz, sx, sz, -0.6 if sx < 0 else 7.0, 16.75)
    for wall, spots in ((faces["west"], (0.36, 5.64)), (faces["south"], (0.36,)), (faces["north"], (5.64,))):
        for u in spots:
            buttress(b, wall, u, 8.4, width=0.7, depth=0.9)
    # the round window in the west face
    wall = faces["west"]
    n = {0: 16, 1: 10, 2: 8}[b.lod]
    cy, rad = 5.0, 0.95
    ang = [2 * math.pi * i / n for i in range(n)]
    glass = [(3 + math.cos(a) * rad, cy + math.sin(a) * rad) for a in ang]
    flat(b, wall, glass, "painted", 0.012, uv=[(0.875 + math.cos(a) * 0.119, 0.375 + math.sin(a) * 0.119) for a in ang],
         tone=0.55)
    for i in range(n):
        a, c = ang[i], ang[(i + 1) % n]
        p = lambda t, r, d: wall.pt(3 + math.cos(t) * r, cy + math.sin(t) * r, d)
        tone = b.tone(0.12, 0.58)
        toward(b, [p(a, rad, 0.13), p(c, rad, 0.13), p(c, rad + 0.24, 0.1), p(a, rad + 0.24, 0.1)], "ashlar", wall.n, tone=tone)
        if b.lod < 2:
            mid = p((a + c) / 2, rad + 0.1, 0.06) - p(0, 0, 0.06)
            toward(b, [p(a, rad + 0.24, 0.1), p(c, rad + 0.24, 0.1), p(c, rad + 0.24, 0), p(a, rad + 0.24, 0)], "ashlar", mid,
                   tone=tone)
            toward(b, [p(a, rad, 0.13), p(c, rad, 0.13), p(c, rad, 0.012), p(a, rad, 0.012)], "ashlar", -mid, tone=tone,
                   grime=0.7)
    spire(b)
    # --- south porch -----------------------------------------------------------------------
    PH = 2.55
    px0, px1, z1 = -4.15, -0.85, 6.1
    front = b.wall((px0, z1), (px1, z1))
    hole = lancet(b, front, 1.65, -0.02, 1.9, 1.75, depth=0.34, back=False, surround=True)
    rise = 1.65 * math.tan(math.radians(48))
    clips = [(-rise / 1.65, 1, PH + 0.05), (rise / 1.65, 1, PH + 0.05 + rise / 1.65 * 3.3)]
    front.panel(-0.6, PH + rise, "lime", [hole], clips=clips, tone=0.55)
    if b.lod == 2:
        flat(b, front, [(0.7, 0), (2.6, 0), (2.6, 1.75), (1.65, 3.3), (0.7, 1.75)], "iron", 0.09, grime=0.3, tone=0.2)
    front.plinth(0.55, out=0.08, u0=-0.08, u1=3.38, openings=[hole], stones=False)
    if b.lod == 0:  # the inside of the front wall
        curve = arc(1.65, 1.75, 1.9, 4)
        inside = [[(0.34, 0), (0.7, 0), (0.7, 1.75), (0.34, 1.75)], [(2.6, 0), (2.96, 0), (2.96, 1.75), (2.6, 1.75)]]
        upper = [(0.34, 1.75)] + curve + [(2.96, 1.75)]
        lid = [(u_, PH + 0.05 + rise - abs(u_ - 1.65) * rise / 1.65) for u_, _ in upper]
        inside += [[upper[i], upper[i + 1], lid[i + 1], lid[i]] for i in range(len(upper) - 1)]
        for part in inside:
            toward(b, [front.pt(u_, y_, -0.34) for u_, y_ in part], "lime", -front.n, grime=0.55, tone=0.55)
    for x, sx in ((px0, -1), (px1, 1)):
        outer = b.wall((x, 4), (x, z1)) if sx < 0 else b.wall((x, z1), (x, 4))
        outer.panel(-0.6, PH, "lime", tone=0.55, eaves=PH)
        outer.plinth(0.55, out=0.08, u0=-0.08, u1=outer.L + 0.08, stones=False)
        quoins(b, x, z1, sx, 1, -0.6, PH, h=0.36)
        inner = x - sx * 0.34
        toward(b, [(inner, 0, 4), (inner, 0, z1), (inner, PH, z1), (inner, PH, 4)], "lime", (-sx, 0, 0), grime=0.6, tone=0.55)
        if b.lod == 0:  # stone bench
            lo, hi = sorted((inner, inner - sx * 0.3))
            b.box((lo, 0.0, 4.1), (hi, 0.46, 5.6), "ashlar", skip=("-y", "+x" if sx > 0 else "-x", "-z"), grime=0.7)
    b.box((px0 + 0.34, -0.6, 4.0), (px1 - 0.34, 0.16, 6.32), "ashlar", skip=("-y", "-z"), tone=0.4, grime=0.8)
    with b.at(-2.5, 0, 5.05, 90):
        porch = timber.gable_roof(b, 2.1, 3.3, PH, pitch=48, mat="shingle", ends=(True, False), over=0.3, verge=0.3,
                                  moss=0.35, sag=0.02, under=-1, tone=0.42)
    if b.lod < 2:
        iron_cross(b, (-2.5, PH + porch.rise + 0.2, z1 + 0.3), 0.5)
    # --- collision -------------------------------------------------------------------------
    b.col_box(-12, -6, -0.6, 17, -3, 3)
    b.col_box(-6, 9, -0.6, 6.5, -4, 4)
    b.col_box(9, 11.2, -0.6, 5, -2.6, 2.6)
    b.col_box(px0, px0 + 0.4, -0.6, 2.5, 4, z1)
    b.col_box(px1 - 0.4, px1, -0.6, 2.5, 4, z1)
    b.col_box(px0 + 0.4, px1 - 0.4, -0.6, 0.16, 4, 6.3)


# smithy -------------------------------------------------------------------------------------
def glowing(b, c, r, spot=AMBER, glow=1.0):
    """A small ember: an octahedron. The game draws whatever glows and is not painted as red hot."""
    c = Vector(c)
    px = [c + Vector((r, 0, 0)), c + Vector((0, 0, -r)), c + Vector((-r, 0, 0)), c + Vector((0, 0, r))]
    u, v = spot
    e = 0.0015
    for i in range(4):
        for apex, order in ((c + Vector((0, r * 0.7, 0)), 1), (c - Vector((0, r * 0.4, 0)), -1)):
            tri = [px[i], px[(i + 1) % 4], apex][::order]
            b.face(tri, "straw", glow=glow, tone=0.5)


def arch_strip(b, c, r, thick, a0, a1, n, mat="iron", tone=0.4):
    """A flat bent bar in an upright plane facing +Z: horseshoes, hooks."""
    c = Vector(c)
    for i in range(n):
        t0, t1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        p = lambda t, rr: c + Vector((math.cos(t) * rr, math.sin(t) * rr, 0))
        toward(b, [p(t0, r), p(t1, r), p(t1, r + thick), p(t0, r + thick)], mat, (0, 0, 1), tone=tone)


def rod(b, p, q, r, mat="iron", sides=4, **kw):
    b.cyl(p, q, r, sides=sides, mat=mat, **kw)


def taper(b, lo, hi, mat, y0, y1, caps=False, **kw):
    """A four sided funnel between two rectangles (x0, x1, z0, z1) at heights y0 and y1."""
    def rect(q, y):
        x0, x1, z0, z1 = q
        return [Vector((x0, y, z1)), Vector((x1, y, z1)), Vector((x1, y, z0)), Vector((x0, y, z0))]

    a, c = rect(lo, y0), rect(hi, y1)
    centre = sum(a + c, Vector()) / 8
    off = b.off()
    for i in range(4):
        j = (i + 1) % 4
        quad = [a[i], a[j], c[j], c[i]]
        toward(b, quad, mat, sum(quad, Vector()) / 4 - centre, uvoff=off, **kw)
    if caps:
        toward(b, c, mat, (0, 1, 0), uvoff=off, **kw)


def turned(b, c, profile, sides, mat, **kw):
    """Stacked cylinders from (radius, height) pairs: jars, stumps, hubs."""
    c = Vector(c)
    for (r0, y0), (r1, y1) in zip(profile, profile[1:]):
        b.cyl(c + Vector((0, y0, 0)), c + Vector((0, y1, 0)), max(r0, 0.004), max(r1, 0.004), sides=sides, mat=mat,
              caps=(False, False), side=(1, 0, 0), **kw)


# the forge and what stands in it: helpers -------------------------------------------------------
# Shapes are built from rings and boxes, so that edges catch the light. The fire pit is left empty: the game
# puts the coals, flames and sparks in it (world/fire.gd, at FORGE in build.py).
PIT = (-2.55, 0.86, -0.35)  # middle of the bed of ash
PIT_RX, PIT_RZ = 0.375, 0.25
HANDLE = (-3.13, 1.25, 0.47)  # middle of the grip of the bellows handle
AXLE = (2.95, 0.72, 2.60)  # where the kit `grindwheel` goes; its axle runs along Z
ANVIL = (-0.25, 1.35)


def face_to(b, pts, mat, way, **kw):
    """Like `toward`, but judged by the whole outline, which may be hollow or uneven."""
    pts = [Vector(p) for p in pts]
    n = Vector()
    for a, c in zip(pts, pts[1:] + pts[:1]):
        n += a.cross(c)
    if n.dot(Vector(way)) < 0:
        pts.reverse()
        if kw.get("uv"):
            kw["uv"] = kw["uv"][::-1]
    b.face(pts, mat, **kw)


def spin(rx=0.0, ry=0.0, rz=0.0):
    return (Matrix.Rotation(ry, 3, "Y") @ Matrix.Rotation(rz, 3, "Z") @ Matrix.Rotation(rx, 3, "X"))


def loft(b, rings, mat, smooth=True, caps=(True, True), tone=0.5, grime=1.0, per=None, inward=False, closed=True,
         uvat=None, way=None):
    """Skin rings of points (all the same count). `grime` may be a number or a function of the point."""
    rings = [[Vector(p) for p in r] for r in rings]
    n = len(rings[0])
    per = per or timber.TILE.get(mat, 1.0)
    dirt = grime if callable(grime) else (lambda p: grime)
    mids = [sum(r, Vector()) / n for r in rings]
    last = n if closed else n - 1
    # which way round: judged over the whole skin
    score = 0.0
    for i in range(len(rings) - 1):
        for k in range(last):
            q = [rings[i][k], rings[i][(k + 1) % n], rings[i + 1][(k + 1) % n], rings[i + 1][k]]
            nrm = (q[2] - q[0]).cross(q[3] - q[1])
            score += nrm.dot(Vector(way) if way is not None else sum(q, Vector()) / 4 - (mids[i] + mids[i + 1]) / 2)
    flip = (score < 0) != inward
    off = b.off()
    group = b.group() if smooth else None
    v = [0.0] * len(rings)
    for i in range(1, len(rings)):
        v[i] = v[i - 1] + max((rings[i][k] - rings[i - 1][k]).length for k in range(n))
    big = max(rings, key=lambda r: sum((r[k] - r[k - 1]).length for k in range(n)))
    u = [0.0]
    for k in range(n):
        u.append(u[-1] + (big[(k + 1) % n] - big[k]).length)
    for i in range(len(rings) - 1):
        for k in range(last):
            j = (k + 1) % n
            q = [rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k]]
            uv = [(u[k], v[i]), (u[k + 1], v[i]), (u[k + 1], v[i + 1]), (u[k], v[i + 1])]
            uv = [(a / per + off[0], c / per + off[1]) for a, c in uv]
            if uvat:
                uv = [(uvat[0] + a * 0.02, uvat[1] + c * 0.02) for a, c in uv]
            if flip:
                q, uv = q[::-1], uv[::-1]
            b.face(q, mat, uv=uv, tone=tone[i % len(tone)] if isinstance(tone, list) else tone, grime=[dirt(p) for p in q], group=group)
    if closed:
        for end, i, other in ((caps[0], 0, 1), (caps[1], len(rings) - 1, len(rings) - 2)):
            if not end or max((p - mids[i]).length for p in rings[i]) < 0.002:
                continue
            q = list(rings[i])
            way = mids[i] - mids[other]
            nrm = Vector()
            for a, c in zip(q, q[1:] + q[:1]):
                nrm += (a - mids[i]).cross(c - mids[i])
            if (nrm.dot(way) < 0) != inward:
                q.reverse()
            b.face(q, mat, tone=min(tone + 0.06, 1), grime=[dirt(p) for p in q], uvoff=off)


def tube(b, path, radii, sides, mat="iron", squash=1.0, roll=0.0, **kw):
    """A round (or with four sides, square) bar along a line of points."""
    pts = [Vector(p) for p in path]
    radii = radii if isinstance(radii, (list, tuple)) else [radii] * len(pts)
    normal = None
    rings = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if normal is None:
            normal = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
        normal = (normal - t * normal.dot(t)).normalized()
        other = t.cross(normal)
        rings.append([p + normal * math.cos(math.tau * k / sides + roll) * radii[i] + other * math.sin(math.tau * k / sides + roll) * radii[i] * squash
                      for k in range(sides)])
    kw.setdefault("smooth", sides > 4)
    loft(b, rings, mat, **kw)


def lathe(b, c, profile, sides, mat, axis=(0, 1, 0), wobble=0.0, **kw):
    """Turned things: profile is [(radius, along the axis)]."""
    c, axis = Vector(c), Vector(axis).normalized()
    e1 = Vector((1, 0, 0)) if abs(axis.x) < 0.9 else Vector((0, 0, 1))
    e1 = (e1 - axis * axis.dot(e1)).normalized()
    e2 = axis.cross(e1)
    lumps = [1 + b.rng.uniform(-wobble, wobble) for _ in range(sides)]
    rings = [[c + axis * h + (e1 * math.cos(math.tau * k / sides) + e2 * math.sin(math.tau * k / sides)) * max(r, 0.001) * lumps[k]
              for k in range(sides)] for r, h in profile]
    loft(b, rings, mat, **kw)


def block(b, c, size, mat, rot=None, bevel=0.008, tone=None, grime=1.0, jitter=0.0, uvat=None, skip=()):
    """A box with its edges taken off, standing any way. grime may be a function of the point."""
    c = Vector(c)
    rot = rot or Matrix.Identity(3)
    h = [s / 2 for s in size]
    tone = b.tone(0.12) if tone is None else tone
    dirt = grime if callable(grime) else (lambda p: grime)
    bv = 0.0 if b.lod else min(bevel, min(h) * 0.7)
    jit = {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                jit[(sx, sy, sz)] = Vector([b.rng.uniform(-jitter, jitter) for _ in range(3)])

    def corner(s, axis):  # the corner s, on the face that looks along `axis`
        p = [s[i] * (h[i] - (0 if i == axis else bv)) for i in range(3)]
        return c + rot @ (Vector(p) + jit[s])

    off = b.off()
    faces = []
    for axis in range(3):
        a1, a2 = (axis + 1) % 3, (axis + 2) % 3
        for side in (-1, 1):
            name = ("-" if side < 0 else "+") + "xyz"[axis]
            if name in skip:
                continue
            q = []
            for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                s = [0, 0, 0]
                s[axis], s[a1], s[a2] = side, u, v
                q.append(corner(tuple(s), axis))
            d = [0, 0, 0]
            d[axis] = side
            faces.append((q, d))
    if bv > 0:
        for axis in range(3):  # edge strips run along `axis`
            a1, a2 = (axis + 1) % 3, (axis + 2) % 3
            for u in (-1, 1):
                for v in (-1, 1):
                    s0, s1 = [0, 0, 0], [0, 0, 0]
                    s0[axis], s1[axis] = -1, 1
                    s0[a1] = s1[a1] = u
                    s0[a2] = s1[a2] = v
                    q = [corner(tuple(s0), a1), corner(tuple(s1), a1), corner(tuple(s1), a2), corner(tuple(s0), a2)]
                    d = [0, 0, 0]
                    d[a1], d[a2] = u, v
                    faces.append((q, d))
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    faces.append(([corner((sx, sy, sz), i) for i in range(3)], (sx, sy, sz)))
    for q, d in faces:
        way = rot @ Vector(d)
        if (q[1] - q[0]).cross(q[2] - q[0]).dot(way) < 0:
            q = q[::-1]
        uv = None
        if uvat:
            uv = [(uvat[0] + 0.012 * (i % 2), uvat[1] + 0.012 * (i // 2)) for i in range(len(q))]
        face_to(b, q, mat, way, tone=tone, grime=[dirt(p) for p in q], uvoff=off, **({"uv": uv} if uv else {}))


def bar(b, p, q, w, t, mat="iron", bevel=0.003, up=(0, 1, 0), **kw):
    """A flat or square bar from p to q, w wide and t thick (towards `up`)."""
    p, q = Vector(p), Vector(q)
    x = q - p
    length = x.length
    x.normalize()
    u = Vector(up)
    if abs(x.dot(u.normalized())) > 0.97:
        u = Vector((0, 0, 1)) if abs(x.z) < 0.9 else Vector((1, 0, 0))
    y = (u - x * u.dot(x)).normalized()
    z = x.cross(y)
    rot = Matrix((x, y, z)).transposed()
    block(b, (p + q) / 2, (length, t, w), mat, rot=rot, bevel=bevel, **kw)


def steel(b, pts, way, tone=0.4, grime=0.5):
    """Metal worn bright: a patch of the palest stone, so small that it has no pattern. tone and grime may be
    functions of the point."""
    u, v = 0.43, 0.61
    uv = [(u + 0.0015 * math.cos(math.tau * i / len(pts)), v + 0.0015 * math.sin(math.tau * i / len(pts))) for i in range(len(pts))]
    pts = [Vector(p) for p in pts]
    if (pts[1] - pts[0]).cross(pts[2] - pts[0]).dot(Vector(way)) < 0:
        pts, uv = pts[::-1], uv[::-1]
    b.face(pts, "ashlar", uv=uv, tone=[tone(p) for p in pts] if callable(tone) else tone,
           grime=[grime(p) for p in pts] if callable(grime) else grime)


def slab_(b, outline, thick, mat, origin, U, W, tone=None, grime=1.0, per=None, edge=None):
    """A flat shape cut out of board or plate: outline in (u, w), thickness across."""
    origin, U, W = Vector(origin), Vector(U).normalized(), Vector(W).normalized()
    N = U.cross(W).normalized()
    tone = b.tone(0.1) if tone is None else tone
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(outline, outline[1:] + outline[:1]))
    if area < 0:
        outline = outline[::-1]
    front = [origin + U * u + W * w + N * thick / 2 for u, w in outline]
    back = [p - N * thick for p in front]
    off = b.off()
    b.face(front, mat, tone=tone, grime=grime, uvoff=off)
    b.face(back[::-1], mat, tone=tone - 0.06, grime=grime, uvoff=off)
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        q = [front[i], back[i], back[j], front[j]]
        b.face(q, edge or mat, tone=tone - 0.04, grime=grime, uvoff=off)


def chip(b, c, r, mat="coal", tone=None, grime=1.0, flat=1.0):
    """A broken lump: a box knocked out of shape."""
    tone = b.tone(0.2, 0.42) if tone is None else tone
    rot = spin(b.rng.uniform(-0.7, 0.7), b.rng.uniform(0, math.tau), b.rng.uniform(-0.7, 0.7))
    s = (2 * r * b.rng.uniform(0.9, 1.5), 1.6 * r * b.rng.uniform(0.6, 1.0) * flat, 1.7 * r * b.rng.uniform(0.6, 1.0))
    block(b, c, s, mat, rot=rot, bevel=0, tone=tone, jitter=r * 0.42, grime=grime)


def crumb(b, c, r, mat="coal", tone=None, grime=1.0):
    """A very small piece: four faces."""
    c = Vector(c)
    a0 = b.rng.uniform(0, math.tau)
    base = [c + Vector((math.cos(a0 + k * 2.094), 0, math.sin(a0 + k * 2.094))) * r * b.rng.uniform(0.7, 1.4) for k in range(3)]
    top = c + Vector((b.rng.uniform(-0.3, 0.3) * r, r * b.rng.uniform(0.5, 1.0), b.rng.uniform(-0.3, 0.3) * r))
    tone = b.tone(0.2, 0.4) if tone is None else tone
    off = b.off()
    for i in range(3):
        face_to(b, [base[i], base[(i + 1) % 3], top], mat, (base[i] + base[(i + 1) % 3]) / 2 - c + Vector((0, r, 0)), tone=tone, grime=grime, uvoff=off)


def mound(b, c, rx, rz, h, mat, n=10, tone=0.4, grime=1.0, rough=0.3):
    """A low heap: rings from the rim to the top."""
    c = Vector(c)
    if b.lod:
        n = 6
    rings = []
    steps = 4 if b.lod == 0 else 2
    jag = [1 + b.rng.uniform(-0.22, 0.22) for _ in range(n)]
    for i in range(steps):
        f = i / steps
        rings.append([c + Vector((math.cos(math.tau * k / n) * rx * (1 - f) * jag[k], h * math.sin(f * math.pi / 2) * (1 + b.rng.uniform(-rough, rough) * (i > 0)),
                                  math.sin(math.tau * k / n) * rz * (1 - f) * jag[k])) for k in range(n)])
    rings.append([c + Vector((math.cos(math.tau * k / n) * 0.01, h, math.sin(math.tau * k / n) * 0.01)) for k in range(n)])
    loft(b, rings, mat, smooth=False, caps=(False, True), tone=tone, grime=grime)


def nail(b, p, d, length=0.06, tone=0.6):
    p, d = Vector(p), Vector(d).normalized()
    s = d.orthogonal().normalized()
    t = d.cross(s)
    r = length * 0.085
    head = [p + s * r, p + t * r, p - s * r, p - t * r]
    tip = p + d * length
    face_to(b, head, "iron", -d, tone=tone + 0.1)
    for a, c in ((s, t), (t, -s), (-s, -t), (-t, s)):
        face_to(b, [p + a * r, p + c * r, tip], "iron", a + c, tone=tone)


def shoe(b, c, U, W, r=0.062, tone=0.6, grime=1.0):
    """A horseshoe lying in the plane of U and W, its toe towards +W."""
    c, U, W = Vector(c), Vector(U).normalized(), Vector(W).normalized()
    N = U.cross(W).normalized()
    n = 9 if b.lod == 0 else 5
    rings = []
    for i in range(n + 1):
        a = -0.75 + (math.pi + 1.5) * i / n
        end = i in (0, n)
        inner, outer = r * (0.74 if end else 0.66), r * (0.98 if end else 1.05)
        d = U * math.cos(a) + W * math.sin(a) * 1.08
        rings.append([c + d * inner - N * 0.005, c + d * outer - N * 0.005, c + d * outer + N * 0.005, c + d * inner + N * 0.005])
    loft(b, rings, "iron", smooth=False, tone=tone, grime=grime)


def link(b, c, long_way, side, size=0.035, wire=0.006, tone=0.55):
    c, a, s = Vector(c), Vector(long_way).normalized(), Vector(side).normalized()
    s = (s - a * s.dot(a)).normalized()
    pts = []
    for i in range(7):
        t = math.tau * (i % 6) / 6
        pts.append(c + a * math.cos(t) * size + s * math.sin(t) * size * 0.6)
    n = a.cross(s)
    rings = [[p + (p - c).normalized() * wire, p + n * wire, p - (p - c).normalized() * wire, p - n * wire] for p in pts]
    loft(b, rings, "iron", smooth=False, caps=(False, False), tone=tone)


def chain(b, path, size=0.032, wire=0.006, tone=0.55):
    """Links along a line, each turned a quarter from the last."""
    pts = [Vector(p) for p in path]
    if b.lod:
        tube(b, pts[:: max(1, len(pts) // 5)] + ([pts[-1]] if len(pts) > 5 else []), wire * 1.4, 3, tone=tone, caps=(False, False))
        return
    step = size * 1.45
    acc, turn = 0.0, 0
    for p, q in zip(pts, pts[1:]):
        d = q - p
        length = d.length
        d.normalize()
        while acc < length:
            side = d.orthogonal().normalized()
            if turn % 2:
                side = d.cross(side)
            side = Matrix.Rotation(b.rng.uniform(-0.25, 0.25), 3, d) @ side
            link(b, p + d * acc, d, side, size, wire, tone)
            turn += 1
            acc += step
        acc -= length


# things the smith uses ---------------------------------------------------------------------------
def tongs(b, top, down, side, length=0.55, jaw="flat", tone=0.62):
    """A pair of tongs: `top` is the end of the reins, `down` the way to the jaws, `side` the way they open."""
    top, d, s = Vector(top), Vector(down).normalized(), Vector(side).normalized()
    s = (s - d * s.dot(d)).normalized()
    n = d.cross(s)
    spread = b.rng.uniform(0.025, 0.045)
    rivet = top + d * length * 0.74
    for k in (-1, 1):
        o = n * 0.007 * k
        if b.lod:
            tube(b, [top + s * k * spread, rivet + o, top + d * length - s * k * 0.015], 0.008, 3, tone=tone, caps=(False, False))
            continue
        tube(b, [top + s * k * spread * 0.8 + d * 0.01, top + d * length * 0.25 + s * k * spread, top + d * length * 0.6 + s * k * 0.012 + o, rivet + o],
             [0.0055, 0.0065, 0.0085, 0.011], 5, tone=tone)
        a = rivet + o
        if jaw == "round":  # curved jaws for round stock
            pts = [a, a + d * 0.045 - s * k * 0.035, a + d * 0.095 - s * k * 0.040, a + d * 0.135 - s * k * 0.006]
        elif jaw == "pick":  # long thin curved pick-up jaws
            pts = [a, a + d * 0.06 - s * k * 0.020, a + d * 0.12 - s * k * 0.048, a + d * 0.16 - s * k * 0.010]
        elif jaw == "box":
            pts = [a, a + d * 0.035 - s * k * 0.030, a + d * 0.075 - s * k * 0.022, a + d * 0.14 - s * k * 0.022]
        else:
            pts = [a, a + d * 0.040 - s * k * 0.024, a + d * 0.075 - s * k * 0.008, a + d * 0.15 - s * k * 0.006]
        tube(b, pts, [0.011, 0.009, 0.008, 0.006], 4, tone=tone - 0.04, squash=1.4 if jaw != "pick" else 1.0, roll=math.pi / 4)
    if b.lod == 0:
        tube(b, [rivet - n * 0.022, rivet + n * 0.022], 0.009, 6, tone=tone + 0.2, smooth=False)


def hammer(b, end, d, face_way, length=0.34, head=1.0, kind="cross", tone=0.55):
    """`end` is the end of the handle, `d` the way to the head, face_way the way its face looks."""
    end, d, f = Vector(end), Vector(d).normalized(), Vector(face_way).normalized()
    f = (f - d * f.dot(d)).normalized()
    at = end + d * length
    r = 0.014 * head ** 0.5
    if b.lod:
        tube(b, [end, at], r, 4, "plank", tone=0.6)
    else:
        tube(b, [end, end + d * 0.02, end + d * length * 0.35, at - d * 0.04, at + d * 0.028 * head],
             [r * 0.9, r * 1.15, r * 0.8, r, r * 0.85], 7, "plank", tone=b.tone(0.1, 0.62), grime=0.75)
    rot = Matrix((f, d, f.cross(d))).transposed()
    w, h = 0.11 * head, 0.045 * head
    if kind == "sledge":
        block(b, at, (0.15 * head, 0.062 * head, 0.062 * head), "iron", rot=rot, bevel=0.012, tone=tone)
    else:
        block(b, at - f * 0.012 * head, (w * 0.72, h, h), "iron", rot=rot, bevel=0.007, tone=tone)
        # the pein narrows to a rounded edge
        back = at - f * (0.012 * head + w * 0.36)
        tip = back - f * w * 0.34
        y, z = d, f.cross(d)
        base = [back + y * h * 0.5 + z * h * 0.5, back - y * h * 0.5 + z * h * 0.5, back - y * h * 0.5 - z * h * 0.5, back + y * h * 0.5 - z * h * 0.5]
        front = [tip + y * h * 0.46 + z * 0.006, tip - y * h * 0.46 + z * 0.006, tip - y * h * 0.46 - z * 0.006, tip + y * h * 0.46 - z * 0.006]
        loft(b, [base, front], "iron", smooth=False, caps=(False, True), tone=tone)
    if b.lod == 0:  # the worn striking face
        a = at + f * ((0.15 * head / 2 if kind == "sledge" else w * 0.36 - 0.012 * head) + 0.0006)
        y, z = d * h * 0.36, f.cross(d) * h * 0.36
        steel(b, [a + y + z, a - y + z, a - y - z, a + y - z], f, tone=0.3, grime=0.35)


def file_(b, a, c, w=0.022, tone=0.5):
    """A file with its wooden handle, lying from a (handle end) to c (point)."""
    a, c = Vector(a), Vector(c)
    m = a.lerp(c, 0.34)
    tube(b, [a, a.lerp(m, 0.5), m], [0.009, 0.015, 0.011], 6, "plank", tone=0.7)
    tube(b, [m, m.lerp(c, 0.5), c], [w * 0.5, w * 0.48, w * 0.12], 4, "iron", squash=0.38, tone=tone, roll=math.pi / 4, smooth=False)


def sickle(b, at, r=0.17, turn=0.0, plane=((1, 0, 0), (0, 1, 0))):
    """Hung by the blade: `at` is the top of the curve."""
    U, W = Vector(plane[0]), Vector(plane[1])
    c = Vector(at) - W * r
    N = U.cross(W)
    n = 14 if b.lod == 0 else 6
    pts = []
    for i in range(n + 1):
        a = turn - 0.5 + 4.1 * i / n
        pts.append((c + (U * math.cos(a) + W * math.sin(a)) * r, U * math.cos(a) + W * math.sin(a), i / n))
    rings = []
    for p, out, f in pts:
        wide = 0.034 * (1 - f) + 0.004
        rings.append([p + out * 0.002, p - out * wide * 0.35 + N * 0.003, p - out * wide, p - out * wide * 0.35 - N * 0.003])
    loft(b, rings, "iron", smooth=False, tone=b.tone(0.08, 0.6))
    p, out, _ = pts[0]
    tang = (pts[0][0] - pts[1][0]).normalized()
    tube(b, [p - out * 0.018, p - out * 0.018 + tang * 0.05], 0.007, 5)
    tube(b, [p - out * 0.018 + tang * 0.045, p - out * 0.018 + tang * 0.17], [0.017, 0.02], 7, "plank", tone=0.6)


def scythe(b, a, U, W, length=0.75):
    """A scythe blade on its side, tang at `a`, point towards +U."""
    a, U, W = Vector(a), Vector(U).normalized(), Vector(W).normalized()
    N = U.cross(W).normalized()
    n = 12 if b.lod == 0 else 4
    rings = []
    for i in range(n + 1):
        f = i / n
        p = a + U * f * length + W * (-0.17 * f * f)
        wide = 0.075 * (1 - f ** 2.2) + 0.004
        rings.append([p + W * 0.012, p + N * 0.006, p - W * wide * 0.5 + N * 0.003, p - W * wide, p - W * wide * 0.5 - N * 0.002, p - N * 0.002])
    loft(b, rings, "iron", smooth=False, tone=b.tone(0.08, 0.62))
    tube(b, [a, a - U * 0.05 + W * 0.02, a - U * 0.09 + W * 0.1], 0.009, 4)
    if b.lod == 0:  # the whetted edge
        for i in range(n):
            f, g = i / n, (i + 1) / n
            q = []
            for t, k in ((f, 0), (g, 0), (g, 1), (f, 1)):
                p = a + U * t * length + W * (-0.17 * t * t)
                wide = 0.075 * (1 - t ** 2.2) + 0.004
                q.append(p - W * (wide - 0.012 * k) + N * (0.0045 + 0.002 * k))
            steel(b, q, N, tone=0.35, grime=0.45)


def strap_hinge(b, a, U, W, length=0.45, tone=0.55):
    """A forged strap with an eye at one end and a leaf at the other, lying in the plane of U and W."""
    a, U, W = Vector(a), Vector(U).normalized(), Vector(W).normalized()
    N = U.cross(W).normalized()
    out = [(0, -0.026), (length * 0.6, -0.018), (length * 0.82, -0.008), (length * 0.88, -0.03), (length, 0),
           (length * 0.88, 0.03), (length * 0.82, 0.008), (length * 0.6, 0.018), (0, 0.026)]
    slab_(b, out, 0.007, "iron", a, U, W, tone=tone)
    tube(b, [a - W * 0.028, a + W * 0.028], 0.014, 7, tone=tone, smooth=False)
    if b.lod == 0:
        for u in (0.09, 0.26, 0.45):
            c = a + U * length * u + N * 0.0042
            face_to(b, [c + U * 0.006, c + W * 0.006, c - U * 0.006, c - W * 0.006], "iron", N, tone=0.05, grime=0.2)


def bucket(b, c, r=0.15, h=0.26, fill=None, tone=0.45, handle=0.0):
    """A coopered pail with two hoops; fill "nails", "water" or nothing."""
    c = Vector(c)
    n = 14 if b.lod == 0 else 7
    staves(b, c, [(r * 0.86, 0), (r * 0.96, h * 0.5), (r, h)], n, tone)
    if b.lod:
        return
    for y in (h * 0.14, h * 0.78):
        k = r * (0.90 + 0.1 * y / h)
        lathe(b, c, [(k + 0.001, y - 0.014), (k + 0.006, y), (k + 0.001, y + 0.014)], n, "iron", smooth=False, caps=(False, False), tone=0.45)
    d = Vector((math.cos(handle), 0, math.sin(handle)))
    pts = [c + d * r * math.cos(t) + Vector((0, h - 0.01, 0)) + d.cross(Vector((0, 1, 0))) * math.sin(t) * r * 0.9 + Vector((0, math.sin(t) * 0.035, 0))
           for t in [math.pi * i / 8 for i in range(9)]]
    tube(b, pts, 0.005, 4, tone=0.5, caps=(False, False))
    if fill == "water":
        water(b, c + Vector((0, h - 0.05, 0)), r * 0.9)
    elif fill == "nails":
        mound(b, c + Vector((0, h - 0.08, 0)), r * 0.88, r * 0.88, 0.035, "iron", n=9, tone=0.25)
        for _ in range(55):
            a, q = b.rng.uniform(0, math.tau), math.sqrt(b.rng.random()) * r * 0.8
            d = Vector((b.rng.uniform(-1, 1), b.rng.uniform(-0.3, 0.6), b.rng.uniform(-1, 1)))
            p = c + Vector((math.cos(a) * q, h - 0.038 + b.rng.random() * 0.02, math.sin(a) * q))
            nail(b, p, d, b.rng.uniform(0.05, 0.085), tone=b.tone(0.15, 0.6))


def staves(b, c, profile, n, tone, t=0.018, mat="boards"):
    """An open round vessel of staves: outside, rim, inside and floor."""
    c = Vector(c)

    def at(r, y, a):
        return c + Vector((math.cos(a) * r, y, math.sin(a) * r))

    for k in range(n):
        a0, a1 = math.tau * k / n, math.tau * (k + 1) / n
        am = (a0 + a1) / 2
        out = Vector((math.cos(am), 0, math.sin(am)))
        tn = tone + b.rng.uniform(-0.14, 0.14)
        u = int(b.rng.random() * 9) / 9 + 0.008
        for (r0, y0), (r1, y1) in zip(profile, profile[1:]):
            q = [at(r0, y0, a0), at(r0, y0, a1), at(r1, y1, a1), at(r1, y1, a0)]
            face_to(b, q, mat, out, tone=tn)
        r, y = profile[-1]
        if b.lod == 0:
            top = y
            face_to(b, [at(r, top, a0), at(r, top, a1), at(r - t, top, a1), at(r - t, top, a0)], mat, (0, 1, 0), tone=tn + 0.1)
        (r0, y0) = profile[0]
        face_to(b, [at(r0 - t, y0 + 0.03, a0), at(r0 - t, y0 + 0.03, a1), at(r - t, y, a1), at(r - t, y, a0)], mat, -out, tone=tn - 0.2, grime=0.5)
    r0, y0 = profile[0]
    face_to(b, [at(r0 - t, y0 + 0.03, math.tau * k / n) for k in range(n)], mat, (0, 1, 0), tone=tone - 0.2, grime=0.45)


def water(b, c, r, n=14):
    """Still dark water."""
    c = Vector(c)
    pts = [c + Vector((math.cos(math.tau * k / n) * r, 0, math.sin(math.tau * k / n) * r)) for k in range(n)]
    pool(b, pts)


def pool(b, pts):
    uv = [(0.0415 + 0.004 * math.cos(math.tau * i / len(pts)), 0.907 + 0.004 * math.sin(math.tau * i / len(pts))) for i in range(len(pts))]
    pts = [Vector(p) for p in pts]
    if (pts[1] - pts[0]).cross(pts[2] - pts[0]).y < 0:
        pts.reverse()
    b.face(pts, "painted", uv=uv, tone=0.3, grime=0.6)


def bag(b, c, r, h, lean=0.0, turn=0.0, tone=0.5, mat="linen", grime=0.75):
    """A tied sack standing and sagging."""
    c = Vector(c)
    n = 14 if b.lod == 0 else 7
    rot = spin(0, turn, lean)
    shape = [(0.75, 0.0), (1.05, 0.08), (1.12, 0.22), (1.0, 0.45), (0.82, 0.68), (0.55, 0.82), (0.2, 0.90), (0.16, 0.93), (0.30, 1.0), (0.36, 1.05)]
    fold = [b.rng.uniform(0.84, 1.14) for _ in range(n)]
    rings = []
    for i, (w, y) in enumerate(shape):
        ring_ = []
        for k in range(n):
            a = math.tau * k / n
            f = 1 + (fold[k] - 1) * (0.6 + y) + b.rng.uniform(-0.09, 0.09)
            p = Vector((math.cos(a) * r * w * f, y * h + (b.rng.uniform(-0.02, 0.02) if i > 0 else 0), math.sin(a) * r * 0.82 * w * f))
            ring_.append(c + rot @ p)
        rings.append(ring_)
    loft(b, rings, mat, smooth=True, caps=(False, True), tone=tone, grime=lambda p: grime * (0.4 + 0.35 * smooth_(0, 0.3, p.y) + 0.55 * max(0.0, noise.noise(p * 9) + 0.1)))
    if b.lod == 0:
        k = 0.2 * r
        lathe(b, c + rot @ Vector((0, h * 0.915, 0)), [(k, -0.012), (k + 0.012, 0), (k, 0.012)], 10, "straw", axis=rot @ Vector((0, 1, 0)), caps=(False, False), tone=0.4)


def smooth_(a, c, x):
    t = min(max((x - a) / (c - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


# the forge ---------------------------------------------------------------------------------------
def masonry(b, p0, p1, out, y0, y1, depth=0.09):
    """A face of rubble laid stone by stone from p0 to p1 (x, z), courses of uneven height."""
    p0, p1, out = Vector((p0[0], 0, p0[1])), Vector((p1[0], 0, p1[1])), Vector(out)
    along = p1 - p0
    length = along.length
    along.normalize()
    rot = Matrix((along, Vector((0, 1, 0)), along.cross(Vector((0, 1, 0))))).transposed()
    y = y0
    while y < y1 - 0.05:
        h = min(b.rng.uniform(0.11, 0.2), y1 - y)
        if y1 - (y + h) < 0.09:
            h = y1 - y
        u = 0.0
        while u < length - 0.02:
            w = b.rng.uniform(0.15, 0.38)
            if length - (u + w) < 0.13:
                w = length - u
            proud = b.rng.uniform(-0.012, 0.022)
            c = p0 + along * (u + w / 2) + out * (proud - depth / 2) + Vector((0, y + h / 2, 0))
            block(b, c, (w - 0.016, h - 0.014, depth), "rubble", rot=rot, bevel=0.022, jitter=0.009,
                  tone=b.tone(0.2, 0.46), grime=lambda p: 0.82 - 0.3 * smooth_(0.55, 0.9, p.y) - 0.3 * (p.y < 0.12))
            u += w
        y += h


def rimdirt(p):
    """Burnt and greasy near the fire, worn clean a little along the front."""
    d = math.hypot((p.x - PIT[0]) / 0.62, (p.z - PIT[2]) / 0.5)
    return max(0.08, 0.88 - 0.8 * (1 - smooth_(0.45, 1.35, d)) + 0.12 * noise.noise(p * 9))


def hearth(b):
    x0, x1, z0, z1 = -3.09, -1.11, -0.99, 0.31
    cx, cy, cz = PIT
    if b.lod:
        b.box((x0, -0.2, z0), (x1, 0.82, z1), "rubble", skip=("-y", "+y"), grime=0.7, tone=0.4)
        for a0, a1, c0, c1 in ((x0, x1, cz + PIT_RZ, z1), (x0, x1, z0, cz - PIT_RZ), (x0, cx - PIT_RX, cz - PIT_RZ, cz + PIT_RZ),
                               (cx + PIT_RX, x1, cz - PIT_RZ, cz + PIT_RZ)):
            b.box((a0, 0.82, c0), (a1, 0.93, c1), "ashlar", skip=("-y",), tone=0.3, grime=0.55)
        if b.lod == 1:
            b.face([(cx - PIT_RX, cy, cz + PIT_RZ), (cx + PIT_RX, cy, cz + PIT_RZ), (cx + PIT_RX, cy, cz - PIT_RZ), (cx - PIT_RX, cy, cz - PIT_RZ)],
                   "lime", tone=0.2, grime=0.3)
        return
    # mortar behind, then the stones
    b.box((x0 + 0.05, -0.2, z0 + 0.02), (x1 - 0.05, 0.8, z1 - 0.05), "daub", skip=("-y",), grime=0.45, tone=0.25)
    masonry(b, (x0, z1), (x1, z1), (0, 0, 1), 0.0, 0.80)
    masonry(b, (x1, z1 - 0.08), (x1, z0), (1, 0, 0), 0.0, 0.80)
    masonry(b, (x0, z0), (x0, z1 - 0.08), (-1, 0, 0), 0.0, 0.80)
    # cut stone edging, its front arris worn into hollows
    def kerb(a, c, deep, out):
        a, c = Vector((a[0], 0, a[1])), Vector((c[0], 0, c[1]))
        along = c - a
        length = along.length
        along.normalize()
        o = Vector(out)
        u = 0.0
        while u < length - 0.02:
            w = b.rng.uniform(0.3, 0.55)
            if length - (u + w) < 0.22:
                w = length - u
            top = 0.915 + b.rng.uniform(-0.006, 0.006)
            n = max(2, int(w / 0.09))
            rings = []
            for i in range(n + 1):
                f = i / n
                p = a + along * (u + 0.004 + (w - 0.008) * f)
                wear = 0.022 * max(0.0, noise.noise(p * 5.3 + Vector((3, 1, 7)))) + b.rng.uniform(0, 0.004)
                if i in (0, n):
                    wear += 0.012
                sec = [(-deep, 0.80), (0.0, 0.80 + b.rng.uniform(0, 0.008)), (0.008 - wear * 0.4, 0.86), (-wear * 0.3, top - 0.03 - wear),
                       (-0.012 - wear, top - 0.006 - wear * 0.6), (-0.05, top), (-deep, top + 0.003)]
                rings.append([p + o * d + Vector((0, y, 0)) for d, y in sec])
            loft(b, rings, "ashlar", smooth=False, tone=b.tone(0.1, 0.36), grime=rimdirt)
            u += w

    kerb((x0, z1 + 0.012), (x1, z1 + 0.012), 0.2, (0, 0, 1))
    kerb((x1 + 0.012, z1 - 0.19), (x1 + 0.012, z0), 0.17, (1, 0, 0))
    kerb((x0 - 0.012, z0), (x0 - 0.012, z1 - 0.19), 0.15, (-1, 0, 0))
    # the floor of the hearth: baked clay, from a raised lip round the pit out to the kerb
    n = 40
    rings = [[], [], [], [], []]
    for k in range(n):
        a = math.tau * k / n
        ca, sa = math.cos(a), math.sin(a)
        for i, (s, y) in enumerate(((0.94, cy - 0.012), (1.0, cy + 0.038), (1.10, cy + 0.052), (1.22, 0.895))):
            j = b.rng.uniform(-0.016, 0.016) * (1 if i else 0.3)
            rings[i].append(Vector((cx + ca * (PIT_RX * s + j), y + (j if i > 1 else 0), cz + sa * (PIT_RZ * s + j))))
        t = min((x1 - 0.14 - cx if ca > 0 else cx - x0 - 0.12) / max(abs(ca), 1e-4), (z1 - 0.17 - cz if sa > 0 else cz - z0 - 0.01) / max(abs(sa), 1e-4))
        rings[4].append(Vector((cx + ca * t, 0.897, cz + sa * t)))
    loft(b, rings[:4], "rubble", smooth=False, caps=(False, False), tone=0.15, grime=lambda p: 0.2 + 0.35 * max(0.0, noise.noise(p * 14)), way=(0, 1, 0))
    loft(b, rings[3:], "coal", smooth=False, caps=(False, False), tone=0.55, grime=lambda p: 0.45 + rimdirt(p) * 0.5, way=(0, 1, 0))
    b.face([(cx + 0.45, 0.896, z1 - 0.17), (x1 - 0.14, 0.896, z1 - 0.17), (x1 - 0.14, 0.896, z0), (cx + 0.45, 0.896, z0)], "coal", tone=0.45, grime=0.6)
    # the bed of dead ash, lumpy and pale
    rings = []
    for s in (0.96, 0.72, 0.45, 0.2, 0.02):
        rings.append([Vector((cx + math.cos(math.tau * k / 24) * PIT_RX * s, cy - 0.004 + b.rng.uniform(-0.007, 0.006) - 0.008 * (s > 0.9),
                              cz + math.sin(math.tau * k / 24) * PIT_RZ * s)) for k in range(24)])
    loft(b, rings, "coal", smooth=False, caps=(False, True), tone=0.45, way=(0, 1, 0),
         grime=lambda p: 0.6 + 0.4 * max(0.0, noise.noise(p * 11)))
    for _ in range(60):
        a, q = b.rng.uniform(0, math.tau), math.sqrt(b.rng.random()) * 0.86
        crumb(b, (cx + math.cos(a) * PIT_RX * q, cy - 0.008, cz + math.sin(a) * PIT_RZ * q), b.rng.uniform(0.006, 0.014), "lime" if b.rng.random() < 0.35 else "coal", tone=b.tone(0.2, 0.3), grime=0.35)
    for _ in range(46):
        a, q = b.rng.uniform(0, math.tau), b.rng.uniform(1.02, 1.16)
        crumb(b, (cx + math.cos(a) * PIT_RX * q, cy + 0.04, cz + math.sin(a) * PIT_RZ * q), b.rng.uniform(0.012, 0.022), tone=b.tone(0.2, 0.3), grime=0.6)
    # clinker pushed out on the lip and the corners
    for _ in range(130):
        a = b.rng.uniform(0, math.tau)
        s = 1.12 + abs(b.rng.gauss(0, 0.35))
        p = Vector((cx + math.cos(a) * PIT_RX * s, 0.899, cz + math.sin(a) * PIT_RZ * s))
        if not (x0 + 0.05 < p.x < x1 - 0.05 and z0 + 0.03 < p.z < z1 - 0.2):
            continue
        if b.rng.random() < 0.35:
            chip(b, p + Vector((0, 0.012, 0)), b.rng.uniform(0.014, 0.032), tone=b.tone(0.25, 0.55), flat=0.8)
        else:
            crumb(b, p, b.rng.uniform(0.008, 0.02), "daub" if b.rng.random() < 0.25 else "coal", tone=b.tone(0.2, 0.35), grime=0.5)
    # fresh charcoal banked at the back and on the side shelf, ready to be raked in
    for c, rx, rz, h, count in (((-2.45, 0.895, -0.83), 0.34, 0.13, 0.07, 45), ((-1.55, 0.895, -0.70), 0.30, 0.24, 0.12, 110)):
        mound(b, c, rx, rz, h, "coal", n=12, tone=0.35)
        for _ in range(count):
            a, q = b.rng.uniform(0, math.tau), math.sqrt(b.rng.random())
            chip(b, (c[0] + math.cos(a) * rx * q, c[1] + h * (1 - q * q) + 0.008, c[2] + math.sin(a) * rz * q), b.rng.uniform(0.014, 0.03))
    for _ in range(90):
        crumb(b, (b.rng.uniform(-1.95, -1.2), 0.897, b.rng.uniform(-0.9, 0.08)), b.rng.uniform(0.005, 0.013))


def fire_tools(b):
    """Rake, slice, poker and two pairs of tongs laid ready on the right of the fire; the cast tuyere on its left."""
    cx, cy, cz = PIT
    # tuyere: a heavy cast iron block with a round mouth, the bellows' nozzle behind it
    block(b, (cx - PIT_RX - 0.075, 0.935, cz), (0.12, 0.13, 0.21), "iron", bevel=0.02, tone=0.3, grime=0.55)
    lathe(b, (cx - PIT_RX - 0.02, 0.93, cz), [(0.052, 0), (0.046, 0.05), (0.040, 0.075), (0.022, 0.075), (0.02, 0.01)], 12, "iron", axis=(1, 0, 0),
          caps=(False, False), tone=0.35, grime=0.5)
    pts = [(cx - PIT_RX - 0.02 + 0.012, 0.93 + 0.022 * math.sin(math.tau * k / 8), cz + 0.022 * math.cos(math.tau * k / 8)) for k in range(8)]
    face_to(b, pts, "iron", (1, 0, 0), tone=0.0, grime=0.05)
    # rake: a long rod with a turned-down blade
    y = 0.932
    tube(b, [(-1.16, y + 0.012, 0.19), (-1.55, y, 0.15), (-2.03, y, 0.13)], 0.009, 5, tone=0.6)
    tube(b, [(-1.16, y + 0.012, 0.19), (-1.09, y + 0.014, 0.21), (-1.06, y + 0.012, 0.175), (-1.10, y + 0.011, 0.15), (-1.135, y + 0.012, 0.17)], 0.008, 5)
    block(b, (-2.06, 0.945, 0.12), (0.035, 0.06, 0.13), "iron", rot=spin(0, 0.15, 0.3), bevel=0.006, tone=0.4)
    # slice: the flat shovel
    tube(b, [(-1.14, y, 0.06), (-1.75, y - 0.006, -0.02)], 0.0085, 4, tone=0.55)
    slab_(b, [(0, -0.035), (0.15, -0.06), (0.17, -0.052), (0.17, 0.052), (0.15, 0.06), (0, 0.035)], 0.007, "iron",
          (-1.73, 0.922, -0.018), (-1, 0, -0.13), (-0.13, 0, 1), tone=0.45)
    # poker
    tube(b, [(-1.17, y - 0.004, -0.09), (-1.95, y - 0.01, -0.14), (-2.0, y - 0.02, -0.18)], [0.008, 0.008, 0.004], 4, tone=0.5)
    tongs(b, (-1.17, 0.93, -0.22), (-1, -0.005, 0.04), (0, 0, 1), 0.62, "flat")
    tongs(b, (-1.18, 0.93, -0.33), (-1, -0.005, -0.1), (0, 0, 1), 0.52, "pick", tone=0.55)
    # a work piece half drawn out, cold, on the kerb
    bar(b, (-1.72, 0.928, 0.24), (-1.33, 0.928, 0.265), 0.022, 0.018, bevel=0.004, tone=0.4)


def hood(b):
    """Lath and lime plaster on an oak frame, black and cracked."""
    lo = (-3.05, -1.14, -1.095, 0.20)  # x0, x1, z0, z1
    hi = (-2.48, -1.72, -1.095, -0.40)
    y0, y1 = 1.82, 2.80
    lx0, lx1, lz0, lz1 = lo[0], -1.14, lo[2], lo[3]

    def corners(f, inset=0.0):
        x0 = lo[0] + (hi[0] - lo[0]) * f + inset
        x1 = lo[1] + (hi[1] - lo[1]) * f - inset
        z1 = lo[3] + (hi[3] - lo[3]) * f - inset
        y = y0 + (y1 - y0) * f
        return Vector((x0, y, lo[2])), Vector((x0, y, z1)), Vector((x1, y, z1)), Vector((x1, y, lo[2]))

    def sooty(p):
        low = 1 - smooth_(1.82, 2.15, p.y)  # licked black round the lip
        streak = noise.noise(Vector((p.x * 4.2, p.y * 0.9, p.z * 4.2)))
        return max(0.05, min(1.0, 0.56 - 0.42 * low + 0.42 * streak + 0.2 * noise.noise(p * 7) - 0.18 * smooth_(2.4, 2.8, p.y)))

    faces = ((0, 1), (1, 2), (2, 3))  # left, front, right
    nv = 8 if b.lod == 0 else 2
    for i, j in faces:
        nu = (12 if i == 1 else 8) if b.lod == 0 else 2
        rows = []
        for v in range(nv + 1):
            c = corners(v / nv)
            a, e = c[i], c[j]
            row = [a.lerp(e, u / nu) for u in range(nu + 1)]
            if b.lod == 0:
                nrm = (e - a).cross(Vector((0, 1, 0))).normalized()
                for u in range(1, nu):
                    if 0 < v < nv:
                        row[u] = row[u] + nrm * (0.022 * noise.noise(row[u] * 4.7) + b.rng.uniform(-0.004, 0.004))
            rows.append(row)
        out = Vector(((-1, 0, 0), (0, 0.4, 1), (1, 0, 0))[i])
        loft(b, rows, "daub", smooth=False, closed=False, caps=(False, False), tone=0.42 if i == 1 else 0.36, grime=sooty, way=out)
    if b.lod == 2:
        return
    # inside: crusted black, up into the throat
    for i, j in faces:
        rows = []
        for v in range(5 if b.lod == 0 else 2):
            f = v / (4 if b.lod == 0 else 1)
            c = corners(f, 0.05)
            rows.append([c[i].lerp(c[j], u / 4) for u in range(5)])
        loft(b, rows, "coal", smooth=False, closed=False, caps=(False, False), tone=0.3, way=((1, 0, 0), (0, -0.4, -1), (-1, 0, 0))[i], grime=lambda p: 0.25 + 0.3 * max(0, noise.noise(p * 6)))
    # the throat of the chimney, and the wall inside the hood
    a, c, d, e = corners(1.0, 0.05)
    face_to(b, [a, c, d, e], "coal", (0, -1, 0), tone=0.0, grime=0.05)
    w0, w1 = corners(0.0, 0.05), corners(1.0, 0.05)
    face_to(b, [w0[0], w0[3], w1[3], w1[0]], "coal", (0, 0, 1), tone=0.2, grime=0.2)
    # the oak frame: a lintel along the front, two bearers back to the wall, iron legs down to the hearth
    def black(p):
        return 0.35 + 0.3 * max(0.0, noise.noise(p * 5))

    tone = 0.3
    bar(b, (lo[0] - 0.07, y0 - 0.035, lo[3] + 0.03), (lo[1] + 0.07, y0 - 0.035, lo[3] + 0.03), 0.13, 0.12, "beam", bevel=0.014, grime=black, tone=tone)
    for s, x in ((-1, lo[0] - 0.005), (1, lo[1] + 0.005)):
        bar(b, (x, y0 - 0.035, -1.095), (x, y0 - 0.035, lo[3] + 0.02), 0.10, 0.11, "beam", bevel=0.012, grime=black, tone=tone - 0.05)
        x = x + 0.02 * -s
        tube(b, [(x, 0.9, lo[3] + 0.03), (x, y0 - 0.09, lo[3] + 0.03)], 0.022, 4 if b.lod else 6, tone=0.4, smooth=False)
        if b.lod == 0:
            tube(b, [(x, 0.915, lo[3] + 0.03), (x, 0.94, lo[3] + 0.03)], 0.04, 6, tone=0.35, smooth=False)
            bar(b, (x, 1.56, lo[3] + 0.03), (x + s * -0.20, y0 - 0.095, lo[3] + 0.03), 0.028, 0.012, up=(0, 0, 1), tone=0.45)
            nail(b, (x, y0 - 0.02, lo[3] + 0.097), (0, 0, -1), 0.05)
    if b.lod:
        return
    # cracks in the plaster, and places where it has fallen from the laths
    c0, c1 = corners(0.0), corners(1.0)
    nrm = (c0[2] - c0[1]).cross(c1[1] - c0[1]).normalized()
    if nrm.z < 0:
        nrm = -nrm

    def on(u, v):
        a = c0[1].lerp(c0[2], u).lerp(c1[1].lerp(c1[2], u), v)
        return a + nrm * 0.024

    for u, v, way in ((0.22, 0.05, 1.45), (0.68, 0.02, 1.75), (0.8, 0.9, -1.9), (0.42, 0.55, 0.4), (0.10, 0.7, -0.5)):
        pts = [(u, v)]
        for _ in range(9):
            way += b.rng.uniform(-0.6, 0.6)
            u, v = u + math.cos(way) * 0.035, v + math.sin(way) * 0.06
            if not (0.03 < u < 0.97 and 0.02 < v < 0.96):
                break
            pts.append((u, v))
        for i, (p, q) in enumerate(zip(pts, pts[1:])):
            p, q = on(*p), on(*q)
            side = (q - p).cross(nrm).normalized()
            w0_, w1_ = 0.006 * (1 - i / len(pts)) + 0.001, 0.006 * (1 - (i + 1) / len(pts)) + 0.001
            face_to(b, [p - side * w0_, q - side * w1_, q + side * w1_, p + side * w0_], "coal", nrm, tone=0.0, grime=0.1)
    # a bare patch: dark daub with split laths across it
    u0, v0 = 0.62, 0.34
    patch = [on(u0 + 0.13 * math.cos(math.tau * k / 9) * b.rng.uniform(0.6, 1.1), v0 + 0.17 * math.sin(math.tau * k / 9) * b.rng.uniform(0.6, 1.1)) + nrm * 0.004 for k in range(9)]
    face_to(b, patch, "daub", nrm, tone=0.05, grime=0.3)
    for v in (0.26, 0.34, 0.42):
        bar(b, on(u0 - 0.07, v) + nrm * 0.008, on(u0 + 0.08, v + 0.008) + nrm * 0.008, 0.008, 0.022, "plank", up=(0, 1, 0), tone=0.25, grime=0.55)


def bellows_outline(top, spread):
    """A pear: narrow at the nose, round at the tail. Returns [(along 0..1, half width)]."""
    half = [(0.0, 0.055), (0.12, 0.085), (0.27, 0.16), (0.44, 0.27), (0.60, 0.345), (0.74, 0.375), (0.86, 0.355), (0.94, 0.29), (0.99, 0.18), (1.0, 0.06)]
    return [(t, w * spread) for t, w in half] + [(t, -w * spread) for t, w in half[::-1]]


def bellows(b):
    """A great double bellows: three pear shaped boards, two bags of pleated leather, studs, an iron nose."""
    if b.lod == 2:
        b.box((-4.55, 0.6, -0.78), (-3.2, 1.2, -0.16), "leather", skip=("-y",), tone=0.45, grime=0.7)
        return
    nx, tail, cz, mid = -3.14, -4.58, -0.47, 0.93
    nose = Vector((nx - 0.02, mid, cz))
    length = nx - 0.06 - tail

    def board_pts(open_, dy):
        # open_ is how far the tail stands above (or below) the middle board
        pts = []
        for t, w in bellows_outline(None, 1.0):
            x = nx - 0.06 - t * length
            pts.append(Vector((x, mid + dy + open_ * t, cz + w)))
        return pts

    boards = [(-0.34, -0.052), (0.0, 0.0), (0.29, 0.052)]
    if b.lod == 2:
        for o, dy in (boards[0], boards[2]):
            face_to(b, board_pts(o, dy)[::3], "leather", (0, 1 if o > 0 else -1, 0), tone=0.4)
        return
    for o, dy in boards:
        top, bot = board_pts(o, dy + 0.022), board_pts(o, dy - 0.022)
        off = b.off()
        face_to(b, top, "plank", (0, 1, 0), tone=b.tone(0.05, 0.22), grime=0.6, uvoff=off)
        face_to(b, bot, "plank", (0, -1, 0), tone=0.25, grime=0.6, uvoff=off)
        mid_pt = sum(top, Vector()) / len(top)
        for i in range(len(top)):
            j = (i + 1) % len(top)
            q = [bot[i], bot[j], top[j], top[i]]
            face_to(b, q, "plank", sum(q, Vector()) / 4 - mid_pt + Vector((0, 0.022, 0)), tone=0.25, grime=0.55, uvoff=off)
        if b.lod == 0:  # studs that hold the leather on, set into the edge of the board
            acc = 0.0
            for i in range(len(top)):
                p, q = top[i], top[(i + 1) % len(top)]
                d = q - p
                ln = d.length
                out = Vector((d.z, 0, -d.x)).normalized()
                if out.dot((p + q) / 2 - mid_pt) < 0:
                    out = -out
                while acc < ln:
                    c = p + d * (acc / ln) - Vector((0, 0.022, 0)) + out * 0.004
                    s, t = d.normalized() * 0.009, Vector((0, 0.009, 0))
                    tip = c + out * 0.008
                    for e, f in ((s, t), (t, -s), (-s, -t), (-t, s)):
                        face_to(b, [c + e, c + f, tip], "iron", out + e + f, tone=0.75)
                    acc += 0.062
                acc -= ln
            # a strip of leather nailed over the edge
            for y_ in (0.020, -0.020):
                ring_ = board_pts(o, dy + y_)
                ring_ = [p + Vector((p.x - mid_pt.x, 0, (p.z - cz))).normalized() * 0.0008 for p in ring_]
                lower = [p + Vector((0, 0.010, 0)) if y_ < 0 else p - Vector((0, 0.010, 0)) for p in ring_]
                loft(b, [ring_, lower], "leather", smooth=False, caps=(False, False), tone=0.3, grime=0.7)
    # the pleats
    for (o0, d0), (o1, d1) in zip(boards, boards[1:]):
        lo, hi = board_pts(o0, d0 + 0.022), board_pts(o1, d1 - 0.022)
        folds = 3 if b.lod == 0 else 1
        if b.lod == 0:  # a point between every two, so that a crease can wander
            lo = [q for i, p in enumerate(lo) for q in (p, p.lerp(lo[(i + 1) % len(lo)], 0.5))]
            hi = [q for i, p in enumerate(hi) for q in (p, p.lerp(hi[(i + 1) % len(hi)], 0.5))]
        rings = []
        for i in range(folds * 2 + 1):
            f = i / (folds * 2)
            ring_ = []
            for k, (p, q) in enumerate(zip(lo, hi)):
                r = p.lerp(q, f)
                gap = max((q - p).y, 0.0)
                out = Vector((0.55 * (r.x < nx - 1.1) * -1 * smooth_(0.8, 1.0, (nx - r.x) / length), 0, math.copysign(1, r.z - cz))).normalized()
                amp = (0.008 + 0.075 * smooth_(0.02, 0.36, gap)) * (1 if i % 2 else -0.4) * (0 < i < folds * 2)
                sag = -0.012 * (i % 2) * smooth_(0.05, 0.4, gap) + (b.rng.uniform(-0.006, 0.006) if 0 < i < folds * 2 else 0)
                if 0 < i < folds * 2 and b.lod == 0:
                    loose = smooth_(0.02, 0.3, gap)
                    amp += (0.020 * noise.noise(r * 11 + Vector((i * 3.1, 0, 0))) - 0.022 * (k % 2) * (i % 2)) * loose
                    sag += (0.030 * noise.noise(r * 9 + Vector((0, i * 1.7, 4))) - 0.012 * (k % 2)) * loose
                ring_.append(r + out * amp + Vector((0, sag, 0)))
            rings.append(ring_)
        loft(b, rings, "leather", smooth=False, caps=(False, False), tone=[0.6, 0.92],
             grime=lambda p: 0.75 + 0.25 * max(0.0, noise.noise(p * 3.1) + 0.3))
    if b.lod == 0:
        for s_ in (-0.17, 0.17):
            z = cz + s_
            pts = [(tail + 0.02, mid - 0.34, z), (tail - 0.035, mid - 0.20, z), (tail + 0.005, mid - 0.03, z), (tail - 0.04, mid + 0.14, z), (tail + 0.015, mid + 0.30, z)]
            tube(b, pts, 0.028, 4, "leather", squash=0.3, roll=math.pi / 4, tone=0.2, grime=0.6)
            for p in (pts[0], pts[2], pts[4]):
                nail(b, (p[0] - 0.022, p[1], p[2]), (1, 0, 0), 0.04, tone=0.8)
    # the nose: an oak head bound with iron, and the iron pipe into the tuyere
    block(b, (nx - 0.02, mid, cz), (0.17, 0.15, 0.15), "beam", bevel=0.025, tone=0.3, grime=0.6)
    for x in (nx - 0.08, nx + 0.04):
        block(b, (x, mid, cz), (0.022, 0.162, 0.162), "iron", bevel=0.004, tone=0.45)
    end = Vector((PIT[0] - PIT_RX - 0.12, 0.933, PIT[2]))
    tube(b, [Vector((nx + 0.05, mid, cz)), Vector((nx + 0.14, mid + 0.003, cz + 0.03)), end], [0.055, 0.045, 0.036], 10 if b.lod == 0 else 5, tone=0.4, caps=(False, False))
    if b.lod == 0:
        tube(b, [(nx + 0.055, mid, cz), (nx + 0.09, mid, cz + 0.009)], 0.064, 10, tone=0.55, smooth=False)
    # the frame that carries the middle board: two trestles and sills
    for x in (-3.42, -4.22):
        for s in (-1, 1):
            z = cz + s * (0.33 if x < -4 else 0.20)
            block(b, (x, (mid - 0.06) / 2 - 0.02, z + s * 0.11), (0.09, mid + 0.0, 0.09), "beam", bevel=0.012, grime=0.75, tone=0.35) if False else None
            bar(b, (x, -0.1, z + s * 0.14), (x, mid - 0.035, z + s * 0.11), 0.09, 0.085, "beam", up=(0, 0, 1), bevel=0.012, grime=0.75, tone=0.35)
        half = 0.47 if x < -4 else 0.33
        bar(b, (x + 0.01, mid - 0.075, cz - half), (x + 0.01, mid - 0.075, cz + half), 0.09, 0.07, "beam", bevel=0.01, tone=0.3, grime=0.7)
        bar(b, (x, 0.2, cz - half), (x, 0.2, cz + half), 0.05, 0.07, "beam", bevel=0.008, tone=0.35, grime=0.65)
    bar(b, (-4.3, 0.2, cz), (-3.35, 0.2, cz), 0.07, 0.05, "beam", bevel=0.008, tone=0.3, grime=0.65)
    # a stone to weigh the lower board down
    b.lump((-4.3, -0.02, cz - 0.05), 0.13, "rubble", tone=0.4, squash=(1.1, 0.6, 1.0), grime=0.7)
    if b.lod == 0:
        chain(b, [(-4.33, mid - 0.37, cz), (-4.31, 0.11, cz - 0.04)], size=0.022, wire=0.004)
    # the pole: rocking on a post, linked to the top board, with a chain and a worn handle at the fireside
    post = Vector((-3.86, 1.66, -0.02))
    front = Vector((HANDLE[0], 1.68, HANDLE[2]))
    back = post + (post - front) * 0.66
    bar(b, (post.x, -0.3, post.z), (post.x, post.y - 0.075, post.z), 0.11, 0.12, "beam", up=(0, 0, 1), bevel=0.016, tone=0.35, grime=0.8)
    way = (front - back).normalized()
    side = way.cross(Vector((0, 1, 0))).normalized()
    for s in (-1, 1):
        block(b, post + side * s * 0.062 + Vector((0, -0.04, 0)), (0.10, 0.15, 0.028), "beam", rot=Matrix((way, Vector((0, 1, 0)), way.cross(Vector((0, 1, 0))))).transposed(), bevel=0.006, tone=0.3)
    tube(b, [post - side * 0.1, post + side * 0.1], 0.012, 6, tone=0.6, smooth=False)
    tube(b, [back, back.lerp(post, 0.5), post, post.lerp(front, 0.5), front], [0.038, 0.045, 0.052, 0.040, 0.028], 7 if b.lod == 0 else 4, "beam", tone=0.55, grime=0.85)
    top_tail = Vector((back.x, mid + 0.29 * ((nx - 0.06 - back.x) / length) + 0.057, max(back.z, cz - 0.2)))
    tube(b, [back + Vector((0, -0.02, 0)), top_tail], 0.009, 5, tone=0.55)
    if b.lod == 0:
        for c in (back, front, post + way * 0.12, post - way * 0.12):
            tube(b, [c - way * 0.016, c + way * 0.016], 0.052 if (c - post).length < 0.3 else 0.042, 8, tone=0.45, smooth=False)
        link(b, top_tail + Vector((0, 0.012, 0)), (0, 1, 0), (1, 0, 0), 0.03, 0.007)
    hx, hy, hz = HANDLE
    chain(b, [front + Vector((0, -0.045, 0)), Vector((hx, hy + 0.11, hz))], size=0.024, wire=0.0048, tone=0.65)
    # the handle: a turned grip hung across, dark at the ends and polished in the middle
    grip = [(hx + dx, hy, hz) for dx in (-0.10, -0.085, -0.05, 0.0, 0.05, 0.085, 0.10)]
    tube(b, grip, [0.018, 0.026, 0.019, 0.022, 0.019, 0.026, 0.018], 9 if b.lod == 0 else 4, "plank", tone=0.72, grime=lambda p: 0.55 + 0.45 * (1 - smooth_(0.02, 0.09, abs(p.x - hx))))
    if b.lod == 0:
        for s in (-1, 1):
            tube(b, [(hx + s * 0.062, hy + 0.012, hz), (hx, hy + 0.108, hz)], 0.0055, 4, tone=0.6)


def forge(b):
    hearth(b)
    hood(b)
    timber.chimney(b, -2.1, -0.67, 2.7, 5.35, w=0.72, d=0.6)
    bellows(b)
    if b.lod == 0:
        fire_tools(b)


# the anvil ---------------------------------------------------------------------------------------
def anvil(b):
    ax, az = ANVIL
    # an oak stump with its bark, bound twice with iron
    n = 20 if b.lod == 0 else 8
    prof = [(0.345, -0.2), (0.315, 0.04), (0.285, 0.12), (0.272, 0.3), (0.278, 0.46), (0.268, 0.535), (0.255, 0.55)]
    lumps = [1 + b.rng.uniform(-0.07, 0.07) for _ in range(n)]
    rings = [[Vector((ax + math.cos(math.tau * k / n) * r * lumps[k], y, az + math.sin(math.tau * k / n) * r * lumps[k])) for k in range(n)] for r, y in prof]
    loft(b, rings, "beam", smooth=False, caps=(False, False), tone=0.45, grime=lambda p: 0.55 + 0.35 * smooth_(0.0, 0.4, p.y))
    top = rings[-1]
    face_to(b, top, "plank", (0, 1, 0), tone=0.25, grime=0.45)
    if b.lod == 0:
        for r in (0.07, 0.13, 0.19):  # growth rings and a split in the end grain
            pts = [Vector((ax + 0.02 + math.cos(math.tau * k / 16) * r * b.rng.uniform(0.93, 1.07), 0.551, az + math.sin(math.tau * k / 16) * r * b.rng.uniform(0.93, 1.07))) for k in range(16)]
            for p, q in zip(pts, pts[1:] + pts[:1]):
                d = (q - p).cross(Vector((0, 1, 0))).normalized() * 0.003
                face_to(b, [p - d, q - d, q + d, p + d], "beam", (0, 1, 0), tone=0.1, grime=0.3)
        face_to(b, [(ax + 0.02, 0.552, az - 0.006), (ax + 0.27, 0.552, az + 0.03), (ax + 0.02, 0.552, az + 0.008)], "coal", (0, 1, 0), tone=0, grime=0.1)
    if b.lod < 2:
        for y in (0.475, 0.17):
            r = next(r0 + (r1 - r0) * (y - y0) / (y1 - y0) for (r0, y0), (r1, y1) in zip(prof, prof[1:]) if y0 <= y <= y1)
            band = [[Vector((ax + math.cos(math.tau * k / n) * (r * lumps[k] + d), y + h, az + math.sin(math.tau * k / n) * (r * lumps[k] + d))) for k in range(n)]
                    for d, h in ((-0.004, -0.032), (0.011, -0.026), (0.011, 0.026), (-0.004, 0.032))]
            loft(b, band, "iron", smooth=False, caps=(False, False), tone=0.4)
    # the foot with its four toes, the waist and the shoulders
    def rect(y, hx, hz, pinch=0.0):
        pts = [(-hx, -hz), (0, -hz + pinch), (hx, -hz), (hx - pinch, 0), (hx, hz), (0, hz - pinch), (-hx, hz), (-hx + pinch, 0)]
        return [Vector((ax + 0.01 + x, y, az + z)) for x, z in pts]

    loft(b, [rect(0.548, 0.205, 0.14, 0.05), rect(0.578, 0.20, 0.135, 0.055), rect(0.605, 0.135, 0.085, 0.018), rect(0.66, 0.105, 0.062),
             rect(0.70, 0.115, 0.064), rect(0.738, 0.175, 0.076), rect(0.752, 0.215, 0.082)], "iron", smooth=False, caps=(True, True), tone=0.4)
    # the body: face and heel, long edge worn round
    x0, x1 = ax - 0.20, ax + 0.27  # horn end, heel end

    def sec(x, y_low, hz, top=0.82, ch=0.009):
        return [Vector((x, y_low, az - hz * 0.86)), Vector((x, y_low + 0.012, az - hz)), Vector((x, top - ch, az - hz)), Vector((x, top, az - hz + ch)),
                Vector((x, top, az + hz - ch)), Vector((x, top - ch, az + hz)), Vector((x, y_low + 0.012, az + hz)), Vector((x, y_low, az + hz * 0.86))]

    nick = [0.0, 0.003, 0.0, 0.005, 0.001, 0.0, 0.004, 0.0]
    stations = [(x0, 0.742, 0.082), (ax - 0.13, 0.748, 0.088), (ax - 0.04, 0.748, 0.088), (ax + 0.04, 0.748, 0.088), (ax + 0.11, 0.748, 0.087),
                (ax + 0.17, 0.752, 0.085), (ax + 0.20, 0.772, 0.083), (x1, 0.782, 0.078)]
    rings = []
    for i, (x, low, hz) in enumerate(stations):
        rings.append(sec(x, low, hz - (nick[i % 8] if b.lod == 0 else 0), ch=0.008 + (nick[(i * 3) % 8] if b.lod == 0 else 0)))
    loft(b, rings, "iron", smooth=False, tone=0.55)
    # the table: a step down before the horn
    table = [sec(ax - 0.265, 0.744, 0.075, top=0.800), sec(x0 - 0.002, 0.744, 0.080, top=0.800)]
    loft(b, table, "iron", smooth=False, tone=0.5)
    # the horn, round, rising a little to a blunt point
    hn = 12 if b.lod == 0 else 6
    horn = []
    for x, y, ry, rz in ((ax - 0.262, 0.772, 0.030, 0.072), (ax - 0.33, 0.776, 0.028, 0.058), (ax - 0.40, 0.782, 0.022, 0.040), (ax - 0.46, 0.790, 0.014, 0.022), (ax - 0.50, 0.797, 0.006, 0.008)):
        horn.append([Vector((x, y + (math.sin(math.tau * k / hn) * ry if math.sin(math.tau * k / hn) < 0 else math.sin(math.tau * k / hn) * ry * 0.75), az + math.cos(math.tau * k / hn) * rz)) for k in range(hn)])
    loft(b, horn, "iron", smooth=True, caps=(False, True), tone=0.62)
    if b.lod == 2:
        return
    # the face, hammered bright: brightest in the middle where the work goes
    y = 0.8206
    xs = [x0 + 0.006, ax - 0.13, ax - 0.05, ax + 0.03, ax + 0.10, ax + 0.17, x1 - 0.006]
    zs = [-0.072, -0.035, 0.0, 0.035, 0.072] if b.lod == 0 else [-0.072, 0.072]
    xs = xs if b.lod == 0 else [xs[0], xs[-1]]
    def worn(p):
        return 1 - smooth_(0.05, 0.26, math.hypot(p.x - ax + 0.02, (p.z - az) * 2))

    for i in range(len(xs) - 1):
        for j in range(len(zs) - 1):
            steel(b, [(xs[i], y, az + zs[j]), (xs[i + 1], y, az + zs[j]), (xs[i + 1], y, az + zs[j + 1]), (xs[i], y, az + zs[j + 1])], (0, 1, 0),
                  tone=lambda p: 0.22 + 0.2 * worn(p) + 0.06 * noise.noise(p * 23), grime=lambda p: 0.34 + 0.22 * worn(p))
    if b.lod:
        return
    # bright arrises and the top of the horn
    for s in (-1, 1):
        for i in range(len(xs) - 1):
            steel(b, [(xs[i], 0.8205, az + s * 0.072), (xs[i + 1], 0.8205, az + s * 0.072), (xs[i + 1], 0.8125, az + s * 0.0866), (xs[i], 0.8125, az + s * 0.0866)],
                  (0, 1, s), tone=0.45, grime=0.55)
    for i in range(3):
        a, c = horn[i], horn[i + 1]
        k = hn // 4
        for j in (k - 1, k):
            steel(b, [a[j] + Vector((0, 0.0012, 0)), c[j] + Vector((0, 0.0012, 0)), c[j + 1] + Vector((0, 0.0012, 0)), a[j + 1] + Vector((0, 0.0012, 0))], (0, 1, 0), tone=0.28, grime=0.42)
    # hardy and pritchel holes, punch marks and dents
    y = 0.8212
    face_to(b, [(ax + 0.19, y, az - 0.016), (ax + 0.222, y, az - 0.016), (ax + 0.222, y, az + 0.016), (ax + 0.19, y, az + 0.016)], "coal", (0, 1, 0), tone=0, grime=0.05)
    for cx, cz, r in ((ax + 0.245, az + 0.03, 0.009),):
        face_to(b, [(cx + math.cos(k) * r, y, cz + math.sin(k) * r) for k in (0, 1.05, 2.1, 3.14, 4.2, 5.25)], "coal", (0, 1, 0), tone=0, grime=0.05)
    for _ in range(38):
        cx, cz = ax + b.rng.uniform(-0.18, 0.17), az + b.rng.uniform(-0.066, 0.066)
        a, r = b.rng.uniform(0, math.pi), b.rng.uniform(0.003, 0.010)
        d, s = Vector((math.cos(a), 0, math.sin(a))) * r, Vector((-math.sin(a), 0, math.cos(a))) * r * 0.2
        c = Vector((cx, 0.8211, cz))
        face_to(b, [c - d, c - s, c + d, c + s], "iron", (0, 1, 0), tone=0.55, grime=0.8)
    # a hardy standing in its hole, and a hot-set lying on the heel
    block(b, (ax + 0.206, 0.838, az), (0.03, 0.035, 0.05), "iron", bevel=0.005, tone=0.45)
    loft(b, [[(ax + 0.19, 0.855, az - 0.025), (ax + 0.222, 0.855, az - 0.025), (ax + 0.222, 0.855, az + 0.025), (ax + 0.19, 0.855, az + 0.025)],
             [(ax + 0.204, 0.885, az - 0.03), (ax + 0.208, 0.885, az - 0.03), (ax + 0.208, 0.885, az + 0.03), (ax + 0.204, 0.885, az + 0.03)]], "iron", smooth=False, tone=0.6)
    # tools stuck in loops round the stump
    for a, kind in ((0.35, "hammer"), (0.95, "tongs"), (1.7, "punch"), (2.3, "tongs2"), (3.35, "chisel"), (4.05, "sledge"), (-0.5, "set")):
        d = Vector((math.cos(a), 0, math.sin(a)))
        s = d.cross(Vector((0, 1, 0)))
        c = Vector((ax, 0.475, az)) + d * 0.315
        loop = [c - s * 0.045 - d * 0.02, c - s * 0.035 + d * 0.012, c + d * 0.02, c + s * 0.035 + d * 0.012, c + s * 0.045 - d * 0.02]
        tube(b, loop, 0.006, 4, tone=0.55)
        if kind == "hammer":
            hammer(b, c + Vector((0, -0.24, 0)), (0, 1, 0), s, 0.30, 0.9, "cross")
        elif kind.startswith("tongs"):
            tongs(b, c + Vector((0, 0.11, 0)) + d * 0.01, (0, -1, 0), s, 0.48, "round" if kind == "tongs2" else "box")
        elif kind == "sledge":
            hammer(b, c + d * 0.09 + Vector((0, 0.30, 0)), (0.05, -1, 0.02), s, 0.66, 1.25, "sledge", tone=0.45)
        else:
            tube(b, [c + Vector((0, -0.11, 0)), c + Vector((0, 0.09, 0)), c + Vector((0, 0.12, 0))], [0.008 if kind == "punch" else 0.012, 0.014, 0.017], 6, tone=0.6, smooth=False)


# bench and wall --------------------------------------------------------------------------------
WZ = -1.1  # the face of the workshop wall


def bench(b):
    x0, x1, z0, z1, top = 1.12, 3.22, WZ + 0.012, -0.50, 0.86
    b.col_box(x0, x1, -0.6, top + 0.02, -1.1, z1)
    z = z0
    for w in (0.19, 0.21, 0.19):
        bar(b, (x0 + b.rng.uniform(-0.02, 0.02), top - 0.045, z + w / 2), (x1 + b.rng.uniform(-0.02, 0.02), top - 0.045, z + w / 2), w - 0.008, 0.09, "plank",
            bevel=0.014, tone=b.tone(0.07, 0.34), grime=0.7)
        z += w
    if b.lod == 2:
        return
    for x in (x0 + 0.12, x1 - 0.12, (x0 + x1) / 2 + 0.15):
        for zz in (z0 + 0.09, z1 - 0.09):
            bar(b, (x, -0.1, zz), (x, top - 0.09, zz), 0.11, 0.11, "beam", up=(0, 0, 1), bevel=0.014, tone=0.35, grime=0.8)
    bar(b, (x0 + 0.12, 0.22, z1 - 0.09), (x1 - 0.12, 0.22, z1 - 0.09), 0.07, 0.09, "beam", bevel=0.01, tone=0.3, grime=0.7)
    for zz, w in ((z0 + 0.12, 0.2), (z0 + 0.34, 0.22)):
        bar(b, (x0 + 0.08, 0.30, zz), (x1 - 0.08, 0.30, zz), w, 0.03, "boards", bevel=0.006, tone=b.tone(0.1, 0.35), grime=0.6)
    # leg vice: two heavy jaws, one carried down to the floor, a screw with a sliding handle
    vx = x0 + 0.34
    for zz, low in ((z1 + 0.012, 0.02), (z1 + 0.085, 0.45)):
        lean = 0.012 if zz > z1 + 0.05 else 0.0
        tube(b, [(vx, low, zz - 0.02 * (zz > z1 + 0.05)), (vx, 0.66, zz + lean), (vx, 0.86, zz), (vx, 0.99, zz - lean)], [0.018, 0.026, 0.03, 0.022], 4, squash=1.5, roll=math.pi / 4, tone=0.45)
        block(b, (vx, 1.0, zz - lean), (0.15, 0.045, 0.036), "iron", bevel=0.007, tone=0.55)
    block(b, (vx, top - 0.05, z1 + 0.005), (0.12, 0.05, 0.05), "iron", bevel=0.006, tone=0.45)
    tube(b, [(vx, 0.80, z1 - 0.02), (vx, 0.80, z1 + 0.19)], 0.017, 8, tone=0.5)
    if b.lod == 0:
        for i in range(9):  # thread
            zz = z1 + 0.11 + i * 0.008
            tube(b, [(vx, 0.80, zz), (vx, 0.80, zz + 0.004)], 0.023, 8, tone=0.65, smooth=False)
    tube(b, [(vx, 0.80, z1 + 0.18), (vx, 0.80, z1 + 0.215)], 0.03, 8, tone=0.55, smooth=False)
    tube(b, [(vx - 0.14, 0.765, z1 + 0.198), (vx + 0.10, 0.82, z1 + 0.198)], 0.010, 6, tone=0.65)
    if b.lod:
        return
    for p in ((vx - 0.14, 0.765, z1 + 0.198), (vx + 0.10, 0.82, z1 + 0.198)):
        lathe(b, p, [(0.002, -0.016), (0.016, -0.008), (0.016, 0.008), (0.002, 0.016)], 8, "iron", axis=(1, 0.23, 0), tone=0.65)
    # a latch bar caught in the vice
    bar(b, (vx - 0.02, 1.012, z1 + 0.048), (vx + 0.26, 1.014, z1 + 0.048), 0.014, 0.026, tone=0.5)
    y = top + 0.004
    # files, punches and chisels laid out
    for i, (x, length) in enumerate(((1.66, 0.30), (1.73, 0.26), (1.80, 0.34), (1.855, 0.21))):
        file_(b, (x, y + 0.012, -0.56 - b.rng.uniform(0, 0.03)), (x + b.rng.uniform(-0.04, 0.04), y + 0.007, -0.56 - length), 0.018 + 0.008 * (i % 2))
    for i in range(7):
        x = 1.93 + i * 0.034
        L_ = b.rng.uniform(0.11, 0.17)
        za = -0.62 - b.rng.uniform(0, 0.05)
        tube(b, [(x, y + 0.008, za), (x + b.rng.uniform(-0.02, 0.02), y + 0.008, za - L_ * 0.8), (x, y + 0.007, za - L_)], [0.008, 0.007, 0.002], 6, tone=b.tone(0.1, 0.62), smooth=False)
    # the stake anvil let into the bench
    block(b, (2.36, top + 0.02, -0.66), (0.09, 0.04, 0.09), "iron", bevel=0.008, tone=0.45)
    tube(b, [(2.36, top, -0.66), (2.36, top + 0.09, -0.66)], 0.022, 6, tone=0.45)
    block(b, (2.36, top + 0.105, -0.66), (0.14, 0.035, 0.06), "iron", bevel=0.006, tone=0.55)
    tube(b, [(2.29, top + 0.108, -0.66), (2.21, top + 0.11, -0.66)], [0.018, 0.004], 8, tone=0.6)
    steel(b, [(2.30, top + 0.1231, -0.685), (2.425, top + 0.1231, -0.685), (2.425, top + 0.1231, -0.635), (2.30, top + 0.1231, -0.635)], (0, 1, 0), tone=0.3)
    hammer(b, (2.08, y + 0.022, -0.58), (0.72, 0, -0.69), (0.69, 0, 0.72), 0.30, 0.8)
    # half made hinges and latches
    strap_hinge(b, (2.52, y + 0.004, -0.60), (1, 0, -0.14), (-0.14, 0, -1), 0.46)
    strap_hinge(b, (2.95, y + 0.012, -0.72), (-1, 0, -0.1), (0.1, 0, -1), 0.38, tone=0.45)
    for x, zz in ((2.56, -0.82), (2.74, -0.88)):
        bar(b, (x, y + 0.006, zz), (x + 0.16, y + 0.006, zz - 0.05), 0.02, 0.009, tone=0.55)
        tube(b, [(x + 0.16, y + 0.012, zz - 0.05), (x + 0.19, y + 0.012, zz - 0.02), (x + 0.17, y + 0.012, zz + 0.005), (x + 0.145, y + 0.012, zz - 0.015)], 0.006, 5)
    # nails: a heap in a shallow box and strays along the boards
    cx, cz = 2.98, -0.92
    for dx, dz, w, d in ((0, -0.09, 0.26, 0.016), (0, 0.09, 0.26, 0.016), (-0.122, 0, 0.016, 0.165), (0.122, 0, 0.016, 0.165)):
        block(b, (cx + dx, top + 0.03, cz + dz), (w, 0.058, d), "plank", bevel=0.004, tone=0.4, grime=0.7)
    mound(b, (cx, top + 0.004, cz), 0.11, 0.08, 0.035, "iron", n=10, tone=0.2)
    for _ in range(90):
        p = (cx + b.rng.uniform(-0.09, 0.09), top + 0.03 + b.rng.random() * 0.018, cz + b.rng.uniform(-0.06, 0.06))
        nail(b, p, (b.rng.uniform(-1, 1), b.rng.uniform(-0.15, 0.25), b.rng.uniform(-1, 1)), b.rng.uniform(0.045, 0.07), tone=b.tone(0.15, 0.6))
    for _ in range(34):
        p = (b.rng.uniform(1.5, 2.95), y, b.rng.uniform(-1.02, -0.54))
        nail(b, p, (b.rng.uniform(-1, 1), 0, b.rng.uniform(-1, 1)), b.rng.uniform(0.045, 0.08), tone=b.tone(0.15, 0.6))
    # a stoneware mug and a jug of oil
    for c, k in (((1.28, top, -0.92), 1.0), ((1.47, top, -0.99), 1.35)):
        lathe(b, c, [(0.036 * k, 0), (0.048 * k, 0.015), (0.05 * k, 0.06 * k), (0.038 * k, 0.095 * k), (0.043 * k, 0.11 * k), (0.035 * k, 0.108 * k), (0.033 * k, 0.05 * k)],
              14, "daub", caps=(False, False), tone=0.3 if k == 1 else 0.15, grime=0.8)
        water(b, (c[0], top + 0.07 * k, c[2]), 0.034 * k)
        tube(b, [(c[0] + 0.044 * k, top + 0.09 * k, c[2]), (c[0] + 0.082 * k, top + 0.08 * k, c[2]), (c[0] + 0.08 * k, top + 0.04 * k, c[2]), (c[0] + 0.046 * k, top + 0.028 * k, c[2])], 0.008, 6, "daub", tone=0.3)
    # filings and scale on the boards
    for _ in range(90):
        crumb(b, (b.rng.gauss(vx + 0.1, 0.22), top + 0.001, b.rng.uniform(-0.8, -0.52)), b.rng.uniform(0.002, 0.006), "iron", tone=b.tone(0.2, 0.5))
    # under the bench: horseshoes in a heap, a box of offcuts, a pail of nails, billets
    for i in range(34):
        c = Vector((1.9 + b.rng.gauss(0, 0.12), 0.325 + b.rng.random() * 0.07 * (i / 34), -0.80 + b.rng.gauss(0, 0.08)))
        a = b.rng.uniform(0, math.tau)
        shoe(b, c, (math.cos(a), b.rng.uniform(-0.25, 0.25), math.sin(a)), (-math.sin(a), b.rng.uniform(-0.25, 0.25), math.cos(a)), tone=b.tone(0.2, 0.55))
    for i in range(14):
        x = b.rng.uniform(2.35, 2.95)
        zz = b.rng.uniform(-0.95, -0.66)
        bar(b, (x, 0.335 + (i % 3) * 0.028, zz), (x + b.rng.uniform(0.1, 0.26), 0.335 + (i % 3) * 0.028, zz + b.rng.uniform(-0.1, 0.1)), 0.026, 0.026, tone=b.tone(0.15, 0.5))
    bucket(b, (1.48, 0.315, -0.84), 0.12, 0.2, "nails", handle=0.7)
    bucket(b, (2.95, 0.0, -0.66), 0.13, 0.22, "nails", handle=2.2)


def toolwall(b):
    """Two rails of tongs, hammers and set tools, and the work hung up to be fetched."""
    def rail(x0, x1, y):
        bar(b, (x0, y, WZ + 0.035), (x1, y, WZ + 0.035), 0.045, 0.075, "plank", bevel=0.008, tone=0.3, grime=0.7)
        for x in (x0 + 0.08, (x0 + x1) / 2, x1 - 0.08):
            if b.lod == 0:
                nail(b, (x, y, WZ + 0.064), (0, 0, -1), 0.05, tone=0.7)

    rail(0.92, 2.72, 1.62)
    rail(0.92, 2.72, 2.20)
    rail(2.80, 4.40, 1.94)
    rail(2.80, 4.40, 2.46)
    if b.lod == 2:
        return
    step = 1 if b.lod == 0 else 4
    # tongs straddle the top rail, jaws hanging
    jaws = ["flat", "round", "box", "pick"]
    x = 1.0
    i = 0
    while x < 2.68:
        if i % step == 0:
            ln = b.rng.uniform(0.40, 0.60)
            tongs(b, (x + b.rng.uniform(-0.01, 0.01), 2.265, WZ + 0.072), (b.rng.uniform(-0.05, 0.05), -1, 0), (1, 0, 0), ln, jaws[(i * 3 + i // 4) % 4], tone=b.tone(0.14, 0.6))
        x += b.rng.uniform(0.098, 0.125)
        i += 1
    # hammers hung by their heads on pairs of pegs
    x = 1.02
    kinds = [("cross", 1.0, 0.34), ("cross", 0.8, 0.30), ("sledge", 1.0, 0.42), ("cross", 0.65, 0.27), ("cross", 1.15, 0.37), ("sledge", 0.75, 0.34), ("cross", 0.9, 0.33)]
    for i, (kind, k, ln) in enumerate(kinds):
        if i % step == 0:
            hammer(b, (x, 1.665 - ln, WZ + 0.09), (0, 1, 0), (1, 0, 0), ln, k, kind, tone=b.tone(0.1, 0.55))
            if b.lod == 0:
                for s in (-1, 1):
                    tube(b, [(x + s * 0.03, 1.62, WZ + 0.06), (x + s * 0.03, 1.627, WZ + 0.13)], 0.009, 6, "plank", tone=0.4)
        x += 0.135
    # swages, fullers and punches in the rest of the lower rail
    x = 2.02
    for i in range(10):
        if i % step == 0:
            ln = b.rng.uniform(0.22, 0.34)
            top = 1.70
            if i % 3 == 0:  # a set tool: a head on a thin withy handle
                tube(b, [(x, top - ln, WZ + 0.09), (x, top, WZ + 0.09)], 0.008, 5, "plank", tone=0.45)
                block(b, (x, top, WZ + 0.09), (0.055, 0.075, 0.055), "iron", bevel=0.01, tone=b.tone(0.1, 0.55))
                loft(b, [[(x - 0.02, top - 0.037, WZ + 0.07), (x + 0.02, top - 0.037, WZ + 0.07), (x + 0.02, top - 0.037, WZ + 0.11), (x - 0.02, top - 0.037, WZ + 0.11)],
                         [(x - 0.018, top - 0.08, WZ + 0.088), (x + 0.018, top - 0.08, WZ + 0.088), (x + 0.018, top - 0.08, WZ + 0.092), (x - 0.018, top - 0.08, WZ + 0.092)]], "iron", smooth=False, tone=0.55)
            else:
                tube(b, [(x, top - ln, WZ + 0.075), (x, top - ln * 0.75, WZ + 0.078), (x, top - 0.015, WZ + 0.078), (x, top, WZ + 0.078)], [0.003, 0.009, 0.011, 0.016], 6, tone=b.tone(0.15, 0.6), smooth=False)
        x += 0.072
    # pegs with rings of finished horseshoes
    def bunch(px, py, count):
        tube(b, [(px, py, WZ), (px, py + 0.012, WZ + 0.12)], 0.012, 6, "plank", tone=0.4)
        for i in range(0, count, step):
            swing = b.rng.uniform(-0.3, 0.3)
            c = (px + math.sin(swing) * 0.05, py - 0.052 - (i % 2) * 0.008, WZ + 0.028 + i * 0.011)
            shoe(b, c, (math.cos(swing), math.sin(swing), 0), (-math.sin(swing), math.cos(swing), 0), tone=b.tone(0.2, 0.6))

    if b.lod:
        for i in range(3):
            scythe(b, (3.02 + 0.07 * i, 1.91 - 0.01 * i, WZ + 0.075 + i * 0.018), (1, -0.015, 0), (0, 1, 0), 0.78 - 0.04 * i)
        return
    for px, py, count in ((2.96, 1.90, 8), (3.14, 2.40, 7), (3.36, 2.42, 8), (0.99, 1.14, 6), (2.55, 1.20, 7), (2.34, 1.18, 6)):
        bunch(px, py, count)
    # hinges hung in pairs, sickles, a coil of rod
    for i, x in enumerate((3.55, 3.66, 3.77, 3.88)):
        strap_hinge(b, (x, 2.42, WZ + 0.08), (0, -1, 0), (1, 0, 0), 0.36 + 0.04 * (i % 2), tone=b.tone(0.1, 0.55))
    for i, x in enumerate((4.05, 4.14, 4.23)):
        sickle(b, (x + 0.04, 2.46 - i * 0.01, WZ + 0.09 + i * 0.02), 0.16, 0.2)
    for i in range(3):
        scythe(b, (2.95 + i * 0.05, 2.34 - i * 0.015 - 0.16, WZ + 0.05 + 0.025 * i), (1, -0.04, 0), (0, 1, 0), 0.8 - i * 0.05) if i == 0 else None
    for i in range(3):  # scythe blades along the wall above the window
        scythe(b, (3.02 + 0.07 * i, 1.91 - 0.01 * i, WZ + 0.075 + i * 0.018), (1, -0.015, 0), (0, 1, 0), 0.78 - 0.04 * i)
    # keys of long punches and drifts under the hammers
    for i in range(0, 8, step):
        x = 1.10 + i * 0.055
        bar(b, (x, 1.20 - b.rng.uniform(0, 0.05), WZ + 0.03), (x, 1.02 - b.rng.uniform(0, 0.08), WZ + 0.035), 0.016, 0.012, up=(0, 0, 1), tone=b.tone(0.2, 0.55))
    bar(b, (1.06, 1.21, WZ + 0.02), (1.52, 1.21, WZ + 0.02), 0.03, 0.035, "plank", tone=0.3)
    # a big pair of pincers, a bow saw and a brace of chisels beside the vice
    tongs(b, (1.72, 1.42, WZ + 0.05), (0.05, -1, 0), (1, 0, 0), 0.44, "round", tone=0.55)
    arch_strip(b, (2.02, 1.18, WZ + 0.03), 0.15, 0.018, 0.0, math.pi, 12, tone=0.6)
    bar(b, (1.86, 1.18, WZ + 0.03), (2.18, 1.18, WZ + 0.03), 0.006, 0.03, tone=0.75)
    nail(b, (2.02, 1.33, WZ + 0.05), (0, 0, -1), 0.06)


# stores ------------------------------------------------------------------------------------------
def charcoal(b):
    """A boarded bin, open towards the fire, and what has spilt out of it."""
    x0, x1, z0, z1 = -4.56, -3.62, 0.80, 1.78
    b.col_box(x0, x1 + 0.05, -0.6, 0.66, z0, z1)
    for x, z in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)):
        bar(b, (x, -0.2, z), (x, 0.80 + b.rng.uniform(-0.04, 0.02), z), 0.09, 0.09, "beam", up=(0, 0, 1), bevel=0.012, tone=0.35, grime=0.6)
    for (ax, az), (cx, cz), tall in (((x0, z0), (x1, z0), 4), ((x0, z0), (x0, z1), 4), ((x0, z1), (x1, z1), 3), ((x1, z0), (x1, z1), 1)):
        for i in range(tall):
            y = 0.085 + i * 0.168
            out = Vector((cz - az, 0, ax - cx)).normalized() * 0.0
            bar(b, Vector((ax, y, az)) + out, Vector((cx, y + b.rng.uniform(-0.008, 0.008), cz)) + out, 0.158, 0.032, "boards",
                up=(1, 0, 0) if ax == cx else (0, 0, 1), bevel=0.006, tone=b.tone(0.14, 0.34), grime=0.55)
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    mound(b, (cx - 0.08, 0.02, cz - 0.04), 0.5, 0.52, 0.56, "coal", n=16, tone=0.4)
    mound(b, (x1 - 0.02, 0.004, cz + 0.02), 0.55, 0.46, 0.2, "coal", n=16, tone=0.38)
    if b.lod:
        return

    def heap_h(x, z):
        a = max(0.0, 1 - math.hypot((x - cx + 0.08) / 0.5, (z - cz + 0.04) / 0.52))
        c = max(0.0, 1 - math.hypot((x - x1 + 0.02) / 0.55, (z - cz - 0.02) / 0.46))
        return max(0.02 + 0.56 * math.sin(a * math.pi / 2), 0.004 + 0.2 * math.sin(c * math.pi / 2))

    for _ in range(330):
        a, q = b.rng.uniform(0, math.tau), math.sqrt(b.rng.random())
        x, z = cx - 0.08 + math.cos(a) * q * 0.44, cz + math.sin(a) * q * 0.45
        chip(b, (x, heap_h(x, z) + 0.022, z), b.rng.uniform(0.026, 0.055), tone=b.tone(0.3, 0.6))
    for _ in range(150):  # the spill
        x = x1 + abs(b.rng.gauss(0, 0.3)) - 0.1
        z = cz + b.rng.gauss(0, 0.28)
        r = b.rng.uniform(0.012, 0.04) * (1.2 - min(x - x1, 0.7))
        if x > x1 + 0.75 or not 0.45 < z < 2.15:
            continue
        chip(b, (x, heap_h(x, z) + r * 0.4, z), r)
    for _ in range(700):
        x = x1 + b.rng.gauss(0.12, 0.34)
        z = cz + b.rng.gauss(0, 0.45)
        if x < x1 - 0.06 or z < 0.42 or x > -2.6:
            continue
        crumb(b, (x, heap_h(x, z) - 0.002, z), b.rng.uniform(0.004, 0.016))
    # the coal shovel stuck in the heap and a basket of charcoal by the fire
    tube(b, [(-3.62, 0.22, 1.45), (-3.50, 0.95, 1.74)], 0.019, 6, "plank", tone=0.55)
    tube(b, [(-3.52, 0.93, 1.69), (-3.48, 0.96, 1.79)], 0.015, 6, "plank", tone=0.55)
    slab_(b, [(-0.10, 0), (0.10, 0), (0.12, 0.26), (-0.12, 0.26)], 0.012, "iron", (-3.66, -0.02, 1.36), (1, 0, -0.35), (0.14, 0.93, 0.35), tone=0.4)


def basket(b, c, r=0.22, h=0.26):
    """Woven withies full of charcoal."""
    c = Vector(c)
    n = 18
    staves(b, c, [(r * 0.75, 0), (r * 0.95, h * 0.55), (r, h)], n, 0.35, mat="straw")
    for i in range(7):
        y = h * (i + 0.5) / 7
        rr = r * (0.75 + 0.25 * min(1, y / (h * 0.6)))
        pts = [c + Vector((math.cos(math.tau * k / n) * (rr + (0.009 if (k + i) % 2 else -0.001)), y + b.rng.uniform(-0.004, 0.004), math.sin(math.tau * k / n) * (rr + (0.009 if (k + i) % 2 else -0.001)))) for k in range(n)]
        tube(b, pts + pts[:2], 0.009, 3, "straw", tone=b.tone(0.15, 0.3), grime=0.6, caps=(False, False))
    tube(b, [c + Vector((math.cos(math.tau * k / n) * r, h + 0.004, math.sin(math.tau * k / n) * r)) for k in range(n + 1)], 0.015, 5, "straw", tone=0.3, caps=(False, False))
    mound(b, c + Vector((0, h - 0.07, 0)), r * 0.9, r * 0.9, 0.09, "coal", n=12)
    for _ in range(34):
        a, q = b.rng.uniform(0, math.tau), math.sqrt(b.rng.random()) * r * 0.8
        chip(b, c + Vector((math.cos(a) * q, h - 0.05 + 0.08 * (1 - q / r), math.sin(a) * q)), b.rng.uniform(0.02, 0.04))


def slack_tub(b):
    """The barrel of water by the anvil, and the bosh against the end of the hearth."""
    c = Vector((-0.92, 0, 0.50))
    r, h = 0.25, 0.62
    b.col_box(c.x - r, c.x + r, -0.6, h, c.z - r, c.z + r)
    n = 18 if b.lod == 0 else 8
    prof = [(r * 0.90, -0.03), (r * 1.02, h * 0.3), (r * 1.05, h * 0.55), (r, h)]
    staves(b, c, prof if b.lod == 0 else [prof[0], prof[2], prof[3]], n, 0.32, t=0.028)
    water(b, c + Vector((0, h - 0.075, 0)), r - 0.026, n)
    if b.lod < 2:
        for y in (0.07, 0.20, 0.46, 0.575):
            q = next(r0 + (r1 - r0) * (y - y0) / (y1 - y0) for (r0, y0), (r1, y1) in zip(prof, prof[1:]) if y0 <= y <= y1)
            lathe(b, c, [(q - 0.003, y - 0.022), (q + 0.009, y - 0.015), (q + 0.009, y + 0.015), (q - 0.003, y + 0.022)], n, "iron", smooth=False, caps=(False, False), tone=0.42)
    if b.lod == 0:
        tongs(b, c + Vector((0.20, h + 0.20, -0.12)), (-0.33, -1, 0.14), (0, 0, 1), 0.55, "round")
    # the bosh: a plank trough for wetting the fire and cooling tongs
    x0, x1, z0, z1, top = -1.085, -0.76, -0.93, -0.22, 0.60
    b.col_box(x0, x1, -0.6, top, z0, z1)
    for x in (x0 + 0.02, x1 - 0.02):
        bar(b, (x, 0.34, z0), (x, 0.34, z1), 0.24, 0.035, "boards", up=(1, 0, 0), tone=b.tone(0.1, 0.3), grime=0.55)
        bar(b, (x, 0.53, z0), (x, 0.53, z1), 0.135, 0.035, "boards", up=(1, 0, 0), tone=b.tone(0.1, 0.3), grime=0.6)
    for z in (z0 + 0.035, z1 - 0.035):
        block(b, ((x0 + x1) / 2, 0.41, z), (x1 - x0 - 0.04, 0.37, 0.035), "boards", bevel=0.006, tone=0.3, grime=0.6)
        for x in (x0 + 0.05, x1 - 0.05):
            bar(b, (x, -0.1, z), (x, 0.23, z), 0.08, 0.08, "beam", up=(0, 0, 1), tone=0.3, grime=0.6)
        if b.lod == 0:
            bar(b, (x0 - 0.008, 0.47, z), (x1 + 0.008, 0.47, z), 0.02, 0.03, tone=0.4, up=(0, 1, 0))
    block(b, ((x0 + x1) / 2, 0.24, (z0 + z1) / 2), (x1 - x0 - 0.05, 0.03, z1 - z0 - 0.08), "boards", bevel=0.004, tone=0.25, grime=0.5)
    pool(b, [(x0 + 0.037, 0.535, z0 + 0.05), (x1 - 0.037, 0.535, z0 + 0.05), (x1 - 0.037, 0.535, z1 - 0.05), (x0 + 0.037, 0.535, z1 - 0.05)])
    if b.lod == 0:  # a ladle and a swab of straw for damping the fire
        tube(b, [(-0.84, 0.60, -0.30), (-1.0, 0.62, -0.66)], 0.011, 6, "plank", tone=0.6)
        lathe(b, (-0.83, 0.585, -0.27), [(0.02, -0.03), (0.052, -0.005), (0.056, 0.012), (0.048, 0.012), (0.018, -0.018)], 10, "iron", caps=(True, False), tone=0.5)
        for _ in range(46):
            p = Vector((-0.93 + b.rng.gauss(0, 0.015), 0.66, -0.82))
            tube(b, [p, p + Vector((b.rng.uniform(-0.04, 0.05), -b.rng.uniform(0.06, 0.13), b.rng.uniform(-0.03, 0.06)))], [0.004, 0.0015], 3, "straw", tone=b.tone(0.2, 0.35), grime=0.6, caps=(False, False))
        tube(b, [(-0.93, 0.64, -0.82), (-0.99, 0.80, -0.92)], 0.014, 6, "plank", tone=0.45)


def stock(b):
    """Bars in a low rack under the window, long rods stood in the corner, and the scrap heap."""
    b.col_box(3.30, 4.45, -0.6, 0.80, -1.1, -0.62)
    for x in (3.40, 4.12):
        bar(b, (x, -0.1, WZ + 0.06), (x, 0.86, WZ + 0.06), 0.08, 0.08, "beam", up=(0, 0, 1), tone=0.35, grime=0.8)
        for y in (0.24, 0.50, 0.76):
            bar(b, (x, y, WZ + 0.06), (x, y + 0.012, WZ + 0.42), 0.055, 0.055, "beam", up=(0, 1, 0), tone=0.4, grime=0.75)
    if b.lod == 2:
        return
    for y in (0.24, 0.50, 0.76):
        z = WZ + 0.13
        while z < WZ + 0.39:
            r = b.rng.uniform(0.009, 0.019)
            a, c = 3.26 + b.rng.uniform(-0.06, 0.08), 4.28 + b.rng.uniform(-0.12, 0.14)
            sides = 4 if b.rng.random() < 0.55 else 7
            tube(b, [(a, y + 0.035 + r, z), (c, y + 0.045 + r, z + b.rng.uniform(-0.02, 0.02))], r, sides if b.lod == 0 else 4, tone=b.tone(0.22, 0.45),
                 grime=b.rng.uniform(0.7, 1.0))
            z += r * 2 + b.rng.uniform(0.006, 0.03)
    for i in range(16 if b.lod == 0 else 6):  # long rods in the corner
        x = 4.18 + (i % 6) * 0.045 + b.rng.uniform(-0.01, 0.01)
        z = -0.54 - (i // 6) * 0.04
        top = Vector((x + b.rng.uniform(-0.04, 0.06), b.rng.uniform(1.2, 1.85), WZ + 0.06 + b.rng.uniform(0, 0.08)))
        tube(b, [(x, 0.0, z - 0.1), top], b.rng.uniform(0.008, 0.015), 4 if i % 2 else 6, tone=b.tone(0.2, 0.5))
    if b.lod == 0:
        bar(b, (4.14, 1.30, WZ + 0.2), (4.48, 1.30, WZ + 0.2), 0.04, 0.02, up=(0, 1, 0), tone=0.45)


def scrap(b):
    """Broken things saved for their iron."""
    cx, cz = 3.98, 0.42
    b.col_box(3.55, 4.45, -0.6, 0.34, 0.02, 0.86)
    mound(b, (cx, -0.03, cz), 0.48, 0.42, 0.2, "iron", n=12, tone=0.3, grime=0.7, rough=0.5)
    if b.lod:
        return
    def p():
        a, q = b.rng.uniform(0, math.tau), math.sqrt(b.rng.random())
        return Vector((cx + math.cos(a) * q * 0.4, 0.04 + 0.2 * (1 - q) + b.rng.uniform(0, 0.06), cz + math.sin(a) * q * 0.36))

    for i in range(70):
        a = p()
        d = Vector((b.rng.uniform(-1, 1), b.rng.uniform(-0.35, 0.35), b.rng.uniform(-1, 1))).normalized()
        m = a + d * b.rng.uniform(0.08, 0.2)
        e = m + (d + Vector((b.rng.uniform(-0.8, 0.8), b.rng.uniform(-0.4, 0.6), b.rng.uniform(-0.8, 0.8)))).normalized() * b.rng.uniform(0.04, 0.16)
        for q in (m, e):
            q.y = max(q.y, 0.012)
        kind = b.rng.random()
        tn, gr = b.tone(0.35, 0.6), b.rng.uniform(0.35, 1.0)
        if kind < 0.45:
            tube(b, [a, m, e], b.rng.uniform(0.007, 0.016), 4, tone=tn, grime=gr)
        elif kind < 0.7:
            bar(b, a, m, b.rng.uniform(0.02, 0.055), b.rng.uniform(0.006, 0.012), tone=tn, grime=gr)
        elif kind < 0.82:
            shoe(b, a, d, d.orthogonal(), tone=tn, grime=gr)
        elif kind < 0.9:
            link(b, a, d, d.orthogonal(), 0.05, 0.008, tn)
        else:
            slab_(b, [(0, 0), (0.12, -0.03), (0.17, 0.04), (0.09, 0.11), (-0.01, 0.07)], 0.006, "iron", a, d, d.orthogonal(), tone=tn, grime=gr)
    # a broken hoop and a split pot on top
    pts = [Vector((cx - 0.05 + math.cos(t) * 0.27, 0.19 + math.cos(t) * 0.07, cz + math.sin(t) * 0.25)) for t in [4.9 * i / 16 for i in range(17)]]
    loft(b, [[q + Vector((0, 0.018, 0)), q + (q - Vector((cx, q.y, cz))).normalized() * 0.006, q - Vector((0, 0.018, 0)), q - (q - Vector((cx, q.y, cz))).normalized() * 0.006] for q in pts], "iron", smooth=False, tone=0.35, grime=0.7)
    lathe(b, (cx + 0.14, 0.17, cz - 0.1), [(0.03, -0.09), (0.10, -0.04), (0.11, 0.03), (0.085, 0.07), (0.098, 0.085), (0.08, 0.08), (0.095, 0.0)], 14, "iron", axis=(0.6, 0.8, 0.2), caps=(True, False), tone=0.3, grime=0.6)


def cauldron(b):
    """A copper-bellied iron pot with a patch half riveted on, tipped up to be got at."""
    c = Vector((3.62, 0.235, 0.0 - 0.20))
    c = Vector((3.55, 0.20, 0.02))
    axis = Vector((-0.45, 0.82, 0.35)).normalized()
    b.col_box(c.x - 0.24, c.x + 0.2, -0.6, 0.45, c.z - 0.22, c.z + 0.24)
    n = 18 if b.lod == 0 else 8
    lathe(b, c, [(0.04, -0.19), (0.14, -0.165), (0.215, -0.08), (0.23, 0.02), (0.20, 0.11), (0.185, 0.14), (0.215, 0.17)], n, "iron", axis=axis, caps=(True, False), tone=0.3, grime=0.6)
    lathe(b, c, [(0.215, 0.17), (0.20, 0.175), (0.17, 0.14), (0.215, 0.02), (0.17, -0.10), (0.001, -0.155)], n, "iron", axis=axis, caps=(False, False), inward=True, tone=0.15, grime=0.4)
    if b.lod:
        return
    e1 = Vector((1, 0, 0))
    e1 = (e1 - axis * axis.dot(e1)).normalized()
    e2 = axis.cross(e1)

    def on(a, h, r):
        return c + axis * h + (e1 * math.cos(a) + e2 * math.sin(a)) * r

    q = [on(1.0, -0.07, 0.226), on(1.55, -0.07, 0.226), on(1.55, 0.05, 0.234), on(1.0, 0.05, 0.234)]
    out = on(1.27, -0.01, 1.0) - c
    face_to(b, q, "iron", out, tone=0.75, grime=0.9)
    for a in (1.03, 1.16, 1.3, 1.44):
        for h in (-0.055, 0.035):
            p = on(a, h, 0.233)
            d = (p - c - axis * h).normalized()
            nail(b, p + d * 0.006, -d, 0.02, tone=0.85)
    for a in (2.6, 5.74):  # ears and a bail
        p = on(a, 0.155, 0.212)
        link(b, p, axis, p - c, 0.035, 0.009, 0.5)
    pts = [on(2.6, 0.17, 0.22), on(3.3, 0.04, 0.29), on(4.17, -0.02, 0.32), on(5.0, 0.04, 0.29), on(5.74, 0.17, 0.22)]
    tube(b, pts, 0.008, 5, tone=0.5)


def stool_and_things(b):
    # a three legged stool
    c = Vector((1.62, 0.44, 0.02))
    lathe(b, c, [(0.02, 0.0), (0.155, 0.0), (0.17, 0.018), (0.165, 0.052), (0.15, 0.058)], 14, "plank", wobble=0.03, smooth=False, caps=(False, True), tone=0.35, grime=0.75)
    for k in range(3):
        a = math.tau * k / 3 + 0.4
        tube(b, [c + Vector((math.cos(a) * 0.09, 0.01, math.sin(a) * 0.09)), c + Vector((math.cos(a) * 0.17, -0.445, math.sin(a) * 0.17))], [0.024, 0.019], 7 if b.lod == 0 else 4, "beam", tone=0.45)
    b.col_box(c.x - 0.15, c.x + 0.15, -0.6, 0.5, c.z - 0.15, c.z + 0.15)
    # sacks by the bin, a water pail, a second basket by the hearth
    bag(b, (-4.22, -0.02, 2.22), 0.23, 0.66, 0.05, 0.4, 0.2)
    bag(b, (-3.82, -0.02, 2.42), 0.21, 0.52, -0.14, 1.9, 0.12, grime=0.55)
    bag(b, (-4.28, -0.02, 2.66), 0.2, 0.46, 0.1, 3.0, 0.24, grime=0.65)
    b.col_box(-4.5, -3.6, -0.6, 0.55, 2.0, 2.85)
    if b.lod == 0:
        basket(b, (-1.38, 0.0, 0.62), 0.19, 0.24)
        bucket(b, (0.62, -0.01, -0.68), 0.155, 0.28, "water", handle=0.4)
        bucket(b, (-0.62, -0.01, -0.86), 0.14, 0.25, None, handle=1.9)
    b.col_box(-1.57, -1.19, -0.6, 0.28, 0.43, 0.81)


def apron(b):
    """The smith's leather apron and cap on pegs on the middle post, facing the anvil."""
    z = 3.63
    tube(b, [(0, 1.78, z + 0.02), (0, 1.80, z - 0.10)], 0.016, 7, "plank", tone=0.45)
    nx, ny = 8 if b.lod == 0 else 3, 12 if b.lod == 0 else 3
    rows = []
    for j in range(ny + 1):
        f = j / ny
        y = 1.62 - f * 0.86
        half = 0.11 + 0.17 * smooth_(0.12, 0.42, f) - 0.02 * f
        row = []
        for i in range(nx + 1):
            u = i / nx * 2 - 1
            fold = 0.028 * math.sin(u * 6.5 + 0.6) * smooth_(0.05, 0.6, f) + 0.012 * noise.noise(Vector((u * 3, f * 6, 2)))
            row.append(Vector((u * half, y + 0.015 * noise.noise(Vector((u * 2, f * 9, 0))) - 0.05 * u * u * (j == ny), z - 0.055 - fold)))
        rows.append(row)

    def grime_(p):
        return 0.7 + 0.45 * max(0.0, noise.noise(p * 5) + 0.25) - 0.3 * smooth_(1.0, 0.75, p.y)

    loft(b, rows, "leather", smooth=True, closed=False, caps=(False, False), tone=0.95, grime=grime_, way=(0, 0, -1))
    back = [[p + Vector((0, 0, 0.022)) for p in row] for row in rows]
    loft(b, back, "leather", smooth=True, closed=False, caps=(False, False), tone=0.35, grime=0.5, way=(0, 0, 1))
    for edge, out in ((([r[0] for r in rows], [r[0] for r in back]), (-1, 0, 0)), (([r[-1] for r in rows], [r[-1] for r in back]), (1, 0, 0)),
                      ((rows[-1], back[-1]), (0, -1, 0)), ((rows[0], back[0]), (0, 1, 0))):
        loft(b, list(edge), "leather", smooth=False, closed=False, caps=(False, False), tone=0.3, grime=0.55, way=out)
    # the straps
    for s in (-1, 1):
        tube(b, [(s * 0.105, 1.615, z - 0.06), (s * 0.05, 1.73, z - 0.07), (0, 1.80, z - 0.075)], 0.012, 4, "leather", squash=0.35, tone=0.4)
        tube(b, [(s * 0.25, 1.23, z - 0.065), (s * 0.29, 1.02, z - 0.05), (s * 0.24, 0.86, z - 0.075)], 0.011, 4, "leather", squash=0.35, tone=0.4)
    if b.lod:
        return
    pocket = [[Vector((-0.15 + 0.30 * i / 4, 1.12 - 0.17 * j / 2, z - 0.10 - 0.008 * math.sin(i * 1.7) - 0.012 * (j == 1))) for i in range(5)] for j in range(3)]
    loft(b, pocket, "leather", smooth=True, closed=False, caps=(False, False), tone=0.75, grime=0.8, way=(0, 0, -1))
    loft(b, [[p + Vector((0, 0, 0.0008)) for p in r] for r in pocket], "leather", smooth=True, closed=False, caps=(False, False), tone=0.3, grime=0.5, way=(0, 0, 1))
    # the cap on its own peg on the side of the post
    tube(b, [(-0.09, 1.93, 3.75), (-0.21, 1.945, 3.72)], 0.013, 6, "plank", tone=0.45)
    lathe(b, (-0.215, 1.91, 3.71), [(0.115, -0.035), (0.11, 0.0), (0.095, 0.05), (0.055, 0.09), (0.008, 0.105)], 14, "leather", axis=(-0.3, 1, -0.2), caps=(False, False), tone=0.5, grime=0.6)
    lathe(b, (-0.215, 1.91, 3.71), [(0.1148, -0.0348), (0.09, 0.045), (0.008, 0.095)], 14, "leather", axis=(-0.3, 1, -0.2), caps=(False, False), inward=True, tone=0.15, grime=0.3)


def hanging(b):
    """A beam across from post to beam with chain, hooks, work and a lantern hung from it."""
    y, z = 2.56, 1.75
    bar(b, (-0.05, y, z), (4.45, y, z), 0.11, 0.12, "beam", bevel=0.016, tone=0.35, grime=0.6)
    if b.lod == 2:
        return
    bot = y - 0.06

    def s_hook(x, yy, zz, drop=0.11):
        tube(b, [(x + 0.022, yy - 0.01, zz), (x + 0.018, yy + 0.018, zz), (x - 0.012, yy + 0.014, zz), (x, yy - drop * 0.4, zz),
                 (x + 0.004, yy - drop * 0.75, zz), (x + 0.022, yy - drop, zz), (x + 0.038, yy - drop * 0.75, zz)], 0.0065, 5, tone=0.55)

    # over the beam and down: a heavy chain with a hook
    chain(b, [(1.05, y + 0.07, z - 0.08), (1.05, 2.0, z - 0.085), (1.06, 1.72, z - 0.08)], size=0.038, wire=0.0075)
    chain(b, [(1.05, y + 0.07, z - 0.08), (1.05, y + 0.07, z + 0.08), (1.05, 2.22, z + 0.085)], size=0.038, wire=0.0075)
    tube(b, [(1.06, 1.73, z - 0.08), (1.06, 1.64, z - 0.08), (1.085, 1.585, z - 0.08), (1.125, 1.60, z - 0.08), (1.13, 1.645, z - 0.08)], [0.011, 0.011, 0.01, 0.009, 0.005], 6, tone=0.6)
    # hooks of horseshoes, a coil of chain, sickles and two pans waiting
    if b.lod:
        chain(b, [(1.05, y, z - 0.08), (1.06, 1.64, z - 0.08)])
        for x in (1.55, 3.95):
            shoe(b, (x, bot - 0.2, z), (1, 0, 0), (0, 1, 0), r=0.08)
        lathe(b, (3.30, 2.07, z), [(0.09, -0.11), (0.09, 0.09), (0.01, 0.17)], 6, "iron", tone=0.4)
        return
    for x, count in ((1.55, 9), (1.82, 7), (3.95, 8)):
        nail(b, (x, bot, z), (0, -1, 0), 0.02)
        s_hook(x, bot - 0.015, z, 0.10)
        if b.lod:
            count = count // 2
        for i in range(count):
            a = b.rng.uniform(-0.5, 0.5)
            u = Vector((math.cos(a), 0, math.sin(a)))
            shoe(b, (x + 0.012 + b.rng.uniform(-0.01, 0.01), bot - 0.185 - i * 0.012, z + (i - count / 2) * 0.008), u, (0, 1, 0), tone=b.tone(0.2, 0.6))
    s_hook(2.18, bot, z, 0.12)
    n = 3 if b.lod == 0 else 1
    for i in range(n):
        pts = [(2.20 + math.sin(t) * (0.10 + 0.012 * i), bot - 0.27 + math.cos(t) * (0.17 + 0.008 * i), z + (i - 1) * 0.022) for t in [math.tau * k / 14 for k in range(15)]]
        chain(b, pts, size=0.028, wire=0.0055, tone=b.tone(0.1, 0.55))
    for i, x in enumerate((2.62, 2.78)):
        s_hook(x, bot, z, 0.08)
        sickle(b, (x + 0.02, bot - 0.075, z + 0.01 * i), 0.15, 0.1, plane=((0.9, 0, 0.44), (0, 1, 0)))
    # the lantern: an iron frame round panes of horn, a candle lit behind them
    lx = 3.30
    chain(b, [(lx, bot, z), (lx, 2.24, z)], size=0.022, wire=0.0042)
    cy = 2.07
    lathe(b, (lx, cy, z), [(0.012, 0.17), (0.03, 0.15), (0.105, 0.095), (0.10, 0.085)], 8, "iron", caps=(True, False), smooth=False, tone=0.4)
    lathe(b, (lx, cy, z), [(0.09, -0.12), (0.105, -0.105), (0.10, -0.085)], 8, "iron", caps=(True, True), smooth=False, tone=0.4)
    for k in range(6):
        a0, a1 = math.tau * k / 6, math.tau * (k + 1) / 6
        p = lambda a, yy, r=0.08: Vector((lx + math.cos(a) * r, yy, z + math.sin(a) * r))
        q = [p(a0, cy - 0.09), p(a1, cy - 0.09), p(a1, cy + 0.09), p(a0, cy + 0.09)]
        uv = square(3, 0)
        uv = [(uv[0][0] + 0.06, uv[0][1] + 0.06), (uv[1][0] - 0.06, uv[1][1] + 0.06), (uv[2][0] - 0.06, uv[2][1] - 0.06), (uv[3][0] + 0.06, uv[3][1] - 0.06)]
        face_to(b, q, "painted", (math.cos((a0 + a1) / 2), 0, math.sin((a0 + a1) / 2)), tone=0.55, glow=0.34, uv=uv)
        if b.lod == 0:
            tube(b, [p(a0, cy - 0.095, 0.085), p(a0, cy + 0.095, 0.085)], 0.006, 4, tone=0.45)
    # two strings of rings and a ladle from the front beam
    zf, yf = 3.74, 2.60
    for x, what in ((1.0, "ladle"), (2.1, "rings"), (2.5, "hoop"), (-1.6, "shoes"), (-2.7, "hook")):
        if what == "ladle":
            s_hook(x, yf, zf, 0.1)
            tube(b, [(x + 0.015, yf - 0.08, zf), (x + 0.02, yf - 0.48, zf)], 0.008, 4, tone=0.55)
            lathe(b, (x + 0.02, yf - 0.53, zf), [(0.02, -0.03), (0.062, 0.0), (0.066, 0.02), (0.055, 0.018), (0.015, -0.015)], 10, "iron", axis=(0.8, 0.5, -0.3), caps=(True, False), tone=0.45)
        elif what == "rings":
            s_hook(x, yf, zf, 0.1)
            for i in range(5):
                c = Vector((x + 0.015, yf - 0.16 - i * 0.008, zf + i * 0.012 - 0.02))
                pts = [c + Vector((math.cos(t) * 0.075, math.sin(t) * 0.075, 0)) for t in [math.tau * k / 14 for k in range(15)]]
                tube(b, pts, 0.008, 4, tone=b.tone(0.2, 0.55), caps=(False, False))
        elif what == "hoop":
            s_hook(x, yf, zf, 0.1)
            c = Vector((x + 0.02, yf - 0.24, zf))
            pts = [c + Vector((math.cos(t) * 0.15, math.sin(t) * 0.15, 0)) for t in [math.tau * k / 18 for k in range(19)]]
            tube(b, pts, 0.011, 4, tone=0.35, caps=(False, False))
        elif what == "shoes":
            s_hook(x, yf, zf, 0.1)
            for i in range(9 if b.lod == 0 else 4):
                shoe(b, (x + 0.015 + b.rng.uniform(-0.01, 0.01), yf - 0.185 - i * 0.012, zf + (i - 4) * 0.008), (1, 0, b.rng.uniform(-0.4, 0.4)), (0, 1, 0), tone=b.tone(0.2, 0.6))
        else:
            chain(b, [(x, yf, zf), (x, yf - 0.55, zf)], size=0.032, wire=0.0065)
            s_hook(x, yf - 0.57, zf, 0.12)


def yard_iron(b):
    """A cart wheel waiting for its tyre, the new tyre, a ploughshare and coulter, chain on the floor, a broom."""
    # the wheel leans against the front right post from inside
    hub = Vector((3.99, 0.565, 3.42))
    U = Vector((0.26, 0, 0.97)).normalized()
    N = Vector((0.97, 0.0, -0.26)).normalized()
    W = (Vector((0, 1, 0)) + N * 0.16).normalized()
    N = U.cross(W).normalized()

    def circle(c, r0, r1, t, mat, tone, n, grime=0.8):
        rings = []
        for k in range(n + 1):
            a = math.tau * k / n
            d = U * math.cos(a) + W * math.sin(a)
            rings.append([c + d * r0 - N * t, c + d * r1 - N * t, c + d * r1 + N * t, c + d * r0 + N * t])
        loft(b, rings, mat, smooth=False, caps=(False, False), tone=tone, grime=grime)

    n = 28 if b.lod == 0 else 10
    circle(hub, 0.47, 0.55, 0.033, "beam", 0.45, n)
    if b.lod < 2:
        for k in range(10 if b.lod == 0 else 5):
            a = math.tau * k / (10 if b.lod == 0 else 5) + 0.2
            d = U * math.cos(a) + W * math.sin(a)
            tube(b, [hub + d * 0.09, hub + d * 0.48], [0.028, 0.022], 6 if b.lod == 0 else 4, "beam", tone=b.tone(0.1, 0.45))
        lathe(b, hub, [(0.05, -0.13), (0.085, -0.10), (0.11, -0.02), (0.11, 0.04), (0.08, 0.11), (0.055, 0.13)], 14 if b.lod == 0 else 8, "beam", axis=N, tone=0.35, grime=0.8)
        for h in (-0.095, 0.085):
            lathe(b, hub, [(0.096, h - 0.012), (0.102, h), (0.096, h + 0.012)], 14 if b.lod == 0 else 8, "iron", axis=N, caps=(False, False), tone=0.45)
        # the tyre, leaning on the wheel
        circle(hub - N * 0.11 + Vector((0, 0.012, -0.06)), 0.548, 0.562, 0.032, "iron", 0.55, n, 0.9)
    b.col_box(3.78, 4.2, -0.6, 1.1, 2.85, 3.62)
    if b.lod == 2:
        return
    # ploughshare and coulter by the bench
    slab_(b, [(0, -0.02), (0.14, -0.13), (0.42, 0.0), (0.12, 0.10), (0.0, 0.07)], 0.022, "iron", (0.80, 0.022, -0.30), (0.95, 0, 0.3), (-0.3, 0, 0.95), tone=0.55)
    tube(b, [(0.80, 0.035, -0.28), (0.74, 0.05, -0.31), (0.66, 0.045, -0.33)], [0.04, 0.032, 0.028], 6, tone=0.45)
    if b.lod == 0:
        slab_(b, [(0, -0.025), (0.34, -0.035), (0.55, 0.045), (0.3, 0.025), (0, 0.025)], 0.014, "iron", (0.82, 0.011, -0.04), (1, 0, -0.1), (0.1, 0, 1), tone=0.42)
        # a heap of chain on the floor
        pts = []
        for i in range(70):
            t = i * 0.42
            r = 0.16 - i * 0.0012
            pts.append((2.35 + math.cos(t) * r + b.rng.uniform(-0.02, 0.02), 0.012 + 0.0016 * i * (i < 45), -0.20 + math.sin(t) * r * 0.8 + b.rng.uniform(-0.02, 0.02)))
        chain(b, pts + [(2.6, 0.012, -0.10), (2.85, 0.012, -0.22)], size=0.028, wire=0.0058)
        # horseshoes dropped by the anvil and on the floor by the rack
        for x, z in ((0.34, 1.05), (0.42, 1.22), (3.15, -0.35), (-1.0, 1.55), (0.38, 1.12)):
            a = b.rng.uniform(0, math.tau)
            shoe(b, (x, 0.011, z), (math.cos(a), 0, math.sin(a)), (-math.sin(a), 0, math.cos(a)), tone=b.tone(0.2, 0.55))
    # a birch broom leaning on the wall between hearth and door
    top = Vector((-0.50, 1.38, -1.06))
    foot = Vector((-0.62, 0.34, -0.80))
    tube(b, [top, foot], 0.017, 7 if b.lod == 0 else 4, "plank", tone=0.45)
    way = (foot - top).normalized()
    if b.lod == 0:
        for i in range(135):
            a, q = b.rng.uniform(0, math.tau), math.sqrt(b.rng.random())
            s = way.orthogonal().normalized()
            s = Matrix.Rotation(a, 3, way) @ s
            p = foot - way * b.rng.uniform(0.0, 0.08) + s * q * 0.028
            end = foot + way * b.rng.uniform(0.2, 0.36) + s * q * 0.15
            end.y = max(end.y, 0.008)
            tube(b, [p, p.lerp(end, 0.5) + s * 0.012, end], [0.005, 0.0035, 0.0012], 3, "beam", tone=b.tone(0.25, 0.55), caps=(False, False))
        for h in (0.0, 0.05):
            lathe(b, foot - way * h, [(0.036, -0.008), (0.042, 0.0), (0.036, 0.008)], 10, "straw", axis=way, caps=(False, False), tone=0.35)
    else:
        tube(b, [foot, foot + way * 0.33], [0.035, 0.13], 5, "beam", tone=0.5)


def trial_marks(b):
    """Where stamps and irons have been tried out on the door, burnt black."""
    z = WZ - 0.0725

    def stroke_(p, q, w=0.009):
        p, q = Vector((p[0], p[1], z)), Vector((q[0], q[1], z))
        s = (q - p).cross(Vector((0, 0, 1))).normalized() * w / 2
        face_to(b, [p - s, q - s, q + s, p + s], "coal", (0, 0, 1), tone=b.tone(0.1, 0.12), grime=b.rng.uniform(0.05, 0.3))

    def path(pts, w=0.009):
        for p, q in zip(pts, pts[1:]):
            stroke_(p, q, w)

    def horseshoe(x, y, r, turn):
        path([(x + math.cos(turn - 0.7 + 4.5 * i / 9) * r, y + math.sin(turn - 0.7 + 4.5 * i / 9) * r) for i in range(10)], 0.013)

    horseshoe(-0.14, 1.52, 0.05, 0.2)
    horseshoe(-0.09, 1.38, 0.035, 2.9)
    horseshoe(0.52, 1.60, 0.042, -0.4)
    # a cross in a ring, a hook mark, letters, tallies
    path([(0.42 + math.cos(math.tau * i / 12) * 0.045, 1.34 + math.sin(math.tau * i / 12) * 0.045) for i in range(13)])
    path([(0.42, 1.30), (0.42, 1.38)])
    path([(0.38, 1.34), (0.46, 1.34)])
    path([(0.10, 1.24), (0.10, 1.34), (0.15, 1.30), (0.10, 1.27), (0.16, 1.23)])
    path([(0.22, 1.23), (0.25, 1.33), (0.28, 1.23)])
    path([(0.23, 1.265), (0.27, 1.265)])
    for i in range(7):
        x = -0.24 + i * 0.022 + b.rng.uniform(-0.004, 0.004)
        stroke_((x, 1.13 + b.rng.uniform(-0.006, 0.006)), (x + 0.008, 1.22), 0.006)
    stroke_((-0.255, 1.14), (-0.09, 1.215), 0.006)
    path([(0.60, 1.13), (0.60, 1.23)], 0.008)
    path([(0.56, 1.19), (0.60, 1.23), (0.64, 1.19)], 0.008)
    path([(0.565, 1.15), (0.635, 1.15)], 0.008)
    for x, y, r in ((0.30, 1.52, 0.03), (-0.20, 0.82, 0.045), (0.55, 0.92, 0.035), (0.12, 1.58, 0.022)):  # scorches
        pts = [(x + math.cos(math.tau * i / 8) * r * b.rng.uniform(0.5, 1.2), y + math.sin(math.tau * i / 8) * r * b.rng.uniform(0.5, 1.4), z - 0.0005) for i in range(8)]
        face_to(b, pts, "coal", (0, 0, 1), tone=0.2, grime=0.3)


def litter(b):
    """The floor trodden black: hammer scale round the anvil, cinders before the fire, dust round the bin."""
    def blot(x, z, r, mat, tone, grime, y):
        pts = [(x + math.cos(math.tau * i / 7) * r * b.rng.uniform(0.35, 1.3), y, z + math.sin(math.tau * i / 7) * r * b.rng.uniform(0.35, 1.3)) for i in range(7)]
        face_to(b, pts, mat, (0, 1, 0), tone=tone, grime=grime)

    def clear(x, z):
        if -4.05 < x < -1.1 and -1.0 < z < 0.3:
            return False
        if math.hypot(x - ANVIL[0], z - ANVIL[1]) < 0.3:
            return False
        return z > -1.05

    # where: centre, spread, blots, scale flakes, cinders
    spots = (((-0.25, 1.30), (0.42, 0.40), 90, 600, 90), ((-2.35, 0.62), (0.55, 0.22), 34, 120, 110), ((-3.15, 1.35), (0.40, 0.42), 30, 0, 80),
             ((-0.75, 0.55), (0.3, 0.25), 16, 120, 30), ((2.0, -0.18), (0.55, 0.2), 14, 130, 20), ((3.35, 2.55), (0.3, 0.2), 8, 40, 0))
    for i, ((cx, cz), (sx, sz), blots, flakes, cinders) in enumerate(spots):
        for k in range(blots):
            x, z = b.rng.gauss(cx, sx), b.rng.gauss(cz, sz)
            if not clear(x, z):
                continue
            blot(x, z, b.rng.uniform(0.02, 0.085), "coal", b.tone(0.2, 0.35), b.rng.uniform(0.25, 0.8), 0.004 + 0.00004 * k + 0.0005 * i)
        for _ in range(flakes):
            x, z = b.rng.gauss(cx, sx), b.rng.gauss(cz, sz)
            if not clear(x, z):
                continue
            a, r = b.rng.uniform(0, math.tau), b.rng.uniform(0.004, 0.013)
            y = 0.009 + b.rng.random() * 0.004
            pts = [(x + math.cos(a + k) * r * q, y + b.rng.uniform(-0.002, 0.002), z + math.sin(a + k) * r * q) for k, q in ((0, 1.2), (2.2, 0.8), (4.1, 0.9))]
            face_to(b, pts, "iron", (0, 1, 0), tone=b.tone(0.25, 0.5), grime=b.rng.uniform(0.5, 1.0))
        for _ in range(cinders):
            x, z = b.rng.gauss(cx, sx), b.rng.gauss(cz, sz)
            if clear(x, z):
                crumb(b, (x, 0.003, z), b.rng.uniform(0.006, 0.018))
    for _ in range(60):  # offcuts
        x, z = b.rng.gauss(-0.25, 0.55), b.rng.gauss(1.35, 0.5)
        if clear(x, z):
            a, ln = b.rng.uniform(0, math.tau), b.rng.uniform(0.02, 0.07)
            tube(b, [(x, 0.01, z), (x + math.cos(a) * ln, 0.01, z + math.sin(a) * ln)], 0.006, 4, tone=b.tone(0.2, 0.55))


def grind_frame(b):
    """The oak stand of the grindstone: trough, seat and treadle. The wheel is its own kit."""
    ax, ay, az = AXLE
    b.col_box(2.14, 3.52, -0.6, 0.76, az - 0.27, az + 0.27)
    b.col_box(ax - 0.40, ax + 0.40, -0.6, ay + 0.41, az - 0.08, az + 0.08)
    for s in (-1, 1):
        z = az + s * 0.19
        bar(b, (2.16, ay - 0.075, z), (3.52, ay - 0.075, z), 0.085, 0.105, "beam", bevel=0.014, tone=0.42, grime=0.8)
        for x, lean in ((2.34, -0.09), (3.38, 0.09)):
            bar(b, (x + lean, -0.12, z + s * 0.07), (x, ay - 0.12, z), 0.085, 0.085, "beam", up=(0, 0, 1), bevel=0.012, tone=0.36, grime=0.75)
        if b.lod == 0:  # bearing blocks and their pegs
            block(b, (ax, ay + 0.005, z), (0.13, 0.06, 0.09), "beam", bevel=0.012, tone=0.3, grime=0.6)
            for dx in (-0.05, 0.05):
                tube(b, [(ax + dx, ay + 0.02, z), (ax + dx, ay + 0.055, z)], 0.012, 6, "plank", tone=0.45)
            for x in (2.34, 3.38):
                tube(b, [(x, ay - 0.075, z + s * 0.03), (x, ay - 0.075, z + s * 0.062)], 0.014, 6, "plank", tone=0.5)
    for x, y in ((2.28, 0.22), (3.44, 0.22), (2.20, ay - 0.09)):
        bar(b, (x, y, az - 0.23), (x, y, az + 0.23), 0.07, 0.06, "beam", bevel=0.01, tone=0.35, grime=0.7)
    # the seat: a thick board worn pale
    block(b, (2.30, ay - 0.0, az), (0.30, 0.05, 0.40), "plank", bevel=0.016, tone=0.55, grime=0.85)
    # the trough under the stone, half full
    x0, x1, z0, z1, y0, y1 = ax - 0.36, ax + 0.36, az - 0.135, az + 0.135, 0.20, 0.40
    for z in (z0 + 0.016, z1 - 0.016):
        bar(b, (x0, (y0 + y1) / 2, z), (x1, (y0 + y1) / 2, z), 0.032, y1 - y0, "boards", up=(0, 1, 0), bevel=0.008, tone=0.3, grime=0.6)
    for x in (x0 + 0.016, x1 - 0.016):
        block(b, (x, (y0 + y1) / 2, az), (0.032, y1 - y0, z1 - z0 - 0.064), "boards", bevel=0.006, tone=0.25, grime=0.55)
    block(b, (ax, y0 + 0.016, az), (x1 - x0 - 0.05, 0.03, z1 - z0 - 0.05), "boards", bevel=0.004, tone=0.2, grime=0.5)
    pool(b, [(x0 + 0.032, 0.355, z0 + 0.032), (x1 - 0.032, 0.355, z0 + 0.032), (x1 - 0.032, 0.355, z1 - 0.032), (x0 + 0.032, 0.355, z1 - 0.032)])
    if b.lod == 0:
        for x in (x0 + 0.1, x1 - 0.1):
            bar(b, (x, y0 - 0.012, z0 - 0.06), (x, y0 - 0.012, z1 + 0.06), 0.05, 0.025, "beam", tone=0.3, grime=0.6)
            for s in (-1, 1):
                bar(b, (x, y0 - 0.02, az + s * 0.17), (x, ay - 0.12, az + s * 0.2), 0.035, 0.025, "beam", up=(0, 0, 1), tone=0.3, grime=0.6)
    # the treadle, hinged at the seat end, with its cord up to the crank
    bar(b, (2.22, 0.12, az + 0.33), (3.06, 0.06, az + 0.33), 0.09, 0.03, "plank", bevel=0.008, tone=0.55, grime=0.8)
    tube(b, [(2.26, 0.12, az + 0.22), (2.26, 0.12, az + 0.40)], 0.016, 6, "plank", tone=0.4)
    if b.lod == 0:
        bucket(b, (3.66, -0.01, az - 0.36), 0.13, 0.22, "water", handle=1.2)
        # blades waiting to be ground, leaning on the frame
        scythe(b, (2.30, 0.10, az - 0.34), (0.93, 0.36, 0), (-0.36, 0.93, 0), 0.62)
        sickle(b, (3.30, 0.34, az - 0.27), 0.14, 0.3)


def smithy_yard(b):
    """Anvil, bench, tools, stores: what forty years of work leave about."""
    if b.lod == 2:
        ax, az = ANVIL
        turned(b, (ax, 0, az), [(0.33, -0.2), (0.26, 0.55)], 6, "beam", tone=0.45)
        b.box((ax - 0.45, 0.66, az - 0.08), (ax + 0.27, 0.82, az + 0.08), "iron", skip=("-y",), tone=0.5)
        bench(b)
        return
    anvil(b)
    bench(b)
    toolwall(b)
    charcoal(b)
    slack_tub(b)
    stock(b)
    scrap(b)
    cauldron(b)
    stool_and_things(b)
    apron(b)
    hanging(b)
    yard_iron(b)
    grind_frame(b)
    if b.lod == 0:
        trial_marks(b)
        litter(b)


def soot(b):
    """Forty years of smoke: cut the faces round the forge finer and blacken their corners."""
    cell = 0.33 if b.lod == 0 else 1.6
    if b.lod == 2:
        return

    def much(p):
        d = math.hypot((p.x + 2.3) / 1.5, (p.z + 0.85) / 1.5)
        rise = smooth_(0.7, 2.4, p.y)
        s = max(0.0, 1 - d * d * 0.55) * (0.12 + 0.88 * rise)
        if 2.35 < p.y < 4.6:  # smoke lies under the roof
            s = max(s, (0.55 - 0.09 * abs(p.x + 2.0)) * smooth_(2.35, 2.75, p.y))
        streak = noise.noise(Vector((p.x * 3.3, p.y * 0.7, p.z * 3.3))) * 0.45 + noise.noise(p * 1.4) * 0.3
        return min(1.0, max(0.0, s * (1.15 + streak * 1.6)))

    def scorch(p):  # burns and grease on the posts
        if p.y > 1.9 or abs(p.z - 3.75) > 0.16 or min(abs(p.x + 4.28), abs(p.x), abs(p.x - 4.28)) > 0.14:
            return 0.0
        return 0.85 * smooth_(0.12, 0.42, noise.noise(p * 7.0 + Vector((5, 2, 9))))

    out = []
    for pts, uv, nrm, cols, mat, group in b.faces:
        if mat not in ("rubble", "boards", "beam", "ashlar", "plank", "daub", "shingle"):
            out.append((pts, uv, nrm, cols, mat, group))
            continue
        mid = sum(pts, Vector()) / len(pts)
        size = max((p - mid).length for p in pts)
        near = -4.7 - size < mid.x < 0.6 + size and -1.6 - size < mid.z < 1.3 + size and mid.y > 0.5 - size
        high = mid.y > 2.2 - size and -4.6 < mid.x < 4.6 and -1.3 < mid.z < 4.1
        posty = abs(mid.z - 3.75) < 0.2 and mid.y < 2.2 + size
        fn = (pts[1] - pts[0]).cross(pts[2] - pts[0])
        outer_roof = mat == "shingle" and fn.y > 0
        if not (near or high or posty) or outer_roof:
            out.append((pts, uv, nrm, cols, mat, group))
            continue
        pieces = []
        if len(pts) == 4:
            nu = max(1, int(math.ceil(max((pts[1] - pts[0]).length, (pts[2] - pts[3]).length) / cell)))
            nv = max(1, int(math.ceil(max((pts[3] - pts[0]).length, (pts[2] - pts[1]).length) / cell)))

            def mix(vals, s, t):
                a, c, d, e = vals
                lo = [x + (y - x) * s for x, y in zip(a, c)]
                hi = [x + (y - x) * s for x, y in zip(e, d)]
                return [x + (y - x) * t for x, y in zip(lo, hi)]

            for i in range(nu):
                for j in range(nv):
                    at = [(i / nu, j / nv), ((i + 1) / nu, j / nv), ((i + 1) / nu, (j + 1) / nv), (i / nu, (j + 1) / nv)]
                    pieces.append(([Vector(mix(pts, s, t)) for s, t in at], [tuple(mix(uv, s, t)) for s, t in at],
                                   [Vector(mix(nrm, s, t)) for s, t in at] if nrm else None, [tuple(mix(cols, s, t)) for s, t in at]))
        else:
            pieces.append((pts, uv, nrm, cols))
        for p_, u_, n_, c_ in pieces:
            new = []
            for p, (r, g, t, a) in zip(p_, c_):
                s = max(much(p), scorch(p)) if not outer_roof else 0.0
                new.append((max(0.02, r * (1 - 0.93 * s)), g * (1 - s), max(0.0, t - 0.42 * s), a))
            out.append((p_, u_, n_, new, mat, group))
    b.faces = out


def grindwheel(b):
    """The grindstone's wheel, iron axle and crank. Origin at the middle of the axle, which runs along Z."""
    b.foot = False
    n = 30 if b.lod == 0 else 14
    R, t = 0.40, 0.055
    if b.lod == 0:
        prof = [(0.075, -t - 0.004), (0.13, -t - 0.003), (0.20, -t - 0.001), (0.30, -t + 0.001), (R - 0.03, -t), (R - 0.006, -t + 0.004), (R, -t + 0.016), (R - 0.009, -0.014),
                (R - 0.011, 0.010), (R - 0.001, t - 0.018), (R - 0.007, t - 0.004), (R - 0.03, t), (0.30, t - 0.001), (0.20, t + 0.001), (0.13, t + 0.003), (0.075, t + 0.004)]
    else:
        prof = [(0.07, -t), (R, -t + 0.006), (R - 0.008, 0.0), (R, t - 0.006), (0.07, t)]
    chips = [1 + (b.rng.uniform(-0.006, 0.003) if b.lod == 0 else 0) for _ in range(n)]
    rings = [[Vector((math.cos(math.tau * k / n) * r * (chips[k] if r > 0.3 else 1), math.sin(math.tau * k / n) * r * (chips[k] if r > 0.3 else 1), z)) for k in range(n)]
             for r, z in prof]
    # rim and sides, each mapped as it lies
    for i in range(len(prof) - 1):
        rim = min(prof[i][0], prof[i + 1][0]) > R - 0.035
        wet = 0.55 if rim else 0.85
        for k in range(n):
            j = (k + 1) % n
            q = [rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k]]
            mid = sum(q, Vector()) / 4
            way = Vector((mid.x, mid.y, 0)).normalized() if rim else Vector((0, 0, 1 if mid.z > 0 else -1))
            if rim:
                uv = [((kk / n * math.tau * R) / 2.5, p.z / 2.5 + 0.3) for kk, p in zip((k, k + 1, k + 1, k), q)]
            else:
                uv = [(p.x / 2.5 + 0.37, p.y / 2.5 + 0.61 + (0.2 if mid.z > 0 else 0)) for p in q]
            if (q[2] - q[0]).cross(q[3] - q[1]).dot(way) < 0:
                q, uv = q[::-1], uv[::-1]
            b.face(q, "daub", uv=[(u * 0.7, v * 0.7) for u, v in uv], tone=0.28 if rim else 0.36, grime=[wet - 0.45 * max(0.0, noise.noise(p * 7)) - 0.3 * (not rim) * smooth_(0.17, 0.07, math.hypot(p.x, p.y)) for p in q], group=1 if rim else None)
    for s in (-1, 1):
        ring_ = [Vector((math.cos(math.tau * k / n) * 0.075, math.sin(math.tau * k / n) * 0.075, s * (t + 0.004))) for k in range(n)]
        face_to(b, ring_, "daub", (0, 0, s), tone=0.25, grime=0.5)
    sides = 8 if b.lod == 0 else 4
    tube(b, [(0, 0, -0.245), (0, 0, 0.27)], 0.022, sides, tone=0.5, smooth=b.lod == 0)
    for s in (-1, 1):
        tube(b, [(0, 0, s * (t + 0.004)), (0, 0, s * (t + 0.03))], 0.055, sides, tone=0.4, smooth=False)
        if b.lod == 0:
            tube(b, [(0, 0, s * 0.225), (0, 0, s * 0.245)], 0.034, 8, tone=0.6, smooth=False)
            for k in range(4):  # oak wedges that hold the stone true on its axle
                a = math.tau * k / 4 + 0.5
                d = Vector((math.cos(a), math.sin(a), 0))
                bar(b, d * 0.026 + Vector((0, 0, s * (t + 0.038))), d * 0.085 + Vector((0, 0, s * (t + 0.014))), 0.026, 0.018, "plank", up=(0, 0, 1), tone=0.4)
    # the crank and its grip
    bar(b, (0, 0.02, 0.268), (0, -0.14, 0.268), 0.032, 0.018, up=(0, 0, 1), tone=0.55)
    tube(b, [(0, -0.125, 0.268), (0, -0.125, 0.37)], 0.011, sides, tone=0.5)
    tube(b, [(0, -0.125, 0.285), (0, -0.125, 0.30), (0, -0.125, 0.355), (0, -0.125, 0.366)], [0.018, 0.022, 0.022, 0.018], sides, "plank", tone=0.65, smooth=b.lod == 0)
    if b.lod == 0:
        lathe(b, (0, 0, 0.282), [(0.024, -0.004), (0.024, 0.006), (0.008, 0.012)], 8, "iron", axis=(0, 0, 1), tone=0.7, smooth=False)


def smithy(b):
    H = 2.75
    L = b.lod
    # --- workshop: rubble, three walls and the front behind the forge -----------------------
    front = b.wall((-4.5, -1.1), (4.5, -1.1))
    door = front.door_opening(5.6 - 0.9, 1.1, 1.9, 0.12)
    win = front.window_opening(8.0, 1.0, 0.7, 0.65)
    front.panel(-0.6, H, "rubble", [door, win], eaves=H, tone=0.5, grime=0.85)
    front.door(4.7, 1.1, 1.9, 0.12, hinge=1)
    front.window(8.0, 1.0, 0.7, 0.65, lit=True, shutters="one")
    left = b.wall((-4.5, -4), (-4.5, -1.1))
    right = b.wall((4.5, -1.1), (4.5, -4))
    back = b.wall((4.5, -4), (-4.5, -4))
    for wall in (left, right, back):
        win = wall.window_opening(wall.L / 2, 1.1, 0.6, 0.6)
        wall.panel(-0.6, H, "rubble", [win] if wall is not back else [], eaves=H, tone=0.5)
        if wall is not back:
            wall.window(wall.L / 2, 1.1, 0.6, 0.6, shutters="closed")
        wall.plinth(0.45, out=0.08, u0=-0.08, u1=wall.L + 0.08, stones=L == 0)
    for x, sx in ((-4.5, -1), (4.5, 1)):
        quoins(b, x, -4, sx, -1, -0.6, H - 0.15, h=0.34)
        quoins(b, x, -1.1, sx, 1, -0.6, H - 0.15, h=0.34)
    if L < 2:  # a ceiling, so that nothing looks down into the closed room
        b.face([(-4.5, H, -1.1), (4.5, H, -1.1), (4.5, H, -4), (-4.5, H, -4)], "boards", grime=0.4, tone=0.3)
    # --- canopy -----------------------------------------------------------------------------
    for x in (-4.28, 0.0, 4.28):
        pole(b, (x, -0.6, 3.86), (x, H - 0.1, 3.86), 0.22, segs=3, wobble=0.012, major=True, ends=(False, False))
        if L < 2:
            b.box((x - 0.2, -0.3, 3.63), (x + 0.2, 0.1, 4.09), "ashlar", skip=("-y",), tone=b.tone(0.1, 0.4))
            for s in (-1, 1):
                if abs(x + s * 0.7) < 4.4:
                    b.beam((x + s * 0.08, H - 0.8, 3.81), (x + s * 0.72, H - 0.13, 3.81), 0.1, 0.08, back=True, ends=(False, False))
    pole(b, (-4.45, H - 0.02, 3.86), (4.45, H - 0.02, 3.86), 0.2, segs=4, wobble=0.012, major=True)
    for x in (-4.4, 4.4):
        pole(b, (x, H - 0.02, -1.1), (x, H - 0.02, 3.8), 0.17, segs=2, major=True)
    for x in (-4.4, 0.0, 4.4):
        if L < 2:
            b.beam((x, H - 0.03, -1.0), (x, H - 0.03, 3.7), 0.14, 0.15, out=(0, -1, 0), back=True)
    roof = timber.gable_roof(b, 9, 8, H, pitch=40, mat="shingle", over=0.45, verge=0.35, moss=0.45, under=-1, sag=0.07,
                             tone=0.44)
    for a, c, back_ in (((4.42, 4), (4.42, -4), 0), ((-4.42, -4), (-4.42, 4), 1)):
        g = b.wall(a, c)
        g.panel(H, H + roof.rise, "boards", clips=roof.gable_clips(), tone=0.45, step=0.9)
        if L < 2:  # the same boards seen from under the canopy
            inner = b.wall((c[0] * 0.995, c[1]), (a[0] * 0.995, a[1]))
            inner.panel(H, H + roof.rise, "boards", clips=roof.gable_clips(), tone=0.4, grime=0.55, step=2.0)
        g.rail(H + 0.06, 0.05, 7.95, 0.16, 0.05)
        g.post(4.0, H + 0.1, H + roof.rise - 0.15, 0.14, 0.04)
        for u0, u1 in ((1.3, 3.9), (6.7, 4.1)):
            g.brace((u0, H + 0.12), (u1, H + roof.rise * 0.6), 0.11, 0.035)
    forge(b)
    smithy_yard(b)
    soot(b)
    # --- the sign on its bracket at the front right corner ----------------------------------
    sx, sz = 4.28, 3.86
    rod(b, (sx, 2.55, sz), (sx, 2.55, sz + 0.85), 0.022, caps=(False, True))
    if L < 2:
        rod(b, (sx, 2.1, sz), (sx, 2.53, sz + 0.5), 0.014, caps=(False, False))
        for dz in (0.24, 0.74):
            rod(b, (sx, 2.54, sz + dz), (sx, 2.4, sz + dz), 0.008, caps=(False, False))
    uv = square(1, 1)
    for s in (-1, 1):
        x = sx + s * 0.025
        q = [(x, 1.82, sz + 0.2), (x, 1.82, sz + 0.78), (x, 2.4, sz + 0.78), (x, 2.4, sz + 0.2)]
        if s > 0:
            q = [q[1], q[0], q[3], q[2]]
        toward(b, q, "painted", (s, 0, 0), uv=uv, tone=0.55)
    if L == 0:
        for y, z0, z1 in ((1.8, 0.19, 0.79), (2.4, 0.19, 0.79)):
            b.box((sx - 0.035, y - 0.025, sz + z0), (sx + 0.035, y + 0.025, sz + z1), "beam")
        for z0 in (0.19, 0.76):
            b.box((sx - 0.035, 1.82, sz + z0), (sx + 0.035, 2.39, sz + z0 + 0.03), "beam")
    # --- collision ----------------------------------------------------------------------------
    b.col_box(-4.5, 4.5, -0.6, 2.8, -4, -1.1)
    b.col_box(-4.1, -1.1, -0.6, 0.96, -1.0, 0.3)
    b.col_box(-0.6, 0.1, -0.6, 0.82, 1.1, 1.6)
    for x in (-4.28, 4.28):
        b.col_spike(x, 3.75, r=0.24, top=2.7)
    b.col_box(-0.12, 0.12, -0.6, 2.7, 3.63, 3.87)
    b.col_box(-4.62, -4.1, -0.6, 1.3, -0.92, -0.02)  # the tail of the bellows


# mill ---------------------------------------------------------------------------------------
def sack(b, c, r=0.3, h=0.55, lean=0.0, tone=0.62):
    """A tied sack of grain (bits.py's); one far off the ground hangs from the hoist and shows its bottom."""
    bits.sack(b, c, r * 0.95, h * 1.05, turn=(c[0] * 3.1 + c[2] * 1.7) % 6.28, tone=tone, key="mill", lean=lean, hung=c[1] > 1.5)


def millstone(b, c, r, thick, turn=0.0, tip=0.0):
    c = Vector(c)
    if b.lod == 2:
        return
    axis = Matrix.Rotation(turn, 3, "Y") @ Matrix.Rotation(tip, 3, "X") @ Vector((0, 0, 1))
    n = (30 if b.hewn else 16) if b.lod == 0 else 8
    b.cyl(c - axis * thick / 2, c + axis * thick / 2, r, sides=n, mat="ashlar", tone=0.45)
    if b.lod == 0:
        b.cyl(c + axis * thick / 2, c + axis * (thick / 2 + 0.012), 0.09, sides=8, mat="iron", tone=0.3)


def mill(b):
    b.hewn = True  # stood next to: stone by stone at the nearest level
    b.coarse = 1.3
    b.pegs = True
    L = b.lod
    G, H = 2.75, 5.15
    # --- ground floor: rubble --------------------------------------------------------------
    walls = dict(front=b.wall((-4.5, 3.75), (4.5, 3.75)), right=b.wall((4.5, 3.75), (4.5, -3.75)),
                 back=b.wall((4.5, -3.75), (-4.5, -3.75)), left=b.wall((-4.5, -3.75), (-4.5, 3.75)))
    front = walls["front"]
    for name, w in walls.items():
        ops, wins = [], []
        if name == "front":
            ops.append(front.door_opening(5.7, 1.25, 2.0, 0.18))
            wins = [(1.7, 1.15), (7.9, 1.15)]
        elif name == "back":
            wins = [(2.2, 1.2), (6.4, 1.2)]
        elif name == "right":
            wins = [(3.75, 1.2)]
        ops += [w.window_opening(u, sill, 0.65, 0.65) for u, sill in wins]
        w.panel(-0.6 if name != "left" else -2.6, G, "rubble", ops, tone=0.52)
        for i, (u, sill) in enumerate(wins):
            w.window(u, sill, 0.65, 0.65, shutters="one" if i % 2 else "open", lit=name == "front" and i == 0)
        if name != "left":
            w.plinth(0.55, out=0.09, u0=-0.09, u1=w.L + 0.09, openings=ops[:1] if name == "front" else [], stones=L == 0)
    front.door(5.7, 1.25, 2.0, 0.18, hinge=-1)
    for sx in (-1, 1):
        for sz in (-1, 1):
            quoins(b, 4.5 * sx, 3.75 * sz, sx, sz, -0.6 if sx > 0 else -1.6, G - 0.1, h=0.38)
    # --- upper floor: frame and daub, jettied a little over front and back ------------------
    J = 0.22
    if L < 2:
        for i in range(12):  # joist ends
            x = -4.35 + i * 0.791
            for sz in (1, -1):
                b.box((x - 0.07, G - 0.06, sz * 3.75 - (0.02 if sz > 0 else J + 0.04)), (x + 0.07, G + 0.1, sz * 3.75 + (J + 0.04 if sz > 0 else 0.02)),
                      "beam", grime=0.7)
    for sz in (1, -1):
        w = b.wall((-4.5 * sz, (3.75 + J) * sz), (4.5 * sz, (3.75 + J) * sz))
        wins = [(1.3, 3.55), (7.7, 3.55)] if sz > 0 else [(2.4, 3.55), (6.6, 3.55)]
        ops = [w.window_opening(u, sill, 0.6, 0.65) for u, sill in wins]
        w.panel(G + 0.07, H, "daub", ops, eaves=H, tone=0.6)
        for i, (u, sill) in enumerate(wins):
            w.window(u, sill, 0.6, 0.65, shutters="open" if i else "closed", lit=sz > 0 and i == 1)
        w.rail(G + 0.19, -0.05, 9.05, 0.2, 0.06)
        w.rail(H - 0.08, -0.05, 9.05, 0.17, 0.05)
        for u in (0.09, 2.3, 3.6, 5.6, 6.7, 8.91) if sz > 0 else (0.09, 1.5, 3.4, 4.5, 5.6, 7.6, 8.91):
            w.post(u, G + 0.28, H - 0.16)
        for u0, u1 in ((0.18, 1.0), (8.82, 8.0), (2.38, 3.5)):
            w.brace((u0, G + 0.3), (u1, H - 0.18))
        for u0, u1 in ((3.68, 5.52), ):
            w.rail(3.9, u0, u1, 0.12, 0.038, segs=1)
        # the underside of the jetty
        toward(b, [(-4.5, G + 0.09, 3.75 * sz), (4.5, G + 0.09, 3.75 * sz), (4.5, G + 0.09, (3.75 + J) * sz),
                   (-4.5, G + 0.09, (3.75 + J) * sz)], "boards", (0, -1, 0), grime=0.45, tone=0.35)
        if L < 2:  # the top of the stone wall behind it
            toward(b, [(-4.5, G, 3.75 * sz), (4.5, G, 3.75 * sz), (4.5, G + 0.09, 3.75 * sz), (-4.5, G + 0.09, 3.75 * sz)],
                   "beam", (0, 0, sz), grime=0.5)
    # --- roof and gables --------------------------------------------------------------------
    D = 7.5 + 2 * J
    roof = timber.gable_roof(b, 9, D, H, pitch=47, mat="thatch", hip=(0.62, 0.62), over=0.5, verge=0.4, moss=0.45,
                             sag=0.13, tone=0.48)
    for sx in (1, -1):
        g = b.wall((4.5 * sx, D / 2 * sx), (4.5 * sx, -D / 2 * sx))
        clips = roof.gable_clips(end=sx)
        op = g.window_opening(D / 2, 4.0, 0.7, 0.7)
        top = roof.top_of_gable(sx)
        g.panel(G, H, "boards", [op], tone=0.45, step=0.9)
        g.panel(H, top, "boards", clips=clips, tone=0.45, step=0.9)
        g.window(D / 2, 4.0, 0.7, 0.7, shutters="closed" if sx < 0 else "open")
        g.rail(G + 0.1, 0.0, D, 0.2, 0.06)
        g.rail(H, 0.0, D, 0.18, 0.05)
        for u in (0.1, D / 2 - 1.3, D / 2 + 1.3, D - 0.1):
            g.post(u, G + 0.2, H - 0.09)
        if L < 2:  # seen from below where it oversails the stone
            toward(b, [(4.5 * sx, G, -D / 2), (4.5 * sx, G, D / 2), (4.28 * sx, G, D / 2), (4.28 * sx, G, -D / 2)],
                   "beam", (0, -1, 0), grime=0.45)
    # --- the hoist gable ----------------------------------------------------------------------
    hx, z0, z1 = 1.2, 3.75 + J, 4.95
    y0, y1 = 3.15, 5.75
    face = b.wall((hx - 0.85, z1), (hx + 0.85, z1))
    door = timber.Opening(0.35, 1.35, y0 + 0.14, y0 + 1.75)
    lr = 0.85 * math.tan(math.radians(46))
    face.panel(y0, y1 + lr, "boards", [door], clips=[(-lr / 0.85, 1, y1 + 0.04), (lr / 0.85, 1, y1 + 0.04 + lr / 0.85 * 1.7)],
               tone=0.42, step=0.6)
    if L == 0:
        face.reveal(door, 0.1)
    if b.hewn and L == 0:  # the dark behind the gaps of the hoist doors
        face.poly([(0.35, door.y0), (1.35, door.y0), (1.35, door.y1), (0.35, door.y1)], "boards", -0.098, grime=0.22)
    face.leaf(0.36, 0.84, door.y0 + 0.01, door.y1 - 0.01, -0.09 if L < 2 else 0.01)
    face.leaf(0.86, 1.34, door.y0 + 0.01, door.y1 - 0.01, -0.09 if L < 2 else 0.01)
    for u in (0.07, 1.63):
        face.post(u, y0, y1, 0.15, 0.045)
    face.rail(y0 + 0.07, -0.03, 1.73, 0.18, 0.065)
    face.rail(door.y1 + 0.08, 0.15, 1.55, 0.14, 0.055, segs=1)
    for x, sx in ((hx - 0.85, -1), (hx + 0.85, 1)):
        side = b.wall((x, z0), (x, z1)) if sx < 0 else b.wall((x, z1), (x, z0))
        side.panel(y0, y1, "boards", tone=0.4)
        side.rail(y0 + 0.07, 0, side.L, 0.18, 0.06, segs=1)
        if L < 2:
            b.beam((x - sx * 0.1, G - 0.75, z0 - 0.02), (x - sx * 0.1, y0 - 0.02, z1 - 0.2), 0.13, 0.13, out=(0, -1, 0), back=True)
    toward(b, [(hx - 0.85, y0, z0), (hx + 0.85, y0, z0), (hx + 0.85, y0, z1), (hx - 0.85, y0, z1)], "boards", (0, -1, 0),
           grime=0.45, tone=0.35)
    with b.at(hx, 0, (z1 + 2.2) / 2, 90):
        timber.gable_roof(b, z1 - 2.2, 1.7, y1, pitch=46, mat="shingle", ends=(True, False), over=0.28, verge=0.3,
                          moss=0.3, sag=0.015, under=-1, tone=0.45)
    pole(b, (hx, y1 + 0.5, z1 - 0.1), (hx, y1 + 0.5, z1 + 0.8), 0.17)
    if L < 2:
        px, pz = hx, z1 + 0.62
        b.cyl((px - 0.06, y1 + 0.2, pz), (px + 0.06, y1 + 0.2, pz), 0.13, sides=10, tone=0.55)
        rod(b, (px, y1 + 0.2, pz), (px, y1 + 0.34, pz), 0.012)
        rod(b, (px, y1 + 0.2, pz + 0.13), (px, 2.72, pz + 0.13), 0.016, "straw", 4, tone=0.2)
        sack(b, (px, 2.05, pz + 0.13), r=0.27, h=0.66, tone=0.3)
    # --- wheel pit on the -x side -----------------------------------------------------------
    for x0, x1, zz0, zz1, top in ((-6.45, -5.95, -0.75, 0.75, 0.74), (-6.45, -4.5, 2.45, 2.9, 0.32),
                                  (-6.45, -4.5, -2.9, -2.45, 0.32)):
        b.box((x0, -2.6, zz0), (x1, top, zz1), "rubble", skip=("-y", "+y"), tone=0.4, grime=0.7)
        n = 1 if L else max(1, round(max(x1 - x0, zz1 - zz0) / 0.55))
        along_x = x1 - x0 > zz1 - zz0
        for i in range(n):
            a, c = i / n, (i + 1) / n
            lo = (x0 + (x1 - x0) * a, top, zz0) if along_x else (x0, top, zz0 + (zz1 - zz0) * a)
            hi = (x0 + (x1 - x0) * c - 0.012, top + 0.13, zz1) if along_x else (x1, top + 0.13, zz0 + (zz1 - zz0) * c - 0.012)
            b.box(lo, hi, "ashlar", tone=b.tone(0.15, 0.45), moss=0.3, grime=0.85)
    for s in (-1, 1):  # bearing cheeks
        b.box((-6.35, 0.87, s * 0.26 - 0.11), (-6.0, 1.07, s * 0.26 + 0.11), "beam", skip=("-y",), tone=0.4)
    if L < 2:  # where the axle goes in
        x = -4.5
        for y, z, hy, hz in ((1.24, 0, 0.14, 0.42), (0.56, 0, 0.14, 0.42), (0.9, 0.31, 0.2, 0.11), (0.9, -0.31, 0.2, 0.11)):
            b.box((x - 0.13, y - hy, z - hz), (x, y + hy, z + hz), "ashlar", skip=("+x",), tone=b.tone(0.1, 0.5), grime=0.8)
        toward(b, [(x - 0.02, 0.7, -0.2), (x - 0.02, 0.7, 0.2), (x - 0.02, 1.1, 0.2), (x - 0.02, 1.1, -0.2)], "iron",
               (-1, 0, 0), tone=0.02, grime=0.2)
    # --- yard things ------------------------------------------------------------------------
    millstone(b, (3.2, 0.52, 4.12), 0.56, 0.2, tip=-0.22)
    millstone(b, (2.4, 0.07, 4.65), 0.5, 0.18, tip=math.pi / 2)
    for x, y, z, lean in ((-1.1, 0, 4.2, 0.0), (-1.65, 0, 4.22, 0.05), (-1.35, 0, 4.72, -0.1), (-2.25, 0, 4.15, -0.08),
                          (-1.38, 0.5, 4.2, 0.1)):
        sack(b, (x, y, z), lean=lean, tone=b.tone(0.1, 0.3))
    if L < 2:
        front.rail(2.45, 0.6, 3.0, 0.08, 0.05, segs=1)
    # --- collision --------------------------------------------------------------------------
    b.col_box(-4.6, 4.6, -0.6, 7.5, -3.85, 3.85)
    b.col_box(-6.45, -5.95, -2.6, 1.0, -0.75, 0.75)
    for s in (-1, 1):
        b.col_box(-6.45, -4.5, -2.6, 0.45, s * 2.675 - 0.225, s * 2.675 + 0.225)
    b.col_box(-2.55, -0.85, -0.6, 0.6, 3.9, 4.95)


# mage's house -------------------------------------------------------------------------------
TX = -2.25  # the middle of the tower


def tower_at(y):
    """Centre x, centre z and radius of the crooked tower at a height."""
    t = max(y, 0) / 9
    return TX - 0.3 * math.sin(t * math.pi * 0.9), 0.1 * math.sin(t * math.pi * 1.7), 2.5 - 0.3 * t + 0.07 * math.sin(t * 8)


def on_tower(angle, y, out=0.0):
    """A point on the tower's skin; angle 0 faces the front (+z), positive towards +x."""
    cx, cz, r = tower_at(y)
    return Vector((cx + math.sin(angle) * (r + out), y, cz + math.cos(angle) * (r + out)))


def ring_skin(b, rings, mat, inward=False, group=True, moss=None, grime=None, tone=0.5, closed=True):
    """Smooth faces between successive rings of points (same count in each)."""
    g = b.group() if group else None
    off = b.off()
    per = timber.TILE[mat]
    n = len(rings[0])
    v = [off[1]]
    for lo, hi in zip(rings, rings[1:]):
        v.append(v[-1] + (hi[0] - lo[0]).length / per)
    around = max(1, round(sum((rings[0][(i + 1) % n] - rings[0][i]).length for i in range(n)) / per * 2)) / 2
    for k, (lo, hi) in enumerate(zip(rings, rings[1:])):
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            pts = [lo[i], lo[j], hi[j], hi[i]]
            uv = [(off[0] + around * i / n, v[k]), (off[0] + around * (i + 1) / n, v[k]),
                  (off[0] + around * (i + 1) / n, v[k + 1]), (off[0] + around * i / n, v[k + 1])]
            if (hi[i] - hi[j]).length < 1e-4:
                pts, uv = pts[:3], uv[:3]
            if inward:
                pts, uv = pts[::-1], uv[::-1]
            b.face(pts, mat, uv=uv, group=g, moss=[moss(p) for p in pts] if moss else 0.0,
                   grime=[grime(p) for p in pts] if grime else 1.0, tone=tone)


def round_window(b, angle, y, r, cell, glow, frame=0.14, mat="ashlar"):
    n = {0: 14, 1: 8, 2: 6}[b.lod]
    centre = on_tower(angle, y)
    cx, cz, _ = tower_at(y)
    normal = Vector((math.sin(angle), 0, math.cos(angle)))
    side = Vector((math.cos(angle), 0, -math.sin(angle)))
    p = lambda a, rr, d: centre + side * math.cos(a) * rr + timber.UP * math.sin(a) * rr + normal * d
    ang = [math.tau * i / n for i in range(n)]
    col, row = cell
    mid = ((col + 0.5) / 4, 1 - (row + 0.5) / 4)
    toward(b, [p(a, r, 0.09) for a in ang], "painted", normal,
           uv=[(mid[0] + math.cos(a) * 0.12, mid[1] + math.sin(a) * 0.12) for a in ang], glow=glow, tone=0.55)
    for i in range(n):
        a, c = ang[i], ang[(i + 1) % n]
        tone = b.tone(0.1, 0.5)
        outward = p((a + c) / 2, r, 0) - centre
        toward(b, [p(a, r, 0.19), p(c, r, 0.19), p(c, r + frame, 0.16), p(a, r + frame, 0.16)], mat, normal, tone=tone)
        if b.lod < 2:
            toward(b, [p(a, r + frame, 0.16), p(c, r + frame, 0.16), p(c, r + frame, -0.12), p(a, r + frame, -0.12)], mat,
                   outward, tone=tone)
            toward(b, [p(a, r, 0.19), p(c, r, 0.19), p(c, r, 0.09), p(a, r, 0.09)], mat, -outward, tone=tone, grime=0.7)
    if b.lod == 0 and r > 0.4:  # wooden tracery
        for a in (0, math.pi / 2):
            u = side * math.cos(a) + timber.UP * math.sin(a)
            b.beam(centre - u * r + normal * 0.095, centre + u * r + normal * 0.095, 0.035, 0.03, out=normal, chamfer=0.006)


def herbs(b, at, drop=0.34):
    at = Vector(at)
    if b.lod == 2:
        return
    if b.lod == 1:
        b.cyl(at - Vector((0, drop, 0)), at, 0.08, 0.01, sides=6, mat="straw", tone=0.22, caps=(False, False))
        return
    rod(b, at + Vector((0, 0.1, 0)), at, 0.006, "straw", 3, tone=0.2)
    for i in range(13):
        a, spread = b.rng.uniform(0, math.tau), b.rng.uniform(0.02, 0.09)
        tip = at + Vector((math.cos(a) * spread, -b.rng.uniform(0.6, 1.0) * drop, math.sin(a) * spread))
        side = Vector((-math.sin(a), 0, math.cos(a))) * 0.018
        mid = at.lerp(tip, 0.65)
        q = [at, mid - side, tip, mid + side]
        tone, moss = b.tone(0.1, 0.24), b.rng.uniform(0.1, 0.45)
        b.face(q, "straw", tone=tone, moss=moss)
        back = side.cross(tip - at).normalized() * 0.004
        if (q[1] - q[0]).cross(q[2] - q[0]).dot(back) > 0:
            back = -back
        b.face([p_ + back for p_ in q[::-1]], "straw", tone=tone, moss=moss, grime=0.8)


def armillary(b, c):
    c = Vector(c)
    if b.lod == 2:
        return
    n = 16 if b.lod == 0 else 8
    R = 0.34
    tilts = [Matrix.Identity(3), Matrix.Rotation(math.pi / 2, 3, "X"), Matrix.Rotation(math.radians(58), 3, "Z")]
    for t, m in enumerate(tilts if b.lod == 0 else tilts[1:]):
        r = R - t * 0.022
        p = lambda i, rr, h: c + m @ Vector((math.cos(math.tau * i / n) * rr, h, math.sin(math.tau * i / n) * rr))
        for i in range(n):
            mid = c + (p(i + 0.5, r, 0) - c)
            radial = mid - c
            up = m @ timber.UP
            h = 0.022
            toward(b, [p(i, r, -h), p(i + 1, r, -h), p(i + 1, r, h), p(i, r, h)], "straw", radial, tone=0.3, grime=1.0)
            toward(b, [p(i, r - 0.02, -h), p(i + 1, r - 0.02, -h), p(i + 1, r - 0.02, h), p(i, r - 0.02, h)], "straw",
                   -radial, tone=0.2)
            for s in (-1, 1):
                toward(b, [p(i, r, h * s), p(i + 1, r, h * s), p(i + 1, r - 0.02, h * s), p(i, r - 0.02, h * s)], "straw",
                       up * s, tone=0.36)
    turned(b, c, [(0.01, -0.09), (0.08, -0.05), (0.09, 0.0), (0.08, 0.05), (0.01, 0.09)], 8 if b.lod == 0 else 5, "straw",
           tone=0.4)
    rod(b, c - Vector((0.2, 0.34, 0)), c + Vector((0.2, 0.34, 0)), 0.01, "iron", caps=(False, False))
    turned(b, c, [(0.17, -0.82), (0.05, -0.72), (0.03, -0.45), (0.06, -0.38), (0.02, -0.34)], 8 if b.lod == 0 else 5, "iron",
           tone=0.4)


def mage_house(b):
    b.hewn = True  # stood next to: stone by stone at the nearest level
    b.coarse = 1.15
    b.pegs = True
    L = b.lod
    n = {0: 22, 1: 13, 2: 9}[L]
    heights = {0: [-0.6, 0.0, 0.6, 1.5, 2.6, 3.7, 4.8, 5.9, 7.0, 8.0, 9.0], 1: [-0.6, 2.2, 4.5, 6.8, 9.0],
               2: [-0.6, 4.5, 9.0]}[L]
    ang = [math.tau * i / n for i in range(n)]
    rough = lambda a, y: 0.05 * noise.noise(Vector((math.sin(a) * 2.3, y * 0.9, math.cos(a) * 2.3))) if L == 0 else 0.0
    rings = [[on_tower(a, y, (0.16 if y < 0.01 else 0) + rough(a, y)) for a in ang] for y in heights]
    ring_skin(b, rings, "rubble", tone=0.44,
              moss=lambda p: 0.45 * max(0.0, noise.noise(p * 0.8) + 0.25) * (1.0 if p.z < 0 else 0.45) * max(0.15, 1 - p.y / 5),
              grime=lambda p: 1 - 0.4 * timber.smooth01(7.6, 8.8, p.y) - 0.12 * max(0.0, noise.noise(p * 1.4)))
    if L < 2:  # a string of dressed stone
        for y, h, o in ((4.3, 0.2, 0.11),):
            lo = [on_tower(a, y, -0.02) for a in ang]
            mid = [on_tower(a, y, o) for a in ang]
            hi = [on_tower(a, y + h, -0.02) for a in ang]
            ring_skin(b, [lo, mid], "ashlar", group=False, tone=0.4, grime=lambda p: 0.6)
            ring_skin(b, [mid, hi], "ashlar", group=False, tone=0.45, moss=lambda p: 0.2)
    # --- the bent cone ------------------------------------------------------------------------
    cone = [(8.72, 3.12), (9.0, 2.82), (9.7, 2.25), (10.8, 1.6), (12.0, 1.0), (13.2, 0.52), (14.1, 0.22), (14.75, 0.04)]
    if L == 1:
        cone = [cone[i] for i in (0, 1, 3, 5, 7)]
    if L == 2:
        cone = [cone[i] for i in (0, 3, 5, 7)]

    def spot(a, y, r):
        t = max(0.0, (y - 8.72) / 6.0)
        cx, cz, _ = tower_at(9.0)
        wob = 0.05 * noise.noise(Vector((math.sin(a) * 2, y, math.cos(a) * 2))) if L == 0 else 0
        drop = -0.55 * t ** 4
        return Vector((cx - 1.5 * t ** 2.3 + math.sin(a) * (r + wob), y + drop, cz + 0.25 * math.sin(t * 3) + math.cos(a) * (r + wob)))

    rings = [[spot(a, y, r) for a in ang] for y, r in cone]
    ring_skin(b, rings, "shingle", tone=0.4,
              moss=lambda p: 0.5 * max(0.0, noise.noise(p * 0.9) + 0.3) * (1.0 if p.z < 0.3 else 0.35),
              grime=lambda p: 1 - 0.15 * max(0.0, noise.noise(p * 1.3 + Vector((3, 0, 0)))))
    lip = [spot(a, 8.6, 3.06) for a in ang]
    ring_skin(b, [lip, rings[0]], "shingle", group=False, tone=0.3, grime=lambda p: 0.6)
    ring_skin(b, [[on_tower(a, 8.72, -0.03) for a in ang], lip], "boards", group=False, tone=0.4, grime=lambda p: 0.45)
    tip = spot(0, 14.75, 0.0)
    if L < 2:
        rod(b, tip - Vector((0, 0.15, 0)), tip + Vector((0, 1.0, 0)), 0.022)
        y = tip.y + 0.72
        rod(b, (tip.x - 0.5, y, tip.z), (tip.x + 0.45, y, tip.z), 0.012)
        for s in (1, -1):
            head = [(tip.x - 0.66, y), (tip.x - 0.46, y - 0.1), (tip.x - 0.46, y + 0.1)]
            toward(b, [(x, yy, tip.z + s * 0.004) for x, yy in head], "iron", (0, 0, s), tone=0.4)
            moon = [(math.cos(a) * 0.2, math.sin(a) * 0.2) for a in [math.radians(60 + 30 * i) for i in range(9)]]
            inner = [(math.cos(a) * 0.11 + 0.055, math.sin(a) * 0.17) for a in [math.radians(75 + 26.25 * i) for i in range(9)]]
            for i in range(8):
                q = [moon[i], moon[i + 1], inner[i + 1], inner[i]]
                toward(b, [(tip.x + 0.42 + u, y + 0.04 + v, tip.z + s * 0.004) for u, v in q], "straw", (0, 0, s), tone=0.35)
    # --- door, in a porch of dressed stone ----------------------------------------------------
    cx = tower_at(1.0)[0] + 0.15
    zf = 2.8
    porch = b.wall((cx - 0.82, zf), (cx + 0.82, zf))
    door = porch.door_opening(0.82, 0.98, 1.9, 0.18)
    porch.panel(-0.6, 2.35, "ashlar", [door], tone=0.45, step=0.6)
    porch.door(0.82, 0.98, 1.9, 0.18, hinge=-1, frame=False)
    for x, s in ((cx - 0.82, -1), (cx + 0.82, 1)):
        toward(b, [(x, -0.6, zf - 0.95), (x, -0.6, zf), (x, 2.35, zf), (x, 2.35, zf - 0.95)], "ashlar", (s, 0, 0), tone=0.4)
    hood = [(cx - 1.0, 2.3), (cx, 2.92), (cx + 1.0, 2.3)]
    toward(b, [(x, y, zf) for x, y in [(cx - 0.82, 2.35), (cx + 0.82, 2.35), (cx, 2.85)]], "ashlar", (0, 0, 1), tone=0.45)
    for (x0, y0), (x1, y1) in zip(hood, hood[1:]):
        up = Vector((0, 0.1, 0))
        a, c = Vector((x0, y0, zf + 0.3)), Vector((x1, y1, zf + 0.3))
        back = Vector((0, 0, -0.8))
        toward(b, [a + up, c + up, c + up + back, a + up + back], "shingle", (c - a).cross(Vector((0, 0, -1))) if x0 < cx else
               (c - a).cross(Vector((0, 0, -1))), tone=0.4, moss=0.3)
        toward(b, [a, c, c + back, a + back], "boards", (0, -1, 0), tone=0.35, grime=0.5)
        toward(b, [a, c, c + up, a + up], "beam", (0, 0, 1), tone=0.4)
    if L < 2:  # a door ward, faintly alight
        q = [(cx + math.cos(a) * 0.15, 2.52 + math.sin(a) * 0.15, zf + 0.012) for a in [math.tau * i / 10 for i in range(10)]]
        toward(b, q, "painted", (0, 0, 1), uv=[(0.625 + math.cos(math.tau * i / 10) * 0.11, 0.375 + math.sin(math.tau * i / 10) * 0.11)
                                               for i in range(10)], glow=0.8, tone=0.5)
    # --- windows ------------------------------------------------------------------------------
    round_window(b, 0.12, 6.6, 0.66, (0, 2), 1.0)
    for angle, y, r in ((1.55, 7.6, 0.24), (-1.9, 5.6, 0.26), (-0.95, 2.1, 0.24), (2.9, 6.9, 0.24)):
        round_window(b, angle, y, r, (1, 0), 0.8 if y > 6 else 0.0, frame=0.11)
    # --- balcony with the armillary -----------------------------------------------------------
    a0 = -0.78
    by = 4.52
    out = Vector((math.sin(a0), 0, math.cos(a0)))
    side = Vector((math.cos(a0), 0, -math.sin(a0)))
    root = on_tower(a0, by, -0.15)
    p = lambda s, d, y=0.0: root + side * s + out * d + Vector((0, y, 0))
    deck = [(-0.95, 0), (-0.8, 0.85), (-0.35, 1.18), (0.35, 1.18), (0.8, 0.85), (0.95, 0)]
    toward(b, [p(s, d, 0.07) for s, d in deck], "boards", (0, 1, 0), tone=0.45)
    toward(b, [p(s, d, -0.05) for s, d in deck], "boards", (0, -1, 0), tone=0.35, grime=0.5)
    for (s0, d0), (s1, d1) in zip(deck, deck[1:]):
        toward(b, [p(s0, d0, -0.05), p(s1, d1, -0.05), p(s1, d1, 0.07), p(s0, d0, 0.07)], "beam", p((s0 + s1) / 2, (d0 + d1) / 2) - root,
               tone=0.4)
    if L < 2:
        for s in (-0.55, 0.55):
            b.beam(p(s, 0.05, -0.85), p(s, 0.82, -0.06), 0.11, 0.11, out=(0, 1, 0), back=True)
        for i, (s, d) in enumerate(deck):
            b.beam(p(s * 0.95, max(d - 0.05, 0.1), 0.05), p(s * 0.95, max(d - 0.05, 0.1), 0.95), 0.07, 0.07, out=out, back=True)
        for (s0, d0), (s1, d1) in zip(deck, deck[1:]):
            b.beam(p(s0 * 0.95, max(d0 - 0.05, 0.1), 0.96), p(s1 * 0.95, max(d1 - 0.05, 0.1), 0.96), 0.08, 0.05, out=(0, 1, 0), back=True)
    armillary(b, p(0.08, 0.66, 0.91))
    round_window(b, a0, 5.75, 0.36, (3, 0), 0.8, frame=0.12, mat="plank")
    # --- the cottage --------------------------------------------------------------------------
    H = 2.45
    x0, x1, zz = -1.3, 4.55, 2.0
    front = b.wall((x0, zz), (x1, zz))
    back = b.wall((x1, -zz), (x0, -zz))
    east = b.wall((x1, zz), (x1, -zz))
    for w, wins in ((front, [(3.05, 0.95, 0.95, 0.75, True), (4.85, 1.0, 0.55, 0.6, False)]),
                    (back, [(2.6, 1.0, 0.6, 0.6, False)]), (east, [(2.0, 0.95, 0.65, 0.65, True)])):
        ops = [w.window_opening(u, sill, wd, ht) for u, sill, wd, ht, _ in wins]
        w.panel(-0.6, H, "daub", ops, eaves=H, tone=0.42)
        for u, sill, wd, ht, lit in wins:
            w.window(u, sill, wd, ht, lit=lit, kind="leaded" if lit else "parchment", shutters="open")
        w.plinth(0.55, out=0.09, u0=-0.09, u1=w.L + 0.09, stones=L == 0)
        w.rail(0.62, 0.0, w.L, 0.14, 0.05)
        w.rail(H - 0.08, -0.04, w.L + 0.04, 0.16, 0.055)
        posts = {front: (1.5, 2.3, 4.2, w.L - 0.09), back: (0.09, 1.6, 3.5, w.L - 1.0), east: (0.09, 1.3, 2.7, 3.91)}[w]
        for u in posts:
            w.post(u, 0.62, H - 0.1, 0.15)
        w.brace((w.L - 0.16, 0.7), (w.L - 0.75, H - 0.16))
    with b.at((x0 + x1) / 2, 0, 0):
        roof = timber.gable_roof(b, x1 - x0, 2 * zz, H, pitch=50, mat="thatch", ends=(True, True), over=0.5, verge=0.36, moss=0.95,
                         sag=0.12, tone=0.4)
    gable = b.wall((x1, zz), (x1, -zz))
    gable.panel(H, H + roof.rise, "boards", clips=roof.gable_clips(), tone=0.42, step=0.7)
    gable.post(zz, H, H + roof.rise - 0.2, 0.13, 0.04)
    timber.chimney(b, 2.7, -0.75, 3.0, 5.4, w=0.55, d=0.5)
    # --- herbs, jars and the sign -------------------------------------------------------------
    for i, x in enumerate((0.55, 0.85, 1.12, 2.75, 3.05, 3.35)):
        herbs(b, (x, 2.14 - 0.04 * (i % 2), zz + 0.28), 0.3 + 0.07 * (i % 3))
    if L < 2:
        b.beam((0.3, 2.24, zz + 0.28), (3.6, 2.24, zz + 0.28), 0.035, 0.035, out=(0, 1, 0), back=True)
    jar = [(0.09, 0), (0.17, 0.08), (0.19, 0.24), (0.13, 0.38), (0.07, 0.42), (0.09, 0.47)]
    if L < 2:
        for x, y, z, k, tone in ((3.3, 0, 2.45, 1.25, 0.25), (3.75, 0, 2.38, 1.0, 0.5), (4.15, 0, 2.5, 0.8, 0.15),
                                 (1.0, 0.45, 2.3, 0.6, 0.35), (1.34, 0.45, 2.32, 0.75, 0.6), (1.7, 0.45, 2.28, 0.55, 0.2),
                                 (-0.05, 0, 2.5, 1.1, 0.4)):
            prof = [(r * k, h * k) for r, h in (jar if L == 0 else [jar[0], jar[2], jar[4], jar[5]])]
            turned(b, (x, y, z), prof, 20 if L == 0 else 5, "pot", tone=tone)
            if L == 0:
                b.face([(x + math.cos(a) * 0.088 * k, y + 0.466 * k, z - math.sin(a) * 0.088 * k)
                        for a in [math.tau * i / 20 for i in range(20)]], "iron", tone=0.1, grime=0.3)
        b.box((0.75, 0.38, 2.12), (2.0, 0.45, 2.48), "plank", tone=0.3)
        for x in (0.85, 1.86):
            b.box((x, -0.2, 2.16), (x + 0.07, 0.38, 2.44), "beam", skip=("-y", "+y"))
    sx, sz = x1 - 0.1, zz + 0.05
    rod(b, (sx, 2.3, sz), (sx, 2.3, sz + 0.8), 0.02, caps=(False, True))
    if L < 2:
        rod(b, (sx, 1.9, sz), (sx, 2.28, sz + 0.45), 0.013, caps=(False, False))
        for dz in (0.27, 0.7):
            rod(b, (sx, 2.29, sz + dz), (sx, 2.14, sz + dz), 0.007, caps=(False, False))
    n_ = 12 if L == 0 else 8
    for s in (-1, 1):
        ring_ = [(math.tau * i / n_) for i in range(n_)]
        toward(b, [(sx + s * 0.022, 1.87 + math.sin(a) * 0.29, sz + 0.485 + math.cos(a) * 0.29) for a in ring_], "painted",
               (s, 0, 0), uv=[(0.625 - s * math.cos(a) * 0.115, 0.625 + math.sin(a) * 0.115) for a in ring_], glow=0.25, tone=0.55)
    if L == 0:
        for i in range(n_):
            a, c = math.tau * i / n_, math.tau * (i + 1) / n_
            q = [(sx + d, 1.87 + math.sin(t) * 0.29, sz + 0.485 + math.cos(t) * 0.29) for t, d in ((a, -0.022), (c, -0.022), (c, 0.022), (a, 0.022))]
            toward(b, q, "beam", (0, math.sin((a + c) / 2), math.cos((a + c) / 2)))
    # --- collision ----------------------------------------------------------------------------
    k = 2.45
    b.col_box(TX - 0.2 - k, TX - 0.2 + k, -0.6, 9.0, -k * 0.45, k * 0.45)
    b.col_box(TX - 0.2 - k * 0.45, TX - 0.2 + k * 0.45, -0.6, 9.0, -k, k)
    b.col_tri((TX - 0.2 + 1.1, k), (TX - 0.2 + k, 1.1), (TX - 0.2 + 1.1, 1.1), -0.6, 3)
    b.col_tri((TX - 0.2 - k, 1.1), (TX - 0.2 - 1.1, k), (TX - 0.2 - 1.1, 1.1), -0.6, 3)
    b.col_box(cx - 0.82, cx + 0.82, -0.6, 2.35, 2.2, zf)
    b.col_box(0.0, x1, -0.6, 3.5, -zz, zz)


# crystal ------------------------------------------------------------------------------------
def crystal(b):
    L = b.lod
    shards = [(0, 0, 0.05, -0.02, 0.105, 0.68), (0.16, 0.07, 0.42, 0.1, 0.07, 0.48), (-0.15, 0.05, -0.45, 0.12, 0.075, 0.52),
              (0.04, -0.15, 0.08, -0.5, 0.06, 0.4), (-0.06, 0.17, -0.12, 0.55, 0.055, 0.34), (0.22, -0.08, 0.7, -0.25, 0.045, 0.28),
              (-0.24, -0.09, -0.75, -0.2, 0.04, 0.24), (0.12, 0.19, 0.35, 0.6, 0.038, 0.22), (-0.2, 0.15, -0.6, 0.5, 0.03, 0.17)]
    sides = 6
    if L == 1:
        shards, sides = shards[:6], 4
    if L == 2:
        shards, sides = shards[:3], 3
    e = 0.0015
    for x, z, lx, lz, r, h in shards:
        axis = Vector((lx, 1, lz)).normalized()
        base = Vector((x, 0.02, z))
        a = axis.orthogonal().normalized()
        c = axis.cross(a)
        turn = b.rng.uniform(0, 1)
        ring_ = lambda d, rr: [base + axis * d + (a * math.cos(math.tau * i / sides + turn) + c * math.sin(math.tau * i / sides + turn)) * rr
                               for i in range(sides)]
        lo, hi = ring_(-0.06, r * 0.85), ring_(h * 0.76, r)
        tip = base + axis * h
        u, v = CYAN
        uv = [(u - e, v - e), (u + e, v - e), (u + e, v + e), (u - e, v + e)]
        for i in range(sides):
            j = (i + 1) % sides
            tone = b.tone(0.14, 0.2)
            mid = lo[i] + lo[j] - ring_(-0.06, 0)[0] * 2
            for pts, g in (([lo[i], lo[j], hi[j], hi[i]], (0.05, 0.05, 0.3, 0.3)), ([hi[i], hi[j], tip], (0.4, 0.4, 0.7))):
                d = (pts[1] - pts[0]).cross(pts[2] - pts[0])
                if d.dot(mid) < 0:
                    pts, g = pts[::-1], g[::-1]
                b.face(pts, "painted", uv=uv[: len(pts)], glow=list(g), tone=tone, grime=0.85)
    if L < 2:
        for x, z, r in ((0, 0, 0.27), (0.24, 0.1, 0.14), (-0.22, -0.1, 0.16), (-0.16, 0.2, 0.12), (0.12, -0.22, 0.13)):
            b.lump((x, 0.0, z), r, "rubble", tone=0.3, moss=0.25, squash=(1.1, 0.75, 1.0))
    else:
        for i in range(3):
            a, c = math.tau * i / 3, math.tau * (i + 1) / 3
            toward(b, [(math.cos(a) * 0.38, -0.05, math.sin(a) * 0.38), (math.cos(c) * 0.38, -0.05, math.sin(c) * 0.38), (0, 0.2, 0)],
                   "rubble", (math.cos((a + c) / 2), 0.8, math.sin((a + c) / 2)), tone=0.3)
    b.col_box(-0.3, 0.3, -0.3, 0.45, -0.28, 0.28)


# export -------------------------------------------------------------------------------------
KITS = {
    "well": (well, well_col),
    "bridge": (bridge, bridge_col),
    "runestone": (runestone, runestone_col),
    "wardpost": (wardpost, wardpost_col),
    "shrine": (shrine, shrine_col),
    "wheel": (wheel, wheel_col),
    "gravestone_a": (gravestone_a, lambda c: c.box((0, 0.3, 0), (0.56, 1.1, 0.18))),
    "gravestone_b": (gravestone_b, lambda c: c.box((0, 0.4, 0), (0.46, 1.4, 0.16))),
    "cross": (cross, lambda c: c.box((0, 0.35, 0), (0.14, 1.4, 0.1))),
}


HOUSES = {"church": church, "smithy": smithy, "grindwheel": grindwheel, "mill": mill, "mage_house": mage_house, "crystal": crystal}


def build(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if name in HOUSES:
        timber.build_kit(name, HOUSES[name], amp=0.0 if name == "grindwheel" else 0.012)  # a wheel must run true
        return
    make, col = KITS[name]
    counts = []
    for level in range(3):
        k = Kit(name, level)
        make(k)
        k.make("%s_LOD%d" % (name, level))
        counts.append(k.triangles())
    c = Col()
    col(c)
    c.make(name + "_COL")
    counts.append(c.triangles())
    bpy.ops.export_scene.gltf(filepath=str(OUT / (name + ".glb")), export_format="GLB", export_image_format="NONE",
                              export_normals=True, export_texcoords=True, export_tangents=False, export_apply=True,
                              export_vertex_color="ACTIVE", export_active_vertex_color_when_no_material=True,
                              export_materials="EXPORT", export_cameras=False, export_lights=False)
    print("KIT %-13s tris %s" % (name, counts), flush=True)


if __name__ == "__main__":
    for name in sys.argv[1:] or [*KITS, *HOUSES]:
        build(name)
