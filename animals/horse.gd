extends Node3D
## A horse. Loose in a paddock he grazes, looks about him and strolls to another spot, and trots off if something comes
## down beside him. Saddled, he stands where he was left. He cannot be ridden yet.

const SNORTS := [preload("sound/horse_snort_0.wav"), preload("sound/horse_snort_1.wav"), preload("sound/horse_snort_2.wav")]
const NICKERS := [preload("sound/horse_nicker_0.wav"), preload("sound/horse_nicker_1.wav")]
const HOOVES := [preload("sound/hoof_0.wav"), preload("sound/hoof_1.wav"), preload("sound/hoof_2.wav"), preload("sound/hoof_3.wav")]

enum {STAND, GRAZE, STROLL, TROT}
const NEAR := [7., 24.] # where each body hands over to a plainer one
const GONE := 150.
const PACES := {STROLL: 1.52, TROT: 3.15} # metres a second, as the clips were made
const HIGH := 3.2 # metres that his shadow's picture is wide and high

var world: Node3D
var player: Node3D
var field := PackedVector2Array() # where he may go; nowhere if there is none
var state := STAND
var left := 0. # seconds until he does something else
var goal := Vector2.ZERO
var speed := 0.
var away := INF
var settled := false
var lean := 0.
var clips: AnimationPlayer
var paints: Array[ShaderMaterial] = []
var shadow: MeshInstance3D
var next_light := 0.
var mouth := AudioStreamPlayer3D.new()
var feet := AudioStreamPlayer3D.new()
var next_word := randf_range(4., 20.)
var trod := 0. # metres since the last hoof was heard

func setup(tint: Vector3, saddled: bool, size: float) -> void:
    var body: Node3D = preload("horse.glb").instantiate()
    # He was made looking the other way.
    body.transform = Transform3D(Basis(Vector3.UP, PI).scaled(Vector3.ONE * size), Vector3.ZERO)
    add_child(body)
    clips = body.find_children("*", "AnimationPlayer", true, false)[0]
    for clip in clips.get_animation_list():
        clips.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
    for part: String in ["horse", "tack"]:
        var m := ShaderMaterial.new()
        m.shader = preload("horse.gdshader")
        m.set_shader_parameter("albedo", preload("horse_albedo.jpg"))
        if part == "horse":
            m.set_shader_parameter("tint", tint)
            m.set_shader_parameter("bare", 0. if saddled else 1.)
        else:
            m.set_shader_parameter("shine", .2)
        paints.append(m)
    for mesh: MeshInstance3D in body.find_children("*", "MeshInstance3D", true, false):
        var worn := mesh.name.begins_with("tack")
        if worn and not saddled:
            mesh.queue_free()
            continue
        var level := String(mesh.name).right(1).to_int()
        mesh.material_override = paints[1 if worn else 0]
        mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        mesh.visibility_range_begin = 0. if level == 0 else NEAR[level - 1]
        mesh.visibility_range_end = GONE if level == 2 else NEAR[level]
    shadow = MeshInstance3D.new()
    var lie := PlaneMesh.new()
    lie.size = Vector2.ONE
    lie.subdivide_depth = 2
    shadow.mesh = lie
    var dark := ShaderMaterial.new()
    dark.shader = preload("res://people/shadow.gdshader")
    dark.set_shader_parameter("shape", preload("horse_shadow.png"))
    shadow.material_override = dark
    shadow.top_level = true
    shadow.visibility_range_end = 60.
    add_child(shadow)
    var solid := AnimatableBody3D.new()
    for part: Array in [[.33, 1.75, Vector3(0, 1.17, -.05), PI / 2.], [.17, 1.05, Vector3(0, 1.62, .88), .75]]:
        var shape := CollisionShape3D.new()
        var round_ := CapsuleShape3D.new()
        round_.radius = part[0]
        round_.height = part[1]
        shape.shape = round_
        shape.position = part[2] * size
        shape.rotation.x = part[3]
        solid.add_child(shape)
    # His legs, for people to walk into.
    var legs := CollisionShape3D.new()
    var box := BoxShape3D.new()
    box.size = Vector3(.42, 1., 1.55) * size
    legs.shape = box
    legs.position = Vector3(0, .5, -.05) * size
    solid.add_child(legs)
    add_child(solid)
    mouth.unit_size = 4.
    mouth.max_distance = 45.
    mouth.position = Vector3(0, 1.6, 1.2) * size
    add_child(mouth)
    feet.unit_size = 3.
    feet.max_distance = 40.
    feet.max_polyphony = 3
    add_child(feet)
    _begin(GRAZE if field else STAND)
    clips.seek(randf() * 5.)

func _at() -> Vector2:
    return Vector2(global_position.x, global_position.z)

func _play(clip: String, rate := 1.) -> void:
    if clips.current_animation != clip:
        clips.play(clip, .6)
    clips.speed_scale = rate

func _begin(what: int) -> void:
    state = what
    match what:
        STAND:
            left = randf_range(6., 15.)
        GRAZE:
            left = randf_range(14., 40.)
        STROLL, TROT:
            left = 14.
            goal = _somewhere(7. if what == STROLL else 16.)
            if goal == _at():
                state = STAND
                left = 4.

