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
slices/horizontal=4
slices/vertical={high}
"""


def settings():
    for f in [*Path("art").glob("*.png"), *Path("art").glob("*.jpg"), *Path("art").glob("*.webp"), *Path("world/far").glob("*.png")]:
        i = f.with_name(f.name + ".import")
        if f.stem == "painted":
            continue
        if f.stem.startswith(("ground_", "town_")):
            want = STACK.format(path=f, high=3 if f.stem.startswith("ground_") else 4)
        else:
            raw = f.parent.name == "far" or f.stem == "ripple"
            want = FLAT.format(path=f, mode=0 if raw else 2, mips="false" if f.stem == "sky" else "true", border="false" if f.stem.startswith("far_") else "true")
        head = "\n".join(want.split("[params]")[1].split("\n")[1:-1])
        if not i.exists() or any(line and line not in i.read_text() for line in head.split("\n")):
            i.write_text(want)
            print("import", f)


if __name__ == "__main__":
    ripple()
    puff()
    settings()
