"""The things between the houses: fences, carts, stalls and the clutter of daily life.

    python3 /home/claude/work/hh/bl.py - tools/props.py [kit ...]

Everything is modelled here in glTF axes (+Y up, front +Z, metres) from rings lofted into solids, and
turned into Blender's Z up only when the mesh is made. Material names pick the layer of the town stack.
"""

import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

V = Vector
TAU = math.tau
OUT = Path(__file__).resolve().parent.parent / "kits"

PER_TILE = dict(lime=2.5, daub=2.5, beam=1.5, boards=2.0, rubble=2.2, ashlar=2.5, thatch=2.2, shingle=2.0, tile=2.0,
                straw=1.5, plank=1.6, iron=1.0, linen=0.8, painted=1.0, leather=1.0, coal=1.0,
                floor=1.8, smoke=2.4, wool=0.45, pot=0.55, pewter=0.45, food=1.0, wax=0.25, flag=1.5)
BOARD = 1 / 9  # one board of the "boards" layer, in tiles


def square(col, row, x0=0.0, y0=0.0, x1=1.0, y1=1.0):
    """Part of a square of the painted sheet as (u0, v0, u1, v1); x and y run right and up inside it."""
    base_u, base_v = col / 4, 1 - (row + 1) / 4
    return base_u + x0 / 4, base_v + y0 / 4, base_u + x1 / 4, base_v + y1 / 4


WATER = square(0, 0, 0.14, 0.60, 0.19, 0.66)
RED = square(2, 3, 0.14, 0.04, 0.26, 0.30)
GREEN = square(0, 1, 0.12, 0.62, 0.30, 0.86)
BLUE = square(2, 1, 0.12, 0.12, 0.30, 0.34)
LAMP = square(3, 0, 0.04, 0.04, 0.96, 0.96)
NOTICES = square(0, 3, 0.01, 0.01, 0.99, 0.99)


def R(*key):
    return random.Random(":".join(map(str, key)))


class Kit:
    def __init__(self):
        self.parts = []  # (verts, faces[(indices, uvs, material)], smooth, tone, ao, moss, glow)
        self.boxes = []

    # ---- the one primitive

    def loft(self, rings, mat="beam", smooth=False, caps=(True, True), tone=0.5, ao=1.0, moss=0.0, glow=0.0,
             rect=None, side_mats=None, cap_mat=None, grain_u=None, per_tile=None, shift=None, u_span=None, solid=True):
        """Skin rings of points (all the same count) into a tube; winding is turned outwards by volume."""
        rings = [[V(p) for p in ring] for ring in rings]
        n = len(rings[0])
        verts, index = [], []
        for ring in rings:
            spread = max((p - ring[0]).length for p in ring)
            if spread < 1e-5:
                verts.append(ring[0])
                index.append([len(verts) - 1] * n)
            else:
                index.append(list(range(len(verts), len(verts) + n)))
                verts.extend(ring)
        big = max(rings, key=lambda r: sum((r[k] - r[k - 1]).length for k in range(n)))
        arc = [0.0]
        for k in range(n):
            arc.append(arc[-1] + (big[(k + 1) % n] - big[k]).length)
        along = [[0.0] * n]
        for i in range(1, len(rings)):
            along.append([along[-1][k] + (rings[i][k] - rings[i - 1][k]).length for k in range(n)])
        scale = per_tile or PER_TILE[mat]
        rnd = shift or R(len(self.parts), round(verts[0].x, 3), round(verts[0].z, 3))
        du, dv = rnd.random(), rnd.random()
        length = max(along[-1]) or 1.0
        swap = mat == "plank" if grain_u is None else grain_u

        def uv(k, i, m):
            if rect or (m == "painted"):
                r = rect or square(0, 0)
                return (r[0] + (r[2] - r[0]) * arc[k] / arc[-1], r[1] + (r[3] - r[1]) * along[i][k % n] / length)
            if u_span or m == "boards" and arc[-1] / scale < BOARD * 4:
                board = int(du * 9)
                u = board * BOARD + 0.008 + (arc[k] / arc[-1]) * (BOARD - 0.016)
            else:
                u = arc[k] / scale + du
            v = along[i][k % n] / scale + dv
            return (v, u) if swap else (u, v)

        faces = []
        for i in range(len(rings) - 1):
            for k in range(n):
                m = side_mats[k] if side_mats else mat
                corners = [(index[i][k], k, i), (index[i][(k + 1) % n], k + 1, i),
                           (index[i + 1][(k + 1) % n], k + 1, i + 1), (index[i + 1][k], k, i + 1)]
                seen, idx, uvs = set(), [], []
                for vi, kk, ii in corners:
                    if vi not in seen:
                        seen.add(vi)
                        idx.append(vi)
                        uvs.append(uv(kk, ii, m))
                if len(idx) > 2:
                    faces.append((idx, uvs, m))
        ends = []
        for end, i, order in ((0, 0, range(n - 1, -1, -1)), (1, len(rings) - 1, range(n))):
            idx = [index[i][k] for k in order]
            if len(set(idx)) < 3:
                continue
            ring = [verts[j] for j in idx]
            centre = sum(ring, V()) / len(ring)
            normal = V()
            for a, b in zip(ring, ring[1:] + ring[:1]):
                normal += (a - centre).cross(b - centre)
            normal.normalize()
            side = normal.orthogonal().normalized()
            up = normal.cross(side)
            m = cap_mat or mat
            s = per_tile or PER_TILE[m]
            flat = [((p - centre).dot(side), (p - centre).dot(up)) for p in ring]
            if rect or m == "painted":
                r = rect or square(0, 0)
                wide = max(max(abs(a), abs(b)) for a, b in flat) or 1
                uvs = [(r[0] + (r[2] - r[0]) * (0.5 + a / wide / 2), r[1] + (r[3] - r[1]) * (0.5 + b / wide / 2)) for a, b in flat]
            else:
                uvs = [(a / s + du, b / s + dv) for a, b in flat]
            ends.append((end, idx, uvs, m, centre, ring))
        if solid:
            volume = 0.0
            for idx, _, _ in faces:
                a = verts[idx[0]]
                for j in range(1, len(idx) - 1):
                    volume += a.dot(verts[idx[j]].cross(verts[idx[j + 1]]))
            for _, idx, _, _, _, ring in ends:
                for j in range(1, len(ring) - 1):
                    volume += ring[0].dot(ring[j].cross(ring[j + 1]))
            if volume < 0:
                faces = [(i[::-1], u[::-1], m) for i, u, m in faces]
                ends = [(e, i[::-1], u[::-1], m, c, r[::-1]) for e, i, u, m, c, r in ends]
        self.parts.append((verts, faces, smooth, tone, ao, moss, glow))
        cap_faces, cap_verts = [], []
        for end, idx, uvs, m, _, ring in ends:
            if caps[end]:
                base = len(cap_verts)
                cap_verts.extend(ring)
                cap_faces.append((list(range(base, base + len(ring))), uvs, m))
        if cap_faces:
            self.parts.append((cap_verts, cap_faces, False, tone, ao, moss, glow))

    # ---- shapes made of it

    def tube(self, points, radii, sides=6, mat="beam", rough=0.0, squash=1.0, smooth=True, caps=(True, True), seed=0,
             roll=0.0, **kw):
        """A limb along a polyline; squash scales the section across the first normal (near vertical)."""
        pts = [V(p) for p in points]
        radii = radii if isinstance(radii, (list, tuple)) else [radii] * len(pts)
        tangents = [(pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(len(pts))]
        t = tangents[0]
        normal = V((0, 1, 0)) if abs(t.y) < 0.9 else V((1, 0, 0))
        rnd = R("tube", seed, sides)
        shape = [1 + rnd.uniform(-rough, rough) for _ in range(sides)]
        rings = []
        for i, (p, t) in enumerate(zip(pts, tangents)):
            normal = (normal - t * normal.dot(t)).normalized()
            other = t.cross(normal)
            ring = []
            for k in range(sides):
                a = TAU * k / sides + roll
                r = radii[i] * shape[k] * (1 + rnd.uniform(-rough, rough) * 0.4 * (0 < i < len(pts) - 1))
                ring.append(p + normal * math.cos(a) * r + other * math.sin(a) * r * squash)
            rings.append(ring)
        self.loft(rings, mat, smooth=smooth, caps=caps, **kw)

    def beam(self, a, b, w, h=None, mat="beam", bend=0.0, seg=1, jitter=0.004, chamfer=0.0, up=(0, 1, 0), taper=1.0,
             seed=0, **kw):
        """Squared timber from a to b, w wide (sideways) and h deep (towards up)."""
        a, b = V(a), V(b)
        h = h or w
        t = (b - a).normalized()
        up = V(up)
        if abs(t.dot(up.normalized())) > 0.95:
            up = V((1, 0, 0)) if abs(t.x) < 0.9 else V((0, 0, 1))
        up = (up - t * up.dot(t)).normalized()
        side = t.cross(up)
        rnd = R("beam", seed, round(a.x, 3), round(a.y, 3), round(a.z, 3), round(b.x, 3))
        x, y, c = w / 2, h / 2, chamfer
        section = ([(-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c)]
                   if c else [(-x, -y), (x, -y), (x, y), (-x, y)])
        warp = [(rnd.uniform(-jitter, jitter), rnd.uniform(-jitter, jitter)) for _ in section]
        rings = []
        for i in range(seg + 1):
            f = i / seg
            p = a.lerp(b, f) + up * (-bend * math.sin(math.pi * f))
            s = 1 + (taper - 1) * f
            rings.append([p + side * (sx * s + wx) + up * (sy * s + wy) for (sx, sy), (wx, wy) in zip(section, warp)])
        self.loft(rings, mat, **kw)

    def lathe(self, centre, profile, sides, mat, axis=(0, 1, 0), rough=0.0, smooth=True, seed=0, caps=(True, True), **kw):
        """profile is [(radius, height along axis)]."""
        c, axis = V(centre), V(axis).normalized()
        e1 = V((1, 0, 0)) if abs(axis.x) < 0.9 else V((0, 0, 1))
        e1 = (e1 - axis * axis.dot(e1)).normalized()
        e2 = axis.cross(e1)
        rnd = R("lathe", seed, round(c.x, 3), round(c.z, 3), sides)
        lumps = [1 + rnd.uniform(-rough, rough) for _ in range(sides)]
        rings = []
        for r, h in profile:
            ring = []
            for k in range(sides):
                a = TAU * k / sides
                q = r * lumps[k] * (1 + rnd.uniform(-rough, rough) * 0.5)
                ring.append(c + axis * h + (e1 * math.cos(a) + e2 * math.sin(a)) * q)
            rings.append(ring)
        self.loft(rings, mat, smooth=smooth, caps=caps, **kw)

    def lump(self, centre, rx, ry, rz, mat, sides=7, stacks=3, rough=0.12, flat=0.35, seed=0, yaw=0.0, smooth=True, **kw):
        """A rounded irregular mass (stone, sack, loaf, heap) sitting with a flattened underside."""
        c = V(centre)
        rnd = R("lump", seed, round(c.x, 3), round(c.y, 3), round(c.z, 3))
        rot = Matrix.Rotation(yaw, 3, "Y")
        rings = []
        for i in range(stacks + 2):
            a = -math.pi / 2 + math.pi * i / (stacks + 1)
            ring = []
            for k in range(sides):
                b = TAU * k / sides
                q = 1 + rnd.uniform(-rough, rough)
                y = math.sin(a)
                if y < 0:
                    y *= 1 - flat
                p = V((math.cos(a) ** 0.7 * math.cos(b) * rx * q, y * ry * q, math.cos(a) ** 0.7 * math.sin(b) * rz * q))
                if i in (0, stacks + 1):
                    p = V((0, y * ry, 0))
                ring.append(c + rot @ p)
            rings.append(ring)
        self.loft(rings, mat, smooth=smooth, **kw)

    def sheet(self, grid, mat="linen", thick=0.008, rect=None, mats=None, tone=0.5, ao=1.0):
        """Cloth: grid[i][j] points, seen from both sides. mats(i, j) may give (material, rect, tone) per cell."""
        grid = [[V(p) for p in row] for row in grid]
        ni, nj = len(grid), len(grid[0])
        normals = []
        for i in range(ni):
            row = []
            for j in range(nj):
                du = grid[min(i + 1, ni - 1)][j] - grid[max(i - 1, 0)][j]
                dv = grid[i][min(j + 1, nj - 1)] - grid[i][max(j - 1, 0)]
                row.append(du.cross(dv).normalized())
            normals.append(row)
        us, vs = [0.0], [0.0]
        for i in range(1, ni):
            us.append(us[-1] + (grid[i][0] - grid[i - 1][0]).length)
        for j in range(1, nj):
            vs.append(vs[-1] + (grid[0][j] - grid[0][j - 1]).length)
        groups = {}
        for i in range(ni - 1):
            for j in range(nj - 1):
                key = mats(i, j) if mats else (mat, rect, tone)
                groups.setdefault(key, []).append((i, j))
        for (m, r, tn), cells in groups.items():
            for sign in (1, -1):
                verts, faces = [], []
                for i, j in cells:
                    quad = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)][::sign]
                    idx, uvs = [], []
                    for a, b in quad:
                        idx.append(len(verts))
                        verts.append(grid[a][b] + normals[a][b] * (thick / 2 * sign))
                        if r:
                            uvs.append((r[0] + (r[2] - r[0]) * ((a - i) * 0.9), r[1] + (r[3] - r[1]) * ((b - j) * 0.9)))
                        else:
                            uvs.append((us[a] / PER_TILE[m], vs[b] / PER_TILE[m]))
                    faces.append((idx, uvs, m))
                self.parts.append((verts, faces, True, tn, ao, 0.0, 0.0))

    def spike(self, base, tip, r, mat="straw", tone=0.5, ao=1.0):
        """A stalk or splinter: a three sided point, open at the foot."""
        base, tip = V(base), V(tip)
        t = (tip - base).normalized()
        e1 = t.orthogonal().normalized()
        e2 = t.cross(e1)
        ring = [base + (e1 * math.cos(TAU * k / 3) + e2 * math.sin(TAU * k / 3)) * r for k in range(3)]
        self.loft([ring, [tip] * 3], mat, caps=(False, False), tone=tone, ao=ao)

    def tufts(self, centre, rx, ry, rz, count, length, seed, droop=0.5, tone=0.5, r=0.008):
        """Loose stalks sticking out of a rounded heap."""
        rnd = R("tuft", seed)
        c = V(centre)
        for _ in range(count):
            a, e = rnd.uniform(0, TAU), rnd.uniform(0.0, 1.2)
            d = V((math.cos(a) * math.cos(e), math.sin(e), math.sin(a) * math.cos(e)))
            p = c + V((d.x * rx, d.y * ry, d.z * rz)) * 0.94
            out = (d + V((rnd.uniform(-.7, .7), rnd.uniform(-.4, .4) - droop, rnd.uniform(-.7, .7)))).normalized()
            self.spike(p, p + out * length * rnd.uniform(0.5, 1.2), r, tone=tone + rnd.uniform(-.2, .3))

    def col(self, centre, size, yaw=0.0):
        self.boxes.append((V(centre), V(size), yaw))

    # ---- moving a group of parts

    def mark(self):
        return len(self.parts), len(self.boxes)

    def move(self, mark, matrix):
        for i in range(mark[0], len(self.parts)):
            v, *rest = self.parts[i]
            self.parts[i] = ([matrix @ p for p in v], *rest)
        turn = matrix.to_euler("XZY").y if matrix else 0
        for i in range(mark[1], len(self.boxes)):
            c, s, yaw = self.boxes[i]
            self.boxes[i] = (matrix @ c, s, yaw + turn)


def place(x, y, z, yaw=0.0):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Y")


# ------------------------------------------------------------------ fences

RAILS = ((0.30, 0.062), (0.70, 0.066), (1.10, 0.070))


