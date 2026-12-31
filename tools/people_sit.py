"""The inn's regulars, who sit: a carter with his mug, a widow with her bread, and an old man with a stick by the fire.

They are dressed standing, like everybody, except for what lies on the lap: that is modelled as it falls when
they sit, baked like that, and then taken back through the skin weights to the standing rest pose.
Origin on the floor under the middle of the seat; in Blender they face -Y."""
import numpy as np
from mathutils import Vector
import people_mh as MH
import people_geo as G
import people_bake as B
import people_anim as A
import people_hair as H
from people_wear import Person, Part, high_of, box, roll, DIRT
from people_cast import v, TAU, garment, belt, folds, neck_cut, hem_cut, seams, coif_paint, chin_strap, wimple, opening
from people_folk import (mix, surface, soften_corners, scalp_hair, beard_shell, scalp_cards, beard_cards, brow_cards)

norm, sstep = G.norm, G.sstep
SEAT, TABLE = 0.46, 0.75


class Sit:
    """The sitting pose of one person and the arithmetic of their arms."""

    def __init__(self, p, spine=14.0, pelvis=-4.0, hip_y=0.035, feet=(0.13, -0.385), thigh_r=0.085):
        self.p = p
        self.rig = A.Rig(p.body)
        self.rig.grips = p.grips
        R = self.R = p.body.head
        self.l1 = np.linalg.norm(R["lowerarm_r"] - R["upperarm_r"])
        self.l2 = np.linalg.norm(R["hand_r"] - R["lowerarm_r"])
        hip = v(0, hip_y - R["thigh_l"][1], SEAT + thigh_r - R["thigh_l"][2])
        self.base = dict(hip=hip, pelvis=v(pelvis, 0, 0), spine=v(spine, 0, 0), head=v(-spine * 0.5, 0, 0),
                         shrug_l=0.0, shrug_r=0.0)
        for s, sg in (("l", 1), ("r", -1)):
            a = R["foot_" + s]
            self.base["foot_" + s] = v(sg * feet[0] - a[0], feet[1] - a[1], 0)
            self.base["footyaw_" + s] = sg * 12.0
            self.base["hand_" + s] = (v(sg * 0.2, -0.3, 0.7), v(0, -1, -0.2), v(0, 0, -1))
        self.D, _, self.pos = self.rig.solve(self.base)

    def look(self, spine, head=0.0):
        P = dict(self.base, spine=v(spine, 0, 0), head=v(head, 0, 0))
        D, _, pos = self.rig.solve(P)
        return D, pos

    def shoulder(self, spine, s):
        return self.look(spine)[1]["upperarm_" + s]

    def lean_for(self, s, elbow):
        """How far to lean so that the elbow comes to rest on `elbow`."""
        ts = np.linspace(-5, 45, 101)
        d = [abs(np.linalg.norm(self.shoulder(t, s) - elbow) - self.l1) for t in ts]
        return float(ts[int(np.argmin(d))])

    def mouth(self, spine, head):
        D, pos = self.look(spine, head)
        return pos["head"] + D["head"] @ (self.p.mouth - self.R["head"])

    def orient(self, s, d, pal, radius):
        hand = self.rig.hands[s]
        c0, u0 = hand.grip(radius)
        Dh = A.frame(d, pal) @ A.frame(u0, hand.n).T
        return Dh @ (c0 - hand.wrist)                       # wrist -> middle of what is held

    def along(self, s, elbow, aim):
        """The wrist, one forearm from the elbow towards `aim`."""
        return elbow + norm(np.asarray(aim) - elbow) * self.l2

    def pole(self, spine, s, elbow, wrist):
        S = self.shoulder(spine, s)
        return np.asarray(elbow) - (S + wrist) / 2

    def wrist_for(self, s, elbow, height, x, d, pal, radius):
        """Where the held thing stands on the table: at this height and x, as far out as the forearm reaches."""
        off = self.orient(s, d, pal, radius)
        best = min(np.linspace(-0.75, elbow[1], 300),
                   key=lambda y: abs(np.linalg.norm(v(x, y, height) - off - elbow) - self.l2))
        return v(x, best, height) - off

    def finish(self, P, elbows):
        """Keys carry wrists and reaches (w_r, re_r); this keeps the elbow where it rests while the forearm swings."""
        out = {k: val for k, val in P.items() if not k.startswith(("w_", "d_", "n_", "g_", "re_"))}
        for s in "lr":
            if "w_" + s not in P:
                continue
            E = elbows[s]
            w = E + norm(P["w_" + s] - E) * float(P["re_" + s])
            d, n = norm(P["d_" + s]), norm(P["n_" + s])
            S = self.look_from(out, s)
            out["elbow_" + s] = E - (S + w) / 2
            out.pop("hand_" + s, None)
            if float(P["g_" + s]) > 0.5:                      # a gripping hand: d is the held thing's axis
                out["grip_" + s] = (w + self.orient(s, d, n, self.p.grips[s]), d, n)
            else:
                out["hand_" + s] = (w, d, n)
        return out

    def look_from(self, P, s):
        Q = dict(P)
        for k in "lr":
            Q.setdefault("hand_" + k, self.base["hand_" + k])
        return self.rig.solve(Q)[2]["upperarm_" + s]

    def arm(self, s, wrist, d, n, elbow, grip=False):
        return {"w_" + s: wrist, "d_" + s: d, "n_" + s: n, "g_" + s: float(grip),
                "re_" + s: np.linalg.norm(wrist - elbow)}


# ---------------------------------------------------------------- what lies on the lap
def unpose(sit, V, W, N=None):
    """Rest positions (and normals) of points given as they are in the sitting pose."""
    p, D, pos, R = sit.p, sit.D, sit.pos, sit.R
    bones = p.body.bones
    M = np.zeros((len(V), 3, 3))
    t = np.zeros((len(V), 3))
    for j, b in enumerate(bones):
        if not W[:, j].any():
            continue
        M += W[:, j, None, None] * D[b]
        t += W[:, j, None] * (pos[b] - D[b] @ R[b])
    Mi = np.linalg.inv(M)
    out = np.einsum("nij,nj->ni", Mi, V - t)
    if N is None:
        return out
    return out, norm(np.einsum("nij,nj->ni", Mi, N))


def seated_part(sit, name, V, F, high, shader, W, density=1.0, uv_angle=70):
    rest, N = unpose(sit, V, W, G.vnormals(V, G.tris_of(F)))
    x = sit.p.add(name, V, F, high, shader, W, density=density, uv_angle=uv_angle)
    x.rest, x.N = rest, N
    return x


def lap_weights(sit, V, waist_z, long_):
    p, pos = sit.p, sit.pos
    b = p.body.bones
    hip, knee = pos["thigh_l"], pos["calf_l"]
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    wp = np.maximum(sstep(hip[1] - 0.14, hip[1] + 0.01, y), sstep(waist_z - 0.10, waist_z, z))
    wc = sstep(knee[2] + 0.04, knee[2] - 0.14, z) * sstep(knee[1] + 0.14, knee[1] + 0.06, y) if long_ else 0 * x
    wc = wc * (1 - wp)
    left = sstep(-0.09, 0.09, x)
    W = np.zeros((len(V), len(b)), np.float32)
    W[:, b.index("pelvis")] = wp
    for s, k in (("l", left), ("r", 1 - left)):
        W[:, b.index("thigh_" + s)] = (1 - wp - wc) * k
        W[:, b.index("calf_" + s)] = wc * k
    return W / W.sum(1, keepdims=True)


