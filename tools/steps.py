"""What the player's feet sound like, and on what they fall. From the repo root:

    python3 tools/steps.py && godot --headless --xr-mode off --script tools/steps.gd

Cuts player/steps/*.wav from CC0 recordings (credits.txt) and works out from the baked ground which of them belongs to every
square metre of the land. steps.gd writes that for the game, and packs the music.
"""

import json
import subprocess
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import signal

SR = 32000
DL, OUT, PACK = Path("tools/cache/dl/sound"), Path("player/steps"), Path("tools/cache/pack")
OGA = "https://opengameart.org/sites/default/files/"
FROM = {"fantozzi.7z": OGA + "Fantozzi-footsteps.7z", "gravel.7z": OGA + "corsica_s-walking_in_snow.7z", "steps.zip": OGA + "%5Bkdd%5DDifferentSteps_0.zip"}
ORDER = ("grass", "leaves", "earth", "gravel", "mud", "stone", "wood")
# needles moss grass path pebbles rock meadow mud dirt cobble soil straw, as in ground.gdshaderinc
KINDS = np.array([ORDER.index(k) for k in ("leaves", "grass", "grass", "earth", "gravel", "stone", "grass", "mud", "earth", "stone", "earth", "leaves")], np.uint8)
rng = np.random.default_rng(5)


def unpacked(name):
    to = DL / Path(name).stem
    if not to.exists():
        f = DL / name
        if not f.exists():
            subprocess.run(["curl", "-sfL", "-A", "openworldrpg-build/1.0", FROM[name], "-o", str(f)], check=True)
        if name.endswith(".zip"):
            zipfile.ZipFile(f).extractall(to)
        else:
            import py7zr

            py7zr.SevenZipFile(f).extractall(to)
    return to


def read(f):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(float)
    loud = np.sqrt(np.convolve(x**2, np.ones(480) / 480, "same"))
    x = x[max(0, np.argmax(loud > loud.max() * 0.10) - 200) :]
    return x / np.sqrt((x**2).mean())


def cut(x, low=None, high=None):
    if low:
        x = signal.sosfiltfilt(signal.butter(2, low, "high", fs=SR, output="sos"), x)
    if high:
        x = signal.sosfiltfilt(signal.butter(2, high, "low", fs=SR, output="sos"), x)
    return x


def slower(x, by):
    return np.interp(np.arange(0, len(x) - 1, by), np.arange(len(x)), x)


def lay(*parts):
    y = np.zeros(max(len(x) for x, _ in parts))
    for x, much in parts:
        y[: len(x)] += x * much
    return y


def write(name, i, x, loud):
    x = cut(x, 55)
    # As loud as each other where they are loudest, not by a single click.
    x = x / np.sqrt(np.convolve(x**2, np.ones(1600) / 1600, "same")).max() * loud
    x = np.tanh(x * 1.1) / 1.1
    x[:64] *= np.linspace(0, 1, 64)
    n = min(len(x) // 3, 2600)
    x[-n:] *= np.linspace(1, 0, n) ** 2
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "pcm_s16le", str(OUT / f"{name}_{i}.wav")], input=x.astype(np.float32).tobytes(), check=True)


def sounds():
    OUT.mkdir(parents=True, exist_ok=True)
    a, b, c = (unpacked(n) for n in FROM)
    sand, stone = (sorted(a.rglob(f"*flac/*{k}*.flac")) for k in ("Sand", "Stone"))
    pebbles = sorted(b.rglob("*covered_gravel_??.flac"))
    leaves, wood, mud = (sorted(c.rglob(f"{k}*.ogg")) for k in ("leaves", "wood", "mud"))
    for i in range(6):
        s, dry = read(sand[i]), slower(read(leaves[i % 2]), (0.86, 1.0, 1.16)[i // 2])
        write("grass", i, lay((cut(slower(s, 0.8), None, 700), 0.8), (cut(s, 1500, 6000), 0.35), (cut(dry, 1200), 0.45)), 0.16)
        write("leaves", i, lay((cut(slower(s, 0.75), None, 600), 0.7), (cut(dry, 500), 0.9)), 0.18)
        write("earth", i, lay((cut(slower(s, 0.86), None, 2600), 1.0), (cut(s, 2600), 0.25)), 0.20)
        write("gravel", i, cut(slower(read(pebbles[(3, 7, 9, 11, 13, 17)[i]]), 1.0), 120), 0.20)
        write("mud", i, lay((slower(read(mud[0]), 0.72 + 0.09 * i), 0.8), (cut(slower(s, 0.7), None, 500), 0.6)), 0.19)
        write("stone", i, cut(read(stone[i]), None, 7000), 0.20)
        write("wood", i, lay((slower(read(wood[i % 3]), 1.0 if i < 3 else 0.87), 1.0), (cut(read(stone[i]), 900, 5000), 0.22)), 0.24)


def ground():
    """A picture with a spot for every metre, and which chunk is in its corner."""
    at = [tuple(int(v) for v in f.stem.split("_")[1:]) for f in PACK.glob("near_*.json")]
    x0, z0 = min(x for x, _ in at), min(z for _, z in at)
    x1, z1 = max(x for x, _ in at), max(z for _, z in at)
    out = np.zeros(((z1 - z0 + 1) * 64, (x1 - x0 + 1) * 64), np.uint8)
    for x, z in at:
        d = json.loads((PACK / f"near_{x}_{z}.json").read_text())
        raw = np.memmap(PACK / f"near_{x}_{z}.bin", np.uint8, "r")
        much = []
        for k in ("layers", "layers2"):
            if k in d["arrays"]:
                o, n, h, w, c = d["arrays"][k]
                m = np.array(raw[o : o + n]).reshape(h, w, c).astype(float)
                much.append(m.reshape(64, h // 64, 64, w // 64, c).mean((1, 3)))
        much = np.concatenate(much, 2) / 255
        much = np.concatenate([np.maximum(0, 1 - much.sum(2, keepdims=True)), much], 2)[:, :, : len(d["kinds"])]
        out[(z - z0) * 64 : (z - z0 + 1) * 64, (x - x0) * 64 : (x - x0 + 1) * 64] = KINDS[np.array(d["kinds"])[much.argmax(2)]]
    Image.fromarray(out).save("tools/cache/feet.png")
    Path("tools/cache/feet.json").write_text(json.dumps([x0, z0]))
    print(out.shape, (x0, z0), {k: round(float((out == i).mean()), 3) for i, k in enumerate(ORDER)})


if __name__ == "__main__":
    sounds()
    ground()
