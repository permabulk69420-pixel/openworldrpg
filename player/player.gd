extends CharacterBody3D

const SPEED := 1.94
# Click the left stick to run. It lasts until the stick is let go. A click
# just before pushing the stick still counts.
const SPRINT := 3.
const SPRINT_GRACE := .4
const TURN := 1.76
const RATES := [90., 72.] # of the screen, the best first. With SpaceWarp the game draws every other picture
const DEADZONE := .16
const KEPT := "user://settings.cfg"
# A jumps. With the stick back or to a side it is a quick hop that way, low and out of reach.
const JUMP := 3.35 # metres a second, upwards
const HOP := 5.6
const HOP_UP := 1.75
const HOP_LONG := .30 # seconds of it
const LEGS := .45 # and until the legs are ready for another
# A click of the right stick crouches, and another stands up again, as running and jumping do.
const CROUCHED := 1.02 # metres from the ground to the eyes
const CREEP := .5 # of the usual pace
const LOW := 1.25 # with the eyes under this one is harder to see and to hear
# Played from a chair, the eyes are lifted to where they would be standing.
const STANDING := 1.64
const SITTING := 1.2 # when it is not known: seated play was turned on by somebody standing

@onready var origin: XROrigin3D = $Origin
@onready var head: XRCamera3D = $Origin/Head
@onready var left: XRController3D = $Origin/Left
@onready var right: XRController3D = $Origin/Right
var immersive := false
var travel := Vector3.ZERO
var sprinting := false
var sprint_grace := 0.
var leaping := false # off the ground by his own will
var since_leap := 9.
var hop := Vector3.ZERO
var shoved := Vector3.ZERO # what a heavy blow does to him
var pushed := Vector2.ZERO # where the stick is
var warp := true # SpaceWarp, as the page of settings in the book has it
var seated := false # and so is this
var lift := 0. # how much a chair takes away
var raised := 0. # and how much of it has been given back so far
var crouched := false
var low := 0. # how far down that is from where he stood
var dip := 0. # and how far he has got
var sits := 0. # on the edge of a bed, not on a chair at home
signal leapt
signal landed

func _ready() -> void:
    var kept := ConfigFile.new()
    if kept.load(KEPT) == OK:
        warp = kept.get_value("headset", "spacewarp", true)
        seated = kept.get_value("player", "seated", false)
        lift = kept.get_value("player", "lift", STANDING - SITTING) if seated else 0.
        raised = lift
    var xr := XRServer.find_interface("OpenXR") as OpenXRInterface
    immersive = xr != null and xr.is_initialized()
    if immersive:
        get_viewport().use_xr = true
        DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
        xr.session_focussed.connect(_focussed.bind(xr))
        xr.refresh_rate_changed.connect(_beat)
        left.button_pressed.connect(_left_pressed)
        right.button_pressed.connect(_right_pressed)
    else:
        head.position.y = 1.64
        if DisplayServer.get_name() != "headless":
            Input.mouse_mode = Input.MOUSE_MODE_CAPTURED

func _focussed(xr: OpenXRInterface) -> void:
    xr.set_cpu_level(OpenXRInterface.PERF_SETTINGS_LEVEL_SUSTAINED_HIGH)
    xr.set_gpu_level(OpenXRInterface.PERF_SETTINGS_LEVEL_SUSTAINED_HIGH)
    _pace(xr)

## Without SpaceWarp every picture has to be drawn, so the screen goes slower.
func _pace(xr: OpenXRInterface) -> void:
    if Engine.has_singleton(&"OpenXRFbSpaceWarpExtension"):
        Engine.get_singleton(&"OpenXRFbSpaceWarpExtension").set_space_warp_enabled(warp)
    var has := xr.get_available_display_refresh_rates()
    for want: float in RATES if warp else RATES.slice(1):
        for hz: float in has:
            if is_equal_approx(hz, want):
                xr.display_refresh_rate = hz
                _beat(hz)
                return

## As many steps in every picture as in the last, or walking is uneven. The headset goes slower by itself when it is hot.
func _beat(hz: float) -> void:
    if hz > 1.:
        Engine.physics_ticks_per_second = roundi(hz)

func set_warp(on: bool) -> void:
    warp = on
    _keep()
    if immersive:
        _pace(XRServer.find_interface("OpenXR") as OpenXRInterface)

## How high the eyes are on this chair is measured now, so he should be sitting on it.
func set_seated(on: bool) -> void:
    seated = on
    var eyes := head.position.y
    lift = STANDING - (eyes if eyes > .6 and eyes < 1.45 else SITTING) if on and immersive else 0.
    _keep()

