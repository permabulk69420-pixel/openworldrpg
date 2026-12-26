"""How people really walk: source/walks.json, taken from motion capture. From the repo root:

    python3 tools/gait.py <folder with the .bvh files of the CMU library>

Data from mocap.cs.cmu.edu (free for all uses, funded by NSF EIA-0196217), as .bvh by Bruce Hahne.
Of each walk a few whole steps are kept that end as they begin. Lengths are in legs and arms, so that they fit anybody.
Everything is seen from the walker: x to his left, y behind him, z up, as in the people's own rest pose.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

# Who walks like that, which recording, and which of its steps: from which one, and how many.
WALKS = {"guard": ("07_04", 0, 2), "man": ("07_01", 0, 2), "woman": ("82_08", 0, 2), "old": ("37_01", 0, 2)}
FRAMES = 60  # a cycle
B = np.float64([[1, 0, 0], [0, 0, -1], [0, 1, 0]])  # from x left, y up, z ahead


def load(path):
    head, motion = path.read_text().split("MOTION")
    names, parent, off, chans, stack = [], [], [], [], []
    for line in head.splitlines():
        w = line.split()
        if not w:
            continue
        if w[0] in ("ROOT", "JOINT", "End"):
            names.append(w[1] if w[0] != "End" else names[-1] + "_end")
            parent.append(stack[-1] if stack else -1)
            chans.append([])
            off.append(None)
        elif w[0] == "{":
            stack.append(len(names) - 1)
        elif w[0] == "}":
            stack.pop()
        elif w[0] == "OFFSET":
            off[stack[-1]] = [float(x) for x in w[1:4]]
        elif w[0] == "CHANNELS":
            chans[stack[-1]] = w[2:]
    lines = motion.split("\n")
    n, dt = int(re.search(r"\d+", lines[1]).group()), float(lines[2].split()[-1])
    X = np.array([[float(q) for q in s.split()] for s in lines[3 : 3 + n] if s.strip()])[1:]  # the first one is a T
    P, W, k = np.zeros((len(X), len(names), 3)), np.zeros((len(X), len(names), 3, 3)), 0
    for j in range(len(names)):
        turn, at = np.broadcast_to(np.eye(3), (len(X), 3, 3)), np.broadcast_to(off[j], (len(X), 3)).copy()
        for c in chans[j]:
            v = X[:, k]
            k += 1
            if c.endswith("position"):
                if parent[j] < 0:
                    at[:, "XYZ".index(c[0])] = v
            else:
                turn = turn @ about("XYZ".index(c[0]), np.radians(v))
        up = parent[j]
        W[:, j] = turn if up < 0 else W[:, up] @ turn
        P[:, j] = at if up < 0 else P[:, up] + np.einsum("tij,tj->ti", W[:, up], at)
    return names, P * 0.0254 / 0.45, W, dt


def about(axis, a):
    c, s, o, i = np.cos(a), np.sin(a), np.zeros_like(a), np.ones_like(a)
    M = ([i, o, o, o, c, -s, o, s, c], [c, o, s, o, i, o, -s, o, c], [c, -s, o, s, c, o, o, o, i])[axis]
    return np.stack(M, -1).reshape(*a.shape, 3, 3)


def turns(D):
    """Pitch, yaw and roll as people_anim.euler puts them together, in degrees."""
    # euler = Rz(yaw) Rx(pitch) Ry(roll)
    pitch = np.arcsin(np.clip(D[..., 2, 1], -1, 1))
    yaw = np.arctan2(-D[..., 0, 1], D[..., 1, 1])
    roll = np.arctan2(D[..., 2, 0], D[..., 2, 2])
    return np.degrees(np.stack([pitch, yaw, roll], -1))


def closed(x, soft=0.16):
    """The end is brought to the beginning, little by little over the whole of it, and noise is taken out."""
    n = len(x)
    x = x - (x[-1] - x[0]) * (np.arange(n) / (n - 1)).reshape(-1, *[1] * (x.ndim - 1))
    x = x[:-1]
    f = np.fft.rfft(x, axis=0)
    keep = np.exp(-((np.arange(len(f)) / (len(x) * soft)) ** 4)).reshape(-1, *[1] * (x.ndim - 1))
    return np.fft.irfft(f * keep, n=len(x), axis=0)


def take(folder, name, first, many):
    names, P, W, dt = load(next(folder.rglob(name + ".bvh")))
    at = lambda j: P[:, names.index(j)]
    hip = (at("LeftUpLeg") + at("RightUpLeg")) / 2
    # Which way he goes, and where each step of the left foot begins.
    def heading(a, b):
        u = hip[b] - hip[a]
        u[1] = 0
        return u / np.linalg.norm(u)
    ahead = heading(0, -1)
    apart = (at("LeftFoot") - at("RightFoot")) @ ahead
    begins = np.where((apart[:-1] < 0) & (apart[1:] >= 0))[0]
    a, b = begins[first], begins[first + many]
    ahead = heading(a, b)
    C = np.stack([np.cross([0, 1, 0], ahead), [0, 1, 0], ahead])  # into his own: left, up, ahead
    n = FRAMES * many
    t = np.linspace(a, b, n + 1)
    pick = lambda x: np.stack([np.interp(t, np.arange(len(x)), x[:, i]) for i in range(x.shape[1])], 1)
    own = lambda j: pick(at(j) if isinstance(j, str) else j) @ C.T @ B.T
    H = own(hip)
    long = (b - a) * dt
    speed = -(H[-1, 1] - H[0, 1]) / long
    # He stays where he is, and the ground goes by under him at one even pace.
    stays = np.zeros((n + 1, 3))
    stays[:, 1] = H[0, 1] - speed * np.linspace(0, long, n + 1)
    stays[:, 0] = np.linspace(H[0, 0], H[-1, 0], n + 1)
    seg = lambda i, j: np.linalg.norm(own(i) - own(j), axis=1).mean()
    leg = np.mean([seg(s + "UpLeg", s + "Leg") + seg(s + "Leg", s + "Foot") for s in ("Left", "Right")])
    arm = np.mean([seg(s + "Arm", s + "ForeArm") + seg(s + "ForeArm", s + "Hand") for s in ("Left", "Right")])
    out = dict(seconds=long, cycles=many, speed=speed / leg)  # legs a second
    ankles = [own(s + "Foot") for s in ("Left", "Right")]
    low = np.mean([np.sort(q[:, 2])[: n // 4].mean() for q in ankles])
    h = (H - stays) / leg
    h[:, 2] = (H[:, 2] - low) / leg
    h[:, :2] -= h[:-1, :2].mean(0)
    out["hip"] = closed(h)
    turned = lambda j: np.einsum("ij,tjk,kl->til", B @ C, W[np.round(t).astype(int), names.index(j)], B.T)
    base = turns(turned("Hips"))
    chest, head = turns(turned("Spine1")), turns(turned("Head"))
    un = lambda x: np.degrees(np.unwrap(np.radians(x), axis=0))
    for k, x in (("pelvis", base), ("chest", chest), ("head", head)):
        x = closed(un(x))
        out[k] = x - x.mean(0)
    for s, side, q in (("l", "Left", ankles[0]), ("r", "Right", ankles[1])):
        f = (q - stays) / leg
        f[:, 2] = (q[:, 2] - low) / leg
        f[:, :2] -= (H - stays)[:-1, :2].mean(0) / leg
        f = closed(f)
        toe = own(side + "ToeBase") - q
        pitch = np.degrees(np.arctan2(toe[:, 2], np.hypot(toe[:, 0], toe[:, 1])))
        yaw = np.degrees(np.arctan2(toe[:, 0], -toe[:, 1]))
        flat = (f[:, 2] < np.sort(f[:, 2])[n // 3]) & (np.abs(f[:, 1]) < 0.22)
        pitch = closed(pitch)
        out["foot_" + s], out["pitch_" + s] = f, pitch - np.median(pitch[flat])
        out["yaw_" + s] = closed(yaw)
        # When it stands on the ground: the heel or the toes go back no faster than the ground does.
        slip = [np.linalg.norm(np.gradient(x - stays, long / n, axis=0) - [0, speed, 0], axis=1) / speed for x in (q, q + toe)]
        out["down_" + s] = np.clip(closed(np.clip(1.6 - 2.2 * np.minimum(*slip), 0, 1), 0.12), 0, 1)
        A, E, w = own(side + "Arm"), own(side + "ForeArm"), own(side + "Hand")
        out["hand_" + s] = closed((w - A) / arm)
        line = (w - A) / np.linalg.norm(w - A, axis=1, keepdims=True)
        bend = (E - A) - line * np.sum((E - A) * line, 1, keepdims=True)
        out["elbow_" + s] = closed(bend / np.linalg.norm(bend, axis=1, keepdims=True))
    middle = (out["yaw_l"].mean() + out["yaw_r"].mean()) / 2
    for s in "lr":
        out["yaw_" + s] -= middle
    return {k: np.round(x, 4).tolist() if isinstance(x, np.ndarray) else round(float(x), 4) for k, x in out.items()}


if __name__ == "__main__":
    walks = {k: take(Path(sys.argv[1]), *w) for k, w in WALKS.items()}
    for k, w in walks.items():
        f = np.array(w["foot_l"])
        print(k, "%.2f s, %.2f legs a second (%.2f m/s)" % (w["seconds"], w["speed"], w["speed"] * 0.82), "step", np.ptp(f[:, 1]).round(2), "lift", f[:, 2].max().round(2), "pitch", np.min(w["pitch_l"]).round(), np.max(w["pitch_l"]).round(), "yaw", np.mean(w["yaw_l"]).round(), np.mean(w["yaw_r"]).round(),
              "pelvis", np.ptp(w["pelvis"], axis=0).round(1), "chest", np.ptp(w["chest"], axis=0).round(1), "hands", np.ptp(np.array(w["hand_l"])[:, 1]).round(2), np.ptp(np.array(w["hand_r"])[:, 1]).round(2))
    Path("source/walks.json").write_text(json.dumps(walks, separators=(",", ":")))
