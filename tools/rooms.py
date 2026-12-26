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
PACK = Path("tools/cache/pack")
ROOMS = {
    "inn": dict(
        kits=("inn_tap", "inn_tap_fine", "inn_up", "inn_up_fine"), places="source/inn_places.json", density=(18, 30, 18, 30) if DRAFT else (38, 92, 36, 80),
        day=(2.3, 2.75, 3.2), candle=(0.150, 0.074, 0.025), hearth=2.4, hearth_wide=0.24, gain=(4.6, 4.2), fill=(0.034, 0.028, 0.024), eye=(0.50, 0.94, 0.02), white=(0.92, 1.05, 1.36),
        around=((-1.6, 1.75, 0.4), (-8.05, 0.18, -4.55), (4.40, 2.86, 4.0)), heights=(0.7, 1.4, 3.9, 4.6), chest=dict(box="inn_chest", lid="inn_lid", at=(-0.83, 3.04, 4.215), hinge=(0, 0.64, -0.25), turn=180, up=82),
        guests=(("innkeeper", None, "wipe,lean"), ("carter", "t1_back", "talk,drink"), ("widow", "t1_front", "listen,eat"), ("oldman", "fire_stool", "warm,doze")),
    ),
    "herb_shop": dict(
        kits=("herb_shop", "herb_shop_fine", "herb_shop_glass"), places="source/herb_shop_places.json", density=(20, 34, 20) if DRAFT else (42, 110, 40), sees=((-3.0, 1.75, 0.0), (1.2, 1.7, 0.0)),
        day=(2.5, 2.8, 3.0), candle=(0.150, 0.076, 0.027), hearth=1.7, hearth_wide=0.20, gain=(4.6, 4.2), fill=(0.034, 0.029, 0.024), eye=(0.50, 0.96, 0.02), white=(0.92, 1.05, 1.36),
        around=((-3.3, 1.75, 0.0), (-4.5, 0.18, -1.9), (4.75, 2.6, 2.4)), noon=(2.0, (0.95, 1.02, 1.18)), heights=(0.7, 1.4, 2.0), guests=(("herbalist", None, "grind,idle"),),
    ),
    # The rough tavern in the walled town. The game knows its door as hill_tavern.
    "hill_tavern": dict(
        kits=("alehouse_tap", "alehouse_tap_fine", "alehouse_hall", "alehouse_hall_fine"), places="source/alehouse_places.json", density=(16, 30, 14, 30) if DRAFT else (36, 80, 32, 80),
        day=(2.3, 2.75, 3.2), candle=(0.150, 0.074, 0.025), hearth=3.4, hearth_wide=0.26, gain=(4.6, 4.2), fill=(0.034, 0.028, 0.024), eye=(0.50, 0.94, 0.02), white=(0.92, 1.05, 1.36),
        around=((0.6, 1.7, 3.4), (-4.0, 0.18, -0.2), (4.0, 2.7, 8.0)), noon=(1.8, (0.95, 1.02, 1.18)), heights=(0.7, 1.4, 2.2, 3.9, 4.6),
        guests=(("landlord", None, "wipe,lean"), ("sleeper", "window", "sleep"), ("tanner", "hall_west", "listen,listen,drink"), ("drover", "hall_east", "listen,drink")),
    ),
    # Under it. No day comes down here: the light of the circle stays as it is, and that of the torches flickers.
    "hill_cellar": dict(
        kits=("cellar", "cellar_fine"), places="source/cellar_places.json", density=(16, 26) if DRAFT else (38, 72),
        day=(0, 0, 0), candle=(0.070, 0.0345, 0.0117), hearth=5.0, hearth_wide=0.075, gain=(6.5, 0.85), fill=(0.0015, 0.0016, 0.002), eye=(0.04, 0.30, 0.02), white=(0.74, 1.03, 1.85), share=(0.020, 0.012, 0.005), over=2.5,
        around=((0.0, 1.7, 0.0), (-5.6, 0.18, -5.2), (5.6, 2.98, 5.2)), heights=(0.7, 1.4, 2.0), guests=(),
    ),
}
t0 = time.time()
say = lambda *a: print("%5.0f s" % (time.time() - t0), *a, flush=True)


