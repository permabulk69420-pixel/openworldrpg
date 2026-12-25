"""Bind skeleton, skin envelopes and in-place motion clips. Angles in radians."""

from math import acos, atan2, cos, exp, pi, sin

import numpy as np
from coat import smooth
from sculpt import POLL, face

# Phase of touch-down in hind L/R, fore L/R order. Canter and gallop lead right.
# Seconds, travel (m/s), stance fraction, swing height, vertical excursion.
GAITS = {
    "walk": (1.08, 1.52, 0.61, 0.092, 0.016, (0, 0.50, 0.25, 0.75)),
    "trot": (0.72, 3.16, 0.435, 0.151, 0.044, (0, 0.50, 0.50, 0)),
    "canter": (0.64, 5.1, 0.318, 0.194, 0.064, (0, 0.235, 0.235, 0.47)),
    "gallop": (0.52, 8.5, 0.242, 0.236, 0.075, (0, 0.136, 0.354, 0.49)),
}
DURATIONS = {"idle": 6.0, "graze": 7.0, "rear": 2.6, **{k: g[0] for k, g in GAITS.items()}}
BONES = {}
LEGS = {}
SIDES = [(-1, "L"), (1, "R")]


def bone(key, parent, x, y, f):
    BONES[key] = (parent, np.array([x, y, f], float))


bone("Barrel", None, 0, 1.22, 0)
bone("Chest", "Barrel", 0, 1.24, 0.20)
bone("Neck", "Chest", 0, 1.34, 0.45)
bone("Crest", "Neck", 0, 1.585, 0.763)
bone("Head", "Crest", *POLL)
bone("Jaw", "Head", *face(0, 0.128, -0.051))
bone("Croup", "Barrel", 0, 1.25, -0.28)
bone("Dock", "Croup", 0, 1.398, -0.851)
bone("Tail", "Dock", 0, 1.132, -1.05)
bone("Brush", "Tail", 0, 0.697, -1.136)
for s, side in SIDES:
    bone("Ear" + side, "Head", s * 0.068, 1.919, 1.014)
    bone("Bit" + side, "Head", *face(s * 0.100, 0.501, -0.019))
    # Two control bones per rein in the body frame. The ends follow the bit.
    bone("Bight" + side, "Barrel", s * 0.245, 1.367, 0.744)
    bone("Grip" + side, "Barrel", s * 0.194, 1.648, 0.266)
    for fore in [False, True]:
        tag = ("Fore" if fore else "Hind") + side
        if fore:
            parts = ["Arm", "Radius", "Cannon", "Pastern", "Hoof"]
            pos = [(1.205, 0.626), (0.889, 0.444), (0.524, 0.525), (0.208, 0.491), (0.096, 0.531)]
            x = 0.157 * s
        else:
            parts = ["Thigh", "Gaskin", "Shin", "Fetlock", "Foot"]
            pos = [(1.274, -0.635), (0.907, -0.437), (0.55, -0.752), (0.21, -0.77), (0.097, -0.725)]
            x = 0.153 * s
        chain = [n + side for n in parts]
        for j, (key, (h, f)) in enumerate(zip(chain, pos)):
            parent = chain[j - 1] if j else ("Chest" if fore else "Croup")
            bone(key, parent, x, h, f)
        LEGS[tag] = chain


def pivot(key):
    return BONES[key][1]


def chain_weights(keys, factors):
    w = {}
    last = 1.0
    for n, t in zip(keys, factors):
        w[n] = (1.0 - t) * last
        last *= t
    w[keys[-1]] = last
    return w


def weight(v):
    x, y, f = v
    side = "L" if x < 0 else "R"
    if f > 0:
        t = 0.69 * (y - 1.27) + 0.724 * (f - 0.429)
        neck = smooth((t + 0.013) / 0.31) * smooth((y - 1.19) / 0.29)
        head = smooth((f - 0.805 + 0.17 * (y - 1.72)) / 0.233)
        torso = chain_weights(
            ["Barrel", "Chest", "Neck", "Crest", "Head"],
            [smooth((f - 0.06) / 0.27), max(neck, head), max(smooth((t - 0.29) / 0.36), head), head],
        )
    else:
        torso = chain_weights(["Barrel", "Croup"], [smooth((-f - 0.09) / 0.31)])
    if y > 1.31 or f > 0.94:
        return torso
    fore = f > 0
    keys = LEGS[("Fore" if fore else "Hind") + side]
    upper = smooth((abs(f) - 0.215) / 0.28) * smooth((1.29 - y) / 0.41) * smooth((abs(x) - 0.012) / 0.109)
    upper *= smooth((0.963 - abs(f)) / 0.171)
    upper = max(upper, smooth((0.825 - y) / 0.12))
    leg = chain_weights(
        keys,
        [
            smooth((0.99 - y) / 0.204),
            smooth(((0.597 if fore else 0.631) - y) / 0.15),
            smooth((0.268 - y) / 0.11),
            smooth((0.13 - y) / 0.066),
        ],
    )
    return {**{n: w * (1 - upper) for n, w in torso.items()}, **{n: w * upper for n, w in leg.items()}}


def rotate(point, angle):
    h, f = point
    return np.array([h * cos(angle) + f * sin(angle), f * cos(angle) - h * sin(angle)])


def angle(vec):
    return atan2(vec[1], -vec[0])


