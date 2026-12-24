"""The better smith, and the people who sit at the inn."""
import os
import numpy as np
from mathutils import Vector
import people_mh as MH
import people_geo as G
import people_bake as B
import people_anim as A
import people_hair as H
from people_wear import Person, Part, high_of, roll, panel, box, DIRT
from people_cast import v, TAU, garment, seams, belt, hammer_and_tongs, smith_clips

norm, sstep = G.norm, G.sstep


def mix(col, to, k):
    col += (np.asarray(to) - col) * np.clip(k, 0, 1)[:, None]
    return col


def bumps(P, N, height, e=0.0007, cap=1.0):
    """The normal offset of a height field given in metres."""
    h0 = height(P)
    grad = np.stack([(height(P + np.eye(3)[k] * e) - h0) / e for k in range(3)], 1)
    grad -= N * (grad * N).sum(1)[:, None]
    gl = np.linalg.norm(grad, axis=1)
    grad *= np.minimum(1, cap / np.maximum(gl, 1e-6))[:, None]
    return -grad


def surface(p, q, lift=0.0):
    """The point of the skin nearest q."""
    hit, n, _, _ = p.tree.find_nearest(Vector(q))
    return np.array(hit) + np.array(n) * lift


def soften_corners(p):
    """The mesh tucks in sharply at the outer corners of the eyes and leaves a black nick there."""
    mask = np.zeros(len(p.V))
    for (c, r), sg in zip(p.eyes, (np.sign(p.eyes[0][0][0]), np.sign(p.eyes[1][0][0]))):
        d = np.hypot(p.V[:, 0] - (c[0] + sg * 0.0150), p.V[:, 2] - (c[2] - 0.001))
        mask = np.maximum(mask, sstep(0.0065, 0.0025, d) * (p.V[:, 1] < c[1] + 0.004))
    mask[p.base.NBODY:] = 0
    p.V[:] = G.smooth(p.V, p.F, 4, 0.6, mask)


# ---------------------------------------------------------------- hair and beard
def scalp_hair(p, mask, dark, under, head_high, ntri, thick=0.0035):
    """Short hair painted on a thin shell, its strands running out from the crown."""
    c = v(0, p.head_j[1], p.eye_z + 0.02)
    k = norm(v(0, 0.55, 0.83))
    a = norm(np.cross(k, (1, 0, 0)))
    b = np.cross(k, a)

    def flow_noise(P, seed, fa, ft):
        u = norm(P - c)
        th = np.arccos(np.clip(u @ k, -1, 1))
        phi = np.arctan2(u @ b, u @ a)
        r = np.sin(np.clip(th, 0.25, 2.2))
        q = np.stack([np.cos(phi) * fa * r, np.sin(phi) * fa * r, th * ft + 2.5 * B.vnoise(P, 90, seed + 9)], 1)
        return B.vnoise(q, 1.0, seed)

    def shader(P, N, ao, uv):
        s1, s2 = flow_noise(P, 71, 62, 9), flow_noise(P, 72, 130, 16)
        col = np.array(dark) * (0.35 + 0.8 * s1 + 0.75 * s2)[:, None]
        cover = sstep(0.2, 0.85, mask(P) + (s2 - 0.5) * 0.9)
        col *= (0.55 + 0.45 * ao)[:, None]
        Q, Nq, _, suv = head_high.lookup(P)
        base, _ = under(Q, Nq, np.maximum(ao, 0.75), suv)
        col = base + (col - base) * (cover * 0.95)[:, None]
        h = lambda R: flow_noise(R, 71, 62, 9) * 0.0012 + flow_noise(R, 72, 130, 16) * 0.0006
        return col, bumps(P, N, h, cap=0.7) * cover[:, None]
    return p.hair_shell("scalp", mask, 0.3, 0.001, thick, ntri, shader, lumpy=0.0016, density=1.1)


def beard_shell(p, skin, head_high, dark, grey, frac, ntri, thick=0.007, droop=0.001):
    return p.hair_shell("beard", p.face_masks, 0.3, 0.0012, thick, ntri,
                        p.hair_shader(dark, grey, frac, 2, mask=p.face_masks, under=(skin, head_high)),
                        lumpy=0.0016, density=1.35, droop=droop)


def lips(p, P, rx=0.028, rz=0.011):
    return np.sqrt((P[:, 0] / rx) ** 2 + ((P[:, 2] - p.mouth[2] + 0.001) / rz) ** 2) < 1


