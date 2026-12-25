"""The forest's own sound, looped without a seam, and a brook made from noise and bubbles."""

import subprocess
from pathlib import Path

import numpy as np
from scipy import signal

SR = 44100
OUT = Path("world/sound")
rng = np.random.default_rng(5)


def write(name, x, peak):
    x = x / np.abs(x).max() * peak
    c = x.shape[1] if x.ndim > 1 else 1
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", str(c), "-i", "-", "-c:a", "libvorbis", "-q:a", "4", str(OUT / name)], input=x.astype(np.float32).tobytes(), check=True)


file = Path("tools/cache/dl/forest.mp3")
if not file.exists():
    subprocess.run(["curl", "-sfL", "https://opengameart.org/sites/default/files/Forest_Ambience_0.mp3", "-o", str(file)], check=True)
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(file), "-ar", str(SR), "-ac", "2", "-f", "f32le", "-"], capture_output=True, check=True).stdout
x = np.frombuffer(raw, np.float32).reshape(-1, 2)[SR // 2 : -SR // 2]
n = 3 * SR
fade = np.sin(np.linspace(0, np.pi / 2, n))[:, None]
loop = x[n:].copy()
loop[-n:] = loop[-n:] * fade[::-1] + x[:n] * fade
write("forest.ogg", loop, 0.7)

# The brook. Everything wraps round, so the loop has no seam.
n = 16 * SR
f = np.fft.rfftfreq(n, 1 / SR)
noise = lambda lo, hi: np.fft.irfft(np.fft.rfft(rng.normal(size=n)) * np.exp(-0.5 * (np.log(np.maximum(f, 1) / np.sqrt(lo * hi)) / (0.5 * np.log(hi / lo))) ** 2), n)
slow = lambda rate: 1 + 0.5 * np.fft.irfft(np.fft.rfft(rng.normal(size=n)) * (f < rate), n) / np.sqrt(rate / SR * 2)
unit = lambda v: v / v.std()
y = unit(noise(350, 1500)) * slow(1.5) * 0.35 + unit(noise(1400, 5200)) * slow(3) * 0.14 + unit(noise(90, 260)) * slow(0.8) * 0.12
for _ in range(2600):
    pitch = 380 * 2 ** rng.exponential(0.9)
    if pitch > 3800:
        continue
    t = np.arange(int(SR * rng.uniform(0.02, 0.09))) / SR
    b = np.sin(2 * np.pi * pitch * t * (1 + rng.uniform(0.5, 3.5) * t)) * np.exp(-t * rng.uniform(40, 130)) * np.minimum(1, t * 900)
    at = rng.integers(n)
    np.add.at(y, (at + np.arange(len(b))) % n, b * rng.uniform(0.1, 0.75) * (700 / pitch) ** 0.4)
write("brook.ogg", y, 0.6)

# The lake lapping at its shore: small waves that come in one after another, never quite in step, and trickle back.
n = 22 * SR
f = np.fft.rfftfreq(n, 1 / SR)
wash, hiss, low = unit(noise(260, 900)), unit(noise(1300, 4200)), unit(noise(70, 220))
y = unit(noise(200, 700)) * 0.035
at = 0.0
while at < n / SR - 0.6:
    big = rng.uniform(0.45, 1.0)
    m = int(SR * rng.uniform(1.3, 2.1))
    t = np.arange(m) / SR
    i = (int(at * SR) + np.arange(m)) % n
    up = rng.uniform(0.18, 0.34)
    come = np.where(t < up, np.sin(t / up * np.pi / 2) ** 2, np.exp(-(t - up) / 0.24))
    back = np.exp(-(((t - up - 0.42) / 0.30) ** 2))
    y[i] += big * (come * (wash[i] * 0.42 + low[i] * 0.30) + come**2 * hiss[i] * 0.12 + back * (hiss[i] * 0.07 + wash[i] * 0.07))
    for _ in range(int(big * 34)):
        pitch = 420 * 2 ** rng.exponential(0.75)
        if pitch > 3000:
            continue
        s = np.arange(int(SR * rng.uniform(0.02, 0.07))) / SR
        b = np.sin(2 * np.pi * pitch * s * (1 + rng.uniform(0.5, 3) * s)) * np.exp(-s * rng.uniform(50, 130)) * np.minimum(1, s * 900)
        k = int((at + up + abs(rng.normal(0.12, 0.28))) * SR)
        np.add.at(y, (k + np.arange(len(b))) % n, b * big * rng.uniform(0.04, 0.26) * (700 / pitch) ** 0.4)
    at += rng.uniform(0.9, 2.2)
write("lap.ogg", y, 0.6)
