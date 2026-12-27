extends "fighter.gd"
## A body with a bow: the left hand round the grip, the right one at the string or on its way there.

var shooting := true # with a sword in his hands he is like anybody else
var bow := Transform3D.IDENTITY # where it should be: the arrow goes along -z, and the upper limb is at +y
var pull := Transform3D.IDENTITY # the fingers of the right hand: +y is on the side of the thumb, and the palm looks along +z
const LEFT := Vector3(.8, 0, -.6) # where the palm of the left hand looks, seen from the bow

func _arm(i: int, blade: Transform3D) -> void:
    if not shooting:
        super(i, blade)
        return
    var inside := skeleton.global_transform.affine_inverse()
    var held: Dictionary = hands["l" if i == 0 else "r"]
    var there := inside * (bow if i == 0 else pull)
    var hold := there.basis.orthonormalized()
    if i == 0:
        hold = hold * _round(LEFT)
    var turned: Basis = hold * (held.hold as Basis)
    var centre: Vector3 = held.centre
    if i == 1:
        centre *= 1.18
    _reach(i, turned, there.origin - turned * centre)

static func _round(palm: Vector3) -> Basis:
    return Basis(Vector3.UP.cross(palm), Vector3.UP, palm)

## How the bow lies in the left hand, seen from the bone of that hand. So it goes along with it whatever the arm does.
func in_hand() -> Transform3D:
    var held: Dictionary = hands["l"]
    var inside := rest[&"hand_l"].basis.orthonormalized().inverse()
    return Transform3D(inside * (held.hold as Basis).transposed() * _round(LEFT).transposed(), inside * (held.centre as Vector3))
