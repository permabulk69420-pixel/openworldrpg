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
    if k.level < 2:
        k.lathe([(1.02, -0.6), (1.04, 0.05), (1.0, 0.45), (0.99, 0.76)], seg, "rubble", wobble=0.05)
        if k.level == 0:  # packing under the coping, seen through its joints
            inner, outer = ring(seg, 0.69), ring(seg, 1.0)
            for i in range(seg):
                j = (i + 1) % seg
                k.face([V(inner[i][0], 0.755, inner[i][1]), V(outer[i][0], 0.755, outer[i][1]),
                        V(outer[j][0], 0.755, outer[j][1]), V(inner[j][0], 0.755, inner[j][1])], "rubble", r=0.45)
        # the shaft, dark going down
        k.lathe([(0.7, 0.76), (0.69, 0.3), (0.68, -0.5)], seg, "rubble",
                r=lambda p: clamp(0.2 + p.y * 0.55, 0.12, 0.7))
        k.face([V(x, -0.45, z) for x, z in ring(seg, 0.69)], "iron", tone=0.05, r=0.1, g=0)
        if k.level == 0:
            n = 15
            for i in range(n):
                a = TAU * i / n + 0.1
                rot = Matrix.Rotation(a, 3, "Y")
                k.block(rot @ V(0.875, 0.815 + k.rng.uniform(-0.012, 0.012), 0), (0.4, 0.13, TAU * 0.875 / n - 0.015),
                        "ashlar", rot=rot, bevel=0.022, jitter=0.012, tone=k.tone(0.5, 0.2))
        else:
            k.lathe([(1.07, 0.74), (1.07, 0.87), (0.68, 0.87), (0.68, 0.74)], seg, "ashlar", smooth=False)
    else:
        k.lathe([(1.04, -0.6), (1.05, 0.86), (0.7, 0.86), (0.66, 0.6)], seg, "rubble", smooth=False)
        k.face([V(x, 0.6, z) for x, z in ring(seg, 0.66)], "iron", tone=0.05, r=0.2)
    for s in (-1, 1):
        k.beam((s * 0.93, 0.2, 0), (s * 0.9, 2.56, 0), 0.14, 0.14, bevel=0.018)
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
        for i in range(6):  # rope wound on the drum
            x = -0.14 + i * 0.045
            k.tube([V(x, 1.5 + 0.128 * math.cos(TAU * t / 9), 0.128 * math.sin(TAU * t / 9)) for t in range(10)],
                   0.018, 3, "straw", tone=0.2)
        # rope down to the bucket standing on the rim
        k.tube([(0.1, 1.5, 0.125), (0.12, 1.3, 0.3), (0.2, 1.21, 0.82)], 0.016, 4, "straw", tone=0.2)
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
                for f in [q] + sides:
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
                k.face(q, "rubble", tone=0.55, r=None if out > 0 else 0.85)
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
                weather=True, smooth=False):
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
            p = V(ex * shrink * k_, y, ez * shrink * k_)
            if t > 0.9:
                p.y += 0.16 * noise.noise(V(ca * 2 + phase, 3.1, sa * 2)) * height / 3
            row.append(base + rot @ p)
        rows.append(row)
        uv.append([((wx + wz) * 2 * j / seg / PER[mat] + o[0], y / PER[mat] + o[1]) for j in range(seg + 1)])
    k.grid(rows, mat, uv, closed=True, smooth=smooth, tone=tone)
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
    levels = [-0.1, 0.0, 0.12, 0.28, 0.44, 0.6, 0.74, 0.86, 0.94, 1.0]
    if L == 1:
        levels = [-0.1, 0.12, 0.44, 0.74, 0.92, 1.0]
    if L == 2:
        levels = [-0.1, 0.5, 0.86, 1.0]
    seg = (20, 12, 7)[L]
    plain = k.weather
    k.weather = lambda p, n: (lambda r, g: (clamp(r * (0.8 + 0.35 * noise.noise(p * 3.1)), 0.3, 1),
                                            clamp(g + 0.3 * clamp(noise.noise(p * 1.6 + V(5, 0, 0)) * 2), 0, 0.5)))(*plain(p, n))
    rows = rough_stone(k, (0, 0, 0), 3.1, 0.92, 0.5, seg, levels, "lime", rot=STONE_LEAN, amp=0.07, tone=0.1)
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
    # ring of small stones
    for i in range(7):
        a = TAU * (i + 0.5) / 7 + k.rng.uniform(-0.12, 0.12)
        c = V(math.cos(a) * 2.2, -0.1, math.sin(a) * 2.2)
        h = k.rng.uniform(0.38, 0.68)
        rot = Matrix.Rotation(-a + math.pi / 2, 3, "Y") @ Matrix.Rotation(k.rng.uniform(-0.16, 0.16), 3, "X")
        tone = k.tone(0.14, 0.08)
        if L == 2:
            rough_stone(k, c, h, 0.38, 0.26, 4, [0, 1.0], "lime", rot=rot, tone=tone)
        else:
            rough_stone(k, c, h, 0.4, 0.27, 9 if L == 0 else 5, [0, 0.35, 0.75, 1.0] if L == 0 else [0, 0.7, 1.0],
                        "lime", rot=rot, tone=tone, amp=0.16, top=0.4)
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
def slab(k, outline, depth, mat, rot, tone, base=V(0, 0, 0)):
    """Extrudes a front outline of (x, y) into a leaning, chamfered slab."""
    b = 0.018 if k.level == 0 else 0.0
    cx = sum(p[0] for p in outline) / len(outline)
    cy = sum(p[1] for p in outline) / len(outline)

    def pt(p, z, inset=0.0):
        x, y = p
        d = math.hypot(x - cx, y - cy) or 1
        return base + rot @ V(x - (x - cx) / d * inset, y - (y - cy) / d * inset, z)

    h = depth / 2
    o = (k.rng.random(), k.rng.random())
    n = len(outline)
    front = [pt(p, h, b) for p in outline]
    back = [pt(p, -h, b) for p in outline]
    k.face(front, mat, tone=tone, off=o)
    k.face(back[::-1], mat, tone=tone, off=o)
    for i in range(n):
        j = (i + 1) % n
        a, c = outline[i], outline[j]
        if a[1] < -0.2 and c[1] < -0.2:
            continue
        fa, fc = pt(a, h - b), pt(c, h - b)
        ba, bc = pt(a, -h + b), pt(c, -h + b)
        k.face([fa, ba, bc, fc], mat, tone=tone)
        if b:
            k.face([front[i], fa, fc, front[j]], mat, tone=tone)
            k.face([ba, back[i], back[j], bc], mat, tone=tone)


