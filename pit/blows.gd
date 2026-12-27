extends RefCounted
## How a boxer moves: his guard and eight blows, taken from motion capture (tools/blows.py), laid out for one man's body.
## A pose is a list of vectors, and everything in it is seen from himself: left is +x, forward is +z.

enum {HIP, PELVIS, SPINE, FIST_L, FIST_R, POINTS_L, POINTS_R, THUMB_L, THUMB_R, ELBOW_L, ELBOW_R, TURN, LIFT, ALL}

class Clip:
    var frames: Array[PackedVector3Array] = []
    var long := 0.
    var back := 0. # when the fist is furthest back, and
    var lands := 0. # when it is there

    static func mix(a: PackedVector3Array, b: PackedVector3Array, k: float) -> PackedVector3Array:
        var out := a.duplicate()
        for i in ALL:
            out[i] = a[i].lerp(b[i], k)
        return out

    func at(t: float) -> PackedVector3Array:
        var f := clampf(t / long, 0., 1.) * (frames.size() - 1)
        var i := mini(int(f), frames.size() - 2)
        return mix(frames[i], frames[i + 1], f - i)

    ## Goes round.
    func round_(t: float) -> PackedVector3Array:
        var f := fposmod(t / long, 1.) * frames.size()
        var i := int(f) % frames.size()
        return mix(frames[i], frames[(i + 1) % frames.size()], f - int(f))

var clips: Dictionary[String, Clip] = {}
var body: SkeletonModifier3D

static func mix(a: PackedVector3Array, b: PackedVector3Array, k: float) -> PackedVector3Array:
    return Clip.mix(a, b, k)

## Where his chest is in that pose, and how it is turned.
func chest(p: PackedVector3Array) -> Transform3D:
    var at: Vector3 = body.rest[&"pelvis"].origin + p[HIP]
    var last := &"pelvis"
    var turned: Basis = body.euler(p[PELVIS])
    for k in 3:
        var b := StringName("spine_0%d" % (k + 1))
        at += turned * (body.rest[b].origin - body.rest[last].origin)
        turned = body.euler(p[PELVIS] + p[SPINE] * (k + 1.) / 3.)
        last = b
    return Transform3D(turned, at)

func _init(body_: SkeletonModifier3D) -> void:
    body = body_
    var data: Dictionary = (load("res://pit/blows.json") as JSON).data
    var rest: Dictionary = body.rest
    var spot := func(b: StringName) -> Vector3: return (rest[b] as Transform3D).origin
    var leg: float = (spot.call(&"thigh_l") - spot.call(&"calf_l")).length() + (spot.call(&"calf_l") - spot.call(&"foot_l")).length()
    var arm: float = (spot.call(&"upperarm_l") - spot.call(&"lowerarm_l")).length() + (spot.call(&"lowerarm_l") - spot.call(&"hand_l")).length()
    # Between his feet, as he stands when he fights.
    var middle: Vector3 = (spot.call(&"foot_l") + spot.call(&"foot_r") + body.stance[0] + body.stance[1]) / 2.
    var thighs: Vector3 = (spot.call(&"thigh_l") + spot.call(&"thigh_r")) / 2.
    for name_: String in data:
        if name_ == "rate":
            continue
        var c := Clip.new()
        c.long = data[name_].long
        c.back = data[name_].get("back", 0.)
        c.lands = data[name_].get("lands", 0.)
        var first: Array = data[name_].frames[0]
        for row: Array in data[name_].frames:
            var v := func(i: int) -> Vector3: return Vector3(row[i * 3], row[i * 3 + 1], row[i * 3 + 2])
            var p := PackedVector3Array()
            p.resize(ALL)
            p[HIP] = v.call(0) * leg + middle - thighs
            p[PELVIS] = v.call(1)
            p[SPINE] = v.call(2)
            # From his own shoulders.
            var trunk := chest(p)
            for i in 2:
                var shoulder: Vector3 = trunk * (spot.call(&"upperarm_l" if i == 0 else &"upperarm_r") - spot.call(&"spine_03"))
                p[POINTS_L + i] = (v.call(5 + i) as Vector3).normalized()
                p[FIST_L + i] = shoulder + v.call(3 + i) * arm + p[POINTS_L + i] * body.KNUCKLES
                p[THUMB_L + i] = v.call(7 + i)
                p[ELBOW_L + i] = v.call(9 + i)
            p[TURN] = Vector3(wrapf(row[33] - first[33], -180., 180.), wrapf(row[34] - first[34], -180., 180.), 0.)
            p[LIFT] = v.call(12)
            c.frames.append(p)
        clips[name_] = c