def lap(sit, name, shader, waist_rest, hem=None, end=0.78, ease=0.014, ntri=1500, seed=5, flare=0.0):
    """Cloth from the waist over the thighs: a short tunic ending `end` of the way to the knee, or with `hem`
    given, a coat or skirt that falls from the knees to that height."""
    p, pos = sit.p, sit.pos
    waist = pos["pelvis"][2] + (waist_rest - sit.R["pelvis"][2])
    hl, hr, kl, kr = pos["thigh_l"], pos["thigh_r"], pos["calf_l"], pos["calf_r"]
    V0 = p.V[:p.base.NBODY]
    arm = p.body.bw("upperarm", "lowerarm", "hand", "index", "middle", "ring", "pinky", "thumb")[:p.base.NBODY]
    band = V0[(np.abs(V0[:, 2] - waist_rest) < 0.05) & (arm < 0.3)]
    wx = np.abs(band[:, 0]).max() + ease
    y0, y1 = band[:, 1].min(), band[:, 1].max()
    cy = (y0 + y1) / 2 - p.cy + pos["pelvis"][1]
    wy = (y1 - y0) / 2 + ease
    th_r = np.abs(V0[(np.abs(V0[:, 2] - (p.J["thigh_l"][2] - 0.12)) < 0.02) & (V0[:, 0] > 0) & (arm < 0.3), 0]).max() / 2
    r0, r1 = th_r + ease + 0.006, th_r * 0.70 + ease

    def ring(z, c_y, rx, ry, n=36):
        t = np.linspace(0, TAU, n, endpoint=False)
        return np.column_stack([rx * np.sin(t), c_y - ry * np.cos(t), np.full(n, z)])

    solids = [G.loft([ring(SEAT + 0.015, cy + 0.01, wx + 0.014, wy + 0.012), ring(SEAT + 0.07, cy + 0.008, wx + 0.012, wy + 0.01),
                      ring((SEAT + waist) / 2 + 0.03, cy, wx, wy), ring(waist + 0.07, cy, wx - 0.006, wy - 0.004)], True)]
    for h, k in ((hl, kl), (hr, kr)):
        solids.append(G.tube([h, h * 0.5 + k * 0.5, k], [r0, (r0 + r1) / 2, r1], 18, ref=(1, 0, 0)))
    mid_h, mid_k = (hl + hr) / 2, (kl + kr) / 2
    sag = v(0, 0, -0.012 if hem is None else 0.0)
    solids.append(G.tube([mid_h + v(0, 0, 0.012), mid_h * 0.5 + mid_k * 0.5 + v(0, 0, 0.012) + sag, mid_k + v(0, 0.03, 0.006)],
                         [(abs(hl[0]) + 0.01, r0 * 0.72), (abs(kl[0] + hl[0]) / 2 + 0.01, r0 * 0.6),
                          (abs(kl[0]) + 0.015, r1 * 0.66)], 18, ref=(1, 0, 0)))
    if hem is not None:
        kx = abs(kl[0]) + r1
        rows = []
        for t in np.linspace(0, 1, 6):
            z = kl[2] + 0.012 + (hem - 0.04 - kl[2]) * t
            rows.append(ring(z, mid_k[1] + 0.028 - 0.03 * t, kx + 0.006 + flare * t, r1 + 0.018 + flare * t * 0.7))
        solids.append(G.loft(rows[::-1], True))
    V, F = G.remesh(*G.join(*solids), 0.008)
    V = G.smooth(V, F, 10, 0.55)

    x, y, z = V[:, 0].copy(), V[:, 1].copy(), V[:, 2].copy()
    N = G.vnormals(V, G.tris_of(F))
    n1, n2 = G.fbm(V, 7, seed), G.fbm(V, 15, seed + 1)
    d = n1 * 0.006 + n2 * 0.002
    sharp = lambda s: np.sign(s) * np.abs(s) ** 0.6
    along = sstep(cy - 0.02, cy - 0.12, y) * sstep(kl[2] - 0.10, kl[2], z)
    d += sharp(np.sin((y + np.abs(x) * 0.9) * 95 + n1 * 5)) * 0.006 * np.exp(-((y - cy + 0.11) / 0.09) ** 2) * sstep(SEAT + 0.04, SEAT + 0.1, z)
    d += sharp(np.sin(x * 62 + n1 * 4)) * 0.004 * along
    if hem is not None:
        down = sstep(kl[2] - 0.02, kl[2] - 0.2, z)
        th = np.arctan2(x, -(y - mid_k[1]))
        d += down * 0.013 * np.sin(th * 11 + G.fbm(V, 3, seed + 2) * 5) * sstep(kl[2], hem, z)
    V = V + N * d[:, None]

    V, F = G.cut(V, F, (0, 0, waist + 0.035), (0, 0, 1))
    if hem is not None:
        V, F = G.cut(V, F, (0, 0, hem), (0, 0, -1), near=lambda c: c[:, 2] < hem + 0.1)
    else:
        cut_y = hl[1] + (kl[1] - hl[1]) * end
        V, F = G.cut(V, F, (0, cut_y, 0), (0, -1, 0), near=lambda c: c[:, 1] < cut_y + 0.08)
    over = V[:, 1] > -0.19                                  # it lies on the seat, not through it
    V[over, 2] = np.maximum(V[over, 2], SEAT + 0.004)
    N = G.vnormals(V, G.tris_of(F))
    hidden = [bool(V[f, 2].mean() < SEAT + 0.012 and V[f, 1].mean() > -0.165 and N[f, 2].mean() < -0.8) for f in F]
    V, F = G.keep_faces(V, F, [not h for h in hidden])
    V, F = G.largest_shell(V, F)
    high = high_of(V, F)
    Vl, Fl = G.decimate(V, F, ntri)
    Vl, Fl, _ = G.rim(Vl, Fl, 0.007)
    W = lap_weights(sit, Vl, waist, hem is not None)
    seated_part(sit, name, Vl, Fl, high, shader, W)
    return high, Vl, W, waist


def sash(sit, name, high, z, shader, height=0.045, off=0.008):
    """A belt round the waist of the lap cloth (modelled sitting)."""
    p = sit.p
    hit = high.tree.ray_cast(Vector((0, -1, z)), Vector((0, 1, 0)), 2)[0]
    back = high.tree.ray_cast(Vector((0, 1, z)), Vector((0, -1, 0)), 2)[0]
    c = v(0, (hit.y + back.y) / 2)
    n = 30
    rows = []
    for dz, dr in ((-height / 2, -0.006), (-height * 0.4, 0.001), (height * 0.4, 0.001), (height / 2, -0.006)):
        row = []
        for t in np.linspace(0, TAU, n, endpoint=False):
            d = v(np.sin(t), -np.cos(t), 0)
            h = high.tree.ray_cast(Vector((c[0], c[1], z - 0.008)), Vector(d), 0.6)
            r = h[3] if h[0] is not None else 0.16
            row.append(v(c[0], c[1], z + dz) + d * (r + off + dr))
        rows.append(np.array(row))
    V, F = G.loft(rows, False)
    W = lap_weights(sit, V, z + 0.03, False)
    seated_part(sit, name, V, F, high_of(V, F), shader, W, density=1.2)
    return (rows[1] + rows[2]) / 2


def upper(p, name, shader_args, hem, ease, sleeve, tris, bust=False, neck=(0.012, 0.3), v_neck=0.0, seed=3, **kw):
    """The body of a tunic or kirtle, to a little below the waist (the lap covers the rest)."""
    extra = []
    if bust:
        extra.append(G.loft(p.skirt_rings(p.neck[2] - 0.135, hem + 0.06, 0.0, 0.0, steps=7), True))
    V, F = p.shell(ease, extra)
    V, F = neck_cut(p, V, F, *neck)
    if v_neck:
        N = G.vnormals(V, G.tris_of(F))
        top = p.neck[2] + neck[0] - 0.3 * (V[:, 1] - p.neck[1])
        drop = v_neck * sstep(0.032, 0.0, np.abs(V[:, 0]))
        V, F = G.keep_faces(V, F, [not (V[f, 1].mean() < p.neck[1] - 0.03 and abs(V[f, 0].mean()) < 0.04
                                        and V[f, 2].mean() > top[f].mean() - drop[f].mean()) for f in F])
    V, F = p.cut_wrists(V, F, sleeve)
    V, F = hem_cut(V, F, hem, 0.3)
    V, F = G.largest_shell(V, F)
    waist = hem + 0.07
    V = folds(p, V, F, waist, hem, seed, 0.004, amp=1.25)
    sh = p.cloth(*shader_args, **kw)
    high = high_of(V, F)
    Vl, Fl = G.decimate(V, F, tris)
    Vl, Fl, _ = G.rim(Vl, Fl, 0.008)
    W = p.cloth_weights(Vl, Fl)
    p.add(name, Vl, Fl, high, sh, W, density=1.0, uv_angle=70)
    return high, Vl, W, sh


def cuffs(p, high, W_src, back, shader, swell=0.009, length=0.045):
    Vl, W = W_src
    for s in "lr":
        w, e = p.J["hand_" + s], p.J["lowerarm_" + s]
        ax = norm(w - e)
        roll(p, "cuff_" + s, high, w - ax * back, ax, shader, (W, Vl), n=10, length=length, swell=swell)


def legs(p, hose_color, boot_color, boot_top=0.36, seed=4, tris=380, boot_tris=520):
    hose = p.cloth(hose_color, "poly_wool_herringbone", 0.16, 0.5, 0.8, 0.22, grime=0.9, seed=seed)
    p.hose(p.J["calf_l"][2] + 0.17, boot_top - 0.06, hose, tris)
    p.boots(boot_top, p.boot_shader(boot_color, boot_top, seed + 2), boot_tris)


# ---------------------------------------------------------------- things
def turned(c, u, profile, n=12):
    """A thing turned on a lathe round the axis u at c: profile of (along, radius)."""
    x, y, a = G.frame(u, (0, -1, 0))
    rows = [np.array([c + a * s + (x * np.cos(t) + y * np.sin(t)) * r for t in np.linspace(0, TAU, n, endpoint=False)])
            for s, r in profile]
    return G.loft(rows, False)


def outward(V, F, mid):
    V = np.asarray(V)
    return [f if np.dot(np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]), V[f].mean(0) - mid) >= 0 else f[::-1] for f in F]


