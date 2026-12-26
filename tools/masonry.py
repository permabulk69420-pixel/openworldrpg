"""Dressed stone: pointed windows and doorways, buttresses, plinths, copings, and out of them the church in the walled town and
the lord's keep. hill_kits.py builds them; where they stand is in hill.py.
"""

import math

from houses import Door, Opening, Win, frame, gable_timbers, openings, rect
from timber import V, chimney, clip, gable_roof

TAU = math.tau
GLASS = ((0.004, 0.754), (0.254, 0.754))  # the leaded panes in the painted sheet: dark, and with a light behind them


def face(b, pts, mat, want, **k):
    import hill_kits

    keep = [i for i, p in enumerate(pts) if (V(p) - V(pts[i - 1])).length > 1e-4]
    if len(keep) < 3:
        return
    if len(keep) < len(pts):
        pts = [pts[i] for i in keep]
        k = {key: [v[i] for i in keep] if isinstance(v, list) else v for key, v in k.items()}
    hill_kits.look(b, pts, mat, want, **k)


def dirt(pts):
    import hill_kits

    w = [hill_kits.damp(p) for p in pts]
    return dict(grime=[r for r, _ in w], moss=[g for _, g in w])


# --- shapes on a wall: `q` is the wall, u along it, y up and n out of it ---------------------


def climb(half, k=1.0):
    """How far a pointed arch rises above where it springs. k is 0.5 for a round one and 1 for one of equal sides."""
    r = 2 * half * k
    return math.sqrt(max(r * r - (r - half) ** 2, 0))


def pointed(half, spring, n, k=1.0):
    """Along such an arch from the left foot over the top to the right one."""
    r = 2 * half * k
    a = math.acos(max(-1, min(1, (half - r) / r)))
    left = [(r - half + r * math.cos(math.pi + (a - math.pi) * i / n), spring + r * math.sin(math.pi + (a - math.pi) * i / n)) for i in range(n + 1)]
    left[0], left[-1] = (-half, spring), (0.0, spring + climb(half, k))
    return left + [(-x, y) for x, y in left[-2::-1]]


def under(half, spring, k, x):
    """How high the arch is over x."""
    r = 2 * half * k
    return spring + math.sqrt(max(r * r - (abs(x) + r - half) ** 2, 0))


def hole(u, sill, w, h):
    return Opening(u - w / 2, u + w / 2, sill, sill + h)


def slab(b, q, u0, u1, y0, y1, n0, n1, mat="ashlar", skip=(), tone=None, **k):
    """A block on a wall. skip: any of 'top', 'under', 'start', 'end', 'front'."""
    p, t, off = q.pt, b.tone(0.1, 0.54) if tone is None else tone, b.off()
    n, a = V(q.n), V(p(1, 0, 0)) - V(p(0, 0, 0))
    k.setdefault("grime", 0.92)
    for name, pts, want in (("front", [p(u0, y0, n1), p(u1, y0, n1), p(u1, y1, n1), p(u0, y1, n1)], n), ("top", [p(u0, y1, n1), p(u1, y1, n1), p(u1, y1, n0), p(u0, y1, n0)], (0, 1, 0)),
                            ("under", [p(u0, y0, n0), p(u1, y0, n0), p(u1, y0, n1), p(u0, y0, n1)], (0, -1, 0)), ("start", [p(u0, y0, n0), p(u0, y0, n1), p(u0, y1, n1), p(u0, y1, n0)], -a), ("end", [p(u1, y0, n1), p(u1, y0, n0), p(u1, y1, n0), p(u1, y1, n1)], a)):
        if name not in skip:
            face(b, pts, mat, want, tone=t - (0.10 if name == "under" else 0), uvoff=off, **(k if name != "under" else {**k, "grime": 0.6}))


def bar(b, q, u, line, wide, n0, n1, mat="ashlar", tone=0.56):
    """A rib of stone along a line of points (x, y) round u."""
    p = lambda x, y, n: q.pt(u + x, y, n)
    for (ax, ay), (cx, cy) in zip(line, line[1:]):
        l = math.hypot(cx - ax, cy - ay)
        if l < 1e-4:
            continue
        ox, oy = -(cy - ay) / l * wide / 2, (cx - ax) / l * wide / 2
        face(b, [p(ax - ox, ay - oy, n1), p(cx - ox, cy - oy, n1), p(cx + ox, cy + oy, n1), p(ax + ox, ay + oy, n1)], mat, q.n, tone=tone)
        for s in (-1, 1):
            side = V(p(ax + s * ox, ay + s * oy, 0)) - V(p(ax, ay, 0))
            face(b, [p(ax + s * ox, ay + s * oy, n0), p(cx + s * ox, cy + s * oy, n0), p(cx + s * ox, cy + s * oy, n1), p(ax + s * ox, ay + s * oy, n1)], mat, side, tone=tone - 0.06, grime=0.8)


def lined(b, q, u, a, c, na, nc, mat, want=None, tone=0.5, grime=0.9):
    """Faces between two lines with as many points: `a` lies na out of the wall and `c` nc."""
    p = lambda e, n: q.pt(u + e[0], e[1], n)
    mid = V(q.pt(u, sum(y for _, y in a) / len(a), 0))
    off = b.off()
    for i in range(len(a) - 1):
        pts = [p(a[i], na), p(a[i + 1], na), p(c[i + 1], nc), p(c[i], nc)]
        w = want or (mid - (V(pts[0]) + V(pts[1])) / 2 + V(q.n) * 0.2)
        face(b, pts, mat, w, tone=tone, grime=grime, uvoff=off)


def glazing(b, q, u, outline, n, lit, cols, rows):
    """Leaded glass that fills an outline (which goes over the top from left to right)."""
    x0, x1 = min(x for x, _ in outline), max(x for x, _ in outline)
    y0, y1 = min(y for _, y in outline), max(y for _, y in outline)
    s, t = GLASS[1 if lit else 0]
    edges = list(zip(outline, outline[1:]))
    for i in range(cols):
        for j in range(rows):
            a, c, e, f = x0 + (x1 - x0) * i / cols, x0 + (x1 - x0) * (i + 1) / cols, y0 + (y1 - y0) * j / rows, y0 + (y1 - y0) * (j + 1) / rows
            g = [(a, e), (c, e), (c, f), (a, f)]
            for (px, py), (rx, ry) in edges:
                # What lies to the right of each edge stays.
                g = clip(g, -(ry - py), rx - px, -(ry - py) * px + (rx - px) * py) if g else g
            if len(g) < 3:
                continue
            uv = [(s + 0.242 * (x - a) / (c - a), t + 0.242 * (y - e) / (f - e)) for x, y in g]
            face(b, [q.pt(u + x, y, n) for x, y in g], "painted", q.n, uv=uv, tone=b.tone(0.1, 0.55), glow=1.0 if lit else 0.0)


def ring_of(b, q, u, line, wide, n0, n1, tone=0.57, vary=True):
    """Dressed stones along the outside of a line, one by one."""
    p = lambda e, n: q.pt(u + e[0], e[1], n)
    mid = (0.0, line[0][1])
    outer = []
    for i, (x, y) in enumerate(line):
        a, c = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
        l = math.hypot(c[0] - a[0], c[1] - a[1])
        o = (-(c[1] - a[1]) / l, (c[0] - a[0]) / l)
        outer.append(o)
    for i in range(len(line) - 1):
        w = wide * (1.25 if vary and i % 2 == 0 else 1.0)
        a, c = line[i], line[i + 1]
        e, f = (a[0] + outer[i][0] * w, a[1] + outer[i][1] * w), (c[0] + outer[i + 1][0] * w, c[1] + outer[i + 1][1] * w)
        t, off = b.tone(0.10, tone), b.off()
        face(b, [p(a, n1), p(c, n1), p(f, n1), p(e, n1)], "ashlar", q.n, tone=t, grime=0.95, uvoff=off)
        away = V(p(e, 0)) + V(p(f, 0)) - V(p(a, 0)) - V(p(c, 0))
        face(b, [p(e, n1), p(f, n1), p(f, n0), p(e, n0)], "ashlar", away, tone=t - 0.05, grime=0.85, uvoff=off)
        if vary:
            for m, g in ((a, e), (c, f)):
                k = V(p(c, 0)) - V(p(a, 0))
                face(b, [p(m, n0), p(m, n1), p(g, n1), p(g, n0)], "ashlar", k if m is c else -k, tone=t - 0.05, grime=0.8, uvoff=off)


