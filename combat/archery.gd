extends Node3D
## The bow and its arrows. Grip does all of it: hold the bow in either hand, take an arrow over the shoulder with the
## other, bring it to the string, pull and let go. The arrow points from the string over the bow hand, so both hands aim.
## The numbers and the way it nocks and draws come from Oasis.

const Feel := preload("feel.gd")
const Loose := preload("loose.gd")
const Life := preload("res://player/life.gd")
const STIFF := .07 # as in bow.gdshader
const LIMB := .665
const OVER := .055 # the arrow lies on the hand, this far above the middle of the grip
const BESIDE := .019
const MOST := 24
const LIFE := 180.

enum {STAND, HELD, LOOSE, BACK, BAG}
enum {HAND, NOCKED, FLYING, STUCK, FALLING}

class Arrow:
    var node: Node3D
    var state := HAND
    var hand := -1 # the one that has it, or draws it
    var speed := Vector3.ZERO
    var spin := Vector3.ZERO
    var time := 0.
    var from := Vector3.ZERO
    var shiver := 0.
    var rests := Transform3D.IDENTITY
    var by: Node3D # who shot it, if it was not the player
    var heard := false # and it has gone past his ear

@export var world: Node3D
@export var hands: Node3D
@export var head: Node3D
@export var carry: Node3D
@export var combat: Node3D

var controllers: Array[XRController3D]
var noise: Node3D
var body: Node3D
var paint: ShaderMaterial
var wood: ShaderMaterial # the arrows' own
var quiver: Node3D
var arrow_scene: PackedScene
var state := STAND
var away := false # it lies in a chest
var stand := Transform3D.IDENTITY
var peg := Transform3D.IDENTITY
var hand := -1 # the hand that has the bow
var draws := 1. # the side the arrows are drawn from, 1 is right
var pose := Transform3D.IDENTITY # where the bow is
var fallen: Loose
var arrows: Array[Arrow] = []
var nocked: Arrow
var drawn := 0. # 0 to 1
var string_at := Vector3(0, OVER, Feel.BRACE) # the nock, seen from the bow
var aimed := Vector3.FORWARD # where the arrow points, just before the fingers opened
var click := 0
var hum := 0.
var creaked := 0.
var held_for := 0. # at full draw
var twang := 1. # seconds since the string was let go
var skill := 0. # 0 has never held one, 1 is good. Not kept between games yet
var clock := 0.
var bends := PackedFloat32Array() # how much the limbs bend at each length of draw
var near: Array[bool] = [false, false]
var targets: Array = []
var still := false # the book is open
var theirs := false # the arrow that is flying just now teaches the player nothing
signal hit(what: String, far: float)

## Whoever else has a bow looks for this, some of them before it is ready.
func _init() -> void:
    add_to_group(&"archery")

func _ready() -> void:
    process_priority = 11
    controllers = hands.controllers
    noise = combat.noise
    var far: Node3D = world.far
    stand = far.get_meta("bow", Transform3D(Basis.IDENTITY, Vector3(0, -50, 0)))
    peg = far.get_meta("quiver", stand)
    targets = far.get_meta("targets", [])
    body = load("res://combat/bow.glb").instantiate()
    add_child(body)
    paint = _paint("bow", preload("bow.gdshader"))
    _dress(body, paint)
    for mesh: MeshInstance3D in body.find_children("*", "MeshInstance3D", true, false):
        mesh.extra_cull_margin = .8
    wood = _paint("arrow", preload("sword.gdshader"))
    arrow_scene = load("res://combat/arrow.glb")
    quiver = load("res://combat/quiver.glb").instantiate()
    add_child(quiver)
    _dress(quiver, _paint("quiver", preload("sword.gdshader")))
    # The string keeps its length, but for a little give, so how far it is pulled says how much the limbs bend.
    for i in 33:
        var d := lerpf(Feel.BRACE, Feel.FULL, i / 32.)
        bends.append(_solve(d, i / 32.))
    pose = stand

func _paint(name_: String, shader: Shader) -> ShaderMaterial:
    var m := ShaderMaterial.new()
    m.shader = shader
    m.set_shader_parameter("albedo", load("res://combat/%s_albedo.jpg" % name_))
    m.set_shader_parameter("relief", load("res://combat/%s_normal.jpg" % name_))
    return m

