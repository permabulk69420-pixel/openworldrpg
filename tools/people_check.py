"""Looks at an exported person the way the game will: imports people/<name>.glb, gives it its textures,
and renders it in daylight from a player's eye height.

  bl.py - tools/people_check.py <name> <sheet> [...]
  sheets: face body clips:<clip>[:n] lod hands:<clip>"""
import os, sys, math
import numpy as np, bpy
from mathutils import Vector
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PEOPLE = os.path.join(ROOT, "people")
SHOTS = os.environ.get("PEOPLE_SHOTS", "/home/claude/work/rpg/folk")


def setup(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    bpy.ops.import_scene.gltf(filepath=os.path.join(PEOPLE, name + ".glb"))
    sc = bpy.context.scene
    sc.render.fps = 30
    arm = next(o for o in sc.objects if o.type == "ARMATURE")
    objs = {o.name: o for o in sc.objects if o.type == "MESH"}
    for o in list(objs.values()):
        if not o.name.startswith(name):
            bpy.data.objects.remove(o)
    objs = {o.name: o for o in sc.objects if o.type == "MESH"}
    for m in bpy.data.materials:
        hair = m.name.endswith("_hair")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Roughness"].default_value = 0.72
        bsdf.inputs["Specular IOR Level"].default_value = 0.25
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.join(PEOPLE, m.name + (".png" if hair else "_albedo.jpg")))
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if not hair:
            nimg = nt.nodes.new("ShaderNodeTexImage")
            nimg.image = bpy.data.images.load(os.path.join(PEOPLE, name + "_normal.jpg"))
            nimg.image.colorspace_settings.name = "Non-Color"
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(nimg.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        # cull back faces, as the game does
        geo = nt.nodes.new("ShaderNodeNewGeometry")     # (hair is drawn from both sides there)
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        vis = nt.nodes.new("ShaderNodeMath")
        vis.operation = "SUBTRACT"
        vis.inputs[0].default_value = 1
        if not hair:
            nt.links.new(geo.outputs["Backfacing"], vis.inputs[1])
        else:
            vis.inputs[1].default_value = 0
        fac = vis.outputs[0]
        if hair:
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            nt.links.new(fac, mul.inputs[0])
            nt.links.new(tex.outputs["Alpha"], mul.inputs[1])
            fac = mul.outputs[0]
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(fac, mix.inputs["Fac"])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(bsdf.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
    w = bpy.data.worlds.new("sky")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.42, 0.52, 0.70, 1)
    bg.inputs["Strength"].default_value = 0.85
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.6
    sun.data.color = (1.0, 0.82, 0.60)
    sun.data.angle = math.radians(3)
    sun.rotation_euler = (math.radians(70), 0, math.radians(-42))
    sc.collection.objects.link(sun)
    gm = bpy.data.meshes.new("g")
    gm.from_pydata([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [], [(0, 1, 2, 3)])
    ground = bpy.data.objects.new("ground", gm)
    mat = bpy.data.materials.new("earth")
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.13, 0.105, 0.07, 1)
    gm.materials.append(mat)
    sc.collection.objects.link(ground)
    back = bpy.data.materials.new("wall")
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 14
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.transparent_max_bounces = 32
    sc.view_settings.view_transform = "Standard"
    for k in ("_LOD1",):
        if name + k in objs:
            objs[name + k].hide_render = True
    return sc, arm, cam, objs


def pose(sc, arm, clip, frac):
    if clip is None:
        arm.animation_data_clear()
        for pb in arm.pose.bones:
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.location = (0, 0, 0)
        return
    act = next(a for a in bpy.data.actions if a.name == clip or a.name.startswith(clip + "_"))
    if not arm.animation_data:
        arm.animation_data_create()
    for t in list(arm.animation_data.nla_tracks):
        arm.animation_data.nla_tracks.remove(t)
    arm.animation_data.action = act
    if act.slots:
        arm.animation_data.action_slot = act.slots[0]
    a, b = act.frame_range
    sc.frame_set(int(round(a + (b - a) * frac)))


def look(sc, cam, eye, target, lens, w, h, path):
    cam.location = eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 36
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return Image.open(path).convert("RGB")


def orbit(dist, ang, height):
    a = math.radians(ang)
    return (dist * math.sin(a), -dist * math.cos(a), height)


def sheet(tiles, path, cols):
    w, h = tiles[0][1].size
    out = Image.new("RGB", (w * cols, h * ((len(tiles) + cols - 1) // cols)))
    for i, (label, im) in enumerate(tiles):
        out.paste(im, ((i % cols) * w, (i // cols) * h))
        ImageDraw.Draw(out).text(((i % cols) * w + 6, (i // cols) * h + 4), label, fill=(255, 255, 255))
    out.save(path, quality=92)
    print("wrote", path)


def bone_at(arm, name):
    bpy.context.view_layer.update()
    return arm.matrix_world @ arm.pose.bones[name].head


def main():
    args = sys.argv[1:]
    name = args[0]
    sc, arm, cam, objs = setup(name)
    tmp = os.path.join(SHOTS, "_tmp_%s.png" % name)
    for what in args[1:]:
        part = what.split(":")
        first = [a.name for a in bpy.data.actions]
        clip = part[1] if len(part) > 1 else next((c for c in first if c.startswith("idle")), first[0])
        tiles = []
        def block(x0, x1, y0, y1, z0, z1, colour=(0.09, 0.055, 0.03)):
            am = bpy.data.meshes.new("block")
            vs = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
            am.from_pydata(vs, [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
            m = bpy.data.materials.new("block")
            m.use_nodes = True
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*colour, 1)
            am.materials.append(m)
            sc.collection.objects.link(bpy.data.objects.new("block", am))
        if not any(o.name.startswith("block") for o in sc.objects):
            if clip == "work":                          # a stand-in anvil: face 0.82 high, centre 0.55 ahead
                block(-0.22, 0.22, -0.64, -0.46, 0.0, 0.82, (0.04, 0.04, 0.045))
            elif clip in ("wipe", "lean"):              # the counter: top 1.05, near edge 0.45 ahead
                block(-0.7, 0.7, -0.85, -0.45, 0.975, 1.05)
            elif clip in ("drink", "talk", "eat", "listen", "doze", "warm"):
                block(-0.3, 0.3, -0.17, 0.17, 0.41, 0.46)                   # the seat
                for x in (-0.26, 0.22):
                    for y in (-0.14, 0.10):
                        block(x, x + 0.04, y, y + 0.04, 0.0, 0.41)
                if clip not in ("doze", "warm"):        # the table: top 0.75, its edge 0.28 ahead of the origin
                    block(-0.6, 0.6, -1.0, -0.28, 0.71, 0.75)
        if part[0] == "at":                          # named moments: at:clip:t1,t2,...
            for ang in (35, 90):
                for t in part[2].split(","):
                    act = next(a for a in bpy.data.actions if a.name.startswith(clip))
                    a0, a1 = act.frame_range
                    pose(sc, arm, clip, float(t) * 30 / (a1 - a0))
                    tiles.append(("%s %ss" % (clip, t), look(sc, cam, orbit(2.9, ang, 1.65), (0, -0.2, 0.95), 55, 360, 520, tmp)))
            sheet(tiles, os.path.join(SHOTS, "%s_%s.jpg" % (name, clip)), len(part[2].split(",")))
        elif part[0] == "blink":
            sys.path.insert(0, os.path.join(ROOT, "tools"))
            import people_anim
            act = next(a for a in bpy.data.actions if a.name.startswith(clip))
            dur = (act.frame_range[1] - act.frame_range[0]) / 30
            b = people_anim.blink_times(dur)[0]
            for t in (b - 0.3, b - 0.035, b):
                pose(sc, arm, clip, t / dur)
                h = bone_at(arm, "head")
                e = Vector(orbit(0.6, 12, 1.65)) + Vector((h.x, h.y, 0))
                tiles.append(("%.2f" % t, look(sc, cam, e, (h.x, h.y, h.z + 0.045), 130, 480, 420, tmp)))
            sheet(tiles, os.path.join(SHOTS, "%s_blink.jpg" % name), 3)
        elif part[0] == "face":
            pose(sc, arm, clip, 0.02)
            h = bone_at(arm, "head")
            for ang in (0, 38, 85):
                e = Vector(orbit(1.0, ang, 1.65)) + Vector((h.x, h.y, 0))
                tiles.append(("%d" % ang, look(sc, cam, e, (h.x, h.y, h.z + 0.055), 135, 480, 560, tmp)))
            sheet(tiles, os.path.join(SHOTS, "%s_face.jpg" % name), 3)
        elif part[0] == "neck":                      # collar and scarf from 2 m, as the player sees them
            pose(sc, arm, clip, 0.02)
            h = bone_at(arm, "neck_01")
            for ang in (-30, 0, 30):
                tiles.append(("%d" % ang, look(sc, cam, orbit(2.0, ang, 1.65), (h.x, h.y, h.z + 0.02), 190, 480, 480, tmp)))
            sheet(tiles, os.path.join(SHOTS, "%s_neck.jpg" % name), 3)
        elif part[0] == "body":
            pose(sc, arm, clip, 0.02)
            for ang in (0, 40, 90, 180):
                tiles.append(("%d" % ang, look(sc, cam, orbit(2.6, ang, 1.65), (0, 0, 0.92), 62, 400, 700, tmp)))
            sheet(tiles, os.path.join(SHOTS, "%s_body.jpg" % name), 4)
        elif part[0] == "clips":
            n = int(part[2]) if len(part) > 2 else 4
            for ang in (25, 90):
                for i in range(n):
                    pose(sc, arm, clip, i / n if n > 1 else 0)
                    tiles.append(("%s %d/%d" % (clip, i, n),
                                  look(sc, cam, orbit(3.0, ang, 1.65), (0, -0.15, 0.95), 55, 360, 500, tmp)))
            sheet(tiles, os.path.join(SHOTS, "%s_%s.jpg" % (name, clip)), n)
        elif part[0] == "hands":
            pose(sc, arm, clip, 0.02)
            for s in ("r", "l"):
                h = bone_at(arm, "middle_01_" + s)
                for off in ((0, -0.55, 0.3), (-0.5 if s == "r" else 0.5, -0.2, 0.25), (0.45 if s == "r" else -0.45, -0.35, 0.2)):
                    tiles.append((s, look(sc, cam, h + Vector(off), h, 110, 400, 400, tmp)))
            sheet(tiles, os.path.join(SHOTS, "%s_hands_%s.jpg" % (name, clip)), 3)
        elif part[0] == "view":                      # view:clip:bone:dist:angles:tag -- round one bone
            pose(sc, arm, clip, 0.02)
            h = bone_at(arm, part[2])
            d = float(part[3])
            for ang in part[4].split(","):
                e = Vector(orbit(d, float(ang), d * 0.25)) + Vector((h.x, h.y, h.z))
                tiles.append((ang, look(sc, cam, e, h + Vector((0, 0, 0.04 if part[2] == "head" else 0)),
                                        float(part[6]) if len(part) > 6 else 90, 600, 600, tmp)))
            sheet(tiles, os.path.join(SHOTS, "%s_%s.jpg" % (name, part[5])), len(tiles))
        elif part[0] == "lod":
            pose(sc, arm, clip, 0.02)
            for k in ("_LOD0", "_LOD1"):
                for kk, o in objs.items():
                    o.hide_render = kk != name + k
                for d in (3, 9):
                    tiles.append(("%s %dm" % (k, d), look(sc, cam, orbit(d, 25, 1.65), (0, 0, 0.92), 62 if d == 3 else 180, 400, 700, tmp)))
            sheet(tiles, os.path.join(SHOTS, "%s_lod.jpg" % name), 4)
    os.remove(tmp)


if __name__ == "__main__":
    main()
