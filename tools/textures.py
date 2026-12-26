"""Makes the ripple map and sets how textures are imported."""

from pathlib import Path

import numpy as np
from PIL import Image

def ripple():
    """Small waves that tile, as a normal map."""
    n = 256
    rng = np.random.default_rng(4)
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n))
    h = np.fft.ifft2(np.fft.fft2(rng.normal(size=(n, n))) * np.exp(-(((f - 9) / 7) ** 2)) / (f + 2)).real
    gx, gy = np.roll(h, -1, 1) - np.roll(h, 1, 1), np.roll(h, -1, 0) - np.roll(h, 1, 0)
    k = 0.42 / np.std(gx)
    rgb = np.dstack([gx * k, gy * k, np.zeros_like(h)]).clip(-1, 1) * 0.5 + 0.5
    rgb[..., 2] = 1
    Image.fromarray((rgb * 255).astype(np.uint8)).save("art/ripple.png")


def puff():
    """One billow of smoke."""
    n = 128
    rng = np.random.default_rng(9)
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n))
    h = np.fft.ifft2(np.fft.fft2(rng.normal(size=(n, n))) / (f + 1.6) ** 1.7).real
    h = (h - h.min()) / np.ptp(h)
    a = (np.arange(n) + 0.5) / n * 2 - 1
    r = np.hypot(*np.meshgrid(a, a)) + (h - 0.5) * 0.75
    k = np.clip((1 - r / 0.9) / 0.75, 0, 1)
    edge = np.clip((1 - np.hypot(*np.meshgrid(a, a))) * 6, 0, 1)
    Image.fromarray((k * k * (3 - 2 * k) * (0.6 + 0.4 * h) * edge * 255).astype(np.uint8)).save("art/puff.png")


def shadow():
    """A standing person's shadow, feet at the left, softer towards the head."""
    w, h = 256, 96
    y, x = np.mgrid[0:h, 0:w] / np.array([h, w]).reshape(2, 1, 1)
    x, y = x + 0.5 / w, (y + 0.5 / h - 0.5) * 2
    out = np.zeros((h, w))
    wide = np.interp(x, [0.06, 0.10, 0.42, 0.52, 0.62, 0.74, 0.78, 0.815, 0.86, 0.90, 0.93], [0.0, 0.30, 0.36, 0.42, 0.46, 0.50, 0.30, 0.15, 0.20, 0.17, 0.0])
    solid = (np.abs(y) < wide).astype(float)
    solid[(np.abs(y) < 0.07) & (x < 0.40)] = 0.35
    from scipy import ndimage

    for i, s in enumerate((2.0, 4.0, 7.0, 10.0)):
        k = np.clip(1 - np.abs(x * 3 - i), 0, 1)
        out += k * ndimage.gaussian_filter(solid, (s, s * 1.2), mode="constant")
    # And the dark right under the feet.
    out = np.maximum(out, 0.9 * np.exp(-(((x - 0.075) / 0.05) ** 2) - (y / 0.5) ** 2))
    out *= np.clip(x / 0.02, 0, 1) * np.clip((1 - x) / 0.04, 0, 1) * np.clip((1 - np.abs(y)) / 0.12, 0, 1)
    Image.fromarray((out.clip(0, 1) * 255).astype(np.uint8)).save("art/shadow.png")


FLAT = """[remap]

importer="texture"
type="CompressedTexture2D"

[deps]

source_file="res://{path}"

[params]

compress/mode={mode}
compress/high_quality={fine}
compress/normal_map=2
mipmaps/generate={mips}
process/fix_alpha_border={border}
detect_3d/compress_to=0
"""
STACK = """[remap]

importer="2d_array_texture"
type="CompressedTexture2DArray"

[deps]

source_file="res://{path}"

[params]

compress/mode=2
compress/high_quality=false
mipmaps/generate=true
slices/horizontal=4
slices/vertical={high}
"""

CUBE = """[remap]

importer="cubemap_texture"
type="CompressedCubemap"

[deps]

source_file="res://{path}"

[params]

compress/mode=2
compress/high_quality=false
mipmaps/generate=true
slices/arrangement=3
"""

HIGH = {"ground_": 3, "town_": 6, "fine_": 4, "wares_": 4}  # stacks, four tiles wide and so many high


def settings():
    for f in [*Path("art").glob("*.png"), *Path("art").glob("*.jpg"), *Path("art").glob("*.webp"), *Path("people").glob("*.jpg"), *Path("people").glob("*.png"), *Path("animals").glob("*.*g"), *Path("world/far").glob("*.png"), *Path("world/sky").glob("*.*[gp]"), *Path("things").glob("*.jpg"), *Path("things").glob("*.webp"), *Path("brew").glob("*.jpg"), *Path("book").glob("*.jpg"), *Path("book").glob("*.webp"), *Path("world/rooms").glob("*.webp"), *Path("pit").glob("*.webp")]:
        i = f.with_name(f.name + ".import")
        if f.stem == "painted":
            continue
        if f.parent.name in ("art", "things") and f.stem.startswith(tuple(HIGH)):
            want = STACK.format(path=f, high=HIGH[f.stem.split("_")[0] + "_"])
        elif f.parent.name == "rooms":  # what a room's metal shows: tools/around.gd
            want = CUBE.format(path=f)
        else:
            raw = f.parent.name == "far" or f.stem == "ripple"
            page = f.suffix == ".webp" and f.parent.name != "pit"  # the book's, full of thin ink, and the skies: seen at one size only
            want = FLAT.format(path=f, mode=0 if raw else 2, fine="true" if f.parent.name in ("book", "sky") else "false", mips="false" if page else "true", border="false" if page or f.parent.name == "far" or f.stem.startswith("far_") else "true")
        head = "\n".join(want.split("[params]")[1].split("\n")[1:-1])
        if not i.exists() or any(line and line not in i.read_text() for line in head.split("\n")):
            i.write_text(want)
            print("import", f)


if __name__ == "__main__":
    ripple()
    puff()
    shadow()
    settings()
