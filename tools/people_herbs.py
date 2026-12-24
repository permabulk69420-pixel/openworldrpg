"""The herbalist: a lean, sun-browned woman of about 45 who works a mortar behind her counter."""
import types
import numpy as np
from mathutils import Vector
from scipy.spatial import cKDTree
import people_geo as G
import people_bake as B
import people_anim as A
import people_hair as H
from people_wear import Person, high_of, roll, panel
from people_cast import v, TAU, garment, seams, fold_shade, collar, kerchief_edges, belt

norm, sstep = G.norm, G.sstep

TOP, MORTAR = 1.02, 0.42                # her counter's top; how far ahead the mortar's middle is
HAIR, GREY = (0.085, 0.055, 0.038), (0.40, 0.38, 0.35)


def mix(col, to, k):
    col += (np.asarray(to) - col) * np.clip(k, 0, 1)[:, None]
    return col


def two_sided(V, F, lift=0.0011):
    """A flat leaf seen from both sides (the game culls back faces)."""
    V = np.asarray(V, float)
    n = norm(np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]]))
    k = len(V)
    return np.vstack([V + n * lift, V - n * lift]), [list(f) for f in F] + [[i + k for i in f[::-1]] for f in F]


def leaf(base, along, wide, length, width):
    a, w = norm(along), norm(wide - norm(along) * np.dot(norm(along), wide))
    mid = base + a * length * 0.45
    fold = np.cross(a, w) * width * 0.25
    return two_sided([base, mid + w * width / 2 + fold, base + a * length, mid - w * width / 2 + fold],
                     [[0, 1, 2], [0, 2, 3]])


# ---------------------------------------------------------------- hair
def front_hair(p, skin, head_high, value):
    """Hair drawn back from a middle parting, showing in front of the kerchief and over the temples."""
    def mask(P):
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        cy = p.head_j[1]
        th = np.abs(np.arctan2(P[:, 0], -(y - (cy - 0.005))))
        line = np.interp(th, [0, 0.6, 0.95, 1.25, 1.5, 1.75, 2.0, np.pi], [0.059, 0.062, 0.040, -0.008, 0.014, -0.022, -0.050, -0.070])
        m = sstep(-0.012, 0.010, z - p.eye_z - line + (B.vnoise(P, 90, 43) - 0.5) * 0.003) * sstep(0.022, 0.009, value(P))
        ear = (sstep(0.060, 0.067, x) * sstep(p.eye_z + 0.022, p.eye_z + 0.008, z)
               * sstep(cy - 0.026, cy - 0.014, y) * sstep(cy + 0.028, cy + 0.018, y))
        return m * (1 - ear)

    def strands(P, fa, fb, seed):
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        x = np.sqrt(x * x + 0.006 ** 2)                       # no kink at the parting
        wob = B.vnoise(P, 30, seed + 5) * 0.004
        q = np.stack([(y - 0.75 * x + 0.45 * z + wob) * fa, x * fb + z * fb * 0.5, np.sign(P[:, 0]) * 7.0 + 0.5], 1)
        return B.vnoise(q, 1.0, seed)

    def shader(P, N, ao, uv):
        s1, s2 = strands(P, 330, 35, 81), strands(P, 800, 60, 82)
        col = np.array(HAIR) * (0.25 + 1.0 * s1 + 1.05 * s2)[:, None]
        g = sstep(0.66, 0.80, strands(P, 520, 25, 83)) + 0.6 * sstep(0.62, 0.8, strands(P, 200, 18, 84))
        mix(col, np.array(GREY) * (0.7 + 0.6 * s2)[:, None], g * 0.6)
        cover = sstep(0.30, 1.05, mask(P) + (strands(P, 1300, 40, 85) - 0.5) * 0.8)
        cover *= 1 - 0.55 * sstep(0.0019, 0.0004, np.abs(P[:, 0])) * (P[:, 1] < p.head_j[1])          # the parting
        col *= (0.6 + 0.4 * ao)[:, None] * (1 - 0.3 * sstep(0.02, 0.003, np.abs(P[:, 0])))[:, None] ** 0.5
        Q, Nq, _, suv = head_high.lookup(P)
        base, _ = skin(Q, Nq, np.maximum(ao, 0.75), suv)
        col = base + (col - base) * (cover * 0.97)[:, None]
        e = 0.0007
        h = lambda R: strands(R, 330, 35, 81) * 0.0012
        h0 = h(P)
        grad = np.stack([(h(P + np.eye(3)[k] * e) - h0) / e for k in range(3)], 1)
        grad -= N * (grad * N).sum(1)[:, None]
        return col, -grad * (0.45 * cover)[:, None]
    part = p.hair_shell("scalp", mask, 0.28, 0.0012, 0.0052, 640, shader, lumpy=0.0016, density=1.6)
    return part, mask


def loose_strands(p, part, mask):
    cards = H.Cards(p, seed=11)
    cy = p.head_j[1]
    # two or three locks come loose and hang by the cheeks
    for sg, dz, L, lift in ((1, 0.030, 0.095, 0.07), (-1, 0.024, 0.075, 0.09), (-1, 0.036, 0.055, 0.16), (1, 0.014, 0.05, 0.14)):
        hit = p.tree.ray_cast(Vector((sg * 0.3, cy - 0.052, p.eye_z + dz)), Vector((-sg, 0, 0)), 0.4)[0]
        if hit is None:
            continue
        r = np.array(hit) + v(sg * 0.005, 0, 0)
        cards.grow([r], p.tree, lambda q: v(sg * 0.06, -0.14, -1), L, 0.0095, H.WISP, lift=lift, segs=5, jitter=0.16,
                   root_ao=0.85, free=True)
    print("strands", len(cards.F))
    cards.part("cards")


