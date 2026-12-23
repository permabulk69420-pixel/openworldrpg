"""The townspeople themselves: who they are, what they wear and how they move."""
import numpy as np
from mathutils import Vector
import people_mh as MH
import people_geo as G
import people_bake as B
import people_anim as A
from people_wear import Person, Part, high_of, subdivide, box, roll, panel, DIRT

norm, sstep = G.norm, G.sstep
ORDER = ["swordmaster", "smith", "innkeeper", "farmer", "maid"]
TAU = 2 * np.pi


def v(*a):
    return np.array(a, float)


# ---------------------------------------------------------------- shared garment work
def quilting(p, hem, width=0.043, depth=0.0042, cuff=True):
    """Height field and seam painting of a quilted gambeson."""
    J = p.J
    sx = J["upperarm_l"][0]
    segs = [(J["upperarm_" + s], J["lowerarm_" + s], J["hand_" + s]) for s in "lr"]
    cy = p.cy

    def coords(P):
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        s = np.arctan2(x, -(y - cy)) * 0.168
        n = np.full(len(P), int(round(TAU * 0.168 / width)))
        R = np.full(len(P), 0.168)
        arm = np.zeros(len(P), bool)
        band = np.full(len(P), 9.0)                 # distance to a hem, cuff or collar
        for sg, (a, b, c) in zip((1, -1), segs):
            for k, (p0, p1, r) in enumerate(((a, b, 0.062), (b, c, 0.05))):
                d, t = G.seg_dist(P, p0, p1)
                m = (d < 0.11) & (sg * x > sx - 0.012 + (z - a[2]) * -0.12)
                ax = norm(p1 - p0)
                ex = norm(np.cross(ax, (0, 1, 0)))
                ey = np.cross(ax, ex)
                q = P - p0
                ang = np.arctan2(q @ ey, q @ ex)
                s = np.where(m, ang * r, s)
                n = np.where(m, int(round(TAU * r / width)), n)
                R = np.where(m, r, R)
                arm |= m
                if k == 1 and cuff:
                    end = np.linalg.norm(p1 - p0) - (q @ ax) - 0.012
                    band = np.where(m, np.minimum(band, end), band)
        band = np.where(arm, band, np.minimum(band, z - hem))
        collar = p.neck[2] + 0.025 - 0.3 * (y - p.neck[1]) - z
        band = np.where((~arm) & (np.abs(x) < 0.11), np.minimum(band, collar + 0.008), band)
        frac = (s / (TAU * R) * n) % 1.0
        return frac, band, arm

    def height(P):
        frac, band, arm = coords(P)
        h = depth * np.abs(np.sin(np.pi * frac)) ** 0.45
        h = np.where(band < 0.03, depth * 0.9 * sstep(0.03, 0.024, band) * sstep(-0.002, 0.004, band), h)
        x = np.abs(P[:, 0])
        seam = sstep(0.006, 0.0, np.abs(x - (sx - 0.012 - (P[:, 2] - p.J["upperarm_l"][2]) * 0.12))) * (P[:, 2] > p.J["upperarm_l"][2] - 0.17)
        front = sstep(0.004, 0.0, np.abs(P[:, 0])) * (P[:, 1] < cy) * (~arm)
        return h * (1 - 0.7 * np.maximum(seam, front))

    def paint(P, N, col):
        frac, band, arm = coords(P)
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        d = np.minimum(frac, 1 - frac)
        groove = sstep(0.16, 0.0, d) * (band >= 0.03)
        col = col * (1 - 0.30 * groove[:, None])
        stitch = (d < 0.045) & (np.sin(z * 1150) > -0.1) & (band >= 0.03)
        col[stitch] *= 0.66
        col = col * (1 + 0.10 * sstep(0.2, 0.5, d))[:, None]
        hemline = sstep(0.0035, 0.001, np.abs(band - 0.029))
        col *= 1 - 0.45 * hemline[:, None]
        col *= 1 - 0.14 * (band < 0.028)[:, None]
        front = (y < cy) & (~arm)
        col *= 1 - (0.5 * sstep(0.0055, 0.002, np.abs(x)) * front)[:, None]
        lace = front & (np.abs(x) < 0.017) & (((z * 14) % 1.0) < 0.12) & (z > hem + 0.28)
        col[lace] = col[lace] * 0.35
        # sweat and handling: darker at the collar, under the arms, at the cuffs
        for sgn in (1, -1):
            a = v(sgn * (sx - 0.02), 0.0, p.J["upperarm_l"][2] - 0.14)
            col *= 1 - 0.2 * sstep(0.13, 0.02, np.linalg.norm(P - a, axis=1))[:, None]
        col *= 1 - 0.18 * sstep(0.1, 0.02, np.where(arm, band, 1.0))[:, None]
        return col
    return height, paint


def folds(p, V, F, waist, hem, seed=0, skirt_amp=0.011, amp=1.0, elbows=True, under_belt=True):
    N = G.vnormals(V, G.tris_of(F))
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    n1 = G.fbm(V, 7, seed)
    n2 = G.fbm(V, 16, seed + 1)
    d = n1 * 0.0045 + n2 * 0.0018
    th = np.arctan2(x, -(y - p.cy))
    skirt = sstep(waist - 0.02, waist - 0.2, z) * (np.abs(x) < 0.34)
    d += skirt * skirt_amp * np.sin(th * 13 + G.fbm(V, 3, seed + 2) * 5) * sstep(waist, hem, z)
    if under_belt:                                        # cloth bunched above and below the belt
        near = np.exp(-((z - waist - 0.045) / 0.045) ** 2) * (np.abs(x) < 0.24)
        d += near * 0.0055 * np.sin(th * 23 + n1 * 6)
    if elbows:
        for s in "lr":
            e = p.J["lowerarm_" + s]
            r = np.linalg.norm(V - e, axis=1)
            ax = norm(p.J["hand_" + s] - p.J["upperarm_" + s])
            d += np.sin((V - e) @ ax * 170 + n2 * 4) * 0.0055 * np.exp(-(r / 0.085) ** 2)
            a = p.J["upperarm_" + s]
            r = np.linalg.norm(V - a - v(0, 0, -0.11), axis=1)
            d += np.sin((V[:, 2] + np.abs(x) * 0.8) * 150 + n1 * 5) * 0.0045 * np.exp(-(r / 0.1) ** 2)
    V = V + N * (d * amp)[:, None]
    # the belt draws everything in
    pinch = np.exp(-((z - waist) / 0.035) ** 2) * (np.abs(x) < 0.25)
    c = v(0, p.cy, 0)
    rad = V - c
    rad[:, 2] = 0
    V = V - norm(rad) * (pinch * 0.009)[:, None]
    return V


