"""Makes the stag ready for the game, out of the model Kane had made: lighter bodies for further off, clips by plain names, and
one more in which he grazes. Writes animals/stag.glb, stag_albedo.jpg and stag_shadow.png, and says how fast his gaits go.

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
    for i, (f, p) in enumerate(((0, (3.6, -0.6, 1.0)), (30, (1.6, -2.4, 0.9)), (147, (3.6, -0.6, 1.0)), (90, (-2.4, -2.2, 1.2)))):
        play(clips["graze"], f)
        camera(p, (0, -0.35, 0.65), 45)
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
    print(level, sum(len(p.vertices) - 2 for p in o.data.polygons), "triangles")
bpy.data.objects.remove(body)
arm.data.pose_position = "POSE"
arm.animation_data.action = None
for n, a in clips.items():
    track = arm.animation_data.nla_tracks.new()
    track.name = n
    strip = track.strips.new(n, int(a.frame_range[0]), a)
    strip.name = n
bpy.ops.export_scene.gltf(filepath=str(OUT / "stag.glb"), export_format="GLB", export_image_format="NONE", export_animation_mode="NLA_TRACKS", export_tangents=False, export_skins=True, export_yup=True)
