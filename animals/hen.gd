extends Node3D
## A hen. She pecks about in front of her house, runs if somebody comes too near or something comes down beside her, and is
## indoors at night.

const CLUCKS := [preload("res://world/sound/hen_1.wav"), preload("res://world/sound/hen_3.wav"), preload("res://world/sound/hen_4.wav")]

enum {STAND, PECK, STROLL, RUN, HOME}
const NEAR := [2.6, 8.] # where each body hands over to a plainer one
const GONE := 45.
const WALKS := .32 # metres a second, as the clip was made
const PACES := {STROLL: .34, RUN: 1.75, HOME: .55}
const HIGH := .62 # metres that her shadow's picture is wide and high
const ROAMS := 5.5 # how far from her door she goes
const SHY := 1.35 # nearer than this and she runs
const UP := Vector2(6.3, 20.1) # from when till when she is out

var world: Node3D
var player: Node3D
var door := Vector2.ZERO
var yard := Vector2.ZERO # the middle of where she likes to be
var state := STAND
var left := 0. # seconds until she does something else
var goal := Vector2.ZERO
var speed := 0.
var away := INF
var settled := false
var placed := false
var late := randf() * .35 # hours after the first of them that she comes out
var clips: AnimationPlayer
var paint := ShaderMaterial.new()
var shadow := MeshInstance3D.new()
var next_light := 0.
var mouth := AudioStreamPlayer3D.new()

func setup(tint: Vector3, size: float) -> void:
    var body: Node3D = preload("hen.glb").instantiate()
    body.scale = Vector3.ONE * size
    add_child(body)
    clips = body.find_children("*", "AnimationPlayer", true, false)[0]
    for clip in clips.get_animation_list():
        clips.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
    paint.shader = preload("horse.gdshader")
    paint.set_shader_parameter("albedo", preload("hen_albedo.jpg"))
    paint.set_shader_parameter("tint", tint)
    paint.set_shader_parameter("shine", .3)
    for mesh: MeshInstance3D in body.find_children("*", "MeshInstance3D", true, false):
        var level := String(mesh.name).right(1).to_int()
        mesh.material_override = paint
        mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        mesh.visibility_range_begin = 0. if level == 0 else NEAR[level - 1]
        mesh.visibility_range_end = GONE if level == 2 else NEAR[level]
    var lie := PlaneMesh.new()
    lie.size = Vector2.ONE
    shadow.mesh = lie
    var dark := ShaderMaterial.new()
    dark.shader = preload("res://people/shadow.gdshader")
    dark.set_shader_parameter("shape", preload("hen_shadow.png"))
    shadow.material_override = dark
    shadow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    shadow.top_level = true
    shadow.visibility_range_end = 18.
    add_child(shadow)
    mouth.unit_size = 1.5
    mouth.max_distance = 25.
    mouth.position.y = .3
    add_child(mouth)
    _begin(PECK)

func _at() -> Vector2:
    return Vector2(global_position.x, global_position.z)

func _out() -> bool:
    return world.hour > UP.x + late and world.hour < UP.y

func _begin(what: int) -> void:
    state = what
    match what:
        STAND:
            left = randf_range(1.5, 5.)
        PECK:
            left = 1.5 * randi_range(2, 6)
        STROLL:
            left = 9.
            goal = _somewhere(yard + Vector2.from_angle(randf() * TAU) * ROAMS * sqrt(randf()))
        RUN:
            left = randf_range(1.2, 2.)
            var from := (_at() - Vector2(player.global_position.x, player.global_position.z)).normalized()
            # Away from him, but not so far that she never comes back.
            goal = _somewhere(_at() + (from + (yard - _at()) * .08).normalized().rotated(randf_range(-.5, .5)) * 4.)
        HOME:
            left = 60.
            goal = door

## As far that way as there is nothing in her way.
func _somewhere(to: Vector2) -> Vector2:
    var from := global_position + Vector3.UP * .16
    var y: float = world.height_at(to.x, to.y)
    if is_nan(y):
        return _at()
    var that := Vector3(to.x, y + .16, to.y)
    var got := get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(from, that, 1))
    if got.is_empty():
        return to
    var way := (that - from).normalized()
    var on: Vector3 = got.position - way * .15 - (got.normal as Vector3) * signf((got.normal as Vector3).dot(way)) * .3
    return Vector2(on.x, on.z) if on.distance_to(from) > .5 and (that - from).dot(on - from) > 0. else _at()

func startle() -> void:
    if visible and state != RUN:
        _begin(RUN)
        _cluck()

