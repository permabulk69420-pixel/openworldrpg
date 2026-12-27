"""Steel on steel. python3 tools/clangs.py"""

import numpy as np
from scipy import signal

from cries import band, hiss, keep, path, slow, time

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

print("done")
