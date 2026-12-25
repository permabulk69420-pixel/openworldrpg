"""The sounds of practice with wooden swords, made from nothing.

    python3 tools/knocks.py

Writes combat/sound/*.wav (48 kHz, 16 bit, mono, dry, peak -3 dBFS). A struck piece of wood is a handful of
ringing modes that are not in tune with each other and die fast, set off by a very short burst of noise.
Cloth, straw and air are shaped noise. Every file has its own seed, so a rebuild gives the same sounds.
"""

import math
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, lfilter, sosfilt

OUT = Path(__file__).resolve().parent.parent / "combat/sound"
SR = 48000
PEAK = 10 ** (-3 / 20)


def times(seconds):
    return np.arange(int(seconds * SR)) / SR


def band(x, lo=None, hi=None, order=2):
    if lo and hi:
        sos = butter(order, (lo, hi), "bandpass", fs=SR, output="sos")
    elif lo:
        sos = butter(order, lo, "highpass", fs=SR, output="sos")
    else:
        sos = butter(order, hi, "lowpass", fs=SR, output="sos")
    return sosfilt(sos, x)


def unit(x):
    return x / (np.abs(x).max() + 1e-12)


def noise(rng, n, lo=None, hi=None, order=2):
    return unit(band(rng.standard_normal(n), lo, hi, order))


def env(t, attack, decay):
    """Up in `attack` seconds, then away by a factor of e every `decay`."""
    return np.clip(t / max(attack, 1e-5), 0, 1) * np.exp(-np.maximum(t - attack, 0) / decay)


def mix(length, *layers):
    """layers: (start seconds, level, signal)."""
    out = np.zeros(int(length * SR))
    for at, level, x in layers:
        i = int(at * SR)
        k = min(len(x), len(out) - i)
        out[i:i + k] += x[:k] * level
    return out


def modes(rng, t, table, spread=0.025):
    """table: (frequency, level, time to fall 60 dB). Each is nudged, and split into a close pair that beats."""
    y = np.zeros_like(t)
    for f, a, t60 in table:
        f *= 1 + rng.uniform(-spread, spread)
        for g, b in ((1.0, 1.0), (1 + rng.uniform(0.008, 0.035), rng.uniform(0.25, 0.6))):
            y += a * b * np.sin(math.tau * f * g * t + rng.uniform(-0.6, 0.6)) * np.exp(-6.9 * t / (t60 * rng.uniform(0.8, 1.2)))
    return y


def struck_wood(rng, t, soft=0.0, pitch=1.0):
    """One waster ringing. soft 0..1 is how gently it was touched: less top, shorter."""
    table = [(f * pitch, a * rng.uniform(0.6, 1.3) * (1 - soft * min(f / 5500, 0.8)) * (1 - 0.7 * soft * (f < 300)), d * (1 - 0.35 * soft))
             for f, a, d in ((236, 0.34, 0.150), (463, 0.42, 0.160), (742, 0.85, 0.150), (1068, 1.0, 0.125), (1390, 0.80, 0.105),
                             (1915, 0.60, 0.078), (2630, 0.48, 0.056), (3490, 0.32, 0.040), (4720, 0.20, 0.026))]
    # a crowd of small short ones: the grain of the noise that wood makes, with no note in it
    for _ in range(46):
        f = math.exp(rng.uniform(math.log(500), math.log(8500)))
        table.append((f * pitch, rng.uniform(0.03, 0.15) * (1 - soft * min(f / 3500, 0.95)), rng.uniform(0.012, 0.060)))
    ring = modes(rng, t, table)
    # smear the start by the length of the contact
    hit = int((0.00025 + 0.0010 * soft) * SR)
    pulse = np.hanning(hit + 2)[1:-1]
    return unit(fftconvolve(ring, pulse / pulse.sum())[:len(t)])


def click(rng, seconds=0.003, lo=1800, hi=11000):
    t = times(seconds * 3)
    return noise(rng, len(t), lo, hi) * env(t, 0.00008, seconds / 3)


def rough(rng, t, decay, lo, hi):
    return noise(rng, len(t), lo, hi) * env(t, 0.0003, decay)


