extends Node3D
## A stag. He grazes, looks about him, wanders on with the others, and watches whoever comes near. Come too close, or let an
## arrow land beside him, and he is off. Somebody who goes slowly gets a good deal closer.

enum {GRAZE, STAND, WALK, WATCH, RUN}
const NEAR := [10., 34.] # where each body hands over to a plainer one
const GONE := 150.
const PACE := .96 # metres a second of the walk as it was made
const TROT := 2.2
const FLIGHT := 4.7
const HIGH := 2.2 # metres that his shadow's picture is wide and high

var herd: Node3D # wild.gd
var world: Node3D
var player: Node3D
var home: Vector2
var size := 1.
var state := GRAZE
var left := 0. # seconds until he does something else
var way := 0. # which way he goes, and faces
var goal := Vector2.ZERO
var speed := 0.
var away := INF
var worry := 0. # how long somebody has been too near for his liking
var after := -1. # seconds until he runs because another did
var settled := false
var lean := 0.
var clips: AnimationPlayer
var gaze: Gaze
var coat: ShaderMaterial
var shadow: MeshInstance3D
var next_light := 0.

func setup(tint: Vector3) -> void:
    var body: Node3D = preload("stag.glb").instantiate()
    body.scale = Vector3.ONE * size
    add_child(body)
    clips = body.find_children("*", "AnimationPlayer", true, false)[0]
    for clip in clips.get_animation_list():
        clips.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
    var bones: Skeleton3D = body.find_children("*", "Skeleton3D", true, false)[0]
    coat = ShaderMaterial.new()
    coat.shader = preload("hide.gdshader")
    coat.set_shader_parameter("albedo", preload("stag_albedo.jpg"))
    coat.set_shader_parameter("tint", tint)
    for mesh: MeshInstance3D in body.find_children("*", "MeshInstance3D", true, false):
        var level := String(mesh.name).right(1).to_int()
        mesh.material_override = coat
        mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        mesh.visibility_range_begin = 0. if level == 0 else NEAR[level - 1]
        mesh.visibility_range_end = GONE if level == 2 else NEAR[level]
    gaze = Gaze.new()
    gaze.target = player
    bones.add_child(gaze)
    shadow = MeshInstance3D.new()
    var lie := PlaneMesh.new()
    lie.size = Vector2.ONE
    lie.subdivide_depth = 2
    shadow.mesh = lie
    var dark := ShaderMaterial.new()
    dark.shader = preload("res://people/shadow.gdshader")
    dark.set_shader_parameter("shape", preload("stag_shadow.png"))
    shadow.material_override = dark
    shadow.top_level = true
    shadow.visibility_range_end = 60.
    add_child(shadow)
    # Something for arrows and people to run into.
    var solid := AnimatableBody3D.new()
    solid.set_meta("beast", self)
    for part: Array in [[.23, 1.25, Vector3(0, .86, .0), PI / 2.], [.12, .75, Vector3(0, 1.2, .62), .7]]:
        var shape := CollisionShape3D.new()
        var round_ := CapsuleShape3D.new()
        round_.radius = part[0]
        round_.height = part[1]
        shape.shape = round_
        shape.position = part[2] * size
        shape.rotation.x = part[3]
        solid.add_child(shape)
    add_child(solid)
    way = randf() * TAU
    _begin(GRAZE)
    clips.seek(randf() * 9.)

func _play(clip: String, rate := 1.) -> void:
    if clips.current_animation != clip:
        clips.play(clip, .45 if state != RUN else .2)
    clips.speed_scale = rate

func _begin(what: int) -> void:
    state = what
    match what:
        GRAZE:
            left = randf_range(9., 26.)
        STAND:
            left = randf_range(3., 7.)
        WATCH:
            left = randf_range(3., 6.)
        WALK:
            left = 16.
            goal = home
            for n in 12:
                var a := randf() * TAU
                var p: Vector2 = home + Vector2(cos(a), sin(a)) * herd.roam * sqrt(randf())
                if herd.open_at(p) and p.distance_to(_at()) > 3.:
                    goal = p
                    break
        RUN:
            left = randf_range(4., 7.)
            worry = 0.
            after = -1.
            var from := _at() - Vector2(player.global_position.x, player.global_position.z)
            way = atan2(from.x, from.y) + randf_range(-.5, .5)

func _at() -> Vector2:
    return Vector2(global_position.x, global_position.z)

## Frighten him, now or in a moment.
func startle(in_ := 0.) -> void:
    if state != RUN:
        after = in_ if after < 0. else minf(after, in_)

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
    _mind(delta)
    _move(delta, y)
    next_light -= delta
    if next_light < 0.:
        next_light = .2
        var light: Vector3 = world.light_at(global_position + Vector3.UP)
        coat.set_shader_parameter("shade", Vector3(light.x, maxf(light.y, .40), light.z))
        (shadow.material_override as ShaderMaterial).set_shader_parameter("sun", light.x * world.glare)