def neck_cut(p, V, F, up=0.025, slope=0.3):
    co = v(0, p.neck[1], p.neck[2] + up)
    return G.cut(V, F, co, (0, -slope, 1),
                 near=lambda c: (np.abs(c[:, 0]) < 0.17) & (c[:, 2] > p.neck[2] - 0.12))


def hem_cut(V, F, hem, reach=0.4):
    return G.cut(V, F, (0, 0, hem), (0, 0, -1), near=lambda c: (c[:, 2] < hem + 0.12) & (np.abs(c[:, 0]) < reach))


def belt(p, gam_high, src, z, leather=(0.17, 0.11, 0.07), pouch=True, buckle=True):
    Vg, Wg = src
    sh = p.cloth(leather, "brown_leather", 0.1, 0.4, 0.7, 0.2, grime=0.4, seed=7,
                 paint=lambda P, N, col: col * (1 - 0.35 * sstep(0.004, 0.0, np.abs(np.abs(P[:, 2] - z) - 0.017)))[:, None])
    rows = p.band("belt", gam_high, z, 0.052, sh, (Wg, Vg), n=28, off=0.005)
    front = (rows[1][0] + rows[2][0]) / 2
    iron = p.cloth((0.33, 0.29, 0.22), "rusty_metal_02", 0.1, 0.5, 0.5, 0.2, grime=0, seed=9)
    if buckle:
        c = front + v(0, -0.006, 0)
        pts = [c + v(a, 0, b) for a, b in ((-0.033, -0.032), (0.033, -0.032), (0.033, 0.032), (-0.033, 0.032))]
        bars = [G.tube([pts[i], pts[(i + 1) % 4]], [0.006, 0.006], 5) for i in range(4)]
        bars.append(G.tube([c + v(-0.03, -0.004, 0), c + v(0.02, -0.006, 0)], [0.004, 0.003], 4))
        p.gear("buckle", bars, iron, W_src=(Wg, Vg), density=1.6)
        tongue = [c + v(0.045, 0.004, -0.004), c + v(0.052, -0.002, -0.07), c + v(0.056, -0.004, -0.21)]
        t = G.tube(tongue, [(0.02, 0.004), (0.019, 0.004), (0.014, 0.003)], 6, ref=(1, 0, 0), power=0.5)
        p.gear("strap", [t], sh, W_src=(Wg, Vg))
    if pouch:
        i = 6                                           # left front
        at = (rows[1][i] + rows[2][i]) / 2
        out = norm(at * [1, 1, 0] - v(0, p.cy, 0))
        side = norm(np.cross((0, 0, 1), out))
        c = at + out * 0.03 + v(0, 0, -0.085)
        ps = p.cloth((0.25, 0.16, 0.09), "fabric_leather_01", 0.12, 0.6, 1.0, 0.25, grime=0.7, seed=11)
        meshes = [box(c, side * 0.062, out * 0.033, v(0, 0, 0.07), 0.55, 10),
                  box(c + v(0, 0, 0.042) + out * 0.022, side * 0.066, out * 0.019, v(0, 0, 0.033), 0.4, 10),
                  G.tube([at + v(0, 0, 0.02) + out * 0.006, c + v(0, 0, 0.055) + out * 0.03], [(0.012, 0.004)] * 2, 5),
                  G.tube([c + v(0, 0, 0.015) + out * 0.042, c + v(0, 0, -0.008) + out * 0.043], [0.005, 0.006], 5)]
        p.gear("pouch", meshes, ps, W_src=(Wg, Vg), density=1.2)


def blade(p, r=0.017):
    """The wooden practice sword, held in the rest pose of the right hand."""
    hand = A.Hand(p.J, "r")
    c, u = hand.grip(r)
    flat = hand.n - u * np.dot(hand.n, u)
    flat = norm(flat)
    wide = norm(np.cross(flat, u))
    at = lambda s, a=0.0, b=0.0: c + u * s + wide * a + flat * b

    def section(s, w, t):
        return np.array([at(s, w, 0), at(s, w * 0.45, t), at(s, -w * 0.45, t), at(s, -w, 0),
                         at(s, -w * 0.45, -t), at(s, w * 0.45, -t)])

    bl = [section(s, w, t) for s, w, t in ((0.072, 0.021, 0.011), (0.11, 0.025, 0.011), (0.42, 0.022, 0.0095),
                                            (0.74, 0.0185, 0.008), (0.855, 0.015, 0.0065), (0.885, 0.008, 0.004))]
    V, F = G.loft(bl, True)
    mid = V.mean(0)
    if np.dot(np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]]), V[F[0]].mean(0) - mid) < 0:
        F = [f[::-1] for f in F]
    guard = box(at(0.064), wide * 0.108, flat * 0.018, u * 0.017, 0.5, 8)
    wood = p.cloth((0.40, 0.29, 0.17), "oak_veneer_01", 0.45, 0.9, 0.9, 0.2, grime=0, seed=13, stain=0.3,
                   paint=lambda P, N, col: col * (1 - 0.3 * (sstep(0.62, 0.8, B.fbm(P, 60, 4)))[:, None]))
    p.gear("sword", [(V, F), guard], wood, bone="hand_r", density=1.1)
    grip = G.tube([at(s) for s in (-0.168, -0.09, 0.0, 0.048)], [r * 0.95, r, r, r * 0.97], 9, ref=tuple(wide))
    pommel = G.tube([at(s) for s in (-0.214, -0.2, -0.178, -0.165)], [0.012, 0.027, 0.025, 0.015], 9, ref=tuple(wide))
    wrap = p.cloth((0.17, 0.10, 0.06), "brown_leather", 0.08, 0.5, 0.6, 0.2, grime=0, seed=15,
                   paint=lambda P, N, col: col * (1 - 0.5 * (((P - c) @ u * 75 + np.arctan2((P - c) @ flat, (P - c) @ wide) / TAU) % 1 < 0.12))[:, None])
    p.gear("grip", [grip], wrap, bone="hand_r", density=1.2)
    p.gear("pommel", [pommel], wood, bone="hand_r", density=1.1)
    p.grips["r"] = p.grips["l"] = r


