"""Four-paw IK, skinning envelopes and animation in place. Coordinates in metres."""

from math import acos, atan2, cos, exp, pi, sin

import numpy as np
from coat import smooth
from sculpt import WIDTH

BONES = {}
CHAINS = []
SIDES = [(-1, "L"), (1, "R")]
DURATIONS = {
    "idle": 4.0,
    "stalk": 0.84,
    "run": 0.57,
    "crouch": 0.88,
    "pounce": 0.58,
    "recover": 1.45,
    "parry": 1.84,
    "hurt": 0.44,
    "fall": 1.07,
}


def bone(name, parent, x, y, z):
    BONES[name] = (parent, np.array([x, y, z], float))


bone("Chest", None, 0, 0.605, 0)
bone("Neck", "Chest", 0, 0.713, 0.277)
bone("Head", "Neck", 0, 0.872, 0.495)
bone("Jaw", "Head", 0, 0.817, 0.605)
bone("Dock", "Chest", 0, 0.678, -0.48)
bone("Tail", "Dock", 0, 0.556, -0.673)
bone("Brush", "Tail", 0, 0.356, -0.786)
for s, side in SIDES:
    bone("Lid" + side, "Head", s * 0.071, 0.914, 0.657)
    bone("Ear" + side, "Head", s * 0.081, 0.981, 0.514)
for fore in (False, True):
    points = (
        [(0.658, 0.30), (0.43, 0.207), (0.156, 0.248), (0.078, 0.258)]
        if fore
        else [(0.65, -0.40), (0.427, -0.34), (0.244, -0.512), (0.078, -0.46)]
    )
    names = ["Arm", "Forearm", "Wrist", "Paw"] if fore else ["Thigh", "Shin", "Hock", "Foot"]
    for s, side in SIDES:
        chain = [n + side for n in names]
        CHAINS.append(chain)
        for n, (h, z) in enumerate(points):
            bone(chain[n], chain[n - 1] if n else "Chest", s * WIDTH[fore], h, z)


def pivot(name):
    return BONES[name][1]


def chain_weights(keys, factors):
    w = {}
    last = 1.0
    for n, t in zip(keys, factors):
        w[n] = (1.0 - t) * last
        last *= t
    w[keys[-1]] = last
    return w


def weight(v):
    x, h, z = v
    head = smooth((z - 0.38 + 0.66 * (h - 0.84)) / 0.173) * smooth((h - 0.706) / 0.108)
    neck = max(head, smooth((h - 0.578 + 0.62 * (z - 0.37)) / 0.239) * smooth((z - 0.162) / 0.188))
    torso = chain_weights(["Chest", "Neck", "Head"], [neck, head])
    front = z > 0
    leg = CHAINS[int(x > 0) + 2 * int(front)]
    limb = smooth((abs(x) - 0.012) / 0.093) * smooth((0.68 - h) / 0.24) * smooth((abs(z) - 0.092) / 0.146)
    if front:
        limb *= smooth((0.422 - z) / 0.118)
    limb = max(limb, smooth((0.432 - h) / 0.087))
    if not front:
        limb = max(limb, smooth((0.51 - h) / 0.154) * smooth((-z - 0.186) / 0.104))
    leg_w = chain_weights(
        leg,
        [
            smooth((0.498 - h) / 0.139),
            smooth(((0.202 if front else 0.288) - h) / 0.087),
            smooth((0.105 - h) / 0.052),
        ],
    )
    return {**{k: v * (1 - limb) for k, v in torso.items()}, **{k: v * limb for k, v in leg_w.items()}}


def rotate(point, angle):
    h, f = point
    return np.array([h * cos(angle) + f * sin(angle), f * cos(angle) - h * sin(angle)])


def angle(vec):
    return atan2(vec[1], -vec[0])


def leg_pose(chain, fore, bob, surge, pitch, reach, lift, fold):
    a, b, c, d = [pivot(k)[1:] for k in chain]
    root = pivot("Chest")[1:]
    hip = root + [bob, surge] + rotate(a - root, pitch)
    lower = (0.97 * reach - 2.3 * lift if fore else 1.57 * reach + 1.8 * lift) - fold
    gap = d + [lift, reach] - rotate(d - c, lower) - hip
    l1, l2 = np.linalg.norm(b - a), np.linalg.norm(c - b)
    dist = np.clip(np.linalg.norm(gap), abs(l1 - l2) + 0.0001, l1 + l2 - 0.0001)
    bend = acos(np.clip((l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist), -1, 1))
    first = angle(gap) + (-bend if fore else bend)
    second = angle(rotate([-dist, 0], angle(gap)) - rotate([-l1, 0], first))
    slide = gap - rotate([-dist, 0], angle(gap))
    turns = [first - angle(b - a), second - angle(c - b), lower, -2.51 * lift - fold * 0.67]
    return np.diff([pitch] + turns), rotate(slide, -pitch)


