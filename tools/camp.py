"""The bandits' camp: a ridge tent, a lean-to, the fire with its tripod, a log to sit on, the loot and a hide frame.

    python3 /home/claude/work/hh/bl.py - tools/camp.py [kit ...]

Built with timber.py's builder (glTF axes, +Y up, front +Z, metres). Origins on the ground in the middle.
The game adds the flames of the fire at (0, 0.10, 0).
"""

import math
import sys

sys.path.insert(0, "tools")
import timber  # noqa: E402
from timber import V, build_kit  # noqa: E402

import bits  # noqa: E402
from bits import TAU, quad  # noqa: E402

_tiles = dict(timber.TILE)
import goods  # noqa: E402
from goods import Tilt, folded, loop, roll, skin, wicker  # noqa: E402
from lake import R, clamp, plank, pole, rope  # noqa: E402

timber.TILE.update(_tiles)

from mathutils import Matrix, noise  # noqa: E402

UP = V((0, 1, 0))


def smooth(a, b, x):
    return timber.smooth01(a, b, x)


def fbm(p, f, seed=0.0):
    return noise.noise(V(p) * f + V((seed, seed * 0.7, seed * 1.3)))


# ------------------------------------------------------------------ cloth and small things


def normals_of(grid, out):
    """Smooth normals of grid[i][j], turned as a whole to look along out(point)."""
    ni, nj = len(grid), len(grid[0])
    nrm, say = [], 0.0
    for i in range(ni):
        row = []
        for j in range(nj):
            n = (grid[min(i + 1, ni - 1)][j] - grid[max(i - 1, 0)][j]).cross(grid[i][min(j + 1, nj - 1)] - grid[i][max(j - 1, 0)])
            if n.length < 1e-8:  # a gathered corner
                k = 1 if i == 0 else i - 1
                n = (grid[min(k + 1, ni - 1)][j] - grid[max(k - 1, 0)][j]).cross(grid[k][min(j + 1, nj - 1)] - grid[k][max(j - 1, 0)])
            n.normalize()
            say += n.dot(V(out(grid[i][j])).normalized())
            row.append(n)
        nrm.append(row)
    s = 1.0 if say >= 0 else -1.0
    return [[n * s for n in row] for row in nrm]


def cloth(b, grid, out, mat="linen", tone=0.3, grime=1.0, inner=0.7, back=True, uvoff=None):
    """A sheet through grid[i][j]; its right side looks along out(point), and the wrong side is there too."""
    nrm = normals_of(grid, out)
    ni, nj = len(grid), len(grid[0])
    us, vs = [0.0], [0.0]
    for i in range(1, ni):
        us.append(us[-1] + max((grid[i][j] - grid[i - 1][j]).length for j in range(nj)))
    for j in range(1, nj):
        vs.append(vs[-1] + max((grid[i][j] - grid[i][j - 1]).length for i in range(ni)))
    t = timber.TILE.get(mat, 1.0)
    off = uvoff or b.off()
    g = grime if callable(grime) else (lambda p: grime)
    # one winding for the whole sheet: turning triangles one by one would tear it open at a sharp fold
    say = sum((grid[i + 1][j] - grid[i][j]).cross(grid[i + 1][j + 1] - grid[i][j]).dot(nrm[i][j] + nrm[i + 1][j + 1])
              for i in range(ni - 1) for j in range(nj - 1))
    turn = 1 if say >= 0 else -1
    for i in range(ni - 1):
        for j in range(nj - 1):
            c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            for tri in ((c[0], c[1], c[2]), (c[0], c[2], c[3])):
                pts = [grid[a][e] for a, e in tri]
                if (pts[1] - pts[0]).cross(pts[2] - pts[0]).length < 1e-6:
                    continue
                uv = [(us[a] / t + off[0], vs[e] / t + off[1]) for a, e in tri]
                ns = [nrm[a][e] for a, e in tri]
                b.face(pts[::turn], mat, normals=ns[::turn], uv=uv[::turn], tone=tone, grime=[g(p) for p in pts][::turn])
                if back:
                    b.face([p - n * 0.006 for p, n in zip(pts, ns)][::-turn], mat, normals=[-n for n in ns][::-turn], uv=uv[::-turn],
                           tone=tone, grime=[g(p) * inner for p in pts][::-turn])
    return nrm


def on_grid(grid, fi, fj):
    """The point at (fi, fj) in cells, on the same triangles cloth() draws."""
    i = min(int(fi), len(grid) - 2)
    j = min(int(fj), len(grid[0]) - 2)
    a, c = fi - i, fj - j
    p00, p10, p11, p01 = grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]
    if a >= c:
        return p00 + (p10 - p00) * a + (p11 - p10) * c
    return p00 + (p01 - p00) * c + (p11 - p01) * a


def patch(b, grid, nrm, i0, i1, j0, j1, tone, key, mat="linen", stitches=True, lift=0.009):
    """A crooked patch sewn on the right side of a sheet, between cells i0..i1 and j0..j1, with its big stitches."""
    rnd = R("patch", key)

    def cuts(a, c):
        return [a] + [k for k in range(math.ceil(a + 0.15), int(c - 0.15) + 1)] + [c]

    def at(fi, fj):
        n = nrm[min(round(fi), len(grid) - 1)][min(round(fj), len(grid[0]) - 1)]
        return on_grid(grid, fi, fj) + n * lift, n

    ci, cj = cuts(i0, i1), cuts(j0, j1)
    jit = {}
    for a, x in enumerate(ci):
        for c, y in enumerate(cj):
            edge = a in (0, len(ci) - 1) or c in (0, len(cj) - 1)
            jit[a, c] = (x + rnd.uniform(-0.16, 0.16) * edge, y + rnd.uniform(-0.16, 0.16) * edge)
    pts = [[at(*jit[a, c]) for c in range(len(cj))] for a in range(len(ci))]
    off = b.off()
    for a in range(len(ci) - 1):
        for c in range(len(cj) - 1):
            q = [pts[a][c], pts[a + 1][c], pts[a + 1][c + 1], pts[a][c + 1]]
            for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                quad(b, [p for p, _ in tri], mat, [n for _, n in tri],
                     [(p.x / 0.8 + p.y / 1.1 + off[0], p.z / 0.8 + p.y / 1.3 + off[1]) for p, _ in tri], tone=tone, grime=0.9)
    if not stitches or b.lod:
        return
    ring = [pts[a][0] for a in range(len(ci))] + [pts[-1][c] for c in range(1, len(cj))] + \
           [pts[a][-1] for a in range(len(ci) - 2, -1, -1)] + [pts[0][c] for c in range(len(cj) - 2, -1, -1)]
    for (p, n), (q, _) in zip(ring, ring[1:]):
        d = q - p
        if d.length < 0.05:
            continue
        count = max(1, int(d.length / 0.11))
        side = n.cross(d).normalized()
        for k in range(count):
            m = p + d * ((k + 0.5) / count) + n * 0.003
            lean = d.normalized() * 0.014
            quad(b, [m - side * 0.026 - lean, m - lean * 0.3, m + side * 0.026 + lean], "straw", tone=0.05, grime=0.3, want=n)


def seam(b, grid, nrm, i, wide=0.012, lift=0.007):
    """Where two widths of the cloth are sewn: a narrow doubled strip down row i."""
    if b.lod:
        return
    for j in range(len(grid[0]) - 1):
        a, c = grid[i][j], grid[i][j + 1]
        if (c - a).length < 1e-4:
            continue
        n0, n1 = nrm[i][j], nrm[i][j + 1]
        s0, s1 = (c - a).cross(n0).normalized() * wide, (c - a).cross(n1).normalized() * wide
        quad(b, [a - s0 + n0 * lift, a + s0 + n0 * lift, c + s1 + n1 * lift, c - s1 + n1 * lift], "linen",
             uv=[(0, 0), (0.04, 0), (0.04, 0.3), (0, 0.3)], tone=0.1, grime=0.55, want=n0)