# ---------------------------------------------------------------- the swordmaster
def swordmaster(base):
    p = Person(base, "swordmaster", 1.77, gender=1.0, age=47, muscle=0.66, weight=0.45, size=2048,
               skin="middleage_caucasian_male",
               details=[("cheek/*-cheek-volume-decr", 0.55), ("cheek/*-cheek-bones-incr", 0.6), ("nose/nose-hump-incr", 0.6),
                        ("chin/chin-bones-incr", 0.4), ("chin/chin-width-incr", 0.25), ("forehead/forehead-scale-vert-incr", 0.15),
                        ("eyebrows/eyebrows-trans-down", 0.35), ("mouth/mouth-scale-vert-decr", 0.25), ("nose/nose-scale-horiz-incr", 0.2)])
    hair_dark, grey = (0.16, 0.12, 0.09), (0.60, 0.57, 0.52)
    temple = lambda P: 0.24 + 0.4 * sstep(0.04, 0.07, np.abs(P[:, 0])) * sstep(p.eye_z + 0.07, p.eye_z, P[:, 2])
    chin = lambda P: 0.34 + 0.4 * sstep(0.035, 0.008, np.abs(P[:, 0])) * sstep(p.mouth[2], p.mouth[2] - 0.03, P[:, 2])
    scalp = lambda P: p.scalp_mask(P, front=0.073, temple=0.06)
    skin = p.skin_shader(tone=(0.90, 0.79, 0.72), stubble=0.9, hair_col=(0.20, 0.16, 0.13), brow="eyebrow006",
                         brow_col=(0.17, 0.13, 0.10), scalp=scalp, grime=0.55, aged=("old_caucasian_male", 0.55), lines=0.8)

    def scarred(P, N, ao, uv):                                 # an old cut through the left brow and cheek
        col, off = skin(P, N, ao, uv)
        a = v(0.047, 0, p.eye_z + 0.028)
        b = v(0.036, 0, p.eye_z - 0.038)
        q = P * [1, 0, 1]
        d, t = G.seg_dist(q, a, b)
        gap = (np.abs(P[:, 2] - p.eye_z) > 0.011)
        s = sstep(0.0022, 0.0006, d + (B.vnoise(P, 300, 1) - 0.5) * 0.0015) * gap * (P[:, 1] < p.eyes[0][0][1] + 0.02)
        col += (np.array([0.66, 0.42, 0.36]) * col.mean(1, keepdims=True) * 2.1 - col) * (s * 0.5)[:, None]
        return col, off

    p.head_part(scarred, 2900)
    p.eye_parts((0.19, 0.21, 0.21))
    p.hands_part(skin, 2050, up=0.045)

    waist = p.J["pelvis"][2] + 0.085
    hem = 0.64
    boot_top = 0.40
    ease = p.ease(0.020, 0.017, 0.010, 0.010)
    rings = p.skirt_rings(waist + 0.02, hem - 0.05, 0.022, 0.05)
    V, F = p.shell(ease, [G.loft(rings, True)])
    V, F = neck_cut(p, V, F)
    V, F = p.cut_wrists(V, F, 0.018)
    V, F = hem_cut(V, F, hem)
    V, F = G.largest_shell(V, F)
    V = folds(p, V, F, waist, hem, 3, 0.010)
    height, paint = quilting(p, hem)
    sh = p.cloth((0.56, 0.47, 0.32), "rough_linen", 0.2, 0.6, 1.0, 0.14, height=height, paint=paint, grime=0.9, seed=2)
    high = high_of(V, F)
    Vl, Fl = G.decimate(V, F, 2450)
    Vl, Fl, src = G.rim(Vl, Fl, 0.010)
    W = p.cloth_weights(Vl, Fl, waist - 0.07, hem)
    p.add("gambeson", Vl, Fl, high, sh, W, density=1.0, uv_angle=70)
    hose = p.cloth((0.21, 0.18, 0.16), "poly_wool_herringbone", 0.16, 0.45, 0.8, 0.2, grime=1.0, seed=4)
    p.hose(hem + 0.11, boot_top - 0.06, hose, 440)
    p.boots(boot_top, p.boot_shader((0.22, 0.14, 0.085), boot_top), 620)
    belt(p, high, (Vl, W), waist)
    blade(p)

    # hair: cropped short and going grey; a short full beard
    p.hair_shell("hair", scalp, 0.4, 0.0008, 0.0042, 650, p.hair_shader(hair_dark, grey, temple, mask=scalp), lumpy=0.0014)
    p.hair_shell("beard", p.face_masks, 0.55, 0.0006, 0.0052, 620, p.hair_shader(hair_dark, grey, chin, 2, mask=p.face_masks), lumpy=0.003,
                 droop=0.002, density=1.2)
    p.hair_shell("hairfuzz", scalp, 0.05, 0.0024, 0.0042, 300, p.hair_alpha_shader(scalp, hair_dark, grey, temple), mat=1, lumpy=0.0014, density=1.0)
    p.hair_shell("beardfuzz", p.face_masks, 0.14, 0.0018, 0.0058, 320,
                 p.hair_alpha_shader(p.face_masks, hair_dark, grey, chin, 3), mat=1, lumpy=0.003, droop=0.004, density=1.3)
    p.clips = swordmaster_clips(p)
    return p


