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


def coif_paint(p, value):
    def paint(P, N, col):
        e = value(P)
        col = col * (1 - 0.3 * sstep(0.0028, 0.001, np.abs(e - 0.010)))[:, None]      # the stitched hem
        col = col * (1 - 0.35 * sstep(0.0026, 0.0008, np.abs(P[:, 0])) * (e > 0.004))[:, None]     # centre seam
        col = col * (1 - 0.18 * sstep(0.03, 0.0, e) * sstep(0.45, 0.75, B.fbm(P, 30, 46)))[:, None]   # sweat at the edge
        return col
    return paint


def chin_strap(p, shader, value):
    """The coif's ties, passing under the chin."""
    def on_skin(q, gap=0.0045):
        hit, n, _, _ = p.tree.find_nearest(Vector(q))
        return np.array(hit) + np.array(n) * gap
    path = [(0.074, p.head_j[1] - 0.012, p.eye_z - 0.060), (0.066, p.head_j[1] - 0.038, p.eye_z - 0.088),
            (0.045, p.mouth[1] + 0.058, p.chin_z + 0.006), (0.022, p.mouth[1] + 0.042, p.chin_z - 0.008)]
    pts = [on_skin(v(*q)) for q in path]
    pts += [on_skin(v(0, p.mouth[1] + 0.040, p.chin_z - 0.012))]
    pts += [q * v(-1, 1, 1) for q in pts[-2::-1]]
    fine = []
    for a, b in zip(pts, pts[1:]):
        fine += [a, on_skin((a + b) / 2)]
    fine.append(pts[-1])
    V, F = G.tube(fine, [(0.0065, 0.0022)] * len(fine), 6, ref=(0, -1, 0), power=0.6)
    p.add("chinstrap", V, F, high_of(V, F), shader, p.weights(np.asarray(V), F, 2), density=1.2)


# ---------------------------------------------------------------- the swordmaster
def swordmaster(base):
    p = Person(base, "swordmaster", 1.77, gender=1.0, age=47, muscle=0.66, weight=0.45, size=2048,
               skin="middleage_caucasian_male",
               details=[("cheek/*-cheek-volume-decr", 0.55), ("cheek/*-cheek-bones-incr", 0.6), ("nose/nose-hump-incr", 0.6),
                        ("chin/chin-bones-incr", 0.4), ("chin/chin-width-incr", 0.25), ("forehead/forehead-scale-vert-incr", 0.15),
                        ("eyebrows/eyebrows-trans-down", 0.08), ("mouth/mouth-scale-vert-decr", 0.25), ("nose/nose-scale-horiz-incr", 0.2)])
    hair_dark, grey = (0.20, 0.16, 0.12), (0.60, 0.57, 0.52)
    chin = lambda P: 0.66 + 0.24 * sstep(0.035, 0.008, np.abs(P[:, 0])) * sstep(p.mouth[2], p.mouth[2] - 0.03, P[:, 2])
    scalp = lambda P: p.scalp_mask(P, front=0.073, temple=0.06)
    skin = p.skin_shader(tone=(0.90, 0.79, 0.72), stubble=0.85, hair_col=(0.24, 0.20, 0.17), brow="eyebrow008",
                         brow_col=(0.30, 0.25, 0.20), scalp=scalp, grime=0.55, aged=("old_caucasian_male", 0.55), lines=0.8)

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

    theta = [0, 0.6, 1.0, 1.25, 1.45, 1.7, 2.2, np.pi]
    edge = [0.062, 0.058, 0.036, -0.018, -0.062, -0.070, -0.076, -0.080]
    coif_value = lambda P: p.cap_value(P, theta, edge)
    ears = lambda P: (np.abs(P[:, 0]) > 0.066) & (P[:, 2] > p.eye_z - 0.075) & (P[:, 2] < p.eye_z + 0.035) & (coif_value(P) > 0.001)
    p.head_part(scarred, 2600, drop=lambda P: (coif_value(P) > 0.018) | ears(P))
    head_high = next(x for x in p.parts if x.name == "head").high
    p.eye_parts((0.19, 0.21, 0.21))
    p.hands_part(skin, 1900, up=0.045)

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
    Vl, Fl = G.decimate(V, F, 2150)
    Vl, Fl, src = G.rim(Vl, Fl, 0.010)
    W = p.cloth_weights(Vl, Fl, waist - 0.07, hem)
    p.add("gambeson", Vl, Fl, high, sh, W, density=1.0, uv_angle=70)
    hose = p.cloth((0.21, 0.18, 0.16), "poly_wool_herringbone", 0.16, 0.45, 0.8, 0.2, grime=1.0, seed=4)
    p.hose(hem + 0.11, boot_top - 0.06, hose, 440)
    p.boots(boot_top, p.boot_shader((0.22, 0.14, 0.085), boot_top), 620)
    belt(p, high, (Vl, W), waist)
    blade(p)

    # a linen arming coif tied under the chin; a short grizzled beard
    linen = p.cloth((0.60, 0.53, 0.40), "rough_linen", 0.11, 0.65, 1.2, 0.14, grime=0.0, seed=45, stain=0.12,
                    paint=coif_paint(p, coif_value))
    p.cap("coif", coif_value, linen, 520)
    chin_strap(p, linen, coif_value)
    p.hair_shell("beard", p.face_masks, 0.34, 0.0011, 0.0048, 560,
                 p.hair_shader(hair_dark, grey, chin, 2, mask=p.face_masks, under=(scarred, head_high)),
                 lumpy=0.0011, density=1.35)
    p.hair_shell("beardfuzz", p.face_masks, 0.3, 0.0023, 0.0056, 420,
                 p.hair_alpha_shader(p.face_masks, hair_dark, grey, chin, 3), mat=1, lumpy=0.0014, droop=0.0025, density=1.3)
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
def garment(p, name, shader_args, waist, hem, ease, bust=False, flare=0.05, skirt_ease=0.022, sleeve=0.015, neck=(0.012, 0.3),
            tris=2400, seed=3, skirt_amp=0.012, v_neck=0.0, leg=0.85, steps=9, density=1.0, after=None,
            gathers=True, **kw):
    """A tunic, shirt or kirtle: loose shell, lofted skirt, folds, decimated, hemmed and weighted."""
    rings = p.skirt_rings(waist + 0.02, hem - 0.05, skirt_ease, flare, steps=steps)
    extra = [G.loft(rings, True)]
    if bust:                                              # cloth bridges under and between the breasts
        extra.append(G.loft(p.skirt_rings(p.neck[2] - 0.135, waist + 0.005, 0.0, 0.0, steps=7)[:], True))
    V, F = p.shell(ease, extra)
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
    V = folds(p, V, F, waist, hem, seed, skirt_amp, under_belt=gathers)
    if after:
        V = after(V, F)
    sh = p.cloth(*shader_args, **kw)
    high = high_of(V, F)
    Vl, Fl = G.decimate(V, F, tris)
    Vl, Fl, _ = G.rim(Vl, Fl, 0.009)
    W = p.cloth_weights(Vl, Fl, waist - 0.07, hem, leg)
    p.add(name, Vl, Fl, high, sh, W, density=density, uv_angle=70)
    return high, Vl, W


def fold_shade(p, hem, waist, seed):
    """Darker hollows where a long skirt hangs in folds (in step with the sculpted folds)."""
    def paint(P, N, col):
        th = np.arctan2(P[:, 0], -(P[:, 1] - p.cy))
        s = np.sin(th * 13 + (B.fbm(P, 3, seed) * 2 - 1) * 3)
        k = sstep(waist - 0.05, hem + 0.1, P[:, 2]) * (np.abs(P[:, 0]) < 0.36)
        return col * (1 + 0.17 * s * k)[:, None]
    return paint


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
    p.tool = dict(c=c, u=u, face=face, strike=at + face * 0.08, rest=hand, cl=cl, ul=ul, bar=at_l(0.375), handl=handl, nl=nl)


