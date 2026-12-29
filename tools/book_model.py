"""The book the menus are in: covers, the edges of its leaves, brass corners and the ribbons one points at. From the repo root:

    python3 /home/claude/work/hh/bl.py - tools/book_model.py

Everything but the two open pages is painted once with its light on it, into book/book_paint.jpg, so the game only has to
show it. For the pages it writes how the light falls on them (tools/cache/book), for tools/book_art.py. Metres, the reader
looks along +y here; in the game that is -z. The parts are Left, Right, Spine and one for each ribbon.
"""

import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

PW, PH = 0.54, 0.72  # one page
TILT = math.radians(5)  # each page leans towards the reader
RIBBONS = [("Inventory", (0.50, 0.085, 0.055)), ("Armour", (0.40, 0.215, 0.05)), ("Map", (0.10, 0.19, 0.36)), ("Quests", (0.20, 0.075, 0.19)), ("Settings", (0.12, 0.26, 0.13))]
FIRST, APART, TUCK, LONG, TALL = 0.262, 0.118, 0.055, 0.228, 0.0835
SHEETS = 16
OUT, KEEP = Path("book"), Path("tools/cache/book")
WIDE, HIGH = 2048, 1024
sc = bpy.context.scene


def new(name, v, f, m, uv=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    if uv:
        l = me.uv_layers.new(name="own")
        for p in me.loops:
            l.data[p.index].uv = uv[p.vertex_index]
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    return o


def add(m, kind, **k):
    n = m.node_tree.nodes.new(kind)
    for a, b in k.items():
        setattr(n, a, b)
    return n


def stuff(name, col, rough, metal=0.0, scale=60, amount=0.3, dist=0.001, vary=0.25):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    L, p = m.node_tree.links, m.node_tree.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value, p.inputs["Metallic"].default_value = rough, metal
    at = add(m, "ShaderNodeTexCoord")
    fine, broad = add(m, "ShaderNodeTexNoise"), add(m, "ShaderNodeTexNoise")
    for n, s, d in ((fine, scale, 8), (broad, 9, 6)):
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = s, d
        L.new(at.outputs["Object"], n.inputs["Vector"])
    b = add(m, "ShaderNodeBump")
    b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = amount, dist
    L.new(fine.outputs[0], b.inputs["Height"])
    L.new(b.outputs[0], p.inputs["Normal"])
    r = add(m, "ShaderNodeValToRGB")
    for e, at_, k in zip(r.color_ramp.elements, (0.3, 0.72), (1 - vary * 1.6, 1 + vary)):
        e.position, e.color = at_, (*[c * k for c in col], 1)
    L.new(broad.outputs[0], r.inputs[0])
    L.new(r.outputs[0], p.inputs["Base Color"])
    return m


def across(u, back=0.0):
    """u metres from the middle of the book, on a leaf `back` metres behind the open one."""
    return u * math.cos(TILT), -(u * math.sin(TILT) - back)


def rim(side, i, m):
    """The part of a leaf that shows past the one before it: a strip along each of its three open edges."""
    r = random.Random(i * 3 + side)
    a, b, c = (r.uniform(0, 6) for _ in range(3))
    out, back = 0.0011 * i + 0.0006 * (i % 3), 0.0021 * i
    wide = lambda t: PW + out * (1 + 0.35 * math.sin(t * 3.5 + a) + 0.2 * math.sin(t * 8.5 + b))
    high = PH / 2 + out * 0.6
    v, f = [], []
    for edge in ("top", "side", "bottom"):
        start = len(v)
        n = 24 if edge == "side" else 18
        for k in range(n + 1):
            for deep in (0.0, 0.008):
                if edge == "side":
                    t = 1 - 2 * k / n
                    u, z = wide(t) - deep, t * high
                else:
                    t = 1 if edge == "top" else -1
                    u, z = wide(t) * (k / n if t > 0 else 1 - k / n), t * (high - deep)
                x, y = across(u, back - 0.0005 * math.sin(z * 7 + c) * (u / PW) ** 3)
                v.append((side * x, y, z + out * 0.25 * math.sin(u * 11 + b)))
        for k in range(n):
            j = start + 2 * k
            q = (j, j + 1, j + 3, j + 2)
            f.append(q if side > 0 else q[::-1])
    return new("sheet", v, f, m)


def box(name, x0, x1, y0, y1, z0, z1, m, bev):
    v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    o = new(name, v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m)
    b = o.modifiers.new("b", "BEVEL")
    b.width, b.segments = bev, 3
    return o


def settle(o):
    """Modifiers and place worked into the mesh itself."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    me.transform(o.matrix_world)
    if o.matrix_world.determinant() < 0:
        me.flip_normals()
    o.modifiers.clear()
    o.data = me
    o.matrix_world.identity()


def hollow(o):
    """A cover's inner side, down to the part that shows round the leaves."""
    b = bmesh.new()
    b.from_mesh(o.data)
    big = [f for f in b.faces if f.normal.y < -0.9 and f.calc_area() > 0.02]
    bmesh.ops.inset_region(b, faces=big, thickness=0.05)
    bmesh.ops.delete(b, geom=big, context="FACES")
    # Cut at the corners, so that it lies on the sheet as four strips and not as one big frame.
    mid = sum((v.co.x for v in b.verts)) / len(b.verts)

    def which(f):
        c = f.calc_center_median()
        u, w = (c.x - mid) / (PW / 2), c.z / (PH / 2)
        return (abs(u) > abs(w), (u if abs(u) > abs(w) else w) > 0, f.normal.y > 0.5)

    bmesh.ops.split_edges(b, edges=[e for e in b.edges if len(e.link_faces) == 2 and which(e.link_faces[0]) != which(e.link_faces[1])])
    b.to_mesh(o.data)
    b.free()


def islands(me, l):
    """Faces that lie side by side on the sheet as they do on the thing."""
    group = list(range(len(me.polygons)))

    def top(i):
        while group[i] != i:
            i = group[i]
        return i

    edges = {}
    for p in me.polygons:
        loops = list(p.loop_indices)
        for a, b in zip(loops, loops[1:] + loops[:1]):
            ends = sorted((me.loops[k].vertex_index, round(l.data[k].uv[0], 5), round(l.data[k].uv[1], 5)) for k in (a, b))
            other = edges.setdefault(tuple(ends), p.index)
            group[top(p.index)] = top(other)
    out = {}
    for p in me.polygons:
        out.setdefault(top(p.index), []).append(p.index)
    return out.values()


def arrange(parts):
    """Lays every piece of the skin out on the sheet in rows, the writing on the ribbons largest."""
    pieces = []
    for o in parts:
        l, me = o.data.uv_layers["paint"], o.data
        for island in islands(me, l):
            loops = [i for f in island for i in me.polygons[f].loop_indices]
            at = np.array([l.data[i].uv for i in loops])
            real = np.array([me.vertices[me.loops[i].vertex_index].co for i in loops])
            # Metres a unit of the sheet stands for here.
            d, r = at - at.mean(0), real - real.mean(0)
            at = d * math.sqrt((r**2).sum() / max((d**2).sum(), 1e-12))
            _, axes = np.linalg.eigh(np.cov(at.T))
            at = at @ axes[:, ::-1]
            if o.name.startswith("Ribbon"):
                at = np.array([o.data.uv_layers["own"].data[i].uv for i in loops]) * (0.310, TALL)
            big = sum(me.polygons[f].area for f in island) > 0.1
            at = (at - at.min(0)) * (2.4 if o.name.startswith("Ribbon") else 0.30 if big else 1.0)
            pieces.append([l, loops, at, at.max(0)])
    pieces.sort(key=lambda p: -p[3][1])
    gap = 7
    lo, hi, kept = 1.0, 20000.0, None
    for _ in range(40):
        k = (lo + hi) / 2  # pixels to a metre
        x = y = tall = 0.0
        spots, fits = [], True
        for _, _, _, (w, h) in pieces:
            w, h = w * k + gap, h * k + gap
            if x + w > WIDE:
                x, y, tall = 0.0, y + tall, 0.0
            fits &= w <= WIDE and y + h <= HIGH
            spots.append((x + gap / 2, y + gap / 2))
            x, tall = x + w, max(tall, h)
        lo, hi = (k, hi) if fits else (lo, k)
        kept = (k, spots) if fits else kept
    k, spots = kept
    print("SHEET %.1f pixels to a millimetre" % (k / 1000))
    for (l, loops, at, _), spot in zip(pieces, spots):
        for i, q in zip(loops, at):
            l.data[i].uv = ((q[0] * k + spot[0]) / WIDE, (q[1] * k + spot[1]) / HIGH)


def cloth(word, col):
    W, H = 1280, 460
    rng = np.random.default_rng(len(word) * 7)
    y, x = np.mgrid[0:H, 0:W]
    weave = 0.93 + 0.07 * np.sin(x * 0.9 + (y // 4 % 2) * 3.14) * np.sin(y * 0.8)
    a = np.array(col) * (weave * (0.90 + 0.10 * np.sin(x * 0.004 + 1) * np.cos(y * 0.011)) * (1 + rng.normal(0, 0.035, (H, W))))[..., None]
    ink = Image.new("L", (W, H))
    d = ImageDraw.Draw(ink)
    size = 188
    face = lambda s: ImageFont.truetype(str(OUT / "fonts" / "Almendra-Bold.ttf"), s)
    while face(size).getlength(word) > 640:
        size -= 2
    d.text((720, H / 2 + 56), word, fill=255, font=face(size), anchor="ms")
    for yy in (34, H - 34):
        for k in range(0, W, 34):
            d.line((k, yy, k + 20, yy), fill=235, width=9)
    M = np.asarray(ink.filter(ImageFilter.GaussianBlur(1.2)), float)[..., None] / 255
    thread = (0.86 + 0.14 * np.sin((x + y * 0.6) * 0.62))[..., None]
    c = a * (1 - M) + np.array([0.93, 0.80, 0.52]) * thread * M
    p, q = KEEP / f"ribbon_{word}.png", KEEP / f"ribbon_{word}_high.png"
    Image.fromarray((c.clip(0, 1) * 255).astype(np.uint8)).save(p)
    Image.fromarray(((0.5 + M[..., 0] * 0.5) * 255).astype(np.uint8)).save(q)
    m = bpy.data.materials.new(word)
    m.use_nodes = True
    L, s = m.node_tree.links, m.node_tree.nodes["Principled BSDF"]
    own = add(m, "ShaderNodeUVMap", uv_map="own")
    t, h = (add(m, "ShaderNodeTexImage", extension="EXTEND") for _ in range(2))
    t.image, h.image = bpy.data.images.load(str(p.resolve())), bpy.data.images.load(str(q.resolve()))
    h.image.colorspace_settings.name = "Non-Color"
    for n in (t, h):
        L.new(own.outputs[0], n.inputs[0])
    L.new(t.outputs[0], s.inputs["Base Color"])
    s.inputs["Roughness"].default_value, s.inputs["Sheen Weight"].default_value = 0.78, 0.25
    b = add(m, "ShaderNodeBump")
    b.inputs["Distance"].default_value, b.inputs["Strength"].default_value = 0.0014, 0.8
    L.new(h.outputs[0], b.inputs["Height"])
    L.new(b.outputs[0], s.inputs["Normal"])
    return m


def ribbon(n):
    """From under the page out into the open, sagging a little, with a swallow's tail."""
    word, col = RIBBONS[n]
    z, long = FIRST - n * APART, LONG + TUCK
    a = random.Random(n + 2).uniform(0, 6)
    v, f, uv = [], [], []
    N, K = 34, 6
    for i in range(N + 1):
        t = i / N
        s = t * long
        x = PW - TUCK + s
        out = max(0.0, s - TUCK - 0.005)
        y = across(min(x, PW + 0.01) / math.cos(TILT))[1] + 0.0085 - out * math.tan(TILT) * 0.55 + 0.012 * (out / 0.2) ** 2 + 0.0032 * math.sin(out * 34 + a) * min(1, out / 0.05)
        for j in range(K + 1):
            q = j / K
            cut = 0.020 * (1 - abs(2 * q - 1)) * t**14
            v.append((x - cut, y + 0.0011 * math.sin(q * 5 + s * 20 + a) * min(1, out / 0.04), z + (q - 0.5) * TALL - 0.010 * (out / 0.2) ** 2))
            uv.append((s / 0.310, q))
    for i in range(N):
        for j in range(K):
            c = i * (K + 1) + j
            f.append((c, c + K + 1, c + K + 2, c + 1))
    o = new("Ribbon" + word, v, f, cloth(word, col), uv)
    return o


def light(at, to, size, power, col):
    d = bpy.data.lights.new("l", "AREA")
    d.size, d.energy, d.color = size, power, col
    o = bpy.data.objects.new("l", d)
    sc.collection.objects.link(o)
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()


def pick(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def join(name, objects):
    pick(objects)
    bpy.ops.object.join()
    objects[0].name = objects[0].data.name = name
    return objects[0]


def paint_on(objects, name, w, h, samples, uv):
    im = bpy.data.images.new(name, w, h, float_buffer=True)
    im.colorspace_settings.name = "Linear Rec.709"
    for o in objects:
        for slot in o.material_slots:
            t = slot.material.node_tree.nodes
            n = t.get("into") or t.new("ShaderNodeTexImage")
            n.name, n.image = "into", im
            for q in t:
                q.select = False
            n.select, t.active = True, n
        o.data.uv_layers.active = o.data.uv_layers[uv]
    pick(objects)
    sc.cycles.samples = samples
    bpy.ops.object.bake(type="COMBINED", margin=6, use_clear=True)
    a = np.array(im.pixels[:], np.float32).reshape(h, w, 4)[::-1, :, :3]
    return a


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    global sc
    sc = bpy.context.scene
    KEEP.mkdir(parents=True, exist_ok=True)
    vellum = [stuff("vellum%d" % i, (0.60 - 0.03 * (i % 3), 0.46 - 0.03 * (i % 2), 0.28 - 0.02 * (i % 3)), 0.75, scale=30, vary=0.18) for i in range(4)]
    leather = stuff("leather", (0.085, 0.030, 0.018), 0.50, scale=230, amount=0.55, dist=0.0012, vary=0.45)
    brass = stuff("brass", (0.40, 0.245, 0.075), 0.42, 0.95, scale=40, amount=0.25, dist=0.0008, vary=0.3)
    white = stuff("page", (0.8, 0.8, 0.8), 0.62, scale=95, amount=0.10, dist=0.0016, vary=0.0)
    parts, pages = [], []
    for side, name in ((-1, "Left"), (1, "Right")):
        mine = [rim(side, i, vellum[(i * 7 + side) % 4]) for i in range(1, SHEETS + 1)]
        for t in (-1, 1):
            z = t * (PH / 2 + 0.0318)
            mine.append(box("corner", PW - 0.002, PW + 0.0378, -0.0072, 0.0084, z - (0.034 if t > 0 else 0), z + (0.034 if t < 0 else 0), brass, 0.004))
        mine.append(box("board", 0, PW + 0.036, -0.006, 0.007, -PH / 2 - 0.030, PH / 2 + 0.030, leather, 0.0045))
        for o in mine[SHEETS:]:
            o.rotation_euler, o.location = (0, 0, -TILT * side), (0, 0.047, 0)
            o.scale = (side, 1, 1)
        bpy.context.view_layer.update()
        for o in mine:
            settle(o)
        hollow(mine[-1])
        parts.append(join(name, mine))
        x, y = across(PW)
        c = [(0, 0, -PH / 2), (side * x, y, -PH / 2), (side * x, y, PH / 2), (0, 0, PH / 2)]
        pages.append(new("Page" + name, c, [(0, 1, 2, 3) if side > 0 else (3, 2, 1, 0)], white, [(0, 0), (1, 0), (1, 1), (0, 1)] if side > 0 else [(1, 0), (0, 0), (0, 1), (1, 1)], False))
    spine = box("Spine", -0.03, 0.03, 0.046, 0.060, -PH / 2 - 0.030, PH / 2 + 0.030, leather, 0.006)
    bpy.context.view_layer.update()
    settle(spine)
    parts.append(spine)
    parts += [ribbon(n) for n in range(len(RIBBONS))]
    for o in parts:
        o.data.uv_layers.new(name="paint")
        o.data.uv_layers.active = o.data.uv_layers["paint"]
    pick(parts)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    arrange(parts)
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.34, 0.40, 0.55, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.32
    light((-0.75, -1.05, 0.95), (0, 0, 0), 0.55, 29, (1, 0.88, 0.70))
    light((0.95, -0.9, 0.55), (0.1, 0, 0), 0.9, 11, (1, 0.91, 0.79))
    light((0, -1.2, -0.6), (0, 0, 0), 1.2, 3.0, (0.75, 0.85, 1.0))
    light((0.1, 0.5, 0.9), (0, 0.05, 0.2), 0.8, 9, (0.8, 0.88, 1.0))
    light((0.0, 0.9, 0.3), (0, 0.05, 0.0), 0.9, 6, (1, 0.88, 0.70))  # its back is only seen while it opens
    sc.render.engine = "CYCLES"
    sc.cycles.device, sc.cycles.max_bounces = "CPU", 5
    sc.render.bake.use_pass_direct = sc.render.bake.use_pass_indirect = True
    for p, name in zip(pages, ("left", "right")):
        a = paint_on([p], name, 150, 200, 256, "own") / 0.8
        np.save(KEEP / f"light_{name}.npy", a)
        print("PAGE", name, a.mean((0, 1)).round(3), a.min().round(3), a.max().round(3), flush=True)
    a = paint_on(parts, "paint", WIDE, HIGH, int(sys.argv[1]) if len(sys.argv) > 1 else 96, "paint")
    a = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.maximum(a, 1e-6) ** (1 / 2.4) - 0.055)
    a = ((a - 0.022).clip(0, 1) ** 1.16 * 1.01).clip(0, 1)  # a little more depth, as the pages have
    Image.fromarray((a * 255 + 0.5).astype(np.uint8)).save(OUT / "book_paint.jpg", quality=93)
    for p in pages:
        bpy.data.objects.remove(p)
    for o in parts:
        for l in [l for l in o.data.uv_layers if l.name != "paint"]:
            o.data.uv_layers.remove(l)
        m = bpy.data.materials.get("book") or bpy.data.materials.new("book")
        o.data.materials.clear()
        o.data.materials.append(m)
        o.data.calc_loop_triangles()
        print("PART", o.name, len(o.data.loop_triangles), flush=True)
    pick(parts)
    bpy.ops.export_scene.gltf(filepath=str(OUT / "book.glb"), export_format="GLB", use_selection=True, export_image_format="NONE", export_normals=False,
                              export_tangents=False, export_yup=True, export_apply=True, export_materials="EXPORT")


main()