def swordmaster_clips(p):
    hz = p.J["pelvis"][2]
    rest = dict(hip=v(0, 0, -0.012), pelvis=v(0, 0, 0), spine=v(2, 0, 0), head=v(0, 0, 0),
                foot_l=v(0.035, -0.05, 0), foot_r=v(-0.035, 0.03, 0), footyaw_l=13.0, footyaw_r=-18.0,
                grip_r=(v(-0.315, -0.085, 0.885), norm(v(0.10, -0.66, -0.74)), v(1, 0.15, 0)),
                hand_l=(v(0.30, -0.025, 0.885), v(0.02, -0.10, -1), v(-1, 0.05, 0)),
                elbow_r=v(-0.45, 0.85, -0.2), elbow_l=v(0.45, 0.85, -0.2), shrug_l=0.0, shrug_r=0.0)

    def idle(t):
        T = 8.0
        a = TAU * t / T
        P = dict(rest)
        sway = np.sin(a)
        br = np.sin(a * 2)
        P["hip"] = v(0.028 * sway, 0.004 * np.sin(a * 2), -0.016 + 0.004 * np.cos(a * 2))
        P["pelvis"] = v(0, 1.5 * np.sin(a + 0.6), -2.2 * sway)
        P["spine"] = v(2 + 0.7 * br, -1.5 * np.sin(a + 0.6), 2.6 * sway)
        yaw = np.interp(t, [0, 1.2, 2.2, 3.4, 4.4, 5.6, 6.6, 8], [0, 0, 19, 19, -4, -15, -15, 0])
        yaw = np.mean([np.interp((t + o) % T, [0, 1.2, 2.2, 3.4, 4.4, 5.6, 6.6, 8], [0, 0, 19, 19, -4, -15, -15, 0])
                       for o in np.linspace(-0.35, 0.35, 9)])
        P["head"] = v(1.5 * np.sin(a * 2 + 1), yaw, -1.0 * sway)
        g, d, n = rest["grip_r"]
        P["grip_r"] = (g + v(0.018 * sway, 0.004 * br, 0.004 * br), norm(d + v(0.03 * np.sin(a + 1), 0.03 * br, 0)), n)
        w, f, pn = rest["hand_l"]
        P["hand_l"] = (w + v(0.022 * sway, 0.006 * np.sin(a * 2 + 2), 0.004 * br), f, pn)
        P["shrug_l"] = P["shrug_r"] = 1.0 + br
        return P

    def two(pos, d, pal=(1, 0.1, 0.1)):
        d = norm(d)
        pos = v(*pos)
        return dict(grip_r=(pos, d, v(*pal)), grip_l=(pos - d * 0.108, d, v(-pal[0], -pal[1], pal[2])))

    stance = dict(rest, hip=v(0.0, -0.015, -0.085), pelvis=v(2, -24, 0), spine=v(6, -6, 0), head=v(-2, 27, 0),
                  foot_l=v(0.05, -0.25, 0), foot_r=v(-0.07, 0.19, 0), footyaw_l=2.0, footyaw_r=-48.0,
                  elbow_r=v(-0.85, 0.35, -0.4), elbow_l=v(0.8, 0.2, -0.55),
                  **two((-0.09, -0.30, 1.04), (0.05, -0.70, 0.71)))
    del stance["hand_l"]

    def guard(t):
        a = TAU * t / 4.0
        P = dict(stance)
        br = np.sin(a)
        P["hip"] = stance["hip"] + v(0.006 * np.sin(a), -0.008 * np.cos(a), 0.007 * br)
        P["spine"] = stance["spine"] + v(0.8 * br, 0, 0)
        P.update(two((-0.09 + 0.012 * np.sin(a), -0.30 + 0.008 * np.cos(a), 1.04 + 0.008 * br),
                     (0.05 + 0.07 * np.sin(a), -0.70, 0.71 + 0.03 * np.cos(a * 2))))
        return P

    def K(*keys, dur):
        base = dict(stance)
        full = []
        for tm, d in keys:
            full.append((tm, d))
        return lambda t: A.keys(base, full, t)

    high = K((0, {}),
             (0.42, dict(hip=v(0, 0.035, -0.06), pelvis=v(-2, -34, 0), spine=v(-7, -12, 0), head=v(4, 40, 0),
                         elbow_r=v(-1, 0.0, -0.2), elbow_l=v(0.3, -0.6, -0.7), shrug_r=10.0,
                         **two((-0.15, -0.10, 1.66), (-0.12, 0.55, 0.82)))),
             (0.54, dict(hip=v(0, 0.03, -0.065), pelvis=v(-2, -34, 0), spine=v(-8, -13, 0), head=v(4, 40, 0),
                         elbow_r=v(-1, 0.0, -0.2), elbow_l=v(0.3, -0.6, -0.7), shrug_r=10.0,
                         **two((-0.155, -0.08, 1.67), (-0.14, 0.62, 0.77)))),
             (0.66, dict(spine=v(4, -4, 0), **two((-0.08, -0.40, 1.52), (0.0, -0.35, 0.94)))),
             (0.80, dict(hip=v(0, -0.085, -0.135), pelvis=v(7, -12, 0), spine=v(15, 4, 0), head=v(-12, 8, 0),
                         elbow_r=v(-0.8, 0.3, -0.5), **two((-0.04, -0.56, 1.16), (0.08, -0.97, -0.22)))),
             (1.02, dict(hip=v(0, -0.085, -0.14), pelvis=v(7, -10, 0), spine=v(16, 5, 0), head=v(-13, 7, 0),
                         **two((-0.03, -0.52, 1.05), (0.10, -0.90, -0.42)))),
             (1.6, {}), dur=1.6)

    flat = (0.1, 0, 1)                                      # palm up for the flat horizontal cut
    side = K((0, {}),
             (0.45, dict(pelvis=v(0, -42, 0), spine=v(0, -24, 0), head=v(0, 58, 0), hip=v(-0.03, 0.03, -0.09),
                         elbow_r=v(-0.9, 0.5, -0.4), elbow_l=v(0.2, -0.9, -0.5),
                         **two((-0.33, -0.06, 1.34), (-0.62, 0.74, 0.24), (0.3, 0.2, 0.93)))),
             (0.56, dict(pelvis=v(0, -43, 0), spine=v(0, -25, 0), head=v(0, 60, 0), hip=v(-0.03, 0.03, -0.09),
                         elbow_r=v(-0.9, 0.5, -0.4), elbow_l=v(0.2, -0.9, -0.5),
                         **two((-0.34, -0.05, 1.34), (-0.55, 0.80, 0.22), (0.3, 0.2, 0.93)))),
             (0.72, dict(pelvis=v(2, -18, 0), spine=v(5, -4, 0), head=v(0, 20, 0), hip=v(0, -0.05, -0.11),
                         elbow_r=v(-0.9, 0.2, -0.4), elbow_l=v(0.6, 0.0, -0.8),
                         **two((-0.10, -0.54, 1.29), (-0.25, -0.96, 0.02), flat))),
             (0.90, dict(pelvis=v(2, 2, 0), spine=v(7, 18, 0), head=v(0, -18, 0), hip=v(0.03, -0.05, -0.11),
                         elbow_r=v(-0.5, -0.5, -0.7), elbow_l=v(0.9, 0.3, -0.4),
                         **two((0.17, -0.42, 1.23), (0.90, -0.43, -0.06), flat))),
             (1.08, dict(pelvis=v(2, 4, 0), spine=v(7, 22, 0), head=v(0, -22, 0), hip=v(0.03, -0.045, -0.11),
                         elbow_r=v(-0.4, -0.5, -0.75), elbow_l=v(0.9, 0.3, -0.4),
                         **two((0.20, -0.27, 1.19), (0.97, 0.18, -0.14), flat))),
             (1.7, {}), dur=1.7)

    up = dict(hip=v(0, 0.02, -0.13), pelvis=v(0, -18, 0), spine=v(-3, -2, 0), head=v(7, 18, 0),
              elbow_r=v(-0.9, -0.1, -0.4), elbow_l=v(0.1, -0.8, -0.6), shrug_r=12.0, shrug_l=6.0,
              **two((-0.17, -0.31, 1.66), (0.93, -0.12, 0.34), (0.1, -1, 0.2)))
    block = K((0, {}), (0.22, up), (0.30, dict(up, hip=v(0, 0.04, -0.16), spine=v(2, -2, 0),
                                               **two((-0.17, -0.27, 1.59), (0.93, -0.12, 0.30), (0.1, -1, 0.2)))),
              (0.75, up), (1.25, {}), dur=1.25)

    struck = dict(hip=v(-0.03, 0.085, -0.075), pelvis=v(-4, -36, 3), spine=v(-13, -15, 6), head=v(-12, 40, 14),
                  elbow_r=v(-0.9, 0.5, -0.2), elbow_l=v(0.8, 0.4, -0.3), shrug_l=8.0,
                  **two((-0.19, -0.17, 1.08), (-0.30, -0.45, 0.84)))
    hit = K((0, {}), (0.1, struck),
            (0.28, dict(struck, hip=v(-0.04, 0.1, -0.10), spine=v(-8, -16, 4), head=v(2, 36, 6))),
            (0.9, {}), dur=0.9)

    return {"idle": (8.0, idle), "guard": (4.0, guard), "cut_high": (1.6, high), "cut_side": (1.7, side),
            "block": (1.25, block), "hit": (0.9, hit)}