def smith(base):
    p = Person(base, "smith", 1.80, gender=1.0, age=36, muscle=0.98, weight=0.70, size=2048,
               skin="middleage_caucasian_male",
               details=[("head/head-square", 0.5), ("nose/nose-scale-horiz-incr", 0.5), ("nose/nose-hump-decr", 0.2),
                        ("chin/chin-width-incr", 0.5), ("neck/neck-scale-horiz-incr", 0.55), ("neck/neck-scale-depth-incr", 0.4),
                        ("cheek/*-cheek-volume-incr", 0.25), ("eyebrows/eyebrows-trans-down", 0.1),
                        ("forehead/forehead-nubian-incr", 0.15), ("mouth/mouth-scale-vert-decr", 0.2)])
    hair_dark, grey = (0.17, 0.10, 0.06), (0.45, 0.38, 0.30)
    scalp = lambda P: p.scalp_mask(P, front=0.082, temple=0.063, back=-0.055)
    skin = p.skin_shader(tone=(0.93, 0.79, 0.71), stubble=1.45, hair_col=(0.14, 0.095, 0.07), brow="eyebrow008",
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

    theta = [0, 0.6, 1.0, 1.25, 1.5, 1.75, 2.3, np.pi]
    edge = [0.064, 0.060, 0.047, 0.032, 0.034, 0.022, -0.022, -0.040]
    cap_value = lambda P: p.cap_value(P, theta, edge)
    p.head_part(sooty, 2850, low=0.085, drop=lambda P: cap_value(P) > 0.018)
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
    def seams4(P, N, col):
        th = np.arctan2(P[:, 0], -(P[:, 1] - p.head_j[1]))
        d = np.abs(((th - 0.02) / (TAU / 4)) % 1.0 - 0.5)
        col = col * (1 - 0.4 * sstep(0.485, 0.497, d))[:, None]
        col[(np.abs(d - 0.465) < 0.006) & (np.sin(P[:, 2] * 1100) > 0)] *= 1.6
        col = col * (1 - 0.3 * sstep(0.0028, 0.001, np.abs(cap_value(P) - 0.011)))[:, None]
        return col + (v(0.42, 0.30, 0.19) - col) * (sstep(0.55, 0.75, B.fbm(P, 45, 75)) * 0.3)[:, None]
    hide = p.cloth((0.30, 0.19, 0.11), "brown_leather", 0.12, 0.75, 1.3, 0.3, grime=0.0, seed=43, paint=seams4, stain=0.4)
    p.cap("cap", cap_value, hide, 480, off=0.0068, hem=0.0042, seed=7, lumpy=0.0022)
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

    # the anvil's face is 0.82 high, 0.55 in front; the tongs hold the bar flat on it
    bar = v(0.03, -0.555, 0.829)
    td = norm(v(-0.55, -0.82, 0.0))
    tpal = v(0.0, 0.0, -1)
    Dl = A.frame(td, tpal) @ A.frame(T["ul"], T["handl"].n).T
    tongs = (bar - Dl @ (T["bar"] - T["cl"]), td, tpal)

    stand = dict(hip=v(0, 0.02, -0.055), pelvis=v(4, 8, 0), spine=v(17, 2, 0), head=v(10, -6, 0),
                 foot_l=v(0.075, -0.17, 0), foot_r=v(-0.085, 0.09, 0), footyaw_l=10.0, footyaw_r=-30.0,
                 grip_l=tongs, elbow_l=v(1, 0.4, -0.3), elbow_r=v(-0.85, 0.7, -0.2), shrug_l=0.0, shrug_r=0.0)
    down = norm(v(0.30, -0.954, 0.0))
    ready = dict(stand, grip_r=grip((-0.27, -0.27, 1.13), (0.15, -0.8, 0.55), (1, 0, 0)))
    back = dict(stand, spine=v(11, -8, 0), head=v(15, 4, 0), pelvis=v(3, 2, 0), shrug_r=9.0,
                grip_r=grip((-0.34, -0.22, 1.38), (0.02, -0.3, 0.95), (1, -0.1, 0.0)), elbow_r=v(-1, 0.35, -0.3))
    hitp = dict(stand, spine=v(23, 9, 0), head=v(8, -10, 0), hip=v(0, 0.015, -0.075),
                grip_r=hammer((-0.015, -0.55, 0.828), down))
    bounce = dict(hitp, spine=v(21, 7, 0), grip_r=hammer((-0.03, -0.535, 0.905), down))
    rest_ = dict(stand, spine=v(10, 3, 0), head=v(8, -4, 0), grip_r=grip((-0.33, -0.16, 0.90), (0.12, -0.85, -0.5), (1, 0, 0)))
    turned = tongs[0], tongs[1], v(0.55, -0.4, -0.73)       # the bar rolled over with a turn of the wrist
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
        P["hip"] = v(-0.022 * sway, 0.003 * br, -0.022)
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


# ---------------------------------------------------------------- the innkeeper
def gorget(p, hood, sh):
    """The cloth falling from the throat over the shoulders, laid onto the dress as drawn."""
    dress = next(x for x in p.parts if x.name == "kirtle")
    tree = G.bvh(dress.V, dress.F)
    axis = v(0, p.neck[1] + 0.008, 0)
    n, rows = 44, 7
    z_top = p.neck[2] + 0.024
    V = np.zeros((rows, n, 3))
    c0 = axis + v(0, 0, p.neck[2] - 0.19)
    for j, t in enumerate(np.linspace(0, TAU, n, endpoint=False)):
        d = v(np.sin(t), -np.cos(t), 0)
        hit = hood.tree.ray_cast(Vector(axis + v(0, 0, z_top)), Vector(d), 0.3)[0]
        r0 = (np.linalg.norm(np.array(hit)[:2] - axis[:2]) if hit is not None else 0.07) + 0.005
        front, side = max(np.cos(t), 0), abs(np.sin(t))
        r1 = max(0.130 - 0.028 * side, r0 + 0.022)          # short at the sides, to lie on the shoulders
        # the dress's surface along this bearing, from the throat outwards over chest or shoulder
        prof = []
        for phi in np.radians(np.linspace(88, 12, 60)):
            u = d * np.cos(phi) + v(0, 0, np.sin(phi))
            h = tree.ray_cast(Vector(c0 + u * 0.6), Vector(-u), 0.6)[0]
            if h is not None:
                q = np.array(h) + u * 0.014
                rr = np.linalg.norm(q[:2] - axis[:2])
                if not prof or rr > prof[-1][0] + 0.001:
                    prof.append((rr, q[2]))
        pr, pz = np.array(prof).T
        for i in range(rows):
            f = i / (rows - 1)
            r = r0 + (r1 - r0) * f ** 0.85
            ripple = 0.004 * f * (1 + np.sin(t * 15 + 1.7 * np.sin(t * 4)))
            z = np.interp(r, pr, pz) + ripple
            k = sstep(0.0, 0.3, f)
            z = max(z, p.neck[2] - 0.16) * k + max(z_top, z) * (1 - k)
            q = axis + d * r
            V[i, j] = (q[0], q[1], z)
    F = []
    for i in range(rows - 1):
        for j in range(n):
            k = (j + 1) % n
            F.append([i * n + j, (i + 1) * n + j, (i + 1) * n + k, i * n + k])
    d0 = V[0] - axis
    d0[:, 2] = 0
    V[0] -= norm(d0) * 0.006                                  # the top edge is tucked up inside the hood
    V[0, :, 2] += 0.004
    ring_ = V[0] * 0.45 + V[1] * 0.55
    ring_[:, 2] = V[0, :, 2] - 0.009
    V = V.reshape(-1, 3)
    if np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]])[2] < 0:
        F = [f[::-1] for f in F]
    D, Nn = G.nearest_dist(tree, V)
    close = (D < 0.011) & (D > -0.05)
    V[close] += Nn[close] * (0.011 - D[close])[:, None]
    high = high_of(V, F)
    Vr, Fr, _ = G.rim(V, F[:], 0.004, 0.002)
    W = G.transfer_weights(dress.V, dress.W, Vr)
    p.add("gorget", Vr, Fr, high, sh, W, density=1.2)
    # the twist of cloth round the throat where hood and cape meet
    out = ring_ - axis
    out[:, 2] = 0
    ring_ += norm(out) * 0.004
    hv, hf = G.closed_tube(G.resample(ring_, 34), 0.0135, 5)
    p.add("throat", hv, hf, high_of(hv, hf), sh, G.transfer_weights(Vr, W, hv), density=1.1)


