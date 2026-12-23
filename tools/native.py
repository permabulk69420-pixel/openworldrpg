"""Python's side of tools/native.cpp."""

import ctypes as C
from pathlib import Path

import numpy as np

lib = C.CDLL(str(Path(__file__).parent / "cache" / "native.so"))
_p = lambda a: a.ctypes.data_as(C.c_void_p)
_f = lambda a: np.ascontiguousarray(a, np.float32)


def rain(h, cell, drops, seed=3):
    h = _f(h).copy()
    lib.rain(_p(h), h.shape[0], C.c_float(cell), drops, seed)
    return h


class Light:
    """A scene of land and models that can say how much sun and sky reaches a point."""

    def __init__(self):
        lib.light_begin()

    def land(self, corners):
        c = _f(corners).reshape(-1, 9)
        lib.light_land(len(c), _p(c))

    def model(self, parts):
        """`parts` is a list of (corners, uv, alpha image or None)."""
        m = lib.light_model()
        for corners, uv, alpha in parts:
            c, t = _f(corners).reshape(-1, 9), _f(uv).reshape(-1, 6)
            a = np.zeros((0, 0), np.uint8) if alpha is None else np.ascontiguousarray(alpha, np.uint8)
            lib.light_part(m, len(c), _p(c), _p(t), a.shape[1], a.shape[0], _p(a))
        return m

    def place(self, model, rows):
        r = _f(rows).reshape(-1, 12)
        lib.light_place(model, len(r), _p(r))

    def ready(self):
        lib.light_ready()

    def sun(self, points, direction, samples=16, spread=0.006, lift=0.03):
        p, d = _f(points).reshape(-1, 3), _f(direction)
        out = np.zeros(len(p), np.float32)
        lib.sun(len(p), _p(p), _p(d), C.c_float(spread), C.c_float(lift), samples, _p(out))
        return out

    def sky(self, points, samples=64, lift=0.05, reach=60.0):
        p = _f(points).reshape(-1, 3)
        out = np.zeros(len(p), np.float32)
        lib.sky(len(p), _p(p), C.c_float(lift), C.c_float(reach), samples, _p(out))
        return out

    def facing(self, points, normals, samples=48, reach=45.0, near=1.4):
        p, n = _f(points).reshape(-1, 3), _f(normals).reshape(-1, 3)
        out = np.zeros(len(p), np.float32)
        lib.facing(len(p), _p(p), _p(n), C.c_float(reach), C.c_float(near), samples, _p(out))
        return out


def texels(uv, pos, normal, w, h):
    """For each texel of a light map: is it used, where on the surface it is, and which way that faces."""
    u, p, n = _f(uv).reshape(-1, 6), _f(pos).reshape(-1, 9), _f(normal).reshape(-1, 9)
    at, up, off = np.zeros((h, w, 3), np.float32), np.zeros((h, w, 3), np.float32), np.zeros((h, w), np.float32)
    lib.texels(len(u), _p(u), _p(p), _p(n), w, h, _p(at), _p(up), _p(off))
    return off < 1e8, at, up