def leg_pose(chain, fore, root, body, reach, lift, fold):
    # Rotate the upper arm/thigh to follow protraction; close the knee or hock
    # against a planted fetlock target with a two-link solve.
    a, b, c, d, _ = [pivot(n)[1:] for n in chain]
    hip = root + rotate(a - pivot("Barrel")[1:], body)
    change = 0.82 * reach + (1.04 if fore else -0.33) * lift
    if fore:
        change += 0.78 * fold
    elbow = hip + rotate(b - a, change)
    target = d + [lift, reach]
    if fore and fold:
        target = (1 - fold) * target + fold * (elbow + [-0.42 + lift * 0.41, -0.065 - reach])
    v = target - elbow
    l1, l2 = np.linalg.norm(c - b), np.linalg.norm(d - c)
    dist = np.clip(np.linalg.norm(v), abs(l1 - l2) + 0.0001, l1 + l2 - 0.0001)
    bend = acos(np.clip((l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist), -1, 1))
    first = angle(v) + (bend if fore else -bend)
    second = angle(rotate([-dist, 0], angle(v)) - rotate([-l1, 0], first))
    # The shoulder blade slides against the rib cage as the foot reaches.
    slide = v * (1 - dist / max(0.0001, np.linalg.norm(v)))
    turns = [
        change,
        first - angle(c - b),
        second - angle(d - c),
        -1.95 * lift - 0.58 * fold,
        -1.22 * lift - 0.48 * fold,
    ]
    rel = np.diff([body] + turns)
    return dict(zip(chain, rel)), rotate(slide, -body)


def pose(clip, t):
    phase = t * 2 * pi
    pitch = bank = bob = surge = stretch = amount = chew = fold = 0.0
    neck = 0.013 * sin(phase)
    poll = 0.017 * sin(2 * phase)
    look = 0.055 * sin(phase)
    tail = 0.19 * sin(phase) + 0.29 * sin(3 * phase) * exp(-(((t - 0.45) / 0.19) ** 2))
    flick = 0.0
    legs = [(0.0, 0.0)] * 4
    if clip in GAITS:
        period, speed, stance, high, bounce, timing = GAITS[clip]
        fast = clip in ["canter", "gallop"]
        pitch = (0.095 if fast else 0.014) * sin(phase + 0.15)
        bank = 0.024 * sin(phase) if not fast else 0.012 * sin(phase)
        bob = -bounce * cos((1 if fast else 2) * (phase - 2 * pi * stance * 0.5) - (1.4 if fast else 0))
        neck = (0.06 if fast else 0.043) * sin(phase * (1 if fast else 2) + 0.45) - speed * 0.026
        poll = -0.52 * neck + 0.03 * cos(phase)
        tail = 0.129 * sin(phase + 0.56)
        flick = speed * 0.081
        look = 0.019 * sin(phase + 0.73)
        for i, offset in enumerate(timing):
            p = (t - offset) % 1.0
            half = period * speed * stance * 0.5
            if p < stance:
                legs[i] = (half - period * speed * p, 0.0)
            else:
                u = (p - stance) / (1 - stance)
                # Hermite swing with matching ground velocity at both ends.
                z = half * (2 * smooth(u) - 1) - period * speed * (1 - stance) * u * (1 - u) * (1 - 2 * u)
                legs[i] = (z, high * sin(pi * u) ** 1.45)
    elif clip == "graze":
        amount = smooth(min(t, 1 - t) * 4.6)
        tug = sin(phase * 8) * 0.015 + 0.12 * exp(-(((t - 0.51) / 0.058) ** 2))
        neck = (-1.34 + tug) * amount
        stretch = -0.336 * amount
        poll = 1.197 * amount
        look = 0.14 * sin(phase * 2) * amount
        chew = -0.095 * abs(sin(phase * 9)) * amount
    elif clip == "rear":
        fold = sin(t * pi) ** 2.1
        pitch = 0.87 * fold
        surge = -0.28 * fold
        bob = 0.323 * fold
        neck = -0.26 * fold
        poll = -0.5 * fold
        flick = 1.18 * fold
        legs[2] = (0.12 * fold, 0.25 * fold + 0.08 * fold * sin(phase * 3))
        legs[3] = (0.07 * fold, 0.32 * fold - 0.08 * fold * sin(phase * 3))
    else:
        bob = 0.005 * sin(phase * 2)
        chew = -0.029 * max(0, sin(phase * 5)) ** 3
        neck += 0.052 * exp(-(((t - 0.43) / 0.126) ** 2))
    root = pivot("Barrel")[1:] + [bob, surge]
    rotations = {
        "Barrel": (pitch, 0, bank),
        "Neck": (neck, look, 0),
        "Crest": (stretch, 0, 0),
        "Head": (poll, look * 0.5, 0),
        "Jaw": (chew, 0, 0),
        "Dock": (-flick, tail, 0.2 * tail),
        "Tail": (0.36 * flick, tail * 0.33, 0.65 * tail),
        "Brush": (0.2 * flick, 0, 0.85 * tail),
    }
    translations = {"Barrel": np.array([0.0, bob, surge]), "Neck": np.array([0.0, -0.157, 0.106]) * amount}
    for s, side in SIDES:
        twitch = max(0, sin(phase * 3 + s)) ** 14
        rotations["Ear" + side] = (-0.13 * twitch, s * 0.66 * twitch, -s * 0.14 * twitch)
        translations["Bight" + side] = np.array([0.0, -0.48, 0.16]) * max(0.0, -neck / 1.34) + [
            s * 0.22 * amount,
            0,
            0,
        ]
    for i, (tag, (reach, lift)) in enumerate(zip(("HindL", "HindR", "ForeL", "ForeR"), legs)):
        keys = LEGS[tag]
        angles, slide = leg_pose(keys, i >= 2, root, pitch, reach, lift, fold)
        translations[keys[0]] = np.array([0.0, *slide])
        rotations.update({k: (a, 0, 0) for k, a in angles.items()})
    return rotations, translations