func _dress(root: Node3D, m: Material) -> void:
    for mesh: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
        mesh.material_override = m
        mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        mesh.visibility_range_end = 60.

static func _tip(bend: float) -> Vector2:
    return Vector2(STIFF + sin(bend * LIMB) / bend, (1. - cos(bend * LIMB)) / bend)

func _solve(d: float, part: float) -> float:
    var lo := .05
    var hi := 4.
    for i in 40:
        var mid := (lo + hi) * .5
        if _tip(mid).y < Feel.BRACE:
            lo = mid
        else:
            hi = mid
    var half := _tip(lo).x * (1. + .03 * part)
    if part == 0.:
        return lo
    hi = 4.
    for i in 40:
        var mid := (lo + hi) * .5
        var t := _tip(mid)
        if Vector2(t.x, d - t.y).length() > half:
            lo = mid
        else:
            hi = mid
    return lo

func bend_at(d: float) -> float:
    var f := clampf((d - Feel.BRACE) / (Feel.FULL - Feel.BRACE), 0., 1.) * 32.
    var i := mini(int(f), 31)
    return lerpf(bends[i], bends[i + 1], f - i)

func _process(delta: float) -> void:
    if still:
        _keep()
        return
    delta = clampf(delta, .001, .05)
    clock += delta
    twang += delta
    _bow_hands()
    _arrow_hands()
    if state == HELD:
        pose = _bow_in_hand(hand)
        if nocked:
            _draw(delta)
        else:
            _slack()
    elif state == LOOSE:
        pose = fallen.global_transform
        if fallen.forgotten(head.global_position):
            fallen.queue_free()
            fallen = null
            state = STAND
    if state == STAND:
        pose = stand
    elif state == BACK:
        pose = carry.on_back()
    if state != HELD:
        _slack()
    for a: Arrow in arrows.duplicate():
        _move(a, delta)
    _show()

# ------------------------------------------------------------------ taking and putting away

## Is it his, to be found in the book? The quiver goes with it.
func mine() -> bool:
    return not away and (state == HELD or state == BACK or state == BAG)

## Into a chest with the arrows, and out of it again.
func put_away() -> void:
    for i in 2:
        if carry.holds[i] == &"arrow":
            carry.holds[i] = &""
            _forget(_in(i))
    if hand >= 0:
        if nocked:
            _unhook()
            _forget(nocked)
        carry.holds[hand] = &""
        hand = -1
    state = BAG
    away = true
    _show()

func give_back() -> void:
    away = false

## Has he one of his own, wherever it is just now?
func owns() -> bool:
    return away or state in [HELD, BACK, BAG]

## Somebody gives it to him, with the quiver, and it hangs on his back.
func receive() -> void:
    if fallen:
        fallen.queue_free()
        fallen = null
    state = BACK
    noise.play("grab", carry.on_back().origin, 1.)
    _show()

## Onto his back, or into the book.
func hang(on: bool) -> void:
    put_away()
    away = false
    if on:
        state = BACK
    _show()

## Out of the book into a hand.
func hand_over(i: int) -> void:
    if state != HELD:
        _take(i)
        _keep()

func give(i: int) -> void:
    _give(i)
    _keep()

## While the book is open time stands still. What is in a hand stays there, and what is let go of goes into the book.
func _keep() -> void:
    for i in 2:
        if carry.holds[i] == &"arrow" and not carry.closed[i] and carry.seen[i]:
            carry.holds[i] = &""
            _forget(_in(i))
            noise.play("draw_arrow", carry.at(i), .4)
    if state == HELD and not carry.closed[hand] and carry.seen[hand]:
        if nocked:
            _unhook()
            _forget(nocked)
        carry.holds[hand] = &""
        noise.play("grab", carry.at(hand), .5)
        carry.buzz(hand, .3, .04)
        hand = -1
        state = BAG
    if state == HELD:
        pose = _bow_in_hand(hand)
    _slack()
    for a in arrows:
        if a.state == HAND or a.state == NOCKED:
            _move(a, 0.)
    _show()

