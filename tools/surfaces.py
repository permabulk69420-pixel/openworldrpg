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
    ("leather", "brown_leather", (0.066, 0.034, 0.017), 0.85, 0.8),
    ("coal", None, None, 1.0, 1.0),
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


def wrapped(rng, cells, size=SIZE):
    """Cells that repeat over the tile: which cell each texel is in, how far to its middle and to its edge."""
    from scipy.spatial import cKDTree

    pts = rng.random((cells, 2)) * size
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    # bend the straight borders so that nothing looks cut with a ruler
    wx = x + 9 * cloud(rng, 24, size) + 3 * cloud(rng, 96, size)
    wy = y + 9 * cloud(rng, 24, size) + 3 * cloud(rng, 96, size)
    d, i = cKDTree(pts, boxsize=size).query(np.dstack([wx % size, wy % size]), 2)
    mid = pts[i[..., 0]]
    off = (np.dstack([wx % size, wy % size]) - mid + size / 2) % size - size / 2
    return i[..., 0], off.astype(np.float32), (d[..., 1] - d[..., 0]).astype(np.float32)


def cloud(rng, n, size=SIZE):
    """Smooth noise from -1 to 1, n bumps a side, repeating."""
    g = rng.random((n, n)).astype(np.float32) * 2 - 1
    g = np.pad(g, 2, mode="wrap")
    big = cv2.resize(g, None, fx=size / n, fy=size / n, interpolation=cv2.INTER_CUBIC)
    a = 2 * size // n
    return big[a : a + size, a : a + size]