def clack(i):
    rng = np.random.default_rng(100 + i)
    t = times(0.36)
    a, b = rng.uniform(0.90, 1.08), rng.uniform(1.10, 1.32)
    one = struck_wood(rng, t, 0.0, a)
    two = struck_wood(rng, t, 0.05, b)
    layers = [(0, 0.85, one), (0.0002, 0.6, two), (0, 0.95, click(rng, rng.uniform(0.002, 0.004))),
              (0, 0.60, rough(rng, t, 0.005, 900, 6500)), (0, 0.22, np.sin(math.tau * rng.uniform(190, 290) * t) * env(t, 0.001, 0.014))]
    if i % 2:       # the blades chatter against each other once
        layers.append((rng.uniform(0.007, 0.014), rng.uniform(0.18, 0.32), struck_wood(rng, t, 0.3, a * 1.04)))
    return band(np.tanh(mix(0.36, *layers) * 1.3), 170, None, 1)


def knock(i):
    rng = np.random.default_rng(200 + i)
    t = times(0.26)
    a = rng.uniform(0.88, 1.06)
    return band(mix(0.26, (0, 0.9, struck_wood(rng, t, 0.6, a)), (0, 0.45, struck_wood(rng, t, 0.7, a * 1.21)),
               (0, 0.18, click(rng, 0.003, 900, 5000)), (0, 0.16, rough(rng, t, 0.005, 300, 2000))), 350, 5200, 1)


def body(t, rng, high, low, decay):
    """A dull mass giving way: a falling low tone."""
    f = low + (high - low) * np.exp(-t / 0.018)
    phase = math.tau * np.cumsum(f) / SR
    return np.sin(phase + rng.uniform(-0.3, 0.3)) * env(t, 0.0015, decay)


def chop(i):
    """A cleaver through a joint and into a thick block."""
    rng = np.random.default_rng(900 + i)
    t = times(0.30)
    y = mix(0.30, (0, 1.0, body(t, rng, rng.uniform(210, 250), rng.uniform(105, 125), rng.uniform(0.026, 0.034))), (0, 0.55, struck_wood(rng, t, 0.75, rng.uniform(0.52, 0.62)) * env(t, 0.0001, 0.040)),
            (0, 0.40, noise(rng, len(t), 250, 1400) * env(t, 0.0008, 0.012)), (0, 0.22, noise(rng, len(t), 1500, 6000) * env(t, 0.0004, 0.006)))
    return band(np.tanh(y * 1.2), 70, 7000, 1)


def cut(i):
    """A knife drawn through hide and flesh: a wet tearing with small catches in it."""
    rng = np.random.default_rng(950 + i)
    long = rng.uniform(0.20, 0.28)
    t = times(long)
    catches = np.zeros(len(t))
    at = 0.01
    while at < long - 0.03:
        k = int(at * SR)
        n = int(rng.uniform(0.004, 0.012) * SR)
        catches[k:k + n] += np.hanning(n)[:len(catches) - k] * rng.uniform(0.4, 1.0)
        at += rng.uniform(0.006, 0.020)
    swell = np.sin(np.pi * np.clip(t / long, 0, 1)) ** 0.7
    y = noise(rng, len(t), 500, 2600) * catches * swell + 0.35 * noise(rng, len(t), 180, 900) * swell + 0.16 * noise(rng, len(t), 2500, 7000) * catches * swell
    return band(y, 160, 7000, 1)


def thump(i):
    rng = np.random.default_rng(300 + i)
    t = times(0.24)
    y = mix(0.24,
            (0, 0.95, body(t, rng, rng.uniform(185, 240), rng.uniform(82, 105), rng.uniform(0.020, 0.028))),
            (0, 0.85, noise(rng, len(t), 80, 300) * env(t, 0.001, 0.030)),
            (0, 0.34, noise(rng, len(t), 700, 3800) * env(t, 0.0004, rng.uniform(0.006, 0.011))),       # cloth slap
            (0, 0.20, struck_wood(rng, t, 0.85, rng.uniform(0.8, 1.0)) * env(t, 0.0001, 0.014)),       # the blade, muffled
            (0.012, 0.07, noise(rng, len(t), 1200, 5000) * env(t, 0.012, 0.030)))                      # linen settling
    return np.tanh(y * 1.3)