def mug(p, radius=0.040):
    """A staved wooden mug with two willow hoops, held round its middle."""
    hand = A.Hand(p.J, "r")
    c, u = hand.grip(radius)
    V, F = turned(c, u, ((-0.052, 0.004), (-0.055, radius * 0.9), (-0.05, radius), (0.0, radius * 0.99),
                         (0.058, radius * 0.96), (0.062, radius * 0.90), (0.056, radius * 0.83), (0.042, radius * 0.82),
                         (0.042, 0.003)), 14)

    def paint(P, N, col):
        d = P - c
        h = d @ u
        rad = d - np.outer(h, u)
        a = np.arctan2(rad @ np.cross(u, v(0, 0, 1) if abs(u[2]) < 0.9 else v(1, 0, 0)), rad @ norm(np.cross(u, np.cross(u, v(1, 0, 0)))))
        col = col * (1 - 0.45 * ((a * 11 / TAU) % 1 < 0.06))[:, None]
        r = np.linalg.norm(rad, axis=1)
        ale = (h > 0.035) & (h < 0.047) & (r < radius * 0.83)
        col[ale] = v(0.20, 0.10, 0.03) * (0.8 + 0.5 * B.vnoise(P, 500, 3))[ale, None]
        froth = ale & (r > radius * 0.55) & (B.vnoise(P, 260, 4) > 0.45)
        col[froth] = v(0.55, 0.43, 0.25)
        return col
    wood = p.cloth((0.30, 0.19, 0.10), "oak_veneer_01", 0.25, 0.9, 0.9, 0.2, grime=0, seed=13, stain=0.3, paint=paint)
    p.gear("mug", [(V, F)], wood, bone="hand_r", density=1.8)
    band = p.cloth((0.14, 0.095, 0.055), "oak_veneer_01", 0.1, 0.8, 0.8, 0.2, grime=0, seed=17)
    hoops = []
    for h in (-0.035, 0.040):
        ring = G.ring(c + u * h, u, radius * 1.0, radius * 1.0, 14, (0, -1, 0))
        hoops.append(G.closed_tube(ring, 0.0032, 4))
    p.gear("hoops", hoops, band, bone="hand_r", density=1.0)
    p.grips["r"] = radius
    return c, u


def lumpy(V, F, amount, freq, seed):
    N = G.vnormals(np.asarray(V), G.tris_of(F))
    return np.asarray(V) + N * (G.fbm(np.asarray(V), freq, seed) * amount)[:, None], F


def bread_paint(centre):
    def paint(P, N, col):
        crust = sstep(-0.2, 0.5, N[:, 2] + (B.fbm(P, 60, 5) - 0.5) * 0.8)
        col = col * (0.75 + 0.6 * B.fbm(P, 90, 6))[:, None]
        mix(col, v(0.66, 0.53, 0.33) * (0.8 + 0.4 * B.vnoise(P, 420, 7))[:, None], 1 - crust)
        flour = sstep(0.62, 0.8, B.fbm(P, 130, 8)) * crust
        mix(col, v(0.60, 0.50, 0.34), flour * 0.6)
        return col
    return paint


# ---------------------------------------------------------------- head gear
def flatten_ears(p):
    """Lays the ears flat to the skull, as a tied coif does."""
    z = p.V[:, 2] - p.eye_z
    head = np.zeros(len(p.V), bool)
    head[:p.base.NBODY] = p.body.bw("head")[:p.base.NBODY] > 0.5
    skull = np.abs(p.V[head & (np.abs(z - 0.045) < 0.008), 0]).max() - 0.001
    ear = head & (z > -0.075) & (z < 0.045)
    p.V[ear, 0] = np.clip(p.V[ear, 0], -skull, skull)


def head_oval(p, z, ease=0.0):
    V = p.V[:p.base.NBODY]
    head = p.body.bw("head")[:p.base.NBODY]
    m = (np.abs(V[:, 2] - z) < 0.008) & (head > 0.5) & (np.abs(V[:, 0]) < 0.085)
    x = np.abs(V[m, 0]).max()
    y0, y1 = V[m, 1].min(), V[m, 1].max()
    return (y0 + y1) / 2, x + ease, (y1 - y0) / 2 + ease


def felt_hat(p, color, ntri=800):
    """A round-crowned felt hat with a turned-down brim, set a little back."""
    z0 = p.eye_z + 0.060
    cy, rx, ry = head_oval(p, p.eye_z + 0.070, 0.017)
    height = p.top - z0 + 0.030
    n = 26
    t = np.linspace(0, TAU, n, endpoint=False)

    def ring(k, z, tip=0.0):
        V = np.column_stack([rx * k * np.sin(t), cy - ry * k * np.cos(t), np.full(n, z)])
        V[:, 2] += 0.045 * np.cos(t) * tip + 0.004 * np.sin(t * 3 + z * 40)
        return V

    brim = [ring(1.62, z0 - 0.010, 0.4), ring(1.42, z0 + 0.000, 0.4), ring(1.22, z0 + 0.010, 0.4), ring(1.04, z0 + 0.012, 0.4)]
    brim[0][:, 2] += 0.008 * np.sin(t * 2 + 1.3)
    crown = [ring(1.03, z0 + 0.030, 0.4), ring(1.00, z0 + height * 0.52, 0.3), ring(0.86, z0 + height * 0.84, 0.2),
             ring(0.55, z0 + height, 0.1), ring(0.2, z0 + height * 1.03)]
    V, F = G.loft(brim + crown, False)
    F.append([len(V) - n + i for i in range(n)])
    mid = v(0, cy, z0 - 0.3)
    F = outward(V, F, mid)
    under = [r - v(0, 0, 0.007) for r in brim]
    Vu, Fu = G.loft(under, False)
    Fu = [f[::-1] for f in outward(Vu, Fu, mid)]
    edge = G.closed_tube(brim[0] - v(0, 0, 0.0035), 0.0045, 4)
    band = G.closed_tube(ring(1.06, z0 + 0.028, 0.4), 0.006, 4)
    felt = p.cloth(color, "wool_boucle", 0.05, 0.22, 0.5, 0.22, grime=0.0, seed=81, stain=0.3,
                   paint=lambda P, N, col: col * (1 - 0.3 * sstep(0.02, 0.0, np.abs(P[:, 2] - z0 - 0.042)))[:, None])
    dark = p.cloth((0.10, 0.065, 0.04), "brown_leather", 0.1, 0.5, 0.6, 0.2, grime=0, seed=83)
    for name, (vv, ff) in (("hat", (V, F)), ("hatunder", (Vu, Fu)), ("hatedge", edge)):
        p.add(name, vv, ff, high_of(vv, ff), felt, p.rigid(len(vv), "head"), density=1.1)
    p.add("hatband", band[0], band[1], high_of(*band), dark, p.rigid(len(band[0]), "head"))
    return z0


def hood_down(p, over, W_src, color):
    """A hood pushed back: a roll of wool round the neck over the shoulders, its tail down the back."""
    Vs, Ws = W_src
    axis = v(0, p.neck[1] + 0.01, 0)
    n, rows = 34, 7
    V = np.zeros((rows, n, 3))
    for j, t in enumerate(np.linspace(0, TAU, n, endpoint=False)):
        d = v(np.sin(t), -np.cos(t), 0)
        back = max(-np.cos(t), 0)
        side = abs(np.sin(t))
        r0, r1 = 0.072 + 0.01 * back, 0.135 + 0.03 * side + 0.05 * back
        for i in range(rows):
            f = i / (rows - 1)
            r = r0 + (r1 - r0) * f
            q = axis + d * r
            hit = over.tree.ray_cast(Vector((q[0], q[1], p.neck[2] + 0.16)), Vector((0, 0, -1)), 0.6)[0]
            z = hit.z if hit is not None else p.neck[2] - 0.08
            z = min(z, p.neck[2] + 0.035)
            puff = np.sin(np.pi * min(f * 1.15, 1.0)) * (0.022 + 0.03 * back)
            fold = 0.0045 * np.sin(f * 10 + t * 3) + 0.0022 * np.sin(t * 9)
            V[i, j] = (q[0], q[1], z + 0.006 + puff + fold * (f > 0.1))
    F = []
    for i in range(rows - 1):
        for j in range(n):
            k = (j + 1) % n
            F.append([i * n + j, (i + 1) * n + j, (i + 1) * n + k, i * n + k])
    V = V.reshape(-1, 3)
    if np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]])[2] < 0:
        F = [f[::-1] for f in F]
    sh = p.cloth(color, "wool_boucle", 0.22, 0.25, 0.8, 0.2, grime=0.2, seed=85, stain=0.25,
                 paint=lambda P, N, col: col * (1 - 0.3 * sstep(0.004, 0.001, np.abs(P[:, 0])) * (P[:, 1] > p.neck[1]))[:, None])
    Vr, Fr, _ = G.rim(V, F, 0.006, 0.003)
    p.add("hood", Vr, Fr, high_of(V, F), sh, G.transfer_weights(Vs, Ws, Vr), density=1.1)
    tail = []
    for k, (dz, w) in enumerate(((0.01, 0.085), (-0.07, 0.07), (-0.15, 0.04), (-0.23, 0.008))):
        row = []
        for u in np.linspace(-1, 1, 7):
            x, z = u * w, p.neck[2] - 0.075 + dz
            hit = over.tree.ray_cast(Vector((x, 1.0, z)), Vector((0, -1, 0)), 2)[0]
            y = (hit.y if hit is not None else p.neck[1] + 0.11) + 0.014 + 0.012 * (1 - u * u) * (1 - k / 3)
            row.append(v(x, y, z))
        tail.append(np.array(row))
    V, F = G.loft(tail, False, closed=False)
    if np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]])[1] < 0:
        F = [f[::-1] for f in F]
    Vr, Fr, _ = G.rim(V, F, 0.005, 0.002)
    p.add("hoodtail", Vr, Fr, high_of(V, F), sh, G.transfer_weights(Vs, Ws, Vr), density=1.0)


