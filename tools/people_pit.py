"""Who is down in the cellar under the rough tavern: a man who fights there with his fists, bare to the waist, and the shapes of
those who stand round and shout (tools/crowd.py makes meshes of them)."""
import numpy as np
from mathutils import Vector

import people_anim as A
import people_bake as B
import people_geo as G
import people_hair as H
from people_bandit import boot_inside, falls, rope_belt
from people_cast import v, norm, garment, coif_paint, TAU
from people_folk import mix, soften_corners, scalp_hair, beard_shell, scalp_cards, beard_cards, brow_cards
from people_sit import felt_hat, hood_down, flatten_ears
from people_wear import Person, high_of, sstep, subdivide

LOW = 0.085  # where the head's piece ends, below the neck


def bare_part(p, shader, ntri, bottom):
    """All of him from the neck down to `bottom`, with his arms and hands."""
    V = p.V
    sel = np.zeros(len(V), bool)
    sel[:p.base.NBODY] = V[:p.base.NBODY, 2] > bottom
    head = np.zeros(len(V), bool)
    head[:p.base.NBODY] = (V[:p.base.NBODY, 2] > p.neck[2] - LOW + 0.022) & (np.abs(V[:p.base.NBODY, 0]) < 0.115)  # a little of both, so that no gap shows
    # Arms hang lower than that.
    sel |= p.body.bw("hand_", "lowerarm_", "index_", "middle_", "ring_", "pinky_", "thumb_") > 0.5
    sel[p.base.NBODY:] = False
    leg = p.body.bw("thigh", "calf", "foot") > 0.6
    sel &= ~leg
    F = [f for f in p.body_faces(sel) if not all(head[i] for i in f)]
    mask = np.array([all(sel[i] for i in t) for t in p.T])
    high = B.High(*G.compact(V, list(p.T[mask]))[:2], uv=p.TUV[mask])
    Vl, Fl = G.keep_faces(V, F, [True] * len(F))
    Vl, Fl = G.decimate(Vl, Fl, ntri)
    return p.add("bare", Vl, Fl, high, shader, p.weights(Vl, Fl, 0), density=1.0, uv_angle=70)


def outside(p, V, least):
    """Cloth lies on him, and nowhere in him."""
    V = V.copy()
    for i, q in enumerate(V):
        at, n, _, _ = p.tree.find_nearest(Vector(q))
        d = (Vector(q) - at).dot(n)
        if d < least:
            V[i] = q + np.array(n) * (least - d)
    return V


def breeches(p, top, bottom, shader, ntri):
    """Loose, with folds that hang from the crotch and gather over the boots."""
    V = p.V
    leg = p.body.bw("thigh", "calf", "pelvis", "spine_01", "spine_02")
    sel = (leg > 0.5) & (V[:, 2] < top) & (V[:, 2] > bottom - 0.03)
    sel[p.base.NBODY:] = False
    F = p.body_faces(sel)
    Vl, Fl = G.keep_faces(V, F, [True] * len(F))
    knee, crotch = p.J["calf_l"][2], p.J["thigh_l"][2] - 0.10
    N = G.vnormals(Vl, G.tris_of(Fl))
    z = Vl[:, 2]
    loose = 0.004 + 0.028 * sstep(top - 0.03, crotch + 0.06, z) + 0.016 * np.exp(-(((z - bottom - 0.12) / 0.07) ** 2)) - 0.006 * np.exp(-(((z - knee) / 0.08) ** 2))
    Vl = G.smooth(Vl + N * loose[:, None], Fl, 8, 0.55)
    # Smoothing pulls the edge down where he is hollow: up again, to under the rope.
    seen = {}
    for f in Fl:
        for a, b in zip(f, [*f[1:], f[0]]):
            seen[min(a, b), max(a, b)] = seen.get((min(a, b), max(a, b)), 0) + 1
    edge = sorted({i for e, n in seen.items() if n == 1 for i in e if Vl[i, 2] > crotch})
    Vl[edge, 2] = np.maximum(Vl[edge, 2], top - 0.010)
    Vl = outside(p, Vl, 0.012)
    Vh, Fh = subdivide(Vl, Fl, 2)
    Nh = G.vnormals(Vh, G.tris_of(Fh))
    x, y, z = np.abs(Vh[:, 0]), Vh[:, 1] - p.cy, Vh[:, 2]
    a = np.arctan2(y, x - p.J["thigh_l"][0])
    pull = np.sin((z - crotch + (x - 0.03) * 1.5) * 95 + G.fbm(Vh, 9, 2) * 5) * sstep(0.20, 0.02, np.abs(z - crotch)) * 0.0050
    hang = np.sin(a * 5 + z * 9 + G.fbm(Vh, 6, 3) * 5) * 0.0042 * sstep(crotch + 0.05, crotch - 0.10, z)
    bunch = np.sin((z + np.sin(a * 2) * 0.016) * 150 + G.fbm(Vh, 10, 4) * 5) * 0.0062 * np.exp(-(((z - bottom - 0.12) / 0.07) ** 2))
    back = np.sin(z * 170 + G.fbm(Vh, 12, 5) * 5) * 0.0045 * np.exp(-(((z - knee) / 0.07) ** 2)) * (0.4 + 0.6 * (y > 0))
    Vh = Vh + Nh * (pull + hang + bunch + back + G.fbm(Vh, 22, 6) * 0.0022)[:, None]
    Vh = outside(p, Vh, 0.007)
    Vd, Fd = G.decimate(Vh, Fh, ntri)
    return p.add("hose", Vd, Fd, high_of(Vh, Fh), shader, p.weights(Vd, Fd, 1), density=0.85)