def scalp_cards(p, cards, part, mask, spacing, length, width, lift=0.22):
    K = v(0, p.head_j[1] + 0.055, p.top - 0.01)
    V, T = part.high.V, part.high.T
    roots = H.scatter(V, T, spacing, lambda P: sstep(0.3, 0.75, mask(P)), seed=4)
    front = lambda r: sstep(0.02, 0.07, r[1] - (p.head_j[1] - 0.075))
    cards.grow(roots, part.high.tree, lambda r: r - K + v(0, 0, -0.015), lambda r: length * (0.6 + 0.4 * front(r)),
               width, H.THICK + H.MID, lift=lift, segs=2, jitter=0.35, root_ao=0.6)
    edge = H.scatter(V, T, spacing * 0.9, lambda P: sstep(0.05, 0.3, mask(P)) * sstep(0.9, 0.5, mask(P)), seed=8)
    cards.grow(edge, part.high.tree, lambda r: r - K, length * 0.5, width * 0.8, H.WISP, lift=0.12, segs=1, jitter=0.3,
               root_ao=0.8)


def beard_cards(p, cards, part, spacing, chin_len, cheek_len, width, moustache=True):
    m = p.mouth
    V, T = part.high.V, part.high.T
    mask = p.face_masks
    roots = H.scatter(V, T, spacing, lambda P: sstep(0.3, 0.8, mask(P)) * ~lips(p, P, 0.031, 0.014)
                      * ~((np.abs(P[:, 0]) < 0.032) & (P[:, 2] > m[2])), seed=6)
    chinness = lambda r: sstep(m[2] - 0.01, p.chin_z + 0.005, r[2]) * sstep(0.06, 0.02, abs(r[0]))
    side = lambda P: (np.abs(P[:, 0]) > 0.058) & (P[:, 2] > m[2] + 0.012)
    roots = roots[~side(roots)]
    cards.grow(roots, part.high.tree, lambda r: v(r[0] * 1.5, -0.3, -1),
               lambda r: cheek_len + (chin_len - cheek_len) * chinness(r), width, H.THICK + H.MID,
               lift=lambda r: 0.10 + 0.16 * chinness(r), segs=2, jitter=0.3, root_ao=0.6)
    edge = H.scatter(V, T, spacing * 1.05, lambda P: sstep(0.04, 0.25, mask(P)) * sstep(0.85, 0.45, mask(P))
                     * ~lips(p, P, 0.031, 0.014) * ~((np.abs(P[:, 0]) > 0.058) & (P[:, 2] > m[2] - 0.01)), seed=9)
    cards.grow(edge, part.high.tree, lambda r: v(r[0], -0.2, -1), cheek_len * 0.75, width * 0.75, H.WISP, lift=0.14,
               segs=1, jitter=0.35, root_ao=0.8)
    if moustache:                                          # parted in the middle, falling past the mouth's corners
        for x in np.linspace(-0.026, 0.026, 18):
            sg = np.sign(x) or 1
            z = m[2] + 0.0125 - 3.2 * x * x
            r = surface(p, (x, m[1] - 0.006, z), 0.004)
            cards.grow([r], part.high.tree, lambda q: v(sg * (0.9 + abs(x) * 10), 0, -0.34 - abs(x) * 14),
                       0.018, width * 0.62, H.MID, lift=0.14, segs=2, jitter=0.12, root_ao=0.72)


def brow_cards(p, cards, head_high, which, spacing, length, width):
    img, z0 = p.brow_image(which)
    tex = np.dstack([img] * 4)

    def weight(P):
        a = B.sample(tex, (P[:, 0] + 0.1) / 0.2, (P[:, 2] - z0) / 0.2, False)[:, 0]
        return sstep(0.25, 0.7, a) * (P[:, 1] < p.eyes[0][0][1] + 0.01) * (P[:, 2] > p.eye_z + 0.008)
    keep = np.array([abs(head_high.V[t[0]][2] - p.eye_z - 0.024) < 0.03 and abs(head_high.V[t[0]][0]) < 0.075
                     and head_high.V[t[0]][1] < p.head_j[1] - 0.05 for t in head_high.T])
    roots = H.scatter(head_high.V, head_high.T[keep], spacing, weight, seed=12)
    cards.grow(roots, head_high.tree, lambda r: v(np.sign(r[0]) * 1.0, 0, 0.6 - abs(r[0]) * 15), length, width,
               H.BROW + H.WISP, lift=0.12, segs=1, jitter=0.15, root_ao=0.9)


# ---------------------------------------------------------------- the smith
def arm_frame(p, s):
    e, w = p.J["lowerarm_" + s], p.J["hand_" + s]
    ax = norm(w - e)
    out = v(1 if s == "l" else -1, 0, 0)
    out = norm(out - ax * (out @ ax))
    return e, w, ax, out, np.cross(ax, out)


def burns(p):
    """Old burns on forearms and hands: (two ends on the skin, width, how pink)."""
    out = []
    for s, t, ang, length, wide, pink in (("r", 0.55, 0.3, 0.030, 0.0046, 0.3), ("r", 0.80, -0.5, 0.012, 0.0055, 0.9),
                                          ("r", 0.68, 1.1, 0.006, 0.004, 0.1), ("l", 0.62, -0.2, 0.022, 0.0065, 0.7),
                                          ("l", 0.87, 0.6, 0.008, 0.005, 0.4), ("l", 0.45, 0.9, 0.018, 0.0035, 0.2)):
        e, w, ax, o, u = arm_frame(p, s)
        side = o * np.cos(ang) - u * np.sin(ang) * (1 if s == "l" else -1)
        c = e + ax * np.linalg.norm(w - e) * t
        d = norm(ax + u * 0.7 * np.sin(ang * 3))
        out.append((surface(p, c + side * 0.09 - d * length / 2), surface(p, c + side * 0.09 + d * length / 2), wide, pink))
    return out


