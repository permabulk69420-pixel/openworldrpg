"""What a lock says while it is picked. python3 tools/clicks.py"""

import numpy as np

from cries import band, hiss, keep, path, time

rng = np.random.default_rng(47)


def tick(t, at, tones, die, bright=1.0):
    """Something small and hard that hits iron."""
    s = np.maximum(t - at, 0)
    on = t >= at
    x = band(hiss(len(t)), 2600, 11000) * np.exp(-s * 900) * on * 1.6 * bright
    for f, a in tones:
        x += a * np.sin(2 * np.pi * f * s) * np.exp(-s * die * (0.6 + f / 5000)) * on
    return x


for i in range(4):  # the pick feels its way along
    t = time(0.05)
    f = rng.uniform(3300, 4600)
    keep(f"combat/sound/scratch_{i}.wav", tick(t, 0.002, ((f, 0.5), (f * 1.53, 0.3)), 230), 0.32)
for i in range(3):  # a pin is up, and stays there
    t = time(0.16)
    f = rng.uniform(1750, 2100)
    keep(f"combat/sound/pin_{i}.wav", 0.55 * tick(t, 0.002, ((f * 1.4, 0.5),), 210) + tick(t, 0.026, ((f, 0.9), (f * 1.87, 0.6), (f * 2.76, 0.35), (420, 0.5)), 62), 0.75)
for i in range(2):  # and falls down again
    t = time(0.14)
    f = rng.uniform(900, 1100)
    keep(f"combat/sound/fall_{i}.wav", tick(t, 0.002, ((f, 0.9), (f * 1.6, 0.4), (260, 0.8)), 90, 0.4) + 0.35 * tick(t, 0.050, ((f * 1.2, 0.8),), 120, 0.4), 0.65)
for i in range(2):  # thin iron breaks
    t = time(0.34)
    f = rng.uniform(1300, 1500)
    x = tick(t, 0.002, ((f, 0.8), (f * 2.76, 0.8), (f * 5.4, 0.6)), 24, 2.2)
    x += 0.35 * tick(t, 0.12 + 0.03 * i, ((f * 1.9, 0.7), (f * 3.3, 0.5)), 60) + 0.25 * tick(t, 0.20, ((f * 2.2, 0.7),), 70)
    keep(f"combat/sound/snap_{i}.wav", x, 0.85)
t = time(0.42)  # the bolt slides back
slide = band(hiss(len(t)), 700, 4200) * path(t, (0, 0), (0.02, 1), (0.10, 0.7), (0.13, 0), (0.42, 0)) * (0.7 + 0.3 * np.sin(2 * np.pi * 85 * t))
keep("combat/sound/bolt.wav", 0.35 * slide + 1.4 * tick(t, 0.125, ((310, 1.2), (640, 0.9), (1180, 0.7), (2050, 0.4), (120, 1.0)), 26, 0.8), 0.9)
