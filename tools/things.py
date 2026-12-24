"""Things small enough to carry. From the repo root:

    python3 /home/claude/work/hh/bl.py - tools/things.py [models] [renders] [name ...]

`models` makes things/<name>.glb and their paint, things/things_albedo.jpg, a quarter of it each. `renders` takes a picture
of each one, with its depth, normals and colours, for tools/book_art.py to make its pen drawing from (tools/cache/book). The
bow, arrows and sword come from combat/. Every model has its middle where the hand holds it, with y to the thumb's side.
"""

import math
import os
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image

sys.path.insert(0, "tools")
import goods  # noqa: E402
import timber  # noqa: E402
from timber import Builder  # noqa: E402

KEEP, OUT = Path("tools/cache/book"), Path("things")
TILES = dict(food=20 + 1, beam=2, iron=11)  # which square of art/town_paint.webp
TAU = math.tau
sc = bpy.context.scene


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)


def look(name, img=None, col=(0.5, 0.5, 0.5), rough=0.7, metal=0.0, normal=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, p = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value, p.inputs["Metallic"].default_value, p.inputs["Base Color"].default_value = rough, metal, (*col, 1)
    if img:
        t = n.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.abspath(img), check_existing=True)
        n.links.new(t.outputs[0], p.inputs["Base Color"])
    if normal:
        t, k = n.nodes.new("ShaderNodeTexImage"), n.nodes.new("ShaderNodeNormalMap")
        t.image = bpy.data.images.load(os.path.abspath(normal), check_existing=True)
        t.image.colorspace_settings.name = "Non-Color"
        n.links.new(t.outputs[0], k.inputs["Color"])
        n.links.new(k.outputs[0], p.inputs["Normal"])
    return m


def square(layer):
    f = KEEP / f"layer_{layer}.jpg"
    if not f.exists():
        Image.MAX_IMAGE_PIXELS = None
        i = TILES[layer]
        Image.open("art/town_paint.webp").convert("RGB").crop((i % 4 * 2048, i // 4 * 2048, i % 4 * 2048 + 2048, i // 4 * 2048 + 2048)).save(f, quality=93)
    return f


def built(f, smooth=1):
    """Something made with the town's own builder."""
    b = Builder(0, 5)
    f(b)
    o = timber.make_object("thing", b.faces, 0.0)
    if o.name not in sc.collection.all_objects:
        sc.collection.objects.link(o)
    for s in o.material_slots:
        s.material = look("of_" + s.material.name, square(s.material.name.split(".")[0]), rough=0.8)
    return smoothed([o], smooth)


def smoothed(obs, levels):
    for o in obs:
        if o.type == "MESH":
            o.modifiers.new("w", "WELD").merge_threshold = 0.0004
            q = o.modifiers.new("q", "SUBSURF")
            q.levels = q.render_levels = levels
            for p in o.data.polygons:
                p.use_smooth = True
    return obs


def mesh(name, v, f, m):
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    return o


def lathe(name, prof, m, n):
    v = [(r * math.cos(TAU * k / n), r * math.sin(TAU * k / n), z) for r, z in prof for k in range(n)]
    return mesh(name, v, [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(prof) - 1) for k in range(n)], m)


def tube(name, pts, r, m, close=False, fine=1):
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.use_fill_caps = "3D", r, fine, True
    s = c.splines.new("POLY")
    s.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        s.points[i].co, s.points[i].radius = (*p[:3], 1), p[3] if len(p) > 3 else 1
    s.use_cyclic_u = close
    c.materials.append(m)
    o = bpy.data.objects.new(name, c)
    sc.collection.objects.link(o)
    return o


def ours(name, rough):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f"combat/{name}.glb")
    m = look(name, f"combat/{name}_albedo.jpg", rough=rough, normal=f"combat/{name}_normal.jpg")
    obs = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    for o in obs:
        for s in o.material_slots:
            s.material = m
    return obs


# ---- what there is


def apples(fine):
    if not fine:  # one of them, for the hand
        return built(lambda b: goods.apple(b, 0, -0.036, 0, 0.040, 0.45), 2)
    return built(lambda b: [goods.apple(b, *a) for a in ((-0.045, 0, 0, 0.04, 0.3), (0.042, 0, -0.012, 0.042, 0.6), (0.0, 0, 0.062, 0.038, 0.45))], 2)


def loaf(fine):
    """Rye, long and low. Along y it is held across the middle."""
    r = 0.062
    obs = built(lambda b: goods.blob(b, (0, 0, 0), r * 1.45, r * 0.72, r * (1 if fine else 0.645), "food", 20, 12, 0.04, flat=0.55, patch="crust", power=0.8, freq=16, tone=0.5), 2 if fine else 1)
    if not fine:
        # Its length up along the fist, a broad side to the palm.
        obs[0].matrix_world = Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Y") @ obs[0].matrix_world
    return obs