def post(k, x, z, top, r, lod, key, lean=0.02, foot=-0.5, mat="beam"):
    rnd = R("post", key)
    lx, lz = rnd.uniform(-lean, lean), rnd.uniform(-lean, lean)
    if lod == 0:
        pts = [(x, foot, z), (x + lx * .2, 0.05, z + lz * .2), (x + lx * .6, top * .55, z + lz * .7),
               (x + lx, top - .02, z + lz), (x + lx, top + .015, z + lz)]
        radii = [r * 1.05, r * 1.08, r * .98, r * .9, r * .55]
        k.tube(pts, radii, 7, mat, rough=0.14, smooth=False, seed=key, caps=(False, True), tone=rnd.uniform(.3, .7), moss=.15)
    else:
        sides = 5 if lod == 1 else 3
        k.tube([(x, foot, z), (x + lx, top, z + lz)], [r * 1.05, r * .9], sides, mat, caps=(False, lod == 1),
               tone=rnd.uniform(.35, .65), smooth=False)


def rail(k, a, b, r, lod, key, sag=0.0, mat="boards", ends=(True, True)):
    """A split rail; both ends keep the same section and roll, so that lengths meet."""
    rnd = R("rail", key)
    a, b = V(a), V(b)
    n = (4, 2, 1)[lod]
    pts, radii = [], []
    for i in range(n + 1):
        f = i / n
        bow = math.sin(math.pi * f)
        wob = V((0, rnd.uniform(-.016, .016) - sag * bow, rnd.uniform(-.016, .016) + .015 * bow)) if 0 < i < n else V()
        pts.append(a.lerp(b, f) + wob)
        radii.append(r * (rnd.uniform(.82, 1.12) if 0 < i < n else 1.0))
    k.tube(pts, radii, (5, 3, 3)[lod], mat, rough=0.0, smooth=False, squash=0.75, caps=ends if lod < 2 else (False, False),
           roll=0.6, tone=rnd.uniform(.35, .8), moss=.1)


def fence_rail(k, lod, broken=False):
    name = "rail_b" if broken else "rail"
    for x, key in ((-1.5, "a"), (0.0, "m")):
        post(k, x, 0, 1.25, 0.088, lod, name + key)
    for i, (y, r) in enumerate(RAILS):
        if lod == 2 and not (broken and i == 1):
            rail(k, (-1.5, y, 0), (1.5, y, 0), r, lod, f"{name}{i}a")
        elif broken and i == 1:
            rail(k, (-1.5, y, .01), (0.62, 0.10, .13), r, lod, name + "fallen", sag=.05)
            rail(k, (1.12, y - .09, .03), (1.5, y, 0), r, lod, name + "stub")
            if lod == 0:
                for j in range(1):
                    rnd = R("splinter", j)
                    p = V((1.13, y - .09 + rnd.uniform(-.025, .025), .03 + rnd.uniform(-.02, .02)))
                    k.spike(p, p + V((-rnd.uniform(.06, .16), rnd.uniform(-.04, .01), 0)), .014, "plank")
        else:
            rail(k, (-1.5, y, 0), (0.0, y + R(name, i).uniform(-.04, .03), 0), r, lod, f"{name}{i}a", sag=.012)
            rail(k, (0.0, y + R(name, i).uniform(-.04, .03), 0), (1.5, y, 0), r, lod, f"{name}{i}b", sag=.015)
    if lod == 0:
        for x in (-1.5, 0.0):
            for y, _ in RAILS:
                k.beam((x, y + .01, -.115), (x, y + .01, .115), .022, .022, "plank", tone=.2, caps=(False, False))
    k.col((0, .65, 0), (3, 1.3, .16))


def ring_rail(k, lod):
    """The low rail round the sparring ring, two metres of it; the post is at the left end only."""
    post(k, -1.0, 0, 1.02, 0.078, lod, "ring", lean=.008)
    for i, (y, r) in enumerate(((0.45, 0.047), (0.92, 0.056))):
        rnd = R("ring", i)
        n = (7 - i, 2, 1)[lod] if i == 0 else (8, 2, 1)[lod]
        pts, radii = [], []
        for j in range(n + 1):
            f = j / n
            inner = 0 < j < n
            # peeled poles, a little crooked; both ends keep one section so that lengths meet
            pts.append((-1.0 + 2.0 * f, y + (rnd.uniform(-.009, .009) - .006 * math.sin(math.pi * f) if inner else 0),
                        rnd.uniform(-.009, .009) if inner else 0))
            radii.append(r * (rnd.uniform(.9, 1.08) if inner else 1.0))
        # the top one is where people lean: pale and polished, nothing grows on it
        k.tube(pts, radii, ((6, 8)[i], 4 - (lod == 2), 3)[lod], "boards", smooth=lod == 0, roll=0.4, caps=(lod < 2,) * 2,
               tone=(.45, .88)[i], moss=(.12, 0.0)[i])
    if lod == 0:
        for y in (0.45, 0.92):       # oak pins holding the poles in the post
            k.beam((-1.0, y, -.096), (-1.0, y, .096), .022, .022, "plank", tone=.2, caps=(True, True))
    k.col((0, .5, 0), (2.0, 1.0, .14))


def fence_post(k, lod):
    post(k, 0, 0, 1.3, 0.085, lod, "end", lean=.015)
    if lod == 0:
        k.tube([(0, 1.02, 0), (0.004, 1.08, 0)], .097, 7, "iron", caps=(False, False), smooth=False)
    k.col((0, .65, 0), (.18, 1.3, .18))


def fence_wattle(k, lod):
    stakes = [-1.5 + 0.5 * i for i in range(6)]
    for i, x in enumerate(stakes):
        rnd = R("wstake", i)
        top = 1.10 + rnd.uniform(-.04, .07)
        lx = rnd.uniform(-.025, .025)
        if lod == 0:
            k.tube([(x, -.5, 0), (x, .1, 0), (x + lx * .5, .65, rnd.uniform(-.008, .008)), (x + lx, top, 0)],
                   [.032, .033, .028, .022], 4, "beam", rough=.12, seed=i, smooth=False, caps=(False, True), tone=rnd.uniform(.3, .6))
        elif lod == 1 or i % 3 == 0:
            k.tube([(x, -.5, 0), (x + lx, top, 0)], [.033, .026], 3, caps=(False, False), smooth=False)
    amp = .040
    if lod == 0:
        for row in range(10):
            rnd = R("weave", row)
            y = 0.085 + row * 0.097
            sign = 1 if row % 2 else -1
            lift = [rnd.uniform(-.018, .018) for _ in range(12)]
            pts, radii = [], []
            for i in range(13):
                x = -1.5 + i * 0.25
                join = i in (0, 12)
                z = sign * amp * math.cos(math.pi * (x + 1.5) / 0.5)
                pts.append((x, y + (lift[0] if join else lift[i]), z))
                radii.append(.050 if join else rnd.uniform(.040, .058))
            k.tube(pts, radii, 3, "boards", squash=.36, smooth=True, caps=(False, False), roll=0.0,
                   tone=rnd.uniform(.25, .85), ao=.8 + .2 * (row % 2), moss=.12 if row < 2 else 0)
        for j in range(8):
            rnd = R("twig", j)
            p = V((rnd.uniform(-1.45, 1.45), rnd.uniform(.15, .98), rnd.choice((-.045, .045))))
            k.spike(p, p + V((rnd.uniform(.05, .14) * rnd.choice((-1, 1)), rnd.uniform(.01, .09), p.z * .8)), .009, "beam", tone=.7)
    else:
        rows = 3 if lod == 1 else 1
        step = 0.97 / rows
        nx = 6 if lod == 1 else 1
        for row in range(rows):
            sign = 1 if row % 2 else -1
            rings = []
            for i in range(nx + 1):
                x = -1.5 + 3 * i / nx
                z = sign * amp * math.cos(math.pi * (x + 1.5) / 0.5) if lod == 1 else 0
                y0, y1 = .04 + row * step, .04 + (row + 1) * step
                rings.append([(x, y0, z - .012), (x, y0, z + .012), (x, y1 - .006, z + .012), (x, y1 - .006, z - .012)])
            k.loft(rings, "boards", caps=(False, False), tone=.3 + .1 * row, ao=.72, per_tile=1.6, u_span=True)
    k.col((0, .65, 0), (3, 1.3, .14))


def board(k, outline, z, thick, rnd, mat="boards", tone=None):
    """A flat board cut to an outline in the x-y plane, the grain running up it."""
    n = len(outline)
    front = [V((x, y, z + thick / 2)) for x, y in outline]
    back = [V((x, y, z - thick / 2)) for x, y in outline]
    left = min(x for x, _ in outline)
    width = max(x for x, _ in outline) - left or 1
    at = int(rnd.random() * 9)
    dv = rnd.random()

    def uv(x, y):
        u = at * BOARD + .008 + (x - left) / width * (BOARD - .016) if mat == "boards" else (x - left) / PER_TILE[mat]
        return u, y / PER_TILE[mat] + dv

    verts = front + back
    faces = [(list(range(n)), [uv(*p) for p in outline], mat),
             (list(range(2 * n - 1, n - 1, -1)), [uv(*p) for p in outline][::-1], mat)]
    for i in range(n):
        j = (i + 1) % n
        if outline[i][1] < -.05 and outline[j][1] < -.05:
            continue
        faces.append(([i, i + n, j + n, j], [(at * BOARD + .02, front[i].y / 2 + dv), (at * BOARD + .035, front[i].y / 2 + dv),
                                             (at * BOARD + .035, front[j].y / 2 + dv), (at * BOARD + .02, front[j].y / 2 + dv)], mat))
    k.parts.append((verts, faces, False, rnd.uniform(.15, .85) if tone is None else tone, 1.0, rnd.uniform(0, .15), 0.0))


def fence_pale(k, lod):
    for x, key in ((-1.5, "a"), (0.0, "m")):
        post(k, x, -.065, 1.08, 0.055, lod, "pale" + key)
    for y in (0.30, 0.86) if lod < 2 else ():
        for a, b in ((-1.5, 0.0), (0.0, 1.5)):
            if lod < 2 or y > .5:
                rail(k, (a, y, -.02), (b, y, -.02), .035, max(lod, 1), f"pr{a}{y}", mat="beam")
    if lod < 2:
        n = 20 if lod == 0 else 7
        for i in range(n):
            rnd = R("palex", i)
            x = -1.5 + (i + .5) * 3 / n + rnd.uniform(-.012, .012)
            w = 3 / n * rnd.uniform(.66, .86)
            h = 1.16 + rnd.uniform(-.13, .10)
            tip = rnd.uniform(.2, .8)
            top = x + rnd.uniform(-.025, .025)
            if lod == 0:
                outline = [(x - w / 2, -.1), (x + w / 2, -.1), (top + w / 2 * .9, h - rnd.uniform(.04, .1)),
                           (top - w / 2 + w * tip, h), (top - w / 2 * .9, h - rnd.uniform(.03, .09))]
            else:
                outline = [(x - w / 2, -.1), (x + w / 2, -.1), (top + w / 2, h - .06), (top - w / 2, h)]
            board(k, outline, .032 + rnd.uniform(-.006, .006), .022, R("pale", i))
    else:
        k.sheet([[(x, -.1, .03), (x, y, .03)] for x, y in ((-1.47, 1.14), (.0, 1.08), (1.45, 1.13))], "boards", thick=.02, tone=.3)
    k.col((0, .65, 0), (3, 1.3, .14))