# ---------------------------------------------------------------- shared dressing
def garment(p, name, shader_args, waist, hem, ease, flare=0.05, skirt_ease=0.022, sleeve=0.015, neck=(0.012, 0.3),
            tris=2400, seed=3, skirt_amp=0.012, v_neck=0.0, leg=0.85, steps=9, density=1.0, after=None, **kw):
    """A tunic, shirt or kirtle: loose shell, lofted skirt, folds, decimated, hemmed and weighted."""
    rings = p.skirt_rings(waist + 0.02, hem - 0.05, skirt_ease, flare, steps=steps)
    V, F = p.shell(ease, [G.loft(rings, True)])
    V, F = neck_cut(p, V, F, *neck)
    if v_neck:                                            # a slit opened at the throat
        N = G.vnormals(V, G.tris_of(F))
        top = p.neck[2] + neck[0] - 0.3 * (V[:, 1] - p.neck[1])
        drop = v_neck * sstep(0.032, 0.0, np.abs(V[:, 0]))
        keep = [not (V[f, 1].mean() < p.neck[1] - 0.03 and abs(V[f, 0].mean()) < 0.04
                     and V[f, 2].mean() > top[f].mean() - drop[f].mean()) for f in F]
        V, F = G.keep_faces(V, F, keep)
    V, F = p.cut_wrists(V, F, sleeve)
    V, F = hem_cut(V, F, hem, 0.6)
    V, F = G.largest_shell(V, F)
    V = folds(p, V, F, waist, hem, seed, skirt_amp)
    if after:
        V = after(V, F)
    sh = p.cloth(*shader_args, **kw)
    high = high_of(V, F)
    Vl, Fl = G.decimate(V, F, tris)
    Vl, Fl, _ = G.rim(Vl, Fl, 0.009)
    W = p.cloth_weights(Vl, Fl, waist - 0.07, hem, leg)
    p.add(name, Vl, Fl, high, sh, W, density=density, uv_angle=70)
    return high, Vl, W


