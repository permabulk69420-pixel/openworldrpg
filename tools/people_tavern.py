"""Who is in the rough tavern: its landlord behind the bar, and three who sit there of an afternoon. The clothes, the hair and
the ways to move are those of the people of the first town; the faces and what they have on are their own."""
import numpy as np

import people_anim as A
import people_bake as B
import people_geo as G
import people_hair as H
from people_wear import Person, panel, roll, sstep
from people_cast import v, norm, garment, seams, coif_paint, chin_strap, TAU
from people_folk import mix, soften_corners, scalp_hair, beard_shell, scalp_cards, beard_cards, brow_cards, linen_neck, shirt_folds
from people_sit import Sit, upper, cuffs, legs, mug, felt_hat, hood_down, lap, sash, flatten_ears, carter_clips, TABLE


def weathered(p, skin, red=0.6):
    """Wind and drink in the cheeks and the nose, and no black round the eyes."""

    def paint(P, N, ao, uv):
        near = np.min([np.linalg.norm(P - c, axis=1) for c, r in p.eyes], axis=0)
        col, off = skin(P, N, np.where(near < 0.034, np.maximum(ao, 0.78), ao), uv)
        for sg in (1, -1):
            d = np.linalg.norm((P - v(sg * 0.044, p.eyes[0][0][1], p.eye_z - 0.032)) * [1, 0.6, 1.2], axis=1)
            mix(col, col * v(1.03, 0.88, 0.86), sstep(0.04, 0.004, d) * red)
        d = np.linalg.norm(P - v(0, p.mouth[1] - 0.008, p.eye_z - 0.034), axis=1)
        mix(col, col * v(1.02, 0.87, 0.87), sstep(0.024, 0.004, d) * red)
        return col, off
    return paint


