"""The inside of the inn: kits/inn_tap.glb (tavern) and kits/inn_up.glb (rooms upstairs). From the repo root:

    python3 /home/claude/work/hh/bl.py - tools/tavern.py [tap] [up] [--noao]

Same frame as inn() in houses.py: +Z is the front, y = 0 the ground, metres. Also writes the list of places
(door ring, fire, candle flames, seats) to PLACES.
"""

import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

sys.path.insert(0, "tools")
import timber  # noqa: E402
from timber import UP, Builder, V, clear_scene, make_object, triangles  # noqa: E402

PLACES = Path("/home/claude/work/rpg/tavern/places.json")
TAU = math.tau
# metres a tile of each of the new materials covers
timber.TILE.update(floor=1.8, smoke=2.4, wool=0.45, pot=0.55, pewter=0.45, food=1.0, wax=0.25, flag=1.5,
                   leather=0.8, coal=0.6)

# ---------------------------------------------------------------- the plan
FY = 0.18                       # ground floor
CY = 2.86                       # underside of the upper floor boards
UY = 3.04                       # upper floor
TY = 5.55                       # upper ceiling
X0, X1, Z0, Z1 = -8.05, 4.40, -4.55, 4.00          # inner faces downstairs
UX0, UX1, UZ0, UZ1 = -8.33, 8.33, -4.83, 4.65      # inner faces upstairs
DOOR = (-2.9, -1.3, 0.18, 2.34)
STAIR_X0, STAIR_GO, STAIR_N = -1.75, 0.24, 16      # foot of the first riser, going, risers
RISE = (UY - FY) / STAIR_N
STAIR_X1 = STAIR_X0 - STAIR_GO * (STAIR_N - 1)     # the top riser: -5.35
STAIR_Z0, STAIR_Z1 = -4.55, -3.45                  # the well
WELL_X1 = -2.12                                    # the floor closes again here
FIRE = (-7.55, 0.42, -0.35)
FLAMES = []
EXTRA = {}

# ---------------------------------------------------------------- shapes


def facing(b, pts, mat, want, **k):
    """A face turned to look along `want`."""
    pts = [V(p) for p in pts]
    n = V((0, 0, 0))
    for i in range(len(pts)):
        a, c = pts[i], pts[(i + 1) % len(pts)]
        n += V(((a.y - c.y) * (a.z + c.z), (a.z - c.z) * (a.x + c.x), (a.x - c.x) * (a.y + c.y)))
    if n.dot(V(want)) < 0:
        pts = pts[::-1]
        for key in ("uv", "normals", "grime", "tone"):
            if isinstance(k.get(key), list):
                k[key] = k[key][::-1]
    b.face(pts, mat, **k)


def frame_of(axis, up=(0, 1, 0)):
    axis = V(axis).normalized()
    up = V(up)
    if abs(axis.dot(up.normalized())) > 0.95:
        up = V((1, 0, 0)) if abs(axis.x) < 0.9 else V((0, 0, 1))
    up = (up - axis * up.dot(axis)).normalized()
    return axis, axis.cross(up), up


def bar(b, p0, p1, w, h=None, mat="beam", c=0.012, up=(0, 1, 0), segs=1, adze=0.0, tone=None, grime=1.0,
        ends=(True, True), taper=1.0, sag=0.0):
    """Squared timber on its centre line, all four edges chamfered. w across, h along `up`."""
    p0, p1 = V(p0), V(p1)
    h = w if h is None else h
    length = (p1 - p0).length
    if length < 1e-4:
        return
    axis, side, up = frame_of(p1 - p0, up)
    tone = b.tone(0.14) if tone is None else tone
    c = min(c, w * 0.3, h * 0.3)
    x, y = w / 2, h / 2
    sec = [(-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c)]
    if c <= 0.0015:
        sec = [(-x, -y), (x, -y), (x, y), (-x, y)]
    n = len(sec)
    rings = []
    for i in range(segs + 1):
        f = i / segs
        s = 1 + (taper - 1) * f
        mid = p0.lerp(p1, f) - up * sag * math.sin(math.pi * f)
        ring = []
        for j, (sx, sy) in enumerate(sec):
            d = side * sx * s + up * sy * s
            if adze:
                q = mid + d
                d += d.normalized() * noise.noise(q * 7.3 + V((j, 0, 0))) * adze
            ring.append(mid + d)
        rings.append((ring, f * length))
    t = timber.TILE.get(mat, 1.0)
    girth = [0.0]
    for j in range(n):
        a, d = sec[j], sec[(j + 1) % n]
        girth.append(girth[-1] + math.hypot(d[0] - a[0], d[1] - a[1]))
    off = b.off()
    u0, us = off[0], 1 / t
    if mat in ("boards", "floor", "plank"):  # keep to one board of the sheet
        strips = {"boards": 9, "floor": 6, "plank": 8}[mat]
        u0 = int(off[0] * strips) / strips + 0.006
        us = (1 / strips - 0.012) / max(girth[-1], 1e-4)
    for i in range(segs):
        (r0, l0), (r1, l1) = rings[i], rings[i + 1]
        for j in range(n):
            k = (j + 1) % n
            quad = [r0[j], r0[k], r1[k], r1[j]]
            uv = [(u0 + girth[j] * us, l0 / t + off[1]), (u0 + girth[j + 1] * us, l0 / t + off[1]),
                  (u0 + girth[j + 1] * us, l1 / t + off[1]), (u0 + girth[j] * us, l1 / t + off[1])]
            mid = (r0[j] + r0[k]) / 2 - p0.lerp(p1, i / segs)
            gr = [grime(q) for q in quad] if callable(grime) else grime
            facing(b, quad, mat, mid - axis * mid.dot(axis), uv=uv, tone=tone, grime=gr)
    for on, (ring, _), way in ((ends[0], rings[0], -axis), (ends[1], rings[-1], axis)):
        if on:
            uv = [(u0 + (sx + x) * us, (sy + y) / t + off[1]) for sx, sy in sec]
            facing(b, ring, mat, way, uv=uv, tone=tone - 0.1, grime=0.8 if callable(grime) else grime * 0.85)


def block(b, lo, hi, mat, c=0.01, **k):
    """A box with softened edges, its grain along the longest side."""
    lo, hi = V(lo), V(hi)
    size = hi - lo
    mid = (lo + hi) / 2
    i = max(range(3), key=lambda j: size[j])
    ax = V((0, 0, 0))
    ax[i] = size[i] / 2
    up = V((0, 1, 0)) if i != 1 else V((0, 0, 1))
    if i == 1:
        w, h = size.x, size.z
    elif i == 0:
        w, h = size.z, size.y
    else:
        w, h = size.x, size.y
    bar(b, mid - ax, mid + ax, w, h, mat, c, up=up, **k)


def lathe(b, c, profile, sides, mat, axis=(0, 1, 0), tone=None, grime=1.0, smooth=True, rough=0.0, uv=None,
          cap0=False, cap1=False, spin=0.0):
    """Turn a profile of (radius, height) points about an axis. Faces look away from the axis going up the profile."""
    c = V(c)
    axis = V(axis).normalized()
    e1 = V((1, 0, 0)) if abs(axis.x) < 0.9 else V((0, 0, 1))
    e1 = (e1 - axis * axis.dot(e1)).normalized()
    e2 = axis.cross(e1)
    tone = b.tone(0.12) if tone is None else tone
    off = b.off()
    t = timber.TILE.get(mat, 1.0)
    lumps = [1 + b.rng.uniform(-rough, rough) for _ in range(sides)] if rough else [1.0] * sides
    rings, dist = [], [0.0]
    for i, (r, h) in enumerate(profile):
        rings.append([c + axis * h + (e1 * math.cos(spin + TAU * k / sides) + e2 * math.sin(spin + TAU * k / sides)) * r * lumps[k]
                      for k in range(sides)])
        if i:
            dist.append(dist[-1] + math.hypot(r - profile[i - 1][0], h - profile[i - 1][1]))
    circ = TAU * max(r for r, _ in profile)
    g = b.group() if smooth else None
    for i in range(len(profile) - 1):
        for k in range(sides):
            j = (k + 1) % sides
            quad = [rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k]]
            u0, u1 = circ * k / sides / t + off[0], circ * (k + 1) / sides / t + off[0]
            q = [(u0, dist[i] / t + off[1]), (u1, dist[i] / t + off[1]), (u1, dist[i + 1] / t + off[1]), (u0, dist[i + 1] / t + off[1])]
            if uv:
                q = uv_in(uv, [(k / sides, i / (len(profile) - 1)), ((k + 1) / sides, i / (len(profile) - 1)),
                               ((k + 1) / sides, (i + 1) / (len(profile) - 1)), (k / sides, (i + 1) / (len(profile) - 1))])
            if profile[i][0] < 1e-6:
                quad, q = [quad[0], quad[2], quad[3]], [q[0], q[2], q[3]]
            elif profile[i + 1][0] < 1e-6:
                quad, q = quad[:3], q[:3]
            b.face(quad, mat, uv=q, tone=tone, grime=grime, group=g)
    for on, i, way in ((cap0, 0, -axis), (cap1, len(profile) - 1, axis)):
        if on:
            r = profile[i][0]
            q = [((p - c).dot(e1) / t + off[0], (p - c).dot(e2) / t + off[1]) for p in rings[i]]
            if uv:
                q = uv_in(uv, [(0.5 + (p - c).dot(e1) / r / 2, 0.5 + (p - c).dot(e2) / r / 2) for p in rings[i]])
            facing(b, rings[i], mat, way, uv=q, tone=tone, grime=grime)


def tube(b, points, radii, sides=6, mat="iron", tone=None, grime=1.0, caps=(True, True), squash=1.0, patch=None):
    pts = [V(p) for p in points]
    radii = radii if isinstance(radii, (list, tuple)) else [radii] * len(pts)
    tone = b.tone(0.1) if tone is None else tone
    off = b.off()
    t = timber.TILE.get(mat, 1.0)
    normal = None
    rings, dist = [], 0.0
    for i, p in enumerate(pts):
        tg = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if normal is None:
            normal = V((0, 1, 0)) if abs(tg.y) < 0.9 else V((1, 0, 0))
        normal = (normal - tg * normal.dot(tg)).normalized()
        other = tg.cross(normal)
        dist += (p - pts[i - 1]).length if i else 0
        rings.append(([p + (normal * math.cos(TAU * k / sides) * squash + other * math.sin(TAU * k / sides)) * radii[i]
                       for k in range(sides)], dist, p))
    g = b.group()
    circ = TAU * max(radii)
    for (r0, d0, c0), (r1, d1, c1) in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            quad = [r0[k], r0[j], r1[j], r1[k]]
            uv = [(circ * k / sides / t + off[0], d0 / t + off[1]), (circ * (k + 1) / sides / t + off[0], d0 / t + off[1]),
                  (circ * (k + 1) / sides / t + off[0], d1 / t + off[1]), (circ * k / sides / t + off[0], d1 / t + off[1])]
            if patch:
                along = max(dist, 1e-4)
                uv = uv_in(FOOD[patch], [(k / sides, d0 / along), ((k + 1) / sides, d0 / along), ((k + 1) / sides, d1 / along), (k / sides, d1 / along)])
            facing(b, quad, mat, (r0[k] + r0[j]) / 2 - c0, uv=uv, tone=tone, grime=grime, group=g)
    for on, i, way in ((caps[0], 0, pts[0] - pts[1]), (caps[1], -1, pts[-1] - pts[-2])):
        if on and radii[i] > 1e-4:
            facing(b, rings[i][0], mat, way, tone=tone, grime=grime)


def hoop(b, c, r, thick, mat="iron", sides=16, axis=(0, 1, 0), sect=5, tone=None, squash=1.0):
    c = V(c)
    axis = V(axis).normalized()
    e1 = V((1, 0, 0)) if abs(axis.x) < 0.9 else V((0, 0, 1))
    e1 = (e1 - axis * axis.dot(e1)).normalized()
    e2 = axis.cross(e1)
    pts = [c + (e1 * math.cos(TAU * i / sides) + e2 * math.sin(TAU * i / sides) * squash) * r for i in range(sides + 1)]
    tube(b, pts, thick, sect, mat, caps=(False, False), tone=tone)


def chain(b, a, e, link=0.045):
    a, e = V(a), V(e)
    n = max(1, int((e - a).length / (link * 0.72)))
    axis, side, up = frame_of(e - a)
    for i in range(n):
        p = a.lerp(e, (i + 0.5) / n)
        hoop(b, p, link * 0.42, 0.0045, "iron", 7, axis=side if i % 2 else up, sect=4, tone=0.4, squash=1.0)


def uv_in(rect, pts):
    """Points in 0..1 put into a patch of the food sheet (pixels x0, y0, x1, y1 from the top left of 2048)."""
    x0, y0, x1, y1 = rect
    return [((x0 + 6 + (x1 - x0 - 12) * min(max(u, 0), 1)) / 2048, 1 - (y1 - 6 - (y1 - y0 - 12) * min(max(v, 0), 1)) / 2048)
            for u, v in pts]


# the patches of the food sheet (painted by inside.py)
FOOD = dict(crust=(0, 0, 512, 512), crumb=(512, 0, 1024, 512), cheese=(1024, 0, 1536, 512), rind=(1536, 0, 2048, 512),
            ham=(0, 512, 512, 1024), meat=(512, 512, 1024, 1024), sausage=(1024, 512, 1536, 1024), onion=(1536, 512, 2048, 1024),
            herb=(0, 1024, 512, 1536), apple=(512, 1024, 1024, 1536), stew=(1024, 1024, 1536, 1536), cabbage=(1536, 1024, 2048, 1536),
            garlic=(0, 1536, 512, 2048), egg=(512, 1536, 1024, 2048), flour=(1024, 1536, 1536, 2048), dried=(1536, 1536, 2048, 2048))


def blob(b, c, rx, ry, rz, mat, n=14, m=9, rough=0.05, flat=0.0, tone=None, grime=1.0, patch=None, yaw=0.0,
         power=1.0, freq=9.0, axis=None):
    """A rounded irregular mass: loaf, ham, pillow, sack. flat: how much of the underside is pressed flat."""
    c = V(c)
    tone = b.tone(0.1) if tone is None else tone
    rot = Matrix.Rotation(yaw, 3, "Y")
    if axis is not None:
        rot = V((0, 1, 0)).rotation_difference(V(axis).normalized()).to_matrix()
    off = b.off()
    t = timber.TILE.get(mat, 1.0)
    seed = V((b.rng.random() * 30, b.rng.random() * 30, 0))

    def at(i, j):
        a = -math.pi / 2 + math.pi * i / m
        q = TAU * (j % n) / n
        cs = math.copysign(abs(math.cos(a)) ** power, math.cos(a))
        sn = math.copysign(abs(math.sin(a)) ** power, math.sin(a))
        x = cs * math.copysign(abs(math.cos(q)) ** power, math.cos(q))
        z = cs * math.copysign(abs(math.sin(q)) ** power, math.sin(q))
        p = V((x * rx, sn * ry * (1 - flat if sn < 0 else 1), z * rz))
        k = 1 + noise.noise(p * freq + seed) * rough * 2
        if i in (0, m):
            k = 1
        return c + rot @ (p * k)

    g = b.group()
    for i in range(m):
        for j in range(n):
            quad = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
            if patch:
                uv = uv_in(FOOD[patch], [(j / n, i / m), (j / n, (i + 1) / m), ((j + 1) / n, (i + 1) / m), ((j + 1) / n, i / m)])
            else:
                girth = TAU * max(rx, rz)
                uv = [(girth * u / n / t + off[0], math.pi * ry * v / m / t + off[1]) for u, v in ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i))]
            if i == 0:
                quad, uv = quad[:3], uv[:3]
            elif i == m - 1:
                quad, uv = [quad[0], quad[1], quad[3]], [uv[0], uv[1], uv[3]]
            mid = sum(quad, V((0, 0, 0))) / len(quad)
            facing(b, quad, mat, mid - c, uv=uv, tone=tone, grime=grime, group=g)


def cloth(b, grid, mat="wool", thick=0.01, tone=0.5, grime=1.0):
    """Cloth through grid[i][j], seen from both sides."""
    grid = [[V(p) for p in row] for row in grid]
    ni, nj = len(grid), len(grid[0])
    nrm = [[(grid[min(i + 1, ni - 1)][j] - grid[max(i - 1, 0)][j]).cross(grid[i][min(j + 1, nj - 1)] - grid[i][max(j - 1, 0)]).normalized()
            for j in range(nj)] for i in range(ni)]
    us, vs = [0.0], [0.0]
    for i in range(1, ni):
        us.append(us[-1] + (grid[i][0] - grid[i - 1][0]).length)
    for j in range(1, nj):
        vs.append(vs[-1] + (grid[0][j] - grid[0][j - 1]).length)
    t = timber.TILE.get(mat, 1.0)
    off = b.off()
    for sign in (1, -1):
        g = b.group()
        for i in range(ni - 1):
            for j in range(nj - 1):
                idx = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)][::sign]
                gr = [grime[a][c] for a, c in idx] if isinstance(grime, list) else grime
                b.face([grid[a][c] + nrm[a][c] * sign * thick / 2 for a, c in idx], mat,
                       uv=[(us[a] / t + off[0], vs[c] / t + off[1]) for a, c in idx],
                       normals=[nrm[a][c] * sign for a, c in idx], tone=tone, grime=gr)
    edge = [(i, 0) for i in range(ni)] + [(ni - 1, j) for j in range(1, nj)] + \
           [(i, nj - 1) for i in range(ni - 2, -1, -1)] + [(0, j) for j in range(nj - 2, 0, -1)]
    mid = grid[ni // 2][nj // 2]
    for (a, c), (d, e) in zip(edge, edge[1:] + edge[:1]):
        p, q = grid[a][c], grid[d][e]
        h0, h1 = nrm[a][c] * thick / 2, nrm[d][e] * thick / 2
        facing(b, [p - h0, q - h1, q + h1, p + h0], mat, (p + q) / 2 - mid, tone=tone - 0.05, grime=0.75 if isinstance(grime, list) else grime * 0.9)


def surface(b, o, ud, vd, lu, lv, mat, want, step=0.25, holes=(), wave=0.008, grime=None, tone=0.5, uvoff=None):
    """A flat, slightly uneven surface from corner o along ud (length lu) and vd (length lv), with rectangular holes."""
    o, ud, vd, want = V(o), V(ud).normalized(), V(vd).normalized(), V(want).normalized()

    def cuts(length, marks):
        marks = sorted({0.0, length, *[min(max(m, 0.0), length) for m in marks]})
        out = [marks[0]]
        for a, c in zip(marks, marks[1:]):
            k = max(1, math.ceil((c - a) / step))
            out += [a + (c - a) * i / k for i in range(1, k + 1)]
        return out

    us = cuts(lu, [h[i] for h in holes for i in (0, 1)])
    vs = cuts(lv, [h[i] for h in holes for i in (2, 3)])
    t = timber.TILE.get(mat, 1.0)
    off = uvoff or b.off()

    def pt(u, v):
        p = o + ud * u + vd * v
        k = noise.noise(p * 2.1) * wave + noise.noise(p * 6.0) * wave * 0.35
        if u <= 1e-6 or u >= lu - 1e-6 or v <= 1e-6 or v >= lv - 1e-6:
            k = 0.0
        for h in holes:
            if h[0] - 1e-6 <= u <= h[1] + 1e-6 and h[2] - 1e-6 <= v <= h[3] + 1e-6:
                k = 0.0
        return p + want * k

    g = b.group()
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            cu, cv = (us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2
            if any(h[0] < cu < h[1] and h[2] < cv < h[3] for h in holes):
                continue
            q = [(us[i], vs[j]), (us[i + 1], vs[j]), (us[i + 1], vs[j + 1]), (us[i], vs[j + 1])]
            pts = [pt(u, v) for u, v in q]
            gr = [grime(p) for p in pts] if grime else 1.0
            facing(b, pts, mat, want, uv=[(u / t + off[0], v / t + off[1]) for u, v in q], grime=gr, tone=tone, group=g)


def col_solid(b, lo, hi):
    """Eight corners, lo face then hi face, each (x, y, z) in the same order round."""
    lo, hi = [b.m @ V(p) for p in lo], [b.m @ V(p) for p in hi]
    mid = sum(lo + hi, V((0, 0, 0))) / (len(lo) + len(hi))
    n = len(lo)
    quads = [lo, hi] + [[lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i]] for i in range(n)]
    for q in quads:
        c = sum(q, V((0, 0, 0))) / len(q)
        nrm = (q[1] - q[0]).cross(q[2] - q[0])
        b.col.append(q if nrm.dot(c - mid) > 0 else q[::-1])


def col(b, x0, x1, y0, y1, z0, z1):
    b.col_box(min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1))


# ---------------------------------------------------------------- walls, floors, openings


def stains(p):
    """Spilt ale and grease on a table top: dark rings and patches."""
    k = max(0.0, noise.noise(p * 4.3)) * 0.55 + max(0.0, noise.noise(p * 11.0) - 0.15) * 0.5
    return max(0.45, 0.93 - k)


def soot(p):
    """How clean a wall or beam is here: smoked dark by the ceiling and round the hearth, grubby at the foot."""
    r = 1.0 - 0.42 * timber.smooth01(1.75, 2.86, p.y) if p.y < 3.0 else 1.0 - 0.3 * timber.smooth01(4.6, 5.55, p.y)
    d = math.hypot(p.x - (-7.6), (p.z - FIRE[2]) * 0.85)
    if p.y < 3.0:
        r *= 1.0 - 0.4 * (1 - timber.smooth01(0.5, 2.6, d)) * timber.smooth01(0.6, 2.2, p.y)
        r *= 0.66 + 0.34 * timber.smooth01(FY, FY + 0.45, p.y)
    else:
        r *= 0.74 + 0.26 * timber.smooth01(UY, UY + 0.4, p.y)
    return max(0.3, r - 0.16 * max(0.0, noise.noise(p * 1.6)) - 0.08 * max(0.0, noise.noise(p * 5.0)))


class Face:
    """One flat side of a room from a to e (x, z). n = along x up, which must point into the room."""

    def __init__(self, a, e, y0, y1):
        self.a, self.e = V((a[0], 0, a[1])), V((e[0], 0, e[1]))
        self.d = (self.e - self.a).normalized()
        self.L = (self.e - self.a).length
        self.n = self.d.cross(UP)
        self.y0, self.y1 = y0, y1

    def u(self, x, z):
        return (V((x, 0, z)) - self.a).dot(self.d)

    def pt(self, u, y, n=0.0):
        return self.a + self.d * u + UP * y + self.n * n

    def draw(self, b, mat="smoke", holes=(), step=0.24, tone=0.5, wave=0.011, grime=soot, over=0.04):
        """holes: (u0, u1, y0, y1)."""
        surface(b, self.pt(-over, self.y0), self.d, UP, self.L + 2 * over, self.y1 - self.y0, mat, self.n, step,
                [(h[0] + over, h[1] + over, h[2] - self.y0, h[3] - self.y0) for h in holes], wave, grime, tone)


def window(b, w, u, sill, wide, high, depth, splay=0.16, mat="smoke", pane=True):
    """A deep splayed window in wall side w. The hole to leave in the wall is window_hole(...)."""
    iu0, iu1, iy0, iy1 = window_hole(u, sill, wide, high, splay)
    ou0, ou1, oy0, oy1 = u - wide / 2, u + wide / 2, sill, sill + high
    I = [w.pt(iu0, iy0), w.pt(iu1, iy0), w.pt(iu1, iy1), w.pt(iu0, iy1)]
    O = [w.pt(ou0, oy0, -depth), w.pt(ou1, oy0, -depth), w.pt(ou1, oy1, -depth), w.pt(ou0, oy1, -depth)]
    mid = w.pt(u, sill + high / 2, -depth / 2)
    for i in range(4):
        j = (i + 1) % 4
        c = (I[i] + I[j] + O[i] + O[j]) / 4
        for k in range(3):
            f0, f1 = k / 3, (k + 1) / 3
            q = [I[i].lerp(O[i], f0), I[j].lerp(O[j], f0), I[j].lerp(O[j], f1), I[i].lerp(O[i], f1)]
            facing(b, q, mat, mid - c, grime=[soot(p) * (1 - 0.1 * k) for p in q], tone=0.62)
    # the sill board and the lintel
    bar(b, w.pt(iu0 - 0.06, iy0 + 0.0, 0.0), w.pt(iu1 + 0.06, iy0 + 0.0, 0.0), 0.09, 0.045, "plank", 0.008, segs=3, tone=0.4)
    board_y = lambda f: (iy0 + (oy0 - iy0) * f) + 0.012
    for k in range(2):
        f0, f1 = k / 2, (k + 1) / 2 - 0.01
        q = [w.pt(iu0 + (ou0 - iu0) * f0 + 0.01, board_y(f0), -depth * f0), w.pt(iu1 + (ou1 - iu1) * f0 - 0.01, board_y(f0), -depth * f0),
             w.pt(iu1 + (ou1 - iu1) * f1 - 0.01, board_y(f1), -depth * f1), w.pt(iu0 + (ou0 - iu0) * f1 + 0.01, board_y(f1), -depth * f1)]
        facing(b, q, "plank", UP, tone=0.45, grime=0.9)
    bar(b, w.pt(iu0 - 0.16, iy1 + 0.065, -0.03), w.pt(iu1 + 0.16, iy1 + 0.065, -0.03), 0.13, 0.13, "beam", 0.018, segs=6, adze=0.006,
        grime=soot(w.pt(u, iy1)))
    # the frame, two casements and their leading
    fy = depth - 0.04
    facing(b, [w.pt(ou0, oy0, -depth - 0.002), w.pt(ou1, oy0, -depth - 0.002), w.pt(ou1, oy1, -depth - 0.002), w.pt(ou0, oy1, -depth - 0.002)],
           "beam", w.n, grime=0.45, tone=0.35)

    def fp(uu, y, out=0.0):
        return w.pt(uu, y, -fy + out)

    for p, q in (((ou0 - 0.01, oy0 + 0.03), (ou1 + 0.01, oy0 + 0.03)), ((ou0 - 0.01, oy1 - 0.03), (ou1 + 0.01, oy1 - 0.03))):
        bar(b, fp(*p, 0.01), fp(*q, 0.01), 0.06, 0.07, "beam", 0.008, up=w.n, tone=0.45)
    for uu in (ou0 + 0.018, u, ou1 - 0.018):
        bar(b, fp(uu, oy0 - 0.01, 0.01), fp(uu, oy1 + 0.01, 0.01), 0.09 if uu != u else 0.05, 0.065, "beam", 0.008, up=w.n, tone=0.45)
    for a, c in ((ou0 + 0.06, u - 0.025), (u + 0.025, ou1 - 0.06)):
        q = [(a, oy0 + 0.06), (c, oy0 + 0.06), (c, oy1 - 0.06), (a, oy1 - 0.06)]
        if pane:
            facing(b, [fp(uu, y, -0.015) for uu, y in q], "lime", w.n, glow=1.0, tone=0.55)
        else:
            facing(b, [fp(uu, y, -0.015) for uu, y in q], "boards", w.n, tone=0.3, grime=0.6)
        # diamonds of lead
        W, H, s = c - a, high - 0.12, 0.085
        for slope_ in (1, -1):
            k = -H
            while k < W + H:
                # line u = a + k + slope * (y - y0) * 0.75
                pts = []
                for t in (0.0, 1.0):
                    pts.append((k + slope_ * t * H * 0.72, t * H))
                (u0_, v0_), (u1_, v1_) = pts
                lo, hi = 0.0, 1.0
                du = u1_ - u0_
                t0, t1 = sorted(((0 - u0_) / du, (W - u0_) / du))
                lo, hi = max(lo, t0), min(hi, t1)
                if hi - lo > 0.04:
                    bar(b, fp(a + u0_ + du * lo, oy0 + 0.06 + (v1_ - v0_) * lo, -0.009), fp(a + u0_ + du * hi, oy0 + 0.06 + (v1_ - v0_) * hi, -0.009),
                        0.007, 0.006, "iron", 0.0, up=w.n, tone=0.3, ends=(False, False))
                k += s
        bar(b, fp(a - 0.01, oy0 + high * 0.5, 0.0), fp(c + 0.01, oy0 + high * 0.5, 0.0), 0.012, 0.01, "iron", 0.0, up=w.n)
    hoop(b, fp(u - 0.02, sill + high * 0.42, 0.05), 0.018, 0.004, axis=w.n, sides=9)
    EXTRA.setdefault("windows", []).append(dict(centre=[round(v, 3) for v in w.pt(u, sill + high / 2, -fy - 0.015)],
                                                facing=[round(v, 3) for v in w.n], size=[wide - 0.12, high - 0.12]))


