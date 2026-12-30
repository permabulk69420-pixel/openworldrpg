extends Node3D
## The sword in the player's hands: the practice sword from the rack, or a real one that he has bought or taken from
## somebody. And what happens when it meets the swordmaster, or anybody else who fights, his sword, a beast or anything else.
## Everything here moves once a frame, after the hands and the others have said what they want, in steps small enough that a
## fast blade cannot pass through another. The shield, in shield.gd, is asked first.

const Feel := preload("feel.gd")
const Blade := preload("blade.gd")
const Person := preload("res://people/swordmaster.gd")
const Loose := preload("loose.gd")
const Life := preload("res://player/life.gd")
const GRIPS := preload("res://player/hands/grips.gd").GRIPS
const STEP := .05 # how far a tip may go in one step
const MOST := 14
const HILT := -.15 # your blade stops his from here up: the hilt counts too
const MANY := 3 # how many swords can be at you at once
const FEELERS := [.22, .42, .60, .76, .885] # where along the blade walls and fences are felt for

enum {RACK, HELD, LOOSE, HIP, BAG}
# How each looks, and whether it is wood or steel.
const ARMS := {&"sword": [preload("sword.glb"), preload("sword.gdshader"), 0.], &"messer": [preload("messer.glb"), preload("messer.gdshader"), 1.],
    &"arming": [preload("arming.glb"), preload("steel.gdshader"), 1.15], &"old": [preload("old.glb"), preload("steel.gdshader"), .75]}
const GRIP_BOXES := [[Vector3(.05, .85, .03), Vector3(0, .46, 0)], [Vector3(.21, .03, .03), Vector3(0, .064, 0)], [Vector3(.036, .22, .036), Vector3(0, -.10, 0)]]

@export var world: Node3D
@export var hands: Node3D
@export var head: Node3D
@export var people: Node3D
@export var carry: Node3D
@export var things: Node3D

var controllers: Array[XRController3D]
var sword := Blade.new()
var shield: Node3D # shield.gd
var weapon := &"sword" # which one
var wooden := RACK # while it is another, where the practice sword is: on its rack or in the book
var away := false # it lies in a chest
var forms := {}
var paints := {}
var body: Node3D:
    get: return forms[weapon]
var state := RACK
var rack := Transform3D.IDENTITY
var main := -1 # the hand that has it, and
var second := -1 # the other one, if it has it too
var seat: Array[float] = [0., 0.] # where along the grip each hand is
var near: Array[bool] = [false, false]
var fallen: Loose
var hip := 0 # which one it hangs at
var master: Person
var side := {} # for each who fights, which side of his blade yours is on
var apart := {} # and seconds since they last touched
var clear := {} # when a blade was last on him, and his on you, and how hard
var edge := 0. # 0 is wood and 1 is steel
var felt := PackedVector3Array()
var hissed := 0.
var knocked := 1.
var still := false # the book is open
var flash: MeshInstance3D
var hurt := 0.
var noise := preload("noise.gd").new()
signal met(what: String, fast: float)

func _ready() -> void:
    process_priority = 10
    controllers = hands.controllers
    rack = world.far.get_meta("sword") if world.far.has_meta("sword") else Transform3D(Basis.IDENTITY, Vector3(0, -50, 0))
    for kind: StringName in ARMS:
        paints[kind] = paint_of(kind)
        forms[kind] = ARMS[kind][0].instantiate()
        add_child(forms[kind])
        for mesh: MeshInstance3D in forms[kind].find_children("*", "MeshInstance3D", true, false):
            mesh.material_override = paints[kind]
            mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
            mesh.visibility_range_end = 60.
    add_child(noise)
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

static func paint_of(kind: StringName) -> ShaderMaterial:
    var m := ShaderMaterial.new()
    if kind in [&"arming", &"round", &"old"]: # the first two share their pictures
        m.shader = preload("steel.gdshader")
        m.set_shader_parameter("albedo", preload("old_albedo.jpg") if kind == &"old" else preload("arms_albedo.jpg"))
        m.set_shader_parameter("relief", preload("old_surface.jpg") if kind == &"old" else preload("arms_surface.jpg"))
        return m
    m.shader = ARMS[kind][1]
    m.set_shader_parameter("albedo", load("res://combat/%s_albedo.jpg" % kind))
    m.set_shader_parameter("relief", load("res://combat/%s_normal.jpg" % kind))
    return m

func _find_master() -> void:
    for p in people.get_children():
        if p is Person and p.kind == "swordmaster":
            master = p
            master.swung.connect(func(): noise.play("swish", master.sword.point(.6), .8, .9))
            if world.far.has_meta("ring"):
                var r: Vector4 = world.far.get_meta("ring")
                master.ring = Vector3(r.x, r.y, r.z)
                master.ring_wide = r.w - .75