def brawler(base):
    """Thirty-eight, big and slow, a nose that has been broken twice, cropped hair and a short beard."""
    p = Person(base, "brawler", 1.84, gender=1.0, age=38, muscle=0.92, weight=0.84, size=2048, skin="middleage_caucasian_male",
               details=[("head/head-square", 0.65), ("head/head-fat-incr", 0.25), ("nose/nose-hump-incr", 0.8), ("nose/nose-scale-horiz-incr", 0.8), ("nose/nose-volume-incr", 0.3), ("chin/chin-width-incr", 0.6), ("chin/chin-bones-incr", 0.4),
                        ("neck/neck-scale-horiz-incr", 1.0), ("neck/neck-scale-depth-incr", 0.8), ("eyebrows/eyebrows-trans-down", 0.35), ("mouth/mouth-scale-horiz-incr", 0.2), ("cheek/*-cheek-bones-incr", 0.4)])
    p.lod1 = 2600
    p.grips["r"] = p.grips["l"] = 0.0045  # nothing in it: a fist
    dark = (0.085, 0.060, 0.042)
    scalp = lambda P: p.scalp_mask(P, front=0.074, temple=0.062, back=-0.05)
    plain = p.skin_shader(tone=(0.94, 0.79, 0.71), stubble=1.3, hair_col=(0.11, 0.080, 0.058), brow="eyebrow008", brow_col=(0.075, 0.050, 0.034), grime=0.85, aged=("old_caucasian_male", 0.35), lines=0.6, scalp=scalp)
    chest = p.neck[2] - 0.20
    wrists = {s: (p.J["hand_" + s], norm(p.J["middle_01_" + s] - p.J["hand_" + s])) for s in "lr"}
    # Where he has been cut before: from, to.
    scars = [((0.06, chest + 0.03), (0.15, chest - 0.05)), ((-0.11, chest - 0.16), (-0.04, chest - 0.21)), ((-0.17, chest + 0.09), (-0.13, chest - 0.02))]

    def skin(P, N, ao, uv):
        near = np.min([np.linalg.norm(P - c, axis=1) for c, r in p.eyes], axis=0)
        col, off = plain(P, N, np.where(near < 0.034, np.maximum(ao, 0.78), ao), uv)
        x, z, front = P[:, 0], P[:, 2], P[:, 1] < p.cy
        # Red in the face.
        for sg in (1, -1):
            mix(col, col * v(1.04, 0.86, 0.84), sstep(0.045, 0.004, np.linalg.norm((P - v(sg * 0.044, p.eyes[0][0][1], p.eye_z - 0.034)) * [1, 0.6, 1.1], axis=1)) * 0.7)
        mix(col, col * v(1.03, 0.84, 0.84), sstep(0.026, 0.004, np.linalg.norm(P - v(0, p.mouth[1] - 0.008, p.eye_z - 0.034), axis=1)) * 0.7)
        # Hair on the chest, and down the middle.
        body = sstep(p.neck[2] - 0.02, p.neck[2] - 0.12, z)
        wide = np.interp(z, [chest - 0.42, chest - 0.18, chest - 0.02, chest + 0.10], [0.022, 0.030, 0.125, 0.075])
        hairy = front * body * sstep(wide, wide * 0.35, np.abs(x)) * sstep(chest + 0.13, chest + 0.06, z) * (np.abs(x) < 0.2)
        strands = 0.35 + 0.65 * sstep(0.42, 0.62, B.vnoise(P * [1.0, 1.0, 0.35], 520, 701))
        mix(col, v(0.075, 0.052, 0.038), hairy * strands * 0.55)
        # Old cuts, paler than the rest and with a dark edge.
        for (x0, z0), (x1, z1) in scars:
            t = np.clip(((x - x0) * (x1 - x0) + (z - z0) * (z1 - z0)) / ((x1 - x0) ** 2 + (z1 - z0) ** 2), 0, 1)
            d = np.hypot(x - x0 - t * (x1 - x0), z - z0 - t * (z1 - z0)) + (B.fbm(P, 90, 703) - 0.5) * 0.004
            mix(col, col * v(0.72, 0.52, 0.48), sstep(0.0055, 0.0025, d) * front * body * 0.8)
            mix(col, v(0.62, 0.42, 0.36), sstep(0.0028, 0.0010, d) * front * body * 0.8)
        # Bruises, some of last week and some of tonight.
        for cx, cz, r, c in ((-0.13, chest - 0.27, 0.065, (0.55, 0.42, 0.55)), (0.15, chest - 0.20, 0.05, (0.75, 0.62, 0.42)), (0.10, chest + 0.02, 0.04, (0.62, 0.45, 0.50))):
            d = np.hypot(x - cx, z - cz) + (B.fbm(P, 24, 705) - 0.5) * 0.05
            mix(col, col * v(*c), sstep(r, r * 0.3, d) * front * body * 0.75)
        # Dirt, and what runs down through it.
        dirt = sstep(0.48, 0.72, B.fbm(P, (13, 13, 6), 707)) * body
        mix(col, col * v(0.62, 0.54, 0.46), dirt * 0.55)
        # Strips of linen round both hands, from the wrists to the knuckles.
        for s in "lr":
            w, ax = wrists[s]
            t = (P - w) @ ax
            side = (x > 0) == (s == "l")
            on = side * sstep(-0.075, -0.071, t) * sstep(0.094, 0.090, t) * (np.linalg.norm(P - w - np.outer(t, ax), axis=1) < 0.062)
            k = (t + 0.004 * np.sin(np.arctan2(P[:, 1] - w[1], x - w[0]) * 2)) / 0.0165
            cloth = v(0.50, 0.405, 0.285) * (0.72 + 0.42 * B.fbm(P, 60, 709))[:, None] * (1 - 0.55 * ((k % 1) < 0.13))[:, None]
            old = sstep(0.46, 0.66, B.fbm(P, 30, 711)) * sstep(0.02, 0.075, t)
            cloth = cloth * (1 - old[:, None] * (1 - v(0.42, 0.13, 0.10)))
            mix(col, cloth, on)
        return col, off

    soften_corners(p)
    p.head_part(skin, 2900, low=LOW, drop=lambda P: (scalp(P) > 0.995) & (P[:, 2] > p.eye_z + 0.095))
    head = next(x for x in p.parts if x.name == "head").high
    p.eye_parts((0.19, 0.22, 0.21))
    waist, boots = p.J["pelvis"][2] + 0.060, 0.30
    bare_part(p, skin, 4700, waist - 0.05)

    wool = p.cloth((0.135, 0.115, 0.095), "poly_wool_herringbone", 0.16, 0.5, 0.9, 0.25, grime=1.0, seed=713)
    breeches(p, waist + 0.045, boots - 0.10, wool, 1550)
    hose = next(x for x in p.parts if x.name == "hose")
    p.boots(boots, p.boot_shader((0.13, 0.085, 0.056), boots, 715), 560)
    rope_belt(p, hose.high, (hose.V, hose.W), waist + 0.016)
    boot_inside(p)
    waistband(p, waist)

    sc = scalp_hair(p, scalp, dark, skin, head, 560, 0.0032)
    bd = beard_shell(p, skin, head, dark, (0.45, 0.42, 0.38), lambda P: 0.12, 500, thick=0.0075, droop=0.001)
    cards = H.Cards(p)
    scalp_cards(p, cards, sc, scalp, 0.0102, 0.013, 0.0105, 0.10)
    beard_cards(p, cards, bd, 0.0076, 0.022, 0.013, 0.0105)
    brow_cards(p, cards, head, "eyebrow008", 0.0038, 0.0098, 0.0044)
    cards.part("cards")
    p.hair_atlas = lambda path: H.atlas(path, (0.050, 0.035, 0.025), (0.25, 0.18, 0.125), (0.48, 0.42, 0.35), 0.05)
    p.clips = fists(p)
    return p


