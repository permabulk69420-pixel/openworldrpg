"""The body the player looks down at: a plain wool tunic over linen, belt, hose and boots. There is no head on it, and the
hands are the ones from player/hands: the sleeves close round their wrists.

What can be put on and taken off is a mesh of its own, named after the thing (things/list.gd), all on the same bones:
`you` has what he starts with, `you_armour` the leather jerkin with the tunic beneath it and the cuffs of the gloves, and `you_head`
what only the picture of him in the book shows: his head, his bare and his gloved hands, his hair, and the hat."""
import numpy as np
from mathutils import Vector

import people_geo as G
import people_bake as B
import people_hair as H
from people_wear import Person, high_of, sstep
from people_cast import v, norm, garment, seams, belt, TAU
from people_bandit import jerkin
from people_folk import linen_neck, soften_corners, scalp_hair, scalp_cards, brow_cards
from people_guard import kettle_hat
from people_sit import cuffs
from people_tavern import weathered


def stump(p, name, sel, shader, ntri, density):
    """A capped piece of the bare body: what is seen down a collar or up a sleeve."""
    F = p.body_faces(sel)
    V, F = G.keep_faces(p.V, F, [True] * len(F))
    V, F = p._capped(V, F)
    Vl, Fl = G.decimate(V, F, ntri)
    W = p.cloth_weights(Vl, Fl)
    p.add(name, Vl, Fl, high_of(V, F), shader, W, density=density, uv_angle=75)


WOOL, HEM = (0.20, 0.245, 0.215), 0.70


def person(base, name, **more):
    p = Person(base, name, 1.76, gender=1.0, age=30, muscle=0.62, weight=0.47, size=2048, **more)
    p.lod1 = 0
    p.clips = {}
    return p


def named(p, slot, since):
    """What has been put on since then goes by this name."""
    for x in p.parts[since:]:
        x.slot = slot


def tunic(p, under=None):
    """With its linen and the belt. `under` is what goes on over it."""
    waist = p.J["pelvis"][2] + 0.075
    high, Vl, W = garment(p, "tunic", (WOOL, "poly_wool_herringbone", 0.15), waist, HEM, p.ease(0.020, 0.019, 0.013, 0.012), flare=0.028, sleeve=0.006,
                          neck=(0.004, 0.32), v_neck=0.05, tris=5200, contrast=0.55, bump=1.25, density=1.25 if under is None else 0.8, mott=0.12, skirt_amp=0.007, skirt_ease=0.012, gathers=False,
                          paint=seams(p, HEM), seed=131, grime=0.35, stain=0.2)
    linen_neck(p, high, (Vl, W))
    cuffs(p, high, (Vl, W), 0.004, p.cloth((0.60, 0.53, 0.40), "rough_linen", 0.12, 0.7, 1.1, 0.14, grime=0.0, seed=133), swell=0.006, length=0.030)
    if under is None:
        return high, (Vl, W), waist
    over, V, W = under(waist)
    # What the leather covers stays under it.
    x = next(q for q in p.parts if q.name == "tunic")
    N, tree = G.vnormals(x.V, G.tris_of(x.F)), G.bvh(np.asarray(V), G.tris_of(next(q for q in p.parts if q.name == "jerkin").F))
    for i in range(len(x.V)):
        at, _, _, d = tree.find_nearest(Vector(x.V[i]))
        if d < 0.030 and x.V[i][2] > HEM + 0.075:
            x.V[i] = x.V[i] - N[i] * max(0.0, 0.016 - (np.array(at) - x.V[i]) @ N[i])
    return over, (V, W), waist


def gauntlets(p, leather):
    """The cuffs of the gloves, over the ends of the sleeves and moving with them."""
    under = [x for x in p.parts if x.name == "tunic" or x.name.startswith("cuff")]
    sleeve = G.bvh(*G.join(*[(np.asarray(x.V), G.tris_of(x.F)) for x in under]))
    t = np.linspace(0, TAU, 24, endpoint=False)
    for s in "lr":
        w = p.J["hand_" + s]
        up = norm(p.J["lowerarm_" + s] - w)
        x = norm(np.cross(up, (0, 1, 0)))
        y = np.cross(up, x)
        out = np.outer(np.cos(t), x) + np.outer(np.sin(t), y)

        def ring(d, gap):
            c = w + up * d
            r = []
            for o in out:
                hit = sleeve.ray_cast(Vector(c + o * 0.12), Vector(-o), 0.12)[0]
                r.append(0.034 if hit is None else max(0.034, float((np.array(hit) - c) @ o)))
            r = np.array(r)
            for _ in range(3):                           # over the folds, not into them
                r = np.maximum(r, (np.roll(r, 1) + np.roll(r, -1)) / 2)
            return c + out * (r + gap)[:, None]
        rings = [ring(-0.030, 0.0035), ring(-0.012, 0.0065), ring(0.008, 0.0065), ring(0.035, 0.0065), ring(0.065, 0.007), ring(0.095, 0.0095), ring(0.115, 0.0115), ring(0.118, 0.0105), ring(0.115, 0.0075), ring(0.09, 0.0045)]
        V, F = G.loft(rings, False)
        if np.dot(np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]]), V[F[0]].mean(0) - (w - up * 0.022)) < 0:
            F = [f[::-1] for f in F]
        W = G.transfer_weights(np.vstack([x.V for x in under]), np.vstack([x.W for x in under]), V)
        p.add("gauntlet_" + s, V, F, high_of(np.asarray(V), F), leather, W, density=1.1)