def grains(rng, length, count, spread, lo, hi, short=(0.0006, 0.004)):
    """Many tiny snaps: dry stalks breaking and rubbing."""
    y = np.zeros(int(length * SR))
    for _ in range(count):
        at = min(rng.exponential(spread), length - 0.02)
        d = rng.uniform(*short)
        t = times(d * 4)
        f = math.exp(rng.uniform(math.log(lo), math.log(hi)))
        g = noise(rng, len(t), f * 0.7, min(f * 1.5, 20000)) * env(t, 0.0001, d)
        i = int(at * SR)
        y[i:i + len(g)] += g[:len(y) - i] * rng.uniform(0.15, 1.0) ** 2 * math.exp(-at / (spread * 2.5))
    return unit(y)


def straw(i):
    rng = np.random.default_rng(400 + i)
    length = rng.uniform(0.27, 0.34)
    t = times(length)
    # the rustle comes and goes unevenly
    flutter = np.clip(1 + 0.9 * unit(band(rng.standard_normal(len(t)), None, 38)), 0.05, 2)
    return np.tanh(mix(length,
                       (0, 0.80, body(t, rng, rng.uniform(170, 220), rng.uniform(80, 100), 0.022)),
                       (0, 0.45, noise(rng, len(t), 120, 600) * env(t, 0.001, 0.022)),
                       (0, 0.34, noise(rng, len(t), 800, 3500) * env(t, 0.0004, 0.008)),
                       (0.001, 0.65, grains(rng, length, 150, 0.038, 1100, 7500)),
                       (0.004, 0.16, noise(rng, len(t), 1800, 6500) * env(t, 0.018, 0.070) * flutter),
                       (0, 0.14, struck_wood(rng, t, 0.8, 0.95) * env(t, 0.0001, 0.012))) * 1.25)


def struck(i):
    rng = np.random.default_rng(500 + i)
    t = times(0.34)
    y = mix(0.34,
            (0, 1.0, body(t, rng, rng.uniform(120, 150), rng.uniform(46, 58), rng.uniform(0.038, 0.050))),
            (0, 0.45, body(t, rng, 260, rng.uniform(95, 115), 0.022)),
            (0, 0.95, noise(rng, len(t), 40, 190) * env(t, 0.001, 0.050)),
            (0, 0.42, noise(rng, len(t), 600, 3200) * env(t, 0.0003, 0.011)),        # the slap, close by
            (0, 0.20, struck_wood(rng, t, 0.75, 0.8) * env(t, 0.0001, 0.018)),
            (0.02, 0.06, noise(rng, len(t), 900, 3500) * env(t, 0.025, 0.055)))
    return np.tanh(y * 1.7)


def moving_band(x, centre, q):
    """A band pass whose middle moves sample by sample (a state variable filter)."""
    low = mid = 0.0
    out = np.zeros_like(x)
    damp = 1 / q
    for i in range(len(x)):
        f = 2 * math.sin(math.pi * centre[i] / SR)
        high = x[i] - low - damp * mid
        mid += f * high
        low += f * mid
        out[i] = mid
    return out


def swish(i):
    rng = np.random.default_rng(600 + i)
    length = (0.26, 0.29, 0.32, 0.35)[i]
    t = times(length)
    u = t / length
    peak = rng.uniform(0.50, 0.62)
    # rises and falls smoothly, loudest as the blade passes
    v = np.where(u < peak, np.sin(0.5 * math.pi * u / peak), np.cos(0.5 * math.pi * (u - peak) / (1 - peak)))
    v = np.clip(v, 0, 1)
    top = rng.uniform(1150, 1700)
    centre = 330 + (top - 330) * v ** 1.6
    src = rng.standard_normal(len(t))
    y = unit(moving_band(src, centre, 2.3)) + 0.35 * unit(moving_band(rng.standard_normal(len(t)), centre * 2.3, 1.6)) * v
    y += 0.30 * noise(rng, len(t), 180, 700)
    return band(y * v ** 2.6, 150, 7000)


