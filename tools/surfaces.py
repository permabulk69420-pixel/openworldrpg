"""Downloads the 2K materials from Poly Haven, grades them into one family, and stacks them for the shaders.

Two stacks. The ground's has height in its alpha, to blend by. The town's has roughness in its alpha:
every wall, roof, fence and barrel is cut from it, so the whole town is one material.
Run with --look to write previews only.
"""

import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

DL = Path("tools/cache/dl/surfaces")
SIZE = 2048

# name, asset, mean colour to grade to (linear), how much of its own colour variety to keep, metres it covers
GROUND = [
    ("needles", "forrest_ground_03", (0.104, 0.063, 0.032), 1.0, 2.4),
    ("moss", "forest_leaves_02", (0.063, 0.080, 0.020), 1.0, 2.4),
    ("grass", "leafy_grass", (0.070, 0.092, 0.026), 1.0, 2.4),
    ("path", "forest_ground_04", (0.114, 0.080, 0.049), 1.0, 2.4),
    ("pebbles", "ganges_river_pebbles", (0.109, 0.100, 0.084), 1.0, 2.4),
    ("rock", "mossy_rock", (0.094, 0.099, 0.065), 1.0, 2.4),
    ("meadow", "sparse_grass", (0.098, 0.104, 0.036), 0.9, 2.4),
    ("mud", "brown_mud_03", (0.076, 0.053, 0.035), 0.8, 2.4),
    ("dirt", "brown_mud_rocks_01", (0.094, 0.070, 0.047), 0.9, 2.4),
    ("cobble", "grassy_cobblestone", (0.088, 0.077, 0.059), 0.8, 2.4),
    ("soil", "farm_soil", (0.110, 0.074, 0.046), 0.9, 2.4),
    ("straw", "withered_grass", (0.250, 0.190, 0.095), 0.9, 2.4),
]
TOWN = [
    ("lime", "worn_mossy_plasterwall", (0.37, 0.33, 0.255), 0.6, 2.5),
    ("daub", "rough_plaster_broken", (0.29, 0.215, 0.130), 0.9, 2.5),
    ("beam", "rough_wood", (0.085, 0.060, 0.040), 0.7, 1.5),
    ("boards", "brown_planks_03", (0.140, 0.105, 0.074), 0.8, 2.0),
    ("rubble", "stone_wall", (0.230, 0.205, 0.160), 0.8, 2.2),
    ("ashlar", "medieval_blocks_03", (0.270, 0.235, 0.175), 0.8, 2.5),
    ("thatch", "thatch_roof_angled", (0.092, 0.075, 0.051), 0.7, 2.2),
    ("shingle", "grey_roof_01", (0.084, 0.072, 0.058), 0.8, 2.0),
    ("tile", "clay_roof_tiles_03", (0.088, 0.047, 0.034), 0.9, 2.0),
    ("straw", "thatch_roof_angled", (0.290, 0.215, 0.100), 0.8, 1.5),
    ("plank", "brown_planks_09", (0.200, 0.140, 0.084), 0.8, 1.6),
    ("iron", "rust_coarse_01", (0.050, 0.044, 0.040), 0.5, 1.0),
    ("linen", "rough_linen", (0.420, 0.370, 0.280), 0.8, 0.8),
    ("painted", None, None, 1.0, 1.0),
]


def fetch(asset, kind):
    names = {"color": ("Diffuse", "diff"), "normal": ("nor_gl",), "rough": ("Rough",), "height": ("Displacement",)}[kind]
    out = DL / f"{asset}_{kind}.jpg"
    if out.exists():
        return out
    DL.mkdir(parents=True, exist_ok=True)
    info = DL / f"{asset}.json"
    if not info.exists():
        subprocess.run(["curl", "-sfL", f"https://api.polyhaven.com/files/{asset}", "-o", str(info)], check=True)
    files = json.loads(info.read_text())
    for n in names:
        if n in files:
            subprocess.run(["curl", "-sfL", "--retry", "3", files[n]["2k"]["jpg"]["url"], "-o", str(out)], check=True)
            return out
    return None


