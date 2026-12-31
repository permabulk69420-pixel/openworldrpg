extends Node3D
## A horse. Loose in a paddock he grazes, looks about him and strolls to another spot, and trots off if something comes
## down beside him. Saddled, he stands where he was left, and can be ridden: ride.gd says where he goes then.

const SNORTS := [preload("sound/horse_snort_0.wav"), preload("sound/horse_snort_1.wav"), preload("sound/horse_snort_2.wav")]
const NICKERS := [preload("sound/horse_nicker_0.wav"), preload("sound/horse_nicker_1.wav")]
const HOOVES := [preload("sound/hoof_0.wav"), preload("sound/hoof_1.wav"), preload("sound/hoof_2.wav"), preload("sound/hoof_3.wav")]

enum {STAND, GRAZE, STROLL, TROT}
const NEAR := [7., 24.] # where each body hands over to a plainer one
const GONE := 150.
const PACES := {STROLL: 1.52, TROT: 3.15} # metres a second, as the clips were made
const HIGH := 3.2 # metres that his shadow's picture is wide and high
# With somebody on his back: the clip, how fast it goes, above which speed it begins and below which it ends, and when in it
# his hooves come down.
const GAITS := [["idle", 1., 0., 0., []], ["walk", 1.52, .12, .08, [0., .25, .5, .75]], ["trot", 3.16, 2.32, 2., [.0, .5]],
    ["canter", 5.08, 4.1, 3.75, [.0, .28, .52]], ["gallop", 8.45, 6.7, 6.1, [.0, .13, .30, .44]]]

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
var saddled := false
var big := 1.
var solid := AnimatableBody3D.new()
var ridden := false
var tied := false # nobody gets up as long as he is,
var stays := false # and this one waits where he was left
var stall := Transform3D.IDENTITY # where he belongs
var left_at := NAN # how high the ground is where he was left, which may be a bridge
var held: Array[Node3D] = [null, null] # what has hold of each rein
var given: Array[float] = [0., 0.] # and how far it has come to it
var drawn: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO] # from where it lies otherwise
var bank := 0.
var turning := 0.
var pace := 0 # which of the gaits
var beat := 0. # where in its clip he was
var rig: Skeleton3D
var bones: Array = [] # the barrel, both ends of the reins and the middle of each
signal hoof

func setup(tint: Vector3, saddled: bool, size: float) -> void:
    var body: Node3D = preload("horse.glb").instantiate()
    # He was made looking the other way.
    body.transform = Transform3D(Basis(Vector3.UP, PI).scaled(Vector3.ONE * size), Vector3.ZERO)
    add_child(body)
    self.saddled = saddled
    big = size
    stall = transform
    rig = body.find_children("*", "Skeleton3D", true, false)[0]
    if saddled:
        bones = ["Barrel", "GripL", "GripR", "BightL", "BightR"].map(func(b: String) -> int: return rig.find_bone(b))
    clips = body.find_children("*", "AnimationPlayer", true, false)[0]
    for clip in clips.get_animation_list():
        clips.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
    if saddled:
        clips.mixer_applied.connect(_fit_reins)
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
            ray.exclude = [solid.get_rid()]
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
    if ridden:
        _ridden(delta)
        return
    if away > GONE and saddled and not stays and global_position.distance_squared_to(stall.origin) > 9.:
        home()
    var y: float = world.height_at(global_position.x, global_position.z) if away < GONE else NAN
    if is_nan(y):
        visible = false
        clips.active = false
        settled = false
        return
    if not is_nan(left_at):
        y = left_at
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
    _lit(delta)

func _lit(delta: float) -> void:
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
    if ridden:
        return
    trod += speed * delta
    if trod > (.40 if speed < 2.2 else .72):
        trod = 0.
        _tread(-14. if speed < 2.2 else -5.)

func _tread(loud: float) -> void:
    feet.stream = HOOVES.pick_random()
    feet.volume_db = loud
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
    if not is_nan(front) and not is_nan(back) and is_nan(left_at):
        lean = lerpf(lean, clampf(atan2(back - front, 1.2), -.4, .4), 1. - exp(-delta * 6.))
    var body: Node3D = get_child(0)
    bank = lerpf(bank, 0., 1. - exp(-delta * 2.))
    body.basis = Basis(Vector3.BACK, bank) * Basis(Vector3.RIGHT, lean) * Basis(Vector3.UP, PI) * Basis.from_scale(Vector3.ONE * big)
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

# ------------------------------------------------------------------ with somebody on his back

func mounted(on: bool) -> void:
    ridden = on
    speed = 0.
    pace = 0
    beat = 0.
    next_word = randf_range(6., 20.)
    if on:
        left_at = NAN
        return
    left_at = global_position.y
    _begin(STAND)

## Back to where he belongs, while nobody is looking.
func home() -> void:
    transform = stall
    left_at = NAN
    lean = 0.
    bank = 0.
    settled = false

## This is where he has got to.
func carried(at: Vector3, yaw: float, up: float, over: float, fast: float, turn: float) -> void:
    global_position = at
    rotation.y = yaw
    lean = -up
    bank = -over
    speed = fast
    turning = turn
    (get_child(0) as Node3D).basis = Basis(Vector3.BACK, bank) * Basis(Vector3.RIGHT, lean) * Basis(Vector3.UP, PI) * Basis.from_scale(Vector3.ONE * big)

func _ridden(delta: float) -> void:
    # He steps round where he stands.
    var fast := maxf(speed, absf(turning) * .75)
    while pace < GAITS.size() - 1 and fast > GAITS[pace + 1][2]:
        pace += 1
    while pace > 0 and fast < GAITS[pace][3]:
        pace -= 1
    var g: Array = GAITS[pace]
    if clips.current_animation != g[0]:
        # From one gait into the next at the same place in the stride.
        var at := clips.current_animation_position / maxf(clips.current_animation_length, .01) if clips.current_animation in ["walk", "trot", "canter", "gallop"] else 0.
        clips.play(g[0], .22)
        if pace:
            clips.seek(at * clips.current_animation_length)
        beat = at
    clips.speed_scale = clampf(fast / g[1], .30, 1.45) if pace else 1.
    clips.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_IDLE
    if pace:
        var now := clips.current_animation_position / clips.current_animation_length
        for b: float in g[4]:
            if (b > beat and b <= now) if now >= beat else (b > beat or b <= now):
                _tread([-20., -13., -8., -5., -3.][pace])
                hoof.emit()
        beat = now
    _sound(delta)
    _lit(delta)
    _shade(Vector3(sin(rotation.y), 0, cos(rotation.y)), global_position.y)

## The reins go to the hands that hold them, after the clip has had its say. Their ends and their middles hang on the barrel.
func _fit_reins() -> void:
    var inside := (rig.global_transform * rig.get_bone_global_pose(bones[0])).affine_inverse()
    for i in 2:
        given[i] = move_toward(given[i], 1. if held[i] else 0., get_process_delta_time() * 7.)
        if given[i] <= 0.:
            continue
        var rest := rig.get_bone_rest(bones[1 + i]).origin
        if held[i]:
            drawn[i] = inside * held[i].global_position - rest
        var way := drawn[i] * given[i]
        rig.set_bone_pose_position(bones[1 + i], rest + way)
        var mid := rig.get_bone_rest(bones[3 + i]).origin + way * .5
        mid.x += (-.08 if i == 0 else .08) * given[i]
        rig.set_bone_pose_position(bones[3 + i], mid)
