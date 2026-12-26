"""Who is about in the walled town: its watch, the people behind the market stalls, and a few with somewhere to go. The clothes
are cut as in the first town; the faces, the colours and what each has on are their own."""
import numpy as np

import people_anim as A
import people_bake as B
import people_geo as G
import people_hair as H
from people_wear import Person, panel, sstep
from people_cast import v, norm, belt, braid, basket, chin_strap, coif_paint, collar, fold_shade, garment, innkeeper_clips, kerchief_edges, maid_clips, opening, seams, straw_hat, wimple, TAU
from people_folk import mix, soften_corners, scalp_hair, beard_shell, scalp_cards, beard_cards, brow_cards, shirt_folds
from people_sit import cuffs, felt_hat, flatten_ears, hood_down
from people_tavern import weathered
from people_guard import guard

# ---------------------------------------------------------------- the watch
# Dark blue wool, both halves alike: whose colours they wear is not settled yet.
WOAD = ((0.125, 0.155, 0.205), (0.125, 0.155, 0.205))
PLAIN = dict(size=1024, coats=(WOAD, (0.42, 0.42)))


def watch_a(base):
    return guard(base, "watch_a", 1.83, 46, 0.72, 0.74,
                 [("head/head-rectangular", 0.5), ("nose/nose-scale-vert-incr", 0.4), ("nose/nose-hump-incr", 0.5), ("chin/chin-height-incr", 0.3), ("neck/neck-scale-horiz-incr", 0.6), ("cheek/*-cheek-bones-incr", 0.3)],
                 dict(tone=(0.94, 0.79, 0.71), stubble=1.1, hair_col=(0.24, 0.21, 0.18), brow="eyebrow008", brow_col=(0.20, 0.17, 0.14), grime=0.6, lines=0.8, aged=("old_caucasian_male", 0.5)),
                 (0.24, 0.27, 0.27), (0.20, 0.10, 0.075), 701, ((0.16, 0.135, 0.115), (0.50, 0.46, 0.41), lambda P: 0.45), **PLAIN)


def watch_b(base):
    return guard(base, "watch_b", 1.76, 29, 0.78, 0.50,
                 [("head/head-square", 0.5), ("nose/nose-scale-horiz-incr", 0.3), ("chin/chin-width-incr", 0.5), ("chin/chin-bones-incr", 0.4), ("mouth/mouth-scale-horiz-incr", 0.3), ("eyebrows/eyebrows-trans-down", 0.25)],
                 dict(tone=(0.97, 0.83, 0.75), stubble=0.8, hair_col=(0.22, 0.14, 0.08), brow="eyebrow001", brow_col=(0.20, 0.125, 0.07), grime=0.5, lines=0.25),
                 (0.22, 0.17, 0.09), (0.165, 0.150, 0.130), 721, **PLAIN)


def watch_c(base):
    return guard(base, "watch_c", 1.79, 35, 0.66, 0.46,
                 [("head/head-oval", 0.5), ("cheek/*-cheek-volume-decr", 0.5), ("nose/nose-scale-depth-incr", 0.4), ("nose/nose-point-down", 0.25), ("chin/chin-prominent-incr", 0.3), ("neck/neck-scale-horiz-incr", 0.3)],
                 dict(tone=(0.92, 0.77, 0.68), stubble=1.0, hair_col=(0.30, 0.17, 0.09), brow="eyebrow008", brow_col=(0.26, 0.15, 0.08), grime=0.6, lines=0.5, aged=("old_caucasian_male", 0.25)),
                 (0.18, 0.23, 0.26), (0.19, 0.17, 0.11), 741, ((0.25, 0.135, 0.065), (0.50, 0.36, 0.23), lambda P: 0.1), **PLAIN)


def watch_d(base):
    return guard(base, "watch_d", 1.72, 41, 0.74, 0.82,
                 [("head/head-round", 0.5), ("head/head-fat-incr", 0.35), ("cheek/*-cheek-volume-incr", 0.4), ("nose/nose-volume-incr", 0.45), ("neck/neck-scale-horiz-incr", 0.6), ("mouth/mouth-scale-vert-decr", 0.2)],
                 dict(tone=(0.98, 0.80, 0.73), stubble=0.9, hair_col=(0.17, 0.125, 0.09), brow="eyebrow001", brow_col=(0.15, 0.11, 0.08), grime=0.5, lines=0.6, aged=("old_caucasian_male", 0.35)),
                 (0.23, 0.16, 0.08), (0.175, 0.115, 0.075), 761, **PLAIN)


