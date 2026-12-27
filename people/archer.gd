extends "bandit.gd"
## The one of them who has a bow. He keeps away from you, takes an arrow from his hip, draws, holds it a moment and lets go:
## that moment is when to step aside or get the shield up. He does not shoot through his friends. Come close and he
## puts the bow on his back and draws his knife.

const Bowman := preload("bowman.gd")

enum {TAKE, NOCK, WAIT, RAISE_IT, PULL, AIM, AFTER}
const LONG := {TAKE: .50, NOCK: .60, RAISE_IT: .45, PULL: .85, AFTER: .45} # seconds
const HOLDS := [.40, .95] # at full draw
const RESTS := [.3, 1.5] # with an arrow on the string, before he raises it
const FAST := 34. # what his arrows leave at. The player's go at 52
const LEADS := .65 # how much of your way he allows for
const WILD := 1.0 # degrees he is off by, more or less
const DRAWN := .64 # from the grip to the string
const NEAREST := 2.9 # nearer than this and it is the knife
const LIKES := [7., 16.] # how far off he would rather be
const REACHES := 25. # and from further than this he does not try
const ANCHOR := Vector3(-.045, 1.50, .07) # the string at full draw, at the corner of his mouth
# Bow down and bow up: where the grip is, and how the body is turned.
const LOW := {"grip": Vector3(.13, 1.08, .42), "way": Vector3(-.28, -.62, .73), "body": [Vector3(1, -26, 0), Vector3(5, -20, 0)]}
const HIGH := [Vector3(0, -42, 0), Vector3(-3, -38, 0)]

var with_bow := true
var step := TAKE
var step_for := 0.
var holds := .6
var lifted := 0. # 0 the bow is down, 1 it is up
var drawn := 0.
var shots := 0
var archery: Node3D
var on_bow: BoneAttachment3D # in the hand,
var on_back: BoneAttachment3D # and over the shoulder
var at_belt: BoneAttachment3D
var lies: Node3D # when he has no more use for it
var arrow: Node3D
var paint: ShaderMaterial
var others: Array[ShaderMaterial] = []
var string_at := Vector3.ZERO
var aim_way := Vector3.ZERO # in the world
var fingers := Transform3D.IDENTITY # where the right hand was when this step began, seen from himself
var shaft := Quaternion.IDENTITY
var eyes_were := Vector3.INF
var going := Vector3.ZERO # how you move
var free := true # there is nothing between him and you
var asked := 0.
var shut_for := 0.

func _limbs() -> Fighter:
    return Bowman.new()

func setup(name_: String, world_: Node3D, player_: Node3D) -> void:
    super(name_, world_, player_)
    archery = get_tree().get_first_node_in_group(&"archery")
    if not archery.is_node_ready():
        await archery.ready
    paint = archery._paint("bow", preload("res://combat/bow.gdshader"))
    var leather: ShaderMaterial = archery._paint("quiver", preload("res://combat/sword.gdshader"))
    var wood: ShaderMaterial = archery._paint("arrow", preload("res://combat/sword.gdshader"))
    others = [leather, wood]
    on_bow = _hang("hand_l", "bow", paint, (fighter as Bowman).in_hand())
    var spine := skeleton.get_bone_global_rest(skeleton.find_bone("spine_03"))
    on_back = _hang("spine_03", "bow", paint, spine.affine_inverse() * Transform3D(Basis(Vector3.BACK, .62) * Basis(Vector3.UP, PI), Vector3(.02, 1.24, -.21)))
    # At his right hip, the feathers forward where the hand finds them.
    var hips := skeleton.get_bone_global_rest(skeleton.find_bone("pelvis"))
    at_belt = _hang("pelvis", "quiver", leather, hips.affine_inverse() * Transform3D(Basis(Vector3.RIGHT, .55) * Basis(Vector3.BACK, .10), Vector3(-.215, 1.03, .03)))
    lies = load("res://combat/bow.glb").instantiate()
    arrow = load("res://combat/arrow.glb").instantiate()
    for one: Array in [[lies, paint], [arrow, wood]]:
        one[0].top_level = true
        one[0].visible = false
        add_child(one[0])
        archery._dress(one[0], one[1])
    _string(Vector3(0, archery.OVER, Feel.BRACE))
    _arms()

func _hang(bone: String, what: String, m: Material, at: Transform3D) -> BoneAttachment3D:
    var on := BoneAttachment3D.new()
    skeleton.add_child(on)
    on.bone_name = bone
    var it: Node3D = load("res://combat/%s.glb" % what).instantiate()
    it.transform = at
    on.add_child(it)
    archery._dress(it, m)
    return on

