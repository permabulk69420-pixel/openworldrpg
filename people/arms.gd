extends "fighter.gd"
## The same body, but with nothing in its hands: each fist goes its own way.

const KNUCKLES := .088 # from the wrist
const BENDS := 32. # degrees that a wrist gives, and
const FIRM := 7. # when he strikes with it

var fist: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO] # where the knuckles are, in the world. Left, right
var points: Array[Vector3] = [Vector3.UP, Vector3.UP] # which way they look, and
var thumb: Array[Vector3] = [Vector3.BACK, Vector3.BACK] # where the thumb is
var firm: Array[float] = [0., 0.] # 1 is a wrist held straight behind the fist
var knuckles: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO] # and where they have come to, if the arm is long enough

func _arm(i: int, _blade: Transform3D) -> void:
    var inside := skeleton.global_transform.affine_inverse()
    var on := (inside.basis * points[i]).normalized()
    var s := "l" if i == 0 else "r"
    var upper := StringName("upperarm_" + s)
    var lower := StringName("lowerarm_" + s)
    var end := inside * fist[i]
    _follow(StringName("clavicle_" + s))
    now[StringName("clavicle_" + s)] = now[&"spine_03"]
    _follow(upper)
    var a := (rest[lower].origin - rest[upper].origin).length()
    var b := (rest[StringName("hand_" + s)].origin - rest[lower].origin).length()
    var most := deg_to_rad(lerpf(BENDS, FIRM, firm[i]))
    for n in 3:
        var arm := _bend(spot[upper], end - on * KNUCKLES, a, b, elbow[i])
        var fore: Vector3 = (arm[1] - arm[0]).normalized()
        var off := fore.angle_to(on)
        if off <= most + .01:
            break
        on = fore.slerp(on, most / off) if off < 3.1 else fore
    var up := inside.basis * thumb[i]
    up = (up - on * up.dot(on)).normalized()
    # In the right hand everything lies the other way round.
    var x := on if i == 0 else -on
    var held: Dictionary = hands["l" if i == 0 else "r"]
    var turned: Basis = Basis(x, up, x.cross(up)) * (held.hold as Basis)
    _reach(i, turned, end - on * KNUCKLES)
    var hand := &"hand_l" if i == 0 else &"hand_r"
    knuckles[i] = skeleton.global_transform * (spot[hand] + on * KNUCKLES)
