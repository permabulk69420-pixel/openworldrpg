extends Node3D
## The practice sword that the player takes from the rack, and what happens when it meets the swordmaster, his sword or
## anything else. Everything here moves once a frame, after the hands and the swordmaster have said what they want, in
## steps small enough that a fast blade cannot pass through another.

const Feel := preload("feel.gd")
const Blade := preload("blade.gd")
const Person := preload("res://people/swordmaster.gd")
const STEP := .05 # how far a tip may go in one step
const MOST := 14
const HILT := -.15 # your blade stops his from here up: the hilt counts too
const FEELERS := [.22, .42, .60, .76, .885] # where along the blade walls and fences are felt for

enum {RACK, HELD, LOOSE}

@export var world: Node3D
@export var hands: Node3D
@export var head: Node3D
@export var people: Node3D

var controllers: Array[XRController3D]
var sword := Blade.new()
var body: Node3D
var state := RACK
var rack := Transform3D.IDENTITY
var main := -1 # the hand that has it, and
var second := -1 # the other one, if it has it too
var seat: Array[float] = [0., 0.] # where along the grip each hand is
var grasp: Array[Transform3D] = [Transform3D.IDENTITY, Transform3D.IDENTITY] # how a hand lies on a grip
var fingers: Array[Dictionary] = [{}, {}]
var squeezed: Array[bool] = [false, false]
var near: Array[bool] = [false, false]
var fallen: RigidBody3D
var fallen_for := 0.
var master: Person
var side := Vector3.ZERO # which side of his blade yours is on
var apart := 1. # seconds since they last touched
var clear := {} # when a blade was last on him, and on you, and how hard
var felt := PackedVector3Array()
var hissed := 0.
var knocked := 1.
var paint: ShaderMaterial
var flash: MeshInstance3D
var hurt := 0.
var voices: Array[AudioStreamPlayer3D] = []
var sounds := {}
signal met(what: String, fast: float)

func _ready() -> void:
    process_priority = 10
    controllers = hands.controllers
    for i in 2:
        _learn_grasp(i)
    rack = world.far.get_meta("sword") if world.far.has_meta("sword") else Transform3D(Basis.IDENTITY, Vector3(0, -50, 0))
    body = load("res://combat/sword.glb").instantiate()
    add_child(body)
    paint = ShaderMaterial.new()
    paint.shader = preload("sword.gdshader")
    paint.set_shader_parameter("albedo", load("res://combat/sword_albedo.jpg"))
    paint.set_shader_parameter("relief", load("res://combat/sword_normal.jpg"))
    for mesh: MeshInstance3D in body.find_children("*", "MeshInstance3D", true, false):
        mesh.material_override = paint
        mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        mesh.visibility_range_end = 60.
    for kind: String in {"clack": 6, "knock": 4, "thump": 4, "straw": 4, "struck": 3, "swish": 4, "drop": 2}:
        var n: int = {"clack": 6, "knock": 4, "thump": 4, "straw": 4, "struck": 3, "swish": 4, "drop": 2}[kind]
        sounds[kind] = range(n).map(func(i: int): return load("res://combat/sound/%s_%d.wav" % [kind, i]))
    sounds["grab"] = [load("res://combat/sound/grab.wav")]
    for i in 8:
        var v := AudioStreamPlayer3D.new()
        v.unit_size = 3.
        v.max_distance = 60.
        v.attenuation_filter_cutoff_hz = 20500.
        add_child(v)
        voices.append(v)
    flash = MeshInstance3D.new()
    var quad := QuadMesh.new()
    quad.size = Vector2(1.6, 1.6)
    flash.mesh = quad
    var red := ShaderMaterial.new()
    red.shader = preload("hurt.gdshader")
    flash.material_override = red
    flash.position.z = -.3
    flash.visible = false
    head.add_child(flash)
    sword.place(rack)
    _show()

