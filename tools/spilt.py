"""What has been spilt on the sand of the cellar: pit/blood.webp, a picture that is multiplied over the ground, 5.8 m wide. White
is nothing, brown is old and red is tonight's. python3 tools/spilt.py"""
from pathlib import Path

import cv2
import numpy as np

N, WIDE = 1536, 5.8
rng = np.random.default_rng(23)
px = N / WIDE


def noise(f, seed):
    r = np.random.default_rng(seed)
    q = np.hypot(*np.meshgrid(np.fft.fftfreq(N) * N, np.fft.fftfreq(N) * N))
    h = np.fft.ifft2(np.fft.fft2(r.normal(size=(N, N))) * np.exp(-((np.log(np.maximum(q, 0.5) / f)) ** 2) / 0.7)).real
    return ((h - h.mean()) / h.std()).astype(np.float32)


wob = [noise(f, i) for i, f in enumerate((14, 14, 60, 60, 190))]
Y, X = np.mgrid[0:N, 0:N].astype(np.float32)
warp = lambda im, k: cv2.remap(im, X + (wob[0] * 9 + wob[2] * 3.2) * k, Y + (wob[1] * 9 + wob[3] * 3.2) * k, cv2.INTER_LINEAR, borderValue=0)
at = lambda x, y: (int((x / WIDE + 0.5) * N * 16), int((y / WIDE + 0.5) * N * 16))


def spot(im, x, y, r, stretch=1.0, turn=0.0, v=1.0):
    cv2.ellipse(im, (at(x, y), (r * 2 * px * stretch * 16, r * 2 * px * 16), turn) if False else at(x, y), (int(r * px * stretch * 16), int(r * px * 16)), turn, 0, 360, v, -1, cv2.LINE_AA, 4)


def layer(pools, smears, sprays, drops, soft):
    im = np.zeros((N, N), np.float32)
    for _ in range(pools):
        a, d = rng.uniform(0, 2 * np.pi), 2.1 * np.sqrt(rng.uniform(0.02, 1))
        x, y, r = d * np.cos(a), d * np.sin(a), rng.uniform(0.05, 0.17)
        for _ in range(7):
            spot(im, x + rng.normal() * r * 0.6, y + rng.normal() * r * 0.6, r * rng.uniform(0.3, 0.8), rng.uniform(1, 1.6), rng.uniform(0, 180))
    for _ in range(smears):  # where somebody was dragged, or slid
        a, d = rng.uniform(0, 2 * np.pi), 1.9 * np.sqrt(rng.uniform(0, 1))
        p = np.array([d * np.cos(a), d * np.sin(a)])
        way = rng.uniform(0, 2 * np.pi)
        for k in range(rng.integers(5, 13)):
            q = p + np.array([-np.sin(way), np.cos(way)]) * rng.normal() * 0.07
            long, bend = rng.uniform(0.2, 0.9), rng.normal() * 0.5
            t = np.linspace(0, 1, 14)
            line = np.array([at(q[0] + np.cos(way + bend * s) * long * s, q[1] + np.sin(way + bend * s) * long * s) for s in t], np.int32)
            cv2.polylines(im, [line], False, float(rng.uniform(0.35, 0.9)), max(1, int(rng.uniform(0.004, 0.022) * px)), cv2.LINE_AA, 4)
    im = warp(im, 1.0)
    for _ in range(sprays):  # thrown from a face by a fist
        a, d = rng.uniform(0, 2 * np.pi), 1.7 * np.sqrt(rng.uniform(0, 1))
        x, y, way = d * np.cos(a), d * np.sin(a), rng.uniform(0, 2 * np.pi)
        for _ in range(rng.integers(14, 40)):
            far, off = rng.exponential(0.32), rng.normal() * 0.18
            r = rng.exponential(0.006) + 0.0022
            spot(im, x + np.cos(way + off) * far, y + np.sin(way + off) * far, min(r, 0.022), 1 + far * 3, np.degrees(way + off))
    for _ in range(drops):
        a, d = rng.uniform(0, 2 * np.pi), 2.6 * np.sqrt(rng.uniform(0, 1))
        spot(im, d * np.cos(a), d * np.sin(a), min(rng.exponential(0.006) + 0.003, 0.025), rng.uniform(1, 1.5), rng.uniform(0, 180))
    # The sand drinks it unevenly, and feet have carried it about.
    im = cv2.GaussianBlur(im, (0, 0), soft)
    return np.clip(im * (0.80 + 0.22 * wob[2] + 0.18 * wob[4]) + 0.0, 0, 1)


old, last, new = layer(46, 30, 10, 320, 5.0), layer(24, 16, 16, 260, 2.2), layer(12, 8, 16, 220, 1.0)
edge = np.clip((WIDE / 2 - np.hypot((X / N - 0.5) * WIDE, (Y / N - 0.5) * WIDE)) / 0.35, 0, 1)
out = np.ones((N, N, 3), np.float32)
grey = np.clip(0.5 + 0.30 * wob[0], 0, 1) * 0.22 * edge  # trodden in until it is only dirt
out *= 1 - grey[..., None] * np.float32([0.7, 0.85, 0.9])
for a, c, k in ((old, (0.34, 0.185, 0.13), 0.80), (last, (0.30, 0.095, 0.065), 0.88), (new, (0.27, 0.022, 0.018), 0.96)):
    out *= 1 - (a * k * edge)[..., None] * (1 - np.float32(c))
Path("pit").mkdir(exist_ok=True)
cv2.imwrite("pit/blood.webp", (np.clip(out, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)[..., ::-1], [cv2.IMWRITE_WEBP_QUALITY, 90])
cv2.imwrite("/tmp/blood.jpg", cv2.resize((np.clip(out * np.float32([0.42, 0.33, 0.22]) , 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)[..., ::-1], (900, 900), interpolation=cv2.INTER_AREA))
