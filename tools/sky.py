"""Turns a Poly Haven sky into the picture the sky shader draws, with its sun where the light comes from.

Prints the sky's colours for world/light.gdshaderinc. The picture runs from just under the horizon
to straight up, with north (-Z) in the middle.
"""

import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

import land as L

ASSET = "kloofendal_38d_partly_cloudy_puresky"
SUN = np.array(L.SUN)
SUN /= np.linalg.norm(SUN)
file = Path("tools/cache/dl/sky.hdr")
if not file.exists():
    file.parent.mkdir(parents=True, exist_ok=True)
    info = json.loads(subprocess.check_output(["curl", "-sf", f"https://api.polyhaven.com/files/{ASSET}"]))
    subprocess.run(["curl", "-sfL", info["hdri"]["4k"]["hdr"]["url"], "-o", str(file)], check=True)
im = cv2.imread(str(file), cv2.IMREAD_UNCHANGED)[..., ::-1].astype(np.float32)
h, w = im.shape[:2]
lum = cv2.GaussianBlur(im.sum(2), (0, 0), 3)
y, x = np.unravel_index(lum.argmax(), lum.shape)
print("sun in the picture at %.0f degrees up" % (90 - (y + 0.5) / h * 180))
# Column of a direction: north in the middle, east to the right.
want = (np.arctan2(SUN[0], -SUN[2]) / (2 * np.pi) + 0.5) * w
im = np.roll(im, int(round(want - x)), 1)

el = np.pi / 2 - (np.arange(h) + 0.5) / h * np.pi
az = ((np.arange(w) + 0.5) / w - 0.5) * 2 * np.pi
d = np.dstack([np.cos(el)[:, None] * np.sin(az), np.repeat(np.sin(el)[:, None], w, 1), -np.cos(el)[:, None] * np.cos(az)])
solid = np.cos(el)[:, None] * (np.pi / h) * (2 * np.pi / w)
no_sun = np.where((d @ SUN > 0.985)[..., None], np.minimum(im, 1.2), im)
light = lambda n: ((no_sun * (np.clip(d @ np.array(n, float), 0, 1) * (d[..., 1] > 0) * solid)[..., None]).sum((0, 1)) / np.pi)
print("light from above", light([0, 1, 0]).round(3), " from the side", np.mean([light(n) for n in ([1, 0, 0], [-1, 0, 0], [0, 0, 1], [0, 0, -1])], 0).round(3))
low = (el > 0.02) & (el < 0.14)
print("horizon", im[low].mean((0, 1)).round(3), "by azimuth", [im[low][:, int(k * w / 8) : int((k + 1) * w / 8)].mean((0, 1)).round(2).tolist() for k in range(8)])

top = int(h * 0.5 + h * 0.03)
sky = im[:top]
sky = sky * 0.95
sky = np.where(sky > 0.6, 0.6 + 0.4 * (1 - np.exp(-(sky - 0.6) / 0.4)), sky)
rng = np.random.default_rng(1)
out = np.where(sky < 0.0031308, 12.92 * sky, 1.055 * np.maximum(sky, 1e-6) ** (1 / 2.4) - 0.055) * 255
out = cv2.resize(out, (4096, 1086), interpolation=cv2.INTER_AREA) + rng.uniform(-0.5, 0.5, (1086, 4096, 3))
Path("world/far").mkdir(parents=True, exist_ok=True)
cv2.imwrite("world/far/sky.png", out.clip(0, 255).round().astype(np.uint8)[..., ::-1])
print("rows", top, "of", h)
