"""The town's voices: hens, a cock, sheep, a dog, jackdaws, an anvil, the mill's creak, a fire, a door and crickets, cut from CC0 and public
domain recordings, and a church bell and an owl built from their partials. Short sounds are WAV, which starts without decoding."""

import subprocess
import zipfile
from pathlib import Path

import numpy as np
from scipy import signal

SR = 32000
DL, OUT = Path("tools/cache/dl/sound"), Path("world/sound")
OGA, WIKI = "https://opengameart.org/sites/default/files/", "https://upload.wikimedia.org/wikipedia/commons/"
FROM = {
    "forger.ogg": OGA + "forger_0.ogg", "sheep.flac": OGA + "sheep_baa.flac", "dog.wav": OGA + "dog_barking_mono.wav", "crows.ogg": OGA + "Crows.ogg", "creak.flac": OGA + "tree_creak.flac",
    "hen_egg.ogg": WIKI + "4/44/Hen_announcing_shes_lain_an_egg.ogg", "hen.ogg": WIKI + "5/57/Hen_cluck.ogg", "hens.ogg": WIKI + "0/00/Hens_leaving_coop.ogg", "rooster.ogg": WIKI + "0/0d/Medium_rooster_crowing.ogg",
    "fire.wav": OGA + "fire.wav", "wood_metal.zip": OGA + "100-CC0-wood-metal-SFX.zip",
    "crickets.mp3": OGA + "crickets_1.mp3",
    "kenney.zip": OGA + "RPGsounds_Kenney.zip",
}


def fetch(name):
    f = DL / name
    if not f.exists():
        DL.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-sfL", "-A", "openworldrpg-build/1.0", FROM[name], "-o", str(f)], check=True)
    return f


def read(name):
    f = fetch(name)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


def clean(x, low):
    """Take the rumble out from under it."""
    return signal.sosfiltfilt(signal.butter(3, low, "high", fs=SR, output="sos"), x)


def write(name, x, peak=0.8, soft=0.006):
    x = x / np.abs(x).max() * peak
    n = int(soft * SR)
    x[:n] *= np.linspace(0, 1, n)
    m = min(len(x) // 4, int(0.08 * SR))
    x[-m:] *= np.linspace(1, 0, m)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "pcm_s16le", str(OUT / f"{name}.wav")], input=x.astype(np.float32).tobytes(), check=True)
    print("%-10s %.2f s" % (name, len(x) / SR))


def night():
    """Crickets near and far for half a minute, and it goes round without a seam."""
    x = clean(read("crickets.mp3"), 900)
    x = x[int(0.1 * SR) : -int(0.1 * SR)] / np.abs(x).std()
    n = int(33 * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for by, loud, dull, turns, at in ((1.0, 1.0, 14000, 2, 0.0), (0.93, 0.6, 6500, 3, 0.3), (1.07, 0.5, 5200, 5, 0.6)):
        lay = np.interp((t * SR * by + at * len(x)) % (len(x) - 1), np.arange(len(x)), x)
        lay = signal.sosfilt(signal.butter(2, dull, fs=SR, output="sos"), lay)
        # They swell and fall away, each lot in its own time. A seam in the recording is hidden under the others.
        y += lay * loud * (0.62 + 0.38 * np.sin(2 * np.pi * (turns * t / 33 + at)))
    # A breath of wind under them.
    wind = signal.sosfilt(signal.butter(2, [90, 420], "band", fs=SR, output="sos"), np.random.default_rng(8).normal(size=n + SR))[SR:]
    y += wind / wind.std() * 0.5 * (0.6 + 0.4 * np.sin(2 * np.pi * t / 33))
    k = int(1.0 * SR)
    fade = np.sin(np.linspace(0, np.pi / 2, k))
    y[:k] = y[:k] * fade + y[-k:] * fade[::-1]
    y = np.tanh(y[:-k] / y.std() * 0.11) * 0.9
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "libvorbis", "-q:a", "4", str(OUT / "night.ogg")], input=y.astype(np.float32).tobytes(), check=True)


