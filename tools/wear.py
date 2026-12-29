"""What can be worn, rendered for tools/book_art.py to make its pen drawings from, as tools/things.py does for the rest. It takes the
clothes from tools/people_you.py before they are simplified. The necklace and the bracelet are only drawings so far: they
stand for their empty places on the armour page. From the repo root:

    python3 /home/claude/work/hh/bl.py - tools/wear.py [name ...]
"""

import math
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, "tools")
import people_bake as B  # noqa: E402
import people_geo as G  # noqa: E402
import people_mh as MH  # noqa: E402
import people_you  # noqa: E402
import things as T  # noqa: E402

PARTS = {}


def undress(who):
    """Everything on him as points, faces and colours, and his joints."""
    p = getattr(people_you, who)(MH.Base())
    out = {}
    for x in p.parts:
        if x.name.split("_")[0] not in ("kettle", "kettleedge", "kettleunder", "gauntlet", "hands", "jerkin", "tunic", "hose", "boots") or (x.name == "hands" and x.slot != "gloves"):
            continue
        h = x.high if x.name != "hands" and len(x.high.V) > len(x.V) else B.High(np.asarray(x.V), G.tris_of(x.F))
        P = np.asarray(h.V, float)
        out[x.name] = (P, np.asarray(h.T), np.asarray(x.shader(P, h.N, np.ones(len(P)), None)[0]))
    PARTS[who] = (out, {k: np.asarray(a) for k, a in p.J.items()})


def ob(name, V, F, C):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in V], [], [tuple(map(int, f)) for f in F])
    a = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.c_[np.clip(C, 0, 1), np.ones(len(C))].astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree
    p = n.nodes["Principled BSDF"]; p.inputs["Roughness"].default_value = .75
    t = n.nodes.new("ShaderNodeVertexColor"); t.layer_name = "Col"; n.links.new(t.outputs[0], p.inputs["Base Color"])
    me.materials.append(m)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o

def of(which, *names):
    out = []
    for n, (V, F, C) in PARTS[which][0].items():
        if n in names: out.append(ob(n, V, F, C))
    return out

def gloves(fine):
    """Both, side by side, fingers down, as if laid on a table."""
    out, J = [], PARTS["you_armour"][1]
    for s, sg in (("l", 1), ("r", -1)):
        w, e = J["hand_" + s], J["lowerarm_" + s]
        up = (e - w) / np.linalg.norm(e - w)
        f = J["index_01_" + s] - J["pinky_01_" + s] if "index_01_" + s in J else np.array([0, -1, 0])
        x = f - up * (f @ up); x /= np.linalg.norm(x); y = np.cross(up, x)
        for n in ("hands", "gauntlet_" + s):
            V, F, C = PARTS["you_head" if n == "hands" else "you_armour"][0][n]
            V = np.asarray(V); keep = sg * V[:, 0] > 0
            if n == "hands": keep &= (V - w) @ up < .03
            idx = -np.ones(len(V), int); idx[keep] = np.arange(keep.sum())
            F2 = idx[np.asarray(F)]; F2 = F2[(F2 >= 0).all(1)]
            q = V[keep] - w
            P = np.c_[q @ x, q @ y, q @ up]
            if s == "r": P = P * [-1, -1, 1] if np.linalg.det(np.array([x, y, up])) < 0 else P
            a = math.radians(-9 * sg); c, z = math.cos(a), math.sin(a)
            P = np.c_[P[:, 0] * c - P[:, 2] * z, P[:, 1], P[:, 0] * z + P[:, 2] * c] + [sg * .075, -.02 * sg, .02 * sg]
            out.append(ob(n, P, F2, np.asarray(C)[keep]))
    return out

def necklace(fine):
    out = []
    cord, bronze = T.look("cord", col=(.10, .055, .03)), T.look("bronze", col=(.42, .25, .09), rough=.35, metal=.0)
    n = 60
    pts = [(math.sin(a) * .085 * (1 - .25 * max(0, -math.cos(a)) ** 2), 0, math.cos(a) * .10 - .0) for a in (i / n * math.tau for i in range(n))]
    out.append(T.tube("cord", pts, .0028, cord, True, fine=3))
    bpy.ops.mesh.primitive_torus_add(major_radius=.024, minor_radius=.0042, major_segments=48, minor_segments=12, location=(0, -.004, -.134), rotation=(math.pi / 2, 0, 0)); r = bpy.context.object; r.data.materials.append(bronze); out.append(r)
    for a in (0, math.pi / 2):
        bpy.ops.mesh.primitive_cylinder_add(radius=.0034, depth=.044, vertices=14, location=(0, -.004, -.134), rotation=(0, a, 0)); r = bpy.context.object; r.data.materials.append(bronze); out.append(r)
    bpy.ops.mesh.primitive_torus_add(major_radius=.0065, minor_radius=.002, major_segments=24, minor_segments=8, location=(0, -.004, -.104), rotation=(0, math.pi / 2, 0)); r = bpy.context.object; r.data.materials.append(bronze); out.append(r)
    for o in out:
        if o.type == "MESH":
            for f in o.data.polygons: f.use_smooth = True
    return out

def bracelet(fine):
    """Two bronze wires wound round each other, open on one side."""
    bronze = T.look("bronze", col=(.42, .25, .09), rough=.35)
    out, n = [], 150
    for k in (0, math.pi):
        pts = []
        for i in range(n + 1):
            a = math.radians(-62) - math.radians(236 + 0) * i / n - math.radians(28); b = k + i / n * math.tau * 9
            r = .034 + .0034 * math.cos(b)
            pts.append((math.cos(a) * r, math.sin(a) * r * .86, .0034 * math.sin(b)))
        out.append(T.tube("wire", pts, .0032, bronze, False, fine=3))
    for i in (0, -1):
        p = Vector(pts[i]); bpy.ops.mesh.primitive_uv_sphere_add(radius=.0085, location=p, segments=24, ring_count=16); o = bpy.context.object; o.data.materials.append(bronze)
        for f in o.data.polygons: f.use_smooth = True
        out.append(o)
    return out

T.THINGS = {
    "helmet": (lambda f: of("you_head", "kettle", "kettleedge", "kettleunder"), (.35, -1, .22), (0, 0, 1), 0),
    "jerkin": (lambda f: of("you_armour", "jerkin"), (.25, -1, .10), (0, 0, 1), 0),
    "gloves": (gloves, (0, -1, 0), (0, 0, 1), 0),
    "tunic": (lambda f: of("you", "tunic"), (.0, -1, .05), (0, 0, 1), 0),
    "hose": (lambda f: of("you", "hose"), (.25, -1, .05), (0, 0, 1), 0),
    "boots": (lambda f: of("you", "boots"), (.55, -1, .30), (0, 0, 1), 0),
    "necklace": (necklace, (0, -1, 0), (0, 0, 1), 0),
    "bracelet": (bracelet, (.25, -1, .75), (0, 0, 1), 0),
}

if __name__ == "__main__":
    MH.fetch()
    for who in ("you", "you_armour", "you_head"):
        undress(who)
    for name in sys.argv[1:] or list(T.THINGS):
        T.render(name)