func _process(delta: float) -> void:
    if still:
        _keep()
        return
    if not master:
        _find_master()
    delta = clampf(delta, .001, .05)
    _hands(delta)
    for k: Object in apart:
        apart[k] += delta
    knocked += delta
    for k: String in clear:
        clear[k] += Vector2(delta, 0.)
    var foes := in_arms()
    var beasts: Array[Node3D] = []
    if state == HELD:
        for b: Node3D in get_tree().get_nodes_in_group(&"beast"):
            if b.settled and b.has_method("spoil") and b.alive() and b.global_position.distance_squared_to(head.global_position) < 16.:
                beasts.append(b)
        for p: Node3D in get_tree().get_nodes_in_group(&"folk"):
            if p.settled and p.visible and p.alive() and p.global_position.distance_squared_to(head.global_position) < 12.:
                beasts.append(p)
    if state == HELD:
        sword.aim(_wanted())
        # Pulled too far from the hand, by a wall or by going somewhere fast.
        if sword.at.distance_to(sword.goal.origin) > .55:
            sword.place(sword.goal)
            felt.clear()
    if state == HELD or foes:
        _steps(delta, foes, beasts)
    if state == HELD:
        _walls()
        _hiss(delta)
    for who: Person in get_tree().get_nodes_in_group(&"fighters"):
        if who.fighting():
            who.follow_sword()
        who.foe = sword if state == HELD else null
    _show()
    hurt = move_toward(hurt, 0., delta * 2.6)
    flash.visible = hurt > .01
    if flash.visible:
        (flash.material_override as ShaderMaterial).set_shader_parameter("much", hurt)

## Those who can be fought and are near enough to matter, the nearest first.
func in_arms() -> Array[Person]:
    var out: Array[Person] = []
    var here := head.global_position
    for who: Person in get_tree().get_nodes_in_group(&"fighters"):
        if who.reachable() and who.global_position.distance_squared_to(here) < 64.:
            out.append(who)
    out.sort_custom(func(a: Person, b: Person) -> bool: return a.global_position.distance_squared_to(here) < b.global_position.distance_squared_to(here))
    return out.slice(0, MANY)

# ------------------------------------------------------------------ in the hand

## Where a hand would like the sword to be.
func _in_hand(i: int) -> Transform3D:
    var b := fist(i, Feel.TILT)
    return Transform3D(b, controllers[i].global_position - b.y * seat[i])

## What the fist is closed round, with y to the thumb's side, x where the knuckles look, and leaning forward by so much.
func fist(i: int, by: float) -> Basis:
    var grip: Basis = controllers[i].global_basis.orthonormalized()
    var fist := -grip.z
    var ahead: Vector3 = -(controllers[i].global_basis.orthonormalized() * (hands.grip_to_forward[i] as Basis)).z
    var y := fist
    var lean := fist.cross(ahead)
    if lean.length() > .01:
        y = fist.rotated(lean.normalized(), by)
    # The edge follows the knuckles, whichever way the fist is turned.
    var x := ahead - y * ahead.dot(y)
    x = x.normalized()
    return Basis(x, y, x.cross(y))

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
        if state == HELD and (i == main or i == second):
            if not carry.closed[i] and carry.seen[i]:
                carry.holds[i] = &""
                if i == second:
                    second = -1
                    _hold_harder()
                elif second >= 0:
                    main = second
                    second = -1
                    _hold_harder()
                else:
                    _let_go(i)
            continue
        if state == BAG or not carry.seen[i] or carry.holds[i] != &"":
            near[i] = false
            continue
        var where := sword.pose() if state != LOOSE else fallen.global_transform
        var in_reach := Vector3(where.affine_inverse() * controllers[i].global_position)
        var y := clampf(in_reach.y, -.19, .03)
        var gap := in_reach.distance_to(Vector3(0, y, 0))
        var reach: float = Feel.SECOND if state == HELD else ({RACK: Feel.REACH, HIP: Feel.TAKES}.get(state, Feel.LIES))
        var can: bool = gap < reach and not (state == HIP and carry.reins[i])
        if can and not near[i] and state != HELD:
            carry.buzz(i, .12, .02)
        near[i] = can
        if not can and carry.just[i] and weapon != &"sword" and wooden == RACK and carry.at(i).distance_to(rack.origin) < .30:
            _change(&"sword")
            _take(i)
            _hold_harder()
            continue
        if can and carry.just[i]:
            if state == HELD:
                second = i
                carry.holds[i] = &"sword"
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
    carry.holds[i] = &"sword"
    felt.clear()
    var from := sword.pose()
    sword.place(_in_hand(i))
    if not still:
        # It comes to the hand from where it was.
        sword.at = from.origin
        sword.turn = from.basis.get_rotation_quaternion()
    noise.play("grab", sword.at, 1.)
    carry.buzz(i, .35, .05)