def collar(b, c, axis, r, wide=0.05, tone=0.25):
    """Cord bound round a joint: a few turns as one rough band."""
    c, axis = V(c), V(axis).normalized()
    a = axis.orthogonal().normalized()
    e = axis.cross(a)
    n = 7 if b.lod == 0 else 4
    off = b.off()
    for k in range(n):
        o0, o1 = (a * math.cos(TAU * i / n) + e * math.sin(TAU * i / n) for i in (k, k + 1))
        q = [c + o0 * r - axis * wide / 2, c + o1 * r - axis * wide / 2, c + o1 * r + axis * wide / 2, c + o0 * r + axis * wide / 2]
        quad(b, q, "straw", [o0, o1, o1, o0], uv=[(off[0], k / 9), (off[0], (k + 1) / 9), (off[0] + 0.3, (k + 1.4) / 9), (off[0] + 0.3, (k + 0.4) / 9)],
             tone=tone, grime=0.7)


def peg(b, foot, lean, h=0.16):
    foot = V(foot)
    top = foot + V((lean[0], h, lean[1]))
    pole(b, [foot - V((lean[0] * 0.4, 0.06, lean[1] * 0.4)), top], [0.016, 0.022], 5 if b.lod == 0 else 3, "beam",
         tone=0.45, caps=(False, True))
    return foot.lerp(top, 0.72)


def mound(b, x0, x1, z0, z1, h, nx, nz, mat, tone, key, rough=0.02):
    """A low trodden bed: straw lying thick in the middle and thin at the ragged edge."""
    rnd = R("mound", key)
    grid = []
    for i in range(nx + 1):
        row = []
        for j in range(nz + 1):
            u, v = i / nx * 2 - 1, j / nz * 2 - 1
            edge = max(abs(u), abs(v)) >= 1
            x = x0 + (x1 - x0) * i / nx + rnd.uniform(-0.1, 0.1)
            z = z0 + (z1 - z0) * j / nz + rnd.uniform(-0.1, 0.1)
            y = 0.004 if edge else h * (1 - 0.35 * max(u * u, v * v)) + rnd.uniform(-rough, rough)
            row.append(V((x, y, z)))
        grid.append(row)
    cloth(b, grid, lambda p: (0, 1, 0), mat, tone, lambda p: 0.75 + 0.25 * clamp(fbm(p, 2.3, 4) + 0.5), back=False)


def wisps(b, n, x0, x1, z0, z1, y, key):
    rnd = R("wisps", key)
    for _ in range(n):
        p = V((rnd.uniform(x0, x1), y + rnd.uniform(-0.01, 0.015), rnd.uniform(z0, z1)))
        a = rnd.uniform(0, TAU)
        d = V((math.cos(a), rnd.uniform(-0.04, 0.2), math.sin(a))) * rnd.uniform(0.1, 0.24)
        s = V((-d.z, 0, d.x)).normalized() * 0.006
        quad(b, [p - s, p + s, p + d], "straw", tone=rnd.uniform(0.35, 0.75), want=(0, 1, 0))


def blanket(b, c, w, d, yaw, tone, key, base):
    """A coarse blanket thrown down and left rumpled, a corner turned back. base: height of the bed under it."""
    rnd = R("blanket", key)
    n, m = (8, 8) if b.lod == 0 else (3, 3)
    ph = rnd.uniform(0, 20)
    with Tilt(b, (c[0], 0, c[1]), yaw):
        grid = []
        for i in range(n + 1):
            row = []
            for j in range(m + 1):
                u, v = i / n - 0.5, j / m - 0.5
                x, z = u * w * (1 + 0.14 * fbm((v * 3, ph, 0), 1.0)), v * d * (1 + 0.14 * fbm((u * 3, 0, ph), 1.0))
                edge = i in (0, n) or j in (0, m)
                fold = abs(fbm((u * w + v * d * 0.4, v * d * 0.3, ph), 4.5))
                y = base + (0.004 if edge else 0.02 + fold * 0.11 + 0.012 * fbm((x, ph, z), 9))
                if i >= n - 1 and j >= m - 2:  # turned back on itself
                    k = (i - (n - 2)) / 2
                    x, z, y = x - k * 0.13, z - k * 0.09, y + 0.035 * k + 0.02
                row.append(V((x, y, z)))
            grid.append(row)
        cloth(b, grid, lambda p: (0, 1, 0), "wool", tone, lambda p: 0.6 + 0.4 * clamp((p.y - base) * 9 + fbm(p, 3, ph)), back=False)


# the middle of one broad stone of the walling sheet, for stones and ash that show no mortar
PLAIN = (0.655, 0.465)


def rock(b, c, size, yaw, tone, key, scorch=None, moss=0.0):
    """A rough field stone; scorch: a point towards which its face is sooted."""
    c = V(c)
    rnd = R("rock", key)
    seed = V((rnd.uniform(0, 40), rnd.uniform(0, 40), rnd.uniform(0, 40)))
    n = 2 if b.lod == 0 else 1
    cs, sn = math.cos(yaw), math.sin(yaw)
    pts = {}

    def pt(i, j, k):
        if (i, j, k) not in pts:
            d = V((i / n * 2 - 1, j / n * 2 - 1, k / n * 2 - 1))
            d = (d / max(abs(d.x), abs(d.y), abs(d.z))).lerp(d.normalized(), 0.68)
            f = 1 + noise.noise(d * 1.7 + seed) * 0.5
            q = V((d.x * size[0], d.y * size[1], d.z * size[2])) * 0.5 * f
            pts[i, j, k] = c + V((q.x * cs + q.z * sn, q.y, q.z * cs - q.x * sn))
        return pts[i, j, k]

    def sooty(p):
        if scorch is None:
            return 0.0
        to = (V(scorch) - c).normalized()
        return smooth(-0.6, 0.15, (p - c).normalized().dot(to) + 0.25 * fbm(p, 11))

    def soot(p):
        g = 0.45 + 0.35 * clamp(fbm(p, 7, 2) + 0.6) + (0.1 if scorch is None else 0.0)
        return g * (1 - 0.85 * sooty(p))

    off = (PLAIN[0] + rnd.uniform(-0.008, 0.008), PLAIN[1] + rnd.uniform(-0.008, 0.008))
    for axis in range(3):
        for hi in (0, n):
            for i in range(n):
                for j in range(n):
                    q = []
                    for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        idx = [i + di, j + dj]
                        idx.insert(axis, hi)
                        q.append(pt(*idx))
                    if (q[1] - q[0]).cross(q[2] - q[0]).dot((q[0] + q[1] + q[2] + q[3]) / 4 - c) < 0:
                        q = q[::-1]
                    way = (q[1] - q[0]).cross(q[3] - q[0])
                    ax = max(range(3), key=lambda a: abs(way[a]))
                    u, v = [a for a in range(3) if a != ax]
                    b.face(q, "rubble", uv=[((p[u] - c[u]) * 0.17 + off[0], (p[v] - c[v]) * 0.17 + off[1]) for p in q], tone=[tone * (1 - sooty(p)) for p in q],
                           grime=[soot(p) for p in q], moss=moss)


# ------------------------------------------------------------------ the ridge tent

TL = 1.5  # the cloth runs from z = -TL to TL
TOP = 1.75


def ridge(u):
    return V((0.0, TOP - 0.045 * math.sin(math.pi * clamp(u)), -TL + 2 * TL * u))


def side_point(s, u, v):
    """A side of the tent: u along it from the back, v from the ridge to the hem."""
    peg_ = math.cos(math.pi * u * 3) ** 4
    hem = V((s * (1.06 + 0.1 * peg_), 0.004 + 0.055 * peg_, -TL + 2 * TL * u + 0.03 * fbm((u * 5, s, 0), 1.7)))
    p = ridge(u).lerp(hem, v)
    out = V((s * 1.68, 1.12, 0)).normalized()
    sag = (0.035 + 0.12 * math.sin(math.pi * u)) * math.sin(math.pi * v) ** 2
    # creases pulled towards the pegs, and the looseness of old cloth
    crease = 0.04 * math.sin(u * 3 * TAU + s + v * 5) * v ** 2 + 0.05 * fbm((u * 5, v * 3.5, s * 3), 1.3) * math.sin(math.pi * v)
    return p - out * (sag - crease)


