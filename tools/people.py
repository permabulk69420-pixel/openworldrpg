"""Builds the townspeople: body, clothes and gear, one texture atlas each, rig and clips, GLB.

  python3 bl.py - tools/people.py [name ...] [--quick]     (no names: everyone)
  python3 bl.py - tools/people_check.py name ...           (renders of the exported files)

Source assets (MakeHuman CC0 data, Poly Haven CC0 textures) are fetched into $PEOPLE_DATA once."""
import os, sys, time
import numpy as np, bpy, bmesh
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import people_mh as MH
import people_geo as G
import people_bake as B
import people_anim as A
from people_wear import Person
import people_bandit
import people_butcher
import people_cast
import people_folk
import people_guard
import people_herbs
import people_hill
import people_sit
import people_pit
import people_tavern
import people_you

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "people")


def finish(p, quick=False):
    """Unwrap, bake, rig, animate and export one person."""
    t0 = time.time()
    name = p.name
    # everything is written aside and swapped in at the end: what is in people/ is always complete
    stage = os.path.join(OUT, ".stage_" + name)
    os.makedirs(stage, exist_ok=True)
    arm_body = p.body
    main = [x for x in p.parts if x.mat == 0]
    hair = [x for x in p.parts if x.mat == 1 and not getattr(x, "cards", False)]
    cards = [x for x in p.parts if getattr(x, "cards", False)]     # alpha cards: own UVs on a painted atlas
    size = p.size if not quick else 1024
    B.unwrap(main, size)
    if hair:
        B.unwrap(hair, 512, 4)
    highs = list({id(x.high): x.high for x in p.parts if x.high}.values())
    if getattr(p, "shades", None):                       # things that are never worn together
        for slot, others in p.shades.items():
            mine = [x for x in main if x.slot == slot]
            if mine:
                B.occlusion(list({id(x.high): x.high for x in mine}.values()), G.join(*[(x.V, x.F) for x in main if x.slot == slot or x.slot in others]), rays=32)
    else:
        B.occlusion(highs, G.join(*[(x.V, x.F) for x in main]), rays=16 if quick else 32)
    for part in p.parts:                                 # pale linen: folds must not read as holes
        if part.name in ("wimple", "wimplehem", "gorget", "throat", "kerchieffold", "hairband", "kerchief", "collar"):
            part.high.ao = np.maximum(part.high.ao, 0.72)
    print("occlusion", round(time.time() - t0, 1))
    used = B.bake(main, size, os.path.join(stage, name + "_albedo.jpg"), os.path.join(stage, name + "_normal.jpg"))
    print("bake", round(time.time() - t0, 1), "atlas used %.0f%%" % (used * 100))
    for x in p.parts:                             # parts modelled as they sit: baked so, then unposed to rest
        if getattr(x, "rest", None) is not None:
            x.ao = x.high.lookup(x.V)[2]
            x.V = x.rest
    if hair:
        B.bake_alpha(hair, 512, os.path.join(stage, name + "_hair.png"))
    if cards:
        p.hair_atlas(os.path.join(stage, name + "_hair.png"))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig = A.Rig(arm_body)
    rig.grips = p.grips
    arm = A.make_armature(arm_body, name)
    mats = []
    for mname in [name] + ([name + "_hair"] if hair or cards else []):
        m = bpy.data.materials.new(mname)
        m.use_backface_culling = True
        mats.append(m)
    loose = getattr(p, "loose", {})            # what he can put out of his hands: a mesh of its own, near and far
    off = [x for x in p.parts if any(x.name in names for names in loose.values())]
    p.parts = [x for x in p.parts if x not in off]
    for slot, names in loose.items():
        assemble(p, slot, [x for x in off if x.name in names], mats, arm)
    slots = list(dict.fromkeys(getattr(x, "slot", "") for x in p.parts))
    if len(slots) > 1:                         # pieces that can be put on and taken off
        whole = [assemble(p, slot, [x for x in p.parts if x.slot == slot], mats, arm) for slot in slots]
        print("pieces", {o.name: sum(len(f.vertices) - 2 for f in o.data.polygons) for o in whole})
        lod0 = whole[0]
    else:
        lod0 = assemble(p, name + "_LOD0", p.parts, mats, arm)
    ntri = sum(len(f.vertices) - 2 for f in lod0.data.polygons)
    if getattr(p, "lod1", 2600) == 0:          # never seen from afar
        lod1 = lod0
    elif cards:                                # far off, the painted shells under the cards are enough
        solid = assemble(p, name + "_solid", [x for x in p.parts if not getattr(x, "cards", False)], mats, arm)
        lod1 = lod_down(solid, name + "_LOD1", p, mats, arm, getattr(p, "lod1", 2600))
        bpy.data.objects.remove(solid)
    else:
        lod1 = lod_down(lod0, name + "_LOD1", p, mats, arm, getattr(p, "lod1", 2600))
    print("tris", ntri, sum(len(f.vertices) - 2 for f in lod1.data.polygons), "bones", len(arm.data.bones))
    A.bake_clips(arm, rig, p.clips)
    bpy.context.scene.render.fps = A.FPS
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(stage, name + ".glb"), export_format="GLB", export_yup=True,
        export_image_format="NONE", export_materials="EXPORT", export_texcoords=True, export_normals=True,
        export_tangents=False, export_vertex_color="ACTIVE", export_all_vertex_colors=True,
        export_active_vertex_color_when_no_material=True, export_animations=True,
        export_animation_mode="ACTIONS", export_force_sampling=True, export_frame_range=False,
        export_skins=True, export_influence_nb=4, export_apply=False, export_optimize_animation_size=True,
        export_anim_single_armature=True, export_def_bones=False, export_morph=False)
    for fn in sorted(os.listdir(stage), key=lambda f: f.endswith(".glb")):
        os.replace(os.path.join(stage, fn), os.path.join(OUT, fn))
    os.rmdir(stage)
    if not hair and not cards and os.path.exists(os.path.join(OUT, name + "_hair.png")):
        os.remove(os.path.join(OUT, name + "_hair.png"))
    print("exported", name, round(time.time() - t0, 1), "s")


