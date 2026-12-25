"""The noises of living things: the wolf, the horses and the deer, and your own heart, teeth and throat. All made here, from
pulses and noise through the shape of a mouth. python3 tools/cries.py"""

import wave
from pathlib import Path

import numpy as np
from scipy import signal

SR = 32000
rng = np.random.default_rng(23)


def keep(path, x, peak):
    x = x / max(np.abs(x).max(), 1e-9) * peak
    n = int(SR * 0.004)
    x[:n] *= np.linspace(0, 1, n)
    x[-n:] *= np.linspace(1, 0, n)
    Path(path).parent.mkdir(exist_ok=True)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((x.clip(-1, 1) * 32767).astype("<i2").tobytes())


time = lambda s: np.arange(int(s * SR)) / SR
hiss = lambda n: rng.normal(size=n)


def path(t, *keys):
    from scipy.interpolate import PchipInterpolator

    k = np.array(keys, float)
    return PchipInterpolator(k[:, 0], k[:, 1])(np.clip(t, k[0, 0], k[-1, 0]))


def slow(n, rate):
    """Something that wanders, about so many times a second, between -1 and 1 or so."""
    k = max(4, int(n / SR * rate * 2) + 4)
    return np.interp(np.linspace(0, k - 1, n), np.arange(k), rng.normal(size=k)) * 0.7


def mouth(x, shape):
    """Through a throat that rings at (pitch, width, how much)."""
    out = np.zeros_like(x)
    for f, w, a in shape:
        out += a * signal.lfilter(*signal.iirpeak(f, f / w, fs=SR), x)
    return out


def band(x, lo, hi, order=2):
    return signal.sosfilt(signal.butter(order, (lo, hi), "band", fs=SR, output="sos"), x)


def voice(f0, bright=1.6):
    """Folds that open and shut at a pitch that may change all the time."""
    ph = np.cumsum(f0) / SR
    x = np.zeros_like(f0)
    for k in range(1, 40):
        ok = f0 * k < SR * 0.45
        x += np.where(ok, np.sin(2 * np.pi * k * ph + 0.35 * k) / k**bright, 0)
    return x


def pulses(f0, rough):
    """The same, but every stroke comes a little early or late and louder or softer: a growl."""
    ph = np.cumsum(f0 * (1 + rough * slow(len(f0), 90))) / SR
    beat = np.floor(ph).astype(int)
    loud = 1 + 0.55 * rng.normal(size=beat.max() + 2)[beat] * min(1, rough * 6)
    loud *= np.where(beat % 2, 1, 0.55)
    u = ph % 1
    return (np.exp(-u * 9) - 0.11) * loud


def wood(x, long, much, tone=2200):
    """It comes back from between the trees."""
    n = int(long * SR)
    tail = hiss(n) * np.exp(-np.arange(n) / SR * 5.5 / long)
    tail = signal.sosfilt(signal.butter(2, tone, "low", fs=SR, output="sos"), tail)
    tail[: int(0.03 * SR)] = 0
    wet = signal.fftconvolve(np.r_[x, np.zeros(n)], tail)[: len(x) + n]
    return np.r_[x, np.zeros(n)] + wet / np.abs(wet).max() * np.abs(x).max() * much


