extends Node3D
## Sitting down. Hold a hand over a bench and close it, and you sit there with your back to where the bench has its back.
## After a moment the day goes by faster: the light wanders, and a small dial shows the hour. Push the stick to get up. When
## something is afoot nearby the time goes no faster than it always does.

const Dial := preload("res://book/dial.gd")
const DOWN := .43 # how much lower the eyes are
const HIGH := .46 # the seat, above the ground
const REACH := Vector3(.30, -.22, .42) # how far a hand may be beside a seat, below it and above it
const FRONT := .42 # from the middle of the bench to where the feet are
const WAITS := 1.5 # seconds until the time begins to run
const FAST := 24. # an hour in two and a half seconds
const WIDE := .19

@export var world: Node3D
@export var player: CharacterBody3D
@export var head: Node3D
@export var carry: Node3D
@export var combat: Node3D
@export var doors: Node3D
@export var day: Node3D
@export var life: Node3D

# Where the middle of each is, which way it is long, half of how long, and which way one looks from it, where that is given.
var seats: Array = (load("res://player/seats.json") as JSON).data
var seated := false
var since := 0.
var let_go := false # the stick has been in the middle since
var near: Array[bool] = [false, false]
var page := SubViewport.new()
var ink := Control.new()
var plate := MeshInstance3D.new()
var paint := ShaderMaterial.new()
var shown := 0.
var drawn := -1.

func _ready() -> void:
    process_priority = 15 # after all that can be in a hand
    page.size = Vector2i(384, 384)
    page.disable_3d = true
    page.transparent_bg = true
    page.render_target_update_mode = SubViewport.UPDATE_DISABLED
    add_child(page)
    ink.size = page.size
    ink.draw.connect(func() -> void: Dial.paint(ink, Vector2(192., 192.), 376., day.hour))
    page.add_child(ink)
    var quad := QuadMesh.new()
    quad.size = Vector2.ONE * WIDE
    plate.mesh = quad
    paint.shader = preload("dial.gdshader")
    paint.set_shader_parameter("page", page.get_texture())
    paint.render_priority = 19
    plate.material_override = paint
    plate.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    plate.visible = false
    add_child(plate)
    life.fell.connect(_end)

func _process(delta: float) -> void:
    if seated:
        _sits(delta)
    elif not doors.busy and not doors.room and player.is_physics_processing():
        _look()
    shown = move_toward(shown, 1. if seated and day.pace > 1.2 else 0., delta / .5)
    plate.visible = shown > 0.
    if plate.visible:
        paint.set_shader_parameter("much", smoothstep(0., 1., shown))
        if absf(angle_difference(drawn / 24. * TAU, day.hour / 24. * TAU)) > .006:
            drawn = day.hour
            ink.queue_redraw()
            page.render_target_update_mode = SubViewport.UPDATE_ONCE

func _look() -> void:
    var here := head.global_position
    var best: Array = []
    for s: Array in seats:
        if absf(s[0] - here.x) < 2. and absf(s[1] - here.z) < 2.:
            best = s
    for i in 2:
        var can: bool = not best.is_empty() and carry.seen[i] and carry.holds[i] == &"" and _over(best, carry.at(i))
        if can and not near[i]:
            carry.buzz(i, .12, .02)
        near[i] = can
        if can and carry.just[i]:
            carry.buzz(i, .4, .05)
            _sit(best, carry.at(i))
            return

## Is a hand over it, and does he look that way?
func _over(s: Array, hand: Vector3) -> bool:
    var long := Vector2(cos(s[2]), -sin(s[2]))
    var from := Vector2(hand.x - s[0], hand.z - s[1])
    var beside := (from - long * clampf(from.dot(long), -s[3], s[3])).length()
    var y: float = world.height_at(s[0], s[1])
    if is_nan(y) or beside > REACH.x or hand.y - y - HIGH < REACH.y or hand.y - y - HIGH > REACH.z:
        return false
    return (-head.global_basis.z).dot((Vector3(hand.x, y + HIGH, hand.z) - head.global_position).normalized()) > .60

func _sit(s: Array, hand: Vector3) -> void:
    var long := Vector2(cos(s[2]), -sin(s[2]))
    var out := Vector2(-long.y, long.x)
    var here := Vector2(head.global_position.x - s[0], head.global_position.z - s[1])
    if s.size() > 4:
        out = Vector2(sin(s[4]), cos(s[4]))
    elif here.dot(out) < 0.:
        out = -out
    var at: Vector2 = Vector2(s[0], s[1]) + long * clampf(Vector2(hand.x - s[0], hand.z - s[1]).dot(long), .3 - s[3], s[3] - .3) + out * FRONT
    doors.busy = true
    combat.noise.play("grab", hand, .5)
    await doors.fade(1.)
    player.set_physics_process(false)
    player.velocity = Vector3.ZERO
    player.sits = DOWN
    player.stand_up()
    doors._stand(Vector3(at.x, world.height_at(at.x, at.y), at.y), Vector3(out.x, 0, out.y))
    await get_tree().process_frame
    # A little below the eyes, to one side of straight ahead.
    var eye := head.global_position
    var way := Vector3(out.x, 0, out.y)
    plate.global_position = eye + way * .56 + way.cross(Vector3.UP) * .17 + Vector3.DOWN * .27
    plate.look_at(plate.global_position * 2. - eye, Vector3.UP)
    seated = true
    since = 0.
    let_go = false
    drawn = -1.
    await doors.fade(0.)
    doors.busy = false

func _sits(delta: float) -> void:
    since += delta
    var push: Vector2 = player.stick(player.left.get_vector2("primary"))
    var turn: float = player.stick(player.right.get_vector2("primary")).x
    let_go = let_go or push.length() < .1
    if let_go and push.length() > .5 and not doors.busy:
        _rise()
        return
    if turn:
        # Round his own head.
        var was := head.global_position
        player.rotate_y(-turn * player.TURN * delta)
        var off := head.global_position - was
        player.global_position -= Vector3(off.x, 0, off.z)
    var runs: bool = since > WAITS and not doors.busy and calm()
    var want: float = FAST if runs else 1.
    day.pace = lerpf(day.pace, want, 1. - exp(-delta * (1.6 if runs else 9.)))
    # What time mends, it mends now too.
    life.mend((day.pace - 1.) * delta * life.MENDS)

## Is nobody about who means him harm?
func calm() -> bool:
    for foe in get_tree().get_nodes_in_group(&"foes"):
        if foe.has_method(&"astir") and foe.astir():
            return false
    return life.spared < -3.

func _rise() -> void:
    _end()
    player.sits = DOWN
    player.set_physics_process(true)
    var up := create_tween()
    up.tween_property(player, "sits", 0., .38).set_trans(Tween.TRANS_SINE)

## However it ends.
func _end() -> void:
    seated = false
    day.pace = 1.
    player.sits = 0.