def veil(p, wimple_high, color, ntri=440):
    """A linen veil over the wimple, from above the brow down to the shoulders behind."""
    V, F = wimple_high.V, [list(t) for t in wimple_high.T]
    zc = p.eye_z
    N = G.vnormals(V, G.tris_of(F))
    hy = p.head_j[1]

    def value(P):
        front = sstep(0.01, -0.05, P[:, 1] - hy)                 # how far forward
        side = np.abs(P[:, 0])
        brow = P[:, 2] - (p.eye_z + 0.070 - 1.7 * side ** 2 / 0.1 * 0.55)
        low = P[:, 2] - (p.neck[2] - 0.075 + 0.04 * np.abs(P[:, 0]) / 0.1)
        return np.where(P[:, 1] < hy - 0.005, np.minimum(brow, low), np.minimum(low, P[:, 1] - hy + 0.06 + (P[:, 2] - zc) * 0.2))

    th = np.arctan2(V[:, 0], -(V[:, 1] - hy))
    hang = sstep(p.eye_z, p.neck[2] - 0.05, V[:, 2])
    out = 0.0135 + 0.012 * hang + 0.006 * np.sin(th * 11 + G.fbm(V, 6, 9) * 4) * hang + G.fbm(V, 14, 10) * 0.0025
    V2 = G.smooth(V + N * out[:, None], F, 10, 0.6)
    V2 = G.clearance(V2, wimple_high.tree, 0.0115)
    V2, F2 = G.iso_clip(V2, F, value(V))
    V2, F2 = G.largest_shell(V2, F2)
    high = high_of(V2, F2)
    Vl, Fl = G.decimate(V2, F2, ntri)
    Vl, Fl, _ = G.rim(Vl, Fl, 0.0045, 0.002)
    sh = p.cloth(color, "rough_linen", 0.12, 0.4, 0.9, 0.08, grime=0.0, seed=87, stain=0.08,
                 paint=lambda P, N_, col: col * (1 - 0.18 * sstep(0.003, 0.001, np.abs(value(P) - 0.012)))[:, None])
    p.add("veil", Vl, Fl, high, sh, p.weights(Vl, Fl, 4), density=1.3)


# ---------------------------------------------------------------- the carter
def carter(base):
    p = Person(base, "carter", 1.76, gender=1.0, age=41, muscle=0.75, weight=0.80, size=2048,
               skin="middleage_caucasian_male",
               details=[("head/head-round", 0.5), ("nose/nose-scale-horiz-incr", 0.7), ("nose/nose-volume-incr", 0.5),
                        ("chin/chin-width-incr", 0.35), ("neck/neck-scale-horiz-incr", 0.7), ("neck/neck-scale-depth-incr", 0.4),
                        ("cheek/*-cheek-volume-incr", 0.55), ("mouth/mouth-scale-horiz-incr", 0.25),
                        ("eyebrows/eyebrows-trans-down", 0.1)])
    p.lod1 = 2300
    hair_col = (0.27, 0.17, 0.09)
    scalp = lambda P: p.scalp_mask(P, front=0.070, temple=0.050, back=-0.058)
    skin = p.skin_shader(tone=(0.95, 0.80, 0.71), stubble=1.15, hair_col=(0.20, 0.13, 0.08), brow="eyebrow001",
                         brow_col=(0.19, 0.12, 0.07), grime=0.7, aged=("old_caucasian_male", 0.45), lines=0.6, scalp=scalp)

    def weathered(P, N, ao, uv):
        near = np.min([np.linalg.norm(P - c, axis=1) for c, r in p.eyes], axis=0)
        col, off = skin(P, N, np.where(near < 0.034, np.maximum(ao, 0.78), ao), uv)
        for sg in (1, -1):
            d = np.linalg.norm((P - v(sg * 0.044, p.eyes[0][0][1], p.eye_z - 0.032)) * [1, 0.6, 1.2], axis=1)
            mix(col, col * v(1.03, 0.88, 0.86), sstep(0.04, 0.004, d) * 0.65)
        d = np.linalg.norm(P - v(0, p.mouth[1] - 0.008, p.eye_z - 0.034), axis=1)
        mix(col, col * v(1.02, 0.88, 0.88), sstep(0.024, 0.004, d) * 0.55)
        return col, off

    soften_corners(p)
    z_hat = p.eye_z + 0.088
    p.head_part(weathered, 2400, low=0.085, drop=lambda P: P[:, 2] > z_hat + 0.012)
    head_high = next(x for x in p.parts if x.name == "head").high
    p.eye_parts((0.17, 0.22, 0.24))
    p.hands_part(weathered, 1600, up=0.085)
    c, u = mug(p)

    waist = p.J["pelvis"][2] + 0.085
    ease = p.ease(0.020, 0.017, 0.010, 0.012)
    brown = (0.33, 0.23, 0.14)

    def dusty(P, N, col):
        d = sstep(0.45, 0.75, B.fbm(P, 10, 91)) * sstep(-0.2, 0.7, N[:, 2])
        mix(col, v(0.45, 0.37, 0.26), d * 0.55)
        return col
    high, Vl, W, sh = upper(p, "tunic", (brown, "rough_linen", 0.19), waist - 0.07, ease, 0.055, 1650, neck=(0.012, 0.35),
                            v_neck=0.06, seed=61, contrast=0.7, bump=1.2, paint=seams(p, 0.5, dusty))
    cuffs(p, high, (Vl, W), 0.07, p.cloth((0.37, 0.27, 0.17), "rough_linen", 0.17, 0.7, 1.1, 0.18, grime=0.3, seed=63))
    lap_sh = p.cloth(brown, "rough_linen", 0.19, 0.7, 1.2, 0.18, grime=0.35, seed=61,
                     paint=lambda P, N, col: dusty(P, N, col))
    legs(p, (0.16, 0.15, 0.14), (0.17, 0.11, 0.07), seed=65, tris=320, boot_tris=460)
    felt_hat(p, (0.27, 0.215, 0.15))
    hood_down(p, high, (Vl, W), (0.23, 0.25, 0.16))

    sit = Sit(p, spine=22, feet=(0.16, -0.40))
    lh, lV, lW, wz = lap(sit, "lap", lap_sh, waist, end=0.82, ntri=850, seed=62)
    strap = p.cloth((0.17, 0.105, 0.065), "brown_leather", 0.1, 0.55, 0.9, 0.2, grime=0.3, seed=67)
    sash(sit, "sash", lh, wz - 0.012, strap)
    # What the tunic looks like from the belt down when he is on his feet. Only one of the two is ever seen.
    at = p.J["pelvis"][2] + 0.075
    whole, Vg, Wg = garment(p, "skirt", (brown, "rough_linen", 0.19), at, 0.60, p.ease(0.022, 0.019, 0.012, 0.014), flare=0.04, sleeve=0.055, tris=2000,
                            contrast=0.7, bump=1.2, paint=seams(p, 0.6, dusty), seed=61, grime=0.35, stain=0.18)
    belt(p, whole, (Vg, Wg), at, (0.17, 0.105, 0.065), pouch=True, buckle=True)
    low = next(x for x in p.parts if x.name == "skirt")
    keep = [f for f in low.F if low.V[f, 2].mean() < at + 0.012]
    used = np.unique(np.concatenate([np.asarray(f) for f in keep]))
    to = -np.ones(len(low.V), int)
    to[used] = np.arange(len(used))
    low.V, low.W, low.F = low.V[used], low.W[used], [[int(to[k]) for k in f] for f in keep]
    p.loose = {"mug": ("mug", "hoops"), "sits": ("lap", "sash"), "stands": ("skirt", "belt", "buckle", "strap", "pouch")}

    # a little hair under the hat, at the sides and the nape
    mask = lambda P: scalp(P) * sstep(p.eye_z + 0.070, p.eye_z + 0.045, P[:, 2] - 0.025 * sstep(0.0, -0.05, P[:, 1] - p.head_j[1]))
    sc = scalp_hair(p, mask, hair_col, weathered, head_high, 320, 0.0035)
    cards = H.Cards(p)
    scalp_cards(p, cards, sc, mask, 0.013, 0.028, 0.014, 0.16)
    brow_cards(p, cards, head_high, "eyebrow001", 0.0044, 0.009, 0.004)
    cards.part("cards")
    p.hair_atlas = lambda path: H.atlas(path, (0.14, 0.09, 0.05), (0.50, 0.34, 0.19), (0.60, 0.52, 0.40), 0.06)
    for x in p.parts:
        x.slot = next((slot for slot, names in p.loose.items() if x.name in names), "")
    p.shades = {"": ("mug",), "mug": ("",), "sits": ("",), "stands": ("",)}
    p.clips = carter_clips(sit, c, u)
    return p


