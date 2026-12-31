extends "res://world/strongbox.gd"
## The chest at the camp across the lake. It is locked, and once it has been picked it stays open to anybody. In it lies what
## the three men have taken from people on the road. tools/tether.py is what it is made of.

const HOLDS := [[&"goblet", Vector3(-.16, .10, -.05), Vector3(PI / 2. - .1, .5, 0)], [&"salve", Vector3(.20, .075, .05), Vector3.ZERO], [&"tankard", Vector3(.04, .115, -.08), Vector3(.0, .7, 0)]]
const COINS := 20
const PURSE := Vector3(-.10, .050, .09)
const GONE := 45.

var camp: Node3D
var purse: MeshInstance3D
var laid := false

func _init(by: Node3D, camp_: Node3D, where: Array) -> void:
    super(by)
    camp = camp_
    wide = .66
    tall = .33
    deep = .40
    hole = .262
    stands = 0.
    bolts = false
    # On the ground, which may slope.
    var loot := Transform3D(Basis(Vector3.UP, where[1]), Vector3((where[0] as Vector2).x, 0, (where[0] as Vector2).y))
    transform = loot * Transform3D(Basis(Vector3.UP, where[3]), where[2])

func _ready() -> void:
    var at := global_position
    var h := func(d: Vector3) -> float: return world.height_at(at.x + d.x, at.z + d.z)
    var x := global_basis.x
    var z := global_basis.z
    var tilt: Vector3 = (z + Vector3.UP * (h.call(z * .2) - h.call(-z * .2)) / .4).cross(x + Vector3.UP * (h.call(x * .33) - h.call(-x * .33)) / .66).normalized()
    x = (x - tilt * x.dot(tilt)).normalized()
    global_transform = Transform3D(Basis(x, tilt, x.cross(tilt)), Vector3(at.x, h.call(Vector3.ZERO) - .006, at.z))
    super()
    lock.key = &"key"
    process_priority = 10 # before the things that lie in it look for a hand

func _level() -> int:
    return 1

func _build() -> void:
    var set_: Node3D = preload("res://world/coffer.glb").instantiate()
    add_child(set_)
    var paint: ShaderMaterial = locks.paint.duplicate()
    paint.set_shader_parameter("albedo", preload("res://world/coffer_albedo.jpg"))
    paint.set_shader_parameter("shine", .08)
    paints = [paint]
    for m: MeshInstance3D in set_.find_children("*", "MeshInstance3D", true, false):
        m.material_override = paint
        m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        m.visibility_range_end = GONE
    lid = set_.get_node("lid")
    lid.position = Vector3(0, tall, -deep / 2.)
    purse = set_.get_node("purse")
    purse.position = PURSE
    purse.visible = false
    _dark(Vector3(1.05, 1., .78))

func _walls() -> Array:
    return [[Vector3(wide, .05, deep), Vector3(0, .025, 0)], [Vector3(wide, tall, .024), Vector3(0, tall / 2., deep / 2. - .012)], [Vector3(wide, tall, .024), Vector3(0, tall / 2., .012 - deep / 2.)],
        [Vector3(.024, tall, deep), Vector3(wide / 2. - .012, tall / 2., 0)], [Vector3(.024, tall, deep), Vector3(.012 - wide / 2., tall / 2., 0)]]

func _process(delta: float) -> void:
    if laid:
        _purse()
    if hand < 0 and up == 0. and lock.shut and laid == false and camp.head.global_position.distance_to(global_position) > GONE:
        return
    super(delta)
    # Nothing is in it until it is opened: nobody can tell.
    if up > 0. and not laid:
        laid = true
        purse.visible = true
        for t: Array in HOLDS:
            camp.things.stand(t[0], global_transform * Transform3D(Basis.from_euler(t[2]), t[1]))

## Unless there is something else in there that the hand is nearer to.
func _purse() -> void:
    if not purse.visible or up < .6:
        return
    for i in 2:
        var off: float = carry.at(i).distance_to(purse.global_position + global_basis.y * .03)
        if not carry.just[i] or not carry.seen[i] or carry.holds[i] != &"" or off > .12:
            continue
        if camp.things.out.any(func(t: RefCounted) -> bool: return t.hand < 0 and t.node.is_inside_tree() and t.node.global_position.distance_to(carry.at(i)) < off):
            continue
        purse.visible = false
        carry.just[i] = false
        camp.book.coins += COINS
        camp.book.chink()
        carry.buzz(i, .5, .08)
