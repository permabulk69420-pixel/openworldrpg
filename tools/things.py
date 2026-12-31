"""Things small enough to carry. From the repo root:

    python3 /home/claude/work/hh/bl.py - tools/things.py [models] [renders] [name ...]

`models` makes things/<name>.glb and their paint, things/things_albedo.jpg, a square of it each (4 x 6), or only those named. `renders` takes a picture
of each one, with its depth, normals and colours, for tools/book_art.py to make its pen drawing from (tools/cache/book). The
bow, arrows and sword come from combat/. Every model has its middle where the hand holds it, with y to the thumb's side.
"""

import math
import os
import random
import sys
from pathlib import Path

import bmesh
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


def ours(name, rough, paint=None):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f"combat/{name}.glb")
    m = look(name, f"combat/{paint or name}_albedo.jpg", rough=rough, normal=None if paint else f"combat/{name}_normal.jpg")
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


# ---- things to buy, sell and pick. All built as they lie in the hand: z here is the thumb's side.


def mottled(name, a, b, scale, rough=0.7, stretch=(1, 1, 1)):
    """A colour that wanders between two, for rind, wood, iron and stone."""
    m = look(name, col=a, rough=rough)
    n, p = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    at, way, no, ramp = (n.nodes.new("ShaderNode" + t) for t in ("TexCoord", "Mapping", "TexNoise", "ValToRGB"))
    way.inputs["Scale"].default_value = stretch
    no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = scale, 3.0
    for e, at_, c in zip(ramp.color_ramp.elements, (0.40, 0.62), (a, b)):
        e.position, e.color = at_, (*c, 1)
    n.links.new(at.outputs["Object"], way.inputs[0])
    n.links.new(way.outputs[0], no.inputs["Vector"])
    n.links.new(no.outputs[0], ramp.inputs[0])
    n.links.new(ramp.outputs[0], p.inputs["Base Color"])
    return m


def faces(name, polys, m, sharp=40, core=None):
    """A mesh from loose faces; corners in the same place are made one. `core` is a point the faces all turn their
    backs on; a shut skin is turned outwards by itself (the game does not draw the backs of faces)."""
    seen, v, f = {}, [], []
    for poly in polys:
        ids = []
        for p in poly:
            k = tuple(round(float(q), 5) for q in p)
            if k not in seen:
                seen[k] = len(v)
                v.append(k)
            if seen[k] not in ids:
                ids.append(seen[k])
        if len(ids) > 2:
            f.append(ids)
    o = mesh(name, v, f, m)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    if all(len(e.link_faces) == 2 for e in bm.edges):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    elif core:
        for q in bm.faces:
            q.normal_update()
            if q.normal.dot(q.calc_center_median() - Vector(core)) < 0:
                q.normal_flip()
    bm.to_mesh(o.data)
    bm.free()
    o.data.set_sharp_from_angle(angle=math.radians(sharp))
    return o


def grid(f, us, vs, flip=False):
    """The faces of a surface f(u, v)."""
    out = []
    for u0, u1 in zip(us, us[1:]):
        for v0, v1 in zip(vs, vs[1:]):
            q = [f(u0, v0), f(u1, v0), f(u1, v1), f(u0, v1)]
            out.append(q[::-1] if flip else q)
    return out


def loft(name, rings, m, sharp=40):
    """A skin over closed rings, shut at both ends."""
    n = len(rings[0])
    polys = [[a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]] for a, b in zip(rings, rings[1:]) for k in range(n)]
    return faces(name, polys + [list(rings[0])[::-1], list(rings[-1])], m, sharp)


def span(a, b, n):
    return [a + (b - a) * i / n for i in range(n + 1)]


def round_of(r, z, n, at=(0, 0)):
    return [(at[0] + r * math.cos(t), at[1] + r * math.sin(t), z) for t in [TAU * k / n for k in range(n)]]


def cheese(fine):
    """A wedge of a small hard cheese: rind on the flats and the round, paste on the cuts."""
    rind = mottled("rind", (0.36, 0.135, 0.018), (0.55, 0.26, 0.04), 55, 0.5)
    paste = mottled("paste", (0.91, 0.75, 0.40), (0.92, 0.78, 0.44), 40, 0.55)
    eye = look("eye", col=(0.48, 0.30, 0.09), rough=0.6)
    R, A, H, tip = 0.110, math.radians(20), 0.025, 0.055

    def F(s, a, t):  # out from the point, round, and through
        a2 = a * A * (1 - 0.05 * t**6)
        r = R * s - 0.0035 * s**8 * t**4 + 0.0012 * s**6 * (1 - t * t)
        return (r * math.sin(a2), t * H * (1 - 0.04 * a**8 - 0.05 * s**12), tip - r * math.cos(a2))

    ss, ts, aa = [0.035, 0.2, 0.4, 0.6, 0.78, 0.93, 1.0], [-1, -0.82, -0.45, 0, 0.45, 0.82, 1], span(-1, 1, 8)
    skin, cut = [], []
    for t in (-1, 1):
        skin += grid(lambda s, a: F(s, a, t), ss, aa, t < 0)
    skin += grid(lambda a, t: F(1, a, t), aa, ts, True)
    for a in (-1, 1):
        cut += grid(lambda s, t: F(s, a, t), ss[:-1], ts[1:-1], a < 0)
        skin += grid(lambda s, t: F(s, a, t), ss[-2:], ts, a < 0)
        skin += grid(lambda s, t: F(s, a, t), ss[:-1], ts[:2], a < 0) + grid(lambda s, t: F(s, a, t), ss[:-1], ts[-2:], a < 0)
    cut += grid(lambda a, t: F(ss[0], a, t), [-1, 1], ts)
    out = [faces("rind", skin, rind, core=(0, 0, -0.012)), faces("paste", cut, paste, core=(0, 0, -0.012))]
    for a, s, t, q in ((1, 0.45, 0.25, 0.0034), (1, 0.70, -0.3, 0.0046), (1, 0.80, 0.4, 0.0022), (1, 0.28, -0.25, 0.002), (1, 0.60, 0.05, 0.0016), (-1, 0.5, -0.2, 0.0038), (-1, 0.74, 0.3, 0.003), (-1, 0.32, 0.2, 0.0022)):
        c = Vector(F(s, a, t))
        along, n = Vector((math.sin(a * A), 0, -math.cos(a * A))), Vector((a * math.cos(A), 0, math.sin(A)))
        ring = [c + n * 0.0005 + along * q * math.cos(k * TAU / 8) + Vector((0, 1, 0)) * q * 0.75 * math.sin(k * TAU / 8) for k in range(8)]
        out.append(faces("eye", [ring if (ring[1] - ring[0]).cross(ring[2] - ring[1]).dot(n) > 0 else ring[::-1]], eye))
    return out


def ale(fine, full=True):
    """A turned wooden mug with two iron hoops, filled to the brim."""
    n = 40 if fine else 20
    wood = mottled("mug", (0.17, 0.075, 0.024), (0.33, 0.17, 0.062), 60, 0.55, (2.2, 2.2, 0.22))
    iron = mottled("hoop", (0.045, 0.040, 0.036), (0.11, 0.075, 0.05), 90, 0.45)
    foam = mottled("foam", (0.80, 0.69, 0.46), (0.92, 0.85, 0.66), 160, 0.9)
    low = -0.040
    prof = [(0, 0), (0.0385, 0), (0.0412, 0.004), (0.0398, 0.008), (0.0398, 0.030), (0.0386, 0.058), (0.0392, 0.082), (0.0400, 0.104), (0.0418, 0.107), (0.0412, 0.111), (0.0385, 0.112), (0.0355, 0.110), (0.0348, 0.096)]
    out = [lathe("mug", [(r, z + low) for r, z in prof], wood, n)]
    for z in (0.017, 0.086):
        r = 0.0398 if z < 0.05 else 0.0394
        out.append(lathe("hoop", [(r - 0.001, z + low - 0.0062), (r + 0.0016, z + low - 0.0050), (r + 0.0018, z + low + 0.0050), (r - 0.001, z + low + 0.0062)], iron, n))
    if not full:
        wet = mottled("wet", (0.075, 0.032, 0.012), (0.12, 0.055, 0.02), 40, 0.25)
        out.append(lathe("inside", [(r, z + low) for r, z in [(0.0348, 0.096), (0.0342, 0.050), (0.0335, 0.010), (0, 0.010)]], wet, n))
        return stand(out, fine)
    rnd = random.Random(5)
    bump = [rnd.uniform(-1, 1) for _ in range(400)]

    def head(i, t):  # the froth, heaped a little over the brim
        q = i / 6
        a = TAU * t / n
        r = 0.0385 * q
        z = 0.1190 - 0.008 * q**4 + 0.0016 * bump[(i * 31 + t % n) % 400] * (1 - q**6) + 0.002 * math.sin(2 * a + 1) * q
        if i == 7:
            r, z = 0.0355, 0.104
        return (r * math.cos(a), r * math.sin(a), z + low)

    out.append(faces("foam", grid(head, range(8), range(n + 1)), foam, 70))
    for _ in range(34):  # bubbles
        a, q, s = rnd.uniform(0, TAU), rnd.random() ** 0.6, rnd.uniform(0.0018, 0.0040)
        c = (0.033 * q * math.cos(a), 0.033 * q * math.sin(a), low + 0.1180 - 0.007 * q**4 + (0.004 if q < 0.6 else 0))
        rg = [round_of(s * w, c[2] + s * h, 8 if fine else 5, c[:2]) for w, h in ((0.9, -0.3), (0.95, 0.08), (0.6, 0.34), (0.12, 0.44))]
        if fine or s > 0.0032:
            out.append(loft("foam", rg, foam, 80))
    # two runs of it over the lip and down the side
    for a0, wide, far in ((-1.95, 0.34, 1.0), (-0.95, 0.20, 0.55)):
        def run(u, v, a0=a0, wide=wide, far=far):
            i = int(u * 5 + 0.5)
            r = [0.034, 0.0405, 0.0438, 0.0432, 0.0426, 0.0416][i] + 0.0016 * (1 - v * v)
            z = [0.117, 0.117, 0.109, 0.109 - 0.015 * far, 0.109 - 0.030 * far, 0.109 - 0.040 * far][i]
            a = a0 + v * wide * (1.0, 0.95, 0.70, 0.42, 0.34, 0.30)[i]
            return (r * math.cos(a), r * math.sin(a), z + low + (0.004 * v * v if i == 5 else 0))

        out.append(faces("foam", grid(run, span(0, 1, 5), [-1, -0.5, 0, 0.5, 1]), foam, 70))
    return out


