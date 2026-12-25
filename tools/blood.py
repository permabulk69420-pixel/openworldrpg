"""What a wounded deer leaves on the ground, and what is under his hide. From the repo root:

    python3 tools/blood.py

animals/blood.png: four splashes, two by two. Red is how much of the ground is covered, green how thick it lies.
animals/flesh.jpg: raw meat with fat and skin on it, from the town's own sheet, made so that it repeats.
"""
import cv2
import numpy as np

S = 256
rng = np.random.default_rng(31)


def splash(big, drops, spread):
    k = 4
    im = np.zeros((S * k, S * k), np.uint8)
    c = S * k / 2
    way = rng.uniform(0, 2 * np.pi)
    for _ in range(big):  # pools: a few circles run together
        a, r = rng.uniform(0, 2 * np.pi), rng.uniform(0, 0.10) * S * k
        x, y, q = c + np.cos(a) * r, c + np.sin(a) * r, rng.uniform(0.035, 0.085) * S * k
        for _ in range(9):
            b = rng.uniform(0, 2 * np.pi)
            cv2.circle(im, (int(x + np.cos(b) * q * 0.7), int(y + np.sin(b) * q * 0.7)), int(q * rng.uniform(0.35, 0.7)), 255, -1, cv2.LINE_AA)
    for _ in range(drops):  # drops thrown on, longer the further they went
        a = way + rng.normal(0, 1.1)
        r = abs(rng.normal(0, spread)) * S * k
        x, y = c + np.cos(a) * r, c + np.sin(a) * r
        q = rng.uniform(0.004, 0.017) * S * k
        if 0.06 * S * k < x < 0.94 * S * k and 0.06 * S * k < y < 0.94 * S * k:
            cv2.ellipse(im, (int(x), int(y)), (int(q * (1 + r / (S * k) * 3)), int(q)), np.degrees(a), 0, 360, 255, -1, cv2.LINE_AA)
    im = cv2.resize(im, (S, S), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    thick = np.clip(cv2.GaussianBlur(im, (0, 0), 5) * 1.5 - 0.35, 0, 1) * im
    return np.dstack([np.zeros_like(im), thick, im])


sheet = np.vstack([np.hstack([splash(3, 26, 0.20), splash(1, 34, 0.24)]), np.hstack([splash(0, 22, 0.22), splash(2, 14, 0.16)])])
cv2.imwrite("animals/blood.png", (sheet * 255 + 0.5).astype(np.uint8))

p = cv2.imread("art/town_paint.webp", cv2.IMREAD_COLOR)[5 * 2048 + 512 : 5 * 2048 + 1024, 2048 + 512 : 2048 + 1024].astype(np.float32)
n = cv2.GaussianBlur(rng.standard_normal((512 * 3, 512 * 3)).astype(np.float32), (0, 0), 26)[512:1024, 512:1024]
silver = np.clip(n / n.std() * 0.5 + 0.25, 0, 1)[..., None] * 0.42  # the thin skin over it
p = p * (1 - silver) + np.float32([150, 160, 205]) * silver
ramp = np.minimum(1, np.minimum(np.arange(512), np.arange(512)[::-1]) / 60.0).astype(np.float32)
for ax in (0, 1):  # fade each edge into the other side
    w = ramp[:, None, None] if ax == 0 else ramp[None, :, None]
    p = p * w + np.roll(p, 256, ax) * (1 - w)
cv2.imwrite("animals/flesh.jpg", p.clip(0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