def waistband(p, waist):
    """He bends far down when he strikes: there his skin, the breeches and the rope go as one, or the one comes through the other."""
    b = p.body.bones.index
    for part in p.parts:
        if part.name not in ("bare", "hose", "rope"):
            continue
        x, z = part.V[:, 0], part.V[:, 2]
        arms = part.W[:, [i for i, n in enumerate(p.body.bones) if n.startswith(("hand", "lowerarm", "upperarm", "index", "middle", "ring", "pinky", "thumb"))]].sum(1)
        on = np.ones(len(z)) if part.name == "rope" else sstep(waist - 0.17, waist - 0.07, z) * sstep(waist + 0.15, waist + 0.06, z) * (np.abs(x) < 0.3) * (arms < 0.05)
        up = sstep(waist - 0.08, waist + 0.10, z) if part.name != "rope" else np.full(len(z), float(sstep(waist - 0.08, waist + 0.10, np.array([waist + 0.0]))[0]))
        W = np.zeros_like(part.W)
        W[:, b("spine_01")], W[:, b("pelvis")] = up, 1 - up
        part.W = (part.W * (1 - on[:, None]) + W * on[:, None]).astype(part.W.dtype)


def fists(p):
    """How he stands about, and how he stands when it begins. Where his fists are then is up to the game (people/boxer.gd)."""
    R = p.body.head
    l = np.linalg.norm(R["lowerarm_r"] - R["upperarm_r"]) + np.linalg.norm(R["hand_r"] - R["lowerarm_r"])
    shut = lambda sg, at, up, palm: (v(*at), norm(v(*up)), v(*palm))

    def hang(sg, dx=0.0, dy=0.0, dz=0.0):
        S = R["upperarm_l"]
        return (v(sg * (S[0] + 0.155 + dx), S[1] - 0.075 + dy, S[2] - l * 0.905 - 0.05 + dz), norm(v(sg * 0.10, -0.95, 0.22)), v(-sg, 0.0, 0.05))
    rest = dict(hip=v(0, 0, -0.012), pelvis=v(0, 0, 0), spine=v(2, 0, 0), head=v(0, 0, 0), foot_l=v(0.06, -0.05, 0), foot_r=v(-0.06, 0.035, 0), footyaw_l=17.0, footyaw_r=-21.0,
                grip_l=hang(1), grip_r=hang(-1), elbow_l=v(0.65, 0.75, -0.1), elbow_r=v(-0.65, 0.75, -0.1), shrug_l=0.0, shrug_r=0.0)

    def idle(t):
        # He shifts from one foot to the other, rolls his head and his shoulders.
        a = TAU * t / 8.0
        shift = np.tanh(2.0 * np.sin(a)) / np.tanh(2.0)
        br = np.sin(a * 3)
        roll = np.exp(-((t - 5.2) / 0.8) ** 2)
        P = dict(rest)
        P["hip"] = v(0.040 * shift, 0, -0.020 + 0.005 * np.cos(a * 2))
        P["pelvis"] = v(0, 2.0 * np.sin(a + 0.6), -3.2 * shift)
        P["spine"] = v(2 + 1.1 * br - 3 * roll, -2.0 * np.sin(a + 0.6), 3.6 * shift)
        P["head"] = v(2 + 9 * roll, 14 * np.sin(a) * (1 - roll), -1.2 * shift + 16 * roll * np.sin((t - 5.2) * 2.6))
        P["shrug_l"] = P["shrug_r"] = 1.0 + 2.0 * br + 9 * roll
        for s, sg in (("l", 1), ("r", -1)):
            P["grip_" + s] = hang(sg, 0.012 * shift * sg, 0.010 * np.sin(a * 2 + sg), 0.004 * br + 0.02 * roll)
        return P

    ready = dict(rest, hip=v(0, 0, -0.06), pelvis=v(2, -14, 0), spine=v(8, -8, 0), head=v(4, 18, 0), foot_l=v(0.05, -0.22, 0), foot_r=v(-0.08, 0.19, 0), footyaw_l=4.0, footyaw_r=-42.0,
                 grip_l=shut(1, (0.09, -0.40, R["neck_01"][2] - 0.02), (-0.35, -0.10, 0.93), (-0.9, 0.25, -0.2)), grip_r=shut(-1, (-0.12, -0.27, R["neck_01"][2] - 0.02), (0.35, -0.10, 0.93), (0.9, 0.25, -0.2)),
                 elbow_l=v(0.6, 0.1, -1), elbow_r=v(-0.6, 0.1, -1))

    def guard(t):
        P = dict(ready)
        P["hip"] = ready["hip"] + v(0, 0, 0.008 * np.sin(TAU * t / 2.0))
        return P
    stance = {k: x for k, x in ready.items()}
    down = falls(p, stance)
    return {"idle": (8.0, idle), "guard": (2.0, guard), **down}


