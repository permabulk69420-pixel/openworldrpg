extends CharacterBody3D
## Feet at the origin, forward along -Z. Only Model banks and pitches.
## Supply normalized forward demand and signed steering via drive().

const PACE := {&"walk": 1.52, &"trot": 3.16, &"canter": 5.1, &"gallop": 8.5}
const SADDLE := AABB(Vector3(-.415, 1.14, -.30), Vector3(.83, .59, .66))
const MAX_SPEED := 8.5
const TURN := 1.25
const GRAVITY := 16.

@onready var model: Node3D = $Model
@onready var clips: AnimationPlayer = $Model/AnimationPlayer
@onready var rig: Skeleton3D = $Model/Courser/Skeleton3D
@onready var grips := [rig.find_bone("GripL"), rig.find_bone("GripR")]
@onready var bights := [rig.find_bone("BightL"), rig.find_bone("BightR")]
@onready var barrel := rig.find_bone("Barrel")

var mounted := false
var speed := 0.
var turn_rate := 0.
var demand := Vector2.ZERO
var standing_time := 0.
var gait: StringName = &"idle"
var floor_height := 0.
var held := [false, false]
var targets: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
var rein_blend: Array[float] = [0., 0.]

func _ready() -> void:
    floor_height = global_position.y
    for name_ in clips.get_animation_list():
        if name_ != "rear":
            clips.get_animation(name_).loop_mode = Animation.LOOP_LINEAR
    # Set the reins after the clip, before the skeleton is sent to the renderer.
    clips.mixer_applied.connect(_fit_reins)
    clips.play(&"idle")

func saddle_reached(hand: Vector3) -> bool:
    return SADDLE.grow(.075).has_point(model.to_local(hand)) and gait != &"rear"

func drive(steer: float, forward: float) -> void:
    demand = Vector2(clampf(steer, -1., 1.), clampf(forward, 0., 1.))

func rear() -> void:
    if not mounted and speed < .05:
        _play(&"rear")

func _play(next: StringName) -> void:
    if gait == next:
        return
    gait = next
    clips.play(gait, .21)
    clips.speed_scale = 1.

func _animate(pace: float, delta: float) -> void:
    if gait == &"rear" and clips.is_playing():
        standing_time = 0.
        return
    if pace < .055:
        standing_time = 0. if mounted else fmod(standing_time + delta, 19.)
        _play(&"graze" if standing_time >= 12. else &"idle")
        return
    standing_time = 0.
    # Separate up/down thresholds keep small changes in tension from flipping gaits.
    if pace > (6. if gait == &"gallop" else 6.6):
        _play(&"gallop")
    elif pace > (3.8 if gait == &"canter" else 4.25):
        _play(&"canter")
    elif pace > (2. if gait == &"trot" else 2.32):
        _play(&"trot")
    else:
        _play(&"walk")
    clips.speed_scale = clampf(pace / PACE[gait], .22, 1.55)

func _physics_process(delta: float) -> void:
    var goal := demand.y * MAX_SPEED if mounted else 0.
    speed = move_toward(speed, goal, delta * (3.3 if speed < goal else 6.5))
    var turn := -demand.x * TURN / (1. + speed * .091) if mounted else 0.
    turn_rate = lerpf(turn_rate, turn, 1. - exp(-delta * 6.8))
    rotate_y(turn_rate * delta)
    var fall := minf(velocity.y, 0.) - GRAVITY * delta
    velocity = -global_basis.z * speed
    velocity.y = fall
    move_and_slide()
    # Measure actual ground travel so the horse stops walking at a fence.
    var pace := get_real_velocity().slide(Vector3.UP).length()
    if is_on_wall():
        speed = minf(speed, pace)
    _terrain(delta)
    _animate(pace, delta)
    for i in 2:
        rein_blend[i] = move_toward(rein_blend[i], 1. if held[i] else 0., delta * 7.)

# Sample the ground at the fore and hind feet. A missed sample at a ledge
# must not swing the horse into the void.
func _ground(offset: Vector3) -> float:
    var p := to_global(offset)
    var ray := PhysicsRayQueryParameters3D.create(p + Vector3.UP * 1.2, p - Vector3.UP * 1.4, collision_mask, [get_rid()])
    var hit := get_world_3d().direct_space_state.intersect_ray(ray)
    if hit.is_empty() or hit.normal.y < .7:
        return NAN
    return hit.position.y

func _terrain(delta: float) -> void:
    var front := _ground(Vector3.FORWARD * .54)
    var back := _ground(Vector3.BACK * .72)
    var left := _ground(Vector3.LEFT * .24)
    var right := _ground(Vector3.RIGHT * .24)
    var angle := 0.
    var bank := 0.
    var y := global_position.y
    if not is_nan(front) and not is_nan(back):
        y = lerpf(front, back, .54 / 1.26)
        angle = clampf(atan2(front - back, 1.26), -.6, .6)
    if not is_nan(left) and not is_nan(right):
        bank = clampf(atan2(right - left, .48), -.36, .36)
    var ease := 1. - exp(-delta * 11.)
    model.rotation.x = lerpf(model.rotation.x, angle, ease)
    model.rotation.z = lerpf(model.rotation.z, bank - .013 * turn_rate * speed, ease)
    model.position.y = lerpf(model.position.y, clampf(y - global_position.y, -.48, .16), ease)
    floor_height = lerpf(floor_height, y, 1. - exp(-delta * 13.))

func _fit_reins() -> void:
    # Grip and bight controls are both children of the animated barrel.
    var basis_from_world := (rig.global_transform * rig.get_bone_global_pose(barrel)).affine_inverse()
    for i in 2:
        var grip: int = grips[i]
        var rest := rig.get_bone_rest(grip).origin
        var to_hand := (basis_from_world * targets[i] - rest) * rein_blend[i]
        rig.set_bone_pose_position(grip, rest + to_hand)
        # The bight also has a baked animation for grazing.
        var mid: int = bights[i]
        var bend := rig.get_bone_pose_position(mid)
        if rein_blend[i] > 0.:
            bend = rig.get_bone_rest(mid).origin + to_hand * .5
            bend.x += (-.08 if i == 0 else .08) * rein_blend[i]
        rig.set_bone_pose_position(mid, bend)
