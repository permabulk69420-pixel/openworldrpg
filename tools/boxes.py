"""What Bohdan left by the path past the glade, and the sword he lends you. From the root of the repo:

    python3 /home/claude/work/hh/bl.py - tools/boxes.py [boxes] [old] [seat]

`boxes` makes people/boxes.glb and its picture: two boxes for bar iron, one standing with its lid off and one tipped over. Its
front, where somebody would kneel to look in, is +Z. `old` makes combat/old.glb and its pictures out of the arming sword:
rusty, with notches in its edges and its tip gone. The bars themselves are in tools/things.py.
`seat` makes animals/seat.glb: a plank on two rounds of a trunk, by the birch across from the butcher's hen house.
"""

import math
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image

sys.path.insert(0, "tools")
import things as T  # noqa: E402

WOOD = "tools/cache/dl/surfaces/brown_planks_09_color.jpg"
# Where the planks of that picture lie, from its top, and how many metres it is wide.
PLANKS = [(36, 104), (112, 168), (178, 243), (252, 322), (332, 402), (412, 466)]
WIDE = 1.75
L, W, H, THICK = 0.62, 0.35, 0.29, 0.022


def start():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    T.sc = sc = bpy.context.scene
    sc.world = bpy.data.worlds.new("w")
    sc.render.engine, sc.cycles.device = "CYCLES", "CPU"
    return sc


def noise(n, scale, detail, low, high, rough=0.6):
    """A grey pattern in the space of the thing itself, from 0 to 1."""
    at, k, r = n.nodes.new("ShaderNodeTexCoord"), n.nodes.new("ShaderNodeTexNoise"), n.nodes.new("ShaderNodeMapRange")
    k.inputs["Scale"].default_value, k.inputs["Detail"].default_value, k.inputs["Roughness"].default_value = scale, detail, rough
    r.interpolation_type = "SMOOTHSTEP"
    r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = low, high
    n.links.new(at.outputs["Object"], k.inputs["Vector"])
    n.links.new(k.outputs[0], r.inputs["Value"])
    return r.outputs[0]


def mixed(n, by, a, b, how="MIX"):
    m = n.nodes.new("ShaderNodeMix")
    m.data_type, m.blend_type = "RGBA", how
    for socket, v in ((m.inputs[0], by), (m.inputs[6], a), (m.inputs[7], b)):
        if hasattr(v, "links"):
            n.links.new(v, socket)
        else:
            socket.default_value = (*v, 1) if isinstance(v, tuple) else v
    return m.outputs[2]


def wood():
    m = T.look("wood", WOOD)
    n, p = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    c = p.inputs["Base Color"].links[0].from_socket
    tone = n.nodes.new("ShaderNodeVertexColor")
    tone.layer_name = "tone"
    c = mixed(n, 1.0, c, tone.outputs[0], "MULTIPLY")
    # Black where iron has lain and hands have been, and damp from below.
    c = mixed(n, noise(n, 7, 4, 0.52, 0.74), c, (0.045, 0.034, 0.024))
    n.links.new(c, p.inputs["Base Color"])
    return m


def rusty(name, clean, brown, low, high):
    m = T.look(name, rough=0.8)
    n, p = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    c = mixed(n, noise(n, 28, 6, low, high), clean, brown)
    c = mixed(n, noise(n, 90, 3, 0.55, 0.8), c, tuple(v * 0.45 for v in brown))
    n.links.new(c, p.inputs["Base Color"])
    return m