def bumps_of(h, depth):
    """A normal map (green up) from heights in texels."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * depth
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * depth
    n = np.dstack([-dx, dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return (n * 127 + 128).clip(0, 255).astype(np.uint8)


def byte(linear):
    return (np.clip(linear, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)


def leather(mean, keep):
    """Old oiled harness leather: the grain of a Poly Haven hide (four times over), with creases, cracks that have
    lost their dressing, and patches rubbed pale or black with grease."""
    rng = np.random.default_rng(14)
    half = SIZE // 2
    small = lambda a: np.tile(cv2.resize(a, (half, half), interpolation=cv2.INTER_AREA), (2, 2, 1)[: a.ndim])
    c = (small(graded("brown_leather", mean, keep)).astype(np.float32) / 255) ** 2.2
    n = small(picture("brown_leather", "normal")).astype(np.float32) / 127.5 - 1
    rough = small(one(picture("brown_leather", "rough"))).astype(np.float32) / 255
    crease = np.zeros((SIZE, SIZE), np.float32)
    for count, length, wide, deep in ((34, 760, 11, 0.9), (160, 230, 4, 0.7), (650, 55, 2, 0.55)):
        layer = np.zeros((SIZE * 3, SIZE * 3), np.float32)
        for _ in range(count):
            p = rng.random(2) * SIZE + SIZE
            turn = rng.normal(0.2, 0.28) + (np.pi / 2 if rng.random() < 0.08 else 0)
            line = [p]
            for _ in range(9):
                turn += rng.normal(0, 0.14)
                line.append(line[-1] + np.array((np.cos(turn), np.sin(turn))) * length / 9)
            cv2.polylines(layer, [np.int32(line)], False, float(rng.uniform(0.3, 1.0)) * deep, wide, cv2.LINE_AA)
        folded = sum(layer[j * SIZE : (j + 1) * SIZE, i * SIZE : (i + 1) * SIZE] for j in range(3) for i in range(3))
        crease = np.maximum(crease, cv2.GaussianBlur(np.tile(folded, (3, 3)), (0, 0), wide * 0.6)[SIZE : 2 * SIZE, SIZE : 2 * SIZE])
    crease = np.clip(crease * 1.2 * np.clip(0.8 + cloud(rng, 7), 0.15, 1), 0, 1)
    worn = np.clip(cloud(rng, 5) + 0.6 * cloud(rng, 17) + 0.35 * cloud(rng, 61) - 0.25, 0, 1)
    grease = np.clip(cloud(rng, 4) + 0.5 * cloud(rng, 23) - 0.2, 0, 1)
    c *= (1 + 0.95 * worn)[..., None] * (1 - 0.5 * grease)[..., None] * (1 + 0.22 * cloud(rng, 9))[..., None]
    # a crease is dark in the bottom and pale on the lip where it has cracked
    lip = np.clip(np.roll(crease, 5, 0) - crease, 0, 1)
    c *= (1 - 0.42 * crease)[..., None]
    c += (lip * (0.2 + worn) * 0.05)[..., None] * np.float32((1.0, 0.68, 0.45))
    bend = bumps_of(-crease * 5 + 1.2 * cloud(rng, 40) + 2.5 * cloud(rng, 11), 0.55).astype(np.float32) / 127.5 - 1
    n = np.dstack([n[..., 0] * 1.2 + bend[..., 0], n[..., 1] * 1.2 + bend[..., 1], n[..., 2] * bend[..., 2]])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    rough = np.clip(rough * 0.35 + 0.42 + 0.25 * worn - 0.16 * grease + 0.2 * crease, 0.3, 0.95)
    return byte(c), (rough * 255).astype(np.uint8), (n * 127.5 + 128).clip(0, 255).astype(np.uint8)


def coal():
    """Charcoal and cinders, painted here: broken lumps in three sizes lying on each other, split along the grain,
    with grey-brown ash and dust in between."""
    rng = np.random.default_rng(15)
    h = 6 * cloud(rng, 64) + 3 * cloud(rng, 256)
    dust = np.float32((0.040, 0.033, 0.026))
    col = dust * (1 + 0.5 * cloud(rng, 200) + 0.35 * cloud(rng, 700))[..., None]
    rough = np.full((SIZE, SIZE), 0.97, np.float32)
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    for cells, keep, tall, base, gap in ((9000, 0.55, 9, 1, 3.0), (1300, 0.62, 30, 4, 6.0), (330, 0.5, 62, 12, 10.0)):
        idx, off, edge = wrapped(rng, cells)
        there = rng.random(cells) < keep
        tilt = rng.normal(0, 0.30, (cells, 2)).astype(np.float32)
        lift = rng.uniform(0.4, 1.0, cells).astype(np.float32)
        turn = rng.uniform(0, np.pi, cells).astype(np.float32)
        kind = rng.random(cells)
        shade = rng.random(cells).astype(np.float32)
        rim = np.clip((edge - gap) / (gap * 2.2), 0, 1) ** 0.6
        along = off[..., 0] * np.cos(turn)[idx] + off[..., 1] * np.sin(turn)[idx]
        across = -off[..., 0] * np.sin(turn)[idx] + off[..., 1] * np.cos(turn)[idx]
        grain = np.sin(across * 0.42 + 2.5 * cloud(rng, 40) + shade[idx] * 9) + 0.6 * np.sin(across * 1.13 + along * 0.02)
        check = (np.abs(((along + 6 * cloud(rng, 80) + shade[idx] * 50) % 46) - 23) < 1.6).astype(np.float32)
        cinder = (kind > 0.82)[idx]
        pit = np.clip(cloud(rng, 150) * 2.2 - 0.5, 0, 1)
        face = lift[idx] * tall * (0.35 + 0.65 * rim) + (off * tilt[idx]).sum(2)
        face = face + np.where(cinder, -5 * pit + 3 * cloud(rng, 90), 1.3 * grain - 2.5 * check)
        top = base + face
        on = there[idx] & (rim > 0.02) & (top > h)
        black = np.float32((0.0065, 0.0062, 0.0062))
        greyed = np.float32((0.030, 0.026, 0.022))
        ashy = np.clip(cloud(rng, 14) + 0.6 * cloud(rng, 90) + shade[idx] * 1.3 - 0.85, 0, 1)[..., None]
        lump = black * (1 - ashy) + greyed * ashy
        lump = np.where(cinder[..., None], np.float32((0.022, 0.016, 0.012)) * (1.4 - pit)[..., None] + ashy * 0.012, lump)
        lump = lump * (0.75 + 0.5 * shade[idx])[..., None] * (1 + 0.16 * grain - 0.45 * check + 0.25 * cloud(rng, 512))[..., None]
        lump = lump + (np.clip(1 - rim * 1.7, 0, 1) * 0.022)[..., None] * np.float32((1.0, 0.92, 0.82))  # dusty broken edges
        col = np.where(on[..., None], lump, col)
        shiny = np.where(cinder, 0.62, 0.86 - 0.2 * (shade[idx] > 0.8)) + 0.12 * ashy[..., 0]
        rough = np.where(on, shiny, rough)
        h = np.where(on, top, h)
    low = cv2.GaussianBlur(np.tile(h, (3, 3)), (0, 0), 14)[SIZE : 2 * SIZE, SIZE : 2 * SIZE]
    col *= np.clip(1 + (h - low) / 28, 0.4, 1.25)[..., None]
    n = bumps_of(cv2.GaussianBlur(np.tile(h, (3, 3)), (0, 0), 0.8)[SIZE : 2 * SIZE, SIZE : 2 * SIZE], 0.5)
    return byte(col), (np.clip(rough, 0, 1) * 255).astype(np.uint8), n


MADE = {"leather": leather, "coal": lambda mean, keep: coal()}


def stack(rows, folder, out_color, out_normal, alpha, bumps):
    """Colour goes out at full size. The bumps are stored `bumps` pixels a side, which is as much as shows."""
    folder.mkdir(parents=True, exist_ok=True)
    wide = 4
    high = -(-len(rows) // wide)
    color = np.zeros((high * SIZE, wide * SIZE, 4), np.uint8)
    normal = np.full((high * SIZE, wide * SIZE, 3), (128, 128, 255), np.uint8)
    thumbs = []
    for i, (name, asset, mean, keep, _) in enumerate(rows):
        if name in MADE:
            c, a, n = MADE[name](mean, keep)
        elif asset:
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
        color, normal = cv2.cvtColor(color, cv2.COLOR_RGBA2BGRA), cv2.resize(normal, (wide * bumps, high * bumps), interpolation=cv2.INTER_AREA)[..., ::-1]
        if out_color == "art/town_paint.webp" and Path(out_color).exists():
            # What tools/inside.py put under them stays.
            color = np.vstack([color, cv2.imread(out_color, cv2.IMREAD_UNCHANGED)[high * SIZE :]])
            normal = np.vstack([normal, cv2.imread(out_normal)[high * bumps :]])
        cv2.imwrite(out_color, color, [cv2.IMWRITE_WEBP_QUALITY, 90])
        cv2.imwrite(out_normal, normal, [cv2.IMWRITE_JPEG_QUALITY, 87, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])


if __name__ == "__main__":
    what = [a for a in sys.argv[1:] if not a.startswith("--")] or ["ground", "town"]
    if "ground" in what:
        stack(GROUND, Path("tools/cache/look/ground"), "art/ground_paint.webp", "art/ground_relief.jpg", "height", 1024)
    if "town" in what:
        stack(TOWN, Path("tools/cache/look/town"), "art/town_paint.webp", "art/town_relief.jpg", "rough", 1024)
