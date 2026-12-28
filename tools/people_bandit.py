"""Three road robbers from a camp in the woods: poor, patched, mismatched clothes, no two alike.
A is the big one with the black beard, a raised hood and a leather jerkin; B is lean, bare-headed, in an old
patched gambeson and a scarf; C is young, in a felt cap, a rust-brown tunic and a rope belt.
None carries a weapon: the game puts a sword in the hand.

Clips: idle, sit (on a log, seat 0.40), walk (1.1 m/s), run (3.2 m/s, sword up), guard, fall_back, fall_front."""
import numpy as np
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree

import people_anim as A
import people_bake as B
import people_geo as G
import people_hair as H
from people_wear import Person, high_of, sstep
from people_cast import v, norm, belt, folds, hem_cut, neck_cut, quilting, seams
from people_folk import scalp_hair, beard_shell, beard_cards, brow_cards
from people_sit import head_oval

TAU = 2 * np.pi
GRIP = 0.0165
ARMS = ("upperarm", "lowerarm", "hand")

# A clip may hand over a finished pose ("raw"): the falls are posed bone by bone, which the leg solver cannot do.
if not hasattr(A.Rig, "_solve_params"):
    A.Rig._solve_params = A.Rig.solve
    A.Rig.solve = lambda self, P: P["raw"] if "raw" in P else self._solve_params(P)


# ---------------------------------------------------------------- paint
def patches(p, spots, base):
    """Sewn-on patches: (x, z), half size, colour, side (-1 front, 1 back)."""
    def paint(P, N, col):
        for i, ((px, pz), (hx, hz), c, side) in enumerate(spots):
            w = (B.vnoise(P, 45, 103 + i) - 0.5) * 0.012
            tilt = 0.18 if i % 2 else -0.12
            d = np.maximum(np.abs(P[:, 0] - px + (P[:, 2] - pz) * tilt + w) - hx, np.abs(P[:, 2] - pz + (P[:, 0] - px) * tilt + w) - hz)
            on = (P[:, 1] - p.cy) * side > 0
            inside = (d < 0) & on
            col[inside] *= np.array(c) / np.array(base)
            stitch = (np.abs(d + 0.006) < 0.0022) & on & (np.sin((P[:, 0] + P[:, 2]) * 700) > -0.2)
            col[stitch] = col[stitch] * 0.3 + v(0.45, 0.38, 0.26) * 0.55
            col *= (1 - 0.45 * sstep(0.0035, 0.001, np.abs(d)) * on)[:, None]
        return col
    return paint


def stains(col, P, seed, amount=0.45, tint=(0.40, 0.30, 0.22)):
    k = sstep(0.52, 0.72, B.fbm(P, 9, seed)) * amount
    col += (col * np.array(tint) - col) * k[:, None]
    return col


# ---------------------------------------------------------------- garments
def tunic(p, waist, hem, ease, color, seed, paint, tris, neck=(0.012, 0.3), v_neck=0.0, tex="rough_linen", tile=0.18,
          contrast=0.55, keep=None, name="tunic"):
    V, F = p.shell(ease, [G.loft(p.skirt_rings(waist + 0.02, hem - 0.05, 0.022, 0.045), True)])
    V, F = neck_cut(p, V, F, *neck)
    if v_neck:
        top = p.neck[2] + neck[0] - 0.3 * (V[:, 1] - p.neck[1])
        drop = v_neck * sstep(0.04, 0.0, np.abs(V[:, 0]))
        V, F = G.keep_faces(V, F, [not (V[f, 1].mean() < p.neck[1] - 0.03 and abs(V[f, 0].mean()) < 0.045
                                        and V[f, 2].mean() > top[f].mean() - drop[f].mean()) for f in F])
    V, F = p.cut_wrists(V, F, 0.018)
    V, F = hem_cut(V, F, hem, 0.6)
    V, F = G.largest_shell(V, F)
    V = folds(p, V, F, waist, hem, seed, 0.012, amp=1.15)
    sh = p.cloth(color, tex, tile, contrast, 1.0, 0.2, paint=paint, grime=0.8, seed=seed, stain=0.35)
    high = high_of(V, F)
    if keep is not None:                                    # what is hidden under something else is left out
        V, F = G.keep_faces(V, F, keep(V, F))
    Vl, Fl = G.decimate(V, F, tris)
    Vl, Fl, _ = G.rim(Vl, Fl, 0.009)
    W = skirt_weights(p, Vl, Fl, waist, hem)
    p.add(name, Vl, Fl, high, sh, W, density=1.0, uv_angle=70)
    skirt_inside(p, Vl, Fl, W, waist, color)
    return high, Vl, W


def skirt_weights(p, V, F, waist, hem):
    """Like everybody's, but the back of the skirt stays with the hips: seated, it hangs behind the log
    instead of swinging round under the knees."""
    W = p.cloth_weights(V, F, waist - 0.07, hem)
    b = p.body.bones
    pel, legs = b.index("pelvis"), [b.index("thigh_l"), b.index("thigh_r")]
    k = sstep(-0.01, 0.10, V[:, 1] - p.cy) * sstep(waist - 0.04, waist - 0.14, V[:, 2]) * 0.7
    for j in legs:
        W[:, pel] += W[:, j] * k
        W[:, j] *= 1 - k
    return W


def skirt_inside(p, V, F, W, waist, color):
    """The inside of the back of the skirt, seen between the legs when he sits or falls."""
    N = G.vnormals(V, G.tris_of(F))
    back = [bool(V[f, 1].mean() > p.cy + 0.02 and V[f, 2].mean() < waist - 0.13 and N[f, 1].mean() > 0.08 and arm_coord(p, V[f].mean(0)[None])[0] < 0) for f in F]
    Vi, Fi = G.keep_faces(V, F, back)
    Vi, Fi = G.decimate(Vi - G.vnormals(Vi, G.tris_of(Fi)) * 0.005, Fi, 220)
    Fi = [f[::-1] for f in Fi]
    sh = p.cloth(tuple(np.array(color) * 0.55), "rough_linen", 0.18, 0.4, 0.6, 0.15, grime=0.3, seed=591)
    p.add("skirtinside", Vi, Fi, high_of(Vi, Fi), sh, G.transfer_weights(V, W, Vi), density=0.5)


def boot_inside(p):
    """The inside of the mouth of each boot: a bent knee opens it."""
    boots = next(x for x in p.parts if x.name == "boots")
    z = boots.V[:, 2].max()
    V, F = G.keep_faces(boots.V, boots.F, [bool(boots.V[f, 2].mean() > z - 0.055) for f in boots.F])
    W = G.transfer_weights(boots.V, boots.W, V)
    Vi = V - G.vnormals(V, G.tris_of(F)) * 0.004
    Fi = [f[::-1] for f in F]
    dark = lambda P, N, ao, uv: (np.tile([0.045, 0.032, 0.024], (len(P), 1)), np.zeros_like(P))
    p.add("bootinside", Vi, Fi, high_of(Vi, Fi), dark, W, density=0.3)


def tuck_hose(p, waist, hem):
    """The hose under the skirt must never come through it, however high a knee is lifted: up there it is
    drawn in towards the bone and moves exactly as the cloth over it does."""
    x = next(x for x in p.parts if x.name == "hose")
    V = x.V.copy()
    z = V[:, 2].copy()
    k = sstep(hem + 0.015, hem + 0.085, z)
    for sg, s in ((1, "l"), (-1, "r")):
        a, b = p.J["thigh_" + s], p.J["calf_" + s]
        t = np.clip((V - a) @ (b - a) / np.dot(b - a, b - a), 0, 1)
        axis = a + (b - a) * t[:, None]
        m = sg * V[:, 0] > 0
        V[m] += (axis - V)[m] * (0.42 * sstep(hem + 0.015, hem + 0.11, z[m]))[:, None]
    over = [o for o in p.parts if o.name in ("tunic", "gambeson", "jerkin")]
    W = G.transfer_weights(np.vstack([o.V for o in over]), np.vstack([o.W for o in over]), V)
    x.W = (x.W * (1 - k[:, None]) + W * k[:, None]).astype(np.float32)
    x.V = V
    cloth = x.shader                                         # hidden, it would be baked and shaded black
    x.shader = lambda P, N, ao, uv: cloth(P, N, np.maximum(ao, 0.7), uv)
    x.ao = np.interp(V[:, 2], [hem - 0.03, hem + 0.06], [0.9, 0.7])


def arm_coord(p, P):
    """How far down an arm a point is, from the shoulder joint; very negative away from the arms."""
    out = np.full(len(P), -9.0)
    for s, sg in (("l", 1), ("r", -1)):
        a, b = p.J["upperarm_" + s], p.J["lowerarm_" + s]
        ax = norm(b - a)
        t = (P - a) @ ax
        d = np.linalg.norm(P - a - np.outer(np.maximum(t, 0), ax), axis=1)
        m = (d < 0.13) & (sg * P[:, 0] > abs(a[0]) - 0.05)
        out = np.where(m, np.maximum(out, t), out)
    return out


def buried(cover):
    """Which faces of a garment to keep: those not well inside the one worn over it."""
    def keep(V, F):
        N = G.vnormals(V, G.tris_of(F))
        C = np.array([V[f].mean(0) for f in F])
        hidden = np.zeros(len(F), bool)
        for i, f in enumerate(F):
            n = norm(N[f].sum(0))
            x = norm(np.cross(n, (0.3, 0.5, 0.8)))
            y = np.cross(n, x)
            hidden[i] = all(cover.ray_cast(Vector(C[i] - n * 0.004), Vector(norm(n + d * 0.45)), 0.07)[0] is not None
                            for d in (0 * x, x, -x, y, -y))
        kd = KDTree(len(C))
        for i, c in enumerate(C):
            kd.insert(c, i)
        kd.balance()
        return [not all(hidden[j] for _, j, _ in kd.find_range(Vector(c), 0.030)) for c in C]
    return keep