def window_hole(u, sill, wide, high, splay=0.16):
    return (u - wide / 2 - splay, u + wide / 2 + splay, sill - splay * 0.75, sill + high + splay * 0.55)


def boards_floor(b, x0, x1, z0, z1, y, cut=(), wave=0.004, lifted=0.0, tone=0.5):
    """Wide boards running along x, each its own width and level, with gaps and nail heads."""
    z = z0
    row = 0
    while z < z1 - 0.02:
        wd = min(b.rng.uniform(0.24, 0.36), z1 - z)
        if z1 - z - wd < 0.12:
            wd = z1 - z
        # the stretches of this row not cut away
        spans = [(x0, x1)]
        for cx0, cx1, cz0, cz1 in cut:
            if z + wd > cz0 + 0.01 and z < cz1 - 0.01:
                spans = [s for a, c in spans for s in ((a, min(c, cx0)), (max(a, cx1), c)) if s[1] - s[0] > 0.02]
        for a, c in spans:
            x = a
            while x < c - 0.02:
                ln = b.rng.uniform(1.6, 3.6)
                e = min(x + ln, c)
                if c - e < 0.5:
                    e = c
                board(b, x, e, z, z + wd, y, wave, tone, b.rng.random() < lifted)
                x = e
        z += wd
        row += 1


def board(b, x0, x1, z0, z1, y, wave, tone, lifted=False):
    n = max(1, int((x1 - x0) / 0.3))
    gap = b.rng.uniform(0.002, 0.005)
    dy = b.rng.uniform(-0.0035, 0.0035)
    end = b.rng.choice((0, 1))
    tn = tone + b.rng.uniform(-0.17, 0.15)
    strip = b.rng.randrange(6)
    voff = b.rng.random()
    xs = [x0 + 0.002 + (x1 - x0 - 0.004) * i / n for i in range(n + 1)]
    zs = [z0 + gap, z0 + gap + 0.008, z1 - gap - 0.008, z1 - gap]
    ys = [-0.006, 0.0, 0.0, -0.006]
    g = b.group()

    def pt(i, j):
        f = i / n
        h = y + dy + noise.noise(V((xs[i] * 1.3, 0, zs[j] * 1.3))) * wave + ys[j]
        if lifted:
            h += 0.014 * max(0.0, (f if end else 1 - f) - 0.6) / 0.4
        return V((xs[i], h, zs[j]))

    def uv(i, j):
        return ((strip + 0.03 + 0.94 * (zs[j] - zs[0]) / max(zs[3] - zs[0], 1e-3)) / 6, xs[i] / 1.8 + voff)

    def gr(i, j):
        p = pt(i, j)
        worn = 0.1 * noise.noise(p * 0.8) - 0.12 * max(0.0, noise.noise(p * 2.7))
        edge = min(p.x - X0, X1 - p.x, p.z - Z0, Z1 - p.z) if y < 1 else min(p.x - UX0, UX1 - p.x, p.z - UZ0, UZ1 - p.z)
        return min(1.0, (0.62 + 0.38 * timber.smooth01(0.02, 0.45, edge)) * (0.93 + worn) * (0.8 if j in (0, 3) else 1.0))

    for i in range(n):
        for j in range(3):
            idx = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            b.face([pt(*k) for k in idx], "floor", uv=[uv(*k) for k in idx], grime=[gr(*k) for k in idx], tone=tn, group=g)
    for i, way in ((0, -1), (n, 1)):
        q = [pt(i, j) for j in range(4)]
        facing(b, q + [V((xs[i], y - 0.03, zs[3])), V((xs[i], y - 0.03, zs[0]))], "floor", (way, 0, 0), tone=tn - 0.1, grime=0.55)
    # nail heads at the ends
    for i in (0, n):
        px = xs[i] + (0.035 if i == 0 else -0.035)
        for pz in (z0 + (z1 - z0) * 0.22, z0 + (z1 - z0) * 0.78):
            h = max(pt(i, 1).y, pt(i, 2).y) + 0.0015
            r = 0.009
            b.face([(px - r, h, pz), (px, h, pz + r), (px + r, h, pz), (px, h, pz - r)], "iron", tone=0.35, grime=0.8)


def flags(b, x0, x1, z0, z1, y, size=0.5):
    """Worn flagstones with dirt between."""
    surface(b, (x0, y - 0.022, z0), (1, 0, 0), (0, 0, 1), x1 - x0, z1 - z0, "rubble", UP, 0.5, wave=0.0,
            grime=lambda p: 0.35, tone=0.3)
    z = z0
    while z < z1 - 0.05:
        d = min(b.rng.uniform(size * 0.75, size * 1.25), z1 - z)
        if z1 - z - d < 0.2:
            d = z1 - z
        x = x0
        while x < x1 - 0.05:
            wd = min(b.rng.uniform(size * 0.7, size * 1.6), x1 - x)
            if x1 - x - wd < 0.2:
                wd = x1 - x
            stone_top(b, x + 0.008, x + wd - 0.008, z + 0.008, z + d - 0.008, y)
            x += wd
        z += d


def stone_top(b, x0, x1, z0, z1, y, mat="flag"):
    """One flagstone: an uneven top with rounded edges and short sides."""
    nx, nz = max(2, int((x1 - x0) / 0.16)), max(2, int((z1 - z0) / 0.16))
    tone = b.tone(0.2)
    lift = b.rng.uniform(-0.004, 0.003)
    g = b.group()
    off = b.off()

    def pt(i, j):
        x = x0 + (x1 - x0) * i / nx
        z = z0 + (z1 - z0) * j / nz
        edge = i in (0, nx) or j in (0, nz)
        k = noise.noise(V((x * 4.0, 0, z * 4.0))) * 0.005
        if edge:
            x += noise.noise(V((x * 9, 1, z * 9))) * 0.018
            z += noise.noise(V((x * 9, 2, z * 9))) * 0.018
        return V((x, y + lift + k - (0.009 if edge else 0.0), z))

    for i in range(nx):
        for j in range(nz):
            idx = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            pts = [pt(*k) for k in idx]
            b.face(pts, mat, uv=[(p.x / 1.5 + off[0], p.z / 1.5 + off[1]) for p in pts],
                   grime=[0.78 if k[0] in (0, nx) or k[1] in (0, nz) else 0.95 - 0.2 * max(0, noise.noise(pt(*k) * 3)) for k in idx],
                   tone=tone, group=g)
    rim = [(i, 0) for i in range(nx + 1)] + [(nx, j) for j in range(1, nz + 1)] + [(i, nz) for i in range(nx - 1, -1, -1)] + \
          [(0, j) for j in range(nz - 1, 0, -1)]
    mid = V(((x0 + x1) / 2, y, (z0 + z1) / 2))
    for a, c in zip(rim, rim[1:] + rim[:1]):
        p, q = pt(*a), pt(*c)
        facing(b, [p, q, q - V((0, 0.022, 0)), p - V((0, 0.022, 0))], mat, (p + q) / 2 - mid, tone=tone - 0.1, grime=0.55)


def stonework(b, o, ud, lu, y0, y1, out, depth, mat="ashlar", course=0.24, grime=1.0, tone=0.5):
    """Courses of dressed blocks: from o along ud, standing `depth` out along `out`."""
    o, ud, out = V(o), V(ud).normalized(), V(out).normalized()
    y = y0
    row = 0
    while y < y1 - 0.02:
        h = min(b.rng.uniform(course * 0.85, course * 1.2), y1 - y)
        if y1 - y - h < 0.1:
            h = y1 - y
        u = 0.0
        while u < lu - 0.02:
            w = min(b.rng.uniform(0.28, 0.55), lu - u)
            if lu - u - w < 0.16:
                w = lu - u
            d = depth + b.rng.uniform(-0.01, 0.01)
            a = o + ud * (u + 0.005) + UP * (y + h / 2)
            e = o + ud * (u + w - 0.005) + UP * (y + h / 2)
            g = grime(a) if callable(grime) else grime
            bar(b, a + out * d / 2, e + out * d / 2, d, h - 0.01, mat, 0.016, up=UP, segs=2, adze=0.007, tone=tone + b.rng.uniform(-0.15, 0.15), grime=g)
            u += w
        y += h
        row += 1


# ---------------------------------------------------------------- the tavern: shell

SEATS = [
    dict(name="t1_back", where="table", pos=[-4.75, FY, 1.76], facing=[0, 0, 1], yaw_deg=0),
    dict(name="t1_front", where="table", pos=[-4.05, FY, 3.02], facing=[0, 0, -1], yaw_deg=180),
    dict(name="t2_back", where="table", pos=[-4.55, FY, -2.32], facing=[0, 0, 1], yaw_deg=0),
    dict(name="t3_east", where="table", pos=[0.40, FY, 1.65], facing=[-1, 0, 0], yaw_deg=-90),
    dict(name="fire_settle", where="fire", pos=[-6.55, FY, 1.22], facing=[0, 0, -1], yaw_deg=180),
    dict(name="fire_stool", where="fire", pos=[-6.45, FY, -1.50], facing=[-0.707, 0, 0.707], yaw_deg=-45),
]


def walls_down(b):
    wins = {"front": [-7.0, -4.75, 0.8, 3.1], "left": [-2.6, 1.9], "back": [2.85, -1.35, -5.75]}
    front = Face((X1, Z1), (X0, Z1), 0.13, CY)
    left = Face((X0, Z1), (X0, Z0), 0.13, CY)
    back = Face((X0, Z0), (X1, Z0), 0.13, CY)
    right = Face((X1, Z0), (X1, Z1), 0.13, CY)
    for w, name, sill, wide, high in ((front, "front", 0.95, 0.95, 0.95), (left, "left", 1.05, 0.8, 0.8), (back, "back", 1.15, 0.6, 0.55)):
        holes = []
        for c in wins[name]:
            u = w.u(c, 0) if name != "left" else w.u(X0, c)
            holes.append(window_hole(u, sill, wide, high, 0.16))
            window(b, w, u, sill, wide, high, 0.36, 0.16)
        if name == "front":
            du0, du1 = w.u(DOOR[1], 0), w.u(DOOR[0], 0)
            holes.append((du0 - 0.06, du1 + 0.06, 0.13, DOOR[3] + 0.05))
        if name == "left":
            holes.append((w.u(X0, 0.75), w.u(X0, -1.45), 0.13, 1.6))  # behind the hearth it is stone
        w.draw(b, holes=holes)
    right.draw(b)
    # the fire wall: blackened blocks
    stonework(b, (X0, 0, -1.45), (0, 0, 1), 2.2, 0.2, 1.62, (1, 0, 0), 0.05, "rubble",
              0.2, grime=lambda p: max(0.24, 0.75 - 0.55 * max(0, 1 - math.hypot(p.z - FIRE[2], (p.y - 0.7) * 0.8) / 1.1)), tone=0.25)
    facing(b, [(X0 - 0.01, 0.13, -1.45), (X0 - 0.01, 0.13, 0.75), (X0 - 0.01, 1.62, 0.75), (X0 - 0.01, 1.62, -1.45)], "rubble", (1, 0, 0),
           grime=0.3, tone=0.2)
    # places where the plaster has fallen off the stone
    for w, u, y, n_ in ((front, 1.1, 0.55, 7), (left, 0.5, 1.9, 5), (back, 11.2, 0.6, 6), (right, 6.6, 0.45, 6)):
        for i in range(n_ * 3):
            a, r = b.rng.random() * TAU, b.rng.random() ** 0.5
            p = w.pt(u + math.cos(a) * r * 0.36, y + math.sin(a) * r * 0.24, -0.012)
            blob(b, p, 0.085 if abs(w.n.z) else 0.035, 0.055, 0.035 if abs(w.n.z) else 0.085, "rubble", 9, 5, 0.2,
                 tone=b.tone(0.2, 0.45), power=0.8, grime=soot(p) * 0.85)
    return front, left, back, right


def dado(b, w, u0, u1, top=1.18):
    """Upright boards with a capping rail."""
    u = u0
    while u < u1 - 0.03:
        wd = min(b.rng.uniform(0.15, 0.24), u1 - u)
        x = u + wd / 2
        h = top - b.rng.uniform(0.0, 0.012)
        p = w.pt(x, FY - 0.02, 0.024)
        bar(b, p, w.pt(x, h, 0.024), wd - 0.006, 0.022, "boards", 0.006, up=w.n, segs=4, tone=b.tone(0.17, 0.42),
            grime=0.75 + 0.15 * b.rng.random())
        for y in (FY + 0.12, h - 0.09):
            q = w.pt(x, y, 0.037)
            lathe(b, q, [(0.009, 0), (0.006, 0.005), (0.0, 0.007)], 6, "iron", axis=w.n, tone=0.35)
        u += wd
    bar(b, w.pt(u0 - 0.02, top + 0.02, 0.035), w.pt(u1 + 0.02, top + 0.02, 0.035), 0.07, 0.05, "beam", 0.012, up=UP, segs=8,
        adze=0.004, grime=0.85)


def ceiling(b):
    # boards seen from below, running east and west
    z = Z0 - 0.1
    while z < Z1 + 0.1:
        wd = min(b.rng.uniform(0.24, 0.36), Z1 + 0.1 - z)
        spans = [(X0 - 0.1, X1 + 0.1)]
        if z + wd <= STAIR_Z1 + 0.001:
            spans = [(X0 - 0.1, STAIR_X1), (WELL_X1, X1 + 0.1)]
        elif z < STAIR_Z1:
            wd = STAIR_Z1 - z
            spans = [(X0 - 0.1, STAIR_X1), (WELL_X1, X1 + 0.1)]
        tn = b.tone(0.18, 0.45)
        strip = b.rng.randrange(9)
        for a, c in spans:
            n = max(1, int((c - a) / 0.3))
            xs = [a + (c - a) * i / n for i in range(n + 1)]
            g = b.group()
            for i in range(n):
                q = [(xs[i], CY, z + 0.004), (xs[i + 1], CY, z + 0.004), (xs[i + 1], CY, z + wd - 0.004), (xs[i], CY, z + wd - 0.004)]
                facing(b, q, "boards", (0, -1, 0), uv=[((strip + (0.04 if p[2] < z + wd / 2 else 0.96)) / 9, p[0] / 2.0) for p in q],
                       tone=tn, grime=[0.6 + 0.08 * noise.noise(V(p)) - 0.25 * max(0, 1 - math.hypot(p[0] + 7.6, p[2]) / 2.6) for p in q], group=g)
        z += wd
    facing(b, [(X0 - 0.2, CY + 0.012, STAIR_Z1), (X1 + 0.2, CY + 0.012, STAIR_Z1), (X1 + 0.2, CY + 0.012, Z1 + 0.2), (X0 - 0.2, CY + 0.012, Z1 + 0.2)],
           "beam", (0, -1, 0), grime=0.3)
    for a, c in ((X0 - 0.2, STAIR_X1), (WELL_X1, X1 + 0.2)):
        facing(b, [(a, CY + 0.012, Z0 - 0.2), (c, CY + 0.012, Z0 - 0.2), (c, CY + 0.012, STAIR_Z1), (a, CY + 0.012, STAIR_Z1)], "beam",
               (0, -1, 0), grime=0.3)
    grime_at = lambda x, z: 0.8 - 0.35 * max(0, 1 - math.hypot(x + 7.6, z) / 2.8)
    # joists
    x = X0 + 0.32
    while x < X1 - 0.1:
        z0 = Z0 - 0.1
        if STAIR_X1 - 0.06 < x < WELL_X1 + 0.06:
            z0 = STAIR_Z1 + 0.10
        for a, c in ((z0, -0.59), (-0.31, Z1 + 0.1)):
            if x < -7.0 and c < 0:
                c = -1.6
            if x < -7.0 and a < 0:
                a = 0.9
            if c - a > 0.2:
                bar(b, (x, CY - 0.075, a), (x, CY - 0.075, c), 0.13, 0.15, "beam", 0.018, segs=max(2, int((c - a) / 0.45)), adze=0.007,
                    grime=grime_at(x, (a + c) / 2), ends=(False, False))
        x += 0.74
    # trimmers round the well, and its sides
    bar(b, (STAIR_X1 - 0.07, CY - 0.07, STAIR_Z1 + 0.07), (WELL_X1 + 0.07, CY - 0.07, STAIR_Z1 + 0.07), 0.14, 0.16, "beam", 0.02, segs=8, adze=0.006)
    for x_ in (STAIR_X1 - 0.07, WELL_X1 + 0.07):
        bar(b, (x_, CY - 0.07, Z0 - 0.05), (x_, CY - 0.07, STAIR_Z1), 0.14, 0.16, "beam", 0.02, segs=3, adze=0.006)
    for a, e in (((STAIR_X1, STAIR_Z1), (WELL_X1, STAIR_Z1)), ((WELL_X1, STAIR_Z1), (WELL_X1, Z0)), ((STAIR_X1, Z0), (STAIR_X1, STAIR_Z1))):
        w = Face(a, e, CY, UY)
        facing(b, [w.pt(0, CY), w.pt(w.L, CY), w.pt(w.L, UY), w.pt(0, UY)], "boards",
               V(((STAIR_X1 + WELL_X1) / 2, CY, (Z0 + STAIR_Z1) / 2)) - w.pt(w.L / 2, CY), tone=0.4, grime=0.75)
    facing(b, [(STAIR_X1, CY - 0.02, Z0), (WELL_X1, CY - 0.02, Z0), (WELL_X1, UY, Z0), (STAIR_X1, UY, Z0)], "boards", (0, 0, 1), tone=0.4, grime=0.7)
    # the great beam on its two posts
    by = 2.55
    bar(b, (-7.25, by, -0.45), (X1 + 0.1, by, -0.45), 0.28, 0.31, "beam", 0.04, segs=36, adze=0.012, sag=0.02, grime=0.8, tone=0.45)
    for px in (-4.4, 0.6):
        blob(b, (px, FY, -0.45), 0.2, 0.07, 0.2, "ashlar", 14, 6, 0.08, power=0.5)
        bar(b, (px, FY + 0.02, -0.45), (px, by - 0.14, -0.45), 0.24, 0.24, "beam", 0.035, up=(0, 0, 1), segs=16, adze=0.01, tone=0.5)
        for s in (-1, 1):
            bar(b, (px + s * 0.09, 1.78, -0.45), (px + s * 0.66, by - 0.11, -0.45), 0.12, 0.14, "beam", 0.02, up=(0, 0, 1), segs=5,
                adze=0.006, sag=0.035 * -s)
            peg(b, (px + s * 0.62, by - 0.2, -0.375), (0, 0, 1))
        peg(b, (px, by - 0.05, -0.3), (0, 0, 1))
        col(b, px - 0.13, px + 0.13, FY, by, -0.58, -0.32)


def peg(b, p, n, r=0.019):
    lathe(b, p, [(r, -0.01), (r * 0.9, 0.014), (r * 0.5, 0.02), (0.0, 0.021)], 8, "plank", axis=n, tone=0.3)


def floor_down(b):
    boards_floor(b, X0, X1, Z0, Z1, FY, cut=((X0 - 1, -6.25, -1.95, 1.0), (2.4, 3.6, -1.9, 2.45)), lifted=0.04)
    facing(b, [(X0 - 0.2, FY - 0.04, Z0 - 0.2), (X1 + 0.2, FY - 0.04, Z0 - 0.2), (X1 + 0.2, FY - 0.04, Z1 + 0.4), (X0 - 0.2, FY - 0.04, Z1 + 0.4)],
           "beam", UP, grime=0.25, tone=0.3)
    flags(b, X0, -6.25, -1.95, 1.0, FY + 0.002, 0.5)
    flags(b, 2.4, 3.6, -1.9, 2.45, FY + 0.002, 0.45)
    # patches nailed over worn places
    for x, z, ln, wd, turn in ((-2.3, 1.9, 0.6, 0.2, 4), (-3.3, -1.0, 0.5, 0.16, 92), (-6.0, -3.0, 0.7, 0.22, -3)):
        with b.at(x, 0, z, turn):
            bar(b, (-ln / 2, FY + 0.004, 0), (ln / 2, FY + 0.004, 0), wd, 0.012, "plank", 0.003, tone=0.55, grime=0.85)
            for sx in (-1, 1):
                for sz in (-1, 1):
                    lathe(b, (sx * (ln / 2 - 0.04), FY + 0.01, sz * wd * 0.32), [(0.01, 0), (0.006, 0.004), (0, 0.005)], 6, "iron", tone=0.35)
    col(b, X0 - 0.5, X1 + 0.5, -0.2, FY, Z0 - 0.5, Z1 + 0.5)


def straw(b):
    """Stalks and crumbs trodden into the boards, thicker by the walls and under tables."""
    spots = [(-4.6, 2.4, 1.4, 0.8, 380), (-4.5, -1.7, 1.4, 0.8, 320), (-0.2, 1.9, 0.8, 1.2, 280), (-6.9, 2.9, 0.8, 0.8, 260),
             (-2.1, 3.4, 0.9, 0.5, 200), (-0.3, -2.2, 0.8, 0.8, 140), (-7.6, -2.6, 0.45, 0.9, 220), (1.4, 0.8, 0.35, 1.8, 150)]

    def stalk(x, z, y):
        a = b.rng.random() * math.pi
        ln, wd = b.rng.uniform(0.04, 0.15), b.rng.uniform(0.0022, 0.004)
        d = V((math.cos(a), 0, math.sin(a))) * ln / 2
        s = V((-d.z, 0, d.x)).normalized() * wd
        m = V((x, y + b.rng.uniform(0.003, 0.008), z))
        bend = V((b.rng.uniform(-0.01, 0.01), 0.003, b.rng.uniform(-0.01, 0.01)))
        tn, gr = b.tone(0.3, 0.45), b.rng.uniform(0.6, 1.0)
        for p, q, r, t in ((m - d, m + bend, 1.0, 1.0), (m + bend, m + d, 1.0, 0.2)):
            facing(b, [p - s * r, p + s * r, q + s * t, q - s * t], "straw", UP, tone=tn, grime=gr)

    for x, z, rx, rz, n in spots:
        for _ in range(n):
            px = min(max(x + b.rng.gauss(0, rx * 0.5), X0 + 0.1), X1 - 0.1)
            pz = min(max(z + b.rng.gauss(0, rz * 0.5), Z0 + 0.1), Z1 - 0.1)
            stalk(px, pz, FY)
    for _ in range(500):
        e = b.rng.random()
        px, pz = b.rng.uniform(X0, 1.6), b.rng.uniform(Z0, Z1)
        if e < 0.6:
            if b.rng.random() < 0.5:
                pz = (Z1 - b.rng.random() ** 2 * 0.4) if b.rng.random() < 0.5 and not -3.0 < px < -1.2 else (Z0 + b.rng.random() ** 2 * 0.4)
            else:
                px = X0 + b.rng.random() ** 2 * 0.4
        stalk(px, pz, FY)
    for _ in range(420):
        x, z = b.rng.choice(spots[:4])[:2]
        x, z = x + b.rng.gauss(0, 0.55), z + b.rng.gauss(0, 0.45)
        r = b.rng.uniform(0.003, 0.009)
        p = [V((x + r, FY + 0.002, z)), V((x - r * 0.5, FY + 0.002, z + r * 0.8)), V((x - r * 0.5, FY + 0.002, z - r * 0.8))]
        tip = V((x, FY + 0.002 + r * 0.8, z))
        for i in range(3):
            facing(b, [p[i], p[(i + 1) % 3], tip], "food", (p[i] + p[(i + 1) % 3]) / 2 - V((x, FY, z)) + UP * 0.01,
                   uv=uv_in(FOOD["crumb"], [(0.2, 0.2), (0.3, 0.2), (0.25, 0.3)]), tone=b.tone(0.2, 0.3), grime=0.8)


# ---------------------------------------------------------------- the hearth