def knife(fine):
    """An everyday knife: ash handle with two rivets, one edge, towards the knuckles."""
    ash = mottled("ash", (0.36, 0.20, 0.08), (0.56, 0.37, 0.18), 90, 0.5, (3, 3, 0.18))
    steel = mottled("steel", (0.22, 0.22, 0.22), (0.34, 0.33, 0.31), 70, 0.28)
    iron = look("rivet", col=(0.09, 0.075, 0.062), rough=0.4)
    n = 28 if fine else 14
    handle = []
    for z, rx, ry in ((-0.056, 0.006, 0.005), (-0.0545, 0.0112, 0.0086), (-0.049, 0.0128, 0.0096), (-0.038, 0.0112, 0.0090), (-0.012, 0.0105, 0.0088), (0.018, 0.0112, 0.0090), (0.040, 0.0110, 0.0086), (0.047, 0.0112, 0.0086)):
        handle.append([(rx * math.cos(t), ry * math.sin(t), z) for t in [TAU * k / n for k in range(n)]])
    out = [loft("handle", handle, ash, 55)]
    out.append(loft("collar", [[(rx * math.cos(t), ry * math.sin(t), z) for t in [TAU * k / n for k in range(n)]] for z, rx, ry in ((0.047, 0.0118, 0.0092), (0.0485, 0.0125, 0.0098), (0.0565, 0.0122, 0.0094), (0.058, 0.0105, 0.0070))], iron, 50))
    rings = []
    for z, back, edge, th in ((0.056, -0.0070, 0.0070, 0.0022), (0.064, -0.0082, 0.0108, 0.0021), (0.075, -0.0083, 0.0120, 0.0020), (0.092, -0.0083, 0.0124, 0.0019), (0.112, -0.0082, 0.0122, 0.0017), (0.130, -0.0080, 0.0108, 0.0015), (0.146, -0.0078, 0.0076, 0.0012), (0.158, -0.0074, 0.0026, 0.0008), (0.168, -0.0068, -0.0062, 0.0002)):
        mid = back + (edge - back) * 0.52
        rings.append([(back, th, z), (mid, th * 0.95, z), (edge, 0.0001, z), (mid, -th * 0.95, z), (back, -th, z)])
    out.append(loft("blade", rings, steel, 25))
    for z in (-0.026, 0.020):
        for s in (-1, 1):
            prof = ((0.0042, 0.0080), (0.0040, 0.0096), (0.0024, 0.0103), (0.0002, 0.0104))
            rg = [[(r * math.cos(t), s * y, z + r * math.sin(t)) for t in [-s * TAU * k / 8 for k in range(8)]] for r, y in prof]
            out.append(loft("rivet", rg, iron, 50))
    return out


def whetstone(fine):
    """A grey bar worn hollow by years of blades, with a hole and a loop of cord."""
    stone = mottled("stone", (0.17, 0.17, 0.165), (0.30, 0.29, 0.265), 120, 0.85)
    dark = look("hole", col=(0.012, 0.01, 0.008), rough=0.9)
    cord = look("cord", col=(0.30, 0.17, 0.07), rough=0.9)
    rnd = random.Random(3)
    rings = []
    zs = [-0.070, -0.0685, -0.064, -0.05, -0.035, -0.018, 0.0, 0.016, 0.032, 0.046, 0.057, 0.064, 0.0685, 0.070]
    for i, z in enumerate(zs):
        end = 0.74 if i in (0, 13) else 0.92 if i in (1, 12) else 1.0
        worn = 1 - 0.24 * math.exp(-(((z + 0.004) / 0.034) ** 2))
        w, t = 0.0165 * end * (1 - 0.07 * math.exp(-((z / 0.035) ** 2))), 0.0102 * end * worn
        ring = [(-1, -0.6), (-0.72, -1), (0, -0.94), (0.72, -1), (1, -0.6), (1.03, 0), (1, 0.6), (0.72, 1), (0, 0.94), (-0.72, 1), (-1, 0.6), (-1.03, 0)]
        j = 0.0005 if 1 < i < 12 else 0
        rings.append([(x * w + rnd.uniform(-j, j), y * t + rnd.uniform(-j, j), z + (0.002 * x if i in (0, 1) else 0)) for x, y in ring])
    out = [loft("stone", rings, stone, 45)]
    hz = 0.054
    for s in (-1, 1):
        ring = [(0.0046 * math.cos(TAU * k / 10), s * 0.01045, hz + 0.0046 * math.sin(TAU * k / 10)) for k in range(10)]
        nrm = (Vector(ring[1]) - Vector(ring[0])).cross(Vector(ring[2]) - Vector(ring[1]))
        out.append(faces("hole", [ring if nrm.y * s > 0 else ring[::-1]], dark))
    for s in (-1, 1):
        pts = [(0.0, s * 0.0085, hz), (0.001 * s, s * 0.0130, hz + 0.004), (0.004 * s, s * 0.0118, 0.071), (0.010 * s, s * 0.0070, 0.086), (0.0165 * s + 0.004, s * 0.003, 0.102), (0.013 * s + 0.010, 0, 0.117), (0.014, 0, 0.122)]
        out.append(tube("cord", pts, 0.0017, cord, fine=2 if fine else 0))
    out.append(tube("cord", [(0.014 + 0.0035 * math.cos(t), 0.0035 * math.sin(t), 0.111) for t in [TAU * k / 8 for k in range(8)]], 0.0017, cord, True, fine=1 if fine else 0))
    return out