def jerkin(p, waist, hem, tunic_hem):
    """Sleeveless leather over the tunic, laced up the front."""
    ease = p.ease(0.030, 0.029, 0.012, 0.014, neck=0.014)
    V, F = p.shell(ease, [G.loft(p.skirt_rings(waist + 0.02, hem - 0.05, 0.032, 0.035, steps=6), True)])
    V, F = neck_cut(p, V, F, 0.012, 0.32)
    for s in "lr":                                          # no sleeves
        a, b, c_ = p.J["upperarm_" + s], p.J["lowerarm_" + s], p.J["hand_" + s]
        ax = norm(b - a)
        V, F = G.cut(V, F, a + ax * 0.055, ax, near=lambda c, a=a, b=b, c_=c_: np.minimum(G.seg_dist(c, a, b)[0], G.seg_dist(c, b, c_ + (c_ - b) * 0.8)[0]) < 0.125)
    V, F = hem_cut(V, F, hem, 0.6)
    V, F = G.largest_shell(V, F)
    V = folds(p, V, F, waist, hem, 511, 0.006, amp=0.8, elbows=False)
    lace_top = p.neck[2] - 0.06

    def paint(P, N, col):
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        front = y < p.cy
        # worn pale on the edges and the belly, black with grease here and there
        worn = sstep(0.56, 0.74, B.fbm(P, 24, 513))
        col += (v(0.34, 0.245, 0.155) - col) * (worn * 0.55)[:, None]
        col = stains(col, P, 515, 0.75, (0.34, 0.29, 0.26))
        for d in (np.abs(z - hem - 0.018), np.abs(arm_coord(p, P) - 0.038), np.abs(np.abs(x) - 0.135 - (z - waist) * 0.02) + 9 * front):
            col *= (1 - 0.45 * sstep(0.0035, 0.001, d))[:, None]
            col *= (1 + 0.8 * (sstep(0.0025, 0.001, np.abs(d - 0.007)) * (np.sin((x + z + y) * 700) > 0)))[:, None]
        col *= (1 - 0.6 * sstep(0.006, 0.002, np.abs(x)) * front)[:, None]
        u = ((z - waist) / 0.042) % 1.0
        lace = front & (z < lace_top) & (z > waist + 0.03) & (np.abs(x) < 0.022) & (np.abs(np.abs(x) - 0.022 * np.abs(2 * u - 1)) < 0.0035)
        col[lace] = v(0.075, 0.05, 0.032)
        holes = front & (z < lace_top) & (z > waist + 0.03) & (np.hypot(np.abs(x) - 0.024, (u - 0.5) * 0.042 * 0 + np.minimum(u, 1 - u) * 0.042) < 0.0045)
        col[holes] *= 0.35
        return col
    sh = p.cloth((0.215, 0.135, 0.078), "brown_leather", 0.26, 0.55, 1.2, 0.3, paint=paint, grime=0.7, seed=517, stain=0.4)
    high = high_of(V, F)
    Vl, Fl = G.decimate(V, F, 1050)
    Vl, Fl, _ = G.rim(Vl, Fl, 0.009, 0.006)
    W = skirt_weights(p, Vl, Fl, waist, tunic_hem)
    p.add("jerkin", Vl, Fl, high, sh, W, density=1.05, uv_angle=70)
    return high, Vl, W


FACE_Z = 0.074   # the top of the hood's opening, above the eyes


def hood_opening(p):
    top, bottom = p.eye_z + FACE_Z, p.chin_z - 0.030
    return (top + bottom) / 2, 0.074, (top - bottom) / 2


def hood_up(p, over, W_src, color):
    """A wool hood drawn up, open round the face, with a short cape over the shoulders and a soft point behind."""
    V0 = p.V[:p.base.NBODY]
    headw = p.body.bw("head", "neck")[:p.base.NBODY]
    sel = np.zeros(len(p.V), bool)
    sel[:p.base.NBODY] = (headw > 0.4) & (V0[:, 2] > p.chin_z - 0.02) & (np.abs(V0[:, 0]) < 0.14)
    F = p.body_faces(sel)
    Vh, Fh = G.keep_faces(p.V, F, [True] * len(F))
    Vh = Vh + G.vnormals(Vh, G.tris_of(Fh)) * 0.022
    solid = p._capped(Vh, Fh)
    armw = p.body.bw(*ARMS)[:p.base.NBODY]
    Vb = V0[armw < 0.6]
    th = np.linspace(0, TAU, 48, endpoint=False)
    dirs = np.stack([np.sin(th), -np.cos(th)], 1)
    rings = []
    cy = p.head_j[1] + 0.018
    for z, ease, wide in ((p.neck[2] - 0.16, 0.040, 0.215), (p.neck[2] - 0.09, 0.040, 0.21), (p.neck[2] - 0.035, 0.040, 0.15),
                          (p.neck[2] + 0.02, 0.036, 0.10), (p.chin_z + 0.02, 0.030, 0.095), (p.mouth[2] + 0.02, 0.028, 0.10),
                          (p.eye_z, 0.030, 0.10), (p.eye_z + 0.05, 0.028, 0.10)):
        s = Vb[(np.abs(Vb[:, 2] - z) < 0.022) & (np.abs(Vb[:, 0]) < wide)]
        c = v(0, (s[:, 1].min() + s[:, 1].max()) / 2 if z < p.neck[2] + 0.03 else cy)[:2]
        r = ((s[:, :2] - c) @ dirs.T).max(0) + ease
        if z > p.chin_z:                                   # it hangs from the crown at the back and sides
            r = np.maximum(r, 0.092 + 0.022 * np.clip(-np.cos(th), 0, 1))
        rings.append(np.column_stack([c + dirs * r[:, None], np.full(len(th), z)]))
    V, F = G.remesh(*G.join(solid, G.loft(rings, True)), 0.0065)
    V = G.smooth(V, F, 14, 0.55)
    low = V[:, 2] < p.neck[2] + 0.02
    V = G.clearance(V, p.tree, 0.014)
    idx = np.where(low)[0]
    V[idx] = G.clearance(V[idx], over.tree, 0.016)
    V = G.smooth(V, F, 4, 0.5)
    V[idx] = G.clearance(V[idx], over.tree, 0.012)
    # the point of the hood, falling behind
    tip = v(0, p.head_j[1] + 0.115, p.eye_z + 0.055)
    k = np.exp(-(np.linalg.norm((V - tip) * [1.0, 0.7, 0.9], axis=1) / 0.072) ** 2)
    V += k[:, None] * v(0, 0.040, -0.016)
    V = G.smooth(V, F, 6, 0.55)
    zc, a, b = hood_opening(p)
    rad = lambda P: np.sqrt((P[:, 0] / a) ** 2 + ((P[:, 2] - zc) / b) ** 2)
    front = V[:, 1] < p.head_j[1] - 0.012
    # the edge stands forward of brow and cheeks and shades the face
    stand = sstep(1.9, 1.05, rad(V)) * front
    V[:, 1] -= stand * (0.014 + 0.036 * sstep(zc - 0.02, zc + b, V[:, 2]))
    # soft folds: round the face, and down the cape
    N = G.vnormals(V, G.tris_of(F))
    ang = np.arctan2(V[:, 0], -(V[:, 1] - p.head_j[1]))
    d = G.fbm(V, 13, 521) * 0.006 + 0.0055 * np.sin(rad(V) * 9 + G.fbm(V, 8, 523) * 3) * sstep(2.3, 1.3, rad(V)) * sstep(1.0, 1.25, rad(V))
    d += 0.010 * np.sin(ang * 11 + G.fbm(V, 4, 525) * 4) * sstep(p.neck[2] + 0.01, p.neck[2] - 0.12, V[:, 2])
    d += 0.005 * np.sin((V[:, 2] + np.abs(V[:, 0]) * 0.7) * 150) * np.exp(-((V[:, 2] - p.neck[2] - 0.01) / 0.045) ** 2)
    V = V + N * d[:, None]
    bottom = p.neck[2] - 0.145 + 0.052 * np.abs(np.sin(ang)) + 0.012 * G.fbm(V, 14, 527) - 0.012 * np.clip(np.cos(ang), 0, 1)
    val = np.minimum(np.where(V[:, 1] < p.head_j[1] - 0.008, (rad(V) - 1.0) * 0.07, 1.0), V[:, 2] - bottom)
    V, F = G.iso_clip(V, F, val)
    V, F = G.largest_shell(V, F)

    def paint(P, N_, col):
        r = rad(P)
        col = stains(col, P, 529, 0.45, (0.55, 0.47, 0.36))
        col *= (1 - 0.4 * sstep(0.0035, 0.001, np.abs((r - 1.13) * a)) * (P[:, 1] < p.head_j[1] - 0.02))[:, None]
        col *= (1 - 0.3 * sstep(0.004, 0.001, np.abs(P[:, 0])) * (P[:, 1] > p.head_j[1]))[:, None]
        faded = sstep(0.0, 0.7, N_[:, 2]) * sstep(0.35, 0.7, B.fbm(P, 6, 531))
        col += (col.mean(1, keepdims=True) * v(1.45, 1.38, 1.12) - col) * (faded * 0.5)[:, None]
        return col
    sh = p.cloth(color, "rough_linen", 0.15, 0.5, 1.3, 0.24, paint=paint, grime=0.3, seed=533, stain=0.3)
    high = high_of(V, F)
    Vl, Fl = G.decimate(V, F, 1100)
    edge = G.smooth(Vl, Fl, 1, 0.3)

    def weights(Q):
        W = p.weights(Q)
        Wg = G.transfer_weights(W_src[0], W_src[1], Q)
        k = sstep(p.neck[2] + 0.035, p.neck[2] - 0.05, Q[:, 2])[:, None]
        return (W * (1 - k) + Wg * k).astype(np.float32)
    Vr, Fr, _ = G.rim(edge, Fl, 0.008, 0.004)
    p.add("hood", Vr, Fr, high, sh, weights(Vr), density=1.15, uv_angle=70)
    # the lining, seen past the face
    near = [bool(edge[f, 2].mean() > p.neck[2] - 0.012) for f in Fl]
    Vi, Fi = G.keep_faces(edge, Fl, near)
    Vi = Vi - G.vnormals(Vi, G.tris_of(Fi)) * 0.007
    Vi, Fi = G.decimate(Vi, Fi, 380)
    Fi = [f[::-1] for f in Fi]
    lining = p.cloth(tuple(np.array(color) * 0.45), "rough_linen", 0.15, 0.4, 0.6, 0.15, grime=0.0, seed=535)
    p.add("hoodlining", Vi, Fi, high_of(Vi, Fi), lining, weights(Vi), density=0.5)
    # the turned hem round the face
    n = 26
    ts = np.linspace(0, TAU, n, endpoint=False)
    zc, a, b = hood_opening(p)
    tree = G.bvh(edge, G.tris_of(Fl))
    pts = []
    for t in ts:
        x, z = a * 1.02 * np.cos(t), zc + b * 1.02 * np.sin(t)
        hit = tree.ray_cast(Vector((x * 1.04, -1.0, zc + (z - zc) * 1.04)), Vector((0, 1, 0)), 1.0 + p.head_j[1])[0]
        pts.append((x, hit.y if hit is not None else np.nan, z))
    pts = np.array(pts)
    ok = ~np.isnan(pts[:, 1])
    pts[:, 1] = np.interp(ts, ts[ok], pts[ok, 1], period=TAU)
    for _ in range(2):
        pts[:, 1] = (np.roll(pts[:, 1], 1) + 2 * pts[:, 1] + np.roll(pts[:, 1], -1)) / 4
    hv, hf = G.closed_tube(pts + v(0, 0.001, 0), 0.0058, 4)
    p.add("hoodhem", hv, hf, high_of(hv, hf), sh, weights(np.asarray(hv)), density=1.2)


