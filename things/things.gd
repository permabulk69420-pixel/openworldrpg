extends Node3D
## What you carry and what you have put down. Things come out of the book into a hand. Let go of one and it falls, and it
## lies there until it is picked up again. Let go while the book is open, or behind a shoulder, and it goes back in.
## Some of what grows about can be picked: close a hand on it. What can be eaten or drunk goes up to the mouth, and salve is
## rubbed into the other arm.
## What stands about in a room is of the same kind, only that it stands still until somebody takes it. Each is there once: what
## has been taken is gone, and what has been put down elsewhere in that room is still there when you come back.

const List := preload("list.gd")
const Loose := preload("res://combat/loose.gd")
const Torch := preload("torch.gd")
const Growth := preload("res://world/growth.gd")
const REACH := .17
const LEANS := .08 # how far a handle leans forward out of the fist
const PICKS := .32 # how near the hand has to be to a plant
const MOUTH := Vector3(0, -.085, -.075) # from between the eyes
const CHEWS := .75 # seconds before the next bite

@export var world: Node3D
@export var hands: Node3D
@export var head: Node3D
@export var carry: Node3D
@export var combat: Node3D
@export var body: Node3D
@export var doors: Node3D

class Thing:
    var kind: StringName
    var node: Node3D
    var paint: ShaderMaterial
    var hand := -1 # the one that has it
    var body: Loose # or how it falls
    var speed := Vector3.ZERO
    var bites := PackedVector4Array()
    var used := 0. # how much of it has been drunk or rubbed in
    var chew := 0.
    var last := Vector3.ZERO # where the salve was on the arm
    var room := "" # where it lies, if that is indoors
    var lit := false # it has the light of the place where it lies

var bag := {} # how many of each
var out: Array[Thing] = []
var still := false # the book is open
var near: Array[bool] = [false, false]
var paint: ShaderMaterial
var begun := {} # what has gone back in with bites out of it
var grown := {} # what stands in the squares of plants that a hand has been in
var ware: ShaderMaterial # the paint of the better sort
var here := "" # the room you are in
var furnished := {} # rooms whose things have been put out
var night := -1. # how dark it was outside when they were last lit
var under: MultiMeshInstance3D # the dark beneath them
var moved := false
signal changed
signal eaten(much: float) # what it does for wounds

func _ready() -> void:
    process_priority = 11
    bag = List.START.duplicate()
    paint = ShaderMaterial.new()
    paint.shader = preload("thing.gdshader")
    paint.set_shader_parameter("albedo", load("res://things/things_albedo.jpg"))
    ware = ShaderMaterial.new()
    ware.shader = preload("ware.gdshader")
    ware.set_shader_parameter("paint", load("res://things/wares_paint.webp"))
    ware.set_shader_parameter("relief", load("res://things/wares_relief.jpg"))
    under = MultiMeshInstance3D.new()
    var quad := PlaneMesh.new()
    quad.size = Vector2.ONE
    var many := MultiMesh.new()
    many.transform_format = MultiMesh.TRANSFORM_3D
    many.use_custom_data = true
    many.mesh = quad
    many.instance_count = 160
    many.visible_instance_count = 0
    under.multimesh = many
    var dark := ShaderMaterial.new()
    dark.shader = preload("under.gdshader")
    under.material_override = dark
    under.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    under.visible = false
    add_child(under)
    if doors:
        doors.went.connect(_went)

static func model(kind: StringName, look: Material) -> Node3D:
    var node: Node3D = load("res://%s/%s.glb" % ["combat" if List.KINDS[kind].has("arm") else "things", kind]).instantiate()
    for mesh: MeshInstance3D in node.find_children("*", "MeshInstance3D", true, false):
        mesh.material_override = look
        mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        mesh.visibility_range_end = 40.
    return node

## Out of the bag and into a hand.
func take(kind: StringName, i: int) -> void:
    if bag.get(kind, 0) < 1:
        return
    bag[kind] -= 1
    _bring(kind, i)
    changed.emit()