def stained(p):
    g = 0.6 + 0.75 * fbm(p, 1.7, 7) + 0.4 * fbm(p, 4.1, 1)
    g -= 0.32 * (1 - smooth(0.08, 0.6, p.y + 0.12 * fbm(p, 5, 2)))  # splashed with mud
    g -= 0.3 * smooth(1.25, 1.72, p.y) * clamp(fbm(p * 1.0, 3.5, 9) * 2)  # water off the ridge
    return clamp(g, 0.2, 0.86)


def tent_a(b):
    nu, nv = {0: (12, 7), 1: (8, 5), 2: (1, 1)}[b.lod]
    sides = {}
    for s in (-1, 1):
        grid = [[side_point(s, i / nu, j / nv) for j in range(nv + 1)] for i in range(nu + 1)]
        if b.lod == 2:
            grid = [[ridge(u), V((s * 1.1, 0.04, -TL + 2 * TL * u))] for u in (0.0, 1.0)]
        sides[s] = grid, cloth(b, grid, lambda p, s=s: (s, 0.7, 0), "linen", 0.1, stained, inner=0.62, uvoff=(0.3 * s, 0.1))
    # the back
    nt = {0: 8, 1: 5, 2: 2}[b.lod]
    back = []
    for j in range(nv + 1):
        v = j / nv
        l, r = (sides[s][0][0][j] for s in (-1, 1))
        row = []
        for i in range(nt + 1):
            t = i / nt
            belly = math.sin(math.pi * v) * math.sin(math.pi * t)
            row.append(l.lerp(r, t) + V((0, -0.06 * v ** 4 * math.sin(math.pi * t), 0.055 * belly + 0.015 * fbm((t * 6, v * 4, 3), 1.0) * belly)))
        back.append(row)
    bn = cloth(b, back, lambda p: (0, 0, -1), "linen", 0.06, stained, inner=0.6)

    front = ridge(1.0)
    nf = nv  # the flaps are cut in the same steps as the sides, or their seams with them would gape

    def edge(s, v):
        return side_point(s, 1.0, v) if b.lod < 2 else front.lerp(V((s * 1.1, 0.04, TL)), v)

    # one flap hangs
    hung = []
    for j in range(nf + 1):
        v = j / nf
        a, c = edge(1, v), V((-0.05 * v, front.y + (0.07 - front.y) * v, TL + 0.015))
        row = []
        for i in range(5 if b.lod == 0 else 2):
            t = i / (4 if b.lod == 0 else 1)
            wave = 0.07 * math.sin(math.pi * v) * math.sin(math.pi * t) + 0.035 * math.sin(t * 11 + 1) * v * (t > 0)
            p = a.lerp(c, t) + V((0, 0, wave))
            if t == 1 and v > 0.99:  # its corner curls up
                p += V((0.07, 0.09, 0.08))
            row.append(p)
        hung.append(row)
    hn = cloth(b, hung, lambda p: (0, 0, 1), "linen", 0.14, stained, inner=0.6)

    # the other is gathered up to its side and tied
    tied = []
    nk = nv
    for j in range(nk + 1):
        v = j / nk
        wide = 0.2 * math.sin(math.pi * clamp(v / 0.62)) + 0.1 * smooth(0.0, 0.3, v) + 0.2 * smooth(0.62, 1.0, v)
        a = edge(-1, v)
        row = []
        for i in range(7 if b.lod == 0 else 2):
            t = i / (6 if b.lod == 0 else 1)
            pleat = (0.085 if i % 2 else 0.005) * smooth(0.0, 0.25, v) if b.lod == 0 else 0.02
            sag = -0.07 * math.sin(math.pi * clamp(v / 0.62)) * t
            row.append(a + V((wide * t, sag - 0.015 * t, 0.012 + pleat * (1 - 0.35 * t))))
        tied.append(row)
    cloth(b, tied, lambda p: (0.2, 0, 1), "linen", 0.12, stained, inner=0.65)

    # poles: the ridge pole under the cloth, sticking out at both ends, on two uprights
    low = 0.092
    n = {0: 9, 1: 4, 2: 1}[b.lod]
    line = [ridge((i / n * 3.46 - 0.23) / 3.0) - V((0, low, 0)) for i in range(n + 1)]
    pole(b, line, [0.036 + 0.006 * (i / n) for i in range(n + 1)], {0: 8, 1: 5, 2: 3}[b.lod], "beam", tone=0.5,
         lumpy=0.1 if b.lod == 0 else 0)
    for z, bend in ((-1.4, 0.025), (1.4, -0.02)):
        top = ridge((z + TL) / 3.0).y - low - 0.02
        pts = [V((0.01, -0.25, z)), V((bend, top * 0.5, z + 0.01)), V((0, top, z))]
        pole(b, pts, [0.042, 0.037, 0.032], {0: 8, 1: 5, 2: 3}[b.lod], "beam", tone=0.42, caps=(False, True))
        if b.lod == 0:
            collar(b, (0, top - 0.02, z), (0, 1, 0), 0.042, 0.06)
    if b.lod == 2:
        cols(b)
        return

    # pegs and short guys
    for s in (-1, 1):
        for i, u in enumerate((0.0, 1 / 3, 2 / 3, 1.0)):
            hem = side_point(s, u, 1.0)
            end = -1 if u == 0 else 1 if u == 1 else 0
            top = peg(b, (s * (1.33 + 0.03 * math.sin(i * 2.3)), 0.0, hem.z + 0.13 * end + 0.03 * math.sin(i * 5 + s)), (s * 0.07, 0.01 * end))
            rope(b, [hem + V((-s * 0.015, 0.012, 0)), top], 0.008, 0.2, sides=3, caps=(False, False))

    for (s, i0, i1, j0, j1, tone, key, mat) in ((-1, 1.3, 3.5, 2.4, 4.3, 0.36, 1, "linen"), (1, 4.7, 7.2, 3.6, 5.7, 0.0, 2, "linen")):
        k = nu / 12, nv / 7
        patch(b, *sides[s], i0 * k[0], i1 * k[0], j0 * k[1], j1 * k[1], tone, key, mat)
    patch(b, back, bn, 2.2 * nv / 7, 4.3 * nv / 7, 1.4 * nt / 8, 3.2 * nt / 8, 0.0, 3)
    for s in (-1, 1):
        for i in (4, 8):
            seam(b, *sides[s], i)
    if b.lod == 0:
        patch(b, hung, hn, 4.0, 5.4, 0.8, 2.3, 0.0, 4)
        # the cord that holds the flap
        p = edge(-1, 0.62)
        rope(b, [p + V(q) for q in ((-0.02, 0.035, -0.015), (0.0, 0.022, 0.075), (0.085, -0.028, 0.105), (0.125, -0.055, 0.02),
                                    (0.06, -0.02, -0.02), (-0.02, 0.035, -0.015))], 0.006, 0.08, sides=3)
        rope(b, [p + V((0.075, -0.022, 0.108)), p + V((0.08, -0.1, 0.11)), p + V((0.07, -0.17, 0.1))], 0.004, 0.08, sides=3)

    # inside: straw, a blanket, a cloak rolled for a pillow
    mound(b, -0.86, 0.86, -1.36, 1.25, 0.065, 6 if b.lod == 0 else 2, 9 if b.lod == 0 else 2, "straw", 0.28, "tent")
    if b.lod == 0:
        wisps(b, 70, -0.8, 0.8, -1.2, 1.3, 0.06, "tent")
        wisps(b, 16, -0.6, 0.6, 1.25, 1.55, 0.015, "door")
    blanket(b, (-0.38, 0.28), 0.8, 1.5, 0.08, 0.35, "a", 0.088)
    if b.lod == 0:
        blanket(b, (0.43, -0.12), 0.6, 0.85, -0.3, 0.1, "b", 0.08)
        roll(b, 0.36, 0.075, -0.95, 0.2, None, "wool", 0.22, length=0.55, r=0.105, flap=0.16, seed=3)
    cols(b)


