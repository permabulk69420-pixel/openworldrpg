"""Every movement of the wolf. The feet are put where they have to stand, the body is carried over them with a back that bends, and
the legs are worked out from the two. Times in seconds, places in metres, z is ahead. Used by tools/wolf.py."""

import numpy as np
from scipy.spatial.transform import Rotation as R

import wolf_shape as S

BONES = list(S.BONES)
UP_OF = {k: p for k, (p, _) in S.BONES.items()}
AT = {k: v for k, (_, v) in S.BONES.items()}
TURN, FPS = 2 * np.pi, 40
FORE, HIND = ("Blade", "Arm", "Elbow", "Wrist", "Paw"), ("Thigh", "Shin", "Hock", "Foot")
FEET = ("FL", "FR", "HL", "HR")
STAND = {"FL": AT["PawL"], "FR": AT["PawR"], "HL": AT["FootL"], "HR": AT["FootR"]}


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def ramp(t, a, b):
    return ease((t - a) / (b - a))


def bump(t, a, r):
    return np.exp(-(((t - a) / r) ** 2))


def track(t, *keys):
    """Smoothly through (time, value) pairs."""
    from scipy.interpolate import PchipInterpolator

    k = np.array([a for a, _ in keys]), np.array([b for _, b in keys], float)
    return PchipInterpolator(*k)(np.clip(t, k[0][0], k[0][-1]))


pitch = lambda a: R.from_euler("x", a)  # above 0 the nose goes down
flat = lambda v: np.array([v[1], v[2]])
along = lambda a: np.array([np.sin(a), np.cos(a)])  # (up, ahead) at an angle above level
angle = lambda v: np.arctan2(v[0], v[1])


def rest(chain, side):
    p = [flat(AT[k + side]) for k in chain]
    return [np.linalg.norm(b - a) for a, b in zip(p, p[1:])], [angle(b - a) for a, b in zip(p, p[1:])]


ARM, ARM_AT = rest(FORE[1:], "L")
LEG, LEG_AT = rest(HIND, "L")