def opening(p):
    """The oval of the face left bare by the wimple: centre height, half width, half height."""
    top, bottom = p.eye_z + 0.058, p.chin_z + 0.001
    return (top + bottom) / 2, 0.0645, (top - bottom) / 2


def wimple(p, over, shader_args, tris=1250):
    """Linen over head and throat, open at the face, falling to the shoulders."""
    V0 = p.V[:p.base.NBODY]
    head = p.body.bw("head", "neck")[:p.base.NBODY]
    sel = np.zeros(len(p.V), bool)
    sel[:p.base.NBODY] = (head > 0.4) & (V0[:, 2] > p.chin_z - 0.02) & (np.abs(V0[:, 0]) < 0.13)
    F = p.body_faces(sel)
    Vh, Fh = G.keep_faces(p.V, F, [True] * len(F))
    Vh = Vh + G.vnormals(Vh, G.tris_of(Fh)) * 0.014
    head_solid = p._capped(Vh, Fh)
    arm = p.body.bw("upperarm", "lowerarm", "hand")[:p.base.NBODY]
    Vb = V0[arm < 0.6]
    th = np.linspace(0, TAU, 40, endpoint=False)
    dirs = np.stack([np.sin(th), -np.cos(th)], 1)
    rings = []
    cy = p.head_j[1] + 0.012
    for z, ease, wide in ((p.neck[2] - 0.11, 0.012, 0.112), (p.neck[2] - 0.055, 0.02, 0.112), (p.neck[2] + 0.005, 0.026, 0.092),
                          (p.chin_z + 0.015, 0.020, 0.085), (p.mouth[2] + 0.02, 0.014, 0.095), (p.eye_z, 0.013, 0.095),
                          (p.eye_z + 0.04, 0.012, 0.095)):
        s = Vb[(np.abs(Vb[:, 2] - z) < 0.022) & (np.abs(Vb[:, 0]) < wide)]
        c = v(0, (s[:, 1].min() + s[:, 1].max()) / 2 if z < p.neck[2] + 0.02 else cy)[:2]
        r = ((s[:, :2] - c) @ dirs.T).max(0) + ease
        if z > p.chin_z + 0.01:                           # cloth hangs straight from the crown at the back and sides
            r = np.maximum(r, 0.078 + 0.016 * np.clip(-np.cos(th), 0, 1))
        rings.append(np.column_stack([c + dirs * r[:, None], np.full(len(th), z)]))
    V, F = G.remesh(*G.join(head_solid, G.loft(rings, True)), 0.006)
    V = G.smooth(V, F, 16, 0.55)
    V = G.clearance(V, p.tree, 0.008)
    low_ = np.where(V[:, 2] < p.neck[2] + 0.0)[0]           # the drape lies over the kirtle
    V[low_] = G.clearance(V[low_], over.tree, 0.012)
    V = G.smooth(V, F, 3, 0.5)
    V[low_] = G.clearance(V[low_], over.tree, 0.009)
    zc, a, b = opening(p)

    def rad(P):
        return np.sqrt((P[:, 0] / a) ** 2 + ((P[:, 2] - zc) / b) ** 2)

    # the opening, cut as a clean line; the edge of the cloth lies back against the face
    front = V[:, 1] < p.head_j[1]
    V, F = G.iso_clip(V, F, np.where(front, rad(V) - 1.09, 1.0))
    V, F = G.cut(V, F, (0, 0, p.neck[2] + 0.019), (0, 0, -1))
    V, F = G.largest_shell(V, F)
    N = G.vnormals(V, G.tris_of(F))
    ang = np.arctan2(V[:, 0], -(V[:, 1] - p.neck[1]))
    low = sstep(p.chin_z + 0.02, p.neck[2] - 0.03, V[:, 2])
    d = low * 0.0025 * np.sin(ang * 17 + G.fbm(V, 9, 5) * 4) + G.fbm(V, 12, 6) * 0.0032
    d += np.sin(V[:, 2] * 230 + np.abs(V[:, 0]) * 90) * 0.0022 * sstep(p.chin_z + 0.05, p.chin_z - 0.01, V[:, 2]) * (1 - low)
    hold = sstep(1.1, 1.45, rad(V))
    V = V + N * (d * np.maximum(hold, low))[:, None]

    # where the face is round the oval (smoothed, so the hem cannot jump)
    ts = np.linspace(0, TAU, 40, endpoint=False)
    ys = []
    for t in ts:
        x, z = a * 1.02 * np.cos(t), zc + b * 1.02 * np.sin(t)
        hit = p.tree.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)), 2.0)[0]
        ys.append(min(hit.y, p.mouth[1] + 0.082) if hit is not None else p.mouth[1] + 0.082)
    ys = np.array(ys)
    for _ in range(3):
        ys = np.minimum(ys, (np.roll(ys, 1) + 2 * ys + np.roll(ys, -1)) / 4)
    r = rad(V)
    for i in np.where((r < 1.5) & (V[:, 1] < p.head_j[1]))[0]:
        t = np.arctan2((V[i, 2] - zc) / b, V[i, 0] / a) % TAU
        k = sstep(1.5, 1.12, r[i])
        V[i, 1] = V[i, 1] * (1 - k) + (np.interp(t, ts, ys, period=TAU) + 0.003) * k

    def paint(P, N_, col):
        r = rad(P)
        veil = p.eye_z + 0.088 - 1.9 * P[:, 0] ** 2 / 0.1 - 0.55 * np.maximum(P[:, 1] - p.head_j[1] + 0.02, 0)
        col = col * (1 - 0.22 * sstep(0.004, 0.001, np.abs(P[:, 2] - veil)) * (P[:, 2] > p.eye_z + 0.02) * (P[:, 1] < p.head_j[1] - 0.02))[:, None]
        col = col * (1 - 0.2 * sstep(0.0022, 0.0008, np.abs(r - 1.14) * a) * (P[:, 1] < p.head_j[1] - 0.01))[:, None]
        col = col * (1 - 0.25 * sstep(0.004, 0.0015, np.abs(P[:, 2] - p.neck[2] + 0.060)))[:, None]
        return col
    sh = p.cloth(*shader_args, paint=paint, grime=0.0, mott=0.07, stain=0.1, seed=51, contrast=0.45, bump=1.0)
    high = high_of(V, F)
    Vl, Fl = G.decimate(V, F, tris)
    Vl, Fl, _ = G.rim(Vl, Fl, 0.006, 0.003)
    W = p.weights(Vl, Fl, 5)
    p.add("wimple", Vl, Fl, high, sh, W, density=1.35, uv_angle=70)
    # the folded hem: from under the edge, over a soft roll, to lie flat and tuck into the hood
    rows = []
    for scale, dy in ((0.985, 0.004), (0.99, -0.0028), (1.05, -0.0062), (1.13, -0.0042), (1.17, 0.010)):
        rows.append(np.array([(a * scale * np.cos(t), y + dy, zc + b * scale * np.sin(t)) for t, y in zip(ts, ys)]))
    hv, hf = G.loft(rows, False)
    if np.cross(hv[hf[0][1]] - hv[hf[0][0]], hv[hf[0][2]] - hv[hf[0][0]])[1] > 0:
        hf = [f[::-1] for f in hf]
    p.add("wimplehem", hv, hf, high_of(hv, hf), sh, p.weights(hv, hf, 3), density=1.3)
    gorget(p, high, sh)
    return high