def braid(p, over, W_like):
    """A thick three-strand plait from under the kerchief, forward over her left shoulder."""
    hy, nz = p.head_j[1], p.neck[2]
    front = over.tree

    def depth(x, z):
        hit = front.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)), 2.0)[0]
        return hit.y if hit is not None else p.neck[1]
    ctrl = [v(0.040, hy + 0.062, p.eye_z - 0.035), v(0.064, hy + 0.040, p.eye_z - 0.080),
            v(0.074, p.neck[1] - 0.004, nz + 0.030), v(0.082, depth(0.082, nz - 0.035) - 0.020, nz - 0.030),
            v(0.090, depth(0.090, nz - 0.11) - 0.022, nz - 0.11), v(0.086, depth(0.086, nz - 0.19) - 0.022, nz - 0.19),
            v(0.074, depth(0.074, nz - 0.27) - 0.020, nz - 0.27), v(0.070, depth(0.070, nz - 0.32) - 0.018, nz - 0.32)]
    s = np.r_[0, np.cumsum([np.linalg.norm(b - a) for a, b in zip(ctrl, ctrl[1:])])]
    n = 46
    ss = np.linspace(0, s[-1], n)
    path = np.stack([np.interp(ss, s, [c[k] for c in ctrl]) for k in range(3)], 1)
    for _ in range(10):
        path[1:-1] = (path[:-2] + 2 * path[1:-1] + path[2:]) / 4
    size = np.interp(ss / s[-1], [0, 0.12, 0.3, 0.85, 1.0], [0.8, 1.0, 1.05, 0.72, 0.55])
    body = G.bvh(p.V, p.T)
    for _ in range(3):                                    # clear of neck and dress
        for i in range(2, n):
            for tree in (front, body):
                hit, nn, _, d = tree.find_nearest(Vector(path[i]))
                q = path[i] - np.array(hit)
                signed = np.dot(q, np.array(nn))
                need = 0.017 * size[i]
                if d < 0.05 and signed < need:
                    path[i] += np.array(nn) * (need - signed)
        path[1:-1] = (path[:-2] + 2 * path[1:-1] + path[2:]) / 4
    T = norm(np.gradient(path, axis=0))
    out = np.zeros((n, 3))
    for i in range(n):
        hit = body.find_nearest(Vector(path[i]))[0]
        o = path[i] - np.array(hit)
        out[i] = o
    for _ in range(8):
        out[1:-1] = (out[:-2] + 2 * out[1:-1] + out[2:]) / 4
    out = norm(out - T * (out * T).sum(1)[:, None])
    side = norm(np.cross(T, out))
    strands, meshes = [], []
    L = ss[-1]
    end = 0.93
    for k in range(3):
        ph = TAU * ss / 0.092 + k * TAU / 3
        q = path + side * (np.sin(ph) * 0.0145 * size)[:, None] + out * (np.sin(2 * ph) * 0.0062 * size)[:, None]
        m = int(n * end)
        r = 0.0138 * size[:m]
        meshes.append(G.tube(list(q[:m]), [(a, a * 0.85) for a in r], 5, ref=tuple(out[0])))
        strands.append(q[:m])
    # the tied-off end
    i = int(n * end) - 2
    tail = [path[i], path[i] + T[i] * 0.022, path[i] + T[i] * 0.045 + v(0, 0, -0.006), path[i] + T[i] * 0.07 + v(0, 0, -0.016)]
    meshes.append(G.tube(tail, [(0.012, 0.010), (0.011, 0.009), (0.014, 0.008), (0.002, 0.002)], 8, ref=tuple(side[i])))
    strands.append(np.array([tail[0] + (tail[-1] - tail[0]) * t for t in np.linspace(0, 1, 16)]))
    pts = np.vstack(strands)
    arc = np.concatenate([np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))] for q in strands])
    kd = cKDTree(pts)

    across = np.concatenate([np.tile(side[min(k, n - 1)], (1, 1)) for q in strands for k in range(len(q))])

    def paint(P, N, col):
        _, i = kd.query(P)
        d = P - pts[i]
        # fine hairs running along each strand
        ang = np.arctan2((d * np.cross(across[i], v(0, 0, 1))).sum(1), (d * across[i]).sum(1))
        which = i // len(strands[0]) * 13.0
        q = np.stack([ang * 5.5, arc[i] * 55 + which, which + 0.5], 1)
        s1 = B.vnoise(q, 1.0, 91)
        s2 = B.vnoise(q * [2.3, 1.4, 1.0], 1.0, 92)
        c = np.array(HAIR) * np.array([1.6, 1.4, 1.25]) * (0.45 + 0.9 * s1 + 0.9 * s2)[:, None]
        c *= (0.62 + 0.55 * np.abs(np.sin(ang * 6 + arc[i] * 70 + which + s1 * 3)))[:, None]
        mix(c, np.array(GREY) * (0.7 + 0.5 * s1)[:, None], sstep(0.55, 0.8, B.vnoise(q * [0.8, 0.5, 1.0], 1.0, 93)) * 0.6)
        return c
    V, F = G.join(*meshes)
    V = np.asarray(V)
    sh = p.cloth(HAIR, "rough_linen", 0.3, 0.0, 0.25, 0.05, grime=0, seed=131, paint=paint, stain=0.0)
    Ws, Vs = W_like
    W = G.transfer_weights(Vs, Ws, V)
    bones = p.body.bones
    chest = bones.index("spine_03")
    for name in ("clavicle_l", "clavicle_r", "upperarm_l", "upperarm_r", "neck_01", "head"):
        j = bones.index(name)
        W[:, chest] += W[:, j]
        W[:, j] = 0
    k = sstep(nz - 0.05, nz + 0.06, V[:, 2])[:, None]        # the top goes with the head
    W = (W * (1 - k) + p.rigid(len(V), "head") * k).astype(np.float32)
    p.add("braid", V, F, high_of(V, F), sh, W, density=1.45)
    i = int(n * end) - 2
    a, b = side[i], out[i]
    tie = G.closed_tube(np.array([path[i] + a * np.cos(t) * 0.0145 + b * np.sin(t) * 0.011
                                  for t in np.linspace(0, TAU, 10, endpoint=False)]), 0.0035, 4)
    cord = p.cloth((0.36, 0.13, 0.09), "rough_linen", 0.05, 0.6, 1.0, 0.1, grime=0, seed=133)
    p.add("tie", tie[0], tie[1], high_of(*tie), cord, G.transfer_weights(V, W, np.asarray(tie[0])), density=1.0)


# ---------------------------------------------------------------- apron pocket, herbs, belt things
class Front:
    """Casts onto the front of a high mesh."""

    def __init__(self, high):
        self.tree = high.tree

    def y(self, x, z):
        best = None
        for dx, dz in ((0, 0), (-0.015, 0), (0.015, 0), (0, 0.012), (0, -0.012)):
            hit = self.tree.ray_cast(Vector((x + dx, -1.0, z + dz)), Vector((0, 1, 0)), 2.0)[0]
            if hit is not None:
                best = hit.y if best is None else min(best, hit.y)
        return best if best is not None else 0.0