# ---------------------------------------------------------------- how they stand and go
def leans(p):
    """Both hands on the edge of the table, watching the square: what a slow market day looks like from behind a stall."""
    top = 0.892
    rest = dict(hip=v(0, 0.035, -0.02), pelvis=v(4, 0, 0), spine=v(9, 0, 0), head=v(-9, 0, 0), foot_l=v(-0.045, -0.02, 0), foot_r=v(0.045, 0.06, 0), footyaw_l=14.0, footyaw_r=-16.0,
                hand_l=(v(0.285, -0.375, top + 0.030), v(0.10, -1, -0.12), v(0, 0, -1)), hand_r=(v(-0.285, -0.375, top + 0.030), v(-0.10, -1, -0.12), v(0, 0, -1)),
                elbow_l=v(0.75, 0.7, 0.1), elbow_r=v(-0.75, 0.7, 0.1), curl_l=0.35, curl_r=0.35, shrug_l=2.0, shrug_r=2.0)
    K = [(0.0, {}), (1.8, dict(head=v(-8, 24, 2), spine=v(9, 3, 0))), (4.0, dict(head=v(-8, 28, 2), spine=v(9, 3, 0))), (5.2, dict(head=v(14, 6, 0), spine=v(11, 0, 0))), (6.6, dict(head=v(15, -8, 0), spine=v(11, -2, 0))),
         (7.8, dict(head=v(-9, -26, -2), spine=v(9, -4, 0))), (10.0, dict(head=v(-8, -30, -2), spine=v(9, -4, 0))), (11.4, {}), (12.0, {})]

    def idle(t):
        P = A.keys(rest, K, t % 12.0)
        a = TAU * t / 12.0
        P["hip"] = rest["hip"] + v(0.018 * np.sin(a), 0, 0.003 * np.sin(4 * a))
        P["pelvis"] = v(4, 0, -1.6 * np.sin(a))
        P["spine"] = P["spine"] + v(0.7 * np.sin(4 * a), 0, 1.6 * np.sin(a))
        return P
    return {"idle": (12.0, idle)}


STICK = 0.0145


def staff(p):
    """A walking stick of ash with a knob to it, held under the top."""
    hand = A.Hand(p.J, "r")
    c, u = hand.grip(STICK)
    side = norm(np.cross(u, hand.n))
    at = lambda s: c + u * s + side * 0.004 * np.sin(s * 9)
    wood = p.cloth((0.30, 0.205, 0.12), "oak_veneer_01", 0.4, 0.9, 0.9, 0.2, grime=0.0, seed=783, stain=0.3)
    knob = G.tube([at(0.055), at(0.066), at(0.085), at(0.103), at(0.112)], [0.012, 0.021, 0.024, 0.017, 0.004], 9)
    p.gear("stick", [G.tube([at(s) for s in (-0.80, -0.55, -0.3, -0.05, 0.06)], [0.0095, 0.0115, 0.013, STICK, STICK], 8), knob], wood, bone="hand_r", density=1.1)
    p.grips["r"] = STICK
    return 0.80


