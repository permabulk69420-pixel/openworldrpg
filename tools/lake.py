"""The fisherman's place on the lake shore: the hut, the jetty, two boats, the net rack and the fish rack.

    python3 /home/claude/work/hh/bl.py - tools/lake.py [kit ...]

Built with timber.py's builder (glTF axes, +Y up, front +Z, metres). Origins on the ground, except the jetty
(y = 0 is the top of the deck, the shore end at z = 0) and the rowing boat (y = 0 is the water line).
"""

import math
import random
import sys

sys.path.insert(0, "tools")
import timber  # noqa: E402
from timber import Builder, V, build_kit, slope, ridge_cap  # noqa: E402,F401

import bits  # noqa: E402
from bits import TAU, quad  # noqa: E402

_tiles = dict(timber.TILE)
from tavern import FOOD, col_solid, uv_in  # noqa: E402

timber.TILE.update(_tiles)  # tavern changes two tile sizes for the indoors

from mathutils import Matrix, noise  # noqa: E402

UP = V((0, 1, 0))


def R(*key):
    return random.Random(":".join(map(str, key)))


def clamp(x, a=0.0, c=1.0):
    return min(max(x, a), c)


# ------------------------------------------------------------------ pieces


def both(b, pts, mat, uv=None, tone=0.5, grime=1.0, moss=0.0, gap=0.0006):
    """A face seen from both sides (nothing here is drawn from behind)."""
    pts = [V(p) for p in pts]
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
    if n.length < 1e-10:
        return
    n.normalize()
    b.face(pts, mat, uv=uv, tone=tone, grime=grime, moss=moss)
    back = [p - n * gap for p in pts][::-1]
    b.face(back, mat, uv=uv[::-1] if uv else None, tone=tone, moss=moss,
           grime=grime[::-1] if isinstance(grime, list) else grime)


def plank(b, p0, p1, w, t, up=(0, 1, 0), mat="boards", tone=0.55, grime=1.0, moss=0.0, segs=1, ch=0.007,
          jag=0.0, wob=0.0, sag=0.0, ends=(True, True), key=None):
    """A sawn or riven timber on its centre line: w across, t along `up`, the grain along it.
    jag: how ragged the two ends are; grime may be a function of the point."""
    p0, p1 = V(p0), V(p1)
    axis = p1 - p0
    length = axis.length
    if length < 1e-4:
        return
    axis.normalize()
    up = V(up)
    if abs(axis.dot(up.normalized())) > 0.97:
        up = V((0, 0, 1)) if abs(axis.z) < 0.9 else V((1, 0, 0))
    up = (up - axis * up.dot(axis)).normalized()
    side = axis.cross(up)
    rnd = R("pl", key if key is not None else (round(p0.x, 3), round(p0.y, 3), round(p0.z, 3), round(p1.x, 3), round(p1.z, 3)))
    x, y = w / 2, t / 2
    if b.lod == 0 and ch > 0:
        c = min(ch, w * 0.3, t * 0.35)
        sec = [(-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c)]
    else:
        sec = [(-x, -y), (x, -y), (x, y), (-x, y)]
        segs = 1 if b.lod else segs
    n = len(sec)
    shift = [rnd.uniform(-jag, jag) for _ in range(n)], [rnd.uniform(-jag, jag) for _ in range(n)]
    rings = []
    for i in range(segs + 1):
        f = i / segs
        mid = p0.lerp(p1, f) - UP * sag * math.sin(math.pi * f)
        if wob and 0 < i < segs:
            mid = mid + side * rnd.uniform(-wob, wob) + up * rnd.uniform(-wob, wob) * 0.5
        ring = []
        for j, (sx, sy) in enumerate(sec):
            q = mid + side * sx + up * sy
            if i == 0:
                q = q + axis * shift[0][j]
            elif i == segs:
                q = q + axis * shift[1][j]
            ring.append(q)
        rings.append((ring, f * length, mid))
    tile = timber.TILE.get(mat, 1.0)
    girth = [0.0]
    for j in range(n):
        a, d = sec[j], sec[(j + 1) % n]
        girth.append(girth[-1] + math.hypot(d[0] - a[0], d[1] - a[1]))
    u0, us, v0 = rnd.random(), 1 / tile, rnd.random()
    if mat in ("boards", "plank"):  # keep to one board of the sheet
        strips = 9 if mat == "boards" else 8
        u0 = rnd.randrange(strips) / strips + 0.008
        us = min(us, (1 / strips - 0.016) / max(w, t, 1e-4) * 0.5)

    def uv_(u, along):
        a, c = u0 + min(u, girth[-1]) * us, along / tile + v0
        return (c, a) if mat == "plank" else (a, c)  # the plank sheet's grain runs across

    def shade(p):
        return grime(p) if callable(grime) else grime

    def green(pts):
        return [moss(p) for p in pts] if callable(moss) else moss

    for i in range(segs):
        (r0, l0, m0), (r1, l1, m1) = rings[i], rings[i + 1]
        for j in range(n):
            k = (j + 1) % n
            pts = [r0[j], r0[k], r1[k], r1[j]]
            out = (r0[j] + r0[k]) / 2 - m0
            uu = (girth[j] % max(w, 1e-3), girth[j] % max(w, 1e-3) + (girth[j + 1] - girth[j]))
            quad(b, pts, mat, uv=[uv_(uu[0], l0), uv_(uu[1], l0), uv_(uu[1], l1), uv_(uu[0], l1)], tone=tone,
                 grime=[shade(p) for p in pts], moss=green(pts), want=out - axis * out.dot(axis))
    for on, (ring, _, _), way in ((ends[0], rings[0], -axis), (ends[1], rings[-1], axis)):
        if on:
            quad(b, ring, mat, uv=[uv_(sx + x, sy + y) for sx, sy in sec], tone=max(0.0, tone - 0.15),
                 grime=0.75 * shade(ring[0]), moss=green(ring), want=way)


def pole(b, pts, radii, sides=8, mat="beam", tone=0.5, grime=1.0, moss=0.0, caps=(True, True), end_mat=None,
         lumpy=0.0):
    """A round stick through `pts`. grime and moss may be functions of the point."""
    pts = [V(p) for p in pts]
    radii = list(radii) if isinstance(radii, (list, tuple)) else [radii] * len(pts)
    tile = timber.TILE.get(mat, 1.0)
    u0, v0 = b.rng.random(), b.rng.random()
    normal, rings, dist = None, [], 0.0
    for i, p in enumerate(pts):
        tg = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if normal is None:
            normal = V((1, 0, 0)) if abs(tg.x) < 0.9 else V((0, 0, 1))
        normal = (normal - tg * normal.dot(tg)).normalized()
        other = tg.cross(normal)
        dist += (p - pts[i - 1]).length if i else 0
        ring = []
        for k in range(sides):
            r = radii[i] * (1 + (noise.noise(p * 6 + V((k * 1.7, 0, 0))) * lumpy if lumpy else 0))
            ring.append(p + (normal * math.cos(TAU * k / sides) + other * math.sin(TAU * k / sides)) * r)
        rings.append((ring, dist, p))
    g = b.group() if sides > 4 else None
    circ = TAU * max(radii)

    def f(v, p):
        return v(p) if callable(v) else v

    for (r0, d0, c0), (r1, d1, c1) in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            q = [r0[k], r0[j], r1[j], r1[k]]
            uv = [(circ * k / sides / tile + u0, d0 / tile + v0), (circ * (k + 1) / sides / tile + u0, d0 / tile + v0),
                  (circ * (k + 1) / sides / tile + u0, d1 / tile + v0), (circ * k / sides / tile + u0, d1 / tile + v0)]
            if (q[1] - q[0]).cross(q[3] - q[0]).dot((r0[k] + r0[j]) / 2 - c0) < 0:
                q, uv = q[::-1], uv[::-1]
            b.face(q, mat, uv=uv, tone=tone, grime=[f(grime, p) for p in q], moss=[f(moss, p) for p in q], group=g)
    for on, i, way in ((caps[0], 0, pts[0] - pts[1]), (caps[1], -1, pts[-1] - pts[-2])):
        if on and radii[i] > 1e-4:
            ring = rings[i][0]
            quad(b, ring, end_mat or mat, tone=clamp(tone - 0.1), grime=f(grime, pts[i]) * 0.85, moss=f(moss, pts[i]), want=way)
    return [r for r, _, _ in rings]


def sweep(b, pts, w, t, ups, mat="beam", tone=0.5, grime=1.0, moss=0.0, caps=(True, True)):
    """A squared timber bent through `pts` in one piece: w across, t along `ups` (one, or one per point)."""
    pts = [V(p) for p in pts]
    ups = [V(u) for u in ups] if isinstance(ups, list) else [V(ups)] * len(pts)
    tile = timber.TILE.get(mat, 1.0)
    u0, v0 = b.rng.randrange(9) / 9 + 0.008, b.rng.random()
    rings, dist, mids = [], 0.0, []
    for i, p in enumerate(pts):
        tg = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        up = (ups[i] - tg * ups[i].dot(tg)).normalized()
        side = tg.cross(up)
        dist += (p - pts[i - 1]).length if i else 0
        rings.append(([p + side * x + up * y for x, y in ((-w / 2, -t / 2), (w / 2, -t / 2), (w / 2, t / 2), (-w / 2, t / 2))], dist, p))

    def shade(p):
        return grime(p) if callable(grime) else grime

    for (r0, d0, c0), (r1, d1, c1) in zip(rings, rings[1:]):
        for j in range(4):
            k = (j + 1) % 4
            q = [r0[j], r0[k], r1[k], r1[j]]
            wide = min(w if j % 2 == 0 else t, 0.09) / 2
            quad(b, q, mat, uv=[(u0, d0 / tile + v0), (u0 + wide, d0 / tile + v0), (u0 + wide, d1 / tile + v0), (u0, d1 / tile + v0)],
                 tone=tone, grime=[shade(p) for p in q], moss=moss, want=(r0[j] + r0[k]) / 2 - c0)
    for on, (ring, _, _), way in ((caps[0], rings[0], pts[0] - pts[1]), (caps[1], rings[-1], pts[-1] - pts[-2])):
        if on:
            quad(b, ring, mat, tone=tone - 0.12, grime=shade(ring[0]) * 0.8, moss=moss, want=way)


def rope(b, pts, r=0.011, tone=0.3, sides=None, caps=(True, True)):
    pole(b, pts, r, sides or (4 if b.lod == 0 else 3), "straw", tone=tone, grime=0.6, caps=caps)


def coil(b, c, normal, r, turns, thick=0.012, tone=0.3, seg=14, key=0):
    """A coil of rope lying against a surface that faces `normal`."""
    c, n = V(c), V(normal).normalized()
    a = n.orthogonal().normalized()
    e = n.cross(a)
    rnd = R("coil", key)
    pts = []
    seg = seg if b.lod == 0 else 8
    turns = turns if b.lod == 0 else 2
    ox, oy, rr = 0, 0, r
    for i in range(int(turns * seg) + 1):
        if i % seg == 0:
            ox, oy, rr = rnd.uniform(-0.015, 0.015), rnd.uniform(-0.015, 0.015), r * rnd.uniform(0.86, 1.08)
        q = TAU * i / seg
        pts.append(c + a * (math.cos(q) * rr + ox) + e * (math.sin(q) * rr + oy) + n * (i / seg * thick * 0.7))
    rope(b, pts, thick, tone)


def stone(b, c, sx, sy, sz, yaw=0.0, tone=0.5, moss=0.0, grime=1.0, key=0):
    """A rough field stone about sx by sy by sz."""
    c = V(c)
    rnd = R("stone", key, round(c.x, 2), round(c.z, 2), round(c.y, 2))
    seed = V((rnd.uniform(0, 40), rnd.uniform(0, 40), rnd.uniform(0, 40)))
    rot = Matrix.Rotation(yaw, 3, "Y")
    n = 2 if b.lod == 0 and sx < 0.9 and c.y > -0.1 else 1
    pts = {}

    def pt(i, j, k):
        key_ = (i, j, k)
        if key_ not in pts:
            d = V((i / n * 2 - 1, j / n * 2 - 1, k / n * 2 - 1))
            m = max(abs(d.x), abs(d.y), abs(d.z))
            s = d.normalized()
            d = (d / m).lerp(s, 0.42)
            f = 1 + noise.noise(d * 1.4 + seed) * 0.38
            pts[key_] = c + rot @ V((d.x * sx / 2 * f, d.y * sy / 2 * f, d.z * sz / 2 * f))
        return pts[key_]

    uvoff = (rnd.random(), rnd.random())
    for axis in range(3):
        for hi in (0, n):
            for i in range(n):
                for j in range(n):
                    q = []
                    for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        idx = [i + di, j + dj]
                        idx.insert(axis, hi)
                        q.append(pt(*idx))
                    mid = (q[0] + q[1] + q[2] + q[3]) / 4
                    w = mid - c
                    if (q[1] - q[0]).cross(q[2] - q[0]).dot(w) < 0:
                        q = q[::-1]
                    b.face(q, "rubble", tone=tone, moss=moss, grime=grime, uvoff=uvoff)


def nail(b, p, n, r=0.008, tone=0.45):
    if b.lod:
        return
    p, n = V(p), V(n).normalized()
    a = n.orthogonal().normalized()
    e = n.cross(a)
    ring = [p + (a * math.cos(q) + e * math.sin(q)) * r for q in (0.0, TAU / 3, TAU * 2 / 3)]
    for i in range(3):
        quad(b, [ring[i], ring[(i + 1) % 3], p + n * r * 0.6], "iron", tone=tone, want=n)


