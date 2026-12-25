"""Radek the butcher: fifty and heavy, sleeves rolled up, a long linen apron that has seen the work, a close cap, and a cleaver."""
import numpy as np
from mathutils import Vector

import people_anim as A
import people_bake as B
import people_geo as G
from people_wear import Person, high_of, box, panel, roll, sstep
from people_cast import v, norm, coif_paint, garment, seams
from people_folk import mix, ring_buckle

TAU = 2 * np.pi
# His block, as tools/goods.py has it on the stall, seen from where he stands: x to his left, y behind him, z up.
CHOP = v(-0.075, -0.57, 0.995)
TABLE = v(0.30, -0.375, 0.893)


def cleaver(p):
    hand = A.Hand(p.J, "r")
    r = 0.0155
    c, u = hand.grip(r)
    edge = norm(hand.f - u * np.dot(hand.f, u))
    side = np.cross(u, edge)
    at = lambda s, e=0.0, t=0.0: c + u * s + edge * e + side * t
    wood = p.cloth((0.26, 0.165, 0.09), "oak_veneer_01", 0.4, 0.8, 0.8, 0.2, grime=0, seed=401, stain=0.35)
    p.gear("haft", [G.tube([at(s) for s in (-0.070, -0.060, -0.02, 0.03, 0.062)], [(0.013, 0.010), (0.018, 0.0135), (0.0165, 0.0125), (0.0165, 0.0125), (0.0145, 0.011)], 9, ref=tuple(edge))], wood, bone="hand_r", density=1.2)
    # The outline of the blade from the haft on, spine first, and how thick it is at each corner.
    line = [(0.060, -0.010, 0.0035), (0.085, -0.026, 0.0035), (0.262, -0.034, 0.003), (0.275, -0.022, 0.0025), (0.272, 0.072, 0.0004), (0.180, 0.080, 0.0004), (0.088, 0.074, 0.0004), (0.075, 0.020, 0.003), (0.060, 0.010, 0.0035)]
    V = np.array([at(s, e, sg * t) for sg in (1, -1) for s, e, t in line])
    n = len(line)
    F = [list(range(n)), list(range(n, 2 * n))[::-1]] + [[i, i + n, (i + 1) % n + n, (i + 1) % n] for i in range(n)]
    if np.dot(np.cross(V[1] - V[0], V[2] - V[0]), side) < 0:
        F = [f[::-1] for f in F]

    def paint(P, N, col):
        e = (P - c) @ edge
        col = col * (0.75 + 0.55 * sstep(0.052, 0.062, e))[:, None]  # ground bright along the edge
        blood = sstep(0.50, 0.66, B.fbm(P, 28, 403)) * sstep(0.01, 0.06, e)
        return mix(col, v(0.16, 0.022, 0.016), blood * 0.75)
    steel = p.cloth((0.43, 0.425, 0.41), "rusty_metal_02", 0.12, 0.40, 0.4, 0.13, grime=0, seed=403, stain=0.12, paint=paint)
    p.gear("blade", [(V, F)], steel, bone="hand_r", density=1.5)
    p.grips["r"] = r
    p.tool = dict(c=c, u=u, n=hand.n, edge=at(0.18, 0.079))


