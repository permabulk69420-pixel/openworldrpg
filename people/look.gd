extends SkeletonModifier3D
## Turns the head towards somebody who comes close, as far as a neck goes, and lets it go again.

const NECK := .35 # how much of the turn the neck takes
var target: Node3D
var near := 0. # 0 not looking, 1 looking
var aim := Vector2.ZERO # yaw and pitch that the head has now
var head := -1
var neck := -1

func _ready() -> void:
    head = get_skeleton().find_bone("head")
    neck = get_skeleton().find_bone("neck_01")

func _process_modification_with_delta(delta: float) -> void:
    var s := get_skeleton()
    var want := Vector2.ZERO
    if target:
        var at := s.get_bone_global_pose(head).origin
        var to := s.global_transform.affine_inverse() * target.global_position - at
        var yaw := atan2(to.x, to.z)
        var pitch := atan2(to.y - .06, Vector2(to.x, to.z).length())
        if absf(yaw) < 1.45:
            want = Vector2(clampf(yaw, -.95, .95), clampf(pitch, -.5, .4)) * near
    aim = aim.lerp(want, 1. - exp(-delta * 4.5))
    if aim.length() < .002:
        return
    _turn(s, neck, aim * NECK)
    _turn(s, head, aim * (1. - NECK))

func _turn(s: Skeleton3D, bone: int, by: Vector2) -> void:
    var pose := s.get_bone_global_pose(bone)
    pose.basis = Basis(Vector3.UP, by.x) * Basis(Vector3.RIGHT, -by.y) * pose.basis
    s.set_bone_global_pose(bone, pose)
