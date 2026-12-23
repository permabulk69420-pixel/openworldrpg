"""Rocks, dead wood, undergrowth and ground textures, built from Poly Haven (CC0) scans.
Run from the repo root:  python3 <bl.py> - tools/floor.py [ground|rocks|wood|plants ...]
Downloads go to tools/cache/, outputs to kits/, art/ and source/.
"""
import json, os, sys, urllib.request
import math, random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter, label

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "tools", "cache")
ART = os.path.join(ROOT, "art")
KITS = os.path.join(ROOT, "kits")
USED = os.path.join(ROOT, "source", "floor_credits.txt")


# ---------------------------------------------------------------- downloads
def fetch(url, path):
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "asset-fetch"})
        data = urllib.request.urlopen(req, timeout=600).read()
        with open(path + ".part", "wb") as f:
            f.write(data)
        os.replace(path + ".part", path)
    return path


def files_of(asset):
    with open(fetch(f"https://api.polyhaven.com/files/{asset}",
                    os.path.join(CACHE, asset + ".files.json"))) as f:
        return json.load(f)


def model(asset, res="1k"):
    """Download the glTF of a model with its textures; returns the .gltf path."""
    info = files_of(asset)["gltf"][res]["gltf"]
    d = os.path.join(CACHE, asset)
    for rel, f in info["include"].items():
        fetch(f["url"], os.path.join(d, rel))
    credit(asset)
    return fetch(info["url"], os.path.join(d, f"{asset}_{res}.gltf"))