func _string(at: Vector3) -> void:
    string_at = at
    paint.set_shader_parameter("nock", at)
    paint.set_shader_parameter("curve", archery.bend_at(at.z))

func far_off() -> bool:
    return with_bow

## What is in his hands and what is not.
func _arms() -> void:
    if not on_bow:
        return
    var up := mood in [WARN, CHASE, FIGHT]
    on_bow.visible = with_bow and up
    on_back.visible = alive() and not on_bow.visible
    in_hand.visible = not with_bow and (up or mood == RUN)
    at_hip.visible = alive() and not in_hand.visible
    (fighter as Bowman).shooting = with_bow
    if not on_bow.visible or mood == CHASE:
        arrow.visible = false
        step = TAKE
        step_for = 0.
        drawn = 0.
        lifted = 0.
        _string(Vector3(0, archery.OVER, Feel.BRACE))

func feel(what: int) -> void:
    if what == CHASE and with_bow and away < REACHES - 5.:
        what = FIGHT # from here will do
    var was := mood
    var much := fighter.influence
    super(what)
    if mood == was:
        return
    if mood == CALM or mood == HOME:
        with_bow = true
        shots = 0
    if with_bow and was in [WARN, FIGHT] and mood in [WARN, FIGHT]:
        # He was standing there with it already.
        fighter.active = true
        fighter.standing = true
        fighter.influence = much
    _arms()

func act(delta: float) -> void:
    super(delta)
    bare = not with_bow and armed()
    if not on_bow:
        return
    var light: Vector3 = world.light_at(global_position + Vector3.UP)
    light = light if light.y > 0. else Vector3(1., 1., 0.)
    for m: ShaderMaterial in others + [paint] as Array[ShaderMaterial]:
        m.set_shader_parameter("shade", light)
    var eyes := player.global_position
    if eyes_were != Vector3.INF:
        going = going.lerp(((eyes - eyes_were) / maxf(delta, .001)).limit_length(7.), 1. - exp(-delta * 7.))
    eyes_were = eyes

func _wary(delta: float, to: Vector3) -> void:
    if not with_bow or not on_bow:
        super(delta, to)
        return
    if not fighter.active:
        fighter.active = true
        fighter.influence = 0.
        fighter.plant(global_transform)
    fighter.influence = move_toward(fighter.influence, 1., delta * 2.2)
    state = READY
    ring = camp.global_position
    ring_wide = 60.
    _bow(delta, to.length(), false)

func _chase(delta: float, far: float) -> void:
    if not with_bow and far > LIKES[0]:
        with_bow = true
        _arms()
    if with_bow and far < LIKES[1] and _clear(delta):
        clips.speed_scale = 1.
        feel(FIGHT)
        return
    super(delta, far)

func _at_it(delta: float, far: float) -> void:
    if not with_bow:
        super(delta, far)
        return
    if far < NEAREST:
        with_bow = false
        fighter.influence = .3
        _on_guard()
        rest = randf_range(.4, .9)
        _arms()
        return
    if far > REACHES or shut_for > 3.5 and far > LIKES[0]:
        shut_for = 0.
        mood = CHASE # not by way of feel(), which would have him stand
        mood_for = 0.
        fighter.active = false
        fighter.influence = 0.
        fighter.standing = false
        _arms()
        return
    _bow(delta, far, true)

## Can he see you, and is none of his friends in the way?
func _clear(delta: float) -> bool:
    asked -= delta
    if asked <= 0.:
        asked = .12
        var from := global_position + Vector3.UP * 1.5
        var to := player.global_position + Vector3.DOWN * .3
        var ray := PhysicsRayQueryParameters3D.create(from, to, 1)
        ray.exclude = camp.combat.bodies()
        var got := get_world_3d().direct_space_state.intersect_ray(ray)
        free = got.is_empty() or got.collider is CharacterBody3D
        for m: Node3D in camp.living():
            if m != self:
                var at := m.global_position + Vector3.UP * 1.2
                if Geometry3D.get_closest_point_to_segment(at, from, to).distance_to(at) < .60:
                    free = false
    shut_for = 0. if free else shut_for + delta
    return free

func _to(what: int) -> void:
    step = what
    step_for = 0.
    fingers = global_transform.affine_inverse() * (fighter as Bowman).pull
    shaft = arrow.global_basis.get_rotation_quaternion()

# ------------------------------------------------------------------ the bow