def owls():
    """A tawny owl: one long hoot, a wait, a short one, and then a long one that trembles. And his mate, who says kewick."""
    rng = np.random.default_rng(12)

    def hoot(long, pitch, shake=0.0):
        t = np.arange(int(long * SR)) / SR
        f = pitch * (1 + 0.035 * np.sin(np.pi * np.clip(t / long, 0, 1)) - 0.03 * t / long)
        if shake:
            f = f * (1 + 0.012 * np.sin(2 * np.pi * 14 * t))
        w = 2 * np.pi * np.cumsum(f) / SR
        a = np.clip(t / 0.05, 0, 1) * np.clip((long - t) / 0.14, 0, 1) * (1 - shake * (0.5 + 0.5 * np.sin(2 * np.pi * 14 * t)))
        breath = signal.sosfilt(signal.butter(2, [pitch * 0.8, pitch * 1.5], "band", fs=SR, output="sos"), rng.normal(size=len(t)))
        return a * (np.sin(w) + 0.13 * np.sin(2 * w) + 0.05 * np.sin(3 * w) + 0.10 * breath / breath.std())

    def among_trees(y):
        """What comes back from the wood."""
        n = int(1.6 * SR)
        tail = rng.normal(size=n) * np.exp(-np.arange(n) / SR / 0.32) * np.clip(np.arange(n) / SR / 0.03, 0, 1)
        tail = signal.sosfilt(signal.butter(1, 1500, fs=SR, output="sos"), tail)
        wet = signal.fftconvolve(y, tail)
        return np.r_[y, np.zeros(n - 1)] + wet / np.abs(wet).max() * np.abs(y).max() * 0.38

    y = np.zeros(int(5.0 * SR))
    for at, long, pitch, shake, loud in ((0.0, 0.75, 830, 0, 0.9), (2.35, 0.13, 800, 0, 0.45), (2.62, 1.45, 850, 0.6, 1.0)):
        x = hoot(long, pitch, shake) * loud
        y[int(at * SR) : int(at * SR) + len(x)] += x
    write("owl_0", among_trees(y), 0.75, 0.02)
    y = np.zeros(int(1.1 * SR))
    for at, long, low, high in ((0.0, 0.11, 900, 1250), (0.14, 0.24, 1150, 2050)):
        t = np.arange(int(long * SR)) / SR
        f = low + (high - low) * np.sin(np.pi * np.clip(t / long, 0, 1) * 0.72)
        w = 2 * np.pi * np.cumsum(f) / SR
        y[int(at * SR) : int(at * SR) + len(t)] += np.clip(t / 0.012, 0, 1) * np.clip((long - t) / 0.06, 0, 1) * (np.sin(w) + 0.4 * np.sin(2 * w) + 0.2 * np.sin(3 * w))
    write("owl_1", among_trees(y), 0.6, 0.004)