def means(paint="art/town_paint.webp", high=6):
    """The mean colour of each layer, as light sees it."""
    Image.MAX_IMAGE_PIXELS = None
    im = np.asarray(Image.open(paint).convert("RGB").resize((4 * 32, high * 32), Image.BOX)).astype(np.float32) / 255
    im = np.where(im <= 0.04045, im / 12.92, ((im + 0.055) / 1.055) ** 2.4)
    return np.array([im[y * 32 : y * 32 + 32, x * 32 : x * 32 + 32].mean((0, 1)) for y in range(high) for x in range(4)])


def eyes(steady, warm, R):
    """Eyes get used to the dark: what is dim is lifted and what is bright held back, by the light of the place itself."""
    steady, warm = steady * R["gain"][0] + np.float32(R["fill"]), warm * R["gain"][1]
    power, level, least = R["eye"]
    all_ = steady @ np.float32([0.3, 0.55, 0.15]) + warm[:, 0] * (np.float32([13.0, 5.2, 1.5]) @ np.float32([0.3, 0.55, 0.15]))
    f = (level * (all_ + least) ** -power)[:, None]
    # The map holds no more than 4. Beside a flame all three colours are held back together, or it would turn green there.
    f = f * np.minimum(1, 3.9 / np.maximum((steady * f).max(1, keepdims=True), 1e-6))
    return steady * f, warm * f


def by_day(steady, candles, R):
    """More or less of what comes in at the windows, and by day too a candle looks less yellow than it is."""
    window, white = R.get("noon", (1.0, (1.0, 1.0, 1.0)))
    return (steady - candles).clip(0) * window + candles * np.float32(white)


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


def turned(way, tip):
    """A turn about the upright, after a tip about X: the lid's front goes up."""
    a, t = np.radians(way), -np.radians(tip)
    up = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
    return (np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]]) @ up).astype(np.float32)


def for_the_game(places, R):
    """What the game needs to know of a room, out of what tools/tavern.py says of it."""
    seats = {s["name"]: (s["pos"], s["yaw_deg"]) for s in places["seats"]}
    keeper = places.get("innkeeper") or places["keeper"]
    seats[None] = (keeper["pos"], keeper["yaw_deg"])
    ring, faces = np.array(places["door"]["ring"], float), np.array(places["door"]["ring_facing"], float)
    stand = [ring[0], places["floor_y_at_door"], ring[2]] + faces * 0.75
    more = {k: places[k] for k in ("fire_turn", "fires", "up", "pit") if k in places}
    more["doors"] = [dict(room=d["room"], ring=d["ring"], faces=d["ring_facing"], stand=d["stand"], look=d["look"]) for d in places.get("doors", [])]
    return more | dict(
        fire=places["fire"], flames=places["flames"], floor=places["floor_y"], stair=places.get("stair"), door=dict(ring=ring.tolist(), faces=faces.tolist(), stand=stand.tolist()),
        brew=places.get("brew"), chest=R.get("chest"), loose=places.get("loose", []), around=R.get("around"), guests=[dict(who=who, at=seats[seat][0], faces=np.radians(seats[seat][1]), does=does) for who, seat, does in R["guests"]],
    )


