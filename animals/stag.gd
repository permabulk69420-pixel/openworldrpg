extends Node3D
## A stag. He grazes, looks about him, wanders on with the others, and watches whoever comes near. Come too close, or let an
## arrow land beside him, and he is off. Somebody who goes slowly gets a good deal closer. An arrow in the heart, the lungs or
## the head kills him. One anywhere else does not, or not at once: he runs, and bleeds, and gets weaker.

enum {GRAZE, STAND, WALK, WATCH, RUN, DOWN}
const NEAR := [10., 34.] # where each body hands over to a plainer one
const GONE := 150.
const PACE := .96 # metres a second of the walk as it was made
const TROT := 2.2
const FLIGHT := 4.7
const HIGH := 2.2 # metres that his shadow's picture is wide and high
const HEART := Vector3(0, .755, .215) # the middle of what kills him, as he stands
const VITAL := .155 # and how far it reaches
# What there is of him to hit: the part, from which bone, to which, or how far along the first, how thick, and what an arrow
# there costs him, of his life in a minute.
const GIVES := [[&"hide", 2.6], [&"venison", 1.], [&"venison", 1.], [&"venison", 1.], [&"venison", 1.]] # what comes off him, after so many metres of cutting
const PARTS := [["head", "Head", "", .22, .075, 3.], ["neck", "Neck", "Poll", 0., .105, 5.], ["neck", "Poll", "Head", 0., .085, 5.], ["chest", "Chest", "Spine", 0., .185, 1.05],
    ["belly", "Spine", "Pelvis", 0., .180, .85], ["rump", "Pelvis", "Tail", 0., .165, .65], ["leg", "UpperFore.L", "Radius.L", 0., .070, .40], ["leg", "UpperFore.R", "Radius.R", 0., .070, .40],
    ["leg", "Radius.L", "ForePastern.L", 0., .032, .25], ["leg", "Radius.R", "ForePastern.R", 0., .032, .25], ["leg", "Thigh.L", "Tibia.L", 0., .090, .50], ["leg", "Thigh.R", "Tibia.R", 0., .090, .50],
    ["leg", "Tibia.L", "HindPastern.L", 0., .036, .25], ["leg", "Tibia.R", "HindPastern.R", 0., .036, .25]]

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
var skeleton: Skeleton3D
var solid: AnimatableBody3D
var life := 1.
var loss := 0. # how much of it he loses in a second
var doom := -1. # seconds he has left with an arrow through the heart
var bled := 0. # metres, or seconds, since he last left some
var fell := 0. # seconds since he went down
var onto := 1. # which side he falls on: 1 the left, -1 the right
var died := 0 # the day
var cut := 0. # metres the knife has gone in him
var taken := 0 # what has come off him: the hide first, and then the meat

func setup(tint: Vector3) -> void:
    var body: Node3D = preload("stag.glb").instantiate()
    body.scale = Vector3.ONE * size
    add_child(body)
    clips = body.find_children("*", "AnimationPlayer", true, false)[0]
    for clip in clips.get_animation_list():
        if not clip.begins_with("fall"):
            clips.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
    skeleton = body.find_children("*", "Skeleton3D", true, false)[0]
    coat = ShaderMaterial.new()
    coat.shader = preload("hide.gdshader")
    coat.set_shader_parameter("albedo", preload("stag_albedo.jpg"))
    coat.set_shader_parameter("flesh", preload("flesh.jpg"))
    coat.set_shader_parameter("tint", tint)
    for mesh: MeshInstance3D in body.find_children("*", "MeshInstance3D", true, false):
        var level := String(mesh.name).right(1).to_int()
        mesh.material_override = coat
        mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        mesh.visibility_range_begin = 0. if level == 0 else NEAR[level - 1]
        mesh.visibility_range_end = GONE if level == 2 else NEAR[level]
    gaze = Gaze.new()
    gaze.target = player
    skeleton.add_child(gaze)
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
    solid = AnimatableBody3D.new()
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
    # And when he lies there.
    var lies := CollisionShape3D.new()
    var long := CapsuleShape3D.new()
    long.radius = .155
    long.height = 1.05
    lies.shape = long
    lies.rotation.x = PI / 2.
    lies.position = Vector3(.24, .15, -.12) * size
    lies.disabled = true
    solid.add_child(lies)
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