def pose(clip, t):
    p = 2 * pi * t
    crouch = air = shock = pain = down = lean = 0.0
    pitch = bob = surge = roll = yaw = 0.0
    neck = -0.142
    head = 0.042
    mouth = 0.003
    dock = 0.0
    swish = 0.17 * sin(p)
    ears = 0.04
    feet = [(0.0, 0.0, 0.0)] * 4
    if clip in ("stalk", "run"):
        run = clip == "run"
        speed, stance, high, offsets = (
            (2.55, 0.437, 0.134, (0, 0.5, 0.5, 0)) if run else (1.06, 0.63, 0.086, (0, 0.5, 0.24, 0.74))
        )
        pitch = 0.024 * sin(2 * p)
        neck = -0.29 + 0.032 * cos(2 * p)
        head = 0.14 - 0.02 * cos(2 * p)
        mouth = 0.165 + 0.028 * cos(p)
        dock = -0.32
        bob = -(0.028 if run else 0.014) * cos(2 * p - 2 * pi * stance) - 0.022
        for i, offset in enumerate(offsets):
            a = (t - offset) % 1
            stride = DURATIONS[clip] * speed
            half = stride * stance * 0.5
            if a < stance:
                feet[i] = (half - stride * a, 0.0, 0.0)
            else:
                u = (a - stance) / (1 - stance)
                z = half * (2 * smooth(u) - 1) - stride * (1 - stance) * u * (1 - u) * (1 - 2 * u)
                feet[i] = (z, high * sin(pi * u) ** 1.48, 0.41 * sin(pi * u) ** 2 * (1 - u))
    elif clip == "idle":
        yaw = 0.105 * sin(p)
        head += 0.03 * sin(p * 2)
        mouth += 0.005 * (1 - cos(3 * p))
        bob = 0.007 * sin(p * 2)
        ears = 0.24 * exp(-(((t - 0.56) / 0.064) ** 2))
    elif clip == "crouch":
        crouch = smooth(t * 1.45)
        neck += 0.04 * sin(2 * p)
        head += 0.037 * sin(3 * p)
        surge = -0.09 * crouch
        mouth += 0.24 * smooth((t - 0.18) * 2.6)
    elif clip == "pounce":
        crouch = 1 - smooth(t / 0.22)
        air = sin(pi * t) ** 1.23
        shock = smooth((t - 0.645) / 0.355)
        surge = -0.09 * crouch + 0.07 * shock
        bob = 0.282 * air
        pitch = 0.226 * sin(p) * air
        neck += 0.078 * air
        head -= 0.067 * air + pitch
        dock = -0.58 * air
        mouth += 0.24 * crouch + 0.65 * smooth(t * 3) * (1 - smooth((t - 0.69) * 6))
        for i in range(4):
            fore = i >= 2
            # Pull the rear feet under the hips before landing.
            z = (0.44 * air if fore else -0.291 * sin(2 * pi * t) * air) + 0.033 * (1 if i % 2 else -1) * air
            lift = air * (0.405 if fore else 0.21 - 0.133 * sin(p))
            feet[i] = (z, lift, -1.05 * air if fore else 0.12 * air)
    elif clip in ("recover", "parry"):
        guard = clip == "parry"
        shock = 1 - smooth(t * 1.52)
        pain = (1 - smooth(t * 1.2)) if guard else 0.0
        surge = 0.07 * shock - 0.091 * pain
        yaw = 0.32 * sin(3 * p) * pain + 0.096 * sin(p)
        head += 0.04 * sin(p * 3)
        mouth += 0.19 * shock
        neck -= 0.14 * shock
    elif clip == "hurt":
        pain = sin(pi * t) ** 0.76
        yaw = -0.52 * pain
        surge = -0.084 * pain
    elif clip == "fall":
        pain = sin(pi * t) ** 2
        down = smooth((t - 0.1) * 1.63)
        lean = smooth((t - 0.34) * 1.85)
        roll = -1.52 * lean
        yaw = 0.21 * down
        head -= 0.21 * down
        swish *= 1 - down
    bob -= 0.154 * crouch + 0.102 * shock + 0.046 * pain + 0.207 * down
    surge -= 0.038 * down
    pitch -= 0.167 * crouch + 0.082 * shock + 0.067 * pain
    neck -= 0.395 * crouch + 0.12 * shock - 0.22 * pain
    head += 0.42 * crouch + 0.12 * shock + 0.22 * pain
    ears += 0.84 * crouch + 0.93 * air + 0.51 * shock + 0.8 * down + 0.86 * pain
    mouth += 0.16 * pain + 0.067 * down
    dock -= 0.43 * crouch + 0.11 * shock
    r = {
        "Chest": (pitch, 0, roll),
        "Neck": (neck, 0.42 * yaw, 0),
        "Head": (head, 0.58 * yaw, 0.17 * pain),
        "Jaw": (-mouth, 0, 0),
        "Dock": (dock, swish, 0),
        "Tail": (-0.46 * lean + 0.31 * dock, 0.66 * swish, 0.23 * swish),
        "Brush": (-0.38 * lean + 0.15 * swish, 0.41 * swish, 0.37 * swish),
    }
    move = {"Chest": (lean * 0.16, bob - 0.229 * lean, surge)}
    blink = 0.0
    if clip == "idle":
        blink = exp(-(((t - 0.375) / 0.018) ** 2))
    elif clip == "fall":
        blink = smooth((t - 0.16) / 0.28)
    elif clip in ("parry", "hurt"):
        blink = exp(-(((t - 0.12) / 0.096) ** 2))
    elif clip in ("crouch", "pounce"):
        blink = 0.13 * (crouch + air)
    for s, side in SIDES:
        move["Lid" + side] = (0.0, -0.019 * blink, 0.002 * blink)
        r["Ear" + side] = (0.83 * ears, -0.14 * s - 0.43 * s * ears, -0.31 * s * ears)
    for i, (chain, step) in enumerate(zip(CHAINS, feet)):
        turns, slide = leg_pose(chain, i >= 2, bob, surge, pitch, *step)
        move[chain[0]] = (0, *slide)
        for j, (key, a) in enumerate(zip(chain, turns)):
            r[key] = (a + lean * (0.18 if i % 2 else -0.13), 0, 0)
    return r, move