def with_stick(p, long, speed):
    """An old man's walk: the stick goes down with the left foot and stays there until that foot leaves the ground."""
    leg = p.J["thigh_l"][2] - p.J["foot_l"][2]
    dur, stroll = A.walking("old", leg, speed, out=(0.075, 0.075), lean=9.0, swing=0.8, stride=0.62, tall=0.004)
    x = -0.30

    def held(tip, lean_):
        # The hand stays over the hip, and the stick slants from there to where its foot is.
        reach = np.sqrt(max(long**2 - (tip[1] - lean_) ** 2, 0.01))
        top = v(x, lean_, tip[2] + reach)
        return (top, norm(top - tip), v(0.9, 0.45, 0))

    def walk(t):
        P = stroll(t)
        P.pop("swing_r")
        f, down = P["step"]["l"][0], P["step"]["l"][3]
        tip = v(x - 0.02, f[1] * leg - 0.10, 0.012 + 0.06 * (1 - down))
        P["grip_r"] = held(tip, -0.17 + 0.32 * f[1] * leg)
        P["elbow_r"] = v(-0.6, 0.8, -0.2)
        P["head"] = P["head"] + v(-6, 0, 0)
        return P

    def idle(t):
        a = TAU * t / 9.0
        sway, br = np.sin(a), np.sin(3 * a)
        yaw = np.mean([np.interp((t + o) % 9.0, [0, 1.5, 2.6, 4.4, 5.6, 7.4, 9], [0, 0, 26, 26, -18, -18, 0]) for o in np.linspace(-0.4, 0.4, 9)])
        P = dict(hip=v(-0.012 + 0.012 * sway, 0.01, -0.03), pelvis=v(3, 0, -1.2 * sway), spine=v(12 + br, 0, 1.4 * sway), head=v(-10, yaw, 0), foot_l=v(-0.035, -0.02, 0), foot_r=v(0.035, 0.03, 0),
                 footyaw_l=14.0, footyaw_r=-16.0, hand_l=(v(0.26, -0.06, 0.80), v(-0.02, -0.16, -1), v(-1, 0.1, 0)), elbow_l=v(0.45, 0.85, -0.2), elbow_r=v(-0.6, 0.8, -0.2), shrug_l=1 + br, shrug_r=1 + br)
        P["grip_r"] = held(v(x - 0.02, -0.30, 0.012), -0.22 + 0.004 * sway)
        return P
    return {"idle": (9.0, idle), "walk": (dur, walk)}


# ---------------------------------------------------------------- the men
MEN = {
    # Sells cloth. Forty-five, neat, in a felt hat and a coat of better wool than anybody else's.
    "clothier": dict(tall=1.75, age=45, muscle=0.5, weight=0.62, size=2048, face="middleage_caucasian_male", old=0.4, lines=0.6, tone=(0.98, 0.83, 0.76), seed=801,
                     details=[("head/head-oval", 0.4), ("nose/nose-scale-vert-incr", 0.35), ("nose/nose-point-down", 0.25), ("cheek/*-cheek-volume-incr", 0.2), ("chin/chin-width-decr", 0.2), ("mouth/mouth-scale-vert-decr", 0.2)],
                     eyes=(0.21, 0.17, 0.09), brow="eyebrow001", hair=(0.20, 0.145, 0.10), front=0.068, hat=(0.080, 0.070, 0.065), beard=0.020, coat=(0.215, 0.085, 0.075), hose=(0.12, 0.115, 0.11), boots=(0.13, 0.085, 0.055), hem=0.50,
                     atlas=((0.115, 0.080, 0.055), (0.42, 0.33, 0.25), (0.42, 0.33, 0.24)), clean=True, does="leans"),
    # A farmer in for the day with bread, cheese and eggs. Fifty, sunburnt, in a straw hat.
    "grower": dict(tall=1.72, age=52, muscle=0.66, weight=0.58, size=2048, face="middleage_caucasian_male", old=0.65, lines=0.9, tone=(0.88, 0.72, 0.62), seed=821,
                   details=[("head/head-square", 0.4), ("nose/nose-scale-horiz-incr", 0.5), ("nose/nose-volume-incr", 0.3), ("cheek/*-cheek-bones-incr", 0.4), ("chin/chin-width-incr", 0.3), ("neck/neck-scale-horiz-incr", 0.4)],
                   eyes=(0.22, 0.27, 0.30), brow="eyebrow006", hair=(0.40, 0.34, 0.27), front=0.072, straw=True, coat=(0.200, 0.220, 0.130), hose=(0.23, 0.185, 0.135), boots=(0.19, 0.13, 0.085), hem=0.63,
                   atlas=((0.30, 0.25, 0.20), (0.62, 0.55, 0.46), (0.40, 0.33, 0.26)), does="leans"),
    # Minds the wagon. Twenty-six, fair and strong, bare headed, with his sleeves pushed up.
    "loader": dict(tall=1.82, age=26, muscle=0.84, weight=0.55, size=1024, face="young_caucasian_male", old=0.0, lines=0.15, tone=(0.96, 0.80, 0.71), seed=841,
                   details=[("head/head-square", 0.4), ("chin/chin-width-incr", 0.4), ("nose/nose-scale-horiz-incr", 0.2), ("neck/neck-scale-horiz-incr", 0.6), ("mouth/mouth-scale-horiz-incr", 0.3)],
                   eyes=(0.17, 0.24, 0.29), brow="eyebrow001", hair=(0.38, 0.255, 0.13), front=0.060, beard=0.014, coat=(0.36, 0.315, 0.235), hose=(0.145, 0.150, 0.155), boots=(0.15, 0.10, 0.065), hem=0.66,
                   atlas=((0.20, 0.13, 0.06), (0.60, 0.44, 0.25), (0.54, 0.40, 0.22)), does="walks", gait="man", speed=1.15),
    # On some errand. Thirty-four, dark, in a coif and a hood pushed back.
    "tenant": dict(tall=1.74, age=34, muscle=0.6, weight=0.45, size=1024, face="young_caucasian_male", old=0.25, lines=0.4, tone=(0.91, 0.76, 0.67), seed=861,
                   details=[("head/head-rectangular", 0.4), ("nose/nose-hump-incr", 0.4), ("cheek/*-cheek-volume-decr", 0.4), ("chin/chin-height-incr", 0.2), ("eyebrows/eyebrows-trans-down", 0.15)],
                   eyes=(0.19, 0.125, 0.07), brow="eyebrow008", hair=(0.11, 0.075, 0.05), front=0.066, cap=(0.52, 0.46, 0.36), beard=0.016, hood=(0.12, 0.155, 0.11), coat=(0.245, 0.170, 0.095), hose=(0.13, 0.125, 0.13), boots=(0.14, 0.095, 0.06), hem=0.58,
                   atlas=((0.060, 0.040, 0.027), (0.27, 0.19, 0.13), (0.30, 0.22, 0.15)), does="walks", gait="man", speed=1.15),
    # Seventy, with a stick and a white beard, and in no hurry.
    "elder": dict(tall=1.68, age=74, muscle=0.36, weight=0.44, size=1024, face="old_caucasian_male", old=0.9, lines=1.0, tone=(0.95, 0.82, 0.75), seed=881,
                  details=[("nose/nose-scale-vert-incr", 0.35), ("nose/nose-volume-incr", 0.4), ("cheek/*-cheek-volume-decr", 0.45), ("ears/*-ear-scale-incr", 0.25), ("cheek/*-cheek-bones-incr", 0.3)],
                  eyes=(0.24, 0.28, 0.30), brow="eyebrow006", hair=(0.62, 0.59, 0.54), front=0.070, hat=(0.150, 0.110, 0.075), beard=0.048, coat=(0.140, 0.135, 0.130), hose=(0.17, 0.14, 0.11), boots=(0.14, 0.095, 0.065), hem=0.45,
                  atlas=((0.50, 0.47, 0.43), (0.80, 0.77, 0.72), (0.58, 0.54, 0.48)), does="stick", speed=0.62),
}