def landlord(base):
    """Fifty, tall and heavy in the shoulders, going bald, with a grey moustache and beard cut short; his sleeves rolled up and
    a dark apron round his waist."""
    import people_bar

    p = Person(base, "landlord", 1.80, gender=1.0, age=49, muscle=0.80, weight=0.74, size=2048, skin="middleage_caucasian_male",
               details=[("head/head-rectangular", 0.45), ("nose/nose-hump-incr", 0.55), ("nose/nose-scale-vert-incr", 0.35), ("nose/nose-scale-horiz-incr", 0.35), ("chin/chin-height-incr", 0.25),
                        ("chin/chin-width-incr", 0.35), ("neck/neck-scale-horiz-incr", 0.75), ("neck/neck-scale-depth-incr", 0.6), ("cheek/*-cheek-bones-incr", 0.35), ("eyebrows/eyebrows-trans-down", 0.2),
                        ("forehead/forehead-scale-vert-incr", 0.25), ("mouth/mouth-scale-vert-decr", 0.25)])
    dark, grey = (0.150, 0.120, 0.098), (0.47, 0.44, 0.40)
    # What hair he has left is round the sides and behind.
    def scalp(P):
        back = sstep(-0.02, 0.07, P[:, 1] - p.head_j[1])
        top = 0.062 + 0.036 * back + (B.vnoise(P, 110, 503) - 0.5) * 0.020
        return p.scalp_mask(P, front=0.150, temple=0.128, back=-0.052) * sstep(top + 0.014, top - 0.010, P[:, 2] - p.eye_z)
    skin = p.skin_shader(tone=(0.95, 0.80, 0.72), stubble=1.2, hair_col=(0.20, 0.165, 0.14), brow="eyebrow008", brow_col=(0.12, 0.095, 0.075), grime=0.45, aged=("old_caucasian_male", 0.45), lines=0.75, scalp=scalp)
    face = weathered(p, skin, 0.5)

    def skin(P, N, ao, uv):
        # The picture of the skin has shorn hair on the crown. His is bare, and as light as his forehead.
        col, off = face(P, N, ao, uv)
        bare = sstep(0.072, 0.100, P[:, 2] - p.eye_z) * (1 - scalp(P))
        lum = col @ v(0.3, 0.55, 0.15)
        smooth = v(0.52, 0.315, 0.215) * (0.86 + 0.28 * (lum / max(lum.mean(), 1e-3) - 1).clip(-0.3, 0.3) + 0.16 * (B.fbm(P, 60, 505) - 0.5))[:, None]
        return mix(col, smooth, bare * 0.8), off
    soften_corners(p)
    p.head_part(skin, 3000, low=0.095)
    head = next(x for x in p.parts if x.name == "head").high
    p.eye_parts((0.24, 0.26, 0.22))
    sleeve = 0.205
    p.hands_part(skin, 2100, up=sleeve + 0.035)
    waist, hem, boots = p.J["pelvis"][2] + 0.075, 0.72, 0.34
    ease = p.ease(0.018, 0.017, 0.011, 0.011)
    rust = (0.300, 0.150, 0.085)

    def worn(P, N, col):
        return mix(col, col * v(1.25, 1.22, 1.15), sstep(0.5, 0.75, B.fbm(P, 11, 511)) * 0.35)
    high, Vl, W = garment(p, "tunic", (rust, "rough_linen", 0.18), waist, hem, ease, flare=0.045, sleeve=sleeve, neck=(0.008, 0.35), v_neck=0.080, tris=2600, contrast=0.75, bump=1.3,
                          after=shirt_folds(p, waist), paint=seams(p, hem, worn), seed=513, skirt_amp=0.015, grime=0.5)
    linen_neck(p, high, (W, Vl))
    cuff = p.cloth(tuple(c * 1.12 for c in rust), "rough_linen", 0.17, 0.75, 1.2, 0.18, grime=0.3, seed=515)
    for s in "lr":
        w, e = p.J["hand_" + s], p.J["lowerarm_" + s]
        ax = norm(w - e)
        roll(p, "roll_" + s, high, w - ax * (sleeve + 0.013), ax, cuff, (W, Vl), n=14, length=0.058, swell=0.014)
    p.hose(hem + 0.11, boots - 0.06, p.cloth((0.155, 0.150, 0.140), "poly_wool_herringbone", 0.16, 0.45, 0.8, 0.2, grime=0.8, seed=517), 380)
    p.boots(boots, p.boot_shader((0.15, 0.10, 0.066), boots, 519), 540)

    def splashed(P, N, col):
        x, z = P[:, 0], P[:, 2]
        n = B.fbm(P, 24, 521) - 0.5
        for cx, cz, r, k in ((0.05, 0.86, 0.10, 0.5), (-0.10, 0.76, 0.12, 0.4), (0.12, 0.66, 0.08, 0.35)):
            mix(col, col * v(0.55, 0.50, 0.46), sstep(r, r * 0.4, np.hypot(x - cx, (z - cz) * 0.7) + n * 0.16) * k)
        return mix(col, col * 1.35, sstep(0.55, 0.8, B.fbm(P, (14, 14, 5), 523)) * 0.35)
    linen = p.cloth((0.205, 0.215, 0.195), "rough_linen", 0.16, 0.6, 1.2, 0.16, grime=0.7, seed=525, paint=splashed, stain=0.25)
    panel(p, "apron", high, [(waist + 0.012, 0.175), (waist - 0.05, 0.205), (waist - 0.16, 0.235), (0.46, 0.245)], linen, (W, Vl), nx=15, gap=0.020, fold=0.010, pleats=8, wrap=0.035, density=1.1)
    p.band("tie", high, waist + 0.008, 0.034, p.cloth((0.17, 0.18, 0.165), "rough_linen", 0.12, 0.6, 1.0, 0.15, grime=0.5, seed=527), (W, Vl), n=32, off=0.011)

    sc = scalp_hair(p, scalp, dark, skin, head, 520, 0.004)
    bd = beard_shell(p, skin, head, dark, grey, lambda P: 0.55, 500, thick=0.008, droop=0.0012)
    cards = H.Cards(p)
    scalp_cards(p, cards, sc, scalp, 0.0100, 0.020, 0.0115, 0.12)
    beard_cards(p, cards, bd, 0.0074, 0.026, 0.014, 0.0110)
    brow_cards(p, cards, head, "eyebrow008", 0.0038, 0.0100, 0.0044)
    cards.part("cards")
    p.hair_atlas = lambda path: H.atlas(path, (0.105, 0.085, 0.070), (0.42, 0.38, 0.33), (0.62, 0.58, 0.53), 0.10)
    p.clips = people_bar.clips()
    return p


