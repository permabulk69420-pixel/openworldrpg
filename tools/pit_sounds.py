"""What is heard in the cellar: fists on a face, on ribs and on arms, and somebody who has no breath left. All of it is made of
noise. python3 tools/pit_sounds.py
"""
import subprocess
from pathlib import Path

import numpy as np
from scipy import signal

SR = 24000
OUT = Path("pit/sound")
rng = np.random.default_rng(7)


def save(name, x, peak, sr=SR, ogg=False):
    OUT.mkdir(parents=True, exist_ok=True)
    x = x / np.abs(x).max() * peak
    args = ["-c:a", "libvorbis", "-q:a", "3"] if ogg else ["-c:a", "pcm_s16le"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", *args, str(OUT / name)], input=x.astype(np.float32).tobytes(), check=True)
    print(name, round(len(x) / sr, 2), "s")


def blows():
    sr = 44100
    band = lambda lo, hi, m: signal.sosfilt(signal.butter(2, [lo, hi], "band", fs=sr, output="sos"), rng.normal(size=m))
    for i in range(4):  # a face
        m = int(0.30 * sr)
        s = np.arange(m) / sr
        x = np.sin(2 * np.pi * (rng.uniform(118, 140) * s - 160 * s**2)) * np.exp(-s * 30) * 0.9
        x += band(1100, 4200, m) * np.exp(-s * rng.uniform(95, 130)) * 1.5 + band(280, 900, m) * np.exp(-s * 48) * 1.1
        x[: int(0.004 * sr)] += rng.normal(size=int(0.004 * sr)) * 0.7
        save(f"face_{i}.wav", np.tanh(x * 1.4), 0.9, sr)
    for i in range(3):  # ribs and belly
        m = int(0.36 * sr)
        s = np.arange(m) / sr
        x = np.sin(2 * np.pi * (rng.uniform(78, 92) * s - 70 * s**2)) * np.exp(-s * 21) * 1.2
        x += band(160, 520, m) * np.exp(-s * 34) * 1.3 + band(900, 2200, m) * np.exp(-s * 120) * 0.45
        save(f"ribs_{i}.wav", np.tanh(x * 1.5), 0.9, sr)
    for i in range(3):  # an arm in the way
        m = int(0.20 * sr)
        s = np.arange(m) / sr
        x = np.sin(2 * np.pi * (rng.uniform(165, 195) * s - 200 * s**2)) * np.exp(-s * 52) * 0.8
        x += band(420, 1500, m) * np.exp(-s * 90) * 1.1
        save(f"arm_{i}.wav", np.tanh(x * 1.2), 0.75, sr)
    for i in range(3):  # and one that went past
        m = int(0.26 * sr)
        s = np.arange(m) / sr
        x = band(260, 1100, m) * np.exp(-(((s - 0.10) / 0.045) ** 2)) + band(900, 2600, m) * np.exp(-(((s - 0.12) / 0.03) ** 2)) * 0.5
        save(f"past_{i}.wav", x, 0.5, sr)
    # Out of breath: in and out, in and out, never quite the same.
    long = 6.4
    m = int(long * sr)
    y = np.zeros(m)
    at = 0.0
    while at < long - 0.05:
        for lo, hi, dur, loud in ((900, 3600, rng.uniform(0.30, 0.36), 0.75), (420, 2100, rng.uniform(0.40, 0.48), 1.0)):
            k = int(dur * sr)
            s = np.linspace(0, 1, k)
            b = band(lo, hi, k) * np.sin(np.pi * s**0.7) ** 1.4 * loud * rng.uniform(0.85, 1.1)
            b += band(lo * 0.55, lo * 1.2, k) * np.sin(np.pi * s) ** 2 * loud * 0.35
            np.add.at(y, (int(at * sr) + np.arange(k)) % m, b)
            at += dur * 1.02
    save("pant.ogg", y, 0.6, sr, True)


if __name__ == "__main__":
    blows()