func _bow_hands() -> void:
    if state == HELD:
        if not carry.closed[hand] and carry.seen[hand]:
            _let_go()
        return
    for i in 2:
        if state == BAG or not carry.seen[i] or carry.holds[i] != &"":
            near[i] = false
            continue
        var can := false
        if state == BACK:
            can = carry.over_shoulder(i)
        else:
            var where := pose if state == STAND else fallen.global_transform
            var p: Vector3 = where.affine_inverse() * carry.at(i)
            can = Vector3(p.x, p.y - clampf(p.y, -.45, .45), p.z - .04).length() < (.17 if state == STAND else .30)
        if can and not near[i]:
            carry.buzz(i, .12, .02)
        near[i] = can
        if can and carry.just[i]:
            _take(i)
            return

func _take(i: int) -> void:
    if fallen:
        fallen.queue_free()
        fallen = null
    state = HELD
    hand = i
    draws = 1. if i == 0 else -1.
    carry.holds[i] = &"bow"
    noise.play("grab", carry.at(i), 1.)
    carry.buzz(i, .35, .05)

func _let_go() -> void:
    var i := hand
    if nocked:
        # The arrow comes off the string and falls.
        var a := nocked
        _unhook()
        nocked = null
        a.state = FALLING
        a.speed = Vector3.ZERO
        a.time = 0.
    carry.holds[i] = &""
    hand = -1
    if carry.over_shoulder(i):
        state = BACK
        noise.play("grab", carry.at(i), .7)
        carry.buzz(i, .32, .04)
        return
    if pose.origin.distance_to(stand.origin) < .5:
        state = STAND
        noise.play("knock", pose.origin, .4)
        return
    state = LOOSE
    fallen = Loose.let_go(self, [[Vector3(.035, .5, .04), Vector3.ZERO], [Vector3(.03, .4, .04), Vector3(0, .45, .06)], [Vector3(.03, .4, .04), Vector3(0, -.45, .06)]],
        pose, Vector3.ZERO, pose.basis * Vector3(1.4, 0, .9), noise)

func _arrow_hands() -> void:
    for i in 2:
        if carry.holds[i] == &"arrow":
            var a := _in(i)
            if not carry.closed[i] and carry.seen[i]:
                carry.holds[i] = &""
                if a == nocked:
                    _loose()
                elif carry.over_shoulder(i) and state != STAND:
                    noise.play("draw_arrow", carry.at(i), .4)
                    _forget(a)
                else:
                    a.state = FALLING
                    a.hand = -1
                    a.time = 0.
                    a.speed = Vector3.DOWN * .2
            elif a.state == HAND and state == HELD and not nocked:
                if carry.at(i).distance_to(pose * Vector3(0, OVER, Feel.BRACE)) < Feel.NOCKS:
                    a.state = NOCKED
                    nocked = a
                    click = 0
                    held_for = 0.
                    noise.play("nock", carry.at(i), .8)
                    carry.buzz(i, .35, .035)
            continue
        if not carry.just[i] or carry.holds[i] != &"" or not carry.seen[i]:
            continue
        # One that was left on the string.
        if nocked and nocked.hand < 0 and state == HELD and carry.at(i).distance_to(pose * string_at) < Feel.NOCKS:
            nocked.hand = i
            carry.holds[i] = &"arrow"
            carry.buzz(i, .35, .035)
            continue
        if state == HELD and carry.over_shoulder(i):
            _give(i)
            continue
        var a := _nearest(carry.at(i))
        if a:
            if a.state == STUCK:
                noise.play("draw_arrow", carry.at(i), .7)
            a.node.reparent(self)
            a.state = HAND
            a.hand = i
            a.shiver = 0.
            carry.holds[i] = &"arrow"
            carry.buzz(i, .3, .04)

func _in(i: int) -> Arrow:
    for a in arrows:
        if a.hand == i and (a.state == HAND or a.state == NOCKED):
            return a
    return null

func _room_for_one() -> void:
    if arrows.size() >= MOST:
        for a in arrows:
            if a.state == STUCK or a.state == FALLING:
                _forget(a)
                break

func _give(i: int) -> void:
    _room_for_one()
    var a := Arrow.new()
    a.node = arrow_scene.instantiate()
    add_child(a.node)
    _dress(a.node, wood)
    a.hand = i
    arrows.append(a)
    carry.holds[i] = &"arrow"
    noise.play("draw_arrow", carry.at(i), .8)
    carry.buzz(i, .25, .03)

func _forget(a: Arrow) -> void:
    if a == nocked:
        nocked = null
    a.node.queue_free()
    arrows.erase(a)

