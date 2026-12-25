"""Most of a leaf card is nothing: the pixels round the leaf cost as much to draw as the leaf. This draws the corners of every
card in to where its picture is, without adding any, and works on the finished models: python3 tools/trim.py [kit ...]
Run it after tools/trees.py, tools/green.py or whatever else makes plants, and then `pack.gd -- kits`. With `far` it finds the
outlines of the far trees instead."""

import itertools
import json
import struct
import sys
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

LEAFY = ("needles", "leaves", "plants")
KINDS = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
SPREAD = 5  # pixels kept round the leaf, for further off the picture blurs


@lru_cache
def alpha(name):
    a = cv2.imread(f"art/{name}_albedo.png", cv2.IMREAD_UNCHANGED)[..., 3]
    return cv2.dilate((a > 70).astype(np.uint8), np.ones((2 * SPREAD + 1,) * 2, np.uint8))


@lru_cache(None)
def outline(name, u0, u1, v0, v1, rows):
    """How a card of so many rows of corners lies closest round what is in its part of the picture: the rows, and how far
    left and right each reaches, all from 0 to 1. None if it is full."""
    a = alpha(name)
    h, w = a.shape
    a = a[int(round(v0 * h)) : int(round(v1 * h)), int(round(u0 * w)) : int(round(u1 * w))]
    if not a.size or not a.any():
        return None
    n, m = a.shape
    at = np.nonzero(a.any(1))[0]
    left = a[at].argmax(1) / m
    right = 1 - a[at][:, ::-1].argmax(1) / m
    y = (at + 0.5) / n
    top, foot = at[0] / n, (at[-1] + 1) / n
    # A handful of points is enough to say where the edge runs.
    bins = np.linspace(top, foot, 41)
    k = np.digitize(y, bins[1:-1])
    pts = [(e, left[k == i].min(), right[k == i].max()) for i in range(40) if (k == i).any() for e in (bins[i], bins[i + 1])]
    y, left, right = np.array(pts).T
    best = None
    mids = [np.linspace(top, foot, rows)] if rows != 3 else [np.array([top, top + (foot - top) * k, foot]) for k in np.linspace(0.3, 0.7, 9)]
    for v in mids:
        j = np.clip(np.searchsorted(v, y, "right") - 1, 0, rows - 2)
        t = (y - v[j]) / (v[j + 1] - v[j])
        A = np.zeros((len(y), rows))
        A[np.arange(len(y)), j] = 1 - t
        A[np.arange(len(y)), j + 1] += t
        gap = np.diff(v)
        cost = np.r_[gap, 0] + np.r_[0, gap]
        l = linprog(-cost, A_ub=A, b_ub=left, bounds=(0, 1)).x
        r = linprog(cost, A_ub=-A, b_ub=-right, bounds=(0, 1)).x
        if l is None or r is None:
            continue
        r = np.maximum(r, l + 0.01)
        area = (cost * (r - l)).sum() / 2
        if best is None or area < best[0]:
            best = area, v, l, r
    return best


def trim(name, pos, normal, uv, color, index):
    """Give back the corners drawn in, and how much of the cards' own area is left."""
    out = [x.astype(np.float64).copy() for x in (pos, normal, uv, color)]
    e = np.r_[index[:, [0, 1]], index[:, [1, 2]]]
    count, group = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(pos),) * 2))
    order = np.argsort(group, kind="stable")
    edges = np.r_[0, np.cumsum(np.bincount(group, minlength=count))]
    size = lambda p: np.linalg.norm(np.cross(p[index[:, 1]] - p[index[:, 0]], p[index[:, 2]] - p[index[:, 0]]), axis=1).sum()
    before = size(pos)
    for c in range(count):
        i = order[edges[c] : edges[c + 1]]
        q = np.round(uv[i].astype(np.float64) * 4096) / 4096
        us, vs = np.unique(q[:, 0]), np.unique(q[:, 1])
        if len(us) < 2 or len(vs) < 2 or len(us) > 3 or len(us) * len(vs) != len(i):
            continue
        grid = np.full((len(vs), len(us)), -1)
        grid[np.searchsorted(vs, q[:, 1]), np.searchsorted(us, q[:, 0])] = i
        if (grid < 0).any():
            continue
        got = outline(name, us[0], us[-1], vs[0], vs[-1], len(vs))
        if not got or got[0] > 0.97:
            continue
        _, v, l, r = got
        fu, fv = (us - us[0]) / (us[-1] - us[0]), (vs - vs[0]) / (vs[-1] - vs[0])
        old = [x[grid].astype(np.float64) for x in (pos, normal, uv, color)]
        for a in range(len(vs)):
            line = [l[a], r[a]] if len(us) == 2 else [l[a], np.clip(fu[1], l[a] + 0.003, r[a] - 0.003), r[a]]
            j = int(np.clip(np.searchsorted(fv, v[a], "right") - 1, 0, len(vs) - 2))
            t = (v[a] - fv[j]) / (fv[j + 1] - fv[j])
            for b, x in enumerate(line):
                k = int(np.clip(np.searchsorted(fu, x, "right") - 1, 0, len(us) - 2))
                s = (x - fu[k]) / (fu[k + 1] - fu[k])
                for new, o in zip(out, old):
                    new[grid[a, b]] = (o[j, k] * (1 - s) + o[j, k + 1] * s) * (1 - t) + (o[j + 1, k] * (1 - s) + o[j + 1, k + 1] * s) * t
    out[1] /= np.maximum(np.linalg.norm(out[1], axis=1, keepdims=True), 1e-9)
    return [x.astype(np.float32) for x in out], size(out[0]) / before