def hearth(b):
    zc = FIRE[2]
    # the raised stone, in dressed blocks
    for z0, z1 in ((-1.45, -0.9), (-0.9, -0.2), (-0.2, 0.3), (0.3, 0.75)):
        stone_top(b, X0 + 0.02, -7.55, z0 + 0.006, z1 - 0.006, FY + 0.12, "ashlar")
        stone_top(b, -7.55, -7.0, z0 + 0.006, z1 - 0.006, FY + 0.12, "ashlar")
    stonework(b, (-7.06, 0, 0.75), (0, 0, -1), 2.2, FY - 0.01, FY + 0.11, (1, 0, 0), 0.07, "ashlar", 0.12, grime=0.55)
    # jambs
    for z0 in (-1.45, 0.45):
        stonework(b, (X0, 0, z0 + 0.15), (1, 0, 0), 0.82, 0.3, 1.55, (0, 0, 1), 0.15, "ashlar", 0.3,
                  grime=lambda p: 0.55 + 0.3 * timber.smooth01(0.4, 1.0, p.y) - 0.2 * timber.smooth01(1.2, 1.55, p.y))
        stonework(b, (X0, 0, z0 + 0.15), (1, 0, 0), 0.82, 0.3, 1.55, (0, 0, -1), 0.15, "ashlar", 0.3, grime=0.55)
        # a corbel on top
        block(b, (X0, 1.5, z0 - 0.02), (-7.15, 1.58, z0 + 0.32), "ashlar", 0.02, grime=0.6)
    # the oak bressumer, carved along its face
    bar(b, (-7.22, 1.72, -1.72), (-7.22, 1.72, 1.02), 0.3, 0.28, "beam", 0.045, segs=18, adze=0.01, tone=0.42, grime=0.75)
    face_x = -7.068
    for y in (1.62, 1.825):
        bar(b, (face_x, y, -1.6), (face_x, y, 0.9), 0.012, 0.016, "beam", 0.004, segs=10, tone=0.3, grime=0.6)
    z = -1.45
    i = 0
    while z < 0.8:
        c = V((face_x - 0.004, 1.722, z))
        if i % 2 == 0:  # a six leaved rosette
            hoop(b, c, 0.062, 0.006, "beam", 18, axis=(1, 0, 0), sect=5, tone=0.36)
            for k in range(6):
                a = TAU * k / 6
                blob(b, c + V((0.004, math.sin(a) * 0.028, math.cos(a) * 0.028)), 0.007, 0.011, 0.024, "beam", 8, 5, 0.0, tone=0.56,
                     axis=(0, math.cos(a), -math.sin(a)))
            lathe(b, c, [(0.012, 0), (0.01, 0.01), (0, 0.013)], 8, "beam", axis=(1, 0, 0), tone=0.5)
        else:  # chip carved diamonds
            for dz, dy in ((0, 0.03), (0, -0.03), (-0.03, 0), (0.03, 0)):
                lathe(b, c + V((0, dy, dz)), [(0.026, 0), (0, 0.012)], 4, "beam", axis=(1, 0, 0), tone=0.55, smooth=False, spin=0.0)
        z += 0.17
        i += 1
    # mantel board
    bar(b, (-7.17, 1.885, -1.76), (-7.17, 1.885, 1.06), 0.36, 0.05, "plank", 0.012, segs=10, tone=0.45, grime=0.8)
    # the hood: plaster over a frame, leaning back to the wall as it rises
    y0, y1 = 1.90, CY
    zz0, zz1, x0_ = -1.65, 0.95, -7.14
    tz0, tz1, x1_ = -1.30, 0.60, -7.45
    P = lambda x, y, z: V((x, y, z))
    hg = lambda p: max(0.3, 0.72 - 0.3 * timber.smooth01(1.9, 2.86, p.y) - 0.18 * max(0, 1 - abs(p.z - zc) / 0.6) - 0.15 * max(0, noise.noise(p * 2.5)))

    def panel_(a, c, d, e, want):
        nu, nv = 14, 6
        g = b.group()
        for i in range(nu):
            for j in range(nv):
                def at(i, j):
                    u, v = i / nu, j / nv
                    p = a.lerp(c, u).lerp(e.lerp(d, u), v)
                    if 0 < i < nu and 0 < j < nv:
                        p += V(want).normalized() * noise.noise(p * 3.0) * 0.012
                    return p
                q = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
                facing(b, q, "smoke", want, uv=[((p.z + p.x) / 2.4, p.y / 2.4) for p in q], grime=[hg(p) for p in q], tone=0.45, group=g)

    panel_(P(x0_, y0, zz0), P(x0_, y0, zz1), P(x1_, y1, tz1), P(x1_, y1, tz0), (1, 0.4, 0))
    panel_(P(X0, y0, zz0), P(x0_, y0, zz0), P(x1_, y1, tz0), P(X0, y1, tz0), (0, 0.2, -1))
    panel_(P(X0, y0, zz1), P(x0_, y0, zz1), P(x1_, y1, tz1), P(X0, y1, tz1), (0, 0.2, 1))
    # beams framing the hood
    for a, c in ((P(x0_, y0, zz0), P(x1_, y1, tz0)), (P(x0_, y0, zz1), P(x1_, y1, tz1))):
        bar(b, a, c, 0.1, 0.07, "beam", 0.014, up=(1, 0, 0), segs=6, adze=0.005, grime=0.6)
    bar(b, P(x0_ - 0.14, 2.45, zz0 + 0.19), P(x0_ - 0.14, 2.45, zz1 - 0.19), 0.08, 0.05, "beam", 0.01, up=(1, 0, 0), segs=8, adze=0.004, grime=0.55)
    # the black throat
    facing(b, [(X0, 1.93, zz0), (x0_, 1.93, zz0), (x0_, 1.93, zz1), (X0, 1.93, zz1)], "coal", (0, -1, 0), grime=0.35, tone=0.25)
    for z_ in (-1.45, 0.75):
        facing(b, [(X0, 1.55, z_), (-7.22, 1.55, z_), (-7.22, 1.93, z_), (X0, 1.93, z_)], "coal", (0, 0, zc - z_), grime=0.35, tone=0.25)
    col(b, X0, -6.98, FY, FY + 0.12, -1.45, 0.75)
    for z0 in (-1.45, 0.45):
        col(b, X0, -7.2, FY, 1.6, z0, z0 + 0.3)
    col(b, X0, -7.0, 1.55, CY, -1.75, 1.05)
    col(b, X0, -7.1, FY, 0.9, -1.15, 0.45)  # the fire itself: keep out
    firing(b)


def firing(b):
    zc = FIRE[2]
    top = FY + 0.12
    # ash
    def ash(i, j, n=12, m=16):
        r = i / n
        q = TAU * j / m
        p = V((FIRE[0] + math.cos(q) * r * 0.36, 0, zc + math.sin(q) * r * 0.46))
        h = (1 - r * r) * 0.055 + noise.noise(p * 14) * 0.012 * (1 - r)
        return V((p.x, top + h - 0.003, p.z))

    g = b.group()
    for i in range(12):
        for j in range(32):
            q = [ash(i, j, 12, 32), ash(i + 1, j, 12, 32), ash(i + 1, j + 1, 12, 32), ash(i, j + 1, 12, 32)]
            if i == 0:
                q = q[:3]
            facing(b, q, "coal" if i < 5 and b.rng.random() < 0.3 else "lime", UP, tone=b.tone(0.12, 0.3), grime=b.rng.uniform(0.45, 0.8), group=g)
    for _ in range(140):
        a, r = b.rng.random() * TAU, b.rng.random() ** 0.7
        p = V((FIRE[0] + math.cos(a) * r * 0.32, top + 0.035, zc + math.sin(a) * r * 0.4))
        blob(b, p, b.rng.uniform(0.01, 0.028), b.rng.uniform(0.006, 0.018), b.rng.uniform(0.01, 0.028), "coal", 6, 4, 0.3)
    # firedogs running back from the room, with knobbed uprights
    for z in (zc - 0.27, zc + 0.27):
        bar(b, (-7.93, top + 0.085, z), (-7.22, top + 0.085, z), 0.028, 0.032, "iron", 0.005, tone=0.3)
        for x in (-7.88, -7.27):
            bar(b, (x, top, z), (x, top + 0.085, z), 0.03, 0.03, "iron", 0.005, up=(1, 0, 0), tone=0.3)
        tube(b, [(-7.22, top, z), (-7.215, top + 0.2, z), (-7.20, top + 0.34, z), (-7.215, top + 0.385, z)], [0.022, 0.018, 0.016, 0.01], 8, "iron", tone=0.3)
        lathe(b, (-7.215, top + 0.38, z), [(0.008, 0), (0.028, 0.022), (0.022, 0.045), (0, 0.055)], 10, "iron", tone=0.35)
        hoop(b, (-7.185, top + 0.3, z), 0.022, 0.006, "iron", 10, axis=(0, 0, 1), sect=4, tone=0.3)
    # three charred logs
    for i, (a, c, r) in enumerate((((-7.66, top + 0.155, zc - 0.42), (-7.62, top + 0.155, zc + 0.40), 0.058),
                                   ((-7.47, top + 0.152, zc - 0.34), (-7.53, top + 0.16, zc + 0.43), 0.05),
                                   ((-7.69, top + 0.23, zc - 0.3), (-7.43, top + 0.215, zc + 0.26), 0.052))):
        a, c = V(a), V(c)
        pts = [a.lerp(c, k / 7) + V((b.rng.uniform(-0.008, 0.008), b.rng.uniform(-0.006, 0.006), 0)) for k in range(8)]
        radii = [r * b.rng.uniform(0.85, 1.12) for _ in pts]
        radii[3 + i % 2] *= 0.72  # burnt through
        tube(b, pts, radii, 11, "coal", tone=0.35, caps=(False, False))
        for p, q, rr, way in ((pts[0], pts[1], radii[0], -1), (pts[-1], pts[-2], radii[-1], 1)):
            lathe(b, p, [(rr, 0), (rr * 0.6, 0.02), (0.0, 0.03)], 11, "beam" if i < 2 else "coal", axis=p - q, tone=0.25, grime=0.55)
        for k in range(16):
            f = b.rng.random()
            p = a.lerp(c, f) + V((b.rng.uniform(-r, r), r * 0.8, 0))
            blob(b, p, 0.018, 0.008, 0.028, "coal" if k % 3 else "lime", 6, 3, 0.3, tone=0.4, grime=0.7)
    # the spit across the front of the dogs, on hooks, with a crank
    y = top + 0.31
    tube(b, [(-7.19, y, zc - 0.62), (-7.19, y, zc + 0.55)], 0.009, 8, "iron", tone=0.55)
    tube(b, [(-7.19, y, zc + 0.55), (-7.19, y - 0.09, zc + 0.56), (-7.19, y - 0.09, zc + 0.66)], 0.008, 6, "iron", tone=0.5)
    lathe(b, (-7.19, y - 0.09, zc + 0.645), [(0.008, 0), (0.017, 0.015), (0.015, 0.075), (0.006, 0.085)], 10, "beam", axis=(0, 0, 1), tone=0.4)
    for z in (zc - 0.1, zc + 0.08):
        tube(b, [(-7.19, y, z), (-7.14, y + 0.035, z), (-7.13, y - 0.01, z)], 0.005, 5, "iron", tone=0.4)
    # the crane: a post on pivots at the back corner, an arm and a brace
    px, pz = -7.88, -1.03
    tube(b, [(px, 0.55, pz), (px, 1.52, pz)], 0.022, 10, "iron", tone=0.3)
    for yy in (0.58, 1.48):
        bar(b, (X0, yy, pz), (px, yy, pz), 0.05, 0.03, "iron", 0.005, tone=0.25)
        hoop(b, (px, yy, pz), 0.028, 0.009, "iron", 10, sect=4, tone=0.25)
    hook = V((-7.55, 1.36, zc))
    arm_end = V((-7.53, 1.36, zc + 0.14))
    bar(b, (px, 1.36, pz), arm_end, 0.022, 0.035, "iron", 0.004, segs=4, tone=0.3)
    bar(b, (px, 0.92, pz), V((px, 1.36, pz)).lerp(arm_end, 0.72), 0.018, 0.022, "iron", 0.004, tone=0.3)
    tube(b, [arm_end, arm_end + V((0.01, 0.05, 0.015)), arm_end + V((0.02, 0.02, 0.05))], 0.008, 5, "iron")
    # pot hook: a sawtooth bar, then the cauldron's bail
    bar(b, hook + V((0, 0.03, 0)), hook + V((0, -0.3, 0)), 0.008, 0.03, "iron", 0.002, up=(0, 0, 1), tone=0.35)
    for k in range(7):
        yy = hook.y - 0.04 - k * 0.034
        bar(b, (hook.x, yy, zc + 0.012), (hook.x, yy + 0.018, zc + 0.03), 0.008, 0.008, "iron", 0.0, tone=0.35)
    rim = 0.99
    bail = [V((hook.x, rim, zc - 0.185)), V((hook.x, rim + 0.075, zc - 0.11)), V((hook.x, rim + 0.095, zc)),
            V((hook.x, rim + 0.075, zc + 0.11)), V((hook.x, rim, zc + 0.185))]
    tube(b, bail, 0.008, 6, "iron", tone=0.3)
    tube(b, [(hook.x, rim + 0.09, zc), (hook.x + 0.0, hook.y - 0.28, zc + 0.015)], 0.006, 5, "iron")
    c = (hook.x, 0.66, zc)
    lathe(b, c, [(0.0, 0.0), (0.08, 0.008), (0.15, 0.05), (0.192, 0.125), (0.19, 0.19), (0.165, 0.26), (0.158, 0.29), (0.185, 0.325),
                 (0.19, 0.338), (0.172, 0.338), (0.148, 0.29), (0.172, 0.2), (0.175, 0.12)], 28, "iron", tone=0.22, grime=0.75)
    facing(b, [(c[0] + math.cos(TAU * k / 28) * 0.166, c[1] + 0.245, c[2] + math.sin(TAU * k / 28) * 0.166) for k in range(28)], "food", UP,
           uv=uv_in(FOOD["stew"], [(0.5 + math.cos(TAU * k / 28) * 0.45, 0.5 + math.sin(TAU * k / 28) * 0.45) for k in range(28)]), tone=0.45)
    for h_ in (0.075, 0.235):
        hoop(b, (c[0], c[1] + h_, c[2]), 0.172 if h_ < 0.1 else 0.18, 0.006, "iron", 28, sect=4, tone=0.35)
    for dz in (-0.19, 0.19):
        hoop(b, (hook.x, rim - 0.005, zc + dz), 0.022, 0.007, "iron", 10, axis=(0, 0, 1), sect=4)
    # the ladle standing in the pot
    tube(b, [(c[0] + 0.02, 0.86, zc + 0.02), (c[0] + 0.14, 1.09, zc + 0.14), (c[0] + 0.155, 1.12, zc + 0.155)], [0.011, 0.01, 0.013], 8, "plank")
    EXTRA["cauldron"] = [c[0], c[1] + 0.245, c[2]]


# ---------------------------------------------------------------- the stair


def stair_line(x):
    """Height of the line through the step edges at x."""
    return FY + RISE + (STAIR_X0 - x) / STAIR_GO * RISE


def stair(b):
    z0, z1 = STAIR_Z0, -3.50
    for i in range(STAIR_N - 1):
        xa = STAIR_X0 - STAIR_GO * i
        y = FY + RISE * (i + 1)
        # tread with a nosing, worn in the middle
        g = b.group()
        zs = [z0, z0 + 0.22, z0 + 0.45, z0 + 0.6, z0 + 0.8, z1 + 0.015]
        wear = [0, 0.002, 0.009, 0.011, 0.004, 0]
        front, back_ = xa + 0.032, xa - STAIR_GO - 0.005
        xs = [back_, front - 0.035, front - 0.008, front]
        drop = [0, 0, 0.005, 0.016]
        tone = b.tone(0.16, 0.52)
        strip = b.rng.randrange(8)
        pt = lambda i_, j_: V((xs[i_], y - drop[i_] - wear[j_] * (1.0 if i_ else 0.4) * (1.6 if i_ == 3 else 1), zs[j_]))
        uv = lambda i_, j_: ((strip + 0.05 + 0.9 * (xs[i_] - back_) / (front - back_)) / 8, zs[j_] / 1.6 + i * 0.37)
        for i_ in range(3):
            for j_ in range(5):
                idx = [(i_, j_), (i_ + 1, j_), (i_ + 1, j_ + 1), (i_, j_ + 1)]
                facing(b, [pt(*k) for k in idx], "plank", UP, uv=[uv(*k) for k in idx], tone=tone + 0.14 * (wear[j_] > 0.005),
                       grime=[0.7 if k[1] in (0, 5) else 0.97 for k in idx], group=g)
        for j_ in range(5):
            a, c = pt(3, j_), pt(3, j_ + 1)
            facing(b, [a, c, c + V((-0.006, -0.028, 0)), a + V((-0.006, -0.028, 0))], "plank", (1, 0, 0), tone=tone, group=g)
        facing(b, [(front - 0.006, y - 0.044, z0), (front - 0.006, y - 0.044, z1), (xa - 0.004, y - 0.044, z1), (xa - 0.004, y - 0.044, z0)],
               "plank", (0, -1, 0), tone=tone - 0.1, grime=0.5)
        facing(b, [(front, y - 0.016, z1 + 0.015), (back_, y, z1 + 0.015), (back_, y - 0.045, z1 + 0.015), (front - 0.006, y - 0.045, z1 + 0.015)],
               "plank", (0, 0, 1), tone=tone - 0.1)
    for i in range(STAIR_N):
        xa = STAIR_X0 - STAIR_GO * i
        y = FY + RISE * (i + 1)
        facing(b, [(xa, y - RISE - 0.005, z0), (xa, y - RISE - 0.005, z1), (xa, y - 0.04, z1), (xa, y - 0.04, z0)], "boards", (1, 0, 0),
               tone=b.tone(0.15, 0.4), grime=[0.55, 0.55, 0.75, 0.75])
    # stringers
    for z in (z0 + 0.03, z1 + 0.035):
        a = V((STAIR_X0 + 0.16, stair_line(STAIR_X0 + 0.16) - 0.19, z))
        e = V((STAIR_X1 - 0.02, stair_line(STAIR_X1 - 0.02) - 0.19, z))
        bar(b, a, e, 0.06, 0.27, "beam", 0.012, segs=22, adze=0.006, grime=0.85)
    # boarded in below, with a cupboard
    door = (-4.55, -3.75)
    x = STAIR_X1
    while x < -2.05 - 0.02:
        wd = b.rng.uniform(0.16, 0.24)
        for d in door:
            if x + 0.02 < d < x + wd:
                wd = d - x
        wd = min(wd, -2.05 - x)
        xm = x + wd / 2
        top = stair_line(xm) - 0.28
        low = FY - 0.01
        if door[0] < xm < door[1]:
            low = FY + 1.22
        if top - low > 0.03:
            bar(b, (xm, low, z1), (xm, top, z1), wd - 0.005, 0.03, "boards", 0.007, up=(0, 0, 1), segs=max(1, int((top - low) / 0.4)),
                tone=b.tone(0.16, 0.45), grime=0.85)
        x += wd
    facing(b, [(STAIR_X1, FY, z1 - 0.02), (-2.05, FY, z1 - 0.02), (-2.05, stair_line(-2.05) - 0.3, z1 - 0.02), (STAIR_X1, stair_line(STAIR_X1) - 0.3, z1 - 0.02)],
           "beam", (0, 0, 1), grime=0.25, tone=0.3)
    # the cupboard door and its frame
    for xm in (door[0] - 0.035, door[1] + 0.035):
        bar(b, (xm, FY, z1 + 0.012), (xm, FY + 1.27, z1 + 0.012), 0.07, 0.05, "beam", 0.01, up=(0, 0, 1), segs=4)
    bar(b, (door[0] - 0.09, FY + 1.265, z1 + 0.012), (door[1] + 0.09, FY + 1.265, z1 + 0.012), 0.08, 0.06, "beam", 0.012, segs=3)
    for k in range(4):
        xa = door[0] + 0.005 + k * 0.1975
        bar(b, (xa + 0.096, FY + 0.03, z1 + 0.006), (xa + 0.096, FY + 1.21, z1 + 0.006), 0.19, 0.028, "boards", 0.007, up=(0, 0, 1), segs=3,
            tone=b.tone(0.14, 0.55))
    for y in (FY + 0.25, FY + 1.0):
        bar(b, (door[0] + 0.01, y, z1 + 0.025), (door[0] + 0.55, y, z1 + 0.025), 0.045, 0.008, "iron", 0.002, up=(0, 0, 1), taper=0.55, tone=0.35)
        for xa in (0.06, 0.25, 0.46):
            lathe(b, (door[0] + xa, y, z1 + 0.029), [(0.009, 0), (0.006, 0.005), (0, 0.007)], 6, "iron", axis=(0, 0, 1), tone=0.45)
        tube(b, [(door[0] - 0.012, y - 0.04, z1 + 0.03), (door[0] - 0.012, y + 0.04, z1 + 0.03)], 0.011, 8, "iron")
    hoop(b, (door[1] - 0.12, FY + 0.68, z1 + 0.042), 0.042, 0.007, "iron", 14, axis=(0, 0, 1), sect=5, tone=0.45)
    lathe(b, (door[1] - 0.12, FY + 0.722, z1 + 0.02), [(0.016, 0), (0.012, 0.014), (0, 0.018)], 8, "iron", axis=(0, 0, 1))
    # the end face by the hearth side, at the top
    x = z0
    while x < z1 - 0.02:
        wd = min(b.rng.uniform(0.16, 0.24), z1 - x)
        bar(b, (STAIR_X1 - 0.02, FY, x + wd / 2), (STAIR_X1 - 0.02, UY - 0.07, x + wd / 2), wd - 0.005, 0.03, "boards", 0.007, up=(1, 0, 0),
            segs=6, tone=b.tone(0.16, 0.45), grime=0.85)
        x += wd
    bar(b, (STAIR_X1 - 0.02, FY, z1 + 0.02), (STAIR_X1 - 0.02, CY, z1 + 0.02), 0.13, 0.13, "beam", 0.02, up=(0, 0, 1), segs=12, adze=0.006)
    # handrail: newels, rail and square balusters
    hz = z1 + 0.04
    for x, top in ((STAIR_X0 + 0.11, FY + 1.18), (STAIR_X1 + 0.02, UY + 1.02)):
        base = FY if x > -3 else stair_line(x) - 0.2
        bar(b, (x, base, hz), (x, top, hz), 0.11, 0.11, "beam", 0.022, up=(0, 0, 1), segs=8, adze=0.004)
        lathe(b, (x, top, hz), [(0.05, 0), (0.066, 0.015), (0.04, 0.04), (0.06, 0.08), (0.045, 0.115), (0, 0.13)], 16, "beam", tone=0.55)
    a = V((STAIR_X0 + 0.11, stair_line(STAIR_X0 + 0.11) + 0.9, hz))
    e = V((STAIR_X1 + 0.02, stair_line(STAIR_X1 + 0.02) + 0.9, hz))
    bar(b, a, e, 0.065, 0.075, "plank", 0.022, segs=24, tone=0.62)
    for i in range(1, STAIR_N - 1):
        x = STAIR_X0 - STAIR_GO * i - 0.08
        bar(b, (x, stair_line(x) - 0.12, hz), (x, stair_line(x) + 0.87, hz), 0.042, 0.042, "beam", 0.008, up=(0, 0, 1), segs=3, tone=b.tone(0.15))
    # one smooth ramp 0.05 over the edges, and the side
    xa = STAIR_X0 + (RISE + 0.05) / RISE * STAIR_GO
    xb = STAIR_X1 + 0.05 / RISE * STAIR_GO
    col_solid(b, [(xa, FY, z0), (xb, UY, z0), (xb, FY - 0.3, z0)], [(xa, FY, z1), (xb, UY, z1), (xb, FY - 0.3, z1)])
    col_solid(b, [(xb, UY, z0), (STAIR_X1 - 0.02, UY, z0), (STAIR_X1 - 0.02, FY, z0), (xb, FY, z0)],
              [(xb, UY, z1), (STAIR_X1 - 0.02, UY, z1), (STAIR_X1 - 0.02, FY, z1), (xb, FY, z1)])
    col_solid(b, [(xa, FY, hz - 0.04), (xb, UY + 0.95, hz - 0.04), (xb, FY, hz - 0.04)], [(xa, FY, hz + 0.05), (xb, UY + 0.95, hz + 0.05), (xb, FY, hz + 0.05)])
    col_solid(b, [(STAIR_X0 + 0.17, FY, hz - 0.06), (STAIR_X0 + 0.17, 1.4, hz - 0.06), (xa - 0.3, 1.4, hz - 0.06), (xa - 0.3, FY, hz - 0.06)],
              [(STAIR_X0 + 0.17, FY, hz + 0.06), (STAIR_X0 + 0.17, 1.4, hz + 0.06), (xa - 0.3, 1.4, hz + 0.06), (xa - 0.3, FY, hz + 0.06)])


# ---------------------------------------------------------------- walls' collision, kitchen partition


def walls_col(b):
    for x0, x1, z0, z1 in ((X0 - 0.45, X0, Z0 - 0.45, Z1 + 0.45), (X1, X1 + 0.45, Z0 - 0.45, Z1 + 0.45),
                           (X0, X1, Z0 - 0.45, Z0), (X0, X1, Z1, Z1 + 0.45)):
        col(b, x0, x1, -0.2, CY, z0, z1)


KX, KZ = 1.9, -1.9  # the kitchen corner


def kitchen(b):
    """A timber framed partition shutting off the back east corner, with its door behind the bar."""
    west = Face((KX, Z0), (KX, KZ), 0.13, CY)    # faces -x
    south = Face((KX, KZ), (X1, KZ), 0.13, CY)   # faces +z
    west.draw(b, tone=0.55)
    door = (south.u(2.2, KZ), south.u(3.05, KZ))
    south.draw(b, holes=[(door[0], door[1], 0.13, FY + 1.92)], tone=0.55)
    for x, z, s in ((KX - 0.02, KZ + 0.02, 0.17), (KX - 0.02, Z0 + 0.06, 0.13), (X1 - 0.05, KZ + 0.02, 0.13)):
        bar(b, (x, FY, z), (x, CY, z), s, s, "beam", 0.022, up=(0, 0, 1), segs=12, adze=0.008)
    for w, spans in ((west, [(0, west.L)]), (south, [(0, south.L)])):
        for a, c in spans:
            bar(b, w.pt(a, CY - 0.08, 0.02), w.pt(c, CY - 0.08, 0.02), 0.06, 0.15, "beam", 0.014, segs=10, adze=0.006)
    bar(b, west.pt(0, 1.32, 0.02), west.pt(west.L, 1.32, 0.02), 0.05, 0.11, "beam", 0.012, segs=10, adze=0.006)
    bar(b, west.pt(1.28, FY, 0.02), west.pt(1.28, CY - 0.1, 0.02), 0.12, 0.05, "beam", 0.012, up=(1, 0, 0), segs=8, adze=0.006)
    bar(b, west.pt(0.1, 1.38, 0.022), west.pt(1.2, CY - 0.18, 0.022), 0.1, 0.04, "beam", 0.01, up=(1, 0, 0), segs=6, adze=0.005, sag=0.04)
    # the door
    for u in (door[0] - 0.06, door[1] + 0.06):
        bar(b, south.pt(u, FY, 0.02), south.pt(u, FY + 1.98, 0.02), 0.12, 0.08, "beam", 0.016, up=(0, 0, 1), segs=8)
    bar(b, south.pt(door[0] - 0.15, FY + 1.99, 0.025), south.pt(door[1] + 0.15, FY + 1.99, 0.025), 0.1, 0.14, "beam", 0.018, segs=5, adze=0.006)
    u = door[0]
    while u < door[1] - 0.01:
        wd = min(0.2125, door[1] - u)
        bar(b, south.pt(u + wd / 2, FY + 0.012, -0.03), south.pt(u + wd / 2, FY + 1.925, -0.03), wd - 0.006, 0.035, "boards", 0.007,
            up=(0, 0, 1), segs=4, tone=b.tone(0.15, 0.4))
        u += wd
    for y in (FY + 0.35, FY + 1.55):
        bar(b, south.pt(door[0] + 0.01, y, -0.008), south.pt(door[1] - 0.18, y, -0.008), 0.05, 0.009, "iron", 0.002, up=(0, 0, 1), taper=0.5)
    hoop(b, south.pt(door[1] - 0.12, FY + 1.0, 0.0), 0.045, 0.008, "iron", 14, axis=(0, 0, 1), sect=5)
    col(b, KX - 0.08, KX + 0.02, FY, CY, Z0, KZ)
    col(b, KX - 0.08, X1, FY, CY, KZ - 0.1, KZ + 0.01)
    return west, south