# Those who sit. `hair` None is under a hat or a cap altogether.
WHO = {
    # Thirty, thin and dark, with a black beard; he does the talking.
    "tanner": dict(tall=1.74, age=31, muscle=0.62, weight=0.42, face="young_caucasian_male", old=0.15, lines=0.35, tone=(0.90, 0.76, 0.66), seed=601,
                   details=[("head/head-oval", 0.5), ("nose/nose-scale-vert-incr", 0.4), ("nose/nose-scale-depth-incr", 0.4), ("cheek/*-cheek-volume-decr", 0.55), ("cheek/*-cheek-bones-incr", 0.4), ("chin/chin-height-incr", 0.3)],
                   eyes=(0.20, 0.13, 0.07), brow="eyebrow008", hair=(0.095, 0.062, 0.042), front=0.060, beard=0.034, coat=(0.175, 0.185, 0.105), hose=(0.20, 0.155, 0.11), atlas=((0.050, 0.032, 0.022), (0.24, 0.165, 0.11), (0.40, 0.32, 0.24)), does="talk,drink"),
    # Fifty-five and broad, clean shaven, in a felt hat; he listens and drinks.
    "drover": dict(tall=1.71, age=57, muscle=0.62, weight=0.93, face="middleage_caucasian_male", old=0.75, lines=0.95, tone=(0.96, 0.79, 0.72), seed=631,
                   details=[("head/head-round", 0.6), ("head/head-fat-incr", 0.45), ("cheek/*-cheek-volume-incr", 0.6), ("nose/nose-volume-incr", 0.7), ("nose/nose-scale-horiz-incr", 0.6), ("neck/neck-scale-horiz-incr", 0.7), ("mouth/mouth-scale-horiz-incr", 0.3)],
                   eyes=(0.22, 0.28, 0.32), brow="eyebrow001", hair=(0.42, 0.39, 0.35), front=0.070, hat=(0.155, 0.135, 0.120), hood=(0.265, 0.120, 0.085), coat=(0.150, 0.190, 0.225), hose=(0.15, 0.13, 0.115), atlas=((0.33, 0.30, 0.27), (0.66, 0.62, 0.57), (0.36, 0.32, 0.28)), does="drink"),
    # Forty, in a linen cap, and past talking: he has gone to sleep over his mug.
    "sleeper": dict(tall=1.77, age=43, muscle=0.55, weight=0.60, face="middleage_caucasian_male", old=0.40, lines=0.6, tone=(0.97, 0.80, 0.73), seed=661,
                    details=[("head/head-square", 0.5), ("nose/nose-hump-incr", 0.4), ("chin/chin-width-incr", 0.4), ("neck/neck-scale-horiz-incr", 0.5), ("eyebrows/eyebrows-trans-down", 0.2)],
                    eyes=(0.20, 0.17, 0.10), brow="eyebrow001", hair=(0.34, 0.22, 0.12), front=0.070, cap=(0.50, 0.44, 0.34), beard=0.020, coat=(0.245, 0.215, 0.165), hose=(0.13, 0.14, 0.15), atlas=((0.18, 0.11, 0.055), (0.56, 0.39, 0.22), (0.50, 0.40, 0.29)), does="sleep"),
}