## What there is of him for an arrow or a knife to meet: part, from, to, how thick, bone and price.
func body() -> Array:
    var out := []
    var all := skeleton.global_transform
    for p: Array in PARTS:
        var a := all * skeleton.get_bone_global_pose(skeleton.find_bone(p[1]))
        var b := all * skeleton.get_bone_global_pose(skeleton.find_bone(p[2])).origin if p[2] else a * Vector3(0, p[3], 0)
        out.append([p[0], a.origin, b, p[4] * size, p[1], p[5]])
    return out

## An arrow has gone into him. Says whether that will be the end of him.
func shot(part: Array, where: Vector3, went: Vector3, fast: float) -> bool:
    if state == DOWN:
        return false
    var chest := skeleton.find_bone("Chest")
    var heart: Vector3 = skeleton.global_transform * skeleton.get_bone_global_pose(chest) * (skeleton.get_bone_global_rest(chest).affine_inverse() * HEART)
    var by := Geometry3D.get_closest_point_to_segment(heart, where, where + went * .42).distance_to(heart)
    var hard := clampf((fast - 9.) / 16., .15, 1.)
    herd.blood.drop(where, .5)
    bled = 0.
    onto = 1. if went.dot(global_basis.x) > 0. else -1. # away from where it came
    var ends := false
    if part[0] == "head" and fast > 14.:
        doom = 0.
        ends = true
    elif by < VITAL * size and fast > 17. or part[0] == "neck" and fast > 24.:
        doom = randf_range(1.3, 2.4) if part[0] != "neck" else randf_range(2.5, 4.)
        ends = true
    loss += part[5] / 60. * hard
    herd.alarm(self)
    _begin(RUN)
    left = randf_range(8., 12.)
    return ends

func _falls() -> String:
    return "fall" if onto > 0. else "fall_right"

## He goes down where he stands.
func _drop() -> void:
    state = DOWN
    fell = 0.
    life = 0.
    speed = 0.
    died = herd.day.days
    gaze.active = false
    clips.speed_scale = 1.
    clips.play(_falls(), .18)
    (solid.get_child(2) as Node3D).position.x = .24 * size * onto
    for i in 3:
        (solid.get_child(i) as CollisionShape3D).set_deferred("disabled", i < 2)

## The next day another has taken his place.
func _again() -> void:
    state = GRAZE
    life = 1.
    loss = 0.
    doom = -1.
    cut = 0.
    taken = 0
    coat.set_shader_parameter("skinned", 0.)
    coat.set_shader_parameter("spent", 0.)
    gaze.active = true
    get_child(0).basis = Basis.from_scale(Vector3.ONE * size)
    shadow.visible = true
    for i in 3:
        (solid.get_child(i) as CollisionShape3D).set_deferred("disabled", i == 2)
    for a in skeleton.get_children():
        if a is BoneAttachment3D:
            a.queue_free()
    settled = false
    global_position = Vector3(home.x, 0, home.y)
    _begin(GRAZE)
    clips.play("graze")

