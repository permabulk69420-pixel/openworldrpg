"""The town's guards: a padded coat in the town's colours, half madder and half ochre, a hood down over the shoulders, a kettle hat,
a sword at the hip and a spear. Both wear the same, so that one knows them from afar. By night they carry a torch in the
left hand: the game puts it there, and the clips that end in _torch hold it."""
import numpy as np
from mathutils import Vector

import people_anim as A
import people_bake as B
import people_geo as G
from people_wear import Person, high_of, box, sstep
from people_cast import v, norm, belt, chin_strap, coif_paint, folds, hem_cut, neck_cut, quilting
from people_sit import head_oval, hood_down, outward

TAU = 2 * np.pi
MADDER, OCHRE = (0.34, 0.115, 0.080), (0.47, 0.35, 0.17)
SHAFT, TORCH = 0.0165, 0.0155  # how thick what they hold is


def halves(p, inner):
    """His left side is red and his right side yellow, sleeves and all, sewn together down the middle."""
    def paint(P, N, col):
        left = sstep(-0.0015, 0.0015, P[:, 0])[:, None]
        lum = col.mean(1, keepdims=True)
        col = lum * (np.array(MADDER) / np.mean(MADDER) * 0.62 * left + np.array(OCHRE) / np.mean(OCHRE) * 1.02 * (1 - left))
        # Where it is handled and rained on, the colour has gone.
        worn = sstep(0.55, 0.8, B.fbm(P, 7, 301)) * 0.22
        col += (col.mean(1, keepdims=True) * v(1.15, 1.0, 0.8) - col) * worn[:, None]
        return inner(P, N, col)
    return paint


def kettle_hat(p):
    """Iron, with a wide brim that slopes down all round, and a keel over the crown."""
    z0 = p.eye_z + 0.052
    cy, rx, ry = head_oval(p, p.eye_z + 0.070, 0.019)
    high = p.top - z0 + 0.026
    n = 40
    t = np.linspace(0, TAU, n, endpoint=False)

    def ring(k, z, keel=0.0, wide=0.0):
        V = np.column_stack([(rx * k + wide) * np.sin(t), cy - (ry * k + wide) * np.cos(t), np.full(n, z)])
        V[:, 2] += keel * np.exp(-((V[:, 0] / 0.016) ** 2))
        return V

    brim = [ring(1, z0 - 0.036, 0, 0.066), ring(1, z0 - 0.030, 0, 0.052), ring(1, z0 - 0.014, 0, 0.026), ring(1, z0 - 0.001, 0, 0.006)]
    crown = [ring(1.0, z0 + 0.012)] + [ring((1 - h**2.5) ** 0.4, z0 + high * h, 0.007 * h**3) for h in (0.34, 0.55, 0.70, 0.82, 0.91, 0.97, 0.996)]
    V, F = G.loft(brim + crown, False)
    F.append([len(V) - n + i for i in range(n)])
    mid = v(0, cy, z0 - 0.4)
    F = outward(V, F, mid)
    Vu, Fu = G.loft([r - v(0, 0, 0.0035) for r in brim], False)
    Fu = [f[::-1] for f in outward(Vu, Fu, mid)]
    edge = G.closed_tube(brim[0] - v(0, 0, 0.0015), 0.0032, 5)

    def paint(P, N, col):
        a = np.arctan2(P[:, 0], -(P[:, 1] - cy))
        # What a dull helmet shows of the sky and the ground, since nothing here is really mirrored.
        shine = 0.5 + 0.5 * np.cos(a * 2 - 0.9 + 1.2 * N[:, 2])
        col = col * (0.72 + 0.62 * shine**3 + 0.30 * sstep(0.2, 0.9, N[:, 2]))[:, None]
        rust = sstep(0.60, 0.80, B.fbm(P, 38, 311)) * 0.55 + 0.35 * sstep(0.010, 0.0, np.abs(P[:, 2] - z0 - 0.004))
        col += (np.array([0.20, 0.105, 0.055]) - col) * np.clip(rust, 0, 0.7)[:, None]
        rivet = sstep(0.0042, 0.0028, np.hypot(((a / TAU * 14) % 1 - 0.5) / 14 * TAU * rx, P[:, 2] - z0 - 0.017))
        return col * (1 + 0.8 * rivet)[:, None]
    iron = p.cloth((0.235, 0.235, 0.235), "rusty_metal_02", 0.12, 0.35, 0.35, 0.12, grime=0.0, seed=313, stain=0.1, paint=paint)
    for name, (vv, ff) in (("kettle", (V, F)), ("kettleunder", (Vu, Fu)), ("kettleedge", edge)):
        p.add(name, vv, ff, high_of(np.asarray(vv), ff), iron, p.rigid(len(vv), "head"), density=1.25)