def regular(base, name):
    o = WHO[name]
    n = o["seed"]
    p = Person(base, name, o["tall"], gender=1.0, age=o["age"], muscle=o["muscle"], weight=o["weight"], size=2048, skin=o["face"], details=o["details"])
    p.lod1 = 2300
    hair = o["hair"]
    scalp = lambda P: p.scalp_mask(P, front=o["front"], temple=0.048, back=-0.058)
    dim = tuple(c * 0.75 for c in hair)
    bare = "hat" not in o and "cap" not in o
    skin = p.skin_shader(tone=o["tone"], stubble=1.2 if "beard" in o else 0.9, hair_col=dim, brow=o["brow"], brow_col=dim, grime=0.65, aged=("old_caucasian_male", o["old"]), lines=o["lines"], **({} if "cap" in o else {"scalp": scalp}))
    skin = weathered(p, skin, 0.75 if name == "drover" else 0.5)
    soften_corners(p)
    if "cap" in o:
        flatten_ears(p)
        theta = [0, 0.6, 1.0, 1.25, 1.45, 1.7, 2.2, np.pi]
        edge = [0.066, 0.060, 0.038, -0.016, -0.060, -0.068, -0.074, -0.078]
        cap = lambda P: p.cap_value(P, theta, edge)
        drop = lambda P: cap(P) > 0.018
    elif "hat" in o:
        drop = lambda P: P[:, 2] > p.eye_z + 0.100
    else:
        drop = lambda P: (scalp(P) > 0.995) & (P[:, 2] > p.eye_z + 0.095)
    p.head_part(skin, 2600 if bare else 2400, low=0.085, drop=drop)
    head = next(x for x in p.parts if x.name == "head").high
    p.eye_parts(o["eyes"])
    p.hands_part(skin, 1600, up=0.085)
    c, u = mug(p)

    waist = p.J["pelvis"][2] + 0.085
    ease = p.ease(0.020, 0.017, 0.010, 0.012)
    coat = o["coat"]

    def dusty(P, N, col):
        return mix(col, col * 0.6 + v(0.17, 0.14, 0.10), sstep(0.45, 0.75, B.fbm(P, 10, n + 1)) * sstep(-0.2, 0.7, N[:, 2]) * 0.5)
    high, Vl, W, sh = upper(p, "tunic", (coat, "rough_linen", 0.19), waist - 0.07, ease, 0.055, 1650, neck=(0.012, 0.35), v_neck=0.06, seed=n + 2, contrast=0.7, bump=1.2, paint=seams(p, 0.5, dusty))
    cuffs(p, high, (Vl, W), 0.07, p.cloth(tuple(x * 1.15 for x in coat), "rough_linen", 0.17, 0.7, 1.1, 0.18, grime=0.3, seed=n + 3))
    below = p.cloth(coat, "rough_linen", 0.19, 0.7, 1.2, 0.18, grime=0.35, seed=n + 2, paint=dusty)
    legs(p, o["hose"], (0.16, 0.105, 0.07), seed=n + 4, tris=320, boot_tris=460)
    if "hat" in o:
        felt_hat(p, o["hat"])
    if "hood" in o:
        hood_down(p, high, (Vl, W), o["hood"])
    if "cap" in o:
        linen = p.cloth(o["cap"], "rough_linen", 0.11, 0.65, 1.2, 0.14, grime=0.0, seed=n + 5, stain=0.2, paint=coif_paint(p, cap))
        p.cap("coif", cap, linen, 420)
        chin_strap(p, linen, cap)

    sit = Sit(p, spine=22, feet=(0.16, -0.40))
    lh, lV, lW, wz = lap(sit, "lap", below, waist, end=0.82, ntri=850, seed=n + 6)
    sash(sit, "belt", lh, wz - 0.012, p.cloth((0.15, 0.095, 0.06), "brown_leather", 0.1, 0.55, 0.9, 0.2, grime=0.3, seed=n + 7))

    if "beard" in o:
        bd = beard_shell(p, skin, head, dim, (0.5, 0.45, 0.4), lambda P: 0.08, 520, thick=0.008, droop=0.0015)
    if "cap" not in o:
        under = lambda P: scalp(P) * sstep(p.eye_z + 0.070, p.eye_z + 0.045, P[:, 2] - 0.025 * sstep(0.0, -0.05, P[:, 1] - p.head_j[1]))
        mask = scalp if bare else under
        sc = scalp_hair(p, mask, hair, skin, head, 650 if bare else 320, 0.0055 if bare else 0.0035)
    cards = H.Cards(p)
    if "cap" not in o:
        scalp_cards(p, cards, sc, mask, 0.0100 if bare else 0.013, 0.034 if bare else 0.028, 0.013, 0.12 if bare else 0.16)
    if "beard" in o:
        beard_cards(p, cards, bd, 0.0076, o["beard"], 0.015, 0.0105)
    brow_cards(p, cards, head, o["brow"], 0.0042, 0.0095, 0.0041)
    cards.part("cards")
    p.hair_atlas = lambda path: H.atlas(path, *o["atlas"], 0.06)
    does = carter_clips(sit, c, u)
    if o["does"] == "sleep":
        does = {"sleep": asleep(sit, c, u)}
    else:
        does["listen"] = listens(sit, c, u, 1 if name == "tanner" else -1)
    p.clips = does
    return p