def two(gap, l1, l2, way):
    """Two pieces across a gap: the angle of each. `way` says to which side the joint between them stands out."""
    d = np.linalg.norm(gap, axis=-1)
    short = d > (l1 + l2) * 0.998
    d = np.clip(d, abs(l1 - l2) + 1e-4, (l1 + l2) * 0.998)
    a = np.arctan2(gap[..., 0], gap[..., 1])
    first = a + way * np.arccos(np.clip((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1))
    mid = np.stack([np.sin(first), np.cos(first)], -1) * l1
    end = np.stack([np.sin(a), np.cos(a)], -1) * d[..., None] - mid
    return first, np.arctan2(end[..., 0], end[..., 1]), short


def wrap(a):
    return (a + np.pi) % TURN - np.pi


KNEE = wrap(LEG_AT[1] - LEG_AT[0])
HOCK = wrap(LEG_AT[2] - LEG_AT[1])


def hind_angles(gap):
    """In a dog the knee and the hock open and close together. Find the way the leg does that and still reaches."""
    tilt = LEG_AT[2] + np.radians(np.linspace(-75, 85, 161))
    knee = gap - np.stack([np.sin(tilt), np.cos(tilt)], -1) * LEG[2]
    a, b, short = two(knee, LEG[0], LEG[1], 1)
    off = (wrap(b - a) - KNEE) + 1.05 * (wrap(tilt - b) - HOCK) + 0.55 * wrap(tilt - LEG_AT[2]) * 0
    off = np.where(short, 9, off)
    i = np.argmin(np.abs(off) + 0.06 * np.abs(tilt - LEG_AT[2]))
    if 0 < i < 160 and abs(off[i]) < 1:  # between two of the tries
        j = i + 1 if off[i] * off[i + 1] < 0 else i - 1
        if off[i] * off[j] < 0:
            t = tilt[i] + (tilt[j] - tilt[i]) * off[i] / (off[i] - off[j])
            a, b, s = two(gap - along(t) * LEG[2], LEG[0], LEG[1], 1)
            return (a, b, t), bool(s)
    return (a[i], b[i], tilt[i]), bool(short[i])


class Pose:
    """What a moment looks like. All angles in degrees; `feet` are places on the ground, with how far each foot is tipped onto its toes."""

    def __init__(self, **k):
        self.move = np.zeros(3)  # of the hips
        self.hips = self.yaw = self.roll = 0.0
        self.arch = 0.0  # the back bends: above 0 it rounds, below it hollows
        self.sway = 0.0  # and to the side
        self.neck, self.head = 0.0, 0.0  # against how he stands, seen from outside
        self.look, self.cock = 0.0, 0.0  # head to the side, and tilted
        self.jaw, self.ears, self.lids = 0.0, 0.0, 0.0
        self.tail, self.wag, self.curl = 0.0, 0.0, 0.0  # below 0 it is lifted
        self.feet = {k: (STAND[k].copy(), 0.0) for k in FEET}
        self.loose = 0.0  # 1 when he no longer holds himself
        self.__dict__.update(k)


def solve(p):
    """The turn of every bone, and where the hips are."""
    d = np.radians
    G = {}  # how each bone is turned, seen from outside
    P = {}  # and where it is

    def put(k, turn):
        on = UP_OF[k]
        P[k] = AT[k] + p.move if on is None else P[on] + G[on].apply(AT[k] - AT[on])
        G[k] = turn

    body = R.from_euler("zyx", [d(p.roll), d(p.yaw), 0], degrees=False)
    # Rounding the back tucks the hips under and drops the shoulders by as much.
    at = d(p.hips) - d(p.arch) * 0.55
    put("Hips", body * pitch(at))
    for k, much, side in (("Loin", 0.42, 0.3), ("Ribs", 0.33, 0.35), ("Chest", 0.25, 0.35)):
        at += d(p.arch) * much * 1.15
        body = body * R.from_euler("y", d(p.sway) * side)
        put(k, body * pitch(at))
    chest = at
    n = d(p.neck)
    put("NeckA", body * R.from_euler("y", d(p.look) * 0.25) * pitch(chest * 0.55 + n * 0.62))
    put("NeckB", body * R.from_euler("y", d(p.look) * 0.55) * pitch(chest * 0.20 + n))
    put("Head", body * R.from_euler("y", d(p.look)) * R.from_euler("z", d(p.cock)) * pitch(d(p.head)))
    put("Jaw", G["Head"] * pitch(d(p.jaw)))
    for s, side in S.SIDES:
        put("Ear" + side, G["Head"] * R.from_euler("yxz", [-s * d(p.ears) * 0.55, -d(p.ears) * 0.80, -s * d(p.ears) * 0.25]))
        put("Lid" + side, G["Head"] * pitch(d(p.lids)))
    back = G["Hips"]
    for i, k in enumerate(("TailA", "TailB", "TailC", "TailD")):
        back = back * R.from_euler("yx", [d(p.wag) * (0.5 + 0.25 * i), -d(p.tail) * (0.8 if i == 0 else 0.12) - d(p.curl) * (0.3 + 0.3 * i)])
        put(k, back)
    out, short = {}, 0
    for f in FEET:
        front, side = f[0] == "F", f[1]
        spot, tip = p.feet[f]
        tip = d(tip)
        spot = np.asarray(spot, float).copy()
        base = G["Chest" if front else "Hips"]
        ahead = base.apply([0, 0, 1.0])
        if front:
            # The shoulder blade slides and turns with the leg: it is not fixed to anything but muscle.
            top = P["Chest"] + base.apply(AT["Blade" + side] - AT["Chest"])
            to = spot - top
            swing = np.arctan2(to @ ahead, -(to @ base.apply([0, 1.0, 0]))) - np.arctan2(STAND[f][2] - AT["Blade" + side][2], AT["Blade" + side][1] - STAND[f][1])
            swing = np.clip(swing, -0.75, 0.80)
            put("Blade" + side, base * pitch(-0.42 * swing))
            put("Arm" + side, base)
        else:
            put("Thigh" + side, base)
        chain = [k + side for k in (FORE[1:] if front else HIND)]
        here = P[chain[0]]
        to = spot - here
        n = np.cross(ahead, to)
        # Straight down is no plane, and a leg that lies beside him has one of its own.
        n /= max(np.linalg.norm(n), 1e-9)
        up = np.cross(ahead, n)
        B = R.from_matrix(np.stack([n, up, ahead], 1))
        gap = np.array([to @ up, to @ ahead])
        level = chest if front else 0
        if front:
            # The part under the wrist goes with the foot, and folds back when that is lifted.
            fold = ARM_AT[2] - (tip * 0.92 + p.feet[f][1] * 0) if len(p.feet[f]) == 2 else 0
            lean = np.clip((gap[1] - 0.02) * 0.55, -0.3, 0.3) * (1 - ease(tip / 0.6))
            a3 = fold + lean + level * 0
            a1, a2, s = two(gap - along(a3) * ARM[2], ARM[0], ARM[1], -1)
            angles, rests = (a1, a2, a3), ARM_AT
        else:
            angles, s = hind_angles(gap)
            rests = LEG_AT
        short += int(s)
        for k, a, r in zip(chain, angles, rests):
            put(k, B * pitch(-wrap(a - r)))
        paw = R.from_euler("y", d(p.yaw)) if p.loose < 0.5 else B
        put(chain[3], paw * pitch(tip))
    turns = {k: (G[UP_OF[k]].inv() * G[k] if UP_OF[k] else G[k]) for k in BONES}
    return turns, p.move, short, P


def toes(spot, tip, front):
    """Tipped onto its toes a foot turns about their tips, and its joint comes up."""
    a, long = np.radians(tip), 0.052
    y, z = spot[1] - 0.012, -long
    return spot + (0, y * np.cos(a) - z * np.sin(a) - y, y * np.sin(a) + z * np.cos(a) - z)


def gait(t, T, speed, on, duty, high, spread=(0, 0), fold=(62, 48), ahead=(0.0, 0.0), narrow=0.0, off=38):
    """Where the feet are at t: `on` says when in the round each comes down."""
    feet = {}
    for f in FEET:
        front = f[0] == "F"
        i = 0 if front else 1
        u = (t / T - on[f]) % 1
        half = speed * T * duty[i] / 2
        spot = STAND[f].copy()
        spot[0] *= 1 - narrow
        spot[2] += ahead[i]
        if u < duty[i]:
            s = u / duty[i]
            spot[2] += half * (1 - 2 * s)
            tip = off * ease((s - 0.62) / 0.38) ** 1.4
            spot = toes(spot, tip, front)
        else:
            s = (u - duty[i]) / (1 - duty[i])
            # Leaves the ground with the speed it had, and is drawn back a little before it lands.
            k = s + 0.105 * np.sin(TURN * s) * -1
            back = speed * T * (1 - duty[i])
            m = min(back / (4 * half), 0.9) * 0.55
            z = -half + 2 * half * k - m * half * (s * (1 - s) ** 3 * 4) + m * half * (s**3 * (1 - s) * 4)
            spot[2] += z
            lift = np.sin(np.pi * s ** (0.80 if front else 0.90)) ** 1.25
            tip = track(s, (0, off), (0.22, fold[i]), (0.55, fold[i] * 0.55), (0.85, -14), (1, 0))
            up = toes(np.array([0, spot[1], 0]), max(tip, 0) * (1 - ramp(s, 0.0, 0.45)), front)
            spot[1] = max(up[1], 0.058) + high[i] * lift
            spot[2] += up[2]
        feet[f] = (spot, tip)
    return feet


def loop(T):
    n = int(round(T * FPS))
    return np.arange(n + 1) / n * T


def once(T):
    return loop(T)


# --- going -------------------------------------------------------------------------------------------------

WALK, TROT, RUN, STALK = (0.96, 1.00), (0.54, 2.60), (0.40, 6.50), (1.30, 0.55)  # how long a round takes, and how fast it carries him


def walk(t):
    T, v = WALK
    a = TURN * t / T
    on = {"HL": 0.0, "FL": 0.22, "HR": 0.5, "FR": 0.72}
    p = Pose(feet=gait(t, T, v, on, (0.62, 0.64), (0.050, 0.045), narrow=0.45, fold=(58, 44)))
    # The hips sink on the side whose leg is off the ground, and the back goes along.
    p.move = np.array([0.010 * np.cos(a - 1.0), -0.016 + 0.008 * np.cos(2 * a + 0.6), 0.0])
    p.roll = 2.6 * np.sin(a - 0.4)
    p.yaw = 2.8 * np.sin(a + 0.3)
    p.sway = -5.5 * np.sin(a + 0.3)
    p.hips = 0.9 * np.cos(2 * a)
    p.arch = 2.0 + 1.6 * np.cos(2 * a + 1.2)
    p.neck = 27 + 2.4 * np.cos(2 * a + 1.9)  # he carries his head no higher than his back
    p.head = 8 + 1.6 * np.cos(2 * a + 2.6)
    p.look = 1.8 * np.sin(a + 1.0)
    p.tail, p.wag, p.curl = 3 + 2.5 * np.cos(2 * a), 7 * np.sin(a - 0.6), -2 + 2 * np.cos(2 * a - 1)
    p.ears = 4 + 3 * np.cos(2 * a)
    p.jaw = 3
    return p


def trot(t):
    T, v = TROT
    a = TURN * t / T
    on = {"HL": 0.0, "FR": 0.02, "HR": 0.5, "FL": 0.52}
    p = Pose(feet=gait(t, T, v, on, (0.40, 0.41), (0.075, 0.065), narrow=0.55, fold=(80, 58), off=46))
    p.move = np.array([0, -0.034 - 0.017 * np.cos(2 * (a - 1.25)), 0.0])
    p.roll, p.yaw, p.sway = 1.2 * np.sin(a), 2.2 * np.sin(a + 0.4), -4.0 * np.sin(a + 0.4)
    p.arch = 2.5 + 1.6 * np.cos(2 * a + 0.8)
    p.neck = 25 + 1.6 * np.cos(2 * a + 0.4)
    p.head = 6 + 1.2 * np.cos(2 * a + 1.2)
    p.tail, p.wag, p.curl = -16 + 3 * np.cos(2 * a - 0.5), 5 * np.sin(a), -4 + 4 * np.cos(2 * a - 1.4)
    p.ears, p.jaw = 14 + 5 * np.cos(2 * a + 0.5), 7 + 2 * np.cos(2 * a)
    return p


def run(t):
    """A gallop. Both hind feet, a long reach through the air, both forefeet, and all four gathered under him."""
    T, v = RUN
    u = t / T
    a = TURN * u
    on = {"HR": 0.00, "HL": 0.09, "FL": 0.43, "FR": 0.55}
    p = Pose(feet=gait(t, T, v, on, (0.235, 0.245), (0.135, 0.115), narrow=0.45, fold=(105, 78), ahead=(0.02, 0.07), off=55))
    # Longest as he leaves his hind feet, and rounded when all of them are under him.
    reach = np.cos(a - TURN * 0.36)
    p.arch = 5 - 21 * reach
    p.hips = 1.5 + 7.0 * np.cos(a - TURN * 0.63)
    p.move = np.array([0, -0.050 + 0.030 * np.cos(2 * (a - TURN * 0.375)) + 0.012 * np.cos(a - TURN * 0.38), 0.030 * reach])
    p.roll, p.yaw = 2.0 * np.sin(a), 1.5 * np.sin(a + 1)
    p.neck = 31 + 7 * np.cos(a - TURN * 0.62)
    p.head = 7 + 4 * np.cos(a - TURN * 0.70)
    p.tail, p.curl, p.wag = -46 + 9 * np.cos(a - TURN * 0.55), -7 + 9 * np.cos(a - TURN * 0.75), 3 * np.sin(a)
    p.ears, p.jaw = 46 + 6 * np.cos(a), 16 + 4 * np.cos(a)
    return p


def stalk(t):
    T, v = STALK
    a = TURN * t / T
    on = {"HL": 0.0, "FL": 0.26, "HR": 0.5, "FR": 0.76}
    p = Pose(feet=gait(t, T, v, on, (0.70, 0.71), (0.060, 0.045), narrow=0.35, fold=(66, 46), off=30))
    p.move = np.array([0.008 * np.cos(a - 1.0), -0.110 + 0.006 * np.cos(2 * a), -0.01])
    p.roll, p.yaw, p.sway = 2.4 * np.sin(a - 0.4), 2.4 * np.sin(a + 0.3), -5.0 * np.sin(a + 0.3)
    p.arch, p.hips = 4 + 1.2 * np.cos(2 * a), 2.0
    p.neck, p.head = 47 + 1.0 * np.cos(2 * a), 5  # his eyes stay where they are
    p.tail, p.wag, p.curl = -5, 3 * np.sin(a), -3
    p.ears, p.jaw = -8, 0
    return p


# --- standing -----------------------------------------------------------------------------------------------


def idle(t):
    T = 6.0
    a = TURN * t / T
    br = np.sin(a * 3)
    p = Pose()
    p.move = np.array([0.012 * np.sin(a), -0.012 + 0.0025 * br, 0.004 * np.sin(a)])
    p.roll, p.arch = 0.8 * np.sin(a), 1.5 + 0.7 * br
    side = track(t, (0, 0), (0.7, 0), (1.25, 24), (2.6, 21), (3.2, -12), (4.4, -15), (5.1, 0), (6.0, 0))
    p.look = side
    p.neck = 10 + 1.2 * br + track(t, (0, 0), (1.2, -5), (2.6, -5), (3.3, 4), (4.4, 4), (5.2, 0), (6, 0))
    p.head = 6 + track(t, (0, 0), (1.3, -3), (2.6, -2), (3.3, 5), (4.4, 5), (5.3, 0), (6, 0))
    p.cock = 0.12 * side
    p.ears = 3 + 22 * bump(t, 2.1, 0.07) + 18 * bump(t, 4.0, 0.06)
    p.lids = 46 * (bump(t, 0.95, 0.055) + bump(t, 3.0, 0.055) + bump(t, 4.9, 0.055))
    p.tail, p.wag, p.curl = 1, 5 * np.sin(a) + 2 * np.sin(2 * a + 1), 1.5 * np.sin(a)
    p.jaw = 1 + 0.8 * br
    return p


def growl(t):
    """He stands his ground: low in front, stiff, ears back, and shows his teeth."""
    T = 2.4
    a = TURN * t / T
    p = Pose()
    shake = 0.35 * np.sin(a * 11) + 0.25 * np.sin(a * 17)
    p.move = np.array([0.006 * np.sin(a), -0.052 + 0.003 * np.sin(2 * a), -0.035])
    p.hips, p.arch = 3.5, 7 + 0.8 * np.sin(2 * a)
    p.neck, p.head = 44 + 1.8 * np.sin(a) + shake, 1 + 1.2 * np.sin(a + 1) + shake
    p.look = 3 * np.sin(a)
    p.jaw = 13 + 3 * np.sin(2 * a) + shake * 2
    p.ears, p.lids = 62 + 4 * np.sin(2 * a), 24
    p.tail, p.wag, p.curl = -30, 2.5 * np.sin(2 * a), 5
    for f, dx, dz in (("FL", 0.030, 0.030), ("FR", 0.030, -0.035), ("HL", 0.022, -0.05), ("HR", 0.022, 0.015)):
        s = STAND[f].copy()
        s[0] += dx * np.sign(s[0])
        s[2] += dz
        p.feet[f] = (s, 0.0)
    return p


def brace(p):
    """The feet as he has them when he growls."""
    p.feet = growl(0).feet
    return p


def bite(t):
    """A snap from where he stands: back, out, shut, and home."""
    p = brace(Pose())
    g = growl(0)
    out = track(t, (0, 0), (0.16, -0.45), (0.30, 1.0), (0.37, 1.0), (0.62, 0.15), (0.80, 0))
    p.move = np.array([0, g.move[1] - 0.010 * abs(out), g.move[2] + 0.100 * out])
    p.hips, p.arch = 3.5 - 3 * out, 7 - 13 * out
    p.neck = 44 - 20 * out
    p.head = 1 - 8 * bump(t, 0.24, 0.09) + 9 * bump(t, 0.37, 0.07)
    p.jaw = track(t, (0, 13), (0.14, 24), (0.25, 44), (0.315, 40), (0.345, 0), (0.50, 2), (0.80, 13))
    p.look = 9 * bump(t, 0.42, 0.08) - 6 * bump(t, 0.52, 0.07)
    p.ears, p.lids = 70, 22
    p.tail, p.curl = -30 - 8 * out, 5
    return p


CROUCH, LEAP, LAND = 0.55, 0.60, 0.50


def crouch(t):
    """Gathers himself: down behind, eyes on you."""
    k = ramp(t, 0, 0.42)
    g = growl(0)
    p = brace(Pose())
    p.move = g.move + np.array([0, -0.100, -0.075]) * k + (0, 0.004 * np.sin(40 * t) * k, 0)
    p.hips, p.arch = 3.5 + 3.0 * k, 7 + 10 * k
    p.neck, p.head = 44 + 6 * k, 1 - 1 * k
    p.jaw, p.ears, p.lids = 13 - 8 * k, 62 + 12 * k, 16
    p.tail, p.curl, p.wag = -30 + 8 * k, 5, 6 * np.sin(24 * t) * k
    return p


def leap(t):
    """Off the hind feet, forelegs out, jaws open. How high and how far the game sees to; here he only rises as a body does."""
    u = t / LEAP
    c = crouch(CROUCH)
    p = Pose()
    push = ramp(u, 0.0, 0.26)
    air = ramp(u, 0.12, 0.34) * (1 - ramp(u, 0.80, 1.0))
    p.move = c.move * (1 - push) + np.array([0, 0.045 * air - 0.02, 0.05 * push])
    p.hips = 6.5 * (1 - push) + track(u, (0, 0), (0.20, -23), (0.45, -10), (0.75, 9), (1, 6))
    p.arch = 17 * (1 - push) + track(u, (0, 0), (0.28, -15), (0.55, -8), (0.85, 12), (1, 10))
    p.neck = track(u, (0, 50), (0.25, 26), (0.6, 28), (1, 36))
    p.head = track(u, (0, 0), (0.25, -9), (0.6, -4), (1, 6))
    p.jaw = track(u, (0, 5), (0.30, 40), (0.62, 44), (0.72, 2), (1, 6))
    p.ears, p.lids = 74, 20
    p.tail, p.curl = track(u, (0, -22), (0.3, -40), (0.7, -58), (1, -30)), track(u, (0, 5), (0.4, -10), (0.8, 10), (1, 5))
    b = growl(0).feet
    for f in FEET:
        front = f[0] == "F"
        s = STAND[f].copy()
        s[0] *= 0.8
        g = b[f][0]
        if front:
            dz = track(u, (0, g[2] - s[2]), (0.12, 0.02), (0.36, 0.30), (0.62, 0.36), (0.86, 0.22), (1, 0.10))
            y = track(u, (0, 0.058), (0.13, 0.17), (0.36, 0.36), (0.62, 0.30), (0.88, 0.075), (1, 0.058))
            tip = track(u, (0, 0), (0.14, 62), (0.36, 34), (0.62, 14), (0.86, -10), (1, 0))
        else:
            dz = track(u, (0, g[2] - s[2]), (0.20, -0.16), (0.36, -0.30), (0.58, -0.26), (0.85, 0.12), (1, 0.13))
            y = track(u, (0, 0.058), (0.18, 0.090), (0.36, 0.20), (0.60, 0.26), (0.85, 0.13), (1, 0.058))
            tip = track(u, (0, 0), (0.18, 52), (0.36, 76), (0.60, 66), (0.88, 6), (1, 0))
        lag = 0.02 if f[1] == "R" else 0.0
        p.feet[f] = (np.array([g[0] * (1 - push) + s[0] * push, y, s[2] + dz + lag * (1 if front else -1)]), float(tip))
    return p


def mixed(a, b, k):
    """From one pose to another."""
    p = Pose()
    for name in ("move", "hips", "yaw", "roll", "arch", "sway", "neck", "head", "look", "cock", "jaw", "ears", "lids", "tail", "wag", "curl", "loose"):
        setattr(p, name, getattr(a, name) * (1 - k) + getattr(b, name) * k)
    p.feet = {f: (a.feet[f][0] * (1 - k) + b.feet[f][0] * k, a.feet[f][1] * (1 - k) + b.feet[f][1] * k) for f in FEET}
    return p


def land(t):
    """Takes it up in his shoulders, slides a little and comes back to his stance."""
    u = t / LAND
    p = mixed(leap(LEAP), growl(0), ramp(u, 0.25, 1.0))
    dip = np.sin(np.pi * np.clip(u / 0.62, 0, 1)) ** 1.2
    p.move = p.move + np.array([0, -0.085 * dip, 0.030 * dip])
    p.hips += 6 * dip
    p.arch += 6 * dip
    p.neck += -9 * dip
    p.head += 7 * dip
    # One foot after the other is put where he wants it.
    for i, f in enumerate(FEET):
        a, b = leap(LEAP).feet[f][0], growl(0).feet[f][0]
        k = ramp(u, 0.36 + 0.09 * i, 0.62 + 0.09 * i)
        s = a * (1 - k) + b * k
        s[1] += 0.030 * np.sin(np.pi * k)
        p.feet[f] = (s, 26 * np.sin(np.pi * k))
    return p


def hurt(t):
    """Struck: he flinches away from it, gives a step and catches himself."""
    T = 0.60
    k = track(t, (0, 0), (0.09, 1), (0.24, 0.75), (0.60, 0))
    p = brace(mixed(growl(0), growl(0), 0))
    p.move = p.move + np.array([-0.050, -0.045, -0.060]) * k
    p.roll, p.yaw, p.sway = 9 * k, 9 * k, 20 * k
    p.arch += 9 * k
    p.neck += -16 * k
    p.head += 13 * k
    p.look, p.cock = 26 * k, 16 * k
    p.jaw = 13 + 24 * bump(t, 0.13, 0.08)
    p.ears, p.lids = 78, 16 + 42 * bump(t, 0.10, 0.08)
    p.tail, p.curl = -30 + 52 * k, 5 + 12 * k
    s, tip = p.feet["FR"]
    h = np.sin(np.pi * np.clip(t / 0.34, 0, 1))
    p.feet = dict(p.feet)
    p.feet["FR"] = (s + (-0.045 * h, 0.055 * h, -0.05 * h), 44 * h)
    return p


def howl(t):
    """Throws his head up and sings."""
    up = track(t, (0, 0), (0.95, 1), (4.0, 1), (4.9, 0), (5.2, 0))
    song = ramp(t, 0.95, 1.25) * (1 - ramp(t, 3.75, 4.05))
    q = np.sin(t * 9) * song
    p = Pose()
    p.move = np.array([0, -0.012 - 0.012 * up, -0.030 * up])
    p.hips, p.arch = 1.5 * up, 1.5 - 7 * up
    p.neck = 10 - 40 * up + 1.0 * q
    p.head = 6 - 62 * up + 1.5 * q
    p.jaw = 1 + 17 * song + 1.2 * q
    p.ears, p.lids = 3 + 60 * up, 60 * ramp(t, 0.8, 1.2) * (1 - ramp(t, 4.0, 4.4))
    p.tail, p.wag = 1 - 5 * up, 3 * np.sin(t * 1.2)
    return p


def eat(t):
    """Head down at something on the ground, tearing at it."""
    T = 3.0
    a = TURN * t / T
    pull = bump(t, 1.05, 0.14) + bump(t, 2.35, 0.14)
    p = Pose()
    p.move = np.array([0, -0.085, -0.010 - 0.045 * pull])
    p.hips, p.arch = 9.0, 14 - 2 * pull
    p.neck = 112 - 13 * pull + 1.5 * np.sin(4 * a)
    p.head = 70 - 16 * pull + 3 * np.sin(5 * a)
    p.look, p.cock = 11 * np.sin(2 * a), 9 * np.sin(2 * a + 1)
    p.jaw = 9 + 7 * np.sin(7 * a) * (1 - np.clip(pull, 0, 1)) - 5 * pull
    p.ears, p.lids = 20 + 12 * pull, 14
    p.tail, p.wag, p.curl = 2, 3 * np.sin(a), 0
    for f, dz, dx in (("FL", 0.045, 0.030), ("FR", 0.015, 0.030)):
        s = STAND[f] + (dx * np.sign(STAND[f][0]), 0, dz)
        p.feet[f] = (s, 0.0)
    return p


DIE = 1.7


def die(t):
    """His legs go first. He sinks, tips over onto his side, and his head follows the rest down."""
    g = growl(0)
    sink, over = ramp(t, 0.05, 0.60), ramp(t, 0.36, 0.95)
    knock = bump(t, 0.98, 0.06)  # he hits the ground
    p = Pose()
    p.loose = float(over > 0.35)
    p.roll = 88 * over - 3.5 * bump(t, 1.12, 0.07)
    # The middle of him comes to lie at half his width.
    p.move = np.array([0.0, g.move[1] - 0.235 * sink, g.move[2] + 0.03 * sink])
    low = 0.690 + p.move[1]
    p.move[1] = low * (1 - over) + 0.122 * over + 0.012 * bump(t, 1.12, 0.06) - 0.690
    p.move[0] = -0.24 * over
    p.hips, p.yaw = 3.5 - 8 * sink * (1 - over) + 2 * over, 7 * over
    p.arch, p.sway = 7 + 9 * sink - 10 * over, -9 * over * (1 - 0.4 * ramp(t, 0.95, 1.4))
    flop = ramp(t, 0.62, 1.10)
    p.neck = 44 - 20 * bump(t, 0.16, 0.14) + 10 * sink - 28 * flop
    p.head = 1 - 20 * bump(t, 0.15, 0.12) + 20 * sink - 8 * flop
    p.look, p.cock = 14 * bump(t, 0.2, 0.15) + 8 * flop - 5 * bump(t, 1.15, 0.08), -6 * flop
    p.jaw = track(t, (0, 13), (0.14, 30), (0.5, 16), (1.0, 20), (1.7, 12))
    p.ears = 62 - 34 * ramp(t, 0.9, 1.6)
    p.lids = 16 + 34 * ramp(t, 1.0, 1.6)
    p.tail, p.curl, p.wag = -30 + 44 * sink - 52 * over, 5 * (1 - over), 11 * over - 5 * knock
    # Where the feet end up: he lies on his right side and they lie out before his belly.
    kick = bump(t, 1.22, 0.10) * 0.03
    lie = {"FR": (0.375, 0.040, 0.335), "FL": (0.400, 0.120, 0.205 + kick), "HR": (0.350, 0.040, -0.365), "HL": (0.375, 0.115, -0.250 - kick)}
    for i, f in enumerate(FEET):
        a = g.feet[f][0]
        slip = a + np.array([0.030 * np.sign(a[0]), 0, 0.07 if f[0] == "F" else -0.03]) * sink
        k = ramp(t, 0.42 + 0.05 * (f[1] == "L"), 1.02 + 0.07 * (f[1] == "L"))
        s = slip * (1 - k) + np.array(lie[f]) * k
        s[1] += (0.16 if f[1] == "L" else 0.02) * np.sin(np.pi * k)
        p.feet[f] = (s, 30 * k + 20 * sink * (1 - k) * (f[0] == "H"))
    return p


CLIPS = {"idle": (idle, 6.0), "walk": (walk, WALK[0]), "trot": (trot, TROT[0]), "run": (run, RUN[0]), "stalk": (stalk, STALK[0]), "growl": (growl, 2.4), "bite": (bite, 0.80),
         "crouch": (crouch, CROUCH), "leap": (leap, LEAP), "land": (land, LAND), "hurt": (hurt, 0.60), "howl": (howl, 5.2), "eat": (eat, 3.0), "die": (die, DIE)}
SPEEDS = {"walk": WALK[1], "trot": TROT[1], "run": RUN[1], "stalk": STALK[1]}


def clips():
    out = {}
    for name, (what, T) in CLIPS.items():
        fast = 60 if name in ("run", "leap") else FPS
        n = int(round(T * fast))
        times = np.arange(n + 1) / n * T
        turns, moves, short = {k: [] for k in BONES}, [], 0
        for t in times:
            q, m, s, _ = solve(what(t))
            short += s
            moves.append(m)
            for k in BONES:
                a = q[k].as_quat()
                if turns[k] and np.dot(turns[k][-1], a) < 0:
                    a = -a
                turns[k].append(a)
        jump = max(np.degrees(2 * np.arccos(np.clip(np.abs((np.array(v)[1:] * np.array(v)[:-1]).sum(1)), 0, 1))).max() for v in turns.values())
        who = max(turns, key=lambda k: np.abs(np.diff(np.array(turns[k]), axis=0)).max())
        print("%-7s %.2f s, legs too short %3d times, biggest turn between two pictures %4.1f (%s)" % (name, T, short, jump, who))
        out[name] = (times, {k: np.array(v) for k, v in turns.items()}, {"Hips": np.array(moves)})
    return out


if __name__ == "__main__":
    clips()