func _nearest(p: Vector3) -> Arrow:
    var best: Arrow
    var least := .20
    for a in arrows:
        if a.state != STUCK and a.state != FALLING:
            continue
        var back := a.node.global_position
        var q := Geometry3D.get_closest_point_to_segment(p, back, back - a.node.global_basis.z * Feel.ARROW)
        if q.distance_to(p) < least:
            least = q.distance_to(p)
            best = a
    return best

# ------------------------------------------------------------------ in the hands

func _ahead(i: int) -> Vector3:
    return -(controllers[i].global_basis.orthonormalized() * (hands.grip_to_forward[i] as Basis)).z

## The bow stands up out of the fist and looks where the hand points.
func _bow_in_hand(i: int) -> Transform3D:
    var z := -_ahead(i)
    var y := -controllers[i].global_basis.orthonormalized().z
    y = (y - z * y.dot(z)).normalized()
    return Transform3D(Basis(y.cross(z), y, z), controllers[i].global_position)

func _slack() -> void:
    drawn = 0.
    # It trembles for a moment after a shot.
    string_at = Vector3(0, 0, Feel.BRACE + .030 * cos(clock * 95.) * exp(-twang / .07))
    if nocked:
        string_at = Vector3(BESIDE * _side(), OVER, Feel.BRACE)

func _side() -> float:
    return -1. if hand == 0 else 1.

## Both hands on it: the bow turns to face away from the string hand, and the string goes where that hand is.
func _draw(delta: float) -> void:
    if nocked.hand < 0:
        _slack()
        return
    var i := nocked.hand
    var hook: Vector3 = carry.at(i)
    var up := pose.basis.y
    var way := (pose.origin + up * OVER - hook).normalized()
    var frame := pose.basis
    for n in 3:
        var y := (up - way * up.dot(way)).normalized()
        frame = Basis(y.cross(-way), y, -way)
        way = (pose.origin + y * OVER + frame.x * BESIDE * _side() - hook).normalized()
    var far := (pose.origin - hook).dot(way)
    drawn = clampf((far - Feel.BRACE) / (Feel.FULL - Feel.BRACE), 0., 1.)
    var on := smoothstep(0., .16, drawn)
    frame = Basis(pose.basis.get_rotation_quaternion().slerp(frame.get_rotation_quaternion(), on))
    # Nobody holds a bow still at first. It turns about the string hand, so that what is seen is what is shot.
    var shake := _unsteady(delta)
    if shake != Vector2.ZERO:
        var turn := Basis(frame.y, shake.x) * Basis(frame.x, shake.y)
        pose.origin = hook + turn * (pose.origin - hook)
        frame = turn * frame
    pose = Transform3D(frame, pose.origin)
    string_at = Vector3(BESIDE * _side(), OVER, lerpf(Feel.BRACE, Feel.FULL, drawn))
    if controllers[i].get_float(&"grip") > .8 or aimed == Vector3.ZERO:
        aimed = -frame.z
    # What the fingers feel.
    var now := floori(drawn * Feel.CLICKS + .0001)
    if now > click:
        carry.buzz(i, .5 if now == Feel.CLICKS else .18, .045 if now == Feel.CLICKS else .02)
        carry.buzz(hand, .25 if now == Feel.CLICKS else .08, .03)
    click = now
    var moved := absf(drawn - creaked)
    hum -= delta
    if hum < 0. and drawn > .04 and moved > .006:
        hum = .05
        carry.buzz(i, .03 + .16 * drawn * drawn, .05)
        carry.buzz(hand, .02 + .08 * drawn * drawn, .05)
    if moved > .13:
        if drawn > creaked:
            noise.play("creak", pose.origin, .12 + .4 * drawn, .9 + .25 * drawn)
        creaked = drawn

## How far the aim has wandered now, to the side and up, in radians.
func _unsteady(delta: float) -> Vector2:
    if drawn < .12:
        held_for = 0.
        return Vector2.ZERO
    held_for = held_for + delta if drawn > .7 else maxf(held_for - delta * 3., 0.)
    var much := deg_to_rad(lerpf(Feel.WANDER[0], Feel.WANDER[1], skill)) * pow(drawn, 1.2)
    var settles := lerpf(Feel.SETTLES[0], Feel.SETTLES[1], skill)
    var tires := lerpf(Feel.TIRES[0], Feel.TIRES[1], skill)
    var tired := maxf(held_for - tires, 0.)
    much *= lerpf(1., Feel.STEADY, smoothstep(0., settles, held_for)) + minf(tired * .55, 2.2)
    var drift := Vector2(sin(clock * 1.73) * .6 + sin(clock * 2.91 + 1.3) * .4, sin(clock * 1.41 + .7) * .55 + sin(clock * 3.37 + 2.1) * .45)
    var quiver_ := Vector2(sin(clock * 52.), sin(clock * 61. + 1.)) * (.05 + .22 * minf(tired, 1.5))
    return (drift + quiver_) * much