# ---------------------------------------------------------------- the bar

BAR_TOP = FY + 1.05


def counter(b):
    x0, x1, z0, z1 = 1.78, 2.34, -0.98, 2.62
    # framing posts, rails and panels on the drinkers' side
    zs = [z0 + 0.05, z0 + 0.98, z0 + 1.9, z0 + 2.82, z1 - 0.05]
    for z in zs:
        bar(b, (x0 + 0.02, FY, z), (x0 + 0.02, BAR_TOP - 0.07, z), 0.11, 0.09, "beam", 0.016, up=(1, 0, 0), segs=5, adze=0.004)
    for y, h in ((FY + 0.09, 0.14), (BAR_TOP - 0.14, 0.13)):
        bar(b, (x0 + 0.04, y, z0), (x0 + 0.04, y, z1), 0.06, h, "beam", 0.012, segs=16, adze=0.004)
    z = z0
    while z < z1 - 0.02:
        wd = min(b.rng.uniform(0.17, 0.26), z1 - z)
        bar(b, (x0 + 0.075, FY, z + wd / 2), (x0 + 0.075, BAR_TOP - 0.08, z + wd / 2), 0.03, wd - 0.005, "boards", 0.006, up=(0, 0, 1),
            segs=4, tone=b.tone(0.16, 0.45), grime=0.9)
        z += wd
    # the north end, and a shelf under the top on the innkeeper's side
    x = x0 + 0.08
    while x < x1 - 0.06:
        wd = min(0.2, x1 - 0.04 - x)
        bar(b, (x + wd / 2, FY, z0 + 0.02), (x + wd / 2, BAR_TOP - 0.08, z0 + 0.02), wd - 0.005, 0.03, "boards", 0.006, up=(0, 0, 1), segs=3,
            tone=b.tone(0.15, 0.45))
        x += wd
    for y in (FY + 0.35, FY + 0.7):
        bar(b, (x1 - 0.14, y, z0 + 0.05), (x1 - 0.14, y, z1 - 0.1), 0.28, 0.035, "plank", 0.008, segs=10, tone=0.4, grime=0.75)
    for z in zs[1:-1]:
        bar(b, (x1 - 0.03, FY, z), (x1 - 0.03, BAR_TOP - 0.07, z), 0.07, 0.07, "beam", 0.012, up=(1, 0, 0), segs=3)
    # the top: two thick planks, the drinkers' edge rounded by elbows
    for xa, xc, c in ((x0 - 0.11, x0 + 0.27, 0.025), (x0 + 0.275, x1 + 0.08, 0.01)):
        bar(b, ((xa + xc) / 2, BAR_TOP - 0.037, z0 - 0.06), ((xa + xc) / 2, BAR_TOP - 0.037, z1 + 0.04), xc - xa, 0.074, "plank", c,
            segs=44, adze=0.003, tone=0.4, grime=stains)
    for z in (z0 + 0.02, z0 + 2.0, z1 - 0.02):
        bar(b, (x0 - 0.02, BAR_TOP - 0.3, z), (x0 - 0.09, BAR_TOP - 0.08, z), 0.05, 0.06, "beam", 0.01, up=(1, 0, 0))
    # a foot rail
    tube(b, [(x0 - 0.06, FY + 0.16, z0 + 0.1), (x0 - 0.06, FY + 0.16, z1 - 0.1)], 0.028, 10, "beam", tone=0.65)
    for z in zs:
        bar(b, (x0 - 0.01, FY + 0.16, z), (x0 - 0.09, FY + 0.16, z), 0.05, 0.05, "beam", 0.01)
    # the return to the east wall
    zr = z1 - 0.02
    x = x1
    while x < X1 - 0.02:
        wd = min(b.rng.uniform(0.17, 0.25), X1 - x)
        bar(b, (x + wd / 2, FY, zr), (x + wd / 2, BAR_TOP - 0.08, zr), wd - 0.005, 0.03, "boards", 0.006, up=(0, 0, 1), segs=4,
            tone=b.tone(0.16, 0.45), grime=0.9)
        x += wd
    for y, h in ((FY + 0.09, 0.13), (BAR_TOP - 0.14, 0.12)):
        bar(b, (x0, y, zr + 0.03), (X1, y, zr + 0.03), h, 0.04, "beam", 0.01, up=(0, 0, 1), segs=10, adze=0.003)
    bar(b, (x1 + 0.0, BAR_TOP - 0.04, z1 - 0.16), (X1, BAR_TOP - 0.04, z1 - 0.16), 0.42, 0.068, "plank", 0.016, segs=20, adze=0.003,
        tone=0.4, grime=stains)
    col(b, x0 - 0.1, x1 + 0.06, FY, BAR_TOP, z0 - 0.05, z1 + 0.05)
    col(b, x1, X1, FY, BAR_TOP, z1 - 0.38, z1 + 0.05)


def cask(b, c, r, ln, axis=(-1, 0, 0), tap=True, tone=None):
    """A barrel on its side, its head towards `axis`: staves, hoops, a sunk head and a tap."""
    c, axis = V(c), V(axis).normalized()
    tone = b.tone(0.14, 0.45) if tone is None else tone
    base = c - axis * ln / 2
    rad = lambda f: r * (0.83 + 0.17 * math.sin(math.pi * (0.04 + 0.92 * f)))
    fs = [0, 0.07, 0.2, 0.35, 0.5, 0.65, 0.8, 0.93, 1.0]
    staves = 20
    e1 = V((0, 1, 0)) if abs(axis.y) < 0.9 else V((1, 0, 0))
    e1 = (e1 - axis * axis.dot(e1)).normalized()
    e2 = axis.cross(e1)
    P = lambda f, a, rr: base + axis * f * ln + (e1 * math.cos(a) + e2 * math.sin(a)) * rr
    for k in range(staves):
        a0, a1 = TAU * k / staves + 0.012, TAU * (k + 1) / staves - 0.012
        tn = tone + b.rng.uniform(-0.12, 0.12)
        strip = b.rng.randrange(9)
        g = b.group()
        for f0, f1 in zip(fs, fs[1:]):
            q = [P(f0, a0, rad(f0)), P(f0, a1, rad(f0)), P(f1, a1, rad(f1)), P(f1, a0, rad(f1))]
            am = (a0 + a1) / 2
            facing(b, q, "boards", e1 * math.cos(am) + e2 * math.sin(am),
                   uv=[((strip + 0.1) / 9, f0 * ln / 2), ((strip + 0.9) / 9, f0 * ln / 2), ((strip + 0.9) / 9, f1 * ln / 2), ((strip + 0.1) / 9, f1 * ln / 2)],
                   tone=tn, group=g)
        for f, way in ((0, -1), (1, 1)):
            f_in = 0.035 if f == 0 else 0.965
            q = [P(f, a0, rad(f)), P(f, a1, rad(f)), P(f, a1, rad(f) - 0.028), P(f, a0, rad(f) - 0.028)]
            facing(b, q, "plank", axis * way, tone=tn + 0.1)
            q = [P(f, a0, rad(f) - 0.028), P(f, a1, rad(f) - 0.028), P(f_in, a1, rad(f) - 0.03), P(f_in, a0, rad(f) - 0.03)]
            am = (a0 + a1) / 2
            facing(b, q, "boards", -(e1 * math.cos(am) + e2 * math.sin(am)), tone=tn - 0.1, grime=0.6)
    for f, way in ((0.035, -1), (0.965, 1)):
        rr = rad(0) - 0.022
        facing(b, [P(f, TAU * k / staves, rr) for k in range(staves)], "plank", axis * way,
               uv=[(math.cos(TAU * k / staves) * rr / 1.6, math.sin(TAU * k / staves) * rr / 1.6) for k in range(staves)], tone=tone - 0.05)
        facing(b, [P(f - way * 0.01, TAU * k / staves, rr + 0.012) for k in range(staves)], "beam", axis * way, grime=0.3)
    for f in (0.05, 0.16, 0.34, 0.66, 0.84, 0.95):
        g = b.group()
        for k in range(staves):
            a0, a1 = TAU * k / staves, TAU * (k + 1) / staves
            h = 0.022
            am = (a0 + a1) / 2
            out = e1 * math.cos(am) + e2 * math.sin(am)
            f0, f1 = f - h / ln, f + h / ln
            q = [P(f0, a0, rad(f0) + 0.008), P(f0, a1, rad(f0) + 0.008), P(f1, a1, rad(f1) + 0.008), P(f1, a0, rad(f1) + 0.008)]
            facing(b, q, "iron" if f in (0.05, 0.95, 0.34, 0.66) else "plank", out, tone=0.4, group=g)
            for fa, way in ((f0, -1), (f1, 1)):
                facing(b, [P(fa, a0, rad(fa)), P(fa, a1, rad(fa)), P(fa, a1, rad(fa) + 0.008), P(fa, a0, rad(fa) + 0.008)], "iron", axis * way,
                       tone=0.35)
    if tap:
        p = c + axis * (ln / 2 - 0.035) - e1 * r * 0.55
        lathe(b, p, [(0.028, 0), (0.024, 0.03), (0.018, 0.05), (0.018, 0.1), (0.022, 0.11), (0.0, 0.115)], 12, "plank", axis=axis, tone=0.35)
        q = p + axis * 0.085
        lathe(b, q, [(0.012, 0), (0.012, 0.05)], 8, "plank", axis=(0, 1, 0), tone=0.3, cap1=True)
        bar(b, q + V((0, 0.055, -0.032)), q + V((0, 0.055, 0.032)), 0.018, 0.012, "plank", 0.004, tone=0.3)
        tube(b, [p + axis * 0.095, p + axis * 0.1 + V((0, -0.035, 0)), p + axis * 0.1 + V((0, -0.05, 0))], 0.01, 8, "plank", tone=0.3)


def stillage(b):
    """Casks on two rails along the east wall."""
    zs = [-1.33, -0.47, 0.39, 1.25, 2.04]
    ry = FY + 0.34
    for x in (3.72, 4.24):
        bar(b, (x, ry, -1.8), (x, ry, 2.45), 0.11, 0.11, "beam", 0.018, segs=18, adze=0.006)
        for z in (-1.7, -0.05, 1.65, 2.35):
            bar(b, (x, FY, z), (x, ry - 0.05, z), 0.14, 0.12, "beam", 0.02, up=(0, 0, 1))
    for i, z in enumerate(zs):
        r = [0.34, 0.33, 0.35, 0.32, 0.33][i]
        cy = ry + 0.055 + r * 0.93
        cask(b, (3.98, cy, z), r, 0.74, tap=i in (1, 2, 3))
        for x in (3.72, 4.24):
            for s in (-1, 1):
                bar(b, (x, ry + 0.06, z + s * r * 0.62), (x, ry + 0.11, z + s * r * 0.45), 0.1, 0.05, "beam", 0.01, up=(0, 0, 1), tone=0.3)
    for z in (-0.9, 1.65):
        cask(b, (4.08, ry + 0.79, z), 0.19, 0.46, tap=False)
    col(b, 3.55, X1, FY, FY + 1.15, -1.8, 2.45)


def stool_round(b, x, z, r=0.17, h=0.46, turn=0.0, legs=3, y=FY):
    with b.at(x, y, z, turn):
        lathe(b, (0, h - 0.055, 0), [(0, 0.0), (r * 0.92, 0.0), (r, 0.015), (r, 0.042), (r * 0.94, 0.055), (r * 0.5, 0.05), (0, 0.048)],
              20, "plank", rough=0.02, tone=b.tone(0.15, 0.55))
        for i in range(legs):
            a = TAU * i / legs + 0.4
            top = V((math.cos(a) * r * 0.55, h - 0.04, math.sin(a) * r * 0.55))
            foot = V((math.cos(a) * r * 1.02, 0, math.sin(a) * r * 1.02))
            tube(b, [foot, foot.lerp(top, 0.12), foot.lerp(top, 0.55), foot.lerp(top, 0.82), top], [0.019, 0.025, 0.02, 0.028, 0.022], 9, "beam")
    col(b, x - r, x + r, y, y + h, z - r, z + r)


def bench(b, x, z, ln, turn=0.0, kind=0, seat=0.46):
    """Three sorts: a plank on splayed pegs, a split log, a plank on board ends with a stretcher."""
    with b.at(x, FY, z, turn):
        if kind == 1:
            bar(b, (-ln / 2, seat - 0.05, 0), (ln / 2, seat - 0.05, 0), 0.3, 0.1, "beam", 0.04, segs=12, adze=0.01, tone=0.58)
        else:
            bar(b, (-ln / 2, seat - 0.026, 0), (ln / 2, seat - 0.026, 0), 0.28, 0.052, "plank", 0.012, segs=12, adze=0.002, tone=b.tone(0.12, 0.55))
        for s in (-1, 1):
            u = s * (ln / 2 - 0.17)
            if kind == 2:
                bar(b, (u, 0, 0), (u, seat - 0.05, 0), 0.24, 0.045, "boards", 0.01, up=(1, 0, 0), taper=0.85, segs=2)
            else:
                for t in (-1, 1):
                    top = V((u, seat - 0.04, t * 0.07))
                    foot = V((u + s * 0.07, 0, t * 0.15))
                    tube(b, [foot, foot.lerp(top, 0.5), top], [0.024, 0.027, 0.03], 8, "beam")
                    lathe(b, (top.x, seat - 0.001 if kind == 1 else seat - 0.002, top.z), [(0.027, 0), (0.02, 0.004), (0, 0.005)], 8, "beam", tone=0.3)
        if kind == 2:
            bar(b, (-ln / 2 + 0.12, 0.17, 0), (ln / 2 - 0.12, 0.17, 0), 0.04, 0.09, "beam", 0.008, segs=4)
            for s in (-1, 1):
                bar(b, (s * (ln / 2 - 0.13), 0.13, 0), (s * (ln / 2 - 0.13), 0.21, 0), 0.02, 0.035, "plank", 0.004, up=(1, 0, 0))
        hx, hz = (ln / 2, 0.15) if int(turn) % 180 == 0 else (0.15, ln / 2)
    col(b, x - hx, x + hx, FY, FY + seat, z - hz, z + hz)


def build_tap(b):
    walls_down(b)
    floor_down(b)
    ceiling(b)
    walls_col(b)
    hearth(b)
    stair(b)
    west, south = kitchen(b)
    counter(b)
    stillage(b)
    furnish(b, west, south)


# ---------------------------------------------------------------- making the kits


def shade(faces, noao):
    """Darken the corners: rays from every corner of every face into what is round it."""
    if noao:
        return faces
    verts, polys = [], []
    for pts, *_ in faces:
        polys.append(list(range(len(verts), len(verts) + len(pts))))
        verts.extend(pts)
    tree = BVHTree.FromPolygons(verts, polys)
    rng = random.Random(5)
    dirs = []
    for i in range(18):
        r, q = math.sqrt((i + 0.5) / 18), i * 2.39996
        dirs.append(V((r * math.cos(q), r * math.sin(q), math.sqrt(max(0.0, 1 - r * r)))))
    cache = {}
    reach = 0.55
    out = []
    for pts, uv, nrm, cols, mat, group in faces:
        n = V((0, 0, 0))
        for i in range(len(pts)):
            a, c = pts[i], pts[(i + 1) % len(pts)]
            n += V(((a.y - c.y) * (a.z + c.z), (a.z - c.z) * (a.x + c.x), (a.x - c.x) * (a.y + c.y)))
        if n.length < 1e-10:
            continue
        n.normalize()
        mid = sum(pts, V((0, 0, 0))) / len(pts)
        cols = list(cols)
        for i, p in enumerate(pts):
            if cols[i][3] > 0:
                continue
            q = p.lerp(mid, min(0.3, 0.015 / max((mid - p).length, 1e-4))) + n * 0.004
            key = (round(q.x, 2), round(q.y, 2), round(q.z, 2), round(n.x, 1), round(n.y, 1), round(n.z, 1))
            occ = cache.get(key)
            if occ is None:
                t = n.orthogonal().normalized()
                s = n.cross(t)
                occ = 0.0
                for d in dirs:
                    hit = tree.ray_cast(q, t * d.x + s * d.y + n * d.z, reach)
                    if hit[0] is not None:
                        occ += 1 - 0.6 * hit[3] / reach
                occ = cache[key] = occ / len(dirs)
            r, g, t_, a = cols[i]
            cols[i] = (max(0.22, r * (1 - 0.62 * max(0.0, occ - 0.08))), g, t_, a)
        out.append((pts, uv, nrm, cols, mat, group))
    return out


def export(name, fn, noao):
    clear_scene()
    b = Builder(0, seed=sum(map(ord, name)))
    b.foot = False
    fn(b)
    faces = shade(b.faces, noao)
    ob = make_object(name + "_LOD0", faces, 0.0)
    verts, polys = [], []
    for q in b.col:
        polys.append(list(range(len(verts), len(verts) + len(q))))
        verts.extend((p.x, -p.z, p.y) for p in q)
    me = bpy.data.meshes.new(name + "_COL")
    me.from_pydata(verts, [], polys)
    c = bpy.data.objects.new(name + "_COL", me)
    bpy.context.scene.collection.objects.link(c)
    Path("kits").mkdir(exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=f"kits/{name}.glb", export_format="GLB", export_image_format="NONE", export_normals=True,
        export_texcoords=True, export_tangents=False, export_apply=True, export_yup=True,
        export_vertex_color="ACTIVE", export_materials="EXPORT")
    mats = {}
    for f in faces:
        mats[f[4]] = mats.get(f[4], 0) + len(f[0]) - 2
    print(f"{name}: LOD0 {triangles(ob)}  COL {triangles(c)}  {dict(sorted(mats.items(), key=lambda kv: -kv[1]))}", flush=True)


def write_places(done):
    old = json.loads(PLACES.read_text()) if PLACES.exists() else {}
    # a floor not built this time keeps its flames
    keep = [f for f in old.get("flames", []) if ("up" if f[1] > CY else "tap") not in done]
    flames = keep + FLAMES
    data = dict(
        note="Kit coordinates (glTF): x right, y up, +z to the front door. yaw_deg: about +y, 0 faces +z, 90 faces +x.",
        floor_y=FY, floor_y_at_door=FY, upper_floor_y=UY, ceiling_y=[CY, TY],
        door=dict(centre_x=-2.1, width=1.6, sill_y=FY, leaf_face_z=4.22, ring=[-1.93, 1.15, 4.185], ring_facing=[0, 0, -1],
                  opening_leaf="east (x > -2.1)"),
        fire=list(FIRE), fire_note="middle of the ash bed and logs; no flames are modelled",
        stair=dict(foot=[STAIR_X0, FY, -4.0], top=[round(STAIR_X1, 3), UY, -4.0], risers=STAIR_N, rise=round(RISE, 4), going=STAIR_GO,
                   width=1.05, climbs_towards="-x"),
        seats=SEATS, seat_height_above_floor=0.46, innkeeper=dict(pos=[2.90, FY, 0.55], facing=[-1, 0, 0], yaw_deg=-90),
        flames=flames,
        windows=old.get("windows", []) if "tap" not in done or "up" not in done else [],
    )
    seen = {tuple(w["centre"]): w for w in data["windows"] + EXTRA.get("windows", [])}
    data["windows"] = list(seen.values())
    PLACES.parent.mkdir(parents=True, exist_ok=True)
    PLACES.write_text(json.dumps(data, indent=1))


# ---------------------------------------------------------------- small things


def flame(b, p):
    q = b.m @ V(p)
    FLAMES.append([round(q.x, 3), round(q.y, 3), round(q.z, 3)])


def candle(b, x, y, z, h=0.11, r=0.015, dish="dish"):
    """A candle and what holds it. The wick tip is noted; no flame is modelled."""
    if dish == "dish":
        lathe(b, (x, y, z), [(0, 0.004), (0.045, 0.004), (0.062, 0.016), (0.07, 0.022), (0.066, 0.025), (0.052, 0.015), (0.02, 0.011), (0, 0.011)],
              20, "pot" if b.rng.random() < 0.5 else "pewter", cap0=False)
        hoop(b, (x + 0.072, y + 0.018, z), 0.018, 0.005, "pewter", 10, axis=(0, 0, 1), sect=5)
        base = y + 0.011
    elif dish == "stick":
        lathe(b, (x, y, z), [(0.052, 0), (0.05, 0.008), (0.02, 0.02), (0.01, 0.04), (0.018, 0.06), (0.009, 0.08), (0.009, 0.12), (0.024, 0.132),
                             (0.022, 0.14), (0.012, 0.138)], 16, "pewter", cap0=True)
        base = y + 0.137
    else:
        base = y
    top = base + h
    lathe(b, (x, base, z), [(r * 1.5, 0), (r * 1.05, 0.006), (r, 0.012), (r * 0.97, h * 0.55), (r, h - 0.008), (r * 0.82, h), (r * 0.35, h - 0.005),
                            (0, h - 0.006)], 12, "wax", rough=0.06, tone=b.tone(0.1, 0.55))
    for i in range(b.rng.randrange(2, 5)):  # runs of wax
        a = b.rng.random() * TAU
        ln = b.rng.uniform(0.02, h * 0.7)
        c, s = math.cos(a) * r * 1.0, math.sin(a) * r * 1.0
        tube(b, [(x + c * 0.9, top - 0.002, z + s * 0.9), (x + c * 1.08, top - ln * 0.5, z + s * 1.08), (x + c * 1.1, top - ln, z + s * 1.1)],
             [0.002, 0.003, 0.0038], 5, "wax", caps=(False, True))
    tube(b, [(x, top - 0.008, z), (x + 0.001, top + 0.004, z), (x + 0.004, top + 0.009, z)], [0.0016, 0.0016, 0.001], 4, "coal", tone=0.15)
    flame(b, (x + 0.004, top + 0.009, z))


def rushlight(b, x, y, z, turn=0.0):
    with b.at(x, y, z, turn):
        lathe(b, (0, 0, 0), [(0.055, 0), (0.05, 0.045), (0.035, 0.055)], 10, "beam", cap0=False, cap1=True, smooth=False)
        tube(b, [(0, 0.05, 0), (0, 0.2, 0)], 0.006, 8, "iron", tone=0.25)
        for s in (-1, 1):
            tube(b, [(s * 0.004, 0.2, 0), (s * 0.012, 0.235, 0)], 0.004, 6, "iron", tone=0.25)
        tube(b, [(-0.07, 0.185, 0), (0.0, 0.222, 0), (0.085, 0.265, 0.004)], [0.0035, 0.0035, 0.003], 6, "wax", tone=0.7)
        tube(b, [(0.085, 0.265, 0.004), (0.096, 0.271, 0.005)], 0.0028, 5, "coal", tone=0.2)
        flame(b, (0.096, 0.272, 0.005))


def mug(b, x, y, z, turn=None, kind=None):
    turn = b.rng.uniform(0, 360) if turn is None else turn
    kind = b.rng.randrange(3) if kind is None else kind
    k = b.rng.uniform(0.9, 1.12)
    with b.at(x, y, z, turn):
        if kind == 0:  # a bellied earthen mug
            lathe(b, (0, 0, 0), [(0, 0.002), (0.034, 0), (0.042, 0.008), (0.05, 0.038), (0.047, 0.066), (0.038, 0.088), (0.043, 0.108 * k),
                                 (0.0385, 0.11 * k), (0.033, 0.088), (0.042, 0.04), (0.0, 0.016)], 20, "pot", tone=b.tone(0.25))
            hand = [(0.04, 0.092), (0.066, 0.095), (0.078, 0.07), (0.072, 0.042), (0.048, 0.028)]
            mat = "pot"
        elif kind == 1:  # a straight one
            lathe(b, (0, 0, 0), [(0, 0.002), (0.04, 0), (0.044, 0.006), (0.041, 0.05), (0.0405, 0.112 * k), (0.043, 0.118 * k), (0.037, 0.119 * k),
                                 (0.035, 0.05), (0.0, 0.014)], 18, "pot", tone=b.tone(0.25))
            hand = [(0.04, 0.095), (0.064, 0.09), (0.07, 0.062), (0.06, 0.036), (0.041, 0.028)]
            mat = "pot"
        else:  # a stave built tankard with two bands
            lathe(b, (0, 0, 0), [(0, 0.003), (0.05, 0), (0.044, 0.13 * k), (0.037, 0.13 * k), (0.041, 0.018), (0, 0.018)], 16, "plank",
                  smooth=False, tone=b.tone(0.2, 0.55))
            for h, r in ((0.02, 0.0505), (0.1 * k, 0.0462)):
                lathe(b, (0, 0, 0), [(r, h - 0.006), (r + 0.0025, h), (r - 0.001, h + 0.006)], 16, "iron", tone=0.3)
            hand = [(0.044, 0.105), (0.07, 0.1), (0.076, 0.065), (0.068, 0.04), (0.048, 0.034)]
            mat = "plank"
        tube(b, [(px, py, 0) for px, py in hand], 0.008, 7, mat, caps=(False, False), squash=1.0)
        if b.rng.random() < 0.5:  # something left in it
            lathe(b, (0, 0, 0), [(0.0, 0.052), (0.037, 0.052)], 16, "food", uv=FOOD["sausage"], tone=0.3)