def spear(p):
    """Ash, two and a half metres with its head on, held upright in the right hand."""
    hand = A.Hand(p.J, "r")
    c, u = hand.grip(SHAFT)
    flat = norm(hand.n - u * np.dot(hand.n, u))
    wide = norm(np.cross(flat, u))
    at = lambda s, a=0.0, b=0.0: c + u * s + wide * a + flat * b
    ash = p.cloth((0.40, 0.30, 0.18), "oak_veneer_01", 0.5, 0.9, 0.9, 0.2, grime=0.0, seed=321, stain=0.3,
                  paint=lambda P, N, col: col * (1 - 0.32 * np.exp(-(((P - c) @ u / 0.16) ** 2)))[:, None])
    p.gear("shaft", [G.tube([at(s, 0.002 * np.sin(s * 4)) for s in (-1.0, -0.5, -0.1, 0.3, 0.8, 1.17)], [SHAFT * 0.95, SHAFT, SHAFT, SHAFT, SHAFT * 0.95, SHAFT * 0.85], 9)], ash, bone="hand_r", density=0.8)
    leaf = []
    for s, w, t in ((1.27, 0.0085, 0.0085), (1.30, 0.020, 0.0080), (1.345, 0.0275, 0.0072), (1.42, 0.0215, 0.0062), (1.50, 0.010, 0.0045), (1.545, 0.0012, 0.0012)):
        leaf.append(np.array([at(s, w), at(s, w * 0.18, t), at(s, -w * 0.18, t), at(s, -w), at(s, -w * 0.18, -t), at(s, w * 0.18, -t)]))
    V, F = G.loft(leaf, True)
    if np.dot(np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]]), V[F[0]].mean(0) - V.mean(0)) < 0:
        F = [f[::-1] for f in F]
    steel = p.cloth((0.27, 0.27, 0.275), "rusty_metal_02", 0.1, 0.35, 0.3, 0.1, grime=0.0, seed=323, stain=0.1,
                    paint=lambda P, N, col: col * (0.75 + 0.75 * np.abs(N @ flat) ** 3 + 0.5 * sstep(0.010, 0.026, np.abs((P - c) @ wide)))[:, None])
    socket = G.tube([at(1.09), at(1.15), at(1.22), at(1.285)], [0.0185, 0.0180, 0.0135, 0.0095], 9)
    p.gear("spearhead", [(V, F), socket, G.tube([at(-1.035), at(-1.0), at(-0.93)], [0.006, 0.0175, 0.0185], 8)], steel, bone="hand_r", density=1.3)
    p.grips["r"] = SHAFT