def innkeeper(base):
    p = Person(base, "innkeeper", 1.62, gender=0.0, age=52, muscle=0.5, weight=0.92, size=2048,
               skin="middleage_caucasian_female",
               details=[("head/head-round", 0.4), ("head/head-fat-incr", 0.45), ("head/head-age-incr", 0.55), ("cheek/*-cheek-volume-incr", 0.7), ("nose/nose-scale-horiz-incr", 0.35),
                        ("nose/nose-point-up", 0.2), ("chin/chin-width-incr", 0.4), ("neck/neck-scale-horiz-incr", 0.4),
                        ("mouth/mouth-scale-vert-decr", 0.2), ("breast/female-old-averagemuscle-averageweight-maxcup-minfirmness", 0.55),
                        ("cheek/*-cheek-trans-down", 0.4)])
    skin = p.skin_shader(tone=(0.91, 0.84, 0.79), brow="eyebrow001", brow_col=(0.26, 0.19, 0.14), grime=0.3,
                         aged=("old_caucasian_female", 0.85), lines=1.05)

    def ruddy(P, N, ao, uv):
        col, off = skin(P, N, ao, uv)
        for sg in (1, -1):
            d = np.linalg.norm((P - v(sg * 0.042, p.eyes[0][0][1] + 0.0, p.eye_z - 0.036)) * [1, 0.6, 1.2], axis=1)
            col += (col * v(1.01, 0.945, 0.94) - col) * sstep(0.036, 0.004, d)[:, None]
        zc, a, b = opening(p)                            # the hem's soft shadow on brow and cheeks
        r = np.sqrt((P[:, 0] / a) ** 2 + ((P[:, 2] - zc) / b) ** 2)
        col *= (1 - 0.42 * sstep(0.74, 1.02, r) * (P[:, 1] < p.head_j[1]))[:, None]
        return col, off

    p.head_part(ruddy, 2600, low=0.05)
    p.eye_parts((0.20, 0.17, 0.09))
    p.hands_part(ruddy, 1950, up=0.10)
    waist = p.J["pelvis"][2] + 0.085
    hem = 0.075
    ease = p.ease(0.014, 0.012, 0.009, 0.008)
    madder = (0.40, 0.18, 0.12)
    high, Vl, W = garment(p, "kirtle", (madder, "rough_linen", 0.2), waist, hem, ease, flare=0.085, skirt_ease=0.02,
                          bust=True, gathers=False, sleeve=0.075, neck=(0.016, 0.25), tris=2150, contrast=0.6, bump=1.1, seed=53, skirt_amp=0.021,
                          paint=seams(p, hem, fold_shade(p, hem, waist, 9)), grime=0.85, steps=16, leg=0.75)
    cuff = p.cloth((0.46, 0.22, 0.15), "rough_linen", 0.2, 0.6, 1.0, 0.16, grime=0.2, seed=55)
    for s in "lr":
        w, e = p.J["hand_" + s], p.J["lowerarm_" + s]
        ax = norm(w - e)
        roll(p, "cuff_" + s, high, w - ax * 0.09, ax, cuff, (W, Vl), n=11, length=0.042, swell=0.008)

    def apron_paint(P, N, col):
        x, z = np.abs(P[:, 0]), P[:, 2]
        col = col * (1 - 0.2 * sstep(0.0025, 0.0008, np.abs(z - 0.335)))[:, None]
        for cz, cx, s in ((0.74, 0.06, 0.09), (0.55, -0.05, 0.12), (0.9, -0.09, 0.06)):
            d = np.hypot(P[:, 0] - cx, z - cz) + (B.fbm(P, 45, 81) - 0.5) * 0.08
            col = col * (1 - (v(0.055, 0.085, 0.125)[None, :] * sstep(s, s * 0.45, d)[:, None]))
        col = col * (1 - 0.1 * sstep(0.05, 0.0, np.abs(np.abs(P[:, 0]) - 0.07)) * sstep(0.008, 0.0, np.abs(np.sin(P[:, 0] * 45))))[:, None]
        return col
    linen = p.cloth((0.66, 0.60, 0.48), "rough_linen", 0.16, 0.55, 1.2, 0.12, grime=0.8, seed=57, paint=apron_paint, stain=0.16)
    panel(p, "apron", high, [(waist + 0.01, 0.135), (waist - 0.10, 0.175), (0.60, 0.205), (0.30, 0.235)], linen, (W, Vl),
          nx=13, gap=0.022, fold=0.008, pleats=11, wrap=0.035, seed=2)
    p.band("girdle", high, waist + 0.012, 0.042, p.cloth((0.55, 0.49, 0.38), "rough_linen", 0.12, 0.6, 1.0, 0.15, grime=0.3, seed=59),
           (W, Vl), n=30, off=0.008)
    shoe = p.boot_shader((0.20, 0.13, 0.085), 0.13, 61)
    p.boots(0.13, shoe, 420)
    wimple(p, high, ((0.74, 0.66, 0.52), "rough_linen", 0.13), 950)
    p.clips = innkeeper_clips(p, high, waist)
    return p


def innkeeper_clips(p, high, waist):
    def surface(frm, to):
        d = norm(v(*to) - v(*frm))
        hit = high.tree.ray_cast(Vector(frm), Vector(d), 3.0)[0]
        return np.array(hit) if hit is not None else v(*to)

    hipz = waist + 0.0
    hips = {}
    for s, sg in (("l", 1), ("r", -1)):
        q = surface((sg * 1.0, 0.0, hipz - 0.02), (0, 0.0, hipz - 0.02))
        hips[s] = (q + v(sg * 0.035, 0.028, 0.038), v(-sg * 0.28, -0.88, -0.38), v(-sg * 0.92, -0.05, -0.38))
    fz = waist - 0.12
    front = surface((0.06, -1.0, fz), (0.06, 0.0, fz))[1] - 0.04
    base = dict(hip=v(0, 0, -0.01), pelvis=v(0, 0, 0), spine=v(1, 0, 0), head=v(2, 0, 0),
                foot_l=v(0.02, -0.03, 0), foot_r=v(-0.02, 0.02, 0), footyaw_l=16.0, footyaw_r=-14.0,
                hand_l=hips["l"], hand_r=hips["r"], elbow_l=v(1, 0.45, 0.05), elbow_r=v(-1, 0.45, 0.05),
                shrug_l=0.0, shrug_r=0.0)

    def wiping(k):
        out = dict(base, spine=v(9, 0, 0), head=v(20, 0, 0), elbow_l=v(0.9, 0.55, -0.1), elbow_r=v(-0.9, 0.55, -0.1))
        for s, sg, ph in (("l", 1, 0.0), ("r", -1, 1.0)):
            up = np.sin(k * np.pi + ph * np.pi)
            out["hand_" + s] = (v(sg * (0.082 - 0.018 * up), front - 0.028, fz + 0.075 + 0.04 * up),
                                v(-sg * 0.45, -0.18, -0.88), v(-sg * 0.45, 0.89, 0.0))
        return out

    # fingers down the front of the apron: the hands go by way of the sides to stay out of the skirt
    via = {}
    for s, sg in (("l", 1), ("r", -1)):
        via["hand_" + s] = (v(sg * 0.27, front + 0.02, fz + 0.12), v(-sg * 0.35, -0.55, -0.75), v(-sg * 0.8, 0.45, -0.2))
    mid = dict(base, spine=v(5, 0, 0), head=v(10, 0, 0), **via)

    K = [(0.0, {}), (1.6, dict(head=v(0, 27, -2), spine=v(1, 6, 0))), (2.9, dict(head=v(1, 30, -2), spine=v(1, 7, 0))),
         (4.2, dict(head=v(3, -8, 3))), (4.9, dict(head=v(2, -12, 3))), (5.45, mid), (5.95, wiping(0)), (6.35, wiping(1)),
         (6.75, wiping(2)), (7.15, wiping(3)), (7.55, wiping(4)), (7.95, mid), (8.6, dict(head=v(0, -24, -1), spine=v(1, -5, 0))),
         (9.5, dict(head=v(1, -20, 0), spine=v(1, -4, 0))), (10.0, {})]

    def idle(t):
        t = t % 10.0
        P = A.keys(base, K, t)
        a = TAU * t / 10.0
        sway, br = np.sin(a), np.sin(a * 3)
        P["hip"] = base["hip"] + v(0.022 * sway, 0, -0.004 - 0.003 * np.cos(2 * a))
        P["pelvis"] = v(0, 0, -1.8 * sway)
        P["spine"] = P["spine"] + v(0.8 * br, 0, 2.0 * sway)
        P["shrug_l"] = P["shrug_r"] = 1.2 + 1.2 * br
        for s in "lr":                                   # hands on hips ride the sway
            w, f, n = P["hand_" + s]
            P["hand_" + s] = (w + v(0.022 * sway, 0, 0.004 * br), f, n)
        return P

    return {"idle": (10.0, idle)}


