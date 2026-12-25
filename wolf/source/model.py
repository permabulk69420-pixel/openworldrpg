"""Mesh builders and a compact glTF 2.0 writer. Solid surfaces and cutout hair share a rig."""

import json
import struct
from collections import defaultdict

import numpy as np
from coat import uv
from rig import BONES, DURATIONS, pivot, pose
from scipy.spatial.transform import Rotation

FLIP = np.array([1.0, 1.0, -1.0])
NAMES = list(BONES)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1.0e-9)


class Mesh:
    def __init__(self):
        self.xyz, self.uv, self.norm, self.tri, self.influences = [], [], [], [], []

    def add(self, v, faces, coords, weights, normals=None):
        v, faces = np.asarray(v), np.asarray(faces)
        if normals is None:
            a, b, c = v[faces].transpose(1, 0, 2)
            normals = np.zeros_like(v, dtype=float)
            for col in range(3):
                np.add.at(normals, faces[:, col], np.cross(b - a, c - a))
            normals = unit(normals)
        self.tri.extend(faces + len(self.xyz))
        self.xyz.extend(v)
        self.norm.extend(normals)
        self.uv.extend(coords)
        for i, p in enumerate(v):
            if isinstance(weights, list):
                self.influences.append(weights[i])
            else:
                self.influences.append({weights: 1.0} if isinstance(weights, str) else weights(p))

    def grid(self, points, key, bones, flip=False, wrap=False):
        grid = np.asarray(points)
        rows, cols = grid.shape[:2]
        tri = []
        for i in range(rows - 1):
            for j in range(cols - 1):
                k = i * cols + j
                tri.extend([(k, k + cols, k + 1), (k + 1, k + cols, k + cols + 1)])
        tri = np.array(tri)[:, ::-1] if flip else np.array(tri)
        coords = [uv(key, i / (rows - 1), j / (cols - 1)) for i in range(rows) for j in range(cols)]
        self.add(grid.reshape(-1, 3), tri, coords, bones)
        if wrap:
            for i in range(rows):
                j = -(i + 1) * cols
                n = unit(self.norm[j] + self.norm[j + cols - 1])
                self.norm[j] = self.norm[j + cols - 1] = n

    def tube(self, points, radius, key, bones, n=6, axis=(1, 0, 0), closed=False):
        p = np.asarray(points, float)
        tangent = unit(np.gradient(p, axis=0))
        if closed:
            tangent[0] = tangent[-1] = unit(p[1] - p[-2])
        q = np.asarray(axis, dtype=float)
        theta = np.linspace(0, 2 * np.pi, n + 1)[:, None]
        radius = (
            np.broadcast_to(np.asarray(radius), (len(p), 2))
            if np.ndim(radius) != 1
            else np.repeat(np.asarray(radius)[:, None], 2, axis=1)
        )
        rows = []
        for center, v, (w, h) in zip(p, tangent, radius):
            if abs(q @ v) > 0.995:
                q = np.eye(3)[np.argmin(abs(v))]
            r = unit(np.cross(q, v))
            q = unit(np.cross(v, r))
            rows.append(center + q * w * np.cos(theta) + r * h * np.sin(theta))
        self.grid(rows, key, bones, wrap=True)

    def oval(self, pos, radii, key, bones, n=10, m=6):
        rows = []
        for a in np.linspace(-1.565, 1.565, m + 1):
            rows.append(
                [
                    pos + np.array([np.cos(b) * np.cos(a), np.sin(a), np.sin(b) * np.cos(a)]) * radii
                    for b in np.linspace(0, 2 * np.pi, n + 1)
                ]
            )
        self.grid(rows, key, bones, wrap=True)

    def ring(self, pos, r, key, bones, wire=0.006, n=14, axis=0):
        d = np.delete(np.eye(3), axis, axis=0)
        self.tube(
            [pos + r * (np.cos(t) * d[0] + np.sin(t) * d[1]) for t in np.linspace(0, 2 * np.pi, n + 1)],
            wire,
            key,
            bones,
            5,
            np.eye(3)[axis],
            True,
        )


meshes = defaultdict(Mesh)


def bake_shadow():
    """Cosine-weighted ambient occlusion in bind pose, with a short falloff."""
    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene

    scene = EmbreeScene()
    mesh = meshes["Pelt"]
    _keep_alive = TriangleMesh(scene, np.array(mesh.xyz, "f"), np.array(mesh.tri, np.int32))
    n = np.asarray(mesh.norm)
    xyz = (np.asarray(mesh.xyz) + n * 0.0014).astype("f")
    occlusion = np.zeros(len(n))
    weight = np.zeros(len(n))
    for i in range(128):
        y = (i + 0.5) / 64.0 - 1.0
        r = np.sqrt(1 - y * y)
        d = np.array([r * np.sin(i * 2.39996), y, r * np.cos(i * 2.39996)])
        cosine = n @ d
        ok = cosine > 0.0
        hit = scene.run(xyz[ok], np.tile(d, (ok.sum(), 1)).astype("f"), query="DISTANCE")
        occlusion[ok] += cosine[ok] * np.exp(-np.minimum(hit, 1) / 0.116)
        weight[ok] += cosine[ok]
    value = (1 - 0.86 * occlusion / np.maximum(0.01, weight)) ** 1.8
    mesh.colors = np.stack((value, value, value, np.ones(len(n))), axis=1)


