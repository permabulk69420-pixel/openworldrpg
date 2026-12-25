extends Node
## The rider stays upright in world space. Head tracking is never overridden.
## Uses the same Origin, controllers and hands as the walking player.

const Horse := preload("horse.gd")
const Player := preload("res://player/player.gd")
const EYE := 2.34
const CLIMB_TIME := .72
const OFF_TIME := .55
const LOST_TIME := .4
const PRESS := .63
const RELEASE := .32
enum State { WALKING, MOUNTING, RIDING, STOPPING, DISMOUNTING }

@export var horse: Horse
@export var player: Player
@onready var controllers := [player.left, player.right]
var state := State.WALKING
var side := -1.
var ready_to_move := false
var elapsed := 0.
var start: Transform3D
var arrival: Transform3D
var yaw_offset := 0.
var eye_offset := Vector3.ZERO
var squeezed: Array[bool] = [false, false]
var missing: Array[float] = [0., 0.]
var tracked: Array[bool] = [false, false]
var mouse_held := false
var mouse_reins := Vector2.ZERO

func _ready() -> void:
    process_physics_priority = 5 # first move the horse, then place the rider

func _input(event: InputEvent) -> void:
    if player.immersive:
        return
    if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
        mouse_held = event.pressed
        mouse_reins = Vector2.ZERO
    if event is InputEventMouseMotion and state == State.RIDING:
        mouse_reins += Vector2(event.relative.x, -event.relative.y) * .004
        mouse_reins = mouse_reins.clamp(Vector2(-1., 0.), Vector2.ONE)

func _physics_process(delta: float) -> void:
    for i in 2:
        var controller: XRController3D = controllers[i]
        if player.immersive:
            _sample(i, controller.global_position, controller.get_float(&"grip"), controller.get_has_tracking_data(), delta)
        else:
            # Use the same saddle and rein logic without a headset.
            var hand := player.head.global_position - player.head.global_basis.z * .53
            if state != State.WALKING:
                var s := -1. if i == 0 else 1.
                hand = horse.to_global(Vector3(s * .18, 1.81, -.18 - mouse_reins.y * .40 + s * mouse_reins.x * .115))
            _sample(i, hand, 1. if mouse_held else 0., true, delta)
    _advance(delta)

func _sample(i: int, hand: Vector3, grip: float, valid: bool, delta: float) -> void:
    tracked[i] = valid
    missing[i] = 0. if valid else missing[i] + delta
    if not valid and missing[i] < LOST_TIME:
        return
    var was := squeezed[i]
    squeezed[i] = valid and grip >= (RELEASE if was else PRESS)
    if not squeezed[i]:
        horse.held[i] = false
        return
    if not was and state == State.WALKING and horse.saddle_reached(hand):
        _mount()
    if state == State.STOPPING and not was and horse.speed <= .05:
        # Both landing spots may be blocked. Let the rider guide the horse clear.
        state = State.RIDING
        ready_to_move = false
    if state == State.MOUNTING or state == State.RIDING:
        # The saddle grip hands over to the near rein. Either hand can rejoin.
        horse.held[i] = true
        horse.targets[i] = hand

func _mount() -> void:
    state = State.MOUNTING
    horse.mounted = true
    ready_to_move = false
    if not player.immersive:
        player.head.rotation.x = 0.
    side = -1. if horse.to_local(player.global_position).x < 0. else 1.
    player.set_physics_process(false)
    player.set_process_unhandled_input(false)
    player.velocity = Vector3.ZERO
    player.travel = Vector3.ZERO
    player.add_collision_exception_with(horse)
    start = player.global_transform
    # Centre once, preserving all subsequent room-scale head movement.
    var look := player.global_basis.inverse() * -player.head.global_basis.z
    yaw_offset = -atan2(-look.x, -look.z)
    eye_offset = player.to_local(player.head.global_position)
    elapsed = 0.

func _seat() -> Transform3D:
    var level := horse.global_basis * Basis(Vector3.UP, yaw_offset)
    var target := horse.to_global(Vector3.BACK * .06)
    target.y = horse.floor_height + EYE
    return Transform3D(level, target - level * eye_offset)

func _advance(delta: float) -> void:
    if state == State.WALKING:
        return
    elapsed += delta
    if state in [State.MOUNTING, State.RIDING] and not horse.held.has(true):
        state = State.STOPPING
        horse.drive(0., 0.)
    match state:
        State.MOUNTING:
            player.global_transform = start.interpolate_with(_seat(), smoothstep(0., CLIMB_TIME, elapsed))
            if elapsed >= CLIMB_TIME:
                state = State.RIDING
        State.RIDING:
            player.global_transform = _seat()
            _steer()
        State.STOPPING:
            if horse.speed > .05:
                player.global_transform = _seat()
            else:
                _step_down()
        State.DISMOUNTING:
            player.global_transform = start.interpolate_with(arrival, smoothstep(0., OFF_TIME, elapsed))
            if elapsed >= OFF_TIME:
                player.remove_collision_exception_with(horse)
                player.set_physics_process(true)
                player.set_process_unhandled_input(true)
                horse.mounted = false
                state = State.WALKING

func _steer() -> void:
    var active := 0
    var extension := 0.
    var turn := 0.
    var offset := 0.
    for i in 2:
        if not horse.held[i]:
            continue
        if not tracked[i]:
            horse.drive(0., 0.)
            return
        active += 1
        var p := horse.to_local(horse.targets[i])
        extension -= p.z
        # Pull the left hand toward the hip to turn left, or the right to turn right.
        turn += p.z * (-1. if i == 0 else 1.)
        offset += p.x - (-.18 if i == 0 else .18)
    # Do not accelerate with an arm still extended from grabbing the saddle.
    if not ready_to_move:
        ready_to_move = extension / active < .29
        horse.drive(0., 0.)
        return
    if active == 1:
        turn = offset
    var steer := signf(turn) * smoothstep(.035, .23, absf(turn))
    var forward := smoothstep(.22, .58, extension / active)
    horse.drive(steer, forward)

func _step_down() -> void:
    # Keep the player aboard if the ground is unsafe. Check the far side too.
    for s: float in [side, -side]:
        var offset := Vector3(s * .98, 0., .03)
        var height := horse._ground(offset)
        if is_nan(height) or absf(height - horse.floor_height) > .55:
            continue
        var p := horse.to_global(offset)
        p.y = height + .035
        var space := player.get_world_3d().direct_space_state
        var query := PhysicsShapeQueryParameters3D.new()
        var capsule: CollisionShape3D = player.get_node("Capsule")
        query.shape = capsule.shape
        query.transform = Transform3D(player.global_basis, p) * capsule.transform
        query.collision_mask = player.collision_mask
        query.exclude = [player.get_rid()]
        if not space.intersect_shape(query, 1).is_empty():
            continue
        start = player.global_transform
        arrival = Transform3D(start.basis, p)
        state = State.DISMOUNTING
        elapsed = 0.
        return