def horseshoe(fine):
    """Hand forged and worn: seven nail holes and one nail, bent, left in it. The arm on the near side is held."""
    iron = mottled("shoe", (0.050, 0.044, 0.040), (0.17, 0.085, 0.040), 65, 0.5)
    dark = look("hole", col=(0.006, 0.004, 0.003), rough=0.9)
    nail = mottled("nail", (0.13, 0.11, 0.095), (0.24, 0.17, 0.11), 120, 0.4)
    cx, mid, rx, rz = 0.048, 0.008, 0.048, 0.054
    line = [(cx - rx + 0.009 * (1 - i / 5), mid - 0.064 * (1 - i / 5) ** 1) for i in range(5)]
    line += [(cx - rx * math.cos(t), mid + rz * math.sin(t)) for t in span(0, math.pi, 18)]
    line += [(cx + rx - 0.009 * (i / 5), mid - 0.064 * (i / 5)) for i in range(1, 6)]
    # spread the arms' ends in a little, and dent it here and there
    rnd = random.Random(11)
    n = len(line)
    at, rings, frame = [], [], []
    for i, (x, z) in enumerate(line):
        a, b = Vector((*line[max(0, i - 1)], 0)), Vector((*line[min(n - 1, i + 1)], 0))
        d = (b - a).normalized()
        side = Vector((-d.y, d.x, 0))  # out from the middle of the shoe
        toe = max(0, math.sin(math.pi * i / (n - 1))) ** 3
        heel = 1.0 if i in (0, n - 1) else 0.0
        w, t = 0.0100 + 0.0032 * toe - 0.0015 * heel + rnd.uniform(-0.0004, 0.0004), 0.0042 - 0.0012 * toe + 0.0022 * heel
        frame.append((Vector((x, z, 0)), d, side, w, t))
        ring = [(-1, -0.6), (-0.7, -1), (0.7, -1), (1, -0.6), (1, 0.6), (0.7, 1), (-0.7, 1), (-1, 0.6)]
        rings.append([(x + side.x * u * w, v * t, z + side.y * u * w) for u, v in ring])
    out = [loft("shoe", rings, iron, 40)]
    spots = [3, 6, 9, 18, 21, 24, 15]
    for i in spots:
        p, d, side, w, t = frame[i]
        for s in (-1, 1):
            c = Vector((p.x, s * (t + 0.0003), p.y)) + Vector((side.x, 0, side.y)) * 0.0018
            a, b = Vector((d.x, 0, d.y)) * 0.0036, Vector((side.x, 0, side.y)) * 0.0022
            q = [c - a - b, c + a - b, c + a + b, c - a + b]
            if (q[1] - q[0]).cross(q[2] - q[1]).y * s < 0:
                q = q[::-1]
            out.append(faces("hole", [q], dark))
    p, d, side, w, t = frame[21]
    c = Vector((p.x, 0, p.y)) + Vector((side.x, 0, side.y)) * 0.0018
    y = Vector((0, 1, 0))

    def square_nail(pts):
        rg = []
        for i, (q, r) in enumerate(pts):
            dd = (pts[min(i + 1, len(pts) - 1)][0] - pts[max(i - 1, 0)][0]).normalized()
            u = dd.orthogonal().normalized()
            v = dd.cross(u)
            rg.append([q + (u * math.cos(k * math.pi / 2) + v * math.sin(k * math.pi / 2)) * r for k in range(4)])
        out.append(loft("nail", rg, nail, 30))

    bend = Vector((side.x * 0.9 + d.x * 0.45, 0, side.y * 0.9 + d.y * 0.45))
    square_nail([(c - y * t, 0.0036), (c - y * 0.012, 0.0032), (c - y * 0.017 + bend * 0.004, 0.0029), (c - y * 0.018 + bend * 0.014, 0.0023), (c - y * 0.015 + bend * 0.028, 0.0008)])
    square_nail([(c + y * (t - 0.0005), 0.0030), (c + y * (t + 0.0012), 0.0060), (c + y * (t + 0.0032), 0.0052), (c + y * (t + 0.004), 0.0010)])
    return out


def salve(fine):
    """A little stoneware pot, a cloth over its mouth tied down with string."""
    n = 42 if fine else 24
    clay = mottled("stoneware", (0.20, 0.135, 0.085), (0.33, 0.25, 0.165), 75, 0.3)
    glaze = mottled("glaze", (0.085, 0.040, 0.018), (0.15, 0.075, 0.030), 60, 0.2)
    linen = mottled("linen", (0.62, 0.52, 0.34), (0.73, 0.64, 0.45), 220, 0.95)
    string = look("string", col=(0.20, 0.09, 0.03), rough=0.9)
    low = -0.030
    lay = lambda name, prof, m: lathe(name, [(r, z + low) for r, z in prof], m, n)
    out = [lay("foot", [(0, 0), (0.0235, 0), (0.0265, 0.003), (0.0292, 0.010)], clay),
           lay("pot", [(0.0292, 0.010), (0.0305, 0.020), (0.0300, 0.030), (0.0275, 0.039), (0.0240, 0.045), (0.0245, 0.050)], glaze)]
    prof = [(0, 0.0605), (0.012, 0.0603), (0.022, 0.0590), (0.0280, 0.0562), (0.0292, 0.0525), (0.0262, 0.0478), (0.0285, 0.0440), (0.0322, 0.0400), (0.0345, 0.0370)]
    fold = [0, 0, 0, 0.0002, 0.0004, 0.0001, 0.0012, 0.0026, 0.0040]

    def cloth(i, k):
        a = TAU * k / n
        w = math.sin(7 * a + 0.6) * 0.8 + 0.35 * math.sin(3 * a)
        r, z = prof[i]
        r += fold[i] * w
        z -= 0.0035 * max(0, i - 5) / 3 * math.cos(4 * a + 1)
        return (r * math.cos(a), r * math.sin(a), z + low)

    out.append(faces("cloth", grid(cloth, range(len(prof)), range(n + 1)), linen, 60))
    for i in range(2):
        out.append(tube("string", [(0.0272 * math.cos(t), 0.0272 * math.sin(t), low + 0.0468 + i * 0.0026) for t in [TAU * k / 20 for k in range(20)]], 0.0013, string, True, fine=1 if fine else 0))
    a = -1.75
    at = lambda r, da, z: (r * math.cos(a + da), r * math.sin(a + da), z + low)
    for s in (-1, 1):
        out.append(tube("string", [at(0.028, 0, 0.048), at(0.033, s * 0.14, 0.046), at(0.0365, s * 0.30, 0.036), at(0.0370, s * 0.34, 0.024 + 0.004 * s)], 0.0012, string, fine=1 if fine else 0))
    return out