def side_sword(p, high, waist):
    """In a scabbard on the left, hung from the belt."""
    hit = high.tree.ray_cast(Vector((1.0, -0.03, waist - 0.06)), Vector((-1, 0, 0)), 2.0)[0]
    top = v((hit.x if hit is not None else 0.19) + 0.022, -0.075, waist - 0.035)
    d = norm(v(0.085, 0.52, -0.85))
    side = norm(np.cross(d, (1, 0, 0)))
    out = norm(np.cross(side, d))
    at = lambda s, a=0.0, b=0.0: top + d * s + side * a + out * b
    hide = p.cloth((0.115, 0.070, 0.045), "brown_leather", 0.1, 0.5, 0.7, 0.2, grime=0.5, seed=331)
    iron = p.cloth((0.22, 0.215, 0.21), "rusty_metal_02", 0.1, 0.4, 0.4, 0.15, grime=0.0, seed=333)
    p.gear("scabbard", [G.tube([at(s) for s in (0.0, 0.25, 0.55, 0.74)], [(0.026, 0.0095), (0.025, 0.009), (0.022, 0.0085), (0.017, 0.007)], 8, ref=tuple(side), power=0.7),
                        G.tube([at(-0.030), at(-0.09), at(-0.145)], [0.0125, 0.0142, 0.0120], 8, ref=tuple(side))], hide, bone="pelvis", density=0.9)
    p.gear("hilt", [box(at(-0.018), side * 0.088, out * 0.0085, d * 0.0085, 0.5, 8), G.tube([at(-0.142), at(-0.155), at(-0.178), at(-0.190)], [0.010, 0.0225, 0.0225, 0.010], 9, ref=tuple(side)),
                    G.tube([at(0.70), at(0.775)], [(0.019, 0.009), (0.007, 0.006)], 8, ref=tuple(side), power=0.7), G.tube([at(0.0), at(0.045)], [(0.0275, 0.0112)] * 2, 8, ref=tuple(side), power=0.7)], iron, bone="pelvis", density=1.1)


def guard(base, name, height, age, muscle, weight, details, skin_kw, iris, hood, seed, beard=None):
    p = Person(base, name, height, gender=1.0, age=age, muscle=muscle, weight=weight, size=2048,
               skin="young_caucasian_male" if age < 30 else "middleage_caucasian_male", details=details)
    p.lod1 = 2600
    theta = [0, 0.6, 1.0, 1.25, 1.45, 1.7, 2.2, np.pi]
    edge = [0.060, 0.056, 0.036, -0.018, -0.062, -0.070, -0.076, -0.080]
    value = lambda P: p.cap_value(P, theta, edge)
    skin = p.skin_shader(scalp=lambda P: p.scalp_mask(P, front=0.073, temple=0.06), **skin_kw)
    ears = lambda P: (np.abs(P[:, 0]) > 0.066) & (P[:, 2] > p.eye_z - 0.075) & (P[:, 2] < p.eye_z + 0.035) & (value(P) > 0.001)
    p.head_part(skin, 2500, drop=lambda P: (value(P) > 0.018) | ears(P), low=0.05)
    head_high = next(x for x in p.parts if x.name == "head").high
    p.eye_parts(iris)
    p.hands_part(skin, 1800, up=0.045)

    waist = p.J["pelvis"][2] + 0.085
    hem, boot_top = 0.60, 0.38
    ease = p.ease(0.021, 0.018, 0.011, 0.010)
    V, F = p.shell(ease, [G.loft(p.skirt_rings(waist + 0.02, hem - 0.05, 0.022, 0.05), True)])
    V, F = neck_cut(p, V, F)
    V, F = p.cut_wrists(V, F, 0.018)
    V, F = hem_cut(V, F, hem)
    V, F = G.largest_shell(V, F)
    V = folds(p, V, F, waist, hem, seed, 0.010)
    lift, stitched = quilting(p, hem, width=0.050)
    coat = p.cloth((0.46, 0.46, 0.46), "rough_linen", 0.2, 0.6, 1.0, 0.14, height=lift, paint=halves(p, stitched), grime=0.8, seed=seed)
    high = high_of(V, F)
    Vl, Fl = G.decimate(V, F, 2100)
    Vl, Fl, _ = G.rim(Vl, Fl, 0.010)
    W = p.cloth_weights(Vl, Fl, waist - 0.07, hem)
    p.add("coat", Vl, Fl, high, coat, W, density=1.0, uv_angle=70)
    p.hose(hem + 0.11, boot_top - 0.06, p.cloth((0.17, 0.15, 0.135), "poly_wool_herringbone", 0.16, 0.45, 0.8, 0.2, grime=1.0, seed=seed + 1), 420)
    p.boots(boot_top, p.boot_shader((0.19, 0.12, 0.075), boot_top, seed + 2), 600)
    belt(p, high, (Vl, W), waist, (0.15, 0.095, 0.06), pouch=False)
    side_sword(p, high, waist)
    linen = p.cloth((0.58, 0.51, 0.39), "rough_linen", 0.11, 0.65, 1.2, 0.14, grime=0.0, seed=seed + 3, stain=0.15, paint=coif_paint(p, value))
    p.cap("coif", value, linen, 460)
    chin_strap(p, linen, value)
    hood_down(p, high, (Vl, W), hood)
    if beard:
        dark, grey, frac = beard
        p.hair_shell("beard", p.face_masks, 0.34, 0.0011, 0.0050, 540, p.hair_shader(dark, grey, frac, seed + 4, mask=p.face_masks, under=(skin, head_high)), lumpy=0.0012, density=1.35)
        p.hair_shell("beardfuzz", p.face_masks, 0.3, 0.0023, 0.0058, 400, p.hair_alpha_shader(p.face_masks, dark, grey, frac, seed + 5), mat=1, lumpy=0.0015, droop=0.0025, density=1.3)
    kettle_hat(p)
    spear(p)
    p.grips["l"] = TORCH
    p.clips = clips(p, seed)
    return p


