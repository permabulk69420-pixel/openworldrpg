extends SkeletonModifier3D
## Turns the head towards somebody who comes close, as far as a neck goes, and lets it go again.

const NECK := .35 # how much of the turn the neck takes
var target: Node3D
var near := 0. # 0 not looking, 1 looking
var aim := Vector2.ZERO # yaw and pitch that the head has now
var head := -1
var chest := -1
var bent := Vector3.ZERO # how far a blow has bent him: pitch, yaw and roll in degrees, and
var bends := Vector3.ZERO # how fast that changes
var neck := -1
var nod := 0. # how far his head has sunk, asleep
var drops := 0.
var breath := 0.

func _ready() -> void:
    head = get_skeleton().find_bone("head")
    neck = get_skeleton().find_bone("neck_01")
    chest = get_skeleton().find_bone("spine_02")

func _process_modification_with_delta(delta: float) -> void:
    var s := get_skeleton()
    if bent != Vector3.ZERO:
        _shake(s, minf(delta, .05))
    var want := Vector2.ZERO
    if target:
        var at := s.get_bone_global_pose(head).origin
        var to := s.global_transform.affine_inverse() * target.global_position - at
        var yaw := atan2(to.x, to.z)
        var pitch := atan2(to.y - .06, Vector2(to.x, to.z).length())
        if absf(yaw) < 1.45:
            want = Vector2(clampf(yaw, -.95, .95), clampf(pitch, -.5, .4)) * near
    # It goes down slowly, comes up again a little, and moves with his breath.
    drops = lerpf(drops, nod, 1. - exp(-delta * (1.1 if nod > drops else 7.)))
    if drops > .01:
        breath = fmod(breath + delta, 23.)
        want = Vector2(.16 * drops, -drops * (1. + .055 * sin(breath * TAU / 4.6) - .30 * exp(-pow((breath - 20.) / .5, 2.))))
    aim = aim.lerp(want, 1. - exp(-delta * 4.5))
    if aim.length() < .002:
        return
    _turn(s, neck, aim * NECK)
    _turn(s, head, aim * (1. - NECK))

## A blow, as a push on his back and his head. It swings back by itself.
func jolt(by: Vector3) -> void:
    bends += by
    bent += Vector3(.01, 0, 0)

func _shake(s: Skeleton3D, delta: float) -> void:
    bends += (-bent * 88. - bends * 10.) * delta
    bent += bends * delta
    if bent.length() < .2 and bends.length() < 2.:
        bent = Vector3.ZERO
        bends = Vector3.ZERO
        return
    for part: Array in [[chest, 1.], [head, .5]]:
        var pose := s.get_bone_global_pose(part[0])
        pose.basis = Basis.from_euler(bent * float(part[1]) * PI / 180.) * pose.basis
        s.set_bone_global_pose(part[0], pose)

func _turn(s: Skeleton3D, bone: int, by: Vector2) -> void:
    var pose := s.get_bone_global_pose(bone)
    pose.basis = Basis(Vector3.UP, by.x) * Basis(Vector3.RIGHT, -by.y) * pose.basis
    s.set_bone_global_pose(bone, pose)