func _unhook() -> void:
    if nocked and nocked.hand >= 0:
        carry.holds[nocked.hand] = &""
        nocked.hand = -1

func _loose() -> void:
    theirs = false
    var a := nocked
    var i := a.hand
    a.hand = -1
    var pulled := drawn * (Feel.FULL - Feel.BRACE)
    if pulled < Feel.LEAST or state != HELD:
        return # it stays on the string
    nocked = null
    a.state = FLYING
    a.time = 0.
    a.from = pose * string_at
    a.speed = aimed * lerpf(Feel.SLOWEST, Feel.FASTEST, drawn)
    a.node.global_transform = Transform3D(Basis.looking_at(aimed), a.from)
    if drawn > .6:
        _learn(Feel.LEARN_SHOT)
    noise.play("loose", pose.origin, .45 + .55 * drawn, .94 + .1 * drawn)
    noise.play("fly", pose.origin + aimed * 1.5, .25 + .5 * drawn)
    carry.buzz(i, .65, .055)
    carry.buzz(hand, .4 + .4 * drawn, .06)
    twang = 0.
    aimed = Vector3.ZERO
    creaked = 0.

## Somebody else lets one go.
func shoot(by: Node3D, from: Vector3, way: Vector3, fast: float) -> void:
    _room_for_one()
    var a := Arrow.new()
    a.node = arrow_scene.instantiate()
    add_child(a.node)
    _dress(a.node, wood)
    a.by = by
    a.state = FLYING
    a.from = from
    a.speed = way * fast
    a.node.global_transform = Transform3D(Basis.looking_at(way), from)
    arrows.append(a)
    noise.play("loose", from, .95, .92)
    noise.play("fly", from + way * 1.5, .6)

func _learn(much: float) -> void:
    if theirs:
        return
    skill += (1. - skill) * much

# ------------------------------------------------------------------ in the air, and in what it hits

func _move(a: Arrow, delta: float) -> void:
    match a.state:
        HAND:
            # Between thumb and finger, wherever the hand is.
            var grip: Dictionary = combat.GRIPS["left" if a.hand == 0 else "right"].arrow
            hands.grasp[a.hand] = grip.bends
            a.node.global_transform = hands.hands[a.hand].global_transform * (grip.lies as Transform3D)
            return
        NOCKED:
            # The odd feather looks away from the bow.
            a.node.global_transform = Transform3D(pose.basis * Basis(Vector3.BACK, PI if hand == 0 else 0.), pose * string_at)
            return
    a.time += delta
    if a.time > LIFE or not is_instance_valid(a.node):
        _forget(a)
        return
    if a.state == STUCK:
        if a.shiver > 0.:
            a.shiver -= delta
            var bent := sin(a.time * 75.) * .035 * maxf(a.shiver, 0.) / .35
            # It shivers about its point.
            var tip := a.rests * Vector3(0, 0, -Feel.ARROW)
            var turn := Transform3D(Basis(a.rests.basis.x.normalized(), bent), Vector3.ZERO)
            a.node.transform = Transform3D(Basis.IDENTITY, tip) * turn * Transform3D(Basis.IDENTITY, -tip) * a.rests
        return
    if a.state == FALLING:
        _fall(a, delta)
        return
    var steps := maxi(1, ceili(delta * 90.))
    for n in steps:
        if a.state == FLYING:
            _fly(a, delta / steps)

