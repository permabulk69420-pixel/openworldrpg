"""What the men in the camp by the lake have: the post that the mare is tied to, with the knot, and a chest with a lid. From the
root of the repo:

    python3 /home/claude/work/hh/bl.py - tools/tether.py [post] [coffer] [rope] [look]

`post` makes animals/tether.glb: `post`, standing on the ground, and `knot`, which goes when it is pulled open. It looks to +Z,
where the rope comes out of it at a height of KNOT. `coffer` makes world/coffer.glb: `chest`, on the ground, `lid`, with its
hinge at zero, and `purse`. `rope` makes animals/rope.png, which repeats along the rope. `look` saves what it looks like to /tmp/tether_look.png.
"""

import math
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image

sys.path.insert(0, "tools")
import boxes as K  # noqa: E402
import lock  # noqa: E402
import things as T  # noqa: E402

X, Y, Z = K.X, K.Y, K.Z
KNOT = 1.02
L, W, H, THICK = 0.66, 0.40, 0.33, 0.024
LID = 0.026


def cord():
    return T.mottled("cord", (0.40, 0.29, 0.165), (0.24, 0.16, 0.085), 160, 0.9)


def post():
    K.start()
    rnd = random.Random(8)
    wood, rope = K.wood(), cord()
    # A young trunk without its bark, not quite straight, cut off with an axe.
    rings, n = [], 11
    for z in (-0.30, 0.0, 0.18, 0.42, 0.70, 0.95, 1.12, 1.18):
        r = 0.062 - 0.012 * (z + 0.3) / 1.5
        c = (0.012 * math.sin(z * 2.6), 0.010 * math.sin(z * 3.4 + 1))
        rings.append([(c[0] + math.cos(a) * r * (1 + 0.05 * math.sin(a * 3 + z * 4)), c[1] + math.sin(a) * r * (1 + 0.05 * math.cos(a * 2 + z * 3)),
                       z + (0.028 * math.cos(a - 0.7) if z > 1.15 else 0)) for a in np.linspace(0, math.tau, n, endpoint=False)])
    v = [p for ring in rings for p in ring] + [(0.0, 0.0, 1.185)]
    f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(rings) - 1) for i in range(n)]
    top = (len(rings) - 1) * n
    f += [(top + i, top + (i + 1) % n, len(v) - 1) for i in range(n)]
    me = bpy.data.meshes.new("post")
    me.from_pydata(v, [], f)
    me.materials.append(wood)
    uv, tone = me.uv_layers.new(name="wood"), me.color_attributes.new("tone", "BYTE_COLOR", "CORNER")
    upper, lower = K.PLANKS[1]
    for p in me.polygons:
        p.use_smooth = p.index < top
        for l in p.loop_indices:
            co = me.vertices[me.loops[l].vertex_index].co
            a = (math.atan2(co.y, co.x) + math.pi) / math.tau
            a = 1 - abs(a * 2 - 1)
            uv.data[l].uv = (0.2 + co.z / K.WIDE, 1 - (upper + (lower - upper) * (0.05 + 0.9 * a)) / 512) if p.index < top else (0.9 + co.x * 0.2, 1 - (upper + (lower - upper) * (0.5 + co.y * 6)) / 512)
            t = 0.60 if p.index < top else 0.85
            tone.data[l].color = (t, t * 0.97, t * 0.92, 1)
    stick = bpy.data.objects.new("post", me)
    bpy.context.scene.collection.objects.link(stick)

    # Two turns round it, across themselves in front, and a loop drawn through: one pull and it is open.
    r = 0.062
    turns = [(math.cos(a) * r, math.sin(a) * r, KNOT - 0.016 + 0.020 * (a + math.pi / 2) / math.tau, 1.0) for a in np.linspace(-math.pi / 2, 3.5 * math.pi, 46)]
    lump = [(0.018 * math.cos(a), -0.066 - 0.012 * math.sin(a * 2), KNOT + 0.004 + 0.020 * math.sin(a), 1.0) for a in np.linspace(0, math.tau, 18)]
    over = [(-0.020, -0.060, KNOT + 0.022, 1.0), (-0.006, -0.088, KNOT + 0.010, 1.0), (0.012, -0.086, KNOT - 0.010, 1.0), (0.020, -0.062, KNOT - 0.022, 1.0)]
    loop = [(0.006, -0.074, KNOT - 0.008, 1.0), (0.030, -0.092, KNOT - 0.045, 1.0), (0.046, -0.098, KNOT - 0.095, 1.0), (0.034, -0.096, KNOT - 0.132, 1.0), (0.014, -0.092, KNOT - 0.126, 1.0),
            (0.010, -0.088, KNOT - 0.080, 1.0), (0.002, -0.080, KNOT - 0.030, 1.0), (-0.004, -0.072, KNOT - 0.004, 1.0)]
    bound = [T.tube("knot", pts, 0.0105, rope, fine=2) for pts in (turns, lump, over, loop)]
    whole = K.joined([lock.grouped([stick], "post"), lock.grouped(bound, "knot")], "tether")
    K.unwrapped(whole, 0.003)
    lock.larger(whole, "knot", 1.4)
    lock.packed(whole, 0.003)
    lock.painted(whole, 512, "animals/tether_albedo.jpg", 0.25)
    lock.out([lock.parted(whole, "post", Matrix()), lock.parted(whole, "knot", Matrix.Translation((0, 0, -KNOT)))], "animals/tether.glb")