def lancet(b, q, u, sill, w, h, lit=False, lights=2, k=1.0, deep=0.34, hood=True, louvres=False):
    """A pointed window, h from its sill to its tip. The wall's panel needs hole(u, sill, w, h)."""
    half = w / 2
    spring = sill + h - climb(half, k)
    n = (7, 4, 3)[b.lod]
    over = pointed(half, spring, n, k)
    line = [(-half, sill)] + over + [(half, sill)]
    if b.lod == 2:
        if louvres:
            face(b, [q.pt(u + x, y, 0.02) for x, y in line], "coal", q.n, tone=0.1, grime=0.4)
        else:
            glazing(b, q, u, line, 0.02, lit, 1, max(1, round(h / 1.2)))
        return
    p = lambda x, y, d: q.pt(u + x, y, d)
    # What the arch leaves of the hole.
    for i in range(len(over) - 1):
        a, c = over[i], over[i + 1]
        s = -1 if a[0] + c[0] < 0 else 1
        pts = [p(s * half, sill + h, 0), p(*a, 0), p(*c, 0)]
        face(b, pts, q_mat(q), q.n, tone=0.5, grime=0.92)
    small = half - 0.11
    within = [(-small, sill + 0.12)] + pointed(small, spring, n, k) + [(small, sill + 0.12)]
    lined(b, q, u, line, within, 0.0, -deep, "ashlar", tone=0.5, grime=0.78)
    face(b, [p(-half, sill, 0), p(half, sill, 0), p(small, sill + 0.12, -deep), p(-small, sill + 0.12, -deep)], "ashlar", V(q.n) + V((0, 1, 0)), tone=0.55, moss=0.12)
    if louvres:
        face(b, [p(x, y, -deep) for x, y in within], "coal", q.n, tone=0.05, grime=0.3)
        y = sill + 0.22
        while y < sill + h - 0.3:
            r = min(small, small if y < spring else max(0.05, _across(small, spring, k, y)))
            face(b, [p(-r, y, -0.06), p(r, y, -0.06), p(r, y + 0.20, -deep + 0.03), p(-r, y + 0.20, -deep + 0.03)], "boards", V(q.n) + V((0, 1, 0)), tone=b.tone(0.2, 0.42), grime=0.85)
            face(b, [p(-r, y - 0.03, -0.06), p(r, y - 0.03, -0.06), p(r, y, -0.06), p(-r, y, -0.06)], "boards", q.n, tone=0.4)
            y += 0.27
    else:
        glazing(b, q, u, within, -deep, lit, lights, max(1, round((h - 0.12) / 0.95)))
    if b.lod == 0:
        d0, d1 = -deep, -deep + 0.12
        if not louvres:
            r = 2 * small * k
            for j in range(1, lights):
                x = -small + 2 * small * j / lights
                bar(b, q, u, [(x, sill + 0.12), (x, spring)], 0.085, d0, d1)
                # The ribs go on from it with the same bend, to both sides, till they meet the window's own arch.
                for s in (-1, 1):
                    arc = [(x + s * (e + small), y) for e, y in pointed(small, spring, 20, k)]
                    met = next((i for i, (e, y) in enumerate(arc) if i and (abs(e) >= small or y >= under(small, spring, k, e))), len(arc) - 1)
                    bar(b, q, u, arc[: met + 1 : max(1, met // 5)] + [arc[met]], 0.07, d0, d1 - 0.004 * (1 + (s > 0)))
            if h > 3.4:
                y = sill + 0.12 + (spring - sill) * 0.52
                bar(b, q, u, [(-small, y), (small, y)], 0.08, d0, d1 - 0.01)
        steps = max(2, round((spring - sill) / 0.42))
        jamb = [(-half, sill + (spring - sill) * i / steps) for i in range(steps)]
        ring_of(b, q, u, jamb + over + [(-x, y) for x, y in jamb[::-1]], 0.17, 0.0, 0.035)
        if hood:
            grown = pointed(half + 0.23, spring, n, k)
            low = [(-half - 0.23, spring - 0.22)] + grown + [(half + 0.23, spring - 0.22)]
            ring_of(b, q, u, low, 0.10, 0.0, 0.12, tone=0.6, vary=False)
            lined(b, q, u, low, low, 0.0, 0.12, "ashlar", tone=0.45, grime=0.6)
            for s in (-1, 1):
                slab(b, q, u + s * (half + 0.28) - 0.08, u + s * (half + 0.28) + 0.08, spring - 0.36, spring - 0.20, 0.0, 0.15, tone=0.58)
    e = half + 0.16
    p0 = sill - 0.17
    face(b, [p(-e, sill - 0.05, 0.13), p(e, sill - 0.05, 0.13), p(e, sill + 0.01, 0), p(-e, sill + 0.01, 0)], "ashlar", (0, 1, 0), tone=0.6, moss=0.12)
    slab(b, q, u - e, u + e, p0, sill - 0.05, 0.0, 0.13, skip=("top",), tone=0.58)


def _across(half, spring, k, y):
    r = 2 * half * k
    return math.sqrt(max(r * r - (y - spring) ** 2, 0)) - r + half


def q_mat(q):
    return getattr(q, "stuff", "ashlar")


def rose(b, q, u, y, r, lit=True, petals=8):
    """A round window with petals. The panel needs hole(u, y - r, 2 r, 2 r)."""
    n = (24, 12, 8)[b.lod]
    turn = lambda rr, m=n: [(-math.cos(TAU * i / m) * rr, y + math.sin(TAU * i / m) * rr) for i in range(m + 1)]
    p = lambda x, h, d: q.pt(u + x, h, d)
    s, t = GLASS[1 if lit else 0]
    e = turn(r)
    if b.lod < 2:
        for i in range(n):
            a, c = e[i], e[i + 1]
            mx, my = (a[0] + c[0]) / 2, (a[1] + c[1]) / 2 - y
            face(b, [p(math.copysign(r, mx), y + math.copysign(r, my), 0), p(*a, 0), p(*c, 0)], q_mat(q), q.n, tone=0.5, grime=0.92)
    deep, small = (0.0, r) if b.lod == 2 else (0.36, r - 0.12)
    f = turn(small)
    if b.lod < 2:
        for i in range(n):
            m = ((e[i][0] + e[i + 1][0]) / 2, (e[i][1] + e[i + 1][1]) / 2)
            face(b, [p(*e[i], 0), p(*e[i + 1], 0), p(*f[i + 1], -deep), p(*f[i], -deep)], "ashlar", V(p(0, y, 0)) - V(p(*m, 0)) + V(q.n) * 0.2, tone=0.5, grime=0.78)
    d = 0.02 if b.lod == 2 else -deep
    for i in range(n):
        a, c = f[i], f[i + 1]
        pts = [(0.0, y), a, c]
        face(b, [p(*o, d) for o in pts], "painted", q.n, uv=[(s + 0.121 + 0.12 * o[0] / small, t + 0.121 + 0.12 * (o[1] - y) / small) for o in pts], tone=0.6, glow=1.0 if lit else 0.0)
    if b.lod:
        return
    d0, d1 = -deep, -deep + 0.13
    bar(b, q, u, turn(small * 0.30, 14), 0.07, d0, d1)
    for i in range(petals):
        a = TAU * (i + 0.5) / petals
        bar(b, q, u, [(math.cos(a) * small * 0.30, y + math.sin(a) * small * 0.30), (math.cos(a) * small * 0.72, y + math.sin(a) * small * 0.72)], 0.065, d0, d1)
        # A round head to each petal.
        a = TAU * i / petals
        c, w = small * 0.72, small * 0.72 * math.sin(math.pi / petals)
        head = []
        for j in range(7):
            g = a - math.pi / 2 + math.pi * j / 6
            head.append((math.cos(a) * c * math.cos(math.pi / petals) + math.cos(g) * w, y + math.sin(a) * c * math.cos(math.pi / petals) + math.sin(g) * w))
        bar(b, q, u, head, 0.055, d0, d1)
    ring_of(b, q, u, turn(r), 0.20, 0.0, 0.05)
    ring_of(b, q, u, turn(r + 0.26), 0.09, 0.0, 0.13, tone=0.6, vary=False)


def buttress(b, q, u, w, y0, steps, mat="ashlar"):
    """It gets thinner upwards. steps: how deep, and how high that part goes, its sloping top included."""
    p, a = q.pt, V(q.pt(1, 0, 0)) - V(q.pt(0, 0, 0))
    y = y0
    if b.lod == 2:
        steps = [(steps[0][0] * 0.8, steps[-1][1])]
    for i, (d, top) in enumerate(steps):
        nxt = steps[i + 1][0] if i + 1 < len(steps) else 0.0
        e = top - (d - nxt) * 1.35
        t, off = b.tone(0.08, 0.53), b.off()
        pts = [p(u - w / 2, y, d), p(u + w / 2, y, d), p(u + w / 2, e, d), p(u - w / 2, e, d)]
        face(b, pts, mat, q.n, tone=t, uvoff=off, **dirt(pts))
        for s in (-1, 1):
            x = u + s * w / 2
            pts = [p(x, y, 0), p(x, y, d), p(x, e, d), p(x, top, nxt), p(x, top, 0)]
            face(b, pts, mat, a * s, tone=t - 0.04, uvoff=off, **dirt(pts))
        g = 0.05 if b.lod == 0 else 0.0
        face(b, [p(u - w / 2 - g, e - 0.02, d + g), p(u + w / 2 + g, e - 0.02, d + g), p(u + w / 2 + g, top, nxt), p(u - w / 2 - g, top, nxt)], "ashlar", V(q.n) + V((0, 1, 0)), tone=0.6, moss=0.18)
        if g:
            slab(b, q, u - w / 2 - g, u + w / 2 + g, e - 0.13, e - 0.02, 0.0, d + g, skip=("top",), tone=0.58)
        y = top


def stretches(length, gaps, lo, hi):
    """What is left of a wall's length between the gaps."""
    out, at = [], lo
    for a, c in sorted(gaps):
        if a > at:
            out.append((at, a))
        at = max(at, c)
    if hi > at:
        out.append((at, hi))
    return out


def skirt(b, walls, y0, y1, out, gaps=((), (), (), ()), slant=None, mat="ashlar", under_=False, tone=0.53):
    """A plinth or a string course round a building: it stands `out` and slopes back to the wall at y1."""
    slant = out * 1.1 if slant is None else slant
    for q, miss in zip(walls, gaps):
        if q is None:
            continue
        a_ = V(q.pt(1, 0, 0)) - V(q.pt(0, 0, 0))
        for a, c in stretches(q.L, miss, -out, q.L + out):
            i0, i1 = a if a > -out + 1e-6 else 0.0, c if c < q.L + out - 1e-6 else q.L
            k = max(1, round((c - a) / 2.6)) if b.lod == 0 else 1
            t, off = b.tone(0.05, tone), b.off()
            for j in range(k):
                f, g = a + (c - a) * j / k, a + (c - a) * (j + 1) / k
                F, G = i0 + (i1 - i0) * j / k, i0 + (i1 - i0) * (j + 1) / k
                pts = [q.pt(f, y0, out), q.pt(g, y0, out), q.pt(g, y1 - slant, out), q.pt(f, y1 - slant, out)]
                face(b, pts, mat, q.n, tone=t, uvoff=off, **dirt(pts))
                pts = [q.pt(f, y1 - slant, out), q.pt(g, y1 - slant, out), q.pt(G, y1, 0.0), q.pt(F, y1, 0.0)]
                face(b, pts, mat, V(q.n) + V((0, 1, 0)), tone=t + 0.05, uvoff=off, **dirt(pts))
                if under_:
                    face(b, [q.pt(f, y0, out), q.pt(g, y0, out), q.pt(G, y0, 0.0), q.pt(F, y0, 0.0)], mat, (0, -1, 0), tone=t - 0.1, grime=0.55)
            for x, s, there in ((a, -1, a > -out + 1e-6), (c, 1, c < q.L + out - 1e-6)):
                if there:
                    face(b, [q.pt(x, y0, 0), q.pt(x, y0, out), q.pt(x, y1 - slant, out), q.pt(x, y1, 0)], mat, a_ * s, tone=t)


def band(b, walls, y, out=0.12, high=0.24, gaps=((), (), (), ())):
    if b.lod < 2:
        skirt(b, walls, y, y + high, out, gaps, under_=True, tone=0.58)


def corbels(b, q, y, every, out, high=0.30, wide=0.20, steps=1, u0=0.0, u1=None):
    """Stones under an eave or a parapet, in a row."""
    if b.lod:
        return
    u1 = q.L if u1 is None else u1
    k = max(2, round((u1 - u0) / every))
    for i in range(k):
        u = u0 + (u1 - u0) * (i + 0.5) / k
        t = b.tone(0.12, 0.55)
        for s in range(steps):
            top = y - high * s
            slab(b, q, u - wide / 2, u + wide / 2, top - high, top, 0.0, out * (steps - s) / steps, skip=("top",), tone=t, grime=0.8)


def quoins(b, q0, q1, y0, y1, long=0.62, short=0.34, out=0.035):
    """Big stones up a corner: q0 ends there and q1 begins there."""
    if b.lod == 2:
        return
    y, i = y0, 0
    high = 0.42 if b.lod == 0 else 1.1
    while y < y1 - 0.1:
        a, c = (long, short) if i % 2 else (short, long)
        t, h = b.tone(0.14, 0.57), min(high, y1 - y) - 0.025
        slab(b, q0, q0.L - a, q0.L + out, y, y + h, 0.0, out, skip=("end",), tone=t)
        slab(b, q1, -out, c, y, y + h, 0.0, out, skip=("start",), tone=t)
        y, i = y + high, i + 1


def coping(b, q, D, H, tan, rise=0.62, thick=0.42, cross=True):
    """A gable that goes up past the roof, with a coping on it. q is the gable's wall, u from one eave to the other."""
    p = lambda u, y, n: q.pt(u, y, n)
    foot, tip = -0.16, D / 2
    y = lambda u: H + min(u, D - u) * tan
    up = lambda u: y(u) + rise
    a_ = V(q.pt(1, 0, 0)) - V(q.pt(0, 0, 0))
    k = 6 if b.lod == 0 else 1
    for s in (0, 1):
        at = lambda f: (foot + (tip - foot) * f) if s == 0 else D - (foot + (tip - foot) * f)
        for i in range(k):
            u, w = at(i / k), at((i + 1) / k)
            t, off = b.tone(0.08, 0.55), b.off()
            face(b, [p(u, y(u) - 0.25, 0.03), p(w, y(w) - 0.25, 0.03), p(w, up(w), 0.03), p(u, up(u), 0.03)], "ashlar", q.n, tone=t, uvoff=off)
            face(b, [p(u, y(u) - 0.25, -thick), p(w, y(w) - 0.25, -thick), p(w, up(w), -thick), p(u, up(u), -thick)], "ashlar", -V(q.n), tone=t, uvoff=off, grime=0.8)
            # The coping: a slab a little wider than the wall under it.
            g, h = 0.09, 0.13
            top = V((0, 1, 0)) - a_ * (tan if s == 0 else -tan)
            face(b, [p(u, up(u) + h, 0.03 + g), p(w, up(w) + h, 0.03 + g), p(w, up(w) + h, -thick - g), p(u, up(u) + h, -thick - g)], "ashlar", top, tone=t + 0.05, moss=0.12)
            for n, o in ((0.03 + g, 1), (-thick - g, -1)):
                face(b, [p(u, up(u), n), p(w, up(w), n), p(w, up(w) + h, n), p(u, up(u) + h, n)], "ashlar", V(q.n) * o, tone=t)
                if b.lod == 0:
                    face(b, [p(u, up(u), n), p(w, up(w), n), p(w, up(w), n - o * g), p(u, up(u), n - o * g)], "ashlar", (0, -1, 0), tone=t - 0.1, grime=0.6)
        # A big stone at its foot.
        u = foot if s == 0 else D - foot
        lo, hi = sorted((u - (0.10 if s == 0 else -0.10), u + (0.42 if s == 0 else -0.42)))
        if b.lod < 2:
            slab(b, q, lo, hi, H - 0.55, H + rise - 0.05, -thick - 0.05, 0.12, tone=0.57)
            f = u - (0.10 if s == 0 else -0.10)
            face(b, [p(f, H - 0.55, -thick - 0.05), p(f, H - 0.55, 0.12), p(f, H + rise - 0.05, 0.12), p(f, H + rise - 0.05, -thick - 0.05)], "ashlar", a_ * (-1 if s == 0 else 1), tone=0.55)
    if b.lod < 2:
        u, t, m = D / 2, up(D / 2) + 0.12, -thick / 2 + 0.02
        slab(b, q, u - 0.20, u + 0.20, t - 0.20, t + 0.22, m - 0.20, m + 0.20, tone=0.58)
        back(b, q, u - 0.20, u + 0.20, t - 0.20, t + 0.22, m - 0.20)
        if cross:
            for lo, hi, e, f in ((u - 0.07, u + 0.07, t + 0.22, t + 1.25), (u - 0.34, u - 0.07, t + 0.74, t + 0.88), (u + 0.07, u + 0.34, t + 0.74, t + 0.88)):
                slab(b, q, lo, hi, e, f, m - 0.07, m + 0.07, tone=0.58)
                back(b, q, lo, hi, e, f, m - 0.07)


def back(b, q, u0, u1, y0, y1, n):
    face(b, [q.pt(u0, y0, n), q.pt(u1, y0, n), q.pt(u1, y1, n), q.pt(u0, y1, n)], "ashlar", -V(q.n), tone=0.52, grime=0.85)


def portal(b, q, u, half, spring, orders=3, k=1.0, deep=0.20, proud=0.60, y0=0.0, steps=2, tone=0.55):
    """A doorway in a little gabled front of its own, stepping inwards, with a small column in every step, and two leaves of
    oak. Returns how far it reaches to either side."""
    p = lambda x, y, n: q.pt(u + x, y, n)
    a_ = V(q.pt(1, 0, 0)) - V(q.pt(0, 0, 0))
    if b.lod:
        deep, orders = deep * orders, 1
        first = half + 0.2 * max(1, round(deep / 0.2))
    n = (8, 5, 3)[b.lod]
    widths = [half + 0.2 * (orders - i) for i in range(orders + 1)] if not b.lod else [first, half]
    wide = widths[0] + 0.36
    peak = spring + climb(widths[0], k) + 0.75
    slope = 1.15
    top = lambda x: peak - abs(x) * slope
    low = y0 - 0.6
    rim = lambda w: [(-w, y0)] + pointed(w, spring, n, k) + [(w, y0)]
    # The front, round the widest arch.
    over = pointed(widths[0], spring, n, k)
    off = b.off()
    for s in (-1, 1):
        pts = [p(s * wide, low, proud), p(s * widths[0], low, proud), p(s * widths[0], spring, proud), p(s * widths[0], top(widths[0]), proud), p(s * wide, top(wide), proud)]
        face(b, pts, "ashlar", q.n, tone=tone, uvoff=off, **dirt(pts))
        pts = [p(s * wide, low, 0), p(s * wide, low, proud), p(s * wide, top(wide), proud), p(s * wide, top(wide), 0)]
        face(b, pts, "ashlar", a_ * s, tone=tone - 0.04, uvoff=off, **dirt(pts))
    for a, c in zip(over, over[1:]):
        face(b, [p(*a, proud), p(*c, proud), p(c[0], top(c[0]), proud), p(a[0], top(a[0]), proud)], "ashlar", q.n, tone=tone, uvoff=off, grime=0.95)
    for i in range(orders):
        n0, n1 = proud - deep * i, proud - deep * (i + 1)
        lined(b, q, u, rim(widths[i]), rim(widths[i]), n0, n1, "ashlar", tone=tone - 0.03, grime=0.85)
        a, c = rim(widths[i]), rim(widths[i + 1])
        lined(b, q, u, a, c, n1, n1, "ashlar", want=q.n, tone=tone + 0.02, grime=0.88 - 0.06 * i)
        if b.lod == 0:
            for s in (-1, 1):
                x, d = s * (widths[i] - 0.095), n1 + 0.095
                b.cyl(p(x, y0 + 0.26, d), p(x, spring - 0.16, d), 0.062, sides=8, mat="ashlar", caps=(False, False), tone=0.6)
                for lo, hi, r in ((y0, y0 + 0.18, 0.105), (y0 + 0.18, y0 + 0.27, 0.082), (spring - 0.18, spring - 0.10, 0.080), (spring - 0.10, spring, 0.105)):
                    slab(b, q, u + x - r, u + x + r, lo, hi, d - 0.09, d + r, tone=0.6)
            # A roll that goes on over the arch from one column to the other.
            w = widths[i] - 0.095
            line = pointed(w, spring, n, k)
            for a, c in zip(line, line[1:]):
                b.cyl(p(*a, n1 + 0.095), p(*c, n1 + 0.095), 0.062, sides=8, mat="ashlar", caps=(False, False), tone=0.6)
    # The leaves.
    n1 = proud - deep * orders
    m = 10 if b.lod == 0 else 2
    for i in range(m):
        x0, x1 = -half + 2 * half * i / m, -half + 2 * half * (i + 1) / m
        d = n1 + 0.012 * ((i * 7) % 3) / 2 if b.lod == 0 else n1
        g = 0.006 if b.lod == 0 else 0.0
        mid = [(x, under(half, spring, k, x)) for x in ((x1, x0) if b.lod == 0 else (x1, (x0 + x1) / 2, x0))]
        face(b, [p(x0 + g, y0, d), p(x1 - g, y0, d)] + [p(x, y, d) for x, y in mid], "boards", q.n, tone=b.tone(0.25, 0.36), grime=0.85)
    if b.lod == 0:
        face(b, [p(x, y, n1 - 0.02) for x, y in rim(half)], "coal", q.n, tone=0.05, grime=0.3)
        for s in (-1, 1):
            for y in (y0 + 0.45, y0 + (spring - y0) * 0.62, spring + 0.05):
                bar(b, q, u, [(s * (half - 0.02), y), (s * 0.20, y)], 0.075, n1, n1 + 0.032, "iron", 0.42)
                bar(b, q, u, [(s * 0.26, y - 0.11), (s * 0.17, y), (s * 0.26, y + 0.11)], 0.035, n1, n1 + 0.030, "iron", 0.42)
        bar(b, q, u, [(0, y0), (0, spring + climb(half, k) - 0.02)], 0.05, n1, n1 + 0.035, "boards", 0.3)
        from timber import ring

        for s in (-1, 1):
            ring(b, p(s * 0.17, y0 + 1.12, n1 + 0.05), 0.075, q.n, 0.012)
    # The slabs on its gable.
    if b.lod < 2:
        for s in (-1, 1):
            e = wide + 0.14
            A, C = (s * e, top(e)), (0.0, top(0) + 0.0)
            h, g = 0.15, 0.10
            up = V((0, 1, 0)) + a_ * s * slope
            face(b, [p(A[0], A[1] + h, proud + g), p(C[0], C[1] + h, proud + g), p(C[0], C[1] + h, 0), p(A[0], A[1] + h, 0)], "ashlar", up, tone=0.6, moss=0.15)
            face(b, [p(*A, proud + g), p(*C, proud + g), p(C[0], C[1] + h, proud + g), p(A[0], A[1] + h, proud + g)], "ashlar", q.n, tone=0.6)
            face(b, [p(*A, proud + g), p(*C, proud + g), p(*C, 0), p(*A, 0)], "ashlar", -up, tone=0.45, grime=0.6)
            face(b, [p(*A, 0), p(*A, proud + g), p(A[0], A[1] + h, proud + g), p(A[0], A[1] + h, 0)], "ashlar", a_ * s, tone=0.56)
        slab(b, q, u - 0.11, u + 0.11, peak + 0.08, peak + 0.42, proud - 0.18, proud + 0.06, tone=0.6)
    for i in range(steps):
        d, y = 0.36 * (steps - i), y0 - 0.15 * (steps - i) + 0.0
        slab(b, q, u - wide - 0.05 - 0.12 * (steps - i), u + wide + 0.05 + 0.12 * (steps - i), low, y, 0.0, proud + d, skip=("under",), tone=b.tone(0.06, 0.5), grime=0.8)
    face(b, [p(-widths[0], y0, proud), p(widths[0], y0, proud), p(widths[0], y0, n1), p(-widths[0], y0, n1)], "ashlar", (0, 1, 0), tone=0.45, grime=0.7)
    face(b, [p(-widths[0], low, proud), p(widths[0], low, proud), p(widths[0], y0, proud), p(-widths[0], y0, proud)], "ashlar", q.n, tone=0.5, grime=0.7)
    return wide


def loop_hole(b, q, u, y, h=1.1):
    """A slit for a bow."""
    if b.lod == 2:
        return
    if b.lod == 0:
        slab(b, q, u - 0.25, u + 0.25, y - 0.16, y + h + 0.16, 0.0, 0.04, tone=b.tone(0.1, 0.57))
    n = 0.045
    for a, c, e, f in ((-0.055, 0.055, y, y + h), (-0.17, 0.17, y + h * 0.55, y + h * 0.55 + 0.10)):
        face(b, [q.pt(u + a, e, n), q.pt(u + c, e, n), q.pt(u + c, f, n), q.pt(u + a, f, n)], "coal", q.n, grime=0.3, tone=0.08)
        n += 0.002


def shell(b, x0, x1, z0, z1, y0, y1, mat, holes=((), (), (), ()), clips=((), (), (), ()), tops=None):
    ws = rect(b, x0, x1, z0, z1)
    for i, (q, h, c) in enumerate(zip(ws, holes, clips)):
        q.stuff = mat
        q.panel(y0, tops[i] if tops else y1, mat, list(h), list(c), step=2.4)
    return ws


# --- the church ----------------------------------------------------------------------------


def church_block(b):
    b.foot = False
    H, X, Z0, Z1 = 7.6, 4.5, -4.05, 10.45
    long, mid = Z1 - Z0, (Z0 + Z1) / 2
    with b.at(0, 0, mid, 90):
        roof = gable_roof(b, long, 2 * X, H, pitch=58, mat="tile", verge=0.0, over=0.34)
    bays = [2.10 + 3.42 * i for i in range(4)]
    w, h, sill = 1.45, 4.35, 1.95
    side = [hole(u, sill, w, h) for u in bays]
    other = [hole(long - u, sill, w, h) for u in bays]
    round_y, r = 8.55, 1.12
    peak = H + X * roof.tan
    ws = shell(b, -X, X, Z0, Z1, -3.0, H, "ashlar", ([hole(X, round_y - r, 2 * r, 2 * r)], side, (), other), (roof.gable_clips(end=-1), (), roof.gable_clips(end=1), ()), (peak + 0.05, H, peak + 0.05, H))
    front, right, rear, left = ws
    for i, u in enumerate(bays):
        lancet(b, right, u, sill, w, h, lit=i % 2 == 0)
        lancet(b, left, long - u, sill, w, h, lit=i % 2 == 1)
    for q in (right, left):
        for i in range(5):
            u = 0.40 + 3.425 * i
            buttress(b, q, u if q is right else long - u, 0.62, -3.0, [(1.05, 3.6), (0.62, 6.7)])
        corbels(b, q, H - 0.42, 0.62, 0.24, 0.24, 0.17)
    rose(b, front, X, round_y, r)
    reach = portal(b, front, X, 0.92, 2.15, orders=4, proud=0.95, y0=0.30)
    doorway = [(X - reach, X + reach)]
    for u in (0.42, 2 * X - 0.42):
        buttress(b, front, u, 0.72, -3.0, [(1.10, 4.2), (0.66, 8.0)])
    skirt(b, (front, right, None, left), -3.0, 0.85, 0.16, (doorway, (), (), ()))
    band(b, (front, right, None, left), 1.55, 0.10, 0.20, (doorway, (), (), ()))
    band(b, (front,), 6.75, 0.12, 0.22)
    if b.lod < 2:
        loop_hole(b, front, X, 11.35, 0.95)
    coping(b, front, 2 * X, H, roof.tan)
    # The tower.
    T, TH, z0, z1 = 3.0, 19.6, -10.0, -4.0
    bell_, bh, bw = 14.4, 3.5, 1.05
    pair = [hole(u, bell_, bw, bh) for u in (1.95, 4.05)]
    low = [hole(3.0, 7.7, 0.95, 2.7)]
    tw = shell(b, -T, T, z0, z1, -3.0, TH, "rubble", (pair, pair + low, pair + low, pair + low))
    for i, q in enumerate(tw):
        for u in (1.95, 4.05):
            lancet(b, q, u, bell_, bw, bh, louvres=True, lights=1)
        if i:
            lancet(b, q, 3.0, 7.7, 0.95, 2.7, lights=1, lit=i == 2)
            for u in (0.48, 5.52):
                buttress(b, q, u, 0.78, -3.0, [(1.15, 5.9), (0.80, 11.4), (0.42, 15.2)])
            loop_hole(b, q, 3.0, 3.4)
        corbels(b, q, TH - 0.02, 0.66, 0.30, 0.28, 0.20)
    for a, c in zip(tw, tw[1:] + tw[:1]):
        quoins(b, a, c, 15.2 if a is not tw[0] or c is not tw[1] else 9.0, TH - 0.35)
    skirt(b, (None,) + tw[1:], -3.0, 0.95, 0.18)
    for y in (6.3, 12.9):
        band(b, tw, y, 0.14, 0.26)
    band(b, tw, TH - 0.02, 0.36, 0.24)
    with b.at(0, 0, (z0 + z1) / 2):
        spire(b, T + 0.34, TH + 0.12, 36.0)
    b.col_box(-X, X, -3, 9, Z0, Z1)
    b.col_box(-T, T, -3, TH, z0, z1)
    b.col_box(-reach, reach, -3, 4.5, Z1, Z1 + 0.35)
    for i in range(5):
        z = Z1 - 0.40 - 3.425 * i
        b.col_box(-X - 1.05, X + 1.05, -3, 3, z - 0.31, z + 0.31)
    for z in (z0 + 0.48, z1 - 0.48):
        b.col_box(-T - 1.15, T + 1.15, -3, 5, z - 0.39, z + 0.39)
    for x in (-T + 0.48, T - 0.48):
        b.col_box(x - 0.39, x + 0.39, -3, 5, z0 - 1.15, z0)


def spire(b, r, y0, y1):
    """Eight sides on four, with a little window in every other one, a ball and a cross."""
    base = [(-r, y0, r), (r, y0, r), (r, y0, -r), (-r, y0, -r)]
    kick = y0 + 2.3
    n = 2.62
    o = [(math.sin(TAU * (i + 0.5) / 8) * n, kick, math.cos(TAU * (i + 0.5) / 8) * n) for i in range(8)]
    rows = [1.0, 0.72, 0.44, 0.20] if b.lod == 0 else [1.0]
    for i in range(8):
        a, c = o[i], o[(i + 1) % 8]
        want = (a[0] + c[0], 1, a[2] + c[2])
        off = b.off()
        at = lambda p, f: (p[0] * f, kick + (y1 - kick) * (1 - f), p[2] * f)
        for f, g in zip(rows, rows[1:]):
            face(b, [at(a, f), at(c, f), at(c, g), at(a, g)], "shingle", want, tone=0.42, uvoff=off, moss=0.12 if a[2] + c[2] < 0 else 0.0)
        face(b, [at(a, rows[-1]), at(c, rows[-1]), (0, y1, 0)], "shingle", want, tone=0.42, uvoff=off)
        if b.lod == 0:
            b.beam(a, at(a, 0.02), 0.09, 0.05, out=(a[0], 0.3, a[2]), mat="iron", chamfer=0.0, tone=0.4)
    for a, c in zip(base, base[1:] + base[:1]):
        m = V(((a[0] + c[0]) / 2, 0, (a[2] + c[2]) / 2))
        near = sorted(sorted(o, key=lambda q: -(q[0] * m.x + q[2] * m.z))[:2], key=lambda q: (V(q) - V(a)).length)
        face(b, [a, c, near[1], near[0]], "shingle", (m.x, 2, m.z), tone=0.42)
    for a in base:
        near = sorted(o, key=lambda q: (V(q) - V(a)).length)[:2]
        face(b, [a, near[0], near[1]], "shingle", (a[0], 3, a[2]), tone=0.42)
    face(b, base, "boards", (0, -1, 0), grime=0.4)
    if b.lod < 2:
        for i in range(4):
            with b.at(0, 0, 0, 90 * i):
                y, z, w, h = kick + 0.9, 2.42, 0.42, 1.25
                face(b, [(-w, y, z), (w, y, z), (w, y + h, z), (0, y + h + 0.75, z), (-w, y + h, z)], "boards", (0, 0, 1), tone=0.4)
                face(b, [(-w * 0.55, y + 0.2, z + 0.02), (w * 0.55, y + 0.2, z + 0.02), (w * 0.55, y + h - 0.1, z + 0.02), (0, y + h + 0.25, z + 0.02), (-w * 0.55, y + h - 0.1, z + 0.02)], "coal", (0, 0, 1), tone=0.1, grime=0.4)
                for s in (-1, 1):
                    face(b, [(s * w, y - 0.4, z), (s * w, y + h, z), (s * w, y + h, 0.9), (s * w, y - 0.4, 1.6)], "boards", (s, 0, 0), tone=0.4)
                    e = (s * (w + 0.16), y + h - 0.28)
                    face(b, [(e[0], e[1], z + 0.16), (0, y + h + 0.90, z + 0.16), (0, y + h + 0.90, 0.6), (e[0], e[1], 0.9)], "shingle", (s, 1, 0), tone=0.45)
                    face(b, [(e[0], e[1] - 0.06, z + 0.16), (0, y + h + 0.84, z + 0.16), (0, y + h + 0.90, z + 0.16), (e[0], e[1], z + 0.16)], "boards", (0, 0, 1), tone=0.5)
        b.cyl((0, y1 - 0.5, 0), (0, y1 + 2.3, 0), 0.07, 0.04, sides=6, mat="iron")
        b.lump((0, y1 + 0.25, 0), 0.24, "iron", squash=(1, 1, 1))
        b.box((-0.55, y1 + 1.45, -0.04), (0.55, y1 + 1.54, 0.04), "iron")


# --- the keep ------------------------------------------------------------------------------


def great_tower(b):
    import hill_kits as K

    b.foot = False
    R, H = 6.2, 18.6
    L = 2 * R
    w, h = 1.35, 2.85
    rows = [(u, y) for y in (6.9, 13.0) for u in (3.85, 8.55)]
    every = [hole(u, y, w, h) for u, y in rows]
    ws = shell(b, -R, R, -R, R, -4.0, H, "rubble", (every, every, every[2:], every))
    for i, q in enumerate(ws):
        for j, (u, y) in enumerate(rows):
            if i != 2 or j > 1:
                lancet(b, q, u, y, w, h, lit=(i + j) % 3 == 0)
        if i != 1:
            for u in ((9.5,) if i == 0 else (3.85, 8.55)):
                loop_hole(b, q, u, 3.35)
        # The corners are thicker all the way up.
        for a, c, gone in ((-0.26, 1.75, "start"), (L - 1.75, L + 0.26, "end")):
            y = [-4.0, 2.0, 5.6, 11.9, 17.55] if b.lod == 0 else [-4.0, 17.55]
            t, off = 0.53, b.off()
            for e, f in zip(y, y[1:]):
                pts = [q.pt(a, e, 0.26), q.pt(c, e, 0.26), q.pt(c, f, 0.26), q.pt(a, f, 0.26)]
                face(b, pts, "rubble", q.n, tone=t, uvoff=off, **dirt(pts))
            e = c if gone == "start" else a
            face(b, [q.pt(e, -4, 0), q.pt(e, -4, 0.26), q.pt(e, 17.55, 0.26), q.pt(e, 17.55, 0)], "rubble", (V(q.pt(1, 0, 0)) - V(q.pt(0, 0, 0))) * (1 if gone == "start" else -1), tone=t - 0.03)
        for y in (5.75, 11.95):
            if b.lod < 2:
                skirt(b, (q,), y, y + 0.26, 0.13, ([(-9, 1.75), (L - 1.75, 99)],), under_=True, tone=0.58)
                for a, c in ((-0.26, 1.75), (L - 1.75, L + 0.26)):
                    slab(b, q, a - (0.10 if a < 0 else 0.06), c + (0.06 if a < 0 else 0.10), y, y + 0.26, 0.2, 0.36, tone=0.58, skip=("start",) if a < 0 else ("end",))
        corbels(b, q, H - 0.42, 0.92, 0.66, 0.42, 0.26, steps=2, u0=-0.2, u1=L + 0.2)
    if b.lod < 2:
        for i, q in enumerate(ws):
            quoins_on(b, q, L)
    reach = portal(b, ws[0], R, 0.95, 2.1, orders=3, proud=1.05, y0=0.30, steps=2)
    skirt(b, ws, -4.0, 2.7, 0.85, ([(R - reach, R + reach)], [(3.3, 9.1)], (), ()), slant=2.5, mat="rubble")
    K.battlements(b, R, R, H, every=1.75, o=0.66)
    roof = K.roofed(b, 9.4, 9.0, H + 1.0, 58, "tile", "lime")
    chimney(b, 2.6, -1.9, H + 1.0, roof.H + roof.rise + 1.3, 0.75, 0.62, "rubble")
    # A stair goes up in a turret of its own at one corner.
    n = (18, 10, 6)[b.lod]
    r, cx, cz, top = 1.75, -R - 0.15, R + 0.15, 23.4
    K.drum(b, cx, cz, r, [(-4, 0.75), (2.6, 0.0), (9.0, 0.0), (16.0, 0.0), (top, 0.0)] if b.lod == 0 else [(-4, 0.75), (2.6, 0.0), (top, 0.0)], "rubble", n)
    if b.lod < 2:
        for y in (5.75, 11.95, 18.2):
            K.drum(b, cx, cz, r, [(y, 0.0), (y, 0.12), (y + 0.16, 0.12), (y + 0.28, 0.0)], "ashlar", n, tone=0.58)
    K.cone(b, cx, cz, r, top, top + 4.6, "shingle", n)
    K.slits(b, cx, cz, r, [(0.0, 4.0), (-0.9, 8.2), (0.1, 12.8), (-0.6, 16.8), (0.8, 20.9), (-0.8, 20.9), (-2.4, 20.9), (2.4, 20.9)])
    b.col_box(-R, R, -4, H + 1, -R, R)
    b.col_box(-R - 0.5, R + 0.5, -4, 1.4, -R - 0.5, -R)
    b.col_box(-R - 0.5, -R, -4, 1.4, -R, R + 0.5)
    b.col_box(-reach, reach, -4, 4.2, R, R + 0.42)
    K.round_col(b, cx, cz, r, -4, top)


def quoins_on(b, q, L):
    """Big stones along both ends of a wall whose corners stand out."""
    high = 0.46 if b.lod == 0 else 1.2
    y, i = 2.2, 0
    while y < 17.3:
        a = (0.72, 0.42)[i % 2]
        for u0, u1, s in ((-0.29, a - 0.26, "start"), (L + 0.26 - (1.14 - a), L + 0.29, "end")):
            slab(b, q, u0, u1, y, min(17.5, y + high) - 0.03, 0.2, 0.295, skip=(s,), tone=b.tone(0.14, 0.57))
        y, i = y + high, i + 1


def great_hall(b):
    b.foot = False
    X, Z, H = 11.5, 5.25, 7.4
    roof = gable_roof(b, 2 * X, 2 * Z, H, pitch=55, mat="tile", verge=0.0, over=0.34)
    us, w, h, sill = (8.0, 11.6, 15.2, 18.8), 1.75, 4.55, 1.95
    peak = H + Z * roof.tan
    end = [hole(Z, 3.1, 2.5, 5.2)]
    ws = shell(b, -X, X, -Z, Z, -4.0, H, "rubble", ([hole(u, sill, w, h) for u in us], end, [hole(2 * X - u, sill, w, h) for u in us], end), ((), roof.gable_clips(end=1), (), roof.gable_clips(end=-1)), (H, peak + 0.05, H, peak + 0.05))
    front, right, rear, left = ws
    for u in us:
        lancet(b, front, u, sill, w, h, lit=True)
        lancet(b, rear, 2 * X - u, sill, w, h, lit=u < 12)
    for q in (right, left):
        lancet(b, q, Z, 3.1, 2.5, 5.2, lit=q is right, lights=3)
        coping(b, q, 2 * Z, H, roof.tan, cross=False)
        for u in (0.45, 2 * Z - 0.45):
            buttress(b, q, u, 0.80, -4.0, [(1.05, 3.4), (0.62, 6.9)])
    for q in (front, rear):
        for u in (6.2, 9.8, 13.4, 17.0, 20.6):
            buttress(b, q, u if q is front else 2 * X - u, 0.80, -4.0, [(1.10, 3.4), (0.66, 6.5)])
        corbels(b, q, H - 0.41, 0.70, 0.26, 0.26, 0.18)
    for a, c in zip(ws, ws[1:] + ws[:1]):
        quoins(b, a, c, 0.95, H - 0.6)
    at = X - 8.3
    reach = portal(b, front, at, 1.0, 2.05, orders=3, proud=0.85, y0=0.30, steps=2)
    gap = ([(at - reach, at + reach)], (), (), ())
    skirt(b, ws, -4.0, 0.9, 0.16, gap)
    band(b, ws, 1.5, 0.11, 0.22, gap)
    chimney(b, 3.0, -2.2, H, H + 9.7, 0.9, 0.7, "rubble")
    # A little turret on the ridge that lets the smoke of the hearth out.
    y, r = peak - 0.5, 0.85
    n = (6, 6, 4)[b.lod]
    c = [(math.sin(TAU * i / n) * r - 3.6, math.cos(TAU * i / n) * r) for i in range(n + 1)]
    for (ax, az), (cx, cz) in zip(c, c[1:]):
        want = ((ax + cx) / 2 + 3.6, 0, (az + cz) / 2)
        face(b, [(ax, y - 0.6, az), (cx, y - 0.6, cz), (cx, y + 0.95, cz), (ax, y + 0.95, az)], "boards", want, tone=0.4)
        if b.lod == 0:
            for j in range(5):
                h0 = y + 0.98 + 0.19 * j
                g = lambda x, z, f: (-3.6 + (x + 3.6) * f, z * f)
                (a0, a1), (c0, c1), (e0, e1), (f0, f1) = g(ax, az, 1.03), g(cx, cz, 1.03), g(cx, cz, 0.82), g(ax, az, 0.82)
                face(b, [(a0, h0, a1), (c0, h0, c1), (e0, h0 + 0.17, e1), (f0, h0 + 0.17, f1)], "boards", (want[0], 1, want[2]), tone=b.tone(0.2, 0.4))
            b.beam((ax, y + 0.9, az), (ax, y + 2.0, az), 0.12, 0.08, out=(ax + 3.6, 0, az), tone=0.35)
        else:
            face(b, [(ax, y + 0.95, az), (cx, y + 0.95, cz), (cx, y + 1.95, cz), (ax, y + 1.95, az)], "boards", want, tone=0.25, grime=0.6)
        k = 1.35
        face(b, [(-3.6 + (ax + 3.6) * k, y + 1.9, az * k), (-3.6 + (cx + 3.6) * k, y + 1.9, cz * k), (-3.6, y + 3.7, 0)], "shingle", (want[0], 0.6, want[2]), tone=0.42)
        face(b, [(-3.6 + (ax + 3.6) * k, y + 1.9, az * k), (-3.6 + (cx + 3.6) * k, y + 1.9, cz * k), (-3.6, y + 2.0, 0)], "boards", (0, -1, 0), tone=0.3, grime=0.5)
    if b.lod < 2:
        b.cyl((-3.6, y + 3.6, 0), (-3.6, y + 4.6, 0), 0.04, 0.02, sides=5, mat="iron")
    b.col_box(-X, X, -4, 13, -Z, Z)
    b.col_box(at - X - reach, at - X + reach, -4, 4.4, Z, Z + 0.25)
    for u in (6.2, 9.8, 13.4, 17.0, 20.6):
        b.col_box(u - X - 0.4, u - X + 0.4, -4, 3, -Z - 1.1, Z + 1.1)
    for z in (-Z + 0.45, Z - 0.45):
        b.col_box(-X - 1.05, X + 1.05, -4, 3, z - 0.4, z + 0.4)


def chapel(b):
    b.foot = False
    X, Z, H = 5.25, 3.1, 5.4
    roof = gable_roof(b, 2 * X, 2 * Z, H, pitch=58, mat="shingle", verge=0.0, over=0.30)
    us, w, h, sill = (4.95, 6.95, 8.95), 0.88, 3.2, 1.45
    peak = H + Z * roof.tan
    ws = shell(b, -X, X, -Z, Z, -2.0, H, "ashlar", ([hole(u, sill, w, h) for u in us], [hole(Z, 2.0, 1.7, 4.0)], [hole(2 * X - u, sill, w, h) for u in us], [hole(Z, 5.0, 1.3, 1.3)]), ((), roof.gable_clips(end=1), (), roof.gable_clips(end=-1)), (H, peak + 0.05, H, peak + 0.05))
    front, right, rear, left = ws
    for i, u in enumerate(us):
        lancet(b, front, u, sill, w, h, lit=True, lights=1)
        lancet(b, rear, 2 * X - u, sill, w, h, lit=i == 1, lights=1)
    lancet(b, right, Z, 2.0, 1.7, 4.0, lit=True)
    rose(b, left, Z, 5.65, 0.65, petals=6)
    for q in (front, rear):
        for u in (3.95, 5.95, 7.95, 10.1):
            buttress(b, q, u if q is front else 2 * X - u, 0.5, -2.0, [(0.75, 2.7), (0.42, 4.7)])
        corbels(b, q, H - 0.36, 0.55, 0.20, 0.20, 0.15)
    for u in (0.36, 2 * Z - 0.36):
        buttress(b, right, u, 0.55, -2.0, [(0.75, 2.7), (0.42, 4.9)])
    at = X - 3.35
    reach = portal(b, front, at, 0.70, 1.75, orders=2, proud=0.55, y0=0.18, steps=1)
    gap = ([(at - reach, at + reach)], (), (), ())
    skirt(b, ws, -2.0, 0.7, 0.13, gap)
    band(b, ws, 1.12, 0.09, 0.18, gap)
    coping(b, right, 2 * Z, H, roof.tan, rise=0.5, thick=0.36)
    coping(b, left, 2 * Z, H, roof.tan, rise=0.5, thick=0.5, cross=False)
    # Its bell hangs over the gable.
    y, x = peak + 0.55, -X + 0.22
    if b.lod < 2:
        for s in (-1, 1):
            b.box((x - 0.24, y - 0.5, s * 0.52 - 0.17), (x + 0.24, y + 1.45, s * 0.52 + 0.17), "ashlar", skip=("-y",), tone=0.57)
        b.box((x - 0.28, y - 0.35, -0.80), (x + 0.28, y, 0.80), "ashlar", tone=0.58)
        b.box((x - 0.05, y + 1.18, -0.38), (x + 0.05, y + 1.28, 0.38), "beam", tone=0.35)
        b.cyl((x, y + 0.55, 0), (x, y + 1.12, 0), 0.27, 0.12, sides=12, mat="iron", caps=(True, True), tone=0.5)
    for s in (-1, 1):
        face(b, [(x - 0.32, y + 1.40, s * 0.82), (x + 0.32, y + 1.40, s * 0.82), (x + 0.32, y + 2.25, 0), (x - 0.32, y + 2.25, 0)], "ashlar", (0, 1, s), tone=0.6, moss=0.12)
        face(b, [(x + s * 0.32, y + 1.40, -0.82), (x + s * 0.32, y + 1.40, 0.82), (x + s * 0.32, y + 2.25, 0)], "ashlar", (s, 0, 0), tone=0.57)
    face(b, [(x - 0.32, y + 1.40, -0.82), (x + 0.32, y + 1.40, -0.82), (x + 0.32, y + 1.40, 0.82), (x - 0.32, y + 1.40, 0.82)], "ashlar", (0, -1, 0), tone=0.45, grime=0.6)
    b.col_box(-X, X, -2, 8, -Z, Z)
    b.col_box(at - X - reach, at - X + reach, -2, 3.6, Z, Z + 0.15)
    for u in (3.95, 5.95, 7.95, 10.1):
        b.col_box(u - X - 0.25, u - X + 0.25, -2, 2.5, -Z - 0.75, Z + 0.75)


def keep_stable(b):
    """Boxes behind a row of half doors, a lean-to roof over the way before them on posts, and a loft for the hay."""
    W, D, H = 16.0, 6.4, 3.5
    x, z = W / 2, D / 2
    ws = rect(b, -x, x, -z, z)
    us = (2.4, 6.0, 9.6, 13.2)
    doors = [Door(u, 1.35, 2.25, 0.04, -1, False) for u in us]
    lit = [dict(Win(u + 1.75, 1.25, 0.6, 0.6, "open")) for u in us[:3]]
    frame(b, ws[0], 0.0, H, "boards", [0.1, 4.2, 7.8, 11.4, W - 0.1], lit, doors, eaves=True)
    for q in ws[1:]:
        q.panel(-1.5, H, "rubble")
    ws[0].panel(-1.5, 0.02, "rubble")
    for a, c in ((ws[0], ws[1]), (ws[1], ws[2]), (ws[2], ws[3]), (ws[3], ws[0])):
        if b.lod < 2 and a is not ws[0] and c is not ws[0]:
            quoins(b, a, c, 0.0, H - 0.1)
    roof = gable_roof(b, W, D, H, pitch=48, mat="shingle")
    for q, e in ((b.wall((x, z), (x, -z)), 1), (b.wall((-x, -z), (-x, z)), -1)):
        gable_timbers(b, q, roof, e, H, Win(D / 2, H + 0.5, 1.1, 1.35, "open") if e < 0 else None, "boards", posts=b.lod < 2)
    # Where the hay goes up.
    if b.lod < 2:
        b.beam((-x + 0.4, H + 2.6, 0), (-x - 1.25, H + 2.6, 0), 0.16, 0.16, out=(0, 1, 0), back=True)
        b.cyl((-x - 1.05, H + 2.6, 0), (-x - 1.05, H + 0.9, 0), 0.018, sides=5, mat="straw", caps=(False, False))
        b.cyl((-x - 1.05, H + 2.52, -0.05), (-x - 1.05, H + 2.52, 0.05), 0.13, sides=10, mat="plank")
    # The upper halves of the doors stand open, dark behind.
    for i, u in enumerate(us):
        q = ws[0]
        n = 0.03
        face(b, [q.pt(u - 0.62, 1.32, n), q.pt(u + 0.62, 1.32, n), q.pt(u + 0.62, 2.20, n), q.pt(u - 0.62, 2.20, n)], "coal", q.n, tone=0.05, grime=0.3)
        if b.lod < 2:
            slab(b, q, u - 0.68, u + 0.68, 1.24, 1.33, 0.0, 0.09, "beam", tone=0.4)
            slab(b, q, u + 0.72, u + 1.32, 1.34, 2.20, 0.03, 0.075, "boards", tone=b.tone(0.2, 0.42))
    # A roof on posts along the front.
    if b.lod < 2:
        zz = z + 2.0
        for i in range(6):
            px = -x + 0.3 + (W - 0.6) * i / 5
            b.beam((px, -0.4, zz), (px, 2.45, zz), 0.17, 0.17, back=True, major=True)
            if b.lod == 0:
                b.box((px - 0.17, -0.5, zz - 0.09), (px + 0.17, 0.16, zz + 0.25), "ashlar", tone=0.5)
                for s in (-1, 1):
                    if abs(px + s * 0.6) < x:
                        b.beam((px + s * 0.06, 1.85, zz + 0.05), (px + s * 0.58, 2.42, zz + 0.05), 0.09, 0.07, back=True)
        b.beam((-x - 0.1, 2.53, zz), (x + 0.1, 2.53, zz), 0.17, 0.17, back=True, major=True)
    y0, y1, z0, z1 = 2.52, 3.42, z + 2.35, z - 0.02
    k = 14 if b.lod == 0 else 1
    off = b.off()
    for i in range(k):
        a, c = -x - 0.2 + (W + 0.4) * i / k, -x - 0.2 + (W + 0.4) * (i + 1) / k
        face(b, [(a, y0 + 0.07, z0), (c, y0 + 0.07, z0), (c, y1 + 0.07, z1), (a, y1 + 0.07, z1)], "shingle", (0, 1, 0.4), tone=0.45, uvoff=off, moss=0.15)
    face(b, [(-x - 0.2, y0, z0), (x + 0.2, y0, z0), (x + 0.2, y1, z1), (-x - 0.2, y1, z1)], "boards", (0, -1, 0), tone=0.35, grime=0.5)
    face(b, [(-x - 0.2, y0, z0), (x + 0.2, y0, z0), (x + 0.2, y0 + 0.07, z0), (-x - 0.2, y0 + 0.07, z0)], "boards", (0, 0, 1), tone=0.45)
    for s in (-1, 1):
        e = s * (x + 0.2)
        face(b, [(e, y0, z0), (e, y1, z1), (e, y1 + 0.07, z1), (e, y0 + 0.07, z0)], "boards", (s, 0, 0), tone=0.45)
    if b.lod == 0:
        for i in range(17):
            a = -x + 0.1 + (W - 0.2) * i / 16
            b.beam((a, y0 - 0.02, z0 - 0.08), (a, y1 - 0.02, z1), 0.08, 0.09, out=(0, -1, 0), back=True)
    b.col_box(-x, x, -1.5, 5, -z, z)
    for i in range(6):
        px = -x + 0.3 + (W - 0.6) * i / 5
        b.col_box(px - 0.12, px + 0.12, -0.5, 2.5, z + 1.9, z + 2.15)


KITS = dict(church_block=church_block, great_tower=great_tower, great_hall=great_hall, keep_stable=keep_stable, chapel=chapel)