## Find how a closed hand lies round a grip: the line through the middle of its curled fingers.
func _learn_grasp(i: int) -> void:
    var hand: Node3D = hands.hands[i]
    var s: Skeleton3D = hand.skeleton
    var bend := {}
    for j in hand.joints:
        bend[j.key] = .80 if j.finger != 1 else .72
    hand.pose(Vector3.ONE, 1., Transform3D.IDENTITY, bend, 1.)
    fingers[i] = bend
    var inside := hand.global_transform.affine_inverse() * s.global_transform
    var tag := "b_%s_" % ("l" if i == 0 else "r")
    var middle := func(finger: String) -> Vector3:
        var sum := Vector3.ZERO
        for n in 3:
            sum += (inside * s.get_bone_global_pose(s.find_bone(tag + finger + str(n + 1)))).origin
        return sum / 3.
    var first: Vector3 = middle.call("index")
    var last: Vector3 = middle.call("pinky")
    var knuckle: Vector3 = (inside * s.get_bone_global_pose(s.find_bone(tag + "middle1"))).origin
    var wrist: Vector3 = (inside * s.get_bone_global_pose(s.find_bone(tag + "hand"))).origin
    var y := (first - last).normalized()
    var centre := (first + last) * .5
    # The edge looks the way the knuckles do.
    var x := knuckle - wrist
    x = (x - y * x.dot(y)).normalized()
    grasp[i] = Transform3D(Basis(x, y, x.cross(y)), centre)

func _find_master() -> void:
    for p in people.get_children():
        if p is Person:
            master = p
            master.swung.connect(func(): _play("swish", master.sword.point(.6), .8, 2.))
            if world.far.has_meta("ring"):
                var r: Vector4 = world.far.get_meta("ring")
                master.ring = Vector3(r.x, r.y, r.z)
                master.ring_wide = r.w - .75

func _process(delta: float) -> void:
    if not master:
        _find_master()
    delta = clampf(delta, .001, .05)
    _hands(delta)
    apart += delta
    knocked += delta
    for k: String in clear:
        clear[k] += Vector2(delta, 0.)
    var foe := master if master and master.armed() else null
    if state == HELD:
        sword.aim(_wanted())
        # Pulled too far from the hand, by a wall or by going somewhere fast.
        if sword.at.distance_to(sword.goal.origin) > .55:
            sword.place(sword.goal)
            felt.clear()
    if state == HELD or foe:
        _steps(delta, foe)
    if state == HELD:
        _walls()
        _hiss(delta)
    if master and master.fighting():
        master.follow_sword()
    if master:
        master.foe = sword if state == HELD else null
    _show()
    hurt = move_toward(hurt, 0., delta * 2.6)
    flash.visible = hurt > .01
    if flash.visible:
        (flash.material_override as ShaderMaterial).set_shader_parameter("much", hurt)

# ------------------------------------------------------------------ in the hand

func _grip_of(i: int) -> float:
    return controllers[i].get_float(&"grip")

## Where a hand would like the sword to be.
func _in_hand(i: int) -> Transform3D:
    var grip: Basis = controllers[i].global_basis.orthonormalized()
    var fist := -grip.z
    var ahead: Vector3 = -(controllers[i].global_basis.orthonormalized() * (hands.grip_to_forward[i] as Basis)).z
    var y := fist
    var lean := fist.cross(ahead)
    if lean.length() > .01:
        y = fist.rotated(lean.normalized(), Feel.TILT)
    # The edge follows the knuckles, whichever way the fist is turned.
    var x := ahead - y * ahead.dot(y)
    x = x.normalized()
    return Transform3D(Basis(x, y, x.cross(y)), controllers[i].global_position - y * seat[i])

func _wanted() -> Transform3D:
    var t := _in_hand(main)
    if second < 0:
        return t
    # Two hands: they share the direction, and the line between them counts as well.
    var o := _in_hand(second)
    var y := (t.basis.y * .65 + o.basis.y * .35).normalized()
    var line := controllers[main].global_position - controllers[second].global_position
    if seat[main] < seat[second]:
        line = -line
    if line.length() > .07 and line.normalized().dot(y) > .3:
        y = y.slerp(line.normalized(), .45)
    var x := t.basis.x
    x = (x - y * x.dot(y)).normalized()
    return Transform3D(Basis(x, y, x.cross(y)), controllers[main].global_position - y * seat[main])

