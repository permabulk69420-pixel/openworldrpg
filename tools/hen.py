"""Makes the hen ready for the game: lighter bodies for further off, her shadow from the side, and in the colour of each corner how
much light her own body leaves there. Writes animals/hen.glb, hen_albedo.jpg and hen_shadow.png.

python3 /home/claude/work/hh/bl.py - tools/hen.py      from source/hen.glb
"""

import bpy
import cv2
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

LEVELS = {"LOD0": 0.36, "LOD1": 0.10, "LOD2": 0.028}
CLIPS = {"idle": "Idle_loop", "peck": "Peck", "walk": "Walk_loop"}
WIDE = 0.62  # metres the picture of her shadow is wide and high

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps = 60
bpy.ops.import_scene.gltf(filepath="source/hen.glb")
scene = bpy.context.scene
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
hen = next(o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == arm)
for o in list(bpy.data.objects):
    if o not in (arm, hen):
        bpy.data.objects.remove(o)
clips = {k: next(a for a in bpy.data.actions if a.name.startswith(n)) for k, n in CLIPS.items()}


def play(action, frame):
    if not arm.animation_data:
        arm.animation_data_create()
    for t in list(arm.animation_data.nla_tracks):
        arm.animation_data.nla_tracks.remove(t)
    arm.animation_data.action = action
    if action.slots:
        arm.animation_data.action_slot = action.slots[0]
    scene.frame_set(int(frame), subframe=frame % 1)
    bpy.context.view_layer.update()


a, at = clips["walk"], []
for f in np.arange(a.frame_range[0], a.frame_range[1] + 0.01, 0.5):
    play(a, f)
    at.append([list(arm.matrix_world @ arm.pose.bones[b].head) for b in ("Foot.L", "Foot.R")])
at = np.array(at)
v = np.linalg.norm(np.diff(at[..., :2], axis=0), axis=-1) * scene.render.fps * 2
print("WALK", round(float(np.median(v[at[1:, :, 2] < at[..., 2].min(0) + 0.006])), 2), "m/s", {k: tuple(c.frame_range) for k, c in clips.items()})
play(clips["idle"], 0)
print("HEAD", (arm.matrix_world @ arm.pose.bones["Head"].head).to_tuple(2), "TAIL", (arm.matrix_world @ arm.pose.bones["Tail"].tail).to_tuple(2))

img = next(i for i in bpy.data.images if i.size[0] > 1)
w, h = img.size
rgb = (np.array(img.pixels[:], np.float32).reshape(h, w, -1)[::-1, :, 2::-1] * 255 + 0.5).astype(np.uint8)
print("PICTURE", w, h)
cv2.imwrite("animals/hen_albedo.jpg", cv2.resize(rgb, (1024, 1024), interpolation=cv2.INTER_AREA) if w > 1024 else rgb, [cv2.IMWRITE_JPEG_QUALITY, 92])

scene.render.engine, scene.cycles.samples, scene.render.film_transparent = "CYCLES", 4, True
scene.render.resolution_x = scene.render.resolution_y = 512
scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGBA"
eye = bpy.data.objects.new("eye", bpy.data.cameras.new("eye"))
scene.collection.objects.link(eye)
scene.camera = eye
eye.location = (4, 0, WIDE * 0.455)
eye.rotation_euler = Vector((-1, 0, 0)).to_track_quat("-Z", "Y").to_euler()
eye.data.type, eye.data.ortho_scale = "ORTHO", WIDE
scene.render.filepath = "/tmp/hen_side.png"
bpy.ops.render.render(write_still=True)
a = cv2.imread("/tmp/hen_side.png", cv2.IMREAD_UNCHANGED)[..., 3]
cv2.imwrite("animals/hen_shadow.png", cv2.resize(cv2.GaussianBlur(a, (0, 0), 7), (64, 64), interpolation=cv2.INTER_AREA))
bpy.data.objects.remove(eye)

arm.data.pose_position = "REST"
bpy.context.view_layer.update()
me = hen.data
tree = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
rng = np.random.default_rng(3)
d = rng.normal(size=(64, 3))
d /= np.linalg.norm(d, axis=1)[:, None]
open_ = np.zeros(len(me.vertices))
for v in me.vertices:
    q = d + np.array(v.normal) * 1.02
    q /= np.linalg.norm(q, axis=1)[:, None]
    open_[v.index] = np.mean([tree.ray_cast(v.co + v.normal * 0.0012, Vector(r), 0.16)[0] is None for r in q])
col = me.color_attributes.new("own", "BYTE_COLOR", "POINT")
c = np.ones((len(open_), 4))
c[:, :3] = np.clip(open_ / 0.95, 0, 1)[:, None]
col.data.foreach_set("color", c.ravel())
me.color_attributes.active_color = col
for level, part in LEVELS.items():
    q = hen.copy()
    q.data = me.copy()
    q.name = q.data.name = f"hen_{level}"
    scene.collection.objects.link(q)
    m = q.modifiers.new("less", "DECIMATE")
    m.ratio = part
    bpy.context.view_layer.objects.active = q
    q.modifiers.move(len(q.modifiers) - 1, 0)
    bpy.ops.object.modifier_apply(modifier="less")
    print(q.name, sum(len(p.vertices) - 2 for p in q.data.polygons), "triangles")
bpy.data.objects.remove(hen)
arm.data.pose_position = "POSE"
arm.animation_data.action = None
for t in list(arm.animation_data.nla_tracks):
    arm.animation_data.nla_tracks.remove(t)
for k, a in clips.items():
    track = arm.animation_data.nla_tracks.new()
    track.name = k
    track.strips.new(k, int(a.frame_range[0]), a).name = k
bpy.ops.export_scene.gltf(filepath="animals/hen.glb", export_format="GLB", export_image_format="NONE", export_animation_mode="NLA_TRACKS", export_tangents=False,
                          export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_skins=True, export_yup=True)