def mug_dirs(tilt):
    """Axis of the mug and palm of the right hand, the mug's mouth tipped toward the face by `tilt` degrees."""
    t = np.radians(tilt)
    axis = v(0, np.sin(t), np.cos(t))
    palm = v(1.0, 0.25, 0.0)
    return axis, norm(palm - axis * (palm @ axis))


def carter_clips(sit, c, u):
    p = sit.p
    r = p.grips["r"]
    Er, El = v(-0.24, -0.305, TABLE + 0.047), v(0.24, -0.305, TABLE + 0.047)
    E = {"r": Er, "l": El}
    lean = sit.lean_for("r", Er)
    up_axis, pal = mug_dirs(0)
    down = sit.wrist_for("r", Er, TABLE + 0.056, -0.135, up_axis, pal, r)
    # the rim at his lips: look for the lean, nod and tilt that keep the elbow on the table
    best = None
    for sp in np.linspace(lean - 4, lean + 12, 17):
        S = sit.shoulder(sp, "r")
        for hd in (-16, -10, -4, 2, 8):
            mouth = sit.mouth(sp, hd)
            for tilt in (38, 48, 58):
                axis, n = mug_dirs(tilt)
                toward = v(0, np.cos(np.radians(tilt)), -np.sin(np.radians(tilt)))
                grip = mouth + v(0, -0.006, -0.002) - axis * 0.060 - toward * r * 0.92
                w = grip - sit.orient("r", axis, n, r)
                elbow = A.two_bone(S, w, sit.l1, sit.l2, Er - (S + w) / 2)[0]
                miss = np.linalg.norm(elbow - Er) + 0.0005 * abs(sp - lean) + 0.0002 * abs(hd)
                if best is None or miss < best[0]:
                    best = (miss, sp, hd, tilt, w, elbow)
    _, dsp, dhd, dtilt, w_up, elbow_up = best
    print("carter: lean %.0f, drinking lean %.0f head %.0f tilt %.0f, elbow off %.3f, mug down wrist %s" %
          (lean, dsp, dhd, dtilt, np.linalg.norm(elbow_up - Er), np.round(down, 3)))
    axis_up, pal_up = mug_dirs(dtilt)

    def right(w, axis, n):
        return sit.arm("r", w, axis, n, Er, grip=True)

    lw = sit.along("l", El, (0.085, -0.56, TABLE + 0.045))
    lw[2] = TABLE + 0.04
    rest_l = dict(sit.arm("l", lw, v(-0.6, -0.8, -0.05), v(0, 0, -1), El), curl_l=0.7)
    base = dict(sit.base, spine=v(lean, 0, 0), head=v(8 - lean, 0, 0), **right(down, up_axis, pal), **rest_l)

    def lift(t, head, sp, tilt_w):
        w = down + (w_up - down) * tilt_w
        axis, n = mug_dirs(dtilt * sstep(0.35, 1.0, tilt_w))
        return (t, dict(right(w, axis, n), spine=v(sp, 0, 0), head=v(head, 0, 0)))

    mouth_off = sit.mouth(lean, 14 - lean)

    def wipe_at(x):
        S = sit.shoulder(lean, "l")
        w = mouth_off + v(x + 0.075, -0.030, -0.030)
        d, n = v(-1, 0.1, 0.25), v(0.0, -0.9, -0.4)
        return sit.arm("l", w, d, n, El), S

    W0, W1 = wipe_at(0.035)[0], wipe_at(-0.045)[0]
    half = sit.along("l", El, mouth_off + v(0.1, -0.08, -0.14))
    going = dict(sit.arm("l", half, v(-0.7, -0.5, 0.45), v(0.1, -0.5, -0.8), El), curl_l=1.4)
    K = [(0.0, {}), (0.9, dict(head=v(12 - lean, -14, 0))), (1.7, dict(head=v(20 - lean, -2, 0))),
         lift(2.4, dhd * 0.4, (lean + dsp) / 2, 0.55), lift(3.05, dhd, dsp, 0.97), lift(3.6, dhd - 9, dsp - 2, 1.0),
         lift(4.3, dhd - 9, dsp - 2, 1.0), lift(4.9, -6, lean, 0.45), (5.5, dict(head=v(14 - lean, 0, 0), **going)),
         (5.9, dict(W0, head=v(16 - lean, 8, 0), curl_l=1.6)), (6.35, dict(W1, head=v(16 - lean, -10, 0), curl_l=1.6)),
         (6.85, dict(head=v(10 - lean, -3, 0), **going)), (7.6, dict(rest_l, head=v(5 - lean, 12, 2))),
         (8.5, dict(head=v(7 - lean, 14, 2))), (9.6, {})]

    def drink(t):
        P = A.keys(base, K, t % 9.6)
        br = np.sin(TAU * t / 9.6 * 3)
        P["shrug_l"] = P["shrug_r"] = 1.0 + br
        return sit.finish(P, E)

    def gesture(x, y, z, d, n, curl):
        return dict(sit.arm("l", sit.along("l", El, (x, y, z)), norm(d), norm(n), El), curl_l=curl)

    g1 = gesture(0.22, -0.54, 0.89, (-0.3, -0.8, 0.5), (-0.5, 0.2, 0.85), 0.55)     # palm up, offering
    g2 = gesture(0.32, -0.50, 0.86, (0.2, -0.85, 0.45), (-0.4, 0.3, 0.85), 0.4)
    g3 = gesture(0.13, -0.50, 0.93, (-0.4, -0.5, 0.75), (-0.8, -0.3, -0.2), 1.5)    # making a point
    g4 = gesture(0.13, -0.54, 0.83, (-0.5, -0.7, 0.3), (-0.3, 0.3, -0.9), 1.0)
    T = [(0.0, {}), (0.8, dict(g1, spine=v(lean + 3, 0, 4), head=v(5 - lean, -5, 3))), (1.3, dict(g2, spine=v(lean + 2, 0, 5), head=v(11 - lean, -8, 4))),
         (1.8, dict(g1, head=v(5 - lean, -4, 3))), (2.8, dict(rest_l, spine=v(lean - 1, 0, 0), head=v(9 - lean, 4, 0))),
         (3.4, dict(head=v(16 - lean, 6, 0))), (3.75, dict(head=v(6 - lean, 6, 0))), (4.1, dict(head=v(15 - lean, 5, 0))),
         (4.6, dict(g3, spine=v(lean + 5, 0, -3), head=v(4 - lean, 10, -3))), (4.95, dict(g4, head=v(11 - lean, 10, -3))),
         (5.3, dict(g3, spine=v(lean + 5, 0, -3), head=v(5 - lean, 9, -2))), (5.65, dict(g4, head=v(10 - lean, 8, -2))),
         (6.6, dict(rest_l, spine=v(lean, 0, 0), head=v(7 - lean, -12, 0))), (7.3, dict(head=v(7 - lean, -13, 0))), (8.0, {})]

    def talk(t):
        P = A.keys(base, T, t % 8.0)
        br = np.sin(TAU * t / 8.0 * 3)
        P["spine"] = P["spine"] + v(0.8 * br, 0, 0)
        P["shrug_l"] = P["shrug_r"] = 1.0 + br
        return sit.finish(P, E)
    return {"drink": (9.6, drink), "talk": (8.0, talk)}


