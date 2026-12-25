"""The body the player looks down at: a plain wool tunic over linen, belt, hose and boots. There is no head on it, and the
hands are the ones from player/hands: the sleeves close round their wrists."""
import numpy as np

import people_geo as G
import people_bake as B
from people_wear import Person, high_of
from people_cast import v, norm, garment, seams, belt, collar
from people_folk import linen_neck
from people_sit import cuffs


def stump(p, name, sel, shader, ntri, density):
    """A capped piece of the bare body: what is seen down a collar or up a sleeve."""
    F = p.body_faces(sel)
    V, F = G.keep_faces(p.V, F, [True] * len(F))
    V, F = p._capped(V, F)
    Vl, Fl = G.decimate(V, F, ntri)
    W = p.cloth_weights(Vl, Fl)
    p.add(name, Vl, Fl, high_of(V, F), shader, W, density=density, uv_angle=75)


def you(base):
    p = Person(base, "you", 1.76, gender=1.0, age=30, muscle=0.62, weight=0.47, size=2048)
    p.lod1 = 0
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

    waist = p.J["pelvis"][2] + 0.075
    hem = 0.70
    ease = p.ease(0.020, 0.019, 0.013, 0.012)
    wool = (0.20, 0.245, 0.215)
    high, Vl, W = garment(p, "tunic", (wool, "poly_wool_herringbone", 0.15), waist, hem, ease, flare=0.028, sleeve=0.006,
                          neck=(0.004, 0.32), v_neck=0.05, tris=5200, contrast=0.55, bump=1.25, density=1.25, mott=0.12, skirt_amp=0.007, skirt_ease=0.012, gathers=False,
                          paint=seams(p, hem), seed=131, grime=0.35, stain=0.2)
    linen_neck(p, high, (Vl, W))
    cuffs(p, high, (Vl, W), 0.004, p.cloth((0.60, 0.53, 0.40), "rough_linen", 0.12, 0.7, 1.1, 0.14, grime=0.0, seed=133), swell=0.006, length=0.030)
    hose = p.cloth((0.20, 0.17, 0.14), "poly_wool_herringbone", 0.16, 0.5, 0.8, 0.2, grime=0.8, seed=135)
    p.hose(hem + 0.16, 0.34, hose, 700)
    p.boots(0.38, p.boot_shader((0.22, 0.135, 0.075), 0.38, 137), 1300)
    belt(p, high, (Vl, W), waist, (0.20, 0.125, 0.075), pouch=True, buckle=True)
    # The end of the sleeve goes with the wrist, so that it stays there when the arm is longer than this one, and turns with it.
    at = {b: i for i, b in enumerate(p.body.bones)}
    for x in p.parts:
        for s in "lr":
            e, w = p.J["lowerarm_" + s], p.J["hand_" + s]
            t = (x.V - e) @ (w - e) / ((w - e) @ (w - e))
            k = np.clip((t - 0.25) / 0.65, 0, 1)
            k = k * k * (3 - 2 * k) * (np.sign(x.V[:, 0]) == np.sign(w[0]))
            x.W[:, at["hand_" + s]] += x.W[:, at["lowerarm_" + s]] * k
            x.W[:, at["lowerarm_" + s]] *= 1 - k
    p.clips = {}
    return p