def seams(p, hem, extra=None):
    """Sewn hems and shoulder seams painted on plain cloth."""
    def paint(P, N, col):
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        d = z - hem
        col = col * (1 - 0.35 * sstep(0.0025, 0.0008, np.abs(d - 0.022)))[:, None]
        col = col * (1 - 0.2 * sstep(0.09, 0.0, d))[:, None]
        sx = p.J["upperarm_l"][0] - 0.012
        s = sstep(0.0028, 0.001, np.abs(np.abs(x) - sx + (z - p.J["upperarm_l"][2]) * 0.12)) * (z > p.J["upperarm_l"][2] - 0.16)
        col = col * (1 - 0.35 * s)[:, None]
        col = col * (1 - 0.25 * sstep(0.0025, 0.001, np.abs(x)) * (y > p.cy))[:, None]
        for sg in (1, -1):
            a = v(sg * (sx - 0.02), 0.0, p.J["upperarm_l"][2] - 0.14)
            col = col * (1 - 0.22 * sstep(0.13, 0.02, np.linalg.norm(P - a, axis=1)))[:, None]
        if extra:
            col = extra(P, N, col)
        return col
    return paint


# ---------------------------------------------------------------- the smith
def hammer_and_tongs(p):
    iron = p.cloth((0.20, 0.19, 0.18), "rusty_metal_02", 0.18, 0.7, 0.8, 0.25, grime=0, seed=21)
    wood = p.cloth((0.34, 0.23, 0.13), "oak_veneer_01", 0.4, 0.8, 0.8, 0.2, grime=0, seed=23, stain=0.35)
    hand = A.Hand(p.J, "r")
    r = 0.0175
    c, u = hand.grip(r)
    face = norm(hand.f - u * np.dot(hand.f, u))
    side = np.cross(u, face)
    handle = G.tube([c + u * s for s in (-0.075, -0.055, 0.02, 0.14, 0.27)], [0.021, 0.0175, r, 0.0145, 0.0165], 9, ref=tuple(face))
    at = c + u * 0.255
    head = box(at + face * 0.012, side * 0.030, u * 0.030, face * 0.068, 0.35, 10)
    p.gear("haft", [handle], wood, bone="hand_r", density=1.2)
    p.gear("hammerhead", [head], iron, bone="hand_r", density=1.2)
    p.grips["r"] = r
    handl = A.Hand(p.J, "l")
    rl = 0.012
    cl, ul = handl.grip(rl)
    nl = norm(handl.n - ul * np.dot(handl.n, ul))
    sd = np.cross(ul, nl)
    at_l = lambda s, a=0.0, b=0.0: cl + ul * s + sd * a + nl * b
    meshes = []
    for sg in (1, -1):
        meshes.append(G.tube([at_l(-0.09, sg * 0.016), at_l(0.02, sg * 0.009), at_l(0.2, sg * 0.004), at_l(0.27, -sg * 0.004),
                              at_l(0.305, -sg * 0.011), at_l(0.34, -sg * 0.004)], [0.0065, 0.0065, 0.0065, 0.0085, 0.008, 0.006], 6))
    meshes.append(G.tube([at_l(0.25, 0, -0.012), at_l(0.25, 0, 0.012)], [0.008, 0.008], 6, ref=tuple(sd)))
    p.gear("tongs", meshes, iron, bone="hand_l", density=1.1)
    hot = p.cloth((0.24, 0.13, 0.09), "rusty_metal_02", 0.1, 0.5, 0.5, 0.2, grime=0, seed=25,
                  paint=lambda P, N, col: col + sstep(0.07, 0.0, np.linalg.norm(P - at_l(0.41), axis=1))[:, None] * v(0.45, 0.16, 0.02))
    p.gear("billet", [box(at_l(0.375), sd * 0.016, nl * 0.008, ul * 0.052, 0.4, 8)], hot, bone="hand_l")
    p.grips["l"] = rl
    p.tool = dict(c=c, u=u, face=face, strike=at + face * 0.08, rest=hand, cl=cl, ul=ul, tip=at_l(0.40), handl=handl, nl=nl)


