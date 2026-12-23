extends Node3D
## One copy of the Skatepark hand. Read the authored rotations once so a
## change of pose never starts an animation that fights controller tracking.

const SIDE := ["left", "right"]
const HANDS := [preload("hands/LeftHand.glb"), preload("hands/RightHand.glb")]
const SHADER := preload("hand.gdshader")

class Joint:
    var bone: int
    var finger: int
    var key: String
    var bend := -1.0
    var relaxed: Quaternion
    var curled: Quaternion
    var closed: Quaternion

var skeleton: Skeleton3D
var joints: Array[Joint] = []
var socket: Vector3
var model: Node3D
var rest_model: Transform3D
var correction := Transform3D.IDENTITY
var index_bones: Array[int] = []

func setup(side: int) -> void:
    name = SIDE[side].capitalize() + "Hand"
    model = HANDS[side].instantiate()
    add_child(model)
    skeleton = model.find_child("Skeleton3D", true, false)
    var mesh: MeshInstance3D = skeleton.find_children("*", "MeshInstance3D", false)[0]
    var path: String = "res://player/hands/skin/" + SIDE[side]
    var paint := ShaderMaterial.new()
    paint.shader = SHADER
    for map in ["albedo", "normal", "roughness"]:
        paint.set_shader_parameter(map, load("%s_%s.png" % [path, map]))
    mesh.material_override = paint
    mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    mesh.extra_cull_margin = .22
    for n in [1, 2, 3]:
        index_bones.append(skeleton.find_bone("b_%s_index%d" % ["l" if side == 0 else "r", n]))
    var player: AnimationPlayer = model.find_child("AnimationPlayer", true, false)
    var rest := _sample(player.get_animation("Open"))
    var curled := _sample(player.get_animation("Grip"))
    var closed := _sample(player.get_animation("Fist"))
    player.free()
    for bone in rest:
        var j := Joint.new()
        j.bone = bone
        var label := String(skeleton.get_bone_name(bone))
        j.key = label.substr(4)
        j.finger = 0 if "_index" in label else (1 if "_thumb" in label else 2)
        j.relaxed = rest[bone]
        j.curled = curled[bone]
        j.closed = closed[bone]
        joints.append(j)

    # Skatepark authored the wrist at the origin. Centre its socket on the controller.
    model.rotation.z = PI * (.5 if side == 0 else -.5)
    var bone := skeleton.find_bone("b_l_grip" if side == 0 else "b_r_grip")
    var bind: Transform3D = model.transform * skeleton.get_parent().transform * skeleton.transform
    socket = bind * skeleton.get_bone_global_rest(bone).origin
    model.position = -socket
    rest_model = model.transform
    pose(Vector3.ZERO, 1.0)

## The tip of the index finger in the world: a little past the last joint, along the last bone.
func index_tip() -> Vector3:
    var last := (skeleton.global_transform * skeleton.get_bone_global_pose(index_bones[2])).origin
    var before := (skeleton.global_transform * skeleton.get_bone_global_pose(index_bones[1])).origin
    return last + (last - before) * .9

func _sample(clip: Animation) -> Dictionary:
    var result := {}
    for track in clip.get_track_count():
        if clip.track_get_type(track) == Animation.TYPE_ROTATION_3D:
            var bone := skeleton.find_bone(clip.track_get_path(track).get_concatenated_subnames())
            if bone >= 0:
                result[bone] = clip.rotation_track_interpolate(track,clip.length).normalized()
    return result

# The controller transform stays live. Only the local pose change is eased.
func pose(free: Vector3, ease: float, target := Transform3D.IDENTITY, fit: Dictionary = {}, amount := 0.0) -> void:
    var desired := Transform3D.IDENTITY.interpolate_with(target, amount)
    correction = correction.interpolate_with(desired, ease)
    model.transform = correction * rest_model
    for j in joints:
        var bend := free[j.finger]
        if amount > 0.0:
            bend = lerpf(bend, fit[j.key], amount)
        if is_equal_approx(j.bend, bend):
            continue
        j.bend = lerpf(j.bend,bend,ease)
        var rotation := j.relaxed.slerp(j.curled, minf(1.,j.bend/.65))
        if j.bend > .65:
            rotation = j.curled.slerp(j.closed, (j.bend-.65)/.35)
        skeleton.set_bone_pose_rotation(j.bone, rotation)