def smith_skin(p, skin):
    scars = burns(p)
    ex = p.eyes[0][0][1]
    smudges = [((0.030, ex - 0.02, p.eye_z + 0.052), 0.026, 0.8), ((-0.047, ex + 0.0, p.eye_z - 0.030), 0.024, 0.9),
               ((0.008, ex - 0.035, p.eye_z - 0.022), 0.014, 0.6), ((0.052, ex + 0.02, p.eye_z - 0.060), 0.020, 0.6),
               ((-0.055, p.head_j[1] - 0.02, p.neck[2] + 0.035), 0.045, 0.85), ((0.03, p.neck[1] - 0.06, p.neck[2]), 0.04, 0.6)]

    def scar_field(P):
        out = [np.zeros(len(P)), np.zeros(len(P))]
        for a, b, wide, pink in scars:
            m = np.where(np.linalg.norm(P - (a + b) / 2, axis=1) < 0.05)[0]
            if not len(m):
                continue
            Q = P[m]
            d, t = G.seg_dist(Q, a, b)
            d = d + (B.vnoise(Q, 260, 91) - 0.5) * 0.004 + 0.0022 * np.abs(t - 0.5)
            k = sstep(wide, wide * 0.45, d)
            out[0][m] = np.maximum(out[0][m], k)
            out[1][m] = np.maximum(out[1][m], k * pink)
        return out

    def arm_hairs(P):
        x = np.abs(P[:, 0])
        out = np.zeros(len(P))
        for s in "lr":
            e, w, ax, o, u = arm_frame(p, s)
            side = (P[:, 0] > 0) == (s == "l")
            d, t = G.seg_dist(P, e, w)
            m = np.where(side & (d < 0.09) & (x > 0.2))[0]
            if not len(m):
                continue
            Q = P[m] - e
            # short dark strokes lying down the arm
            q = np.stack([Q @ o * 900 + Q @ ax * 130, Q @ u * 900 - Q @ ax * 110, Q @ ax * 170], 1)
            h = sstep(0.70, 0.86, B.vnoise(q, 1.0, 63))
            back = sstep(-0.035, 0.03, (P[m] - e - np.outer(Q @ ax, ax)) @ o)
            out[m] = h * (0.35 + 0.65 * back) * sstep(0.0, 0.2, t[m]) * sstep(0.97, 0.75, t[m])
        return out

    def f(P, N, ao, uv):
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        head = z > p.neck[2] - 0.05
        ear_eye = np.zeros(len(P), bool)
        for c, r in p.eyes:
            ear_eye |= np.linalg.norm(P - c, axis=1) < 0.034
        ao = np.where(ear_eye, np.maximum(ao, 0.78), ao)
        col, off = skin(P, N, ao, uv)
        # forge heat: red over nose and cheeks, on the neck and forearms
        heat = np.zeros(len(P))
        for sg in (1, -1):
            d = np.linalg.norm((P - v(sg * 0.040, ex - 0.005, p.eye_z - 0.033)) * [1, 0.6, 1.2], axis=1)
            heat = np.maximum(heat, sstep(0.038, 0.004, d))
        heat = np.maximum(heat, sstep(0.022, 0.004, np.linalg.norm(P - v(0, p.mouth[1] - 0.008, p.eye_z - 0.035), axis=1)))
        mix(col, col * v(1.04, 0.86, 0.84), heat * 0.75)
        col *= (1 - 0.07 * sstep(0.0, 0.3, np.abs(x)))[:, None]     # the arms are browner
        mix(col, v(0.13, 0.075, 0.045), arm_hairs(P) * 0.18)
        # soot: thumb smears and a general griminess, washed into tracks by sweat
        n1, n2 = B.fbm(P, 24, 61), B.fbm(P, 90, 64)
        soot = sstep(0.50, 0.76, n1 + (n2 - 0.5) * 0.25) * np.where(head, 0.45, 0.6)
        for c, r, k in smudges:
            d = np.linalg.norm((P - v(*c)) * [1, 0.7, 1.35], axis=1) + (n2 - 0.5) * 0.035
            streak = B.vnoise(P @ np.array([[1.0, 0, 0.5], [0, 1.0, 0], [-0.5, 0, 1.0]]), (90, 200, 420), 65)
            soot = np.maximum(soot, sstep(r, r * 0.1, d) * k * np.clip(0.15 + 1.1 * streak * B.vnoise(P, 260, 66) * 1.4, 0, 1))
        run = sstep(0.62, 0.75, B.vnoise(P + np.stack([(B.vnoise(P, 40, 67) - 0.5) * 0.02, 0 * x, 0 * x], 1), (240, 240, 22), 68))
        soot *= 1 - 0.75 * run * head
        mix(col, v(0.11, 0.09, 0.08), soot * 0.55)
        # scars: smooth, pale, some still pink
        sc, pink = scar_field(P)
        mix(col, col * 0.35 + v(0.64, 0.47, 0.42) * 0.65, sc * 0.85)
        mix(col, v(0.55, 0.26, 0.22), pink * 0.5)

        def beads(Q):
            w = sstep(0.86, 0.94, B.vnoise(Q, 330, 69))
            zz = Q[:, 2]
            where = sstep(p.eye_z + 0.030, p.eye_z + 0.048, zz) + sstep(p.neck[2] + 0.04, p.neck[2], zz) * (np.abs(Q[:, 0]) < 0.11)
            return w * np.clip(where, 0, 1) * (Q[:, 1] < p.head_j[1])
        b = beads(P)
        col *= (1 + 0.10 * b)[:, None]
        h = lambda Q: beads(Q) * 0.00035 + scar_field(Q)[0] * 0.0006 + (B.vnoise(Q, 200, 70) - 0.5) * 0.0005 * scar_field(Q)[0]
        return col, off + bumps(P, N, h, cap=0.8)
    return f