def pocket(p, apron_high, top, bottom, shader, W_src):
    front = Front(apron_high)
    nx, nz = 13, 7
    V = []
    for i in range(nz):
        f = i / (nz - 1)
        z = top + (bottom - top) * f
        for j in range(nx):
            u = j / (nx - 1) * 2 - 1
            x = u * (0.118 + 0.014 * f)
            edge = max(abs(u) ** 6, sstep(0.75, 1.0, f))         # sewn down at the sides and the bottom
            bulge = 0.030 - 0.016 * f - 0.004 * np.cos(u * 9) * (1 - f)
            bulge *= 1 - 0.55 * np.exp(-(u / 0.07) ** 2)          # a row of stitching parts it in two
            V.append((x, front.y(x, z) - 0.003 - bulge * (1 - edge), z + 0.004 * np.sin(u * 5) * (1 - f) - 0.008 * (1 - u * u) * (i == 0)))
    V = np.array(V)
    F = [[i * nx + j, (i + 1) * nx + j, (i + 1) * nx + j + 1, i * nx + j + 1] for i in range(nz - 1) for j in range(nx - 1)]
    if np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]])[1] > 0:
        F = [f[::-1] for f in F]
    high = high_of(V, F)
    Vl, Fl, _ = G.rim(V, F, 0.005, 0.004)
    Ws, Vs = W_src
    p.add("pocket", Vl, Fl, high, shader, G.transfer_weights(Vs, Ws, Vl), density=1.5)
    return front


def sprigs(p, front, top, W_src):
    """Cuttings standing out of the left half of the pocket."""
    rng = np.random.default_rng(5)
    stems, green, sage, flowers = [], [], [], []
    for k in range(7):
        x = 0.022 + 0.013 * k + rng.uniform(-0.004, 0.004)
        y = front.y(x, top - 0.03) - 0.014
        lean = v(rng.uniform(-0.1, 0.45), rng.uniform(-0.28, -0.02), 1)
        L = rng.uniform(0.07, 0.125)
        a = v(x, y + 0.004, top - 0.045)
        pts = [a, a + norm(lean) * L * 0.55, a + norm(lean + v(rng.uniform(-0.3, 0.3), -0.2, -0.1)) * L]
        stems.append(G.tube(pts, [0.0019, 0.0015, 0.0009], 3, ref=(1, 0, 0), caps=False))
        for t in (0.55, 0.7, 0.85, 1.0):
            base = pts[1] + (pts[2] - pts[1]) * (t - 0.55) / 0.45
            for sg in (1, -1):
                if rng.random() < 0.2:
                    continue
                d = v(sg * rng.uniform(0.5, 1), rng.uniform(-0.5, 0.2), rng.uniform(0.1, 0.9))
                (sage if k % 3 == 1 else green).append(leaf(base, d, v(0, 0, 1) if k % 2 else v(0.3, -1, 0.4), rng.uniform(0.018, 0.03), rng.uniform(0.009, 0.014)))
        if k in (1, 4):
            for _ in range(4):
                c = pts[2] + rng.normal(0, 0.007, 3)
                flowers.append(G.tube([c - v(0, 0, 0.004), c, c + v(0, 0, 0.004)], [0.001, 0.0042, 0.001], 4, caps=False))
    Ws, Vs = W_src
    for name, meshes, col, seed in (("stems", stems, (0.20, 0.19, 0.07), 141), ("leaves", green, (0.16, 0.24, 0.07), 142),
                                    ("sage", sage, (0.27, 0.32, 0.20), 143), ("blooms", flowers, (0.62, 0.48, 0.12), 144)):
        V, F = G.join(*meshes)
        F = [list(f) for f in F]
        sh = p.cloth(col, "rough_linen", 0.04, 0.5, 0.8, 0.45, grime=0, seed=seed, stain=0.25)
        p.add(name, V, F, high_of(V, F), sh, G.transfer_weights(Vs, Ws, V), density=1.0)


