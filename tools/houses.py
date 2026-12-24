"""The dwellings and farm buildings. From the repo root:

    python3 /home/claude/work/hh/bl.py - tools/houses.py [kit ...]
"""

import math
import sys

sys.path.insert(0, "tools")
from bits import barrel, bench  # noqa: E402
from timber import UP, Opening, V, block, build_kit, chimney, gable_roof, noise, ring, slope, spike, stone  # noqa: E402

# ------------------------------------------------------------------ shared pieces


def lit_next(b):
    """Every third window has a light behind it."""
    b.windows = getattr(b, "windows", 0) + 1
    return b.windows % 3 == 2


def cut(a, c, holes):
    """The parts of the interval a..c not covered by holes."""
    out = []
    for h0, h1 in sorted(holes):
        if h0 > a:
            out.append((a, min(h0, c)))
        a = max(a, h1)
        if a >= c:
            break
    if a < c:
        out.append((a, c))
    return [(x, y) for x, y in out if y - x > 0.05]


def Win(u, sill=0.95, w=0.7, h=0.66, sh="open", kind="parchment"):
    return dict(u=u, sill=sill, w=w, h=h, shutters=sh, kind=kind)


def Door(u, w=1.0, h=1.9, y0=0.18, hinge=-1, step=True):
    return dict(u=u, w=w, h=h, y0=y0, hinge=hinge, step=step)


def openings(wins, doors):
    return [Opening(o["u"] - o["w"] / 2, o["u"] + o["w"] / 2, o["sill"], o["sill"] + o["h"]) for o in wins] + [
        Opening(o["u"] - o["w"] / 2, o["u"] + o["w"] / 2, o["y0"], o["y0"] + o["h"]) for o in doors]


def fittings(b, w, wins, doors, n=0.0):
    for o in wins:
        w.window(o["u"], o["sill"], o["w"], o["h"], lit=lit_next(b), kind=o["kind"], shutters=o["shutters"], n=n)
    for o in doors:
        w.door(o["u"], o["w"], o["h"], o["y0"], hinge=o["hinge"], step=o["step"], n=n)


def frame(b, w, y0, y1, infill="lime", posts=(), wins=(), doors=(), braces=(), mid=None, clips=(), top=None,
          sill=True, plate=True, tone=None, eaves=True, post_d=0.048, rails=(), dark=0.0, wattle=None):
    """A timber framed wall between y0 and y1: infill, sill beam, wall plate, posts, rails, braces."""
    holes = openings(wins, doors)
    bare = [Opening(*wattle)] if wattle and b.lod == 0 else []
    w.panel(y0, top or y1, infill, holes + bare, clips, eaves=y1 if eaves and not top else None, tone=tone,
            grime=1.0 - dark, moss=0.0, bays=posts if b.pegs else ())
    for o in bare:
        show_wattle(b, w, o, infill, tone or 0.5)
    if sill:
        for a, c in cut(-0.02, w.L + 0.02, [(o["u"] - o["w"] / 2 - 0.1, o["u"] + o["w"] / 2 + 0.1) for o in doors]):
            w.rail(y0 + 0.075, a, c, 0.16, d=0.044, major=True)
    if plate and not (b.lod == 2 and b.sparse and eaves and not top):
        w.rail(y1 - 0.085, -0.03, w.L + 0.03, 0.17, d=0.043, major=True)
    for i, u in enumerate(posts):
        if b.lod == 2 and b.sparse and i % 2 and i != len(posts) - 1:
            continue
        w.post(u, y0 + 0.01, y1 - 0.01, 0.16 + b.rng.uniform(-0.015, 0.025), d=post_d)
    if mid is not None:
        cuts = [(o.u0 - 0.08, o.u1 + 0.08) for o in holes if o.y0 - 0.1 < mid < o.y1 + 0.1]
        for a, c in cut(posts[0] if posts else 0, posts[-1] if posts else w.L, cuts):
            w.rail(mid, a, c, 0.12, d=0.037)
    for y, u0, u1 in rails:
        w.rail(y, u0, u1, 0.12, d=0.039)
    for p, q in braces:
        w.brace(p, q, 0.12, major=True)
    fittings(b, w, wins, doors)


def show_wattle(b, w, o, infill, tone):
    """A patch where the daub has fallen away: hazel rods woven round upright stakes."""
    w.reveal(o, 0.055, mat=infill)
    w.poly([(o.u0, o.y0), (o.u1, o.y0), (o.u1, o.y1), (o.u0, o.y1)], "daub", -0.055, grime=0.35, tone=0.3)
    W, H = o.u1 - o.u0, o.y1 - o.y0
    # the broken edge of the plaster, as fractions of the patch: outline point, ragged point
    edge = [((0, 0), (0.12, 0.1)), ((0.3, 0), (0.33, 0.04)), ((0.62, 0), (0.6, 0.15)), ((1, 0), (0.93, 0.08)),
            ((1, 0.45), (0.84, 0.42)), ((1, 1), (0.88, 0.8)), ((0.7, 1), (0.66, 0.93)), ((0.42, 1), (0.45, 0.72)),
            ((0, 1), (0.1, 0.88)), ((0, 0.5), (0.05, 0.46))]
    at = lambda f: (o.u0 + f[0] * W, o.y0 + f[1] * H)
    for i, (outer, inner) in enumerate(edge):
        next_outer, next_inner = edge[(i + 1) % len(edge)]
        w.poly([at(outer), at(next_outer), at(next_inner), at(inner)], infill, 0.001, tone=tone - 0.06,
               grime=[0.95, 0.95, 0.7, 0.7])
    stakes = [o.u0 + W * (k + 0.5) / 6 for k in range(6)]
    for u in stakes:
        b.cyl(w.pt(u, o.y0, -0.032), w.pt(u + b.rng.uniform(-0.015, 0.015), o.y1, -0.032), 0.012, sides=4,
              mat="beam", caps=(False, False), tone=0.7)
    y, row = o.y0 + 0.03, 0
    while y < o.y1 - 0.02:
        pts = [(o.u0, -0.032)] + [(u, -0.032 + (0.017 if (k + row) % 2 else -0.015)) for k, u in enumerate(stakes)] + [(o.u1, -0.032)]
        t = b.tone(0.2, 0.75)
        lift = b.rng.uniform(-0.008, 0.008)
        for (ua, na), (ub, nb) in zip(pts, pts[1:]):
            b.face([w.pt(ua, y - 0.014, na), w.pt(ub, y - 0.014 + lift, nb), w.pt(ub, y + 0.014 + lift, nb), w.pt(ua, y + 0.014, na)],
                   "beam", tone=t, vaxis=w.d, grime=0.95)
        y += 0.047
        row += 1


def rect(b, x0, x1, z0, z1):
    """The four walls of a rectangle: front (+z), right (+x), back, left."""
    return (b.wall((x0, z1), (x1, z1)), b.wall((x1, z1), (x1, z0)),
            b.wall((x1, z0), (x0, z0)), b.wall((x0, z0), (x0, z1)))


def footing(b, walls, y1, doors=((), (), (), ()), out=0.07, quoins=None):
    """quoins: per wall (start, stop), False where the wall runs on in line instead of turning a corner."""
    for i, (w, d) in enumerate(zip(walls, doors)):
        w.plinth(y1, out, -out * 0.6, w.L + out * 0.6, openings=openings([], d), quoins=quoins[i] if quoins else (True, True))


def gable_timbers(b, w, roof, end, y0, win=None, infill="lime", posts=True, tone=None):
    """The triangle (or half-hipped trapezoid) above a gable end wall."""
    top = roof.top_of_gable(end)
    holes = openings([win] if win else [], [])
    w.panel(y0, top, infill, holes, roof.gable_clips(end=end), tone=tone, step=1.2)
    if win:
        fittings(b, w, [win], [])
    D, t = w.L, roof.tan
    if posts:
        us = [D * 0.27, D * 0.73] if win else [D * 0.33, D * 0.5, D * 0.67]
        for u in us:
            h = min(top, roof.H + t * min(u, D - u)) - 0.04
            w.post(u, y0, h, 0.13, d=0.046, major=False)
        yr = y0 + (top - y0) * 0.82
        in_from = max(0.0, (yr - roof.H) / t) + 0.05
        w.rail(yr, in_from, D - in_from, 0.12, d=0.04)
    # barge timbers under the roof edge
    in_top = max(0.0, (top - roof.H) / t)
    for u0, u1 in ((0.05, in_top), (D - 0.05, D - in_top)):
        w.brace((u0, roof.H + 0.02), (u1, top - 0.06), 0.14, major=True)


def firewood(b, x0, x1, z0, z1, height, r=0.095, y0=0.02):
    """Split billets stacked with their ends towards +z and -z."""
    if b.lod:
        if b.lod == 1 or height > 0.6:
            b.box((x0, y0, z0), (x1, y0 + height - 0.05, z1), "beam", skip=("-y",), tone=0.45, grime=0.75)
        return
    y, row = y0 + r, 0
    while y < y0 + height:
        x = x0 + r + (row % 2) * r
        while x < x1 - r * 0.6:
            rr = r * b.rng.uniform(0.75, 1.1)
            zj = b.rng.uniform(-0.05, 0.05)
            p0, p1 = (x, y + b.rng.uniform(-0.01, 0.01), z0 + zj), (x, y, z1 + zj)
            side = (b.rng.uniform(-1, 1), 1, 0)
            if b.hewn and b.rng.random() < 0.6:  # cleft: a few flat faces from the axe, the rest still in bark
                billet(b, p0, p1, rr * 1.12, side, 0.8 if row < 2 else 1.0)
            else:
                b.cyl(p0, p1, rr, rr * 0.95, 9 if b.hewn else 5, "beam", side=side, cap_mat="plank",
                      grime=0.8 if row < 2 else 1.0)
            x += r * 2.0
        y += r * 1.7
        row += 1


def billet(b, p0, p1, r, side, grime):
    """A split quarter or third of a log, end grain showing."""
    p0, p1 = V(p0), V(p1)
    axis = (p1 - p0).normalized()
    a = V(side) - axis * axis.dot(V(side))
    a.normalize()
    c = axis.cross(a)
    spread = b.rng.uniform(1.7, 2.5)  # radians of bark
    sec = [(-r * 0.45, 0.0)] + [(math.cos(q) * r - r * 0.45, math.sin(q) * r)
                                for q in (-spread / 2 + spread * i / 4 for i in range(5))]
    lo = [p0 + a * x + c * y for x, y in sec]
    hi = [p1 + a * x + c * y for x, y in sec]
    tone = b.tone(0.2, 0.45)
    mid = sum(lo, V((0, 0, 0))) / len(lo) + (p1 - p0) / 2
    for i in range(len(sec)):
        k = (i + 1) % len(sec)
        q = [lo[i], lo[k], hi[k], hi[i]]
        if (q[1] - q[0]).cross(q[2] - q[0]).dot(sum(q, V((0, 0, 0))) / 4 - mid) < 0:
            q.reverse()
        split = i == 0 or k == 0  # the cleft faces are pale
        b.face(q, "plank" if split else "beam", tone=tone + (0.18 if split else -0.05), grime=grime, vaxis=axis)
    for ring_, way in ((lo, -axis), (hi, axis)):
        q = list(ring_)
        if (q[1] - q[0]).cross(q[2] - q[0]).dot(way) < 0:
            q.reverse()
        b.face(q, "plank", tone=tone + 0.1, grime=grime * 0.9, vaxis=a)


def wheel(b, c, r):
    """A spare cart wheel leaning on a wall that runs along z: ash felloes, an iron tyre, oak spokes and nave."""
    c = V(c)
    u = V((0.16, 1.0, 0.0)).normalized()  # up the leaning wheel
    w = V((0, 0, 1))
    ax = V((u.y, -u.x, 0))  # along the axle
    n = 30

    def pt(q, rr, d):
        return c + u * math.cos(q) * rr + w * math.sin(q) * rr + ax * d

    def turned_ring(profile, mat, tone, sides=n, grime=1.0):
        for i in range(sides):
            q0, q1 = math.tau * i / sides, math.tau * (i + 1) / sides
            for (r0, d0), (r1, d1) in zip(profile, profile[1:] + profile[:1]):
                pts = [pt(q0, r0, d0), pt(q0, r1, d1), pt(q1, r1, d1), pt(q1, r0, d0)]
                # outward from the middle of the section
                mr = sum(p[0] for p in profile) / len(profile)
                md = sum(p[1] for p in profile) / len(profile)
                q = (q0 + q1) / 2
                way = pt(q, (r0 + r1) / 2, (d0 + d1) / 2) - pt(q, mr, md)
                if (pts[1] - pts[0]).cross(pts[2] - pts[0]).dot(way) < 0:
                    pts.reverse()
                b.face(pts, mat, tone=tone, grime=grime, vaxis=pts[0] - pts[3] if (pts[0] - pts[3]).length > 0.02 else pts[1] - pts[0])

    r1 = r + 0.028
    turned_ring([(r - 0.04, -0.022), (r - 0.028, -0.034), (r1, -0.034), (r1, 0.034), (r - 0.028, 0.034), (r - 0.04, 0.022)],
                "beam", 0.55)
    turned_ring([(r1 + 0.002, -0.031), (r1 + 0.016, -0.027), (r1 + 0.016, 0.027), (r1 + 0.002, 0.031)], "iron", 0.5)
    for i in range(12):
        q = math.tau * (i + 0.5) / 12
        b.cyl(pt(q, 0.07, 0.01), pt(q, r - 0.02, 0.0), 0.024, 0.018, sides=8, mat="plank", caps=(False, False), tone=0.3)
    nave = [(-0.13, 0.062), (-0.11, 0.086), (-0.05, 0.102), (0.05, 0.102), (0.11, 0.088), (0.145, 0.064)]
    for (d0, a), (d1, e) in zip(nave, nave[1:]):
        b.cyl(c + ax * d0, c + ax * d1, a, e, sides=20, mat="beam", caps=(d0 == nave[0][0], d1 == nave[-1][0]), tone=0.42,
              side=u, cap_mat="plank")
    for d, a in ((-0.095, 0.096), (0.095, 0.098)):
        b.cyl(c + ax * (d - 0.014), c + ax * (d + 0.014), a, a, sides=20, mat="iron", caps=(False, False), side=u, tone=0.45)
    b.cyl(c + ax * 0.147, c + ax * 0.175, 0.04, 0.036, sides=12, mat="beam", cap_mat="plank", tone=0.2)


