"""Gives the innkeeper her clips behind the bar (wipe, lean) without rebuilding her: the clips are baked onto a
bare copy of her skeleton and spliced into people/innkeeper.glb, so mesh, textures and idle stay as they were.

  python3 bl.py - tools/people_bar.py"""
import os, sys, json, struct, tempfile
import numpy as np, bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import people_mh as MH
import people_anim as A
import people_cast
from people_cast import v, TAU

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOP, EDGE = 1.05, 0.45                                   # the counter's top, and how far ahead its near edge is


def clips():
    hand = lambda sg, x, y, z, turn=0.25, dip=0.05: (v(sg * x, -y, z), v(-sg * turn, -1, dip), v(0, 0, -1))
    base = dict(hip=v(0, -0.02, -0.015), pelvis=v(4, 0, 0), spine=v(12, 0, 0), head=v(2, 0, 0),
                foot_l=v(0.04, -0.05, 0), foot_r=v(-0.04, 0.05, 0), footyaw_l=14.0, footyaw_r=-14.0,
                hand_l=hand(1, 0.19, 0.50, TOP + 0.036), hand_r=hand(-1, 0.19, 0.50, TOP + 0.036),
                elbow_l=v(0.9, 0.5, -0.1), elbow_r=v(-0.9, 0.5, -0.1), shrug_l=2.0, shrug_r=2.0, curl_l=0.4, curl_r=0.4)

    def wipe(t):
        T = 6.0
        t = t % T
        P = dict(base)
        # round and round, easing off for a moment to look up
        look = np.exp(-((t - 4.6) / 0.55) ** 2)
        ph = TAU * 4 * (t / T) - 0.9 * np.sin(TAU * t / T)
        r = 0.075 * (1 - 0.8 * look)
        drift = 0.045 * np.sin(TAU * t / T)
        cx, cy = -0.09 + drift + r * np.cos(ph), 0.575 + 0.65 * r * np.sin(ph)
        P["hand_r"] = (v(cx, -cy + 0.04, TOP + 0.034), v(0.3 + 0.12 * np.cos(ph), -1, 0.04), v(0, 0, -1))
        P["hand_l"] = hand(1, 0.21, 0.50, TOP + 0.036, 0.45)
        P["hip"] = base["hip"] + v(0.012 * np.cos(ph) + drift * 0.3, -0.006 * np.sin(ph), 0)
        P["spine"] = v(15 - 4 * look, 2.5 * np.cos(ph), -1.5 * np.cos(ph))
        P["head"] = v(15 - 19 * look, -6 * np.cos(ph) * (1 - look) + 17 * look, 3 * look)
        P["shrug_r"] = 3.0 + 3.0 * np.sin(ph)
        return P

    def lean(t):
        T = 8.0
        t = t % T
        a = TAU * t / T
        P = dict(base)
        sway, br = np.sin(a), np.sin(a * 3)
        P["hip"] = v(0.02 * sway, -0.025, -0.02 - 0.003 * br)
        P["pelvis"] = v(6, 0, -2.0 * sway)
        P["spine"] = v(16 + 0.8 * br, 2.0 * np.sin(a + 1), 2.2 * sway)
        nod = sum(np.exp(-((t - c) / 0.16) ** 2) for c in (1.9, 2.35, 5.7))
        tilt = np.interp(t, [0, 0.8, 1.8, 3.6, 4.6, 6.4, 7.3, 8], [0, 7, 7, 7, -6, -6, 0, 0])
        yaw = np.interp(t, [0, 1.0, 3.4, 4.4, 6.6, 7.6, 8], [3, 10, 10, -12, -12, 3, 3])
        P["head"] = v(-8 + 9 * nod, yaw, tilt)
        P["hand_l"] = hand(1, 0.20, 0.51, TOP + 0.036, 0.5)
        P["hand_r"] = hand(-1, 0.20, 0.51, TOP + 0.036, 0.5)
        return P
    return {"wipe": (6.0, wipe), "lean": (8.0, lean)}


def read_glb(path):
    d = open(path, "rb").read()
    n = struct.unpack_from("<I", d, 12)[0]
    j = json.loads(d[20:20 + n])
    m = struct.unpack_from("<I", d, 20 + n)[0]
    return j, bytearray(d[28 + n:28 + n + m])


def write_glb(path, j, blob):
    while len(blob) % 4:
        blob += b"\0"
    j["buffers"][0]["byteLength"] = len(blob)
    s = json.dumps(j, separators=(",", ":")).encode()
    s += b" " * (-len(s) % 4)
    d = struct.pack("<III", 0x46546C67, 2, 28 + len(s) + len(blob))
    d += struct.pack("<II", len(s), 0x4E4F534A) + s + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob)
    open(path + ".part", "wb").write(d)
    os.replace(path + ".part", path)


def splice(target, source):
    """Copies the source's animations into the target, matching bones by name; same-named ones are replaced."""
    j, blob = read_glb(target)
    s, sblob = read_glb(source)
    nodes = {n["name"]: i for i, n in enumerate(j["nodes"])}
    new = {a["name"] for a in s["animations"]}
    j["animations"] = [a for a in j["animations"] if a["name"] not in new]
    seen = {}

    def copy(i):
        if i not in seen:
            acc = dict(s["accessors"][i])
            view = s["bufferViews"][acc["bufferView"]]
            while len(blob) % 4:
                blob.append(0)
            at = view.get("byteOffset", 0)
            j["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": view["byteLength"]})
            blob.extend(sblob[at:at + view["byteLength"]])
            acc["bufferView"] = len(j["bufferViews"]) - 1
            j["accessors"].append(acc)
            seen[i] = len(j["accessors"]) - 1
        return seen[i]

    for a in s["animations"]:
        samplers = [dict(x, input=copy(x["input"]), output=copy(x["output"])) for x in a["samplers"]]
        channels = [{"sampler": c["sampler"], "target": {"node": nodes[s["nodes"][c["target"]["node"]]["name"]],
                                                        "path": c["target"]["path"]}} for c in a["channels"]]
        j["animations"].append({"name": a["name"], "samplers": samplers, "channels": channels})
    write_glb(target, j, blob)
    return [a["name"] for a in j["animations"]]


def main():
    MH.fetch()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    p = people_cast.innkeeper(MH.Base())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig = A.Rig(p.body)
    rig.grips = p.grips
    arm = A.make_armature(p.body, "innkeeper")
    me = bpy.data.meshes.new("t")                        # a token skin, so that the bones export as a skeleton
    me.from_pydata([(0, 0, 0), (0.01, 0, 0), (0, 0.01, 0)], [], [(0, 1, 2)])
    ob = bpy.data.objects.new("t", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.vertex_groups.new(name="Root").add([0, 1, 2], 1.0, "REPLACE")
    ob.parent = arm
    ob.modifiers.new("skin", "ARMATURE").object = arm
    A.bake_clips(arm, rig, clips())
    bpy.context.scene.render.fps = A.FPS
    tmp = os.path.join(tempfile.mkdtemp(), "clips.glb")
    bpy.ops.export_scene.gltf(
        filepath=tmp, export_format="GLB", export_yup=True, export_image_format="NONE", export_animations=True,
        export_animation_mode="ACTIONS", export_force_sampling=True, export_frame_range=False, export_skins=True,
        export_optimize_animation_size=True, export_anim_single_armature=True, export_def_bones=False)
    print("clips now", splice(os.path.join(ROOT, "people", "innkeeper.glb"), tmp))
    os.remove(tmp)


if __name__ == "__main__":
    main()