def board(m, size, at, turn, rnd, tone=0.0, cut=0.0035):
    """A plank: `size` is along, across and through, `at` its middle, `turn` a matrix."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = Vector([a * b for a, b in zip(v.co, size)]) + Vector([rnd.uniform(-1, 1) * k for k in (0.002, 0.0012, 0.0006)])
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=cut, segments=1, affect="EDGES")
    uv, col = bm.loops.layers.uv.new("wood"), bm.loops.layers.color.new("tone")
    top, foot = rnd.choice(PLANKS)
    start_, t = rnd.random(), 0.80 + tone + rnd.uniform(-0.14, 0.14)
    hue = rnd.uniform(-0.03, 0.03)
    for f in bm.faces:
        n = [abs(c) for c in f.normal]
        for l in f.loops:
            x, y, z = l.vert.co
            y = y if n[1] < 0.8 else z + size[1] * 0.3
            if n[0] > 0.8:  # the end of it: the grain is short, and dark
                u, v = y * 0.15, z
            else:
                u, v = x, y
            v = min(max(v / max(size[1], 0.03) + 0.5, 0.02), 0.98)
            l[uv].uv = (start_ + u / WIDE, 1 - (top + (foot - top) * v) / 512)
            k = t * (0.55 if n[0] > 0.8 else 1)
            l[col] = (k * (1 + hue), k, k * (1 - hue), 1)
    me = bpy.data.meshes.new("board")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    o = bpy.data.objects.new("board", me)
    o.matrix_world = Matrix.Translation(at) @ turn.to_4x4()
    bpy.context.scene.collection.objects.link(o)
    return o


X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


def lying(along, through):
    a, t = Vector(along).normalized(), Vector(through).normalized()
    return Matrix((a, t.cross(a), t)).transposed()


def iron_box(rnd, wood_, iron, rope, seed):
    """One of them, standing on its feet with nothing in it and no lid. Two boards to a side."""
    out = []
    for s in (-1, 1):
        for k in range(2):
            z = 0.028 + (H - 0.028) * (k + 0.5) / 2
            out.append(board(wood_, (L, (H - 0.028) / 2 - 0.003, THICK), (0, s * (W - THICK) / 2, z), lying(X, Y * s), rnd))
            out.append(board(wood_, (W - THICK * 2 - 0.001, (H - 0.028) / 2 - 0.003, THICK), (s * (L - THICK) / 2 - s * 0.012, 0, z), lying(Y, X * s), rnd))
    for k in range(3):
        out.append(board(wood_, (L - 0.03, (W - THICK * 2) / 3 - 0.002, 0.018), (0, (k - 1) * (W - THICK * 2) / 3, 0.040), lying(X, Z), rnd, -0.12))
    for s in (-1, 1):
        out.append(board(wood_, (W + 0.012, 0.05, 0.028), (s * L * 0.32, 0, 0.014), lying(Y, Z), rnd, -0.1, 0.005))
    # Flat iron round it twice, nailed on, and a loop of rope through each end.
    for x in (-L * 0.32, L * 0.32):
        for s in (-1, 1):
            out.append(board(iron, (H + 0.004, 0.030, 0.0032), (x, s * (W / 2 + 0.0012), H / 2 + 0.002), lying(Z, Y * s), rnd, 0, 0.0008))
            for z in (0.055, 0.15, 0.245):
                out.append(T.lathe("nail", [(0.0062, 0), (0.0050, 0.0022), (0, 0.0036)], iron, 6))
                out[-1].matrix_world = Matrix.Translation((x + rnd.uniform(-0.003, 0.003), s * (W / 2 + 0.0026), z)) @ (Y * s).to_track_quat("Z", "Y").to_matrix().to_4x4()
    for s in (-1, 1):
        q = [(s * (L / 2 - 0.02), -0.075, 0.205), (s * (L / 2 + 0.012), -0.074, 0.206), (s * (L / 2 + 0.024), -0.060, 0.180), (s * (L / 2 + 0.026), -0.030, 0.140), (s * (L / 2 + 0.025), 0, 0.128),
             (s * (L / 2 + 0.026), 0.030, 0.140), (s * (L / 2 + 0.024), 0.060, 0.180), (s * (L / 2 + 0.012), 0.074, 0.206), (s * (L / 2 - 0.02), 0.075, 0.205)]
        out.append(T.tube("rope", q, 0.0072, rope, fine=1))
    return out


def lid(rnd, wood_):
    out = [board(wood_, (L + 0.01, (W + 0.01) / 2 - 0.002, 0.020), (0, s * (W + 0.01) / 4, 0), lying(X, Z), rnd, 0.04) for s in (-1, 1)]
    return out + [board(wood_, (W - THICK * 2 - 0.02, 0.045, 0.020), (s * L * 0.30, 0, -0.020), lying(Y, Z), rnd, -0.08) for s in (-1, 1)]


def put(obs, m):
    for o in obs:
        o.matrix_world = m @ o.matrix_world


def baked(o, im, size, kind, samples=4, **how):
    im = bpy.data.images.new(im, size, size, float_buffer=True)
    im.colorspace_settings.name = "Linear Rec.709"
    for s in o.material_slots:
        t = s.material.node_tree.nodes
        k = t.get("onto") or t.new("ShaderNodeTexImage")
        k.name, k.image = "onto", im
        for q in t:
            q.select = False
        k.select, t.active = True, k
    bpy.context.scene.cycles.samples = samples
    bpy.ops.object.bake(type=kind, margin=6, use_clear=True, **how)
    return np.array(im.pixels[:], np.float32).reshape(size, size, 4)[::-1, :, :3]


def joined(obs, name):
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o.name = o.data.name = name
    return o


def unwrapped(o, margin, angle=66):
    """A new sheet for the whole of it, beside what it has."""
    old = [l.name for l in o.data.uv_layers]
    o.data.uv_layers.new(name="paint")
    o.data.uv_layers.active = o.data.uv_layers["paint"]
    if old:
        o.data.uv_layers[old[0]].active_render = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")


def saved(o, path, **how):
    for l in list(o.data.color_attributes):
        o.data.color_attributes.remove(l)
    o.data.materials.clear()
    o.data.materials.append(bpy.data.materials.new("thing"))
    o.data.calc_loop_triangles()
    print("MODEL", path, len(o.data.loop_triangles), [round(v, 3) for v in o.dimensions], flush=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_image_format="NONE", export_tangents=False, export_yup=True, export_apply=True)


def srgb(a):
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.maximum(a, 1e-6) ** (1 / 2.4) - 0.055)


def picture(a, path, quality=92):
    Image.fromarray((a.clip(0, 1) * 255 + 0.5).astype(np.uint8)).save(path, quality=quality)


def boxes():
    sc = start()
    rnd = random.Random(7)
    wood_, iron = wood(), rusty("iron", (0.060, 0.054, 0.050), (0.19, 0.085, 0.035), 0.45, 0.62)
    rope = T.mottled("rope", (0.30, 0.21, 0.115), (0.17, 0.115, 0.06), 160, 0.9)
    # In Blender +Z is up and the front is -Y.
    a = iron_box(rnd, wood_, iron, rope, 1)
    put(a, Matrix.Rotation(math.radians(-6), 4, "Z"))
    la = lid(rnd, wood_)  # leaning on the back of it
    put(la, Matrix.Translation((0.05, W / 2 + 0.115, 0.158)) @ Matrix.Rotation(math.radians(7), 4, "Z") @ Matrix.Rotation(math.radians(66), 4, "X"))
    b = iron_box(rnd, wood_, iron, rope, 2)
    # On its long side, with its mouth to the front.
    put(b, Matrix.Translation((0.80, -0.02, 0)) @ Matrix.Rotation(math.radians(24), 4, "Z") @ Matrix.Translation((0, H / 2, W / 2 + 0.004)) @ Matrix.Rotation(math.radians(90), 4, "X"))
    lb = lid(rnd, wood_)
    put(lb, Matrix.Translation((1.34, -0.52, 0.045)) @ Matrix.Rotation(math.radians(-38), 4, "Z") @ Matrix.Rotation(math.radians(3), 4, "Y"))
    o = joined(a + la + b + lb, "boxes")
    unwrapped(o, 0.0022)
    ground = bpy.data.meshes.new("ground")
    ground.from_pydata([(-4, -4, 0), (4, -4, 0), (4, 4, 0), (-4, 4, 0)], [], [(0, 1, 2, 3)])
    sc.collection.objects.link(bpy.data.objects.new("ground", ground))
    size = 1024
    c = baked(o, "colour", size, "DIFFUSE", 4, pass_filter={"COLOR"})
    sc.world.light_settings.distance = 0.6
    ao = baked(o, "ao", size, "AO", 160)
    picture(srgb(c * (0.22 + 0.78 * ao)), "people/boxes_albedo.jpg")
    for l in [l.name for l in o.data.uv_layers if l.name != "paint"]:
        o.data.uv_layers.remove(o.data.uv_layers[l])
    saved(o, "people/boxes.glb")


def seat():
    sc = start()
    rnd = random.Random(31)
    wood_ = wood()
    bark = T.mottled("bark", (0.150, 0.118, 0.088), (0.062, 0.048, 0.036), 16, 0.95)
    out = [board(wood_, (1.50, 0.295, 0.052), (0, 0, 0.432), lying(X + Z * 0.012, Z), rnd, -0.10, 0.010)]
    for s in (-1, 1):
        # Two rounds, not quite alike, sawn off flat: rings of the tree at the top, bark outside.
        r, h = 0.165 + 0.012 * s, 0.405 - 0.009 * s
        rings = []
        for z, k in ((-0.08, 1.06), (0.03, 1.03), (0.20, 0.98), (h - 0.012, 1.0), (h, 0.96)):
            rings.append([(s * 0.50 + math.cos(a) * r * k * (1 + 0.045 * math.sin(a * 3 + s) + 0.03 * math.sin(a * 7)), math.sin(a) * r * k * (1 + 0.04 * math.cos(a * 4 + s)), z) for a in [i / 14 * math.tau for i in range(14)]])
        out.append(T.loft("round", rings, bark, 40))
    o = joined(out, "seat")
    unwrapped(o, 0.004)
    ground = bpy.data.meshes.new("ground")
    ground.from_pydata([(-4, -4, 0), (4, -4, 0), (4, 4, 0), (-4, 4, 0)], [], [(0, 1, 2, 3)])
    sc.collection.objects.link(bpy.data.objects.new("ground", ground))
    c = baked(o, "colour", 512, "DIFFUSE", 4, pass_filter={"COLOR"})
    sc.world.light_settings.distance = 0.5
    ao = baked(o, "ao", 512, "AO", 128)
    picture(srgb(c * (0.25 + 0.75 * ao)), "animals/seat_albedo.jpg")
    for l in [l.name for l in o.data.uv_layers if l.name != "paint"]:
        o.data.uv_layers.remove(o.data.uv_layers[l])
    saved(o, "animals/seat.glb")


def old():
    start()
    rnd = random.Random(23)
    bpy.ops.import_scene.gltf(filepath="combat/arming.glb")
    o = joined([o for o in bpy.data.objects if o.type == "MESH"], "old")
    for x in [x for x in bpy.data.objects if x != o]:
        bpy.data.objects.remove(x)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    seam = lambda at, n, drop=False: bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=at, plane_no=n, clear_outer=drop)
    metal = bm.loops.layers.uv.get(o.data.uv_layers[1].name)
    # Its tip broke off long ago, and has been filed over.
    cut = seam((0, 0, 0.862), Vector((0.42, 0, 1)).normalized(), True)
    rim = [e for e in cut["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    for f in bmesh.ops.holes_fill(bm, edges=rim, sides=0)["faces"]:
        for l in f.loops:
            l[metal].uv = (1, 1 - 0.8)
    # Notches: a cut across the blade each side of one, and the edge between them pushed in.
    for k in range(13):
        z, side, deep, wide = 0.17 + 0.66 * (k + rnd.uniform(0.1, 0.9)) / 13, rnd.choice((-1, 1)), rnd.uniform(0.0016, 0.0046), rnd.uniform(0.003, 0.008)
        for d in (-wide, 0, wide):
            seam((0, 0, z + d), Vector((0, 0, 1)))
        near = [v for v in bm.verts if abs(v.co.z - z) < 1e-4 and v.co.x * side > 0]
        out = max(v.co.x * side for v in near)
        for v in near:
            if v.co.x * side > out - 0.0025:
                v.co.x -= side * deep
    bm.to_mesh(o.data)
    bm.free()
    m = o.modifiers.new("d", "DECIMATE")
    m.ratio = 0.42
    bpy.ops.object.modifier_apply(modifier="d")
    unwrapped(o, 0.004)
    arms = T.look("arms", "combat/arms_albedo.jpg")
    n, p = arms.node_tree, arms.node_tree.nodes["Principled BSDF"]
    was = p.inputs["Base Color"].links[0].from_socket
    uv = n.nodes.new("ShaderNodeUVMap")
    uv.uv_map = o.data.uv_layers[0].name
    n.links.new(uv.outputs[0], was.node.inputs[0])
    which = n.nodes.new("ShaderNodeUVMap")
    which.uv_map = o.data.uv_layers[1].name
    split = n.nodes.new("ShaderNodeSeparateXYZ")
    n.links.new(which.outputs[0], split.inputs[0])
    times = lambda a, b: (lambda q: (n.links.new(a, q.inputs[0]), n.links.new(b, q.inputs[1]), setattr(q, "operation", "MULTIPLY"), q.outputs[0])[-1])(n.nodes.new("ShaderNodeMath"))
    patches, pits = noise(n, 11, 8, 0.44, 0.60, 0.68), noise(n, 70, 4, 0.52, 0.70)
    rust = times(patches, split.outputs[0])
    c = mixed(n, 0.45, was, (0.16, 0.145, 0.125))  # dull all over
    c = mixed(n, rust, c, mixed(n, noise(n, 34, 5, 0.38, 0.66), (0.24, 0.092, 0.030), (0.085, 0.036, 0.018)))
    c = mixed(n, times(pits, split.outputs[0]), c, (0.035, 0.022, 0.016))
    n.links.new(c, p.inputs["Base Color"])
    rough = n.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = 0.46, 0.96
    n.links.new(rust, rough.inputs["Value"])
    n.links.new(rough.outputs[0], p.inputs["Roughness"])
    bump = n.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value, bump.inputs["Strength"].default_value = 0.0009, 0.8
    add = n.nodes.new("ShaderNodeMath")
    add.operation = "SUBTRACT"
    n.links.new(rust, add.inputs[0])
    n.links.new(pits, add.inputs[1])
    n.links.new(add.outputs[0], bump.inputs["Height"])
    n.links.new(bump.outputs[0], p.inputs["Normal"])
    o.data.materials.clear()
    o.data.materials.append(arms)
    size = 1024
    colour = baked(o, "colour", size, "DIFFUSE", 4, pass_filter={"COLOR"})
    rough_ = baked(o, "rough", size, "ROUGHNESS", 4)
    relief = baked(o, "relief", size, "NORMAL", 4, normal_space="TANGENT")
    picture(srgb(colour), "combat/old_albedo.jpg")
    picture(np.dstack([relief[..., 0], relief[..., 1], rough_[..., 0]]), "combat/old_surface.jpg", 95)
    # First the new sheet and then what is metal, as the arming sword has it.
    a, b = o.data.uv_layers[0], o.data.uv_layers["paint"]
    for q, r in zip(a.data, b.data):
        q.uv = r.uv
    o.data.uv_layers.remove(o.data.uv_layers["paint"])
    saved(o, "combat/old.glb")


if __name__ == "__main__":
    want = sys.argv[1:] or ["boxes", "old", "seat"]
    if "boxes" in want:
        boxes()
    if "old" in want:
        old()
    if "seat" in want:
        seat()