func _paint_of(kind: StringName) -> ShaderMaterial:
    if List.KINDS[kind].has("arm"):
        return combat.paint_of(kind)
    if List.KINDS[kind].has("ware"):
        return ware.duplicate()
    var m: ShaderMaterial = paint.duplicate()
    m.set_shader_parameter("shine", List.KINDS[kind].shine)
    m.set_shader_parameter("tint", List.KINDS[kind].get("tint", Vector3.ONE))
    return m

func _bring(kind: StringName, i: int) -> void:
    var t := Thing.new()
    t.kind = kind
    t.paint = _paint_of(kind)
    t.node = model(kind, t.paint)
    add_child(t.node)
    if kind == &"torch":
        t.node.add_child(Torch.new())
    if begun.get(kind):
        t.bites = begun[kind].pop_back()
        _show_bites(t)
    out.append(t)
    _hold(t, i)

## Puts one down in the world, as if it had been let go of there.
func leave(kind: StringName, at: Transform3D, speed: Vector3) -> Thing:
    var t := Thing.new()
    t.kind = kind
    t.paint = _paint_of(kind)
    t.node = model(kind, t.paint)
    add_child(t.node)
    t.node.global_transform = at
    out.append(t)
    _fall(t, speed)
    return t

## Puts one down where it is to stand still.
func stand(kind: StringName, at: Transform3D) -> Thing:
    var t := Thing.new()
    t.kind = kind
    t.paint = _paint_of(kind)
    t.node = model(kind, t.paint)
    add_child(t.node)
    t.node.global_transform = at
    t.room = here
    out.append(t)
    moved = true
    return t

func _fall(t: Thing, speed: Vector3) -> void:
    t.room = here
    t.lit = false
    t.body = Loose.let_go(self, List.KINDS[t.kind].solid, t.node.global_transform, speed, Vector3.ZERO, combat.noise)
    t.body.mass = .3
    t.body.angular_damp = 2.5
    t.node.reparent(t.body)

## It lies still, and is no body any more.
func _rest(t: Thing) -> void:
    t.node.reparent(self)
    t.node.global_position.y += .003 # as far as the solver lets it sink in
    var at := t.node.global_position
    if not here and at.y < world.height_at(at.x, at.z):
        t.node.global_position.y = world.height_at(at.x, at.z) + .02 # wedged in under something
    t.body.queue_free()
    t.body = null
    t.lit = false
    moved = true

## Something has been taken from under others, or pushed: what stood on it falls.
func _loosen(from: Thing) -> void:
    var at := from.node.global_position
    for t in out:
        if t == from or t.hand >= 0 or t.body or t.room != from.room:
            continue
        var off := t.node.global_position - at
        if Vector2(off.x, off.z).length() < .26 and off.y > .012 and off.y < .30:
            _fall(t, Vector3.ZERO)

## Through a door. The things of a room are put out the first time one comes into it.
func _went(where: String) -> void:
    here = where
    var room: Node3D = doors.room if where else null
    if room and not furnished.has(where):
        furnished[where] = true
        for l: Array in room.places.get("loose", []):
            var m: Array = l[1]
            stand(StringName(l[0]), room.global_transform * Transform3D(Vector3(m[0], m[1], m[2]), Vector3(m[3], m[4], m[5]), Vector3(m[6], m[7], m[8]), Vector3(m[9], m[10], m[11])))
    for t in out:
        if t.hand >= 0:
            t.lit = false
            continue
        var it: Node3D = t.body if t.body else t.node
        it.visible = t.room == here
        it.process_mode = Node.PROCESS_MODE_INHERIT if t.room == here else Node.PROCESS_MODE_DISABLED
        t.lit = false
    under.visible = room != null
    moved = true

