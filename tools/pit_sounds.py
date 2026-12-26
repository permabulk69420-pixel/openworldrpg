"""What is heard in the cellar: a crowd shouting (a loop, and what they do when somebody is hit or goes down), fists on a face, on
ribs and on arms, and somebody who has no breath left. The crowd is made of many short shouts spoken by the stock voices of
Kokoro-82M (Apache 2.0), strained, thrown about the room and laid over each other; the rest is made of noise.

    <python with kokoro-onnx> tools/pit_sounds.py <folder of the model>
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy import signal

SR = 24000
OUT = Path("pit/sound")
KEEP = Path("tools/cache/shouts.npz")
rng = np.random.default_rng(7)
WHO = ["am_adam", "am_echo", "am_eric", "am_fenrir", "am_liam", "am_michael", "am_onyx", "am_puck", "bm_daniel", "bm_fable", "bm_george", "bm_lewis"]
SHOUTS = ["Hit him!", "Come on!", "Get him!", "Go on, hit him!", "Keep your hands up!", "Get in there!", "Finish him!", "Move, you idiot!", "Again! Again!", "Yes! Yes!", "Come on, get up!", "Hey! Hey! Hey!", "Knock him down!", "In the ribs!", "Go on!"]
JOY, PAIN = ["Yeah!", "Yes!", "Ha!", "Hey!"], ["Ooh!", "Oh!", "Ah!"]


def voices(folder):
    if KEEP.exists():
        d = np.load(KEEP)
        return {k: d[k] for k in d}
    from kokoro_onnx import Kokoro

    k = Kokoro(str(Path(folder) / "kokoro-v1.0.onnx"), str(Path(folder) / "voices-v1.0.bin"))
    out = {}
    for i, who in enumerate(WHO):
        for kind, lines in (("shout", [SHOUTS[(i * 3 + j) % len(SHOUTS)] for j in range(4)]), ("joy", [JOY[i % len(JOY)], JOY[(i + 1) % len(JOY)]]), ("pain", [PAIN[i % len(PAIN)]])):
            for j, words in enumerate(lines):
                x, sr = k.create(words, voice=who, speed=1.15, lang="en-gb" if who[0] == "b" else "en-us")
                assert sr == SR
                on = np.where(np.abs(x) > 0.01)[0]
                out[f"{kind}_{i}_{j}"] = x[on[0] : on[-1] + 1200].astype(np.float32)
        print(who, flush=True)
    KEEP.parent.mkdir(exist_ok=True)
    np.savez(KEEP, **out)
    return out


def bent(x, k):
    """Higher and faster, or lower and slower."""
    n = int(len(x) / k)
    return np.interp(np.arange(n) * k, np.arange(len(x)), x)


def strained(x, hard):
    """A shout is not a loud word: its top is torn and its bottom is thin."""
    x = x / (np.sqrt(np.mean(x[np.abs(x) > 0.02] ** 2)) + 1e-6)
    x = signal.sosfilt(signal.butter(2, 260, "high", fs=SR, output="sos"), x)
    t = np.arange(len(x)) / SR
    x = np.tanh(x * (1.2 + 2.6 * hard)) * (1 + 0.16 * hard * np.sin(2 * np.pi * (31 + 9 * np.sin(2 * np.pi * 3 * t)) * t))
    f = signal.sosfilt(signal.butter(2, [900, 3000], "band", fs=SR, output="sos"), x)
    return (x * 0.55 + f * (0.7 + 0.6 * hard)).astype(np.float32)


# A low stone room: a few hard walls near by, and a short dull tail.
n = int(0.75 * SR)
t = np.arange(n) / SR
tail = rng.normal(size=n) * np.exp(-t * 9.5)
ROOM = signal.sosfilt(signal.butter(1, 2300, "low", fs=SR, output="sos"), tail) * 0.10
for at, k in ((0.011, 0.5), (0.017, 0.42), (0.026, 0.33), (0.034, 0.27), (0.049, 0.2)):
    ROOM[int(at * SR)] += k
ROOM[0] = 0.0


def place(y, x, at, loud, far):
    """Into the loop at `at`, which wraps round. Whoever is further off is duller and mostly echo."""
    x = signal.sosfilt(signal.butter(1, 5200 - 3600 * far, "low", fs=SR, output="sos"), x)
    wet = signal.fftconvolve(x, ROOM)
    wet[: len(x)] += x * (0.75 - 0.6 * far)
    np.add.at(y, (at + np.arange(len(wet))) % len(y), wet * loud)


def save(name, x, peak, sr=SR, ogg=False):
    OUT.mkdir(parents=True, exist_ok=True)
    x = x / np.abs(x).max() * peak
    args = ["-c:a", "libvorbis", "-q:a", "3"] if ogg else ["-c:a", "pcm_s16le"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", *args, str(OUT / name)], input=x.astype(np.float32).tobytes(), check=True)
    print(name, round(len(x) / sr, 2), "s")


def crowd(V):
    pick = lambda kind: V[rng.choice([k for k in V if k.startswith(kind)])]
    # Two loops of different length, so that together they do not repeat for minutes.
    for i, long in enumerate((17.0, 23.0)):
        y = np.zeros(int(long * SR))
        for _ in range(int(long * 11)):  # the murmur of many, no word of it to be made out
            x = strained(bent(pick("shout"), rng.uniform(0.80, 1.22)), rng.uniform(0.2, 0.9))
            place(y, x, rng.integers(len(y)), rng.uniform(0.10, 0.26), rng.uniform(0.7, 1.0))
        for _ in range(int(long * 1.3)):  # and those who stand in front
            x = strained(bent(pick("shout"), rng.uniform(0.88, 1.16)), rng.uniform(0.5, 1.0))
            place(y, x, rng.integers(len(y)), rng.uniform(0.35, 0.62), rng.uniform(0.15, 0.5))
        for _ in range(int(long * 1.5)):  # feet, and fists on wood
            m = int(0.16 * SR)
            s = np.arange(m) / SR
            place(y, np.sin(2 * np.pi * (74 * s - 60 * s**2)) * np.exp(-s * 34) + rng.normal(size=m) * np.exp(-s * 120) * 0.2, rng.integers(len(y)), rng.uniform(0.3, 0.8), 0.4)
        save(f"crowd_{i}.ogg", np.tanh(y / (y.std() * 3.2)), 0.8, ogg=True)
    for name, kind, many, long, spread in (("roar_0", "joy", 46, 2.6, 0.55), ("roar_1", "joy", 40, 2.2, 0.35), ("win", "joy", 110, 4.6, 1.9), ("ooh_0", "pain", 34, 1.9, 0.16), ("ooh_1", "pain", 30, 1.7, 0.22)):
        y = np.zeros(int(long * SR))
        for _ in range(many):
            x = pick(kind)
            x = np.interp(np.linspace(0, len(x) - 1, int(len(x) * rng.uniform(1.2, 2.0))), np.arange(len(x)), x) if False else bent(x, rng.uniform(0.74, 1.18))
            x = strained(x, rng.uniform(0.4, 1.0))
            place(y, x, int(rng.exponential(spread) * SR * 0.6) % int((long - 1.3) * SR), rng.uniform(0.25, 0.6), rng.uniform(0.2, 0.9))
        y[-int(0.5 * SR) :] *= np.linspace(1, 0, int(0.5 * SR)) ** 1.5
        save(name + ".ogg", np.tanh(y / (y.std() * 3.4)), 0.85, ogg=True)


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
    crowd(voices(sys.argv[1]))