def belt_things(p, over, z, W_src):
    """A small knife in its sheath on the right hip, and a bunch of dried flowers on the left."""
    Ws, Vs = W_src

    def at(th, dz, off):
        d = v(np.sin(th), -np.cos(th), 0)
        hit = over.tree.ray_cast(Vector((0, p.cy, z + dz)), Vector(d), 0.6)
        r = hit[3] if hit[0] is not None else 0.17
        return v(0, p.cy, z + dz) + d * (r + off), d

    def add(name, meshes, sh, density=1.2, rigid_w=None):
        V, F = G.join(*meshes)
        F = [list(f) for f in F]
        W = G.transfer_weights(Vs, Ws, V) if rigid_w is None else np.tile(rigid_w, (len(V), 1))
        p.add(name, V, F, high_of(V, F), sh, W, density=density)

    # one weight for each hanging thing, so that it swings stiffly
    w_at = lambda q: G.transfer_weights(Vs, Ws, np.array([q]))[0]
    q0, d = at(-1.05, -0.02, 0.018)
    pts = [q0 + v(0, 0, 0.0), q0 + d * 0.018 + v(-0.004, 0, -0.06), q0 + d * 0.026 + v(-0.012, 0, -0.14)]
    pts = [q + d * max(0, np.dot(at(-1.05, q[2] - z, 0.014)[0] - q, d)) for q in pts]
    side = norm(np.cross((0, 0, 1), d))
    sheath = G.tube(pts, [(0.017, 0.008), (0.015, 0.007), (0.004, 0.003)], 8, ref=tuple(side))
    haft = G.tube([q0 + v(0, 0, h) for h in (-0.004, 0.03, 0.062, 0.075)], [0.0095, 0.0105, 0.0095, 0.012], 8, ref=tuple(side))
    wq = w_at(q0)
    add("sheath", [sheath], p.cloth((0.14, 0.085, 0.05), "brown_leather", 0.07, 0.6, 1.0, 0.25, grime=0.3, seed=151), rigid_w=wq)
    add("haft", [haft], p.cloth((0.40, 0.30, 0.18), "oak_veneer_01", 0.1, 0.8, 0.8, 0.2, grime=0, seed=153, stain=0.35), rigid_w=wq)
    q0, d = at(0.72, -0.03, 0.024)
    side = norm(np.cross((0, 0, 1), d))
    rng = np.random.default_rng(9)
    stems, heads_a, heads_b, dry = [], [], [], []
    for k in range(11):
        tip = q0 + side * rng.uniform(-0.035, 0.035) + d * rng.uniform(0.0, 0.022) + v(0, 0, rng.uniform(-0.15, -0.095))
        tip = tip + d * max(0, np.dot(at(0.72, tip[2] - z, 0.016)[0] - tip, d))
        top = q0 + side * rng.uniform(-0.006, 0.006) + v(0, 0, 0.022)
        stems.append(G.tube([top, q0, tip], [0.0016, 0.0016, 0.0009], 3, caps=False))
        c = tip
        (heads_a if k % 2 else heads_b).append(G.tube([c + v(0, 0, 0.016), c, c - v(0, 0, 0.012)], [0.0012, 0.0046, 0.0015], 5, caps=False))
        e_ = c + rng.normal(0, 0.006, 3) + v(0, 0, 0.010)
        (heads_a if k % 2 else heads_b).append(G.tube([e_ + v(0, 0, 0.008), e_, e_ - v(0, 0, 0.007)], [0.001, 0.0036, 0.001], 4, caps=False))
        m = q0 + (tip - q0) * rng.uniform(0.35, 0.65)
        dry.append(leaf(m, side * rng.uniform(-1, 1) + v(0, 0, -1), side, 0.026, 0.008))
    cord = [G.closed_tube(np.array([q0 + side * np.cos(t) * 0.008 + d * np.sin(t) * 0.006 for t in np.linspace(0, TAU, 8, endpoint=False)]), 0.0028, 4),
            G.tube([q0, q0 + v(0, 0, 0.045) - d * 0.012], [0.002, 0.002], 4)]
    wq = w_at(q0)
    add("drystems", stems, p.cloth((0.42, 0.34, 0.17), "rough_linen", 0.04, 0.6, 0.8, 0.3, grime=0, seed=155), rigid_w=wq)
    add("dryleaves", dry, p.cloth((0.32, 0.31, 0.17), "rough_linen", 0.04, 0.6, 0.8, 0.4, grime=0, seed=156), rigid_w=wq)
    add("lavender", heads_a, p.cloth((0.30, 0.22, 0.34), "rough_linen", 0.015, 0.9, 1.5, 0.35, grime=0, seed=157), rigid_w=wq)
    add("tansy", heads_b, p.cloth((0.58, 0.40, 0.10), "rough_linen", 0.015, 0.9, 1.5, 0.35, grime=0, seed=158), rigid_w=wq)
    add("bunchcord", cord, p.cloth((0.55, 0.46, 0.30), "rough_linen", 0.03, 0.8, 1.2, 0.15, grime=0, seed=159), rigid_w=wq)


def pestle(p):
    """Stone pestle, 0.17 m, with a bone of its own: in the right hand while she grinds, else in the pocket."""
    hand = A.Hand(p.J, "r")
    r = 0.0155
    c, u = hand.grip(r)
    mid = c - u * 0.040                                  # the grip is 4 cm above its middle
    b = p.body
    b.bones = b.bones + ["prop"]
    b.parent["prop"] = "Root"
    b.head["prop"], b.tail["prop"] = mid.copy(), mid + u * 0.1
    p.J["prop"] = mid.copy()
    b.W = np.hstack([b.W, np.zeros((len(b.W), 1), np.float32)])
    for x in p.parts:                                    # parts already made have one bone fewer
        if x.W is not None and x.W.shape[1] < len(b.bones):
            x.W = np.hstack([x.W, np.zeros((len(x.W), 1), np.float32)])
    prof = ((-0.085, 0.006), (-0.080, 0.019), (-0.066, 0.0235), (-0.045, 0.019), (-0.015, 0.0145), (0.045, 0.0145), (0.072, 0.0165), (0.083, 0.012), (0.086, 0.003))
    V, F = G.tube([mid + u * s for s, _ in prof], [a for _, a in prof], 10, ref=tuple(hand.n))

    def speck(P, N, col):
        s = (P - mid) @ u
        col = col * (0.75 + 0.5 * B.vnoise(P, 520, 161))[:, None]
        col[B.vnoise(P, 900, 162) > 0.72] *= 1.45
        mix(col, v(0.17, 0.20, 0.07), sstep(-0.035, -0.070, s) * (0.4 + 0.5 * B.vnoise(P, 130, 163)))   # green from the work
        return col
    p.gear("pestle", [(V, F)], p.cloth((0.40, 0.38, 0.34), "rough_linen", 0.05, 0.3, 0.6, 0.2, grime=0, seed=165, paint=speck, stain=0.2),
           bone="prop", density=1.6)
    p.grips["r"] = r