def bucket(b, x, y, z, r=0.14, h=0.26, key=0):
    """A stave bucket with two hoops and a rope bail."""
    sides = 14 if b.lod == 0 else 8
    rnd = R("bucket", key)

    def at(k, rr, yy):
        a = TAU * k / sides
        return V((x + math.cos(a) * rr, y + yy, z + math.sin(a) * rr))

    for k in range(sides):
        a = TAU * (k + 0.5) / sides
        out = V((math.cos(a), 0, math.sin(a)))
        tn = 0.5 + rnd.uniform(-0.15, 0.15)
        quad(b, [at(k, r * 0.86, 0), at(k + 1, r * 0.86, 0), at(k + 1, r, h), at(k, r, h)], "boards", tone=tn, want=out)
        if b.lod == 0:
            quad(b, [at(k, r - 0.016, h), at(k + 1, r - 0.016, h), at(k + 1, r, h), at(k, r, h)], "plank", tone=tn, want=UP)
            quad(b, [at(k, r * 0.86 - 0.016, 0.03), at(k + 1, r * 0.86 - 0.016, 0.03), at(k + 1, r - 0.016, h), at(k, r - 0.016, h)],
                 "boards", tone=tn - 0.2, grime=[0.4, 0.4, 0.9, 0.9], want=-out)
            for yy in (h * 0.14, h * 0.76):
                rr = r * (0.86 + 0.14 * yy / h) + 0.0022
                r1 = r * (0.86 + 0.14 * (yy + 0.028) / h) + 0.0022
                quad(b, [at(k, rr, yy), at(k + 1, rr, yy), at(k + 1, r1, yy + 0.028), at(k, r1, yy + 0.028)], "iron",
                     tone=0.5, want=out)
    quad(b, [at(k, r * 0.86 - 0.016, 0.06) for k in range(sides)], "iron", tone=0.3, grime=0.7, want=UP)
    if b.lod == 0:
        pts = [V((x + math.cos(t) * (r + 0.004), y + h - 0.035 + math.sin(t) * 0.07, z + math.sin(t) * 0.09))
               for t in [math.pi * i / 10 for i in range(11)]]
        rope(b, pts, 0.008, 0.25, caps=(False, False))


# ------------------------------------------------------------------ the hut

HX, HZ = 2.3, 1.8  # walls
WALL = 2.22
RIDGE = 4.39  # top of the thatch
EAVE_F = (3.02, 2.25)  # porch eave: z, y of the top
KINK = (1.8, 2.55)


def under(z):
    """The underside of the roof over the gable walls."""
    return 4.04 - abs(z)


def wall_boards(b, a, e, key, top, holes=(), tone=0.62):
    """Upright boards with battens over the joints. a, e: (x, z); outside is n = d x up.
    top(x, z): height here; holes: (u0, u1, y0, y1)."""
    a, e = V((a[0], 0, a[1])), V((e[0], 0, e[1]))
    L = (e - a).length
    d = (e - a).normalized()
    n = d.cross(UP)
    rnd = R("wall", key)

    def pt(u, y, off=0.0):
        return a + d * u + UP * y + n * off

    def top_at(u):
        p = a + d * u
        return top(p.x, p.z)

    # something dark behind, so no gap shows the sky through
    cuts = sorted({0.02, L - 0.02, L / 2}) if b.lod < 2 else []
    for u0, u1 in zip(cuts, cuts[1:]):
        quad(b, [pt(u0, 0.1, -0.03), pt(u1, 0.1, -0.03), pt(u1, top_at(u1), -0.03), pt(u0, top_at(u0), -0.03)],
             "boards", tone=0.15, grime=0.3, want=n)

    step = {0: 0.205, 1: 0.7, 2: 9.0}[b.lod]
    edges = sorted({0.0, L} | {h[0] for h in holes} | {h[1] for h in holes} | ({L / 2} if b.lod == 2 else set()))
    joints = [0.0]
    for x0, x1 in zip(edges, edges[1:]):
        k = max(1, round((x1 - x0) / step))
        ws = [rnd.uniform(0.75, 1.3) for _ in range(k)]
        u = x0
        for w in ws:
            joints.append(u + (x1 - x0) * w / sum(ws))
            u = joints[-1]
    for u0, u1 in zip(joints, joints[1:]):
        if u1 - u0 < 0.015:
            continue
        cu = (u0 + u1) / 2
        spans, y = [], 0.17
        for h0, h1 in sorted((h[2], h[3]) for h in holes if h[0] - 1e-4 <= cu <= h[1] + 1e-4):
            if h0 > y:
                spans.append((y, h0))
            y = max(y, h1)
        spans.append((y, None))
        new = rnd.random() < 0.14
        mat = "plank" if new else "boards"
        tn = (0.42 if new else tone) + rnd.uniform(-0.17, 0.14)
        z0 = rnd.uniform(-0.006, 0.007)
        lean = rnd.uniform(-0.006, 0.006)
        foot = rnd.uniform(-0.035, 0.05)  # boards rot off unevenly at the bottom
        gap = 0.004 if b.lod == 0 else 0.0
        col = rnd.randrange(9) / 9 + 0.012
        v0 = rnd.random()
        damp = rnd.uniform(0.45, 0.8)
        for ya, yb in spans:
            t0 = yb if yb is not None else top_at(u0)
            t1 = yb if yb is not None else top_at(u1)
            if yb is None and t0 <= ya:
                continue
            ya_ = ya + (foot if ya < 0.2 else 0.0)
            rows = [(ya_, ya_, damp)]
            if b.lod == 0 and ya < 0.3 and min(t0, t1) > 0.9:
                rows.append((ya_ + rnd.uniform(0.14, 0.34), ya_ + rnd.uniform(0.14, 0.34), 0.88))
                rows.append((0.85, 0.85, 1.0))
            rows.append((t0, t1, 0.8 if yb is None else 0.95))
            for (p0, q0, g0), (p1, q1, g1) in zip(rows, rows[1:]):
                s0, s1 = lean * p0 / 2, lean * p1 / 2
                pts = [pt(u0 + gap + s0, p0, z0), pt(u1 - gap + s0, q0, z0), pt(u1 - gap + s1, q1, z0), pt(u0 + gap + s1, p1, z0)]
                wd = min((u1 - u0) / 2.0, 0.09)
                uv = [(col, p0 / 2 + v0), (col + wd, q0 / 2 + v0), (col + wd, q1 / 2 + v0), (col, p1 / 2 + v0)]
                if mat == "plank":
                    uv = [(v_ * 1.25, u_) for u_, v_ in uv]
                quad(b, pts, mat, uv=uv, tone=tn, grime=[g0, g0, g1, g1], want=n)
                if b.lod == 0:
                    for i0, i1, way in ((0, 3, -d), (1, 2, d)):
                        side = [pts[i0], pts[i1], pts[i1] - n * 0.024, pts[i0] - n * 0.024]
                        quad(b, side, mat, uv=[(col, p0), (col, p1), (col + 0.01, p1), (col + 0.01, p0)], tone=tn - 0.1,
                             grime=0.6, want=way)
            if b.lod == 0:  # its cut ends
                for yy0, yy1, way in ((ya_, ya_, -UP), (t0, t1, UP)):
                    if yy0 < 2.0:
                        quad(b, [pt(u0 + gap, yy0, z0), pt(u1 - gap, yy1, z0), pt(u1 - gap, yy1, z0 - 0.024),
                                 pt(u0 + gap, yy0, z0 - 0.024)], mat, tone=tn - 0.15, grime=0.7, want=way)
                nail(b, pt(cu + rnd.uniform(-0.03, 0.03), ya + 0.1 + rnd.uniform(0, 0.04), z0), n) if ya < 0.3 else None
    if b.lod:
        return
    # battens over the joints: not all of them are left
    for u in joints[1:-1]:
        if any(h[0] - 0.03 < u < h[1] + 0.03 for h in holes) or rnd.random() < 0.12:
            continue
        w = rnd.uniform(0.032, 0.05)
        y0 = 0.19 + rnd.uniform(0, 0.09)
        y1 = top_at(u) - 0.02
        if rnd.random() < 0.09:
            y1 = y0 + (y1 - y0) * rnd.uniform(0.35, 0.7)  # broken off
        lean = rnd.uniform(-0.012, 0.012)
        tn = tone + rnd.uniform(-0.16, 0.16)
        plank(b, pt(u, y0, 0.017), pt(u + lean, y1, 0.017), w, 0.018, up=n, mat="boards", tone=tn, ch=0.0,
              jag=0.012, ends=(True, y1 < 1.9), grime=lambda p: 0.55 + 0.45 * clamp((p.y - 0.15) / 0.7), key=(key, u))


def footing(b):
    """A low footing of field stones under a timber sill; it reaches well down for uneven ground."""
    rnd = R("footing")
    for x0, z0, x1, z1 in ((-HX, HZ, HX, HZ), (HX, HZ, HX, -HZ), (HX, -HZ, -HX, -HZ), (-HX, -HZ, -HX, HZ)):
        a, e = V((x0, 0, z0)), V((x1, 0, z1))
        L = (e - a).length
        d = (e - a) / L
        n = d.cross(UP)
        # the core the stones are bedded in
        quad(b, [a + n * -0.02 - UP * 0.45, e + n * -0.02 - UP * 0.45, e + n * -0.02 + UP * 0.1, a + n * -0.02 + UP * 0.1],
             "rubble", tone=0.25, grime=0.45, want=n)
        if b.lod == 2:
            continue
        for row, (yy, h) in enumerate(((0.035, 0.22), (-0.22, 0.34))):
            u = 0.0 + rnd.uniform(0, 0.1)
            while u < L - 0.05:
                w = rnd.uniform(0.34, 0.62) * (2.0 if b.lod else 1.0)
                if b.lod == 0 or row == 0:
                    stone(b, a + d * (u + w / 2) + UP * (yy + rnd.uniform(-0.025, 0.02)) + n * rnd.uniform(-0.01, 0.035),
                          w * 1.08, h * rnd.uniform(0.85, 1.15), rnd.uniform(0.18, 0.24), yaw=math.atan2(-d.z, d.x),
                          tone=rnd.uniform(0.32, 0.62), moss=rnd.uniform(0, 0.4) if yy < 0.1 else 0.0, grime=0.95, key=row)
                u += w * 0.98


def door_and_window(b):
    z = HZ
    n = V((0, 0, 1))
    rnd = R("door")
    d0, d1, dy0, dy1 = -0.92, 0.02, 0.17, 1.93
    # posts and lintel of the door
    for x in (d0 - 0.065, d1 + 0.065):
        plank(b, (x, 0.1, z + 0.02), (x + rnd.uniform(-0.008, 0.008), WALL - 0.1, z + 0.02), 0.12, 0.09, up=n, mat="beam", tone=0.5, segs=2, wob=0.006, ch=0.012)
    plank(b, (d0 - 0.19, dy1 + 0.07, z + 0.035), (d1 + 0.2, dy1 + 0.06, z + 0.035), 0.14, 0.11, up=n, mat="beam", tone=0.45, segs=3, wob=0.008, ch=0.014, jag=0.02)
    # the leaf: five planks
    widths = [rnd.uniform(0.8, 1.2) for _ in range(5)]
    x = d0 + 0.008
    for i, w in enumerate(widths):
        w = (d1 - d0 - 0.016) * w / sum(widths)
        if b.lod < 2 or i == 0:
            ww = w if b.lod < 2 else d1 - d0
            xx = x + ww / 2
            plank(b, (xx, dy0 + 0.02 + rnd.uniform(0, 0.025), z - 0.005), (xx + rnd.uniform(-0.004, 0.004), dy1 - 0.012, z - 0.005),
                  ww - (0.006 if b.lod == 0 else 0), 0.036, up=n, mat="plank", tone=0.24 + rnd.uniform(-0.1, 0.1), jag=0.008,
                  grime=lambda p: 0.5 + 0.5 * clamp((p.y - 0.15) / 0.55), segs=2, key=("door", i))
        x += w
    if b.lod == 2:
        quad(b, [(0.85, 1.05, z + 0.02), (1.51, 1.05, z + 0.02), (1.51, 1.62, z + 0.02), (0.85, 1.62, z + 0.02)], "boards", tone=0.25, grime=0.7, want=n)
        return
    # iron straps with their nails, hung from pins on the left post
    for y in (0.48, 1.6):
        plank(b, (d0 - 0.07, y, z + 0.018), (d0 + 0.68, y + 0.004, z + 0.018), 0.052, 0.008, up=n, mat="iron", tone=0.55, ch=0.0)
        if b.lod == 0:
            tip = V((d0 + 0.68, y + 0.004, z + 0.022))
            quad(b, [tip + V((0, 0.026, 0)), tip + V((0, -0.026, 0)), tip + V((0.07, 0, 0))], "iron", tone=0.55, want=n)
            pole(b, [(d0 - 0.008, y - 0.055, z + 0.025), (d0 - 0.008, y + 0.055, z + 0.025)], 0.016, 8, "iron", tone=0.4)
            for k in range(5):
                nail(b, (d0 + 0.06 + k * 0.145, y, z + 0.022), n, 0.012, 0.7)
    # wooden latch: a bar in two keepers, with its thong
    y = 1.04
    plank(b, (d1 - 0.36, y - 0.012, z + 0.04), (d1 + 0.1, y + 0.008, z + 0.04), 0.055, 0.03, up=n, mat="plank", tone=0.45, ch=0.008)
    for x in (d1 - 0.27, d1 + 0.065):
        plank(b, (x, y - 0.065, z + 0.066 if x > d1 else z + 0.064), (x, y + 0.065, z + 0.066 if x > d1 else z + 0.064), 0.045, 0.024, up=n, mat="beam", tone=0.4)
        plank(b, (x, y + 0.045, z + 0.03), (x, y + 0.065, z + 0.03), 0.045, 0.05, up=n, mat="beam", tone=0.4)
    if b.lod == 0:
        rope(b, [(d1 - 0.18, y - 0.01, z + 0.062), (d1 - 0.16, y - 0.1, z + 0.035), (d1 - 0.19, y - 0.16, z + 0.028), (d1 - 0.21, y - 0.1, z + 0.026)], 0.006, 0.25)
        plank(b, (d0 + 0.07, 0.72, z + 0.022), (d0 + 0.52, 0.75, z + 0.022), 0.15, 0.014, up=n, mat="plank", tone=0.3, ch=0.004, jag=0.02)  # a patch
        for x_, y_ in ((d0 + 0.1, 0.77), (d0 + 0.1, 0.68), (d0 + 0.48, 0.8), (d0 + 0.49, 0.71)):
            nail(b, (x_, y_, z + 0.03), n)
    # threshold stone and a worn board before it
    stone(b, (-0.45, 0.06, z + 0.13), 1.15, 0.2, 0.34, tone=0.5, moss=0.15, key="sill")
    plank(b, (-1.05, 0.015, z + 0.55), (0.2, 0.02, z + 0.5), 0.34, 0.07, mat="boards", tone=0.45, segs=3, wob=0.008, jag=0.03, grime=0.7)

    # the window: a closed shutter of three boards, ledged, on leather hinges
    w0, w1, wy0, wy1 = 0.85, 1.51, 1.05, 1.62
    for x in (w0 - 0.04, w1 + 0.04):
        plank(b, (x, wy0 - 0.02, z + 0.02), (x, wy1 + 0.02, z + 0.02), 0.08, 0.075, up=n, mat="beam", tone=0.45)
    plank(b, (w0 - 0.13, wy0 - 0.055, z + 0.045), (w1 + 0.13, wy0 - 0.062, z + 0.045), 0.07, 0.12, up=n, mat="beam", tone=0.5, jag=0.012)
    plank(b, (w0 - 0.12, wy1 + 0.05, z + 0.03), (w1 + 0.12, wy1 + 0.055, z + 0.03), 0.085, 0.09, up=n, mat="beam", tone=0.4, jag=0.012)
    for i in range(3):
        x = w0 + (w1 - w0) * (i + 0.5) / 3
        plank(b, (x, wy0 - 0.02, z + 0.004), (x, wy1 + 0.015, z + 0.004), (w1 - w0) / 3 - 0.005, 0.028, up=n, mat="boards", tone=0.55 + rnd.uniform(-0.15, 0.1), jag=0.004)
    for y in (wy0 + 0.1, wy1 - 0.1):
        plank(b, (w0 + 0.02, y, z + 0.028), (w1 - 0.04, y + 0.005, z + 0.028), 0.06, 0.02, up=n, mat="boards", tone=0.4)
        if b.lod == 0:
            plank(b, (w0 - 0.06, y, z + 0.064), (w0 + 0.12, y, z + 0.04), 0.04, 0.008, up=n, mat="leather", tone=0.5, ch=0.0)
            for x in (w0 + 0.1, w0 + 0.33, w1 - 0.1):
                nail(b, (x, y, z + 0.04), n)
    if b.lod == 0:
        pole(b, [(w1 - 0.07, 1.33, z + 0.02), (w1 - 0.07, 1.33, z + 0.075)], [0.014, 0.018], 6, "beam", tone=0.3)