# ------------------------------------------------------------------ those who watch

# Height, how broad, what is on the head, how the coat hangs, and how they stand: two poses that the shader goes between.
CROWD = [
    dict(tall=1.76, weight=0.55, muscle=0.6, top="hat", hem=0.60, pose="fist"), dict(tall=1.70, weight=0.85, muscle=0.6, top="coif", hem=0.55, pose="both"),
    dict(tall=1.82, weight=0.60, muscle=0.8, top="hair", hem=0.72, pose="lean"), dict(tall=1.72, weight=0.70, muscle=0.7, top="hood", hem=0.50, pose="folded"),
    dict(tall=1.79, weight=0.45, muscle=0.6, top="hair", hem=0.66, pose="point"), dict(tall=1.74, weight=0.75, muscle=0.7, top="hood", hem=0.62, pose="fist"),
]


def watcher(base, i):
    o = CROWD[i]
    p = Person(base, "watcher", o["tall"], gender=1.0, age=40, muscle=o["muscle"], weight=o["weight"], size=512, skin="middleage_caucasian_male")
    grey = p.skin_shader()
    p.head_part(grey, 420, low=0.085)
    p.hands_part(grey, 260, up=0.09)
    waist = p.J["pelvis"][2] + 0.085
    p.grips["l"] = p.grips["r"] = 0.012
    high, Vl, W = garment(p, "tunic", ((0.2, 0.2, 0.2), "rough_linen", 0.2), waist, o["hem"], p.ease(0.024, 0.022, 0.014, 0.012), flare=0.025, sleeve=0.05, tris=620, seed=801 + i, skirt_amp=0.02)
    p.hose(o["hem"] + 0.10, 0.26, p.cloth((0.1, 0.1, 0.1)), 130)
    p.boots(0.32, p.boot_shader((0.1, 0.1, 0.1), 0.32), 150)
    if o["top"] == "hat":
        felt_hat(p, (0.1, 0.1, 0.1))
    elif o["top"] == "coif":
        flatten_ears(p)
        theta, edge = [0, 0.6, 1.0, 1.25, 1.45, 1.7, 2.2, np.pi], [0.066, 0.060, 0.038, -0.016, -0.060, -0.068, -0.074, -0.078]
        p.cap("coif", lambda P: p.cap_value(P, theta, edge), p.cloth((0.4, 0.4, 0.4)), 200)
    elif o["top"] == "hood":
        hood_down(p, high, (Vl, W), (0.1, 0.1, 0.1))
        theta, edge = [0, 0.8, 1.3, 1.7, 2.4, np.pi], [0.075, 0.066, 0.030, -0.05, -0.08, -0.09]
        p.cap("cap", lambda P: p.cap_value(P, theta, edge), p.cloth((0.1, 0.1, 0.1)), 200, off=0.012)
    else:
        scalp = lambda P: p.scalp_mask(P, front=0.070, temple=0.05, back=-0.07)
        p.hair_shell("hair", scalp, 0.5, 0.010, 0.012, 220, p.hair_shader((0.1, 0.08, 0.06)), mat=0)
    return p, watching(p, o["pose"])


