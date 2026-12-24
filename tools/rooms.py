"""Lights the insides of houses. Takes a room's models and where its flames are, lays every surface flat, follows the light
of the windows, the candles and the hearth round the room, and writes it out for tools/rooms.gd.

python3 tools/rooms.py inn [--draft] [--tone] [--only=inn_tap]
--tone keeps the light of the last run and only changes how it is seen, --only lights one of the kits again.
"""

import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import kits as K
import merge as M
from native import Room, calm, flame, pane, texels

DRAFT = "--draft" in sys.argv
TONE = "--tone" in sys.argv
ONLY = [a[7:] for a in sys.argv if a.startswith("--only=")]  # light just this kit again
INSIDE = ("floor", "smoke", "wool", "pot", "pewter", "food", "wax", "flag")
M.LAYERS = tuple(M.LAYERS) + INSIDE
PACK = Path("tools/cache/pack")
ROOMS = {
    "inn": dict(
        kits=("inn_tap", "inn_up"), places="/home/claude/work/rpg/tavern/places.json", density=(18, 18) if DRAFT else (38, 36),
        day=(2.3, 2.75, 3.2), candle=(0.150, 0.074, 0.025), hearth=2.4, hearth_wide=0.24, gain=(4.6, 4.2), fill=(0.034, 0.028, 0.024), eye=(0.50, 0.94, 0.02),
        guests=(("innkeeper", None, "wipe,lean"), ("carter", "t1_back", "talk,drink"), ("widow", "t1_front", "listen,eat"), ("oldman", "fire_stool", "warm,doze")),
    ),
}
t0 = time.time()
say = lambda *a: print("%5.0f s" % (time.time() - t0), *a, flush=True)


def means():
    """The mean colour of each layer, as light sees it."""
    out = []
    for f, (across, down) in (("art/town_paint.webp", (4, 4)), ("art/inside_paint.webp", (4, 2))):
        if not Path(f).exists():
            out += [np.full(3, 0.3)] * across * down
            continue
        im = np.asarray(Image.open(f).convert("RGB").resize((across * 32, down * 32), Image.BOX)).astype(np.float32) / 255
        im = np.where(im <= 0.04045, im / 12.92, ((im + 0.055) / 1.055) ** 2.4)
        for y in range(down):
            for x in range(across):
                out.append(im[y * 32 : y * 32 + 32, x * 32 : x * 32 + 32].mean((0, 1)))
    return np.array(out)


def eyes(steady, warm, R):
    """Eyes get used to the dark: what is dim is lifted and what is bright held back, by the light of the place itself."""
    steady, warm = steady * R["gain"][0] + np.float32(R["fill"]), warm * R["gain"][1]
    power, level, least = R["eye"]
    all_ = steady @ np.float32([0.3, 0.55, 0.15]) + warm[:, 0] * (np.float32([13.0, 5.2, 1.5]) @ np.float32([0.3, 0.55, 0.15]))
    f = (level * (all_ + least) ** -power)[:, None]
    return steady * f, warm * f


def windows(pos, index, color, light):
    """The glowing panes as lamps: a rectangle each, shining into the room."""
    out = []
    seen = {}
    for t in np.flatnonzero(color[index][:, :, 3].min(1) > 0.5):
        p = pos[index[t]]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        l = np.linalg.norm(n)
        if l < 1e-6:
            continue
        n /= l
        key = (*np.round(n * 4).astype(int), round(float(n @ p[0]) * 20))
        seen.setdefault(key, []).append(p)
    for key, tris in seen.items():
        # Panes in one plane, gathered into windows by how near they are to each other.
        tris = np.array(tris)
        mid = tris.mean(1)
        left = set(range(len(tris)))
        while left:
            group, edge = [], [left.pop()]
            while edge:
                i = edge.pop()
                group.append(i)
                near = [j for j in left if np.linalg.norm(mid[j] - mid[i]) < 0.45]
                left -= set(near)
                edge += near
            q = tris[group].reshape(-1, 3)
            n = np.cross(tris[group[0]][1] - tris[group[0]][0], tris[group[0]][2] - tris[group[0]][0])
            n /= np.linalg.norm(n)
            v = np.array([0, 1.0, 0]) - n * n[1]
            v /= np.linalg.norm(v)
            u = np.cross(v, n)
            a, b = q @ u, q @ v
            c = u * (a.min() + a.max()) / 2 + v * (b.min() + b.max()) / 2 + n * (q[0] @ n)
            out.append(pane(c + n * 0.01, u * np.ptp(a) / 2, v * np.ptp(b) / 2, light))
    return out


