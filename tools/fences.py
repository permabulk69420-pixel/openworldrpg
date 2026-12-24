"""Fences, gates and field walls, carts, the ladder and the weapon rack.

    python3 /home/claude/work/hh/bl.py - tools/fences.py [kit ...]

Modelled in glTF axes (+Y up, front +Z, metres) on the Kit of props.py. Colours may differ from corner to corner here:
a part's tone, ao and moss are either one number or a list with one for each vertex.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import props as P

V = Vector
TAU = math.tau
R = P.R
Kit = P.Kit
OUT = P.OUT


def clamp(x, a=0.0, b=1.0):
    return min(max(x, a), b)


def normal_of(pts):
    n = V()
    for i in range(len(pts)):
        n += (pts[i] - pts[0]).cross(pts[(i + 1) % len(pts)] - pts[0])
    return n


# ------------------------------------------------------------------ primitives

def add(k, verts, faces, smooth=False, tone=0.5, ao=1.0, moss=0.0):
    if faces:
        k.parts.append((verts, faces, smooth, tone, ao, moss, 0.0))


def face_out(verts, idx, uvs, mat, want):
    """One face, turned so that it looks towards `want`."""
    if normal_of([verts[i] for i in idx]).dot(want) < 0:
        idx, uvs = idx[::-1], uvs[::-1]
    return (idx, uvs, mat)


def skin(k, rings, mat="beam", smooth=False, per=1.4, mats=None, tone=0.5, ao=1.0, moss=0.0, key=0, swap=False, skip=()):
    """Sides of a tube through rings of equal count, grain running along it. tone/ao/moss may be functions of
    (ring, corner, point)."""
    rnd = R("skin", key, len(k.parts))
    du, dv = rnd.random(), rnd.random()
    rings = [[V(p) for p in r] for r in rings]
    n = len(rings[0])
    verts = [p for r in rings for p in r]
    girth = [0.0]
    big = rings[len(rings) // 2]
    for j in range(n):
        girth.append(girth[-1] + (big[(j + 1) % n] - big[j]).length)
    along = [0.0]
    for i in range(1, len(rings)):
        along.append(along[-1] + (sum(rings[i], V()) - sum(rings[i - 1], V())).length / n)

    def each(v):
        return [v(i, j, rings[i][j]) for i in range(len(rings)) for j in range(n)] if callable(v) else v

    faces = []
    for i in range(len(rings) - 1):
        mid = (sum(rings[i], V()) + sum(rings[i + 1], V())) / (2 * n)
        for j in range(n):
            if j in skip:
                continue
            q = (j + 1) % n
            idx = [i * n + j, i * n + q, (i + 1) * n + q, (i + 1) * n + j]
            m = mats(i, j) if mats else mat
            uvs = [(girth[j] / per + du, along[i] / per + dv), (girth[j + 1] / per + du, along[i] / per + dv),
                   (girth[j + 1] / per + du, along[i + 1] / per + dv), (girth[j] / per + du, along[i + 1] / per + dv)]
            if swap or m == "plank":
                uvs = [(b, a) for a, b in uvs]
            seen, ii, uu = [], [], []
            for v, u in zip(idx, uvs):
                if all((verts[v] - verts[s]).length > 1e-5 for s in seen):
                    seen.append(v)
                    ii.append(v)
                    uu.append(u)
            if len(ii) < 3:
                continue
            centre = sum((verts[v] for v in ii), V()) / len(ii)
            faces.append((ii, uu, m, centre - mid))
    # one winding for the whole tube, settled by most of the faces
    score = sum(normal_of([verts[v] for v in ii]).dot(w) for ii, _, _, w in faces)
    if score < 0:
        faces = [(ii[::-1], uu[::-1], m, w) for ii, uu, m, w in faces]
    add(k, verts, [(ii, uu, m) for ii, uu, m, _ in faces], smooth, each(tone), each(ao), each(moss))


def end_grain(k, ring, way, mat="beam", tone=0.6, ao=1.0, moss=0.0, dome=0.0, key=0):
    """A sawn or weathered end: a pale outer band, a dark ring of year rings, and the heart, with the grain
    of the sheet running out from the middle like the checks in old wood."""
    ring = [V(p) for p in ring]
    n = len(ring)
    way = V(way).normalized()
    rnd = R("end", key, len(k.parts))
    centre = sum(ring, V()) / n
    off = way * dome
    heart = centre + off + V((rnd.uniform(-.008, .008), 0, rnd.uniform(-.008, .008)))
    mid = [centre.lerp(p, 0.58) + off * 0.7 for p in ring]
    verts = ring + mid + [heart]
    faces = []
    du = rnd.random()
    for j in range(n):
        q = (j + 1) % n
        u0, u1 = du + j * 0.07, du + (j + 1) * 0.07
        faces.append(face_out(verts, [j, q, n + q, n + j], [(u0, .2), (u1, .2), (u1, .15), (u0, .15)], mat, way))
        faces.append(face_out(verts, [n + j, n + q, 2 * n], [(u0, .15), (u1, .15), ((u0 + u1) / 2, .02)], mat, way))
    tones = ([clamp(tone + rnd.uniform(-.04, .14)) for _ in ring] + [clamp(tone - .28 + rnd.uniform(-.08, .08)) for _ in ring]
             + [tone + .08])
    add(k, verts, faces, False, tones, [ao] * (2 * n) + [ao * .6], moss)


def lid(k, ring, way, mat="beam", tone=0.5, ao=1.0, moss=0.0, per=1.2):
    """A plain flat end."""
    ring = [V(p) for p in ring]
    _, side, up = frame(way)
    uvs = [((p - ring[0]).dot(side) / per, (p - ring[0]).dot(up) / per) for p in ring]
    add(k, ring, [face_out(ring, list(range(len(ring))), uvs, mat, V(way))], False, tone, ao, moss)


def frame(axis, up=(0, 1, 0)):
    t = V(axis).normalized()
    up = V(up)
    if abs(t.dot(up.normalized())) > 0.95:
        up = V((1, 0, 0))
    up = (up - t * up.dot(t)).normalized()
    return t, t.cross(up), up


def timber(k, a, b, w, h=None, mat="beam", c=0.012, segs=1, sag=0.0, warp=0.004, up=(0, 1, 0), tone=None, ends=(True, True),
           key=0, taper=1.0, per=1.4, moss=0.0, ao=1.0, grain=True):
    """Hewn timber with chamfered edges, a little out of true, with end grain."""
    a, b = V(a), V(b)
    h = w if h is None else h
    rnd = R("timber", key, round(a.x, 3), round(a.y, 3), round(a.z, 3), round(b.x, 3), round(b.y, 3))
    t, side, up = frame(b - a, up)
    tone = rnd.uniform(.35, .7) if tone is None else tone
    c = min(c, w * .28, h * .28)
    x, y = w / 2, h / 2
    sec = [(-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c)] \
        if c > 0 else [(-x, -y), (x, -y), (x, y), (-x, y)]
    sec = [(sx + rnd.uniform(-warp, warp), sy + rnd.uniform(-warp, warp)) for sx, sy in sec]
    rings = []
    for i in range(segs + 1):
        f = i / segs
        s = 1 + (taper - 1) * f
        mid = a.lerp(b, f) - up * sag * math.sin(math.pi * f)
        twist = V((rnd.uniform(-warp, warp), rnd.uniform(-warp, warp))) if 0 < i < segs else V((0, 0))
        rings.append([mid + side * (sx * s + twist.x) + up * (sy * s + twist.y) for sx, sy in sec])
    skin(k, rings, mat, False, per, tone=tone, moss=moss, ao=ao, key=key)
    for on, ring, way in ((ends[0], rings[0], -t), (ends[1], rings[-1], t)):
        if on:
            if grain:
                end_grain(k, ring, way, mat, tone + .05, ao, moss, dome=0.002, key=key)
            else:
                lid(k, ring, way, mat, tone - .1, ao, moss, per)


def rod(k, pts, radii, sides=6, mat="beam", smooth=True, caps=(False, False), tone=0.5, moss=0.0, ao=1.0, per=1.2, key=0,
        rough=0.0, squash=1.0, roll=0.0, mats=None, cap="grain"):
    """A round or roughly round stick along a polyline."""
    pts = [V(p) for p in pts]
    radii = radii if isinstance(radii, (list, tuple)) else [radii] * len(pts)
    rnd = R("rod", key, len(k.parts))
    shape = [1 + rnd.uniform(-rough, rough) for _ in range(sides)]
    tangents = [(pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(len(pts))]
    normal = V((0, 1, 0)) if abs(tangents[0].y) < .9 else V((1, 0, 0))
    rings = []
    for p, t, r in zip(pts, tangents, radii):
        normal = (normal - t * normal.dot(t)).normalized()
        other = t.cross(normal)
        rings.append([p + (normal * math.cos(TAU * j / sides + roll) + other * math.sin(TAU * j / sides + roll) * squash) * r * shape[j]
                      for j in range(sides)])
    skin(k, rings, mat, smooth, per, tone=tone, moss=moss, ao=ao, key=key, mats=mats)
    flat_tone = tone if not callable(tone) else .5
    flat_moss = moss if not callable(moss) else 0.0
    for on, ring, way in ((caps[0], rings[0], -tangents[0]), (caps[1], rings[-1], tangents[-1])):
        if on:
            if cap == "grain" and sides >= 5:
                end_grain(k, ring, way, mat, flat_tone + .12, ao, flat_moss, dome=radii[0] * .06, key=key)
            else:
                lid(k, ring, way, mat, flat_tone + .1, ao)
    return rings


def spike(k, base, tip, r, mat="straw", tone=0.5, ao=1.0):
    """A stalk or splinter: a three sided point, open at the foot."""
    base, tip = V(base), V(tip)
    t = (tip - base).normalized()
    e1 = t.orthogonal().normalized()
    e2 = t.cross(e1)
    verts = [base + (e1 * math.cos(TAU * j / 3) + e2 * math.sin(TAU * j / 3)) * r for j in range(3)] + [tip]
    faces = [face_out(verts, [j, (j + 1) % 3, 3], [(j * .02, 0), (j * .02 + .02, 0), (j * .02, .1)], mat,
                      (verts[j] + verts[(j + 1) % 3]) / 2 - base) for j in range(3)]
    add(k, verts, faces, False, tone, ao)


def blade(k, base, tip, wide, moss=1.0, tone=0.5, mat="straw"):
    """One blade of grass: a bent sliver seen from both sides."""
    base, tip = V(base), V(tip)
    d = tip - base
    side = d.cross(V((0, 1, 0)))
    side = (side if side.length > 1e-6 else V((1, 0, 0))).normalized() * wide / 2
    mid = base + d * .55 + V((0, d.y * .12, 0))
    verts = [base - side, base + side, mid + side * .6, tip, mid - side * .6]
    for way in (1, -1):
        idx = [0, 1, 2, 3, 4][::way]
        add(k, list(verts), [(idx, [(.3 + .02 * (i % 2), .05 * i) for i in idx], mat)], False, tone, 1.0, moss)


def foot(k, x, z, r, key, grass=14, earth=True):
    """Earth heaped round a post and grass grown up where nothing treads."""
    rnd = R("foot", key)
    if earth:
        n = 9
        wob = [rnd.uniform(.75, 1.25) for _ in range(n)]
        rings = []
        for rr, y in ((r * 2.4, -.035), (r * 1.6, .014), (r * .95, .038)):
            rings.append([V((x + math.cos(TAU * j / n) * rr * wob[j], y + (rnd.uniform(-.008, .008) if y > 0 else 0),
                             z + math.sin(TAU * j / n) * rr * wob[j])) for j in range(n)])
        verts = [p for ring in rings for p in ring]
        faces = []
        for i in range(2):
            for j in range(n):
                q = (j + 1) % n
                idx = [i * n + j, i * n + q, (i + 1) * n + q, (i + 1) * n + j]
                faces.append(face_out(verts, idx, [(verts[v].x / 2.5, verts[v].z / 2.5) for v in idx], "daub", V((0, 1, 0))))
        add(k, verts, faces, True, [.0] * n + [.05] * n + [.15] * n, .25, [.55] * n + [.4] * n + [.15] * n)
    for i in range(grass):
        a = rnd.uniform(0, TAU)
        d = r * rnd.uniform(1.0, 1.9)
        p = V((x + math.cos(a) * d, -.01, z + math.sin(a) * d))
        lean = V((math.cos(a), 0, math.sin(a))) * rnd.uniform(.01, .09)
        blade(k, p, p + lean + V((rnd.uniform(-.03, .03), rnd.uniform(.07, .2), rnd.uniform(-.03, .03))), rnd.uniform(.008, .014),
              moss=rnd.uniform(.5, .9), tone=rnd.uniform(.7, 1.0))


def pin(k, a, b, r=.014, key=0, tone=.2):
    """An oak pin, its end standing proud."""
    a, b = V(a), V(b)
    rod(k, [a, b], [r, r * .92], 5, "beam", smooth=False, caps=(False, True), tone=tone, key=key, cap="flat")


# ------------------------------------------------------------------ posts

def riven_post(k, x, z, top, r, lod, key, lean=.012, depth=-.5, crack=True, slant=.05, moss=.2, few=False):
    """Riven oak: an uneven many sided billet, its head cut aslant and weathered, split from the top."""
    rnd = R("post", key)
    lx, lz = rnd.uniform(-lean, lean), rnd.uniform(-lean, lean)
    tone = rnd.uniform(.45, .65)
    if lod:
        sides = 5 if lod == 1 else 3
        rod(k, [(x, depth, z), (x + lx, top, z + lz)], [r, r * .92], sides, "beam", smooth=False, caps=(False, lod == 1),
            tone=tone, cap="flat", key=key)
        return
    corners = 6 if crack else 7
    start = rnd.uniform(0, TAU)
    sec = []          # (point, part of the split)
    cs = []
    for i in range(corners):
        a = start + TAU * (i + rnd.uniform(-.2, .2)) / corners
        cs.append(V((math.cos(a), math.sin(a))) * r * rnd.uniform(.9, 1.12))
    split_face = rnd.randrange(corners)
    for i in range(corners):
        p, before, after = cs[i], cs[i - 1], cs[(i + 1) % corners]
        c = min(.016, (after - p).length * .25)
        sec.append((p + (before - p).normalized() * c, 0))
        sec.append((p + (after - p).normalized() * c, 0))
        if crack and i == split_face:
            mid = p.lerp(after, rnd.uniform(.4, .6))
            e = (after - p).normalized()
            sec.append((mid - e * .002, 1))
            sec.append((mid, 2))
            sec.append((mid + e * .002, 3))
    n = len(sec)
    levels = [depth, -.02, .16, .42, .68, .90, top - .09, top - .018, top]
    if few:
        levels = [depth, -.02, .25, .7, top - .07, top]
    sa = rnd.uniform(0, TAU)
    cut = V((math.cos(sa), math.sin(sa))) * slant / r / 2
    start_y = top * rnd.uniform(.42, .6)
    rings = []
    for li, y in enumerate(levels):
        f = max(y, 0) / top
        s = 1.05 - .12 * f + (0 if li in (0, len(levels) - 1) else rnd.uniform(-.045, .045))
        if li == len(levels) - 1:
            s *= .9
        ring = []
        open_ = clamp((y - start_y) / (top - start_y))
        for j, (p, cr) in enumerate(sec):
            q = p * s
            if cr:
                e = (sec[(j + 1) % n][0] - sec[j - 1][0]).normalized()
                if cr == 2:
                    q = q * (1 - .42 * open_)
                else:
                    q = q + V((e.x, e.y)) * (-1 if cr == 1 else 1) * .008 * open_
            yy = y + (q.dot(cut) if li >= len(levels) - 2 else 0) + (0 if li == 0 else rnd.uniform(-.004, .004))
            ring.append(V((x + lx * f + q.x, yy, z + lz * f + q.y)))
        rings.append(ring)
    skin(k, rings, "beam", False, 1.3, key=key,
         tone=lambda i, j, p: tone + (.14 if i >= len(levels) - 2 else 0) - (.1 if i < 2 else 0),
         ao=lambda i, j, p: .28 if sec[j][1] == 2 and p.y > start_y else 1.0,
         moss=lambda i, j, p: moss + .25 if p.y < .2 else (moss if i >= len(levels) - 2 else moss * .25))
    end_grain(k, rings[-1], (cut.x * -.5, 1, cut.y * -.5), "beam", tone + .14, 1.0, moss * .9, dome=.006, key=key)


# ------------------------------------------------------------------ rail fence

RAILS = P.RAILS                     # (height, radius): arrows are stopped by boxes there, see build.py


def cleft(k, pts, radii, lod, key, roll, bark=None, tone=.55, moss=.1, caps=(False, False), ragged=(False, False)):
    """A cleft pole: round on one side with a split flat face. `roll` turns the flat."""
    pts = [V(p) for p in pts]
    rnd = R("cleft", key)
    if lod:
        rod(k, pts, radii, 4 if lod == 1 else 3, "beam", smooth=False, tone=tone, roll=roll + .6, key=key, caps=caps, cap="flat")
        return
    # a section of seven: the two edges of the split, and five round the back
    sec = [(.5, .66), (-.5, .66)]
    sec += [(math.cos(math.radians(a)), math.sin(math.radians(a)) * .98) for a in (152, 194, 238, 302, 346)]
    wob = [rnd.uniform(.9, 1.08) for _ in sec]
    tangents = [(pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(len(pts))]
    rings = []
    for i, (p, t, r) in enumerate(zip(pts, tangents, radii)):
        _, side, up = frame(t)
        inner = 0 < i < len(pts) - 1
        turn = roll + (rnd.uniform(-.1, .1) if inner else 0)
        c, s = math.cos(turn), math.sin(turn)
        ring = []
        for j, (a, b) in enumerate(sec):
            q = r * wob[j] * (1 + (rnd.uniform(-.05, .05) if inner else 0))
            ring.append(p + side * ((a * c - b * s) * q) + up * ((a * s + b * c) * q))
        rings.append(ring)
    # ragged ends where it broke
    for end, i, way in ((0, 0, -tangents[0]), (1, len(rings) - 1, tangents[-1])):
        if ragged[end]:
            rings[i] = [q + way * rnd.uniform(-.03, .05) for q in rings[i]]
    skin(k, rings, "beam", False, 1.15, key=key,
         tone=lambda i, j, p: tone + (.13 if j == 0 else 0) + (.06 if i % 2 else -.04),
         moss=lambda i, j, p: moss * (1.6 if j == 0 else .7) * (.4 + 1.2 * R(key, 'm', i, j).random()))
    for end, ring, way in ((0, rings[0], -tangents[0]), (1, rings[-1], tangents[-1])):
        if ragged[end]:
            tip = sum(ring, V()) / len(ring) + way * .045
            verts = ring + [tip]
            faces = [face_out(verts, [j, (j + 1) % 7, 7], [(j * .03, 0), (j * .03 + .03, 0), (j * .03, .08)], "beam",
                              (verts[j] + verts[(j + 1) % 7]) / 2 - tip + way * .12) for j in range(7)]
            add(k, verts, faces, False, .85, 1.0, 0.0)
            for i in range(3):
                q = ring[rnd.randrange(7)].lerp(tip, .3)
                spike(k, q, q + way * rnd.uniform(.05, .11) + V((0, rnd.uniform(-.03, .02), 0)), .008, "beam", tone=.85)
        elif caps[end]:
            end_grain(k, ring, way, "beam", tone + .1, key=key)
    if bark:
        # bark left on: a ragged strip lying over the round of the pole
        i0, i1, j0 = bark
        verts, faces = [], []
        for i in range(i0, i1 + 1):
            centre = sum(rings[i], V()) / 7
            for m, j in enumerate((j0, j0 + 1, j0 + 2)):
                q = rings[i][j % 7]
                if i in (i0, i1) and m != 1:
                    q = q.lerp(rings[i][(j0 + 1) % 7], rnd.uniform(.2, .6))
                verts.append(q + (q - centre).normalized() * (.0045 if m != 1 else .007))
        for i in range(i1 - i0):
            for m in range(2):
                a = i * 3 + m
                idx = [a, a + 1, a + 4, a + 3]
                c = sum((verts[v] for v in idx), V()) / 4
                mid = (sum(rings[i0 + i], V()) + sum(rings[i0 + i + 1], V())) / 14
                uvs = [(verts[v].y * 1.6 + verts[v].z * 1.6, verts[v].x * 1.6) for v in idx]
                faces.append(face_out(verts, idx, uvs, "thatch", c - mid))
        add(k, verts, faces, True, .05, .65, moss)


def bay(k, x0, x1, level, lod, key, bark=False):
    """One pole from post to post. Its ends are the same for every bay at this height, so that lengths meet;
    the one at +1.5 is closed, for where it ends inside the post that closes a run."""
    y, r = RAILS[level]
    r = r * 1.02
    rnd = R("bay", key)
    n = (6, 2, 1)[lod]
    end = .82
    pts, radii = [], []
    bow_y, bow_z = rnd.uniform(-.022, .014), rnd.uniform(-.022, .022)
    for i in range(n + 1):
        f = i / n
        bow = math.sin(math.pi * f)
        inner = 0 < i < n
        pts.append(V((x0 + (x1 - x0) * f, y + (bow_y * bow + rnd.uniform(-.006, .006) if inner else 0),
                      bow_z * bow + rnd.uniform(-.007, .007) if inner else 0)))
        radii.append(r * (rnd.uniform(.93, 1.06) if inner else end) * (.9 + .1 * min(bow * 1.6, 1)))
    roll = (-.15, .55, -.45)[level]
    strip = None
    if lod == 0 and bark:
        a = rnd.randrange(1, 3)
        strip = (a, a + rnd.randrange(2, 4), rnd.choice((2, 3, 4)))
    cleft(k, pts, radii, lod, key, roll, strip, tone=(.55, .48, .66)[level] + rnd.uniform(-.06, .06),
          moss=(.24, .1, .14)[level], caps=(False, x1 >= 1.5))
    if lod == 0 and (not bark or level == 1):
        # a knot where a branch was trimmed
        i = rnd.randrange(1, n)
        a = rnd.uniform(.3, 2.0)
        d = V((0, math.cos(a), math.sin(a) * rnd.choice((-1, 1))))
        base = pts[i] + d * radii[i] * .55
        rod(k, [base, base + d * radii[i] * .7 + V((rnd.uniform(-.02, .02), 0, 0))], [.024, .013], 6, "beam", smooth=False,
            caps=(False, True), tone=.3, key=key)


def lashing(k, x, z, y, r, key, turns=3):
    """A twisted withy wound round post and rail."""
    rnd = R("withy", key)
    pts = []
    n = 9 * turns
    for i in range(n + 1):
        a = TAU * i / 9 + .4
        h = y - .03 + .06 * i / n + rnd.uniform(-.006, .006)
        pts.append((x + math.cos(a) * (r + .007), h, z + math.sin(a) * (r + .007)))
    rod(k, pts, .008, 3, "beam", smooth=True, tone=.82, key=key)
    spike(k, V(pts[-1]), V(pts[-1]) + V((.05, -.09, .03)), .008, "beam", tone=.8)


def rail_posts(k, lod, key, xs=(-1.5, 0.0)):
    for x, which in zip(xs, ("a", "m")):
        riven_post(k, x, 0, 1.25 if which == "a" else 1.235, .09, lod, key + which, lean=.008)
        if lod == 0:
            foot(k, x, 0, .09, key + which, grass=16)


def rail_pins(k, x, key, levels=(0, 1, 2)):
    rnd = R("pins", key, x)
    for level in levels:
        y, _ = RAILS[level]
        yy = y + rnd.uniform(-.012, .012)
        side = rnd.choice((-1, 1))
        pin(k, (x + .018, yy, side * .06), (x + .022 + rnd.uniform(-.008, .008), yy + rnd.uniform(-.008, .008), side * .118),
            key=level)


def fence_rail(k, lod, broken=False):
    rail_posts(k, lod, "rail")          # the same posts in both kits: the next length's post takes our ends
    if lod == 2:
        for level, (y, r) in enumerate(RAILS):
            if not (broken and level == 1):
                cleft(k, [(-1.5, y, 0), (1.5, y, 0)], [r, r], 2, f"far{level}", 0)
        if broken:
            cleft(k, [(-1.5, .70, 0), (-.45, .09, .1)], [.05, .05], 2, "farfallen", 0)
    else:
        for level in range(3):
            for b, (x0, x1) in enumerate(((-1.5, 0.0), (0.0, 1.5))):
                if not (broken and level == 1):
                    bay(k, x0, x1, level, lod, f"rail{level}{'ab'[b]}", bark=(level + b) % 3 == 0)
        if broken:
            y, r = RAILS[1]
            # one pole has slipped its mortise and lies with its end in the grass
            cleft(k, [(-1.5, y, 0), (-.95, .50, .045), (-.45, .24, .09), (-.08, .055, .14)],
                  [r * .82, r, r * .98, r * .9], lod, "fallen", .55, caps=(False, True), tone=.5, moss=.3)
            # the other snapped, leaving a stub at each post
            cleft(k, [(0, y, 0), (.2, y - .02, .004), (.43, y - .085, .012)], [r * .82, r * .98, r * .9], lod, "stubl", .55,
                  ragged=(False, True))
            cleft(k, [(1.5, y, 0), (1.32, y - .015, -.004), (1.12, y - .05, -.01)], [r * .82, r * .98, r * .85], lod, "stubr",
                  .55, caps=(True, False), ragged=(False, True))
            if lod == 0:
                cleft(k, [(.34, .045, .10), (.62, .05, .19), (.95, .04, .22)], [.048, .056, .045], lod, "piece", 2.0,
                      ragged=(True, True), tone=.45, moss=.4)
    if lod == 0:
        rail_pins(k, -1.5, "a")
        rail_pins(k, 0.0, "m", (0, 2) if broken else (0, 1, 2))
        lashing(k, 0.0, 0, RAILS[2][0] - .085, .088, "mid")
    k.col((0, .65, 0), (3, 1.3, .16))


def fence_rail_b(k, lod):
    fence_rail(k, lod, broken=True)


def fence_post(k, lod):
    """Ends a run, and the sparring ring: only the post. The rails run into it from -x and end inside it."""
    riven_post(k, 0, 0, 1.3, .092, lod, "end", lean=.0)
    if lod == 0:
        foot(k, 0, 0, .092, "end", grass=18)
    k.col((0, .65, 0), (.18, 1.3, .18))


# ------------------------------------------------------------------ dry stone wall

# insides of the dressed blocks on the ashlar sheet, in pixels of 1024: no joint crosses them
PATCHES = ((150, 12, 474, 200), (488, 14, 790, 198), (24, 422, 378, 620), (596, 422, 1020, 616), (326, 636, 762, 822),
           (196, 840, 524, 1018), (664, 838, 1018, 1018), (24, 635, 310, 826), (296, 216, 670, 408))


def stone(k, centre, size, lod, key, yaw=0.0, roll=0.0, tone=.5, moss=0.0, ao=1.0, pitch=0.0, rough=.13, corner=.3, both=True):
    """A field stone: a box with its corners and edges knocked off, every corner of it moved. Without `both` only the
    front (+z of the stone, or -z with yaw turned) is closed: the back is in the hearting."""
    rnd = R("stone", key)
    sx, sy, sz = (s / 2 for s in size)
    m = Matrix.Translation(centre) @ Matrix.Rotation(yaw, 4, "Y") @ Matrix.Rotation(roll, 4, "Z") @ Matrix.Rotation(pitch, 4, "X")
    patch = PATCHES[rnd.randrange(len(PATCHES))]
    # outline seen from the face, as fractions of the half size
    c = corner * rnd.uniform(.7, 1.4)
    out = [(1, -1 + c), (1 - c * .3, 1 - c), (.15, 1.02), (-1 + c * .6, 1 - c * .5), (-1, -1 + c * 1.5), (-.1, -1.02)]
    if rnd.random() < .5:
        out = [(-x, y) for x, y in out][::-1]
    if lod:
        out = [(1, -.6), (.8, .9), (-.8, 1), (-1, -.6)]
    n = len(out)
    out = [(x * (1 + rnd.uniform(-rough, rough)), y * (1 + rnd.uniform(-rough, rough))) for x, y in out]
    # front face smaller and set out, the shoulder, the back
    layers = [(.7, 1.0), (1.02, .45), (.92, -1.0)] if lod == 0 else [(.85, 1.0), (1.0, -1.0)]
    rings = []
    for s, d in layers:
        rings.append([V((x * sx * s + rnd.uniform(-1, 1) * sx * .08, y * sy * s + rnd.uniform(-1, 1) * sy * .09,
                         d * sz + rnd.uniform(-1, 1) * sz * .17)) for x, y in out])
    verts = [p for ring in rings for p in ring]
    ends = [len(verts), len(verts) + 1]
    verts.append(sum(rings[0], V()) / n + V((rnd.uniform(-.25, .25) * sx, rnd.uniform(-.25, .25) * sy, sz * rnd.uniform(.02, .2))))
    verts.append(sum(rings[-1], V()) / n - V((0, 0, sz * .05)))
    faces = []
    for i in range(len(rings) - 1):
        for j in range(n):
            q = (j + 1) % n
            faces.append([(i + 1) * n + j, (i + 1) * n + q, i * n + q, i * n + j])
    for j in range(n):
        q = (j + 1) % n
        faces.append([j, q, ends[0]])
        if both:
            faces.append([(len(rings) - 1) * n + q, (len(rings) - 1) * n + j, ends[1]])
    faces = [t for f in faces for t in ([f] if len(f) == 3 else [f[:3], [f[0], f[2], f[3]]])]
    x0, y0, x1, y1 = patch
    du, dv = rnd.random(), rnd.random()
    scale = 1024 / 2.5        # pixels of the sheet to a metre
    made = []
    for idx in faces:
        pts = [verts[i] for i in idx]
        nrm = normal_of(pts)
        a = max(range(3), key=lambda i: abs(nrm[i]))
        ua, va = ((2, 1), (0, 2), (0, 1))[a]
        us = [p[ua] * scale for p in pts]
        vs = [p[va] * scale for p in pts]
        wide, high = x1 - x0, y1 - y0
        fit = min(1.0, wide / max(max(us) - min(us), 1), high / max(max(vs) - min(vs), 1))
        bu = x0 + du * max(wide - (max(us) - min(us)) * fit, 0) - min(us) * fit
        bv = y0 + dv * max(high - (max(vs) - min(vs)) * fit, 0) - min(vs) * fit
        uvs = [((bu + u * fit) / 1024, 1 - (bv + v * fit) / 1024) for u, v in zip(us, vs)]
        made.append((idx, uvs, "ashlar"))
    world = [m @ p for p in verts]
    low = min(p.y for p in world)
    high = max(p.y for p in world)
    shade = [ao * (.62 + .38 * clamp((p.y - low) / max(high - low, .01) * 1.5)) for p in world]
    if lod:                    # far stones have no gaps between them to darken them
        shade = [q * .82 for q in shade]
    add(k, world, made, False, tone, shade, moss)


def core(k, lod):
    """The hearting: small stuff and shadow behind the face stones, ragged along the top."""
    n = (8, 3, 1)[lod]
    rnd = R("core")
    tops = [rnd.uniform(.72, .86) for _ in range(n)]
    rings = []
    for i in range(n + 1):
        x = -1.5 + 3 * i / n
        h = tops[i % n] if lod < 2 else .98
        foot_w, top_w = (.20, .11) if lod < 2 else (.29, .19)
        rings.append([V((x, -.5, foot_w)), V((x, h * .5, (foot_w + top_w) / 2)), V((x, h, top_w)), V((x, h, -top_w)),
                      V((x, h * .5, -(foot_w + top_w) / 2)), V((x, -.5, -foot_w))])
    skin(k, rings, "rubble", False, 2.2, tone=.3, ao=.5 if lod < 2 else .9, moss=.25, key="core", swap=True)
    for ring, way in ((rings[0], V((-1, 0, 0))), (rings[-1], V((1, 0, 0)))):
        lid(k, ring, way, "rubble", .35, .7, .2, 2.2)


def wall_dry(k, lod):
    core(k, lod)
    if lod == 2:
        for i in range(3):
            stone(k, (-1.0 + 1.0 * i, .97, 0), (.95, .22, .46), 1, ("farcap", i), tone=.5, moss=.3, both=False)
        k.col((0, .65, 0), (3, 1.3, .6))
        return

    def half(y):                  # the wall batters in as it rises
        return .325 - .105 * clamp(y / .9)

    # courses: (middle height, stone height), big at the foot. The first is mostly in the ground.
    courses = ((-.33, .30), (-.08, .24), (.135, .23), (.35, .22), (.555, .20), (.745, .18))
    if lod:
        courses = ((.19, .40), (.62, .40))
    for side in (1, -1):
        for c, (y, h) in enumerate(courses):
            rnd = R("course", c, side, lod)
            buried = y < -.2
            # stones over exactly three metres: what runs past +1.5 is what the next length is missing at -1.5
            widths = []
            while sum(widths) < 3.0:
                w = rnd.uniform(.2, .5) if lod == 0 else rnd.uniform(.55, .9)
                if buried:
                    w = rnd.uniform(.55, .8)
                widths.append(w)
            fit = 3.0 / sum(widths)
            x = -1.5 + rnd.uniform(-.1, .1)
            for i, w in enumerate(widths):
                w *= fit
                key = (c, side, i, lod)
                q = R("face", *key)
                front = 0.0 if side > 0 else math.pi      # the stone's front looks out of the wall
                if buried:
                    stone(k, (x + w / 2, y, side * (half(0) - .1)), (w, h * 1.1, .2), 1, key, tone=.4, ao=.7, moss=.2,
                          yaw=front, both=False)
                else:
                    hh = h * q.uniform(.86, 1.14)
                    deep = q.uniform(.17, .23)
                    pair = lod == 0 and w < .34 and q.random() < .22
                    z = side * (half(y) - deep / 2 + q.uniform(-.012, .03))
                    green = (q.uniform(0, .5) if y < .2 else q.uniform(0, .25)) + (.12 if side < 0 else 0)
                    args = dict(yaw=front + q.uniform(-.09, .09), roll=q.uniform(-.07, .07), pitch=q.uniform(-.05, .05) - .06,
                                both=False)
                    if pair:          # two thin ones where one would not fit
                        for j, (f, dy) in enumerate(((.52, -.24), (.46, .26))):
                            stone(k, (x + w / 2 + q.uniform(-.02, .02), y + hh * dy, z), (w, hh * f, deep), lod, (*key, j),
                                  tone=q.uniform(.25, .85), moss=green, **args)
                    else:
                        args["both"] = lod == 0 and (c == len(courses) - 1 or i in (0, len(widths) - 1))
                        stone(k, (x + w / 2, y + q.uniform(-.015, .015), z), (w * 1.02, hh, deep), lod, key,
                              tone=q.uniform(.25, .85), moss=green, **args)
                    # pinnings: chips wedged into the bigger gaps
                    if lod == 0 and 0 < i and q.random() < .25:
                        stone(k, (x + q.uniform(-.02, .02), y + h * q.choice((-.45, .45)), side * (half(y) - .045)),
                              (q.uniform(.06, .11), q.uniform(.045, .07), .08), 1, (*key, "pin"), roll=q.uniform(-.5, .5),
                              yaw=front, tone=q.uniform(.2, .7), moss=green, ao=.85, both=False)
                x += w
    # cope stones stood on edge along the top, leaning on one another
    rnd = R("cope", lod)
    thick = []
    while sum(thick) < 3.0:
        thick.append(rnd.uniform(.1, .17) if lod == 0 else rnd.uniform(.4, .6))
    fit = 3.0 / sum(thick)
    x = -1.5
    for i, t in enumerate(thick):
        t *= fit
        q = R("copeq", i, lod)
        hh = q.uniform(.2, .33)
        lean = q.uniform(-.14, .34) if lod == 0 else .1
        stone(k, (x + t / 2, .925 + hh * .15 + q.uniform(-.03, .02), q.uniform(-.035, .035)),
              (t * 1.12, hh, q.uniform(.37, .5)), lod, ("cope", i), roll=lean, yaw=q.uniform(-.14, .14),
              tone=q.uniform(.25, .85), moss=q.uniform(.1, .55), corner=.45, rough=.22)
        x += t
    if lod == 0:
        for i in range(16):
            q = R("walltuft", i)
            side = q.choice((-1, 1))
            p = V((q.uniform(-1.5, 1.5), -.01, side * q.uniform(.33, .40)))
            for j in range(3):
                blade(k, p + V((q.uniform(-.03, .03), 0, q.uniform(-.02, .02))),
                      p + V((q.uniform(-.07, .07), q.uniform(.07, .18), side * q.uniform(-.02, .06))), q.uniform(.008, .014),
                      moss=q.uniform(.5, .9), tone=q.uniform(.7, 1))
    k.col((0, .65, 0), (3, 1.3, .6))


# ------------------------------------------------------------------ paling and wattle

def pale(k, x, w, h, key, z=.012, t=.022, lod=0, lift=0.0, lean=0.0, turn=0.0):
    """A cleft pale: flat behind, rounded in front, its point cut with two or three blows."""
    rnd = R("pale", key)
    tipx = rnd.uniform(-.3, .3) * w
    tone = rnd.uniform(.4, .9)
    levels = [(-.1 + lift, 1.0), (.48, rnd.uniform(.92, 1.05)), (h - rnd.uniform(.07, .13), .98)]
    if lod:
        levels = [(-.1, 1.0), (h - .08, 1.0)]
    rings = []
    bend = rnd.uniform(-.012, .012)
    for i, (y, s) in enumerate(levels):
        d = bend * math.sin(math.pi * clamp(y / h))
        half = w / 2 * s
        sec = [(-half, 0), (half, 0), (half * .86, t * .72), (w * rnd.uniform(-.12, .12), t), (-half * .86, t * .68)]
        yy = [y] * 5
        if i == len(levels) - 1:           # the shoulders are not level
            yy = [y + rnd.uniform(-.025, .025) for _ in sec]
        rings.append([V((px + d, q, pz)) for (px, pz), q in zip(sec, yy)])
    rings.append([V((tipx + px, h + rnd.uniform(-.006, .006), t * .5 + pz)) for px, pz in
                  ((-.008, -.004), (.008, -.004), (.008, .002), (0, .004), (-.008, .002))])
    m = Matrix.Translation((x, .86, z)) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(lean, 4, "X") @ Matrix.Translation((0, -.86, 0))
    rings = [[m @ p for p in r] for r in rings]
    skin(k, rings, "beam", False, 1.0, key=key,
         tone=lambda i, j, p: tone + (.18 if i >= len(levels) - 0 else 0) + (.1 if j in (2, 3) else 0),
         moss=lambda i, j, p: .3 if p.y < .15 else (.2 if i == len(levels) else .04))
    lid(k, rings[-1], V((0, 1, 0)), "beam", tone + .2)
    if lod == 0:
        lid(k, rings[0], V((0, -1, 0)), "beam", tone - .2, .6)
    return m


def nail(k, p, m=None, r=.011):
    """A square headed iron nail."""
    p = V(p)
    ring = [p + V((r, 0, 0)), p + V((0, r, 0)), p + V((-r, 0, 0)), p + V((0, -r, 0))]
    tip = p + V((0, 0, r * .8))
    if m is not None:
        ring, tip = [m @ q for q in ring], m @ tip
    verts = ring + [tip]
    faces = [face_out(verts, [j, (j + 1) % 4, 4], [(0, 0), (.02, 0), (.01, .02)], "iron",
                      (verts[j] + verts[(j + 1) % 4]) / 2 - sum(ring, V()) / 4 + (tip - sum(ring, V()) / 4) * .5) for j in range(4)]
    add(k, verts, faces, False, .6)


PALE_RAILS = (.30, .86)


def fence_pale(k, lod):
    for x, key in ((-1.5, "a"), (0.0, "m")):
        if lod == 0:
            riven_post(k, x, -.07, 1.06, .058, 0, "pale" + key, lean=.01, slant=.035, few=True)
            foot(k, x, -.06, .06, "pale" + key, grass=4)
        else:
            riven_post(k, x, -.07, 1.06, .058, lod, "pale" + key)
    if lod < 2:
        for level, y in enumerate(PALE_RAILS):
            for b, (x0, x1) in enumerate(((-1.5, 0.0), (0.0, 1.5))):
                key = f"pr{level}{b}"
                rnd = R(key)
                mid = rnd.uniform(-.014, .014)
                pts = [(x0, y, -.022), ((x0 + x1) / 2, y + mid, -.024), (x1, y, -.022)]
                cleft(k, pts, [.034, .037, .034], lod, key, -math.pi / 2, tone=.45, moss=.2, caps=(False, x1 >= 1.5))
    if lod == 2:
        k.sheet([[(x, -.1, .025), (x, y, .025)] for x, y in ((-1.48, 1.14), (.0, 1.06), (1.47, 1.13))], "beam", thick=.02,
                tone=.45)
    else:
        # widths that fill three metres exactly, so that the spacing runs on into the next length
        rnd = R("pales", lod)
        widths = []
        n = 22 if lod == 0 else 9
        for i in range(n):
            widths.append(rnd.uniform(.085, .155) if lod == 0 else rnd.uniform(.24, .3))
        gap = .022 if lod == 0 else .05
        fit = (3.0 - gap * n) / sum(widths)
        x = -1.5 + gap / 2
        for i, w in enumerate(widths):
            w *= fit
            q = R("palex", i)
            h = 1.14 + q.uniform(-.1, .1)
            cx = x + w / 2
            x += w + gap
            if lod == 0 and i == 15:          # one lost: its nails are still in the rails
                for y in PALE_RAILS:
                    nail(k, (cx + .01, y, .006))
                continue
            turn, lean, lift, z = q.uniform(-.025, .025), q.uniform(-.02, .02), q.uniform(-.01, .06), .012 + q.uniform(0, .006)
            if lod == 0 and i == 6:           # one hangs from its top nail
                turn, lift, z = .2, .12, .02
            m = pale(k, cx, w, h, i if lod == 0 else ("far", i), z=z, lod=lod, lift=lift, lean=lean, turn=turn)
            if lod == 0:
                for y in PALE_RAILS:
                    if not (i == 6 and y < .5):
                        nail(k, (q.uniform(-.015, .015), y, .0225), m)
        if lod == 0:
            for i in range(9):
                q = R("palegrass", i)
                p = V((q.uniform(-1.5, 1.5), -.01, q.uniform(.04, .09)))
                for j in range(2):
                    blade(k, p, p + V((q.uniform(-.07, .07), q.uniform(.07, .2), q.uniform(-.02, .07))), q.uniform(.008, .013),
                          moss=q.uniform(.5, .9), tone=q.uniform(.7, 1))
    k.col((0, .65, 0), (3, 1.3, .14))


def fence_wattle(k, lod):
    stakes = [-1.5 + .5 * i for i in range(6)]
    amp = .036
    for i, x in enumerate(stakes):
        rnd = R("wstake", i)
        top = 1.11 + rnd.uniform(-.05, .08)
        lx = rnd.uniform(-.022, .022)
        pts = [(x, -.5, 0), (x, .05, 0), (x + lx * .4, .6, rnd.uniform(-.007, .007)), (x + lx, top - .02, 0), (x + lx * 1.05, top, 0)]
        if lod == 0:
            rod(k, pts, [.027, .028, .025, .022, .019], 7, "beam", smooth=True, caps=(False, True), tone=rnd.uniform(.35, .65),
                moss=.15, rough=.1, key=("ws", i))
        elif lod == 1 or i % 2 == 0:
            rod(k, [pts[0], pts[-1]], [.03, .025], 3, "beam", smooth=False, tone=.45, key=("ws", i))
    if lod == 0:
        rows = 29
        for row in range(rows):
            rnd = R("weave", row)
            y = .045 + row * .0335
            sign = 1 if row % 2 else -1
            lift = [rnd.uniform(-.012, .012) for _ in range(13)]
            thick = rnd.uniform(.0165, .0235)
            tone = rnd.uniform(.2, .95)
            pts, radii = [], []
            for i in range(13):
                x = -1.5 + i * .25
                join = i in (0, 12)
                z = sign * amp * math.cos(math.pi * (x + 1.5) / .5)
                pts.append((x, y + (lift[0] if join else lift[i]), z))
                radii.append(.019 if join else thick * rnd.uniform(.88, 1.12))
            rod(k, pts, radii, 3, "beam", smooth=True, tone=tone, roll=.5 + sign * .2, ao=.72 + .28 * (row % 2),
                moss=.25 if row < 4 else .03, per=.9, key=("weave", row))
        # rod ends where a new one was started
        for j in range(22):
            rnd = R("twig", j)
            i = rnd.randrange(6)
            side = rnd.choice((-1, 1))
            x = stakes[i] + rnd.uniform(.06, .2) * (1 if i == 0 else rnd.choice((-1, 1)))
            y = rnd.uniform(.08, 1.0)
            p = V((x, y, side * .02))
            d = V((rnd.choice((-1, 1)) * rnd.uniform(.06, .13), rnd.uniform(-.015, .045), side * rnd.uniform(.035, .065)))
            rod(k, [p, p + d], [.009, .0035], 5, "beam", smooth=True, caps=(False, True), tone=rnd.uniform(.4, .8), cap="flat",
                key=("twig", j))
        for x in stakes:
            foot(k, x, 0, .045, ("wat", x), grass=7, earth=False)
    else:
        rows = 4 if lod == 1 else 1
        step = .99 / rows
        nx = 12 if lod == 1 else 1
        for row in range(rows):
            sign = 1 if row % 2 else -1
            rings = []
            for i in range(nx // (2 if lod == 1 else 1) + 1):
                x = -1.5 + 3 * i / (nx // (2 if lod == 1 else 1))
                z = sign * amp * math.cos(math.pi * (x + 1.5) / .5) if lod == 1 else 0
                y0, y1 = .035 + row * step, .035 + (row + 1) * step
                rings.append([V((x, y0, z - .014)), V((x, y0, z + .014)), V((x, y1 - .008, z + .014)), V((x, y1 - .008, z - .014))])
            skin(k, rings, "beam", False, 1.2, tone=.4 + .12 * (row % 2), ao=.75, key=("wfar", row), swap=True)
    k.col((0, .65, 0), (3, 1.3, .14))


# ------------------------------------------------------------------ gates

GATE_BARS = (.20, .42, .66, .91, 1.17)


def gate_leaf(k, lod):
    """Hinge at x = 0, the leaf runs towards +x."""
    w = 2.62
    if lod == 2:
        for y in (.3, 1.14):
            timber(k, (.08, y, 0), (w, y - .02, 0), .045, .1, c=0, ends=(False, False), key="gfar")
        timber(k, (w - .06, .12, 0), (w - .06, 1.27, 0), .09, .08, c=0, up=(0, 0, 1), ends=(False, True), grain=False, key="gfs")
        timber(k, (.1, .2, 0), (w - .1, 1.12, 0), .03, .08, c=0, ends=(False, False), key="gfb", up=(0, 0, 1))
        return
    for i, y in enumerate(GATE_BARS):
        rnd = R("gbar", i)
        a = (.04, y + rnd.uniform(-.012, .012), 0)
        b = (w + rnd.uniform(-.015, .03), y - .02 + rnd.uniform(-.012, .012), 0)
        timber(k, a, b, .042, .082 + rnd.uniform(-.012, .012), c=.01 if lod == 0 else 0, segs=4 if lod == 0 else 1,
               sag=rnd.uniform(0, .016), warp=.006, tone=rnd.uniform(.4, .8), key=("gbar", i), ends=(False, lod == 0), moss=.08)
    for x, top in ((.09, 1.36), (w - .08, 1.25)):
        timber(k, (x, .1, 0), (x, top, 0), .1, .085, c=.014 if lod == 0 else 0, segs=3 if lod == 0 else 1, up=(0, 0, 1),
               key=("gstile", x), ends=(lod == 0, True), grain=lod == 0, moss=.1)
    # the brace rises from the hinge foot, on the front; a middle batten on the back
    timber(k, (.13, .21, .041), (w - .13, 1.13, .041), .03, .082, c=.008 if lod == 0 else 0, segs=3 if lod == 0 else 1, sag=.01,
           up=(-.33, .94, 0), tone=.6, key="gbrace", grain=lod == 0)
    timber(k, (w * .52, .14, -.042), (w * .52 + .02, 1.22, -.042), .074, .028, c=.007 if lod == 0 else 0, up=(0, 0, 1),
           key="gbatten", grain=lod == 0)
    if lod:
        return
    # strap hinges: a band along the bar, forked at its end, and the eye on the post's pintle
    for y in (GATE_BARS[1], GATE_BARS[4]):
        timber(k, (-.01, y, .028), (.52, y - .006, .028), .052, .007, "iron", c=.002, up=(0, 0, 1), tone=.45, grain=False,
               key=("strap", y))
        for dy in (-.024, .024):
            blade(k, (.5, y - .006, .033), (.63, y - .006 + dy, .033), .024, moss=0, tone=.4, mat="iron")
        rod(k, [(0, y - .045, 0), (0, y + .045, 0)], .025, 10, "iron", smooth=True, caps=(True, True), cap="flat", tone=.5,
            key=("eye", y))
        rod(k, [(0, y - .12, 0), (0, y - .048, 0)], .013, 8, "iron", smooth=True, tone=.4, key=("pintle", y))
        rod(k, [(-.14, y - .1, 0), (0, y - .1, 0)], .012, 6, "iron", smooth=False, tone=.4, key=("spike", y))
        for x in (.09, .25, .42):
            nail(k, (x, y - .004, .032))
    # oak pins at the joints
    for x in (.09, w - .08):
        for y in GATE_BARS:
            pin(k, (x, y - .018, .03), (x, y - .018, .058), .012, key=("gp", x, y))
    for x, y in ((w * .52, .66), (w * .52, .91), (.55, .37), (w - .55, .97)):
        pin(k, (x, y, .03), (x, y, .068), .011, key=("gb", x))


def gate_posts(k, lod):
    if lod == 0:
        riven_post(k, -1.5, 0, 1.52, .122, 0, "gatea", lean=0.0, crack=False, slant=.035)
        riven_post(k, 1.33, 0, 1.40, .10, 0, "gateb", lean=.008, slant=.045)
        foot(k, -1.5, 0, .12, "gatea", grass=18)
        foot(k, 1.33, 0, .10, "gateb", grass=14)
    else:
        riven_post(k, -1.5, 0, 1.52, .115, lod, "gatea", lean=0.0)
        riven_post(k, 1.33, 0, 1.40, .10, lod, "gateb", lean=.008)


def gate(k, lod, angle=0.0):
    gate_posts(k, lod)
    mark = k.mark()
    gate_leaf(k, lod)
    k.col((1.31, .75, 0), (2.62, 1.3, .1))
    k.move(mark, P.place(-1.37, 0, 0, math.radians(angle)))
    if lod == 0:
        # a withy loop over the end of the leaf holds it shut; open, it hangs on its post
        y = .97
        pts = []
        for i in range(25):
            a = TAU * i / 24
            if angle == 0:
                p = (1.262 + math.cos(a) * .145, y + .02 * math.sin(a * 2) - .012 * math.cos(a), math.sin(a) * .112)
            else:
                p = (1.33 + math.cos(a) * .112, y - .06 - .06 * max(-math.cos(a), 0) ** 2, math.sin(a) * .112)
            pts.append(p)
        rod(k, pts, .011, 5, "beam", smooth=True, tone=.85, key="loop")
        rod(k, [(q[0], q[1] + .016 * math.sin(i * 1.6), q[2] * 1.03) for i, q in enumerate(pts)], .007, 3, "beam", smooth=True,
            tone=.7, key="loop2")
    k.col((-1.5, .75, 0), (.22, 1.5, .22))
    k.col((1.33, .75, 0), (.2, 1.4, .2))


def gate_field(k, lod):
    gate(k, lod)


def gate_open(k, lod):
    gate(k, lod, 80)


# ------------------------------------------------------------------ the sparring ring

def ring_rail(k, lod):
    """Peeled round poles, two metres of them; the post is at the left end only."""
    if lod == 0:
        riven_post(k, -1.0, 0, 1.02, .08, 0, "ring", lean=.0, crack=True, slant=.022, moss=.08, few=True)
        foot(k, -1.0, 0, .08, "ring", grass=7)
    else:
        riven_post(k, -1.0, 0, 1.02, .08, lod, "ring", lean=.0)
    for i, (y, r) in enumerate(((.45, .047), (.92, .056))):
        rnd = R("ringpole", i)
        n = (6, 2, 1)[lod]
        pts, radii = [], []
        for j in range(n + 1):
            inner = 0 < j < n
            pts.append((-1.0 + 2.0 * j / n, y + (rnd.uniform(-.007, .007) - .007 * math.sin(math.pi * j / n) if inner else 0),
                        rnd.uniform(-.008, .008) if inner else 0))
            radii.append(r * (rnd.uniform(.93, 1.07) if inner else 1.0))
        # the top one is where people lean: pale and polished, nothing grows on it
        top = i == 1
        rod(k, pts, radii, ((14, 4, 3) if top else (10, 4, 3))[lod], "beam", smooth=lod == 0, caps=(False, lod < 2), cap="flat",
            per=1.6, rough=.035 if lod == 0 else 0, key=("ringpole", i),
            tone=(lambda a, b, p: .96 + .06 * math.sin(p.x * 7 + b)) if top else .66,
            moss=0.0 if top else .1)
        if lod == 0:
            # a knot or two trimmed flush
            for j in range(2):
                q = R("ringknot", i, j)
                x = q.uniform(-.7, .8)
                a = q.uniform(-.6, 1.4)
                d = V((0, math.cos(a), math.sin(a)))
                base = V((x, y - .005, 0)) + d * r * .7
                rod(k, [base, base + d * r * .38], [.019, .012], 7, "beam", smooth=False, caps=(False, True), tone=.45,
                    key=("ringknot", i, j))
    if lod == 0:
        for y, r in ((.45, .047), (.92, .056)):
            for s in (-1, 1):
                # crossed lashing of rawhide or withy round post and pole
                pts = []
                for j in range(23):
                    a = TAU * j / 11
                    pts.append((-1.0 + math.cos(a) * .086, y + s * math.cos(a) * r * .9 + (j / 22 - .5) * .022, math.sin(a) * .086))
                rod(k, pts, .0075, 3, "beam", smooth=True, tone=.9 if s > 0 else .75, key=("ringlash", y, s))
            pin(k, (-.945, y, .05), (-.935, y + .004, .11), .012, key=("ringpin", y))
    k.col((0, .5, 0), (2.0, 1.0, .14))


# ------------------------------------------------------------------ wheels, cart and wagon

def wheel(k, x, y, z, radius, lod, key):
    """A spoked wheel turning about the x axis: felloes, iron tyre, shaved spokes and a turned nave."""
    out = 1 if x > 0 else -1

    def around(section, n, mat, skip=(), per=1.0, tone=.5, smooth=False, moss=0.0, wob=0.0, name=""):
        rings = []
        for i in range(n + 1):
            a = TAU * i / n
            c, s = math.cos(a), math.sin(a)
            rnd = R(key, name, i % n)
            d = rnd.uniform(-wob, wob)
            rings.append([V((x + dx, y + (r + d) * s, z + (r + d) * c)) for r, dx in section])
        skin(k, rings, mat, smooth, per, tone=tone, moss=moss, key=(key, name), skip=skip)

    n = (32, 10, 6)[lod]
    ro, ri = radius - .019, radius - .105
    if lod == 0:
        felloe = [(ri, -.034), (ri + .012, -.046), (ro - .006, -.046), (ro, -.04), (ro, .04), (ro - .006, .046), (ri + .012, .046),
                  (ri, .034)]
        around(felloe, n, "beam", wob=.003, per=1.1, name="felloe",
               tone=lambda i, j, p: .42 + .2 * R(key, "f", min(i, n - 1) * 6 // n).random(), moss=.08)
        around([(radius - .016, -.047), (radius, -.042), (radius, .042), (radius - .016, .047)], n, "iron", name="tyre",
               tone=lambda i, j, p: .75 if j == 1 else .4)
        for i in range(16):       # nail heads on the tyre
            a = TAU * (i + .5) / 16
            c, s = math.cos(a), math.sin(a)
            p = V((x, y + radius * s, z + radius * c))
            t, o = V((0, c, -s)), V((0, s, c))
            verts = [p + t * .016, p + V((.012, 0, 0)), p - t * .016, p - V((.012, 0, 0)), p + o * .007]
            add(k, verts, [face_out(verts, [j, (j + 1) % 4, 4], [(0, 0), (.02, 0), (.01, .02)], "iron",
                                    (verts[j] + verts[(j + 1) % 4]) / 2 - p + o * .02) for j in range(4)], False, .8)
    else:
        around([(ri, -.045), (radius, -.045), (radius, .045), (ri, .045)], n, "beam", tone=.35, name="far")
    spokes = 12 if radius > .6 else 10
    spokes = (spokes, 5, 4)[lod]
    for i in range(spokes):
        a = TAU * (i + .3) / spokes
        d = V((0, math.sin(a), math.cos(a)))
        c = V((x, y, z))
        rnd = R(key, "spoke", i)
        tone = rnd.uniform(.45, .75)
        if lod == 0:
            rod(k, [c + d * .10, c + d * .17, c + d * (ri - .04), c + d * (ri + .012)],
                [.034, .029, .02, .019], 7, "beam", smooth=True, tone=tone, squash=1.0, key=(key, "sp", i), per=1.0)
        else:
            rod(k, [c + d * .08, c + d * (ri + .01)], [.035, .028], 3, "beam", smooth=False, tone=tone, key=(key, "sp", i))
    if lod == 0:
        k.lathe((x, y, z), [(.06, -.15), (.082, -.142), (.09, -.105), (.124, -.055), (.132, 0), (.124, .055), (.09, .105),
                            (.082, .142), (.06, .15)], 20, "beam", axis=(1, 0, 0), smooth=True, tone=.45, per_tile=1.0)
        for at, r in ((-.122, .0915), (-.062, .128), (.062, .128), (.122, .0915)):
            k.lathe((x, y, z), [(r, at - .016), (r + .006, at - .012), (r + .006, at + .012), (r, at + .016)], 20, "iron",
                    axis=(1, 0, 0), smooth=False, tone=.55)
        # the axle's end and the pin that holds the wheel on
        k.lathe((x + out * .15, y, z), [(.05, -.01), (.05, .028), (.038, .042)], 12, "beam", axis=(out, 0, 0), smooth=False,
                tone=.3)
        timber(k, (x + out * .178, y - .055, z), (x + out * .178, y + .085, z), .014, .022, "iron", c=0, up=(1, 0, 0),
               tone=.6, grain=False, key=(key, "linch"))
    else:
        k.lathe((x, y, z), [(.11, -.1), (.11, .1)], 5, "beam", axis=(1, 0, 0), smooth=False, tone=.3)


def plank_bed(k, x0, x1, z0, z1, y, count, thick, lod, key, gap=.014):
    """Bed boards laid along z, with gaps you can see the frame through."""
    if lod:
        timber(k, ((x0 + x1) / 2, y, z0), ((x0 + x1) / 2, y, z1), x1 - x0, thick, "beam", c=0, grain=False, key=key)
        return
    rnd = R(key, "w")
    widths = [rnd.uniform(.8, 1.2) for _ in range(count)]
    fit = (x1 - x0 - gap * (count - 1)) / sum(widths)
    x = x0
    for i, w in enumerate(widths):
        w *= fit
        q = R(key, i)
        dy = q.uniform(-.006, .006)
        timber(k, (x + w / 2, y + dy, z0 - q.uniform(0, .06)), (x + w / 2, y + dy, z1 + q.uniform(0, .06)), w, thick, "beam",
               c=.007, segs=2, sag=q.uniform(0, .008), tone=q.uniform(.4, .85), key=(key, i))
        for z in (z0 + .12, z1 - .12):
            top = y + dy + thick / 2 + .001
            verts = [V((x + w / 2 + a, top, z + b)) for a, b in ((-.009, 0), (0, -.009), (.009, 0), (0, .009))] + [V((x + w / 2, top + .006, z))]
            add(k, verts, [face_out(verts, [j, (j + 1) % 4, 4], [(0, 0), (.02, 0), (.01, .02)], "iron",
                                    (verts[j] + verts[(j + 1) % 4]) / 2 - V((x + w / 2, top - .01, z))) for j in range(4)], False, .5)
        x += w + gap


def rave(k, x, z0, z1, floor, height, lod, key, posts, flare=.06):
    """An open side: round staves let into the bed rail and a top rail, standing outwards."""
    out = 1 if x > 0 else -1
    if lod == 2:
        timber(k, (x + out * flare * .8, floor + height * .75, z0), (x + out * flare * .8, floor + height * .75, z1), .04,
               height * .45, c=0, grain=False, key=key)
        return
    n = posts if lod == 0 else 3
    for i in range(n):
        z = z0 + (z1 - z0) * i / (n - 1)
        rnd = R(key, i)
        foot_ = V((x, floor - .06, z))
        head = V((x + out * flare + rnd.uniform(-.012, .012), floor + height + rnd.uniform(.035, .075), z + rnd.uniform(-.02, .02)))
        if lod == 0:
            rod(k, [foot_, foot_.lerp(head, .5) + V((rnd.uniform(-.006, .006), 0, rnd.uniform(-.008, .008))), head],
                [.025, .022, .019], 8, "beam", smooth=True, caps=(False, True), tone=rnd.uniform(.4, .75), key=(key, "st", i))
        else:
            rod(k, [foot_, head], [.025, .022], 3, "beam", smooth=False, key=(key, "st", i))
    for j, (f, h, dz) in enumerate(((.45, .065, .07), (1.0, .08, .11))):
        y = floor + height * f
        xx = x + out * (flare * f + .031)
        rnd = R(key, "r", j)
        timber(k, (xx, y, z0 - dz), (xx, y + rnd.uniform(-.02, .02), z1 + dz), .034, h, c=.009 if lod == 0 else 0,
               segs=4 if lod == 0 else 1, sag=.015, tone=.5 + .15 * j, key=(key, "rail", j), grain=lod == 0)
        if lod == 0:
            for i in range(n):
                z = z0 + (z1 - z0) * i / (n - 1)
                if j:
                    pin(k, (xx, y - .004, z), (xx + out * .03, y - .004, z), .009, key=(key, "rp", i, j))


def axle(k, half, y, z, lod):
    rod(k, [(-half, y, z), (half, y, z)], .048, (12, 5, 3)[lod], "beam", smooth=lod == 0, tone=.35, key=("axle", z))


def straw(k, centre, rx, ry, rz, lod, key, stalks):
    """A heap of loose straw: a ragged body with stalks lying every way over it."""
    rnd = R("heap", key)
    k.lump(centre, rx * .9, ry * .85, rz * .9, "straw", sides=(13, 5)[lod], stacks=(3, 1)[lod], rough=.34, seed=key, flat=.75,
           tone=.3, ao=.7, smooth=False, per_tile=.9)
    if lod:
        return
    c = V(centre)
    for i in range(stalks):
        a, e = rnd.uniform(0, TAU), math.asin(rnd.random() ** .8)
        d = V((math.cos(a) * math.cos(e), math.sin(e), math.sin(a) * math.cos(e)))
        p = c + V((d.x * rx, d.y * ry, d.z * rz)) * rnd.uniform(.78, 1.0)
        run = V((rnd.uniform(-1, 1), rnd.uniform(-.25, .3), rnd.uniform(-1, 1)))
        run = (run - d * run.dot(d) * .8).normalized() * rnd.uniform(.1, .28)
        spike(k, p - run / 2, p + run / 2 + d * rnd.uniform(0, .05), rnd.uniform(.0045, .0075), "straw", tone=rnd.uniform(.3, 1.0),
                ao=rnd.uniform(.7, 1.0))


def cart(k, lod):
    r = .66
    if lod == 2:
        for x in (-.80, .80):
            P.far_wheel(k, x, r, -.25, r)
        P.box(k, -.68, .72, -1.3, .68, 1.2, .7)
        k.lump((0, 1.22, -.3), .55, .22, .7, "straw", sides=5, stacks=1)
        for x in (-.42, .42):
            timber(k, (x, .74, .7), (x, .05, 2.55), .08, .08, c=0, ends=(False, False), key="cfs")
        return
    for x in (-.80, .80):
        wheel(k, x, r, -.25, r, lod, f"cart{x}")
    axle(k, .9, r, -.25, lod)
    mark = k.mark()
    floor = .0
    plank_bed(k, -.62, .62, -1.05, .95, floor, 7, .036, lod, "cartfloor")
    if lod == 0:
        for x in (-.60, .60):
            timber(k, (x, floor - .078, -1.14), (x, floor - .078, 1.04), .095, .115, c=.014, segs=2, key=("cbeam", x), tone=.4)
        for z in (-.85, .0, .80):
            timber(k, (-.69, floor - .058, z), (.69, floor - .058, z), .082, .07, c=.01, key=("ccross", z), tone=.5)
    else:
        for x in (-.60, .60):
            timber(k, (x, floor - .078, -1.12), (x, floor - .078, 1.02), .095, .115, c=0, grain=False, key=("cbeam", x))
    for x in (-.665, .665):
        rave(k, x, -.98, .9, floor, .50, lod, f"cartside{x}", 8, .10)
    if lod < 2:
        for y in ((.11, .265, .42) if lod == 0 else (.2,)):
            rnd = R("tail", y)
            timber(k, (-.70, floor + y, -1.015), (.70, floor + y + rnd.uniform(-.014, .014), -1.015), .13, .032 if lod == 0 else .03,
                   c=.008 if lod == 0 else 0, up=(0, 0, 1), tone=rnd.uniform(.35, .8), key=("tail", y), grain=lod == 0)
    straw(k, (.05, floor + .07, -.35), .57, .21, .62, lod, "cartstraw", 420)
    straw(k, (-.18, floor + .05, .2), .36, .13, .48, lod, "cartstraw2", 180)
    if lod == 0:
        # a hay fork thrown in on top
        rod(k, [(.22, floor + .29, .72), (.02, floor + .31, -.05), (-.14, floor + .30, -.62)], [.019, .018, .019], 9, "beam",
            caps=(True, False), tone=.9, key="fork", cap="flat")
        for dx in (-.085, 0, .085):
            rod(k, [(-.14, floor + .30, -.62), (-.16 + dx * .9, floor + .29, -.72), (-.19 + dx, floor + .25, -.98)],
                [.014, .011, .004], 6, "beam", tone=.85, key=("tine", dx))
    pivot = V((0, 0, -.25))
    tilt = math.asin((r + .12 - .06) / 2.55)
    under = Matrix.Translation((0, r + .12, -.25)) @ Matrix.Rotation(tilt * .42, 4, "X") @ Matrix.Translation(-pivot)
    k.move(mark, under)
    for x in (-.48, .48):
        start = under @ V((x, -.092, .75))
        end = V((x * .82, .045, 2.55))
        mid = start.lerp(end, .5) + V((0, .05, 0))
        rod(k, [under @ V((x, -.092, -.2)), start, mid, end], [.056, .055, .047, .037], (10, 4, 3)[lod], "beam", smooth=lod == 0,
            caps=(False, True), tone=.55, rough=.05, key=("shaft", x))
    if lod == 0:
        rod(k, [(-.47, .262, 2.2), (.47, .256, 2.2)], .026, 10, "beam", caps=(True, True), tone=.7, key="splinter")
        for x in (-.48, .48):
            timber(k, (x, r - .03, -.25), (x, r + .11, -.25), .13, .12, c=.012, up=(0, 0, 1), ends=(False, False), key=("block", x))
            rod(k, [(x * .82 - .02, .05, 2.53), (x * .82 + .0, .05, 2.565)], .044, 10, "iron", caps=(False, True), cap="flat",
                key=("ferrule", x))
    k.col((0, .85, -.3), (1.85, 1.3, 2.2))
    k.col((0, .35, 1.75), (1.0, .5, 1.5))


def cask(k, x, y, z, lod, key, lying=False, yaw=0.0, s=1.0):
    """A stave cask with proud hoops and its head sunk in the chime."""
    rnd = R("cask", key)
    sides = (20, 6)[lod]
    H = .90 * s
    curve = lambda h: (.338 - (.338 - .262) * ((h - .45) / .45) ** 2) * s
    tone = rnd.uniform(.4, .7)
    mark = k.mark()
    heights = (0, .09, .22, .45, .68, .81, .9) if lod == 0 else (0, .45, .9)

    def bulge(h):                 # the staves as they are built: straight between their rings
        for a, b in zip(heights, heights[1:]):
            if h <= b:
                return curve(a) + (curve(b) - curve(a)) * (h - a) / (b - a)
        return curve(h)

    rings = []
    for h in heights:
        rings.append([V((bulge(h) * math.cos(TAU * j / sides), h * s, bulge(h) * math.sin(TAU * j / sides))) for j in range(sides)])
    skin(k, rings, "boards", False, 2.0, key=key, tone=lambda i, j, p: tone + .24 * (R(key, "st", j).random() - .5))
    ring = lambda r, h: [V((r * math.cos(TAU * j / sides), h, r * math.sin(TAU * j / sides))) for j in range(sides)]
    for top, way in ((H, 1), (0.0, -1)):
        if lod or (way < 0 and not lying):
            if way > 0:
                lid(k, ring(.262 * s, top), V((0, way, 0)), "beam", tone + .1)
            continue
        r_out, r_in, sunk = .262 * s, .236 * s, top - way * .032 * s
        verts = ring(r_out, top) + ring(r_in, top) + ring(r_in - .004, sunk)
        faces = []
        for j in range(sides):
            q = (j + 1) % sides
            faces.append(face_out(verts, [j, q, sides + q, sides + j], [(j * .02, 0), (q * .02, 0), (q * .02, .02), (j * .02, .02)],
                                  "beam", V((0, way, 0))))
            mid = (verts[sides + j] + verts[sides + q]) / 2
            faces.append(face_out(verts, [sides + j, sides + q, 2 * sides + q, 2 * sides + j],
                                  [(j * .02, 0), (q * .02, 0), (q * .02, .02), (j * .02, .02)], "beam", V((-mid.x, 0, -mid.z))))
        add(k, verts, faces, False, tone + .12, [1.0] * (2 * sides) + [.65] * sides)
        lid(k, ring(r_in - .004, sunk), V((0, way, 0)), "beam", tone - .05, .85, per=.9)
    hoops = (.045, .17, .73, .855) if lod == 0 else (.17, .73)
    for h in hoops:
        a, b = h - .024, h + .024
        if lod == 0:
            rings = [ring(bulge(a) + .001, a * s), ring(bulge(a) + .007, a * s + .004), ring(bulge(b) + .007, b * s - .004),
                     ring(bulge(b) + .001, b * s)]
        else:
            rings = [ring(bulge(a) + .008, a * s), ring(bulge(b) + .008, b * s)]
        skin(k, rings, "iron", False, 1.0, key=(key, h), tone=.55)
    m = P.place(x, y, z, yaw)
    if lying:
        m = m @ Matrix.Translation((0, .342 * s, -H / 2)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    else:
        m = m @ Matrix.Rotation(rnd.uniform(0, TAU), 4, "Y")
    k.move(mark, m)


def sack(k, x, y, z, size, lod, key, yaw=0.0, lying=False):
    """A full sack, slumped, its mouth gathered and tied."""
    rnd = R("wsack", key)
    s = size
    sides = (14, 5)[lod]
    body = [(.20, 0, .6), (.262, .035, .6), (.272, .11, .65), (.245, .22, .75), (.222, .33, .8), (.175, .43, .85), (.085, .49, 1),
            (.055, .515, 1), (.082, .555, 1), (.105, .60, 1)]
    if lod:
        body = [(.26, .02, .6), (.23, .34, .8), (.055, .50, 1), (.09, .58, 1)]
    lean = V((rnd.uniform(-.06, .06), 0, rnd.uniform(-.05, .05)))
    creases = [rnd.uniform(-.1, .1) for _ in range(sides)]
    mark = k.mark()
    rings = []
    for j, (r, h, sq) in enumerate(body):
        ring = []
        for i in range(sides):
            a = TAU * i / sides + .3
            c, sn = math.cos(a), math.sin(a)
            q = r * s * (1 + creases[i] * (.4 + (j > 4)) + rnd.uniform(-.035, .035))
            dy = rnd.uniform(-.018, .018) * s if j not in (0,) else 0
            if j == len(body) - 1 and lod == 0:
                q *= 1 + .1 * (i % 2)
                dy = rnd.uniform(-.022, .012) * s
            ring.append(V((math.copysign(abs(c) ** sq, c) * q * 1.08, h * s + dy, math.copysign(abs(sn) ** sq, sn) * q * .85))
                        + lean * (h / .55) ** 2)
        rings.append(ring)
    skin(k, rings, "linen", True, .35, key=key, tone=rnd.uniform(.0, .3), ao=lambda i, j, p: .3 + .14 * min(i, 3) / 3 + .07 * R(key, i, j).random())
    lid(k, rings[0], V((0, -1, 0)), "linen", .1, .5, per=.8)
    mouth = sum(rings[-1], V()) / sides - V((0, .03 * s, 0))
    verts = rings[-1] + [mouth]
    add(k, verts, [face_out(verts, [j, (j + 1) % sides, sides], [(j * .03, 0), (j * .03 + .03, 0), (j * .03, .06)], "linen",
                            V((0, 1, 0))) for j in range(sides)], False, .05, [.45] * sides + [.25])
    if lod == 0:
        rod(k, [lean * .85 + V((.064 * s * math.cos(a), .515 * s, .053 * s * math.sin(a))) for a in [TAU * i / 12 for i in range(13)]],
            .01 * s, 4, "beam", tone=.7, key=(key, "tie"))
    m = P.place(x, y, z, yaw)
    if lying:
        m = m @ Matrix.Translation((0, .2 * s, -.27 * s)) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Scale(.82, 4, (0, 0, 1))
    else:
        m = m @ Matrix.Rotation(rnd.uniform(-.08, .08), 4, "Z")
    k.move(mark, m)


def wagon(k, lod):
    if lod == 2:
        for x in (-.86, .86):
            P.far_wheel(k, x, .52, 1.02, .52)
            P.far_wheel(k, x, .64, -1.02, .64)
        P.box(k, -.75, .83, -1.6, .75, 1.42, 1.55)
        k.lump((0, 1.5, -.9), .55, .42, .65, "linen", sides=5, stacks=1)
        k.lump((0, 1.5, .7), .5, .35, .7, "boards", sides=5, stacks=1)
        timber(k, (0, .5, 1.05), (0, .06, 2.85), .09, .09, c=0, ends=(False, False), key="wfp")
        return
    for x in (-.86, .86):
        wheel(k, x, .52, 1.02, .52, lod, f"wf{x}")
        wheel(k, x, .64, -1.02, .64, lod, f"wr{x}")
    for y, z in ((.52, 1.02), (.64, -1.02)):
        axle(k, .96, y, z, lod)
        if lod == 0:
            timber(k, (-.62, y + .1, z), (.62, y + .1, z), .17, .13, c=.016, segs=2, key=("bolster", z), tone=.4)
            if y < .6:
                timber(k, (-.4, .72, z), (.4, .72, z), .15, .14, c=.015, key="turn", tone=.55)
    floor = .87
    plank_bed(k, -.62, .62, -1.6, 1.55, floor, 6, .042, lod, "wagonfloor")
    if lod < 2:
        for x in (-.55, .55):
            timber(k, (x, floor - .08, -1.66), (x, floor - .08, 1.61), .1, .11, c=.014 if lod == 0 else 0, segs=3 if lod == 0 else 1,
                   key=("wbeam", x), tone=.4, grain=lod == 0)
    if lod == 0:
        for z in (-1.45, -.4, .45, 1.42):
            timber(k, (-.69, floor - .055, z), (.69, floor - .055, z), .08, .062, c=.01, key=("wcross", z))
    for x in (-.665, .665):
        rave(k, x, -1.53, 1.48, floor, .55, lod, f"wagonside{x}", 10, .17)
    for z, key in ((-1.615, "b"), (1.575, "f")):
        for y in ((.11, .275, .44) if lod == 0 else (.27,)):
            q = R(key, int(y * 100))
            timber(k, (-.74, floor + y, z), (.74, floor + y + q.uniform(-.012, .012), z), .14 if lod == 0 else .42, .03,
                   c=.008 if lod == 0 else 0, up=(0, 0, 1), tone=q.uniform(.35, .85), key=(key, y), grain=lod == 0)
    # the pole lies on the ground ahead
    rod(k, [(0, .50, 1.05), (0, .24, 2.0), (0, .055, 2.85)], [.058, .05, .04], (12, 4, 3)[lod], "beam", smooth=lod == 0,
        caps=(False, True), tone=.5, key="pole")
    if lod == 0:
        rod(k, [(-.38, .2, 2.2), (.38, .19, 2.2)], .027, 10, "beam", caps=(True, True), tone=.65, key="bar")
        rod(k, [(0, .068, 2.79), (0, .045, 2.87)], .047, 12, "iron", caps=(False, True), cap="flat", key="tip")
    top = floor + .024
    for i, (x, z, yaw) in enumerate(((-.33, -1.3, .4), (.25, -1.25, 2.1), (-.28, -.78, 1.2), (.3, -.7, .2))[:4 if lod == 0 else 2]):
        sack(k, x, top, z, 1.02 - .04 * i, lod, f"wg{i}", yaw)
    sack(k, -.02, top + .46, -1.02, 1.0, lod, "wgtop", 1.9, lying=True)
    cask(k, -.29, top, .66, lod, "wg1", s=.91)
    cask(k, .3, top, 1.06, lod, "wg2", s=.88)
    cask(k, .1, top, .04, lod, "wg3", lying=True, yaw=1.45, s=.84)
    if lod == 0:      # wedges under the lying cask, and a coil of rope
        for dz in (-.3, .3):
            timber(k, (-.18, top + .03, .04 + dz), (.4, top + .03, .04 + dz), .08, .06, c=.02, key=("chock", dz))
        pts = [(-.34 + math.cos(TAU * i / 12) * (.15 - .006 * i / 12), top + .016 + .022 * i / 36,
                .12 + math.sin(TAU * i / 12) * (.15 - .006 * i / 12)) for i in range(37)]
        rod(k, pts, .012, 4, "linen", tone=.0, ao=.45, key="rope")
    k.col((0, 1.0, 0), (2.0, 1.3, 3.4))
    k.col((0, .25, 2.25), (.3, .4, 1.3))


# ------------------------------------------------------------------ ladder and rack

def ladder(k, lod):
    a = math.radians(72)
    top, foot_ = 4 * math.sin(a), 4 * math.cos(a)
    for i, x in enumerate((-.24, .24)):
        pts = [(x * 1.12, -.02, foot_), (x * 1.075, top * .25, foot_ * .75 + .035), (x * 1.03, top * .5, foot_ * .5 + .05 - .012 * i),
               (x * .965, top * .75, foot_ * .25 + .047), (x * .9, top, .045)]
        radii = [.043, .041, .038, .035, .032]
        if lod == 0:
            cleft(k, pts, [r * 1.06 for r in radii], 0, ("ladder", i), 1.57 if i else -1.57,
                  tone=.6, moss=.06, caps=(True, True))
        else:
            rod(k, pts[::2], radii[::2], 4, "beam", smooth=False, caps=(True, True), cap="flat", tone=.55, key=("ladder", i))
    n = 13 if lod == 0 else 8
    for j in range(n):
        f = (j + .8) / (n + .6)
        rnd = R("rung", j)
        half = .24 * (1.12 - .22 * f)
        p = V((0, top * f, foot_ * (1 - f) + .045 * f + .03 * math.sin(math.pi * f)))
        a_, b_ = p + V((-half - .052, rnd.uniform(-.012, .012), 0)), p + V((half + .052, rnd.uniform(-.012, .012), 0))
        if lod == 0:
            # worn thin where the boots go
            rod(k, [a_, a_.lerp(b_, .2), a_.lerp(b_, .5) + V((0, -.006, 0)), a_.lerp(b_, .8), b_], [.02, .022, .017, .022, .02], 9,
                "beam", caps=(True, True), tone=rnd.uniform(.5, .95), key=("rung", j), per=.9, cap="flat")
            if j % 3 == 0:
                for side, end in ((-1, a_), (1, b_)):
                    timber(k, end + V((side * -.008, -.03, .004)), end + V((side * -.006, .034, .004)), .009, .018, c=0, up=(1, 0, 0),
                           tone=.3, grain=False, key=("wedge", j, side))
        else:
            rod(k, [a_, b_], .02, 3, "beam", smooth=False, caps=(True, True), cap="flat", tone=rnd.uniform(.4, .8), key=("rung", j))


def disc_ring(r, z, n):
    return [V((r * math.cos(TAU * i / n), r * math.sin(TAU * i / n), z)) for i in range(n)]


def shield(k, centre, r, lod, key, rect, yaw=0.0, lean=0.0):
    """A round board shield: painted quarters, an iron rim and a domed boss."""
    n = (28, 7)[lod]
    mark = k.mark()
    rnd = R("shield", key)
    tone = rnd.uniform(.4, .65)
    skin(k, [disc_ring(r, -.016, n), disc_ring(r, .018, n)], "beam", False, 1.0, key=key, tone=tone - .1)
    lid(k, disc_ring(r, -.016, n), V((0, 0, -1)), "beam", tone)
    face = disc_ring(r * .9, .022, n)
    verts = [V((0, 0, .024))] + face + disc_ring(r, .018, n)
    faces = []
    for i in range(n):
        q = (i + 1) % n
        painted = (i * 4 // n) % 2 == 0
        idx = [0, 1 + i, 1 + q]
        uvs = ([(rect[0], rect[1]), (rect[2], rect[1]), (rect[2], rect[3])] if painted else
               [(verts[v].x / .9, verts[v].y / .9) for v in idx])
        faces.append(face_out(verts, idx, uvs, "painted" if painted else "beam", V((0, 0, 1))))
        faces.append(face_out(verts, [1 + i, 1 + q, 1 + n + q, 1 + n + i], [(0, 0), (.05, 0), (.05, .03), (0, .03)], "beam", V((0, 0, 1))))
    add(k, verts, faces, False, .45 if lod else tone)
    if lod == 0:
        rim = [(r - .02, .02), (r - .016, .034), (r + .006, .034), (r + .012, .02), (r + .012, .0), (r + .004, -.01)]
        skin(k, [[V((q * math.cos(TAU * i / n), q * math.sin(TAU * i / n), z)) for q, z in rim] for i in range(n + 1)], "iron", False,
             1.0, key=(key, "rim"), tone=.55)
        for i in range(10):
            a = TAU * (i + .5) / 10
            nail(k, (math.cos(a) * (r - .004), math.sin(a) * (r - .004), .034), r=.01)
    k.lathe((0, 0, .02), [(.085, 0), (.085, .012), (.066, .016), (.058, .04), (.036, .057), (.008, .064)], (18, 5)[lod], "iron",
            axis=(0, 0, 1), smooth=lod == 0, tone=.55)
    k.move(mark, Matrix.Translation(centre) @ Matrix.Rotation(yaw, 4, "Y") @ Matrix.Rotation(lean, 4, "X"))


def waster(k, x, z, lod, key, lean):
    """A wooden practice sword, point down."""
    mark = k.mark()
    rings = []
    for y, w, t in ((0, .004, .004), (.05, .024, .008), (.12, .033, .011), (.40, .035, .012), (.735, .037, .013)):
        rings.append([V((-w, y, 0)), V((-w * .55, y, t)), V((w * .55, y, t)), V((w, y, 0)), V((w * .55, y, -t)), V((-w * .55, y, -t))])
    skin(k, rings, "beam", False, .9, key=("blade", key), tone=.85)
    timber(k, (-.115, .752, 0), (.115, .752, 0), .034, .034, c=.009 if lod == 0 else 0, tone=.55, key=("guard", key), grain=lod == 0)
    rod(k, [(0, .768, 0), (0, .87, 0), (0, .972, 0)], [.019, .022, .017], (10, 4)[lod], "beam",
        tone=.3, key=("grip", key))
    if lod == 0:
        for i in range(5):     # cord binding
            rod(k, [(math.cos(TAU * j / 9) * .0235, .80 + i * .032 + .008 * j / 9, math.sin(TAU * j / 9) * .0235) for j in range(10)],
                .0045, 3, "linen", tone=.0, ao=.4, key=("bind", key, i))
    k.lathe((0, .965, 0), [(.017, 0), (.034, .014), (.038, .032), (.03, .05), (.012, .058)], (12, 5)[lod], "beam", smooth=lod == 0,
            tone=.5)
    k.move(mark, Matrix.Translation((x, .06, z)) @ Matrix.Rotation(lean, 4, "X"))


def rack(k, lod):
    if lod == 2:
        for x in (-.85, .85):
            timber(k, (x, -.6, -.1), (x, 1.32, -.1), .11, .11, c=0, up=(0, 0, 1), ends=(False, False), key=("rf", x))
        for x, rect in ((.52, P.GREEN), (.92, P.BLUE)):
            k.lathe((x, .49, .18), [(.3, -.02), (.3, .02)], 4, "painted", axis=(0, .2, 1), rect=rect, smooth=False)
        return
    for x in (-.85, .85):
        timber(k, (x, -.6, -.1), (x, 1.32 + (x > 0) * .012, -.1), .11, .11, c=.018 if lod == 0 else 0, segs=3 if lod == 0 else 1,
               up=(0, 0, 1), ends=(False, True), key=("rpost", x), grain=lod == 0, moss=.1)
        timber(k, (x, .052, -.46), (x, .048, .36), .12, .10, c=.02 if lod == 0 else 0, key=("rfoot", x), grain=lod == 0, moss=.15)
        if lod == 0:
            timber(k, (x, .085, .29), (x, .47, -.055), .07, .06, c=.01, up=(1, 0, 0), ends=(False, False), key=("strut", x))
            pin(k, (x - .075, .42, -.08), (x + .075, .42, -.08), .012, key=("rpin", x))
    timber(k, (-.99, .90, -.02), (.99, .895, -.02), .05, .092, c=.01 if lod == 0 else 0, segs=4 if lod == 0 else 1, sag=.008,
           key="rtop", grain=lod == 0, tone=.6)
    timber(k, (-.99, .14, .1), (.99, .142, .1), .145, .046, c=.01 if lod == 0 else 0, segs=3 if lod == 0 else 1, key="rlow",
           grain=lod == 0, tone=.45, moss=.12)
    rod(k, [(-.96, 1.22, -.1), (0, 1.212, -.098), (.96, 1.216, -.1)], [.033, .035, .032], (16, 4)[lod], "beam", smooth=lod == 0,
        caps=(True, True), cap="flat", tone=.65, key="rcap")
    for i, x in enumerate((-.62, -.38)):      # the third place is for the sword the player can take
        waster(k, x, .12, lod, i, -.13)
    if lod == 0:
        for x in (-.74, -.5, -.26, -.02, .2):
            rod(k, [(x, .9, -.0), (x, .932, .092)], [.018, .016], 10, "beam", caps=(False, True), tone=.75, key=("peg", x), cap="flat")
        # a coil of cord hung on the end post
        for j, dy in enumerate((0, .012)):
            rod(k, [(-.85 + math.cos(TAU * i / 16) * (.09 - dy), 1.02 + math.sin(TAU * i / 16) * (.12 - dy), -.034 + j * .014)
                    for i in range(17)], .009, 4, "linen", tone=.0, ao=.4,
                key=("coil", j))
        foot(k, -.85, -.1, .07, "rack-a", grass=10, earth=False)
        foot(k, .85, -.1, .07, "rack-b", grass=10, earth=False)
    # the spear
    rod(k, [(.12, .13, .14), (.13, 1.17, .04), (.14, 2.22, -.06)], [.02, .019, .016], (12, 4)[lod], "beam", smooth=lod == 0,
        caps=(True, False), cap="flat", tone=.8, key="spear")
    rod(k, [(.139, 2.15, -.0535), (.141, 2.245, -.0625)], [.0225, .019], (12, 4)[lod], "iron", caps=(True, True), cap="flat",
        key="socket")
    head = []
    for y, w, t, z in ((2.235, .012, .012, -.0615), (2.30, .042, .011, -.068), (2.40, .024, .007, -.078), (2.50, .001, .001, -.088)):
        head.append([V((.14 - w, y, z)), V((.14, y, z + t)), V((.14 + w, y, z)), V((.14, y, z - t))])
    skin(k, head, "iron", False, .8, key="head", tone=.8)
    shield(k, (.52, .50, .17), .31, lod, "r1", P.GREEN, .06, -.20)
    shield(k, (.92, .47, .21), .29, lod, "r2", P.BLUE, .30, -.20)
    k.col((0, .65, -.05), (2.0, 1.3, .55))


# ------------------------------------------------------------------ making the meshes

def mesh_object(name, parts):
    coords, polys, uvs, cols, mats, smooth, names = [], [], [], [], [], [], []
    for verts, faces, soft, tone, ao, moss, glow in parts:
        base = len(coords)
        coords.extend((v.x, -v.z, v.y) for v in verts)
        each = lambda v, i: v[i] if isinstance(v, list) else v
        for idx, uv, mat in faces:
            p = [verts[i] for i in idx]
            normal = V()
            for i in range(len(p)):
                normal += (p[i] - p[0]).cross(p[(i + 1) % len(p)] - p[0])
            if normal.length < 1e-10:
                continue
            normal.normalize()
            if mat not in names:
                names.append(mat)
            polys.append([base + i for i in idx])
            mats.append(names.index(mat))
            smooth.append(soft)
            uvs.extend(uv)
            for i, q in zip(idx, p):
                # grime: darker at the foot and on faces that look down
                grime = each(ao, i) * (0.55 + 0.45 * clamp(q.y / 0.5)) * (1.0 - 0.3 * max(-normal.y, 0.0))
                green = each(moss, i) * (0.35 + 0.65 * max(normal.y, 0.0)) if mat != "straw" else each(moss, i) * .6
                cols.append((clamp(grime, .25), clamp(green, 0, .6), clamp(each(tone, i)), glow))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(coords, [], polys)
    for n in names:
        mesh.materials.append(P.material(n))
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


KITS = {  # name: (function, levels)
    **{f.__name__: (f, lv) for f, lv in (
        (fence_rail, 3), (fence_rail_b, 3), (fence_post, 2), (wall_dry, 3), (fence_pale, 3), (fence_wattle, 3), (gate_field, 3),
        (gate_open, 3), (ring_rail, 3), (cart, 3), (wagon, 3), (ladder, 2), (rack, 3))},
}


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
        if lod == 0 and k.boxes and name != "ladder":
            P.collision(f"{name}_COL", k.boxes)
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
