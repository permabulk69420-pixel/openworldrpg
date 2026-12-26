extends "fighter.gd"
## The same body, but with nothing in its hands: each fist goes its own way.

const KNUCKLES := .088 # from the wrist

var fist: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO] # where the knuckles are, in the world. Left, right
var points: Array[Vector3] = [Vector3.UP, Vector3.UP] # which way they look, and
var thumb: Array[Vector3] = [Vector3.BACK, Vector3.BACK] # where the thumb is
var knuckles: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO] # and where they have come to, if the arm is long enough

func _arm(i: int, _blade: Transform3D) -> void:
    var inside := skeleton.global_transform.affine_inverse()
    var on := (inside.basis * points[i]).normalized()
    var up := inside.basis * thumb[i]
    up = (up - on * up.dot(on)).normalized()
    # In the left hand everything lies the other way round.
    var x := on if i == 1 else -on
    var held: Dictionary = hands["l" if i == 0 else "r"]
    var turned: Basis = Basis(x, up, x.cross(up)) * (held.hold as Basis)
    _reach(i, turned, inside * fist[i] - on * KNUCKLES)
    var hand := &"hand_l" if i == 0 else &"hand_r"
    knuckles[i] = skeleton.global_transform * (spot[hand] + on * KNUCKLES)