def picture(asset, kind):
    f = fetch(asset, kind)
    if f is None:
        return None
    im = cv2.imread(str(f), cv2.IMREAD_COLOR)[..., ::-1]
    if im.shape[0] != SIZE:
        im = cv2.resize(im, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
    return im


def graded(asset, mean, keep):
    """The colour map moved to a mean colour, with its broad stains evened out a little so that it repeats well."""
    c = (picture(asset, "color").astype(np.float32) / 255) ** 2.2
    big = np.pad(cv2.resize(c, (128, 128), interpolation=cv2.INTER_AREA), ((128, 128), (128, 128), (0, 0)), mode="wrap")
    broad = cv2.resize(cv2.GaussianBlur(big, (0, 0), 14)[128:256, 128:256], (SIZE, SIZE), interpolation=cv2.INTER_CUBIC)
    c = c / np.maximum(broad, 0.01) ** 0.55
    c = c / c.mean((0, 1))
    grey = c.mean(2, keepdims=True)
    c = grey + (c - grey) * keep
    return (np.clip(c * np.float32(mean), 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)


def calm(c, k):
    """Take some of the contrast out."""
    f = c.astype(np.float32)
    return (f + (f.mean((0, 1)) - f) * k + 0.5).clip(0, 255).astype(np.uint8)


def furrows(c, a, n):
    """Plough ridges, eight to a tile, running east and west."""
    t = np.arange(SIZE)[:, None] / SIZE * 8 * 2 * np.pi
    t = t + 0.35 * np.sin(np.arange(SIZE)[None] / SIZE * 4 * np.pi)
    c = (c * (0.80 + 0.26 * np.cos(t))[..., None]).clip(0, 255).astype(np.uint8)
    a = (a * 0.45 + 70 * (1 + np.cos(t))).clip(0, 255).astype(np.uint8)
    g = (n[..., 1].astype(np.float32) - 88 * -np.sin(t)).clip(0, 255)
    return c, a, np.dstack([n[..., 0], g.astype(np.uint8), n[..., 2]])


def one(im):
    return im[..., 0] if im is not None else np.full((SIZE, SIZE), 200, np.uint8)


def stack(rows, folder, out_color, out_normal, alpha, bumps):
    """Colour goes out at full size. The bumps are stored `bumps` pixels a side, which is as much as shows."""
    folder.mkdir(parents=True, exist_ok=True)
    wide = 4
    high = -(-len(rows) // wide)
    color = np.zeros((high * SIZE, wide * SIZE, 4), np.uint8)
    normal = np.full((high * SIZE, wide * SIZE, 3), (128, 128, 255), np.uint8)
    thumbs = []
    for i, (name, asset, mean, keep, _) in enumerate(rows):
        if asset:
            c, a, n = graded(asset, mean, keep), one(picture(asset, alpha)), picture(asset, "normal")
            if name == "lime":
                c = calm(c, 0.45)
            if name == "dirt":
                c = calm(c, 0.4)
            if name == "soil":
                c, a, n = furrows(c, a, n)
            if name == "straw" and alpha == "rough":
                c, a, n = (np.roll(v, SIZE // 3, 0) for v in (c, a, n))
            if alpha == "height":
                a = cv2.normalize(a, None, 0, 255, cv2.NORM_MINMAX)
        else:
            f = Path(f"art/{name}.png")
            rgba = cv2.imread(str(f), cv2.IMREAD_UNCHANGED) if f.exists() else np.full((SIZE, SIZE, 4), 128, np.uint8)
            c, a, n = rgba[..., 2::-1], rgba[..., 3], np.full((SIZE, SIZE, 3), (128, 128, 255), np.uint8)
        y, x = i // wide * SIZE, i % wide * SIZE
        color[y : y + SIZE, x : x + SIZE] = np.dstack([c, a])
        normal[y : y + SIZE, x : x + SIZE] = n
        cv2.imwrite(str(folder / f"{name}.jpg"), cv2.resize(c, (1024, 1024), interpolation=cv2.INTER_AREA)[..., ::-1], [1, 90])
        cv2.imwrite(str(folder / f"{name}_normal.jpg"), cv2.resize(n, (1024, 1024), interpolation=cv2.INTER_AREA)[..., ::-1], [1, 90])
        thumbs.append(cv2.resize(c, (320, 320), interpolation=cv2.INTER_AREA))
        print(name, "done", flush=True)
    while len(thumbs) % 6:
        thumbs.append(np.zeros((320, 320, 3), np.uint8))
    cv2.imwrite(str(folder / "sheet.jpg"), np.vstack([np.hstack(thumbs[k : k + 6]) for k in range(0, len(thumbs), 6)])[..., ::-1])
    if "--look" not in sys.argv:
        cv2.imwrite(out_color, cv2.cvtColor(color, cv2.COLOR_RGBA2BGRA), [cv2.IMWRITE_WEBP_QUALITY, 88])
        normal = cv2.resize(normal, (wide * bumps, high * bumps), interpolation=cv2.INTER_AREA)
        cv2.imwrite(out_normal, normal[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 87, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])


if __name__ == "__main__":
    what = [a for a in sys.argv[1:] if not a.startswith("--")] or ["ground", "town"]
    if "ground" in what:
        stack(GROUND, Path("tools/cache/look/ground"), "art/ground_paint.webp", "art/ground_relief.jpg", "height", 1024)
    if "town" in what:
        stack(TOWN, Path("tools/cache/look/town"), "art/town_paint.webp", "art/town_relief.jpg", "rough", 1024)