def carve(k, rot, depth, marks):
    for a, c in marks:
        p, q = rot @ V(a[0], a[1], depth / 2 + 0.003), rot @ V(c[0], c[1], depth / 2 + 0.003)
        d = (q - p).normalized()
        n = rot @ Z
        s = n.cross(d) * 0.013
        k.face([p - s, q - s, q + s, p + s], "lime", tone=0.0, r=0.45, g=0)


def gravestone_a(k):
    k.moss = 1.1
    L = k.level
    rot = Matrix.Rotation(math.radians(7), 3, "Z") @ Matrix.Rotation(math.radians(-9), 3, "X")
    n = (8, 4, 2)[L]
    top = [(math.cos(math.pi * i / n) * 0.29, 0.58 + math.sin(math.pi * i / n) * 0.27) for i in range(n + 1)]
    slab(k, [(-0.26, -0.3), (0.26, -0.3)] + top, 0.14, "lime", rot, 0.1)
    if L == 0:
        carve(k, rot, 0.14, [((0, 0.45), (0, 0.72)), ((-0.1, 0.63), (0.1, 0.63)), ((-0.15, 0.34), (0.14, 0.345)),
                             ((-0.13, 0.27), (0.09, 0.268))])


def gravestone_b(k):
    k.moss = 1.0
    L = k.level
    rot = Matrix.Rotation(math.radians(-8), 3, "Z") @ Matrix.Rotation(math.radians(5), 3, "X")
    n = (16, 8, 6)[L]
    cy, rad = 0.82, 0.27
    start, end = -math.pi / 2 + 0.5, math.pi * 1.5 - 0.5
    disc = [(math.cos(start + (end - start) * i / n) * rad, cy + math.sin(start + (end - start) * i / n) * rad)
            for i in range(n + 1)]
    outline = [(-0.19, -0.3), (0.19, -0.3), (0.12, 0.5)] + disc + [(-0.12, 0.5)]
    slab(k, outline, 0.13, "lime", rot, 0.14)
    if L == 0:
        carve(k, rot, 0.13, [((0, 0.65), (0, 0.99)), ((-0.17, 0.82), (0.17, 0.82))])
        m = 14
        carve(k, rot, 0.13, [((math.cos(TAU * i / m) * 0.2, cy + math.sin(TAU * i / m) * 0.2),
                              (math.cos(TAU * (i + 1) / m) * 0.2, cy + math.sin(TAU * (i + 1) / m) * 0.2))
                             for i in range(m)])