func _keep() -> void:
    var kept := ConfigFile.new()
    kept.set_value("headset", "spacewarp", warp)
    kept.set_value("player", "seated", seated)
    kept.set_value("player", "lift", lift)
    kept.save(KEPT)

func _left_pressed(button: StringName) -> void:
    if button == &"primary_click":
        sprinting = true
        sprint_grace = SPRINT_GRACE
        crouched = false

func _right_pressed(button: StringName) -> void:
    if button == &"ax_button":
        jump()
    elif button == &"primary_click":
        crouch()

func crouch() -> void:
    if get_tree().paused or not is_physics_processing() or leaping:
        return
    crouched = not crouched
    sprinting = false
    if crouched:
        low = clampf(head.position.y + lift - CROUCHED, .25, .8)

## Down low, whether by the stick or on his own knees.
func is_low() -> bool:
    return head.global_position.y - global_position.y < LOW

## At once, while nobody is looking.
func stand_up() -> void:
    crouched = false
    dip = 0.
    origin.position.y = raised - sits

func jump() -> void:
    if get_tree().paused or not is_physics_processing() or leaping or since_leap < LEGS or not is_on_floor():
        return
    leaping = true
    crouched = false
    since_leap = 0.
    hop = Vector3.ZERO
    velocity.y = JUMP
    if pushed.length() > .45 and pushed.y < .45:
        var forward := -head.global_basis.z
        forward.y = 0.
        forward = forward.normalized()
        hop = (forward * pushed.y + forward.cross(Vector3.UP) * pushed.x).normalized() * HOP
        velocity.y = HOP_UP
    leapt.emit()

## Driven back, by so many metres a second at first.
func shove(way: Vector3) -> void:
    shoved = way

func _unhandled_input(event: InputEvent) -> void:
    if immersive:
        return
    if event is InputEventKey and event.pressed and not event.echo and event.physical_keycode == KEY_SPACE:
        jump()
    if event.is_action_pressed("ui_cancel"):
        Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    elif event is InputEventMouseButton and event.pressed:
        Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
    elif event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
        rotate_y(-event.relative.x * .002)
        head.rotation.x = clampf(head.rotation.x - event.relative.y * .002, -1.49, 1.49)

func stick(v: Vector2) -> Vector2:
    return v.normalized() * clampf((v.length() - DEADZONE) / (1. - DEADZONE), 0., 1.)

func _physics_process(delta: float) -> void:
    var move := Vector2.ZERO
    var turn := 0.
    if immersive:
        move = stick(left.get_vector2("primary"))
        turn = stick(right.get_vector2("primary")).x
    else:
        move.x = float(Input.is_physical_key_pressed(KEY_D)) - float(Input.is_physical_key_pressed(KEY_A))
        move.y = float(Input.is_physical_key_pressed(KEY_W)) - float(Input.is_physical_key_pressed(KEY_S))
        move = move.limit_length()
        turn = Input.get_axis("ui_left", "ui_right")
        sprinting = Input.is_physical_key_pressed(KEY_SHIFT)
    pushed = move
    sprint_grace -= delta
    if move.length() < .1 and sprint_grace <= 0.:
        sprinting = false
    raised = lerpf(raised, lift, 1. - exp(-delta * 8.))
    dip = lerpf(dip, low if crouched else 0., 1. - exp(-delta * 11.))
    # Never with the eyes in the ground, for somebody who gets down on his own knees as well.
    origin.position.y = raised - minf(dip, maxf(0., head.position.y + raised - .35)) - sits
    walk(move * (SPRINT if sprinting else (CREEP if crouched else 1.)), turn, delta)

func walk(move: Vector2, turn: float, delta: float) -> void:
    # Follow room-scale steps with the capsule. Counter-translate the tracking
    # origin so a real step is included only once, and turn around the head.
    var offset := head.global_position - global_position
    offset.y = 0.
    origin.global_position -= offset
    rotate_y(-turn * TURN * delta)
    var forward := -head.global_basis.z
    forward.y = 0.
    forward = forward.normalized()
    var target := (forward * move.y + forward.cross(Vector3.UP) * move.x) * SPEED
    travel = travel.move_toward(target, 10.5 * delta)
    var fall := velocity.y
    since_leap += delta
    shoved *= exp(-delta * 5.)
    if not leaping or since_leap > HOP_LONG:
        hop *= exp(-delta * 14.)
    velocity = (hop if hop.length() > travel.length() else travel) + shoved + offset / delta
    velocity.y = (fall if leaping else minf(0., fall)) - 12. * delta
    move_and_slide()
    if leaping and since_leap > .08 and is_on_floor():
        leaping = false
        since_leap = 0.
        landed.emit()