def jug(b, x, y, z, turn=None, s=1.0):
    turn = b.rng.uniform(0, 360) if turn is None else turn
    with b.at(x, y, z, turn):
        prof = [(0, 0.003), (0.052, 0), (0.063, 0.012), (0.092, 0.07), (0.096, 0.115), (0.078, 0.17), (0.042, 0.21), (0.038, 0.24),
                (0.052, 0.272), (0.046, 0.275), (0.031, 0.245), (0.034, 0.21), (0.0, 0.19)]
        lathe(b, (0, 0, 0), [(r * s, h * s) for r, h in prof], 24, "pot", tone=b.tone(0.25))
        blob(b, (-0.047 * s, 0.264 * s, 0), 0.024 * s, 0.012 * s, 0.018 * s, "pot", 8, 4, 0.0)
        tube(b, [(px * s, py * s, 0) for px, py in ((0.045, 0.255), (0.095, 0.245), (0.115, 0.19), (0.11, 0.14), (0.087, 0.11))], 0.012 * s, 9, "pot",
             caps=(False, False))


def plate(b, x, y, z, r=0.115, mat="pewter", axis=(0, 1, 0)):
    k = r / 0.115
    lathe(b, (x, y, z), [(0, 0.004), (0.07 * k, 0.003), (0.092 * k, 0.012), (r, 0.015), (r - 0.001, 0.019), (0.088 * k, 0.017), (0.068 * k, 0.009),
                         (0, 0.009)], 28, mat, axis=axis)


def trencher(b, x, y, z, turn=0.0, square=False):
    with b.at(x, y, z, turn):
        if square:
            bar(b, (-0.12, 0.011, 0), (0.12, 0.011, 0), 0.19, 0.022, "plank", 0.006, segs=3, tone=b.tone(0.15, 0.62))
            hoop(b, (0.015, 0.0222, 0), 0.062, 0.0016, "coal", 20, sect=4, tone=0.5)
        else:
            lathe(b, (0, 0, 0), [(0, 0.001), (0.11, 0), (0.122, 0.012), (0.118, 0.022), (0.092, 0.018), (0.06, 0.014), (0, 0.015)], 24, "plank",
                  tone=b.tone(0.15, 0.62))


def loaf(b, x, y, z, r=0.085, turn=0.0, long=1.0):
    with b.at(x, y, z, turn):
        blob(b, (0, r * 0.5, 0), r * long, r * 0.64, r, "food", 20, 11, 0.07, flat=0.6, patch="crust", power=0.85, freq=16)


def cut_bread(b, x, y, z, turn=0.0):
    """A heel of loaf with its cut face, and two slices."""
    with b.at(x, y, z, turn):
        n = 16
        rim = [V((0.0, 0.048 + math.sin(TAU * i / n) * (0.052 if math.sin(TAU * i / n) > 0 else 0.046), math.cos(TAU * i / n) * 0.075)) for i in range(n)]
        g = b.group()
        rings = [[V((p.x - 0.11 * f, 0.048 + (p.y - 0.048) * math.sqrt(1 - f * f * 0.92), p.z * math.sqrt(1 - f * f * 0.92))) for p in rim]
                 for f in (0, 0.35, 0.65, 0.88, 1.0)]
        for r in range(4):
            for i in range(n):
                j = (i + 1) % n
                q = [rings[r][i], rings[r][j], rings[r + 1][j], rings[r + 1][i]]
                mid = sum(q, V((0, 0, 0))) / 4
                facing(b, q, "food", mid - V((-0.03, 0.048, 0)), uv=uv_in(FOOD["crust"], [(i / n, r / 4), ((i + 1) / n, r / 4), ((i + 1) / n, (r + 1) / 4),
                                                                                       (i / n, (r + 1) / 4)]), group=g)
        facing(b, rings[4], "food", (-1, 0, 0), uv=uv_in(FOOD["crust"], [(0.5 + p.z * 5, p.y * 8) for p in rings[4]]))
        facing(b, rim, "food", (1, 0, 0), uv=uv_in(FOOD["crumb"], [(0.5 + p.z / 0.16, p.y / 0.11) for p in rim]))
        for k, (dx, tilt) in enumerate(((0.075, 0.3), (0.125, -0.2))):
            with b.at(dx, 0, 0.02 * k, tilt * 60):
                face_ = [V((p.z * 0.9, 0.012 + 0.002 * k, p.y - 0.048)) for p in rim]
                facing(b, face_, "food", UP, uv=uv_in(FOOD["crumb"], [(0.5 + p.x / 0.16, 0.5 + p.z / 0.12) for p in face_]))
                for i in range(n):
                    p, q = face_[i], face_[(i + 1) % n]
                    facing(b, [p, q, q - V((0, 0.012, 0)), p - V((0, 0.012, 0))], "food", (p + q) / 2 - V((0, p.y, 0)),
                           uv=uv_in(FOOD["crust"], [(0, 0), (0.2, 0), (0.2, 0.1), (0, 0.1)]))


def cheese(b, x, y, z, turn=0.0, r=0.11, h=0.07, wedge=1.9):
    """A cut wheel: rind round and on top, pale on the two cut faces."""
    with b.at(x, y, z, turn):
        a0, a1 = 0.0, TAU - wedge
        n = 22
        P = lambda a, rr, yy: V((math.cos(a) * rr, yy, math.sin(a) * rr))
        g = b.group()
        for i in range(n):
            p, q = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
            prof = [(r * 0.94, 0.0), (r, h * 0.2), (r, h * 0.8), (r * 0.93, h)]
            for (r0, y0), (r1, y1) in zip(prof, prof[1:]):
                facing(b, [P(p, r0, y0), P(q, r0, y0), P(q, r1, y1), P(p, r1, y1)], "food", P((p + q) / 2, 1, 0),
                       uv=uv_in(FOOD["rind"], [(i / n, y0 / h), ((i + 1) / n, y0 / h), ((i + 1) / n, y1 / h), (i / n, y1 / h)]), group=g)
            facing(b, [V((0, h, 0)), P(p, r * 0.93, h), P(q, r * 0.93, h)], "food", UP,
                   uv=uv_in(FOOD["rind"], [(0.5, 0.5), (0.5 + math.cos(p) / 2, 0.5 + math.sin(p) / 2), (0.5 + math.cos(q) / 2, 0.5 + math.sin(q) / 2)]))
        for a, way in ((a0, -1), (a1, 1)):
            q = [V((0, 0, 0)), P(a, r * 0.94, 0), P(a, r, h * 0.2), P(a, r, h * 0.8), P(a, r * 0.93, h), V((0, h, 0))]
            facing(b, q, "food", P(a + way * math.pi / 2, 1, 0), uv=uv_in(FOOD["cheese"], [(math.hypot(p.x, p.z) / r, p.y / h) for p in q]))


def bowl(b, x, y, z, r=0.085, stew=True, mat="pot", spoon_=True):
    k = r / 0.085
    lathe(b, (x, y, z), [(0, 0.004), (0.04 * k, 0), (0.052 * k, 0.008), (0.078 * k, 0.03 * k), (r, 0.055 * k), (r - 0.006, 0.058 * k),
                         (0.07 * k, 0.034 * k), (0.04 * k, 0.014), (0, 0.012)], 24, mat)
    if stew:
        ring = [(x + math.cos(TAU * i / 24) * r * 0.88, y + 0.042 * k, z + math.sin(TAU * i / 24) * r * 0.88) for i in range(24)]
        facing(b, ring, "food", UP, uv=uv_in(FOOD["stew"], [(0.5 + math.cos(TAU * i / 24) * 0.3, 0.5 + math.sin(TAU * i / 24) * 0.3) for i in range(24)]))
        for _ in range(7):
            a, d = b.rng.random() * TAU, b.rng.random() * r * 0.65
            blob(b, (x + math.cos(a) * d, y + 0.042 * k, z + math.sin(a) * d), 0.012, 0.007, 0.01, "food", 7, 4, 0.2,
                 patch=b.rng.choice(("meat", "onion", "cabbage", "dried")))
        if spoon_:
            spoon(b, x + 0.02, y + 0.05 * k, z, b.rng.uniform(0, 360), lean=0.35)


def spoon(b, x, y, z, turn=0.0, lean=0.0):
    with b.at(x, y, z, turn):
        blob(b, (0, 0.004, 0), 0.034, 0.008, 0.022, "plank", 10, 5, 0.0, tone=0.68)
        tube(b, [(0.028, 0.007, 0), (0.08, 0.012 + lean * 0.05, 0), (0.15, 0.012 + lean * 0.11, 0)], [0.006, 0.0055, 0.0075], 7, "plank", tone=0.66)


def knife(b, x, y, z, turn=0.0):
    with b.at(x, y, z, turn):
        facing(b, [(-0.11, 0.004, -0.004), (-0.01, 0.004, -0.013), (-0.01, 0.004, 0.012), (-0.075, 0.004, 0.011)], "pewter", UP, tone=0.6)
        facing(b, [(-0.11, 0.002, -0.004), (-0.01, 0.002, -0.013), (-0.01, 0.002, 0.012), (-0.075, 0.002, 0.011)], "iron", (0, -1, 0))
        tube(b, [(-0.012, 0.009, 0), (0.05, 0.01, 0), (0.09, 0.01, 0)], [0.009, 0.011, 0.01], 8, "beam", squash=0.8)
        lathe(b, (-0.012, 0.009, 0), [(0.011, 0), (0.011, 0.012)], 8, "iron", axis=(1, 0, 0))


def die(b, x, y, z, turn=0.0, up=1):
    with b.at(x, y, z, turn):
        s = 0.0085
        block(b, (-s, 0, -s), (s, 2 * s, s), "wax", 0.002, tone=0.7, ends=(True, True))
        spots = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)], 4: [(-1, -1), (1, 1), (-1, 1), (1, -1)],
                 5: [(-1, -1), (1, 1), (-1, 1), (1, -1), (0, 0)]}
        for face_, (o, u, v) in enumerate(((V((0, 2 * s + 0.0003, 0)), V((1, 0, 0)), V((0, 0, 1))), (V((s + 0.0003, s, 0)), V((0, 0, 1)), V((0, 1, 0))),
                                           (V((0, s, s + 0.0003)), V((1, 0, 0)), V((0, 1, 0))))):
            for i, j in spots[(up + face_ * 2) % 5 + 1 if face_ else up]:
                c = o + u * i * s * 0.55 + v * j * s * 0.55
                q = [c + u * math.cos(TAU * k / 6) * 0.0018 + v * math.sin(TAU * k / 6) * 0.0018 for k in range(6)]
                facing(b, q, "coal", o - V((0, s, 0)), tone=0.2, grime=0.4)


def bottle(b, x, y, z, s=1.0):
    lathe(b, (x, y, z), [(0, 0.004), (0.045 * s, 0), (0.06 * s, 0.02), (0.062 * s, 0.1 * s), (0.045 * s, 0.14 * s), (0.016 * s, 0.17 * s),
                         (0.015 * s, 0.21 * s), (0.021 * s, 0.218 * s), (0.012 * s, 0.22 * s)], 18, "pot", tone=b.tone(0.3), cap1=True)
    lathe(b, (x, y + 0.218 * s, z), [(0.012 * s, 0), (0.014 * s, 0.022), (0.0, 0.024)], 10, "plank", tone=0.6)


def crock(b, x, y, z, r=0.08, h=0.16, lid=True):
    lathe(b, (x, y, z), [(0, 0.004), (r * 0.82, 0), (r, h * 0.3), (r * 0.98, h * 0.65), (r * 0.76, h * 0.9), (r * 0.84, h)], 24, "pot", tone=b.tone(0.3))
    if lid:
        lathe(b, (x, y + h, z), [(r * 0.9, -0.004), (r * 0.88, 0.008), (r * 0.3, 0.025), (r * 0.16, 0.028), (r * 0.22, 0.045), (0, 0.047)], 20,
              "plank" if b.rng.random() < 0.5 else "pot")
    else:
        lathe(b, (x, y + h, z), [(r * 0.84, 0), (r * 0.7, -0.002), (r * 0.68, -0.03)], 24, "pot", tone=0.3, grime=0.6)


def apple(b, x, y, z, r=0.034):
    blob(b, (x, y + r * 0.9, z), r, r * 0.92, r, "food", 12, 8, 0.04, patch="apple")
    tube(b, [(x, y + r * 1.7, z), (x + 0.004, y + r * 2.2, z)], 0.002, 4, "beam")


def onion(b, c, r=0.038):
    c = V(c)
    blob(b, c, r, r * 0.92, r, "food", 12, 8, 0.05, patch="onion")
    tube(b, [c + V((0, r * 0.8, 0)), c + V((0.004, r * 1.25, 0)), c + V((0.012, r * 1.5, 0.004))], [0.007, 0.004, 0.0015], 5, "straw", tone=0.45)


def sack(b, x, y, z, r=0.2, h=0.5, turn=0.0):
    with b.at(x, y, z, turn):
        lathe(b, (0, 0, 0), [(r * 0.8, 0), (r * 1.05, h * 0.18), (r, h * 0.5), (r * 0.78, h * 0.75), (r * 0.25, h * 0.86), (r * 0.42, h), (r * 0.3, h * 0.98),
                             (0.0, h * 0.9)], 18, "linen", rough=0.12, tone=b.tone(0.1, 0.35), grime=0.8)
        hoop(b, (0, h * 0.86, 0), r * 0.27, 0.006, "straw", 14, sect=5, tone=0.35)
    col(b, x - r, x + r, y, y + h * 0.8, z - r, z + r)


def bucket(b, x, y, z, r=0.14, h=0.26, water=True):
    lathe(b, (x, y, z), [(0, 0.02), (r * 0.86, 0), (r, h), (r - 0.018, h), (r * 0.82, 0.035), (0, 0.035)], 18, "boards", smooth=False)
    for yy in (0.04, h - 0.05):
        rr = r * (0.86 + 0.14 * yy / h) + 0.003
        lathe(b, (x, y + yy - 0.012, z), [(rr - 0.002, 0), (rr + 0.001, 0.012), (rr, 0.024)], 18, "iron", tone=0.35)
    if water:
        facing(b, [(x + math.cos(TAU * i / 18) * r * 0.93, y + h * 0.7, z + math.sin(TAU * i / 18) * r * 0.93) for i in range(18)], "iron", UP, tone=0.3, grime=0.6)
    tube(b, [(x + math.cos(t) * r, y + h - 0.01 + math.sin(t) * r * 0.55, z + math.sin(t) * 0.02) for t in [math.pi * i / 10 for i in range(11)]],
         0.006, 6, "iron", caps=(False, False))


# ---------------------------------------------------------------- furniture

TOP = 0.76  # table height above the floor


def trestle(b, cx, cz, ln=2.2, wd=0.8, turn=0.0, y=FY):
    with b.at(cx, y, cz, turn):
        z = -wd / 2
        for i, part in enumerate((0.34, 0.37, 0.29)):
            w = wd * part
            bar(b, (-ln / 2 + b.rng.uniform(-0.015, 0.01), TOP - 0.028, z + w / 2), (ln / 2 + b.rng.uniform(-0.01, 0.015), TOP - 0.028, z + w / 2),
                w - 0.005, 0.056, "plank", 0.009, segs=26, adze=0.0016, tone=b.tone(0.12, 0.4), grime=stains)
            z += w
        for s in (-1, 1):
            u = s * (ln / 2 - 0.3)
            bar(b, (u, TOP - 0.09, -wd * 0.42), (u, TOP - 0.09, wd * 0.42), 0.09, 0.075, "beam", 0.014, segs=3)
            bar(b, (u, 0.045, -wd * 0.42), (u, 0.045, wd * 0.42), 0.09, 0.08, "beam", 0.018, segs=3)
            for t in (-1, 1):
                bar(b, (u, 0.07, t * 0.2), (u, TOP - 0.12, t * 0.1), 0.07, 0.055, "beam", 0.012, up=(1, 0, 0), segs=3, adze=0.003)
            for xx in (-0.028, 0.028):
                for zz in (-wd * 0.28, wd * 0.28):
                    lathe(b, (u + xx, TOP, zz), [(0.011, -0.002), (0.008, 0.0015), (0, 0.002)], 8, "beam", tone=0.25)
        bar(b, (-ln / 2 + 0.16, 0.3, 0), (ln / 2 - 0.16, 0.3, 0), 0.05, 0.11, "beam", 0.01, segs=8)
        for s in (-1, 1):
            u = s * (ln / 2 - 0.22)
            bar(b, (u, 0.23, 0), (u, 0.39, 0), 0.022, 0.04, "plank", 0.005, up=(1, 0, 0), taper=0.6)
    hx, hz = (ln / 2, wd / 2) if int(turn) % 180 == 0 else (wd / 2, ln / 2)
    col(b, cx - hx, cx + hx, y, y + TOP, cz - hz, cz + hz)
    return y + TOP


def round_table(b, x, z, r=0.45):
    y = FY + TOP
    lathe(b, (x, y - 0.055, z), [(0, 0), (r - 0.03, 0), (r, 0.018), (r, 0.046), (r - 0.012, 0.055), (r * 0.5, 0.054), (0, 0.052)], 36, "plank",
          rough=0.008, tone=0.52)
    hoop(b, (x, y - 0.03, z), r + 0.002, 0.006, "iron", 36, sect=4)
    for i in range(3):
        a = TAU * i / 3 + 0.9
        top = V((x + math.cos(a) * r * 0.45, y - 0.05, z + math.sin(a) * r * 0.45))
        foot = V((x + math.cos(a) * r * 0.8, FY, z + math.sin(a) * r * 0.8))
        tube(b, [foot, foot.lerp(top, 0.06), foot.lerp(top, 0.12), foot.lerp(top, 0.45), foot.lerp(top, 0.8), foot.lerp(top, 0.87), top],
             [0.026, 0.034, 0.027, 0.038, 0.027, 0.04, 0.032], 10, "beam")
        a2 = TAU * (i + 1) / 3 + 0.9
        p = foot.lerp(top, 0.27)
        q = V((x + math.cos(a2) * r * (0.8 - 0.35 * 0.27), p.y, z + math.sin(a2) * r * (0.8 - 0.35 * 0.27)))
        tube(b, [p, q], 0.016, 8, "beam")
    col(b, x - r * 0.85, x + r * 0.85, FY, y, z - r * 0.85, z + r * 0.85)
    return y


def square_table(b, x, z, s=0.7):
    y = FY + 0.74
    for i in range(4):
        w = s / 4
        bar(b, (x - s / 2, y - 0.022, z - s / 2 + w * (i + 0.5)), (x + s / 2, y - 0.022, z - s / 2 + w * (i + 0.5)), w - 0.004, 0.044, "plank", 0.007,
            segs=5, adze=0.0012, tone=b.tone(0.14, 0.5))
    for sx in (-1, 1):
        for sz in (-1, 1):
            tube(b, [(x + sx * s * 0.4, FY, z + sz * s * 0.4), (x + sx * s * 0.34, y - 0.044, z + sz * s * 0.34)], [0.027, 0.034], 10, "beam")
    for sx in (-1, 1):
        bar(b, (x + sx * s * 0.36, y - 0.09, z - s * 0.34), (x + sx * s * 0.36, y - 0.09, z + s * 0.34), 0.025, 0.08, "beam", 0.006)
        bar(b, (x - s * 0.34, y - 0.09, z + sx * s * 0.36), (x + s * 0.34, y - 0.09, z + sx * s * 0.36), 0.025, 0.08, "beam", 0.006)
    col(b, x - s / 2, x + s / 2, FY, y, z - s / 2, z + s / 2)
    return y


def chair(b, x, z, turn, y=FY):
    """A plank seat on four splayed legs with a board back."""
    with b.at(x, y, z, turn):
        bar(b, (-0.21, 0.44, 0), (0.21, 0.44, 0), 0.4, 0.05, "plank", 0.014, segs=4, tone=0.5)
        for sx in (-1, 1):
            for sz in (-1, 1):
                tube(b, [(sx * 0.2, 0, sz * 0.2), (sx * 0.175, 0.22, sz * 0.175), (sx * 0.16, 0.42, sz * 0.16)], [0.021, 0.027, 0.023], 9, "beam")
        for sx in (-1, 1):
            tube(b, [(sx * 0.15, 0.46, -0.17), (sx * 0.165, 0.95, -0.245)], [0.022, 0.019], 9, "beam")
        bar(b, (-0.2, 0.86, -0.232), (0.2, 0.86, -0.232), 0.028, 0.16, "plank", 0.009, segs=6, tone=0.55)
        for sx in (-0.055, 0.055):
            bar(b, (sx, 0.46, -0.175), (sx, 0.8, -0.224), 0.05, 0.014, "plank", 0.004, up=(0, 0, 1), segs=2)
    col(b, x - 0.22, x + 0.22, y, y + 0.46, z - 0.22, z + 0.22)


def settle(b, x0, x1, z):
    """A high backed bench by the fire, facing -z. z is the middle of its seat."""
    zb = z + 0.24
    for s, x in ((1, x0), (-1, x1)):
        pts = [(FY, 0.27), (FY + 0.66, 0.27), (FY + 0.72, 0.12), (FY + 0.9, 0.06), (FY + 1.22, 0.03)]
        # end boards, stepping back as they rise
        for (ya, wa), (yb, wb) in zip(pts, pts[1:]):
            q = [V((x, ya, zb - 0.01 - wa - 0.21 * (wa > 0.2))), V((x, ya, zb + 0.04)), V((x, yb, zb + 0.04)), V((x, yb, zb - 0.01 - wb - 0.21 * (wb > 0.2)))]
            for side in (-1, 1):
                facing(b, [p + V((side * 0.02, 0, 0)) for p in q], "plank", (side, 0, 0), tone=0.45)
            facing(b, [q[0] - V((0.02, 0, 0)), q[3] - V((0.02, 0, 0)), q[3] + V((0.02, 0, 0)), q[0] + V((0.02, 0, 0))], "plank", (0, 0.4, -1), tone=0.55)
        bar(b, (x, FY + 0.66, z - 0.22), (x, FY + 0.66, z + 0.2), 0.065, 0.035, "beam", 0.012, segs=3, tone=0.6)
    bar(b, (x0, FY + 0.435, z - 0.02), (x1, FY + 0.435, z - 0.02), 0.44, 0.05, "plank", 0.012, segs=10, adze=0.002, tone=0.55)
    bar(b, (x0, FY + 0.33, z - 0.17), (x1, FY + 0.33, z - 0.17), 0.03, 0.14, "beam", 0.008, segs=6)
    x = x0 + 0.02
    while x < x1 - 0.03:
        w = min(b.rng.uniform(0.15, 0.22), x1 - 0.02 - x)
        bar(b, (x + w / 2, FY + 0.12, zb + 0.015), (x + w / 2, FY + 1.19, zb + 0.015), w - 0.005, 0.028, "boards", 0.006, up=(0, 0, 1), segs=4,
            tone=b.tone(0.15, 0.45))
        x += w
    bar(b, (x0 - 0.03, FY + 1.21, zb + 0.01), (x1 + 0.03, FY + 1.21, zb + 0.01), 0.075, 0.06, "beam", 0.016, segs=10, adze=0.004)
    # a folded sheepskin of a blanket on the far end
    blob(b, (x0 + 0.3, FY + 0.49, z - 0.01), 0.24, 0.045, 0.17, "wool", 18, 7, 0.08, flat=0.5, power=0.55, tone=0.3, freq=14)
    col(b, x0 - 0.03, x1 + 0.03, FY, FY + 0.46, z - 0.24, zb + 0.04)
    col(b, x0 - 0.03, x1 + 0.03, FY, FY + 1.22, zb - 0.02, zb + 0.05)


def place_setting(b, x, y, z, turn, what=None):
    with b.at(x, y, z, turn):
        what = b.rng.randrange(3) if what is None else what
        if what == 0:
            trencher(b, 0, 0, 0, b.rng.uniform(-20, 20), square=True)
            cut_bread(b, 0.01, 0.022, 0.0, b.rng.uniform(-40, 40))
            knife(b, 0.01, 0.0, 0.135, b.rng.uniform(-15, 15))
        elif what == 1:
            bowl(b, 0, 0, 0)
        else:
            trencher(b, 0, 0, 0)
            cheese(b, -0.02, 0.016, 0.01, b.rng.uniform(0, 360), r=0.052, h=0.045, wedge=4.2)
            apple(b, 0.05, 0.016, -0.03, 0.028)
        mug(b, b.rng.choice((-1, 1)) * 0.2, 0, b.rng.uniform(-0.08, 0.04))
        for _ in range(14):
            p = V((b.rng.uniform(-0.2, 0.2), 0.002, b.rng.uniform(-0.14, 0.14)))
            blob(b, p, 0.004, 0.003, 0.004, "food", 5, 3, 0.3, patch="crumb")


def morris(b, x, y, z, turn=12.0):
    """A nine men's morris board with a game left standing."""
    with b.at(x, y, z, turn):
        bar(b, (-0.17, 0.012, 0), (0.17, 0.012, 0), 0.34, 0.024, "plank", 0.006, segs=3, tone=0.66)
        for s in (0.13, 0.087, 0.044):
            for a, c in (((-s, -s), (s, -s)), ((s, -s), (s, s)), ((s, s), (-s, s)), ((-s, s), (-s, -s))):
                bar(b, (a[0], 0.0243, a[1]), (c[0], 0.0243, c[1]), 0.004, 0.001, "coal", 0.0, ends=(False, False), tone=0.3)
        for a, c in (((0, -0.13), (0, -0.044)), ((0, 0.044), (0, 0.13)), ((-0.13, 0), (-0.044, 0)), ((0.044, 0), (0.13, 0))):
            bar(b, (a[0], 0.0244, a[1]), (c[0], 0.0244, c[1]), 0.004, 0.001, "coal", 0.0, ends=(False, False), tone=0.3)
        for k, (px, pz) in enumerate(((-0.13, -0.13), (0, -0.087), (0.087, 0.087), (-0.044, 0), (0.13, 0), (0, 0.044), (-0.087, 0.087), (0.044, -0.044))):
            lathe(b, (px, 0.0245, pz), [(0.012, 0), (0.013, 0.006), (0.008, 0.011), (0, 0.012)], 12, "wax" if k % 2 else "coal", tone=0.55 if k % 2 else 0.25)
        for k, (px, pz) in enumerate(((0.21, -0.05), (0.215, 0.02), (-0.215, 0.07))):
            lathe(b, (px, 0, pz), [(0.012, 0), (0.013, 0.006), (0.008, 0.011), (0, 0.012)], 12, "wax" if k < 2 else "coal", tone=0.55 if k < 2 else 0.25)


