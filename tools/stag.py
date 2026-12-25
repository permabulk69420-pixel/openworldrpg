"""Makes the stag ready for the game, out of the model Kane had made: lighter bodies for further off, clips by plain names, and
one more in which he grazes, and two in which he falls dead on one side or the other. The colour of a corner says where the hide comes
off: red how much of it there, green how late, from the belly to the back. Writes animals/stag.glb, stag_albedo.jpg and stag_shadow.png, and says how fast his gaits go.

python3 /home/claude/work/hh/bl.py - tools/stag.py [--look]      from source/SikaStag.glb
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

SOURCE = "source/SikaStag.glb"
OUT = Path("animals")
LEVELS = {"LOD0": 1.0, "LOD1": 0.24, "LOD2": 0.05}

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SOURCE)
scene = bpy.context.scene
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
body = next(o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm or o.type == "MESH" and o.find_armature() == arm)
for o in list(bpy.data.objects):
    if o not in (arm, body):
        bpy.data.objects.remove(o)
OUT.mkdir(exist_ok=True)


def play(action, frame):
    if not arm.animation_data:
        arm.animation_data_create()
    for t in list(arm.animation_data.nla_tracks):
        arm.animation_data.nla_tracks.remove(t)
    arm.animation_data.action = action
    if action and action.slots:
        arm.animation_data.action_slot = action.slots[0]
    scene.frame_set(int(frame), subframe=frame % 1)
    bpy.context.view_layer.update()


clips = {}
for a in list(bpy.data.actions):
    a.name = a.name.replace("-loop", "").lower()
    clips[a.name] = a
fps = scene.render.fps


def speed(clip):
    """How fast the ground goes by under the hooves that stand on it, in metres a second."""
    a = clips[clip]
    f0, f1 = a.frame_range
    at = []
    for f in np.arange(f0, f1 + 0.01, 0.5):
        play(a, f)
        at.append([list(arm.matrix_world @ arm.pose.bones[b].tail) for b in ("ForeHoof.R", "ForeHoof.L", "HindHoof.R", "HindHoof.L")])
    at = np.array(at)
    v = np.linalg.norm(np.diff(at[..., :2], axis=0), axis=-1) * fps * 2
    back = np.diff(at[..., 1], axis=0) > 0  # he looks along -Y here
    low = at[1:, :, 2] < at[..., 2].min(0) + 0.025
    return float(np.median(v[back & low]))


gaits = {k: speed(k) for k in clips if k != "idle"}
print("GAITS", gaits, {k: tuple(a.frame_range) for k, a in clips.items()})


def bend(name, degrees):
    """Tip a bone and all that hangs on it forward and down, about the line across the body through its foot."""
    p = arm.pose.bones[name]
    here = p.matrix.copy()
    pivot = Matrix.Translation(here.translation)
    side = arm.matrix_world.inverted().to_3x3() @ Vector((1, 0, 0))
    p.matrix = pivot @ Matrix.Rotation(math.radians(degrees), 4, side.normalized()) @ pivot.inverted() @ here
    bpy.context.view_layer.update()


def graze():
    """Ten seconds with his mouth in the grass: tugging, a step of the head to one side and back, once a look up half way."""
    idle = clips["idle"]
    f0, f1 = idle.frame_range
    long = 240
    poses = []
    for f in range(0, long + 1, 3):
        t = f / long
        play(idle, f0 + (f1 - f0) * ((t * 2) % 1.0) if f < long else f0)
        lift = math.exp(-(((t - 0.62) / 0.07) ** 2)) * 0.55
        down = 1 - lift
        tug = math.sin(t * math.tau * 14) * 2.2 * (1 - min(1, lift * 3))
        for bone, much in DOWN.items():
            bend(bone, much * down + (tug if bone == "Head" else 0))
        poses.append((f, {b.name: (b.location.copy(), b.rotation_quaternion.copy(), b.scale.copy()) for b in arm.pose.bones}))
    a = bpy.data.actions.new("graze")
    arm.animation_data.action = a
    for f, pose in poses:
        for n, (loc, rot, size) in pose.items():
            b = arm.pose.bones[n]
            b.rotation_mode = "QUATERNION"
            b.location, b.rotation_quaternion, b.scale = loc, rot, size
            b.keyframe_insert("location", frame=f)
            b.keyframe_insert("rotation_quaternion", frame=f)
    clips["graze"] = a


DOWN = {"Chest": 13, "Neck": 80, "Poll": 14, "Head": -16}
graze()


def lying(k, m=1):
    """He goes down: k runs from 0, on his feet, to 1, dead on his left side, or with m = -1 on his
    right. Every part has its own time in it."""
    t = lambda a, b: (lambda x: x * x * (3 - 2 * x))(min(1, max(0, (k - a) / (b - a))))
    P = arm.pose.bones
    W = arm.matrix_world

    def turn(name, axis, degrees, up=0.0, aside=0.0):
        """Turn a bone and all that hangs on it about its own foot. Axes of the body: x to his left, y behind him, z up."""
        if m < 0:  # as in a mirror
            name = name[:-1] + {"L": "R", "R": "L"}[name[-1]] if name[-2] == "." else name
            axis, aside = (axis[0], -axis[1], -axis[2]), -aside
        p = P[name]
        here = W @ p.matrix
        at = Matrix.Translation(here.translation)
        p.matrix = W.inverted() @ Matrix.Translation((aside, 0, up)) @ at @ Matrix.Rotation(math.radians(degrees), 4, Vector(axis)) @ at.inverted() @ here
        bpy.context.view_layer.update()

    kneel, roll, hit, rest = t(0.10, 0.42), t(0.26, 0.62), t(0.55, 0.66), t(0.60, 1.0)
    bump = math.sin(math.pi * min(1, max(0, (k - 0.62) / 0.16))) * 0.022
    X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    # the knees go, first in front and then behind
    for s in "LR":
        lead = 1.0 if s == "R" else 0.8
        fold, loose = kneel * lead * (1 - 0.72 * rest), rest
        turn("UpperFore." + s, X, 14 * fold - 12 * loose)
        turn("Radius." + s, X, -62 * fold + 16 * loose)
        turn("ForeCannon." + s, X, 138 * fold + 14 * loose)
        turn("ForePastern." + s, X, 30 * fold + 26 * loose)
        back = t(0.22, 0.50) * (1 - 0.75 * rest)
        turn("Thigh." + s, X, -36 * back + 7 * loose)
        turn("Tibia." + s, X, 62 * back - 4 * loose)
        turn("HindCannon." + s, X, -58 * back + 6 * loose)
        turn("HindPastern." + s, X, 30 * back + 22 * loose)
    # over on his side, and down as far as he is thick
    pitch = 17 * kneel * (1 - t(0.40, 0.62))
    turn("Pelvis", X, pitch, up=-0.30 * kneel * (1 - roll) - 0.625 * roll + bump, aside=0.22 * roll)
    turn("Pelvis", Y, 87 * roll)
    # The upper legs sink on the lower ones.
    turn("Scapula.L", Y, -4 * rest)
    turn("Thigh.L", Y, -4 * rest)
    turn("Scapula.R", Y, -13 * rest)
    turn("Radius.R", Y, -7 * rest)
    turn("Thigh.R", Y, -13 * rest)
    turn("Tibia.R", Y, -7 * rest)
    # The head is flung up and then drops, and comes to lie with an antler on the ground.
    up = math.sin(math.pi * min(1, k / 0.34)) * 14
    turn("Neck", X if roll < 0.5 else Z, -up * (1 - roll))
    turn("Neck", Z, FALLS["stretch"] * t(0.45, 0.8))
    turn("Neck", Y, FALLS["neck"] * t(0.60, 0.78))
    turn("Poll", Y, FALLS["poll"] * t(0.62, 0.82))
    turn("Head", Z, FALLS["nod"] * rest)
    way = ((W @ P["Head"].matrix).to_3x3() @ Vector((0, 1, 0))).normalized()
    turn("Head", (way.x * m, way.y, way.z), FALLS["twist"] * rest)


FALLS = dict(stretch=24, neck=7, poll=2, nod=-6, twist=48)
FELL = 34  # frames it takes


def lowest():
    """How deep the deepest of him is, his head and antlers aside."""
    me = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    co = np.array([body.matrix_world @ v.co for v in me.vertices])
    head = {g.index for g in body.vertex_groups if g.name.split(".")[0] in ("Head", "Ear", "Lid", "Poll")}
    own = np.array([max(v.groups, key=lambda g: g.weight).group in head for v in body.data.vertices])
    return float(co[~own, 2].min())


def fall(called, m):
    poses = []
    for f in range(0, FELL + 1):
        play(clips["idle"], clips["idle"].frame_range[0])
        lying(f / FELL, m)
        low = lowest()
        if low < -0.03:  # nothing goes into the ground but what it gives way
            p = arm.pose.bones["Pelvis"]
            p.matrix = arm.matrix_world.inverted() @ Matrix.Translation((0, 0, -0.03 - low)) @ arm.matrix_world @ p.matrix
            bpy.context.view_layer.update()
        poses.append((f, {b.name: (b.location.copy(), b.rotation_quaternion.copy(), b.scale.copy()) for b in arm.pose.bones}))
    a = bpy.data.actions.new(called)
    arm.animation_data.action = a
    last = {}
    for f, pose in poses:
        for n, (loc, rot, size) in pose.items():
            b = arm.pose.bones[n]
            if n in last and last[n].dot(rot) < 0:
                rot = -rot
            last[n] = rot
            b.location, b.rotation_quaternion, b.scale = loc, rot, size
            b.keyframe_insert("location", frame=f)
            b.keyframe_insert("rotation_quaternion", frame=f)
    clips[called] = a


fall("fall", 1)
fall("fall_right", -1)


def camera(where, look, lens=50, ortho=None):
    c = bpy.data.objects.get("eye") or bpy.data.objects.new("eye", bpy.data.cameras.new("eye"))
    if c.name not in scene.collection.objects:
        scene.collection.objects.link(c)
    scene.camera = c
    c.location = where
    c.rotation_euler = (Vector(look) - Vector(where)).to_track_quat("-Z", "Y").to_euler()
    c.data.lens = lens
    if ortho:
        c.data.type, c.data.ortho_scale = "ORTHO", ortho
    else:
        c.data.type = "PERSP"


if "--look" in sys.argv:
    scene.render.engine, scene.cycles.samples = "CYCLES", 16
    scene.render.resolution_x, scene.render.resolution_y = 640, 480
    w = bpy.data.worlds.new("w")
    scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.68, 0.8, 1)
    s = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
    s.data.energy, s.rotation_euler = 2.5, (0.8, 0.2, 0.9)
    scene.collection.objects.link(s)
    bpy.ops.mesh.primitive_plane_add(size=12)
    which = sys.argv[sys.argv.index("--look") + 1]
    looks = ((0, (3.6, -0.6, 1.0)), (30, (1.6, -2.4, 0.9)), (147, (3.6, -0.6, 1.0)), (90, (-2.4, -2.2, 1.2)))
    if which.startswith("fall"):
        looks = [(FELL * q, (-2.6, -2.8, 1.5)) for q in (0.2, 0.4, 0.55, 0.7)] + [(FELL, p) for p in ((-2.6, -2.8, 1.5), (2.6, -2.6, 1.0), (0.3, -3.4, 0.35), (0.2, -0.3, 4.2))]
    for i, (f, p) in enumerate(looks):
        play(clips[which], f)
        me = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        co = np.array([body.matrix_world @ v.co for v in me.vertices])
        own = np.array([max(v.groups, key=lambda g: g.weight).group for v in body.data.vertices])
        print("LOW", round(f, 1), {g.name: round(float(co[own == g.index, 2].min()), 3) for g in body.vertex_groups if (own == g.index).any() and co[own == g.index, 2].min() < 0.03})
        camera(p, (0, -0.2, 0.35 if which.startswith("fall") else 0.65), 40)
        scene.render.filepath = f"/tmp/stag_{i}.png"
        bpy.ops.render.render(write_still=True)
    sys.exit()

# --- the picture on his hide, and his shadow from the side ---------------------------------
image = next(i for i in bpy.data.images if "Pelage" in i.name)
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 92
image.save_render(str(OUT / "stag_albedo.jpg"), scene=scene) if False else None
pixels = np.array(image.pixels[:], np.float32).reshape(image.size[1], image.size[0], 4)[::-1, :, :3]
import cv2

cv2.imwrite(str(OUT / "stag_albedo.jpg"), (pixels[..., ::-1] * 255 + 0.5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 93])
play(clips["idle"], 0)
scene.render.engine, scene.cycles.samples = "CYCLES", 4
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = 512
scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGBA"
camera((8, 0, 1.0), (0, 0, 1.0), ortho=2.2)
scene.render.filepath = "/tmp/stag_side.png"
bpy.ops.render.render(write_still=True)
alpha = cv2.imread("/tmp/stag_side.png", cv2.IMREAD_UNCHANGED)[..., 3]
soft = cv2.GaussianBlur(alpha, (0, 0), 7)
cv2.imwrite(str(OUT / "stag_shadow.png"), cv2.resize(soft, (128, 128), interpolation=cv2.INTER_AREA))
bpy.data.objects.remove(bpy.data.objects["eye"])

# --- bodies for near and far ----------------------------------------------------------------
play(clips["idle"], 0)
arm.data.pose_position = "REST"
bpy.context.view_layer.update()
for level, part in LEVELS.items():
    o = body.copy()
    o.data = body.data.copy()
    o.name = o.data.name = f"stag_{level}"
    scene.collection.objects.link(o)
    if part < 1:
        d = o.modifiers.new("less", "DECIMATE")
        d.ratio = part
        bpy.context.view_layer.objects.active = o
        o.modifiers.move(len(o.modifiers) - 1, 0)
        bpy.ops.object.modifier_apply(modifier="less")
    # Off the trunk, the neck and down to the knees. The head, the feet and the tail keep theirs.
    names = [g.name for g in o.vertex_groups]
    off = [1.0 if n.split(".")[0] in ("Pelvis", "Spine", "Chest", "Neck", "Scapula", "UpperFore", "Thigh") else 0.55 if n.split(".")[0] in ("Radius", "Tibia") else 0.0 for n in names]
    col = o.data.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    for v in o.data.vertices:
        w = [(g.group, g.weight) for g in v.groups]
        much = sum(off[g] * k for g, k in w) / max(1e-6, sum(k for _, k in w))
        z = (o.matrix_world @ v.co).z
        col.data[v.index].color = (max(0.0, min(1.0, (much - 0.3) / 0.4)), max(0.0, min(1.0, (z - 0.50) / 0.50)), 0, 1)
    o.data.color_attributes.active_color = col
    print(level, sum(len(p.vertices) - 2 for p in o.data.polygons), "triangles")
bpy.data.objects.remove(body)
arm.data.pose_position = "POSE"
arm.animation_data.action = None
for n, a in clips.items():
    track = arm.animation_data.nla_tracks.new()
    track.name = n
    strip = track.strips.new(n, int(a.frame_range[0]), a)
    strip.name = n
bpy.ops.export_scene.gltf(filepath=str(OUT / "stag.glb"), export_format="GLB", export_image_format="NONE", export_animation_mode="NLA_TRACKS", export_tangents=False, export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_skins=True, export_yup=True)