def roof(b):
    xl, xr = -HX - 0.36, HX + 0.36
    y_b, z_b = RIDGE - 2.3, -2.3
    front = [EAVE_F, (2.42, 2.40), KINK, (1.2, 3.17), (0.6, 3.79), (0.0, RIDGE)]
    back = [(z_b, y_b), (-1.72, RIDGE - 1.72), (-1.15, RIDGE - 1.15), (-0.58, RIDGE - 0.58), (0.0, RIDGE)]
    sag = 0.13
    if b.lod == 1:
        front = [EAVE_F, KINK, (0.0, RIDGE)]
        back = [back[0], back[2], back[-1]]
    if b.lod == 2:
        ym = RIDGE - sag
        for x0, x1, m0, m1 in ((xl, xr, sag * 0.4, sag * 0.4),):
            y0, y1 = RIDGE - m0, RIDGE - m1
            for (za, ya), (zb, yb) in ((EAVE_F, KINK), (KINK, (0, RIDGE)), ((0, RIDGE), (z_b, y_b))):
                pts = [(x0, ya - (m0 if za == 0 else m0 * 0.5), za), (x1, ya - (m1 if za == 0 else m1 * 0.5), za),
                       (x1, yb - (m1 if zb == 0 else m1 * 0.5), zb), (x0, yb - (m0 if zb == 0 else m0 * 0.5), zb)]
                quad(b, pts, "thatch", tone=0.5, moss=0.15, want=(0, 1, 0))
                quad(b, [V(p) - V((0, 0.3, 0)) for p in pts], "thatch", tone=0.3, grime=0.45, want=(0, -1, 0))
        for x, way in ((xl, -1), (xr, 1)):
            line = [(x, EAVE_F[1], EAVE_F[0]), (x, KINK[1], KINK[0]), (x, RIDGE, 0), (x, y_b, z_b)]
            for p, q in zip(line, line[1:]):
                quad(b, [p, q, V(q) - V((0, 0.3, 0)), V(p) - V((0, 0.3, 0))], "thatch", tone=0.4, want=(way, 0, 0))
        quad(b, [(xl, EAVE_F[1], EAVE_F[0]), (xr, EAVE_F[1], EAVE_F[0]), (xr, EAVE_F[1] - 0.3, EAVE_F[0]), (xl, EAVE_F[1] - 0.3, EAVE_F[0])],
             "thatch", tone=0.4, want=(0, 0, 1))
        quad(b, [(xl, y_b, z_b), (xr, y_b, z_b), (xr, y_b - 0.3, z_b), (xl, y_b - 0.3, z_b)], "thatch", tone=0.4, want=(0, 0, -1))
        return
    for sgn, line in ((1, front), (-1, back)):
        rows = [((xl if sgn > 0 else xr, y, z), (xr if sgn > 0 else xl, y, z)) for z, y in line]
        slope(b, rows, "thatch", 0.25, sag, 0.045, -1, (True, True), 0.75 if sgn < 0 else 0.45, 0.5,
              columns={0: 8, 1: 3}[b.lod])
    ridge_cap(b, xl - 0.03, xr + 0.03, RIDGE - 0.02, sag, "thatch", 0.55, 45)


def porch(b):
    """Two crooked posts, the beam on them, the poles that carry the thatch out."""
    pz = 2.74
    for s, x, bend in ((-1, -2.06, 0.055), (1, 2.08, -0.045)):
        pts = [(x, -0.4, pz), (x + bend * 0.3, 0.45, pz + 0.01), (x + bend, 1.1, pz - 0.015), (x + bend * 0.2, 1.55, pz), (x - bend * 0.25, 1.93, pz)]
        if b.lod == 2:
            pts = [pts[0], pts[2], pts[-1]]
        pole(b, pts, [0.085, 0.08, 0.07, 0.072, 0.068][:len(pts)], {0: 9, 1: 5, 2: 3}[b.lod], "beam", tone=0.55,
             grime=lambda p: 0.55 + 0.45 * clamp(p.y / 0.6), caps=(False, True), lumpy=0.12 if b.lod == 0 else 0)
        if b.lod < 2:
            pole(b, [(x + bend * 0.3, 1.5, pz), (x - s * 0.42, 1.9, pz)], [0.04, 0.035], 6 if b.lod == 0 else 4, "beam", tone=0.4)
            stone(b, (x, 0.0, pz), 0.3, 0.11, 0.3, tone=0.45, moss=0.3, key="post%d" % s)
    beam = [(-2.38, 1.97, pz), (-1.2, 1.935, pz + 0.01), (0.0, 1.905, pz), (1.2, 1.93, pz - 0.008), (2.38, 1.975, pz)]
    if b.lod:
        beam = [beam[0], beam[2], beam[4]]
    pole(b, beam, 0.066, {0: 8, 1: 5, 2: 3}[b.lod], "beam", tone=0.45, lumpy=0.1 if b.lod == 0 else 0)
    if b.lod < 2:
        for i, x in enumerate((-2.2, -1.32, -0.44, 0.44, 1.32, 2.2)):
            sag = 0.05 * math.sin(math.pi * (x + 2.66) / 5.32)
            pole(b, [(x, 2.245 - sag * 0.6, HZ - 0.02), (x + 0.02 * (i % 2), 1.995 - sag, 2.93)], [0.045, 0.036],
                 6 if b.lod == 0 else 3, "beam", tone=0.4 + 0.05 * (i % 3), grime=0.8)


def eel_trap(b, a, e, r=0.17, key=0):
    """A withy trap: rods bound by hoops, a funnel mouth at the wide end a, tied shut at e."""
    a, e = V(a), V(e)
    axis = (e - a).normalized()
    s = axis.orthogonal().normalized()
    t = axis.cross(s)
    rnd = R("eel", key)
    shape = [(0.0, 1.0), (0.14, 0.92), (0.45, 1.02), (0.75, 0.68), (1.0, 0.1)]
    withies = 14
    if b.lod:
        shape = [shape[0], shape[2], shape[4]]
        withies = 7

    def at(f, k, rr):
        q = TAU * (k + f * 1.6) / withies
        return a.lerp(e, f) + (s * math.cos(q) + t * math.sin(q)) * rr

    if b.lod == 2:
        return
    for k in range(withies):
        pts = [at(f, k, r * w * rnd.uniform(0.96, 1.04)) for f, w in shape]
        pole(b, pts, 0.0065 if b.lod == 0 else 0.014, 3, "straw", tone=0.2 + rnd.uniform(0, 0.25), grime=0.85, caps=(True, False))
    if b.lod:
        return
    for f, w in ((0.0, 1.0), (0.22, 0.95), (0.5, 0.99), (0.77, 0.64)):
        ring = [a.lerp(e, f) + (s * math.cos(TAU * k / 11) + t * math.sin(TAU * k / 11)) * (r * w + 0.008) for k in range(12)]
        pole(b, ring, 0.0095 if f == 0 else 0.0065, 3, "beam", tone=0.4, caps=(False, False))
    for k in range(0, withies, 3):  # the funnel inwards
        pole(b, [at(0.0, k, r), a.lerp(e, 0.3) + (s * math.cos(TAU * (k + 3) / withies) + t * math.sin(TAU * (k + 3) / withies)) * r * 0.28],
             0.0055, 3, "straw", tone=0.2, grime=0.55, caps=(False, False))


def oar(b, a, e, roll=(0, 0, 1), tone=0.55):
    """An oar from the grip a to the blade's tip e; `roll` is the way the blade faces."""
    a, e = V(a), V(e)
    d = (e - a).normalized()
    length = (e - a).length
    at = lambda s: a + d * s
    if b.lod == 2:
        plank(b, a, e, 0.06, 0.03, up=roll, mat="boards", tone=tone)
        return
    sides = 8 if b.lod == 0 else 4
    pole(b, [at(0), at(0.2), at(0.23), at(length - 0.62), at(length - 0.52)], [0.018, 0.019, 0.027, 0.024, 0.02], sides,
         "beam", tone=tone, caps=(True, False))
    n = V(roll)
    n = (n - d * n.dot(d)).normalized()
    s = d.cross(n)
    line = [(length - 0.62, 0.024, 0.024), (length - 0.45, 0.05, 0.016), (length - 0.18, 0.07, 0.011), (length - 0.03, 0.068, 0.008), (length, 0.05, 0.007)]
    for (l0, w0, t0), (l1, w1, t1) in zip(line, line[1:]):
        c0, c1 = at(l0), at(l1)
        ring0 = [c0 + s * w0, c0 + n * t0, c0 - s * w0, c0 - n * t0]
        ring1 = [c1 + s * w1, c1 + n * t1, c1 - s * w1, c1 - n * t1]
        for i in range(4):
            j = (i + 1) % 4
            q = [ring0[i], ring0[j], ring1[j], ring1[i]]
            quad(b, q, "boards", tone=tone, want=(ring0[i] + ring0[j]) / 2 - c0)
    c = at(length)
    quad(b, [c + s * 0.05, c + n * 0.007, c - s * 0.05, c - n * 0.007], "boards", tone=tone - 0.2, want=d)


def gaff(b, a, e):
    a, e = V(a), V(e)
    d = (e - a).normalized()
    mid = a.lerp(e, 0.5) + V((0.012, 0, 0.01))
    pole(b, [a, mid, e], [0.022, 0.02, 0.017], {0: 7, 1: 4, 2: 3}[b.lod], "beam", tone=0.6, caps=(True, True))
    if b.lod == 2:
        return
    hook = [e - d * 0.14 + V((0.018, 0, 0.004)), e + d * 0.02 + V((0.012, 0, 0.004)), e + d * 0.14, e + d * 0.19 + V((0.055, 0, 0)),
            e + d * 0.14 + V((0.11, 0, 0)), e + d * 0.05 + V((0.105, 0, 0))]
    pole(b, hook, [0.008, 0.009, 0.009, 0.008, 0.006, 0.0008], 5 if b.lod == 0 else 3, "iron", tone=0.6)
    if b.lod == 0:
        for k in range(3):
            c = e - d * (0.12 - k * 0.035)
            pole(b, [c - d * 0.008, c + d * 0.008], 0.026, 8, "iron", tone=0.4)