# ---------------------------------------------------------------- the farmer
def collar(p, garment_name, shader, W_src, radius=0.0115):
    """A turned band laid along a garment's neck opening, over its cut edge."""
    part = next(x for x in p.parts if x.name == garment_name)
    edges = {}
    for f in part.F:
        for a, b in zip(f, list(f[1:]) + [f[0]]):
            k = (min(a, b), max(a, b))
            edges[k] = edges.get(k, 0) + 1
    ids = sorted({i for k, c in edges.items() if c == 1 for i in k if part.V[i][2] > p.neck[2] - 0.11
                  and np.linalg.norm(part.V[i][:2] - (0, p.neck[1])) < 0.13})
    pts = part.V[ids]
    axis = v(0, p.neck[1], 0)
    ang = np.arctan2(pts[:, 0], -(pts[:, 1] - axis[1]))
    rad = np.linalg.norm(pts[:, :2] - axis[:2], axis=1)
    order = np.argsort(ang)
    ts = np.linspace(-np.pi, np.pi, 24, endpoint=False)
    r = np.interp(ts, ang[order], rad[order], period=TAU)
    z = np.interp(ts, ang[order], pts[order, 2], period=TAU)
    for _ in range(4):
        r = (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4
        z = (np.roll(z, 1) + 2 * z + np.roll(z, -1)) / 4
    path = np.column_stack([np.sin(ts) * (r - 0.001), axis[1] - np.cos(ts) * (r - 0.001), z + 0.005])
    hv, hf = G.closed_tube(path, radius, 5)
    p.add("collar", hv, hf, high_of(hv, hf), shader, G.transfer_weights(W_src[1], W_src[0], np.asarray(hv)), density=1.2)
    print("collar", len(ids), float(r.min()), float(r.max()), float(z.min() - p.neck[2]), float(z.max() - p.neck[2]))


def straw_hat(p):
    V0 = p.V[:p.base.NBODY]
    band = V0[(np.abs(V0[:, 2] - p.eye_z - 0.055) < 0.012) & (np.abs(V0[:, 0]) < 0.11)]
    cx, cy = 0.0, (band[:, 1].min() + band[:, 1].max()) / 2
    rx = np.abs(band[:, 0]).max() + 0.010
    ry = (band[:, 1].max() - band[:, 1].min()) / 2 + 0.010
    n = 30
    th = np.linspace(0, TAU, n, endpoint=False)
    # (scale of the head's outline, height over the eyes): crown, brim above, brim below, back to the head
    prof = [(0.12, 0.150), (0.40, 0.148), (0.66, 0.140), (0.84, 0.130), (0.95, 0.117), (1.01, 0.104), (1.035, 0.090), (1.05, 0.066), (1.42, 0.055),
            (1.90, 0.035), (1.92, 0.027), (1.45, 0.039), (1.00, 0.049)]
    rings = []
    for k, (s, h) in enumerate(prof):
        droop = 0.010 * max(s - 1.1, 0) * np.sin(th * 3 + 1.3) + 0.004 * max(s - 1.1, 0) * np.sin(th * 7)
        y = cy + np.sin(th - np.pi / 2) * ry * s
        x = cx + np.cos(th - np.pi / 2) * rx * s
        z = p.eye_z + h + droop - (y - cy) * 0.13
        rings.append(np.column_stack([x, y, z]))
    V, F = G.loft(rings, False)
    V = np.vstack([V, [cx, cy, p.eye_z + 0.153]])
    F += [[(i + 1) % n, i, len(V) - 1] for i in range(n)]
    f = F[n]                                              # the crown must face outwards
    if np.dot(np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]), V[f].mean(0) - v(cx, cy, p.eye_z + 0.05)) < 0:
        F = [q[::-1] for q in F]

    def plait(P, N, col):
        r = np.sqrt(((P[:, 0] - cx) / rx) ** 2 + ((P[:, 1] - cy) / ry) ** 2) * 0.09
        s = r - (P[:, 2] - p.eye_z) * 0.9
        row = (s / 0.0105) % 1.0
        ang = np.arctan2(P[:, 0], P[:, 1] - cy)
        weave = ((ang * 42 + np.floor(s / 0.0105) * 0.5) % 1.0)
        col = col * (0.82 + 0.3 * np.sin(np.pi * row) + 0.12 * np.sin(TAU * weave))[:, None]
        col[row < 0.13] *= 0.6
        col *= 1 - 0.4 * sstep(0.004, 0.0, np.abs(P[:, 2] - p.eye_z - 0.070 + (P[:, 1] - cy) * 0.13) - 0.007)[:, None] * (r < 0.1)[:, None]
        return col
    straw = p.cloth((0.66, 0.51, 0.25), "hessian_230", 0.07, 0.7, 1.0, 0.22, grime=0.0, seed=91, paint=plait, stain=0.35)
    p.add("hat", V, F, high_of(V, F), straw, p.rigid(len(V), "head"), density=1.15)


def hayfork(p, butt, direction):
    """A wooden three-tined fork that stands still on the ground while the man leans on it."""
    d = norm(direction)
    fwd = norm(v(0, -1, 0) - d * d[1] * -1)
    side = norm(np.cross(d, fwd))
    at = lambda s, a=0.0, b=0.0: butt + d * s + side * a + fwd * b
    wood = p.cloth((0.37, 0.27, 0.16), "oak_veneer_01", 0.5, 0.9, 0.9, 0.22, grime=0.5, seed=93, stain=0.4)
    meshes = [G.tube([at(s, 0.003 * np.sin(s * 5)) for s in (0.0, 0.35, 0.8, 1.15, 1.45, 1.60)],
                     [0.019, 0.0172, 0.017, 0.017, 0.018, 0.021], 8)]
    for sg in (-1, 0, 1):
        meshes.append(G.tube([at(1.56, sg * 0.008), at(1.66, sg * 0.062, 0.008), at(1.80, sg * 0.082, 0.04),
                              at(1.94, sg * 0.086, 0.095)], [0.013, 0.012, 0.009, 0.004], 6))
    p.gear("fork", meshes, wood, bone="Root", density=0.9)
    p.gear("binding", [G.tube([at(1.545), at(1.60)], [0.027, 0.029], 8)],
           p.cloth((0.18, 0.12, 0.08), "brown_leather", 0.08, 0.5, 0.8, 0.2, grime=0, seed=95), bone="Root")