def creak(rng, length):
    """Leather taking a hand: small stick and slip ticks."""
    y = np.zeros(int(length * SR))
    at = 0.004
    while at < length * 0.75:
        t = times(0.006)
        f = rng.uniform(500, 1900)
        g = noise(rng, len(t), f * 0.8, f * 1.4) * env(t, 0.0002, 0.0012)
        i = int(at * SR)
        y[i:i + len(g)] += g[:len(y) - i] * rng.uniform(0.3, 1.0)
        at += rng.uniform(0.003, 0.009)
    return y


def grab():
    rng = np.random.default_rng(700)
    t = times(0.11)
    return mix(0.11,
               (0, 0.75, noise(rng, len(t), 150, 1100) * env(t, 0.002, 0.013)),        # palm meeting the grip
               (0, 0.45, np.sin(math.tau * 135 * t) * env(t, 0.003, 0.012)),
               (0, 0.30, noise(rng, len(t), 1200, 4500) * env(t, 0.004, 0.018)),
               (0.012, 0.50, creak(rng, 0.09)))


def drop(i):
    """Pommel and point meet the ground one after the other, then it bounces and lies still."""
    rng = np.random.default_rng(800 + i)
    length = 0.62
    layers = []
    hits = ((0.0, 1.0, 1.0), (0.085, 0.75, 1.15), (0.215, 0.33, 1.05), (0.285, 0.20, 1.2), (0.36, 0.08, 1.1)) if i == 0 else \
           ((0.0, 0.85, 1.18), (0.135, 1.0, 0.95), (0.255, 0.30, 1.1), (0.31, 0.22, 1.02), (0.40, 0.07, 1.15))
    for at, level, pitch in hits:
        t = times(0.16)
        hit = mix(0.16,
                  (0, 0.85, body(t, rng, 190, rng.uniform(85, 110), 0.022)),
                  (0, 0.55, noise(rng, len(t), 100, 900) * env(t, 0.0006, 0.014)),     # packed earth
                  (0, 0.55, struck_wood(rng, t, 0.45, pitch * 0.92)),
                  (0, 0.16, click(rng, 0.002, 1500, 6000)),
                  (0.002, 0.12, grains(rng, 0.09, 22, 0.012, 1500, 6000, (0.0004, 0.0015))))   # grit
        layers.append((at, level * rng.uniform(0.9, 1.1), hit))
    return mix(length, *layers)


def finish(x, soft_start=False):
    x = band(x, 32, None)
    x = unit(x)
    if not soft_start:      # a hit begins at once
        first = int(np.argmax(np.abs(x) > 0.04))
        x = x[max(first - int(0.0003 * SR), 0):]
        n = int(0.0002 * SR)
        x[:n] *= np.linspace(0, 1, n)
    # drop the dead tail, then ease out
    loud = np.flatnonzero(np.abs(x) > 0.002)
    x = x[:loud[-1] + 1]
    n = min(int((0.020 if soft_start else 0.012) * SR), len(x))
    x[-n:] *= np.linspace(1, 0, n) ** 2
    return unit(x) * PEAK


def save(name, x):
    with wave.open(str(OUT / f"{name}.wav"), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(np.round(x * 32767).astype("<i2").tobytes())


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    made = {}
    for name, count, fn, soft in (("clack", 6, clack, False), ("knock", 4, knock, False), ("thump", 4, thump, False),
                                  ("straw", 4, straw, False), ("struck", 3, struck, False), ("swish", 4, swish, True),
                                  ("drop", 2, drop, False), ("chop", 3, chop, False), ("cut", 4, cut, True)):
        for i in range(count):
            made[f"{name}_{i}"] = finish(fn(i), soft)
    made["grab"] = finish(grab())
    for name, x in made.items():
        save(name, x)
        power = np.abs(np.fft.rfft(x)) ** 2
        freq = np.fft.rfftfreq(len(x), 1 / SR)
        onset = np.argmax(np.abs(x) > 0.1) / SR * 1000
        print("%-9s %4.0f ms  onset %.2f ms  middle %5.0f Hz  rms %.1f dB" % (
            name, len(x) / SR * 1000, onset, (freq * power).sum() / power.sum(), 20 * np.log10(np.sqrt(np.mean(x ** 2)))))


if __name__ == "__main__":
    main()