## Is this one his, to be found in the book?
func mine(kind := &"sword") -> bool:
    if kind == &"sword" and away:
        return false
    if kind == weapon:
        return state == HELD or state == HIP or state == BAG
    return kind == &"sword" and wooden == BAG

## The practice sword goes into a chest, and comes out of it again.
func put_away() -> void:
    if weapon == &"sword":
        for i: int in [main, second]:
            if i >= 0:
                carry.holds[i] = &""
        main = -1
        second = -1
        state = BAG
        body.visible = false
    away = true

func give_back() -> void:
    away = false

## Another one that he has at his side or in his hand is taken off him.
func lay_down(kind: StringName) -> void:
    if kind == weapon:
        _change(&"sword", false)

## The one he had goes where it belongs: the practice sword on its rack or into the book, and any other into the book.
func _change(kind: StringName, keep := true) -> void:
    for i: int in [main, second]:
        if i >= 0:
            carry.holds[i] = &""
    main = -1
    second = -1
    if weapon == &"sword":
        wooden = RACK if state == RACK or state == LOOSE else BAG
        if fallen:
            fallen.queue_free()
            fallen = null
    elif keep:
        things.bag[weapon] = things.bag.get(weapon, 0) + 1
    forms[weapon].visible = false
    weapon = kind
    edge = ARMS[kind][2]
    state = wooden if kind == &"sword" else BAG
    if state == RACK:
        sword.place(rack)

## One that lies on the ground goes into this hand. False if there is no room for it.
func take_up(kind: StringName, at: Transform3D, i: int) -> bool:
    if state == HELD:
        return false
    _change(kind)
    sword.place(at)
    _take(i)
    _hold_harder()
    return true

## Somebody gives him one, and it hangs at his left side. If he has another in his hand or at his side it goes into the book.
func receive(kind: StringName) -> void:
    if state == HELD or state == HIP:
        things.bag[kind] = things.bag.get(kind, 0) + 1
        things.changed.emit()
    else:
        _change(kind)
        state = HIP
        hip = 0
        sword.place(carry.at_side(hip))
        _show()
    noise.play("grab", carry.at_side(0).origin, 1.)

## Out of the book to his side, and from there or out of his hand into the book.
func hang(kind: StringName) -> void:
    if kind != weapon:
        if kind != &"sword":
            things.bag[kind] -= 1
        _change(kind)
    _let_loose()
    state = HIP
    hip = 0
    sword.place(carry.at_side(hip))
    _show()
    things.changed.emit()

func unhang() -> void:
    _let_loose()
    state = BAG
    body.visible = false
    if weapon != &"sword":
        _change(&"sword")
    things.changed.emit()

func _let_loose() -> void:
    for i: int in [main, second]:
        if i >= 0:
            carry.holds[i] = &""
    main = -1
    second = -1

## Out of the book into a hand.
func hand_over(i: int, kind := &"sword") -> void:
    if kind != weapon:
        if kind != &"sword":
            things.bag[kind] -= 1
        _change(kind)
    if state != HELD:
        _take(i)
        _hold_harder()
        _show()

## While the book is open time stands still. What is in a hand stays there, and what is let go of goes into the book.
func _keep() -> void:
    if state != HELD:
        return
    for i: int in [main, second]:
        if i < 0 or carry.closed[i] or not carry.seen[i]:
            continue
        carry.holds[i] = &""
        if i == main:
            main = second
        second = -1
        _hold_harder()
        if main < 0:
            state = BAG
            noise.play("grab", sword.at, .5)
            carry.buzz(i, .3, .04)
            body.visible = false
            if weapon != &"sword":
                _change(&"sword")
                things.changed.emit()
            return
    sword.place(_wanted())
    _show()

func _hold_harder() -> void:
    sword.wrist = Feel.WRIST_TWO if second >= 0 else Feel.WRIST_ONE
    sword.heft = Feel.STEADY_TWO if second >= 0 else 1.