def farmer(base):
    p = Person(base, "farmer", 1.70, gender=1.0, age=66, muscle=0.45, weight=0.44, size=2048,
               skin="old_caucasian_male",
               details=[("nose/nose-scale-horiz-incr", 0.3), ("nose/nose-hump-incr", 0.3), ("cheek/*-cheek-volume-decr", 0.45),
                        ("cheek/*-cheek-bones-incr", 0.4), ("chin/chin-prominent-incr", 0.25), ("ears/*-ear-scale-incr", 0.2),
                        ("mouth/mouth-scale-vert-decr", 0.2)])
    hair_dark, grey = (0.28, 0.25, 0.21), (0.72, 0.69, 0.63)
    frac = lambda P: 0.86
    scalp = lambda P: p.scalp_mask(P, front=0.075, temple=0.052, back=-0.05) * sstep(p.eye_z + 0.085, p.eye_z + 0.055, P[:, 2])
    skin = p.skin_shader(tone=(0.90, 0.78, 0.70), stubble=0.8, hair_col=(0.42, 0.38, 0.33), brow="eyebrow006",
                         brow_col=(0.55, 0.51, 0.45), grime=0.7, lines=0.9, scalp=scalp)
    ears = lambda P: P[:, 2] > p.eye_z + 0.088
    p.head_part(skin, 2500, drop=ears, low=0.05)
    head_high = next(x for x in p.parts if x.name == "head").high
    p.eye_parts((0.24, 0.24, 0.23))
    p.hands_part(skin, 1900, up=0.045)
    waist = p.J["pelvis"][2] + 0.07
    hem = 0.62
    ease = p.ease(0.018, 0.017, 0.011, 0.010)

    def patches(P, N, col):
        for cx, cz, w, h, tone in ((-0.10, 0.78, 0.05, 0.06, (0.80, 0.82, 0.90)), (0.215, 1.20, 0.05, 0.05, (1.18, 1.06, 0.95))):
            u, q = P[:, 0] - cx, P[:, 2] - cz
            box_ = np.maximum(np.abs(u) / w, np.abs(q) / h)
            col = np.where((box_ < 1)[:, None], col * np.array(tone), col)
            stitch = (np.abs(box_ - 1.0) < 0.07) & (np.sin((u + q) * 700) > -0.2)
            col[stitch] *= 0.55
        return col
    high, Vl, W = garment(p, "tunic", ((0.47, 0.34, 0.16), "rough_linen", 0.2), waist, hem, ease, flare=0.045,
                          sleeve=0.012, neck=(0.01, 0.3), tris=1900, contrast=0.65, bump=1.2,
                          paint=seams(p, hem, patches), seed=97, grime=0.65, stain=0.3)
    hose = p.cloth((0.27, 0.22, 0.17), "poly_wool_herringbone", 0.16, 0.45, 0.8, 0.22, grime=1.0, seed=99)
    p.hose(hem + 0.11, 0.24, hose, 420)
    p.boots(0.27, p.boot_shader((0.24, 0.17, 0.10), 0.27, 101), 560)
    belt(p, high, (Vl, W), waist, (0.20, 0.14, 0.09), pouch=True, buckle=True)
    collar(p, "tunic", p.cloth((0.40, 0.28, 0.13), "rough_linen", 0.12, 0.6, 1.0, 0.16, grime=0.3, seed=103), (W, Vl))
    straw_hat(p)
    p.hair_shell("beard", p.face_masks, 0.3, 0.0011, 0.0062, 520,
                 p.hair_shader(hair_dark, grey, frac, 8, mask=p.face_masks, under=(skin, head_high)), lumpy=0.0018,
                 droop=0.002, density=1.3)
    p.hair_shell("beardfuzz", p.face_masks, 0.3, 0.0024, 0.0072, 340,
                 p.hair_alpha_shader(p.face_masks, hair_dark, grey, frac, 9), mat=1, lumpy=0.002, droop=0.004, density=1.3)
    p.hair_shell("hair", scalp, 0.3, 0.001, 0.004, 380,
                 p.hair_shader(hair_dark, grey, frac, 10, mask=scalp, under=(skin, head_high)), lumpy=0.0014, density=1.0)
    p.hair_shell("hairfuzz", scalp, 0.2, 0.002, 0.005, 260,
                 p.hair_alpha_shader(scalp, hair_dark, grey, frac, 11), mat=1, lumpy=0.0016, density=1.0)
    butt, direction = v(-0.21, -0.50, 0.0), norm(v(-0.012, 0.12, 1.0))
    hayfork(p, butt, direction)
    p.grips["r"] = p.grips["l"] = 0.017
    p.clips = farmer_clips(butt, direction)
    return p


def farmer_clips(butt, d):
    on = lambda z: butt + d * (z / d[2])
    base = dict(hip=v(-0.02, -0.03, -0.03), pelvis=v(3, -5, 0), spine=v(11, -9, 0), head=v(-5, 10, 0),
                foot_l=v(0.055, -0.08, 0), foot_r=v(-0.075, 0.09, 0), footyaw_l=10.0, footyaw_r=-28.0,
                grip_r=(on(1.17), d, v(1, 0.25, 0)), grip_l=(on(1.065), d, v(-1, 0.25, 0)),
                elbow_r=v(-0.9, 0.35, -0.4), elbow_l=v(0.9, 0.35, -0.4), shrug_l=3.0, shrug_r=4.0)

    def idle(t):
        T = 9.0
        a = TAU * t / T
        sway, br = np.sin(a), np.sin(a * 3)
        P = dict(base)
        P["hip"] = base["hip"] + v(0.028 * sway, 0.008 * np.sin(2 * a), 0.004 * np.cos(2 * a) - 0.004)
        P["pelvis"] = base["pelvis"] + v(0, 1.5 * np.sin(a + 1), -2.0 * sway)
        P["spine"] = base["spine"] + v(1.1 * br, -2.0 * sway, 2.2 * sway)
        keys_t = [0, 1.4, 2.4, 3.9, 4.8, 5.8, 6.3, 6.8, 7.4, 9]
        yaw = np.mean([np.interp((t + o) % T, keys_t, [0, 0, 28, 28, -6, -6, -18, -18, 0, 0]) for o in np.linspace(-0.3, 0.3, 9)])
        nod = np.mean([np.interp((t + o) % T, keys_t, [0, 0, -3, -3, 2, 9, 9, 2, 0, 0]) for o in np.linspace(-0.25, 0.25, 7)])
        P["head"] = base["head"] + v(nod + 1.0 * br, yaw, -2.0 * sway)
        P["shrug_l"] = base["shrug_l"] + br
        P["shrug_r"] = base["shrug_r"] + br
        return P

    return {"idle": (9.0, idle)}


# ---------------------------------------------------------------- the maid
def kerchief_edges(p, theta, edge, linen, hair):
    """The kerchief's folded hem all round, over its cut edge, and a neat band of hair showing under it in front."""
    cloth_ = next(x for x in p.parts if x.name == "kerchief")
    p.parts = [x for x in p.parts if x.name != "kerchiefhem"]
    ctree = G.bvh(cloth_.V, cloth_.F)
    cy = p.head_j[1] - 0.005
    n = 56
    ts = np.linspace(-np.pi, np.pi, n, endpoint=False)
    ez = p.eye_z + np.interp(np.abs(ts), theta, edge)
    for _ in range(3):
        ez = (np.roll(ez, 1) + 2 * ez + np.roll(ez, -1)) / 4

    def radius(tree, t, z, fallback):
        d = v(np.sin(t), -np.cos(t), 0)
        hit = tree.ray_cast(Vector(v(0, cy, z) + d * 0.3), Vector(-d), 0.3)[0]
        return np.linalg.norm(np.array(hit)[:2] - (0, cy)) if hit is not None else fallback

    def ribbon(name, angles, rows, shader, density):
        """rows: (height over the edge, radius at each angle)"""
        V = np.array([[(np.sin(t) * r, cy - np.cos(t) * r, z + dz) for t, z, r in zip(ts[angles], ez[angles], rr)]
                      for dz, rr in rows])
        m = V.shape[1]
        closed = m == n
        F = [[i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j]
             for i in range(len(rows) - 1) for j in range(m if closed else m - 1)]
        V = V.reshape(-1, 3)
        f = F[2 * (m if closed else m - 1) + m // 2]      # a face that certainly looks outwards
        out = V[f].mean(0) - v(0, cy, V[f].mean(0)[2])
        if np.dot(np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]), out) < 0:
            F = [q[::-1] for q in F]
        p.add(name, V, F, high_of(V, F), shader, p.weights(V, F, 2), density=density)

    def smooth(a):
        for _ in range(3):
            a = (np.roll(a, 1) + 2 * a + np.roll(a, -1)) / 4
        return a

    def around(tree, dz, fallback=0.085):
        return np.array([radius(tree, t, z + dz, fallback) for t, z in zip(ts, ez)])
    head = around(p.tree, 0.0)
    over = smooth(np.maximum.reduce([around(ctree, dz, 0.0) for dz in (0.004, 0.010, 0.018)]))
    over = np.maximum(over, head + 0.005)
    every = np.arange(n)
    ribbon("kerchieffold", every, [(-0.0005, smooth(head) + 0.0022), (-0.004, over - 0.0005), (0.000, over + 0.0035),
                                   (0.009, over + 0.0032), (0.019, over + 0.0004)], linen, 1.3)
    front = np.where(np.abs(ts) < 1.42)[0]
    taper = sstep(1.42, 0.95, np.abs(ts))
    skull = lambda dz: smooth(around(p.tree, dz))
    wave = 0.0012 * np.sin(ts * 23)
    ribbon("hairband", front, [((-0.013), (skull(-0.011) + 0.0006)[front]),
                               ((-0.008), (skull(-0.007) + 0.0026 + wave * taper)[front]),
                               ((0.001), (skull(0.0) + 0.0032)[front]),
                               ((0.008), (skull(0.008) + 0.0012)[front])], hair, 1.4)