def watching(p, how):
    """Two poses close enough to each other to go between them in a straight line."""
    R = p.body.head
    neck = R["neck_01"][2]
    base = dict(hip=v(0, 0, -0.03), pelvis=v(2, 0, 0), spine=v(6, 0, 0), head=v(-4, 0, 0), foot_l=v(0.0, -0.10, 0), foot_r=v(0.0, 0.08, 0), footyaw_l=14.0, footyaw_r=-20.0,
                shrug_l=0.0, shrug_r=0.0, elbow_l=v(0.7, 0.6, -0.4), elbow_r=v(-0.7, 0.6, -0.4))
    low = lambda sg, y=-0.24, z=-0.36, x=0.20: (v(sg * x, y, neck + z), norm(v(-sg * 0.3, -0.5, 0.8)), v(-sg, 0.1, 0))
    high = lambda sg, x, y, z, tip=0.0: (v(sg * x, y, neck + z), norm(v(-sg * 0.15, tip, 1)), v(-sg * 0.4, -0.9, 0))
    if how == "fist":
        a = dict(base, grip_l=low(1), grip_r=high(-1, 0.27, -0.16, 0.50), spine=v(3, 8, 0), head=v(-8, -4, 0), shrug_r=10.0, elbow_r=v(-1, 0.1, 0.1))
        b = dict(base, grip_l=low(1, z=-0.40), grip_r=high(-1, 0.30, -0.24, 0.24), spine=v(9, 2, 0), head=v(-10, 0, 0), shrug_r=4.0, elbow_r=v(-1, 0.1, -0.4), hip=v(0, 0, -0.06))
    elif how == "both":
        a = dict(base, grip_l=high(1, 0.33, -0.10, 0.50), grip_r=high(-1, 0.33, -0.10, 0.52), spine=v(0, 0, 0), head=v(-10, 0, 0), shrug_l=10.0, shrug_r=10.0, elbow_l=v(1, 0.1, 0), elbow_r=v(-1, 0.1, 0))
        b = dict(base, grip_l=high(1, 0.36, -0.20, 0.30), grip_r=high(-1, 0.36, -0.20, 0.30), spine=v(8, 0, 0), head=v(-12, 0, 0), shrug_l=5.0, shrug_r=5.0, elbow_l=v(1, 0.1, -0.3), elbow_r=v(-1, 0.1, -0.3), hip=v(0, 0, -0.06))
    elif how == "lean":  # both hands to his mouth
        cup = lambda sg, y, z: (v(sg * 0.130, y, neck + z), norm(v(-sg * 0.22, -0.55, 0.80)), v(-sg * 0.85, 0.50, 0.15))
        a = dict(base, hip=v(0, 0.05, -0.05), pelvis=v(8, 0, 0), spine=v(20, 0, 0), head=v(-18, 0, 0), hand_l=cup(1, -0.33, -0.17), hand_r=cup(-1, -0.33, -0.17), open_l=1.0, open_r=1.0, elbow_l=v(1, 0, -0.6), elbow_r=v(-1, 0, -0.6))
        b = dict(a, spine=v(13, 6, 0), pelvis=v(5, 0, 0), head=v(-14, 6, 0), hand_l=cup(1, -0.25, -0.14), hand_r=cup(-1, -0.25, -0.14))
    elif how == "folded":
        arm = lambda sg, y, z: (v(-sg * 0.10, y, neck + z), norm(v(-sg * 0.3, 0.1, 1)), v(-sg * 0.2, 1, 0.1))
        a = dict(base, grip_l=arm(1, -0.27, -0.27), grip_r=arm(-1, -0.30, -0.31), elbow_l=v(1, 0, -0.5), elbow_r=v(-1, 0, -0.5), spine=v(2, 4, 0), head=v(0, -3, 0))
        b = dict(a, spine=v(5, -5, 2), head=v(8, 5, 0), hip=v(0.03, 0, -0.035))
    else:  # pointing and thrusting an arm at them
        a = dict(base, grip_l=low(1, z=-0.42), grip_r=(v(-0.16, -0.62, neck + 0.02), norm(v(0.2, 0, 1)), v(0.9, 0, 0)), spine=v(14, 16, 0), head=v(-8, -10, 0), shrug_r=5.0, elbow_r=v(-0.7, 0.3, -0.8))
        b = dict(base, grip_l=low(1, z=-0.38), grip_r=(v(-0.26, -0.42, neck + 0.06), norm(v(0.2, 0.1, 1)), v(0.9, 0, 0)), spine=v(6, 4, 0), head=v(-6, 0, 0), elbow_r=v(-0.8, 0.3, -0.8))
    rig = A.Rig(p.body)
    rig.grips = p.grips
    return [rig.solve(q) for q in (a, b)]
