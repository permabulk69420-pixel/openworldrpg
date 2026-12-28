"""What the ground of a chunk is made of: how much of each of its layers there is, as pictures for ground.gdshaderinc.
The outermost points of a picture lie on the border itself, so that two chunks that meet there say the same, and there is no edge. `meet` does as much for the light on them.
After a change here alone the chunks need not all be made again. From the root of the repo:

    python3 tools/grounds.py && godot --headless --xr-mode off --script tools/pack.gd -- chunks
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, "tools")
import hill  # noqa: E402
import land as L  # noqa: E402
import south  # noqa: E402
import town  # noqa: E402

C = L.CHUNK
ROCK = L.LAYERS.index("rock")


def sampled(weights, first, n):
    """The layers of the whole land, two to the metre, at n places from one border of a chunk to the other."""
    def places(start, end):
        at = np.clip(start + np.linspace(0, C * 2, n) - 0.5, 0, end - 1)
        low = np.minimum(at.astype(int), end - 2)
        return low, (at - low).astype(np.float32)
    (i, u), (j, v) = places(first[0], weights.shape[0]), places(first[1], weights.shape[1])
    rows = lambda k: weights[k][:, j] * (1 - v)[None, :, None] + weights[k][:, j + 1] * v[None, :, None]
    return rows(i) * (1 - u)[:, None, None] + rows(i + 1) * u[:, None, None]


def layers(cx, cz, weights):
    """{name: picture} and which layers they hold, the commonest first."""
    x0, z0 = cx * C, cz * C
    n = 128
    spread = np.meshgrid(x0 + np.arange(0, C + 1, 2.0), z0 + np.arange(0, C + 1, 2.0))
    if (np.minimum.reduce([town.at("street", *spread), south.at("road", *spread), hill.at("street", *spread), hill.at("square", *spread)]) < 1).any():
        # Wheel ruts are narrow.
        n = 256
        at = np.linspace(0, C, n)
        w = L.layers(*np.meshgrid(x0 + at, z0 + at)).astype(np.float32)
    else:
        w = sampled(weights, ((cz - L.CZ[0]) * C * 2, (cx - L.CX[0]) * C * 2), n)
    w = np.delete(w, ROCK, -1)
    w = w / np.maximum(w.sum(-1, keepdims=True), 0.05)
    names = [k for k in range(len(L.LAYERS)) if k != ROCK]
    # The commonest is what is left over, and up to eight more are painted on it.
    order = sorted(range(len(names)), key=lambda k: -(w[..., k] ** 2).sum())
    seen = [k for k in order[1:] if w[..., k].max() > 0.06]
    if len(seen) > 8:
        # Those that are never the most of what is there go first.
        seen = sorted(seen, key=lambda k: -(w[..., k] > 0.35).sum())[:8]
    order = order[:1] + seen
    w = w[..., order]
    w /= np.maximum(w.sum(-1, keepdims=True), 0.05)
    paint = (w[..., 1:] * 255 + 0.5).clip(0, 255).astype(np.uint8)
    paint = np.dstack([paint, np.zeros((n, n, 8), np.uint8)])
    out = {"layers": paint[..., :4].copy()}
    if len(order) > 5:
        out["layers2"] = paint[..., 4:8].copy()
    return out, [names[k] for k in order]


def meet(folder="tools/cache/pack"):
    """The light on the ground: where two chunks meet, both get what lies between the last of the one and the first of the
    other. Changes the files where they are."""
    maps = {}
    for said in Path(folder).glob("near_*.json"):
        d = json.loads(said.read_text())
        raw = np.memmap(said.with_suffix(".bin"), np.uint8, "r+")
        maps[d["x"], d["z"]] = {k: raw[a[0] : a[0] + a[1]].reshape(a[2:]) for k, a in d["arrays"].items() if k in ("light", "light2")}
    half = lambda a, b: ((a.astype(np.uint16) + b + 1) // 2).astype(np.uint8)
    for across in (True, False):
        for (x, z), here in maps.items():
            there = maps.get((x + 1, z) if across else (x, z + 1))
            for k in here if there else ():
                if here[k].shape != there[k].shape:
                    continue
                a, b = (here[k][:, -1], there[k][:, 0]) if across else (here[k][-1], there[k][0])
                a[:] = b[:] = half(a, b)


if __name__ == "__main__":
    weights = np.load("tools/cache/weights.npy").astype(np.float32) / 255
    for said in sorted(Path("tools/cache/pack").glob("near_*.json")):
        d = json.loads(said.read_text())
        raw = said.with_suffix(".bin").read_bytes()
        new, d["kinds"] = layers(d["x"], d["z"], weights)
        arrays, out, at = {}, [], 0
        for key, (start, size, *shape) in d["arrays"].items():
            if key not in ("layers", "layers2"):
                arrays[key] = (raw[start : start + size], shape)
        for key, a in new.items():
            arrays[key] = (a.tobytes(), list(a.shape))
        d["arrays"] = {}
        for key, (b, shape) in arrays.items():
            d["arrays"][key] = [at, len(b), *shape]
            out.append(b)
            at += len(b)
        said.with_suffix(".bin").write_bytes(b"".join(out))
        said.write_text(json.dumps(d))
    meet()