def assemble(p, oname, parts, mats, arm, simple=False):
    V, F, UV, W, AO, MI = [], [], [], [], [], []
    custom = {}
    o = 0
    for x in parts:
        V.append(x.V)
        if getattr(x, "N", None) is not None:
            custom.update({o + i: n for i, n in enumerate(x.N)})
        if getattr(x, "ao", None) is not None:
            ao = x.ao
        else:
            _, _, ao, _ = x.high.lookup(x.V)
        AO.append(ao)
        W.append(x.W)
        for f, uv in zip(x.F, x.UV):
            F.append([i + o for i in f])
            UV.append(uv)
            MI.append(x.mat)
        o += len(x.V)
    V, W, AO = np.vstack(V), np.vstack(W), np.concatenate(AO)
    me = G.to_mesh(V, F, oname)
    lay = me.uv_layers.new(name="UVMap")
    for poly, uv in zip(me.polygons, UV):
        for k, li in enumerate(poly.loop_indices):
            lay.data[li].uv = tuple(uv[k])
    col = me.color_attributes.new("Color", "BYTE_COLOR", "POINT")
    for i, a in enumerate(np.clip(AO, 0.15, 1)):
        col.data[i].color = (a, a, a, 1)
    me.color_attributes.active_color_index = 0
    me.color_attributes.render_color_index = 0
    for m in mats:
        me.materials.append(m)
    for poly, mi in zip(me.polygons, MI):
        poly.material_index = mi
        poly.use_smooth = True
    if custom:                                 # cards are lit like the head they grow on
        me.update()
        N = [tuple(custom[i]) if i in custom else tuple(v.vector) for i, v in enumerate(me.vertex_normals)]
        me.normals_split_custom_set_from_vertices(N)
    ob = bpy.data.objects.new(oname, me)
    bpy.context.scene.collection.objects.link(ob)
    # four weights a vertex
    bones = p.body.bones
    groups = [ob.vertex_groups.new(name=b) for b in bones]
    for i in range(len(V)):
        top = np.argsort(-W[i])[:4]
        w = W[i, top]
        w = np.where(w < 0.01, 0, w)
        if w.sum() <= 0:
            top, w = np.array([0]), np.array([1.0])
        w = w / w.sum()
        for j, x in zip(top, w):
            if x > 0:
                groups[j].add([i], float(x), "REPLACE")
    ob.parent = arm
    mod = ob.modifiers.new("skin", "ARMATURE")
    mod.object = arm
    return ob


def lod_down(lod0, name, p, mats, arm, target=2600):
    ob = lod0.copy()
    ob.data = lod0.data.copy()
    ob.name = name
    ob.data.name = name + "_src"
    bpy.context.scene.collection.objects.link(ob)
    ob.modifiers.clear()
    n = len(ob.data.polygons)
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio = target / n
    m.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    me.name = name
    ob.modifiers.clear()
    ob.data = me
    ob.parent = arm
    mod = ob.modifiers.new("skin", "ARMATURE")
    mod.object = arm
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    return ob


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    quick = "--quick" in sys.argv
    MH.fetch()
    os.makedirs(OUT, exist_ok=True)
    for who in args or people_cast.ORDER + ["herbalist"]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        t = time.time()
        base = MH.Base()
        module = next(m for m in (people_hill, people_tavern, people_pit, people_folk, people_herbs, people_sit, people_you, people_guard, people_butcher, people_bandit, people_cast) if hasattr(m, who))
        person = getattr(module, who)(base)
        print("built", who, round(time.time() - t, 1), {x.name: len(G.tris_of(x.F)) for x in person.parts})
        finish(person, quick)