def round_neck(p, surf, z, gap, n=30, dip=0.035):
    """Points of a ring round the neck lying on `surf`, lower in front."""
    axis = v(0, p.neck[1] + 0.005, 0)
    pts = []
    for t in np.linspace(0, TAU, n, endpoint=False):
        d = v(np.sin(t), -np.cos(t), 0)
        zz = z - dip * max(np.cos(t), 0) ** 3 + 0.012 * max(-np.cos(t), 0)
        hit = surf.ray_cast(Vector(axis + v(0, 0, zz) + d * 0.17), Vector(-d), 0.17)[0]
        r = np.linalg.norm(np.array(hit)[:2] - axis[:2]) if hit is not None else 0.075
        pts.append([r, zz])
    r = np.array(pts)[:, 0]
    for _ in range(4):
        r = np.maximum(r * 0.98, (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4)
    r = np.minimum(r, 0.118)
    return np.array([axis + v(np.sin(t), -np.cos(t), 0) * (rr + gap) + v(0, 0, zz) for t, rr, (_, zz) in zip(np.linspace(0, TAU, n, endpoint=False), r, pts)])


def scarf(p, high, W_src, color):
    """A length of brown wool twice round the neck, its end hanging on the chest."""
    body = G.bvh(*G.join((p.V[:p.base.NBODY], list(p.T[(p.T < p.base.NBODY).all(1)])), (high.V, list(high.T))))
    sh = p.cloth(color, "rough_linen", 0.07, 0.6, 1.4, 0.24, grime=0.25, seed=541, stain=0.35,
                 paint=lambda P, N, col: col * (1 + 0.16 * np.sin((P[:, 2] * 2.2 + P[:, 0] - P[:, 1]) * 260))[:, None])
    Vs, Ws = W_src
    meshes = []
    for k, (z, gap, r0, dip, ph) in enumerate(((p.neck[2] + 0.030, 0.008, 0.019, 0.025, 0.0), (p.neck[2] + 0.000, 0.015, 0.021, 0.055, 2.0))):
        ring = round_neck(p, body, z, gap, dip=dip)
        t = np.linspace(0, TAU, len(ring), endpoint=False)
        ring[:, 2] += 0.007 * np.sin(t * 2 + ph) + 0.003 * np.sin(t * 5 + ph)
        rows = []
        axis = v(0, p.neck[1] + 0.005, 0)
        for i, c in enumerate(ring):
            out = norm((c - axis) * [1, 1, 0])
            row = []
            for j in range(8):
                a = TAU * j / 8
                puff = 1 + 0.28 * np.sin(3 * a + t[i] * 6 + ph) + 0.12 * np.sin(t[i] * 9)
                row.append(c + (out * np.cos(a) * 0.62 + v(0, 0, 1) * np.sin(a)) * r0 * puff)
            rows.append(np.array(row))
        rows.append(rows[0])
        V, F = G.loft(rows, False)
        F = [f for f in F]
        mid = np.repeat(ring, 8, 0)
        mid = np.vstack([mid, mid[:8]])
        if np.dot(np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]]), V[F[0]].mean(0) - mid[F[0]].mean(0)) < 0:
            F = [f[::-1] for f in F]
        meshes.append((V, F))
    V, F = G.join(*meshes)
    F = [list(f) for f in F]
    W = p.weights(V)
    Wg = G.transfer_weights(Vs, Ws, V)
    k = sstep(p.neck[2] + 0.05, p.neck[2] - 0.01, V[:, 2])[:, None]
    p.add("scarf", V, F, high_of(V, F), sh, (W * (1 - k) + Wg * k).astype(np.float32), density=1.2)
    rows = []
    for i, f in enumerate(np.linspace(0, 1, 9)):
        z = p.neck[2] - 0.035 - 0.215 * f
        x0 = 0.035 + 0.02 * f + 0.006 * np.sin(f * 7)
        row = []
        for u in np.linspace(-1, 1, 5):
            x = x0 + u * (0.030 + 0.012 * f)
            hit = high.tree.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)), 2)[0]
            y = (hit.y if hit is not None else p.neck[1] - 0.1) - 0.009 - 0.005 * np.sin(u * 4 + f * 5) - 0.016 * (1 - f) ** 3
            row.append(v(x, y, z + (0.007 * u if f == 1 else 0)))
        rows.append(np.array(row))
    V, F = G.loft(rows, False, closed=False)
    if np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]])[1] > 0:
        F = [f[::-1] for f in F]
    Vr, Fr, _ = G.rim(V, F, 0.006, 0.002)
    p.add("scarfend", Vr, Fr, high_of(V, F), sh, G.transfer_weights(Vs, Ws, Vr), density=1.1)


def rope_belt(p, high, W_src, z):
    Vs, Ws = W_src
    n = 40
    ring = []
    for t in np.linspace(0, TAU, n, endpoint=False):
        d = v(np.sin(t), -np.cos(t), 0)
        zz = z - 0.014 * np.cos(t)
        hit = high.tree.ray_cast(Vector((0, p.cy, zz)), Vector(d), 0.6)
        # Where the cloth does not come up that high it lies on him.
        skin = p.tree.ray_cast(Vector((0, p.cy, zz)), Vector(d), 0.6)
        ring.append(v(0, p.cy, zz) + d * (max([h[3] for h in (hit, skin) if h[0] is not None] or [0.15]) + 0.009))
    ring = np.array(ring)
    meshes = []
    fine = G.resample(ring, 72)
    for ph in (0.0, np.pi):
        s = np.arange(72) / 72 * TAU * 24 + ph
        out = norm((fine - v(0, p.cy, 0)) * [1, 1, 0])
        meshes.append(G.closed_tube(fine + out * (0.0042 * np.cos(s))[:, None] + v(0, 0, 1) * (0.0042 * np.sin(s))[:, None], 0.0058, 4))
    at = ring[3] + norm((ring[3] - v(0, p.cy, 0)) * [1, 1, 0]) * 0.006
    meshes.append(G.tube([at + v(-0.014, -0.004, 0.006), at + v(0, -0.010, -0.004), at + v(0.014, -0.002, 0.004)], [0.010, 0.017, 0.009], 6, ref=(0, 0, 1)))
    for dx, length in ((-0.012, 0.21), (0.015, 0.16)):
        path = []
        for f in np.linspace(0, 1, 6):
            q = at + v(dx * (0.5 + f), -0.004, -length * f)
            hit = high.tree.ray_cast(Vector((q[0], -1.0, q[2])), Vector((0, 1, 0)), 2)[0]
            if hit is not None:
                q[1] = min(q[1], hit.y - 0.010)
            path.append(q)
        path.append(path[-1] + v(0, 0, -0.022))
        meshes.append(G.tube(path, [0.0068] * 5 + [0.0095, 0.006], 5))
    hemp = p.cloth((0.43, 0.34, 0.20), "rough_linen", 0.03, 0.8, 1.5, 0.2, grime=0.6, seed=551, stain=0.3)
    p.gear("rope", meshes, hemp, W_src=(Ws, Vs), density=1.1)


def felt_cap(p, color):
    """A soft round felt cap with its edge turned up, slumped a little to the back."""
    z0 = p.eye_z + 0.052
    cy, rx, ry = head_oval(p, p.eye_z + 0.062, 0.0125)
    high = p.top - z0 + 0.018
    n = 30
    t = np.linspace(0, TAU, n, endpoint=False)
    back = 0.5 - 0.5 * np.cos(t)                             # 0 at the brow, 1 at the nape

    def ring(k, z, low=1.0, slump=0.0, wave=0.0):
        V = np.column_stack([rx * k * np.sin(t), cy + slump - ry * k * np.cos(t), np.full(n, z)])
        V[:, 2] += -0.040 * back * low + wave * np.sin(3 * t + 1)
        return V
    rows = [ring(1.02, z0 - 0.002), ring(1.11, z0 + 0.002, wave=0.002), ring(1.14, z0 + 0.040, wave=0.004), ring(1.07, z0 + 0.042, wave=0.003),
            ring(1.02, z0 + 0.034), ring(0.98, z0 + high * 0.66, 0.5, 0.006, 0.002), ring(0.82, z0 + high * 1.00, 0.3, 0.022, 0.003),
            ring(0.52, z0 + high * 1.14, 0.25, 0.048, 0.002), ring(0.17, z0 + high * 1.13, 0.3, 0.076)]
    V, F = G.loft(rows, False)
    F.append([len(V) - n + i for i in range(n)])
    f = F[5 * n]                                             # a face of the crown tells which way is out
    if np.dot(np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]), V[f].mean(0) - v(0, cy, V[f, 2].mean())) < 0:
        F = [f[::-1] for f in F]
    felt = p.cloth(color, "wool_boucle", 0.06, 0.3, 0.8, 0.28, grime=0.0, seed=561, stain=0.35,
                   paint=lambda P, N, col: col * (1 - 0.35 * sstep(0.010, 0.0, np.abs(P[:, 2] - z0 - 0.028 + 0.04 * (0.5 - 0.5 * (cy - P[:, 1]) / ry))))[:, None])
    p.add("cap", V, F, high_of(V, F), felt, p.rigid(len(V), "head"), density=1.25)


def shirt(p):
    """The dirty linen shirt, only where it shows at the throat."""
    V, F = p.shell(p.ease(0.009, 0.008, 0.006, 0.006, neck=0.006))
    V, F = neck_cut(p, V, F, 0.034, 0.3)
    V, F = G.keep_faces(V, F, [bool(V[f, 2].mean() > p.neck[2] - 0.13 and abs(V[f, 0].mean()) < 0.11) for f in F])
    V, F = G.largest_shell(V, F)
    slit = lambda P: (np.abs(P[:, 0]) < 0.007) & (P[:, 1] < p.neck[1]) & (P[:, 2] > p.neck[2] - 0.08)
    sh = p.cloth((0.52, 0.46, 0.34), "rough_linen", 0.11, 0.6, 1.1, 0.25, grime=0.0, seed=571, stain=0.45,
                 paint=lambda P, N, col: col * (1 - 0.55 * slit(P))[:, None])
    high = high_of(V, F)
    Vl, Fl = G.decimate(V, F, 380)
    Vl, Fl, _ = G.rim(Vl, Fl, 0.006, 0.004)
    p.add("collar", Vl, Fl, high, sh, p.cloth_weights(Vl, Fl), density=1.2)


def pouch_knife(p, high, W_src, waist, x_sign=-1):
    """An empty knife sheath hung at the hip."""
    Vs, Ws = W_src
    hit = high.tree.ray_cast(Vector((x_sign * 1.0, -0.02, waist - 0.05)), Vector((-x_sign, 0, 0)), 2.0)[0]
    top = v((hit.x if hit is not None else x_sign * 0.19) + x_sign * 0.014, -0.045, waist - 0.015)
    d = norm(v(x_sign * 0.07, 0.22, -1))
    hide = p.cloth((0.13, 0.085, 0.05), "brown_leather", 0.1, 0.5, 0.8, 0.2, grime=0.4, seed=581)
    p.gear("sheath", [G.tube([top, top + d * 0.05, top + d * 0.15, top + d * 0.20], [(0.022, 0.009), (0.020, 0.010), (0.015, 0.008), (0.006, 0.004)], 7, ref=(0, 1, 0), power=0.7)],
           hide, W_src=(Ws, Vs), density=1.0)


# ---------------------------------------------------------------- posing
def quat(M):
    return Matrix(np.asarray(M).tolist()).to_quaternion()