## The light of the place where it is. In a hand and outside that changes all the time.
func _light(t: Thing) -> void:
    var at := t.node.global_position
    var light: Vector3 = world.light_at(at)
    var room: Node3D = world.indoors
    # What a room knows of the light in its air is too coarse for a candle that stands right beside a thing.
    var close := 0.
    if room:
        for f: Array in room.places.flames:
            var far := at.distance_squared_to(room.to_global(room.spot(f)))
            if far < 1.5:
                close += .075 / (far + .08) * smoothstep(1.5, .5, far)
        close = minf(close, .55)
        light.x += close * .30
    t.paint.set_shader_parameter("shade", light if light.y > 0. else Vector3(1., 1., 0.))
    t.lit = t.hand < 0 and not t.body
    if not List.KINDS[t.kind].has("ware"):
        return
    t.paint.set_shader_parameter("indoors", 1. if room else 0.)
    t.paint.set_shader_parameter("lies", 0. if t.hand >= 0 else 1.)
    if not room:
        return
    var air: Vector4 = room._air(at)
    t.paint.set_shader_parameter("steady", Vector3(air.x * 1.07 + close, air.y * .98 + close * .56, air.z * .87 + close * .22))
    t.paint.set_shader_parameter("warm", air.w)
    t.paint.set_shader_parameter("hearth", room.fire)
    t.paint.set_shader_parameter("room_at", room.global_position)
    # Mostly from the flames near by, and a little from above.
    var way := Vector3(0, .30, 0)
    for f: Array in room.places.flames:
        var to: Vector3 = room.to_global(room.spot(f)) - at
        var far := to.length_squared()
        if far < 6.:
            way += to.normalized() * .26 / (far + .30) * smoothstep(2.4, 1.2, sqrt(far))
    t.paint.set_shader_parameter("way", way.limit_length(.85))
    for k: String in ["around_day", "around_night", "around_at", "around_low", "around_high"]:
        var v: Variant = room.about(k)
        if v != null:
            t.paint.set_shader_parameter(k, v)

## The dark beneath what stands about here.
func _shade() -> void:
    moved = false
    var many := under.multimesh
    var n := 0
    var box := AABB()
    for t in out:
        if t.hand >= 0 or t.body or t.room != here or n >= many.instance_count:
            continue
        var m := t.node.global_transform
        # Its longer way on the ground.
        var d := Vector3.ZERO
        for i in 3:
            var flat := Vector3(m.basis[i].x, 0, m.basis[i].z)
            var long := 0.
            for s: Array in List.KINDS[t.kind].solid:
                long = maxf(long, s[0] * 2. if s[0] is float else (s[0] as Vector3)[i])
            if flat.length() * long > d.length():
                d = flat.normalized() * flat.length() * long
        d = d.normalized() if d else Vector3.RIGHT
        var e := Vector3(-d.z, 0, d.x)
        var lo := Vector3(INF, INF, INF)
        var hi := -lo
        for s: Array in List.KINDS[t.kind].solid:
            var half: Vector3 = Vector3.ONE * s[0] if s[0] is float else (s[0] as Vector3) / 2.
            for c in 8:
                var p := m * ((s[1] as Vector3) + half * Vector3(1 if c & 1 else -1, 1 if c & 2 else -1, 1 if c & 4 else -1))
                var q := Vector3(p.dot(d), p.y, p.dot(e))
                lo = lo.min(q)
                hi = hi.max(q)
        var mid := (lo + hi) / 2.
        var at := d * mid.x + e * mid.z + Vector3.UP * (lo.y + .0022)
        many.set_instance_transform(n, Transform3D(d * (hi.x - lo.x) * 1.42, Vector3.UP, e * (hi.z - lo.z) * 1.42, at))
        many.set_instance_custom_data(n, Color(.62, 0, 0, 0))
        box = AABB(at, Vector3.ZERO) if n == 0 else box.expand(at)
        n += 1
    many.visible_instance_count = n
    under.custom_aabb = box.grow(.5)
    if n:
        Growth.both(many)

## What this hand holds, if it is one of these.
func held(i: int, kind: StringName) -> Node3D:
    for t in out:
        if t.hand == i and t.kind == kind:
            return t.node
    return null