def cork(b, c, r=0.038, h=0.05, axis=(1, 0, 0), tone=0.6):
    c, a = V(c), V(axis).normalized()
    pole(b, [c - a * h / 2, c - a * h * 0.3, c + a * h * 0.3, c + a * h / 2], [r * 0.6, r, r * 0.95, r * 0.55],
         5 if b.lod == 0 else 4, "leather", tone=tone, end_mat="leather")


def gear(b):
    """What lies about under the porch."""
    z = HZ
    n = V((0, 0, 1))
    # a coiled rope on a peg
    px, py = -1.42, 1.52
    pole(b, [(px, py, z - 0.01), (px, py + 0.012, z + 0.11)], [0.022, 0.018], 7, "beam", tone=0.35)
    if b.lod < 2:
        coil(b, (px, py - 0.17, z + 0.038), n, 0.17, 4, 0.0135, 0.32, key="peg", seg=11)
        rope(b, [(px + 0.02, py - 0.02, z + 0.085), (px + 0.1, py - 0.3, z + 0.075), (px + 0.09, py - 0.55, z + 0.045), (px + 0.12, py - 0.68, z + 0.04)], 0.012, 0.34)
    # floats on a line between two pegs, over the window
    a, e = V((0.55, 1.83, z + 0.055)), V((1.95, 1.85, z + 0.055))
    if b.lod < 2:
        for p in (a, e):
            pole(b, [p - V((0, 0, 0.06)), p + V((0, 0.006, 0.02))], 0.016, 6, "beam", tone=0.35)
        line = [a.lerp(e, i / 12) - V((0, 0.11 * math.sin(math.pi * i / 12), 0)) for i in range(13)]
        rope(b, line + [e + V((0.02, -0.28, 0.0))], 0.006, 0.28)
        for i in range(1, 12, 1 if b.lod == 0 else 2):
            p = line[i]
            cork(b, p, 0.034 + 0.008 * (i % 3 == 0), 0.05, line[i + 1] - line[i - 1], 0.55 + 0.15 * (i % 2))
        cork(b, e + V((0.02, -0.29, 0.0)), 0.04, 0.055, (0, 1, 0))
    # an oar and the gaff leaning by the door
    oar(b, (-1.93, 0.02, z + 0.46), (-1.76, 2.06, z + 0.06), roll=(0.15, 0, 1), tone=0.55)
    gaff(b, (-2.16, 0.0, z + 0.5), (-2.1, 2.06, z + 0.07))
    bits.bench(b, 1.17, z + 0.3, 1.45)
    if b.lod == 2:
        return
    # on the bench: a float or two, a netting needle and a knife; under it the bucket
    for i, (x, zz, ax) in enumerate(((0.66, 0.27, (1, 0, 0.3)), (0.74, 0.34, (0.2, 0, 1)), (0.6, 0.36, (1, 0, -0.6)))):
        cork(b, (x, 0.503, z + zz), 0.033, 0.05, ax, 0.5 + 0.1 * i)
    if b.lod == 0:
        plank(b, (1.45, 0.478, z + 0.24), (1.62, 0.478, z + 0.3), 0.028, 0.009, mat="plank", tone=0.7, ch=0.0)
        plank(b, (1.5, 0.482, z + 0.36), (1.61, 0.482, z + 0.355), 0.024, 0.016, mat="beam", tone=0.35)
        plank(b, (1.61, 0.481, z + 0.355), (1.74, 0.481, z + 0.35), 0.022, 0.004, mat="iron", tone=0.8, ch=0.0)
        coil(b, (1.12, 0.487, z + 0.3), (0, 1, 0), 0.09, 3, 0.008, 0.38, key="bench", seg=10)
    bucket(b, 0.72, 0.0, z + 0.36, 0.14, 0.25)
    # eel traps: one stood against the wall, one lying by the corner
    eel_trap(b, (2.13, 0.04, z + 0.43), (2.04, 1.17, z + 0.12), 0.17, key=1)
    eel_trap(b, (2.61, 0.17, z - 0.05), (2.68, 0.13, z - 1.15), 0.165, key=2)


def side_things(b):
    """Behind the hut and on the left: split firewood between two stakes and a tub."""
    if b.lod == 2:
        quad(b, [(-HX - 0.35, 0.0, 0.9), (-HX - 0.35, 0.0, -0.8), (-HX - 0.35, 0.75, -0.8), (-HX - 0.35, 0.75, 0.9)], "beam", tone=0.4, want=(-1, 0, 0))
        return
    rnd = R("wood")
    x0 = -HX - 0.025
    y, row = 0.07, 0
    while y < 0.82:
        z = -0.78 + (row % 2) * 0.07
        while z < 0.85 - row * 0.02:
            r = rnd.uniform(0.075, 0.105)
            L = rnd.uniform(0.36, 0.46)
            if b.lod == 0:
                pole(b, [(x0, y + rnd.uniform(-0.01, 0.01), z + r), (x0 - L, y + rnd.uniform(-0.01, 0.01), z + r)], r, rnd.choice((5, 6)), "beam",
                     tone=rnd.uniform(0.3, 0.65), end_mat="plank")
            elif rnd.random() < 0.5:
                pole(b, [(x0, y, z + r), (x0 - L, y, z + r)], r * 1.3, 4, "beam", tone=0.45, end_mat="plank", caps=(False, True))
            z += r * 2 + 0.004
        y += 0.162
        row += 1
    for zz in (-0.86, 0.93):
        pole(b, [(x0 - 0.3, -0.3, zz), (x0 - 0.31, 0.98, zz + 0.02)], [0.045, 0.038], 6 if b.lod == 0 else 4, "beam", tone=0.4)
    if b.lod < 2:
        bucket(b, -HX - 0.34, -0.03, -1.35, 0.27, 0.56, key="tub")


def fishing_hut(b):
    b.hewn = True
    footing(b)
    front = lambda x, z: WALL + 0.09
    gable = lambda x, z: under(z) + 0.06
    holes = [(-0.99 + HX, 0.09 + HX, -1.0, 2.07), (0.82 + HX, 1.54 + HX, 1.02, 1.66)]
    wall_boards(b, (-HX, HZ), (HX, HZ), "front", front, holes, tone=0.66)
    wall_boards(b, (HX, HZ), (HX, -HZ), "right", gable, tone=0.6)
    wall_boards(b, (HX, -HZ), (-HX, -HZ), "back", front, tone=0.52)
    wall_boards(b, (-HX, -HZ), (-HX, HZ), "left", gable, tone=0.58)
    rnd = R("frame")
    # corner posts, sill and wall plates
    for x in (-HX, HX):
        for z in (-HZ, HZ):
            plank(b, (x, 0.12, z), (x + rnd.uniform(-0.012, 0.012), WALL + 0.03, z + rnd.uniform(-0.012, 0.012)), 0.17, 0.17,
                  up=(0, 0, 1), mat="beam", tone=0.5 + rnd.uniform(-0.1, 0.12), segs=4, wob=0.007, ch=0.022, ends=(False, True),
                  grime=lambda p: 0.5 + 0.5 * clamp((p.y - 0.1) / 0.7))
    for a, e in (((-HX, HZ), (HX, HZ)), ((HX, HZ), (HX, -HZ)), ((HX, -HZ), (-HX, -HZ)), ((-HX, -HZ), (-HX, HZ))):
        d = V((e[0] - a[0], 0, e[1] - a[1])).normalized()
        n = d.cross(UP)
        p, q = V((a[0], 0.17, a[1])) - d * 0.1 + n * 0.0, V((e[0], 0.17, e[1])) + d * 0.1
        if b.lod == 2:
            continue
        plank(b, p, q, 0.13, 0.15, mat="beam", tone=0.38, segs=5, wob=0.008, ch=0.02, jag=0.02, grime=0.75, moss=0.12)
        plank(b, p + UP * (WALL - 0.17), q + UP * (WALL - 0.17), 0.14, 0.12, mat="beam", tone=0.45, segs=4, wob=0.007, ch=0.016, jag=0.02, grime=0.8)
    # the gable ends: a tie across, a post up to the ridge, and boards nailed over where the wind got in
    for s in (-1, 1):
        x = s * (HX + 0.035)
        n = V((s, 0, 0))
        plank(b, (x, WALL + 0.02, -1.8), (x, WALL + 0.015, 1.8), 0.13, 0.07, up=n, mat="beam", tone=0.4, segs=4, wob=0.008)
        plank(b, (x, WALL + 0.05, 0.03), (x, 3.98, 0.0), 0.12, 0.055, up=n, mat="beam", tone=0.45, segs=2, wob=0.008)
    if b.lod < 2:
        # repairs
        for x, y0, x1, y1, z, mat, tn in ((1.62, 0.56, 2.16, 0.6, HZ + 0.03, "plank", 0.5), (1.66, 0.4, 2.12, 0.37, HZ + 0.03, "boards", 0.35)):
            plank(b, (x, y0, z), (x1, y1, z), 0.13, 0.022, up=(0, 0, 1), mat=mat, tone=tn, jag=0.02)
            for p in ((x + 0.04, y0), (x1 - 0.04, y1)):
                nail(b, (p[0], p[1], z + 0.012), (0, 0, 1))
        for za, ya, zc, yc in ((0.5, 1.1, -0.45, 1.16), (0.45, 1.28, -0.3, 1.3), (0.55, 0.92, -0.5, 0.95)):
            plank(b, (HX + 0.032, ya, za), (HX + 0.032, yc, zc), 0.15, 0.022, up=(1, 0, 0), mat="plank", tone=0.42, jag=0.025)
            for p in ((za - 0.05, ya), (zc + 0.05, yc)):
                nail(b, (HX + 0.046, p[1], p[0]), (1, 0, 0))
        plank(b, (1.4, 0.2, -HZ - 0.035), (-0.2, 2.0, -HZ - 0.035), 0.12, 0.028, up=(0, 0, -1), mat="boards", tone=0.4, jag=0.02)
    door_and_window(b)
    b.coarse = 1.35
    roof(b)
    b.coarse = 1.0
    porch(b)
    gear(b)
    side_things(b)
    b.col_box(-HX - 0.04, HX + 0.04, -0.5, WALL + 0.05, -HZ - 0.04, HZ + 0.04)
    b.col_prism(-HX - 0.3, HX + 0.3, WALL, RIDGE - 0.1, -2.2, 2.2)
    for x in (-2.06, 2.08):
        b.col_box(x - 0.09, x + 0.09, -0.4, 1.95, 2.66, 2.83)
    b.col_box(0.45, 1.9, 0.0, 0.47, HZ + 0.14, HZ + 0.46)  # bench
    b.col_box(-HX - 0.55, -HX, 0.0, 0.85, -0.9, 0.97)  # woodpile


# ------------------------------------------------------------------ the jetty

WATER = -0.45
PILES = (-0.22, -2.4, -4.8, -7.2, -9.7, -11.82)


def wet(p):
    """Dry and grey above, dark below the wet line."""
    if p.y < -0.44:
        return 0.3
    if p.y < -0.33:
        return 0.45
    return 0.62 + 0.38 * clamp((p.y + 0.32) / 0.3)


def weed(p):
    return 0.55 if -0.75 < p.y < -0.34 else 0.25 if p.y <= -0.75 else 0.0


def pile(b, x, z, top, r, worn, key):
    rnd = R("pile", key)
    ys = [-3.0, -1.4, -0.75, -0.55, -0.45, -0.33, -0.2, top * 0.5, top - 0.02]
    rs = [1.05, 1.02, 0.98, worn, worn * 0.96, 0.98, 1.0, 0.98, 0.93]
    if b.lod == 1:
        ys, rs = [ys[0], ys[3], ys[5], ys[-1]], [rs[0], rs[3], rs[5], rs[-1]]
    if b.lod == 2:
        ys, rs = [-3.0, top], [1, 1]
    lx, lz = rnd.uniform(-0.012, 0.012), rnd.uniform(-0.012, 0.012)
    pts = [V((x + lx * y + rnd.uniform(-0.006, 0.006), y, z + lz * y + rnd.uniform(-0.006, 0.006))) for y in ys]
    rings = pole(b, pts, [r * s for s in rs], {0: 9, 1: 6, 2: 3}[b.lod], "beam", tone=rnd.uniform(0.45, 0.68), grime=wet, moss=weed,
         caps=(False, b.lod == 2), lumpy=0.16 if b.lod == 0 else 0)
    if b.lod == 2:
        return
    # the head: end grain, weathered to a slanted, domed top
    ring = rings[-1]
    sides = len(ring)
    head = pts[-1]
    a_ = rnd.uniform(0, TAU)
    crown = head + V((math.cos(a_) * r * 0.25, 0.035, math.sin(a_) * r * 0.25))
    for k in range(sides):
        j = (k + 1) % sides
        quad(b, [ring[k], ring[j], crown], "plank", tone=0.3, moss=0.25, grime=[0.8, 0.8, 1.0], want=UP)
    if b.lod:
        return
    for i in range(6):  # weed trailing at the water
        a = rnd.uniform(0, TAU)
        y = rnd.uniform(-0.5, -0.38)
        p = V((x + lx * y + math.cos(a) * r * worn * 1.02, y, z + lz * y + math.sin(a) * r * worn * 1.02))
        s = V((-math.sin(a), 0, math.cos(a))) * rnd.uniform(0.008, 0.018)
        tip = p + V((math.cos(a) * rnd.uniform(0.01, 0.06), -rnd.uniform(0.08, 0.22), math.sin(a) * rnd.uniform(0.01, 0.06)))
        both(b, [p - s, p + s, tip], "thatch", tone=0.15, grime=0.45, moss=0.9)