func _hands(_delta: float) -> void:
    for i in 2:
        var grip := _grip_of(i)
        var closed := grip > (.35 if squeezed[i] else .6)
        var just := closed and not squeezed[i]
        squeezed[i] = closed
        var seen: bool = hands.hands[i].visible
        if state == HELD and i == main:
            if not closed and seen:
                if second >= 0:
                    main = second
                    second = -1
                    _hold_harder()
                else:
                    _drop()
            continue
        if state == HELD and i == second:
            if not closed and seen:
                second = -1
                _hold_harder()
            continue
        if not seen:
            continue
        var where := sword.pose() if state != LOOSE else fallen.global_transform
        var in_reach := Vector3(where.affine_inverse() * controllers[i].global_position)
        var y := clampf(in_reach.y, -.19, .03)
        var gap := in_reach.distance_to(Vector3(0, y, 0))
        var reach: float = Feel.SECOND if state == HELD else (Feel.REACH if state == RACK else .30)
        var can := gap < reach
        if can and not near[i] and state != HELD:
            _buzz(i, .12, .02)
        near[i] = can
        if can and just:
            if state == HELD:
                second = i
                # It has to leave room for the first hand.
                seat[i] = -.115 if seat[main] > -.06 else .0
            else:
                _take(i)
            _hold_harder()
    # The hand that has all of it slides back to its place.
    if state == HELD and second < 0:
        seat[main] = lerpf(seat[main], 0., .08)

func _take(i: int) -> void:
    if state == LOOSE:
        sword.place(fallen.global_transform)
        fallen.queue_free()
        fallen = null
    main = i
    second = -1
    seat[i] = 0.
    state = HELD
    felt.clear()
    var from := sword.pose()
    sword.place(_in_hand(i))
    # It comes to the hand from where it was.
    sword.at = from.origin
    sword.turn = from.basis.get_rotation_quaternion()
    _play("grab", from.origin, 1.)
    _buzz(i, .35, .05)

func _hold_harder() -> void:
    sword.wrist = Feel.WRIST_TWO if second >= 0 else Feel.WRIST_ONE
    sword.heft = Feel.STEADY_TWO if second >= 0 else 1.

func _drop() -> void:
    main = -1
    second = -1
    # Let go of it by the rack and it is back in its place.
    if sword.at.distance_to(rack.origin) < .45:
        state = RACK
        sword.place(rack)
        _play("knock", rack.origin, .5)
        return
    state = LOOSE
    fallen_for = 0.
    fallen = RigidBody3D.new()
    fallen.collision_layer = 0
    fallen.collision_mask = 1
    fallen.mass = 1.3
    fallen.continuous_cd = true
    for part: Array in [[Vector3(.05, .85, .03), .46], [Vector3(.21, .03, .03), .064], [Vector3(.036, .22, .036), -.10]]:
        var shape := CollisionShape3D.new()
        var box := BoxShape3D.new()
        box.size = part[0]
        shape.shape = box
        shape.position.y = part[1]
        fallen.add_child(shape)
    fallen.contact_monitor = true
    fallen.max_contacts_reported = 2
    fallen.body_entered.connect(func(_b: Node): if fallen and fallen.linear_velocity.length() > .5: _play("drop", fallen.global_position, clampf(fallen.linear_velocity.length() * .3, .2, 1.)))
    add_child(fallen)
    fallen.global_transform = sword.pose()
    fallen.linear_velocity = sword.speed.limit_length(9.)
    fallen.angular_velocity = sword.spin.limit_length(14.)

func _show() -> void:
    if state == LOOSE:
        fallen_for += get_process_delta_time()
        body.global_transform = fallen.global_transform
        # Left lying, it is put back.
        if fallen_for > 25. or fallen.global_position.distance_to(head.global_position) > 14.:
            fallen.queue_free()
            fallen = null
            state = RACK
            sword.place(rack)
    if state != LOOSE:
        body.global_transform = sword.pose()
    var light: Vector2 = world.light_at(body.global_position)
    paint.set_shader_parameter("shade", light if light.y > 0. else Vector2(1., 1.))
    for i in 2:
        var has := state == HELD and (i == main or i == second)
        hands.grasp[i] = fingers[i] if has else {}
        if has:
            hands.hands[i].global_transform = sword.pose() * Transform3D(Basis.IDENTITY, Vector3.UP * seat[i]) * _lies(i)

## The hand's place on a grip. The left hand comes from the other side.
func _lies(i: int) -> Transform3D:
    return grasp[i].affine_inverse()

# ------------------------------------------------------------------ meeting things