class Body:
    """The finished mesh of one man, so that a pose can be laid on the ground."""

    def __init__(self, p):
        self.p = p
        self.rig = A.Rig(p.body)
        self.rig.grips = p.grips
        self.R = p.body.head
        self.bones = p.body.bones
        self.V = np.vstack([x.V for x in p.parts])
        self.W = np.vstack([x.W for x in p.parts]).astype(float)
        self.W /= np.maximum(self.W.sum(1, keepdims=True), 1e-9)
        dom = np.array(self.bones)[self.W.argmax(1)]
        def group(*names):
            return np.where([any(d == n or d.startswith(n) for n in names) for d in dom])[0]
        self.groups = {"torso": group("pelvis", "spine", "clavicle"), "head": group("head", "eye", "lid"),
                       "hips": group("pelvis", "spine_01"), "chest": group("spine_02", "spine_03", "clavicle")}
        for s in "lr":
            tail = "_" + s
            self.groups["uarm" + tail] = group("upperarm" + tail)
            # the far half of a limb and what it ends in; the near half goes with the joint above
            def far(bone, end, s=tail):
                a, b = self.R[bone + s], self.R[end + s]
                return group(bone + s)[((self.V[group(bone + s)] - a) @ (b - a)) / np.dot(b - a, b - a) > 0.5]

            def near(bone, end, s=tail):
                return np.setdiff1d(group(bone + s), far(bone, end))
            fingers = np.array([i for i, d in enumerate(dom) if d.endswith(tail) and d.split("_")[0] in ("hand", "index", "middle", "ring", "pinky", "thumb")])
            self.groups["hand" + tail] = np.concatenate([fingers, far("lowerarm", "hand")])
            self.groups["thigh" + tail] = group("thigh" + tail)
            self.groups["foot" + tail] = np.concatenate([group("foot" + tail, "ball" + tail), far("calf", "foot")])
            self.groups["uarm" + tail] = np.concatenate([self.groups["uarm" + tail], near("lowerarm", "hand")])
            self.groups["thigh" + tail] = np.concatenate([self.groups["thigh" + tail], near("calf", "foot")])
        self.order = []
        todo = list(self.bones)
        while todo:
            for b in list(todo):
                if not p.body.parent[b] or p.body.parent[b] in self.order:
                    self.order.append(b)
                    todo.remove(b)

    def positions(self, D, pelvis):
        pos = {}
        for b in self.order:
            q = self.p.body.parent[b]
            if not q:
                pos[b] = self.R[b]
            elif b == "pelvis":
                pos[b] = pelvis
            else:
                pos[b] = pos[q] + D[q] @ (self.R[b] - self.R[q])
        return pos

    def heights(self, D, pos, idx=None):
        V = self.V if idx is None else self.V[idx]
        W = self.W if idx is None else self.W[idx]
        z = np.zeros(len(V))
        for j, b in enumerate(self.bones):
            m = W[:, j] > 0
            if m.any():
                z[m] += W[m, j] * ((V[m] - self.R[b]) @ D[b][2] + pos[b][2])
        return z

    def lowest(self, D, pos, group=None):
        return self.heights(D, pos, None if group is None else self.groups[group]).min()

    # -- a pose is (local rotations, pelvis position)
    def pack(self, D, pelvis):
        par = self.p.body.parent
        return {b: quat((D[par[b]].T @ D[b]) if par[b] else D[b]) for b in self.bones}, np.array(pelvis, float)

    def unpack(self, pose):
        L, pelvis = pose
        D = {}
        for b in self.order:
            q = self.p.body.parent[b]
            M = np.array(L[b].to_matrix())
            D[b] = D[q] @ M if q else M
        return D, self.positions(D, pelvis)

    def stand(self, P, open_=False):
        """A pose from the ordinary solver, its feet on the ground."""
        P = dict(P)
        if open_:
            P["open_r"] = P["open_l"] = True
        D, hip, pos = self.rig.solve(P)
        pelvis = self.R["pelvis"] + hip
        pelvis = pelvis - v(0, 0, self.lowest(D, self.positions(D, pelvis)) + 0.004)
        return self.pack(D, pelvis)

    def lying(self, trunk, head, limbs, pelvis_xy, loose=1.0, sink=0.016, neck_fit=True, pelvis_z=None, level=None):
        """Pose the trunk, then lay every limb so that it rests on the ground.
        trunk: (pelvis matrix, spine pitch, yaw, roll).  head: (pitch, yaw, roll) from the chest.
        limbs: {"uarm_l": (direction over the ground, ..)} given as (compass vector, height of its far end)."""
        R, rig = self.R, self.rig
        Dp, spine = trunk
        D = {b: np.eye(3) for b in self.bones}
        D["pelvis"] = Dp
        for i, b in enumerate(("spine_01", "spine_02", "spine_03")):
            D[b] = Dp @ A.euler(*(np.array(spine) * (i + 1) / 3))
        chest = D["spine_03"]

        def set_head(extra):
            h = np.array(head, float)
            D["neck_01"] = chest @ A.euler(*(h * 0.4)) @ A.euler(extra * 0.5, 0, 0)
            D["head"] = chest @ A.euler(*h) @ A.euler(extra, 0, 0)
            for s in "lr":
                D["eye_" + s] = D["head"]
                D["lid_" + s] = D["head"]
        if level is not None:                                 # tip him until hips and shoulders both rest
            def gap(a):
                Dq = {k: (A.rot(level, np.radians(a)) @ m if k.startswith(("pelvis", "spine", "clavicle")) else m) for k, m in D.items()}
                q = self.positions(Dq, v(0, 0, 0))
                return abs(self.lowest(Dq, q, "hips") - self.lowest(Dq, q, "chest")) + 0.0005 * abs(a)
            for s in "lr":
                D["clavicle_" + s] = chest
            a = min(np.linspace(-20, 20, 41), key=gap)
            T = A.rot(level, np.radians(a))
            Dp = D["pelvis"] = T @ D["pelvis"]
            for b in ("spine_01", "spine_02", "spine_03"):
                D[b] = T @ D[b]
            chest = D["spine_03"]
        set_head(0.0)
        for s in "lr":
            D["clavicle_" + s] = chest
        pelvis = v(pelvis_xy[0], pelvis_xy[1], 0.3)

        def settle():
            pos = self.positions(D, pelvis)
            if pelvis_z is None:
                pelvis[2] -= self.lowest(D, pos, "torso") + sink
            else:
                pelvis[2] = pelvis_z
        settle()

        def segment(bone, child, aim, height, pole):
            """Point bone so that its far joint lies `height` above the ground, heading `aim`."""
            pos = self.positions(D, pelvis)
            L = np.linalg.norm(R[child] - R[bone])
            dz = np.clip((height - pos[bone][2]) / L, -0.985, 0.985)
            flat = norm(v(aim[0], aim[1], 0))
            d = flat * np.sqrt(1 - dz * dz) + v(0, 0, dz)
            rest = R[child] - R[bone]
            back = v(0, 1, 0) if bone.startswith(("upperarm", "lowerarm")) else v(0, -1, 0)
            D[bone] = A.frame(d, pole) @ A.frame(rest, back).T

        def fit(group, apply, start, lo=-0.012, hi=0.004):
            """Raise or lower a limb's far end until its lowest skin meets the ground."""
            h = start
            for _ in range(14):
                apply(h)
                m = self.lowest(D, self.positions(D, pelvis), group)
                if lo <= m <= hi:
                    break
                h += (lo + hi) / 2 - m if abs(m) < 0.3 else -0.5 * m
                h = float(np.clip(h, -0.1, 0.9))
            apply(h)

        for s, sg in (("l", 1), ("r", -1)):
            (ua, uh, upole), (fa, fh, fpole), (fingers, palm) = limbs["arm_" + s]
            hand = rig.hands[s]

            def up(h, s=s, ua=ua, upole=upole):
                segment("upperarm_" + s, "lowerarm_" + s, ua, h, upole)
                D["lowerarm_" + s] = D["hand_" + s] = D["upperarm_" + s]
            fit("uarm_" + s, up, uh)

            def fore(h, s=s, fa=fa, fpole=fpole, fingers=fingers, palm=palm, hand=hand):
                segment("lowerarm_" + s, "hand_" + s, fa, h, fpole)
                Dh = A.frame(fingers, palm) @ A.frame(hand.f, hand.n).T
                D["hand_" + s] = Dh
                curl = rig.curl(s, None, loose)
                for name in ("index", "middle", "ring", "pinky", "thumb"):
                    for i in (1, 2, 3):
                        D["%s_%02d_%s" % (name, i, s)] = Dh @ curl["%s_%02d_%s" % (name, i, s)]
            fit("hand_" + s, fore, fh)
            (ta, th, tpole), (ca, ch, cpole), (toe, sole) = limbs["leg_" + s]

            def thigh(h, s=s, ta=ta, tpole=tpole):
                segment("thigh_" + s, "calf_" + s, ta, h, tpole)
                D["calf_" + s] = D["foot_" + s] = D["ball_" + s] = D["thigh_" + s]
            fit("thigh_" + s, thigh, th, -0.020)

            def shin(h, s=s, ca=ca, cpole=cpole, toe=toe, sole=sole):
                segment("calf_" + s, "foot_" + s, ca, h, cpole)
                a0 = R["ball_" + s] - R["foot_" + s]
                D["foot_" + s] = D["ball_" + s] = A.frame(toe, sole) @ A.frame(a0, (0, 0, 1)).T
            fit("foot_" + s, shin, ch)
        if neck_fit:                                          # the head drops until it meets the ground
            best = min(np.linspace(-70, 70, 57), key=lambda a: (set_head(a), abs(self.lowest(D, self.positions(D, pelvis), "head") + 0.008) + 0.0004 * abs(a))[1])
            set_head(best)
        return self.pack(D, pelvis)

    def clip(self, keys, dur, label):
        """keys: (time, pose, ease): "in" speeds up into the key, "out" slows into it, "" both ends."""
        def fn(t):
            i = 0
            while i < len(keys) - 2 and t >= keys[i + 1][0]:
                i += 1
            (t0, (La, pa), _), (t1, (Lb, pb), ease) = keys[i], keys[i + 1]
            x = float(np.clip((t - t0) / (t1 - t0), 0, 1))
            x = x * x if ease == "in" else 1 - (1 - x) ** 2 if ease == "out" else x * x * (3 - 2 * x)
            L = {b: La[b].slerp(Lb[b], x) for b in self.bones}
            pelvis = pa * (1 - x) + pb * x
            D, pos = self.unpack((L, pelvis))
            # he never sinks into the ground, nor floats over it
            pelvis = pelvis - v(0, 0, self.lowest(D, pos) + 0.015 * sstep(0.3, 0.9, t / dur))
            D, pos = self.unpack((L, pelvis))
            shut = float(sstep(0.35, 0.9, t / dur) * 0.93)
            for s in "lr":
                D["lid_" + s] = D["head"] @ A.rot((1, 0, 0), np.radians(36.0 * shut))
            return dict(raw=(D, pos["pelvis"] - self.R["pelvis"], pos), blink=shut, gaze=(0.0, 0.0))
        return (dur, fn)