func _fly(a: Arrow, h: float) -> void:
    var x := a.node.global_transform
    var tip := x * Vector3(0, 0, -Feel.ARROW)
    a.speed += (Vector3.DOWN * 9.81 - a.speed * a.speed.length() * Feel.DRAG) * h
    var way := a.speed.normalized()
    x.origin += a.speed * h
    x.basis = Basis.looking_at(way) if absf(way.y) < .995 else x.basis
    var to := x * Vector3(0, 0, -Feel.ARROW)
    theirs = a.by != null
    if theirs and _at_you(a, tip, to, way):
        return
    # Straw first: the butts are discs, and what holds them up is mostly air.
    var best := 2.
    var straw := false
    for t: Transform3D in targets:
        if t.origin.distance_squared_to(tip) > 100. and t.origin.distance_squared_to(to) > 100.:
            continue
        var n := (t.basis * Vector3(0, .1395, .9902)).normalized()
        var middle := t * Vector3(0, 1.08, 0) + n * .13
        var down := (tip - middle).dot(n)
        var after := (to - middle).dot(n)
        if down > 0. and after <= 0.:
            var k := down / (down - after)
            if k < best and (tip.lerp(to, k) - middle).length() < .60:
                best = k
                straw = true
    var limb := []
    var beast: Node3D
    var him: Node3D
    for who: Node3D in get_tree().get_nodes_in_group(&"fighters") + get_tree().get_nodes_in_group(&"folk"):
        if who == a.by or not who.visible:
            continue
        if who.global_position.distance_squared_to(tip) > 9. and who.global_position.distance_squared_to(to) > 9.:
            continue
        for part: Array in who.body():
            var c := Geometry3D.get_closest_points_between_segments(tip, to, part[1], part[2])
            if c[0].distance_to(c[1]) < part[3] + .004:
                var k := (c[0] - tip).length() / maxf((to - tip).length(), .001)
                if k < best:
                    best = k
                    straw = false
                    limb = part
                    him = who
    for b: Node3D in get_tree().get_nodes_in_group(&"beast"):
        if not b.settled or b.global_position.distance_squared_to(tip) > 9. and b.global_position.distance_squared_to(to) > 9.:
            continue
        for part: Array in b.body():
            var c := Geometry3D.get_closest_points_between_segments(tip, to, part[1], part[2])
            if c[0].distance_to(c[1]) < part[3] + .004:
                var k := (c[0] - tip).length() / maxf((to - tip).length(), .001)
                if k < best:
                    best = k
                    straw = false
                    limb = part
                    beast = b
    var found := _solid(tip, to)
    if not found.is_empty():
        var k: float = (found.position - tip).length() / maxf((to - tip).length(), .001)
        if k < best:
            best = k
            straw = false
            limb = []
            beast = null
    if best > 1.:
        a.node.global_transform = x
        if to.y < head.global_position.y - 150.:
            _forget(a)
        return
    var where := tip.lerp(to, best)
    var fast := a.speed.length()
    var far := where.distance_to(a.from)
    if not limb or beast:
        get_tree().call_group(&"wild", &"startle", where, 9.)
    if straw:
        _stick(a, where, way, .15, self)
        noise.play("stick", where, clampf(fast / 45., .3, 1.))
        _learn(Feel.LEARN_HIT + Feel.LEARN_FAR * far)
        hit.emit("target", far)
    elif beast:
        beast.shot(limb, where, way, fast)
        noise.play("thump", where, .9, .85)
        _learn(Feel.LEARN_HIT + Feel.LEARN_FAR * far)
        hit.emit("beast's " + limb[0], far)
        _stick(a, where, way, minf(limb[3] * 1.5, .24), _on(beast.skeleton, limb[4]))
    elif limb:
        _into_him(a, him, limb, where, way, fast, far)
        get_tree().call_group(&"wild", &"startle", where, 3.)
    elif found.collider is AnimatableBody3D:
        noise.play("thump", where, .7)
        _bounce(a, where, way, found.normal)
        hit.emit("person", far)
    else:
        var part: Object = found.collider.shape_owner_get_owner(found.collider.shape_find_owner(found.shape)) if found.shape >= 0 else null
        var land := part is Node and (part as Node).name == &"Land"
        var steep := absf(way.dot(found.normal))
        if steep < (.10 if land else .30) or fast < 11.:
            noise.play("clatter", where, clampf(fast / 40., .2, .9))
            _bounce(a, where, way * fast * .02 + way, found.normal)
        else:
            var dummy: bool = combat._straw(where)
            _stick(a, where, way, .13 if dummy else (.12 if land else .045), self)
            noise.play("stick" if dummy else ("earth" if land else "wood"), where, clampf(fast / 45., .25, 1.))
            if not land:
                a.shiver = .35
            if dummy:
                _learn(Feel.LEARN_HIT + Feel.LEARN_FAR * far)
            hit.emit("dummy" if dummy else ("land" if land else "wood"), far)