def draught(fine):
    """The flask again, filled to the shoulder with a dark red brew, with a tag on a string."""
    n = 40 if fine else 22
    brew = mottled("brew", (0.090, 0.004, 0.003), (0.052, 0.022, 0.007), 45, 0.07)
    rim = look("level", col=(0.36, 0.085, 0.035), rough=0.1)
    glass, cork = look("glass", col=(0.05, 0.12, 0.07), rough=0.08), look("cork", col=(0.34, 0.2, 0.1))
    twine = look("twine", col=(0.42, 0.30, 0.16))
    skin = mottled("parchment", (0.66, 0.52, 0.30), (0.76, 0.64, 0.41), 140, 0.9)
    low = -0.028
    lay = lambda name, prof, m, k=n: lathe(name, [(r, z + low) for r, z in prof], m, k)
    # the flask's own outline, cut at the level
    out = [lay("brew", [(0, 0), (0.024, 0), (0.034, 0.003), (0.0395, 0.012), (0.041, 0.024), (0.0385, 0.038), (0.031, 0.051), (0.0295, 0.0525)], brew),
           lay("level", [(0.0295, 0.0525), (0.0275, 0.0545)], rim),
           lay("flask", [(0.0275, 0.0545), (0.021, 0.061), (0.0140, 0.069), (0.0115, 0.078), (0.0110, 0.094), (0.0150, 0.097), (0.0152, 0.102), (0.0115, 0.104), (0, 0.104)], glass),
           lay("cork", [(0, 0.1), (0.0098, 0.1), (0.0108, 0.117), (0.0095, 0.1185), (0, 0.1185)], cork, n // 2)]
    for i in range(2):
        out.append(tube("twine", [(math.cos(t) * 0.0127, math.sin(t) * 0.0127, 0.0775 + low + i * 0.0027) for t in [TAU * k / 18 for k in range(18)]], 0.0014, twine, True))
    a = -1.95
    way, side = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    at = lambda r, z, s=0.0: way * r + side * s + Vector((0, 0, z + low))
    out.append(tube("twine", [at(0.013, 0.079), at(0.0195, 0.075), at(0.0255, 0.0655), at(0.0275, 0.0600)], 0.0008, twine, fine=1 if fine else 0))
    # the tag lies out over the shoulder
    top, foot = at(0.0262, 0.0635), at(0.0438, 0.0405)
    down = (foot - top).normalized()
    off = side.cross(down).normalized()
    if off.dot(way) < 0:
        off = -off
    ring = [top + side * s + down * d for s, d in ((-0.0045, 0), (0.0045, 0), (0.0095, 0.006), (0.0095, 0.029), (-0.0095, 0.029), (-0.0095, 0.006))]
    out.append(loft("tag", [[q for q in ring], [q + off * 0.0009 for q in ring]], skin, 30))
    hole = [top + down * 0.0045 + off * 0.0012 + side * 0.0016 * math.cos(t) + down * 0.0016 * math.sin(t) for t in [TAU * k / 6 for k in range(6)]]
    if (hole[1] - hole[0]).cross(hole[2] - hole[1]).dot(off) < 0:
        hole = hole[::-1]
    out.append(faces("hole", [hole], look("hole", col=(0.05, 0.03, 0.015), rough=0.9)))
    return out


def sausage(fine):
    """A smoked sausage bent round in a horseshoe, tied off at both ends. It is held in the middle of the bend."""
    hide = mottled("casing", (0.215, 0.055, 0.024), (0.40, 0.140, 0.062), 85, 0.42, (1, 1, 0.6))
    fat = look("fat", col=(0.52, 0.27, 0.15), rough=0.5)
    twine = look("twine", col=(0.42, 0.30, 0.16))
    n, R, m = 18 if fine else 14, 0.066, 26 if fine else 20
    bend = math.radians(158)
    at = lambda t: Vector((R * math.cos(t) - R, 0.004 * math.sin(3 * t), R * math.sin(t)))
    rings = []
    for i in range(m + 1):
        t = -bend / 2 * 1.14 + bend * 1.14 * i / m
        near = min(i, m - i) / m
        r = 0.0170 * min(1, (near * 15 + 0.12)) ** 0.5 * (1 + 0.035 * math.sin(i * 1.9))
        out_, along = Vector((math.cos(t), 0, math.sin(t))), Vector((-math.sin(t), 0, math.cos(t)))
        side = along.cross(out_)
        c = at(t)
        rings.append([c + (out_ * math.cos(a) + side * math.sin(a)) * r * (1 + 0.02 * math.sin(4 * a + i)) for a in [TAU * k / n for k in range(n)]])
    out = [loft("sausage", rings, hide, 60)]
    for e, s in ((rings[0], -1), (rings[-1], 1)):
        c = sum((Vector(q) for q in e), Vector()) / n
        t = s * bend / 2 * 1.14
        way = Vector((-math.sin(t), 0, math.cos(t))) * s
        out.append(tube("end", [(*(c - way * 0.002), 1.0), (*(c + way * 0.005), 0.8), (*(c + way * 0.012 + Vector((0.002, 0, 0))), 1.5)], 0.0042, hide, fine=2 if fine else 1))
        x = way.cross(Vector((0, 1, 0))).normalized()
        out.append(tube("tie", [c + way * 0.004 + (x * math.cos(a) + Vector((0, 1, 0)) * math.sin(a)) * 0.0052 for a in [TAU * k / 10 for k in range(10)]], 0.0013, twine, True))
        out.append(tube("tail", [c + way * 0.004 + x * 0.005, c + way * 0.012 + x * 0.013, c + way * 0.018 + x * 0.010 + Vector((0, 0.006, 0))], 0.0010, twine))
    r = random.Random(5)
    for i in range(90 if fine else 40):  # lumps of fat under the skin
        t, a = r.uniform(-bend / 2, bend / 2), r.uniform(0, TAU)
        o, al = Vector((math.cos(t), 0, math.sin(t))), Vector((-math.sin(t), 0, math.cos(t)))
        nrm = o * math.cos(a) + al.cross(o) * math.sin(a)
        c, u, w = at(t) + nrm * 0.0170 * (1.004 + 0.035 * math.sin((t / (bend * 1.14) + 0.5) * m * 1.9)), al, nrm.cross(al)
        z = r.uniform(0.0006, 0.0015)
        q = [c + (u * math.cos(k) * z * 1.4 + w * math.sin(k) * z) for k in [TAU * j / 6 for j in range(6)]]
        if (q[1] - q[0]).cross(q[2] - q[1]).dot(nrm) < 0:
            q = q[::-1]
        out.append(faces("speck", [q], fat))
    return out


def bacon(fine):
    """A hand's length of smoked bacon: the rind, and fat and lean in turn."""
    rind = mottled("rind", (0.30, 0.135, 0.045), (0.48, 0.255, 0.105), 40, 0.45)
    fat = mottled("fat", (0.62, 0.44, 0.28), (0.70, 0.53, 0.37), 45, 0.42)
    lean = mottled("lean", (0.27, 0.045, 0.030), (0.44, 0.110, 0.070), 60, 0.45, (1, 1, 0.15))
    W, H = 0.040, 0.080  # half of how broad and how long it is; the layers lie across x
    n = 32 if fine else 20

    def ring(x, s):
        out_ = []
        for k in range(n):
            t = TAU * k / n
            c, d = math.cos(t), math.sin(t)
            y, z = math.copysign(abs(c) ** 0.42, c) * W * s, math.copysign(abs(d) ** 0.42, d) * H * s
            out_.append((x + 0.0022 * math.sin(z * 55 + 1) + 0.0012 * math.sin(y * 90), y * (1 + 0.05 * math.sin(z * 40)), z * (1 + 0.03 * math.sin(y * 70))))
        return out_
    cuts = [-0.0215, -0.0185, -0.0110, -0.0045, -0.0005, 0.0085, 0.0115, 0.0205]
    mats = [rind, fat, lean, fat, lean, fat, lean]
    out = []
    for i, m in enumerate(mats):
        s0, s1 = (0.965 if i == 0 else 1.0), (0.955 if i == len(mats) - 1 else 1.0)
        a, b = ring(cuts[i], s0), ring(cuts[i + 1], s1)
        polys = [[a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]] for k in range(n)]
        if i == 0:
            polys.append(a[::-1])
        if i == len(mats) - 1:
            polys.append(b)
        out.append(faces("layer", polys, m, 50, core=((cuts[i] + cuts[i + 1]) / 2 if 0 < i < len(mats) - 1 else 0, 0, 0)))
    return out


def venison(fine):
    """A joint with the bone in it, held by the bone: dark meat, a seam or two of fat, silver skin."""
    meat = mottled("venison", (0.115, 0.012, 0.010), (0.255, 0.040, 0.030), 34, 0.36, (1, 1, 0.28))
    fat = mottled("suet", (0.50, 0.36, 0.25), (0.66, 0.53, 0.40), 60, 0.45)
    bone = mottled("bone", (0.52, 0.42, 0.29), (0.68, 0.58, 0.44), 50, 0.5)
    n = 44 if fine else 22
    knots = ((0.030, 0.0135), (0.040, 0.020), (0.060, 0.029), (0.090, 0.042), (0.125, 0.053), (0.160, 0.056), (0.195, 0.050), (0.220, 0.037), (0.236, 0.018))
    prof = []
    for i in range(26 if fine else 13):  # round between the knots
        t = i / (25 if fine else 12) * (len(knots) - 1)
        j = min(int(t), len(knots) - 2)
        p = [knots[min(max(j + d, 0), len(knots) - 1)] for d in (-1, 0, 1, 2)]
        u = t - j
        prof.append(tuple(0.5 * (2 * p[1][q] + (p[2][q] - p[0][q]) * u + (2 * p[0][q] - 5 * p[1][q] + 4 * p[2][q] - p[3][q]) * u * u + (3 * p[1][q] - p[0][q] - 3 * p[2][q] + p[3][q]) * u**3) for q in (0, 1)))
    lump = lambda a, z: 1 + 0.10 * math.sin(a * 2 + z * 22) + 0.05 * math.sin(a * 5 - z * 40) + 0.03 * math.sin(a * 9 + z * 70)
    at = lambda a, z, r: (r * lump(a, z) * math.cos(a) * 1.12 + 0.10 * (z - 0.03), r * lump(a, z) * math.sin(a) * 0.80, z)
    out = [loft("joint", [[at(TAU * k / n, z, r) for k in range(n)] for z, r in prof], meat, 60)]
    rib = [(0.0025 * math.sin(z * 60), 0.002 * math.sin(z * 45 + 1)) for z in (-0.070, -0.062, -0.045, 0.0, 0.034)]
    out.append(loft("bone", [round_of(r, z, 14 if fine else 9, c) for (z, r), c in zip(((-0.070, 0.011), (-0.062, 0.0165), (-0.045, 0.0125), (0.0, 0.0108), (0.034, 0.0115)), rib)], bone, 50))
    # fat laid along it in strips
    for a0, w, z0, z1 in ((0.7, 0.42, 0.055, 0.215), (2.9, 0.26, 0.07, 0.20), (4.6, 0.18, 0.10, 0.225)):
        zs, us = span(z0, z1, 9 if fine else 6), (-1, -0.45, 0.45, 1)

        def strip(z, u):
            r = np.interp(z, [p[0] for p in prof], [p[1] for p in prof])
            t = (z - z0) / (z1 - z0)
            a = a0 + u * w * math.sin(math.pi * min(1, t * 0.9 + 0.08)) ** 0.7 * (1 + 0.25 * math.sin(z * 90)) + 0.8 * (z - z0)
            return at(a, z, r + (0.0016 if abs(u) < 0.9 else -0.0006))
        out.append(faces("fat", grid(strip, zs, us, True), fat, 60, core=(0.012, 0, 0.13)))
    return out


def hide(fine, wolf=False):
    """The skin of a deer rolled up, hair out, tied twice. Or a wolf's."""
    hair = mottled("hair", *(((0.040, 0.033, 0.027), (0.215, 0.175, 0.130), 34) if wolf else ((0.115, 0.044, 0.016), (0.245, 0.105, 0.040), 26)), 0.85, (1, 1, 0.35))
    white = look("spot", col=(0.10, 0.085, 0.07) if wolf else (0.42, 0.30, 0.19), rough=0.85)
    raw = mottled("raw", (0.46, 0.26, 0.19), (0.62, 0.42, 0.32), 50, 0.6)
    cord = look("cord", col=(0.42, 0.30, 0.16))
    L, turns, m = 0.165, 2.6, 110 if fine else 46
    R = lambda t: 0.013 + 0.036 * t  # how far out it is, from the first turn to the last
    zs = (-1.0, -0.62, -0.30, 0.0, 0.30, 0.62, 1.0)
    pinch = lambda z: 1 - 0.10 * math.exp(-(((abs(z) - 0.55) / 0.12) ** 2))

    def at(t, z, r):
        a = TAU * turns * t
        q = r * pinch(z) * (1 + 0.03 * math.sin(a * 3 + z * 4))
        return (q * math.cos(a), q * 0.94 * math.sin(a), L * z * (1 + 0.035 * math.sin(a * 1.7 + 2)))
    ts = [i / m for i in range(m + 1)]
    out = [faces("hair", [[at(a, y, R(a) + 0.006), at(b, y, R(b) + 0.006), at(b, z, R(b) + 0.006), at(a, z, R(a) + 0.006)] for a, b in zip(ts, ts[1:]) for y, z in zip(zs, zs[1:]) if b > 1 - 1.12 / turns], hair, 60, core=(0, 0, 0))]
    for z, s in ((-1.0, -1), (1.0, 1)):  # the ends: a spiral of skin and hair
        for r0, r1, k in ((0.0, 0.0035, raw), (0.0035, 0.0115, hair)):
            q = [[at(a, z, R(a) + r0), at(b, z, R(b) + r0), at(b, z, R(b) + r1), at(a, z, R(a) + r1)] for a, b in zip(ts, ts[1:])]
            out.append(faces("end", q, k, 60, core=(0, 0, 0)))
    edge = [at(1.0, z, R(1.0)) for z in zs]
    out.append(faces("edge", [[at(1.0, a, R(1.0) - 0.004), at(1.0, b, R(1.0) - 0.004), at(1.0, b, R(1.0) + 0.006), at(1.0, a, R(1.0) + 0.006)] for a, b in zip(zs, zs[1:])], raw, 60, core=(0, 0, 0)))
    r = random.Random(12)
    for i in range(46 if fine else 30):
        t, z = r.uniform(1 - 1.0 / turns, 0.97), r.uniform(-0.92, 0.92)
        s = r.uniform(0.0045, 0.0085)
        c = Vector(at(t, z, R(t) + 0.0066))
        nrm = Vector((c.x, c.y, 0)).normalized()
        u, w = nrm.cross(Vector((0, 0, 1))), Vector((0, 0, 1))
        q = [c + u * math.cos(k) * s + w * math.sin(k) * s * 1.3 for k in [TAU * j / (12 if fine else 8) for j in range(12 if fine else 8)]]
        if (q[1] - q[0]).cross(q[2] - q[1]).dot(nrm) < 0:
            q = q[::-1]
        out.append(faces("spot", [q], white))
    for z in (-0.55, 0.55):
        for d in (-0.0035, 0.0035):
            q = R(1.0) * pinch(z) * 1.03 + 0.0085
            out.append(tube("cord", [(q * math.cos(a), q * 0.95 * math.sin(a), L * z + d + 0.002 * math.sin(a * 2)) for a in [TAU * k / (26 if fine else 14) for k in range(26 if fine else 14)]], 0.0024, cord, True, fine=1 if fine else 0))
    return out


def torch(fine):
    """A peeled ash stick with strips of tarred linen wired round its head. Not alight: the game sets the flames on it."""
    n = 24 if fine else 12
    ash = mottled("peeled", (0.30, 0.17, 0.065), (0.55, 0.38, 0.19), 70, 0.6, (3, 3, 0.16))
    tar = mottled("tar", (0.085, 0.042, 0.018), (0.150, 0.082, 0.036), 130, 0.6)
    char = mottled("char", (0.005, 0.004, 0.003), (0.030, 0.019, 0.011), 130, 0.75)
    wire = mottled("wire", (0.075, 0.068, 0.062), (0.19, 0.11, 0.065), 140, 0.4)
    crook = lambda z: ((0.0075 * math.sin((z - 0.05) * 17) if z > 0.05 else 0.006 * math.sin((-0.05 - z) * 24) if z < -0.05 else 0.0),
                       (0.004 * math.sin((z - 0.05) * 25) if z > 0.05 else -0.003 * math.sin((-0.05 - z) * 30) if z < -0.05 else 0.0))
    rings = []
    for z, r in ((-0.160, 0.0115), (-0.156, 0.0148), (-0.125, 0.0160), (-0.095, 0.0138), (-0.050, 0.0145), (0.0, 0.0145), (0.050, 0.0145), (0.085, 0.0136), (0.112, 0.0168), (0.128, 0.0142), (0.175, 0.0132), (0.215, 0.0150), (0.262, 0.0140)):
        x, y = crook(z)
        rings.append(round_of(r, z, n, (x, y)))
    out = [loft("stick", rings, ash, 50)]
    cx, cy = crook(0.29)
    m = 30 if fine else 14
    rnd = random.Random(9)
    # strip over strip, each wound a little askew: z, radius
    bands = (((0.240, 0.0165), (0.248, 0.0235), (0.272, 0.0265), (0.276, 0.0225)), ((0.263, 0.0240), (0.270, 0.0305), (0.296, 0.0320), (0.300, 0.0270)),
             ((0.290, 0.0270), (0.297, 0.0318), (0.322, 0.0305), (0.327, 0.0260)), ((0.317, 0.0255), (0.324, 0.0300), (0.346, 0.0270), (0.355, 0.0180), (0.360, 0.0070)))
    for i, band in enumerate(bands):
        tilt, turn = (0.004, 0.0065, 0.006, 0.003)[i], i * 2.3
        rg = []
        for j, (z, r) in enumerate(band):
            ring = []
            for k in range(m):
                a = TAU * k / m
                q = r * (1 + 0.045 * math.sin(3 * a + i + j) + rnd.uniform(-0.025, 0.0))
                zz = z + (tilt * math.sin(a + turn) if 0.243 < z < 0.350 else 0.0)
                ring.append((cx + q * math.cos(a), cy + q * math.sin(a), min(zz, 0.360)))
            rg.append(ring)
        out.append(loft("wrap", rg, tar if i < 2 else char, 38))
    for z, r, t in ((0.2575, 0.0264, 0.003), (0.2625, 0.0268, -0.002), (0.3105, 0.0320, 0.004)):
        pts = [(cx + r * math.cos(a), cy + r * math.sin(a), z + t * math.sin(a)) for a in [TAU * k / (28 if fine else 14) for k in range(28 if fine else 14)]]
        out.append(tube("wire", pts, 0.0012, wire, True, fine=1 if fine else 0))
    if fine:  # creases in the char, so that the pen blackens it (a wash alone comes out grey)
        for i in range(17):
            z = 0.300 + i * 0.0033
            r = 0.0316 if z < 0.325 else 0.0306 - max(0, z - 0.338) * 0.55
            pts = [(cx + r * math.cos(q), cy + r * math.sin(q), z + 0.004 * math.sin(q + i * 1.7)) for q in [TAU * k / 24 for k in range(24)]]
            out.append(tube("crease", pts, 0.0010, look("soot", col=(0.001, 0.001, 0.001), rough=1.0), True))
    # loose ends: a: round, z: from, then how far out and down they hang
    for a, z, out_, fall, mat in ((-1.9, 0.262, 0.016, 0.040, tar), (0.5, 0.250, 0.010, 0.030, tar), (2.6, 0.290, 0.018, 0.028, tar), (-0.4, 0.345, 0.014, -0.016, char), (3.7, 0.340, 0.017, 0.004, char)):
        way, side = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        at = Vector((cx, cy, z)) + way * 0.022
        rg = []
        for t, w in ((0, 0.0055), (0.55, 0.0042), (1, 0.0007)):
            c = at + way * (0.006 + out_ * t) - Vector((0, 0, fall * t * t)) + side * 0.003 * math.sin(3 * t)
            rg.append([c - side * w, c + way * 0.0009, c + side * w, c - way * 0.0009])
        out.append(loft("end", rg, mat, 40))
    return out


# ---- flowers and weeds: grown flat in x and y, stems along y, and stood up along the fist for the hand


def blade_leaf(out, p, d, l, w, m, n, face=(0, 0, 1), droop=0.18, cup=0.3, teeth=0.0, broad=0.8):
    """A leaf or petal from p along d, its upper side towards `face`."""
    d = Vector(d).normalized()
    s = d.cross(Vector(face)).normalized()
    u = s.cross(d)
    L, M, R = [], [], []
    for i in range(n + 1):
        t = i / n
        ww = w * max(0.04, math.sin(math.pi * min(1, t * 0.9 + 0.06))) ** broad
        lead = 0.0
        if teeth and 0 < i < n:
            ww *= 1 + (teeth if i % 2 else -teeth)
            lead = l / n * 0.45 if i % 2 else -l / n * 0.15
        c = Vector(p) + d * l * t - u * (droop * l * t * t)
        L.append(c - s * ww + u * ww * cup + d * lead)
        M.append(c)
        R.append(c + s * ww + u * ww * cup + d * lead)
    polys = []
    for i in range(n):
        polys += [[L[i], M[i], M[i + 1], L[i + 1]], [M[i], R[i], R[i + 1], M[i + 1]]]
    out.append(faces("leaf", polys, m, 80))


def stand(out, fine):
    if not fine:
        for o in out:
            o.matrix_world = Matrix.Rotation(math.pi / 2, 4, "X") @ o.matrix_world
    return out


def stem_path(pts, k):
    """Points along a smooth line through pts."""
    p = [Vector(q) for q in pts]
    p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        for j in range(k):
            t = j / k
            a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3))
    return out + [p[-2]]