func _cluck() -> void:
    if away < 25. and not mouth.playing:
        mouth.stream = CLUCKS.pick_random()
        mouth.volume_db = randf_range(-8., -3.)
        mouth.pitch_scale = randf_range(1., 1.18)
        mouth.play()

func _process(delta: float) -> void:
    away = global_position.distance_to(player.global_position)
    var y: float = world.height_at(global_position.x, global_position.z) if away < GONE else NAN
    if is_nan(y):
        visible = false
        clips.active = false
        settled = false
        return
    if not settled:
        settled = true
        clips.active = true
        if not placed:
            # From her own door, so that no fence lies between them.
            placed = true
            global_position = Vector3(door.x, y, door.y)
            var at := _somewhere(yard + Vector2.from_angle(randf() * TAU) * randf_range(.6, 2.6))
            global_position = Vector3(at.x, world.height_at(at.x, at.y), at.y)
            return
        global_position.y = y
        visible = _out()
        if visible and state == HOME:
            _begin(PECK)
    if not visible:
        # In the morning she comes out of her door.
        if _out():
            visible = true
            global_position = Vector3(door.x, y, door.y)
            _begin(STROLL)
        return
    var near := Vector2(global_position.x - player.global_position.x, global_position.z - player.global_position.z).length()
    left -= delta
    var there := _at().distance_to(goal) < .15
    if near < SHY and state != RUN:
        startle()
    elif not _out() and state != HOME and state != RUN:
        _begin(HOME)
    elif state == HOME and (there or left < 0.):
        visible = false
        return
    elif left < 0. or state in [STROLL, RUN] and there:
        _begin(PECK if state != PECK and randf() < .7 else ([STAND, STROLL, STROLL] as Array).pick_random())
    _move(delta, y)
    preload("res://people/pace.gd").keep(clips, away, delta)
    next_light -= delta
    if next_light < 0.:
        next_light = .4
        var light: Vector3 = world.light_at(global_position + Vector3.UP * .3)
        paint.set_shader_parameter("shade", Vector3(light.x, maxf(light.y, .40), light.z))
        (shadow.material_override as ShaderMaterial).set_shader_parameter("sun", light.x * world.glare)

func _move(delta: float, y: float) -> void:
    var off := 0.
    if state >= STROLL:
        var to := goal - _at()
        off = angle_difference(rotation.y, atan2(to.x, to.y)) if to.length() > .05 else 0.
        var turn := (3. if state != RUN else 9.) * delta
        rotation.y += clampf(off, -turn, turn)
    var want: float = PACES.get(state, 0.) * clampf(1.2 - absf(off) * .7, .1, 1.)
    speed = move_toward(speed, want, delta * (1.5 if state != RUN and speed < want else 9.))
    var go := Vector3(sin(rotation.y), 0, cos(rotation.y))
    global_position += go * speed * delta
    # Two of them do not stand in the same place.
    if away < 18.:
        for o: Node3D in get_parent().get_children():
            var gap := _at() - Vector2(o.global_position.x, o.global_position.z)
            if o != self and o.visible and gap.length() < .34 and gap.length() > .001:
                gap = gap.normalized() * minf(.34 - gap.length(), .5 * delta)
                global_position += Vector3(gap.x, 0, gap.y)
    global_position.y = lerpf(global_position.y, y, 1. - exp(-delta * 14.))
    if speed > .05:
        _play("walk", clampf(speed / WALKS, .5, 3.4))
    elif state == PECK:
        _play("peck")
    else:
        _play("idle")
    if away < 18.:
        _shade(go, y)

func _play(clip: String, rate := 1.) -> void:
    if clips.current_animation != clip:
        clips.play(clip, .18)
    clips.speed_scale = rate

func _shade(go: Vector3, y: float) -> void:
    var out := Vector3(-world.sun_way.x, 0, -world.sun_way.z)
    var long: float = minf(out.length() / maxf(world.sun_way.y, .05), 3.)
    out = out.normalized()
    var side := go.cross(Vector3.UP)
    var line := (go + side * (.35 if side.dot(out) > 0. else -.35)).normalized()
    var slope := func(d: Vector3) -> Vector3:
        var h: float = world.height_at(global_position.x + d.x, global_position.z + d.z)
        return Vector3(d.x, h - y if not is_nan(h) else 0., d.z)
    var x: Vector3 = -slope.call(line * HIGH)
    var z: Vector3 = -slope.call(out * HIGH * long)
    shadow.global_transform = Transform3D(Basis(x, Vector3.UP, z), Vector3(global_position.x, y + .03, global_position.z) - z * .455)