def wall_dry(k, lod):
    nx, ny = ((10, 4), (5, 2), (1, 1))[lod]
    heights = [0.94, 0.99, 0.90, 0.97, 1.0, 0.92, 0.96, 0.89, 0.98, 0.93]

    def section(i):
        x = -1.5 + 3 * i / nx
        j = round(i * 10 / nx) % 10
        h = heights[j] if lod < 2 else 1.02
        rnd = R("wall", round(x, 2) if 0 < i < nx else "end")
        pts = []
        for side in (1, -1):
            col = []
            for n in range(ny + 1):
                f = n / ny
                y = -0.5 if n == 0 else h * (n / ny if ny < 3 else (0, .28, .55, .8, 1.0)[n])
                half = 0.31 - 0.085 * max(y, 0) / h
                jit = rnd.uniform(-.03, .035) if 0 < n else 0
                col.append((x, y + (rnd.uniform(-.03, .03) if 0 < n < ny else 0), side * (half + (jit if lod == 0 else 0))))
            pts.append(col)
        front, back = pts
        return front + back[::-1]

    rings = [section(i) for i in range(nx + 1)]
    n = len(rings[0])
    k.loft(rings, "rubble", caps=(True, True), moss=.22, tone=.5, grain_u=True)
    if lod < 2:
        x, i = -1.5, 0
        while x < 1.47:
            rnd = R("cap", i)
            w = rnd.uniform(.19, .36) if lod == 0 else .375
            w = min(w, 1.5 - x)
            if 1.5 - (x + w) < .14:
                w = 1.5 - x
            h = heights[int((x + 1.5 + w / 2) / 3 * 10) % 10]
            tall = rnd.uniform(.10, .17)
            h -= .025
            k.lump((x + w / 2, h + tall * .3, rnd.uniform(-.02, .02)), w * .53, tall * .72, rnd.uniform(.25, .31), "rubble",
                   sides=8 if lod == 0 else 5, stacks=2 if lod == 0 else 1, rough=.14, smooth=False, yaw=rnd.uniform(-.15, .15),
                   seed=i, tone=rnd.uniform(.25, .8), moss=rnd.uniform(.15, .5), per_tile=1.6)
            x += w
            i += 1
    if lod == 0:
        for j in range(20):
            rnd = R("face", j)
            y = rnd.uniform(.04, .75)
            side = 1 if j % 2 else -1
            x = -1.38 + (j // 2) * .30 + rnd.uniform(-.12, .12)
            k.lump((x, y, side * (.30 - .085 * y)), rnd.uniform(.09, .17), rnd.uniform(.06, .1), .075, "rubble", sides=6, stacks=1,
                   rough=.18, smooth=False, flat=0, seed=j, tone=rnd.uniform(.2, .85), moss=rnd.uniform(.05, .4),
                   ao=.75 + .25 * min(y * 2, 1), per_tile=1.6)
    k.col((0, .65, 0), (3, 1.3, .6))


def gate_leaf(k, lod):
    """Hinge at x = 0, the leaf runs towards +x."""
    w = 2.62
    bars = (0.20, 0.42, 0.66, 0.91, 1.17)
    if lod < 2:
        for i, y in enumerate(bars):
            rnd = R("gbar", i)
            k.beam((.05, y + rnd.uniform(-.012, .012), 0), (w, y - .02 + rnd.uniform(-.012, .012), 0), .045, .085 + rnd.uniform(-.012, .01),
                   "boards", seg=3 if lod == 0 else 1, bend=rnd.uniform(.0, .018), jitter=.007, tone=rnd.uniform(.3, .8))
        for x, top in ((.08, 1.36), (w - .05, 1.24)):
            k.beam((x, .12, .004), (x, top, .004), .09, .08, "beam", chamfer=.012 if lod == 0 else 0, up=(0, 0, 1))
        k.beam((.1, .23, .045), (w - .1, 1.12, .045), .085, .032, "boards", seg=2 if lod == 0 else 1, bend=.012, up=(0, 0, 1))
        k.beam((w * .52, .16, -.045), (w * .52, 1.2, -.045), .075, .032, "boards", up=(0, 0, 1))
    else:
        for y in (.3, 1.14):
            k.beam((.05, y, 0), (w, y - .02, 0), .04, .1, "boards", caps=(False, False))
        k.beam((w - .05, .12, 0), (w - .05, 1.24, 0), .09, .08, "beam", caps=(False, True))
    if lod == 0:
        for y in (.42, 1.17):
            k.beam((-.02, y, .032), (.62, y - .01, .032), .05, .012, "iron")
            k.tube([(0, y - .05, 0), (0, y + .05, 0)], .026, 6, "iron", smooth=False)
        for x, y in ((.08, .2), (.08, .91), (w - .05, .2), (w - .05, .66), (w - .05, 1.17), (w * .52, .66)):
            k.beam((x, y, .03), (x, y, .062), .025, .025, "beam", tone=.2, caps=(False, True))
        k.beam((w - .22, .92, .06), (w + .1, .94, .06), .045, .018, "iron")


def gate(k, lod, angle=0.0):
    post(k, -1.5, 0, 1.52, 0.11, lod, "gatea", lean=.01)
    post(k, 1.33, 0, 1.40, 0.10, lod, "gateb", lean=.015)
    mark = k.mark()
    gate_leaf(k, lod)
    k.col((1.31, .75, 0), (2.62, 1.3, .1))
    k.move(mark, place(-1.37, 0, 0, math.radians(angle)))
    k.col((-1.5, .75, 0), (.22, 1.5, .22))
    k.col((1.33, .75, 0), (.2, 1.4, .2))


def gate_field(k, lod):
    gate(k, lod)


def gate_open(k, lod):
    gate(k, lod, 80)


# ------------------------------------------------------------------ vehicles

def wheel(k, x, y, z, radius, lod, key):
    """A spoked wheel turning about the x axis."""
    n = (16, 8, 6)[lod]
    half = .045
    inner, outer = radius - .085, radius

    def rim(a):
        c, s = math.cos(a), math.sin(a)
        rnd = R(key, round(a % TAU, 2))
        d = rnd.uniform(-.006, .006) if lod == 0 else 0
        return [V((x - half, y + (inner + d) * s, z + (inner + d) * c)), V((x + half, y + (inner + d) * s, z + (inner + d) * c)),
                V((x + half, y + outer * s, z + outer * c)), V((x - half, y + outer * s, z + outer * c))]

    rings = [rim(TAU * i / n) for i in range(n + 1)]
    k.loft(rings, "beam", caps=(False, False), side_mats=["beam", "beam", "iron", "beam"], tone=.45, solid=True)
    spokes = (10, 3, 4)[lod]
    for i in range(spokes):
        a = TAU * (i + .3) / spokes
        d = V((0, math.sin(a), math.cos(a)))
        c = V((x, y, z))
        k.beam(c + d * .09, c + d * (inner + .02), .05, .04, "beam", up=(1, 0, 0), caps=(False, False), tone=.6)
    hub = [(.075, -.13), (.125, -.06), (.125, .06), (.075, .13)] if lod == 0 else [(.11, -.1), (.11, .1)]
    if lod == 0:
        k.lathe((x, y, z), hub, 8, "beam", axis=(1, 0, 0), smooth=False, tone=.35)
    if lod == 0:
        side = 1 if x > 0 else -1
        k.lathe((x + side * .13, y, z), [(.05, -.015), (.05, .025), (.03, .045)], 6, "iron", axis=(side, 0, 0), smooth=False,
                caps=(False, True))


def planks(k, x0, x1, z0, z1, y, count, thick, lod, key, sag=.01, mat="boards"):
    """Boards laid along z, side by side across x."""
    if lod > 0:
        count = 1
    w = (x1 - x0) / count
    for i in range(count):
        rnd = R(key, i)
        x = x0 + w * (i + .5)
        dy = rnd.uniform(-.008, .008)
        k.beam((x, y + dy, z0 - rnd.uniform(0, .05) * (lod == 0)), (x, y + dy, z1 + rnd.uniform(0, .05) * (lod == 0)),
               w - (.012 if count > 1 else 0), thick, mat, tone=rnd.uniform(.2, .8), jitter=.005,
               per_tile=2.0 if count > 1 else None)


def slat_side(k, x, z0, z1, floor, height, lod, key, posts, flare=.06):
    """An open rave: rails on standing staves."""
    out = 1 if x > 0 else -1
    top = x + out * flare
    if lod < 2:
        n = posts if lod == 0 else 3
        for i in range(n):
            z = z0 + (z1 - z0) * (i / (n - 1))
            rnd = R(key, i)
            k.beam((x, floor - .03, z), (top + rnd.uniform(-.015, .015), floor + height + rnd.uniform(.0, .06), z + rnd.uniform(-.025, .025)),
                   .045, .04, "beam", up=(0, 0, 1), caps=(False, True), tone=rnd.uniform(.3, .7))
        for j, (y, h) in enumerate(((floor + height * .42, .07), (floor + height, .075))):
            f = (y - floor) / height
            k.beam((x + out * (flare * f + .012), y, z0 - .07), (x + out * (flare * f + .012), y + R(key, "r", j).uniform(-.02, .02), z1 + .07),
                   .038, h, "boards", seg=3 if lod == 0 else 1, bend=.015, tone=.4 + .2 * j)
    else:
        k.beam((top, floor + height * .75, z0), (top, floor + height * .75, z1), .04, height * .45, "boards")


def straw_heap(k, centre, rx, ry, rz, lod, key, stalks=60):
    k.lump(centre, rx, ry, rz, "straw", sides=(10, 7, 5)[lod], stacks=(3, 2, 1)[lod], rough=.3, seed=key, flat=.7,
           tone=.5, ao=.95, per_tile=1.2)
    if lod == 0:
        k.tufts(centre, rx, ry, rz, stalks, .26, key, droop=.35)


def box(k, x0, y0, z0, x1, y1, z1, mat="boards", tone=.5, **kw):
    y, z = (y0 + y1) / 2, (z0 + z1) / 2
    k.beam((x0, y, z), (x1, y, z), z1 - z0, y1 - y0, mat, jitter=0, tone=tone, per_tile=PER_TILE[mat], **kw)


def far_wheel(k, x, y, z, r):
    k.lathe((x, y, z), [(r, -.05), (r, .05)], 6, "beam", axis=(1, 0, 0), smooth=False, tone=.3)


def cart(k, lod):
    r = .66
    if lod == 2:
        for x in (-.80, .80):
            far_wheel(k, x, r, -.25, r)
        box(k, -.68, .72, -1.3, .68, 1.2, .7)
        k.lump((0, 1.22, -.3), .55, .22, .7, "straw", sides=5, stacks=1)
        for x in (-.42, .42):
            k.beam((x, .74, .7), (x, .05, 2.55), .08, .08, "beam", caps=(False, False))
        return
    for x in (-.80, .80):
        wheel(k, x, r, -.25, r, lod, f"cart{x}")
    k.tube([(-.98, r, -.25), (.98, r, -.25)], .055, (8, 5, 3)[lod], "beam", smooth=False)
    mark = k.mark()
    floor = .0
    planks(k, -.62, .62, -1.05, .95, floor, 7, .035, lod, "cartfloor")
    if lod < 2:
        for x in (-.60, .60):
            k.beam((x, floor - .075, -1.12), (x, floor - .075, 1.02), .09, .11, "beam", chamfer=.012 if lod == 0 else 0)
        for z in (-.85, .0, .80):
            k.beam((-.66, floor - .06, z), (.66, floor - .06, z), .08, .07, "beam")
    for x in (-.66, .66):
        slat_side(k, x, -1.0, .92, floor, .52, lod, f"cartside{x}", 7, .10)
    if lod < 2:
        for y in (.14, .30):
            k.beam((-.66, floor + y, -1.02), (.66, floor + y - .01, -1.02), .12, .03, "boards", up=(0, 0, 1), tone=.3 + y)
    straw_heap(k, (.05, floor + .07, -.35), .57, .20, .62, lod, "cartstraw", 80)
    straw_heap(k, (-.18, floor + .05, .2), .36, .12, .48, lod, "cartstraw2", 45)
    pivot = V((0, 0, -.25))
    tilt = math.asin((r + .12 - .06) / 2.55)
    k.move(mark, Matrix.Translation((0, r + .12, -.25)) @ Matrix.Rotation(tilt * .42, 4, "X") @ Matrix.Translation(-pivot))
    under = Matrix.Translation((0, r + .12, -.25)) @ Matrix.Rotation(tilt * .42, 4, "X") @ Matrix.Translation(-pivot)
    for x in (-.48, .48):
        start = under @ V((x, -.09, .75))
        end = V((x * .82, .045, 2.55))
        mid = start.lerp(end, .5) + V((0, .05, 0))
        k.tube([under @ V((x, -.09, -.2)), start, mid, end], [.055, .055, .046, .036], (7, 5, 3)[lod], "beam", seed=x > 0,
               smooth=False, rough=.08 if lod == 0 else 0)
    if lod == 0:
        k.beam((-.46, .26, 2.2), (.46, .255, 2.2), .05, .05, "beam")
        for x in (-.48, .48):
            k.beam((x, r - .02, -.25), (x, r + .12, -.25), .13, .12, "beam")
    k.col((0, .85, -.3), (1.85, 1.3, 2.2))
    k.col((0, .35, 1.75), (1.0, .5, 1.5))


def sack(k, x, y, z, size, lod, key, yaw=0.0, lying=False):
    """A full sack: squarish and slumped, with corners at the foot and a gathered, ragged mouth."""
    rnd = R("sack", key)
    s = size
    sides = (9, 5, 4)[lod]
    mark = k.mark()
    # radius, height, how square
    body = [(.235, 0, .55), (.265, .07, .6), (.235, .22, .75), (.215, .36, .8), (.165, .45, .85), (.055, .50, 1), (.095, .59, 1)]
    if lod == 1:
        body = [(.26, .02, .6), (.23, .34, .8), (.055, .50, 1), (.09, .58, 1)]
    if lod == 2:
        body = [(.25, 0, .7), (.21, .36, .8), (.06, .52, 1)]
    lean = V((rnd.uniform(-.06, .06), 0, rnd.uniform(-.05, .05)))
    rings = []
    for j, (r, h, square_) in enumerate(body):
        ring = []
        for i in range(sides):
            a = TAU * i / sides + .3
            c, sn = math.cos(a), math.sin(a)
            q = r * s * (1 + rnd.uniform(-.11, .11))
            dy = rnd.uniform(-.025, .025) * s if j not in (0, len(body) - 1) else 0
            if j == len(body) - 1 and lod == 0:
                dy = rnd.uniform(-.03, .03) * s
            ring.append(V((math.copysign(abs(c) ** square_, c) * q * 1.08, h * s + dy, math.copysign(abs(sn) ** square_, sn) * q * .85))
                        + lean * (h / .55) ** 2)
        rings.append(ring)
    k.loft(rings, "linen", smooth=True, caps=(False, True), tone=rnd.uniform(0, .25), ao=.5)
    if lod == 0:
        k.tube([lean * .8 + V((.064 * s * math.cos(a), .50 * s, .055 * s * math.sin(a))) for a in [TAU * i / 5 for i in range(6)]],
               .012 * s, 3, "beam", caps=(False, False), tone=.5)
    m = place(x, y, z, yaw)
    if lying:
        m = m @ Matrix.Translation((0, .19 * s, -.27 * s)) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Scale(.82, 4, (0, 0, 1))
    else:
        m = m @ Matrix.Rotation(rnd.uniform(-.08, .08), 4, "Z")
    k.move(mark, m)


def barrel_at(k, x, y, z, lod, key, lying=False, yaw=0.0, s=1.0, far_hoops=True):
    rnd = R("barrel", key)
    sides = (14, 6, 5)[lod]
    H = .90 * s
    prof = [(.262, 0), (.305, .16), (.338, .45), (.305, .74), (.262, .90)]
    if lod == 1:
        prof = [(.262, 0), (.33, .3), (.33, .6), (.262, .90)]
    if lod == 2:
        prof = [(.27, 0), (.34, .45), (.27, .90)]
    mark = k.mark()
    tone = rnd.uniform(.3, .7)
    k.lathe((0, 0, 0), [(r * s, h * s) for r, h in prof], sides, "boards", smooth=False, caps=(False, False), tone=tone, seed=key)
    top = H - .035 * s
    if lod == 0:
        # the chime and the head sunk inside it
        k.lathe((0, 0, 0), [(.262 * s, H), (.240 * s, H), (.236 * s, top)], sides, "boards", smooth=False, caps=(False, False),
                solid=False, tone=tone + .15)
        k.parts[-1] = facing_up(k.parts[-1])
        k.lathe((0, 0, 0), [(.238 * s, top - .02), (.238 * s, top)], sides, "boards", caps=(False, True), tone=tone - .1, ao=.8)
        if lying:
            k.lathe((0, 0, 0), [(.238 * s, .035 * s), (.238 * s, .06 * s)], sides, "boards", caps=(True, False), tone=tone - .1, ao=.8)
    else:
        k.lathe((0, 0, 0), [(.262 * s, H - .02), (.262 * s, H)], sides, "boards", caps=(False, True), tone=tone)
    if lod == 0 or lod == 1 and far_hoops:
        hoops = ((.035, .27), (.17, .308), (.73, .309), (.865, .272)) if lod == 0 else ((.17, .31), (.73, .31))
        for h, r in hoops:
            r2 = .338 - (.338 - .262) * ((h - .45) / .45) ** 2
            k.lathe((0, 0, 0), [((r2 + .009) * s, (h - .024) * s), ((r2 + .009) * s, (h + .024) * s)], sides, "iron", smooth=False,
                    caps=(False, False), solid=True)
    m = place(x, y, z, yaw)
    if lying:
        m = m @ Matrix.Translation((0, .335 * s, -H / 2)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    else:
        m = m @ Matrix.Rotation(rnd.uniform(0, TAU), 4, "Y")
    k.move(mark, m)


def facing_up(part):
    """Turn an open lip so that its faces look up and inwards."""
    verts, faces, *rest = part
    out = []
    for idx, uvs, m in faces:
        p = [verts[i] for i in idx]
        normal = (p[1] - p[0]).cross(p[2] - p[0])
        centre = sum(p, V()) / len(p)
        want = V((-centre.x, .3, -centre.z))
        out.append((idx, uvs, m) if normal.dot(want) > 0 else (idx[::-1], uvs[::-1], m))
    return (verts, out, *rest)


def wagon(k, lod):
    if lod == 2:
        for x in (-.86, .86):
            far_wheel(k, x, .52, 1.02, .52)
            far_wheel(k, x, .64, -1.02, .64)
        box(k, -.75, .83, -1.6, .75, 1.42, 1.55)
        k.lump((0, 1.5, -.9), .55, .42, .65, "linen", sides=5, stacks=1)
        k.lump((0, 1.5, .7), .5, .35, .7, "boards", sides=5, stacks=1)
        k.beam((0, .5, 1.05), (0, .06, 2.85), .09, .09, "beam", caps=(False, False))
        return
    for x in (-.86, .86):
        wheel(k, x, .52, 1.02, .52, lod, f"wf{x}")
        wheel(k, x, .64, -1.02, .64, lod, f"wr{x}")
    for y, z in ((.52, 1.02), (.64, -1.02)):
        k.tube([(-1.0, y, z), (1.0, y, z)], .055, (8, 5, 3)[lod], "beam", smooth=False)
        if lod == 0:
            k.beam((-.62, .76, z), (.62, .76, z), .17, .14, "beam", chamfer=.015 if lod == 0 else 0)
            if y < .6:
                k.beam((0, y + .03, z), (0, .72, z), .18, .18, "beam")
    floor = .87
    planks(k, -.62, .62, -1.6, 1.55, floor, 6, .04, lod, "wagonfloor")
    if lod < 2:
        for x in (-.55, .55):
            k.beam((x, floor - .075, -1.65), (x, floor - .075, 1.6), .1, .11, "beam")
    for x in (-.66, .66):
        slat_side(k, x, -1.55, 1.5, floor, .55, lod, f"wagonside{x}", 9, .17)
    for z, key in ((-1.62, "b"), (1.58, "f")):
        if lod < 2:
            for y in (.13, .30, .47):
                k.beam((-.72, floor + y, z), (.72, floor + y + R(key, y).uniform(-.012, .012), z), .13, .032, "boards",
                       up=(0, 0, 1), tone=R(key, y, 1).uniform(.2, .8))
        else:
            k.beam((-.72, floor + .28, z), (.72, floor + .28, z), .46, .04, "boards", up=(0, 0, 1))
    # the pole lies on the ground ahead
    k.tube([(0, .50, 1.05), (0, .24, 2.0), (0, .06, 2.85)], [.06, .05, .04], (7, 5, 3)[lod], "beam", smooth=False)
    if lod == 0:
        k.beam((-.38, .2, 2.2), (.38, .19, 2.2), .06, .045, "beam")
    top = floor + .022
    for i, (x, z, yaw) in enumerate(((-.33, -1.3, .4), (.25, -1.25, 2.1), (-.28, -.78, 1.2), (.3, -.7, .2))[:4 if lod == 0 else 2]):
        sack(k, x, top, z, 1.02 - .04 * i, lod, f"wg{i}", yaw)
    sack(k, -.02, top + .45, -1.02, 1.0, lod, "wgtop", 1.9, lying=True)
    barrel_at(k, -.28, top, .65, lod, "wg1", s=.93, far_hoops=False)
    barrel_at(k, .29, top, 1.05, lod, "wg2", s=.9, far_hoops=False)
    barrel_at(k, .12, top, .06, lod, "wg3", lying=True, yaw=1.45, s=.85, far_hoops=False)
    k.col((0, 1.0, 0), (2.0, 1.3, 3.4))
    k.col((0, .25, 2.25), (.3, .4, 1.3))


# ------------------------------------------------------------------ hay and wood

def haystack(k, lod):
    sides = (18, 11, 7)[lod]
    prof = [(1.36, -.1), (1.53, .22), (1.32, .42), (1.36, .8), (1.10, 1.25), (1.08, 1.5), (.78, 2.05), (.74, 2.25), (.40, 2.8), (.12, 3.18)]
    if lod == 1:
        prof = [(1.36, -.1), (1.50, .25), (1.15, 1.25), (.68, 2.25), (.12, 3.18)]
    if lod == 2:
        prof = [(1.42, -.1), (1.45, .35), (.72, 2.2), (.12, 3.18)]
    k.lathe((0, 0, 0), prof, sides, "straw", rough=.13 if lod == 0 else .05, seed=1, tone=.3, ao=.85, caps=(False, True), per_tile=1.5)
    k.tube([(0, 3.0, 0), (.03, 3.42, .01)], [.06, .04], (6, 4, 3)[lod], "beam", smooth=False, caps=(False, True))
    if lod == 0:
        rnd = R("hayhang")
        for i in range(105):
            h = rnd.uniform(.2, 2.8)
            a = rnd.uniform(0, TAU)
            low, high = next((p, q) for p, q in zip(prof, prof[1:]) if p[1] <= h <= q[1])
            r = (low[0] + (high[0] - low[0]) * (h - low[1]) / (high[1] - low[1])) * .96
            p = V((math.cos(a) * r, h, math.sin(a) * r))
            d = V((math.cos(a) * .6 + rnd.uniform(-.35, .35), -1, math.sin(a) * .6 + rnd.uniform(-.35, .35))).normalized()
            k.spike(p, p + d * rnd.uniform(.22, .48), .02, tone=rnd.uniform(.1, .9))
    k.col((0, .9, 0), (2.6, 1.8, 1.4))
    k.col((0, .9, 0), (1.4, 1.8, 2.6))


def hayrack(k, lod):
    for x in (-.95, .95):
        for z, top in ((-.42, 1.35), (.42, 1.35)):
            if lod < 2 or z > 0:
                k.tube([(x, -.6, z * .8), (x, top, z * 1.15)], [.055, .045], (5, 3)[lod], "beam", smooth=False, seed=int(z > 0))
    for z in (-.49, .49):
        rail(k, (-1.1, 1.28, z), (1.1, 1.27, z), .045, lod, f"hr{z}")
    rail(k, (-1.05, .50, 0), (1.05, .50, 0), .05, lod, "hrlow")
    if lod < 2:
        n = 7 if lod == 0 else 3
        for i in range(n):
            x = -.92 + 1.84 * i / (n - 1)
            for z in (-.46, .46):
                k.tube([(x, .5, 0), (x + R(i, z).uniform(-.04, .04), 1.34, z)], .022, (4, 3)[lod], "boards", caps=(False, True))
    straw_heap(k, (0, 1.05, 0), .95, .42, .40, lod, "hrhay", 16)
    if lod == 0:
        for i in range(16):
            rnd = R("spilt", i)
            p = V((rnd.uniform(-.5, .8), .012, rnd.uniform(-.1, .55)))
            k.spike(p, p + V((rnd.uniform(-.22, .22), rnd.uniform(0, .05), rnd.uniform(-.22, .22))), .016, tone=rnd.random())
    k.col((0, .7, 0), (2.15, 1.4, 1.0))


def split_log(k, x, y, r, z0, z1, lod, key):
    """A cleft billet lying along z, both end grains showing."""
    rnd = R("log", key)
    n = rnd.choice((3, 4, 4, 5))
    spin = rnd.uniform(0, TAU)
    shape = [(math.cos(spin + TAU * i / n) * r * rnd.uniform(.8, 1.25), math.sin(spin + TAU * i / n) * r * rnd.uniform(.8, 1.25))
             for i in range(n)]
    rings = [[(x + a, y + b, z) for a, b in shape] for z in (z0, z1)]
    k.loft(rings, "beam", tone=rnd.uniform(.25, .8), cap_mat="plank", ao=rnd.uniform(.75, 1), per_tile=None)


def woodpile(k, lod):
    ROW = .148
    if lod == 0:
        i = 0
        for row in range(7):
            x = -1.36 + (row % 2) * .09
            while x < 1.36:
                rnd = R("billet", i)
                r = rnd.uniform(.072, .098)
                split_log(k, x + rnd.uniform(-.012, .012), .09 + row * ROW + rnd.uniform(-.012, .012), r,
                          -.27 - rnd.uniform(0, .06), .27 + rnd.uniform(0, .06), lod, i)
                x += .181 + rnd.uniform(-.008, .02)
                i += 1
    else:
        # a dark stack, with the pale ends laid on it middle way off and averaged into it far off
        k.beam((-1.44, .54, 0), (1.44, .54, 0), .56, 1.05, "beam", jitter=.02, tone=.3, ao=.55 if lod == 1 else .62,
               side_mats=None if lod == 1 else ["beam", "plank", "beam", "plank"])
        if lod == 1:
            for i in range(36):
                rnd = R("end", i)
                x, y = -1.27 + (i % 9) * .315 + (i // 9 % 2) * .06, .16 + (i // 9) * .255
                for z in (.29, -.29):
                    quad = [V((x + sx * rnd.uniform(.07, .17), y + sy * rnd.uniform(.06, .14), z))
                            for sx, sy in ((-1, -.7), (.6, -1), (1, .6), (-.5, 1))]
                    order = [0, 1, 2, 3] if z > 0 else [3, 2, 1, 0]
                    k.parts.append((quad, [(order, [(quad[i].x / 1.6, quad[i].y / 1.6) for i in order], "plank")], False,
                                    rnd.uniform(.3, .7), .9, 0.0, 0.0))
    for x in (-1.5, 1.5):
        for z in (-.26, .26):
            if lod < 2:
                k.tube([(x, -.6, z), (x, 1.32 + (z < 0) * .16, z)], .048, (6, 4)[lod], "beam", smooth=False, seed=int(x > 0),
                       caps=(False, True))
    # a little shingled lid, falling to the front
    a, b = V((0, 1.56, -.42)), V((0, 1.30, .46))
    slope = (b - a).normalized()
    up = slope.cross(V((-1, 0, 0))).normalized()
    if up.y < 0:
        up = -up
    courses = (3, 1, 1)[lod]
    for c in range(courses):
        p0 = a.lerp(b, c / courses) + up * (.028)
        p1 = a.lerp(b, min((c + 1.15) / courses, 1)) + up * (.05 if courses > 1 else .03)
        n = (6, 2, 1)[lod]
        rings = []
        for i in range(n + 1):
            x = -1.64 + 3.28 * i / n
            sag = -.025 * math.sin(math.pi * i / n)
            rag = R("lid", c, i).uniform(-.025, .025) if lod == 0 else 0
            q0, q1 = p0 + V((x, sag, 0)), p1 + V((x, sag, 0)) + slope * rag
            rings.append([q0 - up * .025, q0 + up * .012, q1 + up * .015, q1 - up * .015])
        k.loft(rings, "shingle", tone=.4 + .1 * c, moss=.3 - .08 * c, grain_u=True)
    if lod == 0:
        for x in (-1.5, 1.5):
            k.beam((x, 1.47, -.34), (x, 1.26, .38), .06, .06, "beam")
    k.col((0, .72, 0), (3.1, 1.45, .66))


# ------------------------------------------------------------------ market

def apple_heap(k, c, rx, rz, count, lod, key):
    c = V(c)
    if lod == 0:
        for i in range(count):
            rnd = R("apple", key, i)
            a, q = i * 2.4, math.sqrt((i + .5) / count)
            p = c + V((math.cos(a) * q * rx, .055 * (1 - q * q) + rnd.uniform(-.008, .012), math.sin(a) * q * rz))
            k.lump(p, .037, .04, .037, "painted", sides=5, stacks=2, rough=.07, flat=0, seed=i, rect=RED if rnd.random() < .75 else GREEN,
                   tone=rnd.uniform(.4, 1))
    else:
        k.lump(c, rx, .06, rz, "painted", sides=7 if lod == 1 else 5, stacks=1, rect=RED, seed=key)


def basket_at(k, x, y, z, lod, key, apples=True, s=1.0):
    sides = (12, 8, 5)[lod]
    prof = [(.15, 0), (.20, .08), (.235, .2), (.245, .225)] if lod == 0 else [(.15, 0), (.245, .22)]
    k.lathe((x, y, z), [(r * s, h * s) for r, h in prof], sides, "straw", rough=.04, seed=key, caps=(True, False), tone=.2, ao=.85,
            per_tile=.5, smooth=False)
    if lod == 0:
        k.lathe((x, y, z), [(.243 * s, .225 * s), (.212 * s, .222 * s), (.19 * s, .15 * s)], sides, "straw", caps=(False, False),
                solid=False, tone=.3, ao=.6, per_tile=.5)
        k.parts[-1] = facing_up_at(k.parts[-1], x, z)
        k.tube([(x + .255 * s * math.cos(TAU * i / 10), y + .222 * s + .006 * (i % 2), z + .255 * s * math.sin(TAU * i / 10))
                for i in range(11)], .018 * s, 3, "boards", caps=(False, False), tone=.8)
    k.parts.append(disc((x, y + .17 * s, z), .2 * s, sides, "straw", .2, .55))
    if apples:
        apple_heap(k, (x, y + .19 * s, z), .16 * s, .16 * s, int(7 * s), lod, key)


def facing_up_at(part, x, z):
    verts, faces, *rest = part
    moved = [v - V((x, 0, z)) for v in verts]
    _, out, *_ = facing_up((moved, faces, *rest))
    return (verts, out, *rest)


def disc(centre, r, sides, mat, tone=.5, ao=1.0, rect=None):
    """A flat round face looking up."""
    c = V(centre)
    verts = [c + V((math.cos(-TAU * i / sides) * r, 0, math.sin(-TAU * i / sides) * r)) for i in range(sides)]
    a = verts[1] - verts[0]
    b = verts[2] - verts[0]
    idx = list(range(sides))
    if a.cross(b).y < 0:
        idx.reverse()
    s = PER_TILE[mat]
    if rect:
        uvs = [(rect[0] + (rect[2] - rect[0]) * (.5 + (verts[i].x - c.x) / r / 2),
                rect[1] + (rect[3] - rect[1]) * (.5 + (verts[i].z - c.z) / r / 2)) for i in idx]
    else:
        uvs = [(verts[i].x / s, verts[i].z / s) for i in idx]
    return (verts, [(idx, uvs, mat)], False, tone, ao, 0.0, 0.0)


def pot(k, x, y, z, s, lod, key):
    prof = [(.06, 0), (.11, .06), (.115, .14), (.065, .22), (.075, .26)] if lod == 0 else [(.07, 0), (.115, .12), (.07, .25)]
    k.lathe((x, y, z), [(r * s, h * s) for r, h in prof], (9, 6, 4)[lod], "tile", seed=key, tone=R(key).uniform(.2, .9),
            per_tile=3.0, caps=(False, True))
    if lod == 0:
        k.parts.append(disc((x, y + .262 * s, z), .055 * s, 9, "iron", .1, .4))


def loaf(k, x, y, z, lod, key):
    rnd = R("loaf", key)
    k.lump((x, y + .045, z), .11 * rnd.uniform(.85, 1.15), .065, .095, "daub", sides=(8, 6, 5)[lod], stacks=(2, 1, 1)[lod], rough=.07,
           flat=.6, seed=key, yaw=rnd.uniform(0, 3), tone=rnd.uniform(.1, .5), ao=.75, per_tile=1.2)


def cheese(k, x, y, z, r, h, lod, key):
    k.lathe((x, y, z), [(r * .93, 0), (r, h * .25), (r, h * .75), (r * .9, h)], (11, 7, 5)[lod], "daub", seed=key, smooth=False,
            caps=(False, True), tone=.9, per_tile=5.0)


def cloth_bolt(k, x, y, z, yaw, rect, lod):
    d = V((math.cos(yaw), 0, math.sin(yaw))) * .28
    c = V((x, y + .065, z))
    k.tube([c - d, c + d], .065, (8, 6, 4)[lod], "painted", rect=rect, squash=1.1)


def table_top(k, x0, x1, z0, z1, y, lod, key, boards_n=4):
    """Long boards along x."""
    n = boards_n if lod == 0 else 1
    w = (z1 - z0) / n
    for i in range(n):
        rnd = R(key, i)
        z = z0 + w * (i + .5)
        k.beam((x0 - rnd.uniform(0, .05), y + rnd.uniform(-.005, .005), z), (x1 + rnd.uniform(0, .05), y + rnd.uniform(-.005, .005), z),
               w - (.01 if n > 1 else 0), .045, "boards", tone=rnd.uniform(.25, .8), jitter=.005, per_tile=2.0 if n > 1 else None)


def stall(k, lod, red):
    name = "stallb" if red else "stalla"
    heights = {(-1.3, -.75): 2.48, (1.3, -.75): 2.44, (-1.3, .9): 2.12, (1.3, .9): 2.08}
    if lod == 2:
        for (x, z), h in heights.items():
            k.beam((x, -.6, z), (x, h, z), .09, .09, "beam", caps=(False, False), up=(0, 0, 1))
        k.sheet([[(x, 2.54, -.93), (x, 2.0, 1.12)] for x in (-1.52, 0, 1.52)], "painted" if red else "linen",
                rect=RED if red else None, tone=.6, thick=.01)
        box(k, -1.2, .7, .08, 1.2, .9, .86)
        return
    for (x, z), h in heights.items():
        rnd = R(name, x, z)
        lx, lz = rnd.uniform(-.03, .03), rnd.uniform(-.02, .02)
        k.beam((x, -.6, z), (x + lx, h, z + lz), .085, .085, "beam", up=(0, 0, 1), chamfer=.012 if lod == 0 else 0,
               seg=2 if lod == 0 else 1, bend=rnd.uniform(-.012, .012), caps=(False, True))
        k.col((x, 1.05, z), (.12, 2.1, .12))
    for z, h in ((-.75, 2.46), (.9, 2.10)):
        k.tube([(-1.45, h + .03, z), (0, h - .02, z), (1.45, h, z)], .038, (6, 4, 3)[lod], "beam", smooth=False)
    for x in (-1.3, 1.3):
        if lod < 2:
            k.tube([(x, 2.50, -.9), (x, 2.10, 1.08)], .032, (5, 3)[lod], "beam", smooth=False)
        if lod == 0:
            k.beam((x, 1.7, -.75), (x, 2.3, -.35), .05, .045, "beam")
    nu, nv = ((12, 8), (6, 4), (3, 2))[lod]

    def awning(i, j, drop=0.0):
        u, v = i / nu, j / nv
        x = -1.52 + 3.04 * u
        z = -.93 + 2.05 * v
        y = 2.54 - .40 * v - .13 * math.sin(math.pi * u) * (.4 + math.sin(math.pi * v)) - .09 * math.sin(math.pi * v)
        y += .04 * math.sin(u * 17 + v * 5) * math.sin(math.pi * v) if lod == 0 else 0
        return (x, y, z)

    dye = RED if red else GREEN

    def patch(i, j):
        u, v = (i + .5) / nu, (j + .5) / nv
        stripe = int(u * 6) % 2 == 1
        if red:
            return ("painted", RED, .4) if stripe else ("linen", None, .4)
        if (i * 12 // nu, j * 8 // nv) in ((2, 5), (3, 5), (8, 1), (9, 6)):
            return ("painted", GREEN, .7)
        if (i * 12 // nu, j * 8 // nv) in ((5, 2), (6, 2), (10, 3), (1, 1)):
            return ("linen", None, .15)
        return ("linen", None, .5)

    k.sheet([[awning(i, j) for j in range(nv + 1)] for i in range(nu + 1)], mats=patch, thick=.01, ao=.68)
    # the valance hangs in scallops along the front
    n = (18, 6, 3)[lod]
    top, low = [], []
    for i in range(n + 1):
        p = V(awning(i * nu / n, nv))
        hang = .17 if lod else (.20 if i % 3 != 0 else .14) + R("val", name, i).uniform(-.035, .035)
        top.append(p + V((0, -.006, .006)))
        low.append(p + V((0, -hang, .035 + (.02 if i % 2 else -.01))))
    k.sheet([[low[i], top[i]] for i in range(n + 1)], mats=lambda i, j: ("painted", dye, .5) if i * 9 // n % 2 == (0 if red else 1)
            else ("linen", None, .5), thick=.008, ao=.68)
    # trestle table
    table_top(k, -1.2, 1.2, .08, .86, .84, lod, name + "top")
    for x in (-.85, .85):
        if lod < 2:
            k.beam((x, .78, .12), (x, .78, .82), .09, .07, "beam")
            for z0, z1 in ((.2, .1), (.74, .84)):
                k.beam((x, .76, z0), (x, -.03, z1), .065, .065, "beam", caps=(False, False))
        if lod == 0:
            k.beam((x, .3, .15), (x, .3, .79), .035, .06, "boards")
    k.col((0, .45, .47), (2.45, .9, .8))
    y = .865
    if not red:
        basket_at(k, -.85, y, .42, lod, "s1", True, 1.05)
        for i, (x, z, h) in enumerate(((-.42, .28, 0), (-.27, .50, 0), (-.47, .66, 0), (-.20, .25, 0), (-.34, .42, .085))):
            if lod < 2 or i < 2:
                loaf(k, x, y + h, z, lod, f"sa{i}")
        cheese(k, .12, y, .36, .14, .09, lod, "c1")
        cheese(k, .14, y + .09, .37, .11, .08, lod, "c2")
        cheese(k, .36, y, .66, .12, .085, lod, "c3")
        for i, (x, z, s) in enumerate(((.62, .3, 1.15), (.84, .45, .9), (.66, .58, .75), (1.02, .28, 1.0))):
            if lod < 2 or i % 2 == 0:
                pot(k, x, y, z, s, lod, f"p{i}")
    else:
        for i, (x, z, yaw, rect) in enumerate(((-.9, .32, .1, RED), (-.86, .48, -.05, BLUE), (-.92, .64, .12, GREEN),
                                                (-.88, .42, .0, GREEN), (-.9, .57, .04, RED))):
            if lod < 2 or i < 2:
                cloth_bolt(k, x, y + (.11 if i > 2 else 0), z, yaw, rect, lod)
        for i, (x, z, s) in enumerate(((-.32, .3, 1.2), (-.1, .55, .95), (-.36, .66, .8), (.12, .28, .85))):
            if lod < 2 or i % 2 == 0:
                pot(k, x, y, z, s, lod, f"pb{i}")
        basket_at(k, .55, y, .45, lod, "s2", True, .9)
        for i, (x, z) in enumerate(((.93, .28), (1.05, .5), (.88, .66))):
            if lod < 2:
                loaf(k, x, y, z, lod, f"sb{i}")
    basket_at(k, -.6 if red else .75, 0, .25 if red else -.2, lod, "floor", not red, 1.15)
    if red:
        sack(k, .7, 0, -.25, 1.0, lod, "stallsack", .7)
    else:
        crate_at(k, -.6, 0, -.3, .52, .36, .42, lod, "stallcrate", .3)


def stall_a(k, lod):
    stall(k, lod, False)


def stall_b(k, lod):
    stall(k, lod, True)


# ------------------------------------------------------------------ small things

def crate_at(k, x, y, z, w, h, d, lod, key, yaw=0.0):
    rnd = R("crate", key)
    mark = k.mark()
    tone = rnd.uniform(.3, .7)
    if lod == 0:
        t = .018
        for side, (length, depth) in enumerate(((w, d), (d, w), (w, d), (d, w))):
            m = Matrix.Rotation(side * math.pi / 2, 4, "Y")
            sub = k.mark()
            for j in range(3):
                bh = h / 3
                k.beam((-length / 2 + .02, bh * (j + .5), depth / 2 - t), (length / 2 - .02, bh * (j + .5), depth / 2 - t),
                       t, bh - .014, "plank", up=(0, 1, 0), tone=tone + rnd.uniform(-.2, .25), jitter=.003, caps=(False, False))
            k.move(sub, m)
        for sx in (-1, 1):
            for sz in (-1, 1):
                k.beam((sx * (w / 2 - .022), 0, sz * (d / 2 - .022)), (sx * (w / 2 - .022), h + .012, sz * (d / 2 - .022)), .048, .048,
                       "boards", up=(0, 0, 1), caps=(False, True), tone=tone)
        planks(k, -w / 2 + .045, w / 2 - .045, -d / 2 + .045, d / 2 - .045, h - .012, 2, .018, lod, f"lid{key}", mat="plank")
    else:
        k.beam((-w / 2, h / 2, 0), (w / 2, h / 2, 0), d, h, "plank", caps=(True, True), tone=tone)
    k.move(mark, place(x, y, z, yaw))


def barrel(k, lod):
    barrel_at(k, 0, 0, 0, lod, "one")
    k.col((0, .45, 0), (.62, .9, .62))


def barrels(k, lod):
    barrel_at(k, -.36, 0, -.2, lod, "a")
    barrel_at(k, .32, 0, -.3, lod, "b", s=.92)
    barrel_at(k, .05, 0, .42, lod, "c", lying=True, yaw=1.25)
    if lod == 0:
        for x in (-.14, .30):
            k.beam((x, .03, .25), (x + .08, .03, .55), .09, .07, "beam")
    k.col((-.02, .45, -.25), (1.3, .9, .66))
    k.col((.05, .33, .42), (.9, .66, .66), -.32)


def crate(k, lod):
    crate_at(k, 0, 0, 0, .62, .46, .48, lod, "one")
    k.col((0, .23, 0), (.62, .46, .48))


def crates(k, lod):
    crate_at(k, -.36, 0, 0, .66, .5, .52, lod, "a", .05)
    crate_at(k, .35, 0, .03, .6, .44, .5, lod, "b", -.12)
    crate_at(k, -.3, .515, -.02, .52, .4, .44, lod, "c", .28)
    sack(k, .34, .452, .0, .95, lod, "oncrate", 1.1, lying=True)
    k.col((0, .25, 0), (1.34, .5, .55))
    k.col((-.3, .71, 0), (.55, .42, .48), .28)


def sacks(k, lod):
    sack(k, -.3, 0, -.12, 1.25, lod, "a", .4)
    sack(k, .22, 0, -.2, 1.15, lod, "b", 1.9)
    sack(k, -.02, 0, .22, 1.05, lod, "c", 3.3)
    sack(k, .40, 0, .25, 1.1, lod, "d", -.6, lying=True)
    k.col((0, .3, 0), (1.05, .6, .7))


def basket(k, lod):
    basket_at(k, 0, 0, 0, lod, "b", True, 1.15)
    if lod == 0:
        for i, (x, z) in enumerate(((.34, .1), (-.27, .24))):
            k.lump((x, .035, z), .037, .036, .037, "painted", sides=5, stacks=2, rect=RED, seed=i, flat=0)


def bucket(k, lod):
    sides = (12, 8)[lod]
    k.lathe((0, 0, 0), [(.135, 0), (.175, .32)], sides, "boards", smooth=False, caps=(False, False), tone=.55)
    if lod == 0:
        k.lathe((0, 0, 0), [(.175, .32), (.152, .32), (.14, .22)], sides, "boards", smooth=False, caps=(False, False), solid=False, tone=.4)
        k.parts[-1] = facing_up(k.parts[-1])
    k.parts.append(disc((0, .255, 0), .147, sides, "painted", .5, .8, WATER))
    for h in (.055, .25):
        r = .135 + .04 * h / .32 + .006
        k.lathe((0, 0, 0), [(r - .001, h - .017), (r + .001, h + .017)], sides, "iron", smooth=False, caps=(False, False))
    for x in (-.163, .163):
        k.beam((x, .25, 0), (x * 1.02, .40, 0), .02, .05, "boards", up=(1, 0, 0), caps=(False, True))
    k.tube([(-.163 * math.cos(math.pi * i / 6), .37 + .09 * math.sin(math.pi * i / 6), .05 * math.sin(math.pi * i / 6))
            for i in range(7)], .008, 4 - lod, "iron", caps=(False, False))


def ladder(k, lod):
    a = math.radians(72)
    top, foot = 4 * math.sin(a), 4 * math.cos(a)
    for i, x in enumerate((-.24, .24)):
        k.tube([(x * 1.12, -.02, foot), (x * 1.03, top * .5, foot * .5 + .05 - .012 * i), (x * .9, top, .045)][::1 + lod], [.042, .038, .032][::1 + lod],
               (7, 4)[lod], "boards", smooth=False, seed=i, rough=.08, caps=(lod == 0, lod == 0))
    n = 13 if lod == 0 else 8
    for j in range(n):
        f = (j + .8) / (n + .6)
        rnd = R("rung", j)
        half = .24 * (1.12 - .22 * f)
        p = V((0, top * f, foot * (1 - f) + .045 * f + .03 * math.sin(math.pi * f)))
        k.tube([p + V((-half - .04, rnd.uniform(-.015, .015), 0)), p + V((half + .04, rnd.uniform(-.015, .015), 0))], .020,
               (4, 3)[lod], "beam", smooth=False, caps=(lod == 0, lod == 0), tone=rnd.uniform(.3, .8))


def chopping(k, lod):
    sides = (12, 6)[lod]
    k.lathe((0, 0, 0), [(.33, -.05), (.29, .10), (.27, .50)], sides, "beam", rough=.09, seed=2, smooth=False, caps=(False, False), tone=.4)
    k.lathe((0, 0, 0), [(.27, .48), (.27, .50)], sides, "beam", rough=.09, seed=2, caps=(False, False))
    ring = k.parts[-2][0][-sides:]
    k.parts.pop()
    k.loft([[p - V((0, .002, 0)) for p in ring], ring], "plank", caps=(False, True), tone=.35, ao=.85)
    # the axe, bit sunk in the block
    k.tube([(.02, .57, .0), (.22, .74, .03), (.47, .93, .06)], [.022, .019, .024], (6, 4)[lod], "plank", squash=.7, smooth=False)
    head = [(-.085, .455), (.055, .475), (.06, .57), (.015, .615), (-.03, .56), (-.085, .545)]
    k.loft([[(x, y, -.022 if y > .5 else -.006) for x, y in head], [(x, y, .022 if y > .5 else .006) for x, y in head]], "iron",
           tone=.6)
    rnd = R("chips")
    for i in range(9 if lod == 0 else 4):
        a = i * TAU / 9 + rnd.uniform(-.25, .25)
        d = rnd.uniform(.48, .8)
        x, z = math.cos(a) * d, math.sin(a) * d
        mark = k.mark()
        split_log(k, 0, .06, .075, -.2, .2, lod, f"chip{i}")
        k.move(mark, place(x, 0, z, rnd.uniform(0, TAU)))
    if lod == 0:
        for i in range(24):
            rnd = R("sliver", i)
            p = V((rnd.uniform(-.7, .7), .004, rnd.uniform(-.7, .7)))
            k.spike(p, p + V((rnd.uniform(-.12, .12), .012, rnd.uniform(-.12, .12))), .016, "plank", tone=rnd.random())
    k.col((0, .25, 0), (.54, .5, .54))


def bench_at(k, x, z, length, lod, key, yaw=0.0):
    mark = k.mark()
    k.beam((-length / 2, .46, 0), (length / 2, .455, 0), .30, .065, "boards", chamfer=.012 if lod == 0 else 0, seg=3 if lod == 0 else 1,
           bend=.012, tone=R(key).uniform(.3, .75), jitter=.006)
    for sx in (-1, 1):
        for sz in (-1, 1):
            k.beam((sx * (length / 2 - .2), .44, sz * .09), (sx * (length / 2 - .12), -.02, sz * .135), .06, .055, "beam",
                   caps=(False, False), up=(0, 0, 1))
        if lod == 0:
            k.beam((sx * (length / 2 - .16), .17, -.11), (sx * (length / 2 - .16), .17, .11), .035, .045, "beam")
    k.move(mark, place(x, 0, z, yaw))


def bench(k, lod):
    bench_at(k, 0, 0, 1.6, lod, "bench")
    k.col((0, .25, 0), (1.6, .5, .32))


def mug(k, x, y, z, lod, key):
    sides = (8, 4)[lod]
    k.lathe((x, y, z), [(.047, 0), (.043, .13)], sides, "boards", smooth=False, caps=(False, lod != 0), tone=R(key).uniform(.3, .9),
            u_span=True)
    if lod == 0:
        k.lathe((x, y, z), [(.043, .13), (.035, .13), (.035, .10)], sides, "boards", caps=(False, False), solid=False, smooth=False)
        k.parts[-1] = facing_up_at(k.parts[-1], x, z)
        k.parts.append(disc((x, y + .105, z), .036, sides, "iron", .2, .5))
        a = R(key, "h").uniform(0, TAU)
        d = V((math.cos(a), 0, math.sin(a)))
        c = V((x, y, z))
        k.tube([c + d * .043 + V((0, .11, 0)), c + d * .082 + V((0, .09, 0)), c + d * .08 + V((0, .045, 0)), c + d * .044 + V((0, .025, 0))],
               .008, 4, "beam", caps=(False, False))


def table(k, lod):
    table_top(k, -.95, .95, -.42, .42, .76, lod, "tavern", 4)
    for x in (-.7, .7):
        for z in (-.3, .3):
            k.beam((x * 1.02, .74, z * .7), (x * 1.1, -.02, z * 1.15), .085, .075, "beam", caps=(False, False), up=(0, 0, 1),
                   chamfer=.012 if lod == 0 else 0)
        k.beam((x, .69, -.34), (x, .69, .34), .1, .07, "beam")
    k.beam((-.76, .27, 0), (.76, .27, 0), .07, .08, "beam")
    for z in (-.72, .72):
        bench_at(k, 0, z, 1.75, lod, f"tb{z}", .0)
    for i, (x, z) in enumerate(((-.62, -.22), (-.18, .26), (.35, -.25), (.70, .18))):
        mug(k, x, .783, z, lod, f"m{i}")
    jug = [(.07, 0), (.105, .07), (.095, .16), (.05, .23), (.06, .29)]
    k.lathe((.08, .783, -.02), jug if lod == 0 else [(.08, 0), (.1, .09), (.055, .28)], (10, 6)[lod], "tile", tone=.6, per_tile=3.0)
    if lod == 0:
        k.tube([(.13, 1.05, -.02), (.21, 1.01, -.02), (.21, .92, -.02), (.165, .87, -.02)], .014, 5, "tile", caps=(False, False),
               per_tile=3.0)
        k.lathe((-.42, .783, .02), [(.11, 0), (.145, .022)], 10, "boards", caps=(False, False), smooth=False)
        k.parts.append(disc((-.42, .797, .02), .135, 10, "boards", .7))
        loaf(k, -.42, .795, .02, lod, "tl")
    k.col((0, .4, 0), (1.95, .8, .86))
    k.col((0, .25, -.72), (1.75, .5, .3))
    k.col((0, .25, .72), (1.75, .5, .3))


def laundry(k, lod):
    for i, x in enumerate((-2.0, 2.0)):
        lean = -.05 if x < 0 else .06
        k.tube([(x, -.6, 0), (x + lean * .4, .9, 0), (x + lean, 2.08, .01)], [.062, .055, .04], (7, 4, 3)[lod], "beam", smooth=False,
               rough=.1, seed=i, caps=(False, True))
        if lod == 0:
            k.tube([(x + lean * .9, 1.86, .01), (x + lean - (.14 if x < 0 else -.14), 2.06, .02)], [.032, .022], 5, "beam", smooth=False)

    def line(x):
        f = (x + 2.0) / 4.0
        return V((x, 1.95 - .22 * math.sin(math.pi * f), 0))

    n = (14, 6, 2)[lod]
    for x in (-2.0, 2.0):
        k.col((x, 1.0, 0), (.14, 2.0, .14))
    if lod < 2:
        k.tube([line(-2.05 + 4.1 * i / n) for i in range(n + 1)], .009, (4, 3)[lod], "straw", caps=(False, False), tone=.15)

    def hang(x0, x1, drop, key, tone, mat="linen", rect=None, waist=False):
        nu, nv = ((6, 6), (3, 3), (1, 1))[lod]
        rnd = R("wash", key)
        phase = rnd.uniform(0, TAU)
        grid = []
        for i in range(nu + 1):
            u = i / nu
            col = []
            for j in range(nv + 1):
                v = 1 - j / nv  # 0 at the line
                x = x0 + (x1 - x0) * u
                p = line(x)
                pinch = 1 - (.10 * math.sin(math.pi * v) if waist else 0)
                x = (x0 + x1) / 2 + (x - (x0 + x1) / 2) * pinch * (1 + .06 * v)
                fold = math.sin(u * 3.2 * math.pi + phase + v) * .055 * (0.25 + v) + .07 * v * v
                sag = .045 * math.sin(math.pi * u) * (1 - v)
                col.append((x, p.y - drop * v * (1 + .04 * math.sin(u * 7 + phase)) - sag, p.z + fold))
            grid.append(col)
        k.sheet(grid, mat, rect=rect, tone=tone * .6, thick=.007, ao=.7)
        if lod == 0:
            for x in (x0 + .05, x1 - .05):
                p = line(x)
                k.beam(p + V((0, -.04, 0)), p + V((0, .045, 0)), .022, .028, "plank", up=(0, 0, 1))
        return grid

    if lod == 2:
        for x0, x1, drop in ((-1.82, -.72, 1.18), (-.48, .10, .78), (.34, 1.02, .72)):
            p, q = line(x0), line(x1)
            k.sheet([[p + V((0, -drop, .06)), p], [q + V((0, -drop, .06)), q]], tone=.7)
        return
    hang(-1.82, -.72, 1.18, "sheet", .85)
    shirt = hang(-.48, .10, .78, "shirt", .7, waist=True)
    if lod < 2:
        for side, x0 in ((-1, -.48), (1, .10)):
            p = line(x0)
            sleeve = [[p + V((0, -.02, 0)), p + V((0, -.20, .005))],
                      [p + V((side * .10, -.30, .03)), p + V((side * .02, -.38, .03))],
                      [p + V((side * .13, -.66, .06)), p + V((side * .02, -.66, .06))]]
            k.sheet([[col[1], col[0]] if side > 0 else [col[0], col[1]] for col in sleeve], tone=.42, thick=.007, ao=.7)
    hang(.34, 1.02, .72, "cloth", .35)
    hang(1.22, 1.74, .50, "small", .9)


def lantern(k, lod):
    if lod == 2:
        k.beam((0, -.6, 0), (0, 2.34, 0), .12, .12, "beam", up=(0, 0, 1), caps=(False, False))
        k.lathe((.4, 0, 0), [(.09, 1.85), (.13, 2.13), (.02, 2.27)], 4, "painted", smooth=False, rect=LAMP, glow=1.0, caps=(False, False))
        return
    k.beam((0, -.6, 0), (.015, 2.34, 0), .12, .12, "beam", up=(0, 0, 1), chamfer=.02 if lod == 0 else 0, seg=3 if lod == 0 else 1,
           bend=.012, taper=.82, caps=(False, True))
    k.beam((0, 2.27, 0), (.45, 2.33, 0), .055, .06, "beam")
    if lod == 0:
        k.beam((.03, 1.86, 0), (.3, 2.28, 0), .045, .045, "beam")
        k.tube([(.40, 2.30, 0), (.40, 2.20, 0)], .008, 4, "iron", caps=(False, False))
        k.lathe((0, 2.34, 0), [(.075, 0), (.02, .05)], 4, "iron", smooth=False, caps=(False, False))
    cx, y0, y1 = .40, 1.88, 2.13
    sides = 6 if lod == 0 else 4
    k.lathe((cx, 0, 0), [(.085, y0), (.115, y1)], sides, "painted", smooth=False, caps=(False, False), rect=LAMP, glow=1.0)
    k.lathe((cx, 0, 0), [(.155, y1), (.14, y1 + .025), (.035, y1 + .10)], sides, "iron", smooth=False, caps=(True, True))
    k.lathe((cx, 0, 0), [(.045, y0 - .05), (.10, y0)], sides, "iron", smooth=False, caps=(True, True))
    if lod == 0:
        for i in range(6):
            a = TAU * i / 6
            d = V((math.cos(a), 0, -math.sin(a)))
            k.beam(V((cx, y0, 0)) + d * .09, V((cx, y1, 0)) + d * .12, .014, .014, "iron", up=tuple(d), caps=(False, False))
    k.col((0, 1.1, 0), (.14, 2.2, .14))


def noticeboard(k, lod):
    if lod == 2:
        for x in (-.66, .66):
            k.tube([(x, -.6, 0), (x, 2.0, 0)], .07, 3, "beam", caps=(False, False), smooth=False)
        box(k, -.62, .92, -.02, .62, 1.72, .03, caps=(False, False))
        for side in (-1, 1):
            k.parts.append(([V((-.86, 2.23, 0)), V((.86, 2.23, 0)), V((.86, 2.0, side * .3)), V((-.86, 2.0, side * .3))],
                            [([0, 1, 2, 3] if side > 0 else [3, 2, 1, 0], [(0, 0), (.86, 0), (.86, .18), (0, .18)], "shingle")], False, .5, 1.0, .3, 0.0))
        return
    for i, x in enumerate((-.66, .66)):
        k.beam((x, -.6, 0), (x + .01 * x, 2.0, 0), .11, .11, "beam", up=(0, 0, 1), chamfer=.016 if lod == 0 else 0, caps=(False, True))
    n = 6 if lod == 0 else 1
    w = 1.22 / n
    for i in range(n):
        x = -.61 + w * i
        rnd = R("nb", i)
        board(k, [(x + .004, .92 + rnd.uniform(-.02, .02)), (x + w - .004, .92), (x + w - .004, 1.72 + rnd.uniform(-.015, .015)),
                  (x + .004, 1.72)], 0.0, .035, rnd)
    for y in (.93, 1.72):
        k.beam((-.66, y, .03), (.66, y + .006, .03), .035, .065, "beam")
    quad = [V((-.53, 1.01, .037)), V((.53, 1.0, .037)), V((.53, 1.65, .037)), V((-.53, 1.66, .037))]
    u0, v0, u1, v1 = NOTICES
    k.parts.append((quad, [([0, 1, 2, 3], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], "painted")], False, .5, 1.0, 0.0, 0.0))
    for side in (-1, 1):
        rings = []
        for i in range((4, 1, 1)[lod] + 1):
            x = -.86 + 1.72 * i / (4, 1, 1)[lod]
            sag = -.018 * math.sin(math.pi * i / (4, 1, 1)[lod])
            rag = R("nbr", side, i).uniform(-.02, .02)
            rings.append([(x, 2.20 + sag, 0), (x, 2.245 + sag, 0), (x, 2.01 + sag + rag * .5, side * (.30 + rag)),
                          (x, 1.975 + sag + rag * .5, side * (.28 + rag))])
        k.loft(rings, "shingle", moss=.3, grain_u=True, tone=.45 + .1 * side)
    if lod < 2:
        k.beam((-.89, 2.245, 0), (.89, 2.235, 0), .08, .05, "boards", seg=3, bend=.02)
        for x in (-.66, .66):
            board(k, [(x - .14, 2.0), (x + .14, 2.0), (x + .01, 2.19), (x - .01, 2.19)], 0, .05, R("nbg", x))
    k.col((0, 1.0, 0), (1.45, 2.0, .14))


def scarecrow(k, lod):
    if lod == 2:
        k.tube([(0, -.6, 0), (.04, 1.6, 0)], .05, 3, "beam", caps=(False, False), smooth=False)
        k.sheet([[(x, y - .06, 0), (x, y + .03, 0)] for x, y in ((-.72, 1.34), (.74, 1.4))], tone=.15, thick=.03)
        k.lathe((.035, 0, 0), [(.28, .68), (.2, 1.48)], 4, "linen", smooth=False, tone=.1, caps=(False, False))
        k.lathe((.05, 1.55, 0), [(.28, .08), (.03, .37)], 3, "straw", smooth=False, tone=.2, caps=(False, False))
        return
    k.tube([(0, -.6, 0), (.02, .9, 0), (.05, 1.62, 0)], [.045, .04, .035], (6, 4, 3)[lod], "beam", smooth=False, caps=(False, False))
    k.tube([(-.72, 1.34, 0), (0, 1.43, 0), (.74, 1.41, .02)], .028, (5, 4, 3)[lod], "beam", smooth=False)
    nu = (10, 6)[lod]
    levels = [(1.50, .17, .11), (1.36, .24, .15), (1.12, .19, .13), (.90, .22, .15), (.66, .31, .21)]
    if lod:
        levels = [(1.50, .18, .12), (1.34, .24, .15), (.66, .30, .2)]
    rnd = R("coat")
    hem = [rnd.uniform(-.09, .06) for _ in range(14)]
    rings = []
    for j, (y, rx, rz) in enumerate(levels):
        ring = []
        for i in range(nu):
            a = TAU * i / nu
            fold = 1 + (.12 * math.sin(a * 5 + j) if j > 1 else 0)
            dy = hem[i] if j == len(levels) - 1 and lod == 0 else 0
            ring.append((.035 + math.cos(a) * rx * fold, y + dy, math.sin(a) * rz * fold))
        rings.append(ring)
    k.loft(rings, "linen", smooth=True, caps=(False, False), tone=0, ao=.5)
    k.parts.append(facing_out_flip(k.parts[-1]))
    for side in (-1, 1):
        k.tube([(side * .16 + .03, 1.43, 0), (side * .42, 1.39, .005), (side * .60, 1.34, .01)], [.10, .065, .055], (8, 5, 3)[lod],
               "linen", rough=.2, seed=side, caps=(False, False), tone=0, ao=.5)
    k.lump((.055, 1.67, .01), .13, .155, .125, "linen", sides=(8, 5)[lod], stacks=(3, 1)[lod], flat=0, rough=.08, seed=7, tone=.15, ao=.65)
    k.lathe((.06, 1.76, .0), [(.29, -.035), (.13, .0), (.11, .10), (.03, .16)], (10, 6)[lod], "straw", rough=.1, seed=3, caps=(True, True),
            tone=.15)
    if lod == 0:
        for side in (-1, 1):
            c = V((side * .60, 1.34, .01))
            for i in range(8):
                rnd = R("hand", side, i)
                d = V((side * rnd.uniform(.5, 1), rnd.uniform(-.8, .5), rnd.uniform(-.6, .6))).normalized()
                k.spike(c, c + d * rnd.uniform(.1, .22), .012, tone=rnd.random())
        for i in range(16):
            rnd = R("hemstraw", i)
            a = rnd.uniform(0, TAU)
            p = V((.035 + math.cos(a) * .25, .72, math.sin(a) * .17))
            k.spike(p, p + V((math.cos(a) * .07, -rnd.uniform(.1, .24), math.sin(a) * .07)), .012, tone=rnd.random())
        for x in (.005, .10):
            k.beam((x, 1.69, .115), (x, 1.69, .14), .028, .028, "iron", up=(0, 1, 0))
        for i in range(10):
            a = TAU * i / 10
            k.spike((.05 + math.cos(a) * .08, 1.54, math.sin(a) * .08), (.05 + math.cos(a) * .15, 1.45, math.sin(a) * .15), .014, tone=.8)
    k.col((.03, .8, 0), (.2, 1.6, .2))


def facing_out_flip(part):
    """The same open cloth seen from inside."""
    verts, faces, *rest = part
    inner = [V((v.x + (.035 - v.x) * .04, v.y, v.z * .96)) for v in verts]
    return (inner, [(i[::-1], u[::-1], m) for i, u, m in faces], *rest)


def grindstone(k, lod):
    sides = (18, 8)[lod]
    c = V((0, .74, 0))
    k.lathe(c, [(.34, -.065), (.37, -.04), (.37, .04), (.34, .065)], sides, "lime", axis=(1, 0, 0), smooth=False, tone=.2, ao=.55, per_tile=3.0)
    k.tube([c + V((-.28, 0, 0)), c + V((.30, 0, 0))], .028, (8, 4)[lod], "iron", smooth=False)
    if lod == 0:
        k.tube([c + V((.30, 0, 0)), c + V((.30, -.16, .06)), c + V((.45, -.16, .06))], .018, (5, 3)[lod], "iron", smooth=False)
    for x in (-.17, .17):
        for z in (-1, 1):
            k.beam((x, .76, z * .06), (x * 1.12, -.02, z * .42), .08, .07, "beam", up=(1, 0, 0), caps=(False, True))
        k.beam((x, .28, -.3), (x, .28, .3), .05, .07, "beam")
    for z in (-.34, .34) if lod == 0 else ():
        k.beam((-.23, .3, z * .86), (.23, .3, z * .86), .06, .06, "boards")
    if lod:
        return k.col((0, .55, 0), (.6, 1.1, .85))
    # the water trough under the wheel
    for x0, x1, z0, z1, y in ((-.13, .13, -.32, .32, .34), ):
        k.beam(((x0 + x1) / 2, y, z0), ((x0 + x1) / 2, y, z1), x1 - x0, .045, "boards")
        for x in (x0, x1):
            k.beam((x, y + .06, z0), (x, y + .06, z1), .03, .10, "boards")
        for z in (z0, z1):
            k.beam((x0, y + .06, z), (x1, y + .06, z), .03, .10, "boards")
        quad = [V((x0 + .015, .415, z0)), V((x0 + .015, .415, z1)), V((x1 - .015, .415, z1)), V((x1 - .015, .415, z0))]
        u0, v0, u1, v1 = WATER
        k.parts.append((quad, [([0, 1, 2, 3], [(u0, v0), (u0, v1), (u1, v1), (u1, v0)], "painted")], False, .5, .8, 0.0, 0.0))
    k.col((0, .55, 0), (.6, 1.1, .85))


def bed(k, lod, key):
    hx, hz, top = 1.5, .6, .34
    corners = [(-1.46, -.56), (1.46, -.56), (1.46, .56), (-1.46, .56)]
    if lod == 2:
        k.loft([[(x, y, z) for x, z in corners] for y in (-.05, .3)], "boards", caps=(False, True), cap_mat="daub", tone=.2)
        return
    if lod == 0:
        stakes = [(x, z) for x in (-1.46, -.73, 0, .73, 1.46) for z in (-hz + .04, hz - .04)] + [(x, 0) for x in (-1.46, 1.46)]
        for i, (x, z) in enumerate(stakes):
            rnd = R(key, "st", i)
            k.tube([(x, -.25, z), (x + rnd.uniform(-.02, .02), top + rnd.uniform(.03, .11), z + rnd.uniform(-.015, .015))], .022,
                   3, "beam", smooth=False, caps=(False, False))
    for side in range(4):
        a = V((corners[side][0], 0, corners[side][1]))
        b = V((corners[(side + 1) % 4][0], 0, corners[(side + 1) % 4][1]))
        d = b - a
        out = V((d.z, 0, -d.x)).normalized()
        if lod == 0:
            n = 4 if d.length > 2 else 2
            for row in range(3):
                rnd = R(key, side, row)
                pts = []
                for i in range(n + 1):
                    wave = .028 * (1 if (i + row) % 2 else -1) if 0 < i < n else 0
                    pts.append(a + d * (i / n) + out * wave + V((0, .06 + row * .11 + rnd.uniform(-.012, .012), 0)))
                k.tube(pts, .06, 3, "boards", squash=.36, caps=(False, False), tone=rnd.uniform(.25, .8), seed=row)
        else:
            k.beam(a + V((0, top / 2 - .02, 0)), b + V((0, top / 2 - .02, 0)), .06, top + .04, "boards", tone=.45, caps=(False, False))
    nx, nz = ((6, 3), (4, 2))[lod]
    verts, faces = [], []
    for i in range(nx + 1):
        for j in range(nz + 1):
            x, z = -1.45 + 2.9 * i / nx, -.55 + 1.1 * j / nz
            rnd = R(key, "soil", i, j)
            edge = i in (0, nx) or j in (0, nz)
            verts.append(V((x, .27 if edge else .31 + rnd.uniform(-.02, .03), z)))
    for i in range(nx):
        for j in range(nz):
            idx = [i * (nz + 1) + j, i * (nz + 1) + j + 1, (i + 1) * (nz + 1) + j + 1, (i + 1) * (nz + 1) + j]
            faces.append((idx, [(verts[q].x / 2.5, verts[q].z / 2.5) for q in idx], "daub"))
    k.parts.append((verts, faces, True, .05, .36, 0.0, 0.0))
    if lod == 0:
        for i in range(2):
            rnd = R(key, "clod", i)
            k.lump((rnd.uniform(-1.3, 1.3), .315, rnd.uniform(-.4, .4)), .06, .03, .05, "daub", sides=5, stacks=1, seed=i,
                   smooth=False, tone=.05, ao=.4, per_tile=1.0)
    k.col((0, .18, 0), (3.0, .36, 1.2))


def bed_a(k, lod):
    bed(k, lod, "a")


def bed_b(k, lod):
    bed(k, lod, "b")


def trough(k, lod):
    n = (8, 2, 1)[lod]
    outline = [(-.30, .50), (-.32, .34), (-.24, .17), (-.08, .10), (.08, .10), (.24, .17), (.32, .34), (.30, .50),
               (.225, .50), (.19, .33), (0, .27), (-.19, .33), (-.225, .50)]
    if lod:
        outline = [(-.30, .50), (-.28, .2), (0, .1), (.28, .2), (.30, .50), (.225, .50), (0, .28), (-.225, .50)]
    rings = []
    for i in range(n + 1):
        x = -1.0 + 2.0 * i / n
        rnd = R("trough", i)
        s = 1 + rnd.uniform(-.05, .05) * (lod == 0)
        rings.append([(x, y * s + .02, z * s) for z, y in outline])
    k.loft(rings, "beam", caps=(False, False), tone=.55, moss=.3)
    for x, key in ((-1.0, -1), (1.0, 1)):
        block = [(-.30, .52), (-.32, .34), (-.24, .17), (-.08, .10), (.08, .10), (.24, .17), (.32, .34), (.30, .52)]
        k.loft([[(x + d, y + .02, z) for z, y in block] for d in (-.075, .075)], "beam", cap_mat="plank", tone=.35)
    quad = [V((-.93, .455, -.235)), V((-.93, .455, .235)), V((.93, .455, .235)), V((.93, .455, -.235))]
    u0, v0, u1, v1 = WATER
    k.parts.append((quad, [([0, 1, 2, 3], [(u0, v0), (u0, v1), (u1, v1), (u1, v0)], "painted")], False, .5, .9, 0.0, 0.0))
    for x in (-.65, .65):
        k.beam((x, .06, -.38), (x + .03, .06, .38), .18, .16, "beam", chamfer=.025 if lod == 0 else 0, moss=.4)
    k.col((0, .28, 0), (2.15, .56, .66))


def plough(k, lod):
    s = (7, 4)[lod]
    k.tube([(0, .44, -.45), (.01, .52, .35), (0, .46, 1.05), (0, .36, 1.62)], [.065, .065, .055, .045], s, "beam", smooth=False, rough=.08)
    k.beam((0, .075, -.75), (0, .075, .28), .11, .10, "beam", chamfer=.015 if lod == 0 else 0)
    k.loft([[(-.09, 0, .24), (.09, 0, .24), (0, .11, .24)], [(.0, .005, .62)] * 3], "iron", tone=.6)
    # the mouldboard curls away to one side
    k.loft([[(.06, .05, .28), (.075, .05, .28), (.075, .29, .2), (.06, .29, .2)],
            [(.17, .05, -.15), (.185, .05, -.15), (.23, .33, -.2), (.215, .33, -.2)],
            [(.27, .07, -.55), (.283, .07, -.55), (.33, .28, -.62), (.317, .28, -.62)]], "boards", tone=.4)
    k.beam((0, .1, .0), (0, .50, -.06), .09, .07, "beam")
    k.beam((0, .1, -.55), (0, .48, -.40), .08, .07, "beam")
    k.beam((0, .50, .45), (.0, .04, .55), .03, .055, "iron", up=(0, 0, 1))
    for x, i in ((-.17, 0), (.17, 1)):
        k.tube([(x * .3, .12, -.62), (x * .8, .55, -.92), (x, .86, -1.12), (x * 1.1, .90, -1.36)], [.042, .036, .03, .027], s - 1, "beam",
               smooth=False, seed=i)
    if lod == 0:
        k.beam((-.13, .60, -.95), (.13, .60, -.95), .035, .035, "beam")
        k.tube([(.05 * math.cos(TAU * i / 8), .36 + .05 * math.sin(TAU * i / 8), 1.66) for i in range(9)], .012, 4, "iron", caps=(False, False))
        k.beam((0, .03, .5), (0, .03, .58), .05, .04, "iron")
        for z in (-.3, .2, .75):
            k.tube([(0, .47, z), (0, .59, z)], .012, 4, "iron")
    k.col((0, .45, -.2), (.55, .9, 1.9))
    k.col((0, .42, 1.2), (.2, .3, .9))


def skep(k, x, y, z, lod, key):
    sides = (9, 6, 4)[lod]
    if lod == 0:
        prof = [(.19, 0)]
        for i, r in enumerate((.218, .224, .21, .175, .115)):
            prof += [(r, i * .08 + .025), (r * .91, i * .08 + .078)]
        prof += [(.03, .435)]
    else:
        prof = [(.2, 0), (.22, .12), (.16, .30), (.03, .43)] if lod == 1 else [(.22, 0), (.19, .26), (.03, .43)]
    k.lathe((x, y, z), prof, sides, "straw", seed=key, tone=.2, caps=(False, True), per_tile=.6, grain_u=True)
    if lod == 0:
        u0 = (x, y + .045, z + .222)
        k.beam((u0[0] - .045, u0[1], u0[2]), (u0[0] + .045, u0[1], u0[2]), .012, .045, "iron", tone=0)


def beehives(k, lod):
    if lod == 2:
        box(k, -.9, .45, -.28, .9, .57, .28)
        for x in (-.52, .02, .55):
            k.lathe((x, .57, 0), [(.22, 0), (.04, .42)], 3, "straw", smooth=False, caps=(False, False), tone=.2)
        k.beam((0, 1.6, -.45), (0, 1.24, .48), 2.04, .08, "thatch", caps=(False, False))
        return
    table_top(k, -.9, .9, -.28, .28, .55, lod, "hivebench", 3)
    for x in (-.82, .82):
        for z in (-.27, .27):
            h = 1.45 if z < 0 else 1.22
            k.beam((x, -.5, z), (x, h, z), .075, .075, "beam", up=(0, 0, 1), caps=(False, True))
        k.beam((x, .50, -.3), (x, .50, .3), .06, .07, "beam")
    for i, x in enumerate((-.52, .02, .55)):
        skep(k, x, .575, .0, lod, f"sk{i}")
    a, b = V((0, 1.55, -.45)), V((0, 1.20, .48))
    n = (5, 2, 1)[lod]
    rings = []
    for i in range(n + 1):
        x = -1.02 + 2.04 * i / n
        sag = -.02 * math.sin(math.pi * i / n)
        rag = R("hl", i).uniform(-.03, .03) if lod == 0 else 0
        rings.append([a + V((x, sag, 0)), a + V((x, sag + .12, .04)), a.lerp(b, .5) + V((x, sag + .2, 0)),
                      b + V((x, sag + .09 + rag * .3, rag - .02)), b + V((x, sag - .02 + rag * .3, rag))])
    k.loft(rings, "thatch", grain_u=False, moss=.25, tone=.5)
    if lod == 0:
        for i in range(40):
            rnd = R("hivestraw", i)
            front = i < 26
            p = (b if front else a) + V((rnd.uniform(-1, 1), rnd.uniform(.0, .06), -.03 if front else .03))
            k.spike(p, p + V((rnd.uniform(-.03, .03), -rnd.uniform(.02, .12), .09 if front else -.07)), .012, "thatch", tone=rnd.random())
    k.col((0, .6, 0), (1.75, 1.2, .62))


def midden(k, lod):
    """One trodden, forked-over heap: a dome with a ragged foot and clotted lumps in its height."""
    around, out = ((14, 6), (9, 3), (6, 1))[lod]

    def height(x, z):
        base = .56 * max(0, 1 - math.hypot(x / 1.25, z / 1.05) ** 2)
        knobs = .12 * math.sin(x * 4.3 + 1) * math.sin(z * 5.1) + .07 * math.sin(x * 9 + z * 7)
        return max(.01, base * (1 + knobs * 2.2))

    rings = [[V((0, -.08, 0))] * around]
    for j in range(out, -1, -1):
        ring = []
        for i in range(around):
            a = TAU * i / around
            ragged = 1 + R("foot", round(a, 1)).uniform(-.14, .14)
            f = j / out
            x, z = math.cos(a) * 1.25 * f * ragged, math.sin(a) * 1.03 * f * ragged
            y = -.02 if j == out else height(x, z) + (R("muck", i, j).uniform(-.035, .045) if lod == 0 and j else 0)
            ring.append(V((x, y if lod < 2 or j else .62, z)))
        rings.append(ring)
    k.loft(rings, "thatch", smooth=True, tone=.15, ao=.55, caps=(False, False), per_tile=1.1)
    if lod == 0:
        k.tufts((0, .1, 0), .95, .44, .82, 24, .3, "midden", droop=.3, tone=.45, r=.012)
        for i in range(3):
            rnd = R("muck", i)
            a, d = rnd.uniform(0, TAU), rnd.uniform(.5, 1.2)
            k.lump((math.cos(a) * d, .1 + .25 * max(0, 1 - d), math.sin(a) * d), .13, .07, .11, "daub", sides=5, stacks=1, rough=.3,
                   seed=i, smooth=False, tone=0, ao=.38, per_tile=1.0)
        k.tube([(.55, .2, .2), (.92, 1.02, .42)], .02, 5, "plank")
        k.beam((.5, .24, .08), (.6, .2, .33), .025, .025, "iron")
    k.col((0, .25, 0), (1.9, .5, 1.6))


# ------------------------------------------------------------------ the practice yard

def shield(k, centre, r, lod, key, rect=RED, yaw=0.0, lean=0.0):
    sides = (14, 7)[lod]
    mark = k.mark()
    k.lathe((0, 0, 0), [(r, -.015), (r, .02)], sides, "boards", axis=(0, 0, 1), smooth=False, tone=R(key).uniform(.35, .65),
            caps=(True, lod != 0), per_tile=1.0)
    if lod == 1:
        face = disc((0, 0, 0), r * .9, sides, "painted", .4, 1.0, rect)
        turn = Matrix.Rotation(math.pi / 2, 3, "X")
        k.parts.append(([turn @ v + V((0, 0, .023)) for v in face[0]], *face[1:]))
    if lod == 0:
        # painted quarters laid just proud of the planks
        verts, faces = [V((0, 0, .026))], []
        for i in range(sides):
            a = TAU * i / sides
            verts.append(V((math.cos(a) * r * .9, math.sin(a) * r * .9, .022)))
        for i in range(sides):
            idx = [0, 1 + i, 1 + (i + 1) % sides]
            mat, rc = ("painted", rect) if (i * 4 // sides) % 2 == 0 else ("boards", None)
            uvs = ([(rc[0], rc[1]), (rc[2], rc[1]), (rc[2], rc[3])] if rc else [(verts[q].x / 2, verts[q].y / 2) for q in idx])
            faces.append((idx, uvs, mat))
        k.parts.append((verts, faces, False, .4, 1.0, 0.0, 0.0))
        k.tube([(math.cos(TAU * i / 14) * r, math.sin(TAU * i / 14) * r, .012) for i in range(15)], .019, 4, "iron", caps=(False, False),
               smooth=False)
    k.lathe((0, 0, .02), [(.075, 0), (.06, .035), (.02, .058)], (9, 4)[lod], "iron", axis=(0, 0, 1), caps=(False, True))
    k.move(mark, Matrix.Translation(centre) @ Matrix.Rotation(yaw, 4, "Y") @ Matrix.Rotation(lean, 4, "X"))


def dummy(k, lod):
    if lod == 2:
        k.beam((0, -.6, 0), (0, 1.86, 0), .17, .17, "beam", up=(0, 0, 1), caps=(False, True))
        k.lathe((0, 0, 0), [(.22, .75), (.2, 1.52)], 5, "linen", smooth=False, tone=.1, ao=.55, caps=(True, False))
        k.beam((-.62, 1.39, 0), (.62, 1.33, 0), .08, .08, "beam", caps=(False, False))
        k.lathe((.56, 1.2, .09), [(.3, -.01), (.3, .02)], 4, "boards", axis=(0, 0, 1), smooth=False, caps=(False, True))
        return
    k.tube([(0, -.6, 0), (.01, .6, 0), (.015, 1.86, 0)], [.105, .095, .075], (9, 6, 4)[lod], "beam", smooth=False, rough=.08,
           caps=(False, True))
    body = [(.12, .72), (.21, .80), (.225, .98), (.185, 1.10), (.235, 1.30), (.21, 1.46), (.10, 1.56)]
    if lod:
        body = [(.13, .72), (.23, .9), (.19, 1.1), (.23, 1.32), (.1, 1.56)]
    k.lathe((.012, 0, 0), body, (12, 8, 5)[lod], "linen", rough=.14, seed=5, tone=.1, ao=.58)
    k.lump((.015, 1.71, .01), .14, .15, .13, "linen", sides=(9, 6, 5)[lod], stacks=(3, 1, 1)[lod], flat=0, rough=.1, seed=9, tone=.15, ao=.65)
    k.beam((-.62, 1.39, -.0), (.62, 1.33, 0), .075, .075, "beam", chamfer=.012 if lod == 0 else 0)
    shield(k, (.56, 1.20, .09), .30, lod, "dummy", RED, -.12, -.04)
    if lod == 0:
        for y, r in ((.86, .229), (1.12, .197), (1.53, .132)):
            k.tube([(.012 + r * math.cos(TAU * i / 12), y + .012 * math.sin(i * 1.7), r * math.sin(TAU * i / 12)) for i in range(13)],
                   .012, 3, "straw", caps=(False, False), tone=.1)
        for i in range(30):
            rnd = R("dstraw", i)
            a = rnd.uniform(0, TAU)
            low = i < 20
            p = V((.012 + math.cos(a) * .14, .76 if low else 1.54, math.sin(a) * .14))
            k.spike(p, p + V((math.cos(a) * .17, (-1 if low else .5) * rnd.uniform(.07, .26), math.sin(a) * .17)), .016, tone=rnd.random())
        # a padded mitt on the bare end of the arm
        k.lump((-.60, 1.39, 0), .10, .085, .085, "linen", sides=8, stacks=2, flat=0, seed=2, tone=.1, ao=.6)
        k.beam((-.08, .14, -.42), (-.01, .55, -.06), .06, .06, "beam")
        k.beam((.45, .14, .12), (.07, .55, .03), .06, .06, "beam")
    for a in (0, math.pi / 2):
        mark = k.mark()
        k.beam((-.55, .045, 0), (.55, .045, 0), .13, .09 + .004 * (a > 0), "beam", tone=.35)
        k.move(mark, place(0, .002 * (a > 0), 0, a + .1))
    k.col((0, .9, 0), (.42, 1.8, .42))
    k.col((0, 1.35, 0), (1.3, .25, .2))


def sword(k, x, z, lod, key, lean):
    """A wooden waster, point down."""
    mark = k.mark()
    blade = [(0, 0), (.032, .10), (.036, .74), (-.036, .74), (-.032, .10)]
    board(k, blade, 0, .022, R("sw", key), "plank", .6)
    k.beam((-.11, .755, 0), (.11, .755, 0), .04, .035, "beam")
    k.tube([(0, .77, 0), (0, .97, 0)], .019, (6, 4, 3)[lod], "beam")
    k.lump((0, .995, 0), .034, .03, .034, "beam", sides=(7, 5, 4)[lod], stacks=1, flat=0)
    k.move(mark, Matrix.Translation((x, .06, z)) @ Matrix.Rotation(lean, 4, "X"))


def rack(k, lod):
    if lod == 2:
        for x in (-.85, .85):
            k.beam((x, -.6, -.1), (x, 1.32, -.1), .11, .11, "beam", up=(0, 0, 1), caps=(False, False))
        for x, rect in ((.52, GREEN), (.92, BLUE)):
            k.lathe((x, .49, .18), [(.3, -.02), (.3, .02)], 4, "painted", axis=(0, .2, 1), rect=rect, smooth=False, caps=(False, True))
        return
    for x in (-.85, .85):
        k.beam((x, -.6, -.1), (x, 1.32, -.1), .11, .11, "beam", up=(0, 0, 1), chamfer=.015 if lod == 0 else 0, caps=(False, True))
        k.beam((x, .05, -.45), (x, .05, .35), .12, .10, "beam")
        if lod == 0:
            k.beam((x, .08, .28), (x, .46, -.06), .07, .06, "beam")
    k.beam((-.98, .90, -.03), (.98, .895, -.03), .05, .09, "boards", seg=2, bend=.008)
    k.beam((-.98, .14, .1), (.98, .14, .1), .14, .045, "boards")
    k.beam((-.95, 1.22, -.1), (.95, 1.215, -.1), .06, .07, "beam")
    for i, x in enumerate((-.62, -.38)):      # the third place is for the sword the player can take
        sword(k, x, .12, lod, i, -.13)
    if lod == 0:
        for x in (-.74, -.5, -.26, -.02, .2):
            k.beam((x, .9, -.0), (x, .93, .09), .03, .03, "beam")
    k.tube([(.12, .13, .14), (.14, 2.22, -.06)], .019, (7, 4, 3)[lod], "boards", smooth=False)
    k.loft([[(.14 - .014, 2.21, -.06), (.14, 2.21, -.048), (.14 + .014, 2.21, -.06), (.14, 2.21, -.072)],
            [(.098, 2.30, -.07), (.14, 2.30, -.058), (.182, 2.30, -.07), (.14, 2.30, -.082)], [(.142, 2.50, -.088)] * 4], "iron", tone=.7)
    shield(k, (.52, .50, .17), .31, lod, "r1", GREEN, .06, -.20)
    shield(k, (.92, .47, .21), .29, lod, "r2", BLUE, .30, -.20)
    k.col((0, .65, -.05), (2.0, 1.3, .55))


def target(k, lod):
    if lod == 2:
        k.lathe((0, 1.08, 0), [(.6, -.14), (.6, .12)], 7, "straw", axis=(0, .14, 1), smooth=False, caps=(False, True), tone=.35)
        k.parts.append(disc((0, 0, 0), .28, 5, "painted", .6, 1.0, RED))
        k.move((len(k.parts) - 1, len(k.boxes)), Matrix.Translation((0, 1.1, .135)) @ Matrix.Rotation(math.pi / 2 - .14, 4, "X"))
        for x in (-.45, .45):
            k.beam((x * 1.25, -.05, .28), (x * .55, 1.55, -.2), .08, .07, "beam", up=(0, 0, 1), caps=(False, False))
        return
    centre = V((0, 1.08, 0))
    lean = Matrix.Translation(centre) @ Matrix.Rotation(-.14, 4, "X")
    sides = (18, 8)[lod]
    mark = k.mark()
    k.lathe((0, 0, 0), [(.53, -.16), (.60, -.09), (.60, .06), (.55, .12)], sides, "straw", axis=(0, 0, 1), rough=.035, seed=4,
            caps=(True, False), tone=.35, per_tile=1.0)
    k.lathe((0, 0, 0), [(.55, .12), (.47, .14)], sides, "straw", axis=(0, 0, 1), caps=(False, False), solid=False, tone=.25, rough=0)
    k.parts[-1] = facing_front(k.parts[-1])
    rings = [(.47, "linen", None, .8), (.34, "painted", RED, .6), (.22, "linen", None, .8), (.10, "painted", RED, .6)]
    if lod:
        rings = [(.47, "linen", None, .7), (.24, "painted", RED, .6)]
    for i, (r, mat, rect, tone) in enumerate(rings):
        inner = rings[i + 1][0] if i + 1 < len(rings) else 0
        verts, faces = [], []
        for s in range(sides):
            a, b = TAU * s / sides, TAU * (s + 1) / sides
            z = .14 + .004 * i
            quad = [V((math.cos(a) * r, math.sin(a) * r, z)), V((math.cos(b) * r, math.sin(b) * r, z))]
            quad += [V((math.cos(b) * inner, math.sin(b) * inner, z)), V((math.cos(a) * inner, math.sin(a) * inner, z))] if inner else [V((0, 0, z))]
            n = len(verts)
            verts += quad
            uvs = [(q.x / .8, q.y / .8) for q in quad] if not rect else [(rect[0] + (rect[2] - rect[0]) * (.5 + q.x),
                                                                           rect[1] + (rect[3] - rect[1]) * (.5 + q.y)) for q in quad]
            faces.append((list(range(n, n + len(quad))), uvs, mat))
        k.parts.append((verts, faces, False, tone, 1.0, 0.0, 0.0))
    if lod == 0:
        for j, (x, y, dx, dy) in enumerate(((.05, .09, -.05, .1), (-.22, -.05, -.18, -.05), (.3, -.28, .15, -.1))):
            d = V((dx, dy, 1)).normalized()
            p = V((x, y, .08))
            e = p + d * .62
            k.tube([p, e], .007, (4, 3)[lod], "plank", caps=(False, True))
            if lod == 0:
                for q in range(3):
                    a = TAU * q / 3 + j
                    side = d.orthogonal().normalized()
                    side.rotate(Matrix.Rotation(a, 3, d))
                    k.sheet([[e - d * .02, e - d * .02 + side * .004], [e - d * .13, e - d * .11 + side * .035]], "linen", thick=.002, tone=.9)
    k.move(mark, lean)
    for x in (-.45, .45):
        k.beam((x * 1.25, -.05, .28), (x * .55, 1.55, -.20), .075, .065, "beam", up=(0, 0, 1))
    k.beam((0, -.05, -.85), (0, 1.5, -.22), .075, .065, "beam", up=(1, 0, 0))
    k.beam((-.55, .47, .17), (.55, .47, .17), .06, .07, "beam")
    k.col((0, .8, -.05), (1.2, 1.6, .5))


def bow_stand(k, lod):
    """The rack's smaller brother, for the bow and arrows. The places at x = -.38 and the peg at -.10 are the player's."""
    stave = [(.098, .14, .128), (.10, .50, .072), (.101, .95, .012), (.103, 1.34, -.046), (.105, 1.67, -.096)]
    if lod == 2:
        for x in (-.55, .55):
            k.beam((x, -.5, -.08), (x, 1.15, -.08), .09, .09, "beam", up=(0, 0, 1), caps=(False, False))
        k.beam((-.6, .95, -.02), (.6, .95, -.02), .05, .08, "boards", caps=(False, False))
        k.beam((-.6, .12, .09), (.6, .12, .09), .14, .045, "boards", caps=(False, False))
        k.tube([stave[0], stave[-1]], [.016, .008], 3, "boards", caps=(False, False), smooth=False)
        return
    for x in (-.55, .55):
        k.beam((x, -.5, -.08), (x, 1.15, -.08), .09, .09, "beam", up=(0, 0, 1), chamfer=.012 if lod == 0 else 0, caps=(False, True))
        k.beam((x, .045, -.20), (x, .045, .25), .10, .09, "beam", tone=.4)
        if lod == 0:
            k.beam((x, .08, .19), (x, .38, -.05), .055, .05, "beam", caps=(False, False))
    k.beam((-.62, .95, -.022), (.62, .948, -.022), .045, .08, "boards", seg=2 if lod == 0 else 1, bend=.006 if lod == 0 else 0)
    k.beam((-.62, .12, .09), (.62, .12, .09), .14, .045, "boards")
    # the stout peg the player's quiver hangs from, knob and all
    k.tube([(-.10, .944, -.03), (-.10, .953, .064), (-.10, .959, .082)] if lod == 0 else [(-.10, .944, -.03), (-.10, .957, .082)],
           [.023, .021, .027] if lod == 0 else .023, 7 if lod == 0 else 4, "beam", smooth=False, caps=(False, True), tone=.3)
    if lod == 0:
        for x in (-.44, -.32, .04, .16, .31):     # pegs either side of the bows and arrows
            k.beam((x, .962, -.01), (x, .985, .055), .022, .022, "beam", caps=(False, True))
    # an unstrung stave, thick in the middle, with pale nocks
    if lod == 0:
        k.tube(stave, [.010, .018, .021, .015, .008], 6, "plank", smooth=True, tone=.6, squash=.8)
    else:
        k.tube([stave[0], stave[2], stave[-1]], [.011, .020, .009], 3, "plank", smooth=False, tone=.75)
    # shafts waiting for heads and feathers
    shafts = ((.215, .150, .232, .985, .002), (.245, .112, .236, .975, -.004), (.262, .165, .275, .990, .001), (.238, .135, .262, .955, .006))
    for i, (x0, z0, x1, y1, z1) in enumerate(shafts if lod == 0 else shafts[::2]):
        k.tube([(x0, .14, z0), (x1, y1, z1 + .016)], .0058, 3, "plank", smooth=False, caps=(False, lod == 0), tone=.85 - .1 * i)
    # a basket for heads, glue and thread
    basket_at(k, .43, 0, .30, lod, "bows", apples=False, s=.55)
    k.col((0, .55, .04), (1.25, 1.1, .45))


def facing_front(part):
    verts, faces, *rest = part
    out = []
    for idx, uvs, m in faces:
        p = [verts[i] for i in idx]
        out.append((idx, uvs, m) if (p[1] - p[0]).cross(p[2] - p[0]).z > 0 else (idx[::-1], uvs[::-1], m))
    return (verts, out, *rest)


# ------------------------------------------------------------------ making the meshes

def fence_rail_b(k, lod):
    fence_rail(k, lod, broken=True)


KITS = {  # name: (function, levels)
    **{n: (f, lv) for f, lv, n in [(f, lv, f.__name__) for f, lv in (
        (fence_rail, 3), (fence_rail_b, 3), (ring_rail, 3), (fence_wattle, 3), (fence_pale, 3), (wall_dry, 3), (fence_post, 2), (gate_field, 3),
        (gate_open, 3), (cart, 3), (wagon, 3), (haystack, 3), (hayrack, 2), (woodpile, 3), (stall_a, 3), (stall_b, 3), (trough, 2),
        (plough, 2), (beehives, 3), (midden, 3), (barrel, 2), (barrels, 2), (crate, 2), (crates, 2), (sacks, 2), (basket, 2), (bucket, 2),
        (ladder, 2), (chopping, 2), (bench, 2), (table, 2), (laundry, 3), (lantern, 3), (noticeboard, 3), (scarecrow, 3),
        (grindstone, 2), (bed_a, 3), (bed_b, 3), (dummy, 3), (rack, 3), (bow_stand, 3), (target, 3))]}
}


def material(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


def mesh_object(name, parts):
    coords, polys, uvs, cols, mats, smooth, names = [], [], [], [], [], [], []
    for verts, faces, soft, tone, ao, moss, glow in parts:
        base = len(coords)
        coords.extend((v.x, -v.z, v.y) for v in verts)
        for idx, uv, mat in faces:
            p = [verts[i] for i in idx]
            normal = V()
            for i in range(len(p)):
                a, b = p[i], p[(i + 1) % len(p)]
                normal += (a - p[0]).cross(b - p[0])
            if normal.length < 1e-10:
                continue
            normal.normalize()
            if mat not in names:
                names.append(mat)
            polys.append([base + i for i in idx])
            mats.append(names.index(mat))
            smooth.append(soft)
            uvs.extend(uv)
            for q in p:
                # grime: darker at the foot and on faces that look down
                grime = ao * (0.55 + 0.45 * min(max(q.y / 0.55, 0.0), 1.0)) * (1.0 - 0.3 * max(-normal.y, 0.0))
                green = moss * (0.35 + 0.65 * max(normal.y, 0.0))
                cols.append((min(max(grime, .3), 1), min(green, .5), min(max(tone, 0), 1), glow))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(coords, [], polys)
    for n in names:
        mesh.materials.append(material(n))
    mesh.polygons.foreach_set("material_index", mats)
    mesh.polygons.foreach_set("use_smooth", smooth)
    layer = mesh.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", [c for uv in uvs for c in uv])
    colour = mesh.color_attributes.new("Color", "BYTE_COLOR", "CORNER")
    colour.data.foreach_set("color", [c for rgba in cols for c in rgba])
    mesh.color_attributes.active_color = colour
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def collision(name, boxes):
    coords, polys = [], []
    for centre, size, yaw in boxes:
        base = len(coords)
        m = Matrix.Rotation(yaw, 3, "Y")
        for sx, sy, sz in ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)):
            p = centre + m @ V((sx * size.x / 2, sy * size.y / 2, sz * size.z / 2))
            coords.append((p.x, -p.z, p.y))
        polys.extend([base + i for i in f] for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(coords, [], polys)
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def build(name):
    function, levels = KITS[name]
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    report = []
    for lod in range(levels):
        k = Kit()
        function(k, lod)
        ob = mesh_object(f"{name}_LOD{lod}", k.parts)
        report.append(sum(len(p.vertices) - 2 for p in ob.data.polygons))
        if lod == 0 and k.boxes and name not in ("bucket", "basket", "ladder"):
            collision(f"{name}_COL", k.boxes)
    bpy.ops.export_scene.gltf(filepath=str(OUT / f"{name}.glb"), export_format="GLB", export_image_format="NONE", export_normals=True,
                              export_texcoords=True, export_tangents=False, export_apply=True, export_yup=True,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_cameras=False, export_lights=False,
                              export_animations=False)
    print("KIT", name, report, flush=True)


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    OUT.mkdir(exist_ok=True)
    for kit in sys.argv[1:] or KITS:
        build(kit)