## Lying there. The ground under him may slope either way.
func _lie(delta: float, y: float) -> void:
    var was := fell
    fell += delta
    if was < .85 and fell >= .85:
        herd.noise.play("thump", global_position + Vector3.UP * .2, 1., .55)
        herd.blood.drop(global_position + global_basis.x * .2 * onto, 1.)
    global_position.y = lerpf(global_position.y, y, 1. - exp(-delta * 14.))
    var over := func(d: Vector3) -> float:
        var h: float = world.height_at(global_position.x + d.x, global_position.z + d.z)
        return h if not is_nan(h) else y
    var x := global_basis.x
    var z := global_basis.z
    var up: Vector3 = (z + Vector3.UP * (over.call(z * .5) - over.call(-z * .5))).cross(x + Vector3.UP * (over.call(x * .5) - over.call(-x * .5))).normalized()
    var flat: Vector3 = global_basis.inverse() * up
    var to := Quaternion(Vector3.UP, flat)
    var b: Node3D = get_child(0)
    b.basis = Basis(b.basis.get_rotation_quaternion().slerp(to, 1. - exp(-delta * 7.))).scaled(Vector3.ONE * size)
    solid.basis = Basis(to)
    # A dark place under him, in stead of the shadow of somebody who stands.
    var k := clampf(fell / .9, 0., 1.)
    var wide := lerpf(1.6, 1.25, k) * size
    shadow.global_transform = Transform3D(Basis(x * wide, up, z * wide * 1.45), global_position + x * .18 * size * onto + up * .03)

func skinned(much: float) -> void:
    coat.set_shader_parameter("skinned", much)

func spent(much: float) -> void:
    coat.set_shader_parameter("spent", much)

## Frighten him, now or in a moment.
func startle(in_ := 0.) -> void:
    if state != RUN and state != DOWN:
        after = in_ if after < 0. else minf(after, in_)

func _process(delta: float) -> void:
    away = global_position.distance_to(player.global_position)
    var y: float = world.height_at(global_position.x, global_position.z) if away < GONE else NAN
    if is_nan(y):
        visible = false
        clips.active = false
        settled = false
        if state == DOWN and herd.day.days > died:
            _again()
        return
    if not settled:
        settled = true
        visible = true
        clips.active = true
        global_position.y = y
        if state == DOWN:
            clips.play(_falls())
            clips.seek(9., true)
    if state == DOWN:
        _lie(delta, y)
    else:
        _mind(delta)
        if state != DOWN:
            _move(delta, y)
            _bleed(delta)
    preload("res://people/pace.gd").keep(clips, away, delta)
    next_light -= delta
    if next_light < 0.:
        next_light = .2
        var light: Vector3 = world.light_at(global_position + Vector3.UP)
        coat.set_shader_parameter("shade", Vector3(light.x, maxf(light.y, .40), light.z))
        (shadow.material_override as ShaderMaterial).set_shader_parameter("sun", light.x * world.glare)

## Life runs out of him, and marks his way.
func _bleed(delta: float) -> void:
    if loss <= 0. and doom < 0.:
        return
    life -= loss * delta
    if doom >= 0.:
        doom -= delta
        if doom <= 0.:
            life = 0.
    if life <= 0.:
        _drop()
        return
    bled += speed * delta + delta * .22
    if bled > lerpf(1.5, 3.4, clampf(away / 90., 0., 1.)) * (.6 if doom >= 0. else 1.):
        bled = 0.
        var back := -global_basis.z * randf_range(-.2, .4) + global_basis.x * randf_range(-.12, .12)
        herd.blood.drop(global_position + back, clampf(loss * 40. + randf_range(-.2, .25), .15, 1.))

func _mind(delta: float) -> void:
    left -= delta
    if after >= 0.:
        after -= delta
        if after < 0.:
            _begin(RUN)
            return
    # How far off he puts up with somebody goes by how fast they move.
    var rush: float = herd.rush
    var low := .72 if herd.life.player.is_low() else 1.
    var wary := lerpf(13., 30., rush) * low
    var bolt := lerpf(5., 15., rush) * low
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
        want = FLIGHT * lerpf(.45, 1., clampf(life * 1.6 - .2, 0., 1.)) # what is left of him runs slower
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
    var parts := {"Neck": .42, "Poll": .28, "Head": .30} # who does how much of it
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
        for part: String in parts:
            var bone := s.find_bone(part)
            var pose := s.get_bone_global_pose(bone)
            var by: Vector2 = aim * parts[part]
            pose.basis = Basis(Vector3.UP, by.x) * Basis(Vector3.RIGHT, -by.y) * pose.basis
            s.set_bone_global_pose(bone, pose)