def cross(k):
    L = k.level
    k.moss = 0.9
    rot = Matrix.Rotation(math.radians(10), 3, "Z") @ Matrix.Rotation(math.radians(4), 3, "X")
    bev = 0.012
    k.beam(rot @ V(0, -0.35, 0), rot @ V(0, 1.12, 0), 0.09, 0.07, bevel=bev, tone=0.65)
    k.beam(rot @ V(-0.3, 0.8, 0.045), rot @ V(0.3, 0.815, 0.045), 0.085, 0.045, bevel=bev, tone=0.55)
    if L < 2:
        for s in (-1, 1):
            k.beam(rot @ V(0, 1.24, 0.01), rot @ V(s * 0.24, 1.02, 0.01), 0.025, 0.13, "boards", bevel=0.005,
                   side=rot @ V(s * 0.22, 0.24, 0), tone=0.4)
    if L == 0:
        for x in (-0.03, 0.03):
            k.block(rot @ V(x, 0.81, 0.072), (0.016, 0.016, 0.012), "iron", rot=rot, skip=("-z",))
        k.block((0, 0.03, 0), (0.42, 0.1, 0.34), "rubble", bevel=0.04, jitter=0.04, skip=("-y",))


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
    """A small ember: an octahedron painted with one spot of glowing paint."""
    c = Vector(c)
    px = [c + Vector((r, 0, 0)), c + Vector((0, 0, -r)), c + Vector((-r, 0, 0)), c + Vector((0, 0, r))]
    u, v = spot
    e = 0.0015
    for i in range(4):
        for apex, order in ((c + Vector((0, r * 0.7, 0)), 1), (c - Vector((0, r * 0.4, 0)), -1)):
            tri = [px[i], px[(i + 1) % 4], apex][::order]
            b.face(tri, "painted", uv=[(u - e, v - e), (u + e, v - e), (u, v + e)], glow=glow, tone=0.5)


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