# ---------------------------------------------------------------- herself
def herbalist(base):
    p = Person(base, "herbalist", 1.66, gender=0.0, age=45, muscle=0.56, weight=0.38, size=2048,
               skin="middleage_caucasian_female",
               details=[("head/head-oval", 0.25), ("head/head-age-incr", 0.35), ("cheek/*-cheek-volume-decr", 0.45),
                        ("cheek/*-cheek-bones-incr", 0.6), ("nose/nose-hump-incr", 0.3), ("nose/nose-scale-vert-incr", 0.2),
                        ("chin/chin-width-incr", 0.15), ("mouth/mouth-angles-up", 0.35), ("mouth/mouth-scale-horiz-incr", 0.15),
                        ("eyebrows/eyebrows-angle-up", 0.2), ("neck/neck-scale-horiz-decr", 0.15)])
    p.lod1 = 2150
    base_skin = p.skin_shader(tone=(0.86, 0.73, 0.63), brow="eyebrow001", brow_col=(0.10, 0.065, 0.042), grime=0.3,
                              aged=("old_caucasian_female", 0.55), lines=0.5)

    def skin(P, N, ao, uv):
        col, off = base_skin(P, N, ao, uv)
        near = np.min([np.linalg.norm(P - c, axis=1) for c, r in p.eyes], axis=0)
        col *= (1 + 0.06 * sstep(0.034, 0.018, near))[:, None]
        m = p.mouth
        for sg in (1, -1):                                   # the sun on cheeks and nose, laugh lines
            d = np.linalg.norm((P - v(sg * 0.040, p.eyes[0][0][1], p.eye_z - 0.034)) * [1, 0.6, 1.2], axis=1)
            mix(col, col * v(1.0, 0.86, 0.82), sstep(0.035, 0.006, d))
            outer = abs(p.eyes[0][0][0]) + 0.018
            x, z = P[:, 0] * sg, P[:, 2] - p.eye_z
            for slope in (0.5, 0.02, -0.55):
                dd = np.abs((z + 0.002) - (x - outer) * slope + (B.vnoise(P, 150, 171) - 0.5) * 0.002)
                col *= (1 - 0.20 * sstep(0.0012, 0.0002, dd) * sstep(outer - 0.004, outer + 0.002, x)
                        * sstep(outer + 0.019, outer + 0.006, x) * (P[:, 1] < p.head_j[1] - 0.03))[:, None]
        lip = np.linalg.norm((P - m) * [0.6, 0.7, 1.4], axis=1)
        mix(col, col * v(1.05, 0.88, 0.86), sstep(0.017, 0.008, lip))
        return col, off

    tips = [p.J[f + "_03_" + s] for s in "lr" for f in ("index", "middle", "ring", "pinky", "thumb")]

    def stained(P, N, ao, uv):
        col, off = skin(P, N, ao, uv)
        d = np.min([np.linalg.norm(P - q, axis=1) for q in tips], axis=0)
        wrist = np.min([np.linalg.norm(P - p.J["hand_" + s], axis=1) for s in "lr"], axis=0)
        blot = B.fbm(P, 55, 173)
        k = sstep(0.062, 0.012, d) * (0.45 + 0.9 * sstep(0.35, 0.65, blot))
        mix(col, col * v(0.62, 0.66, 0.36), k * 0.85)
        mix(col, col * v(0.72, 0.60, 0.38), sstep(0.52, 0.72, B.fbm(P, 30, 174)) * sstep(0.22, 0.05, wrist) * 0.7)
        mix(col, col * v(0.66, 0.70, 0.45), sstep(0.62, 0.75, B.fbm(P, 75, 175)) * sstep(0.2, 0.05, wrist) * 0.7)
        col *= (1 - 0.3 * sstep(0.014, 0.006, d))[:, None]         # earth under the nails
        return col, off

    theta = [0, 0.6, 1.0, 1.25, 1.5, 1.85, 2.3, np.pi]
    edge = [0.089, 0.084, 0.068, 0.040, 0.026, -0.004, -0.058, -0.072]
    value = lambda P: p.cap_value(P, theta, edge)
    p.head_part(skin, 2820, drop=lambda P: value(P) > 0.018, low=0.05)
    head_high = next(x for x in p.parts if x.name == "head").high
    p.eye_parts((0.19, 0.17, 0.08))
    fore = np.linalg.norm(p.J["hand_r"] - p.J["lowerarm_r"])
    p.hands_part(stained, 2300, up=fore - 0.012)
    hands = p.parts[-1]                                  # the wrist turns over a longer stretch: no fold in the skin
    W = hands.W.copy()
    for side_ in "lr":
        w, e = p.J["hand_" + side_], p.J["lowerarm_" + side_]
        along = (hands.V - w) @ norm(w - e)
        i, j = p.body.bones.index("lowerarm_" + side_), p.body.bones.index("hand_" + side_)
        total = W[:, i] + W[:, j]
        m = (along < 0.02) & (total > 0.9)
        k = sstep(-0.085, 0.022, along[m])
        W[m, i], W[m, j] = total[m] * (1 - k), total[m] * k
    hands.W = W

    waist = p.J["pelvis"][2] + 0.09
    hem = 0.075
    ease = p.ease(0.011, 0.010, 0.007, 0.008)
    moss = (0.165, 0.195, 0.085)

    def worn_hem(P, N, col):
        col = fold_shade(p, hem, waist, 29)(P, N, col)
        k = sstep(hem + 0.06, hem, P[:, 2] + (B.vnoise(P, 40, 181) - 0.5) * 0.05)
        mix(col, v(0.22, 0.18, 0.12), k * (0.45 + 0.5 * B.vnoise(P, 160, 182)))
        col *= (1 - 0.45 * sstep(0.008, 0.001, P[:, 2] - hem) * (B.vnoise(P, 220, 183) > 0.45))[:, None]     # frayed
        return col
    high, Vl, W = garment(p, "kirtle", (moss, "poly_wool_herringbone", 0.2), waist, hem, ease, flare=0.085, skirt_ease=0.018,
                          bust=True, gathers=False, sleeve=fore * 0.93, neck=(-0.002, 0.42), tris=1700, contrast=0.6, bump=1.5,
                          seed=185, skirt_amp=0.017, paint=seams(p, hem, worn_hem), grime=0.9, steps=16, leg=0.72)
    linen = p.cloth((0.60, 0.54, 0.41), "rough_linen", 0.1, 0.6, 1.2, 0.14, grime=0.1, seed=187, stain=0.25)
    greenroll = p.cloth((0.18, 0.21, 0.095), "poly_wool_herringbone", 0.14, 0.4, 1.0, 0.18, grime=0.1, seed=189)
    for s in "lr":
        w, e = p.J["hand_" + s], p.J["lowerarm_" + s]
        ax = norm(w - e)
        roll(p, "sleeveroll_" + s, high, e + ax * 0.012, ax, greenroll, (W, Vl), n=12, length=0.048, swell=0.012, off=0.002)
        roll(p, "cuff_" + s, high, e + ax * 0.045, ax, linen, (W, Vl), n=12, length=0.032, swell=0.007, off=-0.001)
    collar(p, "kirtle", linen, (W, Vl), radius=0.0085)

    def apron_paint(P, N, col):
        x, z = P[:, 0], P[:, 2]
        col = col * (1 - 0.2 * sstep(0.0025, 0.0008, np.abs(z - 0.31)))[:, None]
        rng = np.random.default_rng(7)
        greens, browns = v(0.70, 0.74, 0.50), v(0.72, 0.57, 0.42)
        for k in range(18):
            cz = rng.uniform(0.45, waist - 0.02)
            cx = rng.uniform(-0.17, 0.17)
            s = rng.uniform(0.012, 0.055)
            d = np.hypot(x - cx, (z - cz) * rng.uniform(0.5, 1.2)) + (B.fbm(P, 60, 191 + k % 3) - 0.5) * 0.07
            mix(col, col * (greens if k % 2 else browns), sstep(s, s * 0.6, d) * rng.uniform(0.3, 0.7))
        # where the hands are wiped
        d = np.hypot((x + 0.085) * 1.3, z - (waist - 0.13))
        streak = 0.6 + 0.6 * B.vnoise(P, (420, 420, 60), 194)
        mix(col, col * v(0.62, 0.64, 0.40), sstep(0.10, 0.02, d) * streak * 0.8)
        mix(col, v(0.25, 0.20, 0.13), sstep(0.42, 0.28, z) * B.vnoise(P, 30, 195) * 0.7)
        return col
    undyed = p.cloth((0.56, 0.50, 0.37), "rough_linen", 0.13, 0.65, 1.25, 0.15, grime=0.7, seed=197, paint=apron_paint, stain=0.2)
    apron = panel(p, "apron", high, [(waist + 0.008, 0.125), (waist - 0.10, 0.158), (0.62, 0.178), (0.27, 0.198)], undyed, (W, Vl),
                  nx=15, gap=0.020, fold=0.0085, pleats=10, wrap=0.030, seed=8, density=1.35)
    pocket_cloth = p.cloth((0.50, 0.44, 0.31), "rough_linen", 0.11, 0.7, 1.3, 0.18, grime=0.4, seed=199, stain=0.3,
                           paint=lambda P, N, col: apron_paint(P, N, col) * (1 - 0.35 * sstep(0.004, 0.0015, np.abs(P[:, 0])))[:, None])
    top, bottom = waist - 0.15, waist - 0.345
    front = pocket(p, apron, top, bottom, pocket_cloth, (W, Vl))
    sprigs(p, front, top, (W, Vl))

    both = types.SimpleNamespace(tree=G.bvh(*G.join((high.V, [list(t) for t in high.T]), (apron.V + v(0, -0.010, 0), [list(t) for t in apron.T]))))
    belt(p, both, (Vl, W), waist + 0.004, leather=(0.20, 0.12, 0.065), pouch=True)
    belt_things(p, both, waist - 0.012, (W, Vl))
    p.boots(0.17, p.boot_shader((0.17, 0.11, 0.07), 0.17, 201), 340)

    def kerchief_paint(P, N, col):
        e = value(P)
        col = col * (1 - 0.3 * sstep(0.0026, 0.001, np.abs(e - 0.010)))[:, None]
        col = col * (1 + 0.25 * (B.fbm(P, 28, 203) - 0.5) * 2)[:, None]                # faded unevenly
        ang = np.arctan2(P[:, 0], P[:, 2] - p.eye_z + 0.05)
        col *= 1 + 0.17 * (np.sin(ang * 26 + B.fbm(P, 20, 205) * 7) * sstep(-0.05, 0.05, P[:, 1] - p.head_j[1]))[:, None]
        return col
    kerchief = p.cloth((0.50, 0.34, 0.13), "rough_linen", 0.085, 0.65, 1.15, 0.13, grime=0.0, seed=207, paint=kerchief_paint, stain=0.2)
    p.cap("kerchief", value, kerchief, 540, off=0.0115, hem=0.0038, seed=13, lumpy=0.0038)
    cloth_ = next(x for x in p.parts if x.name == "kerchief")

    def gathered(V):                                     # folds drawn in toward the knot
        N = G.vnormals(cloth_.V, G.tris_of(cloth_.F))
        near = cKDTree(cloth_.V).query(V)[1]
        ang = np.arctan2(V[:, 0], V[:, 2] - p.eye_z + 0.04)
        k = sstep(0.008, 0.045, value(V)) * sstep(-0.075, 0.03, V[:, 1] - p.head_j[1])
        d = np.sin(ang * 15 + G.fbm(V, 14, 14) * 3) * 0.0036 * k
        return V + N[near] * (d + 0.0012 * k)[:, None]
    high_v = gathered(cloth_.high.V)
    cloth_.high = high_of(high_v, [list(t) for t in cloth_.high.T])
    cloth_.V = gathered(cloth_.V)
    kerchief_edges(p, theta, edge, kerchief, kerchief)
    p.parts = [x for x in p.parts if x.name != "hairband"]            # her own hair shows there instead
    # the knot at the back, and its two ends
    knot_z = p.eye_z - 0.040
    hit = p.tree.ray_cast(Vector((0, 0.6, knot_z)), Vector((0, -1, 0)), 1.0)[0]
    ky = (hit.y if hit is not None else p.head_j[1] + 0.08) + 0.017
    knot = [G.tube([v(-0.028, ky - 0.004, knot_z + 0.002), v(-0.012, ky + 0.006, knot_z), v(0.012, ky + 0.006, knot_z), v(0.028, ky - 0.004, knot_z - 0.002)],
                   [(0.008, 0.009), (0.016, 0.016), (0.016, 0.016), (0.008, 0.009)], 8, ref=(0, 0, 1))]
    for sg, drop in ((1, 0.095), (-1, 0.115)):
        knot.append(G.tube([v(sg * 0.008, ky, knot_z), v(sg * 0.030, ky + 0.016, knot_z - 0.04), v(sg * 0.036, ky + 0.012, knot_z - drop)],
                           [(0.011, 0.006), (0.020, 0.004), (0.008, 0.002)], 6, ref=(1, 0, 0)))
    Q, FF = G.join(*knot)
    p.add("knot", Q, FF, high_of(Q, FF), kerchief, p.rigid(len(Q), "head"), density=1.0)

    scalp, mask = front_hair(p, skin, head_high, value)
    braid(p, high, (W, Vl))
    loose_strands(p, scalp, mask)
    brows = H.Cards(p, seed=17)
    from people_folk import brow_cards
    brow_cards(p, brows, head_high, "eyebrow001", 0.0046, 0.0075, 0.0034)
    brows.part("cards")
    p.hair_atlas = lambda path: H.atlas(path, (0.075, 0.048, 0.033), (0.24, 0.17, 0.11), (0.50, 0.47, 0.43), 0.13)

    pestle(p)
    p.clips = clips(p, high, apron, front, waist, top)
    return p