func _steps(delta: float, foe: Person) -> void:
    var mine := state == HELD
    var close := foe != null and (not mine or sword.at.distance_to(foe.sword.at) < 2.6)
    var fast := 0.
    if mine:
        fast = maxf(sword.spin.length() * Blade.TIP + sword.speed.length(), (sword.goal.origin - sword.was.origin).length() / delta)
    if foe:
        fast += foe.sword.spin.length() * Blade.TIP + foe.sword.speed.length()
    var n := clampi(ceili(fast * delta / STEP), 2, MOST) if close else 2
    var h := delta / n
    var his: Array = foe.body() if foe and close and mine else []
    var eyes := head.global_position
    var down := eyes - head.global_basis.z * -.05
    var yours: Array = [["head", eyes, eyes + Vector3.DOWN * .12, .11], ["chest", down + Vector3.DOWN * .34, down + Vector3.DOWN * .85, .17]] if foe and close else []
    for i in n:
        var part := (i + 1.) / n
        if mine:
            sword.step(part, h, delta)
        if foe:
            foe.sword.step(part, h, delta)
        if not close:
            continue
        if mine:
            _blades(foe)
            for limb: Array in his:
                _land(sword, limb, foe)
        for limb: Array in yours:
            _land(foe.sword, limb, null)

## Your blade against his.
func _blades(foe: Person) -> void:
    var a := sword
    var b := foe.sword
    var c := Geometry3D.get_closest_points_between_segments(a.point(HILT), a.point(Blade.TIP), b.point(Blade.HEEL), b.point(Blade.TIP))
    var gap := c[0] - c[1]
    var far := gap.length()
    var ya := (c[0] - a.at).dot(a.along)
    var yb := (c[1] - b.at).dot(b.along)
    var crossing := ya > HILT + .004 and ya < Blade.TIP - .004 and yb > Blade.HEEL + .004 and yb < Blade.TIP - .004
    var n: Vector3
    var deep: float
    if crossing and side != Vector3.ZERO and gap.dot(side) < 0.:
        # It has gone through since the last step: put it back on the side it came from.
        n = -gap / far if far > 1e-5 else side
        deep = Feel.THICK + far
    else:
        n = gap / far if far > 1e-5 else (side if side != Vector3.ZERO else Vector3.UP)
        deep = Feel.THICK - far
        side = n if crossing else Vector3.ZERO
    if deep <= 0.:
        return
    var va := a.speed_at(c[0])
    var vb := b.speed_at(c[1])
    var into := (vb - va).dot(n) # how fast they close
    var ea := a.give(c[0], n)
    var eb := b.give(c[1], n)
    if into > 0.:
        var j := (1. + (Feel.BOUNCE if into > 1.5 else 0.)) * into / (ea + eb)
        a.push(c[0], n * j)
        b.push(c[1], -n * j)
        var slide := va - vb
        slide -= n * slide.dot(n)
        if slide.length() > .01:
            var rub := slide.normalized() * minf(j * Feel.RUB, slide.length() / (ea + eb))
            a.push(c[0], -rub)
            b.push(c[1], rub)
    a.shift(c[0], n * (deep * .7 * ea / (ea + eb)))
    b.shift(c[1], -n * (deep * .7 * eb / (ea + eb)))
    if apart > .09 and into > Feel.TOUCH:
        var where := (c[0] + c[1]) * .5
        var threw := foe.met(-va.dot(n), -n * maxf(-va.dot(n), 0.))
        _play("clack" if into > 3.5 else "knock", where, clampf(into / 11., .15, 1.))
        _shock(clampf(into / 10., .15, 1.), .10 if threw else .06)
        met.emit("thrown" if threw else "blade", into)
    apart = 0.