def jetty(b):
    b.foot = False
    rnd = R("jetty")

    def deck_board(z, w, x0, x1, dy, tilt, tn, mat, key, gmul=1.0, jag=0.035):
        y = -0.028 + dy
        plank(b, (x0, y + tilt, z), (x1, y - tilt, z + rnd.uniform(-0.012, 0.012)), w, 0.05 + rnd.uniform(-0.006, 0.006), mat=mat,
              tone=tn, jag=jag, segs=2, wob=0.006, ch=0.009, grime=(0.82 + rnd.uniform(-0.14, 0.16)) * gmul,
              moss=max(0.0, rnd.uniform(-0.4, 0.2)), key=key)

    if b.lod < 2:
        z, i = -0.02, 0
        gone = snapped = False
        while z > -11.96:
            w = rnd.uniform(0.17, 0.28)
            w = min(w, z + 12.0 - 0.01) if z - w < -12.0 else w
            zc = z - w / 2
            half = 1.3 if zc < -10.0 else 0.75
            x0, x1 = -half + rnd.uniform(-0.035, 0.02), half + rnd.uniform(-0.02, 0.035)
            dy = rnd.uniform(-0.009, 0.004)
            tilt = rnd.uniform(-0.006, 0.006)
            tn = rnd.uniform(0.42, 0.78)
            mat = "boards"
            if rnd.random() < 0.13:
                mat, tn = "plank", rnd.uniform(0.34, 0.48)
            missing = zc < -9.15 and not gone
            split = zc < -10.65 and not snapped
            gone, snapped = gone or missing, snapped or split
            if missing:
                pass
            elif split:
                # snapped: the two halves droop into the break
                m = 0.22
                y = -0.028
                for xa, ya, xb, yb, k in ((x0, y, m - 0.02, y - 0.055, "a"), (m + 0.05, y - 0.03, x1, y, "b")):
                    plank(b, (xa, ya, zc), (xb, yb, zc + rnd.uniform(-0.02, 0.02)), w - 0.016, 0.048, mat=mat, tone=tn, jag=0.06, segs=2,
                          ch=0.006, grime=0.75, key=("split", k))
            else:
                deck_board(zc, w - rnd.uniform(0.008, 0.024), x0, x1, dy, tilt, tn, mat, ("deck", i))
                if b.lod == 0:
                    for s in (-1, 1):
                        for dz in (-w * 0.22, w * 0.22):
                            nail(b, (s * 0.5 + rnd.uniform(-0.02, 0.02), -0.002 + dy, zc + dz), UP, 0.009, rnd.uniform(0.3, 0.6))
            z -= w
            i += 1
    else:
        for x, z0, z1 in ((0.75, 0.0, -10.0), (1.3, -10.0, -12.0)):
            plank(b, (0, -0.03, z0), (0, -0.03, z1), x * 2, 0.06, mat="plank", tone=0.45, grime=0.85)
    # bearers, the cross pieces on the piles and the bracing
    for x, z0, z1 in ((-0.52, 0.02, -11.95), (0.52, 0.02, -11.95), (-1.08, -9.62, -11.95), (1.08, -9.62, -11.95)):
        if b.lod == 2 and abs(x) > 0.9:
            continue
        plank(b, (x, -0.13, z0), (x + rnd.uniform(-0.02, 0.02), -0.13, z1), 0.13, 0.15, mat="beam", tone=0.4, grime=0.6,
              segs=6 if b.lod == 0 else 1, wob=0.012, ch=0.018, moss=0.1)
    for i, z in enumerate(PILES):
        half = 1.39 if z < -9.6 else 0.845
        if b.lod < 2:
            plank(b, (-half - 0.05, -0.255, z), (half + 0.05, -0.265, z), 0.13, 0.1, mat="beam", tone=0.35, grime=0.55, jag=0.02)
        if b.lod == 0 and 0 < i:
            s = 1 if i % 2 else -1
            plank(b, (-s * half, -0.3, z + 0.105), (s * half, -0.95, z + 0.105), 0.1, 0.04, up=(0, 0, 1), mat="boards", tone=0.4, grime=wet, moss=0.3, segs=4)
    # the piles
    tops = [(0.42, 0.24), (0.2, 0.55), (0.7, 0.3), (0.26, 0.22), (0.5, 0.34), (0.3, 0.62)]
    worns = [(0.9, 0.95), (0.62, 0.92), (0.9, 0.7), (0.95, 0.6), (0.72, 0.94), (0.86, 0.66)]
    for i, z in enumerate(PILES):
        half = 1.39 if z < -9.6 else 0.845
        for k, s in enumerate((-1, 1)):
            r = 0.082 + rnd.uniform(-0.008, 0.016)
            pile(b, s * half, z, tops[i][k], r, worns[i][k], (i, k))
            b.col_box(s * half - 0.075, s * half + 0.075, -0.6, tops[i][k], z - 0.075, z + 0.075)
    b.col_box(-0.75, 0.75, -0.12, 0.0, -10.0, 0.0)
    b.col_box(-1.3, 1.3, -0.12, 0.0, -12.0, -10.0)
    if b.lod == 2:
        return
    # ladder into the water at the end
    lz = -12.085
    for x in (-0.22, 0.22):
        plank(b, (x, 0.02, lz + 0.01), (x * 1.04, -1.25, lz - 0.09), 0.065, 0.045, up=(0, 0, 1), mat="beam", tone=0.55, grime=wet, moss=weed, segs=6, ch=0.01)
    for i in range(5):
        y = -0.13 - i * 0.24
        zz = lz + 0.01 - (0.02 - y) / 1.27 * 0.1
        pole(b, [(-0.245, y, zz), (0.245, y + rnd.uniform(-0.008, 0.008), zz)], 0.022, 7 if b.lod == 0 else 4, "beam", tone=0.5, grime=wet(V((0, y, 0))), moss=weed(V((0, y, 0))))
    # an iron ring on a staple in the far right pile, a rope through it
    top = tops[-1][1]
    px, pz = 1.39, PILES[-1]
    c = V((px - 0.105, 0.19, pz))
    n_seg = 14 if b.lod == 0 else 8
    ring = [c + V((-0.012 * math.cos(TAU * i / n_seg), math.cos(TAU * i / n_seg) * 0.065 - 0.04, math.sin(TAU * i / n_seg) * 0.065)) for i in range(n_seg + 1)]
    pole(b, ring, 0.011, 6 if b.lod == 0 else 3, "iron", tone=0.6, caps=(False, False))
    pole(b, [c + V((0.04, 0.035, -0.016)), c + V((-0.012, 0.025, -0.016)), c + V((-0.012, 0.025, 0.016)), c + V((0.04, 0.035, 0.016))],
         0.008, 4, "iron", tone=0.4)
    low = c + V((-0.016, -0.1, 0))
    rope(b, [low + V((0, 0.02, -0.02)), low + V((-0.015, -0.005, 0)), low + V((0, 0.02, 0.022)), low + V((-0.03, -0.14, 0.03)), V((1.2, 0.012, pz + 0.12)),
             V((0.98, 0.015, pz + 0.2)), V((0.86, 0.014, pz + 0.05))], 0.016, 0.38)
    coil(b, (0.78, 0.016, pz + 0.04), (0, 1, 0), 0.17, 4, 0.016, 0.38, key="jetty")
    rope(b, [(0.8, 0.02, pz - 0.12), (0.7, 0.02, -11.99), (0.68, -0.08, -12.05), (0.66, -0.55, -12.1), (0.63, -0.8, -12.14)], 0.016, 0.28)
    if b.lod == 0:
        # a forgotten bit of life: a bucket, a few corks, a splinter of the broken board
        bucket(b, -0.95, -0.022, -10.35, 0.15, 0.28, key="jet")
        for i, (x, z) in enumerate(((-0.72, -10.52), (-0.66, -10.44))):
            cork(b, (x, 0.033, z), 0.034, 0.05, (1, 0, i), 0.6)


# ------------------------------------------------------------------ the boats

BOW, STERN = 1.9, -1.9
STRAKES = 6


def b_s(z):
    return clamp((z - STERN) / (BOW - STERN))


def half_beam(z):
    s = b_s(z)
    if s < 0.46:
        return 0.34 + 0.34 * math.sin(s / 0.46 * math.pi / 2)
    f = (s - 0.46) / 0.54
    return 0.025 + 0.655 * max(0.0, 1 - f ** 2.1) ** 0.8


def sheer(z):
    s = b_s(z)
    return 0.30 + 0.13 * clamp((0.45 - s) / 0.45) ** 2 + 0.22 * clamp((s - 0.45) / 0.55) ** 2.2


def keel(z):
    s = b_s(z)
    return -0.18 + 0.12 * clamp((0.35 - s) / 0.35) ** 2 + 0.25 * clamp((s - 0.6) / 0.4) ** 3


def section(z, t):
    """A point of the hull's skin at station z, t from the keel (0) to the gunwale (1), starboard (+x)."""
    t = max(t, 0.0)
    v = 1 - clamp((b_s(z) - 0.72) / 0.28)  # the bow is V shaped, the middle round
    ex = 0.56 + 0.3 * (1 - v)
    x = half_beam(z) * t ** ex
    y = keel(z) + (sheer(z) - keel(z)) * t ** (2.2 - 0.6 * (1 - v))
    return V((x, y, z))


def outward(z, t, side):
    """The outward normal of the skin (in the section's plane)."""
    a, c = section(z, max(t - 0.02, 0.001)), section(z, min(t + 0.02, 1.02))
    d = c - a
    n = V((d.y * side, -abs(d.x), 0))
    return n.normalized() if n.length > 1e-6 else V((side, 0, 0))


def skin_pt(z, t, side, off):
    p = section(z, t)
    p.x *= side
    return p + outward(z, t, side) * off


def t_at(z, y):
    """How far up the side the height y is."""
    lo, hi = 0.0, 1.0
    for _ in range(24):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if section(z, mid).y < y else (lo, mid)
    return lo


def inside_x(z, y):
    return max(0.0, section(z, t_at(z, y)).x - 0.02)


def stations(b):
    n = {0: 17, 1: 10, 2: 5}[b.lod]
    out = []
    for i in range(n + 1):
        f = i / n
        f = f - 0.04 * math.sin(TAU * f)  # closer at the ends, where it curves
        out.append(STERN + (BOW - STERN) * f)
    return out