def tables(b):
    y = trestle(b, -4.5, 2.4)
    place_setting(b, -4.95, y, 2.19, 0, 0)
    place_setting(b, -4.05, y, 2.6, 180, 1)
    place_setting(b, -3.75, y, 2.2, 5, 2)
    jug(b, -4.45, y, 2.42)
    candle(b, -4.68, y, 2.45, 0.12)
    loaf(b, -5.35, y, 2.5, 0.09, 30)
    mug(b, -5.3, y, 2.15)
    bench(b, -4.55, 1.76, 1.95, 0, 0)
    bench(b, -4.45, 3.03, 2.1, 0, 2)
    y = trestle(b, -4.5, -1.7, 2.15, 0.78)
    place_setting(b, -4.6, y, -1.9, 0, 1)
    jug(b, -3.7, y, -1.65, s=0.85)
    mug(b, -3.9, y, -1.85)
    mug(b, -5.2, y, -1.55)
    mug(b, -5.0, y, -1.95)
    rushlight(b, -4.1, y, -1.6, 20)
    morris(b, -5.15, y, -1.75)
    for i, (dx, dz) in enumerate(((0.0, 0.0), (0.045, 0.02), (0.02, -0.04))):
        die(b, -4.4 + dx, y, -1.48 + dz, 25 * i + 10, 1 + (i * 2) % 5)
    trencher(b, -3.6, y, -1.45, 40)
    spoon(b, -3.63, y + 0.02, -1.45, 70)
    bench(b, -4.5, -2.33, 1.9, 0, 1)
    bench(b, -4.35, -1.07, 1.6, 0, 0)
    y = trestle(b, -0.2, 1.9, 2.2, 0.76, 90)
    place_setting(b, -0.02, y, 1.65, -90, 1)
    place_setting(b, -0.42, y, 2.35, 90, 2)
    place_setting(b, -0.42, y, 1.3, 90, 0)
    candle(b, -0.18, y, 1.95, 0.08, 0.017)
    jug(b, -0.2, y, 2.72, s=0.9)
    mug(b, 0.0, y, 1.1)
    loaf(b, -0.2, y, 1.02, 0.08, 70, 1.25)
    bench(b, -0.84, 2.0, 1.8, 90, 2)
    bench(b, 0.42, 1.8, 1.9, 90, 0)
    # the round one by the post
    y = round_table(b, -0.3, -2.2, 0.45)
    candle(b, -0.32, y, -2.18, 0.07)
    mug(b, -0.55, y, -2.1)
    mug(b, -0.1, y, -2.4)
    cheese(b, -0.2, y + 0.016, -2.03, 200, 0.085, 0.055)
    trencher(b, -0.2, y, -2.03)
    knife(b, -0.45, y, -2.4, 30)
    for dx, dz in ((-0.5, -2.45), (-0.44, -2.38)):
        die(b, dx, y, dz, dx * 90, 3)
    stool_round(b, -0.9, -2.35)
    stool_round(b, -0.15, -2.85, 0.16, 0.44, 60)
    chair(b, 0.55, -2.55, -52)
    # the small square one in the corner under the stair head
    y = square_table(b, -6.7, -3.3, 0.7)
    rushlight(b, -6.85, y, -3.45, -40)
    bowl(b, -6.55, y, -3.25, 0.08)
    mug(b, -6.9, y, -3.12)
    cut_bread(b, -6.62, y, -3.52, 15)
    stool_round(b, -7.35, -3.3, 0.16, 0.45, 10, 4)
    # a square stool
    with b.at(-6.65, FY, -3.95, 8):
        bar(b, (-0.17, 0.43, 0), (0.17, 0.43, 0), 0.3, 0.05, "plank", 0.014, segs=3)
        for sx in (-1, 1):
            for sz in (-1, 1):
                bar(b, (sx * 0.16, 0, sz * 0.14), (sx * 0.12, 0.41, sz * 0.1), 0.045, 0.045, "beam", 0.01, up=(0, 0, 1), segs=2)
    col(b, -6.82, -6.48, FY, FY + 0.45, -4.1, -3.8)
    # a cask on end by the window, used to stand a drink on
    x, z = 0.75, 3.38
    cask(b, (x, FY + 0.41, z), 0.33, 0.82, axis=(0, 1, 0), tap=False)
    y = FY + 0.815
    mug(b, x - 0.1, y, z + 0.05)
    mug(b, x + 0.12, y, z - 0.06)
    candle(b, x + 0.02, y, z + 0.1, 0.06)
    col(b, x - 0.33, x + 0.33, FY, FY + 0.82, z - 0.33, z + 0.33)


# ---------------------------------------------------------------- hanging things, shelves


def cord(b, a, e, r=0.004):
    tube(b, [a, e], r, 5, "straw", tone=0.3, caps=(False, False))


def ham(b, x, y, z, ln=0.42, turn=0.0):
    """Hung from y by the hock: the bone up, the broad flat round of the leg below."""
    with b.at(x, y, z, turn):
        cord(b, (0, 0, 0), (0, -0.12, 0), 0.006)
        foot = -0.12 - ln
        prof = [(0.0, 0.0), (0.07, 0.015), (0.115, 0.1), (0.125, 0.3), (0.105, 0.5), (0.062, 0.68), (0.036, 0.82), (0.028, 0.93)]
        n = 20
        ring = lambda r, f: [V((math.cos(TAU * k / n) * r * (1 + noise.noise(V((k * 1.7, f * 9, x))) * 0.12), foot + ln * f + 0.02 * math.cos(TAU * k / n) * (f < 0.6),
                               math.sin(TAU * k / n) * r * 0.68)) for k in range(n)]
        rings = [ring(r, f) for r, f in prof]
        g = b.group()
        for i in range(len(rings) - 1):
            for k in range(n):
                j = (k + 1) % n
                q = [rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k]]
                uv = uv_in(FOOD["ham" if k < n * 0.62 else "rind"], [(k / n, prof[i][1]), ((k + 1) / n, prof[i][1]), ((k + 1) / n, prof[i + 1][1]), (k / n, prof[i + 1][1])])
                if i == 0:
                    q, uv = q[1:], uv[1:]
                mid = sum(q, V((0, 0, 0))) / len(q)
                facing(b, q, "food", mid - V((0, mid.y, 0)), uv=uv, tone=0.3, grime=0.7, group=g)
        tube(b, [(0, foot + ln * 0.9, 0), (0, foot + ln * 1.0, 0), (0.003, foot + ln * 1.03, 0)], [0.022, 0.018, 0.028], 10, "wax", tone=0.35)
        for f, r in ((0.84, 0.036), (0.64, 0.072)):
            hoop(b, (0, foot + ln * f, 0), r, 0.0045, "straw", 16, sect=4, tone=0.35, squash=0.7)


def sausages(b, x, y, z, turn=0.0, n=3):
    with b.at(x, y, z, turn):
        for s in range(n):
            x0 = (s - (n - 1) / 2) * 0.09
            drop = b.rng.uniform(0.28, 0.42)
            cord(b, (x0, 0, 0), (x0 - 0.03, -0.12, 0))
            pts = [V((x0 + 0.045 * math.cos(math.pi * (1 - i / 8)), -0.12 - drop * math.sin(math.pi * i / 8), (b.rng.random() - 0.5) * 0.02))
                   for i in range(9)]
            for p, q in zip(pts, pts[1:]):
                m = p.lerp(q, 0.5)
                tube(b, [p, p.lerp(q, 0.12), m, p.lerp(q, 0.88), q], [0.006, 0.02, 0.022, 0.02, 0.006], 10, "food", caps=(False, False), tone=b.tone(0.1, 0.22), grime=0.75, patch="sausage")
                tube(b, [q - (q - p) * 0.04, q + (q - p) * 0.04], 0.007, 5, "straw", tone=0.3, caps=(False, False))


def onions(b, x, y, z):
    cord(b, (x, y, z), (x, y - 0.55, z), 0.008)
    for i in range(14):
        a = i * 2.4
        onion(b, (x + math.cos(a) * 0.038, y - 0.16 - i * 0.03, z + math.sin(a) * 0.038), b.rng.uniform(0.028, 0.042))


def herbs(b, x, y, z, ln=0.3):
    cord(b, (x, y, z), (x, y - 0.1, z))
    top = V((x, y - 0.1, z))
    hoop(b, top, 0.018, 0.005, "straw", 10, sect=4)
    for i in range(16):
        a, s = b.rng.random() * TAU, b.rng.uniform(0.02, 0.1)
        end = top + V((math.cos(a) * s, -ln * b.rng.uniform(0.7, 1.1), math.sin(a) * s))
        tube(b, [top + V((0, 0.03, 0)), top.lerp(end, 0.5) + V((math.cos(a) * 0.01, 0, math.sin(a) * 0.01)), end], [0.003, 0.0025, 0.0012], 3, "straw",
             tone=0.3, caps=(False, False))
        for k in range(5):
            p = top.lerp(end, 0.45 + 0.13 * k)
            u = V((b.rng.uniform(-1, 1), b.rng.uniform(-1, 0.2), b.rng.uniform(-1, 1))).normalized() * 0.045
            v = u.orthogonal().normalized() * 0.012
            q = [p, p + u * 0.5 + v, p + u, p + u * 0.5 - v]
            uv = uv_in(FOOD["herb"], [(0.2, 0.2), (0.4, 0.2), (0.4, 0.4), (0.2, 0.4)])
            tn = b.tone(0.3, 0.45)
            b.face(q, "food", uv=uv, tone=tn)
            b.face(q[::-1], "food", uv=uv[::-1], tone=tn)


def shelf(b, p0, p1, out, depth=0.23):
    """A plank along p0..p1 (its back edge on the wall) with wooden brackets."""
    p0, p1, out = V(p0), V(p1), V(out).normalized()
    d = (p1 - p0).normalized()
    bar(b, p0 + out * depth / 2, p1 + out * depth / 2, depth, 0.035, "plank", 0.008, segs=max(3, int((p1 - p0).length / 0.35)), tone=0.45)
    ln = (p1 - p0).length
    u = 0.12
    while u < ln:
        p = p0 + d * u + V((0, -0.02, 0))
        bar(b, p, p + out * depth * 0.85, 0.035, 0.035, "beam", 0.007)
        bar(b, p + V((0, -0.17, 0)) + out * 0.02, p + out * depth * 0.6 + V((0, -0.02, 0)), 0.03, 0.03, "beam", 0.006)
        bar(b, p + out * 0.015 + V((0, -0.2, 0)), p + out * 0.015, 0.035, 0.03, "beam", 0.006, up=out)
        u += max(0.6, (ln - 0.24) / max(1, round((ln - 0.24) / 0.9)))


def bar_things(b, west, south):
    y = BAR_TOP
    jug(b, 2.1, y, -0.75)
    for x, z in ((1.95, -0.45), (2.2, -0.35), (1.98, -0.22)):
        mug(b, x, y, z)
    trencher(b, 2.05, y, 0.35, 15, square=True)
    loaf(b, 2.02, y + 0.022, 0.34, 0.085, 40)
    knife(b, 2.22, y, 0.42, 100)
    cheese(b, 2.08, y, 0.85, 120, 0.13, 0.085)
    candle(b, 2.12, y, 1.35, 0.14, 0.017, "stick")
    bowl(b, 2.0, y, 1.75, 0.09, stew=False, mat="plank")
    for _ in range(9):  # coins
        a, r = b.rng.random() * TAU, b.rng.random() * 0.045
        lathe(b, (2.0 + math.cos(a) * r, y + 0.013 + b.rng.random() * 0.006, 1.75 + math.sin(a) * r), [(0.011, 0), (0.011, 0.0022), (0, 0.0024)], 10, "pewter",
              tone=0.7, cap0=True)
    for x, z in ((2.15, 2.1), (1.95, 2.3)):
        mug(b, x, y, z)
    cloth(b, [[(2.2 + 0.07 * i + (0.0 if i < 2 else 0.01), y + 0.006 + (0.008 * math.sin(i * 2 + j) if i < 3 else -0.07 * (i - 2)), -0.02 + 0.06 * j)
               for j in range(5)] for i in range(5)], "linen", 0.004, 0.4)
    # under the counter: crocks and a basket of mugs
    for i, z in enumerate((-0.8, -0.45, 0.2, 1.5, 1.95)):
        crock(b, 2.22, FY + 0.368, z, 0.075 + 0.015 * (i % 2), 0.17 + 0.03 * (i % 3))
    for z in (0.75, 1.0, 1.2):
        mug(b, 2.2, FY + 0.718, z)
    bucket(b, 3.3, FY, 0.0, 0.13, 0.22)
    bucket(b, 2.62, FY, 2.25, 0.16, 0.3, water=False)
    stool_round(b, 1.4, -0.55, 0.16, 0.66, 30, 4)
    # shelves above the casks
    for yy in (1.7, 2.12):
        shelf(b, (X1 - 0.005, yy, -1.78), (X1 - 0.005, yy, 2.4), (-1, 0, 0))
    z = -1.66
    i = 0
    while z < 2.3:
        kind = (i * 5 + 1) % 7
        x, yy = 4.27, 1.7178
        if kind in (0, 3):
            jug(b, x, yy, z, 90 + b.rng.uniform(-60, 60), 0.9)
            z += 0.26
        elif kind in (1, 5):
            mug(b, x - 0.04, yy, z, b.rng.uniform(60, 300))
            mug(b, x + 0.02, yy, z + 0.13)
            z += 0.3
        elif kind == 2:
            crock(b, x, yy, z, 0.09, 0.19)
            z += 0.24
        else:
            bottle(b, x, yy, z, b.rng.uniform(0.9, 1.1))
            bottle(b, x + 0.02, yy, z + 0.14, 0.9)
            z += 0.33
        i += 1
    z = -1.62
    i = 0
    while z < 2.3:
        yy = 2.1378
        if i % 4 == 0:
            for k in range(2):
                plate(b, 4.355, yy + 0.125, z + k * 0.2, 0.12, "pewter" if k == 0 or i % 8 else "plank", axis=(-1, 0.18, 0))
            z += 0.44
        elif i % 4 == 1:
            crock(b, 4.27, yy, z, 0.07, 0.13, lid=i % 3 == 0)
            z += 0.2
        elif i % 4 == 2:
            for k in range(4):
                plate(b, 4.26, yy + k * 0.012, z, 0.1, "pewter")
            z += 0.25
        else:
            mug(b, 4.27, yy, z, kind=2)
            mug(b, 4.25, yy, z + 0.14, kind=0)
            z += 0.32
        i += 1
    # the shelf beside the kitchen door
    for yy in (1.55, 1.98):
        shelf(b, (3.25, yy, KZ + 0.005), (4.3, yy, KZ + 0.005), (0, 0, 1), 0.2)
    for x, r, h in ((3.4, 0.085, 0.2), (3.65, 0.07, 0.14), (3.85, 0.07, 0.15)):
        crock(b, x, 1.568, KZ + 0.11, r, h)
    bottle(b, 4.1, 1.568, KZ + 0.11)
    jug(b, 3.45, 1.998, KZ + 0.11, 0, 0.85)
    for x in (3.75, 3.98, 4.18):
        mug(b, x, 1.998, KZ + 0.1)
    # keys on their board, a slate with chalked reckonings, tally sticks: on the partition, where drinkers see them
    xw = KX - 0.012
    bar(b, (xw - 0.006, 1.66, -3.0), (xw - 0.006, 1.66, -2.35), 0.018, 0.09, "plank", 0.006, segs=4, up=(0, 1, 0))
    for k in range(5):
        z = -2.93 + k * 0.13
        tube(b, [(xw - 0.012, 1.655, z), (xw - 0.045, 1.655, z), (xw - 0.05, 1.67, z)], 0.0045, 6, "iron")
        if k != 2:
            hoop(b, (xw - 0.04, 1.617, z), 0.024, 0.0038, "iron", 12, axis=(1, 0, 0), sect=5)
            tube(b, [(xw - 0.04, 1.594, z), (xw - 0.04, 1.49, z)], 0.0055, 8, "iron", tone=0.45)
            for dy in (1.495, 1.52):
                bar(b, (xw - 0.04, dy, z), (xw - 0.04, dy, z + 0.022), 0.008, 0.012, "iron", 0.0015)
    block(b, (xw - 0.016, 1.45, -3.68), (xw - 0.001, 1.92, -3.2), "coal", 0.004, tone=0.85, grime=1.0)
    for a, c in (((-3.71, 1.43), (-3.71, 1.94)), ((-3.17, 1.43), (-3.17, 1.94)), ((-3.71, 1.43), (-3.17, 1.43)), ((-3.71, 1.94), (-3.17, 1.94))):
        bar(b, (xw - 0.018, a[1], a[0]), (xw - 0.018, c[1], c[0]), 0.035, 0.028, "plank", 0.006, up=(1, 0, 0))
    for row in range(4):
        z = -3.62
        for g in range(b.rng.randrange(1, 4)):
            for k in range(4):
                yy = 1.83 - row * 0.1
                bar(b, (xw - 0.0175, yy, z), (xw - 0.0175, yy - 0.055, z + 0.006), 0.004, 0.001, "wax", 0.0, tone=0.8, ends=(False, False))
                z += 0.018
            bar(b, (xw - 0.018, 1.81 - row * 0.1, z - 0.082), (xw - 0.018, 1.77 - row * 0.1, z - 0.004), 0.004, 0.001, "wax", 0.0, tone=0.8, ends=(False, False))
            z += 0.03
    tube(b, [(xw - 0.01, 1.28, -2.75), (xw - 0.035, 1.28, -2.75)], 0.008, 6, "beam")
    for k in range(5):
        a = -0.2 + k * 0.1
        cord(b, (xw - 0.03, 1.28, -2.75), (xw - 0.03, 1.23, -2.75 + a * 0.15), 0.002)
        with b.at(xw - 0.03 + 0.003 * k, 1.23, -2.75 + a * 0.15, 0):
            bar(b, (0, 0, 0), (0, -0.28, a * 0.12), 0.02, 0.012, "plank", 0.003, up=(1, 0, 0), tone=0.75)
            for n in range(b.rng.randrange(4, 9)):
                bar(b, (-0.007, -0.05 - n * 0.026, a * 0.02 + n * 0.0015 * k), (-0.0075, -0.05 - n * 0.026, a * 0.02 + 0.012), 0.004, 0.002, "coal", 0.0,
                    ends=(False, False))
    # an apron on its peg
    tube(b, [(xw, 1.55, -1.98), (xw - 0.07, 1.57, -1.98)], 0.013, 8, "beam", tone=0.5)
    cloth(b, [[(xw - 0.05 - 0.018 * math.sin(j * 2.2) * min(1, i / 2), 1.555 - i * 0.14, -1.98 + (j - 3) * (0.018 + 0.028 * min(i, 4) / 4))
               for j in range(7)] for i in range(7)], "linen", 0.006, 0.3, 0.8)
    # hung from the beams over the bar
    for x, z in ((2.25, -0.45), (3.0, -0.45), (3.7, -0.45)):
        lathe(b, (x, 2.385, z), [(0.008, 0.02), (0.008, 0)], 8, "iron")
    ham(b, 2.25, 2.41, -0.45, 0.4, 20)
    ham(b, 2.95, 2.41, -0.45, 0.34, 100)
    sausages(b, 3.65, 2.41, -0.45, 0, 3)
    jx = [X0 + 0.32 + 0.74 * i for i in range(20)]
    near = lambda x: min(jx, key=lambda v: abs(v - x))
    for x, z in ((2.3, 0.5), (3.0, 1.5)):
        x = near(x)
        bar(b, (x - 0.02, 2.66, z - 0.3), (x - 0.02, 2.66, z + 0.3), 0.028, 0.028, "beam", 0.006)
        for s in (-0.25, 0.25):
            cord(b, (x - 0.02, 2.71, z + s), (x - 0.02, 2.66, z + s))
    sausages(b, near(2.3) - 0.02, 2.65, 0.5, 90, 3)
    herbs(b, near(3.0) - 0.02, 2.65, 1.3)
    herbs(b, near(3.0) - 0.02, 2.65, 1.5, 0.24)
    herbs(b, near(3.0) - 0.02, 2.65, 1.72, 0.34)
    onions(b, near(2.3), 2.71, 1.45)
    onions(b, near(3.7), 2.71, 2.0)
    herbs(b, near(2.3), 2.71, -1.2)
    ham(b, near(3.0), 2.71, 2.55, 0.36)
    # by the hearth too
    herbs(b, near(-6.2), 2.71, -2.3)
    herbs(b, near(-6.2), 2.71, -2.0, 0.24)
    onions(b, near(-5.6), 2.71, -3.0)


# ---------------------------------------------------------------- lights


def candle_hoop(b, x, y, z, r=0.48):
    for i in range(16):
        a0, a1 = TAU * i / 16, TAU * (i + 1) / 16
        bar(b, (x + math.cos(a0) * r, y, z + math.sin(a0) * r), (x + math.cos(a1) * r, y, z + math.sin(a1) * r), 0.06, 0.045, "beam", 0.01)
    hoop(b, (x, y + 0.028, z), r, 0.006, "iron", 32, sect=4)
    hook = V((x, CY, z))
    ring_at = V((x, y + 0.34, z))
    for i in range(3):
        a = TAU * i / 3 + 0.3
        chain(b, (x + math.cos(a) * r, y + 0.025, z + math.sin(a) * r), ring_at)
    hoop(b, ring_at, 0.035, 0.007, "iron", 12, axis=(0, 0, 1), sect=5)
    chain(b, ring_at + V((0, 0.03, 0)), hook)
    for i in range(7):
        a = TAU * i / 7
        cx, cz = x + math.cos(a) * r, z + math.sin(a) * r
        lathe(b, (cx, y + 0.022, cz), [(0.012, 0), (0.032, 0.014), (0.03, 0.02), (0.012, 0.012)], 12, "iron", cap0=True)
        candle(b, cx, y + 0.034, cz, b.rng.uniform(0.045, 0.085), 0.012, None)


def lantern(b, x, y, z):
    """An iron and horn lantern hanging from its ring at (x, y + 0.3, z)."""
    r, h = 0.075, 0.18
    for yy, k in ((y, 1.1), (y + h, 1.1)):
        lathe(b, (x, yy, z), [(0, -0.008), (r * k, -0.008), (r * k, 0.008), (0, 0.008)], 8, "iron", smooth=False, spin=math.pi / 8)
    for i in range(8):
        a = TAU * i / 8 + math.pi / 8
        tube(b, [(x + math.cos(a) * r, y, z + math.sin(a) * r), (x + math.cos(a) * r, y + h, z + math.sin(a) * r)], 0.0045, 5, "iron")
    hoop(b, (x, y + h * 0.5, z), r + 0.002, 0.003, "iron", 8, sect=4)
    lathe(b, (x, y + h, z), [(r * 1.15, 0.008), (r * 0.7, 0.05), (r * 0.2, 0.072), (r * 0.25, 0.085), (0, 0.09)], 12, "iron")
    hoop(b, (x, y + h + 0.108, z), 0.022, 0.0048, "iron", 12, axis=(0, 0, 1), sect=5)
    candle(b, x, y + 0.008, z, 0.07, 0.016, None)


def lights(b):
    candle_hoop(b, -2.25, 2.2, 1.0)
    # by the stair
    tube(b, [(-1.42, 2.36, Z0), (-1.42, 2.38, -4.34), (-1.42, 2.33, -4.3)], 0.011, 8, "iron")
    tube(b, [(-1.42, 2.14, Z0), (-1.42, 2.37, -4.4)], 0.008, 6, "iron")
    lantern(b, -1.42, 2.0, -4.31)
    # by the door
    tube(b, [(-0.72, 2.16, Z1), (-0.72, 2.18, 3.76), (-0.72, 2.13, 3.72)], 0.011, 8, "iron")
    tube(b, [(-0.72, 1.94, Z1), (-0.72, 2.17, 3.84)], 0.008, 6, "iron")
    lantern(b, -0.72, 1.8, 3.73)


# ---------------------------------------------------------------- round the hearth, the door end


def logs(b, x0, x1, z0, z1, rows):
    y = FY + 0.07
    for row in range(rows):
        z = z0 + 0.07 + 0.065 * (row % 2)
        while z < z1 - 0.06 - 0.05 * row:
            r = b.rng.uniform(0.055, 0.075)
            a = V((x0 + b.rng.uniform(0, 0.05), y, z))
            e = V((x1 - b.rng.uniform(0, 0.05), y + b.rng.uniform(-0.01, 0.01), z + b.rng.uniform(-0.02, 0.02)))
            tube(b, [a, a.lerp(e, 0.5), e], [r, r * 0.96, r * 0.93], 10, "beam", caps=(False, False))
            for p, way in ((a, -1), (e, 1)):
                lathe(b, p, [(r * 0.98, 0), (r * 0.9, 0.004), (0.0, 0.006)], 10, "plank", axis=(way, 0, 0), tone=b.tone(0.15, 0.7), grime=0.85)
            z += r * 2.0
        y += 0.115