# ---------------------------------------------------------------- the widow
def widow(base):
    p = Person(base, "widow", 1.58, gender=0.0, age=63, muscle=0.35, weight=0.48, size=2048,
               skin="middleage_caucasian_female",
               details=[("head/head-age-incr", 0.8), ("head/head-oval", 0.4), ("cheek/*-cheek-volume-decr", 0.4),
                        ("cheek/*-cheek-bones-incr", 0.4), ("nose/nose-hump-incr", 0.35), ("nose/nose-point-down", 0.3),
                        ("mouth/mouth-scale-vert-decr", 0.45), ("chin/chin-width-decr", 0.2), ("cheek/*-cheek-trans-down", 0.5)])
    p.lod1 = 2300
    skin = p.skin_shader(tone=(0.90, 0.84, 0.80), brow="eyebrow001", brow_col=(0.42, 0.37, 0.32), grime=0.35,
                         aged=("old_caucasian_female", 1.0), lines=1.15)

    def pale(P, N, ao, uv):
        near = np.min([np.linalg.norm(P - c, axis=1) for c, r in p.eyes], axis=0)
        col, off = skin(P, N, np.where(near < 0.034, np.maximum(ao, 0.75), ao), uv)
        zc, a, b = opening(p)
        r = np.sqrt((P[:, 0] / a) ** 2 + ((P[:, 2] - zc) / b) ** 2)
        col *= (1 - 0.40 * sstep(0.74, 1.02, r) * (P[:, 1] < p.head_j[1]))[:, None]
        return col, off

    soften_corners(p)
    flatten_ears(p)                                        # bound flat under the wimple, so none shows through
    p.tree = G.bvh(p.V, p.T)
    p.head_part(pale, 2400, low=0.05)
    p.eye_parts((0.22, 0.24, 0.24))
    p.hands_part(pale, 1600, up=0.085)
    waist = p.J["pelvis"][2] + 0.095
    ease = p.ease(0.012, 0.012, 0.009, 0.008)
    blue = (0.125, 0.165, 0.215)
    high, Vl, W, sh = upper(p, "kirtle", (blue, "rough_linen", 0.2), waist - 0.07, ease, 0.055, 1450, bust=True,
                            neck=(0.016, 0.25), seed=71, contrast=0.6, bump=1.1, paint=seams(p, 0.3), grime=0.25)
    cuffs(p, high, (Vl, W), 0.07, p.cloth((0.15, 0.19, 0.25), "rough_linen", 0.2, 0.6, 1.0, 0.16, grime=0.1, seed=73),
          swell=0.007, length=0.038)
    wh = wimple(p, high, ((0.74, 0.70, 0.60), "rough_linen", 0.13), 750)
    veil(p, wh, (0.80, 0.77, 0.68))

    sit = Sit(p, spine=16, feet=(0.10, -0.37), thigh_r=0.078)
    skirt = p.cloth(blue, "rough_linen", 0.2, 0.6, 1.1, 0.18, grime=0.7, seed=71, stain=0.25)
    lh, lV, lW, wz = lap(sit, "skirt", skirt, waist, hem=0.03, ntri=1300, seed=72, flare=0.04)
    sash(sit, "girdle", lh, wz - 0.014,
         p.cloth((0.20, 0.14, 0.09), "brown_leather", 0.1, 0.5, 0.8, 0.2, grime=0.2, seed=75), height=0.03)
    legs(p, (0.12, 0.11, 0.11), (0.16, 0.11, 0.075), boot_top=0.14, seed=76, tris=160, boot_tris=420)

    # bread in her left hand; the loaf and the knife on the table before her
    hand = A.Hand(p.J, "l")
    rb = 0.020
    c, u = hand.grip(rb)
    bread = p.cloth((0.42, 0.24, 0.09), "rough_linen", 0.05, 0.8, 1.6, 0.25, grime=0, seed=95, stain=0.2, paint=bread_paint(c))
    V, F = lumpy(*turned(c, u, ((-0.034, 0.003), (-0.031, 0.017), (-0.008, 0.024), (0.02, 0.022), (0.036, 0.013), (0.038, 0.002)), 10), 0.006, 60, 4)
    p.gear("morsel", [(V, F)], bread, bone="hand_l", density=1.6)
    p.grips["l"] = rb
    loaf_c = v(0.0, -0.585, TABLE)
    V, F = turned(loaf_c, v(0, 0, 1), ((0.0, 0.004), (0.002, 0.066), (0.018, 0.083), (0.042, 0.074), (0.062, 0.048), (0.070, 0.004)), 18)
    V, F = lumpy(V, F, 0.007, 30, 6)
    keep = V[:, 0] - loaf_c[0]                               # cut into: one side sliced off flat
    flat = keep > 0.052
    V[flat, 0] = loaf_c[0] + 0.052
    crust = bread_paint(loaf_c)

    def loaf_paint(P, N, col):
        col = crust(P, N, col)
        cut = sstep(0.047, 0.050, P[:, 0] - loaf_c[0]) * sstep(0.5, 0.8, N[:, 0])
        crumb = v(0.68, 0.55, 0.34) * (0.7 + 0.5 * B.vnoise(P, 380, 9))[:, None]
        mix(col, crumb, cut)
        slash = sstep(0.006, 0.002, np.abs((P[:, 0] - loaf_c[0]) * 0.8 + (P[:, 1] - loaf_c[1]) * 0.6)) * (N[:, 2] > 0.5)
        mix(col, v(0.55, 0.38, 0.17), slash * 0.8)
        return col
    p.gear("loaf", [(V, F)], p.cloth((0.42, 0.24, 0.09), "rough_linen", 0.06, 0.8, 1.5, 0.25, grime=0, seed=97, paint=loaf_paint),
           bone="Root", density=1.5)
    kc = v(-0.10, -0.50, TABLE + 0.004)
    kd = norm(v(0.22, -1, 0))
    ks = v(kd[1], -kd[0], 0)
    steel = p.cloth((0.42, 0.40, 0.37), "rusty_metal_02", 0.12, 0.35, 0.5, 0.15, grime=0, seed=98)
    blade_ = []
    for s, w in ((0.0, 0.013), (0.05, 0.014), (0.10, 0.009), (0.125, 0.001)):
        o = kc + kd * s
        blade_.append(np.array([o - ks * w, o + v(0, 0, 0.0028), o + ks * w * 0.8, o - v(0, 0, 0.0028)]))
    V, F = G.loft(blade_, True)
    p.gear("blade", [(V, outward(V, F, V.mean(0)))], steel, bone="Root", density=1.6)
    horn = p.cloth((0.19, 0.12, 0.07), "oak_veneer_01", 0.15, 0.8, 0.8, 0.2, grime=0, seed=99)
    p.gear("haft", [G.tube([kc + v(0, 0, 0.004) + kd * s for s in (-0.095, -0.06, -0.01, 0.002)],
                           [(0.009, 0.007), (0.011, 0.0085), (0.0095, 0.0075), (0.012, 0.009)], 8, ref=(0, 0, 1))], horn,
           bone="Root", density=1.4)
    brow_cards_ = H.Cards(p)
    brow_cards(p, brow_cards_, next(x for x in p.parts if x.name == "head").high, "eyebrow001", 0.0048, 0.007, 0.0035)
    brow_cards_.part("cards")
    p.hair_atlas = lambda path: H.atlas(path, (0.32, 0.27, 0.22), (0.62, 0.56, 0.48), (0.75, 0.72, 0.66), 0.2)
    p.clips = widow_clips(sit, c, u)
    return p