def flask(fine):
    """Green forest glass with a cork, tied down with twine."""
    n = 40 if fine else 22
    glass, cork, twine = look("glass", col=(0.05, 0.12, 0.07), rough=0.08), look("cork", col=(0.34, 0.2, 0.1)), look("twine", col=(0.42, 0.30, 0.16))
    low = -0.028
    prof = [(0, 0), (0.024, 0), (0.034, 0.003), (0.0395, 0.012), (0.041, 0.024), (0.0385, 0.038), (0.031, 0.051), (0.021, 0.061), (0.0140, 0.069), (0.0115, 0.078), (0.0110, 0.094), (0.0150, 0.097), (0.0152, 0.102), (0.0115, 0.104), (0, 0.104)]
    o = [lathe("flask", [(r, z + low) for r, z in prof], glass, n), lathe("cork", [(0, 0.1 + low), (0.0098, 0.1 + low), (0.0108, 0.117 + low), (0.0095, 0.1185 + low), (0, 0.1185 + low)], cork, n // 2)]
    for i in range(4):
        o.append(tube("twine", [(math.cos(t) * 0.0128, math.sin(t) * 0.0128, 0.0765 + low + i * 0.0026) for t in [TAU * k / 18 for k in range(18)]], 0.0014, twine, True))
    return o


def herbs(fine):
    """St John's wort, a bunch of nine stems."""
    green, twine, yellow = look("stem", col=(0.13, 0.17, 0.05)), look("twine", col=(0.42, 0.30, 0.16)), look("flower", col=(0.75, 0.47, 0.03))
    leaves = look("leaf", col=(0.10, 0.17, 0.045)), look("leaf2", col=(0.17, 0.22, 0.07))
    r, out = random.Random(8), []

    def leaf(p, d, l, w, m, n):
        d = Vector(d).normalized()
        s = d.cross(Vector((0, 0, 1))).normalized()
        u = s.cross(d)
        v, f = [], []
        for i in range(n + 1):
            t = i / n
            ww, c = w * math.sin(math.pi * min(1, t * 0.96 + 0.03)) ** 0.8, Vector(p) + d * l * t + u * (-0.18 * l * t * t)
            v += [c - s * ww + u * ww * 0.35, c, c + s * ww + u * ww * 0.35]
        for i in range(n):
            f += [(3 * i, 3 * i + 1, 3 * i + 4, 3 * i + 3), (3 * i + 1, 3 * i + 2, 3 * i + 5, 3 * i + 4)]
        out.append(mesh("leaf", v, f, m))

    for k in range(9):
        a, L, z = (k - 4) * 0.115 + r.uniform(-0.03, 0.03), 0.20 + r.uniform(-0.03, 0.035) - abs(k - 4) * 0.006, r.uniform(-0.012, 0.012)
        P = lambda t: (math.sin(a * (1 + 0.5 * t)) * L * (t - 0.33) * (1 if t > 0.33 else 0.75), math.cos(a) * L * (t - 0.33), z * (0.3 + t))
        out.append(tube("stem", [(*P(i / 9), 1.1 - 0.6 * i / 9) for i in range(10)], 0.0017, green, fine=3 if fine else 0))
        for i in range(4, 9):
            t = i / 9
            for s in (-1, 1):
                leaf(P(t), (s * 0.9 + math.sin(a), 0.75, r.uniform(-0.2, 0.5)), 0.030 - 0.012 * (t - 0.4), 0.0062, r.choice(leaves), 6 if fine else 3)
        for j in range(7):
            q = Vector(P(1.0)) + Vector((r.uniform(-0.016, 0.016), r.uniform(-0.006, 0.014), r.uniform(-0.004, 0.012)))
            for h in range(5):
                an = h * TAU / 5 + j
                leaf(q, (math.cos(an), math.sin(an), 0.35), 0.0072, 0.0026, yellow, 6 if fine else 1 + (h % 2))
    for i in range(5):
        out.append(tube("twine", [(math.cos(t) * 0.0135, (i - 2) * 0.0026 + 0.0006 * math.sin(3 * t), math.sin(t) * 0.0125) for t in [TAU * k / 18 for k in range(18)]], 0.0014, twine, True))
    out.append(tube("twine", [(0.004, 0, 0.013), (0.016, -0.012, 0.015), (0.021, -0.032, 0.012)], 0.0013, twine))
    out.append(tube("twine", [(0.004, 0, 0.013), (0.004, -0.016, 0.017), (-0.006, -0.036, 0.013)], 0.0013, twine))
    if not fine:
        for o in out:  # stems along the fist, and round the twine is where it is held
            o.matrix_world = Matrix.Rotation(math.pi / 2, 4, "X") @ o.matrix_world
    return out


def bow(_):
    """Bent and strung, by the same sums as combat/bow.gdshader."""
    obs, S, L, C, N = ours("bow", 0.55), 0.07, 0.665, 0.7, Vector((0, 0, 0.155))
    for o in obs:
        me = o.data
        col = me.color_attributes[0]
        green = [0.0] * len(me.vertices)
        for i, c in enumerate(col.data):
            green[i if col.domain == "POINT" else me.loops[i].vertex_index] = c.color[1]
        for v in me.vertices:
            p = Vector((v.co.x, v.co.z, -v.co.y))
            s, a = -1 if p.y < 0 else 1, abs(p.y)
            if green[v.index] > 0.5:
                w = C * L
                tip = Vector((0, (S + math.sin(w) / C) * s, (1 - math.cos(w)) / C + 0.005))
                way = (tip - N).normalized() * s
                x = way.cross(Vector((0, 0, 1))).normalized()
                p = N.lerp(tip, min(a / (S + L), 1)) + x * p.x + x.cross(way) * p.z
            elif a > S:
                t = C * (a - S)
                p = Vector((p.x, (S + math.sin(t) / C) * s, (1 - math.cos(t)) / C)) + Vector((0, -math.sin(t) * s, math.cos(t))) * p.z
            v.co = (p.x, -p.z, p.y)
        me.update()
    return obs


def arrows(_):
    """Three of them, fanned out."""
    out = []
    for i, a in enumerate((-9, 0, 10)):
        for o in ours("arrow", 0.6):
            o.matrix_world = Matrix.Translation((0, 0, 0.012 * i)) @ Matrix.Rotation(math.radians(a), 4, "Z") @ o.matrix_world
            out.append(o)
    return out


# Which way it is looked at from, what is up, and how far it is turned.
THINGS = {
    "bow": (bow, (1, 0, 0), (0, 0, 1), -40), "arrows": (arrows, (0, 0, 1), (0, 1, 0), -20), "sword": (lambda _: ours("sword", 0.38), (0, -1, 0), (0, 0, 1), -42),
    "apples": (apples, (0.2, -1, 0.55), (0, 0, 1), 0), "loaf": (loaf, (0.55, -1, 0.62), (0, 0, 1), 0), "flask": (flask, (0.2, -1, 0.28), (0, 0, 1), 0), "herbs": (herbs, (0, 0, 1), (0, 1, 0), -12),
}
MODELS = ("apples", "loaf", "flask", "herbs")  # in the order of the quarters of the sheet


def points(obs):
    dg, out = bpy.context.evaluated_depsgraph_get(), []
    for o in obs:
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        out += [o.matrix_world @ v.co for v in me.vertices]
        e.to_mesh_clear()
    return np.array(out)


def render(name):
    import OpenEXR

    make, d, up, roll = THINGS[name]
    clear()
    obs = make(True)
    bpy.context.view_layer.update()
    for i, o in enumerate(obs):
        o.pass_index = i + 1
    z = Vector(d).normalized()
    x = Vector(up).cross(z).normalized()
    M = Matrix((x, z.cross(x), z)).transposed().to_4x4() @ Matrix.Rotation(math.radians(roll), 4, "Z")
    Q = points(obs) @ np.array(M.to_3x3())
    lo, hi = Q.min(0), Q.max(0)
    c, size = (lo + hi) / 2, max(hi[0] - lo[0], hi[1] - lo[1]) * 1.10
    eye = bpy.data.cameras.new("c")
    cam = bpy.data.objects.new("c", eye)
    sc.collection.objects.link(cam)
    eye.type, eye.ortho_scale, eye.clip_start = "ORTHO", size, 0.001
    cam.matrix_world = Matrix.Translation(M.to_3x3() @ Vector((c[0], c[1], hi[2] + size * 3))) @ M
    sc.camera = cam
    w = bpy.data.worlds.get("w") or bpy.data.worlds.new("w")
    sc.world, w.use_nodes = w, True
    w.node_tree.nodes["Background"].inputs[0].default_value, w.node_tree.nodes["Background"].inputs[1].default_value = (0.75, 0.8, 0.9, 1), 0.55
    ld = bpy.data.lights.new("l", "AREA")
    ld.size, ld.energy, ld.color = size * 1.2, 176 * size * size, (1, 0.93, 0.82)
    l = bpy.data.objects.new("l", ld)
    sc.collection.objects.link(l)
    l.matrix_world = Matrix.Translation(cam.matrix_world @ Vector((-size * 1.5, size * 1.7, -size * 1.4)))
    l.rotation_euler = (M.to_3x3() @ Vector(c) - l.location).to_track_quat("-Z", "Y").to_euler()
    r, v = sc.render, sc.view_layers[0]
    r.engine, r.film_transparent, r.resolution_x, r.resolution_y = "CYCLES", True, 900, 900
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.device, sc.view_settings.view_transform = 64, True, "CPU", "Standard"
    v.use_pass_normal = v.use_pass_z = v.use_pass_diffuse_color = v.use_pass_object_index = True
    r.image_settings.media_type, r.image_settings.file_format, r.image_settings.color_depth = "MULTI_LAYER_IMAGE", "OPEN_EXR_MULTILAYER", "16"
    f = KEEP / f"{name}.exr"
    r.filepath = str(f.resolve())
    bpy.ops.render.render(write_still=True)
    c = {k: q.pixels for p in OpenEXR.File(str(f)).parts for k, q in p.channels.items()}
    g = lambda k: next(q for n, q in c.items() if n.endswith(k)).astype(np.float32)
    np.savez_compressed(KEEP / f"{name}.npz", rgb=g("Combined"), colour=g("Diffuse Color"), normal=np.dstack([g("Normal." + k) for k in "XYZ"]), depth=g("Depth.Z"), part=g("Object Index.X"))
    f.unlink()
    print("RENDER", name, flush=True)


def models():
    size = 512
    sheet = np.zeros((size * 2, size * 2, 3), np.float32)
    sc.render.engine, sc.cycles.device = "CYCLES", "CPU"
    w = bpy.data.worlds.get("w") or bpy.data.worlds.new("w")
    sc.world = w
    for n, name in enumerate(MODELS):
        clear()
        obs = THINGS[name][0](False)
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action="DESELECT")
        for o in obs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = obs[0]
        bpy.ops.object.convert(target="MESH")
        bpy.ops.object.join()
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        o = bpy.context.view_layer.objects.active
        o.name = o.data.name = name
        for l in list(o.data.uv_layers)[1:]:
            o.data.uv_layers.remove(l)
        if not o.data.uv_layers:
            o.data.uv_layers.new(name="own")
        old = o.data.uv_layers[0].name
        o.data.uv_layers.new(name="paint")
        for l in o.data.uv_layers:
            l.active_render = l.name == old
        o.data.uv_layers.active = o.data.uv_layers["paint"]
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.006 if name != "herbs" else 0.002)
        bpy.ops.object.mode_set(mode="OBJECT")
        im = bpy.data.images.new(name, size, size, float_buffer=True)
        im.colorspace_settings.name = "Linear Rec.709"
        for s in o.material_slots:
            t = s.material.node_tree.nodes
            k = t.new("ShaderNodeTexImage")
            k.image = im
            for q in t:
                q.select = False
            k.select, t.active = True, k
        got = []
        for kind in ("DIFFUSE", "AO"):
            sc.cycles.samples = 4 if kind == "DIFFUSE" else 128
            bpy.ops.object.bake(type=kind, pass_filter={"COLOR"} if kind == "DIFFUSE" else set(), margin=5, use_clear=True)
            got.append(np.array(im.pixels[:], np.float32).reshape(size, size, 4)[::-1, :, :3])
        a = got[0] * (0.35 + 0.65 * got[1])
        a = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.maximum(a, 1e-6) ** (1 / 2.4) - 0.055)
        x, y = n % 2, n // 2
        sheet[y * size : (y + 1) * size, x * size : (x + 1) * size] = a
        l = o.data.uv_layers["paint"]
        for q in l.data:
            q.uv = (q.uv[0] / 2 + x / 2, q.uv[1] / 2 + (1 - y) / 2)
        o.data.uv_layers.remove(o.data.uv_layers[old])
        for l in list(o.data.color_attributes):
            o.data.color_attributes.remove(l)
        o.data.materials.clear()
        o.data.materials.append(bpy.data.materials.get("thing") or bpy.data.materials.new("thing"))
        o.data.calc_loop_triangles()
        bpy.ops.export_scene.gltf(filepath=str(OUT / f"{name}.glb"), export_format="GLB", use_selection=True, export_image_format="NONE", export_tangents=False, export_yup=True, export_apply=True)
        print("MODEL", name, len(o.data.loop_triangles), [round(v, 3) for v in o.dimensions], flush=True)
    Image.fromarray((sheet.clip(0, 1) * 255 + 0.5).astype(np.uint8)).save(OUT / "things_albedo.jpg", quality=93)


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    KEEP.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(exist_ok=True)
    want = sys.argv[1:]
    if not want or "models" in want:
        models()
    named = [k for k in want if k in THINGS]
    if not want or "renders" in want or named:
        for k in named or THINGS:
            render(k)