def coffer():
    K.start()
    rnd = random.Random(31)
    wood, iron, dark, _ = lock.looks()
    out = []
    for s in (-1, 1):
        for k in range(2):
            h = (H - 0.03) / 2
            z = 0.03 + h * (k + 0.5)
            out.append(K.board(wood, (L, h - 0.002, THICK), (0, s * (W - THICK) / 2, z), K.lying(X, Y * s), rnd, -0.16, 0.003))
            out.append(K.board(wood, (W - THICK * 2, h - 0.002, THICK), (s * (L - THICK) / 2, 0, z), K.lying(Y, X * s), rnd, -0.18, 0.003))
        out.append(K.board(wood, (W + 0.014, 0.055, 0.03), (s * L * 0.36, 0, 0.015), K.lying(Y, Z), rnd, -0.2, 0.004))
    for k in range(2):
        out.append(K.board(wood, (L - THICK * 2, (W - THICK * 2) / 2 - 0.002, 0.016), (0, (k - 0.5) * (W - THICK * 2) / 2, 0.040), K.lying(X, Z), rnd, -0.26, 0.002))
    lie = lambda x, y, z, way: (Matrix.Translation((x, y, z)) @ Vector(way).to_track_quat("Z", "Y").to_matrix().to_4x4())

    def nails(points, way):
        for p in points:
            o = lock.nail(0, 0, iron, 0.0062)
            o.matrix_world = lie(*p, way)
            out.append(o)
    for x in (-0.21, 0.21):
        for s in (-1, 1):
            out.append(K.board(iron, (H - 0.028, 0.036, 0.0032), (x, s * (W / 2 + 0.0012), 0.03 + (H - 0.03) / 2), K.lying(Z, Y * s), rnd, 0, 0.0008))
            nails([(x, s * (W / 2 + 0.0028), z) for z in (0.055, 0.175, H - 0.025)], (0, s, 0))
    for s in (-1, 1):
        for t in (-1, 1):
            for z in (0.060, H - 0.034):
                out.append(K.board(iron, (0.058, 0.044, 0.0026), (s * (L / 2 - 0.028), t * (W / 2 + 0.0009), z), K.lying(X, Y * t), rnd, 0, 0.0007))
                out.append(K.board(iron, (0.058, 0.044, 0.0026), (s * (L / 2 + 0.0009), t * (W / 2 - 0.028), z), K.lying(Y, X * s), rnd, 0, 0.0007))
        # An iron handle at each end.
        ring = [(s * (L / 2 + 0.004 + 0.026 * math.sin(a)), 0.055 * math.cos(a), 0.215 - 0.030 * math.sin(a), 1.0) for a in np.linspace(0, math.pi, 12)]
        out.append(T.tube("handle", ring, 0.0055, iron, fine=1))
        nails([(s * (L / 2 + 0.001), t * 0.055, 0.215) for t in (-1, 1)], (s, 0, 0))

    # Three boards, the middle one a little higher, the straps over them, and the tongue that goes into the lock.
    top = []
    wide = (W + 0.012) / 3
    for k in range(3):
        y = -W / 2 + (k - 1) * wide
        tilt = Matrix.Rotation(math.radians((k - 1) * -7), 3, "X")
        top.append(K.board(wood, (L + 0.012, wide + 0.004, LID), (0, y, LID / 2 + (0.007 if k == 1 else 0.0)), tilt @ K.lying(X, Z), rnd, -0.10 + 0.04 * (k == 1), 0.003))
    for x in (-0.21, 0.21):
        for k in range(3):
            y = -W / 2 + (k - 1) * wide
            tilt = Matrix.Rotation(math.radians((k - 1) * -7), 3, "X")
            top.append(K.board(iron, (wide + 0.004, 0.036, 0.0032), (x, y, LID + (0.0085 if k == 1 else 0.0015)), tilt @ K.lying(Y, Z), rnd, 0, 0.0008))
            o = lock.nail(0, 0, iron, 0.0062)
            o.matrix_world = Matrix.Translation((x, y, LID + (0.0100 if k == 1 else 0.0030)))
            top.append(o)
        top.append(K.board(iron, (LID + 0.004, 0.036, 0.0032), (x, -W - 0.0072, LID / 2 - 0.004), K.lying(Z, -Y), rnd, 0, 0.0008))
    top.append(K.board(iron, (0.10, 0.034, 0.0032), (0, -W + 0.044, LID + 0.0030), Matrix.Rotation(math.radians(7), 3, "X") @ K.lying(Y, Z), rnd, 0, 0.0008))
    top.append(K.board(iron, (0.060, 0.026, 0.0034), (0, -W - 0.0080, LID - 0.034), K.lying(Z, -Y), rnd, 0, 0.0009))

    # A small bag, tied at its neck, for what coins there are.
    leather, cord_ = T.mottled("leather", (0.23, 0.135, 0.070), (0.12, 0.068, 0.036), 90, 0.8), cord()
    prof = [(0.0, 0.0), (0.026, 0.001), (0.040, 0.010), (0.045, 0.024), (0.040, 0.041), (0.026, 0.055), (0.013, 0.062), (0.017, 0.069), (0.025, 0.080), (0.021, 0.081), (0.010, 0.068), (0.0, 0.066)]
    bag = T.lathe("purse", prof, leather, 22)
    for v in bag.data.vertices:
        a, r = math.atan2(v.co.y, v.co.x), math.hypot(v.co.x, v.co.y)
        k = 1 + (0.16 if v.co.z > 0.05 else 0.05) * math.sin(a * 9) + 0.06 * math.sin(a * 2 + 1)
        v.co.x, v.co.y = v.co.x * k * 1.08, v.co.y * k * 0.94
        v.co.z *= 1 - 0.10 * math.sin(a + 0.6) * min(r / 0.045, 1)
    ring = [(0.0150 * math.cos(a), 0.0150 * math.sin(a), 0.0615 + 0.001 * math.sin(a * 2), 1.0) for a in np.linspace(0, math.tau, 20)]
    tail = [(0.0150, 0.0, 0.0615, 1.0), (0.026, -0.006, 0.056, 1.0), (0.041, -0.014, 0.036, 1.0), (0.052, -0.022, 0.012, 1.0), (0.066, -0.026, 0.003, 0.8)]
    purse = [bag, T.tube("tie", ring, 0.0024, cord_, fine=1), T.tube("tie", tail, 0.0019, cord_, fine=1)]

    aside = Matrix.Translation((3.0, 0, 0))
    K.put(purse, aside)
    away = Matrix.Translation((2.0, 0, 0))
    K.put(top, away)
    whole = K.joined([lock.grouped(out, "chest"), lock.grouped(top, "lid"), lock.grouped(purse, "purse")], "coffer")
    K.unwrapped(whole, 0.002)
    lock.larger(whole, "purse", 1.8)
    lock.packed(whole, 0.002)
    lock.painted(whole, 1024, "world/coffer_albedo.jpg", 0.20)
    lock.out([lock.parted(whole, "chest", Matrix()), lock.parted(whole, "lid", away.inverted()), lock.parted(whole, "purse", aside.inverted())], "world/coffer.glb")


