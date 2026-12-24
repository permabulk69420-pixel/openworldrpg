"""The sounds of a bow and its arrows, made from nothing.

    python3 tools/twangs.py

Writes combat/sound/*.wav (48 kHz, 16 bit, mono, dry, peak -3 dBFS), with the tools of knocks.py. A string is a
low note with partials a little out of tune that die fast; an arrow that sticks in wood goes on shivering.
Every file has its own seed, so a rebuild gives the same sounds.
"""

import math

import numpy as np

from knocks import OUT, SR, band, click, env, finish, grains, mix, modes, moving_band, noise, rough, save, times, unit

TAU = math.tau


def tone(f, t, phase=0.0):
    """A sine whose frequency may move."""
    f = np.broadcast_to(f, t.shape)
    return np.sin(TAU * np.cumsum(f) / SR + phase)


def knocky(rng, t, pitch, t60, table=((1.0, 1.0), (1.73, 0.8), (2.61, 0.55), (3.9, 0.35), (5.4, 0.2))):
    """A small dry wooden knock."""
    y = modes(rng, t, [(pitch * r, a * rng.uniform(0.7, 1.2), t60 / r ** 0.5) for r, a in table], 0.05)
    return unit(y * env(t, 0.00015, 1.0))


def loose(i):
    rng = np.random.default_rng(900 + i)
    t = times(0.20)
    f0 = rng.uniform(116, 148)
    note = np.zeros_like(t)
    # the string: sharp as it leaves the fingers, settling at once; partials not quite in tune
    bend = 1 + 0.10 * np.exp(-t / 0.012)
    for k, level, fall in ((1.0, 1.0, 0.026), (2.03, 0.62, 0.019), (3.11, 0.38, 0.014), (4.27, 0.22, 0.010), (5.62, 0.14, 0.007),
                           (8.3, 0.07, 0.005)):
        note += level * tone(f0 * k * rng.uniform(0.98, 1.02) * bend, t, rng.uniform(-0.5, 0.5)) * env(t, 0.0012, fall)
    y = mix(0.20,
            (0, 0.95, noise(rng, len(t), 600, 9000) * env(t, 0.00006, 0.0011)),          # the snap
            (0, 0.30, noise(rng, len(t), 1800, 5200) * env(t, 0.0002, 0.0045)),          # the string's slap
            (0.0002, 0.55, unit(note)),
            (0.001, 0.40, knocky(rng, t, rng.uniform(260, 340), 0.055)),                # the limbs coming to rest
            (0, 0.32, noise(rng, len(t), 90, 420) * env(t, 0.0006, 0.016)),
            (0.003, 0.05, noise(rng, len(t), 900, 3500) * env(t, 0.004, 0.022)))         # air off the limbs
    return np.tanh(y * 1.35)


def creak(i):
    """Stick and slip: a few little ticks, each ringing the same bit of wood."""
    rng = np.random.default_rng(920 + i)
    length = rng.uniform(0.055, 0.115)
    n = int(length * SR)
    excite = np.zeros(n)
    at = 0.0005
    gap = rng.uniform(0.004, 0.011)
    level = 1.0
    while at < length * 0.72:
        excite[int(at * SR)] += level * rng.choice((-1, 1))
        at += gap * rng.uniform(0.6, 1.5)
        gap *= rng.uniform(0.82, 1.22)
        level = rng.uniform(0.25, 1.0)
        if i % 3 == 0:      # a single tick or two
            at += length * 0.35
    t = times(0.014)
    f = rng.uniform(520, 1250)
    body = modes(rng, t, [(f, 1.0, 0.012), (f * 1.58, 0.7, 0.009), (f * 2.44, 0.45, 0.007), (f * 3.7, 0.3, 0.005)], 0.04)
    body += 0.5 * noise(rng, len(t), 1400, 6000) * env(t, 0.0001, 0.0009)
    y = np.convolve(excite, body)[:n]
    y += 0.05 * noise(rng, n, 1500, 5000) * np.sin(math.pi * np.arange(n) / n) ** 2 * np.abs(band(rng.standard_normal(n), None, 90)) * 8
    return band(y, 250, 7500)