## Closes the hand on a plant, if there is one: it is gone, and its flowers are in the hand. It grows again when you have
## been far enough away for the ground to have been forgotten.
func _pick(i: int) -> void:
    var p: Vector3 = carry.at(i)
    if world.indoors:
        return
    var c: Object = world.chunks.get(Vector2i(floori(p.x / world.size), floori(p.z / world.size)))
    if not c or not c.near:
        return
    var here: Vector3 = p - c.near.global_position
    var best: MultiMeshInstance3D
    var which := -1
    var least := PICKS
    for kit: String in List.GROWS:
        for u: int in [-1, 0, 1]:
            for v: int in [-1, 0, 1]:
                # Squares of 16 metres: the one the hand is in, and any other that is within reach.
                var at := Vector2i(floori((here.x + u * PICKS) / 16.), floori((here.z + v * PICKS) / 16.))
                if (u != 0 or v != 0) and at == Vector2i(floori(here.x / 16.), floori(here.z / 16.)):
                    continue
                var node: MultiMeshInstance3D = c.near.get_node_or_null("small_%s_0_%d_%d" % [kit, at.x, at.y])
                if not node:
                    continue
                if not grown.has(node):
                    grown[node] = node.multimesh.buffer
                var b: PackedFloat32Array = grown[node]
                for k in range(0, b.size(), 20):
                    var off := Vector2(b[k + 3] - here.x, b[k + 11] - here.z).length()
                    var high := here.y - b[k + 7]
                    if off < least and high > -.1 and high < .75 and b[k + 5] > .01:
                        least = off
                        best = node
                        which = k / 20
    if not best:
        return
    var gone: PackedFloat32Array = grown[best]
    gone[which * 20 + 5] = 0.
    grown[best] = gone
    # The same plant seen from further off, in lists of its own: from the first distance in the same order, and from the
    # second in squares of 32 metres.
    var kit := String(best.name).trim_prefix("small_").get_slice("_0_", 0)
    var spot := best.multimesh.get_instance_transform(which).origin
    for name_: String in [best.name, String(best.name).replace("_0_", "_1_"), "small_%s_2_%d_%d" % [kit, floori(spot.x / 32.) * 2, floori(spot.z / 32.) * 2]]:
        var node: MultiMeshInstance3D = best.get_parent().get_node_or_null(name_)
        for k in node.multimesh.instance_count if node else 0:
            var t := node.multimesh.get_instance_transform(k)
            if t.origin.distance_squared_to(spot) < .0001:
                node.multimesh.set_instance_transform(k, Transform3D(t.basis.scaled(Vector3.ONE * .001), t.origin))
    combat.noise.play("grab", p, .4)
    _bring(List.GROWS[kit], i)

## One thing becomes another in the hand: an empty flask that has been filled.
func turn_into(t: Thing, kind: StringName) -> void:
    t.kind = kind
    t.paint.set_shader_parameter("shine", List.KINDS[kind].shine)
    t.paint.set_shader_parameter("tint", List.KINDS[kind].get("tint", Vector3.ONE))
    var was := t.node
    t.node = model(kind, t.paint)
    was.add_sibling(t.node)
    t.node.global_transform = was.global_transform
    was.queue_free()

# ------------------------------------------------------------------ eating and drinking

## How far a point is from the outside of a thing, by the boxes it falls with.
func _off(t: Thing, p: Vector3) -> float:
    var own := t.node.global_transform.affine_inverse() * p
    var least := INF
    for s: Array in List.KINDS[t.kind].solid:
        least = minf(least, own.distance_to(s[1]) - s[0] if s[0] is float else ((own - s[1]).abs() - s[0] / 2.).max(Vector3.ZERO).length())
    return least