def stalk(out, path, r, m, fine, thin=0.55):
    n = len(path) - 1
    out.append(tube("stem", [(*q, 1 - (1 - thin) * i / n) for i, q in enumerate(path)], r, m, fine=2 if fine else 0))


def poppies(fine):
    """Seven field poppies and a few cornflowers, picked and held loose."""
    green = look("stem", col=(0.11, 0.17, 0.045)), look("leaf", col=(0.085, 0.15, 0.050)), look("leaf2", col=(0.14, 0.21, 0.085))
    red = mottled("poppy", (0.58, 0.030, 0.008), (0.76, 0.085, 0.012), 45, 0.55)
    black, blue = look("heart", col=(0.014, 0.008, 0.018)), mottled("blue", (0.030, 0.085, 0.48), (0.085, 0.19, 0.70), 90, 0.6)
    violet, pod = look("violet", col=(0.10, 0.025, 0.24)), look("pod", col=(0.19, 0.25, 0.09))
    r, out = random.Random(21), []
    heads = [(-0.105, 0.150, 0.010), (-0.052, 0.205, -0.004), (0.004, 0.160, 0.026), (0.050, 0.218, 0.000), (0.100, 0.158, 0.012), (-0.040, 0.112, 0.030), (0.052, 0.104, 0.028)]
    blues = [(-0.092, 0.213, -0.006), (0.000, 0.240, -0.010), (0.112, 0.208, 0.004), (-0.120, 0.095, 0.004)]

    def rise(i, end):
        x0, z0 = r.uniform(-0.011, 0.011), r.uniform(-0.008, 0.008)
        e = Vector(end)
        low = (-e.x * 0.14 + r.uniform(-0.008, 0.008), -0.078 + r.uniform(-0.018, 0.012), z0 - 0.004)
        mid = (x0 * 0.6 + e.x * 0.40 + r.uniform(-0.012, 0.012), e.y * 0.52, z0 + e.z * 0.4)
        path = stem_path([low, (x0 * 0.6, 0.0, z0), mid, e - Vector((e.x * 0.08, 0.012, 0.008))], 4 if fine else 2)
        path.append(e)
        stalk(out, path, 0.00165, green[0], fine)
        return path

    for i, h in enumerate(heads):
        path = rise(i, h)
        c = Vector(h)
        face = Vector((c.x * 2.2 + r.uniform(-0.25, 0.25), r.uniform(0.15, 0.75), 1.0)).normalized()
        u = face.orthogonal().normalized()
        v = face.cross(u)
        turn = r.uniform(0, TAU)
        size = r.uniform(0.027, 0.032)
        for k in range(4):
            a = turn + k * TAU / 4
            d = u * math.cos(a) + v * math.sin(a)
            petal(out, c + face * (0.0012 * (k % 2)), d, face, size * (1 if k % 2 == 0 else 0.92), size * (0.92 if k % 2 == 0 else 0.80), 0.42 + r.uniform(-0.1, 0.2), red, fine, r)
        rg = [[c + face * z + (u * math.cos(t) + v * math.sin(t)) * q for t in [TAU * k / 8 for k in range(8)]] for q, z in ((0.0118, 0.0045), (0.0092, 0.0085), (0.004, 0.0108))]
        out.append(loft("heart", rg, black, 60))
        for k in range(14 if fine else 9):  # the dark ring of stamens
            a = k * TAU / (14 if fine else 9) + r.uniform(-0.15, 0.15)
            d = u * math.cos(a) + v * math.sin(a)
            w, e = face.cross(d) * 0.0017, c + d * r.uniform(0.0145, 0.0180) + face * 0.0085
            out.append(faces("stamen", [[c + d * 0.006 + face * 0.0065 - w * 0.5, e - w, e + w, c + d * 0.006 + face * 0.0065 + w * 0.5]], black, 80))
        if i in (0, 3, 4, 2):
            j = len(path) // 2
            s = 1 if i % 2 else -1
            blade_leaf(out, path[j], (s * 0.8, 0.75, 0.15), r.uniform(0.042, 0.055), 0.0085, green[1 + i % 2], 10 if fine else 6, droop=0.25, teeth=0.42)
    for i, h in enumerate(blues):
        path = rise(i + 7, h)
        c = Vector(h)
        face = Vector((c.x * 2.5, r.uniform(0.3, 0.7), 1.0)).normalized()
        u = face.orthogonal().normalized()
        v = face.cross(u)
        rg = [[c + face * z + (u * math.cos(t) + v * math.sin(t)) * q for t in [TAU * k / 6 for k in range(6)]] for q, z in ((0.002, -0.014), (0.0058, -0.008), (0.0042, -0.001))]
        out.append(loft("cup", rg, pod, 60))
        for k in range(10):
            a = k * TAU / 10 + r.uniform(-0.1, 0.1)
            d = u * math.cos(a) + v * math.sin(a)
            p, e, side = c, c + d * r.uniform(0.015, 0.019) + face * r.uniform(0.002, 0.007), face.cross(d) * 0.0046
            mid = p.lerp(e, 0.72)
            out.append(faces("ray", [[p, mid + side, e + side * 0.55, mid.lerp(e, 0.35)], [p, mid.lerp(e, 0.35), e - side * 0.55, mid - side]], blue, 80))
        for k in range(6):
            a = k * TAU / 6 + 0.4
            d = u * math.cos(a) + v * math.sin(a)
            out.append(faces("floret", [[c + face * 0.001, c + d * 0.008 + face * 0.009 + face.cross(d) * 0.0018, c + d * 0.008 + face * 0.009 - face.cross(d) * 0.0018]], violet, 80))
        for j, s in ((len(path) // 2, 1), (len(path) * 2 // 3, -1)):
            blade_leaf(out, path[j], (s * 0.5, 0.9, 0.1), 0.048, 0.0028, green[2], 5 if fine else 3, droop=0.12)
    # two buds, one nodding
    for end, nod in (((-0.133, 0.190, 0.0), -1), ((0.140, 0.116, 0.008), 1)):
        path = rise(11, end)
        e = Vector(end)
        hook = [e, e + Vector((nod * 0.006, 0.010, 0)), e + Vector((nod * 0.015, 0.006, 0)), e + Vector((nod * 0.017, -0.004, 0))]
        stalk(out, hook, 0.0010, green[0], fine, 0.9)
        q = hook[-1]
        rg = [[(q.x + w * math.cos(t), q.y - z, q.z + w * math.sin(t)) for t in [-TAU * k / 8 for k in range(8)]] for w, z in ((0.0012, -0.001), (0.0055, 0.004), (0.0062, 0.011), (0.0038, 0.017), (0.0004, 0.020))]
        out.append(loft("bud", rg, pod, 70))
    return stand(out, fine)


def petal(out, c, d, face, L, W, cup, m, fine, r):
    """A broad poppy petal: narrow at the heart, round and a little ragged at the rim."""
    side = face.cross(d).normalized()
    us, vs = span(0, 1, 7 if fine else 3), span(-1, 1, 10 if fine else 4)
    wav = [r.uniform(-1, 1) for _ in range(9)]

    def f(u, v):
        w = W * u**0.55 * (1 - 0.10 * u**4)
        far = L * u * (1 - 0.30 * v**4 * u - 0.08 * v * v * u - (0.07 * wav[int((v + 1) * 3.9)] if u == 1 else 0))
        lift = L * cup * u * u + 0.0022 * u * math.sin(v * 4 + wav[0] * 3) + 0.10 * W * v * v * u
        return c + d * far + side * (w * v) + face * lift

    out.append(faces("petal", grid(f, us, vs), m, 80))


def chamomile(fine):
    """Fourteen little daisies with feathery leaves."""
    green = look("stem", col=(0.25, 0.33, 0.090)), look("leaf", col=(0.20, 0.32, 0.085))
    white, yellow = look("ray", col=(0.86, 0.84, 0.74), rough=0.6), mottled("disc", (0.72, 0.38, 0.006), (0.88, 0.55, 0.015), 300, 0.7)
    r, out = random.Random(31), []
    heads = [(-0.108, 0.118), (-0.082, 0.168), (-0.040, 0.138), (-0.046, 0.204), (-0.006, 0.174), (0.008, 0.234), (0.036, 0.138), (0.040, 0.202), (0.080, 0.166), (0.112, 0.126), (0.000, 0.108), (-0.098, 0.222), (0.092, 0.220), (0.066, 0.094)]
    for i, (x, y) in enumerate(heads):
        c = Vector((x, y, r.uniform(-0.006, 0.026)))
        x0, z0 = r.uniform(-0.010, 0.010), r.uniform(-0.008, 0.008)
        low = (-x * 0.22 + r.uniform(-0.008, 0.008), -0.072 + r.uniform(-0.018, 0.012), z0)
        path = stem_path([low, (x0 * 0.6, 0.004, z0), (x * 0.45 + r.uniform(-0.01, 0.01), y * 0.55, (z0 + c.z) / 2), c - Vector((x * 0.06, 0.010, 0.006))], 3 if fine else 2)
        path.append(c)
        stalk(out, path, 0.00125, green[0], fine, 0.65)
        face = Vector((x * 2.0 + r.uniform(-0.25, 0.25), r.uniform(0.0, 0.5), 1.0)).normalized()
        u = face.orthogonal().normalized()
        v = face.cross(u)
        turn = r.uniform(0, TAU)
        for k in range(12):
            a = turn + k * TAU / 12 + r.uniform(-0.08, 0.08)
            d = u * math.cos(a) + v * math.sin(a)
            s, L = face.cross(d), r.uniform(0.0180, 0.0205)
            p0, p1, p2 = c + d * 0.004, c + d * L * 0.68 + face * 0.0008, c + d * L - face * 0.0022
            out.append(faces("ray", [[p0, p1 - s * 0.0042, p1 + s * 0.0042], [p1 - s * 0.0042, p2 - s * 0.0025, p2 + s * 0.0025, p1 + s * 0.0042]], white, 80))
        rg = [[c + face * z + (u * math.cos(t) + v * math.sin(t)) * q for t in [TAU * k / 8 for k in range(8)]] for q, z in ((0.0074, 0.0006), (0.0062, 0.0058), (0.0030, 0.0090))]
        out.append(loft("disc", rg, yellow, 70))
    # the leaves: a thin rib with threads off it
    for k in range(24):
        x = r.uniform(-0.055, 0.055)
        p = Vector((x * 0.7, r.uniform(0.030, 0.135) - abs(x) * 0.2, r.uniform(-0.012, 0.010)))
        d = Vector((x * 14 + r.uniform(-0.3, 0.3), 0.9, r.uniform(-0.2, 0.3))).normalized()
        L, s = r.uniform(0.030, 0.045), d.cross(Vector((0, 0, 1))).normalized()
        blade_leaf(out, p, d, L, 0.0015, green[1], 2, droop=0.15)
        for j in range(1, 4):
            q = p + d * L * j / 4.2
            for t in (-1, 1):
                e = q + (s * t * 0.8 + d * 0.7).normalized() * L * 0.30 * (1 - j / 6)
                out.append(faces("thread", [[q - d * 0.0012, e, q + d * 0.0012]], green[1], 80))
    return stand(out, fine)


def iron(fine):
    """A bar of iron as a smith buys it, drawn out under the hammer: no two of its faces are quite flat."""
    m = mottled("bar", (0.074, 0.068, 0.065), (0.125, 0.068, 0.040), 62, 0.55)
    dark = look("cut", col=(0.030, 0.026, 0.024), rough=0.9)
    r, rings, n = random.Random(3), [], 19
    for i in range(n):
        z = -0.23 + 0.46 * i / (n - 1)
        end = 0.93 if i in (0, n - 1) else 1.0
        w, t = 0.0185 * end * (1 + r.uniform(-0.035, 0.035)), 0.0095 * end * (1 + r.uniform(-0.07, 0.07))
        x, y, a = 0.0012 * math.sin(z * 17), 0.0022 * math.cos(z * 9), r.uniform(-0.03, 0.03)
        ring = [(-1, -0.55), (-0.82, -1), (0.82, -1), (1, -0.55), (1, 0.55), (0.82, 1), (-0.82, 1), (-1, 0.55)]
        rings.append([(x + u * w * math.cos(a) - v * t * math.sin(a), y + u * w * math.sin(a) + v * t * math.cos(a), z) for u, v in ring])
    out = [loft("bar", rings, m, 40)]
    # Bohdan's mark, struck near one end: three strokes.
    for (x0, z0), (x1, z1) in (((-0.006, 0.182), (-0.006, 0.204)), ((-0.006, 0.193), (0.005, 0.204)), ((-0.006, 0.193), (0.005, 0.182))):
        d = Vector((x1 - x0, 0, z1 - z0)).normalized()
        s = Vector((-d.z, 0, d.x)) * 0.0013
        a, b = Vector((x0, -0.0122, z0)), Vector((x1, -0.0122, z1))
        q = [a - s, b - s, b + s, a + s]
        if (q[1] - q[0]).cross(q[2] - q[1]).y > 0:
            q = q[::-1]
        out.append(faces("mark", [q], dark))
    return out


def key(fine):
    """A plain iron key as long as a hand is wide: a ring to hang it by, a stem with a collar, and a bit with a ward cut out of it."""
    m = mottled("key", (0.088, 0.082, 0.078), (0.120, 0.070, 0.042), 120, 0.5)
    n = 28 if fine else 18
    ring = [(0.0175 * math.sin(a) * (1 + 0.10 * math.cos(a) ** 2), 0.0, -0.034 - 0.0150 * math.cos(a), 1.0 + 0.12 * math.cos(a)) for a in np.linspace(0, TAU, n, endpoint=False)]
    stem = [(0, 0, z, r) for z, r in ((-0.021, 1.25), (-0.016, 1.0), (0.030, 0.96), (0.078, 0.94), (0.087, 0.90))]
    prof = [(0.0036, -0.016), (0.0062, -0.0150), (0.0066, -0.0125), (0.0046, -0.0105), (0.0058, -0.0085), (0.0056, -0.0060), (0.0036, -0.0045)]
    out = [tube("ring", ring, 0.0031, m, True, 2 if fine else 1), tube("stem", stem, 0.0038, m, fine=2 if fine else 1), lathe("collar", prof, m, 14)]
    side = [(0.002, 0.054), (0.0235, 0.053), (0.0240, 0.0605), (0.0120, 0.0610), (0.0120, 0.0655), (0.0240, 0.0660), (0.0238, 0.0745), (0.0170, 0.0750), (0.0165, 0.0790), (0.002, 0.0785)]
    t = 0.0020
    front, back = [(x, -t, z) for x, z in side], [(x, t, z) for x, z in side]
    k = len(side)
    v = [tuple(p) for p in front + back]
    f = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))] + [(i, i + k, (i + 1) % k + k, (i + 1) % k) for i in range(k)]
    bit = mesh("bit", v, f, m)
    bm = bmesh.new()
    bm.from_mesh(bit.data)
    bmesh.ops.triangulate(bm, faces=[q for q in bm.faces if len(q.verts) > 4])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(bit.data)
    bm.free()
    for p in bit.data.polygons:
        p.use_smooth = False
    return out + [bit]


