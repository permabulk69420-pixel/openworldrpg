"""Stacks the ground layers for the shader, makes the ripple map, and sets how textures are imported."""

from pathlib import Path

import numpy as np
from PIL import Image

LAYERS = ("needles", "moss", "grass", "path", "pebbles", "rock")


def stack(kind, out):
    ims = [Image.open(f"art/ground/{i}_{n}_{kind}.png") for i, n in enumerate(LAYERS)]
    mode = "RGBA" if kind == "albedo" else "RGB"
    sheet = Image.new(mode, (1024, 1024 * len(ims)))
    for i, im in enumerate(ims):
        sheet.paste(im.convert(mode).resize((1024, 1024)), (0, 1024 * i))
    sheet.save(out)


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


FLAT = """[remap]

importer="texture"
type="CompressedTexture2D"

[deps]

source_file="res://{path}"

[params]

compress/mode={mode}
compress/high_quality=false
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
slices/horizontal=1
slices/vertical=6
"""


def settings():
    for f in [*Path("art").glob("*.png"), *Path("art").glob("*.jpg"), *Path("world/far").glob("*.png")]:
        i = f.with_name(f.name + ".import")
        if f.stem.startswith("ground_"):
            want = STACK.format(path=f)
        else:
            raw = f.parent.name == "far" or f.stem == "ripple"
            want = FLAT.format(path=f, mode=0 if raw else 2, mips="false" if f.stem == "sky" else "true", border="false" if f.stem.startswith("far_") else "true")
        head = "\n".join(want.split("[params]")[1].split("\n")[1:-1])
        if not i.exists() or any(line and line not in i.read_text() for line in head.split("\n")):
            i.write_text(want)
            print("import", f)


if __name__ == "__main__":
    stack("albedo", "art/ground_paint.png")
    stack("normal", "art/ground_relief.png")
    ripple()
    settings()