def cols(b):
    for s in (-1, 1):
        b.col_box(min(s * 0.68, s * 1.12), max(s * 0.68, s * 1.12), 0.0, 0.7, -1.5, 1.5)
        b.col_box(min(s * 0.36, s * 0.68), max(s * 0.36, s * 0.68), 0.55, 1.25, -1.5, 1.5)
    b.col_box(-0.68, 0.68, 0.0, 1.2, -1.56, -1.38)


# ------------------------------------------------------------------ the lean-to

LZ = 0.72  # the posts and the pole
LH = 1.5


def lean_point(u, v):
    """The sheet: u from left to right, v from its short front edge over the pole down to the ground behind."""
    x = -1.26 + 2.52 * u
    mid = math.sin(math.pi * u)
    top = LH + 0.047 - 0.035 * mid
    if v < 0:  # the edge hanging in front
        k = -v / 0.1
        return V((x, top - 0.02 - 0.17 * k - 0.04 * k * fbm((u * 9, 0, 0), 1.0), LZ + 0.052 + 0.015 * k))
    if v == 0:
        return V((x, top, LZ))
    a, e = V((x, top, LZ - 0.035)), V((x * (1.0 + 0.02 * math.cos(u * 4 * TAU)), 0.006, -1.08 + 0.07 * math.cos(u * 4 * TAU)))
    p = a.lerp(e, v)
    out = V((0, 1.8, -1.45)).normalized()
    sag = 0.19 * math.sin(math.pi * v) * (0.3 + 0.7 * mid)
    crease = 0.065 * fbm((u * 6, v * 4, 11), 1.2) * math.sin(math.pi * v) + 0.03 * math.sin(u * 4 * TAU) * v ** 3 * (1 - v) * 4
    return p - out * (sag - crease)


def forked(b, x, key):
    """A post with a fork at the top to carry the pole."""
    rnd = R("fork", key)
    lean = rnd.uniform(-0.035, 0.035)
    crotch = V((x, LH - 0.055, LZ))
    pts = [V((x + lean, -0.3, LZ + 0.02)), V((x - lean * 0.6, 0.55, LZ - 0.012)), V((x + lean * 0.4, 1.05, LZ + 0.008)), crotch]
    if b.lod == 2:
        pts = [pts[0], crotch + V((0, 0.08, 0))]
    pole(b, pts, [0.056, 0.05, 0.047, 0.047][-len(pts):], {0: 8, 1: 5, 2: 3}[b.lod], "beam", tone=0.45,
         caps=(False, True), lumpy=0.12 if b.lod == 0 else 0)
    if b.lod == 2:
        return
    for s, h in ((-1, 0.17), (1, 0.13)):
        pole(b, [crotch + V((0, -0.05, 0)), crotch + V((0, 0.035, s * 0.055)), crotch + V((0.008 * s, h, s * 0.082))],
             [0.032, 0.027, 0.014], 6 if b.lod == 0 else 4, "beam", tone=0.5, caps=(False, True))


def lean_stains(p):
    return stained(p + V((5, 0, 2)))


def tent_b(b):
    nu, nv = {0: (12, 9), 1: (6, 4), 2: (2, 1)}[b.lod]
    vs = [-0.1, 0.0] + [j / nv for j in range(1, nv + 1)] if b.lod < 2 else [0.0, 0.5, 1.0]
    grid = [[lean_point(i / nu, v) for v in vs] for i in range(nu + 1)]
    n = cloth(b, grid, lambda p: (0, 1, -0.7), "linen", 0.2, lean_stains, inner=0.62)
    for x in (-1.2, 1.2):
        forked(b, x, x)
        if b.lod == 0:
            collar(b, (x * 1.07, LH, LZ), (1, 0, 0), 0.05, 0.05)
    pts = [V((-1.45, LH + 0.012, LZ + 0.008)), V((-0.6, LH - 0.012, LZ)), V((0, LH - 0.028, LZ)), V((0.6, LH - 0.012, LZ - 0.006)),
           V((1.43, LH + 0.006, LZ))]
    if b.lod == 2:
        pts = [pts[0], pts[2], pts[-1]]
    pole(b, pts, 0.037, {0: 8, 1: 5, 2: 3}[b.lod], "beam", tone=0.55, lumpy=0.1 if b.lod == 0 else 0)

    # stones along the foot
    rnd = R("foot")
    for i in range(7 if b.lod < 2 else 0):
        u = (i + 0.5) / 7 + rnd.uniform(-0.03, 0.03)
        p = lean_point(u, 1.0)
        w = rnd.uniform(0.17, 0.3)
        rock(b, (p.x, 0.045, p.z + rnd.uniform(0.0, 0.05)), (w, w * rnd.uniform(0.55, 0.7), w * rnd.uniform(0.7, 0.9)),
             rnd.uniform(-0.5, 0.5), rnd.uniform(0.1, 0.35), ("foot", i), moss=0.2)
    cols_b(b)
    if b.lod == 2:
        return

    k = nu / 12, len(vs) / 11
    patch(b, grid, n, 1.4 * k[0], 4.1 * k[0], 3.2 * k[1], 5.8 * k[1], 0.48, 11)
    patch(b, grid, n, 7.3 * k[0], 10.2 * k[0], 6.1 * k[1], 8.4 * k[1], 0.0, 12)
    patch(b, grid, n, 8.6 * k[0], 9.8 * k[0], 2.3 * k[1], 3.5 * k[1], 0.38, 13)
    if b.lod == 0:
        # the front corners are lashed to the pole
        for u in (0.02, 0.98):
            collar(b, (lean_point(u, 0).x, LH + 0.012 - 0.008, LZ), (1, 0, 0), 0.058, 0.025, tone=0.1)

    mound(b, -1.08, 1.05, -0.62, 0.66, 0.06, 7 if b.lod == 0 else 2, 5 if b.lod == 0 else 2, "straw", 0.24, "lean")
    if b.lod == 0:
        wisps(b, 90, -1.0, 1.0, -0.6, 0.72, 0.055, "lean")
    blanket(b, (-0.3, 0.02), 1.35, 0.72, -0.07, 0.3, "c", 0.084)
    if b.lod == 0:
        roll(b, 0.74, 0.06, 0.0, math.pi / 2 + 0.12, None, "wool", 0.4, length=0.55, r=0.1, flap=0.1, seed=5)


def cols_b(b):
    b.col_box(-1.26, 1.26, 0.0, 0.4, -1.12, -0.66)
    b.col_box(-1.26, 1.26, 0.4, 0.85, -0.74, -0.32)
    b.col_box(-1.26, 1.26, 0.85, 1.25, -0.32, 0.18)
    for x in (-1.2, 1.2):
        b.col_box(x - 0.06, x + 0.06, 0.0, 1.55, LZ - 0.06, LZ + 0.06)


# ------------------------------------------------------------------ the fire


def ash_bed(b):
    rnd = R("ash")
    n = 16 if b.lod == 0 else 8
    rows = [(0.0, 0.05), (0.09, 0.048), (0.18, 0.04), (0.28, 0.03), (0.43, 0.004)] if b.lod == 0 else [(0.0, 0.04), (0.43, 0.006)]

    def at(k, r, y):
        a = TAU * k / n
        rr = r * (1 + 0.14 * fbm((math.cos(a) * 2, r * 7, math.sin(a) * 2), 1.0))
        return V((math.cos(a) * rr, y + (0.012 * fbm((math.cos(a) * r, 0, math.sin(a) * r), 14) if r else 0), math.sin(a) * rr))

    pts = [[at(k, r, y) for k in range(n)] for r, y in rows]

    def shade(p):
        # white ash in patches, black where it was damped
        g = 0.48 + 1.3 * fbm(p, 7, 3) + 0.6 * fbm(p, 15, 8) - 0.25 * (1 - smooth(0.05, 0.2, math.hypot(p.x, p.z)))
        return clamp(g - 0.3 * smooth(0.22, 0.4, math.hypot(p.x, p.z)), 0.2, 0.85)

    for i in range(len(rows) - 1):
        for k in range(n):
            j = (k + 1) % n
            for q in ([pts[i][k], pts[i + 1][k], pts[i + 1][j]], [pts[i][k], pts[i + 1][j], pts[i][j]]):
                if (q[1] - q[0]).cross(q[2] - q[0]).length < 1e-7:
                    continue
                quad(b, q, "rubble", uv=[(PLAIN[0] + p.x * 0.07, PLAIN[1] + p.z * 0.07) for p in q], tone=0.25, grime=[shade(p) for p in q], want=UP)
    if b.lod:
        return
    for i in range(17):  # broken ends of charcoal
        a, q = rnd.uniform(0, TAU), 0.04 + rnd.random() * 0.26
        p = V((math.cos(a) * q, 0.052 - q * 0.08, math.sin(a) * q))
        d = V((rnd.uniform(-1, 1), rnd.uniform(-0.15, 0.25), rnd.uniform(-1, 1))).normalized() * rnd.uniform(0.025, 0.075)
        pole(b, [p - d / 2, p + d / 2], [rnd.uniform(0.008, 0.019), rnd.uniform(0.007, 0.015)], 4, "coal", tone=rnd.uniform(0.2, 0.8))


