"""Turns Poly Haven skies into the pictures that world/day.gd slides through: tools/sky.py [names].

Each picture is 360 degrees wide with the sun in the middle column, and runs from just under the horizon at the bottom to
straight up at the top. Prints how high the sun stood when it was taken, which day.gd has to know.
"""

import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

# name: photo, how bright, tint, how colourful
SKIES = {
    "night": ("kloofendal_38d_partly_cloudy", 0.85, (0.38, 0.64, 1.10), 0.80),
    "first": ("qwantani_dusk_1", 0.30, (0.80, 0.90, 1.20), 1.0),
    "dawn": ("qwantani_dawn", 0.36, (1.05, 1.0, 0.96), 1.15),
    "morning": ("citrus_orchard", 0.36, (1.02, 1.0, 0.98), 1.0),
    "noon": ("kloofendal_48d_partly_cloudy", 0.95, (0.92, 1.06, 0.98), 0.88),
    "afternoon": ("kloofendal_38d_partly_cloudy", 0.95, (1.0, 1.0, 1.0), 1.0),
    "gold": ("evening_road_01", 0.46, (1.08, 1.0, 0.92), 1.0),
    "sunset": ("belfast_sunset", 0.32, (1.08, 1.0, 0.95), 1.12),
    "dusk": ("qwantani_dusk_2", 0.30, (1.0, 0.98, 1.04), 1.1),
}
WIDE, HIGH, UNDER = 4096, 1086, 0.03  # `UNDER` is how much of half a turn lies under the horizon
ONLY = sys.argv[1:]  # just these
OUT, CACHE = Path("world/sky"), Path("tools/cache/dl")


def photo(asset):
    file = CACHE / f"{asset}_4k.hdr"
    if not file.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-sfL", f"https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/4k/{asset}_puresky_4k.hdr", "-o", str(file)], check=True)
    im = cv2.imread(str(file), cv2.IMREAD_UNCHANGED)[..., ::-1].astype(np.float32)
    h, w = im.shape[:2]
    lum = cv2.GaussianBlur(im.sum(2), (0, 0), 6)[: h // 2]
    y, x = np.unravel_index(lum.argmax(), lum.shape)
    return np.roll(im, w // 2 - x, 1), 90 - (y + 0.5) / h * 180


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (asset, gain, tint, vivid) in SKIES.items():
        if ONLY and name not in ONLY:
            continue
        im, high = photo(asset)
        im = im * gain
        grey = (im @ np.float32([0.3, 0.55, 0.15]))[..., None]
        im = np.maximum(grey + (im - grey) * vivid, 0)
        # Bright light rolls off to white, but at night to blue.
        roll = lambda c: np.where(c > 0.6, 0.6 + 0.4 * (1 - np.exp(-(c - 0.6) / 0.4)), c)
        im = roll(im) * np.float32(tint) / max(tint) if name == "night" else roll(im * np.float32(tint))
        im = im[: int(im.shape[0] * (0.5 + UNDER))]
        out = np.where(im < 0.0031308, 12.92 * im, 1.055 * np.maximum(im, 1e-6) ** (1 / 2.4) - 0.055) * 255
        out = cv2.resize(out, (WIDE, HIGH), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(OUT / f"{name}.webp"), out.clip(0, 255).round().astype(np.uint8)[..., ::-1], [cv2.IMWRITE_WEBP_QUALITY, 97])
        print("%-10s sun at %2.0f" % (name, high))


main()
