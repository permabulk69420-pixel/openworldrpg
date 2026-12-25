"""Steel on steel, and the voices of men who fight. python3 tools/clangs.py"""

import numpy as np
from scipy import signal

import cries as C
from cries import SR, band, hiss, keep, mouth, path, slow, time

rng = np.random.default_rng(31)

for i in range(5):
    # A long blade rings in many tones that are not in tune, the high ones shortest. A hand on it stops it soon.
    t = time(0.62)
    low = rng.uniform(420, 610)
    x = np.zeros_like(t)
    for k, r in enumerate((1.0, 1.76, 2.71, 3.92, 5.38, 7.05, 8.93, 11.1, 13.4)):
        f = low * r * rng.uniform(0.97, 1.03)
        for beat in (0.997, 1.003):
            x += np.sin(2 * np.pi * f * beat * t + rng.uniform(0, 6)) * np.exp(-t * (7.5 + 2.6 * k)) * (0.35 + 0.65 * rng.random()) / (1 + 0.14 * k)
    x = x / np.abs(x).max()
    hit = band(hiss(len(t)), 1800, 9500) * np.exp(-t * 210)
    thud = np.sin(2 * np.pi * 185 * t) * np.exp(-t * 46)
    keep(f"combat/sound/clang_{i}.wav", 0.55 * x * (1 - np.exp(-t * 2500)) + 0.7 * hit / np.abs(hit).max() + 0.35 * thud, 0.9)
for i in range(3):
    t = time(0.38)
    a = path(t, (0, 0), (0.05, 1), (0.22, 0.6), (0.38, 0))
    x = band(hiss(len(t)), 2300 + 300 * i, 7500) * (0.6 + 0.4 * np.sin(2 * np.pi * (70 + 12 * i) * t)) * a
    for f in (1900, 3150, 4700):
        x += 0.5 * np.sin(2 * np.pi * f * (1 + 0.05 * t / 0.38) * t) * a * (0.5 + 0.5 * slow(len(t), 60))
    keep(f"combat/sound/scrape_{i}.wav", x, 0.45)


def shout(s, f0, vowel, breath, rough=0.05):
    n = int(s * SR)
    x = C.voice(f0 * (1 + rough * slow(n, 55)), 1.15) + breath * hiss(n)
    return mouth(x, vowel)


UH = [(640, 130, 1.0), (1120, 170, 0.62), (2450, 280, 0.30), (3400, 420, 0.16)]
AH = [(760, 150, 1.0), (1240, 190, 0.70), (2600, 300, 0.34), (3500, 450, 0.18)]
for i in range(4):  # struck
    s = (0.34, 0.27, 0.42, 0.30)[i]
    t = time(s)
    top = (165, 188, 150, 176)[i]
    x = shout(s, path(t, (0, top * 0.85), (0.05, top * 1.12), (s, top * 0.66)), UH, 0.22, 0.09)
    keep(f"people/sound/hurt_{i}.wav", x / x.std() * path(t, (0, 0), (0.02, 1), (s * 0.5, 0.6), (s, 0)), 0.75)
for i in range(3):  # putting his weight into a cut
    s = (0.24, 0.20, 0.28)[i]
    t = time(s)
    top = (138, 152, 128)[i]
    x = shout(s, path(t, (0, top), (0.06, top * 1.15), (s, top * 0.8)), UH, 0.75, 0.05)
    keep(f"people/sound/heave_{i}.wav", x / x.std() * path(t, (0, 0), (0.05, 1), (s * 0.6, 0.55), (s, 0)), 0.5)
for i in range(3):  # the last of him
    s = (0.95, 1.15, 0.8)[i]
    t = time(s)
    top = (205, 180, 222)[i]
    x = shout(s, path(t, (0, top * 0.8), (0.08, top * 1.1), (s * 0.4, top * 0.92), (s, top * 0.42)), AH, 0.25, 0.12)
    fade = path(t, (0, 0), (0.03, 1), (s * 0.35, 0.8), (s * 0.7, 0.28), (s, 0))
    keep(f"people/sound/dies_{i}.wav", x / x.std() * fade, 0.8)
for i in range(2):  # and before one with all of it behind it
    s = (0.78, 0.66)[i]
    t = time(s)
    top = (172, 190)[i]
    x = shout(s, path(t, (0, top * 0.62), (0.18, top * 0.86), (s * 0.62, top * 1.18), (s, top * 0.8)), AH, 0.35, 0.16)
    keep(f"people/sound/roar_{i}.wav", np.tanh(x / x.std() * path(t, (0, 0), (0.10, 0.5), (s * 0.6, 1.1), (s * 0.85, 0.7), (s, 0)) * 0.9), 0.85)
print("done")