def rope():
    """Three strands laid round each other. Across is once round the rope, down is one full turn of a strand."""
    n = 64
    v, u = np.mgrid[0:n, 0:n] / n
    s = (u + v) * 3 % 1
    round_ = np.sqrt(np.clip(1 - (s * 2 - 1) ** 2, 0, 1))
    rnd = np.random.default_rng(4)
    hair = rnd.random((n, n))
    hair = (hair + np.roll(hair, (1, -1), (0, 1)) + np.roll(hair, (2, -2), (0, 1))) / 3
    c = (0.35 + 0.65 * round_)[..., None] * np.array([0.66, 0.55, 0.40]) * (0.78 + 0.42 * hair)[..., None]
    Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8)).save("animals/rope.png")


def look():
    sc = K.start()
    d = bpy.data.objects
    for folder, name in (("animals", "tether"), ("world", "coffer")):
        m = T.look(name, f"{folder}/{name}_albedo.jpg", rough=0.7)
        bpy.ops.import_scene.gltf(filepath=f"{folder}/{name}.glb")
        for o in bpy.context.selected_objects:
            if o.type == "MESH":
                o.data.materials.clear()
                o.data.materials.append(m)
    put = lambda n, v, r=(0, 0, 0): (setattr(d[n], "rotation_mode", "XYZ"), setattr(d[n], "location", v), setattr(d[n], "rotation_euler", r))
    put("knot", (0, 0, KNOT)), put("chest", (0.75, 0, 0)), put("purse", (0.62, -0.30, 0)), put("lid", (0.75, W / 2, H), (math.radians(-20), 0, 0))
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.55, 0.6, 1)
    sun = d.new("sun", bpy.data.lights.new("sun", "AREA"))
    sun.data.energy, sun.data.size, sun.location = 60, 1, (-1.2, -1.8, 2.6)
    sun.rotation_euler = (Vector((0.3, 0, 0.5)) - sun.location).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(sun)
    cam = d.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera, cam.data.lens = cam, 40
    sc.cycles.samples = 40
    shots = []
    for at, to in (((0.5, -2.1, 1.35), (0.42, 0, 0.55)), ((0.22, -0.52, 1.16), (0, 0, 0.98)), ((0.45, -1.1, 0.85), (0.70, -0.1, 0.15))):
        cam.location = at
        cam.rotation_euler = (Vector(to) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.resolution_x, sc.render.resolution_y = 640, 720
        sc.render.filepath = f"/tmp/tether_{len(shots)}.png"
        bpy.ops.render.render(write_still=True)
        shots.append(Image.open(sc.render.filepath).convert("RGB"))
    whole = Image.new("RGB", (640 * len(shots), 720))
    for i, s in enumerate(shots):
        whole.paste(s, (640 * i, 0))
    whole.save("/tmp/tether_look.png")


what = sys.argv[1:]
for name, make in (("post", post), ("coffer", coffer), ("rope", rope), ("look", look)):
    if name in what or not what and name != "look":
        make()