def shirt_folds(p, waist):
    """Deeper folds than the common ones: drag from the armpits, sag over the belt, sleeves shoved up."""
    J = p.J

    def f(V, F):
        N = G.vnormals(V, G.tris_of(F))
        x, y, z = V[:, 0], V[:, 1], V[:, 2]
        n1, n2 = G.fbm(V, 6, 41), G.fbm(V, 11, 42)
        sharp = lambda s: np.sign(s) * np.abs(s) ** 0.6
        d = np.zeros(len(V))
        ax_ = np.abs(x)
        for s, sg in (("l", 1), ("r", -1)):
            a, e = J["upperarm_" + s], J["lowerarm_" + s]
            pit = a + v(-sg * 0.03, -0.01, -0.12)
            q = V - pit
            r = np.linalg.norm(q, axis=1)
            ang = np.arctan2(q[:, 2], q[:, 0] * sg)
            d += sharp(np.sin(ang * 9 + n1 * 2.5)) * 0.0085 * np.exp(-((r - 0.075) / 0.06) ** 2)
            u = norm(e - a)
            t = (V - a) @ u
            L = np.linalg.norm(e - a)
            dist = np.linalg.norm(V - a - np.outer(t, u), axis=1)
            arm = (dist < 0.12) & (sg * x > a[0] * sg * 0.95 + 0.02) & (t > 0.04)
            k = sstep(0.3 * L, 0.75 * L, t) * arm
            d += sharp(np.sin(t * 175 + n2 * 3.5 + (V - a) @ v(0, 40, 0))) * 0.0075 * k
        front = sstep(p.cy + 0.02, p.cy - 0.06, y)
        over = np.exp(-((z - waist - 0.085) / 0.055) ** 2) * (ax_ < 0.27)
        d += sharp(np.sin(z * 150 + n1 * 4 + ax_ * 25)) * 0.007 * over
        chest = np.exp(-((z - J["upperarm_l"][2] + 0.14) / 0.10) ** 2) * (ax_ < 0.2)
        d += sharp(np.sin((z * 0.8 - ax_) * 85 + n2 * 2)) * 0.0038 * chest
        d *= sstep(p.neck[2] - 0.02, p.neck[2] - 0.08, z)
        return V + N * d[:, None]
    return f