func _bow(delta: float, far: float, in_earnest: bool) -> void:
    play("guard")
    var man := fighter as Bowman
    var slow := lerpf(1., 1.35, worn)
    var clear := _clear(delta)
    if state != READY:
        # Something hit him.
        state = READY
        if step in [RAISE_IT, PULL, AIM]:
            _to(WAIT)
            rest = .7
        elif step != WAIT:
            _to(TAKE)
            arrow.visible = false
    step_for += delta
    rest -= delta
    var done: bool = LONG.has(step) and step_for > LONG[step] * slow
    match step:
        TAKE:
            if done:
                arrow.visible = true
                archery.noise.play("draw_arrow", global_position + Vector3.UP, .6)
                _to(NOCK)
        NOCK:
            if done:
                rest = randf_range(RESTS[0], RESTS[1]) * slow
                _to(WAIT)
        WAIT:
            if in_earnest and rest <= 0. and clear:
                _to(RAISE_IT)
        RAISE_IT:
            if done:
                archery.noise.play("creak", global_position + Vector3.UP * 1.4, .55, .95)
                holds = randf_range(HOLDS[0], HOLDS[1])
                _to(PULL)
        PULL:
            if done:
                _to(AIM)
        AIM:
            if not clear or not in_earnest:
                if step_for > holds + .5 or not in_earnest:
                    rest = .4
                    _to(WAIT)
            elif step_for > holds:
                _let_go(far)
        AFTER:
            if done:
                _to(TAKE)
    var up := step in [RAISE_IT, PULL, AIM] or step == AFTER and step_for < .3
    lifted = move_toward(lifted, 1. if up else 0., delta / (.42 * slow))
    drawn = {PULL: smoothstep(0., 1., step_for / (LONG[PULL] * slow)), AIM: 1.}.get(step, move_toward(drawn, 0., delta * (30. if step == AFTER else 3.)))
    _stand(delta, far)
    _hold(delta, far, man, slow)

## Where he goes with it: not too near, not too far, and round whoever is in the way. He stands still to draw.
func _stand(delta: float, far: float) -> void:
    var to := player.global_position - global_position
    to.y = 0.
    var way := to.normalized()
    rotation.y = lerp_angle(rotation.y, atan2(way.x, way.z), 1. - exp(-delta * 8.))
    circle_for -= delta
    if circle_for < 0.:
        circle = [-1., 1., 0.].pick_random()
        circle_for = randf_range(1., 2.6)
    var walk := way.cross(Vector3.UP) * (circle if free or circle != 0. else 1.) * (.45 if free else 1.1)
    if far < LIKES[0]:
        walk += camp.way(self, global_position - way * 6.) * lerpf(1.5, .5, clampf((far - NEAREST) / (LIKES[0] - NEAREST), 0., 1.))
    elif far > LIKES[1]:
        walk += way * 1.2
    if mood == WARN:
        walk = Vector3.ZERO
    walk += camp.apart(self) * .6
    if step in [PULL, AIM]:
        walk *= .12
    _move(walk, delta)