def smith(base):
    p = Person(base, "smith", 1.80, gender=1.0, age=36, muscle=0.98, weight=0.70, size=2048,
               skin="middleage_caucasian_male",
               details=[("head/head-square", 0.5), ("nose/nose-scale-horiz-incr", 0.5), ("nose/nose-hump-decr", 0.2),
                        ("chin/chin-width-incr", 0.5), ("neck/neck-scale-horiz-incr", 0.55), ("neck/neck-scale-depth-incr", 0.4),
                        ("cheek/*-cheek-volume-incr", 0.25), ("eyebrows/eyebrows-trans-down", 0.5),
                        ("forehead/forehead-nubian-incr", 0.3), ("mouth/mouth-scale-vert-decr", 0.2)])
    hair_dark, grey = (0.17, 0.10, 0.06), (0.45, 0.38, 0.30)
    scalp = lambda P: p.scalp_mask(P, front=0.082, temple=0.063, back=-0.055)
    skin = p.skin_shader(tone=(0.93, 0.79, 0.71), stubble=0.9, hair_col=(0.18, 0.12, 0.08), brow="eyebrow008",
                         brow_col=(0.15, 0.09, 0.06), grime=0.75, aged=("old_caucasian_male", 0.25), lines=0.35,
                         scalp=scalp)

    def sooty(P, N, ao, uv):
        col, off = skin(P, N, ao, uv)
        soot = sstep(0.52, 0.74, B.fbm(P, 16, 61)) * np.where(P[:, 2] < p.neck[2] - 0.1, 1.0, 0.55)
        col += (v(0.10, 0.08, 0.07) - col) * (soot * 0.38)[:, None]
        arm = sstep(0.2, 0.23, np.abs(P[:, 0]))
        hairs = sstep(0.62, 0.78, B.vnoise(P, (900, 900, 500), 62)) * arm * sstep(0.12, 0.05, np.abs(P[:, 2] - 1.05))
        col += (v(0.16, 0.10, 0.07) - col) * (hairs * 0.35)[:, None]
        return col, off

    p.head_part(sooty, 2850, low=0.085)
    p.eye_parts((0.20, 0.13, 0.07))
    sleeve = 0.19
    p.hands_part(sooty, 2300, up=sleeve + 0.035)
    waist = p.J["pelvis"][2] + 0.07
    hem = 0.70
    boot_top = 0.36
    ease = p.ease(0.016, 0.015, 0.010, 0.010)
    high, Vl, W = garment(p, "tunic", ((0.42, 0.26, 0.17), "rough_linen", 0.19), waist, hem, ease, flare=0.04,
                          sleeve=sleeve, neck=(0.012, 0.35), v_neck=0.09, tris=1850, contrast=0.6, bump=1.1,
                          paint=seams(p, hem), seed=31)
    cl = p.cloth((0.45, 0.30, 0.20), "rough_linen", 0.19, 0.6, 1.0, 0.16, grime=0.3, seed=33)
    for s in "lr":
        w, e = p.J["hand_" + s], p.J["lowerarm_" + s]
        ax = norm(w - e)
        roll(p, "roll_" + s, high, w - ax * (sleeve + 0.012), ax, cl, (W, Vl), n=12, length=0.06, swell=0.013)
    hose = p.cloth((0.19, 0.17, 0.15), "poly_wool_herringbone", 0.16, 0.45, 0.8, 0.2, grime=1.0, seed=35)
    p.hose(hem + 0.11, boot_top - 0.06, hose, 420)
    p.boots(boot_top, p.boot_shader((0.19, 0.125, 0.08), boot_top, 37), 600)

    def scorched(P, N, col):
        burn = sstep(0.66, 0.8, B.fbm(P, 28, 71))
        col = col * (1 - 0.55 * burn)[:, None]
        wear = sstep(0.55, 0.8, B.fbm(P, (60, 60, 14), 73))
        col = col + (v(0.40, 0.29, 0.18) - col) * (wear * 0.35)[:, None]
        for x0 in (-1, 1):
            stitch = (np.abs(np.abs(P[:, 0]) - np.interp(P[:, 2], [0.55, 1.0, 1.15, 1.38], [0.222, 0.19, 0.125, 0.11]) + 0.012) < 0.0018) & (np.sin(P[:, 2] * 900) > 0)
            col[stitch] *= 1.5
        return col
    leather = p.cloth((0.27, 0.18, 0.11), "brown_leather", 0.3, 0.7, 1.0, 0.25, grime=0.8, seed=39, paint=scorched, stain=0.35)
    chest = p.neck[2] - 0.16
    apron = panel(p, "apron", high, [(chest, 0.115), (chest - 0.14, 0.135), (waist + 0.02, 0.19), (waist - 0.12, 0.215), (0.55, 0.23)],
                  leather, (W, Vl), nx=11, gap=0.026, fold=0.007, pleats=7, wrap=0.035)
    belt(p, high, (Vl, W), waist + 0.01, (0.22, 0.14, 0.08), pouch=True, buckle=False)
    strap = p.cloth((0.19, 0.12, 0.075), "brown_leather", 0.1, 0.4, 0.7, 0.2, grime=0.3, seed=41)
    front_y = lambda x, z: apron.tree.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)), 2)[0]
    meshes = []
    for sg in (1, -1):
        a = front_y(sg * 0.095, chest - 0.02)
        path = [v(sg * 0.095, (a.y if a else -0.15) - 0.006, chest - 0.02)]
        for x, z in ((0.085, chest + 0.06), (0.08, p.neck[2] - 0.035)):
            hit = high.tree.ray_cast(Vector((sg * x, -1, z)), Vector((0, 1, 0)), 2)[0]
            path.append(v(sg * x, hit.y - 0.008, z))
        hit = high.tree.ray_cast(Vector((sg * 0.07, 0.0, 2.0)), Vector((0, 0, -1)), 2)[0]
        path.append(v(sg * 0.075, p.neck[1] + 0.02, (hit.z if hit else p.neck[2]) + 0.006))
        path.append(v(sg * 0.04, p.neck[1] + 0.085, p.neck[2] - 0.005))
        path.append(v(0.0, p.neck[1] + 0.098, p.neck[2] - 0.012))
        meshes.append(G.tube(path, [(0.016, 0.004)] * len(path), 6, ref=(1, 0, 0), power=0.5))
    p.gear("neckstrap", meshes, strap, W_src=(W, Vl))
    hammer_and_tongs(p)
    p.hair_shell("beard", p.face_masks, 0.55, 0.0006, 0.0048, 560, p.hair_shader(hair_dark, grey, lambda P: 0.12, 4, mask=p.face_masks),
                 lumpy=0.0028, density=1.2)
    p.hair_shell("beardfuzz", p.face_masks, 0.14, 0.0018, 0.0056, 340,
                 p.hair_alpha_shader(p.face_masks, hair_dark, grey, lambda P: 0.12, 5), mat=1, lumpy=0.003, droop=0.004, density=1.3)
    # head shorn close
    p.hair_shell("hair", scalp, 0.45, 0.0006, 0.0022, 560, p.hair_shader(hair_dark, grey, lambda P: 0.08, 6, mask=scalp),
                 lumpy=0.0006, density=0.9)
    p.hair_shell("hairfuzz", scalp, 0.08, 0.0016, 0.0024, 300,
                 p.hair_alpha_shader(scalp, hair_dark, grey, lambda P: 0.08, 7), mat=1, lumpy=0.0008, density=1.0)
    p.clips = smith_clips(p)
    return p