def charred(b, a, r0, r1, y0, y1, rad, key):
    """A log pushed into the fire: bark outside, black and checked towards the middle."""
    rnd = R("log", key)
    d = V((math.cos(a), 0, math.sin(a)))
    p0 = d * r0 + V((0, y0, 0))
    p1 = d * r1 + V((0, y1, 0))
    sides = {0: 8, 1: 5, 2: 3}[b.lod]
    mid = p0.lerp(p1, 0.55)
    if b.lod == 2:
        pole(b, [p0, p1], rad, 3, "coal", tone=0.5)
        return
    lumpy = 0.18 if b.lod == 0 else 0
    pole(b, [p0, p0.lerp(mid, 0.5) + V((0, rnd.uniform(-0.004, 0.008), 0)), mid], [rad * 0.6, rad * 0.86, rad * 0.95], sides, "coal",
         tone=0.55, caps=(True, False), lumpy=lumpy)
    pole(b, [mid, mid.lerp(p1, 0.5), p1], [rad * 0.97, rad * 1.04, rad], sides, "beam", tone=0.3,
         grime=lambda p: 0.3 + 0.7 * smooth(0.18, 0.4, math.hypot(p.x, p.z)), caps=(False, True), lumpy=lumpy)


def link(b, c, r_, h, turn):
    """One link of a chain."""
    side = V((math.cos(turn), 0, math.sin(turn)))
    face = V((-side.z, 0, side.x))
    path = [V(c) + UP * h / 2, V(c) + side * r_, V(c) - UP * h / 2, V(c) - side * r_]
    w = 0.0055
    rings = []
    for p in path:
        out = (p - V(c)).normalized()
        rings.append([p + out * w, p + face * w, p - out * w, p - face * w])
    for i in range(4):
        a, e = rings[i], rings[(i + 1) % 4]
        for k in range(4):
            j = (k + 1) % 4
            quad(b, [a[k], a[j], e[j], e[k]], "iron", tone=0.5, want=(a[k] + a[j]) / 2 - path[i])


def kettle(b, y):
    """A bellied iron pot with its bottom at y."""
    n = {0: 14, 1: 8, 2: 6}[b.lod]
    prof = [(0.0, 0.0), (0.085, 0.008), (0.135, 0.055), (0.142, 0.105), (0.118, 0.165), (0.108, 0.19), (0.125, 0.205)]
    if b.lod:
        prof = [(0.0, 0.0), (0.135, 0.055), (0.11, 0.18), (0.125, 0.205)]
    if b.lod == 2:
        prof = [(0.05, 0.0), (0.14, 0.09), (0.125, 0.205)]
    rings = [loop((0, y + h, 0), max(r, 0.002), n) for r, h in prof]
    skin(b, rings, "iron", lambda i, k, p: (p.x, -0.05 if i < 2 else 0, p.z), tone=0.3, grime=lambda i, k: 0.3 if i < 3 else 0.6)
    quad(b, loop((0, y + 0.165, 0), 0.114, n), "iron", tone=0.1, grime=0.3, want=UP)
    if b.lod == 2:
        return
    skin(b, [loop((0, y + 0.205, 0), 0.125, n), loop((0, y + 0.2, 0), 0.11, n), loop((0, y + 0.165, 0), 0.113, n)], "iron",
         lambda i, k, p: (-p.x, 0.5, -p.z), tone=0.55, grime=0.8)
    bail = [V((math.cos(math.pi * i / 8) * 0.128, y + 0.19 + math.sin(math.pi * i / 8) * 0.115, 0)) for i in range(9)]
    pole(b, bail, 0.006, 4, "iron", tone=0.55, caps=(False, False))


def campfire(b):
    b.foot = False
    rnd = R("ring")
    count = 13 if b.lod < 2 else 7
    sizes = [rnd.uniform(0.7, 1.3) for _ in range(count)]
    a = 0.3
    for i, w in enumerate(sizes):
        span = TAU * w / sum(sizes)
        a += span / 2
        r = 0.43 + rnd.uniform(-0.015, 0.025)
        long = span * r * 1.06
        hgt = 0.09 + 0.08 * (w - 0.6) + rnd.uniform(-0.01, 0.02)
        rock(b, (math.cos(a) * r, hgt * 0.34, math.sin(a) * r), (long, hgt, 0.14 + rnd.uniform(-0.02, 0.04)),
             math.pi / 2 - a + rnd.uniform(-0.2, 0.2), rnd.uniform(0.05, 0.35), ("ring", i), scorch=(0, 0.1, 0))
        a += span / 2
    ash_bed(b)
    for i, (ang, r0, r1, y1, rad) in enumerate(((0.55, 0.06, 0.46, 0.058, 0.036), (2.2, 0.08, 0.5, 0.055, 0.042),
                                                (3.75, 0.05, 0.47, 0.062, 0.034), (5.3, 0.1, 0.44, 0.05, 0.03))):
        if b.lod < 2 or i < 3:
            charred(b, ang, r0, r1, y1, 0.105, rad, i)  # low at the middle, resting up on the stones

    # the tripod: three poles crossing near the top
    cross = 1.43
    for i, ang in enumerate((math.radians(90 + 62), math.radians(90 - 62), math.radians(270))):
        d = V((math.cos(ang), 0, math.sin(ang)))
        foot = d * 0.66 + V((0, -0.05, 0))
        meet = d * 0.022 + V((0, cross, 0))
        top = meet + (meet - foot).normalized() * (0.13 + 0.03 * i)
        pts = [foot, foot.lerp(meet, 0.5) + d * 0.008, meet, top]
        if b.lod:
            pts = [foot, top]
        pole(b, pts, [0.03, 0.027, 0.023, 0.018][-len(pts):], {0: 7, 1: 4, 2: 3}[b.lod], "beam", tone=0.5,
             grime=lambda p: 1.0 - 0.45 * math.exp(-((p.y - 0.55) / 0.45) ** 2), caps=(False, True))
    if b.lod == 0:
        collar(b, (0, cross - 0.012, 0), (0.15, 1, 0.1), 0.055, 0.085, tone=0.15)
        low = 0.86
        k = 14
        for i in range(k):
            link(b, (0, low + (cross - 0.06 - low) * (i + 0.5) / k, 0), 0.013, (cross - 0.06 - low) / k + 0.017, i % 2 * math.pi / 2 + 0.2)
        pole(b, [(0.0, 0.875, 0), (0.02, 0.845, 0), (0.012, 0.815, 0), (-0.008, 0.822, 0)], 0.006, 4, "iron", tone=0.55)
    else:
        pole(b, [(0, 0.82, 0), (0, cross, 0)], 0.008, 3, "iron", tone=0.4, caps=(False, False))
    kettle(b, 0.52)
    b.col_box(-0.52, 0.52, 0.0, 0.18, -0.52, 0.52)


# ------------------------------------------------------------------ the log