def man(base, name):
    o = MEN[name]
    n = o["seed"]
    p = Person(base, name, o["tall"], gender=1.0, age=o["age"], muscle=o["muscle"], weight=o["weight"], size=o["size"], skin=o["face"], details=o["details"])
    p.lod1 = 2300
    hair = o["hair"]
    dim = tuple(c * 0.75 for c in hair)
    scalp = lambda P: p.scalp_mask(P, front=o["front"], temple=0.048, back=-0.058)
    covered = "hat" in o or "straw" in o
    skin = p.skin_shader(tone=o["tone"], stubble=1.2 if "beard" in o else 0.8, hair_col=dim, brow=o["brow"], brow_col=dim, grime=0.25 if o.get("clean") else 0.6, aged=("old_caucasian_male", o["old"]), lines=o["lines"], **({} if "cap" in o else {"scalp": scalp}))
    skin = weathered(p, skin, 0.35 if o.get("clean") else 0.6)
    soften_corners(p)
    if "cap" in o:
        flatten_ears(p)
        theta = [0, 0.6, 1.0, 1.25, 1.45, 1.7, 2.2, np.pi]
        edge = [0.066, 0.060, 0.038, -0.016, -0.060, -0.068, -0.074, -0.078]
        cap = lambda P: p.cap_value(P, theta, edge)
        drop = lambda P: cap(P) > 0.018
    elif covered:
        drop = lambda P: P[:, 2] > p.eye_z + 0.100
    else:
        drop = lambda P: (scalp(P) > 0.995) & (P[:, 2] > p.eye_z + 0.095)
    p.head_part(skin, 2600 if o["size"] > 1024 else 2300, low=0.05, drop=drop)
    head = next(x for x in p.parts if x.name == "head").high
    p.eye_parts(o["eyes"])
    p.hands_part(skin, 1700, up=0.085)

    waist = p.J["pelvis"][2] + 0.075
    hem, boots = o["hem"], 0.33
    coat = o["coat"]

    def dusty(P, N, col):
        return mix(col, col * 0.6 + v(0.17, 0.14, 0.10), (sstep(0.45, 0.75, B.fbm(P, 10, n + 1)) * 0.25 + sstep(hem + 0.22, hem, P[:, 2]) * 0.3) * (0.4 if o.get("clean") else 1.0))
    high, Vl, W = garment(p, "tunic", (coat, "rough_linen", 0.18), waist, hem, p.ease(0.019, 0.017, 0.011, 0.011), flare=0.050, sleeve=0.055, neck=(0.012, 0.35), v_neck=0.055, tris=2100, contrast=0.7, bump=1.2,
                          after=shirt_folds(p, waist), paint=seams(p, hem, dusty), seed=n + 2, skirt_amp=0.014, grime=0.3 if o.get("clean") else 0.6)
    cuffs(p, high, (Vl, W), 0.07, p.cloth(tuple(x * 1.15 for x in coat), "rough_linen", 0.17, 0.7, 1.1, 0.18, grime=0.3, seed=n + 3))
    p.hose(hem + 0.11, boots - 0.11, p.cloth(o["hose"], "poly_wool_herringbone", 0.16, 0.45, 0.8, 0.2, grime=0.8, seed=n + 4), 360)
    p.boots(boots, p.boot_shader(o["boots"], boots, n + 5), 520)
    belt(p, high, (Vl, W), waist, (0.15, 0.095, 0.06), pouch=name in ("clothier", "tenant"), buckle=True)
    if "hood" in o:
        hood_down(p, high, (Vl, W), o["hood"])
    else:
        collar(p, "tunic", p.cloth(tuple(c * 0.85 for c in coat), "rough_linen", 0.12, 0.6, 1.0, 0.16, grime=0.3, seed=n + 6), (W, Vl))
    if "hat" in o:
        felt_hat(p, o["hat"])
    if "straw" in o:
        straw_hat(p)
    if "cap" in o:
        linen = p.cloth(o["cap"], "rough_linen", 0.11, 0.65, 1.2, 0.14, grime=0.0, seed=n + 7, stain=0.2, paint=coif_paint(p, cap))
        p.cap("coif", cap, linen, 420)
        chin_strap(p, linen, cap)

    cards = H.Cards(p)
    if "cap" not in o:
        tuck = 0.050 if o["age"] > 60 else 0.070
        under = lambda P: scalp(P) * sstep(p.eye_z + tuck, p.eye_z + tuck - 0.025, P[:, 2] - 0.025 * sstep(0.0, -0.05, P[:, 1] - p.head_j[1]))
        mask = under if covered else scalp
        sc = scalp_hair(p, mask, hair, skin, head, 320 if covered else 650, 0.0035 if covered else 0.0055)
        scalp_cards(p, cards, sc, mask, 0.013 if covered else 0.0100, 0.028 if covered else 0.032, 0.013, 0.16 if covered else 0.12)
    if "beard" in o:
        white = o["age"] > 60
        bd = beard_shell(p, skin, head, dim, (0.70, 0.67, 0.61) if white else (0.5, 0.45, 0.4), lambda P: 0.7 if white else 0.08, 520, thick=0.008, droop=0.0015)
        beard_cards(p, cards, bd, 0.0076, o["beard"], min(o["beard"] * 0.75, 0.018), 0.0105)
    brow_cards(p, cards, head, o["brow"], 0.0042, 0.0095, 0.0041)
    cards.part("cards")
    p.hair_atlas = lambda path: H.atlas(path, *o["atlas"], 0.06)
    if o["does"] == "leans":
        p.clips = leans(p)
    elif o["does"] == "stick":
        p.clips = with_stick(p, staff(p), o["speed"])
    else:
        p.clips = maid_clips(p, gait=o["gait"], speed=o["speed"], out=0.075, feet=-0.035)
    return p


