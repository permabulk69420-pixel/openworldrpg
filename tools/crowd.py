"""Those who stand round the circle in the cellar: tools/cache/pack/crowd.bin and .json, for tools/crowd.gd. From the repo root:

    python3 /home/claude/work/hh/bl.py - tools/crowd.py && godot --headless --xr-mode off --script tools/crowd.gd

Every one of them is one mesh in one pose, with the way to a second pose written beside it: the shader goes from one to the
other, so that a whole crowd costs no bones and a few draws.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402

import people_geo as G  # noqa: E402
import people_mh as MH  # noqa: E402
import people_pit as P  # noqa: E402

SKIN, HAIR, CLOTH, HOSE, BOOT, TOP = (0.40, 0.25, 0.175), (0.05, 0.037, 0.028), (0.16, 0.13, 0.10), (0.085, 0.075, 0.065), (0.06, 0.042, 0.03), (0.13, 0.115, 0.095)
COLOURS = {"head": SKIN, "hands": SKIN, "hair": HAIR, "tunic": CLOTH, "hose": HOSE, "boots": BOOT, "mouthcard": HAIR}
MOST = 1500  # triangles

MH.fetch()
raw, info = [], []
for i in range(len(P.CROWD)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    p, poses = P.watcher(MH.Base(), i)
    bones = p.body.bones
    V, F, W, C = [], [], [], []
    n = 0
    for x in p.parts:
        c = (0.05, 0.035, 0.028) if x.name.startswith("eye") else COLOURS.get(x.name, TOP)
        V.append(x.V)
        W.append(x.W)
        F += [[k + n for k in f] for f in x.F]
        C.append(np.tile([*c, 1.0 if x.name.startswith("tunic") else 0.0], (len(x.V), 1)))
        n += len(x.V)
    V, W, C = np.vstack(V), np.vstack(W).astype(float), np.vstack(C)
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    T = np.array(G.tris_of(F))
    R = p.body.head
    laid = []
    for D, _, pos in poses:
        q = np.zeros_like(V)
        for j, b in enumerate(bones):
            w = W[:, j]
            on = w > 0
            if on.any() and b in D:
                q[on] += w[on, None] * ((V[on] - R[b]) @ np.asarray(D[b]).T + pos[b])
        laid.append(q)
    a, b = laid
    N = G.vnormals(a, T)
    up = lambda q: np.stack([q[:, 0], q[:, 2], -q[:, 1]], 1).astype(np.float32)
    a, way, N = up(a), up(b - a), up(N)
    a[:, 1] -= a[:, 1].min()
    # Where nobody can see it, between the arms and the coat and under it, it is dark.
    dark = 0.45 + 0.55 * np.clip((a[:, 1] - 0.2) / 1.0, 0, 1)
    C[:, :3] *= dark[:, None]
    print("watcher", i, len(T), "triangles, tallest", a[:, 1].max().round(2), "furthest", np.linalg.norm(way, axis=1).max().round(2), flush=True)
    info.append([len(a), len(T)])
    raw += [a.tobytes(), N.tobytes(), way.tobytes(), C.astype(np.float32).tobytes(), T[:, ::-1].astype(np.int32).tobytes()]
out = Path("tools/cache/pack")
out.mkdir(parents=True, exist_ok=True)
(out / "crowd.bin").write_bytes(b"".join(raw))
(out / "crowd.json").write_text(json.dumps(info))