def hull(b, key, hole=None, moss=0.0, tar=1.0, inner_grime=1.0):
    """Clinker planking, the frame and the thwarts. hole: (side, strake, z0, z1) a plank stove in."""
    rnd = R("hull", key)
    zs = stations(b)
    if hole:
        zs = sorted(set(zs) | {hole[2], hole[3]})
    groups = {0: [(k, k + 1) for k in range(STRAKES)], 1: [(0, 2), (2, 4), (4, 6)], 2: [(0, 3), (3, 6)]}[b.lod]
    thick = 0.018
    for side in (1, -1):
        for k0, k1 in groups:
            k = k0
            t0, t1 = k0 / STRAKES, k1 / STRAKES
            tn = (0.54 if key == "old" else 0.46) + rnd.uniform(-0.14, 0.18)
            lap = 0.02 if k0 else 0.0
            v0, col = rnd.random(), rnd.randrange(9) / 9 + 0.012
            high = k1 == STRAKES
            for z0, z1 in zip(zs, zs[1:]):
                if hole and b.lod < 2 and side == hole[0] and k0 <= hole[1] < k1 and hole[2] - 1e-3 <= z0 and z1 <= hole[3] + 1e-3:
                    continue
                if b.lod == 2:
                    at = ((z0, t0), (z1, t0), (z1, t1), (z0, t1))
                    n = outward((z0 + z1) / 2, (t0 + t1) / 2, side)
                    uv = [(col + (0.085 if t == t1 else 0.0), z / 2.0 + v0) for z, t in at]
                    quad(b, [skin_pt(z, t, side, 0.008) for z, t in at], "boards", uv=uv, tone=tn, want=n)
                    quad(b, [skin_pt(z, t, side, -0.012) for z, t in at], "boards", uv=uv, tone=tn - 0.1, grime=0.7 * inner_grime, want=-n)
                    continue
                lo = lambda z, off: skin_pt(z, t0 - lap, side, off)
                hi = lambda z, off: skin_pt(z, t1, side, off)
                mid = lambda z, off: skin_pt(z, (t0 + t1) / 2, side, off)
                n = outward((z0 + z1) / 2, (t0 + t1) / 2, side)
                uv = lambda z, f: (col + 0.085 * f, z / 2.0 + v0)
                # its lower edge stands out over the plank below
                o_lo, o_mid, o_hi = (0.019 if k0 else 0.004), 0.009, 0.0
                rows_o = [(lo, o_lo, 0.0), (mid, o_mid, 0.5), (hi, o_hi, 1.0)]
                one = k0 == 0 or k1 == STRAKES  # the flat ones need no middle row
                rows_i = [(lo, o_lo - thick, 0.0), (mid, o_mid - thick, 0.5), (hi, o_hi - thick, 1.0)]
                if b.lod == 1:
                    rows_o, rows_i = rows_o[::2], rows_i[::2]
                elif not one or k0:
                    rows_i = rows_i[::2]

                def weather(p, f, g):
                    g *= 0.9 + 0.2 * noise.noise(p * 3.1)
                    return clamp(g, 0.2, 1.0)

                for rows, way, g_rows, tone_ in ((rows_o, n, (0.95, 1.0, 0.82), tn), (rows_i, -n, (0.62, 0.9, 1.0), tn + 0.02)):
                    for (f0, off0, a), (f1, off1, c) in zip(rows, rows[1:]):
                        q = [f0(z0, off0), f0(z1, off0), f1(z1, off1), f1(z0, off1)]
                        outside = way.dot(n) > 0
                        gr = []
                        for p, fr in zip(q, (a, a, c, c)):
                            g = g_rows[round(fr * 2)]
                            if outside:
                                g *= tar * (0.5 if p.y < 0.03 else 1.0) if tar else 1.0  # tarred below the water line
                            else:
                                g *= inner_grime * (0.6 if p.y < 0.07 else 1.0)
                            gr.append(weather(p, fr, g))
                        green = 0.0
                        if outside and moss:  # in patches, thickest where the rain lies
                            green = [clamp(moss * (noise.noise((b.m @ p) * 2.3) * 2.2 + noise.noise((b.m @ p) * 7.0) - 0.05)) for p in q]
                        quad(b, q, "boards", uv=[uv(z0, a), uv(z1, a), uv(z1, c), uv(z0, c)], tone=tone_, grime=gr,
                             moss=green, want=way)
                # the two edges of the plank
                for edge, a_off, tt, up in ((lo, o_lo, t0 - lap, -1), (hi, o_hi, t1, 1)):
                    if k0 == 0 and up < 0:
                        continue  # the two sides meet at the keel
                    q = [edge(z0, a_off), edge(z1, a_off), edge(z1, a_off - thick), edge(z0, a_off - thick)]
                    tangent = (section(z0, min(tt + 0.03, 1.03)) - section(z0, max(tt - 0.03, 0)))
                    tangent = V((tangent.x * side, tangent.y, 0)).normalized() * up
                    quad(b, q, "boards", uv=[uv(z0, 0), uv(z1, 0), uv(z1, 0.15), uv(z0, 0.15)], tone=tn + (0.12 if high and up > 0 else -0.08),
                         grime=0.9 if up > 0 else 0.55, want=tangent)
                if b.lod == 0 and k0 and (zs.index(z0) if z0 in zs else 0) % 1 == 0:  # clench nails along the lap
                    z = (z0 + z1) / 2
                    nn = outward(z, t0, side)
                    if abs(section(z, t0).x) > 0.05:
                        nail(b, skin_pt(z, t0 + 0.012, side, 0.0156), nn, 0.009, 0.45)
                        if section(z, t0).y > 0.05:
                            nail(b, skin_pt(z, t0 + 0.012, side, -0.0008), -nn, 0.009, 0.55)
    if b.lod < 2:
        for side in (1, -1):
            for k in range(STRAKES):
                t0, t1 = k / STRAKES - (0.02 if k else 0.0), (k + 1) / STRAKES
                o_lo = 0.019 if k else 0.004
                ends = [(zs[-1], 1)]
                if hole and side == hole[0] and k == hole[1]:
                    ends += [(hole[2], 1), (hole[3], -1)]
                for z, way in ends:
                    q = [skin_pt(z, t0, side, o_lo), skin_pt(z, t1, side, 0.0), skin_pt(z, t1, side, -0.018), skin_pt(z, t0, side, o_lo - 0.018)]
                    quad(b, q, "boards", tone=0.3, grime=0.7, want=(0, 0, way))
    if hole:  # splintered ends, and the piece hanging in
        side, k, ha, hb = hole
        t0, t1 = k / STRAKES, (k + 1) / STRAKES
        for z, way in ((ha, 1), (hb, -1)):
            for i in range(4 if b.lod == 0 else 2):
                m = 4 if b.lod == 0 else 2
                ta, tc = t0 + (t1 - t0) * i / m, t0 + (t1 - t0) * (i + 1) / m
                tip = skin_pt(z + way * rnd.uniform(0.03, 0.17), (ta + tc) / 2 + rnd.uniform(-0.03, 0.03), side, rnd.uniform(-0.02, 0.012))
                both(b, [skin_pt(z, ta, side, 0.002), skin_pt(z, tc, side, 0.002), tip], "plank", tone=0.36, gap=0.001)
        mid = (ha + hb) / 2
        p = skin_pt(ha + 0.02, (t0 + t1) / 2, side, -0.02)
        e = skin_pt(mid + 0.05, t0 + 0.05, side, -0.13)
        plank(b, p, e, 0.1, 0.018, up=outward(mid, (t0 + t1) / 2, side), mat="boards", tone=0.35, jag=0.05, segs=2)

    def bar_along(zlist, t, side, off, w, h, mat, tone, moss_=0.0, grime=1.0):
        sweep(b, [skin_pt(z, t, side, off) for z in zlist], w, h, UP, mat=mat, tone=tone, moss=moss_, grime=grime)

    # gunwales: a rail inside the top plank and a rubbing strake outside
    for side in (1, -1):
        zz = zs if b.lod < 2 else [zs[0], zs[2], zs[-1]]
        zz = [min(z, BOW - 0.04) for z in zz]
        if b.lod < 2:
            bar_along(zz, 0.985, side, -0.036, 0.045, 0.045, "beam", 0.55)
            bar_along(zz if b.lod else zz[::2] + ([zz[-1]] if len(zz) % 2 == 0 else []), 0.975, side, 0.016, 0.026, 0.04, "beam", 0.4, moss * 0.3)
    # keel, stem and sternpost
    line = [V((0, keel(z) - 0.022, z)) for z in zs]
    if b.lod < 2:
        sweep(b, line, 0.055, 0.06, UP, tone=0.35, moss=moss, grime=0.75)
    zb = BOW
    stem = [V((0, keel(zb - 0.14) - 0.02, zb - 0.14)), V((0, keel(zb) + 0.0, zb - 0.015)), V((0, 0.24, zb + 0.012)), V((0, sheer(zb) + 0.05, zb + 0.018))]
    if b.lod == 2:
        stem = [] if key == "old" else [stem[0], stem[1], stem[3]]
    if stem:
        sweep(b, stem, 0.072, 0.07, V((0, 0, 1)), tone=0.5, grime=0.85)
    # the transom: two boards, both faces
    ys = [keel(STERN) - 0.01, (keel(STERN) + sheer(STERN)) / 2 + 0.01, sheer(STERN) + 0.02]
    for j, (ya, yb) in enumerate(zip(ys, ys[1:])):
        wa = [section(STERN, t_at(STERN, y)).x + 0.008 for y in (ya, (ya + yb) / 2, yb)]
        outline = [(-wa[0], ya), (wa[0], ya), (wa[1], (ya + yb) / 2), (wa[2], yb), (-wa[2], yb), (-wa[1], (ya + yb) / 2)]
        for z, way in ((STERN - 0.012, -1), (STERN + 0.022, 1)):
            quad(b, [(x, y, z) for x, y in outline], "boards", uv=[(y * 0.5 + 0.02, x * 0.5 + j) for x, y in outline],
                 tone=0.45 + j * 0.08, grime=0.8 if way < 0 else 0.8 * inner_grime, want=(0, 0, way))
        if b.lod < 2:
            for i in range(len(outline)):
                (x0, y0), (x1, y1) = outline[i], outline[(i + 1) % len(outline)]
                if (i == 0 and j) or (i == 3 and not j):
                    continue  # where the two boards meet
                out = V(((x0 + x1) / 2, (y0 + y1) / 2 - (ya + yb) / 2, 0))
                quad(b, [(x0, y0, STERN - 0.012), (x1, y1, STERN - 0.012), (x1, y1, STERN + 0.022), (x0, y0, STERN + 0.022)],
                     "boards", tone=0.4, want=out)
    if b.lod == 2:
        for z in (-0.6, 0.55):
            w = inside_x(z, 0.2)
            plank(b, (-w, 0.2, z), (w, 0.2, z), 0.2, 0.03, mat="boards", tone=0.55)
        return
    # ribs, following the planks
    for i, z in enumerate((-1.5, -1.05, -0.6, -0.15, 0.3, 0.75, 1.2, 1.55)):
        if b.lod == 1 and i % 2:
            continue
        ts = [1.0, 0.82, 0.62, 0.43, 0.26, 0.11] if b.lod == 0 else [1.0, 0.6, 0.2]
        line = [skin_pt(z, t * 0.985, 1, -0.033) for t in ts] + [V((0, keel(z) + 0.03, z))] + [skin_pt(z, t * 0.985, -1, -0.033) for t in ts[::-1]]
        ups = []
        for j, p in enumerate(line):
            across = (line[min(j + 1, len(line) - 1)] - line[max(j - 1, 0)]).normalized()
            ups.append(V((-across.y, across.x, 0)))
        sweep(b, line, 0.048, 0.032, ups, tone=0.5 + 0.04 * (i % 3), grime=lambda pt_: inner_grime * (0.55 if pt_.y < 0.06 else 0.9))
    # thwarts on their risers, and a seat in the stern
    for z, wd, y in ((-0.62, 0.21, 0.2), (0.52, 0.2, 0.205), (-1.62, 0.32, 0.23)):
        wa, wb = inside_x(z - wd / 2, y), inside_x(z + wd / 2, y)
        for s in (-1, 1):
            if b.lod == 0:
                pts = [skin_pt(z + dz, t_at(z + dz, y - 0.035), s, -0.035) for dz in (-wd * 0.8, 0, wd * 0.8)]
                for p, q in zip(pts, pts[1:]):
                    plank(b, p, q, 0.03, 0.03, mat="beam", tone=0.4, grime=0.75 * inner_grime)
        outline = [(-wa, z - wd / 2), (wa, z - wd / 2), (wb, z + wd / 2), (-wb, z + wd / 2)]
        uv = [(z_ / 1.6, x / 1.6 + 0.31 + z) for x, z_ in outline]
        uv = [(x / 1.6 + z, z_ / 1.6 * 0.9 + 0.135) for x, z_ in outline]
        quad(b, [(x, y + 0.02, z_) for x, z_ in outline], "plank", uv=uv, tone=0.62, grime=inner_grime, want=UP)
        quad(b, [(x, y - 0.015, z_) for x, z_ in outline], "plank", uv=uv, tone=0.4, grime=0.6 * inner_grime, want=(0, -1, 0))
        for i in range(4):
            (x0, z0), (x1, z1) = outline[i], outline[(i + 1) % 4]
            out = V(((x0 + x1) / 2, 0, (z0 + z1) / 2 - z))
            quad(b, [(x0, y - 0.015, z0), (x1, y - 0.015, z1), (x1, y + 0.02, z1), (x0, y + 0.02, z0)], "plank", tone=0.5,
                 grime=inner_grime, want=out)
        if b.lod == 0:
            for s in (-1, 1):
                nail(b, (s * (wa - 0.04), y + 0.02, z - wd * 0.22), UP, 0.009, 0.5)
                nail(b, (s * (wb - 0.04), y + 0.02, z + wd * 0.22), UP, 0.009, 0.5)
    # thole pins
    if b.lod == 0:
        for side in (1, -1):
            for z in (-0.32, -0.22):
                p = skin_pt(z, 0.98, side, -0.036)
                pole(b, [p, p + V((0, 0.105, 0))], [0.016, 0.012], 6, "beam", tone=0.6)
            bar_along([-0.4, -0.14], 1.0, side, -0.028, 0.06, 0.04, "plank", 0.45)


def rowing_boat(b):
    b.foot = False
    hull(b, "afloat")
    rnd = R("boat")
    # the water in the bottom lies just above the lake's level, so the lake never shows inside
    wy = 0.014
    zs = [z for z in stations(b) if keel(z) < wy - 0.012]
    zs = [STERN + 0.025] + zs[1:]
    for z0, z1 in zip(zs, zs[1:]):
        a, c = inside_x(z0, wy) + 0.012, inside_x(z1, wy) + 0.012
        quad(b, [(-a, wy, z0), (a, wy, z0), (c, wy, z1), (-c, wy, z1)], "iron", tone=0.16,
             grime=[0.55 + 0.35 * max(0, noise.noise(V((x * 4, z * 3, 0)))) for x, z in ((-a, z0), (a, z0), (c, z1), (-c, z1))], want=UP)
    # close the ends of the water sheet
    z1 = zs[-1]
    c = inside_x(z1, wy) + 0.012
    tip = next(z for z in [z1 + i * 0.02 for i in range(60)] if inside_x(z, wy) <= 0.001 or z >= BOW - 0.05)
    quad(b, [(-c, wy, z1), (c, wy, z1), (0, wy, tip)], "iron", tone=0.16, grime=0.6, want=UP)
    if b.lod == 2:
        return
    # bottom boards to stand on
    for i, x in enumerate((-0.24, -0.095, 0.05, 0.215)):
        za, zc = -1.45 + rnd.uniform(-0.08, 0.08), 1.0 + rnd.uniform(-0.12, 0.08)
        xa = x * 0.72
        sweep(b, [(xa, 0.038, za), (x, 0.036, -0.4), (x * 0.55, 0.04, zc)], 0.115, 0.022, UP, mat="boards",
              tone=0.42 + rnd.uniform(-0.08, 0.14), grime=0.7)
    for z in (-1.05, 0.1, 0.8):
        w = 0.33 if z < 0.5 else 0.22
        plank(b, (-w, 0.054, z), (w, 0.054, z + 0.01), 0.055, 0.016, mat="beam", tone=0.45, grime=0.75)
    # the oars, lying along the thwarts, blades aft
    for s, x0, x1 in ((-1, -0.2, -0.27), (1, 0.24, 0.3)):
        oar(b, (x0 * 0.85, 0.248, 1.05 + s * 0.06), (x1, 0.243, -1.35 + s * 0.08), roll=(s * 0.1, 1, 0), tone=0.62)
    # rope: from the stem, down into a coil in the bow
    coil(b, (0.02, 0.052, 1.16), (0.05, 1, 0.03), 0.12, 3, 0.011, 0.34, key="bow", seg=11)
    rope(b, [(0.0, sheer(BOW) + 0.045, BOW + 0.04), (0.04, sheer(BOW) + 0.085, BOW - 0.005), (0.04, sheer(BOW) - 0.0, BOW - 0.1),
             (0.02, 0.24, 1.55), (0.07, 0.09, 1.36), (0.12, 0.062, 1.2)], 0.013, 0.34)
    top_ = sheer(BOW)
    rope(b, [(0.0, top_ + 0.045, BOW + 0.03), (-0.05, top_ + 0.03, BOW + 0.055), (-0.09, 0.33, BOW + 0.06), (-0.15, 0.17, BOW + 0.09),
             (-0.2, 0.05, BOW + 0.14), (-0.22, -0.02, BOW + 0.22)], 0.01, 0.16)
    if b.lod == 0:
        # dirt, straw and a few scales and leaves
        for i in range(60):
            x, z = rnd.uniform(-0.3, 0.3), rnd.uniform(-1.4, 0.95)
            y = 0.0495 if any(abs(x - q) < 0.05 for q in (-0.22, -0.09, 0.05, 0.19)) else 0.017
            a = rnd.uniform(0, TAU)
            l, w = rnd.uniform(0.012, 0.05), rnd.uniform(0.002, 0.012)
            d, e = V((math.cos(a) * l, 0, math.sin(a) * l)), V((-math.sin(a) * w, 0, math.cos(a) * w))
            p = V((x, y, z))
            quad(b, [p - d, p - e, p + d, p + e], rnd.choice(("straw", "thatch", "leather")), tone=rnd.uniform(0.1, 0.45), grime=0.7, want=UP)
        bucket(b, -0.17, 0.05, -1.22, 0.095, 0.16, key="bail")
    # collision: a floor, the two sides and the stern
    b.col_box(-0.3, 0.3, -0.15, 0.05, -1.7, 1.2)
    for side in (1, -1):
        cuts = (STERN, -0.8, 0.35, 1.2, BOW - 0.05)
        for z0, z1 in zip(cuts, cuts[1:]):
            lo = [(side * (half_beam(z) * 0.7), -0.12, z) for z in (z0, z1)]
            lo += [(side * max(half_beam(z) * 0.7 - 0.05, 0.0), -0.12, z) for z in (z1, z0)]
            hi = [(side * (half_beam(z) + 0.01), sheer(z), z) for z in (z0, z1)]
            hi += [(side * max(half_beam(z) - 0.05, 0.0), sheer(z), z) for z in (z1, z0)]
            col_solid(b, lo, hi)
    b.col_box(-0.34, 0.34, -0.05, sheer(STERN), STERN - 0.02, STERN + 0.04)