# ---------------------------------------------------------------- colour
def to_lin(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def to_srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def tone(lin, mean, keep_sat=0.85):
    """Move the average colour of a linear image to `mean`, keeping its detail."""
    l = (lin @ LUMA)[..., None]
    lin = l + (lin - l) * keep_sat
    return lin * (np.array(mean, np.float32) / np.maximum(lin.reshape(-1, 3).mean(0), 1e-4))


# ---------------------------------------------------------------- ground
# name: (asset, metres per tile, mean linear colour)
GROUND = {
    "0_needles": ("forrest_ground_03", 2.0, (0.105, 0.066, 0.036)),
    "1_moss": ("forest_leaves_02", 2.4, (0.066, 0.082, 0.024)),
    "2_grass": ("leafy_grass", 2.0, (0.080, 0.100, 0.034)),
    "3_path": ("forest_ground_04", 2.6, (0.115, 0.082, 0.052)),
    "4_pebbles": ("ganges_river_pebbles", 1.8, (0.110, 0.101, 0.086)),
    "5_rock": ("mossy_rock", 3.0, (0.095, 0.100, 0.068)),
}


def ground_map(asset, key):
    info = files_of(asset)[key]["1k"]["jpg"]
    p = fetch(info["url"], os.path.join(CACHE, "tex", f"{asset}_{key}.jpg"))
    return Image.open(p).resize((1024, 1024), Image.LANCZOS)


def blur_wrap(a, s):
    return gaussian_filter(a, s, mode="wrap")


def build_ground():
    out = os.path.join(ART, "ground")
    os.makedirs(out, exist_ok=True)
    meta = {}
    for name, (asset, metres, mean) in GROUND.items():
        rgb = to_lin(np.asarray(ground_map(asset, "Diffuse").convert("RGB"), np.float32) / 255)
        h = np.asarray(ground_map(asset, "Displacement").convert("L"), np.float32)
        # flatten the broad light and dark patches that would show the tiling
        lum = rgb @ LUMA
        low = blur_wrap(lum, 90)
        rgb *= ((low.mean() / np.maximum(low, 1e-4)) ** 0.6)[..., None]
        if name == "1_moss":
            # the scan is half dead leaves: turn the orange ones into moss and dark humus
            r, g = rgb[..., 0], rgb[..., 1]
            orange = np.clip((r / np.maximum(g, 1e-4) - 1.1) * 2.5, 0, 1)
            orange = blur_wrap(orange, 1.0)[..., None]
            l = (rgb @ LUMA)[..., None]
            noise = np.random.default_rng(3).random((1024, 1024)).astype(np.float32)
            patch = blur_wrap(noise, 14)
            patch = np.clip((patch - patch.mean()) / patch.std() * 0.8 + 0.6, 0, 1)[..., None]
            moss = l * np.array([0.85, 1.12, 0.30], np.float32)
            humus = l * np.array([1.15, 0.92, 0.62], np.float32) * 0.8
            rgb = rgb * (1 - orange) + (moss * patch + humus * (1 - patch)) * orange
        nor = np.asarray(ground_map(asset, "nor_gl").convert("RGB"), np.float32)
        if name == "5_rock":
            # one long black crack gives the tiling away: cover it with rock from elsewhere
            lum = blur_wrap(rgb @ LUMA, 2)
            crack = binary_dilation(lum < np.percentile(lum, 1.2), iterations=7).astype(np.float32)
            w = np.clip(blur_wrap(crack, 5) * 1.6, 0, 1)[..., None]
            shift = lambda a: np.roll(a, (330, 410), (0, 1))
            rgb = rgb * (1 - w) + shift(rgb) * w
            nor = nor * (1 - w) + shift(nor) * w
            h = h * (1 - w[..., 0]) + shift(h) * w[..., 0]
        rgb = tone(rgb, mean)
        lo, hi = np.percentile(h, (1, 99))
        h = np.clip((h - lo) / max(hi - lo, 1), 0, 1)
        a = np.dstack([to_srgb(rgb), h])
        Image.fromarray((a * 255 + 0.5).astype(np.uint8), "RGBA").save(
            os.path.join(out, f"{name}_albedo.png"))
        Image.fromarray((nor + 0.5).astype(np.uint8)).save(os.path.join(out, f"{name}_normal.png"))
        meta[name] = {"asset": asset, "metres_per_tile": metres}
        credit(asset)
    with open(os.path.join(ROOT, "source", "floor_ground.json"), "w") as f:
        json.dump(meta, f, indent=1)


def credit(asset):
    os.makedirs(os.path.dirname(USED), exist_ok=True)
    old = open(USED).read().split() if os.path.exists(USED) else []
    if asset not in old:
        with open(USED, "a") as f:
            f.write(asset + "\n")


# ---------------------------------------------------------------- meshes
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def only(o, *others):
    bpy.ops.object.select_all(action="DESELECT")
    for x in others:
        x.select_set(True)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def new_object(name, mesh):
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    return o


def duplicate(o, name):
    c = o.copy()
    c.data = o.data.copy()
    c.name = c.data.name = name
    bpy.context.scene.collection.objects.link(c)
    return c


def load_parts(asset, names, res="2k"):
    """Import a model and keep the named mesh objects (all of them if names is None)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=model(asset, res))
    new = [o for o in bpy.data.objects if o not in before]
    keep = [o for o in new if o.type == "MESH" and (names is None or o.name in names)]
    for o in keep:
        m = o.matrix_world.copy()
        o.parent = None
        o.data.transform(m)
        o.matrix_world = Matrix()
    for o in new:
        if o not in keep:
            bpy.data.objects.remove(o)
    return keep


def coords(o):
    a = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def place(o, scale, sink, ground_pct=0.0):
    """Centre on the footprint, scale, and let `sink` metres go below the ground."""
    o.data.transform(Matrix.Diagonal((*scale, 1)))
    a = coords(o)
    mid = (a.min(0) + a.max(0)) / 2
    z = np.percentile(a[:, 2], ground_pct)
    o.data.transform(Matrix.Translation((-float(mid[0]), -float(mid[1]), -float(z) - sink)))


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def decimate(o, target):
    only(o)
    for _ in range(4):
        n = tris(o)
        if n <= target:
            break
        m = o.modifiers.new("d", "DECIMATE")
        m.ratio = target / n * 0.995
        m.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=m.name)


def clean(o, cut_below=None, weld=1e-4):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld)
    if cut_below is not None:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                               plane_co=(0, 0, cut_below), plane_no=(0, 0, 1), clear_inner=True)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()


def drop_crumbs(o, min_faces):
    """Delete tiny separate pieces (scan debris that would float)."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    seen, dead = set(), []
    for f in bm.faces:
        if f in seen:
            continue
        stack, part = [f], []
        seen.add(f)
        while stack:
            g = stack.pop()
            part.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen:
                        seen.add(h)
                        stack.append(h)
        if len(part) < min_faces:
            dead += part
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(o.data)
    bm.free()


def close_holes(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=400)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.to_mesh(o.data)
    bm.free()


def low_poly(high, name, target, cut_below=-0.25):
    low = duplicate(high, name)
    low.data.materials.clear()
    for n in [a.name for a in low.data.uv_layers]:
        low.data.uv_layers.remove(low.data.uv_layers[n])
    only(low)
    if low.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    clean(low, cut_below)
    decimate(low, target)
    for p in low.data.polygons:
        p.use_smooth = True
    low.data.uv_layers.new(name="UVMap")
    only(low)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=0.0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(margin=0.008, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    return low


# ---------------------------------------------------------------- baking
def bake_maps(high, low, w, h, cage):
    """Bake from the scan on to the low mesh: albedo, tangent normal, object normal,
    position and coverage. Arrays have row 0 at the bottom, like Blender images."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 1
    mat = bpy.data.materials.new("bake")
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    mat.node_tree.nodes.active = node
    low.data.materials.clear()
    low.data.materials.append(mat)
    for o in sc.collection.objects:
        o.hide_render = o not in (high, low)

    def run(kind, **kw):
        img = bpy.data.images.new("t", w, h, alpha=True, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        img.generated_color = (0, 0, 0, 0)
        node.image = img
        if kw.get("use_selected_to_active"):
            only(low, high)
        else:
            only(low)
        bpy.ops.object.bake(type=kind, margin=0, use_clear=True, **kw)
        a = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(a)
        bpy.data.images.remove(img)
        return a.reshape(h, w, 4)

    s2a = dict(use_selected_to_active=True, cage_extrusion=cage, max_ray_distance=cage * 3)
    pos = run("POSITION")
    obj_n = run("NORMAL", normal_space="OBJECT", **s2a)
    nor = run("NORMAL", normal_space="TANGENT", **s2a)

    # albedo: emit the scan's own colour texture
    saved = []
    for m in high.data.materials:
        t = m.node_tree
        bsdf = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
        out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
        em = t.nodes.new("ShaderNodeEmission")
        t.links.new(bsdf.inputs["Base Color"].links[0].from_socket, em.inputs["Color"])
        t.links.new(em.outputs[0], out.inputs["Surface"])
        saved.append((t, bsdf, out))
    col = run("EMIT", **s2a)
    for t, bsdf, out in saved:
        t.links.new(bsdf.outputs[0], out.inputs["Surface"])

    cover = pos[..., 3] > 0.5
    # fill what the rays missed, then everything outside the islands
    hit = cover & (col[..., 3] > 0.5)
    def fill(a, good):
        idx = distance_transform_edt(~good, return_distances=False, return_indices=True)
        return a[idx[0], idx[1], :3]
    return (fill(col, hit), fill(nor, hit) * 2 - 1, fill(obj_n, hit) * 2 - 1,
            fill(pos, cover), cover)


class Tiling:
    """A tiling linear-colour picture sampled triplanar at world positions."""
    def __init__(self, path_or_array, metres):
        if isinstance(path_or_array, str):
            path_or_array = to_lin(np.asarray(Image.open(path_or_array).convert("RGB"), np.float32) / 255)
        self.a, self.m = path_or_array, metres

    def at(self, pos, n):
        h, w = self.a.shape[:2]
        wt = np.abs(n) ** 4
        wt /= wt.sum(-1, keepdims=True) + 1e-6
        out = 0
        for k, (i, j) in enumerate(((1, 2), (0, 2), (0, 1))):
            u = (pos[..., i] / self.m * w).astype(np.int32) % w
            v = (pos[..., j] / self.m * h).astype(np.int32) % h
            out = out + self.a[v, u] * wt[..., k:k + 1]
        return out


def value_noise(pos, cell, seed=0):
    """Smooth 3D noise 0..1 over an array of positions."""
    rng = np.random.default_rng(seed)
    table = rng.random((64, 64, 64)).astype(np.float32)
    p = pos / cell + 100.0
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = ((f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1])
                     * (f[..., 2] if dz else 1 - f[..., 2]))
                out = out + table[(i[..., 0] + dx) % 64, (i[..., 1] + dy) % 64, (i[..., 2] + dz) % 64] * w
    return out


def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def moss_over(maps, moss, amount, seed=0):
    """Grow moss on the upward faces. Returns albedo (linear) and tangent normal."""
    col, nor, obj_n, pos, cover = maps
    obj_n = obj_n / (np.linalg.norm(obj_n, axis=-1, keepdims=True) + 1e-6)
    n = (value_noise(pos, 0.35, seed) * 0.55 + value_noise(pos, 0.11, seed + 1) * 0.3
         + value_noise(pos, 0.035, seed + 2) * 0.15)
    m = moss.at(pos, obj_n)
    ml = m @ LUMA
    grain = (ml - ml.mean()) / (ml.std() + 1e-5)
    up = obj_n[..., 2] + (n - 0.5) * 1.5 + grain * 0.07
    mask = smooth(1.0 - amount, 1.3 - amount, up)[..., None]
    # thin yellow-green fringe, deeper green in the thick of it
    thick = smooth(0.0, 1.0, mask[..., 0] * (0.4 + value_noise(pos, 0.2, seed + 3)))[..., None]
    mc = m * (np.array([1.12, 0.93, 0.75], np.float32) * (1 - thick) + np.array([0.85, 0.88, 0.8], np.float32) * thick)
    out = col * (1 - mask) + mc * mask
    # cushion bumps: height from the moss picture and the patch edge
    height = gaussian_filter(ml / (ml.mean() + 1e-5) * 0.35 + mask[..., 0] * 1.6, 1.2) * mask[..., 0]
    gy, gx = np.gradient(height)
    bump = np.dstack([-gx * 1.6, -gy * 1.6, np.ones_like(gx)])
    nm = nor * (1 - mask * 0.6) + np.array([0, 0, 1], np.float32) * mask * 0.6
    nm = np.dstack([nm[..., 0] + bump[..., 0] * mask[..., 0], nm[..., 1] + bump[..., 1] * mask[..., 0], nm[..., 2]])
    nm /= np.linalg.norm(nm, axis=-1, keepdims=True) + 1e-6
    return out, nm


class Atlas:
    """A square albedo + normal atlas; rectangles are (x, y from the bottom, w, h)."""
    def __init__(self, name, size):
        self.name, self.size = name, size
        self.col = np.zeros((size, size, 3), np.uint8)
        self.nor = np.zeros((size, size, 3), np.uint8)
        self.nor[:] = (128, 128, 255)

    def put(self, rect, col_lin, nor):
        x, y, w, h = rect
        self.col[y:y + h, x:x + w] = (to_srgb(col_lin) * 255 + 0.5).astype(np.uint8)
        self.nor[y:y + h, x:x + w] = (np.clip(nor * 0.5 + 0.5, 0, 1) * 255 + 0.5).astype(np.uint8)

    def remap(self, o, rect):
        x, y, w, h = rect
        for d in o.data.uv_layers.active.data:
            d.uv = ((x + d.uv[0] * w) / self.size, (y + d.uv[1] * h) / self.size)

    def save(self):
        for a, suffix in ((self.col, "albedo"), (self.nor, "normal")):
            Image.fromarray(a[::-1]).save(os.path.join(ART, f"{self.name}_{suffix}.jpg"), quality=93)


def kit_material(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    return m


# ---------------------------------------------------------------- vertex colour, collision, export
def paint(o, phase_of=None, ao_reach=0.6, floor=0.25, seed=1):
    """R = ambient occlusion from the piece and the ground, G = wind (0), B = phase."""
    me = o.data
    bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [list(p.vertices) for p in me.polygons])
    rng = random.Random(seed)
    dirs = []
    while len(dirs) < 64:
        d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
        if 0.05 < d.length <= 1:
            dirs.append(d.normalized())
    normals = [Vector(n.vector) for n in me.vertex_normals]
    ao = []
    for v, n in zip(me.vertices, normals):
        hit = total = 0.0
        start = v.co + n * 0.01
        for d in dirs:
            c = d.dot(n)
            if c <= 0.1:
                continue
            total += c
            buried = d.z < 0 and start.z < ao_reach and (start.z <= 0 or -start.z / d.z < ao_reach)
            if buried or bvh.ray_cast(start, d, ao_reach)[0] is not None:
                hit += c
        a = 1 - hit / total if total else 1.0
        a *= 0.55 + 0.45 * min(max(v.co.z / 0.25 + 0.3, 0), 1)
        ao.append(floor + (1 - floor) * a)
    phase = phase_of or [0.0] * len(me.vertices)
    set_colour(o, [(a, 0.0, b) for a, b in zip(ao, phase)])


def set_colour(o, per_vertex):
    me = o.data
    for c in list(me.color_attributes):
        me.color_attributes.remove(c)
    att = me.color_attributes.new("Col", "BYTE_COLOR", "POINT")
    for d, (r, g, b) in zip(att.data, per_vertex):
        d.color = (r, g, b, 1.0)
    me.color_attributes.active_color = att
    me.color_attributes.render_color_index = 0


def hull(o, name, slices=1, target=60):
    """A few convex pieces joined: the mesh cut into `slices` along its long axis."""
    a = coords(o)
    a[:, 2] = np.maximum(a[:, 2], -0.1)
    axis = int(np.argmax(np.ptp(a[:, :2], 0)))
    edges = np.linspace(a[:, axis].min(), a[:, axis].max(), slices + 1)
    pieces = []
    for i in range(slices):
        pad = (edges[1] - edges[0]) * 0.04
        pts = a[(a[:, axis] >= edges[i] - pad) & (a[:, axis] <= edges[i + 1] + pad)]
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in pts]
        r = bmesh.ops.convex_hull(bm, input=vs)
        inner = [v for v in set(r["geom_interior"]) | set(r["geom_unused"]) if isinstance(v, bmesh.types.BMVert) and v.is_valid]
        bmesh.ops.delete(bm, geom=inner, context="VERTS")
        bmesh.ops.triangulate(bm, faces=bm.faces)
        me = bpy.data.meshes.new(f"{name}_{i}")
        bm.to_mesh(me)
        bm.free()
        p = new_object(me.name, me)
        decimate(p, target // slices)
        pieces.append(p)
    only(pieces[0], *pieces[1:])
    if len(pieces) > 1:
        bpy.ops.object.join()
    pieces[0].name = pieces[0].data.name = name
    return pieces[0]


def export(kit, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    os.makedirs(KITS, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(KITS, kit + ".glb"), export_format="GLB", use_selection=True,
        export_yup=True, export_normals=True, export_tangents=False, export_texcoords=True,
        export_vertex_color="ACTIVE", export_all_vertex_colors=False,
        export_active_vertex_color_when_no_material=True,
        export_materials="EXPORT", export_image_format="NONE", export_cameras=False,
        export_lights=False, export_animations=False)
    print("KIT", kit, {o.name: tris(o) for o in objects}, flush=True)


def finish(kit, lod0, budgets, material, col_slices=0, far=None, **paint_args):
    """Make the lower levels of a textured LOD0, colour them, add collision, export."""
    lod0.data.materials.clear()
    lod0.data.materials.append(kit_material(material))
    lod0.name = lod0.data.name = f"{kit}_LOD0"
    out = [lod0]
    for i, budget in enumerate(budgets[1:], 1):
        if far and i == len(budgets) - 1:
            far.name = far.data.name = f"{kit}_LOD{i}"
            far.data.materials.append(kit_material(material))
            out.append(far)
            continue
        o = duplicate(out[-1], f"{kit}_LOD{i}")
        decimate(o, budget)
        weld = 0.01
        while tris(o) > budget:
            # collapse cannot go lower: weld close vertices and try again
            clean(o, weld=weld)
            weld *= 1.6
            decimate(o, budget)
        assert tris(o) > budget // 4, f"{o.name} collapsed to {tris(o)}"
        out.append(o)
    for o in out:
        paint(o, **paint_args)
    if col_slices:
        c = hull(lod0, f"{kit}_COL", col_slices)
        c.data.materials.clear()
        out.append(c)
    export(kit, out)
    for o in out:
        bpy.data.objects.remove(o)


# ---------------------------------------------------------------- rocks
ROCK_SET = "rock_moss_set_02"
# kit: (scan part, scale xyz, metres below ground, triangle budgets, atlas rect, moss amount)
ROCKS = {
    "boulder_a": ("rock11", (1.64, 1.64, 1.64), 0.25, (1800, 500, 120), (0, 1024, 1024, 1024), 0.56),
    "boulder_b": ("rock07", (1.18, 1.18, 1.22), 0.20, (1800, 500, 120), (1024, 1024, 1024, 1024), 0.60),
    "boulder_c": ("rock10", (2.05, 1.85, 1.95), 0.25, (1800, 500, 120), (0, 0, 1024, 1024), 0.64),
    "rock_a": ("rock12", (0.57, 0.57, 0.68), 0.23, (500, 140, 40), (1024, 512, 512, 512), 0.55),
    "rock_b": ("rock09", (0.37, 0.40, 0.66), 0.24, (500, 140, 40), (1536, 512, 512, 512), 0.45),
}
STONES = [("rock08", (0.21, 0.21, 0.22), (1024, 0, 512, 512)),
          ("rock13", (0.13, 0.13, 0.12), (1536, 0, 512, 512))]


def ground_tiling(name, metres):
    return Tiling(os.path.join(ART, "ground", f"{name}_albedo.png"), metres)


def scan_piece(asset, obj, settle, rect, budget, cut, moss, amount, atlas, seed, lum, detail=None, ball=False):
    """One scan, put in place by `settle`, decimated and rebaked into its rectangle of the atlas."""
    high = load_parts(asset, [obj] if obj else None)[0]
    settle(high)
    size = float(max(np.ptp(coords(high), 0)))
    if ball:
        # a rounded pebble shrunk on to the stone: collapsing the scan leaves splinters
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=size)
        me = bpy.data.meshes.new("ball")
        bm.to_mesh(me)
        bm.free()
        cage = new_object("ball", me)
        a = coords(high)
        cage.data.transform(Matrix.Translation(Vector((a.min(0) + a.max(0)) / 2)))
        only(cage)
        m = cage.modifiers.new("w", "SHRINKWRAP")
        m.target = high
        bpy.ops.object.modifier_apply(modifier=m.name)
        low = low_poly(cage, f"{obj}_low", budget, cut_below=None)
        bpy.data.objects.remove(cage)
    else:
        low = low_poly(high, f"{obj or asset}_low", budget, cut_below=cut)
    maps = bake_maps(high, low, rect[2], rect[3], min(size * 0.02, 0.07))
    col = maps[0]
    if detail is not None:
        # fine grain that the enlarged scan no longer has
        d = detail.at(maps[3], maps[2]) @ LUMA
        d = d / (gaussian_filter(d, 6) + 1e-4)
        col = col * np.clip(d, 0.55, 1.6)[..., None] ** 0.7
    col = col * (lum / max(float((col[maps[4]] @ LUMA).mean()), 1e-4))
    maps = (np.clip(col, 0, 0.5),) + maps[1:]
    atlas.put(rect, *moss_over(maps, moss, amount, seed))
    atlas.remap(low, rect)
    bpy.data.objects.remove(high)
    return low


def rock_piece(part, scale, sink, rect, budget, moss, amount, atlas, seed, detail=None, ball=False):
    # ground level well up the underside, so the rim never hangs in the air on a slope
    return scan_piece(ROCK_SET, f"{ROCK_SET}_{part}", lambda o: place(o, scale, sink * 0.5, ground_pct=14),
                      rect, budget, -sink, moss, amount, atlas, seed, 0.105, detail, ball)


def build_rocks():
    reset()
    atlas = Atlas("rock", 2048)
    moss = ground_tiling("1_moss", 1.1)
    detail = ground_tiling("5_rock", 1.3)
    for i, (kit, (part, scale, sink, budgets, rect, amount)) in enumerate(ROCKS.items()):
        low = rock_piece(part, scale, sink, rect, budgets[0], moss, amount, atlas, 10 + i, detail)
        finish(kit, low, budgets, "rock", col_slices={"boulder_c": 3, "rock_b": 0}.get(kit, 1),
               ao_reach=0.9 if "boulder" in kit else 0.35)
        print("done", kit, flush=True)
    bases = [rock_piece(part, scale, 0.04, rect, 80, moss, 0.3, atlas, 30 + i, ball=True)
             for i, (part, scale, rect) in enumerate(STONES)]
    atlas.save()
    stones_kit(bases)


def stones_kit(bases):
    """Scatter copies of the two small stones over 1.2 m."""
    rng = random.Random(5)
    spots = [(0.02, 0.05, 0, 1.25), (0.40, -0.14, 1, 1.35), (-0.36, -0.28, 0, 0.8), (-0.42, 0.24, 1, 1.05),
             (0.20, 0.40, 0, 0.6), (-0.04, -0.44, 1, 0.75)]
    lods = []
    for level, per_stone in enumerate((80, 20, 8)):
        parts, phases = [], []
        rng.seed(5)
        keep = spots if level < 2 else spots[:5]
        for n, (x, y, kind, s) in enumerate(keep):
            o = duplicate(bases[kind], f"s{level}_{n}")
            decimate(o, per_stone)
            o.data.transform(Matrix.Translation((x, y, -0.01 * s)) @ Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z")
                             @ Matrix.Diagonal((s, s, s * rng.uniform(0.85, 1.15), 1)))
            phases += [rng.random()] * len(o.data.vertices)
            parts.append(o)
        only(parts[0], *parts[1:])
        bpy.ops.object.join()
        o = parts[0]
        o.name = o.data.name = f"stones_LOD{level}"
        o.data.materials.clear()
        o.data.materials.append(kit_material("rock"))
        paint(o, phases, ao_reach=0.15)
        lods.append(o)
    export("stones", lods)


# ---------------------------------------------------------------- dead wood
WOOD_LUM = 0.075


def join(objects, name):
    only(objects[0], *objects[1:])
    if len(objects) > 1:
        bpy.ops.object.join()
    objects[0].name = objects[0].data.name = name
    return objects[0]


def tube(points, radii, sides, u0, u1, rect, size, name):
    """A tapered tube along `points`, textured by a strip of the atlas (u along, v round)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    rings = []
    for i, (p, r) in enumerate(zip(points, radii)):
        t = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        side = t.cross(Vector((0, 0, 1))).normalized()
        up = side.cross(t)
        ring = []
        for k in range(sides):
            a = -math.pi / 2 + 2 * math.pi * k / sides
            # a little squash and unevenness so it does not read as a pipe
            rr = r * (1 + 0.22 * noise.noise(p * 7 + Vector((k * 1.7, 0, 0))))
            ring.append(bm.verts.new(p + side * math.cos(a) * rr + up * math.sin(a) * rr * 0.85))
        rings.append(ring)
    x, y, w, h = rect
    n = len(points) - 1
    for i in range(n):
        for k in range(sides):
            j = (k + 1) % sides
            quad = (rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k])
            uvs = ((i / n, k / sides), (i / n, (k + 1) / sides), ((i + 1) / n, (k + 1) / sides), ((i + 1) / n, k / sides))
            for tri in ((0, 1, 2), (0, 2, 3)):
                f = bm.faces.new([quad[t] for t in tri])
                f.smooth = True
                for loop, t in zip(f.loops, tri):
                    u, v = uvs[t]
                    loop[uv].uv = ((x + (u0 + (u1 - u0) * u) * w) / size, (y + v * h) / size)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return new_object(name, me)


def root(angle, r0, r1, z0, thick, rings, sides, rect, size, seed, name, origin=None):
    """A half-buried root running outwards; its inner end closes to a point inside the trunk."""
    rng = random.Random(seed)
    ph, amp = rng.uniform(0, 6.3), rng.uniform(0.06, 0.13)
    fwd = Vector((math.cos(angle), math.sin(angle), 0))
    side = Vector((-fwd.y, fwd.x, 0))
    at = Vector((0, 0, 0)) if origin is None else Vector((origin.x, origin.y, 0))
    pts, radii = [at + fwd * (r0 - thick) + Vector((0, 0, z0))], [0.004]
    for i in range(rings - 1):
        t = i / (rings - 2)
        wig = amp * math.sin(t * 5.5 + ph) * t + 0.035 * math.sin(t * 13 + ph * 2) * t
        r = thick * (1 - t) ** 0.8 + 0.008
        # dips in and out of the litter on the way, and ends under it
        z = z0 * (1 - t) ** 2.5 - r * 0.15 + 0.018 * math.sin(t * 11 + ph) * (1 - t * 0.5) - 0.11 * t ** 2
        pts.append(at + fwd * (r0 + (r1 - r0) * t) + side * wig + Vector((0, 0, z)))
        radii.append(r)
    u0 = rng.uniform(0, 0.15)
    return tube(pts, radii, sides, u0, u0 + min((r1 - r0) / 1.25, 0.85), rect, size, name)


def on_root(o, sides, ring):
    """Centre of one ring of a root made by tube()."""
    vs = o.data.vertices
    return sum((vs[ring * sides + k].co for k in range(sides)), Vector()) / sides


def stick(low, rings, sides, name):
    """A far-distance log: a plain tube down the middle of the near one."""
    a = coords(low)
    edges = np.linspace(a[:, 0].min(), a[:, 0].max(), rings + 1)
    pts, radii = [], []
    for i in range(rings):
        s = a[(a[:, 0] >= edges[i]) & (a[:, 0] <= edges[i + 1]) & (a[:, 2] > -0.1)]
        mid = (s.min(0) + s.max(0)) / 2
        x = edges[0] if i == 0 else edges[-1] if i == rings - 1 else (edges[i] + edges[i + 1]) / 2
        pts.append(Vector((float(x), float(mid[1]), float(mid[2]))))
        radii.append(float(np.ptp(s[:, 1]) + np.ptp(s[:, 2])) / 4)
    return tube(pts, radii, sides, 0.0, 1.0, ROOT_STRIP, 2048, name)


ROOT_STRIP = (1024, 0, 1024, 256)


def bark_strip(atlas, moss):
    """Pine bark turned on its side for the roots, mossy along the top."""
    maps = {}
    for key in ("Diffuse", "nor_gl"):
        f = files_of("pine_bark")[key]["1k"]["jpg"]
        a = np.asarray(Image.open(fetch(f["url"], os.path.join(CACHE, "tex", f"pine_bark_{key}.jpg"))).convert("RGB"),
                       np.float32) / 255
        maps[key] = np.rot90(a[:, :256])[::-1].copy()      # 1024 x 256, row 0 at the bottom
    credit("pine_bark")
    col = to_lin(maps["Diffuse"])
    nor = maps["nor_gl"] * 2 - 1
    nor = np.dstack([-nor[..., 1], nor[..., 0], nor[..., 2]])
    col = tone(col, (0.082, 0.064, 0.047), 0.75)
    yy, xx = np.mgrid[0:256, 0:1024].astype(np.float32)
    pos = np.dstack([xx / 800, yy / 600, np.zeros_like(xx)])
    n = value_noise(pos, 0.12, 7) * 0.6 + value_noise(pos, 0.035, 8) * 0.4
    m = moss.at(pos, np.broadcast_to(np.array([0, 0, 1], np.float32), pos.shape))
    top = 1 - np.abs(yy / 256 - 0.5) * 3.2
    mask = smooth(0.70, 0.95, top + (n - 0.5) * 1.7 + (m @ LUMA - 0.07) * 1.5)[..., None]
    col = col * (1 - mask) + m * np.array([0.85, 0.75, 0.7], np.float32) * mask
    atlas.put(ROOT_STRIP, col, nor)


def settle_stump(o):
    """Keep the stump and its foot, and fold the edge of the scanned mound under the ground."""
    place(o, (1.12, 1.12, 1.35), 0.0)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    far = [f for f in bm.faces if Vector(f.calc_center_median().xy).length > 0.68]
    bmesh.ops.delete(bm, geom=far, context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    a = coords(o)
    r = np.hypot(a[:, 0], a[:, 1])
    rim = float(np.median(a[(r > 0.56), 2]))
    a[:, 2] -= rim - 0.02
    a[:, 2] -= smooth(0.40, 0.68, r) * 0.17
    o.data.vertices.foreach_set("co", a.ravel())
    o.data.update()


def build_wood():
    reset()
    atlas = Atlas("deadwood", 2048)
    moss = ground_tiling("1_moss", 1.1)
    bark_strip(atlas, moss)

    logs = [("log_a", "dead_tree_trunk", (2.0, 2.25, 2.25), 0.14, 2.0, (0, 1024, 1024, 1024), 0.30),
            ("log_b", "dead_tree_trunk_02", (0.87, 0.82, 0.98), 0.17, 6.0, (1024, 1024, 1024, 1024), 0.40)]
    for i, (kit, asset, scale, sink, pct, rect, amount) in enumerate(logs):
        def settle(o, scale=scale, sink=sink, pct=pct):
            # the import splits the mesh along its UV seams: weld before looking for loose bits
            clean(o)
            drop_crumbs(o, 400)
            close_holes(o)
            place(o, scale, sink, ground_pct=pct)
        low = scan_piece(asset, None, settle, rect, 1400, -0.23, moss, amount, atlas, 40 + i, WOOD_LUM)
        finish(kit, low, (1400, 400, 100), "deadwood", col_slices=3, ao_reach=0.5,
               far=stick(low, 9, 6, f"{kit}_far") if kit == "log_b" else None)

    # stump: the scan plus four roots running out of its foot
    rect = (0, 0, 1024, 1024)
    low = scan_piece("tree_stump_01", None, settle_stump, rect, 920, -0.23, moss, 0.45, atlas, 44, WOOD_LUM)
    lods = []
    for level, (budget, rings, sides) in enumerate(((920, 8, 5), (270, 4, 3), (90, 0, 0))):
        o = duplicate(low if level == 0 else lods[0][0], f"stump_scan{level}")
        decimate(o, budget)
        parts = [o]
        if rings:
            for k, ang in enumerate((0.5, 2.0, 3.6, 5.2)):
                parts.append(root(ang, 0.36, 1.02, 0.12, 0.095, rings, sides, ROOT_STRIP, 2048, 60 + k, f"r{level}{k}"))
        lods.append(parts)
    out = []
    for level, parts in enumerate(lods):
        for o in parts:
            o.data.materials.clear()
            o.data.materials.append(kit_material("deadwood"))
        o = join(parts, f"stump_LOD{level}")
        lods[level] = [o]
        out.append(o)
    for o in out:
        paint(o, ao_reach=0.3)
    c = hull(out[0], "stump_COL")
    c.data.materials.clear()
    export("stump", out + [c])
    for o in out + [c, low]:
        bpy.data.objects.remove(o)

    branches_kit(atlas, moss)
    roots_kit()
    atlas.save()


def branches_kit(atlas, moss):
    asset = "dry_branches_medium_01"
    rects = {"a": (1024, 512, 512, 512), "b": (1536, 512, 512, 512), "c": (1024, 256, 512, 256)}
    budgets = {"a": (210, 66), "b": (100, 28), "c": (50, 14)}
    bases = {}
    for i, k in enumerate("abc"):
        def settle(o, k=k):
            place(o, (1.1, 1.1, 0.6 if k == "a" else 0.85), 0.015)
        bases[k] = scan_piece(asset, f"{asset}_{k}", settle, rects[k], budgets[k][0], None, moss, 0.12,
                              atlas, 50 + i, 0.085)
    # which, x, y, turn, size
    spots = [("a", -0.12, 0.02, 0.35, 1.0), ("b", 0.22, -0.1, -0.9, 1.0), ("c", 0.35, 0.42, 1.9, 0.9),
             ("b", -0.3, 0.3, 1.4, 0.75), ("c", -0.38, -0.5, -0.5, 0.75)]
    lods = []
    for level in (0, 1):
        parts, phases = [], []
        for n, (k, x, y, turn, size) in enumerate(spots):
            o = duplicate(bases[k], f"b{level}{n}")
            decimate(o, budgets[k][level])
            o.data.transform(Matrix.Translation((x, y, 0.004 * n)) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Scale(size, 4))
            o.data.materials.clear()
            o.data.materials.append(kit_material("deadwood"))
            parts.append(o)
        o = join(parts, f"branches_LOD{level}")
        paint(o, ao_reach=0.12)
        lods.append(o)
    export("branches", lods)
    for o in lods + list(bases.values()):
        bpy.data.objects.remove(o)


def roots_kit():
    rng = random.Random(9)
    main = [(i * math.tau / 6 + rng.uniform(-0.3, 0.3), rng.uniform(1.15, 1.32), rng.uniform(0.058, 0.092))
            for i in range(6)]
    lods = []
    for level, (rings, sides) in enumerate(((11, 6), (6, 4))):
        parts = [root(a, 0.30, r1, 0.13, th, rings, sides, ROOT_STRIP, 2048, 70 + i, f"m{level}{i}")
                 for i, (a, r1, th) in enumerate(main)]
        if level == 0:
            # side roots that fork off three of the big ones
            parts += [root(main[i][0] + (0.75 if i % 4 else -0.75), 0.04, 0.46, 0.0, 0.038, 6, 4,
                           ROOT_STRIP, 2048, 80 + i, f"s{i}", origin=on_root(parts[i], sides, 4))
                      for i in (0, 2, 4)]
        for o in parts:
            o.data.materials.append(kit_material("deadwood"))
        o = join(parts, f"roots_LOD{level}")
        paint(o, ao_reach=0.15)
        lods.append(o)
    export("roots", lods)


# ---------------------------------------------------------------- plants: the atlas
PLANT_SIZE = 2048
# name: (x, y from the top, width, height) in the atlas
CARDS = {
    "frond_a": (0, 0, 384, 1024), "frond_b": (384, 0, 384, 1024),
    "tuft_a": (768, 0, 640, 512), "tuft_b": (1408, 0, 640, 512), "tuft_c": (768, 512, 640, 512),
    "clover_a": (1408, 512, 512, 512), "clover_b": (1536, 1024, 512, 512),
    "sprig_a": (0, 1024, 768, 1024), "sprig_b": (768, 1024, 768, 1024),
    "rosette": (1536, 1536, 512, 512),
}


def scan_picture(asset, key):
    u = files_of(asset)[key]["2k"]
    u = u.get("png", u.get("jpg"))["url"]
    return Image.open(fetch(u, os.path.join(CACHE, "tex", f"{asset}_{key}.{u[-3:]}")))


def cutouts(asset, boxes, whole=True):
    """RGBA pieces of a plant scan's texture. `whole` keeps only the largest shape in each box."""
    d = np.asarray(scan_picture(asset, "Diffuse").convert("RGB"))
    al = np.asarray(scan_picture(asset, "Alpha").convert("L"))
    credit(asset)
    out = []
    for x0, y0, x1, y1 in boxes:
        a = al[y0:y1, x0:x1].copy()
        if whole:
            lab, n = label(a > 100)
            big = 1 + int(np.argmax(np.bincount(lab.ravel())[1:]))
            a[~binary_dilation(lab == big, iterations=3)] = 0
        im = Image.fromarray(np.dstack([d[y0:y1, x0:x1], a]), "RGBA")
        out.append(im.crop(im.getbbox()))
    return out


def stamp(canvas, piece, foot, height, turn, shade=1.0):
    """Paste `piece` (growing upwards from its bottom centre) so that its foot is at `foot`."""
    w = max(int(piece.width * height / piece.height), 1)
    p = piece.resize((w, max(int(height), 1)), Image.LANCZOS)
    a = np.asarray(p).astype(np.float32)
    a[..., :3] *= shade
    p = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    side = 2 * max(w, p.height) + 2
    big = Image.new("RGBA", (side, side))
    big.paste(p, (side // 2 - w // 2, side // 2 - p.height))
    big = big.rotate(turn, resample=Image.BICUBIC)
    layer = Image.new("RGBA", canvas.size)
    layer.paste(big, (int(foot[0]) - big.width // 2, int(foot[1]) - big.height // 2))
    canvas.alpha_composite(layer)


def sprig(leaves, w, h, seed):
    """A bilberry-like sprig: forking twigs crowded with small leaves."""
    rng = random.Random(seed)
    c = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(c)
    stems = []
    for k in range(7):
        x, y = w * 0.5 + rng.uniform(-20, 20), h - 4.0
        lean = (k - 3) * 0.2 + rng.uniform(-0.1, 0.1)
        reach = h * rng.uniform(0.55, 0.86) * (1 - abs(k - 3) * 0.07)
        pts = [(x, y)]
        for i in range(1, 9):
            lean += rng.uniform(-0.12, 0.12)
            x += math.sin(lean) * reach / 8
            y -= math.cos(lean) * reach / 8
            pts.append((min(max(x, 70), w - 70), max(y, 90)))
        for i in range(8):
            d.line([pts[i], pts[i + 1]], fill=(92, 78, 46, 255), width=max(11 - i, 3))
        stems.append(pts)
    spots = [(pts, i) for pts in stems for i in range(2, 9) for _ in range(3)]
    rng.shuffle(spots)
    for pts, i in spots:
        x = pts[i][0] + rng.uniform(-10, 10)
        y = pts[i][1] + rng.uniform(-10, 10)
        side = rng.choice((-1, 1)) * rng.uniform(20, 100)
        stamp(c, rng.choice(leaves), (x, y), rng.uniform(80, 130), side if i < 8 else side * 0.3,
              rng.uniform(0.7, 1.12))
    return c


def cluster(pieces, side, count, size, seed):
    """Leaves seen from above, turned every way."""
    rng = random.Random(seed)
    c = Image.new("RGBA", (side, side))
    for i in range(count):
        r = math.sqrt((i + 0.5) / count) * (side * 0.5 - size[1])
        a = i * 2.4 + rng.uniform(-0.4, 0.4)
        foot = (side / 2 + math.cos(a) * r, side / 2 + math.sin(a) * r)
        stamp(c, rng.choice(pieces), foot, rng.uniform(*size), rng.uniform(-180, 180),
              0.72 + 0.4 * i / count)
    return c


def card_pictures():
    fronds = cutouts("fern_02", [(177, 225, 485, 1947), (638, 47, 936, 1567)])
    tufts = cutouts("grass_medium_01", [(390, 1515, 1015, 1815), (486, 1808, 1029, 2040), (48, 1785, 416, 2040)])
    sorrel = cutouts("shrub_sorrel_01", [(7, 25, 800, 745), (925, 37, 1768, 803), (34, 873, 876, 1639)])
    leaves = cutouts("shrub_04", [(1053, 154, 1253, 875), (480, 1310, 674, 1878), (767, 1430, 983, 1901),
                                  (883, 820, 1098, 1291), (266, 202, 461, 658), (1242, 789, 1421, 1195),
                                  (1127, 1399, 1305, 1805)])
    # the scan smears the stem colour under each tuft: trim it off
    tufts = [t.crop((0, 0, t.width, round(t.height * (1 - cut)))) for t, cut in
             zip(tufts, (0.07, 0.1, 0.14))]
    tufts = [t.crop(t.getbbox()) for t in tufts]
    pics = {}
    for k, im in zip(("frond_a", "frond_b"), fronds):
        w, h = CARDS[k][2:]
        pics[k] = im.resize((w - 12, h - 12), Image.LANCZOS)
    for k, im in zip(("tuft_a", "tuft_b", "tuft_c"), tufts):
        w, h = CARDS[k][2:]
        pics[k] = im.resize((w - 12, h - 12), Image.LANCZOS)
    pics["clover_a"] = cluster(sorrel, 500, 24, (100, 130), 1)
    pics["clover_b"] = cluster(sorrel, 500, 15, (105, 140), 2)
    pics["sprig_a"] = sprig(leaves, 756, 1012, 3)
    pics["sprig_b"] = sprig(leaves, 756, 1012, 4)
    pics["rosette"] = cluster(leaves, 500, 55, (90, 135), 5)
    return pics


# mean linear albedo of each kind of card
PLANT_COLOUR = {"frond": (0.058, 0.100, 0.018), "tuft": (0.105, 0.118, 0.028),
                "clover": (0.066, 0.115, 0.020), "sprig": (0.060, 0.094, 0.020), "rosette": (0.060, 0.094, 0.020)}


def build_plant_atlas():
    col = np.zeros((PLANT_SIZE, PLANT_SIZE, 3), np.float32)
    alpha = np.zeros((PLANT_SIZE, PLANT_SIZE), np.float32)
    for name, im in card_pictures().items():
        x, y, w, h = CARDS[name]
        cell = Image.new("RGBA", (w, h))
        cell.paste(im, ((w - im.width) // 2, h - 6 - im.height))
        a = np.asarray(cell, np.float32) / 255
        solid = a[..., 3] > 0.5
        lin = to_lin(a[..., :3])
        kind = name.split("_")[0]
        mean = np.array(PLANT_COLOUR[kind], np.float32)
        have = lin[solid].mean(0)
        l = (lin @ LUMA)[..., None]
        lin = (l + (lin - l) * 0.75) * (mean / have)
        # carry the colour out past the cut edge, for clean mipmaps
        idx = distance_transform_edt(~solid, return_distances=False, return_indices=True)
        col[y:y + h, x:x + w] = lin[idx[0], idx[1]]
        alpha[y:y + h, x:x + w] = a[..., 3]
    srgb = (to_srgb(col) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(np.dstack([srgb, (alpha * 255).astype(np.uint8)]), "RGBA").save(os.path.join(ART, "plants_albedo.png"))
    # gentle relief from the leaves' own shading (row 0 is the top here, so green is +dh/drow)
    height = gaussian_filter((col @ LUMA) * alpha, 2.0) * 18
    gy, gx = np.gradient(height)
    n = np.dstack([-gx, gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray((np.clip(n * 0.5 + 0.5, 0, 1) * 255 + 0.5).astype(np.uint8)).save(
        os.path.join(ART, "plants_normal.jpg"), quality=92)


# ---------------------------------------------------------------- plants: the cards
class Cards:
    """Collects bent cards with their normals and vertex colours into one mesh."""
    def __init__(self):
        self.verts, self.faces, self.uvs, self.normals, self.colours = [], [], [], [], []

    def strip(self, card, spine, sides, centre, phase, round_=0.65, fold=0.0, crop=(0, 1), ao=(0.45, 1.0), wind=1.0):
        """spine: points from foot to tip; sides: half-width vector at each. fold lifts the edges."""
        x, y, w, h = CARDS[card]
        cols = (-1, 0, 1) if fold else (-1, 1)
        first = len(self.verts)
        n = len(spine) - 1
        for i, (p, s) in enumerate(zip(spine, sides)):
            t = i / n
            along = (spine[min(i + 1, n)] - spine[max(i - 1, 0)]).normalized()
            face = s.cross(along).normalized()
            if face.z < 0:
                face.negate()
            for c in cols:
                v = p + s * c + face * (fold * s.length * abs(c))
                u = crop[0] + (crop[1] - crop[0]) * (c + 1) / 2
                self.verts.append(v)
                self.uvs.append(((x + 3 + u * (w - 6)) / PLANT_SIZE, 1 - (y + h - 3 - t * (h - 6)) / PLANT_SIZE))
                out = (v - centre).normalized()
                self.normals.append((face * (1 - round_) + out * round_ + Vector((0, 0, 0.25))).normalized())
                self.colours.append((ao[0] + (ao[1] - ao[0]) * min(t * 1.4, 1), wind * t ** 1.3, phase))
        m = len(cols)
        for i in range(n):
            for k in range(m - 1):
                a = first + i * m + k
                quad = [a, a + 1, a + m + 1, a + m]
                p0, p1, p2 = self.verts[quad[0]], self.verts[quad[1]], self.verts[quad[2]]
                # front faces look the way the normals do
                if (p1 - p0).cross(p2 - p0).dot(sum((self.normals[q] for q in quad), Vector())) < 0:
                    quad.reverse()
                self.faces += [(quad[0], quad[1], quad[2]), (quad[0], quad[2], quad[3])]

    def build(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        uv = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            poly.use_smooth = True
            for li in poly.loop_indices:
                uv.data[li].uv = self.uvs[me.loops[li].vertex_index]
        me.normals_split_custom_set_from_vertices([tuple(n) for n in self.normals])
        o = new_object(name, me)
        set_colour(o, self.colours)
        me.materials.append(kit_material("plants"))
        return o


def arc(foot, azimuth, length, rise, droop, segments, bend=1.3):
    """Points of a blade that leaves the ground at `rise` and curves over by `droop` (radians)."""
    fwd = Vector((math.cos(azimuth), math.sin(azimuth), 0))
    pts = [foot.copy()]
    for i in range(segments):
        e = rise - droop * ((i + 0.5) / segments) ** bend
        pts.append(pts[-1] + (fwd * math.cos(e) + Vector((0, 0, math.sin(e)))) * (length / segments))
    return pts, Vector((-fwd.y, fwd.x, 0))


def fern(spread, level, seed):
    rng = random.Random(seed)
    big = spread > 0.6
    count, segs, fold = [(10 if big else 8, 6, 0.22), (8 if big else 7, 5, 0), (6 if big else 5, 2, 0)][level]
    c = Cards()
    young = 2 if level == 0 and big else 0
    for k in range(count + young):
        az = k * 2.39996 + rng.uniform(-0.25, 0.25)
        inner = k % 3 == 2 or k >= count
        length = spread * rng.uniform(0.56, 0.68) * (0.72 if inner else 1.0)
        rise = rng.uniform(1.2, 1.42) if inner else rng.uniform(0.85, 1.18)
        droop = rng.uniform(0.9, 1.3) if inner else rng.uniform(1.05, 1.5)
        card = ("frond_a", "frond_b")[k % 2]
        ratio = CARDS[card][2] / CARDS[card][3]
        foot = Vector((math.cos(az) * 0.025, math.sin(az) * 0.025, -0.02))
        n = 3 if k >= count else segs
        spine, side = arc(foot, az, length, rise, droop, n)
        half = length * ratio * (0.52 if level < 2 else 0.62)
        side = Matrix.Rotation(rng.uniform(-0.25, 0.25), 3, (spine[-1] - spine[0]).normalized()) @ side
        c.strip(card, spine, [side * half] * len(spine), Vector((0, 0, -0.1)), rng.random(),
                round_=0.45, fold=fold if k < count else 0, ao=(0.3, 1.0), wind=0.8)
    return c


def bush(level, seed):
    rng = random.Random(seed)
    c = Cards()
    centre = Vector((0, 0, 0.08))
    upright, tops, segs, size = [(48, 30, 2, 1.0), (18, 8, 2, 1.45), (9, 3, 1, 2.1)][level]
    for k in range(upright):
        r = math.sqrt((k + 0.5) / upright)
        az = k * 2.39996
        foot = Vector((math.cos(az) * r * 0.22, math.sin(az) * r * 0.22, -0.02))
        length = rng.uniform(0.24, 0.34) * (1.12 - 0.25 * r) * (1 + (size - 1) * 0.3)
        spine, side = arc(foot, az + rng.uniform(-0.4, 0.4), length, 1.5 - r * 0.6, 0.35, segs)
        side = Matrix.Rotation(rng.uniform(-0.9, 0.9), 3, "Z") @ side
        half = length * 0.37 * size
        c.strip(("sprig_a", "sprig_b")[k % 2], spine, [side * half] * len(spine), centre, rng.random(),
                ao=(0.35, 1.0), wind=0.5)
    for k in range(tops):
        r = math.sqrt((k + rng.random()) / tops) * 0.26
        az = k * 2.39996 + rng.uniform(-0.7, 0.7)
        z = 0.27 - r * r * 2.0 + rng.uniform(-0.09, 0.05)
        mid = Vector((math.cos(az) * r, math.sin(az) * r, z))
        tilt = Vector((math.cos(az), math.sin(az), rng.uniform(-0.8, 0.5))).normalized()
        s = 0.058 * size * rng.uniform(0.75, 1.3)
        side = Vector((-math.sin(az), math.cos(az), 0))
        c.strip("rosette", [mid - tilt * s, mid + tilt * s], [side * s] * 2, centre, rng.random(),
                ao=(0.85, 1.0), wind=0.5)
    for v in c.verts:
        v.x, v.y = v.x * 0.8, v.y * 0.8
    return c


def grass(tall, level, seed):
    rng = random.Random(seed)
    c = Cards()
    count, segs = ([(10, 3), (6, 2), (4, 1)] if tall else [(15, 2), (6, 2), (4, 1)])[level]
    for k in range(count):
        az = k * 2.39996 + rng.uniform(-0.3, 0.3)
        r = math.sqrt((k + 0.5) / count) * (0.085 if tall else 0.07)
        foot = Vector((math.cos(az) * r, math.sin(az) * r, -0.04 if tall else -0.022))
        if tall:
            card = ("tuft_a", "tuft_b")[k % 2]
            length = rng.uniform(0.36, 0.52)
            spine, side = arc(foot, az, length, rng.uniform(1.3, 1.5), rng.uniform(0.5, 1.1), segs, 1.6)
            half = rng.uniform(0.085, 0.12) * (1.25 if level == 2 else 1)
        else:
            card = ("tuft_c", "tuft_b")[k % 2]
            length = rng.uniform(0.14, 0.23)
            spine, side = arc(foot, az, length, rng.uniform(1.0, 1.4), rng.uniform(0.3, 0.8), segs)
            half = rng.uniform(0.07, 0.10) * (1.25 if level == 2 else 1)
        # half of the cards cross the middle, so the tuft is not a hollow ring
        side = Matrix.Rotation(rng.uniform(-0.6, 0.6) + (1.5 if k % 3 == 1 else 0), 3, "Z") @ side
        crop = (0, 0.62) if k % 4 < 2 else (0.38, 1)
        c.strip(card, spine, [side * half] * len(spine), Vector((0, 0, -0.05)), rng.random(),
                round_=0.5, crop=crop, ao=(0.4, 1.0))
    return c


def clover(level, seed):
    rng = random.Random(seed)
    c = Cards()
    count, size = [(24, 0.064), (10, 0.098), (3, 0.17)][level]
    for k in range(count):
        r = math.sqrt((k + 0.5) / count) * (0.2 - size * 0.55)
        az = k * 2.39996 + rng.uniform(-0.3, 0.3)
        mid = Vector((math.cos(az) * r, math.sin(az) * r, rng.uniform(0.018, 0.055) * (1.1 - r * 2)))
        turn = rng.uniform(0, 6.3)
        fwd = Vector((math.cos(turn), math.sin(turn), rng.uniform(-0.22, 0.22))).normalized()
        side = fwd.cross(Vector((0, 0, 1))).normalized()
        side.rotate(Matrix.Rotation(rng.uniform(-0.2, 0.2), 3, fwd))
        s = size * rng.uniform(0.8, 1.15)
        c.strip(("clover_a", "clover_b")[k % 2], [mid - fwd * s, mid + fwd * s], [side * s] * 2,
                Vector((0, 0, -0.3)), rng.random(), round_=0.35, ao=(0.75 + 4 * mid.z, 0.75 + 4 * mid.z), wind=0.25)
    return c


def build_plants():
    reset()
    build_plant_atlas()
    kits = {"fern_a": lambda level: fern(0.74, level, 1), "fern_b": lambda level: fern(0.49, level, 2),
            "bush_a": lambda level: bush(level, 3), "grass_a": lambda level: grass(True, level, 4),
            "grass_b": lambda level: grass(False, level, 5), "clover": lambda level: clover(level, 6)}
    for kit, make in kits.items():
        lods = [make(level).build(f"{kit}_LOD{level}") for level in range(3)]
        export(kit, lods)
        for o in lods:
            bpy.data.objects.remove(o)


if __name__ == "__main__":
    stages = sys.argv[1:] or ["ground", "rocks", "wood", "plants"]
    if "ground" in stages:
        build_ground()
    if "rocks" in stages:
        build_rocks()
    if "wood" in stages:
        build_wood()
    if "plants" in stages:
        build_plants()