def nettles(fine):
    """Five stems, toothed leaves in pairs."""
    stem = look("stem", col=(0.15, 0.20, 0.060))
    greens = look("nettle", col=(0.040, 0.105, 0.030)), look("nettle2", col=(0.070, 0.145, 0.038))
    rib, seed = look("rib", col=(0.16, 0.25, 0.085)), look("seed", col=(0.24, 0.27, 0.10))
    r, out = random.Random(41), []
    for i, (x, y, z) in enumerate(((-0.135, 0.190, 0.000), (-0.070, 0.265, -0.010), (0.004, 0.295, 0.004), (0.078, 0.250, -0.006), (0.140, 0.178, 0.006))):
        x0, z0 = (i - 2) * 0.0050, r.uniform(-0.007, 0.007)
        low = (-x * 0.18, -0.078 + r.uniform(-0.016, 0.012), z0)
        path = stem_path([low, (x0, 0.004, z0), (x * 0.45, y * 0.52, (z + z0) / 2), (x, y, z)], 5 if fine else 3)
        stalk(out, path, 0.0022, stem, fine, 0.45)
        n = len(path) - 1
        for k, t in enumerate((0.47, 0.63, 0.79, 0.92)):
            j = t * n
            p = path[int(j)].lerp(path[min(n, int(j) + 1)], j - int(j))
            d = (path[min(n, int(j) + 1)] - path[int(j)]).normalized()
            side = d.cross(Vector((0, 0, 1))).normalized()
            front = side.cross(d)
            turn = (k % 2) * 1.0 + i * 0.5
            L = (0.072, 0.064, 0.052, 0.038)[k] * r.uniform(0.9, 1.1)
            for s in (-1, 1):
                lean = side * s * math.cos(turn * 0.8) + front * s * math.sin(turn * 0.8)
                way = lean + d * (0.25 + 0.25 * k) + Vector((0, 0, 0.1))
                q = p + way.normalized() * 0.008
                stalk(out, [p, q], 0.0009, stem, False, 0.8)
                blade_leaf(out, q, way, L, L * 0.31, greens[(i + k) % 2], 12 if fine else 8, face=(r.uniform(-0.25, 0.25), 0.15, 1), droop=0.22, cup=0.22, teeth=0.30, broad=1.0)
                if fine:
                    a, u = way.normalized(), Vector((0, 0, 1))
                    out.append(tube("rib", [q + a * L * w - (u - a * a.dot(u)).normalized() * (0.22 * L * w * w) + u * 0.0006 for w in (0, 0.25, 0.5, 0.75)], 0.00055, rib, fine=0))
        blade_leaf(out, path[-1], (x * 2 - 0.2, 1, 0.2), 0.022, 0.007, greens[1], 8 if fine else 6, teeth=0.22)
        blade_leaf(out, path[-1], (x * 2 + 0.25, 0.9, 0.3), 0.019, 0.006, greens[0], 8 if fine else 6, teeth=0.22)
    return stand(out, fine)


