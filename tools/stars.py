"""Writes the night sky for world/day.gd: the real stars, a hint of the Milky Way, and the face of the moon.

The stars are those of the Hipparcos catalogue as d3-celestial has them, the moon a NASA photograph from the three.js examples.
"""

import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

DL, OUT = Path("tools/cache/dl"), Path("world/sky")
for name, url in (("stars.6.json", "ofrohn/d3-celestial/master/data/"), ("moon_1024.jpg", "mrdoob/three.js/dev/examples/textures/planets/")):
    if not (DL / name).exists():
        DL.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-sfL", f"https://raw.githubusercontent.com/{url}{name}", "-o", str(DL / name)], check=True)


def stars():
    """Each is a place on a ball whose axis is the pole, how wide it is drawn, and its colour."""
    out = []
    way = lambda ra, dec: (np.cos(dec) * np.cos(ra), np.sin(dec), -np.cos(dec) * np.sin(ra))
    for s in json.loads((DL / "stars.6.json").read_text())["features"]:
        mag = s["properties"]["mag"]
        if mag > 5.1:
            continue
        bv = float(s["properties"]["bv"] or 0.5)
        much = 10 ** (-0.4 * mag)
        # Brighter stars are drawn both bigger and brighter, as an eye sees them.
        wide, bright = 0.0026 * (1 + 1.1 * much**0.33), min(1.6, 0.20 + 1.7 * much**0.42)
        cold, warm = np.array([0.72, 0.84, 1.0]), np.array([1.0, 0.74, 0.50])
        k = np.clip((bv + 0.2) / 1.8, 0, 1)
        colour = (cold * (1 - k) + warm * k) * bright
        out.append([*way(*np.radians(s["geometry"]["coordinates"])), wide, *colour])
    # The Milky Way: soft lights strewn along it, thickest towards its middle in Sagittarius.
    rng = np.random.default_rng(5)
    pole, middle = np.array(way(*np.radians((192.86, 27.13)))), np.array(way(*np.radians((266.4, -28.94))))
    side = np.cross(pole, middle)
    for i in range(80):
        l = rng.uniform(-np.pi, np.pi)
        near = 0.45 + 0.55 * np.exp(-((l / 1.1) ** 2))
        v = middle * np.cos(l) + side * np.sin(l) + pole * rng.normal(0, 0.055 + 0.05 * near)
        v /= np.linalg.norm(v)
        out.append([*v, rng.uniform(0.05, 0.12), *(np.array([0.80, 0.86, 1.0]) * near * rng.uniform(0.016, 0.040))])
    (OUT / "stars.json").write_text(json.dumps([round(float(v), 5) for s in out for v in s], separators=(",", ":")))
    print(len(out), "stars")


def moon():
    """The near side, a few days before it is full."""
    flat = cv2.imread(str(DL / "moon_1024.jpg")).astype(np.float32) / 255
    n = 768
    y, x = np.mgrid[0:n, 0:n]
    x, y = (x + 0.5) / n * 2.06 - 1.03, 1.03 - (y + 0.5) / n * 2.06
    r = np.hypot(x, y)
    z = np.sqrt(np.clip(1 - r * r, 0, 1))
    lon, lat = np.arctan2(x, z), np.arcsin(np.clip(y, -1, 1))
    h, w = flat.shape[:2]
    face = cv2.remap(flat, ((lon / (2 * np.pi) + 0.5) * w).astype(np.float32), ((0.5 - lat / np.pi) * h).astype(np.float32), cv2.INTER_LINEAR)
    grey = face.mean(2)
    grey = ((grey - 0.10) / 0.75).clip(0, 1) ** 1.15
    sun = np.array([0.62, 0.12, 0.78])
    lit = np.clip((x * sun[0] + y * sun[1] + z * sun[2]) * 5.0, 0, 1) ** 0.8
    a = np.clip((1 - r) * n / 2.06, 0, 1)
    im = np.dstack([grey * lit * c for c in (0.92, 0.98, 1.0)] + [a])
    im = cv2.resize(im, (256, 256), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(OUT / "moon.png"), (im.clip(0, 1) * 255 + 0.5).astype(np.uint8))


stars()
moon()
