"""Reads the models in kits/*.glb: {name: {"LOD0": [part, ...], "COL": ...}}."""

import json
import struct
from pathlib import Path

import numpy as np

KINDS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def read(path):
    raw = Path(path).read_bytes()
    size = struct.unpack("<I", raw[12:16])[0]
    j, blob = json.loads(raw[20 : 20 + size]), raw[28 + size :]

    def array(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        kind, wide = KINDS[a["componentType"]], WIDE[a["type"]]
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        item = np.dtype(kind).itemsize * wide
        step = v.get("byteStride", item)
        if step == item:
            out = np.frombuffer(blob, kind, a["count"] * wide, start)
        else:
            rows = np.frombuffer(blob, np.uint8, step * (a["count"] - 1) + item, start)
            out = np.lib.stride_tricks.as_strided(rows, (a["count"], item), (step, 1)).copy().view(kind)
        out = out.reshape(a["count"], wide)
        if a.get("normalized"):
            out = out / np.iinfo(kind).max
        return out

    kits = {}
    for node in j["nodes"]:
        if "mesh" not in node:
            continue
        name, _, level = node["name"].rpartition("_")
        parts = []
        for p in j["meshes"][node["mesh"]]["primitives"]:
            a = p["attributes"]
            pos = array(a["POSITION"]).astype(np.float32) + np.float32(node.get("translation", [0, 0, 0]))
            n = len(pos)
            col = next((a[k] for k in a if k.startswith("COLOR")), None)
            col = array(col).astype(np.float32) if col is not None else np.ones((n, 4), np.float32)
            parts.append(
                dict(
                    material=j["materials"][p["material"]]["name"].split(".")[0] if "material" in p else "none",
                    pos=pos,
                    normal=array(a["NORMAL"]).astype(np.float32) if "NORMAL" in a else np.tile(np.float32([0, 1, 0]), (n, 1)),
                    uv=array(a["TEXCOORD_0"]).astype(np.float32) if "TEXCOORD_0" in a else np.zeros((n, 2), np.float32),
                    color=np.c_[col, np.ones(n, np.float32)][:, :4],
                    index=array(p["indices"]).astype(np.int32).reshape(-1, 3),
                )
            )
        kits.setdefault(name, {})[level] = parts
    return kits


def everything():
    out = {}
    for f in sorted(Path("kits").glob("*.glb")):
        out.update(read(f))
    return out


if __name__ == "__main__":
    for name, levels in everything().items():
        lo = np.min([p["pos"].min(0) for p in levels["LOD0"]], 0)
        hi = np.max([p["pos"].max(0) for p in levels["LOD0"]], 0)
        print("%-10s %5.1f x %5.1f x %5.1f from y %5.2f  " % (name, *(hi - lo), lo[1]), {k: (sum(len(p["index"]) for p in v), [p["material"] for p in v]) for k, v in levels.items()})