def heap(b, cx, cz, rx, rz, h, y0=-0.05, mat="straw", square=2.6, grime=1.0, n=10, tone=0.5, wisps=None):
    """A mound of hay: a superellipse dome with lumps."""
    n = {0: n, 1: 5, 2: 3}[b.lod]
    rows = max(2, n // 2)
    rough = 1.0
    ring_pts = []
    for i in range(rows + 1):
        a = math.pi / 2 * i / rows
        c, s = math.cos(a) ** (2 / square), math.sin(a) ** (2 / square)
        line = []
        for j in range(n * 2):
            q = math.pi * j / n
            x, z = math.cos(q), math.sin(q)
            x = math.copysign(abs(x) ** (2 / square), x)
            z = math.copysign(abs(z) ** (2 / square), z)
            p = V((cx + x * rx * c, y0 + h * s, cz + z * rz * c))
            if 0 < i < rows:
                k = (noise.noise(p * 2.3) * 0.4 + noise.noise(p * 5.5) * 0.3) * rough
                # forkfuls settle in layers
                k += 0.07 * (abs(math.sin(p.y * 6.5 + noise.noise(p * 0.9) * 2.0)) - 0.6) if h > 0.6 else 0.0
                p += V((x * rx, 0.3, z * rz)).normalized() * k * min(1.0, h)
            elif i == 0 and b.lod == 0:
                p += V((x, 0, z)) * b.rng.uniform(-0.05, 0.14) * min(1.0, h * 1.5)
            elif i == rows:
                p = V((cx, y0 + h, cz))
            line.append(p)
        ring_pts.append(line)
    g = b.group()
    for i in range(rows):
        for j in range(n * 2):
            k = (j + 1) % (n * 2)
            q = [ring_pts[i][j], ring_pts[i + 1][j], ring_pts[i + 1][k], ring_pts[i][k]]
            if i == rows - 1:
                q = [q[0], q[1], q[3]]
            uv = [(math.atan2(p.z - cz, p.x - cx) * (rx + rz) / 2 / 1.5 if not (j == n and p.x < cx) else
                   math.pi * (rx + rz) / 2 / 1.5, p.y / 1.5) for p in q]
            b.face(q, mat, uv=uv, group=g, grime=[grime * (0.6 if p.y < 0.25 else 1.0) for p in q], tone=tone)
    if b.lod == 0 and h > 0.3:
        # loose wisps breaking the outline
        middle = V((cx, y0 + h * 0.35, cz))
        for _ in range(int(wisps if wisps is not None else 10 + rx * rz * 8)):
            i = b.rng.randrange(0, rows - 1)
            j = b.rng.randrange(n * 2)
            p = ring_pts[i][j].lerp(ring_pts[i + 1][j], b.rng.random())
            p = p.lerp(ring_pts[i][(j + 1) % (n * 2)], b.rng.random() * 0.5)
            out = (p - middle).normalized()
            root = p - out * 0.07
            tip = p + out * b.rng.uniform(0.08, 0.24) + V((b.rng.uniform(-0.1, 0.1), b.rng.uniform(-0.2, 0.08), b.rng.uniform(-0.1, 0.1)))
            spike(b, root, tip, out.cross(UP), b.rng.uniform(0.03, 0.065), mat, tone=tone + b.rng.uniform(0.0, 0.25), grime=grime)


def thick_wall(b, x0, z0, x1, z1, y0, y1, mat="boards", t=0.08, holes=(), dark=0.85, tone=None, clips=()):
    """A board wall seen from both sides (open buildings). Outside is on the right hand from (x0,z0)."""
    w = b.wall((x0, z0), (x1, z1))
    w.panel(y0, y1, mat, holes, clips, tone=tone)
    if True:
        L = w.L
        inner = b.wall((x1 - w.n.x * t, z1 - w.n.z * t), (x0 - w.n.x * t, z0 - w.n.z * t))
        inner.panel(y0, y1, mat, [Opening(L - h.u1, L - h.u0, h.y0, h.y1) for h in holes], tone=tone, grime=dark)
    return w


def battens(b, w, y0, y1, every=0.62, n=0.0, skip=()):
    if b.lod:
        return
    u = every * 0.7
    while u < w.L - 0.2:
        if not any(a - 0.08 < u < c + 0.08 for a, c in skip):
            w.post(u + b.rng.uniform(-0.05, 0.05), y0, y1 - b.rng.uniform(0.0, 0.05), 0.07, d=0.022, n=n,
                   mat="boards", major=False, segs=1, chamfer=0.006, ends=(False, False))
        u += every


# ------------------------------------------------------------------ cottage A: lime and timber, half hip, lean-to


def cottage_a(b):
    x0, x1, z0, z1, H = -4.45, 2.85, -2.8, 2.8, 2.45
    front, right, back, left = rect(b, x0, x1, z0, z1)
    lime = 0.55
    b.pegs, b.worn, b.tuft = True, True, 0.12
    fdoor = [Door(3.05, 1.0)]
    footing(b, (front, right, back, left), 0.46, (fdoor, (), (), ()))
    y0 = 0.42
    L = front.L
    frame(b, front, y0, H, posts=(0.035, 2.35, 3.75, 5.45, L - 0.035), tone=lime,
          wins=[Win(1.2, 1.0), Win(4.6, 1.0, 0.62, 0.62), Win(6.35, 1.0)], doors=fdoor,
          braces=[((0.15, y0 + 0.15), (0.75, H - 0.17)), ((L - 0.15, y0 + 0.15), (L - 0.75, H - 0.17))], mid=1.0)
    L = back.L
    # the back is close studded with saltire braces and one little window
    frame(b, back, y0, H, posts=(0.035, 1.25, 2.45, 3.65, 4.85, 6.05, L - 0.035), tone=lime - 0.12,
          wins=[Win(3.05, 1.15, 0.45, 0.45, None)],
          braces=[((0.15, y0 + 0.15), (1.15, H - 0.17)), ((1.15, y0 + 0.15), (0.15, H - 0.17)),
                  ((4.95, y0 + 0.15), (5.95, H - 0.17)), ((5.95, y0 + 0.15), (4.95, H - 0.17))])
    frame(b, left, y0, H, posts=(0.035, 1.6, 2.8, 4.0, left.L - 0.035), tone=lime, wins=[Win(2.2, 1.0, 0.6, 0.6, "one")],
          wattle=(1.74, 2.55, 0.58, 0.93), braces=[((0.15, H - 0.17), (1.45, y0 + 0.15)), ((left.L - 0.15, H - 0.17), (left.L - 1.45, y0 + 0.15))], mid=1.0)
    frame(b, right, y0, H, posts=(0.035, 1.9, 3.7, right.L - 0.035), tone=lime - 0.06, mid=1.35)
    with b.at((x0 + x1) / 2, 0, 0):
        W = x1 - x0
        roof = gable_roof(b, W, z1 - z0, H, pitch=49, mat="thatch", hip=(0.56, 0.56), moss=0.45)
    gable_timbers(b, right, roof, 1, H, None)
    gable_timbers(b, left, roof, -1, H, Win(left.L / 2, H + 0.45, 0.5, 0.5, "open"))
    chimney(b, -1.6, -0.45, H + 2.2, H + 4.05)
    # lean-to with the woodpile
    xa, xb = x1, 4.5
    for z in (-2.0, 0.1, 2.2):
        b.beam((xb - 0.1, -0.6, z), (xb - 0.1, 1.98, z), 0.14, 0.14, out=(1, 0, 0), back=True, major=True)
        b.beam((xa, 1.75, z + 0.08), (xb - 0.12, 1.62, z + 0.08), 0.07, 0.07, out=(0, 0, 1), back=True) if z < 0 else None
    b.beam((xb - 0.1, 2.02, -2.3), (xb - 0.1, 2.02, 2.5), 0.14, 0.11, out=(0, 1, 0), back=True, major=True)
    slope(b, [((4.78, 1.98, 2.62), (4.78, 1.98, -2.45)), ((3.8, 2.3, 2.62), (3.8, 2.3, -2.45)),
              ((2.9, 2.6, 2.62), (2.9, 2.6, -2.45))], "shingle", 0.08, 0.035, 0.035, under=-1,
          verges=(True, True), moss=0.4, top_edge=True)
    firewood(b, 3.0, 4.3, -1.75, -0.9, 1.45)
    firewood(b, 3.0, 4.1, -0.75, 0.05, 0.75)
    if b.lod == 0:
        b.cyl((3.75, -0.1, 1.45), (3.75, 0.45, 1.45), 0.24, 0.22, 22, "beam", cap_mat="plank")  # chopping block
        b.beam((3.72, 0.46, 1.45), (3.5, 0.98, 1.6), 0.045, 0.035, out=(0, 0, 1), mat="plank", back=True)
        b.box((3.66, 0.42, 1.38), (3.82, 0.52, 1.5), "iron", tone=0.6)
    barrel(b, x0 + 0.35, z1 + 0.42)
    bench(b, -0.05, z1 + 0.34, 1.35)
    b.col_box(x0 - 0.08, x1 + 0.08, -0.6, H + 0.6, z0 - 0.08, z1 + 0.08)
    b.col_prism(x0, x1, H + 0.6, H + 3.3, z0, z1)
    b.col_box(2.93, 4.35, -0.6, 1.45, -1.8, 0.1)


# ------------------------------------------------------------------ cottage B: log house


def casing(b, w, u0, u1, y0, y1, n0, n1):
    """The outer sides of a frame that stands proud of the wall behind it."""
    p = w.pt
    for q in ([p(u0, y0, n0), p(u0, y0, n1), p(u0, y1, n1), p(u0, y1, n0)], [p(u1, y0, n1), p(u1, y0, n0), p(u1, y1, n0), p(u1, y1, n1)],
              [p(u0, y1, n1), p(u1, y1, n1), p(u1, y1, n0), p(u0, y1, n0)], [p(u0, y0, n0), p(u1, y0, n0), p(u1, y0, n1), p(u0, y0, n1)]):
        b.face(q, "beam", grime=0.6)


def log_end(b, c, way, r):
    """The sawn end of a log: bark knocked back at the rim, weathered end grain, checks running in from it."""
    c, way = V(c), V(way).normalized()
    a = UP
    s = way.cross(a)
    n = 20
    at = lambda q, rr, d: c + (s * math.cos(q) + a * math.sin(q)) * rr + way * d
    tone = b.tone(0.1, 0.3)
    face = []
    for i in range(n):
        q0, q1 = math.tau * i / n, math.tau * (i + 1) / n
        quad = [at(q0, r, 0.0), at(q1, r, 0.0), at(q1, r * 0.86, 0.018), at(q0, r * 0.86, 0.018)]
        if (quad[1] - quad[0]).cross(quad[2] - quad[0]).dot(way) < 0:
            quad.reverse()
        b.face(quad, "beam", tone=tone + 0.1, grime=0.85)
        face.append(at(q0, r * 0.86, 0.018))
    if (face[1] - face[0]).cross(face[2] - face[0]).dot(way) < 0:
        face.reverse()
    b.face(face, "plank", tone=tone, grime=0.75, vaxis=UP)
    for k in range(b.rng.randrange(2, 4)):
        q = b.rng.uniform(0, math.tau)
        wide = b.rng.uniform(0.006, 0.012)
        side = a * math.cos(q) - s * math.sin(q)
        tri = [at(q, r * 0.84, 0.0215) + side * wide, at(q, r * b.rng.uniform(0.0, 0.3), 0.0215), at(q, r * 0.84, 0.0215) - side * wide]
        if (tri[1] - tri[0]).cross(tri[2] - tri[0]).dot(way) < 0:
            tri.reverse()
        b.face(tri, "beam", tone=0.1, grime=0.22)


def board(b, p0, p1, w, t, out, mat="plank", tone=None, ends=(True, True)):
    """A sawn or riven board on its own: eased edges, closed all round."""
    b.beam(p0, p1, w, t, out=out, mat=mat, chamfer=0.008, back=True, ends=ends,
           tone=b.tone(0.18, 0.42) if tone is None else tone)


def log_wall(b, w, ys, holes, r=0.135, over=0.24, tone=0.45, under_roof=99.0):
    for k, y in enumerate(ys):
        cuts = [(h.u0 - 0.04, h.u1 + 0.04) for h in holes if h.y0 - r * 0.7 < y < h.y1 + r * 0.7]
        ov = over + b.rng.uniform(-0.05, 0.07)
        if y > under_roof:
            ov = 0.03  # or the log end would come up through the eaves
        for a, c in cut(-ov, w.L + ov, cuts):
            rr = r * b.rng.uniform(0.9, 1.1)
            rise, taper = b.rng.uniform(-0.012, 0.012), b.rng.uniform(0.92, 1.06)
            if b.hewn:
                if a < 0:
                    log_end(b, w.pt(a, y), -w.d, rr)
                if c > w.L:
                    log_end(b, w.pt(c, y + rise), w.d, rr * taper)
            b.cyl(w.pt(a, y), w.pt(c, y + rise), rr, rr * taper, 20, "beam",
                  caps=(not (b.hewn and a < 0), not (b.hewn and c > w.L)), segs=max(1, int((c - a) / (0.9 if b.hewn else 2.2))), wobble=0.014, side=w.n,
                  arc=(-112, 112), tone=(t := tone + b.rng.uniform(-0.15, 0.22)), cap_mat="plank",
                  grime=1.0 if k else 0.8)
            # where a log runs on past the corner it is seen from behind as well
            for s0, s1 in ((a, min(c, 0.34)), (max(a, w.L - 0.34), c)):
                if s1 - s0 > 0.05 and (s0 < 0 or s1 > w.L):
                    b.cyl(w.pt(s0, y), w.pt(s1, y), rr * 0.98, rr * 0.98, 20, "beam",
                          caps=(False, False) if b.hewn else (s0 < 0, s1 > w.L), side=w.n,
                          arc=(108, 252), tone=t)


def cottage_b(b):
    b.pegs, b.worn = True, True
    x0, x1, z0, z1, H = -3.7, 3.7, -2.75, 1.9, 2.44
    walls = rect(b, x0, x1, z0, z1)
    front, right, back, left = walls
    wins = [[Win(1.25, 1.05, 0.62, 0.55), Win(5.9, 1.05, 0.62, 0.55)], [Win(2.3, 1.1, 0.55, 0.5, "one")],
            [Win(5.3, 1.2, 0.45, 0.4, None)], []]
    doors = [[Door(3.65, 0.95, 1.85, 0.2)], [], [], []]
    footing(b, walls, 0.3, doors, 0.14)
    y0 = 0.36
    for i, w in enumerate(walls):
        holes = openings(wins[i], doors[i])
        inset = (0.045, 0.1, 0.0)[b.lod]  # just behind the logs, mitred at the corners
        w.panel(0.28, H, "daub", holes, n=inset, u0=-inset, u1=w.L + inset, tone=0.38, eaves=H)
        if b.lod == 0:
            ys = [y0 + 0.242 * k + (0.121 if i % 2 else 0) for k in range(9)]
            log_wall(b, w, [y for y in ys if y < H - 0.02], holes, under_roof=H - 0.45 if i % 2 else 99.0)
        elif b.lod == 1:
            for k in range(8):
                y = y0 + 0.265 * k + (0.1 if i % 2 else 0)
                cuts = [(h.u0, h.u1) for h in holes if h.y0 - 0.1 < y < h.y1 + 0.1]
                for a, c in cut(-0.12, w.L + 0.12, cuts):
                    w.poly([(a, y - 0.133), (c, y - 0.133), (c, y + 0.133), (a, y + 0.133)], "beam", 0.12, tone=0.45, vaxis=w.d)
        else:
            w.poly([(-0.02, 0.3), (w.L + 0.02, 0.3), (w.L + 0.02, H), (-0.02, H)], "beam", 0.02, tone=0.6, vaxis=w.d)
        for o in wins[i]:
            w.window(o["u"], o["sill"], o["w"], o["h"], lit=lit_next(b), shutters=o["shutters"], n=(0.125, 0.105, 0.02)[b.lod])
        if b.lod == 0:
            for o in wins[i] + doors[i]:
                sill = o.get("sill", o.get("y0"))
                casing(b, w, o["u"] - o["w"] / 2 - 0.085, o["u"] + o["w"] / 2 + 0.085,
                       sill - (0.085 if "sill" in o else 0.0), sill + o["h"] + 0.11, 0.04, 0.125 if "sill" in o else 0.11)
        for o in doors[i]:
            w.door(o["u"], o["w"], o["h"], o["y0"], n=(0.11, 0.105, 0.02)[b.lod])
    with b.at(0, 0, (z0 + z1) / 2):
        roof = gable_roof(b, x1 - x0, z1 - z0, H, pitch=46, mat="shingle", over=0.5, verge=0.45, moss=0.6, sag=0.07)
    for w, end in ((right, 1), (left, -1)):
        hole = [Opening(w.L / 2 - 0.22, w.L / 2 + 0.22, H + 0.55, H + 0.95)] if end > 0 else []
        w.panel(H - 0.02, roof.top_of_gable(end), "boards", hole, roof.gable_clips(end=end), n=0.03, step=0.8)
        battens_top = [(w.L * f, H + roof.tan * min(w.L * f, w.L * (1 - f)) - 0.06) for f in
                       (0.14, 0.27, 0.39, 0.61, 0.73, 0.86)]
        for u, t in battens_top:
            w.post(u, H, t, 0.07, d=0.025, n=0.03, mat="boards", major=False, segs=1)
        w.rail(H - 0.03, -0.03, w.L + 0.03, 0.2, d=0.15, major=True, back=True)
        for u0, u1 in ((0.0, w.L / 2), (w.L, w.L / 2)):
            w.brace((u0, H + 0.02), (u1, roof.top_of_gable(end) - 0.08), 0.13, n=0.035, major=True)
        if hole:
            w.window(w.L / 2, H + 0.55, 0.44, 0.4, lit=False, shutters=None, n=0.035)
    chimney(b, -2.1, -0.9, H + 1.2, H + 3.1, 0.55, 0.5)
    # porch: a little gable on two posts, running back into the main roof
    dx = x0 + 3.65
    pw, za, zb = 2.1, z1 + 0.1, z1 + 1.15
    for s in (-1, 1):
        b.beam((dx + s * 0.92, -0.6, zb - 0.06), (dx + s * 0.92, 2.17, zb - 0.06), 0.15, 0.15, out=(0, 0, 1),
               back=True, major=True, segs=2, wobble=0.012)
        b.beam((dx + s * 0.92, 2.2, z1), (dx + s * 0.92, 2.2, zb + 0.14), 0.13, 0.12, out=(0, -1, 0), back=True)
        b.beam((dx + s * 0.92, 1.72, zb - 0.06), (dx + s * 0.5, 2.14, zb - 0.06), 0.09, 0.09, out=(0, 0, 1), back=True)
    b.beam((dx - 1.0, 2.23, zb - 0.06), (dx + 1.0, 2.23, zb - 0.06), 0.13, 0.12, out=(0, 0, 1), back=True, major=True)
    with b.at(dx, 0, z1 + 0.35, 90):
        gable_roof(b, 2.0, pw, 2.22, pitch=40, mat="shingle", over=0.2, verge=0.14, thick=0.07, sag=0.015,
                   moss=0.5, ends=(True, False), rafters=False, under=-1)
    if b.lod < 2:
        tri = [(dx - 0.95, 2.3, zb - 0.05), (dx + 0.95, 2.3, zb - 0.05), (dx, 3.08, zb - 0.05)]
        b.face(tri, "boards", tone=0.4)
        b.face(tri[::-1], "boards", tone=0.4, grime=0.5)
    if b.hewn and b.lod == 0:
        x = dx - 1.02
        while x < dx + 1.0:
            wd = min(b.rng.uniform(0.17, 0.27), dx + 1.02 - x)
            board(b, (x + wd / 2, 0.02 + b.rng.uniform(-0.008, 0.008), z1 + 0.2),
                  (x + wd / 2, 0.02, zb + 0.08 + b.rng.uniform(-0.025, 0.02)), wd - 0.008, 0.07, UP, tone=b.tone(0.12, 0.3))
            x += wd
        board(b, (dx - 1.04, -0.14, zb + 0.02), (dx + 1.04, -0.14, zb + 0.02), 0.2, 0.05, (0, 0, 1), "beam")
    else:
        b.box((dx - 1.02, -0.6, z1 + 0.3), (dx + 1.02, 0.09, zb + 0.08), "plank", skip=("-y",), tone=0.3, grime=0.8)
    for s in (-1, 1):
        u = 3.65 + s * 0.92
        for y in (2.23, 1.74, 0.3):
            front.peg(u, y, zb + 0.09 - z1, 0.028)
    bench(b, x0 + 1.3, z1 + 0.5, 1.5)
    barrel(b, x1 - 0.5, z1 + 0.55)
    if b.lod == 0:
        # a ladder laid along the back wall
        for y in (1.55, 1.9):
            b.cyl((-2.9, y, z0 - 0.21), (0.9, y + 0.03, z0 - 0.21), 0.035, sides=5, mat="plank")
        for i in range(10):
            b.cyl((-2.6 + i * 0.37, 1.53, z0 - 0.21), (-2.6 + i * 0.37, 1.94, z0 - 0.21), 0.022, sides=4, mat="plank",
                  caps=(False, False))
    b.col_box(x0 - 0.16, x1 + 0.16, -0.6, H + 0.4, z0 - 0.16, z1 + 0.16)
    b.col_prism(x0, x1, H + 0.4, H + 2.5, z0, z1)
    for s in (-1, 1):
        b.col_box(dx + s * 0.92 - 0.08, dx + s * 0.92 + 0.08, -0.6, 2.2, zb - 0.14, zb + 0.02)


# ------------------------------------------------------------------ cottage C: longhouse with byre


def cottage_c(b):
    b.pegs, b.worn, b.tuft = True, True, 0.15
    b.coarse = 1.12  # a longhouse: the same work over more wall
    x0, xm, x1, z0, z1, H = -5.6, 0.45, 5.6, -3.0, 3.0, 2.42
    walls = rect(b, x0, x1, z0, z1)
    front, right, back, left = walls
    dfront, bfront = b.wall((x0, z1), (xm, z1)), b.wall((xm, z1), (x1, z1))
    bback, dback = b.wall((x1, z0), (xm, z0)), b.wall((xm, z0), (x0, z0))
    fd = [Door(3.6, 1.0, 1.88)]
    footing(b, (dfront, left, dback), 0.42, (fd, (), ()), quoins=((True, False), (True, True), (False, True)))
    footing(b, (bfront, right, bback), 0.26, ((dict(u=2.3, w=1.35, h=1.9, y0=0.1),), (), ()),
            quoins=((False, True), (True, True), (True, False)))
    y0 = 0.38
    frame(b, dfront, y0, H, "daub", posts=(0.035, 1.95, 2.9, 4.3, dfront.L - 0.08), wins=[Win(1.05, 0.98), Win(5.2, 0.98)],
          doors=fd, braces=[((0.12, H - 0.17), (0.6, y0 + 0.15)), ((2.8, y0 + 0.15), (2.05, H - 0.17))], mid=0.93)
    frame(b, left, y0, H, "daub", posts=(0.035, 1.5, 3.0, 4.5, left.L - 0.035), wins=[Win(2.25, 1.0, 0.6, 0.6)],
          wattle=(1.66, 2.62, 0.56, 0.95), braces=[((0.15, y0 + 0.15), (1.35, H - 0.17)), ((5.85, y0 + 0.15), (4.65, H - 0.17))])
    frame(b, dback, y0, H, "daub", posts=(0.035, 1.5, 3.0, 4.5, dback.L - 0.035), wins=[Win(3.75, 1.05, 0.55, 0.5, "one")],
          braces=[((1.6, y0 + 0.15), (2.9, H - 0.17))], mid=1.45, tone=0.4)
    # byre: boards on a frame
    split = Opening(2.3 - 0.68, 2.3 + 0.68, 0.1, 2.0)
    slot = Opening(4.05, 4.65, 1.45, 1.8)
    bfront.panel(0.22, H, "boards", [split, slot], eaves=H)
    for w in (right, bback):
        hole = [Opening(2.0, 2.55, 1.5, 1.82)]
        w.panel(0.22, H, "boards", hole, eaves=H, tone=0.45)
        if b.lod < 2:
            w.poly([(2.0, 1.5), (2.55, 1.5), (2.55, 1.82), (2.0, 1.82)], "boards", -0.09, grime=0.25)
            w.reveal(hole[0], 0.09)
    for w, us in ((bfront, (0.06, 1.5, 3.1, bfront.L - 0.035)), (right, (0.035, 1.55, 3.0, 4.5, right.L - 0.035)),
                  (bback, (0.035, 1.7, 3.4, bback.L - 0.035))):
        for u in us:
            w.post(u, 0.2, H, 0.18)
        w.rail(H - 0.085, -0.03, w.L + 0.03, 0.17, d=0.043, major=True)
        w.rail(1.3, us[0], us[-1], 0.11, d=0.02) if w is not bfront else None
        battens(b, w, 0.25, H - 0.17, skip=[(1.5, 3.1)] if w is bfront else [(1.9, 2.65)])
    bfront.brace((3.2, 0.35), (bfront.L - 0.12, H - 0.2), major=True)
    if b.lod < 2:
        bfront.poly([(4.05, 1.45), (4.65, 1.45), (4.65, 1.8), (4.05, 1.8)], "boards", -0.1, grime=0.22)
        bfront.reveal(slot, 0.1)
    # the split door
    if b.lod == 2:
        bfront.poly([(split.u0, 0.1), (split.u1, 0.1), (split.u1, 2.0), (split.u0, 2.0)], "boards", 0.015, tone=0.25)
    else:
        bfront.reveal(split, 0.12)
        bfront.poly([(split.u0, 0.1), (split.u1, 0.1), (split.u1, 2.0), (split.u0, 2.0)], "boards", -0.12, grime=0.22)
        bfront.leaf(split.u0 + 0.01, split.u1 - 0.01, 0.11, 1.12, -0.06, tone=0.55, strap=-1)
        bfront.leaf(split.u0 + 0.01, split.u1 - 0.01, 1.17, 1.98, -0.055, 0.0, 0.14, tone=0.45, strap=-1)
        if b.lod == 0 and not b.hewn:  # (the leaves bring their own straps)
            for y in (0.32, 0.92, 1.36, 1.8):
                b.beam(bfront.pt(split.u0, y, -0.02), bfront.pt(split.u0 + 0.85, y, -0.02), 0.05, 0.015,
                       out=bfront.n, mat="iron", chamfer=0.004)
        for u in (split.u0 - 0.08, split.u1 + 0.08):
            bfront.post(u, -0.05, 2.04, 0.15, d=0.062)
        bfront.rail(2.11, split.u0 - 0.2, split.u1 + 0.2, 0.16, d=0.07)
    with b.at(0, 0, 0):
        roof = gable_roof(b, x1 - x0, z1 - z0, H, pitch=48, mat="thatch", hip=(0.62, None), sag=0.22, moss=0.6,
                          over=0.55)
    gable_timbers(b, left, roof, -1, H, Win(left.L / 2, H + 0.5, 0.5, 0.48, "open"), infill="daub")
    w = right
    hole = [Opening(w.L / 2 - 0.45, w.L / 2 + 0.45, H + 0.35, H + 1.35)]
    w.panel(H, roof.top_of_gable(1), "boards", hole, roof.gable_clips(end=1), step=0.9, tone=0.42)
    if b.lod < 2:
        w.poly([(hole[0].u0, H + 0.35), (hole[0].u1, H + 0.35), (hole[0].u1, H + 1.35), (hole[0].u0, H + 1.35)],
               "straw", -0.16, grime=0.45)
        w.reveal(hole[0], 0.16)
        w.leaf(hole[0].u1 + 0.02, hole[0].u1 + 0.6, H + 0.35, H + 1.33, 0.05)
    for u in (w.L * 0.22, w.L * 0.34, w.L * 0.66, w.L * 0.78):
        w.post(u, H, H + roof.tan * min(u, w.L - u) - 0.08, 0.09, d=0.028, mat="boards", major=False)
    w.rail(H + 1.45, 1.4, w.L - 1.4, 0.14, d=0.05)
    for u0, u1 in ((0.0, w.L / 2), (w.L, w.L / 2)):
        w.brace((u0, H + 0.02), (u1, roof.top_of_gable(1) - 0.08), 0.15, major=True)
    chimney(b, -2.4, -0.3, H + 2.4, H + 4.15, 0.66, 0.6)
    if b.lod < 2:
        heap(b, 4.55, z1 + 0.62, 0.7, 0.5, 0.5, n=7)
        # feeding trough and a pitchfork
        if b.hewn and b.lod == 0:
            for y in (0.29, 0.43):
                for z, n in ((z1 + 0.14, (0, 0, -1)), (z1 + 0.53, (0, 0, 1))):
                    board(b, (0.75, y, z), (1.65, y, z), 0.135, 0.032, n)
                for x, n in ((0.78, (-1, 0, 0)), (1.62, (1, 0, 0))):
                    board(b, (x, y, z1 + 0.14), (x, y, z1 + 0.53), 0.135, 0.032, n)
            board(b, (0.76, 0.19, z1 + 0.335), (1.64, 0.19, z1 + 0.335), 0.4, 0.03, UP)
        else:
            b.box((0.75, 0.22, z1 + 0.12), (1.65, 0.5, z1 + 0.55), "boards", skip=("+y",), tone=0.4)
        b.box((0.82, -0.1, z1 + 0.18), (0.92, 0.22, z1 + 0.5), "beam")
        b.box((1.48, -0.1, z1 + 0.18), (1.58, 0.22, z1 + 0.5), "beam")
        b.face([(0.75, 0.4995, z1 + 0.55), (1.65, 0.4995, z1 + 0.55), (1.65, 0.4995, z1 + 0.12), (0.75, 0.4995, z1 + 0.12)],
               "straw", grime=0.6)
    if b.lod == 0:
        b.cyl((3.9, 0.0, z1 + 0.62), (4.02, 1.72, z1 + 0.1), 0.022, sides=5, mat="plank")
        for d in (-0.09, 0.0, 0.09):
            b.cyl((3.9 + d * 0.3, 0.3, z1 + 0.53), (3.89 + d, 0.02, z1 + 0.7), 0.01, sides=3, mat="iron",
                  caps=(False, False))
    barrel(b, x0 + 0.45, z1 + 0.45, 0.33, 0.9)
    bench(b, -3.95 + 2.9, z1 + 0.33, 1.2)
    b.col_box(x0 - 0.08, x1 + 0.08, -0.6, H + 0.6, z0 - 0.08, z1 + 0.08)
    b.col_prism(x0, x1, H + 0.6, H + 3.4, z0, z1)
    b.col_box(0.75, 1.65, -0.6, 0.5, z1 + 0.08, z1 + 0.55)


# ------------------------------------------------------------------ cottage D: two storeys with outside stair


def soffit(w, y, n):
    """Closes the little step where an upper wall stands proud of the one below."""
    w.b.face([w.pt(-n, y, n), w.pt(w.L + n, y, n), w.pt(w.L, y, 0), w.pt(0, y, 0)][::-1], "beam", grime=0.5)


def jetty_joists(b, x0, x1, z_wall, z_out, y, every=0.55, mat="beam"):
    """Floor joist ends carrying an upper floor that stands out over the wall below."""
    k = max(2, round((x1 - x0) / every)) if b.lod == 0 else -1
    for i in range(k + 1 if k > 0 else 0):
        x = x0 + 0.09 + (x1 - x0 - 0.18) * i / k
        b.beam((x, y - 0.075, z_wall - 0.02), (x, y - 0.075, z_out + 0.05), 0.12, 0.14, out=(0, -1, 0), back=True,
               ends=(False, True), mat=mat)
    # soffit between them
    b.face([(x0, y - 0.003, z_out), (x0, y - 0.003, z_wall - 0.02), (x1, y - 0.003, z_wall - 0.02),
            (x1, y - 0.003, z_out)], "boards", grime=0.4)


def stair(b, x0, x1, z_foot, z_head, top, steps=13):
    """Open plank stair rising towards -z, with a landing beyond it."""
    rise = top / steps
    run = (z_foot - z_head) / steps
    if b.lod == 0:
        for i in range(steps):
            y = rise * (i + 1)
            z = z_foot - run * i
            if b.hewn:
                zc = z - run / 2 - 0.015
                board(b, (x0, y - 0.058, zc + b.rng.uniform(-0.01, 0.01)), (x1 + b.rng.uniform(-0.01, 0.02), y - 0.058, zc),
                      run + 0.05, 0.055, UP)
            else:
                b.box((x0, y - 0.06, z - run - 0.04), (x1, y, z + 0.01), "plank", tone=b.tone(0.25, 0.4))
    else:
        for i in range(0, steps, 2 if b.lod == 1 else steps):
            y = rise * (i + 2)
            z = z_foot - run * i
            if b.lod == 1:
                b.box((x0, y - 0.1, z - run * 2), (x1, y, z), "plank", tone=0.4)
        if b.lod == 2:
            lo = -0.35
            b.face([(x0, 0.0, z_foot), (x1, 0.0, z_foot), (x1, top, z_head), (x0, top, z_head)], "beam", tone=0.7)
            b.face([(x0, lo, z_head), (x1, lo, z_head), (x1, 0.0, z_foot), (x0, 0.0, z_foot)], "beam", grime=0.5)
            b.face([(x1, 0.0, z_foot), (x1, lo, z_head), (x1, top, z_head)], "beam")
            b.face([(x0, lo, z_head), (x0, 0.0, z_foot), (x0, top, z_head)], "beam")
            b.face([(x1, lo, z_head), (x0, lo, z_head), (x0, top, z_head), (x1, top, z_head)], "beam", grime=0.6)
    for x in (x0 + 0.03, x1 - 0.03):
        b.beam((x, -0.12, z_foot + 0.1), (x, top - 0.18, z_head), 0.07, 0.22, out=(0, 1, 0.75), back=True, major=False)
    # landing
    zl = z_head - 1.05
    b.box((x0, top - 0.08, zl), (x1, top, z_head), "plank", tone=0.4)
    for z in (zl + 0.08, z_head - 0.05):
        b.beam((x1 - 0.07, -0.6, z), (x1 - 0.07, top - 0.08, z), 0.13, 0.13, out=(1, 0, 0), back=True, major=True)
        b.beam((x1 - 0.06, top, z), (x1 - 0.06, top + 1.0, z), 0.09, 0.09, out=(1, 0, 0), back=True)
    b.beam((x1 - 0.06, top + 1.0, zl), (x1 - 0.06, top + 1.0, z_head), 0.09, 0.08, out=(0, 1, 0), back=True)
    b.beam((x0, top + 1.0, zl + 0.05), (x1 - 0.06, top + 1.0, zl + 0.05), 0.08, 0.08, out=(0, 1, 0), back=True)
    for x in (x0 + 0.06,):
        b.beam((x, top, zl + 0.05), (x, top + 1.0, zl + 0.05), 0.08, 0.08, out=(-1, 0, 0), back=True)
    # hand rail
    b.beam((x1 - 0.05, -0.1, z_foot), (x1 - 0.05, 1.0, z_foot), 0.1, 0.1, out=(1, 0, 0), back=True)
    b.beam((x1 - 0.05, 0.98, z_foot + 0.08), (x1 - 0.05, top + 0.98, z_head), 0.08, 0.07, out=(0, 1, 0.75), back=True)
    if b.lod == 0:
        mid = steps // 2
        zm = z_foot - run * mid
        b.beam((x1 - 0.05, rise * mid - 0.1, zm), (x1 - 0.05, rise * mid + 1.0, zm), 0.08, 0.08, out=(1, 0, 0), back=True)


def cottage_d(b):
    b.pegs, b.worn = True, True
    x0, x1, z0, z1 = -3.5, 2.35, -2.95, 2.55
    G, F, H = 2.35, 2.52, 4.72
    j = 0.36
    walls = rect(b, x0, x1, z0, z1)
    front, right, back, left = walls
    wins = [[Win(4.3, 0.95, 0.65, 0.6)], [], [Win(2.2, 1.15, 0.5, 0.45, None)], [Win(2.9, 1.05, 0.55, 0.5, "closed")]]
    doors = [[Door(1.7, 1.0, 1.9)], [], [], []]
    for i, w in enumerate(walls):
        holes = openings(wins[i], doors[i])
        w.panel(-0.6, F, "rubble", holes, eaves=G, tone=0.52 if i != 2 else 0.42, moss=0.0)
        if i:
            soffit(w, F, 0.045)
        fittings(b, w, wins[i], doors[i])
        w.plinth(0.34, 0.06, -0.04, w.L + 0.04, openings=openings([], doors[i]))
    if b.lod == 0:
        # quoins
        for x, z in ((x0, z1), (x1, z1), (x0, z0), (x1, z0)):
            y = 0.35
            k = 0
            while y < G - 0.3:
                h = b.rng.uniform(0.24, 0.32)
                a, c = (0.46, 0.26) if k % 2 else (0.26, 0.46)
                sx, sz = (1 if x == x0 else -1), (1 if z == z0 else -1)
                quoin(b, x, z, sx, sz, a, c, y, h - 0.02, 0.025, b.tone(0.15, 0.45))
                y += h
                k += 1
    jetty_joists(b, x0 - 0.04, x1 + 0.04, z1, z1 + j, F)
    for w in (right, back, left):
        w.rail((G + F) / 2, -0.06, w.L + 0.06, F - G + 0.03, d=0.075, major=True, back=True)
    ux0, ux1, uz0, uz1 = x0 - 0.04, x1 + 0.04, z0 - 0.04, z1 + j
    up = rect(b, ux0, ux1, uz0, uz1)
    uf, ur, ub, ul = up
    L = uf.L
    frame(b, uf, F, H, posts=(0.035, 1.35, 2.3, 3.6, 4.55, L - 0.035), wins=[Win(1.82, 3.35, 0.62, 0.62), Win(4.07, 3.35, 0.62, 0.62)],
          braces=[((0.12, H - 0.18), (1.25, F + 0.15)), ((L - 0.12, H - 0.18), (L - 1.25, F + 0.15)),
                  ((2.4, F + 0.15), (3.5, H - 0.18))], mid=3.25, tone=0.6)
    L = ub.L
    frame(b, ub, F, H, posts=(0.035, 1.5, 3.0, 4.45, L - 0.035), wins=[Win(3.72, 3.35, 0.55, 0.55, "closed")],
          braces=[((0.15, F + 0.15), (1.4, H - 0.18)), ((1.6, H - 0.18), (2.9, F + 0.15))], mid=3.6, tone=0.45)
    L = ul.L
    frame(b, ul, F, H, posts=(0.035, 1.45, 2.95, 4.4, L - 0.035), wins=[Win(3.68, 3.35, 0.55, 0.55)],
          braces=[((0.15, F + 0.15), (1.35, H - 0.18)), ((1.35, F + 0.15), (0.15, H - 0.18)),
                  ((1.55, F + 0.15), (2.85, H - 0.18))], tone=0.55)
    # right: the door at the head of the stair
    zfoot, zhead, top = 2.75, -0.5, F
    du = uz1 - (-1.05)
    frame(b, ur, F, H, posts=(0.035, du - 0.62, du + 0.62, ur.L - 0.035), wins=[Win(1.2, 3.35, 0.55, 0.55, "one")],
          doors=[Door(du, 0.95, 1.86, F + 0.02, step=False)], braces=[((0.15, H - 0.18), (du - 0.75, F + 0.15))], tone=0.55)
    with b.at((ux0 + ux1) / 2, 0, (uz0 + uz1) / 2):
        roof = gable_roof(b, ux1 - ux0, uz1 - uz0, H, pitch=47, mat="shingle", over=0.48, verge=0.34, moss=0.5, sag=0.06)
    gable_timbers(b, ur, roof, 1, H, None)
    gable_timbers(b, ul, roof, -1, H, Win(ul.L / 2, H + 0.6, 0.55, 0.55, "open"))
    chimney(b, -1.9, -1.1, H + 1.5, H + 3.65)
    stair(b, x1 + 0.1, 3.5, zfoot, zhead, top)
    barrel(b, x0 + 0.5, z1 + 0.42)
    firewood(b, x0 + 3.0, x0 + 4.9, z0 - 0.55, z0 - 0.1, 1.0)
    b.col_box(x0 - 0.06, x1 + 0.06, -0.6, G, z0 - 0.06, z1 + 0.06)
    b.col_box(ux0, ux1, G, H + 0.4, uz0, uz1)
    b.col_prism(ux0, ux1, H + 0.4, H + 2.9, uz0, uz1)
    b.col_ramp(x1 + 0.1, 3.5, zfoot, 0.0, zhead, top)
    b.col_box(x1 + 0.1, 3.5, top - 0.2, top, zhead - 1.05, zhead)


# ------------------------------------------------------------------ farmhouse: L plan, gallery


def farmhouse(b):
    b.coarse = 1.6
    b.lean = True
    b.worn, b.tuft, b.sparse = True, 0.7, True
    G, F = 2.4, 2.56
    HB = 4.45          # roof bearing height of the long wing
    ax0, ax1, az0, az1 = -7.0, 7.0, -4.5, 1.2
    zr = 2.4           # the long roof reaches out over the gallery
    bx0, bx1, bz1 = -6.62, -1.7, 4.5
    pitch = 46
    tan = math.tan(math.radians(pitch))
    D = zr - az0
    zc = (zr + az0) / 2
    Hf = HB + (zr - az1) * tan   # front wall height under that roof
    # ground floor, rubble
    g = [b.wall((bx1, az1), (ax1, az1)), b.wall((ax1, az1), (ax1, az0)), b.wall((ax1, az0), (ax0, az0)),
         b.wall((ax0, az0), (ax0, az1)), b.wall((ax0, az1), (ax0, bz1)), b.wall((ax0, bz1), (bx0, bz1)),
         b.wall((bx0, bz1), (bx1, bz1)), b.wall((bx1, bz1), (bx1, az1))]
    yard, gr, gb, gl, wl, _, wf, wr = g
    specs = {
        0: ([Win(3.6, 0.95, 0.66, 0.62), Win(6.6, 0.95, 0.66, 0.62)], [Door(1.5, 1.05, 1.92), Door(5.1, 1.3, 1.9, 0.12, 1)]),
        1: ([Win(2.8, 1.05, 0.55, 0.5, "one")], []),
        2: ([Win(2.5, 1.1, 0.5, 0.45, None), Win(10.5, 1.1, 0.5, 0.45, "closed")], []),
        3: ([Win(2.6, 1.05, 0.55, 0.5)], []),
        4: ([Win(1.6, 1.0, 0.6, 0.55)], []),
        6: ([Win(1.2, 0.95, 0.66, 0.62), Win(3.75, 0.95, 0.66, 0.62)], []),
        7: ([Win(1.6, 0.95, 0.6, 0.55, "one")], []),
    }
    for i, w in enumerate(g):
        wins, doors = specs.get(i, ([], []))
        w.panel(-0.6, F, "rubble", openings(wins, doors), eaves=G, tone=0.5 if i != 2 else 0.4)
        if w.L < 0.5:
            w.plinth(0.36, 0.07, -0.04, w.L, stones=False)
            continue
        fittings(b, w, wins, doors)
        w.plinth(0.36, 0.07, 0.0 if i == 6 else -0.04, w.L + 0.04, openings=openings([], doors), stones=i not in (1, 2),
                 quoins=(i != 0, i != 7))
        w.rail(G + 0.08, -0.05, w.L + 0.05, 0.17, d=0.07, major=True, back=b.lod < 2)
    # upper floor of the long wing
    up = b.wall((bx1, az1), (ax1, az1))
    L = up.L
    frame(b, up, F, Hf - 0.02, posts=(0.035, 1.0, 2.0, 3.35, 4.45, 5.75, 6.85, 7.75, L - 0.035), tone=0.6,
          wins=[Win(2.68, 3.45, 0.62, 0.64), Win(7.3, 3.45, 0.55, 0.64, None)],
          doors=[Door(5.1, 0.95, 1.9, F + 0.02, step=False)],
          braces=[((0.12, F + 0.15), (0.9, F + 1.9)), ((L - 0.12, F + 0.15), (L - 0.9, F + 1.9))],
          rails=[(F + 2.12, 0.0, L)], mid=3.38)
    east, north, west = (b.wall((ax1, az1), (ax1, az0)), b.wall((ax1, az0), (ax0, az0)), b.wall((ax0, az0), (ax0, az1)))
    L = north.L
    frame(b, north, F, HB, posts=(0.035, 1.5, 3.0, 4.6, 6.2, 7.8, 9.4, 11.0, 12.5, L - 0.035), tone=0.45,
          wins=[Win(2.25, 3.2, 0.55, 0.55), Win(8.6, 3.2, 0.55, 0.55, "closed"), Win(11.75, 3.2, 0.5, 0.5)],
          braces=[((0.15, F + 0.15), (1.4, HB - 0.18)), ((3.1, HB - 0.18), (4.5, F + 0.15)),
                  ((6.3, F + 0.15), (7.7, HB - 0.18)), ((L - 0.15, F + 0.15), (L - 1.4, HB - 0.18))])
    clips_e = [(-tan, 1, HB + (zr - az1) * tan + 0.02), (tan, 1, HB + (az1 - az0) * tan + 0.02)]  # u from z=az1
    clips_w = [(-tan, 1, HB + 0.02), (tan, 1, HB + D * tan + 0.02)]                               # u from z=az0
    top = HB + D / 2 * tan
    for w, clips, uz in ((east, clips_e, lambda z: az1 - z), (west, clips_w, lambda z: z - az0)):
        lw = w.L
        win = Win(uz(zc), 3.25, 0.6, 0.6, "open")
        attic = Win(uz(zc), HB + 1.15, 0.5, 0.5, "open")
        frame(b, w, F, HB, posts=(0.035, lw * 0.3, lw * 0.7, lw - 0.035), wins=[win], plate=False,
              braces=[((0.15, F + 0.15), (lw * 0.27, HB - 0.18)), ((lw - 0.15, F + 0.15), (lw * 0.73, HB - 0.18))],
              mid=3.2, top=None, tone=0.55)
        holes = openings([attic], [])
        w.panel(HB, top, "lime", holes, clips, tone=0.55, step=1.2)
        fittings(b, w, [attic], [])
        w.rail(HB, -0.03, lw + 0.03, 0.17, d=0.052, major=True)
        w.post(uz(az1) - 0.07 if uz(az1) < 1 else uz(az1) - 0.02, HB, Hf - 0.04, 0.16, d=0.048, major=True, segs=1)
        for z in (zc - 1.0, zc + 1.0):
            u = uz(z)
            h = HB + (D / 2 - abs(z - zc)) * tan
            w.post(u, HB, h - 0.05, 0.14, d=0.046, major=False)
        dz = D / 2 - 1.75 / tan
        w.rail(HB + 1.9, uz(zc + dz) if uz(zc + dz) < uz(zc - dz) else uz(zc - dz),
               max(uz(zc + dz), uz(zc - dz)), 0.13, d=0.04)
        # barge timbers
        w.brace((uz(az0), HB), (uz(zc), top - 0.08), 0.15, major=True)
        uf = uz(az1)
        w.brace((uf, HB + (zr - az1) * tan - 0.08), (uz(zc), top - 0.08), 0.15, major=True)
    with b.at(0, 0, zc):
        roof = gable_roof(b, ax1 - ax0, D, HB, pitch=pitch, mat="thatch", sag=0.16, moss=0.55, over=0.45, verge=0.4,
                          wall_at=(az1 - zc, D / 2))
    # the short wing: upper floor, gable to the front, shingles
    HW = 4.45
    wu = [b.wall((bx0, bz1), (bx1, bz1)), b.wall((bx1, bz1), (bx1, az1)), b.wall((ax0, az1), (bx0, bz1))]
    wf2, wr2, _ = wu
    wl2 = b.wall((bx0, az1), (bx0, bz1))
    L = wf2.L
    frame(b, wf2, F, HW, posts=(0.035, 1.3, 2.46, 3.62, L - 0.035), tone=0.62,
          wins=[Win(0.7, 3.25, 0.55, 0.6), Win(4.2, 3.25, 0.55, 0.6)],
          braces=[((1.4, F + 0.15), (2.36, HW - 0.18)), ((3.52, F + 0.15), (2.56, HW - 0.18))], mid=3.18)
    frame(b, wr2, F, HW, posts=(0.035, 1.6, wr2.L - 0.035), wins=[Win(0.85, 3.3, 0.5, 0.55, "one")],
          braces=[((1.7, F + 0.15), (3.1, HW - 0.18))], tone=0.55, mid=3.2)
    frame(b, wl2, F, HW, posts=(0.035, 1.65, wl2.L - 0.035), wins=[Win(0.85, 3.3, 0.5, 0.55)],
          braces=[((3.15, F + 0.15), (1.75, HW - 0.18))], tone=0.55, mid=3.2)
    step_wall = b.wall((ax0, az1), (bx0, az1))
    step_wall.panel(F, HB + (zr - az1) * tan, "lime", tone=0.5, eaves=HW)
    step_wall.post(0.05, F, HW, 0.1, d=0.04, major=False, segs=1)
    b.face([(ax0, F + 0.14, az1), (ax0, F - 0.02, bz1 + 0.02), (bx0, F + 0.14, bz1 + 0.02), (bx0, F + 0.14, az1)], "shingle", grime=0.8)
    b.face([(ax0, F - 0.02, bz1 + 0.02), (ax0, F - 0.02, az1), (bx0, F - 0.02, az1), (bx0, F - 0.02, bz1 + 0.02)], "beam", grime=0.5)
    b.face([(ax0, F - 0.02, bz1 + 0.02), (bx0, F - 0.02, bz1 + 0.02), (bx0, F + 0.14, bz1 + 0.02)], "beam")
    b.face([(ax0, F - 0.02, az1), (ax0, F - 0.02, bz1 + 0.02), (ax0, F + 0.14, az1)], "beam")
    zb0 = -1.3
    bw = bx1 - bx0
    with b.at((bx0 + bx1) / 2, 0, (bz1 + zb0) / 2, 90):
        wroof = gable_roof(b, bz1 - zb0, bw, HW, pitch=45, mat="shingle", over=0.36, verge=0.36, moss=0.45,
                           ends=(True, False), sag=0.05)
    gable_timbers(b, wf2, wroof, 1, HW, Win(bw / 2, HW + 0.55, 0.55, 0.55, "open"))
    chimney(b, -0.4, zc - 0.55, HB + 2.3, top + 1.15, 0.72, 0.62)
    # gallery along the yard side
    gz = az1 + 1.12
    gx0, gx1 = bx1 + 0.05, ax1 - 0.05
    yt = F + 0.02
    b.box((gx0, yt - 0.07, az1), (gx1, yt, gz + 0.06), "plank", tone=0.38, skip=("-z",))
    jetty_joists(b, gx0, gx1, az1, gz - 0.05, yt - 0.07, 1.05)
    b.beam((gx0, yt - 0.14, gz - 0.07), (gx1, yt - 0.14, gz - 0.07), 0.16, 0.14, out=(0, 0, 1), back=True, major=True, segs=5 if b.lod < 2 else 1, wobble=0.01,
           ends=(b.lod < 2, b.lod < 2))  # both ends run into walls
    ytop = HB - 0.02
    xs = [gx0 + 0.1, gx0 + 2.2, gx0 + 4.35, gx0 + 6.5, gx1 - 0.08]
    for x in xs:
        if b.lod == 2:
            b.beam((x, -0.6, gz - 0.05), (x, ytop, gz - 0.05), 0.16, 0.15, out=(0, 0, 1), back=True, major=True, ends=(False, False))
        else:
            b.beam((x, -0.6, gz - 0.05), (x, yt - 0.2, gz - 0.05), 0.17, 0.16, out=(0, 0, 1), back=True, major=True, segs=2, wobble=0.012)
            b.beam((x, yt, gz - 0.05), (x, ytop, gz - 0.05), 0.14, 0.13, out=(0, 0, 1), back=True, major=True, segs=2, wobble=0.012)
        for s in (-1, 1):
            if gx0 < x + s * 0.5 < gx1:
                b.beam((x + s * 0.05, ytop - 0.6, gz - 0.05), (x + s * 0.55, ytop - 0.05, gz - 0.05), 0.09, 0.09, out=(0, 0, 1), back=True)
                b.beam((x + s * 0.05, G - 0.45, gz - 0.05), (x + s * 0.5, yt - 0.2, gz - 0.05), 0.09, 0.09, out=(0, 0, 1), back=True)
    b.beam((gx0, ytop, gz - 0.05), (gx1, ytop, gz - 0.05), 0.15, 0.15, out=(0, 0, 1), back=True, major=True, segs=5, wobble=0.012)
    b.beam((gx0, yt + 1.0, gz), (gx1, yt + 1.0, gz), 0.09, 0.09, out=(0, 0, 1), back=True, major=b.lod < 2, segs=5, wobble=0.008)
    if b.lod < 2:
        x = gx0 + 0.25
        while x < gx1 - 0.15:
            if min(abs(x - p) for p in xs) > 0.12:
                b.beam((x, yt - 0.01, gz + 0.02), (x, yt + 0.96, gz + 0.02), 0.11 if b.lod == 0 else 0.13, 0.025,
                       out=(0, 0, 1), mat="plank", back=True, ends=(False, False), chamfer=0.006)
            x += 0.245 if b.lod == 0 else 0.45
    if b.lod == 0:
        # washing over the rail
        for x, c in ((gx0 + 3.0, 0.75), (gx0 + 3.75, 0.35)):
            for z, s in ((gz + 0.1, 1), (gz - 0.07, -1)):
                if b.hewn:
                    hang = 0.62 if s > 0 else 0.4
                    cols = []
                    for i in range(8):
                        fold = math.sin(i * 1.9 + x * 3) * 0.022
                        cols.append([V((x + 0.55 * i / 7, yt + 1.06, z)),
                                     V((x + 0.55 * i / 7 + fold * 0.4, yt + 1.06 - hang * 0.45, z + s * (0.012 + fold * 0.6))),
                                     V((x + 0.55 * i / 7 + fold, yt + 1.06 - hang + b.rng.uniform(-0.03, 0.02), z + s * (0.02 + fold)))])
                    for l, r in zip(cols, cols[1:]):
                        for j in range(2):
                            q = [l[j + 1], r[j + 1], r[j], l[j]]
                            if s < 0:
                                q = q[::-1]
                            b.face(q, "linen", tone=c)
                            b.face([p - V((0, 0, s * 0.004)) for p in q[::-1]], "linen", tone=c - 0.2)
                    continue
                q = [(x, yt + 0.45, z), (x + 0.55, yt + 0.42, z), (x + 0.55, yt + 1.06, z), (x, yt + 1.06, z)]
                b.face(q if s > 0 else q[::-1], "linen", tone=c)
                q = [(px_, py_, z - s * 0.003) for px_, py_, _ in q]
                b.face(q[::-1] if s > 0 else q, "linen", tone=c - 0.2)
            b.face([(x, yt + 1.06, gz + 0.1), (x + 0.55, yt + 1.06, gz + 0.1), (x + 0.55, yt + 1.06, gz - 0.07), (x, yt + 1.06, gz - 0.07)], "linen", tone=c)
    barrel(b, 6.4, az1 + 0.45)
    bench(b, 2.3, az1 + 0.36, 1.6)
    if b.lod < 2:
        firewood(b, 3.9, 5.8, az0 - 0.55, az0 - 0.12, 1.2)
    b.col_box(ax0 - 0.07, ax1 + 0.07, -0.6, HB, az0 - 0.07, az1 + 0.05)
    b.col_box(ax0 - 0.07, bx1 + 0.05, -0.6, HW, az1, bz1 + 0.07)
    b.col_prism(ax0, ax1, HB, top, az0, zr)
    b.col_box(gx0, gx1, G - 0.05, F, az1 + 0.05, gz)
    for x in xs:
        b.col_spike(x, gz - 0.04, 0.17, 3.6)


# ------------------------------------------------------------------ the inn


def painted_band(b, w, u0, u1, y0, y1, n, every=0.9):
    """Carved and painted boards: the floral square of the painted sheet repeated along a beam."""
    k = max(1, round((u1 - u0) / every)) if b.lod < 2 else 1
    for i in range(k):
        a, c = u0 + (u1 - u0) * i / k, u0 + (u1 - u0) * (i + 1) / k
        uv = [(0.754, 0.055), (0.996, 0.055), (0.996, 0.135), (0.754, 0.135)]
        w.poly([(a, y0), (c, y0), (c, y1), (a, y1)], "painted", n, uv=uv, tone=0.55)
        w.b.face([w.pt(a, y0, 0), w.pt(c, y0, 0), w.pt(c, y0, n), w.pt(a, y0, n)], "beam", grime=0.5)
        if b.lod < 2:
            w.b.face([w.pt(a, y1, n), w.pt(c, y1, n), w.pt(c, y1, 0), w.pt(a, y1, 0)], "beam")
        if y0 < 3.04 and b.lod < 2:  # hangs below the floor: nothing behind it
            w.b.face([w.pt(a, y0, 0), w.pt(a, y1, 0), w.pt(c, y1, 0), w.pt(c, y0, 0)], "beam", grime=0.5)
    if b.lod == 2:
        return
    p, f = w.pt, w.b.face
    f([p(u0, y0, 0), p(u0, y0, n), p(u0, y1, n), p(u0, y1, 0)], "beam")
    f([p(u1, y0, n), p(u1, y0, 0), p(u1, y1, 0), p(u1, y1, n)], "beam")


def quoin(b, x, z, sx, sz, a, c, y, h, proud, tone):
    """A corner stone at (x, z); sx, sz point from the corner into the building."""
    xa, xb = sorted((x - sx * proud, x + sx * a))
    za, zb = sorted((z - sz * proud, z + sz * c))
    if b.hewn:
        w = b.wall((xa, zb), (xb, zb))
        block(b, w, 0.0, xb - xa, y, y + h, za - zb, 0.0, tone)
    else:
        b.box((xa, y, za), (xb, y + h, zb), "ashlar", tone=tone,
              skip=("-y", "+x" if sx > 0 else "-x", "+z" if sz > 0 else "-z"))


def quoins(b, x, z, sx, sz, y0, y1):
    if b.lod:
        return
    y, k = y0, 0
    while y < y1 - 0.2:
        h = min(b.rng.uniform(0.28, 0.36), y1 - y)
        a, c = (0.56, 0.3) if k % 2 else (0.3, 0.56)
        quoin(b, x, z, sx, sz, a, c, y, h - 0.018, 0.03, b.tone(0.14, 0.5))
        y += h
        k += 1


def dormer(b, x, zf, roof_y, w=1.5):
    """A small gabled window house on the front slope. roof_y(z) is the top of the main roof."""
    y0 = roof_y(zf) - 0.12
    y1 = y0 + 1.12
    front = b.wall((x - w / 2, zf), (x + w / 2, zf))
    win = Win(w / 2, y0 + 0.3, 0.68, 0.66, None, "leaded")
    holes = openings([win], [])
    front.panel(y0, y1, "lime", holes, tone=0.62, step=3)
    fittings(b, front, [win], [])
    front.post(0.05, y0, y1, 0.12, d=0.045, major=False, segs=1)
    front.post(w - 0.05, y0, y1, 0.12, d=0.045, major=False, segs=1)
    front.rail(y1 - 0.05, -0.02, w + 0.02, 0.12, d=0.05, major=True, segs=1)
    front.rail(y0 + 0.19, 0.0, w, 0.1, d=0.04, segs=1)
    rise = w / 2 * math.tan(math.radians(46))
    for s in (1, -1):
        front.brace((w / 2 - s * w / 2, y1), (w / 2, y1 + rise - 0.03), 0.1, n=0.01, major=b.lod < 2)
    front.panel(y1, y1 + rise, "boards", clips=[(-rise / (w / 2), 1, y1), (rise / (w / 2), 1, y1 + 2 * rise)], n=-0.02, step=3)
    # cheeks: from the front back to where the slope reaches the dormer eaves
    z_eave = zf
    while roof_y(z_eave) < y1:
        z_eave -= 0.05
    for s in (-1, 1):
        xs = x + s * w / 2
        tri = [(xs, roof_y(zf) - 0.12, zf), (xs, y1, zf), (xs, y1, z_eave)]
        b.face(tri if s < 0 else tri[::-1], "lime", tone=0.45, grime=0.8)
    z_back = zf
    while roof_y(z_back) < y1 + rise:
        z_back -= 0.05
    z_back -= 0.15
    length = zf + 0.22 - z_back
    with b.at(x, 0, zf + 0.22 - length / 2, 90):
        gable_roof(b, length, w, y1, pitch=46, mat="tile", over=0.18, verge=0.0, thick=0.07, sag=0.0, moss=0.3,
                   ends=(True, False), rafters=False, barge=True, ridge=b.lod < 2)


def inn(b):
    b.coarse = 1.6
    b.sparse = True  # so much timber that at the far level only half of it is drawn
    b.lean = True
    b.worn = True
    x0, x1, z0, z1 = -8.5, 8.5, -5.0, 4.45
    G, F, H = 2.86, 3.04, 5.55
    j = 0.42
    px0, px1, ph = 4.85, 7.95, 2.68
    du = 6.4  # the door, measured from the left end of the front
    # ground floor
    front = b.wall((x0, z1), (px0, z1))
    pier = b.wall((px1, z1), (x1, z1))
    right = b.wall((x1, z1), (x1, z0))
    bpier = b.wall((x1, z0), (px1, z0))
    back = b.wall((px0, z0), (x0, z0))
    left = b.wall((x0, z0), (x0, z1))
    inl = b.wall((px0, z1), (px0, z0))   # passage sides
    inr = b.wall((px1, z0), (px1, z1))
    door = Door(du, 1.6, 2.16, 0.18)
    fw = [Win(1.5, 0.95, 0.95, 0.95, "open", "leaded"), Win(3.75, 0.95, 0.95, 0.95, "open", "leaded"),
          Win(9.3, 0.95, 0.95, 0.95, "open", "leaded"), Win(11.6, 0.95, 0.95, 0.95, "open", "leaded")]
    holes = openings(fw, [door])
    front.panel(-0.6, F, "ashlar", holes, eaves=G, tone=0.55)
    fittings(b, front, fw, [])
    specs = [
        (pier, "ashlar", [], 0.55), (right, "rubble", [Win(2.6, 1.1, 0.6, 0.6, "closed"), Win(6.4, 1.1, 0.6, 0.6)], 0.5),
        (bpier, "rubble", [], 0.45), (back, "rubble", [Win(2.0, 1.15, 0.6, 0.55, None), Win(6.2, 1.15, 0.6, 0.55, "one"), Win(10.6, 1.15, 0.6, 0.55)], 0.42),
        (left, "rubble", [Win(2.4, 1.05, 0.8, 0.8, "open", "leaded"), Win(6.9, 1.05, 0.8, 0.8, "closed", "leaded")], 0.5),
    ]
    for w, mat, wins, tone in specs:
        w.panel(-0.6, F, mat, openings(wins, []), eaves=G, tone=tone)
        soffit(w, F, 0.055)
        fittings(b, w, wins, [])
    cellar = Door(5.2, 1.0, 1.95, 0.12, 1, False)
    inl.panel(-0.6, ph, "rubble", openings([], [cellar]), tone=0.45, grime=0.7)
    fittings(b, inl, [], [cellar])
    inr.panel(-0.6, ph, "rubble", tone=0.45, grime=0.65)
    for w, ops in ((front, [door]), (pier, []), (right, []), (bpier, []), (back, []), (left, [])):
        if b.lod == 2 and w not in (front, pier):
            continue
        w.plinth(0.42, 0.09, -0.05 if w not in (front, back) else -0.02, w.L + 0.05 if w not in (front, back) else w.L + 0.02,
                 openings=openings([], ops), mat="ashlar" if w in (front, pier) else "rubble", stones=w not in (front, pier))
    for x, z, sx, sz in ((x0, z1, 1, -1), (x0, z0, 1, 1), (x1, z1, -1, -1), (x1, z0, -1, 1)):
        quoins(b, x, z, sx, sz, 0.42, G)
    # the arched way through: stone jambs, curved braces and a heavy lintel, a boarded ceiling
    for z, s in ((z1, 1), (z0, -1)):
        lintel_w = b.wall((px0, z), (px1, z)) if s > 0 else b.wall((px1, z), (px0, z))
        W = lintel_w.L
        lintel_w.panel(ph, F, "beam", step=3)
        if s < 0:
            soffit(lintel_w, F, 0.055)
        lintel_w.rail(ph + 0.09, -0.25, W + 0.25, 0.3, d=0.12, major=True)
        for u0, sg in ((0.02, 1), (W - 0.02, -1)):
            pts = [(u0 + sg * 0.09, 1.75), (u0 + sg * 0.2, 2.18), (u0 + sg * 0.5, 2.46), (u0 + sg * 0.95, 2.6)]
            for p, q in zip(pts, pts[1:]):
                q = (q[0] + (q[0] - p[0]) * 0.12, q[1] + (q[1] - p[1]) * 0.12)  # overlap the next piece
                lintel_w.brace(p, q, 0.16, d=0.075, major=b.lod < 2, back=True, ends=(True, True))
            lintel_w.post(u0 + sg * 0.07, -0.3, ph, 0.18, d=0.09, back=True)
    b.face([(px0, ph, z0), (px1, ph, z0), (px1, ph, z1), (px0, ph, z1)], "boards", grime=0.4)
    if b.lod < 2:
        z = z0 + 0.7
        while z < z1 - 0.3:
            b.beam((px0, ph, z), (px1, ph, z), 0.18, 0.16, out=(0, -1, 0), grime=0.6, ends=(False, False))
            z += 1.35
    b.face([(px0, 0.015, z1 + 0.5), (px1, 0.015, z1 + 0.5), (px1, 0.015, z0 - 0.5), (px0, 0.015, z0 - 0.5)], "rubble", tone=0.32, grime=0.75)
    # the wide door: two leaves under a little tiled hood
    o = front.door_opening(du, door["w"], door["h"], door["y0"])
    front.reveal(o, 0.2, mat="ashlar", floor=False)
    if b.lod == 2:
        front.poly([(o.u0, o.y0), (o.u1, o.y0), (o.u1, o.y1), (o.u0, o.y1)], "boards", 0.015, tone=0.3)
    else:
        front.poly([(o.u0, o.y0), (o.u1, o.y0), (o.u1, o.y1), (o.u0, o.y1)], "boards", -0.19, grime=0.3)
        for a, c, hinge in ((o.u0, du - 0.006, -1), (du + 0.006, o.u1, 1)):
            k = 4
            for i in range(k):
                ua, ub = a + (c - a) * i / k, a + (c - a) * (i + 1) / k
                b.beam(front.pt((ua + ub) / 2, o.y0, -0.16), front.pt((ua + ub) / 2, o.y1, -0.16), ub - ua - 0.007, 0.04,
                       out=front.n, mat="boards", chamfer=0.008, tone=b.tone(0.14, 0.45), ends=(False, False))
            if b.lod == 0:
                hu = a if hinge < 0 else c
                for y in (o.y0 + 0.32, o.y0 + 1.1, o.y1 - 0.3):
                    b.beam(front.pt(hu, y, -0.12), front.pt(hu - hinge * (c - a) * 0.8, y, -0.12), 0.065, 0.015, out=front.n, mat="iron", chamfer=0.004)
                # the ring of the leaf that opens is a thing of its own in the game (world/doors.gd)
                b.beam(front.pt(du + hinge * 0.14, 1.27, -0.135), front.pt(du + hinge * 0.14, 1.19, -0.135), 0.05, 0.012, out=front.n, mat="iron", chamfer=0.004)
                b.beam(front.pt(du + hinge * 0.14, 1.225, -0.13), front.pt(du + hinge * 0.14, 1.225, -0.085), 0.022, 0.012, out=(0, 1, 0), mat="iron", chamfer=0.003)
                if hinge < 0:
                    ring(b, front.pt(du + hinge * 0.14, 1.15, -0.09), 0.075, front.n, 0.012)
    for u, s in ((o.u0 - 0.15, 1), (o.u1 + 0.15, -1)):
        front.post(u, -0.05, o.y1, 0.3, d=0.075, mat="ashlar", chamfer=0.035)
    front.rail(o.y1 + 0.15, o.u0 - 0.34, o.u1 + 0.34, 0.32, d=0.095, mat="ashlar", chamfer=0.03, segs=1)
    stone(b, front, o.u0 - 0.35, o.u1 + 0.35, -0.6, 0.176, -0.2, 0.55, 0.5)
    hx = x0 + du
    hood = [((hx - 1.35, 2.5, z1 + 1.05), (hx + 1.35, 2.5, z1 + 1.05)), ((hx - 1.35, 2.9, z1 + 0.5), (hx + 1.35, 2.9, z1 + 0.5)),
            ((hx - 1.35, 3.2, z1 + 0.02), (hx + 1.35, 3.2, z1 + 0.02))]
    # the jetty above, then the hood hangs on brackets in front of it
    ux0, ux1, uz0, uz1 = x0 - 0.05, x1 + 0.05, z0 - 0.05, z1 + j
    jetty_joists(b, ux0, ux1, z1, uz1, F, 0.8)
    for w in (right, bpier, back, left):
        w.rail((G + F) / 2, -0.07, w.L + 0.07, F - G + 0.03, d=0.085, major=True, back=b.lod < 2)
    b.wall((px1, z0), (px0, z0)).rail((G + F) / 2, -0.05, px1 - px0 + 0.05, F - G, d=0.07)
    slope(b, [((l[0], l[1] - 0.02, l[2] + 0.1), (r[0], r[1] - 0.02, r[2] + 0.1)) for l, r in hood[:2]] , "tile", 0.07, 0.012, 0.006, under=-1, moss=0.4)
    for x in (hx - 1.22, hx + 1.22):
        b.beam((x, 2.42, z1 + 1.0), (x, 2.82, z1 + 0.02), 0.11, 0.11, out=(0, 1, 0.3), back=True, major=True)
        b.beam((x, 1.85, z1 + 0.09), (x, 2.45, z1 + 0.75), 0.1, 0.1, out=(0, 1, -0.6), back=True)
    # upper floor
    up = rect(b, ux0, ux1, uz0, uz1)
    uf, ur, ub, ul = up
    L = uf.L
    wy, wh = 3.98, 0.94
    wus = [1.45, 3.95, 6.45, 9.0, 11.55, 14.1, 16.0]
    posts = [0.04, 0.75, 2.15, 3.25, 4.65, 5.75, 7.15, 8.3, 9.7, 10.85, 12.25, 13.4, 14.8, 15.45, L - 0.04]
    wins = [Win(u, wy, 0.9 if u < 15 else 0.6, wh, None, "leaded") for u in wus]
    wins[-1]["u"] = 16.1
    wins[-1]["w"] = 0.66
    frame(b, uf, F, H, posts=posts, wins=wins, tone=0.72, mid=None,
          braces=[((0.12, H - 0.2), (0.68, F + 0.2)), ((L - 0.12, H - 0.2), (L - 0.68, F + 0.2)),
                  ((2.25, F + 0.2), (3.15, H - 0.2)), ((5.65, F + 0.2), (4.75, H - 0.2)),
                  ((7.25, F + 0.2), (8.2, H - 0.2)), ((10.75, F + 0.2), (9.8, H - 0.2)),
                  ((12.35, F + 0.2), (13.3, H - 0.2)), ((15.4, F + 0.2), (14.9, H - 0.2))],
          rails=[(3.86, 0.0, L)])
    # painted and carved beams
    painted_band(b, uf, -0.05, L + 0.05, F - 0.17, F + 0.17, 0.085)
    painted_band(b, uf, 0.0, L, 3.52, 3.76, 0.055)
    b.beam(uf.pt(-0.08, F - 0.21, 0.0), uf.pt(L + 0.08, F - 0.21, 0.0), 0.08, 0.11, out=uf.n, segs=6, wobble=0.008, back=b.lod < 2)
    b.beam(uf.pt(-0.08, F + 0.2, 0.0), uf.pt(L + 0.08, F + 0.2, 0.0), 0.07, 0.1, out=uf.n, segs=6, wobble=0.008, back=b.lod < 2)
    for w, us, wn, tn in ((ub, [0.04, 1.8, 3.6, 5.5, 7.6, 9.7, 11.6, 13.5, 15.3, ub.L - 0.04], [2.7, 8.65, 14.4], 0.5),
                          (ul, [0.04, 1.6, 3.3, 5.0, 6.6, 8.2, ul.L - 0.04], [2.45, 7.4], 0.62),
                          (ur, [0.04, 1.6, 3.3, 5.0, 6.6, 8.2, ur.L - 0.04], [2.45, 7.4], 0.6)):
        br = []
        for i, (a, c) in enumerate(zip(us, us[1:])):
            if not any(a < u < c for u in wn) and i % 2 == 0:
                br.append(((a + 0.12, F + 0.18), (c - 0.12, H - 0.2)))
        if b.lod == 2 and w is ub:
            br = []  # the back wall: not missed from across the village
        frame(b, w, F, H, posts=us, wins=[Win(u, wy + 0.05, 0.7, 0.8, "open", "leaded") for u in wn], braces=br, mid=3.9, tone=tn)
    # roof
    D = uz1 - uz0
    zc = (uz0 + uz1) / 2
    pitch = 46
    tan = math.tan(math.radians(pitch))
    with b.at(0, 0, zc):
        roof = gable_roof(b, ux1 - ux0, D, H, pitch=pitch, mat="tile", over=0.52, verge=0.34, moss=0.45, sag=0.09)
    top = H + D / 2 * tan
    for w, end in ((ur, 1), (ul, -1)):
        wn = [Win(D / 2 - 0.95, H + 0.95, 0.66, 0.78, None, "leaded"), Win(D / 2 + 0.95, H + 0.95, 0.66, 0.78, None, "leaded")]
        w.panel(H, top, "lime", openings(wn, []), roof.gable_clips(end=end), tone=0.6, step=1.3)
        fittings(b, w, wn, [])
        for u in (D * 0.17, D * 0.3, D / 2 - 1.55, D / 2, D / 2 + 1.55, D * 0.7, D * 0.83):
            h = H + tan * min(u, D - u) - 0.05
            w.post(u, H, h, 0.15, d=0.046, major=b.lod < 2 and abs(u - D / 2) > 1)
        for y in (H + 1.9, H + 3.4):
            a = (y - H) / tan + 0.04
            w.rail(y, a, D - a, 0.15, d=0.04, major=True)
        w.rail(H, -0.05, D + 0.05, 0.22, d=0.07, major=True)
        painted_band(b, w, 0.0, D, H - 0.09, H + 0.09, 0.078)
        for u0 in (0.0, D):
            w.brace((u0 + (0.16 if u0 == 0.0 else -0.16), H + 0.03), (D / 2, top - 0.2), 0.18, d=0.06, major=True)
    lift = 0.11 / math.cos(math.radians(pitch))

    def roof_y(z):
        return H + (uz1 - z) * tan + lift

    for x in (-4.6, 1.3):
        dormer(b, x, uz1 - 1.15, roof_y)
    chimney(b, -6.0, zc - 1.0, top - 2.0, top + 1.25, 0.8, 0.7)
    chimney(b, 3.4, zc + 0.3, top - 1.0, top + 1.1, 0.72, 0.62)
    # the white stag, on an iron bracket
    sx = hx + 2.15
    za = uz1 + 0.04
    b.beam((sx, 4.42, za), (sx, 4.42, za + 1.25), 0.05, 0.05, out=(0, 1, 0), mat="iron", back=True, major=True)
    b.beam((sx, 3.7, za), (sx, 4.4, za + 0.85), 0.035, 0.035, out=(0, 1, -1), mat="iron", back=True, major=True)
    ring(b, (sx, 3.98, za + 0.22), 0.14, (1, 0, 0), 0.014, back=True)
    sz0, sz1, sy0, sy1 = za + 0.33, za + 1.17, 3.38, 4.22
    for z in (sz0 + 0.1, sz1 - 0.1):
        if b.lod == 0:
            b.beam((sx, sy1, z), (sx, 4.4, z), 0.014, 0.014, out=(1, 0, 0), mat="iron", back=True, ends=(False, False))
    uv = [(0.004, 0.504), (0.246, 0.504), (0.246, 0.746), (0.004, 0.746)]
    b.face([(sx + 0.03, sy0, sz1), (sx + 0.03, sy0, sz0), (sx + 0.03, sy1, sz0), (sx + 0.03, sy1, sz1)], "painted", uv=uv, tone=0.6)
    b.face([(sx - 0.03, sy0, sz0), (sx - 0.03, sy0, sz1), (sx - 0.03, sy1, sz1), (sx - 0.03, sy1, sz0)], "painted", uv=uv, tone=0.6)
    b.box((sx - 0.029, sy0, sz0), (sx + 0.029, sy1, sz1), "beam", skip=("+x", "-x"))
    bench(b, x0 + 1.5, z1 + 0.42, 1.8)
    bench(b, x0 + 3.85, z1 + 0.42, 1.8)
    bench(b, x0 + 10.45, z1 + 0.42, 1.8)
    barrel(b, x0 + 12.55, z1 + 0.45, 0.34, 0.95)
    barrel(b, px0 - 0.4, z1 + 0.42, 0.3, 0.85)
    b.col_box(x0 - 0.1, px0, -0.6, G, z0 - 0.1, z1 + 0.1)
    b.col_box(px1, x1 + 0.1, -0.6, G, z0 - 0.1, z1 + 0.1)
    b.col_box(ux0, ux1, ph, H, uz0, uz1)
    b.col_prism(ux0, ux1, H, top, uz0, uz1)


# ------------------------------------------------------------------ barns, stable, shed, coop


def barn_a(b):
    b.tuft, b.coarse = 0.53, 1.7
    x0, x1, z0, z1, H = -6.9, 6.9, -3.9, 3.9, 3.15
    walls = rect(b, x0, x1, z0, z1)
    front, right, back, left = walls
    dw, dh = 3.3, 2.95
    du = front.L / 2
    door = Opening(du - dw / 2, du + dw / 2, 0.0, dh)
    footing(b, walls, 0.42, ((dict(u=du, w=dw + 0.1, h=dh, y0=0),), (), (), ()), 0.09)
    front.panel(0.34, H, "boards", [door], eaves=H, tone=0.5)
    front.panel(-0.3, 0.34, "boards", [door])
    for i, w in enumerate((right, back, left)):
        w.panel(0.34, H, "boards", eaves=H, tone=(0.44, 0.36, 0.55)[i])
    for i, w in enumerate(walls):
        n = 6 if w.L > 10 else 4
        us = [0.06 + (w.L - 0.12) * k / n for k in range(n + 1)]
        if i == 0:
            us = [0.06, 2.6, du - dw / 2 - 0.13, du + dw / 2 + 0.13, w.L - 2.6, w.L - 0.06]
        for u in us:
            w.post(u, 0.32, H, 0.23, d=0.07)
        for a, c in cut(-0.03, w.L + 0.03, [(du - dw / 2, du + dw / 2)] if i == 0 else []):
            w.rail(0.45, a, c, 0.2, d=0.062, major=True)
            w.rail(1.8, a, c, 0.14, d=0.05)
        w.rail(H - 0.1, -0.05, w.L + 0.05, 0.22, d=0.065, major=True)
        battens(b, w, 0.5, H - 0.2, 0.55, skip=[(du - dw / 2, du + dw / 2)] if i == 0 else [])
        if i in (0, 2):
            w.brace((0.2, 1.85), (1.3 if i == 0 else 1.9, H - 0.2), 0.14, d=0.04, major=True)
            w.brace((w.L - 0.2, 1.85), (w.L - (1.3 if i == 0 else 1.9), H - 0.2), 0.14, d=0.04, major=True)
    if b.lod == 2:
        front.poly([(door.u0, 0.0), (door.u1, 0.0), (door.u1, dh), (door.u0, dh)], "boards", 0.012, grime=0.25)
    front.rail(dh + 0.1, door.u0 - 0.3, door.u1 + 0.3, 0.22, d=0.09, major=True)
    # the doors, swung outwards
    front.reveal(door, 0.14, mat="boards", floor=False)
    hinges = ((door.u0, 1, 48.0), (door.u1, -1, 128.0))
    for hu, s, ang in hinges:
        base = front.pt(hu, 0, 0.11)
        a = math.radians(ang)
        d = front.d * (s * math.cos(a)) + front.n * math.sin(a)
        end = base + d * (dw / 2)
        p0, p1 = ((base.x, base.z), (end.x, end.z))
        if s < 0:
            p0, p1 = p1, p0
        leafw = b.wall(p0, p1)  # faces outwards when shut
        leafw.leaf(0, leafw.L, 0.08, dh - 0.02, 0.0, tone=0.5, ledges=False, thick=0.06)
        inner = b.wall(p1, p0)
        inner.poly([(0, 0.08), (inner.L, 0.08), (inner.L, dh - 0.02), (0, dh - 0.02)], "boards", 0.0, tone=0.45)
        if b.lod < 2:
            for y in (0.45, 1.6, 2.6):
                leafw.rail(y, 0.02, leafw.L - 0.02, 0.15, n=0.06, d=0.035, segs=1)
            leafw.brace((0.1, 0.5), (leafw.L - 0.1, 1.55), 0.12, n=0.06, d=0.028)
            leafw.brace((0.1, 1.68), (leafw.L - 0.1, 2.53), 0.12, n=0.06, d=0.028)
    # the dark inside: walls and floor seen through the doors
    if b.lod < 2:
        ix0, ix1, iz0, iz1 = -3.6, 3.6, z0 + 0.15, z1 - 0.14
        b.face([(ix0, 0.0, iz0), (ix1, 0.0, iz0), (ix1, H, iz0), (ix0, H, iz0)], "boards", grime=0.25)
        b.face([(ix0, 0.0, iz1), (ix0, 0.0, iz0), (ix0, H, iz0), (ix0, H, iz1)], "boards", grime=[0.5, 0.25, 0.25, 0.5])
        b.face([(ix1, 0.0, iz0), (ix1, 0.0, iz1), (ix1, H, iz1), (ix1, H, iz0)], "boards", grime=[0.25, 0.5, 0.5, 0.25])
        b.face([(ix0, H, iz0), (ix1, H, iz0), (ix1, H, iz1), (ix0, H, iz1)], "boards", grime=0.25)
        b.face([(ix0, 0.012, iz1 + 0.14), (ix1, 0.012, iz1 + 0.14), (ix1, 0.012, iz0), (ix0, 0.012, iz0)], "straw",
               grime=[0.6, 0.6, 0.3, 0.3], tone=0.3)
        for x, hi in ((ix0, door.u0 - front.L / 2), (door.u1 - front.L / 2, ix1)):
            b.face([(hi, -0.3, iz1), (x, -0.3, iz1), (x, H, iz1), (hi, H, iz1)], "boards", grime=0.35)
        for x in (-1.9, 1.9):
            b.beam((x, 0, -0.6), (x, H, -0.6), 0.22, 0.2, grime=0.5, back=True)
        b.beam((ix0, 2.9, -0.6), (ix1, 2.9, -0.6), 0.2, 0.18, out=(0, 0, 1), grime=0.5, back=True)
        heap(b, -0.8, 0.4, 1.9, 1.8, 2.1, grime=1.0, n=12, tone=0.62)
        heap(b, 1.5, -1.3, 1.6, 1.4, 1.5, grime=0.85, n=8)
        heap(b, 1.3, 1.9, 1.0, 1.0, 0.75, grime=1.0, n=9)
    roof = gable_roof(b, x1 - x0, z1 - z0, H, pitch=47, mat="thatch", hip=(0.58, 0.58), sag=0.17, moss=0.55, verge=0.5)
    for w, end in ((right, 1), (left, -1)):
        top = roof.top_of_gable(end)
        w.panel(H, top, "boards", clips=roof.gable_clips(end=end), step=1.0, tone=0.42)
        for k in range(1, 8):
            u = w.L * k / 8
            h = min(top, H + roof.tan * min(u, w.L - u)) - 0.06
            w.post(u, H, h, 0.08, d=0.028, mat="boards", major=False, segs=1)
        for u0, u1 in ((0.0, (top - H) / roof.tan), (w.L, w.L - (top - H) / roof.tan)):
            w.brace((u0, H), (u1, top - 0.06), 0.18, d=0.06, major=True)
        w.rail(top - 0.07, (top - H) / roof.tan, w.L - (top - H) / roof.tan, 0.16, d=0.055, major=True)
    heap(b, x0 - 0.55, 1.6, 0.55, 0.9, 0.6, n=7)
    heap(b, 0.55, z1 + 0.25, 0.85, 0.75, 0.16, n=7)  # spilled over the threshold
    # solid sides, the doorway open a little way in
    b.col_box(x0 - 0.1, -dw / 2, -0.6, H + 0.5, z0 - 0.1, z1 + 0.1)
    b.col_box(dw / 2, x1 + 0.1, -0.6, H + 0.5, z0 - 0.1, z1 + 0.1)
    b.col_box(-dw / 2, dw / 2, -0.6, H + 0.5, z0 - 0.1, -0.7)
    b.col_box(-dw / 2, dw / 2, dh, H + 0.5, -0.7, z1 + 0.1)
    b.col_prism(x0, x1, H + 0.5, H + 4.1, z0, z1)


def post_with_braces(b, x, z, H, dirs, w=0.22):
    b.beam((x, -0.6, z), (x, H, z), w, w, out=(0, 0, 1), back=True, major=True, segs=2, wobble=0.015, ends=(False, False))
    for dx, dz in dirs:
        b.beam((x + dx * 0.06, H - 0.85, z + dz * 0.06), (x + dx * 0.8, H - 0.1, z + dz * 0.8), 0.12, 0.11,
               out=(dz, 0, dx) if (dx or dz) else (0, 0, 1), back=True)


def barn_b(b):
    b.tuft = 0.2
    x0, x1, z0, z1, H = -4.2, 4.2, -2.65, 2.65, 2.9
    xs = (x0, 0.0, x1)
    for x in xs:
        for z in (z0, z1):
            with b.at(0, 0, 0):
                dirs = [(s, 0) for s in (-1, 1) if x0 <= x + s <= x1] + [(0, 1 if z < 0 else -1)]
                post_with_braces(b, x, z, H, dirs)
            b.lump((x, 0.02, z), 0.24, "rubble", squash=(1.0, 0.45, 1.0))
            b.col_spike(x, z, 0.2)
    for z in (z0, z1):
        b.beam((x0 - 0.3, H + 0.02, z), (x1 + 0.3, H + 0.02, z), 0.2, 0.2, out=(0, 0, 1), back=True, major=True, segs=4 if b.lod < 2 else 1, wobble=0.012)
    for x in xs:
        b.beam((x, H + 0.14, z0 - 0.12), (x, H + 0.14, z1 + 0.12), 0.18, 0.16, out=(1, 0, 0), back=True, major=True, segs=2)  # inside the thatch
        if b.lod == 0:
            # the end trusses stop at a collar: the half hips come down over them
            cut_at = 1.0 if x == 0.0 else 0.45
            for s in (1, -1):
                b.beam((x, H + 0.2, s * 2.5), (x, H + 0.2 + 2.35 * cut_at, s * 2.5 * (1 - cut_at)), 0.12, 0.11, out=(1, 0, 0), back=True)
            b.beam((x, H + 0.22, 0.0), (x, H + 0.22 + 2.38 * cut_at, 0.0), 0.12, 0.12, out=(1, 0, 0), back=True)
            if x != 0.0:
                b.beam((x, H + 1.25, -1.48), (x, H + 1.25, 1.48), 0.12, 0.11, out=(1, 0, 0), back=True)
    b.beam((-3.0, H + 2.55, 0), (3.0, H + 2.55, 0), 0.14, 0.14, out=(0, 0, 1), back=True) if b.lod == 0 else None
    roof = gable_roof(b, x1 - x0, z1 - z0, H + 0.08, pitch=44, mat="thatch", hip=(0.5, 0.5), sag=0.12, moss=0.5,
                      over=0.45, verge=0.35, under=-1, thick=0.3)
    # the hay
    heap(b, -2.0, -0.1, 2.05, 2.15, 2.75, square=3.3, n=15, wisps=90)
    heap(b, 2.0, 0.05, 1.95, 2.05, 2.1, square=2.9, n=14, tone=0.4, wisps=75)
    if b.lod < 2:
        heap(b, 3.4, 1.9, 0.9, 0.75, 0.5, n=7)
    if b.lod == 0:
        b.cyl((0.45, 0.02, 2.95), (0.2, 1.75, 2.45), 0.022, sides=5, mat="plank")
        for d in (-0.08, 0.0, 0.08):
            b.cyl((0.42 + d * 0.3, 0.3, 2.87), (0.45 + d, 0.01, 3.05), 0.01, sides=3, mat="iron", caps=(False, False))
    b.col_box(-3.9, -0.25, -0.6, 2.1, -2.0, 1.8)
    b.col_box(0.25, 3.8, -0.6, 1.6, -1.9, 1.9)


def stable(b):
    x0, x1, z0, z1, H = -6.4, 6.4, -2.4, 2.4, 2.42
    t = 0.14
    footing_y = 0.34
    # back and end walls
    bk = thick_wall(b, x1, z0, x0, z0, -0.3, H, t=t)
    lf = thick_wall(b, x0, z0, x0, z1, -0.3, H, t=t)
    rt = thick_wall(b, x1, z1, x1, z0, -0.3, H, t=t, holes=[Opening(1.25, 2.05, 1.25, 1.85)])
    rt.reveal(Opening(1.25, 2.05, 1.25, 1.85), t)
    for w in (bk, lf, rt):
        w.plinth(footing_y, 0.08, 0.0 if w is rt else -0.04, w.L if w is lf else w.L + 0.04)
        n = 5 if w.L > 8 else 2
        for k in range(n + 1):
            u = 0.09 + (w.L - 0.18) * k / n
            if (w is rt and k == 0) or (w is lf and k == n):
                u = 0.13 if k == 0 else w.L - 0.13  # the open end is no corner
            open_end = (w is rt and k == 0) or (w is lf and k == n)
            w.post(u, 0.3, H, 0.18, d=0.055, back=b.lod > 0 and open_end)  # there the wall stops short of it
        w.rail(H - 0.09, -0.04, w.L + 0.04, 0.18, d=0.05, major=True)
        w.rail(1.35, 0, w.L, 0.11, d=0.03) if w is bk else None
        battens(b, w, 0.35, H - 0.18, 0.6, skip=[(1.25, 2.05)] if w is rt else [])
    for x, s in ((x0, 1), (x1, -1)):
        xa, xb = sorted((x, x + s * t))
        b.face([(xa, -0.3, z1), (xb, -0.3, z1), (xb, H, z1), (xa, H, z1)], "beam")
    # front posts and beam
    xs = [x0 + 0.1, x0 + 2.75, x0 + 5.35, x0 + 7.95, x0 + 10.55, x1 - 0.1]
    for i, x in enumerate(xs):
        dirs = [(s, 0) for s in (-1, 1) if x0 < x + s < x1]
        post_with_braces(b, x, z1 - 0.1, H, dirs, 0.19)
        b.lump((x, 0.02, z1 - 0.1), 0.2, "rubble", squash=(1.0, 0.45, 1.0))
        if 0 < i < len(xs) - 1:
            b.col_spike(x, z1 - 0.1, 0.18)
    b.beam((x0 - 0.1, H + 0.06, z1 - 0.1), (x1 + 0.1, H + 0.06, z1 - 0.1), 0.19, 0.19, out=(0, 0, 1), back=True, major=True, segs=6, wobble=0.012)
    # stall partitions, mangers, hay racks
    for x in xs[1:5]:
        px = x
        if b.lod < 2:
            b.beam((px, -0.3, 0.45), (px, 1.55, 0.45), 0.15, 0.15, out=(0, 0, 1), back=True)
            if b.hewn and b.lod == 0:
                for k in range(6):
                    board(b, (px - 0.026, 0.22 + 0.2 * k, z0 + t), (px - 0.026, 0.22 + 0.2 * k + b.rng.uniform(-0.01, 0.01), 0.44),
                          0.19, 0.052, (1, 0, 0), ends=(False, False))
            else:
                b.box((px - 0.04, 0.12, z0 + t), (px + 0.04, 1.32, 0.46), "boards", skip=("-z", "+z"), tone=b.tone(), grime=0.7)
            b.beam((px, 1.38, z0 + t), (px, 1.38, 0.42), 0.12, 0.11, out=(0, 1, 0), back=True, ends=(False, False))
        else:
            b.box((px - 0.04, 0.0, z0 + t), (px + 0.04, 1.35, 0.45), "boards", skip=("-y", "-z"), grime=0.6)
        b.col_tri((px - 0.08, z0 + t), (px, 0.55), (px + 0.08, z0 + t), -0.6, 1.4)
    if b.lod < 2:
        for a, c in zip(xs[0:4], xs[1:5]):
            xa, xb = a + 0.16, c - 0.16
            zm0, zm1 = z0 + t, z0 + t + 0.5
            if b.hewn and b.lod == 0:  # the front of the manger: two planks with a gap
                for y, z in ((0.705, zm1 + 0.022), (0.87, zm1 + 0.062)):
                    board(b, (xa - 0.02, y, z), (xb + 0.02, y, z), 0.155, 0.03, (0, -0.24, 1), tone=b.tone(0.15, 0.35))
            else:
                b.face([(xa, 0.62, zm1), (xb, 0.62, zm1), (xb, 0.95, zm1 + 0.08), (xa, 0.95, zm1 + 0.08)], "plank", tone=b.tone(0.2, 0.35))
            b.face([(xb, 0.95, zm1 + 0.05), (xa, 0.95, zm1 + 0.05), (xa, 0.64, zm1 - 0.03), (xb, 0.64, zm1 - 0.03)], "plank", grime=0.5)
            b.face([(xa, 0.62, zm0), (xa, 0.62, zm1), (xa, 0.95, zm1 + 0.08), (xa, 0.95, zm0)], "plank", tone=0.35)
            b.face([(xb, 0.62, zm1), (xb, 0.62, zm0), (xb, 0.95, zm0), (xb, 0.95, zm1 + 0.08)], "plank", tone=0.35)
            b.face([(xa, 0.948, zm1 + 0.075), (xb, 0.948, zm1 + 0.075), (xb, 0.948, zm0), (xa, 0.948, zm0)], "straw", grime=0.7)
            b.face([(xa, 0.62, zm0), (xb, 0.62, zm0), (xb, 0.62, zm1), (xa, 0.62, zm1)], "plank", grime=0.4)
            for x in (xa + 0.15, xb - 0.15):
                b.beam((x, -0.2, zm0 + 0.3), (x, 0.62, zm0 + 0.3), 0.09, 0.09, out=(0, 0, 1), back=True, ends=(False, False))
            if b.lod == 0:
                # hay rack above
                b.beam((xa, 1.55, zm0 + 0.08), (xb, 1.55, zm0 + 0.08), 0.07, 0.06, out=(0, 0, 1), back=True)
                b.beam((xa, 2.0, zm0 + 0.45), (xb, 2.0, zm0 + 0.45), 0.07, 0.06, out=(0, 0, 1), back=True)
                x = xa + 0.1
                while x < xb - 0.05:
                    b.cyl((x, 1.55, zm0 + 0.11), (x, 2.0, zm0 + 0.47), 0.018, sides=4, mat="plank", caps=(False, False))
                    x += 0.2
                b.face([(xa + 0.1, 1.6, zm0 + 0.1), (xb - 0.1, 1.6, zm0 + 0.1), (xb - 0.1, 1.98, zm0 + 0.4), (xa + 0.1, 1.98, zm0 + 0.4)], "straw", grime=0.75)
        for i, x in enumerate((-4.9, -2.2, 0.5, 2.9)):
            heap(b, x, -0.9 + 0.2 * (i % 2), 0.9, 0.8, 0.14, mat="straw", n=6, grime=0.75, tone=0.4)
        # tack corner: a saddle on a trestle, horse collar and harness on the wall, a bucket
        xa = x0 + 10.75
        for x in (xa + 0.15, xa + 1.0):
            b.beam((x, -0.1, -1.4), (x + 0.03, 0.85, -1.4), 0.08, 0.5, out=(0, 0, 1), back=True) if b.lod == 0 else None
        b.cyl((xa, 0.9, -1.15), (xa + 1.2, 0.9, -1.15), 0.1, sides=6, mat="beam")
        b.cyl((xa + 0.3, 0.98, -1.15), (xa + 0.9, 0.98, -1.15), 0.2, 0.17, 8, "linen", tone=0.15, arc=(-110, 110), side=(0, 1, 0))
        barrel(b, xa + 1.35, 0.6, 0.27, 0.6)
        if b.lod == 0:
            zz = z0 + t + 0.06
            for x, y, r in ((xa + 0.2, 1.75, 0.24), (xa + 0.85, 1.85, 0.17), (xa + 1.45, 1.6, 0.2)):
                ring(b, (x, y, zz), r, (0, 0, 1), 0.028, "boards" if r > 0.2 else "iron", 10)
                b.box((x - 0.02, y + r - 0.01, zz - 0.06), (x + 0.02, y + r + 0.05, zz + 0.03), "iron")
    roof = gable_roof(b, x1 - x0, z1 - z0, H + 0.08, pitch=40, mat="shingle", sag=0.09, moss=0.55, over=0.5, under=-1,
                      rafters=False)
    for w, end in ((rt, 1), (lf, -1)):
        w.panel(H, roof.top_of_gable(end), "boards", clips=roof.gable_clips(end=end), step=1.2, tone=0.45)
        if True:
            inner = b.wall((w.pt(w.L, 0, -t).x, w.pt(w.L, 0, -t).z), (w.pt(0, 0, -t).x, w.pt(0, 0, -t).z))
            inner.panel(H, roof.top_of_gable(end), "boards", clips=roof.gable_clips(end=end), grime=0.5, step=1.2)
        for k in (1, 2, 3, 4, 5):
            u = w.L * k / 6
            w.post(u, H, H + roof.tan * min(u, w.L - u), 0.08, d=0.025, mat="boards", major=False, segs=1)
    if b.lod == 0:
        for x in xs[1:5]:
            b.beam((x, H + 0.1, z0), (x, H + 0.1, z1 - 0.1), 0.14, 0.15, out=(1, 0, 0), back=True)
    b.col_box(x0 - 0.08, x1 + 0.08, -0.6, 0.95, z0 - 0.08, z0 + t + 0.55)
    b.col_tri((x0 - 0.1, z0 + t), (x0 - 0.1, z1), (x0 + 0.18, z0 + t), -0.6, H)
    b.col_tri((x1 + 0.1, z1), (x1 + 0.1, z0 + t), (x1 - 0.18, z0 + t), -0.6, H)


def shed(b):
    x0, x1, z0, z1 = -1.7, 1.7, -1.4, 1.35
    Hf, Hb = 2.32, 1.82
    walls = rect(b, x0, x1, z0, z1)
    front, right, back, left = walls
    du = 1.25
    door = Opening(du - 0.46, du + 0.46, 0.08, 1.93)
    tan = (Hf - Hb) / (z1 - z0)
    front.panel(-0.6, Hf, "boards", [door], eaves=Hf)
    back.panel(-0.6, Hb, "boards", eaves=Hb, tone=0.4)
    right.panel(-0.6, Hf, "boards", clips=[(tan, 1, Hf)], step=0.9, tone=0.46)
    left.panel(-0.6, Hf, "boards", clips=[(-tan, 1, Hb)], step=0.9, tone=0.55)
    front.reveal(door, 0.1)
    if b.lod == 2:
        front.poly([(door.u0, 0.08), (door.u1, 0.08), (door.u1, 1.93), (door.u0, 1.93)], "boards", 0.015, tone=0.3)
    else:
        front.poly([(door.u0, 0.08), (door.u1, 0.08), (door.u1, 1.93), (door.u0, 1.93)], "boards", -0.09, grime=0.25)
        front.leaf(door.u0 + 0.012, door.u1 - 0.012, 0.1, 1.91, -0.05, tone=0.62)
        front.brace((door.u0 + 0.08, 0.45), (door.u1 - 0.08, 1.55), 0.08, n=-0.02, d=0.02)
        if b.lod == 0:
            for y in (0.42, 1.58):
                b.beam(front.pt(door.u0, y, 0.006), front.pt(door.u0 + 0.6, y, 0.006), 0.045, 0.012, out=front.n, mat="iron", chamfer=0.003)
            ring(b, front.pt(door.u1 - 0.14, 1.05, 0.02), 0.05, front.n, 0.009)
    for u in (door.u0 - 0.06, door.u1 + 0.06):
        front.post(u, -0.05, 1.96, 0.11, d=0.045)
    front.rail(2.02, door.u0 - 0.14, door.u1 + 0.14, 0.12, d=0.05)
    for w, h0, h1 in ((front, Hf, Hf), (right, Hf, Hb), (back, Hb, Hb), (left, Hb, Hf)):
        w.post(0.04, -0.6, h0, 0.12, d=0.042)
        w.post(w.L - 0.04, -0.6, h1, 0.12, d=0.042)
        w.brace((0, h0 - 0.06), (w.L, h1 - 0.06), 0.11, d=0.036, major=True)
        w.rail(0.16, -0.02, w.L + 0.02, 0.14, d=0.032) if w is not front else None
        if b.lod == 0:
            u = 0.45
            while u < w.L - 0.2:
                if not (w is front and door.u0 - 0.15 < u < door.u1 + 0.15):
                    h = h0 + (h1 - h0) * u / w.L
                    w.post(u, -0.05, h - 0.12, 0.05, d=0.018, mat="boards", major=False, segs=1, ends=(False, False), chamfer=0.005)
                u += 0.45
    za, zb = z1 + 0.42, z0 - 0.3
    ya, yb = Hf + 0.42 * tan + 0.07, Hb - 0.3 * tan + 0.07
    rows = []
    for f in (0, 0.33, 0.66, 1):
        z, y = zb + (za - zb) * f, yb + (ya - yb) * f
        rows.append(((x1 + 0.24, y, z), (x0 - 0.24, y, z)))  # seen from behind
    slope(b, rows, "shingle", 0.09, 0.075, 0.06, under=-1, verges=(True, True), moss=0.9, top_edge=True)
    if b.lod < 2:
        b.beam((x1 + 0.24, ya - 0.11, za - 0.01), (x0 - 0.24, ya - 0.11, za - 0.01), 0.1, 0.03, out=(0, 0, 1), back=True, segs=4, wobble=0.015)
        firewood(b, x1 + 0.1, x1 + 0.52, -1.0, -0.1, 0.95, 0.09)
        if b.lod == 0:
            wheel(b, (x0 - 0.13, 0.5, 0.35), 0.52)
        barrel(b, x1 - 0.42, z1 + 0.36, 0.26, 0.7)
    b.col_box(x0 - 0.05, x1 + 0.05, -0.6, 2.25, z0 - 0.05, z1 + 0.05)


def coop(b):
    x0, x1, z0, z1 = -0.9, 0.9, -0.7, 0.55
    f, Hf, Hb = 0.45, 1.3, 1.08
    tan = (Hf - Hb) / (z1 - z0)
    walls = rect(b, x0, x1, z0, z1)
    front, right, back, left = walls
    hole = Opening(1.15, 1.47, f + 0.04, f + 0.38)
    b.face([(x0, f, z0), (x1, f, z0), (x1, f, z1), (x0, f, z1)], "boards", grime=0.4)
    front.panel(f, Hf, "boards", [hole], step=3)
    back.panel(f, Hb, "boards", tone=0.4, step=3)
    right.panel(f, Hf, "boards", clips=[(tan, 1, Hf)], step=3)
    left.panel(f, Hf, "boards", clips=[(-tan, 1, Hb)], step=3, tone=0.56)
    if b.lod < 2:
        front.poly([(hole.u0, hole.y0), (hole.u1, hole.y0), (hole.u1, hole.y1), (hole.u0, hole.y1)], "boards", -0.08, grime=0.2)
        front.reveal(hole, 0.08)
    for x in (x0 + 0.05, x1 - 0.05):
        for z, h in ((z0 + 0.05, Hb), (z1 - 0.05, Hf)):
            sx, sz = math.copysign(0.02, x), math.copysign(0.02, z)
            b.beam((x + sx, -0.6, z + sz - 0.035), (x + sx, h - 0.03, z + sz - 0.035), 0.09, 0.07, out=(0, 0, 1), back=True, major=True, segs=1, chamfer=0.01)
    for w, h0, h1 in ((front, Hf, Hf), (right, Hf, Hb), (back, Hb, Hb), (left, Hb, Hf)):
        w.rail(f + 0.03, -0.01, w.L + 0.01, 0.07, d=0.024, segs=1)
        w.brace((0, h0 - 0.035), (w.L, h1 - 0.035), 0.06, d=0.02)
        if b.lod == 0:
            u = 0.3
            while u < w.L - 0.1:
                if not (w is front and hole.u0 - 0.08 < u < hole.u1 + 0.08):
                    w.post(u, f + 0.05, h0 + (h1 - h0) * u / w.L - 0.06, 0.03, d=0.012, mat="boards", major=False, segs=1, ends=(False, False), chamfer=0.004)
                u += 0.3
    za, zb = z1 + 0.18, z0 - 0.14
    ya, yb = Hf + 0.18 * tan + 0.028, Hb - 0.14 * tan + 0.028
    rows = []
    for k in (0, 1):
        z, y = zb + (za - zb) * k, yb + (ya - yb) * k
        rows.append(((x1 + 0.14, y, z), (x0 - 0.14, y, z)))
    slope(b, rows, "shingle", 0.045, 0.012, 0.012, under=-1, moss=0.6, columns={0: 5, 1: 2, 2: 1}[b.lod], top_edge=True)
    # ramp with battens
    xa, xb = x0 + 1.17, x0 + 1.45
    b.beam(((xa + xb) / 2, f + 0.01, z1 + 0.02), ((xa + xb) / 2, -0.02, z1 + 0.82), xb - xa, 0.025, out=(0, 1, 0.55), mat="plank", back=True)
    if b.lod == 0:
        for k in range(1, 6):
            t = k / 6
            y, z = f + 0.035 - (f + 0.02) * t, z1 + 0.02 + 0.8 * t
            b.beam((xa, y, z), (xb, y, z), 0.035, 0.018, out=(0, 1, 0.55), mat="beam", back=True, chamfer=0.004)
        if b.hewn:
            for _ in range(150):
                p = V((-0.45 + b.rng.gauss(0, 0.17), 0.008, z1 + 0.17 + b.rng.gauss(0, 0.1)))
                a = b.rng.uniform(0, math.tau)
                spike(b, p, p + V((math.cos(a) * 0.1, b.rng.uniform(-0.004, 0.025), math.sin(a) * 0.1)), UP, 0.0035, "straw",
                      tone=b.tone(0.2, 0.55))
        else:
            heap(b, -0.45, z1 + 0.15, 0.32, 0.22, 0.09, n=5)
    b.col_box(x0, x1, -0.6, Hb + 0.1, z0, z1)


KITS = dict(cottage_a=cottage_a, cottage_b=cottage_b, cottage_c=cottage_c, cottage_d=cottage_d, farmhouse=farmhouse, inn=inn,
            barn_a=barn_a, barn_b=barn_b, stable=stable, shed=shed, coop=coop)

def close_up(fn):
    """These are stood next to: build the nearest level by hand."""
    def build(b):
        b.hewn = True
        fn(b)
    return build


if __name__ == "__main__":
    for name in sys.argv[1:] or KITS:
        build_kit(name, close_up(KITS[name]))