def glove_leather(p):
    """Tan, like the gloves on your own hands (player/hand.gdshader), with a row of pale stitches near either end of the cuff."""
    w = {s: (p.J["hand_" + s], norm(p.J["lowerarm_" + s] - p.J["hand_" + s])) for s in "lr"}

    def paint(P, N, col):
        for at, up in w.values():
            t = (P - at) @ up
            near = np.linalg.norm(P - at - t[:, None] * up, axis=1) < 0.12
            x = norm(np.cross(up, (0, 1, 0)))
            a = np.arctan2((P - at) @ np.cross(up, x), (P - at) @ x)
            for d in (0.104, 0.108, 0.000):
                row = np.exp(-((t - d) / 0.0009) ** 2) * (np.sin(a * 78) > -0.25) * near
                col = col * (1 - row[:, None]) + v(0.74, 0.65, 0.50) * row[:, None]
            edge = np.exp(-((t - 0.1175) / 0.004) ** 2) * near
            col = col * (1 - 0.45 * edge[:, None])
        return col
    return p.cloth((0.341, 0.220, 0.133), "brown_leather", 0.16, 0.6, 1.1, 0.25, grime=0.45, seed=77, stain=0.25, paint=paint)


def with_the_wrists(p):
    """The end of the sleeve goes with the wrist, so that it stays there when the arm is longer than this one, and turns with it."""
    at = {b: i for i, b in enumerate(p.body.bones)}
    for x in p.parts:
        for s in "lr":
            e, w = p.J["lowerarm_" + s], p.J["hand_" + s]
            t = (x.V - e) @ (w - e) / ((w - e) @ (w - e))
            k = np.clip((t - 0.25) / 0.65, 0, 1)
            k = k * k * (3 - 2 * k) * (np.sign(x.V[:, 0]) == np.sign(w[0]))
            x.W[:, at["hand_" + s]] += x.W[:, at["lowerarm_" + s]] * k
            x.W[:, at["lowerarm_" + s]] *= 1 - k


def you(base):
    p = person(base, "you")
    V = p.V
    skin = p.cloth((0.52, 0.33, 0.24), "brown_leather", 0.3, 0.1, 0.1, 0.05, grime=0.0, stain=0.0, seed=3)
    neck = (p.body.bw("neck", "head", "spine_03", "clavicle") > 0.5) & (V[:, 2] < p.neck[2] + 0.050) & (V[:, 2] > p.neck[2] - 0.10)
    neck &= np.linalg.norm(V[:, :2] - p.neck[:2], axis=1) < 0.12
    neck[base.NBODY:] = False
    stump(p, "neck", neck, skin, 260, 0.7)
    for s in "lr":
        w, e = p.J["hand_" + s], p.J["lowerarm_" + s]
        ax = norm(w - e)
        a = (V - w) @ ax
        arm = (p.body.bw("hand_" + s, "lowerarm_" + s) > 0.5) & (a > -0.085) & (a < 0.004) & (np.sign(V[:, 0]) == np.sign(w[0]))
        arm[base.NBODY:] = False
        stump(p, "wrist_" + s, arm, skin, 120, 0.6)
    named(p, "skin", 0)

    n = len(p.parts)
    high, low, waist = tunic(p)
    named(p, "tunic", n)
    n = len(p.parts)
    p.hose(HEM + 0.16, 0.34, p.cloth((0.20, 0.17, 0.14), "poly_wool_herringbone", 0.16, 0.5, 0.8, 0.2, grime=0.8, seed=135), 700)
    named(p, "hose", n)
    n = len(p.parts)
    p.boots(0.38, p.boot_shader((0.22, 0.135, 0.075), 0.38, 137), 1300)
    named(p, "boots", n)
    n = len(p.parts)
    belt(p, high, low, waist, (0.20, 0.125, 0.075), pouch=True, buckle=True)
    named(p, "tunic", n)
    with_the_wrists(p)
    return p