# ---------------------------------------------------------------- how she moves
def clips(p, high, apron, front, waist, ptop):
    R = p.body.head
    belly = min(front.y(x, z) for x in (-0.06, 0.0, 0.06) for z in (TOP, TOP - 0.06))
    edge = 0.245                                          # how far ahead the counter's near edge is
    print("belly at %.3f, counter edge %.3f ahead" % (-belly, edge))
    side = {}
    for s, sg in (("l", 1), ("r", -1)):
        hit = high.tree.ray_cast(Vector((sg * 1.0, 0.0, waist - 0.2)), Vector((-sg, 0, 0)), 2.0)[0]
        side[s] = abs(hit.x) if hit is not None else 0.2

    # the pestle stands in the right half of the pocket
    px = -0.070
    lay_at = v(px, front.y(px, ptop - 0.03) - 0.013, ptop - 0.043)
    lay_axis = norm(v(-0.12, -0.12, 1))

    def stowed(P):
        Dp = A.euler(*P["pelvis"])
        at = R["pelvis"] + P["hip"] + Dp @ (lay_at - R["pelvis"])
        P["prop"] = (at, Dp @ lay_axis)
        return P

    def hang(s, sg):
        return (v(sg * (side[s] + 0.052), -0.035, waist - 0.215), v(sg * 0.02, -0.16, -1), v(-sg, 0.12, 0))

    stance = dict(hip=v(0, 0, -0.012), pelvis=v(0, 0, 0), spine=v(2, 0, 0), head=v(1, 0, 0),
                  foot_l=v(0.025, -0.035, 0), foot_r=v(-0.01, 0.02, 0), footyaw_l=13.0, footyaw_r=-11.0,
                  hand_l=hang("l", 1), hand_r=hang("r", -1), elbow_l=v(0.6, 0.8, -0.1), elbow_r=v(-0.6, 0.8, -0.1),
                  shrug_l=1.0, shrug_r=1.0, open_r=1.0, curl_l=1.1, curl_r=1.1)

    # -------------------------------- idle: looks about, wipes a hand down the apron
    def wipe_hand(z, turn=0.0):
        x = -0.125
        return (v(x - 0.012, front.y(x, z - 0.07) - 0.030, z), v(0.30 + turn, -0.12, -1), v(0, 1, -0.05))
    w0 = waist - 0.07
    via = (v(-(side["r"] + 0.05), -0.17, waist - 0.11), v(0.1, -0.35, -1), v(-0.7, 0.7, 0))
    K = [(0.0, {}), (1.1, dict(head=v(2, 24, -2), spine=v(2, 6, 0))), (2.2, dict(head=v(0, 30, -3), spine=v(2, 7, 0))),
         (3.4, dict(head=v(3, -6, 2))), (3.75, dict(hand_r=via, head=v(12, -8, 2), curl_r=0.6)),
         (4.15, dict(hand_r=wipe_hand(w0), head=v(20, -8, 2), spine=v(7, -2, 0), curl_r=0.35)),
         (4.55, dict(hand_r=wipe_hand(w0 - 0.10, 0.1), head=v(22, -10, 2), spine=v(8, -2, 0), curl_r=0.5)),
         (4.9, dict(hand_r=wipe_hand(w0 - 0.015), head=v(20, -8, 2), spine=v(7, -2, 0), curl_r=0.35)),
         (5.3, dict(hand_r=wipe_hand(w0 - 0.11, 0.12), head=v(17, -6, 0), spine=v(6, -1, 0), curl_r=0.6)),
         (5.75, dict(hand_r=via, head=v(5, -12, -1), curl_r=0.9)), (6.4, dict(head=v(-1, -26, -2), spine=v(1, -5, 0))),
         (7.2, dict(head=v(0, -20, 0), spine=v(1, -4, 0))), (8.0, {})]

    def idle(t):
        T = 8.0
        t = t % T
        a = TAU * t / T
        sway, br = np.sin(a), np.sin(a * 3)
        P = A.keys(stance, K, t)
        P["hip"] = v(0.024 * sway, 0.003 * np.sin(2 * a), -0.015 - 0.003 * np.cos(2 * a))
        P["pelvis"] = v(0, 1.5 * np.sin(a + 0.7), -2.2 * sway)
        P["spine"] = P["spine"] + v(0.8 * br, -1.0 * np.sin(a + 0.7), 2.4 * sway)
        P["shrug_l"] = P["shrug_r"] = 1.0 + 1.2 * br
        for s in "lr":
            wr, f, n = P["hand_" + s]
            free = 1.0 if s == "l" else 1.0 - sstep(3.5, 3.9, t) * sstep(5.9, 5.5, t)
            P["hand_" + s] = (wr + v(0.022 * sway * (0.3 + 0.7 * free), 0.010 * np.sin(2 * a) * free, 0.003 * br * free), f, n)
        return stowed(P)

    # -------------------------------- at the counter
    def on_top(sg, x=0.175, y=None, z=TOP + 0.030, turn=0.22):
        y = edge + 0.035 if y is None else y
        return (v(sg * x, -y, z), v(-sg * turn, -1, -0.04), v(0, 0, -1))

    counter = dict(stance, hip=v(0, 0.012, -0.014), pelvis=v(3, 0, 0), spine=v(13, 0, 0), head=v(-11, 0, 0),
                   foot_l=v(0.035, -0.04, 0), foot_r=v(-0.02, 0.05, 0), hand_l=on_top(1), hand_r=on_top(-1),
                   elbow_l=v(0.85, 0.55, -0.15), elbow_r=v(-0.85, 0.55, -0.15), shrug_l=2.0, shrug_r=2.0,
                   curl_l=0.55, curl_r=0.55)

    L = [(0.0, {}), (1.1, dict(head=v(-12, 4, 6))), (1.95, dict(head=v(-11, 4, 7))), (2.2, dict(head=v(-3, 4, 6))),
         (2.5, dict(head=v(-13, 4, 6))), (2.75, dict(head=v(-6, 3, 6))), (3.1, dict(head=v(-12, 2, 5))),
         (4.2, dict(head=v(-10, -5, -3), spine=v(15, -2, 0))), (5.3, dict(head=v(-12, -6, -5), spine=v(15, -2, 0))),
         (5.55, dict(head=v(-3, -5, -4), spine=v(15, -2, 0))), (5.95, dict(head=v(-12, -4, -3), spine=v(14, -1, 0))), (7.0, {})]

    def listen(t):
        T = 7.0
        t = t % T
        a = TAU * t / T
        sway, br = np.sin(a), np.sin(a * 2)
        P = A.keys(counter, L, t)
        P["hip"] = counter["hip"] + v(0.016 * sway, 0, -0.003 * br)
        P["pelvis"] = v(3, 0, -1.6 * sway)
        P["spine"] = P["spine"] + v(0.9 * br, 1.0 * np.sin(a + 1), 1.8 * sway)
        P["shrug_l"] = P["shrug_r"] = 2.0 + br
        return stowed(P)

    def gest(sg, x, y, z, f, n):
        return (v(sg * x, -y, z), v(-sg * f[0], f[1], f[2]), v(-sg * n[0], n[1], n[2]))
    open_r = gest(-1, 0.20, edge + 0.04, 1.19, (0.25, -1, 0.25), (0.88, 0.05, 0.45))
    out_r = gest(-1, 0.25, edge + 0.06, 1.16, (-0.15, -1, 0.1), (0.8, 0.0, 0.55))
    near_r = gest(-1, 0.14, edge - 0.01, 1.22, (0.5, -0.75, 0.45), (0.8, 0.45, 0.3))
    point_l = gest(1, 0.19, edge + 0.05, 1.16, (0.1, -1, 0.3), (0.9, 0.0, 0.35))
    open_l = gest(1, 0.24, edge + 0.02, 1.18, (-0.2, -1, 0.2), (0.82, 0.05, 0.55))
    G_ = [(0.0, {}), (0.5, dict(head=v(-9, -4, -3))),
          (1.0, dict(hand_r=open_r, head=v(-12, -8, -4), curl_r=0.7, spine=v(10, -3, 0))),
          (1.45, dict(hand_r=out_r, head=v(-6, -6, -3), curl_r=0.4, spine=v(11, -4, 0))),
          (1.9, dict(hand_r=open_r, head=v(-12, -3, 0), curl_r=0.8, spine=v(10, -2, 0))),
          (2.45, dict(hand_r=near_r, head=v(-8, 3, 4), curl_r=1.3, spine=v(10, 0, 0))),
          (3.35, dict(head=v(-12, 7, 5))), (3.8, dict(head=v(-7, 12, 2))),
          (4.4, dict(hand_l=point_l, head=v(-10, 16, -2), curl_l=1.0, spine=v(11, 5, 0))),
          (4.9, dict(hand_l=point_l, head=v(-4, 13, -2), curl_l=1.2, spine=v(11, 5, 0))),
          (5.5, dict(hand_l=open_l, head=v(-13, 4, -5), curl_l=0.5, spine=v(10, 2, 0))),
          (6.1, dict(hand_l=open_l, head=v(-6, 0, -3), curl_l=0.6, spine=v(11, 0, 0))),
          (7.0, dict(head=v(-12, -3, 2))), (7.45, dict(head=v(-7, -2, 1))), (8.0, {})]

    def talk(t):
        T = 8.0
        t = t % T
        a = TAU * t / T
        br = np.sin(a * 3)
        P = A.keys(counter, G_, t)
        P["hip"] = counter["hip"] + v(0.012 * np.sin(a), 0, -0.002 * br)
        P["pelvis"] = v(3, 0, -1.2 * np.sin(a))
        P["spine"] = P["spine"] + v(0.8 * br, 0, 1.2 * np.sin(a))
        busy = np.sin(np.pi * np.clip(t / T * 1.0, 0, 1)) ** 0.5
        P["head"] = P["head"] + v(2.2 * np.sin(TAU * t * 1.125) * busy, 1.2 * np.sin(TAU * t * 0.5), 0)
        P["shrug_l"] = P["shrug_r"] = 2.0 + br
        return stowed(P)

    # -------------------------------- grinding
    turns, T = 7, 7.0
    ts = np.linspace(0, T, 1401)
    busy = 1 - sstep(4.15, 4.55, ts) * sstep(5.95, 5.55, ts)
    phase = np.cumsum(busy) - busy[0]
    phase *= TAU * turns / phase[-1]
    hold_l = (v(0.130, -(MORTAR - 0.060), TOP + 0.075), v(-0.34, -1, -0.08), v(-1, 0.3, -0.12))

    def grind(t):
        t = t % T
        a = TAU * t / T
        ph = np.interp(t, ts, phase)
        g = np.interp(t, ts, busy)
        look = 1 - g
        r = 0.028
        tip = v(r * np.cos(ph), -MORTAR + r * 0.9 * np.sin(ph), TOP + 0.060 + 0.004 * np.sin(2 * ph))
        axis = norm(v(-0.36 - 0.11 * np.cos(ph), 0.34 - 0.11 * np.sin(ph), 1.0))
        tip = tip * g + v(-0.045, -MORTAR + 0.02, TOP + 0.175) * look
        axis = norm(axis * g + norm(v(-0.55, 0.45, 0.85)) * look)
        grip = tip + axis * 0.125                        # middle of the pestle is 8.5 cm up, the grip 4 more
        n = v(1.0, 0.05, -0.15)
        n = norm(n - axis * (n @ axis))
        P = dict(counter)
        del P["open_r"]
        P["grip_r"] = (grip, axis, n)
        P["prop"] = (tip + axis * 0.085, axis)
        P["hand_l"] = hold_l
        P["curl_l"], P["curl_r"] = 1.5, 1.0
        P["elbow_r"] = v(-1.0, 0.45 + 0.12 * np.sin(ph), -0.05)
        P["elbow_l"] = v(0.95, 0.45, -0.2)
        P["hip"] = counter["hip"] + v(0.007 * np.cos(ph) * g - 0.006, -0.004 * np.sin(ph) * g, 0)
        P["pelvis"] = v(3, 0, -1.0 * np.cos(ph) * g)
        P["spine"] = v(13 + 3.5 * look + 0.8 * np.sin(ph) * g, 2.5 * np.cos(ph) * g - 2, -1.4 * np.cos(ph) * g)
        P["head"] = v(12 + 14 * look + 1.0 * np.sin(2 * a), -3 * g + 2.5 * np.sin(a) - 4 * look, -2 * g + 7 * look * np.sin((t - 4.4) * 2.4))
        P["shrug_r"] = 3.0 + 2.5 * np.sin(ph) * g
        P["shrug_l"] = 2.0
        P["gaze"] = (6.0, 0.0)
        return P

    return {"idle": (8.0, idle), "grind": (T, grind), "listen": (7.0, listen), "talk": (8.0, talk)}