def listens(sit, c, u, side):
    """Both arms on the table and a hand on the mug: he looks at the other, then at his beer, then about the room."""
    from people_sit import mug_dirs

    r = sit.p.grips["r"]
    Er, El = v(-0.24, -0.305, TABLE + 0.047), v(0.24, -0.305, TABLE + 0.047)
    E = {"r": Er, "l": El}
    lean = sit.lean_for("r", Er)
    axis, pal = mug_dirs(0)
    down = sit.wrist_for("r", Er, TABLE + 0.056, -0.135, axis, pal, r)
    lw = sit.along("l", El, (0.085, -0.56, TABLE + 0.045))
    lw[2] = TABLE + 0.04
    base = dict(sit.base, spine=v(lean, 0, 0), head=v(7 - lean, 0, 0), **sit.arm("r", down, axis, pal, Er, grip=True), **dict(sit.arm("l", lw, v(-0.6, -0.8, -0.05), v(0, 0, -1), El), curl_l=0.7))
    s = side
    K = [(0.0, {}), (2.6, dict(head=v(6 - lean, 3 * s, 3 * s))), (3.0, dict(head=v(12 - lean, 3 * s, 3 * s))), (3.4, dict(head=v(6 - lean, 3 * s, 3 * s))), (5.2, dict(head=v(24 - lean, -5 * s, 0), spine=v(lean + 2, 0, 0))),
         (7.0, dict(head=v(25 - lean, -4 * s, -2), spine=v(lean + 2, 0, -1.5))), (8.2, dict(head=v(5 - lean, 34 * s, 0), spine=v(lean - 1, 5 * s, 0))), (10.2, dict(head=v(5 - lean, 30 * s, 2), spine=v(lean - 1, 5 * s, 0))), (11.4, {}), (13.0, {})]

    def listen(t):
        P = A.keys(base, K, t % 13.0)
        br = np.sin(TAU * t / 13.0 * 4)
        P["spine"] = P["spine"] + v(0.8 * br, 0, 0)
        P["shrug_l"] = P["shrug_r"] = 1.0 + br
        return sit.finish(P, E)
    return (13.0, listen)


def asleep(sit, c, u):
    """Sunk over the table with his chin on his chest and a hand still round the mug; now and then he shifts."""
    p = sit.p
    r = p.grips["r"]
    from people_sit import mug_dirs

    Er, El = v(-0.27, -0.315, TABLE + 0.047), v(0.27, -0.315, TABLE + 0.047)
    E = {"r": Er, "l": El}
    lean = sit.lean_for("r", Er) + 5
    axis, pal = mug_dirs(0)
    down = sit.wrist_for("r", Er, TABLE + 0.056, -0.150, axis, pal, r)
    lw = sit.along("l", El, (0.02, -0.50, TABLE + 0.045))
    lw[2] = TABLE + 0.04
    base = dict(sit.base, spine=v(lean, 0, 3), head=v(12, 6, 10), **sit.arm("r", down, axis, pal, Er, grip=True), **dict(sit.arm("l", lw, v(-0.85, -0.5, -0.05), v(0, 0, -1), El), curl_l=0.8))
    K = [(0.0, {}), (3.2, {}), (4.0, dict(spine=v(lean - 2, 0, 1), head=v(6, 2, 5))), (4.8, dict(spine=v(lean - 1, 0, 0), head=v(8, -4, 2))), (6.4, dict(head=v(13, 1, 7), spine=v(lean + 1, 0, 3))), (12.0, {})]

    def sleep(t):
        P = A.keys(base, K, t % 12.0)
        br = np.sin(TAU * t / 12.0 * 3)
        P["spine"] = P["spine"] + v(1.3 * br, 0, 0)
        P["head"] = P["head"] - v(0.8 * br, 0, 0)
        P["shrug_l"] = P["shrug_r"] = 1.5 + 2.2 * br
        P["blink"] = 1.0
        return sit.finish(P, E)
    return (12.0, sleep)


tanner = lambda base: regular(base, "tanner")
drover = lambda base: regular(base, "drover")
sleeper = lambda base: regular(base, "sleeper")