def everything():
    # --- the wolf ---------------------------------------------------------------------------------------------

    THROAT = [(420, 160, 1.0), (980, 240, 0.75), (2100, 420, 0.42), (3300, 700, 0.20)]


    def growl(s, low, hard):
        t = time(s)
        n = len(t)
        f0 = low * (1 + 0.10 * slow(n, 2.5) + 0.06 * np.sin(2 * np.pi * 0.7 * t))
        x = pulses(f0, 0.16) + 0.30 * hiss(n) * (0.5 + 0.5 * np.abs(pulses(f0, 0.16)))
        x = mouth(x, THROAT) + 0.10 * band(hiss(n), 1500, 5000)
        beat = 1 + 0.35 * np.sin(2 * np.pi * np.cumsum(24 + 4 * slow(n, 3)) / SR)
        swell = path(t, (0, 0), (0.18, 0.8), (s * 0.5, 1), (s - 0.35, 0.8), (s, 0))
        x = signal.sosfilt(signal.butter(1, 700, "low", fs=SR, output="sos"), np.tanh(x / x.std() * beat * swell * hard))
        return x


    for i in range(3):
        keep(f"animals/sound/wolf_growl_{i}.wav", growl((2.3, 1.7, 2.9)[i], (72, 84, 66)[i], 0.6), 0.75)
    for i in range(3):
        s = (0.62, 0.50, 0.75)[i]
        t = time(s)
        f0 = path(t, (0, 95), (0.08, 150), (s * 0.6, 120), (s, 80)) * (1.0, 1.15, 0.92)[i]
        x = pulses(f0, 0.22) + 0.6 * hiss(len(t)) * (0.35 + 0.65 * np.abs(pulses(f0, 0.2)))
        x = mouth(x, [(620, 260, 1.0), (1350, 320, 0.95), (2500, 500, 0.6), (3800, 900, 0.3)])
        x = np.tanh(x / x.std() * path(t, (0, 0), (0.03, 1), (s * 0.55, 0.9), (s, 0)) * 1.1)
        x = signal.sosfilt(signal.butter(1, 1500, "low", fs=SR, output="sos"), x)
        keep(f"animals/sound/wolf_snarl_{i}.wav", x, 0.9)
    for i in range(3):
        # Teeth, with a rag of a snarl in front of them.
        t = time(0.30)
        a = mouth(pulses(path(t, (0, 130), (0.12, 170), (0.3, 90)), 0.2) + 0.7 * hiss(len(t)), [(700, 300, 1), (1500, 400, 0.9), (2700, 700, 0.5)])
        a = a / a.std() * path(t, (0, 0), (0.03, 0.9), (0.11, 1), (0.16, 0.1), (0.3, 0)) * 0.30
        u = np.maximum(t - 0.125, 0)
        c = (band(hiss(len(t)), 1700, 6500) * np.exp(-u * 170) * 1.5 + np.sin(2 * np.pi * (950 + 90 * i) * u) * np.exp(-u * 110) + 0.7 * np.sin(2 * np.pi * 310 * u) * np.exp(-u * 60)) * (t >= 0.125)
        keep(f"animals/sound/wolf_snap_{i}.wav", a + c, 0.9)
    for i in range(2):
        s = 0.34
        t = time(s)
        f0 = path(t, (0, 620), (0.05, 1250 + 160 * i), (0.14, 1050), (s, 520))
        x = mouth(voice(f0, 1.3) + 0.06 * hiss(len(t)), [(1100, 400, 1), (2300, 600, 0.6), (3400, 900, 0.25)])
        x = x / np.abs(x).max() * path(t, (0, 0), (0.025, 1), (0.16, 0.75), (s, 0))
        keep(f"animals/sound/wolf_yelp_{i}.wav", x, 0.75)
    for i in range(3):
        s = (4.6, 5.6, 3.8)[i]
        t = time(s)
        top = (455, 410, 500)[i]
        f0 = path(t, (0, top * 0.60), (0.35, top * 0.74), (0.75, top), (s * 0.45, top * 1.02), (s * 0.50, top * (0.90, 1.12, 0.93)[i]), (s * 0.78, top * 0.86), (s, top * 0.55))
        f0 = f0 * (1 + 0.006 * np.sin(2 * np.pi * 4.6 * t)) * (1 + 0.004 * slow(len(t), 6))
        x = voice(f0, 2.5) + 0.012 * hiss(len(t))
        x = 0.35 * x / np.abs(x).max() + mouth(x, [(480, 170, 1), (930, 260, 0.45), (1700, 500, 0.12)])
        x = x / np.abs(x).max() * path(t, (0, 0), (0.4, 0.55), (0.9, 1), (s * 0.7, 0.9), (s - 0.5, 0.45), (s, 0))
        keep(f"animals/sound/wolf_howl_{i}.wav", wood(x, 1.9, 0.42, 1700), 0.8)
    t = time(1.6)
    b = np.zeros_like(t)
    for k in range(4):
        for at, lo, hi, a in ((0.0, 500, 1900, 1.0), (0.20, 900, 3000, 0.6)):
            u = t - k * 0.4 - at
            b += band(hiss(len(t)), lo, hi) * np.where((u > 0) & (u < 0.17), np.sin(np.pi * np.clip(u / 0.17, 0, 1)) ** 1.5, 0) * a
    keep("animals/sound/wolf_pant.wav", b, 0.35)

    # --- horses and deer -----------------------------------------------------------------------------------------

    for i in range(3):
        # Air blown out through loose lips.
        s = (1.0, 0.75, 1.25)[i]
        t = time(s)
        f = path(t, (0, 34), (s, 19))
        lips = np.clip(np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.35, 0, 1) ** 1.3
        x = mouth(hiss(len(t)) * (0.12 + lips), [(330, 200, 1.0), (850, 400, 0.6), (1900, 900, 0.35)]) + 0.10 * band(hiss(len(t)), 2000, 6000) * lips
        keep(f"animals/sound/horse_snort_{i}.wav", x * path(t, (0, 0), (0.05, 1), (s * 0.4, 0.7), (s, 0)), 0.7)
    for i in range(2):
        s = (1.25, 1.05)[i]
        t = time(s)
        shiver = 0.5 + 0.5 * np.sin(2 * np.pi * np.cumsum(path(t, (0, 9), (s, 13))) / SR)
        f0 = path(t, (0, 150), (0.25, 235 + 25 * i), (s, 160)) * (0.94 + 0.12 * shiver)
        x = mouth(voice(f0, 1.2) + 0.10 * hiss(len(t)), [(520, 180, 1), (1250, 300, 0.55), (2500, 600, 0.2)])
        keep(f"animals/sound/horse_nicker_{i}.wav", x * (0.25 + 0.75 * shiver) * path(t, (0, 0), (0.12, 1), (s * 0.7, 0.7), (s, 0)), 0.6)
    for i in range(4):
        t = time(0.16)
        x = np.sin(2 * np.pi * (92 + 9 * i) * t * (1 - 0.8 * t)) * np.exp(-t * 34) + 0.35 * band(hiss(len(t)), 180, 900) * np.exp(-t * 60) + 0.10 * np.sin(2 * np.pi * (520 + 60 * i) * t) * np.exp(-t * 95)
        keep(f"animals/sound/hoof_{i}.wav", x, 0.7)
    for i in range(2):
        s = 0.32
        t = time(s)
        f0 = path(t, (0, 420), (0.05, 640 + 60 * i), (s, 330))
        x = mouth(pulses(f0, 0.10) + 0.8 * hiss(len(t)), [(900, 300, 1), (1800, 500, 0.8), (3100, 800, 0.35)])
        keep(f"animals/sound/deer_bark_{i}.wav", wood(x * path(t, (0, 0), (0.02, 1), (0.12, 0.6), (s, 0)), 0.9, 0.25), 0.75)

    # --- you ------------------------------------------------------------------------------------------------------

    t = time(0.62)
    x = np.zeros_like(t)
    for at, f, a in ((0.0, 88, 1.0), (0.24, 104, 0.68)):
        u = np.maximum(t - at, 0)
        x += a * np.sin(2 * np.pi * f * u * (1 - 0.9 * u)) * np.exp(-u * 26) * np.minimum(1, u * 260)
    x = np.tanh(x * 2.2) + 0.03 * band(hiss(len(t)), 80, 400) * np.exp(-t * 14)
    keep("combat/sound/heart.wav", signal.sosfilt(signal.butter(2, 620, "low", fs=SR, output="sos"), x), 0.85)
    for i in range(3):
        t = time(0.26)
        x = np.zeros_like(t)
        for _ in range(42):  # it breaks in many small places
            at = abs(rng.normal(0.035, 0.035))
            u = t - at
            x += np.where(u > 0, np.exp(-np.maximum(u, 0) * rng.uniform(250, 900)) * np.sin(2 * np.pi * rng.uniform(900, 5200) * np.maximum(u, 0) + rng.uniform(0, 6)), 0) * rng.uniform(0.2, 1)
        x += 0.5 * band(hiss(len(t)), 250, 1300) * np.exp(-t * 30)
        keep(f"combat/sound/bite_{i}.wav", x, 0.6)
    for i in range(3):
        t = time(0.62)
        x = np.zeros_like(t)
        for k in range(2):
            u = np.maximum(t - 0.04 - 0.29 * k - rng.uniform(0, 0.03), 0)
            x += band(hiss(len(t)), 300, 1600) * np.exp(-((u - 0.05) ** 2) / 0.0007) + 0.35 * band(hiss(len(t)), 1800, 4200) * np.exp(-((u - 0.085) ** 2) / 0.00012)
        keep(f"combat/sound/chew_{i}.wav", x, 0.35)
    for i in range(2):
        t = time(0.30)
        u = np.maximum(t - 0.03, 0)
        f = path(t, (0, 300), (0.07, 210), (0.15, 430 + 40 * i), (0.30, 300))
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-((t - 0.11) ** 2) / 0.0022) + 0.5 * band(hiss(len(t)), 200, 900) * np.exp(-((t - 0.09) ** 2) / 0.0016)
        keep(f"combat/sound/gulp_{i}.wav", x, 0.5)
    print("done")


if __name__ == "__main__":
    everything()