def linen_neck(p, tunic_high, W_src):
    """The linen undershirt showing at the throat: a narrow standing band, open in front, and its ties."""
    front = v(0, p.neck[1], 0)
    linen = p.cloth((0.60, 0.53, 0.40), "rough_linen", 0.09, 0.7, 1.2, 0.14, grime=0.0, seed=47, stain=0.2,
                    paint=lambda P, N, col: col * (1 - 0.35 * sstep(0.62, 0.8, B.fbm(P, 30, 48)))[:, None])
    n = 40
    rows = []
    levels = (-0.095, -0.055, -0.022, 0.006, 0.026)
    for dz in levels:
        row = []
        for t in np.linspace(0.20 if dz > -0.03 else 0.12 if dz > -0.07 else 0.015, TAU - (0.20 if dz > -0.03 else 0.12 if dz > -0.07 else 0.015), n):
            d = v(np.sin(t), -np.cos(t), 0)
            zz = p.neck[2] + dz + 0.020 * (1 - np.cos(t)) / 2 * (dz > -0.04)
            cast = p.tree.ray_cast(Vector(front + d * 0.4 + v(0, 0, zz)), Vector(-d), 0.4)
            r = 0.4 - cast[3] if cast[0] is not None else 0.075
            if dz > -0.02:
                r = min(r, 0.092)
            row.append(front + d * (min(r, 0.19) + (0.0065 if dz < 0.02 else 0.009)) + v(0, 0, zz))
        rows.append(np.array(row))
    V, F = G.loft(rows, False, closed=False)
    if np.dot(np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]]), V[F[0]].mean(0) - (front + v(0, 0, V[F[0]].mean(0)[2]))) < 0:
        F = [f[::-1] for f in F]
    N = G.vnormals(V, G.tris_of(F))
    ang = np.arctan2(V[:, 0], -(V[:, 1] - p.neck[1]))
    V = V + N * (0.0022 * np.sin(ang * 17 + G.fbm(V, 20, 2) * 4))[:, None]
    p.add("linenneck", V, F, high_of(V, F), linen, p.weights(V, F, 3), density=1.5)
    hem = []
    top = rows[-1]
    hem.append(G.tube(list(top[::2]) + [top[-1]], [0.0032] * (len(top[::2]) + 1), 4))
    for i in (0, -1):
        a = rows[-2][i] + v(0, -0.004, 0)
        hem.append(G.tube([a, a + v(0.006 * (1 if i else -1), -0.008, -0.03), a + v(0.012 * (1 if i else -1), -0.006, -0.062)],
                          [0.0022, 0.002, 0.0028], 4))
    V, F = G.join(*hem)
    p.add("linenties", V, F, high_of(V, F), linen, p.weights(V, F, 1), density=1.0)


class Outer:
    """Casts from outside in, so that a strap goes over the apron and not under it."""

    def __init__(self, *meshes):
        V, F = G.join(*meshes)
        self.t = G.bvh(V, F)
        self.tree = self

    def ray_cast(self, o, d, far=0.6):
        o, d = np.array(o), np.array(d)
        hit = self.t.ray_cast(Vector(o + d * 0.29), Vector(-d), 0.29)
        if hit[0] is None:
            return None, None, None, None
        return hit[0], hit[1], hit[2], 0.29 - hit[3]


