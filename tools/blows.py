"""How people really box: pit/blows.json, taken from motion capture. From the repo root:

    python3 tools/blows.py <folder with the .bvh files of the CMU library>

Data from mocap.cs.cmu.edu (free for all uses, funded by NSF EIA-0196217), as .bvh by Bruce Hahne.
Everything is seen from the fighter: x to his left, y up, z towards the other man, as in the game. Lengths are in legs and arms, so
that they fit anybody. He stands with his left foot in front; who boxed the other way round is mirrored.
"""
import json
import sys
from pathlib import Path

import numpy as np

from gait import load

# Which recording, which hand struck there, when its fist was fastest, and is it mirrored. `back` and `home`: seconds before the fist
# is furthest back that it begins, and after it lands that he is covered again.
BLOWS = {
    "straight_l": ("15_13", "R", 24.72, True, 0.42, 0.50),
    "straight_r": ("13_17", "R", 14.49, False, 0.42, 0.50),
    "hook_l": ("15_13", "R", 13.29, True, 0.45, 0.50),
    "hook_r": ("17_10", "R", 19.06, False, 0.40, 0.45),
    "ribs_l": ("13_17", "L", 20.38, False, 0.42, 0.50),
    "ribs_r": ("13_17", "R", 29.57, False, 0.40, 0.50),
    "heavy_l": ("15_13", "R", 43.47, True, 0.50, 0.60),
    "heavy_r": ("17_10", "R", 17.98, False, 0.45, 0.60, 0.045),  # it comes from far below, and lands on its way up
}
GUARD = ("13_18", 3.7, 5.1)
RATE = 60


def smooth(x, dt, cut):
    """Whatever is quicker than `cut` times a second is noise."""
    k = np.arange(-int(0.35 / cut / dt * 3), int(0.35 / cut / dt * 3) + 1) * dt
    g = np.exp(-0.5 * (k * cut * 2.7) ** 2)
    g /= g.sum()
    pad = len(k) // 2
    y = np.concatenate([np.repeat(x[:1], pad, 0), x, np.repeat(x[-1:], pad, 0)])
    return np.stack([np.convolve(y[:, i], g, "valid") for i in range(y.shape[1])], 1)


def euler(M):
    """Pitch, yaw and roll as fighter.gd puts them together: Y(yaw) X(pitch) Z(roll), in degrees."""
    pitch = np.arcsin(np.clip(-M[..., 1, 2], -1, 1))
    yaw = np.arctan2(M[..., 0, 2], M[..., 2, 2])
    roll = np.arctan2(M[..., 1, 0], M[..., 1, 1])
    return np.degrees(np.unwrap(np.stack([pitch, yaw, roll], -1), axis=0))


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-9)