## A blade landing on a part of somebody. `foe` is him, or null when it is you being hit.
func _land(blade: Blade, limb: Array, foe: Person) -> void:
    var c := Geometry3D.get_closest_points_between_segments(blade.point(Blade.HEEL + .05), blade.point(Blade.TIP), limb[1], limb[2])
    var gap := c[0] - c[1]
    var far := gap.length()
    var deep: float = limb[3] + .015 - far
    if deep <= 0.:
        return
    var n := gap / far if far > 1e-4 else -blade.speed_at(c[0]).normalized()
    var v := blade.speed_at(c[0])
    if foe:
        v -= foe.travel
    var into := -v.dot(n)
    if into > 0.:
        blade.push(c[0], n * (into * 1.08 / blade.give(c[0], n)))
    blade.shift(c[0], n * deep * .8)
    # A cut that slides across him counts too, not only the part of it that goes straight in.
    var across := v - blade.along * v.dot(blade.along)
    var fast := maxf(into, across.length() * .6)
    var key := "his" if foe else "yours"
    var last: Vector2 = clear.get(key, Vector2(1., 0.)) # how long ago, and how hard
    clear[key] = Vector2(0., maxf(fast, last.y) if last.x < .16 else fast)
    if fast < Feel.TOUCH or (last.x < .16 and fast < maxf(last.y * 1.7, Feel.CUT)):
        return
    if foe:
        var real := fast > Feel.CUT and blade.arc > Feel.CUT_ARC
        _play("thump" if limb[0] != "head" or not real else "knock", c[0], clampf(fast / 9., .15, 1.))
        _shock(clampf(fast / 9., .15, .9), .07)
        if real:
            foe.hurt(limb[0], -n, fast)
        met.emit("hit " + limb[0] if real else "tap", fast)
    elif master.to_strike() and fast > 2.:
        master.struck_him()
        hurt = 1.
        _play("struck", c[0], 1.)
        for i in 2:
            _buzz(i, 1., .16)
        met.emit("struck", fast)

## Walls, fences, posts and the ground stop the blade as well.
func _walls() -> void:
    var space := get_world_3d().direct_space_state
    var points := PackedVector3Array()
    for y: float in FEELERS:
        points.append(sword.point(y))
    if felt.size() == points.size():
        for i in points.size():
            var now := sword.point(FEELERS[i])
            var way := now - felt[i]
            if way.length_squared() < 1e-8:
                continue
            var ray := PhysicsRayQueryParameters3D.create(felt[i], now + way.normalized() * .012, 1)
            if master and master.solid:
                ray.exclude = [master.solid.get_rid()]
            var hit := space.intersect_ray(ray)
            if hit.is_empty() or hit.normal == Vector3.ZERO:
                continue
            var n: Vector3 = hit.normal
            var into := -sword.speed_at(now).dot(n)
            sword.shift(now, n * maxf(0., (hit.position + n * .012 - now).dot(n)))
            if into > 0.:
                sword.push(now, n * into * 1.12 / sword.give(now, n))
                if knocked > .12 and into > Feel.TOUCH:
                    var straw := _straw(hit.position)
                    _play("straw" if straw else "thump" if hit.collider is AnimatableBody3D else ("clack" if into > 5. else "knock"), hit.position, clampf(into / 10., .12, 1.))
                    _shock(clampf(into / 10., .12, 1.), .07)
                    met.emit("straw" if straw else "wall", into)
                knocked = 0.
    felt.resize(points.size())
    for i in points.size():
        felt[i] = sword.point(FEELERS[i])

func _straw(p: Vector3) -> bool:
    for d: Vector3 in world.far.get_meta("dummies", []):
        if Vector2(p.x - d.x, p.z - d.z).length() < .8:
            return true
    return false

# ------------------------------------------------------------------ what you hear and feel

func _hiss(delta: float) -> void:
    hissed += delta
    var tip := sword.speed_at(sword.point(Blade.TIP)).length()
    if tip > Feel.SWISH and hissed > .32:
        hissed = 0.
        _play("swish", sword.point(.7), clampf((tip - Feel.SWISH) / 12. + .25, .2, .9), clampf(.85 + tip * .015, .9, 1.25))

func _shock(much: float, long: float) -> void:
    if main >= 0:
        _buzz(main, much, long)
    if second >= 0:
        _buzz(second, much * .8, long)

func _buzz(i: int, much: float, long: float) -> void:
    controllers[i].trigger_haptic_pulse(&"haptic", 0., much, long, 0.)

func _play(kind: String, where: Vector3, loud: float, pitch := 1.) -> void:
    var best := voices[0]
    for v in voices:
        if not v.playing:
            best = v
            break
        if v.get_playback_position() > best.get_playback_position():
            best = v
    best.stream = sounds[kind].pick_random()
    best.global_position = where
    best.volume_db = linear_to_db(loud) + 2.
    best.pitch_scale = (pitch if pitch < 2. else .9) * randf_range(.95, 1.06)
    best.play()