def braid(p, over, shader, W_like):
    """A thick plait lying down the back from under the kerchief."""
    z0, z1 = p.eye_z - 0.055, p.neck[2] - 0.27
    path, radii = [], []
    for i, z in enumerate(np.linspace(z0, z1, 26)):
        f = i / 25
        x = 0.012 * np.sin(f * 2.4)
        back = None
        for tree in (p.tree, over.tree):
            hit = tree.ray_cast(Vector((x, 0.6, z)), Vector((0, -1, 0)), 1.0)[0]
            if hit is not None:
                back = hit.y if back is None else max(back, hit.y)
        r = 0.031 * (1 - 0.55 * f)
        y = (back if back is not None else p.head_j[1] + 0.07) + r * 0.7
        path.append(v(x, y, z))
        radii.append(r * (0.82 + 0.3 * abs(np.sin(i * np.pi / 2.6))))
    for _ in range(2):                                  # it hangs smoothly
        for i in range(1, len(path) - 1):
            path[i][1] = max(path[i][1], (path[i - 1][1] + path[i + 1][1]) / 2)
    radii[-3], radii[-2], radii[-1] = 0.008, 0.015, 0.006
    V, F = G.tube(path, [(r * 1.15, r * 0.8) for r in radii], 8, ref=(1, 0, 0))
    V = np.asarray(V)
    p.add("braid", V, F, high_of(V, F), shader, G.transfer_weights(W_like[1], W_like[0], V), density=1.1)
    tie = G.closed_tube(np.array([path[-3] + v(np.cos(a) * 0.012, np.sin(a) * 0.009, 0) for a in np.linspace(0, TAU, 10, endpoint=False)]), 0.004, 4)
    cord = p.cloth((0.42, 0.14, 0.10), "rough_linen", 0.06, 0.6, 1.0, 0.1, grime=0, seed=107)
    p.add("tie", tie[0], tie[1], high_of(*tie), cord, G.transfer_weights(W_like[1], W_like[0], tie[0]), density=1.0)


def basket(p, pose):
    """A wicker basket hung on the left forearm: built where the arm holds it, then carried back to the rest pose."""
    rig = A.Rig(p.body)
    rig.grips = p.grips
    D, _, pos = rig.solve(pose)
    e, w = pos["lowerarm_l"], pos["hand_l"]
    m = e + (w - e) * 0.56
    along = norm(v(w[0] - e[0], w[1] - e[1], 0))
    across = np.cross(v(0, 0, 1), along)
    c = v(m[0], m[1], m[2] - 0.135)
    n = 18
    th = np.linspace(0, TAU, n, endpoint=False)
    ell = lambda s, z: np.array([c + along * np.cos(a) * 0.135 * s + across * np.sin(a) * 0.092 * s + v(0, 0, z) for a in th])
    outer = [ell(0.62, -0.125), ell(0.80, -0.112), ell(0.95, -0.05), ell(1.04, 0.0), ell(0.93, 0.002), ell(0.82, -0.05)]
    V, F = G.loft(outer, False)
    V = np.vstack([V, c + v(0, 0, -0.125), c + v(0, 0, -0.05)])
    F += [[(i + 1) % n, i, len(V) - 2] for i in range(n)]
    F += [[5 * n + i, 5 * n + (i + 1) % n, len(V) - 1] for i in range(n)]
    mid = c + v(0, 0, -0.06)
    f = F[2 * n + 2]
    if np.dot(np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]), V[f].mean(0) - mid) < 0:
        F = [q[::-1] for q in F]
    rim_ = G.closed_tube(ell(1.01, 0.004), 0.011, 6)
    top = m[2] + 0.052 - c[2]
    arc = [c + across * np.cos(a) * 0.092 + v(0, 0, np.sin(a) ** 0.6 * top if np.sin(a) > 1e-6 else 0.0) for a in np.linspace(0, np.pi, 13)]
    handle = G.tube(arc, [0.0085] * 13, 6, ref=tuple(along), caps=True)

    def rest(Q):
        return p.body.head["lowerarm_l"] + (np.asarray(Q) - e) @ D["lowerarm_l"]

    def weave(P, N, col, D=D, e=e):
        Q = (P - p.body.head["lowerarm_l"]) @ D["lowerarm_l"].T + e - c
        ang = np.arctan2(Q @ across / 0.092, Q @ along / 0.135)
        row = np.floor(Q[:, 2] / 0.011)
        warp = np.sin(ang * 26 + row * np.pi)
        col = col * (0.8 + 0.28 * warp + 0.22 * np.sin(np.pi * ((Q[:, 2] / 0.011) % 1.0)))[:, None]
        col[(Q[:, 2] / 0.011) % 1.0 < 0.14] *= 0.55
        return col
    wicker = p.cloth((0.42, 0.29, 0.15), "hessian_230", 0.09, 0.7, 1.0, 0.25, grime=0.0, seed=111, paint=weave, stain=0.35)
    for name, mesh in (("basket", (V, F)), ("basketrim", rim_), ("baskethandle", handle)):
        Q = rest(mesh[0])
        p.add(name, Q, mesh[1], high_of(Q, mesh[1]), wicker, p.rigid(len(Q), "lowerarm_l"), density=1.0)
    bread = p.cloth((0.52, 0.33, 0.15), "caban", 0.1, 0.5, 0.8, 0.3, grime=0, seed=113, stain=0.4)
    linen = p.cloth((0.66, 0.61, 0.50), "rough_linen", 0.08, 0.6, 1.2, 0.15, grime=0, seed=115)
    loaves = [box(c + along * s * 0.055 + across * t + v(0, 0, -0.018), along * 0.05, across * 0.044, v(0, 0, 0.032), 0.8, 10)
              for s, t in ((1, 0.012), (-0.9, -0.018))]
    cloth_ = box(c + along * -0.01 + across * 0.014 + v(0, 0, -0.022), norm(along + across * 0.4) * 0.078, norm(across - along * 0.4) * 0.05, v(0, 0, 0.022), 0.5, 10)
    for name, meshes, sh in (("loaves", loaves, bread), ("basketcloth", [cloth_], linen)):
        Q, FF = G.join(*meshes)
        Q = rest(Q)
        FF = [list(t) for t in G.tris_of(FF)]
        p.add(name, Q, FF, high_of(Q, FF), sh, p.rigid(len(Q), "lowerarm_l"), density=1.0)