def butcher(base):
    p = Person(base, "butcher", 1.75, gender=1.0, age=50, muscle=0.72, weight=0.97, size=2048, skin="middleage_caucasian_male",
               details=[("head/head-round", 0.5), ("head/head-fat-incr", 0.55), ("cheek/*-cheek-volume-incr", 0.6), ("nose/nose-scale-horiz-incr", 0.6), ("nose/nose-scale-vert-incr", 0.2),
                        ("chin/chin-width-incr", 0.4), ("neck/neck-scale-horiz-incr", 0.9), ("neck/neck-scale-depth-incr", 0.6), ("eyebrows/eyebrows-trans-down", 0.15), ("mouth/mouth-scale-horiz-incr", 0.2)])
    theta = [0, 0.6, 0.95, 1.25, 1.55, 1.85, 2.4, np.pi]
    edge = [0.066, 0.064, 0.058, 0.050, 0.047, 0.040, 0.012, 0.000]
    value = lambda P: p.cap_value(P, theta, edge)
    grey = (0.20, 0.165, 0.135)
    scalp = lambda P: p.scalp_mask(P, front=0.085, temple=0.060, back=-0.050)
    skin = p.skin_shader(tone=(0.98, 0.80, 0.74), stubble=1.25, hair_col=grey, brow="eyebrow008", brow_col=(0.15, 0.115, 0.085), grime=0.35, aged=("old_caucasian_male", 0.45), lines=0.6, scalp=scalp)

    def ruddy(P, N, ao, uv):
        col, off = skin(P, N, ao, uv)
        for c, r, k in (((0.047, p.eyes[0][0][1], p.eye_z - 0.040), 0.036, 1.0), ((-0.047, p.eyes[0][0][1], p.eye_z - 0.040), 0.036, 1.0), ((0, p.eyes[0][0][1] - 0.035, p.eye_z - 0.040), 0.022, 0.8)):
            col += (col * v(1.04, 0.86, 0.84) - col) * (k * sstep(r, r * 0.15, np.linalg.norm(P - v(*c), axis=1)))[:, None]
        # what is on his hands and arms does not wash off in a day
        low = P[:, 2] < p.neck[2] - 0.12
        return mix(col, v(0.20, 0.045, 0.032), low * sstep(0.52, 0.72, B.fbm(P, 26, 405)) * 0.5), off

    p.head_part(ruddy, 2900, low=0.06, drop=lambda P: value(P) > 0.018)
    p.eye_parts((0.22, 0.25, 0.24))
    sleeve = 0.205
    p.hands_part(ruddy, 2100, up=sleeve + 0.035)
    waist, hem, boot_top = p.J["pelvis"][2] + 0.085, 0.66, 0.34
    ease = p.ease(0.017, 0.016, 0.011, 0.010)
    dye = (0.165, 0.205, 0.225)
    high, Vl, W = garment(p, "tunic", (dye, "rough_linen", 0.17), waist, hem, ease, flare=0.05, sleeve=sleeve, neck=(0.010, 0.33), v_neck=0.055, tris=2500, contrast=0.75, bump=1.3, paint=seams(p, hem), seed=411, skirt_amp=0.014, grime=0.7)
    cuff = p.cloth((0.185, 0.225, 0.245), "rough_linen", 0.17, 0.75, 1.2, 0.18, grime=0.35, seed=413)
    for s in "lr":
        w, e = p.J["hand_" + s], p.J["lowerarm_" + s]
        ax = norm(w - e)
        roll(p, "roll_" + s, high, w - ax * (sleeve + 0.012), ax, cuff, (W, Vl), n=14, length=0.056, swell=0.013)
    p.hose(hem + 0.11, boot_top - 0.06, p.cloth((0.20, 0.165, 0.13), "poly_wool_herringbone", 0.16, 0.45, 0.8, 0.2, grime=1.0, seed=415), 380)
    p.boots(boot_top, p.boot_shader((0.16, 0.105, 0.07), boot_top, 417), 540)

    chest = p.neck[2] - 0.165

    def used(P, N, col):
        x, z = P[:, 0], P[:, 2]
        n = (B.fbm(P, 24, 421) - 0.5)
        # Old brown first, then today's red over it, most where he leans on the table and wipes his hands.
        old = np.zeros(len(P))
        for cx, cz, r in ((0.02, 0.88, 0.19), (-0.11, 0.74, 0.13), (0.12, 0.80, 0.12), (0.03, 1.14, 0.09)):
            old = np.maximum(old, sstep(r, r * 0.35, np.hypot(x - cx, (z - cz) * 0.8) + n * 0.17))
        mix(col, v(0.27, 0.155, 0.095), old * 0.62)
        new = np.zeros(len(P))
        for cx, cz, r in ((-0.09, 0.90, 0.075), (0.07, 0.93, 0.055), (0.13, 0.86, 0.05), (-0.02, 0.76, 0.05)):
            new = np.maximum(new, sstep(r, r * 0.4, np.hypot(x - cx, (z - cz) * 0.55) + n * 0.12))
        mix(col, v(0.205, 0.030, 0.022), new * 0.85)
        drops = sstep(0.80, 0.86, B.vnoise(P, 95, 423)) * sstep(0.45, 0.6, B.fbm(P, 9, 425))
        mix(col, v(0.19, 0.030, 0.022), drops * 0.8)
        return col * (1 - 0.25 * sstep(0.0025, 0.0008, np.abs(z - 0.445)))[:, None]
    linen = p.cloth((0.60, 0.54, 0.43), "rough_linen", 0.16, 0.6, 1.2, 0.14, grime=0.8, seed=419, paint=used, stain=0.2)
    front = panel(p, "apron", high, [(chest, 0.105), (chest - 0.15, 0.140), (waist + 0.02, 0.215), (waist - 0.12, 0.245), (0.42, 0.250)], linen, (W, Vl), nx=15, gap=0.022, fold=0.009, pleats=8, wrap=0.035, density=1.15)
    band = p.cloth((0.52, 0.46, 0.36), "rough_linen", 0.12, 0.6, 1.0, 0.15, grime=0.5, seed=427)
    p.band("tie", high, waist + 0.015, 0.030, band, (W, Vl), n=32, off=0.010)
    hit = lambda o, d, over: over.tree.ray_cast(Vector(o), Vector(d), 3.0)[0]
    loop = []
    for sg in (1, -1):  # up over the collarbones and behind the neck
        q = hit((sg * 0.088, -1, chest - 0.02), (0, 1, 0), front)
        path = [v(sg * 0.088, (q.y if q else -0.17) - 0.004, chest - 0.03)]
        for x, z in ((0.090, chest + 0.035), (0.088, chest + 0.08)):
            q = hit((sg * x, -1, z), (0, 1, 0), high)
            path.append(v(sg * x, q.y - 0.006, z))
        for x, y in ((0.086, -0.01), (0.078, 0.035), (0.045, 0.062), (0.0, 0.070)):
            q = hit((sg * x, p.neck[1] + y, 2.0), (0, 0, -1), high)
            path.append(v(sg * x, p.neck[1] + y, (min(q.z, p.neck[2] + 0.05) if q else p.neck[2]) + 0.006))
        loop.append(G.tube(path, [(0.0125, 0.0035)] * len(path), 6, ref=(1, 0, 0), power=0.5))
    p.gear("neckband", loop, band, W_src=(W, Vl))

    # A sheath with two knives and a steel, at the left hip.
    q = hit((1.0, -0.02, waist - 0.03), (-1, 0, 0), high)
    top = v((q.x if q else 0.2) + 0.020, -0.035, waist - 0.02)
    d = norm(v(0.10, 0.18, -0.97))
    sd = norm(np.cross(d, (1, 0, 0)))
    out = norm(np.cross(sd, d))
    at = lambda s, a=0.0, b=0.0: top + d * s + sd * a + out * b
    hide = p.cloth((0.13, 0.08, 0.05), "brown_leather", 0.1, 0.5, 0.7, 0.2, grime=0.5, seed=431)
    p.gear("sheath", [G.tube([at(s) for s in (0.0, 0.06, 0.15, 0.20)], [(0.036, 0.0125), (0.034, 0.012), (0.022, 0.009), (0.010, 0.006)], 8, ref=tuple(sd), power=0.7),
                      G.tube([at(-0.035, 0.024, -0.010), at(0.03, 0.024, 0.006)], [(0.010, 0.0035)] * 2, 6, ref=tuple(sd), power=0.5)], hide, W_src=(W, Vl), density=0.9)
    p.gear("handles", [G.tube([at(0.01, a, b), at(-0.045, a, b), at(-0.095, a * 1.15, b)], [0.0085, 0.0100, 0.0085], 8, ref=tuple(sd)) for a, b in ((0.017, 0.002), (-0.012, -0.002))],
           p.cloth((0.30, 0.20, 0.115), "oak_veneer_01", 0.3, 0.7, 0.7, 0.2, grime=0, seed=433, stain=0.3), W_src=(W, Vl))
    iron = p.cloth((0.24, 0.235, 0.225), "rusty_metal_02", 0.1, 0.5, 0.5, 0.2, grime=0, seed=435)
    p.gear("steel", [G.tube([at(-0.06, 0.052), at(0.0, 0.054), at(0.20, 0.060), at(0.255, 0.061)], [0.0095, 0.0058, 0.0052, 0.0018], 7)], iron, W_src=(W, Vl))

    cap = p.cloth((0.62, 0.55, 0.43), "rough_linen", 0.11, 0.65, 1.2, 0.14, grime=0.0, seed=437, stain=0.2, paint=coif_paint(p, value))
    p.cap("cap", value, cap, 480)
    cleaver(p)
    p.clips = clips(p)
    return p