def clips(p, seed):
    up = lambda tilt=0.0, lean=0.0: norm(v(lean, tilt, 1))
    rest = dict(hip=v(0, 0, -0.012), pelvis=v(0, 0, 0), spine=v(1, 0, 0), head=v(0, 0, 0),
                foot_l=v(0.03, -0.045, 0), foot_r=v(-0.03, 0.03, 0), footyaw_l=14.0, footyaw_r=-16.0,
                grip_r=(v(-0.315, -0.185, 1.045), up(-0.035, 0.03), v(1, 0.30, 0)),
                hand_l=(v(0.285, -0.02, 0.86), v(0.02, -0.10, -1), v(-1, 0.05, 0)),
                elbow_r=v(-0.55, 0.75, -0.35), elbow_l=v(0.45, 0.85, -0.2), shrug_l=0.0, shrug_r=0.0)
    light = lambda dx=0.0, dy=0.0, dz=0.0: (v(0.355 + dx, -0.315 + dy, 1.215 + dz), up(-0.20, 0.10), v(-1, 0.35, 0))

    def with_torch(P, *d):
        P = dict(P)
        P.pop("hand_l")
        P["grip_l"] = light(*d)
        P["elbow_l"] = v(0.6, 0.55, -0.75)
        return P

    def idle(t, torch=False):
        T = 10.0
        a = TAU * t / T
        sway, br = np.sin(a), np.sin(a * 3)
        P = dict(rest)
        P["hip"] = v(0.022 * sway, 0.003 * np.sin(a * 2), -0.015)
        P["pelvis"] = v(0, 1.4 * np.sin(a + 0.6), -1.9 * sway)
        P["spine"] = v(1 + 0.7 * br, -1.4 * np.sin(a + 0.6), 2.2 * sway)
        at = [0, 1.4, 2.6, 4.2, 5.4, 7.2, 8.4, 10]
        yaw = np.mean([np.interp((t + o) % T, at, [0, 0, 32, 32, -6, -30, -30, 0]) for o in np.linspace(-0.4, 0.4, 9)])
        P["head"] = v(1.2 * np.sin(a * 2 + 1), yaw, -0.8 * sway)
        w, f, n = rest["hand_l"]
        P["hand_l"] = (w + v(0.018 * sway, 0.005 * np.sin(a * 2), 0.003 * br), f, n)
        P["shrug_l"] = P["shrug_r"] = 1.0 + br
        return with_torch(P, 0.016 * sway, 0.004 * br, 0.005 * br) if torch else P

    stride, cycle, duty = 0.63, 1.0, 0.6  # 1.05 m/s: he is in no hurry

    def foot(u):
        if u < duty:
            k = u / duty
            return -0.30 + stride * k, 0.0, 34 * sstep(0.62, 1.0, k)
        s = (u - duty) / (1 - duty)
        ease_ = s * s * (3 - 2 * s)
        return (-0.30 + stride) - stride * ease_, 0.080 * np.sin(np.pi * min(s * 1.15, 1.0)), 34 * max(1 - s * 2.2, 0)

    def walk(t, torch=False):
        a = TAU * ((t / cycle) % 1.0)
        P = dict(rest)
        for s, off in (("l", 0.0), ("r", 0.5)):
            y, z, heel = foot((t / cycle + off) % 1.0)
            P["foot_" + s] = v(0.004 if s == "l" else -0.004, y, z)
            P["heel_" + s] = heel
            P["footyaw_" + s] = 7.0 if s == "l" else -7.0
        bob, swing = -0.024 * np.cos(2 * a), np.cos(a)
        P["hip"] = v(0.016 * np.sin(a + 0.35), 0.0, -0.046 + bob)
        P["pelvis"] = v(1.5, -4.5 * np.cos(a), 1.8 * np.sin(a + 0.35))
        P["spine"] = v(2 + 0.8 * np.cos(2 * a), 5.0 * np.cos(a), -2.0 * np.sin(a + 0.35))
        P["head"] = v(-1.5 - 0.8 * np.cos(2 * a), -0.8 * np.cos(a), 0)
        P["grip_r"] = (v(-0.285 + 0.004 * np.sin(a), -0.175 + 0.022 * swing, 1.135 + bob * 0.7), up(0.085 + 0.012 * swing, 0.02), v(1, 0.25, 0))
        P["hand_l"] = (v(0.290, -0.03 - 0.15 * swing, 0.862 + 0.03 * swing * swing + 0.03 * swing + bob), v(-0.02, -0.14 - 0.28 * swing, -1), v(-1, 0.08, 0))
        return with_torch(P, 0.004 * np.sin(a), -0.012 * swing, bob * 0.6) if torch else P

    return {"idle": (10.0, idle), "walk": (cycle * 3, walk), "idle_torch": (10.0, lambda t: idle(t, True)), "walk_torch": (cycle * 3, lambda t: walk(t, True))}


