extends CharacterBody3D

const SPEED := 1.94
# Click the left stick to run. It lasts until the stick is let go. A click
# just before pushing the stick still counts.
const SPRINT := 3.
const SPRINT_GRACE := .4
const TURN := 1.76
const RATES := [90., 72.] # of the screen, the best first. With SpaceWarp the game draws every other picture
const DEADZONE := .16

@onready var origin: XROrigin3D = $Origin
@onready var head: XRCamera3D = $Origin/Head
@onready var left: XRController3D = $Origin/Left
@onready var right: XRController3D = $Origin/Right
var immersive := false
var travel := Vector3.ZERO
var sprinting := false
var sprint_grace := 0.

func _ready() -> void:
    var xr := XRServer.find_interface("OpenXR") as OpenXRInterface
    immersive = xr != null and xr.is_initialized()
    if immersive:
        get_viewport().use_xr = true
        DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
        xr.session_focussed.connect(_focussed.bind(xr))
        xr.refresh_rate_changed.connect(_beat)
        left.button_pressed.connect(_left_pressed)
    else:
        head.position.y = 1.64
        if DisplayServer.get_name() != "headless":
            Input.mouse_mode = Input.MOUSE_MODE_CAPTURED

func _focussed(xr: OpenXRInterface) -> void:
    xr.set_cpu_level(OpenXRInterface.PERF_SETTINGS_LEVEL_SUSTAINED_HIGH)
    xr.set_gpu_level(OpenXRInterface.PERF_SETTINGS_LEVEL_SUSTAINED_HIGH)
    var has := xr.get_available_display_refresh_rates()
    for want: float in RATES:
        for hz: float in has:
            if is_equal_approx(hz, want):
                xr.display_refresh_rate = hz
                _beat(hz)
                return

## As many steps in every picture as in the last, or walking is uneven. The headset goes slower by itself when it is hot.
func _beat(hz: float) -> void:
    if hz > 1.:
        Engine.physics_ticks_per_second = roundi(hz)

func _left_pressed(button: StringName) -> void:
    if button == &"primary_click":
        sprinting = true
        sprint_grace = SPRINT_GRACE

func _unhandled_input(event: InputEvent) -> void:
    if immersive:
        return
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
    sprint_grace -= delta
    if move.length() < .1 and sprint_grace <= 0.:
        sprinting = false
    walk(move * (SPRINT if sprinting else 1.), turn, delta)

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
    velocity = travel + offset / delta
    velocity.y = minf(0., fall) - 12. * delta
    move_and_slide()