def model(path):
    raw = bytearray(Path(path).read_bytes())
    size = struct.unpack("<I", raw[12:16])[0]
    j = json.loads(raw[20 : 20 + size])
    base = 28 + size

    def view(i):
        """The numbers of an accessor as they lie in the file, so that writing to them changes it."""
        a, v = j["accessors"][i], j["bufferViews"][j["accessors"][i]["bufferView"]]
        kind, wide = np.dtype(KINDS[a["componentType"]]), WIDE[a["type"]]
        start = base + v.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.ndarray((a["count"], wide), kind, raw, start, (v.get("byteStride", kind.itemsize * wide), kind.itemsize)), a

    said = []
    for node in j["nodes"]:
        for p in j["meshes"][node["mesh"]]["primitives"] if "mesh" in node else ():
            name = j["materials"][p["material"]]["name"].split(".")[0] if "material" in p else ""
            if name not in LEAFY:
                continue
            a = p["attributes"]
            got = [view(a[k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0", next(k for k in a if k.startswith("COLOR")))]
            top = [np.iinfo(x.dtype).max if x.dtype.kind == "u" else 1 for x, _ in got]
            new, left = trim(name, *(np.array(x, np.float32) / t for (x, _), t in zip(got, top)), np.array(view(p["indices"])[0], np.int64).reshape(-1, 3))
            for (x, info), t, n in zip(got, top, new):
                x[:] = np.round(n * t) if t > 1 else n
            said.append(f"{node['name'].rpartition('_')[2]} {left:.0%}")
    if said:
        Path(path).write_bytes(raw)
        print("%-10s left of its cards: %s" % (Path(path).stem, ", ".join(said)))


LEVELS = 5


def far(sheet, picture):
    """How high the corners of each kind of far tree lie, and how far they reach to either side, in heights of the picture."""
    info = json.loads(Path(sheet).read_text())
    a = cv2.imread(picture, cv2.IMREAD_UNCHANGED)[..., 3] > 60
    n = len(info["rows"])
    h, w = a.shape[0] // 4, a.shape[1] // 8
    for r, row in enumerate(info["rows"]):
        # All eight views together, for the one card serves them all.
        seen = a[r * h : (r + 1) * h].reshape(h, 8, w).any(1)
        seen = seen | seen[:, ::-1]
        seen = cv2.dilate(seen.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
        at = np.nonzero(seen.any(1))[0]
        half = np.array([0.5 - seen[y].argmax() / w for y in at])
        y = 1 - (at + 0.5) / h
        top = min(1.0, y.max() + 1 / h)
        best = None
        for mids in itertools.combinations(np.linspace(0, top, 25)[1:-1], LEVELS - 2):
            v = np.r_[0, mids, top]
            j = np.clip(np.searchsorted(v, y, "right") - 1, 0, LEVELS - 2)
            t = (y - v[j]) / np.diff(v)[j]
            wide = np.full(LEVELS, 0.0)
            # Start from what each corner must hold by itself, then pull each in as far as its neighbours let it.
            for i in range(LEVELS):
                k = (j == i) | (j == i - 1)
                wide[i] = half[k].max() if k.any() else 0
            for _ in range(6):
                for i in range(LEVELS):
                    need = 0.0
                    for k, own, other in ((j == i, 1 - t, min(i + 1, LEVELS - 1)), (j == i - 1, t, i - 1)):
                        k = k & (own > 0.04)
                        if k.any():
                            need = max(need, ((half[k] - (1 - own[k]) * wide[other]) / own[k]).max())
                    wide[i] = min(wide[i], max(need, 0.01))
            area = (np.diff(v) * (wide[1:] + wide[:-1])).sum() / 2
            if best is None or area < best[0]:
                best = area, v, wide
        area, v, wide = best
        row["outline"] = [[round(float(y), 4), round(float(x) / 2, 4)] for y, x in zip(v, wide)]
        print("%-8s %.0f%% of its card" % (row["kit"], 100 * area * 2), row["outline"])
    Path(sheet).write_text(json.dumps(info, indent=1))


if __name__ == "__main__":
    if sys.argv[1:] == ["far"]:
        far("source/trees_far.json", "art/far_albedo.png")
        far("source/trees_far_broad.json", "art/far_broad_albedo.png")
        sys.exit()
    for path in [f"kits/{k}.glb" for k in sys.argv[1:]] or sorted(Path("kits").glob("*.glb")):
        model(path)