# ---------------------------------------------------------------- the women
WOMEN = {
    # Bread and apples. Forty, broad and brisk, in a wimple and a white apron.
    "breadwife": dict(tall=1.64, age=41, muscle=0.5, weight=0.78, size=2048, face="middleage_caucasian_female", old=0.45, lines=0.6, tone=(0.96, 0.84, 0.78), seed=901,
                      details=[("head/head-round", 0.45), ("head/head-fat-incr", 0.25), ("cheek/*-cheek-volume-incr", 0.45), ("nose/nose-point-up", 0.3), ("nose/nose-scale-horiz-incr", 0.2), ("chin/chin-width-incr", 0.2), ("mouth/mouth-scale-horiz-incr", 0.25)],
                      eyes=(0.20, 0.24, 0.20), brow="eyebrow001", brows=(0.28, 0.19, 0.12), dress=(0.215, 0.235, 0.165), head="wimple", linen=(0.76, 0.70, 0.58), apron=(0.72, 0.66, 0.55), does="hips"),
    # Going to market. Thirty, dark, with a basket on her arm.
    "goodwife": dict(tall=1.66, age=31, muscle=0.45, weight=0.50, size=1024, face="young_caucasian_female", old=0.15, lines=0.25, tone=(0.92, 0.80, 0.72), seed=921,
                     details=[("head/head-oval", 0.5), ("nose/nose-scale-vert-incr", 0.25), ("nose/nose-hump-incr", 0.2), ("cheek/*-cheek-bones-incr", 0.35), ("chin/chin-width-decr", 0.2), ("mouth/mouth-scale-horiz-incr", 0.15)],
                     eyes=(0.19, 0.12, 0.065), brow="eyebrow001", brows=(0.16, 0.10, 0.065), dress=(0.290, 0.130, 0.100), head="kerchief", linen=(0.60, 0.53, 0.40), hair=((0.12, 0.075, 0.045), (0.30, 0.20, 0.13)), apron=(0.50, 0.44, 0.33), does="basket", speed=1.0),
    # Fifty-five, thin and upright, in a dark dress. No apron; she is not working today.
    "matron": dict(tall=1.62, age=56, muscle=0.42, weight=0.46, size=1024, face="middleage_caucasian_female", old=0.75, lines=0.95, tone=(0.95, 0.84, 0.78), seed=941,
                   details=[("head/head-rectangular", 0.35), ("nose/nose-scale-vert-incr", 0.35), ("nose/nose-point-down", 0.3), ("cheek/*-cheek-volume-decr", 0.45), ("cheek/*-cheek-bones-incr", 0.4), ("mouth/mouth-scale-vert-decr", 0.3), ("chin/chin-prominent-incr", 0.2)],
                   eyes=(0.22, 0.26, 0.29), brow="eyebrow001", brows=(0.36, 0.32, 0.27), dress=(0.125, 0.135, 0.165), head="wimple", linen=(0.66, 0.62, 0.53), does="walks", speed=0.9),
}