# the edge of the bark, station by station: how far it strays round the log (radians), one side and the other
PEEL = ((0.1, -0.3, 0.22, -0.05, 0.38, 0.12, -0.34, 0.05, -0.1), (-0.2, 0.18, 0.3, -0.28, -0.05, 0.34, 0.1, -0.22, 0.15))


def log_seat(b):
    n, segs = {0: (12, 8), 1: (8, 4), 2: (5, 1)}[b.lod]
    xs = [-0.85 + 1.7 * i / segs for i in range(segs + 1)]
    if b.lod == 0:
        xs = [-0.85, -0.64, -0.39, -0.14, 0.0, 0.23, 0.45, 0.67, 0.85]
    seed = V((3.1, 7.7, 1.9))
    cuts = (round(n * 0.27), n - round(n * 0.18))  # bare above these two edges of the ring
    rings = []
    for i, x in enumerate(xs):
        row = []
        for k in range(n):
            a = TAU * k / n + math.pi / 2  # k = 0 is the top
            for side, cut in enumerate(cuts):
                if k == cut:
                    a += PEEL[side][round(i / segs * 8)]
            r = 0.224 * (1 - 0.035 * x) * (1 + 0.1 * noise.noise(V((x * 2.5, math.cos(a) * 2, math.sin(a) * 2)) + seed))
            z, y = math.cos(a) * r * 1.03, 0.19 + math.sin(a) * r
            top = 0.4 - (0.008 * abs(noise.noise(V((x * 4, z * 9, 0)))) if x else 0.0)
            if y > top - 0.012 or (k == 0 and b.lod < 2):
                y = top  # worn flat where they sit
            y = max(y, -0.04)
            jag = 0.028 * noise.noise(V((k * 1.9, i, 0.5))) if i in (0, len(xs) - 1) else 0.0
            row.append(V((x + jag, y, z)))
        rings.append(row)
    g = b.group()
    for i in range(len(xs) - 1):
        for k in range(n):
            j = (k + 1) % n
            q = [rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k]]
            out = (q[0] + q[1] + q[2] + q[3]) / 4 - V(((xs[i] + xs[i + 1]) / 2, 0.19, 0))
            turned = (q[1] - q[0]).cross(q[3] - q[0]).dot(out) < 0
            girth = 0.224 * TAU / n
            us = [k, k + 1, k + 1, k]  # round the log, for each corner of q
            if k < cuts[0] or k >= cuts[1]:  # bare: the plank sheet's grain runs along u
                uv = [(p.x / 1.6, ((t - n) if k >= cuts[1] else t) * girth / 2.4 + 0.42) for p, t in zip(q, us)]
                tone = [0.22 + 0.36 * smooth(0.27, 0.4, p.y) for p in q]
                grime = [clamp(0.75 + 0.7 * fbm(p, 5, 1), 0.4, 1.0) for p in q]
                mat = "plank"
            else:
                uv = [(t * girth / 0.6, p.x / 0.9) for p, t in zip(q, us)]
                tone, grime, mat = 0.3, 0.75, "beam"
            if turned:
                q, uv = q[::-1], uv[::-1]
                tone, grime = (v[::-1] if isinstance(v, list) else v for v in (tone, grime))
            b.face(q, mat, uv=uv, tone=tone, grime=grime, group=g)
    for i, way in ((0, -1), (len(xs) - 1, 1)):
        ring = rings[i]
        mid = V((xs[i] + way * 0.008, 0.185, 0.012))
        heart = [mid.lerp(p, 0.55) for p in ring]
        for k in range(n):
            j = (k + 1) % n

            def end(q, tone, grime):
                # inside one board of the sheet, so that no joint crosses the end
                quad(b, q, "plank", uv=[(p.z / 1.3 + 0.4 + i * 0.03, 0.386 + (p.y + 0.04) * 0.21) for p in q], tone=tone, grime=grime,
                     want=(way, 0, 0))

            if b.lod == 0:
                end([ring[k], ring[j], heart[j], heart[k]], 0.14, 0.45)
                end([heart[k], heart[j], mid], 0.45, 0.8)
            else:
                end([ring[k], ring[j], mid], 0.25, 0.65)
    if b.lod == 0:  # stubs of the limbs that were lopped off
        for x, a, ln in ((-0.5, 2.55, 0.1), (0.42, 0.35, 0.075), (0.62, 3.3, 0.06)):
            d = V((0.25, math.sin(a), math.cos(a))).normalized()
            p = V((x, 0.19, 0)) + V((0, math.sin(a), math.cos(a))) * 0.19
            pole(b, [p, p + d * ln], [0.042, 0.028], 7, "beam", tone=0.25, grime=0.8, caps=(False, True), end_mat="plank")
    b.col_box(-0.85, 0.85, 0.0, 0.4, -0.21, 0.21)


# ------------------------------------------------------------------ the loot


def chest(b):
    """An iron bound chest with its lid thrown back; 0.74 wide, 0.44 deep, about its own origin."""
    w, d, h = 0.74, 0.44, 0.38
    x, z = w / 2, d / 2
    iron = dict(mat="iron", tone=0.55, ch=0.0)
    if b.lod:
        plank(b, (-x, h / 2 + 0.02, 0), (x, h / 2 + 0.02, 0), d, h, mat="boards", tone=0.4, ch=0.0)
    else:
        for s in (-1, 1):
            for i, y in enumerate((0.095, 0.287)):
                plank(b, (-x, y, s * (z - 0.018)), (x, y, s * (z - 0.018)), 0.036, 0.188, up=(0, 1, 0), mat="plank",
                      tone=0.22 + 0.1 * i, ch=0.005, key=("chest", s, i))
            plank(b, (s * (x - 0.018), 0.2, -z + 0.036), (s * (x - 0.018), 0.2, z - 0.036), 0.036, 0.374, mat="plank", tone=0.2, ch=0.0)
            for t in (-1, 1):  # corner irons and feet
                plank(b, (s * (x - 0.02), 0.0, t * (z - 0.02)), (s * (x - 0.02), h + 0.006, t * (z - 0.02)), 0.056, 0.056, up=(0, 0, 1), **iron)
        quad(b, [(-x + 0.03, 0.2, -z + 0.03), (x - 0.03, 0.2, -z + 0.03), (x - 0.03, 0.2, z - 0.03), (-x + 0.03, 0.2, z - 0.03)],
             "boards", tone=0.1, grime=0.3, want=UP)
        for u in (-0.2, 0.2):
            plank(b, (u, 0.02, z + 0.004), (u, h + 0.004, z + 0.004), 0.045, 0.008, up=(0, 0, 1), **iron)
            for yy in (0.05, 0.14, 0.26, 0.35):
                timber_nail(b, (u, yy, z + 0.009), (0, 0, 1))
        plank(b, (0, 0.27, z + 0.01), (0, 0.375, z + 0.01), 0.075, 0.012, up=(0, 0, 1), **iron)  # the lock plate, forced
    # the lid, hinged at the back and leaning past upright
    tip = math.radians(-108)
    with b.at(0, h + 0.012, -z):
        old = b.m
        b.m = b.m @ Matrix.Translation((0, 0.012, 0.04)) @ Matrix.Rotation(tip, 4, "X")
        if b.lod:
            plank(b, (-x, 0.03, z), (x, 0.03, z), d, 0.05, mat="boards", tone=0.35, ch=0.0)
        else:
            for i, (zz, lift) in enumerate(((0.074, 0.028), (0.22, 0.047), (0.366, 0.028))):
                plank(b, (-x, lift, zz), (x, lift, zz), 0.146, 0.034, mat="plank", tone=0.25 + 0.06 * i, ch=0.008, key=("lid", i))
            for u in (-0.2, 0.2):
                for a, c in (((u, 0.047, 0.0), (u, 0.072, 0.22)), ((u, 0.072, 0.22), (u, 0.047, d))):
                    plank(b, a, c, 0.045, 0.008, **iron)
            for s in (-1, 1):
                plank(b, (s * (x - 0.014), 0.012, 0.01), (s * (x - 0.014), 0.012, d - 0.01), 0.028, 0.034, mat="boards", tone=0.3, ch=0.0)
        b.m = old
    if b.lod == 2:
        return
    # a length of dyed cloth dragged half out over the front
    nu = 6 if b.lod == 0 else 2
    prof = [(0.25, -0.04), (0.372, 0.06), (0.405, z - 0.05), (0.4, z + 0.012), (0.33, z + 0.035), (0.21, z + 0.03), (0.1, z + 0.045)]
    grid = []
    for i in range(nu + 1):
        u = i / nu
        row = []
        for j, (yy, zz) in enumerate(prof):
            fold = math.sin(u * 13 + j * 0.4) * 0.018 * smooth(1, 4, j)
            row.append(V((-0.14 + u * (0.34 - 0.012 * j) + 0.012 * j, yy + (0.06 * math.sin(u * 4 + 1) if j == 6 else 0) + 0.012 * (j < 2) * math.sin(u * 9),
                          zz + fold)))
        grid.append(row)
    drape_dyed(b, grid)