# Which way it is looked at from, what is up, and how far it is turned.
THINGS = {
    "bow": (bow, (1, 0, 0), (0, 0, 1), -40), "arrows": (arrows, (0, 0, 1), (0, 1, 0), -20), "sword": (lambda _: ours("sword", 0.38), (0, -1, 0), (0, 0, 1), -42), "messer": (lambda _: ours("messer", 0.45), (0, -1, 0), (0, 0, 1), -42),
    "old": (lambda _: ours("old", 0.75, "old"), (0, -1, 0), (0, 0, 1), -42), "iron": (iron, (0.30, -1, 0.22), (0, 0, 1), -40), "key": (key, (0.12, -1, 0.10), (0, 0, 1), -46),
    "arming": (lambda _: ours("arming", 0.40, "arms"), (0, -1, 0), (0, 0, 1), -42), "round": (lambda _: ours("round", 0.55, "arms"), (0.28, 1, 0.10), (0, 0, 1), 0),
    "apples": (apples, (0.2, -1, 0.55), (0, 0, 1), 0), "loaf": (loaf, (0.55, -1, 0.62), (0, 0, 1), 0), "flask": (flask, (0.2, -1, 0.28), (0, 0, 1), 0), "herbs": (herbs, (0, 0, 1), (0, 1, 0), -12),
    "cheese": (cheese, (0.80, 0.55, -0.30), (0, 1, 0), -18), "ale": (ale, (0.1, -1, 0.62), (0, 0, 1), 0), "knife": (knife, (0.12, -1, 0.06), (0, 0, 1), -40),
    "whetstone": (whetstone, (0.95, -1, 0.12), (0, 0, 1), -38), "horseshoe": (horseshoe, (0.32, -1, 0.16), (0, 0, 1), -18), "salve": (salve, (0.15, -1, 0.32), (0, 0, 1), 0),
    "draught": (draught, (0.2, -1, 0.28), (0, 0, 1), 0), "poppies": (poppies, (0, 0, 1), (0, 1, 0), -8), "chamomile": (chamomile, (0, 0, 1), (0, 1, 0), 10),
    "nettles": (nettles, (0, 0, 1), (0, 1, 0), -10),
    "torch": (torch, (0.1, -1, -0.08), (0, 0, 1), -40),
    "sausage": (sausage, (0.1, -1, 0.12), (0, 0, 1), 70), "bacon": (bacon, (0.62, -1, 0.30), (0, 0, 1), -28),
    "venison": (venison, (0.25, -1, 0.10), (0, 0, 1), -42), "hide": (hide, (0.45, -1, 0.62), (0, 0, 1), 62),
    "mug": (lambda fine: ale(fine, False), (0.1, -1, 0.62), (0, 0, 1), 0), "pelt": (lambda fine: hide(fine, True), (0.45, -1, 0.62), (0, 0, 1), 62),
}