def you_armour(base):
    p = person(base, "you_armour")
    high, low, waist = tunic(p, lambda waist: jerkin(p, waist, HEM + 0.06, HEM))
    belt(p, high, low, waist, (0.15, 0.09, 0.055), pouch=True, buckle=True)
    named(p, "jerkin", 0)
    with_the_wrists(p)
    n = len(p.parts)
    gauntlets(p, glove_leather(p))
    named(p, "gloves", n)
    return p


def you_head(base):
    p = person(base, "you_head", skin="young_caucasian_male",
               details=[("head/head-square", 0.25), ("nose/nose-hump-incr", 0.2), ("chin/chin-width-incr", 0.25), ("cheek/*-cheek-bones-incr", 0.2), ("eyebrows/eyebrows-trans-down", 0.1)])
    hair = (0.17, 0.112, 0.066)
    dim = tuple(c * 0.75 for c in hair)
    scalp = lambda P: p.scalp_mask(P, front=0.062, temple=0.048, back=-0.058)
    skin = weathered(p, p.skin_shader(tone=(0.94, 0.79, 0.70), stubble=1.1, hair_col=dim, brow="eyebrow001", brow_col=dim, grime=0.3, aged=("old_caucasian_male", 0.08), lines=0.2, scalp=scalp), 0.3)
    soften_corners(p)
    p.head_part(skin, 5200, low=0.05, drop=lambda P: (scalp(P) > 0.995) & (P[:, 2] > p.eye_z + 0.095))
    head = next(x for x in p.parts if x.name == "head").high
    p.eye_parts((0.19, 0.17, 0.11))
    named(p, "skin", 0)
    for slot, look in (("bare", skin), ("gloves", glove_leather(p))):
        n = len(p.parts)
        p.hands_part(look, 3600, up=0.085)
        named(p, slot, n)
    n = len(p.parts)
    kettle_hat(p)
    named(p, "helmet", n)
    # His hair, and what shows of it beneath a hat.
    cards = H.Cards(p)
    n = len(p.parts)
    brow_cards(p, cards, head, "eyebrow001", 0.0042, 0.0095, 0.0041)
    cards.part("cards")
    named(p, "skin", n)
    below = lambda P: scalp(P) * sstep(p.eye_z + 0.070, p.eye_z + 0.045, P[:, 2] - 0.025 * sstep(0.0, -0.05, P[:, 1] - p.head_j[1]))
    for slot, mask, many, size in (("hair", scalp, (900, 0.0055), (0.0085, 0.034, 0.013, 0.12)), ("hatted", below, (320, 0.0035), (0.013, 0.028, 0.013, 0.16))):
        n = len(p.parts)
        cards = H.Cards(p)
        scalp_cards(p, cards, scalp_hair(p, mask, hair, skin, head, *many), mask, *size)
        cards.part("cards")
        named(p, slot, n)
    p.hair_atlas = lambda path: H.atlas(path, (0.085, 0.055, 0.032), (0.33, 0.225, 0.14), (0.32, 0.225, 0.145), 0.06)
    p.shades = {"skin": ("skin",), "bare": (), "gloves": (), "helmet": ("skin",), "hair": ("skin",), "hatted": ("skin",)}  # what is never seen together leaves no shadow

    def stands(t):
        a = TAU * t / 6.0
        br = np.sin(a)
        return dict(hip=v(0.014, 0.004, -0.012), pelvis=v(0, 6.0, -1.6), spine=v(1 + 0.6 * br, -8.0, 1.8), head=v(-1.0 + 0.4 * br, 9.0, -0.5), foot_l=v(0.0, -0.045, 0), foot_r=v(0.0, 0.030, 0), footyaw_l=14.0, footyaw_r=-16.0,
                    hand_l=(v(0.265, -0.050, 0.835), v(0.03, -0.12, -1), v(-1, 0.10, 0)), hand_r=(v(-0.265, -0.040, 0.835), v(-0.03, -0.12, -1), v(1, 0.10, 0)),
                    elbow_l=v(0.5, 0.85, -0.2), elbow_r=v(-0.5, 0.85, -0.2), shrug_l=0.6 * br, shrug_r=0.6 * br)
    p.clips = {"stands": (6.0, stands)}
    return p