def widow_clips(sit, c, u):
    p = sit.p
    rb = p.grips["l"]
    Er, El = v(-0.23, -0.275, TABLE + 0.043), v(0.22, -0.275, TABLE + 0.043)
    E = {"r": Er, "l": El}
    lean = sit.lean_for("l", El)
    axis0, pal = v(0.35, -0.2, 0.9), v(-1, 0.1, 0.35)
    axis0 = norm(axis0)
    pal = norm(pal - axis0 * (pal @ axis0))
    down = sit.wrist_for("l", El, TABLE + 0.036, 0.14, axis0, pal, rb)

    def bread(w, axis, n):
        return sit.arm("l", w, axis, n, El, grip=True)

    best = None
    for sp in np.linspace(lean - 3, lean + 12, 16):
        S = sit.shoulder(sp, "l")
        for hd in (-10, -4, 2, 8, 14):
            mouth = sit.mouth(sp, hd)
            for tip in (0.3, 0.55, 0.8):
                axis = norm(v(-0.55, tip, 0.65))
                n = v(-0.3, 0.6, -0.6)
                n = norm(n - axis * (n @ axis))
                grip = mouth + v(0.004, -0.024, -0.004) - axis * 0.026
                w = grip - sit.orient("l", axis, n, rb)
                elbow = A.two_bone(S, w, sit.l1, sit.l2, El - (S + w) / 2)[0]
                miss = np.linalg.norm(elbow - El) + 0.0004 * abs(sp - lean) + 0.0002 * abs(hd)
                if best is None or miss < best[0]:
                    best = (miss, sp, hd, axis, n, w, elbow)
    _, esp, ehd, axis_up, n_up, w_up, elbow_up = best
    print("widow: lean %.0f, eating lean %.0f head %.0f, elbow off %s" % (lean, esp, ehd, np.round(elbow_up - El, 3)))

    rw = sit.along("r", Er, (-0.21, -0.54, TABLE + 0.04))
    rw[2] = TABLE + 0.036
    rest_r = dict(sit.arm("r", rw, v(0.3, -0.95, -0.03), v(0, 0, -1), Er), curl_r=0.6)
    base = dict(sit.base, spine=v(lean, 0, 0), head=v(16 - lean, 0, 0), **bread(down, axis0, pal), **rest_r)

    def at(k, sp, head):
        w = down + (w_up - down) * k
        a = norm(axis0 + (axis_up - axis0) * k)
        n = pal + (n_up - pal) * k
        return dict(bread(w, a, norm(n - a * (n @ a))), spine=v(sp, 0, 0), head=head)

    K = [(0.0, {}), (1.2, dict(head=v(24 - lean, 4, 0))), (2.4, at(0.55, (lean + esp) / 2, v(ehd * 0.5, 0, 0))),
         (3.1, at(1.0, esp, v(ehd, 0, 0))), (3.55, at(1.0, esp, v(ehd - 4, 0, 0))), (4.5, at(0.35, lean, v(2, 0, 0))),
         (5.3, dict(head=v(7 - lean, -16, 2))), (6.6, dict(head=v(6 - lean, -19, 3), spine=v(lean - 3, -4, 0))),
         (7.5, dict(head=v(10 - lean, 8, 0), spine=v(lean - 2, 0, 0))), (8.4, dict(head=v(20 - lean, 6, -2))), (9.4, dict(head=v(22 - lean, 0, 0))),
         (10.4, {})]

    def eat(t):
        t = t % 10.4
        P = A.keys(base, K, t)
        # chewing
        chew = sstep(3.5, 3.9, t) * sstep(7.2, 6.4, t)
        P["head"] = P["head"] + v(1.5 * np.sin(TAU * t * 1.55) * chew, 0, 0.7 * np.sin(TAU * t * 0.775) * chew)
        br = np.sin(TAU * t / 10.4 * 3)
        P["shrug_l"] = P["shrug_r"] = 1.0 + br
        return sit.finish(P, E)

    L = [(0.0, {}), (1.0, dict(head=v(8 - lean, 15, 6))), (2.2, dict(head=v(8 - lean, 17, 7), spine=v(lean - 2, 4, 0))),
         (2.6, dict(head=v(16 - lean, 16, 6))), (2.95, dict(head=v(9 - lean, 16, 6))), (4.2, dict(head=v(10 - lean, -13, -4), spine=v(lean, -4, 0))),
         (5.5, dict(head=v(11 - lean, -16, -5))), (5.85, dict(head=v(19 - lean, -15, -4))), (6.2, dict(head=v(11 - lean, -15, -4))),
         (6.6, dict(head=v(18 - lean, -13, -3))), (7.0, dict(head=v(12 - lean, -10, -2))), (8.0, {})]

    def listen(t):
        P = A.keys(base, L, t % 8.0)
        br = np.sin(TAU * t / 8.0 * 3)
        P["spine"] = P["spine"] + v(0.7 * br, 0, 0)
        P["shrug_l"] = P["shrug_r"] = 1.0 + br
        return sit.finish(P, E)
    return {"eat": (10.4, eat), "listen": (8.0, listen)}


# ---------------------------------------------------------------- the old man
def oldman(base):
    p = Person(base, "oldman", 1.68, gender=1.0, age=78, muscle=0.22, weight=0.24, size=2048,
               skin="old_caucasian_male",
               details=[("head/head-age-incr", 0.8), ("cheek/*-cheek-volume-decr", 0.8), ("cheek/*-cheek-bones-incr", 0.7),
                        ("nose/nose-scale-vert-incr", 0.4), ("nose/nose-hump-incr", 0.5), ("chin/chin-height-incr", 0.2),
                        ("neck/neck-scale-horiz-decr", 0.3), ("forehead/forehead-scale-vert-incr", 0.3),
                        ("mouth/mouth-scale-vert-decr", 0.45)])
    p.lod1 = 2300
    white, snow = (0.58, 0.55, 0.50), (0.80, 0.78, 0.74)
    skin = p.skin_shader(tone=(0.91, 0.81, 0.75), stubble=0.5, hair_col=(0.62, 0.59, 0.55), brow="eyebrow001",
                         brow_col=(0.66, 0.63, 0.58), grime=0.55, aged=("old_caucasian_male", 0.5), lines=1.3)

    def old(P, N, ao, uv):
        near = np.min([np.linalg.norm(P - c, axis=1) for c, r in p.eyes], axis=0)
        col, off = skin(P, N, np.where(near < 0.034, np.maximum(ao, 0.75), ao), uv)
        spots = sstep(0.70, 0.80, B.vnoise(P, 210, 101))
        mix(col, col * v(0.80, 0.70, 0.60), spots * 0.22)
        return col, off

    theta = [0, 0.6, 1.0, 1.25, 1.45, 1.7, 2.2, np.pi]
    edge = [0.064, 0.058, 0.036, -0.018, -0.062, -0.070, -0.076, -0.080]
    coif_value = lambda P: p.cap_value(P, theta, edge)
    soften_corners(p)
    flatten_ears(p)
    p.head_part(old, 2300, drop=lambda P: coif_value(P) > 0.018)
    head_high = next(x for x in p.parts if x.name == "head").high
    p.eye_parts((0.30, 0.34, 0.37))
    p.hands_part(old, 1700, up=0.085)
    waist = p.J["pelvis"][2] + 0.08
    ease = p.ease(0.020, 0.016, 0.011, 0.012)
    grey = (0.25, 0.235, 0.215)
    patches = [((0.09, p.neck[2] - 0.17), (0.040, 0.045), (0.33, 0.25, 0.16), -1),
               ((-0.085, p.neck[2] - 0.34), (0.038, 0.032), (0.17, 0.18, 0.19), -1),
               ((-0.05, p.neck[2] - 0.22), (0.05, 0.05), (0.30, 0.28, 0.22), 1)]

    def patched(P, N, col):
        for (px, pz), (hx, hz), c, side in patches:
            w = (B.vnoise(P, 45, 103) - 0.5) * 0.008
            d = np.maximum(np.abs(P[:, 0] - px + (P[:, 2] - pz) * 0.12 + w) - hx, np.abs(P[:, 2] - pz + w) - hz)
            front = (P[:, 1] - p.cy) * side > 0
            inside = (d < 0) & front
            col[inside] *= (np.array(c) / np.array(grey))
            st = (np.abs(d + 0.006) < 0.0022) & front & (np.sin((P[:, 0] + P[:, 2]) * 780) > -0.1)
            col[st] = col[st] * 0.3 + v(0.55, 0.48, 0.34) * 0.6
            col *= (1 - 0.35 * sstep(0.003, 0.0008, np.abs(d)) * front)[:, None]
        for c, r in (((0.3, p.J["lowerarm_l"][2]), 0.06), ((-0.3, p.J["lowerarm_r"][2]), 0.05)):     # worn elbows
            d = np.hypot(np.abs(P[:, 0]) - abs(c[0]), P[:, 2] - c[1])
            mix(col, v(0.36, 0.33, 0.27), sstep(r, r * 0.3, d) * 0.5)
        front = (P[:, 1] < p.cy) & (np.abs(P[:, 0]) < 0.06)
        col *= (1 - 0.45 * sstep(0.004, 0.0015, np.abs(P[:, 0] - 0.008)) * front)[:, None]
        knot = front & (np.abs(P[:, 0]) < 0.022) & (np.abs((P[:, 2] - 1.0) % 0.085 - 0.04) < 0.007)
        col[knot] = col[knot] * 0.4
        return col
    high, Vl, W, sh = upper(p, "coat", (grey, "wool_boucle", 0.24), waist - 0.07, ease, 0.04, 1600, seed=105,
                            neck=(0.02, 0.25), contrast=0.25, bump=0.9, paint=seams(p, 0.3, patched), grime=0.2)
    cuffs(p, high, (Vl, W), 0.055, p.cloth((0.22, 0.21, 0.19), "wool_boucle", 0.12, 0.6, 1.0, 0.2, grime=0.2, seed=107),
          swell=0.008)

    sit = Sit(p, spine=20, pelvis=-8, feet=(0.17, -0.37), thigh_r=0.072)
    coat = p.cloth(grey, "wool_boucle", 0.24, 0.25, 0.9, 0.2, grime=0.8, seed=105, stain=0.3,
                   paint=lambda P, N, col: patched_lap(P, col, sit))
    lh, lV, lW, wz = lap(sit, "coatskirt", coat, waist, hem=0.26, ntri=1150, seed=106, flare=0.02)
    sash(sit, "cord", lh, wz - 0.012,
         p.cloth((0.34, 0.27, 0.16), "rough_linen", 0.03, 0.9, 1.6, 0.2, grime=0.4, seed=108), height=0.022)
    legs(p, (0.17, 0.14, 0.11), (0.15, 0.105, 0.07), boot_top=0.24, seed=109, tris=330, boot_tris=480)

    linen = p.cloth((0.56, 0.49, 0.37), "rough_linen", 0.11, 0.65, 1.2, 0.14, grime=0.0, seed=111, stain=0.2,
                    paint=coif_paint(p, coif_value))
    p.cap("coif", coif_value, linen, 420)
    chin_strap(p, linen, coif_value)

    bd = beard_shell(p, old, head_high, white, snow, lambda P: 0.7, 500, thick=0.008, droop=0.004)
    cards = H.Cards(p)
    beard_cards(p, cards, bd, 0.0085, 0.070, 0.020, 0.0115)
    brow_cards(p, cards, head_high, "eyebrow001", 0.0046, 0.011, 0.0042)
    chin = H.scatter(bd.high.V, bd.high.T, 0.0095, lambda P: sstep(0.3, 0.7, p.face_masks(P))
                     * (P[:, 2] < p.chin_z + 0.016) * (np.abs(P[:, 0]) < 0.042), seed=31)
    cards.grow(chin, bd.high.tree, lambda r: v(-r[0] * 2.0, -0.12, -1), lambda r: 0.085 - abs(r[0]) * 0.8, 0.014,
               H.THICK + H.MID + H.WISP, lift=0.08, segs=2, jitter=0.22, root_ao=0.7, free=True)
    cards.part("cards")
    p.hair_atlas = lambda path: H.atlas(path, (0.50, 0.47, 0.42), (0.88, 0.85, 0.80), (0.40, 0.36, 0.30), 0.1)

    # the stick: crooked ash, its head worn pale; it has a bone of its own, so that he can lay it by
    mid, length = v(0, -0.505, 0.40), 0.80                  # in front of the coat that hangs between his knees
    b = p.body
    b.bones = b.bones + ["prop"]
    b.parent["prop"] = "Root"
    b.head["prop"], b.tail["prop"] = mid.copy(), mid + v(0, 0, 0.1)
    p.J["prop"] = mid.copy()
    b.W = np.hstack([b.W, np.zeros((len(b.W), 1), np.float32)])
    for x in p.parts:                                     # parts already made have one bone fewer
        if x.W.shape[1] < len(b.bones):
            x.W = np.hstack([x.W, np.zeros((len(x.W), 1), np.float32)])
    wood = p.cloth((0.27, 0.19, 0.11), "oak_veneer_01", 0.2, 0.9, 1.0, 0.25, grime=0, seed=113, stain=0.4,
                   paint=lambda P, N, col: mix(col, v(0.50, 0.37, 0.21), sstep(0.68, 0.78, P[:, 2]) * 0.6))
    zs = np.linspace(-length / 2, length / 2, 8)
    path = [mid + v(0.006 * np.sin(z * 17), 0.005 * np.sin(z * 11 + 1), z) for z in zs]
    stick = G.tube(path, [0.0125, 0.013, 0.0135, 0.014, 0.0145, 0.0155, 0.017, 0.0175], 9, ref=(0, -1, 0))
    knob = G.tube([mid + v(0, 0, length / 2 + s) for s in (-0.004, 0.008, 0.022, 0.03)], [0.017, 0.022, 0.019, 0.007], 9)
    p.gear("stick", [stick, knob], wood, bone="prop", density=1.3)
    p.grips["r"] = p.grips["l"] = 0.0165

    # sitting, the cloth was made before the extra bone: the sit pose does not use it
    sit.rig = A.Rig(p.body)
    sit.rig.grips = p.grips
    p.clips = oldman_clips(sit, mid, length)
    return p