def guard_a(base):
    return guard(base, "guard_a", 1.80, 37, 0.80, 0.60,
                 [("head/head-square", 0.45), ("nose/nose-scale-horiz-incr", 0.45), ("nose/nose-hump-incr", 0.35), ("chin/chin-width-incr", 0.45), ("chin/chin-bones-incr", 0.3), ("neck/neck-scale-horiz-incr", 0.5), ("eyebrows/eyebrows-trans-down", 0.12)],
                 dict(tone=(0.93, 0.80, 0.72), stubble=1.0, hair_col=(0.13, 0.09, 0.06), brow="eyebrow008", brow_col=(0.13, 0.09, 0.06), grime=0.6, lines=0.45, aged=("old_caucasian_male", 0.25)),
                 (0.20, 0.13, 0.07), (0.17, 0.155, 0.14), 341, ((0.115, 0.075, 0.045), (0.34, 0.28, 0.22), lambda P: 0.12))


def guard_b(base):
    return guard(base, "guard_b", 1.75, 24, 0.60, 0.44,
                 [("head/head-oval", 0.4), ("cheek/*-cheek-bones-incr", 0.4), ("cheek/*-cheek-volume-decr", 0.35), ("nose/nose-point-up", 0.2), ("chin/chin-width-decr", 0.2), ("mouth/mouth-scale-horiz-incr", 0.2)],
                 dict(tone=(0.98, 0.87, 0.80), stubble=0.45, hair_col=(0.36, 0.24, 0.13), brow="eyebrow001", brow_col=(0.33, 0.22, 0.12), grime=0.4),
                 (0.20, 0.27, 0.30), (0.20, 0.13, 0.085), 361)