def drape_dyed(b, grid):
    """cloth() over a plain patch of the painted sheet, so that its pictures stay off it."""
    nrm = normals_of(grid, lambda p: (0, 1, 1))
    ni, nj = len(grid), len(grid[0])
    u0, v0, u1, v1 = goods.MADDER
    for i in range(ni - 1):
        for j in range(nj - 1):
            c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            for tri in ((c[0], c[1], c[2]), (c[0], c[2], c[3])):
                pts = [grid[a][e] for a, e in tri]
                ns = [nrm[a][e] for a, e in tri]
                uv = [(u0 + (u1 - u0) * a / (ni - 1), v0 + (v1 - v0) * e / (nj - 1)) for a, e in tri]
                quad(b, pts, "painted", ns, uv, tone=0.34, grime=0.85)
                quad(b, [p - n * 0.006 for p, n in zip(pts, ns)], "painted", [-n for n in ns], uv, tone=0.3, grime=0.6)


def timber_nail(b, p, n):
    if b.lod:
        return
    p, n = V(p), V(n)
    ring = [p + V((math.cos(q) * 0.011, math.sin(q) * 0.011, 0)) for q in (0.5, 2.6, 4.7)]
    for i in range(3):
        quad(b, [ring[i], ring[(i + 1) % 3], p + n * 0.006], "iron", tone=0.75, want=n)


def small_cask(b, r, h):
    n = {0: 12, 1: 8, 2: 6}[b.lod]
    fs = (0.0, 0.14, 0.36, 0.64, 0.86, 1.0) if b.lod == 0 else (0.0, 0.5, 1.0)
    rad = lambda f: r * (0.8 + 0.2 * math.sin(math.pi * (0.06 + 0.88 * f)))
    rnd = R("cask")
    at = lambda k, f, d=0.0: V((math.cos(TAU * k / n) * (rad(f) + d), f * h, math.sin(TAU * k / n) * (rad(f) + d)))
    out = lambda k: V((math.cos(TAU * k / n), 0, math.sin(TAU * k / n)))
    for k in range(n):
        tn, u0 = 0.35 + rnd.uniform(-0.14, 0.14), rnd.randrange(9) / 9 + 0.012
        for f0, f1 in zip(fs, fs[1:]):
            quad(b, [at(k, f0), at(k + 1, f0), at(k + 1, f1), at(k, f1)], "boards", [out(k), out(k + 1), out(k + 1), out(k)],
                 uv=[(u0, f0 * h / 2), (u0 + 0.05, f0 * h / 2), (u0 + 0.05, f1 * h / 2), (u0, f1 * h / 2)], tone=tn)
        if b.lod == 0:
            a, c = at(k, 1.0), at(k + 1, 1.0)
            ia, ic = at(k, 1.0, -0.022), at(k + 1, 1.0, -0.022)
            quad(b, [a, c, ic, ia], "plank", tone=tn + 0.15, want=UP)
            quad(b, [ia, ic, ic - UP * 0.025, ia - UP * 0.025], "boards", tone=tn - 0.1, grime=0.5, want=-out(k + 0.5))
    head = [at(k, 1.0, -0.022) - UP * (0.025 if b.lod == 0 else 0) for k in range(n)]
    quad(b, head, "plank", uv=[(p.x / 0.9 + 0.4, p.z / 0.9 + 0.2) for p in head], tone=0.3, grime=0.75, want=UP)
    if b.lod == 2:
        return
    for f, wide in ((0.05, 0.034), (0.27, 0.028), (0.73, 0.028), (0.95, 0.034)):
        f0, f1 = f - wide / 2 / h, f + wide / 2 / h
        for k in range(n):
            quad(b, [at(k, f0, 0.004), at(k + 1, f0, 0.004), at(k + 1, f1, 0.004), at(k, f1, 0.004)], "iron",
                 [out(k), out(k + 1), out(k + 1), out(k)], tone=0.55)


def bag(b, r, h, key, lying=False):
    """A sack about its own origin: slumped, creased, tied at the neck; lying it rests on its side, neck to +x."""
    rnd = R("bag", key)
    n = {0: 12, 1: 8, 2: 5}[b.lod]
    prof = [(0.55, 0.0), (0.97, 0.04), (1.07, 0.18), (1.0, 0.38), (0.9, 0.58), (0.72, 0.74), (0.4, 0.85), (0.19, 0.89), (0.36, 1.0)]
    if b.lod == 1:
        prof = [prof[0], prof[2], prof[4], prof[7], prof[8]]
    if b.lod == 2:
        prof = [prof[0], prof[2], prof[7]]
    seed = rnd.uniform(0, 30)
    rings = []
    for i, (q, f) in enumerate(prof):
        row = []
        for k in range(n):
            a = TAU * k / n
            cs, sn = math.cos(a), math.sin(a)
            k_ = 1 + 0.17 * fbm((cs * 1.6, f * 3, sn * 1.6), 1.0, seed) + (0.14 * math.sin(a * 5 + seed) * smooth(0.5, 0.9, f))
            p = V((math.copysign(abs(cs) ** 0.8, cs) * q * r * k_ * 1.06, f * h, math.copysign(abs(sn) ** 0.8, sn) * q * r * k_ * 0.86))
            if f > 0.95:
                p.y += 0.035 * fbm((k * 1.7, 0, 0), 1.0, seed)
            p.x += r * 0.16 * f * f
            if lying:  # over on its broad side
                p = V((p.y - h * 0.5, max(p.z * 0.78 + r * 0.6, 0.008), p.x))
                p.y *= 1 - 0.14 * math.exp(-((p.x / (h * 0.3)) ** 2))
            row.append(p)
        rings.append(row)
    centre = [sum(r_, V((0, 0, 0))) / n for r_ in rings]
    tone = rnd.uniform(0.0, 0.2)
    dirt = lambda i, k: clamp((0.5 if i == 0 else 0.62 if i == 1 else 0.92) + 0.35 * fbm((i, k, seed), 0.7) - (0.2 if i == len(prof) - 2 else 0), 0.3, 1)
    skin(b, rings, "wool", lambda i, k, p: p - centre[i], tone=tone, grime=dirt)
    quad(b, rings[0], "wool", tone=tone, grime=0.4, want=centre[0] - centre[1])
    if b.lod == 2:
        return
    quad(b, [p.lerp(centre[-1], 0.05) - (centre[-1] - centre[-2]) * 0.25 for p in rings[-1]], "wool", tone=tone, grime=0.35,
         want=centre[-1] - centre[-2])
    neck = rings[-2]
    rope(b, [p + (p - centre[-2]) * 0.15 for p in neck + neck[:1]], 0.008, 0.2, sides=3, caps=(False, False))