def clips(p):
    T = p.tool
    I = A.frame(T["u"], T["n"])

    def edge_at(target, d, pal=(1, 0, 0)):
        """The grip that puts the cleaver's edge on a spot with the haft along d."""
        d = norm(d)
        D = A.frame(d, v(*pal)) @ I.T
        return (np.asarray(target, float) - D @ (T["edge"] - T["c"]), d, v(*pal))

    down = norm(v(0.10, -0.99, -0.06))
    meat = (CHOP + v(0.225, 0.055, 0.085), v(-0.62, -0.72, -0.30), v(-0.18, 0.10, -1))
    stand = dict(hip=v(0, -0.01, -0.03), pelvis=v(2, 4, 0), spine=v(13, 2, 0), head=v(15, -3, 0), foot_l=v(0.06, -0.09, 0), foot_r=v(-0.07, 0.07, 0), footyaw_l=12.0, footyaw_r=-24.0,
                 hand_l=meat, elbow_l=v(1, 0.5, -0.4), elbow_r=v(-0.9, 0.65, -0.3), shrug_l=0.0, shrug_r=0.0)
    ready = dict(stand, grip_r=edge_at(CHOP + v(-0.01, 0.02, 0.13), (0.06, -0.93, 0.32)))
    back = dict(stand, spine=v(8, -6, 0), pelvis=v(2, 0, 0), head=v(17, 2, 0), shrug_r=6.0, grip_r=edge_at(CHOP + v(-0.05, 0.13, 0.42), (0.0, -0.45, 0.89)), elbow_r=v(-1, 0.4, -0.3))
    cut = dict(stand, spine=v(17, 6, 0), head=v(12, -7, 0), hip=v(0, -0.01, -0.045), grip_r=edge_at(CHOP, down))
    drawn = dict(cut, grip_r=edge_at(CHOP + v(-0.004, 0.045, 0.004), down), spine=v(15, 4, 0))
    aside = dict(stand, spine=v(9, 6, 0), head=v(4, 16, 0), grip_r=edge_at(CHOP + v(-0.05, 0.02, 0.05), (0.10, -0.97, 0.12)))
    look = dict(aside, spine=v(6, -6, 0), head=v(-2, -24, 0))
    push = dict(stand, spine=v(15, 3, 0), hand_l=(meat[0] + v(-0.055, 0.0, 0.004), meat[1], meat[2]), grip_r=ready["grip_r"])
    K = [(0.0, ready)]

    def blow(t, big=True):
        b = back if big else dict(back, grip_r=edge_at(CHOP + v(-0.03, 0.08, 0.29), (0.03, -0.70, 0.71)), spine=v(11, -2, 0), shrug_r=3.0)
        K.extend([(t - 0.34, b), (t - 0.18, b), (t, cut), (t + 0.16, drawn), (t + 0.48, ready)])

    blow(0.9)
    K.extend([(1.75, push), (2.05, ready)])
    blow(2.75)
    blow(3.75, False)
    K.extend([(4.9, aside), (6.1, aside), (7.0, look), (8.3, look), (9.2, ready), (9.6, push), (9.9, ready)])
    blow(10.6)
    blow(11.6, False)
    end = 12.8

    def work(t):
        ks = K + [(end, K[0][1])]
        t = t % end
        i = 0
        while i < len(ks) - 2 and t >= ks[i + 1][0]:
            i += 1
        (t0, a), (t1, b) = ks[i], ks[i + 1]
        x = np.clip((t - t0) / (t1 - t0), 0, 1)
        x = x * x if b is cut else x * x * (3 - 2 * x)
        return {k: A._lerp(a[k], b[k], x) for k in a}

    # To talk he lays the cleaver flat to the block and leans the other hand on the table.
    lean = dict(stand, hip=v(0.01, 0.0, -0.022), pelvis=v(1, 0, 0), spine=v(6, 0, 0), head=v(0, 0, 0), grip_r=edge_at(CHOP + v(-0.06, 0.10, 0.004), (0.22, -0.97, -0.05)),
                hand_l=(TABLE + v(0.0, 0.055, 0.045), v(0.10, -0.90, -0.42), v(0.0, 0.42, -0.90)), elbow_l=v(0.9, 0.75, 0.0))

    def idle(t):
        a = TAU * t / 9.0
        sway, br = np.sin(a), np.sin(a * 2)
        P = dict(lean)
        P["hip"] = lean["hip"] + v(0.014 * sway, 0, -0.002 * br)
        P["pelvis"] = v(1, -1.0 * sway, 1.3 * sway)
        P["spine"] = v(6 + 0.8 * br, 1.2 * np.sin(a + 0.8), -1.6 * sway)
        P["head"] = v(-2 + 1.2 * np.sin(a * 3), 3 * np.sin(a + 2), sway)
        P["shrug_l"] = P["shrug_r"] = 1.0 + 1.2 * br
        return P

    return {"idle": (9.0, idle), "work": (end, work)}