# ---------------------------------------------------------------- clips
def two(pos, d, pal=(1, 0.1, 0.1)):
    d = norm(d)
    pos = v(*pos)
    return dict(grip_r=(pos, d, v(*pal)), grip_l=(pos - d * 0.108, d, v(-pal[0], -pal[1], pal[2])))


def clips(p, idle_t, sit_t, seed, slouch=0.0, width=0.0):
    R = p.body.head
    l1 = np.linalg.norm(R["lowerarm_r"] - R["upperarm_r"])
    l2 = np.linalg.norm(R["hand_r"] - R["lowerarm_r"])
    ph = seed * 0.7

    def hang(sg, dx=0.0, dy=0.0, dz=0.0):
        S = R["upperarm_l"]
        return (v(sg * (abs(S[0]) + 0.105 + width + dx), S[1] - 0.01 + dy, S[2] - (l1 + l2) * 0.955 + dz),
                v(sg * 0.02, -0.14, -1), v(-sg, 0.05, 0))

    rest = dict(hip=v(0, 0, -0.012), pelvis=v(0, 0, 0), spine=v(1.5 + slouch, 0, 0), head=v(-slouch * 0.5, 0, 0),
                foot_l=v(0.04, -0.05, 0), foot_r=v(-0.04, 0.035, 0), footyaw_l=15.0, footyaw_r=-19.0,
                hand_l=hang(1), hand_r=hang(-1), open_l=True, open_r=True,
                elbow_r=v(-0.55, 0.8, -0.2), elbow_l=v(0.55, 0.8, -0.2), shrug_l=0.0, shrug_r=0.0)

    def idle(t):
        a = TAU * t / idle_t
        sway, br = np.sin(a), np.sin(a * 3)
        shift = np.tanh(2.2 * np.sin(a)) / np.tanh(2.2)          # weight rests on one leg, then the other
        P = dict(rest)
        P["hip"] = v(0.036 * shift, 0.004 * np.sin(a * 2), -0.018 + 0.004 * np.cos(a * 2))
        P["pelvis"] = v(0, 1.8 * np.sin(a + 0.6), -3.0 * shift)
        P["spine"] = v(1.5 + slouch + 0.8 * br, -1.8 * np.sin(a + 0.6), 3.4 * shift)
        at = np.array([0, 0.12, 0.22, 0.38, 0.50, 0.66, 0.80, 0.90, 1.0]) * idle_t
        look = [0, 0, 34, 30, -4, -33, -30, 0, 0] if seed % 2 else [0, 0, -30, -34, 0, 26, 36, 5, 0]
        yaw = np.mean([np.interp((t + o) % idle_t, at, look) for o in np.linspace(-0.45, 0.45, 9)])
        P["head"] = v(-slouch * 0.5 + 2.5 * np.sin(a * 2 + ph), yaw, -1.2 * shift)
        P["spine"] = P["spine"] + v(0, 0.12 * yaw, 0)
        P["hand_l"] = hang(1, 0.012 * shift, 0.008 * np.sin(a * 2 + 1), 0.004 * br)
        P["hand_r"] = hang(-1, -0.012 * shift, 0.008 * np.sin(a * 2 + 2), 0.004 * br)
        P["shrug_l"] = P["shrug_r"] = 1.0 + 1.3 * br
        return P

    stride, cycle, duty = 0.66, 1.0, 0.6                     # 1.1 m/s

    def foot(u):
        if u < duty:
            k = u / duty
            return -0.315 + stride * k, 0.0, 34 * sstep(0.62, 1.0, k)
        s = (u - duty) / (1 - duty)
        e = s * s * (3 - 2 * s)
        return (-0.315 + stride) - stride * e, 0.085 * np.sin(np.pi * min(s * 1.15, 1.0)), 34 * max(1 - s * 2.2, 0)

    def walk(t):
        a = TAU * ((t / cycle) % 1.0)
        P = dict(rest)
        for s, off in (("l", 0.0), ("r", 0.5)):
            y, z, heel = foot((t / cycle + off) % 1.0)
            P["foot_" + s] = v(0.006 if s == "l" else -0.006, y, z)
            P["heel_" + s] = heel
            P["footyaw_" + s] = 8.0 if s == "l" else -8.0
        bob, swing = -0.024 * np.cos(2 * a), np.cos(a)
        P["hip"] = v(0.018 * np.sin(a + 0.35), 0.0, -0.050 + bob)
        P["pelvis"] = v(1.5, -4.5 * np.cos(a), 2.0 * np.sin(a + 0.35))
        P["spine"] = v(3 + slouch + 0.8 * np.cos(2 * a), 5.5 * np.cos(a), -2.2 * np.sin(a + 0.35))
        P["head"] = v(-2 - slouch * 0.5 - 0.8 * np.cos(2 * a), -0.8 * np.cos(a), 0)
        for s, sg in (("l", 1), ("r", -1)):
            w = -sg * swing                                  # an arm swings with the other leg
            q, f, n = hang(sg, 0.0, 0.17 * w - 0.01, 0.03 * w * w + bob)
            P["hand_" + s] = (q, v(sg * 0.02, -0.14 + 0.28 * w, -1), n)
        return P

    stance = dict(rest, hip=v(0.0, -0.015, -0.085), pelvis=v(2, -24, 0), spine=v(6, -6, 0), head=v(-2, 27, 0),
                  foot_l=v(0.05, -0.25, 0), foot_r=v(-0.07, 0.19, 0), footyaw_l=2.0, footyaw_r=-48.0,
                  elbow_r=v(-0.85, 0.35, -0.4), elbow_l=v(0.8, 0.2, -0.55), open_l=False, open_r=False,
                  **two((-0.09, -0.30, 1.04), (0.05, -0.70, 0.71)))
    del stance["hand_l"], stance["hand_r"]

    def guard(t):
        a = TAU * t / 4.0
        P = dict(stance)
        br = np.sin(a)
        P["hip"] = stance["hip"] + v(0.006 * np.sin(a), -0.008 * np.cos(a), 0.007 * br)
        P["spine"] = stance["spine"] + v(0.8 * br, 0, 0)
        P.update(two((-0.09 + 0.012 * np.sin(a), -0.30 + 0.008 * np.cos(a), 1.04 + 0.008 * br),
                     (0.05 + 0.07 * np.sin(a), -0.70, 0.71 + 0.03 * np.cos(a * 2))))
        return P

    # -- a heavy jog at him, the long sword upright in the right hand: 3.2 m/s
    pace, ground = 0.70, 0.38
    reach = 3.2 * ground * pace                              # how far a planted foot travels under him
    rig = A.Rig(p.body)
    rig.grips = p.grips

    def run_foot(u):
        if u < ground:
            k = u / ground
            return -0.34 + reach * k, 0.0, 48 * sstep(0.45, 1.0, k)
        s = (u - ground) / (1 - ground)
        # it leaves backwards, kicks up behind, then swings through and reaches
        m = 3.2 * (1 - ground) * pace
        y = np.polyval([2, -3, 0, 1], s) * (-0.34 + reach) + np.polyval([1, -2, 1, 0], s) * m * 0.7 + np.polyval([-2, 3, 0, 0], s) * -0.34 + np.polyval([1, -1, 0, 0], s) * m * 0.2
        return y, 0.30 * np.sin(np.pi * s ** 0.75) ** 1.3, 48 * max(1 - s * 1.8, 0)

    def run(t):
        u = (t / pace) % 1.0
        a = TAU * u
        P = dict(rest)
        for s, off in (("l", 0.0), ("r", 0.5)):
            y, z, heel = run_foot((u + off) % 1.0)
            P["foot_" + s] = v(-0.012 if s == "l" else 0.012, y, z)
            P["heel_" + s] = heel
            P["footyaw_" + s] = 7.0 if s == "l" else -7.0
        fly = -np.cos(2 * (a - np.pi * ground))              # lowest in the middle of a stance, highest in the air
        swing = np.cos(a)
        P["hip"] = v(0.014 * np.sin(a + 0.3), -0.01, -0.085 + 0.032 * fly)
        P["pelvis"] = v(7, -7 * swing, 2.5 * np.sin(a))
        P["spine"] = v(9 + slouch * 0.5 - 1.5 * fly, 10 * swing, -2.5 * np.sin(a))
        P["head"] = v(-12 - slouch * 0.5 + 1.0 * fly, -2.5 * swing, 0)
        P["shrug_l"] = P["shrug_r"] = 3.0 - 2.0 * fly
        P.pop("hand_r")
        P["open_r"] = False
        S = rig.solve(dict(P, hand_r=hang(-1)))[2]
        tip = np.radians(27 + 4 * np.sin(2 * a - 0.8))
        P["grip_r"] = (S["upperarm_r"] + v(-0.055 - width, -0.285 + 0.025 * swing, -l1 * 0.90 + 0.012 * fly),
                       v(0.06, -np.sin(tip), np.cos(tip)), v(1, 0.12, 0))
        P["elbow_r"] = v(-0.35, 1.0, -0.25)
        w = -swing                                           # the free arm swings against the left leg
        P["hand_l"] = (S["upperarm_l"] + v(0.085 + width - 0.05 * max(w, 0), -0.09 - 0.25 * w, -0.37 + 0.09 * w + 0.05 * w * w),
                       v(-0.1, -0.75 - 0.2 * w, -0.55 + 0.5 * w), v(-1, 0.1, 0))
        P["elbow_l"] = v(0.55, 1.0, -0.25)
        return P

    return {"run": (pace * 3, run), "idle": (idle_t, idle), "sit": sitting(p, sit_t, seed), "walk": (cycle * 3, walk), "guard": (4.0, guard),
            **falls(p, stance)}