def boat_upturned(b):
    b.foot = False
    top = 0.385  # of the trestles
    lift = top + sheer(1.0) + 0.004
    old = b.m
    b.m = old @ Matrix.Translation((0, lift, 0)) @ Matrix.Rotation(math.pi, 4, "Z")
    hole = (1, 3, -0.3, 0.33)
    hull(b, "old", hole=hole, moss=0.45, tar=0.85, inner_grime=0.55)
    if b.lod < 2:
        # tar smeared along the seams and over old splits, and a nailed lath
        rnd = R("tar")

        def smear(side, za, zc, k, up):
            n_ = max(2, round((zc - za) / (0.075 if b.lod == 0 else 0.35)))
            t = k / STRAKES
            line = []
            for i in range(n_ + 1):
                z = za + (zc - za) * i / n_
                end = math.sin(math.pi * (0.04 + 0.92 * i / n_)) ** 0.5
                th = t + 0.006 + up * end * rnd.uniform(0.75, 1.15)
                lo = skin_pt(z, t + 0.006, side, 0.0182)
                hi = skin_pt(z, th, side, 0.0196 - clamp((th - t) * STRAKES) * 0.016)
                line.append((lo, hi))
            tn = rnd.uniform(0.0, 0.2)
            for (p, q), (u, w) in zip(line, line[1:]):
                quad(b, [p, u, w, q], "iron", tone=tn, grime=0.55, want=outward((p.z + u.z) / 2, t, side))

        for side, za, zc, k, up in ((1, 0.55, 1.35, 2, 0.07), (-1, -1.3, -0.25, 2, 0.05), (-1, 0.2, 0.75, 4, 0.1), (1, -1.5, -0.95, 4, 0.07),
                                    (-1, -0.5, 1.3, 1, 0.032), (1, -1.1, 0.9, 1, 0.028), (-1, 0.9, 1.5, 3, 0.055)):
            smear(side, za, zc, k, up)
        for side, za, zc, t in ((-1, -0.3, 0.45, 0.45), (1, -1.35, -0.75, 0.3)):
            line = [skin_pt(za + (zc - za) * i / 4, t + 0.05 * i / 4, side, 0.027) for i in range(5)]
            for p, q in zip(line, line[1:]):
                plank(b, p, q, 0.06, 0.012, up=outward((p.z + q.z) / 2, t, side), mat="plank", tone=0.3, grime=0.8, ch=0.003)
            for p in line[::2]:
                nail(b, p + outward(p.z, t, side) * 0.008, outward(p.z, t, side), 0.012)
    b.m = old
    # two low trestles
    rnd = R("trestle")
    for i, z in enumerate((-1.0, 1.0)):
        w = half_beam(-z if False else z) + 0.14
        plank(b, (-w, top - 0.045, z), (w, top - 0.05, z + rnd.uniform(-0.03, 0.03)), 0.13, 0.09, mat="beam", tone=0.45, segs=3, wob=0.008, ch=0.016, jag=0.02)
        for s in (-1, 1):
            x = s * (w - 0.14)
            for t in ((-1, 1) if b.lod < 2 else (s,)):
                pole(b, [(x + s * 0.09, -0.12, z + t * 0.14), (x, top - 0.08, z + t * 0.03)], [0.038, 0.034],
                     {0: 8, 1: 5, 2: 3}[b.lod], "beam", tone=0.4, grime=0.8, caps=(False, False))
            if b.lod == 0:
                pole(b, [(x + s * 0.055, 0.13, z - 0.095), (x + s * 0.055, 0.13, z + 0.095)], 0.018, 6, "beam", tone=0.35)
    if b.lod == 0:
        # old stones, chips and a tar pot under it
        bits_rnd = R("under")
        stone(b, (0.45, 0.03, -0.3), 0.22, 0.12, 0.18, 0.6, 0.4, 0.3, key="u1")
        pole(b, [(-0.72, 0.0, 0.25), (-0.72, 0.13, 0.25)], [0.085, 0.105], 10, "pot", tone=0.3, caps=(False, False))
        quad(b, [(-0.72 + 0.103 * math.cos(TAU * k / 10), 0.127, 0.25 - 0.1 * math.sin(TAU * k / 10)) for k in range(10)], "coal", tone=0.5, want=UP)
        ringp = [(-0.72 + 0.106 * math.cos(TAU * k / 10), 0.132, 0.25 + 0.106 * math.sin(TAU * k / 10)) for k in range(11)]
        pole(b, ringp, 0.009, 4, "pot", tone=0.2, caps=(False, False))
        plank(b, (-0.73, 0.1, 0.25), (-0.95, 0.27, 0.38), 0.03, 0.018, mat="beam", tone=0.2)
        for i in range(16):
            p = V((bits_rnd.uniform(-0.7, 0.9), 0.006, bits_rnd.uniform(-0.6, 0.9)))
            a = bits_rnd.uniform(0, TAU)
            plank(b, p, p + V((math.cos(a), 0, math.sin(a))) * bits_rnd.uniform(0.05, 0.14), bits_rnd.uniform(0.015, 0.035), 0.01,
                  mat="plank", tone=bits_rnd.uniform(0.25, 0.55), ch=0.0, grime=0.7)
    ymid = lift + 0.18
    for z0, z1, w in ((-1.75, -1.0, 0.5), (-1.0, 0.9, 0.67), (0.9, 1.75, 0.36)):
        b.col_box(-w, w, 0.0 if w > 0.6 else 0.2, ymid if w > 0.4 else ymid - 0.15, z0, z1)


# ------------------------------------------------------------------ the net rack

POLES = (-2.5, -1.5, -0.5, 0.5, 1.5, 2.5)
RAIL = 1.82


def rail_y(x):
    """The rail sags a little between the poles."""
    f = (x + 2.5) % 1.0
    return RAIL - 0.022 * math.sin(math.pi * f) * (-2.5 <= x <= 2.5)


class Drape:
    """The net as cloth: u along the rail, w over it from the front hem (negative) to the back hem."""

    CREST = 0.11  # length of the bend over the rail

    def hem(self, u, side):
        s = 7.3 * (side + 2)
        h = 1.3 + 0.1 * noise.noise(V((u * 1.1, s, 0))) + 0.05 * noise.noise(V((u * 3.7, s, 2)))
        # hitched up near one end of the back
        if side > 0:
            h -= 0.22 * math.exp(-((u + 1.5) / 0.45) ** 2)
        return h

    def at(self, u, w):
        side = 1 if w < 0 else -1  # front is +z
        d = abs(w)
        r = 0.066
        if d < self.CREST:
            a = d / self.CREST * math.pi / 2
            z, y = math.sin(a) * r, rail_y(u) - r + math.cos(a) * r + 0.008
            x = u
        else:
            fall = d - self.CREST
            k = clamp(fall / 0.7)
            s = 5.0 * side
            # folds: deep, upright, getting wider towards the hem
            ph = u * 8.2 + noise.noise(V((u * 1.3, s, 0))) * 3.5
            fold = math.sin(ph) * 0.13 + math.sin(u * 17 + s) * 0.02
            belly = 0.075 * math.sin(math.pi * clamp(fall / 1.25))
            z = r + fall * 0.05 + belly + fold * k + 0.04 * noise.noise(V((u * 2.3, fall * 2.5, s)))
            z = max(z, 0.075 * (1 - k) + 0.035)
            y = rail_y(u) - r - fall * (0.985 - 0.015 * abs(fold) * 10) + 0.03 * noise.noise(V((u * 3, fall * 3, s + 9)))
            x = u + math.cos(ph) * 0.085 * k + 0.035 * noise.noise(V((u * 2, fall * 2, s + 3))) * k
        return V((x, y, z * side))


def cords(b, net, cell, cells, width, tone):
    """Diagonal cords both ways across the drape, each piece a flat two sided strip."""
    half_u = 2.46
    wmax = 1.6
    step = cell * cells / 2  # how far along u (and w) one piece runs
    for way in (1, -1):
        # lines u = way * w + c
        k0 = int(math.floor((-half_u - wmax) / cell))
        k1 = int(math.ceil((half_u + wmax) / cell))
        for k in range(k0, k1 + 1):
            c = k * cell
            w = -wmax - (k % cells) * cell / 2
            while w < wmax:
                wa, wc = w, w + step
                w = wc
                ua, uc = c + way * wa, c + way * wc
                # trim to the net's edges
                lo, hi = 0.0, 1.0
                du = uc - ua
                if du:
                    ta, tc = sorted(((-half_u - ua) / du, (half_u - ua) / du))
                    lo, hi = max(lo, ta), min(hi, tc)
                for side, sgn in ((1, -1), (-1, 1)):  # front hem at w < 0
                    hm = net.hem(ua, side) + net.CREST
                    edge = sgn * hm
                    dw = wc - wa
                    t_edge = (edge - wa) / dw
                    if sgn < 0:
                        lo = max(lo, t_edge)
                    else:
                        hi = min(hi, t_edge)
                if hi - lo < 0.12:
                    continue
                p = net.at(ua + du * lo, wa + (wc - wa) * lo)
                q = net.at(ua + du * hi, wa + (wc - wa) * hi)
                m = (wa + wc) / 2
                nrm = V((0, 1, 0)) if abs(m) < 0.07 else V((0, 0, 1 if m < 0 else -1))
                along = q - p
                s = along.cross(nrm)
                if s.length < 1e-6:
                    continue
                s = s.normalized() * width / 2
                both(b, [p - s, q - s, q + s, p + s], "linen", tone=tone + 0.08 * ((k % 5) / 5 - 0.4), grime=0.42, gap=0.0004)