def camp_loot(b):
    with Tilt(b, (-0.45, 0, -0.14), 0.12):
        chest(b)
    with b.at(0.2, -0.008, -0.27):
        small_cask(b, 0.19, 0.46)
    with Tilt(b, (0.64, 0, -0.2), -0.7):
        bag(b, 0.2, 0.55, "up")
    with Tilt(b, (0.48, 0, 0.27), 2.85):
        bag(b, 0.17, 0.5, "down", lying=True)
    with Tilt(b, (-0.04, 0, 0.29), -0.25):
        if b.lod < 2:
            wicker(b, 0.13, 0.17, 0.19, sides=11, rows=4, tone=0.3)
        else:
            skin(b, [loop((0, y, 0), r, 6) for y, r in ((0, 0.13), (0.19, 0.17))], "straw", lambda i, k, p: (p.x, 0, p.z), tone=0.3)
        if b.lod == 0:  # odds of pewter and iron shoved in it
            for x, z, prof in ((-0.03, 0.02, ((0.04, 0.1), (0.062, 0.15), (0.045, 0.2), (0.026, 0.245), (0.04, 0.275))),
                               (0.07, -0.04, ((0.028, 0.12), (0.045, 0.21)))):
                rings = [loop((x, y, z), rr, 8) for rr, y in prof]
                skin(b, rings, "iron", lambda i, k, p, x=x, z=z: (p.x - x, 0, p.z - z), tone=0.95)
                quad(b, loop((x, prof[-1][1] - 0.012, z), prof[-1][0] * 0.9, 8), "iron", tone=0.0, grime=0.3, want=UP)
            pole(b, [(-0.075, 0.25, 0.02), (-0.115, 0.23, 0.02), (-0.108, 0.18, 0.02), (-0.082, 0.155, 0.02)], 0.008, 3, "iron", tone=0.95)
    # a bundle of cloth, corded
    bx, bz = -0.6, 0.31
    if b.lod == 2:
        plank(b, (bx - 0.2, 0.08, bz), (bx + 0.2, 0.08, bz), 0.26, 0.16, mat="wool", tone=0.3, ch=0.0)
    else:
        folded(b, bx, 0.0, bz, 0.18, 0.46, 0.3, 0.1, None, "wool", 0.1, 2 if b.lod == 0 else 1)
        if b.lod == 0:
            roll(b, bx + 0.02, 0.095, bz - 0.01, 0.3, None, "wool", 0.55, length=0.4, r=0.064, flap=0)
            with Tilt(b, (bx + 0.02, 0, bz - 0.01), 0.3):
                for x in (-0.11, 0.1):
                    rope(b, [(x, 0.01, 0.157), (x, 0.102, 0.155), (x, 0.11, 0.078), (x, 0.178, 0.052), (x, 0.205, 0), (x, 0.178, -0.052),
                             (x, 0.11, -0.078), (x, 0.102, -0.155), (x, 0.01, -0.157)], 0.006, 0.15, sides=3, caps=(False, False))
    b.col_box(-0.83, -0.07, 0.0, 0.42, -0.4, 0.1)
    b.col_box(0.0, 0.4, 0.0, 0.46, -0.46, -0.08)
    b.col_box(0.43, 0.86, 0.0, 0.55, -0.4, 0.0)
    b.col_box(-0.86, -0.34, 0.0, 0.24, 0.14, 0.48)
    b.col_box(-0.22, 0.14, 0.0, 0.2, 0.11, 0.47)
    b.col_box(0.2, 0.76, 0.0, 0.26, 0.11, 0.45)


# ------------------------------------------------------------------ the hide


def hide_frame(b):
    lean = math.radians(-11)  # back from the upright
    sides = {0: 6, 1: 4, 2: 3}[b.lod]
    old = b.m
    b.m = b.m @ Matrix.Translation((0, 0, 0.12)) @ Matrix.Rotation(lean, 4, "X")
    for i, s in enumerate((-1, 1)):
        pts = [(s * 0.6, -0.04, 0), (s * 0.592, 0.76, -0.008 * s), (s * 0.61, 1.55, 0)]
        pole(b, pts if b.lod == 0 else pts[::2], [0.034, 0.03, 0.026][::1 if b.lod == 0 else 2], sides, "beam", tone=0.45, caps=(False, True))
    for y, r, t in ((0.17, 0.028, 0.012), (1.45, 0.025, -0.01)):
        pts = [(-0.68, y - t, 0.055), (0.0, y + 0.006, 0.05), (0.67, y + t, 0.055)]
        pole(b, pts if b.lod == 0 else pts[::2], r, sides, "beam", tone=0.55)
        for s in (-1, 1):
            if b.lod < 2:
                collar(b, (s * 0.598, y, 0.026), (0, 1, 0.25), 0.05, 0.07)

    # the hide: a skin's outline with its legs drawn out to the corners, (x, y) round from the neck
    edge = [(0.0, 1.35), (0.13, 1.31), (0.27, 1.27), (0.5, 1.37), (0.44, 1.19), (0.36, 1.03), (0.4, 0.8), (0.34, 0.6), (0.41, 0.43),
            (0.49, 0.25), (0.28, 0.34), (0.1, 0.3), (0.02, 0.21), (-0.09, 0.3), (-0.27, 0.33), (-0.47, 0.26), (-0.4, 0.45),
            (-0.33, 0.62), (-0.41, 0.83), (-0.36, 1.05), (-0.45, 1.2), (-0.49, 1.38), (-0.27, 1.27), (-0.13, 1.32)]
    if b.lod:
        edge = [edge[i] for i in (0, 3, 6, 9, 12, 15, 18, 21)]
    mid = (0.0, 0.82)
    fracs = (1.0, 0.82, 0.45) if b.lod == 0 else (1.0,)

    def at(p, f):
        x, y = mid[0] + (p[0] - mid[0]) * f, mid[1] + (p[1] - mid[1]) * f
        belly = -0.035 * (1 - f * f) + 0.012 * fbm((x * 3, y * 3, 2), 1.3) * (1 - f * 0.5)
        return V((x, y, 0.028 + belly))

    rings = [[at(p, f) for p in edge] for f in fracs]
    centre = at(mid, 0.0)
    off = b.off()

    def face(q, f):
        uv = [(p.x / 0.9 + off[0], p.y / 0.9 + off[1]) for p in q]
        gr = [clamp(0.8 + 0.5 * fbm(p, 4, 5) - (0.3 if f else 0.0), 0.35, 1.0) for p in q]
        quad(b, q, "leather", uv=uv, tone=1.0, grime=gr, want=(0, 0, 1))
        quad(b, [p - V((0, 0, 0.006)) for p in q], "leather", uv=uv, tone=0.35, grime=[g * 0.8 for g in gr], want=(0, 0, -1))

    n = len(edge)
    for k in range(n):
        j = (k + 1) % n
        for i in range(len(rings) - 1):
            face([rings[i][k], rings[i][j], rings[i + 1][j]], i == 0)
            face([rings[i][k], rings[i + 1][j], rings[i + 1][k]], i == 0)
        face([rings[-1][k], rings[-1][j], centre], False)

    # laced to the frame
    if b.lod < 2:
        for k, p in enumerate(rings[0]):
            x, y = p.x, p.y
            if y > 1.24 and abs(x) < 0.45:
                to = V((x * 1.12 + 0.02, 1.45, 0.055))
            elif y < 0.36 and abs(x) < 0.4:
                to = V((x * 1.14 - 0.015, 0.17, 0.055))
            else:
                to = V((math.copysign(0.598, x), y + (y - mid[1]) * 0.16, 0.012))
            rope(b, [p + (V((x - mid[0], y - mid[1], 0))) * -0.03, to], 0.0055, 0.45, sides=3, caps=(False, False))
    b.m = old

    # two props behind
    for s in (-1, 1):
        head = V((s * 0.56, 1.22, 0.12 - 1.22 * math.sin(-lean) - 0.035))
        pole(b, [(s * 0.66, -0.05, -0.62), head], [0.028, 0.022], sides, "beam", tone=0.35, caps=(False, True))
        if b.lod == 0:
            collar(b, head, (s * 0.06, 0.85, 0.5), 0.04, 0.05)
    b.col_box(-0.68, 0.68, 0.0, 1.52, -0.19, 0.14)


KITS = {"tent_a": tent_a, "tent_b": tent_b, "campfire": campfire, "log_seat": log_seat, "camp_loot": camp_loot,
        "hide_frame": hide_frame}

if __name__ == "__main__":
    for name in sys.argv[1:] or KITS:
        build_kit(name, KITS[name], amp=0.0)