def ring_buckle(c, side, up, w=0.022, h=0.019, r=0.0036):
    pts = [c + side * a * w + up * b * h for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    bars = [G.tube([pts[i], pts[(i + 1) % 4]], [r, r], 4) for i in range(4)]
    out = norm(np.cross(side, up))
    bars.append(G.tube([c - side * w - out * 0.002, c + side * w * 0.8 - out * 0.005], [r * 0.7, r * 0.6], 4))
    return bars


def smith_gear(p, high, Vl, W, apron_high, waist, chest):
    strap = p.cloth((0.17, 0.105, 0.065), "brown_leather", 0.1, 0.55, 0.9, 0.2, grime=0.3, seed=41)
    iron = p.cloth((0.30, 0.27, 0.22), "rusty_metal_02", 0.1, 0.7, 0.8, 0.25, grime=0, seed=9)
    front_y = lambda x, z: apron_high.tree.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)), 2)[0]
    meshes, irons = [], []
    for sg in (1, -1):
        a = front_y(sg * 0.095, chest - 0.02)
        ay = (a.y if a else -0.15) - 0.008
        path = [v(sg * 0.095, ay, chest - 0.045), v(sg * 0.095, ay, chest - 0.012)]
        for x, z in ((0.090, chest + 0.035), (0.085, chest + 0.075), (0.080, p.neck[2] - 0.045)):
            hit = high.tree.ray_cast(Vector((sg * x, -1, z)), Vector((0, 1, 0)), 2)[0]
            path.append(v(sg * x, hit.y - 0.009, z))
        hit = high.tree.ray_cast(Vector((sg * 0.085, p.neck[1] + 0.02, 2.0)), Vector((0, 0, -1)), 2)[0]
        path.append(v(sg * 0.082, p.neck[1] + 0.02, (hit.z if hit else p.neck[2]) + 0.008))
        # crossed on the back, down to the waist strap on the other side
        pts = [(0.070, p.neck[2] - 0.055), (0.035, p.neck[2] - 0.15), (0.0, p.neck[2] - 0.23), (-0.05, waist + 0.16),
               (-0.09, waist + 0.075), (-0.115, waist + 0.012)]
        for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
            for t in (0.0, 0.5):
                x, z = x0 + (x1 - x0) * t, z0 + (z1 - z0) * t
                hit = high.tree.ray_cast(Vector((sg * x, 1.0, z)), Vector((0, -1, 0)), 2)[0]
                if hit is not None:
                    path.append(v(sg * x, hit.y + 0.007 + 0.002 * (sg > 0), z))
        meshes.append(G.tube(path, [(0.0155, 0.004)] * len(path), 6, ref=(1, 0, 0), power=0.5))
        c = v(sg * 0.095, ay - 0.006, chest - 0.028)
        irons += ring_buckle(c, v(1, 0, 0), v(0, 0, 1), 0.019, 0.016)
        meshes.append(box(v(sg * 0.095, ay - 0.001, chest - 0.066), v(0.014, 0, 0), v(0, 0.004, 0), v(0, 0, 0.022), 0.4, 8))
    p.gear("neckstrap", meshes, strap, W_src=(W, Vl))
    irons_w = (W, Vl)

    # the waist strap, over apron and all, buckled off to one side, its tongue hanging
    outer = Outer((high.V, [list(t) for t in high.T]), (apron_high.V, [list(t) for t in apron_high.T]))
    rows = p.band("belt", outer, waist + 0.012, 0.046, strap, (W, Vl), n=34, off=0.0065)
    mid = (rows[1] + rows[2]) / 2
    i = 3                                                   # front, to his left
    out = norm(mid[i] * [1, 1, 0] - v(0, p.cy, 0))
    side = norm(np.cross((0, 0, 1), out))
    c = mid[i] + out * 0.007
    irons += ring_buckle(c, side, v(0, 0, 1), 0.027, 0.029, 0.0045)
    p.gear("buckle", irons, iron, W_src=irons_w, density=1.5)
    tongue = [c + side * 0.03 + out * 0.002, c + side * 0.045 + out * 0.01 + v(0, 0, -0.045),
              c + side * 0.05 + out * 0.012 + v(0, 0, -0.17)]
    p.gear("strap", [G.tube(tongue, [(0.019, 0.004), (0.018, 0.004), (0.012, 0.003)], 6, ref=tuple(side), power=0.5)],
           strap, W_src=(W, Vl))

    def hip(i, lift=0.012):
        o = norm(mid[i] * [1, 1, 0] - v(0, p.cy, 0))
        return mid[i] + o * lift, o, norm(np.cross((0, 0, 1), o))

    # a pouch behind the left hip, and a loop on the right with a punch and a chisel through it
    at, o, s = hip(9)
    c = at + o * 0.028 + v(0, 0, -0.08)
    ps = p.cloth((0.24, 0.155, 0.09), "fabric_leather_01", 0.12, 0.7, 1.0, 0.25, grime=0.7, seed=11)
    p.gear("pouch", [box(c, s * 0.058, o * 0.030, v(0, 0, 0.064), 0.55, 10),
                     box(c + v(0, 0, 0.040) + o * 0.020, s * 0.062, o * 0.018, v(0, 0, 0.030), 0.4, 10),
                     G.tube([at + v(0, 0, 0.015), c + v(0, 0, 0.055) + o * 0.026], [(0.012, 0.004)] * 2, 5),
                     G.tube([c + v(0, 0, 0.012) + o * 0.040, c + v(0, 0, -0.01) + o * 0.040], [0.005, 0.006], 5)],
           ps, W_src=(W, Vl), density=1.1)
    at, o, s = hip(27)
    lc = at + v(0, 0, -0.085) + o * 0.022
    ring = [lc + s * 0.030 * np.cos(t) + o * 0.022 * np.sin(t) for t in np.linspace(0, TAU, 13)]
    loop = [G.tube(ring, [(0.004, 0.013)] * 13, 5, ref=(0, 0, 1), caps=False, power=0.6),
            G.tube([at + s * 0.012, lc + o * 0.018 + s * 0.012], [(0.010, 0.0035)] * 2, 5),
            G.tube([at - s * 0.012, lc + o * 0.018 - s * 0.012], [(0.010, 0.0035)] * 2, 5)]
    p.gear("toolloop", loop, strap, W_src=(W, Vl), density=1.1)
    tools = []
    for k, (dx, r) in enumerate(((-0.012, 0.0075), (0.013, 0.0065))):
        a = lc + s * dx + v(0, 0, 0.055) + o * 0.004
        b = lc + s * dx * 1.4 + v(0, 0, -0.155) + o * (0.006 + 0.006 * k)
        tools.append(G.tube([a, a * 0.93 + b * 0.07, a * 0.85 + b * 0.15, b * 0.9 + a * 0.1, b],
                            [r * 1.35, r * 1.5, r * 0.8, r * 0.8, r * 0.25], 6))
    p.gear("punches", tools, iron, W_src=(W, Vl), density=1.2)