func _use(t: Thing, delta: float) -> void:
    var k: Dictionary = List.KINDS[t.kind]
    var mouth := head.global_transform * MOUTH
    t.chew -= delta
    if k.has("eat"):
        if t.chew < 0. and _off(t, mouth) < .03:
            _bite(t, k, mouth)
    elif k.has("drink"):
        # Tipped up, with its rim at the mouth.
        var rim := t.node.global_transform * Vector3(0, .085, 0)
        if rim.distance_to(mouth) < .095 and t.node.global_basis.y.normalized().y < .75:
            t.used += delta / 1.5
            if t.chew < 0.:
                t.chew = .46
                combat.noise.play("gulp", mouth, .5)
                carry.buzz(t.hand, .15, .05)
            if t.used >= 1.:
                eaten.emit(k.drink)
                t.used = 0.
                turn_into(t, k.leaves)
    elif k.has("rub"):
        var other: Transform3D = hands.hands[1 - t.hand].global_transform
        var arm := other.origin
        var up := arm.lerp(body.bends[1 - t.hand], .75)
        var at := Geometry3D.get_closest_point_to_segment(t.node.global_position, arm, up)
        if carry.seen[1 - t.hand] and at.distance_to(t.node.global_position) < .11:
            if t.last != Vector3.ZERO:
                t.used += minf(.03, (other.affine_inverse() * t.node.global_position).distance_to(t.last)) / .9
            t.last = other.affine_inverse() * t.node.global_position
            if t.chew < 0. and t.used > 0.:
                t.chew = .35
                combat.noise.play("grab", t.node.global_position, .25, 1.4)
                carry.buzz(1 - t.hand, .2, .05)
            if t.used >= 1.:
                eaten.emit(k.rub)
                _gone(t)
        else:
            t.last = Vector3.ZERO

func _bite(t: Thing, k: Dictionary, mouth: Vector3) -> void:
    t.chew = CHEWS
    combat.noise.play("bite", mouth, .8, 1.15 if t.kind == &"apples" else .8)
    carry.buzz(t.hand, .3, .05)
    eaten.emit(k.eat[1])
    if t.bites.size() + 1 >= k.eat[0]:
        combat.noise.play("chew", mouth, .7)
        _gone(t)
        return
    # The piece nearest the mouth that is still there.
    var own := t.node.global_transform.affine_inverse() * mouth
    var best := Vector3.ZERO
    var least := INF
    for mesh: MeshInstance3D in t.node.find_children("*", "MeshInstance3D", true, false):
        var at: Transform3D = t.node.global_transform.affine_inverse() * mesh.global_transform
        for p: Vector3 in mesh.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]:
            p = at * p
            var free := true
            for b in t.bites:
                free = free and p.distance_to(Vector3(b.x, b.y, b.z)) > b.w * .95
            if free and p.distance_to(own) < least:
                least = p.distance_to(own)
                best = p
    t.bites.append(Vector4(best.x, best.y, best.z, k.eat[2]))
    _show_bites(t)
    get_tree().create_timer(.3).timeout.connect(func() -> void: combat.noise.play("chew", head.global_transform * MOUTH, .6))

func _show_bites(t: Thing) -> void:
    t.paint.shader = preload("ware_bitten.gdshader") if List.KINDS[t.kind].has("ware") else preload("bitten.gdshader")
    t.paint.set_shader_parameter("inside", List.KINDS[t.kind].inside)
    var all := t.bites.duplicate()
    all.resize(6)
    t.paint.set_shader_parameter("bites", all)
    t.paint.set_shader_parameter("many", t.bites.size())

## There is nothing left of it.
func _gone(t: Thing) -> void:
    carry.holds[t.hand] = &""
    out.erase(t)
    t.node.queue_free()
    changed.emit()

func _hold(t: Thing, i: int) -> void:
    if t.hand < 0 and not t.body and t.room:
        _loosen(t)
        moved = true
    if t.body:
        t.node.reparent(self)
        t.body.queue_free()
        t.body = null
    t.hand = i
    t.speed = Vector3.ZERO
    carry.holds[i] = &"thing"
    combat.noise.play("grab", carry.at(i), .6)
    carry.buzz(i, .3, .04)