def smith_clips(p):
    T = p.tool
    hu, hn = T["rest"], T["rest"].n
    I = A.frame(T["u"], hu.n)

    def hammer(target, d, pal=(1, 0.0, 0.0)):
        """Grip that puts the hammer's striking face on `target` with the haft along d."""
        d = norm(d)
        D = A.frame(d, v(*pal)) @ I.T
        return (v(*target) - D @ (T["strike"] - T["c"]), d, v(*pal))

    def grip(pos, d, pal):
        return (v(*pos), norm(d), v(*pal))

    # the tongs hold the bar flat on the anvil, 0.75 high and 0.55 in front
    bar = v(0.03, -0.56, 0.775)
    td = norm(v(-0.55, -0.82, -0.12))
    tpal = v(0.1, 0.1, -1)
    Dl = A.frame(td, tpal) @ A.frame(T["ul"], T["handl"].n).T
    tongs = (bar - Dl @ (T["tip"] - T["cl"]), td, tpal)

    stand = dict(hip=v(0, 0.02, -0.055), pelvis=v(4, 8, 0), spine=v(17, 2, 0), head=v(10, -6, 0),
                 foot_l=v(0.075, -0.17, 0), foot_r=v(-0.085, 0.09, 0), footyaw_l=10.0, footyaw_r=-30.0,
                 grip_l=tongs, elbow_l=v(1, 0.4, -0.3), elbow_r=v(-0.85, 0.7, -0.2), shrug_l=0.0, shrug_r=0.0)
    down = norm(v(0.30, -0.93, -0.22))
    ready = dict(stand, grip_r=grip((-0.27, -0.27, 1.13), (0.15, -0.8, 0.55), (1, 0, 0)))
    back = dict(stand, spine=v(11, -8, 0), head=v(15, 4, 0), pelvis=v(3, 2, 0), shrug_r=9.0,
                grip_r=grip((-0.34, -0.22, 1.38), (0.02, -0.3, 0.95), (1, -0.1, 0.0)), elbow_r=v(-1, 0.35, -0.3))
    hitp = dict(stand, spine=v(23, 9, 0), head=v(8, -10, 0), hip=v(0, 0.015, -0.075),
                grip_r=hammer((-0.02, -0.55, 0.77), down))
    bounce = dict(hitp, spine=v(21, 7, 0), grip_r=hammer((-0.035, -0.53, 0.87), down))
    rest_ = dict(stand, spine=v(10, 3, 0), head=v(8, -4, 0), grip_r=grip((-0.33, -0.16, 0.90), (0.12, -0.85, -0.5), (1, 0, 0)))
    turned = tongs[0], tongs[1], v(0.95, -0.1, -0.3)       # the bar rolled over with a turn of the wrist
    lifted = (tongs[0] + v(0.02, 0.05, 0.13), tongs[1], tongs[2])

    K = [(0.0, ready)]

    def blow(t, big=1.0):
        b = back if big >= 1 else dict(back, grip_r=grip((-0.32, -0.19, 1.32), (0.05, -0.45, 0.9), (1, -0.05, 0)), spine=v(14, -4, 0))
        K.extend([(t - 0.30, b), (t - 0.17, b), (t, hitp), (t + 0.09, bounce), (t + 0.30, ready)])

    blow(0.8)
    blow(1.8)
    blow(2.7, 0.5)
    K.extend([(3.45, rest_), (3.9, dict(rest_, grip_l=turned, head=v(14, -14, 4))),
              (4.5, dict(rest_, grip_l=turned, head=v(16, -10, 6), spine=v(19, 4, 0))), (5.0, ready)])
    blow(5.6)
    blow(6.5)
    blow(7.3, 0.5)
    K.extend([(7.95, dict(rest_, grip_l=lifted, head=v(2, -12, 6), spine=v(8, 4, 0))),
              (8.55, dict(rest_, grip_l=lifted, head=v(4, -16, -3), spine=v(9, 5, 0))), (9.3, ready)])

    def work(t):
        P = dict(stand)
        i = 0
        while i < len(K) - 2 and t % 9.6 >= K[i + 1][0]:
            i += 1
        keys_ = K + [(9.6, K[0][1])]
        t = t % 9.6
        i = 0
        while i < len(keys_) - 2 and t >= keys_[i + 1][0]:
            i += 1
        (t0, a), (t1, b) = keys_[i], keys_[i + 1]
        x = np.clip((t - t0) / (t1 - t0), 0, 1)
        if b is hitp:                                   # the blow speeds up into the iron
            x = x * x
        elif a is hitp:
            x = 1 - (1 - x) ** 2
        else:
            x = x * x * (3 - 2 * x)
        P = {k: A._lerp(a[k], b[k], x) for k in a}
        return P

    stance = dict(hip=v(0, 0, -0.012), pelvis=v(0, 0, 0), spine=v(2, 0, 0), head=v(0, 0, 0),
                  foot_l=v(0.075, -0.03, 0), foot_r=v(-0.075, 0.03, 0), footyaw_l=16.0, footyaw_r=-17.0,
                  grip_r=grip((-0.36, -0.07, 0.93), (0.06, -0.70, -0.71), (1, 0.1, 0)),
                  grip_l=grip((0.36, -0.05, 0.93), (-0.05, -0.66, -0.75), (-1, 0.1, 0)),
                  elbow_r=v(-0.7, 0.75, -0.2), elbow_l=v(0.7, 0.75, -0.2), shrug_l=0.0, shrug_r=0.0)

    def idle(t):
        a = TAU * t / 8.0
        sway, br = np.sin(a), np.sin(a * 2)
        P = dict(stance)
        P["hip"] = v(-0.025 * sway, 0.003 * br, -0.015)
        P["pelvis"] = v(0, -1.5 * sway, 2.0 * sway)
        P["spine"] = v(2 + 0.9 * br, 1.5 * np.sin(a + 0.8), -2.3 * sway)
        yaw = np.mean([np.interp((t + o) % 8, [0, 1.5, 2.4, 3.8, 4.6, 6.0, 7.0, 8], [0, 0, -24, -24, 6, 17, 17, 0])
                       for o in np.linspace(-0.35, 0.35, 9)])
        P["head"] = v(1.5 * np.sin(a * 3), yaw, sway)
        for s, sg in (("r", -1), ("l", 1)):
            g, d, n = stance["grip_" + s]
            P["grip_" + s] = (g + v(-0.018 * sway, 0.005 * br, 0.005 * br), norm(d + v(0, 0.03 * br, 0.02 * sway * sg)), n)
        P["shrug_l"] = P["shrug_r"] = 1.0 + br * 1.3
        return P

    return {"idle": (8.0, idle), "work": (9.6, work)}