def nock(i):
    rng = np.random.default_rng(940 + i)
    t = times(0.06)
    f = rng.uniform(1900, 2500)
    return mix(0.06,
               (0, 0.7, click(rng, 0.0016, 2200, 9000)),
               (0, 0.6, knocky(rng, t, f, 0.045)),
               (0.007, 0.35, knocky(rng, t, f * 1.27, 0.040)),        # it seats
               (0.007, 0.20, click(rng, 0.001, 3000, 10000)),
               (0, 0.12, np.sin(TAU * 420 * t) * env(t, 0.0005, 0.006)))


def fly(i):
    rng = np.random.default_rng(960 + i)
    length = (0.38, 0.43, 0.49)[i]
    t = times(length)
    u = t / length
    peak = rng.uniform(0.22, 0.34)
    # quick to come, slower to go
    v = np.where(u < peak, np.sin(0.5 * math.pi * u / peak) ** 2, np.cos(0.5 * math.pi * (u - peak) / (1 - peak)) ** 2.2)
    # high as it comes, dropping as it passes
    drop = 1 / (1 + np.exp(-(u - peak - 0.08) * 11))
    centre = rng.uniform(4200, 5200) * (1 - drop) + rng.uniform(1500, 2000) * drop
    y = unit(moving_band(rng.standard_normal(len(t)), centre, 1.6))
    y += 0.45 * unit(moving_band(rng.standard_normal(len(t)), centre * 0.42, 3.0))
    y += 0.22 * noise(rng, len(t), 3500, 11000)
    # the feathers buzz
    buzz = 1 + 0.30 * tone(rng.uniform(85, 110) * (1 - 0.25 * drop), t) + 0.35 * unit(band(rng.standard_normal(len(t)), None, 45))
    return band(y * v * buzz, 500, 12000)


def stick(i):
    rng = np.random.default_rng(980 + i)
    length = 0.19
    t = times(length)
    f = 75 + rng.uniform(70, 95) * np.exp(-t / 0.014)
    y = mix(length,
            (0, 0.70, tone(f, t) * env(t, 0.0006, rng.uniform(0.022, 0.028))),           # the butt takes it
            (0, 0.85, noise(rng, len(t), 130, 750) * env(t, 0.0004, 0.019)),
            (0, 0.60, noise(rng, len(t), 900, 4200) * env(t, 0.0002, 0.006)),
            (0, 0.45, click(rng, 0.002, 1500, 8000)),
            (0.001, 0.80, grains(rng, length, 110, 0.020, 1300, 7500)),                   # stalks parting
            (0.006, 0.12, noise(rng, len(t), 1800, 6500) * env(t, 0.008, 0.040)),
            (0.002, 0.20, knocky(rng, t, rng.uniform(300, 380), 0.05)))                  # the shaft, held fast
    return np.tanh(y * 1.5)


def wood(i):
    rng = np.random.default_rng(1000 + i)
    length = 0.46
    t = times(length)
    hit = mix(length,
              (0, 0.90, click(rng, 0.0018, 1000, 9000)),
              (0, 1.00, knocky(rng, t, rng.uniform(400, 480), 0.085)),
              (0, 0.55, knocky(rng, t, rng.uniform(980, 1200), 0.050)),
              (0, 0.55, np.sin(TAU * rng.uniform(170, 205) * t) * env(t, 0.0008, 0.022)),
              (0, 0.30, rough(rng, t, 0.005, 700, 5000)))
    # the shaft shivers: it flexes some tens of times a second, slowing a touch as it settles
    rate = rng.uniform(40, 54) * (1 + 0.08 * np.exp(-t / 0.05))
    swing = tone(rate, t)
    beat = (0.12 + np.abs(swing) ** 2.5)
    fall = env(t, 0.006, 0.068) * np.clip((0.42 - t) / 0.08, 0, 1)
    f = rng.uniform(185, 230)
    sing = sum(a * tone(f * r * (1 + 0.035 * swing), t, rng.uniform(0, TAU)) for r, a in ((1, 1.0), (2.76, 0.6), (5.4, 0.35), (8.9, 0.15)))
    shiver = unit(sing) * beat + 0.45 * noise(rng, len(t), 500, 2600) * beat + 0.45 * swing * 0.6
    return np.tanh(mix(length, (0, 1.0, unit(hit)), (0.004, 0.62, unit(shiver * fall))) * 1.25)