if __name__ == "__main__":
    for file, low, cuts in (
        ("hen_egg.ogg", 260, (("hen_0", 0.02, 2.48), ("hen_1", 2.58, 4.34), ("hen_2", 3.4, 6.0), ("hen_3", 8.0, 9.15))), ("hen.ogg", 260, (("hen_4", 0.2, 1.2),)),
        ("rooster.ogg", 220, (("cock_0", 2.84, 5.55),)), ("sheep.flac", 160, (("sheep_0", 0.1, 0.87),)), ("dog.wav", 160, (("dog_0", 0.0, 2.03), ("dog_1", 0.5, 0.95))),
        ("crows.ogg", 600, (("daw_0", 4.2, 6.1), ("daw_1", 1.55, 2.75), ("daw_2", 8.1, 9.3))), ("creak.flac", 90, (("creak_0", 0.2, 2.15), ("creak_1", 3.05, 3.7), ("creak_2", 1.15, 2.0))),
        ("forger.ogg", 120, (("anvil_0", 0.655, 2.4), ("anvil_1", 0.07, 0.385), ("anvil_2", 0.385, 0.65))),
    ):
        x = clean(read(file), low)
        for name, t0, t1 in cuts:
            write(name, x[int(t0 * SR) : int(t1 * SR)].copy(), soft=0.25 if name.startswith("daw") else 0.006)
    # A fire that goes round without a seam: its end is laid over its beginning.
    x = clean(read("fire.wav"), 130)
    n = int(1.5 * SR)
    fade = np.sin(np.linspace(0, np.pi / 2, n))
    x[:n] = x[:n] * fade + x[-n:] * fade[::-1]
    x = np.tanh(x[:-n] / np.abs(x).std() * 0.10) * 0.9
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "libvorbis", "-q:a", "4", str(OUT / "fire.ogg")], input=x.astype(np.float32).tobytes(), check=True)
    # An iron ring turned, and a heavy door that groans open and falls to.
    with zipfile.ZipFile(fetch("wood_metal.zip")) as z:
        for name in ("metal_open_01", "wood_squeak_01", "wood_squeak_02", "wood_close_01"):
            (DL / f"{name}.ogg").write_bytes(z.read(f"{name}.ogg"))
    lower = lambda x, by: np.interp(np.arange(0, len(x) - 1, by), np.arange(len(x)), x)
    write("latch", clean(lower(read("metal_open_01.ogg"), 0.82), 110)[int(0.074 * SR) : int(0.7 * SR)], 0.7, 0.001)
    y = np.zeros(int(1.5 * SR))
    for name, at, by, loud in (("wood_squeak_01", 0.0, 0.42, 0.34), ("wood_squeak_02", 0.42, 0.50, 0.24), ("wood_close_01", 0.86, 0.62, 0.9), ("metal_open_01", 0.93, 0.70, 0.16)):
        x = lower(read(f"{name}.ogg"), by)
        i = int(at * SR)
        k = min(len(x), len(y) - i)
        y[i : i + k] += x[:k] / np.abs(x).max() * loud
    write("door", clean(y, 45), 0.8, 0.004)
    # The book opened, shut and leafed through.
    with zipfile.ZipFile(fetch("kenney.zip")) as z:
        for name, was in (("open", "bookOpen"), ("shut", "bookClose"), ("leaf_0", "bookFlip1"), ("leaf_1", "bookFlip2"), ("leaf_2", "bookFlip3"), ("coins_0", "handleCoins"), ("coins_1", "handleCoins2")):
            (DL / f"{was}.ogg").write_bytes(z.read(next(n for n in z.namelist() if n.endswith(was + ".ogg"))))
            FROM[f"{was}.ogg"] = ""
            write(f"../../book/sound/{name}", clean(read(f"{was}.ogg"), 90), 0.7, 0.003)
    night()
    owls()
    # A bell of about half a tonne, struck once: hum, prime, tierce, quint, nominal and what is above them.
    t = np.arange(int(9 * SR)) / SR
    rng = np.random.default_rng(3)
    y = np.zeros_like(t)
    for ratio, amp, life in ((0.5, 0.55, 5.5), (1.0, 0.6, 3.4), (1.19, 0.75, 2.6), (1.5, 0.22, 1.7), (2.0, 1.0, 2.0), (2.51, 0.35, 1.1), (2.66, 0.28, 1.0), (3.01, 0.45, 0.9), (4.17, 0.32, 0.55), (5.43, 0.24, 0.36), (6.8, 0.15, 0.22), (8.2, 0.1, 0.14)):
        for side in (-1, 1):
            f = 392 * ratio * (1 + side * 0.0007 * rng.uniform(0.6, 1.4))
            y += amp * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-t / life) * (1 - np.exp(-t * 900))
    clap = rng.normal(size=len(t)) * np.exp(-t * 90)
    write("bell", y + signal.sosfilt(signal.butter(2, [900, 5000], "band", fs=SR, output="sos"), clap) * 1.6, 0.85)