## Does it meet the player between these two points, or the shield he holds up?
func _at_you(a: Arrow, tip: Vector3, to: Vector3, way: Vector3) -> bool:
    var eyes := head.global_position
    if eyes.distance_squared_to(to) > 16.:
        return false
    var board: Node3D = combat.shield
    var stops := 2.
    if board.held():
        var inside: Transform3D = board.pose.affine_inverse()
        var p := inside * tip
        var q := inside * to
        if p.z < -.03 and q.z >= -.03:
            var k := (-.03 - p.z) / (q.z - p.z)
            var at := p.lerp(q, k)
            if Vector2(at.x, at.y).length() < board.WIDE:
                stops = k
    var feet: float = board.player.global_position.y
    var best := 2.
    var much := 0.
    var back := eyes + head.global_basis.z * .05
    for part: Array in [[eyes, eyes + Vector3.DOWN * .12, .11, Life.HEAD], [back + Vector3.DOWN * .30, back + Vector3.DOWN * .80, .18, Life.BODY], [back + Vector3.DOWN * .80, Vector3(back.x, feet + .1, back.z), .13, Life.LIMB]]:
        var c := Geometry3D.get_closest_points_between_segments(tip, to, part[0], part[1])
        var k := (c[0] - tip).length() / maxf((to - tip).length(), .001)
        if c[0].distance_to(c[1]) < part[2] and k < best:
            best = k
            much = part[3]
    if stops < 1. and stops <= best:
        var where := tip.lerp(to, stops)
        board.gives += board.pose.basis.z * 2.4
        board.rang = 0.
        _stick(a, where, way, .07, board.body)
        a.shiver = .35
        a.time = LIFE - 90.
        noise.play("wood", where, 1., .85)
        noise.play("clack", where, .7, .62)
        carry.buzz(board.hand, .9, .10)
        combat.met.emit("arrow on shield", a.speed.length())
        return true
    if best <= 1.:
        get_tree().call_group(&"life", &"hit", much, a.from, &"head" if much == Life.HEAD else &"body")
        _forget(a)
        return true
    if not a.heard:
        var near := Geometry3D.get_closest_point_to_segment(eyes, tip, to)
        if near.distance_to(eyes) < 1.3 and (to - eyes).dot(way) > 0.:
            a.heard = true
            noise.play("fly", near, 1., 1.15)
    return false

## The first solid thing between two points. The box round a butt is not one: only its straw is.
func _solid(from: Vector3, to: Vector3) -> Dictionary:
    var space := get_world_3d().direct_space_state
    var way := (to - from).normalized()
    var start := from
    var bodies: Array[RID] = combat.bodies()
    if theirs:
        bodies.append(combat.shield.player.get_rid()) # he has been asked already, limb by limb
    else:
        for his: Node3D in get_tree().get_nodes_in_group(&"ridden"):
            bodies.append(his.solid.get_rid()) # not the neck of the horse that you sit on
    for n in 6:
        var ray := PhysicsRayQueryParameters3D.create(start, to, 1)
        ray.exclude = bodies
        var got := space.intersect_ray(ray)
        if got.is_empty():
            return got
        var butt := false
        for t: Transform3D in targets:
            var p: Vector3 = t.affine_inverse() * got.position
            butt = butt or (absf(p.x) < .62 and p.y > .03 and p.y < 1.62 and absf(p.z) < .32)
        if not butt:
            return got
        start = got.position + way * .01
        if (to - start).dot(way) <= 0.:
            return {}
    return {}

func _stick(a: Arrow, where: Vector3, way: Vector3, deep: float, on: Node3D) -> void:
    a.state = STUCK
    a.time = 0.
    a.speed = Vector3.ZERO
    if a.node.get_parent() != on:
        a.node.reparent(on)
    var b := Basis.looking_at(way) if absf(way.y) < .995 else a.node.global_basis.orthonormalized()
    a.node.global_transform = Transform3D(b, where - way * (Feel.ARROW - deep))
    a.rests = a.node.transform