def export(path):
    bake_shadow()
    data = bytearray()

    def acc(arr, dtype="f", kind=None):
        a = np.asarray(arr, dtype={"f": "<f4", "H": "<u2", "B": "u1"}[dtype])
        if kind is None:
            kind = {1: "SCALAR", 2: "VEC2", 3: "VEC3", 4: "VEC4", 16: "MAT4"}[a.size // len(a)]
        buf = a.tobytes()
        gl["bufferViews"].append({"buffer": 0, "byteOffset": len(data), "byteLength": len(buf)})
        data.extend(buf)
        data.extend(bytes((-len(data)) % 4))
        item = {
            "bufferView": len(gl["bufferViews"]) - 1,
            "componentType": {"f": 5126, "H": 5123, "B": 5121}[dtype],
            "count": len(a),
            "type": kind,
        }
        if kind in ("VEC3", "SCALAR"):
            item.update(min=np.atleast_1d(a.min(0)).tolist(), max=np.atleast_1d(a.max(0)).tolist())
        gl["accessors"].append(item)
        return len(gl["accessors"]) - 1

    gl = {
        "asset": {"version": "2.0", "generator": "Brodek / wolf"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "accessors": [],
        "bufferViews": [],
        "meshes": [],
        "animations": [],
        "nodes": [{"name": "Timber", "children": [1]}],
        "materials": [
            {
                "name": "Winter coat",
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": 0},
                    "metallicFactor": 0,
                    "roughnessFactor": 0.84,
                },
            }
        ],
        "textures": [{"source": 0}],
        "images": [{"uri": "timber.jpg"}],
    }
    gl["images"].append({"uri": "guard.png"})
    gl["textures"].append({"source": 1})
    gl["materials"].append(
        {
            "name": "Guard hairs",
            "alphaMode": "MASK",
            "alphaCutoff": 0.39,
            "doubleSided": True,
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 1},
                "metallicFactor": 0.0,
                "roughnessFactor": 0.94,
            },
        }
    )
    nodes = gl["nodes"]
    bind = []
    for name, (parent, pos) in BONES.items():
        delta = pos - pivot(parent) if parent else pos
        if parent:
            nodes[NAMES.index(parent) + 1].setdefault("children", []).append(len(nodes))
        nodes.append({"name": name, "translation": list(delta * FLIP)})
        mat = np.eye(4)
        mat[:3, 3] = -pos * FLIP
        bind.append(mat.T.flatten())
    gl["skins"] = [
        {
            "name": "TimberRig",
            "skeleton": 1,
            "joints": list(range(1, len(nodes))),
            "inverseBindMatrices": acc(bind),
        }
    ]
    for name, mesh in meshes.items():
        w, j = [], []
        for row in mesh.influences:
            pairs = sorted(((v, NAMES.index(k)) for k, v in row.items() if v > 1.0e-6), reverse=True)
            pairs = (pairs + [(0.0, 0)] * 4)[:4]
            w.append([p[0] for p in pairs])
            j.append([p[1] for p in pairs])
        weights = np.array(w)
        weights /= weights.sum(1, keepdims=True)
        attr = {
            "COLOR_0": acc(mesh.colors),
            "POSITION": acc(mesh.xyz * FLIP),
            "NORMAL": acc(mesh.norm * FLIP),
            "TEXCOORD_0": acc(mesh.uv),
            "JOINTS_0": acc(j, "B"),
            "WEIGHTS_0": acc(weights),
        }
        pr = {
            "attributes": attr,
            "material": int(name == "Guard"),
            "indices": acc(np.array(mesh.tri)[:, ::-1].flatten(), "H"),
        }
        nodes[0]["children"].append(len(nodes))
        nodes.append({"name": name, "mesh": len(gl["meshes"]), "skin": 0})
        gl["meshes"].append({"name": name, "primitives": [pr]})
        print(name, len(mesh.tri))
    print("Total triangles", sum(len(m.tri) for m in meshes.values()))
    for clip, duration in DURATIONS.items():
        keys = np.linspace(0, 1, max(24, round(duration * 24)) + 1)
        samples = [pose(clip, t) for t in keys]
        frames = acc(keys * duration)
        samplers, channels = [], []
        for i, name in enumerate(NAMES, 1):

            def channel(key, values, channels=channels, samplers=samplers, i=i, frames=frames):
                channels.append({"sampler": len(samplers), "target": {"node": i, "path": key}})
                samplers.append({"input": frames, "output": acc(values), "interpolation": "LINEAR"})

            if name in samples[0][0]:
                channel("rotation", Rotation.from_euler("xyz", [r[name] for r, _ in samples]).as_quat())
            if name in samples[0][1]:
                channel("translation", np.array(nodes[i]["translation"]) + [m[name] * FLIP for _, m in samples])
        gl["animations"].append({"name": clip, "samplers": samplers, "channels": channels})
    gl["buffers"] = [{"byteLength": len(data)}]
    desc = json.dumps(gl, separators=(",", ":")).encode()
    desc += b" " * ((-len(desc)) % 4)
    with open(path, "wb") as out:
        out.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(desc) + len(data), len(desc), b"JSON"))
        out.write(desc)
        out.write(struct.pack("<I4s", len(data), b"BIN\0"))
        out.write(data)
