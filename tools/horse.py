"""Makes the horse ready for the game, out of the model on the `horse` branch: lighter bodies for further off, the saddle and
bridle as a piece of their own, and his shadow from the side. The colour of a corner says how much light his own body leaves
there: red with the saddle on, green without it. Writes animals/horse.glb and horse_shadow.png.

python3 /home/claude/work/hh/bl.py - tools/horse.py      from source/courser.glb
"""

import bpy
import cv2
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

LEVELS = {"LOD0": (1.0, 1.0), "LOD1": (0.26, 0.24), "LOD2": (0.05, 0.05)}  # what is left of the horse, and of what he wears
CLIPS = ("idle", "graze", "walk", "trot", "canter", "gallop")

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps = 50  # so that every gait is a whole number of frames long
bpy.ops.import_scene.gltf(filepath="source/courser.glb")
scene = bpy.context.scene
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
skins = [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == arm]
for o in list(bpy.data.objects):
    if o != arm and o not in skins:
        bpy.data.objects.remove(o)
clips = {a.name.lower(): a for a in list(bpy.data.actions)}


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


def speed(name):
    """How fast the ground goes by under the hooves that stand on it."""
    a, at = clips[name], []
    f0, f1 = a.frame_range
    for f in np.arange(f0, f1 + 0.01, 0.5):
        play(a, f)
        at.append([list(arm.matrix_world @ arm.pose.bones[b].tail) for b in ("HoofL", "HoofR", "FootL", "FootR")])
    at = np.array(at)
    v = np.linalg.norm(np.diff(at[..., :2], axis=0), axis=-1) * scene.render.fps * 2
    low = at[1:, :, 2] < at[..., 2].min(0) + 0.03
    return round(float(np.median(v[low])), 2)


print("GAITS", {k: speed(k) for k in ("walk", "trot", "canter", "gallop")}, "LONG", {k: tuple(clips[k].frame_range) for k in CLIPS})

# --- his shadow ---------------------------------------------------------------------------------
play(clips["idle"], 0)
scene.render.engine, scene.cycles.samples, scene.render.film_transparent = "CYCLES", 4, True
scene.render.resolution_x = scene.render.resolution_y = 512
scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGBA"
eye = bpy.data.objects.new("eye", bpy.data.cameras.new("eye"))
scene.collection.objects.link(eye)
scene.camera = eye
eye.location = (8, 0, 1.45)
eye.rotation_euler = Vector((-1, 0, 0)).to_track_quat("-Z", "Y").to_euler()
eye.data.type, eye.data.ortho_scale = "ORTHO", 3.2
scene.render.filepath = "/tmp/horse_side.png"
for o in skins:
    o.hide_render = o.name.split(".")[0] != "Bay"
bpy.ops.render.render(write_still=True)
a = cv2.imread("/tmp/horse_side.png", cv2.IMREAD_UNCHANGED)[..., 3]
cv2.imwrite("animals/horse_shadow.png", cv2.resize(cv2.GaussianBlur(a, (0, 0), 6), (128, 128), interpolation=cv2.INTER_AREA))
bpy.data.objects.remove(eye)

# --- bodies for near and far ----------------------------------------------------------------------
arm.data.pose_position = "REST"
bpy.context.view_layer.update()
bay = next(o for o in skins if o.name.split(".")[0] == "Bay")
worn = [o for o in skins if o != bay]


def bare(o):
    """How open each corner is to the sky and to its sides, with nothing on his back."""
    me = o.data
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
    rng = np.random.default_rng(3)
    d = rng.normal(size=(56, 3))
    d /= np.linalg.norm(d, axis=1)[:, None]
    out = np.zeros(len(me.vertices))
    for v in me.vertices:
        n = np.array(v.normal)
        w = d + n * 1.02
        w /= np.linalg.norm(w, axis=1)[:, None]
        at = v.co + v.normal * 0.004
        out[v.index] = np.mean([tree.ray_cast(at, Vector(q), 1.1)[0] is None for q in w])
    return out


open_ = bare(bay)
col = bay.data.color_attributes[0]
of = np.zeros(len(col.data), int) if col.domain == "CORNER" else np.arange(len(col.data))
if col.domain == "CORNER":
    bay.data.loops.foreach_get("vertex_index", of)
was = np.zeros(len(col.data) * 4)
col.data.foreach_get("color", was)
was = was.reshape(-1, 4)
print("LIGHT with the saddle", np.percentile(was[:, 0], [5, 50, 95]).round(2), "without", np.percentile(open_, [5, 50, 95]).round(2), "alike in", was[:3].round(2).tolist())
was[:, 1] = np.maximum(np.clip(open_[of] / 0.95, 0, 1), was[:, 0])
col.data.foreach_set("color", was.ravel())
bpy.ops.object.select_all(action="DESELECT")
for o in worn:
    o.hide_render = False
    o.select_set(True)
bpy.context.view_layer.objects.active = worn[0]
bpy.ops.object.join()
tack = worn[0]
for i, (name, o) in enumerate((("horse", bay), ("tack", tack))):
    for level, parts in LEVELS.items():
        q = o.copy()
        q.data = o.data.copy()
        q.name = q.data.name = f"{name}_{level}"
        scene.collection.objects.link(q)
        if parts[i] < 1:
            d = q.modifiers.new("less", "DECIMATE")
            d.ratio = parts[i]
            bpy.context.view_layer.objects.active = q
            q.modifiers.move(len(q.modifiers) - 1, 0)
            bpy.ops.object.modifier_apply(modifier="less")
        print(q.name, sum(len(p.vertices) - 2 for p in q.data.polygons), "triangles")
for o in (bay, tack):
    bpy.data.objects.remove(o)
arm.data.pose_position = "POSE"
arm.animation_data.action = None
for n in CLIPS:
    track = arm.animation_data.nla_tracks.new()
    track.name = n
    strip = track.strips.new(n, int(clips[n].frame_range[0]), clips[n])
    strip.name = n
bpy.ops.export_scene.gltf(filepath="animals/horse.glb", export_format="GLB", export_image_format="NONE", export_animation_mode="NLA_TRACKS", export_tangents=False,
                          export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_skins=True, export_yup=True)
