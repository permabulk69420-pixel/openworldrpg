extends Node3D
## What you carry and what you have put down. Things come out of the book into a hand. Let go of one and it falls, and it
## lies there until it is picked up again. Let go while the book is open and it goes back in.

const List := preload("list.gd")
const Loose := preload("res://combat/loose.gd")
const REACH := .17

@export var world: Node3D
@export var hands: Node3D
@export var head: Node3D
@export var carry: Node3D
@export var combat: Node3D

class Thing:
    var kind: StringName
    var node: Node3D
    var paint: ShaderMaterial
    var hand := -1 # the one that has it
    var body: Loose # or how it falls
    var speed := Vector3.ZERO

var bag := {} # how many of each
var out: Array[Thing] = []
var still := false # the book is open
var near: Array[bool] = [false, false]
var paint: ShaderMaterial
signal changed

func _ready() -> void:
    process_priority = 11
    bag = List.START.duplicate()
    paint = ShaderMaterial.new()
    paint.shader = preload("thing.gdshader")
    paint.set_shader_parameter("albedo", load("res://things/things_albedo.jpg"))

static func model(kind: StringName, look: Material) -> Node3D:
    var node: Node3D = load("res://things/%s.glb" % kind).instantiate()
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
    var t := Thing.new()
    t.kind = kind
    t.paint = paint.duplicate()
    t.paint.set_shader_parameter("shine", List.KINDS[kind].shine)
    t.node = model(kind, t.paint)
    add_child(t.node)
    out.append(t)
    _hold(t, i)
    changed.emit()

func _hold(t: Thing, i: int) -> void:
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
            if t.body and t.node.global_position.distance_to(carry.at(i)) < least:
                least = t.node.global_position.distance_to(carry.at(i))
                best = t
        if best and not near[i]:
            carry.buzz(i, .12, .02)
        near[i] = best != null
        if best and carry.just[i]:
            _hold(best, i)
    for t: Thing in out.duplicate():
        if t.hand >= 0:
            _follow(t, delta)
        elif t.body.time > 1. and t.body.linear_velocity.length() < .05 or t.body.global_position.distance_to(head.global_position) > 60.:
            t.body.freeze = true # it has come to rest, or the ground under it is about to go
        var light: Vector3 = world.light_at(t.node.global_position)
        t.paint.set_shader_parameter("shade", light if light.y > 0. else Vector3(1., 1., 0.))

func _follow(t: Thing, delta: float) -> void:
    var i := t.hand
    var was := t.node.global_position
    if not carry.closed[i] and carry.seen[i]:
        t.hand = -1
        carry.holds[i] = &""
        if still:
            _put_in(t, i)
            return
        t.body = Loose.let_go(self, List.KINDS[t.kind].solid, t.node.global_transform, t.speed, Vector3.ZERO, combat.noise)
        t.body.mass = .3
        t.body.angular_damp = 2.5
        t.node.reparent(t.body)
        return
    var grip: Dictionary = combat.GRIPS["left" if i == 0 else "right"][List.KINDS[t.kind].grip]
    hands.grasp[i] = grip.bends
    t.node.global_transform = hands.hands[i].global_transform * (grip.lies as Transform3D)
    t.speed = t.speed.lerp((t.node.global_position - was) / delta, 1. - exp(-delta * 25.))

func _put_in(t: Thing, i: int) -> void:
    bag[t.kind] = bag.get(t.kind, 0) + 1
    out.erase(t)
    t.node.queue_free()
    combat.noise.play("grab", carry.at(i), .5)
    carry.buzz(i, .3, .04)
    changed.emit()