func _bounce(a: Arrow, where: Vector3, way: Vector3, n: Vector3) -> void:
    a.state = FALLING
    a.time = 0.
    a.node.global_position = where - way.normalized() * Feel.ARROW + n * .03
    a.speed = way.bounce(n).normalized() * 1.6 + Vector3.UP * .8
    a.spin = Vector3(randfn(0., 5.), randfn(0., 5.), 0)

## Where an arrow hangs that goes along with a bone.
func _on(bones: Skeleton3D, bone: String) -> Node3D:
    var named := "Arrows_" + bone.replace(".", "_")
    var on: BoneAttachment3D = bones.get_node_or_null(named)
    if not on:
        on = BoneAttachment3D.new()
        on.name = named
        bones.add_child(on)
        on.bone_name = bone
    return on

func _into_him(a: Arrow, him: Node3D, limb: Array, where: Vector3, way: Vector3, fast: float, far: float) -> void:
    if him.has_method("shot"):
        him.shot(limb[0], way, fast)
    else:
        him.hurt(limb[0], way, clampf(fast * .2, 3.7, 9.))
    noise.play("thump", where, .9)
    _learn(Feel.LEARN_HIT + Feel.LEARN_FAR * far)
    hit.emit("his " + limb[0], far)
    if limb[0] == "head" and not him.has_method("shot"):
        # Off the coif it goes.
        _bounce(a, where, way, -way)
        return
    var bones: Dictionary = {"head": "head", "chest": "spine_03", "shoulder": "spine_03", "arm": "lowerarm_", "leg": "thigh_"}
    var bone: String = bones[limb[0]]
    if bone.ends_with("_"):
        bone += "l" if where.distance_to(him.skeleton.global_transform * him.skeleton.get_bone_global_pose(him.skeleton.find_bone(bone + "l")).origin) \
            < where.distance_to(him.skeleton.global_transform * him.skeleton.get_bone_global_pose(him.skeleton.find_bone(bone + "r")).origin) else "r"
    _stick(a, where, way, .07 if not him.has_method("shot") else .15, _on(him.skeleton, bone))
    # They do not stay in him for ever.
    a.time = LIFE - (25. if not him.has_method("shot") else 120.)

func _fall(a: Arrow, h: float) -> void:
    var x := a.node.global_transform
    if a.speed == Vector3.ZERO and a.spin == Vector3.ZERO and a.time > .3:
        return
    a.speed.y -= 9.81 * h
    var middle := x * Vector3(0, 0, -.45)
    var next := middle + a.speed * h
    var angle := a.spin.length() * h
    if angle > 1e-5:
        x.basis = Basis(a.spin.normalized(), angle) * x.basis
    var ray := PhysicsRayQueryParameters3D.create(middle + Vector3.UP * .02, next + Vector3.DOWN * .02, 1)
    var got := get_world_3d().direct_space_state.intersect_ray(ray)
    if not got.is_empty():
        # Lie flat where it landed.
        var n: Vector3 = got.normal
        var way := -x.basis.z
        way -= n * way.dot(n)
        if way.length() < .05:
            way = n.cross(Vector3.RIGHT)
        x.basis = Basis.looking_at(way.normalized(), n)
        next = got.position + n * .012
        if a.speed.length() > 1.5:
            noise.play("clatter", next, .35)
        a.speed = Vector3.ZERO
        a.spin = Vector3.ZERO
        a.time = maxf(a.time, .31)
    x.origin = next - x.basis * Vector3(0, 0, -.45)
    a.node.global_transform = x

# ------------------------------------------------------------------ what is seen

func _show() -> void:
    body.visible = state != BAG
    body.global_transform = pose
    paint.set_shader_parameter("nock", string_at)
    paint.set_shader_parameter("curve", bend_at(string_at.z))
    var light: Vector3 = world.light_at(pose.origin)
    light = light if light.y > 0. else Vector2.ONE
    paint.set_shader_parameter("shade", light)
    wood.set_shader_parameter("shade", light)
    quiver.global_transform = peg if state == STAND else carry.quiver(draws)
    if state != HELD:
        return
    # Hands on the grip, on the string, and round an arrow.
    var b := pose.basis
    var knuckles := Basis(-b.z, b.y, b.x)
    combat.hold(hand, "bow", Transform3D(knuckles, pose.origin))
    if nocked and nocked.hand >= 0:
        combat.hold(nocked.hand, "string", Transform3D(knuckles, pose * string_at))