def shine(scene, q, n, lamps, fire, k):
    """The steady light on each spot, how much of the hearth's, and which way the steady light mostly comes from: that is
    found by tipping the spot this way and that."""
    lum = lambda e: e @ np.float32([0.3, 0.55, 0.15])
    steady = scene.light(q, n, lamps, k, 3)
    lean = np.zeros_like(q)
    ref = np.where(np.abs(n[:, 1:2]) < 0.9, [[0.0, 1, 0]], [[1.0, 0, 0]])
    u = np.cross(ref, n)
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    v = np.cross(n, u)
    base = lum(steady) + 1e-4
    few = max(8, k // 4)
    tip = 0.75
    for d in (u, v):
        a, b = n * np.cos(tip) + d * np.sin(tip), n * np.cos(tip) - d * np.sin(tip)
        lean += d * ((lum(scene.light(q, a.astype(np.float32), lamps, few, 1, 5)) - lum(scene.light(q, b.astype(np.float32), lamps, few, 1, 5))) / (2 * np.sin(tip) * base))[:, None]
    lean += n * 0.75
    lean /= np.maximum(np.linalg.norm(lean, axis=1, keepdims=True), 1.0)
    return steady, scene.light(q, n, fire, k // 2, 3, 9)[:, :1], lean.astype(np.float32)


def for_the_game(places, R):
    """What the game needs to know of a room, out of what tools/tavern.py says of it."""
    seats = {s["name"]: (s["pos"], s["yaw_deg"]) for s in places["seats"]}
    seats[None] = (places["innkeeper"]["pos"], places["innkeeper"]["yaw_deg"])
    ring, faces = np.array(places["door"]["ring"], float), np.array(places["door"]["ring_facing"], float)
    stand = [ring[0], places["floor_y_at_door"], ring[2]] + faces * 0.75
    return dict(
        fire=places["fire"], flames=places["flames"], floor=places["floor_y"], stair=places.get("stair"), door=dict(ring=ring.tolist(), faces=faces.tolist(), stand=stand.tolist()),
        guests=[dict(who=who, at=seats[seat][0], faces=np.radians(seats[seat][1]), does=does) for who, seat, does in R["guests"]],
    )


def room(name):
    R = ROOMS[name]
    places = json.loads(Path(R["places"]).read_text())
    kits = K.everything()
    colors = means()
    pieces = []
    for kit, density in zip(R["kits"], R["density"]):
        if kit not in kits:
            say(kit, "is not there yet")
            continue
        parts, size = M.unwrap(kit, "LOD0", kits[kit]["LOD0"], density)
        pieces.append((kit, parts, size))
        say(kit, len(parts[4]), "triangles, map", size)
    lit = lambda pos, uv, color, index: colors[(uv[index[:, 0], 0] / 64).astype(int)] * (0.66 + 0.68 * color[index[:, 0], 2:3]) * (0.35 + 0.65 * color[index[:, 0], 0:1])
    every = np.concatenate([p[0][p[4]] for _, p, _ in pieces])
    scene = Room(every, np.concatenate([lit(p[0], p[2], p[3], p[4]) for _, p, _ in pieces]).clip(0, 0.85))
    lamps = [w for _, p, _ in pieces for w in windows(p[0], p[4], p[3], R["day"])]
    say(len(lamps), "windows,", len(places["flames"]), "flames")
    lamps += [flame(np.add(f, (0, 0.022, 0)), 0.011, R["candle"]) for f in places["flames"]]
    hearth = np.array(places["fire"], float)
    fire = [flame(hearth + (0, 0.16, 0), R["hearth_wide"], (R["hearth"],) * 3)]
    arrays, at, data = {}, 0, []

    def add(key, a):
        nonlocal at
        raw = np.ascontiguousarray(a).tobytes()
        arrays[key] = [at, len(raw), *a.shape]
        data.append(raw)
        at += len(raw)

    for kit, (pos, normal, uv, color, index, flat), (w, h) in pieces:
        i = index.ravel()
        used, spot, up = texels(flat[i], pos[i], normal[i], w, h)
        p, n = spot[used], up[used]
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        q = p + n * 0.004
        k = 20 if DRAFT else 72
        keep = Path(f"tools/cache/room_{kit}.npz")
        if (TONE or ONLY and kit not in ONLY) and keep.exists():
            was = np.load(keep)
            steady, warm, lean = was["steady"], was["warm"], was["lean"]
        else:
            steady, warm, lean = shine(scene, q, n, lamps, fire, k)
            np.savez(keep, steady=steady, warm=warm, lean=lean)
        say(kit, "lit,", len(p), "spots")
        steady, warm = eyes(steady, warm, R)
        whole = np.zeros((h, w, 7), np.float32)
        whole[used] = np.c_[np.sqrt(steady / 4), np.sqrt(warm / 4), lean]
        whole = calm(whole, used, spot, up, 0.10 if not DRAFT else 0.12, 5 if not DRAFT else 3)
        add(f"{kit}|light", (whole[..., :4].clip(0, 1) * 255 + 0.5).astype(np.uint8))
        add(f"{kit}|lean", ((whole[..., 4:] * 0.5 + 0.5).clip(0, 1) * 255 + 0.5).astype(np.uint8))
        add(f"{kit}|tangent", M.tangents(pos, normal, uv, index))
        for key, a in (("pos", pos), ("normal", normal), ("uv", uv), ("uv2", flat / (w, h)), ("color", color)):
            add(f"{kit}|{key}", a.astype(np.float32))
        add(f"{kit}|index", index[:, ::-1].astype(np.int32).ravel())
        col = np.concatenate([c["pos"][c["index"]].reshape(-1, 3) for c in kits[kit]["COL"]])
        add(f"{kit}|solid", col.astype(np.float32))
    # What reaches somebody standing about: the fire, and everything else, on a grid.
    lo, hi = every.reshape(-1, 3).min(0), every.reshape(-1, 3).max(0)
    step = 0.5
    x, y, z = np.arange(lo[0] + 0.25, hi[0], step), np.array([0.7, 1.4, 3.9, 4.6]), np.arange(lo[2] + 0.25, hi[2], step)
    grid = np.stack(np.meshgrid(y, z, x, indexing="ij"), -1)[..., [2, 0, 1]].reshape(-1, 3).astype(np.float32)
    total = np.zeros((len(grid), 3), np.float32)
    for d in np.float32([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]):
        total += scene.light(grid, np.tile(d, (len(grid), 1)), lamps, 64, 3) / 6
    to = hearth - grid
    to /= np.linalg.norm(to, axis=1, keepdims=True)
    warm = scene.light(grid, to.astype(np.float32), fire, 64, 2)[:, :1]
    total, warm = eyes(total, warm, R)
    add("air", np.c_[total, warm].reshape(len(y), len(z), len(x), 4).astype(np.float32))
    PACK.mkdir(parents=True, exist_ok=True)
    (PACK / f"room_{name}.bin").write_bytes(b"".join(data))
    (PACK / f"room_{name}.json").write_text(json.dumps(dict(arrays=arrays, kits=[k for k, _, _ in pieces], places=for_the_game(places, R), corner=[float(x[0]), float(z[0])], step=step, heights=y.tolist())))
    say("done")


for name in [a for a in sys.argv[1:] if not a.startswith("--")] or ROOMS:
    room(name)