def forge(b):
    L = b.lod
    x, z = -2.1, -0.35
    # hearth of stone courses with a raised rim
    b.box((x - 0.95, -0.2, z - 0.6), (x + 0.95, 0.82, z + 0.6), "rubble", skip=("-y", "+y"), grime=0.75, tone=0.4)
    for x0, x1, z0, z1 in ((-0.99, 0.99, 0.4, 0.66), (-0.99, -0.66, -0.64, 0.4), (0.66, 0.99, -0.64, 0.4),
                           (-0.66, 0.66, -0.64, -0.4)):
        b.box((x + x0, 0.82, z + z0), (x + x1, 0.96, z + z1), "ashlar", skip=("-y",), tone=b.tone(0.12, 0.38), grime=0.7)
    b.face([(x - 0.66, 0.86, z + 0.4), (x + 0.66, 0.86, z + 0.4), (x + 0.66, 0.86, z - 0.4), (x - 0.66, 0.86, z - 0.4)],
           "iron", tone=0.05, grime=0.3)
    if L == 0:
        for i in range(46):
            dx, dz = b.rng.gauss(0, 0.2), b.rng.gauss(0, 0.13)
            if abs(dx) > 0.55 or abs(dz) > 0.33:
                continue
            hot = dx * dx + dz * dz < 0.05 and b.rng.random() < 0.75
            y = 0.875 + 0.09 * math.exp(-(dx * dx + dz * dz) / 0.06)
            if hot:
                glowing(b, (x + dx, y, z + dz), b.rng.uniform(0.035, 0.065))
            else:
                b.lump((x + dx, y, z + dz), b.rng.uniform(0.04, 0.075), "iron", tone=0.1, grime=0.5)
        rod(b, (x + 0.15, 0.92, z), (x + 0.9, 0.99, z + 0.45), 0.018)
    else:
        u, v = AMBER
        b.face([(x - 0.35, 0.93, z + 0.2), (x + 0.35, 0.93, z + 0.2), (x + 0.35, 0.93, z - 0.2), (x - 0.35, 0.93, z - 0.2)],
               "painted", uv=[(u, v), (u + 0.001, v), (u + 0.001, v + 0.001), (u, v + 0.001)], glow=1.0)
    # hood and stack, on two iron legs at the front
    taper(b, (x - 0.9, x + 0.9, z - 0.66, z + 0.55), (x - 0.34, x + 0.34, z - 0.62, z - 0.02), "daub", 1.85, 2.75,
          tone=0.35, grime=0.55)
    b.box((x - 0.94, 1.76, z + 0.5), (x + 0.94, 1.87, z + 0.6), "beam", grime=0.6)
    for s in (-1, 1):
        b.box((x + s * 0.94 - 0.05, 1.76, z - 0.66), (x + s * 0.94 + 0.05, 1.87, z + 0.5), "beam", grime=0.6)
        if L < 2:
            rod(b, (x + s * 0.9, 0.9, z + 0.55), (x + s * 0.9, 1.8, z + 0.55), 0.03)
    if L == 0:
        b.face([(x - 0.9, 1.85, z - 0.66), (x + 0.9, 1.85, z - 0.66), (x + 0.9, 1.85, z + 0.55), (x - 0.9, 1.85, z + 0.55)],
               "iron", tone=0.05, grime=0.25)
    timber.chimney(b, x, z - 0.32, 2.7, 5.35, w=0.72, d=0.6)
    # the great bellows on their frame, blowing from the west
    if L < 2:
        nose = Vector((x - 1.0, 0.95, z))
        for s, y in ((1, 1.17), (-1, 0.73)):
            board = [nose + Vector((0, s * 0.03, -0.05)), Vector((x - 1.45, y, z - 0.42)), Vector((x - 1.95, y, z - 0.3)),
                     Vector((x - 1.95, y, z + 0.3)), Vector((x - 1.45, y, z + 0.42)), nose + Vector((0, s * 0.03, 0.05))]
            toward(b, board, "plank", (0, 1, 0), tone=0.25)
            toward(b, [p - Vector((0, 0.04, 0)) for p in board], "plank", (0, -1, 0), tone=0.2)
            for i in range(6):
                p, q = board[i], board[(i + 1) % 6]
                toward(b, [p, q, q - Vector((0, 0.04, 0)), p - Vector((0, 0.04, 0))], "plank",
                       (p + q) / 2 - Vector((x - 1.6, y, z)), tone=0.3)
        upper = [(x - 1.45, z - 0.41), (x - 1.95, z - 0.3), (x - 1.95, z + 0.3), (x - 1.45, z + 0.41)]
        ring_ = [(x - 1.08, z - 0.06)] + upper + [(x - 1.08, z + 0.06)]
        for (ax, az), (cx, cz) in zip(ring_, ring_[1:]):
            mx, mz = (ax + cx) / 2, (az + cz) / 2
            out = Vector((mx - (x - 1.6), 0, mz - z)).normalized()
            fold = [Vector((ax, 0.74, az)), Vector((cx, 0.74, cz)), Vector((cx, 0.95, cz)) + out * 0.07,
                    Vector((ax, 0.95, az)) + out * 0.07]
            toward(b, fold, "beam", out, tone=0.75)
            fold = [fold[3], fold[2], Vector((cx, 1.14, cz)), Vector((ax, 1.14, az))]
            toward(b, fold, "beam", out, tone=0.65)
        rod(b, nose, (x - 0.9, 0.95, z), 0.035)
        for dz in (-0.34, 0.34):
            b.box((x - 1.68, -0.2, z + dz - 0.05), (x - 1.56, 0.7, z + dz + 0.05), "beam", skip=("-y",))
        b.box((x - 1.68, 0.62, z - 0.39), (x - 1.56, 0.69, z + 0.39), "beam")
        b.cyl((x - 1.7, 1.55, z - 0.5), (x - 1.7, 1.55, z + 0.5), 0.045, sides=6)  # rocker
        b.box((x - 1.76, -0.2, z - 0.56), (x - 1.64, 1.6, z - 0.46), "beam", skip=("-y",))
        rod(b, (x - 1.7, 1.55, z), (x - 1.82, 1.18, z), 0.012)