func _mind(delta: float) -> void:
    left -= delta
    if after >= 0.:
        after -= delta
        if after < 0.:
            _begin(RUN)
            return
    # How far off he puts up with somebody goes by how fast they move.
    var rush: float = herd.rush
    var wary := lerpf(13., 30., rush)
    var bolt := lerpf(5., 15., rush)
    if state == RUN:
        if left < 0. and away > 26. or left < -8.:
            home = home.lerp(_at(), .6) if herd.open_at(_at()) else home
            _begin(WATCH)
        return
    if away < bolt or worry > 5.:
        herd.alarm(self)
        _begin(RUN)
        return
    if away < wary:
        worry += delta * (1. - away / wary) * 2.
        if state != WATCH:
            _begin(WATCH)
        left = maxf(left, 1.)
    else:
        worry = maxf(0., worry - delta * .5)
    if left > 0. and not (state == WALK and _at().distance_to(goal) < 1.):
        return
    if state == GRAZE:
        _begin(WALK if randf() < .65 else STAND)
    elif state == WATCH:
        _begin(STAND if randf() < .5 else WALK)
    else:
        _begin(GRAZE)

func _move(delta: float, y: float) -> void:
    var want := 0.
    var turn := 1.3
    if state == WALK:
        var to := goal - _at()
        way = _clear(atan2(to.x, to.y), 2.)
        want = PACE * size
    elif state == RUN:
        way = _clear(way, 4.)
        want = FLIGHT
        turn = 3.2
    elif state == WATCH and away < 14.:
        # He turns to face what he does not trust.
        var to := player.global_position - global_position
        var off := angle_difference(rotation.y, atan2(to.x, to.z))
        way = rotation.y + (off if absf(off) > 1.4 else 0.)
        turn = .9
    else:
        way = rotation.y
    var off := angle_difference(rotation.y, way)
    rotation.y += clampf(off, -turn * delta, turn * delta)
    speed = move_toward(speed, want * clampf(1.2 - absf(off) * .6, .25, 1.), delta * (5. if state == RUN else 1.4))
    var go := Vector3(sin(rotation.y), 0, cos(rotation.y))
    if speed > .01:
        var p := global_position + go * speed * delta
        if herd.open_at(Vector2(p.x, p.z)) or not herd.open_at(_at()):
            global_position.x = p.x
            global_position.z = p.z
        else:
            speed = 0.
            way += delta * 3.
    global_position.y = lerpf(global_position.y, y, 1. - exp(-delta * 14.))
    # He stands as the ground does.
    var front: float = world.height_at(global_position.x + go.x * .45, global_position.z + go.z * .45)
    var back: float = world.height_at(global_position.x - go.x * .45, global_position.z - go.z * .45)
    if not is_nan(front) and not is_nan(back):
        lean = lerpf(lean, clampf(atan2(back - front, .9), -.45, .45), 1. - exp(-delta * 6.))
    get_child(0).rotation.x = lean
    if speed > 1.5:
        _play("trot", clampf(speed / (TROT * size), .7, 2.1))
    elif speed > .12:
        _play("walk", clampf(speed / (PACE * size), .5, 1.6))
    elif state == GRAZE:
        _play("graze")
    elif absf(off) > .15 and state != GRAZE:
        _play("walk", .6)
    else:
        _play("idle")
    gaze.near = 1. if state == WATCH or state == STAND and away < 40. else 0.
    if shadow.visible and away < 60.:
        _shade(go, y)

## Which way is open from here, as near as can be to the way he would like.
func _clear(want: float, far: float) -> float:
    var from := _at()
    for n in 13:
        var a := want + ceilf(n / 2.) * .28 * (1. if n % 2 else -1.)
        var d := Vector2(sin(a), cos(a))
        if herd.open_at(from + d * far * .5) and herd.open_at(from + d * far):
            var near: Vector2 = herd.crowd(self)
            return a + clampf(angle_difference(a, atan2(near.x, near.y)), -.4, .4) if near != Vector2.ZERO else a
    return want + PI

func _shade(go: Vector3, y: float) -> void:
    var out := Vector3(-world.sun_way.x, 0, -world.sun_way.z)
    var long: float = out.length() / world.sun_way.y
    out = out.normalized()
    var side := go.cross(Vector3.UP)
    var line := (go + side * (.28 if side.dot(out) > 0. else -.28)).normalized()
    var slope := func(d: Vector3) -> Vector3:
        var h: float = world.height_at(global_position.x + d.x, global_position.z + d.z)
        return Vector3(d.x, h - y if not is_nan(h) else 0., d.z)
    var x: Vector3 = -slope.call(line) * HIGH * size
    var z: Vector3 = -slope.call(out) * HIGH * size * long
    shadow.global_transform = Transform3D(Basis(x, Vector3.UP, z), Vector3(global_position.x, y + .035, global_position.z) - z * .455)

## Turns neck and head to whoever he watches.
class Gaze extends SkeletonModifier3D:
    const PARTS := {"Neck": .42, "Poll": .28, "Head": .30}
    var target: Node3D
    var near := 0.
    var aim := Vector2.ZERO

    func _process_modification_with_delta(delta: float) -> void:
        var s := get_skeleton()
        var want := Vector2.ZERO
        if target and near > 0.:
            var to := s.global_transform.affine_inverse() * target.global_position - s.get_bone_global_pose(s.find_bone("Head")).origin
            want = Vector2(clampf(atan2(to.x, to.z), -1.35, 1.35), clampf(atan2(to.y, Vector2(to.x, to.z).length()), -.5, .35)) * near
        aim = aim.lerp(want, 1. - exp(-delta * 3.2))
        if aim.length() < .004:
            return
        for part: String in PARTS:
            var bone := s.find_bone(part)
            var pose := s.get_bone_global_pose(bone)
            var by: Vector2 = aim * PARTS[part]
            pose.basis = Basis(Vector3.UP, by.x) * Basis(Vector3.RIGHT, -by.y) * pose.basis
            s.set_bone_global_pose(bone, pose)
