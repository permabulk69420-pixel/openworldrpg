"""Small parametric surfaces in millimetres. UV2 stores metal coverage and cavity light."""

import json
import struct
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1]
SIZE = 2048
# Outer tile rectangles, including a gutter for the mip chain.
TILES = {
    "face": (0, 0, 1024, 1024),
    "back": (0, 1024, 1024, 1024),
    "blade": (1024, 0, 176, 2048),
    "guard": (1200, 0, 848, 384),
    "hide": (1200, 384, 420, 560),
    "wheel": (1620, 384, 428, 560),
    "boss": (1200, 944, 848, 416),
    "rim": (1200, 1360, 848, 288),
    "bracket": (1200, 1648, 420, 400),
    "pin": (1620, 1648, 428, 400),
}
PAD = 10


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-10)


def tangent(a, wrap):
    steps = unit(np.diff(a, axis=0))
    first = unit(steps[-1] + steps[0]) if wrap else steps[0]
    return np.concatenate(([first], unit(steps[1:] + steps[:-1]), [first if wrap else steps[-1]]))


def distances(points):
    d = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    return d / d[-1]


class Mesh:
    def __init__(self, name):
        self.name = name
        self.parts = []
        self.triangles = []
        self.count = 0

    def patch(self, p, tile, u=None, v=None, metal=1.0, light=1.0, wrap=False, closed=False):
        p = np.asarray(p, dtype=float)
        rows, cols = p.shape[:2]
        dx = tangent(p.swapaxes(0, 1), wrap).swapaxes(0, 1)
        # At a lathed pole, take the tangent from the next ring and merge its fan normals.
        poles = [i for i in (0, -1) if np.all(p[i] == p[i, 0])]
        for i in poles:
            dx[i] = dx[1 if i == 0 else -2]
        dy = tangent(p, closed)
        normals = unit(np.cross(dx, dy))
        for i in poles:
            normals[i] = unit(normals[i, :-1].mean(axis=0))
        assert np.linalg.norm(normals, axis=2).min() > 0.999, tile
        if u is None:
            u = distances(p[rows // 2])
        if v is None:
            v = distances(p[:, 0])
        x, y, w, h = TILES[tile]
        uv = np.empty((rows, cols, 2))
        uv[..., 0] = x + PAD + np.asarray(u) * (w - 2 * PAD)
        uv[..., 1] = y + PAD + np.asarray(v).reshape(rows, -1) * (h - 2 * PAD)
        aux = np.empty_like(uv)
        aux[..., 0] = metal
        aux[..., 1] = np.asarray(light).reshape(-1, 1)
        a = np.arange(rows * cols).reshape(rows, cols)[:-1, :-1].flatten()
        faces = np.vstack((np.c_[a, a + 1, a + cols], np.c_[a + cols, a + 1, a + cols + 1]))
        if poles:
            tri = p.reshape(-1, 3)[faces]
            faces = faces[np.all(np.any(tri != np.roll(tri, 1, axis=1), axis=2), axis=1)]
        self.parts.append(np.concatenate((p * 0.001, normals, uv / SIZE, aux), axis=2).reshape(-1, 10))
        self.triangles.append(faces + self.count)
        self.count += rows * cols

    def lathe(
        self, profile, tile, n, at=(0, 0, 0), axes=(0, 1, 2), side=1, start=0.0, end=1.0, planar=False, **kwargs
    ):
        """A (radius, depth) profile starting on the -Z face. Pass cyclic axes for other directions."""
        a = 2 * np.pi * np.linspace(start, end, n + 1)
        r, z = np.array(profile).T[:, :, None]
        x, y = r * np.cos(a), r * np.sin(a)
        p = np.stack((side * x, y, side * z + 0 * x), axis=-1)[..., axes] + at
        if planar:
            kwargs.update(u=0.5 + x / 640, v=0.5 + y / 640)
        self.patch(p, tile, wrap=end - start == 1, closed=profile[0] == profile[-1], **kwargs)

    def save(self):
        data = bytearray()
        views, accessors = [], []

        def pack(a, kind, index=False):
            item = {
                "bufferView": len(views),
                "componentType": 5123 if index else 5126,
                "count": len(a),
                "type": kind,
            }
            if kind == "VEC3":
                item.update(min=a.min(0).tolist(), max=a.max(0).tolist())
            raw = np.asarray(a, dtype="<u2" if index else "<f4").tobytes()
            views.append({"buffer": 0, "byteOffset": len(data), "byteLength": len(raw)})
            accessors.append(item)
            data.extend(raw)
            data.extend(bytes(-len(raw) % 4))
            return len(views) - 1

        vertices = np.vstack(self.parts).astype("f")
        indices = np.vstack(self.triangles)
        assert self.count < 65536 and indices.max() < self.count
        attr = {
            "POSITION": pack(vertices[:, :3], "VEC3"),
            "NORMAL": pack(vertices[:, 3:6], "VEC3"),
            "TEXCOORD_0": pack(vertices[:, 6:8], "VEC2"),
            "TEXCOORD_1": pack(vertices[:, 8:], "VEC2"),
        }
        primitive = {"attributes": attr, "indices": pack(indices.flatten(), "SCALAR", True), "material": 0}
        gltf = {
            "asset": {"version": "2.0"},
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [{"name": self.name, "children": [1]}, {"name": "Body", "mesh": 0}],
            "meshes": [{"name": self.name, "primitives": [primitive]}],
            "images": [{"uri": "finish.jpg"}],
            "textures": [{"source": 0}],
            "materials": [
                {
                    "pbrMetallicRoughness": {
                        "baseColorTexture": {"index": 0},
                        "metallicFactor": 0,
                        "roughnessFactor": 0.55,
                    }
                }
            ],
            "accessors": accessors,
            "bufferViews": views,
            "buffers": [{"byteLength": len(data)}],
        }
        js = json.dumps(gltf, separators=(",", ":")).encode()
        js += b" " * (-len(js) % 4)
        glb = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(js) + len(data), len(js), b"JSON")
        glb += js + struct.pack("<I4s", len(data), b"BIN\0") + data
        (OUT / (self.name.lower() + ".glb")).write_bytes(glb)
        print(self.name, len(indices), "triangles")