func _hold(delta: float, far: float, man: Bowman, slow: float) -> void:
    var u := smoothstep(0., 1., lifted)
    # Where the arrow has to go to come down on you.
    var from := global_transform * ANCHOR
    var there := player.global_position + Vector3.DOWN * .34
    var long := from.distance_to(there) / FAST
    there += Vector3(going.x, 0, going.z) * long * LEADS + Vector3.UP * 4.9 * long * long
    var want := (there - from).normalized()
    aim_way = want if aim_way == Vector3.ZERO or lifted < .05 else aim_way.slerp(want, 1. - exp(-delta * 8.)).normalized()
    var low := (global_basis * (LOW.way as Vector3)).normalized()
    var way := low.slerp(aim_way, u).normalized()
    var over := (Vector3.UP.lerp(global_basis.x * -.6 + Vector3.UP * .8, 1. - u) + global_basis.x * -.12).normalized()
    var z := -way
    var x := over.cross(z).normalized()
    var b := Basis(x, z.cross(x), z)
    var grip := (global_transform * (LOW.grip as Vector3)).lerp(from + way * DRAWN - b.y * archery.OVER, u)
    man.bow = Transform3D(b, grip + global_basis.y * .004 * sin(since * 2.1))
    # The string, and the hand that is on it or goes for an arrow.
    var pulls := lerpf(Feel.BRACE, DRAWN, drawn)
    var hooked := Transform3D(Basis(b.y.cross(-b.x), b.y, -b.x), man.bow * Vector3(0, archery.OVER, pulls))
    _string(Vector3(0, archery.OVER, pulls if step in [PULL, AIM] else maxf(Feel.BRACE, pulls)))
    var f := global_basis.z
    var l := global_basis.x
    var belt: Vector3 = (at_belt.get_child(0) as Node3D).global_transform * Vector3(0, .23, 0)
    var into := Transform3D(Basis(f.cross(l), f, l), belt)
    var was := global_transform * fingers
    var points := Basis.looking_at(way, b.y).get_rotation_quaternion()
    match step:
        TAKE:
            var k := smoothstep(0., 1., step_for / (LONG[TAKE] * slow))
            man.pull = was.interpolate_with(into, k)
            man.pull.origin += (l * -.10 + Vector3.UP * .06) * sin(PI * k)
        NOCK:
            # Up out of the quiver, round, and on to the string.
            var k := smoothstep(0., 1., step_for / (LONG[NOCK] * slow))
            man.pull = into.interpolate_with(hooked, smoothstep(.15, 1., k))
            man.pull.origin += (Vector3.UP * .20 + l * -.14) * sin(PI * minf(k * 1.1, 1.))
            var down := Basis.looking_at((at_belt.get_child(0) as Node3D).global_basis.y * -1., f).get_rotation_quaternion()
            points = down.slerp(points, smoothstep(.25, .95, k))
        AFTER:
            # The hand flies back past the ear.
            var k := 1. - exp(-step_for * 16.)
            man.pull = was
            man.pull.origin += (global_basis * Vector3(-.06, .03, -.11)) * k
        _:
            man.pull = hooked
    if step in [NOCK, WAIT, RAISE_IT, PULL, AIM]:
        arrow.global_transform = Transform3D(Basis(points), man.pull.origin)
    # And the rest of him.
    var soft := 1. - exp(-delta * 8.)
    for i in 2:
        body_now[i] = body_now[i].lerp((LOW.body[i] as Vector3).lerp(HIGH[i], u), soft)
    var pitch := rad_to_deg(asin(clampf(aim_way.y, -.5, .5))) * u
    _shake(delta)
    winded = move_toward(winded, 0., delta * 1.9)
    man.pelvis = body_now[0] + (shaken[0] as Vector3) * .35
    man.spine = body_now[1] + (shaken[0] as Vector3) + Vector3(.7 * sin(since * 2.1) + winded * 12., 0, 0)
    var chest := man.pelvis + man.spine
    man.head = Vector3(-chest.x * .8 - pitch, -chest.y, lerpf(0., -7., u) - chest.z * .6)
    man.hip = man.hip.lerp(Vector3(0, -.045, .0), .16)
    man.elbow = [Vector3(.55, -.8, .1), Vector3(-.75, -.5, -.35).lerp(Vector3(-.35, .30, -.95), u)] as Array[Vector3]
    man.stance = [Vector3(-.05, 0, .19), Vector3(.07, 0, -.21)] as Array[Vector3]
    man.toes = [-20., -72.] as Array[float]

func _let_go(far: float) -> void:
    # The first is a try, and a hurt man shoots worse.
    var off := deg_to_rad(WILD + (1.3 if shots == 0 else 0.) + 1.4 * worn)
    var side := aim_way.cross(Vector3.UP).normalized()
    var way := aim_way.rotated(Vector3.UP, randfn(0., off)).rotated(side, randfn(0., off * .7)).normalized()
    archery.shoot(self, (fighter as Bowman).bow * Vector3(0, archery.OVER, 0) - way * .1, way, FAST)
    arrow.visible = false
    shots += 1
    _to(AFTER)

## Back on the knife his feet stand as they did.
func _on_guard() -> void:
    super()
    if not with_bow:
        fighter.stance = [Vector3(.05, 0, .25), Vector3(-.07, 0, -.19)] as Array[Vector3]
        fighter.toes = [2., -48.] as Array[float]

func _dies(way: Vector3) -> void:
    var had := on_bow.visible
    var at: Transform3D = ((on_bow if had else on_back).get_child(0) as Node3D).global_transform
    super(way)
    arrow.visible = false
    on_bow.visible = false
    on_back.visible = false
    # It comes down beside him and stays there.
    lies.visible = true
    lies.global_transform = at
    _string(Vector3(0, archery.OVER, Feel.BRACE))
    var there := global_position + global_basis.x * .75 + travel * .1
    var y: float = world.height_at(there.x, there.z)
    there.y = (global_position.y if is_nan(y) else y) + .022
    var flat := Transform3D(Basis(Vector3.UP, rotation.y + .7) * Basis(Vector3.BACK, PI / 2.), there)
    var falls := create_tween()
    falls.tween_property(lies, "global_transform", flat, .5).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)

func again() -> void:
    super()
    with_bow = true
    lies.visible = false
    _arms()