def net_rack(b):
    rnd = R("netrack")
    net = Drape()
    for i, x in enumerate(POLES):
        lx, lz = rnd.uniform(-0.035, 0.035), rnd.uniform(-0.03, 0.03)
        top = 1.9 + rnd.uniform(-0.03, 0.04)
        pts = [(x - lx, -0.3, -lz), (x - lx * 0.4, 0.55, -lz * 0.3), (x + rnd.uniform(-0.02, 0.02), 1.2, 0.0), (x, 1.73, 0.0), (x + lx * 0.3, top, lz * 0.3)]
        if b.lod == 2:
            pts = [pts[0], pts[2], pts[4]]
        pole(b, pts, [0.052, 0.047, 0.043, 0.04, 0.035][:len(pts)], {0: 8, 1: 5, 2: 3}[b.lod], "beam", tone=rnd.uniform(0.45, 0.68),
             grime=lambda p: 0.55 + 0.45 * clamp(p.y / 0.5), caps=(False, True), end_mat="plank", lumpy=0.18 if b.lod == 0 else 0)
        if b.lod == 0:
            # a fork stub and the lashing that holds the rail
            pole(b, [(x, 1.72, 0.0), (x + 0.075 * (1 if i % 2 else -1), 1.875, 0.0)], [0.026, 0.016], 6, "beam", tone=0.45)
            for k in range(4):
                y = 1.71 + k * 0.016
                ring = [(x + 0.047 * math.cos(TAU * j / 9), y + 0.01 * math.sin(TAU * j / 9 + k), 0.047 * math.sin(TAU * j / 9)) for j in range(10)]
                rope(b, ring, 0.008, 0.32, sides=3, caps=(False, False))
        b.col_box(x - 0.05, x + 0.05, -0.3, 1.92, -0.05, 0.05)
    xs = [-2.62] + [x for p in POLES for x in (p, p + 0.5)][:-1] + [2.63]
    if b.lod:
        xs = [-2.62, 0.0, 2.63]
    pole(b, [(x, rail_y(x) - 0.048, 0.0) for x in xs], 0.036, {0: 8, 1: 5, 2: 3}[b.lod], "beam", tone=0.55)
    b.col_box(-2.5, 2.5, 0.55, 1.88, -0.16, 0.16)
    if b.lod == 2:
        for side in (1, -1):
            for i in range(9):
                u = -2.15 + i * 0.54
                for way in (1, -1):
                    for w0, w1 in ((0.04, 0.68), (0.68, 1.34)):
                        x0 = u - way * 0.27 if w0 < 0.5 else u + way * 0.27
                        x1 = 2 * u - x0
                        p, q = net.at(x0, -side * w0), net.at(x1, -side * w1)
                        s = V((0.013, 0, 0))
                        quad(b, [p - s, q - s, q + s, p + s], "linen", tone=0.05, grime=0.45, want=(0, 0, side))
            line = [net.at(-2.4 + 1.6 * i, -side * 1.36) for i in range(4)]
            for p, q in zip(line, line[1:]):
                h = V((0, 0.018, 0))
                quad(b, [p - h, q - h, q + h, p + h], "straw", tone=0.2, grime=0.6, want=(0, 0, side))
        return
    cords(b, net, 0.114 if b.lod == 0 else 0.29, 2, 0.0064 if b.lod == 0 else 0.015, 0.05)
    for side in (1, -1):
        # the head rope along the hem, with its floats
        n = 56 if b.lod == 0 else 16
        line = [net.at(-2.46 + 4.92 * i / n, -side * (net.hem(-2.46 + 4.92 * i / n, side) + net.CREST)) for i in range(n + 1)]
        rope(b, line, 0.01 if b.lod == 0 else 0.015, 0.22, sides=3, caps=(True, True))
        u = -2.3 + 0.1 * side
        while u < 2.4:
            w = -side * (net.hem(u, side) + net.CREST)
            p = net.at(u, w)
            d = net.at(u + 0.05, -side * (net.hem(u + 0.05, side) + net.CREST)) - net.at(u - 0.05, -side * (net.hem(u - 0.05, side) + net.CREST))
            if b.lod == 0:
                cork(b, p, 0.033 + rnd.uniform(-0.005, 0.008), rnd.uniform(0.045, 0.065), d, rnd.uniform(0.5, 0.8))
            elif int(u * 3) % 2 == 0:
                cork(b, p, 0.04, 0.07, d, 0.65)
            u += rnd.uniform(0.3, 0.4)
    # side edges of the net
    for u in (-2.46, 2.46):
        line = [net.at(u, -(net.hem(u, 1) + net.CREST)), ]
        k = 16 if b.lod == 0 else 6
        a, e = -(net.hem(u, 1) + net.CREST), net.hem(u, -1) + net.CREST
        rope(b, [net.at(u, a + (e - a) * i / k) for i in range(k + 1)], 0.007 if b.lod == 0 else 0.012, 0.2, sides=3)
    if b.lod == 0:
        # a spare coil and a few stone sinkers at the foot of a pole
        pole(b, [(2.5, 1.5, 0.0), (2.62, 1.515, 0.0)], [0.02, 0.016], 6, "beam", tone=0.35)
        coil(b, (2.578, 1.375, 0.0), (1, 0, 0), 0.13, 4, 0.01, 0.3, key="spare")
        for k, (x, z) in enumerate(((-2.35, 0.2), (-2.5, 0.29), (-2.24, 0.33))):
            stone(b, (x, 0.04, z), 0.15, 0.09, 0.12, k * 1.3, 0.45, 0.2, key="sink%d" % k)


# ------------------------------------------------------------------ the fish rack


def split_fish(b, top, facing, length, width, key):
    """A split, dried fish hung by the tail from `top`; its flesh side looks towards `facing`. Head down."""
    rnd = R("fish", key)
    top = V(top)
    n = V(facing).normalized()
    down = V((rnd.uniform(-0.09, 0.09), -1, 0)).normalized()
    side = down.cross(n).normalized()
    n = side.cross(down).normalized()
    twist = rnd.uniform(-0.45, 0.45)
    curl = rnd.uniform(0.3, 1.0)
    tn = rnd.uniform(0.3, 0.55)
    phase = rnd.uniform(0, 9)
    # along the body from the tail root: (how far, half width)
    outline = [(0.0, 0.2), (0.09, 0.14), (0.22, 0.38), (0.4, 0.78), (0.58, 1.0), (0.72, 0.9), (0.78, 0.62), (0.85, 0.78), (0.93, 0.52), (1.0, 0.07)]
    if b.lod == 1:
        outline = [outline[0], outline[2], outline[4], outline[6], outline[9]]
    cols = (-1.0, -0.55, 0.0, 0.55, 1.0) if b.lod == 0 else (-1.0, 0.0, 1.0)
    backs = (-1.0, 0.0, 1.0)

    def pt(f, hw, c, layer):
        a = twist * f
        s = side * math.cos(a) + n * math.sin(a)
        m = n * math.cos(a) - side * math.sin(a)
        ragged = 1 + 0.16 * noise.noise(V((f * 9, c * 3, phase)))
        cup = (c * c) * 0.03 * curl * math.sin(math.pi * clamp(f))  # the edges curl forward as it dries
        thick = 0.016 * (1 - c * c)
        return top + down * (f * length) + s * (c * hw * width / 2 * ragged) + m * (cup + layer * thick / 2 + 0.012 * math.sin(f * 5 + phase))

    if b.lod == 2:
        pts = [top + down * 0.02, pt(0.68, 0.85, -1, 0), pt(1.0, 0.1, 0, 0), pt(0.68, 0.85, 1, 0)]
        quad(b, pts, "food", uv=uv_in(FOOD["egg"], [(0.5, 1), (0, 0.4), (0.5, 0), (1, 0.4)]), tone=tn - 0.15, grime=0.6, want=n)
        quad(b, [p - n * 0.008 for p in pts], "leather", tone=0.4, want=-n)
        return
    patch = FOOD["egg"] if rnd.random() < 0.7 else FOOD["flour"]
    pale = 1.0 if patch == FOOD["egg"] else 0.6
    du = rnd.uniform(0, 0.35)

    def uv(f, c):
        return uv_in(patch, [(du + (c + 1) * 0.3, 1 - f * 0.95)])[0]

    for (f0, w0), (f1, w1) in zip(outline, outline[1:]):
        head = f0 >= 0.77
        for c0, c1 in zip(cols, cols[1:]):
            q = [pt(f0, w0, c0, 1), pt(f0, w0, c1, 1), pt(f1, w1, c1, 1), pt(f1, w1, c0, 1)]
            gr = [(0.55 if c == 0 else 0.5 if abs(c) == 1 else 0.95) * pale * (0.55 if head else 1.0) for c in (c0, c1, c1, c0)]
            quad(b, q, "food", uv=[uv(f0, c0), uv(f0, c1), uv(f1, c1), uv(f1, c0)], tone=tn, grime=gr, want=n)
        for c0, c1 in zip(backs, backs[1:]):
            q = [pt(f0, w0, c0, -1), pt(f0, w0, c1, -1), pt(f1, w1, c1, -1), pt(f1, w1, c0, -1)]
            quad(b, q, "iron", tone=0.75 + 0.15 * (c0 + c1), grime=0.9, want=-n)
    # the forked tail
    for s in (-1, 1):
        tip = top - down * rnd.uniform(0.06, 0.08) + side * s * width * rnd.uniform(0.36, 0.46) + n * rnd.uniform(-0.01, 0.01)
        both(b, [top + down * 0.03, pt(0.0, 0.2, s, 0), tip], "leather", tone=0.3, gap=0.0005)
        if b.lod == 0:
            both(b, [top + down * 0.03, tip, top - down * 0.012], "leather", tone=0.2, gap=0.0005)
            both(b, [top + down * 0.03, top.lerp(tip, 0.6), top + down * 0.012], "leather", tone=0.28, gap=0.0005)
    if b.lod:
        return

    def mark(p, q, w, tone, grime, mat="leather", lift=0.0035):
        d = (q - p).cross(n).normalized() * w
        quad(b, [p - d + n * lift, q - d * 0.3 + n * lift, q + d * 0.3 + n * lift, p + d + n * lift], mat, tone=tone, grime=grime, want=n)

    # the backbone left in, the cuts across the flesh, the gill slit and an eye
    bone = [pt(f, 0.3, 0, 1) for f in (0.08, 0.4, 0.74)]
    for p, q in zip(bone, bone[1:]):
        mark(p, q, 0.0045, 0.45, 0.8)
    for f, w in ((0.4, 0.78), (0.54, 0.96), (0.67, 0.93)):
        for s in (-1, 1):
            mark(pt(f, w, 0.1 * s, 1), pt(f - 0.07, w, 0.7 * s, 1), 0.004, 0.25, 0.7)
    for s in (-1, 1):
        mark(pt(0.775, 0.62, 0, 1), pt(0.75, 0.85, 0.85 * s, 1), 0.005, 0.15, 0.6)
    eye = pt(0.88, 0.6, 0.45, 1) + n * 0.005
    a, c = side * 0.009, down * 0.009
    quad(b, [eye - a, eye - c, eye + a, eye + c], "coal", tone=0.3, want=n)


def fish_rack(b):
    rnd = R("fishrack")
    sides = {0: 6, 1: 5, 2: 3}[b.lod]
    rows = ((-0.24, 1.66), (0.24, 1.46))  # z, height: the back row hangs higher
    for x in (-1.0, 1.0):
        # an end frame: two splayed legs crossed by a brace, a head piece the rails lie on
        for z, y in rows:
            pole(b, [(x * 1.04, -0.3, z * 1.75), (x * 1.0, y * 0.5, z * 1.32), (x * 0.99, y + 0.09, z * 0.98)],
                 [0.046, 0.04, 0.03], sides, "beam", tone=rnd.uniform(0.45, 0.65), grime=lambda p: 0.55 + 0.45 * clamp(p.y / 0.45),
                 caps=(False, b.lod < 2), end_mat="plank", lumpy=0.15 if b.lod == 0 else 0)
            if b.lod == 0:
                for k in range(2):
                    cy = y - 0.012 + k * 0.022
                    ring = [(x * 0.992 + 0.043 * math.cos(TAU * j / 8), cy + 0.014 * math.sin(TAU * j / 8), z + 0.043 * math.sin(TAU * j / 8)) for j in range(9)]
                    rope(b, ring, 0.009, 0.32, sides=3, caps=(False, False))
        if b.lod < 2:
            plank(b, (x * 1.0 + 0.035, 0.62, -0.35), (x * 1.0 + 0.035, 0.68, 0.34), 0.07, 0.028, up=(1, 0, 0), mat="boards", tone=0.45, ch=0.0)
    for i, (z, y) in enumerate(rows):
        pole(b, [(-1.13, y + 0.005, z), (-0.35, y - 0.016, z + 0.006), (0.4, y - 0.018, z - 0.004), (1.13, y + 0.006, z)]
             if b.lod < 2 else [(-1.13, y, z), (1.13, y, z)], 0.027, sides, "beam", tone=0.55, lumpy=0.12 if b.lod == 0 else 0,
             caps=(b.lod < 2, b.lod < 2))
    if b.lod < 2:
        pole(b, [(-1.0, 0.3, 0.0), (1.0, 1.1, 0.03)], [0.025, 0.022], 5, "beam", tone=0.4)
    # the fish, two to a cord over the rail
    for i, (z, y) in enumerate(rows):
        x = -0.84 + rnd.uniform(-0.02, 0.03)
        k = 0
        while x < 0.9:
            sag = 0.018 * math.sin(math.pi * clamp((x + 1.0) / 2.0))
            ry = y - sag
            missing = (i == 1 and k == 4) or (i == 0 and k == 1)
            for s in (-1, 1):
                if missing and s > 0:
                    continue
                L = rnd.uniform(0.33, 0.47)
                drop = rnd.uniform(0.075, 0.12)
                top = V((x + rnd.uniform(-0.015, 0.015) + s * 0.012, ry - drop, z + s * 0.046))
                # flesh outwards, now and then turned edge on by the wind
                face_ = V((rnd.uniform(-0.5, 0.5), 0, s))
                split_fish(b, top, face_, L, L * rnd.uniform(0.34, 0.43), (i, k, s))
                if b.lod == 0:
                    rope(b, [top + V((0, -0.016, 0)), V((x + s * 0.008, ry + 0.008, z + s * 0.034)), V((x, ry + 0.033, z))], 0.0045, 0.35, sides=3, caps=(False, False))
            if b.lod == 0:
                ring = [(x, ry + 0.034 * math.cos(TAU * j / 4), z + 0.034 * math.sin(TAU * j / 4)) for j in range(5)]
                rope(b, ring, 0.0055, 0.32, sides=3, caps=(False, False))
            x += rnd.uniform(0.235, 0.29)
            k += 1
    b.col_box(-1.08, 1.08, 0.0, 1.72, -0.36, 0.36)


KITS = dict(fishing_hut=fishing_hut, jetty=jetty, rowing_boat=rowing_boat, boat_upturned=boat_upturned, net_rack=net_rack,
            fish_rack=fish_rack)

if __name__ == "__main__":
    for name in sys.argv[1:] or KITS:
        build_kit(name, KITS[name], amp=0.006)
