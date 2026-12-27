"""Posing: every clip is a function time -> pose parameters; a solver turns parameters into bone
rotations (two-bone IK for arms and legs, grips solved on the fingers).  Directions are Blender's:
the person faces -Y, their right hand is at -X.  A "D" matrix is a bone's world rotation from rest."""
import json
from pathlib import Path

import numpy as np, bpy
from mathutils import Matrix

FPS = 30
I3 = np.eye(3)


def n_(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v) + 1e-12)


def rot(axis, a):
    x, y, z = n_(axis)
    c, s = np.cos(a), np.sin(a)
    return np.array([[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
                     [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
                     [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]])


def frame(d, p):
    """Orthonormal basis (columns) with x along d and y toward p."""
    x = n_(d)
    y = n_(np.asarray(p, float) - x * np.dot(p, x))
    return np.stack([x, y, np.cross(x, y)], 1)


def euler(pitch=0, yaw=0, roll=0):
    """Degrees.  pitch>0 bends forward (toward -Y), yaw>0 turns to the person's left, roll>0 tips to their right."""
    r = np.radians
    return rot((0, 0, 1), r(yaw)) @ rot((1, 0, 0), r(pitch)) @ rot((0, -1, 0), r(roll))


def two_bone(root, target, l1, l2, pole):
    d = target - root
    L = np.linalg.norm(d)
    u = d / (L + 1e-12)
    L = np.clip(L, abs(l1 - l2) + 1e-4, (l1 + l2) * 0.9995)
    a = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    h = np.sqrt(max(l1 * l1 - a * a, 0))
    side = n_(np.asarray(pole, float) - u * np.dot(pole, u))
    mid = root + u * a + side * h
    return mid, root + u * L, side


class Hand:
    """Rest geometry of one hand and the finger curls for gripping a round shaft."""
    def __init__(self, rest, side):
        s = "_" + side
        self.side = side
        w = rest["hand" + s]
        self.wrist = w
        self.f = n_(rest["middle_01" + s] - w)                     # along the fingers
        across = n_(rest["index_01" + s] - rest["pinky_01" + s])   # toward the thumb
        n = n_(np.cross(self.f, across))
        if np.dot(rest["thumb_03" + s] - w, n) < 0:
            n = -n
        self.n = n                                                  # out of the palm
        self.across = n_(across - self.f * np.dot(across, self.f))
        self.flex = n_(np.cross(self.f, self.n))

    def grip(self, radius):
        """Shaft held by this hand: centre and axis (pointing out past the thumb), rest space."""
        span = np.linalg.norm(self.f)
        u = n_(self.across + self.f * 0.22)
        c = self.wrist + self.f * 0.072 + self.n * (0.016 + radius)
        return c, u

    def curls(self, rest, tips, radius=None, relax=(14, 26, 18)):
        """Rotation of every finger bone relative to the hand (cumulative down the finger)."""
        if radius is not None and radius < 0.006:
            return self.fist(rest, tips)
        s = "_" + self.side
        out = {}
        for fi, name in enumerate(("index", "middle", "ring", "pinky", "thumb")):
            names = ["%s_%02d%s" % (name, i, s) for i in (1, 2, 3)]
            pts = [rest[b] for b in names] + [tips[names[2]]]
            acc = I3
            pos = pts[0].copy()
            if name not in ("thumb", "middle"):                  # fingers together, not fanned
                m = tips["middle_03" + s] - rest["middle_01" + s]
                d = tips[names[2]] - pts[0]
                a_ = np.arctan2(np.dot(np.cross(d, m), self.n), np.dot(d, m))
                acc = rot(self.n, a_ * (0.75 if radius else 0.65))
            for k in range(3):
                seg = pts[k + 1] - pts[k]
                if name != "thumb":
                    axis = self.flex
                    if radius is None:
                        ang = np.radians(relax[k] * (0.7 + 0.2 * fi))
                        acc = rot(axis, ang) @ acc
                    else:
                        c, u = self.grip(radius)
                        best = acc
                        for a in range(0, [86, 100, 72][k] + 1, 2):
                            R = rot(axis, np.radians(a)) @ acc
                            q = pos + (R @ seg)[None, :] * np.linspace(0.3, 1, 5)[:, None]
                            d = np.linalg.norm((q - c) - np.outer((q - c) @ u, u), axis=1)
                            if d.min() < radius + 0.0085 and a > 0:
                                break
                            best = R
                        acc = best
                else:
                    if radius is None:
                        acc = rot(n_(np.cross(seg, self.f * 0.2 + self.n)), np.radians([6, 10, 8][k])) @ acc
                    else:
                        c, u = self.grip(radius)
                        want = c + u * 0.012 + self.n * (radius + 0.008) - self.f * 0.004
                        end = pos + acc @ seg
                        full = n_(np.cross(acc @ seg, want - end))
                        best = acc
                        for a in range(0, [32, 40, 40][k] + 1, 2):
                            R = rot(full, np.radians(a)) @ acc
                            q = pos + (R @ seg)[None, :] * np.linspace(0.3, 1, 5)[:, None]
                            d = np.linalg.norm((q - c) - np.outer((q - c) @ u, u), axis=1)
                            if d.min() < radius + 0.0095 and a > 0:
                                break
                            best = R
                        acc = best
                out[names[k]] = acc.copy()
                pos = pos + acc @ seg
        return out


    def fist(self, rest, tips):
        """Nothing in it: the fingers folded into the palm, side by side, and the thumb across them."""
        s = "_" + self.side
        out, at = {}, {}
        for fi, name in enumerate(("index", "middle", "ring", "pinky")):
            names = ["%s_%02d%s" % (name, i, s) for i in (1, 2, 3)]
            pts = [rest[b] for b in names] + [tips[names[2]]]
            # First straight, and beside each other.
            d = n_(pts[3] - pts[0])
            flat = n_(self.f - self.across * (fi - 1) * 0.035)
            axis = np.cross(d, flat)
            acc = rot(n_(axis), np.arcsin(np.clip(np.linalg.norm(axis), 0, 1)))
            pos = pts[0].copy()
            # They converge on the root of the thumb.
            flex = n_(self.flex + self.f * (fi - 1) * 0.05)
            at[name] = [pos]
            total = 0.0
            for k, bend in enumerate((80 + 2 * fi, 180, 236)):
                seg = pts[k + 1] - pts[k]
                now = acc @ seg
                lies = np.degrees(np.arctan2(np.dot(now, self.n), np.dot(now, self.f)))
                turn = (bend - lies - total + 180) % 360 - 180 if k == 0 else bend - ((lies + 360) % 360)
                acc = rot(flex, np.radians(turn)) @ acc
                pos = pos + acc @ seg
                out[names[k]] = acc.copy()
                at[name].append(pos)
        names = ["thumb_%02d%s" % (i, s) for i in (1, 2, 3)]
        pts = [rest[b] for b in names] + [tips[names[2]]]
        middle = lambda q, k: at[q][1] * (1 - k) + at[q][2] * k
        want = middle("index", 0.55) * 0.35 + middle("middle", 0.45) * 0.65 + self.n * 0.0160
        most = np.radians([48, 40, 55])
        own = [I3, I3, I3]
        for _ in range(60):
            for k in (2, 1, 0):
                acc, pos, joints, turned = I3, pts[0].copy(), [], []
                for j in range(3):
                    acc = acc @ own[j]
                    joints.append(pos)
                    turned.append(acc)
                    pos = pos + acc @ (pts[j + 1] - pts[j])
                a, b = n_(pos - joints[k]), n_(want - joints[k])
                c = np.cross(a, b)
                if np.linalg.norm(c) < 1e-6:
                    continue
                step = rot(n_(c), min(np.arcsin(np.clip(np.linalg.norm(c), 0, 1)), 0.12))
                before = turned[k - 1] if k else I3
                new = before.T @ step @ turned[k]
                if np.arccos(np.clip((np.trace(new) - 1) / 2, -1, 1)) < most[k]:
                    own[k] = new
        acc = I3
        for k in range(3):
            acc = acc @ own[k]
            out[names[k]] = acc.copy()
        return out


class Rig:
    def __init__(self, body):
        self.bones = body.bones
        self.parent = body.parent
        self.rest = body.head
        self.tail = body.tail
        self.hands = {s: Hand(self.rest, s) for s in "lr"}
        self.grips = {}          # side -> shaft radius, for gripping hands
        self._curl = {}

    def curl(self, side, radius, loose=1.0):
        """loose scales how far a free hand's fingers curl: 0 is a flat hand."""
        key = (side, radius, loose)
        if key not in self._curl:
            self._curl[key] = self.hands[side].curls(self.rest, self.tail, radius,
                                                     relax=tuple(a * loose for a in (14, 26, 18)))
        return self._curl[key]

    def solve(self, P):
        """P: dict of pose parameters -> (D per bone, pelvis offset, joint positions)."""
        R = self.rest
        D = {b: I3 for b in self.bones}
        step = P.get("step")
        if step:                                                 # lengths in legs: see walking()
            leg = sum(np.linalg.norm(R[a] - R[b]) for a, b in (("calf_l", "thigh_l"), ("foot_l", "calf_l")))
            at = np.asarray(step["hip"]) * leg
            P = dict(P, hip=np.asarray(P.get("hip", (0, 0, 0)), float) + (at[0], at[1], R["foot_l"][2] + at[2] - R["thigh_l"][2]))
        pos = {"Root": R["Root"], "pelvis": R["pelvis"] + np.asarray(P.get("hip", (0, 0, 0)), float)}

        def child(b):
            p = self.parent[b]
            pos[b] = pos[p] + D[p] @ (R[b] - R[p])

        pel = np.asarray(P.get("pelvis", (0, 0, 0)), float)      # pitch, yaw, roll in degrees
        sp = np.asarray(P.get("spine", (0, 0, 0)), float)
        D["pelvis"] = euler(*pel)
        for i, b in enumerate(("spine_01", "spine_02", "spine_03")):
            D[b] = euler(*(pel + sp * (i + 1) / 3))
            child(b)
        head = np.asarray(P.get("head", (0, 0, 0)), float)       # relative to the chest
        chest = pel + sp
        child("neck_01")
        D["neck_01"] = euler(*(chest + head * 0.4))
        child("head")
        D["head"] = euler(*(chest + head))
        blink = float(P.get("blink", 0.0))
        gaze = P.get("gaze", (0.0, 0.0))
        for s in "lr":
            if "eye_" + s in D:
                child("eye_" + s)
                D["eye_" + s] = D["head"] @ euler(gaze[0], gaze[1], 0)
                child("lid_" + s)
                D["lid_" + s] = D["head"] @ rot((1, 0, 0), np.radians(36.0 * blink))
            sg = 1 if s == "l" else -1
            c, u, f, h = "clavicle_" + s, "upperarm_" + s, "lowerarm_" + s, "hand_" + s
            child(c)
            sh = P.get("shrug_" + s, 0.0)
            D[c] = D["spine_03"] @ rot((0, 1, 0), -sg * np.radians(sh))
            child(u)
            hand = self.hands[s]
            radius = self.grips.get(s) if ("grip_" + s in P or s == "r") else None
            if P.get("open_" + s):
                radius = None
            if "grip_" + s in P:          # (position of the shaft's centre, its direction, palm normal)
                gp, gd, pn = P["grip_" + s]
                c0, u0 = hand.grip(radius or 0.017)
                Dh = frame(gd, pn) @ frame(u0, hand.n).T
                wrist = np.asarray(gp, float) - Dh @ (c0 - hand.wrist)
            elif "swing_" + s in P:       # (wrist from the shoulder, in arms; how far out; palm normal)
                far, out, pn = P["swing_" + s]
                l1, l2 = np.linalg.norm(R[f] - R[u]), np.linalg.norm(R[h] - R[f])
                wrist = pos[u] + np.asarray(far) * (l1 + l2) + np.array([sg * out, 0, 0])
                elbow, wrist, _ = two_bone(pos[u], wrist, l1, l2, P["elbow_" + s])
                Dh = frame(n_(wrist - elbow) + np.array([0, 0, -0.35]), pn) @ frame(hand.f, hand.n).T
            else:                          # (wrist position, finger direction, palm normal)
                wp, fd, pn = P["hand_" + s]
                Dh = frame(fd, pn) @ frame(hand.f, hand.n).T
                wrist = np.asarray(wp, float)
            l1 = np.linalg.norm(R[f] - R[u])
            l2 = np.linalg.norm(R[h] - R[f])
            pole = P.get("elbow_" + s, (sg * 0.6, 0.7, -0.4))
            elbow, wrist, side = two_bone(pos[u], wrist, l1, l2, pole)
            back = np.array([0, 1.0, 0])
            D[u] = frame(elbow - pos[u], side) @ frame(R[f] - R[u], back).T
            pos[f] = elbow
            D[f] = frame(wrist - elbow, side) @ frame(R[h] - R[f], back).T
            # carry half of the wrist's twist into the forearm
            ax = n_(R[h] - R[f])
            rel = D[f].T @ Dh
            v = np.array([rel[2, 1] - rel[1, 2], rel[0, 2] - rel[2, 0], rel[1, 0] - rel[0, 1]])
            w = np.sqrt(max(1 + np.trace(rel), 1e-9)) / 2
            tw = 2 * np.arctan2(np.dot(v / (4 * w), ax), w)
            tw = (tw + np.pi) % (2 * np.pi) - np.pi
            D[f] = D[f] @ rot(ax, tw * 0.6)
            pos[h] = wrist
            D[h] = Dh
            curl = self.curl(s, radius, round(float(P.get("curl_" + s, 1.0)), 1))
            for name in ("index", "middle", "ring", "pinky", "thumb"):
                for i in (1, 2, 3):
                    b = "%s_%02d_%s" % (name, i, s)
                    D[b] = Dh @ curl[b]
                    child(b)
            # legs
            t, c_, ft, ball = "thigh_" + s, "calf_" + s, "foot_" + s, "ball_" + s
            child(t)
            if step:
                self.tread(s, step, leg, D, pos)
                continue
            off = P.get("foot_" + s, (0, 0, 0))                   # offset from the rest ankle
            yaw = P.get("footyaw_" + s, sg * 8.0)
            ank = R[ft] + np.asarray(off, float)
            a0 = n_(R[ball] - R[ft])
            cur = np.degrees(np.arctan2(a0[0], -a0[1]))
            Df = rot((0, 0, 1), np.radians(yaw - cur))
            heel = P.get("heel_" + s, 0.0)
            if heel:                                              # heel raised, turning on the ball
                Rh = rot(np.cross((0, 0, 1), Df @ a0), np.radians(-heel))
                Rh = rot(Df @ np.array([1.0, 0, 0]), np.radians(heel))
                bpos = ank + Df @ (R[ball] - R[ft])
                Df = Rh @ Df
                ank = bpos - Df @ (R[ball] - R[ft])
            l1 = np.linalg.norm(R[c_] - R[t])
            l2 = np.linalg.norm(R[ft] - R[c_])
            fwd = rot((0, 0, 1), np.radians(yaw)) @ np.array([0, -1.0, 0])
            knee, ank2, side = two_bone(pos[t], ank, l1, l2, fwd)
            D[t] = frame(knee - pos[t], side) @ frame(R[c_] - R[t], (0, -1, 0)).T
            pos[c_] = knee
            D[c_] = frame(ank2 - knee, side) @ frame(R[ft] - R[c_], (0, -1, 0)).T
            pos[ft] = ank2
            D[ft] = Df
            child(ball)
            D[ball] = rot((0, 0, 1), np.radians(yaw - cur))
        if "prop" in D:                                          # a loose thing: (where its middle is, its axis)
            at, axis = P.get("prop", (R["prop"], (0, 0, 1)))
            pos["prop"] = np.asarray(at, float)
            rest_axis = n_(self.tail["prop"] - R["prop"])
            a = np.cross(rest_axis, n_(axis))
            s_ = np.linalg.norm(a)
            D["prop"] = rot(a, np.arctan2(s_, np.dot(rest_axis, n_(axis)))) if s_ > 1e-6 else I3
        return D, pos["pelvis"] - R["pelvis"], pos

    def tread(self, s, step, leg, D, pos):
        """A leg in a walk: the heel comes down first, the foot rolls over the ball, and the toes stay behind on the ground."""
        R, (f, pitch, yaw, down) = self.rest, step[s]
        t, c_, ft, ball = "thigh_" + s, "calf_" + s, "foot_" + s, "ball_" + s
        a0 = n_(R[ball] - R[ft])
        turn = rot((0, 0, 1), np.radians(yaw) - np.arctan2(a0[0], -a0[1]))
        side_ = rot((0, 0, 1), np.radians(yaw)) @ np.array([1.0, 0, 0])
        Df = rot(side_, np.radians(-pitch)) @ turn
        ank = np.array([f[0] * leg, R["thigh_" + s][1] + f[1] * leg, R[ft][2] + f[2] * leg])
        heel, under = np.array([0, 0.045, -R[ft][2]]), R[ball] - R[ft]
        under = np.array([under[0], under[1], -R[ft][2]])
        low = min((Df @ heel)[2], (Df @ under)[2])               # the lowest of the sole, from the ankle
        ank[2] += (-low - ank[2]) * down
        ank[2] = max(ank[2], -low)
        l1, l2 = np.linalg.norm(R[c_] - R[t]), np.linalg.norm(R[ft] - R[c_])
        fwd = rot((0, 0, 1), np.radians(yaw * 0.6)) @ np.array([0, -1.0, 0])
        knee, ank, side = two_bone(pos[t], ank, l1, l2, fwd)
        D[t] = frame(knee - pos[t], side) @ frame(R[c_] - R[t], (0, -1, 0)).T
        D[c_] = frame(ank - knee, side) @ frame(R[ft] - R[c_], (0, -1, 0)).T
        D[ft] = Df
        pos[c_], pos[ft], pos[ball] = knee, ank, ank + Df @ (R[ball] - R[ft])
        off = np.clip((ank + Df @ under)[2] / 0.05, 0, 1) if pitch < 0 else 1.0
        D[ball] = rot(side_, np.radians(-pitch * off)) @ turn


# ---------------------------------------------------------------- walking
WALKS = json.loads(Path("source/walks.json").read_text())


def walking(name, leg, speed=None, out=(0.0, 0.0), lean=1.0, swing=1.0, twist=1.0, roll=0.85, stride=0.9, tall=0.022):
    """(seconds, function of time) of a captured walk (tools/gait.py). leg is how long theirs is, speed what they really
    go at in metres a second; the clip is made as long as that takes, so that the feet stay where they are put.
    stride shortens the steps, and tall lifts the hips by so many legs, for straighter knees."""
    W = {k: np.array(x) for k, x in WALKS[name].items()}
    ground = W["seconds"] * W["speed"] * leg * stride
    for k in ("foot_l", "foot_r", "hip"):
        W[k] = W[k] * (1, stride, 1) + (0, 0, tall if k == "hip" else 0)
    dur = round(ground / speed * FPS) / FPS if speed else round(float(W["seconds"]) * FPS) / FPS
    n = len(W["hip"])

    def at(k, t):
        u = (t / dur * n) % n
        i = int(u)
        return W[k][i] + (W[k][(i + 1) % n] - W[k][i]) * (u - i)

    def pose(t):
        pelvis, chest, head = at("pelvis", t) * twist, at("chest", t) * twist, at("head", t) * 0.6
        P = dict(step=dict(hip=at("hip", t)), pelvis=pelvis + (1.0, 0, 0), spine=chest - pelvis + (lean, 0, 0), head=head - chest - (lean, 0, 0),
                 shrug_l=0.0, shrug_r=0.0)
        for s, sg, o in (("l", 1, out[0]), ("r", -1, out[1])):
            P["step"][s] = (at("foot_" + s, t), float(at("pitch_" + s, t)) * roll, float(at("yaw_" + s, t)) * 0.5 + sg * 4.0, float(at("down_" + s, t)))
            hand, mean = at("hand_" + s, t), W["hand_" + s].mean(0)
            P["swing_" + s] = (mean + (hand - mean) * swing, o, np.array([-sg, 0.25, 0.0]))
            P["elbow_" + s] = at("elbow_" + s, t) + (sg * 0.25, 0.1, 0)
        return P

    pose.speed = ground / dur
    return dur, pose


def carried(P, name, leg, at, height=1.30, tall=0.022):
    """Where something held at `at` goes in a walk made by walking(): along with the body, turning about its middle at that height."""
    turn = euler(*(P["pelvis"] + P["spine"] * (0.2 if height < 1.1 else 1.0)))
    mid = np.array([0, 0, height])
    hip = P["step"]["hip"]
    rise = hip[2] - np.mean(WALKS[name]["hip"], axis=0)[2] - tall
    return turn @ (np.asarray(at, float) - mid) + mid + np.array([hip[0] * leg, 0, rise * leg])


# ---------------------------------------------------------------- keyframes
def _lerp(a, b, t):
    if isinstance(a, (tuple, list)) and len(a) and isinstance(a[0], (tuple, list, np.ndarray)):
        return tuple(_lerp(x, y, t) for x, y in zip(a, b))
    return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


def keys(base, K, t, loop=None):
    """K: [(time, {overrides}), ...] with monotone cubic easing between keys."""
    full = [(tm, {**base, **d}) for tm, d in K]
    if loop:
        t = t % loop
        if full[-1][0] < loop:
            full.append((loop, full[0][1]))
    i = 0
    while i < len(full) - 2 and t >= full[i + 1][0]:
        i += 1
    (t0, a), (t1, b) = full[i], full[i + 1]
    x = np.clip((t - t0) / max(t1 - t0, 1e-6), 0, 1)
    x = x * x * (3 - 2 * x)
    out = dict(a)
    for k in set(a) | set(b):
        out[k] = _lerp(a.get(k, base.get(k, 0.0)), b.get(k, base.get(k, 0.0)), x)
    return out


# ---------------------------------------------------------------- the living face
def blink_times(dur):
    """Irregular blinks, about one in three seconds; none in a short action."""
    if dur < 2.5:
        return []
    n = max(1, int(round(dur / 3.0)))
    return [(i + 0.3 + 0.45 * ((i * 0.618 + 0.17) % 1)) / n * dur for i in range(n)]


def face(t, dur):
    blink = 0.0
    for b in blink_times(dur):
        x = t - b
        if -0.075 < x <= 0:
            blink = max(blink, 1 + x / 0.075)
        elif 0 < x < 0.17:
            blink = max(blink, 1 - x / 0.17)
    # the eyes rest on one spot, then flick to the next
    n = max(1, int(round(dur / 1.3)))
    spots = [(((i * 0.754 + 0.3) % 1 - 0.5) * 3.0, ((i * 0.569 + 0.41) % 1 - 0.5) * 9.0) for i in range(n)]
    spots[0] = (0.0, 0.0)
    u = (t / dur * n) % n
    i = int(u)
    k = np.clip((u - i) * (dur / n) / 0.09, 0, 1)
    a, b = np.array(spots[i - 1]), np.array(spots[i])
    return blink, tuple(a + (b - a) * k)


# ---------------------------------------------------------------- into Blender
def make_armature(body, name):
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    E = {}
    for b in body.bones:
        e = arm.edit_bones.new(b)
        h = body.head[b]
        t = body.tail[b]
        if np.linalg.norm(t - h) < 0.01:
            t = h + np.array([0, 0, 0.05])
        e.head, e.tail = tuple(h), tuple(t)
        e.roll = 0
        if body.parent[b]:
            e.parent = E[body.parent[b]]
        E[b] = e
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def bake_clips(arm, rig, clips):
    """clips: {name: (seconds, fn(t) -> params)}.  Keys every bone at 30 fps."""
    Rr = {b: np.array(arm.data.bones[b].matrix_local.to_3x3()) for b in rig.bones}
    arm.animation_data_create()
    for name, (dur, fn) in clips.items():
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        arm.animation_data.action = act
        n = int(round(dur * FPS))
        prev = {}
        for f in range(n + 1):
            tm = f / FPS if f < n else 0.0 if loops(name) else dur
            P = dict(fn(tm))
            blink, gaze = face(tm, dur)
            P.setdefault("blink", blink)
            P.setdefault("gaze", gaze if loops(name) else (0.0, 0.0))
            D, hip, at = rig.solve(P)
            for b in rig.bones:
                p = rig.parent[b]
                Dp = D[p] if p else I3
                q = Matrix((Rr[b].T @ (Dp.T @ D[b]) @ Rr[b]).tolist()).to_quaternion()
                if b in prev:
                    q.make_compatible(prev[b])
                prev[b] = q
                pb = arm.pose.bones[b]
                pb.rotation_quaternion = q
                pb.keyframe_insert("rotation_quaternion", frame=f, group=b)
                if b in ("pelvis", "prop"):
                    pb.location = tuple(Rr[b].T @ (hip if b == "pelvis" else at[b] - rig.rest[b]))
                    pb.keyframe_insert("location", frame=f, group=b)
        arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)


def loops(name):
    return name in ("idle", "guard", "work", "walk", "wipe", "lean", "drink", "talk", "eat", "listen", "doze", "warm", "idle_torch", "walk_torch")