## Opened by a hip it hangs there, by the rack it goes back, and anywhere else it falls.
func _let_go(i: int) -> void:
    main = -1
    second = -1
    var side_: int = carry.at_hip(i)
    if side_ < 0 and not (weapon == &"sword" and sword.at.distance_to(rack.origin) < .45):
        side_ = carry.at_hip(i, Feel.HIP_HANGS.x, Feel.HIP_HANGS.y)
    if side_ >= 0:
        state = HIP
        hip = side_
        noise.play("grab", sword.at, .7)
        carry.buzz(i, .32, .04)
        return
    if weapon != &"sword":
        things.leave(weapon, sword.pose(), sword.speed)
        _change(&"sword", false)
        return
    if sword.at.distance_to(rack.origin) < .45:
        state = RACK
        sword.place(rack)
        noise.play("knock", rack.origin, .5)
        return
    state = LOOSE
    fallen = Loose.let_go(self, GRIP_BOXES, sword.pose(), sword.speed, sword.spin, noise)

func _show() -> void:
    body.visible = state != BAG
    if weapon != &"sword":
        forms[&"sword"].visible = wooden == RACK
        forms[&"sword"].global_transform = rack
        if rack.origin.distance_squared_to(head.global_position) < 3600.:
            _light(&"sword")
    if state == LOOSE:
        body.global_transform = fallen.global_transform
        # Left lying, it is put back.
        if fallen.forgotten(head.global_position):
            fallen.queue_free()
            fallen = null
            state = RACK
            sword.place(rack)
    if state == HIP:
        sword.place(carry.at_side(hip))
    if state != LOOSE:
        body.global_transform = sword.pose()
    _light(weapon)
    if state == HELD:
        for i: int in [main, second]:
            if i >= 0:
                hold(i, "sword", sword.pose() * Transform3D(Basis.IDENTITY, Vector3.UP * seat[i]))

func _light(kind: StringName) -> void:
    var light: Vector3 = world.light_at(forms[kind].global_position)
    paints[kind].set_shader_parameter("shade", light if light.y > 0. else Vector3(1., 1., 0.))

## Close a hand round a handle, as tools/grips.py worked out for its real shape. `handle` has x where the knuckles look and
## y along it to the thumb's side.
func hold(i: int, what: String, handle: Transform3D) -> void:
    var grip: Dictionary = GRIPS["left" if i == 0 else "right"][what]
    hands.grasp[i] = grip.bends
    hands.hands[i].global_transform = handle * (grip.lies as Transform3D).affine_inverse()

# ------------------------------------------------------------------ meeting things

func _steps(delta: float, foes: Array[Person], beasts: Array[Node3D]) -> void:
    var mine := state == HELD
    var close := foes.filter(func(f: Person) -> bool: return not mine or sword.at.distance_to(f.sword.at if f.bare else f.global_position + Vector3.UP * 1.2) < 2.6)
    var fast := 0.
    if mine:
        fast = maxf(sword.spin.length() * Blade.TIP + sword.speed.length(), (sword.goal.origin - sword.was.origin).length() / delta)
    var his_fast := 0.
    for foe: Person in close:
        his_fast = maxf(his_fast, foe.sword.spin.length() * Blade.TIP + foe.sword.speed.length())
    for b in beasts:
        his_fast = maxf(his_fast, b.travel.length())
    var n := clampi(ceili((fast + his_fast) * delta / STEP), 2, MOST) if close or beasts else 2
    var h := delta / n
    var his := close.map(func(f: Person) -> Array: return f.body() if mine else [])
    var its := beasts.map(func(b: Node3D) -> Array: return b.body())
    var eyes := head.global_position
    var down := eyes - head.global_basis.z * -.05
    var board: bool = shield != null and shield.held()
    var yours: Array = [["head", eyes, eyes + Vector3.DOWN * .12, .11], ["chest", down + Vector3.DOWN * .34, down + Vector3.DOWN * .85, .17]] if close else []
    for i in n:
        var part := (i + 1.) / n
        if mine:
            sword.step(part, h, delta)
        for foe in foes:
            foe.sword.step(part, h, delta)
        for k in close.size():
            var foe: Person = close[k]
            if mine:
                if foe.bare:
                    _blades(foe)
                for limb: Array in his[k]:
                    _land(sword, limb, foe)
            if not foe.bare:
                continue
            if board:
                shield.meet(foe)
            for limb: Array in yours:
                _land(foe.sword, limb, null, foe)
        for k in beasts.size():
            for limb: Array in its[k]:
                _land(sword, limb, beasts[k])