def hearth_things(b):
    logs(b, -8.0, -7.6, -2.45, -1.62, 4)
    col(b, -8.05, -7.58, FY, FY + 0.5, -2.45, -1.6)
    # the dog's place: an old sack on straw
    blob(b, (-7.35, FY + 0.015, 3.15), 0.52, 0.05, 0.4, "straw", 24, 7, 0.14, flat=0.7, power=0.8, tone=0.35, yaw=0.4)
    blob(b, (-7.33, FY + 0.05, 3.15), 0.38, 0.045, 0.29, "wool", 22, 7, 0.14, flat=0.7, power=0.7, tone=0.22, yaw=0.2, grime=0.7, freq=7)
    for _ in range(260):
        a, r = b.rng.random() * TAU, b.rng.uniform(0.6, 1.15)
        p = V((-7.35 + math.cos(a) * 0.5 * r, FY + 0.01 + 0.03 * max(0, 1 - r), 3.15 + math.sin(a) * 0.4 * r))
        d = V((b.rng.uniform(-1, 1), b.rng.uniform(0, 0.3), b.rng.uniform(-1, 1))).normalized() * b.rng.uniform(0.04, 0.09)
        s = d.cross(UP).normalized() * 0.003
        p.x, p.z = max(p.x, X0 + 0.08), min(p.z, Z1 - 0.08)
        facing(b, [p - s, p + s, p + d], "straw", UP, tone=b.tone(0.3, 0.5))
    bowl(b, -6.65, FY, 3.4, 0.095, stew=False, mat="pot")
    # the ham bone it was given
    tube(b, [(-7.05, FY + 0.03, 2.75), (-6.95, FY + 0.028, 2.8), (-6.86, FY + 0.03, 2.82)], [0.022, 0.012, 0.02], 9, "wax", tone=0.45)
    # hung on the chimney breast and leaning by it: ladle, skimmer, poker, tongs, bellows, a pan
    for z, ln in ((0.86, 0.95), (0.96, 0.86)):
        tube(b, [(-7.12, FY + 0.02, z + 0.06), (-7.2, FY + ln, z)], 0.008, 7, "iron")
        hoop(b, (-7.205, FY + ln + 0.02, z - 0.002), 0.02, 0.005, "iron", 10, axis=(1, 0, 0), sect=4)
    bar(b, (-7.12, FY + 0.012, 0.9), (-7.11, FY + 0.012, 0.98), 0.02, 0.012, "iron", 0.003)
    y = 1.5
    for k, z in enumerate((-1.62, -1.52)):
        x = -7.03
        tube(b, [(-7.07, y + 0.04, z), (-7.04, y + 0.04, z), (x, y + 0.06, z)], 0.004, 5, "iron")
        tube(b, [(x, y + 0.04, z), (x, y - 0.42, z)], 0.006, 7, "iron")
        if k == 0:
            lathe(b, (x, y - 0.47, z), [(0.0, -0.02), (0.035, -0.008), (0.048, 0.018), (0.042, 0.018), (0.0, -0.006)], 14, "iron")
        else:
            lathe(b, (x, y - 0.46, z), [(0, 0), (0.06, 0.004), (0.062, 0.008), (0, 0.006)], 16, "iron", axis=(1, 0, 0.0))
    # bellows lying on the settle side of the hearth
    with b.at(-6.85, FY + 0.01, 0.62, 35):
        for yy in (0.0, 0.07):
            lathe(b, (0, yy, 0), [(0, 0), (0.11, 0), (0.115, 0.012), (0.11, 0.022), (0, 0.022)], 18, "plank", tone=0.45)
            bar(b, (0.08, yy + 0.011, 0), (0.24, yy + 0.011, 0), 0.04, 0.02, "plank", 0.006)
        lathe(b, (0, 0.022, 0), [(0.095, 0), (0.112, 0.012), (0.09, 0.024), (0.11, 0.036), (0.095, 0.048)], 18, "leather", tone=0.45)
        tube(b, [(-0.1, 0.045, 0), (-0.2, 0.04, 0)], [0.018, 0.008], 9, "iron")
    # trivet and a three legged pan on the hearth
    for p in ((-7.25, FY + 0.12, 0.3),):
        hoop(b, (p[0], p[1] + 0.07, p[2]), 0.09, 0.008, "iron", 18, sect=5)
        for i in range(3):
            a = TAU * i / 3
            tube(b, [(p[0] + math.cos(a) * 0.11, p[1], p[2] + math.sin(a) * 0.11), (p[0] + math.cos(a) * 0.085, p[1] + 0.07, p[2] + math.sin(a) * 0.085)],
                 0.007, 6, "iron")
        crock(b, p[0], p[1] + 0.078, p[2], 0.085, 0.13, lid=True)
    # a low block with a bowl beside the fire
    lathe(b, (-6.75, FY, -1.02), [(0.17, 0), (0.165, 0.3), (0.15, 0.32)], 18, "beam", rough=0.05, cap1=True, smooth=False)
    col(b, -6.92, -6.58, FY, FY + 0.32, -1.19, -0.85)
    bowl(b, -6.75, FY + 0.32, -1.02, 0.09)
    # on the mantel
    y = 1.912
    candle(b, -7.12, y, -1.55, 0.1, 0.015, "stick")
    jug(b, -7.18, y, -1.2, 30, 0.8)
    for k, z in enumerate((-0.75, -0.35, 0.05)):
        plate(b, -7.3, y + 0.12, z, 0.125, "pewter" if k != 1 else "pot", axis=(1, 0.25, 0))
    crock(b, -7.15, y, 0.45, 0.065, 0.12)
    mug(b, -7.1, y, 0.68, kind=0)
    mug(b, -7.14, y, 0.86, kind=2)
    # the cloak on its peg and a hat, west of the door
    bar(b, (-3.95, 1.78, Z1 - 0.02), (-3.05, 1.78, Z1 - 0.02), 0.028, 0.1, "plank", 0.008, up=(0, 1, 0), segs=4)
    for x in (-3.82, -3.5, -3.18):
        tube(b, [(x, 1.77, Z1 - 0.03), (x, 1.79, 3.89), (x, 1.815, 3.87)], [0.016, 0.013, 0.017], 8, "beam", tone=0.55)
    garment(b, V((-3.5, 1.8, 3.87)), V((1, 0, 0)), V((0, 0, -1)), 1.22, 0.33, "wool", 0.3, 4)
    blob(b, (-3.5, 1.72, 3.85), 0.1, 0.09, 0.07, "wool", 14, 8, 0.12, tone=0.28)
    lathe(b, (-3.18, 1.69, 3.9), [(0.17, 0), (0.16, 0.012), (0.085, 0.02), (0.08, 0.085), (0.05, 0.11), (0, 0.115)], 24, "straw", axis=(0, 0.25, -1))
    # a broom under the lantern, and muddy clogs
    tube(b, [(-0.9, FY + 0.34, 3.82), (-0.86, FY + 1.42, 3.96)], 0.014, 9, "plank", tone=0.6)
    for i in range(130):
        a, r = b.rng.random() * TAU, b.rng.random() ** 0.5
        top = V((-0.9 + math.cos(a) * r * 0.025, FY + 0.38, 3.81 + math.sin(a) * r * 0.025))
        end = V((-0.915 + math.cos(a) * r * 0.11, FY + 0.005, 3.77 + math.sin(a) * r * 0.075))
        tube(b, [top, top.lerp(end, 0.5) + V((0, 0, -0.01)), end], [0.0035, 0.003, 0.0015], 3, "straw", tone=b.tone(0.2, 0.4), caps=(False, False))
    for yy, r in ((0.3, 0.035), (0.37, 0.028)):
        hoop(b, (-0.899, FY + yy, 3.815), r, 0.006, "straw", 14, sect=4, tone=0.25)
    for x, turn in ((-3.62, 8), (-3.42, -10)):
        with b.at(x, FY, 3.78, turn):
            blob(b, (0, 0.04, 0), 0.056, 0.045, 0.14, "plank", 14, 8, 0.03, flat=0.7, tone=0.35, grime=0.75)
            hoop(b, (0, 0.074, 0.04), 0.036, 0.012, "leather", 14, sect=6, tone=0.4, squash=1.3)


def sills(b):
    """A thing or two on the window sills."""
    y = 0.95 - 0.12 + 0.055
    jug(b, -7.15, y, 4.1, 200, 0.75)
    crock(b, -4.6, y, 4.09, 0.06, 0.1)
    apple(b, -4.9, y, 4.08)
    apple(b, -4.82, y, 4.12, 0.03)
    candle(b, 0.8, y, 4.1, 0.06)
    for k in range(3):
        plate(b, 3.1, y + 0.012 * k, 4.09, 0.09, "plank")


# ---------------------------------------------------------------- the front door


def front_door(b):
    x0, x1, y0, y1 = DOOR
    zf, zl = Z1, 4.22
    # stone jambs splayed to the frame, a timber lintel over
    for x, s in ((x0, -1), (x1, 1)):
        y = FY - 0.05
        while y < y1 + 0.03:
            h = min(b.rng.uniform(0.26, 0.4), y1 + 0.04 - y)
            if y1 + 0.04 - y - h < 0.12:
                h = y1 + 0.04 - y
            q = [V((x + s * 0.06, y + 0.004, zf - 0.012)), V((x - s * 0.005, y + 0.004, zl + 0.07)),
                 V((x - s * 0.005, y + h - 0.004, zl + 0.07)), V((x + s * 0.06, y + h - 0.004, zf - 0.012))]
            tn = b.tone(0.18)
            facing(b, q, "ashlar", (-s, 0, -0.1), tone=tn)
            facing(b, [q[0], q[3], q[3] + V((s * 0.13, 0, 0)), q[0] + V((s * 0.13, 0, 0))], "ashlar", (0, 0, -1), tone=tn)
            y += h
        facing(b, [(x + s * 0.09, FY, zf), (x + s * 0.02, FY, zl + 0.08), (x + s * 0.02, y1 + 0.05, zl + 0.08), (x + s * 0.09, y1 + 0.05, zf)], "coal", (-s, 0, 0), grime=0.3)
    bar(b, (x0 - 0.24, y1 + 0.075, zf + 0.04), (x1 + 0.24, y1 + 0.075, zf + 0.04), 0.14, 0.16, "beam", 0.022, segs=10, adze=0.006, grime=0.8)
    facing(b, [(x0 - 0.12, y1 + 0.03, zf), (x1 + 0.12, y1 + 0.03, zf), (x1 + 0.12, y1 + 0.03, zl + 0.09), (x0 - 0.12, y1 + 0.03, zl + 0.09)], "beam", (0, -1, 0), grime=0.4)
    # the dark behind, so that no crack shows out
    facing(b, [(x0 - 0.1, 0.1, zl + 0.085), (x1 + 0.1, 0.1, zl + 0.085), (x1 + 0.1, y1 + 0.1, zl + 0.085), (x0 - 0.1, y1 + 0.1, zl + 0.085)], "coal", (0, 0, -1), grime=0.25)
    # threshold
    stone_top(b, x0 - 0.02, (x0 + x1) / 2, zf - 0.04, zl + 0.08, FY + 0.012, "ashlar")
    stone_top(b, (x0 + x1) / 2, x1 + 0.02, zf - 0.04, zl + 0.08, FY + 0.012, "ashlar")
    # two leaves of planks; their inner face is at zl
    mid = (x0 + x1) / 2
    for a, c, hinge in ((x0 + 0.004, mid - 0.004, -1), (mid + 0.004, x1 - 0.004, 1)):
        u = a
        k = 0
        while u < c - 0.01:
            wd = (c - a) / 4
            bar(b, (u + wd / 2, FY + 0.018, zl + 0.027), (u + wd / 2, y1 - 0.008, zl + 0.027), wd - 0.005, 0.054, "boards", 0.008, up=(0, 0, 1), segs=8,
                adze=0.0025, tone=b.tone(0.14, 0.44), grime=0.9)
            u += wd
        hu = a if hinge < 0 else c
        for y in (FY + 0.28, FY + 1.12, y1 - 0.26):
            end = hu - hinge * (c - a) * 0.82
            bar(b, (hu, y, zl - 0.006), (end, y, zl - 0.006), 0.062, 0.012, "iron", 0.003, up=(0, 0, 1), taper=0.55, tone=0.35)
            lathe(b, (end, y, zl - 0.006), [(0.03, -0.006), (0.03, 0.006), (0.0, 0.009)], 10, "iron", axis=(0, 0, -1), tone=0.35)
            for f in (0.1, 0.3, 0.5, 0.7, 0.9):
                lathe(b, (hu + (end - hu) * f, y, zl - 0.012), [(0.012, 0), (0.008, 0.007), (0, 0.009)], 8, "iron", axis=(0, 0, -1), tone=0.45)
            tube(b, [(hu - hinge * 0.0, y - 0.07, zl - 0.012), (hu, y + 0.07, zl - 0.012)], 0.017, 10, "iron", tone=0.3)
        for y in (FY + 0.62, FY + 1.6):
            for i in range(8):
                lathe(b, (a + (c - a) * (i + 0.5) / 8, y, zl), [(0.011, 0), (0.007, 0.006), (0, 0.008)], 8, "iron", axis=(0, 0, -1), tone=0.45)
    # the drawbar, drawn back into its socket in the west jamb, and the brackets that wait for it
    by = 1.45
    bar(b, (x0 - 0.07, by, zl - 0.066), (x0 + 0.46, by, zl - 0.066), 0.075, 0.095, "beam", 0.012, up=(0, 1, 0), segs=5, adze=0.003, tone=0.55)
    tube(b, [(x0 + 0.42, by - 0.01, zl - 0.11), (x0 + 0.42, by - 0.09, zl - 0.112)], [0.008, 0.012], 8, "beam")
    for x in (x0 + 0.22, mid - 0.17, mid + 0.17, x1 - 0.14):
        for dx in (-0.001,):
            bar(b, (x, by - 0.075, zl - 0.02), (x, by - 0.058, zl - 0.02), 0.04, 0.04, "iron", 0.004)
            bar(b, (x, by - 0.055, zl - 0.004), (x, by - 0.055, zl - 0.125), 0.04, 0.012, "iron", 0.002)
            bar(b, (x, by - 0.062, zl - 0.119), (x, by + 0.03, zl - 0.119), 0.04, 0.012, "iron", 0.002, up=(0, 0, 1))
            lathe(b, (x, by - 0.075, zl), [(0.012, 0), (0.008, 0.007), (0, 0.009)], 8, "iron", axis=(0, 0, -1), tone=0.45)
    # the ring handle's plate and staple on the opening (east) leaf; the ring itself is the game's
    rx, ry, rz = -1.93, 1.15, 4.185
    sy = ry + 0.075
    lathe(b, (rx, sy, zl), [(0.043, 0), (0.04, 0.005), (0.022, 0.007), (0.014, 0.012), (0, 0.013)], 20, "iron", axis=(0, 0, -1), tone=0.3)
    for k in range(6):
        a = TAU * k / 6 + 0.5
        lathe(b, (rx + math.cos(a) * 0.031, sy + math.sin(a) * 0.031, zl - 0.004), [(0.0055, 0), (0.004, 0.004), (0, 0.005)], 6, "iron", axis=(0, 0, -1), tone=0.5)
    tube(b, [(rx - 0.012, sy - 0.002, zl - 0.008), (rx - 0.012, sy + 0.006, rz), (rx, sy + 0.012, rz - 0.004), (rx + 0.012, sy + 0.006, rz),
             (rx + 0.012, sy - 0.002, zl - 0.008)], 0.0045, 7, "iron", tone=0.35)
    # a thumb latch on the other leaf
    bar(b, (mid - 0.3, 1.2, zl - 0.025), (mid - 0.03, 1.2, zl - 0.025), 0.035, 0.012, "iron", 0.003, up=(0, 0, 1))
    bar(b, (mid + 0.035, 1.17, zl - 0.02), (mid + 0.035, 1.24, zl - 0.02), 0.02, 0.04, "iron", 0.004, up=(0, 0, 1))
    col(b, x0 - 0.1, x1 + 0.1, FY, y1 + 0.2, zl - 0.02, zl + 0.25)


def furnish(b, west, south):
    front = Face((X1, Z1), (X0, Z1), 0.13, CY)
    left = Face((X0, Z1), (X0, Z0), 0.13, CY)
    front_door(b)
    tables(b)
    settle(b, -7.35, -5.95, 1.22)
    bar_things(b, west, south)
    lights(b)
    hearth_things(b)
    sills(b)
    dado(b, front, front.u(-4.0, Z1), front.u(-7.95, Z1), 0.72)
    dado(b, left, left.u(X0, 3.9), left.u(X0, 1.15), 0.72)
    dado(b, front, front.u(1.6, Z1), front.u(0.0, Z1), 0.72)
    back = Face((X0, Z0), (X1, Z0), 0.13, CY)
    dado(b, back, back.u(-8.0, Z0), back.u(-5.45, Z0))
    dado(b, back, back.u(-1.6, Z0), back.u(1.8, Z0))
    straw(b)


# ---------------------------------------------------------------- the rooms upstairs


def basket(b, x, y, z, r=0.15, h=0.13):
    """A wicker basket of apples: rods woven round stakes."""
    for i in range(int(h / 0.014)):
        yy = y + 0.008 + i * 0.014
        rr = r * (0.82 + 0.18 * i * 0.014 / h)
        pts = [(x + math.cos(a) * (rr + 0.005 * math.sin(a * 9 + i * math.pi)), yy, z + math.sin(a) * (rr + 0.005 * math.sin(a * 9 + i * math.pi)))
               for a in [TAU * k / 36 for k in range(37)]]
        tube(b, pts, 0.007, 4, "straw", tone=b.tone(0.15, 0.35), caps=(False, False))
    hoop(b, (x, y + h + 0.012, z), r + 0.003, 0.012, "straw", 28, sect=6, tone=0.3)
    facing(b, [(x + math.cos(TAU * k / 16) * r * 0.8, y + 0.012, z + math.sin(TAU * k / 16) * r * 0.8) for k in range(16)], "straw", UP, grime=0.5)
    for i in range(14):
        a, d = i * 2.39996, math.sqrt(i / 14) * r * 0.72
        apple(b, x + math.cos(a) * d, y + h - 0.055 + (0.035 if i < 5 else 0), z + math.sin(a) * d)


def chest(b, x, z, turn, w=0.95, d=0.45, h=0.5, y=UY):
    with b.at(x, y, z, turn):
        for k in range(3):
            bar(b, (-w / 2 + 0.03, 0.09 + k * 0.135 + 0.0, d / 2 - 0.015), (w / 2 - 0.03, 0.09 + k * 0.135, d / 2 - 0.015), 0.03, 0.13, "plank", 0.006, segs=6, tone=b.tone(0.12, 0.45))
            bar(b, (-w / 2 + 0.03, 0.09 + k * 0.135, -d / 2 + 0.015), (w / 2 - 0.03, 0.09 + k * 0.135, -d / 2 + 0.015), 0.03, 0.13, "plank", 0.006, segs=3, tone=b.tone(0.12, 0.45))
            for s in (-1, 1):
                bar(b, (s * (w / 2 - 0.02), 0.09 + k * 0.135, -d / 2), (s * (w / 2 - 0.02), 0.09 + k * 0.135, d / 2), 0.03, 0.13, "plank", 0.006, segs=2)
        for sx in (-1, 1):
            for sz in (-1, 1):
                bar(b, (sx * (w / 2 - 0.03), 0, sz * (d / 2 - 0.02)), (sx * (w / 2 - 0.03), h - 0.06, sz * (d / 2 - 0.02)), 0.065, 0.055, "beam", 0.012, up=(0, 0, 1), segs=3)
        for k in range(2):  # the lid, two boards
            bar(b, (-w / 2 - 0.015, h - 0.035, -d / 4 + k * d / 2), (w / 2 + 0.015, h - 0.035, -d / 4 + k * d / 2), d / 2 - 0.002, 0.055, "plank", 0.016, segs=10, tone=0.55)
        for sx in (-0.3, 0.3):
            bar(b, (sx * w, h - 0.006, -d / 2 - 0.004), (sx * w, h - 0.006, d / 2 + 0.004), 0.04, 0.006, "iron", 0.0015, segs=4)
            bar(b, (sx * w, 0.05, d / 2 + 0.004), (sx * w, h - 0.01, d / 2 + 0.004), 0.04, 0.006, "iron", 0.0015, up=(0, 0, 1), segs=3)
            for yy in (0.1, 0.24, 0.38):
                lathe(b, (sx * w, yy, d / 2 + 0.006), [(0.008, 0), (0.005, 0.005), (0, 0.006)], 6, "iron", axis=(0, 0, 1))
        block(b, (-0.045, h - 0.16, d / 2 - 0.002), (0.045, h - 0.06, d / 2 + 0.01), "iron", 0.003)
        hoop(b, (0, h - 0.15, d / 2 + 0.02), 0.025, 0.005, "iron", 12, axis=(0, 0, 1), sect=5)
    hx, hz = (w / 2, d / 2) if int(turn) % 180 == 0 else (d / 2, w / 2)
    col(b, x - hx, x + hx, y, y + h, z - hz, z + hz)


def garment(b, q, along, out, ln, wide, mat, tone, seed):
    """A cloak or shirt caught on a peg: gathered at the top, falling in folds."""
    g, gr = [], []
    n, m = 14, 19
    for a in range(n):
        f = a / (n - 1)
        wd = 0.03 + wide * min(1, f * 1.9) ** 0.7 * (1 - 0.12 * math.sin(math.pi * f))
        row, shade = [], []
        for j in range(m):
            u = j / (m - 1) - 0.5
            fold = math.sin(u * 17 + seed * 2 + math.sin(f * 3) * 0.8)
            deep = 0.012 + 0.048 * min(1, f * 1.4)
            hem = (0.05 * noise.noise(V((u * 7, seed, 0))) - 0.08 * u * u) * (f ** 3)
            row.append(q + along * (u * 2 * wd) + V((0, -f * ln - hem + 0.05 * abs(u) * (1 - f) * -1, 0)) + out * (fold * deep * (0.5 + 0.5 * abs(math.cos(u * 3)))))
            shade.append(0.62 + 0.38 * min(1.0, 0.5 + fold * 0.8))
        g.append(row)
        gr.append(shade)
    cloth(b, g, mat, 0.01, tone, gr)


def pegs(b, p, along, out, n=3, what=()):
    p, along, out = V(p), V(along).normalized(), V(out).normalized()
    bar(b, p - along * 0.08 + out * 0.012, p + along * (0.3 * (n - 1) + 0.08) + out * 0.012, 0.024, 0.09, "plank", 0.006, up=(0, 1, 0), segs=4)
    for i in range(n):
        q = p + along * 0.3 * i
        tube(b, [q + out * 0.02, q + out * 0.09 + V((0, 0.02, 0)), q + out * 0.11 + V((0, 0.045, 0))], [0.014, 0.012, 0.016], 8, "beam", tone=0.55)
    for i, kind, ln, tone in what:
        q = p + along * 0.3 * i + out * 0.085
        mat = "linen" if kind == "shirt" else "wool"
        garment(b, q, along, out, ln, 0.2, mat, tone, i)


def bed(b):
    """A box bed along the east side of the guest room, head to the front wall."""
    x0, x1, z0, z1 = 0.25, 1.3, 1.85, 3.95
    y = UY
    for x in (x0, x1):
        for z, top in ((z0, 0.72), (z1, 1.05)):
            bar(b, (x, y, z), (x, y + top, z), 0.1, 0.1, "beam", 0.02, up=(0, 0, 1), segs=4, adze=0.004)
            lathe(b, (x, y + top, z), [(0.042, 0), (0.058, 0.014), (0.032, 0.038), (0.048, 0.07), (0.03, 0.095), (0, 0.1)], 16, "beam", tone=0.55)
        bar(b, (x, y + 0.36, z0), (x, y + 0.36, z1), 0.06, 0.22, "plank", 0.012, segs=12, tone=0.45)
    for z, top in ((z0, 0.6), (z1, 0.92)):
        x = x0 + 0.05
        while x < x1 - 0.06:
            wd = min(0.19, x1 - 0.05 - x)
            bar(b, (x + wd / 2, y + 0.22, z), (x + wd / 2, y + top, z), wd - 0.005, 0.035, "boards", 0.007, up=(0, 0, 1), segs=3, tone=b.tone(0.15, 0.5))
            x += wd
        bar(b, (x0, y + top + 0.025, z), (x1, y + top + 0.025, z), 0.07, 0.055, "beam", 0.016, up=(0, 0, 1), segs=8, adze=0.003)
    # straw mattress, a sheet, the wool blanket and the bolster
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    blob(b, (cx, y + 0.46, cz), 0.5, 0.11, 1.01, "linen", 36, 12, 0.035, flat=0.5, power=0.3, tone=0.4, freq=8)
    nx, nz = 17, 21

    def cover(i, j, lift=0.0, zz0=z0 + 0.06, zz1=z1 - 0.55, hang=0.2):
        u = i / (nx - 1)
        v = j / (nz - 1)
        xx = x0 - 0.075 + (x1 - x0 + 0.11) * u
        z = zz0 + (zz1 - zz0) * v
        edge = max(0.0, (x0 + 0.06 - xx) / 0.135)  # over the open side it falls
        yy = y + 0.575 + lift + noise.noise(V((xx * 5, z * 5, lift * 9))) * 0.022 + 0.012 * math.sin(xx * 9 + z * 4) - edge * edge * hang
        if xx > x1 - 0.12:
            yy -= (xx - x1 + 0.12) * 0.6
        return V((xx, yy, z))

    cloth(b, [[cover(i, j) for j in range(nz)] for i in range(nx)], "wool", 0.018, 0.34)
    cloth(b, [[cover(i, j, 0.022, z1 - 0.72, z1 - 0.5, 0.21) for j in range(nz)] for i in range(nx)], "linen", 0.012, 0.6)
    cloth(b, [[cover(i, j, 0.028, z0 + 0.05, z0 + 0.62, 0.3) for j in range(nz)] for i in range(nx)], "wool", 0.022, 0.16)
    lathe(b, (x0 + 0.08, y + 0.64, z1 - 0.26), [(0, 0), (0.07, 0.015), (0.115, 0.09), (0.12, 0.45), (0.115, 0.8), (0.07, 0.875), (0, 0.89)], 20, "linen",
          axis=(1, 0, 0), rough=0.04, tone=0.62)
    for f in (0.1, 0.79):
        hoop(b, (x0 + 0.08 + f, y + 0.64, z1 - 0.26), 0.113, 0.005, "straw", 20, axis=(1, 0, 0), sect=4)
    col(b, x0 - 0.05, x1 + 0.05, y, y + 0.62, z0 - 0.05, z1 + 0.05)
    col(b, x0 - 0.05, x1 + 0.05, y, y + 1.0, z1 - 0.05, z1 + 0.05)


def rug(b, cx, cz, w, d, turn=0.0):
    with b.at(cx, UY, cz, turn):
        nx, nz = 16, 22
        stripes = lambda j: 0.02 if (j % 7) in (2, 3) else 0.6 if j % 7 == 5 else 0.22
        for j in range(nz - 1):
            g = [[V((-w / 2 + w * i / (nx - 1), 0.009 + 0.006 * noise.noise(V((i * 0.6, (j + k) * 0.6, 0))), -d / 2 + d * (j + k) / (nz - 1))) for k in (0, 1)]
                 for i in range(nx)]
            for i in range(nx - 1):
                q = [g[i][0], g[i][1], g[i + 1][1], g[i + 1][0]]
                facing(b, q, "wool", UP, tone=stripes(j), grime=0.35 if j % 7 in (2, 3) else 0.75)
        for s in (-1, 1):
            for i in range(44):
                x = -w / 2 + w * (i + 0.5) / 44
                tube(b, [(x, 0.009, s * d / 2), (x + b.rng.uniform(-0.01, 0.01), 0.004, s * (d / 2 + b.rng.uniform(0.04, 0.07)))], 0.0028, 4, "wool", tone=0.6)