def smithy_yard(b):
    """Anvil, trough, rack, stores: what a smith leaves about."""
    L = b.lod
    ax, az = -0.25, 1.35
    turned(b, (ax, 0, az), [(0.34, -0.2), (0.29, 0.1), (0.27, 0.55)], 10, "beam", tone=0.6)
    if L < 2:
        b.face([(ax + math.cos(a) * 0.27, 0.55, az - math.sin(a) * 0.27) for a in [math.tau * i / 10 for i in range(10)]],
               "plank", tone=0.3, grime=0.7)
    taper(b, (ax - 0.19, ax + 0.19, az - 0.12, az + 0.12), (ax - 0.1, ax + 0.1, az - 0.065, az + 0.065), "iron", 0.55, 0.66,
          tone=0.45)
    taper(b, (ax - 0.1, ax + 0.1, az - 0.065, az + 0.065), (ax - 0.21, ax + 0.23, az - 0.085, az + 0.085), "iron", 0.66, 0.74,
          tone=0.45)
    b.box((ax - 0.21, 0.74, az - 0.09), (ax + 0.23, 0.82, az + 0.09), "iron", tone=0.6)
    b.cyl((ax - 0.21, 0.775, az), (ax - 0.45, 0.79, az), 0.07, 0.008, sides=7, mat="iron", tone=0.5, caps=(False, False))
    if L == 0:  # hammer lying on the face, a hot bar in tongs
        rod(b, (ax + 0.02, 0.835, az + 0.02), (ax + 0.1, 0.84, az + 0.34), 0.016, "plank", 5)
        b.box((ax - 0.06, 0.82, az - 0.02), (ax + 0.1, 0.875, az + 0.05), "iron", tone=0.3)
    # quench trough of planks on two sleepers
    tx, tz = 0.9, 0.25
    for s in (-1, 1):
        b.box((tx - 0.62, -0.05, tz + s * 0.27 - 0.035), (tx + 0.62, 0.58, tz + s * 0.27 + 0.035), "boards", tone=b.tone(0.1, 0.4))
        b.box((tx + s * 0.55 - 0.035, 0.02, tz - 0.235), (tx + s * 0.55 + 0.035, 0.55, tz + 0.235), "boards", tone=0.38,
              skip=("-z", "+z", "-y"))
    b.face([(tx - 0.52, 0.47, tz + 0.235), (tx + 0.52, 0.47, tz + 0.235), (tx + 0.52, 0.47, tz - 0.235),
            (tx - 0.52, 0.47, tz - 0.235)], "iron", tone=0.3, grime=0.5)
    if L == 0:
        for s in (-0.4, 0.4):
            for dz in (-0.31, 0.31):
                b.box((tx + s - 0.02, 0.0, tz + dz - 0.008), (tx + s + 0.02, 0.6, tz + dz + 0.008), "iron", tone=0.3)
    # tool rack on the workshop wall
    if L < 2:
        wz = -1.06
        for y in (1.55, 1.95):
            b.box((0.55, y, wz - 0.02), (2.35, y + 0.09, wz + 0.05), "plank", skip=("-z",), tone=0.35)
    if L == 0:
        for i in range(5):  # tongs
            x = 0.68 + i * 0.17
            lean = b.rng.uniform(-0.03, 0.03)
            for s in (-1, 1):
                rod(b, (x + s * 0.035, 1.98, wz + 0.07), (x - s * 0.012 + lean, 1.62, wz + 0.08), 0.009, sides=3)
                rod(b, (x - s * 0.012 + lean, 1.62, wz + 0.08), (x + s * 0.028 + lean, 1.42, wz + 0.08), 0.013, sides=3)
        for i in range(4):  # hammers
            x = 1.62 + i * 0.2
            drop = b.rng.uniform(0.3, 0.45)
            rod(b, (x, 2.0, wz + 0.07), (x, 2.0 - drop, wz + 0.075), 0.016, "plank", 5)
            b.box((x - 0.06, 1.95 - drop, wz + 0.035), (x + 0.06, 2.03 - drop, wz + 0.115), "iron", tone=0.35)
        for i in range(6):  # horseshoes on pegs
            arch_strip(b, (0.72 + i * 0.29, 1.3, wz + 0.035), 0.065, 0.024, -0.5, math.pi + 0.5, 8, tone=0.45)
        # stock bars leaning in the corner
        for i in range(7):
            x = 2.55 + i * 0.06
            rod(b, (x, 0, -0.7 - b.rng.random() * 0.15), (x + b.rng.uniform(-0.05, 0.08), 1.6 + b.rng.random() * 0.5, -1.03), 0.014)
        # charcoal heap and basket
        for i in range(34):
            r, a = abs(b.rng.gauss(0, 0.24)), b.rng.uniform(0, math.tau)
            b.lump((-3.7 + math.cos(a) * r, max(0.03, 0.26 - r * 0.45), 0.85 + math.sin(a) * r * 0.8), b.rng.uniform(0.07, 0.11),
                   "iron", tone=0.08, grime=0.55)
        # a cart wheel waiting for its tyre
        wx, wy, wz2 = 3.75, 0.52, -0.82
        arch_strip(b, (wx, wy, wz2), 0.45, 0.075, 0, math.tau, 18, "beam", 0.5)
        for i in range(8):
            a = math.tau * i / 8
            rod(b, (wx, wy, wz2), (wx + math.cos(a) * 0.47, wy + math.sin(a) * 0.47, wz2), 0.022, "beam", caps=(False, True))
        b.cyl((wx, wy, wz2 - 0.06), (wx, wy, wz2 + 0.1), 0.085, sides=8, tone=0.4)
    elif L == 1:
        b.lump((-3.7, 0.1, 0.85), 0.35, "iron", tone=0.08)
    # grindstone by the right hand post
    if L < 2:
        gx, gz = 2.7, 2.55
        b.cyl((gx, 0.72, gz - 0.07), (gx, 0.72, gz + 0.07), 0.36, sides=14, mat="ashlar", side=(1, 0, 0), tone=0.55)
        for s in (-1, 1):
            for t in (-1, 1):
                pole(b, (gx + t * 0.36, -0.05, gz + s * 0.14), (gx + t * 0.04, 0.72, gz + s * 0.14), 0.065, out=(0, 0, s))
        rod(b, (gx, 0.72, gz - 0.2), (gx, 0.72, gz + 0.2), 0.022)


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