class Man:
    """A stretch of a recording, turned so that z is `ahead` and mirrored if need be."""

    def __init__(self, folder, name, a, b, mirrored, ahead=None):
        n, P, W, dt = load(next(folder.rglob(name + ".bvh")))
        a, b = max(0, int(a / dt)), min(len(P), int(b / dt))
        P, W = P[a:b].copy(), W[a:b].copy()
        if mirrored:
            other = [n.index(j.replace("Left", "#").replace("Right", "Left").replace("#", "Right")) for j in n]
            other = [o if n[j].startswith(("Left", "Right")) else j for j, o in enumerate(other)]
            M = np.diag([-1.0, 1, 1])
            P, W = (P @ M)[:, other], (M @ W @ M)[:, other]
        self.n, self.P, self.W, self.dt = n, P, W, dt
        if ahead is not None:
            self.turn(ahead)

    def turn(self, ahead):
        ahead = unit(np.asarray(ahead) * [1, 0, 1])
        C = np.stack([np.cross([0, 1, 0], ahead), [0, 1, 0], ahead])
        self.P, self.W = self.P @ C.T, C @ self.W

    def at(self, j):
        return self.P[:, self.n.index(j)]

    def of(self, j):
        return self.W[:, self.n.index(j)]

    def everything(self):
        d, at, seg = {}, self.at, lambda i, j: np.linalg.norm(self.at(i) - self.at(j), axis=1).mean()
        leg = np.mean([seg(s + "UpLeg", s + "Leg") + seg(s + "Leg", s + "Foot") for s in ("Left", "Right")])
        arm = np.mean([seg(s + "Arm", s + "ForeArm") + seg(s + "ForeArm", s + "Hand") for s in ("Left", "Right")])
        hips = (at("LeftUpLeg") + at("RightUpLeg")) / 2
        ankles = [at("LeftFoot"), at("RightFoot")]
        low = np.mean([np.sort(q[:, 1])[: max(4, len(q) // 5)].mean() for q in ankles])
        middle = (ankles[0] + ankles[1]) / 2
        hip = (hips - middle) / leg
        hip[:, 1] = (hips[:, 1] - low) / leg
        d["hip"] = smooth(hip, self.dt, 9)
        T = {k: euler(self.of(j)) for k, j in (("pelvis", "Hips"), ("chest", "Spine1"), ("head", "Head"))}
        for k, x in T.items():
            d[k] = smooth(x, self.dt, 10)
        chest = self.n.index("Spine1")
        for s, side, sg, ankle in (("l", "Left", 1.0, ankles[0]), ("r", "Right", -1.0, ankles[1])):
            # Where the shoulder would be if it only went with the chest: how far it comes forward by itself is part of the reach.
            A = at(side + "Arm")
            own = np.einsum("tji,tj->ti", self.of("Spine1"), A - self.P[:, chest])
            own = np.einsum("tij,j->ti", self.of("Spine1"), np.median(own, 0)) + self.P[:, chest]
            w = at(side + "Hand")
            E = at(side + "ForeArm")
            line = unit(w - A)
            bend = (E - A) - line * np.sum((E - A) * line, 1, keepdims=True)
            d["wrist_" + s] = smooth((w - own) / arm, self.dt, 14)
            d["elbow_" + s] = unit(smooth(bend / arm + 1e-6, self.dt, 9))
            H = self.of(side + "Hand")
            d["points_" + s] = unit(smooth(H @ np.array([sg, 0, 0]), self.dt, 9))
            d["thumb_" + s] = unit(smooth(H @ np.array([0, 0, 1.0]), self.dt, 9))
            toe = at(side + "ToeBase") - ankle
            d["foot_" + s] = smooth(np.stack([np.degrees(np.unwrap(np.arctan2(toe[:, 0], toe[:, 2]))), np.degrees(np.arctan2(toe[:, 1], np.hypot(toe[:, 0], toe[:, 2])))], 1), self.dt, 9)
            d["ankle_" + s] = (ankle - middle) / leg
        return d


def take(folder, name, hand, t, mirrored, before, after, later=0.0):
    m = Man(folder, name, t - 1.6, t + 1.4, mirrored)
    mid = int(min(t, 1.6) / m.dt)
    side = {"L": "Left", "R": "Right"}[hand if not mirrored else {"L": "R", "R": "L"}[hand]]
    # He strikes at whoever stands in front of him.
    hips = m.at("Hips")
    out = (m.at(side + "Hand") - hips) * [1, 0, 1]
    near = slice(mid - 12, mid + 30)
    k = mid - 12 + int(np.argmax(np.linalg.norm(out[near], axis=1)))
    ahead = out[k]
    m.turn(ahead)
    d = m.everything()
    z = (m.at(side + "Hand") - hips)[:, 2]
    far = mid - 10 + int(np.argmax(z[mid - 10 : mid + 36]))
    low = max(0, far - int(0.6 / m.dt))
    first = low + int(np.argmin(z[low:far]))
    # It lands just before the arm is as long as it gets.
    lands = first + int(np.argmax(z[first:far] > z[first] + (z[far] - z[first]) * 0.93)) + int(later / m.dt)
    a, b = max(0, first - int(before / m.dt)), min(len(z) - 1, lands + int(after / m.dt))
    ts = np.arange(a, b, 1 / RATE / m.dt)
    pick = lambda x: np.stack([np.interp(ts, np.arange(len(x)), x[:, i]) for i in range(x.shape[1])], 1)
    out = {k: pick(x) for k, x in d.items()}
    out["at"] = [round(float((q - a) * m.dt), 3) for q in (first, lands)]
    out["long"] = round(float((b - a) * m.dt), 3)
    return out, m


def closed(x):
    """The end is brought to the beginning, little by little."""
    n = len(x)
    return (x - (x[-1] - x[0]) * (np.arange(n) / (n - 1))[:, None])[:-1]


def waiting(folder, name, a, b):
    """On his toes, with both fists up."""
    m = Man(folder, name, a, b, False)
    m.turn(((m.at("LeftHand") + m.at("RightHand")) / 2 - m.at("Hips")).mean(0))
    d = m.everything()
    ts = np.arange(0, len(m.P) - 1, 1 / RATE / m.dt)
    pick = lambda x: np.stack([np.interp(ts, np.arange(len(x)), x[:, i]) for i in range(x.shape[1])], 1)
    # From where it comes round again best.
    q = np.concatenate([pick(d[k]) * w for k, w in (("hip", 6), ("pelvis", 0.02), ("chest", 0.02), ("wrist_l", 2), ("wrist_r", 2))], 1)
    v = np.gradient(q, axis=0) * 8
    q = np.concatenate([q, v], 1)
    best = min(((np.linalg.norm(q[i] - q[j]), i, j) for i in range(0, len(q)) for j in range(i + int(0.75 * RATE), len(q))))
    out = {k: closed(pick(x)[best[1] : best[2] + 1]) for k, x in d.items()}
    out["long"] = round((best[2] - best[1]) / RATE, 3)
    print("guard", best, out["long"], "s, bob", np.ptp(out["hip"][:, 1]).round(3), "ankles", out["ankle_l"].mean(0).round(2), out["ankle_r"].mean(0).round(2), "feet", out["foot_l"].mean(0).round(), out["foot_r"].mean(0).round())
    return out


def flat(folder, name, mirrored, cache={}):
    """How much lower the toes are than the ankles in a foot that lies flat, in degrees. Left, right."""
    if (name, mirrored) not in cache:
        m = Man(folder, name, 0, 1e9, mirrored)
        q = []
        for s in ("Left", "Right"):
            t, a = m.at(s + "ToeBase"), m.at(s + "Foot")
            q.append(np.degrees(np.arctan2(t[:, 1] - a[:, 1], np.linalg.norm((t - a) * [1, 0, 1], axis=1))))
        cache[name, mirrored] = [float(np.percentile(x, 88)) for x in q]
    return cache[name, mirrored]


KEYS = ["hip", "pelvis", "spine", "wrist_l", "wrist_r", "points_l", "points_r", "thumb_l", "thumb_r", "elbow_l", "elbow_r", "feet"]


def ready(o, level):
    """One list for every frame: KEYS, three numbers each. feet: how far each has turned since the beginning, and nothing; lift:
    how far each heel is off the ground."""
    o["spine"] = o["chest"] - o["pelvis"]
    n = len(o["hip"])
    yaw = [o["foot_" + s][:, 0] for s in "lr"]
    lift = [np.clip(f - o["foot_" + s][:, 1], 0, 60) for s, f in zip("lr", level)]
    o["feet"] = np.stack([yaw[0], yaw[1], np.zeros(n)], 1)
    rows = np.concatenate([np.round(o[k], 1 if k in ("pelvis", "spine", "feet") else 3) for k in KEYS] + [np.round(np.stack([*lift, np.zeros(n)], 1), 1)], 1)
    d = {"long": o["long"], "frames": rows.tolist()}
    if "at" in o:
        d["back"], d["lands"] = o["at"]
    return d


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    out = {"rate": RATE, "guard": ready(waiting(folder, *GUARD), flat(folder, GUARD[0], False))}
    for k, w in BLOWS.items():
        o, m = take(folder, *w)
        out[k] = ready(o, flat(folder, w[0], w[3]))
        i, j = [int(q * RATE) for q in o["at"]]
        print(k, "back", o["at"][0], "lands", o["at"][1], "of", o["long"], "hips turn", *(int(o["pelvis"][q][1]) for q in (0, i, j)), "chest", *(int(o["chest"][q][1]) for q in (0, i, j)), "feet", *(np.round(o["feet"][q][:2]).tolist() for q in (0, i, j)))
    Path("pit/blows.json").write_text(json.dumps(out, separators=(",", ":")))
    print(Path("pit/blows.json").stat().st_size // 1024, "KB")