def room(name):
    R = ROOMS[name]
    places = json.loads(Path(R["places"]).read_text())
    kits = K.everything()
    town, fine = means(), means("art/fine_paint.webp", 4)
    pieces = []
    for kit, density in zip(R["kits"], R["density"]):
        if kit not in kits:
            say(kit, "is not there yet")
            continue
        parts, size = M.unwrap(kit, "LOD0", kits[kit]["LOD0"], density)
        if kit.endswith("_glass"):
            # Glass is seen through, so what is further away has to be drawn first, for one who stands where people do.
            mid = parts[0][parts[4]].mean(1)
            far = np.min([np.linalg.norm(mid - p, axis=1) for p in R["sees"]], 0)
            parts[4] = parts[4][np.argsort(-far)]
        pieces.append((kit, parts, size))
        say(kit, len(parts[4]), "triangles, map", size)
    # A chest whose lid moves. The room is lit with it shut, but the box's inside as it is when the lid is up, and the lid
    # wherever each spot of it gets the most.
    C, ways = R.get("chest"), {}
    if C:
        side = turned(C["turn"], 0)
        hinge = side @ np.float32(C["hinge"]) + np.float32(C["at"])
        for kit, poses in ((C["box"], [(side, np.float32(C["at"]))]), (C["lid"], [(side, hinge), (turned(C["turn"], C["up"]), hinge)])):
            parts, size = M.unwrap(kit, "LOD0", kits[kit]["LOD0"], 24 if DRAFT else 64)
            if kit == C["box"]:
                parts = [parts[0] @ poses[0][0].T + poses[0][1], parts[1] @ poses[0][0].T, *parts[2:]]
            else:
                ways[kit] = poses
            pieces.append((kit, parts, size))
            say(kit, len(parts[4]), "triangles, map", size)
    lit = lambda colors, uv, color, index: colors[(uv[index[:, 0], 0] / 64).astype(int)] * (0.66 + 0.68 * color[index[:, 0], 2:3]) * (0.35 + 0.65 * color[index[:, 0], 0:1])
    paint = np.concatenate([lit(fine if kit.endswith("_fine") else town, p[2], p[3], p[4]) for kit, p, _ in pieces if not kit.endswith("_glass")]).clip(0, 0.85)

    def stand(pose):
        """The room with the lid down (0) or up (1)."""
        at = lambda kit, pos: pos @ ways[kit][pose][0].T + ways[kit][pose][1] if kit in ways else pos
        corners = np.concatenate([at(kit, p[0])[p[4]] for kit, p, _ in pieces if not kit.endswith("_glass")])  # light goes through glass
        return corners, Room(corners, paint)

    every, scene = stand(0)
    lamps = [w for kit, p, _ in pieces if not kit.endswith("_glass") and (not C or kit not in (C["box"], C["lid"])) for w in M.windows(p[0], p[4], p[3][p[4]][:, :, 3].min(1) > 0.5, R["day"])]
    say(len(lamps), "windows,", len(places["flames"]), "flames")
    candles = [flame(np.add(f, (0, 0.022, 0)), 0.011, R["candle"]) for f in places["flames"]]
    # A dish of coals: wider, redder and weaker than a candle.
    candles += [flame(f, 0.05, np.multiply(R["candle"], (0.026, 0.019, 0.012))) for f in places.get("glows", [])]
    # What hangs in its own shadow sheds its light from a little below.
    candles += [flame(f, 0.05, np.multiply(R["candle"], 14.0)) for f in places.get("lamps", [])]
    lamps += candles
    hearth = np.array(places["fire"], float)
    fires = np.array(places.get("fires", [places["fire"]]), float)
    fire = [flame(f + (0, 0.16 if len(fires) == 1 else 0.05, 0), R["hearth_wide"], (R["hearth"],) * 3) for f in fires]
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
        elif C and kit in (C["box"], C["lid"]):
            poses = ways.get(kit, [(np.eye(3, dtype=np.float32), np.zeros(3, np.float32))] * 2)
            for pose, (a, at_) in enumerate(poses):
                _, scene = stand(pose)
                now = [*shine(scene, (q @ a.T + at_).astype(np.float32), (n @ a.T).astype(np.float32), lamps, fire, k), scene.light(q @ a.T + at_, n @ a.T, candles, k, 3, 13)]
                if pose:
                    more = (now[0].sum(1) > was[0].sum(1))[:, None]
                    now = [np.where(more, x, y) for x, y in zip(now, was)]
                was = now
            steady, warm, lean, dark = now
            np.savez(keep, steady=steady, warm=warm, lean=lean)
            np.savez(f"tools/cache/room_{kit}_dark.npz", steady=dark)
            _, scene = stand(0)
        else:
            steady, warm, lean = shine(scene, q, n, lamps, fire, k)
            np.savez(keep, steady=steady, warm=warm, lean=lean)
        # The same with no day in the windows.
        keep = Path(f"tools/cache/room_{kit}_dark.npz")
        if (TONE or ONLY and kit not in ONLY or C and kit in (C["box"], C["lid"])) and keep.exists():
            dark = np.load(keep)["steady"]
        else:
            dark = scene.light(q, n, candles, k, 3, 13)
            np.savez(keep, steady=dark)
        steady = by_day(steady, dark, R)
        if "share" in R:  # some of the torches' light does not flicker, and is not as red
            dark = dark * R["over"] + warm * np.float32(R["share"])
            steady = dark * np.float32(R["white"])
        # After a while by candlelight the eye takes it for less yellow than it is.
        dark, dark_warm = eyes(dark * np.float32(R["white"]), warm, R)
        say(kit, "lit,", len(p), "spots")
        steady, warm = eyes(steady, warm, R)
        whole = np.zeros((h, w, 7), np.float32)
        whole[used] = np.c_[np.sqrt(steady / 4), np.sqrt(warm / 4), lean]
        smooth = lambda map_: calm(map_, used, spot, up, 0.10 if not DRAFT else 0.12, 5 if not DRAFT else 3)
        whole = smooth(whole)
        by_night = np.zeros((h, w, 4), np.float32)
        by_night[used] = np.c_[np.sqrt(dark / 4), np.sqrt(dark_warm / 4)]
        add(f"{kit}|dark", (smooth(by_night).clip(0, 1) * 255 + 0.5).astype(np.uint8))
        add(f"{kit}|light", (whole[..., :4].clip(0, 1) * 255 + 0.5).astype(np.uint8))
        add(f"{kit}|lean", ((whole[..., 4:] * 0.5 + 0.5).clip(0, 1) * 255 + 0.5).astype(np.uint8))
        add(f"{kit}|tangent", M.tangents(pos, normal, uv, index))
        for key, a in (("pos", pos), ("normal", normal), ("uv", uv), ("uv2", flat / (w, h)), ("color", color)):
            add(f"{kit}|{key}", a.astype(np.float32))
        add(f"{kit}|index", index[:, ::-1].astype(np.int32).ravel())
        col = np.concatenate([c["pos"][c["index"]].reshape(-1, 3) for c in kits[kit].get("COL", [])] or [np.zeros((0, 3))])
        if C and kit == C["box"]:
            col = col @ side.T + np.float32(C["at"])
        add(f"{kit}|solid", col.astype(np.float32))
    # What reaches somebody standing about: the fire, and everything else, on a grid.
    lo, hi = every.reshape(-1, 3).min(0), every.reshape(-1, 3).max(0)
    step = 0.5
    x, y, z = np.arange(lo[0] + 0.25, hi[0], step), np.array(R["heights"]), np.arange(lo[2] + 0.25, hi[2], step)
    grid = np.stack(np.meshgrid(y, z, x, indexing="ij"), -1)[..., [2, 0, 1]].reshape(-1, 3).astype(np.float32)
    total, dark = np.zeros((len(grid), 3), np.float32), np.zeros((len(grid), 3), np.float32)
    for d in np.float32([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]):
        total += scene.light(grid, np.tile(d, (len(grid), 1)), lamps, 64, 3) / 6
        dark += scene.light(grid, np.tile(d, (len(grid), 1)), candles, 64, 3, 13) / 6
    total, dark = by_day(total, dark, R), dark * np.float32(R["white"])
    warm = np.zeros((len(grid), 1), np.float32)
    for f in fires:
        to = f - grid
        to /= np.linalg.norm(to, axis=1, keepdims=True)
        warm = np.maximum(warm, scene.light(grid, to.astype(np.float32), fire, 64, 2)[:, :1])
    if "share" in R:
        dark = dark * R["over"] + warm * np.float32(R["share"])
        total = dark
    for key, steady in (("air", total), ("air_night", dark)):
        add(key, np.c_[eyes(steady, warm, R)].reshape(len(y), len(z), len(x), 4).astype(np.float32))
    PACK.mkdir(parents=True, exist_ok=True)
    (PACK / f"room_{name}.bin").write_bytes(b"".join(data))
    (PACK / f"room_{name}.json").write_text(json.dumps(dict(arrays=arrays, kits=[k for k, _, _ in pieces], places=for_the_game(places, R), moves={kit: [w[0][1].tolist(), float(np.radians(C["turn"]))] for kit, w in ways.items()}, corner=[float(x[0]), float(z[0])], step=step, heights=y.tolist())))
    say("done")


for name in [a for a in sys.argv[1:] if not a.startswith("--")] or ROOMS:
    room(name)