## A spot in the field with nothing in the way of it.
func _somewhere(far: float) -> Vector2:
    var space := get_world_3d().direct_space_state
    for n in 16:
        var a := randf() * TAU
        var p := _at() + Vector2(cos(a), sin(a)) * far * randf_range(.6, 1.4)
        if not Geometry2D.is_point_in_polygon(p, field) or get_parent().get_children().any(func(o: Node3D) -> bool: return o != self and Vector2(o.global_position.x, o.global_position.z).distance_to(p) < 4.):
            continue
        var y: float = world.height_at(p.x, p.y)
        if is_nan(y):
            continue
        var to := Vector3(p.x, y + .9, p.y)
        var from := global_position + Vector3.UP * .9
        var way := (to - from).normalized()
        var side := way.cross(Vector3.UP).normalized() * .75
        var free := true
        for s: Vector3 in [side, -side, Vector3.ZERO]:
            var ray := PhysicsRayQueryParameters3D.create(from + s, to + s + way * 2.)
            ray.exclude = [(get_child(2) as CollisionObject3D).get_rid()]
            free = free and space.intersect_ray(ray).is_empty()
        if free:
            return p
    return _at()

func startle() -> void:
    if field and state != TROT:
        _begin(TROT)
        next_word = minf(next_word, .1)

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
        visible = true
        clips.active = true
        global_position.y = y
    left -= delta
    if left < 0. or state >= STROLL and _at().distance_to(goal) < .8:
        if not field:
            _begin(STAND)
        elif state == GRAZE:
            _begin([STAND, STROLL, STROLL][randi() % 3])
        else:
            _begin(GRAZE if randf() < .75 else STAND)
    _move(delta, y)
    _sound(delta)
    preload("res://people/pace.gd").keep(clips, away, delta)
    next_light -= delta
    if next_light < 0.:
        next_light = .3
        var light: Vector3 = world.light_at(global_position + Vector3.UP)
        for m in paints:
            m.set_shader_parameter("shade", Vector3(light.x, maxf(light.y, .40), light.z))
        (shadow.material_override as ShaderMaterial).set_shader_parameter("sun", light.x * world.glare)

func _sound(delta: float) -> void:
    if away > 40.:
        return
    next_word -= delta
    if next_word < 0.:
        next_word = randf_range(9., 40.)
        mouth.stream = SNORTS.pick_random() if randf() < .75 else NICKERS.pick_random()
        mouth.volume_db = randf_range(-9., -3.)
        mouth.pitch_scale = randf_range(.92, 1.08)
        mouth.play()
    trod += speed * delta
    if trod > (.40 if speed < 2.2 else .72):
        trod = 0.
        feet.stream = HOOVES.pick_random()
        feet.volume_db = -14. if speed < 2.2 else -5.
        feet.pitch_scale = randf_range(.9, 1.1)
        feet.play()

func _move(delta: float, y: float) -> void:
    var off := 0.
    if state >= STROLL:
        var to := goal - _at()
        off = angle_difference(rotation.y, atan2(to.x, to.y))
        var turn := (.75 if state == STROLL else 1.4) * delta
        rotation.y += clampf(off, -turn, turn)
    var want: float = PACES.get(state, 0.) * clampf(1.15 - absf(off) * .55, .3, 1.)
    speed = move_toward(speed, want, delta * (1.1 if state != TROT else 2.6))
    var go := Vector3(sin(rotation.y), 0, cos(rotation.y))
    # He waits for whoever stands in front of him.
    var me := player.global_position - global_position
    me.y = 0.
    if speed > 0. and me.length() < 2.6 and me.normalized().dot(go) > .5:
        speed = move_toward(speed, 0., delta * 6.)
    global_position += go * speed * delta
    global_position.y = lerpf(global_position.y, y, 1. - exp(-delta * 12.))
    var front: float = world.height_at(global_position.x + go.x * .6, global_position.z + go.z * .6)
    var back: float = world.height_at(global_position.x - go.x * .6, global_position.z - go.z * .6)
    if not is_nan(front) and not is_nan(back):
        lean = lerpf(lean, clampf(atan2(back - front, 1.2), -.4, .4), 1. - exp(-delta * 6.))
    var body: Node3D = get_child(0)
    body.basis = Basis(Vector3.RIGHT, lean) * Basis(Vector3.UP, PI) * Basis.from_scale(body.scale)
    if speed > 2.2:
        _play("trot", speed / PACES[TROT])
    elif speed > .12:
        _play("walk", clampf(speed / PACES[STROLL], .35, 1.5))
    elif state == GRAZE:
        _play("graze")
    else:
        _play("idle")
    if away < 60.:
        _shade(go, y)

func _shade(go: Vector3, y: float) -> void:
    var out := Vector3(-world.sun_way.x, 0, -world.sun_way.z)
    var long: float = minf(out.length() / maxf(world.sun_way.y, .05), 3.)
    out = out.normalized()
    var side := go.cross(Vector3.UP)
    var line := (go + side * (.28 if side.dot(out) > 0. else -.28)).normalized()
    var slope := func(d: Vector3) -> Vector3:
        var h: float = world.height_at(global_position.x + d.x, global_position.z + d.z)
        return Vector3(d.x, h - y if not is_nan(h) else 0., d.z)
    var x: Vector3 = -slope.call(line) * HIGH
    var z: Vector3 = -slope.call(out) * HIGH * long
    shadow.global_transform = Transform3D(Basis(x, Vector3.UP, z), Vector3(global_position.x, y + .035, global_position.z) - z * .455)