def sitting(p, T, seed):
    """On a log by the fire: forearms on the thighs, now and then the hands held out to the warmth."""
    R = p.body.head
    rig = A.Rig(p.body)
    l1 = np.linalg.norm(R["lowerarm_r"] - R["upperarm_r"])
    l2 = np.linalg.norm(R["hand_r"] - R["lowerarm_r"])
    seat = 0.40
    hip = v(0, -R["pelvis"][1], seat + 0.092 - R["thigh_l"][2])
    base = dict(hip=hip, pelvis=v(4, 0, 0), spine=v(30, 0, 0), head=v(-22, 0, 0), shrug_l=2.0, shrug_r=2.0,
                open_l=True, open_r=True, curl_l=1.4, curl_r=1.4)
    for s, sg in (("l", 1), ("r", -1)):
        a = R["foot_" + s]
        base["foot_" + s] = v(sg * 0.205 - a[0], -(0.43 if s == "l" else 0.38) - a[1], 0)
        base["footyaw_" + s] = sg * 17.0
        base["hand_" + s] = (v(sg * 0.1, -0.45, 0.55), v(0, -1, -0.5), v(-sg, 0, 0))
    _, _, pos = rig.solve(base)
    elbows = {s: pos["thigh_" + s] * 0.30 + pos["calf_" + s] * 0.70 + v(0.015 * sg, 0, 0.095) for s, sg in (("l", 1), ("r", -1))}

    def lean(s):
        ts = np.linspace(8, 55, 95)
        err = [abs(np.linalg.norm(rig.solve(dict(base, spine=v(x, 0, 0)))[2]["upperarm_" + s] - elbows[s]) - l1) for x in ts]
        return float(ts[int(np.argmin(err))])
    tilt = (lean("l") + lean("r")) / 2
    start = 3.2 + 0.5 * (seed % 3)

    def fn(t):
        t = t % T
        a = TAU * t / T
        br = np.sin(a * 3)
        # 0: resting on the thighs, 1: hands out to the fire
        warm = sstep(start, start + 1.1, t) * sstep(start + 4.1, start + 2.9, t)
        P = dict(base)
        spine = tilt + 0.8 * br + 3.0 * warm
        yaw = np.mean([np.interp((t + o) % T, np.array([0, 0.12, 0.24, 0.34, 0.70, 0.80, 0.90, 1.0]) * T,
                                 [0, 0, 24, 18, 0, -26, -22, 0]) for o in np.linspace(-0.5, 0.5, 9)])
        P["spine"] = v(spine, 0.1 * yaw, 0)
        P["head"] = v(-spine * 0.95 + 3 * np.sin(a * 2 + seed) + 4 * warm, yaw * (1 - 0.6 * warm), 0)
        P["shrug_l"] = P["shrug_r"] = 3.0 + br
        S = rig.solve(dict(base, spine=P["spine"]))[2]
        rub = np.sin((t - start) * 9.0) * sstep(start + 1.3, start + 1.8, t) * sstep(start + 3.0, start + 2.5, t)
        for s, sg in (("l", 1), ("r", -1)):
            E = elbows[s]
            # resting: the hands hang loose between the knees, nearly meeting
            w0 = E + norm(v(-sg * 0.60, -0.72, -0.22 + 0.02 * np.sin(a * 2 + sg))) * l2
            d0 = v(-sg * 0.42, -0.62, -0.66)
            n0 = v(-sg * 0.7, 0.45, -0.5)
            w1 = v(sg * 0.105, pos["calf_l"][1] - 0.12 + 0.012 * sg * rub, 0.70 + 0.006 * br)
            d1 = v(-sg * 0.14, -0.62, 0.72 + 0.05 * rub * sg)
            n1 = v(-sg * 0.14, -0.72, -0.62)
            w = w0 * (1 - warm) + w1 * warm + v(0, 0, 0.05 * np.sin(np.pi * warm))
            sh = S["upperarm_" + s]
            pole0 = E - (sh + w0) / 2
            pole1 = v(sg * 0.7, 0.15, -0.7)
            P["elbow_" + s] = norm(pole0) * (1 - warm) + norm(pole1) * warm
            P["hand_" + s] = (w, norm(d0) * (1 - warm) + norm(d1) * warm, norm(n0) * (1 - warm) + norm(n1) * warm)
        return P
    return (T, fn)


def searching(p, T, seed):
    """Down on one knee over a box whose upper edge is a foot from the ground, turning over what is in it. Now and then he
    stops and looks round."""
    R = p.body.head
    l1 = np.linalg.norm(R["lowerarm_r"] - R["upperarm_r"])
    base = dict(hip=v(0.01, 0.13, 0.405 - R["pelvis"][2]), pelvis=v(18, 0, 0), spine=v(30, 0, 0), head=v(-12, 0, 0), shrug_l=2.0, shrug_r=2.0,
                foot_l=v(0.05, -0.24, 0), foot_r=v(0.02, 0.60, 0.0), footyaw_l=10.0, footyaw_r=-6.0, heel_r=70.0,
                open_l=True, open_r=True, curl_l=1.5, curl_r=1.5, elbow_l=v(0.9, 0.5, 0.2), elbow_r=v(-0.9, 0.5, 0.2))
    up = lambda t: sstep(6.6, 7.5, t) * sstep(10.4, 9.5, t)

    def fn(t):
        t = t % T
        a, w = TAU * t / T, up(t)
        P = dict(base)
        br = np.sin(a * 4)
        yaw = np.mean([np.interp((t + o) % T, [0, 7.0, 7.9, 8.6, 9.3, 10.0, T], [0, 0, 52, 46, -48, 0, 0]) for o in np.linspace(-0.3, 0.3, 7)])
        busy = 1 - w
        P["spine"] = v(40 - 24 * w + 1.5 * np.sin(a * 5) * busy + 0.6 * br, (9 * np.sin(a * 3)) * busy + 0.25 * yaw, 3 * np.sin(a * 3 + 1) * busy)
        P["head"] = v(-2 - 32 * w + 5 * np.sin(a * 5 + 1) * busy, 0.75 * yaw + 7 * np.sin(a * 3 + 2) * busy, 0)
        P["shrug_l"] = P["shrug_r"] = 3.0 + br
        for s, sg, k in (("l", 1, 0.0), ("r", -1, 1.9)):
            # Into the box and out again, one after the other, and across it.
            dig = np.sin(a * 6 + k)
            at = v(sg * 0.13 + 0.055 * np.sin(a * 4 + k), -0.545 + 0.055 * np.sin(a * 5 + k * 2), 0.330 + 0.060 * dig + 0.02 * np.sin(a * 11 + k))
            rest = v(sg * 0.20, -0.44, 0.40)                 # on its edge, while he listens
            q = at * busy + rest * w
            P["hand_" + s] = (q, norm(v(-sg * 0.25, -0.75, -0.75 + 0.2 * dig * busy) * busy + v(-sg * 0.2, -1, -0.30) * w), norm(v(-sg * 0.75, 0.45, -0.45) * busy + v(-sg * 0.15, 0.2, -1) * w))
            P["curl_" + s] = 1.5 + 0.5 * dig * busy
        return P
    return (T, fn)


def falls(p, stance):
    body = Body(p)
    start = body.stand(stance)
    flat = lambda x, y: v(x, y, 0)

    def trunk(pitch, yaw=0.0, roll=0.0, spine=(0, 0, 0)):
        """The pelvis tipped by pitch (-90 lies on the back, 90 on the face), rolled about the body's length, turned."""
        return (A.rot((0, 0, 1), np.radians(yaw)) @ A.euler(pitch, 0, 0) @ A.rot((0, 0, 1), np.radians(roll)), spine)

    def stagger(**k):
        P = dict(stance)
        P.pop("grip_l")
        P.pop("grip_r")
        P.update(k)
        return body.stand(P, open_=False)

    # ------------------------------------------------ onto his back
    reel = stagger(hip=v(-0.02, 0.07, -0.10), pelvis=v(-6, -26, 3), spine=v(-17, -10, 7), head=v(-14, 30, 14),
                   grip_r=(v(-0.36, -0.12, 1.20), norm(v(-0.3, -0.4, 0.85)), v(1, 0.1, 0.1)),
                   hand_l=(v(0.40, -0.14, 1.12), v(0.4, -0.6, 0.2), v(0, 0, -1)), elbow_l=v(0.8, 0.4, -0.4))
    give = stagger(hip=v(-0.02, 0.20, -0.34), pelvis=v(-20, -16, 4), spine=v(-6, -6, 4), head=v(16, 14, 8),
                   hand_r=(v(-0.46, -0.10, 0.92), v(-0.5, -0.6, -0.4), v(0.4, 0, -1)),
                   hand_l=(v(0.44, -0.08, 0.90), v(0.5, -0.5, -0.5), v(-0.4, 0, -1)),
                   foot_l=v(0.07, -0.27, 0), foot_r=v(-0.09, 0.12, 0), elbow_r=v(-0.8, 0.5, -0.2), elbow_l=v(0.8, 0.5, -0.2))
    up = (0, 0, 1)
    seat = body.lying(trunk(-42, 4, 0, (14, 0, 0)), (14, 6, 4), {
        "arm_l": ((flat(0.8, 0.2), 0.42, (0.3, 1, 0)), (flat(0.4, -0.5), 0.50, (0, 0, 1)), ((0.5, -0.5, -0.3), (-0.3, 0, -1))),
        "arm_r": ((flat(-0.7, 0.5), 0.30, (-0.3, 1, 0)), (flat(-0.6, 0.1), 0.14, (0, 0, 1)), ((-0.6, 0.4, -0.3), (0, 0, -1))),
        "leg_l": ((flat(0.25, -1), 0.34, (0, -0.3, 1)), (flat(0.05, -1), 0.09, (0, -0.3, 1)), ((0.3, -0.6, 0.7), (0, 0.6, 0.6))),
        "leg_r": ((flat(-0.35, -1), 0.46, (-0.2, -0.3, 1)), (flat(0.05, -0.5), 0.10, (0, -0.3, 1)), ((-0.3, -0.9, 0.1), (0, 0, 1)))},
        (-0.02, 0.36), neck_fit=False)

    def back(arm_lift=0.0, knee=0.0, head=(-2, 34, 6), neck_fit=True, pitch=-90, spine=(2, 0, 3)):
        return body.lying(trunk(pitch, 7, 4, spine), head, {
            "arm_l": ((flat(0.90, -0.30), 0.06 + arm_lift, (0, 0, 1)), (flat(0.35, -0.95), 0.04 + arm_lift, (0, 0, 1)),
                      ((0.15, -1, 0.0), (0.25, 0, 1))),
            "arm_r": ((flat(-0.95, 0.20), 0.06 + arm_lift, (0, 0, -1)), (flat(-0.20, 1.0), 0.04 + arm_lift, (0, 0, -1)),
                      ((0.15, 1, 0.0), (0, -0.1, 1))),
            "leg_l": ((flat(0.16, -1), 0.09, (0.2, 0, 1)), (flat(0.20, -1), 0.07, (0.2, 0, 1)), ((0.75, -0.3, 0.6), (-0.4, 0.8, 0.3))),
            "leg_r": ((flat(-0.62, -0.80), 0.10 + knee, (-0.8, -0.3, 0.6)), (flat(0.42, -0.90), 0.08, (-0.8, -0.3, 0.6)),
                      ((-0.75, -0.5, 0.35), (0.2, 0.3, 1)))},
            (-0.03, 0.56), neck_fit=neck_fit, level=A.rot((0, 0, 1), np.radians(7)) @ v(1, 0, 0))
    hit = back(arm_lift=0.22, knee=0.22, head=(16, 14, 4), neck_fit=False, pitch=-86)
    down = back()
    settle = back(head=(0, 44, 9), spine=(3, 0, 4))

    fall_back = body.clip([(0.0, start, ""), (0.16, reel, "out"), (0.50, give, "in"), (0.78, seat, "in"),
                           (1.08, hit, "in"), (1.32, down, "out"), (1.55, settle, ""), (1.8, settle, "")], 1.8, "back")

    # ------------------------------------------------ onto his knees, then his face
    double = stagger(hip=v(0, 0.01, -0.15), pelvis=v(12, -14, 0), spine=v(32, -4, 0), head=v(18, 8, 4),
                     grip_r=(v(-0.22, -0.34, 0.82), norm(v(0.1, -0.85, 0.1)), v(1, 0.1, 0.1)),
                     hand_l=(v(0.10, -0.26, 0.96), v(-1, -0.2, 0), v(0, 1, 0)), elbow_l=v(0.8, 0.2, -0.4))

    def kneel(spine, head, hand_y, pelvis_z, pitch):
        return body.lying(trunk(pitch, -4, 0, spine), head, {
            "arm_l": ((flat(0.5, -0.1), 0.62, (0, 1, 0)), (flat(0.0, hand_y), 0.34, (0, 1, 0)), ((0.05, -0.2, -1), (-1, 0, 0))),
            "arm_r": ((flat(-0.6, 0.1), 0.62, (0, 1, 0)), (flat(-0.2, hand_y), 0.34, (0, 1, 0)), ((0, -0.3, -1), (1, 0, 0))),
            "leg_l": ((flat(0.18, -1), 0.07, (0, -1, 0.2)), (flat(0.02, 1), 0.08, (0, -0.2, -1)), ((0.1, 0.9, -0.45), (0, -0.45, -0.9))),
            "leg_r": ((flat(-0.34, -1), 0.07, (0, -1, 0.2)), (flat(-0.02, 1), 0.08, (0, -0.2, -1)), ((-0.25, 0.9, -0.4), (0, -0.4, -0.9)))},
            (0.0, -0.22), neck_fit=False, pelvis_z=pelvis_z)
    knees = kneel((14, 0, 0), (14, 4, 4), -0.6, 0.50, 6)
    slump = kneel((28, -4, 4), (30, 10, 8), -0.4, 0.45, 14)

    def face(arm_lift=0.0, head=(-10, 58, 6), neck_fit=True, pitch=88, roll=34):
        # rolled towards his left, so that he comes to rest on the right side and face
        return body.lying(trunk(pitch, -8, roll, (3, 6, 0)), head, {
            "arm_l": ((flat(0.75, -0.45), 0.10 + arm_lift, (0, 0, 1)), (flat(-0.25, -1.0), 0.05 + arm_lift, (0, 0, 1)),
                      ((-0.5, -0.85, -0.1), (0, 0, -1))),
            "arm_r": ((flat(-0.75, 0.55), 0.06 + arm_lift, (0, 0, -1)), (flat(-0.10, 1.0), 0.05 + arm_lift, (0, 0, -1)),
                      ((0.1, 1, 0.0), (0.2, 0, 1))),
            "leg_l": ((flat(0.55, 0.85), 0.14, (1, -0.3, 0.2)), (flat(-0.15, 1), 0.09, (1, -0.3, 0.2)), ((0.6, 0.6, -0.5), (0.3, -0.3, 0.9))),
            "leg_r": ((flat(-0.10, 1), 0.10, (0, -0.2, -1)), (flat(-0.06, 1), 0.07, (0, -0.2, -1)), ((-0.55, 0.75, -0.3), (0.5, 0, 0.8)))},
            (0.03, -0.66), neck_fit=neck_fit, level=A.rot((0, 0, 1), np.radians(-8)) @ v(1, 0, 0))
    smack = face(arm_lift=0.12, head=(-30, 30, 0), neck_fit=False, pitch=84, roll=20)
    prone = face()

    fall_front = body.clip([(0.0, start, ""), (0.22, double, "out"), (0.62, knees, "in"), (0.92, slump, "out"),
                            (1.38, smack, "in"), (1.62, prone, "out"), (1.9, prone, "")], 1.9, "front")
    for name, (dur, fn) in (("fall_back", fall_back), ("fall_front", fall_front)):
        D, hip, pos = fn(dur)["raw"]
        z = {k: body.lowest(D, pos, k) for k in body.groups}
        print(name, "lowest at the end", {k: round(float(x), 3) for k, x in z.items()}, "pelvis", np.round(pos["pelvis"], 2), "head", np.round(pos["head"], 2))
    return {"fall_back": fall_back, "fall_front": fall_front}