def smith(base):
    p = Person(base, "smith", 1.80, gender=1.0, age=36, muscle=0.98, weight=0.70, size=2048,
               skin="middleage_caucasian_male",
               details=[("head/head-square", 0.55), ("nose/nose-scale-horiz-incr", 0.5), ("nose/nose-hump-decr", 0.2),
                        ("chin/chin-width-incr", 0.5), ("neck/neck-scale-horiz-incr", 1.0), ("neck/neck-scale-depth-incr", 0.75),
                        ("neck/measure-neck-circ-incr", 0.5),
                        ("cheek/*-cheek-volume-incr", 0.25), ("eyebrows/eyebrows-trans-down", 0.18),
                        ("forehead/forehead-nubian-incr", 0.3), ("mouth/mouth-scale-vert-decr", 0.2)])
    hair_dark, grey = (0.175, 0.112, 0.070), (0.48, 0.40, 0.32)
    scalp = lambda P: p.scalp_mask(P, front=0.070, temple=0.060, back=-0.055)
    skin = p.skin_shader(tone=(0.93, 0.79, 0.71), stubble=1.3, hair_col=(0.13, 0.085, 0.058), brow="eyebrow008",
                         brow_col=(0.085, 0.052, 0.034), grime=0.6, aged=("old_caucasian_male", 0.32), lines=0.42,
                         scalp=scalp)
    sooty = smith_skin(p, skin)
    soften_corners(p)
    p.head_part(sooty, 3100, low=0.095, drop=lambda P: (scalp(P) > 0.995) & (P[:, 2] > p.eye_z + 0.095))
    head_high = next(x for x in p.parts if x.name == "head").high
    p.eye_parts((0.20, 0.13, 0.07))
    sleeve = 0.205
    p.hands_part(sooty, 2150, up=sleeve + 0.035)
    waist = p.J["pelvis"][2] + 0.07
    hem = 0.70
    boot_top = 0.36
    ease = p.ease(0.017, 0.017, 0.010, 0.010)

    def shirt_paint(P, N, col):
        x, z = np.abs(P[:, 0]), P[:, 2]
        wet = np.zeros(len(P))
        for c, r in (((0, p.neck[1] - 0.08, p.neck[2] - 0.09), 0.12), ((0, p.cy + 0.13, p.neck[2] - 0.2), 0.17)):
            wet = np.maximum(wet, sstep(r, r * 0.3, np.linalg.norm(P - v(*c), axis=1) + (B.fbm(P, 30, 85) - 0.5) * 0.09))
        col = col * (1 - 0.22 * wet)[:, None]
        soot = sstep(0.55, 0.75, B.fbm(P, 9, 86)) * (0.5 + 0.5 * sstep(0.2, 0.35, x))
        mix(col, v(0.09, 0.075, 0.065), soot * 0.45)
        spark = sstep(0.85, 0.91, B.vnoise(P, 120, 87)) * sstep(0.52, 0.66, B.fbm(P, 7, 88))
        mix(col, v(0.07, 0.045, 0.03), spark * 0.7)
        return col

    high, Vl, W = garment(p, "tunic", ((0.43, 0.37, 0.27), "rough_linen", 0.17), waist, hem, ease, flare=0.04,
                          sleeve=sleeve, neck=(0.008, 0.35), v_neck=0.085, tris=2900, contrast=0.75, bump=1.3,
                          after=shirt_folds(p, waist), paint=seams(p, hem, shirt_paint), seed=31, skirt_amp=0.016)
    linen_neck(p, high, (W, Vl))
    cl = p.cloth((0.46, 0.40, 0.30), "rough_linen", 0.17, 0.75, 1.2, 0.18, grime=0.35, seed=33,
                 paint=lambda P, N, col: col * (1 - 0.3 * sstep(0.5, 0.75, B.fbm(P, 20, 34)))[:, None])
    for s in "lr":
        w, e = p.J["hand_" + s], p.J["lowerarm_" + s]
        ax = norm(w - e)
        roll(p, "roll_" + s, high, w - ax * (sleeve + 0.014), ax, cl, (W, Vl), n=15, length=0.062, swell=0.015)
    hose = p.cloth((0.19, 0.17, 0.15), "poly_wool_herringbone", 0.16, 0.45, 0.8, 0.2, grime=1.0, seed=35)
    p.hose(hem + 0.11, boot_top - 0.06, hose, 420)
    p.boots(boot_top, p.boot_shader((0.19, 0.125, 0.08), boot_top, 37), 600)

    chest = p.neck[2] - 0.17
    edge_z = [0.50, 0.75, 1.0, 1.15, 1.40]
    edge_x = [0.232, 0.222, 0.19, 0.128, 0.112]
    rng = np.random.default_rng(17)
    holes = [(x, z, r) for x, z, r in zip(rng.uniform(-0.17, 0.17, 14), rng.triangular(0.55, 0.82, 1.2, 14),
                                          rng.triangular(0.002, 0.003, 0.009, 14))]
    holes += [(0.075, 0.93, 0.019), (-0.11, 0.70, 0.015), (0.095, 0.915, 0.008)]

    def creases(P):
        x, z = P[:, 0], P[:, 2]
        w = (B.fbm(P, 9, 72) - 0.5)
        h = np.sin((z + x * 0.55 + w * 0.12) * 120) * sstep(0.55, 0.75, B.fbm(P, 7, 74)) * 0.0022
        h += np.sin((z - x * 0.7 + w * 0.1) * 95) * sstep(0.56, 0.75, B.fbm(P, 6, 76)) * 0.0022
        h += sstep(0.006, 0.0, np.abs(z - waist + 0.05 + w * 0.02)) * 0.002
        return h

    def scorched(P, N, col):
        x, z = P[:, 0], P[:, 2]
        n = B.fbm(P, 75, 71)
        wear = sstep(0.52, 0.8, B.fbm(P, (55, 55, 13), 73))
        edge = np.abs(np.abs(x) - np.interp(z, edge_z, edge_x))
        wear = np.maximum(wear, sstep(0.03, 0.006, edge) * sstep(0.3, 0.7, B.fbm(P, 40, 77)))
        mix(col, v(0.42, 0.30, 0.19), wear * 0.45)
        soot = sstep(0.48, 0.75, B.fbm(P, 8, 78))
        col *= (1 - 0.35 * soot)[:, None]
        for hx, hz, r in holes:
            d = np.hypot(x - hx + (z - hz) * 0.3, (z - hz) * 0.75) + (n - 0.5) * r * 2.6
            mix(col, col * 0.5, sstep(r * 2.6, r * 1.1, d))
            mix(col, v(0.38, 0.24, 0.12), sstep(r * 1.55, r * 1.1, d) * sstep(r * 0.8, r * 1.1, d) * 0.6)
            mix(col, v(0.035, 0.022, 0.015), sstep(r * 1.1, r * 0.8, d))
        stitch = (np.abs(edge - 0.012) < 0.0019) & (np.sin(z * 900) > -0.2)
        col[stitch] = col[stitch] * 0.3 + v(0.50, 0.40, 0.26) * 0.55
        col *= (1 - 0.3 * sstep(0.0016, 0.0004, np.abs(edge - 0.019)))[:, None]
        band = (np.abs(z - chest + 0.022) < 0.0018) & (np.sin(x * 900) > -0.2)
        col[band] = col[band] * 0.3 + v(0.50, 0.40, 0.26) * 0.55
        col *= (1 + creases(P) * 60)[:, None]
        return col

    def holes_height(P):
        x, z = P[:, 0], P[:, 2]
        h = creases(P)
        for hx, hz, r in holes[-8:]:
            h = h - sstep(r * 1.3, r * 0.6, np.hypot(x - hx, (z - hz) * 0.85)) * 0.0016
        return h

    leather = p.cloth((0.25, 0.165, 0.10), "brown_leather", 0.3, 0.85, 1.4, 0.3, grime=0.85, seed=39,
                      paint=scorched, stain=0.4, height=holes_height)
    apron_high = panel(p, "apron", high, [(chest, 0.112), (chest - 0.14, 0.135), (waist + 0.02, 0.19), (waist - 0.12, 0.218),
                                          (0.50, 0.232)],
                       leather, (W, Vl), nx=16, gap=0.026, fold=0.010, pleats=7, wrap=0.035, split=0.80, density=1.1)
    smith_gear(p, high, Vl, W, apron_high, waist, chest)
    hammer_and_tongs(p)

    # short thick hair, a full beard, heavy brows
    sc = scalp_hair(p, scalp, (0.20, 0.13, 0.082), sooty, head_high, 650, 0.0045)
    bd = beard_shell(p, sooty, head_high, hair_dark, grey, lambda P: 0.1, 520, thick=0.009, droop=0.0015)
    cards = H.Cards(p)
    scalp_cards(p, cards, sc, scalp, 0.0098, 0.022, 0.0115, 0.12)
    n0 = len(cards.F)
    beard_cards(p, cards, bd, 0.0074, 0.032, 0.015, 0.0105)
    n1 = len(cards.F)
    brow_cards(p, cards, head_high, "eyebrow008", 0.0038, 0.0095, 0.0042)
    n2 = len(cards.F)
    for s in "lr":                                          # hair on the forearms
        e, w, ax, o, u = arm_frame(p, s)
        hands = next(x for x in p.parts if x.name == "hands")
        L = np.linalg.norm(w - e)

        def on_arm(P, e=e, ax=ax, o=o, L=L, s=s):
            t = (P - e) @ ax / L
            r = P - e - np.outer((P - e) @ ax, ax)
            side = (P[:, 0] > 0) == (s == "l")
            return side * sstep(0.12, 0.3, t) * sstep(0.95, 0.75, t) * sstep(-0.02, 0.02, r @ o)
        roots = H.scatter(hands.high.V, hands.high.T, 0.012, on_arm, seed=20 + len(s))
        cards.grow(roots, hands.high.tree, lambda r, ax=ax, u=u: ax + u * 0.35, 0.017, 0.0065, H.ARM, lift=0.16, segs=1,
                   jitter=0.3, root_ao=0.95)
    print("cards: scalp", n0, "beard", n1 - n0, "brows", n2 - n1, "arms", len(cards.F) - n2)
    cards.part("cards")
    p.hair_atlas = lambda path: H.atlas(path, (0.11, 0.065, 0.04), (0.42, 0.29, 0.18), (0.55, 0.46, 0.36), 0.04)
    p.clips = smith_clips(p)
    return p