func _process(delta: float) -> void:
    delta = clampf(delta, .001, .05)
    for i in 2:
        if not carry.seen[i] or carry.holds[i] != &"" or still:
            near[i] = false
            continue
        var best: Thing
        var least := REACH
        for t in out:
            if t.hand >= 0 or t.room != here:
                continue
            var off := t.node.global_position.distance_to(carry.at(i))
            if off > .50:
                continue
            if List.KINDS[t.kind].has("ware") or List.KINDS[t.kind].has("along"): # anywhere on it, but best where it is held
                off = minf(off, _off(t, carry.at(i)) + .07)
            if List.KINDS[t.kind].has("arm"): # anywhere along the grip
                off = Geometry3D.get_closest_point_to_segment(carry.at(i), t.node.global_transform * Vector3(0, -.19, 0), t.node.global_transform * Vector3(0, .20, 0)).distance_to(carry.at(i))
            if off < least:
                least = off
                best = t
        if best and not near[i]:
            carry.buzz(i, .12, .02)
        near[i] = best != null
        if carry.just[i]:
            if best and List.KINDS[best.kind].has("arm"):
                # A sword goes to whoever looks after swords.
                if combat.take_up(best.kind, best.node.global_transform, i):
                    out.erase(best)
                    (best.body if best.body else best.node).queue_free()
            elif best:
                _hold(best, i)
            elif carry.holds[i] == &"":
                _pick(i)
    # When the day goes from the windows everything changes.
    var dark: float = world.indoors.night if world.indoors else -1.
    var again := absf(dark - night) > .03
    if again:
        night = dark
    for t: Thing in out.duplicate():
        if t.hand >= 0:
            _follow(t, delta)
        elif t.room != here:
            continue
        elif t.body and t.body.time > 1. and t.body.linear_velocity.length() < .05:
            _rest(t)
        elif t.body and not here and t.body.global_position.distance_to(head.global_position) > 60.:
            t.body.freeze = true # the ground under it is about to go
        if not t.lit or again or not here:
            _light(t)
    if moved and here:
        _shade()

func _follow(t: Thing, delta: float) -> void:
    var i := t.hand
    var was := t.node.global_position
    if not carry.closed[i] and carry.seen[i]:
        t.hand = -1
        carry.holds[i] = &""
        if still or carry.over_shoulder(i):
            _put_in(t, i)
            return
        _fall(t, t.speed)
        return
    var grip: Dictionary = combat.GRIPS["left" if i == 0 else "right"][List.KINDS[t.kind].grip]
    if List.KINDS[t.kind].grip == "stick":
        # A handle points where the one in his real hand does, and the hand goes round it.
        var b: Basis = combat.fist(i, LEANS)
        var lies: Transform3D = grip.lies
        t.node.global_transform = Transform3D(b, carry.at(i) + b * (lies.basis.inverse() * lies.origin))
        combat.hold(i, "stick", t.node.global_transform)
    else:
        hands.grasp[i] = grip.bends
        t.node.global_transform = hands.hands[i].global_transform * (grip.lies as Transform3D)
    t.speed = t.speed.lerp((t.node.global_position - was) / delta, 1. - exp(-delta * 25.))
    if not still:
        _use(t, delta)

## How many of these you have, in the bag and in your hands.
func has(kind: StringName) -> int:
    return bag.get(kind, 0) + out.filter(func(t: Thing) -> bool: return t.kind == kind and t.hand >= 0).size()

## Somebody takes them all.
func give(kind: StringName) -> void:
    bag.erase(kind)
    for t: Thing in out.filter(func(o: Thing) -> bool: return o.kind == kind and o.hand >= 0):
        _gone(t)
    changed.emit()

func _put_in(t: Thing, i: int) -> void:
    if t.bites:
        begun[t.kind] = begun.get(t.kind, []) + [t.bites]
    bag[t.kind] = bag.get(t.kind, 0) + 1
    out.erase(t)
    t.node.queue_free()
    combat.noise.play("grab", carry.at(i), .5)
    carry.buzz(i, .3, .04)
    changed.emit()