# ---------------------------------------------------------------- the men
def bandit(base, name, height, age, muscle, weight, details, skin_kw, iris, look, seed):
    p = Person(base, name, height, gender=1.0, age=age, muscle=muscle, weight=weight, size=2048,
               skin="young_caucasian_male" if age < 30 else "middleage_caucasian_male", details=details)
    p.lod1 = 2600
    p.grips["r"] = p.grips["l"] = GRIP
    waist = p.J["pelvis"][2] + 0.085
    scalp = lambda P: p.scalp_mask(P, front=0.076, temple=0.058)
    skin = p.skin_shader(scalp=scalp if look != "hood" else None, **skin_kw)

    def weathered(P, N, ao, uv):
        col, off = skin(P, N, ao, uv)
        # wind-burnt nose and cheeks; old smoke and dirt
        for c, r, k in (((0.045, p.eyes[0][0][1], p.eye_z - 0.038), 0.034, 0.8), ((-0.045, p.eyes[0][0][1], p.eye_z - 0.038), 0.034, 0.8), ((0, p.eyes[0][0][1] - 0.035, p.eye_z - 0.036), 0.020, 0.7)):
            col += (col * v(1.02, 0.87, 0.83) - col) * (k * sstep(r, r * 0.15, np.linalg.norm(P - v(*c), axis=1)))[:, None]
        smear = sstep(0.55, 0.74, B.fbm(P, 19, seed + 2))
        col = col * (1 - smear[:, None] * v(0.16, 0.20, 0.24))
        if look == "hood":                                    # the hood's shade on brow and cheeks
            zc, a, b = hood_opening(p)
            r = np.sqrt((P[:, 0] / a) ** 2 + ((P[:, 2] - zc) / b) ** 2)
            col *= (1 - 0.40 * sstep(0.62, 1.05, r) * (P[:, 2] > p.chin_z) * (P[:, 1] < p.head_j[1]))[:, None]
        return col, off

    if look == "hood":
        zc, a, b = hood_opening(p)
        hidden = lambda P: (np.abs(P[:, 0]) > 0.075) & (P[:, 2] > p.chin_z) | (P[:, 2] > zc + b + 0.006) | (P[:, 1] > p.head_j[1] + 0.02) & (P[:, 2] > p.neck[2])
    elif look == "cap":
        hidden = lambda P: P[:, 2] - p.eye_z > 0.10 - 0.035 * sstep(p.head_j[1] - 0.05, p.head_j[1] + 0.05, P[:, 1])
    else:
        hidden = None
    p.head_part(weathered, 2050 if look == "hood" else 2500, drop=hidden, low=0.06)
    head_high = next(x for x in p.parts if x.name == "head").high
    p.eye_parts(iris)
    p.hands_part(weathered, 1450, up=0.045)
    return p, skin, weathered, head_high, waist


def bandit_a(base):
    p, skin, weathered, head_high, waist = bandit(
        base, "bandit_a", 1.83, 42, 0.78, 0.86,
        [("head/head-square", 0.5), ("head/head-fat-incr", 0.2), ("nose/nose-scale-horiz-incr", 0.55), ("nose/nose-hump-incr", 0.55), ("nose/nose-scale-depth-incr", 0.15),
         ("chin/chin-width-incr", 0.45), ("chin/chin-bones-incr", 0.35), ("neck/neck-scale-horiz-incr", 0.75), ("neck/neck-scale-depth-incr", 0.35),
         ("eyebrows/eyebrows-trans-down", 0.3), ("mouth/mouth-scale-vert-decr", 0.2), ("cheek/*-cheek-bones-incr", 0.3)],
        dict(tone=(0.91, 0.76, 0.68), stubble=1.1, hair_col=(0.045, 0.035, 0.028), brow="eyebrow008", brow_col=(0.05, 0.04, 0.03), grime=0.85,
             lines=0.6, aged=("old_caucasian_male", 0.35)),
        (0.17, 0.11, 0.065), "hood", 601)
    hem, hem_j, boot_top = 0.64, waist - 0.215, 0.40
    wool = (0.135, 0.125, 0.108)
    thigh_patch = patches(p, [((0.11, 0.73), (0.045, 0.05), (0.21, 0.17, 0.11), -1)], wool)
    jh, jV, jW = jerkin(p, waist, hem_j, hem)
    high, Vl, W = tunic(p, waist, hem, p.ease(0.018, 0.018, 0.012, 0.011), wool, 603, seams(p, hem, thigh_patch), 950, keep=buried(jh.tree))
    p.hose(waist - 0.05, boot_top - 0.06, p.cloth((0.16, 0.135, 0.10), "poly_wool_herringbone", 0.16, 0.5, 0.9, 0.25, grime=1.0, seed=605), 650)
    tuck_hose(p, waist, hem)
    p.boots(boot_top, p.boot_shader((0.15, 0.10, 0.065), boot_top, 607), 560)
    boot_inside(p)
    belt(p, jh, (jV, jW), waist + 0.005, (0.085, 0.055, 0.035), pouch=True)
    pouch_knife(p, jh, (jV, jW), waist)
    hood_up(p, jh, (jV, jW), (0.135, 0.165, 0.125))

    dark, grey = (0.040, 0.032, 0.027), (0.45, 0.43, 0.40)
    frac = lambda P: 0.16 + 0.30 * sstep(0.035, 0.008, np.abs(P[:, 0])) * sstep(p.mouth[2], p.mouth[2] - 0.03, P[:, 2]) + 0.1 * sstep(0.04, 0.065, np.abs(P[:, 0]))
    bd = beard_shell(p, weathered, head_high, dark, grey, frac, 440, thick=0.013, droop=0.008)
    cards = H.Cards(p)
    beard_cards(p, cards, bd, 0.0100, 0.052, 0.022, 0.012)
    cards.part("cards", rigid="head")
    p.hair_atlas = lambda path: H.atlas(path, (0.025, 0.020, 0.017), (0.15, 0.12, 0.10), (0.46, 0.44, 0.40), 0.11)
    p.clips = clips(p, 9.0, 10.0, 1, slouch=1.0, width=0.025)
    return p