def patched_lap(P, col, sit):
    """A patch on one knee of the old man's coat (painted on the cloth as it lies on his lap)."""
    k = sit.pos["calf_l"]
    w = (B.vnoise(P, 45, 104) - 0.5) * 0.01
    d = np.maximum(np.abs(P[:, 0] - k[0] + w) - 0.042, np.abs(P[:, 1] - k[1] - 0.075 + w) - 0.05)
    inside = (d < 0) & (P[:, 2] > k[2] - 0.02)
    col[inside] *= v(1.30, 1.05, 0.72)
    st = (np.abs(d + 0.006) < 0.0025) & (P[:, 2] > k[2] - 0.02) & (np.sin((P[:, 0] + P[:, 1]) * 700) > -0.1)
    col[st] = col[st] * 0.3 + v(0.55, 0.48, 0.34) * 0.6
    return col


def oldman_clips(sit, mid, length):
    p = sit.p
    r = p.grips["r"]
    top = mid + v(0, 0, length / 2)
    lean = 24.0
    stoop = dict(sit.base, spine=v(lean, 0, 0), head=v(0, 0, 0), prop=(mid, v(0, 0, 1)))

    def on_stick(dz_r=0.0, dz_l=0.0, turn=0.0):
        P = {}
        for s, sg, z, dz in (("r", -1, -0.105, dz_r), ("l", 1, -0.040, dz_l)):
            axis = v(0, 0, 1)
            n = norm(v(-sg * 0.9, 0.45 + turn, 0))
            P["grip_" + s] = (v(mid[0], mid[1], top[2] + z + dz), axis, n)
            P["elbow_" + s] = v(sg * 0.8, 0.25, -0.5)
        return P

    base = dict(stoop, **on_stick())
    base.pop("hand_r", None)
    base.pop("hand_l", None)
    K = [(0.0, dict(head=v(2, 0, 0))), (1.6, dict(head=v(9, 2, 2), spine=v(lean + 2, 0, 0))),
         (2.6, dict(head=v(12, 3, 3), spine=v(lean + 3, 0, 0))), (4.4, dict(head=v(27, 5, 7), spine=v(lean + 7, 0, 1.5))),
         (5.0, dict(head=v(33, 6, 8), spine=v(lean + 9, 0, 2))), (5.3, dict(head=v(-4, -2, 0), spine=v(lean - 3, 0, 0))),
         (6.0, dict(head=v(2, -12, 0), spine=v(lean - 2, -3, 0))), (6.9, dict(head=v(4, 8, 0), spine=v(lean, 2, 0))),
         (8.2, dict(head=v(12, 3, -3), spine=v(lean + 3, 0, -1))), (10.0, dict(head=v(2, 0, 0)))]

    def doze(t):
        t = t % 10.0
        P = A.keys(base, K, t)
        br = np.sin(TAU * t / 10.0 * 3)
        P["spine"] = P["spine"] + v(1.0 * br, 0, 0)
        P["shrug_l"] = P["shrug_r"] = 1.0 + 1.5 * br
        # the lids: shut while he nods, open with a start
        shut = np.interp(t, [0, 1.2, 2.4, 5.0, 5.25, 6.6, 7.6, 8.8, 10], [0.35, 0.6, 1.0, 1.0, 0.0, 0.15, 0.7, 0.55, 0.35])
        P["blink"] = float(shut)
        return P

    # by the fire: the stick leant inside his right knee, hands out to the warmth
    foot = v(-0.03, -0.60, 0.012)
    head_ = v(-0.095, -0.40, 0.64)
    axis = norm(head_ - foot)
    lay = (foot + axis * length / 2, axis)
    Er, El = v(-0.17, -0.25, 0.70), v(0.17, -0.25, 0.70)

    def out(s, x, y, z, up=0.55, palm=(0.0, -0.7, -0.7), curl=0.45, roll=0.0):
        sg = 1 if s == "l" else -1
        S = sit.shoulder(lean + 4, s)
        E = Er if s == "r" else El
        w = sit.along(s, E, (sg * x, y, z))
        f = norm(v(-sg * 0.18, -1, up))
        n = norm(v(sg * roll, palm[1], palm[2]))
        return {"hand_" + s: (w, f, n), "elbow_" + s: E - (S + w) / 2, "open_" + s: 1.0, "curl_" + s: curl}

    def hands(x=0.09, y=-0.52, z=0.90, **kw):
        P = out("r", x, y, z, **kw)
        P.update(out("l", x, y, z, **kw))
        return P

    warm0 = dict(stoop, spine=v(lean + 4, 0, 0), head=v(-4, 0, 0), prop=lay, **hands())
    rub = lambda x, z, roll, c: hands(x, -0.49, z, up=0.35, palm=(0.0, -0.2, -0.2), roll=-roll, curl=c)
    a, b_ = rub(0.028, 0.85, 1.0, 0.7), rub(0.034, 0.87, 1.0, 0.6)
    W = [(0.0, {}), (1.4, dict(hands(0.10, -0.54, 0.92, up=0.75), head=v(-6, -5, 0))), (2.6, dict(head=v(6, 3, 0))),
         (3.4, a), (3.75, b_), (4.1, a), (4.45, b_), (4.8, a), (5.6, dict(hands(0.11, -0.51, 0.87, up=0.3, palm=(0, 0.1, -1)), head=v(2, -14, 0))),
         (6.6, dict(hands(0.10, -0.53, 0.91, up=0.7), head=v(8, -4, 0))), (8.0, {})]

    def warm(t):
        t = t % 8.0
        P = A.keys(warm0, W, t)
        br = np.sin(TAU * t / 8.0 * 3)
        P["spine"] = P["spine"] + v(0.9 * br, 0, 0)
        P["shrug_l"] = P["shrug_r"] = 1.0 + br
        for s in "lr":
            P["open_" + s] = 1.0
        P["prop"] = lay
        return P
    return {"doze": (10.0, doze), "warm": (8.0, warm)}
