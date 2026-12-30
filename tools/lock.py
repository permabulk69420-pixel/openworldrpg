"""The lock that goes on boxes and doors, the two picks for it, and the strongbox to practise on. From the root of the repo:

    python3 /home/claude/work/hh/bl.py - tools/lock.py [models] [picture] [look]

`models` makes world/lock.glb (plate, wrench, pick, box, lid) with its picture and world/cask.glb, what the box stands on.
`picture` renders the picks for tools/book_art.py. `look` saves what it looks like to /tmp/lock_look.png.

Plate: the keyhole is its middle, and it looks to +Z. Picks: the bend that goes into the lock is at zero and the handle
lies along +Z. Lid: its hinge is at zero. The box: its middle is at zero, on what it stands on.
"""

import math
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, "tools")
import boxes as K  # noqa: E402
import things as T  # noqa: E402

X, Y, Z = K.X, K.Y, K.Z
L, W, H, THICK = 0.34, 0.23, 0.165, 0.017  # the box without its lid
LID = 0.022
HOLE = H - 0.066  # how high the keyhole is in its front


def slab(name, outline, deep, m, cut=0.0012, back=0.0):
    """A flat piece of iron: its outline in x and z, its face `deep` in front of `back`, that is towards -Y."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x, -back, z)) for x, z in outline])
    f.normal_update()
    if f.normal.y > 0:
        f.normal_flip()
    top = bmesh.ops.extrude_face_region(bm, geom=[f])["geom"]
    bmesh.ops.translate(bm, vec=(0, -deep, 0), verts=[v for v in top if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    rim = [e for e in bm.edges if all(abs(v.co.y + back + deep) < 1e-6 for v in e.verts)]
    bmesh.ops.bevel(bm, geom=rim, offset=cut, segments=1, affect="EDGES")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def nail(x, z, m, r=0.0042, out=0.0):
    o = T.lathe("nail", [(r, 0), (r * 0.82, r * 0.42), (r * 0.4, r * 0.66), (0, r * 0.7)], m, 8)
    o.matrix_world = Matrix.Translation((x, -out, z)) @ (-Y).to_track_quat("Z", "Y").to_matrix().to_4x4()
    return o


def plate(iron, dark):
    """Wider at the top and drawn out to a point below, with a collar round the hole."""
    half = [(0.0, 0.040), (0.020, 0.037), (0.034, 0.041), (0.037, 0.030), (0.031, 0.010), (0.030, -0.010), (0.022, -0.028), (0.008, -0.040), (0.0, -0.047)]
    out = [slab("plate", half + [(-x, z) for x, z in half[-2:0:-1]], 0.0034, iron)]
    ring = lambda r, wide, foot, n=16: [(math.sin(a) * r, 0.004 + math.cos(a) * r) for a in np.linspace(-2.6, 2.6, n)] + [(wide, -foot), (-wide, -foot)]
    outer, inner = ring(0.0125, 0.0092, 0.0245), ring(0.0084, 0.0050, 0.0205)
    # The collar: a strip between two outlines, standing a little proud.
    v = [(x, -y, z) for y in (0.0034, 0.0066) for x, z in outer] + [(x, -y, z) for y in (0.0058, 0.0016) for x, z in inner]
    n = len(outer)
    f = [(a * n + k, a * n + (k + 1) % n, (a + 1) * n + (k + 1) % n, (a + 1) * n + k) for a in range(3) for k in range(n)]
    out.append(T.mesh("collar", v, f, iron))
    hole = T.mesh("hole", [(x, -0.0040, z) for x, z in inner], [tuple(range(n))], dark)
    out.append(hole)
    for o in out[1:]:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.faces.ensure_lookup_table()
        if o is hole and bm.faces[0].normal.y > 0:
            bm.faces[0].normal_flip()
        bm.to_mesh(o.data)
        bm.free()
    return out + [nail(x, z, iron, out=0.0034) for x, z in ((-0.0265, 0.0315), (0.0265, 0.0315), (-0.0215, -0.0165), (0.0215, -0.0165))]


def picks(iron, cord):
    """The bent one for the left hand, and the hooked one for the right. Their handles are bound with cord."""
    def one(name, tip, end):
        shaft = [(0, -d, 0.0009 * math.sin(d * 40), r) for d, r in ((0.004, 0.9), (0.03, 1.0), (0.07, 1.05), (0.105, 1.1), (0.150, 1.1))]
        rod = T.tube(name, [(*p, r) for *p, r in tip] + shaft + end, 0.0020, iron, fine=2)
        grip = [(0, -d, 0.0009 * math.sin(d * 40), r) for d, r in ((0.100, 0.72), (0.103, 1.0), (0.118, 1.10), (0.134, 1.12), (0.147, 1.0), (0.150, 0.72))]
        bound = T.tube(name, grip, 0.0036, cord, fine=2)
        turns = 15
        wound = [(math.cos(a) * 0.0040, -0.1035 - 0.043 * a / (turns * math.tau), math.sin(a) * 0.0040) for a in np.linspace(0, turns * math.tau, turns * 10)]
        return [rod, bound, T.tube(name, wound, 0.0010, cord, fine=1)]

    loop = lambda r, flat: [((0, -0.156 - r + math.cos(a) * r, math.sin(a) * r) if flat else (math.sin(a) * r, -0.156 - r + math.cos(a) * r, 0)) + (0.9,) for a in np.linspace(0, math.tau, 16)]
    wrench = one("wrench", [(0, 0.012, -0.0105, 1.1), (0, 0.011, -0.004, 1.1), (0, 0.007, 0, 1.0)], loop(0.0085, False))
    hook = one("pick", [(0, 0.022, 0.0052, 0.6), (0, 0.020, 0.0022, 0.7), (0, 0.016, 0.0, 0.8)], loop(0.0062, True))
    return wrench, hook


def straps(iron, rnd, at, front):
    out = []
    for x in at:
        out += [K.board(iron, (front, 0.026, 0.0026), (x, -W / 2 - 0.0010, front / 2), K.lying(Z, -Y), rnd, 0, 0.0007), K.board(iron, (front, 0.026, 0.0026), (x, W / 2 + 0.0010, front / 2), K.lying(Z, Y), rnd, 0, 0.0007)]
        out += [nail(x, z, iron, 0.0040, W / 2 + 0.0023) for z in (0.022, front * 0.52, front - 0.020)]
    return out


def box(wood, iron, rnd):
    out = []
    for s in (-1, 1):
        for k in range(2):
            h = H / 2
            out.append(K.board(wood, (L, h - 0.0012, THICK), (0, s * (W - THICK) / 2, h * (k + 0.5)), K.lying(X, Y * s), rnd, -0.10, 0.002))
            out.append(K.board(wood, (W - THICK * 2, h - 0.0012, THICK), (s * (L - THICK) / 2, 0, h * (k + 0.5)), K.lying(Y, X * s), rnd, -0.12, 0.002))
    out.append(K.board(wood, (L - THICK * 2, W - THICK * 2, 0.012), (0, 0, 0.008), K.lying(X, Z), rnd, -0.2, 0.001))
    out += straps(iron, rnd, (-0.115, 0.115), H)
    # Corners of iron.
    for s in (-1, 1):
        for t in (-1, 1):
            for z in (0.020, H - 0.020):
                out.append(K.board(iron, (0.034, 0.034, 0.0020), (s * (L / 2 - 0.0165), t * (W / 2 + 0.0006), z), K.lying(X, Y * t), rnd, 0, 0.0006))
                out.append(K.board(iron, (0.034, 0.034, 0.0020), (s * (L / 2 + 0.0006), t * (W / 2 - 0.0165), z), K.lying(Y, X * s), rnd, 0, 0.0006))
    return out


def lid(wood, iron, rnd):
    """From its hinge, at the top of the back: two boards, the straps over them, and the tongue that goes into the lock."""
    out = [K.board(wood, (L + 0.006, (W + 0.006) / 2 - 0.001, LID), (0, -W / 2 + s * (W + 0.006) / 4, LID / 2), K.lying(X, Z), rnd, -0.04, 0.0025) for s in (-1, 1)]
    for x in (-0.115, 0.115):
        out.append(K.board(iron, (W + 0.010, 0.026, 0.0026), (x, -W / 2, LID + 0.0008), K.lying(Y, Z), rnd, 0, 0.0007))
        out.append(K.board(iron, (LID + 0.002, 0.026, 0.0026), (x, -W - 0.0040, LID / 2), K.lying(Z, -Y), rnd, 0, 0.0007))
        for y in (0.030, W / 2, W - 0.026):
            o = nail(0, 0, iron, 0.0040)
            o.matrix_world = Matrix.Translation((x, -y, LID + 0.0020))
            out.append(o)
    out.append(K.board(iron, (0.062, 0.030, 0.0026), (0, -W + 0.024, LID + 0.0008), K.lying(Y, Z), rnd, 0, 0.0007))
    out.append(K.board(iron, (0.054, 0.024, 0.0030), (0, -W - 0.0046, LID - 0.025), K.lying(Z, -Y), rnd, 0, 0.0008))
    return out


def cask(wood, iron, rnd):
    """Upright, with its head sunk between the ends of the staves."""
    out, n, tall = [], 20, 0.70
    r = lambda z: 0.232 - 0.040 * ((z - tall / 2) / (tall / 2)) ** 2
    for k in range(n):
        a = k / n * math.tau
        rings = []
        for z in (0.0, 0.10, 0.22, 0.35, 0.48, 0.60, tall):
            half = math.pi / n * 0.985
            rings.append([(math.cos(a + s * half) * (r(z) - d), math.sin(a + s * half) * (r(z) - d), z) for s, d in ((-1, 0), (1, 0), (1, 0.017), (-1, 0.017))])
        bm = bmesh.new()
        v = [[bm.verts.new(p) for p in ring] for ring in rings]
        for i in range(len(v) - 1):
            for q in range(4):
                bm.faces.new((v[i][q], v[i][(q + 1) % 4], v[i + 1][(q + 1) % 4], v[i + 1][q]))
        bm.faces.new(v[0][::-1])
        bm.faces.new(v[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv, col = bm.loops.layers.uv.new("wood"), bm.loops.layers.color.new("tone")
        top, foot = rnd.choice(K.PLANKS)
        start, t = rnd.random(), 0.62 + rnd.uniform(-0.12, 0.12)
        for f in bm.faces:
            f.normal_update()
            c = f.calc_center_median()
            for l in f.loops:
                p = l.vert.co
                side = (math.atan2(p.y, p.x) - a + math.pi) % math.tau - math.pi
                l[uv].uv = (start + p.z / K.WIDE, 1 - (top + (foot - top) * min(max(side / (math.pi / n) * 0.45 + 0.5, 0.03), 0.97)) / 512)
                k_ = t * (0.6 if abs(f.normal.z) > 0.8 else 1)
                l[col] = (k_, k_, k_, 1)
        me = bpy.data.meshes.new("stave")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(wood)
        o = bpy.data.objects.new("stave", me)
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    inside = r(tall) - 0.016
    for k in range(4):
        w = 2 * inside / 4
        x = -inside + w * (k + 0.5)
        long = 2 * math.sqrt(max(inside ** 2 - (abs(x) + w * 0.42) ** 2, 0.004))
        out.append(K.board(wood, (long, w - 0.002, 0.016), (x, 0, tall - 0.030), K.lying(Y, Z), rnd, -0.02, 0.002))
    for z in (0.035, 0.165, tall - 0.165, tall - 0.035):
        b = 0.017
        prof = [(r(z - b) - 0.002, z - b), (r(z - b) + 0.0026, z - b), (r(z + b) + 0.0026, z + b), (r(z + b) - 0.002, z + b)]
        out.append(T.lathe("hoop", prof, iron, 40))
    return out


def grouped(obs, name):
    """One object of all of them, which remembers that it is `name`."""
    o = K.joined(obs, name)
    g = o.vertex_groups.new(name=name)
    g.add(range(len(o.data.vertices)), 1.0, "REPLACE")
    return o


def parted(whole, name, move):
    o = whole.copy()
    o.data = whole.data.copy()
    o.name = o.data.name = name
    bpy.context.scene.collection.objects.link(o)
    g = whole.vertex_groups[name].index
    bm = bmesh.new()
    bm.from_mesh(o.data)
    d = bm.verts.layers.deform.active
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if g not in v[d]], context="VERTS")
    bm.transform(move)
    bm.to_mesh(o.data)
    bm.free()
    o.vertex_groups.clear()
    for l in list(o.data.color_attributes):
        o.data.color_attributes.remove(l)
    for l in [l.name for l in o.data.uv_layers if l.name != "paint"]:
        o.data.uv_layers.remove(o.data.uv_layers[l])
    o.data.materials.clear()
    o.data.materials.append(bpy.data.materials.get("thing") or bpy.data.materials.new("thing"))
    o.data.calc_loop_triangles()
    print("PART", name, len(o.data.loop_triangles), [round(v, 3) for v in o.dimensions], flush=True)
    return o


def larger(o, name, by):
    """More of the picture for what is looked at from close by."""
    g = o.vertex_groups[name].index
    has = {v.index for v in o.data.vertices if g in [q.group for q in v.groups]}
    uv = o.data.uv_layers["paint"].data
    for p in o.data.polygons:
        if p.vertices[0] in has:
            for l in p.loop_indices:
                uv[l].uv = uv[l].uv * by


def packed(o, margin):
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(margin=margin, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")


def painted(o, size, path, far, floor=False):
    if floor:
        ground = bpy.data.meshes.new("ground")
        ground.from_pydata([(-4, -4, 0), (4, -4, 0), (4, 4, 0), (-4, 4, 0)], [], [(0, 1, 2, 3)])
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("ground", ground))
    c = K.baked(o, "colour", size, "DIFFUSE", 4, pass_filter={"COLOR"})
    bpy.context.scene.world.light_settings.distance = far
    ao = K.baked(o, "ao", size, "AO", 160)
    K.picture(K.srgb(c * (0.30 + 0.70 * ao)), path, 93)


def out(obs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_image_format="NONE", export_tangents=False, export_yup=True, export_apply=True)


def looks():
    iron = K.rusty("iron", (0.070, 0.076, 0.085), (0.125, 0.074, 0.044), 0.52, 0.74)
    return K.wood(), iron, T.look("dark", col=(0.004, 0.0035, 0.003), rough=1.0), T.mottled("cord", (0.27, 0.17, 0.085), (0.15, 0.085, 0.040), 220, 0.9)


def models():
    K.start()
    rnd = random.Random(12)
    wood, iron, dark, cord = looks()
    front = -W / 2 - 0.0002
    parts = {"box": (box(wood, iron, rnd), Matrix()), "lid": (lid(wood, iron, rnd), Matrix.Translation((2.0, 0, 0))), "plate": (plate(iron, dark), Matrix.Translation((0, front, HOLE)))}
    w, p = picks(iron, cord)
    parts["wrench"], parts["pick"] = (w, Matrix.Translation((3.0, 0, 0))), (p, Matrix.Translation((3.5, 0, 0)))
    obs = []
    for name, (some, m) in parts.items():
        K.put(some, m)
        obs.append(grouped(some, name))
    whole = K.joined(obs, "lock")
    K.unwrapped(whole, 0.0015)
    for name in ("plate", "wrench", "pick"):
        larger(whole, name, 1.7)
    packed(whole, 0.002)
    painted(whole, 1024, "world/lock_albedo.jpg", 0.12)
    out([parted(whole, n, m.inverted()) for n, (_, m) in parts.items()], "world/lock.glb")

    K.start()
    wood, iron, dark, cord = looks()
    o = grouped(cask(wood, iron, random.Random(5)), "cask")
    K.unwrapped(o, 0.003)
    painted(o, 512, "world/cask_albedo.jpg", 0.5, True)
    out([parted(o, "cask", Matrix())], "world/cask.glb")


def picture():
    """Both of them crossed, for the book."""
    def crossed(_):
        _, iron, _, cord = looks()
        a, b = picks(iron, cord)
        K.put(a, Matrix.Rotation(math.radians(-24), 4, "Z") @ Matrix.Translation((0, 0.085, 0)))
        K.put(b, Matrix.Translation((0, 0, 0.012)) @ Matrix.Rotation(math.radians(24), 4, "Z") @ Matrix.Translation((0, 0.085, 0)))
        return a + b
    T.THINGS = {"picks": (crossed, (0, 0, 1), (0.25, 1, 0), 0)}
    T.render("picks")


def look():
    sc = K.start()
    m = {}
    for name in ("lock", "cask"):
        m[name] = T.look(name, f"world/{name}_albedo.jpg", rough=0.6)
        bpy.ops.import_scene.gltf(filepath=f"world/{name}.glb")
        for o in bpy.context.selected_objects:
            if o.type == "MESH":
                o.data.materials.clear()
                o.data.materials.append(m[name])
    d = bpy.data.objects
    put = lambda n, v, r=(0, 0, 0): (setattr(d[n], "rotation_mode", "XYZ"), setattr(d[n], "location", v), setattr(d[n], "rotation_euler", r))
    top = 0.70
    put("box", (0, 0, top)), put("lid", (0, W / 2, top + H), (math.radians(-28), 0, 0)), put("plate", (0, -W / 2, top + HOLE))
    key = Vector((0, -W / 2, top + HOLE))
    for n, way in (("wrench", (-0.62, -0.72, -0.30)), ("pick", (0.62, -0.77, -0.16))):
        d[n].rotation_mode, d[n].location = "QUATERNION", key
        d[n].rotation_quaternion = (-Vector(way)).to_track_quat("Y", "Z")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.55, 0.6, 1)
    sun = d.new("sun", bpy.data.lights.new("sun", "AREA"))
    sun.data.energy, sun.data.size, sun.location = 30, 1, (-1.2, -1.4, 2.4)
    sun.rotation_euler = (Vector((0, 0, 0.8)) - sun.location).to_track_quat("-Z", "Y").to_euler()
    cam = d.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    for o in (sun, cam):
        sc.collection.objects.link(o)
    sc.camera, sc.cycles.samples = cam, 48
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 900, 800
    for i, (at, to) in enumerate((((0.55, -1.25, 1.45), (0, 0, 0.62)), ((0.08, -0.52, 0.98), (0, -0.1, 0.79)))):
        cam.location = at
        cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = f"/tmp/lock_look_{i}.png"
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    want = sys.argv[1:] or ["models", "picture"]
    for w in want:
        {"models": models, "picture": picture, "look": look}[w]()
