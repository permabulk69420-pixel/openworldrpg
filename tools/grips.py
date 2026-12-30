"""Works out how each hand closes on each thing it holds, so that no finger goes through it and none hangs in the air.

The palm is laid against the handle, then every finger is closed joint by joint until its own skin touches, as real
fingers do. Many ways of laying the handle in the palm are tried and the snuggest is kept. Everything is measured on the
hand's real mesh, filled in between its corners. First: godot --headless --xr-mode off --script tools/grips.gd
Writes player/hands/grips.gd: for each hand and handle where the handle lies in the hand (x where the knuckles look, y
along the handle to the thumb's side; for an arrow -z is where it points) and how far each joint bends.
"""

import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
SKIN = 0.0010  # flesh gives this much
FINGERS = ("index", "middle", "ring", "pinky")


def mat(a):
    return np.vstack([np.reshape(a, (3, 4)), [0, 0, 0, 1]])


def slerp(a, b, t):
    d = np.dot(a, b)
    if d < 0:
        b, d = -b, -d
    if d > 0.9995:
        q = a + (b - a) * t
    else:
        w = np.arccos(d)
        q = (np.sin((1 - t) * w) * a + np.sin(t * w) * b) / np.sin(w)
    return q / np.linalg.norm(q)


def turn(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def about(axis, a):
    k = axis / np.linalg.norm(axis)
    c = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(a) * c + (1 - np.cos(a)) * c @ c


unit = lambda v: v / np.linalg.norm(v)


class Hand:
    def __init__(self, d, side):
        self.side, self.d = side, d
        self.names = [b["name"] for b in d["bones"]]
        self.parent = [b["parent"] for b in d["bones"]]
        self.pose = [mat(b["pose"]) for b in d["bones"]]
        self.joint = {v["bone"]: (k, [np.array(q) for q in v["q"]]) for k, v in d["joints"].items()}
        self.into = mat(d["into"])
        binds = [(b, mat(m) @ mat(d["mesh_at"])) for b, m in d["binds"]]
        v = np.array(d["verts"]).reshape(-1, 3)
        n = len(v)
        per = len(d["bidx"]) // n
        idx, w = np.array(d["bidx"]).reshape(n, per), np.array(d["w"]).reshape(n, per)
        W = np.zeros((n, len(self.names)))
        B = np.zeros((len(self.names), 4, 4))
        for i, (b, m) in enumerate(binds):
            B[b] = m
        for j in range(per):
            np.add.at(W, (np.arange(n), [binds[i][0] for i in idx[:, j]]), w[:, j])
        # Points all over the skin, a few millimetres apart.
        tri = np.array(d["index"]).reshape(-1, 3)
        k = 5
        bary = np.array([(i / k, j / k, 1 - (i + j) / k) for i in range(k + 1) for j in range(k + 1 - i)])
        self.p = np.einsum("bk,tkc->tbc", bary, v[tri]).reshape(-1, 3)
        self.W = np.einsum("bk,tkc->tbc", bary, W[tri]).reshape(-1, len(self.names))
        self.B = B
        most = self.W.argmax(1)
        # Which finger and which of its bones each point belongs to.
        self.part = np.full(len(most), -1)
        self.bone_of = most
        tag = {b: self.joint[b][0] for b in self.joint}
        self.finger = np.array([(tag.get(b) or "").rstrip("0123") or "palm" for b in most])
        self.link = np.array([int(tag[b][-1]) if b in tag else 0 for b in most])
        self.finger[self.link == 0] = "palm"
        self.local = np.einsum("bij,pj->pbi", B[:, :3, :], np.c_[self.p, np.ones(len(self.p))])
        rest = self.bones({})
        at = lambda n: rest[self.names.index(f"b_{side[0]}_{n}")][:3, 3]
        self.reach = unit(at("middle1") - at("hand"))
        across = at("index1") - at("pinky1")
        self.up = unit(across - self.reach * (across @ self.reach))
        n = np.cross(self.reach, self.up)
        self.palm = n if (at("thumb3") - at("hand")) @ n > 0 else -n
        self.root = (at("index1") + at("middle1") + at("ring1") + at("pinky1")) / 4

    def bones(self, bends):
        out = []
        for i, p in enumerate(self.parent):
            m = self.local_of(i, bends)
            out.append(m if p < 0 else out[p] @ m)
        return np.array([self.into @ m for m in out])

    def local_of(self, i, bends):
        if i not in self.joint:
            return self.pose[i]
        key, q = self.joint[i]
        b = bends.get(key, 0.0)
        m = self.pose[i].copy()
        m[:3, :3] = turn(slerp(q[0], q[1], b / 0.65) if b <= 0.65 else slerp(q[1], q[2], (b - 0.65) / 0.35))
        return m

    def skin(self, bends, which):
        m = self.bones(bends)[:, :3, :]
        l, w = self.local[which], self.W[which]
        return np.einsum("pb,bij,pbj->pi", w, m[:, :, :3], l, optimize=True) + w @ m[:, :, 3]

    def chain(self, finger, bends):
        """A quick skin() for one finger's points while only that finger moves."""
        ids = [self.names.index(f"b_{self.side[0]}_{finger}{n}") for n in (1, 2, 3)]
        base = self.bones(bends)
        up = base[self.parent[ids[0]]]
        parts = []
        for n in (1, 2, 3):
            which = np.flatnonzero((self.finger == finger) & (self.link == n))
            still = [b for b in range(len(self.names)) if b not in ids and self.W[which][:, b].any()]
            fixed = sum((self.W[which][:, b, None] * (self.local[which, b] @ base[b][:3, :3].T + base[b][:3, 3]) for b in still), np.zeros((len(which), 3)))
            parts.append((fixed, [(self.W[which][:, b, None], self.local[which, b]) for b in ids]))

        def at(now, n):
            m, ms = up, []
            for k in range(3):
                m = m @ self.local_of(ids[k], {f"{finger}{k + 1}": now[k]})
                ms.append(m)
            fixed, moving = parts[n]
            return fixed + sum(w * (l @ ms[k][:3, :3].T + ms[k][:3, 3]) for k, (w, l) in enumerate(moving))

        return at


class Shape:
    """A handle along y: `dist` is how far points are outside it."""

    def __init__(self, rx, rz, lo=-1.0, hi=1.0, guard=None):
        self.r, self.lo, self.hi, self.guard = (rx, rz), lo, hi, guard

    def dist(self, q):
        rx, rz = self.r
        k = np.hypot(q[:, 0] / rx, q[:, 2] / rz)
        g = np.hypot(q[:, 0] / rx**2, q[:, 2] / rz**2)
        d = np.where(k > 1e-6, k * (k - 1) / np.maximum(g, 1e-9), -min(rx, rz))
        d = np.where((q[:, 1] < self.lo) | (q[:, 1] > self.hi), 1.0, d)
        return d

    def guard_dist(self, q):
        if self.guard is None:
            return np.ones(len(q))
        c, h = self.guard
        a = np.abs(q - c) - h
        return np.linalg.norm(np.maximum(a, 0), axis=1) + np.minimum(a.max(1), 0)


class Loop(Shape):
    """A ring to pull on. The middle of it lies along x, so the fingers go through."""

    def __init__(self, big, thin):
        super().__init__(thin, thin)
        self.big = big

    def dist(self, q):
        return np.hypot(np.hypot(q[:, 0] - self.big, q[:, 1]) - self.big, q[:, 2]) - self.r[0]


class Ball(Shape):
    """An apple, or the belly of a flask."""

    def dist(self, q):
        return np.linalg.norm(q, axis=1) - self.r[0]


def close(hand, shape, F, only=FINGERS + ("thumb",), start=None, top=None, step=0.05, block=None):
    """Bend each finger until it touches. F takes points in the hand to the handle's own space."""
    bends = {k: 0.0 for k in hand.d["joints"]}
    bends["pinky0"] = 0.12
    bends.update(start or {})
    gaps = {}
    for f in only:
        at = hand.chain(f, bends)
        gap = lambda now, n: min(float(shape.dist((at(now, n) - F[1]) @ F[0]).min()), block(f, at(now, n)) if block else 1.0)
        now = [bends[f + str(n)] for n in (1, 2, 3)]
        most = (top or {}).get(f, 1.0)
        free = 0  # the joints before this one have come to rest
        size = step
        while free < 3:
            if now[free] >= most - 1e-6:
                free += 1
                continue
            trial = [min(now[n] + size, most) if n >= free else now[n] for n in range(3)]
            hit = next((n for n in range(free, 3) if gap(trial, n) < -SKIN), -1)
            if hit < 0:
                now = trial
            elif size > 0.006:
                size /= 2.5  # feel for it
            else:
                # What touched stops its own joint and those before it. The ones after go on.
                free = hit + 1
                size = step
        for n in range(3):
            bends[f + str(n + 1)] = now[n]
            gaps[f + str(n + 1)] = float(shape.dist((at(now, n) - F[1]) @ F[0]).min())
    return bends, gaps


def deepest(hand, shape, F, bends):
    q = (hand.skin(bends, slice(None)) - F[1]) @ F[0]
    d = shape.dist(q)
    worst = {}
    for i in np.flatnonzero(d < -0.0015):
        k = hand.finger[i] + str(hand.link[i])
        worst[k] = min(worst.get(k, 0), round(float(d[i]) * 1000, 1))
    return float(d.min()), float(shape.guard_dist(q).min()), worst


def lay(hand, shape, ahead, tilt, lean, twist=0.0, along=0.0):
    """The handle against the palm: `ahead` is how far from the finger roots towards the wrist it crosses, `along` how far up
    it the hand sits."""
    y = about(hand.palm, tilt * (1 if hand.side == "right" else -1)) @ hand.up
    y = about(hand.reach, lean) @ y
    x = unit(hand.reach - y * (hand.reach @ y))
    if twist:
        x = about(y, twist) @ x
    basis = np.stack([x, y, np.cross(x, y)], 1)
    palm = np.flatnonzero((hand.finger == "palm") | (hand.link == 1) & (hand.finger != "thumb"))
    skin = hand.skin({"pinky0": 0.12}, palm)
    lo, hi = -0.02, 0.08
    for _ in range(26):
        mid = (lo + hi) / 2
        c = hand.root - hand.reach * ahead + hand.palm * mid - y * along
        near = shape.dist((skin - c) @ basis).min()
        lo, hi = (mid, hi) if near < -SKIN else (lo, mid)
    return basis, hand.root - hand.reach * ahead + hand.palm * hi - y * along


def clear_of(hand, bends, fingers=("index", "middle", "ring")):
    """How far points are from those fingers, taking them as round and 7.5 mm thick."""
    m = hand.bones(bends)[:, :3, 3]
    at = lambda f, n: m[hand.names.index(f"b_{hand.side[0]}_{f}{n}")]
    tips = lambda f: m[hand.names.index(f"b_{hand.side[0]}_{f}_ignore")]
    rods = [(a, b) for f in fingers for a, b in ((at(f, 1), at(f, 2)), (at(f, 2), at(f, 3)), (at(f, 3), tips(f)))]

    def far(_, p):
        d = [np.linalg.norm(p - a - np.clip(((p - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)[:, None] * (b - a), axis=1).min() for a, b in rods]
        return float(min(d)) - 0.0075

    return far


def snug(gaps, bends):
    s = 0.0
    for f in FINGERS:
        w = {"index": 1.0, "middle": 1.2, "ring": 1.1, "pinky": 0.8}[f]
        s += w * sum(max(gaps[f + str(n)], 0) * (0.6 if n == 1 else 1.0) for n in (1, 2, 3))
        # Knuckles that bend very differently look broken.
        b = [bends[f + str(n)] for n in (1, 2, 3)]
        s += w * 0.0035 * (max(b[2] - b[1] - 0.45, 0) + max(b[1] - b[2] - 0.45, 0) + max(0.25 - b[1], 0))
    return s + 0.8 * max(gaps["thumb3"], 0) + 0.3 * max(gaps["thumb2"], 0)


def uneven(bends):
    """Fingers beside each other that bend very differently look as if one had slipped off."""
    b = [[bends[f + str(n)] for n in (1, 2, 3)] for f in FINGERS]
    return sum(max(abs(p - q) - 0.10, 0) for a, c in zip(b, b[1:]) for p, q in zip(a, c))


def wrap(hand, shape, top, tilts=(-0.24, -0.12, 0.0, 0.12, 0.24)):
    """Round a handle. `tilts` are the ways it may lean out of the fist, forward from the wrist: with a straight wrist what is
    in a fist does not stand square to the arm. `top` is where the thumb's side of the hand comes to along it. Where along a ring the hand sits is
    part of the search, as it is not the same all along. False where the hand goes round the middle."""
    best = None
    if top is None:
        for ahead in (-0.012, -0.004, 0.004):
            for tilt in (-0.12, 0.0, 0.12):
                for lean in (-0.1, 0.0, 0.1):
                    for along in np.arange(-0.03, 0.031, 0.01):
                        F = lay(hand, shape, ahead, tilt, lean, along=along)
                        bends, gaps = close(hand, shape, F, FINGERS)
                        bends, more = close(hand, shape, F, ("thumb",), bends, block=clear_of(hand, bends))
                        gaps.update(more)
                        s = snug(gaps, bends) + 0.004 * (abs(tilt) + abs(lean)) + 3 * max(0.0, -deepest(hand, shape, F, bends)[0] - 0.0015)
                        if best is None or s < best[0]:
                            best = (s, F, bends, gaps, (round(float(ahead), 3), tilt, lean, round(float(along), 3)))
        s, F, bends, gaps, how = best
        return F, bends, gaps, how, s
    for ahead in np.arange(-0.012, 0.021, 0.004):
        for tilt in tilts:
            for lean in (-0.2, -0.1, 0.0, 0.1, 0.2):
                F = lay(hand, shape, ahead, tilt, lean)
                bends, gaps = close(hand, shape, F, FINGERS)
                bends, more = close(hand, shape, F, ("thumb",), bends, block=clear_of(hand, bends))
                gaps.update(more)
                # A little against twisting the wrist.
                s = snug(gaps, bends) + 0.004 * (abs(tilt) + abs(lean)) + (0.012 * uneven(bends) if len(tilts) < 5 else 0)
                if top is False:  # broad enough for the thumb to be in it from the start
                    s += 3 * max(0.0, -deepest(hand, shape, F, bends)[0] - 0.0015)
                if best is None or s < best[0]:
                    best = (s, F, bends, gaps, (round(float(ahead), 3), tilt, lean))
    s, F, bends, gaps, how = best
    if top is False:
        return F, bends, gaps, how, s
    # Slide the hand along until its upper side is where it belongs.
    q = (hand.skin(bends, slice(None)) - F[1]) @ F[0]
    near = np.hypot(q[:, 0], q[:, 2]) < 0.032
    F = (F[0], F[1] + F[0][:, 1] * (q[near, 1].max() - top))
    return F, bends, gaps, how, s


def hook(hand, thick=0.0024, arrow=0.0042):
    """Three fingers on the bowstring, in the crease of their last joints, with the arrow between the first two."""
    bends = {k: 0.0 for k in hand.d["joints"]} | {"pinky0": 0.1, "pinky1": 0.62, "pinky2": 0.7, "pinky3": 0.6, "thumb1": 0.30, "thumb2": 0.45, "thumb3": 0.35}
    for f, b in (("index", (0.16, 0.74, 0.60)), ("middle", (0.20, 0.78, 0.60)), ("ring", (0.20, 0.76, 0.60))):
        bends.update({f + str(n + 1): v for n, v in enumerate(b)})
    y = hand.up
    x = unit(hand.reach - y * (hand.reach @ y))
    basis = np.stack([x, y, np.cross(x, y)], 1)
    skin = lambda b, f, n: hand.skin(b, np.flatnonzero((hand.finger == f) & (hand.link == n)))
    # The string goes where the middle finger's hook is deepest, then the others bend to meet it.
    m = hand.bones(bends)[:, :3, 3]
    j = lambda f, n: m[hand.names.index(f"b_{hand.side[0]}_{f}{n}")]
    q = np.concatenate([skin(bends, "middle", 2), skin(bends, "middle", 3)])
    best = None
    for a in np.linspace(-0.030, 0.030, 61):
        for b in np.linspace(-0.030, 0.030, 61):
            c = j("middle", 3) + x * a + basis[:, 2] * b
            d = np.hypot((q - c) @ x, (q - c) @ basis[:, 2]) - thick
            if d.min() > -0.0006:
                # Inside the hook: near both bones, and on the palm's side.
                far = np.hypot((skin(bends, "middle", 2) - c) @ x, (skin(bends, "middle", 2) - c) @ basis[:, 2]).min() + np.hypot((skin(bends, "middle", 3) - c) @ x, (skin(bends, "middle", 3) - c) @ basis[:, 2]).min()
                if (c - j("middle", 3)) @ x < 0.002 and (best is None or far < best[0]):
                    best = (far, c)
    c = best[1]
    shape = Shape(thick, thick)
    for f in ("index", "ring"):
        least = None
        for a in np.linspace(0.0, 0.5, 26):
            for b in np.linspace(0.55, 0.95, 21):
                trial = bends | {f + "1": a, f + "2": b}
                d2 = shape.dist((skin(trial, f, 2) - c) @ basis).min()
                d3 = shape.dist((skin(trial, f, 3) - c) @ basis).min()
                if min(d2, d3) < -0.0008:
                    continue
                miss = d2 + d3 + 0.004 * abs(a - 0.18)
                if least is None or miss < least[0]:
                    least = (miss, trial)
        bends = least[1]
    # The thumb folds in beside the palm, as far as it can without touching a finger.
    far = clear_of(hand, bends)
    for t in np.arange(0.0, 0.76, 0.03):
        trial = bends | {"thumb1": t, "thumb2": t, "thumb3": t * 0.7}
        if min(far("thumb", skin(trial, "thumb", n)) for n in (2, 3)) < 0.002:
            break
        kept = trial
    bends = kept
    # The arrow lies between the first finger and the second.
    q1 = np.concatenate([skin(bends, "index", 2), skin(bends, "index", 3)])
    q2 = np.concatenate([skin(bends, "middle", 2), skin(bends, "middle", 3)])
    low = ((q1 - c) @ y)[np.abs((q1 - c) @ basis[:, 2]) < arrow + 0.003].min()
    high = ((q2 - c) @ y)[np.abs((q2 - c) @ basis[:, 2]) < arrow + 0.003].max()
    c = c + y * (low + high) / 2
    print(f"{hand.side} string: room for the arrow {(low - high) * 1000:.1f} mm, deepest {deepest(hand, shape, (basis, c), bends)[0] * 1000:.1f} mm")
    return (basis, c), bends


def pinch(hand, thick=0.0042):
    """An arrow between the thumb and the side of the first finger, pointing where the hand does."""
    ahead = np.array([0.0, 0.0, -1.0])
    best = None
    base = {k: 0.0 for k in hand.d["joints"]} | {"pinky0": 0.12}
    for f, b in (("middle", 0.60), ("ring", 0.66), ("pinky", 0.70)):
        base.update({f + str(n): b for n in (1, 2, 3)})
    pad = np.flatnonzero((hand.finger == "thumb") & (hand.link == 3))
    side = np.flatnonzero((hand.finger == "index") & (hand.link >= 2))
    for a in np.arange(0.30, 0.71, 0.04):
        for b in np.arange(0.35, 0.80, 0.05):
            bends = base | {"index1": a, "index2": b, "index3": b * 0.8}
            i = hand.skin(bends, side)[::3]
            for t in np.arange(0.0, 1.01, 0.05):
                now = bends | {"thumb1": t, "thumb2": t, "thumb3": t}
                p = hand.skin(now, pad)[::3]
                d = np.linalg.norm(p[:, None] - i[None], axis=2)
                k = np.unravel_index(d.argmin(), d.shape)
                if d[k] > 2 * thick - 0.001:
                    continue
                if d[k] < 2 * thick - 0.0035:
                    break
                g = unit(i[k[1]] - p[k[0]])
                way = unit(ahead - g * (ahead @ g))
                c = (i[k[1]] + p[k[0]]) / 2
                # Nothing else may be in the arrow's way.
                z = -way
                y = unit(g - z * (g @ z))
                basis = np.stack([np.cross(y, z), y, z], 1)
                q = (hand.skin(now, slice(None)) - c) @ basis
                on = (q[:, 2] < 0.035) & (q[:, 2] > -0.7)
                deep = thick - np.hypot(q[on, 0], q[on, 1]).min()
                score = way @ ahead - 60 * max(deep - 0.0015, 0) - 0.15 * abs(b - a)
                if best is None or score > best[0]:
                    best = (score, basis, c, now, float(np.degrees(np.arccos(np.clip(way @ ahead, -1, 1)))), deep)
                break
    _, basis, c, bends, off, deep = best
    print(f"{hand.side} arrow: {off:.0f} degrees from where the hand points, deepest {-deep * 1000:.1f} mm", {k: round(float(v), 2) for k, v in bends.items() if k[:-1] in ("index", "thumb")})
    # The fingers hold it a little in front of the nock.
    return (basis, c + basis[:, 2] * 0.030), bends


def main():
    D = json.loads((HERE / "cache" / "hands.json").read_text())
    want, out = sys.argv[1:], HERE.parent / "player" / "hands" / "grips.gd"
    was = re.findall(r'        "(\w+)": \{"lies".*\n.*\n', out.read_text())
    kept = dict(zip(was, re.findall(r'        "\w+": \{"lies".*\n.*\n', out.read_text())[: len(was) // 2])), dict(zip(was[len(was) // 2 :], re.findall(r'        "\w+": \{"lies".*\n.*\n', out.read_text())[len(was) // 2 :]))
    text = ["extends RefCounted", "## How the hands hold things. Made by tools/grips.py: do not edit.", "", "const GRIPS := {"]
    for side in ("left", "right"):
        hand = Hand(D[side], side)
        found = {}
        for name, shape, top, *tilts in (
            ("sword", Shape(0.0178, 0.0178, guard=(np.array([0, 0.064, 0]), np.array([0.108, 0.017, 0.016]))), 0.0455, (0.50, 0.58)),
            ("bow", Shape(0.0165, 0.0142), 0.0495),
            ("ring", Loop(0.075, 0.011), None),
            ("ball", Ball(0.0385, 0.0385), False),
            ("bunch", Shape(0.0140, 0.0130), 0.034, (0.0, 0.08, 0.16)),
            ("stick", Shape(0.0130, 0.0118), 0.040, (0.28, 0.36, 0.44)),
            ("loaf", Shape(0.0400, 0.0325, -0.09, 0.09), False),
        ):
            if want and name not in want:
                continue
            F, bends, gaps, how, s = wrap(hand, shape, top, *tilts)
            deep, guard, where = deepest(hand, shape, F, bends)
            print(f"{side} {name}: laid {how}, deepest {deep * 1000:.1f} mm, from the guard {guard * 1000:.1f} mm, in it {where}, widest gap at a fingertip {max(gaps[f + '3'] for f in FINGERS) * 1000:.1f} mm, thumb {gaps['thumb3'] * 1000:.1f} mm")
            found[name] = F, bends
        if not want or "string" in want:
            found["string"] = hook(hand)
        if not want or "arrow" in want:
            found["arrow"] = pinch(hand)
        text.append(f'    "{side}": {{')
        old = kept[side == "right"]
        for name in [*old, *(n for n in found if n not in old)]:
            if name not in found:
                text.append(old[name].rstrip("\n"))
                continue
            F, bends = found[name]
            v = lambda a: "Vector3(%s)" % ", ".join("%.5f" % x for x in a)
            text.append(f'        "{name}": {{"lies": Transform3D({v(F[0][:, 0])}, {v(F[0][:, 1])}, {v(F[0][:, 2])}, {v(F[1])}),')
            text.append('            "bends": {%s}},' % ", ".join(f'"{k}": {float(b):.3f}' for k, b in sorted(bends.items())))
        text.append("    },")
    text.append("}")
    out.write_text("\n".join(text) + "\n")


if __name__ == "__main__":
    main()