# mill ---------------------------------------------------------------------------------------
def sack(b, c, r=0.3, h=0.55, lean=0.0, tone=0.62):
    """A tied sack of grain."""
    c = Vector(c)
    if b.lod == 2:
        return
    sides = 9 if b.lod == 0 else 6
    prof = [(0.6, 0.0), (0.98, 0.14), (1.0, 0.45), (0.82, 0.72), (0.34, 0.9), (0.18, 0.93), (0.3, 1.04), (0.05, 1.05)]
    if b.lod:
        prof = [prof[0], prof[2], prof[5], prof[7]]
    for (r0, y0), (r1, y1) in zip(prof, prof[1:]):
        b.cyl(c + Vector((lean * y0 * h, y0 * h, 0)), c + Vector((lean * y1 * h, y1 * h, 0)), r0 * r, r1 * r,
              sides=sides, mat="linen", caps=(y0 == 0.0 and c.y > 0.3, False), side=(1, 0, 0), tone=tone, grime=0.85)


def millstone(b, c, r, thick, turn=0.0, tip=0.0):
    c = Vector(c)
    if b.lod == 2:
        return
    axis = Matrix.Rotation(turn, 3, "Y") @ Matrix.Rotation(tip, 3, "X") @ Vector((0, 0, 1))
    n = 16 if b.lod == 0 else 8
    b.cyl(c - axis * thick / 2, c + axis * thick / 2, r, sides=n, mat="ashlar", tone=0.45)
    if b.lod == 0:
        b.cyl(c + axis * thick / 2, c + axis * (thick / 2 + 0.012), 0.09, sides=8, mat="iron", tone=0.3)


def mill(b):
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
            turned(b, (x, y, z), prof, 9 if L == 0 else 5, "daub", tone=tone)
            if L == 0:
                b.face([(x + math.cos(a) * 0.088 * k, y + 0.466 * k, z - math.sin(a) * 0.088 * k)
                        for a in [math.tau * i / 9 for i in range(9)]], "iron", tone=0.1, grime=0.3)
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


HOUSES = {"church": church, "smithy": smithy, "mill": mill, "mage_house": mage_house, "crystal": crystal}


def build(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if name in HOUSES:
        timber.build_kit(name, HOUSES[name])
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
