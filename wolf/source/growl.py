"""Short warning growl. Rough exhalation and asymmetric glottal pulses through three resonances."""

from pathlib import Path

import numpy as np
from scipy.io.wavfile import write
from scipy.ndimage import gaussian_filter1d
from scipy.signal import butter, sosfilt

rate = 32000
rng = np.random.default_rng(78)
t = np.arange(int(rate * 0.86)) / rate


def rough(width):
    f = gaussian_filter1d(rng.normal(size=len(t)), width)
    return f / f.std()


def band(x, lo, hi):
    return sosfilt(butter(2, [lo, hi], btype="bandpass", fs=rate, output="sos"), x)


frequency = 82 + 21 * t + 22 * t * t + 10 * rough(138) + 7 * rough(20)
pulse = (frequency / rate).cumsum() % 1
voice = (np.exp(-(((pulse - 0.37) / 0.17) ** 2)) - 0.55 * np.exp(-(((pulse - 0.72) / 0.11) ** 2))) * (
    1 + 0.32 * rough(110)
)
voice *= 0.87 + 0.3 * np.sin(2 * np.pi * (24 * t + 3 * rough(1000)))
breath = rough(1)
v = voice + 0.27 * breath
signal = (
    band(v, 76, 187)
    + 1.6 * band(v, 305, 446)
    + 0.76 * band(v, 611, 840)
    + 0.39 * band(v, 1270, 1530)
    + 0.13 * band(breath, 1750, 4700)
)
shape = np.interp(t, [0, 0.13, 0.31, 0.49, 0.69, 0.789, 0.86], [0, 0.52, 0.44, 0.61, 1, 0.57, 0])
signal = np.tanh(signal * 2.6) * shape
write(Path(__file__).resolve().parents[1] / "growl.wav", rate, np.int16(signal * 26400))