def ware(name):
    """One of tools/scans.py's, standing, with its own paint."""
    import scans

    Image.MAX_IMAGE_PIXELS = None
    i, f = list(scans.WARES).index(name), KEEP / f"ware_{name}.png"
    Image.open("things/wares_paint.webp").convert("RGB").crop((i % 4 * 1024, i // 4 * 1024, i % 4 * 1024 + 1024, i // 4 * 1024 + 1024)).save(f)
    s = np.load(scans.KEEP / f"{name}.npz")
    p, uv = s["pos"].reshape(-1, 3), s["uv"].reshape(-1, 2)
    if name in ("spoon", "pan"):  # the long way up the page
        p = p[:, [0, 2, 1]] * (1, -1, 1)
    at, index = np.unique(p.round(5), axis=0, return_inverse=True)
    me = bpy.data.meshes.new(name)
    me.from_pydata([(a, -c, b) for a, b, c in at], [], [t for t in index.reshape(-1, 3).tolist() if len(set(t)) == 3])
    keep = np.array([len(set(t)) == 3 for t in index.reshape(-1, 3).tolist()])
    me.uv_layers.new(name="paint").data.foreach_set("uv", uv.reshape(-1, 3, 2)[keep].ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(look("ware_" + name, f, rough=0.45))
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    return [o]


WARE_VIEWS = {"plate": (0.2, -1, 1.1), "board": (0.35, -1, 1.0), "bowl": (0.2, -1, 0.75), "roll": (0.3, -1, 0.6), "pear": (0.4, -1, 0.5), "spoon": (0.35, -1, 0.25), "pan": (0.5, -1, 0.15), "onion": (0.2, -1, 0.35)}
WARE_ROLLS = {"spoon": -35, "pan": -35, "board": -20}
for _n in ("jug", "bottle", "beaker", "tankard", "goblet", "bowl", "plate", "spoon", "board", "onion", "pear", "roll", "candlestick", "crock", "pan"):
    THINGS[_n] = (lambda _, n=_n: ware(n), WARE_VIEWS.get(_n, (0.3, -1, 0.42)), (0, 0, 1), WARE_ROLLS.get(_n, 0))
MODELS = ("apples", "loaf", "flask", "herbs", "cheese", "ale", "knife", "whetstone", "horseshoe", "salve", "draught", "poppies", "chamomile", "nettles", "torch", "sausage", "bacon", "venison", "hide", "mug", "pelt", "iron", "key")
ACROSS, DOWN = 4, 6  # squares of the sheet, filled in the order of MODELS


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


def models(only=()):
    size = 512
    sheet = np.zeros((size * DOWN, size * ACROSS, 3), np.float32)
    if only:
        sheet = np.asarray(Image.open(OUT / "things_albedo.jpg"), np.float32) / 255
    sc.render.engine, sc.cycles.device = "CYCLES", "CPU"
    w = bpy.data.worlds.get("w") or bpy.data.worlds.new("w")
    sc.world = w
    for n, name in enumerate(MODELS):
        if only and name not in only:
            continue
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
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.006 if name not in ("herbs", "poppies", "chamomile", "nettles", "torch") else 0.002)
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
        x, y = n % ACROSS, n // ACROSS
        sheet[y * size : (y + 1) * size, x * size : (x + 1) * size] = a
        l = o.data.uv_layers["paint"]
        for q in l.data:
            q.uv = ((q.uv[0] + x) / ACROSS, (q.uv[1] + DOWN - 1 - y) / DOWN)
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
    named = [k for k in want if k in THINGS]
    if not want or "models" in want:
        models(named)
    if not want or "renders" in want or named:
        for k in named or THINGS:
            render(k)