def maid(base):
    p = Person(base, "maid", 1.65, gender=0.0, age=24, muscle=0.48, weight=0.47, size=2048,
               skin="young_caucasian_female",
               details=[("head/head-oval", 0.4), ("nose/nose-scale-horiz-decr", 0.15), ("cheek/*-cheek-volume-incr", 0.2),
                        ("chin/chin-width-decr", 0.2), ("mouth/mouth-scale-horiz-incr", 0.1),
                        ("eyebrows/eyebrows-trans-up", 0.45), ("forehead/forehead-scale-vert-incr", 0.1)])
    hair_dark, grey = (0.27, 0.15, 0.075), (0.45, 0.28, 0.13)
    frac = lambda P: 0.3
    theta = [0, 0.6, 1.0, 1.25, 1.45, 1.7, 2.2, np.pi]
    edge = [0.064, 0.056, 0.034, -0.006, -0.054, -0.062, -0.068, -0.072]
    cap_value = lambda P: p.cap_value(P, theta, edge)
    hairline = lambda P: p.scalp_mask(P, front=0.050, temple=0.026, back=-0.07) * sstep(0.013, 0.003, cap_value(P))
    skin = p.skin_shader(tone=(0.96, 0.88, 0.82), brow="eyebrow001", brow_col=(0.36, 0.24, 0.15), grime=0.25,
                         scalp=lambda P: p.scalp_mask(P, front=0.052, temple=0.028, back=-0.07))
    ears = lambda P: (np.abs(P[:, 0]) > 0.064) & (P[:, 2] > p.eye_z - 0.07) & (cap_value(P) > 0.001)
    p.head_part(skin, 2500, drop=lambda P: (cap_value(P) > 0.018) | ears(P), low=0.05)
    head_high = next(x for x in p.parts if x.name == "head").high
    p.eye_parts((0.23, 0.16, 0.08))
    p.hands_part(skin, 1900, up=0.045)
    waist = p.J["pelvis"][2] + 0.095
    hem = 0.085
    ease = p.ease(0.011, 0.010, 0.007, 0.008)
    woad = (0.22, 0.30, 0.40)
    high, Vl, W = garment(p, "dress", (woad, "rough_linen", 0.2), waist, hem, ease, flare=0.085, skirt_ease=0.02,
                          bust=True, gathers=False, sleeve=0.016, neck=(-0.004, 0.45), tris=2300, contrast=0.6, bump=1.1,
                          seed=117, skirt_amp=0.016, paint=seams(p, hem, fold_shade(p, hem, waist, 19)), grime=0.8,
                          steps=16, leg=0.72)
    linen = p.cloth((0.67, 0.61, 0.49), "rough_linen", 0.15, 0.55, 1.2, 0.12, grime=0.7, seed=119, stain=0.2)
    panel(p, "apron", high, [(waist + 0.008, 0.11), (waist - 0.10, 0.135), (0.62, 0.155), (0.36, 0.17)], linen, (W, Vl),
          nx=11, gap=0.022, fold=0.007, pleats=9, wrap=0.026, seed=5)
    p.band("girdle", high, waist + 0.01, 0.036, p.cloth((0.30, 0.17, 0.10), "brown_leather", 0.1, 0.4, 0.8, 0.2, grime=0.2, seed=121),
           (W, Vl), n=28, off=0.008)
    p.boots(0.20, p.boot_shader((0.21, 0.14, 0.09), 0.20, 123), 460)

    def kerchief_paint(P, N, col):
        e = cap_value(P)
        col = col * (1 - 0.28 * sstep(0.0028, 0.001, np.abs(e - 0.010)))[:, None]
        ang = np.arctan2(P[:, 0], P[:, 2] - p.eye_z + 0.06)
        creases = np.sin(ang * 22 + B.fbm(P, 20, 125) * 6)
        col *= 1 + 0.09 * creases[:, None] * sstep(0.0, -0.06, -(P[:, 1] - p.head_j[1]))[:, None]
        return col
    kerchief = p.cloth((0.70, 0.64, 0.51), "rough_linen", 0.1, 0.6, 1.1, 0.1, grime=0.0, seed=127, paint=kerchief_paint, stain=0.12)
    p.cap("kerchief", cap_value, kerchief, 620, off=0.0115, hem=0.005, seed=11, lumpy=0.004)
    back = p.head_j[1]
    knot_z = p.eye_z - 0.052
    hit = p.tree.ray_cast(Vector((0, 0.6, knot_z)), Vector((0, -1, 0)), 1.0)[0]
    ky = (hit.y if hit is not None else back + 0.08) + 0.018
    knot = [box(v(0, ky, knot_z), v(0.03, 0, 0), v(0, 0.018, 0), v(0, 0, 0.018), 0.7, 8)]
    for sg in (1, -1):
        knot.append(G.tube([v(sg * 0.015, ky, knot_z), v(sg * 0.038, ky + 0.012, knot_z - 0.045), v(sg * 0.046, ky + 0.004, knot_z - 0.095)],
                           [(0.012, 0.006), (0.019, 0.004), (0.006, 0.002)], 6, ref=(1, 0, 0)))
    Q, FF = G.join(*knot)
    p.add("knot", Q, FF, high_of(Q, FF), kerchief, p.rigid(len(Q), "head"), density=1.0)
    kerchief_edges(p, theta, edge, kerchief, p.hair_shader(hair_dark, grey, frac, 12))
    plait = p.cloth((0.27, 0.15, 0.075), "rough_linen", 0.3, 0.1, 0.2, 0.1, grime=0, seed=129,
                    paint=lambda P, N, col: p.hair_colour(P, hair_dark, grey, 0.3, 13)
                    * (0.55 + 0.6 * np.abs(np.sin((P[:, 2] + np.abs(P[:, 0]) * 0.9) * 130)))[:, None])
    braid(p, high, plait, (W, Vl))

    # where the arm holds the basket: the forearm level, held clear of the hip
    hipx = high.tree.ray_cast(Vector((1.0, -0.05, waist - 0.08)), Vector((-1, 0, 0)), 2.0)[0]
    hx = hipx.x if hipx is not None else 0.19
    carry = dict(hand_l=(v(hx + 0.10, -0.235, waist + 0.085), v(-0.62, -0.70, -0.35), v(-0.55, 0.25, -0.8)),
                 elbow_l=v(1.0, 0.55, -0.25))
    clips = maid_clips(p, carry)
    basket(p, clips["idle"][1](0.0))
    p.clips = clips
    return p


def maid_clips(p, carry):
    stance = dict(hip=v(0, 0, -0.012), pelvis=v(0, 0, 0), spine=v(1, 0, 0), head=v(1, 0, 0),
                  foot_l=v(0.0, -0.035, 0), foot_r=v(-0.01, 0.02, 0), footyaw_l=12.0, footyaw_r=-12.0,
                  hand_r=(v(-0.265, -0.015, 0.835), v(0.02, -0.10, -1), v(1, 0.08, 0)),
                  elbow_r=v(-0.45, 0.85, -0.2), shrug_l=0.0, shrug_r=0.0, **carry)

    def held(P, dp):
        w, f, n = carry["hand_l"]
        P["hand_l"] = (w + dp, f, n)

    def idle(t):
        T = 8.0
        a = TAU * t / T
        sway, br = np.sin(a), np.sin(a * 3)
        P = dict(stance)
        P["hip"] = v(-0.022 * sway, 0.003 * np.sin(2 * a), -0.018)
        P["pelvis"] = v(0, 2.0 * np.sin(a + 0.7), 2.4 * sway)
        P["spine"] = v(1 + 0.8 * br, -1.5 * np.sin(a + 0.7), -2.6 * sway)
        keys_t = [0, 1.3, 2.2, 3.3, 4.2, 5.4, 6.2, 8]
        yaw = np.mean([np.interp((t + o) % T, keys_t, [0, 0, -22, -22, 8, 16, 0, 0]) for o in np.linspace(-0.3, 0.3, 9)])
        tilt = np.mean([np.interp((t + o) % T, keys_t, [0, 0, 2, 5, -4, -2, 0, 0]) for o in np.linspace(-0.3, 0.3, 9)])
        P["head"] = v(1 + 1.2 * np.sin(2 * a + 1), yaw, tilt)
        held(P, v(-0.022 * sway, 0, 0.003 * br))
        w, f, n = stance["hand_r"]
        P["hand_r"] = (w + v(-0.022 * sway, 0.012 * np.sin(2 * a), 0.003 * br), f, n)
        P["shrug_l"] = P["shrug_r"] = 1.0 + br
        return P

    stride, cycle, duty = 0.648, 0.9, 0.6                # 1.2 m/s: the planted foot goes back at exactly that

    def foot(u):
        if u < duty:
            k = u / duty
            return -0.30 + stride * k, 0.0, 34 * sstep(0.62, 1.0, k)
        s = (u - duty) / (1 - duty)
        ease_ = s * s * (3 - 2 * s)
        return (-0.30 + stride) - stride * ease_, 0.075 * np.sin(np.pi * min(s * 1.15, 1.0)), 34 * max(1 - s * 2.2, 0)

    def walk(t):
        u = (t / cycle) % 1.0
        a = TAU * u
        P = dict(stance)
        for s, off in (("l", 0.0), ("r", 0.5)):
            y, z, heel = foot((u + off) % 1.0)
            P["foot_" + s] = v(-0.012 if s == "l" else 0.012, y, z)
            P["heel_" + s] = heel
            P["footyaw_" + s] = 5.0 if s == "l" else -5.0
        bob = -0.014 * np.cos(2 * a)
        P["hip"] = v(0.018 * np.sin(a + 0.35), 0.0, -0.07 + bob)
        P["pelvis"] = v(2, -5.0 * np.cos(a), 2.5 * np.sin(a + 0.35))
        P["spine"] = v(3 + 0.8 * np.cos(2 * a), 6.5 * np.cos(a), -2.6 * np.sin(a + 0.35))
        P["head"] = v(-2 - 0.8 * np.cos(2 * a), -2.0 * np.cos(a), 0)
        # the free arm swings against its leg
        swing = np.cos(a)
        P["hand_r"] = (v(-0.27, -0.03 + 0.16 * swing, 0.845 + 0.03 * swing * swing - 0.03 * swing + bob),
                       v(0.02, -0.14 + 0.28 * swing, -1), v(1, 0.08, 0))
        held(P, v(0.006 * np.sin(a), 0.006 * np.cos(2 * a), bob * 0.8))
        return P

    return {"idle": (8.0, idle), "walk": (cycle * 3, walk)}