def bandit_b(base):
    p, skin, weathered, head_high, waist = bandit(
        base, "bandit_b", 1.76, 33, 0.55, 0.30,
        [("head/head-oval", 0.25), ("head/head-rectangular", 0.3), ("cheek/*-cheek-volume-decr", 0.75), ("cheek/*-cheek-bones-incr", 0.65), ("nose/nose-scale-vert-incr", 0.45),
         ("nose/nose-point-down", 0.25), ("nose/nose-scale-horiz-decr", 0.15), ("chin/chin-height-incr", 0.25), ("chin/chin-bones-incr", 0.25),
         ("mouth/mouth-scale-vert-decr", 0.35), ("eyebrows/eyebrows-trans-down", 0.15), ("forehead/forehead-scale-vert-incr", 0.1)],
        dict(tone=(0.93, 0.80, 0.72), stubble=1.15, hair_col=(0.085, 0.058, 0.038), brow="eyebrow008", brow_col=(0.085, 0.06, 0.04), grime=0.8,
             lines=0.35, aged=("old_caucasian_male", 0.2)),
        (0.22, 0.27, 0.27), "bare", 621)
    hem, boot_top = 0.67, 0.30
    ease = p.ease(0.022, 0.019, 0.012, 0.011)
    V, F = p.shell(ease, [G.loft(p.skirt_rings(waist + 0.02, hem - 0.05, 0.023, 0.048), True)])
    V, F = neck_cut(p, V, F)
    V, F = p.cut_wrists(V, F, 0.018)
    V, F = hem_cut(V, F, hem)
    V, F = G.largest_shell(V, F)
    V = folds(p, V, F, waist, hem, 623, 0.011)
    lift, stitched = quilting(p, hem, width=0.052, depth=0.0055)
    linen = (0.40, 0.355, 0.27)
    sewn = patches(p, [((0.092, p.neck[2] - 0.19), (0.048, 0.055), (0.21, 0.17, 0.11), -1), ((-0.07, waist - 0.17), (0.055, 0.050), (0.19, 0.18, 0.15), -1),
                       ((0.33, p.J["lowerarm_l"][2] + 0.01), (0.05, 0.06), (0.20, 0.145, 0.095), 1), ((-0.035, p.neck[2] - 0.27), (0.065, 0.055), (0.24, 0.22, 0.17), 1),
                       ((-0.345, p.J["lowerarm_r"][2] - 0.04), (0.045, 0.04), (0.26, 0.20, 0.13), -1)], linen)

    def old(P, N, col):
        col = stitched(P, N, col)
        col = sewn(P, N, col)
        col = stains(col, P, 625, 0.65, (0.52, 0.43, 0.32))
        burst = sstep(0.73, 0.78, B.fbm(P, 21, 627))             # split seams with the tow showing
        col += (v(0.50, 0.43, 0.30) - col) * (burst * 0.6 * (B.vnoise(P, (500, 500, 90), 628) > 0.45))[:, None]
        return col
    coat = p.cloth(linen, "rough_linen", 0.16, 0.7, 1.2, 0.22, height=lift, paint=old, grime=0.95, seed=629, stain=0.3)
    high = high_of(V, F)
    Vl, Fl = G.decimate(V, F, 2600)
    Vl, Fl, _ = G.rim(Vl, Fl, 0.010)
    W = skirt_weights(p, Vl, Fl, waist, hem)
    p.add("gambeson", Vl, Fl, high, coat, W, density=1.05, uv_angle=70)
    skirt_inside(p, Vl, Fl, W, waist, linen)
    p.hose(waist - 0.05, boot_top - 0.06, p.cloth((0.13, 0.135, 0.11), "poly_wool_herringbone", 0.16, 0.55, 0.9, 0.25, grime=1.0, seed=631), 660)
    tuck_hose(p, waist, hem)
    p.boots(boot_top, p.boot_shader((0.20, 0.135, 0.08), boot_top, 633), 580)
    boot_inside(p)
    belt(p, high, (Vl, W), waist, (0.10, 0.065, 0.04), pouch=False)
    pouch_knife(p, high, (Vl, W), waist)
    scarf(p, high, (Vl, W), (0.205, 0.125, 0.070))
    scalp_hair(p, lambda P: p.scalp_mask(P, front=0.076, temple=0.058), (0.085, 0.060, 0.040), weathered, head_high, 900, thick=0.0055)
    p.clips = clips(p, 10.0, 9.0, 2, slouch=3.0)
    return p


def bandit_c(base):
    p, skin, weathered, head_high, waist = bandit(
        base, "bandit_c", 1.72, 24, 0.52, 0.40,
        [("head/head-round", 0.25), ("head/head-oval", 0.3), ("nose/nose-point-up", 0.45), ("nose/nose-scale-horiz-incr", 0.15), ("chin/chin-width-decr", 0.3),
         ("chin/chin-height-decr", 0.2), ("mouth/mouth-scale-horiz-incr", 0.25), ("cheek/*-cheek-volume-decr", 0.25), ("forehead/forehead-scale-vert-decr", 0.15),
         ("eyes/*-eye-scale-decr", 0.1)],
        dict(tone=(0.97, 0.83, 0.75), stubble=0.3, hair_col=(0.27, 0.17, 0.085), brow="eyebrow001", brow_col=(0.22, 0.14, 0.07), grime=0.85),
        (0.20, 0.25, 0.30), "cap", 641)
    hem, boot_top = 0.62, 0.17
    rust = (0.33, 0.145, 0.078)
    sewn = patches(p, [((-0.09, p.neck[2] - 0.30), (0.038, 0.045), (0.21, 0.15, 0.09), -1), ((0.34, p.J["lowerarm_l"][2]), (0.05, 0.05), (0.24, 0.13, 0.08), 1),
                       ((0.08, 0.72), (0.05, 0.042), (0.22, 0.19, 0.13), 1)], rust)

    def worn(P, N, col):
        col = sewn(P, N, col)
        col = stains(col, P, 643, 0.6, (0.50, 0.45, 0.36))
        faded = sstep(0.42, 0.72, B.fbm(P, 5, 645))
        col += (col.mean(1, keepdims=True) * v(1.35, 0.98, 0.72) - col) * (faded * 0.45)[:, None]
        return col
    high, Vl, W = tunic(p, waist, hem, p.ease(0.019, 0.017, 0.011, 0.010), rust, 647, seams(p, hem, worn), 2250,
                        neck=(0.008, 0.33), v_neck=0.075)
    shirt(p)
    knee = p.J["calf_l"][2]
    hose_base = (0.215, 0.19, 0.145)

    def knees(P, N, col):
        col = patches(p, [((abs(p.J["calf_l"][0]) + 0.004, knee + 0.012), (0.042, 0.055), (0.13, 0.12, 0.10), -1),
                          ((-abs(p.J["calf_r"][0]) - 0.008, knee - 0.012), (0.038, 0.045), (0.27, 0.17, 0.09), -1)], hose_base)(P, N, col)
        return stains(col, P, 649, 0.6, (0.50, 0.43, 0.34))
    p.hose(waist - 0.05, boot_top - 0.06, p.cloth(hose_base, "poly_wool_herringbone", 0.16, 0.6, 1.0, 0.28, paint=knees, grime=1.0, seed=651), 800)
    tuck_hose(p, waist, hem)
    p.boots(boot_top, p.boot_shader((0.17, 0.115, 0.07), boot_top, 653), 560)
    boot_inside(p)
    rope_belt(p, high, (Vl, W), waist)
    felt_cap(p, (0.255, 0.185, 0.115))
    mask = lambda P: p.scalp_mask(P, front=0.092, temple=0.040, back=-0.065) * (P[:, 2] - p.eye_z < 0.072 - 0.038 * sstep(p.head_j[1] - 0.05, p.head_j[1] + 0.05, P[:, 1]))
    scalp_hair(p, mask, (0.24, 0.15, 0.075), weathered, head_high, 600, thick=0.009)
    p.clips = clips(p, 8.0, 8.0, 3, slouch=2.0)
    return p


def bandit_d(base):
    """The one at Bohdan's boxes: worn thin, in a tunic that was grey once."""
    p, skin, weathered, head_high, waist = bandit(
        base, "bandit_d", 1.75, 44, 0.48, 0.34,
        [("head/head-rectangular", 0.45), ("head/head-oval", 0.2), ("cheek/*-cheek-volume-decr", 0.6), ("cheek/*-cheek-bones-incr", 0.4), ("nose/nose-scale-vert-incr", 0.3),
         ("nose/nose-volume-incr", 0.4), ("nose/nose-hump-incr", 0.3), ("chin/chin-width-decr", 0.2), ("forehead/forehead-scale-vert-incr", 0.25), ("mouth/mouth-scale-vert-decr", 0.3),
         ("eyebrows/eyebrows-trans-down", 0.2), ("neck/neck-scale-horiz-decr", 0.2)],
        dict(tone=(0.90, 0.74, 0.65), stubble=1.2, hair_col=(0.15, 0.115, 0.085), brow="eyebrow006", brow_col=(0.13, 0.10, 0.075), grime=0.95,
             lines=0.7, aged=("old_caucasian_male", 0.45)),
        (0.24, 0.25, 0.20), "bare", 661)
    hem, boot_top = 0.66, 0.24
    wool = (0.185, 0.172, 0.150)
    sewn = patches(p, [((0.10, waist - 0.20), (0.055, 0.050), (0.13, 0.105, 0.075), -1), ((-0.08, p.neck[2] - 0.24), (0.045, 0.050), (0.235, 0.215, 0.17), -1),
                       ((-0.335, p.J["lowerarm_r"][2] + 0.01), (0.05, 0.055), (0.15, 0.10, 0.06), 1), ((0.05, 0.71), (0.042, 0.038), (0.24, 0.20, 0.14), 1)], wool)

    def worn(P, N, col):
        col = stains(sewn(P, N, col), P, 663, 0.65, (0.46, 0.39, 0.30))
        mud = sstep(hem + 0.22, hem - 0.02, P[:, 2] + 0.05 * (B.fbm(P, 9, 665) - 0.5))
        return col + (v(0.085, 0.066, 0.045) - col) * (mud * 0.55)[:, None]
    high, Vl, W = tunic(p, waist, hem, p.ease(0.020, 0.017, 0.012, 0.011), wool, 667, seams(p, hem, worn), 2300, neck=(0.010, 0.32), v_neck=0.065)
    shirt(p)
    hose_base = (0.115, 0.105, 0.092)
    knee = p.J["calf_l"][2]

    def knees(P, N, col):
        col = patches(p, [((abs(p.J["calf_l"][0]) + 0.004, knee + 0.010), (0.045, 0.055), (0.20, 0.15, 0.09), -1)], hose_base)(P, N, col)
        return stains(col, P, 669, 0.7, (0.40, 0.33, 0.24))
    p.hose(waist - 0.05, boot_top - 0.06, p.cloth(hose_base, "poly_wool_herringbone", 0.16, 0.6, 1.0, 0.28, paint=knees, grime=1.0, seed=671), 800)
    tuck_hose(p, waist, hem)
    p.boots(boot_top, p.boot_shader((0.145, 0.10, 0.065), boot_top, 673), 560)
    boot_inside(p)
    belt(p, high, (Vl, W), waist, (0.11, 0.075, 0.045), pouch=True)
    pouch_knife(p, high, (Vl, W), waist)

    dark, grey = (0.085, 0.064, 0.047), (0.36, 0.32, 0.27)
    scalp_hair(p, lambda P: p.scalp_mask(P, front=0.089, temple=0.050), dark, weathered, head_high, 900, thick=0.0075)
    frac = lambda P: 0.22 + 0.25 * sstep(0.035, 0.008, np.abs(P[:, 0])) * sstep(p.mouth[2], p.mouth[2] - 0.03, P[:, 2])
    bd = beard_shell(p, weathered, head_high, dark, grey, frac, 420, thick=0.009, droop=0.005)
    cards = H.Cards(p)
    beard_cards(p, cards, bd, 0.0100, 0.036, 0.016, 0.011)
    cards.part("cards", rigid="head")
    p.hair_atlas = lambda path: H.atlas(path, (0.050, 0.038, 0.028), (0.21, 0.165, 0.125), (0.40, 0.355, 0.30), 0.08)
    p.clips = clips(p, 9.0, 9.0, 4, slouch=2.5)
    del p.clips["sit"]
    p.clips["search"] = searching(p, 11.0, 4)
    return p