def woman(base, name):
    o = WOMEN[name]
    n = o["seed"]
    p = Person(base, name, o["tall"], gender=0.0, age=o["age"], muscle=o["muscle"], weight=o["weight"], size=o["size"], skin=o["face"], details=o["details"])
    p.lod1 = 2300
    plain = p.skin_shader(tone=o["tone"], brow=o["brow"], brow_col=o["brows"], grime=0.25, aged=("old_caucasian_female", o["old"]), lines=o["lines"], **({"scalp": lambda P: p.scalp_mask(P, front=0.052, temple=0.028, back=-0.07)} if o["head"] == "kerchief" else {}))
    if o["head"] == "wimple":
        zc, wa, hb = opening(p)

        def skin(P, N, ao, uv):
            col, off = plain(P, N, ao, uv)
            r = np.sqrt((P[:, 0] / wa) ** 2 + ((P[:, 2] - zc) / hb) ** 2)
            col *= (1 - 0.42 * sstep(0.74, 1.02, r) * (P[:, 1] < p.head_j[1]))[:, None]
            for sg in (1, -1):
                d = np.linalg.norm((P - v(sg * 0.042, p.eyes[0][0][1], p.eye_z - 0.036)) * [1, 0.6, 1.2], axis=1)
                mix(col, col * v(1.02, 0.91, 0.90), sstep(0.038, 0.004, d) * 0.7)
            return col, off
        p.head_part(skin, 2500 if o["size"] > 1024 else 2200, low=0.05)
    else:
        skin = plain
        theta = [0, 0.6, 1.0, 1.25, 1.45, 1.7, 2.2, np.pi]
        edge = [0.064, 0.056, 0.034, -0.006, -0.054, -0.062, -0.068, -0.072]
        value = lambda P: p.cap_value(P, theta, edge)
        ears = lambda P: (np.abs(P[:, 0]) > 0.064) & (P[:, 2] > p.eye_z - 0.07) & (value(P) > 0.001)
        p.head_part(skin, 2300, drop=lambda P: (value(P) > 0.018) | ears(P), low=0.05)
    p.eye_parts(o["eyes"])
    p.hands_part(skin, 1750, up=0.06)

    waist, hem = p.J["pelvis"][2] + 0.09, 0.08
    high, Vl, W = garment(p, "kirtle", (o["dress"], "rough_linen", 0.2), waist, hem, p.ease(0.012, 0.011, 0.008, 0.008), flare=0.085, skirt_ease=0.02, bust=True, gathers=False, sleeve=0.02, neck=(0.006, 0.35), tris=2200, contrast=0.6, bump=1.1,
                          seed=n + 1, skirt_amp=0.017, paint=seams(p, hem, fold_shade(p, hem, waist, n % 97)), grime=0.7, steps=16, leg=0.72)
    if "apron" in o:
        linen = p.cloth(o["apron"], "rough_linen", 0.15, 0.55, 1.2, 0.12, grime=0.7, seed=n + 2, stain=0.18)
        wide = 0.11 + 0.035 * (o["weight"] > 0.6)
        panel(p, "apron", high, [(waist + 0.008, wide), (waist - 0.10, wide + 0.03), (0.62, wide + 0.05), (0.33, wide + 0.07)], linen, (W, Vl), nx=14, gap=0.022 if o["does"] == "hips" else 0.036, fold=0.007, pleats=9, wrap=0.028, seed=n % 7)
    p.band("girdle", high, waist + 0.01, 0.036, p.cloth((0.24, 0.14, 0.085), "brown_leather", 0.1, 0.4, 0.8, 0.2, grime=0.2, seed=n + 3), (W, Vl), n=28, off=0.008)
    p.boots(0.18, p.boot_shader((0.18, 0.12, 0.08), 0.18, n + 4), 440)
    if o["head"] == "wimple":
        wimple(p, high, (o["linen"], "rough_linen", 0.13), 950)
    else:
        dark, grey = o["hair"]
        scarf = p.cloth(o["linen"], "rough_linen", 0.1, 0.6, 1.1, 0.1, grime=0.0, seed=n + 5, stain=0.15, paint=lambda P, N, col: col * (1 - 0.28 * sstep(0.0028, 0.001, np.abs(value(P) - 0.010)))[:, None])
        p.cap("kerchief", value, scarf, 600, off=0.0115, hem=0.005, seed=n % 11, lumpy=0.004)
        kerchief_edges(p, theta, edge, scarf, p.hair_shader(dark, grey, lambda P: 0.2, 12))
        plait = p.cloth(dark, "rough_linen", 0.3, 0.1, 0.2, 0.1, grime=0, seed=n + 6, paint=lambda P, N, col: p.hair_colour(P, dark, grey, 0.2, 13) * (0.55 + 0.6 * np.abs(np.sin((P[:, 2] + np.abs(P[:, 0]) * 0.9) * 130)))[:, None])
        braid(p, high, plait, (W, Vl))

    if o["does"] == "hips":
        p.clips = innkeeper_clips(p, high, waist)
    elif o["does"] == "basket":
        from mathutils import Vector

        hit = high.tree.ray_cast(Vector((1.0, -0.05, waist - 0.08)), Vector((-1, 0, 0)), 2.0)[0]
        hx = hit.x if hit is not None else 0.19
        p.clips = maid_clips(p, dict(hand_l=(v(hx + 0.10, -0.235, waist + 0.085), v(-0.62, -0.70, -0.35), v(-0.55, 0.25, -0.8)), elbow_l=v(1.0, 0.55, -0.25)), speed=o["speed"])
        basket(p, p.clips["idle"][1](0.0))
    else:
        p.clips = maid_clips(p, speed=o["speed"])
    return p


for _n in MEN:
    globals()[_n] = lambda base, n=_n: man(base, n)
for _n in WOMEN:
    globals()[_n] = lambda base, n=_n: woman(base, n)
ORDER = ["watch_a", "watch_b", "watch_c", "watch_d", *MEN, *WOMEN]
