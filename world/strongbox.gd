extends Node3D
## A small box bound with iron, on a cask in your room at the inn, to practise on. Its lid jumps up a little when the lock
## has been picked. Take it by its front edge to open or to shut it, and when it falls shut it is locked again. tools/lock.py
## is what it is made of.

const WHERE := {"inn": [Vector3(-1.86, 3.04, 4.20), PI]}
const NEAR := .15
const LOST := .50
const AJAR := deg_to_rad(15.)
const OPEN := deg_to_rad(112.) # it leans back this far,
const STAYS := deg_to_rad(80.) # and from here on it does so by itself
const FALLS := 11.

var wide := .34
var tall := .165
var deep := .23
var hole := .099 # the keyhole, from the bottom of the box
var stands := .70 # how high the cask is
var bolts := true # falls into the lock again when it is shut
var locks: Node3D
var doors: Node3D
var carry: Node3D
var combat: Node3D
var world: Node3D
var lock: RefCounted
var lid: MeshInstance3D
var paints: Array[ShaderMaterial] = []
var up := 0.
var speed := 0.
var hand := -1
var from := 0.
var near: Array[bool] = [false, false]
var creaked := 0.
var springs := false

func _init(by: Node3D) -> void:
    locks = by
    doors = by.doors
    carry = by.carry
    combat = by.combat
    world = by.world

func _ready() -> void:
    process_priority = 12
    _build()
    lock = locks.make(global_transform * Transform3D(Basis.IDENTITY, Vector3(0, stands + hole, deep / 2. + .0002)), _level(), self)
    lock.spare = bolts
    lock.opened.connect(func() -> void: springs = true)
    _solid()

func _level() -> int:
    return 0

func _build() -> void:
    var cask: Node3D = preload("res://world/cask.glb").instantiate()
    add_child(cask)
    var paint: ShaderMaterial = locks.paint.duplicate()
    paint.set_shader_parameter("albedo", preload("res://world/cask_albedo.jpg"))
    paint.set_shader_parameter("shine", .08)
    for m: MeshInstance3D in cask.find_children("*", "MeshInstance3D", true, false):
        m.material_override = paint
        m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    var box: MeshInstance3D = locks.part("box")
    add_child(box)
    box.position.y = stands
    lid = locks.part("lid")
    add_child(lid)
    lid.position = Vector3(0, stands + tall, -deep / 2.)
    paints = [paint, box.material_override, lid.material_override]
    for p in paints.slice(1):
        p.set_shader_parameter("shine", .12)
    _dark(Vector3(.74, 1., .74))

func _solid() -> void:
    var solid := StaticBody3D.new()
    for s: Array in _walls():
        var shape := CollisionShape3D.new()
        var b := BoxShape3D.new()
        b.size = s[0]
        shape.shape = b
        shape.position = s[1]
        solid.add_child(shape)
    add_child(solid)

func _walls() -> Array:
    return [[Vector3(.42, stands, .42), Vector3.UP * stands / 2.], [Vector3(wide, tall + .02, deep), Vector3.UP * (stands + tall / 2. + .01)]]

## The dark on the floor beneath it.
func _dark(size: Vector3) -> void:
    var many := MultiMesh.new()
    many.transform_format = MultiMesh.TRANSFORM_3D
    many.use_custom_data = true
    var quad := PlaneMesh.new()
    quad.size = Vector2.ONE
    many.mesh = quad
    many.instance_count = 1
    many.set_instance_transform(0, Transform3D(Basis.from_scale(size), Vector3(0, .006, 0)))
    many.set_instance_custom_data(0, Color(.85, 0, 0, 0))
    var under := MultiMeshInstance3D.new()
    under.multimesh = many
    var dark := ShaderMaterial.new()
    dark.shader = preload("res://things/under.gdshader")
    under.material_override = dark
    under.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    add_child(under)

func _process(delta: float) -> void:
    if hand >= 0:
        if not carry.closed[hand] or carry.at(hand).distance_to(_edge()) > LOST:
            _release()
        else:
            up = lerpf(up, clampf(_way(hand) - from, 0., OPEN), 1. - exp(-delta * 16.))
            speed = 0.
    elif springs:
        up = move_toward(up, AJAR, delta * 2.6)
        springs = up < AJAR
    elif up > STAYS:
        speed = minf(speed + 5. * delta, 2.5)
        up = minf(up + speed * delta, OPEN)
    elif up > 0. and not is_equal_approx(up, AJAR):
        speed += FALLS * maxf(cos(up), .15) * delta + delta * 2.
        up -= speed * delta
        if up <= 0.:
            up = 0.
            combat.noise.play("knock", lid.global_position, clampf(speed * .2, .15, .8), .85)
            speed = 0.
            if bolts:
                combat.noise.play("bolt", lid.global_position, .5, 1.15)
                lock.shut = true
    if hand < 0:
        _look()
    if absf(up - creaked) > .32:
        combat.noise.play("creak", lid.global_position, .18, 1.15)
        creaked = up
    lid.basis = Basis(Vector3.RIGHT, -up)
    var light: Vector3 = world.light_at(global_position + Vector3.UP * (stands + .2) + global_basis.z * .15)
    for p in paints:
        p.set_shader_parameter("shade", light)

func _look() -> void:
    for i in 2:
        var can: bool = not lock.shut and (up > 0. or not bolts) and carry.seen[i] and carry.holds[i] == &"" and not doors.busy and _far(i) < NEAR
        if can and not near[i]:
            carry.buzz(i, .12, .02)
        near[i] = can
        if can and carry.just[i]:
            hand = i
            from = _way(i) - up
            springs = false
            carry.holds[i] = &"lid"
            carry.buzz(i, .4, .05)
            combat.noise.play("grab", _edge(), .5)
            return

func _edge() -> Vector3:
    return lid.to_global(Vector3(0, .011, deep))

## How far a hand is from the front edge, wherever along it.
func _far(i: int) -> float:
    var p := lid.to_local(carry.at(i))
    return p.distance_to(Vector3(clampf(p.x, -wide / 2., wide / 2.), .011, deep))

func _way(i: int) -> float:
    var p: Vector3 = global_basis.orthonormalized().inverse() * (carry.at(i) - lid.global_position)
    return atan2(p.y, maxf(p.z, .02) if p.y < .05 else p.z)

func _release() -> void:
    if hand >= 0:
        carry.holds[hand] = &""
    hand = -1