## Your blade against his.
func _blades(foe: Person) -> void:
    var a := sword
    var b := foe.sword
    var c := Geometry3D.get_closest_points_between_segments(a.point(HILT), a.point(Blade.TIP), b.point(Blade.HEEL), b.point(Blade.TIP))
    var gap := c[0] - c[1]
    var far := gap.length()
    var ya := (c[0] - a.at).dot(a.along)
    var yb := (c[1] - b.at).dot(b.along)
    var over: Vector3 = side.get(foe, Vector3.ZERO)
    var crossing := ya > HILT + .004 and ya < Blade.TIP - .004 and yb > Blade.HEEL + .004 and yb < Blade.TIP - .004
    var n: Vector3
    var deep: float
    if crossing and over != Vector3.ZERO and gap.dot(over) < 0.:
        # It has gone through since the last step: put it back on the side it came from.
        n = -gap / far if far > 1e-5 else over
        deep = Feel.THICK + far
    else:
        n = gap / far if far > 1e-5 else (over if over != Vector3.ZERO else Vector3.UP)
        deep = Feel.THICK - far
        side[foe] = n if crossing else Vector3.ZERO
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
    if apart.get(foe, 1.) > .09 and into > Feel.TOUCH:
        var where := (c[0] + c[1]) * .5
        var heavy: bool = foe.heavy and foe.to_strike()
        var threw := foe.met(-va.dot(n), -n * maxf(-va.dot(n), 0.))
        var steel: bool = edge > .5 and foe.harm > 0.
        noise.play(("clang" if steel else "clack") if into > 3.5 else ("scrape" if steel else "knock"), where, clampf(into / 11., .15, 1.))
        _shock(1. if heavy or threw else clampf(into / 10., .15, 1.), .16 if heavy else (.12 if threw else .06))
        if threw:
            noise.play("clang" if steel else "clack", where, 1., .72)
        met.emit("thrown" if threw else ("beaten through" if heavy else "blade"), into)
    apart[foe] = 0.

## A blade landing on a part of somebody. `foe` is him, or null when it is you being hit, `by` whoever does it.
func _land(blade: Blade, limb: Array, foe: Node3D, by: Person = null) -> void:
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
    var key := str((foe if foe else by).get_instance_id()) + ("" if foe else "you")
    var last: Vector2 = clear.get(key, Vector2(1., 0.)) # how long ago, and how hard
    clear[key] = Vector2(0., maxf(fast, last.y) if last.x < .16 else fast)
    var beast := foe != null and not foe is Person
    if beast and limb[0] in ["head", "neck", "chest"]:
        foe.spoil(fast)
    if fast < Feel.TOUCH or (last.x < .16 and fast < maxf(last.y * 1.7, Feel.CUT)):
        return
    if foe:
        var real := fast > Feel.CUT and blade.arc > Feel.CUT_ARC
        noise.play("cut" if edge > .5 and real else ("thump" if limb[0] != "head" or not real else "knock"), c[0], clampf(fast / 9., .15, 1.))
        _shock(clampf(fast / 9., .15, .9), .07)
        if real:
            foe.hurt(limb[0], -n, fast, edge)
        met.emit("hit " + limb[0] if real else "tap", fast)
    elif by.to_strike() and fast > 2.:
        if by.heavy:
            shield.player.shove(Vector3(v.x, 0, v.z).normalized() * 2.4)
        if by.harm > 0.:
            var much := Life.HEAVY if by.heavy else Life.BODY
            if fast < Feel.CUT:
                much = Life.GRAZE
            elif limb[0] == "head" and fast > Feel.HOME:
                much = Life.HEAD
            get_tree().call_group(&"life", &"hit", much, c[0], &"head" if limb[0] == "head" else &"body")
        else:
            get_tree().call_group(&"life", &"bruise", .06)
            hurt = 1.
            noise.play("struck", c[0], 1.)
            for i in 2:
                carry.buzz(i, 1., .16)
        by.struck_him()
        met.emit("struck", fast)

## Those that blades and arrows meet limb by limb, and not as the round things that people bump into.
func bodies() -> Array[RID]:
    var out: Array[RID] = []
    for who: Node3D in get_tree().get_nodes_in_group(&"fighters") + get_tree().get_nodes_in_group(&"beast") + get_tree().get_nodes_in_group(&"folk"):
        if who.solid:
            out.append(who.solid.get_rid())
    return out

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
            ray.exclude = bodies()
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
                    noise.play("straw" if straw else "thump" if hit.collider is AnimatableBody3D else ("wood" if edge > .5 else ("clack" if into > 5. else "knock")), hit.position, clampf(into / 10., .12, 1.))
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
        noise.play("swish", sword.point(.7), clampf((tip - Feel.SWISH) / 12. + .25, .2, .9), clampf(.85 + tip * .015, .9, 1.25))

func _shock(much: float, long: float) -> void:
    if main >= 0:
        carry.buzz(main, much, long)
    if second >= 0:
        carry.buzz(second, much * .8, long)