def furnish_up(b):
    y = UY
    # the guest room
    bed(b)
    rug(b, -0.45, 2.7, 0.95, 1.45, 4)
    ty = y + 0.72
    for k in range(3):
        bar(b, (-3.3 + k * 0.175 + 0.09, ty - 0.022, 3.2), (-3.3 + k * 0.175 + 0.09, ty - 0.022, 4.05), 0.171, 0.044, "plank", 0.008, segs=6, tone=b.tone(0.12, 0.5))
    for x in (-3.24, -2.84):
        for z in (3.26, 3.99):
            tube(b, [(x + (x + 3.04) * 0.12, y, z), (x, ty - 0.04, z)], [0.024, 0.031], 9, "beam")
    for z in (3.28, 3.97):
        bar(b, (-3.22, ty - 0.085, z), (-2.86, ty - 0.085, z), 0.025, 0.07, "beam", 0.006)
    col(b, -3.32, -2.76, y, ty, 3.2, 4.05)
    stool_round(b, -2.45, 3.55, 0.16, 0.45, 20, 3, y=y)
    # wash bowl and ewer, a towel, a candle
    lathe(b, (-3.03, ty, 3.45), [(0, 0.006), (0.07, 0), (0.09, 0.012), (0.155, 0.072), (0.175, 0.082), (0.167, 0.088), (0.14, 0.072), (0.08, 0.022), (0, 0.018)], 32, "pewter")
    jug(b, -3.1, ty, 3.85, 150, 1.0)
    candle(b, -2.88, ty, 3.95, 0.11, 0.015, "stick")
    cloth(b, [[(-2.95 + 0.07 * j + 0.004 * math.sin(i * 2), ty + 0.006 if i < 3 else ty - 0.075 * (i - 2), 3.33 - 0.05 * min(i, 3) - 0.004 * (i > 2) * i) for j in range(4)]
              for i in range(7)], "linen", 0.004, 0.62)
    chest(b, -0.83, 4.3, 180, 0.9, 0.44, 0.48)
    cloth(b, [[(-1.1 + 0.09 * j, y + 0.492 + 0.006 * math.sin(i * 2 + j * 3), 4.16 + 0.05 * i) for j in range(6)] for i in range(5)], "wool", 0.03, 0.25)
    chest(b, 0.77, 1.4, 180, 0.8, 0.4, 0.42)
    candle(b, 0.6, y + 0.42, 1.4, 0.07)
    mug(b, 0.95, y + 0.42, 1.45)
    pegs(b, (-3.4, y + 1.66, 1.2), (0, 0, 1), (1, 0, 0), 4, [(0, "cloak", 1.05, 0.22), (1, "shirt", 0.8, 0.55), (3, "cloak", 0.6, 0.38)])
    lathe(b, (-3.29, y + 1.66, 1.8), [(0.15, -0.01), (0.14, 0.004), (0.075, 0.012), (0.07, 0.07), (0.04, 0.095), (0, 0.1)], 24, "wool", axis=(1, 0.3, 0), tone=0.18)
    # chamber pot, half under the bed; boots
    lathe(b, (0.12, y, 2.15), [(0, 0.004), (0.075, 0), (0.1, 0.03), (0.098, 0.09), (0.082, 0.11), (0.115, 0.135), (0.1, 0.137), (0.073, 0.11), (0.085, 0.04), (0, 0.02)],
          24, "pot", tone=0.62)
    hoop(b, (0.0, y + 0.085, 2.15), 0.032, 0.009, "pot", 14, axis=(0, 0, 1), sect=6)
    for x, turn in ((-3.2, 80), (-3.18, 98)):
        with b.at(x, y, 1.45 + (turn - 80) * 0.01, turn):
            blob(b, (0, 0.04, 0), 0.055, 0.045, 0.14, "leather", 14, 8, 0.05, flat=0.7, tone=0.35)
            tube(b, [(0, 0.05, -0.07), (0, 0.19, -0.085), (0, 0.27, -0.09)], [0.05, 0.055, 0.058], 12, "leather", tone=0.4, caps=(False, False))
            tube(b, [(0, 0.268, -0.09), (0, 0.19, -0.085)], [0.05, 0.045], 12, "coal", tone=0.3, caps=(False, False))
    # a shelf over the table side
    shelf(b, (-3.395, y + 1.45, 3.05), (-3.395, y + 1.45, 3.95), (1, 0, 0), 0.16)
    crock(b, -3.31, y + 1.468, 3.25, 0.055, 0.1)
    bottle(b, -3.31, y + 1.468, 3.5, 0.8)
    mug(b, -3.31, y + 1.468, 3.75)
    for x, z in ((-2.9, 2.0), (-2.6, 2.0)):
        herbs(b, x, TY - 0.17, 1.9)
    # a woven cloth on the wall behind the bed, on its rod
    cloth(b, [[(1.315 - 0.014 * math.sin(j * 1.4) * min(1, i / 3), y + 1.62 - 0.17 * i, 2.1 + 0.19 * j) for j in range(10)] for i in range(7)], "wool", 0.012,
          0.12, 0.85)
    for yy, t in ((1.45, 0.62), (0.76, 0.62)):
        cloth(b, [[(1.303, y + yy - 0.05 * i, 2.1 + 0.19 * j) for j in range(10)] for i in range(2)], "wool", 0.004, t)
    tube(b, [(1.32, y + 1.635, 2.02), (1.32, y + 1.635, 3.89)], 0.014, 8, "beam", tone=0.4)
    # under the window: a bench with a basket of apples and folded linen
    with b.at(-3.14, y, 0.9, 90):
        bar(b, (-0.55, 0.43, 0), (0.55, 0.43, 0), 0.3, 0.05, "plank", 0.012, segs=8)
        for s_ in (-1, 1):
            bar(b, (s_ * 0.42, 0, 0), (s_ * 0.42, 0.41, 0), 0.24, 0.045, "boards", 0.01, up=(1, 0, 0), taper=0.85, segs=2)
        basket(b, -0.25, 0.455, 0.0)
        for k in range(3):
            blob(b, (0.27, 0.47 + k * 0.032, 0), 0.17 - k * 0.012, 0.02, 0.12, "linen", 16, 5, 0.04, power=0.35, tone=0.4 + 0.1 * k)
    col(b, -3.3, -2.98, y, y + 0.46, 0.35, 1.45)
    # the landing
    chest(b, -8.05, -4.0, 90, 0.95, 0.46, 0.52)
    sack(b, -7.95, y, -2.15, 0.2, 0.55)
    sack(b, -7.5, y, -4.55, 0.18, 0.48, 40)
    bucket(b, -6.9, y, -4.62, 0.13, 0.25, water=False)
    # a broom and a bench on the landing
    with b.at(-4.6, y, -2.08, 0):
        bar(b, (-0.6, 0.43, 0), (0.6, 0.43, 0), 0.27, 0.05, "plank", 0.012, segs=8)
        for s in (-1, 1):
            bar(b, (s * 0.45, 0, 0), (s * 0.45, 0.41, 0), 0.22, 0.045, "boards", 0.01, up=(1, 0, 0), taper=0.85, segs=2)
        bar(b, (-0.45, 0.16, 0), (0.45, 0.16, 0), 0.035, 0.08, "beam", 0.008, segs=4)
    col(b, -5.2, -4.0, y, y + 0.46, -2.22, -1.95)
    crock(b, -4.2, y + 0.455, -2.07, 0.075, 0.15)
    pegs(b, (-7.6, y + 1.65, -1.9), (1, 0, 0), (0, 0, -1), 3, [(0, "cloak", 0.95, 0.3), (2, "shirt", 0.65, 0.5)])
    # the passage: a chest, a candle on its bracket
    chest(b, 7.35, -2.12, 180, 0.85, 0.42, 0.48)
    mug(b, 7.5, y + 0.48, -2.12)
    x, z = 0.0, -1.9
    bar(b, (x, y + 1.35, z - 0.012), (x, y + 1.62, z - 0.012), 0.075, 0.024, "plank", 0.006, up=(0, 0, -1))
    bar(b, (x, y + 1.46, z - 0.02), (x, y + 1.46, z - 0.16), 0.05, 0.022, "beam", 0.006)
    bar(b, (x, y + 1.37, z - 0.02), (x, y + 1.455, z - 0.12), 0.03, 0.025, "beam", 0.006)
    candle(b, x, y + 1.472, z - 0.12, 0.1)
    bar(b, (-6.6, y + 1.3, UZ0 + 0.012), (-6.6, y + 1.55, UZ0 + 0.012), 0.075, 0.024, "plank", 0.006, up=(0, 0, 1))
    bar(b, (-6.6, y + 1.42, UZ0 + 0.02), (-6.6, y + 1.42, UZ0 + 0.16), 0.05, 0.022, "beam", 0.006)
    candle(b, -6.6, y + 1.432, UZ0 + 0.12, 0.09)
    # plaited rush mats before the doors, a broom and a pail left standing
    for x, z in ((1.0, -3.0), (2.8, -2.1), (6.1, -2.1), (-5.2, -2.1)):
        for i in range(9):
            zz = z - 0.14 + i * 0.035
            tube(b, [(x - 0.3 + 0.06 * k, y + 0.01 + 0.004 * ((i + k) % 2), zz + 0.004 * math.sin(k + i)) for k in range(11)], 0.012, 5, "straw",
                 tone=b.tone(0.15, 0.3), grime=0.75)
    bucket(b, 4.3, y, -3.03, 0.13, 0.25)
    tube(b, [(4.65, y + 0.3, -3.03), (4.66, y + 1.4, -3.17)], 0.013, 8, "plank", tone=0.55)
    for i in range(70):
        a, r = b.rng.random() * TAU, b.rng.random() ** 0.5
        top = V((4.65 + math.cos(a) * r * 0.022, y + 0.33, -3.03 + math.sin(a) * r * 0.022))
        tube(b, [top, V((4.64 + math.cos(a) * r * 0.1, y + 0.006, -3.0 + math.sin(a) * r * 0.08))], [0.0035, 0.0015], 3, "straw",
             tone=b.tone(0.2, 0.4), caps=(False, False))
    hoop(b, (4.649, y + 0.27, -3.028), 0.032, 0.006, "straw", 12, sect=4, tone=0.25)
    herbs(b, -7.2, TY - 0.2, -3.0)
    onions(b, -6.7, TY - 0.05, -4.5)


# ---------------------------------------------------------------- upstairs

# the doors: number, wall (z), middle x, which way the passage is from it, open
DOORS = [(1, -1.9, -5.2, -1, False), (2, -3.2, 1.0, 1, False), (3, -1.9, -2.7, -1, True), (4, -1.9, 2.8, -1, False), (5, -1.9, 6.1, -1, False)]
DW, DH = 0.95, 1.92
GZ = -1.83  # the guest side of door III's wall


def partition(b, a, e, doors=(), posts=True, tone=0.6, mat="smoke"):
    """One side of a thin timber framed wall (its face as in Face). doors: x of each doorway in it."""
    w = Face(a, e, UY - 0.03, TY)
    doors = [w.u(x, a[1]) for x in doors]
    holes = [(u - DW / 2, u + DW / 2, UY - 0.03, UY + DH) for u in doors]
    w.draw(b, mat, holes=holes, step=0.3, tone=tone, over=0.0, wave=0.008)
    if posts:
        marks = [0.07, w.L - 0.07] + [u + s * (DW / 2 + 0.065) for u in doors for s in (-1, 1)]
        u = 1.5
        while u < w.L - 0.6:
            if all(abs(u - m) > 0.55 for m in marks) and all(abs(u - d) > DW for d in doors):
                marks.append(u)
            u += 1.45
        for m in marks:
            bar(b, w.pt(m, UY, 0.012), w.pt(m, TY, 0.012), 0.12, 0.035, "beam", 0.01, up=w.n, segs=8, adze=0.004, tone=b.tone(0.12, 0.48))
        bar(b, w.pt(0, TY - 0.1, 0.018), w.pt(w.L, TY - 0.1, 0.018), 0.05, 0.14, "beam", 0.012, segs=12, adze=0.005)
        spans = [(0.0, w.L)]
        for d in doors:
            spans = [s for p, q in spans for s in ((p, min(q, d - DW / 2 - 0.1)), (max(p, d + DW / 2 + 0.1), q)) if s[1] - s[0] > 0.1]
        for p, q in spans:
            bar(b, w.pt(p, UY + 1.12, 0.016), w.pt(q, UY + 1.12, 0.016), 0.04, 0.09, "beam", 0.01, segs=max(2, int((q - p) / 0.5)), adze=0.004)
    return w


def numeral(b, c, n, out, along):
    """A Roman number cut into a little plate: dark grooves with pale lips."""
    text = ["", "I", "II", "III", "IV", "V"][n]
    c, out, along = V(c), V(out), V(along)
    widths = dict(I=0.022, V=0.05)
    total = sum(widths[t] for t in text) + 0.012 * (len(text) - 1)
    u = -total / 2
    bar(b, c - along * (total / 2 + 0.04) - out * 0.002, c + along * (total / 2 + 0.04) - out * 0.002, 0.012, 0.12, "plank", 0.004, tone=0.7)
    for t in text:
        wd = widths[t]
        strokes = [((u + wd / 2, -0.04), (u + wd / 2, 0.04))] if t == "I" else \
            [((u + 0.006, 0.04), (u + wd / 2, -0.04)), ((u + wd - 0.006, 0.04), (u + wd / 2, -0.04))]
        for p, q in strokes:
            a = c + along * p[0] + V((0, p[1], 0)) + out * 0.0055
            e = c + along * q[0] + V((0, q[1], 0)) + out * 0.0055
            side = (e - a).normalized().cross(out) * 0.0055
            facing(b, [a - side, a + side, e + side, e - side], "coal", out, grime=0.35, tone=0.2)
        u += wd + 0.012


def room_door(b, number, z, x, side, open_):
    """A door in the wall at z, seen from the passage (which lies towards side * z)."""
    out = V((0, 0, side))
    along = V((side, 0, 0))  # to the right as one faces the door
    for s in (-1, 1):
        bar(b, (x + s * (DW / 2 + 0.05), UY - 0.01, z), (x + s * (DW / 2 + 0.05), UY + DH + 0.05, z), 0.1, 0.19, "beam", 0.016, up=(0, 0, 1),
            segs=8, adze=0.004)
    bar(b, (x - DW / 2 - 0.16, UY + DH + 0.06, z), (x + DW / 2 + 0.16, UY + DH + 0.06, z), 0.2, 0.12, "beam", 0.018, segs=6, adze=0.004)
    bar(b, (x - DW / 2, UY + 0.012, z), (x + DW / 2, UY + 0.012, z), 0.18, 0.03, "plank", 0.006, segs=3, tone=0.6)
    # the leaf: shut, or swung into the room
    with b.at(x - DW / 2 + 0.005, 0, z - side * 0.02, 100 * side if open_ else 0):
        u = 0.0
        while u < DW - 0.04:
            wd = min(0.19, DW - 0.012 - u)
            bar(b, (u + wd / 2, UY + 0.035, 0), (u + wd / 2, UY + DH - 0.008, 0), wd - 0.005, 0.04, "boards", 0.007, up=(0, 0, 1), segs=6,
                adze=0.002, tone=b.tone(0.15, 0.46))
            u += wd
        for y in (UY + 0.32, UY + 1.55):
            for s in (-1, 1):
                bar(b, (0.02, y, s * 0.025), (DW * 0.72, y, s * 0.025), 0.05, 0.008, "iron", 0.002, up=(0, 0, 1), taper=0.45, tone=0.3)
                for f in (0.08, 0.28, 0.5, 0.68):
                    lathe(b, (DW * f, y, s * 0.029), [(0.009, 0), (0.006, 0.005), (0, 0.007)], 6, "iron", axis=(0, 0, s), tone=0.45)
            tube(b, [(-0.005, y - 0.05, 0), (-0.005, y + 0.05, 0)], 0.014, 8, "iron")
        for s in (-1, 1):
            hx = DW - 0.13
            lathe(b, (hx, UY + 1.02, s * 0.021), [(0.04, 0), (0.032, 0.006), (0.01, 0.008)], 12, "iron", axis=(0, 0, s), tone=0.3)
            hoop(b, (hx, UY + 0.975, s * 0.038), 0.04, 0.0065, "iron", 14, axis=(0, 0, 1), sect=5, tone=0.45)
    if not open_:
        numeral(b, (x, UY + 1.69, z + side * 0.028), number, out, along)
        col(b, x - DW / 2, x + DW / 2, UY, UY + DH, z - 0.05, z + 0.05)
    else:
        numeral(b, (x, UY + DH + 0.06, z + side * 0.105), number, out, along)
        col(b, x - DW / 2 - 0.02, x - DW / 2 + 0.08, UY, UY + DH, z, z + 0.95)


def upper_shell(b):
    boards_floor(b, UX0, UX1, UZ0, UZ1, UY, cut=((STAIR_X1, WELL_X1, UZ0 - 1, STAIR_Z1),), wave=0.012, lifted=0.03, tone=0.46)
    for x0, x1, z0, z1 in ((UX0, STAIR_X1, UZ0, UZ1), (WELL_X1, UX1, UZ0, UZ1), (STAIR_X1, WELL_X1, STAIR_Z1, UZ1)):
        facing(b, [(x0, UY - 0.045, z0), (x1, UY - 0.045, z0), (x1, UY - 0.045, z1), (x0, UY - 0.045, z1)], "beam", UP, grime=0.25, tone=0.3)
    # the nosing round the well
    bar(b, (STAIR_X1 - 0.05, UY - 0.03, STAIR_Z1 + 0.03), (WELL_X1 + 0.05, UY - 0.03, STAIR_Z1 + 0.03), 0.1, 0.07, "beam", 0.015,
        segs=10, adze=0.004)
    bar(b, (STAIR_X1 - 0.02, UY - 0.042, STAIR_Z0), (STAIR_X1 - 0.02, UY - 0.042, STAIR_Z1), 0.06, 0.084, "plank", 0.012, segs=4, tone=0.62)
    # outer walls: the west end and the back over the landing
    west = Face((UX0, UZ1), (UX0, UZ0), UY - 0.04, TY)
    u = west.u(UX0, -2.6)
    west.draw(b, holes=[window_hole(u, UY + 0.99, 0.7, 0.8, 0.1)], step=0.3, tone=0.62)
    window(b, west, u, UY + 0.99, 0.7, 0.8, 0.17, 0.1)
    north = Face((UX0, UZ0), (STAIR_X1, UZ0), UY - 0.04, TY)
    u = north.u(-5.95, UZ0)
    north.draw(b, holes=[window_hole(u, UY + 0.99, 0.7, 0.8, 0.1)], step=0.3, tone=0.62)
    window(b, north, u, UY + 0.99, 0.7, 0.8, 0.17, 0.1)
    # boxing along the stair well
    Face((STAIR_X1, UZ0), (STAIR_X1, Z0), UY - 0.04, TY).draw(b, step=0.2, tone=0.6, over=0.0)
    partition(b, (STAIR_X1, Z0), (WELL_X1, Z0), tone=0.62)
    bar(b, (STAIR_X1, UY, Z0 + 0.02), (STAIR_X1, TY, Z0 + 0.02), 0.13, 0.13, "beam", 0.02, up=(0, 0, 1), segs=10, adze=0.006)
    east_end = Face((UX1, -3.2), (UX1, -1.9), UY - 0.04, TY)
    u = east_end.u(UX1, -2.55)
    east_end.draw(b, holes=[window_hole(u, UY + 0.99, 0.7, 0.8, 0.1)], step=0.25, tone=0.62, over=0.0)
    window(b, east_end, u, UY + 0.99, 0.7, 0.8, 0.17, 0.1)
    # landing and passage: the walls of the rooms
    partition(b, (UX1, -1.9), (UX0, -1.9), [x for n, z, x, s, o in DOORS if z == -1.9])
    partition(b, (WELL_X1, -3.2), (UX1, -3.2), [1.0])
    partition(b, (WELL_X1, Z0), (WELL_X1, -3.2))
    bar(b, (WELL_X1 - 0.02, UY, -3.18), (WELL_X1 - 0.02, TY, -3.18), 0.15, 0.15, "beam", 0.022, up=(0, 0, 1), segs=10, adze=0.006)
    for n, z, x, s, o in DOORS:
        room_door(b, n, z, x, s, o)
    # the guest room, L shaped: a way in, then the room along the front
    partition(b, (-3.4, UZ1), (-3.4, GZ), tone=0.7)          # west side
    partition(b, (1.35, 0.4), (1.35, UZ1), tone=0.7)         # east side
    partition(b, (-1.75, 0.4), (1.35, 0.4), tone=0.7)        # back of the room
    partition(b, (-1.85, GZ), (-1.85, 0.4), tone=0.7)        # side of the way in
    partition(b, (-3.4, GZ), (-1.85, GZ), [-2.7], posts=False, tone=0.7)
    bar(b, (-1.8, UY, 0.4), (-1.8, TY, 0.4), 0.14, 0.14, "beam", 0.02, up=(0, 0, 1), segs=10, adze=0.006)
    # the front wall with its two windows
    fr = Face((1.35, UZ1), (-3.4, UZ1), UY - 0.04, TY)
    holes = [window_hole(fr.u(x, UZ1), UY + 0.94, 0.9, 0.94, 0.1) for x in (-2.1, 0.45)]
    fr.draw(b, holes=holes, step=0.25, tone=0.7, over=0.0)
    for x in (-2.1, 0.45):
        window(b, fr, fr.u(x, UZ1), UY + 0.94, 0.9, 0.94, 0.17, 0.1)
    for x in (-3.33, -0.83, 1.28):
        bar(b, (x, UY, UZ1 - 0.02), (x, TY, UZ1 - 0.02), 0.14, 0.05, "beam", 0.012, up=(0, 0, -1), segs=8, adze=0.004)
    bar(b, (-3.4, TY - 0.1, UZ1 - 0.025), (1.35, TY - 0.1, UZ1 - 0.025), 0.05, 0.15, "beam", 0.012, segs=12, adze=0.005)
    # ceiling boards and low beams
    z = UZ0 - 0.05
    while z < UZ1 + 0.05:
        wd = min(b.rng.uniform(0.24, 0.36), UZ1 + 0.05 - z)
        tn = b.tone(0.18, 0.5)
        strip = b.rng.randrange(9)
        x = UX0 - 0.05
        while x < UX1 + 0.05:
            xe = min(x + 0.55, UX1 + 0.05)
            q = [(x, TY, z + 0.004), (xe, TY, z + 0.004), (xe, TY, z + wd - 0.004), (x, TY, z + wd - 0.004)]
            facing(b, q, "boards", (0, -1, 0), uv=[((strip + (0.04 if p[2] < z + wd / 2 else 0.96)) / 9, p[0] / 2.0) for p in q], tone=tn, grime=0.75)
            x = xe
        z += wd
    facing(b, [(UX0 - 0.1, TY + 0.012, UZ0 - 0.1), (UX1 + 0.1, TY + 0.012, UZ0 - 0.1), (UX1 + 0.1, TY + 0.012, UZ1 + 0.1), (UX0 - 0.1, TY + 0.012, UZ1 + 0.1)],
           "beam", (0, -1, 0), grime=0.3)
    for x, z0, z1 in [(x, UZ0, -1.9) for x in (-7.2, -5.35, -3.8, -2.3, -0.7, 0.9, 2.5, 4.1, 5.7, 7.3)] + [(x, -1.9, UZ1) for x in (-2.5, -1.0, 0.5)]:
        if x > -2.35:
            z0 = max(z0, -3.2)
        bar(b, (x, TY - 0.11, z0), (x, TY - 0.11, z1), 0.17, 0.2, "beam", 0.028, segs=max(4, int((z1 - z0) / 0.4)), adze=0.01, sag=0.012)
    bar(b, (-3.4, TY - 0.09, 1.9), (1.35, TY - 0.09, 1.9), 0.14, 0.16, "beam", 0.022, segs=12, adze=0.008)
    # the rail round the well
    y = UY
    zr = STAIR_Z1 + 0.06
    for x in (-3.82, WELL_X1 - 0.07):
        bar(b, (x, y, zr), (x, y + 1.02, zr), 0.1, 0.1, "beam", 0.018, up=(0, 0, 1), segs=4)
        lathe(b, (x, y + 1.02, zr), [(0.045, 0), (0.06, 0.015), (0.035, 0.04), (0.052, 0.075), (0.04, 0.1), (0, 0.115)], 16, "beam", tone=0.55)
    bar(b, (STAIR_X1 + 0.02, y + 0.94, zr), (WELL_X1 - 0.02, y + 0.94, zr), 0.07, 0.075, "plank", 0.022, segs=14, tone=0.62)
    bar(b, (STAIR_X1 + 0.02, y + 0.14, zr), (WELL_X1 - 0.02, y + 0.14, zr), 0.05, 0.06, "beam", 0.01, segs=8)
    x = STAIR_X1 + 0.22
    while x < WELL_X1 - 0.15:
        if abs(x + 3.82) > 0.1:
            lathe(b, (x, y + 0.14, zr), [(0.022, 0), (0.022, 0.08), (0.014, 0.1), (0.028, 0.2), (0.018, 0.42), (0.013, 0.6), (0.022, 0.66),
                                        (0.022, 0.78)], 10, "beam", tone=b.tone(0.14))
        x += 0.17
    col(b, STAIR_X1, WELL_X1, UY, UY + 1.0, zr - 0.04, zr + 0.04)
    # collision: floor round the well, walls
    for x0, x1, z0, z1 in ((UX0 - 0.2, STAIR_X1, UZ0 - 0.2, UZ1 + 0.2), (WELL_X1, UX1 + 0.2, UZ0 - 0.2, UZ1 + 0.2),
                           (STAIR_X1, WELL_X1, STAIR_Z1, UZ1 + 0.2)):
        col(b, x0, x1, CY + 0.02, UY, z0, z1)
    t = 0.07
    runs = [(UX0 - 0.22, UX0, UZ0 - 0.2, UZ1), (UX0, STAIR_X1, UZ0 - 0.22, UZ0), (STAIR_X1 - 0.02, WELL_X1, Z0 - 0.3, Z0),
            (WELL_X1 - t, WELL_X1 + t, Z0, -3.2), (UX1, UX1 + 0.22, -3.2, -1.9), (WELL_X1, 1.0 - DW / 2, -3.2 - t, -3.2 + t),
            (1.0 + DW / 2, UX1, -3.2 - t, -3.2 + t), (-3.4 - t, -3.4 + t, GZ, UZ1), (1.35, 1.35 + t, 0.4, UZ1),
            (-1.85, 1.35, 0.4 - t, 0.4 + t), (-1.85, -1.85 + t, GZ, 0.4), (-3.4, 1.35, UZ1, UZ1 + 0.2)]
    # the passage wall, open only at door III (the shut doors have their own)
    runs += [(UX0, -2.7 - DW / 2, -1.9 - t, -1.9 + t), (-2.7 + DW / 2, UX1, -1.9 - t, -1.9 + t)]
    for x0, x1, z0, z1 in runs:
        col(b, x0, x1, UY, TY, z0, z1)


def build_up(b):
    upper_shell(b)
    furnish_up(b)



def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    args = [a for a in sys.argv[1:] if not a.startswith("--")] or ["tap", "up"]
    noao = "--noao" in sys.argv
    for a in args:
        export("inn_" + a, dict(tap=build_tap, up=build_up)[a], noao)
    write_places(args)


if __name__ == "__main__":
    main()