def earth(i):
    rng = np.random.default_rng(1020 + i)
    length = 0.17
    t = times(length)
    f = 62 + 80 * np.exp(-t / 0.012)
    y = mix(length,
            (0, 0.80, tone(f, t) * env(t, 0.001, 0.020)),
            (0, 0.85, noise(rng, len(t), 90, 650) * env(t, 0.0005, 0.017)),
            (0, 0.30, noise(rng, len(t), 900, 3200) * env(t, 0.0003, 0.007)),
            (0.001, 0.50, grains(rng, length, 70, 0.016, 1400, 6500, (0.0004, 0.0016))),      # grit
            (0.004, 0.09, knocky(rng, t, rng.uniform(250, 320), 0.06)))
    return np.tanh(y * 1.3)


def clatter(i):
    rng = np.random.default_rng(1040 + i)
    length = 0.42
    hits = ((0.0, 1.0), (rng.uniform(0.095, 0.120), 0.62), (rng.uniform(0.200, 0.235), 0.40), (rng.uniform(0.280, 0.310), 0.22))
    layers = []
    for at, level in hits[:4 if i else 3]:
        t = times(0.09)
        f = rng.uniform(700, 1000)
        one = mix(0.09,
                  (0, 0.75, knocky(rng, t, f, 0.085)),                                   # the shaft
                  (0, 0.45, knocky(rng, t, f * rng.uniform(2.9, 3.6), 0.028)),            # the iron head
                  (0, 0.40, click(rng, 0.0015, 2000, 10000)),
                  (0.006, 0.35, knocky(rng, t, f * 1.33, 0.030)),                        # its other end
                  (0.001, 0.14, grains(rng, 0.05, 10, 0.006, 2000, 7000, (0.0003, 0.0012))))
        layers.append((at, level, one))
    return mix(length, *layers)


def draw_arrow(i):
    rng = np.random.default_rng(1060 + i)
    length = 0.22
    t = times(length)
    u = t / length
    # the shaft sliding on leather, catching now and then
    slide = np.sin(math.pi * np.clip(u / 0.82, 0, 1)) ** 0.8
    catch = np.clip(1 + 0.7 * unit(band(rng.standard_normal(len(t)), None, 70)), 0.1, 2)
    y = unit(moving_band(rng.standard_normal(len(t)), 900 + 1100 * u, 1.1)) * slide * catch
    y += 0.45 * noise(rng, len(t), 200, 900) * slide * catch
    # then the feathers brush out over the lip
    brush = np.exp(-((u - 0.74) / 0.11) ** 2)
    y += 0.95 * noise(rng, len(t), 2800, 10000) * brush * np.clip(1 + 0.8 * tone(140, t), 0, 2)
    ticks = mix(length, (rng.uniform(0.15, 0.17), 0.45, grains(rng, 0.05, 14, 0.010, 2500, 8000, (0.0003, 0.001))),
                (0.004, 0.30, knocky(rng, times(0.03), rng.uniform(1100, 1500), 0.02)))
    return y * 0.6 + ticks


KINDS = (("loose", 4, loose, False), ("creak", 6, creak, False), ("nock", 2, nock, False), ("fly", 3, fly, True),
         ("stick", 4, stick, False), ("wood", 3, wood, False), ("earth", 2, earth, False), ("clatter", 2, clatter, False),
         ("draw_arrow", 2, draw_arrow, True))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, count, fn, soft in KINDS:
        for i in range(count):
            x = finish(fn(i), soft)
            save(f"{name}_{i}", x)
            power = np.abs(np.fft.rfft(x)) ** 2
            freq = np.fft.rfftfreq(len(x), 1 / SR)
            onset = np.argmax(np.abs(x) > 0.1) / SR * 1000
            # how long until it stays 30 and 40 dB under its loudest
            e = np.sqrt(np.convolve(x ** 2, np.ones(240) / 240, "same"))
            t30, t40 = (np.flatnonzero(e > e.max() * 10 ** (-d / 20))[-1] / SR * 1000 for d in (30, 40))
            print("%-12s %4.0f ms  onset %.2f  -30dB %3.0f  -40dB %3.0f  middle %5.0f Hz  rms %.1f dB" % (
                f"{name}_{i}", len(x) / SR * 1000, onset, t30, t40, (freq * power).sum() / power.sum(), 20 * np.log10(np.sqrt(np.mean(x ** 2)))))


if __name__ == "__main__":
    main()
